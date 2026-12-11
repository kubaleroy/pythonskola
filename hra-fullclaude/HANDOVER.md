# Handover for Claude: `hra`

## Who / how to work
- Kuba (they/them) is a student. This is their school game, and it must stay **mainly their own project**.
- **Explain before you do anything.** Answer with a plan at the level of functions, in simple words. Write code **only** when they explicitly ask ("can you add / do / fix …").
- **Never open a visible game window without asking** (they may be gaming). Headless Python checks are fine.
- **In reviews, a bug is only something that breaks what already works.** List half-built features separately, or skip them.
  - Not bugs: the Q key was removed on purpose, and the old welcome/controls text and leftover text-mode functions are planned cleanup.
  - Before saying "it doesn't refresh", check `do()`. It ends with `refresh()` and also runs `draw_inventory()` when the inventory is open.
- Don't mention the duplicate `stick` objects in `places.py`. That's test data.
- The `-len(enemies)` in `Player.build_Aggro_level` is a deliberate anti-swarm rule, not a bug.
- `../hra-fullclaude/` is a separate, fully Claude-built copy of the game (dungeon, camera, music, sound, menus, saves, bosses, perks …). Use it **only as a reference** for guiding Kuba. Never copy it in wholesale.

## Stack and files
- customtkinter window with one tk `Canvas`, Game Boy-style 16×16 tiles, drawn with PIL.
- `main.py`: `App(ctk.CTk)`, which handles all drawing, input and the game loop.
  - `tick()` → `check_shoot(dt)`, enemies (`chase`, `enemy_attack`), `move_projectiles(dt)`, HUD.
  - `image(name, scale, hurt, angle)` caches `PhotoImage`s with the key `(name, scale, hurt, angle)`. Rotation is NEAREST on the 16 px tile, then it's resized. Round angles to steps (15° or 30°).
  - `do(function, argument, quiet)` runs a game action, then deletes stickers of entities that left `place.entities` (with a `poof` effect), reloads the place if `game.current` changed, then calls `refresh()`.
  - `load_place()` calls `canvas.delete("all")` and resets `self.entities`, `self.plates`, `self.markers` and `self.projectiles` to `{}`.
  - F3 toggles the debug agro overlay (`self.debugOverlay`, `draw_debug_overlay()`).
- `Classes.py`: game logic.
  - Classes: `Entity`, `Character`, `Player`, `Projectile`, `Enemy`, `NPC`, `Container`, `Item`, `Weapon`, `Gun`, `Potion`, `Inventory`, `HomingProjectile`, `Location`, `Shop`, `Quest`.
  - `Game` includes `fightE2P`, `shootP2E` and `shootE2P`.
- `resources/enemies/eClasses.py`: `ScalingEnemy` subclasses (Slime, Bat, Mushroom, Crab, Goblin, Skeleton, Ghost, KingSlime).
  - Ranged enemies use `RANGED`, `RANGE` and a `SHOT` Projectile template.
  - Skeleton shoots `boneSpin1` with `angularV=720`.
- `places.py` holds locations. For testing, `GetRandomEnemy` is currently forced to Skeleton with 1 arena spot.
- `resources/tiles/makeGbTiles.py` generates `gbTiles.png` + `gbTiles.txt` + **`textures.py`** (`class Textures`, `NAME = "name"`, plus base names for animations like `ORBRED`). `tiles.py` imports it. Don't edit `textures.py` by hand.

## Key structures
- `place.entities`: a **list** of game objects in the current place (game logic).
- `self.entities` (in App): a **dict** `{entity object: canvas sticker id}`, used for drawing only.
- `self.projectiles`: `{projectile: sticker id}`.
- `self.plates`: `{entity: {"tag", "border", "back", "fill"}}`.
- **The player is in none of these.** They have their own sticker, `self.playerPicture`, and live in `self.game.player` (`self.player` in App).
- Units: game spots × `self.pixelscale` (`ps`) = screen pixels. `x, y` is the top-left corner of the 16×16 sprite.
- Timers count down or up by `dt` each frame (gun cooldown/reload, `enemy.cd_counter`).

## Recently done (all working)
- `Textures` is generated from makeGbTiles.
- `draw_inventory` scales the bag to fit any screen.
- Gun: fire rate, reload and the `reloaded`/`update_hud` flags. The HUD shows the gun icon, ammo and a reload bar, and the box shrinks with no gun.
- Ranged enemy AI uses a ring around the player (`range_logic`), with a jitter fix via `>= best + enemy.ranged`. Ranged enemies shoot instead of melee.
- Projectiles face their direction (`place_projectile`) and spin mid-flight via `angularV`, `angle` and `lastangle` (30° steps in `move_projectiles`).

## Open issues in `move_projectiles` (last review; Kuba may have fixed some)
Kuba added the player to the hit loop (`e[self.player] = None`), so bones now hit the player. Still wrong:
1. **Wrong shooter passed to `shootE2P`.** It calls `shootE2P(entity, projectile)`, where `entity` is the player, so the player "hits themself". Should be `shootE2P(projectile.owner, projectile)`.
2. **Crash when a bone kills the player.** `shootE2P` moves them to the start → `do()` → `load_place()` resets `self.projectiles = {}` → the loop's next `self.projectiles[projectile]` raises a KeyError. Fix: after the `do()` calls, `if projectile not in self.projectiles: return`.
3. **Friendly fire.** An enemy's bone that touches another enemy calls `shootP2E`, so the player gets the kill, xp and gold. If the player has no gun, it returns "no weapon" instead. The branches need owner checks (`isinstance(projectile.owner, Player)` / `Enemy`).
4. Small issues:
   - `projectile.angle += (angularV*dt) % 360` should be `angle = (angle + angularV*dt) % 360`.
   - The `lastangle is not None` check is useless.
   - Add `if not projectile.active: break` in the entity loop, so a pierce-1 shot can't hit 2 enemies in one frame.
   - The spin starts at 0°, not the aim angle (tiny snap on the first frame).
   - The `(ps*3)//4` scale with `anchor="nw"` makes the sprite rotate off-centre. Fix by offsetting by `(16*ps - 16*scale)/2`.

## Roadmap (Kuba's order)
1. Finish enemy projectiles (the issues above), then line of sight for ranged enemies.
2. Dungeon generation, camera, sound/music, menus. Use hra-fullclaude as the reference and guide Kuba step by step.
3. Later: text-mode cleanup, an Esc menu with the controls message, and maybe changeable keybinds (one `controls` dict).
