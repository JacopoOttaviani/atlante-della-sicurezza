#!/usr/bin/env python3
"""Disegna il simbolo dell'atlante, l'Italia dei punti, e lo scrive nelle pagine.

Il simbolo è il titolo della home messo in figura («Qui uniamo i punti»): una linea d'oro unisce i capoluoghi lungo le
Alpi e le coste, da Aosta a Trieste, a Lecce, a Reggio Calabria, a Genova, con la Sicilia e la Sardegna, e ne viene
fuori l'Italia. Ogni punto è una città vera, nelle coordinate di data/vc.json. Scelto il 3 dicembre 2026 fra tre
proposte, che restano in logo-nuovo-options.html; prima c'era un globo (cerchio, meridiano, equatore).

Due misure della stessa geometria:
- la barra: i 39 capoluoghi del contorno in un riquadro alto 24, tagliato ai lati perché la penisola è stretta.
  Va nella testata delle pagine tenute a mano; quelle delle città e la 404 le scrive build_seo.py copiando la testata
  degli approfondimenti. Il disegno a ogni apertura (i punti uno alla volta, poi la linea, poi le parole) sta in vc.css;
- il Progetto: tutti i 108 capoluoghi in un riquadro di 100, quelli del contorno più grandi. Va in progetto/ ed
  en/progetto/, dove si anima quando arriva sullo schermo (il CSS e lo script sono nella pagina).
La scheda per i social (scripts/og-card.html) prende il simbolo della barra, fermo; make_icons.py prende da qui il
contorno per le icone.

Proiezione: la longitudine per il coseno di 41,9° (la latitudine di Roma), la latitudine così com'è.
I tempi del disegno stanno negli attributi: --d e --l sono partenza e durata di ogni tratto della linea, --i l'ordine in
cui si accende ogni punto (sparso, ma sempre lo stesso), --t quando la linea arriva a un capoluogo del contorno.

Uso:  python3 scripts/make_logo.py
      poi scripts/make_icons.py, scripts/make_og.py (e --lang en) e scripts/build_seo.py
"""
import json
import math
import pathlib
import random
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent

# Il contorno nell'ordine in cui la linea lo percorre: la penisola in senso orario da Aosta, poi le due isole.
OUTLINE = {
    "main": ["Aosta", "Sondrio", "Bolzano", "Udine", "Trieste", "Venezia", "Ravenna", "Ancona", "Pescara", "Foggia",
             "Bari", "Brindisi", "Lecce", "Taranto", "Crotone", "Reggio Calabria", "Vibo Valentia", "Salerno",
             "Napoli", "Latina", "Roma", "Grosseto", "Livorno", "La Spezia", "Genova", "Imperia", "Cuneo", "Torino"],
    "sic": ["Messina", "Palermo", "Trapani", "Agrigento", "Ragusa", "Siracusa", "Catania"],
    "sar": ["Sassari", "Nuoro", "Cagliari", "Oristano"],
}
PARTS = ("main", "sic", "sar")
LAT0 = math.radians(41.9)

# Le pagine con le proposte di logo restano come sono state viste; città e 404 le riscrive build_seo.py.
SKIP = {"logo-options.html", "logo-animation-options.html", "logo-nuovo-options.html", "404.html"}


def n(v):
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def fit(pts, box, pad):
    """I punti nel riquadro box×box, con un margine, centrati e alla stessa scala in orizzontale e in verticale."""
    xs, ys = [x for x, _ in pts.values()], [y for _, y in pts.values()]
    w, h = max(xs) - min(xs), max(ys) - min(ys)
    k = (box - 2 * pad) / max(w, h)
    ox, oy = (box - w * k) / 2, (box - h * k) / 2
    return {c: (round(ox + (x - min(xs)) * k, 2), round(oy + (y - min(ys)) * k, 2)) for c, (x, y) in pts.items()}


def _cities():
    data = json.loads((ROOT / "data/vc.json").read_text(encoding="utf-8"))["cities"]
    pts = {c["name"]: (c["lon"] * math.cos(LAT0), -c["lat"]) for c in data}
    missing = [c for p in PARTS for c in OUTLINE[p] if c not in pts]
    if missing:
        sys.exit(f"data/vc.json: mancano {missing}")
    return pts


CITIES = _cities()
G24 = fit({c: CITIES[c] for p in PARTS for c in OUTLINE[p]}, 24, 1.0)   # la barra, le icone, la scheda
G100 = fit(CITIES, 100, 4)                                               # il Progetto, tutti i capoluoghi


def outline(g):
    return {p: [g[c] for c in OUTLINE[p]] for p in PARTS}


def d_of(pts):
    return "M" + " L".join(f"{n(x)} {n(y)}" for x, y in pts) + "Z"


def fracs(pts):
    """A che frazione del perimetro (chiuso) sta ogni vertice."""
    seg = [math.dist(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))]
    out, acc = [], 0.0
    for s in seg:
        out.append(acc / sum(seg))
        acc += s
    return out


