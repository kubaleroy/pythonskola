# Generator for gbTiles.png - 16x16 pixel tiles in the style of the old handheld RPGs
#
# Every tile is drawn as text, 1 character = 1 pixel:
#   .  lightest     +  light     o  dark     #  darkest (outlines)     _  transparent
#
# A tile is a list of layers drawn on top of each other, and every layer has its own colors:
#   "tree": [(grass, "grass"), (treeTop, "leaves"), (treeTrunk, "wood")]
# so the same 4 characters are green in the leaves and brown in the trunk.
#
# Run:  python makeGbTiles.py
#   -> gbTiles.png  (the tilesheet, 16x16 px per tile, no gaps)
#   -> gbTiles.txt  (tile names, laid out in the same grid as the png, "-" = empty spot)
#
# You can also draw new tiles straight into gbTiles.png in any pixel editor (Aseprite, Piskel, ...)
# and just add the name to gbTiles.txt - but running this script again overwrites both files.

from PIL import Image
import math
import os

tilesdir = os.path.dirname(__file__)
tile = 16
cols = 8
shades = ".+o#" # position in a color list below: . = [0], + = [1], o = [2], # = [3]

classic = False # True = everything in the 4 greens of the original gameboy

# 4 colors per material - mostly picked from forestTiles.png and wTiles.png
colors = {
    "gameboy":    ["#e0f8d0", "#88c070", "#346856", "#081820"],
    "grass":      ["#8ab45a", "#a8cc70", "#64903f", "#2a4a1e"], # . = the ground, + o = tufts and shadows
    "tallGrass":  ["#c0e080", "#8ab45a", "#4f8a3a", "#1e3a1a"],
    "leaves":     ["#08c57f", "#029c76", "#007360", "#084242"],
    "wood":       ["#a8724e", "#84543a", "#67412c", "#3a251a"],
    "sign":       ["#c8744e", "#9c4e34", "#703420", "#3c1a10"],
    "dirt":       ["#9a7a58", "#74502f", "#5a3c20", "#3a251a"],
    "sand":       ["#ecd8a4", "#ccb07c", "#a0845c", "#5c4830"],
    "water":      ["#c0e8f0", "#4890d0", "#2c64a8", "#1c3a68"],
    "stone":      ["#b0b0ac", "#878785", "#575755", "#2a2928"],
    "roof":       ["#a0b4d8", "#7a90b8", "#56688e", "#262a40"],
    "wall":       ["#f4ead2", "#d8c4a0", "#a08868", "#4a3a2c"],
    "glass":      ["#d8f4f4", "#77b2b5", "#538284", "#233d3f"],
    "floor":      ["#e0b07a", "#c08a58", "#8a5a34", "#4a2e18"],
    "redFlower":  ["#f0c840", "#f0c840", "#c83232", "#5a1414"], # + = middle, o = petals
    "blueFlower": ["#f0c840", "#f0c840", "#2c5cb0", "#142850"],
    "player":     ["#f8d8b0", "#d84848", "#5a3828", "#1e1418"], # skin, shirt, hair + pants, outline
    "elder":      ["#f0d0b0", "#6a4ab0", "#d8d8e0", "#1e1418"], # same sprite as the player, other colors
    # enemies
    "slime":      ["#c8f0a8", "#78d060", "#3a9a40", "#143818"],
    "bat":        ["#e0c8f8", "#8a64b8", "#563888", "#1c1030"],
    "bone":       ["#f8f4e8", "#d4ccb8", "#948c7c", "#2a2624"],
    "ghost":      ["#ffffff", "#d8e8f8", "#98b0d8", "#2c3450"],
    "goblin":     ["#c8e878", "#88c048", "#55882c", "#1c3010"],
    "crab":       ["#f8a888", "#e05038", "#a02c20", "#3c0c08"],
    "redCap":     ["#fff0e8", "#e04838", "#a02820", "#3c0c08"], # . = white spots
    # dungeon
    "dungeonFloor": ["#7c8494", "#626a7a", "#454b58", "#24272f"],
    "brick":      ["#6a7ea4", "#536484", "#3c4a66", "#1a1e2c"],
    "wallTop":    ["#4a5670", "#363f54", "#262d3c", "#12141c"],
    "fire":       ["#fff8c0", "#f8c040", "#e86020", "#7a1808"],
    "magic":      ["#f4d8ff", "#c080f8", "#7a3cc0", "#2a1050"],
    # items and effects
    "gold":       ["#fff4b0", "#f0c840", "#b8801c", "#4a3010"],
    "metal":      ["#f0f4fa", "#b0b8c8", "#6c7488", "#262a36"],
    "red":        ["#ff9a9a", "#e03040", "#a01828", "#400810"],
    "blue":       ["#a8e0ff", "#3c8ce0", "#2050a8", "#0c1c48"],
    "smoke":      ["#ffffff", "#dcdce4", "#a4a4b4", "#5c5c6c"],
    "effect":     ["#ffffff", "#fff4a0", "#f8c040", "#a05010"],
}
uiPalette = ["#f4ead2", "#c8b08a", "#007360", "#1e2622"] # window colors for main.py
if classic:
    uiPalette = colors["gameboy"]


# ---------------------------------------------------------------- helpers
def stamp(x, y, small):
    """transparent tile with a small drawing put at x, y"""
    grid = [["_"] * tile for _ in range(tile)]
    for dy, row in enumerate(small):
        for dx, char in enumerate(row):
            grid[y + dy][x + dx] = char
    return ["".join(row) for row in grid]


def shift(art, dx):
    """move a tile dx pixels to the right (wraps around) - used for animation frames"""
    return [row[-dx:] + row[:-dx] for row in art]


def bob(art, dy=1):
    """move a sprite dy pixels down - for "breathing" / floating animation frames"""
    return ["_" * tile] * dy + art[:tile - dy]


def legs(art, rows):
    """same sprite with the bottom rows (the legs) replaced - for walking frames"""
    return art[:tile - len(rows)] + rows


