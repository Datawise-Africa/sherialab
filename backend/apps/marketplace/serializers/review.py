"""
Review serializers (spec §53–§60, Phase 10).

The public shape is an explicit allowlist, like every other public serializer
here, and it is unusually strict about one thing: **who wrote a review is not
public detail**. A client's email on a five-star review of a divorce lawyer is a
disclosure about that client's life, not a credibility signal. Reviews carry a
display name the client can set, defaulting to their first initial.

`moderation_notes` and `moderated_by` never appear outside the admin serializer.
"""

from rest_framework import serializers

from apps.marketplace.models import (
    LegalRequest,
    Review,
    ReviewReport,
    ReviewStatus,
)


class PublicReviewSerializer(serializers.ModelSerializer):
    """A review as it appears on a public profile (spec §60)."""

    author = serializers.CharField(source='author_display', read_only=True)
    is_mine = serializers.SerializerMethodField()
    is_invited = serializers.BooleanField(read_only=True)

    class Meta:
        model = Review
        fields = [
            'id', 'author', 'rating', 'comment', 'is_mine', 'is_invited',
            'created_at', 'updated_at',
        ]
        # `client`, `legal_request`, `invitation` and `conversation` are absent
        # by design: publishing them would tie a named person to a specific
        # legal matter.
        #
        # `is_invited` is the deliberate exception. It says nothing about who
        # the reviewer is, and a reader weighing a rating should know whether it
        # was earned through the platform or solicited by the professional.

    def get_is_mine(self, obj):
        user = getattr(self.context.get('request'), 'user', None)
        return obj.is_authored_by(user)


class OwnReviewSerializer(PublicReviewSerializer):
    """
    The author's view of their own review.

    Adds the moderation state, so a client whose review was hidden is told that
    rather than watching it silently disappear.
    """

    professional = serializers.SerializerMethodField()
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta(PublicReviewSerializer.Meta):
        fields = PublicReviewSerializer.Meta.fields + [
            'professional', 'status', 'status_display', 'legal_request',
        ]
        read_only_fields = ['status', 'legal_request']

    def get_professional(self, obj):
        return {
            'id': obj.professional.pk if obj.professional else None,
            'type': obj.professional_type,
            'name': obj.professional_name,
        }


class ReviewCreateSerializer(serializers.ModelSerializer):
    """
    Leaving a review.

    The client names the **engagement**, not the professional: the target is
    derived from the request, so a payload cannot point a five-star rating at
    someone the client never dealt with.
    """

    legal_request = serializers.PrimaryKeyRelatedField(queryset=LegalRequest.objects.all())

    class Meta:
        model = Review
        fields = ['legal_request', 'rating', 'comment']

    def validate_rating(self, value):
        if not 1 <= value <= 5:
            raise serializers.ValidationError("Rate between 1 and 5 stars.")
        return value

    def validate(self, attrs):
        errors = Review.eligibility_errors(
            client=self.context['request'].user,
            legal_request=attrs.get('legal_request'),
        )
        if errors:
            raise serializers.ValidationError({'detail': errors[0], 'errors': errors})
        return attrs

    def create(self, validated_data):
        """Target and conversation come from the engagement, never from input."""
        legal_request = validated_data['legal_request']
        return Review.objects.create(
            client=self.context['request'].user,
            lawyer=legal_request.lawyer,
            firm=legal_request.firm,
            conversation=getattr(legal_request, 'conversation', None),
            **validated_data,
        )


class ReviewUpdateSerializer(serializers.ModelSerializer):
    """
    Editing your own review.

    Only the rating and the words. Changing the target or the engagement would
    let an author move a review onto a professional it was never earned against.
    """

    class Meta:
        model = Review
        fields = ['rating', 'comment']

    def validate_rating(self, value):
        if not 1 <= value <= 5:
            raise serializers.ValidationError("Rate between 1 and 5 stars.")
        return value


