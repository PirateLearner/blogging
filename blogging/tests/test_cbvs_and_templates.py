import json
from django.test import TestCase
from django.contrib.auth.models import User, Group
from django.urls import reverse
from django.utils import timezone
from blogging.models import BlogContentType, BlogContent, BlogParent

class CBVsAndTemplatesTestCase(TestCase):

    def setUp(self):
        # Create groups if they don't exist
        self.admin_group, _ = Group.objects.get_or_create(name='Administrator')
        self.author_group, _ = Group.objects.get_or_create(name='Author')
        self.editor_group, _ = Group.objects.get_or_create(name='Editor')

        # Create users
        self.admin_user = User.objects.create_superuser(
            username='adminuser',
            email='admin@example.com',
            password='adminpassword'
        )
        self.admin_user.groups.add(self.admin_group)

        self.author_user = User.objects.create_user(
            username='authoruser',
            email='author@example.com',
            password='authorpassword'
        )
        self.author_user.groups.add(self.author_group)

        self.anonymous_user = User.objects.create_user(
            username='regularuser',
            email='regular@example.com',
            password='regularpassword'
        )

        # Create content types
        self.content_type = BlogContentType.objects.create(
            content_type="article",
            is_leaf=True,
            fields_schema={"body": "TextField"}
        )
        self.section_content_type = BlogContentType.objects.create(
            content_type="sectiontype",
            is_leaf=False,
            fields_schema={"dummy": "CharField"}
        )

        # Create parent section
        self.parent_section = BlogParent.objects.create(
            title="Parent Section",
            data="{}",
            content_type=self.section_content_type
        )

        # Create child section
        self.child_section = BlogParent.objects.create(
            title="Child Section",
            parent=self.parent_section,
            data="{}",
            content_type=self.section_content_type
        )

    def test_cbv_views_status_codes_anonymous(self):
        # Public views should return 200
        response = self.client.get(reverse('blogging:view-posts-by-section'))
        self.assertEqual(response.status_code, 200)

        response = self.client.get(reverse('blogging:view-sections', kwargs={'slug': 'parent-section'}))
        self.assertEqual(response.status_code, 200)

        response = self.client.get(reverse('blogging:contact-us'))
        self.assertEqual(response.status_code, 200)

        # Protected views should redirect to login (302)
        response = self.client.get(reverse('blogging:content-type'))
        self.assertEqual(response.status_code, 302)

        response = self.client.get(reverse('blogging:create-post'))
        self.assertEqual(response.status_code, 302)

    def test_cbv_views_status_codes_authenticated_admin(self):
        self.client.force_login(self.admin_user)
        # Remove admin_user from Author group because user_logged_in signal adds them automatically
        self.admin_user.groups.remove(self.author_group)

        response = self.client.get(reverse('blogging:content-type'))
        self.assertEqual(response.status_code, 200)

        response = self.client.get(reverse('blogging:manage_articles'))
        self.assertEqual(response.status_code, 200)

    def test_dynamic_template_choices_and_inheritance(self):
        # 1. By default, both sections should yield 'blogroll'
        self.assertEqual(self.parent_section.get_template_choice(), 'blogroll')
        self.assertEqual(self.child_section.get_template_choice(), 'blogroll')

        # 2. Update parent to 'grid'
        self.parent_section.template_choice = 'grid'
        self.parent_section.save()

        # Reload objects from DB
        self.parent_section.refresh_from_db()
        self.child_section.refresh_from_db()

        self.assertEqual(self.parent_section.get_template_choice(), 'grid')
        self.assertEqual(self.child_section.get_template_choice(), 'grid')  # Inherited

        # 3. Override child with 'carousel'
        self.child_section.template_choice = 'carousel'
        self.child_section.save()
        self.child_section.refresh_from_db()

        self.assertEqual(self.parent_section.get_template_choice(), 'grid')
        self.assertEqual(self.child_section.get_template_choice(), 'carousel')  # Overridden

    def test_teaser_view_renders_correct_template_layouts(self):
        now_time = timezone.now()

        # Create a post in each section with publication_start set so they are published
        post_parent = BlogContent.objects.create(
            author_id=self.admin_user,
            title="Parent Post",
            data=json.dumps({"body": "Parent post body content"}),
            section=self.parent_section,
            content_type=self.content_type,
            published_flag=True,
            publication_start=now_time
        )

        post_child = BlogContent.objects.create(
            author_id=self.admin_user,
            title="Child Post",
            data=json.dumps({"body": "Child post body content"}),
            section=self.child_section,
            content_type=self.content_type,
            published_flag=True,
            publication_start=now_time
        )

        # 1. Default template choice: blogroll
        response = self.client.get(self.parent_section.get_content_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'teaser-list')  # Class inside teaser_list.html
        self.assertNotContains(response, 'sectionCarousel')

        # 2. Grid template choice
        self.parent_section.template_choice = 'grid'
        self.parent_section.save()
        from django.core.cache import cache
        cache.clear()
        response = self.client.get(self.parent_section.get_content_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'card-hover-effect')  # Class inside grid_list.html

        # 3. Carousel template choice (on child section)
        self.child_section.template_choice = 'carousel'
        self.child_section.save()
        cache.clear()
        response = self.client.get(self.child_section.get_content_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'sectionCarousel')  # Element inside carousel_list.html

    def test_edit_content_type_get_permissions(self):
        # 1. Anonymous user should be redirected to login
        url = reverse('blogging:edit-content-type', kwargs={'pk': self.content_type.pk})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)

        # 2. Author (non-administrator) should get 403 Forbidden
        self.client.force_login(self.author_user)
        # Remove groups other than Author
        self.author_user.groups.add(self.author_group)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)

        # 3. Admin user should get 200 OK
        self.client.force_login(self.admin_user)
        self.admin_user.groups.remove(self.author_group)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'blogging/edit_content_type.html')

    def test_edit_content_type_post_success(self):
        self.client.force_login(self.admin_user)
        self.admin_user.groups.remove(self.author_group)

        url = reverse('blogging:edit-content-type', kwargs={'pk': self.content_type.pk})
        post_data = {
            'custom_template': '<h1>{{ title }}</h1><p>{{ subtitle }}</p>',
            'new_field_name': 'Sub Title',
            'new_field_type': 'CharField'
        }
        
        response = self.client.post(url, data=post_data)
        # Should redirect back to content-type manager view
        self.assertRedirects(response, reverse('blogging:content-type'))

        # Reload from DB and verify updates
        self.content_type.refresh_from_db()
        self.assertEqual(self.content_type.custom_template, '<h1>{{ title }}</h1><p>{{ subtitle }}</p>')
        self.assertIn('sub_title', self.content_type.fields_schema)
        self.assertEqual(self.content_type.fields_schema['sub_title'], 'CharField')

    def test_delete_content_type_post_admin(self):
        self.client.force_login(self.admin_user)
        self.admin_user.groups.remove(self.author_group)

        # Create a dummy content type to delete
        dummy_content_type = BlogContentType.objects.create(
            content_type="tobedeleted",
            is_leaf=True,
            fields_schema={}
        )
        dummy_id = dummy_content_type.id

        url = reverse('blogging:content-type')
        post_data = {
            'ContentType': dummy_id,
            'submit': 'delete'
        }
        
        response = self.client.post(url, data=post_data)
        self.assertRedirects(response, url)

        # Verify it is deleted from the DB
        self.assertFalse(BlogContentType.objects.filter(id=dummy_id).exists())

    def test_delete_content_type_post_forbidden(self):
        # Force login with author_user (regular non-staff user)
        self.client.force_login(self.author_user)
        self.author_user.groups.add(self.author_group)

        # Create a dummy content type
        dummy_content_type = BlogContentType.objects.create(
            content_type="shouldnotbedeleted",
            is_leaf=True,
            fields_schema={}
        )
        dummy_id = dummy_content_type.id

        url = reverse('blogging:content-type')
        post_data = {
            'ContentType': dummy_id,
            'submit': 'delete'
        }
        
        response = self.client.post(url, data=post_data)
        # Verify status is 403 Forbidden since author is not a staff member
        self.assertEqual(response.status_code, 403)

        # Verify content type still exists
        self.assertTrue(BlogContentType.objects.filter(id=dummy_id).exists())

    def test_manage_sections_get_permissions(self):
        url = reverse('blogging:manage-sections')
        
        # 1. Anonymous user should be redirected to login
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)

        # 2. Author (non-administrator) should get 403 Forbidden
        self.client.force_login(self.author_user)
        self.author_user.groups.add(self.author_group)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)

        # 3. Admin user should get 200 OK
        self.client.force_login(self.admin_user)
        self.admin_user.groups.remove(self.author_group)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'blogging/manage_sections.html')

    def test_manage_sections_post_delete(self):
        self.client.force_login(self.admin_user)
        self.admin_user.groups.remove(self.author_group)

        # Create a dummy section to delete
        dummy_section = BlogParent.objects.create(
            title="Dummy Section For Deletion",
            data="{}",
            content_type=self.content_type
        )
        dummy_id = dummy_section.id

        url = reverse('blogging:manage-sections')
        post_data = {
            'action': 'Delete',
            'section_id': dummy_id
        }

        response = self.client.post(url, data=post_data)
        self.assertRedirects(response, url)

        # Verify it is deleted from the DB
        self.assertFalse(BlogParent.objects.filter(id=dummy_id).exists())

    def test_edit_section_set_parent_none(self):
        self.client.force_login(self.admin_user)
        self.admin_user.groups.remove(self.author_group)

        # Ensure child_section starts with a parent
        self.assertEqual(self.child_section.parent, self.parent_section)

        url = reverse('blogging:edit-section', kwargs={'section_id': self.child_section.id})
        
        # Post form data with parent set to empty string (None)
        post_data = {
            'title': 'Updated Child Section Title',
            'parent': '',
            'template_choice': 'carousel',
            'submit': 'Publish'
        }

        response = self.client.post(url, data=post_data)
        # Should redirect to section's detail view
        self.assertEqual(response.status_code, 302)

        # Reload from DB and verify it now has parent = None
        self.child_section.refresh_from_db()
        self.assertIsNone(self.child_section.parent)
        self.assertEqual(self.child_section.template_choice, 'carousel')



