from rest_framework import serializers

from blogging.models import BlogContent, BlogContentType, BlogParent


class BlogContentTypeSerializer(serializers.ModelSerializer):
    """Serializer for BlogContentType."""

    class Meta:
        model = BlogContentType
        fields = (
            'id',
            'content_type',
            'is_leaf',
            'fields_schema',
            'custom_template',
            'layout_schema',
        )


class BlogParentSerializer(serializers.ModelSerializer):
    """Serializer for BlogParent (sections)."""

    class Meta:
        model = BlogParent
        fields = (
            'id',
            'title',
            'parent',
            'slug',
            'data',
            'content_type',
            'template_choice',
            'featured',
        )
        read_only_fields = ('slug',)


class TagListField(serializers.ListField):
    """ListField that serializes a django-taggit TaggableManager as tag names."""

    def to_representation(self, value):
        if hasattr(value, 'names'):
            return list(value.names())
        return super().to_representation(value)


class BlogContentSerializer(serializers.ModelSerializer):
    """Serializer for BlogContent posts."""

    tags = TagListField(
        child=serializers.CharField(max_length=100),
        required=False,
    )

    class Meta:
        model = BlogContent
        fields = (
            'id',
            'title',
            'slug',
            'data',
            'author_id',
            'create_date',
            'last_modified',
            'published_flag',
            'publication_start',
            'special_flag',
            'featured',
            'url_path',
            'section',
            'content_type',
            'tags',
        )
        read_only_fields = ('slug', 'url_path', 'author_id', 'create_date', 'last_modified')

    def create(self, validated_data):
        tags = validated_data.pop('tags', None)
        instance = super().create(validated_data)
        if tags is not None:
            instance.tags.set(tags)
        return instance

    def update(self, instance, validated_data):
        tags = validated_data.pop('tags', None)
        instance = super().update(instance, validated_data)
        if tags is not None:
            instance.tags.set(tags)
        return instance
