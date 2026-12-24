from resources.enemies.eClasses import *
from Classes import Enemy, Game, Player, Location
from random import choice, randint, sample, shuffle, random
from resources.tiles.tiles import Tile, gbTile as tile

enemy_list = [Slime, Bat, Mushroom, Crab, Goblin, Skeleton, Ghost, KingSlime]

def getRandomEnemy(level: int = 1, x: float = None, y: float = None) -> Enemy:
    enemy_class = choice(enemy_list)
    return enemy_class(level=level, x=x, y=y)

def getEnemiesWithConstrains(count: int, scene, player: Player, max_level: int = None,
                             start_pos: tuple = None, safe_distance: int = 3) -> list[Enemy]:
    # scene: list of rows, so a tile is scene[y][x]
    # start_pos: (x, y) tile where the player comes in, no enemies within safe_distance tiles of it
    start_tiles = (Tile.PLAYER_START_GRASS, Tile.PLAYER_START_WOOD, Tile.PLAYER_START_DUNGEON)
    free_spots = []
    for y, row in enumerate(scene):
        for x, letter in enumerate(row):
            if letter in Tile.solid or letter in start_tiles:
                continue
            if start_pos and abs(x - start_pos[0]) + abs(y - start_pos[1]) <= safe_distance:
                continue
            free_spots.append((x, y))

    plevel = player.level
    top_level = int(plevel*1.2) + 3
    if max_level is not None:
        top_level = min(top_level, max_level)
    low_level = max(1, min(plevel, top_level) - 8)

    enemies = []
    for x, y in sample(free_spots, min(count, len(free_spots))):  # sample never picks the same spot twice
        level = randint(low_level, top_level)
        enemies.append(getRandomEnemy(level=level, x=x * tile, y=y * tile))
    return enemies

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


