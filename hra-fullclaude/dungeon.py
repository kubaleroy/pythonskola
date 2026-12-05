# the Depths: a run of random floors, rooms lock until every enemy inside is dead
from random import Random
from copy import copy
from Classes import Location, Container, Gun
from resources.levels.mazes import mazeFloor, toLetters, dungeon as stone
from resources.tiles.tiles import Tile
from resources.enemies.eClasses import Slime, Bat, Mushroom, Crab, Goblin, Skeleton, Ghost, KingSlime, Imp, DarkMage, Warden
import items
from props import Crate, Barrel, Shrine, Merchant

floors = 5      # the last floor is the boss, in endless mode every 5th floor is a boss
tile = 16
spacing = 3     # corridors are 3 tiles wide
step = spacing + 1

# who lives on which floor
pools = {1: [Slime, Slime, Bat, Mushroom],
         2: [Slime, Bat, Goblin, Crab, Mushroom, Skeleton],
         3: [Goblin, Skeleton, Ghost, Imp, Bat, Crab],
         4: [Skeleton, Ghost, Imp, DarkMage, Goblin, KingSlime],
         5: [Skeleton, Ghost, Imp, DarkMage, Goblin, KingSlime, Mushroom, Crab]}   # endless
fights = ("fight", "exit", "challenge")    # rooms that lock
specialColors = {"treasure": (251, 242, 54, 255), "merchant": (95, 205, 228, 255),
                 "shrine": (215, 123, 255, 255), "challenge": (255, 150, 40, 255)}


class Room:
    def __init__(self, x0, y0, x1, y1, kind):
        self.x0, self.y0, self.x1, self.y1 = x0, y0, x1, y1
        self.kind = kind            # "start", "fight", "exit", "boss", "challenge", "treasure", "merchant", "shrine"
        self.cleared = kind == "start"
        self.seen = kind == "start"  # for the minimap
        self.waves = []             # challenge rooms: more plans after the first one
        self.active = False
        self.plan = []              # (enemy class, level) spawned when you walk in
        self.enemies = []
        self.doors = []             # tiles that get bars while the room is locked
        self.reward = None          # chest that shows up when cleared

    def area(self) -> tuple:
        return self.x0, self.y0, self.x1, self.y1

    def inside(self, x, y, margin=0) -> bool:
        return self.x0 + margin <= x <= self.x1 - margin and self.y0 + margin <= y <= self.y1 - margin

    def center(self) -> tuple:
        return (self.x0 + self.x1) // 2, (self.y0 + self.y1) // 2


class Floor(Location):
    def __init__(self, number, scene, rooms, boss=False):
        name = (f"The Warden's hall - floor {number}" if number > floors else "The Warden's hall") if boss else f"Depths - floor {number}"
        text = "The air is heavy. Something huge breathes in the dark..." if boss else \
               "Rooms lock behind you until they are clear. Find the portal down."
        super().__init__(name, text, exits={}, scene=scene)
        self.number = number
        self.rooms = rooms
        self.boss = boss
        self.portal = None          # tile of the portal once it is open
        self.seen = set()           # tiles for the minimap


def enemy_level(number, player_level, rng) -> int:
    # deeper = stronger, and it keeps up with you a bit
    return number * 2 - 1 + max(0, player_level - number * 3) // 2 + rng.randint(0, 1)


def chest_loot(number, rng) -> list:
    loot = [copy(items.potion)]
    if rng.random() < 0.3:
        loot.append(copy(items.bombs))
    if rng.random() < 0.35:
        loot.append(copy(items.big_potion))
    if rng.random() < 0.15 + number * 0.05:
        loot.append(items.make(rng.choice(["Revolver", "Shotgun", "Rifle"] + ["Blaster"] * (number >= 3))))
    if rng.random() < 0.1:
        loot.append(copy(items.elixir))
    return loot


def carve(floor, x0, y0, x1, y1):
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            floor[y][x] = True


def find_doors(floor, room):
    doors = []
    for x in range(room.x0, room.x1 + 1):
        doors += [(x, room.y0 - 1), (x, room.y1 + 1)]
    for y in range(room.y0, room.y1 + 1):
        doors += [(room.x0 - 1, y), (room.x1 + 1, y)]
    return [(x, y) for x, y in doors if 0 <= y < len(floor) and 0 <= x < len(floor[0]) and floor[y][x]]


