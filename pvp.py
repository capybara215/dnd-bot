import asyncio
import random
import time
from collections import Counter

from aiogram import F
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

from data import (
    get_player, save_players, players, is_dead, dead_remaining,
    mark_dead, WEAPONS, track_msg, clear_bot_msgs,
)
from keyboards import (
    main_menu_kb, pvp_menu_kb, pvp_find_kb, pvp_round_kb, pvp_potion_kb,
    pvp_waiting_kb,
)
from utils import (
    roll_player_attack, roll_enemy_attack, roll_potion_heal,
    format_breakdown,
)

active_challenges = {}
active_pvp = {}

ROUND_TIMEOUT = 60
POTION_LIMIT_LOW = 4
POTION_LIMIT_HIGH = 3
SPEAR_LIMIT_LOW = 3
SPEAR_LIMIT_HIGH = 2

FACTS = [
    "Улитки могут спать до трёх лет.",
    "Мёд не портится тысячелетиями.",
    "У осьминога три сердца.",
    "Бананы — это ягоды.",
    "Коалы спят почти 20 часов в сутки.",
    "Пингвины не умеют летать, зато отлично плавают.",
    "Крокодилы не могут высунуть язык.",
    "Совы не могут вращать глазами.",
    "Слоны — единственные млекопитающие, которые не умеют прыгать.",
    "У жирафа столько же шейных позвонков, сколько у человека.",
]

DIGITS = {"0": "0️⃣", "1": "1️⃣", "2": "2️⃣", "3": "3️⃣", "4": "4️⃣",
          "5": "5️⃣", "6": "6️⃣", "7": "7️⃣", "8": "8️⃣", "9": "9️⃣"}


def num_emoji(n: int) -> str:
    return "".join(DIGITS.get(ch, ch) for ch in str(int(n)))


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


def pvp_round_text(p, opp, state):
    uid = p["_uid"]
    oid = opp["_uid"]
    round_num = state.get("round", 1)

    def block_line(player_id):
        b = state.get("last_block", {}).get(player_id)
        h = state.get("last_hit_part", {}).get(player_id)
        r = state.get("last_result", {}).get(player_id, "")
        lines = []
        if r:
            lines.append(r)
        if b:
            lines.append(f"🛡️ в прошлом раунде блокировал: {b}")
        if h:
            lines.append(f"⚔️ в прошлом раунде бил в: {h}")
        return "\n".join(lines)

    p_line = block_line(uid)
    o_line = block_line(oid)
    p_hp = num_emoji(p["hp"])
    o_hp = num_emoji(opp["hp"])
    p_weapon = p.get("weapon") or "нет"
    o_weapon = opp.get("weapon") or "нет"

    ready_count = sum(1 for v in state.get("ready", {}).values() if v)
    last_actions = state.get("last_actions", [])
    last_actions_text = "\n".join(last_actions[-3:]) if last_actions else ""

    text = (
        f"РАУНД {round_num}\n\n"
        f"🔴{opp['name']} (лвл {opp['level']})🔴:\n"
        f"❤️ здоровье: {o_hp}/{num_emoji(opp['max_hp'])}\n"
        f"⚔️ оружие: {o_weapon}\n"
        f"{o_line}\n\n"
        f"🟢{p['name']} (лвл {p['level']})🟢:\n"
        f"❤️ здоровье: {p_hp}/{num_emoji(p['max_hp'])}\n"
        f"⚔️ оружие: {p_weapon}\n"
        f"{p_line}\n\n"
    )
    if last_actions_text:
        text += last_actions_text + "\n\n"
    text += f"готовы {ready_count}/2"
    return text


def create_challenge(user_id):
    p = get_player(user_id)
    if p is None:
        return False
    active_challenges[user_id] = {"created": time.time()}
    return True


def cancel_challenge(user_id):
    active_challenges.pop(user_id, None)


async def notify_active_now(bot, creator_id, creator_name):
    """Сразу при создании вызова: активным (last_seen <= 10 сек) — 'жаждет крови'.
    Если никого нет — создателю 'Никто не услышал твой зов'."""
    now = time.time()
    active_ids = []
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
            active_ids.append(uid)
    if not active_ids:
        try:
            await bot.send_message(creator_id, "Никто не услышал твой зов.")
        except Exception:
            pass
    else:
        for uid in active_ids:
            try:
                await bot.send_message(uid, f"«{creator_name}» жаждет крови!")
            except Exception:
                pass


