# chiptune music + sound effects, made in code and saved as .wav
# square / triangle / noise waves like an old handheld, all songs are original
import math
import os
import wave
from array import array

rate = 22050
version = "5"   # bump to remake the files
soundDir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "resources", "sound")
names = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


# noise like the old 15-bit shift register chips
def makeNoise(length=32767):
    lfsr, out = 1, []
    for _ in range(length):
        bit = (lfsr ^ (lfsr >> 1)) & 1
        lfsr = (lfsr >> 1) | (bit << 14)
        out.append(1.0 if lfsr & 1 else -1.0)
    return out

noiseTable = makeNoise()


def midi(note: str) -> int:
    # "C4", "F#3", "Bb5" -> midi number
    semitone = names[note[0]]
    rest = note[1:]
    if rest[0] == "#":
        semitone, rest = semitone + 1, rest[1:]
    elif rest[0] == "b":
        semitone, rest = semitone - 1, rest[1:]
    return 12 * (int(rest) + 1) + semitone


def hz(number: float) -> float:
    return 440 * 2 ** ((number - 69) / 12)


def tone(kind, f0, f1, seconds, vol=0.3, duty=0.5, attack=0.004, release=0.03, decay=0.0, vibrato=0.0) -> list:
    # one sound, frequency slides from f0 to f1
    n = max(1, int(seconds * rate))
    out = [0.0] * n
    phase = 0.0
    attackN, releaseN = max(1, int(attack * rate)), max(1, int(release * rate))
    for i in range(n):
        t = i / n
        f = f0 + (f1 - f0) * t
        if vibrato:
            f *= 1 + 0.012 * vibrato * math.sin(i / rate * 2 * math.pi * 6)
        phase += f / rate
        if kind == "square":
            v = 1.0 if phase % 1 < duty else -1.0
        elif kind == "triangle":
            p = phase % 1
            v = round((4 * abs(p - 0.5) - 1) * 7.5) / 7.5  # 4-bit steps
        else:  # noise, f = how fast it changes
            v = noiseTable[int(phase) % len(noiseTable)]
        env = min(1.0, i / attackN, (n - i) / releaseN)
        if decay:
            env *= math.exp(-decay * i / rate)
        out[i] = v * vol * env
    return out


def mix(buffer, samples, start):
    end = min(len(buffer), start + len(samples))
    for i in range(start, end):
        buffer[i] += samples[i - start]


def chord(name: str, octave: int) -> list:
    # "Am" -> [A, C, E] as midi numbers
    minor = name.endswith("m")
    root = midi(name.rstrip("m") + str(octave))
    return [root, root + (3 if minor else 4), root + 7]


# drum hits
def kick():
    return tone("triangle", 160, 40, 0.13, vol=0.55, release=0.02)

def snare():
    return tone("noise", 9000, 9000, 0.12, vol=0.22, decay=22)

def hat():
    return tone("noise", 20000, 20000, 0.03, vol=0.08, decay=60)

drums = {"k": kick, "s": snare, "h": hat}


