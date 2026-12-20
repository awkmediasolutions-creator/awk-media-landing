#!/usr/bin/env python3
"""Generator of /poradnik/ on awkmedia.com: the hub and the guides about Facebook and Instagram ads (look "Raport").

Not run on its own: _strona/build.py calls it (main and sitemap) and lends it its helpers, styles, header, contact
form and footer. Sources: _strona/poradnik/<slug>.md, one file per guide, in the order of ORDER.
The older clinic guides keep their own generator (_poradnik/build.py) and look; the hub lists them in OLD.

Source format:
    ---
    key: value                 title (h1), seo_title, description, crumb, kicker, card, lead, source (form source,
    ...                        at most 24 characters [a-z0-9_-]), placeholder, og_kicker, og_title,
    ---                        og_points (" | "), date, modified, related (", "), keywords (", ")
    # W skrócie                "- " points under the lead
    # Treść                    "## Heading {#id}", "### Heading", paragraphs, "- " lists (continued by indented
                               lines), "| a | b |" tables (first row = header), "> " note, a paragraph starting with
                               "Źródło:" (source of the statistic above), {{wyniki}}, {{formularz:<detailing|meble|
                               remonty>}}; inline **bold** and [text](url), url starting with "/" = page of this site
    # Pytania                  "## question" + answer (the same strings go to FAQPage JSON-LD)
    # Źródła                   "- title | url"

Copy rules as in build.py: no numbers except percentages, the cost of a lead in zł and the phone number; years only
in titles of sources; numbers describing a process in words; dates only in meta tags and JSON-LD.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import build as b

SRC = Path(__file__).resolve().parent / "poradnik"
HUB = "poradnik"
ORDER = [
    "ile-kosztuje-reklama-na-facebooku",
    "jak-zrobic-reklame-na-facebooku",
    "formularz-kontaktowy-na-facebooku",
    "dlaczego-reklama-na-facebooku-nie-dziala",
    "biblioteka-reklam-facebook",
    "jak-wybrac-agencje-do-reklam-na-facebooku",
]
REQUIRED = ("title", "seo_title", "description", "crumb", "kicker", "card", "lead", "source", "placeholder",
            "og_kicker", "og_title", "og_points", "date", "modified", "related", "keywords")

# Older guides for aesthetic clinics (built by _poradnik/build.py), described here without numbers.
OLD = [
    ("wirtualna-recepcjonistka-ai", "Wirtualna recepcjonistka AI w klinice",
     "Jak działa recepcja AI, czego nie powinna robić i jak ją sprawdzić przed wdrożeniem."),
    ("jak-pozyskac-nowych-pacjentow", "Jak pozyskać nowych pacjentów",
     "Gdzie przepadają zapytania pacjentów i jak policzyć, ile kosztują. Z kalkulatorem."),
    ("pacjent-nie-przychodzi-na-wizyte", "Pacjent nie przychodzi na wizytę",
     "Sposoby na nieodwołane wizyty i co mówią przepisy o opłatach, zadatku i zaliczce."),
    ("sms-przypominajacy-o-wizycie", "SMS przypominający o wizycie",
     "Gotowe treści przypomnień, kiedy je wysłać i czego w nich nie pisać."),
]

HUB_TITLE = "Reklamy na Facebooku dla firm usługowych: poradnik AWK Media"
HUB_H1 = "Poradnik: reklamy na Facebooku i Instagramie dla firm usługowych"
HUB_DESCRIPTION = ("Poradnik o reklamach na Facebooku i Instagramie dla firm usługowych: koszty, reklama krok po kroku, "
                   "formularz kontaktowy, Biblioteka reklam i wybór agencji.")
HUB_LEAD = ("Ile kosztuje reklama, jak ją ustawić, jak zbudować formularz, który odsiewa ciekawskich, i jak sprawdzić "
            "reklamy konkurencji. Piszemy na podstawie naszych kampanii i dokumentacji Meta, a przy każdej liczbie "
            "podajemy źródło.")
ABOUT = ("Poradnik przygotował zespół [AWK Media](/). Prowadzimy reklamy na Facebooku i Instagramie dla firm usługowych, "
         "a wnioski bierzemy z naszych kampanii i z dokumentacji Meta, do której linkujemy w źródłach.")

FORM_NOTE = "Klient zaznacza odpowiedzi jednym dotknięciem, a Ty <b>od pierwszego telefonu wiesz, o co pyta</b>."
REMONTY_FORM = [
    ("Jaki remont planujesz?", "chips", ["łazienka", "kuchnia", "całe mieszkanie", "dom"], 2),
    ("Kiedy chcesz zacząć?", "chips", ["jak najszybciej", "w ciągu miesiąca", "za kilka miesięcy"], 1),
    ("Budżet remontu", "chips", ["kilka tysięcy złotych", "kilkanaście tysięcy złotych", "kilkadziesiąt tysięcy złotych i więcej"], 2),
    ("Miasto", "fill", "gdzie jest mieszkanie lub dom"),
]
FORMS = {
    "detailing": ("studio detailingu", b.DETAILING_FORM),
    "meble": ("meble na wymiar", b.MEBLE_FORM),
    "remonty": ("firma remontowa", REMONTY_FORM),
}

# ---------------------------------------------------------------------------------------------------------
# Sources
# ---------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Guide:
    slug: str
    meta: dict
    tldr: tuple
    body: tuple
    faq: tuple
    sources: tuple

    @property
    def url(self) -> str:
        return f"{b.SITE}/{HUB}/{self.slug}/"

    def items(self, key: str, sep: str = ",") -> list[str]:
        return [x.strip() for x in self.meta[key].split(sep) if x.strip()]


def parse(path: Path) -> Guide:
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    m = re.match(r"---\n(.*?)\n---\n(.*)\Z", text, re.S)
    if not m:
        raise ValueError(f"{path.name}: no front matter")
    meta = {}
    for line in m.group(1).split("\n"):
        if line.strip():
            key, _, value = line.partition(":")
            meta[key.strip()] = value.strip()
    missing = [k for k in REQUIRED if not meta.get(k)]
    if missing:
        raise ValueError(f"{path.name}: missing {missing}")
    if not re.fullmatch(r"[a-z0-9_-]{1,24}", meta["source"]):
        raise ValueError(f"{path.name}: source must match the webhook rule [a-z0-9_-]{{1,24}}")
    sections: dict[str, list[str]] = {}
    current = None
    for line in m.group(2).split("\n"):
        h = re.match(r"# (\S.*)$", line)
        if h:
            current = h.group(1).strip()
            sections[current] = []
        elif current is not None:
            sections[current].append(line)
    for name in ("W skrócie", "Treść", "Pytania", "Źródła"):
        if name not in sections:
            raise ValueError(f"{path.name}: no section '# {name}'")
    tldr = [x[2:].strip() for x in sections["W skrócie"] if x.startswith("- ")]
    faq, question, answer = [], "", []
    for line in sections["Pytania"] + ["## "]:
        if line.startswith("## "):
            if question:
                faq.append((question, " ".join(answer)))
            question, answer = line[3:].strip(), []
        elif line.strip():
            answer.append(line.strip())
    sources = []
    for line in sections["Źródła"]:
        if line.startswith("- "):
            title, _, url = line[2:].rpartition(" | ")
            sources.append((title.strip(), url.strip()))
    return Guide(path.stem, meta, tuple(tldr), tuple(sections["Treść"]), tuple(faq), tuple(sources))


@lru_cache(maxsize=None)
def guides() -> tuple[Guide, ...]:
    found = {p.stem for p in SRC.glob("*.md")}
    if found != set(ORDER):
        raise ValueError(f"guides on disk {sorted(found)} differ from ORDER {ORDER}")
    out = tuple(parse(SRC / f"{slug}.md") for slug in ORDER)
    for g in out:
        unknown = set(g.items("related")) - set(ORDER)
        if unknown:
            raise ValueError(f"{g.slug}: related guides do not exist: {unknown}")
    return out


def by_slug() -> dict[str, Guide]:
    return {g.slug: g for g in guides()}


def latest() -> str:
    return max(g.meta["modified"] for g in guides())


# ---------------------------------------------------------------------------------------------------------
# Text
# ---------------------------------------------------------------------------------------------------------

_BOLD = re.compile(r"\*\*(.+?)\*\*")
_MDLINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
_ABBR = re.compile(r"(?<![\w.])(np\.|m\.in\.|tzw\.|ok\.|tj\.|ws\.) ")


def link(base: str, url: str, text: str) -> str:
    """Link; a url starting with "/" is a page of this site (relative to base, preview-aware)."""
    if url.startswith("/"):
        path, _, frag = url.partition("#")
        return f'<a href="{b.href(base, path.strip("/"))}{"#" + frag if frag else ""}">{text}</a>'
    if url.startswith("#"):
        return f'<a href="{url}">{text}</a>'
    return f'<a href="{url}" target="_blank" rel="noopener">{text}</a>'


def typo(s: str) -> str:
    return b.nb(_ABBR.sub(r"\1&nbsp;", s))


def inline(s: str, base: str) -> str:
    s = b.e(s)
    s = _MDLINK.sub(lambda m: link(base, m.group(2), m.group(1)), s)
    return typo(_BOLD.sub(r"<strong>\1</strong>", s))


def plain(s: str) -> str:
    return _BOLD.sub(r"\1", _MDLINK.sub(r"\1", s))


def slugify(s: str) -> str:
    s = s.lower().translate(str.maketrans("ąćęłńóśźż", "acelnoszz"))
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def heading(s: str) -> tuple[str, str]:
    m = re.match(r"(.*?)\s*\{#([a-z0-9-]+)\}$", s.strip())
    return (m.group(1), m.group(2)) if m else (s.strip(), slugify(s))


MINUTES = ["", "jedna", "dwie", "trzy", "cztery", "pięć", "sześć", "siedem", "osiem", "dziewięć", "dziesięć",
           "jedenaście", "dwanaście", "trzynaście", "czternaście", "piętnaście", "szesnaście", "siedemnaście",
           "osiemnaście", "dziewiętnaście", "dwadzieścia"]


def reading_time(words: int) -> str:
    """Reading time in words (no digits on the page), at about two hundred words a minute."""
    n = min(max(1, round(words / 200)), len(MINUTES) - 1)
    form = "minuta" if n == 1 else "minuty" if n % 10 in (2, 3, 4) and n not in (12, 13, 14) else "minut"
    return f"{MINUTES[n]} {form} czytania"


def words_of(*texts: str) -> int:
    return len(re.findall(r"\w+", " ".join(plain(t) for t in texts)))


# ---------------------------------------------------------------------------------------------------------
# Body
# ---------------------------------------------------------------------------------------------------------

def table(rows: list[str], label: str, base: str) -> str:
    cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows]
    head = cells[0]
    body = [r for r in cells[1:] if not all(re.fullmatch(r":?-{3,}:?", c) for c in r)]
    th = "".join(f'<th scope="col" role="columnheader">{inline(c, base)}</th>' for c in head)
    trs = "".join(
        '<tr role="row">' + "".join(f'<td role="cell" data-label="{b.e(head[i])}">{inline(c, base)}</td>' for i, c in enumerate(r)) + "</tr>"
        for r in body
    )
    return (f'<div class="tbl"><table role="table"><caption class="vh">{inline(label, base)}</caption>'
            f'<thead role="rowgroup"><tr role="row">{th}</tr></thead><tbody role="rowgroup">{trs}</tbody></table></div>')


def component(name: str) -> str:
    if name == "wyniki":
        warszawa = {**b.WARSZAWA, "bars": [("Zgłoszenia z reklamy z cennikiem, po 24,64 zł za zgłoszenie", 60)]}
        return b.results_card([b.TROJMIASTO, warszawa], b.RESULTS_NOTE)
    if name.startswith("formularz:"):
        cap, questions = FORMS[name.split(":", 1)[1]]
        return b.form_card(questions, FORM_NOTE, ("Przykładowy formularz w reklamie", cap))
    raise ValueError(f"unknown block {{{{{name}}}}}")


def render_body(lines: tuple, base: str) -> tuple[str, list[tuple[str, str]]]:
    out: list[str] = []
    toc: list[tuple[str, str]] = []
    para: list[str] = []
    items: list[str] = []
    rows: list[str] = []
    label = ""

    def flush() -> None:
        if para:
            text = " ".join(para)
            cls = ' class="src"' if text.startswith("Źródło:") else ""
            out.append(f"<p{cls}>{inline(text, base)}</p>")
            para.clear()
        if items:
            out.append("<ul>" + "".join(f"<li>{inline(i, base)}</li>" for i in items) + "</ul>")
            items.clear()
        if rows:
            out.append(table(rows, label, base))
            rows.clear()

    for raw in list(lines) + [""]:
        line = raw.rstrip()
        if line.startswith("## "):
            flush()
            title, hid = heading(line[3:])
            toc.append((hid, title))
            label = title
            out.append(f'<h2 id="{hid}">{inline(title, base)}</h2>')
        elif line.startswith("### "):
            flush()
            label = line[4:].strip()
            out.append(f"<h3>{inline(label, base)}</h3>")
        elif line.startswith("- "):
            if para or rows:
                flush()
            items.append(line[2:].strip())
        elif line.startswith("|"):
            if para or items:
                flush()
            rows.append(line)
        elif line.startswith("> "):
            flush()
            out.append(f'<p class="note">{inline(line[2:].strip(), base)}</p>')
        elif re.fullmatch(r"\{\{[\w:-]+\}\}", line.strip()):
            flush()
            out.append(component(line.strip()[2:-2]))
        elif not line.strip():
            flush()
        elif items and raw.startswith("  "):
            items[-1] += " " + line.strip()
        else:
            if items or rows:
                flush()
            para.append(line.strip())
    return "\n".join(out), toc


# ---------------------------------------------------------------------------------------------------------
# Styles (guide pages only; the cards shared with the home page live in build.css)
# ---------------------------------------------------------------------------------------------------------

CSS = """
.art-head{padding-top:clamp(28px,4.5vw,56px);padding-bottom:clamp(40px,5vw,64px)}
.art-head h1{max-width:900px}
.art-head .lead{max-width:38em}
.byline{margin-top:18px;font-size:14px;color:var(--muted)}
.tldr{margin-top:36px;max-width:820px;border:1px solid var(--ink);padding:clamp(18px,2.6vw,26px) clamp(18px,2.8vw,32px) clamp(8px,1.4vw,14px)}
.tldr h2{font-family:inherit;font-size:15px;font-weight:700;letter-spacing:0;line-height:1.4;padding-bottom:12px;border-bottom:2px solid var(--ink)}
.tldr ul{list-style:none;padding:0}
.tldr li{position:relative;padding:12px 0 12px 24px;border-bottom:1px solid var(--line);font-size:17px;line-height:1.5}
.tldr li:last-child{border-bottom:0}
.tldr li::before{content:"";position:absolute;left:2px;top:21px;width:9px;height:9px;background:var(--hi);box-shadow:0 0 0 1px var(--ink)}
.art{display:grid;grid-template-columns:minmax(0,1fr);gap:40px;border-top:1px solid var(--ink);padding-top:clamp(36px,4.5vw,56px);padding-bottom:clamp(56px,7vw,88px)}
@media (min-width:1024px){.art{grid-template-columns:230px minmax(0,740px);gap:clamp(48px,6vw,96px)}.toc{position:sticky;top:24px;align-self:start;max-height:calc(100vh - 48px);overflow:auto}}
.toc{font-size:15px;line-height:1.35}
.toc-h{font-weight:700;padding-bottom:10px;border-bottom:2px solid var(--ink)}
.toc ul{list-style:none;padding:0}
.toc li{border-bottom:1px solid var(--line)}
.toc a{display:block;padding:10px 0;text-decoration:none}
.toc a:hover{color:var(--ink);text-decoration:underline}
.prose{font-size:18px;line-height:1.7;color:var(--text)}
.prose>h2{color:var(--ink);font-size:clamp(28px,3vw,36px);margin-top:64px;scroll-margin-top:20px}
.prose>h2:first-child{margin-top:0}
.prose>h3{color:var(--ink);margin-top:36px}
.prose>p{margin-top:18px}
.prose>p.src{margin-top:8px;font-size:14px}
.prose>p.note{margin-top:28px;border-left:4px solid var(--hi);padding:2px 0 2px 18px;color:var(--ink)}
.prose>ul{list-style:none;padding:0;margin-top:18px}
.prose>ul>li{position:relative;padding-left:26px;margin-top:10px}
.prose>ul>li::before{content:"";position:absolute;left:3px;top:.72em;width:8px;height:8px;background:var(--ink)}
.prose strong{color:var(--ink);font-weight:600}
.prose a{color:var(--ink)}
.prose>figure{margin-top:32px}
.prose .card{font-size:17px;line-height:1.6;color:var(--ink)}
.tbl{margin-top:28px}
.tbl table{width:100%;border-collapse:collapse;font-size:16px;line-height:1.5}
.tbl th,.tbl td{text-align:left;vertical-align:top;padding:12px 18px 12px 0;border-bottom:1px solid var(--line)}
.tbl thead th{border-bottom:2px solid var(--ink);color:var(--ink);font-size:15px}
.tbl td:first-child{color:var(--ink);font-weight:600}
.vh{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
@media (max-width:640px){.tbl table,.tbl tbody,.tbl tr,.tbl td{display:block}.tbl thead{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}.tbl tr{border-top:2px solid var(--ink);padding:8px 0 14px}.tbl td{border:0;padding:6px 0 0}.tbl td::before{content:attr(data-label);display:block;font-size:13px;font-weight:600;color:var(--muted)}}
.faqs{margin-top:20px}
.faqs .item:first-child{border-top:2px solid var(--ink)}
.prose>ul.sources{font-size:15px;line-height:1.5}
.prose>p.about{margin-top:40px;padding-top:18px;border-top:1px solid var(--line);font-size:15px;color:var(--muted)}
.prose>p.about a{color:inherit}
.oldlist{list-style:none;padding:0;margin-top:32px;display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr));gap:0 56px}
.oldlist li{border-top:1px solid var(--line);padding:18px 0}
.oldlist a{font-family:var(--serif);font-weight:600;font-size:21px;line-height:1.25}
.oldlist span{display:block;margin-top:6px;color:var(--text)}"""


# ---------------------------------------------------------------------------------------------------------
# Shared parts
# ---------------------------------------------------------------------------------------------------------

def guide_href(base: str, slug: str) -> str:
    return b.href(base, f"{HUB}/{slug}")


def cards(base: str, items: list[Guide] | tuple[Guide, ...]) -> str:
    return "".join(
        f'<article class="gcard"><p class="when">{typo(b.e(g.meta["kicker"]))}</p>'
        f'<h3><a href="{guide_href(base, g.slug)}">{typo(b.e(g.meta["crumb"]))}</a></h3>'
        f'<p>{inline(g.meta["card"], base)}</p></article>'
        for g in items
    )


def teaser(base: str, slugs: list[str], h2: str, intro: str, sid: str = "poradnik") -> str:
    """A few guides on the home page or an industry page."""
    found = by_slug()
    return b.section(sid, f"""    <h2>{typo(b.e(h2))}</h2>
    <p class="intro">{typo(b.e(intro))}</p>
    <div class="cards">{cards(base, [found[s] for s in slugs])}</div>
    <a class="more" href="{b.href(base, HUB)}">Wszystkie poradniki →</a>""")


def crumbs(base: str, name: str | None) -> str:
    hub = (f'<li><a href="{b.href(base, HUB)}">Poradnik</a></li><li aria-current="page">{typo(b.e(name))}</li>' if name
           else '<li aria-current="page">Poradnik</li>')
    return f"""<nav class="wrap crumbs" aria-label="Okruszki">
  <ol><li><a href="{b.href(base)}">AWK Media</a></li>{hub}</ol>
