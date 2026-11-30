"""Render 1200x630 social images (og.jpg) for /poradnik/ pages in the Perla style.

Needs Playwright for Python and Microsoft Edge. On Windows run it from PowerShell
(Edge does not start from Git Bash): python _poradnik/og.py
Output: poradnik/og.jpg and poradnik/<slug>/og.jpg
"""
import html
import json
import re
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "_poradnik"
FONTS = (ROOT / "fonts").as_uri()

TEMPLATE = """<!doctype html><html lang="pl"><head><meta charset="utf-8"><style>
@font-face { font-family: "Manrope"; font-weight: 200 800; src: url("__FONTS__/manrope-latin-ext.woff2") format("woff2"); unicode-range: U+0100-02BA, U+1E00-1E9F; }
@font-face { font-family: "Manrope"; font-weight: 200 800; src: url("__FONTS__/manrope-latin.woff2") format("woff2"); unicode-range: U+0000-00FF, U+2000-206F; }
@font-face { font-family: "Instrument Serif"; font-style: italic; src: url("__FONTS__/instrument-serif-italic-latin.woff2") format("woff2"); }
* { box-sizing: border-box; margin: 0; }
html, body { width: 1200px; height: 630px; overflow: hidden; }
body { position: relative; background: radial-gradient(90% 90% at 78% 30%, #1E1828 0%, #0D0B10 62%); color: #F4EFEA; font-family: "Manrope", sans-serif; -webkit-font-smoothing: antialiased; }
.text { position: absolute; left: 80px; top: 70px; bottom: 64px; width: 640px; display: flex; flex-direction: column; }
.brand { display: flex; align-items: center; gap: 14px; font-size: 26px; font-weight: 700; letter-spacing: -.03em; }
.brand i { width: 28px; height: 28px; border-radius: 50%; background: radial-gradient(circle at 34% 30%, #FFFFFF 0, #EDE3F7 22%, #B9A6D8 58%, #4E4064 100%); box-shadow: 0 0 18px rgba(217, 200, 240, .55); }
.kicker { margin-top: auto; font-size: 20px; font-weight: 700; letter-spacing: .1em; text-transform: uppercase; color: #E8CBA8; }
h1 { margin-top: 16px; font-size: __SIZE__px; line-height: 1.04; font-weight: 750; letter-spacing: -.045em;
  background: linear-gradient(180deg, #FFFFFF 40%, rgba(233, 221, 245, .78) 100%); -webkit-background-clip: text; background-clip: text; color: transparent; }
h1 .ai { font-family: "Instrument Serif", serif; font-style: italic; font-weight: 400; letter-spacing: -.01em; padding-right: .08em;
  background: linear-gradient(100deg, #F3E3D3 0%, #D9C8F0 38%, #BFE6EC 68%, #F3E3D3 100%); -webkit-background-clip: text; background-clip: text; color: transparent; }
.sub { margin-top: 20px; font-size: 26px; line-height: 1.3; font-weight: 500; color: rgba(244, 239, 234, .78); max-width: 600px; }
.url { margin-top: auto; font-size: 22px; color: rgba(244, 239, 234, .6); }
.orb-wrap { position: absolute; right: 64px; top: 50%; width: 380px; height: 380px; transform: translateY(-50%); }
.orb-glow { position: absolute; inset: -30%; border-radius: 50%; background: radial-gradient(closest-side, rgba(217, 200, 240, .36), rgba(232, 203, 168, .14) 55%, rgba(232, 203, 168, 0) 78%); }
.orb { position: absolute; inset: 0; border-radius: 50%; overflow: hidden; background: radial-gradient(circle at 46% 40%, #F1E8FA 0%, #C3B0DF 32%, #6A5884 66%, #1C1624 100%); }
.orb .swirl { position: absolute; inset: -12%; background: conic-gradient(from 40deg, #F3E3D3, #D9C8F0, #BFE6EC, #F7D6E6, #F3E3D3); mix-blend-mode: soft-light; opacity: .95; }
.orb .blobs { position: absolute; inset: -10%; filter: blur(22px); }
.orb .blobs i { position: absolute; width: 46%; height: 46%; border-radius: 50%; mix-blend-mode: screen; }
.orb .blobs i:nth-child(1) { left: 12%; top: 54%; background: #E8CBA8; opacity: .42; }
.orb .blobs i:nth-child(2) { right: 8%; top: 46%; background: #BFE6EC; opacity: .4; }
.orb .blobs i:nth-child(3) { left: 30%; top: 6%; background: #F7D6E6; opacity: .3; }
.orb .gloss { position: absolute; inset: 0; border-radius: 50%; box-shadow: inset 0 0 0 1px rgba(255, 255, 255, .2);
  background: radial-gradient(circle at 31% 25%, rgba(255, 255, 255, .95) 0 2.5%, rgba(255, 255, 255, .35) 7%, rgba(255, 255, 255, 0) 18%),
    radial-gradient(circle at 76% 82%, rgba(191, 230, 236, .38), rgba(191, 230, 236, 0) 30%),
    radial-gradient(circle at 38% 32%, rgba(13, 11, 16, 0) 42%, rgba(13, 11, 16, .62) 100%); }
</style></head><body>
<div class="text">
  <div class="brand"><i></i>AWK Media</div>
  <div class="kicker">__KICKER__</div>
  <h1>__TITLE__</h1>
  <p class="sub">__SUB__</p>
  <div class="url">__URL__</div>
</div>
<div class="orb-wrap"><div class="orb-glow"></div><div class="orb"><div class="swirl"></div><div class="blobs"><i></i><i></i><i></i></div><div class="gloss"></div></div></div>
</body></html>"""


def card(kicker: str, title: str, sub: str, url: str) -> str:
    size = 64 if len(title) <= 32 else 56
    t = re.sub(r"\bAI\b", '<span class="ai">AI</span>', html.escape(title))
    return (TEMPLATE.replace("__FONTS__", FONTS).replace("__SIZE__", str(size)).replace("__KICKER__", html.escape(kicker))
            .replace("__TITLE__", t).replace("__SUB__", html.escape(sub)).replace("__URL__", html.escape(url)))


def main():
    cfg = json.loads((SRC / "articles.json").read_text(encoding="utf-8"))
    jobs = [(card("Poradniki z danymi i źródłami", cfg["hub_h1"], cfg["hub_og_sub"], "awkmedia.com/poradnik"), ROOT / "poradnik" / "og.jpg")]
    for slug in cfg["order"]:
        m = json.loads((SRC / "artykuly" / f"{slug}.json").read_text(encoding="utf-8"))
        jobs.append((card("Poradnik dla klinik", m["crumb"], m["og_sub"], "awkmedia.com/poradnik"), ROOT / "poradnik" / slug / "og.jpg"))
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page(viewport={"width": 1200, "height": 630})
        for i, (doc, out) in enumerate(jobs):
            f = Path(tmp) / f"og{i}.html"
            f.write_text(doc, encoding="utf-8")
            page.goto(f.as_uri(), wait_until="load")
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(300)
            out.parent.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(out), type="jpeg", quality=88)
            print("wrote", out.relative_to(ROOT), out.stat().st_size, "B")
        browser.close()


if __name__ == "__main__":
    main()
