import asyncio
import random
import time

from aiogram import F
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

from data import get_player, save_players, track_msg, clear_bot_msgs
from utils import safe_edit

active_mining = {}

GATHER_DURATION = 600
GATHER_INTERVAL_MIN = 20
GATHER_INTERVAL_MAX = 30

PICKAXES = {
    "Каменная кирка": {
        "Камень": 0.5, "Медь": 0.5,
    },
    "Медная кирка": {
        "Камень": 0.25, "Медь": 0.5, "Железо": 0.25,
    },
    "Железная кирка": {
        "Камень": 0.1667, "Медь": 0.1667, "Железо": 0.5, "Золото": 0.1667,
    },
    "Золотая кирка": {
        "Камень": 0.125, "Медь": 0.125, "Железо": 0.125, "Золото": 0.5, "Вольфрам": 0.125,
    },
    "Вольфрамовая кирка": {
        "Камень": 0.1, "Медь": 0.1, "Железо": 0.1, "Золото": 0.1, "Вольфрам": 0.5,
    },
}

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
    "Колибри — единственные птицы, которые умеют летать назад.",
    "У медуз нет мозга.",
    "Арбуз на 92% состоит из воды.",
    "Крысы смеются, когда их щекочут.",
    "У тигров полосатая не только шерсть, но и кожа.",
]


def is_mining(user_id):
    return user_id in active_mining


def best_pickaxe(p):
    for name in ("Вольфрамовая кирка", "Золотая кирка", "Железная кирка", "Медная кирка", "Каменная кирка"):
        if name in p["inventory"]:
            return name
    return None


def roll_resource(pickaxe_name):
    table = PICKAXES[pickaxe_name]
    r = random.random()
    acc = 0.0
    for res, chance in table.items():
        acc += chance
        if r < acc:
            return res
    return list(table.keys())[-1]


def mining_text(state):
    lines = ["⛏️ Добыча руды...", ""]
    lines.append(f"🐌 {state['fact']}")
    lines.append("")
    for res, count in state["collected"].items():
        if count > 0:
            lines.append(f"+{count} {res}")
    return "\n".join(lines)


def mining_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⏹ Завершить добычу", callback_data="mining:stop")],
    ])


def mining_menu_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⛏️ Добыча руды", callback_data="mining:start")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="locations")],
    ])


async def mining_loop(bot, user_id, chat_id, msg_id):
    p = get_player(user_id)
    if p is None:
        active_mining.pop(user_id, None)
        return
    pickaxe = best_pickaxe(p)
    if pickaxe is None:
        active_mining.pop(user_id, None)
        return
    start = time.time()
    while time.time() - start < GATHER_DURATION:
        if user_id not in active_mining:
            return
        delay = random.randint(GATHER_INTERVAL_MIN, GATHER_INTERVAL_MAX)
        await asyncio.sleep(delay)
        if user_id not in active_mining:
            return
        state = active_mining.get(user_id)
        if state is None:
            return
        res = roll_resource(pickaxe)
        state["collected"][res] = state["collected"].get(res, 0) + 1
        state["fact"] = random.choice(FACTS)
        try:
            await bot.edit_message_text(
                chat_id=chat_id,
                message_id=msg_id,
                text=mining_text(state),
                reply_markup=mining_kb(),
            )
        except Exception:
            pass
    finish_mining(user_id)


def finish_mining(user_id):
    state = active_mining.pop(user_id, None)
    if not state:
        return None
    p = get_player(user_id)
    if p is None:
        return None
    for res, count in state["collected"].items():
        for _ in range(count):
            p["inventory"].append(res)
    save_players()
    return state


def register(dp):
    @dp.callback_query(F.data == "mining:menu")
    async def cb_mining_menu(callback: CallbackQuery):
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        if p.get("location") != "Подземелье":
            await callback.answer("Это доступно только в Подземелье", show_alert=True)
            return
        await callback.answer()
        text = "⛏️ Подземелье\n\nЗдесь можно добывать руду. Выбери действие:"
        await safe_edit(callback.message, text, mining_menu_kb())

    @dp.callback_query(F.data == "mining:start")
    async def cb_mining_start(callback: CallbackQuery):
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        if p.get("location") != "Подземелье":
            await callback.answer("Это доступно только в Подземелье", show_alert=True)
            return
        pickaxe = best_pickaxe(p)
        if pickaxe is None:
            await callback.answer("Нужна кирка (купи в городе)", show_alert=True)
            return
        if callback.from_user.id in active_mining:
            await callback.answer("Добыча уже идёт", show_alert=True)
            return
        await callback.answer(f"Добыча начата ({pickaxe})")
        state = {
            "collected": {},
            "fact": random.choice(FACTS),
            "start": time.time(),
            "pickaxe": pickaxe,
        }
        active_mining[callback.from_user.id] = state
        await clear_bot_msgs(callback.bot, p, callback.message.chat.id)
        msg = await callback.message.answer(mining_text(state), reply_markup=mining_kb())
        state["msg_id"] = msg.message_id
        state["chat_id"] = msg.chat.id
        track_msg(p, msg)
        task = asyncio.create_task(mining_loop(callback.bot, callback.from_user.id, msg.chat.id, msg.message_id))
        state["task"] = task

    @dp.callback_query(F.data == "mining:stop")
    async def cb_mining_stop(callback: CallbackQuery):
        state = active_mining.get(callback.from_user.id)
        if not state:
            await callback.answer("Добыча не идёт", show_alert=True)
            return
        task = state.get("task")
        if task:
            task.cancel()
        collected = state["collected"]
        finish_mining(callback.from_user.id)
        parts = [f"{k} x{v}" for k, v in collected.items() if v > 0]
        summary = ", ".join(parts) if parts else "ничего"
        await callback.answer("Добыча завершена")
        try:
            await callback.message.edit_text(
                f"⛏️ Добыча завершена. Добыто: {summary}",
                reply_markup=mining_menu_kb(),
            )
        except Exception:
            await callback.message.answer(
                f"⛏️ Добыча завершена. Добыто: {summary}",
                reply_markup=mining_menu_kb(),
            )