def song(bpm, bars, lead=None, chords=None, bass="pump", arp=True, beat=None, leadDuty=0.25, leadVol=0.16) -> list:
    # lead = 8th notes "C5 . E5 -" ('.' holds, '-' rest), chords = one or two per bar
    beatTime = 60 / bpm
    total = int(bars * 4 * beatTime * rate)
    buffer = [0.0] * total
    eighth = beatTime / 2
    # melody
    if lead:
        tokens = lead.split()
        i = 0
        while i < len(tokens):
            if tokens[i] not in ".-":
                length = 1
                while i + length < len(tokens) and tokens[i + length] == ".":
                    length += 1
                note = tone("square", hz(midi(tokens[i])), hz(midi(tokens[i])), length * eighth * 0.92,
                            vol=leadVol, duty=leadDuty, vibrato=1 if length > 2 else 0)
                mix(buffer, note, int(i * eighth * rate))
            i += 1
    # harmony and bass from the chords
    if chords:
        slots = []
        for bar, names_ in enumerate(chords):
            parts = names_.split()
            for j, name in enumerate(parts):
                slots.append((bar * 4 + j * 4 / len(parts), 4 / len(parts), name))
        for start, length, name in slots:
            notes = chord(name, 4)
            low = chord(name, 2)
            if arp:
                order = [notes[0], notes[1], notes[2], notes[1] + 0]
                steps = int(length * 4)
                for s in range(steps):
                    f = hz(order[s % 4] + (12 if s % 8 >= 4 else 0))
                    mix(buffer, tone("square", f, f, beatTime / 4 * 0.9, vol=0.05, duty=0.125),
                        int((start + s / 4) * beatTime * rate))
            pattern = {"pump": [0, 12, 0, 12, 0, 12, 0, 12], "walk": [0, None, 7, None, 0, 0, 7, None],
                       "drive": [0, 0, 12, 0, 0, 12, 0, 12], "slow": [0, None, None, None, 7, None, None, None]}[bass]
            steps = int(length * 2)
            for s in range(steps):
                step = pattern[s % len(pattern)]
                if step is None:
                    continue
                f = hz(low[0] + step)
                mix(buffer, tone("triangle", f, f, eighth * 0.85, vol=0.32),
                    int((start + s / 2) * beatTime * rate))
    # drums, beat = 16th notes for one bar, repeats
    if beat:
        hits = beat.split()
        for bar in range(bars):
            for s, hit in enumerate(hits):
                for letter in hit:
                    if letter in drums:
                        mix(buffer, drums[letter](), int((bar * 4 + s / 4) * beatTime * rate))
    return buffer


# songs (all original)
def titleSong():
    lead = ("C5 . F5 . A5 . . . G5 . E5 . C5 . . . D5 . F5 . A5 . D6 . C6 . . . Bb5 . A5 . "
            "A5 . C6 . F6 . . . E6 . D6 . C6 . G5 . Bb5 . A5 . G5 . F5 . G5 . . . . . - .")
    return song(96, 8, lead, ["F", "C", "Dm", "Bb", "F", "C", "Bb", "C"], bass="slow",
                beat="k - - - h - - - s - - - h - - -", leadDuty=0.5, leadVol=0.13)


def hubSong():
    lead = ("E5 . G5 . C6 . G5 E5 A5 . . G5 E5 . C5 . F5 . A5 . C6 . A5 F5 G5 . . . D5 . G5 . "
            "E5 G5 C6 . B5 . G5 . A5 . C6 . E6 . D6 C6 D6 . C6 A5 B5 . G5 . C6 . . . - . - . "
            "A5 . G5 . F5 . E5 F5 G5 . E5 . C5 . . . F5 . E5 . D5 . F5 . G5 . A5 . B5 . D6 . "
            "C6 . A5 . F5 . A5 . B5 . G5 . E5 . G5 . A5 . F5 . D5 . F5 E5 D5 . . . G5 . . .")
    chords = ["C", "Am", "F", "G", "C", "Am", "Dm G", "C", "F", "C", "Dm", "G", "F", "Em", "Dm", "G"]
    return song(112, 16, lead, chords, bass="walk", beat="k - h - s - h - k - h k s - h -")


def dungeonSong():
    lead = ("A4 . . . C5 . E5 . D5 . C5 . B4 . . . C5 . . . A4 . F4 . G4 . . . B4 . D5 . "
            "E5 . . . D5 . C5 . B4 . C5 . D5 . E5 . G#4 . . . B4 . E5 . E5 . . . - . . . "
            "F5 . E5 . D5 . A4 . C5 . . . E5 . . . A5 . G5 . F5 . C5 . B4 . . . G#4 . B4 . "
            "D5 . F5 . A5 . F5 . E5 . . . C5 . A4 . D5 . . . F5 . Bb4 . G#4 . . . E4 . . .")
    chords = ["Am", "Am", "F", "G", "Am", "Am", "E", "E", "Dm", "Am", "F", "E", "Dm", "Am", "Bb", "E"]
    return song(128, 16, lead, chords, bass="drive", beat="k - h - s - h k k - h - s - h h",
                leadDuty=0.5, leadVol=0.12)


