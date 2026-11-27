"""Graph state and the shared shapes the agents produce."""

from typing import TypedDict


class TurnState(TypedDict, total=False):
    query: str
    history: str
    triage: dict
    preferences: dict
    documents: list       # [{name, text, characters, attached_this_turn}], whole conversation
    research_context: list  # verified public source records selected by researcher
    research_scope_only: bool  # do not retrieve beyond explicitly selected records
    analysis_plan: dict   # objective, facts, issues, positions, gaps, structure
    parts: list          # [{question, search_query, case_name}]
    contexts: list       # retrieved context string per part, aligned
    sources: list        # merged, deduped source dicts (the UI's case cards)
    response: str
    answered: bool
    verifications: list  # per part: {part, complete, grounded, notes, repaired}


def has_fresh_documents(documents: list) -> bool:
    """True when the user attached a document with this very message.

    Documents without the flag count as fresh: callers that pass only the
    current upload predate conversation-long document memory.
    """
    return any(doc.get("attached_this_turn", True) for doc in documents or [])


def dedupe_sources(sources: list) -> list:
    seen, out = set(), []
    for s in sources:
        key = (
            ("legislation", s.get("citation"))
            if s.get("source_type") == "legislation"
            else ("case", s.get("url") or s.get("case") or s.get("citation"))
        )
        if key not in seen:
            seen.add(key)
            out.append(s)
    return out


def route_after_triage(state: TurnState) -> str:
    """Route by answerability/scope, independently of retrieval need."""
    verdict = state["triage"]
    if (
        verdict.get("kind") != "legal"
        or not verdict.get("in_scope", False)
        or verdict.get("direct_reply")
    ):
        return "respond_direct"
    return "plan"


def route_after_plan(state: TurnState) -> str:
    """Choose clarification, grounded research, or a direct legal answer."""
    if state["analysis_plan"].get("clarifying_question"):
        return "respond_direct"
    return "research" if state["triage"].get("needs_search") else "prepare_answer"