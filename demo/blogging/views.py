"""@package PirateDocs
	This is main view module for Blogging app supporting various views provided to the User as Class-Based Views.
"""

import sys
import logging
import datetime
import traceback
import os

from django.core.cache import cache
from django.template import RequestContext, loader
from django.shortcuts import render
from django.http import HttpResponseRedirect, Http404, HttpResponseBadRequest, JsonResponse, HttpResponse
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.forms.formsets import formset_factory
from django.utils.html import escape
from django.db.models import Q
from django.core.mail import mail_admins
from django.core.exceptions import ObjectDoesNotExist
from django.template.defaultfilters import slugify
from django.utils.decorators import method_decorator
import json
from django.urls import reverse
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.conf import settings
from django.views.generic import View

class BloggingBaseView(View):
	def dispatch(self, request, *args, **kwargs):
		if not getattr(request, 'method', None):
			request.method = 'GET'
		return super().dispatch(request, *args, **kwargs)
from django.utils import timezone
from django.utils.html import strip_tags

from blogging.models import BlogContentType, BlogContent, BlogParent
from blogging.forms import ContentTypeForm, ContentTypeCreationForm, FieldTypeForm, ContactForm, EditContentTypeForm
from blogging.utils import group_required, slugify_name, create_content_type
from blogging.wrapper import find_class
from meta_tags.views import Meta

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

use_reversion = getattr(settings, 'BLOGGING_USE_REVERSION', False)
if use_reversion:
	import reversion

@method_decorator(login_required, name='dispatch')
@method_decorator(group_required('Administrator', 'Author', 'Editor'), name='dispatch')
class ContentTypeView(BloggingBaseView):
	"""
	This view asks the user to choose content type from the existing one or
	create new content type to fit for his/her needs to create posts.
	"""
	def get(self, request, *args, **kwargs):
		if bool(request.user.groups.filter(name__in=['Author', 'Editor'])):
			request.session['content_info_id'] = 5
			try:
				content_info_obj = BlogContentType.objects.get(content_type="article")
				request.session['content_info_id'] = content_info_obj.id
				return HttpResponseRedirect(reverse("blogging:create-post"))
			except ObjectDoesNotExist:
				del request.session['content_info_id']
				form = ContentTypeForm()
		elif 'content_info_id' in request.session:
			try:
				content_info_obj = BlogContentType.objects.get(id=request.session['content_info_id'])
				data = {'ContentType': content_info_obj}
				form = ContentTypeForm(initial=data)
			except ObjectDoesNotExist:
				del request.session['content_info_id']
				form = ContentTypeForm()
		else:
			form = ContentTypeForm()
		return render(request, "blogging/content_type.html", {'form': form})

	def post(self, request, *args, **kwargs):
		form = ContentTypeForm(request.POST)
		if form.is_valid():
			action = request.POST.get('submit')
			content_info = form.cleaned_data['ContentType']

			if action == 'next':
				request.session['content_info_id'] = content_info.id
				return HttpResponseRedirect(reverse("blogging:create-post"))
			elif action == 'delete':
				if not request.user.is_staff:
					return HttpResponse(status=403)
				try:
					filename = os.path.abspath(os.path.dirname(__file__)) + "/custom/" + content_info.__str__().lower() + ".py"
					if os.path.exists(filename):
						os.remove(filename)
					filename = os.path.abspath(os.path.dirname(__file__)) + "/templates/blogging/includes/" + content_info.__str__().lower() + ".html"
					if os.path.exists(filename):
						os.remove(filename)
					content_info.delete()
				except OSError:
					content_info.delete()
				return HttpResponseRedirect(reverse("blogging:content-type"))
			else:
				return HttpResponseBadRequest()
		return render(request, "blogging/content_type.html", {'form': form})


def _content_page_title(content_type_obj, is_edit=False):
	raw = str(getattr(content_type_obj, 'content_type', '') or '').strip()
	is_default = raw.lower().startswith('default') and len(raw) > len('default')
	label = raw[len('default'):] if is_default else raw
	label = label.replace('_', ' ').replace('-', ' ').strip().title() or 'Content'
	if is_edit:
		return f"Edit {label}"
	return f"Create New {label}" if is_default else f"Create {label}"


