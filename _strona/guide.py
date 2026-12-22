#!/usr/bin/env python3
"""Generator of /poradnik/ on awkmedia.com (look "Raport"): the hub, the guides about Facebook and Instagram ads
(group "reklamy") and the guides for aesthetic clinics (group "gabinety").

Not run on its own: _strona/build.py calls it (main and sitemap) and lends it its helpers, styles, header, contact
form and footer. Sources: _strona/poradnik/<slug>.md, one file per guide, in the order of ORDER.
A guide of the group "reklamy" ends with the contact form (free overview of competitors' ads); a guide of the group
"gabinety" ends with a link to the AI receptionist demo (/demo-klinika/) and has no form.

Source format:
    ---
    key: value                 title (h1), seo_title, description, crumb, kicker, card, lead, source (form source or
    ...                        ?z= of the demo link, at most 24 characters [a-z0-9_-]), placeholder (group reklamy),
    ---                        group (reklamy | gabinety, default reklamy), og_kicker, og_title, og_points (" | "),
                               date, modified, related (", "), keywords (", ")
    # W skrócie                "- " points under the lead
    # Treść                    "## Heading {#id}", "### Heading", paragraphs, "- " lists and "1. " ordered lists
                               (continued by indented lines; numbers are not shown), "| a | b |" tables (first row =
                               header), "> " note, a paragraph starting with "Źródło:" (source of the statistic above),
                               "!! number | text | Źródło: ..." statistics (consecutive lines = one row),
                               "sms: caption | text" SMS templates with [data], [godzina], [telefon], [adres] to fill in,
                               {{wyniki}}, {{formularz:<detailing|meble|remonty>}}, {{kalkulator}};
                               inline **bold** and [text](url), url starting with "/" = page of this site
    # Pytania                  "## question" + answer (the same strings go to FAQPage JSON-LD)
    # Źródła                   "- title | url"

Copy rules as in build.py: no numbers except percentages, the cost of a lead in zł and the phone number; years only
in titles of sources; numbers describing a process in words; dates only in meta tags and JSON-LD.
"""
from __future__ import annotations

import math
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
    "jak-reklamuja-sie-studia-detailingowe",
    "skad-brac-zlecenia-remontowe",
    # group "gabinety"
    "wirtualna-recepcjonistka-ai",
    "jak-pozyskac-nowych-pacjentow",
    "pacjent-nie-przychodzi-na-wizyte",
    "sms-przypominajacy-o-wizycie",
]
GROUPS = ("reklamy", "gabinety")
REQUIRED = ("title", "seo_title", "description", "crumb", "kicker", "card", "lead", "source",
            "og_kicker", "og_title", "og_points", "date", "modified", "related", "keywords")
REQUIRED_ADS = ("placeholder",)  # the contact form at the end of an ads guide

# Pages of the live site that a preview does not hold: links to them stay absolute in a preview.
LIVE_ONLY = ("demo-klinika",)

HUB_TITLE = "Reklamy na Facebooku dla firm usługowych: poradnik AWK Media"
HUB_H1 = "Poradnik: reklamy na Facebooku i Instagramie dla firm usługowych"
HUB_DESCRIPTION = ("Poradnik o reklamach na Facebooku i Instagramie dla firm usługowych: koszty, reklama krok po kroku, "
                   "formularz kontaktowy, Biblioteka reklam i wybór agencji.")
HUB_LEAD = ("Ile kosztuje reklama, jak ją ustawić, jak zbudować formularz, który odsiewa ciekawskich, i jak sprawdzić "
            "reklamy konkurencji. Piszemy na podstawie naszych kampanii i dokumentacji Meta, a przy każdej liczbie "
            "podajemy źródło.")
ABOUT = ("Poradnik przygotował zespół [AWK Media](/). Prowadzimy reklamy na Facebooku, Instagramie, w Google i TikToku "
         "dla firm usługowych, "
         "a wnioski bierzemy z naszych kampanii i z dokumentacji Meta, do której linkujemy w źródłach.")
ABOUT_CLINIC = ("Poradnik przygotował zespół [AWK Media](/). Budujemy recepcję AI dla klinik medycyny estetycznej, "
                "a przy każdej liczbie podajemy źródło, do którego linkujemy na końcu.")
