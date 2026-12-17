from rest_framework import permissions, viewsets

from blogging.models import BlogContent, BlogContentType, BlogParent
from blogging.rest.permissions import IsAdminOrAuthorOrReadOnly, IsStaffOrReadOnly
from blogging.rest.serializers import (
    BlogContentSerializer,
    BlogContentTypeSerializer,
    BlogParentSerializer,
)


class BlogContentViewSet(viewsets.ModelViewSet):
    """CRUD API for BlogContent posts."""

    queryset = BlogContent.objects.all()
    serializer_class = BlogContentSerializer
    permission_classes = (
        permissions.IsAuthenticatedOrReadOnly,
        IsAdminOrAuthorOrReadOnly,
    )

    def perform_create(self, serializer):
        serializer.save(author_id=self.request.user)


class BlogParentViewSet(viewsets.ModelViewSet):
    """CRUD API for BlogParent sections."""

    queryset = BlogParent.objects.all()
    serializer_class = BlogParentSerializer
    permission_classes = (IsStaffOrReadOnly,)


class BlogContentTypeViewSet(viewsets.ModelViewSet):
    """CRUD API for BlogContentType definitions."""

    queryset = BlogContentType.objects.all()
    serializer_class = BlogContentTypeSerializer
    permission_classes = (IsStaffOrReadOnly,)
