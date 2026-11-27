"""
Client legal request endpoints (spec §40–§47, Phase 8).

This is where the marketplace stops being a directory. Search is open to
everyone (spec §8), but every route here requires an account — sending or
receiving a legal matter is the point at which identity matters.

Two audiences share one resource, and they see different things:

    /requests/            the client's outbox — what they sent, and what came back
    /requests/inbox/      the professional's queue — what they were asked to take

Every queryset is scoped through `LegalRequest.objects.visible_to(...)` or one of
its two halves. Nothing here filters by id first and checks permission after:
a request holds someone's legal problem, so an unscoped lookup is a leak, not a
403 waiting to happen.
"""

from django.db import IntegrityError, transaction
from rest_framework import status
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.marketplace.models import LegalRequest, RequestStatus
from apps.marketplace.permissions import IsClient, IsProfessional
from apps.marketplace.notifications import (
    notify_request_accepted,
    notify_request_declined,
    notify_request_received,
)
from apps.marketplace.serializers import (
    InboxRequestSerializer,
    LegalRequestCreateSerializer,
    LegalRequestSerializer,
    RequestDecisionSerializer,
)

from .public import MarketplacePagination

# Relations every serialized request touches. Listed once so the inbox and the
# outbox cannot drift into different query counts.
REQUEST_RELATIONS = ('client', 'lawyer', 'firm', 'practice_area', 'specialization', 'county')


def get_visible_request(request, request_id):
    """
    Resolve a request the caller is a party to.

    404 rather than 403 for everything else: distinguishing "not yours" from
    "does not exist" would confirm that a given id is a real legal matter.
    """
    instance = (
        LegalRequest.objects
        .visible_to(request.user)
        .select_related(*REQUEST_RELATIONS)
        .filter(pk=request_id)
        .first()
    )
    if instance is None:
        raise NotFound("Request not found.")
    return instance


class LegalRequestListCreateView(ListAPIView):
    """
    GET  /api/marketplace/requests/  — requests the client has sent
    POST /api/marketplace/requests/  — contact a lawyer or firm (spec §40)

    Free: no payment gate stands between this call and the professional's inbox
    (spec §41). The request is created with `payment_required=False`, which is
    the switch a future paid flow flips rather than a code path it adds.

    Clients only. An advocate does not brief another advocate through the
    directory that lists them both, a firm does not shop for counsel here, and
    an administrator overseeing the marketplace is not a participant in it.
    """

    permission_classes = [IsClient]
    pagination_class = MarketplacePagination
    serializer_class = LegalRequestSerializer

    def get_queryset(self):
        queryset = (
            LegalRequest.objects
            .for_client(self.request.user)
            .select_related(*REQUEST_RELATIONS)
        )
        requested_status = self.request.query_params.get('status')
        if requested_status in RequestStatus.values:
            queryset = queryset.filter(status=requested_status)
        return queryset

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        serializer = LegalRequestCreateSerializer(
            data=request.data, context={'request': request}
        )
        serializer.is_valid(raise_exception=True)

        try:
            instance = serializer.save(client=request.user)
        except IntegrityError:
            # The one-pending-per-target constraint. Reached when two submissions
            # race, or when the client re-posts a form they already sent.
            return Response(
                {'detail': "You already have a pending request with this professional."},
                status=status.HTTP_409_CONFLICT,
            )

        notify_request_received(instance)

        return Response(
            LegalRequestSerializer(instance, context={'request': request}).data,
            status=status.HTTP_201_CREATED,
        )


class LegalRequestDetailView(APIView):
    """
    GET /api/marketplace/requests/<request_id>/

    Serves both parties, and the shape differs by who is asking: the client gets
    their own submission back, the professional gets the inbox view with the
    client's identity attached.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request, request_id):
        instance = get_visible_request(request, request_id)
        return Response(serialize_for(instance, request))


class LegalRequestCancelView(APIView):
    """
    POST /api/marketplace/requests/<request_id>/cancel/

    The client withdraws. Only while pending — once a professional has accepted,
    the engagement exists and ending it belongs to the conversation, not to a
    unilateral cancel.
    """

    permission_classes = [IsClient]

    def post(self, request, request_id):
        instance = get_visible_request(request, request_id)

        if instance.client_id != request.user.id:
            raise PermissionDenied("Only the client who sent this request can cancel it.")
        if not instance.is_pending:
            return Response(
                {'detail': f"This request is already '{instance.get_status_display()}'."},
                status=status.HTTP_409_CONFLICT,
            )

        instance.cancel()
        return Response(LegalRequestSerializer(instance, context={'request': request}).data)


class RequestInboxView(ListAPIView):
    """
    GET /api/marketplace/requests/inbox/

    The professional's queue (spec §45, §46). `target_type` says whether a row
    was addressed to the advocate or to their firm — an account is one or the
    other, so this is a label on the request, not two hats on the reader.

    `?status=` filters; the unfiltered list is every request ever received, which
    is what a dashboard wants for its counts.
    """

    permission_classes = [IsProfessional]
    pagination_class = MarketplacePagination
    serializer_class = InboxRequestSerializer

    def get_queryset(self):
        queryset = (
            LegalRequest.objects
            .for_professional(self.request.user)
            .select_related(*REQUEST_RELATIONS)
        )
        requested_status = self.request.query_params.get('status')
        if requested_status in RequestStatus.values:
            queryset = queryset.filter(status=requested_status)
        return queryset

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        # The badge count the dashboard renders, so it does not need a second
        # call with ?status=pending just to size the notification dot.
        response.data['pending_count'] = (
            LegalRequest.objects.for_professional(request.user).pending().count()
        )
        return response


class RequestDecisionView(APIView):
    """
    Shared accept / decline handling (spec §47).

    Subclasses set `decision`. Both are POST with an optional `note`, and both
    refuse anything that is no longer pending, so a decline cannot overwrite an
    acceptance made seconds earlier in another tab.
    """

    permission_classes = [IsProfessional]
    decision = None

    @transaction.atomic
    def post(self, request, request_id):
        instance = get_visible_request(request, request_id)

        if not instance.is_actionable_by(request.user):
            raise PermissionDenied(
                "Only the professional this request was sent to can respond to it."
            )
        if not instance.can_be_actioned:
            return Response(
                {'detail': f"This request is already '{instance.get_status_display()}'."},
                status=status.HTTP_409_CONFLICT,
            )

        serializer = RequestDecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        note = serializer.validated_data.get('note', '')

        if self.decision == RequestStatus.ACCEPTED:
            # Spec §47 opens a conversation here. Phase 9 creates it inside this
            # transaction; until then acceptance is the whole of the state change.
            instance.accept(actor=request.user, note=note)
            notify_request_accepted(instance)
        else:
            instance.decline(actor=request.user, note=note)
            notify_request_declined(instance)

        return Response(InboxRequestSerializer(instance, context={'request': request}).data)


class RequestAcceptView(RequestDecisionView):
    """POST /api/marketplace/requests/<request_id>/accept/"""

    decision = RequestStatus.ACCEPTED


class RequestDeclineView(RequestDecisionView):
    """POST /api/marketplace/requests/<request_id>/decline/"""

    decision = RequestStatus.DECLINED


def serialize_for(instance, request):
    """
    Pick the serializer that matches the caller's side of the request.

    The client sees their own submission; the professional sees the inbox view.
    An administrator reading through `visible_to` gets the client's view, which
    is the fuller of the two.
    """
    if instance.client_id == request.user.id:
        return LegalRequestSerializer(instance, context={'request': request}).data
    return InboxRequestSerializer(instance, context={'request': request}).data
