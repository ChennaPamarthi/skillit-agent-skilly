"""Submit a captured visitor lead to the configured Zapier Catch Hook."""
import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings


class LeadDeliveryError(Exception):
    pass


def send_lead_to_crm(conversation):
    webhook_url = settings.ZAPIER_LEAD_WEBHOOK_URL
    if not webhook_url:
        raise LeadDeliveryError("Lead capture is not configured yet. Please try again later.")

    payload = {
        "first_name": conversation.first_name,
        "email": conversation.email,
        "phone": conversation.phone,
        "source": "Skilly chatbot",
        # Keep this stable across retries so the Zap can deduplicate a lead.
        "lead_id": str(conversation.conversation_id),
    }
    request = Request(
        webhook_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=8) as response:
            if response.status < 200 or response.status >= 300:
                raise LeadDeliveryError("We could not submit your details. Please try again.")
    except (HTTPError, URLError, TimeoutError, OSError) as exc:
        raise LeadDeliveryError("We could not submit your details. Please try again.") from exc
