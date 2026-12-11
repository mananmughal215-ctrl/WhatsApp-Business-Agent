import hashlib
import os
import secrets

import psycopg
from psycopg.rows import dict_row
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException, Header
from pydantic import BaseModel

load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")
router = APIRouter()
sessions: dict[str, str] = {}


def get_db():
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL set nahi hai")
    return psycopg.connect(DATABASE_URL, row_factory=dict_row)


def init_db():
    conn = get_db()
    conn.execute("""CREATE TABLE IF NOT EXISTS users(
        id SERIAL PRIMARY KEY, email TEXT UNIQUE, password_hash TEXT)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS products(
        id SERIAL PRIMARY KEY, name TEXT, price REAL, stock INTEGER, description TEXT)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS orders(
        id SERIAL PRIMARY KEY, customer_phone TEXT, product_id INTEGER, status TEXT DEFAULT 'pending')""")
    conn.execute("""CREATE TABLE IF NOT EXISTS returns(
        id SERIAL PRIMARY KEY, order_id INTEGER, reason TEXT, status TEXT DEFAULT 'requested')""")
    conn.execute("""CREATE TABLE IF NOT EXISTS settings(
        key TEXT PRIMARY KEY, value TEXT)""")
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


class OrderStatusIn(BaseModel):
    status: str


class ReturnIn(BaseModel):
    order_id: int
    reason: str


class WAConnectIn(BaseModel):
    phone_number_id: str
    access_token: str


@router.post("/auth/register")
def register(body: AuthIn):
    conn = get_db()
    try:
        conn.execute("INSERT INTO users(email, password_hash) VALUES (%s, %s)",
                     (body.email, hash_pw(body.password)))
        conn.commit()
    except psycopg.errors.UniqueViolation:
        raise HTTPException(status_code=400, detail="Ye email pehle se registered hai")
    finally:
        conn.close()
    return {"message": "registered"}


@router.post("/auth/login")
def login(body: AuthIn):
    conn = get_db()
    row = conn.execute("SELECT * FROM users WHERE email = %s", (body.email,)).fetchone()
    conn.close()
    if not row or row["password_hash"] != hash_pw(body.password):
        raise HTTPException(status_code=401, detail="Email ya password galat hai")
    token = secrets.token_urlsafe(32)
    sessions[token] = body.email
    return {"access_token": token, "token_type": "bearer"}


@router.get("/products/")
def list_products(user: str = Depends(current_user)):
    conn = get_db()
    rows = conn.execute("SELECT * FROM products ORDER BY id DESC").fetchall()
    conn.close()
    return rows


@router.post("/products/")
def add_product(p: ProductIn, user: str = Depends(current_user)):
    conn = get_db()
    row = conn.execute(
        "INSERT INTO products(name, price, stock, description) VALUES (%s, %s, %s, %s) RETURNING id",
        (p.name, p.price, p.stock, p.description)).fetchone()
    conn.commit()
    conn.close()
    return {"id": row["id"], **p.model_dump()}


@router.delete("/products/{pid}")
def delete_product(pid: int, user: str = Depends(current_user)):
    conn = get_db()
    conn.execute("DELETE FROM products WHERE id = %s", (pid,))
    conn.commit()
    conn.close()
    return {"message": "deleted"}


@router.get("/orders/")
def list_orders(user: str = Depends(current_user)):
    conn = get_db()
    rows = conn.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()
    conn.close()
    return rows


@router.put("/orders/{oid}/status")
def update_order_status(oid: int, body: OrderStatusIn, user: str = Depends(current_user)):
    conn = get_db()
    conn.execute("UPDATE orders SET status = %s WHERE id = %s", (body.status, oid))
    conn.commit()
    conn.close()
    return {"message": "updated"}


@router.get("/returns/")
def list_returns(user: str = Depends(current_user)):
    conn = get_db()
    rows = conn.execute("SELECT * FROM returns ORDER BY id DESC").fetchall()
    conn.close()
    return rows


@router.post("/returns/")
def add_return(body: ReturnIn, user: str = Depends(current_user)):
    conn = get_db()
    row = conn.execute(
        "INSERT INTO returns(order_id, reason) VALUES (%s, %s) RETURNING id",
        (body.order_id, body.reason)).fetchone()
    conn.commit()
    conn.close()
    return {"id": row["id"], **body.model_dump()}


@router.put("/returns/{rid}/status")
def update_return_status(rid: int, body: OrderStatusIn, user: str = Depends(current_user)):
    conn = get_db()
    conn.execute("UPDATE returns SET status = %s WHERE id = %s", (body.status, rid))
    conn.commit()
    conn.close()
    return {"message": "updated"}


@router.get("/whatsapp/status")
def whatsapp_status(user: str = Depends(current_user)):
    conn = get_db()
    rows = {r["key"]: r["value"] for r in
            conn.execute("SELECT key, value FROM settings").fetchall()}
    conn.close()
    phone = rows.get("phone_number_id", "")
    token = rows.get("access_token", "")
    return {"connected": bool(phone and token), "phone_number_id": phone}


@router.put("/whatsapp/connect")
def whatsapp_connect(body: WAConnectIn, user: str = Depends(current_user)):
    conn = get_db()
    conn.execute(
        "INSERT INTO settings(key, value) VALUES ('phone_number_id', %s) "
        "ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value", (body.phone_number_id,))
    conn.execute(
        "INSERT INTO settings(key, value) VALUES ('access_token', %s) "
        "ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value", (body.access_token,))
    conn.commit()
    conn.close()
    return {"message": "WhatsApp credentials save ho gaye"}