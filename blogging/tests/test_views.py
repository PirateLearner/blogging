'''
Created on 16-Jun-2016

@author: craft
'''
from django.test import TestCase
from django.http import HttpRequest

from blogging.views import teaser
from django.template.loader import render_to_string
from django.conf import settings

from django.test import TestCase

from blogging import models
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError

class MockBlogSettings:
    USE_POLICY = False
    USE_TEMPLATES = False
blog_settings = MockBlogSettings()
from unittest.case import skip

class BloggingViewsTest(TestCase):

    def test_teaser_without_slug(self):
        """
        Tests the main summary page.
        """
        request = HttpRequest()
        response = teaser(request, slug=None)
        
        expected_html = render_to_string('blogging/teaser.html',
                                         context={'parent':None,
                                                     'nodes': None,
                                                     'page': {'title':settings.SITE_TITLE, 
                                                              'tagline':settings.SITE_TAGLINE, 
                                                              'image': None
                                                              }},
                                         request=request)

        self.assertEqual(response.content.decode(), 
                         expected_html, 
                         "Template HTML do not match")

class BaseTest(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(username="tester",
                                           email="tester@testing.co",
                                           password="secret")
        TestCase.setUp(self)
        print("In method", self._testMethodName)

    def tearDown(self):
        TestCase.tearDown(self)


class ContentModel(BaseTest):

    def setUp(self):
        super(ContentModel, self).setUp()
        # Create default ContentType and Section required by BlogContent
        self.content_type = models.BlogContentType.objects.create(
            content_type="article",
            is_leaf=True
        )
        self.section = models.BlogParent.objects.create(
            title="General",
            data="{}",
            content_type=self.content_type
        )

    def test_create_content_fetch_by_id(self):
        import json
        obj = models.BlogContent.objects.create(
            author_id=self.user,
            title="Test Post",
            data=json.dumps({"content": "This is a test post content"}),
            section=self.section,
            content_type=self.content_type
        )
        
        from_db = models.BlogContent.objects.get(id=obj.id)
        self.assertIsInstance(from_db, models.BlogContent, "Fetched instance is not BlogContent")
        self.assertEqual(from_db, obj, "Objects don't match")
        self.assertEqual(from_db.author_id, self.user, "Authors don't match")
        self.assertEqual(from_db.slug, "test-post", "Slug was not auto-generated")

    def test_create_content_fetch_by_title(self):
        import json
        obj = models.BlogContent.objects.create(
            author_id=self.user,
            title="Test Post 2",
            data=json.dumps({"content": "Another test content"}),
            section=self.section,
            content_type=self.content_type
        )
        
        from_db = models.BlogContent.objects.get(title="Test Post 2")
        self.assertEqual(from_db, obj, "Objects don't match")

    def test_edit_content_title_field(self):
        import json
        obj = models.BlogContent.objects.create(
            author_id=self.user,
            title="Test Post 3",
            data=json.dumps({"content": "Original Content"}),
            section=self.section,
            content_type=self.content_type
        )
        obj.title = "Changed Title"
        obj.save()
        
        from_db = models.BlogContent.objects.get(id=obj.id)
        self.assertEqual(from_db.title, "Changed Title")
        self.assertEqual(from_db.slug, "test-post-3", "Slug should remain unchanged on title change")

    def test_edit_content_data_field(self):
        import json
        obj = models.BlogContent.objects.create(
            author_id=self.user,
            title="Test Post 4",
            data=json.dumps({"content": "Original Content"}),
            section=self.section,
            content_type=self.content_type
        )
        obj.data = json.dumps({"content": "We have slightly modified the data"})
        obj.save()
        
        from_db = models.BlogContent.objects.get(id=obj.id)
        self.assertEqual(json.loads(from_db.data)["content"], "We have slightly modified the data")
    
    def test_delete_content(self):
        import json
        obj = models.BlogContent.objects.create(
            author_id=self.user,
            title="Test Post 5",
            data=json.dumps({"content": "To be deleted"}),
            section=self.section,
            content_type=self.content_type
        )
        obj.delete()
        self.assertRaises(models.BlogContent.DoesNotExist, models.BlogContent.objects.get, id=obj.id)
        
    def test_create_multiple(self):
        import json
        obj_1 = models.BlogContent.objects.create(
            author_id=self.user,
            title="Post 1",
            data=json.dumps({"content": "Content 1"}),
            section=self.section,
            content_type=self.content_type
        )
        obj_2 = models.BlogContent.objects.create(
            author_id=self.user,
            title="Post 2",
            data=json.dumps({"content": "Content 2"}),
            section=self.section,
            content_type=self.content_type
        )
        
        db_1 = models.BlogContent.objects.get(id=obj_1.id)
        db_2 = models.BlogContent.objects.get(id=obj_2.id)
        self.assertEqual(obj_1, db_1)
        self.assertEqual(obj_2, db_2)
        self.assertNotEqual(db_1, db_2)
        self.assertNotEqual(db_1.title, db_2.title)
        
    def test_fetch_multiple(self):
        import json
        query_set = models.BlogContent.objects.all()
        # Clean test db should have 0 BlogContent at start of test
        self.assertEqual(len(query_set), 0)
        
        obj_1 = models.BlogContent.objects.create(
            author_id=self.user,
            title="Post 1",
            data=json.dumps({"content": "Content 1"}),
            section=self.section,
            content_type=self.content_type
        )
        obj_2 = models.BlogContent.objects.create(
            author_id=self.user,
            title="Post 2",
            data=json.dumps({"content": "Content 2"}),
            section=self.section,
            content_type=self.content_type
        )
        
        query_set = models.BlogContent.objects.all()
        self.assertEqual(len(query_set), 2)
        self.assertIn(obj_1, query_set)
        self.assertIn(obj_2, query_set)
        
    def test_content_deletion_on_user_delete(self):
        import json
        models.BlogContent.objects.create(
            author_id=self.user,
            title="Post 1",
            data=json.dumps({"content": "Content 1"}),
            section=self.section,
            content_type=self.content_type
        )
        self.user.delete()
        
        query_set = models.BlogContent.objects.all()
        self.assertEqual(len(query_set), 0, "BlogContent not deleted after user deletion")

    def test_published_manager(self):
        from django.utils import timezone
        now = timezone.now()
        # Created draft
        obj_draft = models.BlogContent.objects.create(
            author_id=self.user,
            title="Draft Post",
            data="{}",
            section=self.section,
            content_type=self.content_type,
            published_flag=False
        )
        # Created published
        obj_pub = models.BlogContent.objects.create(
            author_id=self.user,
            title="Published Post",
            data="{}",
            section=self.section,
            content_type=self.content_type,
            published_flag=True,
            publication_start=now
        )
        
        published_qs = models.BlogContent.published.all()
        self.assertIn(obj_pub, published_qs)
        self.assertNotIn(obj_draft, published_qs)

if blog_settings.USE_POLICY:
    from django.utils import timezone
    class PolicyModel(BaseTest):
        
        def _create_post(self, title, text, create_date=timezone.now()):
            return models.Content.objects.create(title=title, 
                                                 text=text, 
                                                 author=self.user,
                                                 create_date=create_date)
            
        def test_policy_create(self):
            obj = self._create_post(title='Post 1', text='Some data')
            policy_obj = models.Policy(entry=obj, policy = models.Policy.PUBLISH)
            policy_obj.save()
            
            fetch_obj = models.Policy.objects.get(id=obj.id)
            self.assertEqual(policy_obj, fetch_obj, "Objects are not the same")
            
        def test_policy_publish_with_publish_date(self):
            obj = []
            obj.append(self._create_post(title='Post 1', text='Some data'))
            
            for entry in obj:
                policy_obj = models.Policy(entry=entry, 
                                           policy = models.Policy.PUBLISH,
                                           start=timezone.now())
                policy_obj.save()
    
            qs = models.Content.objects.get_published()
            returned_objs = []
            for entry in qs:
                returned_objs.append(entry)
            
            for entry in obj:
                self.assertIn(entry, returned_objs, "{o} not found".format(o=entry))
                
        def test_policy_publish_with_publish_date_in_future(self):
            import datetime
            obj = []
            obj.append(self._create_post(title='Post 1', text='Some data'))
            
            now = timezone.now()
            start = timezone.datetime.combine(datetime.date(now.year, 
                                                            now.month, 
                                                            now.day+1),
                                              datetime.time(now.hour,
                                                            now.minute))
            start = timezone.make_aware(start)
            for entry in obj:
                policy_obj = models.Policy(entry=entry, 
                                           policy = models.Policy.PUBLISH,
                                           start=start)
                policy_obj.save()
    
            qs = models.Content.objects.get_published()
            returned_objs = []
            for entry in qs:
                returned_objs.append(entry)
            
            for entry in obj:
                self.assertNotIn(entry, returned_objs, "{o} not found".format(o=entry))
                
        def test_policy_publish_with_unpublish_date_in_past(self):
            import datetime
            obj = []
            
            now = timezone.now()
            create_date = timezone.datetime.combine(datetime.date(now.year, 
                                                            now.month, 
                                            (now.day-2) if (now.day -2) > 0 else 1),
                                              datetime.time(now.hour,
                                                            now.minute))
            create_date = timezone.make_aware(create_date)
            obj.append(self._create_post(title='Post 1', text='Some data',
                                         create_date = create_date))
            
            start = create_date
            stop = timezone.datetime.combine(datetime.date(now.year, 
                                                            now.month, 
                                                            now.day-1),
                                              datetime.time(now.hour,
                                                            now.minute))
            stop = timezone.make_aware(stop)
            for entry in obj:
                policy_obj = models.Policy(entry=entry, 
                                           policy = models.Policy.PUBLISH,
                                           start=start,
                                           end = stop)
                policy_obj.save()
    
            qs = models.Content.objects.get_published()
            returned_objs = []
            for entry in qs:
                returned_objs.append(entry)
            
            for entry in obj:
                self.assertNotIn(entry, returned_objs, "{o} not found".format(o=entry))
                
            self.assertEqual(len(qs), 0, "Non-empty queryset returned!")
            
        def test_policy_publish_with_1_publish_1_unpublish_date_in_past(self):
            import datetime
            obj = []
            
            now = timezone.now()
            create_date = timezone.datetime.combine(datetime.date(now.year, 
                                                            now.month, 
                                            (now.day-2) if (now.day -2) > 0 else 1),
                                              datetime.time(now.hour,
                                                            now.minute))
            create_date = timezone.make_aware(create_date)
            obj.append(self._create_post(title='Post 1', text='Some data',
                                         create_date = create_date))
            
            start = create_date
            stop = timezone.datetime.combine(datetime.date(now.year, 
                                                            now.month, 
                                                            now.day-1),
                                              datetime.time(now.hour,
                                                            now.minute))
            stop = timezone.make_aware(stop)
            for entry in obj:
                policy_obj = models.Policy(entry=entry, 
                                           policy = models.Policy.PUBLISH,
                                           start=start,
                                           end = stop)
                policy_obj.save()
    
            obj.append(self._create_post(title='Post 2', text='Some other data',
                                         create_date = create_date))
            
            policy_obj = models.Policy(entry=obj[-1], 
                                       policy = models.Policy.PUBLISH,
                                       start=create_date)
            policy_obj.save()
                
            qs = models.Content.objects.get_published()
            returned_objs = []
            for entry in qs:
                returned_objs.append(entry)
            
            self.assertIn(obj[-1], 
                          returned_objs, 
                          "{o} not in list when it should be".format(o=obj[-1]))
            self.assertNotIn(obj[0], 
                          returned_objs, 
                          "{o} not in list when it should be".format(o=obj[0]))
            
        def test_policy_deletion_on_content_delete(self):
            obj = self._create_post(title='Post 1', text='Some data')
            policy_obj = models.Policy(entry=obj, 
                                       policy = models.Policy.PUBLISH)
            policy_obj.save()
            obj.delete()
            
            query_set = models.Content.objects.all()
            self.assertEqual(len(query_set), 
                             0, 
                             "Content table not empty")
            query_set = models.Policy.objects.all()
            self.assertEqual(len(query_set), 
                             0, 
                             "Policy table not empty")
            
        def test_policy_edit(self):
            obj = self._create_post(title='Post 1', text='Some data')
            policy_obj = models.Policy(entry=obj, 
                                       policy = models.Policy.PUBLISH)
            policy_obj.save()
            
            qs = models.Content.objects.get_published()
            self.assertEqual(len(qs), 0, "Query set must be of 0 length.")
            
            policy_obj.start = timezone.now()
            policy_obj.save()
            
            qs = models.Content.objects.get_published()
            self.assertEqual(len(qs), 1, "Query set must contain 1 entry.")
            
        def test_policy_publish_and_pin(self):
            obj = []
            obj.append(self._create_post(title='Post 1', text='Some data'))
            
            for entry in obj:
                policy_obj = models.Policy(entry=entry, 
                                           policy = models.Policy.PUBLISH,
                                           start=timezone.now())
                policy_obj.save()
                policy_obj = models.Policy(entry=entry, 
                                           policy = models.Policy.PIN,
                                           start=timezone.now())
                policy_obj.save()
    
            qs = models.Content.objects.get_pinned()
            returned_objs = []
            for entry in qs:
                returned_objs.append(entry)
            
            for entry in obj:
                self.assertIn(entry, returned_objs, "{o} not found".format(o=entry))
                
        def test_policy_multiple_publish_and_single_pin(self):
            obj = []
            obj.append(self._create_post(title='Post 1', text='Some data'))
            obj.append(self._create_post(title='Post 2', text='Some data again'))
            
            for entry in obj:
                policy_obj = models.Policy(entry=entry, 
                                           policy = models.Policy.PUBLISH,
                                           start=timezone.now())
                policy_obj.save()
    
            entry = obj[0]
            policy_obj = models.Policy(entry=entry, 
                               policy = models.Policy.PIN,
                               start=timezone.now())
            policy_obj.save()
    
            qs = models.Content.objects.get_pinned()
            returned_objs = []
            for entry in qs:
                returned_objs.append(entry)
            
            self.assertNotIn(obj[1], returned_objs, 
                             "{o} must not be present in Pinned Posts".format(o = obj[1]))
            
if blog_settings.USE_TEMPLATES:
    import json
    class TemplateTests(BaseTest):
        def test_create_blog_template(self):
            obj = models.Template()
            obj.name = "Blog"
            layout = [{'title': {'type': 'CharField',
                                     'extra': {'max_length': 100}}}]
            obj.fields = json.dumps(layout)
            
            obj.save()
            self.assertNotEqual(obj.id, 0, "A non-zero ID must have been assigned.")
            
        def test_create_with_bad_structure_asserts(self):
            obj = models.Template()
            obj.name = "Blog"
            layout = [{'title': {'type': 'CharField',
                                     'extra': {'max_length': 100}}}]
            obj.fields = layout
            
            self.assertRaises(ValidationError, obj.save, None)
        
        @skip("Just informational prodding")
        def test_when_is_init_called(self):
            obj = models.Template()
            obj.name = "Blog"
            layout = [{'title': {'type': 'CharField',
                                     'extra': {'max_length': 100}}}]
            obj.fields = json.dumps(layout)
            
            obj.save()
            
            new_obj = models.Template.objects.get(id=1)


from django.utils import timezone

class DetailViewMarkdownTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_superuser(username='adminuser2', email='admin2@example.com', password='adminpassword2')
        self.ct_post = models.BlogContentType.objects.create(
            content_type="article",
            is_leaf=True,
            fields_schema={"Body": "TextField"},
        )
        self.section = models.BlogParent.objects.create(
            title="Book Reviews Section",
            data="{}",
            content_type=self.ct_post,
            featured=True,
        )
        import json
        self.post = models.BlogContent.objects.create(
            title="Book Review Silent Patient",
            data=json.dumps({"Body": "## Synopsis\n\nThis is **awesome** book review."}),
            author_id=self.user,
            published_flag=True,
            publication_start=timezone.now(),
            section=self.section,
            content_type=self.ct_post
        )

    def test_detail_view_renders_markdown_to_html(self):
        from django.core.cache import cache
        cache.clear()
        response = self.client.get(self.post.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '<h2 id="1">Synopsis</h2>')
        self.assertContains(response, '<strong>awesome</strong>')


from django.utils import timezone
from datetime import datetime

class SortingAndFilteringViewTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="test_writer", email="writer@test.com", password="pass")
        self.content_type = models.BlogContentType.objects.create(
            content_type="article",
            is_leaf=True,
            fields_schema={"Body": "TextField"}
        )
        self.section = models.BlogParent.objects.create(
            title="Sort Section",
            slug="sort-section",
            data="{}",
            content_type=self.content_type,
            featured=True
        )

        # Create posts in different years
        # Post in 2024
        self.post_2024 = models.BlogContent.objects.create(
            title="Post in 2024",
            data='{"Body": "Content 2024"}',
            author_id=self.user,
            published_flag=True,
            publication_start=timezone.make_aware(datetime(2024, 5, 10, 12, 0)),
            section=self.section,
            content_type=self.content_type
        )
        # Post in 2025 (oldest in 2025)
        self.post_2025_old = models.BlogContent.objects.create(
            title="A Old Post in 2025",
            data='{"Body": "Content 2025 Old"}',
            author_id=self.user,
            published_flag=True,
            publication_start=timezone.make_aware(datetime(2025, 1, 1, 12, 0)),
            section=self.section,
            content_type=self.content_type
        )
        # Post in 2025 (newest in 2025)
        self.post_2025_new = models.BlogContent.objects.create(
            title="Z New Post in 2025",
            data='{"Body": "Content 2025 New"}',
            author_id=self.user,
            published_flag=True,
            publication_start=timezone.make_aware(datetime(2025, 12, 1, 12, 0)),
            section=self.section,
            content_type=self.content_type
        )

    def test_default_no_filtering(self):
        # Default load should show posts from all years
        response = self.client.get(self.section.get_content_url())
        self.assertEqual(response.status_code, 200)
        nodes = list(response.context['nodes'])
        titles = [n.title for n in nodes]
        self.assertIn("Z New Post in 2025", titles)
        self.assertIn("A Old Post in 2025", titles)
        self.assertIn("Post in 2024", titles)

    def test_filtering_by_specific_year(self):
        # Request year 2024
        response = self.client.get(self.section.get_content_url() + "?year=2024")
        self.assertEqual(response.status_code, 200)
        nodes = list(response.context['nodes'])
        titles = [n.title for n in nodes]
        self.assertIn("Post in 2024", titles)
        self.assertNotIn("Z New Post in 2025", titles)
        self.assertNotIn("A Old Post in 2025", titles)

    def test_filtering_all_years(self):
        # Request year=all
        response = self.client.get(self.section.get_content_url() + "?year=all")
        self.assertEqual(response.status_code, 200)
        nodes = list(response.context['nodes'])
        titles = [n.title for n in nodes]
        self.assertIn("Post in 2024", titles)
        self.assertIn("Z New Post in 2025", titles)
        self.assertIn("A Old Post in 2025", titles)

    def test_sorting_by_newest_and_oldest(self):
        # Default newest first
        response = self.client.get(self.section.get_content_url() + "?year=2025&sort_by=newest")
        self.assertEqual(response.status_code, 200)
        main_content = response.content.decode().split('<section  id="section-view"')[1].split('</section>')[0]
        pos_new = main_content.find("Z New Post in 2025")
        pos_old = main_content.find("A Old Post in 2025")
        self.assertTrue(pos_new < pos_old, "Z New Post in 2025 should appear before A Old Post in 2025")

        # Oldest first
        response = self.client.get(self.section.get_content_url() + "?year=2025&sort_by=oldest")
        self.assertEqual(response.status_code, 200)
        main_content = response.content.decode().split('<section  id="section-view"')[1].split('</section>')[0]
        pos_new = main_content.find("Z New Post in 2025")
        pos_old = main_content.find("A Old Post in 2025")
        self.assertTrue(pos_old < pos_new, "A Old Post in 2025 should appear before Z New Post in 2025")

    def test_preserves_filtering_across_pagination(self):
        # Tag the posts so we can test TaggedPostView
        self.post_2024.tags.add("tagtest")
        self.post_2025_old.tags.add("tagtest")
        self.post_2025_new.tags.add("tagtest")

        from django.urls import reverse
        url = reverse("blogging:tagged-posts", args=("tagtest",))

        # Force a pagination page size of 1 to ensure paging is triggered
        with self.settings(BLOGGING_MAX_ENTRY_PER_PAGE=1):
            response = self.client.get(url + "?year=2025&sort_by=oldest")
            self.assertEqual(response.status_code, 200)

            # Assert pagination links contain the filters
            self.assertIn("sort_by=oldest", response.content.decode())
            self.assertIn("year=2025", response.content.decode())

            # Load page 2 using those filters
            response_page2 = self.client.get(url + "?page=2&year=2025&sort_by=oldest")
            self.assertEqual(response_page2.status_code, 200)
            main_content = response_page2.content.decode().split('<section  id="section-view"')[1].split('</section>')[0]
            self.assertIn("Z New Post in 2025", main_content)
            self.assertNotIn("A Old Post in 2025", main_content)

    def test_filters_are_not_appended_to_other_page_links(self):
        # Make a request to the section page with sorting/filtering
        response = self.client.get(self.section.get_content_url() + "?year=2025&sort_by=oldest")
        self.assertEqual(response.status_code, 200)

        # Assert absolute URLs to detail pages do not append the filter GET queries
        post_url = self.post_2025_old.get_absolute_url()
        self.assertIn(post_url, response.content.decode())
        self.assertNotIn(f"{post_url}?year=2025", response.content.decode())
        self.assertNotIn(f"{post_url}?sort_by=oldest", response.content.decode())


