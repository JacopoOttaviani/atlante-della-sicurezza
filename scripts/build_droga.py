#!/usr/bin/env python3
"""Atlante della Sicurezza — approfondimento sulla droga, al dettaglio più fine che il Ministero dell'Interno pubblica.

Tre rilevazioni dell'Ufficio centrale di statistica del Ministero dell'Interno (ucs.interno.gov.it, Programma statistico
nazionale), tutte in Excel, un file per anno:

  INT 00062  Delitti denunciati e persone denunciate o arrestate dalle forze di polizia (fonte SDI/SSD, la stessa dei
             dati ISTAT del resto dell'atlante): per i delitti in materia di stupefacenti, in tutto e per tipo
             (produzione e traffico, spaccio, associazione per traffico, associazione per spaccio). Italia e province
             dal 2015, capoluoghi di provincia dal 2017.
  INT 00053  Monitoraggio dell'art. 75 del DPR 309/1990: le persone segnalate ai prefetti per detenzione di droga per uso
             personale, che è un illecito amministrativo e non un reato, e che cosa ne segue (colloqui, sanzioni,
             programmi terapeutici). Province dal 2016 (manca il 2020: il file del Ministero non si scarica), Italia dal
             1990, per sostanza.
  INT 00013  Attività delle forze di polizia nel settore degli stupefacenti (i dati della Direzione centrale per i
             servizi antidroga): operazioni e sequestri per regione e per sostanza, persone denunciate all'autorità
             giudiziaria per regione, nazionalità, sesso ed età, morti per droga rilevate dalle forze di polizia per
             provincia e per regione. Dal 2021 (il file del 2020 non si scarica); le morti per regione dal 2015.

Scrive data/droga.json. Le popolazioni per i tassi vengono dai file della popolazione residente al 1° gennaio di
demo.istat.it (POSAS, per provincia), un anno alla volta, con le province di quell'anno: per l'anno t la media tra il
1° gennaio di t e quello di t+1, come fa l'ISTAT per i tassi di delittuosità.

Uso:  python3 scripts/build_droga.py         (dalla cartella atlante-della-sicurezza/)

Gli Excel restano in scripts/.cache/viminale; se mancano, lo script li scarica dagli indirizzi di UCS_FILES. Il Ministero
cambia gli indirizzi quando ripubblica un file: se un download non riesce, i nuovi indirizzi si leggono nella pagina della
rilevazione (i pulsanti «Excel» chiamano downloadFilesZip con il percorso del file).

Si ferma se: un foglio non ha la struttura attesa; un sottotipo di delitto supera il totale degli stupefacenti; le province
sommano più dell'Italia o meno dello 0,3% (delitti) o del 6,5% (segnalazioni) sotto (i fatti senza provincia il Ministero li
conta solo nel totale); un capoluogo o una provincia non si trova
nell'elenco dei comuni o nella popolazione; i delitti per stupefacenti dei capoluoghi differiscono di più del 2% da quelli
dell'ISTAT in data/vc.json (stessa fonte, stesso anno); le segnalazioni dell'art. 75 delle province non sommano l'Italia;
le morti per droga delle province non sommano quelle delle regioni.
"""
import json
import os
import re
import subprocess
import sys
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from collections import defaultdict
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_data import CACHE, OUT, log  # noqa: E402

VCACHE = os.path.join(CACHE, "viminale")
UCS = "https://ucs.interno.gov.it/sites/default/files/"

# ------------------------------------------------------------------ lettura degli Excel, solo libreria standard

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
RNS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


def col_index(ref):
    n = 0
    for ch in re.match(r"[A-Z]+", ref).group(0):
        n = n * 26 + ord(ch) - 64
    return n - 1


def xlsx(path):
    """Tutti i fogli di un .xlsx: {nome: [righe]}, ogni riga una lista di valori (None se la cella è vuota)."""
    z = zipfile.ZipFile(path)
    names = set(z.namelist())
    shared = []
    if "xl/sharedStrings.xml" in names:
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", NS):
            shared.append("".join(t.text or "" for t in si.iter("{%s}t" % NS["m"])))
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rels = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
    out = {}
    for s in wb.find("m:sheets", NS):
        target = rels[s.get(RNS)].lstrip("/")
        target = target if target.startswith("xl/") else "xl/" + target
        rows = []
        for row in ET.fromstring(z.read(target)).iter("{%s}row" % NS["m"]):
            vals = {}
            for c in row.findall("m:c", NS):
                t, v = c.get("t"), c.find("m:v", NS)
                if t == "s" and v is not None:
                    x = shared[int(v.text)]
                elif t == "inlineStr":
                    x = "".join(e.text or "" for e in c.iter("{%s}t" % NS["m"]))
                elif v is None or v.text is None:
                    x = None
                elif t in ("str", "e"):
                    x = v.text
                elif t == "b":
                    x = v.text == "1"
                else:
                    f = float(v.text)
                    x = int(f) if f.is_integer() else f
                if isinstance(x, str):
                    x = x.strip()
                    if x == "":
                        x = None
                vals[col_index(c.get("r"))] = x
            if vals and any(v is not None for v in vals.values()):
                rows.append([vals.get(i) for i in range(max(vals) + 1)])
        out[s.get("name").strip()] = rows
    return out


def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z]+", " ", s).strip()


def num(x):
    if x is None:
        return None
    if isinstance(x, (int, float)):
        return x
    s = str(x).strip().replace(".", "").replace(",", ".")
    if s in ("", "-", "–"):
        return None
    try:
        f = float(s)
    except ValueError:
        return None
    return int(f) if f.is_integer() else f


def stop(msg):
    log("ERRORE: " + msg)
    sys.exit(1)


# ------------------------------------------------------------------ i file

def ucs_file(rel):
    """Il file dalla cache, o scaricato dall'Ufficio centrale di statistica (con curl, come gli altri script)."""
    os.makedirs(VCACHE, exist_ok=True)
    name = os.path.basename(rel)
    from urllib.parse import unquote, quote
    path = os.path.join(VCACHE, unquote(name))
    if not os.path.exists(path) or os.path.getsize(path) < 20_000:
        url = UCS + "/".join(quote(unquote(p)) for p in rel.split("/"))
        log(f"Ministero dell'Interno: scarico {unquote(name)}")
        subprocess.run(["curl", "-sSLf", "-m", "180", "-A", "Mozilla/5.0 (Atlante della Sicurezza)", "-o", path, url], check=True)
    return path


