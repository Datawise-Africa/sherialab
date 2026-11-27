"""
Adding an advocate to a firm's roster, after the firm is already live.

Two ends of one queue: the firm asks (`firms/<firm_id>/roster-requests/`) and
an administrator decides (`admin/roster-requests/…`). Nothing is added to a
firm's public page in between — see `FirmRosterRequest` for why the roster is
not the firm's to edit directly.
"""

from django.db import transaction
from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.generics import ListAPIView, ListCreateAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from ..models import ApplicationStatus, FirmRosterRequest
from ..onboarding import (
    ApplicationError,
    approve_roster_request,
    reject_roster_request,
    send_roster_request_to_reviewers,
)
from ..permissions import IsMarketplaceAdmin
from ..serializers import (
    ApplicationDecisionSerializer,
    FirmRosterRequestQueueSerializer,
    FirmRosterRequestSerializer,
)
from .firm import get_administered_firm


class FirmRosterRequestListCreateView(ListCreateAPIView):
    """
    GET / POST /api/marketplace/firms/<firm_id>/roster-requests/

    Firm administrators only, like every other firm management route. A member
    who is not an administrator can see the roster on the firm's page but
    cannot ask for it to be changed.

    Deliberately available whatever the firm's status: a firm under review or
    reopened for edits still needs to be able to say who works there.
    """

    permission_classes = [IsAuthenticated]
    serializer_class = FirmRosterRequestSerializer
    pagination_class = None

    def get_firm(self):
        # Resolved once per request: the list, the serializer context and the
        # create path all need it, and each call is a query plus a role check.
        if not hasattr(self, '_firm'):
            self._firm = get_administered_firm(self.request, self.kwargs['firm_id'])
        return self._firm

    def get_queryset(self):
        return (
            FirmRosterRequest.objects
            .filter(firm=self.get_firm())
            .prefetch_related('practice_areas')
            .select_related('requested_by')
        )

    def get_serializer_context(self):
        return {**super().get_serializer_context(), 'firm': self.get_firm()}

    @transaction.atomic
    def perform_create(self, serializer):
        roster_request = serializer.save()
        # Told at the moment it is asked, with the number to check on LSK.
        send_roster_request_to_reviewers(roster_request)


class RosterRequestQueueView(ListAPIView):
    """
    GET /api/marketplace/admin/roster-requests/

    Oldest first and open by default, matching the application queue: a firm
    that asked first should not wait behind one that asked this morning.
    """

    permission_classes = [IsAuthenticated, IsMarketplaceAdmin]
    serializer_class = FirmRosterRequestQueueSerializer

    def get_queryset(self):
        queryset = (
            FirmRosterRequest.objects
            .select_related('firm', 'requested_by')
            .prefetch_related('practice_areas')
        )

        requested = self.request.query_params.getlist('status')
        valid = [s for s in requested if s in ApplicationStatus.values]
        queryset = queryset.filter(status__in=valid or ApplicationStatus.open_values())

        firm_id = self.request.query_params.get('firm')
        if firm_id:
            queryset = queryset.filter(firm_id=firm_id)

        return queryset.order_by('requested_at')


class RosterRequestDetailView(APIView):
    """
    GET  /api/marketplace/admin/roster-requests/<pk>/ — the request in full.
    POST — approve or reject, with the same payload as an application decision.
    """

    permission_classes = [IsAuthenticated, IsMarketplaceAdmin]

    def get_object(self, pk):
        roster_request = (
            FirmRosterRequest.objects
            .select_related('firm', 'requested_by')
            .prefetch_related('practice_areas')
            .filter(pk=pk)
            .first()
        )
        if roster_request is None:
            raise NotFound("Request not found.")
        return roster_request

    def get(self, request, pk):
        return Response(
            FirmRosterRequestQueueSerializer(self.get_object(pk)).data
        )

    @transaction.atomic
    def post(self, request, pk):
        roster_request = self.get_object(pk)

        decision = ApplicationDecisionSerializer(data=request.data)
        decision.is_valid(raise_exception=True)
        notes = decision.validated_data['notes']

        try:
            if decision.validated_data['action'] == 'approve':
                approve_roster_request(
                    roster_request, actor=request.user, notes=notes
                )
            else:
                reject_roster_request(
                    roster_request, actor=request.user, notes=notes
                )
        except ApplicationError as exc:
            # A stale queue — the advocate arrived by another route while this
            # waited. The administrator can act on that, so it is a 400.
            raise ValidationError({'detail': str(exc)}) from exc

        roster_request.refresh_from_db()
        return Response(
            FirmRosterRequestQueueSerializer(roster_request).data,
            status=status.HTTP_200_OK,
        )
