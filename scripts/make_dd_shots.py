#!/usr/bin/env python3
"""Prepara le foto delle schede degli approfondimenti (img/dd/<chiave>.jpg), nello stesso filtro del film della home.

Il film in apertura ha in vc.css il filtro «Sorveglianza»:
    .vh-media video { filter: grayscale(1) contrast(1.5) brightness(1.06) blur(0.3px) }
e sopra, come strati, il verde freddo dei monitor (#b4cdc2 in multiply), le righe, la vignetta e la grana.
Le schede (.dd-card) disegnano la foto in ::before, dove un filter spegnerebbe anche il verde: per questo la parte
tonale è cotta qui nel file (scala di grigi con i pesi di CSS, contrasto, luminosità, un filo di sfocatura) e vc.css
aggiunge solo gli strati, con gli stessi valori di .vh-media. La chiave è il data-dd della scheda; una scheda nuova
prende la foto appena c'è il file e la sua regola in vc.css (blocco «approfondimenti: la foto delle schede»).

Foto da Unsplash, licenza Unsplash (uso libero, anche commerciale, senza obbligo di citazione): le citiamo lo stesso,
qui sotto. Luoghi e oggetti, nessun volto: accanto a titoli su stranieri in carcere, rimpatri, minori e morti in carcere una persona
riconoscibile sembrerebbe indicata come esempio.
«lift» schiarisce i notturni prima del filtro (gamma), che con il contrasto a 1.5 altrimenti diventano neri.

La scheda delle bombe a Roma non ha una foto: è la carta dei municipi di Roma (data/bombe/municipi.json, confini da
OpenStreetMap) con un punto per episodio (data/bombe/episodi.json), disegnata qui e passata nello stesso filtro.
Nemmeno quella dei coltelli: sono le due linee del suo grafico, le morti per aggressione con un'arma da fuoco (chiara)
e con un'arma da taglio (nera) dal 2003 (data/coltelli.json), disegnate qui come le bombe.
Così la droga: le morti per eroina (chiara) e per cocaina (nera) dal 2015, che nel 2024 si incrociano (data/droga.json).

Le foto di testata (HEROES) stanno in cima a un approfondimento, sotto il titolo, a tutta larghezza: img/dd/<chiave>-hero.jpg,
larghe 2000 pixel, con le proporzioni della foto (il ritaglio lo fa object-fit in vc.css, .dd-hero) e lo stesso filtro.
Per ora solo i coltelli: la punta di una lama nel buio, chiesta da Jacopo il 10 dicembre 2026 («una foto header in alto
come hero con pugnali o qualcosa di simile») e scelta lo stesso giorno tra otto (la «D»; prima c'era un coltello da caccia).

Uso:  python3 scripts/make_dd_shots.py          (scarica le foto da images.unsplash.com e riscrive img/dd/)
      python3 scripts/make_dd_shots.py minori   (solo le chiavi indicate, le altre foto restano come sono)
      python3 scripts/make_dd_shots.py coltelli (solo l'immagine disegnata dei coltelli, senza rete)
      python3 scripts/make_dd_shots.py droga    (solo l'immagine disegnata della droga, senza rete)
      python3 scripts/make_dd_shots.py coltelli-hero (solo la foto di testata dei coltelli)
"""
import io
import pathlib
import urllib.request

import numpy as np
from PIL import Image, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "img" / "dd"
W, H = 1000, 500          # 2:1; la scheda più larga (una colonna su tablet) la ritaglia a 3:1 con background-size: cover

# chiave: (file su images.unsplash.com, pagina della foto, autore, fuoco x, fuoco y del ritaglio 2:1, lift)
SHOTS = {
    "carceri":    ("photo-1774106148193-34b3622dcffe", "a-long-hallway-with-prison-cells-on-the-left-SZSh5wHtmPY", "Anil Baki Durmus", 0.5, 0.5, 1.0),
    "rimpatri":   ("photo-1762960294856-7bedd842ae87", "airport-jet-bridge-at-night-with-planes-and-vehicles-PsTviXbeCgk", "Alexander Schimmeck", 0.5, 0.5, 0.9),
    "percezione": ("photo-1772400862581-1608fd542da3", "empty-street-with-buildings-and-clock-tower-at-night-ca_5BEvg-LY", "Mohamed Marey", 0.5, 0.55, 0.9),
    "autori":     ("photo-1676829482890-08da580bf542", "a-couple-of-police-cars-parked-next-to-each-other-Fn57NtC4ddk", "Alex Suprun", 0.5, 0.6, 0.75),
    "minori":     ("photo-1544919982-b61976f0ba43", "portable-basketball-hoop-20K-JZ2ppbE", "Piotr Osmenda", 0.5, 0.5, 0.75),
    "cautelari":  ("photo-1660784670019-33a36fd82515", "a-courtroom-with-a-large-wooden-bench-ZV0kXnONoHo", "Rai Singh Uriarte", 0.5, 0.45, 1.0),
    "istituti":   ("photo-1791469257164-f2a100f93630", "stone-wall-with-barred-windows-32Yl7cAOqwQ", "Dan Stephens", 0.5, 0.5, 1.0),
    "processi":   ("photo-1583521214690-73421a1829a9", "stacks-of-paper-documents-and-file-folders-snNHKZ-mGfE", "Wesley Tingey", 0.5, 0.6, 1.0),
    "esecuzione": ("photo-1791777107532-7301b3a8eedd", "apartment-building-facade-at-night-378FLAOipMY", "Ian An", 0.5, 0.5, 0.45),
}

