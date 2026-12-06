# /// script
# requires-python = ">=3.11"
# dependencies = ["mlx-whisper==0.4.3", "numpy<2.3"]
# ///
"""Give a first draft of a new story: Whisper text, pauses and voice pitch of a family voice note.

- Whisper segments with times: the draft text for story/<name>.txt. Whisper makes errors on tones and
  on rare words, so correct the text by hand. It also invents text in noise or silence (for example
  "Hãy subscribe cho kênh…") at the end of a recording: cut the audio before it.
- Pauses (ffmpeg silencedetect): put each scene start ("## start | …") inside one.
- Median pitch: bà is near 200 Hz, ông near 135 Hz (voice notes of Nov and Dec 2026).

Usage: uv run scripts/transcribe_story.py <voice note> [--prompt "Chú chim nhỏ và ông cây già."]
Then write story/<name>.txt, cut assets/story/<name>.mp3, and run scripts/make_story.py <name>.
"""

import argparse
import re
import subprocess

import mlx_whisper
import numpy

MODEL = "mlx-community/whisper-large-v3-turbo"
SILENCE = "silencedetect=noise=-35dB:d=0.4"
SAMPLE_RATE = 16_000
FRAME = 640
QUIET = 800  # RMS of a 16-bit frame: below this, no pitch is measured


def pauses(path: str) -> list[tuple[float, float]]:
    log = subprocess.run(
        ["ffmpeg", "-v", "info", "-i", path, "-af", SILENCE, "-f", "null", "-"], check=True, capture_output=True, text=True
    ).stderr
    starts = [float(value) for value in re.findall(r"silence_start: (-?[\d.]+)", log)]
    ends = [float(value) for value in re.findall(r"silence_end: ([\d.]+)", log)]
    return list(zip(starts, ends))


def median_pitch(path: str) -> float:
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(SAMPLE_RATE), "-f", "s16le", "-"],
        check=True,
        capture_output=True,
    ).stdout
    samples = numpy.frombuffer(raw, numpy.int16).astype(float)
    shortest, longest = SAMPLE_RATE // 400, SAMPLE_RATE // 70
    pitches = []
    for index in range(0, len(samples) - FRAME, FRAME // 2):
        frame = samples[index : index + FRAME] - samples[index : index + FRAME].mean()
        if numpy.sqrt((frame**2).mean()) < QUIET:
            continue
        correlation = numpy.correlate(frame, frame, "full")[FRAME - 1 :]
        lag = shortest + int(numpy.argmax(correlation[shortest:longest]))
        if correlation[lag] > 0.5 * correlation[0]:
            pitches.append(SAMPLE_RATE / lag)
    return float(numpy.median(pitches))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("voice_note")
    parser.add_argument("--prompt", help="a sentence in the story's style, to help Whisper with names")
    arguments = parser.parse_args()
    result = mlx_whisper.transcribe(
        arguments.voice_note, path_or_hf_repo=MODEL, language="vi", initial_prompt=arguments.prompt
    )
    print("Whisper segments:")
    for segment in result["segments"]:
        print(f"  {segment['start']:7.2f} {segment['end']:7.2f}  {segment['text'].strip()}")
    print("\nPauses (start - end, seconds):")
    print("  " + "  ".join(f"{start:.2f}-{end:.2f}" for start, end in pauses(arguments.voice_note)))
    print(f"\nMedian pitch: {median_pitch(arguments.voice_note):.0f} Hz (bà near 200 Hz, ông near 135 Hz)")


if __name__ == "__main__":
    main()
