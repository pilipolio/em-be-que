"""Turn story/hat-de.txt and story/glossaire.tsv into story/hat-de.json.

A sentence keeps its word times from the previous story/hat-de.json when its Vietnamese text
did not change, so a French correction does not need a new alignment.
Usage: python3 scripts/make_story.py, then uv run scripts/align_story.py for new sentences.
"""

import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "story" / "hat-de.txt"
GLOSSARY = ROOT / "story" / "glossaire.tsv"
TARGET = ROOT / "story" / "hat-de.json"
DECK_CREDIT = "Image : deck Anki Bé Học Tiếng Anh"
FAMILY_CREDIT = "Image envoyée par la famille"
SPEAKERS = {
    "conteuse": {"vi": "Bà kể", "fr": "la conteuse"},
    "hat-de": {"vi": "Hạt Dẻ", "fr": "Noisette", "image": "story/img/herisson.jpg"},
    "soc": {"vi": "Chú sóc", "fr": "l'écureuil", "image": "anki/img/1740155464694.jpg"},
    "chuot": {"vi": "Cô bé chuột", "fr": "la souris", "image": "story/img/souris.jpg"},
    "tho": {"vi": "Chú thỏ", "fr": "le lapin", "image": "anki/img/1739959104671.jpg"},
}
PUNCTUATION = ",.:;?!…"


def key(token: str) -> str:
    return token.strip(PUNCTUATION).lower()


def words(text: str, glossary: dict[str, dict], missing: set[str]) -> list[dict]:
    result = []
    for token in re.findall(r"[^\s{]+\{[^}]*\}\S*|\S+", text):
        match = re.fullmatch(r"(.+?)\{(.+)\}([" + PUNCTUATION + r"]*)", token)
        word = match.group(1) + match.group(3) if match else token
        entry = {"vi": word.replace("_", " ")}
        known = glossary.get(key(word), {})
        meaning = match.group(2) if match else known.get("sens")
        if meaning:
            entry["fr"] = meaning
        else:
            missing.add(key(word))
        if known.get("image"):
            entry["image"] = known["image"]
        result.append(entry)
    return result


def main() -> None:
    with GLOSSARY.open() as file:
        glossary = {row["mot"].lower(): row for row in csv.DictReader(file, delimiter="\t")}
    previous = json.loads(TARGET.read_text()) if TARGET.exists() else {"sentences": []}
    times = {sentence["vi"]: sentence for sentence in previous["sentences"] if "start" in sentence}

    scenes, sentences, missing = [], [], set()
    for line in SOURCE.read_text().splitlines():
        if line.startswith("## "):
            start, title, *pictures = [part.strip() for part in line[3:].split("|")]
            if scenes:
                scenes[-1]["end"] = float(start)
            if title != "end":
                scenes.append({"start": float(start), "title_fr": title, "pictures": pictures[0].split()})
        elif line.strip() and not line.startswith("#"):
            speaker, vietnamese, french = [part.strip() for part in line.split("|")]
            assert speaker in SPEAKERS, speaker
            sentence = {
                "scene": len(scenes) - 1,
                "speaker": speaker,
                "vi": re.sub(r"\{.+?\}", "", vietnamese).replace("_", " "),
                "fr": french,
                "words": words(vietnamese, glossary, missing),
            }
            old = times.get(sentence["vi"])
            if old and [w["vi"] for w in old["words"]] == [w["vi"] for w in sentence["words"]]:
                sentence.update(start=old["start"], end=old["end"])
                for new_word, old_word in zip(sentence["words"], old["words"]):
                    new_word.update(start=old_word["start"], end=old_word["end"])
            sentences.append(sentence)

    pictures = {picture for scene in scenes for picture in scene["pictures"]}
    pictures |= {speaker["image"] for speaker in SPEAKERS.values() if "image" in speaker}
    pictures |= {word["image"] for sentence in sentences for word in sentence["words"] if "image" in word}
    story = {
        "title": "Chú nhím Hạt Dẻ",
        "title_fr": "Noisette, le petit hérisson",
        "audio": "story/hat-de.mp3",
        "speakers": SPEAKERS,
        "scenes": scenes,
        "sentences": sentences,
        "credits": {p: DECK_CREDIT if p.startswith("anki/") else FAMILY_CREDIT for p in sorted(pictures)},
    }
    TARGET.write_text(json.dumps(story, ensure_ascii=False, indent=1) + "\n")
    aligned = sum("start" in sentence for sentence in sentences)
    print(f"wrote {TARGET}: {len(scenes)} scenes, {len(sentences)} sentences, {aligned} with times")
    if missing:
        print("no meaning for:", ", ".join(sorted(missing)))


if __name__ == "__main__":
    main()
