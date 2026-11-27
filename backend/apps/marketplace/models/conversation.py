"""
Private conversations between a client and a professional (spec §48–§51, Phase 9).

**On reusing existing messaging (spec §50).** The repository does contain a
`Conversation`/`Message` pair, in `apps.chatbot.models`, and it cannot carry
this. That one models a single user talking to the AI: one nullable `user` FK, a
`role` of user/assistant, no second participant, no read state and no
authorisation concept beyond "whoever owns the row". Making it serve two humans
with a firm on one side would mean adding participants, permissions and read
tracking to the chatbot's hot path. These are separate models on purpose.

Security is the whole point of this module. Spec §51 is blunt: a user must never
reach another user's conversation by changing an id. Every queryset here starts
from `visible_to()`, and the participant test is a method on the model rather
than a rule re-implemented per view, so there is exactly one definition of who
may read a thread.
"""

from django.conf import settings
from django.db import models, transaction
from django.utils import timezone
from shortuuid.django_fields import ShortUUIDField

from ..storage import get_private_storage
from ..validators import MESSAGE_ATTACHMENT_VALIDATORS
from .enums import ConversationStatus, FirmMemberRole
from .firm import FirmMember, FirmProfile
from .lawyer import LawyerProfile
from .request import LegalRequest, administered_firm_ids


class ConversationQuerySet(models.QuerySet):
    def visible_to(self, user):
        """
        Conversations this user takes part in.

        The single gate for every read path. A view that filtered by id first and
        checked permission afterwards would be one forgotten line away from
        serving somebody else's legal correspondence.
        """
        if not (user and user.is_authenticated):
            return self.none()
        return self.filter(
            models.Q(client=user)
            | models.Q(lawyer__user=user)
            | models.Q(firm_id__in=administered_firm_ids(user))
        ).distinct()

    def with_unread_for(self, user):
        """
        Annotate each row with the viewer's unread count.

        Unread is decided by *side*, not by sender identity: a message counts for
        the client when it came from the professional, and vice versa. Two
        administrators of the same firm therefore see the same count, and neither
        sees the other's messages as unread mail.
        """
        from_the_other_side = (
            models.Q(client=user) & models.Q(messages__is_from_client=False)
        ) | (
            ~models.Q(client=user) & models.Q(messages__is_from_client=True)
        )
        return self.annotate(
            unread_count=models.Count(
                'messages',
                filter=models.Q(messages__is_read=False) & from_the_other_side,
                distinct=True,
            )
        )


