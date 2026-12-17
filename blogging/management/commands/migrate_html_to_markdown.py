import json
import logging
from django.core.management.base import BaseCommand
from blogging.models import BlogContent, BlogParent
import markdownify

logger = logging.getLogger(__name__)

class Command(BaseCommand):
    help = "Migrate HTML data in custom dynamic TextFields to Markdown format using markdownify."

    def handle(self, *args, **options):
        self.stdout.write("Starting migration of HTML fields to Markdown...")

        # 1. Migrate BlogContent instances
        blog_contents = BlogContent.objects.all()
        contents_updated = 0
        for blog in blog_contents:
            if not blog.content_type or not blog.content_type.fields_schema:
                continue

            try:
                json_data = json.loads(blog.data) if blog.data else {}
            except ValueError:
                self.stderr.write(f"Could not parse JSON data for BlogContent ID {blog.id}")
                continue

            updated = False
            for field_name, field_type in blog.content_type.fields_schema.items():
                if field_type == 'TextField' and field_name in json_data:
                    html_val = json_data[field_name]
                    if html_val and isinstance(html_val, str):
                        # Convert to markdown
                        markdown_val = markdownify.markdownify(html_val, heading_style="ATX").strip()
                        # Save
                        json_data[field_name] = markdown_val
                        updated = True

            if updated:
                blog.data = json.dumps(json_data)
                blog.save()
                contents_updated += 1

        self.stdout.write(self.style.SUCCESS(f"Successfully migrated {contents_updated} BlogContent instances to Markdown."))

        # 2. Migrate BlogParent (Sections) instances
        blog_parents = BlogParent.objects.all()
        parents_updated = 0
        for parent in blog_parents:
            if not parent.content_type or not parent.content_type.fields_schema:
                continue

            try:
                json_data = json.loads(parent.data) if parent.data else {}
            except ValueError:
                self.stderr.write(f"Could not parse JSON data for BlogParent ID {parent.id}")
                continue

            updated = False
            for field_name, field_type in parent.content_type.fields_schema.items():
                if field_type == 'TextField' and field_name in json_data:
                    html_val = json_data[field_name]
                    if html_val and isinstance(html_val, str):
                        # Convert to markdown
                        markdown_val = markdownify.markdownify(html_val, heading_style="ATX").strip()
                        # Save
                        json_data[field_name] = markdown_val
                        updated = True

            if updated:
                parent.data = json.dumps(json_data)
                parent.save()
                parents_updated += 1

        self.stdout.write(self.style.SUCCESS(f"Successfully migrated {parents_updated} BlogParent (Section) instances to Markdown."))
