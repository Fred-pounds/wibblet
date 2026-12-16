#!/usr/bin/env python3
"""The "Hey Ricky" wake word. Runs only while you've turned it on, on the speech engine's own Python
(~/.wibblet/voice/venv), started and stopped by the pet.

It keeps the microphone open but only in memory: it waits for a short burst of speech, runs the tiny
offline model on its first seconds, and throws the audio away unless it starts with your pet's name.
Nothing is saved or sent anywhere. Prints one JSON line per wake:
    {"wake": true, "text": "remind me to call mum"}   (text: what you said after the name, if anything)

Usage: wake_listener.py --names Ricky,Mochi --models DIR [--command-model base]
"""
import argparse
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wibblet.voice_dsp import CHUNK, RATE, WARMUP, level, recorder_cmd, tidy_audio, wake_match  # noqa: E402

PRE_ROLL = 3          # chunks (0.3 s) kept from before the speech started
END_QUIET = 0.7       # seconds of quiet that end a burst
LONGEST = 8.0         # seconds: a burst can't run longer (TV, a long chat nearby)
WAKE_PART = 2.5       # seconds checked for the name
MIN_BURST = 0.35
GAP = 1.0             # at most one check per second (saves battery in a chatty room)


def to_float(pcm):
    import numpy as np
    return np.frombuffer(tidy_audio(pcm), np.int16).astype(np.float32) / 32768.0


class Bursts:
    """Cuts the microphone stream into bursts of speech (same loudness rules as push-to-talk)."""

    def __init__(self):
        self.n, self.room, self.pre, self.burst, self.quiet, self.talk = 0, [], [], None, 0.0, 0

    def threshold(self):
        s = sorted(self.room[-300:]) or [0]
        return max(250.0, s[len(s) // 5] * 2.5)

    def feed(self, chunk):
        """Returns a finished burst (bytes) or None."""
        self.n += 1
        lv = level(chunk)
        loud = self.n * 0.1 > WARMUP and lv > self.threshold()
        if not loud:
            self.room.append(lv)
        if self.burst is None:
            self.pre = (self.pre + [chunk])[-PRE_ROLL:]
            if loud:
                self.burst, self.quiet, self.talk = bytearray(b"".join(self.pre)), 0.0, 1
            return None
        self.burst += chunk
        self.quiet = 0.0 if loud else self.quiet + 0.1
        self.talk += 1 if loud else 0
        secs = len(self.burst) / (RATE * 2)
        if self.quiet >= END_QUIET or secs >= LONGEST:
            done, self.burst, self.pre = bytes(self.burst), None, []
            return done if self.talk * 0.1 >= MIN_BURST else None  # a click or a cough isn't worth a look
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--names", default="Ricky")
    ap.add_argument("--models", required=True)
    ap.add_argument("--command-model", default="base")
    ap.add_argument("--input", help="read raw 16 kHz audio from this file instead of the mic (for tests)")
    a = ap.parse_args()
    names = [n.strip() for n in a.names.split(",") if n.strip()]

    from faster_whisper import WhisperModel
    small = WhisperModel("tiny.en", device="cpu", compute_type="int8", download_root=a.models, cpu_threads=2)
    big = None
    prompt = "Hey " + names[0] + "."
    cmd = ["cat", a.input] if a.input else recorder_cmd()
    if not cmd:
        print(json.dumps({"error": "no recorder"}), flush=True)
        return 1
    mic = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    print(json.dumps({"ready": True}), flush=True)
    cut, last = Bursts(), 0.0
    try:
        while True:
            chunk = mic.stdout.read(CHUNK)
            if not chunk:
                if a.input:
                    return 0
                print(json.dumps({"error": "microphone stopped"}), flush=True)
                return 1
            burst = cut.feed(chunk)
            if not burst or (time.time() - last < GAP and not a.input):
                continue
            last = time.time()
            head = burst[: int(WAKE_PART * RATE) * 2]
            segs, _ = small.transcribe(to_float(head), language="en", beam_size=1, initial_prompt=prompt,
                                       without_timestamps=True, condition_on_previous_text=False)
            heard = " ".join(s.text.strip() for s in segs)
            hit, rest = wake_match(heard, names)
            if not hit:
                continue  # not for us: the audio is dropped here
            text = ""
            if len(rest.split()) >= 2:  # "Hey Ricky, remind me to …" in one breath: hear it properly
                big = big or WhisperModel(a.command_model, device="cpu", compute_type="int8",
                                          download_root=a.models)
                segs, _ = big.transcribe(to_float(burst), beam_size=1)  # no hint: it made it drop words
                full = " ".join(s.text.strip() for s in segs)
                ok, text = wake_match(full, names)
                text = text if ok else rest
            print(json.dumps({"wake": True, "text": text}), flush=True)
    except (KeyboardInterrupt, BrokenPipeError):
        return 0
    finally:
        mic.terminate()


if __name__ == "__main__":
    sys.exit(main())
