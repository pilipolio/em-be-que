# /// script
# requires-python = ">=3.11"
# dependencies = ["mlx-whisper==0.4.3"]
# ///
"""Show the word times, or the sound level, in parts of a recording, to correct a take by hand.

Word times find the Vietnamese word in a segment that also holds French ("la poule con gà mái").
The sound level (--levels, every 0.08 s) finds where the speech ends and a click starts.
The sound runs (--runs) give each part above RUN_LEVEL to 0.01 s: the exact start and end of a take, and
a blip before it ("60.63-60.71(-22)") or the end of a French word in the clip.
Put the new times in anki/voices.json, then run scripts/prepare_anki_media.py.
Usage: uv run scripts/word_times.py assets/voice/<file> 321.95-325.83 [more spans] [--levels | --runs]
"""

import argparse
import re
import subprocess

import mlx_whisper
import numpy as np
from import_voice import MODEL
from mlx_whisper.audio import SAMPLE_RATE, load_audio

LEVEL_STEP = 0.08  # seconds per level line
RUN_STEP = 0.01  # seconds
RUN_LEVEL = -40.0  # dB: louder parts make a run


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


def runs(recording: str, spans: list[tuple[float, float]]) -> None:
    audio = np.array(load_audio(recording))
    step = int(RUN_STEP * SAMPLE_RATE)
    for start, end in spans:
        piece = audio[int(start * SAMPLE_RATE) : int(end * SAMPLE_RATE)]
        frames = piece[: len(piece) // step * step].reshape(-1, step)
        loudness = 20 * np.log10(np.sqrt(np.mean(frames**2, axis=1)) + 1e-9)
        found, first = [], None
        for i, level in enumerate(np.append(loudness, -np.inf)):
            if level > RUN_LEVEL and first is None:
                first = i
            elif level <= RUN_LEVEL and first is not None:
                found.append(
                    f"{start + first * RUN_STEP:.2f}-{start + i * RUN_STEP:.2f}({loudness[first:i].max():.0f})"
                )
                first = None
        print(f"{start:.2f}-{end:.2f}  {'  '.join(found)}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("recording")
    parser.add_argument("spans", nargs="+", help="start-end in seconds, for example 321.95-325.83")
    show = parser.add_mutually_exclusive_group()
    show.add_argument("--levels", action="store_true", help="show the sound level instead of the words")
    show.add_argument("--runs", action="store_true", help="show the parts louder than RUN_LEVEL instead of the words")
    arguments = parser.parse_args()
    spans = [tuple(float(value) for value in span.split("-")) for span in arguments.spans]
    show = levels if arguments.levels else runs if arguments.runs else words
    show(arguments.recording, spans)


if __name__ == "__main__":
    main()