def bossSong():
    lead = ("D5 . F5 . A5 . G5 F5 E5 . D5 . C#5 . D5 . F5 . . . Bb5 . A5 G5 A5 . . . E5 . C#5 . "
            "D6 . C6 . A5 . F5 . G5 . F5 . E5 . D5 . Bb5 . A5 . G5 . D5 . C#5 . . . E5 . A5 . "
            "D6 . . . C6 . Bb5 . C6 . . . G5 . E5 . F5 . A5 . D6 . A5 . F5 . E5 . D5 . . . "
            "G5 . Bb5 . D6 . Bb5 . A5 . C#6 . E6 . C#6 . D6 . A5 . F5 . D5 . E5 . . . A4 . . .")
    chords = ["Dm", "Dm", "Bb", "A", "Dm", "Dm", "Gm", "A", "Bb", "C", "Dm", "Dm", "Gm", "A", "Dm", "A"]
    return song(156, 16, lead, chords, bass="drive", beat="k h k h s h k h k h k h s h s s")


def victorySong():
    return song(132, 3, "G4 C5 E5 G5 . E5 G5 . C6 . . . . . - - - - - - - - - -", ["C", "F G", "C"],
                bass="slow", arp=False, leadDuty=0.5, leadVol=0.17)


def gameOverSong():
    return song(84, 3, "E5 . D5 . C5 . B4 . A4 . . . G#4 . . . A4 . . . . . - -", ["Am", "E", "Am"],
                bass="slow", arp=False, leadDuty=0.5, leadVol=0.15)


