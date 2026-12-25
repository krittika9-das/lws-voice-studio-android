#!/usr/bin/env python3
"""Synthesize the two built-in royalty-free background loops (bansuri + temple bells).

Pure Python (no external sound libraries). Writes 16-bit WAVs in a temp folder and
encodes them to small MP3s with ffmpeg into app/src/main/assets/music/.

Run from the project root:  python3 scripts/make-music.py
"""
import math
import pathlib
import random
import shutil
import struct
import subprocess
import tempfile
import wave

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "app" / "src" / "main" / "assets" / "music"
SR = 44100
DUR = 24.0
N = int(SR * DUR)
TAU = 2.0 * math.pi


def write_wav(path, samples):
    peak = max(1e-9, max(abs(s) for s in samples))
    gain = 0.88 / peak
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        frames = bytearray()
        for s in samples:
            v = int(max(-1.0, min(1.0, s * gain)) * 32767)
            frames.extend(struct.pack("<h", v))
        w.writeframes(bytes(frames))


def encode(wav_path, mp3_path, bitrate="96k"):
    ff = shutil.which("ffmpeg")
    if not ff:
        raise SystemExit("ffmpeg not found on PATH")
    mp3_path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([ff, "-nostdin", "-y", "-hide_banner", "-loglevel", "error",
                    "-i", str(wav_path), "-ar", str(SR), "-ac", "1",
                    "-c:a", "libmp3lame", "-b:a", bitrate, str(mp3_path)], check=True)
    print("wrote", mp3_path.relative_to(ROOT), mp3_path.stat().st_size, "bytes")


def make_bansuri():
    """Raag Yaman flavoured bansuri phrase over a soft Sa-Pa tanpura drone."""
    random.seed(7)
    buf = [0.0] * N
    t_all = [i / SR for i in range(N)]

    # ---- tanpura drone (Sa 110 Hz, Pa 165 Hz; integer cycles over 24 s -> seamless)
    for i, t in enumerate(t_all):
        swell = 0.55 + 0.25 * math.sin(TAU * (1 / 12.0) * t)
        d = (0.090 * math.sin(TAU * 110 * t) * (0.7 + 0.3 * math.sin(TAU * 0.25 * t))
             + 0.062 * math.sin(TAU * 165 * t)
             + 0.040 * math.sin(TAU * 220 * t + 0.4) * swell
             + 0.022 * math.sin(TAU * 330 * t + 1.1)
             + 0.012 * math.sin(TAU * 440 * t + 0.2))
        buf[i] += 0.55 * d

    # ---- bansuri melody (D4=293.66 as Sa? use E4 Sa for a bright flute)
    Sa = 329.63
    notes = {
        "Sa": Sa, "Re": Sa * 9 / 8, "Ga": Sa * 5 / 4, "Ma": Sa * 45 / 32,
        "Pa": Sa * 3 / 2, "Dha": Sa * 27 / 16, "Ni": Sa * 15 / 8,
        "Sa'": Sa * 2, "Re'": Sa * 9 / 4, "Ga'": Sa * 5 / 2,
        "Ni.": Sa * 15 / 16, "Dha.": Sa * 27 / 32, "Pa.": Sa * 3 / 4,
    }
    phrase = [
        ("Sa", 1.55), ("Re", 0.55), ("Ga", 0.9), ("Ma", 0.85), ("Pa", 1.35),
        ("Dha", 0.55), ("Ni", 0.85), ("Sa'", 1.75), ("Ni", 0.5), ("Dha", 0.6),
        ("Pa", 1.05), ("Ma", 0.55), ("Ga", 0.85), ("Re", 0.6), ("Sa", 1.65),
        ("Pa.", 0.6), ("Dha.", 0.6), ("Ni.", 0.85), ("Sa", 1.6), ("Re", 0.5),
        ("Ga", 0.85), ("Ma", 0.5), ("Pa", 1.35), ("Dha", 0.55), ("Ni", 0.8),
        ("Sa'", 1.9),
    ]
    start = 0.55
    gap = 0.09
    pos = start
    rng = random.Random(11)
    for name, dur in phrase:
        f0 = notes[name]
        t0 = pos
        t1 = min(DUR - 1.1, pos + dur)
        if t1 - t0 < 0.25:
            break
        i0 = int(t0 * SR)
        i1 = int(t1 * SR)
        n = i1 - i0
        if n <= 0:
            break
        # gentle meend (pitch glide) at the start of each note, vibrato later
        glide_from = f0 * (0.94 if name not in ("Sa", "Pa") else 0.97)
        vib_phase = rng.random() * TAU
        breath = 0
        for k in range(n):
            tl = k / SR
            # portamento from previous note in the first 90 ms
            g = min(1.0, tl / 0.09)
            f = glide_from + (f0 - glide_from) * (g * g * (3 - 2 * g))
            # slow Indian-style vibrato, depth grows after 0.25 s
            depth = min(1.0, max(0.0, (tl - 0.18) / 0.45))
            f *= 1.0 + 0.011 * depth * math.sin(TAU * 5.1 * tl + vib_phase)
            # phase integration
            if k == 0:
                phase = 0.0
            phase += TAU * f / SR
            # envelope: soft breathy attack + gentle release
            att = 0.13
            rel = 0.28
            env = 1.0
            if tl < att:
                env = math.sin(0.5 * math.pi * tl / att) ** 2
            if dur - tl < rel:
                env = min(env, math.sin(0.5 * math.pi * (dur - tl) / rel) ** 2)
            tone = (0.62 * math.sin(phase)
                    + 0.24 * math.sin(2 * phase + 0.35)
                    + 0.085 * math.sin(3 * phase + 0.7)
                    + 0.030 * math.sin(4 * phase + 1.2))
            # a little breath noise, filtered by a one-pole lowpass state
            breath = 0.86 * breath + 0.14 * (rng.random() * 2 - 1)
            tone += 0.035 * breath * (0.5 + 0.5 * math.sin(TAU * 2.3 * tl + 0.8))
            idx = i0 + k
            if idx < N:
                buf[idx] += 0.50 * env * tone
        pos = t1 + gap

    # last 0.5 s: fade melody tail? (drone stays continuous, melody already ends by ~22.6 s)
    return buf


