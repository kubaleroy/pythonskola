# Hra - full Claude edition
#
# a Game Boy style action RPG: village hub + a dungeon run ("the Depths") with a boss
# main.py = the App: drawing, input, combat, camera, rooms
# menus.py = title / pause / controls / game over screens
#
import customtkinter as ctk
import tkinter as tk
import math
import time
import random as rnd   # Classes has a random() function, so a different name
import importlib
import traceback
from copy import copy
from PIL import Image, ImageTk, ImageFilter, ImageChops
from resources.tiles import tiles
from resources.tiles.makeGbTiles import uiPalette as palette
from Classes import *
from resources.enemies.eClasses import *
import places
import items
import dungeon
import save
import perks
from props import Breakable, Shrine, Merchant, Pickup
from sound import Audio
from menus import Menus

tile = 16
view = (15, 11)       # most tiles you see at once, bigger maps scroll
speed = 84
walkTime = 0.13
idleTime = 0.5
maxDt = 0.05
reach = 24
startMarkers = "@&%"
arrows = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}

messageTime = 4.0
toastTime = 2.5
hurtTime = 0.18
hurtColor = (220, 40, 40, 255)
invulnerableTime = 0.7   # after the player gets hit
meleeTime = 0.4          # seconds between melee hits
spikeTime = 0.8
floatTime = 0.8          # damage numbers
hpColors = ((0.5, "#6abe30"), (0.25, "#fbf236"), (0, "#d95763"))
hpBack = "#45283c"
xpColor = "#5fcde4"
bossColor = "#b040ff"
hudBar = 40
lootOffsets = [(0, 0), (5, 3), (-5, 3), (0, 6)]
itemTextures = {"Potion": "potionRed", "Old ring": "ring", "Slime goo": "goo", "Stick": "stick", "Sword": "sword",
                "Bone": "boneSpin1", "Bat wing": "bat1", "Goblin dagger": "sword", "Crab claw": "crab1",
                "Mushroom": "mushroom1", "Slime crown": "kingSlime1", "White Sheets": "ghost1"}
spinning = ("boneSpin", "magicBolt", "orbRed", "orbBlue", "orbGreen", "orbPurple")  # animated, not rotated
potionNames = ("Potion", "Mushroom", "Big potion")

# new: dash, bombs, pick-ups, status effects, elites
dashSpeed = 3.2          # times walking speed
dashTime = 0.16
dashCooldown = 0.75
shakeMargin = 4          # how far (in game pixels) the camera may shake past the map edge
bombFlight = 0.35        # seconds in the air
fuseTime = 0.9
bombRange = 4 * tile
blastRadius = 1.8 * tile
pickupLife = 20.0
magnetRange = (2 * tile, 7 * tile)    # without / with the Magnet perk
tints = {"hurt": ((220, 40, 40, 255), 0.6), "elite": ((255, 200, 40, 255), 0.4), "poison": ((90, 210, 60, 255), 0.45),
         "burn": ((255, 120, 30, 255), 0.45), "slow": ((90, 170, 255, 255), 0.4)}
statusRules = {"poison": (3.0, 0.7), "burn": (1.6, 0.35), "slow": (1.5, 0)}   # seconds, damage every ... seconds
statusShots = {"orbGreen": "poison", "slimeShot": "poison", "fireball": "burn", "magicBolt": "slow", "iceShard": "slow"}
statusColors = {"poison": "#6abe30", "burn": "#ff8a1a", "slow": "#5fcde4"}
eliteKinds = {"swift": "Swift", "armored": "Armored", "explosive": "Explosive", "splitting": "Splitting"}
particleColors = {"slime": "#78d060", "kingSlime": "#78d060", "bat": "#8a64b8", "skeleton": "#e8e0d0", "ghost": "#d8e8f8",
                  "goblin": "#88c048", "crab": "#e05038", "mushroom": "#e04838", "imp": "#e85838", "darkMage": "#8a64b8",
                  "warden": "#b040ff", "crate": "#a8724e", "barrel": "#84543a", "player": "#d95763"}