class EligibleEngagementSerializer(serializers.ModelSerializer):
    """
    An engagement the client may review (spec §55, §56).

    Deliberately shaped like a prompt rather than a request record: this feeds
    the "you can review X" card, so it carries who and about what, nothing else.
    """

    professional = serializers.SerializerMethodField()
    practice_area = serializers.CharField(source='practice_area.name', read_only=True)
    conversation_id = serializers.SerializerMethodField()

    class Meta:
        model = LegalRequest
        fields = [
            'id', 'professional', 'title', 'practice_area',
            'conversation_id', 'responded_at',
        ]

    def get_professional(self, obj):
        target = obj.target
        return {
            'id': target.pk if target else None,
            'type': obj.target_type,
            'name': obj.target_name,
        }

    def get_conversation_id(self, obj):
        conversation = getattr(obj, 'conversation', None)
        return conversation.pk if conversation else None


class ReviewReportSerializer(serializers.ModelSerializer):
    """A professional flagging a review for moderation (spec §59)."""

    class Meta:
        model = ReviewReport
        fields = ['reason', 'details']

    def validate_details(self, value):
        return value.strip()


class AdminReviewSerializer(serializers.ModelSerializer):
    """
    The moderator's view — everything, including who actually wrote it.

    An administrator deciding whether a review is genuine needs the real
    identity and the engagement behind it; that is the whole job. This serializer
    is only ever reachable behind `IsMarketplaceAdmin`.
    """

    # `allow_null` because an invited reviewer has no account behind them.
    client_email = serializers.EmailField(
        source='client.email', read_only=True, allow_null=True
    )
    professional = serializers.SerializerMethodField()
    reports = serializers.SerializerMethodField()
    open_report_count = serializers.SerializerMethodField()

    # Provenance. A moderator judging an invited review is judging something the
    # professional solicited and the platform never witnessed — which is most of
    # what the decision turns on, so it cannot be left off this view.
    is_invited = serializers.BooleanField(read_only=True)
    author = serializers.CharField(source='author_display', read_only=True)
    invited_by_email = serializers.EmailField(
        source='invitation.created_by.email', read_only=True, allow_null=True
    )
    invited_contact = serializers.SerializerMethodField()

    class Meta:
        model = Review
        fields = [
            'id', 'client_email', 'author', 'professional',
            'rating', 'comment', 'status',
            'is_invited', 'invitation', 'invited_by_email', 'invited_contact',
            'legal_request', 'conversation',
            'reports', 'open_report_count',
            'moderated_by', 'moderated_at', 'moderation_notes',
            'created_at', 'updated_at',
        ]

    def get_invited_contact(self, obj):
        """
        The address the invitation went to, so a moderator can spot a
        professional inviting themselves under a different name.
        """
        if not obj.invitation_id:
            return None
        return {
            'name': obj.invitation.client_name,
            'email': obj.invitation.email,
            'phone': obj.invitation.phone,
        }

    def get_professional(self, obj):
        return {
            'id': obj.professional.pk if obj.professional else None,
            'type': obj.professional_type,
            'name': obj.professional_name,
        }

    def get_reports(self, obj):
        return [
            {
                'reason': report.reason,
                'reason_display': report.get_reason_display(),
                'details': report.details,
                'reported_by': report.reported_by.email if report.reported_by else None,
                'resolved': report.resolved,
                'created_at': report.created_at,
            }
            for report in obj.reports.all()
        ]

    def get_open_report_count(self, obj):
        return sum(1 for report in obj.reports.all() if not report.resolved)


class ReviewModerationSerializer(serializers.Serializer):
    """
    An administrator's decision on a review (spec §91).

    Restricted to the three states moderation actually moves between. PENDING is
    absent: nothing sends a live review back to awaiting-moderation, and offering
    it would just be a way to make a rating disappear without a decision.
    """

    ACTIONS = {
        'publish': ReviewStatus.PUBLISHED,
        'hide': ReviewStatus.HIDDEN,
        'remove': ReviewStatus.REMOVED,
    }

    action = serializers.ChoiceField(choices=sorted(ACTIONS))
    notes = serializers.CharField(required=False, allow_blank=True, default='')
    resolve_reports = serializers.BooleanField(default=True)

    @property
    def target_status(self):
        return self.ACTIONS[self.validated_data['action']]

    def validate(self, attrs):
        # Taking a review down is a judgement about a named professional and a
        # named client; the reason has to be on the record.
        if attrs['action'] in ('hide', 'remove') and not attrs.get('notes', '').strip():
            raise serializers.ValidationError({
                'notes': "Say why this review is being taken down.",
            })
        return attrs
