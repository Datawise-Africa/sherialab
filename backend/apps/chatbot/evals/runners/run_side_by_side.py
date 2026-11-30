"""Blind side-by-side model comparison over the FULL chatbot pipeline.

    ./venv/bin/python -m apps.chatbot.evals.runners.run_side_by_side
    ./venv/bin/python -m apps.chatbot.evals.runners.run_side_by_side --limit 3
    ./venv/bin/python -m apps.chatbot.evals.runners.run_side_by_side \
        --model-a openai/gpt-oss-20b --model-b openai/gpt-oss-120b

Unlike run_triage (judgment layer only), this runs the whole turn — triage,
retrieval against Chroma + Postgres, answer — once per model, per case. It
therefore needs the dev database and chroma_db populated, plus GROQ_API_KEY.

The report is BLIND: each case shows "Answer 1" and "Answer 2" with the
model order randomised per case, so reviewers score against the criteria
without knowing which model wrote what. The mapping is written to a separate
key file — score first, unblind after. That's the whole point: if the team
can't tell them apart, the cheap model wins the argument; if one side keeps
losing, we know exactly what the upgrade buys.
"""

import argparse
import html
import json
import logging
import os
import random
import time
from datetime import datetime
from pathlib import Path

# Full-pipeline eval: retrieval fetches rows from Postgres via the ORM, so
# Django must be configured before the bot is imported.
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")
import django  # noqa: E402

django.setup()

from apps.chatbot.agents.runtime import KenyanLawBot  # noqa: E402
from apps.chatbot.llm.model_registry import (  # noqa: E402
    DEFAULT_MODEL,
    models_from_env,
)
from apps.chatbot.evals.datasets.side_by_side_cases import CASES  # noqa: E402

REPORT_DIR = Path(__file__).parent.parent / "reports"

# Pause between model calls — keeps a full run inside Groq's per-minute
# rate limits instead of dying halfway on a 429.
CALL_GAP_SECONDS = 1.0


def _run_case(bot: KenyanLawBot, query: str) -> dict:
    """One full pipeline turn. Never raises — errors become a result row."""
    start = time.perf_counter()
    try:
        result = bot.query(query)  # no conversation_id → no memory writes
        elapsed = time.perf_counter() - start
        return {
            "response": result["response"],
            "sources": [s.get("case") or "?" for s in (result["sources"] or [])],
            "intent": result["intent"],
            "seconds": round(elapsed, 1),
            "error": None,
        }
    except Exception as exc:
        return {
            "response": "", "sources": [], "intent": "error",
            "seconds": round(time.perf_counter() - start, 1),
            "error": f"{type(exc).__name__}: {exc}",
        }


def _run_model(bot: KenyanLawBot, model: str, cases: list) -> dict:
    """Run every case on one model. Returns {case_id: result}."""
    bot.set_model(model)
    out = {}
    for i, case in enumerate(cases, 1):
        print(f"  [{i:2}/{len(cases)}] {case['id']} … ", end="", flush=True)
        result = _run_case(bot, case["query"])
        status = result["error"] or f"ok {result['seconds']}s"
        print(status)
        out[case["id"]] = result
        time.sleep(CALL_GAP_SECONDS)
    return out


# ---------------------------------------------------------------------------
# Report rendering
# ---------------------------------------------------------------------------

_CSS = """
body { font-family: system-ui, sans-serif; margin: 2rem auto; max-width: 1200px;
       padding: 0 1rem; color: #1a1a1a; }
h1 { font-size: 1.4rem; }
.howto { background: #f5f0e6; border: 1px solid #d9cfb8; border-radius: 8px;
         padding: 1rem 1.25rem; margin-bottom: 2rem; }
.case { border: 1px solid #ddd; border-radius: 8px; margin-bottom: 2rem;
        overflow: hidden; }
.case-head { background: #f7f7f7; padding: .75rem 1.25rem;
             border-bottom: 1px solid #ddd; }
.case-head .cat { display: inline-block; font-size: .72rem; font-weight: 600;
                  text-transform: uppercase; letter-spacing: .05em;
                  background: #2d4a3e; color: #fff; border-radius: 999px;
                  padding: .15rem .6rem; margin-right: .5rem; }
.query { font-size: 1.02rem; margin: .5rem 0 0; }
.criteria { padding: .6rem 1.25rem; border-bottom: 1px solid #eee;
            background: #fcfcfc; font-size: .88rem; }
.criteria li { margin: .15rem 0; }
.answers { display: grid; grid-template-columns: 1fr 1fr; }
.answer { padding: 1rem 1.25rem; }
.answer + .answer { border-left: 1px solid #eee; }
.answer h3 { margin: 0 0 .5rem; font-size: .95rem; }
.answer .meta { font-size: .78rem; color: #666; margin-bottom: .5rem; }
.answer .text { white-space: pre-wrap; font-size: .9rem; line-height: 1.5; }
.answer .err { color: #a33; font-weight: 600; }
.score { padding: .6rem 1.25rem; border-top: 1px solid #eee; background: #fafafa;
         font-size: .85rem; color: #555; }
@media (max-width: 800px) { .answers { grid-template-columns: 1fr; }
  .answer + .answer { border-left: none; border-top: 1px solid #eee; } }
"""


