#!/usr/bin/env python3
"""Atlante della Sicurezza — l'Italia in Europa (europa/index.html).

Scarica da Eurostat (API di diffusione, formato JSON-stat) i reati registrati dalla polizia, le donne uccise da partner
o familiari, le persone detenute, la capienza delle carceri e la quota di persone che segnalano criminalità nella zona
in cui vivono, per i 27 paesi dell'Unione europea più Norvegia, Svizzera e Islanda. Scrive data/europa.json e la carta
data/europa.topo.json (confini GISCO della Commissione europea, scala 1:20 milioni, solo i paesi attorno all'Europa).

Uso:  python3 scripts/build_europa.py        (dalla cartella atlante-della-sicurezza/)
Riusa la cache e le funzioni di scripts/build_data.py: per un anno nuovo vanno tolti i file eurostat_eu_*.json da
scripts/.cache. Prima di scrivere controlla che i numeri italiani di Eurostat tornino con quelli ISTAT di data/vc.json
(stessa fonte, la banca dati delle forze di polizia, ma classificata con le voci internazionali ICCS).

Le mediane e i quartili si calcolano solo sui 27 paesi dell'Unione: Eurostat non pubblica un valore UE per i reati e
per le carceri. Per la percezione, invece, pubblica la media UE (EU27_2020), che si tiene accanto alla mediana.
"""
import json
import os
import re
import statistics
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_data import OUT, fetch, log  # noqa: E402

EUROSTAT = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/{flow}?{query}&lang=EN"
GISCO = "https://gisco-services.ec.europa.eu/distribution/v2/countries/topojson/CNTR_RG_20M_2020_4326.json"

EU27 = "BE BG CZ DK DE EE IE EL ES FR HR IT CY LV LT LU HU MT NL AT PL PT RO SI SK FI SE".split()
ALTRI = ["NO", "CH", "IS"]  # fuori dall'Unione, nei grafici ma non nelle mediane
PAESI = EU27 + ALTRI
# Nomi più comuni di quelli della codelist ISTAT («Ceca, Repubblica»); la Grecia per Eurostat è EL, per l'ISTAT GR.
NOMI_IT = {"CZ": "Repubblica Ceca", "EL": "Grecia"}
NOMI_EN = {"CZ": "Czechia", "EL": "Greece"}
# La carta: i paesi il cui riquadro tocca questa finestra (gradi), così attorno all'Europa ci sono i vicini, in grigio.
FRAME = (-26.0, 27.0, 48.0, 72.0)

# I reati: id, voce ICCS, anni della media (3 per gli omicidi: in un paese piccolo pochi casi spostano il tasso di
# molto), e se il confronto tra paesi regge (True), regge con cautela («cauto») o non regge (False).
REATI = [
    ("omicidi", "ICCS0101", 3, True),
    ("rapine", "ICCS0401", 1, "cauto"),
    ("furti_casa", "ICCS05012", 1, "cauto"),
    ("veicoli", "ICCS05021", 1, "cauto"),
    ("furti", "ICCS0502", 1, "cauto"),
    ("aggressioni", "ICCS020111", 1, False),
    ("violenza_sessuale", "ICCS0301", 1, False),
    ("droga", "ICCS0601", 1, False),
    ("truffe", "ICCS0701", 1, False),
    ("corruzione", "ICCS0703", 1, False),
]


def jsonstat(flow, query, cache_name):
    """Valori di un dataset Eurostat: {(valore di ogni dimensione libera, nell'ordine dell'API): valore}, più le
    dimensioni libere e le etichette dei paesi. Una dimensione con un solo valore (il filtro) non entra nella chiave."""
    log(f"Eurostat {flow} [{query}]")
    d = json.loads(fetch(EUROSTAT.format(flow=flow, query=query), cache_name))
    if "error" in d:
        raise SystemExit(f"{flow}: {d['error']}")
    ids, size = d["id"], d["size"]
    cats = {k: sorted(d["dimension"][k]["category"]["index"], key=d["dimension"][k]["category"]["index"].get) for k in ids}
    free = [k for k in ids if len(cats[k]) > 1]
    out = {}
    for i, v in d["value"].items():
        i, key = int(i), {}
        for k, s in zip(reversed(ids), reversed(size)):
            key[k] = cats[k][i % s]
            i //= s
        out[tuple(key[k] for k in free)] = v
    flags = [f for f in (d.get("status") or {}).values()]
    if flags:
        log(f"  {flow}: {len(flags)} valori con un flag ({sorted(set(flags))}), tenuti come sono")
    return free, out, d["dimension"]["geo"]["category"]["label"]


