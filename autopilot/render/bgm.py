"""Background music for Reels and Shorts, composed in code.

The owner's rule (30 Dec 2026): Shorts must not be silent. Every track here is
generated from scratch with numpy (additive and FM synth voices, synthesised
drums, a simple reverb), so there is no licence or copyright claim to worry
about on YouTube or Instagram. The seed (the post id) picks the key, so posts
don't all sound the same, and the same post always gets the same track.

Styles:
  pop     upbeat synth-pop: four-on-the-floor kick, pumping chords, bright arpeggio
  lofi    lo-fi chill: swung drums, warm electric piano, soft vinyl noise
  pulse   tech pulse: driving sixteenth-note bass, airy bells, builds to the end
"""
import hashlib
import wave
from pathlib import Path

import numpy as np

SR = 44100
STYLES = ("pop", "lofi", "pulse")
ROOTS = [57, 55, 53, 60, 52]  # A3, G3, F3, C4, E3 (MIDI)
LOOPS = {  # chord loops as semitone offsets from the root
    "pop": [(0, 4, 7), (-3, 0, 4), (-8, -5, -1), (-5, -1, 2)],      # I vi IV V
    "lofi": [(0, 3, 7, 10), (-4, 0, 3, 7), (-7, -4, 0, 3), (-2, 2, 5, 9)],  # minor 7ths
    "pulse": [(0, 3, 7), (-4, 0, 3), (-9, -5, -2), (-2, 2, 5)],     # i VI III VII
}
BPM = {"pop": 116, "lofi": 82, "pulse": 104}


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def env(n, a, r, hold=None):
    e = np.ones(n)
    a, r = min(int(a * SR), n), min(int(r * SR), n)
    if a:
        e[:a] = np.linspace(0, 1, a)
    if r:
        e[-r:] *= np.linspace(1, 0, r)
    return e


def saw(f, t, harmonics=12):
    """Band-limited saw from harmonics (no aliasing hiss)."""
    out = np.zeros_like(t)
    for k in range(1, harmonics + 1):
        if f * k > SR / 2.2:
            break
        out += np.sin(2 * np.pi * f * k * t) / k
    return out * 0.6


def epiano(f, t):
    """Simple FM electric piano: soft bell attack, warm tail."""
    mod = np.sin(2 * np.pi * f * 14 * t) * np.exp(-t * 6) * 1.2
    return np.sin(2 * np.pi * f * t + mod) * np.exp(-t * 1.8)


def lowpass(x, cutoff):
    X = np.fft.rfft(x, axis=0)
    freqs = np.fft.rfftfreq(x.shape[0], 1 / SR)
    resp = 1 / np.sqrt(1 + (freqs / cutoff) ** 4)
    return np.fft.irfft(X * (resp[:, None] if x.ndim == 2 else resp), n=x.shape[0], axis=0)


def reverb(x, seconds=1.6, mix=0.22, seed=1):
    """Convolution with decaying stereo noise: a cheap, smooth room."""
    rng = np.random.default_rng(seed)
    n = int(seconds * SR)
    t = np.arange(n) / SR
    ir = rng.standard_normal((n, 2)) * np.exp(-t * 4.5)[:, None]
    ir = lowpass(ir, 6000)
    ir /= np.sqrt((ir ** 2).sum(axis=0))
    L = x.shape[0] + n
    size = 1 << int(np.ceil(np.log2(L)))
    wet = np.fft.irfft(np.fft.rfft(x, size, axis=0) * np.fft.rfft(ir, size, axis=0), size, axis=0)[: x.shape[0]]
    return x * (1 - mix) + wet * mix * 1.5


def hiss(rng, n):
    """Noise tilted to the highs (differenced), for hats and claps."""
    x = np.diff(rng.standard_normal(n + 1))
    return x / 2


def kick(n, t):
    return np.exp(-t * 14) * np.sin(2 * np.pi * (45 + 90 * np.exp(-t * 35)) * t)


def place(track, s, sig):
    e = min(s + len(sig), len(track))
    if s < len(track):
        track[s:e] += sig[: e - s]


