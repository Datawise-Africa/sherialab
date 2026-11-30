from datetime import date
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIClient

from apps.chatbot.legal_search import interpret_query
from apps.chatbot.models import (
    Case,
    ConstitutionProvision,
    LegalInstrument,
    LegalProvision,
    ResearchProject,
)
from apps.chatbot.research_context import resolve_source_references


User = get_user_model()


def make_case(**overrides):
    values = {
        "case_name": "Mwangi v Republic",
        "case_number": "Criminal Appeal 4 of 2024",
        "media_neutral_citation": "[2024] KECA 4 (KLR)",
        "court_name": "Court of Appeal",
        "court_level": "Court of Appeal",
        "judges": "A Judge, JA",
        "parties": "Mwangi v Republic",
        "summary_text": "The appeal considered electronic evidence.",
        "analysis_and_determination": "The court analysed authentication.",
        "outcome": "Dismissed",
        "category": "Judgment",
        "legal_domain": "Criminal",
        "year": 2024,
        "decision_date": date(2024, 4, 4),
        "source_url": "https://new.kenyalaw.org/example",
    }
    return Case.objects.create(**{**values, **overrides})


class LegalQueryInterpreterTests(SimpleTestCase):
    def test_recognises_case_citation(self):
        parsed = interpret_query("What did [2024] KECA 4 decide?")
        self.assertEqual(parsed["kind"], "case_citation")
        self.assertEqual(parsed["preferred_source"], "case")

    def test_recognises_nested_constitution_locator(self):
        parsed = interpret_query("Article 49(1)(f)")
        self.assertEqual(parsed["locator"], "Article 49(1)(f)")

    def test_recognises_order_and_rule(self):
        parsed = interpret_query("Order 42 rule 6")
        self.assertEqual(parsed["kind"], "order_rule")
        self.assertEqual(parsed["locator"], "Order 42, rule 6")


class FederatedLegalSearchTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.case = make_case()
        cls.article = ConstitutionProvision.objects.create(
            article_number=24,
            title="Limitation of rights and fundamental freedoms",
            chapter="Chapter Four — The Bill of Rights",
            text="A right shall not be limited except by law.",
        )
        cls.instrument = LegalInstrument.objects.create(
            title="Penal Code",
            citation="Penal Code (Cap. 63)",
            instrument_type="code",
            work_uri="/akn/ke/act/1930/10",
            expression_uri="/akn/ke/act/1930/10/eng@2025-01-01",
            expression_date=date(2025, 1, 1),
            source_url="https://new.kenyalaw.org/akn/ke/act/1930/10",
            status="in_force",
            source_sha256="a" * 64,
        )
        cls.section = LegalProvision.objects.create(
            instrument=cls.instrument,
            provision_type="section",
            number="203",
            heading="Murder",
            path="section:203",
            text="Any person who of malice aforethought causes death is guilty of murder.",
            ordinal=203,
        )

    def setUp(self):
        self.client = APIClient()

    def test_searches_all_source_families(self):
        response = self.client.get("/api/chatbot/search/legal/", {"q": "law"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(response.data["source_counts"]), {"case", "constitution", "legislation"})

    def test_exact_article_is_resolved_even_when_article_is_not_body_text(self):
        response = self.client.get("/api/chatbot/search/legal/", {"q": "Article 24"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["results"][0]["id"], str(self.article.id))
        self.assertEqual(response.data["query_interpretation"]["kind"], "constitution_article")

    def test_exact_statutory_section_is_ranked(self):
        response = self.client.get(
            "/api/chatbot/search/legal/",
            {"q": "section 203 Penal Code", "source_types": "legislation"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["results"][0]["locator"], "Section 203")

    def test_free_text_finds_constitution_and_legislation_body_text(self):
        # Neither query is a locator, so a hit can only come from the
        # trigger-maintained search_vector (migration chatbot 0012).
        response = self.client.get("/api/chatbot/search/legal/", {"q": "fundamental freedoms"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["source_counts"]["constitution"], 1)

        response = self.client.get("/api/chatbot/search/legal/", {"q": "malice aforethought"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["source_counts"]["legislation"], 1)
        self.assertEqual(response.data["results"][0]["id"], str(self.section.id))

    def test_instrument_rename_refreshes_its_provisions_search_vector(self):
        LegalInstrument.objects.filter(pk=self.instrument.pk).update(title="Criminal Offences Code")
        response = self.client.get(
            "/api/chatbot/search/legal/",
            {"q": "criminal offences", "source_types": "legislation"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["source_counts"]["legislation"], 1)

    def test_source_detail_returns_full_text(self):
        response = self.client.get(
            f"/api/chatbot/sources/legislation/{self.section.id}/"
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("malice aforethought", response.data["content"])


class ResearchWorkspaceApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("researcher@example.com", "password123")
        self.other = User.objects.create_user("other@example.com", "password123")
        self.case = make_case()
        self.client = APIClient()

    def authenticate(self, user=None):
        self.client.force_authenticate(user=user or self.user)

    def test_projects_require_authentication(self):
        response = self.client.get("/api/chatbot/research/projects/")
        self.assertEqual(response.status_code, 401)

    def test_saves_a_verified_source_snapshot(self):
        self.authenticate()
        project = self.client.post(
            "/api/chatbot/research/projects/", {"title": "Evidence research"}, format="json"
        ).data
        response = self.client.post(
            f"/api/chatbot/research/projects/{project['id']}/items/",
            {"source_type": "case", "source_id": str(self.case.id)},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["citation"], "[2024] KECA 4 (KLR)")

    def test_cannot_read_another_users_project(self):
        project = ResearchProject.objects.create(user=self.other, title="Private matter")
        self.authenticate()
        response = self.client.get(f"/api/chatbot/research/projects/{project.id}/")
        self.assertEqual(response.status_code, 404)

    def test_selected_context_is_bounded_and_deduplicated(self):
        refs = [
            {"source_type": "case", "source_id": str(self.case.id)},
            {"source_type": "case", "source_id": str(self.case.id)},
        ]
        resolved = resolve_source_references(refs)
        self.assertEqual(len(resolved), 1)

    @patch("apps.chatbot.agents.runtime.get_chatbot")
    def test_assistant_receives_verified_selected_sources(self, get_chatbot):
        self.authenticate()
        get_chatbot.return_value.query.return_value = {
            "response": "Grounded comparison",
            "sources": [],
            "task_type": "argument_analysis",
        }
        response = self.client.post(
            "/api/chatbot/research/assistant/",
            {
                "query": "Compare the reasoning and identify weaknesses.",
                "sources": [{"source_type": "case", "source_id": str(self.case.id)}],
            },
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["selected_source_count"], 1)
        call = get_chatbot.return_value.query.call_args
        self.assertEqual(call.kwargs["research_context"][0]["citation"], "[2024] KECA 4 (KLR)")
        self.assertTrue(call.kwargs["research_scope_only"])