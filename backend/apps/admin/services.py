"""
Helpers for recording anonymous chatbot analytics.

The chatbot views call ``record_anonymous_interaction`` after producing a
response. The returned ``ChatInteraction.id`` is forwarded to the client so
users can later submit feedback without revealing their identity.
"""

import logging
import uuid

from .models import ChatInteraction

logger = logging.getLogger(__name__)


def coerce_session_id(value):
    """Return a valid UUID or ``None``. Never raises."""
    if not value:
        return None
    if isinstance(value, uuid.UUID):
        return value
    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        return None


def record_anonymous_interaction(query, response, session_id=None):
    """
    Create an anonymous ``ChatInteraction`` row.

    Never raises — on failure, logs and returns ``None`` so that the
    primary chatbot flow is never broken by analytics failures.
    """
    try:
        return ChatInteraction.objects.create(
            query=query or '',
            response=response or '',
            session_id=coerce_session_id(session_id),
        )
    except Exception:  # pragma: no cover - defensive
        logger.exception("Failed to record anonymous chat interaction")
        return None
