"""Pagine statiche per i motori di ricerca e gli assistenti AI.

Scrive, dai dati di data/vc.json (più carceri.json e rimpatri.json per llms.txt):

- citta/<nome>.html: una pagina per ognuno dei 108 capoluoghi, con i numeri principali in chiaro
  nell'HTML (i crawler degli assistenti AI non eseguono JavaScript, e Google ignora i #frammenti
  con cui la home apre le schede). Ogni pagina carica ../vc.js come gli approfondimenti, quindi il
  pulsante «Apri la scheda» apre la scheda interattiva sul posto; senza JavaScript porta alla home.
- citta/index.html: la classifica dei 108 capoluoghi, con un link a ogni pagina.
- sitemap.xml e llms.txt alla radice.

Testata, piè di pagina, scheda della città e numeri ?v= di vc.css e vc.js vengono copiati da
approfondimenti/index.html a ogni esecuzione: dopo aver cambiato il menu o alzato ?v=, basta
rilanciare lo script. I tassi si calcolano come in vc.js (denunce / popolazione dell'anno * 100.000).

    python3 scripts/build_seo.py
"""
import html
import json
import math
import re
import subprocess
import unicodedata
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from urllib.parse import urljoin

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://atlantedellasicurezza.it/"
IMG = SITE + "img/og-image.jpg"
IMG_ALT = "Atlante della Sicurezza: mappa dei 108 capoluoghi con una guglia per città, alta quanto le denunce per abitante."
REF = 2019  # anno di confronto, come REF in vc.js
TOURIST = ["Milano", "Firenze", "Bologna", "Rimini", "Venezia", "Roma", "Torino"]  # come in vc.js
MIN_N = 20  # sotto le 20 denunce una variazione percentuale non dice molto: non la si scrive

esc = html.escape


# ------------------------------------------------------------------ numeri all'italiana, come vc.js

def js_round(x):
    """Math.round di JavaScript: le metà salgono (2,5 → 3, −2,5 → −2)."""
    return math.floor(x + 0.5)


def fixed(x, places):
    """Come Intl.NumberFormat: le metà si arrotondano lontano da zero."""
    return Decimal(x).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def nf0(x):
    return f"{fixed(x, 0):,}".replace(",", ".")


def nf1(x):
    return f"{fixed(x, 1):,}".replace(",", "X").replace(".", ",").replace("X", ".")


def nf2(x):
    return f"{fixed(x, 2):,}".replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_rate(v):
    """Come fmtRate in vc.js: niente decimali sopra 100, uno sopra 10, due sotto."""
    if v is None:
        return "n.d."
    return nf0(v) if v >= 100 else nf1(v) if v >= 10 else nf2(v)


def fmt_pct(p):
    if p is None:
        return "–"
    v = js_round(p * 100)
    if v == 0:
        return "0%"
    return ("+" if v > 0 else "−") + nf0(abs(v)) + "%"


def vowel_num(n):
    return n in (1, 11) or str(n).startswith("8")


def del_pct(p):
    n = js_round(abs(p) * 100)
    return ("dell’" if vowel_num(n) else "del ") + nf0(n) + "%"


def moved(p, up, down, same):
    return same if js_round(p * 100) == 0 else f"{up if p > 0 else down} {del_pct(p)}"


def al_posto(rank):
    # 1° si legge «primo»: «al 1° posto»; 8° e 11° invece «all’8°», «all’11°»
    return ("all’" if rank == 11 or str(rank).startswith("8") else "al ") + f"{rank}°"


def a_city(name):
    return ("ad " if re.match(r"[Aa]", name) else "a ") + name


def slug(s):
    s = unicodedata.normalize("NFD", s)
    s = "".join(ch for ch in s if not ("̀" <= ch <= "ͯ")).lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def short_label(t):
    s = re.sub(r" \(.*\)$", "", t["label"])
    return s[0].lower() + s[1:]


def and_list(a):
    return ", ".join(a[:-1]) + " e " + a[-1] if len(a) > 1 else (a[0] if a else "")


# ------------------------------------------------------------------ dati

D = json.loads((ROOT / "data/vc.json").read_text(encoding="utf-8"))
Y = D["meta"]["years"]
L = len(Y) - 1
LAST = Y[L]
IB = Y.index(REF)
TYPES = D["types"]
ITALY = D["italy"]
CITIES = D["cities"]
BUILT = D["meta"]["built"]


def rate(c, t, i):
    n, p = c["n"][t][i], c["pop"][i]
    return None if n is None or not p else n / p * 1e5


def change(c, t, i0, i1=L):
    a, b = rate(c, t, i0), rate(c, t, i1)
    return None if a is None or b is None or a == 0 else b / a - 1


def rr_test(n1, p1, n0, p0):
    """Come rrTest in vc.js: rapporto tra due tassi di Poisson e z sul logaritmo, con lo stesso pavimento a 0,5."""
    if n1 is None or n0 is None or not p1 or not p0:
        return None
    a, b = max(n1, 0.5), max(n0, 0.5)
    rr = (a / p1) / (b / p0)
    return {"rr": rr, "z": math.log(rr) / math.sqrt(1 / a + 1 / b), "pct": (n1 / p1) / (n0 / p0) - 1 if n0 > 0 else None}


def city_sig(c, t, i0, i1=L):
    """Come sig in vc.js: "up" o "down", oppure "flat" quando il caso da solo può spiegare la differenza (|z| < 2).
    La scheda interattiva colora di grigio le stesse variazioni: pagina statica e scheda dicono la stessa cosa."""
    r = rr_test(c["n"][t][i1], c["pop"][i1], c["n"][t][i0], c["pop"][i0])
    if not r or r["pct"] is None:
        return None
    few = min(c["n"][t][i1], c["n"][t][i0]) < MIN_N  # come few() in vc.js: sotto i 20 casi la variazione dice poco
    return "flat" if abs(r["z"]) < 2 or few else "up" if r["pct"] > 0 else "down"


FLAT = "una differenza che può dipendere dal caso"


def first_year(c):
    return next(i for i in range(len(Y)) if rate(c, "TOT", i) is not None)


# classifica di tutti i delitti nell'ultimo anno, con i pari merito come in vc.js
RANKED = sorted((c for c in CITIES if rate(c, "TOT", L) is not None), key=lambda c: -rate(c, "TOT", L))
RANK = {}
for i, c in enumerate(RANKED):
    prev = RANKED[i - 1] if i else None
    RANK[c["id"]] = RANK[prev["id"]] if prev and rate(prev, "TOT", L) == rate(c, "TOT", L) else i + 1
N_CITIES = len(RANKED)
IT_TOT = ITALY["rate"]["TOT"]


def page_name(c):
    return slug(c["name"]) + ".html"


# ------------------------------------------------------------------ pezzi copiati dagli approfondimenti

SRC = (ROOT / "approfondimenti/index.html").read_text(encoding="utf-8")


def grab(pattern, flags=re.S):
    m = re.search(pattern, SRC, flags)
    if not m:
        raise SystemExit(f"approfondimenti/index.html: non trovo {pattern[:50]!r}")
    return m.group(0)


# dal 14 dicembre 2026 l'indice degli approfondimenti apre con un film, e la sua testata ha anche la classe on-film (la barra
# trasparente sopra il film): le città e il 404 non hanno film, e prendono la testata senza
ON_FILM = '<header class="masthead on-film">'
MASTHEAD = grab(r'<header class="masthead(?: on-film)?">.*?</header>').replace(ON_FILM, '<header class="masthead">')
if MASTHEAD.count('<a href="./" aria-current="page">') != 1:
    raise SystemExit("approfondimenti/index.html: la voce Approfondimenti del menu è cambiata")
MASTHEAD = MASTHEAD.replace('<a href="./" aria-current="page">', '<a href="../approfondimenti/">')
# le pagine delle città esistono solo in italiano: il tasto EN porta alla home inglese
MASTHEAD, n_lang = re.subn(r'(<a class="bar-lang" href=")[^"]*(")', r"\1../en/\2", MASTHEAD)
if n_lang != 1:
    raise SystemExit("approfondimenti/index.html: non trovo il tasto della lingua (bar-lang)")
FOOTER = grab(r'<footer class="colophon">.*?</footer>')
DIALOG = grab(r'<dialog class="cityd".*?</dialog>')
TIP = grab(r'<div class="tip"[^>]*></div>')
SCRIPTS = grab(r'(<script src="[^"]+"></script>\n?)+(?=</body>)').strip()
HEAD_LINKS = "\n".join(
    re.findall(r'^(?:<link rel="(?:icon|apple-touch-icon|manifest|preconnect)"[^>]*>|<meta name="theme-color"[^>]*>|'
               r'<link rel="stylesheet"[^>]*>)$', SRC, re.M)
)
if "vc.css" not in HEAD_LINKS or "vc.js" not in SCRIPTS:
    raise SystemExit("approfondimenti/index.html: non trovo vc.css o vc.js")
# Google Analytics 4 (proprietà «Atlante della Sicurezza»): il blocco che nelle pagine scritte a mano viene subito dopo
# <meta charset> va, uguale, in testa alle pagine generate: le città, la classifica e la pagina 404
GTAG = grab(r'<!-- Google tag \(gtag\.js\) -->\n<script async src="https://www\.googletagmanager\.com/gtag/js\?id=G-[A-Z0-9]+"></script>\n'
            r'<script>[^<]*</script>')

PERSON_REF = {"@type": "Person", "@id": SITE + "progetto/#autore", "name": "Jacopo Ottaviani", "url": "https://jacopoottaviani.com/"}
WEBSITE_REF = {"@type": "WebSite", "@id": SITE + "#website", "name": "Atlante della Sicurezza", "url": SITE}

# poche regole solo per queste pagine, così vc.css resta com'è
STYLE = """<style>
  .cp-body { display: grid; gap: 14px; max-width: var(--measure); }
  .cp-body p { margin: 0; }
  .cp-open { display: inline-flex; align-items: center; gap: 8px; margin-top: 22px; padding: 10px 16px; border-radius: 6px; background: var(--ink); color: var(--bg); font-weight: 700; text-decoration: none; }
  .cp-open:hover { text-decoration: underline; }
  .cp-facts { margin-top: 26px; }
  .cp-table .tablewrap { max-height: none; }
  .cp-table caption { text-align: left; padding: 10px 10px 6px; font-size: var(--step--1); color: var(--muted); caption-side: bottom; white-space: normal; }
  .cp-links { columns: 14rem; column-gap: 24px; padding: 0; margin: 0; list-style: none; }
  .cp-links li { padding: 3px 0; break-inside: avoid; }
</style>"""


def head(title, description, url, ld):
    ld_json = json.dumps({"@context": "https://schema.org", "@graph": ld}, ensure_ascii=False, indent=2)
    return f"""<!doctype html>
<html lang="it">
<head>
<meta charset="utf-8">
{GTAG}
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{url}">
<meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1">
<meta name="author" content="Jacopo Ottaviani">
{HEAD_LINKS}
<meta property="og:type" content="website">
<meta property="og:site_name" content="Atlante della Sicurezza">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{IMG}?v=4">
<meta property="og:image:type" content="image/jpeg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:locale" content="it_IT">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(description)}">
<meta name="twitter:image" content="{IMG}?v=4">
<meta property="og:image:alt" content="{esc(IMG_ALT)}">
<meta name="twitter:image:alt" content="{esc(IMG_ALT)}">
{STYLE}
<!-- Pagina generata da scripts/build_seo.py: modificare lo script, non questo file. -->
<script type="application/ld+json">
{ld_json}
</script>
</head>
<body>
<a class="skip" href="#app">Vai al contenuto</a>
{MASTHEAD}
"""


def tail():
    return f"""{FOOTER}

{DIALOG}

{TIP}
{SCRIPTS}
</body>
</html>
"""


def crumbs(*items):
    return {
        "@type": "BreadcrumbList",
        "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(items)],
    }


SOURCES = (
    "Fonte: ISTAT, delitti denunciati dalle forze di polizia all’autorità giudiziaria (dati del Ministero dell’Interno) "
    "e popolazione residente; elaborazione dell’Atlante della Sicurezza. "
    '<a href="../progetto/#metodo">Come leggere questi numeri</a>.'
)


