from django.test import SimpleTestCase
from django.urls import resolve

from apps.authentication.apps import AuthenticationConfig
from apps.chatbot.apps import ChatbotConfig


class ProjectStructureTests(SimpleTestCase):
    def test_refactored_app_configs_keep_original_labels(self):
        self.assertEqual(AuthenticationConfig.name, "apps.authentication")
        self.assertEqual(AuthenticationConfig.label, "authentication")
        self.assertEqual(ChatbotConfig.name, "apps.chatbot")
        self.assertEqual(ChatbotConfig.label, "chatbot")

    def test_refactored_routes_resolve_through_new_config_package(self):
        self.assertEqual(resolve("/auth/register/").url_name, "register")
        self.assertEqual(resolve("/api/chatbot/conversations/").url_name, "conversation_list")
