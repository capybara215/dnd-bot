from aiogram import F
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

from data import WEAPONS, get_player, save_players
from keyboards import craft_menu_kb, craft_list_kb
from utils import safe_edit


ORE_BY_TIER = {
    "Каменный": ("Камень", 200),
    "Медный": ("Медь", 400),
    "Железный": ("Железо", 600),
    "Золотой": ("Золото", 800),
    "Вольфрамовый": ("Вольфрам", 1000),
}

KIRKA_TIER = {
    "Каменная кирка": "Каменный",
    "Медная кирка": "Медный",
    "Железная кирка": "Железный",
    "Золотая кирка": "Золотой",
    "Вольфрамовая кирка": "Вольфрамовый",
}

CATEGORY_TITLES = {
    "kirka": "⛏️ Кирки",
    "mech": "🗡 Мечи",
    "posoh": "🪄 Посохи",
    "luk": "🏹 Луки",
}


def get_recipe(item):
    if item in KIRKA_TIER:
        tier = KIRKA_TIER[item]
        ore, price = ORE_BY_TIER[tier]
        return ore, price, {"Дерево": 5, ore: 5}
    if item.endswith(" меч"):
        tier = item.rsplit(" ", 1)[0]
        if tier in ORE_BY_TIER:
            ore, price = ORE_BY_TIER[tier]
            return ore, price, {"Дерево": 5, ore: 10}
    if item.endswith(" посох"):
        tier = item.rsplit(" ", 1)[0]
        if tier in ORE_BY_TIER:
            ore, price = ORE_BY_TIER[tier]
            return ore, price, {ore: 10}
    if item.endswith(" лук"):
        tier = item.rsplit(" ", 1)[0]
        if tier in ORE_BY_TIER:
            ore, price = ORE_BY_TIER[tier]
            return ore, price, {ore: 2, "Паутина": 4, "Дерево": 4}
    return None


def resource_icon(name):
    return {
        "Дерево": "🪵",
        "Камень": "🪨",
        "Медь": "🟠",
        "Железо": "⚙️",
        "Золото": "🟡",
        "Вольфрам": "⚪",
        "Паутина": "🕸️",
    }.get(name, "•")


def item_card(p, item):
    recipe = get_recipe(item)
    if recipe is None:
        return "Неизвестный рецепт."
    ore, price, ingredients = recipe
    lines = [f"🔨 {item}", f"💰 Цена: {price}g", "", "Нужно:"]
    for res, need in ingredients.items():
        have = p["inventory"].count(res)
        lines.append(f"  {resource_icon(res)} {res}: {have}/{need}")
    return "\n".join(lines)


def can_craft(p, item):
    recipe = get_recipe(item)
    if recipe is None:
        return False, "Неизвестный рецепт"
    ore, price, ingredients = recipe
    if item in p["inventory"]:
        return False, "Уже есть"
    if p["gold"] < price:
        return False, f"Не хватает золота: нужно {price}, у тебя {p['gold']}"
    for res, need in ingredients.items():
        if p["inventory"].count(res) < need:
            return False, f"Не хватает: {res}"
    return True, ""


def item_view_kb(p, item):
    ok, _ = can_craft(p, item)
    rows = []
    if ok:
        rows.append([InlineKeyboardButton(text="🔨 Скрафтить", callback_data=f"craft:make:{item}")])
    else:
        rows.append([InlineKeyboardButton(text="Не хватает ресурсов", callback_data="craft:no")])
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="craft:menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def register(dp):
    @dp.callback_query(F.data == "craft:menu")
    async def cb_craft_menu(callback: CallbackQuery):
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        if p.get("location") != "Город":
            await callback.answer("Кузнец доступен только в Городе", show_alert=True)
            return
        await callback.answer()
        await safe_edit(callback.message, "🔨 Кузнец\n\nВыбери категорию:", craft_menu_kb())

    @dp.callback_query(F.data.startswith("craft:cat:"))
    async def cb_craft_cat(callback: CallbackQuery):
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        if p.get("location") != "Город":
            await callback.answer("Кузнец доступен только в Городе", show_alert=True)
            return
        cat = callback.data.split(":", 2)[2]
        if cat not in CATEGORY_TITLES:
            await callback.answer("Нет такой категории", show_alert=True)
            return
        await callback.answer()
        await safe_edit(callback.message, f"🔨 Кузнец — {CATEGORY_TITLES[cat]}", craft_list_kb(cat))

    @dp.callback_query(F.data.startswith("craft:view:"))
    async def cb_craft_view(callback: CallbackQuery):
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        if p.get("location") != "Город":
            await callback.answer("Кузнец доступен только в Городе", show_alert=True)
            return
        item = callback.data.split(":", 2)[2]
        if item not in WEAPONS:
            await callback.answer("Нет такого предмета", show_alert=True)
            return
        await callback.answer()
        await safe_edit(callback.message, item_card(p, item), item_view_kb(p, item))

    @dp.callback_query(F.data.startswith("craft:make:"))
    async def cb_craft_make(callback: CallbackQuery):
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        if p.get("location") != "Город":
            await callback.answer("Кузнец доступен только в Городе", show_alert=True)
            return
        item = callback.data.split(":", 2)[2]
        if item not in WEAPONS:
            await callback.answer("Нет такого предмета", show_alert=True)
            return
        ok, reason = can_craft(p, item)
        if not ok:
            await callback.answer(reason, show_alert=True)
            return
        recipe = get_recipe(item)
        ore, price, ingredients = recipe
        await callback.answer(f"Скрафчено: {item}")
        p["gold"] -= price
        for res, need in ingredients.items():
            for _ in range(need):
                p["inventory"].remove(res)
        p["inventory"].append(item)
        save_players()
        await safe_edit(callback.message, item_card(p, item), item_view_kb(p, item))

    @dp.callback_query(F.data == "craft:no")
    async def cb_craft_no(callback: CallbackQuery):
        await callback.answer("Не хватает ресурсов", show_alert=True)