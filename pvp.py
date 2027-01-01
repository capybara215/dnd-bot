import asyncio
import random
import time

from aiogram import F
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

from data import (
    get_player, save_players, players, is_dead, dead_remaining,
    mark_dead, WEAPONS, track_msg, clear_bot_msgs,
)
from keyboards import (
    main_menu_kb, pvp_menu_kb, pvp_find_kb, pvp_arena_kb,
    pvp_block_kb, pvp_hit_kb,
)
from utils import (
    roll_player_attack, roll_enemy_attack, roll_potion_heal,
    format_breakdown, active_buff, tick_buffs_after_enemy,
)

active_challenges = {}
active_pvp = {}

TURN_TIMEOUT = 30
POTION_LIMIT_LOW = 4
POTION_LIMIT_HIGH = 3
SPEAR_LIMIT_LOW = 3
SPEAR_LIMIT_HIGH = 2


def update_last_seen(user_id):
    p = get_player(user_id)
    if p is not None:
        p["last_seen"] = time.time()


def is_in_pvp(user_id):
    return user_id in active_pvp


def can_access_ring(p):
    return p is not None and p.get("level", 1) >= 3


def get_potion_limit(p1, p2):
    return POTION_LIMIT_LOW if p1["level"] < p2["level"] else POTION_LIMIT_HIGH


def get_spear_limit(p1, p2):
    return SPEAR_LIMIT_LOW if p1["level"] < p2["level"] else SPEAR_LIMIT_HIGH


def pvp_text(p, opp, state):
    return (
        f"🥊 Ринг\n\n"
        f"«{p['name']}»: {p['hp']}/{p['max_hp']} HP\n"
        f"«{opp['name']}»: {opp['hp']}/{opp['max_hp']} HP\n\n"
        f"Ход: {'твой' if state['turn'] == p['_uid'] else 'соперника'}\n"
        f"Блок: {state.get('block', '—')}\n"
        f"Удары: {state.get('hits', '—')}"
    )


def create_challenge(user_id):
    p = get_player(user_id)
    if p is None:
        return False
    active_challenges[user_id] = {"created": time.time()}
    return True


def cancel_challenge(user_id):
    active_challenges.pop(user_id, None)


async def notify_active_players(bot, creator_id, creator_name):
    now = time.time()
    notified = 0
    for uid, pl in players.items():
        if not isinstance(pl, dict):
            continue
        if uid == creator_id:
            continue
        if uid in active_pvp or uid in active_challenges:
            continue
        if is_dead(pl, uid):
            continue
        if now - pl.get("last_seen", 0) <= 10:
            try:
                await bot.send_message(uid, f"«{creator_name}» жаждет крови! Зайди на ринг, чтобы сразиться.")
                notified += 1
            except Exception:
                pass
    return notified


async def start_duel(bot, p1_id, p2_id):
    p1 = get_player(p1_id)
    p2 = get_player(p2_id)
    if p1 is None or p2 is None:
        return False
    active_challenges.pop(p1_id, None)
    turn = random.choice([p1_id, p2_id])
    state = {
        "turn": turn,
        "block": None,
        "p1_block": None,
        "p2_block": None,
        "p1_potions": 0,
        "p2_potions": 0,
        "p1_spears": 0,
        "p2_spears": 0,
        "hits": "",
        "last_action": "",
        "turn_token": time.time(),
    }
    active_pvp[p1_id] = {"opponent": p2_id, **state}
    active_pvp[p2_id] = {"opponent": p1_id, **state}
    active_pvp[p1_id]["_uid"] = p1_id
    active_pvp[p2_id]["_uid"] = p2_id
    return True


def clear_pvp(user_id):
    opp = active_pvp.get(user_id, {}).get("opponent")
    active_pvp.pop(user_id, None)
    if opp is not None:
        active_pvp.pop(opp, None)


async def end_duel_timeout(bot, offender_id):
    state = active_pvp.get(offender_id)
    if state is None:
        return
    opp_id = state.get("opponent")
    clear_pvp(offender_id)
    p = get_player(offender_id)
    if p is not None:
        penalty = int(p["gold"] * 0.25)
        p["gold"] -= penalty
        save_players()
        try:
            await bot.send_message(offender_id, f"⏰ Ты не сходил вовремя. Штраф: -{penalty} золота. Бой завершён.")
        except Exception:
            pass
    if opp_id is not None:
        try:
            await bot.send_message(opp_id, "🏳️ Соперник пропустил ход. Бой завершён без побед и поражений.")
        except Exception:
            pass


async def timeout_task(bot, user_id, turn_token):
    await asyncio.sleep(TURN_TIMEOUT)
    state = active_pvp.get(user_id)
    if state is None:
        return
    if state.get("turn_token") != turn_token:
        return
    await end_duel_timeout(bot, user_id)


def next_turn(state, current_id):
    opp = state["opponent"]
    state["turn"] = opp
    state["turn_token"] = time.time()
    for uid in (current_id, opp):
        if uid in active_pvp:
            active_pvp[uid]["turn"] = opp
            active_pvp[uid]["turn_token"] = state["turn_token"]


