"""
Conversation and message serializers (spec §48–§51, Phase 9).

Two viewer-dependent things happen here, both driven by `context['request']`:

* **Who the other party is.** A conversation is asymmetric — each side wants to
  see the *other* one in the list, not itself.
* **Who signed a message.** A client sees "the firm"; a firm administrator sees
  the colleague who wrote it (spec §79).

Neither is decoration. Getting them wrong either tells a client which individual
at a firm is handling them, or shows a professional their own name where the
client's should be.
"""

from rest_framework import serializers

from apps.marketplace.models import Conversation, Message


def viewer_of(serializer):
    """The authenticated user this payload is being built for, if any."""
    return getattr(serializer.context.get('request'), 'user', None)


class ConversationParticipantSerializer(serializers.Serializer):
    """The party on the other end, as the viewer should see them."""

    id = serializers.SerializerMethodField()
    type = serializers.SerializerMethodField()
    name = serializers.SerializerMethodField()
    is_verified = serializers.SerializerMethodField()

    def _viewer_is_client(self, obj):
        return obj.is_client(viewer_of(self))

    def get_id(self, obj):
        if self._viewer_is_client(obj):
            return obj.professional.pk if obj.professional else None
        return obj.client_id

    def get_type(self, obj):
        return obj.professional_type if self._viewer_is_client(obj) else 'client'

    def get_name(self, obj):
        return obj.professional_name if self._viewer_is_client(obj) else obj.client_name

    def get_is_verified(self, obj):
        """Only professionals carry a badge; a client is never 'verified'."""
        if not self._viewer_is_client(obj):
            return False
        return bool(obj.professional and obj.professional.verified_badge_active)


class MessageSerializer(serializers.ModelSerializer):
    """One message, signed as the viewer should see it."""

    sender_name = serializers.SerializerMethodField()
    is_mine = serializers.SerializerMethodField()
    attachment_url = serializers.SerializerMethodField()
    attachment_filename = serializers.CharField(read_only=True)
    attachment_size = serializers.SerializerMethodField()

    class Meta:
        model = Message
        fields = [
            'id', 'sender_name', 'is_mine', 'is_from_client',
            'content', 'attachment_url', 'attachment_filename',
            'attachment_size',
            'is_read', 'read_at', 'created_at',
        ]
        # `sender` is absent deliberately: exposing the raw user id would undo
        # the firm anonymity that `sender_label` exists to provide.

    def get_sender_name(self, obj):
        return obj.sender_label(viewer=viewer_of(self))

    def get_is_mine(self, obj):
        """Which side of the thread to render this on."""
        viewer = viewer_of(self)
        return obj.is_from_client == obj.conversation.is_client(viewer)

    def get_attachment_url(self, obj):
        """
        The authorised download route, not a media path.

        `attachment.url` would raise — private storage has no public URL, which
        is the point. Attachments are fetched through the download view, which
        re-checks participation on every request.
        """
        if not obj.has_attachment:
            return None
        return (
            f"/api/marketplace/conversations/{obj.conversation_id}"
            f"/messages/{obj.pk}/attachment/"
        )


    def get_attachment_size(self, obj):
        """Bytes, so the chip can say how big the file is before it is fetched.

        The storage backend can raise for a file that has gone missing; a chip
        without a size is better than a 500 on the whole thread.
        """
        if not obj.has_attachment:
            return None
        try:
            return obj.attachment.size
        except (OSError, ValueError):
            return None


class MessageCreateSerializer(serializers.ModelSerializer):
    """
    What a participant may send.

    `sender`, `conversation` and every read-state field are set by the view — a
    sender who could choose those could post as the other party, or send a
    message that arrives pre-read.
    """

    class Meta:
        model = Message
        fields = ['content', 'attachment']

    def validate(self, attrs):
        content = (attrs.get('content') or '').strip()
        if not content and not attrs.get('attachment'):
            raise serializers.ValidationError(
                "Write a message or attach a file."
            )
        attrs['content'] = content
        return attrs


class ConversationSerializer(serializers.ModelSerializer):
    """A row in the conversation list (spec §49)."""

    participant = ConversationParticipantSerializer(source='*', read_only=True)
    legal_request_id = serializers.CharField(source='legal_request.pk', read_only=True)
    subject = serializers.CharField(source='legal_request.title', read_only=True)
    practice_area = serializers.CharField(source='legal_request.practice_area.name', read_only=True)
    unread_count = serializers.SerializerMethodField()
    last_message = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = [
            'id', 'participant', 'legal_request_id', 'subject', 'practice_area',
            'status', 'unread_count', 'last_message',
            'last_message_at', 'created_at',
        ]

    def get_unread_count(self, obj):
        """
        Uses the list's annotation when present, and falls back to a count for a
        single object — so the detail view does not need its own queryset shape.
        """
        annotated = getattr(obj, 'unread_count', None)
        if annotated is not None:
            return annotated
        return obj.unread_count_for(viewer_of(self))

    def get_last_message(self, obj):
        """A one-line preview for the list. Attachments show their filename."""
        message = obj.messages.order_by('-created_at').first()
        if message is None:
            return None
        body = message.content or message.attachment_filename or 'Attachment'
        return {
            'preview': body[:140],
            'sender_name': message.sender_label(viewer=viewer_of(self)),
            'is_mine': message.is_from_client == obj.is_client(viewer_of(self)),
            'created_at': message.created_at,
        }


class ConversationDetailSerializer(ConversationSerializer):
    """The conversation header. Messages are paged separately."""

    subject_description = serializers.CharField(
        source='legal_request.description', read_only=True,
    )
    is_client = serializers.SerializerMethodField()

    class Meta(ConversationSerializer.Meta):
        fields = ConversationSerializer.Meta.fields + [
            'subject_description', 'is_client',
        ]

    def get_is_client(self, obj):
        """Which side the caller is on — drives the whole UI's framing."""
        return obj.is_client(viewer_of(self))
