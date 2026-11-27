"""
Serializers for a firm's request to add an advocate to its roster.

Two audiences, two shapes. The firm sees what it asked for and where the
request has got to; the administrator sees that plus everything needed to
decide — which firm asked, who asked, and where the practising number already
appears on the platform.
"""

from rest_framework import serializers

from ..models import FirmRosterRequest, PracticeArea


class FirmRosterRequestSerializer(serializers.ModelSerializer):
    """
    The firm's own view, and the shape it creates with.

    Practice areas are slugs, matching every other firm-management endpoint,
    and at least one is required for the same reason it is on an application:
    the firm's own practice areas are the union of its advocates', so an
    advocate with none adds nothing to what the firm is found under.
    """

    practice_areas = serializers.SlugRelatedField(
        slug_field='slug',
        many=True,
        allow_empty=False,
        queryset=PracticeArea.objects.filter(is_active=True),
    )
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    requested_by_email = serializers.EmailField(
        source='requested_by.email', read_only=True, default=None
    )

    class Meta:
        model = FirmRosterRequest
        fields = [
            'id', 'full_name', 'practising_number', 'practice_areas', 'focus',
            'status', 'status_display', 'requested_at', 'requested_by_email',
            'reviewed_at', 'review_notes',
        ]
        read_only_fields = [
            'id', 'status', 'status_display', 'requested_at',
            'requested_by_email', 'reviewed_at', 'review_notes',
        ]

    def validate_full_name(self, value):
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Enter the advocate's full name.")
        return cleaned

    def validate_practising_number(self, value):
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError(
                "Enter the advocate's practising number — it is what we verify."
            )
        return cleaned

    def validate(self, attrs):
        """
        Refuse what the reviewer would only have to refuse later.

        A number already on this firm's roster, or already waiting in the
        queue for this firm, is a duplicate the firm can see for itself. A
        number belonging to another firm or to an individual advocate is *not*
        refused here — that is a judgement call, so it is surfaced to the
        administrator as a conflict instead.
        """
        firm = self.context['firm']
        number = attrs.get('practising_number', '')

        if firm.roster.filter(practising_number__iexact=number).exists():
            raise serializers.ValidationError({
                'practising_number': "That advocate is already on your roster."
            })

        already_waiting = (
            FirmRosterRequest.objects
            .filter(firm=firm, practising_number__iexact=number)
            .filter(status__in=['submitted', 'under_review'])
            .exists()
        )
        if already_waiting:
            raise serializers.ValidationError({
                'practising_number': (
                    "You have already asked us to add that advocate. It is "
                    "waiting for review."
                )
            })
        return attrs

    def create(self, validated_data):
        areas = validated_data.pop('practice_areas', [])
        request = FirmRosterRequest.objects.create(
            firm=self.context['firm'],
            requested_by=self.context['request'].user,
            **validated_data,
        )
        request.practice_areas.set(areas)
        return request


class FirmRosterRequestQueueSerializer(serializers.ModelSerializer):
    """Admin list row — which firm wants whom added, and since when."""

    firm_id = serializers.CharField(source='firm.id', read_only=True)
    firm_name = serializers.CharField(source='firm.public_name', read_only=True)
    practice_areas = serializers.StringRelatedField(many=True)
    requested_by_email = serializers.EmailField(
        source='requested_by.email', read_only=True, default=None
    )
    credential_conflicts = serializers.SerializerMethodField()

    class Meta:
        model = FirmRosterRequest
        fields = [
            'id', 'firm_id', 'firm_name',
            'full_name', 'practising_number', 'practice_areas', 'focus',
            'status', 'requested_at', 'requested_by_email',
            'credential_conflicts',
            'reviewed_at', 'review_notes',
        ]
        read_only_fields = fields

    def get_credential_conflicts(self, obj):
        return obj.credential_conflicts()
