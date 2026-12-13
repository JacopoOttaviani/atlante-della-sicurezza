#!/usr/bin/env python3
"""Atlante della Sicurezza — la carta grande di «L'Italia in Europa»: i reati regione per regione (NUTS 2) e provincia
per provincia (NUTS 3), per i 27 paesi dell'Unione europea più Norvegia, Svizzera e Islanda.

Scarica da Eurostat la tabella crim_gen_reg (reati registrati dalla polizia per regione NUTS) e i confini NUTS di GISCO
(scala 1:10 milioni, versioni 2021 e 2024), e scrive:
  data/europa_regioni.json        i valori, regione per regione, e quelli nazionali della stessa tabella
  data/europa_nuts2.topo.json     i confini delle regioni (NUTS 2), ritagliati sulla cornice della carta
  data/europa_nuts3.topo.json     i confini delle province (NUTS 3)

Uso:  python3 scripts/build_europa_regioni.py   (lo lancia anche scripts/build_europa.py, alla fine)
Per un anno nuovo vanno tolti da scripts/.cache i file eurostat_eu_reg_* (e, se GISCO pubblica una nuova versione
dei confini, gisco_nuts_*).

Le scelte, e perché:
- Un anno solo per ogni paese, lo stesso in tutte le sue regioni: l'ultimo in cui almeno l'85% delle sue province ha il
  dato. Dal 2024 Eurostat usa i confini NUTS 2024, prima quelli del 2021: per ogni paese si prende la versione con cui i
  codici tornano. L'Italia nel 2024 ha il dato per 53 province su 107 (mancano Nord-est e Centro): resta al 2023.
- Solo i reati che la pagina confronta: omicidi, rapine, furti in abitazione, furti di veicoli a motore e furti (esclusi
  quelli in casa). Le aggressioni no: tra paesi non si confrontano. Gli omicidi sono la somma degli ultimi tre anni con il
  dato divisa per la somma delle popolazioni: in una provincia ce ne sono pochi, e un anno solo direbbe poco.
- Le province della Sardegna no: Eurostat mette i casi delle quattro province storiche sotto i codici NUTS 2021 delle
  cinque nuove, ma li divide per la popolazione delle nuove (Cagliari risulta il 74% sopra l'ISTAT, il Sud Sardegna non
  c'è). La regione Sardegna (NUTS 2) torna.
- Prima di scrivere, le province italiane si confrontano con i tassi ISTAT di data/province.json: rapine e furti in
  abitazione devono tornare entro il 3%.
"""
import json
import os
import re
import sys
import unicodedata
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_data import OUT, fetch, log  # noqa: E402
from build_europa import EU27, ALTRI, FRAME  # noqa: E402

TSV = "https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/crim_gen_reg/?format=TSV&compressed=false"
NUTS = "https://gisco-services.ec.europa.eu/distribution/v2/nuts/topojson/NUTS_RG_10M_{v}_4326_LEVL_{l}.json"
PAESI = EU27 + ALTRI
VERSIONI = (2024, 2021)
ANNI = list(range(2024, 2018, -1))  # dal più recente
SOGLIA = 0.85
# i reati della carta, nell'ordine dei dati: id, voce ICCS
REATI = [("omicidi", "ICCS0101"), ("rapine", "ICCS0401"), ("furti_casa", "ICCS05012"), ("veicoli", "ICCS050211"), ("furti", "ICCS0502")]
SARDEGNA = {"ITG2D", "ITG2E", "ITG2F", "ITG2G", "ITG2H"}  # NUTS 3 2021: i conteggi sono delle province storiche


def leggi_tsv():
    """{(unità, voce, geo): {anno: valore}} dalla tabella crim_gen_reg."""
    log("Eurostat crim_gen_reg (TSV)")
    txt = fetch(TSV, "eurostat_eu_reg_crim_gen_reg.tsv")
    lines = txt.splitlines()
    head = lines[0].split("\t")
    if not head[0].startswith("freq,unit,iccs,geo"):
        raise SystemExit(f"crim_gen_reg: intestazione inattesa {head[0]}")
    years = [int(h.strip()) for h in head[1:]]
    out = {}
    for line in lines[1:]:
        p = line.split("\t")
        _, unit, iccs, geo = p[0].split(",")
        d = {}
        for y, v in zip(years, p[1:]):
            m = re.match(r"^\s*([\d.]+)", v)
            if m:
                d[y] = float(m.group(1))
        out[(unit, iccs, geo)] = d
    return out


