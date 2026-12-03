"""Small Django views. Document and model calls stay in service modules."""
import json
import logging
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from django.conf import settings
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import permission_required
from django.contrib import messages
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.clickjacking import xframe_options_exempt
from django.views.decorators.http import require_POST
from .forms import DocumentUploadForm, GoogleDriveFolderForm
from .models import Conversation, Document, DriveFolderConfig

logger = logging.getLogger(__name__)

@ensure_csrf_cookie
def index(request):
    # Public visitors start with a clean chat instead of inheriting the browser's prior session.
    conversation = Conversation.objects.create()
    return render(request, "chatbot/index.html", {
        "conversation": conversation,
        "widget_mode": False,
        "groq_model": settings.GROQ_MODEL,
    })


@ensure_csrf_cookie
@xframe_options_exempt
def public_widget(request):
    """Standalone, fresh chat surface loaded inside the website's floating iframe widget."""
    conversation = Conversation.objects.create()
    response = render(request, "chatbot/widget.html", {
        "conversation": conversation,
        "widget_mode": True,
    })
    response.headers["Content-Security-Policy"] = (
        "frame-ancestors 'self' https://skilliteducation.com https://www.skilliteducation.com"
    )
    return response

@staff_member_required
def admin_documents(request):
    drive_config = DriveFolderConfig.objects.first()
    initial_drive_url = drive_config.folder_url if drive_config else settings.GOOGLE_DRIVE_FOLDER_URL
    drive_form = GoogleDriveFolderForm(initial={"folder_url": initial_drive_url})
    if request.method == "POST" and request.POST.get("action") == "sync_drive":
        drive_form = GoogleDriveFolderForm(request.POST)
        if drive_form.is_valid():
            DriveFolderConfig.objects.update_or_create(
                pk=1, defaults={"folder_url": drive_form.cleaned_data["folder_url"]}
            )
            try:
                from .services.google_drive_sync import sync_public_drive_folder
                result = sync_public_drive_folder(drive_form.cleaned_data["folder_url"])
                messages.success(
                    request,
                    f"Drive sync finished: {result['added']} added, {result['updated']} updated, "
                    f"{result['unchanged']} unchanged, {result['failed']} failed.",
                )
                for error in result["errors"][:5]:
                    messages.error(request, error)
                return redirect("admin_documents")
            except Exception as exc:
                messages.error(request, str(exc))
    if request.method == "POST" and request.POST.get("action") != "sync_drive":
        form = DocumentUploadForm(request.POST, request.FILES)
        if form.is_valid():
            try:
                document = form.save(commit=False)
                document.original_filename = request.FILES["uploaded_file"].name[:255]
                document.save()
                messages.success(request, f"Uploaded {document.original_filename}. Choose Process / index to make it searchable.")
                return redirect("admin_documents")
            except Exception:
                logger.exception("Document upload failed")
                messages.error(request, "The file could not be saved. Check the server log and available disk space, then try again.")
    else:
        form = DocumentUploadForm()
    return render(request, "chatbot/admin_documents.html", {
        "form": form,
        "drive_form": drive_form,
        "documents": Document.objects.all(),
        "max_upload_mb": settings.MAX_UPLOAD_SIZE_MB,
    })

@staff_member_required
@require_POST
def process_document(request, document_id):
    document = get_object_or_404(Document, document_id=document_id)
    document.processing_status = Document.Status.PROCESSING
    document.processing_error = ""
    document.save(update_fields=["processing_status", "processing_error"])
    try:
        from .services.document_indexer import index_document
        count = index_document(document)
        document.processing_status = Document.Status.READY
        document.save(update_fields=["processing_status"])
        messages.success(request, f"Indexed {document.original_filename}: {count} searchable chunks.")
    except Exception as exc:
        logger.exception("Document indexing failed for %s", document.document_id)
        document.processing_status = Document.Status.FAILED
        document.processing_error = str(exc)[:1000] or "Document processing failed. Check the server log for details."
        document.save(update_fields=["processing_status", "processing_error"])
        messages.error(request, f"Could not index {document.original_filename}: {document.processing_error}")
    return redirect("admin_documents")

@staff_member_required
@require_POST
def delete_document(request, document_id):
    document = get_object_or_404(Document, document_id=document_id)
    cleanup_warnings = []
    try:
        from .services.vector_store import delete_document as delete_vectors
        delete_vectors(str(document.document_id))
    except Exception:
        logger.exception("Vector cleanup failed for %s", document.document_id)
        cleanup_warnings.append("indexed vectors")
    try:
        if document.uploaded_file and document.uploaded_file.storage.exists(document.uploaded_file.name):
            document.uploaded_file.delete(save=False)
    except Exception:
        logger.exception("Uploaded file cleanup failed for %s", document.document_id)
        cleanup_warnings.append("stored file")
    document.delete()
    if cleanup_warnings:
        messages.warning(request, "The admin record was deleted, but cleanup failed for " + " and ".join(cleanup_warnings) + ". Check the server log.")
    else:
        messages.success(request, "Document and its searchable vectors were deleted.")
    return redirect("admin_documents")

