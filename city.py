from aiogram import F
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

from data import get_player
from utils import safe_edit


def city_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🛒 Магазин", callback_data="shop")],
        [InlineKeyboardButton(text="🔨 Кузнец", callback_data="craft:menu")],
        [InlineKeyboardButton(text="⬅️ К локациям", callback_data="locations")],
        [InlineKeyboardButton(text="🏠 В меню", callback_data="menu")],
    ])


def register(dp):
    @dp.callback_query(F.data == "city:menu")
    async def cb_city_menu(callback: CallbackQuery):
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        if p.get("location") != "Город":
            await callback.answer("Это доступно только в Городе", show_alert=True)
            return
        await callback.answer()
        await safe_edit(callback.message, "🏘️ Город\n\nВыбери, куда пойти:", city_kb())