"""Extract text from PDF, DOCX, and TXT files while retaining page labels."""
from pathlib import Path
from typing import Any

def load_document(file_path: str | Path) -> dict[str, Any]:
    path = Path(file_path)
    suffix = path.suffix.lower()
    pages: list[dict[str, Any]] = []
    if suffix == ".pdf":
        import fitz
        with fitz.open(path) as pdf:
            image_pages = 0
            for number, page in enumerate(pdf, start=1):
                text = page.get_text("text")
                if not text.strip() and page.get_images():
                    image_pages += 1
                pages.append({"page_number": number, "text": text})
    elif suffix == ".docx":
        from docx import Document as WordDocument
        doc = WordDocument(path)
        text_parts = [paragraph.text for paragraph in doc.paragraphs if paragraph.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    text_parts.append(row_text)
        # Word pages depend on rendering and cannot be recovered reliably with python-docx.
        pages = [{"page_number": 1, "text": "\n".join(text_parts)}]
    elif suffix == ".txt":
        text = path.read_text(encoding="utf-8-sig", errors="replace")
        pages = [{"page_number": n, "text": part} for n, part in enumerate(text.split("\f"), start=1)]
    else:
        raise ValueError("Unsupported document type. Use PDF, DOCX, or TXT.")
    if not any(page["text"].strip() for page in pages):
        if suffix == ".pdf" and image_pages:
            raise ValueError(
                "This PDF appears to be scanned or image-only, so no text could be extracted. "
                "Upload a searchable/OCR-processed PDF or a DOCX/TXT version."
            )
        raise ValueError("This document contains no readable text.")
    return {"text": "\n".join(page["text"] for page in pages), "pages": pages,
            "metadata": {"filename": path.name, "file_type": suffix[1:], "page_count": len(pages)}}

