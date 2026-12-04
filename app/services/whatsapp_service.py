import hmac
import hashlib
import os

import httpx
from dotenv import load_dotenv

load_dotenv()

GRAPH_VERSION = os.getenv("WHATSAPP_API_VERSION", "v21.0")
APP_SECRET = os.getenv("WHATSAPP_APP_SECRET")
VERIFY_TOKEN = os.getenv("WHATSAPP_VERIFY_TOKEN")


def verify_signature(raw_body: bytes, signature_header: str | None) -> bool:
    """Meta ki bheji hui request asli hai ya nahi, ye check karta hai."""
    if not APP_SECRET:
        # Development mein skip. Production mein yahan False return karein.
        return True
    if not signature_header or not signature_header.startswith("sha256="):
        return False

    expected = hmac.new(APP_SECRET.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(f"sha256={expected}", signature_header)


async def send_text_message(phone_number_id: str, access_token: str, to: str, text: str) -> dict:
    url = f"https://graph.facebook.com/{GRAPH_VERSION}/{phone_number_id}/messages"
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"body": text},
    }
    headers = {"Authorization": f"Bearer {access_token}"}

    async with httpx.AsyncClient(timeout=15) as client:
        response = await client.post(url, json=payload, headers=headers)
        response.raise_for_status()
        return response.json()