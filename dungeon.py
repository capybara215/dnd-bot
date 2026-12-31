import io
import os
import random
import time
from copy import deepcopy

from aiogram import F
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, BufferedInputFile

from data import ENEMIES, WEAPONS, LOCATIONS, get_player, save_players, is_dead, dead_remaining, mark_dead
from keyboards import main_menu_kb
from utils import roll_player_attack, roll_enemy_attack, roll_potion_heal

from PIL import Image, ImageDraw

active_dungeons = {}
LOOT_POOL = ["Меч", "Лук", "Топор", "Арбалет", "Копьё", "Зелье регенерации"]

ASSETS_DIR = "assets"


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


ICON_PLAYER = load_icon("player.png", 48)
ICON_ENEMY_FALLBACK = load_icon("enemy.png", 40)
ICON_LOOT = load_icon("loot.png", 28)
ICON_ROOM = load_icon("room.png", 120)
ICON_ROOM_FOG = load_icon("room_fog.png", 120)
ICON_ROOM_ENEMY = load_icon("room_enemy.png", 120)
ICON_ROOM_RELIC = load_icon("room_relic.png", 120)
ICON_STAR = load_icon("star.png", 28)
BACKGROUND = load_icon("background.png")

CORR_H = load_icon_fixed("corridor_h.png", 120, 40)
CORR_V = load_icon_fixed("corridor_v.png", 40, 120)