# ------------------------------------------------------------------ una pagina per città

def presc_share(p, d, k=3):
    """Prescritti ogni 100 definiti negli ultimi k anni che hanno tutti e due i numeri (come prescShare in vc.js)."""
    sp = sd = n = 0
    for a, b in zip(reversed(p), reversed(d)):
        if n == k:
            break
        if a is not None and b:
            sp, sd, n = sp + a, sd + b, n + 1
    return 100 * sp / sd if sd else None


def court_section(c):
    """Il tribunale del capoluogo (data/giustizia.json), con i numeri del suo circondario: gli stessi della scheda."""
    G = load_json("giustizia.json")
    if not G or c["id"] not in G.get("capoluoghi", {}):
        return ""
    t, Yg, it = G["tribunali"][G["capoluoghi"][c["id"]]], G["meta"]["years"], G["italia"]
    Lg, last, i19 = len(Yg) - 1, G["meta"]["last"], Yg.index(2019)
    d = next(x for x in G["distretti"] if x["id"] == t["dist"])
    fs = [t["flussi"][k] for k in ("mono", "coll", "assise") if t["flussi"].get(k)]
    pend = lambda f, i: sum(x["p"][i] for x in f)  # noqa: E731
    fi = [it["flussi"][k] for k in ("mono", "coll", "assise")]
    same = slug(t["name"]) == slug(c["name"])
    who = f"Il tribunale di {esc(t['name'])}" if same else f"{esc(c['name'])} è nel circondario del tribunale di {esc(t['name'])}, che"
    paras = [f"{who} giudica i reati di {nf0(t['comuni'])} {'comune' if t['comuni'] == 1 else 'comuni'} con {nf0(t['pop'])} residenti; in appello si va alla Corte d’appello di {esc(d['name'])}. "
             "Sono i numeri del tribunale, non del solo comune: procedimenti con un indagato noto, per tutti i reati insieme. "
             "Durate e processi aperti contano processi, non condanne: un processo chiuso può finire con una condanna, un’assoluzione o una prescrizione."]
    dm, di = t["durata"]["mono"][Lg], it["durata"]["mono"][Lg]
    if dm is not None:
        paras.append(f"I processi di primo grado chiusi nel {last} davanti al giudice monocratico sono durati in media {nf0(dm)} giorni (in Italia {nf0(di)}). "
                     f"A fine {last} ne restavano aperti {nf0(pend(fs, Lg))}, {fmt_pct(pend(fs, Lg) / pend(fs, i19) - 1)} rispetto al 2019 (in Italia {fmt_pct(pend(fi, Lg) / pend(fi, i19) - 1)}).")
    pr, pri = presc_share(t["presc"]["trib"], t["presc"]["trib_def"]), presc_share(it["presc"]["trib"], it["presc"]["def"]["trib"])
    if pr is not None:
        paras.append(f"Tra il {Yg[-3]} e il {last} si sono prescritti {nf1(pr)} processi ogni 100 chiusi in tribunale (in Italia {nf1(pri)}).")
    ge, gi = t.get("gip_esiti"), it.get("gip_esiti")
    if ge and ge["arch"][Lg] is not None:
        parts = lambda X: [X[k][Lg] for k in ("arch", "decreti", "riti", "giudizio")]  # noqa: E731
        pc = lambda X: [js_round(100 * v / sum(parts(X))) for v in parts(X)]  # noqa: E731
        a, b = pc(ge), pc(gi)
        cov = 100 * sum(parts(ge)) / t["flussi"]["gip"]["d"][Lg]
        # su 100 nuovi processi di primo grado in Italia, quanti arrivano con un rinvio a giudizio del GUP (come la scheda)
        gup = js_round(100 * gi["giudizio"][Lg] / sum(it["flussi"][k]["s"][Lg] for k in ("mono", "coll", "assise")))
        dec = ge["decreti"][Lg]
        paras.append(f"Davanti al GIP e al GUP, su 100 procedimenti chiusi nel {last} in uno dei quattro modi principali: "
                     f"{a[0]} archiviati, {a[1]} con un decreto penale di condanna, {a[2]} con un rito alternativo, {a[3]} rinviati a giudizio "
                     f"(in Italia {b[0]}, {b[1]}, {b[2]} e {b[3]}). Sono le modalità principali che il Ministero conta, e coprono il {js_round(cov)}% dei procedimenti chiusi dal GIP e dal GUP del tribunale. "
                     "Le archiviazioni sono la quota più grande perché ogni archiviazione passa dal GIP, mentre la maggior parte dei processi no: "
                     f"in Italia, su 100 nuovi processi di primo grado nel {last}, solo {gup} sono arrivati con un rinvio a giudizio del GUP. "
                     "Gli altri ci arrivano per altre strade, soprattutto con la citazione diretta del pubblico ministero, che per molti reati, quelli puniti con pene più basse, porta l’imputato a processo senza udienza preliminare. "
                     "Questi numeri quindi non dicono quanti procedimenti finiscono archiviati e quanti a processo.")
        paras.append("Il decreto penale di condanna è una condanna a una pena pecuniaria decisa senza processo, diventata esecutiva perché nessuno si è opposto. "
                     "Tra i riti alternativi ci sono i patteggiamenti, che valgono come una condanna, e i giudizi abbreviati, che possono finire anche con un’assoluzione: il Ministero non li separa. "
                     "L’archiviazione chiude il procedimento senza processo e non dice che la persona sia colpevole. "
                     "Come finiscono i processi dopo il rinvio a giudizio, con una condanna o un’assoluzione, il Ministero non lo pubblica tribunale per tribunale.")
        # decreti penali quasi assenti in un anno: non registrati, più che un tribunale che non ne emette (come la scheda)
        few = "" if dec > 5 else (f" Al tribunale di {esc(t['name'])} nel {last} "
                                  + ("non ne risulta nessuno" if dec == 0 else "ne risulta uno solo" if dec == 1 else f"ne risultano solo {dec}")
                                  + ": probabilmente non sono stati registrati tutti.")
        paras.append("Il Ministero conta solo gli uffici che rispondono alla rilevazione, e i numeri di un tribunale in un singolo anno possono essere incompleti o saltare da un anno all’altro. "
                     "Succede soprattutto con i decreti penali: in diversi tribunali quelli registrati cambiano molto di anno in anno, e in qualche anno sono quasi zero. "
                     "Se ne mancano, la quota di archiviazioni risulta più alta di qualche punto." + few)
    paras.append('Fonte: Ministero della Giustizia, Direzione generale di statistica. <a href="../approfondimenti/processi.html#tribunali">Tutti i 140 tribunali, e che cosa succede dopo una denuncia</a>.')
    return f"""
  <section class="block" aria-labelledby="cp-court">
    <div class="wrap">
      <header>
        <div class="kicker">Dopo la denuncia</div>
        <h2 id="cp-court">Il tribunale di {esc(t['name'])}: processi, non condanne</h2>
      </header>
      <div class="cp-body note">
        {''.join(f'<p>{x}</p>' for x in paras)}
      </div>
    </div>
  </section>"""