# INT 00062: per ogni anno i due file, delitti e persone; i percorsi come li dà la pagina del Ministero
INT62 = {
    2015: ("2026-09/Delitti_denunciati-dati_anno_2015.xlsx", "2026-09/Totale_Persone_denunciate-arrestate_dati_anno_2015.xlsx"),
    2016: ("2026-09/INT00062 Delitti denunciati dati 2016.xlsx", "2026-09/INT00062 Persone denunciate dati 2016.xlsx"),
    2017: ("2026-09/INT00062 Delitti denunciati  - dati anno 2017 - dati Nazionali, Regionali, Provinciali.xlsx",
           "2026-09/INT00062 Persone denunciate - dati anno 2017 - dati Nazionali,Regionali, Provinciali.xlsx"),
    2018: ("2026-09/INT00062_Delitti_denunciati__-_dati_anno_2018_-_dati_Nazionali__Regionali__Provinciali.xlsx",
           "2026-09/INT00062_Persone_denunciate_-_anno_2018_-_dati_Nazionali__Regionali__Provinciali.xlsx"),
    2019: ("2026-09/NT00062_Delitti_denunciati__-_dati_anno_2019_-_dati_Nazionali__Regionali__Provinciali.xlsx",
           "2026-09/INT00062_Persone_denunciate_-_anno_2019_-_dati_Nazionali__Regionali__Provinciali.xlsx"),
    2020: ("2026-09/INT00062_Delitti_denunciati_2020_ITA-REG-PROV-CAP.xlsx", "2026-09/INT00062_Persone_denunciate_2020_ITA_REG_PROV_CAP.xlsx"),
    2021: ("2025-02/INT00062_Delitti_denunciati_2021_ITA-REG-PROV-CP.xlsx", "2025-02/INT00062_Persone_denunciate_2021_ITA_REG_PROV-CP.xlsx"),
    2022: ("2025-01/INT00062_Delitti_denunciati_2022_ITA-REG-PROV-CP.xlsx", "2025-01/INT00062_Persone_denunciate_2022_ITA_REG_PROV-CP.xlsx"),
    2023: ("2026-07/INT00062 Delitti denunciati 2023 ITA-REG-PROV-CP.xlsx", "2026-07/INT00062 Persone denunciate 2023 ITA REG PROV-CP.xlsx"),
    2024: ("2026-03/INT00062_Delitti_denunciati_2024_ITA-REG-PROV-CP.xlsx", "2026-03/INT00062_Persone_denunciate_2024_ITA_REG_PROV-CP.xlsx"),
    2025: ("2026-10/INT00062 Delitti denunciati 2025 ITA-REG-PROV-CP.xlsx", "2026-10/INT00062 Persone denunciate 2025 ITA REG PROV-CP.xlsx"),
}
# INT 00053, art. 75: un file per anno; il 2020 (edizione 2021) è nella pagina ma il server risponde 404
INT53 = {
    2016: "2025-01/INT00053_MONITORAGGIO_SULL_APPLICAZIONE_DELL_ART_75_ed_2017.xlsx",
    2017: "2025-01/INT00053_MONITORAGGIO_SULL_APPLICAZIONE_DELL_ART_75_ed_2018.xlsx",
    2018: "2025-01/INT00053_MONITORAGGIO_SULL_APPLICAZIONE_DELL_ART_75_ed_2019.xlsx",
    2019: "2025-01/INT_00053_MONITORAGGIO_APPLICAZIONE_ART._75_ed_2020.xlsx",
    2021: "2025-02/INT00053_MONITOR_ART._75_DATI_2021_Ed_2022.xlsx",
    2022: "2025-02/INT00053_MONITORAGGIO_ART._75_dati2022_Ed2023.xlsx",
    2023: "2025-01/INT00053_MONITORAGGIO_ART._75_dati2023_Ed2024.xlsx",
    2024: "2026-03/INT00053_MONITORAGGIO_ART._75_dati2024_Ed2025.xlsx",
}
# INT 00013, attività antidroga: il 2020 (edizione 2021) risponde 404
INT13 = {
    2021: "2025-02/INT00013_ATTIVITA-_FORZE_POL_SETT_STUPEFACENTI_dati_2021.xlsx",
    2022: "2025-01/INT00013_ATTIVITA-_FORZE_POL_SETT_STUPEFACENTI_dati_2022.xlsx",
    2023: "2025-01/INT00013_ATTIVITA-_FORZE_POL_SETT_STUPEFACENTI_dati_2023.xlsx",
    2024: "2026-03/INT00013_ATTIVITA-_FORZE_POL_SETT_STUPEFACENTI_dati_2024.xlsx",
}

# ------------------------------------------------------------------ INT 00062: delitti e persone per stupefacenti

CATS = ["tot", "traffico", "spaccio", "ass_traffico", "ass_spaccio"]


def drug_cat(label):
    """Il codice del tipo di delitto, dal nome della riga o della colonna (None se non è un delitto in materia di droga)."""
    s = norm(label)
    if s == "stupefacenti" or s.endswith(" stupefacenti") and not re.search(r"associazione|spaccio|traffico", s):
        return "tot"
    if "associazione" in s and "stupefacenti" in s or "associazione" in s and re.search(r"spaccio|traffic|produzione", s):
        return "ass_spaccio" if "spaccio" in s else "ass_traffico"
    if re.search(r"produzione e traffico|produzione traffico", s):
        return "traffico"
    if re.fullmatch(r"([a-z] )?spaccio( di stupefacenti)?", s):
        return "spaccio"
    return None


def parse_long(rows, where):
    """Un foglio «ELENCO»: una riga per luogo e delitto. Restituisce {luogo: {cat: n}}."""
    hi = None
    for i, r in enumerate(rows[:12]):
        low = [norm(c) if c is not None else "" for c in r]
        if any(re.search(r"reato|delitto", c) for c in low) and any(re.search(r"provincia|capoluogo|regione|nazione|italia", c) for c in low):
            hi = i
            break
    if hi is None:
        stop(f"{where}: non trovo l'intestazione del foglio")
    head = [norm(c) if c is not None else "" for c in rows[hi]]
    ci_reato = next(i for i, c in enumerate(head) if re.search(r"reato|delitto", c) and "total" not in c)
    ci_place = max(i for i, c in enumerate(head) if re.search(r"provincia|capoluogo|nazione|italia|regione", c) and i < ci_reato)
    ci_val = next(i for i, c in enumerate(head) if i > ci_reato and re.search(r"total|tot ", c + " "))
    out = defaultdict(dict)
    for r in rows[hi + 1:]:
        if len(r) <= ci_val or r[ci_reato] is None or r[ci_place] is None:
            continue
        k = drug_cat(r[ci_reato])
        if k:
            v = num(r[ci_val])
            if v is None:
                stop(f"{where}: valore non numerico per {r[ci_place]}, {r[ci_reato]}")
            if k in out[r[ci_place]]:
                stop(f"{where}: due righe per {r[ci_place]}, {k}")
            out[str(r[ci_place]).strip()][k] = v
    return dict(out)


