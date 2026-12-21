#!/usr/bin/env python3
"""Atlante della Sicurezza — «Reato per reato»: una scheda per ogni tipo di reato, con tutti i numeri che l'atlante
ha su quel reato, dalla denuncia al carcere, e il confronto con l'Europa.

Per ogni reato di REATI (rapine, furti, violenze sessuali, omicidi volontari) scrive data/reati/<id>.json, e data/reati/index.json con l'elenco dei
reati che la ricerca della sezione propone (quelli già pronti e quelli in arrivo).

Le fonti sono quelle che l'atlante ha già in cache (scripts/.cache), più tre tavole ISTAT della giustizia che solo questa
sezione usa; se mancano, si scaricano con fetch() di build_data.py, che rispetta il limite dell'ISTAT (5 richieste al minuto):

  delitti denunciati      data/vc.json (Italia e capoluoghi), data/province.json (tassi per provincia), DCCV_DELITTIPS_1
                          (i sottotipi che vc.json non ha, come le rapine in banca e negli uffici postali), più il file
                          INT 00062 2025 del Ministero dell'Interno per il controllo.
  autore noto             data/autori.json (DCCV_DELITTIPS_6).
  persone segnalate       DCCV_SEGNALAZPS_1 (tutte, 2014–2024), data/minori.json (minorenni), INT 00062 «Persone
                          denunciate» per il 2025, che l'ISTAT non ha ancora.
  procure                 DCCV_PROCEEDCRIME_A_12 (procedimenti con autore noto definiti dal pubblico ministero, per tipo
                          di decisione) e DCCV_IMPUTATI_A_7 (persone per cui è iniziata l'azione penale, per sesso ed età):
                          l'ISTAT li pubblica fino al 2017.
  condanne                DCCV_CONDGEO1_8 (condannati con sentenza irrevocabile per pena inflitta e durata della
                          reclusione) e DCCV_CONDGEO1_7 (per età): fino al 2017. La pena è quella dell'intera sentenza,
                          che può riguardare anche altri reati. Dove una tavola non ha il totale di un reato (i furti, le
                          violenze sessuali) si sommano le sue voci.
  carcere                 DCCV_DETENUTI_1 (detenuti adulti presenti a fine anno con almeno un reato di quel tipo).
  vittime                 DCCV_AUTVITTPS_5 (vittime dei delitti denunciati per sesso ed età, 2007–2024): c'è solo per
                          omicidi volontari, violenze sessuali, percosse e atti persecutori.
  Europa                  data/europa.json (Eurostat crim_off_cat).

Uso:  python3 scripts/build_reati.py      (dalla cartella atlante-della-sicurezza/, dopo build_data, build_comuni,
                                          build_autori, build_minori, build_carceri e build_europa)

Si ferma se: un sottotipo supera il totale in un anno; i delitti ISTAT non sono quelli di vc.json; i numeri del Ministero
per il 2025 non sono quelli dell'ISTAT (delitti, per tipo) o le segnalazioni del Ministero per il 2024 non sono quelle
dell'ISTAT; le decisioni del pubblico ministero non sommano il totale (azione penale = citazione + direttissimo + decreto
penale + rinvio a giudizio + rito alternativo; archiviazione = le sue quattro voci); le classi di durata della reclusione
non sommano il totale; i condannati per età non tornano con quelli per pena entro l'1%; i detenuti calcolati dalla quota
non tornano con data/carceri.json; una provincia della carta non trova i suoi dati.
"""
import csv
import json
import os
import sys
from collections import defaultdict
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_data import CACHE, OUT, ROOT, log, sdmx, xlsx_sheet  # noqa: E402

VCACHE = os.path.join(CACHE, "viminale")

