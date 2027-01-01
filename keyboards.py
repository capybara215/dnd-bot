from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

from data import WEAPONS, LOCATIONS, DEV_USER_ID, get_player


def main_menu_kb(user_id=None):
    rows = [
        [InlineKeyboardButton(text="⚔️ Арена", callback_data="arena")],
        [InlineKeyboardButton(text="🗺 Локации", callback_data="locations"),
         InlineKeyboardButton(text="📜 Квесты", callback_data="quests")],
        [InlineKeyboardButton(text="🎒 Инвентарь", callback_data="inventory"),
         InlineKeyboardButton(text="📊 Статистика", callback_data="stats")],
        [InlineKeyboardButton(text="🏆 Топ", callback_data="top")],
    ]
    p = get_player(user_id) if user_id is not None else None
    if p and p.get("location") == "Лес":
        rows.insert(1, [InlineKeyboardButton(text="🌿 Добыча реагентов", callback_data="forest:menu")])
    if p and p.get("location") == "Подземелье":
        rows.insert(1, [InlineKeyboardButton(text="⛏️ Добыча руды", callback_data="mining:menu")])
    if p and p.get("location") == "Город":
        rows.insert(1, [
            InlineKeyboardButton(text="🛒 Магазин", callback_data="shop"),
            InlineKeyboardButton(text="🔨 Кузнец", callback_data="craft:menu"),
        ])
    if user_id == DEV_USER_ID:
        rows.append([InlineKeyboardButton(text="🎁 Выдать предмет", callback_data="admin_give")])
        rows.append([InlineKeyboardButton(text="🛠 Админ-панель", callback_data="adm_panel")])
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


def pvp_waiting_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ Закрыть вызов", callback_data="pvp_close_challenge")],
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
    return InlineKeyboardMarkup(inline_keyboard=rows)


def pvp_round_kb(p, state):
    uid = p["_uid"]
    my_block = state.get("blocks", {}).get(uid)
    my_hit = state.get("hits_choice", {}).get(uid)
    ready = state.get("ready", {}).get(uid, False)

    def mark(part, chosen, base_icon):
        if chosen == part:
            return f"{base_icon} {part} ✅"
        return f"{base_icon} {part}"

    rows = [
        [
            InlineKeyboardButton(text=mark("голова", my_block, "🛡️"), callback_data="pvp_round:block:голова"),
            InlineKeyboardButton(text=mark("голова", my_hit, "⚔️"), callback_data="pvp_round:hit:голова"),
        ],
        [
            InlineKeyboardButton(text=mark("торс", my_block, "🛡️"), callback_data="pvp_round:block:торс"),
            InlineKeyboardButton(text=mark("торс", my_hit, "⚔️"), callback_data="pvp_round:hit:торс"),
        ],
        [
            InlineKeyboardButton(text=mark("ноги", my_block, "🛡️"), callback_data="pvp_round:block:ноги"),
            InlineKeyboardButton(text=mark("ноги", my_hit, "⚔️"), callback_data="pvp_round:hit:ноги"),
        ],
        [InlineKeyboardButton(text="🗡 Копьё", callback_data="pvp_round:spear")],
        [InlineKeyboardButton(text="🧪 Зелья", callback_data="pvp_round:potion_menu")],
        [
            InlineKeyboardButton(text="❎ Готово" if not ready else "✅ Готово", callback_data="pvp_round:ready"),
            InlineKeyboardButton(text="🏃 Сбежать", callback_data="pvp_round:flee"),
        ],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def pvp_potion_kb(p, state):
    from collections import Counter
    counts = Counter(p["inventory"])
    rows = []
    for item, count in counts.items():
        w = WEAPONS.get(item, {})
        if w.get("type") == "consumable" and (
            w.get("effect") == "heal" or w.get("effect") == "buff"
        ):
            rows.append([InlineKeyboardButton(
                text=f"🧪 {item} x{count}",
                callback_data=f"pvp_round:potion:{item}",
            )])
    if not rows:
        rows.append([InlineKeyboardButton(text="Нет зелий", callback_data="pvp_round:back")])
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="pvp_round:back")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def craft_menu_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⛏️ Кирки", callback_data="craft:cat:kirka"),
         InlineKeyboardButton(text="🗡 Мечи", callback_data="craft:cat:mech")],
        [InlineKeyboardButton(text="🪄 Посохи", callback_data="craft:cat:posoh"),
         InlineKeyboardButton(text="🏹 Луки", callback_data="craft:cat:luk")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="menu")],
    ])


def craft_list_kb(category):
    rows = []
    if category == "kirka":
        items = ["Каменная кирка", "Медная кирка", "Железная кирка", "Золотая кирка", "Вольфрамовая кирка"]
    elif category == "mech":
        items = ["Каменный меч", "Медный меч", "Железный меч", "Золотой меч", "Вольфрамовый меч"]
    elif category == "posoh":
        items = ["Каменный посох", "Медный посох", "Железный посох", "Золотой посох", "Вольфрамовый посох"]
    elif category == "luk":
        items = ["Каменный лук", "Медный лук", "Железный лук", "Золотой лук", "Вольфрамовый лук"]
    else:
        items = []
    for name in items:
        rows.append([InlineKeyboardButton(text=name, callback_data=f"craft:view:{name}")])
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="craft:menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def craft_back_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="craft:menu")],
    ])