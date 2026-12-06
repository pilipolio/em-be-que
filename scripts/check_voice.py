# /// script
# requires-python = ">=3.11"
# dependencies = ["mlx-whisper==0.4.3"]
# ///
"""Check that each cut word sound of a family recording says its word.

Whisper transcribes each clip in assets/anki/voice/ and compares it with the word. LOW marks a clip to
listen to in imagier.html#review. Whisper invents text on some short clips ("Hãy subscribe…"), so a
LOW clip is not always a bad cut: compare it with the other takes (scripts/word_times.py).
CLIP marks a clip with samples at full scale: the loud "con" distorts. A cut does not repair this: use
another take.
Usage: uv run scripts/check_voice.py assets/voice/<file>   (after scripts/prepare_anki_media.py)
"""

import json
import subprocess
import sys
from pathlib import Path

import mlx_whisper
import numpy as np
from import_voice import MODEL, ROOT, VOICES, score

GOOD_SCORE = 0.6
FULL_SCALE = 0.99


def clipped_samples(path: Path) -> int:
    command = ["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-f", "f32le", "-"]
    samples = np.frombuffer(subprocess.run(command, capture_output=True, check=True).stdout, np.float32)
    return int((np.abs(samples) > FULL_SCALE).sum())


def main() -> None:
    recording = str(Path(sys.argv[1]).resolve().relative_to(ROOT))
    clips = next(r for r in json.loads(VOICES.read_text())["recordings"] if r["file"] == recording)["clips"]
    low = clipping = 0
    for clip in clips:
        path = ROOT / "assets" / "anki" / "voice" / f"{clip['id']}.m4a"
        heard = mlx_whisper.transcribe(str(path), path_or_hf_repo=MODEL, language="vi")["text"].strip()
        value = score(heard, clip["vi"])
        clipped = clipped_samples(path)
        low += value < GOOD_SCORE
        clipping += clipped > 0
        mark = f"CLIP {clipped:3d}" if clipped else " " * 8
        print(f"{value:4.2f} {'OK ' if value >= GOOD_SCORE else 'LOW'} {mark} {clip['vi']:<22} {heard}")
    print(f"{len(clips) - low} OK, {low} LOW, {clipping} CLIP")


if __name__ == "__main__":
    main()