# foto di testata: chiave: (file su images.unsplash.com, pagina della foto, autore, lift)
HEROES = {
    "coltelli": ("photo-1596301193617-fac8f9152904", "black-and-white-abstract-illustration-ywU3Pg6L1UE", "Octavian-Dan Craciun", 0.75),
}
HERO_W = 2000


def crop21(im, fx, fy):
    sw, sh = im.size
    cw, ch = (round(sh * W / H), sh) if sw / sh > W / H else (sw, round(sw * H / W))
    x = min(max(round(fx * sw - cw / 2), 0), sw - cw)
    y = min(max(round(fy * sh - ch / 2), 0), sh - ch)
    return im.crop((x, y, x + cw, y + ch)).resize((W, H), Image.LANCZOS)


def tone(im, lift):
    a = np.asarray(im.convert("RGB"), dtype=np.float64) / 255
    v = a @ np.array([0.2126, 0.7152, 0.0722])        # grayscale(1), i pesi di CSS
    v = v ** lift
    v = np.clip((v - 0.5) * 1.5 + 0.5, 0, 1)          # contrast(1.5)
    v = np.clip(v * 1.06, 0, 1)                         # brightness(1.06)
    g = Image.fromarray(np.round(v * 255).astype(np.uint8), "L")
    return g.filter(ImageFilter.GaussianBlur(0.5))      # blur(0.3px), a circa due pixel del file per pixel CSS