def anni(lo, hi):
    return [str(y) for y in range(lo, hi + 1)]


def eu_stats(v, years):
    """Mediana e quartili (come d3.quantile) dei paesi dell'Unione con un valore, anno per anno, e quanti sono."""
    out = {"med": [], "q1": [], "q3": [], "n": []}
    for i in range(len(years)):
        xs = sorted(v[g][i] for g in EU27 if g in v and v[g][i] is not None)
        if len(xs) < 10:
            for k in ("med", "q1", "q3"):
                out[k].append(None)
            out["n"].append(len(xs))
            continue
        q = statistics.quantiles(xs, n=4, method="inclusive")
        out["med"].append(round(statistics.median(xs), 3))
        out["q1"].append(round(q[0], 3))
        out["q3"].append(round(q[2], 3))
        out["n"].append(len(xs))
    return out


def ultimo(v, years, win):
    """Il valore da mettere sulla carta: l'ultimo anno (o gli ultimi `win` anni, in media) con abbastanza paesi
    dell'Unione, almeno l'80% del massimo di paesi che l'indicatore ha mai avuto. Un paese entra solo con tutti gli
    anni della finestra."""
    cov = [sum(1 for g in EU27 if g in v and v[g][i] is not None) for i in range(len(years))]
    need = 0.8 * max(cov)
    i1 = max(i for i in range(len(years)) if cov[i] >= need and (win == 1 or all(cov[j] >= need for j in range(i - win + 1, i + 1))))
    i0 = i1 - win + 1
    vals = {}
    for g in PAESI:
        if g not in v:
            continue
        xs = v[g][i0:i1 + 1]
        if all(x is not None for x in xs):
            vals[g] = round(sum(xs) / len(xs), 3)
    eu = sorted(vals[g] for g in EU27 if g in vals)
    rank = sorted((g for g in EU27 if g in vals), key=lambda g: -vals[g])
    return {"y0": int(years[i0]), "y1": int(years[i1]), "v": vals, "med": round(statistics.median(eu), 3), "n": len(eu),
            "rank": rank.index("IT") + 1 if "IT" in rank else None}


def serie(vals, years, ndig):
    return {g: [None if vals.get((g, y)) is None else round(vals[(g, y)], ndig) for y in years] for g in PAESI if any(vals.get((g, y)) is not None for y in years)}


def build_reati():
    free, R, labels = jsonstat("crim_off_cat", "unit=P_HTHAB", "eurostat_eu_crim_off_cat_rate.json")
    _, N, _ = jsonstat("crim_off_cat", "unit=NR", "eurostat_eu_crim_off_cat_nr.json")
    assert free == ["iccs", "geo", "time"], free
    years = anni(2008, max(int(k[2]) for k in R))
    ind = {}
    for key, iccs, win, conf in REATI:
        v = serie({(g, y): x for (c, g, y), x in R.items() if c == iccs}, years, 3)
        n = serie({(g, y): x for (c, g, y), x in N.items() if c == iccs}, years, 0)
        ind[key] = {"years": [int(y) for y in years], "win": win, "conf": conf, "iccs": iccs, "v": v,
                    "n": {g: [None if x is None else int(x) for x in s] for g, s in n.items()}, "eu": eu_stats(v, years), "last": ultimo(v, years, win)}
    return ind, labels