</nav>"""


def breadcrumb_ld(url: str, name: str | None) -> dict:
    items = [{"@type": "ListItem", "position": 1, "name": "AWK Media", "item": f"{b.SITE}/"},
             {"@type": "ListItem", "position": 2, "name": "Poradnik", "item": f"{b.SITE}/{HUB}/"}]
    if name:
        items.append({"@type": "ListItem", "position": 3, "name": name, "item": url})
    return {"@type": "BreadcrumbList", "@id": f"{url}#breadcrumb", "itemListElement": items}


def faq_ld(faq: tuple) -> list[dict]:
    return [{"@type": "Question", "name": plain(q), "acceptedAnswer": {"@type": "Answer", "text": plain(a)}} for q, a in faq]


# ---------------------------------------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------------------------------------

def article_page(g: Guide) -> str:
    base = "../../"
    m = g.meta
    url = g.url
    body, toc = render_body(g.body, base)
    toc += [("pytania", "Najczęstsze pytania"), ("zrodla", "Źródła")]
    words = words_of(m["lead"], *g.tldr, *g.body, *(q + " " + a for q, a in g.faq))
    toc_html = "".join(f'<li><a href="#{i}">{inline(t, base)}</a></li>' for i, t in toc)
    tldr = "".join(f"<li>{inline(t, base)}</li>" for t in g.tldr)
    faq = "".join(f'<article class="item faq"><h3>{inline(q, base)}</h3><p>{inline(a, base)}</p></article>' for q, a in g.faq)
    sources = "".join(f"<li>{link(base, u, typo(b.e(t)))}</li>" for t, u in g.sources)
    related = [by_slug()[s] for s in g.items("related")]
    article = f"""<article>
  <header class="wrap art-head">
    <p class="kicker">{inline(m["kicker"], base)}</p>
    <h1>{inline(m["title"], base)}</h1>
    <p class="lead">{inline(m["lead"], base)}</p>
    <p class="byline">AWK Media · {reading_time(words)}</p>
    <section class="tldr" aria-labelledby="h-tldr"><h2 id="h-tldr">W skrócie</h2><ul>{tldr}</ul></section>
  </header>
  <div class="wrap art">
    <nav class="toc" aria-labelledby="h-toc"><p class="toc-h" id="h-toc">W tym poradniku</p><ul>{toc_html}</ul></nav>
    <div class="prose">
{body}
<h2 id="pytania">Najczęstsze pytania</h2>
<div class="faqs">{faq}</div>
<h2 id="zrodla">Źródła</h2>
<ul class="sources">{sources}</ul>
<p class="about">{inline(ABOUT, base)}</p>
    </div>
  </div>