# Per ogni reato, il suo nome in ogni fonte. Un reato nuovo è una riga in più qui (e i suoi testi in REATI_TESTI della
# pagina): un blocco della scheda resta vuoto, e la pagina lo nasconde, se la sua fonte non ha quel reato (None).
REATI = {
    "rapine": {
        "nome": "Rapine", "singolare": "rapina", "en": "Robbery",
        "genere": "f", "art": "le", "un": "una",   # per accordare le frasi della pagina: «le rapine denunciate», «una rapina»
        "vc": "ROBBER",                        # data/vc.json, data/province.json, data/autori.json, data/minori.json
        "anni_mappa": 1,                       # quanti anni media la carta: più di uno se i casi per provincia sono pochi
        "sotto": [                             # DCCV_DELITTIPS_1, in ordine di peso: codice, titolo, codice INT 00062, nome nelle frasi
            ("STREETROB", "In strada", "17.h", "le rapine in strada"),
            ("SHOPROB", "Nei negozi", "17.d", "le rapine nei negozi"),
            ("HOUSEROB", "In casa", "17.a", "le rapine in casa"),
            ("POSTROB", "Negli uffici postali", "17.c", "le rapine negli uffici postali"),
            ("BANKROB", "In banca", "17.b", "le rapine in banca"),
        ],
        "altro": ("Altrove", "rapine a chi trasporta soldi o preziosi, a camion, e quelle senza un luogo indicato"),
        "citati": [("ROBBHOM", "03.a", "Gli omicidi commessi per rubare, durante una rapina o un furto,", "Omicidi per rubare")],
        "vittime": None,                       # DCCV_AUTVITTPS_5 ha le vittime solo di omicidi, violenze sessuali, percosse, stalking
        "ucs": "17.0",                         # INT 00062, codice del delitto
        "giust": "RA", "giust_tent": "RAPT",   # CL_GIUST_REATO: RA = rapina (art. 628 c.p.), RAPT = di cui tentata
        "tent": ("riuscita o tentata", "per un tentativo"),
        "dap": "RA",                           # DCCV_DETENUTI_1
        "eu": "rapine",                        # data/europa.json
    },
    "furti": {
        "nome": "Furti", "singolare": "furto", "en": "Theft",
        "genere": "m", "art": "i", "un": "un",
        "vc": "THEFT", "anni_mappa": 1,
        "sotto": [
            ("BURGTHEF", "In casa", "15.d", "i furti in casa"),
            ("PICKTHEF", "Borseggi", "15.b", "i borseggi"),
            ("CARTHEF", "Auto rubate", "15.k", "i furti d’auto"),
            ("VEHITHEF", "Su auto in sosta", "15.f", "i furti su auto in sosta"),
            ("SHOPTHEF", "Nei negozi", "15.e", "i furti nei negozi"),
            ("BAGTHEF", "Scippi", "15.a", "gli scippi"),
        ],
        "altro": ("Altri furti", "furti di moto, motorini e camion, di opere d’arte, negli uffici pubblici e quelli senza un luogo indicato"),
        "citati": [],
        "vittime": None,
        "ucs": "15.0",
        # Le tavole della giustizia hanno il totale dei furti (FU) solo in alcune: dove manca si sommano le sue voci (furto
        # semplice e aggravato, in abitazione e con strappo, punibili a querela, in depositi di armi). I tentati ci sono solo
        # per il furto semplice e aggravato, quindi la scheda non li mostra.
        "giust": ("FU", ["FUL", "FUA", "FUQ", "FUD"]), "giust_tent": None, "tent": None,
        "dap": "FU", "eu": "furti",
    },
    "violenze-sessuali": {
        "nome": "Violenze sessuali", "singolare": "violenza sessuale", "en": "Sexual violence",
        "genere": "f", "art": "le", "un": "una",
        "vc": "RAPE", "anni_mappa": 3,
        "sotto": [], "altro": None, "citati": [],
        "vittime": "RAPE",
        "ucs": "12.0",
        "giust": ("VS", ["VSU", "VSGR"]), "giust_tent": None, "tent": None,   # violenza sessuale e di gruppo
        "dap": "VS", "eu": "violenza_sessuale",
    },
    "omicidi": {
        "nome": "Omicidi volontari", "singolare": "omicidio volontario", "en": "Intentional homicide",
        "genere": "m", "art": "gli", "un": "un",
        "vc": "INTENHOM", "anni_mappa": 5,
        "sotto": [], "altro": None,
        "citati": [("MAFIAHOM", "03.b", "Gli omicidi registrati come omicidi di mafia", "Di mafia"),
                   ("ROBBHOM", "03.a", "Quelli commessi per rubare, durante una rapina o un furto,", "Per rubare")],
        "vittime": "INTENHOM",
        "ucs": "03.0",
        # Le denunce contano gli omicidi consumati; nelle tavole della giustizia OMV comprende anche i tentati (OMVT).
        "giust": "OMV", "giust_tent": "OMVT", "tent": ("consumato o tentato", "per un tentato omicidio"),
        "dap": "OMV", "eu": "omicidi",
    },
}

# I reati che la ricerca propone: tutti i tipi di data/vc.json, con le parole con cui li si cerca. Quelli senza scheda
# compaiono come «in arrivo».
CERCA = {
    "ROBBER": ("rapine", ["rapina", "rapine", "rapinatori", "rapina in banca", "rapina in casa", "rapina in strada", "628"]),
    "THEFT": ("furti", ["furto", "furti"]),
    "BURGTHEF": ("furti", ["furto in casa", "furti in abitazione", "ladri in casa", "svaligiare"]),
    "PICKTHEF": ("furti", ["borseggio", "borseggi", "borseggiatori", "furto con destrezza"]),
    "BAGTHEF": ("furti", ["scippo", "scippi", "furto con strappo"]),
    "SHOPTHEF": ("furti", ["taccheggio", "furto nei negozi"]),
    "CARTHEF": ("furti", ["furto d'auto", "furto auto", "auto rubate", "macchina rubata"]),
    "VEHITHEF": ("furti", ["furto su auto in sosta"]),
    "INTENHOM": ("omicidi", ["omicidio", "omicidi", "femminicidio", "assassinio", "uccisione"]),
    "ATTEMPHOM": (None, ["tentato omicidio"]),
    "CULPINJU": (None, ["lesioni", "aggressione", "aggressioni", "accoltellamento", "rissa"]),
    "BLOWS": (None, ["percosse"]),
    "MENACE": (None, ["minacce", "minaccia"]),
    "RAPE": ("violenze-sessuali", ["violenza sessuale", "stupro", "violenze sessuali"]),
    "SWINCYB": (None, ["truffa", "truffe", "frode informatica", "truffa online", "phishing", "raggiro"]),
    "CYBERCRIM": (None, ["delitti informatici", "reati informatici", "crimini informatici", "online", "hacker", "accesso abusivo"]),
    "EXTORT": (None, ["estorsione", "pizzo", "racket"]),
    "USURY": (None, ["usura", "strozzinaggio"]),
    "RECEIV": (None, ["ricettazione"]),
    "DAMAGE": (None, ["danneggiamento", "vandalismo"]),
    "DRUG": (None, ["droga", "droghe", "spaccio", "stupefacenti", "cocaina", "hashish"]),
}

