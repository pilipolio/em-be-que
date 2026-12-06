"""Turn story/<name>.txt and story/glossaire.tsv into story/<name>.json.

The "@" lines at the top of story/<name>.txt give the title, the banner picture and the speakers.
The audio is assets/story/<name>.mp3.
A sentence keeps its word times from the previous story/<name>.json when its Vietnamese text
did not change, so a French correction does not need a new alignment.
Usage: python3 scripts/make_story.py <name>, then uv run scripts/align_story.py <name> for new sentences.
"""

import argparse
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GLOSSARY = ROOT / "story" / "glossaire.tsv"
DECK_CREDIT = "Image : deck Anki Bé Học Tiếng Anh"
FAMILY_CREDIT = "Image envoyée par la famille"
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
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("name", help="story name, for example hat-de")
    name = parser.parse_args().name
    source = ROOT / "story" / f"{name}.txt"
    target = ROOT / "story" / f"{name}.json"
    with GLOSSARY.open() as file:
        glossary = {row["mot"].lower(): row for row in csv.DictReader(file, delimiter="\t")}
    previous = json.loads(target.read_text()) if target.exists() else {"sentences": []}
    times = {sentence["vi"]: sentence for sentence in previous["sentences"] if "start" in sentence}

    header, speakers, scenes, sentences, missing = {}, {}, [], [], set()
    for line in source.read_text().splitlines():
        if line.startswith("@"):
            kind, *parts = [part.strip() for part in line[1:].split("|")]
            if kind == "speaker":
                speaker, vietnamese, french, *image = parts
                speakers[speaker] = {"vi": vietnamese, "fr": french} | ({"image": image[0]} if image else {})
            else:
                header[kind] = parts
        elif line.startswith("## "):
            start, title, *pictures = [part.strip() for part in line[3:].split("|")]
            if scenes:
                scenes[-1]["end"] = float(start)
            if title != "end":
                scenes.append({"start": float(start), "title_fr": title, "pictures": pictures[0].split()})
        elif line.strip() and not line.startswith("#"):
            speaker, vietnamese, french = [part.strip() for part in line.split("|")]
            assert speaker in speakers, speaker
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

    title, title_fr = header["title"]
    banner, banner_alt, banner_position = header["banner"]
    pictures = {picture for scene in scenes for picture in scene["pictures"]} | {banner}
    pictures |= {speaker["image"] for speaker in speakers.values() if "image" in speaker}
    pictures |= {word["image"] for sentence in sentences for word in sentence["words"] if "image" in word}
    story = {
        "title": title,
        "title_fr": title_fr,
        "source": f"story/{name}.json",
        "audio": f"story/{name}.mp3",
        "banner": {"image": banner, "alt": banner_alt, "position": banner_position},
        "speakers": speakers,
        "scenes": scenes,
        "sentences": sentences,
        "credits": {p: DECK_CREDIT if p.startswith("anki/") else FAMILY_CREDIT for p in sorted(pictures)},
    }
    target.write_text(json.dumps(story, ensure_ascii=False, indent=1) + "\n")
    aligned = sum("start" in sentence for sentence in sentences)
    print(f"wrote {target}: {len(scenes)} scenes, {len(sentences)} sentences, {aligned} with times")
    if missing:
        print("no meaning for:", ", ".join(sorted(missing)))


if __name__ == "__main__":
    main()