def parse_wide(rows, where, prov=False):
    """I fogli larghi del 2015 e del 2016: una riga per provincia, i delitti in colonna su tre righe d'intestazione."""
    hi = next((i for i, r in enumerate(rows[:12]) if any(c and norm(c) == "stupefacenti" for c in r)), None)
    if hi is None:
        stop(f"{where}: non trovo la colonna degli stupefacenti")
    top = rows[hi]
    c0 = next(i for i, c in enumerate(top) if c and norm(c) == "stupefacenti")
    c1 = next((i for i in range(c0 + 1, len(top)) if top[i] is not None), len(top))
    cols = {}
    for j in range(c0, c1):
        lab = None
        for k in range(hi, min(hi + 3, len(rows))):
            if j < len(rows[k]) and rows[k][j] not in (None, 0, "di cui", "TOTALE"):
                lab = rows[k][j]
        cat = "tot" if j == c0 else drug_cat(lab or "")
        if cat is None:
            stop(f"{where}: colonna {j} della droga senza nome riconoscibile ({lab})")
        cols[cat] = j
    # il nome sta subito prima della colonna del totale generale (l'intestazione sopra i nomi cambia da un anno all'altro:
    # nel 2015 i delitti delle province stanno sotto «REGIONI»)
    # (dal 2024 la riga con «ANNO» e «TOTALE GENERALE» sta sotto i nomi dei delitti, non sopra)
    namecol = next(i for r in rows[hi:hi + 4] for i, c in enumerate(r) if c and norm(c).startswith("totale")) - 1
    out = {}
    for r in rows[hi + 1:]:
        if len(r) <= namecol or not isinstance(r[namecol], str) or norm(r[namecol]) in ("anno", "nazione", "provincia", "regione"):
            continue
        if len(r) > c0 and r[namecol] and num(r[c0]) is not None:
            name = str(r[namecol]).strip()
            # il foglio delle province del 2016 ha in fondo una riga spostata di una colonna («Sardegna» al posto della
            # provincia, Sassari ripetuta): un nome di regione nella colonna delle province non è una provincia
            if prov and norm(name) in REGIONI_N:
                log(f"{where}: salto la riga «{name}», spostata di una colonna")
                continue
            # nei file del 2016 le celle a zero sono vuote
            v = {k: (num(r[j]) if j < len(r) else None) or 0 for k, j in cols.items()}
            if name in out:
                # il foglio Italia delle persone del 2016 ha sotto una seconda estrazione («ITALIA STADEL4»), con il totale
                # generale più alto di 7: vale la prima, come negli altri anni
                if not prov and out[name] != v:
                    log(f"{where}: {name} compare due volte, tengo la prima riga ({out[name]['tot']} contro {v['tot']})")
                    continue
                if out[name] != v:
                    stop(f"{where}: {name} compare due volte")
                continue
            out[name] = v
    return out


REGIONI = ["Piemonte", "Valle d'Aosta", "Lombardia", "Trentino-Alto Adige", "Veneto", "Friuli-Venezia Giulia", "Liguria",
           "Emilia-Romagna", "Toscana", "Umbria", "Marche", "Lazio", "Abruzzo", "Molise", "Campania", "Puglia", "Basilicata",
           "Calabria", "Sicilia", "Sardegna"]
REGIONI_N = {norm(r) for r in REGIONI}


def int62(year, which):
    path = ucs_file(INT62[year][0 if which == "delitti" else 1])
    S = xlsx(path)
    key = {norm(k): k for k in S}
    pick = lambda *names: next((key[n] for n in names if n in key), None)  # noqa: E731
    res = {}
    # l'Italia dal foglio largo, che c'è in tutti gli anni (gli elenchi del 2017 e del 2018 non hanno i codici dei delitti)
    it = parse_wide(S[pick("italia")], f"{year} {which} Italia")
    if len(it) != 1:
        stop(f"{year} {which} Italia: {len(it)} righe")
    res["italia"] = next(iter(it.values()))
    if pick("province elenco"):
        res["prov"] = parse_long(S[pick("province elenco")], f"{year} {which} province")
        cap = pick("capoluoghi prov elenco", "cap provincia elenco")
        if cap:
            res["cap"] = parse_long(S[cap], f"{year} {which} capoluoghi")
    else:
        res["prov"] = parse_wide(S[pick("province")], f"{year} {which} province", prov=True)
    for lvl, d in res.items():
        for place, v in ([("Italia", d)] if lvl == "italia" else d.items()):
            if set(v) != set(CATS):
                stop(f"{year} {which} {lvl} {place}: tipi di delitto {sorted(v)}, attesi {CATS}")
            if any(v[k] > v["tot"] for k in CATS[1:]):
                stop(f"{year} {which} {lvl} {place}: un sottotipo supera il totale ({v})")
    return res



# ------------------------------------------------------------------ i nomi: province, capoluoghi, regioni

# I nomi dei file del Ministero, scritti in modo diverso da un anno all'altro, ricondotti a quelli di data/province.json
PROV_ALIAS = {
    "aosta": "aosta", "valle d aosta": "aosta", "bolzano": "bolzano", "bolzano bozen": "bolzano",
    "pesaro urbino": "pesaro e urbino", "pesaro": "pesaro e urbino", "forli": "forli cesena", "forli cesena": "forli cesena",
    "massa carrara": "massa carrara", "massa": "massa carrara", "monza e della brianza": "monza e della brianza",
    "monza brianza": "monza e della brianza", "monza": "monza e della brianza", "reggio calabria": "reggio calabria",
    "reggio di calabria": "reggio calabria", "reggio emilia": "reggio emilia", "reggio nell emilia": "reggio emilia",
    "barletta andria trani": "barletta andria trani", "barletta": "barletta andria trani", "bat": "barletta andria trani",
    "verbano cusio ossola": "verbano cusio ossola", "verbania": "verbano cusio ossola", "vco": "verbano cusio ossola",
    "la spezia": "la spezia", "spezia": "la spezia", "l aquila": "l aquila", "aquila": "l aquila",
    "vibo valentia": "vibo valentia", "vibo": "vibo valentia", "ascoli piceno": "ascoli piceno", "ascoli": "ascoli piceno",
}
# Il capoluogo di ogni provincia nei fogli dei capoluoghi, quando il nome è quello della provincia
CAP_ALIAS = {
    "forli": "Forlì", "forli cesena": "Forlì", "massa carrara": "Massa", "monza e della brianza": "Monza",
    "pesaro urbino": "Pesaro", "pesaro e urbino": "Pesaro", "verbano cusio ossola": "Verbania", "bolzano": "Bolzano",
    "reggio calabria": "Reggio Calabria", "reggio emilia": "Reggio Emilia",
}
BAT_CITIES = ["Andria", "Barletta", "Trani"]
REG_CODE = {norm(r): f"{i + 1:02d}" for i, r in enumerate(REGIONI)}


def reg_code(name):
    s = norm(name)
    if not s:
        return None
    if s in REG_CODE:
        return REG_CODE[s]
    for k, v in REG_CODE.items():  # «Trentino Alto Ad», «Friuli Venezia G», «Friuli Ven. Gi.»
        if k.split()[0] == s.split()[0] and (len(s.split()) == 1 or len(k.split()) > 1 and k.split()[1].startswith(s.split()[1][:3])):
            return v
    return None


