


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
    """returns (damage, was_crit)"""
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
    """texture = picture name from gbTiles.txt ("slime" -> animation frames slime1, slime2)
    x, y = where it stands on the map in spots (map pixels, 16 per tile), top-left corner of its picture
           x goes left to right, y top to bottom - the same for the player and everyone else
           None = not on the map (yet)"""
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
        self.inventory = inventory
        self.conversations = conversations
        self.killable = killable
        self.health = health
        self.attack = attack
        self.defense = defense
        self.max_health = max_health
        self.level = level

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
        if item in self.inventory and item.usable:
            item.effect(self)
            self.inventory.remove(item)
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
        self.inventory_space = inventory_space
        self.balance = balance
        self.max_health = max_health
        self.xp = 0
        self.kills = [] # names of killed enemies, for quests
        self.maxAgroLevel = maxAgroLevel

    def expand_inventory(self, amount):
        self.inventory_space += amount

    def gain_xp(self, amount) -> bool:
        """adds xp, returns True if the player leveled up"""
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
        weapons = [item for item in self.inventory if isinstance(item, Weapon)]
        if not weapons:
            return None
        return max(weapons, key=lambda weapon: weapon.damage)

    def add_to_inventory(self, item):
        if len(self.inventory) < self.inventory_space:
            self.inventory.append(item)
            return True
        else:
            return False

    def remove_from_inventory(self, item):
        if item in self.inventory:
            self.inventory.remove(item)
            return True
        else:
            return False

    def build_Aggro_level(self, grid: list, enemies_Arouond: list) -> list:
        """returns agro map agro[x][y] (tiles) for the place's grid[x][y] and where the player stands (self.x, self.y),
        more enemies on player -> less aggro spread (logika jako potencialy)"""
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
            player_pos = (int((self.x + 8) // 16), int((self.y + 13) // 16)) # middle of the feet -> tile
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
        

class Enemy(Character):
    def __init__(self, name: str, health: int, attack: int, defense: int, level: int = 1,
                 xp: int = 0, gold: int = 0, loot: list = None, texture: str = None, x: float = None, y: float = None,
                 agro: bool = True, agro_range: int = 5, speed: float = 60, CD: float = 10, attack_range: float = 1):
        super().__init__(name, inventory=[], conversations=[], killable=True, health=health,
                         attack=attack, defense=defense, max_health=health, level=level,
                         texture=texture, x=x, y=y)
        self.xp = xp        # xp the player gets for killing it
        self.gold = gold
        self.loot = loot if loot else [] # items it drops
        self.agro = agro
        self.agro_range = agro_range
        self.speed = speed  # spots per second, like the player's speed (84)
        self.cd = CD        # cooldown for attacks, seconds between two hits
        self.cd_counter = 0 # seconds it's been close enough to hit you (its own, not shared with other enemies)
        self.attack_range = attack_range # in tiles: hits you when it's this close, 1 = touching you

    def move(self, dx: float, dy: float):
        """step dx, dy spots - main.py checks for walls and other entities before it calls this"""
        self.x += dx
        self.y += dy

class NPC(Character):
    def __init__(self, name: str, conversations: list, quest=None, texture: str = None, x: float = None, y: float = None):
        super().__init__(name, inventory=[], conversations=conversations, killable=False,
                         health=1, attack=0, defense=1, texture=texture, x=x, y=y)
        self.quest = quest
        self.talk_count = 0

    def talk(self) -> str:
        """next line of the conversation, starts over at the end"""
        line = self.conversations[self.talk_count % len(self.conversations)]
        self.talk_count += 1
        return line

class BlockEntity(Entity):
    """a block with its own data (minecraft: chest, furnace, sign) - you can't walk through it"""

class Container(BlockEntity):
    """chest, barrel, crate... holds items and gold, open it to take them out"""
    def __init__(self, name: str, items: list = None, gold: int = 0, texture: str = "chest",
                 x: float = None, y: float = None, open_texture: str = None):
        super().__init__(name, texture, x, y)
        self.items = items if items else []
        self.gold = gold
        self.open_texture = open_texture # picture after opening (chest -> chestOpen), None = stays the same
        self.opened = False

    def is_empty(self) -> bool:
        return not self.items and not self.gold



class Item(object):
    def __init__(self, name: str, description: str, value: int, sellable: bool = True, 
                 usable: bool = False, effect: callable = None):
        self.name = name
        self.description = description
        self.value = value    
        self.sellable = sellable
        self.usable = usable
        self.effect = effect



class Weapon(Item):
    def __init__(self, name: str, description: str, value: int, damage: int, 
                 sellable: bool = True, usable: bool = False, effect: callable = None, durability: int = 100):
        super().__init__(name, description, value, sellable, usable, effect)
        self.damage = damage
        self.durability = durability

class LongRangeWeapon(Weapon):
    def __init__(self, name: str, description: str, value: int, damage: int, range: int,
                 sellable: bool = True, usable: bool = False, effect: callable = None, durability: int = 100):
        super().__init__(name, description, value, damage, sellable, usable, effect, durability)
        self.range = range

class Potion(Item):
    def __init__(self, name: str, description: str, value: int,
                 sellable: bool = True, usable: bool = True, effect: callable = None):
        super().__init__(name, description, value, sellable, usable, effect)

    def use(self, target):
        if self.usable and self.effect is not None:
            self.effect(target)
        else:
            print(f"{self.name} cannot be used.") #debug



class Location(object):
    def __init__(self, name: str, description: str, exits: dict, items: list = None,
                 entities: list = None, scene: list = None, doors: dict = None, respawnEnemies: bool = False):
        self.name = name
        self.description = description
        self.exits = exits                  # direction -> key of a place, you leave by walking off that edge
        self.items = items if items else [] # items lying on the ground
        self.entities = entities if entities else [] # NPCs, enemies, chests... standing on the map
        self.scene = scene
        self.doors = doors if doors else {} # (x, y) of a door tile (in tiles, like the scene) -> key of a place
        self.respawnEnemies = respawnEnemies 


class Shop(Location):
    def __init__(self, name: str, description: str, exits: dict, stock: list,
                 entities: list = None, scene: list = None, doors: dict = None):
        super().__init__(name, description, exits, entities=entities, scene=scene, doors=doors)
        self.stock = stock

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
    """the whole game state - every action returns text for the UI to show"""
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
        return "\n".join(text) # also when it survives - without this E returned None and crashed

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
        """take everything out of a chest / barrel - what doesn't fit in the bag stays inside"""
        player = self.player
        if container.is_empty():
            return f"The {container.name.lower()} is empty."
        found = []
        for item in list(container.items): # list() = a copy, because we remove from the real one
            if not player.add_to_inventory(item):
                break
            container.items.remove(item)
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
        if container.items:
            text += " Your bag is full, the rest stays inside."
        return text

    def bag(self) -> str:
        items = ", ".join(item.name for item in self.player.inventory) or "empty"
        text = [f"Bag ({len(self.player.inventory)}/{self.player.inventory_space}): {items}"]
        for quest in self.quests:
            text.append(f"Quest: {quest.name} - " + ("done" if quest.done else quest.description))
        return "\n".join(text)

