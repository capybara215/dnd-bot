import os
from PIL import Image, ImageDraw

ASSETS = "assets"
os.makedirs(ASSETS, exist_ok=True)

SIZE = 64


def new_img():
    return Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))


def save(img, name):
    img.save(os.path.join(ASSETS, name))


def room():
    img = new_img()
    d = ImageDraw.Draw(img)
    d.rectangle([4, 4, SIZE - 4, SIZE - 4], fill=(210, 210, 210, 255), outline=(40, 40, 40, 255), width=4)
    save(img, "room.png")


def room_cleared():
    img = new_img()
    d = ImageDraw.Draw(img)
    d.rectangle([4, 4, SIZE - 4, SIZE - 4], fill=(160, 160, 160, 255), outline=(40, 40, 40, 255), width=4)
    d.line([16, 32, 28, 44], fill=(60, 140, 60, 255), width=6)
    d.line([28, 44, 48, 20], fill=(60, 140, 60, 255), width=6)
    save(img, "room_cleared.png")


def enemy():
    img = new_img()
    d = ImageDraw.Draw(img)
    d.rectangle([4, 4, SIZE - 4, SIZE - 4], fill=(200, 90, 90, 255), outline=(40, 40, 40, 255), width=4)
    # череп
    d.ellipse([18, 14, 46, 40], fill=(240, 240, 240, 255), outline=(20, 20, 20, 255), width=3)
    d.rectangle([24, 34, 30, 42], fill=(240, 240, 240, 255))
    d.rectangle([34, 34, 40, 42], fill=(240, 240, 240, 255))
    d.ellipse([24, 24, 30, 30], fill=(20, 20, 20, 255))
    d.ellipse([34, 24, 40, 30], fill=(20, 20, 20, 255))
    save(img, "enemy.png")


def loot():
    img = new_img()
    d = ImageDraw.Draw(img)
    # сундук
    d.rectangle([10, 28, 54, 52], fill=(150, 100, 50, 255), outline=(40, 25, 10, 255), width=3)
    d.rectangle([10, 18, 54, 32], fill=(180, 130, 60, 255), outline=(40, 25, 10, 255), width=3)
    d.rectangle([28, 26, 36, 38], fill=(240, 200, 60, 255), outline=(40, 25, 10, 255), width=2)
    save(img, "loot.png")


def player():
    img = new_img()
    d = ImageDraw.Draw(img)
    d.ellipse([12, 12, 52, 52], fill=(70, 120, 220, 255), outline=(20, 30, 80, 255), width=4)
    d.ellipse([24, 22, 30, 28], fill=(255, 255, 255, 255))
    d.ellipse([34, 22, 40, 28], fill=(255, 255, 255, 255))
    save(img, "player.png")


if __name__ == "__main__":
    room()
    room_cleared()
    enemy()
    loot()
    player()
    print("Ассеты созданы в", ASSETS)