"""
The advocate's own profile endpoint (the dashboard).

There is no create here any more. A lawyer profile now exists only because an
administrator approved a join application, which is what makes the practising
number on it mean something — a self-created profile would be an unverified
one, and the old wizard's DRAFT rows had no route to publication once
`submit/` was removed.
"""

from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.marketplace.models import LawyerProfile
from apps.marketplace.serializers import LawyerProfileSerializer


def get_own_profile(request):
    """The requester's lawyer profile, or None."""
    return LawyerProfile.objects.filter(user=request.user).first()


def require_own_profile(request):
    """The requester's lawyer profile, or a 404-style error."""
    from rest_framework.exceptions import NotFound

    profile = get_own_profile(request)
    if profile is None:
        raise NotFound("You do not have a lawyer profile yet. Create one first.")
    return profile


def require_editable(profile):
    """
    Guard every mutation.

    Without this a lawyer could keep editing while an administrator is reviewing
    them, so the profile approved would not be the profile assessed.
    """
    if not profile.is_editable:
        raise PermissionDenied(
            f"This profile cannot be edited while its status is "
            f"'{profile.get_status_display()}'."
        )
    return profile


class LawyerProfileMeView(APIView):
    """
    GET / PATCH  /api/marketplace/lawyers/me/

    The advocate's dashboard. GET returns their profile; PATCH saves the
    descriptive fields they own. Identity, credential and practice areas are
    read-only here — see `LawyerProfileSerializer`.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        profile = require_own_profile(request)
        return Response(self._serialize(profile))

    def patch(self, request):
        profile = require_editable(require_own_profile(request))
        serializer = LawyerProfileSerializer(
            profile, data=request.data, partial=True, context=self._context()
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(self._serialize(profile))

    def _context(self):
        return {'request': self.request}

    def _serialize(self, profile):
        return LawyerProfileSerializer(profile, context=self._context()).data
