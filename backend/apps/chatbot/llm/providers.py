"""Chat-model client construction and call plumbing.

Every ChatGroq handle in the app is built here, so timeout, retry and
token-cap policy lives in one place.
"""

import logging
import os

from langchain_groq import ChatGroq


logger = logging.getLogger(__name__)


def _model_name(llm) -> str:
    return str(
        getattr(llm, "model_name", None)
        or getattr(llm, "model", None)
        or type(llm).__name__
    )


def build_chat(model: str, api_key: str, *, json_mode: bool = False,
               max_tokens: int | None = None, json_max_tokens: int = 1024):
    """Build a bounded ChatGroq handle for one model tier.

    temperature 0 (faithful, repeatable) + bounded output so a turn
    can't run away on cost/latency.

    The prose cap defaults to SHERIA_MAX_TOKENS (3000 ≈ 2200 words),
    NOT the old 1200. 1200 was described as "ample for a thorough legal
    answer" and is not: a substantive answer to a single part overruns
    it, Groq returns finish_reason="length", and the draft comes back
    cut off mid-sentence. Nothing downstream could tell that apart from
    a finished answer — the string is non-empty, so it passes the
    `if not draft` guard in answerer.py, gets verified, and is emitted
    as a whole reviewed part. That is the "incomplete answers" bug.
    The repair pass could not rescue it either: it redrafts under the
    same cap, so it truncates again. Callers that want a tighter bound
    (the research tool-loop) still pass max_tokens explicitly.

    JSON calls need MORE headroom than the object looks like it needs:
    a reasoning model (gpt-oss-120b, our former triage tier) spends output
    tokens *thinking* before it emits the JSON, and that thinking
    counts against the cap. Groq's JSON mode returns a hard 400 — not
    a truncatable string — the instant the budget runs out mid-
    document, so an undersized cap doesn't shorten the answer, it
    kills the call and silently drops the turn to the fallback tier.
    Measured: a 4-part triage split needs ~1100 tokens on the 120B.
    The old 512 therefore 400'd on EVERY multi-part message, quietly
    handing triage to the 8B fallback — the one model we know can't
    split multi-part questions. Default 1024 covers the non-reasoning
    JSON calls (verify/coverage on the 70B, which emit only the
    object); triage overrides higher for the reasoning model.

    Bound every call in wall-clock time. Without this, a slow or
    rate-limited Groq response has no ceiling: the call hangs, the
    turn balloons past the proxy's read timeout, and the user gets a
    dropped stream instead of an answer. A healthy 120B/70B call
    returns in a few seconds even at 2048 tokens, so a 30s cap only
    ever trips on a genuinely stuck request — where failing fast to
    the fallback tier is exactly what we want. max_retries bounds the
    429-backoff storm (langchain retries silently) so one rate-limited
    tier can't stack minutes of backoff onto a single turn.
    """
    if max_tokens is None:
        max_tokens = int(os.getenv("SHERIA_MAX_TOKENS", "3000"))
    request_timeout = float(os.getenv("SHERIA_GROQ_TIMEOUT", "30"))
    max_retries = int(os.getenv("SHERIA_GROQ_MAX_RETRIES", "2"))
    llm = ChatGroq(model=model, temperature=0,
                   max_tokens=max_tokens, api_key=api_key,
                   timeout=request_timeout, max_retries=max_retries)
    if json_mode:
        llm = llm.bind(response_format={"type": "json_object"},
                       max_tokens=json_max_tokens)
    return llm


def _finish_reason(message) -> str:
    """Why the model stopped. "length" means the output was truncated."""
    meta = getattr(message, "response_metadata", None) or {}
    return meta.get("finish_reason") or ""


def invoke_with_fallback(primary, fallback, prompt) -> str:
    """One answer-tier call, retried once on the other tier. "" = both died.

    Both degraded outcomes are logged rather than swallowed, because both
    reach the user as a reply that stops halfway and neither raises:

    * finish_reason="length" — the answer was cut off at the token cap.
      Returned anyway (a truncated answer beats no answer), but a run of
      these means SHERIA_MAX_TOKENS is too low for the questions being
      asked, and only the log says so.
    * empty content — a reasoning model spent its whole budget thinking.
      Falls through to the next tier, which is the entire point of not
      pointing the prose fallback at gpt-oss-20b.
    """
    for llm in (primary, fallback):
        try:
            message = llm.invoke(prompt)
            text = (message.content or "").strip()
            if text:
                if _finish_reason(message) == "length":
                    logger.warning(
                        "LLM output truncated at the token cap "
                        "model=%s chars=%d — raise SHERIA_MAX_TOKENS",
                        _model_name(llm), len(text),
                    )
                return text
            logger.warning(
                "LLM returned empty content model=%s finish_reason=%s",
                _model_name(llm), _finish_reason(message) or "unknown",
            )
        except Exception as exc:
            # Never log the prompt: it may contain privileged documents or
            # private facts. The model and error class are enough for ops.
            logger.warning(
                "LLM request failed model=%s error=%s detail=%s",
                _model_name(llm), type(exc).__name__, str(exc)[:300],
            )
            continue
    return ""