class Places:
    def __init__(self):
        P = json.load(open(os.path.join(OUT, "province.json"), encoding="utf-8"))
        V = json.load(open(os.path.join(OUT, "vc.json"), encoding="utf-8"))
        self.years = V["meta"]["years"]
        self.prov = P["prov"]
        self.by_name = {norm(v["name"]): k for k, v in self.prov.items()}
        self.cities = {c["name"]: c for c in V["cities"]}
        self.city_by_norm = {norm(c["name"]): c for c in V["cities"]}
        self.vc = V

    def p(self, name, where):
        s = norm(name)
        s = PROV_ALIAS.get(s, s)
        if s not in self.by_name:
            stop(f"{where}: la provincia «{name}» non è in data/province.json")
        return self.by_name[s]

    def c(self, name, where):
        s = norm(name)
        if s in CAP_ALIAS:
            return self.cities[CAP_ALIAS[s]]
        if s in self.city_by_norm:
            return self.city_by_norm[s]
        stop(f"{where}: il capoluogo «{name}» non è in data/vc.json")


# ------------------------------------------------------------------ INT 00053: art. 75

A75_COLS = ["segn", "coll", "inv", "prog", "conv_c", "conv_s", "conv", "sanz_c", "sanz_s", "sanz", "arch"]
A75_PERS = ["m", "m_min", "f", "f_min", "pers", "min", "una", "piu"]
A75_SOST = ["eroina", "metadone", "morfina", "cocaina", "anfetamine", "ecstasy", "cannabinoidi", "altre"]


def prov_rows(rows, ncols, places, where):
    """Le righe delle province (prefetture) di un foglio dell'art. 75, e la riga del totale nazionale."""
    out, total, started = {}, None, False
    for r in rows:
        name = r[0] if r else None
        if not isinstance(name, str):
            continue
        vals = [num(x) for x in r[1:1 + ncols]]
        if norm(name).startswith("totale"):
            if started:
                total = vals
                break
            continue
        if all(v is None for v in vals) or vals[0] is None:
            continue
        s = norm(name)
        aosta = s in ("valle d aosta", "aosta")
        if name.isupper() and (reg_code(name) or s in ("trentino a a", "friuli v g")) and not aosta:
            continue  # la riga di una regione
        s = PROV_ALIAS.get(s, s)
        if s not in places.by_name:
            continue  # intestazioni e note
        started = True
        k = places.by_name[s]
        row = [v or 0 for v in vals]
        if k in out:
            # la Valle d'Aosta è insieme regione e provincia: in alcuni anni ha una riga sola, in altri due uguali
            if aosta and out[k] == row:
                continue
            stop(f"{where}: {name} compare due volte")
        out[k] = row
    if total is None:
        stop(f"{where}: manca la riga del totale")
    if len(out) != 106:
        stop(f"{where}: {len(out)} province invece di 106")
    for j in range(ncols):
        s_ = sum(v[j] for v in out.values())
        if s_ != (total[j] or 0):
            stop(f"{where}: la colonna {j + 1} delle province somma {s_}, il totale dice {total[j]}")
    return out, total


def int53(year, places):
    S = xlsx(ucs_file(INT53[year]))
    names = list(S)
    sh1 = next(n for n in names if re.search(r"provved", n, re.I) and not re.search(r"1990|dal", n, re.I))
    sh2 = next(n for n in names if re.search(r"persone", n, re.I) and not re.search(r"1990|dal|eta|fasce", n, re.I))
    prov1, tot1 = prov_rows(S[sh1], len(A75_COLS), places, f"art. 75 {year} provvedimenti")
    prov2, tot2 = prov_rows(S[sh2], len(A75_PERS), places, f"art. 75 {year} persone")
    if any(tot2[0] < tot2[1] or tot2[2] < tot2[3] for _ in [0]) or tot2[4] != tot2[0] + tot2[2] or tot2[5] != tot2[1] + tot2[3]:
        stop(f"art. 75 {year}: maschi più femmine non fanno il totale ({tot2})")
    # le sostanze (Italia): la riga TOTALE del foglio 3
    sost = None
    sh3 = next((n for n in names if re.search(r"sostanze", n, re.I) and not re.search(r"1990|dal", n, re.I)), None)
    if sh3:
        for r in S[sh3]:
            if r and isinstance(r[0], str) and norm(r[0]) == "totale":
                vals = [num(x) for x in r[1:9]]
                if len(vals) == 8 and all(v is not None for v in vals):
                    sost = dict(zip(A75_SOST, vals))
                    break
    # le età (Italia): l'ultima riga «TOTALE ITALIA» del foglio per fasce d'età, se c'è
    eta = None
    sh7 = next((n for n in names if re.search(r"fasce|eta'", n, re.I)), None)
    if sh7:
        head = next((r for r in S[sh7] if r and any(isinstance(c, str) and re.search(r"15", c) for c in r[1:3])), None)
        tots = [r for r in S[sh7] if r and isinstance(r[0], str) and norm(r[0]) in ("totale italia", "italia")]
        if head and tots:
            labs = [str(c).strip() for c in head[1:] if c is not None]
            vals = [num(x) for x in tots[-1][1:1 + len(labs)]]
            if labs[-1].lower().startswith("totale") and sum(v or 0 for v in vals[:-1]) == vals[-1] and vals[-1] == tot2[4]:
                eta = {"labels": labs[:-1], "n": vals[:-1]}
            else:
                log(f"art. 75 {year}: le età non tornano con il totale delle persone, non le uso")
    return {"prov": {k: prov1[k] + prov2[k] for k in prov1}, "it": tot1 + tot2, "sost": sost, "eta": eta}


# ------------------------------------------------------------------ INT 00013: attività antidroga per regione

SEQ = ["cocaina", "eroina", "hashish", "marijuana", "sintetiche", "altre", "tot_kg"]
DEN = ["traffico", "associazione", "altri", "italiani", "stranieri", "m", "f"]


def reg_rows(rows, ncols, where):
    out, tot = {}, None
    for r in rows:
        first_col = next((i for i, c in enumerate(r[:3]) if isinstance(c, str)), None)
        if first_col is None:
            continue
        name = r[first_col]
        vals = [num(x) for x in r[first_col + 1:first_col + 1 + ncols]]
        if not vals or vals[0] is None:
            continue
        if norm(name) in ("italia", "totale", "totale generale", "totali"):
            tot = vals
            break
        code = reg_code(name)
        if code:
            if code in out:
                stop(f"{where}: {name} compare due volte")
            out[code] = [v or 0 for v in vals]
    if len(out) != 20 or tot is None:
        stop(f"{where}: {len(out)} regioni, totale {'trovato' if tot else 'mancante'}")
    for j in range(ncols):
        s_ = sum(v[j] for v in out.values())
        if abs(s_ - (tot[j] or 0)) > max(1, abs(tot[j] or 0) * 1e-6) and not where.endswith("acque"):
            # le «acque internazionali» stanno nel totale ma non in una regione
            return out, tot, s_
    return out, tot, None


