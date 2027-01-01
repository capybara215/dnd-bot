import io
import os
import random
import time
from copy import deepcopy

from aiogram import F
from aiogram.types import (
    CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton,
    BufferedInputFile, InputMediaPhoto,
)

from data import (
    ENEMIES, WEAPONS, LOCATIONS, get_player, save_players,
    is_dead, dead_remaining, mark_dead, track_msg, clear_bot_msgs,
)
from keyboards import main_menu_kb
from utils import (
    roll_player_attack, roll_enemy_attack, roll_potion_heal,
    format_breakdown,
)
from forest import is_gathering
from pvp import is_in_pvp

from PIL import Image, ImageDraw

active_dungeons = {}
LOOT_POOL = ["Меч", "Лук", "Топор", "Арбалет", "Копьё", "Зелье регенерации"]

ASSETS_DIR = "assets"

STRONG_ENEMIES = ["Орк", "Огр", "Тёмный маг"]
WEAK_ENEMIES = ["Гоблин", "Скелет", "Волк"]


def load_icon(name, size=None):
    path = os.path.join(ASSETS_DIR, name)
    if os.path.exists(path):
        try:
            img = Image.open(path).convert("RGBA")
            if size:
                img.thumbnail((size, size))
            return img
        except Exception:
            return None
    return None


def load_icon_fixed(name, w, h):
    path = os.path.join(ASSETS_DIR, name)
    if os.path.exists(path):
        try:
            img = Image.open(path).convert("RGBA")
            return img.resize((w, h))
        except Exception:
            return None
    return None


ROOM_ICON_SIZE = 90
PLAYER_ICON_SIZE = 34
ENEMY_ICON_SIZE = 28
LOOT_ICON_SIZE = 20
STAR_ICON_SIZE = 20

ICON_PLAYER = load_icon("player.png", PLAYER_ICON_SIZE)
ICON_ENEMY_FALLBACK = load_icon("enemy.png", ENEMY_ICON_SIZE)
ICON_LOOT = load_icon("loot.png", LOOT_ICON_SIZE)
ICON_ROOM = load_icon("room.png", ROOM_ICON_SIZE)
ICON_ROOM_FOG = load_icon("room_fog.png", ROOM_ICON_SIZE)
ICON_ROOM_ENEMY = load_icon("room_enemy.png", ROOM_ICON_SIZE)
ICON_ROOM_RELIC = load_icon("room_relic.png", ROOM_ICON_SIZE)
ICON_STAR = load_icon("star.png", STAR_ICON_SIZE)
BACKGROUND = load_icon("background.png")

CORR_H = load_icon("corridor_h.png")
CORR_V = load_icon("corridor_v.png")

ENEMY_ICONS = {
    "Гоблин": load_icon("enemy_goblin.png", ENEMY_ICON_SIZE),
    "Скелет": load_icon("enemy_skeleton.png", ENEMY_ICON_SIZE),
    "Волк": load_icon("enemy_wolf.png", ENEMY_ICON_SIZE),
    "Орк": load_icon("enemy_orc.png", ENEMY_ICON_SIZE),
    "Огр": load_icon("enemy_ogre.png", ENEMY_ICON_SIZE),
    "Тёмный маг": load_icon("enemy_mage.png", ENEMY_ICON_SIZE),
    "Паук": load_icon("enemy_spider.png", ENEMY_ICON_SIZE),
    "Мать пауков": load_icon("enemy_mother_spider.png", ENEMY_ICON_SIZE),
}


def enemy_icon(name):
    return ENEMY_ICONS.get(name) or ICON_ENEMY_FALLBACK


def hp_line(hp, max_hp):
    if max_hp > 0 and hp / max_hp < 0.25:
        return f"хп: {hp}/{max_hp} ⚠️"
    return f"хп: {hp}/{max_hp}"


def roll_room_type():
    r = random.random()
    if r < 0.10:
        return "empty"
    elif r < 0.60:
        return "enemy"
    elif r < 0.80:
        return "loot"
    elif r < 0.90:
        return "enemy_loot"
    else:
        return "relic"


