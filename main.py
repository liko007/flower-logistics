
import os
import re
import asyncio
import sqlite3
from urllib.parse import quote

from dotenv import load_dotenv
from telethon import TelegramClient, events

from aiogram import Bot, Dispatcher
from aiogram.types import (
    Message,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    CallbackQuery
)

load_dotenv()

API_ID = int(os.getenv("API_ID", "0"))
API_HASH = os.getenv("API_HASH", "")
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
MANAGER_ID = int(os.getenv("MANAGER_ID", "0"))
ADMIN_CHAT_ID = int(os.getenv("ADMIN_CHAT_ID", "0"))

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

client = TelegramClient(
    "flower_session",
    API_ID,
    API_HASH
)

db = sqlite3.connect("orders.db")
db.execute("""
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message_id INTEGER UNIQUE,
    order_number TEXT,
    order_text TEXT,
    status TEXT DEFAULT 'Новый'
)
""")
db.commit()


def create_card(text):
    number = re.search(
        r'заказ\s*№?\s*(\d+)',
        text,
        re.IGNORECASE
    )

    number = number.group(1) if number else "Не указан"

    return number, text.strip()


def keyboard(order_id, address):
    map_url = (
        "https://yandex.ru/maps/?text="
        + quote(address)
    )

    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="📍 Открыть в Яндекс Картах",
                url=map_url
            )
        ],
        [
            InlineKeyboardButton(
                text="✅ Доставлен",
                callback_data=f"done:{order_id}"
            )
        ]
    ])


@client.on(events.NewMessage(incoming=True))
async def receive_order(event):

    if not event.is_private:
        return

    if event.sender_id != MANAGER_ID:
        return

    text = event.raw_text.strip()

    if not text:
        return

    if not re.search(r'заказ', text, re.IGNORECASE):
        return

    number, order_text = create_card(text)

    cursor = db.execute("""
        INSERT OR IGNORE INTO orders
        (message_id, order_number, order_text)
        VALUES (?, ?, ?)
    """, (event.id, number, order_text))

    db.commit()

    if cursor.rowcount == 0:
        return

    order_id = cursor.lastrowid

    card = (
        f"🌸 ЗАКАЗ №{number}\n\n"
        f"{order_text}\n\n"
        f"Статус: 🟡 Новый"
    )

    await bot.send_message(
        ADMIN_CHAT_ID,
        card,
        reply_markup=keyboard(order_id, order_text)
    )

    print(f"Получен заказ №{number}")


@dp.callback_query(lambda c: c.data.startswith("done:"))
async def mark_done(callback: CallbackQuery):

    order_id = int(callback.data.split(":")[1])

    db.execute(
        "UPDATE orders SET status = ? WHERE id = ?",
        ("Доставлен", order_id)
    )
    db.commit()

    await callback.message.edit_text(
        callback.message.text.replace(
            "Статус: 🟡 Новый",
            "Статус: 🟢 Доставлен"
        ),
        reply_markup=None
    )

    await callback.answer("Заказ отмечен доставленным!")


async def main():

    print("Flower Logistics запускается...")

    await client.start()

    print("Личный Telegram подключён!")

    await asyncio.gather(
        dp.start_polling(bot),
        client.run_until_disconnected()
    )


if __name__ == "__main__":
    asyncio.run(main())
