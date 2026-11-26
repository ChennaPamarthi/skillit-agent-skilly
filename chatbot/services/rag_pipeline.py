"""Connect document lookup, retrieval, routing, Groq prompts, and saved history."""
import re
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from ..models import ChatMessage, Conversation, Document
from . import prompt_builder
from .conversation_memory import get_history
from .query_router import (Route, is_document_overview_question,
                           is_explicit_document_question, route_query, should_retrieve_document)
from .retriever import retrieve_relevant_chunks
from .vector_store import get_document_chunks
from .llm_manager import generate_response

def _resolve_document(query: str, requested_id: str | None) -> Document | None:
    if requested_id:
        try:
            return Document.objects.filter(document_id=requested_id, processing_status=Document.Status.READY).first()
        except (ValidationError, ValueError):
            return None
    ready = list(Document.objects.filter(processing_status=Document.Status.READY))
    query_key = re.sub(r"[^a-z0-9]", "", query.lower())
    named_matches = []
    for document in ready:
        stem = re.sub(r"[^a-z0-9]", "", document.original_filename.rsplit(".", 1)[0].lower())
        if len(stem) >= 6 and stem in query_key:
            named_matches.append(document)
    if len(named_matches) == 1:
        return named_matches[0]
    if len(ready) == 1 and (is_explicit_document_question(query) or is_document_overview_question(query)):
        return ready[0]
    return None


def _needs_current_confirmation(query: str) -> bool:
    q = query.casefold()
    return any(term in q for term in (
        "discount", "offer", "promotion", "batch", "fee", "fees",
        "placement assistance", "interview opportunities", "hiring partner",
    ))


def _append_current_confirmation(query: str, answer: str) -> str:
    if not _needs_current_confirmation(query):
        return answer
    if any(term in answer.casefold() for term in (
        "confirm", "check with admissions", "contact admissions", "ask admissions", "verify",
    )):
        return answer
    return answer.rstrip() + " Please confirm the current details with admissions."


def _is_course_fee_question(query: str) -> bool:
    q = query.casefold()
    asks_about_courses = re.search(r"\b(?:course|courses|program|programs|programme|programmes)\b", q)
    asks_about_fees = re.search(r"\b(?:fee|fees|cost|costs|price|pricing|tuition)\b", q)
    return bool(asks_about_courses and asks_about_fees)


def _website_fee_table_chunks(ready_document_ids: list[str]) -> list[dict]:
    """Prefer the website's consolidated course-fee table over similar brochure passages."""
    website_documents = Document.objects.filter(
        document_id__in=ready_document_ids,
        processing_status=Document.Status.READY,
        original_filename__icontains="website",
    )
    for source in website_documents:
        chunks = get_document_chunks(str(source.document_id), max_chunks=100)
        for chunk in chunks:
            text = chunk.get("text", "")
            lower_text = text.casefold()
            prices = re.findall(r"(?:₹|rs\.?\s*)\s*[\d,]+", text, flags=re.IGNORECASE)
            if "online" in lower_text and "offline" in lower_text and len(prices) >= 4:
                return [chunk]
    return []

