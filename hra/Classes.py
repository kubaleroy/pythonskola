

#zkousim si classy, dlouho sem je nepouzival trosku autocomplete assisted - kuba
import math
from random import randint, random
from copy import copy
from resources.tiles.tiles import Tile 

# damage
crit_chance = 1/16      
crit_multiplier = 1.5
fist_damage = 10        # dmg without weapon 

def calculate_damage(attacker, defender, weapon=None):
    power = weapon.damage if weapon is not None else fist_damage
    ratio = attacker.attack / max(defender.defense, 1)
    damage = ((2 * attacker.level / 5 + 2) * power * ratio) / 50 + 2
    crit = random() < crit_chance
    if crit:
        damage *= crit_multiplier
    damage *= randint(85, 100) / 100 
    return max(int(damage), 1), crit

# entities - minecraft logic
class Entity(object):
    def __init__(self, name: str, texture: str = None, x: float = None, y: float = None):
        self.name = name
        self.texture = texture
        self.x = x
        self.y = y

class Character(Entity):
    def __init__(self, name: str, inventory: list, conversations: list,
                 killable: bool, health: int, attack: int, defense: int,
                 max_health: int = None, level: int = 1, texture: str = None, x: float = None, y: float = None):
        super().__init__(name, texture, x, y)
        self.conversations = conversations
        self.killable = killable
        self.health = health
        self.attack = attack
        self.defense = defense
        self.max_health = max_health
        self.level = level
        self.inventory = Inventory(items=inventory, space=len(inventory) + 10) 

    def heal(self, amount):
        self.health += amount 
        if self.max_health is not None:
            self.health = min(self.health, self.max_health)

    def take_damage(self, amount):
        self.health -= amount
        if self.health <= 0:
            if self.killable:
                self.die()
            else:
                self.health = 1

    def die(self):
        print(f"{self.name} has died.")
        # dalsi logika pro smrti 
    
    def get_attacked(self, attacker, weapon=None):
        damage, crit = calculate_damage(attacker, self, weapon)
        if crit:
            print("Critical hit!") #debug
        self.take_damage(damage)
        print(f"{self.name} took {damage} damage from {attacker.name}.") #debug
        return damage, crit

    def use_item(self, item):
        if item in self.inventory.items and item.usable:
            item.effect(self)
            self.inventory.remove_item(item)
        else:
            print(f"{self.name} cannot use {item.name}.") #debug

    def hit(self, target, weapon=None):
        if isinstance(target, Character):
            target.get_attacked(self, weapon)
        else:
            print(f"{self.name} cannot attack {target}.") #debug

