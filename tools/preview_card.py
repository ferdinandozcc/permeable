"""Make docs/preview.png, the 1200x630 card a link to the page shows, in this repository's colours.

    python tools/preview_card.py

Needs playwright with a Chrome or Chromium. Set CHROME to the browser's path if playwright has none of its own.
The title is centred because some sites crop the card to a square.
"""
from __future__ import annotations

import base64
import html
import os
import shutil
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "preview.png"
FONT = ROOT / "tools" / "fonts" / "schibsted-grotesk.woff2"
TITLE, SUB = ["permeable"], ["From a number back to the data,", "the work and the team behind it."]
FOOT = "Demo with fictional data · Ferdinando ZCC"
BG, BAR = "#173F44", "#E6F36B"


def main() -> None:
    face = base64.b64encode(FONT.read_bytes()).decode()
    doc = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
@font-face{{font-family:F;src:url(data:font/woff2;base64,{face}) format("woff2");font-weight:400 900}}
html,body{{margin:0;width:1200px;height:630px;background:{BG};font-family:F,sans-serif;color:#fff;overflow:hidden}}
.w{{position:absolute;inset:0;display:flex;flex-direction:column;justify-content:center;align-items:center;text-align:center;padding:0 80px}}
h1{{font-size:112px;line-height:1;font-weight:800;margin:0;letter-spacing:-4px}}
.b{{width:120px;height:10px;background:{BAR};border-radius:5px;margin:36px 0 34px}}
p{{font-size:36px;line-height:1.3;margin:0;color:rgba(255,255,255,.88)}}
.f{{position:absolute;bottom:34px;left:0;right:0;text-align:center;font-size:22px;color:rgba(255,255,255,.62)}}
</style></head><body><div class="w"><h1>{'<br>'.join(map(html.escape, TITLE))}</h1><div class="b"></div>
<p>{'<br>'.join(map(html.escape, SUB))}</p></div><div class="f">{html.escape(FOOT)}</div></body></html>"""
    scratch = OUT.with_suffix(".card.html")
    scratch.write_text(doc, encoding="utf-8")
    chrome = os.getenv("CHROME") or shutil.which("google-chrome") or shutil.which("chromium")
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, args=["--no-sandbox"]) if chrome else p.chromium.launch()
        page = browser.new_page(viewport={"width": 1200, "height": 630})
        page.goto(scratch.resolve().as_uri())
        page.wait_for_timeout(400)
        page.screenshot(path=str(OUT))
        browser.close()
    scratch.unlink()
    print(OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
