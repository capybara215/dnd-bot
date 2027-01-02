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


def active_buff(p, buff_type):
    for b in p.get("buffs", []):
        if b["type"] == buff_type and b["turns"] > 0:
            return True
    return False


def roll_player_attack(p, target=None, guaranteed_crit=False):
    weapon = p.get("weapon")
    is_crit = False
    parts = []
    base_dmg = p["attack"]

    if weapon == "Древний посох":
        if p.get("staff_cyclic"):
            cyc = roll_cyclic_damage(p["staff_cyclic"])
            is_crit = guaranteed_crit or (random.random() < 0.2)
            if is_crit:
                cyc *= 2
                parts.append("💥 крит ×2")
            stone_icon = "💎🌙" if p["staff_cyclic"] == "Лунный камень" else "💎☀️"
            parts.append(f"{stone_icon} {p['staff_cyclic']} +{cyc}")
            dmg = base_dmg + cyc
        else:
            dmg = base_dmg
    elif weapon:
        w = WEAPONS[weapon]
        is_crit = guaranteed_crit or (random.random() < w["crit_chance"])
        if is_crit:
            wdmg = random.randint(w["crit_min"], w["crit_max"])
            parts.append("💥 крит ×2")
        else:
            wdmg = random.randint(w["dmg_min"], w["dmg_max"])
        parts.append(f"🗡 {weapon} +{wdmg}")
        dmg = base_dmg + wdmg
    else:
        dmg = base_dmg

    if weapon == "Древний посох":
        gem = p.get("staff_gem")
        if gem == "Гранат":
            g = random.randint(5, 10)
            dmg += g
            parts.append(f"💎⚪ гранат +{g}")
        if gem == "Изумруд" and target:
            hp_ratio = target["hp"] / target["max_hp"] if target["max_hp"] else 1
            bonus = dmg * (1 - hp_ratio) / 2
            dmg += bonus
            parts.append(f"💎🟢 изумруд +{int(bonus)}")
        if gem == "Янтарь" and target and target.get("vulnerable"):
            dmg *= 1.2
            parts.append("💎🟠 янтарь ×1.2")

    if p.get("relic") == "Амулет антизелени" and target and target["name"] in ("Гоблин", "Орк", "Огр"):
        dmg *= 1.1
        parts.append("🔮 антизелень ×1.1")

    if active_buff(p, "rage"):
        dmg *= 1.5
        parts.append("🔥 ярость ×1.5")

    return int(dmg), is_crit, parts
relic = p.get("relic")
if relic == "Амулет охотника" and target and target["name"] in ("Волк", "Скелет"):
    dmg *= 1.15
    parts.append("🧿 охотник ×1.15")
if relic == "Амулет берсерка" and p["hp"] < p["max_hp"] * 0.5:
    dmg *= 1.2
    parts.append("🧿 берсерк ×1.2")
if relic == "Амулет точности":
    # +5% к шансу крита — обрабатывается выше (в roll_weapon_damage), 
    # нужно передавать crit_chance. Проще: is_crit = is_crit or random.random() < 0.05
    if not is_crit and random.random() < 0.05:
        is_crit = True
        parts.append("🧿 точность: крит")
if relic == "Амулет казни" and target and target["hp"] / target["max_hp"] < 0.25:
    dmg *= 1.25
    parts.append("🧿 казнь ×1.25")


def format_breakdown(total, parts):
    if not parts:
        return f"нанесено {total} урона"
    return f"нанесено {total} урона:\n" + "\n".join(f"  {p}" for p in parts)


def apply_buffs_start_of_turn(p):
    lines = []
    for b in p.get("buffs", []):
        if b["turns"] <= 0:
            continue
        if b["type"] == "regen":
            p["hp"] = min(p["max_hp"], p["hp"] + 10)
            lines.append("💚 Регенерация: +10 HP")
    return lines


def tick_buffs_after_enemy(p):
    lines = []
    for b in p.get("buffs", []):
        if b["turns"] > 0:
            b["turns"] -= 1
            if b["turns"] == 0:
                names = {"rage": "Ярость", "stone": "Каменная кожа", "regen": "Регенерация"}
                lines.append(f"⏳ Эффект «{names.get(b['type'], b['type'])}» закончился.")
    p["buffs"] = [b for b in p.get("buffs", []) if b["turns"] > 0]
    return lines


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