def int13(year, places):
    S = xlsx(ucs_file(INT13[year]))
    sheet = lambda n: next(v for k, v in S.items() if re.match(rf"{n}\s", k))  # noqa: E731
    res = {}
    # operazioni: la prima colonna numerica è l'anno della rilevazione
    out, tot, off = reg_rows(sheet(2), 1, f"INT 00013 {year} operazioni")
    acque = sum(num(c2) or 0 for r in sheet(2) for c1, c2 in zip(r, r[1:]) if isinstance(c1, str) and norm(c1).startswith("acque"))
    if off is not None and off + acque != tot[0]:
        stop(f"INT 00013 {year} operazioni: le regioni sommano {off}, più {acque} in acque internazionali, il totale è {tot[0]}")
    res["op"] = {k: v[0] for k, v in out.items()}
    res["op_it"] = tot[0]
    # sequestri per regione, in kg, e piante
    rows = sheet(4)
    head = next(r for r in rows if r and isinstance(r[0], str) and norm(r[0]).startswith("regione"))
    hn = [norm(c) if c else "" for c in head]
    ci = {k: next(i for i, c in enumerate(hn) if c.startswith(k[:5])) for k in ("cocaina", "eroina", "hashish", "marijuana")}
    ci["sintetiche"] = next(i for i, c in enumerate(hn) if c.startswith("droghe sintetiche") and "dosi" not in c)
    ci["altre"] = next(i for i, c in enumerate(hn) if c.startswith("altre droghe") and "dosi" not in c)
    ci["tot_kg"] = next(i for i, c in enumerate(hn) if c.startswith("totale") and str(year) in str(head[i]))
    ci["piante"] = next(i for i, c in enumerate(hn) if "piante" in c)
    seq, seq_it, seq_acque = {}, None, {}
    for r in rows:
        if not r or not isinstance(r[0], str):
            continue
        vals = {k: num(r[i]) if i < len(r) else None for k, i in ci.items()}
        if norm(r[0]).startswith("acque"):
            seq_acque = vals
            continue
        if vals["tot_kg"] is None:
            continue
        if norm(r[0]) == "italia":
            seq_it = vals
        elif reg_code(r[0]):
            seq[reg_code(r[0])] = vals
    if len(seq) != 20 or not seq_it:
        stop(f"INT 00013 {year} sequestri: {len(seq)} regioni")
    # le regioni più i sequestri in acque internazionali fanno l'Italia (entro mezzo chilo o una pianta: le cifre hanno decimali)
    for k in ci:
        s_ = sum(v[k] or 0 for v in seq.values()) + (seq_acque.get(k) or 0)
        if abs(s_ - seq_it[k]) > 0.5:
            stop(f"INT 00013 {year} sequestri, {k}: le regioni sommano {s_:.1f}, l'Italia {seq_it[k]:.1f}")
    for k, v in seq.items():
        if abs(sum(v[x] or 0 for x in SEQ[:-1]) - v["tot_kg"]) > 0.5:
            stop(f"INT 00013 {year} sequestri, regione {k}: le sostanze non sommano il totale")
    res["seq"] = {k: {x: round(v[x] or 0, 1) for x in ci} for k, v in seq.items()}
    res["seq_it"] = {x: round(seq_it[x] or 0, 1) for x in ci}
    # persone denunciate all'autorità giudiziaria per regione
    rows = sheet(6)
    out = {}
    tot = None
    for r in rows:
        if not r or not isinstance(r[0], str):
            continue
        vals = [num(x) for x in r[1:]]
        if len(vals) < 16 or vals[0] is None:
            continue
        rec = {"traffico": vals[0], "associazione": vals[1], "altri": vals[2], "italiani": vals[3], "stranieri": vals[4],
               "m": vals[5], "f": vals[6], "eta": vals[7:14], "tot": vals[14]}
        if norm(r[0]) == "italia":
            tot = rec
            break
        if reg_code(r[0]):
            out[reg_code(r[0])] = rec
    if len(out) != 20 or not tot:
        stop(f"INT 00013 {year} persone: {len(out)} regioni")
    for rec in list(out.values()) + [tot]:
        t = rec["tot"]
        if rec["traffico"] + rec["associazione"] + rec["altri"] != t or rec["italiani"] + rec["stranieri"] != t \
                or rec["m"] + rec["f"] != t or sum(rec["eta"]) != t:
            stop(f"INT 00013 {year} persone: una riga non somma il totale ({rec})")
    acque = next((r for r in rows if r and isinstance(r[0], str) and norm(r[0]).startswith("acque")), None)
    for j, k in enumerate(("traffico", "associazione", "altri", "italiani", "stranieri")):
        extra = (num(acque[1 + j]) or 0) if acque else 0
        if sum(v[k] for v in out.values()) + extra != tot[k]:
            stop(f"INT 00013 {year} persone: le regioni non sommano l'Italia per {k}")
    res["den"] = out
    res["den_it"] = tot
    # morti per provincia di ritrovamento (dall'edizione 2022)
    sh11 = next((v for k, v in S.items() if re.match(r"11\s", k)), None)
    if sh11:
        m = defaultdict(int)
        for r in sh11:
            if len(r) >= 3 and isinstance(r[1], str) and num(r[2]) is not None and reg_code(r[0] or ""):
                m[places.p(r[1], f"INT 00013 {year} morti")] += num(r[2])
        tot = next((num(r[2]) for r in sh11 if len(r) >= 3 and isinstance(r[0], str) and norm(r[0]).startswith("total")), None)
        if tot is not None and sum(m.values()) != tot:
            stop(f"INT 00013 {year} morti per provincia: sommano {sum(m.values())}, il totale dice {tot}")
        res["morti_prov"] = dict(m)
    return res


def deaths_tables(places):
    """Dall'ultima edizione: morti per regione dal 2015, per sostanza dal 2015, per età e sesso dal 2020."""
    y = max(INT13)
    S = xlsx(ucs_file(INT13[y]))
    sheet = lambda n: next(v for k, v in S.items() if re.match(rf"{n}\s", k))  # noqa: E731
    rows = sheet(9)
    head = next(r for r in rows if r and any(c == 2015 for c in r))
    years = [c for c in head if isinstance(c, int) and 2000 < c < 2100]
    i0 = head.index(years[0])
    reg, it = {}, None
    for r in rows:
        if not r or not isinstance(r[0], str):
            continue
        vals = [num(x) or 0 for x in r[i0:i0 + len(years)]]
        if norm(r[0]) == "italia":
            it = vals
        elif reg_code(r[0]) and norm(r[0]) not in ("nord", "sud", "centro", "isole"):
            reg[reg_code(r[0])] = vals
    if len(reg) != 20 or not it:
        stop("morti per regione: tabella incompleta")
    for j, yy in enumerate(years):
        if sum(v[j] for v in reg.values()) != it[j]:
            stop(f"morti per regione {yy}: le regioni sommano {sum(v[j] for v in reg.values())}, l'Italia {it[j]}")
    rows = sheet(12)
    head = next(r for r in rows if r and any(c == 2015 for c in r))
    i0 = head.index(years[0])
    sost = {}
    for r in rows:
        if r and isinstance(r[0], str) and len(r) > 1 and r is not head:
            name = norm(r[0])
            vals = [num(x) or 0 for x in (r[i0:i0 + len(years)] + [None] * len(years))[:len(years)]]
            if name == "totali":
                if vals != it:
                    stop("morti per sostanza: il totale non è quello delle regioni")
                continue
            key = "eroina" if name == "eroina" else "cocaina" if name.startswith("cocaina") else "metadone" if name == "metadone" \
                else "imprecisata" if name.startswith("imprecisata") else "altre"
            sost[key] = [a + b for a, b in zip(sost.get(key, [0] * len(years)), vals)]
    if [sum(v[j] for v in sost.values()) for j in range(len(years))] != it:
        stop("morti per sostanza: le sostanze non sommano il totale")
    rows = sheet(8)
    head = next(r for r in rows if r and any(c == 2020 for c in r))
    ey = [c for c in head if isinstance(c, int) and 2000 < c < 2100]
    eta = {"years": ey, "labels": [], "m": [], "f": []}
    for r in rows:
        if r and isinstance(r[0], str) and re.match(r"[<>]?\s*\d", r[0]):
            vals = [num(x) or 0 for x in (r[1:1 + 2 * len(ey)] + [None] * 2 * len(ey))[:2 * len(ey)]]
            eta["labels"].append(r[0].replace(" ", ""))
            eta["m"].append(vals[0::2])
            eta["f"].append(vals[1::2])
    for j, yy in enumerate(ey):
        t = sum(x[j] for x in eta["m"]) + sum(x[j] for x in eta["f"])
        if yy in years and t != it[years.index(yy)]:
            stop(f"morti per età {yy}: {t} contro {it[years.index(yy)]}")
    return {"years": years, "reg": reg, "it": it, "sost": sost, "eta": eta}


