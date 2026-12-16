import logging
import re
import os
import importlib
import json

logger = logging.getLogger(__name__)

from django import forms
from mptt.forms import TreeNodeChoiceField
from blogging.forms import TagField
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Field, Fieldset, ButtonHolder, Submit
from blogging import tag_lib
from django.db.models import Q

def project_path():
    PROJECT_PATH = os.path.abspath(os.path.dirname(__name__))
    logger.debug("PROJECT_PATH: %s", PROJECT_PATH)

def get_pattern(current_tag):
    tag_start_pattern = "\\%\\% " + str(current_tag['name']) + " \\%\\%"
    tag_end_pattern = "\\%\\% endtag "+ str(current_tag['name']) + " \\%\\%"
    final_pattern = tag_start_pattern + "(.*?)" + tag_end_pattern
    return final_pattern

def get_field_name_from_tag(current_tag):
    field_name = current_tag.split("_")[0:-1]
    return_name = "_".join(str(tag) for tag in field_name)
    return return_name
    
def parse_content(data, tag):
    final_pattern = get_pattern(tag)
    patt = re.compile(final_pattern)
    result = patt.search(data)
    return result.group(1)

def insert_tag_into_content(data,tag):
    tag_start = "\%\% " + str(tag["name"]) + " \%\%" 
    tag_end = "\%\% endtag " + str(tag["name"]) + " \%\%" 
    logger.debug("insert_tag_into_content data type: %s, data: %s", type(data), data)
    return_field = tag_start + str(data) + tag_end
    logger.debug("rebuilding tags %s", return_field)
    return return_field

# Global dynamic forms cache to minimize DB hits
_dynamic_form_cache = {}

def clear_dynamic_form_cache(content_type_id=None):
    global _dynamic_form_cache
    if content_type_id:
        _dynamic_form_cache.pop(content_type_id, None)
    else:
        _dynamic_form_cache.clear()

