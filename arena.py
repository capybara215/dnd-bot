import random
from copy import deepcopy

from aiogram import F
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

from data import ENEMIES, WEAPONS, LOCATIONS, get_player, save_players, is_dead, dead_remaining, mark_dead
from keyboards import arena_kb, main_menu_kb
from utils import (
    safe_edit, roll_player_attack, roll_enemy_attack, roll_potion_heal,
    active_buff, apply_buffs_start_of_turn, tick_buffs_after_enemy, format_breakdown,
)
from forest import is_gathering
from pvp import is_in_pvp


def hp_line(hp, max_hp):
    if max_hp > 0 and hp / max_hp < 0.25:
        return f"хп: {hp}/{max_hp} ⚠️"
    return f"хп: {hp}/{max_hp}"


def buffs_line(p):
    if not p.get("buffs"):
        return ""
    names = {"rage": "🔥 Ярость", "stone": "🪨 Каменная кожа", "regen": "💚 Регенерация"}
    parts = []
    for b in p["buffs"]:
        if b["turns"] > 0:
            parts.append(f"{names.get(b['type'], b['type'])} ({b['turns']})")
    return "эффекты: " + ", ".join(parts) if parts else ""


def player_block(p):
    wname = p.get("weapon")
    if wname:
        w = WEAPONS[wname]
        if wname == "Каменный посох" and p.get("staff_cyclic"):
            dmg_line = f"посох + {p['staff_cyclic']}"
        else:
            dmg_line = f"обычный: {w['dmg_min']}–{w['dmg_max']}, критический: {w['crit_min']}–{w['crit_max']}"
    else:
        dmg_line = f"обычный: {p['attack']}–{p['attack']}, критический: —"
    crit_note = " (следующий удар — крит)" if p.get("next_crit") else ""
    relic = p.get("relic") or "нет"
    bl = buffs_line(p)
    buffs_part = f"\n{bl}" if bl else ""
    return (
        f"«{p['name']}»:\n"
        f"{hp_line(p['hp'], p['max_hp'])}\n"
        f"урон: {dmg_line}{crit_note}\n"
        f"оружие: {wname or 'нет'}\n"
        f"реликвия: {relic}{buffs_part}"
    )


def enemy_block(e):
    if e.get("weapon"):
        w = WEAPONS[e["weapon"]]
        dmg_line = f"обычный: {w['dmg_min']}–{w['dmg_max']}, критический: {w['crit_min']}–{w['crit_max']}"
        weapon_line = f"оружие: {e['weapon']}"
    else:
        dmg_line = "обычный: 1–5, критический: —"
        weapon_line = "оружие: нет"
    vuln = " ⚠️ уязвим (+20%)" if e.get("vulnerable") else ""
    return (
        f"«{e['name']}»{vuln}:\n"
        f"{hp_line(e['hp'], e['max_hp'])}\n"
        f"урон: {dmg_line}\n"
        f"{weapon_line}"
    )


def enemy_text(e):
    return enemy_block(e)


def battle_text(p):
    enemy = p["enemy"]
    parts = []
    if enemy:
        parts.append(enemy_block(enemy))
    parts.append(player_block(p))
    return "\n\n".join(parts)