def make_temple():
    """Temple bells over a meditative Om/tanpura drone; seamless 24 s loop."""
    buf = [0.0] * N
    t_all = [i / SR for i in range(N)]

    # ---- drone: Sa (110 Hz) + Pa (165 Hz) + upper Sa (220 Hz) + soft fifth (330)
    for i, t in enumerate(t_all):
        swell = 0.7 + 0.3 * math.sin(TAU * (1 / 8.0) * t + 0.6)
        d = (0.085 * math.sin(TAU * 110 * t)
             + 0.060 * math.sin(TAU * 165 * t + 0.3)
             + 0.050 * math.sin(TAU * 220 * t + 0.9) * swell
             + 0.024 * math.sin(TAU * 330 * t + 1.4)
             + 0.018 * math.sin(TAU * 440 * t + 0.2)
             + 0.010 * math.sin(TAU * 550 * t + 0.7))
        buf[i] += 0.42 * d

    # ---- temple bells: inharmonic partials with exponential decay
    def add_bell(t0, freq, amp, decay=2.6, pan_phase=0.0):
        partials = [(0.5, 0.30, 1.35), (1.0, 1.00, 1.0), (1.19, 0.45, 0.72),
                    (1.5, 0.36, 0.55), (2.0, 0.30, 0.42), (2.52, 0.20, 0.30),
                    (3.01, 0.14, 0.22), (4.2, 0.10, 0.16), (5.4, 0.06, 0.10)]
        i0 = int(t0 * SR)
        length = int(min(DUR - t0, decay * 5.5) * SR)
        for k in range(length):
            tl = k / SR
            att = 0.004
            env = min(1.0, tl / att) if tl < att else 1.0
            s = 0.0
            for ratio, pa, dscale in partials:
                f = freq * ratio
                if f > SR * 0.45:
                    continue
                s += pa * math.exp(-tl / (decay * dscale)) * math.sin(
                    TAU * f * tl + pan_phase * ratio + (0.25 if ratio > 1 else 0.0))
            # tiny metallic strike noise at the very beginning
            if tl < 0.02:
                s += 0.10 * (1 - tl / 0.02) * math.sin(TAU * 2900 * tl)
            idx = i0 + k
            if idx < N:
                buf[idx] += amp * env * s

    # Big bell at the loop start, then alternating small/medium bells, all decayed
    # well before 24 s so the loop boundary is clean.
    add_bell(0.02, 220.0, 0.150, decay=3.1, pan_phase=0.2)
    add_bell(3.60, 330.0, 0.095, decay=2.3, pan_phase=1.0)
    add_bell(6.40, 440.0, 0.075, decay=1.9, pan_phase=2.1)
    add_bell(9.10, 330.0, 0.100, decay=2.3, pan_phase=0.6)
    add_bell(12.10, 440.0, 0.070, decay=1.8, pan_phase=1.7)
    add_bell(14.30, 262.0, 0.085, decay=2.2, pan_phase=0.9)
    add_bell(16.60, 550.0, 0.050, decay=1.5, pan_phase=2.5)
    add_bell(18.20, 330.0, 0.060, decay=1.6, pan_phase=0.4)

    # gentle fade only on the last 0.5 s to guarantee a click-free loop point;
    # (the drone's phase is already seamless at 24 s, fade keeps bells at zero)
    fade = int(0.5 * SR)
    for k in range(fade):
        idx = N - fade + k
        buf[idx] *= 1.0 - (k / fade) ** 2
    return buf


def main():
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="krittika-music-"))
    try:
        for name, fn in (("bansuri", make_bansuri), ("temple", make_temple)):
            wav = tmp / f"{name}.wav"
            print("synthesizing", name, "...")
            write_wav(wav, fn())
            encode(wav, OUT / f"{name}.mp3")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