def draw_bombe():
    """I 15 municipi di Roma, con un punto nero per ogni episodio della mappa delle bombe, inquadrati sui punti in 2:1."""
    import json
    from PIL import ImageDraw
    geo = json.loads((ROOT / "data/bombe/municipi.json").read_text(encoding="utf-8"))
    eps = json.loads((ROOT / "data/bombe/episodi.json").read_text(encoding="utf-8"))
    P = geo["proj"]
    xy = lambda lon, lat: (P["pad"] + (lon - P["minlon"]) * P["c"] * P["k"], P["pad"] + (P["maxlat"] - lat) * P["k"])  # noqa: E731
    pts = [xy(d["lon"], d["lat"]) for d in eps]
    cx = sorted(x for x, _ in pts)[len(pts) // 2]
    cy = sorted(y for _, y in pts)[len(pts) // 2]
    fw = 470                                   # larghezza inquadrata, in unità di municipi.json (la carta è larga 560)
    S = 2 * W / fw                             # disegno al doppio, poi riduco
    x0, y0 = cx - fw / 2, cy - fw / 4
    T = lambda x, y: ((x - x0) * S, (y - y0) * S)  # noqa: E731
    im = Image.new("RGB", (2 * W, 2 * H), (120, 120, 120))
    dr = ImageDraw.Draw(im)
    for m in geo["municipi"].values():
        for ring in m["d"].split("M")[1:]:
            ring = ring.replace("Z", "")
            poly = [T(*map(float, c.split(","))) for c in ring.split("L") if c]
            dr.polygon(poly, fill=(226, 226, 226), outline=(60, 60, 60), width=3)
    r = 9
    for x, y in pts:
        X, Y = T(x, y)
        dr.ellipse((X - r - 4, Y - r - 4, X + r + 4, Y + r + 4), fill=(255, 255, 255))
        dr.ellipse((X - r, Y - r, X + r, Y + r), fill=(15, 15, 15))
    return im.resize((W, H), Image.LANCZOS)


def draw_lines(chiara, nera, step):
    """Due linee anno per anno, la prima chiara e la seconda nera con un alone, su righe ogni «step»: coltelli e droga."""
    from PIL import ImageDraw
    fuoco, taglio = chiara, nera
    n, top = len(fuoco), max(max(fuoco), max(taglio)) * 1.1
    S = 2                                      # disegno al doppio, poi riduco
    x0, x1, y0, y1 = 70 * S, (W - 70) * S, 60 * S, (H - 50) * S
    X = lambda i: x0 + (x1 - x0) * i / (n - 1)  # noqa: E731
    Y = lambda v: y1 - (y1 - y0) * v / top      # noqa: E731
    im = Image.new("RGB", (W * S, H * S), (120, 120, 120))
    dr = ImageDraw.Draw(im)
    for v in range(0, int(top) + 1, step):
        dr.line((x0, Y(v), x1, Y(v)), fill=(150, 150, 150), width=2 * S)
    for vals, col, w in ((fuoco, (226, 226, 226), 9), (taglio, (15, 15, 15), 11)):
        pts = [(X(i), Y(v)) for i, v in enumerate(vals)]
        if col[0] < 100:                       # la linea nera con un alone chiaro, come i punti delle bombe
            dr.line(pts, fill=(255, 255, 255), width=(w + 8) * S, joint="curve")
        dr.line(pts, fill=col, width=w * S, joint="curve")
        r = (w + 4) * S
        ex, ey = pts[-1]
        dr.ellipse((ex - r, ey - r, ex + r, ey + r), fill=col, outline=(255, 255, 255), width=3 * S)
    return im.resize((W, H), Image.LANCZOS)


def draw_coltelli():
    """Le morti per aggressione con un'arma da fuoco (linea chiara) e con un'arma da taglio (nera), anno per anno."""
    import json
    D = json.loads((ROOT / "data/coltelli.json").read_text(encoding="utf-8"))
    return draw_lines(D["morti"]["fuoco"], D["morti"]["taglio"], 100)


def draw_droga():
    """Le morti per droga per eroina (linea chiara) e per cocaina (nera), anno per anno dal 2015."""
    import json
    D = json.loads((ROOT / "data/droga.json").read_text(encoding="utf-8"))
    return draw_lines(D["it"]["morti_sost"]["eroina"], D["it"]["morti_sost"]["cocaina"], 50)


def main(keys):
    OUT.mkdir(parents=True, exist_ok=True)
    if not keys or "droga" in keys:
        dest = OUT / "droga.jpg"
        tone(draw_droga(), 1.0).save(dest, quality=70, optimize=True, progressive=True)
        print(f"{dest.relative_to(ROOT)}  {dest.stat().st_size // 1024} KB  disegnata da data/droga.json")
    if not keys or "coltelli" in keys:
        dest = OUT / "coltelli.jpg"
        tone(draw_coltelli(), 1.0).save(dest, quality=70, optimize=True, progressive=True)
        print(f"{dest.relative_to(ROOT)}  {dest.stat().st_size // 1024} KB  disegnata da data/coltelli.json")
    if not keys or "bombe" in keys:
        dest = OUT / "bombe.jpg"
        tone(draw_bombe(), 1.0).save(dest, quality=70, optimize=True, progressive=True)
        print(f"{dest.relative_to(ROOT)}  {dest.stat().st_size // 1024} KB  disegnata da data/bombe/")
    for key, (file, page, author, lift) in HEROES.items():
        if keys and f"{key}-hero" not in keys:
            continue
        req = urllib.request.Request(f"https://images.unsplash.com/{file}?w={HERO_W}&q=90&fm=jpg", headers={"User-Agent": "atlante-della-sicurezza"})
        with urllib.request.urlopen(req, timeout=60) as r:
            src = Image.open(io.BytesIO(r.read()))
        src = src.resize((HERO_W, round(src.height * HERO_W / src.width)), Image.LANCZOS)
        dest = OUT / f"{key}-hero.jpg"
        tone(src, lift).save(dest, quality=68, optimize=True, progressive=True)
        print(f"{dest.relative_to(ROOT)}  {dest.stat().st_size // 1024} KB  {src.width}x{src.height}  foto di {author}, https://unsplash.com/photos/{page}")
    for key, (file, page, author, fx, fy, lift) in SHOTS.items():
        if keys and key not in keys:
            continue
        req = urllib.request.Request(f"https://images.unsplash.com/{file}?w=1600&q=85&fm=jpg", headers={"User-Agent": "atlante-della-sicurezza"})
        with urllib.request.urlopen(req, timeout=60) as r:
            src = Image.open(io.BytesIO(r.read()))
        dest = OUT / f"{key}.jpg"
        tone(crop21(src, fx, fy), lift).save(dest, quality=70, optimize=True, progressive=True)
        print(f"{dest.relative_to(ROOT)}  {dest.stat().st_size // 1024} KB  foto di {author}, https://unsplash.com/photos/{page}")


if __name__ == "__main__":
    import sys
    main(sys.argv[1:])