def city_page(c):
    name, cid = c["name"], c["id"]
    url = SITE + "citta/" + page_name(c)
    n_last, r_last, rank = c["n"]["TOT"][L], rate(c, "TOT", L), RANK[cid]
    i0 = first_year(c)
    ch_ref, ch_first = change(c, "TOT", IB), change(c, "TOT", i0)
    it_ref, it_first = IT_TOT[L] / IT_TOT[IB] - 1, IT_TOT[L] / IT_TOT[i0] - 1
    where = a_city(name)

    # cosa sale e cosa scende dal 2019, solo dove le denunce bastano per una percentuale
    moves = []
    for t in TYPES:
        if t["id"] == "TOT":
            continue
        a, b = c["n"][t["id"]][IB], c["n"][t["id"]][L]
        p = change(c, t["id"], IB)
        if p is not None and a is not None and b is not None and min(a, b) >= MIN_N and city_sig(c, t["id"], IB) in ("up", "down"):
            moves.append((t, p))
    ups = sorted((m for m in moves if m[1] > 0.03), key=lambda m: -m[1])[:3]
    downs = sorted((m for m in moves if m[1] < -0.03), key=lambda m: m[1])[:3]
    lst = lambda ms: and_list([f"{short_label(t)} ({fmt_pct(p)})" for t, p in ms])

    perc = (c.get("perc") or {}).get(str(LAST))
    it_perc = ITALY.get("perc", {}).get(str(LAST))

    lead = (
        f"Nel {LAST} {where} le forze di polizia hanno denunciato all’autorità giudiziaria {nf0(n_last)} delitti: "
        f"{nf0(r_last)} ogni 100.000 abitanti, contro {nf0(IT_TOT[L])} in Italia. "
        f"Tra i {N_CITIES} comuni capoluogo, {name} è {al_posto(rank)} posto per delitti denunciati in rapporto agli abitanti."
    )
    paras = [
        f"Rispetto al {REF}, l’ultimo anno prima del Covid, il tasso è {moved(ch_ref, 'salito', 'sceso', 'rimasto uguale')} "
        f"(in Italia {fmt_pct(it_ref)}); rispetto al {Y[i0]} è {moved(ch_first, 'salito', 'sceso', 'rimasto uguale')} "
        f"(in Italia {fmt_pct(it_first)})."
        + (f" Quella dal {REF} è {FLAT}." if city_sig(c, "TOT", IB) == "flat" else "")
    ]
    # le note di vc.json (meta.note), come nella scheda: dati ISTAT lasciati vuoti, confini cambiati
    note = (D["meta"].get("note") or {}).get(cid)
    if note:
        paras.insert(0, esc(note["it"]))
    if ups or downs:
        s = f"Dal {REF} al {LAST} "
        if ups:
            s += f"sono cresciute soprattutto le denunce per {esc(lst(ups))}"
        if downs:
            s += ("; sono calate quelle per " if ups else "sono calate soprattutto le denunce per ") + esc(lst(downs))
        paras.append(s + ". Le variazioni sono calcolate sui delitti per abitante.")
    if perc is not None:
        paras.append(
            f"Nel {LAST} il {nf1(perc)}% delle famiglie di {name} sente a rischio di criminalità la zona in cui vive"
            + (f" (in Italia il {nf1(it_perc)}%)" if it_perc is not None else "")
            + ", secondo l’indagine ISTAT Aspetti della vita quotidiana."
        )
    paras.append(
        "Sono denunce, non tutti i reati commessi: molti reati non vengono mai denunciati, e quanto si denuncia cambia "
        "da reato a reato e da luogo a luogo. Il tasso è calcolato sui residenti"
        + (
            f": {where} ogni giorno arrivano pendolari, studenti e turisti, e i reati che subiscono, o commettono, si contano qui, mentre loro tra i residenti non ci sono."
            if name in TOURIST else
            ": dove arrivano ogni giorno pendolari, studenti e turisti, i reati che subiscono o commettono si contano lì, ma loro tra i residenti non ci sono, e il tasso sale."
        )
    )

    facts = [
        (nf0(r_last), f"delitti denunciati ogni 100.000 abitanti nel {LAST} · Italia {nf0(IT_TOT[L])}"),
        (f"{rank}° su {N_CITIES}", f"tra i comuni capoluogo, per delitti denunciati in rapporto agli abitanti nel {LAST}"),
        (fmt_pct(ch_ref), f"variazione del tasso dal {REF} al {LAST}"
         + (" · può dipendere dal caso" if city_sig(c, "TOT", IB) == "flat" else "")
         + f" · Italia {fmt_pct(it_ref)}"),
    ]
    if perc is not None:
        facts.append((f"{nf1(perc)}%", f"famiglie che sentono a rischio di criminalità la propria zona nel {LAST}"))

    # reato per reato
    rows = []
    for t in TYPES:
        tid = t["id"]
        n, r = c["n"][tid][L], rate(c, tid, L)
        a = c["n"][tid][IB]
        p = change(c, tid, IB) if a is not None and n is not None and min(a, n) >= MIN_N else None
        ns = p is not None and city_sig(c, tid, IB) == "flat"
        label = f"<strong>{esc(t['label'])}</strong>" if tid == "TOT" else esc(t["label"])
        rows.append(
            f"<tr><td>{label}</td><td class=\"num\">{nf0(n) if n is not None else 'n.d.'}</td>"
            f"<td class=\"num\">{fmt_rate(r)}</td>"
            f"<td class=\"num\">{fmt_rate(ITALY['rate'][tid][L])}</td>"
            + (f"<td class=\"num ns\" title=\"{FLAT}\">{fmt_pct(p)}</td></tr>" if ns else f"<td class=\"num\">{fmt_pct(p)}</td></tr>")
        )
    # anno per anno
    years = []
    for i, y in enumerate(Y):
        if i < i0:
            continue
        n, r = c["n"]["TOT"][i], rate(c, "TOT", i)
        years.append(
            f"<tr><td>{y}</td><td class=\"num\">{nf0(n) if n is not None else 'n.d.'}</td>"
            f"<td class=\"num\">{nf0(r) if r is not None else 'n.d.'}</td><td class=\"num\">{nf0(IT_TOT[i])}</td></tr>"
        )

    same_region = sorted((x for x in CITIES if x["region"] == c["region"] and x["id"] != cid), key=lambda x: x["name"])

    title = f"Reati denunciati {where}, {Y[i0]}–{LAST} · Atlante della Sicurezza"
    description = (
        f"{name}, {LAST}: {nf0(r_last)} delitti denunciati ogni 100.000 residenti (Italia {nf0(IT_TOT[L])}), "
        f"{rank}° su {N_CITIES} capoluoghi per tasso. Misura le denunce, non il rischio: pesano pendolari e turisti. Dati ISTAT dal {Y[i0]}."
    )
    ld = [
        {
            "@type": "WebPage",
            "@id": url + "#pagina",
            "url": url,
            "name": title,
            "description": description,
            "inLanguage": "it",
            "isPartOf": WEBSITE_REF,
            "author": PERSON_REF,
            "dateModified": BUILT,
            "isBasedOn": {"@id": SITE + "#dati"},
            "about": {
                "@type": "City",
                "name": name,
                "containedInPlace": {"@type": "AdministrativeArea", "name": c["region"]},
                "geo": {"@type": "GeoCoordinates", "latitude": c["lat"], "longitude": c["lon"]},
            },
        },
        crumbs(("Atlante della Sicurezza", SITE), ("Le città", SITE + "citta/"), (name, url)),
    ]

    region_links = ""
    if same_region:
        region_links = f"""
  <section class="block" aria-labelledby="cp-region">
    <div class="wrap">
      <header>
        <div class="kicker">{esc(c['region'])}</div>
        <h2 id="cp-region">Gli altri capoluoghi della regione</h2>
      </header>
      <ul class="cp-links">
        {''.join(f'<li><a href="{page_name(x)}">{esc(x["name"])}</a> · {nf0(rate(x, "TOT", L))} ogni 100.000 ab.</li>' for x in same_region)}
      </ul>
      <p class="small"><a href="./">Tutti i {N_CITIES} capoluoghi, in classifica</a></p>
    </div>
  </section>"""
    else:
        region_links = f"""
  <section class="block" aria-label="Le altre città">
    <div class="wrap"><p class="small"><a href="./">Tutti i {N_CITIES} capoluoghi, in classifica</a></p></div>
  </section>"""

    body = f"""
<main id="app">
  <section class="dd-head" aria-labelledby="cp-title">
    <div class="wrap">
      <p class="dd-crumb"><a href="../">Atlante della Sicurezza</a> · <a href="./">Le città</a> · {esc(c['region'])}</p>
      <h1 id="cp-title">Reati denunciati {esc(where)}, dal {Y[i0]} al {LAST}</h1>
      <p class="dek">{esc(lead)}</p>
      <a class="cp-open" href="../#{slug(name)}" data-city="{cid}">Apri la scheda interattiva di {esc(name)} <span aria-hidden="true">→</span></a>
      <div class="facts cp-facts">
        {''.join(f'<div class="fact"><div class="fv">{esc(v)}</div><div class="fl">{esc(l)}</div></div>' for v, l in facts)}
      </div>
    </div>
  </section>

  <section class="block" aria-labelledby="cp-trend">
    <div class="wrap">
      <header>
        <div class="kicker">In breve</div>
        <h2 id="cp-trend">Com’è andata {esc(where)}</h2>
      </header>
      <div class="cp-body note">
        {''.join(f'<p>{p}</p>' for p in paras)}
      </div>
    </div>
  </section>

  <section class="block cp-table" aria-labelledby="cp-types">
    <div class="wrap">
      <header>
        <div class="kicker">Reato per reato</div>
        <h2 id="cp-types">I delitti denunciati {esc(where)} nel {LAST}</h2>
      </header>
      <div class="tablewrap">
        <table>
          <caption>Tassi ogni 100.000 abitanti. La variazione è quella del tasso dal {REF} al {LAST}, indicata solo con almeno {MIN_N} denunce in entrambi gli anni; in grigio quando può dipendere dal caso. n.d.: dato non disponibile. {SOURCES}</caption>
          <thead><tr><th scope="col">Reato</th><th scope="col" class="num">Denunce {LAST}</th><th scope="col" class="num">Ogni 100.000 ab.</th><th scope="col" class="num">Italia</th><th scope="col" class="num">Dal {REF}</th></tr></thead>
          <tbody>
            {''.join(rows)}
          </tbody>
        </table>
      </div>
    </div>
  </section>

  <section class="block cp-table" aria-labelledby="cp-years">
    <div class="wrap">
      <header>
        <div class="kicker">Anno per anno</div>
        <h2 id="cp-years">Tutti i delitti denunciati {esc(where)}, dal {Y[i0]} al {LAST}</h2>
      </header>
      <div class="tablewrap">
        <table>
          <caption>Delitti denunciati e tasso ogni 100.000 abitanti, accanto al tasso nazionale. {SOURCES}</caption>
          <thead><tr><th scope="col">Anno</th><th scope="col" class="num">Denunce</th><th scope="col" class="num">Ogni 100.000 ab.</th><th scope="col" class="num">Italia</th></tr></thead>
          <tbody>
            {''.join(years)}
          </tbody>
        </table>
      </div>
    </div>
  </section>
{court_section(c)}
{region_links}
</main>

"""
    return head(title, description, url, ld) + body + tail()


# ------------------------------------------------------------------ la classifica

def hub_page():
    url = SITE + "citta/"
    top = RANKED[:3]
    title = f"Classifica dei reati denunciati nei {N_CITIES} capoluoghi italiani, {LAST} · Atlante della Sicurezza"
    description = (
        f"Delitti denunciati ogni 100.000 residenti nei {N_CITIES} capoluoghi, {LAST}: "
        + ", ".join(f"{c['name']} {nf0(rate(c, 'TOT', L))}" for c in top)
        + f" (Italia {nf0(IT_TOT[L])}). Misura le denunce, non il rischio: pesano pendolari e turisti."
    )
    rows = "".join(
        f"<tr><td class=\"num\">{RANK[c['id']]}</td><td><a href=\"{page_name(c)}\">{esc(c['name'])}</a></td><td>{esc(c['region'])}</td>"
        f"<td class=\"num\">{nf0(c['n']['TOT'][L])}</td><td class=\"num\">{nf0(rate(c, 'TOT', L))}</td>"
        + (f"<td class=\"num ns\" title=\"{FLAT}\">" if city_sig(c, "TOT", IB) == "flat" else "<td class=\"num\">")
        + f"{fmt_pct(change(c, 'TOT', IB))}</td></tr>"
        for c in RANKED
    )
    ld = [
        {
            "@type": "CollectionPage",
            "@id": url + "#pagina",
            "url": url,
            "name": title,
            "description": description,
            "inLanguage": "it",
            "isPartOf": WEBSITE_REF,
            "author": PERSON_REF,
            "dateModified": BUILT,
            "mainEntity": {
                "@type": "ItemList",
                "name": f"Comuni capoluogo per delitti denunciati ogni 100.000 abitanti, {LAST}",
                "numberOfItems": N_CITIES,
                "itemListOrder": "https://schema.org/ItemListOrderDescending",
                "itemListElement": [
                    {"@type": "ListItem", "position": i + 1, "name": c["name"], "url": SITE + "citta/" + page_name(c)}
                    for i, c in enumerate(RANKED)
                ],
            },
        },
        crumbs(("Atlante della Sicurezza", SITE), ("Le città", url)),
    ]
    body = f"""
<main id="app">
  <section class="dd-head" aria-labelledby="cp-title">
    <div class="wrap">
      <p class="dd-crumb"><a href="../">Atlante della Sicurezza</a> · Le città</p>
      <h1 id="cp-title">I reati denunciati nei {N_CITIES} capoluoghi, città per città</h1>
      <p class="dek">Nel {LAST} in Italia sono stati denunciati {nf0(ITALY['n']['TOT'][L])} delitti, {nf0(IT_TOT[L])} ogni 100.000 abitanti. Qui sotto i {N_CITIES} comuni capoluogo in ordine di delitti denunciati per abitante: ogni nome apre la pagina della città, reato per reato e anno per anno dal {Y[0]}.</p>
    </div>
  </section>

  <section class="block cp-table" aria-labelledby="cp-rank">
    <div class="wrap">
      <header>
        <div class="kicker">Classifica {LAST}</div>
        <h2 id="cp-rank">Dove si denuncia di più, e dove di meno</h2>
        <p class="dek">Il tasso dice quanto si denuncia in una città, non quanto rischia chi ci abita: nelle città con molti pendolari e turisti i reati si contano lì, ma chi li subisce non è tra i residenti.</p>
      </header>
      <div class="tablewrap">
        <table>
          <caption>Delitti denunciati nel {LAST} e tasso ogni 100.000 abitanti; la variazione è quella del tasso dal {REF}, in grigio quando può dipendere dal caso. {SOURCES}</caption>
          <thead><tr><th scope="col" class="num">Pos.</th><th scope="col">Città</th><th scope="col">Regione</th><th scope="col" class="num">Denunce {LAST}</th><th scope="col" class="num">Ogni 100.000 ab.</th><th scope="col" class="num">Dal {REF}</th></tr></thead>
          <tbody>
            {rows}
          </tbody>
        </table>
      </div>
    </div>
  </section>
</main>

"""
    return head(title, description, url, ld) + body + tail()


# ------------------------------------------------------------------ gli approfondimenti

def deep_pages():
    """Gli approfondimenti linkati da approfondimenti/index.html, nel suo ordine, con titolo e descrizione
    presi dalla pagina: uno nuovo entra in sitemap e llms.txt quando compare nell'indice."""
    out = []
    for name in dict.fromkeys(re.findall(r'href="([a-z0-9-]+\.html)"', SRC)):
        f = ROOT / "approfondimenti" / name
        if not f.exists():
            continue
        s = f.read_text(encoding="utf-8")
        title = re.search(r"<title>(.*?)</title>", s).group(1).replace(" · Atlante della Sicurezza", "")
        desc = re.search(r'<meta name="description" content="([^"]*)"', s).group(1)
        out.append(("approfondimenti/" + name, html.unescape(title), html.unescape(desc)))
    return out


# ------------------------------------------------------------------ sitemap.xml