def is_edge(pos, size):
    x, y = pos
    return x == 0 or y == 0 or x == size - 1 or y == size - 1


def generate_dungeon(user_id, level, location):
    big = random.random() < 0.20
    if big:
        size = 5
        target_rooms = random.randint(12, 20)
        start = (2, 2)
    else:
        size = 3
        target_rooms = random.randint(5, 9)
        start = (1, 1)

    rooms = {}
    rooms[start] = {
        "pos": start, "neighbors": {}, "enemies": [], "loot": None,
        "cleared": True, "visited": True, "relic": False,
    }
    attempts = 0
    while len(rooms) < target_rooms and attempts < target_rooms * 50:
        attempts += 1
        base = random.choice(list(rooms.keys()))
        dx, dy = random.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
        nx, ny = base[0] + dx, base[1] + dy
        if not (0 <= nx < size and 0 <= ny < size):
            continue
        if (nx, ny) in rooms:
            continue
        rooms[(nx, ny)] = {
            "pos": (nx, ny), "neighbors": {}, "enemies": [], "loot": None,
            "cleared": False, "visited": False, "relic": False,
        }
        rooms[base]["neighbors"][(dx, dy)] = (nx, ny)
        rooms[(nx, ny)]["neighbors"][(-dx, -dy)] = base

    relic_room = None
    edge_rooms = [pos for pos in rooms if pos != start and is_edge(pos, size)]
    if edge_rooms and random.random() < 0.10:
        relic_room = random.choice(edge_rooms)

    for pos, room in rooms.items():
        if pos == start:
            continue
        if pos == relic_room:
            room["relic"] = True
            r = random.random()
            if r < 0.5:
                room["loot"] = "Мешок с золотом"
            elif r < 0.6:
                room["loot"] = random.choice(["Лунный камень", "Солнечный камень"])
            elif r < 0.75:
                room["loot"] = random.choice(["Изумруд", "Рубин", "Топаз", "Аметист", "Янтарь", "Сапфир", "Гранат"])
            else:
                room["loot"] = random.choice(["Каменный посох", "Амулет антизелени"])
            continue
        rtype = roll_room_type()
        if rtype in ("enemy", "enemy_loot"):
            room["cleared"] = False
        elif rtype == "loot":
            room["loot"] = random.choice(LOOT_POOL)
        elif rtype == "enemy_loot":
            room["loot"] = random.choice(LOOT_POOL)

    adjacent_to_relic = set()
    if relic_room:
        for (dx, dy), nb in rooms[relic_room]["neighbors"].items():
            adjacent_to_relic.add(nb)

    enemy_rooms = [pos for pos in rooms if pos != start and pos != relic_room]
    random.shuffle(enemy_rooms)
    for pos in enemy_rooms:
        room = rooms[pos]
        if room["relic"]:
            continue
        if room["cleared"]:
            continue
        room_budget = 4 + (1 if room["loot"] else 0)
        is_strong = pos in adjacent_to_relic
        if is_strong:
            room_budget *= 2
        spawned = 0
        while room_budget > 0 and spawned < 3:
            if is_strong and spawned == 0:
                while True:
                    affordable_strong = [n for n in STRONG_ENEMIES if ENEMIES[n]["cost"] <= room_budget]
                    if affordable_strong:
                        break
                    room_budget += 1
                name = random.choice(affordable_strong)
            else:
                pool = WEAK_ENEMIES if spawned > 0 or not is_strong else STRONG_ENEMIES
                affordable = [n for n in pool if ENEMIES[n]["cost"] <= room_budget]
                if not affordable:
                    break
                name = random.choice(affordable)
            e = deepcopy(ENEMIES[name])
            e["name"] = name
            room["enemies"].append(e)
            room_budget -= ENEMIES[name]["cost"]
            spawned += 1
        if room["enemies"]:
            room["cleared"] = False

    # Мать пауков в 5x5 схроне в комнате напротив реликвии
    if relic_room and size == 5:
        opposite = (size - 1 - relic_room[0], size - 1 - relic_room[1])
        if opposite in rooms and opposite != start:
            room = rooms[opposite]
            if not room["relic"]:
                e = deepcopy(ENEMIES["Мать пауков"])
                e["name"] = "Мать пауков"
                room["enemies"].append(e)
                room["cleared"] = False

    dungeon = {
        "rooms": rooms,
        "pos": start,
        "prev_pos": None,
        "budget": 0,
        "location": location,
        "created": time.time(),
        "msg_id": None,
        "size": size,
    }
    active_dungeons[user_id] = dungeon
    return dungeon


