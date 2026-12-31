import random
from aiogram.exceptions import TelegramBadRequest
from data import WEAPONS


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


def roll_player_attack(p, guaranteed_crit=False):
    if p["weapon"]:
        w_dmg, crit = roll_weapon_damage(p["weapon"], guaranteed_crit)
        return p["attack"] + w_dmg, crit
    return p["attack"], False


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