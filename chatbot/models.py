from pathlib import Path
import uuid
from django.core.validators import FileExtensionValidator
from django.db import models

def document_upload_path(instance, filename):
    return f"documents/{instance.document_id}{Path(filename).suffix.lower()}"

class Document(models.Model):
    class Status(models.TextChoices):
        UPLOADED = "uploaded", "Uploaded"
        PROCESSING = "processing", "Processing"
        READY = "ready", "Ready"
        FAILED = "failed", "Failed"
    document_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False, db_index=True)
    uploaded_file = models.FileField(upload_to=document_upload_path,
        validators=[FileExtensionValidator(allowed_extensions=["pdf", "docx", "txt"])])
    original_filename = models.CharField(max_length=255)
    upload_date = models.DateTimeField(auto_now_add=True)
    processing_status = models.CharField(max_length=16, choices=Status.choices, default=Status.UPLOADED, db_index=True)
    processing_error = models.TextField(blank=True)
    source_key = models.CharField(max_length=255, blank=True, default="", db_index=True)
    source_hash = models.CharField(max_length=64, blank=True, default="")
    class Meta:
        ordering = ["-upload_date"]
    def __str__(self):
        return self.original_filename


class DriveFolderConfig(models.Model):
    folder_url = models.URLField(max_length=500)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return "Google Drive brochure folder"

class Conversation(models.Model):
    conversation_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False, db_index=True)
    title = models.CharField(max_length=120, default="New conversation")
    first_name = models.CharField(max_length=100, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=32, blank=True)
    lead_sent_to_crm = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True, db_index=True)
    class Meta:
        ordering = ["-updated_at"]
    def __str__(self):
        return self.title

class ChatMessage(models.Model):
    class Role(models.TextChoices):
        USER = "user", "User"
        ASSISTANT = "assistant", "Assistant"
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    role = models.CharField(max_length=12, choices=Role.choices)
    message = models.TextField()
    route_type = models.CharField(max_length=32, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    class Meta:
        ordering = ["created_at"]
        indexes = [models.Index(fields=["conversation", "created_at"])]
    def __str__(self):
        return f"{self.role}: {self.message[:60]}"
