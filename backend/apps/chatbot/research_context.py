"""Resolve trusted database source identifiers for research and AI analysis."""

from __future__ import annotations

from .legal_search import source_detail

MAX_SELECTED_SOURCES = 12
MAX_SOURCE_CONTEXT_CHARS = 8_000
MAX_SELECTED_CONTEXT_CHARS = 36_000


def resolve_source_reference(source_type: str, source_id: str) -> dict | None:
    detail = source_detail(source_type, source_id)
    if not detail:
        return None
    content = (detail.pop("content", "") or "")[:MAX_SOURCE_CONTEXT_CHARS]
    return {
        "source_type": detail["source_type"],
        "source_id": detail["id"],
        "title": detail["title"],
        "citation": detail["citation"],
        "locator": detail["locator"],
        "source_url": detail["source_url"],
        "metadata": detail["metadata"],
        "content": content,
    }


def resolve_source_references(refs: list[dict]) -> list[dict]:
    """Resolve, deduplicate and hard-bound public source references."""
    resolved: list[dict] = []
    seen: set[tuple[str, str]] = set()
    remaining = MAX_SELECTED_CONTEXT_CHARS
    for ref in (refs or [])[:MAX_SELECTED_SOURCES]:
        if not isinstance(ref, dict):
            continue
        source_type = str(ref.get("source_type") or "")
        source_id = str(ref.get("source_id") or ref.get("id") or "")
        key = (source_type, source_id)
        if not source_id or key in seen:
            continue
        item = resolve_source_reference(source_type, source_id)
        if not item:
            continue
        item["content"] = item["content"][:remaining]
        if not item["content"]:
            break
        resolved.append(item)
        seen.add(key)
        remaining -= len(item["content"])
        if remaining <= 0:
            break
    return resolved


def context_blocks(items: list[dict]) -> tuple[list[str], list[dict]]:
    """Return answer context blocks and chatbot-compatible source cards."""
    blocks, sources = [], []
    for item in items:
        blocks.append(
            "SELECTED BY THE RESEARCHER — treat as the active evidence set:\n"
            f"Type: {item['source_type']}\n"
            f"Title: {item['title']}\n"
            f"Citation: {item['citation']}\n"
            f"Locator: {item['locator']}\n"
            f"Official source: {item['source_url']}\n"
            f"Text:\n{item['content']}"
        )
        if item["source_type"] == "case":
            sources.append({
                "source_type": "case",
                "case": item["title"],
                "citation": item["citation"],
                "url": item["source_url"],
                "source": "Research workspace selection",
            })
        else:
            sources.append({
                "source_type": item["source_type"],
                "case": item["title"],
                "citation": item["citation"],
                "url": item["source_url"],
                "source": "Research workspace selection",
            })
    return blocks, sources