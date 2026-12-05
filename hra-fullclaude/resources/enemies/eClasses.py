from copy import copy
from Classes import Enemy, Item, Weapon, Potion
import math
from random import choice, random

# drops
goo = Item("Slime goo", "Sticky. Worth a few coins.", value=6)
bone = Item("Bone", "Still rattles a bit.", value=5)
wing = Item("Bat wing", "Leathery and very light.", value=4)
WhiteSheets = Item("White Sheets", "I wander what was under them, was it really a ghost?", value=12)
dagger = Weapon("Goblin dagger", "Small, but sharper than a stick.", value=20, damage=40)
claw = Item("Crab claw", "It still pinches.", value=10)
shroom = Potion("Mushroom", "Heals 10 HP. Tastes like dirt.", value=5, effect=lambda target: target.heal(10))
crown = Item("Slime crown", "Wobbly, but real gold.", value=80)

def getRandomEnemy(level: int = 1, x: float = None, y: float = None) -> Enemy:
    enemy_classes = [Slime, Bat, Mushroom, Crab, Goblin, Skeleton, Ghost, KingSlime, Imp, DarkMage]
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
    RANGE = 1
    CD = 1.5
    CHASES = True       
    RANGED = False
    SPEED = 84
    POWER = 40             # hit strength, like a weapon's damage
    SHOT = None            # {"texture", "speed", "count", "spread"} for enemies that shoot
    SIZE = 1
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
                         ranged=self.RANGED, power=self.POWER, shot=self.SHOT, size=self.SIZE)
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
    CD = 1.4
    SPEED = 60
    POWER = 36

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
    POWER = 28

class Mushroom(ScalingEnemy):      
    NAME = "Mushroom"
    TEXTURE = "mushroom"
    LEVEL = 2
    BASE = {"health": 10, "attack": 4, "defense": 6, "xp": 4, "gold": 0}
    PER_LEVEL = {"health": 2, "attack": 1, "defense": 1, "xp": 2, "gold": 1}
    LOOT_TABLE = [(1, [shroom])]
    AGRO_RANGE = 0
    CD = 2.2
    RANGE = 4
    CHASES = False
    RANGED = True
    SPEED = 20
    POWER = 32
    SHOT = {"texture": "orbGreen", "speed": 55, "count": 1, "spread": 0}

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
    POWER = 44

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
    POWER = 44

class Skeleton(ScalingEnemy):      
    NAME = "Skeleton"
    TEXTURE = "skeleton"
    LEVEL = 5
    CD = 2
    BASE = {"health": 15, "attack": 7, "defense": 5, "xp": 10, "gold": 5}
    PER_LEVEL = {"health": 3, "attack": 1, "defense": 1, "xp": 3, "gold": 2}
    LOOT_TABLE = [(1, [bone])]
    AGRO_RANGE = 7
    RANGE = 5
    SPEED = 70
    RANGED = True
    POWER = 40
    SHOT = {"texture": "boneSpin", "speed": 80, "count": 1, "spread": 0}

class Ghost(ScalingEnemy):        
    NAME = "Ghost"
    TEXTURE = "ghost"
    LEVEL = 6
    CD = 1
    BASE = {"health": 10, "attack": 6, "defense": 10, "xp": 10, "gold": 2}
    PER_LEVEL = {"health": 2, "attack": 1, "defense": 2, "xp": 3, "gold": 1}
    LOOT_TABLE = [(1, [WhiteSheets])]
    AGRO_RANGE = 8
    SPEED = 75
    POWER = 40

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
    RANGE = 4
    RANGED = True
    POWER = 44
    SHOT = {"texture": "slimeShot", "speed": 60, "count": 3, "spread": 0.5}


