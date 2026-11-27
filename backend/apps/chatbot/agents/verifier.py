"""Verification: is the answer complete and grounded?

Per-part review (verify.md) plus the final whole-reply coverage check
(coverage.md). Model calls run on the answer tier with the light tier as
fallback, so a failing checker degrades to trusting the draft instead of
killing the turn.
"""

from .. import prompts
from ..llm.output_parsers import parse_model_json
from ..llm.providers import invoke_with_fallback


def verify_part(
    bot,
    question: str,
    draft: str,
    context: str,
    task_type: str = "legal_research",
    analysis_plan: dict | None = None,
) -> dict:
    """Reviewer pass (verify.md). If the checker itself fails on both
    tiers, the draft passes — never block an answer on the checker."""
    prompt = prompts.verify_prompt(
        question,
        draft,
        context,
        task_type=task_type,
        analysis_plan=analysis_plan,
    )
    for llm in (bot.verify_llm, bot.verify_fallback_llm):
        try:
            v = parse_model_json(llm.invoke(prompt).content)
            return {
                "complete": bool(v.get("complete", True)),
                "grounded": bool(v.get("grounded", True)),
                "notes": v.get("notes") or "",
            }
        except Exception:
            continue
    return {"complete": True, "grounded": True, "notes": ""}


def final_completeness_check(bot, query: str, response: str, contexts: list,
                             history: str, language: str):
    """Verify the COMPOSED reply against the ORIGINAL message.

    Per-part verification can't see a question that triage dropped when
    splitting — the parts all pass while the user's message stays half
    answered. This last check reads the whole reply against the whole
    message; anything missing is drafted (with a fresh retrieval on the
    original message for grounding) and returned for APPENDING — parts
    already streamed cannot be retracted, only added to.

    Returns (addendum_text | None, extra_sources, verdict).
    """
    # Coverage is its own judgment (coverage.md): enumerate the questions,
    # then judge each — reusing verify.md here let "a related fact appears
    # somewhere in the reply" pass as an answer, which is exactly the bug.
    missing: list = []
    prompt = prompts.coverage_prompt(query, response)
    for llm in (bot.verify_llm, bot.verify_fallback_llm):
        try:
            parsed = parse_model_json(llm.invoke(prompt).content)
            missing = [
                q.get("question") for q in parsed.get("questions", [])
                if isinstance(q, dict) and q.get("question")
                and not q.get("answered", True)
            ]
            break
        except Exception:
            continue

    if not missing:
        return None, [], {"complete": True, "grounded": True, "notes": ""}

    notes = "The reply did not answer: " + " | ".join(missing)
    extra_context, extra_sources = bot.retrieve_docs_with_sources(query)
    context = "\n\n".join([*contexts, extra_context or ""])
    text = invoke_with_fallback(
        bot.answer_llm, bot.answer_fallback_llm,
        prompts.answer_prompt(
            query, context, history, language,
            review=prompts.addendum_block(response, notes),
        ),
    )
    verdict = {"complete": False, "grounded": True, "notes": notes}
    return (text or None), extra_sources, verdict