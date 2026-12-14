import json
from django.test import TestCase
from blogging.models import BlogContentType
from blogging.wrapper import find_class, _dynamic_form_cache
from blogging.templatetags.blogging_tags import markdown_to_html_filter
from django.urls import reverse
from blogging.utils import get_imageurl_from_data, strip_image_from_data

class ContentTypeModelTest(TestCase):
    def test_bad_math(self):
        self.assertEqual(1+1+1, 3, 'Your maths is wrong!')

class BloggingUtilsTest(TestCase):
    def test_get_imageurl_from_data(self):
        # 1. Test HTML image tag extraction
        html_data = '<p>Some text</p><img src="/static/media/images/test.jpg" class="img-fluid" />'
        self.assertEqual(get_imageurl_from_data(html_data), '/static/media/images/test.jpg')
        
        # 2. Test Markdown image syntax extraction
        md_data = 'Some text\n\n![Alt Text](/static/media/images/test_md.png)\n\nMore text'
        self.assertEqual(get_imageurl_from_data(md_data), '/static/media/images/test_md.png')
        
        # 3. Test empty/None values
        self.assertIsNone(get_imageurl_from_data(''))
        self.assertIsNone(get_imageurl_from_data(None))

    def test_strip_image_from_data(self):
        # 1. Test stripping HTML images
        html_data = '<p>Hello</p><img src="test.jpg" /><p>World</p>'
        self.assertEqual(strip_image_from_data(html_data).replace(' ', '').replace('\n', ''), '<p>Hello</p><p>World</p>')
        
        # 2. Test stripping Markdown images
        md_data = 'Hello\n\n![Alt](test.png)\n\nWorld'
        self.assertEqual(strip_image_from_data(md_data).strip(), 'Hello\n\n\n\nWorld')


class BloggingParagraphAnnotationTest(TestCase):
    def setUp(self):
        _dynamic_form_cache.clear()
        self.content_type = BlogContentType.objects.create(
            content_type="testannotation",
            is_leaf=False,
            fields_schema={
                "body": "TextField"
            },
            custom_template="<div>{{ content.body|markdown_to_html|safe }}</div>"
        )

    def test_markdown_to_html_filter_dynamic_id_fallback(self):
        # If there are no persistent IDs, markdown_to_html_filter should assign them dynamically
        md_text = "First paragraph.\n\nSecond paragraph."
        html = markdown_to_html_filter(md_text)
        self.assertIn('id="1"', html)
        self.assertIn('id="2"', html)
        self.assertIn('<p id="1" itemprop="description">First paragraph.</p>', html)
        self.assertIn('<p id="2">Second paragraph.</p>', html)

    def test_markdown_to_html_filter_respects_existing_ids(self):
        # If there are persistent IDs in the Markdown, markdown_to_html_filter should respect and preserve them
        md_text = "First paragraph.\n{: #5}\n\nSecond paragraph.\n{: #12}"
        html = markdown_to_html_filter(md_text)
        self.assertIn('id="5"', html)
        self.assertIn('id="12"', html)
        self.assertIn('<p id="5" itemprop="description">First paragraph.</p>', html)
        self.assertIn('<p id="12">Second paragraph.</p>', html)

    def test_markdown_to_html_filter_alignment_classes(self):
        # Verify alignment classes are parsed and rendered correctly
        md_text = "First paragraph.\n{: .text-center}\n\nSecond paragraph.\n{: .text-end}"
        html = markdown_to_html_filter(md_text)
        self.assertIn('class="text-center"', html)
        self.assertIn('class="text-end"', html)

    def test_markdown_to_html_filter_combined_id_and_class(self):
        # Verify combined ID and class (e.g. {: #7 .text-center}) are parsed and rendered correctly
        md_text = "First paragraph.\n{: #7 .text-center}"
        html = markdown_to_html_filter(md_text)
        self.assertIn('id="7"', html)
        self.assertIn('class="text-center"', html)

    def test_save_time_id_generation_and_persistence(self):
        form_class = find_class("blogging.custom.testannotation", "TestannotationForm")
        
        # 1. First save: Initial content with no IDs.
        form_data = {
            'title': 'Test title',
            'pid_count': 0,
            'body': 'First paragraph.\n\nSecond paragraph.',
        }
        form = form_class(None, form_data)
        self.assertTrue(form.is_valid())
        saved_data_str = form.save(None)
        saved_data = json.loads(saved_data_str)
        
        # Expected: pid_count should be updated to 2, and {: #1} & {: #2} attributes appended to Markdown
        self.assertEqual(saved_data['pid_count'], 2)
        self.assertIn("First paragraph.\n{: #1}", saved_data['body'])
        self.assertIn("Second paragraph.\n{: #2}", saved_data['body'])
        
        # 2. Second save (Edit): Insert a paragraph in between. Existing IDs should be preserved.
        updated_body = "First paragraph.\n{: #1}\n\nNew middle paragraph.\n\nSecond paragraph.\n{: #2}"
        form_data_2 = {
            'title': 'Test title',
            'pid_count': 2,
            'body': updated_body,
        }
        form2 = form_class(None, form_data_2)
        self.assertTrue(form2.is_valid())
        saved_data_str_2 = form2.save(None)
        saved_data_2 = json.loads(saved_data_str_2)
        
        # Expected: pid_count should be 3, the middle paragraph gets {: #3}, and other paragraph IDs are untouched
        self.assertEqual(saved_data_2['pid_count'], 3)
        self.assertIn("First paragraph.\n{: #1}", saved_data_2['body'])
        self.assertIn("New middle paragraph.\n{: #3}", saved_data_2['body'])
        self.assertIn("Second paragraph.\n{: #2}", saved_data_2['body'])

        # 3. Third save: verify alignment classes (like .text-center) are preserved along with IDs on roundtrip
        aligned_body = "First paragraph.\n{: #1 .text-center}\n\nSecond paragraph.\n{: #2}"
        form_data_3 = {
            'title': 'Test title',
            'pid_count': 3,
            'body': aligned_body,
        }
        form3 = form_class(None, form_data_3)
        self.assertTrue(form3.is_valid())
        saved_data_str_3 = form3.save(None)
        saved_data_3 = json.loads(saved_data_str_3)
        self.assertIn("First paragraph.\n{: #1 .text-center}", saved_data_3['body'])
        self.assertIn("Second paragraph.\n{: #2}", saved_data_3['body'])


