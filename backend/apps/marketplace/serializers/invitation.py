"""
Past-client review invitation serializers (spec §61–§65, Phase 11).

Three audiences with sharply different views of the same row:

    professional   creates and lists their own invitations, and sees the token
                   (they have to share the link themselves — nothing sends it)
    past client    holds a token; sees only who invited them, never the
                   professional's contact details or other invitations
    review submit  spends the token, creating a PENDING review

The token appears in exactly one place: the creating professional's own view.
It is a bearer credential, so it must never surface in a public payload or in
another user's list.
"""

from django.conf import settings
from django.utils import timezone
from rest_framework import serializers

from apps.marketplace.models import (
    InvitationStatus,
    Review,
    ReviewInvitation,
    ReviewStatus,
)
from apps.marketplace.models.invitation import INVITATION_DAILY_LIMIT


class InvitationCreateSerializer(serializers.ModelSerializer):
    """
    Issuing an invitation.

    The professional is **not** taken from the body — it is resolved from the
    caller's own profile in the view. A payload naming the target would let one
    advocate mint invitations that credit another.
    """

    class Meta:
        model = ReviewInvitation
        fields = ['client_name', 'email', 'phone']

    def validate(self, attrs):
        if not attrs.get('email') and not attrs.get('phone'):
            raise serializers.ValidationError(
                "Add an email address or a phone number so you can send them "
                "the link."
            )
        return attrs

    def validate_client_name(self, value):
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise serializers.ValidationError("Enter the client's name.")
        return cleaned


class InvitationSerializer(serializers.ModelSerializer):
    """
    The professional's own view, including the shareable link.

    `status` is reported through `display_status` so a lapsed invitation reads
    as expired rather than still pending — expiry is derived from `expires_at`,
    not written by a job.
    """

    status = serializers.CharField(source='display_status', read_only=True)
    status_display = serializers.SerializerMethodField()
    invite_url = serializers.SerializerMethodField()
    is_redeemable = serializers.BooleanField(read_only=True)
    has_review = serializers.SerializerMethodField()

    class Meta:
        model = ReviewInvitation
        fields = [
            'id', 'client_name', 'email', 'phone',
            'status', 'status_display', 'is_redeemable', 'has_review',
            'invite_url', 'expires_at', 'accepted_at', 'created_at',
        ]

    def get_status_display(self, obj):
        return InvitationStatus(obj.display_status).label

    def get_invite_url(self, obj):
        """
        The link the professional sends on themselves.

        Nothing in this repo sends email or SMS, so returning the URL *is* the
        delivery mechanism for now. Only shown while the invitation can still
        be redeemed — handing back a dead link invites confusion.

        Built against `FRONTEND_URL`, not the API host: a past client opens this
        in a browser, and the review form lives in the frontend app. Falling
        back to the request host would hand them a link to an API origin that
        serves no such page.
        """
        if not obj.is_redeemable:
            return None

        path = f"/review-invitation/{obj.token}"
        base = (settings.FRONTEND_URL or '').rstrip('/')
        if base:
            return f"{base}{path}"

        # No frontend origin configured — fall back to the request host so the
        # token is at least recoverable in development.
        request = self.context.get('request')
        return request.build_absolute_uri(path) if request else path

    def get_has_review(self, obj):
        return hasattr(obj, 'review') and obj.review is not None


class PublicInvitationSerializer(serializers.ModelSerializer):
    """
    What the invitee sees when they open the link.

    Deliberately thin: who is asking, and nothing else. The professional's
    contact details, the invitee's own recorded phone number and every other
    invitation are all absent — a leaked token must not become a data source.
    """

    professional = serializers.SerializerMethodField()

    class Meta:
        model = ReviewInvitation
        fields = ['client_name', 'professional', 'expires_at']

    def get_professional(self, obj):
        return {
            'id': obj.professional.pk if obj.professional else None,
            'type': obj.professional_type,
            'name': obj.professional_name,
        }


class InvitedReviewCreateSerializer(serializers.Serializer):
    """
    Submitting a review against a token.

    Creates the review **PENDING**, not published (spec §63). A platform review
    publishes immediately because an engagement backs it; this one is vouched
    for by the person being rated, so an administrator sees it first.
    """

    rating = serializers.IntegerField(min_value=1, max_value=5)
    comment = serializers.CharField(allow_blank=True, max_length=2000, required=False)

    def validate(self, attrs):
        invitation = self.context['invitation']
        if not invitation.is_redeemable:
            raise serializers.ValidationError(
                "This invitation link is no longer valid."
            )
        return attrs

    def create(self, validated_data):
        invitation = self.context['invitation']
        return Review.objects.create(
            client=None,
            lawyer=invitation.lawyer,
            firm=invitation.firm,
            legal_request=None,
            invitation=invitation,
            invited_author_name=invitation.client_name,
            status=ReviewStatus.PENDING,
            rating=validated_data['rating'],
            comment=validated_data.get('comment', ''),
        )


def daily_invitation_count(professional):
    """Invitations this professional has issued in the last 24 hours."""
    since = timezone.now() - timezone.timedelta(days=1)
    return (
        ReviewInvitation.objects
        .for_professional(professional)
        .filter(created_at__gte=since)
        .count()
    )


def over_daily_limit(professional):
    return daily_invitation_count(professional) >= INVITATION_DAILY_LIMIT
