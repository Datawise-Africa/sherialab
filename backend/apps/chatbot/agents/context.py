"""Deterministic context budgets shared by research and answer stages."""

from __future__ import annotations

import re


MAX_RESEARCH_PART_CHARS = 24_000
MAX_ANSWER_CONTEXT_CHARS = 48_000
MAX_HISTORY_CHARS = 12_000
EMERGENCY_CONTEXT_CHARS = 12_000
EMERGENCY_HISTORY_CHARS = 4_000

_ARTICLE_REFERENCE = re.compile(r"\barticle\s+(\d{1,3})\b", re.IGNORECASE)
_TRUNCATION_MARKER = "\n\n[Context shortened to fit the model input budget.]\n\n"


def extract_article_numbers(text: str) -> list[int]:
    """Return unique, valid Constitution article numbers in mention order."""
    seen: set[int] = set()
    out: list[int] = []
    for raw in _ARTICLE_REFERENCE.findall(text or ""):
        number = int(raw)
        if 1 <= number <= 264 and number not in seen:
            seen.add(number)
            out.append(number)
    return out


def truncate_context(text: str, limit: int) -> str:
    """Bound text while preserving both its leading authority and conclusion."""
    text = text or ""
    if len(text) <= limit:
        return text
    usable = max(limit - len(_TRUNCATION_MARKER), 0)
    head = int(usable * 0.75)
    tail = usable - head
    return text[:head] + _TRUNCATION_MARKER + (text[-tail:] if tail else "")


def bound_context_blocks(blocks: list[str], total_limit: int) -> list[str]:
    """Share a total budget fairly so one retrieved issue cannot crowd out others."""
    if not blocks or sum(len(block) for block in blocks) <= total_limit:
        return blocks
    per_block = max(total_limit // len(blocks), 1)
    return [truncate_context(block, per_block) for block in blocks]