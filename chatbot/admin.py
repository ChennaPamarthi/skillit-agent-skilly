from django.contrib import admin
from .models import ChatMessage, Conversation

class ChatMessageInline(admin.TabularInline):
    model = ChatMessage
    fields = ("created_at", "role", "message", "route_type")
    readonly_fields = fields
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False

    def has_view_permission(self, request, obj=None):
        return request.user.has_perm("chatbot.view_conversation")

@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = (
        "first_name", "email", "phone", "title", "message_count", "lead_sent_to_crm", "created_at", "updated_at",
    )
    list_filter = ("lead_sent_to_crm", "created_at")
    search_fields = ("first_name", "email", "phone", "title", "conversation_id")
    date_hierarchy = "created_at"
    ordering = ("-updated_at",)
    list_per_page = 50
    fields = (
        "first_name", "email", "phone", "lead_sent_to_crm", "title",
        "conversation_id", "created_at", "updated_at",
    )
    readonly_fields = fields
    inlines = [ChatMessageInline]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="Messages")
    def message_count(self, obj):
        return obj.messages.count()
