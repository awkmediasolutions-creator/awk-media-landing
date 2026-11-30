"""Build the /poradnik/ section of awkmedia.com from sources in this folder.

Sources (Jekyll ignores folders starting with "_", so nothing here is published):
  articles.json          order of articles + shared settings
  artykuly/<slug>.json   metadata: titles, description, lead, tl;dr, FAQ, sources, related
  artykuly/<slug>.html   article body (sections with <h2 id="...">)
  poradnik.css           styles shared by all poradnik pages

Output: poradnik/index.html, poradnik/<slug>/index.html, sitemap.xml

Usage: python _poradnik/build.py   (run from the repository root)
"""
import html
import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "_poradnik"
SITE = "https://awkmedia.com"
MONTHS = ["stycznia", "lutego", "marca", "kwietnia", "maja", "czerwca", "lipca", "sierpnia", "września", "października", "listopada", "grudnia"]

# GSM 03.38 basic set and extension table (extension characters take two septets)
GSM_BASIC = set("@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿abcdefghijklmnopqrstuvwxyzäöñüà")
GSM_EXT = set("^{}\\[~]|€")


def sms_stats(text: str):
    """Return (characters, parts, is_gsm) for an SMS body."""
    if all(c in GSM_BASIC or c in GSM_EXT for c in text):
        units = sum(2 if c in GSM_EXT else 1 for c in text)
        parts = 1 if units <= 160 else math.ceil(units / 153)
        return units, parts, True
    units = len(text.encode("utf-16-le")) // 2
    parts = 1 if units <= 70 else math.ceil(units / 67)
    return units, parts, False


def plural_sms(n: int) -> str:
    return "1 SMS" if n == 1 else f"{n} części"


def nbsp_text(t: str) -> str:
    """Polish typography: no single-letter word or 'np.' at a line end; keep numbers with units."""
    t = re.sub(r"(?<![\wąćęłńóśźżĄĆĘŁŃÓŚŹŻ])([aiouwzAIOUWZ]) (?=\S)", "\\1\u00a0", t)
    t = re.sub(r"\b(np\.|ok\.|nr|art\.|pkt|ust\.|§) (?=\S)", "\\1\u00a0", t)
    t = re.sub(r"(\d) (?=(?:zł|%|min|minut|godzin|dni|osób|badań|pacjentów|SMS|części|znaków|mln|tys\.)\b)", "\\1\u00a0", t)
    t = re.sub(r"(\d) (?=\d{3}\b)", "\\1\u00a0", t)
    t = re.sub(r"(\d) (?=[a-ząćęłńóśźż])", "\\1\u00a0", t)
    return t


def typeset(fragment: str) -> str:
    """Apply nbsp_text to text nodes only, leaving tags, scripts, styles and SMS templates untouched.

    SMS templates keep plain spaces: a copied U+00A0 is outside the GSM alphabet and would turn
    a 1-part SMS into a 2-part one.
    """
    out, pos = [], 0
    for m in re.finditer(r'<script\b.*?</script>|<style\b.*?</style>|<p class="sms-text">.*?</p>|<[^>]+>', fragment, re.S | re.I):
        out.append(nbsp_text(fragment[pos:m.start()]))
        out.append(m.group(0))
        pos = m.end()
    out.append(nbsp_text(fragment[pos:]))
    return "".join(out).replace("\u00a0", "&nbsp;")


def render_sms(body: str) -> str:
    """Append a character / part count to every <figure class="sms"> block."""
    def repl(m):
        fig = m.group(0)
        text_m = re.search(r'<p class="sms-text">(.*?)</p>', fig, re.S)
        text = html.unescape(re.sub(r"<[^>]+>", "", text_m.group(1))).strip()
        chars, parts, gsm = sms_stats(text)
        note = "bez polskich znaków" if gsm else "z polskimi znakami"
        meta = f'<p class="sms-meta">{chars} znaków · {plural_sms(parts)} ({note})</p>'
        return fig.replace("</figure>", meta + "</figure>")
    return re.sub(r'<figure class="sms">.*?</figure>', repl, body, flags=re.S)


def date_pl(iso: str) -> str:
    y, m, d = iso.split("-")
    return f"{int(d)} {MONTHS[int(m) - 1]} {y}"


