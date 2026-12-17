"""
Template Tags for following functionalities:
    1. tag for rendering contact form.
    2. tag for rendering list of articles pending for editors approval.
"""
import logging
from copy import copy
from classytags.core import Options
from classytags.arguments import Argument
from classytags.helpers import InclusionTag
from django import template

logger = logging.getLogger(__name__)
from blogging.tag_lib import get_field_name_from_tag
from blogging.utils import translate_html_classes
from django.template.loader import render_to_string
from django.utils.safestring import mark_safe
from django.core.mail import  mail_admins
from blogging.forms import ContactForm
from django.template import RequestContext
from blogging.models import BlogContent
from taggit.models import Tag
from django.urls import reverse

from django.core.paginator import Paginator, PageNotAnInteger, EmptyPage
import sys
import traceback
from django.http.response import HttpResponseForbidden


register = template.Library()

class ContentRender(InclusionTag):
    template = 'blogging/templatetags/render_content.html'
    name = 'render_content'
    options = Options(
        Argument('instance'),
        Argument('attribute', default=None, required=False),
    )

    def __init__(self, parser, tokens):
        self.parser = parser
        super(ContentRender, self).__init__(parser, tokens)

    def get_template(self, context, **kwargs):
        return self.template

    def render_tag(self, context, **kwargs):
        """
        Overridden from InclusionTag to push / pop context to avoid leaks
        """
        context.push()
        #print("render tag is called")
        try:
            template = self.get_template(context, **kwargs)
            data = self.get_context(context, **kwargs)
            req = context.get('request', None)
            output = render_to_string(template, data, request=req)
            context.pop()
            return output
        except Exception as e:
            logger.error("Unexpected error in ContentRender: %s", e)
            return "Http404"


    def _get_data_context(self,context,instance,attribute):
        extra_context = context.flatten() if hasattr(context, 'flatten') else dict(context)
        if isinstance(instance, dict):
            attribute_list = []
            title = instance.get('title', '')
            for k, v in instance.items():
                if k in ('title', 'edit', 'author', 'published', 'pid_count'):
                    continue
                attribute_list.append({'name': k, 'value': v})
            extra_context['title'] = title
            extra_context['attribute_list'] = attribute_list
            extra_context['content'] = instance
            return extra_context

        if attribute:
            #print("atrribute ", attribute)
            extra_context['attribute_name'] = attribute.__str__()
            raw_attr = getattr(instance, attribute, '')
            if isinstance(raw_attr, str):
                raw_attr = translate_html_classes(markdown_to_html_filter(raw_attr))
            extra_context['attribute'] = raw_attr
        else:
            #print("tag list ", instance.tag_list)
            attribute_list = []
            tag_list = getattr(instance, 'tag_list', [])
            for tag in tag_list:
                if tag['name'] == "pid_count_tag":
                    continue
                attribute_name = get_field_name_from_tag(tag['name'])
                #print("tag field name ", attribute_name)
                attribute_value = getattr(instance, attribute_name, '')
                if attribute_name == 'title':
                    extra_context['title'] = attribute_value
                else:
                    if isinstance(attribute_value, str):
                        attribute_value = translate_html_classes(markdown_to_html_filter(attribute_value))
                    attribute_list.append({'name':attribute_name,'value':attribute_value})
            #print("attribute list ", attribute_list)
            extra_context['attribute_list'] = attribute_list
        return extra_context


    def get_context(self, context,instance, attribute):
        extra_context = self._get_data_context(context, instance, attribute)
        return extra_context

@register.filter(name='translate_html')
def translate_html_filter(value):
    if isinstance(value, str):
        return mark_safe(translate_html_classes(value))
    return value


import re
import html as html_module
import markdown

import bs4
from bs4 import BeautifulSoup

@register.filter(name='markdown_to_html')
def markdown_to_html_filter(value):
    if not value:
        return ""
    if isinstance(value, str):
        text = html_module.unescape(value)
        blocks = re.split(r'\n\s*\n', text)
        rendered_blocks = []

        for block in blocks:
            block_str = block.strip()
            if not block_str:
                continue

            html_block = markdown.markdown(block_str, extensions=['extra', 'nl2br'])
            html_block = re.sub(r'<br\s*/?>\s*(</(?:p|h[1-6]|li|blockquote|pre)>)', r'\1', html_block)
            rendered_blocks.append(html_block)

        rendered_html = '\n'.join(rendered_blocks)
        rendered_html = re.sub(r'<img\s+', r'<img class="img-fluid rounded shadow-sm" ', rendered_html)

        from blogging import tag_lib
        res = tag_lib.insert_tag_id(rendered_html, 0)
        return mark_safe(res['content'])
    return value

class ContactTag(InclusionTag):
    template = 'blogging/includes/contact.html'
    name = 'render_contact_form'
