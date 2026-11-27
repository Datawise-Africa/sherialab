"""Retrieval functions exposed as agent tools, and their execution."""

import json

from langchain_core.messages import ToolMessage
from langchain_core.tools import tool

from ..rag import retrieval

# Big enough for one complete case record (get_case_details) — the point of
# that tool is depth, so it must not be cut off mid-outcome.
TOOL_RESULT_MAX_CHARS = 12000


def build_toolbelt(bot, collected_sources: list) -> list:
    """The retrieval functions as agent tools.

    Tool functions return the rendered context text (what the model reads);
    UI source cards accumulate into ``collected_sources`` on the side.
    """

    @tool
    def search_cases(query: str) -> str:
        """Semantic search over Kenyan case law for precedents, holdings and
        worked examples. The query must be the bare legal concept, e.g.
        'adverse possession of land' — no 'in Kenya' / 'law' padding."""
        text, sources = retrieval.search_cases(
            embedding_model=bot.embedding_model,
            collection=bot.collection, query=query,
        )
        collected_sources.extend(sources)
        return text or "No cases in the corpus matched this query."

    @tool
    def search_constitution(query: str) -> str:
        """Semantic search over the Constitution of Kenya at article level —
        what the law IS for rights, state powers and procedures. Query is the
        bare concept, e.g. 'rights of arrested persons'."""
        text = retrieval.search_constitution(
            embedding_model=bot.embedding_model,
            collection=bot.constitution_collection, query=query,
        )
        return text or "No Constitution provisions matched this query."

    @tool
    def lookup_constitution_article(article_number: int) -> str:
        """Exact lookup for a Constitution of Kenya Article number. Always
        use this when the user explicitly cites an Article; semantic search
        can confuse 'Article 24' with unrelated text containing 'Order 24'."""
        return (
            retrieval.lookup_constitution_article(article_number)
            or f"Article {article_number} is unavailable in the Constitution corpus."
        )

    @tool
    def search_legislation(query: str) -> str:
        """Semantic search over current ingested Kenyan Acts, codes, court
        rules and subsidiary legislation. Use for statutory rules, offences,
        procedures, powers, duties and remedies when no exact locator is given."""
        text, sources = retrieval.search_legislation(
            embedding_model=bot.embedding_model,
            collection=bot.legislation_collection,
            query=query,
        )
        collected_sources.extend(sources)
        return text or "No legislation provisions matched this query."

    @tool
    def lookup_legislation_provision(instrument: str, provision: str) -> str:
        """Exact lookup of a provision in a named Kenyan instrument. Examples:
        instrument='Penal Code', provision='section 203'; instrument='Civil
        Procedure Rules', provision='Order 42 rule 6'. Always use exact lookup
        when the user supplies both an instrument and a locator."""
        text, sources = retrieval.lookup_legislation_provision(instrument, provision)
        collected_sources.extend(sources)
        return text or f"Could not verify {provision} in the current {instrument} corpus."

    @tool
    def lookup_case_by_name(case_name: str) -> str:
        """Exact lookup of a Kenyan case by its name (e.g. 'Sirtui v
        Republic'). Always use this — never semantic search — when a specific
        case is referred to by name."""
        blocks, sources = retrieval.lookup_cases_by_name(case_name)
        collected_sources.extend(sources)
        return "\n\n".join(blocks) or "No case with that name in the database."

    @tool
    def get_case_details(case_name: str) -> str:
        """The COMPLETE record of one case — full background, the court's
        entire analysis, and the outcome, untruncated. Use after a search, on
        the one or two most relevant hits, when you need the court's actual
        reasoning to compare with the user's situation."""
        blocks, sources = retrieval.get_case_details(case_name)
        collected_sources.extend(sources)
        return "\n\n".join(blocks) or "No case with that name in the database."

    return [
        search_cases, search_constitution, lookup_constitution_article,
        search_legislation, lookup_legislation_provision,
        lookup_case_by_name, get_case_details,
    ]


def run_tool_calls(tool_calls, by_name, seen_calls, blocks, messages,
                   writer) -> None:
    """Execute one round of tool calls, appending results to the transcript."""
    for tc in tool_calls:
        args = tc.get("args") or {}
        key = (tc["name"], json.dumps(args, sort_keys=True))
        tool_fn = by_name.get(tc["name"])
        if tool_fn is None:
            result = f"Unknown tool {tc['name']!r}."
        elif key in seen_calls:
            result = "Already retrieved above — do not repeat this call."
        else:
            seen_calls.add(key)
            writer({"type": "tool", "name": tc["name"], "args": args})
            try:
                result = tool_fn.invoke(args) or ""
            except Exception as exc:
                result = f"Tool failed: {exc}"
        trimmed_result = result[:TOOL_RESULT_MAX_CHARS]
        if (
            trimmed_result.strip()
            and not trimmed_result.startswith(("No ", "Tool failed", "Already ", "Unknown "))
        ):
            blocks.append(
                f"[{tc['name']}: {json.dumps(args)}]\n{trimmed_result}"
            )
        messages.append(ToolMessage(content=trimmed_result,
                                    tool_call_id=tc["id"]))