def distances(floor, start) -> dict:
    # walking distance from start to every floor tile
    seen = {start: 0}
    queue = [start]
    for x, y in queue:
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= ny < len(floor) and 0 <= nx < len(floor[0]) and floor[ny][nx] and (nx, ny) not in seen:
                seen[(nx, ny)] = seen[(x, y)] + 1
                queue.append((nx, ny))
    return seen


def golden_chest(number, rng, x, y) -> Container:
    # treasure + challenge rooms: always a gun or bombs, more gold
    loot = chest_loot(number, rng) + [copy(items.bombs)]
    if not any(isinstance(item, Gun) for item in loot):
        loot.append(items.make(rng.choice(["Revolver", "Shotgun", "Rifle"] + ["Blaster"] * (number >= 3))))
    return Container("Golden chest", items=loot, gold=rng.randint(15, 30) * number, texture="goldChest",
                     open_texture="goldChestOpen", x=x, y=y)


def merchant_stock(number, rng) -> list:
    goods = [items.potion, items.big_potion, items.bombs, items.bombs, items.elixir,
             items.revolver, items.shotgun, items.rifle] + [items.blaster] * (number >= 3)
    stock = rng.sample(goods, 5)
    return sorted(stock, key=lambda item: item.value)


def is_boss(number) -> bool:
    return number % floors == 0


