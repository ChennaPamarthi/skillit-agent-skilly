from django.test import SimpleTestCase
from chatbot.services.vector_store import add_chunks, delete_document, search
from unittest.mock import patch

class VectorStoreTests(SimpleTestCase):
    def test_add_search_and_delete_keep_metadata_and_similarity(self):
        class Collection:
            count_value = 0
            rows = []
            def count(self): return len(self.rows)
            def delete(self, where): self.rows = [r for r in self.rows if r["metadata"]["document_id"] != where["document_id"]]
            def add(self, ids, documents, embeddings, metadatas):
                self.rows += [{"id": i, "text": t, "vector": e, "metadata": m} for i,t,e,m in zip(ids,documents,embeddings,metadatas)]
            def query(self, query_embeddings, n_results, where, include):
                rows = [r for r in self.rows if where is None or r["metadata"]["document_id"] == where["document_id"]][:n_results]
                return {"documents":[[r["text"] for r in rows]], "metadatas":[[r["metadata"] for r in rows]], "distances":[[0.2 for r in rows]]}
        collection = Collection()
        with patch("chatbot.services.vector_store._collection", return_value=collection):
            chunk = {"chunk_id":"c1", "text":"source text", "page_number":3}
            add_chunks("d1", "paper.pdf", [chunk], [[0.1,0.2]])
            hit = search([0.1,0.2], "d1")[0]
            self.assertEqual(hit["document_name"], "paper.pdf")
            self.assertEqual(hit["page_number"], 3)
            self.assertAlmostEqual(hit["score"], 0.8)
            delete_document("d1")
            self.assertEqual(search([0.1,0.2], "d1"), [])

from pathlib import Path
from tempfile import TemporaryDirectory
from django.test import override_settings
from chatbot.services import vector_store

class PersistentVectorStoreTests(SimpleTestCase):
    def test_vectors_survive_reopening_collection(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            with override_settings(CHROMA_PERSIST_PATH=Path(folder)):
                vector_store._collection.cache_clear()
                try:
                    chunk = {"chunk_id":"persist-1", "text":"stored words", "page_number":1, "metadata":{"file_type":"txt"}}
                    vector_store.add_chunks("persist-doc", "persist.txt", [chunk], [[1.0, 0.0]])
                    vector_store._collection.cache_clear()
                    hits = vector_store.search([1.0, 0.0], "persist-doc")
                    self.assertEqual(hits[0]["text"], "stored words")
                    vector_store.delete_document("persist-doc")
                finally:
                    vector_store._collection.cache_clear()


