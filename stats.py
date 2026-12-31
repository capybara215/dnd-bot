from aiogram import F
from aiogram.types import CallbackQuery

from data import WEAPONS, get_player
from keyboards import back_kb
from utils import safe_edit


def stats_text(p):
    weapon = p["weapon"] or "нет"
    q = p["quest"]
    q_text = f"{q['name']}: {q['progress']}/{q['goal']}" + (" ✅" if q["done"] else "")
    if p["weapon"]:
        w = WEAPONS[p["weapon"]]
        dmg_line = (
            f"⚔️ Урон: {p['attack']} + {w['dmg_min']}–{w['dmg_max']} "
            f"(крит {w['crit_min']}–{w['crit_max']}, {int(w['crit_chance']*100)}%)"
        )
    else:
        dmg_line = f"⚔️ Урон: {p['attack']} (без оружия)"
    pvp_line = f"🥊 Ринг: {p.get('pvp_wins', 0)} побед / {p.get('pvp_losses', 0)} поражений"
    return (
        f"👤 {p['name']}\n"
        f"🗺 Локация: {p['location']}\n"
        f"❤️ HP: {p['hp']}/{p['max_hp']}\n"
        f"{dmg_line}\n"
        f"🗡 Оружие: {weapon}\n"
        f"💰 Золото: {p['gold']}\n"
        f"⭐ Уровень: {p['level']} (XP: {p['xp']})\n"
        f"💀 Убийств: {p['kills']}\n"
        f"{pvp_line}\n"
        f"📜 Квест: {q_text}"
    )


def register(dp):
    @dp.callback_query(F.data == "stats")
    async def cb_stats(callback: CallbackQuery):
        p = get_player(callback.from_user.id)
        if p is None:
            await callback.answer("Сначала /start", show_alert=True)
            return
        await callback.answer()
        await safe_edit(callback.message, stats_text(p), back_kb())