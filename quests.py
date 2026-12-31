import random
import time

from aiogram import F
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

from data import get_player, save_players, DEV_USER_ID
from keyboards import back_kb
from utils import safe_edit


def quests_kb(p):
    rows = []
    if p.get("dungeon_ready"):
        rows.append([InlineKeyboardButton(text="🗺 Войти в схрон", callback_data="dungeon:enter")])
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def register(dp):
    @dp.callback_query(F.data == "quests")
    async def cb_quests(callback: CallbackQuery):
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return

        now = time.time()
        uid = callback.from_user.id

        if uid == DEV_USER_ID:
            p["dungeon_ready"] = True
            p["dungeon_next_time"] = 0
        else:
            next_time = p.get("dungeon_next_time", 0)
            if now >= next_time and not p.get("dungeon_ready"):
                p["dungeon_ready"] = True
                p["dungeon_next_time"] = now + random.randint(600, 900)
        save_players()

        q = p["quest"]
        status = "выполнен ✅" if q["done"] else f"{q['progress']}/{q['goal']}"
        lines = [f"📜 Квест: {q['name']}", f"Прогресс: {status}"]

        if p.get("dungeon_ready"):
            lines.append("\n🗺 Доступен схрон! Зачисти его, пока он не обрушился.")
        else:
            wait = int(p.get("dungeon_next_time", 0) - now)
            if wait > 0:
                lines.append(f"\n⏳ Следующий схрон через {wait // 60} мин {wait % 60} сек.")

        await callback.answer()
        await safe_edit(callback.message, "\n".join(lines), quests_kb(p))