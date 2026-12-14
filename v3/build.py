#!/usr/bin/env python3
"""
Gerador do site SM6 v3 (somente biblioteca padrão do Python 3.9+).

Conteúdo em  v3/content/{site,pt,en}.json  →  HTML estático em  v3/dist/

Uso:
  python3 v3/build.py            # gera dist/ e roda as verificações
  python3 v3/build.py --og       # também regenera as imagens de compartilhamento (precisa do Chromium)
  python3 v3/build.py --revisar  # lista os pontos marcados com _revisar nos JSONs

Regras do conteúdo (JSON):
  - Texto pode ter marcação simples: <em>, <strong>, <i>, <br>.
  - "&" pode ser escrito direto (ex.: "FP&A"); o build converte para &amp;.
  - Chaves que começam com "_" são notas internas e nunca vão para o site.
"""
from __future__ import annotations

import html
import json
import re
import shutil
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent
CONTENT = ROOT / "content"
SRC = ROOT / "src"
DIST = ROOT / "dist"

NAVY, SLATE, PAPER, BRONZE, BRONZE_TXT, BRONZE_LT, ONNAVY, RULE, MUTED = (
    "#0F233C", "#3A414A", "#FAF9F6", "#A6895B", "#86693D", "#C2A878", "#C9D1DC", "#E3DED4", "#5E656F")

ALLOWED_TAGS = re.compile(r"</?(em|strong|i|br)\s*/?>")


# ---------------------------------------------------------------- helpers
def load(name: str) -> dict:
    return json.loads((CONTENT / f"{name}.json").read_text(encoding="utf-8"))


def t(s: str) -> str:
    """Texto com marcação inline permitida: escapa &, < e > fora das tags liberadas."""
    s = re.sub(r"&(?![a-zA-Z]+;|#\d+;|#x[0-9a-fA-F]+;)", "&amp;", s)
    # reconstrói a string escapando < e > só no texto fora das tags liberadas
    out, i = [], 0
    for m in ALLOWED_TAGS.finditer(s):
        out.append(s[i:m.start()].replace("<", "&lt;").replace(">", "&gt;"))
        out.append(m.group(0))
        i = m.end()
    out.append(s[i:].replace("<", "&lt;").replace(">", "&gt;"))
    return "".join(out)


def a(s: str) -> str:
    """Valor de atributo: remove tags e escapa."""
    return html.escape(re.sub(r"<[^>]+>", "", s), quote=True)


def strip_notes(obj):
    if isinstance(obj, dict):
        return {k: strip_notes(v) for k, v in obj.items() if not k.startswith("_")}
    if isinstance(obj, list):
        return [strip_notes(v) for v in obj]
    return obj


def collect_notes(obj, path="") -> list[tuple[str, str]]:
    notes = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            p = f"{path}.{k}" if path else k
            if k.startswith("_revisar"):
                notes.append((p, v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)))
            else:
                notes += collect_notes(v, p)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            notes += collect_notes(v, f"{path}[{i}]")
    return notes


# ---------------------------------------------------------------- previews (SVG estáticos)
def svg_pnl(L: dict) -> str:
    r = L["rows"]
    rows = [(r[0], "100,0", "100,0", False), (r[1], "(62,4)", "(61,2)", True),
            (r[2], "37,6", "38,8", True), (r[3], "(24,0)", "(24,0)", False)]
    y, body = 74, []
    for i, (lbl, b, d, hi) in enumerate(rows):
        w = ' font-weight="600" fill="%s"' % NAVY if hi else ""
        body.append(f'<text x="0" y="{y}"{w if i == 2 else ""}>{t(lbl)}</text>'
                    f'<text x="268" y="{y}" text-anchor="end">{b}</text>'
                    f'<text x="400" y="{y}" text-anchor="end"{w}>{d}</text>')
        body.append(f'<line x1="0" y1="{y + 17}" x2="400" y2="{y + 17}" stroke="{RULE}"/>')
        y += 46
    svg = f'''<svg viewBox="0 0 400 300" role="img" aria-label="{a(L["aria"])}">
<g font-family="Inter, sans-serif" font-size="15" fill="{SLATE}" style="font-variant-numeric:tabular-nums">
<text x="0" y="20" font-size="11" font-weight="600" letter-spacing="1.6" fill="{MUTED}">{t(L["head"])}</text>
<text x="268" y="20" font-size="11" font-weight="600" letter-spacing="1.6" fill="{MUTED}" text-anchor="end">{t(L["before"])}</text>
<text x="400" y="20" font-size="11" font-weight="600" letter-spacing="1.6" fill="{MUTED}" text-anchor="end">{t(L["after"])}</text>
<line x1="0" y1="34" x2="400" y2="34" stroke="{NAVY}"/>
{"".join(body)}
<rect x="0" y="246" width="400" height="50" fill="{NAVY}"/>
<text x="14" y="277" font-weight="700" fill="#FFFFFF" letter-spacing="1">{t(L["total"])}</text>
<text x="268" y="277" text-anchor="end" fill="{ONNAVY}">13,6</text>
<text x="386" y="277" text-anchor="end" fill="{BRONZE_LT}" font-weight="700">14,8 ▲</text>
</g></svg>'''
    return re.sub(r"(\d),(\d)", r"\1" + L.get("decimal", ",") + r"\2", svg)


