from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.database import Base, engine
from app.routers import auth, products, orders, webhook, whatsapp

Base.metadata.create_all(bind=engine)

app = FastAPI(title="WhatsApp Business Agent")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(products.router)
app.include_router(orders.router)
app.include_router(webhook.router)
app.include_router(whatsapp.router)


@app.get("/")
def root():
    return {"status": "ok"}


FRONTEND_DIR = Path(__file__).resolve().parent / "frontend"

if FRONTEND_DIR.is_dir():
    app.mount("/ui", StaticFiles(directory=FRONTEND_DIR, html=True), name="ui")
