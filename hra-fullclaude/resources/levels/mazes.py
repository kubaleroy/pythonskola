
from random import Random
from resources.tiles.tiles import Tile

dungeon = {
    "floor": Tile.DUNGEON_FLOOR * 4 + Tile.DUNGEON_FLOOR2,
    "face": Tile.BRICK_WALL * 6 + Tile.TORCH,
    "top": Tile.WALL_TOP,
    "fill": Tile.WALL_FILL,
    "start": Tile.PLAYER_START_DUNGEON,
}
forest = {
    "floor": Tile.GRASS * 4 + Tile.GRASS2 + Tile.FLOWERS1,
    "face": Tile.PINE, "top": Tile.PINE, "fill": Tile.PINE,
    "start": Tile.PLAYER_START_GRASS,
}


def mazeFloor(width: int, height: int, spacing: int = 1, complexity: float = 0.5, rng: Random = None) -> list:
    # floor[y][x] = True where you can walk, cells are spacing x spacing big
    rng = rng or Random()
    step = spacing + 1
    floor = [[False] * width for _ in range(height)]

    def inside(x, y):
        return 0 < x < width - 1 and 0 < y < height - 1

    def is_room(x, y):
        return (x - 1) % step == 0 and (y - 1) % step == 0 and inside(x, y) and inside(x + spacing - 1, y + spacing - 1)

    def carve(x, y, w=spacing, h=spacing):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                floor[yy][xx] = True

    def walk(x, y):
        carve(x, y)
        directions = [(1, 0), (-1, 0), (0, 1), (0, -1)]
        rng.shuffle(directions)
        for dx, dy in directions:
            x2, y2 = x + dx * step, y + dy * step
            if is_room(x2, y2) and not floor[y2][x2]:
                if dx == 1: carve(x + spacing, y, 1, spacing)
                if dx == -1: carve(x - 1, y, 1, spacing)
                if dy == 1: carve(x, y + spacing, spacing, 1)
                if dy == -1: carve(x, y - 1, spacing, 1)
                walk(x2, y2)

    def add_loops():
        chance = (1 - complexity) * 0.3
        for y in range(1, height - 1):
            for x in range(1, width - 1):
                between_sideways = (x - 1) % step == spacing and (y - 1) % step < spacing
                between_updown = (y - 1) % step == spacing and (x - 1) % step < spacing
                if floor[y][x] or not (between_sideways or between_updown):
                    continue
                if between_sideways and floor[y][x - 1] and floor[y][x + 1] and rng.random() < chance:
                    floor[y][x] = True
                if between_updown and floor[y - 1][x] and floor[y + 1][x] and rng.random() < chance:
                    floor[y][x] = True

    walk(1, 1)
    add_loops()
    return floor


def toLetters(floor: list, materials: dict = None, rng: Random = None) -> list:
    # walls get a brick face when floor is right below them
    materials = dungeon if materials is None else materials
    rng = rng or Random()
    height, width = len(floor), len(floor[0])

    def letter(x, y):
        if floor[y][x]:
            return rng.choice(materials["floor"])
        if y + 1 < height and floor[y + 1][x]:
            return rng.choice(materials["face"])
        if y + 2 < height and floor[y + 2][x]:
            return rng.choice(materials["top"])
        return rng.choice(materials["fill"])

    return ["".join(letter(x, y) for x in range(width)) for y in range(height)]


def getMaze(width: int, height: int, enter: tuple, exit_: tuple, spacing: int = 1,
            complexity: float = 0.5, materials: dict = None, seed=None) -> list[str]:
    materials = dungeon if materials is None else materials
    rng = Random(seed)
    step = spacing + 1
    floor = mazeFloor(width, height, spacing, complexity, rng)

    def carve(x, y, w, h):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                floor[yy][xx] = True

    def closest_room(v, size):
        starts = range(1, size - spacing, step)
        return min(starts, key=lambda start: abs(start - v))

    def open_edge(x, y):
        if y == 0 or y == height - 1:
            x, dx, dy, w, h = closest_room(x, width), 0, (1 if y == 0 else -1), spacing, 1
        elif x == 0 or x == width - 1:
            y, dx, dy, w, h = closest_room(y, height), (1 if x == 0 else -1), 0, 1, spacing
        else:
            raise ValueError(f"maze opening {(x, y)} is not on the edge of a {width}x{height} map")
        ox, oy = x, y
        while not floor[y][x]:
            carve(x, y, w, h)
            x, y = x + dx, y + dy
        return ox, oy

    start = open_edge(*enter)
    open_edge(*exit_)
    rows = [list(row) for row in toLetters(floor, materials, rng)]
    rows[start[1]][start[0]] = materials["start"]
    return ["".join(row) for row in rows]
