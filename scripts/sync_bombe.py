#!/usr/bin/env python3
"""Porta nell'atlante i dati di «Dove esplodono le bombe a Roma» dal progetto originale.

La mappa è nata su jacopoottaviani.com/bombe-a-roma, e la raccolta degli episodi (articoli letti, indirizzi geocodificati,
traduzioni inglesi) vive ancora lì, in bombe-a-roma/pipeline/ del repository del sito personale. Questo script copia i
file che l'approfondimento legge, così come sono in un commit di quel repository (HEAD se non se ne indica un altro):
il lavoro non ancora salvato là non arriva qui.

- bombe-a-roma/data/{episodi,provincia,episodes-en,provincia-en}.{json,csv}  ->  data/bombe/
- bombe-a-roma/municipi.json                                                  ->  data/bombe/municipi.json
- la data fino a cui arriva la raccolta (<span id="upd" data-date="AAAA-MM-GG"> nelle due pagine)  ->  <span id="bb-upd">
  in approfondimenti/bombe-a-roma.html, nel gemello inglese e in embed/bombe-a-roma.html (la mappa da incorporare negli articoli
  di altre testate), testo e data-date: bombe.js fa arrivare la linea del tempo fino a quella data, o all'ultimo episodio
  se è più recente

Avvisa se l'elenco «Approfondimenti» della pagina originale (articoli e documenti) non è più quello della sezione «Da leggere»:
quello si copia a mano. Dopo, python3 scripts/build_seo.py riscrive la sintesi <noscript>, llms.txt e le date.

    python3 scripts/sync_bombe.py                      (dal repository accanto, ../JacopoOttaviani.com, a HEAD)
    python3 scripts/sync_bombe.py --src PERCORSO --ref COMMIT
"""
import argparse
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = [f"data/{n}.{x}" for n in ("episodi", "provincia", "episodes-en", "provincia-en") for x in ("json", "csv")] + ["municipi.json"]
PAGES = {"index.html": "approfondimenti/bombe-a-roma.html", "en/index.html": "en/approfondimenti/bombe-a-roma.html"}
EMBEDS = {"index.html": "embed/bombe-a-roma.html"}  # prende solo la data: non ha «Da leggere»


def show(src, ref, path):
    r = subprocess.run(["git", "-C", str(src), "show", f"{ref}:bombe-a-roma/{path}"], capture_output=True)
    if r.returncode:
        raise SystemExit(f"{src}: non trovo bombe-a-roma/{path} a {ref}\n{r.stderr.decode()}")
    return r.stdout


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=str(ROOT.parent / "JacopoOttaviani.com"))
    ap.add_argument("--ref", default="HEAD")
    a = ap.parse_args()
    src = Path(a.src)
    out = ROOT / "data" / "bombe"
    out.mkdir(parents=True, exist_ok=True)
    for f in FILES:
        b = show(src, a.ref, f)
        if f.endswith(".json"):
            json.loads(b)  # un file troncato non deve arrivare in pagina
        dest = out / Path(f).name
        old = dest.read_bytes() if dest.exists() else None
        dest.write_bytes(b)
        print(f"{'=' if old == b else '*'} data/bombe/{dest.name}")
    for orig, page in PAGES.items():
        s = show(src, a.ref, orig).decode("utf-8")
        m = re.search(r'<span id="upd"([^>]*)>([^<]*)<', s)
        if not m:
            raise SystemExit(f"bombe-a-roma/{orig}: non trovo <span id=\"upd\">")
        iso = re.search(r'data-date="(\d{4}-\d{2}-\d{2})"', m.group(1))
        attr = f' data-date="{iso.group(1)}"' if iso else ""
        for dest in filter(None, (EMBEDS.get(orig), page)):  # per ultima la pagina, che serve al confronto qui sotto
            p = ROOT / dest
            t = p.read_text(encoding="utf-8")
            t2 = re.sub(r'<span id="bb-upd"[^>]*>[^<]*</span>', f'<span id="bb-upd"{attr}>{m.group(2)}</span>', t)
            if t2 != t:
                p.write_text(t2, encoding="utf-8")
            print(f"{'*' if t2 != t else '='} {dest}: raccolta fino al {m.group(2)}{attr}")
        theirs = re.findall(r'<a class="rd" href="([^"]+)"', s)
        ours = re.findall(r'<a class="bb-rd" href="([^"]+)"', t2)
        if theirs != ours:
            print(f"! {page}: «Da leggere» non è più come l'elenco della pagina originale ({len(theirs)} schede là, {len(ours)} qui): va ricopiato a mano")
    ep = json.loads((out / "episodi.json").read_text(encoding="utf-8"))
    pv = json.loads((out / "provincia.json").read_text(encoding="utf-8"))
    print(f"{len(ep)} episodi a Roma (l'ultimo il {max(d['data'] for d in ep)}), {len(pv)} in provincia. Ora: python3 scripts/build_seo.py")


if __name__ == "__main__":
    main()
