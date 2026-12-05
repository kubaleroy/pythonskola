from copy import copy
from Classes import *
from resources.enemies.eClasses import *
from resources.tiles.tiles import gbTile as tile
from random import randint, choice, sample
from resources.tiles.textures import *
from resources.levels.mazes import getMaze
from items import *


# quests
lost_ring = Quest("Lost ring", "Find the elder's ring somewhere by the lake.", required_item="Old ring",
                  reward_gold=30, reward_xp=10, reward_item=copy(potion))
bat_wing = Quest("Bat wing", "The wizard wants a bat wing. Bats live in the Depths.", required_item="Bat wing",
                 reward_gold=20, reward_xp=15, reward_item=copy(elixir))
warden_quest = Quest("The Warden", "Go down through the portal and defeat the Hollow Warden on floor 5.",
                     required_kill="Hollow Warden", reward_gold=300, reward_xp=100, reward_item=copy(blaster))
quests = [lost_ring, bat_wing, warden_quest]

player = Player("Hero", inventory=[copy(pistol), copy(potion), copy(potion)], conversations=[], health=40, attack=10, defense=10,
                inventory_space=10, balance=30, max_health=40, maxAgroLevel=20)
player.inventory.equip(player.inventory.items[0])

# entities
elder = NPC("Elder", ["Ah, hello there!", "Slimes live in the forest up north.", "Watch out for the crab by the lake.",
                      "The old portal north of the forest leads down into the Depths."],
            quest=lost_ring, texture="elder", x=7 * tile, y=6 * tile)
wizard = NPC("Wizard", ["Hm? A bat wing would help my research...", "Magic is just math that glows.",
                        "The Warden below feeds on the dark. Bring light. And bullets."],
             quest=bat_wing, texture="wizard", x=1 * tile, y=5 * tile)
shopkeeper = NPC("Shopkeeper", ["Welcome! Have a look.", "Guns, potions, all fresh!"],
                 texture="shopkeeper", x=4 * tile, y=2 * tile)
smith = NPC("Smith", ["Bring me your gun, I'll make it sing.", "Every upgrade: +15% damage. Three at most.",
                      "Steel from the Depths? Best there is."],
            texture="smith", x=7 * tile, y=2 * tile)
guard = NPC("Guard", ["Five floors down, the Warden waits.", "Every room locks until it is clean. Be ready.",
                      "Floors get meaner the deeper you go. Buy a better gun first."],
            quest=warden_quest, texture="guard", x=2 * tile, y=4 * tile)
slime1 = Slime(x=6 * tile, y=2 * tile)
slime2 = Slime(x=5 * tile, y=5 * tile)
crab = Crab(name="Angry crab", x=7 * tile, y=6 * tile)
dungeon_chest = Container("Chest", items=[copy(potion)], gold=20, texture="chest", open_texture="chestOpen",
                          x=2 * tile, y=6 * tile)
maze_chest = Container("Maze chest", items=[copy(elixir), copy(big_potion)], gold=80, texture="chest",
                       open_texture="chestOpen", x=19 * tile, y=1 * tile)

def GetRandomEnemy(level: int = 1, x: float = None, y: float = None) -> Enemy:
    enemy_classes = [Slime, Bat, Mushroom, Crab, Goblin, Skeleton, Ghost, KingSlime]
    enemy_class = choice(enemy_classes)
    return enemy_class(level=level, x=x, y=y)

arenaSpots = sample([(x, y) for x in range(2, 10) for y in range(9)], 2)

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
        entities=[elder, wizard],
        scene=["TTTT=TTTTT",
               ",^^^=,^^^,",
               ",eee=,eee,",
               ",|D|=,|oD,",
               ",,=,=,,,=,",
               ",,=======,",
               ",*,,=,S,,,",
               "T,,@=,,,*T",
               "TTTT=TTTTT"]),

    "shop": Shop("Shop", "Shelves full of potions and guns. The shopkeeper sells, the smith upgrades guns.",
        exits={"south": "village"},
        stock=[potion, big_potion, bombs, elixir, inventory_upgrade, sword, revolver, shotgun, rifle, blaster],
        entities=[shopkeeper, smith],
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
        respawnEnemies=True,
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

    "dungeon": Location("Dungeon gate", "Cold stone walls and flickering torches. A portal swirls, leading down into the Depths.",
        exits={"south": "forest"},
        entities=[guard, dungeon_chest],
        scene=["VWWWWWWWWV",
               "VB!BBBB!BV",
               "V........V",
               "V.c....b.V",
               "V..:.....V",
               "V.....:..V",
               "V......O.V",
               "V...%....V",
               "VVVV..VVVV"]),
    "arena": Location("Arena", "A large open space. Monsters keep coming back here.",
        exits={"west": "forest"},
        entities=[GetRandomEnemy(level=randint(1, 5), x=x * tile, y=y * tile) for x, y in arenaSpots],
        scene=[",,,,,,,,,wwsss"]*9 + [",,,,,,,,,,ssss"]*4,
        respawnEnemies=True
    ),

    "maze" : Location("Maze", "A confusing maze of corridors. Someone hid a chest at the far end.",
        exits={"east": "forest"},
        entities=[maze_chest],
        scene=getMaze(width=41, height=31, enter=(40, 16), exit_=(20, 0), seed=1, complexity=1, spacing=2))
}
start = "home"
