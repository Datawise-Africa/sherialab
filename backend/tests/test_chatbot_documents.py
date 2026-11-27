"""
Chat document uploads: where the originals are stored, and how long the
chatbot remembers them (the whole conversation, never a different one).
"""

import hashlib
import shutil
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings
from rest_framework.test import APIClient

from apps.chatbot import storage as chat_storage
from apps.chatbot.agents.planner import plan_legal_task
from apps.chatbot.agents.state import has_fresh_documents
from apps.chatbot.memory.documents import documents_for_turn
from apps.chatbot.models import Conversation, ConversationDocument, Message
from apps.chatbot.prompts import triage_prompt


User = get_user_model()
ANON_ID = "anonymous-device-one"


class ChatDocumentMemoryTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        cache.clear()
        self.private_root = tempfile.mkdtemp()
        settings_override = override_settings(PRIVATE_MEDIA_ROOT=Path(self.private_root))
        settings_override.enable()
        self.addCleanup(settings_override.disable)
        self.addCleanup(shutil.rmtree, self.private_root, ignore_errors=True)

        self.captured = []

        def fake_stream(query, conversation_id, **kwargs):
            self.captured.append(kwargs)
            yield {"type": "done", "result": {"response": "Done.", "sources": []}}

        patcher = patch("apps.chatbot.agents.runtime.get_chatbot")
        patcher.start().return_value = SimpleNamespace(stream_query=fake_stream)
        self.addCleanup(patcher.stop)

        self.user = User.objects.create_user(email="advocate@example.com", password="strongpass123")
        self.client.force_authenticate(user=self.user)

    def _conversation(self):
        return Conversation.objects.create(user=self.user, title="New Conversation")

    def _post(self, conversation, query, attachment=None, **headers):
        data = {"query": query}
        if attachment:
            data["attachments"] = attachment
        return self.client.post(
            f"/api/chatbot/conversations/{conversation.id}/messages/",
            data,
            format="multipart",
            **headers,
        )

    def _send(self, conversation, query, attachment=None):
        response = self._post(conversation, query, attachment)
        self.assertEqual(response.status_code, 200)
        b"".join(response.streaming_content)
        return self.captured[-1]["documents"]

    def test_anonymous_visitors_must_sign_in_to_upload(self):
        self.client.force_authenticate(user=None)
        conversation = Conversation.objects.create(
            title="New Conversation",
            anonymous_id_hash=hashlib.sha256(ANON_ID.encode()).hexdigest(),
        )

        response = self._post(
            conversation,
            "Summarise this.",
            SimpleUploadedFile("lease.txt", b"The tenant shall pay rent monthly."),
            HTTP_X_ANON_ID=ANON_ID,
        )

        self.assertEqual(response.status_code, 401)
        self.assertFalse(ConversationDocument.objects.exists())
        self.assertFalse(Message.objects.filter(conversation=conversation).exists())
        self.assertEqual(self.captured, [])

    def test_upload_stores_original_privately_and_keeps_text(self):
        conversation = self._conversation()
        self._send(
            conversation,
            "Summarise this.",
            SimpleUploadedFile("lease.txt", b"The tenant shall pay rent monthly."),
        )

        record = ConversationDocument.objects.get(conversation=conversation)
        self.assertEqual(record.name, "lease.txt")
        self.assertEqual(record.message.content, "Summarise this.")
        self.assertIn("pay rent monthly", record.extracted_text)
        self.assertTrue(record.file.name.startswith(f"chat_documents/{conversation.id}/"))
        self.assertTrue(record.file.path.startswith(self.private_root))
        with record.file.open("rb") as stored:
            self.assertEqual(stored.read(), b"The tenant shall pay rent monthly.")

    def test_document_stays_for_later_turns_of_the_same_conversation(self):
        conversation = self._conversation()
        first = self._send(
            conversation,
            "Summarise this.",
            SimpleUploadedFile("lease.txt", b"The tenant shall pay rent monthly."),
        )
        later = self._send(conversation, "When is rent due?")

        self.assertTrue(first[0]["attached_this_turn"])
        self.assertEqual(later[0]["name"], "lease.txt")
        self.assertIn("pay rent monthly", later[0]["text"])
        self.assertFalse(later[0]["attached_this_turn"])

    def test_new_conversation_starts_without_documents(self):
        self._send(
            self._conversation(),
            "Summarise this.",
            SimpleUploadedFile("lease.txt", b"The tenant shall pay rent monthly."),
        )
        self.assertEqual(self._send(self._conversation(), "When is rent due?"), [])

    def test_storage_failure_keeps_the_text_and_the_answer(self):
        conversation = self._conversation()
        with patch(
            "django.db.models.fields.files.FieldFile.save",
            side_effect=OSError("bucket unreachable"),
        ):
            documents = self._send(
                conversation,
                "Summarise this.",
                SimpleUploadedFile("lease.txt", b"The tenant shall pay rent monthly."),
            )

        self.assertIn("pay rent monthly", documents[0]["text"])
        record = ConversationDocument.objects.get(conversation=conversation)
        self.assertFalse(record.file)

    @override_settings(CHAT_DOCUMENT_CONTEXT_CHARS=10)
    def test_context_budget_keeps_the_newest_documents(self):
        conversation = self._conversation()
        message = Message.objects.create(conversation=conversation, role="user", content="q")
        ConversationDocument.objects.create(
            conversation=conversation, message=message, name="old.txt", extracted_text="old-old-old"
        )
        ConversationDocument.objects.create(
            conversation=conversation, message=message, name="new.txt", extracted_text="new-new"
        )

        documents = documents_for_turn(conversation)

        self.assertEqual([doc["name"] for doc in documents], ["old.txt", "new.txt"])
        self.assertEqual(documents[1]["text"], "new-new")
        self.assertEqual(documents[0]["text"], "old")
        self.assertEqual(sum(doc["characters"] for doc in documents), 10)

    def test_deleting_the_conversation_deletes_stored_files(self):
        conversation = self._conversation()
        self._send(
            conversation,
            "Summarise this.",
            SimpleUploadedFile("lease.txt", b"The tenant shall pay rent monthly."),
        )
        path = Path(ConversationDocument.objects.get(conversation=conversation).file.path)
        self.assertTrue(path.exists())

        conversation.delete()

        self.assertFalse(path.exists())


