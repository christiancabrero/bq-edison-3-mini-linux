#!/usr/bin/env python3
"""
Generate a soft, warm, clearly audible low-mid frequency volume feedback WAV
(wooden drop / marimba tap, 340 Hz -> 250 Hz) with smooth cosine fade-in/out
so there is zero click/pop and a pleasant audible tone at every volume level.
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
lead_s = 0.008   # 8 ms gentle zero-crossing lead-in
tone_s = 0.070   # 70 ms warm wooden drop tone
tail_s = 0.014   # 14 ms silent tail for clean stream close

n_lead = int(sr * lead_s)
n_tone = int(sr * tone_s)
n_tail = int(sr * tail_s)

frames = bytearray(b"\x00\x00" * n_lead)
phase = 0.0
for i in range(n_tone):
    t = i / sr
    # Smooth 7 ms Hann fade-in + natural acoustic decay
    if t < 0.007:
        env = 0.5 * (1.0 - math.cos(math.pi * (t / 0.007)))
    else:
        env = math.exp(-(t - 0.007) / 0.026)
    # Clean taper to zero on final 8 ms
    if t > tone_s - 0.008:
        env *= max(0.0, (tone_s - t) / 0.008)

    # Warm, clearly audible marimba-like pitch glide (340 Hz -> 250 Hz)
    freq = 250.0 + 90.0 * math.exp(-t / 0.020)
    phase += 2.0 * math.pi * freq / sr
    s = (0.82 * math.sin(phase) + 0.18 * math.sin(phase * 2.0) * math.exp(-t / 0.012)) * env * 0.62
    frames += struct.pack("<h", max(-32767, min(32767, int(s * 32767))))

frames += b"\x00\x00" * n_tail

with wave.open(out_path, "w") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(sr)
    w.writeframes(frames)
