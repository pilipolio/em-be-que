"""Build dist/index.html (the landing page: big pictures of the pages of src/nav.html), dist/chanson.html (the song),
dist/animaux.html (the animal game), dist/imagier.html (all animals),
dist/memoire.html (memory game with the family voices),
and one page per story told by bà (STORIES, from story/<name>.json).

The song audio goes into the page as a data URI. The images stay as files in dist/img.
The animal pages read anki/animal.json; its pictures and sounds stay as files in dist/anki.
Each page gets the picture navigation of src/nav.html in place of __NAV__.
The Claude artifact host wraps the page in a document itself. Any other host needs --standalone.
Usage: python3 scripts/build.py [--standalone]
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
    links = re.findall(r'<a href="([^"]+)" aria-label="([^"]+)">(.*?)</a>', (ROOT / "src" / "nav.html").read_text())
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

    shutil.copytree(ROOT / "assets" / "story", DIST / "story", dirs_exist_ok=True)
    template = (ROOT / "src" / "histoire.html").read_text()
    for name, story_name in STORIES.items():
        story = json.loads((ROOT / "story" / f"{story_name}.json").read_text())
        write(template.replace("__STORY__", json.dumps(story, ensure_ascii=False)), name)


def write(page: str, name: str) -> None:
    nav = (ROOT / "src" / "nav.html").read_text()
    current = f'href="{name}"'
    assert nav.count(current) == 1, f"no nav link for {name}"
    page = page.replace("__NAV__", nav.replace(current, f'{current} aria-current="page"'))
    if "--standalone" in sys.argv:
        page = STANDALONE_HEAD + page + "</body>\n</html>\n"
    (DIST / name).write_text(page)
    print(f"wrote {DIST / name} ({len(page) // 1024} kB)")


if __name__ == "__main__":
    main()