@method_decorator(login_required, name='dispatch')
@method_decorator(group_required('Administrator', 'Editor', 'Author'), name='dispatch')
class NewPostView(BloggingBaseView):
	"""
	Used for creating new post depending upon the content type chosen by the user in previous step.
	"""
	def get(self, request, *args, **kwargs):
		if 'content_info_id' not in request.session:
			return HttpResponseRedirect(reverse("blogging:content-type"))

		content_info_obj = BlogContentType.objects.get(id=request.session['content_info_id'])
		form_class = find_class('blogging.custom.' + content_info_obj.__str__().lower(), str(content_info_obj).capitalize() + 'Form')
		initial = {'pid_count': '0'}
		post_form = form_class(reverse('blogging:create-post'), initial=initial)
		context = {'form': post_form, 'page_title': _content_page_title(content_info_obj, is_edit=False)}
		return render(request, "blogging/create_page.html", context)

	def post(self, request, *args, **kwargs):
		if 'content_info_id' not in request.session:
			return HttpResponseRedirect(reverse("blogging:content-type"))

		content_info_obj = BlogContentType.objects.get(id=request.session['content_info_id'])
		form_class = find_class('blogging.custom.' + content_info_obj.__str__().lower(), str(content_info_obj).capitalize() + 'Form')
		post_form = form_class(reverse('blogging:create-post'), data=request.POST.copy())
		action = request.POST.get('submit')

		if post_form.is_valid():
			post = request.POST.copy()
			if content_info_obj.is_leaf:
				blog = BlogContent()
				blog.section = post_form.cleaned_data["section"]
				blog.publication_start = None
				feat_val = post_form.cleaned_data.get("featured", "")
				if feat_val == 'True':
					blog.featured = True
				elif feat_val == 'False':
					blog.featured = False
				else:
					blog.featured = None
			else:
				blog = BlogParent()
				blog.parent = post_form.cleaned_data["parent"]
				blog.template_choice = post_form.cleaned_data.get("template_choice", "blogroll")
				blog.featured = post_form.cleaned_data.get("featured", True)
			blog.title = post_form.cleaned_data["title"]
			blog.author_id = request.user
			blog.content_type = content_info_obj
			blog.slug = slugify(blog.title)

			if action == 'Publish':
				blog.data = post_form.save(post, commit=True)
				blog.special_flag = False
			elif action == 'Save Draft':
				blog.special_flag = True
				blog.data = post_form.save(post)

			if use_reversion:
				with reversion.create_revision():
					blog.save()
					if content_info_obj.is_leaf:
						blog.tags.add(*post_form.cleaned_data['tags'])
					reversion.set_user(request.user)
					reversion.set_comment("Created first draft")
			else:
				blog.save()
				if content_info_obj.is_leaf:
					blog.tags.add(*post_form.cleaned_data['tags'])

			del request.session['content_info_id']
			cache.clear()
			return HttpResponseRedirect(blog.get_absolute_url())

		context = {'form': post_form, 'page_title': _content_page_title(content_info_obj, is_edit=False)}
		return render(request, "blogging/create_page.html", context)


@method_decorator(login_required, name='dispatch')
@method_decorator(group_required('Administrator', 'Editor', 'Author'), name='dispatch')
class EditPostView(BloggingBaseView):
	"""
	Used for editing existing post depending upon the post_id in the request.
	"""
	def get(self, request, post_id, *args, **kwargs):
		try:
			blog = BlogContent.objects.get(pk=post_id)
			request.session['content_info_id'] = blog.content_type.id
			wrapper_form_class = find_class('blogging.custom.' + blog.content_type.__str__().lower(), str(blog.content_type).capitalize() + 'Form')
			post_form = wrapper_form_class(reverse('blogging:edit-post', args=(post_id,)), instance=blog)
			context = {'form': post_form, 'page_title': _content_page_title(blog.content_type, is_edit=True)}
			return render(request, "blogging/create_page.html", context)
		except BlogContent.DoesNotExist:
			raise Http404

	def post(self, request, post_id, *args, **kwargs):
		try:
			blog = BlogContent.objects.get(pk=post_id)
			request.session['content_info_id'] = blog.content_type.id
			form_class = find_class('blogging.custom.' + blog.content_type.__str__().lower(), str(blog.content_type).capitalize() + 'Form')
			post_form = form_class(reverse('blogging:edit-post', args=(post_id,)), data=request.POST.copy(), instance=blog)
			action = request.POST.get('submit')

			if post_form.is_valid():
				post = request.POST.copy()
				blog.title = post_form.cleaned_data["title"]
				blog.section = post_form.cleaned_data["section"]
				blog.slug = slugify(blog.title)
				feat_val = post_form.cleaned_data.get("featured", "")
				if feat_val == 'True':
					blog.featured = True
				elif feat_val == 'False':
					blog.featured = False
				else:
					blog.featured = None

				if action == 'Publish':
					blog.data = post_form.save(post, commit=True)
					blog.special_flag = False
				elif action == 'Save Draft':
					blog.data = post_form.save(post)
					blog.special_flag = True

				if use_reversion:
					with reversion.create_revision():
						blog.save()
						blog.tags.set(tags=list(post_form.cleaned_data['tags']))
						reversion.set_user(request.user)
						reversion.set_comment("Saving the Blog Content changes...")
				else:
					blog.save()
					blog.tags.set(tags=list(post_form.cleaned_data['tags']))

				cache.clear()
				return HttpResponseRedirect(blog.get_absolute_url())

			context = {'form': post_form, 'page_title': _content_page_title(blog.content_type, is_edit=True)}
			return render(request, "blogging/create_page.html", context)
		except BlogContent.DoesNotExist:
			raise Http404