# il pulsante di WhatsApp (<a class="wa">) c'è stato dal 22 ottobre al 6 novembre 2026 e le pagine non l'hanno più, ma
# lastmod confronta ogni commit col precedente: finché la storia di git lo contiene, il pattern deve restare qui,
# altrimenti il commit che lo ha tolto conterebbe come modifica di contenuto e daterebbe tutte le pagine a oggi.
# L'ultima alternativa è la riga che il 24 ottobre 2026, per un paio di versioni da 054427f, stava in testa a ogni pagina
# per disegnare il logo una volta per visita: le pagine non l'hanno più, ma la storia di git sì.
# Non conta nemmeno il blocco di Google Analytics in testa, arrivato l'8 novembre 2026 in tutte le pagine insieme.
# Né la fila di pulsanti con tutti gli approfondimenti sotto il titolo di ognuno (<nav class="dd-nav">), dal 18 ottobre 2026:
# a dicembre 2026 è stata tolta perché ripeteva «Gli altri approfondimenti» in fondo alla pagina, e come per WhatsApp
# il pattern resta finché la storia di git la contiene, così togliere un menu non data gli approfondimenti a oggi.
# Né quella griglia «Gli altri approfondimenti» in fondo (<section class="block dd-more">): ogni approfondimento nuovo ci
# aggiunge la sua scheda in tutti gli altri, che non per questo sono aggiornati. Fino al 3 dicembre 2026 contava, e la
# scheda di «Bombe a Roma» aveva datato al 29 novembre gli altri nove (prima ancora, il 24 ottobre, quelle di «Processi»
# e «Fuori dal carcere»). Né la riga «Ne hanno parlato» che stava sotto il metodo di «Bombe a Roma» (<p class="bb-press">):
# il 3 dicembre 2026 è passata nel piè di pagina di tutto il sito, e toglierla dalla pagina non la aggiorna.
# La testata conta di meno anche dove si apre su un film (masthead on-film: home, Approfondimenti, Europa): fino al 21
# dicembre 2026 lì non contava solo la testata senza film, e la voce «Reato per reato» datava quelle pagine a quel giorno
CHROME = re.compile(r'<header class="masthead(?: on-film)?">.*?</header>|<footer class="colophon">.*?</footer>|\s*<a class="wa".*?</a>|'
                    r'\s*<script>[^<]*logo-draw[^<]*</script>|'
                    r'\s*<!-- Google tag \(gtag\.js\) -->\s*<script async src="https://www\.googletagmanager\.com/gtag/js[^"]*"></script>'
                    r'\s*<script>[^<]*</script>|'
                    r'\s*<nav class="dd-nav".*?</nav>|\s*<section class="block dd-more".*?</section>|\s*<p class="bb-press">.*?</p>', re.S)
# Le date che questo script scrive da sé con lastmod, la firma degli approfondimenti («Aggiornato il …», «Updated …») e il
# dateModified dei dati strutturati, non sono contenuto: se contassero, il commit che le cambia daterebbe la pagina al
# giorno di quel commit, e al giro dopo la firma andrebbe avanti fino a quel giorno
DERIVED = re.compile(r'(?:Aggiornato (?:il |l’)|Updated )<time class="dd-date" datetime="[^"]*">[^<]*</time>|'
                     r'"dateModified": "\d{4}-\d{2}-\d{2}"')
# La fascia «Metodo e fonti» in fondo agli approfondimenti: dal 10 dicembre 2026 si apre tutta con un «+» (<details class="dd-notes">,
# con l'etichetta e il titolo nel <summary>), mentre prima solo il metodo stava in un <details class="dd-method">. Le parole sono
# le stesse, nello stesso ordine: dentro quella sezione i tag che la impaginano (header, details, summary, h2, h3, l'etichetta)
# non contano, come i <div>, così chiuderla non data a quel giorno tutti gli approfondimenti
NOTES_SEC = re.compile(r'<section class="block" id="note".*?</section>', re.S)
NOTES_TAGS = re.compile(r'<span class="kicker">([^<]*)</span>|</?(?:header|details|summary|h2|h3)\b[^>]*>')


def lastmod(rel):
    """Data dell'ultimo commit che ha cambiato il contenuto del file; oggi se il file è nuovo o modificato e non ancora
    salvato. Non contano i ?v= di vc.css e vc.js, la testata, il piè di pagina, il pulsante di WhatsApp, la vecchia riga
    del logo, il blocco di Google Analytics in testa, la vecchia fila di pulsanti degli approfondimenti e la vecchia
    riga «Ne hanno parlato» di «Bombe a Roma», ora nel piè di pagina: cambiano tutte
    le pagine insieme, e un logo in più tra le fonti
    non vuol dire che un approfondimento sia stato aggiornato. Non contano nemmeno i <div> e gli a capo, né i tag che impaginano la fascia «Metodo e fonti» (NOTES_TAGS): sono
    l'impaginazione, e una nota spostata in un'altra colonna, con le stesse parole nello stesso ordine, non è un
    aggiornamento. Tutto il resto conta, testo e attributi (un placeholder, una didascalia, un alt). Il 6 novembre 2026,
    con questa regola, le date di tutte le 133 pagine nella storia di git restavano quelle di prima. Non contano neanche
    la griglia «Gli altri approfondimenti» in fondo agli approfondimenti e le date che lo script scrive da sé (DERIVED):
    il 3 dicembre 2026 questo ha riportato 18 approfondimenti, nove per lingua, dal 29 novembre alla data del loro ultimo
    cambio vero, tra il 21 ottobre e il 6 novembre; nessun'altra delle 136 pagine si è mossa."""
    git = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout  # noqa: E731
    notes = lambda t: NOTES_SEC.sub(lambda m: NOTES_TAGS.sub(lambda k: f" {k.group(1) or ''} ", m.group(0)), t)  # noqa: E731
    body = lambda t: re.sub(r"\s+", " ", re.sub(r"</?div\b[^>]*>", " ", notes(CHROME.sub("", DERIVED.sub("", re.sub(r"\?v=\d+", "", t)))))).strip()  # noqa: E731
    try:
        if git("status", "--porcelain", "--", rel).strip() and \
                body(git("show", f"HEAD:{rel}")) != body((ROOT / rel).read_text(encoding="utf-8")):
            return date.today().isoformat()
        # tutta la storia del file, non una finestra fissa (prima 20 commit, poi 60): finita la finestra, la data diventava
        # quella del commit più vecchio della finestra, e ogni ?v= è un commit in tutte le pagine; il 3 dicembre 2026
        # l'ultimo cambio vero di Carceri era già 34 commit indietro. Il ciclo si ferma al primo cambio vero, quindi la
        # storia intera costa qualcosa solo per le pagine ferme da tempo
        log = [ln.split() for ln in git("log", "--format=%H %cs", "--", rel).splitlines() if ln.strip()]
    except OSError:
        return date.today().isoformat()
    # un file nuovo o appena aggiunto: git show del commit precedente non trova nulla, e conta come cambiato
    for h, day in log:
        if body(git("show", f"{h}:{rel}")) != body(git("show", f"{h}^:{rel}")):
            return day
    return log[-1][1] if log else date.today().isoformat()


def reati_pages():
    """«Reato per reato» (reati/, scripts/make_reati_pages.py): l'indice e le schede pronte, (indirizzo, file)."""
    idx = json.loads((ROOT / "data/reati/index.json").read_text(encoding="utf-8"))
    ids = [r["id"] for r in idx["reati"] if r["id"] and not r["dentro"]]
    return [("reati/", "reati/index.html")] + [(f"reati/{i}.html", f"reati/{i}.html") for i in dict.fromkeys(ids)]


def en_pages():
    """Le pagine in inglese (en/), con la gemella italiana: (indirizzo inglese, file, indirizzo italiano)."""
    out = []
    for loc, f in [("", "index.html"), ("approfondimenti/", "approfondimenti/index.html")] + [(f, f) for f, _, _ in deep_pages()] + [
        ("europa/", "europa/index.html"),
    ] + reati_pages() + [("progetto/", "progetto/index.html")]:
        if (ROOT / "en" / f).exists():
            out.append(("en/" + loc, "en/" + f, loc))
    return out


def sitemap():
    pages = [
        ("", "index.html", "1.0"),
        ("citta/", "citta/index.html", "0.9"),
        ("approfondimenti/", "approfondimenti/index.html", "0.7"),
    ] + [(f, f, "0.7") for f, _, _ in deep_pages()] + [
        ("europa/", "europa/index.html", "0.7"),
    ] + [(loc, f, "0.7") for loc, f in reati_pages()] + [
        ("progetto/", "progetto/index.html", "0.5"),
    ] + [("citta/" + page_name(c), "citta/" + page_name(c), "0.6") for c in sorted(CITIES, key=lambda c: c["name"])]
    # le pagine che esistono in due lingue portano entrambe le versioni (hreflang), come nelle loro <head>
    twin = {}
    for en_loc, en_f, it_loc in en_pages():
        twin[it_loc] = twin[en_loc] = (it_loc, en_loc)
    prio = {loc: p for loc, _, p in pages}
    pages += [(en_loc, en_f, prio.get(it_loc, "0.5")) for en_loc, en_f, it_loc in en_pages()]

    def alt(loc):
        if loc not in twin:
            return ""
        it, en = twin[loc]
        return (f'    <xhtml:link rel="alternate" hreflang="it" href="{SITE}{it}"/>\n'
                f'    <xhtml:link rel="alternate" hreflang="en" href="{SITE}{en}"/>\n'
                f'    <xhtml:link rel="alternate" hreflang="x-default" href="{SITE}{it}"/>\n')

    urls = "".join(
        f"  <url>\n    <loc>{SITE}{loc}</loc>\n{alt(loc)}    <lastmod>{lastmod(f)}</lastmod>\n    <priority>{p}</priority>\n  </url>\n"
        for loc, f, p in pages
    )
    return (f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            f'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n{urls}</urlset>\n')


# ------------------------------------------------------------------ llms.txt

def nat_change(tid, i0, i1=L):
    """Variazione nazionale dai conteggi e dalla popolazione, come natCh in vc.js: i tassi di vc.json sono
    arrotondati a un decimale e per i reati rari (omicidi, usura) il rapporto tra tassi arrotondati la falsa."""
    n, nt, rt = ITALY["n"].get(tid), ITALY["n"]["TOT"], ITALY["rate"]["TOT"]
    if n and n[i0] and n[i1] is not None and nt[i0] and nt[i1] and rt[i0] and rt[i1]:
        return (n[i1] / n[i0]) / ((nt[i1] / rt[i1]) / (nt[i0] / rt[i0])) - 1
    a, b = ITALY["rate"][tid][i0], ITALY["rate"][tid][i1]
    return b / a - 1 if a and b is not None else None


def it_pop(i):
    n, rt = ITALY["n"]["TOT"][i], ITALY["rate"]["TOT"][i]
    return n / rt * 1e5 if n and rt else None


def nat_sig(tid, i0, i1=L):
    """Come natSig in vc.js: aumento o calo solo oltre il 3% e con |z| ≥ 2 sui conteggi nazionali."""
    ch, n = nat_change(tid, i0, i1), ITALY["n"].get(tid)
    r = rr_test(n[i1], it_pop(i1), n[i0], it_pop(i0)) if n else None
    if ch is None:
        return None
    if abs(ch) <= 0.03 or (r and abs(r["z"]) < 2):
        return "flat"
    return "up" if ch > 0 else "down"


