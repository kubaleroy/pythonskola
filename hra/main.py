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
from places import player, locations, start, floor1
from random import randint, choice
from types import SimpleNamespace
from PIL import Image, ImageTk

emptyScene = [",,,,,,,,,,"] * 9 # placeholder

tile = 16
speed = 84
walkTime = 0.13
idleTime = 0.5
maxDt = 0.05
sightMemory = 0.5 # how long a ranged enemy keeps its distance after losing sight
reach = 24
hitbox = (4, 10, 12, 16)
keymap = {"w": (0, -1), "up": (0, -1), "s": (0, 1), "down": (0, 1),
          "a": (-1, 0), "left": (-1, 0), "d": (1, 0), "right": (1, 0)}
startMarkers = "@&%"

messageTime = 4.0
toastTime = 2.5
hurtTime = 0.18
hurtColor = (220, 40, 40, 255)
hpColors = ((0.5, "#6abe30"), (0.25, "#fbf236"), (0, "#d95763"))
hpBack = "#45283c"
xpColor = "#5fcde4"
hudBar = 40
lootOffsets = [(0, 0), (5, 3), (-5, 3), (0, 6)]
itemTextures = {"Potion": "potionRed", "Old ring": "ring", "Slime goo": "goo", "Stick": "stick", "Sword": "sword"}