</article>"""
    parts = [
        b.header(base, [("Poradnik", b.href(base, HUB)), ("Dla jakich firm", f"{b.href(base)}#branze")]),
        '<main id="tresc">',
        crumbs(base, m["crumb"]),
        article,
        b.section("czytaj-dalej", f"""    <h2>Przeczytaj też</h2>
    <div class="cards">{cards(base, related)}</div>"""),
        b.contact_section(m["source"], m["placeholder"]),
        "</main>",
        b.footer(base),
        b.script(m["source"]),
    ]
    image = f"{HUB}/{g.slug}/og.jpg"
    org = {"@id": f"{b.SITE}/#organization"}
    posting = {
        "@type": "BlogPosting",
        "@id": f"{url}#article",
        "headline": m["title"],
        "description": m["description"],
        "image": {"@type": "ImageObject", "url": f"{b.SITE}/{image}", "width": 1200, "height": 630},
        "datePublished": m["date"],
        "dateModified": m["modified"],
        "author": org,
        "publisher": org,
        "mainEntityOfPage": {"@id": f"{url}#webpage"},
        "isPartOf": {"@id": f"{b.SITE}/{HUB}/#webpage"},
        "inLanguage": "pl-PL",
        "articleSection": "Poradnik",
        "keywords": g.items("keywords"),
        "wordCount": words,
        "citation": [{"@type": "CreativeWork", "name": t, "url": u} for t, u in g.sources],
    }
    page = {
        "@type": ["WebPage", "FAQPage"],
        "@id": f"{url}#webpage",
        "url": url,
        "name": m["seo_title"],
        "description": m["description"],
        "inLanguage": "pl-PL",
        "isPartOf": {"@id": f"{b.SITE}/#website"},
        "breadcrumb": {"@id": f"{url}#breadcrumb"},
        "primaryImageOfPage": {"@type": "ImageObject", "url": f"{b.SITE}/{image}", "width": 1200, "height": 630},
        "datePublished": m["date"],
        "dateModified": m["modified"],
        "mainEntity": faq_ld(g.faq),
    }
    head = (f'<meta property="article:published_time" content="{m["date"]}">\n'
            f'<meta property="article:modified_time" content="{m["modified"]}">\n'
            f'<meta property="article:section" content="Poradnik">\n')
    return b.document(base=base, path=f"/{HUB}/{g.slug}/", title=m["seo_title"], description=m["description"],
                      og_description=m["description"], og_image=image, og_alt=f'{m["og_title"]}. Poradnik AWK Media',
                      graph=[b.ORG, b.WEBSITE, posting, page, breadcrumb_ld(url, m["crumb"])], body="\n".join(parts),
                      og_type="article", extra_head=head, extra_css=CSS)


def old_href(base: str, slug: str) -> str:
    # The preview holds only the pages of this generator; the older guides stay on the live site.
    return f"{b.SITE}/{HUB}/{slug}/" if b.PREVIEW else guide_href(base, slug)


def hub_page() -> str:
    base = "../"
    url = f"{b.SITE}/{HUB}/"
    old = "".join(f'<li><a href="{old_href(base, s)}">{typo(b.e(n))}</a><span>{typo(b.e(t))}</span></li>' for s, n, t in OLD)
    parts = [
        b.header(base, [("Poradniki", "#poradniki"), ("Dla gabinetów", "#gabinety"), ("Dla jakich firm", f"{b.href(base)}#branze")]),
        '<main id="tresc">',
        crumbs(base, None),
        f"""<header class="wrap art-head">
  <p class="kicker">Poradnik AWK Media</p>
  <h1>{typo(b.e(HUB_H1))}</h1>
  <p class="lead">{typo(b.e(HUB_LEAD))}</p>
