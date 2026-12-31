@dp.callback_query(F.data == "arena:attack")
async def cb_attack(callback: CallbackQuery):
    if is_gathering(callback.from_user.id):
        await callback.answer("Идёт сбор реагентов. Заверши его сначала.", show_alert=True)
        return
    p = get_player(callback.from_user.id)
    if p is None:
        await callback.answer("Сначала /start", show_alert=True)
        return
    if is_dead(p, callback.from_user.id):
        await callback.answer(f"Ты погиб. Арена недоступна ещё {dead_remaining(p, callback.from_user.id)} сек.", show_alert=True)
        return
    await callback.answer()
    text, kb = do_attack(p)
    await safe_edit(callback.message, text, kb)

@dp.callback_query(F.data == "arena:crossbow")
async def cb_crossbow(callback: CallbackQuery):
    if is_gathering(callback.from_user.id):
        await callback.answer("Идёт сбор реагентов. Заверши его сначала.", show_alert=True)
        return
    p = get_player(callback.from_user.id)
    if p is None:
        await callback.answer("Сначала /start", show_alert=True)
        return
    if is_dead(p, callback.from_user.id):
        await callback.answer(f"Ты погиб. Арена недоступна ещё {dead_remaining(p, callback.from_user.id)} сек.", show_alert=True)
        return
    if p.get("weapon") != "Арбалет":
        await callback.answer("Нужен арбалет в руках", show_alert=True)
        return
    await callback.answer()
    text, kb = do_attack(p, guaranteed_crit=True, skip_next=True)
    await safe_edit(callback.message, text, kb)

@dp.callback_query(F.data == "arena:spear")
async def cb_spear(callback: CallbackQuery):
    if is_gathering(callback.from_user.id):
        await callback.answer("Идёт сбор реагентов. Заверши его сначала.", show_alert=True)
        return
    p = get_player(callback.from_user.id)
    if p is None:
        await callback.answer("Сначала /start", show_alert=True)
        return
    if is_dead(p, callback.from_user.id):
        await callback.answer(f"Ты погиб. Арена недоступна ещё {dead_remaining(p, callback.from_user.id)} сек.", show_alert=True)
        return
    if "Копьё" not in p["inventory"]:
        await callback.answer("Нет копья", show_alert=True)
        return
    if p.get("weapon") is None:
        await callback.answer("Сначала экипируй оружие", show_alert=True)
        return
    if p.get("enemy") is None:
        await callback.answer("Копьё используется только в бою", show_alert=True)
        return
    await callback.answer("Копьё активировано: следующий удар — крит")
    p["next_crit"] = True
    p["inventory"].remove("Копьё")
    save_players()
    await safe_edit(
        callback.message,
        "Ты приготовил копьё. Следующий удар будет критическим.\n\n" + battle_text(p),
        battle_kb(p),
    )

@dp.callback_query(F.data == "arena:potion")
async def cb_potion(callback: CallbackQuery):
    if is_gathering(callback.from_user.id):
        await callback.answer("Идёт сбор реагентов. Заверши его сначала.", show_alert=True)
        return
    p = get_player(callback.from_user.id)
    if p is None:
        await callback.answer("Сначала /start", show_alert=True)
        return
    if is_dead(p, callback.from_user.id):
        await callback.answer(f"Ты погиб. Арена недоступна ещё {dead_remaining(p, callback.from_user.id)} сек.", show_alert=True)
        return
    if "Зелье регенерации" not in p["inventory"]:
        await callback.answer("Нет зелья", show_alert=True)
        return
    if p.get("enemy") is None:
        await callback.answer("Зелье используется только в бою", show_alert=True)
        return
    await callback.answer()
    heal = roll_potion_heal()
    p["hp"] = min(p["max_hp"], p["hp"] + heal)
    p["inventory"].remove("Зелье регенерации")
    save_players()
    await safe_edit(
        callback.message,
        f"Ты выпил зелье (+{heal} HP).\n\n" + battle_text(p),
        battle_kb(p),
    )

@dp.callback_query(F.data == "arena:flee")
async def cb_flee(callback: CallbackQuery):
    if is_gathering(callback.from_user.id):
        await callback.answer("Идёт сбор реагентов. Заверши его сначала.", show_alert=True)
        return
    p = get_player(callback.from_user.id)
    if p is None:
        await callback.answer("Сначала /start", show_alert=True)
        return
    if p["enemy"] is None:
        await callback.answer("Некого прогонять", show_alert=True)
        return
    await callback.answer()
    p["enemy"] = None
    p["skip_turn"] = False
    p["next_crit"] = False
    save_players()
    await safe_edit(callback.message, "Ты сбежал с арены.\n\n" + player_block(p), arena_kb(False))