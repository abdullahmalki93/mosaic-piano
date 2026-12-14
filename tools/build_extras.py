"""Create the six extra melody notes from existing samples.

The song motifs need F4, F#4, G#4, B4, D#5 and F5, which are outside the
C-major pentatonic grid.  Each is produced by shifting the nearest recorded
note by exactly one semitone, so every sound in the game still comes from the
Salamander piano.
"""
from __future__ import annotations

import json
from fractions import Fraction
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

SR = 44100
DURATION = 4.2
ROOT = Path(__file__).resolve().parent.parent
NOTES = ROOT / "assets" / "notes"
OUT = ROOT / "assets" / "extras"
OUT.mkdir(parents=True, exist_ok=True)

# target name, source file, semitone shift, target midi
EXTRAS = [
    ("f4.wav", "note_12.wav", 1, 65),        # E4 + 1 = F4
    ("fsharp4.wav", "note_13.wav", -1, 66),  # G4 - 1 = F#4
    ("gsharp4.wav", "note_14.wav", -1, 68),  # A4 - 1 = G#4
    ("b4.wav", "note_15.wav", -1, 71),       # C5 - 1 = B4
    ("dsharp5.wav", "note_17.wav", -1, 75),  # E5 - 1 = D#5
    ("f5.wav", "note_17.wav", 1, 77),        # E5 + 1 = F5
]


def shift(audio: np.ndarray, semitones: int) -> np.ndarray:
    if semitones == 0:
        return audio.copy()
    factor = 2.0 ** (semitones / 12.0)
    ratio = Fraction(1.0 / factor).limit_denominator(2000)
    return resample_poly(audio, ratio.numerator, ratio.denominator, axis=0)


def main() -> None:
    metadata = []
    target_len = int(DURATION * SR)
    for filename, source_name, semitones, midi in EXTRAS:
        audio, sr = sf.read(NOTES / source_name, dtype="float64", always_2d=True)
        assert sr == SR
        shifted = shift(audio, semitones)
        if len(shifted) < target_len:
            shifted = np.pad(shifted, ((0, target_len - len(shifted)), (0, 0)))
        else:
            shifted = shifted[:target_len]
        shifted = np.clip(shifted, -1.0, 1.0)
        sf.write(OUT / filename, shifted, SR, subtype="PCM_16")
        metadata.append({
            "file": filename,
            "midi": midi,
            "source": source_name,
            "semitones_shifted": semitones,
            "duration": round(len(shifted) / SR, 3),
            "peak": round(float(np.max(np.abs(shifted))), 4),
        })
        print(f"{filename}: midi {midi}, {semitones:+d} semitone(s), "
              f"peak {metadata[-1]['peak']:.3f}")

    (OUT / "extras.json").write_text(
        json.dumps({"sample_rate": SR, "notes": metadata}, indent=2),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
