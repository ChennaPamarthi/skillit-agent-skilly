from django.test import SimpleTestCase
from chatbot.services.chunking import chunk_pages

class ChunkingTests(SimpleTestCase):
    def test_overlap_page_and_unique_ids(self):
        words = [f"word{i}." for i in range(12)]
        chunks = chunk_pages([{"page_number": 4, "text": " ".join(words)}], chunk_size=5, chunk_overlap=2, metadata={"filename": "a.txt"})
        self.assertEqual(chunks[0]["text"].split()[-2:], chunks[1]["text"].split()[:2])
        self.assertEqual(chunks[0]["page_number"], 4)
        self.assertEqual(chunks[0]["metadata"]["filename"], "a.txt")
        self.assertEqual(len({c["chunk_id"] for c in chunks}), len(chunks))
        self.assertTrue(all(len(c["text"].split()) <= 5 for c in chunks))

    def test_invalid_overlap_rejected(self):
        with self.assertRaises(ValueError):
            chunk_pages([], chunk_size=5, chunk_overlap=5)
