"""What's playing (MPRIS) and the beat listener that makes Ricky dance in time."""
import wibblet.pet  # noqa: F401  (GTK setup)
import math
import shutil
import subprocess
import threading
import time
from gi.repository import GLib, Gio

from wibblet import core


def music_status():
    """('Playing', title) for the first playing media player, else (None, None)."""
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        names = bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
                              "ListNames", None, None, Gio.DBusCallFlags.NONE, 500, None).unpack()[0]
        for n in names:
            if not n.startswith("org.mpris.MediaPlayer2."):
                continue
            props = bus.call_sync(n, "/org/mpris/MediaPlayer2", "org.freedesktop.DBus.Properties", "GetAll",
                                  GLib.Variant("(s)", ("org.mpris.MediaPlayer2.Player",)), None,
                                  Gio.DBusCallFlags.NONE, 500, None).unpack()[0]
            if props.get("PlaybackStatus") == "Playing":
                title = (props.get("Metadata") or {}).get("xesam:title") or ""
                return "Playing", title
    except GLib.Error:
        pass
    return None, None


class BeatListener:
    """Feels the beat of whatever is playing so Ricky can dance in time.

    Reads the speakers' output (the sound card's "monitor", never the microphone) at a low
    rate, tracks bass loudness, spots the kick drums and estimates the tempo. Nothing is
    stored or sent anywhere; it only runs while music is playing."""
    RATE, CHUNK = 11025, 256

    def __init__(self):
        self.proc = None
        self.energy = 0.0      # 0..1, how loud the song is right now (relative)
        self.period = 0.5      # seconds per beat
        self.last_beat = time.monotonic()
        self.hit = 0.0         # 1 right after a kick, fades out
        self.onsets = []
        self.heard = 0.0       # last time we heard anything

    def alive(self):
        return self.proc is not None and self.proc.poll() is None and time.monotonic() - self.heard < 3

    def start(self):
        if self.proc is not None and self.proc.poll() is None:
            return
        if not core.settings().get("dance_listen", True) or not shutil.which("parec"):
            return
        try:
            self.proc = subprocess.Popen(
                ["parec", "-d", "@DEFAULT_MONITOR@", "--format=s16le", f"--rate={self.RATE}", "--channels=1",
                 "--latency-msec=25", "--raw", "--client-name=Ricky dance"],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        except OSError:
            self.proc = None
            return
        threading.Thread(target=self.loop, args=(self.proc,), daemon=True).start()

    def stop(self):
        if self.proc is not None:
            try:
                self.proc.terminate()
            except OSError:
                pass
        self.proc = None

    def loop(self, proc):
        import array
        lp = 0.0
        avg = 0.0
        peak = 1e-3
        loud = 300.0
        a = 0.07  # one-pole low-pass: keeps the kick drum / bass (~130 Hz)
        while proc.poll() is None:
            raw = proc.stdout.read(self.CHUNK * 2)
            if not raw:
                break
            buf = array.array("h", raw)
            bass = total = 0.0
            for x in buf:
                lp += a * (x - lp)
                bass += lp * lp
                total += x * x
            n = len(buf) or 1
            bass, total = math.sqrt(bass / n), math.sqrt(total / n)
            now = time.monotonic()
            if total > 30:
                self.heard = now
            loud = 0.998 * loud + 0.002 * total  # the song's usual loudness (~10 s)
            self.energy = 0.9 * self.energy + 0.1 * min(1.0, 0.6 * total / max(loud, 1.0))
            avg = 0.97 * avg + 0.03 * bass
            peak = max(bass, peak * 0.999)
            self.hit = max(0.0, self.hit - 0.08)
            # a kick: clearly above the recent average, and not too soon after the last one
            if bass > avg * 1.45 and bass > 0.12 * peak and now - (self.onsets[-1] if self.onsets else 0) > 0.27:
                self.onsets = [t for t in self.onsets if now - t < 8] + [now]
                self.hit = 1.0
                self.tempo()
                # nudge the beat grid towards the kick we just heard
                ph = ((now - self.last_beat) / self.period) % 1
                if ph < 0.35 or ph > 0.65:
                    self.last_beat = now
                else:
                    self.last_beat += (ph - 0.5) * 0.15 * self.period

    def tempo(self):
        """Most common gap between kicks (folded into 75-170 bpm)."""
        ts = self.onsets
        if len(ts) < 5:
            return
        votes = {}
        for i in range(len(ts)):
            for j in range(i + 1, min(i + 5, len(ts))):
                d = ts[j] - ts[i]
                for m in (1, 2, 3, 4):
                    g = d / m
                    if 0.35 <= g <= 0.8:
                        b = round(g / 0.01)
                        votes[b] = votes.get(b, 0) + 1.0 / m
        if votes:
            best = max(votes, key=lambda b: votes[b] + 0.5 * (votes.get(b - 1, 0) + votes.get(b + 1, 0)))
            self.period = 0.85 * self.period + 0.15 * best * 0.01

    def beat(self):
        """(beat number, phase 0..1 within the beat)"""
        x = (time.monotonic() - self.last_beat) / self.period
        return int(math.floor(x)), x % 1