def build_donne():
    free, R, _ = jsonstat("crim_hom_vrel", "sex=F&pers_cat=IPTN_FAM&unit=P_HTHAB", "eurostat_eu_crim_hom_vrel_rate.json")
    _, N, _ = jsonstat("crim_hom_vrel", "sex=F&pers_cat=IPTN_FAM&unit=NR", "eurostat_eu_crim_hom_vrel_nr.json")
    assert free == ["geo", "time"], free
    years = anni(2008, max(int(k[1]) for k in R))
    v, n = serie(R, years, 3), serie(N, years, 0)
    return {"years": [int(y) for y in years], "win": 3, "conf": True, "v": v,
            "n": {g: [None if x is None else int(x) for x in s] for g, s in n.items()}, "eu": eu_stats(v, years), "last": ultimo(v, years, 3)}


def build_carceri():
    free, C, _ = jsonstat("crim_pris_cap", "unit=NR", "eurostat_eu_crim_pris_cap.json")
    assert free == ["indic_cr", "geo", "time"], free
    _, P, _ = jsonstat("crim_pris_ctz", "unit=NR", "eurostat_eu_crim_pris_ctz_nr.json")
    _, PR, _ = jsonstat("crim_pris_ctz", "unit=P_HTHAB&citizen=TOTAL", "eurostat_eu_crim_pris_ctz_rate.json")
    years = anni(2008, max(int(k[2]) for k in C))
    held = {(g, y): x for (k, g, y), x in C.items() if k == "PRIS_ACT_CAP"}
    cap = {(g, y): x for (k, g, y), x in C.items() if k == "PRIS_OFF_CAP"}
    occ = {k: 100 * held[k] / cap[k] for k in held if cap.get(k)}
    tot = {(g, y): x for (c, g, y), x in P.items() if c == "TOTAL"}
    forn = {(g, y): x for (c, g, y), x in P.items() if c == "FOR"}
    share = {k: 100 * forn[k] / tot[k] for k in forn if tot.get(k)}
    out = {}
    v = serie(occ, years, 1)
    out["affollamento"] = {"years": [int(y) for y in years], "win": 1, "conf": True, "v": v,
                           "n": serie(held, years, 0), "cap": serie(cap, years, 0), "eu": eu_stats(v, years), "last": ultimo(v, years, 1)}
    v = serie(PR, years, 1)
    out["detenuti"] = {"years": [int(y) for y in years], "win": 1, "conf": True, "v": v, "n": serie(tot, years, 0), "eu": eu_stats(v, years), "last": ultimo(v, years, 1)}
    v = serie(share, years, 1)
    out["stranieri"] = {"years": [int(y) for y in years], "win": 1, "conf": True, "v": v, "n": serie(forn, years, 0), "tot": serie(tot, years, 0),
                        "eu": eu_stats(v, years), "last": ultimo(v, years, 1)}
    for k in ("affollamento", "detenuti", "stranieri", ):
        for g, s in out[k]["n"].items():
            out[k]["n"][g] = [None if x is None else int(x) for x in s]
    for g, s in out["affollamento"]["cap"].items():
        out["affollamento"]["cap"][g] = [None if x is None else int(x) for x in s]
    for g, s in out["stranieri"]["tot"].items():
        out["stranieri"]["tot"][g] = [None if x is None else int(x) for x in s]
    for k in out:
        if out[k]["last"]["v"].get("IT") is None:
            raise SystemExit(f"{k}: manca l'Italia nell'ultimo anno")
    a = out["affollamento"]["last"]["v"]
    if not all(20 < x < 300 for x in a.values()):
        raise SystemExit(f"affollamento fuori scala: {a}")
    return out


def build_zona():
    free, Z, _ = jsonstat("sdg_16_20", "rskpovth=TOTAL", "eurostat_eu_sdg_16_20.json")
    assert free == ["geo", "time"], free
    ys = sorted({int(k[1]) for k in Z})
    years = anni(ys[0], ys[-1])
    v = serie(Z, years, 1)
    agg = [None if Z.get(("EU27_2020", y)) is None else round(Z[("EU27_2020", y)], 1) for y in years]
    return {"years": [int(y) for y in years], "win": 1, "conf": True, "v": v, "agg": agg, "eu": eu_stats(v, years), "last": ultimo(v, years, 1)}


