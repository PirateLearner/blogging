import logging
from django import forms

from django.conf import settings

logger = logging.getLogger(__name__)

from django.contrib.admin import widgets
from blogging.models import *
from taggit.models import Tag
from blogging.widgets import SelectWithPopUp
from django.db import models
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Submit
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.utils.encoding import force_str as force_text 
from django.utils.encoding import smart_str as smart_text
from crispy_forms.layout import Layout, Field, Fieldset, ButtonHolder, Submit

import json
from blogging import tag_lib
from blogging.utils import slugify_name
from django.forms.models import  ModelChoiceField, ModelMultipleChoiceField

class TagField(forms.ModelMultipleChoiceField):
    """
    Multi-select tag field that resolves submitted values to tags (by pk or
    case-insensitive name) and creates any that do not exist yet.
    """
    search_fields = ['name__icontains', ]

    def get_model_field_values(self, value):
        return {'name': value}

    def __init__(self, *args, **kwargs):
        kwargs.setdefault('queryset', Tag.objects.all())
        kwargs.setdefault('required', False)
        kwargs.setdefault('widget', forms.SelectMultiple(
            attrs={'class': 'form-control select2-tags', 'multiple': 'multiple'}))
        super(TagField, self).__init__(*args, **kwargs)

    def clean(self, value):
        if not value:
            return Tag.objects.none()

        tags = []
        for val in value:
            if not val or not str(val).strip():
                continue
            val_str = str(val).strip()

            tag = None
            if val_str.isdigit():
                tag = Tag.objects.filter(pk=int(val_str)).first()

            if not tag:
                tag = Tag.objects.filter(name__iexact=val_str).first()

            if not tag:
                tag = Tag.objects.create(name=val_str)

            if tag not in tags:
                tags.append(tag)

        return Tag.objects.filter(pk__in=[t.pk for t in tags])

CUSTOM_FIELD_TYPE = (
	('CharField', 'Single-line Text (CharField)'),
	('TextField', 'Markdown Editor (TextField)'),
	('IntegerField', 'Number (IntegerField)'),
	('BooleanField', 'Yes/No Checkbox (BooleanField)'),
	('DateField', 'Date Picker (DateField)'),
	('URLField', 'Web URL / Image URL (URLField)'),
)

CONTACT_TYPE = (
			('Queries','Make a Query!'),
			('FeedBack','Give Your Feedback!'),
			('Feature','Suggest A Feature!'),
			('Join','Join Us!'),
			)

def validate_empty(value):
	if value :
		raise ValidationError('It seems you are not human!!!')

class ContentTypeForm(forms.Form):
	ContentType = forms.ModelChoiceField(
					queryset=BlogContentType.objects.all(),
					empty_label=None,
					required = True,
					label = "Select Content type or Create New!",
					widget=SelectWithPopUp)
	def __init__(self, *args, **kwargs):
		super(ContentTypeForm, self).__init__(*args, **kwargs)
		self.helper = FormHelper()

		self.helper.form_id = 'id-ContentTypeForm'
#		self.helper.form_class = 'blueForms'
		self.helper.form_class = 'form-horizontal'
		self.helper.label_class = 'col-lg-2'
		self.helper.field_class = 'col-lg-8'
		self.helper.form_method = 'post'
#		self.helper.form_action = reverse('blogging:contact-us')
		self.helper.layout = Layout(
				Fieldset(
                'You can select the existing Content Type or Create New for your Post.',
                'ContentType',
            ),

            ButtonHolder(
                Submit('submit', 'next', css_class='button white'),
                Submit('submit', 'delete', css_class='btn-danger')

            ),

			)


class ContentTypeCreationForm(forms.ModelForm):
	content_type = forms.CharField(widget=forms.TextInput(attrs={
    													 'class':"form-control",
    													 'placeholder':'Content Type Name',
    													 'aria-describedby':"contentTypeHelp"}),
    											   		required=True)
	is_leaf = forms.BooleanField(required=False, widget=forms.CheckboxInput(attrs={'class':"form-check-input",
																'aria-describedby':"isLeafHelp"}))

	def __init__(self, *args, **kwargs):
		super(ContentTypeCreationForm, self).__init__(*args, **kwargs)

	class Meta:
		model = BlogContentType
		fields = ('content_type', 'is_leaf',)


class FieldTypeForm(forms.Form):
	field_name = forms.CharField(widget=forms.TextInput(attrs={
    													 'class':"form-control",
    													 'placeholder':'Field Name'}),
    											   		required=False)
	field_type = forms.ChoiceField(widget = forms.Select(attrs={'class':"form-control"}),choices=CUSTOM_FIELD_TYPE, required=False)

	def clean_field_name(self):
		logger.debug("clean_field_name called")
		raw = self.cleaned_data.get('field_name', '').strip()
		if not raw:
			return ''
		return slugify_name(raw)


class FormsetHelper(FormHelper):
	def __init__(self, *args, **kwargs):
		super(FormsetHelper, self).__init__(*args, **kwargs)

		self.form_id = 'id-FieldTypeForm'
#		self.helper.form_class = 'blueForms'
		self.form_class = 'form-inline'
		self.field_template = 'blogging/inline_field.html'
		self.form_method = 'post'
		self.form_tag = False