def llms():
    ups_downs = []
    for t in TYPES:
        if t["id"] == "TOT":
            continue
        ch = nat_change(t["id"], IB)
        if ch is not None:
            ups_downs.append((t, ch, nat_sig(t["id"], IB)))
    ups = [(t, p) for t, p, s in sorted((d for d in ups_downs if d[2] == "up"), key=lambda d: -d[1])[:3]]
    downs = [(t, p) for t, p, s in sorted((d for d in ups_downs if d[2] == "down"), key=lambda d: d[1])[:3]]
    lst = lambda ms: and_list([f"{short_label(t)} ({fmt_pct(p)})" for t, p in ms])
    top, bottom = RANKED[:3], RANKED[-3:][::-1]
    facts = [
        f"- Nel {LAST} in Italia sono stati denunciati {nf0(ITALY['n']['TOT'][L])} delitti, {nf0(IT_TOT[L])} ogni 100.000 abitanti: "
        f"{fmt_pct(IT_TOT[L] / IT_TOT[0] - 1)} rispetto al {Y[0]} ({nf0(IT_TOT[0])}), {fmt_pct(IT_TOT[L] / IT_TOT[IB] - 1)} rispetto al {REF} ({nf0(IT_TOT[IB])}).",
        f"- I capoluoghi con più delitti denunciati per abitante nel {LAST}: "
        + ", ".join(f"{c['name']} ({nf0(rate(c, 'TOT', L))} ogni 100.000)" for c in top)
        + ". Con meno: " + ", ".join(f"{c['name']} ({nf0(rate(c, 'TOT', L))})" for c in bottom) + ".",
        f"- Dal {REF} al {LAST}, in Italia, sono cresciute soprattutto le denunce per {lst(ups)}; sono calate quelle per {lst(downs)}.",
    ]
    # un fatto per approfondimento, con la sua cautela (gli stessi delle sintesi <noscript> delle pagine)
    facts += [f"- {it}" for it, _ in deep_facts().values()]

    deep = "\n".join(f"- [{t}]({SITE}{f}): {d}" for f, t, d in deep_pages())
    eu_page = (ROOT / "europa/index.html").read_text(encoding="utf-8")
    europa_desc = html.unescape(re.search(r'<meta name="description" content="([^"]*)"', eu_page).group(1))
    # «Reato per reato»: titolo e descrizione presi da ogni pagina, come per l'edizione inglese
    reati = []
    for loc, f in reati_pages():
        rs = (ROOT / f).read_text(encoding="utf-8")
        title = re.search(r"<title>(.*?)</title>", rs).group(1).replace(" · Atlante della Sicurezza", "")
        desc = re.search(r'<meta name="description" content="([^"]*)"', rs).group(1)
        reati.append(f"{'' if loc == 'reati/' else '  '}- [{html.unescape(title)}]({SITE}{loc}): {html.unescape(desc)}")
    reati = "\n".join(reati)
    # l'edizione inglese: titolo e descrizione presi da ogni pagina in en/
    en = []
    for loc, f, _ in en_pages():
        s = (ROOT / f).read_text(encoding="utf-8")
        title = re.search(r"<title>(.*?)</title>", s).group(1).replace(" · Atlante della Sicurezza", "")
        desc = re.search(r'<meta name="description" content="([^"]*)"', s).group(1)
        en.append(f"- [{html.unescape(title)}]({SITE}{loc}): {html.unescape(desc)}")
    en = "\n".join(en) or "- (none yet)"
    cities = "\n".join(
        f"- [{c['name']}]({SITE}citta/{page_name(c)}): {nf0(rate(c, 'TOT', L))} delitti denunciati ogni 100.000 abitanti nel {LAST}, {RANK[c['id']]}° su {N_CITIES}"
        for c in sorted(CITIES, key=lambda c: c["name"])
    )

    return f"""# Atlante della Sicurezza

> Strumento civico gratuito sui reati denunciati in Italia, con dati pubblici: ISTAT {Y[0]}–{LAST} per i {N_CITIES} comuni capoluogo e la scheda di ogni comune italiano (per i non capoluoghi, i dati della provincia), Eurostat per i rimpatri e per il confronto con gli altri paesi europei, Ministero della Giustizia e Garante nazionale per la custodia cautelare e le carceri istituto per istituto. Mostra dove si denuncia di più e di meno, quali reati salgono e quali scendono, le impennate improvvise e quanto le persone si sentono a rischio. Di Jacopo Ottaviani, data journalist.

Numeri principali (calcolati dai dati del sito, aggiornati al {BUILT}):

{chr(10).join(facts)}

Come leggere questi numeri: sono delitti denunciati dalle forze di polizia all’autorità giudiziaria, non tutti i reati commessi; molti reati non vengono denunciati e la propensione a denunciare cambia da reato a reato. I tassi sono ogni 100.000 residenti, quindi pesano di più dove arrivano ogni giorno pendolari, studenti e turisti. Il tasso dice quanto si denuncia in una città, non quanto rischia chi ci abita. Le variazioni contano come aumenti o cali solo se il caso da solo non le spiega e poggiano su almeno 20 casi in tutti e due gli anni; le altre sono «non significative».

## Domande frequenti

- Le città in cima alla classifica sono le più pericolose? Non per forza: vi arrivano ogni giorno pendolari, studenti e turisti, e i reati che subiscono o commettono si contano lì, mentre loro tra i residenti non ci sono. Il tasso dice quanto si denuncia, non quanto rischia chi ci abita.
- Gli stranieri commettono più reati degli italiani? Questi dati non bastano per dirlo: tra i detenuti c’è anche chi in Italia non risiede, gli stranieri sono in media più giovani e restano più spesso in carcere in attesa di giudizio.
- Più denunce vuol dire più reati? Non sempre: per alcuni reati, come le violenze sessuali, più denunce possono voler dire anche più fiducia nel denunciare.
- Ci sentiamo in pericolo quanto lo siamo? Nel tempo la paura si muove molto più dei reati denunciati; da un luogo all’altro le due cose vanno più d’accordo, con eccezioni vistose.

## Pagine

- [Home]({SITE}): mappa e classifica dei {N_CITIES} capoluoghi, reati che salgono e scendono, impennate, piccoli grafici città per città, ricerca di ogni comune italiano.
- [Le città]({SITE}citta/): classifica dei {N_CITIES} capoluoghi per delitti denunciati ogni 100.000 abitanti nel {LAST}, con una pagina per città.
- [Approfondimenti]({SITE}approfondimenti/): i temi che le denunce da sole non chiariscono.
{deep}
- [L’Italia in Europa]({SITE}europa/): {europa_desc}
{reati}
- [Il progetto]({SITE}progetto/): perché esiste l’atlante, l’autore, le domande frequenti, metodologia e fonti.

## In English

{en}

## Le città

Delitti denunciati ogni 100.000 residenti e posizione tra i capoluoghi: misurano le denunce, non il rischio, e pesano di più dove arrivano pendolari e turisti.

{cities}

## Dati aperti

- [data/vc.json]({SITE}data/vc.json): delitti denunciati per capoluogo, tipo di reato e anno; popolazione; tassi nazionali; percezione del rischio.
- [data/province.json]({SITE}data/province.json): tassi di delittuosità per provincia, tipo di reato e anno.
- [data/carceri.json]({SITE}data/carceri.json): detenuti adulti presenti a fine anno, per cittadinanza, regione, reato, età e posizione giuridica.
- [data/rimpatri.json]({SITE}data/rimpatri.json): ordini di lasciare il territorio e rimpatri eseguiti, per cittadinanza.
- [data/autori.json]({SITE}data/autori.json): delitti commessi nell’anno e denunciati, e quanti con autore noto, per tipo (Italia e dodici grandi comuni) e per provincia.
- [data/minori.json]({SITE}data/minori.json): segnalazioni di minorenni e di tutte le persone denunciate e arrestate, per tipo di delitto, in Italia e nelle regioni.
- [data/cautelari.json]({SITE}data/cautelari.json): persone detenute a fine anno per posizione giuridica (Italia e regioni, per cittadinanza e sesso), misure cautelari disposte ed esiti, domande e ordinanze di riparazione per ingiusta detenzione per distretto di Corte d’appello, procedimenti disciplinari.
- [data/istituti.json]({SITE}data/istituti.json): persone presenti e capienza regolamentare per istituto penitenziario a fine mese dal 2019, posti regolarmente disponibili per istituto, morti in carcere per causa (dal 1992) e per istituto (2025), con i conteggi dei suicidi di Ministero, Garante nazionale, Ristretti Orizzonti e Antigone.
- [data/giustizia.json]({SITE}data/giustizia.json): procedimenti penali con autore noto sopravvenuti, definiti e pendenti per fase (procura, GIP/GUP, tribunale, Corte d’appello, Cassazione), durata media e prescrizioni, per distretto e per i 140 tribunali, 2014-2025, con il tribunale di ogni comune.
- [data/bombe/episodi.json]({SITE}data/bombe/episodi.json): bombe carta e ordigni esplosi contro un bersaglio a Roma dal 2023, uno per episodio raccontato dalla stampa, con data, luogo, coordinate e loro precisione, bersaglio, ordigno, feriti e morti e gli articoli usati; [data/bombe/provincia.json]({SITE}data/bombe/provincia.json) per gli altri comuni della provincia di Roma. Anche in CSV e in inglese (episodes-en, provincia-en).
- [data/esecuzione.json]({SITE}data/esecuzione.json): persone in misura alternativa alla detenzione, in messa alla prova e in altre misure seguite dagli uffici di esecuzione penale esterna (Italia e regioni, 2014-2025), ingressi in carcere dalla libertà (1991-2025), misure concesse e revocate dai tribunali di sorveglianza (2020-2025).
- [data/coltelli.json]({SITE}data/coltelli.json): morti per aggressione in Italia dai certificati di morte, con un’arma da taglio, con un’arma da fuoco e con altri mezzi, per anno (2003-2023), sesso ed età; omicidi volontari contati dalla polizia (2002-2024) e quote per arma (2021-2024); minorenni denunciati o arrestati per porto di armi (2014, 2019, 2024, primo semestre 2025), per sesso e, nel primo semestre 2025, per regione; studenti tra 15 e 19 anni che dicono di aver usato un’arma per ottenere qualcosa (ESPAD Italia, 2018-2025); i confronti tra trienni con il loro test.
- [data/europa.json]({SITE}data/europa.json): dati Eurostat per i 27 paesi dell’Unione europea, Norvegia, Svizzera e Islanda, 2008-2024: reati registrati dalla polizia per tipo ogni 100.000 abitanti (classificazione ICCS), donne uccise da partner o familiari, persone detenute ogni 100.000 abitanti e ogni 100 posti, stranieri tra le persone detenute, persone che segnalano criminalità nella zona; mediana e quartili dei paesi UE anno per anno; attentati (riusciti, falliti o sventati) e persone arrestate per terrorismo che ogni paese dell’Unione ha segnalato a Europol, per tipo, 2023-2025 (rapporti EU TE-SAT, tabelle copiate a mano in scripts/tesat_tabelle.json); [data/europa.topo.json]({SITE}data/europa.topo.json) per la carta (GISCO).
- [data/europa_regioni.json]({SITE}data/europa_regioni.json): reati registrati dalla polizia in 253 regioni (NUTS 2) e quasi 1.200 province (NUTS 3) dei 27 paesi dell’Unione europea, Norvegia, Svizzera e Islanda (Eurostat crim_gen_reg, un anno per paese, 2022-2024): omicidi, rapine, furti in abitazione, furti di veicoli a motore e altri furti, tasso e conteggio; [data/europa_nuts2.topo.json]({SITE}data/europa_nuts2.topo.json) e [data/europa_nuts3.topo.json]({SITE}data/europa_nuts3.topo.json) per la carta (GISCO).
- [data/droga.json]({SITE}data/droga.json): delitti per droga e segnalazioni di persone denunciate o arrestate, per comune capoluogo (2017-2025) e provincia (2015-2025), con spaccio, produzione e traffico, associazioni; persone segnalate ai prefetti per uso personale per prefettura (2016-2024), con le prefetture che non hanno trasmesso i dati; operazioni, sequestri e persone denunciate per regione (2021-2024); morti per droga per regione (2015-2024) e provincia (2022-2024). Ministero dell’Interno, licenza CC BY 4.0.
- [Codice e script dei dati su GitHub](https://github.com/JacopoOttaviani/atlante-della-sicurezza): chiunque può rifare i conti.

## Fonti

- ISTAT, Delitti denunciati dalle forze di polizia all’autorità giudiziaria (73_67_DF_DCCV_DELITTIPS_1 e _9), su dati del Ministero dell’Interno (banca dati SDI/SSD)
- ISTAT, popolazione residente (164_164_DF_DCIS_RICPOPRES2011_24, 22_289)
- ISTAT, Aspetti della vita quotidiana: famiglie per percezione del rischio di criminalità (DF_DCSS_BEST_PPC_1_GC); EU-SILC (33_291)
- ISTAT, detenuti adulti presenti nelle carceri (73_173_DF_DCCV_DETENUTI_1…6), su dati del Ministero della Giustizia
- ISTAT, delitti di cui si è scoperto l’autore (73_67_DF_DCCV_DELITTIPS_2, _5, _6, _7), su dati del Ministero dell’Interno
- ISTAT, segnalazioni di persone e di minorenni denunciati e arrestati (73_342_DF_DCCV_SEGNALAZPS_1 e _2), su dati del Ministero dell’Interno
- Eurostat, migr_eiord e migr_eirtn, su dati del Ministero dell’Interno
- Eurostat, statistiche su criminalità e giustizia raccolte con l’UNODC (crim_off_cat, crim_hom_vrel, crim_pris_cap, crim_pris_ctz) e indagine EU-SILC (sdg_16_20), per il confronto con gli altri paesi europei; Commissione europea, GISCO, confini dei paesi
- Ministero della Giustizia, Relazione al Parlamento sulle misure cautelari personali e sulla riparazione per ingiusta detenzione (legge 47/2015, art. 15), dati 2024; importi delle riparazioni di fonte Ministero dell’Economia
- ISTAT, Demografia in cifre: popolazione residente per provincia (demo.istat.it)
- Ministero della Giustizia, Detenuti italiani e stranieri presenti e capienze per istituto (tabelle mensili dal 2019) ed Eventi critici negli istituti penitenziari (1992-2025), su dati del DAP
- Ministero della Giustizia, Direzione generale di statistica e analisi organizzativa (datiestatistiche.giustizia.it): procedimenti penali per ufficio, durate, prescrizioni, provvedimenti di sorveglianza; Giustizia Map, uffici giudiziari competenti per comune. Uso non commerciale con citazione della fonte
- Ministero della Giustizia, Dipartimento per la giustizia minorile e di comunità: adulti in area penale esterna (persone in carico agli UEPE); ingressi in carcere dalla libertà
- Garante nazionale dei diritti delle persone private della libertà personale, report analitici sui posti disponibili e report sui decessi in carcere, su dati del DAP; Ristretti Orizzonti, dossier «Morire di carcere»; Antigone, rapporti sulle condizioni di detenzione
- Organizzazione mondiale della sanità, WHO Mortality Database (dati grezzi ICD-10), dall’indagine ISTAT sui decessi e le cause di morte: morti per aggressione per mezzo usato. Uso non commerciale
- ISTAT, Le vittime di omicidio (rapporti annuali 2021-2024), su dati del Ministero dell’Interno
- Ministero dell’Interno, Servizio analisi criminale: minorenni denunciati o arrestati per porto di armi, pubblicati da Save the Children nel rapporto «(Dis)armati» (2026)
- Ministero dell’Interno, Ufficio centrale di statistica (ucs.interno.gov.it): delitti e persone denunciate per provincia e capoluogo, persone segnalate ai prefetti per uso personale di droga (art. 75 DPR 309/1990), attività antidroga e morti per droga della Direzione centrale per i servizi antidroga. Licenza CC BY 4.0
- CNR, Istituto di fisiologia clinica, indagine ESPAD Italia sugli studenti delle scuole superiori (rapporti 2024 e 2025)
- Articoli di cronaca citati episodio per episodio (RomaToday, Il Messaggero, Il Post e altre testate) per le bombe a Roma; indirizzi geocodificati con OpenStreetMap

## Autore

- [Jacopo Ottaviani](https://jacopoottaviani.com/): data journalist e informatico, ICFJ Knight Fellow. [LinkedIn](https://www.linkedin.com/in/jacopo-ottaviani/)
"""


