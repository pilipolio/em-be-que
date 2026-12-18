"""Build dist/index.html (the landing page: big pictures of the pages of src/nav.html), dist/chanson.html (the song),
dist/animaux.html (the animal game), dist/imagier.html (all animals),
dist/memoire.html (memory game with the family voices),
and one page per story told by bà (STORIES, from story/<name>.json).

The song audio goes into the page as a data URI. The images stay as files in dist/img.
The animal pages read anki/animal.json; its pictures and sounds stay as files in dist/anki.
Each page gets the picture navigation of src/nav.html in place of __NAV__.
The Claude artifact host wraps the page in a document itself. Any other host needs --standalone.
Use --practice to include the local pronunciation game (dist/prononciation.html) and the melody experiment
(dist/melodie.html: the pitch of ông ngoại's family clips from anki/pitch.json, and SwiftF0 in the browser once
scripts/prepare_pitch.py has put its runtime in dist/pitch).
Usage: python3 scripts/build.py [--standalone] [--practice]
"""

import base64
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
STORIES = {"histoire.html": "hat-de", "histoire-oiseau.html": "chim-nho"}
# Each offset marks the start of the animal name in its family recording.
PRACTICE_SYLLABLE_STARTS = {"éléphant": 0.73, "cheval": 0.61, "lapin": 0.52, "cochon": 0.265}
STANDALONE_HEAD = (
    '<!doctype html>\n<html lang="fr">\n<head>\n<meta charset="utf-8">\n'
    '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
    "<style>body { margin: 0; } img { max-width: 100%; }</style>\n</head>\n<body>\n"
)


def main() -> None:
    song = json.loads((ROOT / "song.json").read_text())
    audio = base64.b64encode((ROOT / song["audio"]).read_bytes()).decode()
    credits = {
        name: {"credit": image["credit"], "licence_url": image.get("licence_url")}
        for name, image in song["images"].items()
    }
    page = (ROOT / "src" / "page.html").read_text()
    page = page.replace("__SENTENCES__", json.dumps(song["sentences"], ensure_ascii=False))
    page = page.replace("__CREDITS__", json.dumps(credits, ensure_ascii=False))
    page = page.replace("__AUDIO__", f"data:audio/mpeg;base64,{audio}")

    (DIST / "img").mkdir(parents=True, exist_ok=True)
    for name in credits:
        shutil.copy(ROOT / "assets" / "img" / name, DIST / "img" / name)
    write(page, "chanson.html")

    # The landing page shows every page of the nav but itself, each as a large picture with its name.
    links = re.findall(r'<a href="([^"]+)" aria-label="([^"]+)"[^>]*>(.*?)</a>', navigation())
    tiles = "\n    ".join(
        f'<a href="{href}"><span class="tile">{inner}</span>{label}</a>'
        for href, label, inner in links
        if href != "index.html"
    )
    write((ROOT / "src" / "accueil.html").read_text().replace("__TILES__", tiles), "index.html")

    animals = json.loads((ROOT / "anki" / "animal.json").read_text())
    shutil.copytree(ROOT / "assets" / "anki", DIST / "anki", dirs_exist_ok=True)
    shutil.copytree(ROOT / "assets" / "voice", DIST / "voice", dirs_exist_ok=True)
    for name in ("animaux.html", "imagier.html", "memoire.html"):
        page = (ROOT / "src" / name).read_text()
        write(page.replace("__ANIMALS__", json.dumps(animals, ensure_ascii=False)), name)

    if "--practice" in sys.argv:
        by_name = {animal["fr"]: animal for animal in animals}
        cards = []
        for name, start in PRACTICE_SYLLABLE_STARTS.items():
            animal = by_name[name]
            card = {field: animal[field] for field in ("fr", "vi", "thumbnail", "image", "audio")}
            cards.append({**card, "syllableStart": start})
        practice = (ROOT / "src" / "prononciation.html").read_text()
        practice = practice.replace("__PRACTICE_CARDS__", json.dumps(cards, ensure_ascii=False))
        write(practice, "prononciation.html")

        offline = json.loads((ROOT / "anki" / "pitch.json").read_text())
        clips = []
        for animal in animals:
            pitch = offline["clips"].get(str(animal["id"]))
            if not animal["audio"].startswith("voice/") or pitch is None:
                continue
            clip = {field: animal[field] for field in ("id", "fr", "vi", "thumbnail", "image", "audio")}
            clip["syllableStart"] = PRACTICE_SYLLABLE_STARTS.get(animal["fr"])
            clip["offline"] = {"hz": pitch["hz"], "confidence": pitch["confidence"]}
            clips.append(clip)
        clips.sort(key=lambda clip: (clip["syllableStart"] is None, clip["fr"]))
        tracker = {key: offline[key] for key in ("tracker", "fmin", "fmax")}
        melody = (ROOT / "src" / "melodie.html").read_text().replace("__TRACKER__", json.dumps(tracker))
        write(melody.replace("__MELODY_CLIPS__", json.dumps(clips, ensure_ascii=False)), "melodie.html")
        scripts = ("practice-audio.js", "microphone-worklet.js", "whisper-worker.js")
        for name in scripts + ("pitch-tracker.js", "pitch-worker.js"):
            shutil.copy(ROOT / "src" / name, DIST / name)

    shutil.copytree(ROOT / "assets" / "story", DIST / "story", dirs_exist_ok=True)
    template = (ROOT / "src" / "histoire.html").read_text()
    for name, story_name in STORIES.items():
        story = json.loads((ROOT / "story" / f"{story_name}.json").read_text())
        write(template.replace("__STORY__", json.dumps(story, ensure_ascii=False)), name)


def navigation() -> str:
    nav = (ROOT / "src" / "nav.html").read_text()
    before, practice_link, after = nav.split("<!-- local practice -->")
    return before + (practice_link if "--practice" in sys.argv else "") + after


def write(page: str, name: str) -> None:
    nav = navigation()
    current = f'href="{name}"'
    assert nav.count(current) == 1, f"no nav link for {name}"
    page = page.replace("__NAV__", nav.replace(current, f'{current} aria-current="page"'))
    if "--standalone" in sys.argv:
        page = STANDALONE_HEAD + page + "</body>\n</html>\n"
    (DIST / name).write_text(page)
    print(f"wrote {DIST / name} ({len(page) // 1024} kB)")


if __name__ == "__main__":
    main()
