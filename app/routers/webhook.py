import os
from fastapi import APIRouter, Query, Request
from fastapi.responses import PlainTextResponse
from dotenv import load_dotenv

load_dotenv()

router = APIRouter(prefix="/webhook", tags=["WhatsApp"])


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


@router.post("")
async def receive_message(request: Request):
    try:
        payload = await request.json()
    except Exception:
        return {"status": "invalid json"}
    # WhatsApp messages yahan process honge
    print(payload)
    return {"status": "received"}