class App(ctk.CTk):
    def __init__(self, game: Game):
        super().__init__(fg_color=palette[3])

        self.title("Hra")
        self.game = game
        self.player = game.player

        self.scaling = ctk.ScalingTracker.get_window_scaling(self)
        res = self.winfo_screenwidth(), self.winfo_screenheight()
        self.resscale = 0.9

        self.pixelscale = max(1, int(res[1] * self.resscale * 0.9 / 144))
        self.uiScale = int(self.pixelscale*2/3)
        ps = self.pixelscale
        self.mapSize = (160 * ps, 144 * ps)
        self.geometry(f"{int(self.mapSize[0] / self.scaling)}x{int(self.mapSize[1] / self.scaling)}")
        self.resizable(False, False)

        self.canvas = tk.Canvas(self, width=self.mapSize[0], height=self.mapSize[1],
                                highlightthickness=0, bg=palette[3])
        self.canvas.pack()
        self.labelFont = ("Segoe UI", -3 * ps, "bold")
        self.textFont = ("Segoe UI", -int(3.5 * ps))

        # keyboard
        self.keys = set()
        self.bind("<KeyPress>", lambda event: self.key(event, True))
        self.bind("<KeyRelease>", lambda event: self.key(event, False))
        self.bind("<FocusOut>", lambda event: self.keys.clear()) #alt-tab safety
        self.after(100, self.focus_force)

        self.images = {}      # cache
        self.time = 0.0
        self.lastTick = time.perf_counter()
        self.idleStep = 0
        self.facing = "Down"
        self.walking = False
        self.hudGun = None
        self.debugOverlay = False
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
        self.globalHelperVars = {}

        self.write("WASD / arrows = walk,  E = talk / fight / open\nQ = drink a potion,  B = bag\n\n"
                   f"{game.current.name}\n{game.current.description}")
        self.load_place()
        self.refresh()
        self.after(10, self.tick)

    def image(self, name, scale=None, hurt=False, angle=0) -> ImageTk.PhotoImage:
        scale = scale or self.pixelscale
        key = (name, scale, hurt, angle)
        if key not in self.images:
            if angle != 0:
                picture = tiles.getTile(name, 1).rotate(angle, resample=Image.NEAREST).resize((tile*scale, tile*scale), Image.NEAREST)
            else:
                picture = tiles.getTile(name, scale)
                if hurt:
                    red = Image.blend(picture, Image.new("RGBA", picture.size, hurtColor), 0.6)
                    red.putalpha(picture.getchannel("A")) 
                    picture = red
            self.images[key] = ImageTk.PhotoImage(picture)
        return self.images[key]
    
    def fit_window(self):
        place = self.game.current
        scene = place.scene if place.scene else emptyScene
        self.grid = tiles.getGrid(scene)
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
        self.close_inventory()
        ps = self.pixelscale
        self.scene = place.scene if place.scene else emptyScene
        self.grid = tiles.getGrid(self.scene)
        self.width, self.height = len(self.grid) * tile, len(self.grid[0]) * tile

        self.canvas.delete("all")
        self.sceneImage = ImageTk.PhotoImage(tiles.getScene(self.scene, ps))
        self.canvas.create_image(0, 0, image=self.sceneImage, anchor="nw")
        self.agroLevels = [[0 for _ in column] for column in self.grid]
        self.agroTile = None
        self.entities = {}
        self.plates = {}
        self.markers = {}
        self.projectiles = {}
        if place.respawnEnemies and place not in self.respawnAreas.keys():
            self.respawnAreas[place] = [copy(entity) for entity in place.entities if isinstance(entity, Enemy)]
        if place.respawnEnemies and place in self.respawnAreas.keys() and len(place.entities) < 1:
            for entity in self.respawnAreas[place]:
                place.entities.append(copy(entity))
        for entity in place.entities:
            if entity.texture and entity.x is not None:
                self.entities[entity] = self.canvas.create_image(0, 0, anchor="nw")
                if isinstance(entity, Character):
                    self.plates[entity] = self.make_plate(entity)
                if getattr(entity, "quest", None):
                    self.markers[entity] = self.canvas.create_image(0, 0, anchor="nw", tags="marker")
        for entity in self.entities:
            self.place_entity(entity)
        self.update_textures()
        self.update_markers()

        self.itemPictures = {}
        self.draw_items()

        self.player.x, self.player.y = self.spawn(came_from, direction)
        self.playerPicture = self.canvas.create_image(0, 0, anchor="nw")
        self.make_hud()
        self.draw_player()
        self.draw_corner()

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
            for slide in range(1, max(self.width, self.height)):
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
        left, top = x + hitbox[0], y + hitbox[1]
        right, bottom = x + hitbox[2] - 0.01, y + hitbox[3] - 0.01
        for px, py in ((left, top), (right, top), (left, bottom), (right, bottom)):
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
            cx, cy = other.x, other.y
            if left < cx + hitbox[2] and right > cx + hitbox[0] and top < cy + hitbox[3] and bottom > cy + hitbox[1]:
                return True
        return False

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
        return int((entity.x + tile / 2) // tile), int((entity.y + 13) // tile)

    
    def isinsight(self, target, entity: Entity) -> bool:
        res = 4
        glob = self.globalHelperVars
        col = tile // res
        ttile = int((target.x + 8) // col), int((target.y + 8) // col)
        etile = int((entity.x + 8) // col), int((entity.y + 8) // col)
        dx, dy = abs(ttile[0] - etile[0]), abs(ttile[1] - etile[1])
        sx, sy = 1 if ttile[0] > etile[0] else -1, 1 if ttile[1] > etile[1] else -1
        glob["rx"], glob["ry"] = dx, dy
        checks = {}
        def lrstep(x,y):
            if x < 0 or x > dx or y < 0 or y > dy:
                return
            checks[((etile[0] + x*sx) // res, (etile[1] + y*sy) // res)] = 0
            if glob["rx"] > glob["ry"]:
                glob["rx"] -= 2*dy
                lrstep(x + 1, y)
            else:
                glob["rx"] += 2*dx
                udstep(x, y + 1)
        def udstep(x,y):
            if x < 0 or x > dx or y < 0 or y > dy:
                return
            checks[((etile[0] + x*sx) // res, (etile[1] + y*sy) // res)] = 0
            if glob["rx"] > glob["ry"]:
                glob["rx"] -= 2*dy
                lrstep(x + 1, y)
            else:
                glob["rx"] += 2*dx
                udstep(x, y + 1)
        lrstep(0, 0)
        for key in checks.keys():
            x, y = key
            if x < 0 or x >= len(self.grid) or y < 0 or y >= len(self.grid[0]):
                continue
            if self.grid[x][y] in tiles.gbSolid:
                return False
        return True


    def chase(self, enemy, dt):
        if not enemy.agro:
            return
        agro = self.agroLevels
        enemy.update_idle(dt)
        top3 = []
        width, height = len(agro), len(agro[0])
        speedMultiplier = 1.0
        tx, ty = self.feet_tile(enemy)
        if not (0 <= tx < width and 0 <= ty < height) or enemy.agro_range > agro[tx][ty]:
            if enemy.idle_for > enemy.idle_time:
                enemy.reset_idle()
                enemy.chase_cache = choice(self.game.current.get_free_tiles())
                target = (enemy.chase_cache[0]*tile, enemy.chase_cache[1]*tile)
                speedMultiplier = 0.5
            elif enemy.chase_cache is not None:
                if enemy.update_idle_walk(dt):
                    enemy.reset_idle()
                    enemy.chase_cache = None
                    return
                enemy.reset_idle()
                target = (enemy.chase_cache[0]*tile, enemy.chase_cache[1]*tile)
                speedMultiplier = 0.5
            else:
                return
        else:
            enemy.reset_idle()
            enemy.chase_cache = None
            best, target = agro[tx][ty], None
            if enemy.ranged:
                if self.isinsight(self.player, enemy):
                    enemy.lost_sight = 0
                else:
                    enemy.lost_sight += dt
            if enemy.ranged and enemy.lost_sight < sightMemory:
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
                if self.range_logic(diff,agro[nx][ny]) >= best + enemy.ranged:
                    # ring mode: only step to tiles that can still see the player
                    if diff and not self.isinsight(self.player, SimpleNamespace(x=nx * tile, y=ny * tile)):
                        continue
                    top3.append((self.range_logic(diff,agro[nx][ny]) , (nx * tile, ny * tile)))
                    if len(top3) > 3:
                        top3.pop(0)
                    best, target = self.range_logic(diff,agro[nx][ny]) , (nx * tile, ny * tile)
            if target is None:
                return
            rint = enemy.rand(dt)
            if enemy.ranged:
                rint = 0
            if rint < len(top3) and top3:
                target = top3[-1-rint][1]
        dx, dy = target[0] - enemy.x, target[1] - enemy.y
        distance = math.sqrt(dx ** 2 + dy ** 2)
        step = min(enemy.speed * dt * speedMultiplier, distance)
        if distance == 0:
            return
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

    def enemy_attack(self, enemy, dt):
        player = self.player
        distance = math.sqrt((enemy.x - player.x) ** 2 + (enemy.y - player.y) ** 2)
        if distance > enemy.attack_range * tile+tile: 
            return
        enemy.cd_counter += dt
        if enemy.cd_counter >= enemy.cd and distance < enemy.attack_range * tile:
            if not self.isinsight(player, enemy):
                return
            enemy.cd_counter = 0
            if enemy.ranged:
                projectile = enemy.shoot(player)
                if projectile:
                    self.place_projectile(projectile)
                    return
            else:
                self.do(self.game.fightE2P, enemy, quiet=True)

    def tick(self):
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
        if self.inventoryOpen:
            dx = dy = 0 
        self.walking = dx != 0 or dy != 0
        if self.walking:
            step = speed * dt
            if dx and dy:
                step /= math.sqrt(2)
            if dx and not self.move(dx, 0, step) and not dy:
                self.unstuck(dx, 0, step)
            if dy and not self.move(0, dy, step) and not dx:
                self.unstuck(0, dy, step)
            self.facing = "Left" if dx < 0 else "Right" if dx > 0 else "Up" if dy < 0 else "Down"
            self.check_exits()

        idleStep = int(self.time / idleTime)
        playerTile = self.feet_tile(self.player)
        if playerTile != self.agroTile or idleStep != self.idleStep:
            self.agroTile = playerTile
            self.agroLevels = self.player.build_Aggro_level(self.grid, self.nearby())
            if self.debugOverlay:
                self.draw_debug_overlay()
        place = self.game.current
        for entity in list(self.entities):
            if isinstance(entity, Enemy):
                self.chase(entity, dt)
                self.enemy_attack(entity, dt)
            if self.game.current is not place:
                break
        self.check_shoot(dt)
        self.draw_player()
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
        self.move_projectiles(dt)
        self.canvas.tag_raise("debug")
        self.canvas.tag_raise("inventory")
        self.after(10, self.tick)

    def check_shoot(self,dt):
        player = self.player
        if not isinstance(player.inventory.equipped_item, Gun):
            return
        gun = player.inventory.equipped_item
        gun.update(dt)
        if gun.update_hud or gun.reloading > 0:
            self.update_hud()
            gun.update_hud = gun.reloading > 0
        if not "f" in self.keys  or self.inventoryOpen: return 
        gun = player.inventory.equipped_item
        if gun.current_ammo > 0:
            closest_enemy = self.get_closest_enemy()
            if closest_enemy is None or not self.isinsight(closest_enemy, player):
                direction = keymap.get(self.facing.lower(), (0, -1))
            else:
                direction = gun.aim(closest_enemy, player)  
            for projectile in gun.shoot_projectiles(direction=direction, owner=player):
                self.place_projectile(projectile)
        self.update_hud()

    def draw_player(self):
        name = f"player{self.facing}"
        if self.walking:
            name += ["", "Walk1", "", "Walk2"][int(self.time / walkTime) % 4]
        ps = self.pixelscale
        player = self.player
        hurt = self.time < self.hurt.get(player, 0)
        self.canvas.itemconfigure(self.playerPicture, image=self.image(name, hurt=hurt))
        self.canvas.coords(self.playerPicture, int(player.x * ps), int(player.y * ps))
        items = [(player.y, self.playerPicture)] + [(e.y, item) for e, item in self.entities.items()]
        for _, item in sorted(items):
            self.canvas.tag_raise(item)
        self.canvas.tag_raise("marker")
        for character, item in self.markers.items():
            if abs(player.x - character.x) < 9 and character.y - 27 < player.y < character.y - 1:
                self.canvas.tag_raise(self.playerPicture, item)
        self.canvas.tag_raise("ui")
        self.canvas.tag_raise("corner")

    def range_logic(self, diff, input):
        mx = self.player.maxAgroLevel
        return int(mx-diff-abs(mx-diff-input))

    def draw_debug_overlay(self):
        diff = 0
        ps = self.pixelscale
        agro = self.agroLevels
        self.canvas.delete("debug")
        ranged = [e for e in self.entities if isinstance(e, Enemy) and e.ranged]
        if ranged:  # show the ring of the first ranged enemy
            diff = max(ranged[0].attack_range - 1, 1)
        agroCopy = [[self.range_logic(diff,x) for x in agros] for agros in agro]
        for rowid, row in enumerate(agroCopy):
            for colid, level in enumerate(row):
                self.canvas.create_text(rowid*16*ps+8*ps,colid*16*ps+8*ps,text=level, font=self.labelFont, anchor="nw", fill="#ffffff", tags="debug")
        self.canvas.tag_raise("debug")

    def place_entity(self, entity):
        ps = self.pixelscale
        x, y = int(entity.x * ps), int(entity.y * ps)
        self.canvas.coords(self.entities[entity], x, y)
        if entity in self.markers:
            self.canvas.coords(self.markers[entity], x, y - 11 * ps)
        if entity in self.plates:
            high = entity in self.markers and self.quest_marker(entity) is not None
            self.place_plate(self.plates[entity], x, y, high)

    def update_textures(self):
        for entity, item in self.entities.items():
            names = tiles.getFrameNames(entity.texture)
            hurt = self.time < self.hurt.get(entity, 0)
            self.canvas.itemconfigure(item, image=self.image(names[self.idleStep % len(names)], hurt=hurt))

    def build_item_hint(self, inventory, item) -> str:
        equippable = item.equippable if hasattr(item, "equippable") else False
        usable = item.usable if hasattr(item, "usable") else False
        owner = inventory.owner
        sellable = item.sellable if hasattr(item, "sellable") else False
        if owner == self.game.player and not self.inShop:
            if equippable and item is not inventory.equipped_item:
                return f"[E] Equip"
            elif equippable and item is inventory.equipped_item:
                return f"[E] Unequip"
            if usable:
                return f"[E] Use"
        if isinstance(owner, Container):
            return f"[E] Take"
        if self.inShop and owner == self.game.player:
            if sellable:
                return f"[X] Sell (for half value)"
        if self.inShop and isinstance(owner, Shop):
            return f"[E] Buy"
        return ""

    def flash(self, character):
        self.hurt[character] = self.time + hurtTime
        self.update_textures()
        self.after(int(hurtTime * 1000) + 20, self.update_textures)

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

    def check_exits(self):
        place = self.game.current
        fx, fy = self.player.x + tile / 2, self.player.y + 13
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
        self.write(text)
        self.refresh()

    def nearby(self):
        fx, fy = self.player.x + tile / 2, self.player.y + 13
        return [e for e in self.entities
                if math.sqrt((e.x + tile / 2 - fx) ** 2 + (e.y + 13 - fy) ** 2) < reach]

    def interaction(self, entity):
        if isinstance(entity, Enemy):
            return f"Fight {entity.name}", self.game.fightP2E
        return f"Talk to {entity.name}", self.game.talk

    def effect(self, name, x, y, delay=120):
        frames = tiles.getFrameNames(name)
        item = self.canvas.create_image(x * self.pixelscale, y * self.pixelscale, anchor="nw")
        for i, frame in enumerate(frames):
            self.after(i * delay, lambda f=frame: self.canvas.itemconfigure(item, image=self.image(f)))
        self.after(len(frames) * delay, lambda: self.canvas.delete(item))

    def make_plate(self, character) -> dict:
        tag = f"plate{id(character)}"
        plate = {"tag": tag, "hp": 0,
                 "shadow": self.canvas.create_text(0, 0, font=self.labelFont, fill=palette[3], anchor="s", tags=("ui", tag)),
                 "name": self.canvas.create_text(0, 0, font=self.labelFont, fill=palette[0], anchor="s", tags=("ui", tag))}
        if not isinstance(character, NPC):
            plate["border"] = self.canvas.create_rectangle(0, 0, 0, 0, fill=palette[3], width=0, tags=("ui", tag))
            plate["back"] = self.canvas.create_rectangle(0, 0, 0, 0, fill=hpBack, width=0, tags=("ui", tag))
            plate["fill"] = self.canvas.create_rectangle(0, 0, 0, 0, width=0, tags=("ui", tag))
        self.update_plate(character, plate)
        return plate

    def update_plate(self, character, plate):
        text = character.name if isinstance(character, NPC) else f"{character.name}  Lv {character.level}"
        self.canvas.itemconfigure(plate["name"], text=text)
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
        ps = self.pixelscale
        top = y - 11 * ps if high else y
        if "fill" in plate:
            self.canvas.coords(plate["border"], x + 1 * ps, top - 4 * ps, x + 15 * ps, top)
            self.canvas.coords(plate["back"], x + 2 * ps, top - 3 * ps, x + 14 * ps, top - 1 * ps)
            self.canvas.coords(plate["fill"], x + 2 * ps, top - 3 * ps, x + (2 + plate["hp"]) * ps, top - 1 * ps)
            top -= 5 * ps
        shadow = max(1, ps // 2)
        self.canvas.coords(plate["shadow"], x + 8 * ps + shadow, top + shadow)
        self.canvas.coords(plate["name"], x + 8 * ps, top)

    def make_hud(self):
        ps = self.uiScale
        self.hudGun = None
        canvas = self.canvas
        def bar(x1, y1, x2, y2, color):
            return canvas.create_rectangle(x1 * ps, y1 * ps, x2 * ps, y2 * ps, fill=color, width=0, tags=("ui", "hud"))
        def text(x, y, anchor, font):
            return canvas.create_text(x * ps, y * ps, anchor=anchor, font=font, fill=palette[0], tags=("ui", "hud"))
        smallFont = ("Segoe UI", -int(3 * ps))
        
        self.hud = {"box": canvas.create_rectangle(2 * ps, 2 * ps, (8 + hudBar + 14) * ps, 32 * ps, 
                        fill=palette[3], outline=palette[1], width=max(1, ps // 2), tags=("ui", "hud")),
                    "name": text(5, 2, "nw", self.labelFont),
                    "hpBack": bar(5, 9, 5 + hudBar, 13, hpBack),
                    "hpFill": bar(5, 9, 5 + hudBar, 13, hpColors[0][1]),
                    "hpText": text(7 + hudBar, 11, "w", smallFont),
                    "xpBack": bar(5, 16, 5 + hudBar, 18, hpBack),
                    "xpFill": bar(5, 16, 5, 18, xpColor),
                    "xpText": text(7 + hudBar, 17, "w", smallFont),
                    "ammo": text(15, 24, "w", smallFont),
                    "gun": canvas.create_image(4 * ps, 24 * ps, anchor="w", tags=("ui", "hud")),
                    "reloadBG": bar(5,29,5+hudBar,30, hpBack),
                    "reloadFill": bar(5,29,5,30, "#ddc23c")}
        self.update_hud()

    def update_hud(self):
        player = self.game.player
        ps = self.uiScale
        canvas = self.canvas
        fraction = max(player.health, 0) / max(player.max_health, 1)
        hp = round(hudBar * fraction)
        xp = round(hudBar * player.xp / (player.level * 10))
        canvas.itemconfigure(self.hud["name"], text=f"{player.name}  Lv {player.level}")
        canvas.coords(self.hud["hpFill"], 5 * ps, 9 * ps, (5 + hp) * ps, 13 * ps)
        canvas.itemconfigure(self.hud["hpFill"], fill=self.hp_color(fraction), state="normal" if hp else "hidden")
        canvas.itemconfigure(self.hud["hpText"], text=f"{max(player.health, 0)}/{player.max_health}")
        canvas.coords(self.hud["xpFill"], 5 * ps, 16 * ps, (5 + xp) * ps, 18 * ps)
        canvas.itemconfigure(self.hud["xpFill"], state="normal" if xp else "hidden")
        canvas.itemconfigure(self.hud["xpText"], text=f"{player.xp}/{player.level * 10} xp")
        if isinstance(player.inventory.equipped_item, Gun):
            gun = player.inventory.equipped_item
            if self.hudGun is not gun:
                self.hudGun = player.inventory.equipped_item
                canvas.itemconfigure(self.hud["gun"], image=self.image(self.item_texture(gun), scale=ps//2), state="normal")
            canvas.coords(self.hud["box"], 2 * ps, 2 * ps, (8 + hudBar + 14) * ps, 32 * ps)
            if gun.reloading > 0:
                filled = round(hudBar * (1 - gun.reloading / gun.reload_time))
                canvas.itemconfigure(self.hud["reloadBG"], state="normal")
                canvas.itemconfigure(self.hud["reloadFill"], state="normal")
                canvas.coords(self.hud["reloadFill"], 5 * ps, 29 * ps, (5 + filled) * ps, 30 * ps)
                canvas.itemconfigure(self.hud["ammo"], text=f"Reloading...", state="normal")
            else:
                canvas.itemconfigure(self.hud["ammo"], text=f"Ammo: {gun.current_ammo}/{gun.ammo_capacity}", state="normal")
                canvas.itemconfigure(self.hud["reloadBG"], state="hidden")
                canvas.itemconfigure(self.hud["reloadFill"], state="hidden")
        else:
            self.hudGun = None
            canvas.itemconfigure(self.hud["ammo"], text="", state="hidden")
            canvas.itemconfigure(self.hud["reloadBG"], state="hidden")
            canvas.itemconfigure(self.hud["reloadFill"], state="hidden")
            canvas.itemconfigure(self.hud["gun"], state="hidden")
            canvas.coords(self.hud["box"],2 * ps, 2 * ps, (8 + hudBar + 14) * ps, 22 * ps)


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
        left, top = self.player.x + hitbox[0], self.player.y + hitbox[1]
        right, bottom = self.player.x + hitbox[2], self.player.y + hitbox[3]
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

    def place_projectile(self, projectile):
        ps = self.pixelscale
        x, y = int(projectile.x * ps), int(projectile.y * ps)
        if projectile not in self.projectiles:
            direction = projectile.direction
            angle = -round(math.degrees(math.atan2(direction[1], direction[0]))/15)*15
            self.projectiles[projectile] = self.canvas.create_image(x, y, anchor="nw", tags="projectile", image=self.image(self.item_texture(projectile), angle=angle, scale=(ps*3)//4))
        else:
            self.canvas.coords(self.projectiles[projectile], x, y)
        

    def move_projectiles(self, dt):
        ps = self.pixelscale
        loop = self.projectiles.copy()
        for projectile in loop.keys():
            if not projectile.active and self.projectiles.get(projectile) is not None:
                self.canvas.delete(self.projectiles[projectile])
                del self.projectiles[projectile] 
                continue
            projectile.update(dt)
            e = self.entities.copy()
            e[self.player] = None
            for entity in e:
                if (isinstance(entity, Enemy) or isinstance(entity, Player)) and entity.health > 0:
                    distance = math.sqrt((projectile.x - entity.x) ** 2 + (projectile.y - entity.y) ** 2)
                    if distance < 8 and isinstance(entity, Enemy):
                        self.do(lambda: self.game.shootP2E(entity, projectile), None, quiet=True)
                    elif distance < 8 and isinstance(entity, Player):
                        self.do(lambda: self.game.shootE2P(projectile.owner, projectile), None, quiet=True)
            if projectile not in self.projectiles:
                return
            if int((projectile.y + 8) // tile) < 0 or int((projectile.y + 8) // tile) >= len(self.grid[0]) or \
               int((projectile.x + 8) // tile) < 0 or int((projectile.x + 8) // tile) >= len(self.grid):
                projectile.expire()
            elif self.grid[int((projectile.x + 8) // tile)][int((projectile.y + 8) // tile)] in tiles.gbSolid:
                projectile.expire()
            if projectile.angularV != 0:
                projectile.angle += (projectile.angularV * dt) % 360
                angstep = round(projectile.angle / 30) * 30 % 360
                if projectile.lastangle is not None and projectile.lastangle != angstep and self.projectiles.get(projectile) is not None:
                    self.canvas.itemconfigure(self.projectiles[projectile], image=self.image(self.item_texture(projectile), angle=angstep, scale=(ps*3)//4))
                projectile.lastangle = angstep
            if self.projectiles.get(projectile) is not None:
                self.canvas.coords(self.projectiles[projectile], int(projectile.x * ps), int(projectile.y * ps))

    def open_inventory(self, inventory):
        self.inventoryOpen = True
        self.currentInventory = inventory
        self.draw_inventory()

    def draw_inventory(self):
        inventory = self.currentInventory
        if inventory is None:
            return
        inventory.select_from_tuple((0, 0), math.ceil(math.sqrt(max(inventory.space, 25))))
        canvas = self.canvas
        canvas.delete("inventory")
        slots = max(math.ceil(math.sqrt(inventory.space))**2, 25)
        r = c = math.ceil(math.sqrt(slots))
        # size at ps = 1, then the biggest ps that still fits the window
        quest_units = 50 if inventory.owner == self.game.player else 0
        w_units = 2 + c * 18 - 2 + 2 + quest_units
        h_units = 2 + r * 18 - 2 + 2 + 6 + 22
        ps = max(1, min(self.uiScale + 2, int(self.mapSize[0] // w_units), int(self.mapSize[1] // h_units)))
        labelFont = ("Segoe UI", -3 * ps, "bold")
        textFont = ("Segoe UI", -int(3.5 * ps))
        size = 16 * ps        
        gap = 2 * ps         
        pad = 2 * ps
        quest_window_space = 50 * ps if inventory.owner == self.game.player else 0
        title_space = 6 * ps 
        description_space = 22 * ps
        w = pad + c * (size + gap) - gap + pad + quest_window_space    
        h = pad + r * (size + gap) - gap + pad + title_space + description_space
        left = max(0, (self.mapSize[0] - w) / 2)
        top = max(0, (self.mapSize[1] - h) / 2)

        canvas.create_rectangle(left, top, left + w, top + h, fill=palette[3], tags="inventory")
        for i in range(slots):
            x = left + pad + (i % c) * (size + gap)   
            y = top + pad + (i // c) * (size + gap) + title_space  
            canvas.create_rectangle(x, y, x + size, y + size, fill=palette[1], tags="inventory")
            if i == inventory.equipped_item_index and inventory.owner == self.game.player:
                canvas.create_rectangle(x, y, x + size, y + size,outline="#ff0000", width=max(1, ps), fill="#7b0000", stipple="gray50", tags="inventory")
            if i < len(inventory.items):
                picture = self.image(self.item_texture(inventory.items[i]), scale=ps)
                canvas.create_image(x, y, image=picture, anchor="nw", tags="inventory")
            if i >= inventory.space:
                canvas.create_rectangle(x, y, x + size, y + size, fill=palette[3], stipple="gray50", tags="inventory")
            if i == inventory.selected:
                canvas.create_rectangle(x, y, x + size, y + size, outline=palette[0], width=max(1, ps), tags="inventory")
            
        if inventory.owner == self.game.player:
            canvas.create_text(left + len(f"Gold: {inventory.owner.balance}")*ps, top + pad + 2 * ps, text=f"Gold: {inventory.owner.balance}", font=labelFont, fill=palette[0], tags="inventory")
            canvas.create_text(left + w / 2, top + pad + 2 * ps, text=f"{inventory.owner.name}'s Inventory", font=labelFont, fill=palette[0], tags="inventory")
            canvas.create_text(left + w - quest_window_space/2, top + pad + 2 * ps, text="Active Quests", font=labelFont, fill=palette[0], tags="inventory")
            
            helpp = 0
            for i, quest in enumerate(self.game.quests):
                if quest.done:
                    continue
                else:
                    helpp += 1
                    quest_text = f"{quest.name}: {quest.description}"
                    canvas.create_text(left + w - quest_window_space/2, top + pad + helpp * 20 * ps-10*ps, text=quest_text, font=textFont, fill=palette[0], anchor="n", width=quest_window_space - 4 * ps, tags="inventory")
        else:
            canvas.create_text(left + w / 2, top + pad + 2 * ps, text=f"{inventory.owner.name}", font=labelFont, fill=palette[0], tags="inventory")
        canvas.create_text(left + pad, top + h - description_space + 2 * ps, text=f"{inventory.selected_item.name}: {inventory.selected_item.description}\nValue: {inventory.selected_item.value}" if inventory.selected_item else "No item selected", font=textFont, fill=palette[0], anchor="nw", width=w - 2 * pad, tags="inventory")
        canvas.create_text(left + pad, top + h - description_space + 15 * ps, text=self.build_item_hint(inventory, inventory.selected_item),fill="#ffff00",font=textFont, tags="inventory", anchor="nw")
        canvas.tag_raise("inventory")
            
    def close_inventory(self):
        self.inventoryOpen = False
        self.currentInventory = None
        self.inShop = False
        canvas = self.canvas
        if getattr(self, 'hud', None): self.update_hud()
        canvas.delete("inventory")


    def get_closest_enemy(self):
        player = self.player
        closest_enemy = None
        closest_distance = 90000
        for entity in self.entities:
            if isinstance(entity, Enemy):
                distance = math.sqrt((entity.x - player.x) ** 2 + (entity.y - player.y) ** 2)
                if distance < closest_distance:
                    closest_distance = distance
                    closest_enemy = entity
        return closest_enemy

    def key(self, event, down):
        key = event.keysym.lower()
        if down:
            if key not in self.keys:
                self.press(key)
            self.keys.add(key)
        else:
            self.keys.discard(key)

    def press(self, key):
        game = self.game
        place = game.current
        player = game.player
        if key == "f3": #debug
            self.debugOverlay = not self.debugOverlay
            if self.debugOverlay:
                self.draw_debug_overlay()
            else:
                self.canvas.delete("debug")
            return
        if key == "e" and not self.inventoryOpen:
            nearby = self.nearby()
            if nearby and isinstance(nearby[0], Container):
                self.open_inventory(nearby[0].inventory)
            elif nearby:
                _, function = self.interaction(nearby[0])
                self.do(function, nearby[0])
            
        elif key == "e" and self.inventoryOpen:
            inventory = self.currentInventory
            if inventory.selected_item:
                if inventory.owner == player:
                    if inventory.selected_item.equippable and inventory.selected_item is not inventory.equipped_item:
                        inventory.equip(inventory.selected_item)
                        self.draw_inventory()
                    elif inventory.selected_item is inventory.equipped_item:
                        inventory.unequip()
                        self.draw_inventory()
                    if inventory.selected_item.usable:
                        self.do(game.use, inventory.selected_item)
                elif isinstance(inventory.owner, Container) and not inventory.owner.is_empty():
                    if not player.add_to_inventory(inventory.selected_item):
                        self.write("Your bag is full.")
                        return
                    container = inventory.owner
                    container.inventory.remove_item(inventory.selected_item)
                    self.draw_inventory()
                    if container.gold:
                        player.balance += container.gold
                        container.gold = 0
                    if container.is_empty():
                        container.opened = True
                        container.texture = container.open_texture
                        self.close_inventory()
        elif key == "b" and not isinstance(place, Shop) :
            if self.inventoryOpen:
                self.close_inventory()
            else:
                self.open_inventory(player.inventory)
        elif key == "escape" and self.inventoryOpen:
            self.close_inventory()
        elif (key == "r" or key == "leftMouseButton") and isinstance(player.inventory.equipped_item, Gun) and not self.inventoryOpen:#redo
            player.inventory.equipped_item.reload()
            self.update_hud()
        elif self.inventoryOpen and key in keymap.keys():
            slots = max(math.ceil(math.sqrt(self.currentInventory.space))**2, 25)
            gridsize = math.ceil(math.sqrt(slots))
            self.currentInventory.select_from_tuple(keymap[key], gridsize)
            self.draw_inventory()
        elif isinstance(place, Shop) and key == "b" and not self.inventoryOpen:
            self.open_inventory(player.inventory)
            self.inShop = True

        elif self.inShop and key == "x" and self.inventoryOpen and player.inventory.selected_item:
            item = player.inventory.selected_item
            if item.sellable:
                self.do(game.sell, item)
            else:
                self.write("You can't sell that item here.")
            

    def write(self, text):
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
                                       fill=textColor, width=int(self.mapSize[0] * 0.55), tags="corner")
            x1, y1, x2, y2 = canvas.bbox(label)
            if icon:
                picture = self.image(icon, scale=max(1, ps // 2))
                canvas.create_image(x1 - ps, (y1 + y2) // 2, image=picture, anchor="e", tags="corner")
                x1 -= picture.width() + ps
            box = canvas.create_rectangle(x1 - pad, y1 - pad, x2 + pad, y2 + pad, fill=boxColor,
                                          outline=palette[3] if boxColor != palette[3] else palette[1],
                                          width=max(1, ps // 2), tags="corner")
            canvas.tag_lower(box, label)
            bottom = y1 - pad - ps
        self.cornerArea = canvas.bbox("corner")
        if (self.cornerTop and self.cornerArea) or (self.inventoryOpen and self.cornerArea):
            canvas.move("corner", 0, 2 * ps - self.cornerArea[1])
        canvas.tag_raise("corner")

    def dodge_corner(self):
        ps = self.pixelscale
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
                "xp": sum(level * 10 for level in range(1, player.level)) + player.xp}

    def show_changes(self, before):
        now = self.snapshot()
        for item in now["items"]:
            if not any(item is old for old in before["items"]):
                self.toast(self.item_texture(item), f"+ {item.name}")
        for item in before["items"]:
            if not any(item is new for new in now["items"]):
                self.toast(self.item_texture(item), f"- {item.name}")
        if now["gold"] != before["gold"]:
            self.toast("coin", f"{now['gold'] - before['gold']:+} gold")
        if now["xp"] > before["xp"]:
            self.toast("spark", f"+{now['xp'] - before['xp']} xp")
        if now["level"] > before["level"]:
            self.toast("heart", f"Level up!  Lv {now['level']}")
        if now["hp"] < before["hp"]:
            self.toast("heart", f"-{before['hp'] - now['hp']} HP")

    def do(self, function, argument, quiet=False):
        place = self.game.current
        player = self.game.player
        before = self.snapshot()
        target = argument if isinstance(argument, Character) else None
        targetHealth = target.health if target else 0
        playerHealth = player.health
        text = function() if argument is None else function(argument)
        if not quiet or self.game.current is not place:
            self.write(text)
        died = []
        for entity, item in list(self.entities.items()):
            if entity not in place.entities:
                self.canvas.delete(item)
                del self.entities[entity]
                if entity in self.plates:
                    self.canvas.delete(self.plates.pop(entity)["tag"])
                self.effect("poof", entity.x, entity.y)
                died.append(entity)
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
            if target in self.entities and target.health < targetHealth:
                self.flash(target)
            if player.health < playerHealth:
                self.flash(player)
        self.update_textures()
        self.update_markers()
        self.show_changes(before)
        self.lastNearby = self.nearby()
        self.refresh()
        if self.inventoryOpen:
            self.draw_inventory() 

    def refresh(self):
        game = self.game
        place = game.current
        for character, plate in self.plates.items():
            self.update_plate(character, plate)
            self.place_entity(character)
        self.update_hud()

        hints = []
        nearby = [e for e in self.nearby() if not (isinstance(e, Container) and e.is_empty())]
        if nearby:
            text, function = self.interaction(nearby[0])
            hints.append(f"E  {text}")
        if isinstance(place, Shop):
            stock = "   ".join(f"{i + 1}  {item.name} {item.value}g" for i, item in enumerate(place.stock.items[:9]))
            hints.append(f"{stock}   X  sell loot")
        self.prompt = "\n".join(hints) if hints else None
        self.draw_corner()


game = Game(player, locations, start)
game.floor = floor1
app = App(game)
app.mainloop()
