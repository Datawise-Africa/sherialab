import hashlib
import json
import os
import threading
import time
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from apps.chatbot.models import Case, Conversation, Message, SavedCase


User = get_user_model()


class ConversationApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        # The anonymous free-usage counters live in the cache, not the DB, so
        # they survive TestCase rollback and leak across tests — three chat
        # posts in, every later one 403s.
        cache.clear()

    def test_anonymous_user_can_create_conversation(self):
        response = self.client.post(
            "/api/chatbot/conversations/",
            {"title": "Quick question"},
            format="json",
            HTTP_X_ANON_ID="anonymous-device-one",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["title"], "Quick question")
        self.assertIsNone(response.data["user"])

    def test_anonymous_user_cannot_open_another_devices_conversation(self):
        created = self.client.post(
            "/api/chatbot/conversations/",
            {"title": "Private question"},
            format="json",
            HTTP_X_ANON_ID="anonymous-device-one",
        )

        response = self.client.post(
            f"/api/chatbot/conversations/{created.data['id']}/messages/",
            {"query": "What did I ask?"},
            format="json",
            HTTP_X_ANON_ID="anonymous-device-two",
        )

        self.assertEqual(response.status_code, 404)

    def test_authenticated_user_only_sees_own_conversations(self):
        owner = User.objects.create_user(email="owner@example.com", password="strongpass123")
        other_user = User.objects.create_user(email="other@example.com", password="strongpass123")
        own_conversation = Conversation.objects.create(user=owner, title="Owner thread")
        Conversation.objects.create(user=other_user, title="Other thread")

        self.client.force_authenticate(user=owner)
        response = self.client.get("/api/chatbot/conversations/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["id"], str(own_conversation.id))

    @patch("apps.chatbot.agents.runtime.get_chatbot")
    def test_chat_query_streams_and_persists_messages_and_updates_title(self, mock_get_chatbot):
        conversation = Conversation.objects.create(title="New Conversation")
        conversation.anonymous_id_hash = hashlib.sha256(
            b'anonymous-device-one'
        ).hexdigest()
        conversation.save(update_fields=['anonymous_id_hash'])

        def fake_stream(query, conversation_id, **kwargs):
            yield {"type": "sources", "sources": [{"case": "Example v Example"}]}
            yield {"type": "token", "text": "Here is "}
            yield {"type": "token", "text": "the answer"}
            yield {"type": "done", "result": {
                "response": "Here is the answer",
                "sources": [{"case": "Example v Example"}],
                "intent": "definition_request",
                "confidence": 0.98,
                "query_type": "brief",
                "explanation_depth": "short",
            }}

        mock_get_chatbot.return_value = SimpleNamespace(stream_query=fake_stream)

        response = self.client.post(
            f"/api/chatbot/conversations/{conversation.id}/messages/",
            {"query": "What is judicial review?"},
            format="json",
            HTTP_X_ANON_ID="anonymous-device-one",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/event-stream")

        # Persistence happens as the stream is consumed, so drain it first.
        body = b"".join(response.streaming_content).decode()
        self.assertIn('"type": "token"', body)
        self.assertIn("Here is the answer", body)
        self.assertIn('"type": "final"', body)

        self.assertEqual(Message.objects.filter(conversation=conversation).count(), 2)
        conversation.refresh_from_db()
        self.assertEqual(conversation.title, "What is judicial review?")
        assistant = Message.objects.filter(
            conversation=conversation, role="assistant"
        ).first()
        self.assertEqual(assistant.content, "Here is the answer")

    def _anonymous_conversation(self):
        conversation = Conversation.objects.create(title="New Conversation")
        conversation.anonymous_id_hash = hashlib.sha256(
            b"anonymous-device-one"
        ).hexdigest()
        conversation.save(update_fields=["anonymous_id_hash"])
        return conversation

    def _post_query(self, conversation, query="What is judicial review?"):
        return self.client.post(
            f"/api/chatbot/conversations/{conversation.id}/messages/",
            {"query": query},
            format="json",
            HTTP_X_ANON_ID="anonymous-device-one",
        )

    @patch("apps.chatbot.agents.runtime.get_chatbot")
    def test_stream_that_never_produces_a_result_still_emits_a_terminal_frame(
        self, mock_get_chatbot
    ):
        """A turn that ends without a `done` event must not close silently.

        The client clears its "Still writing…" state on `final` or by the
        fetch throwing. A stream that just stopped satisfied neither, so the
        bubble span forever — including across refreshes, because the flag is
        persisted. Every exit from the generator emits a terminal frame now.
        """
        conversation = self._anonymous_conversation()

        def fake_stream(query, conversation_id, **kwargs):
            yield {"type": "token", "text": "Partial thought"}
            # ...and then nothing: no "done", no exception.

        mock_get_chatbot.return_value = SimpleNamespace(stream_query=fake_stream)

        response = self._post_query(conversation)
        body = b"".join(response.streaming_content).decode()

        self.assertIn('"type": "error"', body)
        self.assertNotIn('"type": "final"', body)
        # The half-written answer is not persisted as if it were complete.
        self.assertFalse(
            Message.objects.filter(
                conversation=conversation, role="assistant"
            ).exists()
        )

    @patch.dict(os.environ, {"SHERIA_TURN_TIMEOUT": "0.1"})
    @patch("apps.chatbot.views._HEARTBEAT_SECONDS", 0.02)
    @patch("apps.chatbot.agents.runtime.get_chatbot")
    def test_wedged_turn_is_cut_off_instead_of_streaming_keepalives_forever(
        self, mock_get_chatbot
    ):
        """The keepalive that protects a healthy turn must not shield a stuck one.

        Keepalives reset nginx's idle timer every 15s, so nothing upstream
        ever dropped a wedged turn — it stayed open for hours. The turn now
        has its own ceiling, below the proxy's.
        """
        conversation = self._anonymous_conversation()

        started = threading.Event()

        def fake_stream(query, conversation_id, **kwargs):
            started.set()
            # Wedged: emits nothing and never returns within the deadline.
            time.sleep(5)
            yield {"type": "done", "result": {"response": "too late", "sources": []}}

        mock_get_chatbot.return_value = SimpleNamespace(stream_query=fake_stream)

        response = self._post_query(conversation)
        body = b"".join(response.streaming_content).decode()

        self.assertTrue(started.is_set())
        self.assertIn('"type": "error"', body)
        self.assertIn("taking longer than expected", body)
        self.assertNotIn('"type": "final"', body)

    @patch("apps.chatbot.views.record_anonymous_interaction")
    @patch("apps.chatbot.agents.runtime.get_chatbot")
    def test_persistence_failure_still_closes_the_stream(
        self, mock_get_chatbot, mock_record
    ):
        """The answer is already on screen; a bookkeeping failure must not
        strand the client without a terminal frame."""
        conversation = self._anonymous_conversation()
        mock_record.side_effect = RuntimeError("analytics table is down")

        def fake_stream(query, conversation_id, **kwargs):
            yield {"type": "token", "text": "Here is the answer"}
            yield {"type": "done", "result": {
                "response": "Here is the answer",
                "sources": [],
            }}

        mock_get_chatbot.return_value = SimpleNamespace(stream_query=fake_stream)

        response = self._post_query(conversation)
        body = b"".join(response.streaming_content).decode()

        self.assertIn('"type": "final"', body)
        self.assertIn("Here is the answer", body)

    @patch("apps.chatbot.agents.runtime.get_chatbot")
    def test_chat_query_forwards_preferences_and_attachment_text(self, mock_get_chatbot):
        user = User.objects.create_user(email="uploader@example.com", password="strongpass123")
        conversation = Conversation.objects.create(user=user, title="New Conversation")
        self.client.force_authenticate(user=user)
        captured = {}

        def fake_stream(query, conversation_id, **kwargs):
            captured.update(kwargs)
            yield {"type": "done", "result": {
                "response": "Compared.",
                "sources": [],
                "intent": "legal",
                "task_type": "document_analysis",
                "audience": "legal_professional",
                "jurisdiction": {"code": "KE", "name": "Kenya"},
            }}

        mock_get_chatbot.return_value = SimpleNamespace(stream_query=fake_stream)
        response = self.client.post(
            f"/api/chatbot/conversations/{conversation.id}/messages/",
            {
                "query": "Compare the rival submissions.",
                "preferences": json.dumps({"audience": "legal_professional"}),
                "attachments": SimpleUploadedFile(
                    "claimant.txt", b"The claimant alleges breach."
                ),
            },
            format="multipart",
        )

        self.assertEqual(response.status_code, 200)
        body = b"".join(response.streaming_content).decode()
        self.assertIn("Compared.", body)
        self.assertEqual(captured["preferences"]["audience"], "legal_professional")
        self.assertEqual(captured["documents"][0]["name"], "claimant.txt")
        self.assertIn("alleges breach", captured["documents"][0]["text"])

        user_message = Message.objects.get(conversation=conversation, role="user")
        self.assertEqual(user_message.metadata["attachments"][0]["name"], "claimant.txt")
        self.assertNotIn("alleges breach", str(user_message.metadata))

    def test_empty_chat_query_is_rejected(self):
        conversation = Conversation.objects.create(title="New Conversation")
        conversation.anonymous_id_hash = hashlib.sha256(
            b'anonymous-device-one'
        ).hexdigest()
        conversation.save(update_fields=['anonymous_id_hash'])

        response = self.client.post(
            f"/api/chatbot/conversations/{conversation.id}/messages/",
            {"query": "   "},
            format="json",
            HTTP_X_ANON_ID="anonymous-device-one",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["error"], "Query cannot be empty")


class ChatbotModelTests(TestCase):
    def test_case_helpers_return_compound_text_and_summary(self):
        case = Case.objects.create(
            case_name="Republic v Example",
            case_number="E001/2024",
            court_name="Supreme Court",
            judges="Judge One",
            year=2024,
            summary_text="A short summary",
            introduction_and_background="Background facts",
            analysis_and_determination="Court analysis",
            outcome="Petition allowed",
        )

        full_text = case.get_full_text()

        self.assertIn("Case Name: Republic v Example", full_text)
        self.assertIn("Background facts", full_text)
        self.assertEqual(case.get_summary(max_length=50), "A short summary")

    def test_saved_case_and_conversation_string_methods_handle_users(self):
        user = User.objects.create_user(email="cases@example.com", password="strongpass123")
        conversation = Conversation.objects.create(user=user, title="Saved cases")
        saved_case = SavedCase.objects.create(
            user=user,
            case_id="42",
            case_title="Example Case",
        )

        self.assertIn("cases@example.com", str(conversation))
        self.assertIn("cases@example.com", str(saved_case))

class ModelTierTests(SimpleTestCase):
    """No live code path may name a model the provider has retired.

    Groq removed both Llamas on 2026-08-16. The tiers were remapped in .env,
    which hid three places that still named them in code: the answer-tier
    default (masked by .env until the .env is ever wrong), the eval runner's
    --model-b, and conversation summarisation — which is hard-coded, so no
    .env could reach it, and had been 404ing silently ever since.
    """

    RETIRED = {"llama-3.3-70b-versatile", "llama-3.1-8b-instant"}

    def test_no_tier_resolves_to_a_retired_model(self):
        from apps.chatbot.llm import model_registry

        # Registry constants, independent of whatever .env happens to say.
        for name in (
            "DEFAULT_LIGHT_MODEL",
            "DEFAULT_ANSWER_MODEL",
            "DEFAULT_RESEARCH_MODEL",
            "DEFAULT_ANSWER_FALLBACK_MODEL",
            "HEAVY_RESEARCH_MODEL",
        ):
            with self.subTest(constant=name):
                self.assertNotIn(getattr(model_registry, name), self.RETIRED)

        for tier, model in model_registry.models_from_env().items():
            with self.subTest(tier=tier):
                self.assertNotIn(model, self.RETIRED)

    def test_no_model_id_is_hard_coded_outside_the_registry(self):
        """Tier ids belong in one place — a literal elsewhere outlives its provider."""
        import pathlib
        import re

        root = pathlib.Path(__file__).resolve().parent.parent / "apps" / "chatbot"
        registry = root / "llm" / "model_registry.py"
        # Model ids look like "llama-3.3-70b-versatile" or "openai/gpt-oss-120b".
        pattern = re.compile(
            r"""["'](?:openai/)?(?:gpt-oss|llama|qwen|mixtral)[\w./-]*["']"""
        )

        offenders = []
        for path in root.rglob("*.py"):
            if path == registry or "__pycache__" in path.parts:
                continue
            for lineno, line in enumerate(
                path.read_text(encoding="utf-8").splitlines(), 1
            ):
                code = line.split("#", 1)[0]
                if pattern.search(code):
                    offenders.append(f"{path.relative_to(root)}:{lineno}: {line.strip()}")

        self.assertEqual(
            offenders,
            [],
            "Model ids must come from model_registry, not literals:\n"
            + "\n".join(offenders),
        )
