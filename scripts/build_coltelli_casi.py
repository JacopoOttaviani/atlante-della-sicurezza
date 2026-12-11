#!/usr/bin/env python3
"""Atlante della Sicurezza — approfondimento sugli accoltellamenti: gli ultimi casi nella cronaca.

Nessuna fonte pubblica conta gli accoltellamenti. La sezione «Nella cronaca» della pagina approfondimenti/coltelli.html
mostra invece i casi più recenti raccontati dai giornali: giovani con meno di 30 anni (età scritta nell'articolo)
accoltellati in Italia, morti o feriti. I casi sono scritti a mano in scripts/coltelli_casi.json, uno per riga, con le
fonti; questo script li controlla, li colloca al centro del loro comune e scrive data/coltelli_casi.json.

Regole dei casi (le stesse scritte sulla pagina):
  - la data è quella del fatto, non dell'articolo; quando gli articoli non dicono il giorno, la data è quella dei primi
    articoli e «data_nota» / «data_nota_en» lo scrivono accanto alla data;
  - «comune» è il nome ISTAT (data/comuni.json); «mostra», se c'è, è il nome da scrivere sulla pagina;
  - nessun nome, né delle vittime né dei sospettati; nessun indirizzo di casa;
  - età ed esito come scritti negli articoli; esito: morto, ferito grave, ferito, ferito lieve;
  - fuori i fatti all'estero, le ferite che una persona si è fatta da sola, gli incidenti, e i fatti vecchi tornati nelle
    notizie per un arresto o un processo.

Uso:  python3 scripts/build_coltelli_casi.py         (dalla cartella atlante-della-sicurezza/)

Si ferma se: un comune non è nell'elenco ISTAT (data/comuni.json) con quella sigla di provincia; un'età non è tra 0 e 29;
un esito o un sesso non è tra quelli previsti; un caso non ha fonti, o una fonte non ha testata, titolo, data o un
indirizzo https; due casi hanno lo stesso comune e la stessa data (probabile doppione: si scrive «stesso_giorno»: true se
sono davvero due fatti); una sintesi contiene un nome proprio scritto in «nomi_vietati».
"""
import json
import os
import re
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(HERE, "coltelli_casi.json")
OUT = os.path.join(ROOT, "data", "coltelli_casi.json")
ESITI = {"morto", "ferito grave", "ferito", "ferito lieve"}


MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def giorno(d, en=False):
    y, m, g = (int(x) for x in d.split("-"))
    return f"{g} {(MONTHS if en else MESI)[m - 1]} {y}"


def art(prep, d):
    """«dal 1 novembre», «dall’8 dicembre», «al 10», «all’11»"""
    return (prep + "ll’" if int(d[8:]) in (8, 11) else prep + "l ") + giorno(d)


