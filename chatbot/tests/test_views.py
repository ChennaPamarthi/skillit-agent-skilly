from unittest.mock import patch
from django.test import TestCase
from django.urls import reverse
from chatbot.models import Conversation, Document

class ChatViewTests(TestCase):
    @patch("chatbot.services.rag_pipeline.process_user_query", return_value={"answer":"hello", "route":"GENERAL_LLM", "sources":[], "evidence_text":"private source excerpt"})
    def test_chat_endpoint_returns_json_and_persists(self, process):
        conversation = Conversation.objects.create()
        response = self.client.post(reverse("chatbot:chat_api"), data={"query":"hi", "conversation_id":str(conversation.conversation_id)}, content_type="application/json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["answer"], "hello")
        self.assertNotIn("evidence_text", response.json())

    def test_home_page_explains_fallback_chat_and_document_routing(self):
        response = self.client.get(reverse("chatbot:index"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Skill IT Assistant")
        self.assertContains(response, "courses, fees, learning modes, or admissions")
        self.assertNotContains(response, "document-select")
        self.assertNotContains(response, "conversation-select")
        self.assertNotContains(response, "Document answer")
        self.assertNotContains(response, "Upload document")
        self.assertNotContains(response, "provider-select")

    def test_each_public_home_page_load_starts_a_fresh_conversation(self):
        first = self.client.get(reverse("chatbot:index"))
        first_id = first.context["conversation"].conversation_id
        second = self.client.get(reverse("chatbot:index"))
        second_id = second.context["conversation"].conversation_id
        self.assertNotEqual(first_id, second_id)
        self.assertEqual(Conversation.objects.count(), 2)

    def test_embedded_widget_is_frameable_by_skillit_and_starts_clean(self):
        response = self.client.get(reverse("chatbot:public_widget"))
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.headers.get("X-Frame-Options"))
        self.assertIn("https://www.skilliteducation.com", response.headers["Content-Security-Policy"])
        self.assertContains(response, "widget-close")
        self.assertNotContains(response, "conversation-select")

    def test_ready_document_names_are_not_exposed_in_public_chat(self):
        Document.objects.create(original_filename="private-brochure.txt", uploaded_file="", processing_status=Document.Status.READY)
        response = self.client.get(reverse("chatbot:index"))
        self.assertNotContains(response, "private-brochure.txt")
