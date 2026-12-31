import random
from datetime import datetime, timezone, timedelta

from aiogram.exceptions import TelegramBadRequest
from data import WEAPONS


def moscow_hour():
    return datetime.now(timezone(timedelta(hours=3))).hour


def roll_cyclic_damage(stone):
    hour = moscow_hour()
    if stone == "Лунный камень":
        if 0 <= hour < 12:
            return random.randint(20, 40)
        return random.randint(10, 30)
    else:
        if 12 <= hour < 24:
            return random.randint(20, 40)
        return random.randint(10, 30)


def roll_weapon_damage(weapon_name, guaranteed_crit=False):
    if not weapon_name:
        return 0, False
    w = WEAPONS[weapon_name]
    is_crit = guaranteed_crit or (random.random() < w["crit_chance"])
    if is_crit:
        dmg = random.randint(w["crit_min"], w["crit_max"])
    else:
        dmg = random.randint(w["dmg_min"], w["dmg_max"])
    return dmg, is_crit


def roll_player_attack(p, target=None, guaranteed_crit=False):
    weapon = p.get("weapon")
    is_crit = False

    if weapon == "Каменный посох":
        if p.get("staff_cyclic"):
            base = roll_cyclic_damage(p["staff_cyclic"])
            is_crit = guaranteed_crit or (random.random() < 0.2)
            if is_crit:
                base *= 2
            dmg = p["attack"] + base
        else:
            dmg = p["attack"]
    elif weapon:
        w = WEAPONS[weapon]
        is_crit = guaranteed_crit or (random.random() < w["crit_chance"])
        if is_crit:
            dmg = p["attack"] + random.randint(w["crit_min"], w["crit_max"])
        else:
            dmg = p["attack"] + random.randint(w["dmg_min"], w["dmg_max"])
    else:
        dmg = p["attack"]

    if weapon == "Каменный посох":
        gem = p.get("staff_gem")
        if gem == "Гранат":
            dmg += random.randint(5, 10)
        if gem == "Изумруд" and target:
            hp_ratio = target["hp"] / target["max_hp"] if target["max_hp"] else 1
            dmg += dmg * (1 - hp_ratio) / 2
        if gem == "Янтарь" and target and target.get("vulnerable"):
            dmg *= 1.2

    if p.get("relic") == "Амулет антизелени" and target and target["name"] in ("Гоблин", "Орк", "Огр"):
        dmg *= 1.1

    return int(dmg), is_crit


def roll_enemy_attack(enemy):
    if enemy["weapon"]:
        return roll_weapon_damage(enemy["weapon"])
    return random.randint(1, 5), False


def roll_potion_heal():
    w = WEAPONS["Зелье регенерации"]
    return random.randint(w["heal_min"], w["heal_max"])


async def safe_edit(message, text, reply_markup=None):
    try:
        await message.edit_text(text, reply_markup=reply_markup)
    except TelegramBadRequest:
        pass