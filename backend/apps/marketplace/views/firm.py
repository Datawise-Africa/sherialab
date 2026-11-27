"""
Law firm onboarding and membership endpoints (spec §23–§32, Phases 4 and 5).

Unlike the lawyer views, these are addressed by firm id rather than "me": a user
can administer more than one firm, and firm authority comes from membership, not
from the account itself. Every view therefore resolves the firm and then checks
the requester's role on it.
"""

from django.db import transaction
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.generics import ListCreateAPIView, RetrieveUpdateDestroyAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.marketplace.models import (
    FirmMember,
    FirmMemberRole,
    FirmOffice,
    FirmProfile,
)
from apps.marketplace.permissions import is_firm_admin
from apps.marketplace.serializers import (
    FirmMemberSerializer,
    FirmOfficeSerializer,
    FirmProfileSerializer,
)

from .lawyer import require_editable


def get_administered_firm(request, firm_id):
    """
    Resolve a firm the requester may administer.

    Returns 404 rather than 403 for a firm they have no relationship with, so
    the endpoint cannot be used to probe which firm ids exist.
    """
    firm = FirmProfile.objects.filter(pk=firm_id).first()
    if firm is None:
        raise NotFound("Firm not found.")
    if not is_firm_admin(request.user, firm):
        membership = FirmMember.objects.filter(
            firm=firm, user=request.user, is_active=True
        ).exists()
        if membership:
            raise PermissionDenied("Only a firm administrator can manage the firm.")
        raise NotFound("Firm not found.")
    return firm


class MyFirmsView(APIView):
    """
    GET /api/marketplace/firms/mine/

    Every firm the requester belongs to, with the role they hold — this is what
    the dashboard uses to decide whether to show firm management at all.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        memberships = (
            FirmMember.objects
            .filter(user=request.user, is_active=True)
            .select_related('firm')
        )
        return Response([
            {
                'firm': FirmProfileSerializer(m.firm, context={'request': request}).data,
                'role': m.role,
                'is_firm_admin': m.is_firm_admin,
            }
            for m in memberships
        ])


class FirmManageView(APIView):
    """
    GET / PATCH  /api/marketplace/firms/<firm_id>/manage/

    The firm equivalent of the lawyer wizard: PATCH any subset per step.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request, firm_id):
        firm = get_administered_firm(request, firm_id)
        return Response(FirmProfileSerializer(firm, context={'request': request}).data)

    def patch(self, request, firm_id):
        firm = require_editable(get_administered_firm(request, firm_id))
        serializer = FirmProfileSerializer(
            firm, data=request.data, partial=True, context={'request': request}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class FirmSubResourceMixin:
    """Scopes a sub-resource to a firm the requester administers."""

    permission_classes = [IsAuthenticated]

    def get_firm(self):
        return get_administered_firm(self.request, self.kwargs['firm_id'])

    def get_queryset(self):
        return self.model.objects.filter(firm=self.get_firm())

    def perform_create(self, serializer):
        serializer.save(firm=require_editable(self.get_firm()))

    def perform_update(self, serializer):
        require_editable(self.get_firm())
        serializer.save()

    def perform_destroy(self, instance):
        require_editable(self.get_firm())
        instance.delete()


class FirmOfficeListCreateView(FirmSubResourceMixin, ListCreateAPIView):
    """GET / POST /api/marketplace/firms/<firm_id>/offices/"""

    serializer_class = FirmOfficeSerializer
    pagination_class = None
    model = FirmOffice

    @transaction.atomic
    def perform_create(self, serializer):
        firm = require_editable(self.get_firm())
        # The first office is automatically primary — a firm with offices but no
        # primary would have nothing to show on its search card.
        is_first = not firm.offices.exists()
        is_primary = serializer.validated_data.get('is_primary', False) or is_first
        if is_primary:
            firm.offices.filter(is_primary=True).update(is_primary=False)
        serializer.save(firm=firm, is_primary=is_primary)


class FirmOfficeDetailView(FirmSubResourceMixin, RetrieveUpdateDestroyAPIView):
    """GET / PATCH / DELETE /api/marketplace/firms/<firm_id>/offices/<entry_id>/"""

    serializer_class = FirmOfficeSerializer
    model = FirmOffice
    lookup_url_kwarg = 'entry_id'

    @transaction.atomic
    def perform_update(self, serializer):
        firm = require_editable(self.get_firm())
        if serializer.validated_data.get('is_primary'):
            firm.offices.filter(is_primary=True).exclude(pk=serializer.instance.pk).update(is_primary=False)
        serializer.save()


class FirmMemberListCreateView(FirmSubResourceMixin, ListCreateAPIView):
    """
    GET / POST /api/marketplace/firms/<firm_id>/members/

    Membership is editable regardless of profile status: a firm under review
    still needs to be able to correct who works there.
    """

    serializer_class = FirmMemberSerializer
    pagination_class = None
    model = FirmMember

    def get_serializer_context(self):
        return {**super().get_serializer_context(), 'firm': self.get_firm()}

    def perform_create(self, serializer):
        serializer.save()


class FirmMemberDetailView(FirmSubResourceMixin, RetrieveUpdateDestroyAPIView):
    """
    GET / PATCH / DELETE /api/marketplace/firms/<firm_id>/members/<entry_id>/

    Removal deactivates rather than deletes, keeping the record of who was at
    the firm when past requests and conversations were handled.
    """

    serializer_class = FirmMemberSerializer
    model = FirmMember
    lookup_url_kwarg = 'entry_id'

    def get_serializer_context(self):
        return {**super().get_serializer_context(), 'firm': self.get_firm()}

    def perform_update(self, serializer):
        serializer.save()

    def perform_destroy(self, instance):
        firm = self.get_firm()
        if instance.is_firm_admin:
            others = FirmMember.objects.filter(
                firm=firm,
                role__in=FirmMemberRole.admin_values(),
                is_active=True,
            ).exclude(pk=instance.pk).exists()
            if not others:
                raise PermissionDenied(
                    "This is the firm's only administrator. Promote someone else first."
                )
        instance.is_active = False
        instance.save(update_fields=['is_active', 'updated_at'])