def get_dynamic_form_class(content_type_obj):
    global _dynamic_form_cache
    cache_key = content_type_obj.id
    if cache_key in _dynamic_form_cache:
        return _dynamic_form_cache[cache_key]

    fields_schema_dict = content_type_obj.fields_schema or {}
    is_leaf = content_type_obj.is_leaf
    name = content_type_obj.content_type

    form_fields = {
        'title': forms.CharField(
            max_length=100,
            widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Enter title...'}),
        ),
        'pid_count': forms.IntegerField(required=False, widget=forms.HiddenInput()),
    }

    if is_leaf:
        from blogging.models import BlogParent
        form_fields['section'] = TreeNodeChoiceField(
            queryset=BlogParent.objects.all().filter(~Q(title="Orphan"), Q(children=None)),
            required=True,
            empty_label=None,
            label="Select Section",
            widget=forms.Select(attrs={'class': 'form-control'})
        )
        form_fields['tags'] = TagField()
        FEATURED_CHOICES = (
            ('', 'Inherit from Section'),
            ('True', 'Show on Main Blogroll'),
            ('False', 'Hide from Main Blogroll'),
        )
        form_fields['featured'] = forms.ChoiceField(
            choices=FEATURED_CHOICES,
            required=False,
            widget=forms.Select(attrs={'class': 'form-control'}),
            label="Main Blogroll Feature Override"
        )
    else:
        from blogging.models import BlogParent
        form_fields['parent'] = TreeNodeChoiceField(
            queryset=BlogParent.objects.all().filter(~Q(title="Orphan"), ~Q(title="Blog")),
            required=False,
            empty_label="None (Root Section)",
            label="Select Parent",
            widget=forms.Select(attrs={'class': 'form-control'})
        )
        TEMPLATE_CHOICES = (
            ('blogroll', 'Blogroll (Standard Stacked Preview)'),
            ('carousel', 'Slide Deck Carousel'),
            ('grid', 'Card-like Thumbnails Grid'),
        )
        form_fields['template_choice'] = forms.ChoiceField(
            choices=TEMPLATE_CHOICES,
            required=False,
            initial='blogroll',
            widget=forms.Select(attrs={'class': 'form-control'}),
            label="Section Layout"
        )
        form_fields['featured'] = forms.BooleanField(
            required=False,
            initial=True,
            widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            label="Featured Section (Show posts on main blogroll by default)"
        )

    reserved_fields = {'title', 'section', 'parent', 'tags', 'featured', 'template_choice', 'pid_count'}
    for field_name, field_type in fields_schema_dict.items():
        if field_name in reserved_fields:
            continue
        if field_type == 'TextField':
            form_fields[field_name] = forms.CharField(
                widget=forms.Textarea(attrs={'class': 'markdown-editor', 'rows': 10}),
                required=False
            )
        elif field_type == 'CharField':
            form_fields[field_name] = forms.CharField(max_length=255, required=False, widget=forms.TextInput(attrs={'class': 'form-control'}))
        elif field_type == 'IntegerField':
            form_fields[field_name] = forms.IntegerField(required=False, widget=forms.NumberInput(attrs={'class': 'form-control'}))
        elif field_type == 'BooleanField':
            form_fields[field_name] = forms.BooleanField(required=False, widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}))
        elif field_type == 'DateField':
            form_fields[field_name] = forms.DateField(required=False, widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}))
        elif field_type == 'URLField':
            form_fields[field_name] = forms.URLField(required=False, widget=forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://...'}))

    def __init__(self, action, *args, **kwargs):
        self.helper = FormHelper()
        self.helper.form_id = f"id-{name.capitalize()}"
        self.helper.form_class = "form-horizontal"
        self.helper.label_class = "col-lg-2"
        self.helper.field_class = "col-lg-8"
        self.helper.form_method = "post"
        self.helper.form_action = action

        layout_fields = ["title"]
        if not is_leaf:
            layout_fields.append("parent")
            layout_fields.append("template_choice")
        
        layout_fields.append(Field("pid_count", type="hidden"))
        
        for field_name in fields_schema_dict.keys():
            if field_name not in reserved_fields:
                layout_fields.append(field_name)

        if is_leaf:
            layout_fields.append("section")
            layout_fields.append("tags")
            layout_fields.append("featured")
        else:
            layout_fields.append("featured")

        self.helper.layout = Layout(
            Fieldset(
                f"Create The Content of Type {name.capitalize()} ",
                *layout_fields
            ),
            ButtonHolder(
                Submit("submit", "Publish", css_class="button blue"),
                Submit("submit", "Save Draft", css_class="button white")
            )
        )

        instance = kwargs.pop('instance', None)
        if instance:
            json_data = json.loads(instance.data) if instance.data else {}
            initial = kwargs.get('initial') or {}
            initial['title'] = instance.title
            initial['pid_count'] = json_data.get('pid_count', 0)
            if is_leaf:
                initial['section'] = instance.section
                if hasattr(instance, 'tags'):
                    initial['tags'] = instance.tags.all()
                if getattr(instance, 'featured', None) is True:
                    initial['featured'] = 'True'
                elif getattr(instance, 'featured', None) is False:
                    initial['featured'] = 'False'
                else:
                    initial['featured'] = ''
            else:
                initial['parent'] = instance.parent
                initial['template_choice'] = getattr(instance, 'template_choice', 'blogroll')
                initial['featured'] = getattr(instance, 'featured', True)

            for field_name, field_type in fields_schema_dict.items():
                if field_name in reserved_fields:
                    continue
                val = json_data.get(field_name, '')
                if field_type == 'BooleanField':
                    if isinstance(val, str):
                        initial[field_name] = val.lower() in ('true', 'yes', '1', 'on')
                    else:
                        initial[field_name] = bool(val)
                elif field_type == 'IntegerField':
                    try:
                        initial[field_name] = int(val) if val != '' and val is not None else None
                    except ValueError:
                        initial[field_name] = None
                else:
                    initial[field_name] = val

            kwargs['initial'] = initial

        super(self.__class__, self).__init__(*args, **kwargs)

        if is_leaf:
            section_obj = None
            if instance and hasattr(instance, 'section') and instance.section:
                section_obj = instance.section
            elif self.initial and self.initial.get('section'):
                sec = self.initial['section']
                from blogging.models import BlogParent
                if isinstance(sec, BlogParent):
                    section_obj = sec
                else:
                    section_obj = BlogParent.objects.filter(pk=sec).first()

            section_featured = getattr(section_obj, 'featured', True) if section_obj else True
            default_label = "Show on main blogroll (inherited from section)" if section_featured else "Hide from main blogroll (inherited from section)"
            if 'featured' in self.fields and hasattr(self.fields['featured'], 'choices'):
                self.fields['featured'].choices = [
                    ('', default_label),
                    ('True', 'Show on Main Blogroll'),
                    ('False', 'Hide from Main Blogroll'),
                ]
        elif not is_leaf and instance:
            self.fields['parent'].queryset = BlogParent.objects.all().filter(~Q(title=instance.title))

    def save(self, post, commit=False):
        data_to_serialize = {}
        if "pid_count" in self.cleaned_data:
            data_to_serialize["pid_count"] = self.cleaned_data["pid_count"] or 0
        else:
            data_to_serialize["pid_count"] = 0

        import markdown
        import markdownify
        from blogging import tag_lib
        class CustomMarkdownConverter(markdownify.MarkdownConverter):
            def get_attr_list(self, el):
                attrs = []
                if el.get('id'):
                    attrs.append(f"#{el['id']}")
                classes = el.get('class')
                if classes:
                    if isinstance(classes, str):
                        classes = classes.split()
                    for cls in classes:
                        attrs.append(f".{cls}")
                for attr_name, attr_value in el.attrs.items():
                    if attr_name in ('id', 'class', 'itemprop'):
                        continue
                    if isinstance(attr_value, list):
                        attr_value = " ".join(attr_value)
                    attrs.append(f'{attr_name}="{attr_value}"')
                if attrs:
                    return "{: " + " ".join(attrs) + "}"
                return ""

            def convert_p(self, el, text, parent_tags):
                result = super().convert_p(el, text, parent_tags)
                attrs = self.get_attr_list(el)
                if attrs:
                    return f"{result.rstrip()}\n{attrs}\n\n"
                return result

            def convert_hN(self, el, text, parent_tags):
                result = super().convert_hN(el, text, parent_tags)
                attrs = self.get_attr_list(el)
                if attrs:
                    return f"{result.rstrip()}\n{attrs}\n\n"
                return result

            def convert_blockquote(self, el, text, parent_tags):
                result = super().convert_blockquote(el, text, parent_tags)
                attrs = self.get_attr_list(el)
                if attrs:
                    return f"{result.rstrip()}\n{attrs}\n\n"
                return result

            def convert_img(self, el, text, parent_tags):
                result = super().convert_img(el, text, parent_tags)
                attrs = self.get_attr_list(el)
                if attrs:
                    return f"{result.rstrip()}{attrs}"
                return result

            def convert_li(self, el, text, parent_tags):
                result = super().convert_li(el, text, parent_tags)
                attrs = self.get_attr_list(el)
                if attrs:
                    return f"{result.rstrip()}\n  {attrs}\n"
                return result

        for field_name, field_type in fields_schema_dict.items():
            val = self.cleaned_data.get(field_name)
            if field_type == 'BooleanField':
                data_to_serialize[field_name] = bool(val)
            elif field_type == 'IntegerField':
                data_to_serialize[field_name] = int(val) if val is not None else None
            elif field_type == 'DateField':
                data_to_serialize[field_name] = val.isoformat() if val else ''
            elif field_type == 'TextField':
                if val and isinstance(val, str):
                    # Convert submitted Markdown to HTML
                    html = markdown.markdown(val, extensions=['extra'])
                    # Generate/assign new IDs
                    res = tag_lib.insert_tag_id(html, data_to_serialize["pid_count"])
                    # Convert back to Markdown preserving IDs
                    updated_md = CustomMarkdownConverter().convert(res['content'])
                    data_to_serialize[field_name] = updated_md.strip()
                    data_to_serialize["pid_count"] = res['pid_count']
                else:
                    data_to_serialize[field_name] = ''
            else:
                data_to_serialize[field_name] = str(val) if val is not None else ''

        return json.dumps(data_to_serialize)

    form_fields['__init__'] = __init__
    form_fields['save'] = save

    form_class_name = f"{name.capitalize()}Form"
    form_class = type(form_class_name, (forms.Form,), form_fields)
    _dynamic_form_cache[cache_key] = form_class
    return form_class

def compile_layout_to_template(layout_schema):
    """
    Translates a list of field layout settings into a Bootstrap 5 .row template string.
    """
    html_parts = [
        '{% extends "blogging/test_detail.html" %}',
        '{% load blogging_tags %}',
        '',
        '{% block custom_detail %}',
        '<div class="row g-4">'
    ]
    
    for item in layout_schema:
        field_name = item.get("name")
        width = item.get("width", "col-12")
        align = item.get("align", "text-start")
        
        # Center alignment helper for image-like or flex rows
        mx_class = " mx-auto" if align == "text-center" else ""
        
        html_parts.append(f'  <div class="{width}{mx_class} {align}">')
        
        if field_name == "title":
            html_parts.append('    <h1 class="article-title px-0 mb-3">{{ content.title }}</h1>')
        elif field_name == "tags":
            html_parts.append('''    {% if nodes.tags.all %}
    <div class="mt-2 mb-3">
      {% for tag in nodes.tags.all %}
        <span class="badge bg-secondary rounded-pill px-2.5 py-0.5 me-1">#{{ tag.name }}</span>
      {% endfor %}
    </div>
    {% endif %}''')
        elif field_name == "section":
            html_parts.append('    <p class="text-muted mb-2">Section: <a href="{{ nodes.section.get_absolute_url }}">{{ nodes.section.title }}</a></p>')
        elif field_name == "author":
            html_parts.append('    <p class="text-muted mb-2">By <strong>{{ content.author.username }}</strong></p>')
        elif field_name == "publication_start":
            html_parts.append('    <p class="text-muted mb-2">{{ nodes.get_modified_time }}</p>')
        else:
            # Custom fields
            field_type = item.get("field_type")
            label = field_name.replace('_', ' ').capitalize()
            
            if field_type == "TextField":
                html_parts.append(f'    <div class="article-body px-0 mt-3">{{{{ content.{field_name}|markdown_to_html|safe }}}}</div>')
            elif field_type == "URLField":
                # Detect image URLs and render as responsive images automatically
                html_parts.append(f'''    {{% if content.{field_name} %}}
      {{% if ".jpg" in content.{field_name}.lower or ".png" in content.{field_name}.lower or ".gif" in content.{field_name}.lower or ".jpeg" in content.{field_name}.lower or ".webp" in content.{field_name}.lower or "images.unsplash.com" in content.{field_name} %}}
        <img src="{{{{ content.{field_name} }}}}" class="img-fluid rounded shadow-sm my-3" alt="{label}">
      {{% else %}}
        <div class="mb-2"><strong>{label}:</strong> <a href="{{{{ content.{field_name} }}}}" target="_blank">{{{{ content.{field_name} }}}}</a></div>
      {{% endif %}}
    {{% endif %}}''')
            elif field_type == "BooleanField":
                html_parts.append(f'    <div class="mb-2"><strong>{label}:</strong> {{{{ content.{field_name}|yesno:"Yes,No" }}}}</div>')
            else:
                html_parts.append(f'    <div class="mb-2"><strong>{label}:</strong> {{{{ content.{field_name} }}}}</div>')
                
        html_parts.append('  </div>')
        
    html_parts.append('</div>')
    html_parts.append('{% endblock %}')
    return "\n".join(html_parts)

def find_class(module_name, class_name):
    if module_name.startswith('blogging.custom.'):
        content_type_name = module_name.split('.')[-1]
        from blogging.models import BlogContentType
        try:
            content_type_obj = BlogContentType.objects.get(content_type=content_type_name)
            # Construct in-memory dynamic Form class
            return get_dynamic_form_class(content_type_obj)
        except BlogContentType.DoesNotExist:
            pass

    # load the module, will raise ImportError if module cannot be loaded
    m = importlib.import_module(module_name)
    # get the class, will raise AttributeError if class cannot be found
    c = getattr(m, class_name)
    return c
