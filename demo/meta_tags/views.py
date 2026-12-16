# Create your views here.


from django.core.exceptions import ImproperlyConfigured

from . import settings


class Meta(object):
    """ Helper for building context meta object 
    Information to be provided are:
    1. description.
    2. title
    3. Author link (None=True)
    4. Publisher Link (None=True)
    5. Content_Type
    6. Image Url
    7. Contennt Url
    Social Account informations:
    Open Graph:
    1. og:type
    2. og:url
    3. og:title
    4. og:image
    5. article:author --> array of facebook profiles
    6. article:published_time --> A time representing when the article was published
    7. article:publisher --> A Facebook page URL or ID of the publishing entity
    8. article:section --> The section of your website to which the article belongs
    9. article:tag --> An array of keywords relevant to the article
    10. fb:admins --> An array of the Facebook IDs of the app's administrators.
    11. fb:app_id --> A Facebook app ID
    12. og:site_name
    
    Support of viedo and audio in future.
    Support of schema.org specific html in future. 
    
    Argument needed in __init__ function :
    1. title
    2. Description
    3. Keywords or tags
    4. url
    5. image url
    6. object_type (Optional --> can get from setting for webside wide configuration)
    7. author
    8. section
    9. Publication Date
    """

    _keywords = []
    _url = None
    _image = None

    def __init__(self, **kwargs):
        self.use_sites = kwargs.get('use_sites', settings.USE_SITES)
        self.title = kwargs.get('title')
        self.description = kwargs.get('description')
        self.keywords = kwargs.get('keywords')
        self.url = kwargs.get('url')
        self.image = kwargs.get('image')
        self.author = kwargs.get('author')
        self.date_time = kwargs.get('date_time')
        self.modified_time = kwargs.get('modified_time')
        self.section = kwargs.get('section')
        self.object_type = kwargs.get('object_type', settings.SITE_TYPE)
        self.site_name = kwargs.get('site_name', settings.SITE_NAME)
        self.use_og = kwargs.get('use_og', settings.USE_OG_PROPERTIES)
        self.use_twitter = kwargs.get('use_twitter', settings.USE_TWITTER_PROPERTIES)
        self.use_googleplus = kwargs.get('use_googleplus', settings.USE_GOOGLEPLUS_PROPERTIES)
        self.publisher_fb_id = kwargs.get('pub_fb_id', settings.PUBLISHER_FB_ID)
        self.publisher_google_id = kwargs.get('pub_google_id', settings.PUBLISHER_GOOGLE_ID)
        self.fb_app_id = kwargs.get('fb_app_id', settings.FB_APP_ID)
        self.feed_list = kwargs.get('feed_list', None)
        self.robots = kwargs.get('robots', 'index, follow')
        self.image_alt = kwargs.get('image_alt') or self.title
        self.twitter_card = kwargs.get('twitter_card')
        self._canonical_url = None
        if kwargs.get('canonical_url'):
            self.canonical_url = kwargs.get('canonical_url')

    @property
    def canonical_url(self):
        return self._canonical_url or self.url

    @canonical_url.setter
    def canonical_url(self, value):
        self._canonical_url = self.get_full_url(value)

    def get_twitter_card(self):
        if self.twitter_card:
            return self.twitter_card
        return 'summary_large_image' if self.image else 'summary'

    def to_json_ld(self):
        if not self.title and not self.description:
            return None
        is_article = str(self.object_type or '').lower() == 'article'
        data = {
            '@context': 'https://schema.org',
            '@type': 'BlogPosting' if is_article else 'WebPage',
        }
        if self.title:
            data['headline' if is_article else 'name'] = self.title
        if self.description:
            data['description'] = self.description
        if self.canonical_url:
            data['url'] = self.canonical_url
            if is_article:
                data['mainEntityOfPage'] = {'@type': 'WebPage', '@id': self.canonical_url}
        if self.image:
            data['image'] = [self.image]
        if self.date_time:
            data['datePublished'] = str(self.date_time)
        if self.modified_time:
            data['dateModified'] = str(self.modified_time)
        if self.author:
            author_name = (
                getattr(self.author, 'get_full_name', lambda: '')()
                or getattr(self.author, 'username', None)
                or str(self.author)
            )
            data['author'] = {'@type': 'Person', 'name': author_name}
        if self.site_name:
            data['publisher'] = {'@type': 'Organization', 'name': self.site_name}
        return data
        
    def get_domain(self):
        if self.use_sites:
            from django.contrib.sites.models import Site
            return Site.objects.get_current().domain
        if not settings.SITE_DOMAIN:
            raise ImproperlyConfigured('META_SITE_DOMAIN is not set')
        return settings.SITE_DOMAIN

    def get_protocol(self):
        if not settings.SITE_PROTOCOL:
            raise ImproperlyConfigured('META_SITE_PROTOCOL is not set')
        return settings.SITE_PROTOCOL

    def get_author_fb_id(self):
        # ``socialaccount_set`` comes from django-allauth, which is optional
        # in the standalone plugin — guard against its absence.
        socialaccount_set = getattr(self.author, 'socialaccount_set', None)
        if socialaccount_set is None:
            return ''
        fb_uid = socialaccount_set.filter(provider = "facebook")
        if len(fb_uid):
            return fb_uid[0].extra_data['link']
        return ''
    
    def get_author_google_id(self):
        # See note in get_author_fb_id — allauth is optional.
        socialaccount_set = getattr(self.author, 'socialaccount_set', None)
        if socialaccount_set is None:
            return ''
        g_uid = socialaccount_set.filter(provider = "google")
        if len(g_uid):
            return g_uid[0].extra_data.get('link',None)
        return ''
    

    def get_full_url(self, url):
        if not url:
            return None
        if url.startswith('http'):
            return url
        if url.startswith('/'):
            return '%s://%s%s' % (
                self.get_protocol(),
                self.get_domain(),
                url
            )
        return '%s://%s/%s' % (
            self.get_protocol(),
            self.get_domain(),
            url
        )
        
    def get_feed_list(self):
        return self.feed_list
    
    def put_feed_item(self, feed):
        self.feed_list.append(feed)

    @property
    def keywords(self):
        return self._keywords

    @keywords.setter
    def keywords(self, keywords):
        if keywords == None:
            kws = settings.DEFAULT_KEYWORDS
        else:
            if not hasattr(keywords, '__iter__'):
                # Not iterable
                raise ValueError('Keywords must be an intrable')
            kws = [k for k in keywords]
            if settings.INCLUDE_KEYWORDS:
                kws += settings.INCLUDE_KEYWORDS
        seen = set()
        seen_add = seen.add
        self._keywords = [k for k in kws if k not in seen and not seen_add(k)]

    @property
    def url(self):
        return self._url

    @url.setter
    def url(self, url):
        self._url = self.get_full_url(url)

    @property
    def image(self):
        return self._image

    @image.setter
    def image(self, image):
        if image == None:
            self._image = None
            return
        if not image.startswith('http') and not image.startswith('/'):
            image = '%s%s' % (settings.IMAGE_URL, image)
        self._image = self.get_full_url(image)


