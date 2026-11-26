from tempfile import TemporaryDirectory
from django.test import TestCase, override_settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.contrib.auth import get_user_model
from chatbot.models import Document

class UploadTests(TestCase):
    def setUp(self):
        super().setUp()
        staff = get_user_model().objects.create_user(username="staff", password="test-password", is_staff=True)
        self.client.force_login(staff)
        self.temp_media = TemporaryDirectory()
        self.override = override_settings(MEDIA_ROOT=self.temp_media.name)
        self.override.enable()

    def tearDown(self):
        self.override.disable()
        self.temp_media.cleanup()
        super().tearDown()

    def test_upload_text_file(self):
        response = self.client.post(reverse("admin_documents"), {"uploaded_file": SimpleUploadedFile("notes.txt", b"hello")})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Document.objects.count(), 1)
        self.assertEqual(Document.objects.first().processing_status, Document.Status.UPLOADED)

    def test_upload_pdf_file(self):
        response = self.client.post(reverse("admin_documents"), {"uploaded_file": SimpleUploadedFile("report.pdf", b"test pdf")})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Document.objects.filter(original_filename="report.pdf").count(), 1)

    def test_upload_word_docx_file(self):
        response = self.client.post(reverse("admin_documents"), {"uploaded_file": SimpleUploadedFile("report.docx", b"test docx")})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Document.objects.filter(original_filename="report.docx").count(), 1)
    def test_reject_unsupported_file(self):
        response = self.client.post(reverse("admin_documents"), {"uploaded_file": SimpleUploadedFile("script.exe", b"no")})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Document.objects.count(), 0)

    @override_settings(MAX_UPLOAD_SIZE_MB=1)
    def test_reject_oversize_file(self):
        response = self.client.post(reverse("admin_documents"), {"uploaded_file": SimpleUploadedFile("large.txt", b"x" * (1024 * 1024 + 1))})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Document.objects.count(), 0)

