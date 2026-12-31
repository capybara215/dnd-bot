import asyncio
import random
import time

from aiogram import F
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

from data import get_player, save_players, track_msg, clear_bot_msgs
from utils import safe_edit

active_forests = {}

GATHER_DURATION = 600
GATHER_INTERVAL_MIN = 20
GATHER_INTERVAL_MAX = 30

MELEE_REAGENTS = ["Трава", "Гриб"]
AXE_REAGENTS = ["Фрукт", "Мох"]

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


def is_gathering(user_id):
    return user_id in active_forests


def reagents_for_weapon(weapon):
    if weapon in ("Топор", "Тяжёлый топор"):
        return AXE_REAGENTS
    return MELEE_REAGENTS


def gather_text(state):
    lines = ["🌿 Сбор реагентов...", ""]
    lines.append(f"🐌 {state['fact']}")
    lines.append("")
    for reagent, count in state["collected"].items():
        if count > 0:
            lines.append(f"+{count} {reagent}")
    return "\n".join(lines)


def gather_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⏹ Завершить сбор", callback_data="forest:stop")],
    ])


def forest_menu_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🌿 Добыча реагентов", callback_data="forest:start")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="locations")],
    ])


async def gather_loop(bot, user_id, chat_id, msg_id):
    p = get_player(user_id)
    if p is None:
        active_forests.pop(user_id, None)
        return
    reagents = reagents_for_weapon(p.get("weapon"))
    start = time.time()
    while time.time() - start < GATHER_DURATION:
        if user_id not in active_forests:
            return
        delay = random.randint(GATHER_INTERVAL_MIN, GATHER_INTERVAL_MAX)
        await asyncio.sleep(delay)
        if user_id not in active_forests:
            return
        state = active_forests.get(user_id)
        if state is None:
            return
        reagent = random.choice(reagents)
        state["collected"][reagent] = state["collected"].get(reagent, 0) + 1
        state["fact"] = random.choice(FACTS)
        try:
            await bot.edit_message_text(
                chat_id=chat_id,
                message_id=msg_id,
                text=gather_text(state),
                reply_markup=gather_kb(),
            )
        except Exception:
            pass
    finish_gather(user_id)


def finish_gather(user_id):
    state = active_forests.pop(user_id, None)
    if not state:
        return None
    p = get_player(user_id)
    if p is None:
        return None
    for reagent, count in state["collected"].items():
        for _ in range(count):
            p["inventory"].append(reagent)
    save_players()
    return state


def register(dp):
    @dp.callback_query(F.data == "forest:menu")
    async def cb_forest_menu(callback: CallbackQuery):
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        if p.get("location") != "Лес":
            await callback.answer("Это доступно только в Лесу", show_alert=True)
            return
        await callback.answer()
        text = "🌲 Лес\n\nЗдесь можно добывать реагенты. Выбери действие:"
        await safe_edit(callback.message, text, forest_menu_kb())

    @dp.callback_query(F.data == "forest:start")
    async def cb_forest_start(callback: CallbackQuery):
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        if p.get("location") != "Лес":
            await callback.answer("Это доступно только в Лесу", show_alert=True)
            return
        if callback.from_user.id in active_forests:
            await callback.answer("Сбор уже идёт", show_alert=True)
            return
        await callback.answer("Сбор начат на 10 минут")
        state = {
            "collected": {},
            "fact": random.choice(FACTS),
            "start": time.time(),
        }
        active_forests[callback.from_user.id] = state
        await clear_bot_msgs(callback.bot, p, callback.message.chat.id)
        msg = await callback.message.answer(gather_text(state), reply_markup=gather_kb())
        state["msg_id"] = msg.message_id
        state["chat_id"] = msg.chat.id
        track_msg(p, msg)
        task = asyncio.create_task(gather_loop(callback.bot, callback.from_user.id, msg.chat.id, msg.message_id))
        state["task"] = task

    @dp.callback_query(F.data == "forest:stop")
    async def cb_forest_stop(callback: CallbackQuery):
        state = active_forests.get(callback.from_user.id)
        if not state:
            await callback.answer("Сбор не идёт", show_alert=True)
            return
        task = state.get("task")
        if task:
            task.cancel()
        collected = state["collected"]
        finish_gather(callback.from_user.id)
        parts = [f"{k} x{v}" for k, v in collected.items() if v > 0]
        summary = ", ".join(parts) if parts else "ничего"
        await callback.answer("Сбор завершён")
        try:
            await callback.message.edit_text(
                f"🌿 Сбор завершён. Собрано: {summary}",
                reply_markup=forest_menu_kb(),
            )
        except Exception:
            await callback.message.answer(
                f"🌿 Сбор завершён. Собрано: {summary}",
                reply_markup=forest_menu_kb(),
            )