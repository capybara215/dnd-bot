import json
import os
import time

from enemies_catalog import ENEMIES

WEAPONS = {
    "Меч": {
        "type": "weapon", "dmg_min": 5, "dmg_max": 20,
        "crit_min": 10, "crit_max": 40, "crit_chance": 0.2, "price": 30,
    },
    "Лук": {
        "type": "weapon", "dmg_min": 6, "dmg_max": 18,
        "crit_min": 12, "crit_max": 35, "crit_chance": 0.15, "price": 40,
    },
    "Топор": {
        "type": "weapon", "dmg_min": 8, "dmg_max": 22,
        "crit_min": 16, "crit_max": 45, "crit_chance": 0.2, "price": 50,
    },
    "Арбалет": {
        "type": "weapon", "dmg_min": 7, "dmg_max": 20,
        "crit_min": 14, "crit_max": 40, "crit_chance": 0.2, "price": 60,
        "special": "crossbow",
    },
    "Копьё": {
        "type": "consumable", "price": 25,
        "effect": "crit_weapon",
    },
    "Зелье регенерации": {
        "type": "consumable", "price": 20,
        "effect": "heal", "heal_min": 50, "heal_max": 75,
    },
    "Ржавый кинжал": {
        "type": "weapon", "dmg_min": 4, "dmg_max": 12,
        "crit_min": 8, "crit_max": 20, "crit_chance": 0.15,
    },
    "Дубина": {
        "type": "weapon", "dmg_min": 6, "dmg_max": 16,
        "crit_min": 12, "crit_max": 28, "crit_chance": 0.15,
    },
    "Тяжёлый топор": {
        "type": "weapon", "dmg_min": 12, "dmg_max": 28,
        "crit_min": 25, "crit_max": 55, "crit_chance": 0.2,
    },
    "Тяжёлая дубина": {
        "type": "weapon", "dmg_min": 14, "dmg_max": 30,
        "crit_min": 28, "crit_max": 60, "crit_chance": 0.2,
    },
    "Посох": {
        "type": "weapon", "dmg_min": 8, "dmg_max": 22,
        "crit_min": 20, "crit_max": 45, "crit_chance": 0.25,
    },
    "Клыки": {
        "type": "weapon", "dmg_min": 5, "dmg_max": 12,
        "crit_min": 10, "crit_max": 22, "crit_chance": 0.1,
    },
}

LOCATIONS = {
    "Подземелье": {
        "min_level": 1, "enemies": ["Гоблин", "Скелет"],
        "desc": "Сырое подземелье. Пахнет плесенью.",
    },
    "Лес": {
        "min_level": 2, "enemies": ["Скелет", "Волк"],
        "desc": "Тёмный лес. Где-то воет волк.",
    },
    "Руины": {
        "min_level": 4, "enemies": ["Орк", "Огр", "Тёмный маг"],
        "desc": "Древние руины. Воздух звенит от магии.",
    },
}

DATA_FILE = "data.json"
DEV_USER_ID = 5403965043
players = {}


def default_player(name: str):
    return {
        "name": name,
        "hp": 100, "max_hp": 100, "attack": 10,
        "gold": 50, "level": 1, "xp": 0, "kills": 0,
        "inventory": [], "weapon": None, "enemy": None,
        "location": "Подземелье",
        "dead_until": 0,
        "next_crit": False,
        "skip_turn": False,
        "dungeon_ready": False,
        "dungeon_next_time": 0,
        "_uid": None,
        "quest": {
            "name": "Убить гоблина", "target": "Гоблин",
            "goal": 1, "progress": 0, "done": False,
        },
    }


def get_player(user_id: int):
    return players.get(user_id)


def create_player(user_id: int, name: str):
    players[user_id] = default_player(name)
    return players[user_id]


def is_dead(p, uid=None):
    if uid == DEV_USER_ID:
        return False
    return time.time() < p.get("dead_until", 0)


def dead_remaining(p, uid=None):
    if uid == DEV_USER_ID:
        return 0
    return max(0, int(p.get("dead_until", 0) - time.time()))


def mark_dead(p, seconds):
    if p.get("_uid") == DEV_USER_ID:
        return
    p["dead_until"] = time.time() + seconds


def load_players():
    if not os.path.exists(DATA_FILE):
        players.clear()
        return
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            loaded = json.load(f)
        players.clear()
        players.update({int(k): v for k, v in loaded.items()})
        for uid, p in players.items():
            p.setdefault("name", f"Игрок{uid}")
            p.setdefault("location", "Подземелье")
            p.setdefault("dead_until", 0)
            p.setdefault("next_crit", False)
            p.setdefault("skip_turn", False)
            p.setdefault("dungeon_ready", False)
            p.setdefault("dungeon_next_time", 0)
            p.setdefault("_uid", None)
    except (json.JSONDecodeError, ValueError, OSError):
        players.clear()


def save_players():
    tmp = DATA_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(players, f, ensure_ascii=False, indent=2)

    delay = 0.05
    for attempt in range(5):
        try:
            os.replace(tmp, DATA_FILE)
            return
        except PermissionError:
            if attempt == 4:
                raise
            time.sleep(delay)
            delay *= 2