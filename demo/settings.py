"""
Django settings for the demo project hosting the standalone blogging plugin.

The database stays SQLite; tests run against a separate in-memory database
so they never touch db.sqlite3.
"""

import os
import sys

# Build paths inside the project like this: os.path.join(BASE_DIR, ...)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECT_APP_DIR = os.path.dirname(os.path.abspath(__file__))


# Quick-start development settings - unsuitable for production
# See https://docs.djangoproject.com/en/6.1/howto/deployment/checklist/

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = '1azefrrr6mygr4c8sa!1r0%ku$e&bj@(tu6*sx*k40cesg+pnh'

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = True

ALLOWED_HOSTS = ["127.0.0.1", "localhost"]


# Application definition

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # Required by the blogging plugin
    'django.contrib.humanize',
    'django.contrib.sites',
    'django.contrib.sitemaps',
    'mptt',
    'taggit',
    'crispy_forms',
    'crispy_bootstrap5',
    'rest_framework',
    # Project apps
    'meta_tags',
    'blogging.apps.BloggingConfig',
]

SITE_ID = 1

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'demo.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [os.path.join(PROJECT_APP_DIR, "templates")],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.template.context_processors.i18n',
                'django.template.context_processors.static',
                'django.template.context_processors.tz',
                'django.contrib.messages.context_processors.messages',
                'django.template.context_processors.media',
                'django.template.context_processors.csrf',
                'demo.context_processors.site_processor',
                'demo.context_processors.getvars',
            ],
        },
    },
]

WSGI_APPLICATION = 'demo.wsgi.application'


# Database
# https://docs.djangoproject.com/en/6.1/ref/settings/#databases

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': os.path.join(BASE_DIR, 'db.sqlite3'),
    }
}


# Password validation
# https://docs.djangoproject.com/en/6.1/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# Internationalization
# https://docs.djangoproject.com/en/6.1/topics/i18n/

LANGUAGE_CODE = 'en-us'

TIME_ZONE = 'UTC'

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/6.1/howto/static-files/

STATIC_URL = '/static/'
STATICFILES_DIRS = [os.path.join(PROJECT_APP_DIR, "static"),]

MEDIA_URL = '/media/'
MEDIA_ROOT = os.path.join(PROJECT_APP_DIR, "media")

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


# --- Blogging plugin settings -------------------------------------------
# All are read by the app via getattr() with sensible defaults; these values
# mirror the host project's configuration.

BLOGGING_MAX_ENTRY_PER_PAGE = 5
BLOGGING_CSS_FRAMEWORK = 'bootstrap5'
BLOGGING_USE_REVERSION = False  # Set True and add 'reversion' to INSTALLED_APPS to enable

# Site branding — read directly by blogging/views.py (feeds/teasers).
SITE_TITLE = 'Demo Blogging'
SITE_TAGLINE = 'a standalone Django blogging plugin'

CONTACT_EMAIL = 'admin@example.com'
DEFAULT_FROM_EMAIL = 'webmaster@example.com'
EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'

LOGIN_URL = '/accounts/login/'
LOGIN_REDIRECT_URL = '/'
LOGOUT_REDIRECT_URL = '/'

# --- Crispy forms (bootstrap5 pack, used by the content forms) ----------

CRISPY_ALLOWED_TEMPLATE_PACKS = "bootstrap5"
CRISPY_TEMPLATE_PACK = "bootstrap5"

# --- meta_tags app settings (all optional; demo defaults) ---------------

META_SITE_PROTOCOL = 'http'
META_SITE_DOMAIN = 'localhost:8000'
META_SITE_NAME = 'Demo Blogging'
META_USE_OG_PROPERTIES = True
META_USE_TWITTER_PROPERTIES = True
META_USE_SITES = True

# --- Cache (the plugin's cached_view decorator needs a cache backend) ---

CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
        'LOCATION': 'blogging-demo-cache',
        'TIMEOUT': 300,
        'OPTIONS': {'MAX_ENTRIES': 300},
    }
}

REST_FRAMEWORK = {
    # Use Django's standard `django.contrib.auth` permissions,
    # or allow read-only access for unauthenticated users.
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.DjangoModelPermissionsOrAnonReadOnly'
    ]
}

# The blogging URL namespace is included twice (at the project root and under
# /blog/, mirroring the host project). Both includes are identical, so
# reverse() always resolves correctly — the W005 warning is expected.
SILENCED_SYSTEM_CHECKS = ['urls.W005']

# Tests run against a separate in-memory database so they never touch db.sqlite3.
if 'test' in sys.argv:
    DATABASES['default'] = {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }
