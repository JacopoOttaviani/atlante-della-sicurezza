#!/usr/bin/env python3
"""Atlante della Sicurezza — approfondimento sugli accoltellamenti.

Nessuna statistica pubblica conta gli accoltellamenti: l'ISTAT pubblica i reati denunciati per tipo, non per arma, e i
ferimenti non sono contati da nessuno per arma. Quello che c'è riguarda le morti e il porto di coltelli. Scrive
data/coltelli.json con:

  morti      le morti per aggressione in Italia dai certificati di morte (ISTAT, indagine sulle cause di morte, come le
             trasmette all'OMS: WHO Mortality Database, ICD-10 a quattro caratteri), 2003-ultimo anno: con un oggetto
             tagliente o appuntito (X99), con un'arma da fuoco (X93-X95), in tutto (X85-Y09); per sesso e per età
  polizia    gli omicidi volontari consumati contati dalle forze di polizia (ISTAT su dati del Ministero dell'Interno,
             2002-2024) e, per gli anni in cui l'ISTAT li pubblica (dal 2021), le quote per arma
  porto      i minorenni denunciati o arrestati per porto di armi od oggetti atti ad offendere (Servizio analisi criminale
             del Ministero dell'Interno, pubblicati da Save the Children)
  test       i confronti tra trienni, con il test sul rapporto tra tassi usato in tutto l'atlante

Uso:  python3 scripts/build_coltelli.py         (dalla cartella atlante-della-sicurezza/)

I file grezzi dell'OMS (morticd10_part*.zip, circa 60 MB in tutto) restano in scripts/.cache/who: se mancano, lo script
li scarica dagli indirizzi di WHO_FILES, che l'OMS cambia a ogni aggiornamento (il parametro sfvrsn): se il download non
riesce, si prendono i nuovi indirizzi dalla pagina del WHO Mortality Database. Le tabelle dei rapporti ISTAT e di Save the
Children sono copiate a mano in scripts/coltelli_tabelle.json, con la pagina di ognuna.

Si ferma se: una riga dell'OMS non ha le età nel formato atteso o le età non sommano il totale; manca un anno tra il primo
e l'ultimo; uomini e donne non sommano il totale; una distribuzione per arma dei rapporti ISTAT non somma 100 (entro 0,3);
le morti dei certificati sono meno del 70% o più del 100% degli omicidi contati dalla polizia; negli anni che hanno tutte e
due le fonti la quota di morti con un'arma da taglio o da fuoco differisce di più di 5 punti tra certificati e polizia;
la popolazione dell'OMS (uomini più donne) si allontana di più del 3% da quella implicita nei quozienti ISTAT.
"""
import csv
import io
import json
import math
import os
import sys
import urllib.request
import zipfile
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_data import CACHE, OUT, log  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
WHO_DIR = os.path.join(CACHE, "who")
WHO_BASE = "https://cdn.who.int/media/docs/default-source/world-health-data-platform/mortality-raw-data/"
# Le parti con l'ICD-10; l'Italia (codice 4180) sta nelle parti 2-6, anno per anno.
WHO_FILES = {
    "icd10_part1.zip": "morticd10_part1.zip?sfvrsn=e2a4f93a_19",
    "icd10_part2.zip": "morticd10_part2.zip?sfvrsn=6e55000b_6",
    "icd10_part3.zip": "morticd10_part3.zip?sfvrsn=9f1111a2_14",
    "icd10_part4.zip": "morticd10_part4.zip?sfvrsn=259c5c23_30",
    "icd10_part5.zip": "morticd10_part5.zip?sfvrsn=ad970d0b_34",
    "icd10_part6.zip": "morticd10_part6.zip?sfvrsn=ec801a61_4",
}
# La popolazione per sesso ed età, per i tassi di uomini, donne e giovani: l'OMS la pubblica in un file a parte, senza
# sfvrsn. Per l'Italia manca il 2022 (lo si prende a metà tra 2021 e 2023) e il 2020 ripete il 2019 (nessun confronto lo usa).
WHO_POP = ("pop.zip", "mort_pop.zip")
ITALY = "4180"
FIRST = 2003  # l'Italia usa l'ICD-10 dal 2003

# Classi di età. Con il formato 00 dell'OMS: Deaths2 = meno di un anno, Deaths3-6 = da 1 a 4 anni, Deaths7 = 5-9,
# Deaths8 = 10-14, ... Deaths25 = 95 e più, Deaths26 = età non indicata.
AGES = [("0-14", 2, 8), ("15-29", 9, 11), ("30-49", 12, 15), ("50-69", 16, 19), ("70+", 20, 25)]

# I trienni che il testo confronta: i primi tre anni, gli ultimi tre, e i tre prima della pandemia
# (sui tre anni il conteggio regge meglio che anno per anno: sono qualche decina di morti l'anno).


def who_files():
    os.makedirs(WHO_DIR, exist_ok=True)
    for name, rel in WHO_FILES.items():
        path = os.path.join(WHO_DIR, name)
        if os.path.exists(path) and os.path.getsize(path) > 1_000_000:
            continue
        log(f"OMS: scarico {name}")
        req = urllib.request.Request(WHO_BASE + rel, headers={"User-Agent": "Mozilla/5.0 (Atlante della Sicurezza)"})
        try:
            with urllib.request.urlopen(req, timeout=600) as r, open(path, "wb") as f:
                f.write(r.read())
        except Exception as e:  # noqa: BLE001
            raise SystemExit(f"download non riuscito: {WHO_BASE + rel}\n{e}\nPrendere i nuovi indirizzi da "
                             "https://www.who.int/data/data-collection-tools/who-mortality-database e aggiornare WHO_FILES.")
        if not zipfile.is_zipfile(path):
            os.remove(path)
            raise SystemExit(f"{name}: non è un file zip (l'indirizzo è cambiato?)")
    return [os.path.join(WHO_DIR, n) for n in WHO_FILES]


def load_pop(Y, pop_istat):
    """Popolazione dell'Italia per anno: uomini, donne e residenti tra 15 e 29 anni (Pop9-Pop11, come le morti).
    Un anno che manca tra due presenti prende la media dei due; si ferma se uomini e donne si allontanano di più del 3%
    dalla popolazione implicita nei quozienti ISTAT."""
    path = os.path.join(WHO_DIR, WHO_POP[0])
    if not (os.path.exists(path) and zipfile.is_zipfile(path)):
        log("OMS: scarico la popolazione")
        req = urllib.request.Request(WHO_BASE + WHO_POP[1], headers={"User-Agent": "Mozilla/5.0 (Atlante della Sicurezza)"})
        with urllib.request.urlopen(req, timeout=600) as r, open(path, "wb") as f:
            f.write(r.read())
    out = {}
    with zipfile.ZipFile(path) as z:
        for member in z.namelist():
            with z.open(member) as fb:
                for row in csv.DictReader(io.TextIOWrapper(fb, encoding="latin-1", newline="")):
                    if row["Country"] != ITALY or row["Admin1"] or row["SubDiv"] or row["Sex"] not in ("1", "2"):
                        continue
                    v = lambda k: float(row.get(k) or 0)  # noqa: E731
                    d = out.setdefault(int(row["Year"]), {"m": 0, "f": 0, "15-29": 0})
                    d["m" if row["Sex"] == "1" else "f"] += v("Pop1")
                    d["15-29"] += v("Pop9") + v("Pop10") + v("Pop11")
    filled = []
    for y in Y:
        if y not in out:
            if y - 1 in out and y + 1 in out:
                out[y] = {k: (out[y - 1][k] + out[y + 1][k]) / 2 for k in out[y - 1]}
                filled.append(y)
            else:
                raise SystemExit(f"popolazione dell'OMS: manca il {y} e non si può stimare")
        gap = (out[y]["m"] + out[y]["f"]) / pop_istat[y] - 1
        if abs(gap) > 0.03:
            raise SystemExit(f"popolazione dell'OMS {y}: {gap:+.1%} rispetto a quella implicita nei quozienti ISTAT")
    return out, filled


def group(cause):
    h = cause[:3]
    if h == "X99":
        return "taglio"
    if h in ("X93", "X94", "X95"):
        return "fuoco"
    return "altro"


def is_assault(cause):
    h = cause[:3]
    if len(h) < 3 or not h[1:].isdigit():
        return False
    n = int(h[1:])
    return (h[0] == "X" and 85 <= n <= 99) or (h[0] == "Y" and 0 <= n <= 9)


def load_who():
    rows = []
    for path in who_files():
        with zipfile.ZipFile(path) as z:
            for member in z.namelist():
                with z.open(member) as fb:
                    r = csv.reader(io.TextIOWrapper(fb, encoding="latin-1", newline=""))
                    head = next(r)
                    ix = {k: i for i, k in enumerate(head)}
                    for row in r:
                        if row[ix["Country"]] != ITALY or row[ix["Admin1"]] or row[ix["SubDiv"]]:
                            continue
                        if not is_assault(row[ix["Cause"]]):
                            continue
                        rows.append({k: row[i] for k, i in ix.items()})
    if not rows:
        raise SystemExit("nessuna riga per l'Italia nei file dell'OMS")
    return rows


def num(v):
    return int(v) if v and v.strip() else 0


def build_deaths(rows):
    years = sorted({int(r["Year"]) for r in rows})
    if years[0] != FIRST or years != list(range(FIRST, years[-1] + 1)):
        raise SystemExit(f"anni dell'OMS inattesi: {years}")
    sexes = {r["Sex"] for r in rows}
    if not sexes <= {"1", "2", "9"}:
        raise SystemExit(f"sesso con codici inattesi: {sexes}")
    unknown_sex = sum(num(r["Deaths1"]) for r in rows if r["Sex"] == "9")
    if unknown_sex:
        log(f"  {unknown_sex} morti con sesso non indicato: contano solo nei totali")
    # una categoria a tre e a quattro caratteri nello stesso anno si conterebbe due volte
    seen = {}
    for r in rows:
        c = r["Cause"]
        seen.setdefault((r["Year"], c[:3]), set()).add(len(c))
    double = [k for k, v in seen.items() if len(v) > 1]
    if double:
        raise SystemExit(f"stessa causa a tre e a quattro caratteri, si conterebbe due volte: {double[:5]}")

    Y = years
    z = lambda: [0] * len(Y)  # noqa: E731
    out = {k: z() for k in ("tot", "taglio", "fuoco", "altro")}
    sex = {s: {k: z() for k in ("tot", "taglio", "fuoco")} for s in ("m", "f")}
    ages = {k: {a: z() for a, _, _ in AGES} for k in ("tot", "taglio")}
    age_unknown = {"tot": z(), "taglio": z()}
    for r in rows:
        if r["Frmat"] != "00":
            raise SystemExit(f"formato delle età inatteso ({r['Frmat']}) nel {r['Year']}, causa {r['Cause']}")
        i = Y.index(int(r["Year"]))
        n = num(r["Deaths1"])
        parts = [num(r[f"Deaths{k}"]) for k in range(2, 27)]
        if sum(parts) != n:
            raise SystemExit(f"le età non sommano il totale: {r['Year']} {r['Cause']} sesso {r['Sex']}: {sum(parts)} contro {n}")
        g = group(r["Cause"])
        out["tot"][i] += n
        out[g][i] += n
        s = {"1": "m", "2": "f"}.get(r["Sex"])
        if s:
            sex[s]["tot"][i] += n
            if g != "altro":
                sex[s][g][i] += n
        for k in ("tot", "taglio"):
            if k == "tot" or g == "taglio":
                for a, lo, hi in AGES:
                    ages[k][a][i] += sum(num(r[f"Deaths{j}"]) for j in range(lo, hi + 1))
                age_unknown[k][i] += num(r["Deaths26"])
    for i, y in enumerate(Y):
        for k in ("tot", "taglio", "fuoco"):
            if sex["m"][k][i] + sex["f"][k][i] > out[k][i] or (not unknown_sex and sex["m"][k][i] + sex["f"][k][i] != out[k][i]):
                raise SystemExit(f"uomini e donne non sommano il totale ({k}, {y})")
    return {"years": Y, **out, "sesso": sex, "eta": ages, "eta_ignota": age_unknown}


def rr_test(n1, p1, n0, p0):
    """Rapporto tra due tassi e test z sul logaritmo, come rrTest in vc.js."""
    if not n1 or not n0:
        return None
    rr = (n1 / p1) / (n0 / p0)
    se = math.sqrt(1 / n1 + 1 / n0)
    return {"n0": n0, "n1": n1, "rr": round(rr, 4), "z": round(math.log(rr) / se, 2),
            "lo": round(math.exp(math.log(rr) - 1.96 * se), 4), "hi": round(math.exp(math.log(rr) + 1.96 * se), 4)}


def build():
    tab = json.load(open(os.path.join(HERE, "coltelli_tabelle.json"), encoding="utf-8"))
    pol = tab["omicidi_polizia"]
    if not (len(pol["anni"]) == len(pol["n"]) == len(pol["tasso"])):
        raise SystemExit("omicidi della polizia: anni, conteggi e tassi di lunghezza diversa")
    # popolazione media dell'anno implicita nel quoziente ISTAT: serve per i tassi dei certificati di morte
    pop = {y: n / t * 1e5 for y, n, t in zip(pol["anni"], pol["n"], pol["tasso"])}

    for b in tab["armi_polizia"]:
        for k in ("tot", "m", "f"):
            d = b.get(k) or {}
            if k == "tot" or len(d) >= 4:
                s = sum(d.values())
                if abs(s - 100) > 0.3:
                    raise SystemExit(f"armi {b['anno']} ({k}): le quote sommano {s}, non 100")
        if b.get("n_taglio") and abs(100 * b["n_taglio"] / b["n"] - b["tot"]["taglio"]) > 0.1:
            raise SystemExit(f"armi {b['anno']}: {b['n_taglio']} su {b['n']} non è il {b['tot']['taglio']}%")
        y = b["anno"]
        if b["n"] != pol["n"][pol["anni"].index(y)]:
            raise SystemExit(f"armi {y}: {b['n']} omicidi, ma la tavola A.5 ne dà {pol['n'][pol['anni'].index(y)]}")

    log("OMS: leggo le morti per aggressione in Italia")
    M = build_deaths(load_who())
    Y = M["years"]
    log(f"  {Y[0]}-{Y[-1]}: {M['tot'][0]} morti per aggressione nel {Y[0]}, {M['tot'][-1]} nel {Y[-1]}; "
        f"con un'arma da taglio {M['taglio'][0]} e {M['taglio'][-1]}")

    # certificati e polizia: quanti omicidi della polizia ritrovano i certificati, e le quote per arma a confronto
    cover = {}
    for i, y in enumerate(Y):
        if y in pop:
            c = M["tot"][i] / pol["n"][pol["anni"].index(y)]
            cover[y] = round(c, 3)
            if not 0.7 <= c <= 1.0:
                raise SystemExit(f"{y}: i certificati contano {M['tot'][i]} morti per aggressione, la polizia "
                                 f"{pol['n'][pol['anni'].index(y)]} omicidi ({c:.0%}): troppo lontani")
    log(f"  i certificati ritrovano tra il {min(cover.values()):.0%} e il {max(cover.values()):.0%} degli omicidi contati dalla polizia")
    for b in tab["armi_polizia"]:
        y = b["anno"]
        if y not in Y:
            continue
        i = Y.index(y)
        for k in ("taglio", "fuoco"):
            q = 100 * M[k][i] / M["tot"][i]
            if abs(q - b["tot"][k]) > 5:
                raise SystemExit(f"{y}: quota {k} {q:.1f}% nei certificati, {b['tot'][k]}% per la polizia")
            log(f"  {y}, {k}: {q:.1f}% nei certificati, {b['tot'][k]}% per la polizia")

    # tassi per milione di abitanti, con la popolazione implicita nei quozienti ISTAT
    rate = {k: [round(M[k][i] / pop[y] * 1e6, 3) for i, y in enumerate(Y)] for k in ("tot", "taglio", "fuoco", "altro")}

    # uomini, donne e giovani si confrontano con la popolazione dello stesso sesso o della stessa età (OMS)
    wpop, filled = load_pop(Y, pop)
    log(f"  popolazione dell'OMS: tra 15 e 29 anni {wpop[Y[0]]['15-29']:,.0f} nel {Y[0]}, {wpop[Y[-1]]['15-29']:,.0f} nel {Y[-1]}"
        + (f"; stimati a metà tra i vicini: {filled}" if filled else ""))

    def tri(k, ys, src=None, den=None):
        src = src or M[k]
        return sum(src[Y.index(y)] for y in ys), sum((wpop[y][den] if den else pop[y]) for y in ys)

    last3 = Y[-3:]
    first3 = Y[:3]
    pre = [y for y in range(2017, 2020)]
    mid = [y for y in range(2013, 2016)]
    test = {}
    for name, base in (("primi", first3), ("pre_covid", pre), ("meta_anni_10", mid)):
        test[name] = {"anni": [base[0], base[-1]], "contro": [last3[0], last3[-1]]}
        for k in ("taglio", "fuoco", "tot"):
            n1, p1 = tri(k, last3)
            n0, p0 = tri(k, base)
            test[name][k] = rr_test(n1, p1, n0, p0)
        for a in ("15-29",):
            n1, p1 = tri(None, last3, M["eta"]["taglio"][a], a)
            n0, p0 = tri(None, base, M["eta"]["taglio"][a], a)
            test[name]["taglio_" + a] = rr_test(n1, p1, n0, p0)
        for s in ("m", "f"):
            n1, p1 = tri(None, last3, M["sesso"][s]["taglio"], s)
            n0, p0 = tri(None, base, M["sesso"][s]["taglio"], s)
            test[name]["taglio_" + s] = rr_test(n1, p1, n0, p0)
    for name, t in test.items():
        log(f"  {name} {t['anni']} → {t['contro']}: taglio rr {t['taglio']['rr']} z {t['taglio']['z']}, fuoco rr {t['fuoco']['rr']} "
            f"z {t['fuoco']['z']}, 15-29 rr {t['taglio_15-29']['rr']} z {t['taglio_15-29']['z']}")

    pm = tab["porto_minori"]
    if len(pm["anni"]) != len(pm["n"]):
        raise SystemExit("porto d'armi dei minorenni: anni e conteggi di lunghezza diversa")

    data = {
        "meta": {
            "built": date.today().isoformat(), "years": Y, "last": Y[-1], "pop_stimata": filled,
            "nota": "Morti per aggressione dai certificati di morte (ISTAT, cause di morte, attraverso il WHO Mortality Database); "
                    "omicidi e armi dalle statistiche delle forze di polizia (ISTAT su dati del Ministero dell'Interno).",
            "sources": [
                {"id": "WHO Mortality Database", "label": "Organizzazione mondiale della sanità, WHO Mortality Database, dati grezzi ICD-10 "
                 "(aggiornamento di febbraio 2026): morti in Italia per aggressione (X85-Y09), con un oggetto tagliente o appuntito (X99) "
                 "e con un'arma da fuoco (X93-X95), per anno, sesso ed età, dall'indagine ISTAT sui decessi e le cause di morte; popolazione per sesso ed età "
                 "dello stesso database. Uso non commerciale",
                 "en": "World Health Organization, WHO Mortality Database, raw ICD-10 data (February 2026 update): deaths in Italy from assault "
                 "(X85-Y09), by a sharp object (X99) and by firearm (X93-X95), by year, sex and age, from ISTAT’s survey of deaths and causes of death; "
                 "population by sex and age from the same database. Non-commercial use"},
                {"id": "Le vittime di omicidio", "label": "ISTAT, Le vittime di omicidio, rapporti sugli anni 2021, 2022, 2023 e 2024, e appendice "
                 "statistica del 2024 (tavola A.5), su dati del Ministero dell'Interno, Direzione centrale della polizia criminale: omicidi volontari "
                 "consumati e mezzo usato. Tabelle copiate in scripts/coltelli_tabelle.json",
                 "en": "ISTAT, Homicide victims, reports on 2021, 2022, 2023 and 2024, and the 2024 statistical annex (table A.5), on data from the "
                 "Ministry of the Interior, Central Directorate of Criminal Police: intentional homicides and the means used. Tables copied into scripts/coltelli_tabelle.json"},
                {"id": "(Dis)armati", "label": "Save the Children Italia, (Dis)armati (marzo 2026), su dati del Servizio analisi criminale del "
                 "Ministero dell'Interno: minorenni denunciati o arrestati per porto di armi od oggetti atti ad offendere, 2014, 2019, 2024 e primo semestre 2025",
                 "en": "Save the Children Italia, (Dis)armati (March 2026), on data from the Criminal Analysis Service of the Ministry of the Interior: "
                 "minors reported or arrested for carrying weapons or objects that can cause harm, 2014, 2019, 2024 and the first half of 2025"},
            ],
        },
        "morti": {k: M[k] for k in ("tot", "taglio", "fuoco", "altro")},
        "tassi": rate,
        "sesso": M["sesso"],
        "eta": M["eta"],
        "eta_ignota": M["eta_ignota"],
        "polizia": {
            "anni": pol["anni"], "omicidi": pol["n"],
            "copertura": {str(y): c for y, c in cover.items()},
            "armi": [{k: b[k] for k in ("anno", "n", "tot", "m", "f", "stranieri_taglio", "italiani_taglio", "n_taglio") if k in b}
                     for b in tab["armi_polizia"]],
        },
        "porto": {"anni": pm["anni"], "n": pm["n"], "semestre_2025": pm["primo_semestre_2025"]},
        "test": test,
    }
    path = os.path.join(OUT, "coltelli.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    log(f"scritto data/coltelli.json ({os.path.getsize(path) // 1024} KB), {Y[0]}-{Y[-1]}")


if __name__ == "__main__":
    build()
