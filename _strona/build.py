#!/usr/bin/env python3
"""Generator of the awkmedia.com home page, the industry pages, 404 and the sitemap (look "Raport").

Run:      python _strona/build.py                  -> writes into the repository root
Preview:  python _strona/build.py --preview <dir>  -> same pages with links ending in index.html,
          for previews that do not serve directory indexes (the live site keeps clean URLs)

Output: index.html, reklama-dla-studia-detailingowego/index.html, reklama-mebli-na-wymiar/index.html,
        reklama-firmy-remontowej/index.html, 404.html, sitemap.xml, and the guide written by _strona/guide.py:
        poradnik/index.html and poradnik/<slug>/index.html (sources in _strona/poradnik/*.md: guides about ads
        and guides for aesthetic clinics).

Copy rules (Antek, 20.12.2026):
- no numbers on the pages except percentages, the cost of one lead (zł) and the phone number;
  years only inside the titles of sources;
- talk about effects for the client, the "how" in one sentence at most;
- no prices of AWK services; every statistic has its source;
- FAQ text in HTML and in JSON-LD comes from the same strings.
The form posts to the same n8n webhook as before (field names, hidden `oferta=reklamy`, consent text v3).
"""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://awkmedia.com"
PHONE = "736 840 712"
PHONE_TEL = "+48736840712"
EMAIL = "awk.mediasolutions@gmail.com"
CALENDLY = "https://calendly.com/awk-mediasolutions/pierwszy-telefon"
LEAD_URL = "https://n8n.awkmedia.com/webhook/klinika-demo-zgloszenie"
AD_LIBRARY = "https://www.facebook.com/ads/library/"

SRC_DATAREPORTAL = "Źródło: DataReportal, Digital 2026: Poland"
SRC_BRIGHTLOCAL = "Źródło: BrightLocal, Local Consumer Review Survey 2026 (USA)"
SRC_VELOCIFY = "Źródło: Velocify, badanie zapytań sprzedażowych (USA)"

PREVIEW = False  # set by --preview: links end in index.html
PREVIEW_META = ('<meta name="claude:search" content="Podgląd nowej strony awkmedia.com w stylu raportu: strona główna o reklamach '
                'na Facebooku, Instagramie, w Google i TikToku dla firm usługowych i trzy podstrony branżowe. Biała strona z szeryfowymi nagłówkami, '
                'kartą wyników kampanii, pytaniami i formularzem zamówienia bezpłatnego zestawienia reklam konkurencji.">\n')

# ---------------------------------------------------------------------------------------------------------
# Text helpers
# ---------------------------------------------------------------------------------------------------------

_TAG = re.compile(r"(<[^>]+>)")
_ORPHAN = re.compile(r"(?<![\w-])([AaIiOoUuWwZz]) ")
_UNIT = re.compile(r"(\d) (zł|%)")
_LINK = re.compile(r"\[\[([^|\]]+)\|([^\]]+)\]\]")


def e(s: str) -> str:
    return html.escape(s, quote=True)


def nb(s: str) -> str:
    """Glue one-letter words and units to the next word (Polish typography), outside tags only."""
    parts = _TAG.split(s)
    for i in range(0, len(parts), 2):
        parts[i] = _UNIT.sub(r"\1&nbsp;\2", _ORPHAN.sub(r"\1&nbsp;", parts[i]))
    return "".join(parts)


def rich(s: str, base: str = "") -> str:
    """[[text|url]] -> link. A url starting with "/" is a page of this site: relative to `base`, preview-aware."""
    def link(m: re.Match) -> str:
        text, url = m.group(1), m.group(2)
        if url.startswith("/"):
            path, _, frag = url.partition("#")
            return f'<a href="{href(base, path.strip("/"))}{"#" + frag if frag else ""}">{text}</a>'
        return f'<a href="{url}" target="_blank" rel="noopener">{text}</a>'
    return _LINK.sub(link, s)


def plain(s: str) -> str:
    return _LINK.sub(r"\1", s)


def without_stats(s: str) -> str:
    """Drop sentences with a statistic (they need their source next to them, which JSON-LD has not)."""
    return " ".join(x for x in re.split(r"(?<=\.)\s+", s) if "%" not in x)


def ld(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2).replace("</", "<\\/")


def phone_html() -> str:
    return PHONE.replace(" ", "&nbsp;")


# ---------------------------------------------------------------------------------------------------------
# Pages: slug "" is the home page
# ---------------------------------------------------------------------------------------------------------

INDUSTRIES = [
    {
        "slug": "reklama-dla-studia-detailingowego",
        "crumb": "Reklama dla studia detailingowego",
        "card_h3": "Studia detailingu, oklejania aut i folii PPF",
        "card_p": "Reklamy pokazują Twoje realizacje, a formularz pyta o auto, usługę i termin. Dzwonisz do kierowców, którzy wiedzą, czego chcą.",
        "card_link": "Reklama dla studia detailingowego",
        "source": "strona-detailing",
    },
    {
        "slug": "reklama-mebli-na-wymiar",
        "crumb": "Reklama mebli na wymiar",
        "card_h3": "Meble na wymiar i stolarze",
        "card_p": "Klient opisuje, co chce zabudować i na kiedy, zanim zadzwonisz. Rozmowa zaczyna się od konkretów, a nie od pytania o cenę.",
        "card_link": "Reklama mebli na wymiar",
        "source": "strona-meble",
    },
    {
        "slug": "reklama-firmy-remontowej",
        "crumb": "Reklama firmy remontowej",
        "card_h3": "Remonty i wykończenia",
        "card_p": "Tu prowadzimy kampanie najdłużej. Formularz pyta o zakres i termin remontu, więc od pierwszego telefonu wiesz, z kim rozmawiasz.",
        "card_link": "Reklama firmy remontowej",
        "source": "strona-remonty",
    },
]

MODIFIED = {"": "2026-12-22", **{p["slug"]: "2026-12-20" for p in INDUSTRIES}}

# Logo: the old one, bold "AWK" over "AWK MEDIA", back since 22.12.2026 (Antek). Traced by _strona/logo/trace.py;
# _strona/media.py writes logo-awk.svg (header) and logo-awk-white.svg (footer) from _strona/logo/awk-media.svg.
LOGO_BOX = tuple(float(v) for v in re.search(
    r'viewBox="0 0 ([\d.]+) ([\d.]+)"',
    (Path(__file__).resolve().parent / "logo" / "awk-media.svg").read_text(encoding="utf-8")).groups())


def logo_img(base: str, white: bool = False) -> str:
    """<img> of the logo; width and height attributes keep the layout from moving while it loads."""
    height = 48 if white else 52
    name = "logo-awk-white.svg" if white else "logo-awk.svg"
    return f'<img src="{base}{name}" alt="AWK Media" width="{round(height * LOGO_BOX[0] / LOGO_BOX[1])}" height="{height}">'


def href(base: str, slug: str = "") -> str:
    """Link to a page of this site. base: '' (root page), '../' (industry page, guide hub), '../../' (guide) or '/' (404)."""
    if PREVIEW:
        return f"{base}{slug + '/' if slug else ''}index.html"
    if not slug:
        return base or "./"
    return f"{base}{slug}/"


GUIDE_COST = "/poradnik/ile-kosztuje-reklama-na-facebooku/"
GUIDE_ADLIB = "/poradnik/biblioteka-reklam-facebook/"


def guide():
    """_strona/guide.py (the /poradnik/ pages). It imports this module as `build`, so it must get this very module
    (with its PREVIEW flag), also when this file runs as __main__."""
    sys.modules.setdefault("build", sys.modules[__name__])
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    import guide as module
    return module


# ---------------------------------------------------------------------------------------------------------
# Styles
# ---------------------------------------------------------------------------------------------------------

