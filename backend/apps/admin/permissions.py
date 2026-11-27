from rest_framework.permissions import BasePermission


class IsSuperUser(BasePermission):
    """Allow only authenticated superusers (is_superuser=True)."""

    message = "Admin access required."

    def has_permission(self, request, view):
        user = getattr(request, 'user', None)
        return bool(
            user
            and user.is_authenticated
            and getattr(user, 'is_superuser', False)
        )
