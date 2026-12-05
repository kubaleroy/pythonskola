# Hra – the Depths (full Claude edition)

A copy of Kuba's `hra` that Claude pushed as far as it could: a Game Boy style action RPG with
a village hub, guns, a dungeon run of random floors, a boss, chiptune music and menus.
The original `hra` folder was not touched. All art, music and sounds are original and made in code.

Run it:

```
python main.py
```

Needs `customtkinter` and `Pillow`. Sound uses `pygame.mixer` if it is installed. Otherwise it
uses Windows MCI (`winmm`, built into Windows, can play music and effects at once), and plain
`winsound` (music only) as the last fallback. The first start takes ~10 s to compose the music in a
background thread; the wav files are then cached in `resources/sound/`.

## Controls

Change any key in the menu: **Esc → Controls**. They are saved to `settings.json`.

| Action | Default |
|---|---|
| Walk | W A S D (arrow keys always work too) |
| Aim + shoot | Mouse, hold the left button |
| Shoot with auto aim | F |
| Dash (short burst, you can't be hit while dashing) | Space |
| Throw a bomb (at the mouse) | G |
| Talk / melee hit / open chest / shop | E |
| Reload | R |
| Drink a potion | Q |
| Next weapon | Tab or mouse wheel |
| Bag | B (in the shop: B again switches between buying and selling) |
| Sell (in the shop) | X |
| Quick buy (in the shop) | 1–9 |
| Minimap on/off | M |
| Pause menu | Esc |
| Debug agro numbers | F3 |

## How to play

Start at home, walk out to the village. The **shop** sells potions and guns. The **elder** and the
**wizard** have quests. Go north through the forest to the **dungeon gate** and step into the
portal. That starts a run through **the Depths**:

* Floors 1–4 are random mazes with rooms. Walk into a room and the bars slam shut until every
  enemy inside is dead. Cleared rooms drop a chest, and clearing the far room opens the portal down.
* Each floor is bigger and meaner (more enemies, higher levels, spikes, new enemy types).
* Floor 5 is the **Hollow Warden**, a boss with patterns: aimed spreads, rings, spirals,
  summoning minions, charging, and a faster phase 2 under half HP.
* After every floor you **choose a perk** (1 of 3): more damage, faster reload, ricochet bullets,
  vampire healing, a second life per floor... Perks last until the run ends.
* Some rooms are special (they have their own colour on the minimap):
  * **Treasure** (yellow): a golden chest, no fight.
  * **Shrine** (purple): pray once for full health and a free perk.
  * **Merchant** (blue): a trader with 5 random goods. You can sell to him too.
  * **Challenge** (orange): 3 waves of enemies, then a golden chest.
* **Elite enemies** have a gold outline: *Swift*, *Armored*, *Explosive* (blows up when it dies) or
  *Splitting* (splits in two). They give 3x xp and gold.
* Enemy shots can **poison** (green spores), **burn** (fireballs) or **slow** you (magic bolts).
* Smash **crates** for coins and hearts. **Barrels** explode, so keep your distance or shoot them near enemies.
* If you die, you wake up at home with half your gold. Beat the boss to win, then claim the
  guard's reward, or choose **endless mode** and keep going down with your perks: every 5th floor
  the Warden comes back, stronger.
* The **smith** in the shop upgrades the gun you hold, +15% damage per level, up to +3.
* **Difficulty** (Easy / Normal / Hard) is on the title and pause menus. **Records** (deepest floor,
  wins, fastest win, most kills) are kept in `records.json`.

## Features

* **Combat:** 5 guns (pistol, revolver, rifle, shotgun, blaster) with fire rate, reload time,
  piercing and spread. Mouse aiming with a crosshair, a gun sprite that points where you aim, muzzle
  flash, knockback, floating damage numbers (crits in yellow), i-frames after a hit, melee with E.
* **Enemies that shoot back:** skeletons throw bones, mushrooms spit spores, king slimes and dark
  mages fire spreads, and imps throw fireballs. They need line of sight to shoot.
* **Dungeon run:** generated with `mazes.py` (3-wide corridors) plus carved rooms, with
  `Location.get_free_tiles` used for spawns. Rooms lock, chests appear, a minimap fills in as you
  explore, and a floor indicator and boss health bar are on screen.
* **Audio:** 4 looping songs (title, hub, dungeon, boss) and 2 jingles (victory, game over),
  written as square, triangle and noise-shift-register waves in `music.py`. Over 20 sound effects:
  each gun, hits, hurt, pickup, coin, level up, death, doors, portal, boss roar and menu blips.
  Volume and mute are in the menus.
* **Menus:** title screen with a sprite parade, pause menu, a controls screen with rebinding,
  save/load to `save.json`, and game over and victory screens with stats.
* **Camera:** maps bigger than the screen scroll, so the view is up to 15×11 tiles. The hub
  screens still fit exactly.
* **New tiles** through `makeGbTiles.py`: bars, pillar, rune floor, crosshair, imp, dark mage,
  and the Hollow Warden (drawn 2× big).

### Round 2 additions

* **Game feel:** dash with i-frames, screen shake (hits, explosions, the boss), little particles in each
  enemy's colour, coins and hearts that drop on the floor and fly to you.
* **Bombs:** start with 2, buy "Bombs x3" in the shop or from the merchant, find them in chests and crates.
* **Perks** (`perks.py`), **special rooms**, **elites**, **status effects**, **endless mode**, **difficulty**,
  **records** and the **smith**, all described above.
* New art: bomb (lit fuse animation), explosion, shrine, merchant, smith, golden chest. New sounds:
  dash, explosion, fuse, crate, perk fanfare, shrine chime, elite warning, anvil clang, burn, poison, wave.

## What changed from the original

Bug fixes asked for first:

* `chase()`: ranged enemies (Skeleton) only move to a neighbour tile that is strictly better, so
  they stop jittering on their range ring. The stop check compared a value to `top3[-1][1]` (a
  position); it now uses `top3[-1][0]` (the value).
* `draw_debug_overlay` no longer runs every frame for every skeleton. It sits behind **F3** and
  redraws only when the agro map changes.
* `enemy_attack`: melee hits only happen when touching. Ranged enemies shoot projectiles instead
  of hitting from `attack_range` tiles away.
* `places.GetRandomEnemy` returns a random enemy again (it was forced to Skeleton).

Other changes:

* `Classes.py`: `Gun` has `fire_rate`, `reload_time`, `update()` and `ready()`, and reloads on
  its own when empty. `Enemy` has `power`, `shot` and `size`. `Game` has `strike`/`kill`/`respawn`
  and a `hits` list for damage numbers. `get_free_tiles(area)` can look inside a room. The agro BFS
  uses a set (it was slow on big maps). Loot is copied, so respawned enemies don't share items.
  The debug `print`s in hot paths are gone.
* `resources/levels/mazes.py`: split into `mazeFloor` + `toLetters` (`getMaze` works as before) so
  floors can carve rooms.
* `resources/tiles/tiles.py`: new letters `H` bars, `I` pillar and `u` rune floor. `getScene`
  caches tiles, so big floors build fast.
* `resources/enemies/eClasses.py`: every enemy has a power, shooters have shots, and there are
  new `Imp`, `DarkMage` and `Warden` (boss with patterns in `think()`).
* New files: `items.py` (item catalog), `dungeon.py` (floors and rooms), `music.py` (synth and
  songs), `sound.py` (playback), `menus.py` (screens), `save.py` (settings, save games, records),
  `perks.py` (perk list), `props.py` (crates, barrels, shrine, merchant, pick-ups).
* `Classes.py` round 2: `calculate_damage` reads `crit_chance` from the attacker and `damage_taken`
  from the defender (difficulty + perks), `Gun.update` takes a reload speed.
* `places.py`: the player starts with a pistol. New wizard, shopkeeper and guard NPCs, 2 new
  quests, a shop with guns, a smaller maze with a chest at the end, and forest slimes that respawn.
* `main.py`: camera, mouse combat, enemy shots, boss logic, rooms, minimap, HUD (ammo, reload bar,
  gold, potions, bombs, status), menus, and a tick that catches errors so one bug can't freeze the game.

Balance (checked with a headless simulation of a whole run):

* XP needed per level is `level * xp_per_level` (15, in `Classes.py`), so you reach about level 17
  by the boss instead of 28.
* Dungeon enemy levels follow the floor number and only partly follow your level
  (`dungeon.enemy_level`), so grinding still pays off.
* Guns and enemy hits are stronger, so fights are short. A floor 1 slime takes about 4 pistol shots,
  and about 12 enemy hits kill you on every floor.
* The Warden has ~600 HP (about 40 pistol or 22 revolver shots), and about 11 of its hits kill you.

Kept as it was on purpose: the `-len(enemies)` anti-swarm rule in `build_Aggro_level`.