def css(base: str) -> str:
    fonts = f"{base}fonts/"
    return f"""@font-face{{font-family:"Newsreader";font-style:normal;font-weight:600;font-display:swap;src:url("{fonts}newsreader-pl.woff2") format("woff2")}}
@font-face{{font-family:"Inter";font-style:normal;font-weight:400 700;font-display:swap;src:url("{fonts}inter-pl.woff2") format("woff2")}}
@font-face{{font-family:"Newsreader fallback";font-weight:600;src:local("Georgia Bold"),local("Georgia-Bold"),local("Georgia");size-adjust:85.89%;ascent-override:85.57%;descent-override:30.85%;line-gap-override:0%}}
@font-face{{font-family:"Inter fallback";font-weight:400;src:local("Arial"),local("ArialMT");size-adjust:106.9%;ascent-override:90.62%;descent-override:22.56%;line-gap-override:0%}}
@font-face{{font-family:"Inter fallback";font-weight:600 700;src:local("Arial Bold"),local("Arial-BoldMT");size-adjust:106.9%;ascent-override:90.62%;descent-override:22.56%;line-gap-override:0%}}
:root{{--ink:#101418;--text:#2A3038;--muted:#4D5560;--line:#D5D9DE;--hi:#FFD84A;--d-text:#C9CED4;--d-muted:#AAB1B9;--d-line:#3A414A;--serif:Newsreader,"Newsreader fallback",Georgia,"Times New Roman",serif}}
*,*::before,*::after{{box-sizing:border-box}}
html{{-webkit-text-size-adjust:100%;text-size-adjust:100%}}
@media (prefers-reduced-motion:no-preference){{html{{scroll-behavior:smooth}}}}
body{{margin:0;background:#fff;color:var(--ink);font:400 17px/1.6 Inter,"Inter fallback",Arial,sans-serif;-webkit-font-smoothing:antialiased}}
a{{color:inherit;text-decoration-thickness:1px;text-underline-offset:3px}}
a:hover{{color:var(--muted)}}
:focus-visible{{outline:2px solid var(--ink);outline-offset:3px}}
.dark :focus-visible{{outline-color:#fff}}
.skip{{position:absolute;left:-9999px;top:8px;z-index:10;background:var(--ink);color:#fff;padding:10px 14px}}
.skip:focus{{left:8px}}
.wrap{{max-width:1240px;margin:0 auto;padding-left:clamp(16px,4vw,48px);padding-right:clamp(16px,4vw,48px)}}
h1,h2,h3,.serif{{font-family:var(--serif);font-weight:600;line-height:1.08;letter-spacing:-.01em;margin:0;text-wrap:balance}}
h1{{font-size:clamp(38px,4.4vw,56px)}}
h2{{font-size:clamp(30px,3.6vw,46px)}}
h3{{font-size:clamp(21px,1.8vw,24px);line-height:1.2}}
p,ul,ol{{margin:0}}
.kicker{{font-size:15px;font-weight:600;color:var(--muted);margin-bottom:16px}}
.lead{{font-size:clamp(18px,1.5vw,20px);line-height:1.55;color:var(--text);max-width:34em;margin-top:22px}}
.intro{{font-size:18px;color:var(--text);max-width:38em;margin-top:16px}}
.src{{font-size:13px;line-height:1.45;color:var(--muted);margin-top:8px}}
.sec{{border-top:1px solid var(--ink)}}
.pad{{padding-top:clamp(56px,7vw,88px);padding-bottom:clamp(56px,7vw,88px)}}
.btn{{display:inline-flex;align-items:center;justify-content:center;gap:10px;min-height:48px;padding:0 22px;border:0;border-radius:4px;background:var(--ink);color:#fff;font-family:inherit;font-size:16px;font-weight:600;line-height:1.2;text-decoration:none;cursor:pointer}}
.btn:hover{{background:#2A3038;color:#fff}}
.btn.hi{{background:var(--hi);color:var(--ink)}}
.btn.hi:hover{{background:#FFE37A;color:var(--ink)}}
.btn:disabled{{opacity:.6;cursor:wait}}
.top{{border-top:4px solid var(--ink);border-bottom:1px solid var(--ink)}}
.top-in{{display:flex;align-items:center;justify-content:space-between;gap:16px;min-height:72px;padding-top:10px;padding-bottom:10px}}
.logo{{display:block;flex:none;line-height:0;text-decoration:none}}
.logo img{{display:block;height:52px;width:auto}}
.nav{{display:flex;align-items:center;gap:22px}}
.nav a{{font-size:15px;text-decoration:none}}
.nav .tel{{font-weight:600;white-space:nowrap}}
.nav .btn{{min-height:44px;padding:0 18px;font-size:15px}}
@media (max-width:1100px){{.nav .opt{{display:none}}}}
@media (max-width:560px){{.nav .btn{{display:none}}.logo img{{height:44px}}}}
.crumbs{{padding-top:20px;font-size:14px;color:var(--muted)}}
.crumbs ol{{list-style:none;padding:0;display:flex;flex-wrap:wrap;gap:6px}}
.crumbs li+li::before{{content:"/";margin-right:6px}}
.hero{{display:grid;grid-template-columns:minmax(0,1.05fr) minmax(0,1fr);gap:clamp(36px,5vw,64px);align-items:center;padding-top:clamp(36px,6vw,72px);padding-bottom:clamp(56px,7vw,88px)}}
@media (max-width:920px){{.hero{{grid-template-columns:minmax(0,1fr)}}}}
.cta-row{{display:flex;flex-wrap:wrap;align-items:center;gap:14px 24px;margin-top:32px}}
.call{{font-size:17px;font-weight:600}}
.facts{{display:flex;flex-wrap:wrap;gap:6px 20px;margin-top:26px;font-size:14px;color:var(--muted)}}
.facts span::before{{content:"";display:inline-block;width:6px;height:6px;margin-right:8px;background:var(--ink);vertical-align:2px}}
.card{{margin:0;border:1px solid var(--ink);background:#fff;padding:clamp(20px,3vw,34px);box-shadow:0 18px 40px rgba(16,20,24,.08)}}
.card-cap{{display:flex;flex-wrap:wrap;justify-content:space-between;gap:4px 12px;padding-bottom:12px;border-bottom:1px solid var(--line);font-size:14px;color:var(--muted)}}
.res{{padding:22px 0;border-bottom:1px solid var(--line)}}
.res-who{{font-size:14px;color:var(--muted)}}
.res-big{{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 14px;margin-top:6px}}
.res-big span:last-child{{font-size:16px}}
.num{{font-family:var(--serif);font-weight:600;font-size:clamp(40px,4.2vw,52px);line-height:1.05;white-space:nowrap}}
.num.mark{{background:var(--hi);padding:0 10px}}
.bar{{margin-top:16px}}
.bar-l{{display:flex;justify-content:space-between;gap:16px;font-size:15px;line-height:1.4}}
.bar-t{{height:12px;margin-top:6px;background:#ECEEF1}}
.bar-t i{{display:block;height:100%;background:var(--ink)}}
.q{{padding:16px 0;border-bottom:1px solid var(--line)}}
.q>p:first-child{{font-size:15px;font-weight:600}}
.chips{{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}}
.chips span{{border:1px solid var(--ink);border-radius:999px;padding:3px 12px;font-size:14px}}
.chips span.on{{background:var(--ink);color:#fff}}
.fill{{margin-top:10px;padding-bottom:4px;border-bottom:1px solid #8A929C;font-size:14px;color:var(--muted)}}
.mock-note{{margin-top:18px;font-size:15px}}
.mock-note b{{background:var(--hi);padding:0 4px;font-weight:600;-webkit-box-decoration-break:clone;box-decoration-break:clone}}
.split{{display:grid;grid-template-columns:minmax(0,.9fr) minmax(0,1.1fr);gap:36px 64px}}
@media (max-width:920px){{.split{{grid-template-columns:minmax(0,1fr)}}}}
@media (min-width:921px){{.split>div:first-child{{position:sticky;top:24px;align-self:start}}}}
.lesson{{border-top:1px solid var(--line);padding:20px 0 24px}}
.lesson:first-child{{border-top:2px solid var(--ink)}}
.lesson p{{margin-top:8px;color:var(--text)}}
.lesson .src{{color:var(--muted)}}
.branches{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,290px),1fr));gap:32px;margin-top:40px}}
.branch{{border-left:1px solid var(--ink);padding-left:24px}}
.branch p{{margin-top:10px;color:var(--text)}}
.more{{display:inline-block;margin-top:14px;font-weight:600}}
.cols{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr));gap:0 56px;margin-top:36px}}
.item{{border-top:1px solid var(--line);padding:22px 0}}
.item p{{margin-top:8px;color:var(--text)}}
.item .src{{color:var(--muted)}}
.ticks{{list-style:none;padding:0;margin-top:20px}}
.ticks li{{position:relative;padding:12px 0 12px 26px;border-bottom:1px solid var(--line)}}
.ticks li::before{{content:"";position:absolute;left:2px;top:22px;width:10px;height:10px;background:var(--ink)}}
.dark{{background:var(--ink);color:#fff}}
.dark .intro{{color:var(--d-text)}}
.dark .src{{color:var(--d-muted)}}
.stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr));gap:32px;margin-top:48px}}
.stat{{border-top:1px solid #5B636D;padding-top:18px}}
.stat p{{margin-top:10px}}
.sec .stat{{border-top:2px solid var(--ink)}}
.steps{{list-style:none;padding:0;margin-top:48px;display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,230px),1fr));gap:40px 28px}}
.steps li{{position:relative;border-top:2px solid var(--ink);padding-top:24px}}
.steps li::before{{content:"";position:absolute;top:-8px;left:0;width:14px;height:14px;border-radius:50%;background:var(--ink)}}
.when{{font-size:14px;color:var(--muted)}}
.steps h3{{margin-top:6px}}
.steps li>p:last-child{{margin-top:8px;color:var(--text)}}
.plist{{margin-top:36px}}
.plist p{{padding:14px 0;border-bottom:1px solid var(--line)}}
.plist .ph{{padding-top:0;padding-bottom:10px;border-bottom:2px solid var(--ink);font-weight:700}}
.faq h3{{font-size:clamp(20px,1.7vw,22px)}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,290px),1fr));gap:36px 32px;margin-top:40px}}
.gcard{{border-top:2px solid var(--ink);padding-top:18px}}
.gcard h3{{margin-top:6px}}
.gcard h3 a{{text-decoration:none}}
.gcard h3 a:hover{{color:inherit;text-decoration:underline}}
.gcard>p:last-child{{margin-top:10px;color:var(--text)}}
.contact{{display:grid;grid-template-columns:minmax(0,.9fr) minmax(0,1.1fr);gap:48px;align-items:start}}
@media (max-width:920px){{.contact{{grid-template-columns:minmax(0,1fr)}}}}
.direct{{display:flex;flex-direction:column;gap:10px;margin-top:28px;font-size:17px}}
.direct a{{color:#fff}}
.direct a:hover{{color:var(--d-text)}}
.form{{position:relative;background:#fff;color:var(--ink);padding:clamp(22px,3vw,32px);border-radius:6px}}
.fields{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}}
.fields .full{{grid-column:1/-1}}
@media (max-width:560px){{.fields{{grid-template-columns:minmax(0,1fr)}}}}
label{{display:block;margin-bottom:6px;font-size:14px;font-weight:600}}
input{{width:100%;min-height:48px;padding:0 12px;border:1px solid #8A929C;border-radius:4px;background:#fff;color:var(--ink);font:inherit;font-size:16px}}
input:focus{{outline:2px solid var(--ink);outline-offset:1px;border-color:var(--ink)}}
input:disabled{{background:#F1F3F5}}
.hp{{position:absolute;left:-9999px;width:1px;height:1px;overflow:hidden}}
.consent{{margin-top:16px;font-size:13px;line-height:1.5;color:var(--muted)}}
.send{{width:100%;margin-top:18px}}
.status{{margin-top:12px;font-size:15px}}
.status:empty{{display:none}}
.status.err{{color:#B42318}}
.done{{display:none;margin-top:16px;padding:16px;border:1px solid var(--line);border-radius:4px;background:#F6F7F8}}
.done p{{margin-bottom:12px}}
.foot{{background:var(--ink);color:var(--d-muted);font-size:14px;border-top:1px solid var(--d-line)}}
.foot-in{{display:grid;grid-template-columns:minmax(0,1.3fr) repeat(3,minmax(0,1fr));gap:28px 40px;padding-top:44px;padding-bottom:28px}}
@media (max-width:1100px){{.foot-in{{grid-template-columns:repeat(2,minmax(0,1fr))}}}}
@media (max-width:820px){{.foot-in{{grid-template-columns:minmax(0,1fr)}}}}
.foot .logo{{display:inline-block}}
.foot .logo img{{height:48px}}
.foot p+p{{margin-top:10px}}
.fh{{color:#fff;font-weight:600;margin-bottom:10px}}
.foot ul{{list-style:none;padding:0;display:grid;gap:8px}}
.foot a{{color:#fff}}
.foot a:hover{{color:var(--d-text)}}
.foot-base{{padding-bottom:28px}}
.foot-base p{{border-top:1px solid var(--d-line);padding-top:18px}}
.e404{{padding-top:clamp(56px,9vw,120px);padding-bottom:clamp(56px,9vw,120px);max-width:880px}}
.e404 ul{{margin-top:28px;padding:0;list-style:none;display:grid;gap:10px;font-size:18px}}"""


