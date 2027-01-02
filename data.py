import json
import os
import time

from enemies_catalog import ENEMIES

WEAPONS = {
    # --- БАЗОВОЕ ОРУЖИЕ (магазин) ---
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
    # --- РАСХОДНИКИ ---
    "Копьё": {
    "type": "consumable", "price": 25,
    "effect": "crit_weapon",
},
"Зелье восстановления": {
    "type": "consumable", "price": 20,
    "effect": "heal", "heal_min": 50, "heal_max": 75,
},
"Зелье ярости": {
    "type": "consumable", "price": 45,
    "effect": "buff", "buff_type": "rage", "buff_turns": 3,
    "desc": "+50% урона на 3 хода.",
},
"Зелье каменной кожи": {
    "type": "consumable", "price": 45,
    "effect": "buff", "buff_type": "stone", "buff_turns": 3,
    "desc": "-50% входящего урона на 3 хода.",
},
"Зелье регенерации": {
    "type": "consumable", "price": 45,
    "effect": "buff", "buff_type": "regen", "buff_turns": 3,
    "desc": "+10 HP в начале каждого хода (3 хода).",
},
# --- АМУЛЕТЫ ---
"Амулет антизелени": {
    "type": "relic", "effect": "green_bonus", "sell_price": 1000,
    "desc": "+10% урона по гоблинам, оркам и ограм.",
},
"Амулет охотника": {
    "type": "relic", "effect": "hunter_bonus", "sell_price": 1000,
    "desc": "+15% урона по волкам и скелетам.",
},
"Амулет стойкости": {
    "type": "relic", "effect": "fortitude", "sell_price": 1000,
    "desc": "-10% входящего урона.",
},
"Амулет берсерка": {
    "type": "relic", "effect": "berserk", "sell_price": 1000,
    "desc": "+20% урона, если у тебя меньше 50% HP.",
},
"Амулет удачи": {
    "type": "relic", "effect": "luck_shelter", "sell_price": 1000,
    "desc": "+10% к шансу появления комнаты с реликвией в схронах.",
},
"Амулет алхимика": {
    "type": "relic", "effect": "alchemist", "sell_price": 1000,
    "desc": "Зелья работают на 20% эффективнее.",
},
"Амулет точности": {
    "type": "relic", "effect": "accuracy", "sell_price": 1000,
    "desc": "+5% к шансу крита.",
},
"Амулет казни": {
    "type": "relic", "effect": "execution", "sell_price": 1000,
    "desc": "+25% урона по врагам с HP ниже 25%.",
},
"Амулет вампира": {
    "type": "relic", "effect": "vampire", "sell_price": 1000,
    "desc": "10% нанесённого урона возвращается в HP.",
},
"Амулет щита": {
    "type": "relic", "effect": "shield", "sell_price": 1000,
    "desc": "10% шанс заблокировать удар врага.",
},
"Амулет собирателя": {
    "type": "relic", "effect": "collector", "sell_price": 1000,
    "desc": "Если сбор реагентов длился больше 5 минут, в конце один из реагентов умножается на 1.1–2.",
},
    # --- ВРАЖЕСКОЕ ОРУЖИЕ (без цены) ---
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
    "Жвала": {
        "type": "weapon", "dmg_min": 4, "dmg_max": 10,
        "crit_min": 8, "crit_max": 18, "crit_chance": 0.15,
    },
    # --- РЕЛИКВИИ ---
    "Древний посох": {
        "type": "weapon", "relic": True, "sell_price": 1500,
        "dmg_min": 0, "dmg_max": 0, "crit_min": 0, "crit_max": 0, "crit_chance": 0.2,
        "desc": "Бесполезен без циклического камня. Вмещает 1 цикличный и 1 драгоценный камень.",
    },
    "Амулет антизелени": {
        "type": "relic", "effect": "green_bonus", "sell_price": 1000,
        "desc": "+10% урона по гоблинам, оркам и ограм.",
    },
    "Лунный камень": {
        "type": "relic", "subtype": "cyclic", "sell_price": 1000,
        "desc": "Ночью (00:00–12:00 МСК) наносит 20–40 урона, днём 10–30.",
    },
    "Солнечный камень": {
        "type": "relic", "subtype": "cyclic", "sell_price": 1000,
        "desc": "Днём (12:00–00:00 МСК) наносит 20–40 урона, ночью 10–30.",
    },
    "Изумруд": {
        "type": "relic", "subtype": "gem", "effect": "emerald", "sell_price": 750,
        "desc": "Чем меньше HP у врага, тем больше урона.",
    },
    "Рубин": {
        "type": "relic", "subtype": "gem", "effect": "ruby", "sell_price": 750,
        "desc": "10% от max HP цели по остальным врагам в комнате.",
    },
    "Топаз": {
        "type": "relic", "subtype": "gem", "effect": "topaz", "sell_price": 750,
        "desc": "×2 золота за убийство.",
    },
    "Аметист": {
        "type": "relic", "subtype": "gem", "effect": "amethyst", "sell_price": 750,
        "desc": "10% шанс заблокировать удар врага.",
    },
    "Янтарь": {
        "type": "relic", "subtype": "gem", "effect": "amber", "sell_price": 750,
        "desc": "10% шанс: следующие атаки по врагу +20% урона.",
    },
    "Сапфир": {
        "type": "relic", "subtype": "gem", "effect": "sapphire", "sell_price": 750,
        "desc": "При убийстве врага бьёт критом случайного врага в схроне.",
    },
    "Гранат": {
        "type": "relic", "subtype": "gem", "effect": "garnet", "sell_price": 750,
        "desc": "+5–10 урона.",
    },
    # --- КНИГА ---
    "Книга рецептов": {
        "type": "book", "price": 150, "sell_price": 0,
        "desc": "Сборник рецептов зелий. Открывается из инвентаря.",
    },
    # --- РЕАГЕНТЫ ---
    "Трава": {"type": "reagent", "sell_price": 5, "desc": "Сочная лесная трава."},
    "Гриб": {"type": "reagent", "sell_price": 5, "desc": "Лесной гриб."},
    "Фрукт": {"type": "reagent", "sell_price": 5, "desc": "Дикий лесной фрукт."},
    "Мох": {"type": "reagent", "sell_price": 5, "desc": "Пучок мха."},
    # --- РЕСУРСЫ ---
    "Дерево": {"type": "resource", "sell_price": 5, "desc": "Крепкое дерево."},
    "Камень": {"type": "resource", "sell_price": 10, "desc": "Обычный камень."},
    "Медь": {"type": "resource", "sell_price": 15, "desc": "Медная руда."},
    "Железо": {"type": "resource", "sell_price": 25, "desc": "Железная руда."},
    "Золото": {"type": "resource", "sell_price": 40, "desc": "Золотая руда."},
    "Вольфрам": {"type": "resource", "sell_price": 60, "desc": "Вольфрамовая руда."},
    "Паутина": {"type": "resource", "sell_price": 10, "desc": "Крепкая паутина."},
    # --- ИНСТРУМЕНТЫ (кирки) ---
    "Каменная кирка": {"type": "tool", "price": 200, "sell_price": 100, "desc": "Добывает камень и медь."},
    "Медная кирка": {"type": "tool", "sell_price": 200, "desc": "Добывает медь, камень, железо."},
    "Железная кирка": {"type": "tool", "sell_price": 300, "desc": "Добывает железо, камень, медь, золото."},
    "Золотая кирка": {"type": "tool", "sell_price": 400, "desc": "Добывает золото, камень, медь, железо, вольфрам."},
    "Вольфрамовая кирка": {"type": "tool", "sell_price": 500, "desc": "Добывает вольфрам, камень, медь, железо, золото."},
    # --- КРАФТОВОЕ ОРУЖИЕ ---
    "Каменный меч": {
        "type": "weapon", "dmg_min": 6, "dmg_max": 22,
        "crit_min": 10, "crit_max": 42, "crit_chance": 0.2, "sell_price": 100,
    },
    "Медный меч": {
        "type": "weapon", "dmg_min": 7, "dmg_max": 24,
        "crit_min": 12, "crit_max": 45, "crit_chance": 0.2, "sell_price": 200,
    },
    "Железный меч": {
        "type": "weapon", "dmg_min": 8, "dmg_max": 26,
        "crit_min": 14, "crit_max": 48, "crit_chance": 0.2, "sell_price": 300,
    },
    "Золотой меч": {
        "type": "weapon", "dmg_min": 9, "dmg_max": 28,
        "crit_min": 16, "crit_max": 50, "crit_chance": 0.2, "sell_price": 400,
    },
    "Вольфрамовый меч": {
        "type": "weapon", "dmg_min": 10, "dmg_max": 30,
        "crit_min": 18, "crit_max": 55, "crit_chance": 0.2, "sell_price": 500,
    },
    "Каменный посох": {
        "type": "weapon", "dmg_min": 7, "dmg_max": 20,
        "crit_min": 18, "crit_max": 42, "crit_chance": 0.2, "sell_price": 100,
    },
    "Медный посох": {
        "type": "weapon", "dmg_min": 8, "dmg_max": 22,
        "crit_min": 20, "crit_max": 45, "crit_chance": 0.2, "sell_price": 200,
    },
    "Железный посох": {
        "type": "weapon", "dmg_min": 9, "dmg_max": 24,
        "crit_min": 22, "crit_max": 48, "crit_chance": 0.2, "sell_price": 300,
    },
    "Золотой посох": {
        "type": "weapon", "dmg_min": 10, "dmg_max": 26,
        "crit_min": 24, "crit_max": 50, "crit_chance": 0.2, "sell_price": 400,
    },
    "Вольфрамовый посох": {
        "type": "weapon", "dmg_min": 11, "dmg_max": 28,
        "crit_min": 26, "crit_max": 55, "crit_chance": 0.2, "sell_price": 500,
    },
    "Каменный лук": {
        "type": "weapon", "dmg_min": 6, "dmg_max": 18,
        "crit_min": 12, "crit_max": 35, "crit_chance": 0.15, "sell_price": 100,
    },
    "Медный лук": {
        "type": "weapon", "dmg_min": 7, "dmg_max": 20,
        "crit_min": 14, "crit_max": 38, "crit_chance": 0.15, "sell_price": 200,
    },
    "Железный лук": {
        "type": "weapon", "dmg_min": 8, "dmg_max": 22,
        "crit_min": 16, "crit_max": 40, "crit_chance": 0.15, "sell_price": 300,
    },
    "Золотой лук": {
        "type": "weapon", "dmg_min": 9, "dmg_max": 24,
        "crit_min": 18, "crit_max": 42, "crit_chance": 0.15, "sell_price": 400,
    },
    "Вольфрамовый лук": {
        "type": "weapon", "dmg_min": 10, "dmg_max": 26,
        "crit_min": 20, "crit_max": 45, "crit_chance": 0.15, "sell_price": 500,
    },
}

