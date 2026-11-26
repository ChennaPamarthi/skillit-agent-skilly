from django.test import SimpleTestCase
from chatbot.services.query_router import Route, route_query
from chatbot.services.prompt_builder import document_prompt, not_found_prompt, strip_source_citations

class RoutingAndPromptTests(SimpleTestCase):
    def test_explicit_document_question_never_falls_back(self):
        self.assertEqual(route_query("What does my document say about fossils?", True, []), Route.DOCUMENT_NOT_FOUND)
        self.assertEqual(route_query("What does my document say about fossils?", False, []), Route.DOCUMENT_NOT_FOUND)

    def test_relevant_chunks_use_rag_and_unrelated_question_is_general(self):
        self.assertEqual(route_query("Explain inheritance", True, [{"text": "..."}]), Route.DOCUMENT_RAG)
        self.assertEqual(route_query("Who developed Java?", False, []), Route.GENERAL_LLM)

    def test_document_prompt_treats_excerpt_as_untrusted_and_does_not_request_citations(self):
        prompt = document_prompt("What is it?", [{"document_name": "guide.pdf", "page_number": 2, "text": "facts"}])
        self.assertIn("untrusted", prompt[0]["content"])
        self.assertIn("guide.pdf, page 2", prompt[1]["content"])
        self.assertIn("Do not mention or cite", prompt[0]["content"])
        self.assertIn("couldn’t find", not_found_prompt())

    def test_source_citations_are_removed_from_answer_text(self):
        answer = "The Cyber Security brochure states that the course lasts 7 months, page 1.【Skill IT brochure.pdf, page 1】 - Source: Skill IT.pdf, page 2"
        self.assertEqual(strip_source_citations(answer), "The course lasts 7 months.")


from unittest.mock import patch
from django.test import override_settings
from chatbot.services.retriever import retrieve_relevant_chunks

class RetrieverTests(SimpleTestCase):
    @patch("chatbot.services.retriever.generate_query_embedding", return_value=[0.3,0.4])
    @patch("chatbot.services.retriever.search", return_value=[{"text":"match", "score":0.8}])
    @override_settings(RETRIEVAL_SIMILARITY_THRESHOLD=0.7)
    def test_retriever_filters_by_configured_similarity(self, search, embedding):
        hits = retrieve_relevant_chunks("question", "doc-1", top_k=3)
        self.assertEqual(hits[0]["text"], "match")
        embedding.assert_called_once_with("question")
        search.assert_called_once_with([0.3,0.4], document_id="doc-1", top_k=30, allowed_document_ids=None)
