"""Kenyan Law RAG Chatbot — public entry point.

Usage in Django views:
    from .agents.runtime import KenyanLawBot, get_chatbot

    bot = get_chatbot()              # singleton
    result = bot.query("What are property rights in Kenya?")

Architecture — judgment vs. plumbing
------------------------------------
The *thinking* (is this in scope? a greeting? gibberish? what should we search
for? how do we answer?) is done by the model, driven by the prompt files under
``apps/chatbot/prompts/``. Python only does the *plumbing*: calling the vector
store, persisting memory, and shuttling text between the model calls.

One turn runs the LangGraph graph in ``graph.py``:

    triage → (respond_direct | research → answer)

TRIAGE classifies the message, decides whether to search, and may split a
multi-question message into parts; ANSWER retrieves per part and writes one
grounded, composed reply. This class keeps what the graph shouldn't own:
input guards, model handles, memory persistence, and the result/event
contract the views rely on.

Model tiers and client construction live in ``llm/``; retrieval and memory
are plumbing in ``rag/`` and ``memory/``.
"""

import os
import threading

import chromadb
from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer

from ..llm.model_registry import (
    DEFAULT_ANSWER_FALLBACK_MODEL,
    DEFAULT_RESEARCH_MODEL,
    models_from_env,
)
from ..llm.providers import build_chat
from ..rag import retrieval
from .graph import build_turn_graph

load_dotenv()