# ------------------------------------------------------------------ popolazione e controllo con l'ISTAT

def istat_counts(places):
    """Delitti in tutto e per droga, per provincia e anno, dall'ISTAT (la tavola del resto dell'atlante): servono per il
    controllo e per la popolazione delle province, ricavata come delitti diviso tasso ufficiale (che è per 100.000 abitanti)."""
    from build_data import sdmx
    rows = sdmx("73_67_DF_DCCV_DELITTIPS_1", "A..CRIMEN.TOT+DRUG.9.YRDUR", "droga_istat_tot_drug.csv")
    out = defaultdict(lambda: defaultdict(dict))
    for r in rows:
        if r["OBS_VALUE"]:
            out[r["REF_AREA"]][r["TYPE_CRIME"]][int(r["TIME_PERIOD"])] = int(float(r["OBS_VALUE"]))
    return out


# I nove capoluoghi per cui la tavola ISTAT del 2025 ripete il 2024 per ogni tipo di delitto (verificato il 13 dicembre 2026
# sull'API dell'ISTAT): il Ministero ha valori diversi, quelli dell'ISTAT sono una copia. Qui servono solo a saltare il
# controllo con l'ISTAT: dal 13 dicembre 2026 anche data/vc.json usa per loro i numeri del Ministero (UCS_FIX in build_data.py),
# e il riquadro della scheda non deve più avvertire che i numeri della droga sono diversi dal resto.
ISTAT_2025_COPIA = {"Agrigento", "Alessandria", "Ancona", "Aosta", "Arezzo", "Ascoli Piceno", "Asti", "Avellino", "Bari"}


# Il 2025 della Direzione centrale per i servizi antidroga, per ora solo per l'Italia intera: dalla relazione annuale del
# Ministro dell'Interno al Parlamento sull'attività delle forze di polizia (Camera dei deputati, Doc. XXXVIII n. 4, trasmessa
# il 10 dicembre 2026), pp. 55-59, copiati a mano. Le tabelle per regione (INT 00013) arrivano al 2024. Si possono mettere accanto
# al 2024 delle tabelle perché la relazione dell'anno prima (Doc. XXXVIII n. 3, p. 36) dà per il 2024 gli stessi numeri
# (21.299 operazioni, 27.989 persone denunciate): il controllo è in main(). Sono numeri di prima uscita, come quelli del 2024
# delle tabelle: l'anno dopo il Ministero li rivede di poco (il 2023 nella relazione del 2024 ha 95 operazioni in più).
DCSA_NAZ = {
    "anno": 2025,
    "op": 20692, "den": 26423,
    "tot_kg": 55396.29, "cocaina": 13978.23, "hashish": 19382.60, "marijuana": 20438.36, "eroina": 389.79,
    "sintetiche": 117.11, "altre": 1090.21, "piante": 206589,
    # 672,5 chili di hashish sequestrati in acque internazionali la relazione li conta a parte, fuori dal totale (le sei voci
    # sopra sommano 55.396,30); nelle tabelle del 2024 le acque internazionali sono a zero, quindi i due totali si confrontano
    "acque_hashish_kg": 672.5,
    "fonte": "Doc. XXXVIII n. 4",
}
DCSA_2024_RELAZIONE = {"op": 21299, "den": 27989}