def outline(mask):
    """X = a filled shape -> filled with +, light . on its top/left edge, # outline around it"""
    def filled(x, y):
        return 0 <= x < tile and 0 <= y < tile and mask[y][x] == "X"
    rows = []
    for y in range(tile):
        row = ""
        for x in range(tile):
            if filled(x, y):
                row += "+" if filled(x - 1, y) and filled(x, y - 1) else "."
            elif any(filled(x + dx, y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                row += "#"
            else:
                row += "_"
        rows.append(row)
    return rows


# ---------------------------------------------------------------- ground
grass = [
    "................",
    "................",
    "...+.+..........",
    "....o...........",
    "................",
    "...........+.+..",
    "............o...",
    "................",
    "................",
    "......+.+.......",
    ".......o........",
    "................",
    "..+.+...........",
    "...o........+.+.",
    ".............o..",
    "................",
]
grass2 = [
    "................",
    ".......+.+......",
    "........o.......",
    "................",
    "..+.+...........",
    "...o............",
    "................",
    "...........+.+..",
    "............o...",
    "................",
    "................",
    "....+.+.........",
    ".....o......+.+.",
    ".............o..",
    "................",
    "................",
]
flowerGround = [
    "................",
    "................",
    "................",
    "................",
    "................",
    "................",
    "..........+.+...",
    "...........o....",
    "................",
    "................",
    "................",
    "................",
    "................",
    "................",
    "..+.+...........",
    "...o............",
]
# 2 frames, swap them every ~0.5s and the flowers "twinkle"
flowerA = ["_o_",
           "o+o",
           "_o_"]
flowerB = ["o_o",
           "_+_",
           "o_o"]
tallGrass = [
    "+++#+++++++#++++",
    "++#o#+#+++#o#+#+",
    "+#o.##o#+#o.##o#",
    "+#o.o#.o##o.o#.o",
    "#oo.oo.oo#.oo.oo",
    "#ooooooooo#ooooo",
    "+#######+#######",
    "++++++++++++++++",
    "+++++++#+++++++#",
    "+#+++#o#+#+++#o#",
    "#o#+#o.##o#+#o.#",
    "o.o##o.o#.o##o.o",
    "o.oo#.oo.oo#.oo.",
    "ooooo#ooooooo#oo",
    "#+#######+######",
    "++++++++++++++++",
]
path = [
    "++++++++++++++++",
    "++++++++++o+++++",
    "+++.++++++++++++",
    "++++++++++++++++",
    "++++++++++++.+++",
    "+o++++++++++++++",
    "++++++++o+++++++",
    "++++.+++++++++++",
    "++++++++++++++++",
    "++++++++++++++o+",
    "+++++++.++++++++",
    "++o+++++++++++++",
    "++++++++++++++++",
    "+++++++++o++.+++",
    "+.++++++++++++++",
    "++++++++++++++++",
]
sand = [
    "................",
    "..+.......+.....",
    "................",
    "......+.......+.",
    "................",
    "..+.......+.....",
    "................",
    "......+.......+.",
    "................",
    "..+.......+.....",
    "................",
    "......+.......+.",
    "................",
    "..+.......+.....",
    "................",
    "......+.......+.",
]
# one-way ledge, you can jump down over it but not climb up
ledge = [
    "________________",
    "________________",
    "________________",
    "________________",
    "________________",
    "________________",
    "________________",
    "++++++++++++++++",
    "################",
    "o+oo+ooo+oo+ooo+",
    "oooooooooooooooo",
    "################",
    "________________",
    "________________",
    "________________",
    "________________",
]

# ---------------------------------------------------------------- objects (drawn on top of grass)
treeTop = [
    "_____######_____",
    "___##++.+++##___",
    "__#++.++++o++#__",
    "_#+.+++++oo+++#_",
    "_#++++oo++++oo#_",
    "#++oo+++++o+oo+#",
    "#+o++++oo+++ooo#",
    "#++++oo+++oo+oo#",
    "#+o+oo++oooo+oo#",
    "_#oo++oooo+ooo#_",
    "_#o+oooo+ooooo#_",
    "__##oooooooo##__",
    "____###__###____",
    "________________",
    "________________",
    "________________",
]
treeTrunk = ["________________"] * 12 + [
    "_______oo_______",
    "______#+o#______",
    "______#+o#______",
    "______####______",
]
treeShadow = stamp(4, 14, ["_o____o_",
                           "oo____oo"])
pineTop = [
    "_______##_______",
    "______#.+#______",
    "_____#.++o#_____",
    "____#.+++oo#____",
    "____#oooooo#____",
    "___#..+++++o#___",
    "___#.++++ooo#___",
    "__#.++++++ooo#__",
    "__#oooooooooo#__",
    "_#..+++++++ooo#_",
    "_#.++++++++ooo#_",
    "_#oo++++++oooo#_",
    "__############__",
    "________________",
    "________________",
    "________________",
]
pineTrunk = ["________________"] * 13 + [
    "______#+o#______",
    "______#+o#______",
    "______####______",
]
pineShadow = stamp(3, 14, ["_oo____oo_",
                           "ooo____ooo"])
rock = [
    "________________",
    "________________",
    "______#####_____",
    "____##..+++##___",
    "___#..+++++++#__",
    "__#.++++#+++++#_",
    "__#.+++++#+++o#_",
    "__#++++++#++oo#_",
    "__#+++++#+++oo#_",
    "__#o++++++++oo#_",
    "__#oo++++++ooo#_",
    "___#ooooooooo#__",
    "____#########___",
    "________________",
    "________________",
    "________________",
]
rockShadow = stamp(4, 13, ["ooooooooo"])
sign = [
    "________________",
    "________________",
    "__############__",
    "__#++++++++++#__",
    "__#+oooooooo+#__",
    "__#++++++++++#__",
    "__#+ooooo++++#__",
    "__#++++++++++#__",
    "__############__",
    "______#+o#______",
    "______#+o#______",
    "______#+o#______",
    "______#+o#______",
    "______####______",
    "________________",
    "________________",
]
signShadow = stamp(5, 13, ["o____o"])
fence = [
    "________________",
    "________________",
    "___##______##___",
    "__#+o#____#+o#__",
    "__#+o#____#+o#__",
    "###+o######+o###",
    "++#+o#++++#+o#++",
    "oo#+o#oooo#+o#oo",
    "###+o######+o###",
    "__#+o#____#+o#__",
    "###+o######+o###",
    "++#+o#++++#+o#++",
    "oo#+o#oooo#+o#oo",
    "###+o######+o###",
    "__#+o#____#+o#__",
    "___##______##___",
]
fenceShadow = stamp(2, 15, ["o__o____o__o"])

# ---------------------------------------------------------------- water
water = [
    "++++++++++++++++",
    "+..+++++++++++++",
    ".++.++++++..++++",
    "+++++++++.++.+++",
    "++++++++++++++++",
    "++++++++++++++++",
    "+++++..+++++++++",
    "++++.++.++++++..",
    "+++++++++++++.++",
    "++++++++++++++++",
    "+..+++++++++++++",
    ".++.++++++..++++",
    "+++++++++.++.+++",
    "++++++++++++++++",
    "++++++++++++++++",
    "++++++++++++++++",
]


def shore(sides, inner=False):
    """water tile with land on the given sides: t=top b=bottom l=left r=right.
    inner=True -> only a small corner of land (for the inside corners of a lake)."""
    waterLayer, landLayer = [], []
    for y in range(tile):
        waterRow, landRow = "", ""
        for x in range(tile):
            d = {"t": y, "b": tile - 1 - y, "l": x, "r": tile - 1 - x}
            dist = [d[s] for s in sides]
            d = max(dist) if inner else min(dist)
            waterRow += "." if d == 5 else water[y][x] # light foam along the shore
            if d < 4:
                landRow += grass[y][x]
            elif d == 4:
                landRow += "#"
            else:
                landRow += "_"
        waterLayer.append(waterRow)
        landLayer.append(landRow)
    return [(waterLayer, "water"), (landLayer, "grass")]


# ---------------------------------------------------------------- house
roof = [
    "+++#+++#+++#+++#",
    "ooo#ooo#ooo#ooo#",
    "ooo#ooo#ooo#ooo#",
    "################",
    "+#+++#+++#+++#++",
    "o#ooo#ooo#ooo#oo",
    "o#ooo#ooo#ooo#oo",
    "################",
    "+++#+++#+++#+++#",
    "ooo#ooo#ooo#ooo#",
    "ooo#ooo#ooo#ooo#",
    "################",
    "+#+++#+++#+++#++",
    "o#ooo#ooo#ooo#oo",
    "o#ooo#ooo#ooo#oo",
    "################",
]
wall = [
    "................",
    "................",
    "................",
    "++++++++++++++++",
    "................",
    "................",
    "................",
    "++++++++++++++++",
    "................",
    "................",
    "................",
    "++++++++++++++++",
    "................",
    "................",
    "oooooooooooooooo",
    "################",
]
roofEdge = roof[:8] + [
    "################",
    "++++++++++++++++",
    "################",
] + ["________________"] * 5
roofEdgeWall = ["________________"] * 11 + ["oooooooooooooooo"] + wall[:4] # shadow under the roof
window = [
    "________________",
    "________________",
    "___##########___",
    "___#.++##.++#___",
    "___#+++##+++#___",
    "___#+++##+++#___",
    "___##########___",
    "___#+++##+++#___",
    "___#+++##+++#___",
    "___#++o##++o#___",
    "___##########___",
    "__############__",
    "________________",
    "________________",
    "________________",
    "________________",
]
door = [
    "________________",
    "___##########___",
    "___#oooooooo#___",
    "___#o++oo++o#___",
    "___#o++oo++o#___",
    "___#o++oo++o#___",
    "___#oooooooo#___",
    "___#o++oo++o#___",
    "___#o++oo++o#___",
    "___#o++oo++o#___",
    "___#oooooo.o#___",
    "___#oooooooo#___",
    "___#oooooooo#___",
    "___#oooooooo#___",
    "__############__",
    "__#++++++++++#__",
]
floorWood = [
    "+++++o++++++++++",
    "+.+++o++++++.+++",
    "+++++o++++++++++",
    "oooooooooooooooo",
    "+++++++++++++o++",
    "++++++.++++++o++",
    "+++++++++++++o++",
    "oooooooooooooooo",
    "+++++++++o++++++",
    "++.++++++o++++++",
    "+++++++++o++++.+",
    "oooooooooooooooo",
    "+o++++++++++++++",
    "+o++++++.+++++++",
    "+o++++++++++++++",
    "oooooooooooooooo",
]
stairs = [
    "#..............#",
    "#..............#",
    "#++++++++++++++#",
    "################",
    "#++++++++++++++#",
    "#++++++++++++++#",
    "#oooooooooooooo#",
    "################",
    "#oooooooooooooo#",
    "#oooooooooooooo#",
    "#oooooooooooooo#",
    "################",
    "################",
    "################",
    "################",
    "################",
]

# ---------------------------------------------------------------- player (transparent sprites)
# colors: . skin   + shirt   o hair and pants   # outline
playerDown = [
    "_____######_____",
    "___##oooooo##___",
    "__#oooooooooo#__",
    "__#oo.ooooooo#__",
    "_#oo#oooooo#oo#_",
    "_#o#........#o#_",
    "_#o#..#..#..#o#_",
    "__##..#..#..##__",
    "___#........#___",
    "____########____",
    "___#+o++++o+#___",
    "__#+#++++++#+#__",
    "__#.#++++++#.#__",
    "___##oooooo##___",
    "____#oo##oo#____",
    "____###__###____",
]
playerUp = [
    "_____######_____",
    "___##oooooo##___",
    "__#oooooooooo#__",
    "__#oo..oooooo#__",
    "_#oo.ooooooooo#_",
    "_#oooooooooooo#_",
    "_#oooooooooooo#_",
    "__#oooooooooo#__",
    "___#oooooooo#___",
    "____########____",
    "___#++++++++#___",
    "__#+#++++++#+#__",
    "__#.#++++++#.#__",
    "___##oooooo##___",
    "____#oo##oo#____",
    "____###__###____",
]
playerLeft = [
    "_____######_____",
    "___##oooooo##___",
    "__#oooooooooo#__",
    "__#ooooo..ooo#__",
    "_#oooooooooooo#_",
    "_#.....ooooooo#_",
    "_#..#...oooooo#_",
    "_#..#...oooooo#_",
    "__#.....#oooo#__",
    "___##########___",
    "____#++++++#____",
    "____#+#++++#____",
    "____#+#.+++#____",
    "____#oooooo#____",
    "_____#oo#oo#____",
    "____###_###_____",
]
playerRight = [row[::-1] for row in playerLeft]

# walking = only the legs change; play them like: idle, walk1, idle, walk2, ...
playerDownWalk1 = legs(playerDown, ["____#oo#####____",
                                    "____###_________"])
playerDownWalk2 = legs(playerDown, ["____#####oo#____",
                                    "_________###____"])
playerUpWalk1 = legs(playerUp, playerDownWalk1[-2:])
playerUpWalk2 = legs(playerUp, playerDownWalk2[-2:])
playerLeftWalk1 = legs(playerLeft, ["___#oo#__#oo#___",
                                    "__###_____###___"])
playerLeftWalk2 = legs(playerLeft, ["_____#oooo#_____",
                                    "____#####_______"])
playerRightWalk1 = [row[::-1] for row in playerLeftWalk1]
playerRightWalk2 = [row[::-1] for row in playerLeftWalk2]


# ---------------------------------------------------------------- enemies (2 frames each)
slime1 = [
    "________________",
    "________________",
    "________________",
    "________________",
    "________________",
    "______####______",
    "____##.+++##____",
    "___#..++++++#___",
    "__#.+++++++++#__",
    "__#++#++++#++#__",
    "_#+++#++++#+++#_",
    "_#++++++++++oo#_",
    "_#o+++++++++oo#_",
    "__#oooooooooo#__",
    "___##########___",
    "________________",
]
slime2 = [ # squished
    "________________",
    "________________",
    "________________",
    "________________",
    "________________",
    "________________",
    "________________",
    "_____######_____",
    "___##.+++++##___",
    "__#..++++++++#__",
    "_#.++#++++#+++#_",
    "#++++#++++#+++o#",
    "#o++++++++++ooo#",
    "#oo++++++++oooo#",
    "_##oooooooooo##_",
    "___##########___",
]
crown = ["#__##__#",
         "#+#++#+#",
         "#+.++.+#",
         "#++++++#",
         "########"]
bat1 = [ # wings up
    "________________",
    "________________",
    "##____________##",
    "#+#__#____#__#+#",
    "#++#_##__##_#++#",
    "#+++#oo##oo#+++#",
    "#++++#oooo#++++#",
    "_#+++#.oo.#+++#_",
    "_#++#oooooo#++#_",
    "__##_#.oo.#_##__",
    "_____#oooo#_____",
    "______####______",
    "________________",
    "________________",
    "________________",
    "________________",
]
bat2 = [ # wings down
    "________________",
    "________________",
    "________________",
    "________________",
    "_____#____#_____",
    "_____##__##_____",
    "____#oo##oo#____",
    "#___#oooooo#___#",
    "#+#_#o.oo.o#_#+#",
    "#++##oooooo##++#",
    "#+++#oooooo#+++#",
    "_#++#oooooo#++#_",
    "__##_#.oo.#_##__",
    "______####______",
    "________________",
    "________________",
]
skeleton1 = [
    "________________",
    "____########____",
    "___#........#___",
    "__#..........#__",
    "__#..##..##..#__",
    "__#..##..##..#__",
    "__#+...##...+#__",
    "___#+......+#___",
    "____#.#..#.#____",
    "_____######_____",
    "___##+#..#+##___",
    "__#.##.oo.##.#__",
    "__#.#.o..o.#.#__",
    "__##_#.##.#_##__",
    "_____#.##.#_____",
    "____##____##____",
]
skeleton2 = legs(skeleton1, ["____#.#__#.#____",
                             "___##______##___"])
ghost1 = [
    "________________",
    "_____######_____",
    "___##......##___",
    "__#.........+#__",
    "__#..##..##.+#__",
    "_#...##..##..+#_",
    "_#.....oo....+#_",
    "_#...........+#_",
    "_#..........++#_",
    "_#.........+++#_",
    "_#+.......++++#_",
    "_#++....++++++#_",
    "_#+++#++++#+++#_",
    "__###_#++#_###__",
    "______####______",
    "________________",
]
ghost2 = bob(ghost1) # floats up and down
goblin1 = [
    "________________",
    "_____######_____",
    "____#.+++++#____",
    "#__#.+++++++#__#",
    "#+##++++++++##+#",
    "_#++++#++#++++#_",
    "__##++#++#++##__",
    "____#+oooo+#____",
    "_____######_____",
    "________________",
    "___#+#____#+#___",
    "___#+#____#+#___",
    "___#.#____#.#___",
    "____#oo##oo#____",
    "____#oo##oo#____",
    "____###__###____",
]
goblin2 = legs(goblin1, playerDownWalk1[-2:])
goblinTunic = ["________________"] * 9 + [
    "_____######_____",
    "_____#++++#_____",
    "_____#oooo#_____",
    "_____#++++#_____",
    "________________",
    "________________",
    "________________",
]
goblinDagger = stamp(12, 7, ["_#_",
                             "#.#",
                             "#.#",
                             "#+#",
                             "###"])
crab1 = [
    "________________",
    "________________",
    "_##__________##_",
    "#.+#________#.+#",
    "#+#+#______#+#+#",
    "#++o#_#__#_#++o#",
    "_#o#_#.##.#_#o#_",
    "__#o#_#__#_#o#__",
    "___#o######o#___",
    "__#.+++++++++#__",
    "_#.+++++++++oo#_",
    "_#++++++++++oo#_",
    "_#o++++++++ooo#_",
    "__#oooooooooo#__",
    "__#_#_#__#_#_#__",
    "_#_#_#____#_#_#_",
]
crab2 = crab1[:2] + [ # claws closed, legs moved
    "_###________###_",
    "#.++#______#.++#",
    "#+++#______#+++#",
] + crab1[5:14] + [
    "_#_#_#____#_#_#_",
    "__#_#_#__#_#_#__",
]
mushroomCap = [
    "________________",
    "______####______",
    "____##+.++##____",
    "___#+...++.+#___",
    "__#++.++++..+#__",
    "_#+++++..+++++#_",
    "_#o+++++++++oo#_",
    "_#oooooooooooo#_",
    "__############__",
    "________________",
    "________________",
    "________________",
    "________________",
    "________________",
    "________________",
    "________________",
]
mushroomFace = ["________________"] * 9 + [
    "____#......#____",
    "____#.#..#.#____",
    "____#.#..#.#____",
    "____#+....+#____",
    "____#++++++#____",
    "_____#+##+#_____",
    "____###__###____",
]


# ---------------------------------------------------------------- dungeon
dungeonFloor = [
    ".......o.......o",
    ".++++++o.++++++o",
    ".++++++o.+++o++o",
    ".++++++o.++++++o",
    ".++o+++o.++++++o",
    ".++++++o.++++++o",
    ".++++++o.++++++o",
    "oooooooooooooooo",
    "...o.......o....",
    "+++o.++++++o.+++",
    "+++o.++++++o.+++",
    "+o+o.++++++o.+++",
    "+++o.+++o++o.+++",
    "+++o.++++++o.+++",
    "+++o.++++++o.+++",
    "oooooooooooooooo",
]
dungeonFloor2 = dungeonFloor[:1] + [ # cracked
    ".++++++o.+#++++o",
    ".++++++o.++#+++o",
    ".++++++o.++#+++o",
    ".++o+++o.+++##+o",
    ".++++++o.+++++#o",
] + dungeonFloor[6:]
moss = stamp(0, 11, ["_+_",
                     "+o+",
                     "o+o",
                     "_o_"])
brickWall = [
    ".......#.......#",
    "+++++++#+++++++#",
    "ooooooo#ooooooo#",
    "################",
    "...#.......#....",
    "+++#+++++++#++++",
    "ooo#ooooooo#oooo",
    "################",
    ".......#.......#",
    "+++++++#+++++++#",
    "ooooooo#ooooooo#",
    "################",
    "...#.......#....",
    "+++#+++++++#++++",
    "ooo#ooooooo#oooo",
    "################",
]
wallTop = [ # the top of a wall seen from above, put it above brickWall
    "oooooooooooooooo",
    "o+ooooooooooo+oo",
    "oooooo+ooooooooo",
    "oooooooooooooooo",
    "ooo+oooooooooooo",
    "oooooooooo+ooooo",
    "oooooooooooooooo",
    "o+oooooooooooooo",
    "oooooooo+ooooooo",
    "oooooooooooooooo",
    "ooooo+ooooooo+oo",
    "oooooooooooooooo",
    "oo+ooooooooooooo",
    "oooooooooooooooo",
    "................",
    "################",
]
wallFill = wallTop[:14] + ["oooooooooooooooo", # same without the edge - for the sides of a room
                           "ooooooooo+oooooo"]
torchCup = stamp(5, 7, ["######",
                        "_#oo#_"])
torchStick = stamp(6, 9, ["#+o#",
                          "#+o#",
                          "#+o#",
                          "####"])
flame1 = stamp(5, 1, ["___#__",
                      "__#.#_",
                      "_#.+#_",
                      "#..+o#",
                      "#.+.o#",
                      "#+..o#"])
flame2 = stamp(5, 1, ["__#___",
                      "_#.#__",
                      "_#.+#_",
                      "#.++o#",
                      "#..+o#",
                      "#+.+o#"])
spikeHoles = [
    "________________",
    "________________",
    "________________",
    "___##______##___",
    "___##______##___",
    "________________",
    "________________",
    "________________",
    "________________",
    "________________",
    "________________",
    "___##______##___",
    "___##______##___",
    "________________",
    "________________",
    "________________",
]
spike = ["_##_",
         "#.o#",
         "#.o#",
         "#+o#"]
spikesOut = [stamp(2, 1, spike), stamp(10, 1, spike), stamp(2, 9, spike), stamp(10, 9, spike)]
crate = [
    "________________",
    "_##############_",
    "_#...........o#_",
    "_#.##########o#_",
    "_#.#.o++++++#o#_",
    "_#.#o.o+++++#o#_",
    "_#.#+o.o++++#o#_",
    "_#.#++o.o+++#o#_",
    "_#.#+++o.o++#o#_",
    "_#.#++++o.o+#o#_",
    "_#.#+++++o.o#o#_",
    "_#.#++++++o.#o#_",
    "_#.##########o#_",
    "_#oooooooooooo#_",
    "_##############_",
    "________________",
]
barrel = [
    "________________",
    "____########____",
    "___#..+++++o#___",
    "___#.++++++o#___",
    "__#.++++++++o#__",
    "__#.+o+++o++o#__",
    "__#.+o+++o++o#__",
    "__#.+o+++o++o#__",
    "__#.+o+++o++o#__",
    "__#.+o+++o++o#__",
    "__#.++++++++o#__",
    "___#.++++++o#___",
    "___#o+++++oo#___",
    "____########____",
    "________________",
    "________________",
]
barrelBands = ["________________"] * 3 + ["___#++++++++#___"] + ["________________"] * 3 + \
              ["__#++++++++++#__"] + ["________________"] * 3 + ["___#++++++++#___"] + ["________________"] * 4
chest = [
    "________________",
    "________________",
    "________________",
    "___##########___",
    "__#.++++++++o#__",
    "_#.++++++++++o#_",
    "_#++++++++++oo#_",
    "_##############_",
    "_#.++++++++++o#_",
    "_#.++++++++++o#_",
    "_#+++++++++++o#_",
    "_#o++++++++++o#_",
    "_#oooooooooooo#_",
    "_##############_",
    "________________",
    "________________",
]
chestLock = ["________________"] * 7 + [
    "_#++++++++++++#_",
    "______#..#______",
    "______#+o#______",
    "______####______",
] + ["________________"] * 5
chestOpen = [
    "________________",
    "___##########___",
    "__#++++++++++#__",
    "__#+oooooooo+#__",
    "__#++++++++++#__",
    "_##############_",
    "_##############_",
] + chest[7:]
chestOpenGold = stamp(2, 5, ["____________",
                             "_.+o.+o_.+o_"]) # coins inside
chestOpenGold = [a if a.strip("_") else b for a, b in zip(chestOpenGold, chestLock)]


def portal(phase):
    """round swirly portal - phase 0 and 1 are the 2 animation frames"""
    rows = []
    for y in range(tile):
        row = ""
        for x in range(tile):
            d = math.hypot(x - 7.5, y - 7.5)
            if d > 7.6:
                row += "_"
            elif d > 6.6:
                row += "#"
            elif d < 1.6:
                row += "."
            else:
                swirl = math.atan2(y - 7.5, x - 7.5) / math.pi + d / 4 + phase / 2 # 2 spiral arms
                row += "+" if math.floor(swirl * 2) % 2 == 0 else "o"
        rows.append(row)
    return rows


# ---------------------------------------------------------------- items (icons for the bag / lying on the ground)
swordBlade = [
    "_____________##_",
    "____________#..#",
    "___________#..+#",
    "__________#..+#_",
    "_________#..+#__",
    "________#..+#___",
    "_______#..+#____",
    "______#..+#_____",
    "_____#..+#______",
    "_____##+#_______",
    "________________",
    "________________",
    "________________",
    "________________",
    "________________",
    "________________",
]
swordGuard = [
    "________________",
    "________________",
    "________________",
    "________________",
    "________________",
    "________________",
    "__##____________",
    "__#+#___________",
    "___#+#__________",
    "____#+#_________",
    "_____#+#________",
    "______##________",
    "________________",
    "#+#_____________",
    "##______________",
    "________________",
]
swordGrip = ["________________"] * 9 + [
    "____#o#_________",
    "___#o#__________",
    "__#o#___________",
    "_#o#____________",
    "________________",
    "________________",
    "________________",
]
stick = [
    "________________",
    "_____________##_",
    "____________#+o#",
    "___________#+o#_",
    "____##____#+o#__",
    "____#+#__#+o#___",
    "_____#+##+o#____",
    "______#++o#_____",
    "_____#+o#_______",
    "____#+o#________",
    "___#+o#_________",
    "__#+o#__________",
    "_#+o#___________",
    "_###____________",
    "________________",
    "________________",
]
bow = [
    "________________",
    "_________##_____",
    "________#+o#____",
    "_______#+o#_____",
    "______#+o#______",
    "_____#+o#_______",
    "_____#+o#_______",
    "_____#+o#_______",
    "_____#+o#_______",
    "_____#+o#_______",
    "_____#+o#_______",
    "______#+o#______",
    "_______#+o#_____",
    "________#+o#____",
    "_________##_____",
    "________________",
]
bowString = stamp(11, 2, ["."] * 12)
staffWood = ["________________"] * 3 + [
    "____#______#____",
    "____#______#____",
    "____##____##____",
    "______#+o#______",
    "______#+o#______",
    "______#+o#______",
    "______#+o#______",
    "______#+o#______",
    "______#+o#______",
    "______#+o#______",
    "______#+o#______",
    "______#+o#______",
    "______####______",
]
staffGem = stamp(5, 0, ["_####_",
                        "#..++#",
                        "#.+++#",
                        "#+++o#",
                        "#++oo#",
                        "_####_"])
potionGlass = [
    "________________",
    "________________",
    "________________",
    "________________",
    "_____######_____",
    "______#..#______",
    "_____#....#_____",
    "____#......#____",
    "___#........#___",
    "___#........#___",
    "___#........#___",
    "___#........#___",
    "____#......#____",
    "_____######_____",
    "________________",
    "________________",
]
potionLiquid = ["________________"] * 8 + [
    "____.+++++++____",
    "____+.+++++o____",
    "____++++++oo____",
    "____o+++++oo____",
    "_____oooooo_____",
    "________________",
    "________________",
    "________________",
]
cork = stamp(6, 2, ["####",
                    "#+o#"])
coin = [
    "________________",
    "________________",
    "________________",
    "_____######_____",
    "____#..+++o#____",
    "___#.++++++o#___",
    "___#.+oooo+o#___",
    "___#.+o..o+o#___",
    "___#.+o..o+o#___",
    "___#.+oooo+o#___",
    "___#++++++oo#___",
    "____#+++ooo#____",
    "_____######_____",
    "________________",
    "________________",
    "________________",
]
key = [
    "________________",
    "________________",
    "________________",
    "________________",
    "_####___________",
    "#.++o#__________",
    "#+#_#o##########",
    "#+#_#o.+++++++o#",
    "#o++o#ooooooooo#",
    "_####_#####o##o#",
    "__________###_##",
    "________________",
    "________________",
    "________________",
    "________________",
    "________________",
]
heart = [
    "________________",
    "________________",
    "________________",
    "___####__####___",
    "__#..++##+++o#__",
    "_#.+++++++++oo#_",
    "_#.++++++++++o#_",
    "_#+++++++++++o#_",
    "__#+++++++++o#__",
    "___#++++++oo#___",
    "____#+++ooo#____",
    "_____#+oo#______",
    "______##________",
    "________________",
    "________________",
    "________________",
]
ringBand = ["________________"] * 6 + [
    "_____######_____",
    "____#.++++o#____",
    "___#.+####+o#___",
    "___#+#____#o#___",
    "___#+#____#o#___",
    "___#+o####oo#___",
    "____#+ooooo#____",
    "_____######_____",
    "________________",
    "________________",
]
ringGem = stamp(6, 3, ["_##_",
                       "#..#",
                       "#+o#",
                       "_##_"])
goo = ["________________"] * 7 + [
    "______####______",
    "____##.+++##____",
    "___#.++++++o#___",
    "___#+++++++o#___",
    "__#o+++++++oo#__",
    "__#oooooooooo#__",
    "___##########___",
    "________________",
    "________________",
]


# ---------------------------------------------------------------- effects
fireball = ["________________"] * 4 + [
    "______####______",
    "_____#..++#_____",
    "____#..+++o#____",
    "____#.+++oo#____",
    "____#++++oo#____",
    "_____#+ooo#_____",
    "______####______",
] + ["________________"] * 5
spark = [
    "________________",
    "_______#________",
    "_______+________",
    "__#____+____#___",
    "___+___.___+____",
    "____+..+..+_____",
    "_____.....______",
    "_#++.......++#__",
    "_____.....______",
    "____+..+..+_____",
    "___+___.___+____",
    "__#____+____#___",
    "_______+________",
    "_______#________",
    "________________",
    "________________",
]


# quest markers above NPCs: ! = has a quest for you, ? = quest running (grey) / done, go back (yellow)
exclaimMask = [
    "________________",
    "_______XX_______",
    "_______XX_______",
    "_______XX_______",
    "_______XX_______",
    "_______XX_______",
    "________________",
    "_______XX_______",
    "_______XX_______",
] + ["________________"] * 7
questionMask = [
    "________________",
    "______XXXX______",
    "_____XX__XX_____",
    "_________XX_____",
    "________XX______",
    "_______XX_______",
    "________________",
    "_______XX_______",
    "_______XX_______",
] + ["________________"] * 7


def slash():
    """sword swing arc - the space between two circles"""
    rows = []
    for y in range(tile):
        row = ""
        for x in range(tile):
            outer = 8.5 - math.hypot(x - 4.5, y - 7.5) # > 0 inside the big circle
            inner = math.hypot(x + 0.5, y - 7.5) - 8.5 # > 0 outside the small circle
            edge = min(outer, inner)
            row += "_" if edge < 0 else "+" if edge < 1 else "."
        rows.append(row)
    return rows


def puffs(circles):
    """smoke cloud made of circles (x, y, radius)"""
    def inside(x, y):
        return any(math.hypot(x - cx, y - cy) <= r for cx, cy, r in circles)
    rows = []
    for y in range(tile):
        row = ""
        for x in range(tile):
            if inside(x, y):
                if not inside(x, y + 1.5):
                    row += "o"   # bottom = shadow
                elif not inside(x - 1.5, y - 1.5):
                    row += "."   # top left = light
                else:
                    row += "+"
            elif any(inside(x + dx, y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                row += "#"       # outline
            else:
                row += "_"
        rows.append(row)
    return rows


# ---------------------------------------------------------------- all tiles
art = {
    "grass":     [(grass, "grass")],
    "grass2":    [(grass2, "grass")],
    "flowers1":  [(flowerGround, "grass"), (stamp(2, 2, flowerA), "redFlower"), (stamp(9, 10, flowerA), "blueFlower")],
    "flowers2":  [(flowerGround, "grass"), (stamp(2, 2, flowerB), "redFlower"), (stamp(9, 10, flowerB), "blueFlower")],
    "tallGrass": [(tallGrass, "tallGrass")],
    "path":      [(path, "dirt")],
    "sand":      [(sand, "sand")],
    "ledge":     [(grass, "grass"), (ledge, "dirt")],

    "tree":   [(grass, "grass"), (treeShadow, "grass"), (treeTop, "leaves"), (treeTrunk, "wood")],
    "rock":   [(grass, "grass"), (rockShadow, "grass"), (rock, "stone")],
    "sign":   [(grass, "grass"), (signShadow, "grass"), (sign, "sign")],
    "fence":  [(grass, "grass"), (fenceShadow, "grass"), (fence, "wood")],
    "water1": [(water, "water")],
    "water2": [(shift(water, 2), "water")],
    "stairs": [(stairs, "stone")],
    "pine":   [(grass, "grass"), (pineShadow, "grass"), (pineTop, "leaves"), (pineTrunk, "wood")],

    # shoreTop = land on top, water below ... etc.
    "shoreTop":           shore("t"),
    "shoreBottom":        shore("b"),
    "shoreLeft":          shore("l"),
    "shoreRight":         shore("r"),
    "shoreTopLeft":       shore("tl"),
    "shoreTopRight":      shore("tr"),
    "shoreBottomLeft":    shore("bl"),
    "shoreBottomRight":   shore("br"),
    "shoreInTopLeft":     shore("tl", inner=True),
    "shoreInTopRight":    shore("tr", inner=True),
    "shoreInBottomLeft":  shore("bl", inner=True),
    "shoreInBottomRight": shore("br", inner=True),

    "roof":      [(roof, "roof")],
    "roofEdge":  [(roofEdge, "roof"), (roofEdgeWall, "wall")],
    "wall":      [(wall, "wall")],
    "window":    [(wall, "wall"), (window, "glass")],
    "door":      [(wall, "wall"), (door, "wood")],
    "floorWood": [(floorWood, "floor")],

    "playerDown":  [(playerDown, "player")],
    "playerUp":    [(playerUp, "player")],
    "playerLeft":  [(playerLeft, "player")],
    "playerRight": [(playerRight, "player")],
    "playerDownWalk1":  [(playerDownWalk1, "player")],
    "playerDownWalk2":  [(playerDownWalk2, "player")],
    "playerUpWalk1":    [(playerUpWalk1, "player")],
    "playerUpWalk2":    [(playerUpWalk2, "player")],
    "playerLeftWalk1":  [(playerLeftWalk1, "player")],
    "playerLeftWalk2":  [(playerLeftWalk2, "player")],
    "playerRightWalk1": [(playerRightWalk1, "player")],
    "playerRightWalk2": [(playerRightWalk2, "player")],
    "elder":            [(playerDown, "elder")],

    # enemies - name1, name2 = animation frames
    "slime1":     [(slime1, "slime")],
    "slime2":     [(slime2, "slime")],
    "bat1":       [(bat1, "bat")],
    "bat2":       [(bat2, "bat")],
    "skeleton1":  [(skeleton1, "bone")],
    "skeleton2":  [(skeleton2, "bone")],
    "ghost1":     [(ghost1, "ghost")],
    "ghost2":     [(ghost2, "ghost")],
    "goblin1":    [(goblin1, "goblin"), (goblinTunic, "wood"), (goblinDagger, "metal")],
    "goblin2":    [(goblin2, "goblin"), (goblinTunic, "wood"), (goblinDagger, "metal")],
    "crab1":      [(crab1, "crab")],
    "crab2":      [(crab2, "crab")],
    "mushroom1":  [(mushroomFace, "bone"), (mushroomCap, "redCap")],
    "mushroom2":  [(legs(mushroomFace, ["_____#+##+#_____", "___###____###___"]), "bone"), (bob(mushroomCap), "redCap")],
    "kingSlime1": [(slime1, "slime"), (stamp(4, 0, crown), "gold")],
    "kingSlime2": [(slime2, "slime"), (stamp(4, 2, crown), "gold")],

    # dungeon - transparent ones (crate, barrel, chest, portal) go on top of a floor
    "dungeonFloor":  [(dungeonFloor, "dungeonFloor")],
    "dungeonFloor2": [(dungeonFloor2, "dungeonFloor"), (moss, "grass")],
    "brickWall":     [(brickWall, "brick")],
    "wallTop":       [(wallTop, "wallTop")],
    "wallFill":      [(wallFill, "wallTop")],
    "torch1":        [(brickWall, "brick"), (flame1, "fire"), (torchCup, "metal"), (torchStick, "wood")],
    "torch2":        [(brickWall, "brick"), (flame2, "fire"), (torchCup, "metal"), (torchStick, "wood")],
    "spikes":        [(dungeonFloor, "dungeonFloor"), (spikeHoles, "dungeonFloor")],
    "spikesUp":      [(dungeonFloor, "dungeonFloor"), (spikeHoles, "dungeonFloor")] + [(s, "metal") for s in spikesOut],
    "crate":         [(crate, "wood")],
    "barrel":        [(barrel, "wood"), (barrelBands, "metal")],
    "chest":         [(chest, "wood"), (chestLock, "gold")],
    "chestOpen":     [(chestOpen, "wood"), (chestOpenGold, "gold")],
    "portal1":       [(portal(0), "magic")],
    "portal2":       [(portal(1), "magic")],

    # items
    "sword":      [(swordBlade, "metal"), (swordGrip, "wood"), (swordGuard, "gold")],
    "stick":      [(stick, "wood")],
    "bow":        [(bow, "wood"), (bowString, "metal")],
    "staff":      [(staffWood, "wood"), (staffGem, "magic")],
    "potionRed":  [(potionGlass, "glass"), (potionLiquid, "red"), (cork, "wood")],
    "potionBlue": [(potionGlass, "glass"), (potionLiquid, "blue"), (cork, "wood")],
    "coin":       [(coin, "gold")],
    "key":        [(key, "gold")],
    "heart":      [(heart, "red")],
    "ring":       [(ringBand, "gold"), (ringGem, "red")],
    "goo":        [(goo, "slime")],

    # effects
    "fireball": [(fireball, "fire")],
    "slash":    [(slash(), "effect")],
    "spark":    [(spark, "effect")],
    "poof1":    [(puffs([(7.5, 8.5, 3.5), (4.5, 10, 2.5), (10.5, 10, 2.5)]), "smoke")],
    "poof2":    [(puffs([(4, 5, 2.5), (11.5, 4.5, 2), (3.5, 11.5, 2), (11.5, 11, 2.5)]), "smoke")],

    # quest markers - frame 2 is 1 pixel lower, so they bob up and down
    "questNew1":   [(outline(exclaimMask), "gold")],
    "questNew2":   [(bob(outline(exclaimMask)), "gold")],
    "questWait1":  [(outline(questionMask), "metal")],
    "questWait2":  [(bob(outline(questionMask)), "metal")],
    "questReady1": [(outline(questionMask), "gold")],
    "questReady2": [(bob(outline(questionMask)), "gold")],
}

# where each tile goes in the png ("-" = leave empty)
layout = [
    ["grass", "grass2", "flowers1", "flowers2", "tallGrass", "path", "sand", "ledge"],
    ["tree", "rock", "sign", "fence", "water1", "water2", "stairs", "pine"],
    ["shoreTop", "shoreBottom", "shoreLeft", "shoreRight",
     "shoreTopLeft", "shoreTopRight", "shoreBottomLeft", "shoreBottomRight"],
    ["shoreInTopLeft", "shoreInTopRight", "shoreInBottomLeft", "shoreInBottomRight", "-", "-", "-", "-"],
    ["roof", "roofEdge", "wall", "window", "door", "floorWood", "-", "-"],
    ["playerDown", "playerUp", "playerLeft", "playerRight", "elder", "-", "-", "-"],
    ["playerDownWalk1", "playerDownWalk2", "playerUpWalk1", "playerUpWalk2",
     "playerLeftWalk1", "playerLeftWalk2", "playerRightWalk1", "playerRightWalk2"],
    ["slime1", "slime2", "bat1", "bat2", "skeleton1", "skeleton2", "ghost1", "ghost2"],
    ["goblin1", "goblin2", "crab1", "crab2", "mushroom1", "mushroom2", "kingSlime1", "kingSlime2"],
    ["dungeonFloor", "dungeonFloor2", "brickWall", "wallTop", "torch1", "torch2", "spikes", "spikesUp"],
    ["crate", "barrel", "chest", "chestOpen", "portal1", "portal2", "wallFill", "-"],
    ["sword", "stick", "bow", "staff", "potionRed", "potionBlue", "coin", "key"],
    ["heart", "ring", "goo", "fireball", "slash", "spark", "poof1", "poof2"],
    ["questNew1", "questNew2", "questWait1", "questWait2", "questReady1", "questReady2", "-", "-"],
]


def hexToRgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def drawTile(layers):
    im = Image.new("RGBA", (tile, tile), (0, 0, 0, 0))
    for rows, material in layers:
        assert len(rows) == tile and all(len(r) == tile for r in rows), "tile must be 16x16"
        palette = colors["gameboy"] if classic else colors[material]
        for y, row in enumerate(rows):
            for x, char in enumerate(row):
                if char != "_": # later layers paint over earlier ones
                    im.putpixel((x, y), hexToRgb(palette[shades.index(char)]) + (255,))
    return im


if __name__ == "__main__":
    sheet = Image.new("RGBA", (cols * tile, len(layout) * tile), (0, 0, 0, 0))
    for r, line in enumerate(layout):
        for c, name in enumerate(line):
            if name != "-":
                sheet.paste(drawTile(art[name]), (c * tile, r * tile))
    sheet.save(os.path.join(tilesdir, "gbTiles.png"))

    width = max(len(n) for line in layout for n in line) + 2
    with open(os.path.join(tilesdir, "gbTiles.txt"), "w") as f:
        for line in layout:
            f.write("".join(n.ljust(width) for n in line).rstrip() + "\n")
    print("saved gbTiles.png + gbTiles.txt")