def svg_pipeline(L: dict) -> str:
    b = L["boxes"]
    pos = [(0, 20), (142, 20), (284, 20), (284, 190), (142, 190), (0, 190)]
    out = []
    for i, ((x, y), (l1, l2)) in enumerate(zip(pos, b)):
        dark = i == 5
        stroke = BRONZE if i == 3 else NAVY
        out.append(f'<rect x="{x}" y="{y}" width="116" height="78" fill="{NAVY if dark else "#FFFFFF"}" stroke="{stroke}" stroke-width="{1.5 if i == 3 else 1}"/>')
        out.append(f'<text x="{x + 58}" y="{y + 36}" font-weight="600" fill="{"#FFFFFF" if dark else NAVY}">{t(l1)}</text>')
        out.append(f'<text x="{x + 58}" y="{y + 57}" class="sub" font-size="12" fill="{ONNAVY if dark else SLATE}">{t(l2)}</text>')
    arrows = [(118, 59, 139, 59), (260, 59, 281, 59), (342, 100, 342, 186), (282, 229, 261, 229), (140, 229, 119, 229)]
    arr = "".join(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}"/>' for x1, y1, x2, y2 in arrows)
    return f'''<svg viewBox="0 0 400 290" role="img" aria-label="{a(L["aria"])}">
<defs><marker id="arw" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L10 5L0 10z" fill="{BRONZE}"/></marker></defs>
<g font-family="Inter, sans-serif" font-size="13.5" text-anchor="middle">{"".join(out)}</g>
<g stroke="{BRONZE}" stroke-width="1.6" marker-end="url(#arw)">{arr}</g>
</svg>'''


def svg_cash(L: dict) -> str:
    heights = [100, 118, 90, 130, 112, 80, 100, 138, 122, 152, 132, 160]
    bars, labels = [], []
    for i, h in enumerate(heights):
        x = 6 + i * 33
        if i < 4:
            bars.append(f'<rect x="{x}" y="{250 - h}" width="22" height="{h}" fill="{NAVY}"/>')
        else:
            bars.append(f'<rect x="{x}" y="{250 - h}" width="22" height="{h}" fill="{PAPER}" stroke="{BRONZE}" stroke-width="1.5"/>')
        labels.append(f'<text x="{x + 11}" y="272" text-anchor="middle">{L["week"]}{i + 1}</text>')
    return f'''<svg viewBox="0 0 400 285" role="img" aria-label="{a(L["aria"])}">
<g font-family="Inter, sans-serif" font-size="12" fill="{MUTED}">
<text x="0" y="16" font-size="11" font-weight="600" letter-spacing="1.6">{t(L["head"])}</text>
<g transform="translate(0,32)">
<rect x="0" y="0" width="11" height="11" fill="{NAVY}"/><text x="17" y="10">{t(L["actual"])}</text>
<rect x="104" y="0" width="11" height="11" fill="none" stroke="{BRONZE}" stroke-width="1.5"/><text x="121" y="10">{t(L["forecast"])}</text>
<line x1="208" y1="5.5" x2="226" y2="5.5" stroke="{BRONZE_TXT}" stroke-dasharray="3 3"/><text x="232" y="10">{t(L["min"])}</text>
</g>
{"".join(bars)}
<line x1="0" y1="250" x2="400" y2="250" stroke="{NAVY}"/>
<line x1="0" y1="180" x2="400" y2="180" stroke="{BRONZE_TXT}" stroke-dasharray="4 4"/>
{"".join(labels)}
</g></svg>'''


def svg_bars(L: dict) -> str:
    """Barras horizontais indexadas (antes = 100) para resultados de redução."""
    rows = [(r["label"], r["after"]) for r in L["rows"]]
    out, y = [], 70
    for lbl, after in rows:
        out.append(f'<text x="0" y="{y}" font-weight="600" fill="{NAVY}">{t(lbl)}</text>')
        out.append(f'<rect x="0" y="{y + 10}" width="{3.4 * 100:.0f}" height="16" fill="{MUTED}" fill-opacity=".55"/>'
                   f'<text x="400" y="{y + 23}" text-anchor="end">100</text>')
        out.append(f'<rect x="0" y="{y + 32}" width="{3.4 * after:.0f}" height="16" fill="{NAVY}"/>'
                   f'<text x="400" y="{y + 45}" text-anchor="end" font-weight="700" fill="{BRONZE_TXT}">{after}</text>')
        y += 78
    return f'''<svg viewBox="0 0 400 {60 + 78 * len(rows)}" role="img" aria-label="{a(L["aria"])}">
<g font-family="Inter, sans-serif" font-size="13" fill="{SLATE}" style="font-variant-numeric:tabular-nums">
<text x="0" y="16" font-size="11" font-weight="600" letter-spacing="1.6" fill="{MUTED}">{t(L["head"])}</text>
<g transform="translate(0,30)"><rect x="0" y="0" width="11" height="11" fill="{MUTED}" fill-opacity=".55"/><text x="17" y="10" font-size="12">{t(L["before"])}</text>
<rect x="104" y="0" width="11" height="11" fill="{NAVY}"/><text x="121" y="10" font-size="12">{t(L["after"])}</text></g>
{"".join(out)}
</g></svg>'''


PREVIEWS = {"pnl": svg_pnl, "pipeline": svg_pipeline, "cash": svg_cash, "bars": svg_bars}


# miniaturas esquemáticas do Laboratório (sem texto, para servir aos dois idiomas)
def thumb_agents() -> str:
    lines = "".join(f'<line x1="58" y1="{y}" x2="128" y2="80"/>' for y in (36, 80, 124))
    nodes = "".join(f'<circle cx="46" cy="{y}" r="12" fill="#FFFFFF"/>' for y in (36, 80, 124))
    doc = "".join(f'<line x1="146" y1="{y}" x2="{w}" y2="{y}" stroke="{MUTED}" stroke-width="3"/>' for y, w in ((62, 186), (74, 196), (86, 180), (98, 192)))
    return f'''<svg viewBox="0 0 240 160" aria-hidden="true"><g stroke="{NAVY}" stroke-width="1.6" fill="none">{lines}{nodes}
<rect x="132" y="44" width="76" height="72" fill="#FFFFFF"/></g>{doc}
<circle cx="206" cy="116" r="15" fill="{BRONZE}"/><path d="M199 116l5 5 9-10" stroke="#FFFFFF" stroke-width="2.4" fill="none"/></svg>'''