def check_istat(reati):
    """I numeri italiani di Eurostat vengono dalla stessa banca dati delle forze di polizia dei delitti ISTAT della home
    (data/vc.json), contati allo stesso stadio (quando la polizia li comunica all'autorità giudiziaria), ma raggruppati
    secondo le voci internazionali. Dove le voci coincidono devono tornare: omicidi e rapine entro il 5%, furti in
    abitazione uguali, furti (Eurostat li conta senza i furti in casa) entro il 5% dei furti ISTAT meno quelli in casa.
    I furti di veicoli non coincidono (Eurostat comprende moto, motorini e parti di veicoli: un terzo in più) e non si
    controllano."""
    vc = json.load(open(os.path.join(OUT, "vc.json"), encoding="utf-8"))
    Y, n = vc["meta"]["years"], vc["italy"]["n"]
    ry = reati["omicidi"]["years"]
    common = [y for y in ry if y in Y][-3:]
    tol = {"omicidi": ("INTENHOM", 0.06), "rapine": ("ROBBER", 0.05), "furti_casa": ("BURGTHEF", 0.01)}
    for y in common:
        i, j = Y.index(y), ry.index(y)
        for k, (t, tl) in tol.items():
            a, e = n[t][i], reati[k]["n"]["IT"][j]
            if a is None or e is None or abs(e / a - 1) > tl:
                raise SystemExit(f"{k} {y}: Eurostat {e}, ISTAT {a} ({t}), oltre il {tl:.0%}")
        a, e = n["THEFT"][i] - n["BURGTHEF"][i], reati["furti"]["n"]["IT"][j]
        if abs(e / a - 1) > 0.05:
            raise SystemExit(f"furti {y}: Eurostat {e}, ISTAT senza furti in casa {a}")
        log(f"  {y}: omicidi {reati['omicidi']['n']['IT'][j]} (ISTAT {n['INTENHOM'][i]}), rapine {reati['rapine']['n']['IT'][j]} "
            f"(ISTAT {n['ROBBER'][i]}), furti in casa uguali, furti {e} (ISTAT senza furti in casa {a}): tornano")
    return common


def build_map():
    """La carta: dai confini del mondo GISCO 1:20 milioni tiene i paesi il cui riquadro tocca FRAME e solo gli archi
    che usano. Le coordinate restano quantizzate come nel file GISCO (transform)."""
    topo = json.loads(fetch(GISCO, "gisco_cntr_20m.json"))
    name = next(iter(topo["objects"]))
    sx, sy = topo["transform"]["scale"]
    tx, ty = topo["transform"]["translate"]
    boxes = []
    for arc in topo["arcs"]:
        x = y = 0
        xs, ys = [], []
        for dx, dy in arc:
            x += dx
            y += dy
            xs.append(x * sx + tx)
            ys.append(y * sy + ty)
        boxes.append((min(xs), min(ys), max(xs), max(ys)))

    def arcs_of(g):
        def walk(a):
            for e in a:
                if isinstance(e, list):
                    yield from walk(e)
                else:
                    yield e if e >= 0 else ~e
        return list(walk(g["arcs"]))

    keep = []
    for g in topo["objects"][name]["geometries"]:
        if "arcs" not in g:
            continue
        bs = [boxes[i] for i in arcs_of(g)]
        x0, y0, x1, y1 = min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs)
        if x1 < FRAME[0] or x0 > FRAME[2] or y1 < FRAME[1] or y0 > FRAME[3]:
            continue
        keep.append(g)
    used = sorted({i for g in keep for i in arcs_of(g)})
    new = {old: k for k, old in enumerate(used)}

    def remap(a):
        return [remap(e) if isinstance(e, list) else (new[e] if e >= 0 else ~new[~e]) for e in a]

    geoms = [{"type": g["type"], "id": g["properties"]["CNTR_ID"], "arcs": remap(g["arcs"])} for g in keep]
    missing = [g for g in PAESI if g not in {x["id"] for x in geoms}]
    if missing:
        raise SystemExit(f"carta: mancano {missing}")
    out = {"type": "Topology", "transform": topo["transform"], "arcs": [topo["arcs"][i] for i in used],
           "objects": {"paesi": {"type": "GeometryCollection", "geometries": geoms}}}
    path = os.path.join(OUT, "europa.topo.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"))
    log(f"scritto data/europa.topo.json ({os.path.getsize(path) // 1024} KB), {len(geoms)} paesi, {len(used)} archi")