#     options = Options(
#         Argument('template_name'),
#         Argument('count'),
#         Argument('base_parent', default=None, required=False),
#         Argument('tags', default=None, required=False),
#     )

    def __init__(self, parser, tokens):
        self.parser = parser
        super(ContactTag, self).__init__(parser, tokens)

    def get_template(self, context, **kwargs):
        return self.template


    def create_form(self, request):
        contact_type = request.GET.get('contact_type',None)


        if contact_type == None:
            contact_type = 'Queries'

        #print("Contact form contact_type : ", contact_type)

        if request.method == "POST":
            #print("Contact form inside post")
            return ContactForm(data=request.POST)
        else:
            #print("Contact form inside get")
            return ContactForm(initial={'contact_type':contact_type})
    def render_tag(self, context, **kwargs):
        context.push()
        #print("contact tag is called")
        try:
            request = context['request']
            form = self.create_form(request)
            instance = {}
            instance['thanks'] = 'Thanks for your time! We will get back to you soon.'
            template = self.get_template(context, **kwargs)

            if request.method == "POST" and form.is_valid():
                subject = 'Contact mail from PirateLearner( ' + form.cleaned_data['contact_type'] + ' )'
                message = 'Name: ' + form.cleaned_data['name'] + '\n' + 'email: ' + form.cleaned_data['email'] + '\n Body: ' + form.cleaned_data['content']
                mail_admins(subject, message, fail_silently=False)

                data = {'contact': instance,
                                      }
            else:
                data = {'contact': instance,
                                        'form': form,
                                      }
            output = render_to_string(template, data,request)
            context.pop()
            return output
        except Exception as e:
            logger.error("Error in ContactTag: %s", e)
            return "Http404"

class DraftTag(InclusionTag):
    template = 'blogging/templatetags/drafts.html'
    name = 'render_draft_articles'
    options = Options(
        Argument('user', default=None, required=False),
    )

    def __init__(self, parser, tokens):
        self.parser = parser
        super(DraftTag, self).__init__(parser, tokens)

    def get_template(self, context, **kwargs):
        return self.template


    def render_tag(self, context, **kwargs):
        context.push()
        try:
            request = context['request']
            template = self.get_template(context, **kwargs)
            data = self._get_context(context, **kwargs)
            output = render_to_string(template, data)
            context.pop()
            return output
        except Exception as e:
            logger.error("Error in DraftTag: %s", e)
            return "Http404"
    def _get_context(self,context, user):
        extra_context = {}
        if user:
            blogs = BlogContent.objects.filter(published_flag=False,special_flag=True,author_id=user)
        else:
            blogs = BlogContent.objects.filter(published_flag=False,special_flag=True)

        page = context['request'].GET.get('page', 1)
        page = int(page)
        size= context['request'].GET.get('size', 15)
        size = int(size)
        paginator = Paginator(blogs, size, orphans=30)
        try:
            pages = paginator.page(page)
        except PageNotAnInteger:
            # If page is not an integer, deliver first page.
            pages = paginator.page(1)
        except EmptyPage:
            # If page is out of range (e.g. 9999), deliver last page of results.
            pages = paginator.page(paginator.num_pages)

        extra_context['drafts'] = pages
        return extra_context

class PendingTag(InclusionTag):
    template = 'blogging/templatetags/pending.html'
    name = 'render_pending_articles'
    options = Options(
        Argument('user', default=None, required=False),
    )
    def __init__(self, parser, tokens):
        self.parser = parser
        super(PendingTag, self).__init__(parser, tokens)

    def get_template(self, context, **kwargs):
        return self.template

    def render_tag(self, context, **kwargs):
        """
        Overridden from InclusionTag to push / pop context to avoid leaks
        """
        context.push()
        try:
            template = self.get_template(context, **kwargs)
            data = self.get_context(context, **kwargs)
            output = render_to_string(template, data)
            context.pop()
            return output
        except Exception as e:
            logger.error("Error in PendingTag: %s", e)
            return "Http404"


    def _get_data_context(self,context,user):
        #extra_context = copy(context)
        extra_context = {}
        if user:
            blogs = BlogContent.objects.filter(published_flag=False,special_flag=False,author_id=user)
        else:
            blogs = BlogContent.objects.filter(published_flag=False,special_flag=False)

        page = context['request'].GET.get('page', 1)
        page = int(page)
        size= context['request'].GET.get('size', 15)
        size = int(size)
        paginator = Paginator(blogs, size, orphans=30)
        try:
            pages = paginator.page(page)
        except PageNotAnInteger:
            # If page is not an integer, deliver first page.
            pages = paginator.page(1)
        except EmptyPage:
            # If page is out of range (e.g. 9999), deliver last page of results.
            pages = paginator.page(paginator.num_pages)

        extra_context['pending'] = pages
        return extra_context


    def get_context(self, context,user):
        extra_context = self._get_data_context(context,user)
        return extra_context