def main():
    places = Places()
    yrs = places.years
    Y62 = sorted(INT62)
    istat = istat_counts(places)
    d62 = {(y, w): int62(y, w) for y in Y62 for w in ("delitti", "persone")}

    # --- Italia e controllo con l'ISTAT
    it = {"d": {k: [] for k in CATS}, "p": {k: [] for k in CATS}}
    for y in Y62:
        for w, key in (("delitti", "d"), ("persone", "p")):
            for k in CATS:
                it[key][k].append(d62[(y, w)]["italia"][k])
        ist = istat["IT"]["DRUG"].get(y)
        if ist != it["d"]["tot"][-1]:
            stop(f"{y}: delitti per droga in Italia {it['d']['tot'][-1]} per il Ministero, {ist} per l'ISTAT")

    # --- province
    prov = {}
    for k, P in places.prov.items():
        prov[k] = {"name": P["name"], "c3": P["caps"][0][:3], "reg": None, "pop": [], "d": {c: [] for c in CATS}, "p": {c: [] for c in CATS}}
    for y in Y62:
        for w, key in (("delitti", "d"), ("persone", "p")):
            seen = set()
            for name, v in d62[(y, w)]["prov"].items():
                k = places.p(name, f"{y} {w}")
                if k in seen:
                    stop(f"{y} {w}: due righe per {k}")
                seen.add(k)
                for c in CATS:
                    prov[k][key][c].append(v[c])
            if len(seen) != 106:
                stop(f"{y} {w}: {len(seen)} province")
            s_ = sum(prov[k][key]["tot"][-1] for k in prov)
            tot = d62[(y, w)]["italia"]["tot"]
            # i delitti e le segnalazioni che non si possono collocare in una provincia il Ministero li conta solo al livello
            # più ampio (regione o Italia), come spiega la nota del file: le province sommano un po' meno dell'Italia, mai di più.
            # Per i delitti la differenza è sotto lo 0,3% in ogni anno, per le segnalazioni delle persone sotto il 6,5%
            if s_ > tot or tot - s_ > (0.003 if w == "delitti" else 0.065) * tot:
                stop(f"{y} {w}: le province sommano {s_}, l'Italia {tot}")
        for k in prov:
            ist = istat[k]["DRUG"].get(y)
            mine = prov[k]["d"]["tot"][-1]
            # per la Valle d'Aosta l'ISTAT dà il dato della regione, che comprende i pochi delitti che il Ministero colloca in
            # regione ma non in provincia (da 1 a 4 l'anno)
            if ist != mine and not (prov[k]["name"] == "Aosta" and 0 < ist - mine <= 5):
                stop(f"{y} {prov[k]['name']}: delitti per droga {mine} per il Ministero, {ist} per l'ISTAT")
            # popolazione: delitti in tutto diviso il tasso ufficiale ISTAT per 100.000 abitanti (data/province.json)
            rate = places.prov[k]["rate"]["TOT"][yrs.index(y)] if y in yrs else None
            n = istat[k]["TOT"].get(y)
            prov[k]["pop"].append(round(n / rate * 1e5) if rate and n else None)
    for k, v in prov.items():
        if any(p is None for p in v["pop"]):
            stop(f"{v['name']}: manca la popolazione di qualche anno ({v['pop']})")

    # --- capoluoghi (dal 2017)
    Y62C = [y for y in Y62 if "cap" in d62[(y, "delitti")]]
    cap = {}
    bat = {"d": {c: [] for c in CATS}, "p": {c: [] for c in CATS}}
    for y in Y62C:
        for w, key in (("delitti", "d"), ("persone", "p")):
            seen = set()
            for name, v in d62[(y, w)]["cap"].items():
                if norm(name) == "barletta andria trani":
                    for c in CATS:
                        bat[key][c].append(v[c])
                    continue
                c_ = places.c(name, f"{y} {w} capoluoghi")
                if c_["id"] in seen:
                    stop(f"{y} {w}: due righe per {c_['name']}")
                seen.add(c_["id"])
                rec = cap.setdefault(c_["id"], {"name": c_["name"], "d": {c: [] for c in CATS}, "p": {c: [] for c in CATS}})
                for c in CATS:
                    rec[key][c].append(v[c])
                if w == "delitti":
                    ist = c_["n"]["DRUG"][yrs.index(y)]
                    if ist != v["tot"] and not (y == 2025 and c_["name"] in ISTAT_2025_COPIA):
                        stop(f"{y} {c_['name']}: delitti per droga {v['tot']} per il Ministero, {ist} per l'ISTAT")
            if len(seen) != 105:
                stop(f"{y} {w}: {len(seen)} capoluoghi oltre a Barletta-Andria-Trani")
    # Barletta-Andria-Trani: una riga sola per i tre capoluoghi. Il Ministero la riempie con la sola Barletta nel 2017, con zero
    # nel 2018 e con la somma dei tre dal 2019 (verificato contro l'ISTAT, che li dà separati): si tiene dal 2019
    for j, y in enumerate(Y62C):
        three = sum(places.cities[n]["n"]["DRUG"][yrs.index(y)] for n in BAT_CITIES)
        # nel 2023 i numeri ISTAT di Barletta non tornano tra loro (vedi NOTES in build_data.py): lì il Ministero dà 13 delitti in più
        if y >= 2019 and bat["d"]["tot"][j] != three and not (y == 2023 and bat["d"]["tot"][j] - three == 13):
            stop(f"{y} Barletta-Andria-Trani: {bat['d']['tot'][j]} per il Ministero, {three} per l'ISTAT (i tre capoluoghi)")
    j0 = Y62C.index(2019)
    bat = {key: {c: [None] * j0 + v[j0:] for c, v in bat[key].items()} for key in bat}

    # --- art. 75
    Y75 = sorted(INT53)
    a75 = {y: int53(y, places) for y in Y75}
    # Il foglio delle persone dell'edizione 2019 (dati 2018) è identico, provincia per provincia, a quello dell'edizione 2018
    # (dati 2017), mentre i provvedimenti cambiano: è una copia, e le persone del 2018 restano vuote. Lo stesso per ogni anno
    # che ripetesse il precedente.
    np_ = len(A75_COLS)
    for a, b_ in zip(Y75, Y75[1:]):
        if all(a75[a]["prov"][k][np_:] == a75[b_]["prov"][k][np_:] for k in a75[a]["prov"]):
            log(f"art. 75: le persone del {b_} ripetono quelle del {a}, le lascio vuote")
            for k in a75[b_]["prov"]:
                a75[b_]["prov"][k][np_:] = [None] * len(A75_PERS)
            a75[b_]["it"][np_:] = [None] * len(A75_PERS)
            a75[b_]["eta"] = None
    KEEP = ["segn", "coll", "prog", "sanz", "arch", "pers", "min", "f", "piu"]
    for k in prov:
        prov[k]["a75"] = {c: [a75[y]["prov"][k][i] for y in Y75] for i, c in enumerate(A75_COLS + A75_PERS) if c in KEEP}
    it["a75"] = {c: [a75[y]["it"][i] for y in Y75] for i, c in enumerate(A75_COLS + A75_PERS)}
    # Le prefetture che in un anno non hanno trasmesso le segnalazioni: meno di 5, o meno di un quinto della loro mediana degli
    # anni pubblicati (Salerno: più di mille l'anno fino al 2019, da 1 a 3 dal 2021). Nelle mappe quegli anni restano vuoti, e la
    # serie nazionale si dà anche per le sole prefetture che hanno trasmesso in tutti gli anni.
    import statistics
    for k, p in prov.items():
        s_ = p["a75"]["segn"]
        med = statistics.median(s_)
        p["a75"]["gap"] = [1 if v < 5 or v < 0.2 * med else 0 for v in s_]
    full = [k for k, p in prov.items() if not any(p["a75"]["gap"])]
    it["a75_full"] = {"n": len(full), "segn": [sum(prov[k]["a75"]["segn"][i] for k in full) for i in range(len(Y75))],
                      "pop": [sum(prov[k]["pop"][Y62.index(y)] for k in full) for y in Y75]}
    log(f"art. 75: {len(full)} prefetture con dati in tutti gli anni; anni mancanti per anno: "
        + ", ".join(f"{y} {sum(p['a75']['gap'][i] for p in prov.values())}" for i, y in enumerate(Y75)))
    it["a75_sost"] = {str(y): a75[y]["sost"] for y in Y75 if a75[y]["sost"]}
    # le età: solo l'ultimo anno. Nelle edizioni 2023 e 2024 (dati 2022 e 2023) le classi hanno una forma che non somiglia né
    # agli anni prima né a quelli dopo (un terzo delle persone oltre i 39 anni, contro un sesto nel 2024): non le uso
    last_eta = max(y for y in Y75 if a75[y]["eta"])
    it["a75_eta"] = {"year": last_eta, **a75[last_eta]["eta"]}

    # --- INT 00013
    Y13 = sorted(INT13)
    d13 = {y: int13(y, places) for y in Y13}
    morti = deaths_tables(places)
    reg = {}
    for code in sorted(REG_CODE.values()):
        reg[code] = {
            "name": REGIONI[int(code) - 1],
            "op": [d13[y]["op"][code] for y in Y13],
            "seq": {x: [d13[y]["seq"][code][x] for y in Y13] for x in SEQ + ["piante"]},
            "den": {x: [d13[y]["den"][code][x] for y in Y13] for x in DEN + ["tot"]},
            "den_eta": d13[Y13[-1]]["den"][code]["eta"],
            "morti": morti["reg"][code],
        }
    it["op"] = [d13[y]["op_it"] for y in Y13]
    it["seq"] = {x: [d13[y]["seq_it"][x] for y in Y13] for x in SEQ + ["piante"]}
    it["den"] = {x: [d13[y]["den_it"][x] for y in Y13] for x in DEN + ["tot"]}
    it["den_eta"] = d13[Y13[-1]]["den_it"]["eta"]
    # il 2025 della relazione al Parlamento si affianca al 2024 delle tabelle solo se il 2024 della relazione dell'anno prima
    # è lo stesso delle tabelle, e solo se viene subito dopo l'ultimo anno per regione
    parti = sum(DCSA_NAZ[k] for k in ("cocaina", "hashish", "marijuana", "eroina", "sintetiche", "altre"))
    if abs(parti - DCSA_NAZ["tot_kg"]) > 0.05:
        stop(f"relazione al Parlamento: le sostanze sommano {parti:.2f} kg, il totale è {DCSA_NAZ['tot_kg']}: ricopiare")
    if DCSA_NAZ["anno"] != Y13[-1] + 1:
        stop(f"relazione al Parlamento: l'anno {DCSA_NAZ['anno']} non segue l'ultimo per regione ({Y13[-1]}); da togliere o aggiornare")
    if Y13[-1] == 2024 and (it["op"][-1], it["den"]["tot"][-1]) != (DCSA_2024_RELAZIONE["op"], DCSA_2024_RELAZIONE["den"]):
        stop(f"2024: tabelle {it['op'][-1]} operazioni e {it['den']['tot'][-1]} persone, la relazione al Parlamento {DCSA_2024_RELAZIONE}")
    it["morti"] = morti["it"]
    it["morti_sost"] = morti["sost"]
    it["morti_eta"] = morti["eta"]
    # morti per provincia: le province assenti dal foglio non ne hanno avuti (il foglio elenca solo quelle con almeno un morto)
    YMP = [y for y in Y13 if "morti_prov" in d13[y]]
    for y in YMP:
        mp = d13[y]["morti_prov"]
        by_reg = defaultdict(int)
        for k, n in mp.items():
            by_reg[places.prov[k]["region"]] += n
        for code, r in reg.items():
            exp = morti["reg"][code][morti["years"].index(y)]
            if by_reg.get(r["name"], 0) != exp:
                stop(f"morti {y}, {r['name']}: le province sommano {by_reg.get(r['name'], 0)}, la regione {exp}")
    for k in prov:
        prov[k]["m"] = [d13[y]["morti_prov"].get(k, 0) for y in YMP]
        prov[k]["reg"] = next(c for c, r in reg.items() if r["name"] == places.prov[k]["region"])
    # popolazione delle regioni e dell'Italia: la somma delle province
    for code, r in reg.items():
        r["pop"] = [sum(p["pop"][i] for p in prov.values() if p["reg"] == code) for i in range(len(Y62))]
    it["pop"] = [sum(p["pop"][i] for p in prov.values()) for i in range(len(Y62))]

    out = {
        "meta": {
            "built": date.today().isoformat(),
            "y62": Y62, "y62c": Y62C, "y75": Y75, "y13": Y13, "ym": morti["years"], "ymp": YMP,
            "bat": BAT_CITIES,
            "sources": [
                {"id": "INT 00062", "label": "Ministero dell’Interno, Ufficio centrale di statistica: delitti denunciati e persone denunciate o arrestate dalle forze di polizia, per provincia (dal 2015) e per comune capoluogo (dal 2017), dalla banca dati SDI/SSD, 2015-2025. Licenza CC BY 4.0",
                 "en": "Ministry of the Interior, Central Statistics Office: crimes reported and people reported or arrested by the police, by province (from 2015) and provincial capital (from 2017), from the SDI/SSD database, 2015-2025. CC BY 4.0 licence"},
                {"id": "INT 00053", "label": "Ministero dell’Interno, Ufficio centrale di statistica: monitoraggio dell’applicazione dell’articolo 75 del DPR 309/1990 (persone segnalate ai prefetti per uso personale), per prefettura, 2016-2024 (manca il 2020). Licenza CC BY 4.0",
                 "en": "Ministry of the Interior, Central Statistics Office: monitoring of article 75 of Presidential Decree 309/1990 (people reported to prefects for personal use), by prefecture, 2016-2024 (2020 missing). CC BY 4.0 licence"},
                {"id": "INT 00013", "label": "Ministero dell’Interno, Ufficio centrale di statistica: attività delle forze di polizia contro la droga, dati della Direzione centrale per i servizi antidroga (operazioni, sequestri, persone denunciate per regione, 2021-2024; morti per droga per regione dal 2015 e per provincia dal 2022). Licenza CC BY 4.0",
                 "en": "Ministry of the Interior, Central Statistics Office: police action against drugs, data from the Central Directorate for Anti-Drug Services (operations, seizures, people reported by region, 2021-2024; drug deaths by region from 2015 and by province from 2022). CC BY 4.0 licence"},
                {"id": "Doc. XXXVIII n. 4", "label": "Ministero dell’Interno, Relazione al Parlamento sull’attività delle forze di polizia, sullo stato dell’ordine e della sicurezza pubblica e sulla criminalità organizzata, anno 2025 (Camera dei deputati, Doc. XXXVIII n. 4, 10 dicembre 2026): operazioni, sequestri e persone denunciate per droga in Italia nel 2025, solo il totale nazionale",
                 "en": "Ministry of the Interior, Report to Parliament on police activity, public order and security and organised crime, 2025 (Chamber of Deputies, Doc. XXXVIII no. 4, 10 December 2026): drug operations, seizures and people reported in Italy in 2025, national total only"},
                {"id": "73_67_DF_DCCV_DELITTIPS_1", "label": "ISTAT, delitti denunciati dalle forze di polizia all’autorità giudiziaria, per provincia: per il controllo dei numeri del Ministero e per la popolazione delle province",
                 "en": "ISTAT, crimes reported by the police to the judicial authorities, by province: to check the Ministry’s figures and for the population of the provinces"},
            ],
        },
        "it": it, "naz": DCSA_NAZ, "reg": reg, "prov": prov, "cap": cap, "bat": bat,
    }
    path = os.path.join(OUT, "droga.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    log(f"scritto {path} ({os.path.getsize(path) // 1024} KB): {len(prov)} province, {len(cap)} capoluoghi più Barletta-Andria-Trani,"
        f" {len(reg)} regioni; delitti {Y62[0]}-{Y62[-1]}, art. 75 {Y75}, antidroga {Y13}, morti {morti['years'][0]}-{morti['years'][-1]}")


if __name__ == "__main__":
    main()
