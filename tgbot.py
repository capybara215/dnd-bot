import asyncio
import logging

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery

from data import (
    get_player, create_player, load_players, save_players,
    is_dead, dead_remaining, track_msg, clear_bot_msgs, players,
)
from keyboards import main_menu_kb
from utils import safe_edit
from forest import is_gathering

import stats
import shop
import arena
import quests
import top
import locations
import inventory
import dungeon
import admin
import admin_panel
import forest
import book
import cauldron
import pvp

logging.basicConfig(level=logging.INFO)

bot = Bot(token="9011867379:AAH4QlNY5dtMRlgPodBFKfknH3UwTGuJWs8")
dp = Dispatcher()

stats.register(dp)
shop.register(dp)
arena.register(dp)
quests.register(dp)
top.register(dp)
locations.register(dp)
inventory.register(dp)
dungeon.register(dp)
admin.register(dp)
admin_panel.register(dp)
forest.register(dp)
book.register(dp)
cauldron.register(dp)
pvp.register(dp)

awaiting_name = set()


def name_taken(name: str) -> bool:
    for pl in players.values():
        if pl.get("name", "").lower() == name.lower():
            return True
    return False


@dp.message(Command("start"))
async def cmd_start(message: Message):
    p = get_player(message.from_user.id)
    if p is None:
        awaiting_name.add(message.from_user.id)
        await message.answer("Как тебя зовут, путник? Напиши свой ник.")
        return
    if is_dead(p, message.from_user.id):
        await message.answer(f"Ты погиб. Подожди {dead_remaining(p, message.from_user.id)} секунд.")
        return
    save_players()
    await clear_bot_msgs(bot, p, message.chat.id)
    msg = await message.answer(
        f"С возвращением, {p['name']}! Выбери действие:",
        reply_markup=main_menu_kb(message.from_user.id),
    )
    track_msg(p, msg)


@dp.message(Command("menu"))
async def cmd_menu(message: Message):
    p = get_player(message.from_user.id)
    if p is None:
        await message.answer("Сначала /start")
        return
    if is_dead(p, message.from_user.id):
        await message.answer(f"Ты погиб. Подожди {dead_remaining(p, message.from_user.id)} секунд.")
        return
    await clear_bot_msgs(bot, p, message.chat.id)
    msg = await message.answer("Главное меню:", reply_markup=main_menu_kb(message.from_user.id))
    track_msg(p, msg)


@dp.message(F.text & ~F.text.startswith("/"))
async def handle_name(message: Message):
    if message.from_user.id not in awaiting_name:
        return
    name = message.text.strip()
    if not name or len(name) > 32:
        await message.answer("Ник должен быть от 1 до 32 символов. Попробуй ещё раз.")
        return
    if name_taken(name):
        await message.answer("Этот ник уже занят. Придумай другой.")
        return
    awaiting_name.discard(message.from_user.id)
    p = create_player(message.from_user.id, name)
    save_players()
    await clear_bot_msgs(bot, p, message.chat.id)
    msg = await message.answer(
        f"Добро пожаловать, {name}! Выбери действие:",
        reply_markup=main_menu_kb(message.from_user.id),
    )
    track_msg(p, msg)


@dp.callback_query(F.data == "menu")
async def cb_menu(callback: CallbackQuery):
    if is_gathering(callback.from_user.id):
        await callback.answer("Идёт сбор реагентов. Заверши его сначала.", show_alert=True)
        return
    p = get_player(callback.from_user.id)
    if p is None:
        await callback.answer("Сначала /start", show_alert=True)
        return
    await callback.answer()
    await clear_bot_msgs(callback.bot, p, callback.message.chat.id)
    msg = await callback.message.answer(
        "Главное меню. Выбери действие:",
        reply_markup=main_menu_kb(callback.from_user.id),
    )
    track_msg(p, msg)


async def main():
    load_players()
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())