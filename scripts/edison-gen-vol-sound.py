#!/usr/bin/env python3
"""
Generate a soft, warm, low-frequency volume feedback WAV with a silent
preamble & tail to avoid DAC wake pops even at 100% system volume.
Usage: edison-gen-vol-sound.py [OUTPUT_WAV]
"""
import math
import os
import struct
import sys
import wave

out_path = sys.argv[1] if len(sys.argv) > 1 else "/usr/local/share/sounds/edison-vol-pop.wav"
os.makedirs(os.path.dirname(out_path), exist_ok=True)

sr = 48000
lead_s = 0.030   # 30 ms silent preamble lets DAC unmute smoothly with zero click
tone_s = 0.075   # 75 ms warm soft muted wooden tap
tail_s = 0.025   # 25 ms silent tail prevents stream-close click

n_lead = int(sr * lead_s)
n_tone = int(sr * tone_s)
n_tail = int(sr * tail_s)

frames = bytearray(b"\x00\x00" * n_lead)
phase = 0.0
for i in range(n_tone):
    t = i / sr
    if t < 0.010:
        env = 0.5 * (1.0 - math.cos(math.pi * (t / 0.010)))
    else:
        env = math.exp(-(t - 0.010) / 0.022)
    if t > tone_s - 0.006:
        env *= max(0.0, (tone_s - t) / 0.006)

    freq = 195.0 + 50.0 * math.exp(-t / 0.018)
    phase += 2.0 * math.pi * freq / sr
    s = (0.88 * math.sin(phase) + 0.12 * math.sin(phase * 0.5)) * env * 0.28
    frames += struct.pack("<h", max(-32767, min(32767, int(s * 32767))))

frames += b"\x00\x00" * n_tail

with wave.open(out_path, "w") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(sr)
    w.writeframes(frames)
