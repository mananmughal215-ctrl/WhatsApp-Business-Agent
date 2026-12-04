import logging

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.services.whatsapp_service import (
    VERIFY_TOKEN,
    send_text_message,
    verify_signature,
)

logger = logging.getLogger("webhook")
router = APIRouter(tags=["WhatsApp Webhook"])


# Meta pehli baar webhook verify karne ke liye GET request bhejta hai
@router.get("/webhook")
def verify_webhook(
    hub_mode: str = Query(alias="hub.mode"),
    hub_verify_token: str = Query(alias="hub.verify_token"),
    hub_challenge: str = Query(alias="hub.challenge"),
):
    if hub_mode == "subscribe" and hub_verify_token == VERIFY_TOKEN:
        return Response(content=hub_challenge, media_type="text/plain")
    raise HTTPException(status_code=403, detail="Verification failed")


# Incoming messages yahan aate hain
@router.post("/webhook")
async def receive_webhook(request: Request, db: Session = Depends(get_db)):
    raw_body = await request.body()

    if not verify_signature(raw_body, request.headers.get("X-Hub-Signature-256")):
        raise HTTPException(status_code=403, detail="Invalid signature")

    body = await request.json()

    for entry in body.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            phone_number_id = value.get("metadata", {}).get("phone_number_id")

            user = (
                db.query(User)
                .filter(User.whatsapp_phone_number_id == phone_number_id)
                .first()
            )
            if not user:
                logger.warning("Unknown phone_number_id: %s", phone_number_id)
                continue

            for msg in value.get("messages", []):
                sender = msg.get("from")
                msg_type = msg.get("type")

                if msg_type == "text":
                    text = msg["text"]["body"]
                    logger.info("Message from %s: %s", sender, text)
                    reply = f"Aap ka message mil gaya: {text}"
                else:
                    reply = "Abhi sirf text messages support hote hain."

                try:
                    await send_text_message(
                        phone_number_id,
                        user.whatsapp_access_token,
                        sender,
                        reply,
                    )
                except Exception:
                    logger.exception("Reply bhejne mein error")

    # Meta ko 200 jaldi chahiye, warna wo dobara bhejta rehta hai
    return {"status": "ok"}