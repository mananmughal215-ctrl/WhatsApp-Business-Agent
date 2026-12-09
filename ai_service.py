import os
import sqlite3
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
client = OpenAI(
    api_key=os.getenv("GROQ_API_KEY"),
    base_url="https://api.groq.com/openai/v1",
)

DB_PATH = Path(__file__).parent / "dashboard.db"


def load_products() -> list[tuple]:
    """dashboard.db ki products table se naam, price, stock, description lo."""
    try:
        conn = sqlite3.connect(DB_PATH)
        rows = conn.execute(
            "SELECT name, price, stock, description FROM products ORDER BY id"
        ).fetchall()
        conn.close()
        return rows
    except sqlite3.Error as e:
        print("DB error:", e)
        return []


def build_system_prompt() -> str:
    lines = []
    for name, price, stock, description in load_products():
        line = f"- {name}: Rs {price:g}, stock {stock}"
        if description:
            line += f" ({description})"
        lines.append(line)

    products_text = "\n".join(lines) if lines else "- Abhi koi product list mein nahi hai"

    return f"""Tum ek WhatsApp customer support assistant ho.
Sirf in products ki maloomat use karo:
{products_text}
Agar stock 0 ho to customer ko batao ke ye product abhi available nahi.
Agar koi maloomat na ho to customer ko kaho ke staff se rabta karein.
Chhote aur dostana jawab do. Roman Urdu mein jawab do.
Sirf final jawab do, koi soch ya explanation nahi."""


def get_ai_reply(user_message: str) -> str:
    response = client.chat.completions.create(
        model="openai/gpt-oss-20b",
        messages=[
            {"role": "system", "content": build_system_prompt()},
            {"role": "user", "content": user_message},
        ],
    )
    return response.choices[0].message.content