@method_decorator(login_required, name='dispatch')
@method_decorator(group_required('Administrator'), name='dispatch')
class EditSectionView(BloggingBaseView):
	"""
	Used for editing existing sections depending upon the section_id in the request.
	"""
	def get(self, request, section_id, *args, **kwargs):
		try:
			section = BlogParent.objects.get(pk=section_id)
			wrapper_form_class = find_class('blogging.custom.' + section.content_type.__str__().lower(), str(section.content_type).capitalize() + 'Form')
			post_form = wrapper_form_class(reverse('blogging:edit-section', args=(section_id,)), instance=section)
			context = {'form': post_form, 'page_title': _content_page_title(section.content_type, is_edit=True)}
			return render(request, "blogging/create_page.html", context)
		except BlogParent.DoesNotExist:
			raise Http404

	def post(self, request, section_id, *args, **kwargs):
		try:
			section = BlogParent.objects.get(pk=section_id)
			form_class = find_class('blogging.custom.' + section.content_type.__str__().lower(), str(section.content_type).capitalize() + 'Form')
			post_form = form_class(reverse('blogging:edit-section', args=(section_id,)), request.POST)
			action = request.POST.get('submit')

			if post_form.is_valid():
				post = request.POST.copy()
				section.title = post_form.cleaned_data["title"]
				section.parent = post_form.cleaned_data["parent"]
				section.template_choice = post_form.cleaned_data.get("template_choice", "blogroll")
				section.featured = post_form.cleaned_data.get("featured", True)
				section.slug = slugify(section.title)
				if action == 'Publish':
					section.data = post_form.save(post, commit=True)
				elif action == 'Save Draft':
					section.data = post_form.save(post)

				if use_reversion:
					with reversion.create_revision():
						section.save()
						reversion.set_user(request.user)
						reversion.set_comment("Saving the Blog Content changes...")
				else:
					section.save()

				cache.clear()
				return HttpResponseRedirect(section.get_absolute_url())

			context = {'form': post_form, 'page_title': _content_page_title(section.content_type, is_edit=True)}
			return render(request, "blogging/create_page.html", context)
		except BlogParent.DoesNotExist:
			raise Http404


@method_decorator(login_required, name='dispatch')
@method_decorator(group_required('Administrator'), name='dispatch')
class AddNewModelView(BloggingBaseView):
	"""
	Allows adding new dynamic models/content types on the fly.
	"""
	def get(self, request, model_name, *args, **kwargs):
		if model_name.lower() == model_name:
			normal_model_name = model_name.capitalize()
		else:
			normal_model_name = model_name

		if normal_model_name == 'ContentType':
			if not request.user.is_staff:
				return HttpResponse(status=403)
			form = ContentTypeCreationForm()
			formset = formset_factory(FieldTypeForm, extra=1)()
			page_context = {'form1': form, 'formset': formset, 'field': normal_model_name}
			return render(request, 'blogging/includes/add_content_type.html', page_context)
		raise Http404

	def post(self, request, model_name, *args, **kwargs):
		if model_name.lower() == model_name:
			normal_model_name = model_name.capitalize()
		else:
			normal_model_name = model_name

		if normal_model_name == 'ContentType':
			if not request.user.is_staff:
				return HttpResponse(status=403)
			FieldFormSet = formset_factory(FieldTypeForm, extra=1)
			form1 = ContentTypeCreationForm(request.POST)
			form2 = FieldFormSet(request.POST)
			if form1.is_valid() and form2.is_valid():
				try:
					form_dict = {}
					for form in form2:
						fname = form.cleaned_data.get('field_name')
						ftype = form.cleaned_data.get('field_type')
						if fname and ftype:
							form_dict[fname] = ftype
					
					from blogging.create_class import CreateTemplate
					template_object = CreateTemplate(slugify_name(form1.cleaned_data['content_type']), form_dict, form1.cleaned_data['is_leaf'])
					template_string = template_object.form_string()
					
					create_content_type(slugify_name(form1.cleaned_data['content_type']), form_dict, form1.cleaned_data['is_leaf'])
					
					new_obj = form1.save(commit=False)
					new_obj.fields_schema = form_dict
					new_obj.custom_template = template_string
					new_obj.save()
				except forms.ValidationError:
					new_obj = None

				if new_obj:
					redirect_url = reverse('blogging:content-type')
					return HttpResponse(
						'<script type="text/javascript">'
						'if (window.opener && typeof window.opener.dismissAddAnotherPopup === "function") {'
						'  window.opener.dismissAddAnotherPopup(window, "%s", "%s");'
						'} else {'
						'  window.location.href = "%s";'
						'}'
						'</script>' % (escape(new_obj._get_pk_val()), escape(new_obj), redirect_url)
					)
				
			page_context = {'form1': form1, 'formset': form2, 'field': normal_model_name}
			return render(request, 'blogging/includes/add_content_type.html', page_context)
		raise Http404


