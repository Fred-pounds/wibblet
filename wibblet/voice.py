"""Talk to your pet: push-to-talk speech-to-text. Never always-listening.

The microphone is on only after you ask (right-click → 🎤 Talk to me, or `fun listen`), and it stops
when you stop talking, after 20 seconds, or when you click the pet. Audio stays in memory; a local
engine gets a short-lived temp file in ~/.wibblet/voice/tmp that is removed right after.

Engines, in the order "auto" tries them:
  local   faster-whisper in ~/.wibblet/voice/venv (`fun voice setup` installs it), or a whisper.cpp
          binary (whisper-cli) with a ggml model in ~/.wibblet/voice/. Nothing leaves the computer.
  cloud   only if you turn it on (`fun voice cloud on`): the Whisper endpoint of your Groq or OpenAI
          brain, with the key you already saved. The recording goes to that provider.

Setting `voice`: {"engine": "auto"|"local"|"cloud", "cloud": bool, "speak": bool, "model": "base"}.
"""
import glob
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request
import uuid
import wave

from wibblet import APP_DIR, core

from wibblet.voice_dsp import (CHUNK, MAX_SECS, NOTHING_AFTER, RATE, SILENCE_END, WARMUP,  # noqa: F401
                       Endpointer, level, recorder_cmd, tidy_audio, wake_match)

VOICE_DIR = os.path.join(core.HOME, "voice")
VENV = os.path.join(VOICE_DIR, "venv")
CLOUD = {"groq": ("https://api.groq.com/openai/v1", "whisper-large-v3-turbo"),
         "openai": ("https://api.openai.com/v1", "gpt-4o-mini-transcribe")}
MODELS = ("tiny", "base", "small")


class VoiceError(Exception):
    pass


def config():
    v = core.settings().get("voice") or {}
    return {"engine": v.get("engine") if v.get("engine") in ("auto", "local", "cloud") else "auto",
            "cloud": bool(v.get("cloud")), "speak": bool(v.get("speak")), "wake": bool(v.get("wake")),
            "model": v.get("model") if v.get("model") in MODELS else "base"}


def save(**kw):
    v = dict(core.settings().get("voice") or {})
    v.update(kw)
    core.set_setting("voice", v)
    return config()


class Recording:
    """One push-to-talk recording. start(); later .result is (pcm_bytes, why) or an error."""

    def __init__(self, on_level=None, on_done=None, cmd=None):
        self.cmd = cmd or recorder_cmd()
        self.on_level, self.on_done = on_level, on_done
        self.proc, self.stopped = None, threading.Event()
        self.pcm, self.why, self.error = b"", None, None

    def start(self):
        if not self.cmd:
            raise VoiceError("I can't find a way to record. Install pulseaudio-utils (parecord) or alsa-utils.")
        self.proc = subprocess.Popen(self.cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        threading.Thread(target=self._run, daemon=True).start()
        return self

    def stop(self):
        """You clicked: stop now and keep what we have."""
        self.stopped.set()

    def _run(self):
        ep, buf = Endpointer(), bytearray()
        try:
            while not self.stopped.is_set():
                chunk = self.proc.stdout.read(CHUNK)
                if not chunk:
                    self.error = "The microphone stopped (is one plugged in and allowed?)"
                    break
                buf += chunk
                lv = level(chunk)
                if self.on_level:
                    self.on_level(lv)
                why = ep.feed(lv)
                if why:
                    self.why = why
                    break
            else:
                self.why = "stopped" if ep.heard or len(buf) > RATE else "nothing"
        finally:
            try:
                self.proc.terminate()
                self.proc.wait(timeout=2)
                self.proc.stdout.close()
            except Exception:
                pass
        self.pcm = bytes(buf)
        if self.on_done:
            self.on_done(self)


def to_wav(pcm):
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm)
    return out.getvalue()


# ---------------------------------------------------------------- engines
def _venv_python():
    py = os.path.join(VENV, "bin", "python")
    return py if os.path.exists(py) else None


def local_engine():
    """('faster-whisper', python) or ('whisper.cpp', (binary, model)) or None."""
    py = _venv_python()
    if py and os.path.exists(os.path.join(VOICE_DIR, "faster-whisper.ok")):
        return "faster-whisper", py
    binary = next((shutil.which(b) for b in ("whisper-cli", "whisper-cpp") if shutil.which(b)), None)
    binary = binary or next(iter(glob.glob(os.path.join(VOICE_DIR, "bin", "whisper-cli"))), None)
    models = sorted(glob.glob(os.path.join(VOICE_DIR, "ggml-*.bin")))
    if binary and models:
        return "whisper.cpp", (binary, models[0])
    return None


def cloud_engine():
    """(provider, base, model, key) when cloud voice is on and the brain is Groq or OpenAI."""
    if not config()["cloud"]:
        return None
    from wibblet.ai import providers
    p = providers.current()
    if p in CLOUD and providers.get_key(p):
        base, model = CLOUD[p]
        return p, base, model, providers.get_key(p)
    return None


