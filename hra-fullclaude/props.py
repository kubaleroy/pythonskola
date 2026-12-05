# things in the Depths that are not enemies: crates, barrels, the shrine, the merchant, pick-ups
from Classes import Entity, BlockEntity, NPC, Shop


class Breakable(BlockEntity):
    # a crate or a barrel, one hit breaks it
    def __init__(self, name, texture, x, y, explodes=False):
        super().__init__(name, texture, x, y)
        self.explodes = explodes    # barrels blow up


def Crate(x, y):
    return Breakable("Crate", "crate", x, y)


def Barrel(x, y):
    return Breakable("Barrel", "barrel", x, y, explodes=True)


class Shrine(BlockEntity):
    # pray once: full health + a random perk
    def __init__(self, x, y):
        super().__init__("Shrine", "shrine", x, y)
        self.used = False

    def use(self):
        self.used = True
        self.texture = "shrineDim"


class Merchant(NPC):
    # a trader in the Depths, has his own little shop
    def __init__(self, stock, x, y):
        super().__init__("Merchant", ["Psst! Rare goods, fair prices.", "Down here, gold is for spending.",
                                      "I don't fight. I just sell."], texture="merchant", x=x, y=y)
        self.shop = Shop("Merchant", "A trader with a big backpack.", exits={}, stock=stock)


class Pickup(Entity):
    # lies on the floor and flies to you: "coin" = gold, "heart" = health, "bomb" = +1 bomb
    def __init__(self, kind, amount, x, y):
        super().__init__(kind, {"coin": "coin", "heart": "heart", "bomb": "bomb"}[kind], x, y)
        self.kind = kind
        self.amount = amount
        self.age = 0.0