class Structures:
    #T-top, B-bottom, L-left, R-right, D-diagonal, D and negative - the other diagonal, XN eg. T2 2nd from top, M-middle, TM-1 - mid top one up TM1 top middle 1 down
    U = "T;L;B"
    I = "T;LM;B"
    T = "T;LM"
    L = "L;B"
    X = "D;D-"
    CX = "LM;TM"
    structures = [U, I, T, L, X, CX]

    def get_structure(structure, scale=3, rotation=0):
        vecs = structure.split(";")
        p = [("0","1"), ("1","-0"), ("-0","-1"), ("-1","0")]
        startgrid = [[True for _ in range(scale)] for _ in range(scale)]
        for v in vecs:
            if v[-1] not in "0123456789":
                v = v + "0"
            if v.startswith("T"):
                if v[1] == "M":
                    indexs = [(scale-1)//2 - int(v[2:]), "i"]
                else:
                    indexs = [int(v[1:]), "i"]

            elif v.startswith("B"):
                if v[1] == "M":
                    indexs = [(scale-1)//2 - int(v[2:]), "i"]
                else:
                    indexs = [scale-1-int(v[1:]), "i"]

            elif v.startswith("L"):
                if v[1] == "M":
                    indexs = ["i", (scale-1)//2 - int(v[2:])]
                else:
                    indexs = ["i", int(v[1:])]
            elif v.startswith("R"):
                if v[1] == "M":
                    indexs = ["i", (scale-1)//2-int(v[2:])]
                else:   
                    indexs = ["i", scale-1-int(v[1:])]
            elif v.startswith("D-"):
                    indexs = ["i", str(scale-1-int(v[2:]))+"-i"]
            elif v.startswith("D"):
                indexs = ["i", str(int(v[1:]))+"+i"]
            rotate = p[rotation//90]
            indexshelp = [indexs[0], indexs[1]]
            indexshelp[0] = f"{f"{scale-1}-"*rotate[0].startswith('-')}({str(indexs[int(rotate[0][-1])])})"
            indexshelp[1] = f"{f"{scale-1}-"*rotate[1].startswith('-')}({str(indexs[int(rotate[1][-1])])})"
            indexs = indexshelp
            for i in range(scale):
                indexs2 = [
                    indexs[0] if type(indexs[0]) is not str else eval(indexs[0].replace("i", str(i))),
                    indexs[1] if type(indexs[1]) is not str else eval(indexs[1].replace("i", str(i)))
                ]
                if indexs2[0] < 0 or indexs2[0] >= scale or indexs2[1] < 0 or indexs2[1] >= scale:
                    continue
                startgrid[indexs2[0]][indexs2[1]] = False
        return startgrid

def get_room(openings, size=None):
    # structspace: True = floor, False = wall   (stored as rows: structspace[y][x], like a scene's list of strings)
    # openings: sides the player can leave through, e.g. ["north", "east"] (north = row 0, like App.edge)
    if size is None:
        size = (randint(9, 20), randint(9, 20))
    while True:  # keep making rooms until one passes the flood check
        width, height = size    
        used_spcace = [[False for _ in range(width)] for _ in range(height)]
        structspace = [[True for _ in range(width)] for _ in range(height)]
        mid = ((1+width)//2 -1, (1+height)//2 -1)
        edges = {"north": [(mid[0]+x, 0) for x in range(3)],
                 "south": [(mid[0]+x, height+1) for x in range(3)],
                 "west": [(0, mid[1]+y) for y in range(3)],
                 "east": [(width+1, mid[1]+y) for y in range(3)]}
        tries = 0
        while tries < 100:
            tries += 1
            struct = Structures.get_structure(choice(Structures.structures), scale=2*randint(1, 3)+1, rotation=randint(0, 3)*90)
            struct_size = len(struct)
            x = randint(0, width-struct_size)
            y = randint(0, height-struct_size)
            can_place = True
            for yy in range(struct_size):
                for xx in range(struct_size):
                    if used_spcace[y+yy][x+xx]:
                        can_place = False
                        break
                if not can_place:
                    break
            if can_place:
                for yy in range(struct_size+2):
                    for xx in range(struct_size+2):
                        if 0 <= y+yy-1 < height and 0 <= x+xx-1 < width:
                            used_spcace[y+yy-1][x+xx-1] = True
                            if yy-1 >= 0 and xx-1 >= 0 and yy-1 < struct_size and xx-1 < struct_size and not struct[yy-1][xx-1]:
                                structspace[y+yy-1][x+xx-1] = False
                tries = 0

        # the tiles along each opening's edge, as (x, y)
        
        rspace = []
        for toprow in range(height+2):
            rspace.append([])
            for edge in range(width+2):
                if toprow == 0 or edge == 0 or toprow == height+1 or edge == width+1:
                    rspace[-1].append(False)
                else:
                    rspace[-1].append(structspace[toprow-1][edge-1])
        for opening in openings:
            if opening == "north":
                rspace[0][(1+width)//2] = True
                rspace[0][(1+width)//2+1] = True
                rspace[0][(1+width)//2-1] = True
            elif opening == "south":
                rspace[height+1][(1+width)//2] = True
                rspace[height+1][(1+width)//2+1] = True
                rspace[height+1][(1+width)//2-1] = True
            elif opening == "west":
                rspace[(1+height)//2][0] = True
                rspace[(1+height)//2+1][0] = True
                rspace[(1+height)//2-1][0] = True
            elif opening == "east":
                rspace[(1+height)//2][width+1] = True
                rspace[(1+height)//2+1][width+1] = True
                rspace[(1+height)//2-1][width+1] = True
        structspace = rspace
        height += 2
        width += 2
        # flood: fill each separate floor area, and keep the biggest one
        biggestArea = None
        biggestSize = 0
        explored = [[False for _ in range(width+2)] for _ in range(height)]
        for startX in range(width):
            for startY in range(height):
                if not structspace[startY][startX] or explored[startY][startX]:
                    continue
                start_pos = (startX, startY)
                floodArea = [[False for _ in range(width)] for _ in range(height)]
                floodArea[startY][startX] = True
                explored[startY][startX] = True
                areaSize = 1
                helperpos = [start_pos]
                while helperpos:  # one layer of tiles further each loop, like build_Aggro_level
                    newHelperPos = []
                    for pos in helperpos:
                        x, y = pos
                        for nx, ny in ((x-1, y), (x+1, y), (x, y-1), (x, y+1)):
                            if 0 <= ny < height and 0 <= nx < width and structspace[ny][nx] and not explored[ny][nx]:
                                floodArea[ny][nx] = True
                                explored[ny][nx] = True
                                areaSize += 1
                                newHelperPos.append((nx, ny))
                    helperpos = newHelperPos
                if areaSize > biggestSize:
                    biggestArea, biggestSize = floodArea, areaSize
        if biggestArea is None:
            continue  # no floor at all -> new room
        for x in range(width):
            for y in range(height):
                if not biggestArea[y][x]:
                    structspace[y][x] = False

        # every opening needs a flooded floor tile on its edge, otherwise you can't walk out there
        if not all(any(biggestArea[y][x] for x, y in edges[opening]) for opening in openings):
            continue

        # floor the flood never reached is a closed pocket -> make it wall
        
        return rspace

def letter(room,x, y):
    materials = dungeon 
    if room[y][x]:
        return choice(materials["floor"])
    if y + 1 < len(room) and room[y + 1][x]:
        return choice(materials["face"])
    if y + 2 < len(room) and room[y + 2][x]:
        return choice(materials["top"])
    return choice(materials["fill"])

def get_room_scene(room, entrance=None):
    # entrance: side the player comes in from ("north", ...), the start tile goes on that edge
    width, height = len(room[0]), len(room)
    o = [[letter(room, x, y) for x in range(width)] for y in range(height)]
    edges = {"north": [(x, 0) for x in range(width)],
             "south": [(x, height-1) for x in range(width)],
             "west": [(0, y) for y in range(height)],
             "east": [(width-1, y) for y in range(height)]}
    if entrance in edges:
        spots = [(x, y) for x, y in edges[entrance] if room[y][x]]
    else:
        spots = [(x, y) for y in range(height) for x in range(width) if room[y][x]]
    if not spots:  # entrance edge has no floor -> use any floor tile
        spots = [(x, y) for y in range(height) for x in range(width) if room[y][x]]
    starting_pos = choice(spots)
    o[starting_pos[1]][starting_pos[0]] = dungeon["start"]
    return o, starting_pos


def get_floor_room(player: Player, openings, size=None, entrance=None):
    room = get_room(openings, size)
    scene, starting_pos = get_room_scene(room, entrance)
    enemies = getEnemiesWithConstrains(count=max(2, randint(player.level//5*3, player.level//3*4)), scene=scene, player=player, start_pos=starting_pos)
    return scene, enemies


class Floor(object):
    def __init__(self, name: str, description: str = None, floorNumber: int = None, locations: dict = None, 
                 start: str = None, visited: list = None, limit: int = 5, player: Player = None):
        self.name = name
        self.description = description
        self.limit = limit
        self.visited = visited if visited else []
        self.locations = locations if locations is not None else {}  # pass game.locations so Game.enter finds the rooms
        self.start = start
        self.rooms = []  # keys of every room made on this floor
        self.player = player
        self.floor = 0 if floorNumber is None else floorNumber
        self.portal_room = None
        self.camefrom = {
            (0, -1): "north",
            (0, 1): "south",
            (-1, 0): "west",
            (1, 0): "east"
        }

    def room_key(self, x, y):
        return f"{self.floor};{x};{y}"
        #         floor;X;Y

    def room_pos(self, key):
        _, x, y = key.split(";")
        return int(x), int(y)

    def make_room(self, x: int = 0, y: int = 0, enterance: str = None):
        # 1. decide the doors (openings) of the new room
        openings = [] if enterance is None else [enterance]
        new_sides = []  # sides with no room yet, a door there leads to a new room
        for dr, side in self.camefrom.items():
            if side == enterance:
                continue
            neighbour = self.locations.get(self.room_key(x + dr[0], y + dr[1]))
            if neighbour is None:
                new_sides.append(side)
            elif self.camefrom[(-dr[0], -dr[1])] in neighbour.exits:
                openings.append(side)  # neighbour already has a door towards us -> we need one back
            # neighbour without a door towards us -> wall on this side

        # 2. doors to new rooms: first one 100%, every next one 25% less
        shuffle(new_sides)
        chance = 1.0
        for side in new_sides:
            if random() < chance:
                openings.append(side)
            chance -= 0.25

        # 3. build the room, exits point at the neighbours' keys even if they don't exist yet
        exits = {}
        for dr, side in self.camefrom.items():
            if side in openings:
                exits[side] = self.room_key(x + dr[0], y + dr[1])
        scene, enemies = get_floor_room(entrance=enterance, player=self.player, openings=openings)
        key = self.room_key(x, y)
        self.rooms.append(key)
        self.locations[key] = Location(name=f"{self.name} - room {len(self.rooms)}", description="",
                                       scene=scene, entities=enemies, exits=exits)
        return key

    def visit(self, room):
        # call this right before the player walks into room (a key like "1;0;-1")
        if room in self.visited:
            return
        self.visited.append(room)
        if len(self.visited) >= self.limit:
            self.close_floor(room)
            return
        # make the rooms behind this room's doors, so they exist before the player walks through
        x, y = self.room_pos(room)
        for dr, side in self.camefrom.items():
            if side in self.locations[room].exits and self.room_key(x + dr[0], y + dr[1]) not in self.locations:
                self.make_room(x + dr[0], y + dr[1], enterance=self.camefrom[(-dr[0], -dr[1])])

    def close_floor(self, room):
        # limit reached: this room gets the portal, doors into rooms you haven't visited disappear
        self.portal_room = room
        for key in self.visited:
            location = self.locations[key]
            for side, target in list(location.exits.items()):
                if target not in self.visited:
                    del location.exits[side]
        scene = self.locations[room].scene
        spots = [(x, y) for y, row in enumerate(scene) for x, letter in enumerate(row) if letter in dungeon["floor"]]
        x, y = choice(spots)
        scene[y][x] = Tile.PORTAL