class ReviewTag(InclusionTag):
    template = 'blogging/templatetags/review.html'
    name = 'render_review_articles'

    def __init__(self, parser, tokens):
        self.parser = parser
        super(ReviewTag, self).__init__(parser, tokens)

    def get_template(self, context, **kwargs):
        return self.template


    def render_tag(self, context, **kwargs):
        context.push()
        try:
            request = context['request']
            template = self.get_template(context, **kwargs)
            data = self._get_context(context, **kwargs)
            output = render_to_string(template, data)
            context.pop()
            return output
        except Exception as e:
            logger.error("Error in ReviewTag: %s", e)
            return "Http404"
    def _get_context(self,context, **kwargs):
        extra_context = {}

        blogs = BlogContent.objects.filter(published_flag=False,special_flag=False)

        page = context['request'].GET.get('page', 1)
        page = int(page)
        size= context['request'].GET.get('size', 15)
        size = int(size)
        paginator = Paginator(blogs, size, orphans=30)
        try:
            pages = paginator.page(page)
        except PageNotAnInteger:
            # If page is not an integer, deliver first page.
            pages = paginator.page(1)
        except EmptyPage:
            # If page is out of range (e.g. 9999), deliver last page of results.
            pages = paginator.page(paginator.num_pages)

        extra_context['review'] = pages
        return extra_context


class PublishedTag(InclusionTag):
    template = 'blogging/templatetags/published.html'
    name = 'render_published_articles'
    options = Options(
        Argument('user', default=None, required=False),
    )
    def __init__(self, parser, tokens):
        self.parser = parser
        super(PublishedTag, self).__init__(parser, tokens)

    def get_template(self, context, **kwargs):
        return self.template

    def render_tag(self, context, **kwargs):
        """
        Overridden from InclusionTag to push / pop context to avoid leaks
        """
        context.push()
        try:
            template = self.get_template(context, **kwargs)
            data = self.get_context(context, **kwargs)
            output = render_to_string(template, data)
            context.pop()
            return output
        except Exception as e:
            logger.error("Error in PublishedTag: %s", e)
            return "Http404"


    def _get_data_context(self,context,user):
        #extra_context = copy(context)
        extra_context = {}
        if user:
            blogs = BlogContent.objects.filter(published_flag=True,author_id=user)
        else:
            blogs = BlogContent.objects.filter(published_flag=True)

        page = context['request'].GET.get('page', 1)
        page = int(page)
        size= context['request'].GET.get('size', 15)
        size = int(size)
        paginator = Paginator(blogs, size, orphans=30)
        try:
            pages = paginator.page(page)
        except PageNotAnInteger:
            # If page is not an integer, deliver first page.
            pages = paginator.page(1)
        except EmptyPage:
            # If page is out of range (e.g. 9999), deliver last page of results.
            pages = paginator.page(paginator.num_pages)
        extra_context['published'] = pages
        return extra_context


    def get_context(self, context,user):
        extra_context = self._get_data_context(context,user)
        return extra_context

@register.simple_tag
def get_blogging_tags():
    from random import sample
    all_tags = Tag.objects.all()
    count = all_tags.count()
    if count > 15:
        tags = sample(list(all_tags), 15)
    else:
        tags = all_tags
    tag_list = []
    for tag in tags:
        try:
            tmp = {}
            tmp['name'] = tag.slug
            kwargs = {'tag': tag.slug,}
            if len(tmp['name']) > 0:
                tmp['url'] = reverse('blogging:tagged-posts',kwargs=kwargs)
                tag_list.append(tmp)
            else:
                continue
        except Exception as e:
            logger.error("Error generating tag list link for tag %s: %s", getattr(tag, 'slug', ''), e)
    return tag_list


@register.simple_tag
def get_popular_tags():
    try:
        from django.db.models import Count
        from taggit.models import Tag
        return Tag.objects.annotate(num_times=Count('taggit_taggeditem_items')).order_by('-num_times')[:12]
    except Exception:
        from taggit.models import Tag
        return Tag.objects.all()[:12]


@register.simple_tag
def get_section_children(section):
    return BlogContent.published.filter(section=section)

@register.simple_tag
def get_section_articles_count(section):
    if section:
        if section.is_leaf_node():
            posts = BlogContent.published.filter(section=section).count()
        else:
            parent_list = section.get_descendants()
            posts = BlogContent.published.filter(section__in=parent_list).count()
    else:
        posts = BlogContent.published.all().count()
    return posts

@register.simple_tag
def get_recent_articles():
    return BlogContent.published.all()[:3]

@register.filter('has_group')
def has_group(user,groups):
    if user.is_authenticated:
        group_list = [s for s in groups.split(',')]
        if user.is_authenticated:
            if bool(user.groups.filter(name__in=group_list)) | user.is_superuser:
                return True
        return False

@register.filter
def selected_fields(form, field):
    return [(value,label,) for value, label in form.fields[field].choices if value in form[field].value()]



register.tag(ContentRender)
register.tag(ContactTag)
register.tag(DraftTag)
register.tag(PublishedTag)
register.tag(PendingTag)
register.tag(ReviewTag)


