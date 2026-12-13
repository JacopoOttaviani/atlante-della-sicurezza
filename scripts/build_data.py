#!/usr/bin/env python3
"""Atlante della Sicurezza — costruzione del dataset.

Scarica i dati ufficiali ISTAT (API SDMX di esploradati.istat.it) e i confini
amministrativi (openpolis/geojson-italy, derivati da ISTAT), e scrive:
(per gli anni e i capoluoghi che l'ISTAT sbaglia, in UCS_FIX, i delitti vengono
dal file INT 00062 del Ministero dell'Interno, in scripts/.cache/viminale)

  data/vc.json                    serie per comune capoluogo, Italia, percezione
  data/italia.topo.json           confini provinciali per la mappa

Uso:  python3 scripts/build_data.py          (dalla cartella atlante-della-sicurezza/)
I download grezzi restano in scripts/.cache/ così le esecuzioni successive
sono veloci; cancellare la cartella per riscaricare tutto.

Solo libreria standard: nessuna dipendenza da installare.
"""
import csv
import io
import json
import math
import os
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from collections import defaultdict
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "scripts", ".cache")
OUT = os.path.join(ROOT, "data")

SDMX = "https://esploradati.istat.it/SDMXWS/rest/data/IT1,{flow},1.0/{key}"
GEO = "https://raw.githubusercontent.com/openpolis/geojson-italy/master/topojson/{name}"

YEARS = list(range(2006, 2026))  # ultimo anno disponibile dei delitti denunciati: 2025 (pubblicato a fine novembre 2026)

# Reati mostrati nello strumento: codice ISTAT (CL_REATI_PS) -> etichetta, gruppo.
# "rare": pochi casi l'anno, per le classifiche si usa la media triennale.
TYPES = [
    ("TOT", "Tutti i delitti", "Totale", False),
    ("THEFT", "Furti (tutti)", "Furti", False),
    ("BURGTHEF", "Furti in abitazione", "Furti", False),
    ("PICKTHEF", "Borseggi (furti con destrezza)", "Furti", False),
    ("BAGTHEF", "Scippi (furti con strappo)", "Furti", False),
    ("SHOPTHEF", "Furti nei negozi", "Furti", False),
    ("CARTHEF", "Furti di automobili", "Furti", False),
    ("VEHITHEF", "Furti su auto in sosta", "Furti", False),
    ("ROBBER", "Rapine (tutte)", "Rapine", False),
    ("STREETROB", "Rapine in strada", "Rapine", False),
    ("HOUSEROB", "Rapine in abitazione", "Rapine", True),
    ("SHOPROB", "Rapine nei negozi", "Rapine", True),
    ("INTENHOM", "Omicidi volontari", "Contro la persona", True),
    ("ATTEMPHOM", "Tentati omicidi", "Contro la persona", True),
    ("CULPINJU", "Lesioni dolose", "Contro la persona", False),
    ("BLOWS", "Percosse", "Contro la persona", False),
    ("MENACE", "Minacce", "Contro la persona", False),
    ("RAPE", "Violenze sessuali", "Contro la persona", True),
    ("SWINCYB", "Truffe e frodi informatiche", "Patrimonio ed economia", False),
    ("CYBERCRIM", "Delitti informatici", "Patrimonio ed economia", False),
    ("EXTORT", "Estorsioni", "Patrimonio ed economia", False),
    ("USURY", "Usura", "Patrimonio ed economia", True),
    ("RECEIV", "Ricettazione", "Patrimonio ed economia", False),
    ("DAMAGE", "Danneggiamenti", "Altro", False),
    ("DRUG", "Stupefacenti", "Altro", False),
]
TYPE_IDS = [t[0] for t in TYPES]

MACRO = {
    "Piemonte": "Nord-ovest", "Valle d'Aosta": "Nord-ovest", "Liguria": "Nord-ovest", "Lombardia": "Nord-ovest",
    "Trentino-Alto Adige": "Nord-est", "Veneto": "Nord-est", "Friuli-Venezia Giulia": "Nord-est", "Emilia-Romagna": "Nord-est",
    "Toscana": "Centro", "Umbria": "Centro", "Marche": "Centro", "Lazio": "Centro",
    "Abruzzo": "Sud", "Molise": "Sud", "Campania": "Sud", "Puglia": "Sud", "Basilicata": "Sud", "Calabria": "Sud",
    "Sicilia": "Isole", "Sardegna": "Isole",
}
# I quattro capoluoghi sardi: dal 2026 ISTAT ha ricodificato i comuni sardi,
# quindi per i confini li cerchiamo per nome.
SARDINIA = {"090064": "Sassari", "091051": "Nuoro", "092009": "Cagliari", "095038": "Oristano"}
# Nomi più leggibili per alcuni capoluoghi.
RENAME = {"Bolzano/Bozen": "Bolzano", "Reggio nell'Emilia": "Reggio Emilia", "Reggio di Calabria": "Reggio Calabria"}