def leggi_nuts(v, lvl):
    t = json.loads(fetch(NUTS.format(v=v, l=lvl), f"gisco_nuts_{v}_l{lvl}_10m.json"))
    return t


def decodifica(topo):
    """Gli archi in coordinate assolute (gradi)."""
    sx, sy = topo["transform"]["scale"]
    tx, ty = topo["transform"]["translate"]
    arcs = []
    for arc in topo["arcs"]:
        x = y = 0
        pts = []
        for dx, dy in arc:
            x += dx
            y += dy
            pts.append((x * sx + tx, y * sy + ty))
        arcs.append(pts)
    return arcs


def archi_di(g):
    def walk(a):
        for e in a:
            if isinstance(e, list):
                yield from walk(e)
            else:
                yield e if e >= 0 else ~e
    return list(walk(g["arcs"]))


def in_cornice(g, arcs):
    xs = [p[0] for i in archi_di(g) for p in arcs[i]]
    ys = [p[1] for i in archi_di(g) for p in arcs[i]]
    return not (max(xs) < FRAME[0] or min(xs) > FRAME[2] or max(ys) < FRAME[1] or min(ys) > FRAME[3])


def forme(lvl):
    """Per ogni versione: {id: (geometria, nome, paese)} delle regioni dei PAESI dentro la cornice, e gli archi."""
    out = {}
    for v in VERSIONI:
        topo = leggi_nuts(v, lvl)
        arcs = decodifica(topo)
        geoms = next(iter(topo["objects"].values()))["geometries"]
        sel = {}
        for g in geoms:
            p = g["properties"]
            # Svalbard e Jan Mayen (NO0B): disabitate, e nessun dato
            if p["CNTR_CODE"] in PAESI and "arcs" in g and not p["NUTS_ID"].startswith("NO0B") and in_cornice(g, arcs):
                sel[p["NUTS_ID"]] = (g, p.get("NAME_LATN") or p.get("NUTS_NAME"), p["CNTR_CODE"])
        out[v] = (sel, arcs)
    return out


def scegli_anni(D, f3):
    """Per ogni paese l'anno e la versione dei confini: il primo anno, dal più recente, in cui almeno SOGLIA delle sue
    province (NUTS 3, Sardegna esclusa) ha il dato dei furti o delle rapine, con i codici di una delle due versioni."""
    scelta = {}
    for c in PAESI:
        for y in ANNI:
            best = None
            for v in VERSIONI:
                ids = [g for g, (_, _, cc) in f3[v][0].items() if cc == c and g not in SARDEGNA]
                if not ids:
                    continue
                have = [g for g in ids if y in D.get(("P_HTHAB", "ICCS0502", g), {}) or y in D.get(("P_HTHAB", "ICCS0401", g), {})]
                cov = len(have) / len(ids)
                if cov >= SOGLIA and (best is None or cov > best[1]):
                    best = (v, cov, len(have), len(ids))
            if best:
                scelta[c] = {"anno": y, "versione": best[0], "copertura": round(best[1], 3), "n": best[2], "di": best[3]}
                break
        if c not in scelta:
            raise SystemExit(f"{c}: nessun anno con almeno il {SOGLIA:.0%} delle province")
    return scelta


def popolazione(D, g, y):
    """Abitanti di una regione in un anno, ricavati dal conteggio e dal tasso dei furti (o delle rapine): servono per
    sommare gli omicidi di più anni anche quando in un anno sono zero, e il tasso non dice la popolazione."""
    for iccs in ("ICCS0502", "ICCS0401", "ICCS05012"):
        n, r = D.get(("NR", iccs, g), {}).get(y), D.get(("P_HTHAB", iccs, g), {}).get(y)
        if n and r:
            return n / r * 1e5
    return None


def valori(D, g, y):
    """I cinque reati di una regione nell'anno y: tasso ogni 100.000 abitanti e conteggio; gli omicidi sommati sugli
    anni y-2..y in cui la regione ha il dato (stessi codici), e quegli anni."""
    v, k, anni = [], [], []
    for rid, iccs in REATI:
        if rid == "omicidi":
            num = den = 0.0
            used = []
            for yy in (y - 2, y - 1, y):
                n, p = D.get(("NR", iccs, g), {}).get(yy), popolazione(D, g, yy)
                if n is not None and p:
                    num, den = num + n, den + p
                    used.append(yy)
            v.append(round(num / den * 1e5, 3) if used else None)
            k.append(int(num) if used else None)
            anni = used
        else:
            r, n = D.get(("P_HTHAB", iccs, g), {}).get(y), D.get(("NR", iccs, g), {}).get(y)
            v.append(round(r, 2) if r is not None else None)
            k.append(int(n) if n is not None else None)
    return v, k, anni


