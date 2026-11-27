"""The chatbot turn as a LangGraph graph — wiring only.

    START → triage ─┬→ respond_direct → END          (greeting/offtopic/unclear)
                    └→ plan ─┬→ research → answer → END
                              └→ answer → END          (settled law, no search)

Node logic lives in the role modules (triage / researcher / answerer /
verifier); this module only builds the graph around a bot instance.

Batching: triage may split a message into ``sub_questions`` (see triage.md).
``research`` gathers material per part; ``answer`` writes one grounded
answer per part and composes them under numbered headers, so every question
in the message visibly gets its answer — the #1 test-market complaint was
parts being silently dropped.

Streaming: nodes emit the existing event protocol ({"type": "sources"|"token"})
through LangGraph's custom stream writer — "token" events carry a whole
reviewed part, not word-deltas: an answer cannot be checked after it has
already streamed to the user. When the graph is ``invoke``d instead of
streamed the writer is a no-op, so both entry points share one code path.
The "done" event stays in ``runtime.py`` — persistence and the result
contract are the caller's business, not the graph's.
"""

from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph

from . import answerer, planner, researcher, triage
from .state import TurnState, has_fresh_documents, route_after_plan, route_after_triage


def build_turn_graph(bot):
    """Compile the turn graph around a KenyanLawBot instance.

    Nodes close over ``bot`` and read its llm handles at call time, so
    ``bot.set_models()`` keeps working without rebuilding the graph.
    """

    def triage_node(state: TurnState) -> TurnState:
        documents = state.get("documents") or []
        verdict = triage.run_triage(
            bot,
            state["query"],
            state["history"],
            state.get("preferences"),
            document_names=[doc["name"] for doc in documents],
        )
        if has_fresh_documents(documents) and verdict.get("in_scope", True):
            # An explicit attachment plus a legal instruction is substantive
            # work even if triage would otherwise ask what the broad topic is.
            # Documents carried over from earlier turns do not force this: the
            # user may have moved on, so triage decides from the message.
            verdict = {
                **verdict,
                "needs_search": True,
                "task_type": "document_analysis",
                "direct_reply": None,
            }
        elif state.get("research_context") and verdict.get("in_scope", True):
            # The researcher explicitly selected authoritative records. Always
            # route through the research node so those records become the
            # evidence packet, even for a deceptively simple-looking request
            # such as "compare these" or "extract the governing test".
            verdict = {**verdict, "needs_search": True, "direct_reply": None}
        return {
            "triage": verdict,
            "parts": triage.parts_from_triage(verdict, state["query"]),
        }

    def plan_node(state: TurnState) -> TurnState:
        analysis_plan = planner.plan_legal_task(
            bot,
            state["query"],
            state["triage"],
            state.get("documents") or [],
            state.get("preferences") or {},
        )
        return {"analysis_plan": analysis_plan}

    def respond_direct_node(state: TurnState) -> TurnState:
        reply = (
            state.get("analysis_plan", {}).get("clarifying_question")
            or state["triage"].get("direct_reply")
            or (
            "Could you rephrase that? I help with Kenyan legal questions — "
            "a case, a right, a statute, or a procedure."
            )
        )
        return {"response": reply, "sources": [], "answered": False}

    def research_node(state: TurnState) -> TurnState:
        writer = get_stream_writer()
        return researcher.research_parts(
            bot,
            state["parts"],
            writer,
            history=state.get("history") or "",
            analysis_plan=state.get("analysis_plan") or {},
            task_type=state["triage"].get("task_type") or "legal_research",
            research_context=state.get("research_context") or [],
            research_scope_only=bool(state.get("research_scope_only")),
        )

    def prepare_answer_node(state: TurnState) -> TurnState:
        """Align empty contexts for legal work that needs no retrieval."""
        return {"contexts": [""] * len(state["parts"]), "sources": []}

    def answer_node(state: TurnState) -> TurnState:
        writer = get_stream_writer()
        return answerer.compose_reply(bot, state, writer)

    graph = StateGraph(TurnState)
    graph.add_node("triage", triage_node)
    graph.add_node("plan", plan_node)
    graph.add_node("respond_direct", respond_direct_node)
    graph.add_node("research", research_node)
    graph.add_node("prepare_answer", prepare_answer_node)
    graph.add_node("answer", answer_node)
    graph.add_edge(START, "triage")
    graph.add_conditional_edges("triage", route_after_triage, ["respond_direct", "plan"])
    graph.add_conditional_edges(
        "plan", route_after_plan,
        ["respond_direct", "research", "prepare_answer"],
    )
    graph.add_edge("research", "answer")
    graph.add_edge("prepare_answer", "answer")
    graph.add_edge("respond_direct", END)
    graph.add_edge("answer", END)
    return graph.compile()