# Furti e rapine si dividono in sottotipi: un sottotipo non può superare il suo totale (vedi check_tree).
PARENT = {"BURGTHEF": "THEFT", "PICKTHEF": "THEFT", "BAGTHEF": "THEFT", "SHOPTHEF": "THEFT", "CARTHEF": "THEFT",
          "VEHITHEF": "THEFT", "STREETROB": "ROBBER", "HOUSEROB": "ROBBER", "SHOPROB": "ROBBER"}

# Note sulle schede delle città, in italiano e in inglese, scritte in vc.json (meta.note) e mostrate da vc.js.
# "null": anni e reati che l'ISTAT pubblica ma che non tornano, tolti dai dati (diventano celle vuote): la scheda
# lo dice, le impennate e i confronti li saltano. Quando l'ISTAT corregge il dato, basta togliere la voce.
NOTES = {
    "110002": {  # Barletta
        "null": {2023: ["THEFT", "BURGTHEF", "PICKTHEF", "BAGTHEF", "SHOPTHEF", "CARTHEF", "VEHITHEF", "SWINCYB", "DAMAGE"]},
        "it": "Per il 2023 l’ISTAT pubblica per Barletta numeri che non tornano tra loro: 17 furti in tutto, ma 964 furti "
              "di automobili; 6 truffe, contro 157 nel 2022 e 152 nel 2024; 45 danneggiamenti, contro 187 e 188. Il totale "
              "dei delitti è in linea con gli altri anni, quindi i reati sono stati contati ma assegnati male. Qui furti, "
              "truffe e danneggiamenti del 2023 sono lasciati vuoti e restano fuori da impennate e confronti.",
        "en": "For 2023 ISTAT publishes figures for Barletta that do not add up: 17 thefts in all, but 964 car thefts; "
              "6 frauds, against 157 in 2022 and 152 in 2024; 45 cases of criminal damage, against 187 and 188. The total "
              "for all crimes is in line with other years, so the crimes were counted but filed under the wrong headings. "
              "Here thefts, frauds and criminal damage for 2023 are left blank and kept out of spikes and comparisons.",
    },
    "081021": {  # Trapani
        "it": "Dal 2021 Trapani è più piccola: una parte del suo territorio è diventata il comune di Misiliscemi. Anche i "
              "residenti calano di colpo (65.610 a inizio 2020, 56.054 a inizio 2022), e i tassi prima e dopo riguardano "
              "due territori un po’ diversi.",
        "en": "Since 2021 Trapani has been smaller: part of its territory became the new comune of Misiliscemi. Residents "
              "drop suddenly too (65,610 at the start of 2020, 56,054 at the start of 2022), and rates before and after "
              "refer to two slightly different territories.",
    },
}

# Anni e capoluoghi in cui l'ISTAT pubblica numeri sbagliati e il Ministero dell'Interno quelli giusti. Per il 2025 la
# tabella DCCV_DELITTIPS_1 ripete, per i primi nove capoluoghi in ordine alfabetico, i numeri del 2024 di ogni reato
# (trovato il 13 dicembre 2026). Il file INT 00062 dell'Ufficio centrale di statistica del Ministero (ucs.interno.gov.it,
# licenza CC BY 4.0) viene dalla stessa banca dati delle forze di polizia (SDI/SSD) e per gli altri capoluoghi che conta
# uno per uno coincide con l'ISTAT all'unità, reato per reato: per queste città i conteggi di quell'anno vengono da lì,
# con una nota nella scheda. A ogni costruzione lo script controlla che per gli altri capoluoghi i due coincidano ancora e che l'ISTAT
# ripeta ancora l'anno prima: quando l'ISTAT corregge, si ferma e basta togliere la voce. Jacopo ha scelto questa strada
# il 13 dicembre 2026, invece di lasciare vuoto il 2025 come per Barletta 2023.
UCS_FIX = {
    2025: {
        "file": "2026-10/INT00062 Delitti denunciati 2025 ITA-REG-PROV-CP.xlsx",
        "cities": {"084001": "Agrigento", "006003": "Alessandria", "042002": "Ancona", "007003": "Aosta", "051002": "Arezzo",
                   "044007": "Ascoli Piceno", "005005": "Asti", "064008": "Avellino", "072006": "Bari"},
        # la nota della scheda: {name} il capoluogo, {ucs} e {istat} tutti i delitti secondo il Ministero e secondo l'ISTAT
        "it": "Per il 2025 l’ISTAT ripete per {name} i numeri del 2024, reato per reato: un errore che riguarda i primi "
              "nove capoluoghi in ordine alfabetico, da Agrigento a Bari. Il Ministero dell’Interno, che fornisce all’ISTAT "
              "i dati delle forze di polizia, pubblica per il 2025 numeri diversi, e per gli altri capoluoghi che conta uno "
              "per uno i due coincidono all’unità. Qui il 2025 di {name} viene quindi dal Ministero (file INT 00062): "
              "{ucs} delitti in tutto, non {istat}.",
        "en": "For 2025 ISTAT repeats the 2024 figures for {name}, crime by crime: an error that affects the first nine "
              "provincial capitals in alphabetical order, from Agrigento to Bari. The Ministry of the Interior, which "
              "supplies ISTAT with the police data, publishes different figures for 2025, and for the other capitals it "
              "counts one by one the two match exactly. So here the 2025 figures for {name} come from the Ministry "
              "(file INT 00062): {ucs} crimes in all, not {istat}.",
    },
}
UCS = "https://ucs.interno.gov.it/sites/default/files/"
UCS_SHEET = "CAPOLUOGHI PROV ELENCO"
# Per ogni reato dell'atlante, la riga del Ministero: il numero con cui comincia il nome del delitto, o il totale.
UCS_TYPES = {
    "TOT": "TOTALE DELITTI", "THEFT": "15.0", "BAGTHEF": "15.a", "PICKTHEF": "15.b", "BURGTHEF": "15.d", "SHOPTHEF": "15.e",
    "VEHITHEF": "15.f", "CARTHEF": "15.k", "ROBBER": "17.0", "HOUSEROB": "17.a", "SHOPROB": "17.d", "STREETROB": "17.h",
    "INTENHOM": "03.0", "ATTEMPHOM": "05.0", "CULPINJU": "08.0", "BLOWS": "09.0", "MENACE": "10.0", "RAPE": "12.0",
    "SWINCYB": "24.0", "CYBERCRIM": "31.0", "EXTORT": "18.0", "USURY": "19.0", "RECEIV": "16.0", "DAMAGE": "26.0",
    "DRUG": "29.0",
}
# Nel file del Ministero alcuni capoluoghi hanno il nome della provincia. Andria, Barletta e Trani stanno in una riga sola,
# «Barletta-Andria-Trani», che non è la somma esatta delle tre città (nel 2025 lesioni 234, contro 85 + 85 + 72 per
# l'ISTAT): restano fuori dal controllo.
UCS_NAMES = {"Forlì": "Forlì - Cesena", "Pesaro": "Pesaro - Urbino", "Massa": "Massa Carrara",
             "Monza": "Monza e della Brianza", "Verbania": "Verbano-Cusio-Ossola"}
