"""
Conversation and messaging endpoints (spec §48–§51, Phase 9).

Spec §51 states the security requirement plainly: a user must never reach another
user's conversation by changing an id. Every view here resolves through
`get_participant_conversation`, which starts from `Conversation.objects
.visible_to(request.user)` — the id is matched *inside* an already-scoped
queryset, never looked up first and authorised afterwards. Messages and
attachments inherit that scoping rather than re-deriving it.

Delivery is polling, not push. The repository has no broker and no WebSocket
layer, so `GET messages/?since=<iso timestamp>` returns only what is new and the
frontend polls it. The cursor is the part that matters: a live transport can be
added later behind the same contract without the client changing how it reads.
"""

from django.http import FileResponse
from django.utils.dateparse import parse_datetime
from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.generics import ListAPIView
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.marketplace.models import Conversation, Message
from apps.marketplace.notifications import notify_message_received
from apps.marketplace.serializers import (
    ConversationDetailSerializer,
    ConversationSerializer,
    MessageCreateSerializer,
    MessageSerializer,
)

from .public import MarketplacePagination

# One string for "no such conversation" and "not yours" alike. A different
# response for the second would confirm that an id names a real conversation,
# which is the enumeration spec §51 forbids.
CONVERSATION_NOT_FOUND = "Conversation not found."


def parse_cursor(value):
    """
    Parse a `?since=` polling cursor into a datetime.

    The repair on the second line is not defensive padding. A cursor handed back
    to the client looks like `2026-08-13T10:00:00+00:00`, and `+` means "space"
    in a query string — so a client that pastes the value straight into the URL,
    as ours is told to, delivers `10:00:00 00:00` and the parse fails. Rather
    than 400 every unencoded poll, put the plus back and try once more.
    """
    parsed = parse_datetime(value)
    if parsed is None and ' ' in value:
        parsed = parse_datetime(value.replace(' ', '+'))
    if parsed is None:
        raise ValidationError({'since': "Use an ISO 8601 timestamp."})
    return parsed


def get_participant_conversation(request, conversation_id):
    """Resolve a conversation the caller takes part in, or 404."""
    conversation = (
        Conversation.objects
        .visible_to(request.user)
        .select_related('client', 'lawyer', 'firm', 'legal_request__practice_area')
        .filter(pk=conversation_id)
        .first()
    )
    if conversation is None:
        raise NotFound(CONVERSATION_NOT_FOUND)
    return conversation


class ConversationListView(ListAPIView):
    """
    GET /api/marketplace/conversations/

    Both sides use this one list: whether a row is "my client" or "my advocate"
    is decided per row from who is asking, so a user who is a client in one
    thread and a professional in another sees both, framed correctly.

    `?status=active|closed` filters; `?unread=true` narrows to threads with
    something waiting.
    """

    permission_classes = [IsAuthenticated]
    pagination_class = MarketplacePagination
    serializer_class = ConversationSerializer

    def get_queryset(self):
        queryset = (
            Conversation.objects
            .visible_to(self.request.user)
            .with_unread_for(self.request.user)
            .select_related('client', 'lawyer', 'firm', 'legal_request__practice_area')
        )
        requested_status = self.request.query_params.get('status')
        if requested_status in ('active', 'closed'):
            queryset = queryset.filter(status=requested_status)
        if self.request.query_params.get('unread') == 'true':
            queryset = queryset.filter(unread_count__gt=0)
        # Ordered explicitly: the unread annotation puts a GROUP BY on the query,
        # which makes Django treat Meta.ordering as absent and paginate an
        # unordered list — rows could then repeat or vanish across pages.
        return queryset.order_by('-last_message_at', '-created_at')

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        # The global badge: everything unread across every thread, so the header
        # does not need to page the whole list to size its dot.
        response.data['total_unread'] = Message.objects.unread_for(request.user).count()
        return response