def _render_answer(label: str, r: dict) -> str:
    if r["error"]:
        body = f'<p class="err">FAILED: {html.escape(r["error"])}</p>'
    else:
        body = f'<div class="text">{html.escape(r["response"])}</div>'
    srcs = html.escape(", ".join(r["sources"]) or "none")
    meta = (f'{r["seconds"]}s · intent: {html.escape(str(r["intent"]))} · '
            f'sources: {srcs}')
    return (f'<div class="answer"><h3>{label}</h3>'
            f'<div class="meta">{meta}</div>{body}</div>')


def _render_case(case: dict, first: dict, second: dict) -> str:
    crits = "".join(f"<li>{html.escape(c)}</li>" for c in case["criteria"])
    return f"""
<div class="case" id="{case['id']}">
  <div class="case-head">
    <span class="cat">{html.escape(case['category'])}</span>
    <strong>{case['id']}</strong>
    <p class="query">{html.escape(case['query'])}</p>
  </div>
  <div class="criteria"><strong>A good answer must:</strong><ul>{crits}</ul></div>
  <div class="answers">
    {_render_answer("Answer 1", first)}
    {_render_answer("Answer 2", second)}
  </div>
  <div class="score">Score each criterion per answer (✓ / ✗), then overall:
    1 better / 2 better / tie. Note anything fabricated — that's disqualifying.</div>
</div>"""


def _render_report(cases, results_a, results_b, key, stamp) -> str:
    sections = []
    for case in cases:
        # key[case_id] says which model is shown first; the models' names
        # never appear in this file.
        a_first = key[case["id"]]["answer_1"] == "model_a"
        ra, rb = results_a[case["id"]], results_b[case["id"]]
        first, second = (ra, rb) if a_first else (rb, ra)
        sections.append(_render_case(case, first, second))
    return f"""<!doctype html>
<html><head><meta charset="utf-8">
<title>Sheria Lab — blind model comparison ({stamp})</title>
<style>{_CSS}</style></head><body>
<h1>Sheria Lab — blind side-by-side model comparison</h1>
<div class="howto">
  <strong>How to score:</strong> for each case, read the question and the
  criteria, then judge Answer 1 and Answer 2 against them. You do not know
  which model wrote which — the order is randomised per case. Mark the
  winner (or a tie) and any fabrication. Unblind with the key file only
  after everyone has scored.
  <br><br>Generated {stamp} · {len(cases)} cases · full pipeline
  (triage → retrieval → answer) per model per case.
</div>
{''.join(sections)}
</body></html>"""


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    # Both sides come from the registry, never a literal: a pinned model id
    # here outlives the provider that serves it (the old default,
    # llama-3.3-70b-versatile, was retired on 2026-08-16 and every run of
    # this eval would have 404'd on side B).
    parser.add_argument("--model-a", default=DEFAULT_MODEL)
    parser.add_argument("--model-b", default=models_from_env()["answer"])
    parser.add_argument("--limit", type=int, help="run only the first N cases")
    parser.add_argument("--category", help="run only this category")
    parser.add_argument("--seed", type=int, default=None,
                        help="fix the blinding order (for reproducing a report)")
    args = parser.parse_args()

    # The dev settings log every HTTP request/response at DEBUG — that buries
    # the one-line-per-case scorecard. This is a CLI report, silence them.
    logging.disable(logging.INFO)

    cases = CASES
    if args.category:
        cases = [c for c in cases if c["category"] == args.category]
    if args.limit:
        cases = cases[: args.limit]
    if not cases:
        raise SystemExit("no cases match the filters")

    bot = KenyanLawBot()

    print(f"\nModel A: {args.model_a}")
    results_a = _run_model(bot, args.model_a, cases)
    print(f"\nModel B: {args.model_b}")
    results_b = _run_model(bot, args.model_b, cases)

    rng = random.Random(args.seed)
    key = {
        c["id"]: {"answer_1": rng.choice(["model_a", "model_b"])}
        for c in cases
    }
    for v in key.values():
        v["answer_2"] = "model_b" if v["answer_1"] == "model_a" else "model_a"

    stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    REPORT_DIR.mkdir(exist_ok=True)
    report_path = REPORT_DIR / f"side_by_side_{stamp}.html"
    key_path = REPORT_DIR / f"side_by_side_{stamp}.key.json"

    report_path.write_text(
        _render_report(cases, results_a, results_b, key, stamp),
        encoding="utf-8",
    )
    key_path.write_text(json.dumps({
        "model_a": args.model_a,
        "model_b": args.model_b,
        "blinding": key,
    }, indent=2), encoding="utf-8")

    errors = sum(1 for r in (*results_a.values(), *results_b.values())
                 if r["error"])
    print(f"\nReport:  {report_path}")
    print(f"Key:     {key_path}   (open AFTER scoring)")
    if errors:
        print(f"WARNING: {errors} calls failed — see the report for details")


if __name__ == "__main__":
    main()
