from django.contrib.auth.models import User
from rest_framework import permissions, viewsets
from rest_framework.response import Response

from .serializers import UserSerializer


class UsersView(viewsets.ReadOnlyModelViewSet):
    """Read-only viewset for listing and retrieving users."""

    queryset = User.objects.all()
    serializer_class = UserSerializer


class CurrentUserView(viewsets.ViewSet):
    """Return the currently authenticated user, or an anonymous payload."""

    permission_classes = (permissions.IsAuthenticatedOrReadOnly,)

    def list(self, request, format=None):
        user_obj = self.request.user
        if not user_obj.is_authenticated:
            return Response({
                'id': None,
                'username': '',
                'is_authenticated': False,
                'is_staff': False,
            })
        serializer = UserSerializer(user_obj, context={'request': request})
        return Response(serializer.data)
