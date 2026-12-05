from copy import copy
from Classes import Enemy, Item, Projectile, Weapon, Potion
from random import choice

# drops
goo = Item("Slime goo", "Sticky. Worth a few coins.", value=6)
bone = Item("Bone", "Still rattles a bit.", value=5)
wing = Item("Bat wing", "Leathery and very light.", value=4)
WhiteSheets = Item("White Sheets", "I wander what was under them, was it really a ghost?", value=12)
dagger = Weapon("Goblin dagger", "Small, but sharper than a stick.", value=20, damage=25)
claw = Item("Crab claw", "It still pinches.", value=10)
shroom = Potion("Mushroom", "Heals 10 HP. Tastes like dirt.", value=5, effect=lambda target: target.heal(10))
crown = Item("Slime crown", "Wobbly, but real gold.", value=80)

def getRandomEnemy(level: int = 1, x: float = None, y: float = None) -> Enemy:
    enemy_classes = [Slime, Bat, Mushroom, Crab, Goblin, Skeleton, Ghost, KingSlime]
    enemy_class = choice(enemy_classes)
    return enemy_class(level=level, x=x, y=y)

class ScalingEnemy(Enemy):
    NAME = "Enemy"
    TEXTURE = None
    LEVEL = 1             
    BASE = {"health": 10, "attack": 5, "defense": 5, "xp": 5, "gold": 1} 
    PER_LEVEL = {"health": 2, "attack": 1, "defense": 1, "xp": 2, "gold": 1}
    LOOT_TABLE = []        
    AGRO_RANGE = 5
    SHOT = None
    RANGE = 1
    CD = 1.5
    CHASES = True       
    RANGED = False
    SPEED = 84
    def __init__(self, name: str = None, level: int = None, BASEloot: list = None, x: float = None, y: float = None,
                 AgroLevel: int = None, multipliers: dict = None):
        if level is None:
            level = self.LEVEL
        if multipliers is None:
            multipliers = dict(self.PER_LEVEL)
        loot = BASEloot if BASEloot else []
        for minLevel, items in multipliers.get("loot", self.LOOT_TABLE):
            if level >= minLevel:
                loot = items
            else:
                break
        super().__init__(name if name else self.NAME,
                         health=self.BASE["health"] + level * multipliers.get("health", 0),
                         attack=self.BASE["attack"] + level * multipliers.get("attack", 0),
                         defense=self.BASE["defense"] + level * multipliers.get("defense", 0),
                         level=level,
                         xp=self.BASE["xp"] + level * multipliers.get("xp", 0),
                         gold=self.BASE["gold"] + level * multipliers.get("gold", 0),
                         loot=[copy(item) for item in loot],
                         texture=self.TEXTURE, x=x, y=y, agro=self.CHASES,
                         agro_range=AgroLevel if AgroLevel is not None else self.AGRO_RANGE, speed=self.SPEED,
                         CD = self.CD, attack_range=self.RANGE,
                         ranged=self.RANGED, projectile=self.SHOT)
        self.multipliers = multipliers


# enemy types 
class Slime(ScalingEnemy):        
    NAME = "Slime"
    TEXTURE = "slime"
    LEVEL = 2
    BASE = {"health": 12, "attack": 6, "defense": 5, "xp": 6, "gold": 3}
    PER_LEVEL = {"health": 2, "attack": 1, "defense": 1, "xp": 2, "gold": 1}
    LOOT_TABLE = [(1, [goo])]
    AGRO_RANGE = 15
    CD = 2
    SPEED = 60

class Bat(ScalingEnemy):           
    NAME = "Bat"
    TEXTURE = "bat"
    LEVEL = 3
    BASE = {"health": 6, "attack": 5, "defense": 2, "xp": 4, "gold": 0}
    PER_LEVEL = {"health": 2, "attack": 1, "defense": 1, "xp": 2, "gold": 1}
    LOOT_TABLE = [(1, [wing])]
    AGRO_RANGE = 9
    CD = 1
    SPEED = 90

class Mushroom(ScalingEnemy):      
    NAME = "Mushroom"
    TEXTURE = "mushroom"
    LEVEL = 2
    BASE = {"health": 10, "attack": 4, "defense": 6, "xp": 4, "gold": 0}
    PER_LEVEL = {"health": 2, "attack": 1, "defense": 1, "xp": 2, "gold": 1}
    LOOT_TABLE = [(1, [shroom])]
    AGRO_RANGE = 0
    CD = 1.5
    RANGE = 3
    CHASES = False
    SPEED = 20

class Crab(ScalingEnemy):           
    NAME = "Crab"
    TEXTURE = "crab"
    LEVEL = 4
    CD = 1
    BASE = {"health": 13, "attack": 6, "defense": 4, "xp": 7, "gold": 6}
    PER_LEVEL = {"health": 3, "attack": 1, "defense": 1, "xp": 2, "gold": 1}
    LOOT_TABLE = [(1, [claw])]
    AGRO_RANGE = 13
    SPEED = 60

class Goblin(ScalingEnemy):       
    NAME = "Goblin"
    TEXTURE = "goblin"
    CD = 2
    LEVEL = 4
    BASE = {"health": 14, "attack": 7, "defense": 5, "xp": 6, "gold": 10}
    PER_LEVEL = {"health": 3, "attack": 1, "defense": 1, "xp": 3, "gold": 3}
    LOOT_TABLE = [(1, []), (4, [dagger])]
    AGRO_RANGE = 9
    SPEED = 80

class Skeleton(ScalingEnemy):      
    NAME = "Skeleton"
    TEXTURE = "skeleton"
    LEVEL = 5
    CD = 2
    BASE = {"health": 15, "attack": 7, "defense": 5, "xp": 10, "gold": 5}
    PER_LEVEL = {"health": 3, "attack": 1, "defense": 1, "xp": 3, "gold": 2}
    LOOT_TABLE = [(1, [bone])]
    AGRO_RANGE = 7
    SHOT = Projectile("Bone", "boneSpin1",0,0,speed=90,direction=(0,0), damage=5, expire_in=3, pierce=1, angularV=720)
    RANGE = 5
    SPEED = 70
    RANGED = True

class Ghost(ScalingEnemy):        
    NAME = "Ghost"
    TEXTURE = "ghost"
    LEVEL = 6
    CD = 1
    BASE = {"health": 10, "attack": 6, "defense": 10, "xp": 10, "gold": 2}
    PER_LEVEL = {"health": 2, "attack": 1, "defense": 2, "xp": 3, "gold": 1}
    LOOT_TABLE = [(1, [WhiteSheets])]
    AGRO_RANGE = 8
    SPEED = 90

class KingSlime(ScalingEnemy):     
    NAME = "King slime"
    TEXTURE = "kingSlime"
    LEVEL = 8
    CD = 2.5
    BASE = {"health": 40, "attack": 8, "defense": 6, "xp": 20, "gold": 20}
    PER_LEVEL = {"health": 5, "attack": 1, "defense": 1, "xp": 5, "gold": 5}
    LOOT_TABLE = [(1, [crown, goo])]
    AGRO_RANGE = 12
    SPEED = 40