class SectionIndexView(BloggingBaseView):
	"""
	Vanilla requests to sections land up here. Shows sub-section hierarchy.
	"""
	def get(self, request, slug=None, *args, **kwargs):
		current_section = None
		section = None
		template = loader.get_template('blogging/section.html')
		max_entry = getattr(settings, 'BLOGGING_MAX_ENTRY_PER_PAGE', 10)

		if slug is not None and len(slug) > 0:
			current_section = slug.split('/')[-1]
			if len(slug.split('/')[-1]) == 0:
				current_section = slug.split('/')[-2]
			logger.debug("Printing slug {slug}".format(slug=slug))

		if current_section is not None:
			try:
				section = BlogParent.objects.get(slug=str(current_section))
				if request.GET.get('edit', None) == 'True':
					return HttpResponseRedirect(reverse('blogging:edit-section', args=(section.id,)))
				nodes = section.get_children()
			except BlogParent.DoesNotExist:
				raise Http404
		else:
			nodes = BlogParent.objects.filter(level=0)

		if nodes is not None:
			paginator = Paginator(nodes, max_entry, orphans=3)
			page = request.GET.get('page')
			try:
				pages = paginator.page(page)
			except PageNotAnInteger:
				pages = paginator.page(1)
			except EmptyPage:
				pages = paginator.page(paginator.num_pages)

			if section is not None:
				context = {
					'parent': section,
					'nodes': pages,
					'page': {'title': section.title, 'tagline': ''},
					'max_entry': max_entry,
				}
			else:
				context = {
					'parent': None,
					'nodes': pages,
					'page': {'title': 'Catalogue', 'tagline': ''},
					'max_entry': max_entry,
				}
		else:
			if section is not None:
				context = {
					'parent': section,
					'nodes': None,
					'page': {'title': section.title, 'tagline': ''},
					'max_entry': max_entry,
				}
			else:
				context = {
					'parent': None,
					'nodes': None,
					'page': {'title': 'Catalogue', 'tagline': ''},
					'max_entry': max_entry,
				}

		return HttpResponse(template.render(context, request))


