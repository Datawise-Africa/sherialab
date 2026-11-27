from rest_framework import serializers

from .models import ChatInteraction, InteractionFeedback


class InteractionFeedbackSerializer(serializers.ModelSerializer):
    class Meta:
        model = InteractionFeedback
        fields = ['id', 'liked', 'created_at']
        read_only_fields = ['id', 'created_at']


class FeedbackSubmissionSerializer(serializers.Serializer):
    """Body for POST /api/admin/interactions/<id>/feedback/"""

    liked = serializers.BooleanField(required=True)


class ChatInteractionListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for chat-log list views."""

    feedback = InteractionFeedbackSerializer(read_only=True)
    query_preview = serializers.SerializerMethodField()
    response_preview = serializers.SerializerMethodField()

    class Meta:
        model = ChatInteraction
        fields = [
            'id',
            'session_id',
            'query_preview',
            'response_preview',
            'feedback',
            'created_at',
        ]
        read_only_fields = fields

    def get_query_preview(self, obj):
        text = obj.query or ''
        return text[:200] + ('...' if len(text) > 200 else '')

    def get_response_preview(self, obj):
        text = obj.response or ''
        return text[:200] + ('...' if len(text) > 200 else '')


class ChatInteractionDetailSerializer(serializers.ModelSerializer):
    """Full serializer for single-interaction detail view."""

    feedback = InteractionFeedbackSerializer(read_only=True)

    class Meta:
        model = ChatInteraction
        fields = [
            'id',
            'session_id',
            'query',
            'response',
            'feedback',
            'created_at',
        ]
        read_only_fields = fields
