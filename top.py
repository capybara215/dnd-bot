from aiogram import F
from aiogram.types import CallbackQuery

import data
from keyboards import back_kb
from utils import safe_edit


def register(dp):
    @dp.callback_query(F.data == "top")
    async def cb_top(callback: CallbackQuery):
        if not data.players:
            text = "Пока нет игроков."
        else:
            top = sorted(
                data.players.items(),
                key=lambda x: (x[1]["kills"], x[1]["level"]),
                reverse=True,
            )[:5]
            lines = ["🏆 Таблица лидеров:"]
            for i, (uid, p) in enumerate(top, 1):
                name = p.get("name", f"ID {uid}")
                lines.append(f"{i}. {name} — убийств {p['kills']}, уровень {p['level']}")
            text = "\n".join(lines)
        await callback.answer()
        await safe_edit(callback.message, text, back_kb())