class ConversationDetailView(APIView):
    """GET /api/marketplace/conversations/<conversation_id>/"""

    permission_classes = [IsAuthenticated]

    def get(self, request, conversation_id):
        conversation = get_participant_conversation(request, conversation_id)
        return Response(
            ConversationDetailSerializer(conversation, context={'request': request}).data
        )


class MessageListCreateView(APIView):
    """
    GET  /api/marketplace/conversations/<conversation_id>/messages/
    POST /api/marketplace/conversations/<conversation_id>/messages/

    GET returns the thread oldest-first, which is how it is read. `?since=` takes
    an ISO timestamp and returns only messages created after it — the polling
    cursor. Pass the newest `created_at` you hold.
    """

    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get(self, request, conversation_id):
        conversation = get_participant_conversation(request, conversation_id)
        messages = conversation.messages.select_related('sender')

        since = request.query_params.get('since')
        parsed_since = parse_cursor(since) if since else None
        if parsed_since is not None:
            messages = messages.filter(created_at__gt=parsed_since)

        serialized = MessageSerializer(
            messages, many=True, context={'request': request}
        ).data

        if serialized:
            cursor = serialized[-1]['created_at']
        else:
            # Echo the *parsed* cursor, not the raw query string: an idle poll
            # must hand back something the next poll can reuse verbatim, and the
            # string that arrived may be the plus-mangled form parse_cursor
            # repaired.
            cursor = parsed_since.isoformat() if parsed_since else None

        return Response({
            'results': serialized,
            # Feed this straight back as `?since=` next poll. Sent explicitly so
            # the client never has to reason about tie-breaking on equal
            # timestamps or about an empty page resetting its cursor.
            'cursor': cursor,
            'unread_count': conversation.unread_count_for(request.user),
        })

    def post(self, request, conversation_id):
        conversation = get_participant_conversation(request, conversation_id)

        if not conversation.is_active:
            return Response(
                {'detail': "This conversation is closed."},
                status=status.HTTP_409_CONFLICT,
            )

        serializer = MessageCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        uploaded = request.data.get('attachment')
        message = serializer.save(
            conversation=conversation,
            sender=request.user,
            attachment_filename=getattr(uploaded, 'name', '')[:255],
        )

        notify_message_received(message)

        return Response(
            MessageSerializer(message, context={'request': request}).data,
            status=status.HTTP_201_CREATED,
        )


class ConversationReadView(APIView):
    """
    POST /api/marketplace/conversations/<conversation_id>/read/

    Marks everything from the other side as read. Idempotent, and safe to fire
    whenever the thread is opened or scrolled to the bottom.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request, conversation_id):
        conversation = get_participant_conversation(request, conversation_id)
        marked = conversation.mark_read_for(request.user)
        return Response({'marked_read': marked, 'unread_count': 0})


class MessageAttachmentDownloadView(APIView):
    """
    GET /api/marketplace/conversations/<conversation_id>/messages/<message_id>/attachment/

    The only route to a conversation attachment. Private storage has no public
    URL, and participation is re-checked here on every single request — a link
    forwarded to an outsider gets a 404, not the file.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request, conversation_id, message_id):
        conversation = get_participant_conversation(request, conversation_id)
        message = conversation.messages.filter(pk=message_id).first()
        if message is None or not message.has_attachment:
            raise NotFound("Attachment not found.")

        try:
            handle = message.attachment.open('rb')
        except (FileNotFoundError, ValueError) as exc:
            raise NotFound("The stored file is no longer available.") from exc

        response = FileResponse(
            handle,
            as_attachment=True,
            filename=message.attachment_filename or message.attachment.name.rsplit('/', 1)[-1],
        )
        # Someone's legal evidence: keep it out of every cache in between.
        response['Cache-Control'] = 'private, no-store'
        return response


__all__ = [
    'ConversationDetailView',
    'ConversationListView',
    'ConversationReadView',
    'MessageAttachmentDownloadView',
    'MessageListCreateView',
]