async def send_duel_messages(bot, state, text, kb):
    for uid in (state.get("_uid"), state.get("opponent")):
        if uid is None:
            continue
        try:
            await bot.send_message(uid, text, reply_markup=kb)
        except Exception:
            pass


def register(dp):
    @dp.callback_query(F.data == "pvp_menu")
    async def cb_pvp_menu(callback: CallbackQuery):
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        if not can_access_ring(p):
            await callback.answer("Ринг доступен с 3 уровня", show_alert=True)
            return
        await callback.answer()
        text = "🥊 Ринг\nВыбери действие:"
        await callback.message.edit_text(text, reply_markup=pvp_menu_kb())

    @dp.callback_query(F.data == "pvp_create")
    async def cb_pvp_create(callback: CallbackQuery):
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        if not can_access_ring(p):
            await callback.answer("Ринг доступен с 3 уровня", show_alert=True)
            return
        if callback.from_user.id in active_pvp:
            await callback.answer("Ты уже в бою", show_alert=True)
            return
        if callback.from_user.id in active_challenges:
            await callback.answer("У тебя уже есть заявка", show_alert=True)
            return
        create_challenge(callback.from_user.id)
        await callback.answer("Заявка создана")
        notified = await notify_active_players(callback.bot, callback.from_user.id, p["name"])
        text = "🥊 Ринг\n\nЗаявка создана. Ждём противника."
        if notified == 0:
            text += "\n\n«Никто не услышал твой зов»"
        await callback.message.edit_text(text, reply_markup=pvp_menu_kb())

    @dp.callback_query(F.data == "pvp_find")
    async def cb_pvp_find(callback: CallbackQuery):
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        if not can_access_ring(p):
            await callback.answer("Ринг доступен с 3 уровня", show_alert=True)
            return
        await callback.answer()
        await callback.message.edit_text("🔍 Активные заявки:", reply_markup=pvp_find_kb())

    @dp.callback_query(F.data.startswith("pvp_join:"))
    async def cb_pvp_join(callback: CallbackQuery):
        opp_id = int(callback.data.split(":")[1])
        p = get_player(callback.from_user.id)
        opp = get_player(opp_id)
        if p is None or opp is None:
            await callback.answer("Игрок недоступен", show_alert=True)
            return
        if callback.from_user.id == opp_id:
            await callback.answer("Нельзя сражаться с собой", show_alert=True)
            return
        if callback.from_user.id in active_pvp or opp_id in active_pvp:
            await callback.answer("Кто-то уже в бою", show_alert=True)
            return
        await callback.answer("Бой начинается!")
        await start_duel(callback.bot, opp_id, callback.from_user.id)
        state = active_pvp[callback.from_user.id]
        text = pvp_text(p, opp, state)
        kb = pvp_arena_kb(p)
        await send_duel_messages(callback.bot, {"_uid": callback.from_user.id, "opponent": opp_id}, text, kb)

    @dp.callback_query(F.data == "pvp_gladiators")
    async def cb_pvp_gladiators(callback: CallbackQuery):
        rows = []
        for uid, pl in players.items():
            if not isinstance(pl, dict):
                continue
            if pl.get("pvp_wins", 0) + pl.get("pvp_losses", 0) > 0:
                rows.append((pl.get("pvp_wins", 0), pl.get("pvp_losses", 0), pl["name"]))
        rows.sort(key=lambda x: (x[0], x[0] / max(1, x[1])), reverse=True)
        lines = ["🏆 Гладиаторы:", ""]
        for wins, losses, name in rows[:20]:
            ratio = wins / max(1, losses)
            lines.append(f"{name}: {wins}🏆, {losses}💀, {ratio:.2f}")
        if len(lines) == 2:
            lines.append("Пока нет гладиаторов.")
        await callback.answer()
        await callback.message.edit_text("\n".join(lines), reply_markup=pvp_menu_kb())

    @dp.callback_query(F.data == "pvp_block_menu")
    async def cb_pvp_block_menu(callback: CallbackQuery):
        uid = callback.from_user.id
        state = active_pvp.get(uid)
        if state is None:
            await callback.answer("Не в бою", show_alert=True)
            return
        if state["turn"] != uid:
            await callback.answer("Не твой ход", show_alert=True)
            return
        await callback.answer()
        await callback.message.edit_text("Выбери часть тела для блока:", reply_markup=pvp_block_kb())

    @dp.callback_query(F.data.startswith("pvp_block:"))
    async def cb_pvp_block(callback: CallbackQuery):
        part = callback.data.split(":")[1]
        uid = callback.from_user.id
        state = active_pvp.get(uid)
        if state is None or state["turn"] != uid:
            await callback.answer("Не твой ход", show_alert=True)
            return
        state["block"] = part
        await callback.answer(f"Блок: {part}")
        await callback.message.edit_text("Выбери, куда ударить:", reply_markup=pvp_hit_kb())

    @dp.callback_query(F.data.startswith("pvp_hit:"))
    async def cb_pvp_hit(callback: CallbackQuery):
        part = callback.data.split(":")[1]
        uid = callback.from_user.id
        state = active_pvp.get(uid)
        if state is None or state["turn"] != uid:
            await callback.answer("Не твой ход", show_alert=True)
            return
        await callback.answer()
        opp_id = state["opponent"]
        p = get_player(uid)
        opp = get_player(opp_id)
        if p is None or opp is None:
            clear_pvp(uid)
            return
        block = state.get("block")
        if block == part:
            dmg = 0
            parts = []
            result_text = f"«{opp['name']}» заблокировал {part}! Урона нет."
        else:
            dmg, crit, parts = roll_player_attack(p, target=opp, guaranteed_crit=p.get("next_crit", False))
            p["next_crit"] = False
            opp["hp"] -= dmg
            if opp["hp"] < 0:
                opp["hp"] = 0
            result_text = format_breakdown(dmg, parts)
            if crit:
                result_text = "💥 КРИТ! " + result_text
        state["hits"] = f"{p['name']} → {part}: {result_text}"
        state["last_action"] = f"«{p['name']}» ударил в {part}"
        if opp["hp"] <= 0:
            clear_pvp(uid)
            p["pvp_wins"] = p.get("pvp_wins", 0) + 1
            opp["pvp_losses"] = opp.get("pvp_losses", 0) + 1
            reward = int(opp["gold"] * 0.25)
            opp["gold"] -= reward
            p["gold"] += reward
            save_players()
            await callback.message.edit_text(
                f"🏆 Ты победил «{opp['name']}»!\nНаграда: +{reward} золота.\n\n{result_text}",
                reply_markup=pvp_menu_kb(),
            )
            try:
                await callback.bot.send_message(opp_id, f"💀 Ты проиграл «{p['name']}». Потеряно {reward} золота.")
            except Exception:
                pass
            return
        next_turn(state, uid)
        text = pvp_text(p, opp, state)
        kb = pvp_arena_kb(p)
        await send_duel_messages(callback.bot, {"_uid": uid, "opponent": opp_id}, text, kb)

    @dp.callback_query(F.data == "pvp_flee")
    async def cb_pvp_flee(callback: CallbackQuery):
        uid = callback.from_user.id
        state = active_pvp.get(uid)
        if state is None:
            await callback.answer("Не в бою", show_alert=True)
            return
        await callback.answer("Ты сбежал")
        opp_id = state["opponent"]
        clear_pvp(uid)
        p = get_player(uid)
        if p is not None:
            penalty = int(p["gold"] * 0.25)
            p["gold"] -= penalty
            save_players()
        await callback.message.edit_text("Ты сбежал. Бой завершён.", reply_markup=pvp_menu_kb())
        try:
            await callback.bot.send_message(opp_id, "🏳️ Соперник сбежал. Бой завершён.")
        except Exception:
            pass

    @dp.callback_query(F.data == "pvp_potion")
    async def cb_pvp_potion(callback: CallbackQuery):
        uid = callback.from_user.id
        state = active_pvp.get(uid)
        if state is None or state["turn"] != uid:
            await callback.answer("Не твой ход", show_alert=True)
            return
        p = get_player(uid)
        opp = get_player(state["opponent"])
        if p is None or opp is None:
            clear_pvp(uid)
            return
        limit = get_potion_limit(p, opp)
        used = state.get("p1_potions", 0) if uid == state.get("_uid") else state.get("p2_potions", 0)
        if used >= limit:
            await callback.answer("Лимит зелий исчерпан", show_alert=True)
            return
        await callback.answer("Зелье выпито")
        heal = roll_potion_heal()
        p["hp"] = min(p["max_hp"], p["hp"] + heal)
        if uid == state.get("_uid"):
            state["p1_potions"] = used + 1
        else:
            state["p2_potions"] = used + 1
        await callback.message.edit_text(f"Ты выпил зелье (+{heal} HP).", reply_markup=pvp_arena_kb(p))

    @dp.callback_query(F.data == "pvp_spear")
    async def cb_pvp_spear(callback: CallbackQuery):
        uid = callback.from_user.id
        state = active_pvp.get(uid)
        if state is None or state["turn"] != uid:
            await callback.answer("Не твой ход", show_alert=True)
            return
        p = get_player(uid)
        opp = get_player(state["opponent"])
        if p is None or opp is None:
            clear_pvp(uid)
            return
        limit = get_spear_limit(p, opp)
        used = state.get("p1_spears", 0) if uid == state.get("_uid") else state.get("p2_spears", 0)
        if used >= limit:
            await callback.answer("Лимит копий исчерпан", show_alert=True)
            return
        await callback.answer("Копьё активировано")
        p["next_crit"] = True
        if uid == state.get("_uid"):
            state["p1_spears"] = used + 1
        else:
            state["p2_spears"] = used + 1
        await callback.message.edit_text("Копьё активировано. Следующий удар — крит.", reply_markup=pvp_arena_kb(p))

    @dp.callback_query(F.data == "pvp_back")
    async def cb_pvp_back(callback: CallbackQuery):
        uid = callback.from_user.id
        if uid in active_challenges:
            cancel_challenge(uid)
        await callback.answer()
        await callback.message.edit_text("Главное меню.", reply_markup=main_menu_kb(uid))