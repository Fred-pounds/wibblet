"""🎤 Talk to me: push-to-talk on the pet, and the 'give me ears' window."""
import wibblet.pet  # noqa: F401  (GTK setup)
import json
import subprocess
import threading
import time

from gi.repository import GLib, Gtk

from wibblet.ai import brain
from wibblet import core
from wibblet.ai import providers
from wibblet import voice

BARS = "▁▂▃▄▅▆▇█"


def listen(pet):
    """Start listening (or stop, if already listening). Called from the menu, `fun listen` and clicks."""
    if getattr(pet, "recording", None):
        pet.recording.stop()
        return
    kind, _ = voice.engine()
    if not kind:
        return ears_dialog(pet)
    if pet.mode == "sleep":
        pet.mode = "idle"
    meter = {"t": 0.0}

    def on_level(lv):
        if time.time() - meter["t"] > 0.12:
            meter["t"] = time.time()
            n = min(len(BARS) - 1, int(lv / 350))
            GLib.idle_add(lambda: pet.say(f"🎤 Listening… {BARS[n] * 3}\n(click me when you're done)", 30) and False)

    def on_done(rec):
        GLib.idle_add(lambda: heard(pet, rec) and False)

    try:
        pet.recording = voice.Recording(on_level, on_done).start()
    except voice.VoiceError as e:
        pet.recording = None
        pet.say(str(e), 8)
        return
    pet.say("🎤 Listening…\n(click me when you're done)", 30)


def heard(pet, rec):
    pet.recording = None
    if rec.error:
        pet.say(f"🙉 {rec.error}", 7)
        return
    if rec.why == "nothing":
        pet.say("🙉 I didn't hear anything. Try again? (If you talked, your mic may be turned down: "
                "Settings → Sound → Input)", 7)
        return
    pet.say("✍️ …", 30)

    def work():
        try:
            text, err = voice.transcribe(rec.pcm), None
        except voice.VoiceError as e:
            text, err = "", str(e)
        GLib.idle_add(lambda: act(pet, text, err) and False)
    threading.Thread(target=work, daemon=True).start()


def act(pet, text, err=None):
    if err:
        pet.say(err, 9)
        return
    if not text:
        pet.say("🙉 I didn't catch that. Try again?", 5)
        return
    what = voice.route(text)
    if what[0] == "todo":
        item = core.add_todo(what[1], what[2], "you")
        when = f" (due {item['due']})" if item.get("due") else ""
        pet.do_trick("jump")
        pet.say(f"📝 Added: {item['text'][:60]}{when}", 6)
        voice.speak(f"Added {item['text']}")
        return
    if what[0] == "do":
        from wibblet.pet import doer_ui
        if not brain.connected():
            pet.say("I need a brain for jobs. Right-click me → 🧠 Connect a brain", 7)
            return
        doer_ui.start(pet, what[1])
        return
    pet.say(f"💬 “{text[:70]}”", 4)
    pet.open_chat()
    if pet.chat_win:
        pet.chat_win.from_voice = True
        pet.chat_win.entry.set_text(text)
        pet.chat_win.send()


def ears_dialog(pet):
    """No speech engine yet: offer offline ears, or the cloud brain's, explaining where audio goes."""
    d = Gtk.Dialog(title="Give me ears 🎧")
    d.set_keep_above(True)
    box = d.get_content_area()
    for side in ("start", "end", "top", "bottom"):
        getattr(box, f"set_margin_{side}")(18)
    box.set_spacing(10)
    lbl = Gtk.Label(xalign=0, wrap=True)
    lbl.set_max_width_chars(58)
    p = providers.current()
    cloud_ok = p in voice.CLOUD and providers.ready(p)
    lbl.set_markup(
        "<b>To talk to me I need speech-to-text.</b> I only listen after you ask, and stop when you stop.\n\n"
        "• <b>Offline (recommended)</b>: installs the free faster-whisper engine into ~/.wibblet/voice "
        "(about 400 MB now, and a 150 MB speech model the first time you talk). Your voice never leaves "
        "this computer.\n"
        + (f"• <b>Use {GLib.markup_escape_text(providers.label(p))}</b>: works right away with the key you saved, "
           "but each recording is sent to them." if cloud_ok else
           "• Or connect a Groq or OpenAI brain to use their speech-to-text (recordings go to them)."))
    box.add(lbl)
    d.add_button("Not now", Gtk.ResponseType.CANCEL)
    if cloud_ok:
        d.add_button(f"Use {providers.label(p)}", 2)
    ok = d.add_button("Install offline ears", Gtk.ResponseType.OK)
    ok.get_style_context().add_class("suggested-action")
    d.show_all()
    r = d.run()
    d.destroy()
    if r == 2:
        voice.save(cloud=True)
        pet.say(f"👂 Ears on ({providers.label(p)}). Talk to me again!", 6)
    elif r == Gtk.ResponseType.OK:
        pet.say("🧰 Installing my ears… (a minute or two)", 120)

        def work():
            try:
                voice.install_local(log=lambda m: GLib.idle_add(lambda: pet.say(m, 120) and False))
                msg = "👂 I've got ears! Right-click → 🎤 Talk to me"
            except Exception as e:
                msg = f"😿 Couldn't install the speech engine ({str(e)[:80]}). Try: fun voice setup"
            GLib.idle_add(lambda: (pet.do_trick("dance"), pet.say(msg, 10)) and False)
        threading.Thread(target=work, daemon=True).start()