UCS_SKIP = {"Andria", "Barletta", "Trani"}


def log(*a):
    print(*a, file=sys.stderr, flush=True)


# L'ISTAT ammette al massimo 5 richieste al minuto per indirizzo IP e, se si supera il limite, blocca l'indirizzo
# per uno o due giorni (istat.it, «Web service SDMX»). Successe l'8 dicembre 2026, dopo un controllo a raffica.
# Tra due richieste a esploradati.istat.it passano almeno ISTAT_GAP secondi, anche tra uno script e il successivo:
# l'ora dell'ultima richiesta resta nella cache. Ogni tentativo conta come una richiesta.
ISTAT_HOST = "esploradati.istat.it"
ISTAT_GAP = 15


def istat_wait(url):
    if ISTAT_HOST not in url:
        return
    os.makedirs(CACHE, exist_ok=True)
    stamp = os.path.join(CACHE, ".istat_ultima_richiesta")
    last = os.path.getmtime(stamp) if os.path.exists(stamp) else 0
    wait = last + ISTAT_GAP - time.time()
    if wait > 0:
        log(f"  attendo {wait:.0f} s: l'ISTAT accetta al massimo 5 richieste al minuto")
        time.sleep(wait)
    with open(stamp, "w") as f:
        f.write(str(time.time()))


def fetch(url, cache_name, accept=None, tries=4, timeout=300, csv_expected=False):
    """Scarica con cache su disco e qualche tentativo: l'API ISTAT è lenta e a volte non risponde."""
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, cache_name)
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return open(path, encoding="utf-8").read()
    last = None
    for i in range(tries):
        istat_wait(url)
        try:
            req = urllib.request.Request(url, headers={"Accept": accept} if accept else {})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                body = r.read().decode("utf-8")
            if not body.strip() or (csv_expected and body.lstrip().startswith("<")):
                raise RuntimeError("risposta vuota o non valida")
            with open(path, "w", encoding="utf-8") as f:
                f.write(body)
            return body
        except Exception as e:  # noqa: BLE001 — riprova su qualsiasi errore di rete
            last = e
            log(f"  tentativo {i + 1} fallito per {cache_name}: {e}")
            time.sleep(5 * (i + 1))
    raise RuntimeError(f"download non riuscito: {url}\n{last}")


def sdmx(flow, key, cache_name, **kw):
    log(f"ISTAT {flow} [{key[:60]}]")
    text = fetch(SDMX.format(flow=flow, key=key), cache_name, accept="application/vnd.sdmx.data+csv;version=1.0.0", csv_expected=True, **kw)
    return list(csv.DictReader(io.StringIO(text)))


def chunks(seq, n):
    for i in range(0, len(seq), n):
        yield seq[i:i + n]


# ---------------------------------------------------------------- delitti