# Le parole delle pagine in inglese (en/reati/), per reato: il nome nei titoli e nelle frasi, «reported» o «recorded»,
# le voci interne, gli omicidi citati e i tentativi («uno» va dopo «at least»: «at least one robbery»). Le scrive nel JSON sotto "en", e reati.js le usa sulle pagine in en/.
EN = {
    "rapine": {
        "nome": "Robberies", "conta": "robberies", "per": "robbery", "uno": "one robbery", "den": "reported",
        "tent": ["completed or attempted", "for an attempt"],
        "sotto": {"STREETROB": ["On the street", "street robberies"], "SHOPROB": ["In shops", "shop robberies"],
                  "HOUSEROB": ["In homes", "robberies in homes"], "POSTROB": ["In post offices", "post office robberies"],
                  "BANKROB": ["In banks", "bank robberies"]},
        "altro": ["Elsewhere", "robberies of people carrying cash or valuables and of lorries, and those with no place recorded"],
        "citati": {"ROBBHOM": ["Homicides committed to steal, during a robbery or a theft,", "Homicides to steal"]},
    },
    "furti": {
        "nome": "Thefts", "conta": "thefts", "per": "theft", "uno": "one theft", "den": "reported", "tent": None,
        "sotto": {"BURGTHEF": ["In homes", "home burglaries"], "PICKTHEF": ["Pickpocketing", "pickpocketing"],
                  "CARTHEF": ["Cars stolen", "car thefts"], "VEHITHEF": ["From parked cars", "thefts from parked cars"],
                  "SHOPTHEF": ["In shops", "shoplifting"], "BAGTHEF": ["Bag snatching", "bag snatching"]},
        "altro": ["Other thefts", "thefts of motorbikes, scooters and lorries, of works of art, from public offices, and those with no place recorded"],
        "citati": {},
    },
    "violenze-sessuali": {
        "nome": "Sexual violence", "conta": "cases of sexual violence", "per": "sexual violence",
        "uno": "one count of sexual violence", "den": "reported", "tent": None, "sotto": {}, "altro": None, "citati": {},
    },
    "omicidi": {
        "nome": "Intentional homicides", "conta": "intentional homicides", "per": "intentional homicide",
        "uno": "one intentional homicide", "den": "recorded", "tent": ["completed or attempted", "for attempted homicide"],
        "sotto": {}, "altro": None,
        "citati": {"MAFIAHOM": ["Homicides recorded as mafia killings", "Mafia killings"],
                   "ROBBHOM": ["Those committed to steal, during a robbery or a theft,", "To steal"]},
    },
}
# I nomi dei reati e dei gruppi in inglese, come in vc.js (TYPE_EN, groupName), e le parole per cercarli in inglese.
LABEL_EN = {
    "THEFT": "Thefts (all)", "BURGTHEF": "Home burglaries", "PICKTHEF": "Pickpocketing", "BAGTHEF": "Bag snatching",
    "SHOPTHEF": "Shoplifting", "CARTHEF": "Car thefts", "VEHITHEF": "Thefts from parked cars", "ROBBER": "Robberies (all)",
    "STREETROB": "Street robberies", "HOUSEROB": "Home robberies", "SHOPROB": "Shop robberies", "INTENHOM": "Intentional homicides",
    "ATTEMPHOM": "Attempted homicides", "CULPINJU": "Assaults causing injury", "BLOWS": "Assaults without injury", "MENACE": "Threats",
    "RAPE": "Sexual violence", "SWINCYB": "Fraud and online fraud", "CYBERCRIM": "Cybercrime", "EXTORT": "Extortion",
    "USURY": "Loan sharking", "RECEIV": "Handling stolen goods", "DAMAGE": "Criminal damage", "DRUG": "Drug offences",
}
GROUP_EN = {"Furti": "Thefts", "Rapine": "Robberies", "Contro la persona": "Against the person",
            "Patrimonio ed economia": "Property and economy", "Altro": "Other"}
