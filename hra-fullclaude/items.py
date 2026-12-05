# all items in one place, so the shop, chests and save files can make them by name
from copy import copy
from Classes import Item, Weapon, Gun, Potion, Projectile
from resources.enemies.eClasses import goo, bone, wing, WhiteSheets, dagger, claw, shroom, crown


def raise_max_health(target):
    target.max_health += 10
    target.heal(10)


# melee + potions
stick = Weapon("Stick", "Better than nothing.", value=8, damage=25, texture="stick")
sword = Weapon("Sword", "Sharp and shiny. Hit with E.", value=40, damage=65, texture="sword")
potion = Potion("Potion", "Heals 20 HP. Quick drink with Q.", value=10, effect=lambda target: target.heal(20), texture="potionRed")
big_potion = Potion("Big potion", "Heals 50 HP.", value=30, effect=lambda target: target.heal(50), texture="potionRed")
elixir = Potion("Elixir", "+10 max HP for good.", value=150, effect=raise_max_health, texture="potionBlue")
ring = Item("Old ring", "The elder's lost ring.", value=0, sellable=False, texture="ring")
def add_bombs(target):
    target.bombs = getattr(target, "bombs", 0) + 3

bombs = Potion("Bombs x3", "3 bombs. Throw them with G, they break crates too.", value=25, effect=add_bombs, texture="bomb")
inventory_upgrade = Potion("Bag upgrade", "Increases your inventory space by 2.", value=50,
                           effect=lambda target: target.expand_inventory(2), texture="key")

# bullets (damage comes from the gun)
def shot(name, texture, speed, expire_in=1.4, pierce=1):
    return Projectile(name, texture=texture, x=0, y=0, speed=speed, direction=(0, 0), damage=0,
                      expire_in=expire_in, pierce=pierce)

bullet = shot("Bullet", "bulletRight", 230)
heavy_bullet = shot("Heavy bullet", "bulletRight", 270, pierce=2)
pellet = shot("Pellet", "pellets", 210, expire_in=0.45)
laser = shot("Laser", "laserRight", 320, pierce=4)

# guns
pistol = Gun("Pistol", "Trusty sidearm. 8 shots.", value=30, damage=55, ammo_capacity=8, projectile=bullet,
             texture="pistol", spread=0.06, fire_rate=0.28, reload_time=0.9, sound="shoot")
revolver = Gun("Revolver", "Slow but hits hard, goes through 2 enemies.", value=90, damage=105, ammo_capacity=6,
               projectile=heavy_bullet, texture="revolver", spread=0.03, fire_rate=0.45, reload_time=1.4, sound="revolver")
rifle = Gun("Rifle", "Hold the button for rapid fire.", value=160, damage=38, ammo_capacity=24, projectile=bullet,
            texture="rifle", spread=0.14, fire_rate=0.1, reload_time=1.7, sound="rifle")
shotgun = Gun("Shotgun", "A powerful close-range weapon.", value=120, damage=34, ammo_capacity=5, shoots=5,
              projectile=pellet, texture="shotgun", spread=0.75, fire_rate=0.75, reload_time=1.6, sound="shotgun")
blaster = Gun("Blaster", "Laser that pierces through 4 enemies.", value=320, damage=70, ammo_capacity=14,
              projectile=laser, texture="blaster", spread=0.02, fire_rate=0.22, reload_time=1.2, sound="laser")

everything = [stick, sword, potion, big_potion, elixir, ring, inventory_upgrade, bombs,
              pistol, revolver, rifle, shotgun, blaster,
              goo, bone, wing, WhiteSheets, dagger, claw, shroom, crown]
catalog = {item.name: item for item in everything}
guns = [pistol, revolver, rifle, shotgun, blaster]


def make(name: str):
    # a fresh copy of an item by its name
    item = copy(catalog[name])
    if isinstance(item, Gun):
        item.current_ammo = item.ammo_capacity
        item.cooldown = item.reloading = 0.0
    return item