def compose(seconds, seed="axonscape", style="pop"):
    """Returns a stereo float32 array (n, 2) in -1..1."""
    h = int(hashlib.sha256(str(seed).encode()).hexdigest(), 16)
    rng = np.random.default_rng(h % (2 ** 32))
    root = ROOTS[h % len(ROOTS)]
    loop = LOOPS[style]
    bpm = BPM[style]
    beat = 60.0 / bpm
    bar = beat * 4
    n = int(seconds * SR)
    T = np.arange(n) / SR
    L, R = np.zeros(n), np.zeros(n)
    bars = int(np.ceil(seconds / bar)) + 1

    def tt(sec):
        return np.arange(int(sec * SR)) / SR

    for b in range(bars):
        s = int(b * bar * SR)
        if s >= n:
            break
        chord = loop[b % len(loop)]
        seg = tt(bar)
        progress = min(1.0, b * bar / max(seconds, 1))  # 0 at start, 1 at end

        if style == "pop":
            # pumping chords: sidechain-style dip on every beat
            pump = 1 - 0.7 * np.exp(-((seg % beat) / 0.09))
            ch = sum(saw(hz(root + iv + 12), seg, 8) for iv in chord) * pump * env(len(seg), 0.02, 0.05) * 0.22
            place(L, s, ch * 1.0); place(R, s, ch * 0.9)
            place(L, s, 0.5 * np.sin(2 * np.pi * hz(root + chord[0] - 12) * seg) * pump * env(len(seg), 0.01, 0.05)); place(R, s, 0.5 * np.sin(2 * np.pi * hz(root + chord[0] - 12) * seg) * pump * env(len(seg), 0.01, 0.05))
            for i in range(16):  # bright 16th arpeggio
                ns = s + int(i * beat / 4 * SR)
                iv = chord[(i * 2) % len(chord)] + (12 if i % 8 >= 4 else 0) + 12
                ts = tt(beat / 4)
                note = saw(hz(root + iv), ts, 6) * np.exp(-ts * 14) * 0.18
                place(L if i % 2 else R, ns, note); place(R if i % 2 else L, ns, note * 0.5)
            for i in range(4):
                ks = s + int(i * beat * SR)
                kk = kick(0, tt(0.3)) * 0.9
                place(L, ks, kk); place(R, ks, kk)
                if i in (1, 3):  # clap
                    cl = hiss(rng, int(0.12 * SR)) * np.exp(-tt(0.12) * 35) * 0.10
                    place(L, ks, cl); place(R, ks, cl)
                hs = ks + int(beat / 2 * SR)
                hat = hiss(rng, int(0.04 * SR)) * np.exp(-tt(0.04) * 90) * 0.035
                place(L, hs, hat * 0.7); place(R, hs, hat)

        elif style == "lofi":
            for k, iv in enumerate(chord):  # electric piano chord, slightly strummed
                ts = tt(bar)
                note = epiano(hz(root + iv), ts) * 0.22
                place(L, s + int(k * 0.018 * SR), note * (1.0 if k % 2 else 0.7))
                place(R, s + int(k * 0.018 * SR), note * (0.7 if k % 2 else 1.0))
            bassn = np.sin(2 * np.pi * hz(root + chord[0] - 24) * seg) * env(len(seg), 0.03, 0.4) * 0.45
            place(L, s, bassn); place(R, s, bassn)
            swing = beat / 2 * 1.18
            for i in range(4):
                ks = s + int(i * beat * SR)
                if i in (0, 2):
                    kk = kick(0, tt(0.3)) * 0.7
                    place(L, ks, kk); place(R, ks, kk)
                else:  # soft snare
                    sn = (hiss(rng, int(0.18 * SR)) * 0.25 + np.sin(2 * np.pi * 190 * tt(0.18))) * np.exp(-tt(0.18) * 18) * 0.18
                    place(L, ks, sn); place(R, ks, sn)
                for off in (0, swing):
                    hat = hiss(rng, int(0.03 * SR)) * np.exp(-tt(0.03) * 110) * 0.025
                    place(L, ks + int(off * SR), hat); place(R, ks + int(off * SR), hat * 0.8)

        else:  # pulse
            padv = sum(np.sin(2 * np.pi * hz(root + iv) * seg) + 0.4 * np.sin(2 * np.pi * hz(root + iv) * 2.003 * seg)
                       for iv in chord) * env(len(seg), 0.8, 0.6) * 0.12 * (0.6 + 0.6 * progress)
            place(L, s, padv); place(R, s, padv * 0.95)
            for i in range(16):  # driving 16th bass, accent on the beat
                ns = s + int(i * beat / 4 * SR)
                ts = tt(beat / 4)
                f = hz(root + chord[0] - 12 + (12 if i % 4 == 2 else 0))
                note = saw(f, ts, 6) * np.exp(-ts * 10) * (0.32 if i % 4 == 0 else 0.2)
                place(L, ns, note); place(R, ns, note)
            for i in (0, 3, 6):  # airy bells
                ns = s + int(i * beat / 2 * SR)
                ts = tt(beat * 1.5)
                iv = chord[i // 3 % len(chord)] + 24
                bell = (np.sin(2 * np.pi * hz(root + iv) * ts) + 0.3 * np.sin(2 * np.pi * hz(root + iv) * 3.01 * ts)) * np.exp(-ts * 3) * 0.12
                place(L, ns, bell * 0.6); place(R, ns, bell)
            for i in range(4):
                ks = s + int(i * beat * SR)
                kk = kick(0, tt(0.3)) * (0.5 + 0.4 * progress)
                place(L, ks, kk); place(R, ks, kk)
                if progress > 0.4:  # hats come in for the second half
                    for q in (1, 2, 3):
                        hat = hiss(rng, int(0.03 * SR)) * np.exp(-tt(0.03) * 100) * 0.025
                        place(L, ks + int(q * beat / 4 * SR), hat); place(R, ks + int(q * beat / 4 * SR), hat * 0.8)

    mix = np.stack([L, R], axis=1)
    if style == "lofi":
        mix = lowpass(mix, 3800)
        mix += lowpass(rng.standard_normal((n, 2)), 5000) * 0.0012  # soft vinyl noise
        crackle = (rng.random((n, 2)) > 0.99993) * rng.standard_normal((n, 2)) * 0.05
        mix += crackle
    mix = reverb(mix, 1.8 if style == "lofi" else 1.4, 0.25 if style != "pop" else 0.18, seed=h % 1000)
    mix /= (np.max(np.abs(mix)) or 1.0)
    mix = np.tanh(mix * 1.3) / np.tanh(1.3)  # gentle saturation on a normalised mix, glues it
    mix *= env(n, 0.6, 1.2)[:, None]
    # level for background music: about -18 dB RMS, peaks kept under -3 dB
    rms = np.sqrt(np.mean(mix ** 2)) or 1.0
    mix = mix * (10 ** (-18 / 20) / rms)
    peak = np.max(np.abs(mix))
    if peak > 10 ** (-3 / 20):
        mix *= 10 ** (-3 / 20) / peak
    return mix.astype(np.float32)


def write_wav(path, seconds, seed="axonscape", style="pop"):
    data = compose(seconds, seed, style)
    pcm = (np.clip(data, -1, 1) * 32767).astype("<i2")
    path = Path(path)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return path