ENEMY_ICONS = {
    "Гоблин": load_icon("enemy_goblin.png", 40),
    "Скелет": load_icon("enemy_skeleton.png", 40),
    "Волк": load_icon("enemy_wolf.png", 40),
    "Орк": load_icon("enemy_orc.png", 40),
    "Огр": load_icon("enemy_ogre.png", 40),
    "Тёмный маг": load_icon("enemy_mage.png", 40),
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


def generate_dungeon(user_id, level, location):
    size = 3
    rooms = {}
    start = (1, 1)
    rooms[start] = {
        "pos": start, "neighbors": {}, "enemies": [], "loot": None,
        "cleared": True, "visited": True, "relic": False,
    }
    while len(rooms) < random.randint(5, 9):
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

    # назначаем роли комнатам (кроме стартовой)
    relic_room = None
    for pos, room in rooms.items():
        if pos == start:
            continue
        rtype = roll_room_type()
        if rtype == "relic" and relic_room is None:
            room["relic"] = True
            room["loot"] = "Мешок с золотом"
            relic_room = pos
        elif rtype in ("enemy", "enemy_loot"):
            room["cleared"] = False
        elif rtype == "loot":
            room["loot"] = random.choice(LOOT_POOL)
        elif rtype == "enemy_loot":
            room["loot"] = random.choice(LOOT_POOL)

    # собираем список комнат под врагов
    enemy_names = [n for n in ENEMIES if n in LOCATIONS[location]["enemies"]]
    if not enemy_names:
        enemy_names = list(ENEMIES.keys())

    # комнаты рядом с реликвией получают усиленный бюджет
    adjacent_to_relic = set()
    if relic_room:
        for (dx, dy), nb in rooms[relic_room]["neighbors"].items():
            adjacent_to_relic.add(nb)

    enemy_rooms = [pos for pos in rooms if pos != start and pos != relic_room]
    random.shuffle(enemy_rooms)
    for pos in enemy_rooms:
        room = rooms[pos]
        rtype = "enemy" if room["enemies"] else None
        # определяем, должна ли тут быть комната с врагом
        is_enemy_room = False
        if room["relic"]:
            continue
        if rtype == "enemy":
            is_enemy_room = True
        else:
            # проверяем по флагу cleared: если cleared False и не реликвия — враг
            if not room["cleared"]:
                is_enemy_room = True
        if not is_enemy_room:
            continue
        # бюджет на комнату
        mult = 2 if pos in adjacent_to_relic else 1
        room_budget = 4 * mult + (1 if room["loot"] else 0)
        # выбираем врагов, пока хватает бюджета
        while room_budget > 0:
            affordable = [n for n in enemy_names if ENEMIES[n]["cost"] <= room_budget]
            if not affordable:
                break
            name = random.choice(affordable)
            e = deepcopy(ENEMIES[name])
            e["name"] = name
            room["enemies"].append(e)
            room_budget -= ENEMIES[name]["cost"]
            if len(room["enemies"]) >= 3:
                break
        if room["enemies"]:
            room["cleared"] = False

    # если реликвия есть, но соседи пустые — добавим сильного врага
    if relic_room:
        strong = sorted(enemy_names, key=lambda n: ENEMIES[n]["cost"], reverse=True)
        for nb in adjacent_to_relic:
            if not rooms[nb]["enemies"] and strong:
                name = strong[0]
                e = deepcopy(ENEMIES[name])
                e["name"] = name
                rooms[nb]["enemies"].append(e)
                rooms[nb]["cleared"] = False

    dungeon = {
        "rooms": rooms,
        "pos": start,
        "prev_pos": None,
        "budget": 0,
        "location": location,
        "created": time.time(),
        "msg_id": None,
    }
    active_dungeons[user_id] = dungeon
    return dungeon


def paste_icon(img, icon, cx, cy):
    if icon is None:
        return
    w, h = icon.size
    img.paste(icon, (cx - w // 2, cy - h // 2), icon)


def draw_hp_bar(d, x, y, hp, max_hp, width=80):
    ratio = max(0, min(1, hp / max_hp if max_hp else 0))
    d.rectangle([x, y, x + width, y + 10], outline="black", width=2)
    fill = int(width * ratio)
    color = (60, 180, 60) if ratio > 0.5 else ((200, 180, 40) if ratio > 0.25 else (200, 60, 60))
    d.rectangle([x + 2, y + 2, x + 2 + (fill - 4 if fill > 4 else 0), y + 8], fill=color)
    d.text((x, y - 14), f"{hp}/{max_hp}", fill="black")


def all_cleared(dungeon):
    for room in dungeon["rooms"].values():
        if room["enemies"] and not room["cleared"]:
            return False
        if room["loot"]:
            return False
    return True


def render_map(dungeon, player=None):
    size = 3
    cell = 160
    canvas_size = size * cell
    if BACKGROUND:
        bg = BACKGROUND.copy().resize((canvas_size, canvas_size))
        img = bg.convert("RGB")
    else:
        img = Image.new("RGB", (canvas_size, canvas_size), (245, 245, 245))
    d = ImageDraw.Draw(img)
    rooms = dungeon["rooms"]

    for pos, room in rooms.items():
        x, y = pos
        cx, cy = x * cell + cell // 2, y * cell + cell // 2
        for (dx, dy), nb in room["neighbors"].items():
            nx, ny = nb
            ncx, ncy = nx * cell + cell // 2, ny * cell + cell // 2
            if abs(dx) == 1:
                icon = CORR_H
            elif abs(dy) == 1:
                icon = CORR_V
            else:
                continue
            if icon:
                paste_icon(img, icon, (cx + ncx) // 2, (cy + ncy) // 2)
            else:
                d.line([cx, cy, ncx, ncy], fill="black", width=8)

    for pos, room in rooms.items():
        x, y = pos
        x0, y0 = x * cell + 20, y * cell + 20
        x1, y1 = x0 + cell - 40, y0 + cell - 40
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
        x0, y0 = x * cell + 20, y * cell + 20
        x1, y1 = x0 + cell - 40, y0 + cell - 40
        cx, cy = (x0 + x1) // 2, (y0 + y1) // 2

        if room["enemies"] and not room["cleared"]:
            n = len(room["enemies"])
            for i, e in enumerate(room["enemies"]):
                ex = cx - 20 * (n - 1) + i * 40
                ey = y0 + 28
                icon = enemy_icon(e["name"])
                if icon:
                    paste_icon(img, icon, ex, ey)
                else:
                    d.rectangle([ex - 14, ey - 14, ex + 14, ey + 14], fill=(200, 60, 60), outline="black")
                draw_hp_bar(d, ex - 30, ey + 30, e["hp"], e["max_hp"], width=60)

        if room["loot"]:
            paste_icon(img, ICON_LOOT, x1 - 16, y1 - 16)
            if ICON_STAR:
                paste_icon(img, ICON_STAR, x1 - 16, y0 + 16)

        if pos == dungeon["pos"]:
            paste_icon(img, ICON_PLAYER, cx, cy + 20)

    if all_cleared(dungeon) and ICON_STAR:
        paste_icon(img, ICON_STAR, canvas_size - 24, canvas_size - 24)

    if player:
        draw_hp_bar(d, 10, canvas_size - 24, player["hp"], player["max_hp"], width=160)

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
        lines.append("Здесь реликвия! (пока это мешок с золотом)")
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


async def delete_prev_dungeon_msg(bot, dungeon):
    if dungeon and dungeon.get("msg_id"):
        try:
            await bot.delete_message(dungeon.get("chat_id"), dungeon["msg_id"])
        except Exception:
            pass


async def send_dungeon(callback, user_id):
    d = active_dungeons.get(user_id)
    if d is None:
        await callback.message.answer("Схрон недоступен.", reply_markup=main_menu_kb())
        return
    p = get_player(user_id)
    room = d["rooms"][d["pos"]]

    if d.get("msg_id"):
        try:
            await callback.bot.delete_message(d.get("chat_id"), d["msg_id"])
        except Exception:
            pass

    map_buf = BufferedInputFile(render_map(d, p).read(), filename="map.png")
    enemy = current_enemy(room)
    if enemy:
        msg = await callback.message.answer_photo(map_buf, caption=battle_text(p, enemy), reply_markup=battle_kb(p))
    else:
        msg = await callback.message.answer_photo(map_buf, caption=room_text(d), reply_markup=room_kb(d))
    d["msg_id"] = msg.message_id
    d["chat_id"] = msg.chat.id


def enemy_counterattack(p, enemy):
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
            return "Ты пропустил ход.\n" + line, main_menu_kb(), True
        return f"Ты пропустил ход.\n{line}", battle_kb(p), False
    use_crit = guaranteed_crit or p.get("next_crit", False)
    dmg, p_crit = roll_player_attack(p, guaranteed_crit=use_crit)
    p["next_crit"] = False
    enemy["hp"] -= dmg
    if enemy["hp"] < 0:
        enemy["hp"] = 0
    prefix = "💥 КРИТ! " if p_crit else ""
    if enemy["hp"] <= 0:
        p["kills"] += 1
        p["gold"] += 20
        p["xp"] += 30
        next_enemy = current_enemy(room)
        if next_enemy is None:
            room["cleared"] = True
            save_players()
            return f"{prefix}Ты победил {enemy['name']}! +20 золота, +30 XP.\nКомната зачищена.", room_kb(d), False
        save_players()
        return f"{prefix}Ты победил {enemy['name']}! +20 золота, +30 XP.\nОстался враг: {next_enemy['name']}.", battle_kb(p), False
    line, dead = enemy_counterattack(p, enemy)
    if dead:
        active_dungeons.pop(p["_uid"], None)
        return f"{prefix}Ты нанёс {dmg} урона.\n" + line, main_menu_kb(), True
    if skip_next:
        p["skip_turn"] = True
    save_players()
    return f"{prefix}Ты нанёс {dmg} урона. У {enemy['name']} {enemy['hp']}/{enemy['max_hp']} HP.\n" + line, battle_kb(p), False


def register(dp):
    @dp.callback_query(F.data == "dungeon:enter")
    async def cb_enter(callback: CallbackQuery):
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
        await callback.message.answer("🚪 Ты вышел. Схрон обрушился, оставшийся лут потерян.", reply_markup=main_menu_kb())

    @dp.callback_query(F.data == "dun:attack")
    async def cb_attack(callback: CallbackQuery):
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
            await callback.message.answer(
                "💀💀💀\n\n# ТЫ ПОГИБ\n\nСхрон обрушился. Возврат в меню.",
                reply_markup=kb,
            )
        else:
            await send_dungeon(callback, callback.from_user.id)

    @dp.callback_query(F.data == "dun:flee")
    async def cb_flee(callback: CallbackQuery):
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
            await callback.message.answer(
                "💀💀💀\n\n# ТЫ ПОГИБ\n\nСхрон обрушился. Возврат в меню.",
                reply_markup=kb,
            )
        else:
            await send_dungeon(callback, callback.from_user.id)import io
import os
import random
import time
from copy import deepcopy

from aiogram import F
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, BufferedInputFile

from data import ENEMIES, WEAPONS, LOCATIONS, get_player, save_players, is_dead, dead_remaining, mark_dead
from keyboards import main_menu_kb
from utils import roll_player_attack, roll_enemy_attack, roll_potion_heal

from PIL import Image, ImageDraw

active_dungeons = {}
LOOT_POOL = ["Меч", "Лук", "Топор", "Арбалет", "Копьё", "Зелье регенерации"]

ASSETS_DIR = "assets"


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


ICON_PLAYER = load_icon("player.png", 48)
ICON_ENEMY_FALLBACK = load_icon("enemy.png", 40)
ICON_LOOT = load_icon("loot.png", 28)
ICON_ROOM = load_icon("room.png", 120)
ICON_ROOM_FOG = load_icon("room_fog.png", 120)
ICON_ROOM_ENEMY = load_icon("room_enemy.png", 120)
ICON_ROOM_RELIC = load_icon("room_relic.png", 120)
ICON_STAR = load_icon("star.png", 28)
BACKGROUND = load_icon("background.png")

CORR_H = load_icon_fixed("corridor_h.png", 120, 40)
CORR_V = load_icon_fixed("corridor_v.png", 40, 120)

ENEMY_ICONS = {
    "Гоблин": load_icon("enemy_goblin.png", 40),
    "Скелет": load_icon("enemy_skeleton.png", 40),
    "Волк": load_icon("enemy_wolf.png", 40),
    "Орк": load_icon("enemy_orc.png", 40),
    "Огр": load_icon("enemy_ogre.png", 40),
    "Тёмный маг": load_icon("enemy_mage.png", 40),
}


def enemy_icon(name):
    return ENEMY_ICONS.get(name) or ICON_ENEMY_FALLBACK


def hp_line(hp, max_hp):
    if max_hp > 0 and hp / max_hp < 0.25:
        return f"хп: {hp}/{max_hp} ⚠️"
    return f"хп: {hp}/{max_hp}"


def gen_budget(level):
    return 10 + level * 5


def generate_dungeon(user_id, level, location):
    size = 3
    rooms = {}
    start = (1, 1)
    rooms[start] = {
        "pos": start, "neighbors": {}, "enemies": [], "loot": None,
        "cleared": True, "visited": True, "relic": False,
    }
    while len(rooms) < random.randint(5, 9):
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

    # реликвия: шанс 10%
    relic_room = None
    non_start = [pos for pos in rooms if pos != start]
    if non_start and random.random() < 0.1:
        relic_room = random.choice(non_start)
        rooms[relic_room]["relic"] = True
        rooms[relic_room]["loot"] = "Мешок с золотом"

    # лут в комнатах (кроме стартовой и реликвии)
    for pos in rooms:
        if pos == start or pos == relic_room:
            continue
        if random.random() < 0.35:
            rooms[pos]["loot"] = random.choice(LOOT_POOL)

    # бюджет по комнатам: 0 / 1 / 4 / 5 / 10
    budget = 0
    for pos, room in rooms.items():
        if room["relic"]:
            budget += 10
        elif room["loot"] and not room["enemies"]:
            budget += 1
        # враги будут назначены ниже, их стоимость учтётся после
        # пустая = 0
    # комнаты с врагами (не старт, не реликвия) — базовая цена 4, с лутом +1
    enemy_candidates = [pos for pos in rooms if pos != start and pos != relic_room]
    random.shuffle(enemy_candidates)

    # добавляем бюджет за комнаты, куда планируем врагов
    # сначала считаем, сколько комнат можем позволить (каждая 4 или 5)
    # распределяем врагов так, чтобы суммарная стоимость врагов <= budget_rooms
    # но теперь бюджет задают комнаты — значит, враги должны "уложиться" в него
    budget_rooms = budget
    enemy_names = [n for n in ENEMIES if n in LOCATIONS[location]["enemies"]]
    if not enemy_names:
        enemy_names = list(ENEMIES.keys())

    for pos in enemy_candidates:
        room = rooms[pos]
        # цена комнаты с врагом
        room_cost = 4 + (1 if room["loot"] else 0)
        if budget_rooms < room_cost:
            continue
        budget_rooms -= room_cost
        # выбираем врага по бюджету
        affordable = [n for n in enemy_names if ENEMIES[n]["cost"] <= budget_rooms + room_cost]
        if not affordable:
            affordable = enemy_names
        name = random.choice(affordable)
        e = deepcopy(ENEMIES[name])
        e["name"] = name
        room["enemies"].append(e)
        room["cleared"] = False
        # потраченное на врага уходит из бюджета комнаты
        budget_rooms = max(0, budget_rooms - ENEMIES[name]["cost"])

    # реликвия: соседи получают сильных врагов
    if relic_room:
        strong = sorted(enemy_names, key=lambda n: ENEMIES[n]["cost"], reverse=True)
        for (dx, dy), nb in rooms[relic_room]["neighbors"].items():
            if not rooms[nb]["enemies"] and strong:
                name = strong[0]
                e = deepcopy(ENEMIES[name])
                e["name"] = name
                rooms[nb]["enemies"].append(e)
                rooms[nb]["cleared"] = False

    dungeon = {
        "rooms": rooms,
        "pos": start,
        "prev_pos": None,
        "budget": budget_rooms,
        "location": location,
        "created": time.time(),
        "msg_id": None,
    }
    active_dungeons[user_id] = dungeon
    return dungeon


def paste_icon(img, icon, cx, cy):
    if icon is None:
        return
    w, h = icon.size
    img.paste(icon, (cx - w // 2, cy - h // 2), icon)


def draw_hp_bar(d, x, y, hp, max_hp, width=80):
    ratio = max(0, min(1, hp / max_hp if max_hp else 0))
    d.rectangle([x, y, x + width, y + 10], outline="black", width=2)
    fill = int(width * ratio)
    color = (60, 180, 60) if ratio > 0.5 else ((200, 180, 40) if ratio > 0.25 else (200, 60, 60))
    d.rectangle([x + 2, y + 2, x + 2 + (fill - 4 if fill > 4 else 0), y + 8], fill=color)
    d.text((x, y - 14), f"{hp}/{max_hp}", fill="black")


def all_cleared(dungeon):
    for room in dungeon["rooms"].values():
        if room["enemies"] and not room["cleared"]:
            return False
        if room["loot"]:
            return False
    return True


def render_map(dungeon, player=None):
    size = 3
    cell = 160
    canvas_size = size * cell
    if BACKGROUND:
        bg = BACKGROUND.copy().resize((canvas_size, canvas_size))
        img = bg.convert("RGB")
    else:
        img = Image.new("RGB", (canvas_size, canvas_size), (245, 245, 245))
    d = ImageDraw.Draw(img)
    rooms = dungeon["rooms"]

    # коридоры
    for pos, room in rooms.items():
        x, y = pos
        cx, cy = x * cell + cell // 2, y * cell + cell // 2
        for (dx, dy), nb in room["neighbors"].items():
            nx, ny = nb
            ncx, ncy = nx * cell + cell // 2, ny * cell + cell // 2
            if abs(dx) == 1:
                icon = CORR_H
            elif abs(dy) == 1:
                icon = CORR_V
            else:
                continue
            if icon:
                paste_icon(img, icon, (cx + ncx) // 2, (cy + ncy) // 2)
            else:
                d.line([cx, cy, ncx, ncy], fill="black", width=8)

    # комнаты
    for pos, room in rooms.items():
        x, y = pos
        x0, y0 = x * cell + 20, y * cell + 20
        x1, y1 = x0 + cell - 40, y0 + cell - 40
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

    # враги, лут, игрок
    for pos, room in rooms.items():
        if not room["visited"]:
            continue
        x, y = pos
        x0, y0 = x * cell + 20, y * cell + 20
        x1, y1 = x0 + cell - 40, y0 + cell - 40
        cx, cy = (x0 + x1) // 2, (y0 + y1) // 2

        if room["enemies"] and not room["cleared"]:
            n = len(room["enemies"])
            for i, e in enumerate(room["enemies"]):
                ex = cx - 20 * (n - 1) + i * 40
                ey = y0 + 28
                icon = enemy_icon(e["name"])
                if icon:
                    paste_icon(img, icon, ex, ey)
                else:
                    d.rectangle([ex - 14, ey - 14, ex + 14, ey + 14], fill=(200, 60, 60), outline="black")
                draw_hp_bar(d, ex - 30, ey + 30, e["hp"], e["max_hp"], width=60)

        if room["loot"]:
            paste_icon(img, ICON_LOOT, x1 - 16, y1 - 16)
            if ICON_STAR:
                paste_icon(img, ICON_STAR, x1 - 16, y0 + 16)

        if pos == dungeon["pos"]:
            paste_icon(img, ICON_PLAYER, cx, cy + 20)

    if all_cleared(dungeon) and ICON_STAR:
        paste_icon(img, ICON_STAR, canvas_size - 24, canvas_size - 24)

    if player:
        draw_hp_bar(d, 10, canvas_size - 24, player["hp"], player["max_hp"], width=160)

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
        lines.append("Здесь реликвия! (пока это мешок с золотом)")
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


async def delete_prev_dungeon_msg(bot, dungeon):
    if dungeon and dungeon.get("msg_id"):
        try:
            await bot.delete_message(dungeon.get("chat_id"), dungeon["msg_id"])
        except Exception:
            pass


async def send_dungeon(callback, user_id):
    d = active_dungeons.get(user_id)
    if d is None:
        await callback.message.answer("Схрон недоступен.", reply_markup=main_menu_kb())
        return
    p = get_player(user_id)
    room = d["rooms"][d["pos"]]

    # удалить предыдущее сообщение схрона
    if d.get("msg_id"):
        try:
            await callback.bot.delete_message(d.get("chat_id"), d["msg_id"])
        except Exception:
            pass

    map_buf = BufferedInputFile(render_map(d, p).read(), filename="map.png")
    enemy = current_enemy(room)
    if enemy:
        msg = await callback.message.answer_photo(map_buf, caption=battle_text(p, enemy), reply_markup=battle_kb(p))
    else:
        msg = await callback.message.answer_photo(map_buf, caption=room_text(d), reply_markup=room_kb(d))
    d["msg_id"] = msg.message_id
    d["chat_id"] = msg.chat.id


def enemy_counterattack(p, enemy):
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
            return "Ты пропустил ход.\n" + line, main_menu_kb(), True
        return f"Ты пропустил ход.\n{line}", battle_kb(p), False
    use_crit = guaranteed_crit or p.get("next_crit", False)
    dmg, p_crit = roll_player_attack(p, guaranteed_crit=use_crit)
    p["next_crit"] = False
    enemy["hp"] -= dmg
    if enemy["hp"] < 0:
        enemy["hp"] = 0
    prefix = "💥 КРИТ! " if p_crit else ""
    if enemy["hp"] <= 0:
        p["kills"] += 1
        p["gold"] += 20
        p["xp"] += 30
        next_enemy = current_enemy(room)
        if next_enemy is None:
            room["cleared"] = True
            save_players()
            return f"{prefix}Ты победил {enemy['name']}! +20 золота, +30 XP.\nКомната зачищена.", room_kb(d), False
        save_players()
        return f"{prefix}Ты победил {enemy['name']}! +20 золота, +30 XP.\nОстался враг: {next_enemy['name']}.", battle_kb(p), False
    line, dead = enemy_counterattack(p, enemy)
    if dead:
        active_dungeons.pop(p["_uid"], None)
        return f"{prefix}Ты нанёс {dmg} урона.\n" + line, main_menu_kb(), True
    if skip_next:
        p["skip_turn"] = True
    save_players()
    return f"{prefix}Ты нанёс {dmg} урона. У {enemy['name']} {enemy['hp']}/{enemy['max_hp']} HP.\n" + line, battle_kb(p), False


def register(dp):
    @dp.callback_query(F.data == "dungeon:enter")
    async def cb_enter(callback: CallbackQuery):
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
        await callback.message.answer("🚪 Ты вышел. Схрон обрушился, оставшийся лут потерян.", reply_markup=main_menu_kb())

    @dp.callback_query(F.data == "dun:attack")
    async def cb_attack(callback: CallbackQuery):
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
            await callback.message.answer(
                "💀💀💀\n\n# ТЫ ПОГИБ\n\nСхрон обрушился. Возврат в меню.",
                reply_markup=kb,
            )
        else:
            await send_dungeon(callback, callback.from_user.id)

    @dp.callback_query(F.data == "dun:flee")
    async def cb_flee(callback: CallbackQuery):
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
            await callback.message.answer(
                "💀💀💀\n\n# ТЫ ПОГИБ\n\nСхрон обрушился. Возврат в меню.",
                reply_markup=kb,
            )
        else:
            await send_dungeon(callback, callback.from_user.id)