def thumb_consign() -> str:
    books = "".join(f'<rect x="{x}" y="{y}" width="40" height="9" fill="{c}"/>' for x, y, c in ((30, 92, NAVY), (34, 81, MUTED), (28, 70, NAVY), (33, 59, MUTED)))
    return f'''<svg viewBox="0 0 240 160" aria-hidden="true">
<defs><marker id="ta" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0L10 5L0 10z" fill="{NAVY}"/></marker>
<marker id="tb" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0L10 5L0 10z" fill="{BRONZE}"/></marker></defs>
{books}<line x1="22" y1="102" x2="80" y2="102" stroke="{NAVY}" stroke-width="1.6"/>
<g fill="none" stroke="{NAVY}" stroke-width="1.6"><rect x="164" y="56" width="52" height="46" fill="#FFFFFF"/><path d="M160 56l8-16h44l8 16"/><line x1="184" y1="102" x2="184" y2="80"/><line x1="196" y1="102" x2="196" y2="80"/></g>
<line x1="88" y1="66" x2="152" y2="66" stroke="{NAVY}" stroke-width="1.6" marker-end="url(#ta)"/>
<line x1="152" y1="92" x2="88" y2="92" stroke="{BRONZE}" stroke-width="1.6" stroke-dasharray="5 4" marker-end="url(#tb)"/>
<g stroke="{MUTED}" stroke-width="3"><line x1="40" y1="128" x2="200" y2="128"/></g><circle cx="120" cy="128" r="6" fill="{BRONZE}"/></svg>'''


def thumb_radar() -> str:
    rings = "".join(f'<circle cx="120" cy="80" r="{r}"/>' for r in (22, 44, 66))
    dots = "".join(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}"/>' for x, y, r, c in ((150, 52, 5, BRONZE), (92, 104, 4, NAVY), (164, 96, 4, NAVY), (104, 46, 3, MUTED)))
    return f'''<svg viewBox="0 0 240 160" aria-hidden="true"><path d="M120 80L120 14A66 66 0 0 1 177 47Z" fill="{BRONZE}" fill-opacity=".22"/>
<g fill="none" stroke="{NAVY}" stroke-width="1.4">{rings}<line x1="54" y1="80" x2="186" y2="80" stroke-opacity=".35"/><line x1="120" y1="14" x2="120" y2="146" stroke-opacity=".35"/></g>
<line x1="120" y1="80" x2="177" y2="47" stroke="{BRONZE}" stroke-width="1.8"/>{dots}</svg>'''


THUMBS = {"agents": thumb_agents, "consign": thumb_consign, "radar": thumb_radar}


# ---------------------------------------------------------------- page parts
def head(S, C, *, title, description, prefix, canonical, alternates, noindex, og_image, og_title, og_desc):
    robots = "noindex, nofollow" if noindex else "index, follow"
    alt = "\n".join(f'  <link rel="alternate" hreflang="{hl}" href="{href}">' for hl, href in alternates)
    return f'''<!DOCTYPE html>
<html lang="{C["lang"]}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{a(title)}</title>
  <meta name="description" content="{a(description)}">
  <meta name="robots" content="{robots}">
  <meta name="theme-color" content="{NAVY}">
  <meta name="color-scheme" content="light dark">
  <script>try{{var m=localStorage.getItem("sm6-theme");if(m==="dark"||m==="light")document.documentElement.setAttribute("data-theme",m);}}catch(e){{}}</script>
  <link rel="canonical" href="{canonical}">
{alt}
  <meta property="og:type" content="website">
  <meta property="og:locale" content="{C["og_locale"]}">
  <meta property="og:site_name" content="{a(S["company"] if C["lang"] == "pt-BR" else S["company_en"])}">
  <meta property="og:title" content="{a(og_title)}">
  <meta property="og:description" content="{a(og_desc)}">
  <meta property="og:url" content="{canonical}">
  <meta property="og:image" content="{og_image}">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta name="twitter:card" content="summary_large_image">
  <link rel="icon" type="image/svg+xml" href="{prefix}assets/favicon.svg">
  <link rel="preload" href="{prefix}assets/fonts/newsreader-latin.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="preload" href="{prefix}assets/fonts/inter-latin.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="stylesheet" href="{prefix}assets/style.css">'''


def brand(S, C, cls=""):
    return (f'<span class="brand{cls}"><span class="wm">{t(S["wordmark"])}</span>'
            f'<span class="sub">{t(C["subtitle"])}</span></span>')


