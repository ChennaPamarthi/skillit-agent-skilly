"""Extract, normalize, chunk, embed, then persist one document's text."""
from .chunking import chunk_pages
from .document_loader import load_document
from .embedding import generate_embeddings
from .text_cleaner import clean_text
from .vector_store import add_chunks

def index_document(document) -> int:
    extracted = load_document(document.uploaded_file.path)
    pages = [{**page, "text": clean_text(page["text"])} for page in extracted["pages"]]
    chunks = chunk_pages(pages, metadata=extracted["metadata"])
    vectors = generate_embeddings([chunk["text"] for chunk in chunks])
    add_chunks(str(document.document_id), document.original_filename, chunks, vectors)
    return len(chunks)
