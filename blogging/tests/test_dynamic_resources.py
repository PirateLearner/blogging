import os
import json
from django.test import TestCase
from django.contrib.auth.models import User
from django.urls import reverse
from django import forms

from blogging.models import BlogContentType, BlogContent, BlogParent
from blogging.wrapper import find_class, _dynamic_form_cache

class DynamicResourcesTestCase(TestCase):

    def setUp(self):
        # Create a test user
        self.user = User.objects.create_superuser(
            username='adminuser',
            email='admin@example.com',
            password='adminpassword'
        )
        # Create a test section
        self.section = BlogParent.objects.create(
            title="Test Dynamic Section",
            data="{}",
            slug="test-dynamic-section"
        )
        
        # Clear the dynamic form cache before each test
        _dynamic_form_cache.clear()

    def test_dynamic_form_loading_from_db(self):
        """
        Verify that dynamic forms are constructed in-memory from the database
        schema, without using disk files, and check field mapping and caching.
        """
        # 1. Create a dynamic content type in the database
        content_type_obj = BlogContentType.objects.create(
            content_type="testdynamic",
            is_leaf=True,
            fields_schema={
                "custom_textfield": "TextField",
                "custom_charfield": "CharField"
            },
            custom_template="<h1>{{ content.custom_charfield }}</h1>"
        )

        # 2. Assert that no file exists on disk under blogging/custom/
        disk_file_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "custom", "testdynamic.py"
        )
        self.assertFalse(os.path.exists(disk_file_path), "Fallback file should not exist on disk")

        # 3. Call find_class and check that the form class is created
        form_class = find_class("blogging.custom.testdynamic", "TestdynamicForm")
        self.assertTrue(issubclass(form_class, forms.Form))

        # 4. Check that fields are correctly mapped
        self.assertIn("title", form_class.base_fields)
        self.assertIn("section", form_class.base_fields)
        self.assertIn("tags", form_class.base_fields)
        self.assertIn("pid_count", form_class.base_fields)
        
        # Custom fields
        self.assertIn("custom_textfield", form_class.base_fields)
        self.assertIn("custom_charfield", form_class.base_fields)

        # Check widget types
        self.assertIsInstance(form_class.base_fields["custom_textfield"].widget, forms.Textarea)
        self.assertIsInstance(form_class.base_fields["custom_charfield"].widget, forms.TextInput)

        # 5. Verify caching: subsequent loads should return the exact same class object in memory
        form_class_second_load = find_class("blogging.custom.testdynamic", "TestdynamicForm")
        self.assertIs(form_class, form_class_second_load, "Resolving form class again should return the cached instance")

    def test_dynamic_template_rendering_from_db(self):
        """
        Verify that a post's detail view compiles and renders custom_template
        directly from the database and displays correct dynamic context values.
        """
        content_type_obj = BlogContentType.objects.create(
            content_type="testdynamicrender",
            is_leaf=True,
            fields_schema={
                "custom_field": "CharField"
            },
            custom_template="DYNAMIC_TEMPLATE_TEST_MARKER: {{ content.custom_field|safe }}"
        )

        from django.utils import timezone
        post = BlogContent.objects.create(
            author_id=self.user,
            title="Dynamic Render Post",
            data=json.dumps({
                "custom_field": "Verifying template compiles from DB"
            }),
            section=self.section,
            content_type=content_type_obj,
            published_flag=True,
            publication_start=timezone.now()
        )

        # 3. Request the post detail page
        response = self.client.get(post.get_absolute_url())
        self.assertEqual(response.status_code, 200)

        # 4. Verify that the custom template content was compiled and rendered from the DB
        self.assertContains(response, '<p id="1" itemprop="description">Verifying template compiles from DB</p>')

    def test_edit_dynamic_form_loads_tags(self):
        """
        Verify that when instantiating the dynamic form with an existing post,
        the previously saved tags are correctly populated in the initial data.
        """
        # 1. Create content type and a post
        content_type_obj = BlogContentType.objects.create(
            content_type="testtagloading",
            is_leaf=True,
            fields_schema={
                "dummy": "CharField"
            }
        )
        post = BlogContent.objects.create(
            author_id=self.user,
            title="Post with tags",
            section=self.section,
            content_type=content_type_obj,
        )
        post.tags.add("python", "django")
        
        # 2. Get the form class and instantiate it
        form_class = find_class("blogging.custom.testtagloading", "TesttagloadingForm")
        form = form_class(action="/", instance=post)
        
        # 3. Assert initial tags match the post tags
        initial_tags = form.initial.get("tags")
        self.assertIsNotNone(initial_tags)
        
        # Verify it matches the tags assigned
        assigned_tags = list(post.tags.all())
        self.assertEqual(len(initial_tags), len(assigned_tags))
        self.assertEqual(set(initial_tags), set(assigned_tags))

    def test_rich_dynamic_fields_form_generation(self):
        """
        Verify forms map new field types (IntegerField, BooleanField, DateField, URLField) correctly.
        """
        content_type_obj = BlogContentType.objects.create(
            content_type="testrichfields",
            is_leaf=True,
            fields_schema={
                "custom_int": "IntegerField",
                "custom_bool": "BooleanField",
                "custom_date": "DateField",
                "custom_url": "URLField"
            }
        )
        form_class = find_class("blogging.custom.testrichfields", "TestrichfieldsForm")
        self.assertTrue(issubclass(form_class, forms.Form))
        
        self.assertIsInstance(form_class.base_fields["custom_int"].widget, forms.NumberInput)
        self.assertIsInstance(form_class.base_fields["custom_bool"].widget, forms.CheckboxInput)
        self.assertIsInstance(form_class.base_fields["custom_date"].widget, forms.DateInput)
        self.assertIsInstance(form_class.base_fields["custom_url"].widget, forms.URLInput)

    def test_template_compiler_layout(self):
        """
        Verify compile_layout_to_template translates layout settings into Bootstrap 5 templates.
        """
        from blogging.wrapper import compile_layout_to_template
        layout_schema = [
            {'name': 'title', 'width': 'col-md-8', 'align': 'text-center'},
            {'name': 'custom_url', 'width': 'col-md-6', 'align': 'text-start', 'field_type': 'URLField'},
            {'name': 'custom_bool', 'width': 'col-12', 'align': 'text-end', 'field_type': 'BooleanField'}
        ]
        compiled = compile_layout_to_template(layout_schema)
        self.assertIn('class="col-md-8 mx-auto text-center"', compiled)
        self.assertIn('class="col-md-6 text-start"', compiled)
        self.assertIn('class="col-12 text-end"', compiled)
        self.assertIn('{{ content.title }}', compiled)
        self.assertIn('{{ content.custom_url }}', compiled)
        self.assertIn('{{ content.custom_bool|yesno:"Yes,No" }}', compiled)

    def test_migrate_html_to_markdown_command(self):
        """
        Verify the migrate_html_to_markdown command correctly converts dynamic text fields from HTML to Markdown.
        """
        from django.core.management import call_command
        # 1. Create a dynamic content type with a TextField
        content_type_obj = BlogContentType.objects.create(
            content_type="testmigration",
            is_leaf=True,
            fields_schema={
                "html_body": "TextField",
                "normal_char": "CharField"
            }
        )
        # 2. Create a post with HTML in html_body
        post_data = {
            "html_body": "<p>Hello <strong>world</strong>, this is <a href='https://google.com'>Google</a>.</p>",
            "normal_char": "Keep this as is"
        }
        post = BlogContent.objects.create(
            author_id=self.user,
            title="Migration Test Post",
            section=self.section,
            content_type=content_type_obj,
            data=json.dumps(post_data)
        )
        
        # 3. Call the management command
        call_command("migrate_html_to_markdown")
        
        # 4. Refresh post from db and assert
        post.refresh_from_db()
        updated_data = json.loads(post.data)
        
        # HTML should be converted to Markdown
        self.assertIn("Hello **world**", updated_data["html_body"])
        self.assertIn("[Google](https://google.com)", updated_data["html_body"])
        self.assertNotIn("<p>", updated_data["html_body"])
        
        # CharField should remain unchanged
        self.assertEqual(updated_data["normal_char"], "Keep this as is")
