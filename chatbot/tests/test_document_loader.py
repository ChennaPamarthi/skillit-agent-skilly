from pathlib import Path
from tempfile import TemporaryDirectory
from django.test import SimpleTestCase
from chatbot.services.document_loader import load_document
from chatbot.services.text_cleaner import clean_text
from docx import Document as WordDocument
import pymupdf

class DocumentLoaderTests(SimpleTestCase):
    def test_txt_pages_and_metadata(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "sample.txt"
            path.write_text("page one\fpage two", encoding="utf-8")
            data = load_document(path)
        self.assertEqual([p["page_number"] for p in data["pages"]], [1, 2])
        self.assertEqual(data["metadata"]["page_count"], 2)

    def test_empty_document_is_rejected(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "empty.txt"
            path.write_text("  ", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "no readable text"):
                load_document(path)

    def test_normalizes_whitespace(self):
        self.assertEqual(clean_text(" hi  there \r\n\r\n ok "), "hi there\n\nok")