# ---------------------------------------------------------------- "Hey Ricky"
class Wake:
    """Keeps bin/wake_listener.py running while the wake word is on (and stops it when it's off)."""

    def __init__(self, pet):
        self.pet, self.proc, self.names, self.fails, self.said_ready = pet, None, None, [], False
        self.last_heard = 0.0
        import atexit
        atexit.register(self.stop)

    def wanted(self):
        return voice.config()["wake"] and voice.wake_ready()

    def sync(self):
        from wibblet import characters
        names = list(dict.fromkeys([characters.name(), "Ricky"]))
        alive = self.proc is not None and self.proc.poll() is None
        if not self.wanted():
            self.stop()
            return
        if alive and names == self.names:
            return
        if self.proc is not None and not alive:
            self.fails = [t for t in self.fails if time.time() - t < 600] + [time.time()]
            if len(self.fails) >= 3:
                voice.save(wake=False)
                self.pet.say("😿 My wake-word ears keep stopping, so I switched them off. "
                             "Details: ~/.wibblet/wake.log", 9)
                self.proc = None
                return
        self.stop()
        self.start(names)

    def start(self, names):
        with open(core.HOME + "/wake.log", "a") as log:  # the child keeps its own copy of the handle
            self.proc = subprocess.Popen(voice.wake_command(names), stdout=subprocess.PIPE, stderr=log,
                                         text=True, start_new_session=True)
        self.names = names
        threading.Thread(target=self._read, args=(self.proc,), daemon=True).start()

    def stop(self):
        if self.proc is not None and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None

    def _read(self, proc):
        with proc.stdout:  # closed once the listener exits, so restarts don't leak pipes
            for line in proc.stdout:
                try:
                    msg = json.loads(line)
                except ValueError:
                    continue
                GLib.idle_add(lambda m=msg: self.on_message(m) and False)

    def on_message(self, msg):
        pet = self.pet
        if msg.get("ready") and not self.said_ready:
            self.said_ready = True
            from wibblet import characters
            pet.say(f"👂 Say “Hey {characters.name()}” any time!", 5)
        if not msg.get("wake"):
            return
        if getattr(pet, "recording", None) or time.time() - self.last_heard < 2:
            return  # already listening, or that was the tail of what you just said
        self.last_heard = time.time()
        if pet.mode == "sleep":
            pet.mode = "idle"
        pet.do_trick("jump")
        text = (msg.get("text") or "").strip()
        if text:
            act(pet, voice.clean(text))
        else:
            pet.say("👂 Yes?", 3)
            listen(pet)


def toggle_wake(pet):
    if voice.config()["wake"]:
        voice.save(wake=False)
        pet.wake.sync()
        pet.say("👂 Wake word off. Right-click me or press Super+Alt+R to talk.", 5)
        return
    if not voice.wake_ready():
        pet.say("The wake word needs my offline ears first. Let's get them!", 4)
        return ears_dialog(pet)
    voice.save(wake=True)
    pet.say("👂 Getting my ears ready… (the first time downloads a small model)", 8)
    pet.wake.sync()


def toggle_hotkey(pet):
    try:
        on = voice.set_hotkey(not voice.hotkey_on())
    except voice.VoiceError as e:
        pet.say(str(e), 8)
        return
    pet.say("⌨️ Press Super+Alt+R anywhere to talk to me!" if on else "⌨️ Shortcut removed.", 5)
