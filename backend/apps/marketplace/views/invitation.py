"""
Past-client review invitation endpoints (spec §61–§65, Phase 11).

Two audiences, and the split is the security model:

    professional   authenticated; creates, lists and revokes their own
                   invitations, and is the only one who ever sees a token
    past client    anonymous, holding a token; can read who invited them and
                   submit exactly one review

The public endpoints take the token from the URL and nothing else. There is no
payload naming a professional, so a token cannot be pointed at someone it was
not issued for.
"""

from django.db import IntegrityError, transaction
from rest_framework import status
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.generics import ListAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.marketplace.models import (
    FirmProfile,
    InvitationStatus,
    LawyerProfile,
    ReviewInvitation,
    recalculate_rating,
)
from apps.marketplace.models.invitation import INVITATION_DAILY_LIMIT
from apps.marketplace.notifications import send_invitation_email
from apps.marketplace.permissions import is_firm_admin
from apps.marketplace.serializers import (
    InvitationCreateSerializer,
    InvitationSerializer,
    InvitedReviewCreateSerializer,
    PublicInvitationSerializer,
)
from apps.marketplace.serializers.invitation import over_daily_limit

from .public import MarketplacePagination

INVITATION_NOT_FOUND = "This invitation link is not valid."


def resolve_professional(user, firm_id=None):
    """
    Which profile the caller is inviting on behalf of.

    A firm id means "invite as this firm", and requires firm-administrator
    rights (spec §84) — an ordinary associate cannot solicit reviews in the
    firm's name. Otherwise it is the caller's own advocate profile.

    Returns `(profile, error_message)`.
    """
    if firm_id:
        firm = FirmProfile.objects.filter(pk=firm_id).first()
        if not firm:
            return None, "Firm not found."
        if not is_firm_admin(user, firm):
            return None, "Only firm administrators can invite past clients."
        return firm, None

    profile = LawyerProfile.objects.filter(user=user).first()
    if not profile:
        return None, (
            "You need an advocate profile, or firm administrator rights, to "
            "invite past clients."
        )
    return profile, None


class InvitationListCreateView(APIView):
    """
    GET  /api/marketplace/invitations/          the caller's invitation history
    POST /api/marketplace/invitations/          issue a new one

    History is part of the abuse controls (spec §65), not a convenience: an
    invitation nobody can review after the fact is one nobody can investigate.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        profile, error = resolve_professional(
            request.user, request.query_params.get('firm')
        )
        if error:
            raise PermissionDenied(error)

        invitations = ReviewInvitation.objects.for_professional(profile)
        paginator = MarketplacePagination()
        page = paginator.paginate_queryset(invitations, request, view=self)
        serializer = InvitationSerializer(
            page, many=True, context={'request': request}
        )
        return paginator.get_paginated_response(serializer.data)

    def post(self, request):
        profile, error = resolve_professional(
            request.user, request.data.get('firm')
        )
        if error:
            raise PermissionDenied(error)

        # Rate limit before validating: the cheapest rejection first, and it
        # means a script cannot probe for valid payloads at full speed.
        if over_daily_limit(profile):
            return Response(
                {
                    'detail': (
                        f"You can send up to {INVITATION_DAILY_LIMIT} "
                        f"invitations a day. Try again tomorrow."
                    )
                },
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        serializer = InvitationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        target = (
            {'lawyer': profile}
            if isinstance(profile, LawyerProfile)
            else {'firm': profile}
        )

        try:
            invitation = ReviewInvitation.objects.create(
                created_by=request.user,
                **target,
                **serializer.validated_data,
            )
        except IntegrityError:
            # The partial unique constraint on (professional, email) while
            # pending. Re-inviting the same address is how a professional
            # pressures someone into reviewing.
            return Response(
                {
                    'detail': (
                        "You already have a pending invitation for that email "
                        "address."
                    )
                },
                status=status.HTTP_409_CONFLICT,
            )

        # Best-effort: if the client gave an email we send the link, but the
        # professional is still shown it. Delivery is not guaranteed here (no
        # queue, no retry), so telling them "sent, nothing more to do" when it
        # silently failed would be worse than letting them send it themselves.
        emailed = send_invitation_email(invitation)

        payload = InvitationSerializer(invitation, context={'request': request}).data
        payload['email_sent'] = emailed
        return Response(payload, status=status.HTTP_201_CREATED)


class InvitationDetailView(APIView):
    """
    POST /api/marketplace/invitations/<id>/revoke/   withdraw an unspent one

    Revoking is not deletion: the row stays, so the history stays complete —
    which is the point of keeping a history at all (spec §65).
    """

    permission_classes = [IsAuthenticated]

    def post(self, request, invitation_id):
        invitation = ReviewInvitation.objects.filter(pk=invitation_id).first()
        if not invitation:
            raise NotFound(INVITATION_NOT_FOUND)

        profile, error = resolve_professional(
            request.user,
            invitation.firm_id if invitation.firm_id else None,
        )
        # 404 rather than 403: confirming that an id names a real invitation
        # would leak one professional's activity to another.
        if error or invitation.professional != profile:
            raise NotFound(INVITATION_NOT_FOUND)

        if invitation.status != InvitationStatus.PENDING:
            return Response(
                {'detail': "Only a pending invitation can be withdrawn."},
                status=status.HTTP_409_CONFLICT,
            )

        invitation.revoke()
        return Response(
            InvitationSerializer(invitation, context={'request': request}).data
        )


class PublicInvitationView(APIView):
    """
    GET /api/marketplace/invitations/<token>/

    Anonymous. Tells the invitee who is asking, and nothing else.
    """

    permission_classes = [AllowAny]

    def get(self, request, token):
        invitation = ReviewInvitation.objects.filter(token=token).first()
        # An expired or spent token is indistinguishable from a wrong one, so a
        # leaked link cannot be used to confirm that an invitation existed.
        if not invitation or not invitation.is_redeemable:
            raise NotFound(INVITATION_NOT_FOUND)
        return Response(PublicInvitationSerializer(invitation).data)


class InvitedReviewCreateView(APIView):
    """
    POST /api/marketplace/invitations/<token>/review/

    Anonymous. Spends the token and creates a PENDING review.
    """

    permission_classes = [AllowAny]

    def post(self, request, token):
        # Lock the row so two submissions racing on one link cannot both spend
        # it — the token is single-use and that has to hold under concurrency.
        with transaction.atomic():
            invitation = (
                ReviewInvitation.objects
                .select_for_update()
                .filter(token=token)
                .first()
            )
            if not invitation or not invitation.is_redeemable:
                raise NotFound(INVITATION_NOT_FOUND)

            serializer = InvitedReviewCreateSerializer(
                data=request.data,
                context={'invitation': invitation},
            )
            serializer.is_valid(raise_exception=True)
            review = serializer.save()
            invitation.mark_accepted()

        # PENDING is not a public status, so the professional's aggregates do
        # not move yet. Called anyway so the one place that owns this stays the
        # single path — approving the review later goes through the same call.
        recalculate_rating(review.professional)

        return Response(
            {
                'detail': (
                    "Thank you. Your review has been submitted and will appear "
                    "once our team has checked it."
                )
            },
            status=status.HTTP_201_CREATED,
        )
