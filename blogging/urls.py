from django.urls import path, re_path
from django.views.decorators.cache import cache_page
from django.views.decorators.vary import vary_on_cookie

import blogging.views as view
from blogging.feeds import LatestBlogEntiresFeed

app_name="blogging"

def cached_view(timeout):
    def decorator(view_func):
        return cache_page(timeout)(vary_on_cookie(view_func))
    return decorator

urlpatterns = [
    path('', cached_view(900)(view.teaser), {'slug':None}, name='view-posts-by-section'),

    re_path(r'^sections/(?P<slug>.*)/?$', cached_view(900)(view.section_index), name='view-sections'),
    re_path(r'^edit-section/(?P<section_id>\d+)/$', view.edit_section, name='edit-section'),

    path('contact/', cached_view(900)(view.ContactUs), name='contact-us'),

    path('create-post/', view.new_post, name='create-post'),
    re_path(r'^edit-post/(?P<post_id>\d+)/$', view.edit_post, name='edit-post'),

    path('content-type/', view.content_type, name='content-type'),
    path('content-type/<int:pk>/edit/', view.edit_content_type, name='edit-content-type'),
    path('manage-sections/', view.manage_sections, name='manage-sections'),
    path('get-index/', view.BuildIndex, name='build-index'),
    re_path(r'^add-model/(?P<model_name>[\w.+-/]+)/$', view.add_new_model, name='add-model-content-type'),

    path('author/', cached_view(900)(view.authors_list), name='author-list'),
    re_path(r'^author/(?P<slug>[\w.@+-]+)/(?P<post_id>\d+)$', cached_view(900)(view.author_post), name='author-posts'),

    path('tag/<str:tag>/', cached_view(900)(view.tagged_post), name='tagged-posts'),
    path('manage/', view.manage , name='manage_articles'),

    path('feed/', LatestBlogEntiresFeed(), name='latest-posts-feed'),

    re_path(r'^(?P<slug>[a-z0-9.+-/]+)/(?P<post_id>\d+)/?$', cached_view(900)(view.detail), name='view-post-detail'),

    re_path(r'^(?P<year>\d{4})/$', cached_view(900)(view.archive), name='archive-year'),
    re_path(r'^(?P<year>\d{4})/(?P<month>\d{1,2})/$', cached_view(900)(view.archive), name='archive-month'),
    re_path(r'^(?P<year>\d{4})/(?P<month>\d{1,2})/(?P<day>\d{1,2})/$', cached_view(900)(view.archive), name='archive-day'),
    re_path(r'^(?P<slug>[a-z0-9.+-/]+)/$', cached_view(900)(view.teaser), name='view-posts-by-section'),
]