@method_decorator(login_required, name='dispatch')
@method_decorator(group_required('Administrator'), name='dispatch')
class EditContentTypeView(BloggingBaseView):
	def get(self, request, pk, *args, **kwargs):
		try:
			content_type_obj = BlogContentType.objects.get(pk=pk)
		except BlogContentType.DoesNotExist:
			raise Http404

		if not content_type_obj.layout_schema:
			default_layout = [
				{'name': 'title', 'width': 'col-12', 'align': 'text-start'},
			]
			if content_type_obj.is_leaf:
				default_layout.extend([
					{'name': 'author', 'width': 'col-12', 'align': 'text-start'},
					{'name': 'publication_start', 'width': 'col-12', 'align': 'text-start'},
					{'name': 'section', 'width': 'col-12', 'align': 'text-start'},
					{'name': 'tags', 'width': 'col-12', 'align': 'text-start'},
				])
			else:
				default_layout.extend([
					{'name': 'parent', 'width': 'col-12', 'align': 'text-start'},
					{'name': 'template_choice', 'width': 'col-12', 'align': 'text-start'},
				])
			
			for field_name, field_type in (content_type_obj.fields_schema or {}).items():
				default_layout.append({
					'name': field_name,
					'width': 'col-12',
					'align': 'text-start',
					'field_type': field_type
				})
			content_type_obj.layout_schema = default_layout
			content_type_obj.save()

		form = EditContentTypeForm(instance=content_type_obj)
		context = {
			'form': form,
			'content_type': content_type_obj,
		}
		return render(request, 'blogging/edit_content_type.html', context)

	def post(self, request, pk, *args, **kwargs):
		try:
			content_type_obj = BlogContentType.objects.get(pk=pk)
		except BlogContentType.DoesNotExist:
			raise Http404

		form = EditContentTypeForm(request.POST, instance=content_type_obj)
		if form.is_valid():
			obj = form.save(commit=False)
			
			# Parse layout_schema from post
			layout_schema_str = request.POST.get('layout_schema', '')
			if 'layout_schema' in request.POST:
				if layout_schema_str:
					try:
						obj.layout_schema = json.loads(layout_schema_str)
					except Exception as e:
						logger.error("Error parsing layout_schema: %s", e)

				# Automatically append to layout_schema if not present
				new_field_name = form.cleaned_data.get('new_field_name', '').strip()
				new_field_type = form.cleaned_data.get('new_field_type')
				if new_field_name:
					safe_field_name = slugify_name(new_field_name)
					if not obj.fields_schema:
						obj.fields_schema = {}
					obj.fields_schema[safe_field_name] = new_field_type

					if not isinstance(obj.layout_schema, list):
						obj.layout_schema = []
					if not any(item.get('name') == safe_field_name for item in obj.layout_schema):
						obj.layout_schema.append({
							'name': safe_field_name,
							'width': 'col-12',
							'align': 'text-start',
							'field_type': new_field_type
						})

				# Compile custom_template from updated layout_schema
				if obj.layout_schema:
					from blogging.wrapper import compile_layout_to_template
					obj.custom_template = compile_layout_to_template(obj.layout_schema)
			else:
				# If layout_schema is not in the POST request (e.g. programmatic test POST),
				# process new field but do not override the submitted custom_template
				new_field_name = form.cleaned_data.get('new_field_name', '').strip()
				new_field_type = form.cleaned_data.get('new_field_type')
				if new_field_name:
					safe_field_name = slugify_name(new_field_name)
					if not obj.fields_schema:
						obj.fields_schema = {}
					obj.fields_schema[safe_field_name] = new_field_type

					if not isinstance(obj.layout_schema, list):
						obj.layout_schema = []
					if not any(item.get('name') == safe_field_name for item in obj.layout_schema):
						obj.layout_schema.append({
							'name': safe_field_name,
							'width': 'col-12',
							'align': 'text-start',
							'field_type': new_field_type
						})

			obj.save()

			from blogging.wrapper import clear_dynamic_form_cache
			clear_dynamic_form_cache(obj.id)

			return HttpResponseRedirect(reverse('blogging:content-type'))

		context = {
			'form': form,
			'content_type': content_type_obj,
		}
		return render(request, 'blogging/edit_content_type.html', context)


class AuthorsListView(BloggingBaseView):
	def get(self, request, *args, **kwargs):
		return HttpResponse("Hi This is author list view ")


class AuthorPostView(BloggingBaseView):
	def get(self, request, slug, post_id, *args, **kwargs):
		return HttpResponse("Hi This is author post view")


class ArchiveView(BloggingBaseView):
	def get(self, request, *args, **kwargs):
		return HttpResponse("Hi This is archive view")