def build():
    reati, labels = build_reati()
    common = check_istat(reati)
    ind = dict(reati)
    ind["donne"] = build_donne()
    ind.update(build_carceri())
    ind["zona"] = build_zona()
    it_raw = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "paesi_it.json"), encoding="utf-8"))
    paesi = []
    for g in PAESI:
        it = NOMI_IT.get(g) or re.sub(r"\s*\(ex [^)]*\)", "", it_raw.get(g, ""))
        en = NOMI_EN.get(g) or labels.get(g, g)
        if not it:
            raise SystemExit(f"{g}: nessun nome italiano")
        paesi.append({"id": g, "it": it, "en": en, "ue": g in EU27})
    for k, d in ind.items():
        L = d["last"]
        log(f"  {k:18} {L['y0']}–{L['y1']}  Italia {L['v'].get('IT')}  mediana UE {L['med']} su {L['n']} paesi  Italia {L['rank']}ª")
    data = {
        "meta": {
            "built": date.today().isoformat(), "ue": EU27, "altri": ALTRI, "istat_check": common,
            "nota": "Reati registrati dalla polizia, donne uccise da partner o familiari, persone detenute e capienza delle carceri, "
                    "persone che segnalano criminalità o vandalismo nella zona: Eurostat, per i 27 paesi dell'Unione europea più "
                    "Norvegia, Svizzera e Islanda. Mediane e quartili sui soli 27 paesi dell'Unione.",
            "sources": [
                {"id": "crim_off_cat", "label": "Eurostat, Reati registrati dalla polizia, per tipo di reato (classificazione internazionale ICCS)",
                 "en": "Eurostat, Police-recorded offences by offence category (ICCS international classification)"},
                {"id": "crim_hom_vrel", "label": "Eurostat, Vittime di omicidio volontario per relazione con l’autore e sesso",
                 "en": "Eurostat, Intentional homicide victims by victim-offender relationship and sex"},
                {"id": "crim_pris_cap", "label": "Eurostat, Capienza delle carceri e persone detenute",
                 "en": "Eurostat, Prison capacity and number of persons held"},
                {"id": "crim_pris_ctz", "label": "Eurostat, Persone detenute per cittadinanza",
                 "en": "Eurostat, Prisoners by citizenship"},
                {"id": "sdg_16_20", "label": "Eurostat, Persone che dicono di vivere in una zona con criminalità, violenza o vandalismo (indagine EU-SILC)",
                 "en": "Eurostat, Population reporting occurrence of crime, violence or vandalism in their area (EU-SILC survey)"},
                {"id": "CNTR_RG_20M_2020", "label": "Commissione europea, GISCO: confini dei paesi, scala 1:20 milioni (© EuroGeographics per i confini amministrativi)",
                 "en": "European Commission, GISCO: country boundaries, 1:20 million scale (© EuroGeographics for the administrative boundaries)"},
                {"id": "crim_gen_reg", "label": "Eurostat, Reati registrati dalla polizia per regione NUTS 3 (per la carta delle regioni e delle province)",
                 "en": "Eurostat, Police-recorded offences by NUTS 3 region (for the map of regions and provinces)"},
                {"id": "NUTS_RG_10M", "label": "Commissione europea, GISCO: confini delle regioni NUTS 2021 e 2024, scala 1:10 milioni (© EuroGeographics per i confini amministrativi)",
                 "en": "European Commission, GISCO: NUTS 2021 and 2024 region boundaries, 1:10 million scale (© EuroGeographics for the administrative boundaries)"},
            ],
        },
        "paesi": paesi,
        "ind": ind,
    }
    # il terrorismo: tabelle di Europol copiate a mano (scripts/tesat_tabelle.json), con la loro fonte in fondo a meta.sources
    from build_europa_tesat import add as add_tesat
    add_tesat(data)
    path = os.path.join(OUT, "europa.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    log(f"scritto data/europa.json ({os.path.getsize(path) // 1024} KB)")
    build_map()


if __name__ == "__main__":
    build()
    import build_europa_regioni  # la carta delle regioni e delle province
    build_europa_regioni.build()