def words(fragment: str) -> int:
    text = re.sub(r"<script\b.*?</script>|<style\b.*?</style>", " ", fragment, flags=re.S)
    return len(re.sub(r"<[^>]+>", " ", html.unescape(text)).split())


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def plain(s: str) -> str:
    """Strip tags for JSON-LD and meta tags."""
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", s)).split())


def ai_serif(title: str) -> str:
    return re.sub(r"\bAI\b", '<span class="ai">AI</span>', esc(title))


def jsonld(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=1).replace("</", "<\\/")


ORG = {
    "@type": "Organization",
    "@id": f"{SITE}/#organization",
    "name": "AWK Media Solutions",
    "alternateName": "AWK Media",
    "url": f"{SITE}/",
    "logo": {"@type": "ImageObject", "url": f"{SITE}/logo.png", "width": 512, "height": 512},
}
WEBSITE = {"@type": "WebSite", "@id": f"{SITE}/#website", "url": f"{SITE}/", "name": "AWK Media", "inLanguage": "pl-PL", "publisher": {"@id": f"{SITE}/#organization"}}

HEAD_COMMON = """<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1">
<meta name="theme-color" content="#0D0B10">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="icon" href="/favicon-96.png" sizes="96x96" type="image/png">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="preload" href="/fonts/manrope-latin.woff2" as="font" type="font/woff2" crossorigin>"""

HEADER = """<header class="top">
  <div class="wrap bar">
    <a class="mark" href="/"><span class="dot" aria-hidden="true"></span>AWK Media</a>
    <nav aria-label="Menu">
      <a class="opt" href="/poradnik/">Poradnik</a>
      <a class="opt" href="/#system">Recepcja AI dla klinik</a>
      <a class="btn main sm" href="/demo-klinika/?z=poradnik"><svg class="i" viewBox="0 0 24 24" aria-hidden="true"><rect x="9" y="2" width="6" height="12" rx="3"/><path d="M5 10a7 7 0 0 0 14 0M12 17v4M8 21h8"/></svg><span>Porozmawiaj<span class="long"> z&nbsp;recepcją AI</span></span></a>
    </nav>
  </div>
</header>"""

FOOTER = """<footer>
  <div class="wrap">
    <nav class="foot-nav" aria-label="Stopka">
      <a href="/">Recepcja AI dla klinik</a>
      <a href="/poradnik/">Poradnik</a>
      <a href="/demo-klinika/?z=poradnik">Porozmawiaj z&nbsp;recepcją AI</a>
      <a href="/#kontakt">Kontakt</a>
    </nav>
    <p>AWK Media Solutions · <a href="tel:+48736840712">+48 736 840 712</a> · <a href="mailto:awk.mediasolutions@gmail.com">awk.mediasolutions@gmail.com</a></p>
    <p>Strona nie używa plików cookie ani narzędzi analitycznych.</p>
  </div>
</footer>"""

CTA = """<aside class="cta glass gb" aria-labelledby="h-cta">
  <div>
    <h2 id="h-cta">Posłuchaj, jak brzmi recepcja <span class="ai">AI</span></h2>
    <p>Porozmawiaj w&nbsp;przeglądarce z&nbsp;pokazową recepcją AI Kliniki Demo. Zapytaj o&nbsp;cenę, poproś o&nbsp;termin i&nbsp;zobacz, co rano widzi recepcja.</p>
  </div>
  <div class="cta-actions">
    <a class="btn main" href="/demo-klinika/?z=poradnik">Porozmawiaj z&nbsp;recepcją AI</a>
    <a class="btn ghost" href="/#kontakt">Policzmy to dla Twojej kliniki</a>
  </div>
</aside>"""


def page(head_extra: str, title: str, body: str, css: str) -> str:
    return f"""<!doctype html>
<html lang="pl">
<head>
{HEAD_COMMON}
<title>{esc(title)}</title>
{head_extra}
<style>
{css}
</style>
</head>
<body>
{HEADER}

{body}

{FOOTER}
</body>
</html>
"""


def social_meta(kind: str, url: str, title: str, desc: str, og: str, extra: str = "") -> str:
    return f"""<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="{kind}">
<meta property="og:site_name" content="AWK Media">
<meta property="og:locale" content="pl_PL">
<meta property="og:url" content="{url}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:image" content="{og}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{esc(title)}">
{extra}<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(desc)}">
<meta name="twitter:image" content="{og}">"""


