# Textova hra
#
#
#
#
#
#
#
#
#
import customtkinter as ctk
import tkinter as tk
import math
import time
from resources.tiles import tiles
from resources.tiles.makeGbTiles import uiPalette as palette
from Classes import *
from resources.enemies.eClasses import *
from places import player, locations, start
from PIL import Image, ImageTk

emptyScene = [",,,,,,,,,,"] * 9 # placeholder

# positions - everything is x, y (x = left to right, y = top to bottom), in one of two units:
#   spots = map pixels, 16 per tile: where the player and every entity stands (player.x, entity.y...)
#   tiles = which square of the scene: tx, ty = int(x // tile), int(y // tile) - for grid[x][y] and doors
# 1 tile = 16 spots
tile = 16
speed = 84                  # spots per SECOND (= 1.4 per frame at 60 fps), the same on every PC
walkTime = 0.13             # seconds per walking picture
idleTime = 0.5              # seconds per enemy / NPC picture
maxDt = 0.05                # a hiccup (dragging the window) can't move you more than 4 spots at once
reach = 24
hitbox = (4, 10, 12, 16)    # left, top, right, bottom spots
keymap = {"w": (0, -1), "up": (0, -1), "s": (0, 1), "down": (0, 1),
          "a": (-1, 0), "left": (-1, 0), "d": (1, 0), "right": (1, 0)}
startMarkers = "@&%"

# text on the map - there's no side panel anymore, everything is drawn on the canvas
messageTime = 4.0           # seconds a message stays in the corner (+ a bit for every letter)
toastTime = 2.5             # seconds a "+ Potion" / "+15 gold" popup stays
hurtTime = 0.18             # seconds something flashes red after a hit
hurtColor = (220, 40, 40, 255) # the red overlay
hpColors = ((0.5, "#6abe30"), (0.25, "#fbf236"), (0, "#d95763")) # health bar: over half green, then yellow, then red
hpBack = "#45283c"          # the empty part of a health bar
xpColor = "#5fcde4"         # the xp bar in the top-left box
hudBar = 40                 # how long the bars in the top-left box are, in tile pixels
lootOffsets = [(0, 0), (5, 3), (-5, 3), (0, 6)] # spots for the drops of 1 enemy, so they don't lie on top of each other
itemTextures = {"Potion": "potionRed", "Old ring": "ring", "Slime goo": "goo", "Stick": "stick", "Sword": "sword"}

