"""Load the embedding model once; document and query text use the same encoder."""
from functools import lru_cache
from django.conf import settings

@lru_cache(maxsize=1)
def _model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(settings.EMBEDDING_MODEL, device="cpu")

def generate_embeddings(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    try:
        vectors = _model().encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return vectors.tolist()
    except Exception as exc:
        raise RuntimeError(f"Could not create document embeddings: {exc}") from exc

def generate_query_embedding(query: str) -> list[float]:
    if not query.strip():
        raise ValueError("Query cannot be empty")
    return generate_embeddings([query])[0]
