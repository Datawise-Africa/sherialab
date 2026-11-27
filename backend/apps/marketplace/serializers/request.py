"""
Legal request serializers (spec §40–§47, Phase 8).

Three shapes rather than one, because the two parties to a request are not
entitled to the same fields:

    Create    what a client may set. Target and taxonomy by id/slug.
    Client    the client's own view of a request they sent.
    Inbox     the professional's view — adds who is asking, and the contact
              details, but only once they have accepted (spec §94).

Written as explicit allowlists for the same reason as the public serializers: a
field added to the model later must not become visible to the other party just
because somebody forgot to exclude it.
"""

from rest_framework import serializers

from apps.marketplace.models import (
    County,
    FirmProfile,
    LawyerProfile,
    LegalRequest,
    PracticeArea,
    Specialization,
)


class RequestTargetSerializer(serializers.Serializer):
    """Who the request was sent to, enough to render a card and link through."""

    id = serializers.SerializerMethodField()
    type = serializers.SerializerMethodField()
    name = serializers.SerializerMethodField()
    is_verified = serializers.SerializerMethodField()

    def get_id(self, obj):
        return obj.target.pk if obj.target else None

    def get_type(self, obj):
        return obj.target_type

    def get_name(self, obj):
        return obj.target_name

    def get_is_verified(self, obj):
        return bool(obj.target and obj.target.verified_badge_active)


class LegalRequestCreateSerializer(serializers.ModelSerializer):
    """
    What the client submits from the Contact form (spec §40).

    `lawyer` and `firm` are the public profile ids the client already holds from
    search; taxonomy comes in as slugs, like everywhere else in the API.
    """

    lawyer = serializers.PrimaryKeyRelatedField(
        queryset=LawyerProfile.objects.all(), required=False, allow_null=True,
    )
    firm = serializers.PrimaryKeyRelatedField(
        queryset=FirmProfile.objects.all(), required=False, allow_null=True,
    )
    practice_area = serializers.SlugRelatedField(
        slug_field='slug', queryset=PracticeArea.objects.filter(is_active=True),
    )
    specialization = serializers.SlugRelatedField(
        slug_field='slug', required=False, allow_null=True,
        queryset=Specialization.objects.filter(is_active=True),
    )
    county = serializers.SlugRelatedField(
        slug_field='slug', required=False, allow_null=True,
        queryset=County.objects.filter(is_active=True),
    )

    class Meta:
        model = LegalRequest
        fields = [
            'lawyer', 'firm',
            'practice_area', 'specialization',
            'title', 'description',
            'county', 'city', 'remote_requested',
            'contact_name', 'contact_phone',
        ]
        # `status`, `payment_*` and the response fields are absent by design:
        # a client must not be able to post a request that arrives pre-accepted
        # or marked paid.

    def validate_description(self, value):
        # Guards against an empty Contact form reaching a professional's inbox;
        # the threshold is low because a real matter can be stated in a sentence.
        if len(value.strip()) < 20:
            raise serializers.ValidationError(
                "Tell the professional a little more about your legal issue."
            )
        return value

    def validate(self, attrs):
        lawyer = attrs.get('lawyer')
        firm = attrs.get('firm')
        specialization = attrs.get('specialization')
        practice_area = attrs.get('practice_area')

        errors = LegalRequest.target_errors(
            client=self.context['request'].user, lawyer=lawyer, firm=firm,
        )
        if errors:
            raise serializers.ValidationError({'detail': errors[0], 'errors': errors})

        if specialization and practice_area and specialization.practice_area_id != practice_area.id:
            raise serializers.ValidationError({
                'specialization': f"{specialization.name} does not belong to {practice_area.name}.",
            })
        return attrs


class LegalRequestSerializer(serializers.ModelSerializer):
    """The client's view of a request they sent."""

    target = RequestTargetSerializer(source='*', read_only=True)
    practice_area = serializers.CharField(source='practice_area.name', read_only=True)
    practice_area_slug = serializers.CharField(source='practice_area.slug', read_only=True)
    specialization = serializers.CharField(source='specialization.name', read_only=True, default=None)
    county = serializers.CharField(source='county.name', read_only=True, default=None)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    can_cancel = serializers.SerializerMethodField()
    conversation_id = serializers.SerializerMethodField()

    class Meta:
        model = LegalRequest
        fields = [
            'id', 'target',
            'practice_area', 'practice_area_slug', 'specialization',
            'title', 'description',
            'county', 'city', 'remote_requested',
            'contact_name', 'contact_phone',
            'status', 'status_display', 'can_cancel', 'conversation_id',
            'response_note', 'responded_at',
            'payment_required', 'payment_status', 'amount', 'currency',
            'created_at', 'updated_at',
        ]
        # `responded_by` is omitted: the client sees the firm's decision, not
        # which individual administrator made it.

    def get_can_cancel(self, obj):
        return obj.is_pending

    def get_conversation_id(self, obj):
        """
        Where to go once this is accepted.

        Null until then. Saves the UI a second call to work out whether the
        accept it just rendered has a thread behind it.
        """
        conversation = getattr(obj, 'conversation', None)
        return conversation.pk if conversation else None


class InboxRequestSerializer(serializers.ModelSerializer):
    """
    The professional's view of a request addressed to them.

    Identifies the client — a professional cannot judge a matter from an
    anonymous body of text — but withholds the phone number until they accept.
    """

    client_email = serializers.EmailField(source='client.email', read_only=True)
    client_name = serializers.SerializerMethodField()
    contact_phone = serializers.SerializerMethodField()
    practice_area = serializers.CharField(source='practice_area.name', read_only=True)
    practice_area_slug = serializers.CharField(source='practice_area.slug', read_only=True)
    specialization = serializers.CharField(source='specialization.name', read_only=True, default=None)
    county = serializers.CharField(source='county.name', read_only=True, default=None)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    target_type = serializers.CharField(read_only=True)
    can_respond = serializers.SerializerMethodField()
    conversation_id = serializers.SerializerMethodField()

    class Meta:
        model = LegalRequest
        fields = [
            'id', 'target_type',
            'client_email', 'client_name', 'contact_phone',
            'practice_area', 'practice_area_slug', 'specialization',
            'title', 'description',
            'county', 'city', 'remote_requested',
            'status', 'status_display', 'can_respond', 'conversation_id',
            'response_note', 'responded_at',
            'payment_required', 'payment_status', 'amount', 'currency',
            'created_at', 'updated_at',
        ]

    def get_client_name(self, obj):
        return obj.contact_name or obj.client.email

    def get_contact_phone(self, obj):
        user = getattr(self.context.get('request'), 'user', None)
        return obj.contact_phone if obj.contact_visible_to(user) else ''

    def get_can_respond(self, obj):
        return obj.can_be_actioned

    def get_conversation_id(self, obj):
        """The thread this acceptance opened. Null while the request is pending."""
        conversation = getattr(obj, 'conversation', None)
        return conversation.pk if conversation else None


class RequestDecisionSerializer(serializers.Serializer):
    """The optional note a professional attaches when accepting or declining."""

    note = serializers.CharField(required=False, allow_blank=True, max_length=2000)
