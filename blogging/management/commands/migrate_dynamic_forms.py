import os
import json
import importlib
from django import forms
from django.core.management.base import BaseCommand
from blogging.models import BlogContentType

class Command(BaseCommand):
    help = 'Migrates dynamic form configurations and templates from disk to the database'

    def handle(self, *args, **options):
        content_types = BlogContentType.objects.all()
        for ct in content_types:
            name = ct.content_type.lower()
            self.stdout.write(f"Migrating ContentType: {name}...")

            # 1. Migrate Template
            template_path = os.path.join(
                os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                "templates", "blogging", "includes", f"{name}.html"
            )
            if os.path.exists(template_path):
                with open(template_path, 'r', encoding='utf-8') as f:
                    template_content = f.read()
                ct.custom_template = template_content
                self.stdout.write(f"  Loaded template from disk ({len(template_content)} chars)")
            else:
                self.stdout.write(f"  No template file found at {template_path}")

            # 2. Migrate Fields Schema
            module_name = f"blogging.custom.{name}"
            class_name = f"{name.capitalize()}Form"
            try:
                m = importlib.import_module(module_name)
                c = getattr(m, class_name)
                
                fields_schema = {}
                for field_name, field_obj in c.base_fields.items():
                    if field_name not in ['title', 'pid_count', 'section', 'parent', 'tags']:
                        if isinstance(field_obj.widget, forms.Textarea):
                            fields_schema[field_name] = 'TextField'
                        else:
                            fields_schema[field_name] = 'CharField'
                
                ct.fields_schema = fields_schema
                self.stdout.write(f"  Loaded fields schema from disk: {json.dumps(fields_schema)}")
            except (ImportError, AttributeError) as e:
                self.stdout.write(f"  Could not load form class from {module_name}: {e}")

            # Save the updated ContentType
            ct.save()
            self.stdout.write(f"Successfully migrated {name}.\n")
