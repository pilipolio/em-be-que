# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = ["torch==2.5.1", "torchaudio==2.5.1", "numpy<2.3"]
# ///
"""Score several spellings of a doubtful passage against one audio clip, with the story aligner.

Use it when Whisper hears a passage in different ways. Each candidate is aligned to the clip
[start, end]; a higher syllable score means a better fit. MMS ignores tones and accents
("buốt" = "buot"), so it chooses between sounds, not between tones. Listen before you decide.

Usage: uv run scripts/score_spellings.py assets/story/chim-nho.mp3 80.5 82.9 \
           "mệt mỏi và lạnh cóng" "mệt mỏi và lạnh căm buốt" "mệt mỏi và lạnh cả người"
"""

import argparse
from pathlib import Path

from align_words import Aligner, decode_audio


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("audio", type=Path)
    parser.add_argument("start", type=float)
    parser.add_argument("end", type=float)
    parser.add_argument("candidates", nargs="+", help="Vietnamese text, one syllable per space")
    arguments = parser.parse_args()
    samples = decode_audio(arguments.audio, arguments.start, arguments.end)
    aligner = Aligner()
    width = max(len(candidate) for candidate in arguments.candidates)
    for candidate in arguments.candidates:
        syllables = candidate.split()
        spans = aligner.align(samples, syllables)
        mean = sum(span.score for span in spans) / len(spans)
        detail = " ".join(
            f"{syllable}:{span.score:.2f}@{arguments.start + span.start:.2f}" for syllable, span in zip(syllables, spans)
        )
        print(f"{candidate:<{width}}  mean {mean:.2f}  {detail}")


if __name__ == "__main__":
    main()
