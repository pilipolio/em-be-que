# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = ["torch==2.5.1", "torchaudio==2.5.1", "numpy<2.3"]
# ///
"""Force-align the story text to the recording and write word and sentence times into story/<name>.json.

Same aligner as scripts/align_words.py (MMS, one syllable per token), but one clip per scene: the
scene starts sit in pauses that were found by ear and by silence detection. The sentence times
come from the words, so the story needs no sentence times by hand.
Usage: uv run scripts/align_story.py <name> [--dry-run]
"""

import argparse
import json
from pathlib import Path

from align_words import Aligner, decode_audio, energy_decibels, sound_end

ROOT = Path(__file__).resolve().parent.parent
LEAD = 0.15  # seconds before the first word of a sentence, so a repeat does not clip it
MINIMUM_WORD = 0.1
LOW_SCORE = 0.3


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("name", help="story name, for example hat-de")
    parser.add_argument("--dry-run", action="store_true")
    arguments = parser.parse_args()
    story_path = ROOT / "story" / f"{arguments.name}.json"
    story = json.loads(story_path.read_text())
    audio_path = ROOT / "assets" / story["audio"]
    aligner = Aligner()
    flagged = 0
    for number, scene in enumerate(story["scenes"]):
        sentences = [s for s in story["sentences"] if s["scene"] == number]
        words = [word for sentence in sentences for word in sentence["words"]]
        samples = decode_audio(audio_path, scene["start"], scene["end"])
        decibels = energy_decibels(samples)
        syllables = [syllable for word in words for syllable in word["vi"].split()]
        spans = aligner.align(samples, syllables)
        position, ends, scores = 0, [], []
        for word in words:
            count = len(word["vi"].split())
            word_spans = spans[position : position + count]
            position += count
            word["start"] = round(scene["start"] + word_spans[0].start, 2)
            ends.append(scene["start"] + word_spans[-1].end)
            scores.append(min(span.score for span in word_spans))
        for index, word in enumerate(words):
            latest = words[index + 1]["start"] if index + 1 < len(words) else scene["end"]
            earliest = min(latest, max(ends[index], word["start"] + MINIMUM_WORD))
            word["end"] = round(sound_end(decibels, scene["start"], earliest, latest), 2)
        print(f"\n{number + 1}. {scene['title_fr']}  [{scene['start']:.2f} - {scene['end']:.2f}]")
        position = 0
        for sentence in sentences:
            first, last = sentence["words"][0], sentence["words"][-1]
            sentence["start"] = round(max(scene["start"], first["start"] - LEAD), 2)
            sentence["end"] = last["end"]
            notes = []
            for word in sentence["words"]:
                score = scores[position]
                position += 1
                if score < LOW_SCORE or word["end"] - word["start"] < MINIMUM_WORD:
                    notes.append(f"{word['vi']} ({word['start']:.2f}, score {score:.2f})")
            flagged += len(notes)
            print(f"   {sentence['start']:6.2f}-{sentence['end']:6.2f}  {sentence['vi']}")
            if notes:
                print("      check: " + "; ".join(notes))
    print(f"\n{flagged} word(s) to check by ear")
    if not arguments.dry_run:
        story_path.write_text(json.dumps(story, ensure_ascii=False, indent=1) + "\n")
        print(f"wrote {story_path}")


if __name__ == "__main__":
    main()