def render_home(S, C, *, prefix, url, other_url, other_lang):
    U = C["ui"]
    company = S["company"] if C["lang"] == "pt-BR" else S["company_en"]
    wa = f'https://wa.me/{S["whatsapp"]}?text={quote(C["contact"]["whatsapp_text"])}'
    alternates = ([("pt-BR", url), ("en", other_url), ("x-default", url)] if C["lang"] == "pt-BR"
                  else [("pt-BR", other_url), ("en", url), ("x-default", other_url)])
    og = f'{S["site_url"]}/assets/og-{"pt" if C["lang"] == "pt-BR" else "en"}.png'

    jsonld = {
        "@context": "https://schema.org", "@type": "ProfessionalService",
        "name": company, "url": url, "description": re.sub(r"<[^>]+>", "", C["meta"]["description"]),
        "email": S["email"], "telephone": S["phone_e164"],
        "address": {"@type": "PostalAddress", "addressLocality": "São Paulo", "addressRegion": "SP", "addressCountry": "BR"},
        "areaServed": "BR",
        "founder": {"@type": "Person", "name": S["founder_name"]},
        "serviceType": [s["name"] for s in C["services"]["items"]],
    }
    if S.get("linkedin"):
        jsonld["sameAs"] = [S["linkedin"]]
        jsonld["founder"]["sameAs"] = [S["linkedin"]]

    out = [head(S, C, title=C["meta"]["title"], description=C["meta"]["description"], prefix=prefix,
                canonical=url, alternates=alternates, noindex=S["preview"], og_image=og,
                og_title=C["meta"]["og_title"], og_desc=C["meta"]["og_description"])]
    out.append(f'  <script type="application/ld+json">{json.dumps(jsonld, ensure_ascii=False)}</script>\n</head>\n<body>')
    out.append(f'<a class="skip" href="#conteudo">{t(U["skip"])}</a>')

    # header
    nav = "".join(f'<a href="{n["href"]}">{t(n["label"])}</a>' for n in U["nav"])
    other_hl = "en" if C["lang"] == "pt-BR" else "pt-BR"
    out.append(f'''
<header class="nav">
  <div class="wrap">
    <a href="#topo" aria-label="{a(U["home_aria"])}">{brand(S, C)}</a>
    <nav class="links" id="navlinks" aria-label="{a(U["nav_label"])}">
      {nav}
      <a href="{other_lang}" class="lang" hreflang="{other_hl}" lang="{other_hl}" aria-label="{a(U["lang_aria"])}">{t(U["lang_label"])}</a>
      <a href="#contato" class="cta">{t(U["cta"])}</a>
    </nav>
    <button class="theme-toggle" id="theme" type="button" aria-label="{a(U["theme_aria"])}" aria-pressed="false">
      <svg class="i-moon" viewBox="0 0 24 24" aria-hidden="true"><path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/></svg>
      <svg class="i-sun" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4.2"/><path d="M12 2.5v2.5M12 19v2.5M2.5 12H5M19 12h2.5M5.3 5.3l1.8 1.8M16.9 16.9l1.8 1.8M5.3 18.7l1.8-1.8M16.9 7.1l1.8-1.8"/></svg>
    </button>
    <button class="burger" id="burger" aria-label="{a(U["menu_open"])}" aria-expanded="false" aria-controls="navlinks"><span></span><span></span><span></span></button>
  </div>
</header>
<main id="conteudo">''')

    # hero
    H = C["hero"]
    summary = "".join(f'<div><dt>{t(s["k"])}</dt><dd>{t(s["v"])}</dd></div>' for s in H["summary"])
    out.append(f'''
<section class="hero" id="topo">
  <div class="wrap hero-grid">
    <div>
      <p class="eyebrow">{t(H["eyebrow"])}</p>
      <h1>{t(H["h1"])}</h1>
      <p class="lead">{t(H["lead"])}</p>
      <div class="actions">
        <a href="#contato" class="btn btn-light">{t(H["cta_primary"])} <span aria-hidden="true">→</span></a>
        <a href="#como-funciona" class="btn btn-outline-light">{t(H["cta_secondary"])}</a>
      </div>
    </div>
    <aside class="summary" aria-label="{a(H["summary_title"])}">
      <p class="summary-title">{t(H["summary_title"])}</p>
      <dl>{summary}</dl>
    </aside>
  </div>
</section>''')

    def sec_open(D, sid, extra=""):
        return f'''
<section class="sec{extra}" id="{sid}" aria-labelledby="{sid}-t">
  <div class="wrap sec-grid">
    <div class="rail"><span class="num">{t(D["num"])}</span><span class="rail-label">{t(D["eyebrow"])}</span></div>
    <div class="sec-body">
      <h2 id="{sid}-t">{t(D["title"])}</h2>'''

    sec_close = "\n    </div>\n  </div>\n</section>"

    # 01 triggers
    T = C["triggers"]
    cards = "".join(f'''
        <article class="trigger"><span class="tn">{i + 1:02d}</span><h3>{t(it["title"])}</h3><p>{t(it["text"])}</p>
          <p class="front"><span>{t(T["front_label"])}:</span> {t(it["front"])}</p></article>''' for i, it in enumerate(T["items"]))
    out.append(sec_open(T, "quando") + f'\n      <p class="intro">{t(T["intro"])}</p>\n      <div class="triggers">{cards}\n      </div>' + sec_close)

    # 02 services
    Sv = C["services"]
    head_row = "".join(f'<span>{t(c)}</span>' for c in Sv["cols"])
    rows = "".join(f'''
        <article class="svc"><h3>{t(s["name"])}</h3><p>{t(s["what"])}</p>
          <ul>{"".join(f"<li>{t(d)}</li>" for d in s["deliverables"])}</ul></article>''' for s in Sv["items"])
    out.append(sec_open(Sv, "servicos") + f'\n      <p class="intro">{t(Sv["intro"])}</p>\n      <div class="svc-table"><div class="svc-head" aria-hidden="true">{head_row}</div>{rows}\n      </div>' + sec_close)

    # 03 process
    P = C["process"]
    steps = "".join(f'''
        <li class="step"><span class="sn">{i + 1:02d}</span><h3>{t(s["title"])}</h3><p class="time">{t(s["time"])}</p><p>{t(s["text"])}</p></li>''' for i, s in enumerate(P["steps"]))
    formats = "".join(f'<div><h4>{t(f["name"])}</h4><p>{t(f["text"])}</p></div>' for f in P["formats"])
    principles = "".join(f'<div><h4>{t(p["title"])}</h4><p>{t(p["text"])}</p></div>' for p in P["principles"])
    out.append(sec_open(P, "como-funciona") + f'''
      <ol class="steps">{steps}
      </ol>
      <div class="sub-block"><h3 class="mini">{t(P["formats_title"])}</h3><div class="formats">{formats}</div></div>
      <div class="sub-block"><h3 class="mini">{t(P["principles_title"])}</h3><div class="principles">{principles}</div></div>''' + sec_close)

    # 04 cases
    K = C["cases"]
    lab = K["labels"]
    cases = []
    for i, c in enumerate(K["items"]):
        L = C["preview"][c["preview"]]
        cases.append(f'''
        <article class="case">
          <div class="case-main">
            <p class="metric"><strong>{t(c["metric"])}</strong><span>{t(c["metric_label"])}</span></p>
            <h3>{t(c["title"])}</h3>
            <dl class="car">
              <div><dt>{t(lab["context"])}</dt><dd>{t(c["context"])}</dd></div>
              <div><dt>{t(lab["action"])}</dt><dd>{t(c["action"])}</dd></div>
              <div><dt>{t(lab["result"])}</dt><dd>{t(c["result"])}</dd></div>
            </dl>
          </div>
          <figure class="case-fig">{PREVIEWS[c["preview"]](L)}<figcaption>{t(lab["illustrative"])} · {t(L["cap"])}</figcaption></figure>
        </article>''')
    out.append(sec_open(K, "cases") + f'\n      <p class="intro">{t(K["intro"])}</p>\n      <div class="cases">{"".join(cases)}\n      </div>\n      <p class="note">{t(K["note"])}</p>\n      <p class="cases-cta"><a class="btn btn-dark" href="#contato">{t(C["ui"]["cta"])} <span aria-hidden="true">→</span></a></p>' + sec_close)

    # 05 about
    A = C["about"]
    photo = (f'<img src="{prefix}assets/{a(S["founder_photo"])}" alt="{a(A["photo_alt"])}" width="320" height="320">'
             if S.get("founder_photo") else f'<span class="initials" aria-hidden="true">{t(S["founder_initials"])}</span>')
    links = [f'<a class="link" href="{C["resume"]["file"]}">{t(A["resume_label"])} →</a>']
    if S.get("linkedin"):
        links.append(f'<a class="link" href="{a(S["linkedin"])}" target="_blank" rel="noopener">{t(A["linkedin_label"])} ↗</a>')
    linkedin = f'<p class="person-links">{"".join(links)}</p>'
    def lst(items):
        rows = []
        for x in items:
            detail = f'<span class="d">{t(x["d"])}</span>' if x.get("d") else ""
            rows.append(f'<li><span class="t">{t(x["t"])}</span>{detail}</li>')
        return "".join(rows)

    bio = "".join(f"<p>{t(p)}</p>" for p in A["bio"])
    out.append(sec_open(A, "quem-conduz") + f'''
      <div class="person">
        <div class="photo">{photo}</div>
        <div class="person-text">
          <p class="person-name">{t(S["founder_name"])}</p>
          <p class="person-role">{t(A["role"])} · {t(company)}</p>
          {bio}
          {linkedin}
        </div>
      </div>
      <div class="cv">
        <div><h3 class="mini">{t(A["career_title"])}</h3><ul class="cv-list">{lst(A["career"])}</ul></div>
        <div><h3 class="mini">{t(A["education_title"])}</h3><ul class="cv-list">{lst(A["education"])}</ul></div>
      </div>''' + sec_close)

    # 06 ventures (projetos próprios em andamento) — opcional
    V = C.get("ventures")
    if V:
        items = V["items"]
        feat, rest = items[0], items[1:]
        thumb = lambda v: THUMBS[v["thumb"]]() if v.get("thumb") in THUMBS else ""
        featured = f'''
      <article class="lab-feat">
        <figure class="lab-thumb">{thumb(feat)}</figure>
        <div class="lab-body">
          <p class="lab-status">{t(feat["status"])}</p>
          <h3>{t(feat["name"])}</h3>
          <p class="lab-tag">{t(feat["tagline"])}</p>
          <p>{t(feat["text"])}</p>
          <p class="lab-link"><span>{t(V["link_label"])}:</span> {t(feat["link"])}</p>
        </div>
      </article>'''
        rows = "".join(f'''
        <li class="lab-row">
          <figure class="lab-thumb sm">{thumb(v)}</figure>
          <div class="lab-body">
            <h3>{t(v["name"])} <span class="lab-tag">· {t(v["tagline"])}</span></h3>
            <p>{t(v["text"])}</p>
            <p class="lab-link"><span>{t(V["link_label"])}:</span> {t(v["link"])}</p>
          </div>
          <p class="lab-status">{t(v["status"])}</p>
        </li>''' for v in rest)
        more = f'\n      <h3 class="mini lab-more">{t(V["more_label"])}</h3>\n      <ul class="lab-list">{rows}\n      </ul>' if rest else ""
        out.append(sec_open(V, "projetos") + f'\n      <p class="intro">{t(V["intro"])}</p>{featured}{more}\n      <p class="note">{t(V["note"])}</p>' + sec_close)

    # 07 faq
    F = C["faq"]
    faqs = "".join(f'<details><summary>{t(q["q"])}</summary><p>{t(q["a"])}</p></details>' for q in F["items"])
    out.append(sec_open(F, "faq") + f'\n      <div class="faq">{faqs}</div>' + sec_close)

    # 08 contact
    K2 = C["contact"]
    Fm = K2["form"]
    topics = "".join(f'<option>{t(x)}</option>' for x in Fm["topics"])
    form_on = S.get("form_active", True)
    direct = "" if form_on else f'''
          <div class="direct">
            <a class="btn btn-dark" href="mailto:{a(S["email"])}">{t(K2["btn_email"])} <span aria-hidden="true">→</span></a>
            <a class="btn btn-line" href="{a(wa)}" target="_blank" rel="noopener">{t(K2["btn_whatsapp"])}</a>
          </div>'''
    out.append(sec_open(K2, "contato", " contact") + f'''
      <div class="contact-grid{"" if form_on else " no-form"}">
        <div>
          <p class="intro">{t(K2["intro"])}</p>
          <ul class="channels">
            <li><span class="k">{t(K2["email_label"])}</span><a href="mailto:{a(S["email"])}">{t(S["email"])}</a></li>
            <li><span class="k">{t(K2["whatsapp_label"])}</span><a href="{a(wa)}" target="_blank" rel="noopener">{t(S["phone_display"])}</a></li>
            <li><span class="k">{t(K2["location_label"])}</span><span>{t(K2["location"])}</span></li>
          </ul>{direct}
        </div>
        {"" if form_on else "<!-- formulário oculto (form_active: false)"}<form class="form" action="{a(S["form_endpoint"])}" method="POST">
          <input type="hidden" name="_subject" value="{a(Fm["subject"])}">
          <input type="hidden" name="_next" value="{S["site_url"]}/{"" if C["lang"] == "pt-BR" else "en/"}{C["thanks"]["file"]}">
          <input type="hidden" name="_template" value="table">
          <input type="text" name="_honey" class="hp" tabindex="-1" autocomplete="off" aria-hidden="true">
          <div class="row2">
            <div class="field"><label for="f-name">{t(Fm["name"])}</label><input id="f-name" name="nome" autocomplete="name" required></div>
            <div class="field"><label for="f-company">{t(Fm["company"])}</label><input id="f-company" name="empresa" autocomplete="organization"></div>
          </div>
          <div class="row2">
            <div class="field"><label for="f-role">{t(Fm["role"])}</label><input id="f-role" name="cargo" autocomplete="organization-title"></div>
            <div class="field"><label for="f-email">{t(Fm["email"])}</label><input id="f-email" type="email" name="email" autocomplete="email" required></div>
          </div>
          <div class="field"><label for="f-topic">{t(Fm["topic"])}</label><select id="f-topic" name="assunto">{topics}</select></div>
          <div class="field"><label for="f-msg">{t(Fm["message"])}</label><textarea id="f-msg" name="mensagem" placeholder="{a(Fm["message_placeholder"])}" required></textarea></div>
          <p class="privacy">{t(Fm["privacy"])}</p>
          <button type="submit" class="btn btn-dark">{t(Fm["submit"])} <span aria-hidden="true">→</span></button>
        </form>{"" if form_on else " -->"}
      </div>''' + sec_close)

    out.append("\n</main>")
    out.append(footer(S, C, company))
    out.append('''
<script>
(function(){
  var b=document.getElementById('burger'), l=document.getElementById('navlinks');
  function set(o){l.classList.toggle('open',o);b.setAttribute('aria-expanded',o?'true':'false');}
  b.addEventListener('click',function(){set(!l.classList.contains('open'));});
  l.addEventListener('click',function(e){if(e.target.closest('a'))set(false);});
  document.addEventListener('keydown',function(e){if(e.key==='Escape')set(false);});
  var r=document.documentElement, tb=document.getElementById('theme'), mq=window.matchMedia('(prefers-color-scheme: dark)');
  function cur(){return r.getAttribute('data-theme')||(mq.matches?'dark':'light');}
  function sync(){tb.setAttribute('aria-pressed',cur()==='dark'?'true':'false');}
  tb.addEventListener('click',function(){var n=cur()==='dark'?'light':'dark';r.setAttribute('data-theme',n);try{localStorage.setItem('sm6-theme',n);}catch(e){}sync();});
  if(mq.addEventListener)mq.addEventListener('change',sync);
  sync();
})();
</script>
</body>
</html>
''')
    return "\n".join(out)