def build_article(meta: dict, body_src: str, all_meta: dict, css: str) -> str:
    slug = meta["slug"]
    url = f"{SITE}/poradnik/{slug}/"
    og = f"{SITE}/poradnik/{slug}/og.jpg"
    body = typeset(render_sms(body_src))
    toc = "".join(f'<li><a href="#{i}">{t}</a></li>' for i, t in re.findall(r'<h2 id="([^"]+)">(.*?)</h2>', body))
    wc = words(body) + sum(words(q["q"] + " " + q["a"]) for q in meta["faq"]) + words(" ".join(meta["tldr"]))
    read = max(1, round(wc / 200))
    tldr = "".join(f"<li>{typeset(x)}</li>" for x in meta["tldr"])
    faq = "".join(
        f'<details class="glass"{" open" if i == 0 else ""}><summary>{typeset(esc(q["q"]))}</summary><div class="a"><p>{typeset(q["a"])}</p></div></details>'
        for i, q in enumerate(meta["faq"]))
    sources = "".join(
        f'<li id="zrodlo-{i + 1}">{typeset(s["text"])}{": " if s.get("url") else ""}'
        + (f'<a href="{esc(s["url"])}" target="_blank" rel="noopener">{esc(s.get("link_text") or s["url"].split("//")[1].split("/")[0])}</a>' if s.get("url") else "")
        + "</li>"
        for i, s in enumerate(meta["sources"]))
    related = "".join(
        f'<a class="card glass" href="/poradnik/{r}/"><span class="kicker">Poradnik</span><b>{typeset(esc(all_meta[r]["title"]))}</b><span>{typeset(esc(all_meta[r]["card"]))}</span></a>'
        for r in meta["related"])
    ld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "BlogPosting",
                "@id": f"{url}#article",
                "headline": meta["title"],
                "description": meta["description"],
                "image": [og],
                "datePublished": meta["date"],
                "dateModified": meta.get("modified", meta["date"]),
                "inLanguage": "pl-PL",
                "wordCount": wc,
                "mainEntityOfPage": {"@type": "WebPage", "@id": url},
                "author": {"@type": "Organization", "name": "AWK Media", "url": f"{SITE}/"},
                "publisher": {"@id": f"{SITE}/#organization"},
                "isPartOf": {"@id": f"{SITE}/#website"},
                "keywords": meta["keywords"],
            },
            ORG,
            WEBSITE,
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Strona główna", "item": f"{SITE}/"},
                    {"@type": "ListItem", "position": 2, "name": "Poradnik", "item": f"{SITE}/poradnik/"},
                    {"@type": "ListItem", "position": 3, "name": meta["crumb"], "item": url},
                ],
            },
            {
                "@type": "FAQPage",
                "@id": f"{url}#pytania",
                "mainEntity": [{"@type": "Question", "name": q["q"], "acceptedAnswer": {"@type": "Answer", "text": plain(q["a"])}} for q in meta["faq"]],
            },
        ],
    }
    extra = f'<meta property="article:published_time" content="{meta["date"]}">\n<meta property="article:modified_time" content="{meta.get("modified", meta["date"])}">\n'
    head = social_meta("article", url, meta["title"], meta["description"], og, extra) + f'\n<script type="application/ld+json">\n{jsonld(ld)}\n</script>'
    main = f"""<main class="wrap">
  <nav class="crumbs" aria-label="Okruszki"><ol><li><a href="/">Strona główna</a></li><li><a href="/poradnik/">Poradnik</a></li><li aria-current="page">{esc(meta["crumb"])}</li></ol></nav>
  <article class="post">
    <header class="post-head">
      <p class="kicker">Poradnik dla klinik medycyny estetycznej</p>
      <h1>{typeset(ai_serif(meta["title"]))}</h1>
      <p class="lead">{typeset(meta["lead"])}</p>
      <p class="meta">AWK Media · <time datetime="{meta["date"]}">{date_pl(meta["date"])}</time> · {read} min czytania</p>
    </header>
    <aside class="tldr glass" aria-labelledby="h-tldr"><h2 id="h-tldr">W skrócie</h2><ul>{tldr}</ul></aside>
    <nav class="toc" aria-labelledby="h-toc"><h2 id="h-toc">W tym poradniku</h2><ol>{toc}<li><a href="#pytania">Najczęstsze pytania</a></li><li><a href="#zrodla">Źródła</a></li></ol></nav>
    <div class="prose">
{body}
    </div>
    <section class="faq-sec" id="pytania" aria-labelledby="h-faq"><h2 id="h-faq">Najczęstsze pytania</h2><div class="faq">{faq}</div></section>
    {CTA}
    <section class="sources" id="zrodla" aria-labelledby="h-src"><h2 id="h-src">Źródła</h2><ol>{sources}</ol></section>
  </article>
  <section class="related" aria-labelledby="h-rel"><h2 id="h-rel">Czytaj dalej</h2><div class="cards">{related}</div></section>
</main>"""
    return page(head, meta["seo_title"], main, css)