</header>""",
        b.section("poradniki", f"""    <h2>Reklamy na Facebooku i&nbsp;Instagramie</h2>
    <p class="intro">{typo(b.e("Od pierwszej kampanii do raportu z kosztem klienta. Każdy poradnik zaczyna się od krótkiej odpowiedzi."))}</p>
    <div class="cards">{cards(base, guides())}</div>"""),
        b.section("gabinety", f"""    <h2>Starsze poradniki dla gabinetów</h2>
    <p class="intro">{typo(b.e("Pisaliśmy je dla klinik medycyny estetycznej: o zapytaniach pacjentów, przypomnieniach, nieobecnościach i recepcji AI."))}</p>
    <ul class="oldlist">{old}</ul>"""),
        b.contact_section("poradnik", "np. Studio Folia, oklejanie aut"),
        "</main>",
        b.footer(base),
        b.script("poradnik"),
    ]
    listed = [(g.url, g.meta["crumb"]) for g in guides()] + [(f"{b.SITE}/{HUB}/{s}/", n) for s, n, _ in OLD]
    image = f"{HUB}/og.jpg"
    page = {
        "@type": "CollectionPage",
        "@id": f"{url}#webpage",
        "url": url,
        "name": HUB_TITLE,
        "description": HUB_DESCRIPTION,
        "inLanguage": "pl-PL",
        "isPartOf": {"@id": f"{b.SITE}/#website"},
        "publisher": {"@id": f"{b.SITE}/#organization"},
        "breadcrumb": {"@id": f"{url}#breadcrumb"},
        "primaryImageOfPage": {"@type": "ImageObject", "url": f"{b.SITE}/{image}", "width": 1200, "height": 630},
        "dateModified": latest(),
        "mainEntity": {
            "@type": "ItemList",
            "itemListElement": [{"@type": "ListItem", "position": i, "url": u, "name": n} for i, (u, n) in enumerate(listed, 1)],
        },
    }
    return b.document(base=base, path=f"/{HUB}/", title=HUB_TITLE, description=HUB_DESCRIPTION,
                      og_description=HUB_DESCRIPTION, og_image=image, og_alt="Poradnik o reklamach na Facebooku dla firm usługowych. AWK Media",
                      graph=[b.ORG, b.WEBSITE, page, breadcrumb_ld(url, None)], body="\n".join(parts), extra_css=CSS)