# ------------------------------------------------------------------ scrittura

# ------------------------------------------------------------------ sintesi per chi legge senza JavaScript

def en0(x):
    return f"{fixed(x, 0):,}"


def en1(x):
    return f"{fixed(x, 1):,}"


def load_json(name):
    try:
        return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def deep_facts():
    """Per ogni approfondimento una o due frasi, in italiano e in inglese, con i numeri principali e la cautela che li
    accompagna. Le usano llms.txt e i <noscript> delle pagine: motori di ricerca e assistenti che non eseguono vc.js
    trovano i numeri insieme al loro contesto, invece di contenitori vuoti."""
    out = {}
    C = load_json("carceri.json")
    if C:
        Lc, last = len(C["meta"]["years"]) - 1, C["meta"]["last"]
        q = 100 * C["serie"]["str"][Lc] / C["serie"]["tot"][Lc]
        ra = (C.get("residenti") or {}).get("anni") or {}
        rk = next((y for y in (last, last - 1) if str(y) in ra), None)
        res_it = f"; al 1° gennaio {rk} erano il {nf1(ra[str(rk)]['quota'])}% dei residenti" if rk else ""
        res_en = f"; on 1 January {rk} they were {en1(ra[str(rk)]['quota'])}% of residents" if rk else ""
        out["carceri"] = (
            f"A fine {last} gli stranieri erano il {nf1(q)}% delle persone detenute{res_it}. Il confronto non misura la propensione a delinquere: tra i detenuti c’è anche chi in Italia non risiede, gli stranieri sono in media più giovani e restano più spesso in carcere in attesa di giudizio.",
            f"At the end of {last} foreign nationals were {en1(q)}% of people in prison{res_en}. The comparison does not measure a propensity to commit crime: prisoners include people who do not live in Italy, foreign nationals are younger on average and are more often held awaiting trial.",
        )
    R = load_json("rimpatri.json")
    if R:
        Lr = len(R["meta"]["years"]) - 1
        o, r = R["totale"]["ordini"][Lr], R["totale"]["rimpatri"][Lr]
        out["rimpatri"] = (
            f"Nel {R['meta']['last']} l’Italia ha ordinato a {nf0(o)} cittadini di paesi non UE di lasciare il territorio e ne ha rimpatriati {nf0(r)}: circa {js_round(100 * r / o)} ogni 100. Ordini e rimpatri dello stesso anno non riguardano sempre le stesse persone.",
            f"In {R['meta']['last']} Italy ordered {en0(o)} citizens of non-EU countries to leave and returned {en0(r)}: about {js_round(100 * r / o)} in every 100. Orders and returns in the same year do not always concern the same people.",
        )
    perc, silc = ITALY.get("perc", {}), {int(k): v for k, v in ITALY.get("silc", {}).items()}
    if perc and silc:
        py = sorted(perc)[-1]
        sy = [y for y in sorted(silc) if y in Y]
        a, b = max(sy, key=lambda y: silc[y]), min(sy, key=lambda y: silc[y])
        cr = IT_TOT[Y.index(b)] / IT_TOT[Y.index(a)] - 1
        out["percezione"] = (
            f"Nel {py} il {nf1(perc[py])}% delle famiglie sente molto o abbastanza a rischio di criminalità la propria zona. Tra il {a} e il {b} le famiglie che segnalano criminalità o vandalismo nella zona sono passate dal {nf1(silc[a])}% al {nf1(silc[b])}%, mentre i delitti denunciati per abitante cambiavano di {fmt_pct(cr)}: nel tempo la paura si muove molto più dei reati.",
            f"In {py}, {en1(perc[py])}% of households felt their area was very or fairly at risk of crime. Between {a} and {b} the share of households reporting crime or vandalism in their area went from {en1(silc[a])}% to {en1(silc[b])}%, while reported crimes per resident changed by {fmt_pct(cr)}: over time, fear moves much more than crime does.",
        )
    A = load_json("autori.json")
    if A:
        i = A["meta"]["years"].index(A["meta"]["last"])
        t, f = A["italia"]["TOT"][i], A["italia"]["THEFT"][i]
        out["autori-ignoti"] = (
            f"Dei delitti commessi e denunciati nel {A['meta']['last']}, entro l’anno l’autore era noto per il {nf1(t)}%; tra i furti per il {nf1(f)}%. Autore noto non vuol dire condannato.",
            f"Of the crimes committed and reported in {A['meta']['last']}, the offender was known by the end of the year for {en1(t)}%; among thefts, {en1(f)}%. A known offender is not a convicted one.",
        )
    M = load_json("minori.json")
    if M:
        Ym, last, y0 = M["meta"]["years"], M["meta"]["last"], M["meta"]["share_from"]
        sh = lambda t, y: 100 * M["italia"]["min"][t][Ym.index(y)] / M["italia"]["tot"][t][Ym.index(y)]  # noqa: E731
        out["minori"] = (
            f"Nel {last} i minorenni erano il {nf1(sh('TOT', last))}% delle segnalazioni di persone denunciate o arrestate ({nf1(sh('TOT', y0))}% nel {y0}); per le rapine in strada il {nf1(sh('STREETROB', last))}%. Sono segnalazioni, non persone, e denunciato non vuol dire colpevole.",
            f"In {last} minors accounted for {en1(sh('TOT', last))}% of records of people reported or arrested ({en1(sh('TOT', y0))}% in {y0}); for street robbery, {en1(sh('STREETROB', last))}%. These are records, not people, and being reported does not mean being guilty.",
        )
    K = load_json("cautelari.json")
    if K:
        d, last = K["detenuti"]["italia"], K["meta"]["last"]
        i = K["meta"]["years"].index(last)
        out["custodia-cautelare"] = (
            f"A fine {last} erano senza una condanna definitiva {nf0(d['DISPAUTH'][i])} delle {nf0(d['ALL'][i])} persone detenute: il {nf1(100 * d['DISPAUTH'][i] / d['ALL'][i])}%. Per la Costituzione non sono considerate colpevoli fino alla condanna definitiva, e la riparazione per ingiusta detenzione non vuol dire errore del giudice.",
            f"At the end of {last}, {en0(d['DISPAUTH'][i])} of the {en0(d['ALL'][i])} people in prison had no final conviction: {en1(100 * d['DISPAUTH'][i] / d['ALL'][i])}%. Under the Constitution they are not considered guilty until the final judgment, and compensation for unjust detention does not mean that a judge made a mistake.",
        )
    S = load_json("istituti.json")
    if S:
        it, last = S["italia"], S["meta"]["last"]
        p, c = it["pres"][-1], it["cap"][-1]
        g = S["garante"]
        mesi = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"]
        m_it, m_en = f"{mesi[int(last[5:]) - 1]} {last[:4]}", date(int(last[:4]), int(last[5:]), 1).strftime("%B %Y")
        out["carcere-per-carcere"] = (
            f"A fine {m_it} nelle carceri per adulti c’erano {nf0(p)} persone per {nf0(c)} posti regolamentari: {js_round(100 * p / c)} ogni 100 posti. Nel {g['anni'][-1]} il Garante nazionale conta {g['totale'][-1]} morti, di cui {g['suicidi'][-1]} suicidi; le serie partono dal 2015, e i conteggi cambiano a seconda di chi li fa.",
            f"At the end of {m_en} adult prisons held {en0(p)} people for {en0(c)} official places: {js_round(100 * p / c)} per 100 places. In {g['anni'][-1]} the national Guarantor counted {g['totale'][-1]} deaths, {g['suicidi'][-1]} of them suicides; its series starts in 2015, and the counts differ depending on who does them.",
        )
    G = load_json("giustizia.json")
    if G:
        Yg, last = G["meta"]["years"], G["meta"]["last"]
        D, P = G["italia"]["durata"], G["italia"]["presc"]
        sa = 100 * P["appello"][-1] / P["def"]["appello"][-1]
        out["processi"] = (
            f"Nel {last} i processi di primo grado chiusi davanti al giudice monocratico sono durati in media {nf0(D['mono'][-1])} giorni ({nf0(D['mono'][0])} nel {Yg[0]}), gli appelli {nf0(D['appello'][-1])}; in appello {nf1(sa)} procedimenti su 100 si sono chiusi per prescrizione. Sono procedimenti con un indagato noto, non persone né reati, e indagato o imputato non vuol dire colpevole.",
            f"In {last} first-instance trials closed before a single judge lasted {en0(D['mono'][-1])} days on average ({en0(D['mono'][0])} in {Yg[0]}), appeals {en0(D['appello'][-1])}; in appeal {en1(sa)} proceedings in 100 ended because the statute of limitations ran out. These are proceedings with a known suspect, not people or crimes, and being investigated or charged does not mean being guilty.",
        )
    E = load_json("esecuzione.json")
    if E:
        u, last = E["uepe"]["italia"], E["meta"]["last"]
        alt = u["affidamento"][-1] + u["domiciliare"][-1] + u["semiliberta"][-1]
        pr = E["carcere"]["italia"][-1]
        out["fuori-dal-carcere"] = (
            f"A fine {last} erano in affidamento in prova, in detenzione domiciliare o in semilibertà {nf0(alt)} persone, contro {nf0(pr)} in carcere: {js_round(100 * alt / pr)} ogni 100. Altre {nf0(u['map'][-1])} erano in messa alla prova, che sospende il processo e non è una condanna.",
            f"At the end of {last}, {en0(alt)} people were on probation, in home detention or in semi-liberty, against {en0(pr)} in prison: {js_round(100 * alt / pr)} for every 100. Another {en0(u['map'][-1])} were on probation before trial, which suspends the trial and is not a conviction.",
        )
    # le bombe a Roma: gli episodi di Roma per anno; la data fino a cui arriva la raccolta è quella scritta nella pagina
    # (<span id="bb-upd">), che riscrive scripts/sync_bombe.py
    B = load_json("bombe/episodi.json")
    if B:
        by = {}
        for d in B:
            by[int(d["data"][:4])] = by.get(int(d["data"][:4]), 0) + 1
        y0, y1 = min(by), max(by)
        upd = lambda rel: re.search(r'<span id="bb-upd"[^>]*>([^<]*)</span>', (ROOT / rel).read_text(encoding="utf-8")).group(1)  # noqa: E731
        out["bombe-a-roma"] = (
            f"Dal 1° gennaio {y0} al {upd('approfondimenti/bombe-a-roma.html')} la stampa ha raccontato {nf0(len(B))} episodi di bombe carta, grossi petardi e ordigni artigianali fatti esplodere contro un bersaglio a Roma: {by[y0]} nel {y0}, {by[y1]} nel {y1}. Sono solo gli episodi finiti in un articolo, e non tutti hanno la stessa matrice.",
            f"From 1 January {y0} to {upd('en/approfondimenti/bombe-a-roma.html')}, the press reported {en0(len(B))} episodes of paper bombs, large firecrackers and homemade explosive devices set off against a target in Rome: {by[y0]} in {y0}, {by[y1]} in {y1}. These are only the episodes that made it into an article, and not every device has the same origin.",
        )
    # i coltelli: le morti per aggressione dai certificati di morte (OMS su dati ISTAT) e le armi degli omicidi contati
    # dalla polizia, due fonti che non si sommano
    K = load_json("coltelli.json")
    if K:
        Yk, last, M = K["meta"]["years"], K["meta"]["last"], K["morti"]
        a = K["polizia"]["armi"][-1]
        out["coltelli"] = (
            f"Nel {last} i certificati di morte, che contano meno della polizia, registrano {nf0(M['taglio'][-1])} persone uccise con un’arma da taglio e {nf0(M['fuoco'][-1])} con un’arma da fuoco ({nf0(M['taglio'][0])} e {nf0(M['fuoco'][0])} nel {Yk[0]}); secondo la polizia, nel {a['anno']} il {nf1(a['tot']['taglio'])}% degli omicidi è stato commesso con un’arma da taglio e il {nf1(a['tot']['fuoco'])}% con un’arma da fuoco. Il coltello è diventato l’arma più usata perché le morti con le armi da fuoco sono crollate; quante persone vengono ferite con un coltello nessuna statistica pubblica lo dice.",
            f"In {last} death certificates, which count fewer than the police, record {en0(M['taglio'][-1])} people killed with a bladed weapon and {en0(M['fuoco'][-1])} with a firearm ({en0(M['taglio'][0])} and {en0(M['fuoco'][0])} in {Yk[0]}); according to the police, in {a['anno']} {en1(a['tot']['taglio'])}% of homicides were committed with a bladed weapon and {en1(a['tot']['fuoco'])}% with a firearm. The knife has become the weapon most used because deaths from firearms have collapsed; how many people are wounded with a knife, no public statistic says.",
        )
    # la droga: delitti e persone del Ministero dell'Interno, uso personale (art. 75), morti per droga
    G = load_json("droga.json")
    if G:
        M, it = G["meta"], G["it"]
        Y6, d, i = M["y62"], it["d"], len(M["y62"]) - 1
        im, ymax = len(M["ym"]) - 1, Y6[max(range(len(d["tot"])), key=lambda k: d["tot"][k])]
        i5, ms = len(M["y75"]) - 1, it["morti_sost"]
        sp, rate = 100 * d["spaccio"][i] / d["tot"][i], 1e5 * d["tot"][i] / it["pop"][i]
        out["droga"] = (
            f"Nel {Y6[i]} le forze di polizia hanno denunciato {nf0(d['tot'][i])} delitti per droga, {nf1(rate)} ogni 100.000 abitanti, {'l’' if vowel_num(js_round(sp)) else 'il '}{nf0(sp)}% di spaccio; "
            f"il massimo dal {Y6[0]} è del {ymax} ({nf0(max(d['tot']))}). Nel {M['y75'][i5]} sono state segnalate ai prefetti per uso personale, che non è un reato, {nf0(it['a75']['pers'][i5])} persone. "
            f"Le morti per droga rilevate dalle forze di polizia sono state {nf0(it['morti'][im])} nel {M['ym'][im]}, {nf0(ms['cocaina'][im])} per cocaina e {nf0(ms['eroina'][im])} per eroina.",
            f"In {Y6[i]} the police reported {en0(d['tot'][i])} drug offences, {en1(rate)} per 100,000 residents, {en0(sp)}% of them dealing; "
            f"the highest since {Y6[0]} was in {ymax} ({en0(max(d['tot']))}). In {M['y75'][i5]}, {en0(it['a75']['pers'][i5])} people were reported to prefects for personal use, which is not a crime. "
            f"The police recorded {en0(it['morti'][im])} drug deaths in {M['ym'][im]}, {en0(ms['cocaina'][im])} from cocaine and {en0(ms['eroina'][im])} from heroin.",
        )
    return out


