#!/usr/bin/env python3
"""Icons, logo and Open Graph images for awkmedia.com in the "Raport" look.

Run from PowerShell (Edge does not start from Git Bash):  python _strona/media.py [guides]
Writes: favicon.svg, favicon-96.png, favicon.ico, apple-touch-icon.png, logo.png,
        og-strona.jpg, og-detailing.jpg, og-meble.jpg, og-remonty.jpg,
        poradnik/og.jpg and poradnik/<slug>/og.jpg (texts from _strona/poradnik/*.md).
        With "guides" only the images of /poradnik/ are drawn.
Needs: fontTools, Pillow, Playwright for Python with Microsoft Edge.
"""
from __future__ import annotations

import base64
import html
import io
import re
import sys
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont
from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "fonts"
INK, HI = "#101418", "#FFD84A"


def glyph_path(text: str, cap: float, x: float, baseline: float) -> tuple[str, float]:
    """SVG path of `text` set in Newsreader (600), cap height `cap` px, starting at x on `baseline`."""
    font = TTFont(FONTS / "newsreader-pl.woff2")
    gs = font.getGlyphSet()
    cmap = font.getBestCmap()
    scale = cap / font["OS/2"].sCapHeight
    paths, pen_x = [], 0.0
    for ch in text:
        name = cmap[ord(ch)]
        pen = SVGPathPen(gs)
        gs[name].draw(pen)
        paths.append(f'<path transform="translate({x + pen_x * scale:.2f} {baseline}) scale({scale:.5f} {-scale:.5f})" d="{pen.getCommands()}"/>')
        pen_x += font["hmtx"][name][0]
    return "".join(paths), pen_x * scale


def text_width(text: str, cap: float) -> float:
    return glyph_path(text, cap, 0, 0)[1]


def mark_svg(size: int, rounded: bool, letters: str = "A") -> str:
    """Square mark: white serif letters on ink, yellow bar underneath."""
    # One letter fills half the height; a word is limited to two thirds of the width (Google may crop to a circle).
    cap = size * 0.50 if len(letters) == 1 else min(size * 0.27, size * 0.62 / text_width(letters, 1.0))
    width = text_width(letters, cap)
    x = (size - width) / 2
    bar_h = size * 0.075
    gap = size * 0.07
    block = cap + gap + bar_h
    baseline = (size - block) / 2 + cap
    paths, _ = glyph_path(letters, cap, x, baseline)
    rx = size * 0.22 if rounded else 0
    bar_w = max(width, size * 0.42)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" width="{size}" height="{size}">'
            f'<rect width="{size}" height="{size}" rx="{rx:.1f}" fill="{INK}"/>'
            f'<g fill="#FFFFFF">{paths}</g>'
            f'<rect x="{(size - bar_w) / 2:.2f}" y="{baseline + gap:.2f}" width="{bar_w:.2f}" height="{bar_h:.2f}" fill="{HI}"/></svg>')


def font_face() -> str:
    def b64(name: str) -> str:
        return base64.b64encode((FONTS / name).read_bytes()).decode()
    return (f'@font-face{{font-family:Newsreader;font-weight:600;src:url(data:font/woff2;base64,{b64("newsreader-pl.woff2")}) format("woff2")}}'
            f'@font-face{{font-family:Inter;font-weight:400 700;src:url(data:font/woff2;base64,{b64("inter-pl.woff2")}) format("woff2")}}')


