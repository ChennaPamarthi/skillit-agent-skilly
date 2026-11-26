"""Keep only a bounded number of recent turns in the model prompt."""
from ..models import ChatMessage

def get_history(conversation, limit: int) -> list[dict]:
    rows = list(conversation.messages.order_by("-created_at")[:limit])
    rows.reverse()
    return [{"role": row.role, "content": row.message} for row in rows]
