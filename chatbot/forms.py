from pathlib import Path
from urllib.parse import urlparse
from django import forms
from django.conf import settings
from .models import Document

ALLOWED_UPLOAD_EXTENSIONS = {".pdf", ".docx", ".txt"}

class DocumentUploadForm(forms.ModelForm):
    class Meta:
        model = Document
        fields = ["uploaded_file"]
        widgets = {
            "uploaded_file": forms.ClearableFileInput(
                attrs={"accept": ".pdf,.docx,.txt"}
            )
        }

    def clean_uploaded_file(self):
        uploaded = self.cleaned_data["uploaded_file"]
        if Path(uploaded.name).suffix.lower() not in ALLOWED_UPLOAD_EXTENSIONS:
            raise forms.ValidationError("Choose a PDF, Word document (.docx), or text file (.txt).")
        max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
        if uploaded.size > max_bytes:
            raise forms.ValidationError(f"File must be {settings.MAX_UPLOAD_SIZE_MB} MB or smaller.")
        return uploaded


class GoogleDriveFolderForm(forms.Form):
    folder_url = forms.URLField(
        label="Google Drive folder link",
        widget=forms.URLInput(attrs={"class": "form-control", "placeholder": "https://drive.google.com/drive/folders/..."}),
    )

    def clean_folder_url(self):
        url = self.cleaned_data["folder_url"]
        parsed = urlparse(url)
        if parsed.netloc.lower() not in {"drive.google.com", "www.drive.google.com"} or "/folders/" not in parsed.path:
            raise forms.ValidationError("Paste a Google Drive folder link, not an individual file link.")
        return url