async def start_duel(bot, p1_id, p2_id):
    p1 = get_player(p1_id)
    p2 = get_player(p2_id)
    if p1 is None or p2 is None:
        return False
    active_challenges.pop(p1_id, None)
    state = {
        "round": 1,
        "ready": {p1_id: False, p2_id: False},
        "blocks": {},
        "hits_choice": {},
        "last_block": {},
        "last_hit_part": {},
        "last_result": {},
        "p1_potions": 0,
        "p2_potions": 0,
        "p1_spears": 0,
        "p2_spears": 0,
        "last_actions": [],
        "turn_tokens": {p1_id: time.time(), p2_id: time.time()},
    }
    active_pvp[p1_id] = {"opponent": p2_id, **state}
    active_pvp[p2_id] = {"opponent": p1_id, **state}
    active_pvp[p1_id]["_uid"] = p1_id
    active_pvp[p2_id]["_uid"] = p2_id
    for uid in (p1_id, p2_id):
        asyncio.create_task(round_timeout(bot, uid, state["turn_tokens"][uid]))
    return True


def clear_pvp(user_id):
    opp = active_pvp.get(user_id, {}).get("opponent")
    active_pvp.pop(user_id, None)
    if opp is not None:
        active_pvp.pop(opp, None)


async def round_timeout(bot, uid, token):
    await asyncio.sleep(ROUND_TIMEOUT)
    state = active_pvp.get(uid)
    if state is None:
        return
    if state["turn_tokens"].get(uid) != token:
        return
    if state["ready"].get(uid):
        return
    opp_id = state.get("opponent")
    clear_pvp(uid)
    p = get_player(uid)
    if p is not None:
        penalty = int(p["gold"] * 0.25)
        p["gold"] -= penalty
        afk = p.get("afk_rating", [0, 0])
        afk[0] += 1
        p["afk_rating"] = afk
        save_players()
        try:
            await bot.send_message(uid, f"⏰ Ты не нажал «Готово» вовремя. Штраф: -{penalty} золота. Бой завершён.")
        except Exception:
            pass
    if opp_id is not None:
        try:
            await bot.send_message(opp_id, "🏳️ Соперник пропустил раунд. Бой завершён без побед и поражений.")
        except Exception:
            pass


def next_round(state, p1_id, p2_id):
    state["round"] += 1
    state["ready"] = {p1_id: False, p2_id: False}
    state["blocks"] = {}
    state["hits_choice"] = {}
    state["turn_tokens"] = {p1_id: time.time(), p2_id: time.time()}
    state["last_actions"] = []
    for uid in (p1_id, p2_id):
        if uid in active_pvp:
            active_pvp[uid]["round"] = state["round"]
            active_pvp[uid]["ready"] = state["ready"]
            active_pvp[uid]["blocks"] = state["blocks"]
            active_pvp[uid]["hits_choice"] = state["hits_choice"]
            active_pvp[uid]["turn_tokens"] = state["turn_tokens"]


