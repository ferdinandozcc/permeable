"""Rebuilds docs/tour.gif, the animated tour at the top of the README, by filming the page in this repository.

    python tools/tour.py

Needs playwright with a Chrome or Chromium, and Pillow. Set CHROME to the browser's path if playwright has none of
its own. Nothing here is checked in CI: run it after a change to the page that the tour should show.
"""
from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "docs" / "index.html"
OUT = ROOT / "docs" / "tour.gif"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
PINE = (23, 63, 68)
SIZE = {"width": 1360, "height": 860}
TOP = "() => window.scrollTo(0, document.getElementById('guide').getBoundingClientRect().top + window.scrollY - 14)"
LISTS = ("() => { document.querySelectorAll('#lists > div').forEach(d => { d.querySelector('details').open = true; }); "
         "document.getElementById('lists').scrollIntoView(); "
         "window.scrollBy(0, -16 - document.getElementById('guide').offsetHeight); }")
SESSION = ("() => { const box = document.getElementById('l-session'); "
           "box.querySelectorAll('details').forEach((d, i) => { d.open = i === 1; }); box.scrollIntoView(); "
           "window.scrollBy(0, 150 - document.getElementById('guide').offsetHeight); }")
STEPS = [
    ("Start at a number. Each layer answers one question about the layer above", [TOP]),
    ("Select a card to see what leads to it, what it rests on and who to ask",
     ["() => window.permeable.select('Enterprise renewals', null)"]),
    ("Two teams count the same number in two ways, and the published value matches neither",
     ["() => window.permeable.walkFrom('First-time fix rate')"]),
    ("Every finding comes from a rule, and every open question names who can answer it",
     ["() => window.permeable.close()", LISTS]),
    ("A brief for one piece of work, with contacts and links and never a key",
     [TOP, "() => window.permeable.select('On-site repairs', null)", "() => window.permeable.brief('On-site repairs')"]),
    ("A session a script typed, marked as such. It stops before any confirmation",
     ["() => { document.getElementById('briefbox').close(); window.permeable.close(); }", SESSION]),
]


def capture(folder: Path) -> list[Path]:
    chrome = os.getenv("CHROME") or shutil.which("google-chrome") or shutil.which("chromium")
    shots = []
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, args=["--no-sandbox"]) if chrome else p.chromium.launch()
        page = browser.new_page(viewport=SIZE)
        page.goto(PAGE.as_uri())
        page.wait_for_timeout(900)
        for index, (_, actions) in enumerate(STEPS):
            for action in actions:
                page.evaluate(action)
                page.wait_for_timeout(350)
            page.wait_for_timeout(5200 if index == len(STEPS) - 1 else 500)      # the map needs time to settle
            shots.append(folder / f"{index}.png")
            page.screenshot(path=str(shots[-1]))
        browser.close()
    return shots


def main() -> None:
    font = ImageFont.truetype(FONT, 25)
    frames = []
    with tempfile.TemporaryDirectory() as scratch:
        for (caption, _), path in zip(STEPS, capture(Path(scratch)), strict=True):
            image = Image.open(path).convert("RGB")
            width, height = image.size
            canvas = Image.new("RGB", (width, height + 64), PINE)
            canvas.paste(image, (0, 0))
            ImageDraw.Draw(canvas).text((28, height + 17), caption, font=font, fill=(255, 255, 255))
            small = canvas.resize((1000, round((height + 64) * 1000 / width)), Image.LANCZOS)
            frames.append(small.convert("P", palette=Image.ADAPTIVE, colors=128))
    frames[0].save(OUT, save_all=True, append_images=frames[1:], duration=[3600] + [3200] * (len(frames) - 1), loop=0, optimize=True)
    print(OUT.relative_to(ROOT), f"{OUT.stat().st_size // 1024} KB, {len(frames)} frames")


if __name__ == "__main__":
    main()
