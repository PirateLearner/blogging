"""
Project-level context processors for the demo project.

Ported from the host project's ``aestheticBlasphemy.context_processors`` so
the standalone blogging plugin stays self-contained. ``site_processor``
provides the template context the plugin's base template and feeds rely on
(``site``, ``contact_email``, ``feed_meta``); ``getvars`` preserves GET
variables across pagination links.
"""
from django.contrib.sites.shortcuts import get_current_site
from django.utils.functional import SimpleLazyObject

from django.urls import reverse
from django.conf import settings
from meta_tags.views import Meta


def site_processor(request):
    return {
        'site': SimpleLazyObject(lambda: get_current_site(request)),
        'site_title': getattr(settings, 'SITE_TITLE', 'Blogging Demo'),
        'site_tagline': getattr(settings, 'SITE_TAGLINE', ''),
        'contact_email': getattr(settings, 'CONTACT_EMAIL', 'admin@example.com'),
        'feed_meta': Meta(title=None,
                          description=None,
                          section=None,
                          url=None,
                          image=None,
                          author=None,
                          date_time=None,
                          object_type=None,
                          keywords=None,
                          feed_list=[{'url': reverse('blogging:latest-posts-feed'),
                                      'title': 'Blog Post Feed'}]
                          )
    }


def getvars(request):
    """
    Builds a GET variables string to be used in template links like pagination
    when persistence of the GET vars is needed.
    """
    variables = request.GET.copy()

    if 'page' in variables:
        del variables['page']

    return {'getvars': '&{0}'.format(variables.urlencode())}