@staff_member_required
def admin_evaluation(request):
    output = ""
    exit_code = None
    report = None
    if request.method == "POST":
        project_root = Path(__file__).resolve().parents[1]
        evaluator = project_root / "mlflow_eval" / "evaluate.py"
        env = dict(os.environ)
        env["DJANGO_SETTINGS_MODULE"] = "config.settings"
        env["PYTHONUTF8"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        try:
            tracking_uri = env.get("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000")
            from .services.mlflow_server import ensure_mlflow_server
            started_mlflow = ensure_mlflow_server(project_root, tracking_uri)
            env["MLFLOW_TRACKING_URI"] = tracking_uri
            with tempfile.TemporaryDirectory(prefix="skillit-evaluation-") as report_dir:
                report_path = Path(report_dir) / "evaluation_results.json"
                completed = subprocess.run(
                    [sys.executable, str(evaluator), "--all-documents", "--report-path", str(report_path)],
                    cwd=project_root,
                    env=env,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=settings.MLFLOW_EVALUATION_TIMEOUT_SECONDS,
                    check=False,
                )
                if report_path.exists():
                    report = json.loads(report_path.read_text(encoding="utf-8"))
            output = (completed.stdout + "\n" + completed.stderr).strip()[-16000:]
            if started_mlflow:
                output = "MLflow was started automatically by the admin evaluation page.\n\n" + output
            exit_code = completed.returncode
        except subprocess.TimeoutExpired as exc:
            captured = exc.stdout or ""
            if isinstance(captured, bytes):
                captured = captured.decode(errors="replace")
            output = (captured + "\nEvaluation exceeded the configured time limit of "
                      f"{settings.MLFLOW_EVALUATION_TIMEOUT_SECONDS // 60} minutes.")[-16000:]
            exit_code = 1
        except Exception as exc:
            output = str(exc)
            exit_code = 2
    dataset_path = Path(__file__).resolve().parents[1] / "mlflow_eval" / "eval_dataset.json"
    question_count = len(json.loads(dataset_path.read_text(encoding="utf-8")))
    brochure_count = Document.objects.filter(processing_status=Document.Status.READY).count()
    return render(request, "chatbot/admin_evaluation.html", {
        "output": output,
        "exit_code": exit_code,
        "report": report,
        "question_count": question_count,
        "brochure_count": brochure_count,
    })

@require_POST
def new_conversation(request):
    conversation = Conversation.objects.create()
    return JsonResponse({"conversation_id": str(conversation.conversation_id), "title": conversation.title, "messages": []})


@require_POST
def submit_lead(request, conversation_id):
    """Save visitor contact details and deliver the lead to Zapier server-side."""
    try:
        payload = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"error": "Please enter valid contact details."}, status=400)
    if not isinstance(payload, dict):
        return JsonResponse({"error": "Please enter valid contact details."}, status=400)

    from django import forms
    from django.core.validators import RegexValidator

    class LeadForm(forms.Form):
        first_name = forms.CharField(max_length=100, strip=True)
        email = forms.EmailField(max_length=254)
        phone = forms.CharField(
            max_length=32,
            validators=[RegexValidator(r"^[+0-9().\-\s]{7,32}$", "Enter a valid phone number.")],
        )

        def clean_phone(self):
            value = self.cleaned_data["phone"].strip()
            if sum(character.isdigit() for character in value) < 7:
                raise forms.ValidationError("Enter a valid phone number.")
            return value

    form = LeadForm(payload)
    if not form.is_valid():
        return JsonResponse({"error": "Please check your name, email, and phone number."}, status=400)

    conversation = get_object_or_404(Conversation, conversation_id=conversation_id)
    if conversation.lead_sent_to_crm:
        return JsonResponse({"ok": True})

    conversation.first_name = form.cleaned_data["first_name"]
    conversation.email = form.cleaned_data["email"]
    conversation.phone = form.cleaned_data["phone"]
    conversation.save(update_fields=["first_name", "email", "phone"])

    # Local development can exercise the form and chatbot without a live CRM hook.
    # Production still requires the webhook so a lead is not silently dropped.
    if settings.DEBUG and not settings.ZAPIER_LEAD_WEBHOOK_URL:
        return JsonResponse({"ok": True, "crm_connected": False})

    from .services.lead_capture import LeadDeliveryError, send_lead_to_crm
    try:
        send_lead_to_crm(conversation)
    except LeadDeliveryError as exc:
        return JsonResponse({"error": str(exc)}, status=502)

    conversation.lead_sent_to_crm = True
    conversation.save(update_fields=["lead_sent_to_crm"])
    return JsonResponse({"ok": True, "crm_connected": True})

@permission_required("chatbot.view_conversation", raise_exception=True)
def conversation_detail(request, conversation_id):
    conversation = get_object_or_404(Conversation, conversation_id=conversation_id)
    messages_data = list(conversation.messages.order_by("created_at", "pk").values("role", "message", "route_type", "created_at"))
    for row in messages_data:
        row["created_at"] = row["created_at"].isoformat()
    return JsonResponse({"conversation_id": str(conversation.conversation_id), "title": conversation.title, "messages": messages_data})

@permission_required("chatbot.change_conversation", raise_exception=True)
@require_POST
def clear_conversation(request, conversation_id):
    conversation = get_object_or_404(Conversation, conversation_id=conversation_id)
    conversation.messages.all().delete()
    conversation.title = "New conversation"
    conversation.save(update_fields=["title", "updated_at"])
    return JsonResponse({"ok": True})

@require_POST
def chat_api(request):
    try:
        payload = json.loads(request.body or "{}")
        query = str(payload.get("query", ""))
        conversation = get_object_or_404(Conversation, conversation_id=payload.get("conversation_id"))
        from .services.rag_pipeline import process_user_query
        # Public chat always searches the complete admin-managed source library.
        result = process_user_query(query, str(conversation.conversation_id), use_all_documents=True)
        public_result = {key: value for key, value in result.items() if key != "evidence_text"}
        return JsonResponse(public_result)
    except Http404:
        return JsonResponse({"error": "The selected conversation or document could not be found or processed."}, status=404)
    except (ValueError, json.JSONDecodeError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    except RuntimeError as exc:
        return JsonResponse({"error": str(exc)}, status=502)
    except Exception:
        logger.exception("Chat request failed")
        return JsonResponse({"error": "The chat request failed. Check the server log and configured LLM provider settings."}, status=502)
