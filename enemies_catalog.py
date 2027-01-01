ENEMIES = {
    "Гоблин": {
        "hp": 55, "max_hp": 55, "weapon": "Ржавый кинжал",
        "cost": 1, "death_time": 30,
    },
    "Скелет": {
        "hp": 65, "max_hp": 65, "weapon": "Дубина",
        "cost": 2, "death_time": 30,
    },
    "Волк": {
        "hp": 80, "max_hp": 80, "weapon": "Клыки",
        "cost": 3, "death_time": 30,
    },
    "Орк": {
        "hp": 100, "max_hp": 100, "weapon": "Тяжёлый топор",
        "cost": 5, "death_time": 60,
    },
    "Огр": {
        "hp": 140, "max_hp": 140, "weapon": "Тяжёлая дубина",
        "cost": 8, "death_time": 90,
    },
    "Тёмный маг": {
        "hp": 70, "max_hp": 70, "weapon": "Посох",
        "cost": 10, "death_time": 75,
    },
    "Паук": {
        "hp": 45, "max_hp": 45, "weapon": "Жвала",
        "cost": 3, "death_time": 30,
        "loot_chance": {"Паутина": 0.2},
    },
    "Мать пауков": {
        "hp": 180, "max_hp": 180, "weapon": "Жвала",
        "cost": 12, "death_time": 90,
        "loot_chance": {"Паутина": 0.4},
        "miniboss": True,
        "spawn_children": 4,
    },
}