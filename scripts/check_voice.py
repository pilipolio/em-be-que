# /// script
# requires-python = ">=3.11"
# dependencies = ["mlx-whisper==0.4.3"]
# ///
"""Check that each cut word sound of a family recording says its word.

Whisper transcribes each clip in assets/anki/voice/ and compares it with the word. LOW marks a clip to
listen to in imagier.html#review. Whisper invents text on some short clips ("Hãy subscribe…"), so a
LOW clip is not always a bad cut: compare it with the other takes (scripts/word_times.py).
Usage: uv run scripts/check_voice.py assets/voice/<file>   (after scripts/prepare_anki_media.py)
"""

import json
import sys
from pathlib import Path

import mlx_whisper
from import_voice import MODEL, ROOT, VOICES, score

GOOD_SCORE = 0.6


def main() -> None:
    recording = str(Path(sys.argv[1]).resolve().relative_to(ROOT))
    clips = next(r for r in json.loads(VOICES.read_text())["recordings"] if r["file"] == recording)["clips"]
    low = 0
    for clip in clips:
        path = ROOT / "assets" / "anki" / "voice" / f"{clip['id']}.m4a"
        heard = mlx_whisper.transcribe(str(path), path_or_hf_repo=MODEL, language="vi")["text"].strip()
        value = score(heard, clip["vi"])
        low += value < GOOD_SCORE
        print(f"{value:4.2f} {'OK ' if value >= GOOD_SCORE else 'LOW'} {clip['vi']:<22} {heard}")
    print(f"{len(clips) - low} OK, {low} LOW")


if __name__ == "__main__":
    main()
