"""Answering: draft each part, have it verified, compose the reply.

Each part is draft → verify (verify.md) → at most one repair pass → emit.
"token" events carry a whole reviewed part, not word-deltas: an answer
cannot be checked after it has already streamed to the user.
"""

from .. import prompts
from ..llm.providers import invoke_with_fallback
from .context import (
    EMERGENCY_CONTEXT_CHARS,
    EMERGENCY_HISTORY_CHARS,
    MAX_ANSWER_CONTEXT_CHARS,
    MAX_HISTORY_CHARS,
    truncate_context,
)
from .state import dedupe_sources
from .verifier import final_completeness_check, verify_part


def answer_one_part(
    bot,
    part: dict,
    context: str,
    history: str,
    language: str,
    task_type: str = "legal_research",
    audience: str = "unknown",
    jurisdiction: str = "Kenya",
    analysis_plan: dict | None = None,
    documents: list[dict] | None = None,
    preferences: dict | None = None,
) -> tuple[str, dict]:
    """Draft → verify → (one repair) for a single part.

    Returns (text, verdict). Nothing reaches the user unreviewed — which is
    why the caller emits parts whole rather than token-streaming them: you
    cannot retract a streamed sentence.
    """
    context = truncate_context(context, MAX_ANSWER_CONTEXT_CHARS)
    history = truncate_context(history, MAX_HISTORY_CHARS)

    def draft_part(
        review: str = "", *, prompt_context: str | None = None,
        prompt_history: str | None = None,
    ) -> str:
        return invoke_with_fallback(
            bot.answer_llm, bot.answer_fallback_llm,
            prompts.answer_prompt(
                                  part["question"],
                                  context if prompt_context is None else prompt_context,
                                  history if prompt_history is None else prompt_history,
                                  language, review=review,
                                  task_type=task_type,
                                  audience=audience,
                                  jurisdiction=jurisdiction,
                                  analysis_plan=analysis_plan,
                                  documents=documents,
                                  preferences=preferences),
        )

    draft = draft_part()
    if not draft and len(context) > EMERGENCY_CONTEXT_CHARS:
        # A provider may enforce a smaller context window than its advertised
        # model limit. Retry once with a compact evidence packet before giving
        # the user a transient-failure response.
        draft = draft_part(
            prompt_context=truncate_context(context, EMERGENCY_CONTEXT_CHARS),
            prompt_history=truncate_context(history, EMERGENCY_HISTORY_CHARS),
        )
    if not draft:
        return (
            "I ran into a problem answering this just now — please ask me "
            "again in a moment.",
            {"complete": False, "grounded": True,
             "notes": "model calls failed", "repaired": False},
        )

    verdict = verify_part(
        bot,
        part["question"],
        draft,
        context,
        task_type=task_type,
        analysis_plan=analysis_plan,
    )
    repaired = False
    if verdict["notes"] and not (verdict["complete"] and verdict["grounded"]):
        fixed = draft_part(review=prompts.repair_block(draft, verdict["notes"]))
        if fixed:
            draft, repaired = fixed, True
            verdict = verify_part(
                bot,
                part["question"],
                draft,
                context,
                task_type=task_type,
                analysis_plan=analysis_plan,
            )
    return draft, {**verdict, "repaired": repaired}


def compose_reply(bot, state: dict, writer) -> dict:
    """Answer every part, emit reviewed parts as events, backstop coverage.

    Returns the graph-state update: response, answered, sources,
    verifications.
    """
    writer({"type": "sources", "sources": state["sources"]})

    history = state["history"]
    language = state["triage"].get("language") or "English"
    preferred_language = (state.get("preferences") or {}).get("language")
    if preferred_language == "english":
        language = "English"
    elif preferred_language == "swahili":
        language = "Kiswahili"
    elif preferred_language == "bilingual":
        language = "English and Kiswahili, with each substantive point presented in both languages"
    parts = state["parts"]
    multi = len(parts) > 1
    triage = state["triage"]
    task_type = triage.get("task_type") or "legal_research"
    audience = triage.get("audience") or "unknown"
    jurisdiction = (triage.get("jurisdiction") or {}).get("name") or "Kenya"

    out: list[str] = []
    verifications: list[dict] = []

    def emit(text: str) -> None:
        out.append(text)
        writer({"type": "token", "text": text})

    for i, (part, context) in enumerate(zip(parts, state["contexts"]), 1):
        text, verdict = answer_one_part(
            bot,
            part,
            context,
            history,
            language,
            task_type=task_type,
            audience=audience,
            jurisdiction=jurisdiction,
            analysis_plan=state.get("analysis_plan"),
            documents=state.get("documents") or [],
            preferences=state.get("preferences") or {},
        )
        verifications.append({"part": i, **verdict})

        if multi:
            # Restate each part before its answer — completeness must be
            # visible, not just achieved.
            emit(f"{'' if i == 1 else chr(10) * 2 + '---' + chr(10) * 2}"
                 f"**{i}. {part['question']}**\n\n")
        emit(text)

    # Backstop for under-splitting: only split turns can have dropped a
    # question (an unsplit turn's single part IS the original message,
    # already verified above), so only they pay for the final check.
    sources = state["sources"]
    if multi:
        addendum, extra_sources, verdict = final_completeness_check(
            bot, state["query"], "".join(out), state["contexts"],
            history, language,
        )
        verifications.append({
            "part": "final", **verdict, "appended": bool(addendum),
        })
        if addendum:
            emit(f"\n\n---\n\n{addendum}")
            sources = dedupe_sources([*sources, *extra_sources])

    return {
        "response": "".join(out),
        "answered": True,
        "sources": sources,
        "verifications": verifications,
    }