def makeFloor(number: int, seed=None, player_level: int = 1) -> Floor:
    if is_boss(number):
        return makeBossFloor(number, seed, player_level)
    rng = Random(seed)
    size = min(number, 8)   # endless floors stop growing
    cellsX, cellsY = 8 + size // 2, 6 + size // 3
    width, height = cellsX * step + 1, cellsY * step + 1
    floor = mazeFloor(width, height, spacing, complexity=0.85, rng=rng)  # higher = fewer loops, more maze

    # rooms are 2x2 maze cells (7x7 tiles), with one free cell between them
    taken = set()
    def free(cx, cy):
        return all((x, y) not in taken for x in range(cx - 1, cx + 3) for y in range(cy - 1, cy + 3))
    def take(cx, cy, kind):
        for x in range(cx, cx + 2):
            for y in range(cy, cy + 2):
                taken.add((x, y))
        x0, y0 = 1 + cx * step, 1 + cy * step
        room = Room(x0, y0, x0 + 2 * step - 2, y0 + 2 * step - 2, kind)
        carve(floor, *room.area())
        return room

    rooms = [take(0, cellsY - 2, "start")]
    spots = [(cx, cy) for cx in range(cellsX - 1) for cy in range(cellsY - 1)]
    rng.shuffle(spots)
    wanted = 3 + (number >= 2) + (number >= 4) + (number >= 6)
    for cx, cy in spots:
        if len(rooms) > wanted:
            break
        if free(cx, cy):
            rooms.append(take(cx, cy, "fight"))

    # the room farthest away holds the portal
    start = rooms[0].center()
    far = distances(floor, start)
    exit_room = max(rooms[1:], key=lambda room: far.get(room.center(), 0))
    exit_room.kind = "exit"

    # some fight rooms become special rooms, at least one normal fight stays
    others = [room for room in rooms if room.kind == "fight"]
    rng.shuffle(others)
    for kind, chance in (("treasure", 0.45), ("shrine", 0.4), ("merchant", 0.35 + 0.15 * (number >= 2)), ("challenge", 0.45)):
        if len(others) > 1 and rng.random() < chance:
            room = others.pop()
            room.kind = kind
            room.cleared = kind != "challenge"

    scene = [list(row) for row in toLetters(floor, stone, rng)]
    scene[start[1]][start[0]] = Tile.PLAYER_START_DUNGEON
    level = enemy_level(number, player_level, rng)
    pool = pools[min(number, max(pools))]
    props = []
    for room in rooms:
        room.doors = find_doors(floor, room)
        cx, cy = room.center()
        if room.kind == "start":
            continue
        if room.kind in ("treasure", "shrine", "merchant"):
            thing = {"treasure": lambda: golden_chest(number, rng, cx * tile, cy * tile),
                     "shrine": lambda: Shrine(cx * tile, cy * tile),
                     "merchant": lambda: Merchant(merchant_stock(number, rng), cx * tile, cy * tile)}[room.kind]()
            props.append(thing)
        else:
            count = 2 + min(number, 6) + (2 if room.kind == "exit" else 0) + rng.randint(0, 1)
            room.plan = [(rng.choice(pool), level + rng.randint(0, 1)) for _ in range(count)]
            if room.kind == "exit" and number >= 2:
                room.plan[0] = (KingSlime if number == 2 else DarkMage, level + 2)  # a tough one guards the way down
            if room.kind == "fight":
                room.reward = Container("Chest", items=chest_loot(number, rng), gold=rng.randint(5, 15) * number,
                                        texture="chest", open_texture="chestOpen")
            if room.kind == "challenge":   # 3 waves, a golden chest at the end
                room.waves = [[(rng.choice(pool), level + rng.randint(0, 1)) for _ in range(count - 1)] for _ in range(2)]
                room.reward = golden_chest(number, rng, 0, 0)
        # crates and barrels along the walls (never on a door, never in the middle)
        edge = [(x, y) for x in range(room.x0, room.x1 + 1) for y in range(room.y0, room.y1 + 1)
                if (x in (room.x0, room.x1) or y in (room.y0, room.y1)) and abs(x - cx) + abs(y - cy) > 2]
        edge = [(x, y) for x, y in edge if not any(abs(x - dx) + abs(y - dy) <= 1 for dx, dy in room.doors)]
        for x, y in rng.sample(edge, min(len(edge), rng.randint(1, 3))):
            props.append(Barrel(x * tile, y * tile) if number >= 2 and rng.random() < 0.35 else Crate(x * tile, y * tile))
        # pillars in the corners, there is still room to walk around them
        if rng.random() < 0.6:
            for x, y in ((room.x0 + 1, room.y0 + 1), (room.x1 - 1, room.y0 + 1), (room.x0 + 1, room.y1 - 1), (room.x1 - 1, room.y1 - 1)):
                scene[y][x] = Tile.PILLAR

    # spikes in the corridors
    corridor = [(x, y) for y in range(height) for x in range(width)
                if floor[y][x] and not any(room.inside(x, y, -1) for room in rooms)]
    for x, y in rng.sample(corridor, min(len(corridor), (number - 1) * 4)):
        scene[y][x] = Tile.SPIKES_UP

    result = Floor(number, ["".join(row) for row in scene], rooms)
    result.entities += props
    # a few enemies wander the corridors
    away = [(x, y) for x, y in result.get_free_tiles()
            if far.get((x, y), 0) > 10 and not any(room.inside(x, y, -1) for room in rooms)]
    for x, y in rng.sample(away, min(len(away), min(number, 6) + 1)):
        enemy = rng.choice(pool)(level=level - 1, x=x * tile, y=y * tile)
        result.entities.append(enemy)
    return result


def makeBossFloor(number, seed=None, player_level=1) -> Floor:
    rng = Random(seed)
    width, height = 21, 21
    floor = [[False] * width for _ in range(height)]
    carve(floor, 2, 3, width - 3, 14)              # the hall
    carve(floor, width // 2 - 1, 15, width // 2 + 1, height - 2)  # corridor from the bottom
    hall = Room(2, 3, width - 3, 14, "boss")
    hall.doors = find_doors(floor, hall)
    hall.plan = [(Warden, max(10, player_level + 2) + (number // floors - 1) * 6)]   # stronger every time in endless
    scene = [list(row) for row in toLetters(floor, stone, rng)]
    for x, y in ((5, 6), (width - 6, 6), (5, 11), (width - 6, 11)):
        scene[y][x] = Tile.PILLAR
    for y in range(7, 11):
        for x in range(width // 2 - 2, width // 2 + 3):
            if abs(x - width // 2) + abs(y - 8.5) < 3.5:
                scene[y][x] = Tile.RUNE
    scene[height - 3][width // 2] = Tile.PLAYER_START_DUNGEON
    start = Room(width // 2 - 1, 16, width // 2 + 1, height - 2, "start")
    return Floor(number, ["".join(row) for row in scene], [start, hall], boss=True)
