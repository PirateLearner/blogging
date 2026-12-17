import os
from functools import wraps, WRAPPER_ASSIGNMENTS
import logging
from django.conf import settings
from django.urls import reverse
from django.contrib.auth.models import Group

from blogging.create_class import CreateClass, CreateTemplate
import re
from django.utils.functional import keep_lazy_text
import six
from django.utils.safestring import mark_safe
from django.contrib.auth.decorators import user_passes_test
import unicodedata
from django.http.response import HttpResponseForbidden

logger = logging.getLogger(__name__)

css_styles = {
			'bootstrap3': {
						'center': 'text-center',
						'left': 'text-left',
						'right': 'text-right',
						'justify': 'text-justify',
						'image': 'img-responsive',
						'gray' : 'text-muted',
						'float-left': 'pull-left',
						'float-right': 'pull-right',
						},
			'bootstrap4': {
						'center': 'text-xs-center',
						'left': 'text-xs-left',
						'right': 'text-xs-right',
						'justify': 'text-justify',
						'image': 'img-fluid',
						'gray' : 'text-muted',
						'float-left': 'pull-md-left',
						'float-right': 'pull-md-right'
						},
			'bootstrap5': {
						'center': 'text-center',
						'left': 'text-start',
						'right': 'text-end',
						'justify': 'text-justify',
						'image': 'img-fluid',
						'gray' : 'text-muted',
						'float-left': 'float-start',
						'float-right': 'float-end',
						},
			'mdl': {
				},
			}

def get_css_styles():
	try:
		from django.conf import settings
		if settings != None:
			return css_styles.get(getattr(settings, 'BLOGGING_CSS_FRAMEWORK', 'bootstrap5'), css_styles['bootstrap5'])
	except Exception:
		return css_styles['bootstrap5']


def create_content_type(name,form_dict,is_leaf):
	"""
	This function will create the form and template for new contentype
	"""
	form_filename = os.path.abspath(os.path.dirname(__file__))+"/custom/"+name.lower()+".py"
	template_filename = os.path.abspath(os.path.dirname(__file__))+"/templates/blogging/includes/"+name.lower()+".html"
	flag = False
	try:
		fd = open(form_filename, 'r')
		fd.close()
		fd1 = open(template_filename, 'r')
		fd1.close()
	except IOError:
		flag = True
	if flag:
		#We are good to go. Create the Output string that must be put in it
		create_class_object = CreateClass(name, form_dict,is_leaf)
		form_string = create_class_object.form_string()
		template_object = CreateTemplate(name, form_dict,is_leaf)
		template_string = template_object.form_string()

		try:
			fd = os.fdopen(os.open(form_filename,os.O_CREAT| os.O_RDWR , 0o555),'w')
			fd.write(form_string)
			fd.close()
			fd = os.fdopen(os.open(template_filename,os.O_CREAT| os.O_RDWR , 0o555),'w')
			fd.write(template_string)
			fd.close()

			#print((file(form_filename).read()))
			return True
		except IOError as e:
			logger.error("Error Opening File for Writing: %s", e)
			return False
	else:
		return False





def get_imageurl_from_data(data):
	if not data:
		return None
	try:
		# 1. Try to find Markdown image syntax: ![alt](url "title") or ![alt](url)
		matches_md = re.findall(r'!\[.*?\]\((.*?)\)', str(data))
		if matches_md:
			raw_url = str(matches_md[0]).strip()
			url_parts = raw_url.split()
			if url_parts:
				return url_parts[0].strip('"\'' )
		
		# 2. Try to find HTML image syntax: <img src="url" ...>
		matches_html = re.findall(r'<img[^>].*?src\s*=\s*["\']([^"\']+)["\']', str(data))
		if matches_html:
			return str(matches_html[0]).strip()
			
		return None
	except Exception as e:
		logger.error("Error in get_imageurl_from_data: %s", e)
		return None


def strip_image_from_data(data):
	if not data:
		return ""
	# Strip HTML images
	p_html = re.compile(r'<img.*?>', flags=re.DOTALL)
	line = p_html.sub('', str(data))
	# Strip Markdown images
	p_md = re.compile(r'!\[.*?\]\(.*?\)', flags=re.DOTALL)
	line = p_md.sub('', line)
	return line

