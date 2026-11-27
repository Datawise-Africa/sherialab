"""Triage: classify the message, decide routing, split multi-part turns.

Greetings, thanks, off-topic and multi-part splitting are all decided
by the model against triage.md — judgment lives in the prompt, not in
Python.
"""

from .. import prompts
from ..jurisdictions import jurisdiction_guard, kenya_jurisdiction
from ..llm.output_parsers import parse_model_json
from .planner import normalise_triage

# Hard ceiling on how many parts one message may fan out into — bounds cost
# and latency even if triage over-splits.
MAX_PARTS = 5


def run_triage(
    bot,
    user_query: str,
    history: str,
    preferences: dict | None = None,
    document_names: list[str] | None = None,
) -> dict:
    """Classify the message and decide routing. Returns the parsed JSON.

    Tries the triage tier, then its fallback (each tier backs the other
    up), and only then the deterministic fallback: treat the turn as a
    normal legal query that needs retrieval — the safe default, since
    fabricating from memory is worse than over-retrieving.
    """
    jurisdiction = jurisdiction_guard(user_query)
    if jurisdiction:
        return {
            "in_scope": False,
            "kind": "legal",
            "language": "English",
            "needs_search": False,
            "search_query": None,
            "case_name": None,
            "sub_questions": None,
            "direct_reply": jurisdiction["direct_reply"],
            "task_type": "legal_research",
            "audience": "unknown",
            "jurisdiction": {k: jurisdiction[k] for k in ("code", "name", "status")},
        }

    prompt = prompts.triage_prompt(user_query, history, document_names)
    for llm in (bot.triage_llm, bot.triage_fallback_llm):
        try:
            return normalise_triage(
                parse_model_json(llm.invoke(prompt).content),
                user_query,
                preferences,
            )
        except Exception:
            continue
    return fallback_triage(user_query, preferences)


def fallback_triage(user_query: str, preferences: dict | None = None) -> dict:
    # Only reached when the triage model itself failed (API error / bad
    # JSON) on real content — smalltalk is the model's job, not a word-list
    # here. Fail *open* to retrieval: for a genuine question, over-
    # retrieving beats fabricating from memory.
    return normalise_triage({
        "in_scope": True,
        "kind": "legal",
        "language": "English",
        "needs_search": True,
        "search_query": user_query,
        "direct_reply": None,
        "task_type": "legal_research",
        "audience": "unknown",
        "jurisdiction": kenya_jurisdiction(),
    }, user_query, preferences)


def parts_from_triage(triage: dict, user_query: str) -> list:
    """Normalise triage's sub_questions into parts; fall back to one part.

    Defensive about shape: the small model sometimes emits a list of strings
    instead of objects. Anything unusable collapses to the single-part case,
    which is exactly the old behaviour.
    """
    parts = []
    for sub in triage.get("sub_questions") or []:
        if isinstance(sub, str) and sub.strip():
            parts.append({"question": sub, "search_query": sub, "case_name": None})
        elif isinstance(sub, dict) and (sub.get("question") or "").strip():
            parts.append({
                "question": sub["question"],
                "search_query": sub.get("search_query") or sub["question"],
                # A part may target a specific named case (e.g. a follow-up
                # about "the cases you cited") — exact lookup beats semantic
                # search for those, so carry the name through.
                "case_name": sub.get("case_name") or None,
            })
    if len(parts) >= 2:
        return parts[:MAX_PARTS]
    return [{
        "question": user_query,
        "search_query": triage.get("search_query") or user_query,
        "case_name": triage.get("case_name"),
    }]