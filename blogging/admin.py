from django.conf import settings
from django.contrib import admin
from blogging.models import BlogParent, BlogContentType, BlogContent

if getattr(settings, 'BLOGGING_USE_REVERSION', False):
    from reversion.admin import VersionAdmin as _BaseAdmin
else:
    _BaseAdmin = admin.ModelAdmin


def mark_published(modeladmin, request, queryset):
    queryset.update(published_flag=True)


mark_published.short_description = "Mark selected content as published"


class ParentAdmin(_BaseAdmin):
    fieldsets = [
        ('', {'fields': ['title', 'parent', 'slug', 'data', 'content_type', 'template_choice', 'featured']}),
    ]
    list_display = ('title', 'parent', 'featured')
    list_filter = ['parent', 'featured']
    search_fields = ['title']
    ordering = ['title']
    prepopulated_fields = {'slug': ('title',)}


class ContentAdmin(_BaseAdmin):
    list_display = ('title', 'create_date', 'published_flag', 'publication_start')
    list_filter = ['create_date', 'published_flag']
    search_fields = ['title']
    ordering = ['title']
    actions = [mark_published]
    prepopulated_fields = {'slug': ('title',)}
    fieldsets = [
        ('Info', {'fields': ['title', 'slug', 'data', 'publication_start']}),
        ('Other', {'fields': ['section', 'author_id', 'published_flag', 'special_flag', 'featured', 'content_type', 'tags']}),
    ]


admin.site.register(BlogParent, ParentAdmin)
admin.site.register(BlogContentType)
admin.site.register(BlogContent, ContentAdmin)