class ChatDocumentStorageSelectionTests(SimpleTestCase):
    def tearDown(self):
        chat_storage._s3_storage = None

    @override_settings(CHAT_DOCUMENTS_S3_BUCKET="")
    def test_local_disk_without_a_bucket(self):
        from apps.marketplace.storage import private_media_storage

        self.assertIs(chat_storage.get_chat_document_storage(), private_media_storage)

    @override_settings(
        CHAT_DOCUMENTS_S3_BUCKET="sheria-chat-documents",
        CHAT_DOCUMENTS_S3_REGION="fra1",
        CHAT_DOCUMENTS_S3_ENDPOINT_URL="https://fra1.digitaloceanspaces.com",
    )
    def test_private_s3_when_a_bucket_is_configured(self):
        from storages.backends.s3 import S3Storage

        backend = chat_storage.get_chat_document_storage()

        self.assertIsInstance(backend, S3Storage)
        self.assertEqual(backend.bucket_name, "sheria-chat-documents")
        self.assertEqual(backend.endpoint_url, "https://fra1.digitaloceanspaces.com")

    @override_settings(
        CHAT_DOCUMENTS_S3_BUCKET="dev-sheria-africa",
        CHAT_DOCUMENTS_S3_REGION="eu-north-1",
        CHAT_DOCUMENTS_S3_ENDPOINT_URL="",
    )
    def test_aws_uses_the_regional_endpoint_so_signed_urls_work(self):
        backend = chat_storage.get_chat_document_storage()

        self.assertEqual(backend.endpoint_url, "https://s3.eu-north-1.amazonaws.com")
        self.assertEqual(backend.signature_version, "s3v4")
        self.assertIsNone(backend.default_acl)
        self.assertTrue(backend.querystring_auth)


class CarriedDocumentRoutingTests(SimpleTestCase):
    def test_only_this_turns_upload_counts_as_fresh(self):
        self.assertTrue(has_fresh_documents([{"name": "a", "attached_this_turn": True}]))
        self.assertFalse(has_fresh_documents([{"name": "a", "attached_this_turn": False}]))
        self.assertTrue(has_fresh_documents([{"name": "a"}]))
        self.assertFalse(has_fresh_documents([]))

    def test_carried_documents_do_not_trigger_a_planning_call(self):
        def fail(_):
            raise AssertionError("planner model should not be called")

        llm = SimpleNamespace(invoke=fail)
        bot = SimpleNamespace(planning_llm=llm, planning_fallback_llm=llm)
        plan_legal_task(
            bot,
            "What is the minimum wage?",
            {"task_type": "legal_information"},
            [{"name": "lease.txt", "text": "rent", "attached_this_turn": False}],
        )

    def test_triage_sees_document_names_but_not_their_text(self):
        prompt = triage_prompt("What does clause 4 say?", "", ["lease.txt"])
        self.assertIn("- lease.txt", prompt)
        self.assertNotIn("[[DOCUMENTS]]", triage_prompt("hi"))
