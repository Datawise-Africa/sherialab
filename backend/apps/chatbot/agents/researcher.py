"""Research: gather grounding context for each part of the turn.

Agentic — the research-tier model plans its own lookups against the
toolbelt (see research.md), reads what comes back, and refines or stops,
within a hard round budget. Named-case parts and SHERIA_AGENTIC=0 use the
deterministic single-pass retrieval, which is also the floor whenever the
loop comes back empty — the turn never retrieves less than the pre-agentic
pipeline did. Each executed tool call is streamed as a {"type": "tool", ...}
event so the UI can show research activity.
"""

import os

from langchain_core.messages import HumanMessage

from .. import prompts
from .context import (
    MAX_ANSWER_CONTEXT_CHARS,
    MAX_RESEARCH_PART_CHARS,
    bound_context_blocks,
    extract_article_numbers,
    truncate_context,
)
from .state import dedupe_sources
from .tools import build_toolbelt, run_tool_calls

# Budget for the research tool loop: rounds of model↔tools exchange per part,
# and tool calls per round.
# Ordinary requests use one round. Complex analysis gets one additional round
# so it can inspect the best result or correct an off-target search without
# restoring the former unbounded, high-latency loop.
MAX_TOOL_ROUNDS = 1
MAX_COMPLEX_TOOL_ROUNDS = 2
MAX_CALLS_PER_ROUND = 2
MAX_COMPLEX_RESEARCH_ISSUES = 3


def research_part(
    bot,
    part: dict,
    writer,
    history: str = "",
    task_type: str = "legal_research",
) -> tuple[str, list]:
    """Gather context for one part via the agent tool loop.

    The model plans its own lookups against the toolbelt, up to
    MAX_TOOL_ROUNDS. Named-case parts and the kill switch (SHERIA_AGENTIC=0)
    use the deterministic single-pass retrieval instead — for named cases the
    exact-match path is already the stronger strategy, and the kill switch is
    the ops lever if the loop misbehaves in production. The deterministic
    path is also the floor whenever the loop comes back empty or dies: the
    turn never retrieves *less* than the pre-agentic pipeline did.
    """
    if os.getenv("SHERIA_AGENTIC", "1") == "0" or part.get("case_name"):
        context, sources = bot.retrieve_docs_with_sources(
            part["search_query"], case_name=part.get("case_name")
        )
        return truncate_context(context, MAX_RESEARCH_PART_CHARS), sources

    collected_sources: list = []
    tools = build_toolbelt(bot, collected_sources)
    by_name = {t.name: t for t in tools}
    llm = bot.research_llm.bind_tools(tools)

    max_rounds = (
        MAX_COMPLEX_TOOL_ROUNDS
        if task_type in {"case_analysis", "fact_application", "argument_analysis", "document_analysis"}
        else MAX_TOOL_ROUNDS
    )
    messages: list = [HumanMessage(prompts.research_prompt(
        part["question"], part.get("search_query") or "",
        part.get("case_name") or "", max_rounds=max_rounds,
        history=history,
    ))]
    blocks: list[str] = []
    seen_calls: set = set()

    for _ in range(max_rounds):
        try:
            resp = llm.invoke(messages)
        except Exception:
            break
        calls = (resp.tool_calls or [])[:MAX_CALLS_PER_ROUND]
        if not calls:
            break
        messages.append(resp)
        run_tool_calls(calls, by_name, seen_calls, blocks, messages, writer)

    if not blocks:
        context, sources = bot.retrieve_docs_with_sources(
            part["search_query"], case_name=part.get("case_name")
        )
        return truncate_context(context, MAX_RESEARCH_PART_CHARS), sources
    return (
        truncate_context("\n\n".join(blocks), MAX_RESEARCH_PART_CHARS),
        dedupe_sources(collected_sources),
    )


def research_parts(
    bot,
    parts: list,
    writer,
    history: str = "",
    analysis_plan: dict | None = None,
    task_type: str = "legal_research",
    research_context: list[dict] | None = None,
    research_scope_only: bool = False,
) -> dict:
    """Run research for every part; returns the graph-state update."""
    contexts, sources = [], []
    selected_blocks: list[str] = []
    if research_context:
        from ..research_context import context_blocks

        selected_blocks, selected_sources = context_blocks(research_context)
        sources.extend(selected_sources)
    if research_scope_only and selected_blocks:
        # The research workspace promises a closed evidence set: analysing
        # selected authorities must never silently introduce unrelated search
        # results. Repeat the bounded packet for each split sub-question so the
        # answerer's one-context-per-part contract remains intact.
        packet = "SELECTED AUTHORITIES — CLOSED RESEARCH SCOPE:\n" + "\n\n".join(
            bound_context_blocks(selected_blocks, MAX_ANSWER_CONTEXT_CHARS)
        )
        return {
            "contexts": [packet for _ in (parts or [{}])],
            "sources": dedupe_sources(sources),
        }
    plan_issues = (analysis_plan or {}).get("issues") or []
    # User-cited constitutional Articles are identifiers, not semantic search
    # phrases. Resolve them once, directly, before the model-selected tools.
    exact_articles = extract_article_numbers(
        "\n".join(part.get("question", "") for part in parts)
    )
    exact_blocks = []
    exact_sources = []
    for article_number in exact_articles:
        try:
            writer({
                "type": "tool",
                "name": "lookup_constitution_article",
                "args": {"article_number": article_number},
            })
            text = bot.retrieve_constitution_article(article_number)
            if text:
                exact_blocks.append(
                    f"EXACT ARTICLE REQUESTED BY USER:\n{text}"
                )
        except Exception:
            continue
    try:
        legislation_blocks, legislation_sources = bot.retrieve_legislation_references(
            "\n".join(part.get("question", "") for part in parts)
        )
        for block in legislation_blocks:
            exact_blocks.append(f"EXACT LEGISLATION PROVISION REQUESTED BY USER:\n{block}")
        exact_sources.extend(legislation_sources)
    except Exception:
        pass
    if len(parts) == 1 and task_type in {
        "case_analysis", "fact_application", "argument_analysis", "document_analysis"
    } and plan_issues:
        issue_contexts = []
        for issue in plan_issues[:MAX_COMPLEX_RESEARCH_ISSUES]:
            target = {
                "question": issue["issue"],
                "search_query": issue["research_query"],
                "case_name": None,
            }
            context, part_sources = research_part(
                bot, target, writer, history=history, task_type=task_type
            )
            issue_contexts.append(f"LEGAL ISSUE: {issue['issue']}\n{context}")
            sources.extend(part_sources)
        sources.extend(exact_sources)
        all_blocks = [*selected_blocks, *exact_blocks, *issue_contexts]
        all_blocks = bound_context_blocks(all_blocks, MAX_ANSWER_CONTEXT_CHARS)
        return {
            "contexts": ["\n\n".join(all_blocks)],
            "sources": dedupe_sources(sources),
        }

    for part in parts:
        context, part_sources = research_part(
            bot, part, writer, history=history, task_type=task_type
        )
        contexts.append(context)
        sources.extend(part_sources)
    sources.extend(exact_sources)
    if (selected_blocks or exact_blocks) and contexts:
        contexts[0] = "\n\n".join([*selected_blocks, *exact_blocks, contexts[0]])
    contexts = bound_context_blocks(contexts, MAX_ANSWER_CONTEXT_CHARS)
    return {"contexts": contexts, "sources": dedupe_sources(sources)}