# ---------------------------------------------------------------------------------------------------------
# Components
# ---------------------------------------------------------------------------------------------------------

def header(base: str, nav: list[tuple[str, str]], cta: tuple[str, str] = ("Bezpłatne zestawienie", "#kontakt")) -> str:
    links = "".join(f'<a class="opt" href="{h}">{t}</a>' for t, h in nav)
    return f"""<header class="top">
  <div class="wrap top-in">
    <a class="logo" href="{href(base)}">{logo_img(base)}</a>
    <nav class="nav" aria-label="Menu">
      {links}<a class="tel" href="tel:{PHONE_TEL}">{phone_html()}</a>
      <a class="btn" href="{cta[1]}">{cta[0]}</a>
    </nav>
  </div>
</header>"""


def crumbs(base: str, name: str) -> str:
    return f"""<nav class="wrap crumbs" aria-label="Okruszki">
  <ol><li><a href="{href(base)}">AWK Media</a></li><li aria-current="page">{nb(name)}</li></ol>
</nav>"""


FACTS = ("Start w ciągu dwóch tygodni", "Konto reklamowe zostaje Twoje", "Raport w każdy poniedziałek")


def hero(kicker: str, h1: str, lead: str, figure: str) -> str:
    facts = "".join(f"<span>{nb(f)}</span>" for f in FACTS)
    return f"""<section class="wrap hero" aria-labelledby="h-hero">
  <div>
    <p class="kicker">{nb(kicker)}</p>
    <h1 id="h-hero">{nb(h1)}</h1>
    <p class="lead">{nb(lead)}</p>
    <div class="cta-row">
      <a class="btn" href="#kontakt">Sprawdź reklamy konkurencji</a>
      <a class="call" href="tel:{PHONE_TEL}">albo zadzwoń: {phone_html()}</a>
    </div>
    <p class="facts">{facts}</p>
  </div>
  {figure}
</section>"""


def results_card(rows: list[dict], note: str) -> str:
    out = []
    for r in rows:
        bars = "".join(
            f'<div class="bar"><p class="bar-l"><span>{nb(label)}</span><b>{pct}%</b></p>'
            f'<div class="bar-t" aria-hidden="true"><i style="width:{pct}%"></i></div></div>'
            for label, pct in r.get("bars", [])
        )
        mark = " mark" if r.get("mark") else ""
        out.append(
            f'<div class="res"><p class="res-who">{nb(r["who"])}</p>'
            f'<p class="res-big"><span class="num{mark}">{nb(r["num"])}</span><span>{nb(r["label"])}</span></p>{bars}</div>'
        )
    return f"""<figure class="card">
    <figcaption class="card-cap"><span>Wyniki naszych kampanii</span><span>dane z Menedżera reklam Meta</span></figcaption>
    {''.join(out)}
    <p class="src">{nb(note)}</p>
  </figure>"""


RESULTS_NOTE = ("Odsetki liczone od wszystkich zgłoszeń z reklam. Źródło: Menedżer reklam Meta i arkusze zgłoszeń. "
                "Klienci zgodzili się na pokazanie wyników bez nazwy.")
TROJMIASTO = {
    "who": "Firma wykończeniowa, Trójmiasto",
    "num": "48 zł",
    "label": "średni koszt zgłoszenia",
    "bars": [("Budżet remontu: kilkadziesiąt tysięcy złotych i więcej", 37), ("Zgłoszenia zakończone wysłaną wyceną", 17)],
}
WARSZAWA = {"who": "Firma remontowa, Warszawa", "num": "29 zł", "label": "średni koszt zgłoszenia", "mark": True}


def form_card(questions: list[tuple], note: str,
              cap: tuple[str, str] = ("Przykładowy formularz w reklamie", "pytania ustalamy z Tobą")) -> str:
    qs = []
    for q in questions:
        if q[1] == "fill":
            qs.append(f'<div class="q"><p>{nb(q[0])}</p><p class="fill">{nb(q[2])}</p></div>')
        else:
            on = ' class="on"'
            chips = "".join(f'<span{on if i == q[3] else ""}>{nb(c)}</span>' for i, c in enumerate(q[2]))
            qs.append(f'<div class="q"><p>{nb(q[0])}</p><p class="chips">{chips}</p></div>')
    return f"""<figure class="card mock">
    <figcaption class="card-cap"><span>{nb(cap[0])}</span><span>{nb(cap[1])}</span></figcaption>
    {''.join(qs)}
    <p class="mock-note">{nb(note)}</p>
  </figure>"""


def section(sid: str, inner: str, cls: str = "sec") -> str:
    ident = f' id="{sid}"' if sid else ""
    return f'<section class="{cls}"{ident}>\n  <div class="wrap pad">\n{inner}\n  </div>\n</section>'


def lessons_section(sid: str, h2: str, intro: str, items: list[tuple]) -> str:
    rows = "".join(
        f'<article class="lesson"><h3>{nb(h)}</h3><p>{nb(p)}</p>{f"<p class=src>{nb(s)}</p>" if s else ""}</article>'
        for h, p, s in items
    )
    return section(sid, f"""    <div class="split">
      <div><h2>{nb(h2)}</h2><p class="intro">{nb(intro)}</p></div>
      <div>{rows}</div>
    </div>""")


def items_section(sid: str, h2: str, intro: str, items: list[tuple]) -> str:
    rows = "".join(
        f'<article class="item"><h3>{nb(h)}</h3><p>{nb(p)}</p>{f"<p class=src>{nb(s)}</p>" if s else ""}</article>'
        for h, p, s in items
    )
    return section(sid, f"""    <h2>{nb(h2)}</h2>
    <p class="intro">{nb(intro)}</p>
    <div class="cols">{rows}</div>""")


def ads_section(sid: str, h2: str, intro: str, ticks: list[str]) -> str:
    lis = "".join(f"<li>{nb(t)}</li>" for t in ticks)
    return section(sid, f"""    <div class="split">
      <div><h2>{nb(h2)}</h2><p class="intro">{nb(intro)}</p></div>
      <ul class="ticks">{lis}</ul>
    </div>""")


STEPS = [
    ("Na początek", "Krótka rozmowa",
     "Pytam, ile jest warte jedno zlecenie i ilu klientów możesz przyjąć. Jeśli reklamy nie mają u Ciebie sensu, powiem to wprost."),
    ("W ciągu dwóch tygodni", "Start kampanii",
     "Przygotowujemy reklamy, formularz, odpowiedź do klienta i powiadomienia. Ty nagrywasz krótkie wideo według scenariusza."),
    ("Każdego dnia", "Zapytania i telefony",
     "Ty oddzwaniasz, a my pilnujemy przypomnień, kolejnych prób kontaktu i wyników."),
    ("Co dwa tygodnie", "Poprawki i nowe reklamy",
     "Siadamy do raportu i ustalamy, co zmienić. Słabe reklamy wyłączamy, dochodzą nowe."),
]


def steps_section() -> str:
    lis = "".join(
        f'<li><p class="when">{nb(w)}</p><h3>{nb(h)}</h3><p>{nb(p)}</p></li>' for w, h, p in STEPS
    )
    return section("jak", f"""    <h2>Jak pracujemy</h2>
    <ol class="steps">{lis}</ol>""")


def faq_section(h2: str, faq: list[tuple[str, str]], base: str = "") -> str:
    rows = "".join(
        f'<article class="item faq"><h3>{nb(q)}</h3><p>{nb(rich(a, base))}</p></article>' for q, a in faq
    )
    return section("pytania", f"""    <h2>{nb(h2)}</h2>
    <div class="cols">{rows}</div>""")