def engine():
    """What will turn speech into text right now: ('local', name) / ('cloud', provider) / (None, why)."""
    c = config()
    if c["engine"] in ("auto", "local"):
        loc = local_engine()
        if loc:
            return "local", loc[0]
    if c["engine"] in ("auto", "cloud"):
        cl = cloud_engine()
        if cl:
            return "cloud", cl[0]
    return None, "no engine"


FW_SCRIPT = r"""
import sys, json, wave
import numpy as np
from faster_whisper import WhisperModel
with wave.open(sys.argv[1]) as w:  # our own 16 kHz mono wav: skip PyAV, whose API keeps changing
    audio = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768.0
m = WhisperModel(sys.argv[2], device="cpu", compute_type="int8", download_root=sys.argv[3])
segs, info = m.transcribe(audio, beam_size=1, vad_filter=True)
print(json.dumps({"text": " ".join(s.text.strip() for s in segs), "lang": info.language}))
"""


def _local(wav, kind, how):
    os.makedirs(os.path.join(VOICE_DIR, "tmp"), mode=0o700, exist_ok=True)
    fd, path = tempfile.mkstemp(suffix=".wav", dir=os.path.join(VOICE_DIR, "tmp"))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(wav)
        if kind == "faster-whisper":
            r = subprocess.run([how, "-c", FW_SCRIPT, path, config()["model"], os.path.join(VOICE_DIR, "models")],
                               capture_output=True, text=True, timeout=180)
            if r.returncode:
                raise VoiceError("The local speech engine failed: " + (r.stderr.strip().splitlines() or ["?"])[-1][:160])
            return json.loads(r.stdout.strip().splitlines()[-1])["text"]
        binary, model = how
        r = subprocess.run([binary, "-m", model, "-f", path, "-nt", "-np", "-l", "auto"],
                           capture_output=True, text=True, timeout=180)
        if r.returncode:
            raise VoiceError("whisper.cpp failed: " + (r.stderr.strip().splitlines() or ["?"])[-1][:160])
        return " ".join(r.stdout.split())
    finally:
        os.unlink(path)  # our own short-lived temp recording, never your files


def _multipart(fields, filename, data):
    b = uuid.uuid4().hex
    out = io.BytesIO()
    for k, v in fields.items():
        out.write(f"--{b}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode())
    out.write(f"--{b}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{filename}\"\r\n"
              f"Content-Type: audio/wav\r\n\r\n".encode())
    out.write(data)
    out.write(f"\r\n--{b}--\r\n".encode())
    return out.getvalue(), f"multipart/form-data; boundary={b}"


def _cloud(wav, provider, base, model, key):
    from wibblet.ai import providers
    body, ctype = _multipart({"model": model, "response_format": "json", "temperature": "0"}, "speech.wav", wav)
    req = urllib.request.Request(base + "/audio/transcriptions", data=body, method="POST",
                                 headers={"Content-Type": ctype, "Authorization": f"Bearer {key}",
                                          "User-Agent": providers.UA})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r).get("text", "")
    except urllib.error.HTTPError as e:
        e.close()  # an error response still holds its connection open
        raise VoiceError(providers.scrub(f"{providers.label(provider)} couldn't hear it (error {e.code}).", key))
    except (urllib.error.URLError, TimeoutError, OSError):
        raise VoiceError(f"I can't reach {providers.label(provider)} right now (offline?) 📡")


def transcribe(pcm):
    """Speech (raw 16 kHz pcm) -> text. Raises VoiceError with a friendly message."""
    if len(pcm) < RATE // 2:  # under a quarter second
        return ""
    wav = to_wav(tidy_audio(pcm))
    c = config()
    if c["engine"] in ("auto", "local"):
        loc = local_engine()
        if loc:
            return clean(_local(wav, *loc))
    if c["engine"] in ("auto", "cloud"):
        cl = cloud_engine()
        if cl:
            return clean(_cloud(wav, *cl))
    raise VoiceError(SETUP_HINT)


SETUP_HINT = ("I need ears first 🎧 Run  fun voice setup  to install free offline speech-to-text, or "
              "fun voice cloud on  to use your Groq/OpenAI brain for it.")
_JUNK = re.compile(r"^\W*$|^\s*(\[[^\]]*\]|\([^)]*\))\s*$|^(thanks? (you )?for watching\W*)$", re.I)


def clean(text):
    """Whisper hears "[BLANK_AUDIO]" or "Thank you for watching" in silence: drop those."""
    text = " ".join((text or "").split())
    return "" if _JUNK.match(text) else text


# ---------------------------------------------------------------- what you meant
_REMIND = re.compile(r"^(?:please\s+)?(?:remind me to|remind me|add(?: a)? (?:to-?do|task)(?: to)?|add|"
                     r"put(?: down)?|note(?: down)?)\s+(.+)$", re.I)
_WHEN = re.compile(r"\s+(today|tonight|tomorrow|next week|in \d+ days?|on (?:mon|tues|wednes|thurs|fri|satur|sun)day"
                   r"|(?:mon|tues|wednes|thurs|fri|satur|sun)day)[.!]?$", re.I)
_DO = re.compile(r"^(?:please\s+)?(?:can you\s+|could you\s+)?(?:do this:?\s+|go and\s+)?"
                 r"((?:find|move|rename|tidy|clean up|organi[sz]e|open|make a folder|trash)\b.+)$", re.I)


