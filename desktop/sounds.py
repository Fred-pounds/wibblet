#!/usr/bin/env python3
"""Synthesizes Wibblet's little sound effects as WAV files. Usage: sounds.py OUTDIR"""
import math
import os
import random
import struct
import sys
import wave

RATE = 44100


def env(i, n, attack=0.005, release=0.6):
    t = i / RATE
    a = min(1.0, t / attack) if attack else 1.0
    r = max(0.0, 1 - (i / n)) ** (1 / max(release, 1e-3))
    return a * r


def tone(freqs, dur, vol=0.35, attack=0.005, release=0.6, slide=0.0, wave_="sine"):
    n = int(RATE * dur)
    out = []
    phase = [0.0] * len(freqs)
    for i in range(n):
        k = i / n
        v = 0.0
        for j, f in enumerate(freqs):
            f = f * (1 + slide * k)
            phase[j] += 2 * math.pi * f / RATE
            if wave_ == "sine":
                v += math.sin(phase[j])
            else:  # soft triangle-ish
                v += (2 / math.pi) * math.asin(math.sin(phase[j]))
        out.append(v / len(freqs) * vol * env(i, n, attack, release))
    return out


def seq(*parts, gap=0.0):
    out = []
    for p in parts:
        out += p + [0.0] * int(RATE * gap)
    return out


def write(path, samples):
    with wave.open(path, "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, s)) * 32000)) for s in samples))


def sounds():
    return {
        "pop": tone([520], 0.09, 0.4, 0.002, 0.25, slide=0.9),
        "tick": tone([1400], 0.03, 0.2, 0.001, 0.2),
        "boing": tone([180], 0.35, 0.4, 0.004, 0.5, slide=1.6, wave_="tri"),
        "chime": seq(tone([880, 1320], 0.16, 0.3), tone([1175, 1760], 0.32, 0.3, release=0.8)),
        "levelup": seq(*[tone([f, f * 1.5], 0.11, 0.3, release=0.5) for f in (523, 659, 784)],
                       tone([1047, 1568], 0.45, 0.32, release=0.9)),
        "loot": seq(tone([1568], 0.06, 0.25), tone([2093], 0.06, 0.25), tone([1760, 2637], 0.3, 0.28, release=0.9)),
        "plug": seq(tone([392], 0.08, 0.3, slide=0.5), tone([784], 0.18, 0.3, release=0.7)),
        "done": seq(tone([659, 988], 0.14, 0.3), tone([784, 1175], 0.14, 0.3), tone([1047, 1568], 0.5, 0.3, release=1.0)),
    }


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "sounds"
    os.makedirs(out, exist_ok=True)
    for name, smp in sounds().items():
        if name != "rain":
            write(os.path.join(out, f"{name}.wav"), smp)
    print("made sounds in", out)


if __name__ == "__main__":
    main()
