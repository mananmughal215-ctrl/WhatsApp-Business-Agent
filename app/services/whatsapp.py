import httpx
from app.config import WHATSAPP_TOKEN, WHATSAPP_PHONE_NUMBER_ID

GRAPH_URL = "https://graph.facebook.com/v20.0"

async def send_whatsapp_message(to: str, text: str):
    url = f"{GRAPH_URL}/{WHATSAPP_PHONE_NUMBER_ID}/messages"
    headers = {"Authorization": f"Bearer {WHATSAPP_TOKEN}"}
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"body": text},
    }
    async with httpx.AsyncClient() as client:
        r = await client.post(url, json=payload, headers=headers)
        r.raise_for_status()
        return r.json()