# sound effects
def sfx():
    s = {}
    s["shoot"] = tone("square", 900, 250, 0.08, vol=0.25, duty=0.5)
    s["shotgun"] = [a + b for a, b in zip(tone("noise", 6000, 1500, 0.18, vol=0.35, decay=14), tone("square", 220, 70, 0.18, vol=0.2) + [0.0] * 10)]
    s["rifle"] = tone("square", 1200, 400, 0.05, vol=0.2, duty=0.25)
    s["revolver"] = [a + b for a, b in zip(tone("noise", 4000, 800, 0.16, vol=0.3, decay=18), tone("square", 500, 90, 0.16, vol=0.22))]
    s["laser"] = tone("square", 1700, 500, 0.13, vol=0.2, duty=0.25, vibrato=4)
    s["enemyShoot"] = tone("square", 420, 640, 0.08, vol=0.12, duty=0.125)
    s["hit"] = [a + b for a, b in zip(tone("noise", 7000, 7000, 0.07, vol=0.25, decay=40), tone("square", 300, 120, 0.07, vol=0.15))]
    s["hurt"] = tone("square", 420, 90, 0.2, vol=0.28, duty=0.5)
    s["pickup"] = tone("square", 1047, 1047, 0.05, vol=0.18) + tone("square", 1319, 1319, 0.05, vol=0.18) + tone("square", 1568, 1568, 0.08, vol=0.18)
    s["coin"] = tone("square", 988, 988, 0.05, vol=0.18) + tone("square", 1319, 1319, 0.18, vol=0.18, release=0.12)
    s["levelup"] = sum((tone("square", hz(n), hz(n), 0.07, vol=0.18) for n in (60, 64, 67, 72, 76, 79)), []) + tone("square", hz(84), hz(84), 0.3, vol=0.18, vibrato=3, release=0.2)
    s["poof"] = tone("noise", 3000, 500, 0.25, vol=0.3, decay=10)
    s["death"] = tone("square", 600, 70, 0.9, vol=0.25, vibrato=4, release=0.2)
    s["reload"] = tone("noise", 12000, 12000, 0.025, vol=0.2) + [0.0] * int(0.07 * rate) + tone("noise", 5000, 5000, 0.04, vol=0.25)
    s["empty"] = tone("square", 1800, 1800, 0.02, vol=0.1)
    s["lock"] = [a + b for a, b in zip(tone("square", 110, 70, 0.25, vol=0.28), tone("noise", 2000, 500, 0.25, vol=0.25, decay=12))]
    s["unlock"] = tone("square", 330, 330, 0.08, vol=0.18) + tone("square", 494, 494, 0.08, vol=0.18) + tone("square", 659, 659, 0.16, vol=0.18)
    s["portal"] = tone("triangle", 200, 900, 0.7, vol=0.35, vibrato=8, release=0.2)
    s["select"] = tone("square", 880, 880, 0.03, vol=0.12)
    s["confirm"] = tone("square", 660, 660, 0.04, vol=0.15) + tone("square", 990, 990, 0.07, vol=0.15)
    s["roar"] = [a + b for a, b in zip(tone("noise", 1500, 300, 1.0, vol=0.3, decay=2), tone("square", 140, 45, 1.0, vol=0.25, vibrato=6))]
    s["heal"] = sum((tone("triangle", hz(n), hz(n), 0.06, vol=0.4) for n in (72, 76, 79, 84)), [])
    s["spike"] = tone("noise", 15000, 6000, 0.1, vol=0.2, decay=30)
    s["swing"] = tone("noise", 3000, 9000, 0.09, vol=0.15, decay=10)
    s["step"] = tone("noise", 2500, 2500, 0.02, vol=0.05, decay=80)
    # new sounds: dash, bombs, crates, perks, shrine, elites, the smith, status effects
    s["dash"] = tone("noise", 2000, 8000, 0.12, vol=0.2, decay=8)
    s["explosion"] = [a + b for a, b in zip(tone("noise", 2500, 200, 0.7, vol=0.45, decay=4), tone("square", 90, 30, 0.7, vol=0.3))]
    s["fuse"] = tone("noise", 9000, 9000, 0.25, vol=0.08)
    s["crate"] = [a + b for a, b in zip(tone("noise", 1800, 600, 0.18, vol=0.3, decay=16), tone("square", 180, 90, 0.18, vol=0.15, duty=0.25))]
    s["perk"] = sum((tone("square", hz(n), hz(n), 0.08, vol=0.16, duty=0.25) for n in (67, 71, 74, 79, 83)), []) + tone("triangle", hz(86), hz(86), 0.35, vol=0.4, vibrato=3, release=0.25)
    s["shrine"] = sum((tone("triangle", hz(n), hz(n), 0.12, vol=0.4, vibrato=2) for n in (72, 79, 84, 91)), [])
    s["elite"] = tone("square", 160, 320, 0.3, vol=0.2, duty=0.125, vibrato=6)
    s["clang"] = [a + b for a, b in zip(tone("square", 1400, 1300, 0.3, vol=0.18, duty=0.125, decay=8), tone("noise", 9000, 4000, 0.3, vol=0.2, decay=20))]
    s["burn"] = tone("noise", 4000, 1500, 0.12, vol=0.15, decay=12)
    s["poison"] = tone("square", 300, 200, 0.12, vol=0.1, duty=0.125)
    s["wave"] = tone("square", 220, 220, 0.12, vol=0.2) + tone("square", 330, 330, 0.12, vol=0.2) + tone("square", 220, 220, 0.2, vol=0.2)
    return s


def save(path, samples):
    gain = min(1.0, 0.92 / max(max(samples), -min(samples), 0.01))  # no clipping
    data = array("h", [int(v * gain * 30000) for v in samples])
    with wave.open(path, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(data.tobytes())


songs = {"title": titleSong, "hub": hubSong, "dungeon": dungeonSong, "boss": bossSong,
         "victory": victorySong, "gameover": gameOverSong}


def makeAll(force=False) -> str:
    # writes resources/sound/*.wav once, returns the folder
    os.makedirs(soundDir, exist_ok=True)
    stamp = os.path.join(soundDir, "version.txt")
    if not force and os.path.exists(stamp) and open(stamp).read() == version:
        return soundDir
    for name, sound in sfx().items():
        save(os.path.join(soundDir, f"sfx_{name}.wav"), sound)
    for name, make in songs.items():
        save(os.path.join(soundDir, f"music_{name}.wav"), make())
    with open(stamp, "w") as f:
        f.write(version)
    return soundDir


if __name__ == "__main__":
    import time
    t = time.perf_counter()
    makeAll(force=True)
    print(f"made sounds in {time.perf_counter() - t:.1f}s -> {soundDir}")
