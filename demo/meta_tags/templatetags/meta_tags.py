import json
from django import template
from django.utils.html import format_html
from django.utils.safestring import mark_safe

register = template.Library()


@register.simple_tag
def generic_prop(namespace, name, value):
    """Generic property setter that allows creating custom namespaced meta tags."""
    if not value:
        return ''
    return format_html('<meta property="{}:{}" content="{}">', namespace, name, value)


@register.simple_tag
def generic_prop_list(namespace, name, lst):
    """Generic property setter for a list of values."""
    if not lst:
        return ''
    return format_html('<meta property="{}:{}" content="{}">', namespace, name, ' '.join(str(x) for x in lst))


@register.simple_tag
def og_prop(name, value):
    if not value:
        return ''
    return format_html('<meta property="og:{}" content="{}">', name, value)


@register.simple_tag
def og_prop_list(name, lst):
    try:
        return format_html('<meta property="og:{}" content="{}">', name, ' '.join(str(x) for x in lst))
    except Exception:
        return ''


@register.simple_tag
def twitter_prop(name, value):
    if not value:
        return ''
    return format_html('<meta name="twitter:{}" content="{}">', name, value)


@register.simple_tag
def googleplus_prop(name, value):
    # Deprecated; kept as no-op for backwards template compatibility
    return ''


@register.simple_tag
def googleplus_html_scope(value):
    return ''


@register.simple_tag
def meta_tags(name, value):
    if not value:
        return ''
    return format_html('<meta name="{}" content="{}">', name, value)


@register.simple_tag
def meta_rel_tags(name, value):
    if not value:
        return ''
    return format_html('<link rel="{}" href="{}" />', name, value)


@register.simple_tag
def meta_tag_list(name, lst):
    try:
        return format_html('<meta name="{}" content="{}">', name, ', '.join(str(x) for x in lst))
    except Exception:
        return ''


@register.simple_tag
def meta_tag_feed(feed):
    try:
        return format_html(
            '<link rel="alternate" type="application/rss+xml" title="{}" href="{}" />',
            feed['title'],
            feed['url'],
        )
    except Exception:
        return ''


@register.simple_tag
def json_ld_script(meta):
    """Renders a safe Schema.org JSON-LD <script> block when meta provides structured data."""
    if not meta or not hasattr(meta, 'to_json_ld'):
        return ''
    payload = meta.to_json_ld()
    if not payload:
        return ''
    safe_json = json.dumps(payload, ensure_ascii=False).replace('</', '<\\/')
    return mark_safe(f'<script type="application/ld+json">{safe_json}</script>')