def faq_ld(faq: list[tuple[str, str]]) -> list[dict]:
    return [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": plain(a)}} for q, a in faq]


CONSENT = ("Wystarczy telefon albo e-mail. Podając numer telefonu, zgadzasz się na kontakt telefoniczny, a&nbsp;podając "
           "e-mail na wiadomości e-mail od AWK Media w&nbsp;sprawie zestawienia i&nbsp;reklam dla Twojej firmy. "
           "Zgodę możesz wycofać w&nbsp;każdej chwili.")


def contact_section(source: str, placeholder: str) -> str:
    return f"""<section class="dark" id="kontakt" aria-labelledby="h-kontakt">
  <div class="wrap pad contact">
    <div>
      <h2 id="h-kontakt">Sprawdź, jak reklamuje się Twoja konkurencja</h2>
      <p class="intro">{nb("Zostaw kontakt, miasto i branżę. Przygotuję bezpłatne zestawienie: ile firm z Twojej branży reklamuje się teraz na Facebooku i Instagramie i co pokazują w reklamach.")}</p>
      <div class="direct">
        <a href="tel:{PHONE_TEL}">+48&nbsp;{phone_html()}</a>
        <a href="mailto:{EMAIL}">{EMAIL}</a>
        <a href="{CALENDLY}" target="_blank" rel="noopener">Wolisz od razu porozmawiać? Wybierz termin</a>
      </div>
    </div>
    <form class="form" id="lead-form" action="{LEAD_URL}" method="post" novalidate>
      <div class="fields">
        <div><label for="f-imie">Imię</label><input id="f-imie" name="imie" autocomplete="given-name" maxlength="60" required></div>
        <div><label for="f-klinika">Firma i&nbsp;branża (opcjonalnie)</label><input id="f-klinika" name="klinika" autocomplete="organization" maxlength="100" placeholder="{e(placeholder)}"></div>
        <div><label for="f-telefon">Telefon</label><input id="f-telefon" name="telefon" type="tel" inputmode="tel" autocomplete="tel" placeholder="600 100 200" maxlength="16"></div>
        <div><label for="f-email">E-mail</label><input id="f-email" name="email" type="email" inputmode="email" autocomplete="email" maxlength="120"></div>
        <div class="full"><label for="f-miasto">Miasto (do zestawienia)</label><input id="f-miasto" name="miasto" autocomplete="address-level2" maxlength="60"></div>
        <input type="hidden" name="oferta" value="reklamy">
        <input type="hidden" name="zrodlo" id="f-zrodlo" value="{source}">
        <div class="hp" aria-hidden="true"><label for="f-www">Strona</label><input id="f-www" name="www" tabindex="-1" autocomplete="off"></div>
      </div>
      <p class="consent">{CONSENT}</p>
      <button class="btn hi send" id="btn-send" type="submit">Zamów bezpłatne zestawienie</button>
      <p class="status" id="lead-status" role="status" aria-live="polite"></p>
      <div class="done" id="lead-done"><p id="lead-done-text"></p><a class="btn" id="lead-cal" href="{CALENDLY}" target="_blank" rel="noopener">Wybierz termin rozmowy</a></div>
    </form>
  </div>
</section>"""


def footer(base: str) -> str:
    inds = "".join(f'<li><a href="{href(base, p["slug"])}">{nb(p["card_link"])}</a></li>' for p in INDUSTRIES)
    guides = "".join(f'<li><a href="{href(base, "poradnik/" + g.slug)}">{nb(g.meta["crumb"])}</a></li>'
                     for g in guide().group("reklamy"))
    return f"""<footer class="foot">
  <div class="wrap foot-in">
    <div>
      <a class="logo" href="{href(base)}">{logo_img(base, white=True)}</a>
      <p style="margin-top:12px">{nb("Reklamy na Facebooku, Instagramie, w Google i TikToku dla firm usługowych. Pomagamy też ze stroną i treściami. Więcej telefonów od klientów, którzy chcą zacząć.")}</p>
      <p>{nb("Administratorem danych z formularza jest AWK Media Solutions. Dane służą tylko do kontaktu w sprawie, o którą pytasz, kanałem, który podasz. Żeby wycofać zgodę albo usunąć dane, napisz na")} {EMAIL}.</p>
      <p>{nb("Strona nie używa plików cookie ani narzędzi analitycznych.")}</p>
    </div>
    <div>
      <p class="fh">Branże</p>
      <ul>{inds}</ul>
    </div>
    <div>
      <p class="fh"><a href="{href(base, "poradnik")}">Poradnik</a></p>
      <ul>{guides}</ul>
    </div>
    <div>
      <p class="fh">Kontakt</p>
      <ul>
        <li><a href="tel:{PHONE_TEL}">+48&nbsp;{phone_html()}</a></li>
        <li><a href="mailto:{EMAIL}">{EMAIL}</a></li>
        <li><a href="{CALENDLY}" target="_blank" rel="noopener">Umów rozmowę</a></li>
      </ul>
    </div>
  </div>
  <div class="wrap foot-base"><p>AWK Media Solutions · awkmedia.com</p></div>
</footer>"""


def script(source: str) -> str:
    return """<script>
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var LEAD_URL = '%s';
  var raw = (new URLSearchParams(location.search).get('z') || '').toLowerCase();
  var SOURCE = /^[a-z0-9_-]{1,24}$/.test(raw) ? raw : '%s';
  $('f-zrodlo').value = SOURCE;
  $('lead-form').addEventListener('submit', function (event) {
    event.preventDefault();
    var status = $('lead-status');
    if (!$('f-imie').value.trim()) {
      status.className = 'status err';
      status.textContent = 'Podaj proszę imię.';
      $('f-imie').focus();
      return;
    }
    if (!$('f-telefon').value.trim() && !$('f-email').value.trim()) {
      status.className = 'status err';
      status.textContent = 'Podaj proszę numer telefonu albo e-mail, żebym mógł się odezwać.';
      $('f-telefon').focus();
      return;
    }
    var data = new URLSearchParams(new FormData(event.target));
    data.set('zrodlo', SOURCE);
    $('btn-send').disabled = true;
    status.className = 'status';
    status.textContent = 'Wysyłam…';
    fetch(LEAD_URL, { method: 'POST', body: data }).then(function (r) { return r.json(); }).then(function (res) {
      if (res.ok) {
        status.textContent = '';
        $('lead-done-text').textContent = res.message;
        if (res.calendly) $('lead-cal').setAttribute('href', res.calendly);
        $('lead-done').style.display = 'block';
        event.target.querySelectorAll('input').forEach(function (input) { input.disabled = true; });
        $('btn-send').style.display = 'none';
      } else {
        status.className = 'status err';
        status.textContent = res.message || 'Nie udało się wysłać formularza.';
        $('btn-send').disabled = false;
      }
    }).catch(function () {
      status.className = 'status err';
      status.textContent = 'Nie udało się połączyć. Spróbuj proszę za chwilę.';
      $('btn-send').disabled = false;
    });
  });
})();
</script>""" % (LEAD_URL, source)


# ---------------------------------------------------------------------------------------------------------
# Structured data
# ---------------------------------------------------------------------------------------------------------

ORG = {
    "@type": "Organization",
    "@id": f"{SITE}/#organization",
    "name": "AWK Media Solutions",
    "alternateName": "AWK Media",
    "url": f"{SITE}/",
    "logo": {"@type": "ImageObject", "@id": f"{SITE}/#logo", "url": f"{SITE}/logo.png", "contentUrl": f"{SITE}/logo.png",
             "width": 512, "height": 512, "caption": "AWK Media"},
    "image": {"@id": f"{SITE}/#logo"},
    "description": ("AWK Media Solutions to agencja reklamowa dla lokalnych firm usługowych z dużymi zleceniami: studiów "
                    "detailingu i oklejania aut, stolarzy i firm z meblami na wymiar oraz firm remontowych. Prowadzi reklamy "
                    "na Facebooku, Instagramie, w Google i TikToku i pomaga ze stroną i treściami. Każde zapytanie z reklamy "
                    "dostaje odpowiedź w kilka minut, a właściciel co tydzień raport z kosztem klienta."),
    "email": EMAIL,
    "telephone": PHONE_TEL,
    "areaServed": {"@type": "Country", "name": "Polska"},
    "contactPoint": {"@type": "ContactPoint", "contactType": "sales", "telephone": PHONE_TEL, "email": EMAIL,
                     "areaServed": "PL", "availableLanguage": "pl"},
    "knowsAbout": ["reklamy na Facebooku", "reklamy na Instagramie", "reklamy w Google", "reklamy na TikToku",
                   "Meta Ads", "Google Ads", "TikTok Ads", "kampanie leadowe",
                   "reklama studia detailingowego", "reklama mebli na wymiar", "reklama firmy remontowej",
                   "obsługa zapytań z reklam", "Biblioteka reklam Meta"],
}
WEBSITE = {"@type": "WebSite", "@id": f"{SITE}/#website", "url": f"{SITE}/", "name": "AWK Media",
           "alternateName": ["AWK Media Solutions", "awkmedia.com"], "inLanguage": "pl-PL",
           "publisher": {"@id": f"{SITE}/#organization"}}


def webpage_ld(url: str, title: str, description: str, image: str, modified: str, faq: list, about: str,
               breadcrumb: bool) -> dict:
    page = {
        "@type": ["WebPage", "FAQPage"],
        "@id": f"{url}#webpage",
        "url": url,
        "name": title,
        "description": description,
        "inLanguage": "pl-PL",
        "isPartOf": {"@id": f"{SITE}/#website"},
        "about": {"@id": about},
        "publisher": {"@id": f"{SITE}/#organization"},
        "primaryImageOfPage": {"@type": "ImageObject", "url": f"{SITE}/{image}", "width": 1200, "height": 630},
        "dateModified": modified,
        "mainEntity": faq_ld(faq),
    }
    if breadcrumb:
        page["breadcrumb"] = {"@id": f"{url}#breadcrumb"}
    return page


# ---------------------------------------------------------------------------------------------------------
# Document
# ---------------------------------------------------------------------------------------------------------

def document(*, base: str, path: str, title: str, description: str, og_description: str, og_image: str, og_alt: str,
             graph: list | None, body: str, robots: str = "index, follow, max-image-preview:large, max-snippet:-1",
             og_type: str = "website", extra_head: str = "", extra_css: str = "") -> str:
    url = f"{SITE}{path}"
    meta_canonical = f'<link rel="canonical" href="{url}">\n' if graph is not None else ""
    og = "" if graph is None else f"""<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="AWK Media">
<meta property="og:locale" content="pl_PL">
<meta property="og:url" content="{url}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(og_description)}">
<meta property="og:image" content="{SITE}/{og_image}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{e(og_alt)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{e(title)}">
<meta name="twitter:description" content="{e(og_description)}">
<meta name="twitter:image" content="{SITE}/{og_image}">
{extra_head}<script type="application/ld+json">
{ld({"@context": "https://schema.org", "@graph": graph})}
</script>
"""
    return f"""<!doctype html>
<html lang="pl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
{PREVIEW_META if PREVIEW else ""}<meta name="description" content="{e(description)}">
<meta name="robots" content="{robots}">
<meta name="theme-color" content="#FFFFFF">
{meta_canonical}<link rel="icon" href="{base}favicon.svg" type="image/svg+xml">
<link rel="icon" href="{base}favicon-96.png" sizes="96x96" type="image/png">
<link rel="apple-touch-icon" href="{base}apple-touch-icon.png">
<link rel="preload" href="{base}fonts/newsreader-pl.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="{base}fonts/inter-pl.woff2" as="font" type="font/woff2" crossorigin>
{og}<style>
{css(base)}{extra_css}
</style>
</head>
<body>
<a class="skip" href="#tresc">Przejdź do treści</a>
{body}
</body>
</html>
"""


# ---------------------------------------------------------------------------------------------------------
# Home page
# ---------------------------------------------------------------------------------------------------------

HOME_FAQ = [
    ("Dla jakich firm prowadzicie reklamy?",
     "Dla lokalnych firm usługowych z dużymi zleceniami: studiów detailingu, oklejania aut i folii PPF, stolarzy i firm z meblami na wymiar oraz ekip remontowych i wykończeniowych. Przy takich zleceniach liczy się każdy klient, który zadzwoni, a nie liczba kliknięć."),
    ("Gdzie prowadzicie reklamy?",
     "Na Facebooku, Instagramie, w Google i na TikToku. Reklamy płatne to nasza główna praca, ale pomagamy też z resztą: stroną, treściami i obsługą zapytań. Wyniki na tej stronie pochodzą z kampanii na Facebooku i Instagramie."),
    ("Ile kosztuje reklama na Facebooku?",
     f"W naszych kampaniach średni koszt jednego zgłoszenia wynosił od 29 do 48 zł. Budżet na reklamy jest osobno od wynagrodzenia za prowadzenie i w całości trafia do Meta. Jego wysokość ustalamy na rozmowie, zależnie od miasta, branży i tego, ilu klientów możesz przyjąć. Od czego zależy koszt reklamy, piszemy w poradniku [[Ile kosztuje reklama na Facebooku|{GUIDE_COST}]]."),
    ("Ile kosztuje prowadzenie reklam?",
     "Cenę podaję na rozmowie, kiedy wiem, ile jest warte jedno zlecenie i ilu klientów możesz przyjąć. Wtedy od razu widać, czy reklamy w ogóle mają u Ciebie sens."),
    ("Co muszę robić po swojej stronie?",
     "Oddzwaniać do klientów: w godzinach pracy od razu, poza nimi następnego dnia rano. My przypominamy i mierzymy, ale nie zadzwonimy za Ciebie. Na start potrzebujemy też zdjęć realizacji i krótkiego wideo nagranego telefonem, do którego dajemy scenariusz."),
    ("Kiedy zobaczę pierwsze zapytania?",
     "Kampania startuje w ciągu dwóch tygodni od podpisania umowy i otrzymania materiałów. Każde zapytanie widzisz na telefonie kilka minut po zgłoszeniu, a po kilku tygodniach wiemy, ile w Twojej branży kosztuje umówiona wizyta."),
    ("Co to jest bezpłatne zestawienie reklam konkurencji?",
     f"Sprawdzamy w publicznej [[Bibliotece reklam Meta|{AD_LIBRARY}]], ile firm z Twojej branży reklamuje się teraz w Twoim mieście, co pokazują w reklamach i od kiedy je prowadzą. Wysyłamy to mailem, bez zobowiązań. Jak sprawdzić to samodzielnie, opisujemy w poradniku [[Biblioteka reklam Facebooka|{GUIDE_ADLIB}]]."),
]

HOME_BENEFITS = [
    ("Telefony od ludzi, którzy chcą zacząć",
     "Formularz pyta o usługę, termin i budżet, zanim klient trafi do Ciebie. Nie tracisz czasu na ciekawskich.", None),
    ("Żadne zapytanie nie czeka do rana",
     "Klient od razu dostaje SMS-a albo maila z informacją, kiedy zadzwonisz. Ty dostajesz powiadomienie z jego numerem do kliknięcia, także wieczorem i w weekend.", None),
    ("Nieodebrani nie przepadają",
     "Gdy klient nie odbierze, przypominamy Ci o kolejnych próbach, a klient dostaje SMS-a z pytaniem o dogodną porę. 93% klientów, którzy w końcu kupili, złapano najpóźniej przy szóstej próbie kontaktu.",
     SRC_VELOCIFY),
    ("Żadna wycena nie zostaje bez odpowiedzi",
     "Przypominamy Ci o wysłanych wycenach, a po zakończonym zleceniu klient dostaje prośbę o opinię w Google. Opinie o lokalnych firmach sprawdza tam 71% klientów.",
     SRC_BRIGHTLOCAL),
    ("Stały dopływ zapytań",
     "Co dwa tygodnie dochodzą nowe reklamy, więc kampania się nie wypala. Zdjęcia realizacji i krótkie wideo nagrasz telefonem według naszego scenariusza.", None),
    ("Wiesz, ile kosztuje zlecenie",
     "W każdy poniedziałek dostajesz raport: koszt zapytania, umówionej wizyty i zlecenia, osobno dla każdej reklamy. Słabe reklamy wyłączamy, dobre rozwijamy.", None),
]

LESSON_PRICE = ("Cennik w reklamie przyciąga konkretnych klientów",
                "W Warszawie reklama z cennikiem dała 60% wszystkich zgłoszeń, po 24,64 zł za zgłoszenie. Dlatego w nowych kampaniach od początku sprawdzamy wersję z cenami.",
                "Źródło: Menedżer reklam Meta")
LESSON_FORM = ("Formularz bez opcji „jeszcze się rozglądam”",
               "Gdy formularz dawał taką odpowiedź do wyboru, zaznaczało ją 23% osób. Dziś pytamy o usługę i termin, więc dzwonisz do ludzi, którzy chcą zacząć.",
               "Źródło: formularz z kampanii dla firmy remontowej z Warszawy")
LESSON_CHEAP = ("Tanie zgłoszenia to jeszcze nie zlecenia",
                "W tej samej kampanii za mało zgłoszeń kończyło się oględzinami, bo oddzwanianie trwało za długo. Dlatego dziś każde zapytanie dostaje odpowiedź w kilka minut, a raport pokazuje koszt umówionej wizyty, a nie tylko zgłoszenia.",
                None)


def home() -> str:
    base = ""
    title = "Reklamy na Facebooku, Instagramie, w Google i TikToku · AWK Media"
    description = ("Reklamy na Facebooku, Instagramie, w Google i TikToku dla firm usługowych: więcej telefonów od klientów gotowych zacząć "
                   "i odpowiedź na zapytanie w kilka minut.")
    og_description = "Więcej telefonów od klientów, którzy chcą zacząć. Sprawdź bezpłatnie, jak reklamuje się Twoja konkurencja."
    branches = "".join(
        f'<article class="branch"><h3>{nb(p["card_h3"])}</h3><p>{nb(p["card_p"])}</p>'
        f'<a class="more" href="{href(base, p["slug"])}">{nb(p["card_link"])} →</a></article>'
        for p in INDUSTRIES
    )
    stats = "".join(
        f'<div class="stat"><p class="num">{nb(n)}</p><p>{nb(t)}</p><p class="src">{nb(s)}</p></div>'
        for n, t, s in [
            ("60,3%", "dorosłych w Polsce korzysta z Facebooka. Twoi klienci już tam są.", SRC_DATAREPORTAL),
            ("39,5%", "dorosłych w Polsce korzysta z Instagrama. To dobre miejsce na zdjęcia Twoich realizacji.", SRC_DATAREPORTAL),
            ("97%", "klientów czyta opinie o lokalnych firmach. Reklama przyprowadza, opinie przekonują.", SRC_BRIGHTLOCAL),
        ]
    )
    promises = f"""    <h2>Co obiecujemy, a&nbsp;czego nie</h2>
    <div class="cols plist">
      <div>
        <p class="ph">Obiecujemy</p>
        <p>{nb("Start kampanii w ciągu dwóch tygodni od podpisania umowy i otrzymania materiałów.")}</p>
        <p>{nb("Odpowiedź do każdego klienta z reklamy w kilka minut i powiadomienie do Ciebie.")}</p>
        <p>{nb("Wstrzymanie reklam, gdy przez tydzień mniej niż połowa zapytań dostaje telefon na czas, żeby budżet nie szedł na zgłoszenia bez odpowiedzi.")}</p>
        <p>{nb("Konto reklamowe, zapytania i dane klientów zostają Twoje (umowa powierzenia, RODO).")}</p>
      </div>
      <div>
        <p class="ph">Nie obiecujemy</p>
        <p>{nb("Zleceń. Rozmowa, wycena i sprzedaż zostają po Twojej stronie, a raport pokazuje, na którym etapie uciekają klienci.")}</p>
        <p>{nb("Wyników bez oddzwaniania. Reklama przyprowadzi klienta, ale nie zadzwoni za Ciebie.")}</p>
      </div>
    </div>"""
    body = "\n".join([
        header(base, [("Wyniki", "#wyniki"), ("Branże", "#branze"), ("Co zyskujesz", "#co-zyskujesz"),
                      ("Jak pracujemy", "#jak"), ("Pytania", "#pytania")]),
        '<main id="tresc">',
        hero("Dla studiów detailingu, stolarzy i firm remontowych",
             "Reklamy na Facebooku, Instagramie, w Google i TikToku",
             "Więcej telefonów od klientów, którzy chcą zacząć, a nie tylko pytają o cenę. Każde zapytanie z reklamy dostaje odpowiedź w kilka minut, a Ty co tydzień wiesz, ile kosztuje Cię klient.",
             results_card([TROJMIASTO, WARSZAWA], RESULTS_NOTE)),
        lessons_section("wyniki", "Czego nauczyły nas nasze kampanie",
                        "Z każdej kampanii bierzemy to, co działa, i stosujemy u kolejnych klientów od pierwszego dnia.",
                        [LESSON_PRICE, LESSON_FORM, LESSON_CHEAP]),
        section("branze", f"""    <h2>Dla firm z dużymi zleceniami</h2>
    <p class="intro">{nb("Reklamy mają największy sens tam, gdzie jedno zlecenie jest warte dużo, a klient porównuje kilka firm, zanim wybierze.")}</p>
    <div class="branches">{branches}</div>"""),
        section("", f"""    <h2>Reklama to połowa pracy. Druga połowa to telefon.</h2>
    <p class="intro">{nb("Klient z reklamy zwykle pyta kilka firm i często wybiera tę, która odezwie się pierwsza. Dlatego pilnujemy też tego, co dzieje się po zgłoszeniu.")}</p>
    <div class="stats">{stats}</div>""", cls="dark"),
        items_section("co-zyskujesz", "Co zyskujesz",
                      "Nie kończymy na kliknięciu. Pilnujemy całej drogi klienta, od reklamy do umówionej wizyty.",
                      HOME_BENEFITS),
        steps_section(),
        section("obietnice", promises),
        guide().teaser(base, ["ile-kosztuje-reklama-na-facebooku", "jak-reklamuja-sie-studia-detailingowe",
                              "skad-brac-zlecenia-remontowe"],
                       "Poradnik o reklamach na Facebooku",
                       "Zanim zdecydujesz, sprawdź, ile kosztuje reklama, jak ją ustawić i co zrobić, żeby zgłoszenia kończyły się zleceniem."),
        faq_section("Najczęstsze pytania o reklamy", HOME_FAQ),
        contact_section("strona-glowna", "np. Studio Folia, oklejanie aut"),
        "</main>",
        footer(base),
        script("strona-glowna"),
    ])
    service = {
        "@type": "Service",
        "@id": f"{SITE}/#service",
        "name": "Reklamy na Facebooku, Instagramie, w Google i TikToku dla firm usługowych",
        "serviceType": "Reklama płatna w internecie",
        "description": ("Reklamy na Facebooku, Instagramie, w Google i TikToku z obsługą zapytań: formularz pyta o usługę, "
                        "termin i budżet, klient dostaje odpowiedź w kilka minut, właściciel powiadomienie, a w każdy "
                        "poniedziałek raport z kosztem zapytania, umówionej wizyty i zlecenia."),
        "provider": {"@id": f"{SITE}/#organization"},
        "areaServed": {"@type": "Country", "name": "Polska"},
        "audience": {"@type": "BusinessAudience",
                     "audienceType": "Lokalne firmy usługowe z dużymi zleceniami: studia detailingu i oklejania aut, meble na wymiar, remonty i wykończenia"},
        "availableChannel": {"@type": "ServiceChannel", "serviceUrl": f"{SITE}/#kontakt",
                             "servicePhone": {"@type": "ContactPoint", "telephone": PHONE_TEL}},
        "hasOfferCatalog": {
            "@type": "OfferCatalog",
            "name": "Co zyskujesz",
            "itemListElement": [
                {"@type": "Offer", "itemOffered": {"@type": "Service", "name": h, "description": without_stats(p)}}
                for h, p, _ in HOME_BENEFITS
            ],
        },
    }
    graph = [ORG, WEBSITE, service,
             webpage_ld(f"{SITE}/", title, description, "og-strona.jpg", MODIFIED[""], HOME_FAQ, f"{SITE}/#service", False)]
    return document(base=base, path="/", title=title, description=description, og_description=og_description,
                    og_image="og-strona.jpg",
                    og_alt="Reklamy na Facebooku, Instagramie, w Google i TikToku dla firm usługowych. AWK Media, awkmedia.com",
                    graph=graph, body=body)


# ---------------------------------------------------------------------------------------------------------
# Industry pages
# ---------------------------------------------------------------------------------------------------------

METHOD_NOTE = ("Wyniki, które możemy dziś pokazać, pochodzą z branży remontowej. Metoda jest ta sama: reklama z realizacjami, "
               "formularz z pytaniami o usługę i termin, odpowiedź w kilka minut i raport z kosztem klienta.")


def proof_section(base: str) -> str:
    rows = "".join(
        f'<div class="stat"><p class="num">{nb(r["num"])}</p><p>{nb(r["label"])}</p><p class="src">{nb(r["who"])}</p></div>'
        for r in (TROJMIASTO, WARSZAWA)
    )
    return section("wyniki", f"""    <div class="split">
      <div><h2>Jakie mamy wyniki</h2><p class="intro">{nb(METHOD_NOTE)}</p>
      <a class="more" href="{href(base, "reklama-firmy-remontowej")}">{nb("Zobacz wyniki z remontów")} →</a></div>
      <div class="stats" style="margin-top:0">{rows}</div>
    </div>
    <p class="src">{nb("Źródło: Menedżer reklam Meta. Klienci zgodzili się na pokazanie wyników bez nazwy.")}</p>""")


def industry_page(spec: dict, cfg: dict) -> str:
    base = "../"
    slug = spec["slug"]
    url = f"{SITE}/{slug}/"
    nav = [("Co zyskujesz", "#co-zyskujesz"), ("Reklamy", "#reklamy"), ("Jak pracujemy", "#jak"), ("Pytania", "#pytania")]
    parts = [
        header(base, nav),
        '<main id="tresc">',
        crumbs(base, spec["crumb"]),
        hero(cfg["kicker"], cfg["h1"], cfg["lead"], cfg["figure"]),
        items_section("co-zyskujesz", cfg["benefits_h2"], cfg["benefits_intro"], cfg["benefits"]),
        ads_section("reklamy", cfg["ads_h2"], cfg["ads_intro"], cfg["ads"]),
    ]
    if cfg.get("lessons"):
        parts.append(lessons_section("wyniki", "Czego nauczyły nas kampanie dla firm remontowych",
                                     "Te wnioski stosujemy od pierwszego dnia w każdej nowej kampanii.", cfg["lessons"]))
    else:
        parts.append(proof_section(base))
    parts += [
        steps_section(),
        faq_section(cfg["faq_h2"], cfg["faq"], base),
        guide().teaser(base, cfg["guides"], "Z poradnika", "Przeczytaj, zanim wydasz pierwsze pieniądze na reklamę."),
        contact_section(spec["source"], cfg["placeholder"]),
        "</main>",
        footer(base),
        script(spec["source"]),
    ]
    service = {
        "@type": "Service",
        "@id": f"{url}#service",
        "name": cfg["h1"],
        "serviceType": "Reklama na Facebooku i Instagramie",
        "description": cfg["service_description"],
        "provider": {"@id": f"{SITE}/#organization"},
        "areaServed": {"@type": "Country", "name": "Polska"},
        "audience": {"@type": "BusinessAudience", "audienceType": cfg["audience"]},
        "availableChannel": {"@type": "ServiceChannel", "serviceUrl": f"{url}#kontakt",
                             "servicePhone": {"@type": "ContactPoint", "telephone": PHONE_TEL}},
    }
    breadcrumb = {
        "@type": "BreadcrumbList",
        "@id": f"{url}#breadcrumb",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "AWK Media", "item": f"{SITE}/"},
            {"@type": "ListItem", "position": 2, "name": spec["crumb"], "item": url},
        ],
    }
    graph = [ORG, WEBSITE, service,
             webpage_ld(url, cfg["title"], cfg["description"], cfg["og_image"], MODIFIED[slug], cfg["faq"], f"{url}#service", True),
             breadcrumb]
    return document(base=base, path=f"/{slug}/", title=cfg["title"], description=cfg["description"],
                    og_description=cfg["og_description"], og_image=cfg["og_image"], og_alt=cfg["og_alt"],
                    graph=graph, body="\n".join(parts))


