from collections import Counter

from aiogram import F
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

from data import WEAPONS, get_player, save_players
from keyboards import shop_kb
from utils import safe_edit


def sell_price(item):
    w = WEAPONS.get(item, {})
    if "sell_price" in w:
        return w["sell_price"]
    return w.get("price", 0) // 2


def sell_kb(p):
    rows = []
    counts = Counter(p["inventory"])
    for item, count in counts.items():
        if item not in WEAPONS:
            continue
        price = sell_price(item)
        if price <= 0:
            continue
        suffix = f" x{count}" if count > 1 else ""
        rows.append([InlineKeyboardButton(
            text=f"💰 {item}{suffix} — {price}g",
            callback_data=f"sell:{item}",
        )])
    if not rows:
        rows.append([InlineKeyboardButton(text="Нечего продавать", callback_data="sell:empty")])
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="shop")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def shop_root_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🛒 Покупка", callback_data="shop:buy_menu")],
        [InlineKeyboardButton(text="💰 Продажа", callback_data="shop:sell_menu")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="menu")],
    ])


def register(dp):
    @dp.callback_query(F.data == "shop")
    async def cb_shop(callback: CallbackQuery):
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        await callback.answer()
        text = f"🛒 Магазин\n💰 Золото: {p['gold']}\n\nВыбери раздел:"
        await safe_edit(callback.message, text, shop_root_kb())

    @dp.callback_query(F.data == "shop:buy_menu")
    async def cb_buy_menu(callback: CallbackQuery):
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        await callback.answer()
        text = f"🛒 Покупка\n💰 Золото: {p['gold']}\n\nВыбери товар:"
        await safe_edit(callback.message, text, shop_kb(p))

    @dp.callback_query(F.data.startswith("shop:buy:"))
    async def cb_buy(callback: CallbackQuery):
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        item = callback.data.split(":", 2)[2]
        if item not in WEAPONS:
            await callback.answer("Нет такого товара", show_alert=True)
            return
        w = WEAPONS[item]
        is_consumable = w.get("type") == "consumable"
        if not is_consumable and item in p["inventory"]:
            await callback.answer("Уже есть", show_alert=True)
            return
        price = w["price"]
        if p["gold"] < price:
            await callback.answer(f"Не хватает золота: нужно {price}, у тебя {p['gold']}", show_alert=True)
            return

        # Сначала отвечаем на callback, потом всё остальное
        await callback.answer(f"Куплено: {item}")

        p["gold"] -= price
        p["inventory"].append(item)
        save_players()
        text = f"🛒 Покупка\n💰 Золото: {p['gold']}\n\nКуплено: {item}"
        if not is_consumable:
            text += " (в инвентаре)"
        await safe_edit(callback.message, text, shop_kb(p))

    @dp.callback_query(F.data == "shop:owned")
    async def cb_owned(callback: CallbackQuery):
        await callback.answer("Уже куплено", show_alert=True)

    @dp.callback_query(F.data == "shop:sell_menu")
    async def cb_sell_menu(callback: CallbackQuery):
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        await callback.answer()
        text = f"💰 Продажа\n💰 Золото: {p['gold']}\n\nВыбери предмет:"
        await safe_edit(callback.message, text, sell_kb(p))

    @dp.callback_query(F.data.startswith("sell:"))
    async def cb_sell(callback: CallbackQuery):
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        if callback.data == "sell:empty":
            await callback.answer("Нечего продавать", show_alert=True)
            return
        item = callback.data.split(":", 1)[1]
        if item not in p["inventory"] or item not in WEAPONS:
            await callback.answer("Предмет не найден", show_alert=True)
            return
        price = sell_price(item)
        if price <= 0:
            await callback.answer("Это нельзя продать", show_alert=True)
            return

        await callback.answer(f"Продано: {item} (+{price}g)")

        p["inventory"].remove(item)
        if item == "Каменный посох":
            if p.get("staff_cyclic"):
                p["inventory"].append(p["staff_cyclic"])
                p["staff_cyclic"] = None
            if p.get("staff_gem"):
                p["inventory"].append(p["staff_gem"])
                p["staff_gem"] = None
            if p.get("weapon") == item:
                p["weapon"] = None
        elif item == "Амулет антизелени":
            if p.get("relic") == item:
                p["relic"] = None
        elif p.get("weapon") == item:
            p["weapon"] = None
        p["gold"] += price
        save_players()
        text = f"💰 Продажа\n💰 Золото: {p['gold']}\n\nПродано: {item} (+{price}g)"
        await safe_edit(callback.message, text, sell_kb(p))