def load_crimes():
    # DCCV_DELITTIPS_1: delitti denunciati dalle forze di polizia, per tipo, territorio e anno.
    # Contiene Italia, ripartizioni, regioni, province e i comuni capoluogo (codice a 6 cifre).
    rows = sdmx("73_67_DF_DCCV_DELITTIPS_1", "A.....", "delittips_1.csv")
    counts = defaultdict(lambda: defaultdict(dict))  # area -> tipo -> anno -> n
    for r in rows:
        if r["TYPE_CRIME"] not in TYPE_IDS or not r["OBS_VALUE"]:
            continue
        counts[r["REF_AREA"]][r["TYPE_CRIME"]][int(r["TIME_PERIOD"])] = int(float(r["OBS_VALUE"]))
    # DCCV_DELITTIPS_9: tassi ufficiali per 100.000 abitanti (Italia e province).
    rows9 = sdmx("73_67_DF_DCCV_DELITTIPS_9", "A.IT....", "delittips_9_it.csv")
    it_rate = defaultdict(dict)
    for r in rows9:
        if r["REF_AREA"] == "IT" and r["TYPE_CRIME"] in TYPE_IDS and r["OBS_VALUE"]:
            it_rate[r["TYPE_CRIME"]][int(r["TIME_PERIOD"])] = float(r["OBS_VALUE"])
    return counts, it_rate


# ---------------------------------------------------------------- Ministero dell'Interno (UCS_FIX)

XNS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
RID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


def xlsx_sheet(path, sheet):
    """Le righe di un foglio di un .xlsx, ognuna una lista di valori (None per le celle vuote). Solo libreria standard."""
    z = zipfile.ZipFile(path)
    shared = []
    if "xl/sharedStrings.xml" in z.namelist():
        shared = ["".join(t.text or "" for t in si.iter(XNS + "t"))
                  for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall(XNS + "si")]
    rid = next((s.get(RID) for s in ET.fromstring(z.read("xl/workbook.xml")).iter(XNS + "sheet")
                if s.get("name").strip() == sheet), None)
    if rid is None:
        raise SystemExit(f"{os.path.basename(path)}: manca il foglio «{sheet}»")
    target = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}[rid].lstrip("/")
    target = target if target.startswith("xl/") else "xl/" + target
    rows = []
    for row in ET.fromstring(z.read(target)).iter(XNS + "row"):
        vals = {}
        for c in row.findall(XNS + "c"):
            t, v = c.get("t"), c.find(XNS + "v")
            if t == "s" and v is not None:
                x = shared[int(v.text)]
            elif t == "inlineStr":
                x = "".join(e.text or "" for e in c.iter(XNS + "t"))
            elif v is None or v.text is None:
                x = None
            elif t in ("str", "e", "b"):
                x = v.text
            else:
                x = float(v.text)
                x = int(x) if x.is_integer() else x
            col = 0
            for ch in re.match(r"[A-Z]+", c.get("r")).group(0):
                col = col * 26 + ord(ch) - 64
            vals[col - 1] = (x.strip() or None) if isinstance(x, str) else x
        if any(v is not None for v in vals.values()):
            rows.append([vals.get(i) for i in range(max(vals) + 1)])
    return rows


def ucs_key(name):
    """Il nome di un capoluogo senza accenti, maiuscole e segni, per confrontare i nomi del Ministero con quelli ISTAT."""
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z]+", " ", s).strip()


def ucs_counts(year):
    """I delitti denunciati per capoluogo nel file INT 00062 del Ministero di quell'anno: {nome (ucs_key): {tipo: n}}."""
    rel = UCS_FIX[year]["file"]
    vcache = os.path.join(CACHE, "viminale")  # la stessa cartella e lo stesso nome di file di build_droga.py
    os.makedirs(vcache, exist_ok=True)
    path = os.path.join(vcache, os.path.basename(rel))
    if not os.path.exists(path) or os.path.getsize(path) < 20_000:
        log(f"Ministero dell'Interno: scarico {os.path.basename(rel)}")
        req = urllib.request.Request(UCS + urllib.parse.quote(rel), headers={"User-Agent": "Mozilla/5.0 (Atlante della Sicurezza)"})
        with urllib.request.urlopen(req, timeout=180) as r:
            body = r.read()
        with open(path, "wb") as f:
            f.write(body)
    rows = xlsx_sheet(path, UCS_SHEET)
    head = next((i for i, r in enumerate(rows[:12]) if r[:4] == ["ANNO", "REGIONE", "CAPOLUOGO DI PROVINCIA", "DELITTO"]), None)
    if head is None or not str(rows[head][4]).upper().startswith("TOTALE"):
        raise SystemExit(f"{os.path.basename(path)}: il foglio «{UCS_SHEET}» non ha la forma attesa")
    raw = defaultdict(dict)
    for r in rows[head + 1:]:
        if len(r) < 5 or not isinstance(r[2], str) or not isinstance(r[3], str):
            continue
        if r[0] != year or not isinstance(r[4], int):
            raise SystemExit(f"{os.path.basename(path)}: riga inattesa {r[:5]}")
        code = "TOTALE DELITTI" if r[3].upper().startswith("TOTALE") else r[3].split()[0]
        if code in raw[ucs_key(r[2])]:
            raise SystemExit(f"{os.path.basename(path)}: due righe per {r[2]}, {r[3]}")
        raw[ucs_key(r[2])][code] = r[4]
    out = {}
    for place, d in raw.items():
        missing = [t for t, code in UCS_TYPES.items() if code not in d]
        if missing:
            raise SystemExit(f"{os.path.basename(path)}: per {place} mancano i reati {missing}")
        out[place] = {t: d[UCS_TYPES[t]] for t in TYPE_IDS}
    log(f"Ministero dell'Interno, INT 00062 {year}: {len(out)} capoluoghi")
    return out