class Conversation(models.Model):
    """
    The private channel opened when a professional accepts a legal request
    (spec §47, §48).

    Participants are stored here as well as on the request. That is deliberate
    denormalisation: listing "my conversations" is the most frequent query in
    this module and it should not need to reach through the request to know whose
    thread it is. Spec §49 models it the same way.
    """

    id = ShortUUIDField(primary_key=True, length=12, editable=False)

    client = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='marketplace_conversations',
    )

    # --- The professional side: exactly one, mirroring LegalRequest ---
    lawyer = models.ForeignKey(
        LawyerProfile,
        on_delete=models.CASCADE,
        related_name='conversations',
        null=True,
        blank=True,
    )
    firm = models.ForeignKey(
        FirmProfile,
        on_delete=models.CASCADE,
        related_name='conversations',
        null=True,
        blank=True,
    )

    legal_request = models.OneToOneField(
        LegalRequest,
        on_delete=models.CASCADE,
        related_name='conversation',
        help_text="The accepted request this conversation came from. One conversation per request.",
    )

    status = models.CharField(
        max_length=20,
        choices=ConversationStatus.choices,
        default=ConversationStatus.ACTIVE,
        db_index=True,
    )

    # Denormalised so the conversation list can order by recency and show a
    # preview without a per-row subquery into the messages table.
    last_message_at = models.DateTimeField(null=True, blank=True, db_index=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = ConversationQuerySet.as_manager()

    class Meta:
        db_table = 'marketplace_conversations'
        ordering = ['-last_message_at', '-created_at']
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(lawyer__isnull=False, firm__isnull=True)
                    | models.Q(lawyer__isnull=True, firm__isnull=False)
                ),
                name='mp_conversation_has_exactly_one_professional',
            ),
        ]
        indexes = [
            models.Index(fields=['client', '-last_message_at'], name='mp_conv_client_recent_idx'),
            models.Index(fields=['lawyer', '-last_message_at'], name='mp_conv_lawyer_recent_idx'),
            models.Index(fields=['firm', '-last_message_at'], name='mp_conv_firm_recent_idx'),
        ]

    def __str__(self):
        return f"{self.client} ↔ {self.professional_name}"

    # --- Participants -------------------------------------------------------

    @property
    def professional(self):
        return self.lawyer or self.firm

    @property
    def professional_type(self):
        return 'lawyer' if self.lawyer_id else 'firm'

    @property
    def professional_name(self):
        professional = self.professional
        return professional.public_name if professional else 'unknown'

    @property
    def client_name(self):
        """What the professional calls the client — their stated name, else the email."""
        return self.legal_request.contact_name or self.client.email

    @property
    def is_active(self):
        return self.status == ConversationStatus.ACTIVE

    def is_participant(self, user):
        """
        The one definition of who may read this thread (spec §51).

        The client, the individual lawyer, or an **active administrator** of the
        firm. Not other firm members: an associate who was never given the matter
        has no business reading the client's account of it. Not administrators of
        the platform either — see `is_visible_to`.
        """
        if not (user and user.is_authenticated):
            return False
        if self.client_id == user.id:
            return True
        if self.lawyer_id:
            return self.lawyer.user_id == user.id
        if self.firm_id:
            return FirmMember.objects.filter(
                firm_id=self.firm_id,
                user=user,
                is_active=True,
                role__in=FirmMemberRole.admin_values(),
            ).exists()
        return False

    def is_client(self, user):
        return self.client_id == getattr(user, 'id', None)

    # --- Opening ------------------------------------------------------------

    @classmethod
    @transaction.atomic
    def open_for(cls, legal_request):
        """
        Open the conversation for an accepted request (spec §47).

        Seeded with the client's original description as the first message, so
        the thread carries the matter it is about instead of both parties opening
        an empty box. It is attributed to the client because they wrote it.

        Idempotent: returns the existing conversation if one is already open, so
        a retried or double-submitted acceptance cannot produce two threads.
        """
        existing = cls.objects.filter(legal_request=legal_request).first()
        if existing is not None:
            return existing

        conversation = cls.objects.create(
            client_id=legal_request.client_id,
            lawyer_id=legal_request.lawyer_id,
            firm_id=legal_request.firm_id,
            legal_request=legal_request,
        )
        Message.objects.create(
            conversation=conversation,
            sender_id=legal_request.client_id,
            content=legal_request.description,
        )
        return conversation

    # --- Read state ---------------------------------------------------------

    def unread_count_for(self, user):
        """Messages from the other side that this viewer has not read."""
        return self.messages.filter(
            is_read=False,
            is_from_client=not self.is_client(user),
        ).count()

    def mark_read_for(self, user):
        """
        Mark everything from the other side as read.

        Read state is one boolean per message (spec §50), meaning "seen by the
        other party". For a firm that is "seen by any of its administrators" —
        with several administrators sharing one inbox, per-person receipts would
        be a distinction no screen in the MVP draws.
        """
        return self.messages.filter(
            is_read=False,
            is_from_client=not self.is_client(user),
        ).update(is_read=True, read_at=timezone.now())