class MetadataMixin(object):
    """ Django CBV mixin to prepare metadata for the view context """

    meta_class = Meta
    title = None
    description = None
    keywords = []
    url = None
    image = None
    object_type = None
    site_name = None
    use_sites = settings.USE_SITES
    use_og = settings.USE_OG_PROPERTIES

    def get_meta_class(self):
        return self.meta_class

    def get_protocol(self):
        return settings.SITE_PROTOCOL

    def get_domain(self):
        return settings.SITE_DOMAIN

    def get_meta_title(self, context={}):
        return self.title

    def get_meta_description(self, context={}):
        return self.description

    def get_meta_keywords(self, context={}):
        return self.keywords

    def get_meta_url(self, context={}):
        return self.url

    def get_meta_image(self, context={}):
        return self.image

    def get_meta_object_type(self, context={}):
        return self.object_type or settings.SITE_TYPE

    def get_meta_site_name(self, context={}):
        return self.site_name or settings.SITE_NAME

    def get_context_data(self, **kwargs):
        context = super(MetadataMixin, self).get_context_data(**kwargs)
        context['meta'] = self.get_meta_class()(
            use_og=self.use_og,
            use_sites=self.use_sites,
            title=self.get_meta_title(context=context),
            description=self.get_meta_description(context=context),
            keywords=self.get_meta_keywords(context=context),
            image=self.get_meta_image(context=context),
            url=self.get_meta_url(context=context),
            object_type=self.get_meta_object_type(context=context),
            site_name=self.get_meta_site_name(context=context),
        )
        return context