class BloggingFeaturedPostsTest(TestCase):
    def setUp(self):
        from django.contrib.auth.models import User
        from blogging.models import BlogParent
        self.user = User.objects.create_user(username='testwriter', password='password')
        self.ct_parent = BlogContentType.objects.create(
            content_type="sectiontype",
            is_leaf=False,
            fields_schema={},
        )
        self.ct_post = BlogContentType.objects.create(
            content_type="posttype",
            is_leaf=True,
            fields_schema={"body": "TextField"},
        )
        
        # Featured Section
        self.featured_section = BlogParent.objects.create(
            title="Featured Section",
            data="{}",
            content_type=self.ct_parent,
            featured=True,
        )
        # Non-Featured Section (e.g. Quotables)
        self.non_featured_section = BlogParent.objects.create(
            title="Non-Featured Section",
            data="{}",
            content_type=self.ct_parent,
            featured=False,
        )
        
        # Time helpers
        from django.utils import timezone
        self.now = timezone.now()

    def test_main_blogroll_visibility_rules(self):
        from blogging.models import BlogContent
        from blogging.views import get_posts_for_section
        
        # 1. Post in featured section, default settings (featured=None) -> Should appear on blogroll
        post1 = BlogContent.objects.create(
            title="Post 1",
            data="{}",
            author_id=self.user,
            published_flag=True,
            publication_start=self.now,
            section=self.featured_section,
            content_type=self.ct_post,
            featured=None
        )
        
        # 2. Post in featured section, explicitly non-featured (featured=False) -> Should NOT appear on blogroll
        post2 = BlogContent.objects.create(
            title="Post 2",
            data="{}",
            author_id=self.user,
            published_flag=True,
            publication_start=self.now,
            section=self.featured_section,
            content_type=self.ct_post,
            featured=False
        )

        # 3. Post in non-featured section, default settings (featured=None) -> Should NOT appear on blogroll
        post3 = BlogContent.objects.create(
            title="Post 3",
            data="{}",
            author_id=self.user,
            published_flag=True,
            publication_start=self.now,
            section=self.non_featured_section,
            content_type=self.ct_post,
            featured=None
        )

        # 4. Post in non-featured section, explicitly featured (featured=True) -> Should appear on blogroll
        post4 = BlogContent.objects.create(
            title="Post 4",
            data="{}",
            author_id=self.user,
            published_flag=True,
            publication_start=self.now,
            section=self.non_featured_section,
            content_type=self.ct_post,
            featured=True
        )

        # Fetch main blogroll (section=None)
        blogroll_posts = list(get_posts_for_section(None))
        
        # Assertions
        self.assertIn(post1, blogroll_posts)
        self.assertNotIn(post2, blogroll_posts)
        self.assertNotIn(post3, blogroll_posts)
        self.assertIn(post4, blogroll_posts)

        # Section views should show all posts regardless of featured setting
        featured_section_posts = list(get_posts_for_section(self.featured_section))
        self.assertIn(post1, featured_section_posts)
        self.assertIn(post2, featured_section_posts) # Shows even if post-level featured=False
        
        non_featured_section_posts = list(get_posts_for_section(self.non_featured_section))
        self.assertIn(post3, non_featured_section_posts) # Shows even if section featured=False
        self.assertIn(post4, non_featured_section_posts)


