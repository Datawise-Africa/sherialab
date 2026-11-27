"""
Verification document serializers.

The one rule that matters here: the file itself is never serialized. Responses
carry metadata plus a link to the authorisation-checked download view, so a
document cannot leak through a profile payload (spec §95, §96).
"""

from rest_framework import serializers
from rest_framework.reverse import reverse

from apps.marketplace.models import VerificationDocument, VerificationDocumentType


class VerificationDocumentTypeSerializer(serializers.ModelSerializer):
    """Tells the frontend what to ask for, and what is mandatory."""

    class Meta:
        model = VerificationDocumentType
        fields = ['id', 'name', 'slug', 'description', 'applies_to', 'is_required']


class VerificationDocumentSerializer(serializers.ModelSerializer):
    document_type = serializers.SlugRelatedField(
        slug_field='slug',
        queryset=VerificationDocumentType.objects.filter(is_active=True),
    )
    document_type_name = serializers.CharField(source='document_type.name', read_only=True)
    download_url = serializers.SerializerMethodField()
    size_bytes = serializers.SerializerMethodField()

    class Meta:
        model = VerificationDocument
        fields = [
            'id',
            'document_type',
            'document_type_name',
            'original_filename',
            'size_bytes',
            'notes',
            'download_url',
            'uploaded_at',
        ]
        read_only_fields = ['id', 'uploaded_at', 'original_filename']
        # `file` is write-only and absent from `fields` on purpose — see module docstring.
        extra_kwargs = {'file': {'write_only': True}}

    def get_download_url(self, obj):
        """A route, not a file path. The view re-checks authorisation on every hit."""
        request = self.context.get('request')
        return reverse(
            'marketplace:document_download',
            kwargs={'document_id': obj.pk},
            request=request,
        )

    def get_size_bytes(self, obj):
        try:
            return obj.file.size
        except (OSError, ValueError):
            # File missing from storage — report it rather than 500 the profile.
            return None


class VerificationDocumentUploadSerializer(serializers.ModelSerializer):
    """
    Write-side counterpart. Separate from the read serializer so `file` can be
    accepted here without ever becoming a readable field elsewhere.
    """

    document_type = serializers.SlugRelatedField(
        slug_field='slug',
        queryset=VerificationDocumentType.objects.filter(is_active=True),
    )

    class Meta:
        model = VerificationDocument
        fields = ['id', 'document_type', 'file', 'notes']

    def validate_document_type(self, value):
        """A firm cannot upload a lawyer-only document, or vice versa."""
        applies = self.context.get('applies_to')
        if applies == 'lawyer' and not value.applies_to_lawyers():
            raise serializers.ValidationError("This document type does not apply to individual lawyers.")
        if applies == 'firm' and not value.applies_to_firms():
            raise serializers.ValidationError("This document type does not apply to law firms.")
        return value
