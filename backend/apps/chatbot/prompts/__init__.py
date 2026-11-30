"""Prompt loading.

All of Sheria Lab's *judgment* lives in the .md files in this folder, not in
Python. This module only does the plumbing: read the files, compose the shared
system preamble with each task body, and fill placeholders.

Placeholders use ``[[TOKEN]]`` syntax (not ``str.format``) on purpose — the
triage prompt contains a literal JSON object with ``{`` / ``}`` braces, which
``str.format`` would choke on.

The files are read fresh on every call — deliberately NOT cached. A prompt is
read in microseconds, which is nothing next to the two network LLM calls per
turn, and caching means a long-running server (e.g. Django's dev server) keeps
serving stale prompts after you edit a .md file. Reading fresh lets prompt
edits take effect on the next request, no restart.
"""

from pathlib import Path
import json

_PROMPT_DIR = Path(__file__).parent


def _read(name: str) -> str:
    return (_PROMPT_DIR / name).read_text(encoding="utf-8").strip()


def _body(name: str) -> str:
    """Return the shared system preamble joined with a task body."""
    return f"{_read('system.md')}\n\n---\n\n{_read(name)}"


def _fill(template: str, **tokens: str) -> str:
    out = template
    for key, value in tokens.items():
        out = out.replace(f"[[{key.upper()}]]", value or "")
    return out


def triage_prompt(
    question: str, history: str = "", document_names: list[str] | None = None
) -> str:
    # Names only: triage runs on the light tier and routes, it does not read.
    return _fill(
        _body("triage.md"),
        question=question,
        history=history or "(none)",
        documents="\n".join(f"- {name}" for name in document_names or []) or "(none)",
    )


def answer_prompt(
    question: str,
    context: str,
    history: str = "",
    language: str = "English",
    review: str = "",
    task_type: str = "legal_research",
    audience: str = "unknown",
    jurisdiction: str = "Kenya",
    analysis_plan: dict | None = None,
    documents: list[dict] | None = None,
    preferences: dict | None = None,
) -> str:
    """`review` is empty on the first draft; on a repair pass it carries the
    repair block (previous draft + reviewer notes) built by repair_block()."""
    return _fill(
        _body("answer.md"),
        question=question,
        context=context or "(no sources retrieved)",
        history=history or "(none)",
        language=language or "English",
        review=review or "",
        task_type=task_type,
        audience=audience,
        jurisdiction=jurisdiction,
        analysis_plan=json.dumps(analysis_plan or {}, ensure_ascii=False, indent=2),
        documents=_documents_text(documents or []),
        preferences=json.dumps(preferences or {}, ensure_ascii=False),
    )


def _documents_text(documents: list[dict]) -> str:
    if not documents:
        return "(none)"
    return "\n\n".join(
        json.dumps(
            {"document_name": doc["name"], "document_text": doc["text"]},
            ensure_ascii=False,
        )
        for doc in documents
    )


def plan_prompt(
    question: str,
    task_type: str,
    audience: str,
    documents: str,
    preferences: str,
) -> str:
    return _fill(
        _body("plan.md"),
        question=question,
        task_type=task_type,
        audience=audience,
        documents=documents,
        preferences=preferences,
    )


def research_prompt(
    question: str, search_query: str = "", case_name: str = "",
    max_rounds: int = 3, history: str = "",
) -> str:
    return _fill(
        _body("research.md"),
        question=question,
        search_query=search_query or question,
        case_name=case_name or "(none)",
        max_rounds=str(max_rounds),
        history=history or "(none)",
    )


def coverage_prompt(question: str, answer: str) -> str:
    return _fill(_body("coverage.md"), question=question, answer=answer)


def verify_prompt(
    question: str,
    answer: str,
    context: str,
    task_type: str = "legal_research",
    analysis_plan: dict | None = None,
) -> str:
    return _fill(
        _body("verify.md"),
        question=question,
        answer=answer,
        context=context or "(no sources retrieved)",
        task_type=task_type,
        analysis_plan=json.dumps(analysis_plan or {}, ensure_ascii=False, indent=2),
    )


def repair_block(draft: str, notes: str) -> str:
    return _fill(_read("repair.md"), draft=draft, notes=notes)


def addendum_block(draft: str, notes: str) -> str:
    """Like repair_block, but for content APPENDED after an already-sent
    reply (streamed parts cannot be retracted, only added to)."""
    return _fill(_read("addendum.md"), draft=draft, notes=notes)