def ucs_note(year, name, n_ucs, n_istat):
    """La nota per la scheda di una città il cui anno viene dal Ministero (il testo è in UCS_FIX)."""
    fix = UCS_FIX[year]
    return {
        "it": fix["it"].format(name=name, ucs=f"{n_ucs:,}".replace(",", "."), istat=f"{n_istat:,}".replace(",", ".")),
        "en": fix["en"].format(name=name, ucs=f"{n_ucs:,}", istat=f"{n_istat:,}"),
    }


def check_ucs(cities, counts, ucs):
    """Per ogni anno di UCS_FIX: in tutti gli altri capoluoghi il Ministero deve coincidere con l'ISTAT, reato per reato;
    nelle città corrette l'ISTAT deve ripetere ancora l'anno prima, se no l'ha corretto (o cambiato) e la voce va tolta."""
    for y, fix in UCS_FIX.items():
        m, i = ucs[y], YEARS.index(y)
        bad = []
        for code, name in fix["cities"].items():
            if ucs_key(name) not in m:
                raise SystemExit(f"INT 00062 {y}: manca {name}")
            same = [t for t in TYPE_IDS if counts[code].get(t, {}).get(y) == counts[code].get(t, {}).get(y - 1)]
            if len(same) < len(TYPE_IDS):
                raise SystemExit(f"UCS_FIX {y}: per {name} l'ISTAT non ripete più il {y - 1} "
                                 f"({len(TYPE_IDS) - len(same)} reati diversi). Controllare e togliere la voce da UCS_FIX.")
        others = [c for c in cities if c["id"] not in fix["cities"] and c["name"] not in UCS_SKIP]
        unknown = [c["name"] for c in others if ucs_key(UCS_NAMES.get(c["name"], c["name"])) not in m]
        if unknown:
            raise SystemExit(f"INT 00062 {y}: non trovo {unknown} (aggiungere il nome del Ministero a UCS_NAMES)")
        for c in others:
            row = m[ucs_key(UCS_NAMES.get(c["name"], c["name"]))]
            for t in TYPE_IDS:
                if counts[c["id"]].get(t, {}).get(y) != row[t]:
                    bad.append(f"{c['name']} {t}: ISTAT {counts[c['id']].get(t, {}).get(y)}, Ministero {row[t]}")
        if bad:
            raise SystemExit(f"INT 00062 {y} e ISTAT non coincidono più (la correzione di UCS_FIX non regge):\n  "
                             + "\n  ".join(bad))
        log(f"controllo Ministero {y}: {len(others)} capoluoghi uguali all'ISTAT su {len(TYPE_IDS)} reati; "
            f"{len(fix['cities'])} presi dal Ministero")


def area_names():
    # Nomi dei territori dal codelist CL_ITTER107, letti dai dati stessi (colonna REF_AREA)
    # tramite la struttura del dataflow.
    url = "https://esploradati.istat.it/SDMXWS/rest/codelist/IT1/CL_ITTER107"
    text = fetch(url, "cl_itter107.xml")
    import re
    names = {}
    for m in re.finditer(r'<structure:Code id="([^"]+)"[^>]*>(.*?)</structure:Code>', text, re.S):
        it = re.search(r'<common:Name xml:lang="it">([^<]*)</common:Name>', m.group(2))
        if it:
            names[m.group(1)] = it.group(1)
    return names


# ---------------------------------------------------------------- popolazione