def render_resume(S, C, *, prefix, url, home_href, other_url):
    R = C["resume"]
    company = S["company"] if C["lang"] == "pt-BR" else S["company_en"]
    og = f'{S["site_url"]}/assets/og-{"pt" if C["lang"] == "pt-BR" else "en"}.png'
    hd = head(S, C, title=R["meta_title"], description=R["meta_description"], prefix=prefix, canonical=url,
              alternates=[], noindex=S["preview"], og_image=og, og_title=R["meta_title"], og_desc=R["meta_description"])
    # O currículo é uma peça clara e imprimível, independente da preferência de tema
    # escolhida para o restante do site.
    hd = hd.replace('<meta name="color-scheme" content="light dark">',
                    '<meta name="color-scheme" content="light">')
    hd = hd.replace('  <script>try{var m=localStorage.getItem("sm6-theme");if(m==="dark"||m==="light")document.documentElement.setAttribute("data-theme",m);}catch(e){}</script>\n', '')

    def bullets(items):
        return '<ul class="rs-bullets">' + "".join(f"<li>{t(b)}</li>" for b in items) + "</ul>"

    jobs = []
    for j in R["jobs"]:
        body = bullets(j["bullets"]) if j.get("bullets") else ""
        for r in j.get("roles", []):
            body += (f'<div class="rs-sub"><span class="rs-sub-name">{t(r["name"])}</span>'
                     f'<span class="rs-sub-period">{t(r["period"])}</span></div>{bullets(r["bullets"])}')
        jobs.append(f'''
        <div class="rs-job">
          <div class="rs-job-head"><h3>{t(j["co"])}</h3><span class="rs-period">{t(j["period"])}</span></div>
          <p class="rs-role">{t(j["role"])}</p>{body}
        </div>''')
    skills = "".join(
        f'<div class="rs-group"><p class="rs-label">{t(g["label"])}</p><div class="rs-tags">'
        + "".join(f'<span class="rs-tag">{t(x)}</span>' for x in g["tags"]) + "</div></div>" for g in R["skills"])
    edu = "".join(f'<div class="rs-edu"><p class="rs-edu-t">{t(e["t"])}</p><p class="rs-edu-s">{t(e["s"])}</p><p class="rs-edu-y">{t(e["y"])}</p></div>'
                  for e in R["education"])
    langs = "".join(f'<div class="rs-edu"><p class="rs-edu-t">{t(e["t"])}</p><p class="rs-edu-y">{t(e["y"])}</p></div>'
                    for e in R["languages"])
    profile = "".join(f'<p class="rs-summary">{t(x)}</p>' for x in R["profile"])
    icon = ('<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.7" '
            'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 9V4h10v5"/>'
            '<rect x="4" y="9" width="16" height="8" rx="2"/><path d="M7 14h10v6H7z"/></svg>')
    return f'''{hd}
  <script>document.documentElement.setAttribute("data-theme","light");</script>
</head>
<body class="resume-page">
<header class="rs-bar">
  <div class="rs-bar-in">
    <a class="rs-back" href="{home_href}"><span aria-hidden="true">←</span> {t(R["back"])}</a>
    <div class="rs-actions">
      <a class="rs-lang" href="{other_url}" hreflang="{"en" if C["lang"] == "pt-BR" else "pt-BR"}" aria-label="{a(R["lang_aria"])}">{t(R["lang_label"])}</a>
      <button type="button" class="rs-print" id="rs-print" aria-label="{a(R["print_aria"])}">{icon}<span>{t(R["print"])}</span></button>
    </div>
  </div>
</header>
<main class="rs-sheet">
  <header class="rs-head">
    <h1>{t(S["founder_name"])}</h1>
    <p class="rs-headline">{t(R["headline"])}</p>
    <p class="rs-contacts">
      <span>{t(R["location"])}</span>
      <a href="tel:{a(S["phone_e164"])}">{t(S["phone_display"])}</a>
      <a href="mailto:{a(S["email"])}">{t(S["email"])}</a>
      <a href="{a(S["linkedin"])}" target="_blank" rel="noopener">linkedin.com/in/r5menezes</a>
    </p>
  </header>
  <div class="rs-grid">
    <div class="rs-main">
      <section class="rs-sec"><h2>{t(R["profile_title"])}</h2>{profile}</section>
      <section class="rs-sec"><h2>{t(R["experience_title"])}</h2>{"".join(jobs)}
      </section>
    </div>
    <aside class="rs-side">
      <section class="rs-sec"><h2>{t(R["skills_title"])}</h2>{skills}</section>
      <section class="rs-sec"><h2>{t(R["education_title"])}</h2>{edu}</section>
      <section class="rs-sec"><h2>{t(R["languages_title"])}</h2>{langs}</section>
    </aside>
  </div>
</main>
<script>document.getElementById("rs-print").addEventListener("click",function(){{window.print();}});</script>
</body>
</html>
'''


