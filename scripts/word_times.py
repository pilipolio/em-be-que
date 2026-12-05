# /// script
# requires-python = ">=3.11"
# dependencies = ["mlx-whisper==0.4.3"]
# ///
"""Show the word times, or the sound level, in parts of a recording, to correct a take by hand.

Word times find the Vietnamese word in a segment that also holds French ("la poule con gà mái").
The sound level (--levels, every 0.08 s) finds where the speech ends and a click starts.
Put the new times in anki/voices.json, then run scripts/prepare_anki_media.py.
Usage: uv run scripts/word_times.py assets/voice/<file> 321.95-325.83 [more spans] [--levels]
"""

import argparse
import re
import subprocess

import mlx_whisper
from import_voice import MODEL
from mlx_whisper.audio import SAMPLE_RATE, load_audio

LEVEL_STEP = 0.08  # seconds per level line


def words(recording: str, spans: list[tuple[float, float]]) -> None:
    audio = load_audio(recording)
    for start, end in spans:
        piece = audio[int(start * SAMPLE_RATE) : int(end * SAMPLE_RATE)]
        result = mlx_whisper.transcribe(piece, path_or_hf_repo=MODEL, word_timestamps=True)
        found = [word for segment in result["segments"] for word in segment["words"]]
        times = " ".join(f"{w['word'].strip()}[{start + w['start']:.2f}-{start + w['end']:.2f}]" for w in found)
        print(f"{start:.2f}-{end:.2f}  {times}")


def levels(recording: str, spans: list[tuple[float, float]]) -> None:
    samples = int(LEVEL_STEP * 44100)
    for start, end in spans:
        filters = f"asetnsamples={samples},astats=metadata=1:reset=1,ametadata=print:key=lavfi.astats.Overall.RMS_level"
        command = ["ffmpeg", "-hide_banner", "-ss", str(start), "-to", str(end), "-i", recording]
        log = subprocess.run(
            command + ["-af", filters, "-f", "null", "-"], capture_output=True, text=True, check=True
        ).stderr
        times = re.findall(r"pts_time:([0-9.]+)", log)
        values = re.findall(r"RMS_level=([-0-9.inf]+)", log)
        print(f"{start:.2f}-{end:.2f}")
        for time, value in zip(times, values):
            print(f"  {start + float(time):7.2f}  {value:>8} dB")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("recording")
    parser.add_argument("spans", nargs="+", help="start-end in seconds, for example 321.95-325.83")
    parser.add_argument("--levels", action="store_true", help="show the sound level instead of the words")
    arguments = parser.parse_args()
    spans = [tuple(float(value) for value in span.split("-")) for span in arguments.spans]
    (levels if arguments.levels else words)(arguments.recording, spans)


if __name__ == "__main__":
    main()
