"""Build the 25 piano samples used by Mosaic Piano.

Source: Salamander Grand Piano (Alexander Holm, CC BY 3.0), as distributed
by the Tone.js audio repository. Samples are pitch-shifted by at most one
semitone so the C-major pentatonic notes used by the game stay faithful.
"""
from __future__ import annotations

import json
import math
from fractions import Fraction
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, fftconvolve, resample_poly, sosfilt

SR = 44100
DURATION = 4.2
WET_ENERGY = 0.020
MASTER_PEAK = 0.90

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "tools" / "samples_raw"
OUT = ROOT / "assets" / "notes"
OUT.mkdir(parents=True, exist_ok=True)

# Salamander root samples: every minor third, A1..A6.
ROOT_NAMES = [
    "C2", "Ds2", "Fs2", "A2",
    "C3", "Ds3", "Fs3", "A3",
    "C4", "Ds4", "Fs4", "A4",
    "C5", "Ds5", "Fs5", "A5",
    "C6", "Ds6", "Fs6", "A6",
]
NAME_TO_MIDI = {
    "C2": 36, "Ds2": 39, "Fs2": 42, "A2": 45,
    "C3": 48, "Ds3": 51, "Fs3": 54, "A3": 57,
    "C4": 60, "Ds4": 63, "Fs4": 66, "A4": 69,
    "C5": 72, "Ds5": 75, "Fs5": 78, "A5": 81,
    "C6": 84, "Ds6": 87, "Fs6": 90, "A6": 93,
}
MIDI_TO_NAME = {
    0: "C", 2: "D", 4: "E", 7: "G", 9: "A",
}

# Every note in the game is from the C-major pentatonic scale, C2..A6.
TARGET_MIDI = []
for octave in range(2, 7):
    for pc in (0, 2, 4, 7, 9):
        TARGET_MIDI.append(12 * (octave + 1) + pc)
assert len(TARGET_MIDI) == 25


def midi_name(midi: int) -> str:
    pc = midi % 12
    octave = midi // 12 - 1
    return f"{MIDI_TO_NAME[pc]}{octave}"


def load_roots() -> dict[int, tuple[np.ndarray, int]]:
    roots: dict[int, tuple[np.ndarray, int]] = {}
    for name in ROOT_NAMES:
        path = RAW / f"{name}.ogg"
        audio, sr = sf.read(path, dtype="float64", always_2d=True)
        assert sr == SR, (name, sr)
        if audio.shape[0] < sr * 5:
            raise RuntimeError(f"Unexpectedly short sample {name}")
        roots[NAME_TO_MIDI[name]] = (audio, sr)
    return roots


def make_ir() -> np.ndarray:
    """Small, dark, wide hall impulse response (normalized by energy)."""
    rng = np.random.default_rng(20261213)
    length = int(1.15 * SR)
    t = np.arange(length) / SR
    ir = np.zeros((length, 2), dtype=np.float64)

    # Decorrelated diffuse tails, low-passed for a warm, felt-piano space.
    sos_lp = butter(2, 6200, btype="lowpass", fs=SR, output="sos")
    sos_hp = butter(2, 180, btype="highpass", fs=SR, output="sos")
    for ch in range(2):
        noise = rng.standard_normal(length)
        noise = sosfilt(sos_lp, noise)
        noise = sosfilt(sos_hp, noise)
        envelope = np.exp(-t / 0.30) * (1.0 - np.exp(-t / 0.009))
        ir[:, ch] = noise * envelope

    # A handful of early reflections makes the room feel real.
    early = [
        (0.011, 0.70, -0.7),
        (0.017, 0.48, 0.6),
        (0.024, 0.40, -0.3),
        (0.033, 0.30, 0.8),
        (0.047, 0.21, -0.5),
        (0.061, 0.16, 0.2),
        (0.083, 0.10, -0.8),
    ]
    burst_len = int(0.004 * SR)
    burst_t = np.arange(burst_len) / SR
    for delay, gain, pan in early:
        start = int(delay * SR)
        burst = rng.standard_normal(burst_len) * np.exp(-burst_t / 0.0014)
        burst = sosfilt(sos_lp, burst)
        left = gain * (1.0 - max(pan, 0.0)) * 0.8
        right = gain * (1.0 + min(pan, 0.0)) * 0.8
        end = min(start + burst_len, length)
        ir[start:end, 0] += burst[: end - start] * left
        ir[start:end, 1] += burst[: end - start] * right

    # Pre-delay, then normalize to the requested total energy.
    predelay = int(0.012 * SR)
    ir = np.pad(ir, ((predelay, 0), (0, 0)))
    energy = float(np.sum(ir * ir))
    ir *= math.sqrt(WET_ENERGY / energy)
    return ir


