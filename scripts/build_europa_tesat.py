#!/usr/bin/env python3
"""Atlante della Sicurezza — l'Italia in Europa, sezione «Terrorismo» (europa/index.html).

Legge scripts/tesat_tabelle.json, le tabelle copiate a mano dagli allegati dei rapporti di Europol sul terrorismo
(EU TE-SAT 2024, 2025 e 2026: gli attentati e gli arresti segnalati da ogni paese dell'Unione nel 2023, 2024 e 2025),
controlla che righe e colonne tornino con i totali stampati, applica le correzioni dichiarate nel file (la Francia nel
2023) e scrive la chiave «terrorismo» di data/europa.json, più la fonte in meta.sources.

Uso:  python3 scripts/build_europa_tesat.py     (dalla cartella atlante-della-sicurezza/)
Aggiorna data/europa.json senza riscaricare Eurostat. Anche scripts/build_europa.py la chiama, quando ricostruisce tutto.

Questi numeri non hanno mediana né tassi: sono pochi, e ogni paese conta come terrorismo quello che dicono le sue leggi.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
TAB = os.path.join(HERE, "tesat_tabelle.json")
OUT = os.path.join(os.path.dirname(HERE), "data", "europa.json")

FONTE = {
    "id": "EU TE-SAT",
    "label": "Europol, Rapporti sul terrorismo nell’Unione europea (EU TE-SAT) 2024, 2025 e 2026: attentati e arresti segnalati da ogni paese; "
             "condanne e assoluzioni comunicate a Eurojust",
    "en": "Europol, European Union Terrorism Situation and Trend Reports (EU TE-SAT) 2024, 2025 and 2026: attacks and arrests reported by each country; "
          "convictions and acquittals reported to Eurojust",
}


def check(anno, nome, righe, totali, totale=None):
    """Le colonne sommano ai totali stampati, e i totali al totale generale."""
    k = len(totali)
    for g, r in righe.items():
        if len(r) != k or any(not isinstance(v, int) or v < 0 for v in r):
            raise SystemExit(f"{anno} {nome} {g}: riga non valida {r}")
    col = [sum(r[i] for r in righe.values()) for i in range(k)]
    if col != totali:
        raise SystemExit(f"{anno} {nome}: le colonne sommano {col}, il rapporto stampa {totali}")
    if totale is not None and sum(totali) != totale:
        raise SystemExit(f"{anno} {nome}: i totali sommano {sum(totali)}, il rapporto stampa {totale}")


def build(ue):
    T = json.load(open(TAB, encoding="utf-8"))
    tipi, anni = T["tipi"], sorted(T["anni"])
    att, esi, arr = {}, {}, {}
    for a in anni:
        A = T["anni"][a]
        check(a, "attentati", A["attentati"], A["attentati_totali"], A["attentati_totale"])
        check(a, "esito", A["esito"], A["esito_totali"], A["attentati_totale"])
        check(a, "arresti", A["arresti"], A["arresti_totali"], A["arresti_totale"])
        for g in set(A["attentati"]) | set(A["esito"]):
            if sum(A["attentati"].get(g, [])) != sum(A["esito"].get(g, [])):
                raise SystemExit(f"{a} {g}: gli attentati per tipo ({sum(A['attentati'].get(g, []))}) e per esito ({sum(A['esito'].get(g, []))}) non tornano")
        for g in list(A["attentati"]) + list(A["arresti"]):
            if g not in ue:
                raise SystemExit(f"{a} {g}: non è un paese dell'Unione")
        att[a] = {g: list(v) for g, v in A["attentati"].items()}
        esi[a] = {g: list(v) for g, v in A["esito"].items()}
        arr[a] = {g: list(v) for g, v in A["arresti"].items()}

    # le correzioni dichiarate nel file: si tolgono gli attentati che il rapporto ha messo nell'anno sbagliato
    corr = []
    for c in T["correzioni"]:
        a, g, i, j = c["anno"], c["paese"], tipi.index(c["tipo"]), T["esiti"].index(c["esito"])
        if att[a][g][i] != c["stampato"]:
            raise SystemExit(f"correzione {a} {g}: il file stampa {att[a][g][i]}, la correzione si aspetta {c['stampato']}")
        tolti = c["stampato"] - c["usato"]
        att[a][g][i] -= tolti
        esi[a][g][j] -= tolti
        if esi[a][g][j] < 0:
            raise SystemExit(f"correzione {a} {g}: esito negativo")
        corr.append({"anno": int(a), "paese": g, "tipo": c["tipo"], "stampato": c["stampato"], "usato": c["usato"],
                     "totale_stampato": sum(T["anni"][a]["attentati"][g]), "totale": sum(att[a][g])})

    # per paese: una riga per anno (zeri dove il paese non ha segnalato nulla)
    def per_paese(src, k):
        gs = sorted({g for a in anni for g in src[a]})
        return {g: [src[a].get(g, [0] * k) for a in anni] for g in gs}

    out = {
        "anni": [int(a) for a in anni],
        "tipi": tipi,
        "esiti": T["esiti"],
        "attentati": per_paese(att, len(tipi)),
        "esito": per_paese(esi, len(T["esiti"])),
        "arresti": per_paese(arr, len(tipi)),
        "sentenze": {a: T["anni"][a]["sentenze"] for a in anni if "sentenze" in T["anni"][a]},
        # i motivi degli arresti jihadisti, l'ultimo anno che li ha: un arresto non è un attentato
        "motivi_jihadisti": next({"anno": int(a), **T["anni"][a]["motivi_jihadisti"]} for a in reversed(anni) if "motivi_jihadisti" in T["anni"][a]),
        "correzioni": corr,
        "fonti": [{"anno": int(a), "fonte": T["anni"][a]["fonte"], "url": T["anni"][a]["url"]} for a in anni],
    }
    tot = lambda d: sum(sum(r) for rs in d.values() for r in rs)  # noqa: E731
    it_a = [sum(r) for r in out["attentati"]["IT"]]
    print(f"terrorismo {anni[0]}–{anni[-1]}: {tot(out['attentati'])} attentati (Italia {it_a}), {tot(out['arresti'])} arresti "
          f"(Italia {[sum(r) for r in out['arresti']['IT']]}); correzioni: {[(c['anno'], c['paese'], c['stampato'], c['usato']) for c in corr]}")
    return out


def add(data):
    """Mette la sezione e la fonte in un data/europa.json già costruito (un dict)."""
    data["terrorismo"] = build(data["meta"]["ue"])
    src = [s for s in data["meta"]["sources"] if s["id"] != FONTE["id"]]
    data["meta"]["sources"] = src + [FONTE]
    return data


if __name__ == "__main__":
    data = json.load(open(OUT, encoding="utf-8"))
    add(data)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    print(f"scritto data/europa.json ({os.path.getsize(OUT) // 1024} KB)")
