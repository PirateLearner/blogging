from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from blogging.models import BlogContent, BlogContentType, BlogParent


class BloggingRestApiTest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.staff = User.objects.create_user(
            username='staffuser', password='pw', is_staff=True
        )
        self.author = User.objects.create_user(
            username='authoruser', password='pw', is_staff=False
        )
        self.other = User.objects.create_user(
            username='otheruser', password='pw', is_staff=False
        )
        self.ct_section, _ = BlogContentType.objects.get_or_create(
            content_type='defaultsection', defaults={'is_leaf': False}
        )
        self.ct_blog, _ = BlogContentType.objects.get_or_create(
            content_type='defaultblog', defaults={'is_leaf': True}
        )
        self.section = BlogParent.objects.create(
            title='Tech', data='{}', content_type=self.ct_section
        )
        self.post = BlogContent.objects.create(
            title='Initial Post',
            data='{"content": "Hello"}',
            author_id=self.author,
            section=self.section,
            content_type=self.ct_blog,
            published_flag=True,
        )
        self.post.tags.add('django', 'python')

    def test_api_root_and_user_endpoints(self):
        resp = self.client.get('/rest/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn('content', resp.data)
        self.assertIn('sections', resp.data)
        self.assertIn('content-types', resp.data)
        self.assertIn('users', resp.data)

        resp_anon = self.client.get('/rest/users/current/')
        self.assertEqual(resp_anon.status_code, status.HTTP_200_OK)
        self.assertFalse(resp_anon.data['is_authenticated'])

        self.client.force_authenticate(user=self.author)
        resp_auth = self.client.get('/rest/users/current/')
        self.assertEqual(resp_auth.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_auth.data['username'], 'authoruser')

    def test_content_crud_and_permissions(self):
        # Anonymous can read
        resp = self.client.get('/rest/content/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data), 1)
        self.assertCountEqual(resp.data[0]['tags'], ['django', 'python'])

        # Anonymous cannot create
        resp = self.client.post('/rest/content/', {
            'title': 'Anon Post',
            'data': '{}',
            'section': self.section.id,
        }, format='json')
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

        # Authenticated author can create
        self.client.force_authenticate(user=self.author)
        resp = self.client.post('/rest/content/', {
            'title': 'Author Post',
            'data': '{"content": "World"}',
            'section': self.section.id,
            'content_type': self.ct_blog.id,
            'tags': ['rest', 'api'],
        }, format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        created_id = resp.data['id']
        self.assertEqual(resp.data['author_id'], self.author.id)
        self.assertCountEqual(resp.data['tags'], ['rest', 'api'])

        # Other non-staff user cannot update
        self.client.force_authenticate(user=self.other)
        resp = self.client.patch(f'/rest/content/{created_id}/', {'title': 'Hacked'}, format='json')
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

        # Author can update and delete
        self.client.force_authenticate(user=self.author)
        resp = self.client.patch(f'/rest/content/{created_id}/', {'title': 'Updated Post'}, format='json')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['title'], 'Updated Post')

        resp = self.client.delete(f'/rest/content/{created_id}/')
        self.assertEqual(resp.status_code, status.HTTP_204_NO_CONTENT)

    def test_sections_and_content_types_staff_only_writes(self):
        # Non-staff cannot create section or content type
        self.client.force_authenticate(user=self.author)
        resp = self.client.post('/rest/sections/', {'title': 'News', 'data': '{}'}, format='json')
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
        resp = self.client.post('/rest/content-types/', {'content_type': 'note', 'is_leaf': True}, format='json')
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

        # Staff can CRUD sections and content types
        self.client.force_authenticate(user=self.staff)
        resp = self.client.post('/rest/sections/', {'title': 'News', 'data': '{}'}, format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        sec_id = resp.data['id']
        resp = self.client.patch(f'/rest/sections/{sec_id}/', {'featured': False}, format='json')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertFalse(resp.data['featured'])
        resp = self.client.delete(f'/rest/sections/{sec_id}/')
        self.assertEqual(resp.status_code, status.HTTP_204_NO_CONTENT)

        resp = self.client.post('/rest/content-types/', {'content_type': 'note', 'is_leaf': True}, format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        ct_id = resp.data['id']
        resp = self.client.delete(f'/rest/content-types/{ct_id}/')
        self.assertEqual(resp.status_code, status.HTTP_204_NO_CONTENT)