def pitch_shift(audio: np.ndarray, semitones: int) -> np.ndarray:
    if semitones == 0:
        return audio.copy()
    ratio = Fraction(2.0 ** (-semitones / 12.0)).limit_denominator(4000)
    return resample_poly(audio, ratio.numerator, ratio.denominator, axis=0)


def main() -> None:
    roots = load_roots()
    ir = make_ir()
    notes = []
    processed = []

    for degree, target in enumerate(TARGET_MIDI):
        root = min(roots, key=lambda midi: abs(midi - target))
        source, _ = roots[root]
        shift = target - root
        if abs(shift) > 1:
            raise RuntimeError(f"Bad root choice for {target}: {root}")

        audio = pitch_shift(source, shift)

        # Gently remove sub-bass rumble; keep the fundamental of C2 intact.
        sos_hp = butter(2, 33, btype="highpass", fs=SR, output="sos")
        audio = sosfilt(sos_hp, audio, axis=0)

        # Keep a fixed, generous window. The source's quiet end is faded out.
        target_len = int(DURATION * SR)
        if len(audio) < target_len:
            audio = np.pad(audio, ((0, target_len - len(audio)), (0, 0)))
        else:
            audio = audio[:target_len]

        # Preserve the natural relative loudness of the recorded piano; only
        # remove DC and give the clip a clean, click-free start/end.
        audio -= audio.mean(axis=0, keepdims=True)
        audio[: int(0.0015 * SR)] *= np.linspace(0.0, 1.0, int(0.0015 * SR))[:, None]

        wet = np.empty_like(audio)
        for ch in range(2):
            wet[:, ch] = fftconvolve(audio[:, ch], ir[:, ch], mode="full")[:target_len]
        mix = audio + wet

        fade_len = int(0.65 * SR)
        fade = 0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, fade_len)))
        mix[-fade_len:] *= fade[:, None]
        processed.append(mix)

        freq = 440.0 * 2.0 ** ((target - 69) / 12.0)
        notes.append({
            "degree": degree,
            "file": f"note_{degree:02d}.wav",
            "midi": target,
            "note": midi_name(target),
            "frequency": round(freq, 3),
            "source": f"SalamanderGrandPiano/{ROOT_NAMES.index(next(n for n in ROOT_NAMES if NAME_TO_MIDI[n] == root))}.ogg",
            "source_midi": root,
            "semitones_shifted": shift,
        })

    # One shared gain for all notes: the piano's internal balance is preserved.
    peak = max(float(np.max(np.abs(x))) for x in processed)
    gain = MASTER_PEAK / peak
    print(f"Raw processed peak: {peak:.4f}; master gain: {gain:.3f} ({20*math.log10(gain):+.2f} dB)")

    for note, audio in zip(notes, processed):
        audio = np.clip(audio * gain, -1.0, 1.0)
        path = OUT / note["file"]
        sf.write(path, audio, SR, subtype="PCM_16")
        note["peak"] = round(float(np.max(np.abs(audio))), 4)
        note["duration"] = round(len(audio) / SR, 3)
        print(f'{note["note"]:>3}  midi {note["midi"]:>2}  shift {note["semitones_shifted"]:+d}  peak {note["peak"]:.2f}  {note["file"]}')

    (OUT / "notes.json").write_text(
        json.dumps({"sample_rate": SR, "notes": notes}, indent=2),
        encoding="utf-8",
    )
    print(f"Wrote {len(notes)} notes to {OUT}")


if __name__ == "__main__":
    main()
