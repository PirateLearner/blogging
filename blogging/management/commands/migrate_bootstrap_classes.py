from django.core.management.base import BaseCommand
from blogging.models import BlogContent, BlogParent
from blogging.utils import translate_html_classes
import json

class Command(BaseCommand):
    help = 'Migrates legacy Bootstrap 4 classes to Bootstrap 5 inside the database content fields'

    def handle(self, *args, **options):
        # 1. Migrate BlogContent records
        blogs = BlogContent.objects.all()
        blog_updated = 0
        
        for blog in blogs:
            try:
                data_dict = json.loads(blog.data)
                modified = False
                new_data_dict = {}
                for key, val in data_dict.items():
                    if isinstance(val, str):
                        translated_val = translate_html_classes(val)
                        if translated_val != val:
                            modified = True
                        new_data_dict[key] = translated_val
                    else:
                        new_data_dict[key] = val
                
                if modified:
                    blog.data = json.dumps(new_data_dict)
                    blog.save()
                    blog_updated += 1
                    self.stdout.write(self.style.SUCCESS(f'Updated BlogContent ID {blog.id}: "{blog.title}"'))
            except Exception as e:
                # If not json, try direct translation
                try:
                    translated_val = translate_html_classes(blog.data)
                    if translated_val != blog.data:
                        blog.data = translated_val
                        blog.save()
                        blog_updated += 1
                        self.stdout.write(self.style.SUCCESS(f'Updated BlogContent ID {blog.id}: "{blog.title}"'))
                except Exception as ex:
                    self.stderr.write(self.style.ERROR(f'Failed to migrate BlogContent ID {blog.id}: {ex}'))
        
        # 2. Migrate BlogParent records
        parents = BlogParent.objects.all()
        parent_updated = 0
        for parent in parents:
            try:
                data_dict = json.loads(parent.data)
                modified = False
                new_data_dict = {}
                for key, val in data_dict.items():
                    if isinstance(val, str):
                        translated_val = translate_html_classes(val)
                        if translated_val != val:
                            modified = True
                        new_data_dict[key] = translated_val
                    else:
                        new_data_dict[key] = val
                if modified:
                    parent.data = json.dumps(new_data_dict)
                    parent.save()
                    parent_updated += 1
                    self.stdout.write(self.style.SUCCESS(f'Updated BlogParent ID {parent.id}: "{parent.title}"'))
            except Exception as e:
                try:
                    translated_val = translate_html_classes(parent.data)
                    if translated_val != parent.data:
                        parent.data = translated_val
                        parent.save()
                        parent_updated += 1
                        self.stdout.write(self.style.SUCCESS(f'Updated BlogParent ID {parent.id}: "{parent.title}"'))
                except Exception as ex:
                    self.stderr.write(self.style.ERROR(f'Failed to migrate BlogParent ID {parent.id}: {ex}'))

        self.stdout.write(self.style.SUCCESS(
            f'Migration completed. Updated {blog_updated} blog articles and {parent_updated} parent sections.'
        ))