class KenyanLawBot:
    # Reject user messages longer than this (≈600-700 words) before any model
    # call — protects the token budget against a giant paste.
    MAX_INPUT_CHARS = 4000

    def __init__(self, chroma_db_path: str = "./chroma_db", model: str = None):
        self.embedding_model = SentenceTransformer("all-MiniLM-L6-v2")

        self.chroma_client = chromadb.PersistentClient(path=chroma_db_path)
        self.collection = self.chroma_client.get_collection(name="sharia_cases")
        # The Constitution lives in its own collection. It may not exist yet on
        # a fresh deploy (before build_embeddings has run with a PDF ingested),
        # so fall back to None and let retrieval simply skip it.
        try:
            self.constitution_collection = self.chroma_client.get_collection(name="constitution")
        except Exception:
            self.constitution_collection = None
        try:
            self.legislation_collection = self.chroma_client.get_collection(name="legislation")
        except Exception:
            self.legislation_collection = None

        self._api_key = os.getenv("GROQ_API_KEY")
        if not self._api_key:
            raise ValueError("GROQ_API_KEY not found in environment variables")

        if model:
            # Eval override: pin triage + answering to one model so the
            # side-by-side comparison stays model-vs-model. Research stays on
            # its default — both sides share the same gathered material, so
            # the eval isolates the variable actually being compared.
            self.set_models(light=model, answer=model,
                            research=DEFAULT_RESEARCH_MODEL,
                            answer_fallback=model)
        else:
            self.set_models(**models_from_env())
        # The turn graph closes over `self` and reads the llm handles at call
        # time, so set_models() keeps working without a rebuild.
        self.graph = build_turn_graph(self)

    def set_models(self, light: str = None, answer: str = None,
                   research: str = None, answer_fallback: str = None) -> None:
        """(Re)build the LLM handles; omitted tiers keep their current model."""
        self.light_model = light or self.light_model
        self.answer_model = answer or self.answer_model
        self.research_model = research or getattr(
            self, "research_model", DEFAULT_RESEARCH_MODEL
        )
        self.answer_fallback_model = answer_fallback or getattr(
            self, "answer_fallback_model", DEFAULT_ANSWER_FALLBACK_MODEL
        )

        def chat(model: str, **kwargs):
            return build_chat(model, self._api_key, **kwargs)

        # Triage runs on the answer tier (see llm/model_registry.py for the
        # full role map and the eval evidence behind it). Triage calls no
        # tools, so the 70B's Groq tool-call limitation is irrelevant here.
        # json_max_tokens stays high for OUTPUT SIZE: a packed multi-part
        # split emits ~1100 tokens of JSON, and Groq's JSON mode 400s
        # (dropping the turn) the instant the budget runs out mid-object.
        # The 8B is the degraded fallback — keeps a turn alive if the 70B
        # errors, rather than dead.
        self.triage_llm = chat(self.answer_model, json_mode=True,
                               json_max_tokens=2048)
        self.triage_fallback_llm = chat(self.light_model, json_mode=True)
        self.answer_llm = chat(self.answer_model)
        # NOT the light tier. gpt-oss-20b returns EMPTY content on long prose
        # (it spends the whole budget reasoning), so when the answer tier 429s
        # on the free tier's TPM ceiling the retry used to blank the part and
        # the user got a reply that stopped halfway. See model_registry.
        self.answer_fallback_llm = chat(self.answer_fallback_model)
        self.planning_llm = chat(
            self.answer_model, json_mode=True, json_max_tokens=2048
        )
        self.planning_fallback_llm = chat(
            self.light_model, json_mode=True, json_max_tokens=1536
        )
        self.verify_llm = chat(self.answer_model, json_mode=True)
        self.verify_fallback_llm = chat(self.light_model, json_mode=True)
        # Research: drives the tool loop only (pick a tool + query). Runs on the
        # fast 8B tool-caller by default; SHERIA_RESEARCH_MODEL can swap in the
        # 120B for hard cases. No LLM fallback — when the loop fails, the
        # pipeline falls back to deterministic retrieval (the floor), not to
        # another model. It can never fall back to the 70B: llama-3.3 400s on
        # Groq tool calls.
        self.research_llm = chat(self.research_model, max_tokens=1024)

    def set_model(self, model: str) -> None:
        """Pin the answer tier to one model (the eval harness's knob).

        Triage and research follow the research tier and stay on their
        default, so both sides of a comparison route identically and work
        from the same gathered material — the eval isolates answer-writing.
        """
        self.model = model
        self.set_models(light=model, answer=model, answer_fallback=model)

    # ------------------------------------------------------------------
    # Plumbing: retrieval + memory
    # ------------------------------------------------------------------

    def retrieve_docs_with_sources(self, query: str, k: int = 5, case_name: str = None):
        return retrieval.retrieve_docs_with_sources(
            embedding_model=self.embedding_model,
            collection=self.collection,
            constitution_collection=self.constitution_collection,
            legislation_collection=self.legislation_collection,
            query=query,
            k=k,
            case_name=case_name,
        )

    def retrieve_constitution_article(self, article_number: int) -> str:
        return retrieval.lookup_constitution_article(article_number)

    def retrieve_legislation_provision(self, instrument: str, provision: str):
        return retrieval.lookup_legislation_provision(instrument, provision)

    def retrieve_legislation_references(self, text: str):
        blocks, sources = [], []
        for instrument, provision in retrieval.extract_legislation_references(text):
            block, found_sources = retrieval.lookup_legislation_provision(
                instrument, provision
            )
            if block:
                blocks.append(block)
                sources.extend(found_sources)
        return blocks, sources

    def _recent_history(self, conversation_id) -> str:
        if not conversation_id:
            return ""
        try:
            from ..memory.service import ConversationMemoryManager
            return ConversationMemoryManager(conversation_id).get_recent_context(
                num_messages=4
            )
        except Exception:
            # Memory is best-effort — never block a query on it.
            return ""

    def _update_memory(self, conversation_id, user_query: str, response: str) -> None:
        if not conversation_id:
            return
        try:
            from ..memory.service import ConversationMemoryManager
            mgr = ConversationMemoryManager(conversation_id)
            mgr.update_conversation_memory(user_query, is_user=True)
            mgr.update_conversation_memory(response, is_user=False)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Response shaping (keeps the dict contract the views/serializers rely on)
    # ------------------------------------------------------------------

    @staticmethod
    def _result(
        response: str,
        *,
        intent: str,
        sources: list,
        answered: bool,
        triage: dict | None = None,
        analysis_plan: dict | None = None,
    ) -> dict:
        triage = triage or {}
        return {
            "response": response,
            "sources": sources,
            "intent": intent,
            "confidence": 1.0,
            "query_type": "standard" if answered else "meta",
            "explanation_depth": "standard" if answered else "brief",
            "should_cite": answered,
            "is_low_confidence": intent in {"unclear", "offtopic"},
            "task_type": triage.get("task_type"),
            "audience": triage.get("audience"),
            "jurisdiction": triage.get("jurisdiction"),
            "analysis_plan": analysis_plan or None,
        }

    # ------------------------------------------------------------------
    # Main entry point
    # ------------------------------------------------------------------

    def query(
        self,
        user_query: str,
        conversation_id: str = None,
        documents: list[dict] | None = None,
        preferences: dict | None = None,
        research_context: list[dict] | None = None,
        research_scope_only: bool = False,
    ) -> dict:
        """Run one turn through the graph: triage → (retrieve → answer).

        Returns a dict with: response, sources, intent, confidence,
        query_type, explanation_depth, should_cite, is_low_confidence.
        """
        user_query = (user_query or "").strip()
        guard = self._input_guard(user_query)
        if guard:
            return guard

        history = self._recent_history(conversation_id)
        final = self.graph.invoke({
            "query": user_query,
            "history": history,
            "documents": documents or [],
            "preferences": preferences or {},
            "research_context": research_context or [],
            "research_scope_only": research_scope_only,
        })

        self._update_memory(conversation_id, user_query, final["response"])
        return self._result(
            final["response"],
            intent=final["triage"].get("kind") or "legal",
            sources=final.get("sources") or [],
            answered=final["answered"],
            triage=final.get("triage"),
            analysis_plan=final.get("analysis_plan"),
        )

    def _input_guard(self, user_query: str) -> dict | None:
        """Pre-model guards shared by both entry points. None = proceed."""
        if not user_query:
            return self._result(
                "Could you type your question? I'm here to help with Kenyan law.",
                intent="unclear", sources=[], answered=False,
            )
        if len(user_query) > self.MAX_INPUT_CHARS:
            return self._result(
                "That message is a bit long for me to take in at once — could "
                "you shorten it to the key question, or paste a smaller part?",
                intent="unclear", sources=[], answered=False,
            )
        return None

    # ------------------------------------------------------------------
    # Streaming entry point
    # ------------------------------------------------------------------

    def stream_query(
        self,
        user_query: str,
        conversation_id: str = None,
        documents: list[dict] | None = None,
        preferences: dict | None = None,
        research_context: list[dict] | None = None,
        research_scope_only: bool = False,
    ):
        """Run one turn, yielding events as they happen instead of returning.

        Same graph as ``query``, streamed. The graph's nodes emit the sources
        and token events through LangGraph's custom stream writer; this method
        relays them and closes the turn. Yields event dicts:

            {"type": "sources", "sources": [...]}       once, before the answer
            {"type": "token",   "text": "..."}          one per reviewed part
            {"type": "done",    "result": {...}}         once, the full _result

        Since the verifier pass, "token" granularity is a whole reviewed
        answer part (verify-before-show), not word deltas — same event type,
        so stream consumers need no changes.

        Greeting / off-topic / unclear turns (and the input guards) emit only a
        single ``done`` event — there is nothing to stream for a canned reply.
        The caller is responsible for persistence; ``done.result`` carries the
        same dict ``query`` would have returned.
        """
        user_query = (user_query or "").strip()
        guard = self._input_guard(user_query)
        if guard:
            yield {"type": "done", "result": guard}
            return

        history = self._recent_history(conversation_id)

        # "custom" carries the graph's sources/token events; "values" carries
        # the state after each node — the last one is the finished turn.
        final = None
        for mode, payload in self.graph.stream(
            {
                "query": user_query,
                "history": history,
                "documents": documents or [],
                "preferences": preferences or {},
                "research_context": research_context or [],
                "research_scope_only": research_scope_only,
            },
            stream_mode=["custom", "values"],
        ):
            if mode == "custom":
                yield payload
            else:
                final = payload

        self._update_memory(conversation_id, user_query, final["response"])
        yield {"type": "done", "result": self._result(
            final["response"],
            intent=final["triage"].get("kind") or "legal",
            sources=final.get("sources") or [],
            answered=final["answered"],
            triage=final.get("triage"),
            analysis_plan=final.get("analysis_plan"),
        )}


# ---------------------------------------------------------------------------
# Singleton accessor
# ---------------------------------------------------------------------------

_bot_instance: KenyanLawBot | None = None
_bot_init_lock = threading.Lock()


def get_chatbot() -> KenyanLawBot:
    global _bot_instance
    if _bot_instance is None:
        # Lazy load is useful, but two first-use requests otherwise each load a
        # separate Transformer/Chroma instance and spike CPU + memory.
        with _bot_init_lock:
            if _bot_instance is None:
                _bot_instance = KenyanLawBot()
    return _bot_instance
