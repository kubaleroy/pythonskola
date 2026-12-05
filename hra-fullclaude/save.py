# settings (keys, volume) and save games, both as JSON next to main.py
import json
import os
import items
from Classes import Gun

folder = os.path.dirname(os.path.abspath(__file__))
settingsFile = os.path.join(folder, "settings.json")
saveFile = os.path.join(folder, "save.json")
recordsFile = os.path.join(folder, "records.json")
difficulties = ["Easy", "Normal", "Hard"]
# damage you take, enemy health, extra elite chance
difficultyRules = {"Easy": (0.6, 0.8, 0.0), "Normal": (1.0, 1.0, 0.0), "Hard": (1.35, 1.3, 0.1)}

# action -> key (tkinter keysym, lowercase). Arrow keys always walk too, Esc always pauses.
defaultControls = {
    "up": "w", "down": "s", "left": "a", "right": "d",
    "interact": "e", "shoot": "f", "reload": "r", "potion": "q",
    "bag": "b", "swap": "tab", "sell": "x", "map": "m",
    "dash": "space", "bomb": "g",
}
controlNames = {
    "up": "Walk up", "down": "Walk down", "left": "Walk left", "right": "Walk right",
    "interact": "Talk / hit / open / buy", "shoot": "Shoot (auto aim)", "reload": "Reload",
    "potion": "Drink a potion", "bag": "Bag", "swap": "Next weapon", "sell": "Sell (in the shop)",
    "map": "Minimap on/off", "dash": "Dash", "bomb": "Throw a bomb",
}


def read(path) -> dict:
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def write(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def load_settings() -> dict:
    data = read(settingsFile)
    controls = dict(defaultControls)
    controls.update({k: v for k, v in data.get("controls", {}).items() if k in controls})
    difficulty = data.get("difficulty", "Normal")
    return {"controls": controls, "volume": data.get("volume", 0.7), "muted": data.get("muted", False),
            "difficulty": difficulty if difficulty in difficulties else "Normal"}


def save_settings(settings: dict):
    write(settingsFile, settings)


def has_save() -> bool:
    return os.path.exists(saveFile)


def save_game(game, location: str, floor: int = 0, play_time: float = 0.0):
    player = game.player
    inventory = player.inventory
    containers = [e for place in game.locations.values() for e in place.entities if hasattr(e, "opened")]
    data = {
        "version": 1,
        "player": {"name": player.name, "level": player.level, "xp": player.xp, "health": player.health,
                   "max_health": player.max_health, "attack": player.attack, "defense": player.defense,
                   "balance": player.balance, "kills": player.kills, "space": inventory.space,
                   "bombs": getattr(player, "bombs", 0)},
        "inventory": [item.name for item in inventory.items if item.name in items.catalog],
        "upgrades": [getattr(item, "upgrade", 0) for item in inventory.items if item.name in items.catalog],
        "equipped": inventory.items.index(inventory.equipped_item) if inventory.equipped_item in inventory.items else None,
        "quests": {q.name: {"accepted": q.accepted, "done": q.done} for q in game.all_quests},
        "opened": [c.name for c in containers if c.opened],
        "ringTaken": not any(item.name == "Old ring" for item in game.locations["lake"].items),
        "location": location,
        "floor": floor,
        "time": play_time,
    }
    write(saveFile, data)


def load_game(game) -> dict:
    # fills a fresh game with the saved data, returns the raw data (location, floor, time)
    data = read(saveFile)
    if not data:
        return {}
    player = game.player
    for key, value in data["player"].items():
        if key == "space":
            player.inventory.space = value
        else:
            setattr(player, key, value)
    inventory = player.inventory
    inventory.items = [items.make(name) for name in data["inventory"]]
    for item, upgrade in zip(inventory.items, data.get("upgrades", [])):
        if upgrade:
            item.upgrade = upgrade
    inventory.equipped_item = None
    inventory.update_equipped()
    if data.get("equipped") is not None and data["equipped"] < len(inventory.items):
        inventory.equip(inventory.items[data["equipped"]])
    inventory.selected = 0
    inventory.selected_item = inventory.items[0] if inventory.items else None
    game.quests = []
    for quest in game.all_quests:
        state = data["quests"].get(quest.name, {})
        quest.accepted, quest.done = state.get("accepted", False), state.get("done", False)
        if quest.accepted:
            game.quests.append(quest)
    for place in game.locations.values():
        for entity in place.entities:
            if hasattr(entity, "opened") and entity.name in data.get("opened", []):
                entity.opened = True
                entity.inventory.items = []
                entity.gold = 0
                if entity.open_texture:
                    entity.texture = entity.open_texture
    if data.get("ringTaken"):
        lake = game.locations["lake"]
        lake.items = [item for item in lake.items if item.name != "Old ring"]
    return data


# best runs, kept across save games
def load_records() -> dict:
    records = {"bestFloor": 0, "wins": 0, "deaths": 0, "fastestWin": None, "mostKills": 0, "runs": 0}
    records.update(read(recordsFile))
    return records


def save_records(records: dict):
    write(recordsFile, records)