CERCA_EN = {
    "ROBBER": ["robbery", "robberies", "robber", "mugging", "bank robbery", "street robbery"],
    "THEFT": ["theft", "thefts", "stealing"],
    "BURGTHEF": ["burglary", "home burglary", "break-in", "housebreaking"],
    "PICKTHEF": ["pickpocketing", "pickpocket"],
    "BAGTHEF": ["bag snatching", "snatch theft"],
    "SHOPTHEF": ["shoplifting"],
    "CARTHEF": ["car theft", "stolen car", "vehicle theft"],
    "VEHITHEF": ["theft from cars", "theft from vehicles"],
    "INTENHOM": ["homicide", "homicides", "murder", "killing", "femicide"],
    "ATTEMPHOM": ["attempted murder", "attempted homicide"],
    "CULPINJU": ["assault", "injury", "stabbing", "fight"],
    "BLOWS": ["assault", "battery", "beating"],
    "MENACE": ["threat", "threats", "intimidation"],
    "RAPE": ["rape", "sexual assault", "sexual violence"],
    "SWINCYB": ["fraud", "scam", "online fraud", "phishing"],
    "CYBERCRIM": ["cybercrime", "hacking", "computer crime", "online"],
    "EXTORT": ["extortion", "racketeering", "protection money"],
    "USURY": ["loan sharking", "usury"],
    "RECEIV": ["handling stolen goods", "fencing"],
    "DAMAGE": ["criminal damage", "vandalism"],
    "DRUG": ["drugs", "drug dealing", "cocaine", "cannabis", "hashish"],
}

# La carta: i confini di oggi (data/italia.topo.json) ma, in Sardegna, i dati delle quattro province storiche, come in vc.js.
SARD_OLD = {"112": "ITG25", "113": "ITG25", "114": "ITG26", "116": "ITG26", "115": "ITG28", "117": "ITG27", "118": "ITG27", "119": "ITG27"}


def jload(name):
    with open(os.path.join(OUT, name), encoding="utf-8") as f:
        return json.load(f)


def ccsv(name):
    path = os.path.join(CACHE, name)
    if not os.path.exists(path):
        raise SystemExit(f"manca scripts/.cache/{name}: lancia prima lo script che lo scarica")
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def series(d, years):
    return [d.get(str(y)) for y in years]


def num(v):
    if v in (None, ""):
        return None
    x = float(v)
    return int(x) if x.is_integer() else x


def ucs_italia(fname, code):
    """Il valore nazionale di un delitto nel foglio «ITALIA ELENCO» di un file INT 00062: {codice: n}."""
    path = os.path.join(VCACHE, fname)
    rows = xlsx_sheet(path, "ITALIA ELENCO")
    out = {}
    for r in rows:
        if len(r) >= 4 and isinstance(r[2], str) and isinstance(r[3], (int, float)):
            out[r[2].split()[0]] = int(r[3])
    if code not in out:
        raise SystemExit(f"{fname}: manca il delitto {code}")
    return out


def codici(R, righe):
    """I codici CL_GIUST_REATO del reato in una tavola: il totale se la tavola lo ha, altrimenti le sue voci da sommare."""
    g = R["giust"]
    if isinstance(g, str):
        return {g}
    tot, voci = g
    return {tot} if any(x["TYPE_OFFENCE"] == tot for x in righe) else set(voci)