SENT_NOTE = "Po wysłaniu klient od razu dostaje SMS-a, a Ty <b>powiadomienie z jego numerem</b>."
DETAILING_FORM = [
    ("Jakie masz auto?", "fill", "marka i model"),
    ("Co chcesz zrobić?", "chips", ["folia PPF", "zmiana koloru", "powłoka ceramiczna", "korekta lakieru", "detailing wnętrza"], 0),
    ("Kiedy chcesz zacząć?", "chips", ["w tym tygodniu", "w tym miesiącu", "w przyszłym miesiącu"], 1),
    ("Telefon", "fill", "numer do kontaktu"),
]
MEBLE_FORM = [
    ("Co chcesz zabudować?", "chips", ["kuchnia", "szafa lub garderoba", "łazienka", "inna zabudowa"], 1),
    ("Na kiedy?", "chips", ["jak najszybciej", "w ciągu miesiąca", "za kilka miesięcy"], 1),
    ("Masz wymiary albo projekt?", "chips", ["mam projekt", "mam wymiary", "potrzebny pomiar"], 2),
    ("Miasto", "fill", "gdzie ma stanąć zabudowa"),
]

DETAILING = {
    "title": "Reklama studia detailingowego na Facebooku · AWK Media",
    "description": ("Reklama studia detailingowego i oklejania aut na Facebooku i Instagramie: zapytania od kierowców, "
                    "którzy chcą umówić termin, i odpowiedź w kilka minut."),
    "og_description": "Zapytania o folie, oklejanie i powłoki od kierowców, którzy chcą umówić termin.",
    "og_image": "og-detailing.jpg",
    "og_alt": "Reklama dla studia detailingowego, oklejania aut i folii PPF. AWK Media, awkmedia.com",
    "kicker": "Detailing · oklejanie aut · folie PPF · powłoki ceramiczne",
    "h1": "Reklama dla studia detailingowego, oklejania aut i folii PPF",
    "lead": "Więcej zapytań o folie, oklejanie i powłoki od kierowców, którzy chcą umówić termin. Reklama pokazuje Twoje realizacje, formularz pyta o auto i usługę, a każde zgłoszenie dostaje odpowiedź w kilka minut.",
    "figure": form_card(DETAILING_FORM, SENT_NOTE),
    "benefits_h2": "Co zyskuje Twoje studio",
    "benefits_intro": "Mniej telefonów z pytaniem „ile za całość?”, więcej rozmów o konkretnym aucie i terminie.",
    "benefits": [
        ("Zapytania o konkretne usługi",
         "Klient zaznacza w formularzu, czy chodzi o folię PPF, zmianę koloru, powłokę ceramiczną czy detailing wnętrza. Wiesz, o czym rozmawiać, zanim oddzwonisz.", None),
        ("Klienci, którzy znają widełki cen",
         "Gdy reklama pokazuje orientacyjne ceny, zgłaszają się kierowcy, którzy wiedzą, ile to kosztuje, i nadal chcą termin.", None),
        ("Odpowiedź, zanim klient napisze do konkurencji",
         "Kierowca od razu dostaje SMS-a z informacją, kiedy zadzwonisz, a Ty powiadomienie z jego numerem, także wieczorem i w weekend.", None),
        ("Reklamy wtedy, gdy masz wolne terminy",
         "Budżet zmieniamy razem z Twoim grafikiem: więcej przed sezonem i w wolnych tygodniach, mniej, gdy terminy są zajęte.", None),
        ("Opinie, które sprzedają kolejne auta",
         "Po odbiorze auta klient dostaje prośbę o opinię w Google. Opinie o lokalnych firmach czyta 97% klientów.", SRC_BRIGHTLOCAL),
        ("Wiesz, ile kosztuje klient",
         "W każdy poniedziałek widzisz koszt zapytania, umówionej wizyty i zlecenia, osobno dla każdej reklamy.", None),
    ],
    "ads_h2": "Co pokazujemy w reklamach studia",
    "ads_intro": "Reklamy powstają z materiałów z Twojego studia. Prawdziwe auta i prawdziwe efekty budzą zaufanie, którego nie da zdjęcie z banku zdjęć.",
    "ads": [
        "Auto przed i po: matowy lakier przed korektą i głęboki połysk po niej",
        "Zbliżenia na krawędzie folii PPF i na krople wody spływające z powłoki ceramicznej",
        "Krótkie wideo z odbioru auta, nagrane telefonem według naszego scenariusza",
        "Orientacyjne ceny najczęstszych usług, żeby dzwonili ludzie gotowi na termin",
        "Opinie Twoich klientów z Google",
    ],
    "faq_h2": "Pytania o reklamę studia detailingowego",
    "faq": [
        ("Czy reklama na Facebooku sprawdza się w detailingu?",
         "Sprawdza się tam, gdzie reklama pokazuje prawdziwe realizacje, a studio szybko oddzwania. Facebook i Instagram docierają do kierowców z Twojej okolicy, także tych, którzy jeszcze nie szukają studia w Google. Z Facebooka korzysta 60,3% dorosłych w Polsce (DataReportal, Digital 2026: Poland)."),
        ("Jakie zdjęcia i filmy są potrzebne do reklamy studia?",
         "Zdjęcia realizacji z Twojego studia: auto przed i po, zbliżenia detali i krótkie wideo z odbioru auta. Scenariusz wideo dajemy my, nagrasz je telefonem."),
        ("Czy pokazywać ceny w reklamie studia detailingowego?",
         "Warto to sprawdzić. W naszej kampanii dla firmy remontowej reklama z cennikiem dała 60% wszystkich zgłoszeń, po 24,64 zł za zgłoszenie. W studiu wystarczą ceny orientacyjne najczęstszych usług."),
        ("Ile kosztuje reklama studia detailingowego?",
         f"Budżet na reklamy ustalamy na rozmowie, zależnie od miasta i tego, ile aut możesz przyjąć. W naszych kampaniach dla firm remontowych średni koszt zgłoszenia wynosił od 29 do 48 zł. Cenę prowadzenia podaję na rozmowie. Od czego zależy koszt reklamy, piszemy w poradniku [[Ile kosztuje reklama na Facebooku|{GUIDE_COST}]]."),
    ],
    "placeholder": "np. Studio Folia, oklejanie aut",
    "guides": ["jak-reklamuja-sie-studia-detailingowe", "ile-kosztuje-reklama-na-facebooku", "formularz-kontaktowy-na-facebooku"],
    "service_description": ("Reklamy na Facebooku i Instagramie dla studiów detailingu, oklejania aut, folii PPF i powłok "
                            "ceramicznych: reklamy z realizacjami, formularz z pytaniami o auto, usługę i termin, odpowiedź do "
                            "klienta w kilka minut i raport z kosztem klienta w każdy poniedziałek."),
    "audience": "Studia detailingu, oklejania aut, folii PPF i powłok ceramicznych",
}