def europa_facts():
    """La sintesi di «L’Italia in Europa» (europa/), in italiano e in inglese, da data/europa.json (scripts/build_europa.py):
    gli omicidi, che si confrontano bene, i furti di veicoli, che si confrontano con cautela, e le carceri, piene ma non
    più popolate che altrove. Le mediane sono dei soli paesi dell'Unione, come nella pagina."""
    E = load_json("europa.json")
    if not E:
        return None
    I = E["ind"]
    H, V, A, P = I["omicidi"]["last"], I["veicoli"]["last"], I["affollamento"]["last"], I["detenuti"]["last"]
    span = f"{H['y0']}–{H['y1']}" if H["y0"] != H["y1"] else str(H["y1"])
    low_it = "il valore più basso dell’Unione" if H["rank"] == H["n"] else f"{H['n'] - H['rank'] + 1}° valore più basso su {H['n']}"
    low_en = "the lowest in the EU" if H["rank"] == H["n"] else f"{H['n'] - H['rank'] + 1}th lowest of {H['n']}"
    it = (f"Nel {span} in Italia ci sono stati {nf2(H['v']['IT'])} omicidi volontari ogni 100.000 abitanti all’anno, {low_it} "
          f"(mediana dei {H['n']} paesi UE {nf2(H['med'])}): è il reato che si confronta meglio tra paesi. "
          f"Nel {V['y1']} la polizia italiana ha registrato {nf0(V['v']['IT'])} furti di veicoli ogni 100.000 abitanti, {nf1(V['v']['IT'] / V['med'])} volte "
          "la mediana UE: furti e rapine si confrontano con cautela, perché dove si denuncia di più sembrano di più. "
          f"A fine {A['y1']} le carceri italiane avevano {nf0(A['v']['IT'])} persone detenute ogni 100 posti ufficiali (mediana UE {nf0(A['med'])}), "
          f"ma {nf0(P['v']['IT'])} detenuti ogni 100.000 abitanti, contro una mediana UE di {nf0(P['med'])}: mancano i posti. Dati Eurostat.")
    en = (f"In {span} Italy had {fixed(H['v']['IT'], 2)} intentional homicides per 100,000 inhabitants a year, {low_en} "
          f"(median of the {H['n']} EU countries {fixed(H['med'], 2)}): it is the crime that compares best across countries. "
          f"In {V['y1']} the Italian police recorded {en0(V['v']['IT'])} vehicle thefts per 100,000 inhabitants, {en1(V['v']['IT'] / V['med'])} times "
          "the EU median: thefts and robberies compare only with caution, because where people report more there seem to be more. "
          f"At the end of {A['y1']} Italian prisons held {en0(A['v']['IT'])} people per 100 official places (EU median {en0(A['med'])}), "
          f"but {en0(P['v']['IT'])} prisoners per 100,000 inhabitants, against an EU median of {en0(P['med'])}: what is missing is places. Eurostat data.")
    # il terrorismo: attentati che i paesi segnalano a Europol (scripts/build_europa_tesat.py), senza tassi né mediane
    T = E.get("terrorismo")
    if T:
        Y, s = T["anni"], lambda rows: [sum(c) for c in zip(*rows)]
        A = {g: s(rs) for g, rs in T["attentati"].items()}
        ue, ita = s(A.values()), A.get("IT", [0] * 5)
        it += (f" Dal {Y[0]} al {Y[-1]} l’Italia ha segnalato a Europol {sum(ita)} attentati terroristici, tra riusciti, falliti e sventati: "
               f"{ita[2]} anarchici o di sinistra, su {ue[2]} in tutta l’Unione, e {'nessuno' if not ita[0] else ita[0]} jihadist{'a' if not ita[0] else 'i'}. "
               "Ma ogni paese chiama terrorismo quello che dice la sua legge.")
        en += (f" From {Y[0]} to {Y[-1]} Italy reported {sum(ita)} terrorist attacks to Europol, counting completed, failed and foiled ones: "
               f"{ita[2]} left-wing or anarchist, out of {ue[2]} in the whole EU, and {'none' if not ita[0] else ita[0]} jihadist. "
               "But each country calls terrorism what its own law says.")
    return it, en


def home_facts():
    """Le frasi della sintesi della home, in italiano e in inglese."""
    top, bottom = RANKED[:3], RANKED[-3:][::-1]
    it = (
        f"Nel {LAST} in Italia sono stati denunciati {nf0(ITALY['n']['TOT'][L])} delitti, {nf0(IT_TOT[L])} ogni 100.000 abitanti: "
        f"{fmt_pct(IT_TOT[L] / IT_TOT[0] - 1)} rispetto al {Y[0]}, {fmt_pct(IT_TOT[L] / IT_TOT[IB] - 1)} rispetto al {REF}. "
        "Più denunce per abitante: " + ", ".join(f"{c['name']} ({nf0(rate(c, 'TOT', L))})" for c in top)
        + "; meno: " + ", ".join(f"{c['name']} ({nf0(rate(c, 'TOT', L))})" for c in bottom) + ". "
        "Sono denunce, non tutti i reati commessi, e il tasso sui residenti pesa di più dove arrivano pendolari e turisti: "
        "la classifica dice quanto si denuncia, non quanto rischia chi ci abita."
    )
    en = (
        f"In {LAST}, {en0(ITALY['n']['TOT'][L])} crimes were reported in Italy, {en0(IT_TOT[L])} per 100,000 residents: "
        f"{fmt_pct(IT_TOT[L] / IT_TOT[0] - 1)} on {Y[0]}, {fmt_pct(IT_TOT[L] / IT_TOT[IB] - 1)} on {REF}. "
        "Most reports per resident: " + ", ".join(f"{c['name']} ({en0(rate(c, 'TOT', L))})" for c in top)
        + "; fewest: " + ", ".join(f"{c['name']} ({en0(rate(c, 'TOT', L))})" for c in bottom) + ". "
        "These are reports, not all crimes committed, and a rate on residents weighs more where commuters and tourists arrive: "
        "the ranking tells you how much is reported, not how much risk residents face."
    )
    return it, en


SINTESI = re.compile(r'<noscript class="sintesi">.*?</noscript>\n?', re.S)
MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def byline_date(d, en):
    """«Aggiornato il 21 ottobre 2026» («l’8», «l’11», «il 1°») o «Updated 21 October 2026», con <time datetime>."""
    y, m, g = (int(x) for x in d.split("-"))
    if en:
        return f'Updated <time class="dd-date" datetime="{d}">{g} {MONTHS[m - 1]} {y}</time>'
    art = "l’" if g in (8, 11) else "il "
    return f'Aggiornato {art}<time class="dd-date" datetime="{d}">{"1°" if g == 1 else g} {MESI[m - 1]} {y}</time>'