def battle_kb(p):
    rows = [[InlineKeyboardButton(text="⚔️ Атаковать", callback_data="arena:attack")]]
    if p.get("weapon") == "Арбалет":
        rows.append([InlineKeyboardButton(
            text="🎯 Мощный выстрел" if not p.get("skip_turn") else "⏳ Пропуск хода",
            callback_data="arena:crossbow",
        )])
    if "Копьё" in p["inventory"] and p.get("weapon"):
        cnt = p["inventory"].count("Копьё")
        rows.append([InlineKeyboardButton(text=f"🗡 Копьё (крит) x{cnt}", callback_data="arena:spear")])
    if "Зелье регенерации" in p["inventory"]:
        cnt = p["inventory"].count("Зелье регенерации")
        rows.append([InlineKeyboardButton(text=f"🧪 Зелье (50–75 HP) x{cnt}", callback_data="arena:potion")])
    rows.append([InlineKeyboardButton(text="🏃 Сбежать", callback_data="arena:flee")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def do_spawn(p):
    if p["enemy"] is not None:
        return battle_text(p), battle_kb(p)
    loc = LOCATIONS[p["location"]]
    name = random.choice(loc["enemies"])
    enemy = deepcopy(ENEMIES[name])
    enemy["name"] = name
    p["enemy"] = enemy
    save_players()
    return battle_text(p), battle_kb(p)


def enemy_counterattack(p, enemy):
    if p.get("weapon") == "Каменный посох" and p.get("staff_gem") == "Аметист" and random.random() < 0.1:
        return "Аметист заблокировал удар!", False
    e_dmg, e_crit = roll_enemy_attack(enemy)
    if active_buff(p, "stone"):
        e_dmg = int(e_dmg * 0.5)
    p["hp"] -= e_dmg
    e_crit_prefix = "💥 КРИТ! " if e_crit else ""
    line = f"{e_crit_prefix}{enemy['name']} нанёс {e_dmg} урона. У тебя {max(p['hp'], 0)}/{p['max_hp']} HP.\n"
    if p["hp"] <= 0:
        p["hp"] = p["max_hp"]
        p["enemy"] = None
        p["skip_turn"] = False
        p["next_crit"] = False
        mark_dead(p, ENEMIES[enemy["name"]]["death_time"])
        save_players()
        return line + f"Ты погиб! Арена недоступна {ENEMIES[enemy['name']]['death_time']} секунд.", True
    return line, False


def do_attack(p, guaranteed_crit=False, skip_next=False):
    enemy = p["enemy"]
    if enemy is None:
        return "Нет врага. Найди его!", arena_kb(False)

    start_lines = apply_buffs_start_of_turn(p)
    start_text = "\n".join(start_lines) + "\n" if start_lines else ""

    if p.get("skip_turn"):
        p["skip_turn"] = False
        line, dead = enemy_counterattack(p, enemy)
        if dead:
            return "Ты пропустил ход.\n" + line, main_menu_kb()
        save_players()
        return f"Ты пропустил ход.\n{line}\n\n" + battle_text(p), battle_kb(p)

    use_crit = guaranteed_crit or p.get("next_crit", False)
    dmg, p_crit, parts = roll_player_attack(p, target=enemy, guaranteed_crit=use_crit)
    p["next_crit"] = False

    enemy["hp"] -= dmg
    if enemy["hp"] < 0:
        enemy["hp"] = 0

    if p.get("staff_gem") == "Янтарь" and random.random() < 0.1:
        enemy["vulnerable"] = True

    p_crit_prefix = "💥 КРИТ! " if p_crit else ""
    breakdown = format_breakdown(dmg, parts)

    if enemy["hp"] <= 0:
        p["enemy"] = None
        p["kills"] += 1
        gold, xp = 20, 30
        if p.get("staff_gem") == "Топаз":
            gold *= 2
        p["gold"] += gold
        p["xp"] += xp
        q = p["quest"]
        if not q["done"] and enemy["name"] == q["target"]:
            q["progress"] += 1
            if q["progress"] >= q["goal"]:
                q["done"] = True
                p["gold"] += 50
                p["xp"] += 50
        while p["xp"] >= p["level"] * 100:
            p["xp"] -= p["level"] * 100
            p["level"] += 1
            p["max_hp"] += 20
            p["hp"] = p["max_hp"]
        save_players()
        return (
            f"{start_text}{p_crit_prefix}{breakdown}\n"
            f"Ты победил {enemy['name']}! +{gold} золота, +{xp} XP. Убийств: {p['kills']}\n\n" + player_block(p),
            arena_kb(False),
        )

    line, dead = enemy_counterattack(p, enemy)
    tick_lines = tick_buffs_after_enemy(p)
    tick_text = "\n".join(tick_lines) + "\n" if tick_lines else ""

    if dead:
        return (
            f"{start_text}{p_crit_prefix}{breakdown}\n"
            f"У {enemy['name']} осталось {enemy['hp']}/{enemy['max_hp']} HP.\n"
            + line + tick_text,
            main_menu_kb(),
        )

    if skip_next:
        p["skip_turn"] = True
    save_players()
    return (
        f"{start_text}{p_crit_prefix}{breakdown}\n"
        f"У {enemy['name']} осталось {enemy['hp']}/{enemy['max_hp']} HP.\n"
        + line + tick_text + "\n\n" + battle_text(p),
        battle_kb(p),
    )


def register(dp):
    @dp.callback_query(F.data == "arena")
    async def cb_arena(callback: CallbackQuery):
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
            await callback.answer(f"Ты погиб. Арена недоступна ещё {dead_remaining(p, callback.from_user.id)} сек.", show_alert=True)
            return
        await callback.answer()
        if p["enemy"] is None:
            loc = LOCATIONS[p["location"]]
            text = f"Арена ({p['location']}). Найди врага!\nВраги: {', '.join(loc['enemies'])}\n\n" + player_block(p)
            kb = arena_kb(False)
        else:
            text = battle_text(p)
            kb = battle_kb(p)
        await safe_edit(callback.message, text, kb)

    @dp.callback_query(F.data == "arena:spawn")
    async def cb_spawn(callback: CallbackQuery):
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
            await callback.answer(f"Ты погиб. Арена недоступна ещё {dead_remaining(p, callback.from_user.id)} сек.", show_alert=True)
            return
        await callback.answer()
        text, kb = do_spawn(p)
        await safe_edit(callback.message, text, kb)

    @dp.callback_query(F.data == "arena:attack")
    async def cb_attack(callback: CallbackQuery):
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
            await callback.answer(f"Ты погиб. Арена недоступна ещё {dead_remaining(p, callback.from_user.id)} сек.", show_alert=True)
            return
        await callback.answer()
        text, kb = do_attack(p)
        await safe_edit(callback.message, text, kb)

    @dp.callback_query(F.data == "arena:crossbow")
    async def cb_crossbow(callback: CallbackQuery):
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
            await callback.answer(f"Ты погиб. Арена недоступна ещё {dead_remaining(p, callback.from_user.id)} сек.", show_alert=True)
            return
        if p.get("weapon") != "Арбалет":
            await callback.answer("Нужен арбалет в руках", show_alert=True)
            return
        await callback.answer()
        text, kb = do_attack(p, guaranteed_crit=True, skip_next=True)
        await safe_edit(callback.message, text, kb)

    @dp.callback_query(F.data == "arena:spear")
    async def cb_spear(callback: CallbackQuery):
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
            await callback.answer(f"Ты погиб. Арена недоступна ещё {dead_remaining(p, callback.from_user.id)} сек.", show_alert=True)
            return
        if "Копьё" not in p["inventory"]:
            await callback.answer("Нет копья", show_alert=True)
            return
        if p.get("weapon") is None:
            await callback.answer("Сначала экипируй оружие", show_alert=True)
            return
        if p.get("enemy") is None:
            await callback.answer("Копьё используется только в бою", show_alert=True)
            return
        await callback.answer("Копьё активировано: следующий удар — крит")
        p["next_crit"] = True
        p["inventory"].remove("Копьё")
        save_players()
        await safe_edit(
            callback.message,
            "Ты приготовил копьё. Следующий удар будет критическим.\n\n" + battle_text(p),
            battle_kb(p),
        )

    @dp.callback_query(F.data == "arena:potion")
    async def cb_potion(callback: CallbackQuery):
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
            await callback.answer(f"Ты погиб. Арена недоступна ещё {dead_remaining(p, callback.from_user.id)} сек.", show_alert=True)
            return
        if "Зелье регенерации" not in p["inventory"]:
            await callback.answer("Нет зелья", show_alert=True)
            return
        if p.get("enemy") is None:
            await callback.answer("Зелье используется только в бою", show_alert=True)
            return
        await callback.answer()
        heal = roll_potion_heal()
        p["hp"] = min(p["max_hp"], p["hp"] + heal)
        p["inventory"].remove("Зелье регенерации")
        save_players()
        await safe_edit(
            callback.message,
            f"Ты выпил зелье (+{heal} HP).\n\n" + battle_text(p),
            battle_kb(p),
        )

    @dp.callback_query(F.data == "arena:flee")
    async def cb_flee(callback: CallbackQuery):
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
        if p["enemy"] is None:
            await callback.answer("Некого прогонять", show_alert=True)
            return
        await callback.answer()
        p["enemy"] = None
        p["skip_turn"] = False
        p["next_crit"] = False
        save_players()
        await safe_edit(callback.message, "Ты сбежал с арены.\n\n" + player_block(p), arena_kb(False))