def paste_icon(img, icon, cx, cy):
    if icon is None:
        return
    w, h = icon.size
    img.paste(icon, (cx - w // 2, cy - h // 2), icon)


def draw_hp_bar(d, x, y, hp, max_hp, width=60):
    ratio = max(0, min(1, hp / max_hp if max_hp else 0))
    d.rectangle([x, y, x + width, y + 8], outline="black", width=1)
    fill = int(width * ratio)
    color = (60, 180, 60) if ratio > 0.5 else ((200, 180, 40) if ratio > 0.25 else (200, 60, 60))
    d.rectangle([x + 1, y + 1, x + 1 + (fill - 2 if fill > 2 else 0), y + 7], fill=color)
    d.text((x, y - 11), f"{hp}/{max_hp}", fill="black")


def all_cleared(dungeon):
    for room in dungeon["rooms"].values():
        if room["enemies"] and not room["cleared"]:
            return False
        if room["loot"]:
            return False
    return True


def render_map(dungeon, player=None):
    size = dungeon.get("size", 3)
    cell = 100 if size == 5 else 140
    canvas_size = size * cell

    if BACKGROUND:
        bg = BACKGROUND.copy().resize((canvas_size, canvas_size))
        img = bg.convert("RGB")
    else:
        img = Image.new("RGB", (canvas_size, canvas_size), (245, 245, 245))
    d = ImageDraw.Draw(img)
    rooms = dungeon["rooms"]

    corr_thickness = max(12, cell // 10)
    corr_length = cell - 30
    for pos, room in rooms.items():
        x, y = pos
        cx, cy = x * cell + cell // 2, y * cell + cell // 2
        for (dx, dy), nb in room["neighbors"].items():
            nx, ny = nb
            ncx, ncy = nx * cell + cell // 2, ny * cell + cell // 2
            mx, my = (cx + ncx) // 2, (cy + ncy) // 2
            if abs(dx) == 1:
                icon = CORR_H
                if icon:
                    resized = icon.resize((corr_length, corr_thickness))
                    paste_icon(img, resized, mx, my)
                else:
                    d.line([cx, cy, ncx, ncy], fill=(128, 128, 128), width=corr_thickness)
            elif abs(dy) == 1:
                icon = CORR_V
                if icon:
                    resized = icon.resize((corr_thickness, corr_length))
                    paste_icon(img, resized, mx, my)
                else:
                    d.line([cx, cy, ncx, ncy], fill=(128, 128, 128), width=corr_thickness)

    for pos, room in rooms.items():
        x, y = pos
        x0, y0 = x * cell + 15, y * cell + 15
        x1, y1 = x0 + cell - 30, y0 + cell - 30
        cx, cy = (x0 + x1) // 2, (y0 + y1) // 2

        if not room["visited"]:
            icon = ICON_ROOM_FOG
        elif room["relic"] and not room["cleared"]:
            icon = ICON_ROOM_RELIC
        elif room["enemies"] and not room["cleared"]:
            icon = ICON_ROOM_ENEMY
        else:
            icon = ICON_ROOM

        if icon:
            paste_icon(img, icon, cx, cy)
        else:
            if pos == dungeon["pos"]:
                color = (140, 210, 140)
            elif room["enemies"] and not room["cleared"]:
                color = (230, 140, 140)
            elif room["cleared"]:
                color = (190, 190, 190)
            else:
                color = (235, 235, 235)
            d.rectangle([x0, y0, x1, y1], fill=color, outline="black", width=3)

    for pos, room in rooms.items():
        if not room["visited"]:
            continue
        x, y = pos
        x0, y0 = x * cell + 15, y * cell + 15
        x1, y1 = x0 + cell - 30, y0 + cell - 30
        cx, cy = (x0 + x1) // 2, (y0 + y1) // 2

        if room["enemies"] and not room["cleared"]:
            n = len(room["enemies"])
            spacing = 28
            for i, e in enumerate(room["enemies"]):
                ex = cx - spacing * (n - 1) + i * spacing * 2
                ey = y0 + 22
                icon = enemy_icon(e["name"])
                if icon:
                    paste_icon(img, icon, ex, ey)
                else:
                    d.rectangle([ex - 10, ey - 10, ex + 10, ey + 10], fill=(200, 60, 60), outline="black")
                draw_hp_bar(d, ex - 25, ey + 22, e["hp"], e["max_hp"], width=50)

        if pos == dungeon["pos"]:
            paste_icon(img, ICON_PLAYER, cx, cy + 16)

    if ICON_STAR:
        for pos, room in rooms.items():
            if not room["visited"]:
                continue
            if room["loot"]:
                x, y = pos
                x0, y0 = x * cell + 15, y * cell + 15
                x1, y1 = x0 + cell - 30, y0 + cell - 30
                paste_icon(img, ICON_STAR, x1 - 12, y0 + 12)
    if all_cleared(dungeon) and ICON_STAR:
        paste_icon(img, ICON_STAR, canvas_size - 18, canvas_size - 18)

    if player:
        draw_hp_bar(d, 8, canvas_size - 18, player["hp"], player["max_hp"], width=120)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


def room_text(dungeon):
    room = dungeon["rooms"][dungeon["pos"]]
    lines = [f"Схрон. Ты в комнате {dungeon['pos']}."]
    if room["enemies"] and not room["cleared"]:
        names = ", ".join(e["name"] for e in room["enemies"])
        lines.append(f"Враги: {names}")
        for e in room["enemies"]:
            lines.append(f"  {e['name']}: {e['hp']}/{e['max_hp']}")
    elif room["cleared"]:
        lines.append("Комната зачищена.")
    if room["relic"]:
        lines.append("Здесь реликвия!")
    if room["loot"]:
        lines.append(f"Лут: {room['loot']}")
    return "\n".join(lines)


def room_kb(dungeon):
    room = dungeon["rooms"][dungeon["pos"]]
    rows = []
    dirs = {(-1, 0): "⬅️ Запад", (1, 0): "➡️ Восток", (0, -1): "⬆️ Север", (0, 1): "⬇️ Юг"}
    for (dx, dy), label in dirs.items():
        if (dx, dy) in room["neighbors"]:
            rows.append([InlineKeyboardButton(text=label, callback_data=f"dun:move:{dx}:{dy}")])
    if room["loot"]:
        rows.append([InlineKeyboardButton(text="🎁 Подобрать лут", callback_data="dun:loot")])
    rows.append([InlineKeyboardButton(text="🚪 Выйти из схрона", callback_data="dun:exit")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def battle_kb(p):
    rows = [[InlineKeyboardButton(text="⚔️ Атаковать", callback_data="dun:attack")]]
    if p.get("weapon") == "Арбалет":
        rows.append([InlineKeyboardButton(text="🎯 Мощный выстрел", callback_data="dun:crossbow")])
    if "Копьё" in p["inventory"] and p.get("weapon"):
        rows.append([InlineKeyboardButton(text="🗡 Копьё (крит)", callback_data="dun:spear")])
    if "Зелье регенерации" in p["inventory"]:
        rows.append([InlineKeyboardButton(text="🧪 Зелье (50–75 HP)", callback_data="dun:potion")])
    rows.append([InlineKeyboardButton(text="🏃 Сбежать", callback_data="dun:flee")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def battle_text(p, enemy):
    return (
        f"«{enemy['name']}»:\n"
        f"{hp_line(enemy['hp'], enemy['max_hp'])}\n\n"
        f"«{p['name']}»:\n"
        f"{hp_line(p['hp'], p['max_hp'])}\n"
        f"оружие: {p['weapon'] or 'нет'}"
    )


def current_enemy(room):
    if room["cleared"]:
        return None
    for e in room["enemies"]:
        if e["hp"] > 0:
            return e
    return None


async def send_dungeon(callback, user_id):
    d = active_dungeons.get(user_id)
    if d is None:
        await callback.message.answer("Схрон недоступен.", reply_markup=main_menu_kb(user_id))
        return
    p = get_player(user_id)
    room = d["rooms"][d["pos"]]

    map_buf = BufferedInputFile(render_map(d, p).read(), filename=f"map_{int(time.time()*1000)}.png")
    enemy = current_enemy(room)
    caption = battle_text(p, enemy) if enemy else room_text(d)
    kb = battle_kb(p) if enemy else room_kb(d)

    if d.get("msg_id"):
        try:
            await callback.bot.edit_message_media(
                chat_id=d["chat_id"],
                message_id=d["msg_id"],
                media=InputMediaPhoto(media=map_buf, caption=caption),
                reply_markup=kb,
            )
            return
        except Exception:
            pass

    await clear_bot_msgs(callback.bot, p, callback.message.chat.id)
    msg = await callback.message.answer_photo(map_buf, caption=caption, reply_markup=kb)
    d["msg_id"] = msg.message_id
    d["chat_id"] = msg.chat.id
    track_msg(p, msg)


def enemy_counterattack(p, enemy):
    if p.get("weapon") == "Каменный посох" and p.get("staff_gem") == "Аметист" and random.random() < 0.1:
        return "Аметист заблокировал удар!", False
    e_dmg, e_crit = roll_enemy_attack(enemy)
    p["hp"] -= e_dmg
    prefix = "💥 КРИТ! " if e_crit else ""
    line = f"{prefix}{enemy['name']} нанёс {e_dmg} урона. У тебя {max(p['hp'], 0)}/{p['max_hp']} HP.\n"
    if p["hp"] <= 0:
        p["hp"] = p["max_hp"]
        p["enemy"] = None
        p["skip_turn"] = False
        p["next_crit"] = False
        mark_dead(p, ENEMIES[enemy["name"]]["death_time"])
        save_players()
        return line + "Ты погиб! Схрон разрушен.", True
    return line, False


def dungeon_attack(p, d, guaranteed_crit=False, skip_next=False):
    room = d["rooms"][d["pos"]]
    enemy = current_enemy(room)
    if enemy is None:
        room["cleared"] = True
        return "Врагов нет.", room_kb(d), False
    if p.get("skip_turn"):
        p["skip_turn"] = False
        line, dead = enemy_counterattack(p, enemy)
        if dead:
            active_dungeons.pop(p["_uid"], None)
            return "Ты пропустил ход.\n" + line, main_menu_kb(p["_uid"]), True
        return f"Ты пропустил ход.\n{line}", battle_kb(p), False

    use_crit = guaranteed_crit or p.get("next_crit", False)
    dmg, p_crit, parts = roll_player_attack(p, target=enemy, guaranteed_crit=use_crit)
    p["next_crit"] = False
    enemy["hp"] -= dmg
    if enemy["hp"] < 0:
        enemy["hp"] = 0
    prefix = "💥 КРИТ! " if p_crit else ""
    breakdown = format_breakdown(dmg, parts)

    if p.get("staff_gem") == "Рубин":
        for other in room["enemies"]:
            if other is not enemy and other["hp"] > 0:
                other["hp"] -= int(enemy["max_hp"] * 0.1)
                if other["hp"] < 0:
                    other["hp"] = 0

    if p.get("staff_gem") == "Янтарь" and random.random() < 0.1:
        enemy["vulnerable"] = True

    if enemy["hp"] <= 0:
        p["kills"] += 1
        gold, xp = 20, 30
        if p.get("staff_gem") == "Топаз":
            gold *= 2
        p["gold"] += gold
        p["xp"] += xp

        # дроп паутины
        drop = ENEMIES.get(enemy["name"], {}).get("loot_chance")
        if drop:
            for item, chance in drop.items():
                if random.random() < chance:
                    p["inventory"].append(item)

        if p.get("staff_gem") == "Сапфир":
            candidates = []
            for r in d["rooms"].values():
                for e in r["enemies"]:
                    if e["hp"] > 0 and e is not enemy:
                        candidates.append(e)
            if candidates:
                target = random.choice(candidates)
                dmg2, _, _ = roll_player_attack(p, target=target, guaranteed_crit=True)
                target["hp"] -= dmg2
                if target["hp"] < 0:
                    target["hp"] = 0

        # мать пауков распадается на пауков
        if enemy["name"] == "Мать пауков":
            for _ in range(random.randint(3, 4)):
                e2 = deepcopy(ENEMIES["Паук"])
                e2["name"] = "Паук"
                room["enemies"].append(e2)
            room["cleared"] = False
            save_players()
            return f"{prefix}{breakdown}\nТы победил {enemy['name']}! +{gold} золота, +{xp} XP.\nОна распалась на пауков!", battle_kb(p), False

        next_enemy = current_enemy(room)
        if next_enemy is None:
            room["cleared"] = True
            save_players()
            return f"{prefix}{breakdown}\nТы победил {enemy['name']}! +{gold} золота, +{xp} XP.\nКомната зачищена.", room_kb(d), False
        save_players()
        return f"{prefix}{breakdown}\nТы победил {enemy['name']}! +{gold} золота, +{xp} XP.\nОстался враг: {next_enemy['name']}.", battle_kb(p), False

    line, dead = enemy_counterattack(p, enemy)
    if dead:
        active_dungeons.pop(p["_uid"], None)
        return f"{prefix}{breakdown}\n" + line, main_menu_kb(p["_uid"]), True
    if skip_next:
        p["skip_turn"] = True
    save_players()
    return f"{prefix}{breakdown}\nУ {enemy['name']} {enemy['hp']}/{enemy['max_hp']} HP.\n" + line, battle_kb(p), False


def register(dp):
    @dp.callback_query(F.data == "dungeon:enter")
    async def cb_enter(callback: CallbackQuery):
        if is_gathering(callback.from_user.id):
            await callback.answer("Идёт сбор реагентов. Заверши его сначала.", show_alert=True)
            return
        if is_in_pvp(callback.from_user.id):
            await callback.answer("Ты в дуэли. Заверши бой сначала.", show_alert=True)
            return
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        if is_dead(p, callback.from_user.id):
            await callback.answer(f"Ты погиб. Подожди {dead_remaining(p, callback.from_user.id)} сек.", show_alert=True)
            return
        await callback.answer("Схрон открыт!")
        p["dungeon_ready"] = False
        p["_uid"] = callback.from_user.id
        save_players()
        generate_dungeon(callback.from_user.id, p["level"], p["location"])
        await send_dungeon(callback, callback.from_user.id)

    @dp.callback_query(F.data.startswith("dun:move:"))
    async def cb_move(callback: CallbackQuery):
        if is_gathering(callback.from_user.id):
            await callback.answer("Идёт сбор реагентов. Заверши его сначала.", show_alert=True)
            return
        if is_in_pvp(callback.from_user.id):
            await callback.answer("Ты в дуэли. Заверши бой сначала.", show_alert=True)
            return
        p = get_player(callback.from_user.id)
        d = active_dungeons.get(callback.from_user.id)
        if p is None or d is None:
            await callback.answer("Схрон недоступен", show_alert=True)
            return
        _, _, dx, dy = callback.data.split(":")
        dx, dy = int(dx), int(dy)
        room = d["rooms"][d["pos"]]
        if (dx, dy) not in room["neighbors"]:
            await callback.answer("Туда нельзя", show_alert=True)
            return
        await callback.answer()
        d["prev_pos"] = d["pos"]
        d["pos"] = room["neighbors"][(dx, dy)]
        d["rooms"][d["pos"]]["visited"] = True
        await send_dungeon(callback, callback.from_user.id)

    @dp.callback_query(F.data == "dun:loot")
    async def cb_loot(callback: CallbackQuery):
        if is_gathering(callback.from_user.id):
            await callback.answer("Идёт сбор реагентов. Заверши его сначала.", show_alert=True)
            return
        if is_in_pvp(callback.from_user.id):
            await callback.answer("Ты в дуэли. Заверши бой сначала.", show_alert=True)
            return
        p = get_player(callback.from_user.id)
        d = active_dungeons.get(callback.from_user.id)
        if p is None or d is None:
            await callback.answer("Схрон недоступен", show_alert=True)
            return
        room = d["rooms"][d["pos"]]
        if not room["loot"]:
            await callback.answer("Лута нет", show_alert=True)
            return
        loot_name = room["loot"]
        await callback.answer(f"Подобрано: {loot_name}")
        if loot_name == "Мешок с золотом":
            p["gold"] += 150
        else:
            p["inventory"].append(loot_name)
        room["loot"] = None
        save_players()
        await send_dungeon(callback, callback.from_user.id)

    @dp.callback_query(F.data == "dun:exit")
    async def cb_exit(callback: CallbackQuery):
        if is_gathering(callback.from_user.id):
            await callback.answer("Идёт сбор реагентов. Заверши его сначала.", show_alert=True)
            return
        if is_in_pvp(callback.from_user.id):
            await callback.answer("Ты в дуэли. Заверши бой сначала.", show_alert=True)
            return
        p = get_player(callback.from_user.id)
        d = active_dungeons.pop(callback.from_user.id, None)
        if d is None:
            await callback.answer("Схрон уже закрыт", show_alert=True)
            return
        if d.get("msg_id"):
            try:
                await callback.bot.delete_message(d.get("chat_id"), d["msg_id"])
            except Exception:
                pass
        await callback.answer("Схрон разрушен")
        await clear_bot_msgs(callback.bot, p, callback.message.chat.id)
        msg = await callback.message.answer("🚪 Ты вышел. Схрон обрушился, оставшийся лут потерян.", reply_markup=main_menu_kb(callback.from_user.id))
        track_msg(p, msg)

    @dp.callback_query(F.data == "dun:attack")
    async def cb_attack(callback: CallbackQuery):
        if is_gathering(callback.from_user.id):
            await callback.answer("Идёт сбор реагентов. Заверши его сначала.", show_alert=True)
            return
        if is_in_pvp(callback.from_user.id):
            await callback.answer("Ты в дуэли. Заверши бой сначала.", show_alert=True)
            return
        p = get_player(callback.from_user.id)
        d = active_dungeons.get(callback.from_user.id)
        if p is None or d is None:
            await callback.answer("Схрон недоступен", show_alert=True)
            return
        if is_dead(p, callback.from_user.id):
            await callback.answer(f"Ты погиб. Подожди {dead_remaining(p, callback.from_user.id)} сек.", show_alert=True)
            return
        await callback.answer()
        text, kb, dead = dungeon_attack(p, d)
        if dead:
            if d.get("msg_id"):
                try:
                    await callback.bot.delete_message(d.get("chat_id"), d["msg_id"])
                except Exception:
                    pass
            active_dungeons.pop(callback.from_user.id, None)
            await clear_bot_msgs(callback.bot, p, callback.message.chat.id)
            msg = await callback.message.answer(
                "💀💀💀\n\n# ТЫ ПОГИБ\n\nСхрон обрушился. Возврат в меню.",
                reply_markup=kb,
            )
            track_msg(p, msg)
        else:
            await send_dungeon(callback, callback.from_user.id)

    @dp.callback_query(F.data == "dun:flee")
    async def cb_flee(callback: CallbackQuery):
        if is_gathering(callback.from_user.id):
            await callback.answer("Идёт сбор реагентов. Заверши его сначала.", show_alert=True)
            return
        if is_in_pvp(callback.from_user.id):
            await callback.answer("Ты в дуэли. Заверши бой сначала.", show_alert=True)
            return
        p = get_player(callback.from_user.id)
        d = active_dungeons.get(callback.from_user.id)
        if p is None or d is None:
            await callback.answer("Схрон недоступен", show_alert=True)
            return
        room = d["rooms"][d["pos"]]
        enemy = current_enemy(room)
        if enemy:
            lost = enemy["max_hp"] - enemy["hp"]
            heal = (lost + 1) // 2
            enemy["hp"] = min(enemy["max_hp"], enemy["hp"] + heal)
        if d["prev_pos"]:
            d["pos"] = d["prev_pos"]
            d["prev_pos"] = None
        await callback.answer("Ты сбежал")
        save_players()
        await send_dungeon(callback, callback.from_user.id)

    @dp.callback_query(F.data == "dun:potion")
    async def cb_potion(callback: CallbackQuery):
        if is_gathering(callback.from_user.id):
            await callback.answer("Идёт сбор реагентов. Заверши его сначала.", show_alert=True)
            return
        if is_in_pvp(callback.from_user.id):
            await callback.answer("Ты в дуэли. Заверши бой сначала.", show_alert=True)
            return
        p = get_player(callback.from_user.id)
        d = active_dungeons.get(callback.from_user.id)
        if p is None or d is None:
            await callback.answer("Схрон недоступен", show_alert=True)
            return
        if "Зелье регенерации" not in p["inventory"]:
            await callback.answer("Нет зелья", show_alert=True)
            return
        heal = roll_potion_heal()
        p["hp"] = min(p["max_hp"], p["hp"] + heal)
        p["inventory"].remove("Зелье регенерации")
        save_players()
        await callback.answer(f"+{heal} HP")
        await send_dungeon(callback, callback.from_user.id)

    @dp.callback_query(F.data == "dun:spear")
    async def cb_spear(callback: CallbackQuery):
        if is_gathering(callback.from_user.id):
            await callback.answer("Идёт сбор реагентов. Заверши его сначала.", show_alert=True)
            return
        if is_in_pvp(callback.from_user.id):
            await callback.answer("Ты в дуэли. Заверши бой сначала.", show_alert=True)
            return
        p = get_player(callback.from_user.id)
        d = active_dungeons.get(callback.from_user.id)
        if p is None or d is None:
            await callback.answer("Схрон недоступен", show_alert=True)
            return
        if "Копьё" not in p["inventory"]:
            await callback.answer("Нет копья", show_alert=True)
            return
        if p.get("weapon") is None:
            await callback.answer("Сначала экипируй оружие", show_alert=True)
            return
        p["next_crit"] = True
        p["inventory"].remove("Копьё")
        save_players()
        await callback.answer("Копьё активировано")
        await send_dungeon(callback, callback.from_user.id)

    @dp.callback_query(F.data == "dun:crossbow")
    async def cb_crossbow(callback: CallbackQuery):
        if is_gathering(callback.from_user.id):
            await callback.answer("Идёт сбор реагентов. Заверши его сначала.", show_alert=True)
            return
        if is_in_pvp(callback.from_user.id):
            await callback.answer("Ты в дуэли. Заверши бой сначала.", show_alert=True)
            return
        p = get_player(callback.from_user.id)
        d = active_dungeons.get(callback.from_user.id)
        if p is None or d is None:
            await callback.answer("Схрон недоступен", show_alert=True)
            return
        if p.get("weapon") != "Арбалет":
            await callback.answer("Нужен арбалет", show_alert=True)
            return
        await callback.answer()
        text, kb, dead = dungeon_attack(p, d, guaranteed_crit=True, skip_next=True)
        if dead:
            if d.get("msg_id"):
                try:
                    await callback.bot.delete_message(d.get("chat_id"), d["msg_id"])
                except Exception:
                    pass
            active_dungeons.pop(callback.from_user.id, None)
            await clear_bot_msgs(callback.bot, p, callback.message.chat.id)
            msg = await callback.message.answer(
                "💀💀💀\n\n# ТЫ ПОГИБ\n\nСхрон обрушился. Возврат в меню.",
                reply_markup=kb,
            )
            track_msg(p, msg)
        else:
            await send_dungeon(callback, callback.from_user.id)