def footer(S, C, company):
    F = C["footer"]
    legal = f'<br>{t(F["legal_name_label"])}: {t(S["legal_name"])}' if S.get("legal_name") else ""
    cnpj = f'{legal}<br>{t(F["cnpj_label"])} {t(S["cnpj"])}' if S.get("cnpj") else legal
    return f'''
<footer class="foot">
  <div class="wrap">
    {brand(S, C, " on-navy")}
    <p class="legal">{t(F["legal"])}{cnpj}<br>© {S["year"]} {t(company)}</p>
  </div>
</footer>'''


def render_simple(S, C, D, *, prefix, home_href, url, noindex=True, alt=None):
    company = S["company"] if C["lang"] == "pt-BR" else S["company_en"]
    hd = head(S, C, title=f'{D["title"]} · {S["wordmark"]}', description=D["text"], prefix=prefix, canonical=url,
              alternates=[], noindex=noindex, og_image=f'{S["site_url"]}/assets/og-{"pt" if C["lang"] == "pt-BR" else "en"}.png',
              og_title=D["title"], og_desc=D["text"])
    return f'''{hd}
</head>
<body class="simple">
  <main class="simple-card">
    <a href="{home_href}" aria-label="{a(company)}">{brand(S, C)}</a>
    <h1>{t(D["h1"])}</h1>
    <p>{t(D["text"])}</p>
    <a class="btn btn-dark" href="{home_href}">← {t(D["back"])}</a>{alt or ""}
  </main>
</body>
</html>
'''


