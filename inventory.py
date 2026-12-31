from collections import Counter

from aiogram import F
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

from data import WEAPONS, get_player, save_players
from utils import safe_edit


def inventory_kb(p):
    rows = []
    counts = Counter(p["inventory"])
    for item, count in counts.items():
        w = WEAPONS.get(item, {})
        icon = "🧪" if w.get("type") == "consumable" else "🗡"
        suffix = f" x{count}" if count > 1 else ""
        equipped = " ✅" if p.get("weapon") == item else ""
        rows.append([InlineKeyboardButton(
            text=f"{icon} {item}{suffix}{equipped}",
            callback_data=f"inv:item:{item}",
        )])
    if not rows:
        rows.append([InlineKeyboardButton(text="Инвентарь пуст", callback_data="inv:empty")])
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def item_text(item, count):
    w = WEAPONS[item]
    lines = []
    if w["type"] == "weapon":
        lines.append(f"🗡 {item}")
        lines.append(f"Урон: {w['dmg_min']}–{w['dmg_max']}")
        lines.append(f"Крит: {w['crit_min']}–{w['crit_max']}")
        lines.append(f"Шанс крита: {int(w['crit_chance'] * 100)}%")
        if w.get("special") == "crossbow":
            lines.append("Особое: «Мощный выстрел» — гарантированный крит, пропуск следующего хода")
        if "price" in w:
            lines.append(f"Цена: {w['price']}g")
    else:
        lines.append(f"🧪 {item} (x{count})")
        if w.get("effect") == "heal":
            lines.append(f"Восстанавливает {w['heal_min']}–{w['heal_max']} HP")
        elif w.get("effect") == "crit_weapon":
            lines.append("Следующий удар наносит крит-урон текущего оружия")
        if "price" in w:
            lines.append(f"Цена: {w['price']}g")
        lines.append("Используется только в бою.")
    return "\n".join(lines)


def item_kb(p, item):
    w = WEAPONS.get(item, {})
    rows = []
    if w.get("type") == "weapon":
        if p.get("weapon") == item:
            rows.append([InlineKeyboardButton(text="✅ Экипировано", callback_data="inv:equipped")])
        else:
            rows.append([InlineKeyboardButton(text="Экипировать", callback_data=f"inv:equip:{item}")])
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="inventory")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def register(dp):
    @dp.callback_query(F.data == "inventory")
    async def cb_inventory(callback: CallbackQuery):
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        await callback.answer()
        await safe_edit(callback.message, "🎒 Инвентарь\nВыбери предмет:", inventory_kb(p))

    @dp.callback_query(F.data.startswith("inv:item:"))
    async def cb_item(callback: CallbackQuery):
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        item = callback.data.split(":", 2)[2]
        if item not in p["inventory"] or item not in WEAPONS:
            await callback.answer("Предмет не найден", show_alert=True)
            return
        count = p["inventory"].count(item)
        await callback.answer()
        await safe_edit(callback.message, item_text(item, count), item_kb(p, item))

    @dp.callback_query(F.data.startswith("inv:equip:"))
    async def cb_equip(callback: CallbackQuery):
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        item = callback.data.split(":", 2)[2]
        if item not in p["inventory"] or item not in WEAPONS:
            await callback.answer("Предмет не найден", show_alert=True)
            return
        if WEAPONS[item].get("type") != "weapon":
            await callback.answer("Это не оружие", show_alert=True)
            return
        p["weapon"] = item
        save_players()
        await callback.answer(f"Экипировано: {item}")
        count = p["inventory"].count(item)
        await safe_edit(callback.message, item_text(item, count), item_kb(p, item))

    @dp.callback_query(F.data == "inv:equipped")
    async def cb_equipped(callback: CallbackQuery):
        await callback.answer("Уже экипировано")

    @dp.callback_query(F.data == "inv:empty")
    async def cb_empty(callback: CallbackQuery):
        await callback.answer("Инвентарь пуст", show_alert=True)