from aiogram import F
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

from data import LOCATIONS, get_player, save_players
from keyboards import locations_kb
from utils import safe_edit


def locations_text(p):
    cur = p["location"]
    loc = LOCATIONS[cur]
    return (
        f"🗺 Текущая локация: {cur}\n"
        f"{loc['desc']}\n"
        f"Враги здесь: {', '.join(loc['enemies']) if loc['enemies'] else 'нет'}\n"
        f"Твой уровень: {p['level']}"
    )


def location_actions_kb(p):
    rows = []
    if p["location"] == "Лес":
        rows.append([InlineKeyboardButton(text="🌿 Добыча реагентов", callback_data="forest:menu")])
    if p["location"] == "Подземелье":
        rows.append([InlineKeyboardButton(text="⛏️ Добыча руды", callback_data="mining:menu")])
    if p["location"] == "Город":
        rows.append([InlineKeyboardButton(text="🏘️ Город", callback_data="city:menu")])
    rows.append([InlineKeyboardButton(text="⬅️ К локациям", callback_data="locations")])
    rows.append([InlineKeyboardButton(text="🏠 В меню", callback_data="menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def register(dp):
    @dp.callback_query(F.data == "locations")
    async def cb_locations(callback: CallbackQuery):
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        await callback.answer()
        await safe_edit(callback.message, locations_text(p), locations_kb(p))

    @dp.callback_query(F.data.startswith("locations:go:"))
    async def cb_go(callback: CallbackQuery):
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        name = callback.data.split(":", 2)[2]
        if name not in LOCATIONS:
            await callback.answer("Нет такой локации", show_alert=True)
            return
        if p["level"] < LOCATIONS[name]["min_level"]:
            await callback.answer("Уровень слишком мал", show_alert=True)
            return
        if p["enemy"] is not None:
            await callback.answer("Сначала закончи бой на арене!", show_alert=True)
            return
        p["location"] = name
        save_players()
        await callback.answer(f"Перемещение: {name}")
        await safe_edit(callback.message, locations_text(p), location_actions_kb(p))

    @dp.callback_query(F.data == "locations:locked")
    async def cb_locked(callback: CallbackQuery):
        await callback.answer("Локация ещё закрыта", show_alert=True)

    @dp.callback_query(F.data == "locations:current")
    async def cb_current(callback: CallbackQuery):
        await callback.answer("Ты уже здесь", show_alert=True)