MEBLE = {
    "title": "Reklama mebli na wymiar i dla stolarzy · AWK Media",
    "description": ("Reklama mebli na wymiar i dla stolarzy na Facebooku i Instagramie: zapytania o kuchnie, szafy "
                    "i zabudowy od klientów z konkretnym projektem."),
    "og_description": "Zapytania o kuchnie, szafy i zabudowy od klientów, którzy wiedzą, co chcą zabudować.",
    "og_image": "og-meble.jpg",
    "og_alt": "Reklama mebli na wymiar i dla stolarzy. AWK Media, awkmedia.com",
    "kicker": "Kuchnie · szafy i garderoby · zabudowy na wymiar",
    "h1": "Reklama mebli na wymiar i dla stolarzy",
    "lead": "Więcej zapytań o kuchnie, szafy i zabudowy od klientów, którzy wiedzą, co chcą zabudować i na kiedy. Reklama pokazuje Twoje realizacje, a każde zgłoszenie dostaje odpowiedź w kilka minut.",
    "figure": form_card(MEBLE_FORM, SENT_NOTE),
    "benefits_h2": "Co zyskuje Twoja stolarnia",
    "benefits_intro": "Mniej zapytań „ile kosztuje kuchnia?”, więcej rozmów o konkretnej zabudowie i terminie pomiaru.",
    "benefits": [
        ("Zapytania z konkretnym projektem",
         "Klient zaznacza w formularzu, co chce zabudować, na kiedy i czy ma wymiary. Oddzwaniasz z wiedzą, czy to kuchnia, garderoba czy łazienka.", None),
        ("Pomiar umówiony, zanim klient pójdzie dalej",
         "Szybka odpowiedź i kolejne próby kontaktu pomagają umówić pomiar, zanim klient zapyta następną stolarnię.", None),
        ("Realizacje, które sprzedają",
         "W reklamach pokazujemy Twoje kuchnie i szafy z bliska: fronty, okucia, wnętrza szuflad. Krótkie wideo nagrasz telefonem według naszego scenariusza.", None),
        ("Wyceny nie giną w skrzynce",
         "Przypominamy Ci o wysłanych wycenach, więc żadna nie zostaje bez odpowiedzi. Po montażu klient dostaje prośbę o opinię w Google.", None),
        ("Zapytania wtedy, gdy masz wolne moce",
         "Budżet zmieniamy razem z Twoją produkcją: więcej, gdy zwalnia się warsztat, mniej, gdy terminy są zajęte.", None),
        ("Wiesz, ile kosztuje zlecenie",
         "W każdy poniedziałek widzisz koszt zapytania, umówionego pomiaru i zlecenia, osobno dla każdej reklamy.", None),
    ],
    "ads_h2": "Co pokazujemy w reklamach mebli",
    "ads_intro": "Reklamy powstają z Twoich realizacji. Klient chce zobaczyć jakość wykonania z bliska, zanim zaprosi kogoś do domu.",
    "ads": [
        "Kuchnie i szafy z bliska: fronty, okucia, wnętrza szuflad i oświetlenie",
        "Projekt i gotowa zabudowa obok siebie",
        "Krótkie wideo z montażu albo odbioru, nagrane telefonem według naszego scenariusza",
        "Orientacyjne ceny, np. za metr zabudowy, żeby dzwonili ludzie gotowi na pomiar",
        "Opinie Twoich klientów z Google",
    ],
    "faq_h2": "Pytania o reklamę mebli na wymiar",
    "faq": [
        ("Czy reklama na Facebooku działa w branży meblarskiej?",
         "Działa tam, gdzie reklama pokazuje prawdziwe realizacje, a stolarnia szybko oddzwania. Facebook i Instagram docierają do ludzi z Twojej okolicy, którzy urządzają mieszkanie, zanim zaczną porównywać oferty. Z Instagrama korzysta 39,5% dorosłych w Polsce (DataReportal, Digital 2026: Poland)."),
        ("Jak reklamować meble na wymiar?",
         "Pokazuj realizacje z bliska, mów, dla kogo jest Twoja oferta, i pytaj w formularzu o rodzaj zabudowy, termin i miasto. Takie pytania odsiewają osoby, które tylko oglądają, a Ty dzwonisz do ludzi z konkretnym projektem."),
        ("Ile kosztuje reklama stolarza na Facebooku?",
         f"Budżet na reklamy ustalamy na rozmowie, zależnie od miasta i tego, ile zleceń możesz przyjąć. W naszych kampaniach dla firm remontowych średni koszt zgłoszenia wynosił od 29 do 48 zł. Cenę prowadzenia podaję na rozmowie. Od czego zależy koszt reklamy, piszemy w poradniku [[Ile kosztuje reklama na Facebooku|{GUIDE_COST}]]."),
        ("Jakie materiały są potrzebne do reklamy?",
         "Zdjęcia Twoich realizacji, najlepiej z bliska i w dobrym świetle, oraz krótkie wideo z montażu albo odbioru. Scenariusz wideo dajemy my, nagrasz je telefonem."),
    ],
    "placeholder": "np. Stolarnia Dąb, meble na wymiar",
    "guides": ["ile-kosztuje-reklama-na-facebooku", "formularz-kontaktowy-na-facebooku", "jak-zrobic-reklame-na-facebooku"],
    "service_description": ("Reklamy na Facebooku i Instagramie dla stolarzy i firm z meblami na wymiar: reklamy z realizacjami, "
                            "formularz z pytaniami o rodzaj zabudowy, termin i wymiary, odpowiedź do klienta w kilka minut i "
                            "raport z kosztem klienta w każdy poniedziałek."),
    "audience": "Stolarze i firmy z meblami na wymiar: kuchnie, szafy, garderoby, zabudowy",
}