class App(ctk.CTk):
    def __init__(self, game: Game):
        super().__init__(fg_color=palette[3])

        self.title("Hra")
        self.game = game
        self.player = game.player # your position lives here too: self.player.x, self.player.y (spots)

        self.scaling = ctk.ScalingTracker.get_window_scaling(self)
        res = self.winfo_screenwidth(), self.winfo_screenheight()
        self.resscale = 0.8

        # how many real pixels per tile pixel - the map is about half the screen high
        self.pixelscale = max(1, int(res[1] * self.resscale * 0.9 / 144))
        ps = self.pixelscale
        self.mapSize = (160 * ps, 144 * ps)
        # the window is just the map now (ctk multiplies the size by the scaling again, so divide first)
        self.geometry(f"{int(self.mapSize[0] / self.scaling)}x{int(self.mapSize[1] / self.scaling)}")
        self.resizable(False, False)

        # the map, size in real pixels so ctk doesnt scale
        self.canvas = tk.Canvas(self, width=self.mapSize[0], height=self.mapSize[1],
                                highlightthickness=0, bg=palette[3])
        self.canvas.pack()
        self.labelFont = ("Segoe UI", -3 * ps, "bold") # minus = size in real pixels, not points
        self.textFont = ("Segoe UI", -int(3.5 * ps))

        # keyboard
        self.keys = set()
        self.bind("<KeyPress>", lambda event: self.key(event, True))
        self.bind("<KeyRelease>", lambda event: self.key(event, False))
        self.bind("<FocusOut>", lambda event: self.keys.clear()) #alt-tab safety
        self.after(100, self.focus_force)

        self.images = {}      # cache
        self.time = 0.0       # seconds the game has been running, for the animations
        self.lastTick = time.perf_counter()
        self.idleStep = 0     # which enemy / NPC picture is showing
        self.facing = "Down"
        self.walking = False
        self.lastNearby = []
        self.hurt = {}        # character -> game time until it stops flashing red
        self.itemSpots = {}   # item lying on the ground -> (x, y) on the map, stays when you leave the place
        self.fullBag = None   # item you stand on but can't carry, so "bag full" shows once and not every frame
        self.message = None   # text in the bottom-right box, None = hidden
        self.messageUntil = 0
        self.toasts = []      # popups above the message: [(icon, text, until)]
        self.prompt = None    # hint line at the very bottom: "E  Talk to Elder"
        self.cornerArea = None # where the corner text is (real pixels), to see if you walked under it
        self.cornerTop = False # True = you're under it, so it's drawn in the top-right corner instead
        self.agroTile = None  # the tile you stood on when the agro map was last built
        self.respawnAreas = {} 

        self.write("WASD / arrows = walk,  E = talk / fight / open\nQ = drink a potion,  B = bag\n\n"
                   f"{game.current.name}\n{game.current.description}")
        self.load_place()
        self.refresh()
        self.after(10, self.tick)

    #=================================================================
    #map and movement
    def image(self, name, scale=None, hurt=False) -> ImageTk.PhotoImage:
        """a tile as a tkinter image - scale = other size (icons in the corner), hurt = with the red overlay"""
        scale = scale or self.pixelscale
        key = (name, scale, hurt)
        if key not in self.images:
            picture = tiles.getTile(name, scale)
            if hurt:
                red = Image.blend(picture, Image.new("RGBA", picture.size, hurtColor), 0.6)
                red.putalpha(picture.getchannel("A")) # red only where the picture is, not in the see-through corners
                picture = red
            self.images[key] = ImageTk.PhotoImage(picture)
        return self.images[key]
    
    def fit_window(self):
        place = self.game.current
        scene = place.scene if place.scene else emptyScene
        self.grid = tiles.getGrid(scene) # the same letters as grid[x][y] - use this one for everything else
        width, height = len(self.grid) * tile, len(self.grid[0]) * tile
        self.pixelscale = max(1, int(min(self.winfo_screenwidth(), self.winfo_screenheight()) * self.resscale * 0.9 / max(width, height)))
        self.mapSize = (width * self.pixelscale, height * self.pixelscale)
        self.canvas.configure(width=self.mapSize[0], height=self.mapSize[1])
        self.geometry(f"{int(self.mapSize[0] / self.scaling)}x{int(self.mapSize[1] / self.scaling)}")
        #self.labelFont = ("Segoe UI", -3 * self.pixelscale, "bold")
        #self.textFont = ("Segoe UI", -int(3.5 * self.pixelscale))

    def load_place(self, came_from=None, direction=None):
        place = self.game.current
        self.fit_window()
        ps = self.pixelscale
        self.scene = place.scene if place.scene else emptyScene # rows, only for drawing the picture
        self.grid = tiles.getGrid(self.scene) # the same letters as grid[x][y] - use this one for everything else
        self.width, self.height = len(self.grid) * tile, len(self.grid[0]) * tile

        self.canvas.delete("all")
        self.sceneImage = ImageTk.PhotoImage(tiles.getScene(self.scene, ps))
        self.canvas.create_image(0, 0, image=self.sceneImage, anchor="nw")
        self.agroLevels = [[0 for _ in column] for column in self.grid] # empty agro for starters, agroLevels[x][y]
        self.agroTile = None # -> tick() builds the real one straight away
        self.entities = {} # entity on the map -> its picture on the canvas
        self.plates = {}   # character on the map -> its name / level / health bar
        self.markers = {}  # NPC with a quest -> the ! / ? above its head
        if place.respawnEnemies and place not in self.respawnAreas.keys():
            self.respawnAreas[place] = [copy(entity) for entity in place.entities if isinstance(entity, Enemy)]
        if place.respawnEnemies and place in self.respawnAreas.keys() and len(place.entities) < 1: # respawn enemies if you left and came back
            for entity in self.respawnAreas[place]: # if the enemy is not already there, add it
                place.entities.append(copy(entity))
        for entity in place.entities:
            if entity.texture and entity.x is not None:
                self.entities[entity] = self.canvas.create_image(0, 0, anchor="nw")
                if isinstance(entity, Character): # chests don't get a name
                    self.plates[entity] = self.make_plate(entity)
                if getattr(entity, "quest", None): # enemies and chests don't have .quest, getattr gives None then
                    self.markers[entity] = self.canvas.create_image(0, 0, anchor="nw", tags="marker")
        for entity in self.entities:
            self.place_entity(entity)
        self.update_textures()
        self.update_markers()

        self.itemPictures = {} # item on the ground -> its picture
        self.draw_items()

        self.player.x, self.player.y = self.spawn(came_from, direction)
        self.playerPicture = self.canvas.create_image(0, 0, anchor="nw")
        self.make_hud()
        self.draw_player()
        self.draw_corner()

    def spawn(self, came_from, direction):
        place = self.game.current
        spots = []
        for (x, y), key in place.doors.items(): # door tile -> the spot right below it
            if key == came_from:
                spots.append((x * tile, (y + 1) * tile))
        if direction: # where you were in the old place, still in self.player.x / y
            x = min(max(self.player.x, 0), self.width - tile)
            y = min(max(self.player.y, 0), self.height - tile)
            x, y = {"north": (x, self.height - tile), "south": (x, 0),
                    "west": (self.width - tile, y), "east": (0, y)}[direction]
            spots.append((x, y))
            # the gap you walked out of can be wider than the one you walk into (dungeon 2 tiles, forest 1)
            # -> if the same spot is blocked, slide along the edge to the closest free one (up to 2 tiles)
            for slide in range(1, 2 * tile + 1):
                for d in (-slide, slide):
                    spots.append((x + d, y) if direction in ("north", "south") else (x, y + d))
        for x, column in enumerate(self.grid):
            for y, letter in enumerate(column):
                if letter in startMarkers:
                    spots.append((x * tile, y * tile))
        spots.append((self.width // 2 - tile // 2, self.height // 2 - tile // 2))
        for x, y in spots:
            if not self.blocked(x, y):
                return x, y
        return spots[-1]

    def edge(self, x, y) -> str | None:
        if y < 0: return "north"
        if y >= self.height: return "south"
        if x < 0: return "west"
        if x >= self.width: return "east"
        return None

    def blocked(self, x, y, dy=0, mover=None) -> bool:
        """would mover's feet (None = the player) bump into something if its picture's top-left were at x, y?"""
        left, top = x + hitbox[0], y + hitbox[1]
        right, bottom = x + hitbox[2] - 0.01, y + hitbox[3] - 0.01
        for px, py in ((left, top), (right, top), (left, bottom), (right, bottom)):
            side = self.edge(px, py)
            if side and (mover is not None or side not in self.game.current.exits): # only you can use exits
                return True
            # past an edge with an exit: check the tile on the edge, so you can only leave through a gap
            px, py = min(max(px, 0), self.width - 0.01), min(max(py, 0), self.height - 0.01)
            letter = self.grid[int(px // tile)][int(py // tile)]
            if letter in tiles.gbSolid or (letter == "L" and dy <= 0): # ledges: you can only jump down
                return True
        others = [e for e in self.entities if e is not mover] # entities stand in the way too (chests as well)
        if mover is not None:
            others.append(self.player) # and for an enemy, so do you
        for other in others:
            cx, cy = other.x, other.y
            if left < cx + hitbox[2] and right > cx + hitbox[0] and top < cy + hitbox[3] and bottom > cy + hitbox[1]:
                return True
        return False

    def move(self, dx, dy, step) -> bool:
        """try to move, returns False if something is in the way"""
        player = self.player
        if self.blocked(player.x + dx * step, player.y + dy * step, dy):
            return False
        player.x += dx * step
        player.y += dy * step
        return True

    def unstuck(self, dx, dy, step):
        x, y = self.player.x, self.player.y
        for offset in range(1, 7):
            for side in (1, -1):
                sx, sy = (0, side * offset) if dx else (side * offset, 0)
                if not self.blocked(x + sx, y + sy) and \
                   not self.blocked(x + sx + dx * step, y + sy + dy * step, dy):
                    self.move(side if dy else 0, side if dx else 0, step)
                    return

    def feet_tile(self, entity) -> tuple:
        """the tile (tx, ty) under the middle of someone's feet - the same spot the agro map uses for you"""
        return int((entity.x + tile / 2) // tile), int((entity.y + 13) // tile)

    def chase(self, enemy, dt):
        """move an enemy a little (speed x dt spots) towards the neighbour tile with the most agro = closer to you, around walls"""
        if not enemy.agro: # CHASES = False (mushrooms) -> stays where it is
            return
        agro = self.agroLevels
        width, height = len(agro), len(agro[0])
        tx, ty = self.feet_tile(enemy)
        if not (0 <= tx < width and 0 <= ty < height) or enemy.agro_range > agro[tx][ty]:
            return # not angry enough (yet)
        best, target = agro[tx][ty], None
        for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)]:
            nx, ny = tx + dx, ty + dy
            if not (0 <= nx < width and 0 <= ny < height):
                continue # past the edge of the map
            if dx and dy and (self.grid[nx][ty] in tiles.gbSolid or self.grid[tx][ny] in tiles.gbSolid):
                continue # no cutting diagonally past the corner of a wall
            if agro[nx][ny] > best:
                best, target = agro[nx][ny], (nx * tile, ny * tile)
        if target is None:
            return # it's on the best tile already (right next to you)
        # head for the spot where its picture would sit exactly on that tile - in any direction, not just 8
        dx, dy = target[0] - enemy.x, target[1] - enemy.y
        distance = math.sqrt(dx ** 2 + dy ** 2)
        step = min(enemy.speed * dt, distance) # don't overshoot
        mx, my = dx / distance * step, dy / distance * step
        moved = False
        if mx and not self.blocked(enemy.x + mx, enemy.y, 0, enemy): # x and y separately, so it slides along walls
            enemy.move(mx, 0)
            moved = True
        if my and not self.blocked(enemy.x, enemy.y + my, my, enemy):
            enemy.move(0, my)
            moved = True
        if moved:
            self.place_entity(enemy)

    def enemy_attack(self, enemy, dt):
        """an enemy close enough to you hits you every enemy.cd seconds - also ones that don't chase (mushrooms)"""
        player = self.player
        distance = math.sqrt((enemy.x - player.x) ** 2 + (enemy.y - player.y) ** 2) # spots, picture to picture
        if distance > enemy.attack_range * tile+tile: 
            return
        enemy.cd_counter += dt
        if enemy.cd_counter >= enemy.cd and distance < enemy.attack_range * tile:
            enemy.cd_counter = 0
            self.do(self.game.fightE2P, enemy, quiet=True)

    def tick(self):
        """the game loop - runs about 64 times per second on Windows, but everything uses dt so it doesn't matter"""
        now = time.perf_counter()
        dt = min(now - self.lastTick, maxDt)
        self.lastTick = now
        self.time += dt
        dx = 0
        dy = 0
        for key in self.keys:
            if key in keymap:
                dx += keymap[key][0]
                dy += keymap[key][1]
        dx = max(-1, min(1, dx))
        dy = max(-1, min(1, dy))

        self.walking = dx != 0 or dy != 0
        if self.walking:
            step = speed * dt                  # pixels per second x seconds = pixels this frame
            if dx and dy:
                step /= math.sqrt(2)           # diagonal isn't faster
            if dx and not self.move(dx, 0, step) and not dy:
                self.unstuck(dx, 0, step)
            if dy and not self.move(0, dy, step) and not dx:
                self.unstuck(0, dy, step)
            self.facing = "Left" if dx < 0 else "Right" if dx > 0 else "Up" if dy < 0 else "Down"
            self.check_exits()

        # enemies: a new agro map when you step onto another tile (or every idleTime),
        # then every enemy moves a little - every frame, so they move as smoothly as you do
        idleStep = int(self.time / idleTime)
        playerTile = self.feet_tile(self.player)
        if playerTile != self.agroTile or idleStep != self.idleStep:
            self.agroTile = playerTile
            self.agroLevels = self.player.build_Aggro_level(self.grid, self.nearby()) # agroLevels[x][y], in tiles
        place = self.game.current
        for entity in list(self.entities): # list() = a copy, a hit can change self.entities
            if isinstance(entity, Enemy):
                self.chase(entity, dt)
                self.enemy_attack(entity, dt)
            if self.game.current is not place:
                break # you fainted -> the old place's enemies stop here

        self.draw_player()
        self.check_pickups()
        self.dodge_corner()
        if idleStep != self.idleStep: # enemies / NPCs: next animation picture every idleTime seconds
            self.idleStep = idleStep
            self.update_textures()
            self.update_markers()
        nearby = self.nearby()
        if nearby != self.lastNearby: # walked up to someone (or away) -> update the hint in the corner
            self.lastNearby = nearby
            self.refresh()
        self.expire_corner()
        self.after(10, self.tick)

    def draw_player(self):
        name = f"player{self.facing}"
        if self.walking:
            name += ["", "Walk1", "", "Walk2"][int(self.time / walkTime) % 4] # idle, walk1, idle, walk2
        ps = self.pixelscale
        player = self.player
        hurt = self.time < self.hurt.get(player, 0)
        self.canvas.itemconfigure(self.playerPicture, image=self.image(name, hurt=hurt))
        self.canvas.coords(self.playerPicture, int(player.x * ps), int(player.y * ps))
        # whoever stands lower on the screen is drawn in front
        items = [(player.y, self.playerPicture)] + [(e.y, item) for e, item in self.entities.items()]
        for _, item in sorted(items):
            self.canvas.tag_raise(item)
        self.canvas.tag_raise("marker") # quest markers on top of everything...
        for character, item in self.markers.items(): # ...except when you stand right where one floats
            if abs(player.x - character.x) < 9 and character.y - 27 < player.y < character.y - 1:
                self.canvas.tag_raise(self.playerPicture, item)
        self.canvas.tag_raise("ui")     # names and health bars over all pictures
        self.canvas.tag_raise("corner") # the text in the corner over everything

    def place_entity(self, entity):
        """put an entity's picture (+ its name plate and quest marker) where entity.x / entity.y say - call it after moving it"""
        ps = self.pixelscale
        x, y = int(entity.x * ps), int(entity.y * ps) # spots -> real pixels
        self.canvas.coords(self.entities[entity], x, y)
        if entity in self.markers:
            self.canvas.coords(self.markers[entity], x, y - 11 * ps)
        if entity in self.plates:
            high = entity in self.markers and self.quest_marker(entity) is not None # name goes above the ! / ?
            self.place_plate(self.plates[entity], x, y, high)

    def update_textures(self):
        """show the right animation picture of every entity (an opened chest also gets a new texture)"""
        for entity, item in self.entities.items():
            names = tiles.getFrameNames(entity.texture)
            hurt = self.time < self.hurt.get(entity, 0)
            self.canvas.itemconfigure(item, image=self.image(names[self.idleStep % len(names)], hurt=hurt))

    def flash(self, character):
        """red overlay for a moment after a hit"""
        self.hurt[character] = self.time + hurtTime
        self.update_textures()
        self.after(int(hurtTime * 1000) + 20, self.update_textures) # back to normal (the player is redrawn every frame anyway)

    def quest_marker(self, character) -> str | None:
        """! = has a quest for you, grey ? = quest is running, yellow ? = quest done, go talk to them"""
        quest = character.quest
        if quest is None or quest.done:
            return None
        if not quest.accepted:
            return "questNew"
        return "questReady" if quest.is_complete(self.game.player) else "questWait"

    def update_markers(self):
        for character, item in self.markers.items():
            marker = self.quest_marker(character)
            if marker is None:
                self.canvas.itemconfigure(item, state="hidden")
            else:
                names = tiles.getFrameNames(marker)
                self.canvas.itemconfigure(item, image=self.image(names[self.idleStep % len(names)]), state="normal")

    def check_exits(self):
        """walked off the edge of the map or into a door?"""
        place = self.game.current
        fx, fy = self.player.x + tile / 2, self.player.y + 13 # middle of the feet
        side = self.edge(fx, fy)
        if side in place.exits:
            self.travel(place.exits[side], side)
            return
        door = place.doors.get((int(fx // tile), int(fy // tile)))
        if door:
            self.travel(door, None)

    def travel(self, key, direction):
        came_from = next(k for k, p in self.game.locations.items() if p is self.game.current)
        text = self.game.enter(key)
        self.load_place(came_from, direction)
        self.write(text) # the name of the place pops up in the corner
        self.refresh()

    def nearby(self):
        """entities close enough to talk to / fight / open"""
        fx, fy = self.player.x + tile / 2, self.player.y + 13 # middle of your feet
        return [e for e in self.entities
                if math.sqrt((e.x + tile / 2 - fx) ** 2 + (e.y + 13 - fy) ** 2) < reach]

    def interaction(self, entity):
        """what E does with an entity: (hint text, game function)"""
        if isinstance(entity, Enemy):
            return f"Fight {entity.name}", self.game.fightP2E
        if isinstance(entity, Container):
            return f"Open {entity.name}", self.game.open
        return f"Talk to {entity.name}", self.game.talk

    def effect(self, name, x, y, delay=120):
        """play an effect animation (like poof1, poof2) once at map position x, y"""
        frames = tiles.getFrameNames(name)
        item = self.canvas.create_image(x * self.pixelscale, y * self.pixelscale, anchor="nw")
        for i, frame in enumerate(frames):
            self.after(i * delay, lambda f=frame: self.canvas.itemconfigure(item, image=self.image(f)))
        self.after(len(frames) * delay, lambda: self.canvas.delete(item))

    #=================================================================
    #name plates and health bars
    def make_plate(self, character) -> dict:
        """the canvas pieces above someone's head: name (+ level), and a health bar if they can get hurt"""
        tag = f"plate{id(character)}" # all pieces share this tag, so one delete() removes the whole plate
        plate = {"tag": tag, "hp": 0,
                 "shadow": self.canvas.create_text(0, 0, font=self.labelFont, fill=palette[3], anchor="s", tags=("ui", tag)),
                 "name": self.canvas.create_text(0, 0, font=self.labelFont, fill=palette[0], anchor="s", tags=("ui", tag))}
        if not isinstance(character, NPC): # NPCs can't be hurt -> no bar
            plate["border"] = self.canvas.create_rectangle(0, 0, 0, 0, fill=palette[3], width=0, tags=("ui", tag))
            plate["back"] = self.canvas.create_rectangle(0, 0, 0, 0, fill=hpBack, width=0, tags=("ui", tag))
            plate["fill"] = self.canvas.create_rectangle(0, 0, 0, 0, width=0, tags=("ui", tag))
        self.update_plate(character, plate)
        return plate

    def update_plate(self, character, plate):
        """new name / level text and health bar length"""
        text = character.name if isinstance(character, NPC) else f"{character.name}  Lv {character.level}"
        self.canvas.itemconfigure(plate["name"], text=text)
        self.canvas.itemconfigure(plate["shadow"], text=text)
        if "fill" in plate:
            fraction = max(character.health, 0) / max(character.max_health or character.health, 1)
            plate["hp"] = round(12 * fraction) # whole tile pixels only, so it stays pixel art
            if character.health > 0 and plate["hp"] == 0:
                plate["hp"] = 1 # almost dead still shows a sliver
            self.canvas.itemconfigure(plate["fill"], fill=self.hp_color(fraction), state="normal" if plate["hp"] else "hidden")

    def hp_color(self, fraction) -> str:
        """green over half, yellow over a quarter, red below (hpColors)"""
        return next((color for limit, color in hpColors if fraction > limit), hpColors[-1][1])

    def place_plate(self, plate, x, y, high=False):
        """move a plate above a picture whose top-left corner is at x, y (real pixels)"""
        ps = self.pixelscale
        top = y - 11 * ps if high else y
        if "fill" in plate: # the bar: 14 x 4 tile pixels with a dark border, right above the head
            self.canvas.coords(plate["border"], x + 1 * ps, top - 4 * ps, x + 15 * ps, top)
            self.canvas.coords(plate["back"], x + 2 * ps, top - 3 * ps, x + 14 * ps, top - 1 * ps)
            self.canvas.coords(plate["fill"], x + 2 * ps, top - 3 * ps, x + (2 + plate["hp"]) * ps, top - 1 * ps)
            top -= 5 * ps
        shadow = max(1, ps // 2)
        self.canvas.coords(plate["shadow"], x + 8 * ps + shadow, top + shadow)
        self.canvas.coords(plate["name"], x + 8 * ps, top)

    #=================================================================
    #your stats in the top-left corner
    def make_hud(self):
        """the dark box in the top-left: name + level, health bar with numbers, thin xp bar (all in tile pixels x ps)"""
        ps = self.pixelscale
        canvas = self.canvas
        def bar(x1, y1, x2, y2, color):
            return canvas.create_rectangle(x1 * ps, y1 * ps, x2 * ps, y2 * ps, fill=color, width=0, tags=("ui", "hud"))
        def text(x, y, anchor, font):
            return canvas.create_text(x * ps, y * ps, anchor=anchor, font=font, fill=palette[0], tags=("ui", "hud"))
        smallFont = ("Segoe UI", -int(2.5 * ps))
        canvas.create_rectangle(2 * ps, 2 * ps, (8 + hudBar + 14) * ps, 22 * ps, fill=palette[3],
                                outline=palette[1], width=max(1, ps // 2), tags=("ui", "hud"))
        self.hud = {"name": text(5, 2.5, "nw", self.labelFont),
                    "hpBack": bar(5, 9, 5 + hudBar, 13, hpBack),
                    "hpFill": bar(5, 9, 5 + hudBar, 13, hpColors[0][1]),
                    "hpText": text(7 + hudBar, 11, "w", smallFont),
                    "xpBack": bar(5, 16, 5 + hudBar, 18, hpBack),
                    "xpFill": bar(5, 16, 5, 18, xpColor),
                    "xpText": text(7 + hudBar, 17, "w", smallFont)}
        self.update_hud()

    def update_hud(self):
        """new numbers and bar lengths in the top-left box"""
        player = self.game.player
        ps = self.pixelscale
        canvas = self.canvas
        fraction = max(player.health, 0) / max(player.max_health, 1)
        hp = round(hudBar * fraction) # whole tile pixels, like the bars above the enemies
        xp = round(hudBar * player.xp / (player.level * 10))
        canvas.itemconfigure(self.hud["name"], text=f"{player.name}  Lv {player.level}")
        canvas.coords(self.hud["hpFill"], 5 * ps, 9 * ps, (5 + hp) * ps, 13 * ps)
        canvas.itemconfigure(self.hud["hpFill"], fill=self.hp_color(fraction), state="normal" if hp else "hidden")
        canvas.itemconfigure(self.hud["hpText"], text=f"{max(player.health, 0)}/{player.max_health}")
        canvas.coords(self.hud["xpFill"], 5 * ps, 16 * ps, (5 + xp) * ps, 18 * ps)
        canvas.itemconfigure(self.hud["xpFill"], state="normal" if xp else "hidden")
        canvas.itemconfigure(self.hud["xpText"], text=f"{player.xp}/{player.level * 10} xp")

    #=================================================================
    #items on the ground
    def item_texture(self, item) -> str:
        """which picture an item uses - its own .texture if it ever gets one, else by name, else by type"""
        name = getattr(item, "texture", None) or itemTextures.get(item.name)
        if name in tiles.gbTiles:
            return name
        if isinstance(item, Weapon):
            return "sword"
        if isinstance(item, Potion):
            return "potionRed"
        return "spark" # something shiny is lying there

    def free_spot(self) -> tuple:
        """a tile for an item that doesn't have a spot yet - sand first (things wash up there), else near the middle"""
        place = self.game.current
        taken = {(int(e.x // tile), int(e.y // tile)) for e in self.entities} # tiles, like the grid
        taken |= {(int(x // tile), int(y // tile)) for item, (x, y) in self.itemSpots.items() if item in place.items}
        middle = (len(self.grid) / 2, len(self.grid[0]) / 2)
        spots = []
        for x, column in enumerate(self.grid):
            for y, letter in enumerate(column):
                if letter not in tiles.gbSolid and letter not in startMarkers + "L" and (x, y) not in taken \
                   and (x, y) not in place.doors:
                    spots.append((letter != "s", abs(x - middle[0]) + abs(y - middle[1]), x, y))
        if not spots:
            return self.width // 2 - tile // 2, self.height // 2 - tile // 2
        _, _, x, y = min(spots)
        return x * tile, y * tile # tile -> spots

    def draw_items(self):
        """pictures for the items on the ground - new ones get a picture, taken ones lose it"""
        place = self.game.current
        ps = self.pixelscale
        for item in place.items:
            if item not in self.itemSpots:
                self.itemSpots[item] = self.free_spot()
            if item not in self.itemPictures:
                x, y = self.itemSpots[item]
                self.itemPictures[item] = self.canvas.create_image(x * ps, y * ps, anchor="nw", tags="item",
                                                                   image=self.image(self.item_texture(item)))
        for item in list(self.itemPictures):
            if item not in place.items:
                self.canvas.delete(self.itemPictures.pop(item))

    def check_pickups(self):
        """walked over an item -> pick it up"""
        left, top = self.player.x + hitbox[0], self.player.y + hitbox[1]
        right, bottom = self.player.x + hitbox[2], self.player.y + hitbox[3]
        touching = None
        for item in self.itemPictures:
            ix, iy = self.itemSpots[item]
            if left < ix + 12 and right > ix + 4 and top < iy + 14 and bottom > iy + 6: # middle of the item picture
                touching = item
                break
        if touching is None:
            self.fullBag = None
        elif touching is not self.fullBag:
            self.do(self.game.take, touching, quiet=True) # the popup in the corner is enough
            if touching in self.game.current.items: # still lying there -> the bag is full
                self.fullBag = touching
                self.write("Your bag is full.")

    #=================================================================
    #keyboard and text in the corner
    def key(self, event, down):
        key = event.keysym.lower()
        if down:
            if key not in self.keys: # only once per press, not again while it's held
                self.press(key)
            self.keys.add(key)
        else:
            self.keys.discard(key)

    def press(self, key):
        """keys that do something once: E = talk / fight / open, Q = potion, B = bag, in a shop 1-9 = buy, X = sell"""
        game = self.game
        place = game.current
        player = game.player
        if key == "e":
            nearby = self.nearby()
            if nearby:
                text, function = self.interaction(nearby[0])
                self.do(function, nearby[0])
        elif key == "q":
            usable = [item for item in player.inventory if item.usable]
            if usable:
                self.do(game.use, usable[0])
            else:
                self.write("You have nothing to drink.")
        elif key == "b":
            self.write(f"{player.name}  Lv {player.level}  HP {player.health}/{player.max_health}  "
                       f"XP {player.xp}/{player.level * 10}  Gold {player.balance}\n{game.bag()}")
        elif isinstance(place, Shop) and key.isdigit() and 0 < int(key) <= len(place.stock):
            self.do(game.buy, place.stock[int(key) - 1])
        elif isinstance(place, Shop) and key == "x": # sell all loot (not weapons, not potions)
            loot = [item for item in player.inventory
                    if item.sellable and not item.usable and not isinstance(item, Weapon)]
            if loot:
                self.do(lambda items: "\n".join(game.sell(item) for item in items), loot)
            else:
                self.write("You have no loot to sell.")

    def write(self, text):
        """show text in the box in the bottom-right corner - it hides itself after a while"""
        self.message = text
        self.messageUntil = self.time + messageTime + len(text) * 0.03
        self.draw_corner()

    def toast(self, icon, text):
        """a small popup above the message: "+ Potion", "+15 gold"..."""
        self.toasts.append((icon, text, self.time + toastTime))
        self.toasts = self.toasts[-6:] # 6 at most
        self.draw_corner()

    def expire_corner(self):
        """hide the message and popups whose time is up"""
        old = len(self.toasts), self.message
        self.toasts = [toast for toast in self.toasts if toast[2] > self.time]
        if self.message and self.time > self.messageUntil:
            self.message = None
        if (len(self.toasts), self.message) != old:
            self.draw_corner()

    def draw_corner(self):
        """the bottom-right corner message box, popups"""
        ps = self.pixelscale
        canvas = self.canvas
        canvas.delete("corner")
        right, bottom = self.mapSize[0] - 2 * ps, self.mapSize[1] - 2 * ps
        pad = 2 * ps
        boxes = [] # (text, icon, box color, text color)
        if self.prompt:
            boxes.append((self.prompt, None, palette[2], palette[0]))
        if self.message:
            boxes.append((self.message, None, palette[0], palette[3]))
        for icon, text, until in reversed(self.toasts): # newest closest to the message
            boxes.append((text, icon, palette[3], palette[0]))
        for text, icon, boxColor, textColor in boxes:
            label = canvas.create_text(right - pad, bottom - pad, text=text, anchor="se", font=self.textFont,
                                       fill=textColor, width=int(self.mapSize[0] * 0.55), tags="corner") # 55 %: never reaches the top-left box
            x1, y1, x2, y2 = canvas.bbox(label)
            if icon:
                picture = self.image(icon, scale=max(1, ps // 2))
                canvas.create_image(x1 - ps, (y1 + y2) // 2, image=picture, anchor="e", tags="corner")
                x1 -= picture.width() + ps
            box = canvas.create_rectangle(x1 - pad, y1 - pad, x2 + pad, y2 + pad, fill=boxColor,
                                          outline=palette[3] if boxColor != palette[3] else palette[1],
                                          width=max(1, ps // 2), tags="corner")
            canvas.tag_lower(box, label) # the box behind its text and icon
            bottom = y1 - pad - ps # the next box goes above this one
        self.cornerArea = canvas.bbox("corner") # None when there's nothing
        if self.cornerTop and self.cornerArea:
            canvas.move("corner", 0, 2 * ps - self.cornerArea[1]) # the same stack, moved up to the top-right corner
        canvas.tag_raise("corner")

    def dodge_corner(self):
        """walked under the corner text -> it jumps to the top-right corner (and back when you leave), so it never hides you"""
        ps = self.pixelscale
        area = self.cornerArea # always where it would be at the bottom
        x, y = self.player.x * ps, self.player.y * ps
        under = area is not None and x + 16 * ps > area[0] and x < area[2] \
                and y + 16 * ps > area[1] and y < area[3]
        if under != self.cornerTop:
            self.cornerTop = under
            self.draw_corner()

    #=================================================================
    #actions
    def snapshot(self) -> dict:
        """what the player has right now, to see what an action changed"""
        player = self.game.player
        return {"gold": player.balance, "level": player.level, "items": list(player.inventory), "hp": player.health,
                "xp": sum(level * 10 for level in range(1, player.level)) + player.xp} # all xp ever, levels included

    def show_changes(self, before):
        """popups for everything you got (or lost): items, gold, xp, level"""
        now = self.snapshot()
        for item in now["items"]:
            if not any(item is old for old in before["items"]):
                self.toast(self.item_texture(item), f"+ {item.name}")
        for item in before["items"]:
            if not any(item is new for new in now["items"]):
                self.toast(self.item_texture(item), f"- {item.name}")
        if now["gold"] != before["gold"]:
            self.toast("coin", f"{now['gold'] - before['gold']:+} gold") # :+ = always a sign, +15 / -10
        if now["xp"] > before["xp"]:
            self.toast("spark", f"+{now['xp'] - before['xp']} xp")
        if now["level"] > before["level"]:
            self.toast("heart", f"Level up!  Lv {now['level']}")
        if now["hp"] < before["hp"]: # got hit (fainting fills it back up, so that doesn't count)
            self.toast("heart", f"-{before['hp'] - now['hp']} HP")

    def do(self, function, argument, quiet=False):
        """E or a key was pressed (or you walked over an item) - run the game action and show what happened"""
        place = self.game.current
        player = self.game.player
        before = self.snapshot()
        target = argument if isinstance(argument, Character) else None
        targetHealth = target.health if target else 0
        playerHealth = player.health
        text = function() if argument is None else function(argument)
        if not quiet or self.game.current is not place: # "You fainted..." always shows
            self.write(text)
        died = []
        for entity, item in list(self.entities.items()): # enemies that died disappear in a puff of smoke
            if entity not in place.entities:
                self.canvas.delete(item)
                del self.entities[entity]
                if entity in self.plates:
                    self.canvas.delete(self.plates.pop(entity)["tag"])
                self.effect("poof", entity.x, entity.y)
                died.append(entity)
        if self.game.current is not place: # fainted -> woke up somewhere else
            self.load_place()
        else:
            if died: # its loot lands where it died
                x, y = died[0].x, died[0].y
                new = [item for item in place.items if item not in self.itemSpots]
                for i, item in enumerate(new):
                    dx, dy = lootOffsets[i % len(lootOffsets)]
                    self.itemSpots[item] = (x + dx, y + dy)
            self.draw_items()
            if target in self.entities and target.health < targetHealth:
                self.flash(target)
            if player.health < playerHealth:
                self.flash(player)
        self.update_textures() # an opened chest shows chestOpen right away
        self.update_markers() # talking / picking something up can change a quest
        self.show_changes(before)
        self.lastNearby = self.nearby()
        self.refresh()

    def refresh(self):
        """update everything that shows numbers or depends on where you stand: plates, bars, the hint line"""
        game = self.game
        place = game.current
        for character, plate in self.plates.items():
            self.update_plate(character, plate)
            self.place_entity(character) # a finished quest moves the name back down
        self.update_hud()

        hints = []
        nearby = [e for e in self.nearby() if not (isinstance(e, Container) and e.is_empty())]
        if nearby:
            text, function = self.interaction(nearby[0])
            hints.append(f"E  {text}")
        if isinstance(place, Shop):
            stock = "   ".join(f"{i + 1}  {item.name} {item.value}g" for i, item in enumerate(place.stock[:9]))
            hints.append(f"{stock}   X  sell loot")
        self.prompt = "\n".join(hints) if hints else None
        self.draw_corner()


game = Game(player, locations, start)
app = App(game)
app.mainloop()
