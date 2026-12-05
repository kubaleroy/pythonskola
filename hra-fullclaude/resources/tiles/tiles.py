from PIL import Image
from random import randint
import os


tilesdir = os.path.dirname(__file__)
res = [416,275]
#tiled 3x2
"""
416 = 2xgap + 3xtile
275 = gap + 2x tile
tile = 134
+- adjustments
"""

tile = 128
gap = res[1]-2*tile-3
vgap = gap+3
tiles = []
with Image.open(os.path.join(tilesdir, "tiles.jpg")) as im:
    for i in range(0,6):
        if i ==1:pass # more variety
        if i == 3:pass# more variety
        tiles.append(im.crop([(tile+gap)*(i%3),(tile+vgap)*(i%2),(tile+gap)*(i%3)+tile,(tile+vgap)*(i%2)+tile]))
    im.close()

gbTile = 16
gbScale = 8
gbTiles = {}
with open(os.path.join(tilesdir, "gbTiles.txt")) as f:
    gbNames = f.read().split()
with Image.open(os.path.join(tilesdir, "gbTiles.png")) as im:
    gbCols = im.width // gbTile
    for i, name in enumerate(gbNames):
        if name == "-": continue
        x, y = (i % gbCols) * gbTile, (i // gbCols) * gbTile
        gbTiles[name] = im.crop([x, y, x+gbTile, y+gbTile])

def getTile(name: str, scale: int = gbScale) -> Image:
    return gbTiles[name].resize((gbTile*scale, gbTile*scale), Image.NEAREST)

def getRandomFloorTile(material: str) -> Image:
    if material == "stone":
        return tiles[randint(0,5)].rotate(90*randint(0,3))
    if material == "grass":
        return getTile(["grass", "grass", "grass2", "flowers1"][randint(0,3)])

def getFrameNames(name: str) -> list:
    names = []
    while f"{name}{len(names) + 1}" in gbTiles:
        names.append(f"{name}{len(names) + 1}")
    return names if names else [name]

def getFrames(name: str, scale: int = gbScale) -> list:
    return [getTile(frame, scale) for frame in getFrameNames(name)]

gbLegend = {
    ",": "grass", ";": "grass2", "*": "flowers1", "w": "tallGrass", "=": "path", "s": "sand",
    "T": "tree", "P": "pine", "R": "rock", "S": "sign", "F": "fence", "L": "ledge", "~": "water1",
    "^": "roof", "e": "roofEdge", "|": "wall", "o": "window", "D": "door", "#": "floorWood", "v": "stairs",
    "7": "shoreTopLeft", "8": "shoreTop", "9": "shoreTopRight", "4": "shoreLeft", "6": "shoreRight",
    "1": "shoreBottomLeft", "2": "shoreBottom", "3": "shoreBottomRight",
    "@": "grass", "&": "floorWood", "%": "dungeonFloor",
    ".": "dungeonFloor", ":": "dungeonFloor2", "B": "brickWall", "W": "wallTop", "V": "wallFill", "!": "torch1",
    "x": "spikesUp", "c": ["dungeonFloor", "crate"], "b": ["dungeonFloor", "barrel"],
    "C": ["dungeonFloor", "chest"], "O": ["dungeonFloor", "portal1"],
    "H": "bars", "I": "pillar", "u": "runeFloor",
}
gbSolid = "TPRSF~^e|o12346789BWV!cbCHI"

#helper class for imports
class Tile:
    tiles = gbTiles
    legend = gbLegend
    solid = gbSolid
    GRASS = ","
    GRASS2 = ";"
    FLOWERS1 = "*"
    TALL_GRASS = "w"
    PATH = "="
    SAND = "s"
    TREE = "T"
    PINE = "P"
    ROCK = "R"
    SIGN = "S"
    FENCE = "F"
    LEDGE = "L"
    WATER = "~"
    ROOF = "^"
    ROOF_EDGE = "e"
    WALL = "|"
    WINDOW = "o"
    DOOR = "D"
    FLOOR_WOOD = "#"
    STAIRS = "v"
    SHORE_TOP_LEFT = "7"
    SHORE_TOP = "8"
    SHORE_TOP_RIGHT = "9"
    SHORE_LEFT = "4"
    SHORE_RIGHT = "6"
    SHORE_BOTTOM_LEFT = "1"
    SHORE_BOTTOM = "2"
    SHORE_BOTTOM_RIGHT = "3"
    PLAYER_START_GRASS = "@"
    PLAYER_START_WOOD = "&"
    PLAYER_START_DUNGEON = "%"
    DUNGEON_FLOOR = "."
    DUNGEON_FLOOR2 = ":"
    BRICK_WALL = "B"
    WALL_TOP = "W"
    WALL_FILL = "V"
    TORCH = "!"
    SPIKES_UP = "x"
    CRATE = "c"
    BARREL = "b"
    CHEST = "C"
    PORTAL = "O"
    BARS = "H"
    PILLAR = "I"
    RUNE = "u"
    DUNGEON_TEXTURES = [DUNGEON_FLOOR, DUNGEON_FLOOR2, BRICK_WALL, WALL_TOP, WALL_FILL, TORCH, SPIKES_UP, CRATE, BARREL, CHEST, PORTAL]
    FORREST_TEXTURES = [GRASS, GRASS2, FLOWERS1, TALL_GRASS, PATH, SAND, TREE, PINE, ROCK]
    HOUSE_TEXTURES = [FENCE, ROOF, ROOF_EDGE, WALL, WINDOW, DOOR, FLOOR_WOOD, STAIRS]
    LAKE_TEXTURES = [WATER, SHORE_TOP_LEFT, SHORE_TOP, SHORE_TOP_RIGHT, SHORE_LEFT, SHORE_RIGHT, SHORE_BOTTOM_LEFT, SHORE_BOTTOM, SHORE_BOTTOM_RIGHT]
    entity_spawnable = GRASS + GRASS2 + FLOWERS1 + TALL_GRASS + PATH + SAND + FLOOR_WOOD + DUNGEON_FLOOR + DUNGEON_FLOOR2 + RUNE

def getGrid(rows: list) -> list:
    return [[row[x] for row in rows] for x in range(len(rows[0]))]

def getScene(rows: list, scale: int = 1) -> Image:
    size = gbTile * scale
    scene = Image.new("RGBA", (len(rows[0]) * size, len(rows) * size))
    cache = {}  # big dungeon floors reuse the same few tiles
    for y, row in enumerate(rows):
        for x, char in enumerate(row):
            if char not in cache:
                layers = gbLegend[char]
                if isinstance(layers, str):
                    layers = [layers]
                picture = Image.new("RGBA", (size, size))
                for name in layers:
                    picture.alpha_composite(getTile(name, scale))
                cache[char] = picture
            scene.alpha_composite(cache[char], (x * size, y * size))
    return scene