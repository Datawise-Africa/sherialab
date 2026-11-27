from io import BytesIO
from types import SimpleNamespace

import pytest

from apps.chatbot.agents.planner import (
    normalise_preferences,
    normalise_triage,
    plan_legal_task,
)
from apps.chatbot.agents.state import route_after_plan, route_after_triage
from apps.chatbot.documents import DocumentValidationError, extract_uploaded_documents
from apps.chatbot.jurisdictions import jurisdiction_guard
from apps.chatbot.ingest.constitution import validate_constitution_shape


class Upload(BytesIO):
    def __init__(self, name: str, data: bytes):
        super().__init__(data)
        self.name = name
        self.size = len(data)


def test_jurisdiction_defaults_to_kenya_when_country_is_not_named():
    assert jurisdiction_guard("What are an arrested person's rights?") is None


def test_jurisdiction_rejects_an_explicit_unsupported_country():
    verdict = jurisdiction_guard("What does Ugandan employment law require?")
    assert verdict["status"] == "unsupported"
    assert verdict["code"] == "UG"


def test_cross_border_question_requests_a_kenyan_scope():
    verdict = jurisdiction_guard("Compare Kenyan and Tanzanian land law")
    assert verdict["status"] == "needs_clarification"
    assert "Which part" in verdict["direct_reply"]


def test_preferences_are_allowlisted_and_unknown_values_are_dropped():
    assert normalise_preferences({
        "audience": "law_student",
        "responseStyle": "academic",
        "admin": True,
        "detailLevel": "unlimited",
    }) == {"audience": "law_student", "responseStyle": "academic"}


def test_simple_task_uses_deterministic_plan_without_model_call():
    exploding = SimpleNamespace(invoke=lambda _: (_ for _ in ()).throw(AssertionError()))
    bot = SimpleNamespace(planning_llm=exploding, planning_fallback_llm=exploding)
    plan = plan_legal_task(
        bot,
        "What is an affidavit?",
        {"task_type": "legal_information", "search_query": "affidavit"},
    )
    assert plan["issues"] == [{
        "issue": "What is an affidavit?",
        "research_query": "affidavit",
    }]


def test_settled_legal_question_is_answered_when_search_is_not_needed():
    state = {
        "triage": {
            "in_scope": True,
            "kind": "legal",
            "needs_search": False,
            "direct_reply": None,
        },
        "analysis_plan": {"clarifying_question": None},
    }
    assert route_after_triage(state) == "plan"
    assert route_after_plan(state) == "prepare_answer"


def test_vague_legal_question_with_focused_clarification_stays_direct():
    state = {
        "triage": {
            "in_scope": True,
            "kind": "legal",
            "needs_search": False,
            "direct_reply": "What would you like to know about the land issue?",
        }
    }
    assert route_after_triage(state) == "respond_direct"


def test_specific_legal_question_that_needs_sources_routes_to_research():
    state = {
        "triage": {
            "in_scope": True,
            "kind": "legal",
            "needs_search": True,
            "direct_reply": None,
        },
        "analysis_plan": {"clarifying_question": None},
    }
    assert route_after_triage(state) == "plan"
    assert route_after_plan(state) == "research"


@pytest.mark.parametrize("task_type", [
    "case_analysis", "fact_application", "argument_analysis", "document_analysis",
])
def test_complex_legal_work_cannot_disable_required_retrieval(task_type):
    verdict = normalise_triage({
        "in_scope": True,
        "kind": "legal",
        "task_type": task_type,
        "needs_search": False,
        "direct_reply": None,
    }, "Apply Article 24 to a fictional demonstration ban")
    assert verdict["needs_search"] is True


def test_named_case_claim_cannot_disable_exact_lookup():
    verdict = normalise_triage({
        "in_scope": True,
        "kind": "legal",
        "task_type": "legal_information",
        "needs_search": False,
        "case_name": "Wanjiku v Republic",
        "direct_reply": None,
    }, "Quote Wanjiku v Republic [2025] KESC 999")
    assert verdict["needs_search"] is True


def test_complex_task_uses_structured_model_plan():
    response = SimpleNamespace(content='''{
      "objective": "Compare the submissions",
      "material_facts": ["The contract is disputed"],
      "issues": [{"issue": "Was there breach?", "research_query": "elements of contractual breach"}],
      "party_positions": [{"party": "Claimant", "position": "There was breach"}],
      "missing_information": ["Signed contract"],
      "clarifying_question": null,
      "recommended_structure": "argument_matrix"
    }''')
    llm = SimpleNamespace(invoke=lambda _: response)
    bot = SimpleNamespace(planning_llm=llm, planning_fallback_llm=llm)
    plan = plan_legal_task(
        bot,
        "Compare the rival submissions.",
        {"task_type": "argument_analysis", "search_query": "contract breach"},
    )
    assert plan["recommended_structure"] == "argument_matrix"
    assert plan["issues"][0]["research_query"] == "elements of contractual breach"


def test_text_attachment_is_extracted_and_path_is_sanitised():
    documents = extract_uploaded_documents([
        Upload("../../submissions.txt", b"Party A alleges breach.")
    ])
    assert documents == [{
        "name": "submissions.txt",
        "text": "Party A alleges breach.",
        "characters": 23,
    }]


def test_docx_attachment_extracts_paragraphs_and_tables():
    from docx import Document

    source = BytesIO()
    document = Document()
    document.add_paragraph("Claimant's submission")
    table = document.add_table(rows=1, cols=2)
    table.rows[0].cells[0].text = "Issue"
    table.rows[0].cells[1].text = "Breach"
    document.save(source)

    extracted = extract_uploaded_documents([
        Upload("submissions.docx", source.getvalue())
    ])[0]["text"]
    assert "Claimant's submission" in extracted
    assert "Issue | Breach" in extracted


@pytest.mark.parametrize("name", ["brief.doc", "scan.png", "notes.html"])
def test_unsupported_attachment_types_are_rejected(name):
    with pytest.raises(DocumentValidationError, match="not supported"):
        extract_uploaded_documents([Upload(name, b"content")])


def test_attachment_count_is_bounded():
    with pytest.raises(DocumentValidationError, match="no more than 3"):
        extract_uploaded_documents([
            Upload(f"{index}.txt", b"x") for index in range(4)
        ])


def test_non_constitution_pdf_shape_cannot_enter_constitution_corpus():
    with pytest.raises(ValueError, match="expected Constitution"):
        validate_constitution_shape([
            {"article_number": number} for number in range(1, 80)
        ])


def test_complete_constitution_shape_passes_integrity_gate():
    validate_constitution_shape([
        {"article_number": number} for number in range(1, 265)
    ])