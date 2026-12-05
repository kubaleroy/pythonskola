# title screen, pause menu, controls, game over and victory screens
# a mixin: the App gets these methods, menus are drawn on the same canvas
import time
from PIL import ImageTk
from resources.tiles import tiles
from resources.tiles.makeGbTiles import uiPalette as palette
import save
import dungeon
import perks

gold = "#fbf236"
dim = "#8a8f88"


class Menus:
    # ---------- opening menus ----------
    def open_title(self):
        import places
        self.mode = "title"
        self.menuBack = None
        self.waitingKey = None
        self.hud = None
        canvas = self.canvas
        canvas.delete("all")
        village = places.locations["village"].scene
        self.set_view(len(village[0]), len(village))
        w, h = self.mapSize
        canvas.configure(scrollregion=(0, 0, w, h))
        canvas.xview_moveto(0)
        canvas.yview_moveto(0)
        self.cam = (0, 0)
        self.titleImage = ImageTk.PhotoImage(tiles.getScene(village, self.ps))
        canvas.create_image(0, 0, image=self.titleImage, anchor="nw", tags="titleBack")
        canvas.create_rectangle(0, 0, w, h, fill="#000000", stipple="gray50", width=0, tags="titleBack")
        # little parade at the bottom
        self.titleSprites = []
        for i, (name, speed_) in enumerate((("playerRightWalk", 30), ("slime", 22), ("bat", 40), ("skeleton", 26), ("imp", 34))):
            item = canvas.create_image(-40 - i * 70, h - 22 * self.ps, anchor="nw", tags="titleBack")
            self.titleSprites.append([item, -40.0 - i * 70 * self.ps / 4, speed_, name])
        self.audio.music("title")
        self.open_menu("title")

    def open_pause(self):
        self.mode = "pause"
        self.mouseDown = False
        self.keys.clear()
        self.open_menu("pause")

    def open_menu(self, name, back=None):
        if name not in ("dead", "won", "perk") and self.mode not in ("title", "pause", "dead", "won", "perk"):
            self.mode = "pause"
        self.menu = name
        self.menuBack = back
        self.menuIndex = 0
        self.waitingKey = None
        self.menuMessage = ""
        self.skip_labels(1)
        self.draw_menu()

    def close_menu(self):
        self.canvas.delete("menu")
        self.mode = "play"
        self.lastTick = time.perf_counter()
        self.keys.clear()

    # ---------- what is in each menu ----------
    def menu_items(self) -> list:
        # (text, action, adjust) - adjust is for left/right
        sound = f"Volume: {int(self.audio.volume * 100)}%   < >"
        mute = f"Sound: {'off' if self.audio.muted else 'on'}"
        hard = (f"Difficulty: {self.settings.get('difficulty', 'Normal')}   < >",
                lambda: self.change_difficulty(1), lambda amount: self.change_difficulty(1 if amount > 0 else -1))
        if self.menu == "title":
            items = [("New game", self.menu_new_game, None)]
            if save.has_save():
                items.append(("Continue", self.menu_load, None))
            items += [hard, ("Records", lambda: self.open_menu("records", "title"), None),
                      ("Controls", lambda: self.open_menu("controls", "title"), None),
                      (sound, lambda: self.change_volume(0.1, wrap=True), self.change_volume),
                      (mute, self.menu_mute, None),
                      ("Quit", self.quit_game, None)]
            return items
        if self.menu == "pause":
            items = [("Resume", self.close_menu, None), ("Save game", self.menu_save, None)]
            if save.has_save():
                items.append(("Load game", self.menu_load, None))
            items += [hard, ("Controls", lambda: self.open_menu("controls", "pause"), None),
                      (sound, lambda: self.change_volume(0.1, wrap=True), self.change_volume),
                      (mute, self.menu_mute, None),
                      ("Quit to title", self.open_title, None)]
            return items
        if self.menu == "controls":
            items = []
            for action, label in save.controlNames.items():
                key = "press a key..." if self.waitingKey == action else self.pretty_key(self.controls[action])
                items.append((f"{label}:  {key}", lambda a=action: self.wait_for_key(a), None))
            items += [("Reset to default", self.reset_controls, None), ("Back", self.menu_back, None)]
            return items
        if self.menu == "dead":
            items = [("Wake up at home (lose half your gold)", self.menu_respawn, None)]
            if save.has_save():
                items.append(("Load last save", self.menu_load, None))
            return items + [("Quit to title", self.open_title, None)]
        if self.menu == "won":
            return [("Keep going down (endless mode)", self.menu_endless, None),
                    ("Back to the village", self.menu_keep_playing, None), ("Quit to title", self.open_title, None)]
        if self.menu == "perk":
            return [(f"{perk.name}:  {perk.text}", lambda p=perk: self.take_perk(p), None) for perk in self.perkChoices]
        if self.menu == "records":
            return [("Back", self.menu_back, None)]
        return []

    def menu_text(self) -> tuple:
        # title, lines under it
        if self.menu == "title":
            return "HRA", ["~ the Depths ~"]
        if self.menu == "pause":
            place = self.game.current
            lines = [place.name, f"Level {self.player.level}   {self.player.balance} gold   time {self.time_text()}"]
            if self.perks:
                lines.append("Perks: " + ", ".join(perks.byKey[key].name for key in self.perks))
            return "Paused", lines
        if self.menu == "controls":
            return "Controls", ["Arrow keys always walk, Esc always pauses. Mouse: aim + shoot, wheel: weapon, F3: debug"]
        if self.menu == "dead":
            floor = f"on floor {self.run['floor']} of the Depths" if self.run else f"in the {self.game.current.name.lower()}"
            return "Game over", [f"You fainted {floor}.", f"Kills {self.stats['kills']}   Level {self.player.level}   time {self.time_text()}"]
        if self.menu == "perk":
            floor = self.run["floor"] if self.run else 0
            return "Choose a perk", [f"Floor {floor} cleared!  Perks last until the run ends.",
                                     "Owned: " + (", ".join(perks.byKey[key].name for key in self.perks) or "none yet")]
        if self.menu == "records":
            r = self.records
            fastest = "-" if r["fastestWin"] is None else f"{int(r['fastestWin']) // 60}:{int(r['fastestWin']) % 60:02d}"
            return "Records", [f"Deepest floor: {r['bestFloor']}", f"Wins: {r['wins']}    Deaths: {r['deaths']}    Runs: {r['runs']}",
                               f"Fastest win: {fastest}", f"Most kills in one run: {r['mostKills']}"]
        if self.menu == "won":
            return "Victory!", ["The Hollow Warden is gone. The Depths are quiet.",
                                f"Level {self.player.level}   Kills {self.stats['kills']}   Gold {self.player.balance}   time {self.time_text()}",
                                "Go see the guard at the dungeon gate for your reward,",
                                "or keep your perks and dive deeper: every 5th floor the Warden returns, stronger."]
        return "", []

    def time_text(self) -> str:
        seconds = int(self.play_time)
        return f"{seconds // 60}:{seconds % 60:02d}"

    # ---------- drawing ----------
    def draw_menu(self):
        canvas = self.canvas
        canvas.delete("menu")
        w, h = self.mapSize
        ps = self.ps
        tags = ("menu", "screen")
        if self.menu != "title":
            canvas.create_rectangle(0, 0, w, h, fill="#000000", stipple="gray50", width=0, tags=tags)
        title, lines = self.menu_text()
        big = self.bigFont if self.menu == "title" else ("Segoe UI Black", -9 * ps, "bold")
        top = h * (0.2 if self.menu == "title" else 0.12)
        color = {"dead": "#d95763", "won": gold}.get(self.menu, palette[0])
        canvas.create_text(w / 2 + ps, top + ps, text=title, font=big, fill=palette[3], tags=tags)
        canvas.create_text(w / 2, top, text=title, font=big, fill=color, tags=tags)
        y = top + 9 * ps
        for line in lines:
            label = canvas.create_text(w / 2, y, text=line, font=self.textFont, fill=palette[1], width=w * 0.9, tags=tags)
            y = canvas.bbox(label)[3] + 2 * ps
        items = self.menu_items()
        small = self.menu in ("controls", "perk")
        font = self.textFont if small else self.menuFont
        step = (5 if small else 8) * ps
        y += (3 if small else 6) * ps
        self.menuBoxes = []
        for i, (text, action, adjust) in enumerate(items):
            selected = i == self.menuIndex
            shown = f"> {text} <" if selected else text
            canvas.create_text(w / 2 + 1, y + 1, text=shown, font=font, fill=palette[3], tags=tags)
            label = canvas.create_text(w / 2, y, text=shown, font=font, fill=gold if selected else palette[0], tags=tags)
            box = canvas.bbox(label)
            self.menuBoxes.append((0, box[1], w, box[3]))
            y += step
        if self.menuMessage:
            canvas.create_text(w / 2, y + 2 * ps, text=self.menuMessage, font=self.textFont, fill=gold, tags=tags)
        hint = "W/S or arrows: choose   Enter: pick   A/D: change   Esc: back"
        if self.menu == "perk":
            hint = "W/S or arrows: choose   Enter or click: take it"
        if self.menu == "title" and self.audio.ready != "setup":
            hint = "composing chiptunes... (first start only)"
        canvas.create_text(w / 2, h - 3 * ps, text=hint, font=self.smallFont, fill=dim, tags=tags)
        self.pin("menu")
        canvas.tag_raise("menu")

    def animate_title(self, dt):
        ps = self.ps
        w = self.mapSize[0]
        self.time += dt
        for sprite in self.titleSprites:
            item, x, speed_, name = sprite
            x += speed_ * ps * dt
            if x > w + 20:
                x = -20 * ps
            sprite[1] = x
            frames = tiles.getFrameNames(name)
            self.canvas.itemconfigure(item, image=self.image(frames[int(self.time * 4) % len(frames)]))
            self.canvas.coords(item, int(x), self.mapSize[1] - 24 * ps)
        if self.audio.ready == "setup" and getattr(self, "titleHintOld", False) is False:
            self.titleHintOld = True
            self.draw_menu()

    # ---------- input ----------
    def skip_labels(self, way):
        items = self.menu_items()
        if items:
            self.menuIndex %= len(items)

    def menu_key(self, key):
        if self.mode not in ("title", "pause", "dead", "won", "perk"):
            return
        if self.waitingKey:
            if key != "escape":
                self.set_control(self.waitingKey, key)
            self.waitingKey = None
            self.draw_menu()
            return
        items = self.menu_items()
        up = key in ("up", self.controls["up"])
        down = key in ("down", self.controls["down"], "tab")
        if up or down:
            self.menuIndex = (self.menuIndex + (-1 if up else 1)) % len(items)
            self.audio.play("select")
            self.draw_menu()
        elif key in ("return", "space", "kp_enter", self.controls["interact"]):
            self.audio.play("confirm")
            items[self.menuIndex][1]()
        elif key in ("left", "right", self.controls["left"], self.controls["right"]):
            adjust = items[self.menuIndex][2]
            if adjust:
                adjust(-0.1 if key in ("left", self.controls["left"]) else 0.1)
        elif key == "escape":
            if self.menu == "pause":
                self.close_menu()
            elif self.menu in ("controls", "records"):
                self.menu_back()

    def menu_index_at(self, event) -> int | None:
        for i, (x1, y1, x2, y2) in enumerate(getattr(self, "menuBoxes", [])):
            if y1 - 2 <= event.y <= y2 + 2:
                return i
        return None

    def menu_hover(self, event):
        index = self.menu_index_at(event)
        if index is not None and index != self.menuIndex and not self.waitingKey:
            self.menuIndex = index
            self.audio.play("select")
            self.draw_menu()

    def menu_click(self, event):
        if self.waitingKey:
            return
        index = self.menu_index_at(event)
        if index is not None:
            self.menuIndex = index
            self.audio.play("confirm")
            self.menu_items()[index][1]()

    # ---------- actions ----------
    def menu_back(self):
        if self.menuBack == "title":
            self.open_menu("title")
        else:
            self.open_menu("pause")

    def menu_new_game(self):
        self.new_game()
        self.close_menu()
        self.start_playing()

    def menu_save(self):
        location = next((k for k, p in self.game.locations.items() if p is self.game.current), "home")
        floor = self.run["floor"] if self.run else 0
        save.save_game(self.game, location, floor, self.play_time)
        self.menuMessage = "Saved!" + ("  (floors restart from their start)" if self.run else "")
        self.audio.play("coin")
        self.draw_menu()

    def menu_load(self):
        self.new_game()
        data = save.load_game(self.game)
        if not data:
            self.menuMessage = "Could not read the save file."
            self.draw_menu()
            return
        self.play_time = data.get("time", 0.0)
        self.close_menu()
        location = data.get("location", "home")
        if location == "depths":
            self.game.current = self.game.locations["dungeon"]
            self.load_place()
            self.start_run(max(1, data.get("floor", 1)))
        else:
            self.game.current = self.game.locations.get(location, self.game.locations["home"])
            self.start_playing("Game loaded.")

    def menu_respawn(self):
        self.leave_run("home")
        text = self.game.respawn()
        self.close_menu()
        self.start_playing(text)

    def menu_endless(self):
        self.run["endless"] = True
        self.offer_perks()

    def menu_keep_playing(self):
        self.leave_run("dungeon")
        self.close_menu()
        self.start_playing("You are back at the dungeon gate. The guard has something for you.")

    def change_volume(self, amount, wrap=False):
        volume = self.audio.volume + amount
        if wrap and volume > 1.01:
            volume = 0.0
        self.audio.set_volume(volume)
        if self.audio.muted and amount > 0:
            self.audio.toggle_mute()
        self.store_settings()
        self.audio.play("select")
        self.draw_menu()

    def change_difficulty(self, way):
        names = save.difficulties
        now = names.index(self.settings.get("difficulty", "Normal"))
        self.settings["difficulty"] = names[(now + way) % len(names)]
        if self.game is not None:
            self.apply_modifiers()
        self.store_settings()
        self.audio.play("select")
        self.draw_menu()

    def menu_mute(self):
        self.audio.toggle_mute()
        self.store_settings()
        self.draw_menu()

    def wait_for_key(self, action):
        self.waitingKey = action
        self.draw_menu()

    def set_control(self, action, key):
        # if the key was used for something else, they swap
        for other, used in self.controls.items():
            if used == key and other != action:
                self.controls[other] = self.controls[action]
        self.controls[action] = key
        self.store_settings()

    def reset_controls(self):
        self.controls.clear()
        self.controls.update(save.defaultControls)
        self.store_settings()
        self.draw_menu()

    def store_settings(self):
        self.settings = {"controls": self.controls, "volume": self.audio.volume, "muted": self.audio.muted,
                         "difficulty": self.settings.get("difficulty", "Normal")}
        save.save_settings(self.settings)
