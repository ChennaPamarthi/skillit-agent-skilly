"""Import and index supported files from a publicly shared Google Drive folder."""
from __future__ import annotations

import hashlib
import os
import tempfile
from pathlib import Path

from django.conf import settings
from django.core.files.base import ContentFile

from ..models import Document
from .document_indexer import index_document
from .vector_store import delete_document as delete_vectors

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}
MAX_FOLDER_FILES = 100
MAX_FOLDER_BYTES = 500 * 1024 * 1024


def sync_public_drive_folder(folder_url: str) -> dict:
    """Add/update supported brochures; leave removed Drive items for admin review/deletion."""
    try:
        import gdown
    except ImportError as exc:
        raise RuntimeError("Google Drive sync requires gdown. Install the updated requirements.txt first.") from exc

    results = {"added": 0, "updated": 0, "unchanged": 0, "failed": 0, "errors": []}
    with tempfile.TemporaryDirectory(prefix="skillit-drive-") as work_dir:
        try:
            entries = gdown.download_folder(
                url=folder_url,
                output=work_dir,
                quiet=True,
                use_cookies=False,
                skip_download=True,
            )
        except Exception as exc:
            raise RuntimeError(
                "Could not read the Drive folder. For this sync mode, set the folder sharing to "
                "'Anyone with the link can view' and paste a folder URL."
            ) from exc

        entries = [entry for entry in entries if Path(str(entry.path).replace("\\", "/")).suffix.lower() in ALLOWED_EXTENSIONS]
        if not entries:
            raise RuntimeError("No PDF, DOCX, or TXT files were found in that Drive folder.")
        if len(entries) > MAX_FOLDER_FILES:
            raise RuntimeError(f"The folder has {len(entries)} supported files; the sync limit is {MAX_FOLDER_FILES}.")

        total_bytes = 0
        for entry in entries:
            display_name = Path(str(entry.path).replace("\\", "/")).name
            extension = Path(display_name).suffix.lower()
            temp_file = Path(work_dir) / f"{entry.id}{extension}"
            try:
                downloaded = gdown.download(
                    id=entry.id,
                    output=str(temp_file),
                    quiet=True,
                    use_cookies=False,
                )
                if not downloaded or not temp_file.is_file():
                    raise RuntimeError("Google Drive did not return a downloadable file.")
                size = temp_file.stat().st_size
                if size == 0:
                    raise RuntimeError("The downloaded file is empty.")
                if size > settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
                    raise RuntimeError(f"File exceeds the {settings.MAX_UPLOAD_SIZE_MB} MB per-file limit.")
                if total_bytes + size > MAX_FOLDER_BYTES:
                    raise RuntimeError("The folder sync exceeds the 500 MB total limit.")
                total_bytes += size
                content = temp_file.read_bytes()
                digest = hashlib.sha256(content).hexdigest()
                existing = Document.objects.filter(source_key=str(entry.id)).first()
                if existing is None:
                    # Adopt an already uploaded copy when it is byte-for-byte identical.
                    candidate = Document.objects.filter(original_filename=display_name, source_key="").first()
                    if candidate and candidate.uploaded_file and candidate.uploaded_file.storage.exists(candidate.uploaded_file.name):
                        with candidate.uploaded_file.open("rb") as current_file:
                            current_digest = hashlib.sha256(current_file.read()).hexdigest()
                        if current_digest == digest:
                            candidate.source_key = str(entry.id)
                            candidate.source_hash = digest
                            candidate.save(update_fields=["source_key", "source_hash"])
                            existing = candidate
                        else:
                            existing = candidate
                if existing and existing.source_hash == digest and existing.processing_status == Document.Status.READY:
                    results["unchanged"] += 1
                    continue

                is_update = existing is not None
                document = existing or Document(source_key=str(entry.id))
                if is_update:
                    try:
                        delete_vectors(str(document.document_id))
                    except Exception:
                        pass
                    document.uploaded_file.delete(save=False)

                document.original_filename = display_name[:255]
                document.source_hash = digest
                document.processing_status = Document.Status.PROCESSING
                document.processing_error = ""
                document.save()
                document.uploaded_file.save(display_name[:180], ContentFile(content), save=True)
                try:
                    index_document(document)
                    document.processing_status = Document.Status.READY
                    document.save(update_fields=["processing_status"])
                    results["updated" if is_update else "added"] += 1
                except Exception as exc:
                    document.processing_status = Document.Status.FAILED
                    document.processing_error = str(exc)[:1000]
                    document.save(update_fields=["processing_status", "processing_error"])
                    results["failed"] += 1
                    results["errors"].append(f"{display_name}: indexing failed ({exc})")
            except Exception as exc:
                results["failed"] += 1
                results["errors"].append(f"{display_name}: {exc}")

    return results