# ---------------------------------------------------------------- og images
def make_og(S, C, code):
    chrome = shutil.which("chromium") or shutil.which("google-chrome") or shutil.which("chromium-browser")
    if not chrome:
        print("  ! Chromium não encontrado: imagens OG não regeneradas")
        return
    fonts = (SRC / "fonts").resolve().as_uri()
    page = f'''<!DOCTYPE html><html><head><meta charset="utf-8"><style>
@font-face{{font-family:Newsreader;src:url({fonts}/newsreader-latin.woff2) format("woff2");font-weight:400 700;}}
@font-face{{font-family:Newsreader;src:url({fonts}/newsreader-italic-latin.woff2) format("woff2");font-style:italic;font-weight:400 700;}}
@font-face{{font-family:Inter;src:url({fonts}/inter-latin.woff2) format("woff2");font-weight:400 700;}}
html,body{{margin:0;width:1200px;height:630px;overflow:hidden;background:{NAVY};font-family:Inter;}}
body{{background-image:linear-gradient(rgba(255,255,255,.045) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.045) 1px,transparent 1px);background-size:60px 60px;}}
.w{{height:100%;box-sizing:border-box;padding:72px 96px;display:flex;flex-direction:column;justify-content:space-between;}}
.wm{{font-family:Newsreader;font-weight:600;font-size:46px;letter-spacing:.12em;color:#fff;line-height:1}}
.sub{{font-weight:600;font-size:13px;letter-spacing:.3em;text-transform:uppercase;color:{ONNAVY};border-top:1px solid {BRONZE};padding-top:10px;margin-top:12px;display:inline-block}}
h1{{font-family:Newsreader;font-weight:500;font-size:58px;line-height:1.08;color:#fff;margin:0;max-width:22ch;letter-spacing:-.01em}}
h1 em{{color:{BRONZE_LT}}}
.f{{font-size:15px;letter-spacing:.2em;text-transform:uppercase;color:{BRONZE_LT};font-weight:600}}
</style></head><body><div class="w"><div><div class="wm">{t(S["wordmark"])}</div><div class="sub">{t(C["subtitle"])}</div></div>
<h1>{t(C["hero"]["h1"])}</h1><div class="f">FP&amp;A · {"Tesouraria · Dados" if code == "pt" else "Treasury · Data"} · M&amp;A · São Paulo</div></div></body></html>'''
    tmp = ROOT / f".og-{code}.html"
    tmp.write_text(page, encoding="utf-8")
    target = SRC / f"og-{code}.png"
    subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                    "--window-size=1200,630", "--virtual-time-budget=5000", f"--screenshot={target}", tmp.as_uri()],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    tmp.unlink(missing_ok=True)
    print(f"  og-{code}.png {'ok' if target.exists() else 'FALHOU'}")


