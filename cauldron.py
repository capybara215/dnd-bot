from aiogram import F
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

from data import RECIPES, WEAPONS, get_player, save_players
from utils import safe_edit


def cauldron_kb(p):
    rows = []
    for reagent, count in p.get("cauldron", {}).items():
        if count > 0:
            rows.append([InlineKeyboardButton(text=f"В котле: {reagent} x{count}", callback_data="cauldron:info")])
    for item in p["inventory"]:
        w = WEAPONS.get(item, {})
        if w.get("type") == "reagent":
            rows.append([InlineKeyboardButton(text=f"Закинуть {item}", callback_data=f"cauldron:add:{item}")])
    if p.get("cauldron"):
        rows.append([InlineKeyboardButton(text="🔥 Сварить", callback_data="cauldron:cook")])
        rows.append([InlineKeyboardButton(text="🔄 Вернуть ингредиенты", callback_data="cauldron:clear")])
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="inventory")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def cauldron_text(p):
    lines = ["🥣 Котёл", ""]
    if p.get("cauldron"):
        lines.append("В котле:")
        for reagent, count in p["cauldron"].items():
            if count > 0:
                lines.append(f"  {reagent}: {count}")
    else:
        lines.append("Котёл пуст. Закинь реагенты из инвентаря.")
    lines.append("")
    lines.append("Сварить можно только по правильному рецепту. Если ошибиться — ингредиенты сгорят.")
    return "\n".join(lines)


def match_recipe(cauldron):
    for name, recipe in RECIPES.items():
        if cauldron == recipe["ingredients"]:
            return recipe
    return None


def register(dp):
    @dp.callback_query(F.data == "cauldron:open")
    async def cb_open(callback: CallbackQuery):
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        if p.get("level", 1) < 2:
            await callback.answer("Котёл недоступен: сначала открой Лес (2 уровень)", show_alert=True)
            return
        await callback.answer()
        await safe_edit(callback.message, cauldron_text(p), cauldron_kb(p))

    @dp.callback_query(F.data.startswith("cauldron:add:"))
    async def cb_add(callback: CallbackQuery):
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        item = callback.data.split(":", 2)[2]
        if item not in p["inventory"] or WEAPONS.get(item, {}).get("type") != "reagent":
            await callback.answer("Нет такого реагента", show_alert=True)
            return
        p["cauldron"][item] = p["cauldron"].get(item, 0) + 1
        p["inventory"].remove(item)
        save_players()
        await callback.answer(f"В котёл: {item}")
        await safe_edit(callback.message, cauldron_text(p), cauldron_kb(p))

    @dp.callback_query(F.data == "cauldron:cook")
    async def cb_cook(callback: CallbackQuery):
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        if not p.get("cauldron"):
            await callback.answer("Котёл пуст", show_alert=True)
            return
        recipe = match_recipe(p["cauldron"])
        if recipe is None:
            p["cauldron"] = {}
            save_players()
            await callback.answer("Не вышло! Ингредиенты сгорели.", show_alert=True)
            await safe_edit(callback.message, cauldron_text(p), cauldron_kb(p))
            return
        p["cauldron"] = {}
        p["inventory"].append(recipe["result"])
        if recipe["result"] not in p["known_recipes"]:
            p["known_recipes"].append(recipe["result"])
        save_players()
        await callback.answer(f"Сварено: {recipe['result']}")
        await safe_edit(callback.message, cauldron_text(p), cauldron_kb(p))

    @dp.callback_query(F.data == "cauldron:clear")
    async def cb_clear(callback: CallbackQuery):
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        for reagent, count in p.get("cauldron", {}).items():
            for _ in range(count):
                p["inventory"].append(reagent)
        p["cauldron"] = {}
        save_players()
        await callback.answer("Ингредиенты возвращены")
        await safe_edit(callback.message, cauldron_text(p), cauldron_kb(p))

    @dp.callback_query(F.data == "cauldron:info")
    async def cb_info(callback: CallbackQuery):
        await callback.answer()