from taggit.models import Tag
from blogging.forms import TagField

class TagCreationTest(TestCase):
    def setUp(self):
        self.existing_tag = Tag.objects.create(name="Existing Tag")

    def test_tag_field_cleans_existing_and_new_tags(self):
        field = TagField()
        input_data = [str(self.existing_tag.id), "Brand New Tag Name"]
        cleaned = field.clean(input_data)
        
        cleaned_names = set(t.name for t in cleaned)
        self.assertIn("Existing Tag", cleaned_names)
        self.assertIn("Brand New Tag Name", cleaned_names)
        self.assertTrue(Tag.objects.filter(name="Brand New Tag Name").exists())

    def test_tag_field_case_insensitive_deduplication(self):
        field = TagField()
        input_data = ["existing tag", "Brand New Tag Name"]
        cleaned = field.clean(input_data)
        
        cleaned_names = set(t.name for t in cleaned)
        self.assertIn("Existing Tag", cleaned_names)
        self.assertIn("Brand New Tag Name", cleaned_names)
        self.assertEqual(len(cleaned), 2)


class DynamicBlogrollChoiceLabelTest(TestCase):
    def setUp(self):
        self.ct_post = models.BlogContentType.objects.create(
            content_type="post",
            is_leaf=True,
            fields_schema={"Body": "TextField"}
        )
        self.featured_section = models.BlogParent.objects.create(
            title="Featured Section",
            slug="featured-section",
            data="{}",
            content_type=self.ct_post,
            featured=True
        )
        self.hidden_section = models.BlogParent.objects.create(
            title="Hidden Section",
            slug="hidden-section",
            data="{}",
            content_type=self.ct_post,
            featured=False
        )

    def test_dynamic_choices_for_featured_and_hidden_sections(self):
        from blogging import wrapper
        wrapper.clear_dynamic_form_cache(self.ct_post.id)
        form_class = wrapper.get_dynamic_form_class(self.ct_post)
        
        form_featured = form_class(action=".", initial={'section': self.featured_section})
        choices_featured = dict(form_featured.fields['featured'].choices)
        self.assertIn("Show on main blogroll (inherited from section)", choices_featured[''])

        form_hidden = form_class(action=".", initial={'section': self.hidden_section})
        choices_hidden = dict(form_hidden.fields['featured'].choices)
        self.assertIn("Hide from main blogroll (inherited from section)", choices_hidden[''])

