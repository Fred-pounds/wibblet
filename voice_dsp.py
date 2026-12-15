"""Sound helpers shared by voice.py and the wake-word listener: standard library only, so the
listener can run on the speech engine's own Python without Wibblet's GTK or settings."""
import array
import difflib
import math
import re
import shutil

RATE = 16000
CHUNK = RATE // 10 * 2          # 100 ms of 16-bit mono
MAX_SECS = 20
SILENCE_END = 1.3               # seconds of quiet after speech that end the recording
NOTHING_AFTER = 6               # seconds with no speech at all: give up
def recorder_cmd():
    """A command that writes raw 16 kHz mono 16-bit audio to stdout from the default microphone."""
    if shutil.which("parecord"):  # PulseAudio, and PipeWire's pulse layer (most desktops)
        return ["parecord", "--raw", "--format=s16le", f"--rate={RATE}", "--channels=1", "--latency-msec=50"]
    if shutil.which("pw-record"):
        return ["pw-record", "--rate", str(RATE), "--channels", "1", "--format", "s16", "-"]
    if shutil.which("arecord"):
        return ["arecord", "-q", "-f", "S16_LE", "-r", str(RATE), "-c", "1", "-t", "raw"]
    return None


def level(chunk):
    """Loudness (RMS) of a chunk of 16-bit samples, ignoring any DC offset (many laptop mics start with a
    big one that drains away over the first second: that's not sound)."""
    a = array.array("h")
    a.frombytes(chunk[: len(chunk) // 2 * 2])
    if not a:
        return 0.0
    m = sum(a) / len(a)
    return math.sqrt(sum((x - m) * (x - m) for x in a) / len(a))


def tidy_audio(pcm):
    """Filter out the DC offset (and rumble below ~20 Hz) and lift quiet recordings, for the engine."""
    a = array.array("h")
    a.frombytes(pcm[: len(pcm) // 2 * 2])
    if not a:
        return b""
    out, prev_x, prev_y, peak = [], float(a[0]), 0.0, 1.0
    skip = int(RATE * WARMUP)
    for i, x in enumerate(a):
        y = x - prev_x + 0.992 * prev_y  # one-pole high-pass (starts from the first sample: no step)
        prev_x, prev_y = x, y
        out.append(y)
        if i >= skip:  # the gain follows your voice, not the mic's start-up
            peak = max(peak, abs(y))
    gain = min(8.0, 26000.0 / peak) if peak < 26000 else 26000.0 / peak  # quiet mic: up to 8x louder
    return array.array("h", (max(-32767, min(32767, int(y * gain))) for y in out)).tobytes()


WARMUP = 0.8  # seconds while a mic settles (its start-up pop is neither the room nor you)


class Endpointer:
    """Decides when you've finished talking, from the loudness of each 100 ms chunk."""

    def __init__(self, chunk_secs=0.1):
        self.dt = chunk_secs
        self.levels = []
        self.room = []  # only the moments that weren't you talking
        self.heard = False
        self.quiet = 0.0

    def threshold(self):
        """The room's own noise: the quieter end of everything heard so far, warm-up included (with the
        offset removed, a mic's start-up is quiet enough, and you may start talking straight away)."""
        s = sorted(self.room) or [0]
        return max(250.0, s[len(s) // 5] * 2.5)

    def feed(self, lv):
        """Returns None to keep going, or why it stopped: 'done', 'nothing' or 'max'."""
        self.levels.append(lv)
        n = len(self.levels)
        if n * self.dt >= MAX_SECS:
            return "max" if self.heard else "nothing"
        if n * self.dt <= WARMUP + 1e-9 or lv <= self.threshold():
            self.room.append(lv)
        if n * self.dt <= WARMUP + 1e-9:
            return None
        if lv > self.threshold():
            self.heard, self.quiet = True, 0.0
        else:
            self.quiet += self.dt
        if self.heard and self.quiet >= SILENCE_END:
            return "done"
        if not self.heard and n * self.dt >= NOTHING_AFTER:
            return "nothing"
        return None


# ---------------------------------------------------------------- the wake word
GREETINGS = {"hey", "hi", "hello", "ok", "okay", "yo", "oi", "hiya", "ey", "a", "hay", "heyy"}


def _words(text):
    return re.findall(r"[a-z']+", (text or "").lower())


def _sound(word):
    """Spell a word roughly the way it sounds, so Ricky = Rikki = Ricki = Rickey."""
    w = word.lower()
    w = re.sub(r"'s$|'$", "", w)
    for a, b in (("ph", "f"), ("ck", "k"), ("c", "k"), ("q", "k"), ("ey$", "i"), ("ie$", "i"), ("ee", "i"),
                 ("y", "i")):
        w = re.sub(a, b, w)
    return re.sub(r"(.)\1+", r"\1", w)  # double letters count once


def _close(word, name):
    a, b = _sound(word), _sound(name)
    return a == b or (len(b) >= 4 and difflib.SequenceMatcher(None, a, b).ratio() >= 0.8)


def wake_match(text, names):
    """Was this "Hey Ricky …" (or the pet's own name)? Returns (True, what came after) or (False, "").
    The name must open the sentence, maybe after a greeting, so talking *about* Ricky doesn't wake him."""
    words = _words(text)
    for start in (0, 1):
        if start == 1 and (not words or words[0] not in GREETINGS):
            break
        if len(words) > start and any(_close(words[start], n) for n in names):
            raw = re.split(r"[\s,.!?]+", text.strip(), maxsplit=start + 1)
            rest = raw[start + 1] if len(raw) > start + 1 else ""
            return True, rest.strip(" ,.!?")
    return False, ""
