"""Model tiers: which model holds which duty, and the env overrides.

The slide-10 router. A week of live failures settled the role map:
  * TRIAGE runs on the answer tier. The triage eval settled the role
    (the 8B under-splits multi-part questions and mis-routes assessment
    follow-ups — "is this good?" as "thanks" — 44/47 with 1 regression;
    the 70B scored 47/47 with zero regressions), but not the model: Groq
    retired both Llamas on 2026-08-16, so this tier is now gpt-oss-120b
    and that eval has NOT been re-run against it.
  * ANSWER (drafting, verify, repair) is gpt-oss-120b, the only model
    measured clean for user-facing prose after the retirement. The blind
    A/B report that validated llama-3.3-70b for this duty predates the
    swap and no longer describes what is running.
  * RESEARCH drives the tool loop — pick a tool, form a query — which is
    routing, not deliberation, so it defaults to the fast, cheap tier.
    The heavy model stays available for genuinely hard research via
    SHERIA_RESEARCH_MODEL, but is no longer the default: on the free
    tier, a 120B call inside a per-part loop was the main latency and
    rate-limit sink. gpt-oss-20b is fine here — tool-calling is one of the
    two duties it does reliably (the other is JSON); prose is the one it
    cannot do.
  * LIGHT holds no primary drafting duty: it is the FALLBACK for JSON-mode
    calls (triage, planning, verify) when a bigger tier's call fails, keeping
    the turn alive degraded rather than dead. The exact model is registry/env
    driven so retired provider IDs do not remain hard-coded in memory or
    background services.
  * ANSWER_FALLBACK is deliberately NOT the light tier. gpt-oss-20b is a
    reasoning model that can spend its entire output budget thinking and
    return EMPTY content on long prose (measured: cap=1200 ->
    reasoning_tokens=1198, content len=0, finish_reason=length). It is
    load-dependent, so it spot-checks as working and then blanks a part of a
    real answer, which reaches the user as a reply that stops halfway. It is
    fine for JSON mode and tool-calling, which is why it stays the fallback
    there. User-facing prose needs a prose-clean model.
"""

import os

DEFAULT_LIGHT_MODEL = "openai/gpt-oss-20b"
DEFAULT_ANSWER_MODEL = "openai/gpt-oss-120b"
DEFAULT_RESEARCH_MODEL = "openai/gpt-oss-20b"
HEAVY_RESEARCH_MODEL = "openai/gpt-oss-120b"  # opt-in via SHERIA_RESEARCH_MODEL
# Retry tier for user-facing prose. gpt-oss-120b is the only model measured
# clean here: gpt-oss-20b returns empty content on long answers and
# qwen3.6-27b leaks <think> blocks into content on every call. Point
# SHERIA_ANSWER_FALLBACK_MODEL at a second prose-capable model if you have
# one -- on the free tier this defaults to the same model as the answer tier,
# so it buys a genuine retry on transient errors but no extra TPM headroom.
DEFAULT_ANSWER_FALLBACK_MODEL = "openai/gpt-oss-120b"
# Back-compat for evals that pin one model for the whole pipeline.
DEFAULT_MODEL = DEFAULT_LIGHT_MODEL


def models_from_env() -> dict:
    """Resolve the three tiers, honouring the SHERIA_* env overrides."""
    return {
        "light": os.getenv("SHERIA_LIGHT_MODEL") or DEFAULT_LIGHT_MODEL,
        "answer": (
            os.getenv("SHERIA_ANSWER_MODEL")
            or os.getenv("SHERIA_CHAT_MODEL")  # pre-split override, still honoured
            or DEFAULT_ANSWER_MODEL
        ),
        "research": os.getenv("SHERIA_RESEARCH_MODEL") or DEFAULT_RESEARCH_MODEL,
        "answer_fallback": (
            os.getenv("SHERIA_ANSWER_FALLBACK_MODEL")
            or DEFAULT_ANSWER_FALLBACK_MODEL
        ),
    }