CLINIC_H2 = "Poradniki dla gabinetów"
CLINIC_INTRO = ("Dla klinik medycyny estetycznej: jak odzyskać zapytania pacjentek, ograniczyć nieobecności, "
                "pisać przypomnienia i sprawdzić recepcję AI.")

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

    @property
    def group(self) -> str:
        return self.meta.get("group", "reklamy")

    @property
    def clinic(self) -> bool:
        return self.group == "gabinety"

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
    group = meta.get("group", "reklamy")
    if group not in GROUPS:
        raise ValueError(f"{path.name}: group must be one of {GROUPS}")
    missing = [k for k in REQUIRED + (REQUIRED_ADS if group == "reklamy" else ()) if not meta.get(k)]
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


def group(name: str) -> tuple[Guide, ...]:
    return tuple(g for g in guides() if g.group == name)


def latest() -> str:
    return max(g.meta["modified"] for g in guides())


# ---------------------------------------------------------------------------------------------------------
# Text
# ---------------------------------------------------------------------------------------------------------

_BOLD = re.compile(r"\*\*(.+?)\*\*")
_MDLINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
_ABBR = re.compile(r"(?<![\w.])(np\.|m\.in\.|tzw\.|ok\.|tj\.|ws\.) ")


def site_href(base: str, url: str) -> str:
    """A url starting with "/" (page of this site, may carry ?query and #fragment) -> relative, preview-aware link."""
    rest, _, frag = url.partition("#")
    path, _, query = rest.partition("?")
    slug = path.strip("/")
    tail = ("?" + query if query else "") + ("#" + frag if frag else "")
    if b.PREVIEW and slug.split("/")[0] in LIVE_ONLY:
        return f"{b.SITE}/{slug}/{tail}"
    return b.href(base, slug) + tail


def demo_href(base: str, source: str, frag: str = "") -> str:
    """The AI receptionist demo, tagged with the guide's source (?z=)."""
    return site_href(base, f"/demo-klinika/?z={source}" + (f"#{frag}" if frag else ""))


def link(base: str, url: str, text: str) -> str:
    """Link; a url starting with "/" is a page of this site (relative to base, preview-aware)."""
    if url.startswith("/"):
        return f'<a href="{site_href(base, url)}">{text}</a>'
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


# GSM 03.38 basic set and extension table (an extension character takes two septets). One Polish letter switches
# the whole SMS to UCS-2: one part holds 70 characters instead of 160, longer texts go in parts of 67 / 153.
GSM_BASIC = set("@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?¡ABCDEFGHIJKLMNOPQRSTUVWXYZ"
                "ÄÖÑÜ§¿abcdefghijklmnopqrstuvwxyzäöñüà")
GSM_EXT = set("^{}\\[~]|€")
# Values used only to count the length of a template; the page shows the [fields] to fill in.
SMS_SAMPLE = {"[data]": "12.12", "[godzina]": "14:00", "[telefon]": "500 600 700", "[adres]": "ul. Przykładowa 5"}
SMS_FIELD = re.compile(r"\[(data|godzina|telefon|adres)\]")
PARTS = {1: "jeden SMS", 2: "dwie części", 3: "trzy części", 4: "cztery części"}


def sms_parts(text: str) -> tuple[int, bool]:
    """(parts, plain GSM alphabet) of a template once its fields hold typical values."""
    for field, value in SMS_SAMPLE.items():
        text = text.replace(field, value)
    if SMS_FIELD.search(text) or "[" in text:
        raise ValueError(f"unknown field in SMS template: {text}")
    if all(c in GSM_BASIC or c in GSM_EXT for c in text):
        units = sum(2 if c in GSM_EXT else 1 for c in text)
        return (1 if units <= 160 else math.ceil(units / 153)), True
    units = len(text.encode("utf-16-le")) // 2
    return (1 if units <= 70 else math.ceil(units / 67)), False


def sms_card(caption: str, text: str) -> str:
    """One template. No typographic spaces inside: a copied U+00A0 is outside the GSM alphabet and would make
    a one-part SMS a two-part one."""
    parts, gsm = sms_parts(text)
    body = SMS_FIELD.sub(r'<span class="fld">[\1]</span>', b.e(text))
    meta = f'{PARTS[parts]}, {"bez polskich znaków" if gsm else "z polskimi znakami"}'
    return (f'<figure class="sms"><figcaption>{typo(b.e(caption))}</figcaption>'
            f'<p class="sms-text">{body}</p><p class="sms-meta">{meta}</p></figure>')


