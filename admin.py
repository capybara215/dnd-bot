from aiogram import F
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

from data import WEAPONS, DEV_USER_ID, get_player, save_players
from utils import safe_edit


def admin_kb():
    rows = []
    items = list(WEAPONS.keys())
    for i in range(0, len(items), 2):
        row = []
        for item in items[i:i + 2]:
            row.append(InlineKeyboardButton(text=item, callback_data=f"adm:give:{item}"))
        rows.append(row)
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def register(dp):
    @dp.callback_query(F.data == "admin_give")
    async def cb_admin_give(callback: CallbackQuery):
        if callback.from_user.id != DEV_USER_ID:
            await callback.answer("Нет доступа", show_alert=True)
            return
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        await callback.answer()
        await safe_edit(callback.message, "🎁 Выдать предмет:", admin_kb())

    @dp.callback_query(F.data.startswith("adm:give:"))
    async def cb_adm_give(callback: CallbackQuery):
        if callback.from_user.id != DEV_USER_ID:
            await callback.answer("Нет доступа", show_alert=True)
            return
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        item = callback.data.split(":", 2)[2]
        if item not in WEAPONS:
            await callback.answer("Нет такого предмета", show_alert=True)
            return
        p["inventory"].append(item)
        save_players()
        await callback.answer(f"Выдано: {item}")
        await safe_edit(callback.message, f"🎁 Выдать предмет:\n\nВыдано: {item}", admin_kb())