class Player(Character):
    def __init__(self, name: str, inventory: list, conversations: list, 
                 health: int, attack: int, defense: int, 
                 inventory_space: int, balance: int, max_health: int, maxAgroLevel: int ):
        super().__init__(name, inventory, conversations=None, killable=True, 
                         health=health, attack=attack, defense=defense, max_health=max_health)
        self.inventory = Inventory(items=inventory, space=inventory_space, owner=self)
        self.balance = balance
        self.max_health = max_health
        self.xp = 0
        self.kills = []
        self.maxAgroLevel = maxAgroLevel

    def expand_inventory(self, amount):
        self.inventory.expand_space(amount)

    def gain_xp(self, amount) -> bool:
        self.xp += amount
        leveled = False
        while self.xp >= self.level * 10: 
            self.xp -= self.level * 10
            self.level += 1
            self.max_health += 5
            self.attack += 2
            self.defense += 1
            self.health = self.max_health
            leveled = True
        return leveled

    def get_weapon(self):
       return self.inventory.equipped_item if isinstance(self.inventory.equipped_item, Weapon) else None

    def add_to_inventory(self, item):
        return self.inventory.add_item(item)

    def remove_from_inventory(self, item):
        return self.inventory.remove_item(item)

    def build_Aggro_level(self, grid: list, enemies_Arouond: list) -> list:
        width, height = len(grid), len(grid[0])
        if self.x is None:
            player_pos = None
            for x in range(width):
                for y in range(height):
                    if grid[x][y] in "@&%":
                        player_pos = (x, y)
                        break
                if player_pos:
                    break
            if not player_pos:
                return [[(-1)*len(enemies_Arouond) for _ in range(height)] for _ in range(width)]
        else:
            player_pos = (int((self.x + 8) // 16), int((self.y + 13) // 16))
        emptyAgro = [[(-1)*len(enemies_Arouond) for _ in range(height)] for _ in range(width)]
        tilesAway = 0
        emptyAgro[player_pos[0]][player_pos[1]] = self.maxAgroLevel
        helperpos = [[player_pos]]
        explored = [player_pos]
        for _ in range(self.maxAgroLevel):
            tilesAway += 1
            newHelperPos = []
            for pos in helperpos[tilesAway-1]:
                x, y = pos
                if x > 0 and (x-1, y) not in explored and grid[x-1][y] not in Tile.solid:
                    emptyAgro[x-1][y] += self.maxAgroLevel - tilesAway
                    newHelperPos.append((x-1, y))
                    explored.append((x-1, y))
                if x < width-1 and (x+1, y) not in explored and grid[x+1][y] not in Tile.solid:
                    emptyAgro[x+1][y] += self.maxAgroLevel - tilesAway
                    newHelperPos.append((x+1, y))
                    explored.append((x+1, y))
                if y > 0 and (x, y-1) not in explored and grid[x][y-1] not in Tile.solid:
                    emptyAgro[x][y-1] += self.maxAgroLevel - tilesAway
                    newHelperPos.append((x, y-1))
                    explored.append((x, y-1))
                if y < height-1 and (x, y+1) not in explored and grid[x][y+1] not in Tile.solid:
                    emptyAgro[x][y+1] += self.maxAgroLevel - tilesAway
                    newHelperPos.append((x, y+1))
                    explored.append((x, y+1))
            helperpos.append(newHelperPos)
        return emptyAgro

class Projectile(Entity):
    def __init__(self, name: str, texture: str, x: float, y: float, speed: float, direction: tuple, damage: int, 
                 expire_in: float, pierce: int = 1, owner: Character = None, angularV: float = 0.0):
        super().__init__(name, texture, x, y)
        self.speed = speed
        self.direction = direction  #normalized vector
        self.damage = damage
        self.expire_in = expire_in  #seconds 
        self.pierce = pierce
        self.active = True
        self.owner = owner
        self.angularV = angularV
        self.angle = 0.0
        self.lastangle = 0.0
        self.elapsed_time = 0.0  
        self.hits = []

    def expire(self):
        self.active = False
        print(f"{self.name} has expired.")  #debug

    def update(self, dt: float):
        self.elapsed_time += dt
        if self.elapsed_time >= self.expire_in:
            self.expire()
        self.x += self.direction[0] * self.speed * dt
        self.y += self.direction[1] * self.speed * dt

    def hit(self, target: Character):
        if self.owner == target:
            return  
        if type(target) == type(self.owner):
            return  
        if (isinstance(target, Enemy) or isinstance(target, Player)) and target not in self.hits:
            self.hits.append(target)
            print(f"{self.name} hit {target.name} for {self.damage} damage.")  #debug
            self.pierce -= 1
            if self.pierce <= 0:
                self.expire()
                return True
        else:
            print(f"{self.name} cannot hit {target}.")  #debug
            return False
        return True

    def aim(self, target: Character) -> tuple:
        dx = target.x - self.x
        dy = target.y - self.y
        distance = math.sqrt(dx**2 + dy**2)
        if distance == 0:
            return (0, 0)
        return (dx / distance, dy / distance)

class Enemy(Character):
    def __init__(self, name: str, health: int, attack: int, defense: int, level: int = 1,
                 xp: int = 0, gold: int = 0, loot: list = None, texture: str = None, x: float = None, y: float = None,
                 agro: bool = True, agro_range: int = 5, speed: float = 60, CD: float = 10, attack_range: float = 1, 
                 ranged: bool = False, projectile: Projectile = None):
        super().__init__(name, inventory=[], conversations=[], killable=True, health=health,
                         attack=attack, defense=defense, max_health=health, level=level,
                         texture=texture, x=x, y=y)
        self.xp = xp
        self.gold = gold
        self.loot = loot if loot else []
        self.agro = agro
        self.agro_range = agro_range
        self.speed = speed
        self.cd = CD
        self.cd_counter = 0
        self.attack_range = attack_range
        self.radnomCd = 1
        self.randomCdcounter = 0
        self.randomCache = 0
        self.idle_for = 0
        self.walk_for = randint(1, 5)
        self.walked_for = 0
        self.chase_cache = None
        self.projectile = projectile
        self.ranged = ranged
        self.idle_time = randint(1, 5)
        self.lost_sight = 0  # seconds since a ranged enemy last saw the player

    def move(self, dx: float, dy: float):
        self.x += dx
        self.y += dy

    def rand(self, dt) -> int:
        self.randomCdcounter += dt
        if self.randomCdcounter >= self.radnomCd:
            self.randomCdcounter = 0
            self.randomCache = randint(0, 2)
            if randint(0, 1) == 1:
                self.randomCache = 0
        return self.randomCache

    def update_idle(self, dt):
        self.idle_for += dt

    def update_idle_walk(self, dt):
        self.walked_for += dt
        if self.walked_for >= self.walk_for:
            self.walked_for = 0
            return True
        return False

    def reset_idle(self):
        self.idle_for = 0

    def get_projectile(self, x: float, y: float, direction: tuple, owner: Character) -> Projectile:
        if self.projectile is not None:
            return Projectile(
                name=self.projectile.name, texture=self.projectile.texture, x=x, y=y,
                direction=direction, owner=owner, speed=self.projectile.speed, damage=self.attack,
                expire_in=self.projectile.expire_in, pierce=self.projectile.pierce, angularV=self.projectile.angularV
            )
        return None

    def aim(self, target: Character, owner: Character) -> tuple:
        if target is None:
            return None
        dx = target.x - owner.x
        dy = target.y - owner.y
        distance = math.sqrt(dx**2 + dy**2)
        if distance == 0:
            return (0, 0)
        return (dx / distance, dy / distance)

    def get_spread_direction(self, base_direction: tuple, spread: float) -> tuple:
        angle = math.atan2(base_direction[1], base_direction[0])
        spread_angle = (random() - 0.5) * spread
        new_angle = angle + spread_angle
        return (math.cos(new_angle), math.sin(new_angle))

    def shoot(self,target: Character, spread: float=0.0) -> Projectile:
        direction = self.aim(target, self)
        if direction == (0, 0) or self.projectile is None or direction is None:
            print(f"{self.name} cannot shoot without a valid direction or projectile.")  #debug
            return []
        if self.projectile is not None:
            direction = self.get_spread_direction(direction, spread)
            return self.get_projectile(self.x, self.y, direction, self)
        return None

class NPC(Character):
    def __init__(self, name: str, conversations: list, quest=None, texture: str = None, x: float = None, y: float = None):
        super().__init__(name, inventory=[], conversations=conversations, killable=False,
                         health=1, attack=0, defense=1, texture=texture, x=x, y=y)
        self.quest = quest
        self.talk_count = 0

    def talk(self) -> str:
        line = self.conversations[self.talk_count % len(self.conversations)]
        self.talk_count += 1
        return line

class BlockEntity(Entity):
    """klasifikace"""

class Container(BlockEntity):
    def __init__(self, name: str, items: list = None, gold: int = 0, texture: str = "chest",
                 x: float = None, y: float = None, open_texture: str = None, space: int = 20):
        super().__init__(name, texture, x, y)
        self.inventory = Inventory(name=name, items=items, space=space, owner=self)
        self.gold = gold
        self.open_texture = open_texture
        self.opened = False

    def is_empty(self) -> bool:
        return not self.inventory.items and not self.gold


class Item(object):
    def __init__(self, name: str, description: str, value: int, sellable: bool = True, 
                 usable: bool = False, effect: callable = None, equippable: bool = False, texture: str = None):
        self.name = name
        self.description = description
        self.value = value    
        self.sellable = sellable
        self.usable = usable
        self.effect = effect
        self.texture = texture
        self.equippable = equippable

class Weapon(Item):
    def __init__(self, name: str, description: str, value: int, damage: int, 
                 sellable: bool = True, usable: bool = False, effect: callable = None, durability: int = 100, 
                 equippable: bool = True, projectile: Projectile = None, texture: str = None):
        super().__init__(name, description, value, sellable, usable, effect, equippable, texture)
        self.damage = damage
        self.durability = durability
        self.projectile = projectile

    def get_projectile(self, x: float, y: float, direction: tuple, owner: Character) -> Projectile:
        if self.projectile is not None:
            return Projectile(
                name=self.projectile.name, texture=self.projectile.texture, x=x, y=y,
                direction=direction, owner=owner, speed=self.projectile.speed, damage=self.damage,
                expire_in=self.projectile.expire_in, pierce=self.projectile.pierce, angularV=self.projectile.angularV
            )
        return None



class Gun(Weapon):
    def __init__(self, name: str, description: str, value: int, damage: int, ammo_capacity: int,
                 sellable: bool = True, usable: bool = False, effect: callable = None, durability: int = 100, 
                 equippable: bool = True, projectile: Projectile = None, shoots: int = 1, spread: float = 0.1, texture: str = None,
                 fire_rate: float = 1.0, reload_time: float = 2.0):
        super().__init__(name, description, value, damage, sellable, usable, effect, durability, equippable, projectile, texture)
        self.ammo_capacity = ammo_capacity
        self.current_ammo = ammo_capacity
        self.shoots = shoots
        self.fire_rate = fire_rate
        self.spread = spread
        self.reload_time = reload_time
        self.update_hud = False  
        self.reloading = 0
        self.reloaded = False
        self.cd = 0

    def update(self, dt: float):
        if self.reloading > 0:
            self.reloading -= dt
        if self.cd > 0:
            self.cd -= dt
        if self.reloading < 0 and not self.reloaded:
            self.reloaded = True
            self.reload()
        if self.current_ammo <= 0 and not self.reloaded:
            self.reload()
        

    def reload(self):
        print(self.reloaded, self.reloading)  #debug
        if not self.reloaded:
            if self.reloading <= 0 and self.current_ammo < self.ammo_capacity:
                self.reloading = self.reload_time
        if self.reloaded and self.current_ammo < self.ammo_capacity:
            self.current_ammo = self.ammo_capacity
            self.reloaded = False
            self.update_hud = True
            self.reloading = 0
        return None

    def aim(self, target: Character, owner: Character) -> tuple:
        if target is None:
            return None
        dx = target.x - owner.x
        dy = target.y - owner.y
        distance = math.sqrt(dx**2 + dy**2)
        if distance == 0:
            return (0, 0)
        return (dx / distance, dy / distance)

    def get_spread_direction(self, base_direction: tuple) -> tuple:
        angle = math.atan2(base_direction[1], base_direction[0])
        spread_angle = (random() - 0.5) * self.spread
        new_angle = angle + spread_angle
        return (math.cos(new_angle), math.sin(new_angle))

    def shoot_projectiles(self,direction: tuple, owner: Character) -> list[Projectile]:
        if self.reloading > 0:
            return []  
        if self.cd > 0:
            return []
        if direction == (0, 0) or self.projectile is None or direction is None:
            print(f"{self.name} cannot shoot without a valid direction or projectile.")  #debug
            return []
        if self.current_ammo <= 0:
            print(f"{self.name} is out of ammo!")  #debug
            return []
        projectiles = []
        for _ in range(self.shoots):
            spread_direction = self.get_spread_direction(direction)
            projectile = self.get_projectile(owner.x, owner.y, spread_direction, owner)
            if projectile:
                projectiles.append(projectile)
        self.current_ammo -= 1
        self.cd = 1/self.fire_rate
        return projectiles


class Potion(Item):
    def __init__(self, name: str, description: str, value: int,
                 sellable: bool = True, usable: bool = True, effect: callable = None, equippable: bool = False):
        super().__init__(name, description, value, sellable, usable, effect, equippable)

    def use(self, target):
        if self.usable and self.effect is not None:
            self.effect(target)
        else:
            print(f"{self.name} cannot be used.") #debug


class Inventory(object):
    def __init__(self,name: str = "Inventory", owner: object = None, items: list[Item] = None, space: int = 10):
        self.items = items if items else []
        self.space = space
        self.name = name
        self.owner = owner
        self.selected = 0  
        self.selected_item = self.items[self.selected] if self.items else None
        self.equipped_item = None
        self.last_equiped = None
        self.equipped_item_index = None
        self.last_equiped_index = None

    def select_from_tuple(self, indexMove: tuple, gridsize: int) :
        indmove = indexMove[0] + indexMove[1] * gridsize
        self.update_equipped()
        if 0 <= self.selected + indmove < len(self.items):
            self.selected += indmove
            self.selected_item = self.items[self.selected]
        return self.selected, self.selected_item
    
    def add_item(self, item: Item) -> bool:
        if len(self.items) < self.space:
            self.items.append(item)
            return True
        return False

    def update_equipped(self):
        if self.equipped_item not in self.items:
            self.equipped_item = None
            self.equipped_item_index = None
        else:
            self.equipped_item_index = self.items.index(self.equipped_item)
        if self.last_equiped not in self.items:
            self.last_equiped = None
            self.last_equiped_index = None
        else:
            self.last_equiped_index = self.items.index(self.last_equiped)

    def remove_item(self, item: Item) -> bool:
        if item in self.items:
            self.items.remove(item)
            self.selected = min(self.selected, len(self.items) - 1)
            self.selected_item = self.items[self.selected] if self.items else None
            if item == self.equipped_item:
                self.equipped_item = None
                self.equipped_item_index = None
            if item == self.last_equiped:
                self.last_equiped = None
                self.last_equiped_index = None
            self.update_equipped()
            return True
        return False

    def is_full(self) -> bool:
        return len(self.items) >= self.space

    def expand_space(self, amount: int):
        self.space += amount

    def __len__(self):
        return len(self.items)

    def __iter__(self):
        return iter(self.items)

    def __contains__(self, item):
        return item in self.items

    def select(self, index: int):
        if 0 <= index < len(self.items):
            self.selected = index
            self.selected_item = self.items[self.selected]
        else:
            print(f"Invalid inventory index: {index}.") #debug
        return self.selected, self.selected_item

    def unequip(self):
        self.last_equiped = self.equipped_item
        self.equipped_item = None
        self.last_equiped_index = self.equipped_item_index
        self.equipped_item_index = None

    def equip(self, item: Item):
        if item in self.items and self.equipped_item != item:
            self.unequip()
            self.equipped_item = item
            self.equipped_item_index = self.items.index(item)
        else:
            print(f"{item.name} is not in the inventory.") #debug

    

class HomingProjectile(Projectile):
    def __init__(self, name: str, texture: str, x: float, y: float, speed: float, target: Character, damage: int, expire_in: float, pierce: int = 1, owner: Character = None):
        super().__init__(name, texture, x, y, speed, (0, 0), damage, expire_in, pierce, owner)
        self.target = target

    def update(self, dt: float):
        if self.active and self.target is not None:
            self.direction = self.aim(self.target)
        super().update(dt)


class Location(object):
    def __init__(self, name: str, description: str, exits: dict, items: list = None,
                 entities: list = None, scene: list = None, doors: dict = None, respawnEnemies: bool = False):
        self.name = name
        self.description = description
        self.exits = exits
        self.items = items if items else []
        self.entities = entities if entities else []
        self.scene = scene
        self.doors = doors if doors else {}
        self.respawnEnemies = respawnEnemies 

    def get_free_tiles(self) -> list:
        taken = [(int(e.x // 16), int(e.y // 16)) for e in self.entities if e.x is not None]
        free_tiles = []
        for rowindex, row in enumerate(self.scene):
            for colindex, tile in enumerate(row):
                if tile in Tile.entity_spawnable and (colindex, rowindex) not in taken:
                    free_tiles.append((colindex, rowindex))
        return free_tiles


class Shop(Location):
    def __init__(self, name: str, description: str, exits: dict, stock: list,
                 entities: list = None, scene: list = None, doors: dict = None):
        super().__init__(name, description, exits, entities=entities, scene=scene, doors=doors)
        self.stock = Inventory(name=f"{name} Stock", items=stock, space=len(stock), owner=self)

    def buy(self, player, item) -> str:
        if player.balance < item.value:
            return f"You can't afford {item.name}."
        if not player.add_to_inventory(copy(item)): # copy == infinite stock
            return "Your bag is full."
        player.balance -= item.value
        return f"You bought {item.name} for {item.value} gold."

    def sell(self, player, item) -> str:
        if not item.sellable:
            return f"You can't sell {item.name}."
        player.remove_from_inventory(item)
        player.balance += item.value // 2
        return f"You sold {item.name} for {item.value // 2} gold."

class Quest(object):
    def __init__(self, name: str, description: str, required_item: str = None,
                 required_kill: str = None, reward_gold: int = 0, reward_xp: int = 0,
                 reward_item: Item = None):
        self.name = name
        self.description = description
        self.required_item = required_item
        self.required_kill = required_kill
        self.reward_gold = reward_gold
        self.reward_xp = reward_xp
        self.reward_item = reward_item
        self.accepted = False
        self.done = False

    def is_complete(self, player) -> bool:
        if self.required_item is not None:
            if self.required_item not in [item.name for item in player.inventory]:
                return False
        if self.required_kill is not None and self.required_kill not in player.kills:
            return False
        return True


class Game(object):
    def __init__(self, player: Player, locations: dict, start: str):
        self.player = player
        self.locations = locations 
        self.start = start
        self.current = locations[start]
        self.quests = []

    def go(self, direction) -> str:
        return self.enter(self.current.exits[direction])

    def enter(self, key) -> str:
        self.current = self.locations[key]
        return f"{self.current.name}\n{self.current.description}"

    def take(self, item) -> str:
        if not self.player.add_to_inventory(item):
            return "Your bag is full."
        self.current.items.remove(item)
        return f"You picked up {item.name}."

    def use(self, item) -> str:
        self.player.use_item(item)
        return f"You used {item.name}. HP {self.player.health}/{self.player.max_health}"

    def buy(self, item) -> str:
        return self.current.buy(self.player, item)

    def sell(self, item) -> str:
        return self.current.sell(self.player, item)

    def talk(self, npc) -> str:
        text = [f'{npc.name}: "{npc.talk()}"']
        quest = npc.quest
        if quest is not None and not quest.done:
            if not quest.accepted:
                quest.accepted = True
                self.quests.append(quest)
                text.append(f"New quest: {quest.name} - {quest.description}")
            elif quest.is_complete(self.player):
                text.append(self.finish_quest(quest))
        return "\n".join(text)

    def finish_quest(self, quest) -> str:
        player = self.player
        if quest.required_item is not None:
            for item in player.inventory:
                if item.name == quest.required_item:
                    player.remove_from_inventory(item)
                    break
        player.balance += quest.reward_gold
        text = [f"Quest done: {quest.name}! +{quest.reward_gold} gold, +{quest.reward_xp} xp."]
        if quest.reward_item is not None and player.add_to_inventory(quest.reward_item):
            text.append(f"You got {quest.reward_item.name}.")
        if player.gain_xp(quest.reward_xp):
            text.append(f"Level up! You are now level {player.level}.")
        quest.done = True
        return "\n".join(text)

    def fightP2E(self, enemy) -> str:
        player = self.player
        damage, crit = enemy.get_attacked(player, player.get_weapon())
        text = [f"You hit {enemy.name} for {damage}." + (" Critical hit!" if crit else "")]
        if enemy.health <= 0:
            self.current.entities.remove(enemy)
            self.current.items += enemy.loot
            player.kills.append(enemy.name)
            player.balance += enemy.gold
            text.append(f"{enemy.name} was defeated! +{enemy.xp} xp, +{enemy.gold} gold.")
            if player.gain_xp(enemy.xp):
                text.append(f"Level up! You are now level {player.level}.")
        return "\n".join(text)

    def shootP2E(self, enemy, projectile) -> str:
        player = self.player
        weapon = player.get_weapon()
        if weapon is None:
            return "You have no weapon equipped."
        if not projectile.hit(enemy): return 
        if not projectile.owner == player: return 
        damage, crit = enemy.get_attacked(player, projectile)
        text = [f"You hit {enemy.name} for {damage}." + (" Critical hit!" if crit else "")]
        if enemy.health <= 0:
            self.current.entities.remove(enemy)
            self.current.items += enemy.loot
            player.kills.append(enemy.name)
            player.balance += enemy.gold
            text = [f"{enemy.name} was defeated! +{enemy.xp} xp, +{enemy.gold} gold."]
            if player.gain_xp(enemy.xp):
                text.append(f"Level up! You are now level {player.level}.")
        return "\n".join(text)

    def shootE2P(self, enemy, projectile) -> str:
        player = self.player
        if not projectile.hit(player): return 
        damage, crit = player.get_attacked(enemy, projectile)
        text = [f"{enemy.name} hits you for {damage}." + (" Critical hit!" if crit else "")]
        if player.health <= 0:
            player.health = player.max_health
            player.balance //= 2
            self.current = self.locations[self.start]
            text.append(f"You fainted... and woke up in {self.current.name}. You lost half your gold.")
        return "\n".join(text)

    def fightE2P(self, enemy) -> str:
        player = self.player
        text = []
        damage, crit = player.get_attacked(enemy)
        text.append(f"{enemy.name} hits you for {damage}." + (" Critical hit!" if crit else ""))
        if player.health <= 0:
            player.health = player.max_health
            player.balance //= 2
            self.current = self.locations[self.start]
            text.append(f"You fainted... and woke up in {self.current.name}. You lost half your gold.")
        return "\n".join(text)

    def open(self, container) -> str:
        player = self.player
        if container.is_empty():
            return f"The {container.name.lower()} is empty."
        found = []
        for item in list(container.inventory.items):
            if not player.add_to_inventory(item):
                break
            container.inventory.items.remove(item)
            found.append(item.name)
        if container.gold:
            player.balance += container.gold
            found.append(f"{container.gold} gold")
            container.gold = 0
        if not found:
            return "Your bag is full."
        container.opened = True
        if container.open_texture:
            container.texture = container.open_texture
        text = f"You opened the {container.name.lower()}: {', '.join(found)}."
        if container.inventory.items:
            text += " Your bag is full, the rest stays inside."
        return text
#links
Gun 
Enemy
Item
Inventory
Projectile
Player
Shop