def stat_card(line: str, base: str) -> str:
    num, text, *src = [x.strip() for x in line.split(" | ")]
    source = f'<p class="src">{inline(src[0], base)}</p>' if src else ""
    return f'<div class="pstat"><p class="num">{typo(b.e(num))}</p><p>{inline(text, base)}</p>{source}</div>'


CALC_FIELDS = [
    ("c-n", "Nowe zapytania w miesiącu, ze wszystkich kanałów", "", 'inputmode="numeric" min="0" step="1"',
     "Wpisz wynik z pierwszego kroku pomiaru."),
    ("c-p", "Zapytania bez odpowiedzi albo z odpowiedzią po czasie", "%", 'inputmode="decimal" min="0" max="100" step="1" value="30"',
     "30% to dolna granica strat, które ADA widziała w niektórych gabinetach."),
    ("c-c", "Obsłużone zapytania, które kończą się wizytą", "%", 'inputmode="decimal" min="0" max="100" step="1" value="30"',
     "Założenie. Sprawdź u siebie w drugim kroku pomiaru."),
    ("c-v", "Średnia wartość pierwszej wizyty", "zł", 'inputmode="numeric" min="0" step="10"',
     "Wpisz średnią ze swojego cennika."),
    ("c-r", "Wizyty jednej pacjentki w roku", "", 'inputmode="decimal" min="1" step="0.5"',
     "Zostaw puste, jeśli liczysz tylko pierwszą wizytę. Jeśli pacjentki wracają, wpisz średnią."),
]
CALC_OUT = [("o-q", "utraconych zapytań w miesiącu"), ("o-v", "wizyt, które mogły się odbyć"),
            ("o-m", "przychodu w miesiącu"), ("o-y", "przychodu w skali roku")]
CALC_JS = """<script>
(function () {
  var form = document.getElementById('calc');
  if (!form) return;
  var nf = new Intl.NumberFormat('pl-PL', { maximumFractionDigits: 0, useGrouping: 'always' });
  var num = function (id, max) {
    var raw = String(document.getElementById(id).value).replace(',', '.').trim();
    var v = parseFloat(raw);
    if (raw === '' || !isFinite(v) || v < 0) return null;
    return max ? Math.min(v, max) : v;
  };
  var put = function (id, text) { document.getElementById(id).textContent = text; };
  var update = function () {
    var n = num('c-n'), p = num('c-p', 100), c = num('c-c', 100), v = num('c-v'), r = num('c-r');
    var lost = n === null || p === null ? null : n * p / 100;
    var visits = lost === null || c === null ? null : lost * c / 100;
    var month = visits === null || v === null ? null : visits * v;
    var year = month === null ? null : month * 12 * Math.max(1, r === null ? 1 : r);
    put('o-q', lost === null ? '\\u2014' : nf.format(Math.round(lost)));
    put('o-v', visits === null ? '\\u2014' : nf.format(Math.round(visits)));
    put('o-m', month === null ? '\\u2014' : nf.format(Math.round(month / 10) * 10) + ' z\\u0142');
    put('o-y', year === null ? '\\u2014' : nf.format(Math.round(year / 10) * 10) + ' z\\u0142');
  };
  form.addEventListener('input', update);
  form.addEventListener('submit', function (event) { event.preventDefault(); });
  update();
})();
</script>"""


def calculator() -> str:
    """Lost inquiries -> visits -> revenue. Starts empty: the counts and the price come from the reader."""
    fields = []
    for fid, label, unit, attrs, hint in CALC_FIELDS:
        box = f'<input id="{fid}" type="number" {attrs} aria-describedby="{fid}-h">'
        if unit:
            box = f'<span class="unit">{box}<b aria-hidden="true">{unit}</b></span>'
        fields.append(f'<div class="cf"><label for="{fid}">{typo(b.e(label))}</label>{box}'
                      f'<small id="{fid}-h">{typo(b.e(hint))}</small></div>')
    out = "".join(f'<div><p class="num" id="{oid}">—</p><p>{typo(b.e(label))}</p></div>' for oid, label in CALC_OUT)
    return f"""<form class="card calc" id="calc" novalidate aria-label="Kalkulator utraconych zapytań">
  <p class="card-cap"><span>Kalkulator utraconych zapytań</span><span>wynik liczy się na bieżąco</span></p>
  <div class="calc-fields">{"".join(fields)}</div>
  <div class="calc-out" aria-live="polite">{out}</div>
  <p class="src">{typo("To przychód, a nie zysk. Wynik jest szacunkiem na Twoich założeniach, a nie obietnicą.")}</p>
</form>
{CALC_JS}"""


