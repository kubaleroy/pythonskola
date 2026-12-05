# perks: after every floor of the Depths you pick 1 of 3, they last until the run ends
# (Big heart is the only one that stays for good)


class Perk:
    def __init__(self, key, name, text, icon, stacks=False):
        self.key = key
        self.name = name
        self.text = text
        self.icon = icon        # texture shown in the toast
        self.stacks = stacks    # can you take it more than once


perks = [
    Perk("damage", "Sharp shooter", "Guns hit 20% harder.", "pistol", stacks=True),
    Perk("reload", "Quick hands", "Reload 60% faster.", "ammo"),
    Perk("firerate", "Trigger happy", "Shoot 25% faster.", "rifle"),
    Perk("ammo", "Deep pockets", "1 in 4 shots costs no ammo.", "ammo"),
    Perk("crit", "Lucky", "Critical hits happen 3x as often.", "spark"),
    Perk("vampire", "Vampire", "Heal 2 HP for every kill.", "heart"),
    Perk("speed", "Fleet feet", "Walk 15% faster and dash more often.", "playerRightWalk1"),
    Perk("bomber", "Bomber", "+3 bombs now, and bigger blasts.", "bomb"),
    Perk("pierce", "Piercing rounds", "Bullets go through 1 more enemy.", "bulletRight", stacks=True),
    Perk("ricochet", "Ricochet", "Bullets bounce off walls once.", "bulletRight"),
    Perk("magnet", "Magnet", "Pick-ups fly to you from far away, +50% gold from kills.", "coin"),
    Perk("secondWind", "Second wind", "Once per floor, a deadly hit leaves you at 1 HP.", "potionRed"),
    Perk("heart", "Big heart", "+15 max HP, for good.", "heart", stacks=True),
    Perk("armor", "Thick skin", "Take 15% less damage.", "shrineDim", stacks=True),
]
byKey = {perk.key: perk for perk in perks}


def offer(rng, owned: list, count: int = 3) -> list:
    # perks you can still get, picked at random
    choices = [perk for perk in perks if perk.stacks or perk.key not in owned]
    return rng.sample(choices, min(count, len(choices)))
