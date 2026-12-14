'''
Created on 23-Jun-2016

@author: craft
'''
import logging
from django.apps import AppConfig
from django.apps import apps
from django.db.models.signals import post_migrate

logger = logging.getLogger(__name__)

class BloggingConfig(AppConfig):
    name = 'blogging'
    verbose_name = "Blogging App."
    
    def ready(self):
        def create_defaults(sender, **kwargs):
            try:
                BlogContentType = apps.get_model('blogging', 'BlogContentType')
                if not BlogContentType.objects.filter(content_type='defaultsection').exists():
                    BlogContentType.objects.create(content_type='defaultsection', is_leaf=False)
                if not BlogContentType.objects.filter(content_type='defaultblog').exists():
                    BlogContentType.objects.create(content_type='defaultblog', is_leaf=True)
                # Seed the 'Orphan' root section idempotently for posts created without a section.
                BlogParent = apps.get_model('blogging', 'BlogParent')
                if not BlogParent.objects.filter(title='Orphan').exists():
                    BlogParent.objects.create(title='Orphan', data='')
            except Exception as e:
                logger.error('Error creating default content types post-migrate: %s', e)
                raise

        post_migrate.connect(create_defaults, sender=self)