class TeaserView(BloggingBaseView):
	"""
	Displays the summary of entries in the section requested, dynamically choosing the layout template.
	"""
	def get(self, request, slug=None, *args, **kwargs):
		try:
			max_entry = getattr(settings, 'BLOGGING_MAX_ENTRY_PER_PAGE', 10)
			try:
				current_section = slug.split("/")[-1]
				logger.debug("Printing slug {slug}".format(slug=slug))
			except (AttributeError, ValueError, TypeError):
				# Show all posts sorted by publish date.
				template = loader.get_template('blogging/teaser.html')
				nodes = get_posts_for_section()

				published_dates = BlogContent.published.dates('publication_start', 'year', order='DESC')
				available_years = [date.year for date in published_dates]

				sort_by = request.GET.get('sort_by', 'newest')
				selected_year = request.GET.get('year')

				if selected_year == 'all':
					pass
				elif selected_year:
					try:
						selected_year = int(selected_year)
						nodes = nodes.filter(publication_start__year=selected_year)
					except ValueError:
						selected_year = 'all'
				else:
					selected_year = 'all'

				if sort_by == 'oldest':
					nodes = nodes.order_by('publication_start')
				else:
					nodes = nodes.order_by('-publication_start')

				paginator = Paginator(nodes, max_entry, orphans=3)
				page = request.GET.get('page')
				try:
					pages = paginator.page(page)
				except PageNotAnInteger:
					pages = paginator.page(1)
				except EmptyPage:
					pages = paginator.page(paginator.num_pages)
				context = {
					'parent': None,
					'nodes': pages,
					'page': {
						'title': settings.SITE_TITLE,
						'tagline': settings.SITE_TAGLINE,
						'image': None
					},
					'max_entry': max_entry,
					'section_template': 'blogroll',
					'current_sort': sort_by,
					'selected_year': selected_year,
					'available_years': available_years,
				}
				return render(request, 'blogging/teaser.html', context)

			try:
				section = BlogParent.objects.get(slug=str(current_section))
			except BlogParent.DoesNotExist:
				raise Http404

			template = loader.get_template('blogging/teaser.html')

			if request.GET.get('strict', None) is None:
				nodes = get_posts_for_section(section)
			else:
				nodes = BlogContent.published.filter(section=section)

			published_dates = nodes.dates('publication_start', 'year', order='DESC')
			available_years = [date.year for date in published_dates]

			sort_by = request.GET.get('sort_by', 'newest')
			selected_year = request.GET.get('year')

			if selected_year == 'all':
				pass
			elif selected_year:
				try:
					selected_year = int(selected_year)
					nodes = nodes.filter(publication_start__year=selected_year)
				except ValueError:
					selected_year = 'all'
			else:
				selected_year = 'all'

			if sort_by == 'oldest':
				nodes = nodes.order_by('publication_start')
			else:
				nodes = nodes.order_by('-publication_start')

			if nodes is not None:
				paginator = Paginator(nodes, max_entry, orphans=3)
				page = request.GET.get('page', None)
				try:
					pages = paginator.page(page)
				except PageNotAnInteger:
					pages = paginator.page(1)
				except EmptyPage:
					pages = paginator.page(paginator.num_pages)
			else:
				pages = None

			# Resolve subtree template choice with inheritance
			section_template = section.get_template_choice()

			context = {
				'parent': section,
				'nodes': pages,
				'page': {
					'title': section.title,
					'tagline': settings.SITE_TAGLINE,
					'image': section.get_image_url()
				},
				'max_entry': max_entry,
				'section_template': section_template,
				'current_sort': sort_by,
				'selected_year': selected_year,
				'available_years': available_years,
			}
			return render(request, 'blogging/teaser.html', context)
		except Exception as e:
			raise


class DetailView(BloggingBaseView):
	"""
	Displays the details of a single post.
	"""
	def get(self, request, slug, post_id, *args, **kwargs):
		try:
			post_id = int(post_id)
			logger.debug("This is Detail page")

			if request.GET.get('edit', None) == 'True':
				return HttpResponseRedirect(reverse('blogging:edit-post', args=(post_id,)))

			try:
				blogs = BlogContent.objects.get(pk=post_id)
			except BlogContent.DoesNotExist:
				raise Http404

			if not blogs.is_published() and not request.user.is_staff:
				raise Http404

			template = None
			template_name = None
			if blogs.content_type.custom_template:
				from django.template import engines
				template = engines['django'].from_string(blogs.content_type.custom_template)
			elif blogs.content_type.layout_schema:
				from blogging.wrapper import compile_layout_to_template
				from django.template import engines
				template = engines['django'].from_string(compile_layout_to_template(blogs.content_type.layout_schema))
			else:
				try:
					template = loader.get_template('blogging/includes/' + blogs.content_type.__str__().lower() + '.html')
				except Exception:
					template_name = 'blogging/detail.html'

			try:
				json_obj = json.loads(blogs.data) if blogs.data else {}
				from blogging.templatetags.blogging_tags import markdown_to_html_filter
				from blogging.utils import translate_html_classes

				for key, val in list(json_obj.items()):
					if key not in ('title', 'edit', 'author', 'published', 'pid_count') and isinstance(val, str):
						json_obj[key] = translate_html_classes(markdown_to_html_filter(val))

				description = strip_tags(list(json_obj.values())[0]) if json_obj else ""
				meta = Meta(
					title=blogs.title,
					description=blogs.get_summary(),
					section=blogs.section.title,
					url=blogs.get_absolute_url(),
					image=blogs.get_image_url(),
					author=blogs.author_id,
					date_time=blogs.publication_start,
					object_type='article',
					keywords=[tags.name for tags in blogs.tags.all()],
				)

				json_obj['title'] = blogs.title
				json_obj['edit'] = reverse('blogging:edit-post', args=(post_id,))
				json_obj['author'] = blogs.author_id
				json_obj['published'] = blogs.published_flag

				patch_html = ""
				if use_reversion:
					available_versions = reversion.get_for_object(blogs)
					if len(available_versions) > 1:
						new_version = available_versions[0]
						old_version = available_versions[1]
						patch_html = generate_diffs(old_version, new_version, "data", cleanup="semantic")
			except Exception as e:
				logger.error("Unexpected error in DetailView: %s", e)
				raise Http404

			context = {
				'request': request,
				'parent': blogs.section,
				'nodes': blogs,
				'content': json_obj,
				'page': {
					'title': settings.SITE_TITLE,
					'tagline': settings.SITE_TAGLINE
				},
				'patch': patch_html,
				'meta': meta,
				'can_edit': (not blogs.published_flag) and blogs.author_id == request.user,
			}
			if template_name:
				return render(request, template_name, context)
			return HttpResponse(template.render(context, request))
		except ValueError:
			raise Http404


