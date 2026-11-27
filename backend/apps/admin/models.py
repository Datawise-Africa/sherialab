"""
Anonymous chatbot analytics models for the admin dashboard.

Privacy model:
    - No foreign key to the user model.
    - No email, IP, or any other PII is stored on these tables.
    - Queries and responses are grouped only via an optional opaque
      ``session_id`` UUID that is NOT mapped back to a user anywhere.
"""

import uuid

from django.db import models


class ChatInteraction(models.Model):
    """A single anonymous chatbot query/response pair."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session_id = models.UUIDField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Opaque session grouping id. Never mapped to a user.",
    )
    query = models.TextField(help_text="User input (anonymised).")
    response = models.TextField(help_text="Chatbot response.")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Chat Interaction'
        verbose_name_plural = 'Chat Interactions'
        indexes = [
            models.Index(fields=['-created_at']),
            models.Index(fields=['session_id', '-created_at']),
        ]

    def __str__(self):
        preview = (self.query or '')[:60]
        return f"{preview}{'...' if len(self.query or '') > 60 else ''}"


class InteractionFeedback(models.Model):
    """Optional feedback on a single interaction. One per interaction."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    interaction = models.OneToOneField(
        ChatInteraction,
        on_delete=models.CASCADE,
        related_name='feedback',
    )
    liked = models.BooleanField(help_text="True = liked, False = not liked.")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Interaction Feedback'
        verbose_name_plural = 'Interaction Feedback'
        indexes = [
            models.Index(fields=['liked', '-created_at']),
        ]

    def __str__(self):
        return f"{'Liked' if self.liked else 'Disliked'} @ {self.created_at:%Y-%m-%d %H:%M}"