def load_population(codes):
    """Popolazione residente al 1° gennaio per comune.

    2001-2019: ricostruzione intercensuaria ISTAT (DCIS_RICPOPRES2011, tutti i comuni);
    2019-2026: popolazione residente (DCIS_POPRES1). Il 2019 coincide nelle due fonti.
    """
    jan = defaultdict(dict)
    for i, grp in enumerate(chunks(codes, 14)):
        key = "A." + "+".join(grp) + ".JAN.TOTAL.9.TOTAL"
        for r in sdmx("164_164_DF_DCIS_RICPOPRES2011_24", key, f"pop_ric_{i}.csv"):
            y = int(r["TIME_PERIOD"])
            if y <= 2019:
                jan[r["REF_AREA"]][y] = int(float(r["OBS_VALUE"]))
    for i, grp in enumerate(chunks(codes, 14)):
        key = "A." + "+".join(grp) + ".JAN.9.TOTAL.99"
        for r in sdmx("22_289", key, f"pop_new_{i}.csv"):
            y = int(r["TIME_PERIOD"])
            if y >= 2019:
                if y == 2019 and y in jan[r["REF_AREA"]] and jan[r["REF_AREA"]][y] != int(float(r["OBS_VALUE"])):
                    log(f"  nota: popolazione 2019 diversa tra le fonti per {r['REF_AREA']}")
                jan[r["REF_AREA"]][y] = int(float(r["OBS_VALUE"]))
    # Popolazione media dell'anno t = media tra 1° gennaio t e 1° gennaio t+1.
    # È la convenzione ISTAT: riproduce i tassi pubblicati in DCCV_DELITTIPS_8.
    avg = {}
    for c in codes:
        j = jan.get(c, {})
        avg[c] = [round((j[y] + j[y + 1]) / 2) if y in j and y + 1 in j else None for y in YEARS]
    return avg


# ---------------------------------------------------------------- percezione

def perception_households():
    # Famiglie per percezione del rischio di criminalità nella zona in cui abitano
    # (Indagine Aspetti della vita quotidiana) — province e grandi comuni, 2022-2024.
    # Per area e anno: famiglie che si sentono molto e abbastanza a rischio, e tutte le famiglie.
    rows = sdmx("DF_DCSS_BEST_PPC_1_GC", "all", "best_ppc_1.csv")
    hh = defaultdict(lambda: defaultdict(dict))
    for r in rows:
        if r["GENDER"] != "T" or r["LIFE_SATISF"] != "ALL" or r["PERC_SAF_WAD"] != "ALL":
            continue
        hh[r["REF_AREA"]][int(r["TIME_PERIOD"])][r["PERC_CRIME_RISK"]] = float(r["OBS_VALUE"])
    return {area: {y: (d.get("CR_V_MUCH", 0) + d.get("CR_QUITE_BIT", 0), d["ALL"]) for y, d in by_year.items() if d.get("ALL")}
            for area, by_year in hh.items()}


def load_perception():
    share = {area: {y: round(100 * risk / tot, 1) for y, (risk, tot) in by_year.items()}
             for area, by_year in perception_households().items()}
    # EU-SILC: famiglie che dichiarano problemi di criminalità, violenza o vandalismo
    # nella zona in cui abitano (% famiglie), Italia, 2004-2025.
    rows = sdmx("33_291", "all", "silc_33_291.csv")
    silc = {}
    for r in rows:
        if (r["REF_AREA"] == "IT" and r["PROBL_DWELLING_PLACE"] == "3"
                and all(r[k] in ("99", "9", "TOTAL") for k in (
                    "TENURE_STATUS", "NUMBER_COMPONENTS", "HOUSEHOLD_TYPOLOGY", "NUMBER_OF_MIN_CHILDREN",
                    "NUMB_OF_ELDERLY", "FIFTH_EQUIV_HOUSE_INC", "SEX_MAIN_PERCEPTOR", "AGE_MAIN_EARNIER",
                    "EDU_LEV_MAIN_EARN", "LABPROF_STATUS_C_MAIN_EARNER"))):
            silc[int(r["TIME_PERIOD"])] = float(r["OBS_VALUE"])
    return share, dict(sorted(silc.items()))


# ---------------------------------------------------------------- geografia

def topo_features(topo, obj):
    """Decodifica minima di TopoJSON (anelli in coordinate lon/lat) senza dipendenze."""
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

    def ring(idx):
        pts = []
        for a in idx:
            seg = arcs[a] if a >= 0 else arcs[~a][::-1]
            pts.extend(seg if not pts else seg[1:])
        return pts

    for g in topo["objects"][obj]["geometries"]:
        if g["type"] == "Polygon":
            polys = [g["arcs"]]
        elif g["type"] == "MultiPolygon":
            polys = g["arcs"]
        else:
            continue
        yield g["properties"], [[ring(r) for r in p] for p in polys]


def centroid(polys):
    """Baricentro del poligono esterno più grande (basta per posizionare un punto)."""
    best, best_a = None, 0
    for p in polys:
        pts = p[0]
        a = cx = cy = 0
        for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
            k = x0 * y1 - x1 * y0
            a += k
            cx += (x0 + x1) * k
            cy += (y0 + y1) * k
        if a and abs(a) > best_a:
            best_a = abs(a)
            best = (cx / (3 * a), cy / (3 * a))
    return best


def load_geo():
    log("openpolis confini")
    prov_text = fetch(GEO.format(name="limits_IT_provinces.topo.json"), "limits_IT_provinces.topo.json")
    mun = json.loads(fetch(GEO.format(name="limits_IT_municipalities.topo.json"), "limits_IT_municipalities.topo.json"))
    by_code, by_name, prov_region = {}, {}, {}
    for props, polys in topo_features(mun, next(iter(mun["objects"]))):
        c = centroid(polys)
        by_code[props["com_istat_code"]] = (c, props)
        by_name.setdefault(props["name"], (c, props))
        prov_region[props["prov_istat_code"]] = props["reg_name"]
    return prov_text, by_code, by_name