def truncatewords(Value,limit=30):
	try:
		limit = int(limit)
		# invalid literal for int()
	except ValueError:
		# Fail silently.
		return Value

	# Make sure it's unicode
	Value = str(Value)

	# Return the string itself if length is smaller or equal to the limit
	if len(Value) <= limit:
		return Value

	# Cut the string
	Value = Value[:limit]

	# Break into words and remove the last
	words = Value.split(' ')[:-1]

	# Join the words and return
	return ' '.join(words) + '...'

@keep_lazy_text
def slugify_name(value):
	value = unicodedata.normalize('NFKD', value).encode('ascii', 'ignore').decode('ascii')
	value = re.sub(r'[^\w\s-]', '', value).strip().lower()
	return re.sub(r'[-\s]+', '_', value)


def user_has_group(test_func):
    """
    Decorator for views that checks that the user has the group,
    raising HttpResponseForbidden page if necessary. The test should be a callable
    that takes the user object and returns True if the user passes.
    """

    def decorator(view_func):
        @wraps(view_func, assigned=WRAPPER_ASSIGNMENTS)
        def _wrapped_view(request, *args, **kwargs):
            if test_func(request.user):
                return view_func(request, *args, **kwargs)
            return HttpResponseForbidden()
        return _wrapped_view
    return decorator


def group_required(*group_names):
    """Requires user membership in at least one of the groups passed in."""
    def in_groups(u):
        if u.is_authenticated:
            if bool(u.groups.filter(name__in=group_names)) | u.is_superuser:
                return True
        return False
    return user_has_group(in_groups)

# HTML Class Translation Utilities for Database Migrations
legacy_class_map = {
    'text-xs-center': 'text-center',
    'text-xs-left': 'text-start',
    'text-xs-right': 'text-end',
    'pull-left': 'float-start',
    'pull-right': 'float-end',
    'pull-md-left': 'float-start',
    'pull-md-right': 'float-end',
    'img-responsive': 'img-fluid',
    'rtecenter': 'text-center',
    'rtejustify': 'text-justify',
}

def translate_html_classes(html_content):
    import bs4
    from bs4 import BeautifulSoup
    if not html_content or not isinstance(html_content, str):
        return html_content
    
    if '<' not in html_content:
        return html_content
        
    try:
        soup = BeautifulSoup(html_content, 'html5lib')
        body = soup.body
        if not body:
            return html_content
            
        modified = False
        for tag in body.descendants:
            if isinstance(tag, bs4.element.Tag) and tag.get('class', None):
                new_classes = []
                for cls in tag['class']:
                    if cls in legacy_class_map:
                        new_classes.append(legacy_class_map[cls])
                        modified = True
                    else:
                        new_classes.append(cls)
                tag['class'] = new_classes
                
        if modified:
            return ''.join(str(child) for child in body.contents)
    except Exception as e:
        logger.error("Error translating HTML classes: %s", e)
        
    return html_content

import html as html_module
import markdown
from django.utils.html import strip_tags

def clean_markdown_to_plain_text(text):
    if not text or not isinstance(text, str):
        return ""
    # 1. Unescape HTML entities
    unescaped = html_module.unescape(text)
    # 2. Remove markdown ID attributes like {: #pid_1} or {: #id}
    clean_text = re.sub(r'\{:\s*[^}]+\}', '', unescaped)
    # 3. Remove markdown image syntax ![alt](url)
    clean_text = re.sub(r'!\[.*?\]\([^\)]+\)', '', clean_text)
    # 4. Convert markdown link syntax [label](url) -> label (if label is URL, strip it)
    def replace_link(match):
        label = match.group(1).strip()
        if label.startswith(('http://', 'https://')):
            return ''
        return label
    clean_text = re.sub(r'\[([^\]]+)\]\([^\)]+\)', replace_link, clean_text)
    # 5. Remove bare URLs (http://... or https://...)
    clean_text = re.sub(r'https?://\S+', '', clean_text)
    # 6. Convert Markdown to HTML
    html_content = markdown.markdown(clean_text, extensions=['extra'])
    # 7. Strip HTML tags to get pure plain text
    plain_text = strip_tags(html_content).strip()
    # 8. Normalize spacing
    plain_text = re.sub(r'\s+', ' ', plain_text)
    return plain_text


#slugify_name = allow_lazy(slugify_name, six.text_type)
