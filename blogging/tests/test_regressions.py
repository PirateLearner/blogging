from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from blogging.models import BlogContent, BlogContentType, BlogParent
from blogging.views import _content_page_title


class BloggingRegressionTests(TestCase):
    def setUp(self):
        cache.clear()
        self.staff = User.objects.create_user(
            username="blog_admin", password="secret", is_staff=True, is_superuser=True
        )
        self.regular = User.objects.create_user(
            username="regular_user", password="secret", is_staff=False, is_superuser=False
        )
        self.default_blog = BlogContentType.objects.get(content_type="defaultblog")
        self.default_section = BlogContentType.objects.get(content_type="defaultsection")
        self.section = BlogParent.objects.create(
            title="Engineering",
            data="Engineering",
            slug="engineering",
            content_type=self.default_section,
        )

    def tearDown(self):
        cache.clear()

    def test_default_content_types_have_content_field_and_editor(self):
        self.assertEqual(self.default_blog.fields_schema, {"content": "TextField"})
        self.assertEqual(self.default_section.fields_schema, {"content": "TextField"})

        self.client.force_login(self.staff)
        self.client.post(
            reverse("blogging:content-type"),
            {"ContentType": self.default_blog.pk, "submit": "next"},
        )
        resp = self.client.get(reverse("blogging:create-post"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'name="content"')
        self.assertContains(resp, 'class="markdown-editor"')
        self.assertContains(resp, "Create New Blog")

    def test_content_page_title_formatting(self):
        self.assertEqual(_content_page_title(self.default_blog, is_edit=False), "Create New Blog")
        self.assertEqual(_content_page_title(self.default_blog, is_edit=True), "Edit Blog")
        self.assertEqual(_content_page_title(self.default_section, is_edit=False), "Create New Section")
        self.assertEqual(_content_page_title(self.default_section, is_edit=True), "Edit Section")

        custom_ct = BlogContentType.objects.create(content_type="article", is_leaf=True)
        self.assertEqual(_content_page_title(custom_ct, is_edit=False), "Create Article")
        self.assertEqual(_content_page_title(custom_ct, is_edit=True), "Edit Article")

    def test_create_non_leaf_content_type_without_extra_fields_and_opener_guard(self):
        self.client.force_login(self.staff)
        url = reverse("blogging:add-model-content-type", args=("ContentType",))
        resp = self.client.post(
            url,
            {
                "content_type": "Volume",
                "form-TOTAL_FORMS": "1",
                "form-INITIAL_FORMS": "0",
                "form-MIN_NUM_FORMS": "0",
                "form-MAX_NUM_FORMS": "1000",
                "form-0-field_name": "",
                "form-0-field_type": "CharField",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "window.opener")
        self.assertContains(resp, reverse("blogging:content-type"))
        self.assertTrue(
            BlogContentType.objects.filter(content_type__iexact="Volume", is_leaf=False).exists()
        )

    def test_manage_publish_clears_cached_blogroll(self):
        post = BlogContent.objects.create(
            title="Cached Draft",
            data='{"content": "<p>Body</p>", "pid_count": 0}',
            author_id=self.staff,
            published_flag=False,
            section=self.section,
            content_type=self.default_blog,
            slug="cached-draft",
        )
        self.client.force_login(self.staff)

        index_url = reverse("blogging:view-posts-by-section")
        self.client.get(index_url)

        pub_resp = self.client.post(
            reverse("blogging:manage_articles"),
            {"action": "Publish", "selection": [post.pk]},
        )
        self.assertEqual(pub_resp.status_code, 200)
        post.refresh_from_db()
        self.assertTrue(post.published_flag)

        after_resp = self.client.get(index_url)
        self.assertContains(after_resp, "Cached Draft")

    def test_management_endpoints_reject_anon_and_non_staff(self):
        post = BlogContent.objects.create(
            title="Locked Post",
            data='{"content": "<p>Body</p>", "pid_count": 0}',
            author_id=self.regular,
            published_flag=False,
            section=self.section,
            content_type=self.default_blog,
            slug="locked-post",
        )
        urls = (
            reverse("blogging:manage_articles"),
            reverse("blogging:manage-sections"),
            reverse("blogging:content-type"),
            reverse("blogging:edit-content-type", kwargs={"pk": self.default_blog.pk}),
            reverse("blogging:add-model-content-type", args=("ContentType",)),
            reverse("blogging:create-post"),
            reverse("blogging:edit-post", args=(post.pk,)),
            reverse("blogging:edit-section", args=(self.section.pk,)),
        )

        for url in urls:
            anon_resp = self.client.get(url)
            self.assertIn(anon_resp.status_code, (302, 403), f"Expected 302/403 for anon on {url}")

        self.client.force_login(self.regular)
        for url in urls:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 403, f"Expected 403 for non-staff on {url}")