async def send_round_messages(bot, state, p1_id, p2_id):
    p1 = get_player(p1_id)
    p2 = get_player(p2_id)
    if p1 is None or p2 is None:
        return
    for uid, p, opp in ((p1_id, p1, p2), (p2_id, p2, p1)):
        text = pvp_round_text(p, opp, state)
        kb = pvp_round_kb(p, state)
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
        await callback.message.edit_text("🥊 Ринг\nВыбери действие:", reply_markup=pvp_menu_kb())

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
        await callback.answer("Вызов создан")
        fact = random.choice(FACTS)
        text = (
            "🥊 Вызов создан, ожидание противника...\n\n"
            f"🐌 {fact}\n\n"
            "Как только кто-то зайдёт на ринг — бой начнётся."
        )
        await callback.message.edit_text(text, reply_markup=pvp_waiting_kb())
        await notify_active_now(callback.bot, callback.from_user.id, p["name"])

    @dp.callback_query(F.data == "pvp_close_challenge")
    async def cb_pvp_close_challenge(callback: CallbackQuery):
        uid = callback.from_user.id
        if uid in active_challenges:
            cancel_challenge(uid)
        await callback.answer("Вызов закрыт")
        await callback.message.edit_text("Вызов закрыт. Ты в меню.", reply_markup=main_menu_kb(uid))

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
        await send_round_messages(callback.bot, state, opp_id, callback.from_user.id)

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

    @dp.callback_query(F.data.startswith("pvp_round:"))
    async def cb_pvp_round(callback: CallbackQuery):
        uid = callback.from_user.id
        state = active_pvp.get(uid)
        if state is None:
            await callback.answer("Не в бою", show_alert=True)
            return
        if state["ready"].get(uid):
            if not callback.data.endswith(":ready"):
                await callback.answer("Ты уже готов. Нажми «Готово» ещё раз, чтобы изменить выбор.", show_alert=True)
                return
        action = callback.data.split(":", 1)[1]
        p = get_player(uid)
        opp_id = state["opponent"]
        opp = get_player(opp_id)

        if action.startswith("block:"):
            part = action.split(":", 1)[1]
            state["blocks"][uid] = part
            await callback.answer(f"Блок: {part}")
            await callback.message.edit_text(pvp_round_text(p, opp, state), reply_markup=pvp_round_kb(p, state))
            return

        if action.startswith("hit:"):
            part = action.split(":", 1)[1]
            state["hits_choice"][uid] = part
            await callback.answer(f"Удар: {part}")
            await callback.message.edit_text(pvp_round_text(p, opp, state), reply_markup=pvp_round_kb(p, state))
            return

        if action == "ready":
            if state["ready"].get(uid):
                state["ready"][uid] = False
                await callback.answer("Готовность снята")
                await callback.message.edit_text(pvp_round_text(p, opp, state), reply_markup=pvp_round_kb(p, state))
                return
            if uid not in state["blocks"] or uid not in state["hits_choice"]:
                await callback.answer("Сначала выбери блок и удар", show_alert=True)
                return
            state["ready"][uid] = True
            await callback.answer("Готов")
            await callback.message.edit_text(pvp_round_text(p, opp, state), reply_markup=pvp_round_kb(p, state))
            if all(state["ready"].values()):
                await resolve_round(callback.bot, state, p, opp)
            return

        if action == "flee":
            await callback.answer("Ты сбежал")
            clear_pvp(uid)
            if p is not None:
                penalty = int(p["gold"] * 0.25)
                p["gold"] -= penalty
                save_players()
            await callback.message.edit_text("Ты сбежал. Бой завершён.", reply_markup=pvp_menu_kb())
            try:
                await callback.bot.send_message(opp_id, "🏳️ Соперник сбежал. Бой завершён.")
            except Exception:
                pass
            return

        if action == "spear":
            limit = get_spear_limit(p, opp)
            used = state.get("p1_spears", 0) if uid == state.get("_uid") else state.get("p2_spears", 0)
            if used >= limit:
                await callback.answer("Лимит копий исчерпан", show_alert=True)
                return
            if "Копьё" not in p["inventory"]:
                await callback.answer("Нет копья", show_alert=True)
                return
            p["next_crit"] = True
            p["inventory"].remove("Копьё")
            if uid == state.get("_uid"):
                state["p1_spears"] = used + 1
            else:
                state["p2_spears"] = used + 1
            state["last_actions"].append(f"«{p['name']}» использовал 🗡 Копьё")
            save_players()
            await callback.answer("Копьё активировано")
            await callback.message.edit_text(pvp_round_text(p, opp, state), reply_markup=pvp_round_kb(p, state))
            try:
                await callback.bot.send_message(opp_id, f"«{p['name']}» использовал 🗡 Копьё")
            except Exception:
                pass
            return

        if action == "potion_menu":
            await callback.answer()
            await callback.message.edit_text("Выбери зелье:", reply_markup=pvp_potion_kb(p, state))
            return

        if action.startswith("potion:"):
            item = action.split(":", 1)[1]
            if item not in p["inventory"]:
                await callback.answer("Нет зелья", show_alert=True)
                return
            w = WEAPONS.get(item, {})
            if w.get("effect") == "heal":
                heal = roll_potion_heal()
                p["hp"] = min(p["max_hp"], p["hp"] + heal)
            elif w.get("effect") == "buff":
                bt = w.get("buff_type")
                turns = w.get("buff_turns", 3)
                p.setdefault("buffs", []).append({"type": bt, "turns": turns})
            else:
                await callback.answer("Это нельзя использовать", show_alert=True)
                return
            limit = get_potion_limit(p, opp)
            used = state.get("p1_potions", 0) if uid == state.get("_uid") else state.get("p2_potions", 0)
            if used >= limit:
                await callback.answer("Лимит зелий исчерпан", show_alert=True)
                return
            p["inventory"].remove(item)
            if uid == state.get("_uid"):
                state["p1_potions"] = used + 1
            else:
                state["p2_potions"] = used + 1
            state["last_actions"].append(f"«{p['name']}» выпил 🧪 {item}")
            save_players()
            await callback.answer("Зелье использовано")
            await callback.message.edit_text(pvp_round_text(p, opp, state), reply_markup=pvp_round_kb(p, state))
            try:
                await callback.bot.send_message(opp_id, f"«{p['name']}» выпил 🧪 {item}")
            except Exception:
                pass
            return

        if action == "back":
            await callback.answer()
            await callback.message.edit_text(pvp_round_text(p, opp, state), reply_markup=pvp_round_kb(p, state))
            return


