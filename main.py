import os
import traceback
from pathlib import Path

import httpx
from dotenv import load_dotenv
from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from ai_service import get_ai_reply
from app.database import Base, engine
from app import models  # noqa: F401  (User table register karne ke liye)
from app.models import User
from app.routers.auth import router as auth_router
from dashboard_api import (
    router as dashboard_router,
    current_user,
    get_wa_by_owner,
    get_wa_by_phone_id,
    get_wa_by_verify_token,
)

load_dotenv(dotenv_path=Path(__file__).parent / ".env")

# App ki tables (app_users) khud ban jayengi
Base.metadata.create_all(bind=engine)

BASE_DIR = Path(__file__).parent

app = FastAPI()

# ---- CORS: frontend (file:// ya localhost) ko backend se baat karne dein ----
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
    allow_credentials=False,  # "*" ke saath allow_credentials=True kaam nahi karta
)

# ---- Routers (auth pehle, taake /auth routes wahi chalen) ----
app.include_router(auth_router)
app.include_router(dashboard_router)

# ---- Static files / Dashboard UI ----
UI_DIR = BASE_DIR / "frontend"
app.mount("/static", StaticFiles(directory=UI_DIR), name="static")
app.mount("/ui", StaticFiles(directory=UI_DIR, html=True), name="ui")


@app.get("/dashboard")
def dashboard():
    return FileResponse(UI_DIR / "index.html")


@app.get("/")
def root():
    return {"status": "running"}


# ---- Global error handler: terminal mein traceback, /docs mein error ----
@app.exception_handler(Exception)
async def all_errors(request: Request, exc: Exception):
    print(traceback.format_exc())
    return JSONResponse(
        status_code=500,
        content={"error": str(exc), "type": type(exc).__name__},
    )


class SendMessageRequest(BaseModel):
    to: str
    text: str


class SendTemplateRequest(BaseModel):
    to: str
    template_name: str = "hello_world"
    language_code: str = "en_US"


class AIReplyRequest(BaseModel):
    to: str          # e.g. "923176396575"
    question: str    # customer ka sawal


def require_wa(owner_id: int):
    wa = get_wa_by_owner(owner_id)
    if not wa or not wa["phone_number_id"] or not wa["access_token"]:
        raise HTTPException(
            status_code=400,
            detail="WhatsApp connect nahi hai. Pehle WhatsApp API tab mein credentials save karein.",
        )
    return wa


async def post_to_meta(payload: dict, phone_number_id: str, access_token: str):
    url = f"https://graph.facebook.com/v21.0/{phone_number_id}/messages"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
    }
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(url, headers=headers, json=payload)
    except httpx.HTTPError as e:
        raise HTTPException(
            status_code=502,
            detail=f"Meta se connect nahi ho saka: {type(e).__name__}: {e}",
        )

    try:
        data = resp.json()
    except ValueError:
        data = {"raw": resp.text}

    if resp.status_code != 200:
        raise HTTPException(status_code=resp.status_code, detail=data)

    return data


async def ask_ai(question: str, owner_id: int) -> str:
    """OpenAI/Groq se answer lein, sirf is user ke products ke saath."""
    try:
        return get_ai_reply(question, owner_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI error: {e}")


@app.post("/send-message")
async def send_message(req: SendMessageRequest, user: User = Depends(current_user)):
    wa = require_wa(user.id)
    payload = {
        "messaging_product": "whatsapp",
        "to": req.to,
        "type": "text",
        "text": {"body": req.text},
    }
    return await post_to_meta(payload, wa["phone_number_id"], wa["access_token"])


@app.post("/send-template")
async def send_template(req: SendTemplateRequest, user: User = Depends(current_user)):
    wa = require_wa(user.id)
    payload = {
        "messaging_product": "whatsapp",
        "to": req.to,
        "type": "template",
        "template": {
            "name": req.template_name,
            "language": {"code": req.language_code},
        },
    }
    return await post_to_meta(payload, wa["phone_number_id"], wa["access_token"])


@app.post("/ai-reply")
async def ai_reply(req: AIReplyRequest, user: User = Depends(current_user)):
    wa = require_wa(user.id)
    answer = await ask_ai(req.question, user.id)
    send_result = await post_to_meta(
        {"messaging_product": "whatsapp", "to": req.to, "type": "text", "text": {"body": answer}},
        wa["phone_number_id"],
        wa["access_token"],
    )
    return {"answer": answer, "whatsapp": send_result}


@app.get("/webhook")
async def verify_webhook(
    hub_mode: str = Query(None, alias="hub.mode"),
    hub_verify_token: str = Query(None, alias="hub.verify_token"),
    hub_challenge: str = Query(None, alias="hub.challenge"),
):
    if hub_mode == "subscribe" and hub_verify_token and get_wa_by_verify_token(hub_verify_token):
        return PlainTextResponse(content=hub_challenge, status_code=200)
    raise HTTPException(status_code=403, detail="Verify token is wrong")


async def handle_message(sender: str, text: str, wa: dict):
    """Background mein AI answer banakar us user ke WhatsApp number se bhejein."""
    try:
        answer = await ask_ai(text, wa["owner_id"])
        await post_to_meta(
            {"messaging_product": "whatsapp", "to": sender, "type": "text", "text": {"body": answer}},
            wa["phone_number_id"],
            wa["access_token"],
        )
    except Exception as e:
        print("Reply error:", repr(e))
        traceback.print_exc()


@app.post("/webhook")
async def receive_webhook(request: Request, background_tasks: BackgroundTasks):
    body = await request.json()
    for entry in body.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            phone_id = value.get("metadata", {}).get("phone_number_id")
            wa = get_wa_by_phone_id(phone_id) if phone_id else None
            if not wa:
                print("Unknown phone_number_id, message ignore:", phone_id)
                continue
            for msg in value.get("messages", []):
                sender = msg.get("from")
                print(f"New message from {sender} ({msg.get('type')}) to user {wa['owner_id']}")
                if msg.get("type") == "text":
                    text = msg.get("text", {}).get("body", "")
                    background_tasks.add_task(handle_message, sender, text, wa)
    return {"status": "ok"}