# /// script
# requires-python = ">=3.11"
# dependencies = ["swift-f0==0.3.0", "numpy"]
# ///
"""Track the pitch of each family word sound with SwiftF0, and write anki/pitch.json.

SwiftF0 is a small neural pitch tracker (MIT, https://github.com/lars76/swift-f0). It follows the rough voice of
a hỏi tone ("con thỏ"), where the YIN tracker of src/practice-audio.js finds no pitch at all.
The file holds one entry per family clip of anki/animal.json: a pitch in Hz and a confidence every 16 ms.
A frame counts as voiced when its confidence is at least 0.5. The file keeps the frames below that too, so a page
can show a rough or quiet stretch its own way.
With files as arguments, print the pitch of each instead (a dot for an unvoiced frame) and write nothing.
Usage: uv run scripts/track_pitch.py [sound file ...]   (after scripts/prepare_anki_media.py)
"""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from swift_f0 import FRAME_PERIOD, SAMPLE_RATE, PitchResult, SwiftF0

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "anki" / "pitch.json"
# The range holds the low end of ông ngoại's voice (about 85 Hz) and the high end of a child's.
FMIN, FMAX = 50, 600
VOICED = 0.5


def track(detector: SwiftF0, path: Path) -> PitchResult:
    command = ["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SAMPLE_RATE), "-f", "f32le", "-"]
    samples = np.frombuffer(subprocess.run(command, capture_output=True, check=True).stdout, np.float32)
    return detector.detect(samples, SAMPLE_RATE, fmin=FMIN, fmax=FMAX)


def main() -> None:
    detector = SwiftF0(threads=1)
    if len(sys.argv) > 1:
        for name in sys.argv[1:]:
            result = track(detector, Path(name))
            frames = [f"{hz:.0f}" if sure >= VOICED else "." for hz, sure in zip(result.pitch_hz, result.confidence)]
            print(f"{name}  ({FRAME_PERIOD * 1000:.0f} ms a frame)\n  {' '.join(frames)}")
        return

    animals = json.loads((ROOT / "anki" / "animal.json").read_text())
    clips = {}
    for animal in animals:
        if not animal["audio"].startswith("voice/"):
            continue
        result = track(detector, ROOT / "assets" / "anki" / animal["audio"])
        voiced = result.confidence >= VOICED
        clips[str(animal["id"])] = {
            "vi": animal["vi"],
            "start": round(float(result.timestamps[0]), 4),
            "hz": [round(float(hz), 1) for hz in result.pitch_hz],
            "confidence": [round(float(sure), 2) for sure in result.confidence],
        }
        print(f"{animal['vi']}: {int(voiced.sum())} voiced frames of {len(voiced)}")
    pitch = {
        "tracker": "swift-f0 0.3.0",
        "step": FRAME_PERIOD,
        "voiced_confidence": VOICED,
        "fmin": FMIN,
        "fmax": FMAX,
        "clips": clips,
    }
    OUT.write_text(json.dumps(pitch, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(f"wrote {OUT.relative_to(ROOT)} ({len(clips)} clips)")


if __name__ == "__main__":
    main()
