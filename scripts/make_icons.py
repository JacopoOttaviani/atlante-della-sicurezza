#!/usr/bin/env python3
"""Disegna le icone del sito (favicon, icona per la schermata iniziale, manifest) dal simbolo dell'atlante.

Il simbolo è l'Italia dei punti di scripts/make_logo.py: qui il contorno dei capoluoghi diventa una sagoma piena d'oro
su un quadrato scuro dagli angoli arrotondati, con otto città in chiaro (Aosta, Trieste, Lecce, Reggio Calabria, Roma,
Genova, Trapani e Cagliari): a 16 pixel i punti non si leggerebbero, la forma sì. Tre varianti della stessa geometria:

- grande:  img/favicon.svg (sorgente vettoriale, usata dai browser moderni), img/icon-192.png, img/icon-512.png,
           e a 32 e 48 pixel in favicon.ico;
- minima:  a 16 pixel, in favicon.ico: la sagoma senza le città, che lì sarebbero solo granelli chiari;
- piena:   fondo a tutto campo e simbolo un po' più piccolo, per le icone che il sistema ritaglia da sé
           (iOS la arrotonda, Android la può rendere circolare): img/apple-touch-icon.png e img/icon-512-maskable.png.

I PNG li fotografa Chrome headless a 1024 pixel su fondo trasparente, poi Pillow li riduce (LANCZOS).

Uso:  python3 scripts/make_icons.py   (dopo scripts/make_logo.py, se il contorno cambia)
"""
import os
import pathlib
import subprocess
import sys
import tempfile

import make_logo

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
INK = "#121614"     # --ink del tema chiaro: il fondo dell'icona
GOLD = "#d9a226"    # --gold-ink del tema scuro: la sagoma
LIGHT = "#eef0ec"   # --ink del tema scuro: le città
CITIES = ["Aosta", "Trieste", "Lecce", "Reggio Calabria", "Roma", "Genova", "Trapani", "Cagliari"]

# Ogni variante è nel riquadro 0-64: raggio degli angoli, scala e spostamento del contorno (che sta in 24), raggio
# delle città (0: senza).
VARIANTS = {
    "large": dict(corner=14, k=2.36, tx=3.7, ty=3.4, dot=0.95),
    "tiny":  dict(corner=14, k=2.36, tx=3.7, ty=3.4, dot=0),
    "full":  dict(corner=0, k=1.62, tx=12.6, ty=12.4, dot=0.95),
}


def svg(variant, size=None):
    v = VARIANTS[variant]
    g = make_logo.G24
    shape = "".join(f'<path d="{make_logo.d_of(pts)}"/>' for pts in make_logo.outline(g).values())
    dots = "".join(f'<circle cx="{g[c][0]}" cy="{g[c][1]}" r="{v["dot"]}"/>' for c in CITIES) if v["dot"] else ""
    dims = f' width="{size}" height="{size}"' if size else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"{dims}>\n'
        f'  <rect width="64" height="64" rx="{v["corner"]}" fill="{INK}"/>\n'
        f'  <g transform="translate({v["tx"]} {v["ty"]}) scale({v["k"]})">\n'
        f'    <g fill="{GOLD}" stroke="{GOLD}" stroke-width="1.1" stroke-linejoin="round">{shape}</g>\n'
        + (f'    <g fill="{LIGHT}">{dots}</g>\n' if dots else "")
        + '  </g>\n</svg>\n'
    )


def render(variant, px, tmp):
    """Fotografa la variante a px×px con Chrome e restituisce l'immagine RGBA."""
    from PIL import Image

    page = os.path.join(tmp, f"{variant}.html")
    shot = os.path.join(tmp, f"{variant}.png")
    with open(page, "w") as f:
        f.write('<!doctype html><html><head><meta charset="utf-8"><style>html,body{margin:0;background:transparent}'
                'svg{display:block}</style></head><body>' + svg(variant, px) + "</body></html>")
    cmd = [
        CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
        f"--user-data-dir={os.path.join(tmp, 'profile-' + variant)}", "--default-background-color=00000000",
        f"--window-size={px},{px}", f"--screenshot={shot}", "file://" + page,
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
    im = Image.open(shot).convert("RGBA")
    if im.size != (px, px):
        sys.exit(f"screenshot inatteso per {variant}: {im.size}")
    if VARIANTS[variant]["corner"] and im.getpixel((0, 0))[3] != 0:
        sys.exit(f"{variant}: l'angolo non è trasparente, Chrome ha ignorato --default-background-color")
    return im


def main():
    from PIL import Image  # Pillow: pip install pillow

    img = ROOT / "img"
    img.mkdir(exist_ok=True)
    (img / "favicon.svg").write_text(svg("large"))

    with tempfile.TemporaryDirectory() as tmp:
        large = render("large", 1024, tmp)
        tiny = render("tiny", 512, tmp)
        full = render("full", 1024, tmp)

    def down(im, px):
        return im.resize((px, px), Image.LANCZOS)

    down(large, 512).save(img / "icon-512.png", optimize=True)
    down(large, 192).save(img / "icon-192.png", optimize=True)
    down(full, 512).save(img / "icon-512-maskable.png", optimize=True)
    down(full, 180).convert("RGB").save(img / "apple-touch-icon.png", optimize=True)  # iOS non vuole trasparenza

    ico = [down(large, 48), down(large, 32), down(tiny, 16)]
    ico[0].save(ROOT / "favicon.ico", format="ICO", sizes=[i.size for i in ico], append_images=ico[1:])
    check = Image.open(ROOT / "favicon.ico")
    if sorted(check.info.get("sizes", [])) != [(16, 16), (32, 32), (48, 48)]:
        sys.exit(f"favicon.ico incompleto: {check.info.get('sizes')}")

    for p in ["favicon.ico", "img/favicon.svg", "img/icon-192.png", "img/icon-512.png",
              "img/icon-512-maskable.png", "img/apple-touch-icon.png"]:
        print(f"{p:28} {os.path.getsize(ROOT / p) / 1024:6.1f} KB")


if __name__ == "__main__":
    main()
