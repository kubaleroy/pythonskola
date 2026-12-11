from resources.enemies.eClasses import *
from Classes import Enemy, Game, Player
from random import choice, randint
from resources.tiles.tiles import Tile

enemy_list = [Slime, Bat, Mushroom, Crab, Goblin, Skeleton, Ghost, KingSlime]

def getRandomEnemy(level: int = 1, x: float = None, y: float = None) -> Enemy:
    enemy_class = choice(enemy_list)
    return enemy_class(level=level, x=x, y=y)

def getEnemiesWithConstrains(count: int, game: Game, player: Player, max_level: int = None) -> list[Enemy]:
    scene = game.current.scene
    plevel = player.level
    used = []
    enemies = []
    for _ in range(count):
        if max_level is not None:
            max_level = min(max_level, plevel*1.2)
            level = randint(max(1, max_level - 8), max_level + 3)
        else:
            level = randint(max(1, plevel - 8), plevel*1.2 + 3)
        for rowid, row in choice(enumerate(scene)):
            for colid, tile in choice(enumerate(row)):
                if tile not in Tile.solid and tile not in (Tile.PLAYER_START_GRASS, Tile.PLAYER_START_WOOD, Tile.PLAYER_START_DUNGEON) and tile not in used:
                    used.append(tile)
                    enemies.append(getRandomEnemy(level=level, x=colid, y=rowid))   
                    break
    return enemies

class Structures:
    U = [
        [False, False, False, False],
        [False, True, True, True],
        [False, True, True, True],
        [False, False, False, False],
    ]

    I = [
        [False, False, False],
        [True, False, True],
        [True, False, True],
        [False, False, False],
    ]
    T = [
        [False, False, False],
        [True, False, True],
        [True, False, True],
        ]
    L = [
        [False, True, True],
        [False, True, True],
        [False, False, False],
        ]
    X = [
        [False, True, False],
        [True, False, True],
        [False, True, False],
    ]
    CX = [
        [True, False, True],
        [False, False, False],
        [True, False, True],
    ]

    def scale(self, pattern, size):
        center = lambda x: x//2
        expand_dirs = {}
        ctiles = [(1,0),(-1,0),(0,1),(0,-1),(1,1),(-1,-1),(1,-1),(-1,1)]
        startgrid = [[False for _ in range(size)] for _ in range(size)]
        for linid, line in enumerate(pattern):
            for rowid, item in enumerate(pattern[linid]):
                if item:
                    for i, close in enumerate(ctiles):
                        if pattern[linid+close[0]][rowid+close[1]]:
                            if i//4==0:
                                expand_dirs[(-close[0], -close[1])] = [linid,rowid]
                                continue
                            else:
                                expand_dirs[((-close[0], -close[1]))] =  [linid,rowid]
        print(expand_dirs)
                            

Structures.scale(Structures.X)

def getRandomLayout(width: int, height: int) -> list[str]:
    pass