REMONTY = {
    "title": "Reklama firmy remontowej i budowlanej na Facebooku · AWK Media",
    "description": ("Reklama firmy remontowej i budowlanej na Facebooku i Instagramie. W naszych kampaniach zgłoszenie kosztowało średnio "
                    "od 29 do 48 zł. Odpowiedź w kilka minut."),
    "og_description": "W naszych kampaniach zgłoszenie kosztowało średnio od 29 do 48 zł.",
    "og_image": "og-remonty.jpg",
    "og_alt": "Reklama firmy remontowej i wykończeniowej. AWK Media, awkmedia.com",
    "kicker": "Remonty · wykończenia wnętrz · firmy budowlane",
    "h1": "Reklama firmy remontowej i wykończeniowej",
    "lead": "Więcej zapytań od ludzi, którzy planują remont i chcą wyceny. W naszych kampaniach dla firm remontowych średni koszt zgłoszenia wynosił od 29 do 48 zł, a dziś każde zgłoszenie dostaje odpowiedź w kilka minut.",
    "figure": results_card([TROJMIASTO, {**WARSZAWA, "bars": [("Zgłoszenia z reklamy z cennikiem, po 24,64 zł za zgłoszenie", 60)]}],
                           RESULTS_NOTE),
    "benefits_h2": "Co zyskuje Twoja firma",
    "benefits_intro": "Mniej telefonów od ciekawskich, więcej umówionych oględzin i wycen, które dostają odpowiedź.",
    "benefits": [
        ("Klienci z budżetem i terminem",
         "Formularz pyta o zakres, termin i budżet remontu, więc od pierwszego telefonu wiesz, z kim rozmawiasz.", None),
        ("Mniej straconych zapytań",
         "Klient od razu dostaje SMS-a z informacją, kiedy zadzwonisz, a gdy nie odbierze, przypominamy Ci o kolejnych próbach. 93% klientów, którzy w końcu kupili, złapano najpóźniej przy szóstej próbie kontaktu.",
         SRC_VELOCIFY),
        ("Wyceny z odpowiedzią",
         "Przypominamy Ci o wysłanych wycenach, więc żadna nie zostaje bez odpowiedzi klienta.", None),
        ("Opinie, które przekonują następnych",
         "Po zakończonym remoncie klient dostaje prośbę o opinię w Google. Opinie o lokalnych firmach sprawdza tam 71% klientów.",
         SRC_BRIGHTLOCAL),
        ("Zapytania wtedy, gdy ekipa kończy budowę",
         "Budżet zmieniamy razem z Twoim grafikiem: więcej, gdy zwalnia się ekipa, mniej, gdy terminy są zajęte.", None),
        ("Wiesz, ile kosztują oględziny",
         "W każdy poniedziałek widzisz koszt zapytania, umówionych oględzin i zlecenia, osobno dla każdej reklamy.", None),
    ],
    "ads_h2": "Co pokazujemy w reklamach firmy remontowej",
    "ads_intro": "Reklamy powstają z Twoich realizacji. Ludzie chcą zobaczyć, jak wyglądają mieszkania po Twojej ekipie.",
    "ads": [
        "Mieszkanie przed remontem i po nim",
        "Krótkie wideo z budowy: łazienka, kuchnia, podłogi, nagrane telefonem według naszego scenariusza",
        "Orientacyjny cennik, np. za metr kwadratowy, żeby dzwonili ludzie z realnym budżetem",
        "Opinie Twoich klientów z Google",
    ],
    "lessons": [
        ("Cennik w reklamie przyciąga konkretnych klientów",
         "W Warszawie najlepsza okazała się reklama z cennikiem. Dlatego w nowych kampaniach od początku sprawdzamy wersję z cenami.", None),
        LESSON_FORM,
        LESSON_CHEAP,
    ],
    "faq_h2": "Pytania o reklamę firmy remontowej",
    "faq": [
        ("Ile kosztuje reklama firmy remontowej na Facebooku?",
         f"W naszych kampaniach dla firm remontowych średni koszt zgłoszenia wynosił od 29 do 48 zł. Budżet na reklamy ustalamy na rozmowie, zależnie od miasta i tego, ilu klientów możesz przyjąć. Cenę prowadzenia też podaję na rozmowie. Od czego zależy koszt reklamy, piszemy w poradniku [[Ile kosztuje reklama na Facebooku|{GUIDE_COST}]]."),
        ("Jak znaleźć klientów na remonty?",
         "Reklama na Facebooku i Instagramie dociera do ludzi z Twojej okolicy, zanim zaczną szukać wykonawcy w Google. Ważne, żeby formularz pytał o zakres, termin i budżet, a każde zgłoszenie dostawało odpowiedź w kilka minut. Wtedy dzwonisz do ludzi, którzy chcą zacząć."),
        ("Czy prowadzicie reklamy dla firm budowlanych?",
         "Tak, jeśli jedno zlecenie jest warte dużo i masz kogo wysłać na oględziny. Zasady są te same: reklama z realizacjami, formularz z pytaniami o zakres i termin, szybka odpowiedź i raport z kosztem klienta."),
        ("Jakie materiały są potrzebne do reklamy?",
         "Zdjęcia realizacji, najlepiej przed remontem i po nim, oraz krótkie wideo z budowy nagrane telefonem. Scenariusz wideo dajemy my."),
    ],
    "placeholder": "np. Remonty Kowalski, wykończenia",
    "guides": ["skad-brac-zlecenia-remontowe", "ile-kosztuje-reklama-na-facebooku",
               "dlaczego-reklama-na-facebooku-nie-dziala"],
    "service_description": ("Reklamy na Facebooku i Instagramie dla firm remontowych, wykończeniowych i budowlanych: reklamy z "
                            "realizacjami, formularz z pytaniami o zakres, termin i budżet, odpowiedź do klienta w kilka minut "
                            "i raport z kosztem zapytania, oględzin i zlecenia w każdy poniedziałek."),
    "audience": "Firmy remontowe, wykończeniowe i budowlane",
}

