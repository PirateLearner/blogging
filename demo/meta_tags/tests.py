from django.test import TestCase, RequestFactory
from django.views.generic import TemplateView
from django.contrib.sites.models import Site
from django.core.exceptions import ImproperlyConfigured
from django.contrib.auth.models import User
from meta_tags.views import Meta, MetadataMixin
from meta_tags.templatetags.meta_tags import (
    generic_prop, generic_prop_list, og_prop, og_prop_list,
    twitter_prop, googleplus_prop, googleplus_html_scope,
    meta_tags as meta_tags_tag, meta_rel_tags, meta_tag_list, meta_tag_feed
)


class MetaClassTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="metauser",
            email="meta@example.com",
            password="password"
        )
        # Ensure we have a default site for django.contrib.sites testing
        self.site = Site.objects.first() or Site.objects.create(domain="testserver", name="testserver")

    def test_meta_class_initialization(self):
        meta = Meta(
            title="My Page Title",
            description="My Page Description",
            keywords=["django", "testing", "python"],
            url="/some-url/",
            image="test.jpg",
            author=self.user,
            site_name="My Test Site"
        )
        self.assertEqual(meta.title, "My Page Title")
        self.assertEqual(meta.description, "My Page Description")
        self.assertEqual(meta.keywords, ["django", "testing", "python"])
        self.assertEqual(meta.site_name, "My Test Site")
        self.assertEqual(meta.author, self.user)

    def test_meta_class_url_handling(self):
        meta = Meta(url="http://absolute.com/path/")
        self.assertEqual(meta.url, "http://absolute.com/path/")

        meta_relative = Meta(url="/relative/path/")
        # Should construct full URL using default protocol/domain settings
        self.assertTrue(meta_relative.url.startswith("http"))
        self.assertIn("/relative/path/", meta_relative.url)

    def test_meta_class_image_handling(self):
        meta = Meta(image="test.jpg")
        self.assertTrue(meta.image.startswith("http"))
        self.assertIn("test.jpg", meta.image)

        meta_absolute = Meta(image="http://absolute.com/img.png")
        self.assertEqual(meta_absolute.image, "http://absolute.com/img.png")


class MetadataMixinTest(TestCase):
    class DummyView(MetadataMixin, TemplateView):
        template_name = "meta.html"  # Dummy template name
        title = "Mixin Title"
        description = "Mixin Description"
        keywords = ["mixin", "testing"]
        url = "/mixin-url/"

    def test_mixin_populates_context(self):
        factory = RequestFactory()
        request = factory.get("/mixin-url/")
        view = self.DummyView()
        view.setup(request)
        
        # Mock get_template_names to avoid TemplateDoesNotExist
        view.get_template_names = lambda: ["meta_tags/meta.html"]
        
        context = view.get_context_data()
        self.assertIn("meta", context)
        meta_obj = context["meta"]
        self.assertEqual(meta_obj.title, "Mixin Title")
        self.assertEqual(meta_obj.description, "Mixin Description")
        self.assertEqual(meta_obj.keywords, ["mixin", "testing"])


class MetaTagsTemplateTagsTest(TestCase):
    def test_generic_prop(self):
        html = generic_prop("og", "type", "website")
        self.assertEqual(html, '<meta property="og:type" content="website">')

    def test_generic_prop_list(self):
        html = generic_prop_list("article", "tag", ["django", "python"])
        self.assertEqual(html, '<meta property="article:tag" content="django python">')

    def test_og_prop(self):
        html = og_prop("title", "My Title")
        self.assertEqual(html, '<meta property="og:title" content="My Title">')

    def test_og_prop_list(self):
        html = og_prop_list("tag", ["tag1", "tag2"])
        self.assertEqual(html, '<meta property="og:tag" content="tag1 tag2">')

    def test_twitter_prop(self):
        html = twitter_prop("card", "summary")
        self.assertEqual(html, '<meta name="twitter:card" content="summary">')

    def test_googleplus_prop(self):
        html = googleplus_prop("name", "Google Plus Name")
        self.assertEqual(html, '<meta itemprop="name" content="Google Plus Name">')

    def test_googleplus_html_scope(self):
        html = googleplus_html_scope("Article")
        self.assertEqual(html, ' itemscope itemtype="https://schema.org/Article" ')

    def test_meta_tags(self):
        html = meta_tags_tag("description", "Description Content")
        self.assertEqual(html, '<meta name="description" content="Description Content">')

    def test_meta_rel_tags(self):
        html = meta_rel_tags("author", "http://author.url")
        self.assertEqual(html, '<link rel="author" href="http://author.url"/>')

    def test_meta_tag_list(self):
        html = meta_tag_list("keywords", ["k1", "k2"])
        self.assertEqual(html, '<meta name="keywords" content="k1, k2">')

    def test_meta_tag_feed(self):
        feed = {'title': 'My Feed', 'url': '/feed.xml'}
        html = meta_tag_feed(feed)
        self.assertEqual(html, '<link rel="alternate" type="application/rss+xml" title="My Feed" href="/feed.xml" />')
