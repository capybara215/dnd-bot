from collections import Counter

from aiogram import F
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

from data import WEAPONS, get_player, save_players
from utils import safe_edit


GEM_ICONS = {
    "Рубин": "💎🔴",
    "Топаз": "💎🟡",
    "Изумруд": "💎🟢",
    "Аметист": "💎🟣",
    "Янтарь": "💎🟠",
    "Сапфир": "💎🔵",
    "Гранат": "💎⚪",
    "Лунный камень": "💎🌙",
    "Солнечный камень": "💎☀️",
}

ITEM_ICONS = {
    "Трава": "🌿",
    "Гриб": "🍄",
    "Фрукт": "🍎",
    "Мох": "🌱",
    "Дерево": "🪵",
    "Камень": "🪨",
    "Медь": "🪨🟠",
    "Железо": "🪨🔘",
    "Золото": "🪨🟡",
    "Вольфрам": "🪨⚪",
    "Паутина": "🕸️",
    "Древний посох": "🪄",
}


def item_icon(item):
    w = WEAPONS.get(item, {})
    if item in ITEM_ICONS:
        return ITEM_ICONS[item]
    if item in GEM_ICONS:
        return GEM_ICONS[item]
    if w.get("type") == "consumable":
        return "🧪"
    if w.get("type") == "relic" or w.get("relic"):
        return "🔮"
    if w.get("type") == "tool":
        return "⛏️"
    if item.startswith("Амулет"):
        return "🧿" 
    if w.get("type") == "book":
        return "📖"
    return "🗡"


def inventory_kb(p):
    rows = []
    counts = Counter(p["inventory"])
    for item, count in counts.items():
        icon = item_icon(item)
        suffix = f" x{count}" if count > 1 else ""
        equipped = " ✅" if p.get("weapon") == item or p.get("relic") == item else ""
        rows.append([InlineKeyboardButton(
            text=f"{icon} {item}{suffix}{equipped}",
            callback_data=f"inv:item:{item}",
        )])
    if not rows:
        rows.append([InlineKeyboardButton(text="Инвентарь пуст", callback_data="inv:empty")])
    rows.append([InlineKeyboardButton(text="🥣 Котёл", callback_data="cauldron:open")])
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def item_text(item, count, p):
    w = WEAPONS[item]
    icon = item_icon(item)
    if w.get("type") == "book":
        return f"📖 {item}\n{w.get('desc', '')}"
    if w.get("type") in ("reagent", "resource"):
        return f"{icon} {item}\n{w.get('desc', '')}\nЦена продажи: {w.get('sell_price', 0)}g"
    if w.get("type") == "tool":
        return f"⛏️ {item}\n{w.get('desc', '')}\nЦена продажи: {w.get('sell_price', 0)}g"
    lines = []
    if w.get("type") == "weapon" and not w.get("relic"):
        lines.append(f"🗡 {item}")
        lines.append(f"Урон: {w['dmg_min']}–{w['dmg_max']}")
        lines.append(f"Крит: {w['crit_min']}–{w['crit_max']}")
        lines.append(f"Шанс крита: {int(w['crit_chance'] * 100)}%")
        if w.get("special") == "crossbow":
            lines.append("Особое: «Мощный выстрел» — гарантированный крит, пропуск следующего хода")
        if "price" in w:
            lines.append(f"Цена: {w['price']}g")
    elif w.get("type") == "relic" or w.get("relic"):
        lines.append(f"{icon} {item}")
        if "desc" in w:
            lines.append(w["desc"])
        if "sell_price" in w:
            lines.append(f"Цена продажи: {w['sell_price']}g")
        if item == "Древний посох":
            lines.append(f"Цикличный камень: {p.get('staff_cyclic') or 'пусто'}")
            lines.append(f"Драгоценный камень: {p.get('staff_gem') or 'пусто'}")
    else:
        lines.append(f"🧪 {item} (x{count})")
        if w.get("effect") == "heal":
            lines.append(f"Восстанавливает {w['heal_min']}–{w['heal_max']} HP")
        elif w.get("effect") == "crit_weapon":
            lines.append("Следующий удар наносит крит-урон текущего оружия")
        elif w.get("effect") == "buff":
            lines.append(w.get("desc", "Эффект"))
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
        if item == "Древний посох":
            rows.append([InlineKeyboardButton(text="🪄 Снарядить", callback_data="inv:staff")])
    elif w.get("type") == "relic":
        if item == "Амулет антизелени":
            if p.get("relic") == item:
                rows.append([InlineKeyboardButton(text="✅ Экипировано", callback_data="inv:equipped")])
            else:
                rows.append([InlineKeyboardButton(text="Экипировать", callback_data=f"inv:equip:{item}")])
    elif w.get("type") == "book":
        rows.append([InlineKeyboardButton(text="📖 Открыть", callback_data="book:open")])
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="inventory")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def staff_text(p):
    cyclic = p.get("staff_cyclic") or "пусто"
    gem = p.get("staff_gem") or "пусто"
    return f"🪄 Снаряжение посоха\nЦикличный камень: {cyclic}\nДрагоценный камень: {gem}"


