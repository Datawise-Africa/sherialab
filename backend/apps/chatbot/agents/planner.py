"""Structured legal-task planning for complex chatbot requests.

Simple definitions and procedural questions do not pay for another model call.
Fact application, rival submissions and document analysis do: the planner
extracts the issues and research queries before tools are selected.
"""

from __future__ import annotations

import json

from .. import prompts
from ..llm.output_parsers import parse_model_json
from .state import has_fresh_documents


TASK_TYPES = {
    "legal_information",
    "procedure",
    "case_analysis",
    "fact_application",
    "argument_analysis",
    "document_analysis",
    "drafting",
    "legal_research",
}
AUDIENCES = {"legal_professional", "law_student", "public", "unknown"}
COMPLEX_TASKS = {
    "case_analysis",
    "fact_application",
    "argument_analysis",
    "document_analysis",
}
SOURCE_REQUIRED_TASKS = COMPLEX_TASKS
MAX_ISSUES = 5
MAX_RESEARCH_QUERIES = 5


def normalise_preferences(raw: dict | None) -> dict:
    raw = raw if isinstance(raw, dict) else {}
    allowed = {
        "audience": {"auto", "legal_professional", "law_student", "public"},
        "responseStyle": {"formal", "casual", "academic", "practical"},
        "detailLevel": {"brief", "moderate", "comprehensive"},
        "language": {"english", "swahili", "bilingual"},
        "responseLength": {"short", "medium", "long"},
        "focusArea": {
            "constitutional", "criminal", "civil", "family", "land",
            "employment", "all",
        },
    }
    clean = {}
    for key, values in allowed.items():
        value = raw.get(key)
        if value in values:
            clean[key] = value
    for key in ("includeExamples", "includeCaseLaw", "includeProcedures"):
        if isinstance(raw.get(key), bool):
            clean[key] = raw[key]
    return clean


def normalise_triage(raw: dict, question: str, preferences: dict | None = None) -> dict:
    """Constrain model output to the supervisor contract."""
    result = dict(raw or {})
    task_type = result.get("task_type")
    result["task_type"] = task_type if task_type in TASK_TYPES else "legal_research"

    audience = result.get("audience")
    prefs = normalise_preferences(preferences)
    preferred = prefs.get("audience")
    if preferred and preferred != "auto":
        audience = preferred
    result["audience"] = audience if audience in AUDIENCES else "unknown"

    jurisdiction = result.get("jurisdiction")
    if not isinstance(jurisdiction, dict) or jurisdiction.get("code") != "KE":
        jurisdiction = {"code": "KE", "name": "Kenya", "status": "supported"}
    result["jurisdiction"] = jurisdiction
    result.setdefault("search_query", question)
    result.setdefault("sub_questions", None)
    # High-stakes analytical work and named-case claims must be grounded even
    # if the triage model mistakenly marks retrieval optional. Keep ordinary
    # settled doctrine on the faster no-search answer path.
    if (
        result.get("kind") == "legal"
        and result.get("in_scope", False)
        and not result.get("direct_reply")
        and (result.get("case_name") or result["task_type"] in SOURCE_REQUIRED_TASKS)
    ):
        result["needs_search"] = True
    return result


def _document_prompt_text(documents: list[dict]) -> str:
    if not documents:
        return "(none)"
    return "\n\n".join(
        json.dumps(
            {"document_name": doc["name"], "document_text": doc["text"]},
            ensure_ascii=False,
        )
        for doc in documents
    )


def _fallback_plan(query: str, triage: dict) -> dict:
    sub_questions = triage.get("sub_questions") or []
    issues = []
    for item in sub_questions[:MAX_ISSUES]:
        if not isinstance(item, dict):
            continue
        issue = (item.get("question") or "").strip()
        if issue:
            issues.append({
                "issue": issue,
                "research_query": item.get("search_query") or issue,
            })
    if not issues:
        issues = [{
            "issue": query,
            "research_query": triage.get("search_query") or query,
        }]
    return {
        "objective": query,
        "material_facts": [],
        "issues": issues,
        "party_positions": [],
        "missing_information": [],
        "clarifying_question": None,
        "recommended_structure": "direct_answer",
    }


def _normalise_plan(raw: dict, fallback: dict) -> dict:
    plan = dict(fallback)
    if isinstance(raw.get("objective"), str) and raw["objective"].strip():
        plan["objective"] = raw["objective"].strip()

    for key in ("material_facts", "missing_information"):
        values = raw.get(key)
        if isinstance(values, list):
            plan[key] = [str(v).strip() for v in values if str(v).strip()][:10]

    positions = raw.get("party_positions")
    if isinstance(positions, list):
        plan["party_positions"] = [
            p for p in positions[:6]
            if isinstance(p, dict) and p.get("party") and p.get("position")
        ]

    issues = []
    for item in raw.get("issues") or []:
        if not isinstance(item, dict):
            continue
        issue = str(item.get("issue") or "").strip()
        query = str(item.get("research_query") or issue).strip()
        if issue and query:
            issues.append({"issue": issue, "research_query": query})
    if issues:
        plan["issues"] = issues[:MAX_ISSUES]

    clarification = raw.get("clarifying_question")
    plan["clarifying_question"] = (
        clarification.strip() if isinstance(clarification, str) and clarification.strip() else None
    )
    structure = raw.get("recommended_structure")
    if structure in {
        "direct_answer", "irac", "issue_matrix", "argument_matrix",
        "case_brief", "step_by_step",
    }:
        plan["recommended_structure"] = structure
    return plan


def plan_legal_task(
    bot,
    query: str,
    triage: dict,
    documents: list[dict] | None = None,
    preferences: dict | None = None,
) -> dict:
    """Plan complex work; return a deterministic plan for ordinary questions."""
    documents = documents or []
    fallback = _fallback_plan(query, triage)
    # Carried-over documents alone do not justify a planning call on every
    # turn; a fresh upload or document-focused task (in COMPLEX_TASKS) does.
    if triage.get("task_type") not in COMPLEX_TASKS and not has_fresh_documents(documents):
        return fallback

    prompt = prompts.plan_prompt(
        question=query,
        task_type=triage.get("task_type") or "legal_research",
        audience=triage.get("audience") or "unknown",
        documents=_document_prompt_text(documents),
        preferences=json.dumps(normalise_preferences(preferences), ensure_ascii=False),
    )
    for llm in (bot.planning_llm, bot.planning_fallback_llm):
        try:
            return _normalise_plan(parse_model_json(llm.invoke(prompt).content), fallback)
        except Exception:
            continue
    return fallback