async def resolve_round(bot, state, p1, p2):
    state["last_block"] = {uid: state["blocks"].get(uid) for uid in (p1["_uid"], p2["_uid"])}
    state["last_hit_part"] = {uid: state["hits_choice"].get(uid) for uid in (p1["_uid"], p2["_uid"])}
    results = {}
    for attacker, defender in ((p1, p2), (p2, p1)):
        a_id = attacker["_uid"]
        d_id = defender["_uid"]
        part = state["hits_choice"].get(a_id)
        blocked = state["blocks"].get(d_id)
        if part == blocked:
            results[a_id] = (0, False, [], f"«{defender['name']}» заблокировал {part}! Урона нет.")
        else:
            dmg, crit, parts = roll_player_attack(attacker, target=defender, guaranteed_crit=attacker.get("next_crit", False))
            attacker["next_crit"] = False
            defender["hp"] -= dmg
            if defender["hp"] < 0:
                defender["hp"] = 0
            res = format_breakdown(dmg, parts)
            if crit:
                res = "💥 КРИТ! " + res
            results[a_id] = (dmg, crit, parts, res)
    loser = None
    winner = None
    if p1["hp"] <= 0:
        loser = p1
        winner = p2
    elif p2["hp"] <= 0:
        loser = p2
        winner = p1

    state["last_result"] = {uid: results[uid][3] for uid in results}

    if winner and loser:
        w_id = winner["_uid"]
        l_id = loser["_uid"]
        clear_pvp(w_id)
        winner["pvp_wins"] = winner.get("pvp_wins", 0) + 1
        loser["pvp_losses"] = loser.get("pvp_losses", 0) + 1
        reward = int(loser["gold"] * 0.25)
        loser["gold"] -= reward
        winner["gold"] += reward
        save_players()
        for uid, p, opp in ((w_id, winner, loser), (l_id, loser, winner)):
            try:
                await bot.send_message(
                    uid,
                    f"🏆 Победа «{winner['name']}»! +{reward} золота.\n" if uid == w_id
                    else f"💀 Поражение. Потеряно {reward} золота.",
                )
            except Exception:
                pass
        return

    next_round(state, p1["_uid"], p2["_uid"])
    state["last_actions"] = []
    for uid in (p1["_uid"], p2["_uid"]):
        if uid in active_pvp:
            active_pvp[uid]["last_block"] = state["last_block"]
            active_pvp[uid]["last_hit_part"] = state["last_hit_part"]
            active_pvp[uid]["last_result"] = state["last_result"]
            active_pvp[uid]["round"] = state["round"]
            active_pvp[uid]["ready"] = state["ready"]
            active_pvp[uid]["blocks"] = state["blocks"]
            active_pvp[uid]["hits_choice"] = state["hits_choice"]
            active_pvp[uid]["turn_tokens"] = state["turn_tokens"]
    for uid in (p1["_uid"], p2["_uid"]):
        asyncio.create_task(round_timeout(bot, uid, state["turn_tokens"][uid]))
    for uid, p, opp in ((p1["_uid"], p1, p2), (p2["_uid"], p2, p1)):
        text = pvp_round_text(p, opp, state)
        kb = pvp_round_kb(p, state)
        try:
            await bot.send_message(uid, text, reply_markup=kb)
        except Exception:
            pass