"""demo URL Configuration

The blogging plugin is mounted both at the project root and under /blog/,
mirroring the host project's layout. All plugin routes live under the
``blogging`` namespace.
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth.views import LoginView, LogoutView
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path

from blogging.sitemaps import BlogParentSitemap, BlogSitemap

sitemaps = {
    'blog': BlogSitemap,
    'sections': BlogParentSitemap,
}

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/login/', LoginView.as_view(), name='login'),
    path('accounts/logout/', LogoutView.as_view(), name='logout'),
    path('rest/', include('demo.rest.urls')),
    path('sitemap.xml', sitemap, {'sitemaps': sitemaps}, name='sitemaps'),
    path('blog/', include('blogging.urls', namespace='blogging')),
    path('', include('blogging.urls', namespace='blogging')),
]

# Serve media files during development.
# This is only needed when using runserver.
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