def line_times(pts, t0, dur, dsic, dsar):
    """Partenza e durata di ogni tratto: la Sicilia quando la linea arriva a Reggio Calabria, la Sardegna a Grosseto."""
    fr = fracs(pts["main"])
    return {"main": (t0, dur),
            "sic": (t0 + fr[OUTLINE["main"].index("Reggio Calabria")] * dur, dsic),
            "sar": (t0 + fr[OUTLINE["main"].index("Grosseto")] * dur, dsar)}


def bar_svg(animated=True):
    """Il simbolo della barra: 39 punti e la linea; senza animated, senza i tempi (per la scheda dei social)."""
    pts = outline(G24)
    tm = line_times(pts, 0.32, 0.7, 0.25, 0.2)
    st = (lambda s: f' style="{s}"') if animated else (lambda s: "")
    paths = "".join(f'<path pathLength="1" d="{d_of(pts[p])}"{st(f"--d:{tm[p][0]:.2f}s;--l:{tm[p][1]:.2f}s")}/>'
                    for p in PARTS)
    allp = [pt for p in PARTS for pt in pts[p]]
    order = list(range(len(allp)))
    random.Random(3).shuffle(order)
    dots = "".join(f'<circle cx="{n(x)}" cy="{n(y)}" r=".7"{st(f"--i:{order[k]}")}/>' for k, (x, y) in enumerate(allp))
    x0, x1 = min(x for x, _ in allp) - 0.8, max(x for x, _ in allp) + 0.8
    return (f'<svg viewBox="{n(x0)} 0 {n(x1 - x0)} 24" aria-hidden="true">'
            f'<g class="ln" fill="none" stroke="var(--gold)" stroke-width=".8" stroke-linejoin="round">{paths}</g>'
            f'<g class="pt" fill="currentColor">{dots}</g></svg>')


# Il logo grande: i 108 punti in ordine sparso, poi la linea a velocità costante (secondi).
LINE0, LINED, SIC_D, SAR_D = 1.55, 2.0, 0.6, 0.45


def big_svg():
    pts = outline(G100)
    start = line_times(pts, LINE0, LINED, SIC_D, SAR_D)
    reach = {}
    for p in PARTS:
        t0, dur = start[p]
        for c, f in zip(OUTLINE[p], fracs(pts[p])):
            reach[c] = t0 + f * dur
    paths = "".join(f'<path pathLength="1" d="{d_of(pts[p])}" style="--d:{start[p][0]:.2f}s;--l:{start[p][1]:.2f}s"/>'
                    for p in PARTS)
    names = list(G100)
    order = list(range(len(names)))
    random.Random(7).shuffle(order)
    dots = []
    for k, c in enumerate(names):
        x, y = G100[c]
        if c in reach:
            dots.append(f'<circle class="v" cx="{n(x)}" cy="{n(y)}" r="1.45" style="--i:{order[k]};--t:{reach[c]:.2f}s"/>')
        else:
            dots.append(f'<circle class="o" cx="{n(x)}" cy="{n(y)}" r="1.05" style="--i:{order[k]}"/>')
    return ('<svg viewBox="0 0 100 100">'
            f'<g class="ln" fill="none" stroke="var(--gold)" stroke-width="1.15" stroke-linejoin="round">{paths}</g>'
            f'<g class="pt">{"".join(dots)}</g></svg>')


MAST = re.compile(r'(<(?:h1|p) class="wordmark"><a [^>]*>)<svg\b.*?</svg>', re.S)
BIG = re.compile(r'(<div class="mark atlas" aria-hidden="true">)<svg\b.*?</svg>', re.S)
CARD = re.compile(r'(<div class="wordmark" aria-hidden="true">)<svg\b.*?</svg>', re.S)


def put(path, pattern, svg, want):
    s = path.read_text(encoding="utf-8")
    t, k = pattern.subn(lambda m: m.group(1) + svg, s)
    if k != want:
        sys.exit(f"{path.relative_to(ROOT)}: {k} simboli invece di {want}")
    if t != s:
        path.write_text(t, encoding="utf-8")
    return t != s


def main():
    bar, big = bar_svg(), big_svg()
    pages = [p for p in sorted(ROOT.rglob("*.html"))
             if p.name not in SKIP and not {"citta", "scripts", "node_modules"} & set(p.relative_to(ROOT).parts)
             and not any(part.startswith(".") for part in p.relative_to(ROOT).parts)]
    changed = seen = 0
    for p in pages:
        s = p.read_text(encoding="utf-8")
        if 'class="wordmark"' not in s:
            continue
        seen += 1
        changed += put(p, MAST, bar, s.count('class="wordmark"'))
    for rel in ("progetto/index.html", "en/progetto/index.html"):
        changed += put(ROOT / rel, BIG, big, 1)
    changed += put(ROOT / "scripts/og-card.html", CARD, bar_svg(animated=False), 1)
    print(f"simbolo della barra in {seen} pagine, logo grande in 2, scheda dei social: {changed} file cambiati")


if __name__ == "__main__":
    main()
