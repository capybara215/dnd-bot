from aiogram import F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

from data import players, get_player, save_players, WEAPONS, DEV_USER_ID
from utils import safe_edit

awaiting_admin = {}


def admin_panel_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎁 Выдать предмет", callback_data="adm_panel:give_item")],
        [InlineKeyboardButton(text="📈 Изменить статы", callback_data="adm_panel:stats")],
        [InlineKeyboardButton(text="🗑 Удалить аккаунт", callback_data="adm_panel:delete")],
        [InlineKeyboardButton(text="👥 Список игроков", callback_data="adm_panel:list")],
        [InlineKeyboardButton(text="🧹 Вайп", callback_data="adm_panel:wipe")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="menu")],
    ])


def stats_choice_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⭐ Уровень", callback_data="adm_panel:stat:level")],
        [InlineKeyboardButton(text="💰 Золото", callback_data="adm_panel:stat:gold")],
        [InlineKeyboardButton(text="✨ XP", callback_data="adm_panel:stat:xp")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="adm_panel")],
    ])


def wipe_confirm_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Да, сбросить всё", callback_data="adm_panel:wipe:yes")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="adm_panel")],
    ])


def find_by_name(name: str):
    low = name.strip().lower()
    for uid, pl in players.items():
        if isinstance(pl, dict) and pl.get("name", "").lower() == low:
            return uid, pl
    return None, None


def register(dp):
    @dp.callback_query(F.data == "adm_panel")
    async def cb_admin_panel(callback: CallbackQuery):
        if callback.from_user.id != DEV_USER_ID:
            await callback.answer("Нет доступа", show_alert=True)
            return
        await callback.answer()
        await safe_edit(callback.message, "🛠 Админ-панель", admin_panel_kb())

    @dp.callback_query(F.data == "adm_panel:give_item")
    async def cb_give_item(callback: CallbackQuery):
        if callback.from_user.id != DEV_USER_ID:
            await callback.answer("Нет доступа", show_alert=True)
            return
        awaiting_admin[callback.from_user.id] = {"action": "give_item"}
        await callback.answer()
        await safe_edit(
            callback.message,
            "🎁 Выдать предмет\n\nНапиши: <ник> <название предмета>\nНапример: Вася Меч",
            InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ Назад", callback_data="adm_panel")]]),
        )

    @dp.callback_query(F.data == "adm_panel:stats")
    async def cb_stats_menu(callback: CallbackQuery):
        if callback.from_user.id != DEV_USER_ID:
            await callback.answer("Нет доступа", show_alert=True)
            return
        await callback.answer()
        await safe_edit(callback.message, "📈 Что меняем?", stats_choice_kb())

    @dp.callback_query(F.data.startswith("adm_panel:stat:"))
    async def cb_stat_choose(callback: CallbackQuery):
        if callback.from_user.id != DEV_USER_ID:
            await callback.answer("Нет доступа", show_alert=True)
            return
        stat = callback.data.split(":")[-1]
        awaiting_admin[callback.from_user.id] = {"action": "stat", "stat": stat}
        await callback.answer()
        await safe_edit(
            callback.message,
            f"📈 Изменить {stat}\n\nНапиши: <ник> <значение>\nНапример: Вася +5 или Вася -10",
            InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ Назад", callback_data="adm_panel")]]),
        )

    @dp.callback_query(F.data == "adm_panel:delete")
    async def cb_delete(callback: CallbackQuery):
        if callback.from_user.id != DEV_USER_ID:
            await callback.answer("Нет доступа", show_alert=True)
            return
        awaiting_admin[callback.from_user.id] = {"action": "delete"}
        await callback.answer()
        await safe_edit(
            callback.message,
            "🗑 Удалить аккаунт\n\nНапиши ник игрока, которого удалить.",
            InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ Назад", callback_data="adm_panel")]]),
        )

    @dp.callback_query(F.data == "adm_panel:list")
    async def cb_list(callback: CallbackQuery):
        if callback.from_user.id != DEV_USER_ID:
            await callback.answer("Нет доступа", show_alert=True)
            return
        lines = ["👥 Игроки:", ""]
        for uid, pl in players.items():
            if not isinstance(pl, dict):
                continue
            lines.append(f"{pl.get('name', '?')} — ID {uid}, ур. {pl.get('level', 1)}, 💰 {pl.get('gold', 0)}")
        if len(lines) == 2:
            lines.append("Пока никого.")
        await callback.answer()
        await safe_edit(callback.message, "\n".join(lines), admin_panel_kb())

    @dp.callback_query(F.data == "adm_panel:wipe")
    async def cb_wipe(callback: CallbackQuery):
        if callback.from_user.id != DEV_USER_ID:
            await callback.answer("Нет доступа", show_alert=True)
            return
        await callback.answer()
        await safe_edit(
            callback.message,
            "🧹 Вайп\n\nУдалить ВСЕХ игроков и их прогресс? Это необратимо.",
            wipe_confirm_kb(),
        )

    @dp.callback_query(F.data == "adm_panel:wipe:yes")
    async def cb_wipe_yes(callback: CallbackQuery):
        if callback.from_user.id != DEV_USER_ID:
            await callback.answer("Нет доступа", show_alert=True)
            return
        players.clear()
        save_players()
        await callback.answer("Все данные сброшены")
        await safe_edit(callback.message, "🧹 Вайп выполнен. Все игроки удалены.", admin_panel_kb())

    @dp.message(F.text & ~F.text.startswith("/"))
    async def handle_admin_input(message: Message):
        if message.from_user.id != DEV_USER_ID:
            return
        state = awaiting_admin.pop(message.from_user.id, None)
        if not state:
            return
        parts = message.text.strip().split(maxsplit=1)
        action = state["action"]

        if action == "give_item":
            if len(parts) < 2:
                await message.answer("Формат: <ник> <предмет>")
                return
            name = parts[0]
            item = parts[1].strip()
            uid, p = find_by_name(name)
            if p is None:
                await message.answer("Игрок не найден")
                return
            if item not in WEAPONS:
                await message.answer("Такого предмета нет")
                return
            p["inventory"].append(item)
            save_players()
            await message.answer(f"Выдано: {item} игроку {p['name']}")
            return

        if action == "stat":
            if len(parts) < 2:
                await message.answer("Формат: <ник> <значение>")
                return
            name = parts[0]
            try:
                value = int(parts[1])
            except ValueError:
                await message.answer("Значение должно быть числом")
                return
            uid, p = find_by_name(name)
            if p is None:
                await message.answer("Игрок не найден")
                return
            stat = state["stat"]
            if stat == "level":
                p["level"] = max(1, p["level"] + value)
            elif stat == "gold":
                p["gold"] = max(0, p["gold"] + value)
            elif stat == "xp":
                p["xp"] = max(0, p["xp"] + value)
            save_players()
            await message.answer(f"Стата {stat} изменена на {value} у {p['name']}")
            return

        if action == "delete":
            name = parts[0]
            uid, p = find_by_name(name)
            if p is None:
                await message.answer("Игрок не найден")
                return
            players.pop(uid, None)
            save_players()
            await message.answer(f"Аккаунт {name} (ID {uid}) удалён")
            return