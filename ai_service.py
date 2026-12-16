import os

import psycopg
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
client = OpenAI(
    api_key=os.getenv("GROQ_API_KEY"),
    base_url="https://api.groq.com/openai/v1",
)

DATABASE_URL = os.getenv("DATABASE_URL")


def load_products(owner_id: int) -> list[tuple]:
    """Sirf is user (owner_id) ke products Neon PostgreSQL se lata hai."""
    try:
        with psycopg.connect(DATABASE_URL) as conn:
            return conn.execute(
                "SELECT name, price, stock, description FROM products "
                "WHERE owner_id = %s ORDER BY id",
                (owner_id,),
            ).fetchall()
    except psycopg.Error as e:
        print("DB error:", e)
        return []


def build_system_prompt(owner_id: int) -> str:
    lines = []
    for name, price, stock, description in load_products(owner_id):
        line = f"- {name}: PKR {price:g}, stock {stock}"
        if description:
            line += f" ({description})"
        lines.append(line)

    products_text = "\n".join(lines) if lines else "- No products are listed yet"

    return f"""You are a WhatsApp customer support assistant.
Only use the product information below:
{products_text}
If stock is 0, tell the customer the product is currently not available.
If you do not have the information, tell the customer to contact our staff.
Give short and friendly answers. Reply in English.
Give only the final answer, with no thinking or explanation."""


def get_ai_reply(user_message: str, owner_id: int) -> str:
    response = client.chat.completions.create(
        model="openai/gpt-oss-20b",
        messages=[
            {"role": "system", "content": build_system_prompt(owner_id)},
            {"role": "user", "content": user_message},
        ],
    )
    return response.choices[0].message.content