"""Semantic search wrapper. Cosine distance becomes similarity = 1 - distance."""
from django.conf import settings
from .embedding import generate_query_embedding
from .vector_store import search
import re

_LEXICAL_STOP_WORDS = {"a", "an", "the", "is", "are", "was", "were", "be", "to", "of", "and",
                       "or", "in", "on", "for", "with", "it", "this", "that", "from", "as",
                       "by", "at", "do", "does", "you", "your", "we", "our", "can", "will",
                       "what", "which", "who", "how", "where", "when", "why", "according",
                       "does", "say", "says", "saved", "document", "brochure", "pdf"}


def _terms(value: str) -> set[str]:
    terms = {word for word in re.findall(r"[a-z0-9]+", value.casefold()) if word not in _LEXICAL_STOP_WORDS}
    return {word[:-1] if len(word) > 4 and word.endswith("s") else word for word in terms}

def retrieve_relevant_chunks(query: str, document_id: str | None, top_k: int = 5,
                             allowed_document_ids: list[str] | None = None,
                             min_similarity: float | None = None) -> list[dict]:
    # Over-fetch so a low-scoring but exact phrase match can rescue cases such
    # as addresses, named alumni, and menu labels in website PDFs.
    hits = search(generate_query_embedding(query), document_id=document_id, top_k=max(top_k, 30),
                  allowed_document_ids=allowed_document_ids)
    threshold = (settings.RETRIEVAL_SIMILARITY_THRESHOLD if min_similarity is None
                 else min_similarity)
    query_terms = _terms(query)
    selected = []
    for hit in hits:
        chunk_terms = _terms(hit["text"])
        lexical_score = len(query_terms & chunk_terms) / len(query_terms) if query_terms else 0.0
        if hit["score"] >= threshold or lexical_score >= 0.20:
            hit["lexical_score"] = round(lexical_score, 3)
            hit["score"] = max(hit["score"], lexical_score)
            selected.append(hit)
    selected.sort(key=lambda hit: (hit["score"], hit["lexical_score"]), reverse=True)
    return selected[:top_k]