OG_CSS = """
*{box-sizing:border-box;margin:0}
body{width:1200px;height:630px;background:#fff;color:#101418;font-family:Inter,Arial,sans-serif;overflow:hidden}
.page{position:relative;width:1200px;height:630px;border-top:10px solid #101418;padding:52px 64px 48px;display:grid;
  grid-template-columns:1.12fr .88fr;gap:48px;align-items:center}
.logo{position:absolute;left:64px;bottom:44px;font-family:Newsreader,Georgia,serif;font-weight:600;font-size:30px}
.site{position:absolute;right:64px;bottom:48px;font-size:20px;color:#4D5560}
.kicker{font-size:22px;font-weight:600;color:#4D5560;margin-bottom:18px}
h1{font-family:Newsreader,Georgia,serif;font-weight:600;font-size:62px;line-height:1.04;letter-spacing:-.01em;text-wrap:balance}
.sub{font-size:24px;line-height:1.4;color:#2A3038;margin-top:22px;max-width:30em}
.card{border:2px solid #101418;padding:28px 30px;margin-bottom:40px}
.cap{font-size:18px;color:#4D5560;border-bottom:1px solid #D5D9DE;padding-bottom:12px}
.row{padding:18px 0;border-bottom:1px solid #D5D9DE}
.row:last-child{border-bottom:0;padding-bottom:4px}
.who{font-size:17px;color:#4D5560}
.big{display:flex;align-items:baseline;gap:14px;margin-top:6px}
.num{font-family:Newsreader,Georgia,serif;font-weight:600;font-size:58px;line-height:1.05}
.num.mark{background:#FFD84A;padding:0 12px}
.lbl{font-size:20px}
.q{font-size:19px;font-weight:600;margin-top:16px}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}
.chips span{border:1.5px solid #101418;border-radius:999px;padding:4px 14px;font-size:18px}
.chips span.on{background:#101418;color:#fff}
.sub:empty{display:none}
.pt{position:relative;font-size:22px;line-height:1.35;padding:15px 0 15px 30px;border-bottom:1px solid #D5D9DE}
.pt:last-child{border-bottom:0;padding-bottom:2px}
.pt::before{content:"";position:absolute;left:2px;top:25px;width:11px;height:11px;background:#FFD84A;box-shadow:0 0 0 1.5px #101418}
"""


def og_html(kicker: str, h1: str, sub: str, card: str) -> str:
    return (f'<!doctype html><html lang="pl"><head><meta charset="utf-8"><style>{font_face()}{OG_CSS}</style></head><body>'
            f'<div class="page"><div><p class="kicker">{kicker}</p><h1>{h1}</h1><p class="sub">{sub}</p></div>'
            f'<div>{card}</div><p class="logo">AWK Media</p><p class="site">awkmedia.com</p></div></body></html>')


RESULTS_CARD = ('<div class="card"><p class="cap">Wyniki naszych kampanii</p>'
                '<div class="row"><p class="who">Firma wykończeniowa, Trójmiasto</p><p class="big"><span class="num">48&nbsp;zł</span><span class="lbl">za zgłoszenie</span></p></div>'
                '<div class="row"><p class="who">Firma remontowa, Warszawa</p><p class="big"><span class="num mark">29&nbsp;zł</span><span class="lbl">za zgłoszenie</span></p></div></div>')


def chips_card(rows: list[tuple[str, list[str], int]]) -> str:
    body = "".join(
        f'<p class="q">{q}</p><p class="chips">' + "".join(f'<span{" class=on" if i == on else ""}>{c}</span>' for i, c in enumerate(opts)) + "</p>"
        for q, opts, on in rows
    )
    return f'<div class="card"><p class="cap">Formularz w reklamie</p>{body}</div>'


OG = {
    "og-strona.jpg": og_html("Dla studiów detailingu, stolarzy i firm remontowych",
                             "Reklamy na Facebooku i&nbsp;Instagramie dla firm usługowych",
                             "Więcej telefonów od klientów, którzy chcą zacząć.", RESULTS_CARD),
    "og-detailing.jpg": og_html("Detailing · oklejanie aut · folie PPF",
                                "Reklama dla studia detailingowego",
                                "Zapytania od kierowców, którzy chcą umówić termin.",
                                chips_card([("Co chcesz zrobić?", ["folia PPF", "zmiana koloru", "powłoka ceramiczna", "korekta lakieru"], 0),
                                            ("Kiedy chcesz zacząć?", ["w tym tygodniu", "w tym miesiącu"], 1)])),
    "og-meble.jpg": og_html("Kuchnie · szafy · zabudowy na wymiar",
                            "Reklama mebli na wymiar i&nbsp;dla stolarzy",
                            "Zapytania od klientów z konkretnym projektem.",
                            chips_card([("Co chcesz zabudować?", ["kuchnia", "szafa lub garderoba", "łazienka"], 1),
                                        ("Masz wymiary albo projekt?", ["mam projekt", "potrzebny pomiar"], 1)])),
    "og-remonty.jpg": og_html("Remonty · wykończenia · firmy budowlane",
                              "Reklama firmy remontowej i&nbsp;wykończeniowej",
                              "W naszych kampaniach zgłoszenie kosztowało średnio od 29 do 48&nbsp;zł.", RESULTS_CARD),
}


