"""The agentic workflow — the chatbot brain.

    triage → (respond_direct | research → answer/verify)

One module per role; ``graph.py`` wires them into the LangGraph turn
graph, ``runtime.py`` is the public service the views call. Judgment
lives in ``prompts/*.md``; these modules are the plumbing around it.
"""