class TaggedPostView(BloggingBaseView):
	def get(self, request, tag, *args, **kwargs):
		try:
			posts = BlogContent.objects.filter(tags__slug=tag)
			published_dates = posts.dates('publication_start', 'year', order='DESC')
			available_years = [date.year for date in published_dates]

			sort_by = request.GET.get('sort_by', 'newest')
			selected_year = request.GET.get('year')

			if selected_year == 'all':
				pass
			elif selected_year:
				try:
					selected_year = int(selected_year)
					posts = posts.filter(publication_start__year=selected_year)
				except ValueError:
					selected_year = 'all'
			else:
				selected_year = 'all'

			if sort_by == 'oldest':
				posts = posts.order_by('publication_start')
			else:
				posts = posts.order_by('-publication_start')

			max_entry = getattr(settings, 'BLOGGING_MAX_ENTRY_PER_PAGE', 3)

			page = request.GET.get('page')
			paginator = Paginator(posts, max_entry)
			try:
				pages = paginator.page(page)
			except PageNotAnInteger:
				pages = paginator.page(1)
			except EmptyPage:
				pages = paginator.page(paginator.num_pages)

			context = {
				'nodes': pages,
				'page': {'title': tag, 'tagline': 'We learn from stolen stuff'},
				'max_entry': max_entry,
				'current_sort': sort_by,
				'selected_year': selected_year,
				'available_years': available_years,
			}
			return render(request, 'blogging/teaser.html', context)
		except ObjectDoesNotExist:
			raise Http404


class ContactUsView(BloggingBaseView):
	def get(self, request, *args, **kwargs):
		contact_type = request.GET.get('contact_type', None)
		name = ''
		email = ''
		if request.user.is_authenticated:
			User = request.user
			name = User.profile.get_profile_name()
			email = User.profile.get_email()

		if contact_type is None:
			contact_type = 'Queries'

		form = ContactForm(initial={'contact_type': contact_type, 'name': name, 'email': email})
		context = {'form': form}
		return render(request, 'blogging/contact_page.html', context)

	def post(self, request, *args, **kwargs):
		form = ContactForm(data=request.POST)
		if form.is_valid():
			subject = 'Contact mail from Aesthetic Blasphemy( ' + form.cleaned_data['contact_type'] + ' )'
			message = 'Name: ' + form.cleaned_data['name'] + '\n' + 'email: ' + form.cleaned_data['email'] + '\n Body: ' + form.cleaned_data['content']
			mail_admins(subject, message, fail_silently=True)
			form = ContactForm()
			context = {'success': True, 'form': form}
			return render(request, 'blogging/contact_page.html', context)
		else:
			logger.warning("Error in Contact form validation: %s", form.errors)
			context = {'form': form}
			return render(request, 'blogging/contact_page.html', context)


class BuildIndexView(BloggingBaseView):
	def get(self, request, *args, **kwargs):
		if request.headers.get('x-requested-with') == 'XMLHttpRequest':
			template = loader.get_template('blogging/includes/index.html')
			section = None
			try:
				parent = request.GET.get('section', None)
				if parent:
					section = BlogParent.objects.get(pk=parent)
			except:
				section = None

			context = {
				'nodes': BlogParent.objects.filter(~Q(title="Orphan")),
				'active': section
			}
			return HttpResponse(template.render(context))
		else:
			raise Http404


class TestCaseView(BloggingBaseView):
	def get(self, request, *args, **kwargs):
		template = loader.get_template('index_tree.html')
		course = BlogParent.objects.get(title='Course')
		Django = BlogParent.objects.get(title='Computer Science')

		context = {
			'nodes': course.get_descendants(include_self=True),
			'active': Django
		}
		return HttpResponse(template.render(context, request))


