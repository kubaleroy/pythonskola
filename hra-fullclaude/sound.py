# plays the music and sound effects from music.py
# pygame.mixer if it is installed, otherwise Windows MCI (winmm, can play many sounds at once),
# and plain winsound as the last fallback (one sound at a time, so music only)
import os
import threading
import music

try:
    import pygame
    pygame.mixer.init()
    backend = "pygame"
except Exception:
    pygame = None
    try:
        import ctypes
        mci = ctypes.windll.winmm.mciSendStringW
        backend = "mci"
    except Exception:
        try:
            import winsound
            backend = "winsound"
        except ImportError:
            backend = None

channels = 3  # copies of each effect, so the same sound can overlap


class Audio:
    def __init__(self, volume=0.7, muted=False):
        self.volume = volume
        self.muted = muted
        self.ready = False
        self.folder = None
        self.song = None       # what should play
        self.playing = None    # what is playing
        self.loop = True
        self.sounds = {}       # pygame sounds
        self.opened = set()    # mci aliases
        self.turn = {}         # next channel per effect
        threading.Thread(target=self.prepare, daemon=True).start()  # making the wavs takes a few seconds

    def prepare(self):
        try:
            self.folder = music.makeAll()
            self.ready = True
        except Exception as error:
            print("sound off:", error)

    def path(self, name):
        return os.path.join(self.folder, name + ".wav")

    def command(self, text):
        if backend == "mci":
            return mci(text, None, 0, 0)

    def effects(self):
        return [f[4:-4] for f in os.listdir(self.folder) if f.startswith("sfx_")]

    def setup(self):
        # called from the Tk thread once the files exist
        if backend == "pygame":
            for name in self.effects():
                self.sounds[name] = pygame.mixer.Sound(self.path("sfx_" + name))
        elif backend == "mci":
            for name in self.effects():
                for c in range(channels):
                    alias = f"sfx_{name}_{c}"
                    if self.command(f'open "{self.path("sfx_" + name)}" type mpegvideo alias {alias}') == 0:
                        self.opened.add(alias)
        self.apply_volume()

    def update(self):
        # call every frame, starts music once the files are ready
        if not self.ready:
            return
        if self.ready is True:
            self.ready = "setup"
            self.setup()
        if self.song != self.playing:
            self.start_song()

    def play(self, name):
        if self.ready != "setup" or self.muted or self.volume <= 0:
            return
        if backend == "pygame" and name in self.sounds:
            self.sounds[name].play()
        elif backend == "mci":
            c = self.turn.get(name, 0)
            self.turn[name] = (c + 1) % channels
            alias = f"sfx_{name}_{c}"
            if alias in self.opened:
                self.command(f"play {alias} from 0")

    def music(self, name, loop=True):
        self.song = name
        self.loop = loop
        if self.ready == "setup" and self.playing != name:
            self.start_song()

    def start_song(self):
        self.stop_song()
        self.playing = self.song
        if self.song is None:
            return
        path = self.path("music_" + self.song)
        if backend == "pygame":
            pygame.mixer.music.load(path)
            pygame.mixer.music.play(-1 if self.loop else 0)
        elif backend == "mci":
            self.command(f'open "{path}" type mpegvideo alias song')
            self.opened.add("song")
            self.apply_volume()
            self.command("play song repeat" if self.loop else "play song")
        elif backend == "winsound":
            flags = winsound.SND_FILENAME | winsound.SND_ASYNC | (winsound.SND_LOOP if self.loop else 0)
            if not self.muted:
                winsound.PlaySound(path, flags)

    def stop_song(self):
        if backend == "pygame":
            pygame.mixer.music.stop()
        elif backend == "mci" and "song" in self.opened:
            self.command("close song")
            self.opened.discard("song")
        elif backend == "winsound":
            winsound.PlaySound(None, 0)
        self.playing = None

    def apply_volume(self):
        level = 0 if self.muted else self.volume
        if backend == "pygame":
            pygame.mixer.music.set_volume(level * 0.6)
            for sound in self.sounds.values():
                sound.set_volume(level)
        elif backend == "mci":
            for alias in self.opened:
                part = 0.55 if alias == "song" else 1.0  # music a bit quieter than effects
                self.command(f"setaudio {alias} volume to {int(level * part * 1000)}")
        elif backend == "winsound" and self.muted:
            winsound.PlaySound(None, 0)
            self.playing = None

    def set_volume(self, volume):
        self.volume = max(0.0, min(1.0, round(volume, 1)))
        self.apply_volume()

    def toggle_mute(self):
        self.muted = not self.muted
        self.apply_volume()
        if not self.muted and backend == "winsound":
            self.playing = None  # restart the song

    def close(self):
        if backend == "mci":
            self.command("close all")
        elif backend == "winsound":
            winsound.PlaySound(None, 0)