class Imp(ScalingEnemy):
    NAME = "Imp"
    TEXTURE = "imp"
    LEVEL = 6
    CD = 1.8
    BASE = {"health": 12, "attack": 8, "defense": 5, "xp": 10, "gold": 6}
    PER_LEVEL = {"health": 2, "attack": 1, "defense": 1, "xp": 3, "gold": 2}
    LOOT_TABLE = []
    AGRO_RANGE = 8
    RANGE = 5
    SPEED = 85
    RANGED = True
    POWER = 44
    SHOT = {"texture": "fireball", "speed": 95, "count": 1, "spread": 0}


class DarkMage(ScalingEnemy):
    NAME = "Dark mage"
    TEXTURE = "darkMage"
    LEVEL = 8
    CD = 2.4
    BASE = {"health": 16, "attack": 9, "defense": 6, "xp": 14, "gold": 12}
    PER_LEVEL = {"health": 3, "attack": 1, "defense": 1, "xp": 3, "gold": 3}
    LOOT_TABLE = [(1, [shroom])]
    AGRO_RANGE = 6
    RANGE = 6
    SPEED = 55
    RANGED = True
    POWER = 44
    SHOT = {"texture": "magicBolt", "speed": 70, "count": 3, "spread": 0.35}


class Warden(ScalingEnemy):
    # boss: walks slowly at you and cycles through attack patterns
    NAME = "Hollow Warden"
    TEXTURE = "warden"
    LEVEL = 10
    CD = 1.2
    BASE = {"health": 300, "attack": 12, "defense": 10, "xp": 150, "gold": 200}
    PER_LEVEL = {"health": 16, "attack": 1, "defense": 1, "xp": 10, "gold": 10}
    LOOT_TABLE = [(1, [crown])]
    AGRO_RANGE = 0
    SPEED = 32
    POWER = 42
    SIZE = 2
    PATTERNS = ["aimed", "ring", "summon", "spiral", "aimed", "charge", "ring", "spiral"]
    TIMES = {"aimed": 3.0, "ring": 3.4, "spiral": 3.0, "summon": 1.6, "charge": 1.8}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.pattern = 0
        self.pattern_time = 0.0
        self.shot_timer = 0.5
        self.spin = 0.0

    def phase2(self) -> bool:
        return self.health < self.max_health / 2

    def current_pattern(self) -> str:
        return self.PATTERNS[self.pattern % len(self.PATTERNS)]

    def think(self, dt, aim: float) -> list:
        # aim = angle to the player, returns actions for the App:
        # ("shot", angle, speed, texture), ("summon", count), ("charge", angle)
        actions = []
        name = self.current_pattern()
        fast = 0.65 if self.phase2() else 1.0
        orb = "orbPurple" if self.phase2() else "orbRed"
        first = self.pattern_time == 0
        self.pattern_time += dt
        self.shot_timer -= dt
        if name == "aimed" and self.shot_timer <= 0:
            self.shot_timer = 0.7 * fast
            count = 5 if self.phase2() else 3
            for i in range(count):
                actions.append(("shot", aim + (i - (count - 1) / 2) * 0.22, 85, orb))
        elif name == "ring" and self.shot_timer <= 0:
            self.shot_timer = 1.1 * fast
            count = 16 if self.phase2() else 12
            self.spin += 0.2
            for i in range(count):
                actions.append(("shot", self.spin + i * 2 * math.pi / count, 60, "orbBlue"))
        elif name == "spiral" and self.shot_timer <= 0:
            self.shot_timer = 0.11 * fast
            self.spin += 0.38
            actions.append(("shot", self.spin, 70, orb))
            if self.phase2():
                actions.append(("shot", self.spin + math.pi, 70, orb))
        elif name == "summon" and first:
            actions.append(("summon", 3 if self.phase2() else 2))
        elif name == "charge" and first:
            actions.append(("charge", aim))
        if self.pattern_time >= self.TIMES[name] * (0.85 if self.phase2() else 1):
            self.pattern += 1
            self.pattern_time = 0.0
            self.shot_timer = 0.4
        return actions