class BloggingCacheTest(TestCase):
    def setUp(self):
        from django.contrib.auth.models import User
        from blogging.models import BlogParent, BlogContent
        from django.utils import timezone
        
        self.user = User.objects.create_superuser(username='adminuser', email='admin@example.com', password='adminpassword')
        self.ct_parent = BlogContentType.objects.create(
            content_type="sectiontype",
            is_leaf=False,
            fields_schema={},
        )
        self.ct_post = BlogContentType.objects.create(
            content_type="article",
            is_leaf=True,
            fields_schema={"body": "TextField"},
        )
        self.section = BlogParent.objects.create(
            title="Caching Section",
            data="{}",
            content_type=self.ct_parent,
            featured=True,
        )
        self.post = BlogContent.objects.create(
            title="Initial Title",
            data='{"body": "Initial Body"}',
            author_id=self.user,
            published_flag=True,
            publication_start=timezone.now(),
            section=self.section,
            content_type=self.ct_post,
            featured=None
        )
        
    def test_public_view_caching(self):
        from django.core.cache import cache
        cache.clear()
        
        # 1. First request: should fetch initial title and cache it
        response1 = self.client.get(self.post.get_absolute_url())
        self.assertEqual(response1.status_code, 200)
        self.assertContains(response1, "Initial Title")
        
        # 2. Modify post title in database (should auto-clear cache via signals)
        self.post.title = "Updated Title"
        self.post.save()
        
        # 3. Second request: should return updated title immediately (since cache is cleared)
        response2 = self.client.get(self.post.get_absolute_url())
        self.assertEqual(response2.status_code, 200)
        self.assertContains(response2, "Updated Title")
        self.assertNotContains(response2, "Initial Title")

    def test_admin_dashboard_uncached(self):
        # 1. Log in admin
        self.client.login(username='adminuser', password='adminpassword')
        
        # 2. First request to admin view (e.g. manage-sections)
        response1 = self.client.get(reverse('blogging:manage-sections'))
        self.assertEqual(response1.status_code, 200)
        self.assertContains(response1, "Caching Section")
        
        # 3. Modify section title
        self.section.title = "Updated Section Title"
        self.section.save()
        
        # 4. Second request: should return updated title immediately (since it's uncached)
        response2 = self.client.get(reverse('blogging:manage-sections'))
        self.assertEqual(response2.status_code, 200)
        self.assertContains(response2, "Updated Section Title")
        self.assertNotContains(response2, "Caching Section")

    def test_public_view_cache_varies_for_authenticated_user(self):
        from django.core.cache import cache
        cache.clear()
        
        # Anonymous request to homepage caches anonymous navbar (Login button)
        response_anon = self.client.get('/')
        self.assertEqual(response_anon.status_code, 200)
        self.assertContains(response_anon, 'Login')

        # Log in
        self.client.login(username='adminuser', password='adminpassword')

        # Authenticated request to homepage should NOT return cached anonymous navbar
        response_auth = self.client.get('/')
        self.assertEqual(response_auth.status_code, 200)
        self.assertContains(response_auth, 'Dashboard')

    def test_render_content_markdown_processing(self):
        from blogging.templatetags.blogging_tags import markdown_to_html_filter
        
        md_text = "## Book Review\n\nThis is **awesome** story."
        html = markdown_to_html_filter(md_text)
        self.assertIn('<h2 id="1">Book Review</h2>', html)
        self.assertIn("<strong>awesome</strong>", html)

    def test_get_summary_strips_markdown_artifacts(self):
        from blogging.utils import clean_markdown_to_plain_text
        md_text = "## Book Review\n\nThis is **awesome** story {: #pid_1}. Check [The Review](https://example.com/item) at http://192.168.0.198/test"
        plain = clean_markdown_to_plain_text(md_text)
        self.assertNotIn("{:", plain)
        self.assertNotIn("#pid", plain)
        self.assertNotIn("##", plain)
        self.assertNotIn("https://", plain)
        self.assertNotIn("http://", plain)
        self.assertIn("The Review", plain)
        self.assertIn("awesome story", plain)

    def test_get_imageurl_from_data_with_markdown_title(self):
        from blogging.utils import get_imageurl_from_data
        md_img = '![Gram-mythical errors.](/static/media/images/archive/2014-artwork.jpg "Gram-mythical errors | Aesthetic Blasphemy")'
        url = get_imageurl_from_data(md_img)
        self.assertEqual(url, "/static/media/images/archive/2014-artwork.jpg")

class TagLibTest(TestCase):
    def test_insert_tag_id_style_and_alignment(self):
        from blogging.tag_lib import insert_tag_id
        
        # 1. Test elements without style attribute: no style=" " should be added
        raw_html = '<p>Hello world</p>'
        result = insert_tag_id(raw_html, 0)
        self.assertNotIn('style=', result['content'])
        
        # 2. Test element with empty/generic style attribute: should be deleted entirely
        raw_html_style = '<p style="margin: 10px;">Hello</p>'
        result_style = insert_tag_id(raw_html_style, 0)
        self.assertNotIn('style=', result_style['content'])
        
        # 3. Test element with style attribute: should strip style
        raw_html_center = '<p style="text-align: center;">Centered</p>'
        result_center = insert_tag_id(raw_html_center, 0)
        self.assertNotIn('style=', result_center['content'])