def build_one(rid, R):
    vc = jload("vc.json")
    YEARS = vc["meta"]["years"]
    t = R["vc"]
    fails = []

    # ------------------------------------------------ nel tempo: Italia e sottotipi
    d1 = defaultdict(dict)
    for x in ccsv("delittips_1.csv"):
        if x["REF_AREA"] == "IT" and x["OBS_VALUE"]:
            d1[x["TYPE_CRIME"]][x["TIME_PERIOD"]] = num(x["OBS_VALUE"])
    tot = vc["italy"]["n"][t]
    if series(d1[t], YEARS) != tot:
        fails.append(f"{t}: i delitti di DCCV_DELITTIPS_1 non sono quelli di vc.json")
    sotto = []
    for code, label, _, frase in R["sotto"]:
        s = series(d1[code], YEARS)
        for y, a, b in zip(YEARS, s, tot):
            if a is not None and b is not None and a > b:
                fails.append(f"{code} {y}: {a} più del totale {b}")
        sotto.append({"id": code, "label": label, "frase": frase, "n": s})
    for i, y in enumerate(YEARS):
        somma = sum(s["n"][i] or 0 for s in sotto)
        if somma > tot[i]:
            fails.append(f"{y}: i sottotipi sommano {somma}, più del totale {tot[i]}")
    tempo = {
        "anni": YEARS, "n": tot, "rate": vc["italy"]["rate"][t], "sotto": sotto,
        "altro": {"label": R["altro"][0], "note": R["altro"][1]} if R["altro"] else None,
        "citati": [{"frase": frase, "label": lab, "n": series(d1[code], YEARS)} for code, _, frase, lab in R["citati"]],
    }

    # controllo con il Ministero dell'Interno, 2025: totale e sottotipi
    ucs25 = ucs_italia("INT00062 Delitti denunciati 2025 ITA-REG-PROV-CP.xlsx", R["ucs"])
    if ucs25[R["ucs"]] != tot[-1]:
        fails.append(f"Ministero 2025: {ucs25[R['ucs']]} delitti, ISTAT {tot[-1]}")
    for code, label, ucode, _ in R["sotto"]:
        if ucs25.get(ucode) != d1[code].get(str(YEARS[-1])):
            fails.append(f"Ministero 2025, {label}: {ucs25.get(ucode)} contro ISTAT {d1[code].get(str(YEARS[-1]))}")
    for code, ucode, frase, _ in R["citati"]:
        if ucs25.get(ucode) != d1[code].get(str(YEARS[-1])):
            fails.append(f"Ministero 2025, {code}: {ucs25.get(ucode)} contro ISTAT {d1[code].get(str(YEARS[-1]))}")

    # ------------------------------------------------ nello spazio: province e capoluoghi
    prov = jload("province.json")["prov"]
    km = R["anni_mappa"]

    def media(arr):
        v = [x for x in arr[-km:] if x is not None]
        return round(sum(v) / len(v), 2) if len(v) == km else None
    provs = {k: {"name": p["name"], "region": p["region"], "rate": p["rate"][t], "v": media(p["rate"][t])} for k, p in prov.items()}
    topo = jload("italia.topo.json")
    comuni = jload("comuni.json")["comuni"]
    sig = defaultdict(lambda: defaultdict(int))
    for c in comuni:
        sig[c[2]][c[3]] += 1
    topo2prov = {}
    for g in topo["objects"]["provinces"]["geometries"]:
        pr = g["properties"]
        code = pr["prov_istat_code"]
        if code in SARD_OLD:
            k = SARD_OLD[code]
        elif sig.get(pr["prov_acr"]):
            k = max(sig[pr["prov_acr"]].items(), key=lambda kv: kv[1])[0]
        else:
            k = None
        if k not in provs:
            fails.append(f"carta: la provincia {pr['prov_name']} ({code}) non trova i suoi dati ({k})")
        topo2prov[code] = k

    # ------------------------------------------------ dopo la denuncia
    autori = jload("autori.json")
    noto = {"anni": autori["meta"]["years"], "pct": autori["italia"].get(t)}

    s1 = defaultdict(dict)
    for x in ccsv("minori_segn1.csv"):
        if x["REF_AREA"] == "IT" and x["TYPE_CRIME"] == t and x["OBS_VALUE"]:
            s1[x["TIME_PERIOD"]] = num(x["OBS_VALUE"])
    segn_years = sorted(int(y) for y in s1)
    ucs_p25 = ucs_italia("INT00062 Persone denunciate 2025 ITA REG PROV-CP.xlsx", R["ucs"])[R["ucs"]]
    ucs_p24 = ucs_italia("INT00062_Persone_denunciate_2024_ITA_REG_PROV-CP.xlsx", R["ucs"])[R["ucs"]]
    if ucs_p24 != s1.get("2024"):
        fails.append(f"segnalazioni 2024: Ministero {ucs_p24}, ISTAT {s1.get('2024')}")
    seg_anni = segn_years + ([2025] if 2025 not in segn_years else [])
    seg_n = [s1.get(str(y)) for y in segn_years] + ([ucs_p25] if 2025 not in segn_years else [])
    mi = jload("minori.json")
    mi_by = dict(zip(mi["meta"]["years"], mi["italia"]["min"][t]))
    segn = {"anni": seg_anni, "n": seg_n, "minori": [mi_by.get(y) for y in seg_anni],
            "minori_anni": mi["meta"]["years"], "minori_n": mi["italia"]["min"][t]}

    # procure: procedimenti con autore noto definiti dal PM, per decisione
    righe = ccsv("reati_dccv_proceedcrime_a_12.csv")
    cod_pr = codici(R, righe)
    pr12 = defaultdict(lambda: defaultdict(int))
    for x in righe:
        if x["TYPE_OFFENCE"] in cod_pr and x["OBS_VALUE"]:
            pr12[x["TYPE_DECISION"]][x["TIME_PERIOD"]] += num(x["OBS_VALUE"])
    pyears = sorted(int(y) for y in pr12["ALL_KNOW"])
    # una decisione che non c'è in un anno vale zero (per esempio il decreto penale per un omicidio): i controlli sotto
    # verificano comunque che le voci sommino i totali
    dec = {k: [pr12[k].get(str(y), 0) for y in pyears] for k in ["ALL_KNOW", "PROS", "SUMJ", "IMMJ", "PENOR", "REMJ", "ALTP", "ARCH", "REQARC", "LCOND", "EXPT", "AROTH"]}
    for i, y in enumerate(pyears):
        if dec["PROS"][i] != sum(dec[k][i] for k in ["SUMJ", "IMMJ", "PENOR", "REMJ", "ALTP"]):
            fails.append(f"procure {y}: l'azione penale non somma le sue voci")
        if dec["ARCH"][i] != sum(dec[k][i] for k in ["REQARC", "LCOND", "EXPT", "AROTH"]):
            fails.append(f"procure {y}: l'archiviazione non somma le sue voci")
        if dec["ALL_KNOW"][i] != dec["PROS"][i] + dec["ARCH"][i]:
            fails.append(f"procure {y}: azione penale e archiviazione non sommano il totale")

    # persone per cui è iniziata l'azione penale
    righe = ccsv("reati_dccv_imputati_a_7.csv")
    cod_im = codici(R, righe)
    G, GT = "giust", "tent"   # nelle chiavi: il reato (somma dei suoi codici) e i tentati
    imp = defaultdict(lambda: defaultdict(int))
    for x in righe:
        if x["PLACE_BIRTH"] != "ITTOT" or not x["OBS_VALUE"]:
            continue
        if x["TYPE_OFFENCE"] in cod_im:
            imp[(G, x["SEX"], x["AGE_OF_DEFENDANT"])][x["TIME_PERIOD"]] += num(x["OBS_VALUE"])
        elif x["TYPE_OFFENCE"] == R["giust_tent"]:
            imp[(GT, x["SEX"], x["AGE_OF_DEFENDANT"])][x["TIME_PERIOD"]] += num(x["OBS_VALUE"])
    iyears = sorted(int(y) for y in imp[(G, "T", "TOTAL")])
    ETA = ["Y18-24", "Y25-29", "Y30-34", "Y35-39", "Y40-44", "Y45-49", "Y50-54", "Y55-59", "Y60-64", "Y65-69", "Y70-74", "Y_GE75"]
    ultimo = str(iyears[-1])
    imputati = {
        "anni": iyears,
        "n": series(imp[(G, "T", "TOTAL")], iyears),
        "tentate": series(imp[(GT, "T", "TOTAL")], iyears) if R["giust_tent"] else None,
        "donne": series(imp[(G, "F", "TOTAL")], iyears),
        "eta": [[e, imp[(G, "T", e)].get(ultimo)] for e in ETA],
        "eta_nsp": imp[(G, "T", "NSP")].get(ultimo),
    }
    s_eta = sum(v or 0 for _, v in imputati["eta"]) + (imputati["eta_nsp"] or 0)
    if s_eta != imputati["n"][-1]:
        fails.append(f"imputati {ultimo}: le età sommano {s_eta}, non {imputati['n'][-1]}")
    if any((a or 0) + (b or 0) != c for a, b, c in zip(imputati["donne"], series(imp[(G, "M", "TOTAL")], iyears), imputati["n"])):
        fails.append("imputati: donne e uomini non sommano il totale")

    # condanne irrevocabili, per pena e durata
    righe = ccsv("reati_dccv_condgeo1_8.csv")
    cod_c8 = codici(R, righe)
    c8 = defaultdict(lambda: defaultdict(int))
    for x in righe:
        if x["TYPE_OFFENCE"] in cod_c8 and x["SEX"] == "9" and x["GEO_ORIGIN_TERRITORY"] == "WORLD" and x["OBS_VALUE"]:
            c8[(x["SENTENCE_IMPOSED"], x["SENTENCE_PERIOD"])][x["TIME_PERIOD"]] += num(x["OBS_VALUE"])
    righe = ccsv("reati_dccv_condgeo1_7.csv")
    cod_c7 = codici(R, righe)
    c7 = defaultdict(lambda: defaultdict(int))
    for x in righe:
        if x["SEX"] != "9" or not x["OBS_VALUE"]:
            continue
        if x["TYPE_OFFENCE"] in cod_c7:
            c7[(G, x["AGE_SERIOUS_CRIMECOMMIT"])][x["TIME_PERIOD"]] += num(x["OBS_VALUE"])
        elif x["TYPE_OFFENCE"] == R["giust_tent"]:
            c7[(GT, x["AGE_SERIOUS_CRIMECOMMIT"])][x["TIME_PERIOD"]] += num(x["OBS_VALUE"])
    cyears = sorted(int(y) for y in c7[(G, "TOTAL")])
    CLASSI = [("M_UN1", "fino a 1 mese"), ("M1D1-3", "1–3 mesi"), ("M3D1-6", "3–6 mesi"), ("M6D1-12", "6 mesi – 1 anno"),
              ("Y1D1-2", "1–2 anni"), ("Y2D1-3", "2–3 anni"), ("Y3D1-5", "3–5 anni"), ("Y5D1-10", "5–10 anni"), ("Y_GE10D1", "oltre 10 anni")]
    for y in cyears:
        s = sum(c8[("RECL", k)].get(str(y), 0) for k, _ in CLASSI)
        if s != c8[("RECL", "TOTAL")].get(str(y)):
            fails.append(f"condanne {y}: le classi di durata sommano {s}, non {c8[('RECL', 'TOTAL')].get(str(y))}")
        per_pena = sum(c8[(p, "TOTAL")].get(str(y), 0) for p in ("RECL", "PEN", "HARR", "WPU"))
        tot7 = c7[(G, "TOTAL")][str(y)]
        if abs(per_pena - tot7) > 0.01 * tot7:
            fails.append(f"condanne {y}: per pena {per_pena}, per età {tot7}")
    condanne = {
        "anni": cyears,
        "n": series(c7[(G, "TOTAL")], cyears),
        "tentate": series(c7[(GT, "TOTAL")], cyears) if R["giust_tent"] else None,
        "reclusione": series(c8[("RECL", "TOTAL")], cyears),
        "classi": [{"id": k, "label": lab, "n": series(c8[("RECL", k)], cyears)} for k, lab in CLASSI],
        "minorenni": [(a or 0) + (b or 0) for a, b in zip(series(c7[(G, "Y_UN15")], cyears), series(c7[(G, "Y16-17")], cyears))],
    }

    # vittime: per sesso e per età (DCCV_AUTVITTPS_5, vittime dei delitti denunciati; c'è per pochi reati)
    vittime = None
    if R["vittime"]:
        vs = defaultdict(lambda: defaultdict(int))
        for x in ccsv("reati_dccv_autvittps_5.csv"):
            if x["DATA_TYPE"] == "VICTIM" and x["TYPE_CRIME"] == R["vittime"] and x["CITIZENSHIP"] == "TOTAL" and x["OBS_VALUE"]:
                vs[("sex", x["SEX"])][x["TIME_PERIOD"]] += num(x["OBS_VALUE"])
                vs[("age", x["AGE"])][x["TIME_PERIOD"]] += num(x["OBS_VALUE"])
        vy = sorted(int(y) for y in vs[("sex", "2")])
        donne, uomini = series(vs[("sex", "2")], vy), series(vs[("sex", "1")], vy)
        u14, m1417 = series(vs[("age", "Y_UN13")], vy), series(vs[("age", "Y14-17")], vy)
        for i, y in enumerate(vy):
            per_eta = sum(v[str(y)] for k, v in vs.items() if k[0] == "age")
            if per_eta != donne[i] + uomini[i]:
                fails.append(f"vittime {y}: per età {per_eta}, per sesso {donne[i] + uomini[i]}")
        vittime = {"anni": vy, "donne": donne, "uomini": uomini, "under14": u14, "minori": [a + b for a, b in zip(u14, m1417)]}

    # carcere: quota dei detenuti con almeno un reato di quel tipo
    dt = defaultdict(dict)
    for x in ccsv("detenuti_1.csv"):
        if x["SEX"] == "9" and x["CITIZENSHIP"] == "WORLD" and x["TYPE_OFFENCE"] in (R["dap"], "ALL") and x["OBS_VALUE"]:
            dt[x["TYPE_OFFENCE"]][x["TIME_PERIOD"]] = num(x["OBS_VALUE"])
    dyears = sorted(int(y) for y in dt[R["dap"]])
    pct = series(dt[R["dap"]], dyears)
    tutti = series(dt["ALL"], dyears)
    nd = [round(p * a / 100) for p, a in zip(pct, tutti)]
    car = jload("carceri.json")
    ref = next((r for r in car["reati"] if r["id"] == R["dap"]), None)
    # la quota ISTAT ha uno o due decimali: dal suo arrotondamento viene uno scarto fino a mezzo decimo di punto
    if ref and abs(ref["n"] - nd[-1]) > max(2, 0.0005 * tutti[-1]):
        fails.append(f"carcere {dyears[-1]}: {nd[-1]} detenuti dalla quota, carceri.json {ref['n']}")
    if ref:
        nd[-1] = ref["n"]   # l'ultimo anno come nella pagina sulle carceri
    carcere = {"anni": dyears, "pct": pct, "n": nd, "tutti": tutti}

    # ------------------------------------------------ Europa
    eu = jload("europa.json")
    ind = eu["ind"].get(R["eu"]) if R["eu"] else None
    europa = None
    if ind:
        names = {p["id"]: p["it"] for p in eu["paesi"]}
        names_en = {p["id"]: p["en"] for p in eu["paesi"]}
        ue = eu["meta"]["ue"]
        last = ind["last"]["v"]
        rank = sorted((c for c in ue if last.get(c) is not None), key=lambda c: -last[c])
        # Il dato italiano di Eurostat si confronta nel tempo solo dagli anni in cui sta con quello ISTAT in un rapporto
        # stabile: per le rapine, fino al 2013 Eurostat ha numeri italiani di circa il 45% più alti (comprende gli scippi),
        # dal 2014 la differenza è di pochi punti; per i furti Eurostat ha circa l'87% dei furti ISTAT (i furti in casa sono
        # un'altra voce), ma fino al 2012 il rapporto cambia. La serie parte dal primo anno da cui in poi il rapporto resta
        # entro il 6% di quello dell'ultimo anno.
        ey, eit = ind["years"], ind["v"]["IT"]
        ratio = {y: eit[i] / tempo["rate"][tempo["anni"].index(y)] for i, y in enumerate(ey)
                 if eit[i] is not None and y in tempo["anni"]}
        r_last = ratio[max(ratio)]
        da = ey[-1]
        for y in sorted(ratio, reverse=True):
            if abs(ratio[y] / r_last - 1) > 0.06:
                break
            da = y
        k0 = ey.index(da)
        if len(ey) - k0 < 5:
            fails.append(f"Europa: Eurostat e ISTAT coincidono solo dal {da}")
        prima = [round(ratio[y], 2) for y in ey[:k0] if y in ratio]
        # Perché prima no: se negli anni tagliati Eurostat meno ISTAT è, all'unità, un altro tipo di delitto
        # (per le rapine: gli scippi), la nota lo dice.
        extra = None
        en = (ind.get("n") or {}).get("IT")
        pre = [y for y in ey[:k0] if y in YEARS and en and en[ey.index(y)] is not None]
        if en and pre:
            diff = {y: en[ey.index(y)] - tot[YEARS.index(y)] for y in pre}
            for tid, arr in vc["italy"]["n"].items():
                if tid != t and all(arr[YEARS.index(y)] == diff[y] for y in pre):
                    extra = {"id": tid, "label": next((x["label"] for x in vc["types"] if x["id"] == tid), tid)}
                    break
        # quanti paesi dell'Unione, con il dato in tutti e due gli anni, sono cambiati meno (in %) dell'Italia
        v0 = {c: ind["v"][c][k0] for c in ue if c in ind["v"] and ind["v"][c][k0] and ind["v"][c][-1] is not None}
        cambi = {c: ind["v"][c][-1] / v0[c] - 1 for c in v0}
        calo = {"it": round(cambi.get("IT", 0), 4), "meno_dell_it": sum(1 for c, x in cambi.items() if c != "IT" and x > cambi["IT"]),
                "di": len(cambi) - 1} if "IT" in cambi else None
        europa = {
            "anni": ey[k0:], "it": eit[k0:], "med": ind["eu"]["med"][k0:], "q1": ind["eu"]["q1"][k0:], "q3": ind["eu"]["q3"][k0:],
            "taglio": {"da": da, "rapporto_prima": prima, "extra": extra, "rapporto": round(r_last, 3)},
            "calo": calo,
            "anno": ind["last"]["y1"], "last": {c: v for c, v in last.items() if v is not None},
            "nomi": {c: names.get(c, c) for c in last}, "nomi_en": {c: names_en.get(c, c) for c in last}, "ue": ue, "pos": rank.index("IT") + 1 if "IT" in rank else None,
            "di": len(rank), "iccs": ind.get("iccs"), "conf": ind.get("conf"),
        }

    if fails:
        raise SystemExit("build_reati.py, " + rid + ":\n  " + "\n  ".join(fails))

    return {
        "id": rid, "nome": R["nome"], "singolare": R["singolare"], "genere": R["genere"], "art": R["art"], "un": R["un"],
        "tent": R["tent"], "vc_label": next(x["label"] for x in vc["types"] if x["id"] == t),
        # gli omicidi citati nello stesso ordine di "citati" (lì non c'è il codice)
        "en": {**EN[rid], "citati": [EN[rid]["citati"][c[0]] for c in R["citati"]], "vc_label": LABEL_EN[t]},
        "giust_codici": {"procure": sorted(cod_pr), "imputati": sorted(cod_im), "condanne": sorted(cod_c8)},
        "meta": {"built": date.today().isoformat(), "anni": YEARS},
        "tempo": tempo,
        "spazio": {"prov": provs, "topo2prov": topo2prov, "anni": YEARS, "anni_mappa": km, "it": media(vc["italy"]["rate"][t])},
        "noto": noto, "segnalazioni": segn,
        "procure": {"anni": pyears, **{k.lower(): v for k, v in dec.items()}},
        "imputati": imputati, "condanne": condanne, "carcere": carcere, "vittime": vittime, "europa": europa,
    }