class MessageQuerySet(models.QuerySet):
    def unread_for(self, user):
        """
        Every message across every thread that is waiting on this user.

        Expressed against the conversation's client rather than the sender, for
        the same reason `is_from_client` exists: "waiting on me" is a question
        about which side of the thread I am on. One query, so the header badge
        does not walk the conversation list to count.
        """
        if not (user and user.is_authenticated):
            return self.none()
        viewer_is_client = models.Q(conversation__client=user)
        return self.filter(
            conversation__in=Conversation.objects.visible_to(user),
            is_read=False,
        ).filter(
            (viewer_is_client & models.Q(is_from_client=False))
            | (~viewer_is_client & models.Q(is_from_client=True))
        )


class Message(models.Model):
    """
    One message in a conversation (spec §50).

    Attachments go to private storage, never MEDIA_ROOT: this project serves
    MEDIA_ROOT unauthenticated, so a photographed charge sheet written there
    would be readable by anyone who guessed the path. They are served only by the
    authorisation-checked download view, exactly like verification documents.
    """

    id = ShortUUIDField(primary_key=True, length=12, editable=False)
    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name='messages',
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='+',
        help_text="Null if the account was later deleted; the message stays in the thread.",
    )

    # Which side wrote it, fixed at creation. Read state and unread counts are a
    # question about sides, not about people — a firm's two administrators must
    # not see each other's messages as unread mail, and comparing sender ids at
    # query time could not express that in a single annotation.
    is_from_client = models.BooleanField(db_index=True)

    content = models.TextField(blank=True)
    attachment = models.FileField(
        upload_to='conversations/%Y/%m/',
        storage=get_private_storage,
        validators=MESSAGE_ATTACHMENT_VALIDATORS,
        blank=True,
        help_text="Stored on private media. Has no public URL by design.",
    )
    attachment_filename = models.CharField(max_length=255, blank=True)

    is_read = models.BooleanField(default=False, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    objects = MessageQuerySet.as_manager()

    class Meta:
        db_table = 'marketplace_messages'
        ordering = ['created_at']
        constraints = [
            models.CheckConstraint(
                condition=~(models.Q(content='') & models.Q(attachment='')),
                name='mp_message_is_not_empty',
            ),
        ]
        indexes = [
            models.Index(fields=['conversation', 'created_at'], name='mp_message_thread_idx'),
            # Backs the unread counts, which always filter on both columns.
            models.Index(fields=['conversation', 'is_read', 'is_from_client'], name='mp_message_unread_idx'),
        ]

    def __str__(self):
        return f"{self.sender_label()}: {(self.content or self.attachment_filename)[:50]}"

    def save(self, *args, **kwargs):
        """
        Derive the side, then stamp the conversation's recency.

        Both happen here rather than in the view so that the admin, a data
        migration or a future ingestion path cannot create a message that breaks
        unread counts or leaves the conversation list sorted wrongly.
        """
        creating = self._state.adding
        if creating:
            self.is_from_client = self.sender_id == self.conversation.client_id

        super().save(*args, **kwargs)

        if creating:
            Conversation.objects.filter(pk=self.conversation_id).update(
                last_message_at=self.created_at,
                updated_at=timezone.now(),
            )

    @property
    def has_attachment(self):
        return bool(self.attachment)

    def sender_label(self, viewer=None):
        """
        How this message is signed, from `viewer`'s point of view.

        A client sees "the firm", never which administrator typed it: spec §79 is
        explicit that a client should not have to understand the firm's internal
        structure. Firm-side viewers see the actual colleague, because internally
        that is exactly what they need to know.
        """
        conversation = self.conversation
        if self.is_from_client:
            return conversation.client_name
        if conversation.lawyer_id:
            return conversation.lawyer.public_name
        if viewer is not None and not conversation.is_client(viewer):
            return self.sender.email if self.sender else conversation.professional_name
        return conversation.professional_name

    def is_accessible_by(self, user):
        """Attachment access is conversation access — nothing narrower, nothing wider."""
        return self.conversation.is_participant(user)
