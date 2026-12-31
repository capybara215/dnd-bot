from aiogram import F
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

from data import RECIPES, WEAPONS, get_player, save_players
from utils import safe_edit


def book_kb(p):
    rows = []
    for recipe_name in RECIPES:
        known = recipe_name in p.get("known_recipes", [])
        icon = "✅" if known else "❓"
        rows.append([InlineKeyboardButton(
            text=f"{icon} {recipe_name}",
            callback_data=f"book:recipe:{recipe_name}",
        )])
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="inventory")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def recipe_text(p, recipe_name):
    recipe = RECIPES[recipe_name]
    known = recipe_name in p.get("known_recipes", [])
    lines = [f"📖 {recipe_name}", ""]
    w = WEAPONS.get(recipe["result"], {})
    if w.get("desc"):
        lines.append(w["desc"])
        lines.append("")
    if known:
        lines.append("Ингредиенты:")
        for ing, count in recipe["ingredients"].items():
            have = p["inventory"].count(ing)
            lines.append(f"  {ing}: {have}/{count}")
    else:
        lines.append("Ингредиенты:")
        for _ in recipe["ingredients"]:
            lines.append("  ❓ неизвестный ингредиент")
    return "\n".join(lines)


def recipe_kb(p, recipe_name):
    recipe = RECIPES[recipe_name]
    known = recipe_name in p.get("known_recipes", [])
    rows = []
    if known:
        can_craft = all(p["inventory"].count(ing) >= cnt for ing, cnt in recipe["ingredients"].items())
        if can_craft:
            rows.append([InlineKeyboardButton(text="🧪 Сварить", callback_data=f"book:craft:{recipe_name}")])
        else:
            rows.append([InlineKeyboardButton(text="Не хватает ингредиентов", callback_data="book:no")])
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="book:open")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def register(dp):
    @dp.callback_query(F.data == "book:open")
    async def cb_book_open(callback: CallbackQuery):
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        if "Книга рецептов" not in p["inventory"]:
            await callback.answer("У тебя нет книги рецептов", show_alert=True)
            return
        await callback.answer()
        await safe_edit(callback.message, "📖 Книга рецептов\nВыбери рецепт:", book_kb(p))

    @dp.callback_query(F.data.startswith("book:recipe:"))
    async def cb_book_recipe(callback: CallbackQuery):
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        recipe_name = callback.data.split(":", 2)[2]
        if recipe_name not in RECIPES:
            await callback.answer("Нет такого рецепта", show_alert=True)
            return
        await callback.answer()
        await safe_edit(callback.message, recipe_text(p, recipe_name), recipe_kb(p, recipe_name))

    @dp.callback_query(F.data.startswith("book:craft:"))
    async def cb_book_craft(callback: CallbackQuery):
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        recipe_name = callback.data.split(":", 2)[2]
        recipe = RECIPES.get(recipe_name)
        if not recipe:
            await callback.answer("Нет такого рецепта", show_alert=True)
            return
        for ing, cnt in recipe["ingredients"].items():
            if p["inventory"].count(ing) < cnt:
                await callback.answer("Не хватает ингредиентов", show_alert=True)
                return
        for ing, cnt in recipe["ingredients"].items():
            for _ in range(cnt):
                p["inventory"].remove(ing)
        p["inventory"].append(recipe["result"])
        if recipe_name not in p["known_recipes"]:
            p["known_recipes"].append(recipe_name)
        save_players()
        await callback.answer(f"Сварено: {recipe['result']}")
        await safe_edit(callback.message, recipe_text(p, recipe_name), recipe_kb(p, recipe_name))

    @dp.callback_query(F.data == "book:no")
    async def cb_book_no(callback: CallbackQuery):
        await callback.answer("Не хватает ингредиентов", show_alert=True)