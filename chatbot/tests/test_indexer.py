from unittest.mock import Mock, patch
from django.test import SimpleTestCase
from chatbot.services.document_indexer import index_document

class IndexerTests(SimpleTestCase):
    def test_indexing_connects_loader_cleaner_chunks_embedder_and_store(self):
        document = Mock(); document.uploaded_file.path = "somewhere"; document.document_id = "doc-1"; document.original_filename = "example.txt"
        extracted = {"pages":[{"page_number":1,"text":"  some text  "}], "metadata":{"filename":"example.txt"}}
        with patch("chatbot.services.document_indexer.load_document", return_value=extracted), \
             patch("chatbot.services.document_indexer.generate_embeddings", return_value=[[0.1]]), \
             patch("chatbot.services.document_indexer.add_chunks") as add:
            count = index_document(document)
        self.assertEqual(count, 1)
        add.assert_called_once()
        self.assertEqual(add.call_args.args[0], "doc-1")
