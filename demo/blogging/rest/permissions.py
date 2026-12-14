from rest_framework import permissions


class IsAdminOrAuthorOrReadOnly(permissions.BasePermission):
    """Allow read-only access to anyone; write access to the author or staff."""

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        return bool(request.user and request.user.is_authenticated and (
            obj.author_id == request.user or request.user.is_staff
        ))


class IsStaffOrReadOnly(permissions.BasePermission):
    """Allow read-only access to anyone; write access to staff users only."""

    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        return bool(request.user and request.user.is_authenticated and request.user.is_staff)
