import os
from ai_service import get_ai_reply
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import os
import traceback
from pathlib import Path

import httpx
from fastapi import BackgroundTasks, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel
from dotenv import load_dotenv

from dashboard_api import router as dashboard_router

load_dotenv(dotenv_path=Path(__file__).parent / ".env")

WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN", "").strip()
PHONE_NUMBER_ID = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "").strip()
WEBHOOK_VERIFY_TOKEN = os.getenv("WHATSAPP_VERIFY_TOKEN", "").strip()
GRAPH_URL = f"https://graph.facebook.com/v21.0/{PHONE_NUMBER_ID}/messages"

app = FastAPI()
app.mount("/static", StaticFiles(directory=os.path.join(os.path.dirname(os.path.abspath(__file__)), "frontend")), name="static")


@app.get("/dashboard")
def dashboard():
    return FileResponse("frontend/index.html")


# ---- CORS: frontend (file:// ya localhost) ko backend se baat karne ki ijazat ----
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
    allow_credentials=False,  # "*" ke sath allow_credentials=True nahi chalta
)

# ---- Dashboard API (login, register, products, orders, returns, whatsapp settings) ----
app.include_router(dashboard_router)

# ---- Dashboard UI (frontend/index.html) ----
UI_DIR = Path(__file__).parent / "frontend"
app.mount("/ui", StaticFiles(directory=UI_DIR, html=True), name="ui")


# ---- Global error handler: traceback terminal mein, aur error /docs mein ----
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


@app.get("/")
def root():
    return {"status": "running"}


async def post_to_meta(payload: dict):
    if not WHATSAPP_TOKEN or not PHONE_NUMBER_ID:
        raise HTTPException(
            status_code=500,
            detail=f"token_set={bool(WHATSAPP_TOKEN)}, phone_id_set={bool(PHONE_NUMBER_ID)}",
        )

    headers = {
        "Authorization": f"Bearer {WHATSAPP_TOKEN}",
        "Content-Type": "application/json",
    }

    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(GRAPH_URL, headers=headers, json=payload)

    try:
        data = resp.json()
    except ValueError:
        data = {"raw": resp.text}

    if resp.status_code != 200:
        raise HTTPException(status_code=resp.status_code, detail=data)

    return data


async def ask_ai(question: str) -> str:
    """OpenAI se jawab lete hain (ai_service.py mein SYSTEM_PROMPT use hota hai)."""
    try:
        return get_ai_reply(question)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI error: {e}")


@app.post("/send-message")
async def send_message(req: SendMessageRequest):
    payload = {
        "messaging_product": "whatsapp",
        "to": req.to,
        "type": "text",
        "text": {"body": req.text},
    }
    return await post_to_meta(payload)


@app.post("/send-template")
async def send_template(req: SendTemplateRequest):
    payload = {
        "messaging_product": "whatsapp",
        "to": req.to,
        "type": "template",
        "template": {
            "name": req.template_name,
            "language": {"code": req.language_code},
        },
    }
    return await post_to_meta(payload)


@app.post("/ai-reply")
async def ai_reply(req: AIReplyRequest):
    answer = await ask_ai(req.question)

    send_result = await post_to_meta({
        "messaging_product": "whatsapp",
        "to": req.to,
        "type": "text",
        "text": {"body": answer},
    })
    return {"answer": answer, "whatsapp": send_result}


@app.get("/webhook")
async def verify_webhook(
    hub_mode: str = Query(None, alias="hub.mode"),
    hub_verify_token: str = Query(None, alias="hub.verify_token"),
    hub_challenge: str = Query(None, alias="hub.challenge"),
):
    print("Meta ne bheja:", repr(hub_verify_token), "| Expected:", repr(WEBHOOK_VERIFY_TOKEN))
    if hub_mode == "subscribe" and hub_verify_token == WEBHOOK_VERIFY_TOKEN:
        return PlainTextResponse(content=hub_challenge, status_code=200)
    raise HTTPException(status_code=403, detail="Verify token galat hai")


async def handle_message(sender: str, text: str):
    """Background mein: AI se jawab lo aur WhatsApp par bhejo."""
    try:
        answer = await ask_ai(text)
        await post_to_meta({
            "messaging_product": "whatsapp",
            "to": sender,
            "type": "text",
            "text": {"body": answer},
        })
    except Exception as e:
        print("Reply error:", repr(e))
        traceback.print_exc()


@app.post("/webhook")
async def receive_webhook(request: Request, background_tasks: BackgroundTasks):
    body = await request.json()
    try:
        for entry in body.get("entry", []):
            for change in entry.get("changes", []):
                for msg in change.get("value", {}).get("messages", []):
                    sender = msg.get("from")
                    msg_type = msg.get("type")
                    print(f"Naya message from {sender} ({msg_type})")
                    if msg_type == "text":
                        text = msg.get("text", {}).get("body", "")
                        background_tasks.add_task(handle_message, sender, text)
    except Exception as e:
        print("Reply error:", e)
    return {"status": "ok"}