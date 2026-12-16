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
                for ct_name, is_leaf in (('defaultsection', False), ('defaultblog', True)):
                    ct_obj, created = BlogContentType.objects.get_or_create(
                        content_type=ct_name,
                        defaults={'is_leaf': is_leaf, 'fields_schema': {'content': 'TextField'}},
                    )
                    if not created and not ct_obj.fields_schema:
                        ct_obj.fields_schema = {'content': 'TextField'}
                        ct_obj.save(update_fields=['fields_schema'])
                # Seed the 'Orphan' root section idempotently for posts created without a section.
                BlogParent = apps.get_model('blogging', 'BlogParent')
                if not BlogParent.objects.filter(title='Orphan').exists():
                    BlogParent.objects.create(title='Orphan', data='')
            except Exception as e:
                logger.error('Error creating default content types post-migrate: %s', e)
                raise

        post_migrate.connect(create_defaults, sender=self)