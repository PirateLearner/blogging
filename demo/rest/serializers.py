from django.contrib.auth.models import User
from rest_framework import serializers


class UserSerializer(serializers.HyperlinkedModelSerializer):
    """Serializer for Django User instances."""

    url = serializers.HyperlinkedIdentityField(view_name='user-detail')
    gravatar = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ('url', 'id', 'username', 'email', 'is_staff', 'gravatar')

    def get_gravatar(self, obj):
        return '#'