#		self.template = 'blogging/table_inline_formset.html'
		self.layout = Layout(
                'field_name',
                'field_type',
			)

class ContactForm(forms.Form):
	contact_type = forms.ChoiceField(label="Choose Type of Contact",required=True,
									widget = forms.Select(),choices=CONTACT_TYPE)
	name = forms.CharField(
        label="What is your name?",
        max_length=80,
        required=True,
    )

	email = forms.EmailField(
			label="Your email?",
			required=True,
							)
	content = forms.CharField(widget=forms.Textarea,
				label="Want to say something?",
				required=True,
				)
	extra = forms.CharField(
						label="Leave it blank if you are Human",
						validators=[validate_empty],
						required=False)
	honeypot = forms.CharField(
							label="Not visible to you",
							required=False,
							validators=[validate_empty],
							)

	def __init__(self, *args, **kwargs):
		super(ContactForm, self).__init__(*args, **kwargs)
		self.helper = FormHelper()

		self.helper.form_id = 'id-ContactForm'
#		self.helper.form_class = 'blueForms'
		self.helper.form_class = 'form-horizontal'
		self.helper.label_class = 'col-lg-2'
		self.helper.field_class = 'col-lg-8'
		self.helper.form_method = 'post'
#		self.helper.form_action = reverse('blogging:contact-us')
		self.helper.layout = Layout(
				Fieldset(
                'Queries, Questions, Suggestions, Feedback or for giving a pat on our back, please feel free to contact Us',
                'contact_type',
                'name',
                'email',
                'content',
                'extra',
				Field('honeypot', type="hidden"),
            ),

            ButtonHolder(
                Submit('submit', 'Submit', css_class='button white')
            ),

			)
#		self.helper.add_input(Submit('submit', 'Submit'))

class TestFormClass(forms.Form):
	title = forms.CharField(max_length = 100)
	description = forms.CharField(widget=forms.Textarea, required=False)
	note = forms.CharField(widget=forms.Textarea, required=False)
	tags = TagField()
	section = forms.ModelChoiceField(queryset= BlogParent.objects.filter(children=None) , empty_label=None)
	pid_count = forms.IntegerField(required=False)
	def __init__(self, *args, **kwargs):
		self.helper = FormHelper()

		self.helper.form_id = 'id-TestFormClass'
#		self.helper.form_class = 'blueForms'
		self.helper.form_class = 'form-horizontal'
		self.helper.label_class = 'col-lg-2'
		self.helper.field_class = 'col-lg-8'
		self.helper.form_method = 'post'
		self.helper.form_action = reverse('blogging:testing-view')
		self.helper.layout = Layout(
				Fieldset(
                'Testing the JSON FORM',
                'title',
                'description',
                'note',
                'tags',
                'section',
                Field('pid_count', type="hidden"),
            ),

            ButtonHolder(
                Submit('submit', 'Submit', css_class='button white')
            ),

			)
		super(TestFormClass, self).__init__(*args, **kwargs)


	def save(self,post,db_instance=None):
		logger.debug("Section --> %s", post.pop('section'))
		logger.debug("Tags --> %s", post.pop('tags'))
		logger.debug("Title --> %s", post.pop('title'))
		post.pop('csrfmiddlewaretoken')
		post.pop('submit')
		if db_instance != None:
			instance = db_instance
		else:
			instance = BlogContent()
		instance.title = self.cleaned_data["title"]
		instance.section = self.cleaned_data["section"]

		for k,v in list(post.items()):
			if str(k) != 'pid_count' :
				tmp = {}
				tmp = tag_lib.insert_tag_id(str(v),self.cleaned_data["pid_count"])
				post[k] = tmp['content']
				post['pid_count'] = tmp['pid_count']

		json_str = json.dumps(post.dict())
		instance.data = str(json_str)
		logger.debug("json_str: %s", json_str)
		return instance


"""
class PageForm(forms.Form):
        title = forms.CharField()
	parent = forms.ModelChoiceField(queryset= BlogParent.objects.filter(children=None) , empty_label=None)
	content_type = forms.ModelChoiceField(queryset = BlogContentType.objects.all(),empty_label=None)
        body = forms.CharField( widget=TextEditorWidget(attrs = {'toolbar': 'HTMLField'}) )

        def clean_title(self):
                title = self.cleaned_data['title']
                num_words = len(title.split())
                if num_words < 4:
                    raise forms.ValidationError("Not enough words!")
                return title

        def clean_body(self):
                body = self.cleaned_data['body']
                num_words = len(body.split())
                if num_words < 4:
                    raise forms.ValidationError("Not enough words!")
                return body


"""

class EditContentTypeForm(forms.ModelForm):
	new_field_name = forms.CharField(
		required=False,
		label="Add New Field Name",
		widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. caption, price'})
	)
	new_field_type = forms.ChoiceField(
		required=False,
		label="Add New Field Type",
		choices=CUSTOM_FIELD_TYPE,
		widget=forms.Select(attrs={'class': 'form-control'})
	)

	class Meta:
		model = BlogContentType
		fields = ['custom_template']
		widgets = {
			'custom_template': forms.Textarea(attrs={
				'class': 'form-control font-monospace',
				'rows': 15,
				'placeholder': 'Enter HTML/Django Template code here...',
				'style': 'font-family: monospace; font-size: 14px;'
			})
		}

