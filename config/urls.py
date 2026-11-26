from django.contrib import admin
from django.urls import include, path
from chatbot import views as chatbot_views

urlpatterns = [
    path("admin/documents/", chatbot_views.admin_documents, name="admin_documents"),
    path("admin/documents/<uuid:document_id>/process/", chatbot_views.process_document, name="admin_process_document"),
    path("admin/documents/<uuid:document_id>/delete/", chatbot_views.delete_document, name="admin_delete_document"),
    path("admin/evaluation/", chatbot_views.admin_evaluation, name="admin_evaluation"),
    path("admin/", admin.site.urls),
    path("", include("chatbot.urls")),
]