# ---------------------------------------------------------------- calcoli

def rate(c, p):
    return None if c is None or not p else c / p * 1e5


def build():
    counts, it_rate = load_crimes()
    ucs = {y: ucs_counts(y) for y in UCS_FIX}
    notes = dict(NOTES)
    names = area_names()
    city_codes = sorted(a for a in counts if a.isdigit())
    log(f"{len(city_codes)} comuni capoluogo")
    pop = load_population(city_codes)
    share, silc = load_perception()
    prov_topo, geo_code, geo_name = load_geo()

    cities = []
    for code in city_codes:
        raw = names.get(code, code)
        name = RENAME.get(raw, raw)
        hit = geo_code.get(code)
        if code in SARDINIA:
            hit = geo_name.get(SARDINIA[code])
        if not hit:
            hit = geo_name.get(raw) or geo_name.get(name)
        if not hit:
            raise SystemExit(f"coordinate mancanti per {code} {raw}")
        (lon, lat), props = hit
        region = props["reg_name"].split("/")[0].strip()
        region = {"Valle d'Aosta": "Valle d'Aosta", "Trentino-Alto Adige": "Trentino-Alto Adige"}.get(region, region)
        if region.startswith("Trentino"):
            region = "Trentino-Alto Adige"
        if region.startswith("Valle"):
            region = "Valle d'Aosta"
        if region.startswith("Friuli"):
            region = "Friuli-Venezia Giulia"
        if region.startswith("Emilia"):
            region = "Emilia-Romagna"
        series = {}
        for t in TYPE_IDS:
            d = counts[code].get(t, {})
            series[t] = [d.get(y) for y in YEARS]
        # gli anni che l'ISTAT sbaglia e il Ministero no (UCS_FIX): tutti i reati dal file INT 00062, con la nota
        for y, fix in UCS_FIX.items():
            if code in fix["cities"]:
                m = ucs[y][ucs_key(fix["cities"][code])]
                for t in TYPE_IDS:
                    series[t][YEARS.index(y)] = m[t]
                if code in notes:
                    raise SystemExit(f"{name}: ha già una nota in NOTES, da unire a mano con quella di UCS_FIX {y}")
                notes[code] = ucs_note(y, name, m["TOT"], counts[code]["TOT"][y])
        for y, types in NOTES.get(code, {}).get("null", {}).items():
            for t in types:
                series[t][YEARS.index(y)] = None
        p = pop[code]
        if p[-1] is None:
            raise SystemExit(f"popolazione mancante per {code} {name}: {p}")
        perc = share.get(code)
        cities.append({
            "id": code, "name": name, "region": region, "area": MACRO[region],
            "lon": round(lon, 4), "lat": round(lat, 4),
            "pop": p, "n": series,
            "perc": {str(y): v for y, v in sorted(perc.items())} if perc else None,
        })

    check_tree(cities)
    check_ucs(cities, counts, ucs)
    italy = {
        "rate": italy_rates(counts["IT"], it_rate),
        "n": {t: [counts["IT"][t].get(y) for y in YEARS] for t in TYPE_IDS},
        "perc": {str(y): v for y, v in sorted(share.get("IT", {}).items())},
        "silc": {str(y): v for y, v in silc.items()},
    }

    data = {
        "meta": {
            "title": "Atlante della Sicurezza",
            "years": YEARS,
            "built": date.today().isoformat(),
            "note": {code: dict(note, null={str(y): t for y, t in note["null"].items()}) if "null" in note else note
                     for code, note in notes.items()},
            "sources": [
                {"id": "73_67_DF_DCCV_DELITTIPS_1", "label": "ISTAT, Delitti denunciati dalle forze di polizia all'autorità giudiziaria — per tipo di delitto (fonte: Ministero dell'Interno, banca dati SDI/SSD)"},
                {"id": "73_67_DF_DCCV_DELITTIPS_9", "label": "ISTAT, Delitti denunciati — tasso di delittuosità (Italia)"},
                {"id": "164_164_DF_DCIS_RICPOPRES2011_24", "label": "ISTAT, Popolazione residente ricostruita 2002-2019, tutti i comuni"},
                {"id": "22_289", "label": "ISTAT, Popolazione residente al 1° gennaio (2019-2026)"},
                {"id": "DF_DCSS_BEST_PPC_1_GC", "label": "ISTAT, Famiglie per percezione del rischio di criminalità nella zona in cui abitano — province e grandi comuni"},
                {"id": "33_291", "label": "ISTAT, Inquinamento, criminalità e rumore nella zona in cui si vive (EU-SILC)"},
                {"id": "openpolis/geojson-italy", "label": "Confini amministrativi ISTAT, rielaborati da openpolis (CC BY 4.0)"},
            ] + ([{
                "id": "INT 00062",
                "label": "Ministero dell’Interno, Ufficio centrale di statistica: delitti denunciati per comune capoluogo, "
                         "per i capoluoghi in cui l’ISTAT ripete i numeri dell’anno prima (" + ", ".join(
                             f"{', '.join(f['cities'].values())} nel {y}" for y, f in UCS_FIX.items()) + "). Licenza CC BY 4.0",
                "en": "Ministry of the Interior, Central Statistics Office: crimes reported by provincial capital, for the "
                      "capitals for which ISTAT repeats the previous year’s figures (" + ", ".join(
                          f"{', '.join(f['cities'].values())} in {y}" for y, f in UCS_FIX.items()) + "). CC BY 4.0 licence",
            }] if UCS_FIX else []),
        },
        "types": [{"id": t, "label": l, "group": g, "rare": r} for t, l, g, r in TYPES],
        "italy": italy,
        "cities": cities,
    }
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "vc.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    with open(os.path.join(OUT, "italia.topo.json"), "w", encoding="utf-8") as f:
        f.write(prov_topo)
    log(f"scritto data/vc.json ({os.path.getsize(os.path.join(OUT, 'vc.json')) // 1024} KB)")
    check(data)


