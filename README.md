# pi-blogging

Reusable Django blogging app with hierarchical sections (`django-mptt`), dynamic content-type schemas, EasyMDE Markdown editing, RSS feeds, sitemaps, and optional DRF endpoints.

## Installation

```bash
pip install pi-blogging
```

## Quick Setup

Add `blogging`, `meta_tags`, and their required apps to `INSTALLED_APPS`:

```python
INSTALLED_APPS = [
    ...
    "django.contrib.sites",
    "django.contrib.sitemaps",
    "django.contrib.humanize",
    "mptt",
    "taggit",
    "crispy_forms",
    "crispy_bootstrap5",
    "meta_tags",
    "blogging",
]
```

Mount `blogging.urls` in `urls.py`:

```python
path("blog/", include("blogging.urls", namespace="blogging")),
```