class App(ctk.CTk, Menus):
    def __init__(self):
        super().__init__(fg_color=palette[3])
        self.title("Hra - the Depths")
        self.settings = save.load_settings()
        self.controls = self.settings["controls"]
        self.audio = Audio(self.settings["volume"], self.settings["muted"])
        self.protocol("WM_DELETE_WINDOW", self.quit_game)

        self.scaling = ctk.ScalingTracker.get_window_scaling(self)
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.ps = max(2, int(min(sw * 0.85 / (view[0] * tile), sh * 0.78 / (view[1] * tile))))
        self.pixelscale = self.ps
        self.uiScale = max(1, int(self.ps * 2 / 3))
        self.labelFont = ("Segoe UI", -3 * self.ps, "bold")
        self.textFont = ("Segoe UI", -int(3.5 * self.ps))
        self.smallFont = ("Segoe UI", -int(2.6 * self.ps))
        self.bigFont = ("Segoe UI Black", -12 * self.ps, "bold")
        self.menuFont = ("Segoe UI", -5 * self.ps, "bold")

        self.canvas = tk.Canvas(self, highlightthickness=0, bg=palette[3], xscrollincrement=1, yscrollincrement=1)
        self.canvas.pack()
        self.resizable(False, False)

        # input
        self.keys = set()
        self.bind("<KeyPress>", lambda event: self.key(event, True))
        self.bind("<KeyRelease>", lambda event: self.key(event, False))
        self.bind("<FocusOut>", lambda event: (self.keys.clear(), setattr(self, "mouseDown", False)))
        self.canvas.bind("<Button-1>", self.click)
        self.canvas.bind("<ButtonRelease-1>", lambda event: setattr(self, "mouseDown", False))
        self.canvas.bind("<Motion>", self.mouse_move)
        self.canvas.bind("<B1-Motion>", self.mouse_move)
        self.canvas.bind("<MouseWheel>", lambda event: self.swap_weapon(-1 if event.delta > 0 else 1))
        self.after(100, self.focus_force)

        self.images = {}
        self.time = 0.0
        self.lastTick = time.perf_counter()
        self.mouse = None          # mouse position in world pixels
        self.mouseDown = False
        self.mouseTime = -10.0     # last time the mouse aimed
        self.mode = "title"
        self.game = None
        self.cam = (0, 0)
        self.debug = False
        self.showMap = True
        self.records = save.load_records()
        self.set_view(10, 9)
        self.open_title()
        self.after(10, self.tick)

    # ---------- setup ----------
    def new_game(self):
        importlib.reload(places)   # fresh world
        self.game = Game(places.player, places.locations, places.start)
        self.game.all_quests = places.quests
        self.player = self.game.player
        self.player.bombs = 2
        self.reset_state()
        self.apply_modifiers()

    def reset_state(self):
        self.idleStep = 0
        self.facing = "Down"
        self.walking = False
        self.lastNearby = []
        self.hurt = {}
        self.itemSpots = {}
        self.fullBag = None
        self.message = None
        self.messageUntil = 0
        self.toasts = []
        self.prompt = None
        self.cornerArea = None
        self.cornerTop = False
        self.agroTile = None
        self.respawnAreas = {}
        self.inventoryOpen = False
        self.currentInventory = None
        self.inShop = False
        self.projectiles = {}
        self.floaters = []
        self.invulnerable = 0.0
        self.meleeReady = 0.0
        self.spikeReady = 0.0
        self.aim = math.pi / 2
        self.run = None            # {"floor", "start"} while in the Depths
        self.play_time = 0.0
        self.boss = None
        self.hud = None
        self.stats = {"kills": 0, "floors": 0}
        self.perks = []            # perk keys for this run
        self.secondWind = True     # Second wind perk, once per floor
        self.dashUntil = 0.0
        self.dashReady = 0.0
        self.dashDir = (0, 1)
        self.shakeUntil = 0.0
        self.shakePower = 0
        self.status = {}           # "poison" / "burn" / "slow" -> until
        self.statusTick = {}
        self.liveBombs = []
        self.pickups = {}          # Pickup -> canvas item
        self.particles = []
        self.trader = None         # the shop you buy from / sell to

    def start_playing(self, text=None):
        self.mode = "play"
        self.load_place()
        self.write(text or "WASD = walk, mouse = aim + shoot, E = talk / hit / open\n"
                           "R = reload, Q = potion, Tab = weapon, B = bag, Esc = menu\n\n"
                           f"{self.game.current.name}\n{self.game.current.description}")
        self.refresh()

    def set_view(self, width, height):
        # canvas = what you see, the map can be bigger and scrolls
        self.mapSize = (width * tile * self.ps, height * tile * self.ps)
        self.canvas.configure(width=self.mapSize[0], height=self.mapSize[1])
        self.geometry(f"{int(self.mapSize[0] / self.scaling)}x{int(self.mapSize[1] / self.scaling)}")

    def image(self, name, scale=None, hurt=False, angle=0, flip=False, tint=None) -> ImageTk.PhotoImage:
        scale = scale or self.ps
        tint = "hurt" if hurt else tint
        key = (name, scale, tint, angle, flip)
        if key not in self.images:
            picture = tiles.getTile(name, 1)
            if flip:
                picture = picture.transpose(Image.FLIP_LEFT_RIGHT)
            if angle:
                picture = picture.rotate(angle, resample=Image.NEAREST)
            if tint == "elite":   # elites get a gold outline
                alpha = picture.getchannel("A")
                rim = Image.new("RGBA", picture.size, tints["elite"][0])
                rim.putalpha(ImageChops.subtract(alpha.filter(ImageFilter.MaxFilter(3)), alpha))
                picture = Image.alpha_composite(rim, picture)
                tint = None
            picture = picture.resize((tile * scale, tile * scale), Image.NEAREST)
            if tint:
                color, amount = tints[tint]
                tinted = Image.blend(picture, Image.new("RGBA", picture.size, color), amount)
                tinted.putalpha(picture.getchannel("A"))
                picture = tinted
            self.images[key] = ImageTk.PhotoImage(picture)
        return self.images[key]

    # ---------- camera ----------
    def pin(self, tag):
        # screen items (hud, menus) are drawn at screen coords, this moves them to where the camera looks
        self.canvas.move(tag, self.cam[0], self.cam[1])

    def update_camera(self, force=False):
        ps = self.ps
        width, height = self.width * ps, self.height * ps
        x = int((self.player.x + 8) * ps - self.mapSize[0] / 2)
        y = int((self.player.y + 8) * ps - self.mapSize[1] / 2)
        x = max(0, min(x, width - self.mapSize[0]))
        y = max(0, min(y, height - self.mapSize[1]))
        if self.time < self.shakeUntil:   # explosions and hits shake the screen
            power = min(self.shakePower, shakeMargin) * ps
            x += rnd.randint(-power, power)
            y += rnd.randint(-power, power)
        dx, dy = x - self.cam[0], y - self.cam[1]
        if dx or dy or force:
            self.canvas.xview_scroll(dx, "units")
            self.canvas.yview_scroll(dy, "units")
            self.canvas.move("screen", dx, dy)
            self.cam = (x, y)

    def screen_to_world(self, event) -> tuple:
        return self.canvas.canvasx(event.x) / self.ps, self.canvas.canvasy(event.y) / self.ps

    # ---------- places ----------
    def load_place(self, came_from=None, direction=None):
        place = self.game.current
        self.close_inventory()
        ps = self.ps
        self.scene = place.scene
        self.grid = tiles.getGrid(self.scene)
        self.width, self.height = len(self.grid) * tile, len(self.grid[0]) * tile
        self.set_view(min(len(self.grid), view[0]), min(len(self.grid[0]), view[1]))

        self.canvas.delete("all")
        m = shakeMargin * ps    # a little extra room around the map, so the camera can shake
        self.canvas.configure(scrollregion=(-m, -m, self.width * ps + m, self.height * ps + m))
        self.canvas.xview_moveto(0)
        self.canvas.yview_moveto(0)
        self.canvas.xview_scroll(m, "units")
        self.canvas.yview_scroll(m, "units")
        self.cam = (0, 0)
        self.pickups = {}
        self.particles = []
        self.liveBombs = []
        self.status = {}
        self.sceneImage = ImageTk.PhotoImage(tiles.getScene(self.scene, ps))
        self.sceneItem = self.canvas.create_image(0, 0, image=self.sceneImage, anchor="nw")
        self.agroLevels = [[0 for _ in column] for column in self.grid]
        self.agroTile = None
        self.entities = {}
        self.plates = {}
        self.markers = {}
        self.projectiles = {}
        self.floaters = []
        self.bars = {}
        self.portalItem = None
        self.boss = None
        self.hud = None
        if place.respawnEnemies and place not in self.respawnAreas.keys():
            self.respawnAreas[place] = [copy(entity) for entity in place.entities if isinstance(entity, Enemy)]
        if place.respawnEnemies and place in self.respawnAreas.keys() and not any(isinstance(e, Enemy) for e in place.entities):
            for entity in self.respawnAreas[place]:
                place.entities.append(copy(entity))
        for entity in place.entities:
            self.show_entity(entity)
        self.update_textures()
        self.update_markers()

        self.itemPictures = {}
        self.draw_items()

        self.player.x, self.player.y = self.spawn(came_from, direction)
        self.gunPicture = self.canvas.create_image(0, 0, anchor="center")
        self.playerPicture = self.canvas.create_image(0, 0, anchor="nw")
        self.crosshair = self.canvas.create_image(-100, -100, image=self.image("crosshair"), anchor="center", tags="cross")
        if isinstance(place, dungeon.Floor):
            for room in place.rooms:      # coming back from a save: locked rooms start fresh
                room.active = False
            if place.portal:
                self.show_portal()
        self.make_hud()
        self.draw_player()
        self.update_camera(force=True)
        self.draw_corner()
        self.update_minimap()
        self.play_music()

    def play_music(self):
        place = self.game.current
        if isinstance(place, dungeon.Floor):
            fighting = place.boss and any(room.kind == "boss" and room.active for room in place.rooms)
            self.audio.music("boss" if fighting else "dungeon")
        else:
            self.audio.music("hub")

    def shake(self, power=2, seconds=0.25):
        self.shakePower = max(power, self.shakePower if self.time < self.shakeUntil else 0)
        self.shakeUntil = max(self.shakeUntil, self.time + seconds)

    def difficulty(self) -> tuple:
        return save.difficultyRules[self.settings.get("difficulty", "Normal")]

    def apply_modifiers(self):
        # difficulty + perks that change the player
        player = self.player
        player.damage_taken = self.difficulty()[0] * 0.85 ** self.perks.count("armor")
        player.crit_chance = crit_chance * (3 if "crit" in self.perks else 1)

    def prepare_enemy(self, enemy):
        # once per enemy: difficulty health, and in the Depths some become elites
        if getattr(enemy, "prepared", False):
            return
        enemy.prepared = True
        enemy.elite = None
        hp = self.difficulty()[1]
        enemy.health = enemy.max_health = max(1, int(enemy.max_health * hp))
        floor = getattr(self.game.current, "number", 0)
        if not isinstance(self.game.current, dungeon.Floor) or enemy.size > 1 or getattr(enemy, "minion", False):
            return
        if rnd.random() < 0.05 + 0.018 * min(floor, 8) + self.difficulty()[2]:
            kind = rnd.choice(list(eliteKinds))
            enemy.elite = kind
            enemy.name = f"{eliteKinds[kind]} {enemy.name.lower()}"
            enemy.health = enemy.max_health = int(enemy.max_health * (2.6 if kind == "armored" else 1.8))
            enemy.xp *= 3
            enemy.gold *= 3
            if kind == "swift":
                enemy.speed *= 1.6
                enemy.cd *= 0.65

    def show_entity(self, entity):
        if not entity.texture or entity.x is None or entity in self.entities:
            return
        if isinstance(entity, Enemy):
            self.prepare_enemy(entity)
        self.entities[entity] = self.canvas.create_image(0, 0, anchor="nw")
        entity.lastHealth = getattr(entity, "health", 0)
        if isinstance(entity, Character):
            self.plates[entity] = self.make_plate(entity)
        if getattr(entity, "quest", None):
            self.markers[entity] = self.canvas.create_image(0, 0, anchor="nw", tags="marker")
        self.place_entity(entity)

    def add_entity(self, entity):
        self.game.current.entities.append(entity)
        self.show_entity(entity)
        self.update_textures()

    def spawn(self, came_from, direction):
        place = self.game.current
        spots = []
        for (x, y), key in place.doors.items():
            if key == came_from:
                spots.append((x * tile, (y + 1) * tile))
        if direction:
            x = min(max(self.player.x, 0), self.width - tile)
            y = min(max(self.player.y, 0), self.height - tile)
            x, y = {"north": (x, self.height - tile), "south": (x, 0),
                    "west": (self.width - tile, y), "east": (0, y)}[direction]
            spots.append((x, y))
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

    def box(self, entity) -> tuple:
        # hitbox offsets, the boss is 2x bigger
        s = getattr(entity, "size", 1)
        return 4 * s, 10 * s + 6 * (s - 1), 12 * s, 16 * s

    def center(self, entity) -> tuple:
        s = getattr(entity, "size", 1)
        return entity.x + 8 * s, entity.y + 9 * s + 3 * (s - 1)

    def blocked(self, x, y, dy=0, mover=None) -> bool:
        box = self.box(mover or self.player)
        left, top = x + box[0], y + box[1]
        right, bottom = x + box[2] - 0.01, y + box[3] - 0.01
        for px, py in ((left, top), (right, top), (left, bottom), (right, bottom), ((left + right) / 2, top), ((left + right) / 2, bottom)):
            side = self.edge(px, py)
            if side and (mover is not None or side not in self.game.current.exits):
                return True
            px, py = min(max(px, 0), self.width - 0.01), min(max(py, 0), self.height - 0.01)
            letter = self.grid[int(px // tile)][int(py // tile)]
            if letter in tiles.gbSolid or (letter == "L" and dy <= 0):
                return True
        others = [e for e in self.entities if e is not mover]
        if mover is not None:
            others.append(self.player)
        for other in others:
            ob = self.box(other)
            cx, cy = other.x, other.y
            if left < cx + ob[2] and right > cx + ob[0] and top < cy + ob[3] and bottom > cy + ob[1]:
                return True
        return False

    def solid_at(self, x, y) -> bool:
        tx, ty = int(x // tile), int(y // tile)
        if not (0 <= tx < len(self.grid) and 0 <= ty < len(self.grid[0])):
            return True
        return self.grid[tx][ty] in tiles.gbSolid

    def line_of_sight(self, a, b) -> bool:
        distance = math.hypot(b[0] - a[0], b[1] - a[1])
        steps = max(1, int(distance / 6))
        for i in range(1, steps):
            if self.solid_at(a[0] + (b[0] - a[0]) * i / steps, a[1] + (b[1] - a[1]) * i / steps):
                return False
        return True

    def move(self, dx, dy, step) -> bool:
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
        s = getattr(entity, "size", 1)
        return int((entity.x + tile * s / 2) // tile), int((entity.y + 13 * s) // tile)

    # ---------- enemies ----------
    def chase(self, enemy, dt):
        if not enemy.agro:
            return
        agro = self.agroLevels
        enemy.update_idle(dt)
        top3 = []
        width, height = len(agro), len(agro[0])
        speedMultiplier = 1.0
        tx, ty = self.feet_tile(enemy)
        ox, oy = (enemy.size - 1) * tile / 2, (enemy.size - 1) * tile  # big enemies stand on the tile with their feet
        if not (0 <= tx < width and 0 <= ty < height) or enemy.agro_range > agro[tx][ty]:
            if enemy.idle_for > enemy.idle_time:
                enemy.reset_idle()
                near = self.game.current.get_free_tiles(area=(tx - 3, ty - 3, tx + 3, ty + 3))
                if not near:
                    return
                enemy.chase_cache = choice(near)
                target = (enemy.chase_cache[0] * tile - ox, enemy.chase_cache[1] * tile - oy)
                speedMultiplier = 0.5
            elif enemy.chase_cache is not None:
                if enemy.update_idle_walk(dt):
                    enemy.reset_idle()
                    enemy.chase_cache = None
                    return
                enemy.reset_idle()
                target = (enemy.chase_cache[0] * tile - ox, enemy.chase_cache[1] * tile - oy)
                speedMultiplier = 0.5
            else:
                return
        else:
            enemy.reset_idle()
            enemy.chase_cache = None
            best, target = agro[tx][ty], None
            if enemy.ranged:
                diff = max(enemy.attack_range - 1, 1)
                best = self.range_logic(diff, best)
            else:
                diff = 0
            for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)]:
                nx, ny = tx + dx, ty + dy
                if not (0 <= nx < width and 0 <= ny < height):
                    continue
                if dx and dy and (self.grid[nx][ty] in tiles.gbSolid or self.grid[tx][ny] in tiles.gbSolid):
                    continue
                value = self.range_logic(diff, agro[nx][ny])
                if value > best or (value == best and not enemy.ranged):  # ranged only moves to a strictly better tile
                    top3.append((value, (nx * tile - ox, ny * tile - oy)))
                    if len(top3) > 3:
                        top3.pop(0)
                    best, target = value, (nx * tile - ox, ny * tile - oy)
            if target is None:
                return
            rint = enemy.rand(dt)
            if enemy.ranged:
                rint = 0
                if self.range_logic(diff, agro[tx][ty]) >= top3[-1][0]:  # [0] is the value, [1] the position
                    return
            if rint < len(top3) and top3:
                target = top3[-1 - rint][1]
        self.step_enemy(enemy, target, enemy.speed * dt * speedMultiplier)

    def step_enemy(self, enemy, target, step):
        dx, dy = target[0] - enemy.x, target[1] - enemy.y
        distance = math.sqrt(dx ** 2 + dy ** 2)
        if distance == 0:
            return False
        step = min(step, distance)
        mx, my = dx / distance * step, dy / distance * step
        moved = False
        if mx and not self.blocked(enemy.x + mx, enemy.y, 0, enemy):
            enemy.move(mx, 0)
            moved = True
        if my and not self.blocked(enemy.x, enemy.y + my, my, enemy):
            enemy.move(0, my)
            moved = True
        if moved:
            self.place_entity(enemy)
        return moved

    def range_logic(self, diff, input):
        mx = self.player.maxAgroLevel
        return int(mx - diff - abs(mx - diff - input))

    def enemy_attack(self, enemy, dt):
        start = self.center(enemy)
        end = self.center(self.player)
        distance = math.hypot(end[0] - start[0], end[1] - start[1])
        enemy.cd_counter = min(enemy.cd_counter + dt, enemy.cd)
        if enemy.shot:
            # ranged: shoot when the player is in range and visible
            if enemy.cd_counter >= enemy.cd and distance < enemy.attack_range * tile and self.line_of_sight(start, end):
                enemy.cd_counter = 0
                angle = math.atan2(end[1] - start[1], end[0] - start[0])
                shot = enemy.shot
                for i in range(shot["count"]):
                    spread = (i - (shot["count"] - 1) / 2) * shot["spread"]
                    self.enemy_shot(enemy, angle + spread, shot["speed"], shot["texture"])
                self.audio.play("enemyShoot")
            return
        # melee only when touching, not from attack_range tiles away
        if distance < 13 * enemy.size and enemy.cd_counter >= enemy.cd:
            enemy.cd_counter = 0
            self.hit_player(lambda: self.game.fightE2P(enemy))

    def enemy_shot(self, enemy, angle, speed, texture, power=None):
        x, y = self.center(enemy)
        projectile = Projectile(texture, texture, x, y, speed, (math.cos(angle), math.sin(angle)),
                                damage=power or enemy.power, expire_in=4, owner=enemy)
        self.place_projectile(projectile)

    def hit_player(self, function) -> bool:
        # True if the hit landed
        if self.time < self.invulnerable or self.game.dead:
            return False
        self.invulnerable = self.time + invulnerableTime
        self.audio.play("hurt")
        self.shake(2, 0.2)
        self.burst(self.player, 4)
        self.do(function, None, quiet=True)
        return True

    def hurt_player(self, amount, sound="hurt"):
        # damage without an attacker (spikes)
        if self.time < self.invulnerable or self.game.dead:
            return
        player = self.player
        self.invulnerable = self.time + invulnerableTime
        amount = max(1, round(amount * getattr(player, "damage_taken", 1.0)))
        player.health -= amount
        self.game.hits.append((player, amount, False))
        self.audio.play(sound)
        self.flash(player)
        if player.health <= 0:
            player.health = 0
            self.game.dead = True
        self.update_hud()

    def add_status(self, kind):
        seconds, tick = statusRules[kind]
        if kind not in self.status:
            self.statusTick[kind] = self.time + tick
            self.write({"poison": "You are poisoned!", "burn": "You are on fire!", "slow": "You feel slow..."}[kind])
        self.status[kind] = self.time + seconds

    def update_status(self):
        # poison and burn hurt a little, over and over, without i-frames
        player = self.player
        for kind, until in list(self.status.items()):
            if self.time > until:
                del self.status[kind]
                continue
            seconds, tick = statusRules[kind]
            if tick and self.time >= self.statusTick[kind]:
                self.statusTick[kind] = self.time + tick
                floor = getattr(self.game.current, "number", 1)
                amount = max(1, round((1 + floor // 2) * getattr(player, "damage_taken", 1.0)))
                player.health -= amount
                self.game.hits.append((player, amount, False))
                self.audio.play(kind)
                if player.health <= 0:
                    player.health = 0
                    self.game.dead = True

    def boss_update(self, boss, dt):
        if getattr(boss, "dash", None):
            vx, vy, left = boss.dash
            boss.dash = (vx, vy, left - dt) if left > dt else None
            self.step_enemy(boss, (boss.x + vx, boss.y + vy), math.hypot(vx, vy) * dt)
            return
        bx, by = self.center(boss)
        px, py = self.center(self.player)
        for action in boss.think(dt, math.atan2(py - by, px - bx)):
            if action[0] == "shot":
                self.enemy_shot(boss, action[1], action[2], action[3], power=int(boss.power * 0.8))
            elif action[0] == "summon":
                self.audio.play("roar")
                self.write(f"{boss.name} calls for help!")
                spots = self.game.current.get_free_tiles(area=(int(bx // tile) - 3, int(by // tile) - 3, int(bx // tile) + 3, int(by // tile) + 3))
                rnd.shuffle(spots)
                for x, y in spots[:action[1]]:
                    minion = rnd.choice([Skeleton, Bat, Imp])(level=max(1, boss.level - 3), x=x * tile, y=y * tile)
                    minion.minion = True     # never an elite
                    if not self.blocked(minion.x, minion.y, 0, minion):
                        self.add_entity(minion)
                        self.effect("poof", minion.x, minion.y)
            elif action[0] == "charge":
                self.audio.play("roar")
                self.shake(3, 0.5)
                boss.dash = (math.cos(action[1]) * 170, math.sin(action[1]) * 170, 0.7)
        if boss.phase2() and not getattr(boss, "angry", False):
            boss.angry = True
            self.write(f"{boss.name} is furious!")
            self.audio.play("roar")

    # ---------- main loop ----------
    def tick(self):
        now = time.perf_counter()
        dt = min(now - self.lastTick, maxDt)
        self.lastTick = now
        try:
            self.audio.update()
            if self.mode == "play":
                self.time += dt
                self.play_time += dt
                self.update_game(dt)
            elif self.mode == "title":
                self.animate_title(dt)
        except Exception:
            traceback.print_exc()   # keep the game running, print what went wrong
        self.after(10, self.tick)

    def move_input(self) -> tuple:
        dx = dy = 0
        directions = dict(arrows)
        for name in arrows:
            directions[self.controls[name]] = arrows[name]
        for key in self.keys:
            if key in directions:
                dx += directions[key][0]
                dy += directions[key][1]
        return max(-1, min(1, dx)), max(-1, min(1, dy))

    def walk_speed(self) -> float:
        multiplier = 1.15 if "speed" in self.perks else 1.0
        if "slow" in self.status:
            multiplier *= 0.6
        return speed * multiplier

    def dash(self):
        if self.time < self.dashReady or self.inventoryOpen:
            return
        dx, dy = self.move_input()
        if not dx and not dy:
            dx, dy = arrows[self.facing.lower()]
        length = math.hypot(dx, dy)
        self.dashDir = (dx / length, dy / length)
        self.dashUntil = self.time + dashTime
        self.dashReady = self.time + dashCooldown * (0.65 if "speed" in self.perks else 1)
        self.invulnerable = max(self.invulnerable, self.time + dashTime + 0.08)
        self.audio.play("dash")
        self.effect("poof", self.player.x, self.player.y + 4, delay=60)

    def update_game(self, dt):
        dx, dy = self.move_input()
        if self.inventoryOpen:
            dx = dy = 0
        dashing = self.time < self.dashUntil
        if dashing:
            dx, dy = self.dashDir
        self.walking = dx != 0 or dy != 0
        if self.walking:
            step = self.walk_speed() * dt * (dashSpeed if dashing else 1)
            if dx and dy and not dashing:
                step /= math.sqrt(2)
            if dx and not self.move(dx, 0, step) and not dy:
                self.unstuck(dx, 0, step)
            if dy and not self.move(0, dy, step) and not dx:
                self.unstuck(0, dy, step)
            if not dashing:
                self.facing = "Left" if dx < 0 else "Right" if dx > 0 else "Up" if dy < 0 else "Down"
            if self.check_exits():
                return
        self.update_gun(dt)
        self.update_status()
        self.update_bombs(dt)
        self.update_pickups(dt)
        self.update_particles(dt)

        idleStep = int(self.time / idleTime)
        playerTile = self.feet_tile(self.player)
        if playerTile != self.agroTile or idleStep != self.idleStep:
            if playerTile != self.agroTile:
                self.update_minimap(playerTile)
            self.agroTile = playerTile
            self.agroLevels = self.player.build_Aggro_level(self.grid, self.nearby())
            if self.debug:
                self.draw_debug_overlay()
        place = self.game.current
        for entity in list(self.entities):
            if isinstance(entity, Enemy) and entity in place.entities:
                if isinstance(entity, Warden):
                    self.boss_update(entity, dt)
                if not getattr(entity, "dash", None):
                    self.chase(entity, dt)
                self.enemy_attack(entity, dt)
            if self.game.current is not place or self.game.dead:
                break
        self.move_projectiles(dt)
        self.show_hits()
        if isinstance(place, dungeon.Floor):
            self.update_rooms()
            if self.check_portal():
                return
        elif self.grid[playerTile[0]][min(playerTile[1], len(self.grid[0]) - 1)] == "O":
            self.start_run()
            return
        self.check_spikes(playerTile)

        self.draw_player()
        self.update_camera()
        self.canvas.tag_raise("projectile")
        self.check_pickups()
        self.dodge_corner()
        if idleStep != self.idleStep:
            self.idleStep = idleStep
            self.update_textures()
            self.update_markers()
        nearby = self.nearby()
        if nearby != self.lastNearby:
            self.lastNearby = nearby
            self.refresh()
        self.expire_corner()
        self.update_floaters(dt)
        self.update_hud()
        self.raise_screen()
        if self.game.dead and "secondWind" in self.perks and self.secondWind:
            self.secondWind = False      # the perk saves you once per floor
            self.game.dead = False
            self.player.health = 1
            self.invulnerable = self.time + 1.5
            self.status = {}
            self.audio.play("shrine")
            self.toast("potionRed", "Second wind!")
            self.write("Second wind! You get back up with 1 HP.")
        if self.game.dead:
            self.game_over()

    def raise_screen(self):
        canvas = self.canvas
        for tag in ("debug", "float", "hud", "minimap", "corner", "inventory", "cross", "menu"):
            canvas.tag_raise(tag)

    # ---------- shooting ----------
    def gun(self):
        item = self.player.inventory.equipped_item
        return item if isinstance(item, Gun) else None

    def update_gun(self, dt):
        gun = self.gun()
        for item in self.player.inventory.items:
            if isinstance(item, Gun) and item.update(dt, 1.6 if "reload" in self.perks else 1.0) and item is gun:
                self.audio.play("reload")
        if gun is None or self.inventoryOpen:
            return
        if self.mouseDown and self.mouse:
            px, py = self.center(self.player)
            self.aim = math.atan2(self.mouse[1] - py, self.mouse[0] - px)
            self.mouseTime = self.time
            self.fire(gun)
        elif self.controls["shoot"] in self.keys:
            target = self.closest_enemy()
            if target is not None:
                tx, ty = self.center(target)
                px, py = self.center(self.player)
                self.aim = math.atan2(ty - py, tx - px)
            else:
                self.aim = math.atan2(*reversed(arrows[self.facing.lower()]))
            self.fire(gun)
        elif self.time - self.mouseTime > 1.0:
            self.aim = math.atan2(*reversed(arrows[self.facing.lower()]))

    def fire(self, gun):
        if gun.current_ammo <= 0 and gun.reloading <= 0:
            gun.reload()
        if not gun.ready():
            return
        direction = (math.cos(self.aim), math.sin(self.aim))
        power = self.gun_power(gun)
        for projectile in gun.shoot_projectiles(direction=direction, owner=self.player):
            projectile.damage = round(projectile.damage * power)
            projectile.pierce += self.perks.count("pierce")
            projectile.bounces = 1 if "ricochet" in self.perks else 0
            self.place_projectile(projectile)
        if "firerate" in self.perks:
            gun.cooldown *= 0.8
        if "ammo" in self.perks and rnd.random() < 0.25:   # Deep pockets: this shot was free
            gun.current_ammo += 1
            gun.reloading = 0.0
        self.audio.play(gun.sound)
        px, py = self.center(self.player)
        self.effect("muzzleFlash", px + direction[0] * 12 - 8, py + direction[1] * 12 - 8, delay=50,
                    angle=-round(math.degrees(self.aim) / 15) * 15)
        if abs(direction[0]) > abs(direction[1]):
            self.facing = "Right" if direction[0] > 0 else "Left"
        else:
            self.facing = "Down" if direction[1] > 0 else "Up"
        if gun.reloading > 0:
            self.audio.play("empty")

    def gun_power(self, gun) -> float:
        # smith upgrades and the Sharp shooter perk
        return (1 + 0.15 * getattr(gun, "upgrade", 0)) * (1 + 0.2 * self.perks.count("damage"))

    def closest_enemy(self):
        best, bestDistance = None, 10 * tile
        start = self.center(self.player)
        for entity in self.entities:
            if isinstance(entity, Enemy):
                end = self.center(entity)
                distance = math.hypot(end[0] - start[0], end[1] - start[1])
                if distance < bestDistance and self.line_of_sight(start, end):
                    best, bestDistance = entity, distance
        return best

    def projectile_frame(self, projectile) -> tuple:
        name = projectile.texture
        if name in spinning:
            frames = tiles.getFrameNames(name)
            return frames[int(self.time * 10) % len(frames)], 0
        direction = projectile.direction
        return name, -round(math.degrees(math.atan2(direction[1], direction[0])) / 15) * 15

    def projectile_scale(self, projectile) -> int:
        return self.ps if projectile.hostile else max(1, self.ps * 3 // 4)

    def place_projectile(self, projectile):
        ps = self.ps
        name, angle = self.projectile_frame(projectile)
        self.projectiles[projectile] = self.canvas.create_image(projectile.x * ps, projectile.y * ps, anchor="center", tags="projectile",
                                                                image=self.image(name, scale=self.projectile_scale(projectile), angle=angle))

    def move_projectiles(self, dt):
        ps = self.ps
        player = self.player
        for projectile in list(self.projectiles):
            if not projectile.active:
                self.canvas.delete(self.projectiles.pop(projectile))
                continue
            projectile.update(dt)
            if projectile.hostile:
                px, py = self.center(player)
                if math.hypot(projectile.x - px, projectile.y - py) < 6 and self.time >= self.invulnerable:
                    projectile.expire()
                    if self.hit_player(lambda p=projectile: self.game.fightE2P(p.owner, p)):
                        kind = statusShots.get(projectile.texture)
                        if kind and not self.game.dead:
                            self.add_status(kind)
            else:
                for prop in [e for e in self.entities if isinstance(e, Breakable)]:
                    if math.hypot(projectile.x - prop.x - 8, projectile.y - prop.y - 9) < 7:
                        projectile.expire()
                        self.break_prop(prop)
                        break
                for entity in list(self.entities):
                    if isinstance(entity, Enemy) and entity.health > 0 and entity not in projectile.hits:
                        ex, ey = self.center(entity)
                        if math.hypot(projectile.x - ex, projectile.y - ey) < 7 * entity.size + 1:
                            self.do(lambda e=entity: self.game.shootP2E(e, projectile), None, quiet=True)
                            self.audio.play("hit")
                            self.burst(entity, 3, projectile.direction)
                            self.knockback(entity, projectile.direction)
                            if not projectile.active:
                                break
            if self.solid_at(projectile.x, projectile.y):
                if getattr(projectile, "bounces", 0) > 0 and projectile.active:
                    self.bounce(projectile, dt)
                else:
                    projectile.expire()
            if projectile in self.projectiles:
                item = self.projectiles[projectile]
                self.canvas.coords(item, int(projectile.x * ps), int(projectile.y * ps))
                if projectile.texture in spinning:
                    name, angle = self.projectile_frame(projectile)
                    self.canvas.itemconfigure(item, image=self.image(name, scale=self.projectile_scale(projectile)))

    def bounce(self, projectile, dt):
        # Ricochet perk: flip the part of the direction that hit the wall
        projectile.bounces -= 1
        dx, dy = projectile.direction
        back = projectile.speed * dt
        x, y = projectile.x - dx * back, projectile.y - dy * back
        if self.solid_at(x + dx * back, y):
            dx = -dx
        if self.solid_at(x, y + dy * back):
            dy = -dy
        projectile.direction = (dx, dy)
        projectile.x, projectile.y = x, y
        projectile.hits = []
        if projectile in self.projectiles:
            name, angle = self.projectile_frame(projectile)
            self.canvas.itemconfigure(self.projectiles[projectile], image=self.image(name, scale=self.projectile_scale(projectile), angle=angle))

    def knockback(self, enemy, direction):
        if enemy.size > 1 or enemy not in self.entities:
            return
        for _ in range(3):
            if not self.blocked(enemy.x + direction[0], enemy.y + direction[1], direction[1], enemy):
                enemy.move(direction[0], direction[1])
        self.place_entity(enemy)

    def swap_weapon(self, way=1):
        if self.mode != "play" or self.inventoryOpen:
            return
        inventory = self.player.inventory
        weapons = [item for item in inventory.items if isinstance(item, Weapon)]
        if not weapons:
            return
        index = weapons.index(inventory.equipped_item) if inventory.equipped_item in weapons else -1
        inventory.equip(weapons[(index + way) % len(weapons)])
        self.audio.play("select")
        self.toast(self.item_texture(inventory.equipped_item), inventory.equipped_item.name)
        self.update_hud()

    def drink_potion(self):
        for name in potionNames:
            for item in self.player.inventory.items:
                if item.name == name:
                    if self.player.health >= self.player.max_health:
                        self.write("You are already at full health.")
                        return
                    self.do(self.game.use, item)
                    self.audio.play("heal")
                    return
        self.write("No potions left. The shop sells them.")

    def melee(self, enemy):
        if self.time < self.meleeReady:
            return
        self.meleeReady = self.time + meleeTime
        self.audio.play("swing")
        x, y = self.center(enemy)
        self.effect("slash", x - 8, y - 8, delay=60)
        self.do(self.game.fightP2E, enemy)

    # ---------- particles ----------
    def burst(self, target, count=4, direction=None):
        # little squares fly out when something gets hit, in its own color
        if len(self.particles) > 160 or target.x is None:
            return
        name = (target.texture or "player").rstrip("0123456789") if target is not self.player else "player"
        color = particleColors.get(name, "#d95763")
        x, y = self.center(target)
        size = max(1, self.ps // 2) * (2 if getattr(target, "size", 1) > 1 else 1)
        for _ in range(count):
            angle = rnd.uniform(0, 2 * math.pi)
            if direction:
                angle = math.atan2(direction[1], direction[0]) + rnd.uniform(-0.9, 0.9)
            power = rnd.uniform(30, 80)
            item = self.canvas.create_rectangle(0, 0, size, size, fill=color, width=0, tags="particle")
            self.particles.append([item, x, y, math.cos(angle) * power, math.sin(angle) * power - 30, self.time + rnd.uniform(0.25, 0.5)])

    def update_particles(self, dt):
        ps = self.ps
        for particle in list(self.particles):
            item, x, y, vx, vy, until = particle
            if self.time > until:
                self.canvas.delete(item)
                self.particles.remove(particle)
                continue
            vy += 260 * dt    # gravity
            x, y = x + vx * dt, y + vy * dt
            particle[1:5] = [x, y, vx, vy]
            self.canvas.coords(item, x * ps, y * ps, x * ps + max(1, ps // 2), y * ps + max(1, ps // 2))
        self.canvas.tag_raise("particle")

    # ---------- pick-ups on the floor ----------
    def drop(self, kind, amount, x, y):
        pickup = Pickup(kind, amount, x + rnd.uniform(-5, 5), y + rnd.uniform(-5, 5))
        scale = max(1, self.ps * 2 // 3)
        self.pickups[pickup] = self.canvas.create_image(0, 0, anchor="center", image=self.image(pickup.texture, scale=scale), tags="pickup")
        self.canvas.tag_raise(self.pickups[pickup], self.sceneItem)
        self.place_pickup(pickup)

    def drop_loot(self, x, y, chance=1.0):
        # coins, sometimes a heart (more often when you are hurt)
        floor = max(1, getattr(self.game.current, "number", 1))
        if rnd.random() < 0.45 * chance:
            for _ in range(rnd.randint(1, 3)):
                self.drop("coin", rnd.randint(1, 2 + floor), x, y)
        low = self.player.health < self.player.max_health * 0.4
        if rnd.random() < (0.3 if low else 0.12) * chance:
            self.drop("heart", 5 + floor * 2, x, y)

    def place_pickup(self, pickup):
        ps = self.ps
        lift = math.sin(pickup.age * 5) * 1.5
        self.canvas.coords(self.pickups[pickup], int(pickup.x * ps), int((pickup.y + lift) * ps))
        blink = pickup.age > pickupLife - 3 and int(pickup.age * 8) % 2
        self.canvas.itemconfigure(self.pickups[pickup], state="hidden" if blink else "normal")

    def update_pickups(self, dt):
        px, py = self.center(self.player)
        reach_ = magnetRange[1] if "magnet" in self.perks else magnetRange[0]
        for pickup in list(self.pickups):
            pickup.age += dt
            distance = math.hypot(px - pickup.x, py - pickup.y)
            if distance < 7:
                self.collect(pickup)
                continue
            if pickup.age > pickupLife:
                self.canvas.delete(self.pickups.pop(pickup))
                continue
            if distance < reach_ and pickup.age > 0.3:   # flies to you
                pull = min(distance, (60 + 240 * (1 - distance / reach_)) * dt)
                pickup.x += (px - pickup.x) / distance * pull
                pickup.y += (py - pickup.y) / distance * pull
            self.place_pickup(pickup)

    def collect(self, pickup):
        player = self.player
        self.canvas.delete(self.pickups.pop(pickup))
        if pickup.kind == "coin":
            player.balance += pickup.amount
            self.audio.play("coin")
            self.float_text(f"+{pickup.amount}", pickup.x, pickup.y, "#fbf236")
        elif pickup.kind == "heart":
            player.heal(pickup.amount)
            self.audio.play("heal")
            self.float_text(f"+{pickup.amount}", pickup.x, pickup.y, "#6abe30")
        else:
            player.bombs = getattr(player, "bombs", 0) + pickup.amount
            self.audio.play("pickup")
            self.float_text("+1 bomb", pickup.x, pickup.y, palette[0])
        self.update_hud()

    def float_text(self, text, x, y, color):
        ps = self.ps
        font = ("Segoe UI", -int(3 * ps), "bold")
        shadow = self.canvas.create_text(x * ps + 1, (y - 8) * ps + 1, text=text, font=font, fill=palette[3], tags="float")
        label = self.canvas.create_text(x * ps, (y - 8) * ps, text=text, font=font, fill=color, tags="float")
        self.floaters.append([label, shadow, self.time + floatTime])

    # ---------- bombs, barrels, crates ----------
    def throw_bomb(self):
        player = self.player
        if self.inventoryOpen:
            return
        if getattr(player, "bombs", 0) <= 0:
            self.write("No bombs. The shop and the merchant sell them.")
            return
        player.bombs -= 1
        sx, sy = self.center(player)
        if self.mouse and self.time - self.mouseTime < 3:
            tx, ty = self.mouse
        else:
            tx, ty = sx + math.cos(self.aim) * bombRange * 0.75, sy + math.sin(self.aim) * bombRange * 0.75
        distance = math.hypot(tx - sx, ty - sy)
        if distance > bombRange:
            tx, ty = sx + (tx - sx) / distance * bombRange, sy + (ty - sy) / distance * bombRange
        while self.solid_at(tx, ty) and math.hypot(tx - sx, ty - sy) > 4:   # not inside a wall
            tx, ty = tx - (tx - sx) * 0.1, ty - (ty - sy) * 0.1
        item = self.canvas.create_image(0, 0, anchor="center", image=self.image("bomb", scale=max(1, self.ps * 3 // 4)), tags="projectile")
        self.liveBombs.append({"item": item, "start": (sx, sy), "end": (tx, ty), "time": 0.0})
        self.audio.play("swing")
        self.update_hud()

    def update_bombs(self, dt):
        ps = self.ps
        scale = max(1, ps * 3 // 4)
        for bomb in list(self.liveBombs):
            bomb["time"] += dt
            t = bomb["time"]
            (sx, sy), (tx, ty) = bomb["start"], bomb["end"]
            if t < bombFlight:      # flying in an arc
                k = t / bombFlight
                x, y = sx + (tx - sx) * k, sy + (ty - sy) * k - math.sin(k * math.pi) * 10
            else:
                x, y = tx, ty
                if "fuse" not in bomb:
                    bomb["fuse"] = True
                    self.audio.play("fuse")
                frame = f"bombLit{int(t * 12) % 2 + 1}"
                self.canvas.itemconfigure(bomb["item"], image=self.image(frame, scale=scale))
            self.canvas.coords(bomb["item"], int(x * ps), int(y * ps))
            if t >= bombFlight + fuseTime:
                self.canvas.delete(bomb["item"])
                self.liveBombs.remove(bomb)
                radius = blastRadius * (1.4 if "bomber" in self.perks else 1)
                self.explode(tx, ty, radius, 90 + 10 * self.player.level)

    def explode(self, x, y, radius, power, hurts_enemies=True):
        # damages everything around, breaks crates, sets off barrels
        if self.game.dead:
            return
        self.audio.play("explosion")
        self.shake(4, 0.35)
        size = 3 if radius > blastRadius * 1.2 else 2
        self.effect("explosion", x - 8 * size, y - 8 * size, delay=90, scale=self.ps * size)
        place = self.game.current
        blast = Weapon("Blast", "", 0, damage=power)
        if hurts_enemies:
            for entity in list(self.entities):
                if isinstance(entity, Enemy) and entity in place.entities:
                    ex, ey = self.center(entity)
                    if math.hypot(ex - x, ey - y) < radius + 6 * entity.size:
                        def hurt(e=entity):
                            self.game.strike(self.player, e, blast)
                            return self.game.kill(e) if e.health <= 0 else ""
                        self.do(hurt, None, quiet=True)
                        self.burst(entity, 5)
        px, py = self.center(self.player)
        if math.hypot(px - x, py - y) < radius:
            floor = max(1, getattr(place, "number", 1))
            self.hurt_player(6 + floor * 2, "hurt")
        for prop in [e for e in self.entities if isinstance(e, Breakable)]:
            if math.hypot(prop.x + 8 - x, prop.y + 9 - y) < radius + 4:
                self.after(120, lambda p=prop: self.break_prop(p))    # chain reactions a bit later

    def break_prop(self, prop):
        place = self.game.current
        if prop not in place.entities or self.mode != "play":
            return
        place.entities.remove(prop)
        self.forget(prop)
        self.burst(prop, 6)
        x, y = prop.x + 8, prop.y + 9
        if prop.explodes:
            self.explode(x, y, blastRadius, 70 + 8 * self.player.level)
        else:
            self.audio.play("crate")
            self.drop_loot(x, y, chance=1.3)
            if rnd.random() < 0.08:
                self.drop("bomb", 1, x, y)

    def forget(self, entity):
        # remove an entity's pictures from the canvas
        if entity in self.entities:
            self.canvas.delete(self.entities.pop(entity))
        if entity in self.plates:
            self.canvas.delete(self.plates.pop(entity)["tag"])
        if entity in self.markers:
            self.canvas.delete(self.markers.pop(entity))

    def enemy_died(self, enemy):
        # perks, drops and elite tricks when an enemy dies
        player = self.player
        x, y = self.center(enemy)
        self.stats["kills"] += 1
        self.burst(enemy, 8)
        if "vampire" in self.perks:
            player.heal(2)
        if "magnet" in self.perks:
            player.balance += enemy.gold // 2
        self.drop_loot(x, y, chance=1.5 if getattr(enemy, "elite", None) else 1.0)
        place = self.game.current
        if getattr(enemy, "elite", None) == "explosive":
            self.after(250, lambda: self.game.current is place and self.mode == "play" and
                       self.explode(x, y, blastRadius, 60 + 6 * enemy.level))
        if getattr(enemy, "elite", None) == "splitting":
            room = next((r for r in getattr(place, "rooms", []) if enemy in r.enemies), None)
            for side in (-6, 6):
                child = type(enemy)(level=max(1, enemy.level - 2), x=enemy.x + side, y=enemy.y)
                child.minion = True
                if self.blocked(child.x, child.y, 0, child):
                    child.x, child.y = enemy.x, enemy.y
                self.add_entity(child)
                if room is not None:
                    room.enemies.append(child)

    # ---------- floating damage numbers ----------
    def show_hits(self):
        ps = self.ps
        for target, damage, crit in self.game.hits:
            if target.x is None:
                continue
            x, y = self.center(target)
            x += rnd.uniform(-3, 3)
            color = "#d95763" if target is self.player else "#fbf236" if crit else palette[0]
            font = ("Segoe UI", -int((4 if crit else 3.2) * ps), "bold")
            text = f"{damage}!" if crit else str(damage)
            top = y - 8 * getattr(target, "size", 1)
            shadow = self.canvas.create_text(x * ps + 1, top * ps + 1, text=text, font=font, fill=palette[3], tags="float")
            label = self.canvas.create_text(x * ps, top * ps, text=text, font=font, fill=color, tags="float")
            self.floaters.append([label, shadow, self.time + floatTime])
        self.game.hits = []

    def update_floaters(self, dt):
        rise = -14 * self.ps * dt
        for floater in list(self.floaters):
            label, shadow, until = floater
            if self.time > until:
                self.canvas.delete(label)
                self.canvas.delete(shadow)
                self.floaters.remove(floater)
            else:
                self.canvas.move(label, 0, rise)
                self.canvas.move(shadow, 0, rise)

    # ---------- the Depths ----------
    def start_run(self, floor=1, endless=False):
        self.run = {"floor": floor - 1, "start": self.play_time, "kills": self.stats["kills"], "endless": endless}
        self.perks = []
        self.apply_modifiers()
        self.records["runs"] += 1
        save.save_records(self.records)
        self.audio.play("portal")
        self.next_floor()

    def next_floor(self):
        number = self.run["floor"] + 1
        self.run["floor"] = number
        self.secondWind = True
        if number > self.records["bestFloor"]:
            self.records["bestFloor"] = number
            save.save_records(self.records)
        floor = dungeon.makeFloor(number, seed=rnd.randrange(1 << 30), player_level=self.player.level)
        self.game.locations["depths"] = floor
        self.game.current = floor
        title = f"{floor.name}\n{floor.description}"
        if number > 1:
            heal = self.player.max_health // 4
            self.player.heal(heal)
            self.stats["floors"] += 1
            title += f"\nYou catch your breath. +{heal} HP"
        self.load_place()
        self.write(title)
        self.refresh()

    def leave_run(self, place="dungeon"):
        self.run = None
        self.perks = []
        self.apply_modifiers()
        self.game.locations.pop("depths", None)
        self.game.current = self.game.locations[place]

    def check_portal(self) -> bool:
        place = self.game.current
        if place.portal and self.feet_tile(self.player) == place.portal:
            self.audio.play("portal")
            if place.boss and place.number == dungeon.floors and not self.run.get("endless"):
                self.victory()
            else:
                self.offer_perks()
            return True
        return False

    def offer_perks(self):
        # pick 1 of 3 perks, then the next floor
        self.mode = "perk"
        self.mouseDown = False
        self.keys.clear()
        self.perkChoices = perks.offer(rnd, self.perks)
        self.audio.play("perk")
        self.open_menu("perk")

    def take_perk(self, perk, menu=True):
        player = self.player
        self.perks.append(perk.key)
        if perk.key == "heart":
            player.max_health += 15
            player.heal(15)
        elif perk.key == "bomber":
            player.bombs = getattr(player, "bombs", 0) + 3
        self.apply_modifiers()
        self.toast(perk.icon, perk.name)
        if menu:
            self.close_menu()
            self.next_floor()

    def update_rooms(self):
        place = self.game.current
        tx, ty = self.feet_tile(self.player)
        for room in place.rooms:
            if not room.seen and room.inside(tx, ty):
                room.seen = True
                self.update_minimap()
            if room.active:
                if all(enemy not in place.entities for enemy in room.enemies):
                    if room.waves:
                        self.spawn_wave(room, room.waves.pop(0))
                        self.audio.play("wave")
                        self.write(f"Wave {3 - len(room.waves)} of 3!")
                    else:
                        self.clear_room(room)
            elif not room.cleared and room.inside(tx, ty, margin=1):
                self.lock_room(room)

    def lock_room(self, room):
        place = self.game.current
        room.active = True
        for x, y in room.doors:
            self.grid[x][y] = "H"
            self.bars[(x, y)] = self.canvas.create_image(x * tile * self.ps, y * tile * self.ps, anchor="nw",
                                                         image=self.image("bars"), tags="bars")
        room.enemies = []
        self.spawn_wave(room, room.plan)
        self.audio.play("lock")
        if any(getattr(enemy, "elite", None) for enemy in room.enemies):
            self.audio.play("elite")
        if room.kind == "challenge":
            self.write("A challenge! Survive 3 waves for a golden chest.")
        elif room.kind == "boss":
            self.audio.play("roar")
            self.audio.music("boss")
            self.write(f"{self.boss.name} wakes up!")
        else:
            self.write("The doors slam shut! Clear the room.")
        self.make_hud()

    def spawn_wave(self, room, plan):
        place = self.game.current
        px, py = self.feet_tile(self.player)
        spots = [(x, y) for x, y in place.get_free_tiles(area=room.area()) if abs(x - px) + abs(y - py) > 3]
        rnd.shuffle(spots)
        for (kind, level), (x, y) in zip(plan, spots):
            enemy = kind(level=level, x=x * tile, y=y * tile)
            if kind.SIZE > 1:      # the boss stands in the middle
                cx, cy = room.center()
                enemy.x, enemy.y = cx * tile - tile / 2, (cy - 3) * tile
                self.boss = enemy
            room.enemies.append(enemy)
            self.add_entity(enemy)
            self.effect("poof", enemy.x, enemy.y)

    def clear_room(self, room):
        place = self.game.current
        room.active = False
        room.cleared = True
        for (x, y), item in list(self.bars.items()):
            if room.inside(x, y, -1):
                self.grid[x][y] = self.scene[y][x]
                self.canvas.delete(self.bars.pop((x, y)))
        self.audio.play("unlock")
        cx, cy = room.center()
        if room.reward:
            chest = room.reward
            chest.x, chest.y = cx * tile, cy * tile
            if self.blocked(chest.x, chest.y, 0, chest):
                spots = place.get_free_tiles(area=room.area())
                spot = min(spots, key=lambda s: abs(s[0] - cx) + abs(s[1] - cy), default=(cx, cy))
                chest.x, chest.y = spot[0] * tile, spot[1] * tile
            self.add_entity(chest)
            self.effect("poof", chest.x, chest.y)
            self.write("Room clear! A chest appeared.")
        if room.kind in ("exit", "boss"):
            place.portal = (cx, cy)
            self.show_portal()
            self.audio.play("portal")
            if room.kind == "boss":
                self.boss = None
                self.audio.music("victory", loop=False)
                last = place.number == dungeon.floors and not self.run.get("endless")
                self.write("The Warden falls! Step into the portal" + (" to go home." if last else " to go deeper."))
            else:
                self.write("Room clear! A portal down opened.")
        elif not room.reward:
            self.write("Room clear!")
        self.make_hud()
        self.draw_corner()
        self.update_minimap()

    def show_portal(self):
        x, y = self.game.current.portal
        self.portalItem = self.canvas.create_image(x * tile * self.ps, y * tile * self.ps, anchor="nw")
        self.canvas.tag_raise(self.portalItem, self.sceneItem)  # on the floor, under everything else
        self.update_textures()

    def check_spikes(self, playerTile):
        x, y = playerTile
        if 0 <= x < len(self.grid) and 0 <= y < len(self.grid[0]) and self.grid[x][y] == "x" and self.time > self.spikeReady:
            self.spikeReady = self.time + spikeTime
            number = getattr(self.game.current, "number", 1)
            self.hurt_player(2 + number, "spike")

    # ---------- drawing ----------
    def draw_player(self):
        name = f"player{self.facing}"
        if self.walking:
            name += ["", "Walk1", "", "Walk2"][int(self.time / walkTime) % 4]
        ps = self.ps
        player = self.player
        hurt = self.time < self.hurt.get(player, 0)
        dashing = self.time < self.dashUntil
        blink = self.time < self.invulnerable and int(self.time * 20) % 2 == 0 and not dashing
        tint = next((kind for kind in ("burn", "poison", "slow") if kind in self.status and int(self.time * 6) % 2), None)
        self.canvas.itemconfigure(self.playerPicture, image=self.image(name, hurt=hurt, tint=tint), state="hidden" if blink else "normal")
        self.canvas.coords(self.playerPicture, int(player.x * ps), int(player.y * ps))
        # the gun in your hands points where you aim
        weapon = self.player.inventory.equipped_item
        if weapon is not None and not self.inventoryOpen and getattr(weapon, "texture", None) in tiles.gbTiles:
            degrees = math.degrees(self.aim)
            flip = math.cos(self.aim) < 0
            angle = round((-degrees - 180 if flip else -degrees) / 15) * 15
            px, py = self.center(player)
            self.canvas.itemconfigure(self.gunPicture, image=self.image(weapon.texture, scale=max(1, ps * 3 // 4), angle=angle, flip=flip),
                                      state="hidden" if blink else "normal")
            self.canvas.coords(self.gunPicture, int((px + math.cos(self.aim) * 6) * ps), int((py + 2 + math.sin(self.aim) * 5) * ps))
        else:
            self.canvas.itemconfigure(self.gunPicture, state="hidden")
        order = [(player.y, self.playerPicture)] + [(e.y + (e.size - 1) * tile if isinstance(e, Enemy) else e.y, item)
                                                    for e, item in self.entities.items()]
        for _, item in sorted(order):
            self.canvas.tag_raise(item)
        if math.sin(self.aim) < -0.3:
            self.canvas.tag_lower(self.gunPicture, self.playerPicture)  # aiming up: gun behind you
        else:
            self.canvas.tag_raise(self.gunPicture, self.playerPicture)
        self.canvas.tag_raise("marker")
        for character, item in self.markers.items():
            if abs(player.x - character.x) < 9 and character.y - 27 < player.y < character.y - 1:
                self.canvas.tag_raise(self.playerPicture, item)
        self.canvas.tag_raise("ui")
        if self.mouse and self.time - self.mouseTime < 3 and self.gun() and not self.inventoryOpen:
            self.canvas.coords(self.crosshair, self.mouse[0] * ps, self.mouse[1] * ps)
            self.canvas.itemconfigure(self.crosshair, state="normal")
        else:
            self.canvas.itemconfigure(self.crosshair, state="hidden")

    def draw_debug_overlay(self):
        # F3: agro levels, only redrawn when the agro map changes
        ps = self.ps
        self.canvas.delete("debug")
        for x, column in enumerate(self.agroLevels):
            for y, level in enumerate(column):
                if level > 0:
                    self.canvas.create_text(x * tile * ps + 8 * ps, y * tile * ps + 8 * ps, text=level,
                                            font=self.smallFont, fill="#ffffff", tags="debug")

    def place_entity(self, entity):
        ps = self.ps
        x, y = int(entity.x * ps), int(entity.y * ps)
        self.canvas.coords(self.entities[entity], x, y)
        s = getattr(entity, "size", 1)
        if entity in self.markers:
            self.canvas.coords(self.markers[entity], x, y - 11 * ps)
        if entity in self.plates:
            high = entity in self.markers and self.quest_marker(entity) is not None
            self.place_plate(self.plates[entity], x + (s - 1) * 8 * ps, y, high)

    def update_textures(self):
        for entity, item in self.entities.items():
            names = tiles.getFrameNames(entity.texture)
            hurt = self.time < self.hurt.get(entity, 0)
            scale = self.ps * getattr(entity, "size", 1)
            tint = "elite" if getattr(entity, "elite", None) else None
            self.canvas.itemconfigure(item, image=self.image(names[self.idleStep % len(names)], scale=scale, hurt=hurt, tint=tint))
        if getattr(self, "portalItem", None):
            self.canvas.itemconfigure(self.portalItem, image=self.image(f"portal{self.idleStep % 2 + 1}"))

    def build_item_hint(self, inventory, item) -> str:
        if item is None:
            return ""
        owner = inventory.owner
        if owner == self.game.player and not self.inShop:
            if item.equippable and item is not inventory.equipped_item:
                return "[E] Equip"
            elif item.equippable and item is inventory.equipped_item:
                return "[E] Unequip"
            if item.usable:
                return "[E] Use"
        if self.inShop and owner == self.game.player:
            if item.sellable:
                return f"[{self.key_name('sell')}] Sell for {item.value // 2} gold"
            return "Can't sell this"
        if isinstance(owner, Shop):
            return f"[E] Buy for {item.value} gold   (you have {self.player.balance})   [{self.key_name('bag')}] sell"
        return ""

    def flash(self, character):
        self.hurt[character] = self.time + hurtTime
        self.update_textures()
        self.after(int(hurtTime * 1000) + 20, lambda: self.mode == "play" and self.update_textures())

    def quest_marker(self, character) -> str | None:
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

    def check_exits(self) -> bool:
        place = self.game.current
        fx, fy = self.player.x + tile / 2, self.player.y + 13
        side = self.edge(fx, fy)
        if side in place.exits:
            self.travel(place.exits[side], side)
            return True
        door = place.doors.get((int(fx // tile), int(fy // tile)))
        if door:
            self.travel(door, None)
            return True
        return False

    def travel(self, key, direction):
        came_from = next(k for k, p in self.game.locations.items() if p is self.game.current)
        text = self.game.enter(key)
        self.load_place(came_from, direction)
        self.write(text)
        self.refresh()

    def nearby(self):
        fx, fy = self.player.x + tile / 2, self.player.y + 13
        found = []
        for e in self.entities:
            s = getattr(e, "size", 1)
            ex, ey = self.center(e)
            if math.hypot(ex - fx, ey + 4 * s - fy) < reach + 8 * (s - 1):
                found.append(e)
        return found

    def interaction(self, entity):
        if isinstance(entity, Enemy):
            return f"Hit {entity.name}", self.melee
        if isinstance(entity, Container):
            return f"Open {entity.name.lower()}", self.open_chest
        if isinstance(entity, Breakable):
            return f"Smash {entity.name.lower()}", self.smash
        if isinstance(entity, Shrine):
            return ("The shrine is quiet", lambda e: None) if entity.used else ("Pray at the shrine", self.pray)
        if isinstance(entity, Merchant):
            return "Trade", self.open_shop
        if isinstance(self.game.current, Shop) and isinstance(entity, NPC) and entity.name == "Shopkeeper":
            return "Shop", self.open_shop
        if isinstance(entity, NPC) and entity.name == "Smith":
            gun = self.gun()
            if gun is None:
                return "Smith (equip a gun first)", lambda e: self.do(self.game.talk, e)
            level = getattr(gun, "upgrade", 0)
            if level >= 3:
                return f"{gun.name} is fully upgraded", lambda e: self.do(self.game.talk, e)
            return f"Upgrade {gun.name} to +{level + 1} for {self.upgrade_cost(gun)} gold", self.upgrade_gun
        return f"Talk to {entity.name}", lambda e: self.do(self.game.talk, e)

    def smash(self, prop):
        if self.time < self.meleeReady:
            return
        self.meleeReady = self.time + meleeTime
        self.audio.play("swing")
        self.effect("slash", prop.x, prop.y, delay=60)
        self.break_prop(prop)

    def pray(self, shrine):
        shrine.use()
        player = self.player
        player.heal(player.max_health)
        self.status = {}
        choices = perks.offer(rnd, self.perks, 1)
        self.audio.play("shrine")
        self.effect("spark", shrine.x, shrine.y - 6, delay=90)
        if choices and self.run:
            self.take_perk(choices[0], menu=False)
            self.write(f"The shrine glows. You are healed and blessed: {choices[0].name} - {choices[0].text}")
        else:
            self.write("The shrine glows. You are fully healed.")
        self.update_textures()
        self.refresh()

    def upgrade_cost(self, gun) -> int:
        return (getattr(gun, "upgrade", 0) + 1) * 40 + gun.value // 2

    def upgrade_gun(self, smith):
        gun = self.gun()
        cost = self.upgrade_cost(gun)
        if self.player.balance < cost:
            self.audio.play("empty")
            self.write(f"Smith: That will be {cost} gold. Come back when your purse is heavier.")
            return
        self.player.balance -= cost
        gun.upgrade = getattr(gun, "upgrade", 0) + 1
        self.audio.play("clang")
        self.effect("spark", smith.x + 6, smith.y, delay=80)
        self.toast(self.item_texture(gun), f"{gun.name} +{gun.upgrade}")
        self.write(f'Smith: "There. Your {gun.name} is now +{gun.upgrade}, it hits {15 * gun.upgrade}% harder."')
        self.refresh()

    def open_chest(self, chest):
        if chest.is_empty():
            self.write(f"The {chest.name.lower()} is empty.")
            return
        self.do(self.game.open, chest)

    def open_shop(self, npc):
        self.do(self.game.talk, npc)
        self.trader = npc.shop if isinstance(npc, Merchant) else self.game.current
        self.open_inventory(self.trader.stock)

    def effect(self, name, x, y, delay=120, angle=0, scale=None):
        frames = tiles.getFrameNames(name)
        item = self.canvas.create_image(x * self.ps, y * self.ps, anchor="nw", tags="effect")
        for i, frame in enumerate(frames):
            self.after(i * delay, lambda f=frame: self.canvas.itemconfigure(item, image=self.image(f, scale=scale, angle=angle)))
        self.after(len(frames) * delay, lambda: self.canvas.delete(item))

    def make_plate(self, character) -> dict:
        tag = f"plate{id(character)}"
        plate = {"tag": tag, "hp": 0,
                 "shadow": self.canvas.create_text(0, 0, font=self.labelFont, fill=palette[3], anchor="s", tags=("ui", tag)),
                 "name": self.canvas.create_text(0, 0, font=self.labelFont, fill=palette[0], anchor="s", tags=("ui", tag))}
        if isinstance(character, Enemy) and not isinstance(character, Warden):  # the boss has the big bar
            plate["border"] = self.canvas.create_rectangle(0, 0, 0, 0, fill=palette[3], width=0, tags=("ui", tag))
            plate["back"] = self.canvas.create_rectangle(0, 0, 0, 0, fill=hpBack, width=0, tags=("ui", tag))
            plate["fill"] = self.canvas.create_rectangle(0, 0, 0, 0, width=0, tags=("ui", tag))
        self.update_plate(character, plate)
        return plate

    def update_plate(self, character, plate):
        text = character.name if isinstance(character, NPC) else f"{character.name}  Lv {character.level}"
        if isinstance(character, Warden):
            text = ""
        self.canvas.itemconfigure(plate["name"], text=text, fill="#fbf236" if getattr(character, "elite", None) else palette[0])
        self.canvas.itemconfigure(plate["shadow"], text=text)
        if "fill" in plate:
            fraction = max(character.health, 0) / max(character.max_health or character.health, 1)
            plate["hp"] = round(12 * fraction)
            if character.health > 0 and plate["hp"] == 0:
                plate["hp"] = 1
            self.canvas.itemconfigure(plate["fill"], fill=self.hp_color(fraction), state="normal" if plate["hp"] else "hidden")

    def hp_color(self, fraction) -> str:
        return next((color for limit, color in hpColors if fraction > limit), hpColors[-1][1])

    def place_plate(self, plate, x, y, high=False):
        ps = self.ps
        top = y - 11 * ps if high else y
        if "fill" in plate:
            self.canvas.coords(plate["border"], x + 1 * ps, top - 4 * ps, x + 15 * ps, top)
            self.canvas.coords(plate["back"], x + 2 * ps, top - 3 * ps, x + 14 * ps, top - 1 * ps)
            self.canvas.coords(plate["fill"], x + 2 * ps, top - 3 * ps, x + (2 + plate["hp"]) * ps, top - 1 * ps)
            top -= 5 * ps
        shadow = max(1, ps // 2)
        self.canvas.coords(plate["shadow"], x + 8 * ps + shadow, top + shadow)
        self.canvas.coords(plate["name"], x + 8 * ps, top)

    # ---------- hud ----------
    def make_hud(self):
        ps = self.uiScale
        canvas = self.canvas
        canvas.delete("hud")
        tags = ("ui", "hud", "screen")
        def bar(x1, y1, x2, y2, color):
            return canvas.create_rectangle(x1 * ps, y1 * ps, x2 * ps, y2 * ps, fill=color, width=0, tags=tags)
        def text(x, y, anchor, font, color=palette[0]):
            return canvas.create_text(x * ps, y * ps, anchor=anchor, font=font, fill=color, tags=tags)
        canvas.create_rectangle(2 * ps, 2 * ps, (8 + hudBar + 22) * ps, 32 * ps, fill=palette[3],
                                outline=palette[1], width=max(1, ps // 2), tags=tags)
        self.hud = {"name": text(5, 2, "nw", self.labelFont),
                    "hpBack": bar(5, 9, 5 + hudBar, 13, hpBack),
                    "hpFill": bar(5, 9, 5 + hudBar, 13, hpColors[0][1]),
                    "hpText": text(7 + hudBar, 11, "w", self.smallFont),
                    "xpBack": bar(5, 16, 5 + hudBar, 18, hpBack),
                    "xpFill": bar(5, 16, 5, 18, xpColor),
                    "xpText": text(7 + hudBar, 17, "w", self.smallFont),
                    "gun": canvas.create_image(4 * ps, 24 * ps, anchor="w", tags=tags),
                    "ammo": text(15, 24, "w", self.smallFont),
                    "reloadBack": bar(5, 29, 5 + hudBar, 30, hpBack),
                    "reloadFill": bar(5, 29, 5, 30, "#fbf236"),
                    "gold": text(6 + hudBar + 22, 2, "ne", self.smallFont, "#fbf236"),
                    "status": text(4, 35, "nw", self.labelFont)}
        self.hudGun = None
        if self.boss is not None:   # boss bar at the bottom
            w, h = self.mapSize
            self.hud["bossBack"] = canvas.create_rectangle(w * 0.2, h - 9 * ps, w * 0.8, h - 5 * ps, fill=hpBack,
                                                           outline=palette[0], width=max(1, ps // 2), tags=tags)
            self.hud["bossFill"] = canvas.create_rectangle(w * 0.2, h - 9 * ps, w * 0.8, h - 5 * ps, fill=bossColor, width=0, tags=tags)
            self.hud["bossName"] = canvas.create_text(w / 2, h - 10 * ps, anchor="s", font=self.labelFont, fill=palette[0],
                                                      text=self.boss.name, tags=tags)
        self.pin("hud")
        self.update_hud()

    def update_hud(self):
        if not self.hud:
            return
        player = self.game.player
        ps = self.uiScale
        canvas = self.canvas
        cx, cy = self.cam
        def coords(item, x1, y1, x2, y2):
            canvas.coords(item, x1 * ps + cx, y1 * ps + cy, x2 * ps + cx, y2 * ps + cy)
        fraction = max(player.health, 0) / max(player.max_health, 1)
        hp = round(hudBar * fraction)
        xp = round(hudBar * player.xp / (player.level * xp_per_level))
        canvas.itemconfigure(self.hud["name"], text=f"{player.name}  Lv {player.level}")
        coords(self.hud["hpFill"], 5, 9, 5 + hp, 13)
        canvas.itemconfigure(self.hud["hpFill"], fill=self.hp_color(fraction), state="normal" if hp else "hidden")
        canvas.itemconfigure(self.hud["hpText"], text=f"{max(player.health, 0)}/{player.max_health}")
        coords(self.hud["xpFill"], 5, 16, 5 + xp, 18)
        canvas.itemconfigure(self.hud["xpFill"], state="normal" if xp else "hidden")
        canvas.itemconfigure(self.hud["xpText"], text=f"{player.xp}/{player.level * xp_per_level} xp")
        canvas.itemconfigure(self.hud["gold"], text=f"{player.balance} gold")
        weapon = player.inventory.equipped_item
        if weapon is not self.hudGun:
            self.hudGun = weapon
            if weapon is not None:
                canvas.itemconfigure(self.hud["gun"], image=self.image(self.item_texture(weapon), scale=max(1, self.ps * 2 // 3)), state="normal")
            else:
                canvas.itemconfigure(self.hud["gun"], state="hidden")
        reload = 0
        if isinstance(weapon, Gun):
            text = "reloading" if weapon.reloading > 0 else f"{weapon.current_ammo}/{weapon.ammo_capacity}"
            if getattr(weapon, "upgrade", 0):
                text += f" +{weapon.upgrade}"
            if weapon.reloading > 0:
                reload = round(hudBar * (1 - weapon.reloading / weapon.reload_time))
        elif weapon is not None:
            text = weapon.name
        else:
            text = "fists"
        potions = sum(1 for item in player.inventory.items if item.name in potionNames)
        canvas.itemconfigure(self.hud["ammo"], text=f"{text}   potions {potions}   bombs {getattr(player, 'bombs', 0)}")
        status = [kind for kind in ("poison", "burn", "slow") if kind in self.status]
        dash = "" if self.time >= self.dashReady else "  (dash)"
        line = "  ".join(kind.upper() for kind in status)
        canvas.itemconfigure(self.hud["status"], text=line + ("" if line else dash.strip()),
                             fill=statusColors[status[0]] if status else palette[1])
        coords(self.hud["reloadFill"], 5, 29, 5 + reload, 30)
        canvas.itemconfigure(self.hud["reloadFill"], state="normal" if reload else "hidden")
        canvas.itemconfigure(self.hud["reloadBack"], state="normal" if isinstance(weapon, Gun) and weapon.reloading > 0 else "hidden")
        if "bossFill" in self.hud and self.boss is not None:
            w, h = self.mapSize
            part = max(self.boss.health, 0) / self.boss.max_health
            canvas.coords(self.hud["bossFill"], w * 0.2 + cx, h - 9 * ps + cy, w * (0.2 + 0.6 * part) + cx, h - 5 * ps + cy)

    def update_minimap(self, playerTile=None):
        # small map in the top right corner, only on maps bigger than the screen
        self.canvas.delete("minimap")
        place = self.game.current
        if not self.showMap or (self.width * self.ps <= self.mapSize[0] and self.height * self.ps <= self.mapSize[1]):
            return
        tx, ty = playerTile or self.feet_tile(self.player)
        if not hasattr(place, "seen"):
            place.seen = set()
        seen = place.seen
        for x in range(tx - 4, tx + 5):
            for y in range(ty - 4, ty + 5):
                seen.add((x, y))
        rooms = getattr(place, "rooms", [])
        for room in rooms:
            if room.inside(tx, ty) or (room.cleared and room.seen):
                for x in range(room.x0 - 1, room.x1 + 2):
                    for y in range(room.y0 - 1, room.y1 + 2):
                        seen.add((x, y))
        w, h = len(self.grid), len(self.grid[0])
        picture = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        pixels = picture.load()
        for x, y in seen:
            if 0 <= x < w and 0 <= y < h:
                letter = self.grid[x][y]
                solid = letter in tiles.gbSolid and letter != "H"
                pixels[x, y] = (30, 38, 34, 230) if solid else (150, 160, 150, 230)
        for room in rooms:
            if room.center() in seen and room.kind != "start":
                color = (106, 190, 48, 255) if room.cleared else (176, 64, 255, 255) if room.kind == "boss" else (217, 87, 99, 255)
                if room.kind in dungeon.specialColors and not (room.kind == "challenge" and room.cleared):
                    color = dungeon.specialColors[room.kind]
                cx, cy = room.center()
                for x, y in ((cx, cy), (cx + 1, cy), (cx, cy + 1), (cx + 1, cy + 1)):
                    if 0 <= x < w and 0 <= y < h:
                        pixels[x, y] = color
        if getattr(place, "portal", None):
            x, y = place.portal
            for dx in (0, 1):
                for dy in (0, 1):
                    if x + dx < w and y + dy < h:
                        pixels[x + dx, y + dy] = (240, 160, 255, 255)
        if 0 <= tx < w and 0 <= ty < h:
            pixels[tx, ty] = (255, 255, 255, 255)
        scale = max(2, self.ps // 2 + 1)
        picture = picture.resize((w * scale, h * scale), Image.NEAREST)
        self.minimapImage = ImageTk.PhotoImage(picture)
        right, top = self.mapSize[0] - 2 * self.uiScale, 2 * self.uiScale
        tags = ("minimap", "screen")
        self.canvas.create_rectangle(right - w * scale - 2, top - 2, right + 2, top + h * scale + 2,
                                     fill="#101410", outline=palette[1], width=1, tags=tags)
        self.canvas.create_image(right, top, image=self.minimapImage, anchor="ne", tags=tags)
        if isinstance(place, dungeon.Floor):
            done = sum(1 for room in rooms if room.cleared and room.kind in dungeon.fights)
            total = sum(1 for room in rooms if room.kind in dungeon.fights)
            endless = self.run and (self.run.get("endless") or place.number > dungeon.floors)
            number = f"Floor {place.number}" if endless else f"Floor {place.number}/{dungeon.floors}"
            label = f"Boss floor {place.number}" if place.boss else f"{number}   rooms {done}/{total}"
            self.canvas.create_text(right, top + h * scale + 4, text=label, anchor="ne", font=self.smallFont,
                                    fill=palette[0], tags=tags)
        self.pin("minimap")

    # ---------- items ----------
    def item_texture(self, item) -> str:
        name = getattr(item, "texture", None) or itemTextures.get(item.name)
        if name in tiles.gbTiles:
            return name
        if isinstance(item, Weapon):
            return "sword"
        if isinstance(item, Potion):
            return "potionRed"
        return "spark"

    def free_spot(self) -> tuple:
        place = self.game.current
        taken = {(int(e.x // tile), int(e.y // tile)) for e in self.entities}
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
        return x * tile, y * tile

    def draw_items(self):
        place = self.game.current
        ps = self.ps
        for item in place.items:
            if item not in self.itemSpots:
                self.itemSpots[item] = self.free_spot()
            if item not in self.itemPictures:
                x, y = self.itemSpots[item]
                self.itemPictures[item] = self.canvas.create_image(x * ps, y * ps, anchor="nw", tags="item",
                                                                   image=self.image(self.item_texture(item)))
                self.canvas.tag_raise(self.itemPictures[item], self.sceneItem)
        for item in list(self.itemPictures):
            if item not in place.items:
                self.canvas.delete(self.itemPictures.pop(item))

    def check_pickups(self):
        left, top = self.player.x + 4, self.player.y + 10
        right, bottom = self.player.x + 12, self.player.y + 16
        touching = None
        for item in self.itemPictures:
            ix, iy = self.itemSpots[item]
            if left < ix + 12 and right > ix + 4 and top < iy + 14 and bottom > iy + 6:
                touching = item
                break
        if touching is None:
            self.fullBag = None
        elif touching is not self.fullBag:
            self.do(self.game.take, touching, quiet=True)
            if touching in self.game.current.items:
                self.fullBag = touching
                self.write("Your bag is full.")

    # ---------- inventory ----------
    def open_inventory(self, inventory):
        self.inventoryOpen = True
        self.currentInventory = inventory
        self.mouseDown = False
        self.draw_inventory()
        self.refresh()

    def draw_inventory(self):
        inventory = self.currentInventory
        if inventory is None:
            return
        inventory.select_from_tuple((0, 0), math.ceil(math.sqrt(max(inventory.space, 25))))
        ps = self.uiScale + 2
        canvas = self.canvas
        canvas.delete("inventory")
        tags = ("inventory", "screen")
        slots = max(math.ceil(math.sqrt(inventory.space)) ** 2, 25)
        r = c = math.ceil(math.sqrt(slots))
        size = 16 * ps
        gap = 2 * ps
        pad = 2 * ps
        quest_window_space = 50 * ps if inventory.owner == self.game.player else 0
        title_space = 6 * ps
        description_space = 22 * ps
        w = pad + c * (size + gap) - gap + pad + quest_window_space
        h = pad + r * (size + gap) - gap + pad + title_space + description_space
        left = (self.mapSize[0] - w) / 2
        top = (self.mapSize[1] - h) / 2

        canvas.create_rectangle(left, top, left + w, top + h, fill=palette[3], outline=palette[1], tags=tags)
        for i in range(slots):
            x = left + pad + (i % c) * (size + gap)
            y = top + pad + (i // c) * (size + gap) + title_space
            canvas.create_rectangle(x, y, x + size, y + size, fill=palette[1], tags=tags)
            if inventory.owner == self.game.player and i < len(inventory.items) and inventory.items[i] is inventory.equipped_item:
                canvas.create_rectangle(x, y, x + size, y + size, outline="#ff0000", width=max(1, ps), fill="#7b0000", stipple="gray50", tags=tags)
            if i < len(inventory.items):
                picture = self.image(self.item_texture(inventory.items[i]), scale=ps)
                canvas.create_image(x, y, image=picture, anchor="nw", tags=tags)
            if i >= inventory.space:
                canvas.create_rectangle(x, y, x + size, y + size, fill=palette[3], stipple="gray50", tags=tags)
            if i == inventory.selected:
                canvas.create_rectangle(x, y, x + size, y + size, outline=palette[0], width=max(1, ps), tags=tags)

        if inventory.owner == self.game.player:
            canvas.create_text(left + pad, top + pad + 2 * ps, text=f"Gold: {inventory.owner.balance}", anchor="w", font=self.labelFont, fill="#fbf236", tags=tags)
            canvas.create_text(left + (w - quest_window_space) / 2, top + pad + 2 * ps, text="Bag" + ("  (selling)" if self.inShop else ""), font=self.labelFont, fill=palette[0], tags=tags)
            canvas.create_text(left + w - quest_window_space / 2, top + pad + 2 * ps, text="Active Quests", font=self.labelFont, fill=palette[0], tags=tags)
            y = top + pad + 6 * ps
            if not any(not quest.done for quest in self.game.quests):
                canvas.create_text(left + w - quest_window_space / 2, y, text="None yet. Talk to people with a ! above them.",
                                   font=self.smallFont, fill=palette[1], anchor="n", width=quest_window_space - 4 * ps, tags=tags)
            for quest in self.game.quests:
                if quest.done:
                    continue
                done = "  (done! go talk to them)" if quest.is_complete(self.player) else ""
                label = canvas.create_text(left + w - quest_window_space / 2, y, text=f"{quest.name}: {quest.description}{done}",
                                           font=self.smallFont, fill=palette[0], anchor="n", width=quest_window_space - 4 * ps, tags=tags)
                y = canvas.bbox(label)[3] + 3 * ps
        else:
            canvas.create_text(left + w / 2, top + pad + 2 * ps, text=f"{inventory.owner.name}", font=self.labelFont, fill=palette[0], tags=tags)
        item = inventory.selected_item
        text = f"{item.name}: {item.description}\nValue: {item.value}" if item else "No item selected"
        if isinstance(item, Gun):
            text += f"   Damage {round(item.damage * (1 + 0.15 * getattr(item, 'upgrade', 0)))}{' x' + str(item.shoots) if item.shoots > 1 else ''}   Ammo {item.ammo_capacity}"
            if getattr(item, "upgrade", 0):
                text += f"   Upgrade +{item.upgrade}"
        elif isinstance(item, Weapon):
            text += f"   Damage {item.damage}"
        canvas.create_text(left + pad, top + h - description_space + 2 * ps, text=text, font=self.textFont, fill=palette[0],
                           anchor="nw", width=w - 2 * pad, tags=tags)
        canvas.create_text(left + pad, top + h - description_space + 15 * ps, text=self.build_item_hint(inventory, item),
                           fill="#ffff00", font=self.textFont, tags=tags, anchor="nw")
        self.pin("inventory")
        canvas.tag_raise("inventory")

    def close_inventory(self):
        self.inventoryOpen = False
        self.currentInventory = None
        self.inShop = False
        self.trader = None
        if getattr(self, "hud", None):
            self.update_hud()
        self.canvas.delete("inventory")

    def inventory_key(self, key):
        game = self.game
        player = game.player
        inventory = self.currentInventory
        if key == self.controls["interact"] or key == "return":
            item = inventory.selected_item
            if item is None:
                return
            if isinstance(inventory.owner, Shop):
                before = player.balance
                self.do(lambda i: inventory.owner.buy(player, i), item)
                self.audio.play("coin" if player.balance < before else "empty")
            elif inventory.owner == player and not self.inShop:
                if item.equippable and item is not inventory.equipped_item:
                    inventory.equip(item)
                    self.audio.play("select")
                elif item is inventory.equipped_item:
                    inventory.unequip()
                if item.usable:
                    self.do(game.use, item)
                    self.audio.play("heal")
                self.draw_inventory()
        elif key == self.controls["sell"] and self.inShop and inventory.owner == player and inventory.selected_item:
            item = inventory.selected_item
            if item.sellable:
                self.do(lambda i: self.trader.sell(player, i), item)
                self.audio.play("coin")
            else:
                self.write("You can't sell that item here.")
        elif key == self.controls["bag"] and isinstance(inventory.owner, Shop):
            trader = inventory.owner
            self.close_inventory()       # from buying to selling
            self.open_inventory(player.inventory)
            self.inShop = True
            self.trader = trader
            self.draw_inventory()
        elif key in (self.controls["bag"], "escape"):
            self.close_inventory()
            self.refresh()
        else:
            directions = dict(arrows)
            for name in arrows:
                directions[self.controls[name]] = arrows[name]
            if key in directions:
                gridsize = math.ceil(math.sqrt(max(math.ceil(math.sqrt(inventory.space)) ** 2, 25)))
                inventory.select_from_tuple(directions[key], gridsize)
                self.audio.play("select")
                self.draw_inventory()

    # ---------- input ----------
    def key(self, event, down):
        key = event.keysym.lower()
        if down:
            if key not in self.keys:
                self.press(key)
            self.keys.add(key)
        else:
            self.keys.discard(key)

    def key_name(self, action) -> str:
        return self.pretty_key(self.controls[action])

    def pretty_key(self, key) -> str:
        return {"return": "Enter", "space": "Space", "tab": "Tab", "escape": "Esc", "shift_l": "Shift",
                "control_l": "Ctrl", "up": "Up", "down": "Down", "left": "Left", "right": "Right"}.get(key, key.upper())

    def mouse_move(self, event):
        if self.mode == "play":
            self.mouse = self.screen_to_world(event)
            if self.gun():
                self.mouseTime = self.time
        else:
            self.menu_hover(event)

    def click(self, event):
        self.focus_force()
        if self.mode != "play":
            self.menu_click(event)
            return
        if self.inventoryOpen:
            return
        self.mouse = self.screen_to_world(event)
        self.mouseDown = True
        if self.gun() is None:     # no gun: click hits whatever is close
            nearby = [e for e in self.nearby() if isinstance(e, Enemy)]
            if nearby:
                self.melee(nearby[0])

    def press(self, key):
        if self.mode != "play":
            self.menu_key(key)
            return
        game = self.game
        place = game.current
        controls = self.controls
        if key == "f3":
            self.debug = not self.debug
            self.canvas.delete("debug")
            if self.debug:
                self.draw_debug_overlay()
            return
        if key == "escape" and not self.inventoryOpen:
            self.open_pause()
            return
        if self.inventoryOpen:
            self.inventory_key(key)
            return
        if key == controls["interact"]:
            nearby = [e for e in self.nearby() if not (isinstance(e, Container) and e.is_empty())]
            if nearby:
                _, function = self.interaction(nearby[0])
                function(nearby[0])
        elif key == controls["bag"]:
            self.open_inventory(game.player.inventory)
            self.inShop = isinstance(place, Shop)
            self.trader = place if self.inShop else None
            self.draw_inventory()
        elif key == controls["dash"]:
            self.dash()
        elif key == controls["bomb"]:
            self.throw_bomb()
        elif key == controls["reload"] and self.gun():
            if self.gun().reload():
                self.audio.play("reload")
        elif key == controls["potion"]:
            self.drink_potion()
        elif key == controls["swap"]:
            self.swap_weapon(1)
        elif key == controls["map"]:
            self.showMap = not self.showMap
            self.update_minimap()
        elif key == controls["shoot"] and self.gun() is None:
            self.write("No gun equipped. Press Tab or open the bag.")
        elif isinstance(place, Shop) and key.isdigit() and key != "0":
            stock = place.stock.items
            if int(key) <= len(stock):
                before = game.player.balance
                self.do(game.buy, stock[int(key) - 1])
                self.audio.play("coin" if game.player.balance < before else "empty")

    # ---------- messages ----------
    def write(self, text):
        if not text:
            return
        self.message = text
        self.messageUntil = self.time + messageTime + len(text) * 0.03
        self.draw_corner()

    def toast(self, icon, text):
        self.toasts.append((icon, text, self.time + toastTime))
        self.toasts = self.toasts[-6:]
        self.draw_corner()

    def expire_corner(self):
        old = len(self.toasts), self.message
        self.toasts = [toast for toast in self.toasts if toast[2] > self.time]
        if self.message and self.time > self.messageUntil:
            self.message = None
        if (len(self.toasts), self.message) != old:
            self.draw_corner()

    def draw_corner(self):
        ps = self.uiScale
        canvas = self.canvas
        canvas.delete("corner")
        right, bottom = self.mapSize[0] - 2 * ps, self.mapSize[1] - 2 * ps
        if self.boss is not None:
            bottom -= 16 * ps
        pad = 2 * ps
        boxes = []
        if self.prompt:
            boxes.append((self.prompt, None, palette[2], palette[0]))
        if self.message:
            boxes.append((self.message, None, palette[0], palette[3]))
        for icon, text, until in reversed(self.toasts):
            boxes.append((text, icon, palette[3], palette[0]))
        for text, icon, boxColor, textColor in boxes:
            label = canvas.create_text(right - pad, bottom - pad, text=text, anchor="se", font=self.textFont,
                                       fill=textColor, width=int(self.mapSize[0] * 0.55), tags=("corner", "screen"))
            x1, y1, x2, y2 = canvas.bbox(label)
            if icon:
                picture = self.image(icon, scale=max(1, ps // 2 + 1))
                canvas.create_image(x1 - ps, (y1 + y2) // 2, image=picture, anchor="e", tags=("corner", "screen"))
                x1 -= picture.width() + ps
            box = canvas.create_rectangle(x1 - pad, y1 - pad, x2 + pad, y2 + pad, fill=boxColor,
                                          outline=palette[3] if boxColor != palette[3] else palette[1],
                                          width=max(1, ps // 2), tags=("corner", "screen"))
            canvas.tag_lower(box, label)
            bottom = y1 - pad - ps
        area = canvas.bbox("corner")
        if area and (self.cornerTop or self.inventoryOpen):
            canvas.move("corner", 0, 2 * ps - area[1] + (34 * ps if self.cornerTop and not self.inventoryOpen else 0))
        self.pin("corner")
        self.cornerArea = canvas.bbox("corner")
        canvas.tag_raise("corner")

    def dodge_corner(self):
        ps = self.ps
        area = self.cornerArea
        x, y = self.player.x * ps, self.player.y * ps
        under = area is not None and x + 16 * ps > area[0] and x < area[2] \
                and y + 16 * ps > area[1] and y < area[3]
        if under != self.cornerTop:
            self.cornerTop = under
            self.draw_corner()

    def snapshot(self) -> dict:
        player = self.game.player
        return {"gold": player.balance, "level": player.level, "items": list(player.inventory), "hp": player.health,
                "bombs": getattr(player, "bombs", 0),
                "xp": sum(level * xp_per_level for level in range(1, player.level)) + player.xp}

    def show_changes(self, before):
        now = self.snapshot()
        new = [item for item in now["items"] if not any(item is old for old in before["items"])]
        for item in new:
            self.toast(self.item_texture(item), f"+ {item.name}")
        for item in before["items"]:
            if not any(item is kept for kept in now["items"]):
                self.toast(self.item_texture(item), f"- {item.name}")
        if now["gold"] != before["gold"]:
            self.toast("coin", f"{now['gold'] - before['gold']:+} gold")
        if now["xp"] > before["xp"]:
            self.toast("spark", f"+{now['xp'] - before['xp']} xp")
        if now["level"] > before["level"]:
            self.toast("heart", f"Level up!  Lv {now['level']}")
            self.audio.play("levelup")
        elif new:
            self.audio.play("pickup")
        elif now["gold"] > before["gold"]:
            self.audio.play("coin")

    def do(self, function, argument, quiet=False):
        place = self.game.current
        player = self.game.player
        before = self.snapshot()
        playerHealth = player.health
        text = function() if argument is None else function(argument)
        if not quiet or self.game.current is not place:
            self.write(text)
        died = []
        for entity in list(self.entities):
            if entity not in place.entities:
                self.forget(entity)
                s = getattr(entity, "size", 1)
                self.effect("poof", entity.x + (s - 1) * 8, entity.y + (s - 1) * 8)
                died.append(entity)
                if isinstance(entity, Enemy) and self.game.current is place:
                    self.audio.play("poof")
                    self.enemy_died(entity)
        self.unpack_bombs()
        if self.game.current is not place:
            self.load_place()
        else:
            if died:
                x, y = died[0].x, died[0].y
                new = [item for item in place.items if item not in self.itemSpots]
                for i, item in enumerate(new):
                    dx, dy = lootOffsets[i % len(lootOffsets)]
                    self.itemSpots[item] = (x + dx, y + dy)
            self.draw_items()
            for entity in self.entities:
                health = getattr(entity, "health", 0)
                if health < getattr(entity, "lastHealth", health):
                    self.flash(entity)
                entity.lastHealth = health
            if player.health < playerHealth:
                self.flash(player)
        self.update_textures()
        self.update_markers()
        self.show_changes(before)
        self.lastNearby = self.nearby()
        self.refresh()
        if self.inventoryOpen:
            self.draw_inventory()

    def unpack_bombs(self):
        # "Bombs x3" from the shop or a chest goes straight into your bomb pouch
        player = self.player
        for item in list(player.inventory.items):
            if item.name == "Bombs x3":
                player.remove_from_inventory(item)
                player.bombs = getattr(player, "bombs", 0) + 3
                self.toast("bomb", "+3 bombs")

    def refresh(self):
        game = self.game
        place = game.current
        for character, plate in self.plates.items():
            self.update_plate(character, plate)
            self.place_entity(character)
        self.update_hud()

        hints = []
        nearby = [e for e in self.nearby() if not (isinstance(e, Container) and e.is_empty())]
        if nearby and not self.inventoryOpen:
            text, function = self.interaction(nearby[0])
            hints.append(f"{self.key_name('interact')}  {text}")
        if isinstance(place, Shop) and not self.inventoryOpen:
            hints.append(f"1-9  quick buy   {self.key_name('bag')}  sell loot")
        self.prompt = "\n".join(hints) if hints else None
        self.draw_corner()

    # ---------- end of the game ----------
    def end_run_records(self):
        if self.run:
            kills = self.stats["kills"] - self.run.get("kills", 0)
            self.records["mostKills"] = max(self.records["mostKills"], kills)
        save.save_records(self.records)

    def game_over(self):
        self.records["deaths"] += 1
        self.end_run_records()
        self.mode = "dead"
        self.mouseDown = False
        self.audio.play("death")
        self.audio.music("gameover", loop=False)
        self.open_menu("dead")

    def victory(self):
        seconds = self.play_time - self.run["start"]
        self.records["wins"] += 1
        if self.records["fastestWin"] is None or seconds < self.records["fastestWin"]:
            self.records["fastestWin"] = seconds
        self.end_run_records()
        self.mode = "won"
        self.mouseDown = False
        self.audio.music("victory", loop=False)
        self.open_menu("won")

    def quit_game(self):
        self.audio.close()
        self.destroy()


if __name__ == "__main__":
    app = App()
    app.mainloop()
