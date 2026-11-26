"""Route from explicit intent plus retrieval confidence, not keywords alone."""
from enum import Enum
import re

class Route(str, Enum):
    DOCUMENT_RAG = "DOCUMENT_RAG"
    GENERAL_LLM = "GENERAL_LLM"
    DOCUMENT_NOT_FOUND = "DOCUMENT_NOT_FOUND"
    CLARIFY = "CLARIFY"

_EXPLICIT = ("my document", "my pdf", "my file", "uploaded document", "according to the document",
             "in the document", "from the document", "what does my document say", "what does the document say",
             "this document", "about the document", "about this document", "about the uploaded file",
             "about the pdf", "summarize my", "summarize the document", "summary of my document",
             "chapter ")
_CLEAR_GENERAL = ("who developed ", "who created ", "who invented ", "capital of ")
_UNCERTAIN = ("explain this", "what about it", "tell me more")
_OVERVIEW = ("give about", "want about", "tell me about", "overview", "summarize", "summary of",
             "what is this document about", "represent", "describe the whole document")

def is_explicit_document_question(query: str, document_name: str | None = None) -> bool:
    q = query.lower()
    if any(phrase in q for phrase in _EXPLICIT):
        return True
    if document_name:
        stem = re.sub(r"[^a-z0-9]", "", document_name.rsplit(".", 1)[0].lower())
        normalized_query = re.sub(r"[^a-z0-9]", "", q)
        if len(stem) >= 6 and stem in normalized_query:
            return True
    return False

def is_document_overview_question(query: str, document_name: str | None = None) -> bool:
    q = query.lower()
    overview_intent = any(phrase in q for phrase in _OVERVIEW)
    if not overview_intent:
        return False
    return is_explicit_document_question(query, document_name) or "about" in q or bool(document_name and re.sub(r"[^a-z0-9]", "", document_name.rsplit(".", 1)[0].lower()) in re.sub(r"[^a-z0-9]", "", q))

def is_clear_general_question(query: str) -> bool:
    q = query.lower().strip()
    return any(q.startswith(phrase) for phrase in _CLEAR_GENERAL)

def should_retrieve_document(query: str, document_selected: bool, document_name: str | None = None) -> bool:
    if not document_selected:
        return False
    if is_explicit_document_question(query, document_name):
        return True
    return not is_clear_general_question(query)

def route_query(query: str, document_selected: bool, relevant_chunks: list[dict] | None = None,
                document_name: str | None = None) -> Route:
    explicit = is_explicit_document_question(query, document_name)
    overview = is_document_overview_question(query, document_name)
    if (explicit or overview) and not document_selected:
        return Route.DOCUMENT_NOT_FOUND
    if is_clear_general_question(query) and not explicit:
        return Route.GENERAL_LLM
    if relevant_chunks:
        return Route.DOCUMENT_RAG
    if explicit or overview:
        return Route.DOCUMENT_NOT_FOUND
    if any(phrase in query.lower() for phrase in _UNCERTAIN):
        return Route.CLARIFY
    return Route.GENERAL_LLM