def anni_omicidi(D, ids, y):
    """Gli anni che entrano nella somma degli omicidi per un paese: quelli in cui almeno metà delle sue regioni ha il dato."""
    return [yy for yy in (y - 2, y - 1, y) if ids and sum(1 for g in ids if yy in D.get(("NR", "ICCS0101", g), {})) >= len(ids) / 2]


def check_istat(D, y, nomi):
    """Le province italiane di Eurostat contro i tassi ISTAT di data/province.json (stessa banca dati delle forze di
    polizia): rapine e furti in abitazione entro il 3%. Le province si abbinano per nome (i codici ISTAT sono quelli
    NUTS di prima del 2013); la Sardegna resta fuori (vedi in testa)."""
    P = json.load(open(os.path.join(OUT, "province.json"), encoding="utf-8"))
    if y not in P["meta"]["years"]:
        log(f"  controllo ISTAT saltato: data/province.json non ha il {y}")
        return None
    i = P["meta"]["years"].index(y)
    per_nome = {_norm(nm): g for g, nm in nomi.items()}
    alias = {"bolzano": "bolzanobozen", "reggioemilia": "reggionellemilia", "aosta": "valledaostavalleedaoste"}
    n = 0
    for key, pr in P["prov"].items():
        if pr["region"] == "Sardegna":
            continue
        nm = _norm(pr["name"])
        code = per_nome.get(alias.get(nm, nm))
        if not code:
            raise SystemExit(f"controllo ISTAT: {pr['name']} ({key}) non ha una provincia NUTS con lo stesso nome")
        for t, iccs in (("ROBBER", "ICCS0401"), ("BURGTHEF", "ICCS05012")):
            a, e = pr["rate"][t][i], D.get(("P_HTHAB", iccs, code), {}).get(y)
            if a is None or e is None:
                raise SystemExit(f"controllo ISTAT {y}: {pr['name']} ({key}→{code}) {t}: ISTAT {a}, Eurostat {e}")
            # l'ISTAT arrotonda il tasso a un decimale: per i tassi piccoli conta anche quello
            if abs(e - a) > max(0.03 * a, 0.06):
                raise SystemExit(f"controllo ISTAT {y}: {pr['name']} ({code}) {t}: Eurostat {e}, ISTAT {a}")
            n += 1
    log(f"  controllo ISTAT {y}: {n} confronti tra province (rapine e furti in abitazione), tornano tutti entro il 3%")
    return y