RECIPES = {
    "Зелье регенерации": {
        "ingredients": {"Трава": 2, "Гриб": 1},
        "result": "Зелье регенерации",
    },
    "Эликсир ярости": {
        "ingredients": {"Гриб": 2, "Мох": 1},
        "result": "Эликсир ярости",
    },
    "Эликсир каменной кожи": {
        "ingredients": {"Трава": 1, "Мох": 2},
        "result": "Эликсир каменной кожи",
    },
    "Эликсир регенерации": {
        "ingredients": {"Фрукт": 2, "Трава": 1},
        "result": "Эликсир регенерации",
    },
}

LOCATIONS = {
    "Подземелье": {
        "min_level": 1, "enemies": ["Гоблин", "Скелет", "Паук"],
        "desc": "Сырое подземелье. Пахнет плесенью.",
    },
    "Лес": {
        "min_level": 2, "enemies": ["Скелет", "Волк", "Паук"],
        "desc": "Тёмный лес. Где-то воет волк.",
    },
    "Руины": {
        "min_level": 4, "enemies": ["Орк", "Огр", "Тёмный маг", "Паук", "Мать пауков"],
        "desc": "Древние руины. Воздух звенит от магии.",
    },
    "Город": {
        "min_level": 1, "enemies": [],
        "desc": "Шумный город. Здесь есть торговец и кузнец.",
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
        "inventory": [], "weapon": None, "relic": None,
        "staff_cyclic": None, "staff_gem": None,
        "buffs": [],
        "enemy": None,
        "location": "Подземелье",
        "dead_until": 0,
        "next_crit": False,
        "skip_turn": False,
        "dungeon_ready": False,
        "dungeon_next_time": 0,
        "_uid": None,
        "known_recipes": [],
        "cauldron": {},
        "bot_msgs": [],
        "pvp_wins": 0,
        "pvp_losses": 0,
        "last_seen": 0,
        "awaiting_name": False,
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
        for k, v in loaded.items():
            if k == "_pending":
                players["_pending"] = v
            else:
                players[int(k)] = v
        for uid, p in players.items():
            if not isinstance(p, dict):
                continue
            p.setdefault("name", f"Игрок{uid}")
            p.setdefault("location", "Подземелье")
            p.setdefault("dead_until", 0)
            p.setdefault("next_crit", False)
            p.setdefault("skip_turn", False)
            p.setdefault("dungeon_ready", False)
            p.setdefault("dungeon_next_time", 0)
            p.setdefault("_uid", None)
            p.setdefault("relic", None)
            p.setdefault("staff_cyclic", None)
            p.setdefault("staff_gem", None)
            p.setdefault("buffs", [])
            p.setdefault("known_recipes", [])
            p.setdefault("cauldron", {})
            p.setdefault("bot_msgs", [])
            p.setdefault("pvp_wins", 0)
            p.setdefault("pvp_losses", 0)
            p.setdefault("last_seen", 0)
            p.setdefault("awaiting_name", False)
            if "staff_gems" in p and p["staff_gems"]:
                if not p.get("staff_gem"):
                    p["staff_gem"] = p["staff_gems"][0]
                p.pop("staff_gems", None)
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


def track_msg(p, msg):
    if p is None or msg is None:
        return
    p.setdefault("bot_msgs", []).append(msg.message_id)
    if len(p["bot_msgs"]) > 50:
        p["bot_msgs"] = p["bot_msgs"][-50:]


async def clear_bot_msgs(bot, p, chat_id):
    if p is None:
        return
    ids = p.get("bot_msgs", [])
    for mid in ids:
        try:
            await bot.delete_message(chat_id, mid)
        except Exception:
            pass
    p["bot_msgs"] = []
    save_players()