@method_decorator(group_required('Administrator'), name='dispatch')
class ManageView(BloggingBaseView):
	def get(self, request, *args, **kwargs):
		return self._handle_manage(request)

	def post(self, request, *args, **kwargs):
		action = request.POST.get('action')
		pks = request.POST.getlist("selection")
		if len(pks):
			objs = BlogContent.objects.filter(pk__in=pks)

			if action == 'Publish':
				for obj in objs:
					if not obj.published_flag:
						obj.published_flag = True
						obj.publication_start = timezone.now()
						obj.save()
			elif action == 'Unpublish':
				for obj in objs:
					if obj.published_flag:
						obj.published_flag = False
						obj.publication_start = None
						obj.save()
			elif action == 'Delete':
				for obj in objs:
					obj.delete()
			cache.clear()
		return self._handle_manage(request)

	def _handle_manage(self, request):
		try:
			sort = request.GET.get('sort', 'newest')
			articles = BlogContent.objects.all()

			if sort == 'newest':
				articles = articles.order_by('-create_date')
			elif sort == 'oldest':
				articles = articles.order_by('create_date')
			elif sort == 'title_asc':
				articles = articles.order_by('title')
			elif sort == 'title_desc':
				articles = articles.order_by('-title')
			elif sort == 'published':
				articles = articles.order_by('-published_flag', '-create_date')
			else:
				articles = articles.order_by('-create_date')

			page = request.GET.get('page')
			size = request.GET.get('size', 15)
			size = int(size)
			paginator = Paginator(articles, size, orphans=30)
			try:
				pages = paginator.page(page)
			except PageNotAnInteger:
				pages = paginator.page(1)
			except EmptyPage:
				pages = paginator.page(paginator.num_pages)
			
			actions = [
				{"name": "Publish", "help": "Promote selected articles"},
				{"name": "Unpublish", "help": "Unpublish selected articles"},
				{"name": "Delete", "help": "Delete selected articles"},
			]
			context = {
				"articles": pages,
				"actions": actions,
				"max_entry": getattr(settings, 'BLOGGING_MAX_ENTRY_PER_PAGE', 10),
				"current_sort": sort,
			}

			template = loader.get_template("blogging/manage.html")
			return HttpResponse(template.render(context, request))
		except Exception as exp:
			logger.error("Error in ManageView: %s", exp)
			raise Http404


def get_posts_for_section(section=None):
	"""
	Traverse the tree hierarchy for the section and return the posts for all the descendants.
	"""
	if section is not None:
		children = section.get_descendants(include_self=True)
		qs = Q()
		for child in children:
			qs |= Q(section=child)
		posts = BlogContent.published.filter(qs)
	else:
		posts = BlogContent.published.filter(
			Q(featured=True) | Q(featured__isnull=True, section__featured=True)
		)
	return posts


@method_decorator(login_required, name='dispatch')
@method_decorator(group_required('Administrator'), name='dispatch')
class ManageSectionsView(BloggingBaseView):
	def get(self, request, *args, **kwargs):
		sections = BlogParent.objects.all()
		page = request.GET.get('page')
		paginator = Paginator(sections, 15)
		try:
			pages = paginator.page(page)
		except PageNotAnInteger:
			pages = paginator.page(1)
		except EmptyPage:
			pages = paginator.page(paginator.num_pages)
		template = loader.get_template("blogging/manage_sections.html")
		context = {
			"sections": pages,
		}
		return HttpResponse(template.render(context, request))

	def post(self, request, *args, **kwargs):
		action = request.POST.get('action')
		section_id = request.POST.get('section_id')
		if action == 'Delete' and section_id:
			try:
				section = BlogParent.objects.get(pk=section_id)
				section.delete()
			except BlogParent.DoesNotExist:
				pass
		return HttpResponseRedirect(reverse('blogging:manage-sections'))


# Backward compatibility aliases for function-based views
content_type = ContentTypeView.as_view()
new_post = NewPostView.as_view()
edit_post = EditPostView.as_view()
edit_section = EditSectionView.as_view()
add_new_model = AddNewModelView.as_view()
section_index = SectionIndexView.as_view()
authors_list = AuthorsListView.as_view()
author_post = AuthorPostView.as_view()
archive = ArchiveView.as_view()
teaser = TeaserView.as_view()
detail = DetailView.as_view()
tagged_post = TaggedPostView.as_view()
ContactUs = ContactUsView.as_view()
BuildIndex = BuildIndexView.as_view()
testCase = TestCaseView.as_view()
manage = ManageView.as_view()
edit_content_type = EditContentTypeView.as_view()
manage_sections = ManageSectionsView.as_view()