def text(s: str) -> str:
    """Escaped text with one-letter words glued to the next word and amounts glued to their unit."""
    s = re.sub(r"(?<![\w-])([AaIiOoUuWwZz]) ", r"\1&nbsp;", html.escape(s, quote=False))
    return re.sub(r"(\d) (zł|%)", r"\1&nbsp;\2", s)


def points_card(points: list[str]) -> str:
    return '<div class="card"><p class="cap">W skrócie</p>' + "".join(f'<p class="pt">{text(p)}</p>' for p in points) + "</div>"


def guide_og() -> dict[str, str]:
    """Open Graph images of /poradnik/: the hub and one per guide."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import guide
    jobs = {"poradnik/og.jpg": og_html("Poradnik AWK Media", text("Reklamy na Facebooku dla firm usługowych"), "",
                                       points_card(["Ile kosztuje reklama i od czego to zależy", "Jak ją ustawić krok po kroku",
                                                    "Jak sprawdzić reklamy konkurencji"]))}
    for g in guide.guides():
        jobs[f"poradnik/{g.slug}/og.jpg"] = og_html(text(g.meta["og_kicker"]), text(g.meta["og_title"]), "",
                                                    points_card(g.items("og_points", "|")))
    return jobs


def shot(page, html_doc: str, w: int, h: int, transparent: bool = False) -> Image.Image:
    page.set_viewport_size({"width": w, "height": h})
    page.set_content(html_doc, wait_until="load")
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(150)
    return Image.open(io.BytesIO(page.screenshot(omit_background=transparent, clip={"x": 0, "y": 0, "width": w, "height": h})))


def svg_doc(svg: str) -> str:
    return f'<!doctype html><html><head><style>html,body{{margin:0;background:transparent}}svg{{display:block}}</style></head><body>{svg}</body></html>'


def main() -> None:
    only_guides = sys.argv[1:] == ["guides"]
    jobs = guide_og()
    if not only_guides:
        (ROOT / "favicon.svg").write_text(mark_svg(64, True), encoding="utf-8", newline="\n")
        print("wrote favicon.svg")
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page(device_scale_factor=1)
        for name, doc in jobs.items():
            out = ROOT / name
            out.parent.mkdir(parents=True, exist_ok=True)
            shot(page, doc, 1200, 630).convert("RGB").save(out, quality=88, optimize=True, progressive=True)
            print("wrote", name)
        if only_guides:
            browser.close()
            return
        shot(page, svg_doc(mark_svg(96, True)), 96, 96, transparent=True).save(ROOT / "favicon-96.png", optimize=True)
        print("wrote favicon-96.png")
        big = shot(page, svg_doc(mark_svg(256, True)), 256, 256, transparent=True)
        big.save(ROOT / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
        print("wrote favicon.ico")
        shot(page, svg_doc(mark_svg(180, False)), 180, 180).convert("RGB").save(ROOT / "apple-touch-icon.png", optimize=True)
        print("wrote apple-touch-icon.png")
        shot(page, svg_doc(mark_svg(512, False, "AWK")), 512, 512).convert("RGB").save(ROOT / "logo.png", optimize=True)
        print("wrote logo.png")
        for name, doc in OG.items():
            shot(page, doc, 1200, 630).convert("RGB").save(ROOT / name, quality=88, optimize=True, progressive=True)
            print("wrote", name)
        browser.close()


if __name__ == "__main__":
    main()
