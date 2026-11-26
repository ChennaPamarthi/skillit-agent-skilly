"""Persistent ChromaDB storage for chunk text, vectors, and source metadata."""
from functools import lru_cache
from django.conf import settings

@lru_cache(maxsize=1)
def _collection():
    import chromadb
    client = chromadb.PersistentClient(path=str(settings.CHROMA_PERSIST_PATH))
    return client.get_or_create_collection("document_chunks", metadata={"hnsw:space": "cosine"})

def add_chunks(document_id: str, document_name: str, chunks: list[dict], embeddings: list[list[float]]) -> None:
    if len(chunks) != len(embeddings):
        raise ValueError("Every chunk must have exactly one embedding")
    if not chunks:
        raise ValueError("No readable text chunks were created")
    collection = _collection()
    delete_document(document_id)
    collection.add(ids=[c["chunk_id"] for c in chunks], documents=[c["text"] for c in chunks],
        embeddings=embeddings, metadatas=[{"document_id": document_id, "document_name": document_name,
        "page_number": int(c["page_number"]), "chunk_id": c["chunk_id"], "chunk_index": index,
        "file_type": str(c.get("metadata", {}).get("file_type", "")),
        "page_count": int(c.get("metadata", {}).get("page_count", 1))} for index, c in enumerate(chunks)])

def search(embedding: list[float], document_id: str | None = None, top_k: int = 5,
           allowed_document_ids: list[str] | None = None) -> list[dict]:
    collection = _collection()
    if collection.count() == 0:
        return []
    where = {"document_id": document_id} if document_id else None
    if allowed_document_ids is not None:
        if not allowed_document_ids:
            return []
        where = {"document_id": {"$in": allowed_document_ids}}
    data = collection.query(query_embeddings=[embedding], n_results=min(top_k, collection.count()), where=where,
                            include=["documents", "metadatas", "distances"])
    hits = []
    for text, meta, distance in zip(data["documents"][0], data["metadatas"][0], data["distances"][0]):
        hits.append({"text": text, **meta, "distance": float(distance),
                     "score": max(0.0, min(1.0, 1.0 - float(distance)))})
    return hits

def get_document_chunks(document_id: str, max_chunks: int = 20) -> list[dict]:
    """Return an ordered, bounded set of chunks for whole-document overview questions."""
    collection = _collection()
    data = collection.get(where={"document_id": document_id}, include=["documents", "metadatas"])
    rows = [{"text": text, **metadata} for text, metadata in zip(data["documents"] or [], data["metadatas"] or [])]
    rows.sort(key=lambda row: (int(row.get("page_number", 0)), int(row.get("chunk_index", 0)), row.get("chunk_id", "")))
    return rows[:max_chunks]

def delete_document(document_id: str) -> None:
    _collection().delete(where={"document_id": document_id})
