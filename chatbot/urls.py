from django.urls import path
from . import views

app_name = "chatbot"
urlpatterns = [
    path("", views.index, name="index"),
    path("widget/", views.public_widget, name="public_widget"),
    path("api/conversations/new/", views.new_conversation, name="new_conversation"),
    path("api/conversations/<uuid:conversation_id>/lead/", views.submit_lead, name="submit_lead"),
    path("api/conversations/<uuid:conversation_id>/", views.conversation_detail, name="conversation_detail"),
    path("api/conversations/<uuid:conversation_id>/clear/", views.clear_conversation, name="clear_conversation"),
    path("api/chat/", views.chat_api, name="chat_api"),
]