def topologia(sel_by_v, lvl, q=40000):
    """Una topologia sola con le regioni di due versioni dei confini: gli archi si decodificano in gradi e si
    riquantizzano su una griglia comune (q punti per lato della cornice). Le due versioni non condividono archi."""
    arcs_out, geoms = [], []
    for v, (ids, sel, arcs) in sel_by_v.items():
        used = sorted({i for g in ids for i in archi_di(sel[g][0])})
        base = len(arcs_out)
        new = {old: base + k for k, old in enumerate(used)}
        arcs_out += [arcs[i] for i in used]

        def remap(a):
            return [remap(e) if isinstance(e, list) else (new[e] if e >= 0 else ~new[~e]) for e in a]
        for g in ids:
            geo, name, cc = sel[g]
            geoms.append({"type": geo["type"], "id": g, "properties": {"n": name, "c": cc}, "arcs": remap(geo["arcs"])})
    x0 = min(p[0] for a in arcs_out for p in a)
    y0 = min(p[1] for a in arcs_out for p in a)
    x1 = max(p[0] for a in arcs_out for p in a)
    y1 = max(p[1] for a in arcs_out for p in a)
    kx, ky = (x1 - x0) / (q - 1), (y1 - y0) / (q - 1)
    enc = []
    for a in arcs_out:
        pts = [(round((x - x0) / kx), round((y - y0) / ky)) for x, y in a]
        ded = [pts[0]] + [p for i, p in enumerate(pts[1:], 1) if p != pts[i - 1]]
        if len(ded) == 1:
            ded.append(ded[0])
        if ded[-1] != pts[-1]:
            ded.append(pts[-1])
        px = py = 0
        out = []
        for x, y in ded:
            out.append([x - px, y - py])
            px, py = x, y
        enc.append(out)
    topo = {"type": "Topology", "transform": {"scale": [kx, ky], "translate": [x0, y0]}, "arcs": enc,
            "objects": {"r": {"type": "GeometryCollection", "geometries": geoms}}}
    path = os.path.join(OUT, f"europa_nuts{lvl}.topo.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(topo, f, ensure_ascii=False, separators=(",", ":"))
    log(f"scritto data/europa_nuts{lvl}.topo.json ({os.path.getsize(path) // 1024} KB), {len(geoms)} regioni, {len(enc)} archi")


def build():
    D = leggi_tsv()
    f = {lvl: forme(lvl) for lvl in (2, 3)}
    scelta = scegli_anni(D, f[3])
    log("  paese  anno  confini  province con il dato")
    for c in PAESI:
        s = scelta[c]
        log(f"  {c}     {s['anno']}  NUTS {s['versione']}  {s['n']}/{s['di']}")
    v_it = scelta["IT"]["versione"]
    it_check = check_istat(D, scelta["IT"]["anno"], {g: nm for g, (_, nm, cc) in f[3][v_it][0].items() if cc == "IT"})

    livelli, naz = {}, {}
    for c in PAESI:
        naz[c] = valori(D, c, scelta[c]["anno"])[0]
    # gli anni degli omicidi di ogni paese: quelli in cui almeno metà delle sue province ha il dato. Una provincia che
    # ne ha altri (un codice cambiato, un anno mancante) li porta con sé in "oy".
    om = {c: anni_omicidi(D, [g for g, (_, _, cc) in f[3][scelta[c]["versione"]][0].items() if cc == c and g not in SARDEGNA],
                          scelta[c]["anno"]) for c in PAESI}
    escluse = {}
    for lvl in (2, 3):
        regs, sel_by_v = {}, {}
        for v in VERSIONI:
            sel, arcs = f[lvl][v]
            ids = sorted(g for g, (_, _, cc) in sel.items() if scelta[cc]["versione"] == v)
            sel_by_v[v] = (ids, sel, arcs)
            for g in ids:
                cc = sel[g][2]
                if lvl == 3 and g in SARDEGNA:
                    regs[g] = {"v": [None] * len(REATI), "k": [None] * len(REATI), "x": "sard"}
                    continue
                vals, cnt, oy = valori(D, g, scelta[cc]["anno"])
                regs[g] = {"v": vals, "k": cnt}
                if oy and oy != om[cc]:
                    regs[g]["oy"] = oy
        nodata = [g for g, r in regs.items() if all(x is None for x in r["v"])]
        escluse[str(lvl)] = len(nodata)
        log(f"  NUTS {lvl}: {len(regs)} regioni, {len(nodata)} senza nessun dato")
        livelli[str(lvl)] = regs
        topologia(sel_by_v, lvl)

    data = {
        "meta": {
            "built": date.today().isoformat(), "ue": EU27, "altri": ALTRI, "reati": [r for r, _ in REATI],
            "iccs": [i for _, i in REATI], "istat_check": it_check,
            "anni": {c: scelta[c]["anno"] for c in PAESI}, "versioni": {c: scelta[c]["versione"] for c in PAESI},
            "anni_omicidi": om, "senza_dato": escluse,
            "nota": "Reati registrati dalla polizia per regione (NUTS 2) e provincia (NUTS 3), Eurostat crim_gen_reg. Un anno per "
                    "paese, l'ultimo con almeno l'85% delle province; omicidi sommati sugli ultimi tre anni con il dato. Le province "
                    "della Sardegna non ci sono: Eurostat le conta con i confini delle province storiche e le divide per la "
                    "popolazione di quelle nuove.",
        },
        "naz": naz,
        "lv": livelli,
    }
    path = os.path.join(OUT, "europa_regioni.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, separators=(",", ":"))
    log(f"scritto data/europa_regioni.json ({os.path.getsize(path) // 1024} KB)")


def _norm(s):
    return re.sub(r"[^a-z]", "", unicodedata.normalize("NFD", s.lower()).encode("ascii", "ignore").decode())


if __name__ == "__main__":
    build()