def build_hub(cfg: dict, metas: list, css: str) -> str:
    url = f"{SITE}/poradnik/"
    og = f"{SITE}/poradnik/og.jpg"
    cards = "".join(
        f'<a class="card glass" href="/poradnik/{m["slug"]}/"><span class="kicker">{esc(m["hub_kicker"])}</span><b>{typeset(ai_serif(m["title"]))}</b><span>{typeset(esc(m["card"]))}</span></a>'
        for m in metas)
    ld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "CollectionPage",
                "@id": f"{url}#page",
                "url": url,
                "name": cfg["hub_title"],
                "description": cfg["hub_description"],
                "inLanguage": "pl-PL",
                "isPartOf": {"@id": f"{SITE}/#website"},
                "publisher": {"@id": f"{SITE}/#organization"},
                "mainEntity": {
                    "@type": "ItemList",
                    "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": f"{SITE}/poradnik/{m['slug']}/", "name": m["title"]} for i, m in enumerate(metas)],
                },
            },
            ORG,
            WEBSITE,
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Strona główna", "item": f"{SITE}/"},
                    {"@type": "ListItem", "position": 2, "name": "Poradnik", "item": url},
                ],
            },
        ],
    }
    head = social_meta("website", url, cfg["hub_title"], cfg["hub_description"], og) + f'\n<script type="application/ld+json">\n{jsonld(ld)}\n</script>'
    main = f"""<main class="wrap">
  <nav class="crumbs" aria-label="Okruszki"><ol><li><a href="/">Strona główna</a></li><li aria-current="page">Poradnik</li></ol></nav>
  <header class="post-head hub-head">
    <p class="kicker">Poradnik</p>
    <h1>{typeset(esc(cfg["hub_h1"]))}</h1>
    <p class="lead">{typeset(cfg["hub_lead"])}</p>
  </header>
  <div class="cards hub-cards">{cards}</div>
  {CTA}
</main>"""
    return page(head, cfg["hub_title"], main, css)


def build_sitemap(metas: list, cfg: dict) -> str:
    urls = [(f"{SITE}/", cfg["home_lastmod"]), (f"{SITE}/poradnik/", max(m.get("modified", m["date"]) for m in metas))]
    urls += [(f"{SITE}/poradnik/{m['slug']}/", m.get("modified", m["date"])) for m in metas]
    rows = "".join(f"  <url>\n    <loc>{u}</loc>\n    <lastmod>{d}</lastmod>\n  </url>\n" for u, d in urls)
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{rows}</urlset>\n'


def main():
    cfg = json.loads((SRC / "articles.json").read_text(encoding="utf-8"))
    css = (SRC / "poradnik.css").read_text(encoding="utf-8").strip()
    metas = [json.loads((SRC / "artykuly" / f"{s}.json").read_text(encoding="utf-8")) for s in cfg["order"]]
    by_slug = {m["slug"]: m for m in metas}
    for m in metas:
        body_src = (SRC / "artykuly" / f"{m['slug']}.html").read_text(encoding="utf-8")
        out = ROOT / "poradnik" / m["slug"] / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(build_article(m, body_src, by_slug, css), encoding="utf-8", newline="\n")
        print("wrote", out.relative_to(ROOT))
    (ROOT / "poradnik" / "index.html").write_text(build_hub(cfg, metas, css), encoding="utf-8", newline="\n")
    print("wrote poradnik/index.html")
    (ROOT / "sitemap.xml").write_text(build_sitemap(metas, cfg), encoding="utf-8", newline="\n")
    print("wrote sitemap.xml")


if __name__ == "__main__":
    main()