def italy_rates(n, published):
    """Tassi nazionali ricalcolati dai conteggi, con tre decimali.

    L'ISTAT pubblica i tassi dell'Italia con un decimale: per i reati rari l'arrotondamento pesa (omicidi 2024:
    0,6 pubblicato, 0,553 dai conteggi). La popolazione è quella implicita nel tasso di tutti i delitti
    (delitti / tasso), la stessa che usa l'ISTAT; ogni tasso ricalcolato deve tornare con quello pubblicato."""
    out = {}
    for t in TYPE_IDS:
        row = []
        for y in YEARS:
            pub, c, tot, rt = published[t].get(y), n.get(t, {}).get(y), n["TOT"].get(y), published["TOT"].get(y)
            if t == "TOT" or c is None or not tot or not rt:
                row.append(round(pub, 2) if pub is not None else None)
                continue
            mine = c / (tot / rt * 1e5) * 1e5
            if pub is not None and abs(mine - pub) > 0.05 + 1e-4 * pub:
                raise SystemExit(f"tasso nazionale {t} {y}: {mine:.3f} dai conteggi, {pub} pubblicato")
            row.append(round(mine, 3))
        out[t] = row
    return out


# ---------------------------------------------------------------- controlli

def check_tree(cities):
    """Un sottotipo di furto o rapina non può superare il suo totale, né un reato tutti i delitti.

    Quando succede il dato ISTAT è sbagliato: lo script si ferma e li elenca tutti; le celle da togliere
    vanno in NOTES (con una nota per la scheda) finché l'ISTAT non le corregge."""
    bad = []
    for c in cities:
        for i, y in enumerate(YEARS):
            for parent in ("THEFT", "ROBBER"):
                kids = [k for k, p in PARENT.items() if p == parent]
                tot, s = c["n"][parent][i], sum(c["n"][k][i] or 0 for k in kids)
                if tot is not None and s > tot:
                    bad.append(f"{c['name']} {y}: {parent} {tot}, sottotipi {s}")
            for t in TYPE_IDS:
                v, tot = c["n"][t][i], c["n"]["TOT"][i]
                if t != "TOT" and v is not None and tot is not None and v > tot:
                    bad.append(f"{c['name']} {y}: {t} {v} oltre tutti i delitti ({tot})")
    if bad:
        raise SystemExit("dati ISTAT incoerenti (aggiungere le celle a NOTES):\n  " + "\n  ".join(bad))
    log("controllo sottotipi: nessun sottotipo supera il suo totale")


def check(data):
    """Controlli di coerenza: i tassi calcolati devono riprodurre quelli ISTAT."""
    rows8 = sdmx("73_67_DF_DCCV_DELITTIPS_8", "A.....", "delittips_8.csv")
    official = {(r["REF_AREA"], int(r["TIME_PERIOD"])): float(r["OBS_VALUE"])
                for r in rows8 if r["TYPE_CRIME"] == "TOT" and r["OBS_VALUE"]}
    worst = 0
    for c in data["cities"]:
        for i, y in enumerate(YEARS):
            # i conteggi presi dal Ministero (UCS_FIX) non tornano, per forza, con il tasso ISTAT costruito sull'errore
            if c["id"] in UCS_FIX.get(y, {}).get("cities", {}):
                continue
            o = official.get((c["id"], y))
            mine = rate(c["n"]["TOT"][i], c["pop"][i])
            if o and mine:
                worst = max(worst, abs(mine / o - 1))
    log(f"controllo tassi grandi comuni vs ISTAT: scarto massimo {worst:.2%}")
    if worst > 0.01:
        raise SystemExit("scarto superiore all'1%: verificare la popolazione")
    missing = [c["name"] for c in data["cities"] if any(p is None for p in c["pop"][5:])]
    if missing:
        log("popolazione incompleta dal 2011 per:", missing)


if __name__ == "__main__":
    build()
