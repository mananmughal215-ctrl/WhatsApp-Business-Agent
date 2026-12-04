import hashlib
import secrets
import sqlite3
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Header
from pydantic import BaseModel

DB_PATH = Path(__file__).parent / "dashboard.db"
router = APIRouter()
sessions: dict[str, str] = {}  # token -> email (server restart par reset hota hai)


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, email TEXT UNIQUE, password_hash TEXT);
    CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY, name TEXT, price REAL, stock INTEGER, description TEXT);
    CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY, customer_phone TEXT, product_id INTEGER, status TEXT DEFAULT 'pending');
    CREATE TABLE IF NOT EXISTS returns(id INTEGER PRIMARY KEY, order_id INTEGER, reason TEXT, status TEXT DEFAULT 'requested');
    CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
    """)
    conn.commit()
    conn.close()


init_db()


def hash_pw(pw: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), b"wa-agent-salt", 100000).hex()


def current_user(authorization: str = Header(None)) -> str:
    token = (authorization or "").replace("Bearer ", "").strip()
    if token not in sessions:
        raise HTTPException(status_code=401, detail="Pehle login karein")
    return sessions[token]


class AuthIn(BaseModel):
    email: str
    password: str


class ProductIn(BaseModel):
    name: str
    price: float
    stock: int
    description: str = ""


class WAConnectIn(BaseModel):
    phone_number_id: str
    access_token: str


# ---------- AUTH ----------
@router.post("/auth/register")
def register(body: AuthIn):
    conn = get_db()
    try:
        conn.execute("INSERT INTO users(email, password_hash) VALUES (?, ?)",
                     (body.email, hash_pw(body.password)))
        conn.commit()
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=400, detail="Ye email pehle se registered hai")
    finally:
        conn.close()
    return {"message": "registered"}


@router.post("/auth/login")
def login(body: AuthIn):
    conn = get_db()
    row = conn.execute("SELECT * FROM users WHERE email = ?", (body.email,)).fetchone()
    conn.close()
    if not row or row["password_hash"] != hash_pw(body.password):
        raise HTTPException(status_code=401, detail="Email ya password galat hai")
    token = secrets.token_urlsafe(32)
    sessions[token] = body.email
    return {"access_token": token, "token_type": "bearer"}


# ---------- PRODUCTS ----------
@router.get("/products/")
def list_products(user: str = Depends(current_user)):
    conn = get_db()
    rows = conn.execute("SELECT * FROM products ORDER BY id DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


@router.post("/products/")
def add_product(p: ProductIn, user: str = Depends(current_user)):
    conn = get_db()
    cur = conn.execute("INSERT INTO products(name, price, stock, description) VALUES (?, ?, ?, ?)",
                       (p.name, p.price, p.stock, p.description))
    conn.commit()
    pid = cur.lastrowid
    conn.close()
    return {"id": pid, **p.model_dump()}


@router.delete("/products/{pid}")
def delete_product(pid: int, user: str = Depends(current_user)):
    conn = get_db()
    conn.execute("DELETE FROM products WHERE id = ?", (pid,))
    conn.commit()
    conn.close()
    return {"message": "deleted"}


# ---------- ORDERS ----------
@router.get("/orders/")
def list_orders(user: str = Depends(current_user)):
    conn = get_db()
    rows = conn.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


@router.patch("/orders/{oid}/status")
def update_order_status(oid: int, status: str, user: str = Depends(current_user)):
    conn = get_db()
    conn.execute("UPDATE orders SET status = ? WHERE id = ?", (status, oid))
    conn.commit()
    conn.close()
    return {"message": "updated"}


# ---------- RETURNS ----------
@router.get("/returns/")
def list_returns(user: str = Depends(current_user)):
    conn = get_db()
    rows = conn.execute("SELECT * FROM returns ORDER BY id DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


@router.patch("/returns/{rid}/status")
def update_return_status(rid: int, status: str, user: str = Depends(current_user)):
    conn = get_db()
    conn.execute("UPDATE returns SET status = ? WHERE id = ?", (status, rid))
    conn.commit()
    conn.close()
    return {"message": "updated"}


# ---------- WHATSAPP SETTINGS ----------
@router.get("/whatsapp/status")
def whatsapp_status(user: str = Depends(current_user)):
    conn = get_db()
    rows = dict(conn.execute("SELECT key, value FROM settings").fetchall())
    conn.close()
    phone = rows.get("phone_number_id", "")
    token = rows.get("access_token", "")
    return {"connected": bool(phone and token), "phone_number_id": phone}


@router.put("/whatsapp/connect")
def whatsapp_connect(body: WAConnectIn, user: str = Depends(current_user)):
    conn = get_db()
    conn.execute("INSERT OR REPLACE INTO settings(key, value) VALUES ('phone_number_id', ?)",
                 (body.phone_number_id,))
    conn.execute("INSERT OR REPLACE INTO settings(key, value) VALUES ('access_token', ?)",
                 (body.access_token,))
    conn.commit()
    conn.close()
    return {"message": "WhatsApp credentials save ho gaye"}