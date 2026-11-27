"""
Document memory for a conversation.

A document attached to any message stays in context for the rest of that
conversation; a new conversation starts with none. On each turn the chatbot is
given every document in the conversation, newest first, up to
CHAT_DOCUMENT_CONTEXT_CHARS — so the prompt cannot grow without bound as users
keep attaching files.
"""

import logging

from django.conf import settings

from ..models import ConversationDocument


logger = logging.getLogger(__name__)


def save_uploaded_documents(conversation, message, uploads, documents) -> None:
    """Persist the extracted text and store the original files.

    `documents` is the output of extract_uploaded_documents(uploads): same
    order, possibly shorter when the character budget ran out, which zip
    handles.
    """
    for upload, document in zip(uploads, documents):
        record = ConversationDocument.objects.create(
            conversation=conversation,
            message=message,
            name=document["name"],
            size=getattr(upload, "size", 0) or 0,
            extracted_text=document["text"],
        )
        try:
            # Extraction already read the upload to the end.
            upload.seek(0)
            record.file.save(document["name"], upload, save=True)
        except Exception:
            # The text is saved, so the chatbot still has the document. Losing
            # the original is logged loudly rather than failing the user's turn.
            logger.exception(
                "Could not store original of chat document %s for conversation %s",
                record.id, conversation.id,
            )


def documents_for_turn(conversation, current_message=None) -> list[dict]:
    """Every document in the conversation, trimmed to the context budget.

    Returns the shape the agents expect ({name, text, characters}) plus
    `attached_this_turn`, which lets the pipeline tell a fresh upload (always
    document work) from one carried over (the user may have moved on).
    """
    budget = settings.CHAT_DOCUMENT_CONTEXT_CHARS
    selected = []
    # Newest first, so the budget favours what the user attached most recently.
    for record in ConversationDocument.objects.filter(
        conversation=conversation
    ).order_by("-created_at"):
        if budget <= 0:
            break
        text = record.extracted_text[:budget]
        budget -= len(text)
        selected.append({
            "name": record.name,
            "text": text,
            "characters": len(text),
            "attached_this_turn": (
                current_message is not None
                and record.message_id == current_message.id
            ),
        })
    # Back to upload order, so the prompt reads in the order the user shared.
    selected.reverse()
    return selected
