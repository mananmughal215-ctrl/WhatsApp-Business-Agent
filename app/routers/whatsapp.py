import os
import httpx
from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import PlainTextResponse
from dotenv import load_dotenv
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User

load_dotenv()

router = APIRouter(prefix="/webhook", tags=["WhatsApp"])
GRAPH_VERSION = "v21.0"


@router.get("")
def verify_webhook(
    hub_mode: str = Query(None, alias="hub.mode"),
    hub_verify_token: str = Query(None, alias="hub.verify_token"),
    hub_challenge: str = Query(None, alias="hub.challenge"),
):
    expected = os.getenv("WHATSAPP_VERIFY_TOKEN")
    if hub_mode == "subscribe" and expected and hub_verify_token == expected:
        return PlainTextResponse(hub_challenge)
    return PlainTextResponse("Verification failed", status_code=403)


async def send_text(phone_number_id: str, token: str, to: str, body: str):
    url = f"https://graph.facebook.com/{GRAPH_VERSION}/{phone_number_id}/messages"
    headers = {"Authorization": f"Bearer {token}"}
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"body": body},
    }
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.post(url, json=payload, headers=headers)
        print("Send status:", r.status_code, r.text)


@router.post("")
async def receive_message(request: Request, db: Session = Depends(get_db)):
    try:
        payload = await request.json()
    except Exception:
        return {"status": "invalid json"}

    try:
        value = payload["entry"][0]["changes"][0]["value"]
    except (KeyError, IndexError, TypeError):
        return {"status": "ignored"}

    messages = value.get("messages")
    if not messages:
        # Delivered/read status updates yahan aate hain
        return {"status": "no message"}

    msg = messages[0]
    sender = msg.get("from")
    text = msg.get("text", {}).get("body", "")
    phone_number_id = value.get("metadata", {}).get("phone_number_id")
    print(f"Message from {sender}: {text}")

    owner = (
        db.query(User)
        .filter(User.whatsapp_phone_number_id == phone_number_id)
        .first()
    )
    if not owner or not owner.whatsapp_access_token:
        print("Is phone_number_id se koi user connected nahi:", phone_number_id)
        return {"status": "no owner"}

    # Ye placeholder hai. AI agent ka jawab yahan aayega.
    reply = f"Aapka message mil gaya: {text}"
    await send_text(phone_number_id, owner.whatsapp_access_token, sender, reply)

    return {"status": "replied"}