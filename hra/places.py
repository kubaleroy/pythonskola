from copy import copy
from Classes import *
from resources.enemies.eClasses import *
from resources.tiles.tiles import gbTile as tile
from random import randint, choice, sample
from resources.tiles.textures import *
from resources.levels.mazes import getMaze
from resources.levels.mobRooms import Floor



# items
stick = Weapon("Stick", "Better than nothing.", value=8, damage=15)
sword = Weapon("Sword", "Sharp and shiny.", value=40, damage=40)
potion = Potion("Potion", "Heals 20 HP.", value=10, effect=lambda target: target.heal(20))
ring = Item("Old ring", "The elder's lost ring.", value=0, sellable=False)
inventory_upgrade = Potion("Bag upgrade", "Increases your inventory space by 2.", value=50, effect=lambda target: target.expand_inventory(2))
# quests
lost_ring = Quest("Lost ring", "Find the elder's ring somewhere by the lake.", required_item="Old ring",
                  reward_gold=30, reward_xp=10, reward_item=copy(potion))
shotgun_ammo = Projectile("Shotgun ammo", damage=0, speed=200, pierce=2, expire_in=10, texture=Textures.BULLETRIGHT, x=0, y=0, direction=(0,0))
shotgun = Gun("Shotgun", "A powerful close-range weapon.",sellable=False, value=100, damage=50, ammo_capacity=5, shoots=5, projectile=shotgun_ammo, texture="shotgun", spread=1, fire_rate=1, reload_time=3)

player = Player("Hero", inventory=[shotgun, potion, inventory_upgrade], conversations=[], health=30, attack=10, defense=10,
                inventory_space=8, balance=20, max_health=30, maxAgroLevel=20)
# entities
elder = NPC("Elder", ["Ah, hello there!", "Slimes live in the forest up north.", "Watch out for the crab by the lake."],
            quest=lost_ring, texture="elder", x=7 * tile, y=6 * tile)
slime1 = Slime(x=6 * tile, y=2 * tile)
slime2 = Slime(x=5 * tile, y=5 * tile)
crab = Crab(name="Angry crab", x=7 * tile, y=6 * tile)
skeleton = Skeleton(x=5 * tile, y=4 * tile)
dungeon_chest = Container("Chest", items=[copy(potion)], gold=20, texture="chest", open_texture="chestOpen",
                          x=2 * tile, y=6 * tile)

def GetRandomEnemy(level: int = 1, x: float = None, y: float = None) -> Enemy:
    enemy_classes = [Slime, Bat, Mushroom, Crab, Goblin, Skeleton, Ghost, KingSlime]
    enemy_class = choice(enemy_classes)
    return Skeleton(level=level, x=x, y=y)

arenaSpots = sample([(x, y) for x in range(2, 10) for y in range(9)], 1)

# places
locations = {
    "home": Location("Home", "Your room. Sunlight is coming through the window. Time for an adventure!",
        exits={"south": "village"},
        scene=["|o||||||o|",
               "########v#",
               "##########",
               "##########",
               "####&#####",
               "##########",
               "##########",
               "##########",
               "##########"]),

    "village": Location("Village", "A quiet village. The elder is standing by the sign.",
        exits={"north": "forest", "south": "lake"},
        doors={(2, 3): "home", (8, 3): "shop"},
        entities=[elder],
        scene=["TTTT=TTTTT",
               ",^^^=,^^^,",
               ",eee=,eee,",
               ",|D|=,|oD,",
               ",,=,=,,,=,",
               ",,=======,",
               ",*,,=,S,,,",
               "T,,@=,,,*T",
               "TTTT=TTTTT"]),

    "shop": Shop("Shop", "Shelves full of potions and some old weapons.",
        exits={"south": "village"},
        stock=[potion, stick, sword, inventory_upgrade],
        scene=["|o||||||o|",
               "##########",
               "##########",
               "##########",
               "####&#####",
               "##########",
               "##########",
               "##########",
               "##########"]),

    "forest": Location("Dark forest", "Tall grass everywhere. Something is wobbling in it...",
        exits={"south": "village", "north": "dungeon", "east": "arena", "west": "maze"},
        entities=[slime1, slime2],
        scene=["PPPP=PPPPP",
               "Pwww=,PwwP",
               "Pww=,,,wwP",
               "PP==,;wwwP",
               "===,,,R===",
               "Pw=====wwP",
               "PPw,@,wwwP",
               "PPP,=,PPPP",
               "PPPT=TPPPP"]),

    "lake": Location("Lake", "A calm lake. Something shiny is lying in the sand.",
        exits={"north": "village"},
        items=[ring],
        entities=[crab],
        scene=["TTTT=TTTTT",
               "T,,,=,,,*T",
               "T,7888889T",
               "T,4~~~~~6T",
               "T,4~~~~~6T",
               "T*1222223T",
               "T,,,@,,,sT",
               "T,*,,,;,RT",
               "TTTTTTTTTT"]),

    "dungeon": Location("Dungeon", "Cold stone walls and flickering torches. Something rattles in the dark...",
        exits={"south": "forest"},
        entities=[skeleton, dungeon_chest],
        scene=["VWWWWWWWWV",
               "VB!BBBB!BV",
               "V........V",
               "V.c....b.V",
               "V..:...x.V",
               "V.....:..V",
               "V......O.V",
               "V...%....V",
               "VVVV..VVVV"],
        doors={(7, 6): "0;0;0"}
               ),
    "arena": Location("Arena", "A large open space with a raised platform in the center.",
        exits={"west": "forest"},
        entities=[GetRandomEnemy(level=randint(1, 5), x=x * tile, y=y * tile) for x, y in arenaSpots],
        scene=[",,,,,,,,,wwsss"]*9 + [",,,,,,,,,,ssss"]*4,
        respawnEnemies=True
    ),
    

    "maze" : Location("Maze", "A confusing maze of corridors and rooms.",
        exits={"east": "forest"},
        scene=getMaze(width=60, height=50, enter=(59, 25), exit_=(30, 0), seed=1, complexity=1, spacing=2)) 
}
start = "home"
floor1 = Floor("Dungeon floor 1", "A dark and damp dungeon floor. The air is thick with the smell of decay.",1,locations,limit=10,player=player)
room0 = floor1.make_room()
floor1.visit(room0)
locations["dungeon"].doors[(7, 6)] = room0