def route(text):
    """('todo', text, due) / ('do', goal) / ('chat', text)."""
    t = text.strip().rstrip(".!")
    m = _REMIND.match(t)
    if m and not m.group(1).lower().startswith(("me ", "you ")):
        what, due = m.group(1), None
        w = _WHEN.search(what)
        if w:
            what, due = what[: w.start()], core.parse_due(w.group(1).lower().replace("on ", "").replace("tonight", "today"))
        what = re.sub(r"\s+to my (?:to-?do )?list$|\s+to (?:the|my) list$", "", what, flags=re.I)
        return ("todo", what[:1].upper() + what[1:], due) if what else ("chat", text)
    m = _DO.match(t)
    if m:
        return ("do", m.group(1))
    return ("chat", text)


# ---------------------------------------------------------------- speaking back (optional, local)
def speak(text):
    """Read a reply aloud with the computer's own voice (speech-dispatcher), if you turned it on."""
    if not config()["speak"] or not shutil.which("spd-say"):
        return False
    plain = re.sub(r"[^\w\s,.!?'’:;()-]", "", text)[:400]
    if plain.strip():
        subprocess.Popen(["spd-say", "--", plain], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True


# ---------------------------------------------------------------- local install (fun voice setup)
def install_local(model="base", log=print):
    """Make ~/.wibblet/voice/venv with faster-whisper. Downloads Python packages (~400 MB) now and the
    speech model (~75-150 MB) on first use, from PyPI and Hugging Face."""
    os.makedirs(VOICE_DIR, exist_ok=True)
    uv = None
    if not _venv_python():
        log("🧰 Making a private Python folder for the speech engine…")
        r = subprocess.run(["/usr/bin/python3", "-m", "venv", VENV], capture_output=True, text=True)
        if r.returncode:  # Debian/Ubuntu without python3-venv: uv can still make one
            uv = shutil.which("uv")
            if not uv:
                raise VoiceError("Python can't make a venv here. Install it with: sudo apt install python3-venv")
            subprocess.run([uv, "venv", "--python", "/usr/bin/python3", VENV], check=True)
    log("📦 Installing faster-whisper (this takes a minute)…")
    if uv:
        subprocess.run([uv, "pip", "install", "--python", _venv_python(), "faster-whisper"], check=True)
    else:
        subprocess.run([_venv_python(), "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
                        "faster-whisper"], check=True)
    with open(os.path.join(VOICE_DIR, "faster-whisper.ok"), "w") as f:
        f.write(time.strftime("%Y-%m-%d"))
    save(model=model if model in MODELS else "base")
    log("🎧 Downloading the speech model the first time you talk (once).")


# ---------------------------------------------------------------- hands-free: shortcut and wake word
KEYS = "org.gnome.settings-daemon.plugins.media-keys"
KB = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/wibblet-talk/"
HOTKEY = "<Super><Alt>r"


def _gs(*args):
    r = subprocess.run(["gsettings", *args], capture_output=True, text=True)
    if r.returncode:
        raise VoiceError("I can only add the shortcut on GNOME. Elsewhere, bind `fun listen` to a key "
                         "in your desktop's keyboard settings.")
    return r.stdout.strip()


def _kb_list():
    import ast
    raw = _gs("get", KEYS, "custom-keybindings")
    return list(ast.literal_eval(raw.replace("@as ", "")))


def hotkey_on():
    try:
        return shutil.which("gsettings") is not None and KB in _kb_list()
    except (VoiceError, ValueError, SyntaxError):
        return False


def set_hotkey(on, binding=HOTKEY):
    """Add (or remove) a GNOME shortcut that runs `fun listen`. Other shortcuts are left alone."""
    if not shutil.which("gsettings"):
        raise VoiceError("I can only add the shortcut on GNOME. Elsewhere, bind `fun listen` to a key.")
    items = [k for k in _kb_list() if k != KB]
    if on:
        fun = os.path.expanduser("~/.local/bin/fun")
        _gs("set", KEYS, "custom-keybindings", str(items + [KB]))
        _gs("set", f"{KEYS}.custom-keybinding:{KB}", "name", "Talk to your Wibblet pet")
        _gs("set", f"{KEYS}.custom-keybinding:{KB}", "command", f"{fun} listen")
        _gs("set", f"{KEYS}.custom-keybinding:{KB}", "binding", binding)
    else:
        _gs("set", KEYS, "custom-keybindings", str(items) if items else "@as []")
        for key in ("name", "command", "binding"):
            subprocess.run(["gsettings", "reset", f"{KEYS}.custom-keybinding:{KB}", key], capture_output=True)
    return on


def wake_ready():
    """The wake word needs the offline engine (it never uses the cloud)."""
    eng = local_engine()
    return bool(eng and eng[0] == "faster-whisper")


def wake_command(names):
    return [_venv_python(), os.path.join(APP_DIR, "bin", "wake_listener.py"), "--names", ",".join(names),
            "--models", os.path.join(VOICE_DIR, "models"), "--command-model", config()["model"]]