def component(name: str) -> str:
    if name == "wyniki":
        warszawa = {**b.WARSZAWA, "bars": [("Zgłoszenia z reklamy z cennikiem, po 24,64 zł za zgłoszenie", 60)]}
        return b.results_card([b.TROJMIASTO, warszawa], b.RESULTS_NOTE)
    if name.startswith("formularz:"):
        cap, questions = FORMS[name.split(":", 1)[1]]
        return b.form_card(questions, FORM_NOTE, ("Przykładowy formularz w reklamie", cap))
    if name == "kalkulator":
        return calculator()
    raise ValueError(f"unknown block {{{{{name}}}}}")


def render_body(lines: tuple, base: str) -> tuple[str, list[tuple[str, str]]]:
    out: list[str] = []
    toc: list[tuple[str, str]] = []
    para: list[str] = []
    items: list[str] = []
    rows: list[str] = []
    stats: list[str] = []
    sms: list[tuple[str, str]] = []
    kind = "ul"
    label = ""

    def flush() -> None:
        if para:
            text = " ".join(para)
            cls = ' class="src"' if text.startswith("Źródło:") else ""
            out.append(f"<p{cls}>{inline(text, base)}</p>")
            para.clear()
        if items:
            out.append(f"<{kind}>" + "".join(f"<li>{inline(i, base)}</li>" for i in items) + f"</{kind}>")
            items.clear()
        if rows:
            out.append(table(rows, label, base))
            rows.clear()
        if stats:
            out.append('<div class="pstats">' + "".join(stat_card(x, base) for x in stats) + "</div>")
            stats.clear()
        if sms:
            out.append('<div class="sms-grid">' + "".join(sms_card(c, t) for c, t in sms) + "</div>")
            sms.clear()

    def open_other(mine: list) -> None:
        """Close whatever block is open unless it is the one this line continues."""
        if any(buf for buf in (para, items, rows, stats, sms) if buf is not mine):
            flush()

    for raw in list(lines) + [""]:
        line = raw.rstrip()
        numbered = re.match(r"\d+\. ", line)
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
        elif line.startswith("- ") or numbered:
            new_kind = "ol" if numbered else "ul"
            open_other(items)
            if items and kind != new_kind:
                flush()
            kind = new_kind
            items.append(line.split(" ", 1)[1].strip())
        elif line.startswith("|"):
            open_other(rows)
            rows.append(line)
        elif line.startswith("!! "):
            open_other(stats)
            stats.append(line[3:].strip())
        elif line.startswith("sms: "):
            open_other(sms)
            caption, sep, text = line[5:].partition(" | ")
            if not sep:
                raise ValueError(f"SMS template without ' | ': {line}")
            sms.append((caption.strip(), text.strip()))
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
            open_other(para)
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
.prose>ul,.prose>ol{list-style:none;padding:0;margin-top:18px}
.prose>ul>li,.prose>ol>li{position:relative;padding-left:26px;margin-top:10px}
.prose>ul>li::before,.prose>ol>li::before{content:"";position:absolute;left:3px;top:.72em;width:8px;height:8px;background:var(--ink)}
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
.pstats{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,200px),1fr));gap:24px 28px;margin-top:32px}
.pstat{border-top:2px solid var(--ink);padding-top:16px}
.pstat .num{font-size:clamp(34px,3.6vw,44px)}
.pstat p+p{margin-top:8px;font-size:16px;line-height:1.5}
.pstat p.src{font-size:13px;line-height:1.45}
.sms-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:20px;margin-top:28px}
.sms{margin:0;display:flex;flex-direction:column;border:1px solid var(--ink);padding:16px 20px 14px}
.sms figcaption{padding-bottom:10px;border-bottom:1px solid var(--line);font-size:14px;font-weight:600;line-height:1.4;color:var(--ink)}
.sms-text{flex:1;margin-top:12px;font-size:16px;line-height:1.55;color:var(--ink)}
.fld{background:var(--hi);padding:0 2px;font-weight:600;-webkit-box-decoration-break:clone;box-decoration-break:clone}
.sms-meta{margin-top:12px;font-size:13px;color:var(--muted)}
.prose>form{margin-top:32px}
.calc-fields{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,280px),1fr));gap:22px 28px;margin-top:22px}
.cf label{font-size:15px;line-height:1.4}
.cf small{display:block;margin-top:6px;font-size:13px;line-height:1.45;color:var(--muted)}
.unit{position:relative;display:block}
.unit input{padding-right:44px}
.unit b{position:absolute;right:14px;top:50%;transform:translateY(-50%);font-weight:600;color:var(--muted);pointer-events:none}
.calc-out{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr));gap:20px 28px;margin-top:28px;padding-top:20px;border-top:2px solid var(--ink)}
.calc-out .num{font-size:clamp(30px,3vw,38px)}
.calc-out p+p{margin-top:6px;font-size:15px;line-height:1.4;color:var(--text)}
.calc>p.src{margin-top:18px}
.btn.line{background:transparent;color:#fff;box-shadow:inset 0 0 0 1px #fff}
.btn.line:hover{background:#fff;color:var(--ink)}"""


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
<p class="about">{inline(ABOUT_CLINIC if g.clinic else ABOUT, base)}</p>
    </div>
  </div>
</article>"""
    if g.clinic:
        top = b.header(base, [("Poradnik", b.href(base, HUB)), ("Dla gabinetów", b.href(base, HUB) + "#gabinety")],
                       ("Porozmawiaj z recepcją AI", demo_href(base, m["source"])))
        end, js = demo_section(base, m["source"]), ""
    else:
        top = b.header(base, [("Poradnik", b.href(base, HUB)), ("Dla jakich firm", f"{b.href(base)}#branze")])
        end, js = b.contact_section(m["source"], m["placeholder"]), b.script(m["source"])
    parts = [
        top,
        '<main id="tresc">',
        crumbs(base, m["crumb"]),
        article,
        b.section("czytaj-dalej", f"""    <h2>Przeczytaj też</h2>
    <div class="cards">{cards(base, related)}</div>"""),
        end,
        "</main>",
        b.footer(base),
    ] + ([js] if js else [])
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


DEMO_H2 = "Posłuchaj, jak brzmi recepcja AI"
DEMO_INTRO = ("Porozmawiaj w przeglądarce z pokazową recepcją AI Kliniki Demo. Zapytaj o cenę, poproś o termin "
              "i zobacz, co rano widzi recepcja.")


def demo_section(base: str, source: str) -> str:
    """End of a clinic guide: the AI receptionist demo instead of the ads contact form (no form, no script)."""
    return f"""<section class="dark" id="kontakt" aria-labelledby="h-kontakt">
  <div class="wrap pad">
    <h2 id="h-kontakt">{typo(b.e(DEMO_H2))}</h2>
    <p class="intro">{typo(b.e(DEMO_INTRO))}</p>
    <div class="cta-row">
      <a class="btn hi" href="{demo_href(base, source)}">Porozmawiaj z recepcją AI</a>
      <a class="btn line" href="{demo_href(base, source, "formularz")}">Policzmy to dla Twojej kliniki</a>
    </div>
    <div class="direct">
      <a href="tel:{b.PHONE_TEL}">+48&nbsp;{b.phone_html()}</a>
      <a href="mailto:{b.EMAIL}">{b.EMAIL}</a>
      <a href="{b.CALENDLY}" target="_blank" rel="noopener">Wolisz od razu porozmawiać? Wybierz termin</a>
    </div>
  </div>
</section>"""


def hub_page() -> str:
    base = "../"
    url = f"{b.SITE}/{HUB}/"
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
    <div class="cards">{cards(base, group("reklamy"))}</div>"""),
        b.section("gabinety", f"""    <h2>{typo(b.e(CLINIC_H2))}</h2>
    <p class="intro">{typo(b.e(CLINIC_INTRO))}</p>
    <div class="cards">{cards(base, group("gabinety"))}</div>"""),
        b.contact_section("poradnik", "np. Studio Folia, oklejanie aut"),
        "</main>",
        b.footer(base),
        b.script("poradnik"),
    ]
    listed = [(g.url, g.meta["crumb"]) for g in guides()]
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