def build():
    os.makedirs(os.path.join(OUT, "reati"), exist_ok=True)
    vc = jload("vc.json")
    idx = []
    for ty in vc["types"]:
        if ty["id"] == "TOT" or ty["id"] not in CERCA:
            continue
        rid, words = CERCA[ty["id"]]
        # una voce che sta dentro la scheda di un altro reato (i furti in casa nella scheda dei furti) lo dice
        dentro = REATI[rid]["nome"] if rid and REATI[rid]["vc"] != ty["id"] else None
        idx.append({"vc": ty["id"], "label": ty["label"], "group": ty["group"], "id": rid, "dentro": dentro, "cerca": words,
                    "en": {"label": LABEL_EN[ty["id"]], "group": GROUP_EN[ty["group"]], "cerca": CERCA_EN[ty["id"]],
                           "dentro": REATI[rid]["en"].lower() if dentro else None}})
    for rid, R in REATI.items():
        data = build_one(rid, R)
        path = os.path.join(OUT, "reati", rid + ".json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        log(f"scritto data/reati/{rid}.json ({os.path.getsize(path) // 1024} kB)")
    with open(os.path.join(OUT, "reati", "index.json"), "w", encoding="utf-8") as f:
        json.dump({"reati": idx}, f, ensure_ascii=False, separators=(",", ":"))
    log(f"scritto data/reati/index.json ({len(idx)} reati, {len(REATI)} schede)")
    import make_reati_pages  # noqa: E402  (le pagine: testata e piè di pagina copiati da un approfondimento)
    make_reati_pages.write_all()


if __name__ == "__main__":
    os.chdir(ROOT)
    build()