def put_summary(rel, paragraphs, en):
    """Scrive (o riscrive) la sintesi <noscript> subito dopo <main id="app"> di una pagina scritta a mano."""
    f = ROOT / rel
    s = f.read_text(encoding="utf-8")
    head = "Senza JavaScript i grafici non si vedono. In breve:" if not en else "Without JavaScript the charts do not show. In short:"
    more = ('<a href="/citta/">I 108 capoluoghi, città per città</a> · <a href="/llms.txt">i numeri principali</a>' if not en
            else '<a href="/citta/">The 108 provincial capitals (in Italian)</a> · <a href="/llms.txt">the main figures</a>')
    block = ('<noscript class="sintesi"><div class="wrap"><p><strong>' + head + "</strong></p>"
             + "".join(f"<p>{esc(p)}</p>" for p in paragraphs) + f"<p>{more}</p></div></noscript>\n")
    t = SINTESI.sub("", s)
    if '<main id="app">\n' not in t:
        raise SystemExit(f"{rel}: non trovo <main id=\"app\">")
    t = t.replace('<main id="app">\n', '<main id="app">\n' + block, 1)
    if t != s:
        f.write_text(t, encoding="utf-8")
    # dateModified dei dati strutturati: la data dell'ultimo cambio vero della pagina, come lastmod nella sitemap;
    # la stessa data va nella firma degli approfondimenti («Aggiornato il …»)
    d = lastmod(rel)
    u = f.read_text(encoding="utf-8")
    v = re.sub(r'("dateModified": ")\d{4}-\d{2}-\d{2}(")', rf"\g<1>{d}\g<2>", u)
    v = re.sub(r'(?:Aggiornato (?:il |l’)|Updated )<time class="dd-date" datetime="[^"]*">[^<]*</time>', byline_date(d, en), v)
    if v != u:
        f.write_text(v, encoding="utf-8")


def summaries():
    facts = deep_facts()
    hi, he = home_facts()
    put_summary("index.html", [hi], False)
    put_summary("en/index.html", [he], True)
    put_summary("progetto/index.html", [hi], False)
    put_summary("en/progetto/index.html", [he], True)
    for key, (fi, fe) in facts.items():
        put_summary(f"approfondimenti/{key}.html", [fi], False)
        put_summary(f"en/approfondimenti/{key}.html", [fe], True)
    eu = europa_facts()
    if eu:
        put_summary("europa/index.html", [eu[0]], False)
        put_summary("en/europa/index.html", [eu[1]], True)
    return facts


# ------------------------------------------------------------------ 404.html

def absolute(fragment, base):
    """GitHub Pages serve 404.html a qualsiasi profondità: ogni href e src relativo diventa assoluto dalla radice."""
    def fix(m):
        u = m.group(2)
        if re.match(r"(?:[a-z]+:|/|#)", u):
            return m.group(0)
        return f'{m.group(1)}="{urljoin(base, u)}"'
    return re.sub(r'\b(href|src)="([^"]*)"', fix, fragment).replace(' aria-current="page"', "")


def not_found_page():
    """La pagina per gli indirizzi che non esistono, in italiano e, sotto /en/, in inglese.

    Testata, ricerca, scheda e piè di pagina vengono dagli indici degli approfondimenti nelle due lingue, con i link
    resi assoluti; uno script in testa mette lang="en" prima di vc.js, un altro scambia i blocchi italiani con
    quelli inglesi. Per un indirizzo /citta/… sbagliato propone la città col nome più vicino."""
    src_en = (ROOT / "en/approfondimenti/index.html").read_text(encoding="utf-8")
    home_it = (ROOT / "index.html").read_text(encoding="utf-8")
    home_en = (ROOT / "en/index.html").read_text(encoding="utf-8")

    def pick(pat, s, name):
        m = re.search(pat, s, re.S)
        if not m:
            raise SystemExit(f"404.html: non trovo {name}")
        return m.group(0)

    it_base, en_base = "/approfondimenti/index.html", "/en/approfondimenti/index.html"
    mast_it = absolute(pick(r'<header class="masthead(?: on-film)?">.*?</header>', SRC, "la testata"), it_base)
    mast_en = absolute(pick(r'<header class="masthead(?: on-film)?">.*?</header>', src_en, "la testata inglese"), en_base)
    mast_it, mast_en = (m.replace(ON_FILM, '<header class="masthead">') for m in (mast_it, mast_en))
    mast_it = re.sub(r'(<a class="bar-lang" href=")[^"]*(")', r"\1/en/\2", mast_it)
    mast_en = re.sub(r'(<a class="bar-lang" href=")[^"]*(")', r"\1/\2", mast_en)
    finder_it = absolute(pick(r'<section class="finder".*?</section>', home_it, "la ricerca"), "/index.html")
    finder_en = absolute(pick(r'<section class="finder".*?</section>', home_en, "la ricerca inglese"), "/en/index.html")
    foot_it = absolute(FOOTER, it_base)
    foot_en = absolute(pick(r'<footer class="colophon">.*?</footer>', src_en, "il piè di pagina inglese"), en_base)
    dialog_en = pick(r'<dialog class="cityd".*?</dialog>', src_en, "la scheda inglese")
    links = absolute(HEAD_LINKS, it_base)
    scripts = absolute(SCRIPTS, it_base)
    slugs = json.dumps([[page_name(c)[:-5], c["name"]] for c in sorted(CITIES, key=lambda c: c["name"])], ensure_ascii=False, separators=(",", ":"))
    return f"""<!doctype html>
<html lang="it">
<head>
<meta charset="utf-8">
{GTAG}
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Pagina non trovata · Atlante della Sicurezza</title>
<meta name="robots" content="noindex">
<!-- Pagina generata da scripts/build_seo.py: modificare lo script, non questo file. GitHub Pages la mostra per ogni
     indirizzo che non esiste, a qualsiasi profondità: per questo tutti i link partono dalla radice. -->
<script>if (location.pathname.indexOf("/en/") === 0) {{ document.documentElement.lang = "en"; document.title = "Page not found · Atlante della Sicurezza"; }}</script>
{links}
<style>
  html[lang="en"] .nf-it, html:not([lang="en"]) .nf-en {{ display: none; }}
  .nf-links {{ display: flex; flex-wrap: wrap; gap: 10px 22px; padding: 0; margin: 18px 0 0; list-style: none; font-weight: 600; }}
  .nf-guess {{ margin-top: 16px; font-size: var(--step-1); }}
</style>
</head>
<body>
<a class="skip" href="#app"><span class="nf-it">Vai al contenuto</span><span class="nf-en">Skip to content</span></a>
{mast_it}
<template id="nf-mast-en">{mast_en}</template>

<main id="app">
  <section class="dd-head" aria-labelledby="nf-title">
    <div class="wrap">
      <div class="kicker"><span class="nf-it">Errore 404</span><span class="nf-en">Error 404</span></div>
      <h1 id="nf-title"><span class="nf-it">Questa pagina non c’è</span><span class="nf-en">This page does not exist</span></h1>
      <p class="dek"><span class="nf-it">L’indirizzo è sbagliato, o la pagina è stata spostata. Cerca il tuo comune qui sotto, oppure riparti da una di queste pagine.</span><span class="nf-en">The address is wrong, or the page has moved. Look up your town below, or start again from one of these pages.</span></p>
      <p class="nf-guess" id="nf-guess" hidden></p>
      <ul class="nf-links nf-it">
        <li><a href="/">La pagina principale</a></li>
        <li><a href="/citta/">I 108 capoluoghi</a></li>
        <li><a href="/approfondimenti/">Gli approfondimenti</a></li>
        <li><a href="/progetto/">Il progetto e il metodo</a></li>
      </ul>
      <ul class="nf-links nf-en">
        <li><a href="/en/">The home page</a></li>
        <li><a href="/citta/">The 108 provincial capitals (in Italian)</a></li>
        <li><a href="/en/approfondimenti/">The deep dives</a></li>
        <li><a href="/en/progetto/">About and method</a></li>
      </ul>
    </div>
  </section>
{finder_it}
  <template id="nf-finder-en">{finder_en}</template>
</main>

{foot_it}
<template id="nf-foot-en">{foot_en}</template>

{DIALOG}
<template id="nf-dialog-en">{dialog_en}</template>

{TIP}
<script>
  // in inglese: testata, ricerca, piè di pagina e scheda dalla pagina inglese, prima che vc.js li legga
  if (document.documentElement.lang === "en") {{
    [["header.masthead", "nf-mast-en"], ["section.finder", "nf-finder-en"], ["footer.colophon", "nf-foot-en"], ["dialog.cityd", "nf-dialog-en"]].forEach(([sel, id]) => {{
      const el = document.querySelector(sel), t = document.getElementById(id);
      if (el && t) el.replaceWith(t.content.cloneNode(true));
    }});
  }}
  document.querySelectorAll("template").forEach((t) => t.remove());
  // un indirizzo /citta/… sbagliato: la città col nome più vicino
  (function () {{
    const m = location.pathname.match(/^\\/(?:en\\/)?citta\\/([^\\/]+?)(?:\\.html)?\\/?$/);
    if (!m) return;
    let raw = m[1];
    try {{ raw = decodeURIComponent(raw); }} catch (e) {{ /* indirizzo con un % sbagliato: si usa com'è */ }}
    const q = raw.normalize("NFD").replace(/[\\u0300-\\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
    if (q.length < 3) return;
    const cities = {slugs};
    const dist = (a, b) => {{
      const d = Array.from({{ length: b.length + 1 }}, (_, j) => j);
      for (let i = 1; i <= a.length; i++) {{
        let prev = d[0]; d[0] = i;
        for (let j = 1; j <= b.length; j++) {{ const t = d[j]; d[j] = Math.min(d[j] + 1, d[j - 1] + 1, prev + (a[i - 1] === b[j - 1] ? 0 : 1)); prev = t; }}
      }}
      return d[b.length];
    }};
    let best = null;
    cities.forEach(([s, name]) => {{ const k = s.startsWith(q) || q.startsWith(s) ? 0.5 : dist(q, s); if (!best || k < best.k) best = {{ s, name, k }}; }});
    if (!best || best.k > Math.max(2, q.length / 3)) return;
    const en = document.documentElement.lang === "en", p = document.getElementById("nf-guess");
    p.innerHTML = (en ? "Were you looking for " : "Forse cercavi ") + `<a href="/citta/${{best.s}}.html">${{best.name}}</a>?`;
    p.hidden = false;
  }})();
</script>
{scripts}
</body>
</html>
"""


def main():
    out = ROOT / "citta"
    out.mkdir(exist_ok=True)
    keep = {"index.html"}
    for c in CITIES:
        (out / page_name(c)).write_text(city_page(c), encoding="utf-8")
        keep.add(page_name(c))
    (out / "index.html").write_text(hub_page(), encoding="utf-8")
    for f in out.glob("*.html"):
        if f.name not in keep:  # una città che non c'è più
            f.unlink()
    # le pagine in inglese (en/) caricano gli stessi vc.css e vc.js: prendono gli stessi ?v= degli approfondimenti
    vers = dict(re.findall(r'(vc\.(?:css|js))\?v=(\d+)', SRC))
    n_en = 0
    for f in sorted((ROOT / "en").rglob("*.html")):
        s = f.read_text(encoding="utf-8")
        t = re.sub(r'(vc\.(css|js))\?v=\d+', lambda m: f"{m.group(1)}?v={vers[m.group(1)]}", s)
        if t != s:
            f.write_text(t, encoding="utf-8")
        n_en += 1
    summaries()  # le sintesi <noscript> delle pagine scritte a mano, prima di sitemap e llms.txt
    (ROOT / "sitemap.xml").write_text(sitemap(), encoding="utf-8")
    (ROOT / "llms.txt").write_text(llms(), encoding="utf-8")
    nf = not_found_page()
    rel = re.findall(r'\b(?:href|src)="(?![a-z]+:|/|#)[^"]*"', nf)
    if rel:
        raise SystemExit(f"404.html: link relativi rimasti {rel[:5]}")
    (ROOT / "404.html").write_text(nf, encoding="utf-8")
    print(f"citta/: {len(CITIES)} pagine e la classifica; en/: ?v= su {n_en} pagine; sitemap.xml; llms.txt; 404.html")


if __name__ == "__main__":
    main()
