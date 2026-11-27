"""
Administrator-facing serializers for the verification queue (spec §88–§92).

These intentionally expose what the owner-facing serializers hide — internal
review notes, the reviewer's identity, the audit history — and are only ever
used behind `IsMarketplaceAdmin`.
"""

from rest_framework import serializers

from apps.marketplace.models import (
    FirmProfile,
    LawyerProfile,
    MarketplaceAuditLog,
    ModerationAction,
    ProfileStatus,
)

from .firm import FirmProfileSerializer
from .lawyer import LawyerProfileSerializer


class AuditLogEntrySerializer(serializers.ModelSerializer):
    actor_email = serializers.EmailField(source='actor.email', read_only=True, default=None)
    action_display = serializers.CharField(source='get_action_display', read_only=True)

    class Meta:
        model = MarketplaceAuditLog
        fields = [
            'id', 'action', 'action_display', 'actor_email',
            'previous_status', 'new_status', 'notes', 'created_at',
        ]


class QueueEntrySerializer(serializers.Serializer):
    """
    Compact row for the verification queue list.

    A queue of hundreds should not ship full profiles; the admin opens one to
    see everything.
    """

    id = serializers.CharField()
    name = serializers.SerializerMethodField()
    status = serializers.CharField()
    submitted_at = serializers.DateTimeField()
    created_at = serializers.DateTimeField()
    document_count = serializers.SerializerMethodField()

    def get_name(self, obj):
        return obj.public_name

    def get_document_count(self, obj):
        return obj.verification_documents.count()


class LawyerModerationSerializer(LawyerProfileSerializer):
    """Full lawyer profile plus the moderation trail."""

    review_notes = serializers.CharField(read_only=True)
    reviewed_by_email = serializers.EmailField(source='reviewed_by.email', read_only=True, default=None)
    audit_entries = AuditLogEntrySerializer(many=True, read_only=True)

    class Meta(LawyerProfileSerializer.Meta):
        fields = LawyerProfileSerializer.Meta.fields + [
            'review_notes', 'reviewed_by_email', 'audit_entries',
        ]


class FirmModerationSerializer(FirmProfileSerializer):
    """Full firm profile plus the moderation trail."""

    review_notes = serializers.CharField(read_only=True)
    reviewed_by_email = serializers.EmailField(source='reviewed_by.email', read_only=True, default=None)
    audit_entries = AuditLogEntrySerializer(many=True, read_only=True)

    class Meta(FirmProfileSerializer.Meta):
        fields = FirmProfileSerializer.Meta.fields + [
            'review_notes', 'reviewed_by_email', 'audit_entries',
        ]


class ModerationDecisionSerializer(serializers.Serializer):
    """
    An administrator's decision on a profile.

    The action, not a raw status, is what the API accepts — so the set of legal
    transitions lives in one place instead of being re-derived by every caller.
    """

    ACTION_TO_STATUS = {
        ModerationAction.APPROVED: ProfileStatus.APPROVED,
        ModerationAction.REJECTED: ProfileStatus.REJECTED,
        ModerationAction.INFO_REQUESTED: ProfileStatus.DRAFT,
        ModerationAction.SUSPENDED: ProfileStatus.SUSPENDED,
        ModerationAction.REACTIVATED: ProfileStatus.APPROVED,
    }

    action = serializers.ChoiceField(choices=list(ACTION_TO_STATUS.keys()))
    notes = serializers.CharField(required=False, allow_blank=True, default='')

    def validate(self, attrs):
        """A rejection or an information request must say why."""
        needs_reason = {ModerationAction.REJECTED, ModerationAction.INFO_REQUESTED}
        if attrs['action'] in needs_reason and not attrs.get('notes', '').strip():
            raise serializers.ValidationError({
                'notes': "Explain the decision — the professional is shown this text."
            })
        return attrs

    @property
    def target_status(self):
        return self.ACTION_TO_STATUS[self.validated_data['action']]
