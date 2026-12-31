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
    d.rectangle([x + 1, y + 1, x + 1 + (fill - 2 if fill > 2 else 0), y +