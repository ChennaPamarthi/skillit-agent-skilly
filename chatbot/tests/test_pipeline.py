from unittest.mock import Mock, patch
from django.test import SimpleTestCase, TestCase, override_settings
from chatbot.models import Conversation
from chatbot.services.embedding import generate_embeddings, generate_query_embedding
from chatbot.services.rag_pipeline import (process_user_query, _append_current_confirmation,
                                           _is_course_fee_question)

class EmbeddingTests(SimpleTestCase):
    @patch("chatbot.services.embedding._model")
    def test_generate_and_query_embeddings_share_encoder(self, get_model):
        model = Mock(); model.encode.return_value.tolist.return_value = [[0.1, 0.2]]
        get_model.return_value = model
        self.assertEqual(generate_embeddings(["one"]), [[0.1, 0.2]])
        self.assertEqual(generate_query_embedding("question"), [0.1, 0.2])
        self.assertEqual(model.encode.call_count, 2)

class PipelineTests(TestCase):
    def test_course_fee_question_detector_matches_broad_user_wording(self):
        self.assertTrue(_is_course_fee_question(
            "What courses are provided and what is the fee structure for each one?"
        ))
        self.assertFalse(_is_course_fee_question("What is included in the internship?"))

    @patch("chatbot.services.rag_pipeline.generate_response", return_value="Here are the programme fees.")
    @patch("chatbot.services.rag_pipeline.retrieve_relevant_chunks")
    @patch("chatbot.services.rag_pipeline.get_document_chunks")
    def test_all_courses_fee_question_uses_website_fee_table(self, get_chunks, retrieve, generate):
        from chatbot.models import Document
        filename = "Skill IT Education _ website.pdf"
        table = (
            "Advanced Cyber Security 5 Months Online ₹60,000 Offline ₹65,000; "
            "AI & Machine Learning 7 Months Online ₹70,000 Offline ₹75,000; "
            "Data Science 6 Months Online ₹55,000 Offline ₹60,000; "
            "SOC Analyst 5 Months Online ₹60,000 Offline ₹65,000; "
            "Data Analyst 5 Months Online ₹50,000 Offline ₹55,000."
        )
        source = Document.objects.create(
            original_filename=filename, uploaded_file="", processing_status=Document.Status.READY
        )
        get_chunks.return_value = [{"document_name": filename, "page_number": 2, "text": table}]
        conversation = Conversation.objects.create()
        result = process_user_query(
            "What courses are provided by SkillIT and what is the fee structure for each one?",
            str(conversation.conversation_id), use_all_documents=True,
        )
        self.assertEqual(result["route"], "DOCUMENT_RAG")
        self.assertEqual(result["evidence_text"], table)
        self.assertIn("₹70,000", generate.call_args.args[0][1]["content"])
        self.assertIn("₹55,000", generate.call_args.args[0][1]["content"])
        get_chunks.assert_called_once_with(str(source.document_id), max_chunks=100)
        retrieve.assert_not_called()

    def test_dynamic_details_always_include_an_admissions_confirmation(self):
        answer = _append_current_confirmation("What discount is available?", "The saved page says 25% off.")
        self.assertIn("Please confirm the current details with admissions.", answer)
        already_confirmed = _append_current_confirmation(
            "When does the next batch start?", "It starts in November. Please confirm with admissions."
        )
        self.assertEqual(already_confirmed.count("admissions"), 1)

    @patch("chatbot.services.rag_pipeline.generate_response", return_value="It is Java.")
    @patch("chatbot.services.rag_pipeline.retrieve_relevant_chunks", return_value=[])
    def test_general_query_saved_without_retrieval_context(self, retrieve, generate):
        conversation = Conversation.objects.create()
        result = process_user_query("Who developed Java?", str(conversation.conversation_id))
        self.assertEqual(result["route"], "GENERAL_LLM")
        self.assertEqual(conversation.messages.count(), 2)
        self.assertNotIn("EXCERPTS", generate.call_args.args[0][-1]["content"])

    @patch("chatbot.services.rag_pipeline.generate_response")
    @patch("chatbot.services.rag_pipeline.retrieve_relevant_chunks", return_value=[])
    def test_explicit_missing_document_skips_llm(self, retrieve, generate):
        conversation = Conversation.objects.create()
        result = process_user_query("What does my document say about X?", str(conversation.conversation_id), "doc-id")
        self.assertEqual(result["route"], "DOCUMENT_NOT_FOUND")
        generate.assert_not_called()


    @patch("chatbot.services.rag_pipeline.generate_response", return_value="The document explains inheritance.")
    @patch("chatbot.services.rag_pipeline.retrieve_relevant_chunks")
    def test_document_question_retrieves_context_and_returns_source_metadata(self, retrieve, generate):
        retrieve.return_value = [{"document_name":"guide.pdf", "page_number":4, "score":0.81, "text":"Inheritance lets classes reuse behavior."}]
        from chatbot.models import Document
        conversation = Conversation.objects.create()
        document = Document.objects.create(original_filename="guide.pdf", uploaded_file="", processing_status=Document.Status.READY)
        result = process_user_query("What does my document say about inheritance?", str(conversation.conversation_id), str(document.document_id))
        self.assertEqual(result["route"], "DOCUMENT_RAG")
        self.assertEqual(result["sources"][0]["page_number"], 4)
        self.assertIn("Inheritance lets classes", generate.call_args.args[0][1]["content"])

    @patch("chatbot.services.rag_pipeline.generate_response", return_value="Java was created by James Gosling.")
    @patch("chatbot.services.rag_pipeline.retrieve_relevant_chunks")
    def test_clear_general_query_skips_selected_document_search(self, retrieve, generate):
        conversation = Conversation.objects.create()
        result = process_user_query("Who developed Java?", str(conversation.conversation_id), "doc-1")
        self.assertEqual(result["route"], "GENERAL_LLM")
        retrieve.assert_not_called()

    @patch("chatbot.services.rag_pipeline.generate_response")
    @patch("chatbot.services.rag_pipeline.retrieve_relevant_chunks", return_value=[])
    @patch("chatbot.services.rag_pipeline.get_document_chunks", return_value=[])
    def test_source_tagged_evaluation_never_falls_back_to_general_llm(self, get_all, retrieve, generate):
        from chatbot.models import Document
        document = Document.objects.create(original_filename="guide.pdf", uploaded_file="", processing_status=Document.Status.READY)
        conversation = Conversation.objects.create()
        result = process_user_query("Who developed Java?", str(conversation.conversation_id),
                                    str(document.document_id), force_document_grounding=True)
        self.assertEqual(result["route"], "DOCUMENT_NOT_FOUND")
        get_all.assert_called_once()
        retrieve.assert_not_called()
        generate.assert_not_called()

    @patch("chatbot.services.rag_pipeline.generate_response", return_value="The report is an internship report about testing.")
    @patch("chatbot.services.rag_pipeline.retrieve_relevant_chunks")
    @patch("chatbot.services.rag_pipeline.get_document_chunks")
    def test_named_document_overview_uses_all_chunks_and_auto_resolves_one_ready_doc(self, get_all, retrieve, generate):
        from chatbot.models import Document
        Document.objects.create(original_filename="228w1a1246intern_report.docx", uploaded_file="", processing_status=Document.Status.READY)
        get_all.return_value = [{"document_name":"228w1a1246intern_report.docx", "page_number":1, "chunk_index":0, "text":"Internship report content."}]
        conversation = Conversation.objects.create()
        query = "i want about the 228w1a1246intern doument can you give about whet it repersenting"
        result = process_user_query(query, str(conversation.conversation_id))
        self.assertEqual(result["route"], "DOCUMENT_RAG")
        self.assertEqual(result["sources"][0]["document_name"], "228w1a1246intern_report.docx")
        retrieve.assert_not_called()
        get_all.assert_called_once()
        self.assertIn("Internship report content.", generate.call_args.args[0][1]["content"])

