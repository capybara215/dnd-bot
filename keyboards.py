from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

from data import WEAPONS, LOCATIONS, DEV_USER_ID, get_player


def main_menu_kb(user_id=None):
    rows = [
        [InlineKeyboardButton(text="⚔️ Арена", callback_data="arena"),
         InlineKeyboardButton(text="🛒 Магазин", callback_data="shop")],
        [InlineKeyboardButton(text="🗺 Локации", callback_data="locations"),
         InlineKeyboardButton(text="📜 Квесты", callback_data="quests")],
        [InlineKeyboardButton(text="🎒 Инвентарь", callback_data="inventory"),
         InlineKeyboardButton(text="📊 Статистика", callback_data="stats")],
        [InlineKeyboardButton(text="🏆 Топ", callback_data="top")],
    ]
    p = get_player(user_id) if user_id is not None else None
    if p and p.get("location") == "Лес":
        rows.insert(1, [InlineKeyboardButton(text="🌿 Добыча реагентов", callback_data="forest:menu")])
    if user_id == DEV_USER_ID:
        rows.append([InlineKeyboardButton(text="🎁 Выдать предмет", callback_data="admin_give")])
    if p and p.get("level", 1) >= 3:
        rows.append([InlineKeyboardButton(text="🥊 Ринг", callback_data="pvp_menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def back_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="menu")]
    ])


def shop_kb(p):
    rows = []
    for name, data in WEAPONS.items():
        if "price" not in data:
            continue
        is_consumable = data.get("type") == "consumable"
        is_book = data.get("type") == "book"
        owned = name in p["inventory"]
        if owned and not is_consumable and not is_book:
            label = f"✅ {name} (куплено)"
            cb = "shop:owned"
        elif is_consumable:
            label = f"🧪 {name} — {data['price']}g"
            cb = f"shop:buy:{name}"
        elif is_book:
            label = f"📖 {name} — {data['price']}g"
            cb = f"shop:buy:{name}"
        elif "dmg_min" in data:
            label = f"{name} — {data['dmg_min']}–{data['dmg_max']}, {data['price']}g"
            cb = f"shop:buy:{name}"
        else:
            label = f"{name} — {data['price']}g"
            cb = f"shop:buy:{name}"
        rows.append([InlineKeyboardButton(text=label, callback_data=cb)])
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def arena_kb(has_enemy):
    if has_enemy:
        return InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="⚔️ Атаковать", callback_data="arena:attack")],
            [InlineKeyboardButton(text="🏃 Сбежать", callback_data="arena:flee")],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="menu")],
        ])
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔍 Найти врага", callback_data="arena:spawn")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="menu")],
    ])


def locations_kb(p):
    rows = []
    for name, data in LOCATIONS.items():
        locked = p["level"] < data["min_level"]
        if locked:
            label = f"🔒 {name} (нужен ур. {data['min_level']})"
            cb = "locations:locked"
        elif p["location"] == name:
            label = f"📍 {name} (текущая)"
            cb = "locations:current"
        else:
            label = f"🗺 {name}"
            cb = f"locations:go:{name}"
        rows.append([InlineKeyboardButton(text=label, callback_data=cb)])
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def pvp_menu_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔍 Найти", callback_data="pvp_find")],
        [InlineKeyboardButton(text="⚔️ Создать", callback_data="pvp_create")],
        [InlineKeyboardButton(text="🏆 Гладиаторы", callback_data="pvp_gladiators")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="menu")],
    ])


def pvp_find_kb():
    import pvp
    rows = []
    for uid, ch in pvp.active_challenges.items():
        p = get_player(uid)
        if p:
            rows.append([InlineKeyboardButton(
                text=f"{p['name']} (ур. {p['level']})",
                callback_data=f"pvp_join:{uid}",
            )])
    if not rows:
        rows.append([InlineKeyboardButton(text="Нет активных заявок", callback_data="pvp_menu")])
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="pvp_menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)=rows)


def pvp_arena_kb(p):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🛡️ Блок", callback_data="pvp_block_menu")],
        [InlineKeyboardButton(text="🧪 Зелье", callback_data="pvp_potion")],
        [InlineKeyboardButton(text="🗡 Копьё", callback_data="pvp_spear")],
        [InlineKeyboardButton(text="🏃 Сбежать", callback_data="pvp_flee")],
    ])


def pvp_block_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🛡️ Голова", callback_data="pvp_block:голова")],
        [InlineKeyboardButton(text="🛡️ Торс", callback_data="pvp_block:торс")],
        [InlineKeyboardButton(text="🛡️ Ноги", callback_data="pvp_block:ноги")],
    ])


def pvp_hit_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⚔️ Голова", callback_data="pvp_hit:голова")],
        [InlineKeyboardButton(text="⚔️ Торс", callback_data="pvp_hit:торс")],
        [InlineKeyboardButton(text="⚔️ Ноги", callback_data="pvp_hit:ноги")],
    ])
if user_id == DEV_USER_ID:
    rows.append([InlineKeyboardButton(text="🎁 Выдать предмет", callback_data="admin_give")])
    rows.append([InlineKeyboardButton(text="🛠 Админ-панель", callback_data="adm_panel")])