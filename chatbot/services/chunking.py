"""Sentence-aware chunks using whitespace words as a beginner-friendly token estimate."""
import re
import uuid
from typing import Any

CHUNK_SIZE = 500
CHUNK_OVERLAP = 100

def chunk_pages(pages: list[dict[str, Any]], chunk_size: int = CHUNK_SIZE,
                chunk_overlap: int = CHUNK_OVERLAP, metadata: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    if chunk_size < 1 or chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError("chunk_size must be positive and overlap must be smaller than chunk_size")
    chunks: list[tuple[str, int]] = []
    for page in pages:
        page_number = int(page["page_number"])
        sentences = re.split(r"(?<=[.!?])\s+|\n+", page["text"].strip())
        current: list[str] = []
        for sentence in sentences:
            words = sentence.split()
            if not words:
                continue
            # Long sentences are cut into size-bounded pieces with the same overlap rule.
            if len(words) > chunk_size:
                if current:
                    chunks.append((" ".join(current), page_number))
                    current = []
                step = chunk_size - chunk_overlap
                for start in range(0, len(words), step):
                    chunks.append((" ".join(words[start:start + chunk_size]), page_number))
                continue
            if current and len(current) + len(words) > chunk_size:
                chunks.append((" ".join(current), page_number))
                # Keep up to the requested overlap, but leave room for the next whole sentence.
                keep = min(chunk_overlap, chunk_size - len(words))
                current = current[-keep:] if keep else []
            current.extend(words)
        if current:
            chunks.append((" ".join(current), page_number))
    extra = metadata or {}
    return [{"chunk_id": str(uuid.uuid4()), "text": text, "page_number": page,
             "metadata": dict(extra)} for text, page in chunks if text.strip()]
