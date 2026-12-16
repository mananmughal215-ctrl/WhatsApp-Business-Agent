import os

import psycopg
from psycopg.rows import dict_row
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.models import User
from app.security import get_current_user

load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")
router = APIRouter()


def get_db():
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL is not set")
    return psycopg.connect(DATABASE_URL, row_factory=dict_row)


def init_db():
    conn = get_db()
    conn.execute("""CREATE TABLE IF NOT EXISTS products(
        id SERIAL PRIMARY KEY, name TEXT, price REAL, stock INTEGER, description TEXT)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS orders(
        id SERIAL PRIMARY KEY, customer_phone TEXT, product_id INTEGER, status TEXT DEFAULT 'pending')""")
    conn.execute("""CREATE TABLE IF NOT EXISTS returns(
        id SERIAL PRIMARY KEY, order_id INTEGER, reason TEXT, status TEXT DEFAULT 'requested')""")
    conn.execute("""CREATE TABLE IF NOT EXISTS settings(
        key TEXT PRIMARY KEY, value TEXT)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS wa_settings(
        owner_id INTEGER PRIMARY KEY,
        phone_number_id TEXT,
        waba_id TEXT,
        access_token TEXT,
        verify_token TEXT)""")

    conn.execute("ALTER TABLE products ADD COLUMN IF NOT EXISTS description TEXT")
    conn.execute("ALTER TABLE products ADD COLUMN IF NOT EXISTS stock INTEGER")
    conn.execute("ALTER TABLE products ADD COLUMN IF NOT EXISTS owner_id INTEGER")
    # Purani table mein owner_id NOT NULL tha; use optional kar dein
    conn.execute("ALTER TABLE products ALTER COLUMN owner_id DROP NOT NULL")
    conn.execute("ALTER TABLE orders ADD COLUMN IF NOT EXISTS quantity INTEGER DEFAULT 1")

    conn.commit()
    conn.close()


init_db()


def current_user(user: User = Depends(get_current_user)) -> User:
    """Logged-in user ka poora object wapas deta hai."""
    return user


# ---------- WhatsApp settings helpers (main.py bhi inhe use karta hai) ----------

def get_wa_by_owner(owner_id: int):
    conn = get_db()
    row = conn.execute("SELECT * FROM wa_settings WHERE owner_id = %s", (owner_id,)).fetchone()
    conn.close()
    return row


def get_wa_by_phone_id(phone_number_id: str):
    conn = get_db()
    row = conn.execute(
        "SELECT * FROM wa_settings WHERE phone_number_id = %s", (phone_number_id,)
    ).fetchone()
    conn.close()
    return row


def get_wa_by_verify_token(verify_token: str):
    conn = get_db()
    row = conn.execute(
        "SELECT * FROM wa_settings WHERE verify_token = %s", (verify_token,)
    ).fetchone()
    conn.close()
    return row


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
    waba_id: str = ""
    access_token: str
    verify_token: str


@router.get("/products/")
def list_products(user: User = Depends(current_user)):
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM products WHERE owner_id = %s ORDER BY id DESC", (user.id,)
    ).fetchall()
    conn.close()
    return rows


@router.post("/products/")
def add_product(p: ProductIn, user: User = Depends(current_user)):
    conn = get_db()
    row = conn.execute(
        "INSERT INTO products(name, price, stock, description, owner_id) "
        "VALUES (%s, %s, %s, %s, %s) RETURNING id",
        (p.name, p.price, p.stock, p.description, user.id)).fetchone()
    conn.commit()
    conn.close()
    return {"id": row["id"], **p.model_dump()}


@router.delete("/products/{pid}")
def delete_product(pid: int, user: User = Depends(current_user)):
    conn = get_db()
    cur = conn.execute("DELETE FROM products WHERE id = %s AND owner_id = %s", (pid, user.id))
    deleted = cur.rowcount
    conn.commit()
    conn.close()
    if deleted == 0:
        raise HTTPException(status_code=404, detail="Product nahi mila ya aap ka nahi hai")
    return {"message": "deleted"}


@router.get("/orders/")
def list_orders(user: User = Depends(current_user)):
    conn = get_db()
    rows = conn.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()
    conn.close()
    return rows


@router.put("/orders/{oid}/status")
def update_order_status(oid: int, body: OrderStatusIn, user: User = Depends(current_user)):
    conn = get_db()
    conn.execute("UPDATE orders SET status = %s WHERE id = %s", (body.status, oid))
    conn.commit()
    conn.close()
    return {"message": "updated"}


@router.get("/returns/")
def list_returns(user: User = Depends(current_user)):
    conn = get_db()
    rows = conn.execute("SELECT * FROM returns ORDER BY id DESC").fetchall()
    conn.close()
    return rows


@router.post("/returns/")
def add_return(body: ReturnIn, user: User = Depends(current_user)):
    conn = get_db()
    row = conn.execute(
        "INSERT INTO returns(order_id, reason) VALUES (%s, %s) RETURNING id",
        (body.order_id, body.reason)).fetchone()
    conn.commit()
    conn.close()
    return {"id": row["id"], **body.model_dump()}


@router.put("/returns/{rid}/status")
def update_return_status(rid: int, body: OrderStatusIn, user: User = Depends(current_user)):
    conn = get_db()
    conn.execute("UPDATE returns SET status = %s WHERE id = %s", (body.status, rid))
    conn.commit()
    conn.close()
    return {"message": "updated"}


@router.get("/whatsapp/status")
def whatsapp_status(user: User = Depends(current_user)):
    row = get_wa_by_owner(user.id)
    connected = bool(row and row["phone_number_id"] and row["access_token"])
    return {"connected": connected, "phone_number_id": row["phone_number_id"] if row else ""}


@router.put("/whatsapp/connect")
def whatsapp_connect(body: WAConnectIn, user: User = Depends(current_user)):
    # Verify token dusre user ka nahi hona chahiye, warna webhook ghalat user ko milega
    other = get_wa_by_verify_token(body.verify_token)
    if other and other["owner_id"] != user.id:
        raise HTTPException(
            status_code=400,
            detail="Ye Verify Token kisi aur account mein use ho raha hai. Naya token likhein.",
        )

    conn = get_db()
    conn.execute(
        """INSERT INTO wa_settings(owner_id, phone_number_id, waba_id, access_token, verify_token)
           VALUES (%s, %s, %s, %s, %s)
           ON CONFLICT (owner_id) DO UPDATE SET
             phone_number_id = EXCLUDED.phone_number_id,
             waba_id = EXCLUDED.waba_id,
             access_token = EXCLUDED.access_token,
             verify_token = EXCLUDED.verify_token""",
        (user.id, body.phone_number_id, body.waba_id, body.access_token, body.verify_token),
    )
    conn.commit()
    conn.close()
    return {"message": "WhatsApp credentials saved"}