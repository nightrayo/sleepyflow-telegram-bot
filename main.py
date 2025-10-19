import asyncio
import logging
import sqlite3, datetime
import matplotlib.pyplot as plt
import os
from io import BytesIO
from dotenv import load_dotenv

from aiogram import Bot, Dispatcher, F
from aiogram.types import (InlineKeyboardButton, InlineKeyboardMarkup, 
                           Message, ReactionTypeEmoji, CallbackQuery,
                           BufferedInputFile)
from aiogram.filters.command import CommandStart


load_dotenv()

BOT_TOKEN = os.getenv('BOT_TOKEN')

logging.basicConfig(level=logging.INFO)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

sleep_times = {}


with sqlite3.connect('sleep.db') as conn:
    cur = conn.cursor()
    cur.execute("""
                CREATE TABLE IF NOT EXISTS sleep_sessions (
                user_id INTEGER,
                sleep_time TEXT,
                wake_time TEXT,
                duration REAL)""")
    conn.commit()


keyboard = InlineKeyboardMarkup(inline_keyboard=[
    [
        InlineKeyboardButton(text="😴 I'm going to bed", callback_data='sleep'),
        InlineKeyboardButton(text="☀️ I woke up", callback_data='wake')
    ],
    [InlineKeyboardButton(text="📊 My statistics", callback_data='stats')]
])


def create_sleep_graph(user_id: int):
    with sqlite3.connect('sleep.db') as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT sleep_time, wake_time FROM sleep_sessions WHERE user_id = ? ORDER BY sleep_time",
            (user_id,)
        )
        rows = cur.fetchall()

    if not rows:
        return None
    
    sleep_times = [datetime.datetime.fromisoformat(s[0]) for s in rows]
    wake_times = [datetime.datetime.fromisoformat(s[1]) for s in rows]
    durations = [(w - s).total_seconds() / 3600 for s, w in zip(sleep_times, wake_times)]
    
    plt.figure(figsize=(8, 4))
    plt.bar(range(len(durations)), durations, color='skyblue')
    plt.xticks(range(len(durations)), [s.strftime("%d-%m") for s in sleep_times], rotation=45)
    plt.ylabel("Sleep hours")
    plt.title("Sleep schedule")
    plt.tight_layout()

    buffer = BytesIO()
    plt.savefig(buffer, format='png')
    buffer.seek(0)
    plt.close()
    return BufferedInputFile(buffer.getvalue(), filename="sleep_graph.png")


@dp.message(CommandStart())
async def start(message: Message):
    text = (
        "Hi! 🌙\n"
        "I'm your personal sleep assistant.\n\n"
        "I'll help you track your bedtime and wake-up times, "
        "analyze your routine, and suggest ways to get better sleep 😴\n\n"
        "Use commands:\n"
        "/sleep - when you go to bed\n"
        "/wake - when you woke up\n"
        "/stats - find out sleep statistics\n\n"
        "Ready to improve your sleep? 🌌" 
    )
    sticker_id = "CAACAgQAAxkBAAEPl0Vo86oB9X1xTK3TymsJhx2bbhXpMwACThAAAgneEVCumJVjPciWXzYE"

    await message.answer_sticker(sticker=sticker_id)
    await message.answer(text, reply_markup=keyboard)

    await bot.set_message_reaction(
        chat_id=message.chat.id,
        message_id=message.message_id,
        reaction=[ReactionTypeEmoji(emoji="😴")]
    )


@dp.callback_query(F.data == "sleep")
async def sleep_callback(callback: CallbackQuery):
    user_id = callback.from_user.id
    sleep_times[user_id] = datetime.datetime.now()
    await callback.message.answer("😴 Bedtime is fixed!")
    await callback.answer()


@dp.callback_query(F.data == "wake")
async def wake_callback(callback: CallbackQuery):
    user_id = callback.from_user.id
    if user_id not in sleep_times:
        await callback.message.answer("You didn't mark when you went to bed!")
        await callback.answer()

    sleep_time = sleep_times.pop(user_id)
    wake_time = datetime.datetime.now()
    duration = (wake_time - sleep_time).total_seconds() / 3600

    with sqlite3.connect('sleep.db') as conn:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO sleep_sessions VALUES (?, ?, ?, ?)",
            (user_id, str(sleep_time), str(wake_time), duration)
        )
        conn.commit()

    await callback.message.answer(f"☀️ Good morning! You slept for {duration:.3f}. hours")
    await callback.answer()


@dp.callback_query(F.data == "stats")
async def stats_callback(callback: CallbackQuery):
    user_id = callback.from_user.id
    with sqlite3.connect('sleep.db') as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT AVG(duration), COUNT(*) FROM sleep_sessions WHERE user_id = ?",
            (user_id,)
        )
        avg, count = cur.fetchone()

    graph = create_sleep_graph(user_id)

    if count == 0:
        await callback.message.answer("No sleep data yet 😴")

    if graph:
        await callback.message.answer_photo(photo=graph, caption=f"📊 Average sleep duration: {avg:.3f} hours.")
    else:
        await callback.message.answer("No sleep data yet 😴")


async def main():
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())