def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def main():
    src = json.load(open(SRC, encoding="utf-8"))
    com = json.load(open(os.path.join(ROOT, "data", "comuni.json"), encoding="utf-8"))["comuni"]
    # data/comuni.json: [nome, nome alternativo, sigla, NUTS, codice del capoluogo, lon*100, lat*100]
    where = {}
    for c in com:
        if c[5] is None or c[6] is None:  # un comune senza coordinate (Miagliano): non serve finché nessun caso è lì
            continue
        for name in (c[0], c[1]):
            if name:
                where[(name.lower(), c[2])] = (c[5] / 100, c[6] / 100)
    vietati = [n.lower() for n in src.get("nomi_vietati", [])]
    out, seen = [], {}
    for c in src["casi"]:
        k = (c["comune"].lower(), c["prov"])
        if k not in where:
            sys.exit(f"comune non trovato: {c['comune']} ({c['prov']})")
        if not (0 <= c["eta"] <= 29):
            sys.exit(f"età fuori dal criterio: {c}")
        if c["esito"] not in ESITI or c["sesso"] not in ("M", "F"):
            sys.exit(f"esito o sesso non previsto: {c}")
        if not re.fullmatch(r"\d{4}-\d\d-\d\d", c["data"]):
            sys.exit(f"data non valida: {c['data']}")
        if not c.get("fonti"):
            sys.exit(f"caso senza fonti: {c['comune']} {c['data']}")
        for f in c["fonti"]:
            if not (f.get("testata") and f.get("titolo") and re.fullmatch(r"\d{4}-\d\d-\d\d", f.get("data", "")) and f.get("url", "").startswith("https://")):
                sys.exit(f"fonte incompleta: {f}")
        for t in (c["sintesi"], c["sintesi_en"]):
            low = t.lower()
            for n in vietati:
                if n in low:
                    sys.exit(f"nome nella sintesi: {n} ({c['comune']} {c['data']})")
        key = (c["comune"], c["data"])
        if key in seen and not (c.get("stesso_giorno") and seen[key].get("stesso_giorno")):
            sys.exit(f"probabile doppione: {key}")
        seen[key] = c
        lon, lat = where[k]
        nome = c.get("mostra", c["comune"])  # «Reggio Emilia» al posto di «Reggio nell'Emilia», il nome ISTAT
        row = {"id": f"{c['data']}-{slug(nome)}", "data": c["data"]}
        if c.get("data_nota"):
            if not c.get("data_nota_en"):
                sys.exit(f"data_nota senza data_nota_en: {c['comune']} {c['data']}")
            row["data_nota"], row["data_nota_en"] = c["data_nota"], c["data_nota_en"]
        row.update({"comune": nome, "prov": c["prov"], "lon": lon, "lat": lat, "eta": c["eta"], "sesso": c["sesso"],
                    "esito": c["esito"], "sintesi": c["sintesi"], "sintesi_en": c["sintesi_en"], "fonti": c["fonti"]})
        out.append(row)
    out.sort(key=lambda r: (r["data"], r["comune"]), reverse=True)
    ids = [r["id"] for r in out]
    for i, r in enumerate(out):
        if ids.count(r["id"]) > 1:
            r["id"] += "-" + str(ids[:i + 1].count(r["id"]))
    testate = {}
    for r in out:
        for f in r["fonti"]:
            testate[f["testata"]] = testate.get(f["testata"], 0) + 1
    top = [t for t, _ in sorted(testate.items(), key=lambda x: -x[1])[:4]]
    meta = {
        "raccolti": src["raccolti"],
        "n": len(out), "dal": out[-1]["data"], "al": out[0]["data"],
        "criterio": "Giovani con meno di 30 anni (età scritta nell'articolo) accoltellati in Italia, morti o feriti: gli ultimi casi trovati nei giornali, cercando giorno per giorno; un caso raccontato da pochi giornali può mancare.",
        "sources": [{
            "id": "data/coltelli_casi.json",
            "label": f"Articoli di cronaca citati caso per caso ({', '.join(top)} e altre testate) sui giovani con meno di 30 anni accoltellati in Italia {art('da', out[-1]['data'])} {art('a', out[0]['data'])}, raccolti il {giorno(src['raccolti'])}; ogni caso al centro del suo comune (elenco dei comuni ISTAT)",
            "en": f"News articles cited case by case ({', '.join(top)} and other outlets) on people under 30 stabbed in Italy from {giorno(out[-1]['data'], True)} to {giorno(out[0]['data'], True)}, collected on {giorno(src['raccolti'], True)}; each case at the centre of its town (ISTAT list of municipalities)",
        }],
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump({"meta": meta, "casi": out}, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    morti = sum(r["esito"] == "morto" for r in out)
    minori = sum(r["eta"] < 18 for r in out)
    print(f"data/coltelli_casi.json: {len(out)} casi dal {meta['dal']} al {meta['al']}, {morti} morti, {minori} minorenni, {len(testate)} testate")


if __name__ == "__main__":
    main()