def staff_kb(p):
    rows = []
    if p.get("staff_cyclic"):
        rows.append([InlineKeyboardButton(text=f"Вытащить {p['staff_cyclic']}", callback_data="inv:staff:remove:cyclic")])
    else:
        for item in p["inventory"]:
            w = WEAPONS.get(item, {})
            if w.get("subtype") == "cyclic":
                rows.append([InlineKeyboardButton(text=f"Вставить {item}", callback_data=f"inv:staff:insert:cyclic:{item}")])
    if p.get("staff_gem"):
        rows.append([InlineKeyboardButton(text=f"Вытащить {p['staff_gem']}", callback_data="inv:staff:remove:gem")])
    else:
        for item in p["inventory"]:
            w = WEAPONS.get(item, {})
            if w.get("subtype") == "gem":
                rows.append([InlineKeyboardButton(text=f"Вставить {item}", callback_data=f"inv:staff:insert:gem:{item}")])
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="inv:item:Древний посох")])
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
        await safe_edit(callback.message, item_text(item, count, p), item_kb(p, item))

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
        w = WEAPONS[item]
        if w.get("type") == "weapon":
            p["weapon"] = item
        elif item == "Амулет антизелени":
            p["relic"] = item
        else:
            await callback.answer("Это нельзя экипировать", show_alert=True)
            return
        save_players()
        await callback.answer(f"Экипировано: {item}")
        count = p["inventory"].count(item)
        await safe_edit(callback.message, item_text(item, count, p), item_kb(p, item))

    @dp.callback_query(F.data == "inv:staff")
    async def cb_staff(callback: CallbackQuery):
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        if "Древний посох" not in p["inventory"]:
            await callback.answer("Посох не в инвентаре", show_alert=True)
            return
        await callback.answer()
        await safe_edit(callback.message, staff_text(p), staff_kb(p))

    @dp.callback_query(F.data.startswith("inv:staff:insert:cyclic:"))
    async def cb_staff_insert_cyclic(callback: CallbackQuery):
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        item = callback.data.split(":")[-1]
        if item not in p["inventory"] or WEAPONS.get(item, {}).get("subtype") != "cyclic":
            await callback.answer("Нет такого камня", show_alert=True)
            return
        p["staff_cyclic"] = item
        p["inventory"].remove(item)
        save_players()
        await callback.answer(f"Вставлено: {item}")
        await safe_edit(callback.message, staff_text(p), staff_kb(p))

    @dp.callback_query(F.data.startswith("inv:staff:insert:gem:"))
    async def cb_staff_insert_gem(callback: CallbackQuery):
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        item = callback.data.split(":")[-1]
        if item not in p["inventory"] or WEAPONS.get(item, {}).get("subtype") != "gem":
            await callback.answer("Нет такого камня", show_alert=True)
            return
        if p.get("staff_gem"):
            await callback.answer("Слот занят", show_alert=True)
            return
        p["staff_gem"] = item
        p["inventory"].remove(item)
        save_players()
        await callback.answer(f"Вставлено: {item}")
        await safe_edit(callback.message, staff_text(p), staff_kb(p))

    @dp.callback_query(F.data == "inv:staff:remove:cyclic")
    async def cb_staff_remove_cyclic(callback: CallbackQuery):
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        item = p.get("staff_cyclic")
        if not item:
            await callback.answer("Пусто", show_alert=True)
            return
        p["inventory"].append(item)
        p["staff_cyclic"] = None
        save_players()
        await callback.answer(f"Вытащено: {item}")
        await safe_edit(callback.message, staff_text(p), staff_kb(p))

    @dp.callback_query(F.data == "inv:staff:remove:gem")
    async def cb_staff_remove_gem(callback: CallbackQuery):
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        item = p.get("staff_gem")
        if not item:
            await callback.answer("Пусто", show_alert=True)
            return
        p["inventory"].append(item)
        p["staff_gem"] = None
        save_players()
        await callback.answer(f"Вытащено: {item}")
        await safe_edit(callback.message, staff_text(p), staff_kb(p))

    @dp.callback_query(F.data == "inv:equipped")
    async def cb_equipped(callback: CallbackQuery):
        await callback.answer("Уже экипировано")

    @dp.callback_query(F.data == "inv:empty")
    async def cb_empty(callback: CallbackQuery):
        await callback.answer("Инвентарь пуст", show_alert=True)