def process_user_query(query: str, conversation_id: str, document_id: str | None = None,
                       use_all_documents: bool = False, force_document_grounding: bool = False) -> dict:
    query = query.strip()
    if not query or len(query) > 8000:
        raise ValueError("Enter a question up to 8,000 characters long.")
    conversation = Conversation.objects.get(conversation_id=conversation_id)
    history = get_history(conversation, settings.CONVERSATION_HISTORY_LIMIT)
    document = None if use_all_documents else _resolve_document(query, document_id)
    selected_id = str(document.document_id) if document else None
    document_name = document.original_filename if document else None
    ready_document_ids = (list(Document.objects.filter(processing_status=Document.Status.READY)
                               .values_list("document_id", flat=True)) if use_all_documents else None)
    ready_document_ids = [str(identifier) for identifier in ready_document_ids] if ready_document_ids is not None else None
    knowledge_available = bool(ready_document_ids) if use_all_documents else bool(document)

    chunks = []
    if use_all_documents and knowledge_available:
        # Broad course-and-fee questions need the website's consolidated table;
        # semantic top-k across all brochures can otherwise return course names
        # from brochures while missing the online/offline fee rows.
        if _is_course_fee_question(query):
            chunks = _website_fee_table_chunks(ready_document_ids)
        if not chunks:
            # Public chat searches across the admin-managed brochure library automatically.
            chunks = retrieve_relevant_chunks(
                query, None, top_k=10, allowed_document_ids=ready_document_ids,
                min_similarity=settings.RETRIEVAL_GROUNDED_FALLBACK_THRESHOLD,
            )
    elif document and is_document_overview_question(query, document_name):
        # A request for a summary is about the complete report, not one approximate nearest chunk.
        chunks = get_document_chunks(selected_id, max_chunks=20)
    elif document and force_document_grounding:
        # A source-tagged regression case must not fall through to an ungrounded general answer.
        # Small PDFs fit safely as full context; longer brochures use targeted retrieval.
        source_chunks = get_document_chunks(selected_id, max_chunks=20)
        chunks = (source_chunks if len(source_chunks) < 20 else
                  retrieve_relevant_chunks(query, selected_id, top_k=10,
                                           min_similarity=settings.RETRIEVAL_GROUNDED_FALLBACK_THRESHOLD))
    elif document and (force_document_grounding or should_retrieve_document(query, True, document_name)):
        chunks = retrieve_relevant_chunks(
            query, selected_id, top_k=10,
            min_similarity=(settings.RETRIEVAL_GROUNDED_FALLBACK_THRESHOLD if force_document_grounding
                            else settings.RETRIEVAL_SIMILARITY_THRESHOLD),
        )

    if use_all_documents or (force_document_grounding and document):
        route = Route.DOCUMENT_RAG if chunks else Route.DOCUMENT_NOT_FOUND
    else:
        route = route_query(query, knowledge_available, chunks, document_name=document_name)
    sources = []
    if (use_all_documents or (force_document_grounding and document)) and not chunks:
        answer = "I couldn't find that information in the available details. Please contact admissions to confirm."
        route = Route.DOCUMENT_NOT_FOUND
    elif route == Route.DOCUMENT_NOT_FOUND:
        answer = prompt_builder.not_found_prompt()
    elif route == Route.CLARIFY:
        answer = "Would you like me to answer from an uploaded document, or give a general explanation?"
    else:
        if route == Route.DOCUMENT_RAG:
            mixed_request = any(phrase in query.lower() for phrase in ("in general", "beyond the document", "compare with", "general explanation"))
            messages = (prompt_builder.mixed_prompt(query, chunks, history) if mixed_request
                        else prompt_builder.document_prompt(query, chunks, history))
            sources = [{"document_name": chunk["document_name"], "page_number": chunk["page_number"],
                        **({"score": round(chunk["score"], 3)} if chunk.get("score") is not None else {})}
                       for chunk in chunks]
        else:
            messages = prompt_builder.general_prompt(query, history)
        answer = prompt_builder.strip_source_citations(generate_response(messages))
        answer = _append_current_confirmation(query, answer)
    with transaction.atomic():
        ChatMessage.objects.create(conversation=conversation, role="user", message=query, route_type=route.value)
        ChatMessage.objects.create(conversation=conversation, role="assistant", message=answer, route_type=route.value)
        if conversation.title == "New conversation":
            conversation.title = query[:80]
        conversation.save(update_fields=["title", "updated_at"])
    return {"answer": answer, "route": route.value, "sources": sources,
            "evidence_text": "\n\n".join(chunk.get("text", "") for chunk in chunks),
            "conversation_id": str(conversation.conversation_id)}


