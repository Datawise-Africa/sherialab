"""Run the triage eval set against the live model and print a scorecard.

    ./venv/bin/python -m apps.chatbot.evals.runners.run_triage

Needs GROQ_API_KEY in the environment (loaded from .env). Does NOT touch the
vector DB or Postgres — it only exercises the *judgment* layer (triage), which
is where the production failures lived (routing + reply language).
"""

import os
import sys

from dotenv import load_dotenv
from langchain_groq import ChatGroq

from apps.chatbot import prompts
from apps.chatbot.llm.model_registry import models_from_env
from apps.chatbot.llm.output_parsers import parse_model_json
from apps.chatbot.evals.datasets.triage_cases import (
    CASES, FOLLOWUP_CASES, LANGUAGE_CASES, REFERENCE_CASES, SPLIT_CASES,
)

load_dotenv()


def _kind_ok(expected, got: str) -> bool:
    if isinstance(expected, set):
        return got in expected
    return got == expected


def _triage(triage_llm, message: str, history: str) -> dict:
    try:
        raw = triage_llm.invoke(prompts.triage_prompt(message, history)).content
        return parse_model_json(raw)
    except Exception as exc:  # eval should report, not crash
        return {"_error": str(exc)}


def _run_routing(triage_llm) -> tuple[int, int]:
    """Routing cases (kind + needs_search). Returns (passed, regressions_failed)."""
    passed = regressions_failed = 0
    print(f"\nRouting evals — {len(CASES)} cases\n" + "=" * 78)
    for message, exp_kind, exp_search, note in CASES:
        r = _triage(triage_llm, message, "")
        got_kind, got_search = r.get("kind"), r.get("needs_search")
        # exp_search None means either routing is acceptable (soft case).
        ok = _kind_ok(exp_kind, got_kind) and (
            exp_search is None or got_search == exp_search
        )
        passed += ok
        is_regression = note.startswith("regression")
        regressions_failed += (not ok) and is_regression

        exp_kind_str = "/".join(exp_kind) if isinstance(exp_kind, set) else exp_kind
        tag = " [REGRESSION]" if is_regression else ""
        print(f"[{'PASS' if ok else 'FAIL'}]{tag} {message!r}")
        if not ok:
            print(
                f"        expected kind={exp_kind_str} search={exp_search} | "
                f"got kind={got_kind} search={got_search}"
            )
    return passed, regressions_failed


def _run_language(triage_llm) -> tuple[int, int]:
    """Language cases (reply language follows the current message, not history)."""
    passed = regressions_failed = 0
    print(f"\nLanguage evals — {len(LANGUAGE_CASES)} cases\n" + "=" * 78)
    for message, history, exp_lang, note in LANGUAGE_CASES:
        r = _triage(triage_llm, message, history)
        got_lang = r.get("language")
        ok = got_lang == exp_lang
        passed += ok
        is_regression = note.startswith("regression")
        regressions_failed += (not ok) and is_regression

        tag = " [REGRESSION]" if is_regression else ""
        print(f"[{'PASS' if ok else 'FAIL'}]{tag} {message!r}")
        if not ok:
            print(f"        expected language={exp_lang} | got language={got_lang}")
    return passed, regressions_failed


def _run_followups(triage_llm) -> tuple[int, int]:
    """Follow-up-vs-thanks routing with history. Returns (passed, reg_failed)."""
    passed = regressions_failed = 0
    print(f"\nFollow-up evals — {len(FOLLOWUP_CASES)} cases\n" + "=" * 78)
    for message, history, exp_kinds, note in FOLLOWUP_CASES:
        r = _triage(triage_llm, message, history)
        got = r.get("kind")
        ok = got in exp_kinds
        passed += ok
        is_regression = note.startswith("regression")
        regressions_failed += (not ok) and is_regression
        tag = " [REGRESSION]" if is_regression else ""
        print(f"[{'PASS' if ok else 'FAIL'}]{tag} {message!r}")
        if not ok:
            print(f"        expected kind in {exp_kinds} | got {got!r} ({note})")
    return passed, regressions_failed


def _run_split(triage_llm) -> tuple[int, int]:
    """Batching cases (sub_questions). Returns (passed, regressions_failed)."""
    passed = 0
    print(f"\nSplit evals — {len(SPLIT_CASES)} cases\n" + "=" * 78)
    for message, min_parts, note in SPLIT_CASES:
        r = _triage(triage_llm, message, "")
        subs = r.get("sub_questions") or []
        n = len(subs) if len(subs) >= 2 else 1  # 0/1 entries == no split
        ok = n >= min_parts if min_parts >= 2 else n == 1
        passed += ok
        print(f"[{'PASS' if ok else 'FAIL'}] {message[:70]!r}")
        if not ok:
            print(f"        expected {'>=' if min_parts >= 2 else '=='}{min_parts} "
                  f"parts | got {n} ({note})")
    # No historical regressions here yet — batching is new behaviour.
    return passed, 0


def _run_references(triage_llm) -> tuple[int, int]:
    """Cited-case reference resolution. Returns (passed, regressions_failed)."""
    import json as _json

    passed = regressions_failed = 0
    print(f"\nReference evals — {len(REFERENCE_CASES)} cases\n" + "=" * 78)
    for message, history, tokens, note in REFERENCE_CASES:
        r = _triage(triage_llm, message, history)
        blob = _json.dumps(r).lower()
        ok = r.get("kind") == "legal" and any(t in blob for t in tokens)
        passed += ok
        is_regression = note.startswith("regression")
        regressions_failed += (not ok) and is_regression
        tag = " [REGRESSION]" if is_regression else ""
        print(f"[{'PASS' if ok else 'FAIL'}]{tag} {message!r}")
        if not ok:
            print(f"        expected one of {tokens} in triage output | "
                  f"got kind={r.get('kind')!r} case_name={r.get('case_name')!r} "
                  f"sub_questions={r.get('sub_questions')!r}")
    return passed, regressions_failed


def main() -> int:
    if not os.getenv("GROQ_API_KEY"):
        print("GROQ_API_KEY not set — cannot run triage evals.")
        return 2

    # Evaluate the model triage ACTUALLY runs on. runtime.py builds
    # triage_llm from the ANSWER tier (70B), with the light 8B only as the
    # fallback — so grade the answer tier, not the research tier.
    triage_model = models_from_env()["answer"]
    print(f"Triage model under test: {triage_model}")
    triage_llm = ChatGroq(
        model=triage_model, temperature=0,
        api_key=os.getenv("GROQ_API_KEY"),
    ).bind(response_format={"type": "json_object"})

    r_pass, r_reg = _run_routing(triage_llm)
    l_pass, l_reg = _run_language(triage_llm)
    s_pass, s_reg = _run_split(triage_llm)
    f_pass, f_reg = _run_followups(triage_llm)
    ref_pass, ref_reg = _run_references(triage_llm)

    total = (len(CASES) + len(LANGUAGE_CASES) + len(SPLIT_CASES)
             + len(FOLLOWUP_CASES) + len(REFERENCE_CASES))
    passed = r_pass + l_pass + s_pass + f_pass + ref_pass
    regressions_failed = r_reg + l_reg + s_reg + f_reg + ref_reg
    print("=" * 78)
    print(f"{passed}/{total} passed.  Regression failures: {regressions_failed}")
    # Fail the run if any motivating regression still breaks.
    return 1 if regressions_failed else 0


if __name__ == "__main__":
    sys.exit(main())