# ---------------------------------------------------------------- checks
class Checker(HTMLParser):
    VOID = {"meta", "link", "input", "br", "img", "rect", "circle", "line", "path", "marker", "hr", "source"}

    def __init__(self):
        super().__init__()
        self.stack, self.errors, self.ids, self.hrefs = [], [], set(), []

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if "id" in d:
            if d["id"] in self.ids:
                self.errors.append(f"id duplicado: {d['id']}")
            self.ids.add(d["id"])
        if tag == "a" and d.get("href", "").startswith("#"):
            self.hrefs.append(d["href"][1:])
        if tag not in self.VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self.VOID and self.stack and self.stack[-1] == tag:
            self.stack.pop()

    def handle_endtag(self, tag):
        if tag in self.VOID:
            return
        if self.stack and self.stack[-1] == tag:
            self.stack.pop()
        else:
            self.errors.append(f"</{tag}> inesperado na linha {self.getpos()[0]} (aberto: {self.stack[-3:]})")


def check(path: Path) -> list[str]:
    c = Checker()
    c.feed(path.read_text(encoding="utf-8"))
    errs = list(c.errors)
    if c.stack:
        errs.append(f"tags não fechadas: {c.stack}")
    for h in c.hrefs:
        if h and h not in c.ids:
            errs.append(f"âncora sem destino: #{h}")
    return errs


# ---------------------------------------------------------------- main
def main(argv):
    S_raw, PT_raw, EN_raw = load("site"), load("pt"), load("en")

    if "--revisar" in argv:
        for name, data in (("site", S_raw), ("pt", PT_raw), ("en", EN_raw)):
            for p, note in collect_notes(data):
                print(f"[{name}] {p}\n    {note}\n")
        return 0

    S, PT, EN = strip_notes(S_raw), strip_notes(PT_raw), strip_notes(EN_raw)
    base = S["site_url"].rstrip("/")
    S["site_url"] = base

    if "--og" in argv:
        make_og(S, PT, "pt")
        make_og(S, EN, "en")

    if DIST.exists():
        shutil.rmtree(DIST)
    (DIST / "en").mkdir(parents=True)
    (DIST / "assets").mkdir()
    shutil.copytree(SRC / "fonts", DIST / "assets" / "fonts")
    extra = [S["founder_photo"]] if S.get("founder_photo") else []
    for f in ("style.css", "favicon.svg", "og-pt.png", "og-en.png", *extra):
        if (SRC / f).exists():
            shutil.copy2(SRC / f, DIST / "assets" / f)

    pages = {
        DIST / "index.html": render_home(S, PT, prefix="", url=f"{base}/", other_url=f"{base}/en/", other_lang="en/"),
        DIST / "en" / "index.html": render_home(S, EN, prefix="../", url=f"{base}/en/", other_url=f"{base}/", other_lang="../"),
        DIST / PT["resume"]["file"]: render_resume(S, PT, prefix="", url=f"{base}/{PT['resume']['file']}", home_href="./",
                                                   other_url=f"en/{EN['resume']['file']}"),
        DIST / "en" / EN["resume"]["file"]: render_resume(S, EN, prefix="../", url=f"{base}/en/{EN['resume']['file']}", home_href="./",
                                                          other_url=f"../{PT['resume']['file']}"),
        DIST / PT["thanks"]["file"]: render_simple(S, PT, PT["thanks"], prefix="", home_href="./", url=f"{base}/{PT['thanks']['file']}"),
        DIST / "en" / EN["thanks"]["file"]: render_simple(S, EN, EN["thanks"], prefix="../", home_href="./", url=f"{base}/en/{EN['thanks']['file']}"),
        # 404: GitHub Pages serve o mesmo arquivo para qualquer caminho, por isso usa links absolutos
        DIST / "404.html": render_simple(S, PT, PT["notfound"], prefix=f"{base}/", home_href=f"{base}/", url=f"{base}/404.html",
                                       alt=f'\n    <p class="alt-lang" lang="en">{t(EN["notfound"]["h1"])} <a href="{base}/en/">{t(EN["notfound"]["back"])} →</a></p>'),
    }
    for p, content in pages.items():
        p.write_text(content, encoding="utf-8")

    (DIST / "robots.txt").write_text(
        ("User-agent: *\nDisallow: /\n" if S["preview"] else f"User-agent: *\nAllow: /\n\nSitemap: {base}/sitemap.xml\n"),
        encoding="utf-8")
    alt = (f'    <xhtml:link rel="alternate" hreflang="pt-BR" href="{base}/"/>\n'
           f'    <xhtml:link rel="alternate" hreflang="en" href="{base}/en/"/>\n')
    (DIST / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
        + "".join(f'  <url>\n    <loc>{u}</loc>\n{alt}    <lastmod>{S["lastmod"]}</lastmod>\n  </url>\n' for u in (f"{base}/", f"{base}/en/"))
        + "</urlset>\n", encoding="utf-8")

    failed = False
    for p in pages:
        errs = check(p)
        rel = p.relative_to(ROOT)
        print(f"  {'ok ' if not errs else 'ERRO'} {rel}")
        for e in errs:
            print(f"       - {e}")
        failed |= bool(errs)

    n = sum(len(collect_notes(d)) for d in (S_raw, PT_raw, EN_raw))
    print(f"\n{n} ponto(s) marcados para revisão — veja com: python3 v3/build.py --revisar")
    if S["preview"]:
        print("Modo prévia: páginas com noindex e robots.txt bloqueando indexação.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