INDUSTRY_CFG = {"reklama-dla-studia-detailingowego": DETAILING, "reklama-mebli-na-wymiar": MEBLE,
                "reklama-firmy-remontowej": REMONTY}


# ---------------------------------------------------------------------------------------------------------
# 404 and sitemap
# ---------------------------------------------------------------------------------------------------------

def not_found() -> str:
    base = "/"
    inds = "".join(f'<li><a href="{href(base, p["slug"])}">{nb(p["card_link"])}</a></li>' for p in INDUSTRIES)
    body = "\n".join([
        header(base, []).replace('href="#kontakt"', f'href="{href(base)}#kontakt"'),
        f"""<main id="tresc" class="wrap e404">
  <p class="kicker">Błąd adresu</p>
  <h1>Nie ma takiej strony</h1>
  <p class="lead">{nb("Adres mógł się zmienić albo zawierać literówkę. Zacznij od jednej z tych stron:")}</p>
  <ul>
    <li><a href="{href(base)}">{nb("Reklamy na Facebooku, Instagramie, w Google i TikToku dla firm usługowych")}</a></li>
    {inds}
  </ul>
  <div class="cta-row"><a class="btn" href="{href(base)}#kontakt">Sprawdź reklamy konkurencji</a><a class="call" href="tel:{PHONE_TEL}">albo zadzwoń: {phone_html()}</a></div>
</main>""",
        footer(base),
    ])
    return document(base=base, path="/404.html", title="Nie ma takiej strony · AWK Media",
                    description="Nie ma takiej strony. Zobacz reklamy na Facebooku, Instagramie, w Google i TikToku dla firm usługowych.",
                    og_description="", og_image="", og_alt="", graph=None, body=body, robots="noindex")


def sitemap() -> str:
    g = guide()
    urls = [(f"{SITE}/", MODIFIED[""])]
    urls += [(f"{SITE}/{p['slug']}/", MODIFIED[p["slug"]]) for p in INDUSTRIES]
    urls.append((f"{SITE}/poradnik/", g.latest()))
    urls += [(item.url, item.meta["modified"]) for item in g.guides()]
    rows = "".join(f"  <url>\n    <loc>{u}</loc>\n    <lastmod>{d}</lastmod>\n  </url>\n" for u, d in urls)
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{rows}</urlset>\n'


def write_sitemap(out: Path = ROOT) -> None:
    (out / "sitemap.xml").write_text(sitemap(), encoding="utf-8", newline="\n")
    print("wrote sitemap.xml")


def write(out: Path, rel: str, text: str) -> None:
    path = out / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    print("wrote", rel)


def main() -> None:
    global PREVIEW
    out = ROOT
    if len(sys.argv) >= 3 and sys.argv[1] == "--preview":
        PREVIEW = True
        out = Path(sys.argv[2]).resolve()
    write(out, "index.html", home())
    for spec in INDUSTRIES:
        write(out, f"{spec['slug']}/index.html", industry_page(spec, INDUSTRY_CFG[spec["slug"]]))
    write(out, "404.html", not_found())
    g = guide()
    write(out, "poradnik/index.html", g.hub_page())
    for item in g.guides():
        write(out, f"poradnik/{item.slug}/index.html", g.article_page(item))
    write_sitemap(out)


if __name__ == "__main__":
    main()
