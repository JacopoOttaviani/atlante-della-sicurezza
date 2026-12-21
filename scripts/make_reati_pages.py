#!/usr/bin/env python3
"""Atlante della Sicurezza, le pagine di «Reato per reato»: reati/index.html (la ricerca e tutti i reati) e
reati/<id>.html (la scheda di un reato), e le stesse in inglese in en/reati/, scritte da build_reati.py dopo i dati.

Le pagine si scrivono da capo a ogni giro: i testi stanno qui (TESTI, uno per reato, e TESTI_EN in inglese), i grafici
e i numeri che cambiano con i dati li disegna reati.js da data/reati/<id>.json. Testa (Google Analytics), testata e piè
di pagina sono copiati da approfondimenti/droga.html (en/approfondimenti/droga.html per l'inglese) al momento della
costruzione, così restano quelli del resto del sito.

Ogni fatto dei testi ha la sua fonte, letta il 20 dicembre 2026 (articoli del codice penale su Normattiva, euro delle
multe da Brocardi dove Normattiva le dà in lire).
- Rapine: art. 628 c.p. (versioni 2017, 2019, 2024, 2025); OSSIF-ABI e Ministero dell'Interno, Rapporto intersettoriale
  sulla criminalità predatoria 2025, pp. 7–8 e 29; ISTAT, Reati contro la persona e la proprietà 2022–2023, pp. 2–3 e 6;
  Mastrobuoni e Rivers, Economic Journal 2019 (manoscritto accettato, p. 1 e tabella 2).
- Furti: artt. 61, 624, 624-bis (testo dal 25.4.2026, l. 54/2026), 625 c.p.; ISTAT, Reati contro la persona e la
  proprietà 2022–2023, pp. 2 e 6 (figura 4, furti riusciti); Relazione al Parlamento 2025, Doc. XXXVIII n. 4, pp. 13 e
  23; Cingano e Tonello, GLO DP 458 (2020), pp. 3–4.
- Violenze sessuali: artt. 609-bis, -ter, -septies, -octies c.p.; l. 69/2019 art. 13; Camera, votazione finale C.1693
  (19.11.2025) e Senato, scheda S.1715 (in commissione); ISTAT, La violenza contro le donne 2025, prospetto 1 p. 3,
  p. 7 e tavola 17; Ministero dell'Interno, report «8 marzo» 2025, pp. 22 e 28; Blandino e altri, PLoS ONE 2021, p. 5.
- Omicidi: artt. 56, 575, 576, 577, 577-bis, 584 c.p.; l. 181/2025; ISTAT, Vittime di omicidio 2025, pp. 1, 7–9;
  Ministero dell'Interno, report omicidi gennaio 2026 (pp. 2–3) e ottobre 2026 (pp. 3 e 5); UNODC, Global Study on
  Homicide 2023, pp. 8 e 10; Aziani e Calderoni, International Journal of Drug Policy 2026, p. 6.
"""
import json
import os
import re
from html import escape

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://atlantedellasicurezza.it"
# ?v= di reati.css e reati.js (e dei JSON di data/reati/, che reati.js chiede con la stessa ?v=): un'impronta del loro
# contenuto, così una modifica dello stile, dello script o dei dati arriva subito anche a chi ha la cache
def _impronta():
    import glob
    import hashlib
    h = hashlib.sha1()
    for f in ["reati.css", "reati.js"] + sorted(glob.glob(os.path.join(ROOT, "data", "reati", "*.json"))):
        with open(os.path.join(ROOT, f), "rb") as fh:
            h.update(fh.read())
    return h.hexdigest()[:8]


V = _impronta()

nf = lambda v: f"{v:,.0f}".replace(",", ".")  # noqa: E731
nf1 = lambda v: f"{v:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".")  # noqa: E731

TESTI = {
    "rapine": {
        "titolo": "Rapina",
        "sotto": "I numeri delle rapine in Italia",
        "seo": "Rapine in Italia: i numeri",
        "descr": "Dove si denunciano più rapine in Italia, provincia per provincia, come sono cambiate dal 2006, che pene prevede la legge e che pene danno i giudici, chi viene denunciato e come sta l’Italia in Europa.",
        "dek": "La rapina è un furto commesso con la violenza o con la minaccia contro una persona. Oggi in Italia se ne denunciano poco più della metà di vent’anni fa, e quelle in banca sono quasi scomparse. Dal 2020 però sono tornate a salire, soprattutto in strada, e i minorenni denunciati sono più che raddoppiati.",
        # sotto il titolo della prima sezione: che cosa contano questi numeri
        "dove_dek": "Sono le rapine denunciate alle forze di polizia. Secondo l’ISTAT le vittime denunciano più del 90% delle rapine riuscite e meno della metà dei tentativi.",
        "sotto_titolo": "Dove avvengono",
        "pene_titolo": "Che pena rischia chi commette una rapina",
        "metodo_giust": "I numeri comprendono anche le rapine tentate.",
        "cose": [
            "Commette una rapina chi prende una cosa che non è sua togliendola a qualcuno con la violenza o con la minaccia. È rapina anche quando la violenza arriva subito dopo il furto, per tenersi la refurtiva o per scappare. La legge la chiama rapina impropria.",
            "Lo scippo, cioè strappare di mano una borsa o dal collo una collana, per la legge è invece un furto con strappo, perché la forza è usata contro la cosa e non contro la persona.",
        ],
        "legge": [
            ("Rapina", "5–10 anni", "e una multa da 927 a 2.500 euro"),
            ("Con un’aggravante", "6–20 anni", "per esempio con un’arma, a volto coperto, in più persone, in una casa, su un mezzo pubblico, contro chi sta usando o ha appena usato una banca, un ufficio postale o un bancomat, contro chi ha più di 65 anni. La multa va da 2.000 a 4.000 euro"),
            ("Con due o più aggravanti", "7–20 anni", "e una multa da 2.500 a 4.000 euro"),
        ],
        "legge_note": "Il minimo era 3 anni fino al 2017, poi è salito a 4 e dal 2019 è 5. Dal 2024 il giudice può ridurre la pena fino a un terzo se il fatto è lieve (sentenza 86 della Corte costituzionale).",
        "legge_fonte": "Articolo 628 del codice penale, testo in vigore.",
        # dopo i numeri delle condanne: perché le pene sono più basse del minimo di oggi
        "pena_nota": "Oggi la legge prevede almeno 5 anni, ma le condanne definitive del 2017 riguardano fatti degli anni prima, quando il minimo era 3. La pena poi scende per un tentativo, per le attenuanti e con lo sconto che ottiene chi sceglie un rito più rapido, come il patteggiamento.",
        "metodo_ue": "Per il confronto europeo Eurostat usa la classificazione dei reati dell’ONU (ICCS, codice 0401): prendere un bene a una persona con la forza o con la minaccia di usarla.",
        "ricerche": [
            {
                "t": "Rapporto intersettoriale sulla criminalità predatoria 2025",
                "m": "OSSIF (centro di ricerca dell’ABI) e Ministero dell’Interno, 2025 · dati 2024",
                "u": "https://www.ossif.it/download/9422/",
                "d": "Ogni anno OSSIF e Ministero dell’Interno contano le rapine settore per settore: banche, uffici postali, farmacie, tabaccherie, distributori di benzina, negozi. Per le banche usano i dati delle banche stesse.",
                "n": "Nel 2024 le rapine in banca sono state 51, il numero più basso di sempre (nel 2014 erano 791). Più della metà (52,9%) non è riuscita.",
            },
            {
                "t": "Reati contro la persona e la proprietà: vittime ed eventi, 2022–2023",
                "m": "ISTAT, giugno 2025 · indagine sulla sicurezza dei cittadini",
                "u": "https://www.istat.it/wp-content/uploads/2025/06/Report_REATI-CONTRO-LA-PERSONA-E-LA-PROPRIETA_VITTIME-ED-EVENTI.pdf",
                "d": "L’ISTAT chiede direttamente alle persone se hanno subìto una rapina, anche se non l’hanno denunciata. Nelle grandi città il rischio è il triplo della media, e chi esce spesso la sera rischia tre volte di più.",
                "n": "Nei 12 mesi prima dell’intervista 109.000 persone hanno subìto una rapina (lo 0,2%) e più di 64.000 un tentativo.",
            },
            {
                "t": "Optimising Criminal Behaviour and the Disutility of Prison",
                "m": "Giovanni Mastrobuoni e David A. Rivers, The Economic Journal, 2019",
                "u": "https://repository.essex.ac.uk/21902/",
                "d": "Gli autori studiano circa 5.000 rapine in banca del 2005–2007 (dati OSSIF). Più un rapinatore resta nella banca, più soldi prende e più rischia l’arresto. Da quanto tempo sceglie di restare, gli autori calcolano quanto pesa per lui la paura del carcere.",
                "n": "In quegli anni in Italia c’erano circa 3.000 rapine in banca l’anno, più che in tutto il resto d’Europa. Il 6,6% finiva con un arresto.",
            },
        ],
        "fonti": [
            ("Delitti denunciati e persone segnalate, per provincia e capoluogo", "Ministero dell’Interno, Ufficio centrale di statistica (INT 00062), Excel, dati 2025", "https://ucs.interno.gov.it/"),
            ("Rapine per regione, per luogo e per ora del giorno", "Ministero dell’Interno, Servizio analisi criminale, «Altri report», CSV", "https://www.interno.gov.it/it/altri-report"),
            ("Rapporto rapine e tavole per provincia", "OSSIF-ABI, ogni anno; le tavole sono riservate agli iscritti", "https://www.ossif.it/statistiche/dati-e-rapporti-sulla-sicurezza/rapine/"),
            ("Imputati, procedimenti e condannati per tipo di reato", "ISTAT, banca dati esploradati (fino al 2017)", "https://esploradati.istat.it/"),
            ("Rapine registrate dalla polizia nei paesi europei", "Eurostat, crim_off_cat (ICCS 0401)", "https://ec.europa.eu/eurostat/databrowser/view/crim_off_cat/default/table"),
            ("Rapine nel mondo", "UNODC, portale dei dati", "https://data.unodc.org/datareport/violent-offences"),
        ],
    },
    "omicidi": {
        "titolo": "Omicidio volontario",
        "sotto": "I numeri degli omicidi volontari in Italia",
        "seo": "Omicidi in Italia: i numeri",
        "descr": "In quali province italiane ci sono più omicidi volontari, come sono cambiati dal 2006, chi sono le vittime, che pene prevede la legge e che pene danno i giudici, e come sta l’Italia in Europa.",
        "dek": "È omicidio volontario uccidere una persona volendolo fare. Nel 2025 ne sono stati registrati 289, meno della metà di vent’anni fa e quanti nel 2020, il numero più basso dal 2006. Quelli registrati come omicidi di mafia sono scesi da 109 a 14. Le donne uccise sono calate meno degli uomini, e oggi sono una vittima su tre.",
        "dove_titolo": "In quali province ci sono più omicidi",
        "verbo": "si contano",
        "dove_dek": "Sono gli omicidi volontari compiuti, registrati dalle forze di polizia. I tentati omicidi sono molti di più, 993 nel 2025 secondo l’ISTAT.",
        "vittime_nota": "Secondo una stima dell’ISTAT, che segue la definizione dell’ONU, nel 2025 sono state vittime di un femminicidio 91 delle 99 donne uccise. Di queste, 62 sono state uccise dal partner o da un ex.",
        "pene_titolo": "Che pena rischia chi commette un omicidio",
        "cose": [
            "Commette un omicidio volontario chi uccide una persona volendolo fare. Se voleva solo picchiarla o ferirla e la persona muore, è omicidio preterintenzionale, punito da 10 a 18 anni. Se la morte arriva per imprudenza o negligenza, senza volontà di fare del male, è omicidio colposo.",
            "Dal dicembre 2025 il codice penale ha anche il reato di femminicidio, cioè uccidere una donna per odio, discriminazione, prevaricazione, controllo, possesso o dominio in quanto donna, oppure perché ha rifiutato di iniziare o di continuare una relazione.",
        ],
        "legge": [
            ("Omicidio volontario", "da 21 anni", "articolo 575"),
            ("Con le aggravanti più gravi", "ergastolo", "per esempio se la vittima è il coniuge, il partner, il convivente, un genitore o un figlio, con premeditazione, con il veleno, per motivi futili o con crudeltà, per commettere o nascondere un altro reato, o se l’autore perseguitava già la vittima"),
            ("Se la vittima è un ex o un fratello", "24–30 anni", "l’ex coniuge, l’ex convivente o l’ex partner, un fratello o una sorella, un genitore o un figlio adottivo"),
            ("Femminicidio", "ergastolo", "articolo 577-bis, in vigore dal 17 dicembre 2025"),
            ("Tentato omicidio", "da 7 anni", "la pena dell’omicidio si riduce da un terzo a due terzi. Se per l’omicidio compiuto ci sarebbe l’ergastolo, almeno 12 anni"),
        ],
        "legge_note": "Prima della legge 181 del 2025 l’uccisione di una donna era punita come omicidio volontario, con l’ergastolo quando l’autore era il marito, il compagno o un familiare stretto. Nei primi nove mesi del 2026 il Ministero dell’Interno ha contato 15 femminicidi secondo il nuovo articolo, tutti commessi da un partner o da un ex.",
        "legge_fonte": "Articoli 56, 575, 576, 577 e 577-bis del codice penale, testo in vigore; Ministero dell’Interno, report sugli omicidi volontari, ottobre 2026.",
        "pena_nota": "La tavola dell’ISTAT non ha una voce per l’ergastolo. Il tentato omicidio ha pene più basse dell’omicidio compiuto, e anche per l’omicidio compiuto la pena può scendere sotto i 21 anni, con le attenuanti e con lo sconto che ottiene chi sceglie un rito più rapido.",
        "metodo_denunce": "Le denunce contano gli omicidi compiuti; quelli registrati come omicidi di mafia sono quelli che le forze di polizia classificano così. Il rapporto dell’ISTAT sulle vittime di omicidio conta le persone uccise, 295 nel 2025 (99 donne), e ha più omicidi di mafia. Il Ministero dell’Interno pubblica conteggi suoi, che cambiano con gli aggiornamenti della banca dati delle forze di polizia: 286 omicidi nel 2025 secondo il report di gennaio 2026, 296 secondo quello di ottobre.",
        "metodo_giust": "A differenza delle denunce, procure, imputati e condanne comprendono anche i tentati omicidi.",
        "eu_dek": "Gli omicidi volontari registrati dalla polizia ogni 100.000 abitanti, secondo Eurostat. Nei paesi piccoli, come Malta o il Lussemburgo, pochi casi in più o in meno cambiano molto il valore da un anno all’altro.",
        "metodo_ue": "Per il confronto europeo Eurostat usa la classificazione dei reati dell’ONU (ICCS, codice 0101), l’omicidio intenzionale.",
        "interni": [
            ("../approfondimenti/coltelli.html", "Quante persone muoiono accoltellate", "Il coltello è diventato l’arma più usata negli omicidi. Le morti dai certificati di morte e gli ultimi casi trovati nei giornali."),
        ],
        "ricerche": [
            {
                "t": "Vittime di omicidio, anno 2025",
                "m": "ISTAT, dicembre 2026 · dati delle forze di polizia",
                "u": "https://www.istat.it/wp-content/uploads/2026/12/Stat-report_Vittime-di-omicidio_Anno-2025.pdf",
                "d": "Ogni anno l’ISTAT conta le persone uccise, con età, sesso, cittadinanza, movente e legame con chi le ha uccise, e stima quanti omicidi di donne sono femminicidi secondo la definizione dell’ONU.",
                "n": "Nel 2025 le vittime sono state 295, di cui 99 donne. Il 34,6% è stato ucciso con un’arma da taglio, il 30,9% con un’arma da fuoco.",
            },
            {
                "t": "Global Study on Homicide 2023",
                "m": "UNODC (Ufficio delle Nazioni Unite contro la droga e il crimine), dicembre 2023",
                "u": "https://www.unodc.org/documents/data-and-analysis/gsh/2023/Global_study_on_homicide_2023_web.pdf",
                "d": "Lo studio dell’ONU stima quante persone vengono uccise nel mondo, regione per regione e paese per paese, e per quali motivi, con dati fino al 2021.",
                "n": "Nel 2021 nel mondo sono state uccise 458.000 persone, 5,8 ogni 100.000 abitanti. In Europa 2,2.",
            },
            {
                "t": "Governance and trade: Mafias’ multifunctional violence in Italian drug markets",
                "m": "Alberto Aziani e Francesco Calderoni, International Journal of Drug Policy, 2026",
                "u": "https://www.boa.unimib.it/retrieve/6f1b3499-4a62-430e-9ef5-86d9eaf8c43e/Aziani-Calderoni-2026-International%20Journal%20of%20Drug%20Policy-VoR.pdf",
                "d": "Gli autori ricostruiscono dai giornali gli omicidi di mafia in Italia dal 2014 al 2024 e ne studiano i moventi.",
                "n": "Su 343 omicidi di mafia, 175 sono legati alla droga.",
            },
        ],
        "fonti": [
            ("Vittime di omicidio, tavole dal 2002 al 2025", "ISTAT, Excel, dicembre 2026", "https://www.istat.it/wp-content/uploads/2026/12/Tavole_vittime-di-omicidio.xlsx"),
            ("Omicidi di donne", "ISTAT, femminicidi stimati dal 2019", "https://www.istat.it/statistiche-per-temi/focus/violenza-sulle-donne/il-fenomeno/omicidi-di-donne/"),
            ("Omicidi volontari, femminicidi e violenza di genere", "Ministero dell’Interno, Servizio analisi criminale, report ogni tre mesi con CSV", "https://www.interno.gov.it/it/stampa-e-comunicazione/dati-e-statistiche/omicidi-volontari-femminicidi-e-violenza-genere"),
            ("Imputati, procedimenti e condannati per tipo di reato", "ISTAT, banca dati esploradati (fino al 2017)", "https://esploradati.istat.it/"),
            ("Omicidi registrati dalla polizia nei paesi europei", "Eurostat, crim_off_cat (ICCS 0101)", "https://ec.europa.eu/eurostat/databrowser/view/crim_off_cat/default/table"),
            ("Vittime di omicidio per legame con l’autore", "Eurostat, crim_hom_vrel", "https://ec.europa.eu/eurostat/databrowser/view/crim_hom_vrel/default/table"),
            ("Vittime di omicidio nel mondo", "UNODC, portale dei dati", "https://data.unodc.org/datareport/hom-victim"),
        ],
    },
    "violenze-sessuali": {
        "titolo": "Violenza sessuale",
        "sotto": "I numeri delle violenze sessuali in Italia",
        "seo": "Violenze sessuali in Italia: i numeri",
        "descr": "Dove si denunciano più violenze sessuali in Italia, provincia per provincia, come sono cambiate dal 2006, chi sono le vittime, che pene prevede la legge e che pene danno i giudici, e come sta l’Italia in Europa.",
        "dek": "Commette violenza sessuale chi costringe un’altra persona ad atti sessuali con la violenza, la minaccia o un abuso di autorità, o approfittando di una sua inferiorità fisica o psichica. Dal 2006 le denunce sono aumentate di quasi la metà, e nove vittime su dieci sono donne. Secondo l’ISTAT però, quando l’autore non è il partner, solo il 12% delle donne ha denunciato l’ultimo stupro o tentato stupro subìto.",
        "dove_dek": "Sono le violenze sessuali denunciate alle forze di polizia. Il numero dipende anche da quante vittime denunciano, e una provincia con più denunce non ha per forza più violenze.",
        "vittime_nota": "Secondo l’indagine dell’ISTAT del 2025, nel 62,8% degli stupri subiti dalle donne l’autore è il partner o un ex, nel 7,2% uno sconosciuto.",
        "pene_titolo": "Che pena rischia chi commette una violenza sessuale",
        "cose": [
            "Dal 1996 la legge italiana ha un solo reato di violenza sessuale, che comprende lo stupro e ogni altro atto sessuale imposto con la violenza, la minaccia o un abuso di autorità. È violenza sessuale anche indurre qualcuno ad atti sessuali approfittando di una sua inferiorità fisica o psichica, o ingannandolo facendosi passare per un’altra persona.",
            "Di solito si procede solo se la vittima presenta una querela, entro dodici mesi, e la querela non si può ritirare. Si procede sempre se la vittima è minorenne, se l’autore è un pubblico ufficiale nelle sue funzioni o se il fatto è legato a un altro reato per cui si procede comunque.",
        ],
        "legge": [
            ("Violenza sessuale", "6–12 anni", "articolo 609-bis. Nei casi di minore gravità la pena si riduce fino a due terzi"),
            ("Con un’aggravante", "+ un terzo", "per esempio con armi, droghe o alcol, contro un minorenne o una donna incinta, se l’autore è un genitore o il tutore, il coniuge o il partner, anche ex, o se il fatto avviene vicino alla scuola della vittima"),
            ("Se la vittima ha meno di 14 anni", "+ metà", "la pena raddoppia se ha meno di 10 anni"),
            ("Violenza sessuale di gruppo", "8–14 anni", "articolo 609-octies, con le stesse aggravanti"),
        ],
        "legge_note": "Il minimo era 5 anni fino al 2019, quando la legge 69 (il «codice rosso») lo ha portato a 6 e ha allungato da sei a dodici mesi il tempo per la querela. Una proposta di legge che definisce violenza sessuale ogni atto sessuale senza il consenso libero e attuale della persona è stata approvata dalla Camera nel novembre 2025 ed è ancora in esame al Senato.",
        "legge_fonte": "Articoli 609-bis, 609-ter, 609-septies e 609-octies del codice penale, testo in vigore; Senato, scheda del disegno di legge S.1715.",
        "pena_nota": "Le condanne definitive del 2017 riguardano fatti degli anni prima, quando il minimo era 5 anni. La pena poi scende nei casi di minore gravità, per le attenuanti e con lo sconto che ottiene chi sceglie un rito più rapido.",
        "metodo_denunce": "Per il 2024 il Servizio analisi criminale del Ministero dell’Interno conta 6.587 violenze sessuali (dato non consolidato) ed Eurostat 7.423; qui si usano i 6.831 dell’ISTAT.",
        "metodo_giust": "Nelle tavole delle procure e delle condanne l’ISTAT tiene separate la violenza sessuale e quella di gruppo, che qui sono sommate; per gli imputati c’è il totale.",
        "eu_dek": "Le violenze sessuali registrate dalla polizia ogni 100.000 abitanti, secondo Eurostat. Ogni paese ha la sua legge su che cosa è violenza sessuale, e in ogni paese le vittime denunciano in misura diversa. I paesi in cima alla classifica non sono per forza quelli dove avvengono più violenze.",
        "eu_nota": "Nel {prima} Eurostat e ISTAT davano per l’Italia numeri quasi uguali; dal {da} {dopo}, quindi il confronto nel tempo parte dal {da}.",
        "metodo_ue": "Per il confronto europeo Eurostat usa la classificazione dei reati dell’ONU (ICCS, codice 0301), la violenza sessuale, che comprende lo stupro e le altre aggressioni sessuali. L’Italia non le divide.",
        "ricerche": [
            {
                "t": "La violenza contro le donne dentro e fuori la famiglia, anno 2025",
                "m": "ISTAT e Dipartimento per le Pari opportunità, novembre 2026 · indagine",
                "u": "https://www.istat.it/wp-content/uploads/2026/11/Statistica-report_La-violenza-contro-le-donne-dentro-e-fuori-la-famiglia_Anno-2025.pdf",
                "d": "La terza indagine nazionale dell’ISTAT, dopo quelle del 2006 e del 2014, chiede alle donne quali violenze hanno subìto, anche quelle mai denunciate, e se si sono rivolte alla polizia o a un centro antiviolenza.",
                "n": "Il 5,9% delle donne tra i 16 e i 75 anni, circa 1,3 milioni, ha subìto almeno una volta uno stupro o un tentato stupro.",
            },
            {
                "t": "8 marzo, Giornata internazionale della donna",
                "m": "Ministero dell’Interno, Servizio analisi criminale, marzo 2025 · dati 2019–2024",
                "u": "https://www.poliziadistato.it/statics/20/report-8-marzo-giornata-internazionale-della-donna.pdf",
                "d": "Il rapporto della polizia sui «reati sentinella» della violenza contro le donne, tra cui la violenza sessuale, con il profilo delle vittime e i numeri regione per regione.",
                "n": "Nel 2024 le violenze sessuali registrate sono state 6.587, contro 4.497 nel 2020. Le vittime sono donne nel 91% dei casi.",
            },
            {
                "t": "Sexual assault and abuse committed against family members: An analysis of 1342 legal outcomes and their motivations",
                "m": "Alberto Blandino, Lidia Maggioni e altri (Università di Milano), PLoS ONE, 2021",
                "u": "https://pmc.ncbi.nlm.nih.gov/articles/PMC8241090",
                "d": "Gli autori leggono le sentenze di primo grado del tribunale di Milano dal 2011 al 2015 per violenza sessuale e maltrattamenti in famiglia, e cercano che cosa rende più probabile una condanna: le armi, prove oltre alla parola della vittima, le misure cautelari, la durata del processo.",
                "n": "Delle 374 sentenze per violenza sessuale, il 69,3% è una condanna. Non ci sono i riti abbreviati né i casi mai arrivati a processo.",
            },
        ],
        "fonti": [
            ("Denunce e vittime di violenza sessuale per regione, 2014–2024", "ISTAT, tavole dalla banca dati delle forze di polizia, novembre 2026", "https://www.istat.it/wp-content/uploads/2026/11/denunce-e-vittime-fonte-SDI-SSD-2024.xlsx"),
            ("Il numero verde 1522: chi chiama, perché e che cosa racconta, anno 2025", "ISTAT, settembre 2026", "https://www.istat.it/tavole-di-dati/il-numero-verde-1522-chi-chiama-perche-e-cosa-racconta-anno-2025/"),
            ("I centri antiviolenza e le donne che hanno avviato il percorso di uscita dalla violenza, anno 2024", "ISTAT e Dipartimento per le Pari opportunità, marzo 2026", "https://www.istat.it/wp-content/uploads/2026/03/Centri-antiviolenza_Istat-DPO_Anno-2024.pdf"),
            ("Condanne per violenza sessuale", "ISTAT, il percorso giudiziario (dati provvisori fino al 2018)", "https://www.istat.it/statistiche-per-temi/focus/violenza-sulle-donne/il-percorso-giudiziario/condanne/"),
            ("Imputati, procedimenti e condannati per tipo di reato", "ISTAT, banca dati esploradati (fino al 2017)", "https://esploradati.istat.it/"),
            ("Violenze sessuali registrate dalla polizia nei paesi europei", "Eurostat, crim_off_cat (ICCS 0301)", "https://ec.europa.eu/eurostat/databrowser/view/crim_off_cat/default/table"),
        ],
    },
    "furti": {
        "titolo": "Furto",
        "sotto": "I numeri dei furti in Italia",
        "seo": "Furti in Italia: i numeri",
        "descr": "Dove si denunciano più furti in Italia, provincia per provincia, come sono cambiati dal 2006 i furti in casa, i borseggi e i furti d’auto, che pene prevede la legge e che pene danno i giudici, e come sta l’Italia in Europa.",
        "dek": "Commette un furto chi prende una cosa che non è sua senza usare violenza contro le persone. È il reato più denunciato in Italia, più di quattro delitti denunciati su dieci nel 2025. Le denunce sono più di un terzo in meno del 2006, e si rubano molte meno auto e meno cose dalle auto in sosta. A fine anno, di 94 furti su 100 non si conosce l’autore.",
        "dove_dek": "Sono i furti denunciati alle forze di polizia. Secondo l’ISTAT si denunciano quasi tutte le auto rubate (il 98%), sette borseggi su dieci e solo un furto su tre di oggetti personali.",
        "sotto_titolo": "Che cosa si ruba e dove",
        "pene_titolo": "Che pena rischia chi commette un furto",
        "cose": [
            "Commette un furto chi prende una cosa che non è sua, togliendola a chi la tiene, per guadagnarci. Se la strappa di mano o di dosso alla persona è uno scippo; se usa violenza o minaccia contro la persona è una rapina.",
            "Per il furto semplice si procede solo se la vittima presenta una querela, e dalla riforma Cartabia, alla fine del 2022, serve la querela anche per quasi tutti i furti aggravati. Il furto in casa, lo scippo e, dal 2026, il borseggio di telefoni, carte di pagamento, documenti o cose di grande valore sono reati a sé, con pene più alte.",
        ],
        "legge": [
            ("Furto", "6 mesi – 3 anni", "e una multa da 154 a 516 euro. Articolo 624"),
            ("Furto aggravato", "2–6 anni", "per esempio forzando una porta o una serratura, con destrezza, in tre o più persone, sul bagaglio dei viaggiatori, sui mezzi pubblici, contro chi ha appena usato un bancomat. Con due o più aggravanti la pena va da 3 a 10 anni"),
            ("Furto in casa, scippo e alcuni borseggi", "4–7 anni", "e una multa da 927 a 1.500 euro. Dal 2026 la stessa pena vale per il borseggio di telefoni, carte di pagamento, documenti o cose di grande valore. Articolo 624-bis"),
            ("Furto in casa con un’aggravante", "6–10 anni", "per lo scippo e il borseggio con un’aggravante, 5–10 anni"),
        ],
        "legge_note": "Fino al 2019 il furto in casa era punito con 3–6 anni, poi la legge 36 ha alzato la pena a 4–7. Dal 2025 è un’aggravante anche rubare nelle stazioni dei treni e della metropolitana, vicino a una stazione o sui treni.",
        "legge_fonte": "Articoli 61, 624, 624-bis e 625 del codice penale, testo in vigore (l’articolo 624-bis dal 25 aprile 2026).",
        "pena_nota": "Il furto semplice è punito da 6 mesi a 3 anni, e un tentativo con meno. La pena poi scende con le attenuanti e con lo sconto che ottiene chi sceglie un rito più rapido.",
        "metodo_giust": "Nelle tavole delle procure e delle condanne l’ISTAT non dà un totale dei furti, quindi qui si sommano le sue voci, cioè furto semplice e aggravato (anche tentato), furto in abitazione e con strappo, furti punibili a querela e furto in depositi di armi. Per gli imputati c’è il totale, che conta una volta sola chi è accusato di più furti.",
        "eu_dek": "I furti registrati dalla polizia ogni 100.000 abitanti, secondo Eurostat, senza i furti con scasso come quelli in casa, che Eurostat conta a parte. Ogni paese conta i reati con regole proprie, e una differenza di pochi punti non vuol dire molto.",
        "eu_nota": "Eurostat conta a parte i furti in casa, che per l’Italia sono gli stessi dell’ISTAT, quindi dal {da} {dopo}. Prima il rapporto tra i due numeri cambia molto da un anno all’altro, e per questo il confronto nel tempo parte dal {da}.",
        "metodo_ue": "Per il confronto europeo Eurostat usa la classificazione dei reati dell’ONU (ICCS), che tiene il furto (codice 0502) separato dal furto con scasso (codice 0501), dove stanno i furti in casa.",
        "ricerche": [
            {
                "t": "Reati contro la persona e la proprietà: vittime ed eventi, 2022–2023",
                "m": "ISTAT, giugno 2025 · indagine sulla sicurezza dei cittadini",
                "u": "https://www.istat.it/wp-content/uploads/2025/06/Report_REATI-CONTRO-LA-PERSONA-E-LA-PROPRIETA_VITTIME-ED-EVENTI.pdf",
                "d": "L’ISTAT chiede a circa 31.000 persone quali furti hanno subìto, anche quelli mai denunciati. Così si può stimare quanti furti restano fuori dai numeri della polizia, tipo per tipo.",
                "n": "Nei 12 mesi prima dell’intervista 506.000 persone hanno subìto un borseggio, riuscito o tentato, e 167.000 famiglie un furto nella casa in cui vivono.",
            },
            {
                "t": "Relazione sull’attività delle forze di polizia, anno 2025",
                "m": "Ministero dell’Interno, trasmessa alla Camera il 10 dicembre 2026 (Doc. XXXVIII, n. 4)",
                "u": "https://documenti.camera.it/_dati/leg19/lavori/documentiparlamentari/IndiceETesti/038/004/INTERO.pdf",
                "d": "Il rapporto annuale del Ministero al Parlamento sui reati denunciati e sul lavoro delle forze di polizia, con le serie dal 2016 al 2025, i furti in casa e un confronto con i paesi europei.",
                "n": "Nel 2025 per furto 77.335 persone sono state denunciate e 22.666 arrestate.",
            },
            {
                "t": "Law Enforcement, Social Control and Organized Crime: Evidence from Local Government Dismissals in Italy",
                "m": "Federico Cingano e Marco Tonello, Italian Economic Journal, 2020 · il link porta alla versione di lavoro",
                "u": "https://www.econstor.eu/bitstream/10419/213325/1/GLO-DP-0458.pdf",
                "d": "Gli autori studiano i reati nei 55 comuni sciolti per mafia tra il 2004 e il 2011 e in quelli vicini. Dopo lo scioglimento calano i reati minori, come i furti, mentre i reati legati alla mafia non cambiano.",
                "n": "I reati minori calano del 9% subito e del 12,4% negli anni seguenti. Tra questi ci sono anche i reati sessuali.",
            },
        ],
        "fonti": [
            ("Delitti denunciati per provincia e capoluogo, con i tipi di furto", "Ministero dell’Interno, Ufficio centrale di statistica (INT 00062), Excel, dati 2025", "https://ucs.interno.gov.it/it/le-statistiche/le-indagini/sicurezza/numero-dei-delitti-denunciati-allautorita-giudiziaria-dalle"),
            ("Furti nei negozi, nei bar, nelle farmacie e negli altri luoghi del commercio", "Ministero dell’Interno, «Altri report», rapporto sulla criminalità predatoria, CSV", "https://www.interno.gov.it/it/altri-report"),
            ("Vittime di furti in casa e borseggi, stimate contando anche chi non denuncia", "ISTAT, BES 2026, capitolo Sicurezza", "https://www.istat.it/wp-content/uploads/2026/10/07-Sicurezza.pdf"),
            ("Imputati, procedimenti e condannati per tipo di reato", "ISTAT, banca dati esploradati (fino al 2017)", "https://esploradati.istat.it/"),
            ("Furti registrati dalla polizia nei paesi europei", "Eurostat, crim_off_cat (ICCS 0502 e 05012)", "https://ec.europa.eu/eurostat/databrowser/view/crim_off_cat/default/table"),
        ],
    },
}

# I testi delle pagine in inglese (en/reati/), con le stesse chiavi di TESTI. I titoli delle ricerche restano quelli
# originali; « · in Italian» segnala le fonti solo in italiano, come nel resto della parte inglese del sito.
TESTI_EN = {
    "rapine": {
        "titolo": "Robbery",
        "sotto": "The numbers on robbery in Italy",
        "seo": "Robbery in Italy: the numbers",
        "descr": "Where in Italy the most robberies are reported, province by province, how the numbers have changed since 2006, what sentences the law sets and what sentences judges hand down, who is reported and how Italy compares with Europe.",
        "dek": "A robbery is a theft committed with violence or threats against a person. Just over half as many are reported in Italy today as twenty years ago, and bank robberies have almost disappeared. Since 2020, though, robberies have been rising again, especially on the street, and the number of minors reported has more than doubled.",
        "dove_dek": "These are the robberies reported to the police. According to ISTAT, victims report more than 90% of completed robberies and fewer than half of attempts.",
        "sotto_titolo": "Where they happen",
        "pene_titolo": "What sentence robbery carries",
        "metodo_giust": "The figures include attempted robberies.",
        "cose": [
            "A person commits robbery when they take something that is not theirs from someone using violence or threats. It is also robbery when the violence comes straight after the theft, to keep the stolen goods or to get away. The law calls this improper robbery.",
            "Snatching a bag from someone’s hand or a necklace from their neck is, in law, theft by snatching instead, because the force is used against the object and not against the person.",
        ],
        "legge": [
            ("Robbery", "5–10 years", "and a fine of €927 to €2,500"),
            ("With an aggravating circumstance", "6–20 years", "for example with a weapon, with the face covered, by several people, in a home, on public transport, against someone using or who has just used a bank, a post office or a cash machine, or against someone over 65. The fine is €2,000 to €4,000"),
            ("With two or more aggravating circumstances", "7–20 years", "and a fine of €2,500 to €4,000"),
        ],
        "legge_note": "The minimum was 3 years until 2017, then it rose to 4, and since 2019 it has been 5. Since 2024 judges can reduce the sentence by up to a third if the offence is minor (Constitutional Court ruling 86).",
        "legge_fonte": "Article 628 of the Criminal Code, current text.",
        "pena_nota": "The law now sets a minimum of 5 years, but the final convictions of 2017 concern offences from earlier years, when the minimum was 3. Sentences are also reduced for an attempt, for mitigating circumstances and by the discount given to those who choose a faster procedure, such as plea bargaining.",
        "metodo_ue": "For the European comparison Eurostat uses the UN classification of crimes (ICCS, code 0401), taking property from a person by force or threat of force.",
        "ricerche": [
            {
                "m": "OSSIF (the Italian Banking Association’s research centre) and Ministry of the Interior, 2025 · 2024 data · in Italian",
                "d": "Every year OSSIF and the Ministry of the Interior count robberies sector by sector: banks, post offices, pharmacies, tobacconists, petrol stations, shops. For banks they use the banks’ own data.",
                "n": "In 2024 there were 51 bank robberies, the lowest number ever (791 in 2014). More than half (52.9%) failed.",
            },
            {
                "m": "ISTAT, June 2025 · citizen safety survey · in Italian",
                "d": "ISTAT asks people directly whether they have been robbed, even if they did not report it. In the big cities the risk is three times the average, and people who often go out in the evening are three times as likely to be robbed.",
                "n": "In the 12 months before the interview 109,000 people were robbed (0.2%) and more than 64,000 suffered an attempt.",
            },
            {
                "m": "Giovanni Mastrobuoni and David A. Rivers, The Economic Journal, 2019",
                "d": "The authors study about 5,000 bank robberies from 2005–2007 (OSSIF data). The longer robbers stay in the bank, the more money they take and the more likely they are to be arrested. From how long they choose to stay, the authors work out how much robbers fear prison.",
                "n": "In those years Italy had about 3,000 bank robberies a year, more than the rest of Europe put together, and 6.6% ended in an arrest.",
            },
        ],
        "fonti": [
            ("Crimes and people reported, by province and provincial capital", "Ministry of the Interior, Central Statistics Office (INT 00062), Excel, 2025 data"),
            ("Robberies by region, place and time of day", "Ministry of the Interior, Criminal Analysis Service, «Altri report», CSV"),
            ("Robbery report and tables by province", "OSSIF-ABI, every year; the tables are for members only · in Italian"),
            ("Defendants, proceedings and convictions by type of crime", "ISTAT, esploradati database (up to 2017)"),
            ("Robberies recorded by the police in European countries", "Eurostat, crim_off_cat (ICCS 0401)"),
            ("Robbery worldwide", "UNODC, data portal"),
        ],
    },
    "omicidi": {
        "titolo": "Intentional homicide",
        "sotto": "The numbers on intentional homicide in Italy",
        "seo": "Homicide in Italy: the numbers",
        "descr": "Which Italian provinces have the most intentional homicides, how the numbers have changed since 2006, who the victims are, what sentences the law sets and what sentences judges hand down, and how Italy compares with Europe.",
        "dek": "Intentional homicide is killing a person on purpose. In 2025 the police recorded 289, less than half as many as twenty years ago and the same as in 2020, the lowest number since 2006. Those recorded as mafia killings fell from 109 to 14. The number of women killed has fallen less than the number of men, and women are now one victim in three.",
        "dove_titolo": "Which provinces have the most homicides",
        "dove_dek": "These are completed intentional homicides recorded by the police. Attempted homicides are far more numerous, 993 in 2025 according to ISTAT.",
        "vittime_nota": "According to an ISTAT estimate, which follows the UN definition, 91 of the 99 women killed in 2025 were victims of femicide. Of these, 62 were killed by a partner or former partner.",
        "pene_titolo": "What sentence homicide carries",
        "cose": [
            "A person commits intentional homicide when they kill someone on purpose. If they only meant to beat or injure the person and the person dies, it is unintended homicide (omicidio preterintenzionale), punished with 10 to 18 years. If death results from carelessness or negligence, with no intention to harm, it is negligent homicide.",
            "Since December 2025 the Criminal Code also includes the offence of femicide, which is killing a woman out of hatred, discrimination, oppression, control, possession or domination because she is a woman, or because she refused to begin or continue a relationship.",
        ],
        "legge": [
            ("Intentional homicide", "from 21 years", "Article 575"),
            ("With the most serious aggravating circumstances", "life", "for example if the victim is the spouse, partner, cohabitant, a parent or a child, with premeditation, with poison, for trivial reasons or with cruelty, to commit or hide another crime, or if the offender was already stalking the victim"),
            ("If the victim is a former partner or a sibling", "24–30 years", "a former spouse, former cohabitant or former partner, a brother or sister, an adoptive parent or child"),
            ("Femicide", "life", "Article 577-bis, in force since 17 December 2025"),
            ("Attempted homicide", "from 7 years", "the sentence for homicide is reduced by one to two thirds. If the completed homicide would carry life imprisonment, at least 12 years"),
        ],
        "legge_note": "Before Law 181 of 2025 the killing of a woman was punished as intentional homicide, with life imprisonment when the offender was her husband, her partner or a close relative. In the first nine months of 2026 the Ministry of the Interior counted 15 femicides under the new article, all committed by a partner or former partner.",
        "legge_fonte": "Articles 56, 575, 576, 577 and 577-bis of the Criminal Code, current text; Ministry of the Interior, report on intentional homicides, October 2026.",
        "pena_nota": "ISTAT’s table has no category for life imprisonment. Attempted homicide carries lower sentences than completed homicide, and even for completed homicide the sentence can fall below 21 years, with mitigating circumstances and the discount given to those who choose a faster procedure.",
        "metodo_denunce": "The reports count completed homicides; mafia killings are those the police classify as such. ISTAT’s report on homicide victims counts the people killed, 295 in 2025 (99 women), and has more mafia killings. The Ministry of the Interior publishes its own counts, which change as the police database is updated: 286 homicides in 2025 according to the January 2026 report, 296 according to the October report.",
        "metodo_giust": "Unlike the police reports, the figures for prosecutors, defendants and convictions also include attempted homicides.",
        "eu_dek": "Intentional homicides recorded by the police per 100,000 residents, according to Eurostat. In small countries such as Malta or Luxembourg, a few cases more or less change the rate a lot from one year to the next.",
        "metodo_ue": "For the European comparison Eurostat uses the UN classification of crimes (ICCS, code 0101), intentional homicide.",
        "interni": [
            ("../approfondimenti/coltelli.html", "How many people are stabbed to death in Italy", "The knife has become the weapon most often used in homicides. Deaths from death certificates and the latest cases found in the newspapers."),
        ],
        "ricerche": [
            {
                "m": "ISTAT, December 2026 · police data · in Italian",
                "d": "Every year ISTAT counts the people killed, with their age, sex, citizenship, the motive and their relationship to the killer, and estimates how many killings of women are femicides under the UN definition.",
                "n": "In 2025 there were 295 victims, 99 of them women. Of these, 34.6% were killed with a bladed weapon and 30.9% with a firearm.",
            },
            {
                "m": "UNODC (United Nations Office on Drugs and Crime), December 2023",
                "d": "The UN study estimates how many people are killed worldwide, region by region and country by country, and why, with data up to 2021.",
                "n": "In 2021, 458,000 people were killed worldwide, 5.8 per 100,000 residents. In Europe the rate was 2.2.",
            },
            {
                "m": "Alberto Aziani and Francesco Calderoni, International Journal of Drug Policy, 2026",
                "d": "The authors use newspaper reports to rebuild the list of mafia killings in Italy from 2014 to 2024, and study their motives.",
                "n": "Of 343 mafia killings, 175 are linked to drugs.",
            },
        ],
        "fonti": [
            ("Homicide victims, tables from 2002 to 2025", "ISTAT, Excel, December 2026 · in Italian"),
            ("Killings of women", "ISTAT, estimated femicides since 2019 · in Italian"),
            ("Intentional homicides, femicides and gender-based violence", "Ministry of the Interior, Criminal Analysis Service, quarterly reports with CSV · in Italian"),
            ("Defendants, proceedings and convictions by type of crime", "ISTAT, esploradati database (up to 2017)"),
            ("Homicides recorded by the police in European countries", "Eurostat, crim_off_cat (ICCS 0101)"),
            ("Homicide victims by relationship to the offender", "Eurostat, crim_hom_vrel"),
            ("Homicide victims worldwide", "UNODC, data portal"),
        ],
    },
    "violenze-sessuali": {
        "titolo": "Sexual violence",
        "sotto": "The numbers on sexual violence in Italy",
        "seo": "Sexual violence in Italy: the numbers",
        "descr": "Where in Italy the most cases of sexual violence are reported, province by province, how the numbers have changed since 2006, who the victims are, what sentences the law sets and what sentences judges hand down, and how Italy compares with Europe.",
        "dek": "A person commits sexual violence when they force someone into sexual acts through violence, threats or abuse of authority, or by taking advantage of their physical or mental vulnerability. Since 2006 reports have risen by almost half, and nine victims in ten are women. Yet according to ISTAT, when the offender is not a partner, only 12% of women reported the most recent rape or attempted rape they suffered.",
        "dove_dek": "These are the cases of sexual violence reported to the police. The number also depends on how many victims report, and a province with more reports does not necessarily have more violence.",
        "vittime_nota": "According to ISTAT’s 2025 survey, in 62.8% of the rapes suffered by women the offender was a partner or former partner, in 7.2% a stranger.",
        "pene_titolo": "What sentence sexual violence carries",
        "cose": [
            "Since 1996 Italian law has had a single offence of sexual violence, which covers rape and any other sexual act imposed through violence, threats or abuse of authority. It is also sexual violence to induce someone into sexual acts by taking advantage of their physical or mental vulnerability, or by deceiving them by pretending to be someone else.",
            "As a rule a case goes ahead only if the victim files a complaint, within twelve months, and the complaint cannot be withdrawn. A case always goes ahead if the victim is a minor, if the offender is a public official acting in that role or if the offence is connected to another crime that is prosecuted anyway.",
        ],
        "legge": [
            ("Sexual violence", "6–12 years", "Article 609-bis. In less serious cases the sentence is reduced by up to two thirds"),
            ("With an aggravating circumstance", "+ one third", "for example with weapons, drugs or alcohol, against a minor or a pregnant woman, if the offender is a parent or guardian, the spouse or partner, including a former one, or if the offence takes place near the victim’s school"),
            ("If the victim is under 14", "+ half", "the sentence doubles if the victim is under 10"),
            ("Group sexual violence", "8–14 years", "Article 609-octies, with the same aggravating circumstances"),
        ],
        "legge_note": "The minimum was 5 years until 2019, when Law 69 (the «red code») raised it to 6 and extended the time to file a complaint from six to twelve months. A bill that defines as sexual violence any sexual act without the free and current consent of the person was passed by the Chamber of Deputies in November 2025 and is still before the Senate.",
        "legge_fonte": "Articles 609-bis, 609-ter, 609-septies and 609-octies of the Criminal Code, current text; Senate, record of bill S.1715.",
        "pena_nota": "The final convictions of 2017 concern offences from earlier years, when the minimum was 5 years. Sentences are also reduced in less serious cases, for mitigating circumstances and by the discount given to those who choose a faster procedure.",
        "metodo_denunce": "For 2024 the Criminal Analysis Service of the Ministry of the Interior counts 6,587 cases of sexual violence (a provisional figure) and Eurostat 7,423; this page uses ISTAT’s 6,831.",
        "metodo_giust": "In the prosecutor and conviction tables ISTAT keeps sexual violence and group sexual violence separate; here they are added together. For defendants there is the total.",
        "eu_dek": "Cases of sexual violence recorded by the police per 100,000 residents, according to Eurostat. Each country has its own law on what counts as sexual violence, and victims report to different degrees in each country. The countries at the top of the ranking are not necessarily those where most violence happens.",
        "eu_nota": "In {prima} Eurostat and ISTAT gave almost the same figures for Italy; since {da} {dopo}, so the comparison over time starts in {da}.",
        "metodo_ue": "For the European comparison Eurostat uses the UN classification of crimes (ICCS, code 0301), sexual violence, which covers rape and other sexual assaults. Italy does not separate them.",
        "ricerche": [
            {
                "m": "ISTAT and the Department for Equal Opportunities, November 2026 · survey · in Italian",
                "d": "ISTAT’s third national survey, after those of 2006 and 2014, asks women what violence they have suffered, including violence never reported, and whether they turned to the police or to an anti-violence centre.",
                "n": "About 1.3 million women aged 16 to 75, 5.9%, have suffered rape or attempted rape at least once.",
            },
            {
                "m": "Ministry of the Interior, Criminal Analysis Service, March 2025 · 2019–2024 data · in Italian",
                "d": "The police report on the «sentinel crimes» of violence against women, including sexual violence, with a profile of the victims and figures region by region.",
                "n": "In 2024 the police recorded 6,587 cases of sexual violence, against 4,497 in 2020. Women were the victims in 91% of cases.",
            },
            {
                "m": "Alberto Blandino, Lidia Maggioni and others (University of Milan), PLoS ONE, 2021",
                "d": "The authors read the first-instance rulings of the Milan court from 2011 to 2015 for sexual violence and domestic abuse, and look at what makes a conviction more likely: weapons, evidence beyond the victim’s word, precautionary measures, the length of the trial.",
                "n": "Of the 374 rulings for sexual violence, 69.3% are convictions. Fast-track trials and cases that never reached trial are not included.",
            },
        ],
        "fonti": [
            ("Reports and victims of sexual violence by region, 2014–2024", "ISTAT, tables from the police database, November 2026 · in Italian"),
            ("The 1522 helpline: who calls, why and what they say, 2025", "ISTAT, September 2026 · in Italian"),
            ("Anti-violence centres and the women who began the path out of violence, 2024", "ISTAT and the Department for Equal Opportunities, March 2026 · in Italian"),
            ("Convictions for sexual violence", "ISTAT, the judicial path (provisional data up to 2018) · in Italian"),
            ("Defendants, proceedings and convictions by type of crime", "ISTAT, esploradati database (up to 2017)"),
            ("Sexual violence recorded by the police in European countries", "Eurostat, crim_off_cat (ICCS 0301)"),
        ],
    },
    "furti": {
        "titolo": "Theft",
        "sotto": "The numbers on theft in Italy",
        "seo": "Theft in Italy: the numbers",
        "descr": "Where in Italy the most thefts are reported, province by province, how home burglaries, pickpocketing and car thefts have changed since 2006, what sentences the law sets and what sentences judges hand down, and how Italy compares with Europe.",
        "dek": "A person commits theft when they take something that is not theirs without using violence against anyone. It is the most reported crime in Italy, more than four in ten reported crimes in 2025. Reports are down by more than a third on 2006, and far fewer cars, and fewer things from parked cars, are stolen. By the end of the year the offender is still unknown for 94 thefts in 100.",
        "dove_dek": "These are the thefts reported to the police. According to ISTAT almost all stolen cars are reported (98%), as are seven pickpocketings in ten, but only one theft of personal belongings in three.",
        "sotto_titolo": "What is stolen and where",
        "pene_titolo": "What sentence theft carries",
        "cose": [
            "A person commits theft when they take something that is not theirs from whoever holds it, to profit from it. If they snatch it from the person’s hand or body it is theft by snatching; if they use violence or threats against the person it is robbery.",
            "For simple theft a case goes ahead only if the victim files a complaint, and since the Cartabia reform at the end of 2022 a complaint is also needed for almost all aggravated thefts. Home burglary, snatching and, since 2026, pickpocketing of phones, payment cards, documents or valuable items are separate offences, with higher sentences.",
        ],
        "legge": [
            ("Theft", "6 months – 3 years", "and a fine of €154 to €516. Article 624"),
            ("Aggravated theft", "2–6 years", "for example by forcing a door or a lock, by sleight of hand, by three or more people, from travellers’ luggage, on public transport, or against someone who has just used a cash machine. With two or more aggravating circumstances the sentence is 3 to 10 years"),
            ("Home burglary, snatching and some pickpocketing", "4–7 years", "and a fine of €927 to €1,500. Since 2026 the same sentence applies to pickpocketing of phones, payment cards, documents or valuable items. Article 624-bis"),
            ("Home burglary with an aggravating circumstance", "6–10 years", "for snatching and pickpocketing with an aggravating circumstance, 5–10 years"),
        ],
        "legge_note": "Until 2019 home burglary was punished with 3–6 years; then Law 36 raised the sentence to 4–7. Since 2025 stealing in railway and underground stations, near a station or on trains has also been an aggravating circumstance.",
        "legge_fonte": "Articles 61, 624, 624-bis and 625 of the Criminal Code, current text (Article 624-bis since 25 April 2026).",
        "pena_nota": "Simple theft is punished with 6 months to 3 years, and an attempt with less. Sentences are also reduced for mitigating circumstances and by the discount given to those who choose a faster procedure.",
        "metodo_giust": "In the prosecutor and conviction tables ISTAT gives no total for thefts, so this page adds up its categories: simple and aggravated theft (including attempts), home burglary and snatching, thefts prosecuted only on complaint and theft from arms depots. For defendants there is the total, which counts a person charged with several thefts only once.",
        "eu_dek": "Thefts recorded by the police per 100,000 residents, according to Eurostat, excluding burglaries such as home burglaries, which Eurostat counts separately. Each country counts crimes by its own rules, and a difference of a few points means little.",
        "eu_nota": "Eurostat counts home burglaries separately, and for Italy these are the same as ISTAT’s, so since {da} {dopo}. Before then the ratio between the two figures changes a lot from year to year, which is why the comparison over time starts in {da}.",
        "metodo_ue": "For the European comparison Eurostat uses the UN classification of crimes (ICCS), which keeps theft (code 0502) separate from burglary (code 0501), where home burglaries belong.",
        "ricerche": [
            {
                "m": "ISTAT, June 2025 · citizen safety survey · in Italian",
                "d": "ISTAT asks about 31,000 people which thefts they have suffered, including those never reported. This makes it possible to estimate, type by type, how many thefts never appear in police figures.",
                "n": "In the 12 months before the interview 506,000 people suffered a pickpocketing, completed or attempted, and 167,000 households a burglary in the home they live in.",
            },
            {
                "m": "Ministry of the Interior, sent to the Chamber of Deputies on 10 December 2026 (Doc. XXXVIII, no. 4) · in Italian",
                "d": "The Ministry’s annual report to Parliament on reported crime and police work, with series from 2016 to 2025, home burglaries and a comparison with European countries.",
                "n": "In 2025, 77,335 people were reported and 22,666 arrested for theft.",
            },
            {
                "m": "Federico Cingano and Marco Tonello, Italian Economic Journal, 2020 · the link leads to the working paper",
                "d": "The authors study crime in the 55 municipalities dissolved for mafia infiltration between 2004 and 2011 and in neighbouring ones. After the dissolution minor crimes such as theft fall, while mafia-related crimes do not change.",
                "n": "Minor crimes fall by 9% straight away and by 12.4% in the following years. Sexual offences are also counted among them.",
            },
        ],
        "fonti": [
            ("Crimes reported by province and provincial capital, with the types of theft", "Ministry of the Interior, Central Statistics Office (INT 00062), Excel, 2025 data"),
            ("Thefts in shops, bars, pharmacies and other retail premises", "Ministry of the Interior, «Altri report», report on predatory crime, CSV"),
            ("Victims of home burglary and pickpocketing, estimated including those who do not report", "ISTAT, BES 2026, Safety chapter · in Italian"),
            ("Defendants, proceedings and convictions by type of crime", "ISTAT, esploradati database (up to 2017)"),
            ("Thefts recorded by the police in European countries", "Eurostat, crim_off_cat (ICCS 0502 and 05012)"),
        ],
    },
}
# Le ricerche e le fonti in inglese prendono titolo (le ricerche) e link da TESTI, così i due elenchi non si separano.
for _rid, _X in TESTI_EN.items():
    _I = TESTI[_rid]
    assert len(_X["ricerche"]) == len(_I["ricerche"]) and len(_X["fonti"]) == len(_I["fonti"]), _rid
    _X["ricerche"] = [{"t": i["t"], "u": i["u"], **e} for i, e in zip(_I["ricerche"], _X["ricerche"])]
    _X["fonti"] = [(e[0], e[1], i[2]) for i, e in zip(_I["fonti"], _X["fonti"])]


MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def data_it(iso):
    """2026-12-20 → 20 dicembre 2026 (in inglese 20 December 2026)."""
    y, m, d = (int(x) for x in iso[:10].split("-"))
    return f"{d} {MESI[m - 1]} {y}"


def data_en(iso):
    y, m, d = (int(x) for x in iso[:10].split("-"))
    return f"{d} {MONTHS[m - 1]} {y}"


def ord_en(n):
    """12 → 12th, 21 → 21st, 11 → 11th."""
    return f"{n}{'th' if 11 <= n % 100 <= 13 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def chrome(en=False):
    """Testa (Google Analytics), testata e piè di pagina di approfondimenti/droga.html, o di en/approfondimenti/droga.html
    per le pagine in inglese. Il tasto della lingua (bar-lang) lo mette page_html, perché porta alla pagina gemella."""
    P = "../../" if en else "../"
    src = os.path.join(ROOT, "en", "approfondimenti", "droga.html") if en else os.path.join(ROOT, "approfondimenti", "droga.html")
    with open(src, encoding="utf-8") as f:
        x = f.read()
    gtag = re.search(r"<!-- Google tag \(gtag\.js\) -->.*?</script>\n<script>.*?</script>\n", x, re.S).group(0)
    fonts = re.search(r'<link rel="preconnect" href="https://fonts.googleapis.com">.*?display=swap">\n', x, re.S).group(0)
    vcss = re.search(r'<link rel="stylesheet" href="(?:\.\./)+vc\.css\?v=\d+">', x).group(0)
    mast = re.search(r'<header class="masthead">.*?</header>\n', x, re.S).group(0)
    dd = "Deep dives" if en else "Approfondimenti"
    mast, n = re.subn(rf'<li><a href="\./" aria-current="page">{dd}</a></li>', f'<li><a href="../approfondimenti/">{dd}</a></li>', mast)
    # nel menu la voce di questa sezione è quella della pagina corrente
    mast = re.sub(r'<li><a href="\.\./reati/">([^<]+)</a></li>', r'<li><a href="./" aria-current="page">\1</a></li>', mast)
    foot = x[x.index('<footer class="colophon">'):x.index("</body>")]
    foot = foot.replace(f'<script src="{P}vc.js', f'<div class="tip" id="rt-tip" role="status" aria-live="polite"></div>\n<script src="{P}vc.js')
    foot = re.sub(r'(<script src="(?:\.\./)+vc\.js\?v=\d+"></script>)', rf'\1\n<script src="{P}reati.js?v={V}"></script>', foot)
    if n != 1 or "reati.js" not in foot or "rt-tip" not in foot or 'class="bar-lang"' not in mast:
        raise SystemExit(f"make_reati_pages: testata o piè di pagina di {os.path.relpath(src, ROOT)} non hanno la forma attesa")
    return gtag, fonts, vcss, mast, foot


def head(title, descr, it_path, en, gtag, fonts, vcss):
    """La testa di una pagina; it_path è quella italiana (reati/rapine.html), l'inglese sta in en/."""
    P = "../../" if en else "../"
    url = f"{SITE}/{'en/' if en else ''}{it_path}"
    t = escape(title)
    d = escape(descr)
    return f"""<!doctype html>
<html lang="{'en' if en else 'it'}">
<head>
<meta charset="utf-8">
{gtag}<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{t} · Atlante della Sicurezza</title>
<meta name="description" content="{d}">
<link rel="canonical" href="{url}">
<link rel="alternate" hreflang="it" href="{SITE}/{it_path}">
<link rel="alternate" hreflang="en" href="{SITE}/en/{it_path}">
<link rel="alternate" hreflang="x-default" href="{SITE}/{it_path}">
<meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1">
<meta name="author" content="Jacopo Ottaviani">
<link rel="icon" href="{P}favicon.ico" sizes="32x32">
<link rel="icon" href="{P}img/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="{P}img/apple-touch-icon.png">
<link rel="manifest" href="{P}site.webmanifest">
<meta name="theme-color" content="#f3f4f0" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#0e1110" media="(prefers-color-scheme: dark)">
<meta property="og:type" content="article">
<meta property="og:site_name" content="Atlante della Sicurezza">
<meta property="og:title" content="{t} · Atlante della Sicurezza">
<meta property="og:description" content="{d}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE}/img/{'og-image-en.jpg?v=3' if en else 'og-image.jpg?v=4'}">
<meta property="og:locale" content="{'en_GB' if en else 'it_IT'}">
<meta name="twitter:card" content="summary_large_image">
{fonts}{vcss}
<link rel="stylesheet" href="{P}reati.css?v={V}">
</head>
<body>
<a class="skip" href="#app">{'Skip to content' if en else 'Vai al contenuto'}</a>
"""


SEARCH = """<div class="rt-search">
        <label for="rt-q">{label}</label>
        <div class="combo combo-big">
          <svg class="combo-icon" viewBox="0 0 20 20" aria-hidden="true"><circle cx="8.5" cy="8.5" r="5.5" fill="none" stroke="currentColor" stroke-width="2"/><path d="M13 13l4.5 4.5" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>
          <input type="search" id="rt-q" role="combobox" aria-autocomplete="list" aria-expanded="false" aria-controls="rt-q-list" placeholder="{ph}" autocomplete="off" spellcheck="false" enterkeyhint="go">
          <ul class="combo-list" id="rt-q-list" role="listbox" aria-label="{found}" hidden></ul>
        </div>
      </div>"""


def search(en, ph_it, ph_en):
    return SEARCH.format(label="Search for a crime" if en else "Cerca un reato", ph=ph_en if en else ph_it, found="Crimes found" if en else "Reati trovati")


def card(cls, stage, year, title, body, src):
    return f"""<article class="rt-card {cls}">
          <p class="rt-stage"><span>{stage}</span><span>{year}</span></p>
          <h3>{title}</h3>
          {body}
          <p class="rt-src">{src}</p>
        </article>"""


def page_reato(rid, X, D, en=False, lab_en=None):
    """Il corpo della scheda di un reato. X sono i testi (TESTI o TESTI_EN), D i dati; t(it, en) sceglie la lingua."""
    t = (lambda i, e: e) if en else (lambda i, e: i)  # noqa: E731
    lab_en = lab_en or {}
    n0 = (lambda v: f"{v:,.0f}") if en else nf  # noqa: E731
    n1 = (lambda v: f"{v:,.1f}") if en else nf1  # noqa: E731
    nome = D["nome"].lower()
    sing = D.get("singolare", nome)
    T = D["tempo"]
    Y = T["anni"]
    S = D["spazio"]
    e = D.get("europa") or {}
    sg = D["segnalazioni"]
    car = D["carcere"]
    noto = D["noto"]
    P = D["procure"]
    C = D["condanne"]
    I = D["imputati"]
    gy = P["anni"][-1]
    V = D.get("vittime")
    # le parole che cambiano con il genere del reato: le rapine denunciate, i furti denunciati
    F = D.get("genere", "f") != "m"
    g = lambda f, m: f if F else m  # noqa: E731
    den = g("denunciate", "denunciati")
    art = D.get("art") or g("le", "i")
    Art = art[0].upper() + art[1:]
    un = D.get("un") or g("una", "un")
    # in inglese: «robberies» / «cases of sexual violence» nelle frasi, «reported» o «recorded», «a robbery», «for robbery»
    XE = D.get("en") or {}
    conta = XE.get("conta", "")
    Conta = conta[:1].upper() + conta[1:]
    den_en, uno, per = XE.get("den", "reported"), XE.get("uno", ""), XE.get("per", "")
    km = S.get("anni_mappa", 1)
    periodo = f"{S['anni'][-km]}–{S['anni'][-1]}" if km > 1 else str(S["anni"][-1])
    altro = T.get("altro")
    altro_lab, altro_note = ((XE["altro"][0], XE["altro"][1]) if en else (altro["label"], altro["note"])) if altro else (None, None)

    # Europa: la nota sotto la classifica, dai dati (perché il confronto nel tempo parte da quell'anno). Un reato può
    # avere la sua nota in TESTI (eu_nota), quando la differenza tra Eurostat e ISTAT ha una spiegazione da dare.
    eu_nota = ""
    if e.get("it"):
        tg = e.get("taglio") or {}
        dopo = [v / T["rate"][Y.index(y)] for y, v in zip(e["anni"], e["it"]) if v is not None and y in Y]
        lo, hi = min(dopo), max(dopo)
        pc = lambda x: max(1, round(100 * abs(x - 1) + 0.49))  # noqa: E731
        pr = lambda x: max(1, round(100 * abs(x - 1)))  # noqa: E731
        rng = lambda a, b: f"{a}%" if a == b else f"{min(a, b)}–{max(a, b)}%"  # noqa: E731
        dl = lambda t: ("dell’" if re.match(r"(8|11?(?=[–%]))", t) else "del ") + t  # noqa: E731
        if lo > 1.06:
            dopo_txt = t(f"i numeri italiani di Eurostat sono più alti di quelli dell’ISTAT {dl(rng(pr(lo), pr(hi)))}", f"Eurostat’s figures for Italy have been {rng(pr(lo), pr(hi))} higher than ISTAT’s")
        elif hi < 0.94:
            dopo_txt = t(f"i numeri italiani di Eurostat sono più bassi di quelli dell’ISTAT {dl(rng(pr(hi), pr(lo)))}", f"Eurostat’s figures for Italy have been {rng(pr(hi), pr(lo))} lower than ISTAT’s")
        else:
            dopo_txt = t(f"i numeri di Eurostat e dell’ISTAT differiscono al massimo {dl(str(max(pc(lo), pc(hi))) + '%')}", f"Eurostat’s and ISTAT’s figures have differed by at most {max(pc(lo), pc(hi))}%")
        r, ex = tg.get("rapporto_prima"), tg.get("extra")
        if X.get("eu_nota"):
            eu_nota = X["eu_nota"].format(da=tg.get("da"), prima=tg.get("da", 0) - 1, dopo=dopo_txt)
        elif r:
            if ex:
                perche = t(f"Fino al {tg['da'] - 1} i numeri italiani di Eurostat comprendono anche quelli che l’ISTAT conta a parte come {ex['label'].lower()}",
                           f"Until {tg['da'] - 1} Eurostat’s figures for Italy also include what ISTAT counts separately as {lab_en.get(ex['id'], ex['label']).lower()}")
            elif min(r) > 1:
                perche = t(f"Fino al {tg['da'] - 1} i numeri italiani di Eurostat sono più alti di quelli ISTAT {dl(rng(pr(min(r)), pr(max(r))))}",
                           f"Until {tg['da'] - 1} Eurostat’s figures for Italy are {rng(pr(min(r)), pr(max(r)))} higher than ISTAT’s")
            else:
                perche = t(f"Fino al {tg['da'] - 1} il rapporto tra i numeri italiani di Eurostat e quelli dell’ISTAT cambia da un anno all’altro",
                           f"Until {tg['da'] - 1} the ratio between Eurostat’s and ISTAT’s figures for Italy changes from year to year")
            eu_nota = t(f"{perche}, quindi il confronto nel tempo parte dal {tg['da']}. Da allora {dopo_txt}.", f"{perche}, so the comparison over time starts in {tg['da']}. Since then {dopo_txt}.")
        else:
            eu_nota = t(f"Dal {e['anni'][0]} {dopo_txt}.", f"Since {e['anni'][0]} {dopo_txt}.")

    # un anno in cui le condanne saltano rispetto ai due vicini (il 2009 per molti reati)
    rap = {C["anni"][i]: C["n"][i] / ((C["n"][i - 1] + C["n"][i + 1]) / 2) for i in range(1, len(C["n"]) - 1)}
    top = max(rap, key=rap.get)
    salto = [top] if rap[top] > 1.2 else []

    legge = "".join(f"<li><span><strong>{escape(a)}</strong><span class=\"rt-small\">{escape(c)}</span></span><b>{escape(b)}</b></li>" for a, b, c in X["legge"])
    cose = "".join(f"<p>{escape(p)}</p>" for p in X["cose"])
    ric = "".join(f"""<li><a class="t" href="{escape(r['u'])}" rel="noopener">{escape(r['t'])}</a><span class="m">{escape(r['m'])}</span><span class="d">{escape(r['d'])}</span><span class="n">{escape(r['n'])}</span></li>""" for r in X["ricerche"])
    fonti = "".join(f"""<li><a class="t" href="{escape(u)}" rel="noopener">{escape(t_)}</a><span class="m">{escape(m)}</span></li>""" for t_, m, u in X["fonti"])
    if en:
        interni = [tuple(x) for x in X.get("interni", [])] + [
            ("../europa/#carta", "Italy in Europe", f"The map of European countries and provinces. For {conta}, Italy ranks {ord_en(e.get('pos'))} of {e.get('di')} in {e.get('anno')}."),
            ("../approfondimenti/autori-ignoti.html", "How many crimes remain without a known offender", f"For {conta}, the offender was known in {n1(noto['pct'][-1])}% of cases in {noto['anni'][-1]}. City by city."),
            ("../approfondimenti/minori.html", "Minors reported and arrested", f"In {sg['minori_anni'][-1]}, {n0(sg['minori_n'][-1])} minors were reported or arrested for {per}. Region by region."),
            ("../approfondimenti/carceri.html", "Who is in prison, by offence and citizenship", f"Among people in prison, {n1(car['pct'][-1])}% have at least {uno} among their offences."),
            ("../approfondimenti/processi.html", "From crime to verdict", "How long trials last, court by court (all crimes together)."),
            ("../#mappa", "The map of provincial capitals", f"On the home page choose «{XE.get('vc_label')}» to see rises, falls and spikes city by city."),
        ]
    else:
        interni = [tuple(x) for x in X.get("interni", [])] + [
            ("../europa/#carta", "L’Italia in Europa", f"La carta dei paesi e delle province europee. Per {art} {nome} l’Italia è {e.get('pos')}ª su {e.get('di')} nel {e.get('anno')}."),
            ("../approfondimenti/autori-ignoti.html", "Di quanti delitti si conosce l’autore", f"Per {art} {nome} il {nf1(noto['pct'][-1])}% nel {noto['anni'][-1]}, città per città."),
            ("../approfondimenti/minori.html", "I minorenni denunciati", f"Nel {sg['minori_anni'][-1]} i minorenni denunciati o arrestati per {sing} sono stati {nf(sg['minori_n'][-1])}. Regione per regione."),
            ("../approfondimenti/carceri.html", "Chi è in carcere, per reato e cittadinanza", f"Il {nf1(car['pct'][-1])}% dei detenuti ha almeno {un} {sing} tra i reati."),
            ("../approfondimenti/processi.html", "Dal reato alla sentenza", "Quanto durano i processi, tribunale per tribunale (tutti i reati insieme)."),
            ("../#mappa", "La mappa dei capoluoghi", f"Nella home scegli «{D.get('vc_label') or D['nome']}» per vedere aumenti, cali e impennate città per città."),
        ]
    inter = "".join(f"""<li><a class="t" href="{u}">{escape(t_)}</a><span class="d">{escape(d)}</span></li>""" for u, t_, d in interni)
    fase = lambda f: f'<span class="fase-tag"><span>{t("Fase", "Stage")}</span> {f}</span>'  # noqa: E731
    f_den, f_pena, f_carc, f_ind = t("Denuncia", "Police report"), t("Pena", "Sentence"), t("Carcere", "Prison"), t("Indagine", "Investigation")
    src_istat = t("Fonte: ISTAT su dati del Ministero dell’Interno.", "Source: ISTAT, from Ministry of the Interior data.")
    sub_card = vitt_card = ""
    if T["sotto"]:
        resto = t(f" «{escape(altro_lab)}» è quello che resta togliendo dal totale le altre voci.", f" «{escape(altro_lab)}» is what remains when the other categories are subtracted from the total.") if altro else ""
        sub_card = f"""<article class="rt-card">
          <p class="rt-stage"><span>{fase(f_den)}</span><span>{Y[0]}–{Y[-1]}</span></p>
          <h3>{escape(X['sotto_titolo'])}</h3>
          <p class="rt-say" id="rt-sub-say"></p>
          <div class="rt-sm" id="rt-sub"></div>
          <p class="rt-src">{src_istat} {t("Ogni grafico ha la sua scala, che parte da zero.", "Each chart has its own scale, starting from zero.")}{resto}</p>
        </article>"""
    if V:
        nota = f'<p class="rt-say rt-say-2">{escape(X["vittime_nota"])}</p>' if X.get("vittime_nota") else ""
        vitt_card = f"""<article class="rt-card rt-side">
          <p class="rt-stage"><span>{fase(f_den)}</span><span>{V['anni'][0]}–{V['anni'][-1]}</span></p>
          <div class="rt-side-grid rt-side-top">
            <div>
              <h3>{escape(X.get('vittime_titolo') or t('Chi sono le vittime', 'Who the victims are'))}</h3>
              <p class="rt-big" id="rt-vitt-big"></p>
              <p class="rt-say" id="rt-vitt-say"></p>{nota}
              <ul class="rt-key"><li><i style="background:var(--fall)"></i>{t("donne", "women")}</li><li><i style="background:var(--mid)"></i>{t("uomini", "men")}</li></ul>
            </div>
            <div class="rt-chart" id="rt-vitt"></div>
          </div>
          <p class="rt-src">{t(f"Fonte: ISTAT su dati del Ministero dell’Interno, vittime dei delitti registrati dalle forze di polizia, per sesso ed età. In questa tavola l’ultimo anno è il {V['anni'][-1]}.", f"Source: ISTAT, from Ministry of the Interior data, victims of crimes recorded by the police, by sex and age. In this table the latest year is {V['anni'][-1]}.")}</p>
        </article>"""
    segn_key = (f'<ul class="rt-key"><li><i style="background:var(--fall)"></i>{t("minorenni", "minors")}</li><li><i style="background:var(--mid)"></i>{t("maggiorenni", "adults")}</li>'
                + (f'<li><i class="hatch"></i>{sg["anni"][-1]}: {t("tutte, senza divisione per età", "all, not split by age")}</li>' if sg["minori"][-1] is None else "") + "</ul>")
    metodo_1 = t(f"{Art} {escape(nome)} {den} sono quell{g('e', 'i')} che le forze di polizia hanno comunicato alla magistratura. Vengono dalla banca dati SDI del Ministero dell’Interno, elaborata dall’ISTAT, per gli anni dal {Y[0]} al {Y[-1]}; i numeri del {Y[-1]} sono uguali a quelli del Ministero (file INT 00062).{f' Le voci sono quelle che l’ISTAT pubblica; «{escape(altro_lab)}» comprende {escape(altro_note)}.' if altro else ''} {escape(X.get('metodo_denunce', ''))}",
                 f"{escape(Conta)} {den_en} are those that the police passed on to the judicial authorities. They come from the Ministry of the Interior’s SDI database, processed by ISTAT, for the years {Y[0]} to {Y[-1]}; the {Y[-1]} figures match the Ministry’s (file INT 00062).{f' The categories are those that ISTAT publishes; «{escape(altro_lab)}» covers {escape(altro_note)}.' if altro else ''} {escape(X.get('metodo_denunce', ''))}")
    metodo_2 = t(f"I valori per provincia sono quelli pubblicati dall’ISTAT{f', e la carta mostra la loro media negli anni {periodo}' if km > 1 else ''}. Le persone denunciate o arrestate sono «segnalazioni»: chi è denunciato per reati diversi compare una volta per ciascuno.{' Le vittime sono quelle dei delitti registrati dalle forze di polizia, divise per sesso ed età dall’ISTAT.' if V else ''}",
                 f"The province figures are those published by ISTAT{f', and the map shows their average over {periodo}' if km > 1 else ''}. People reported or arrested are «records»: someone reported for different offences appears once for each.{' The victims are those of crimes recorded by the police, split by sex and age by ISTAT.' if V else ''}")
    metodo_3 = t(f"Procure, imputati e condanne vengono dalle tavole ISTAT della giustizia penale, che per tipo di reato arrivano al {gy}. {escape(X['metodo_giust'])} Le decisioni del pubblico ministero riguardano i procedimenti con un indagato chiusi nell’anno; le condanne sono quelle diventate definitive nell’anno, anche per fatti di anni prima.{f' Nel {salto[0]} le condanne aumentano per molti reati rispetto agli anni vicini, e l’ISTAT non dice perché.' if salto else ''}",
                 f"The figures on prosecutors, defendants and convictions come from ISTAT’s criminal justice tables, which go up to {gy} by type of crime. {escape(X['metodo_giust'])} The public prosecutor’s decisions concern proceedings with a suspect closed during the year; convictions are those that became final during the year, including for offences from earlier years.{f' In {salto[0]} convictions rise for many crimes compared with the years around it, and ISTAT does not say why.' if salto else ''}")
    metodo_4 = t(f"I detenuti sono gli adulti in carcere a fine anno con almeno {un} {escape(sing)} tra i reati per cui sono detenuti. Chi è in carcere per più reati conta in ognuno. Il confronto europeo usa i dati Eurostat del {e.get('anno', '')} e il valore di metà classifica (la mediana) dei paesi dell’Unione che hanno il dato. {escape(X.get('metodo_ue', ''))}",
                 f"People in prison are the adults held at the end of the year with at least {escape(uno)} among the offences they are held for. People held for several offences count under each one. The European comparison uses Eurostat data for {e.get('anno', '')} and the median of the EU countries that have the figure. {escape(X.get('metodo_ue', ''))}")
    metodo_5 = t(f"I dati e lo script che li costruisce (scripts/build_reati.py) sono nel repository dell’Atlante. Aggiornato con i dati disponibili al {data_it(D['meta']['built'])}.",
                 f"The data and the script that builds them (scripts/build_reati.py) are in the Atlante’s repository. Updated with the data available on {data_en(D['meta']['built'])}.")

    body = f"""<main id="app">
  <section class="dd-head rt-head" aria-labelledby="rt-title">
    <div class="wrap">
      <p class="dd-crumb"><a href="./">{t("Reato per reato", "Crime by crime")}</a> · {escape(X['titolo'])}</p>
      <div class="rt-top">
        <div>
          <h1 id="rt-title">{escape(X['titolo'])}<span class="rt-h1-sub">{escape(X['sotto'])}</span></h1>
          <p class="dek">{escape(X['dek'])}</p>
        </div>
        {search(en, "Furto, truffa, droga…", "Theft, fraud, drugs…")}
      </div>
    </div>
  </section>

  <nav class="rt-toc" aria-label="{t("In questa pagina", "On this page")}"><div class="wrap"><ol>
    {t('<li><a href="#dove">Dove</a></li><li><a href="#tempo">Negli anni</a></li><li><a href="#pene">Le pene</a></li><li><a href="#processo">Dalla denuncia al processo</a></li><li><a href="#europa">In Europa</a></li><li><a href="#approfondire">Per saperne di più</a></li>', '<li><a href="#dove">Where</a></li><li><a href="#tempo">Over the years</a></li><li><a href="#pene">Sentences</a></li><li><a href="#processo">From report to trial</a></li><li><a href="#europa">In Europe</a></li><li><a href="#approfondire">Further reading</a></li>')}
  </ol></div></nav>

  <div id="rt-dash" data-reato="{rid}"{f' data-verbo="{escape(X["verbo"])}"' if X.get("verbo") else ""}>
  <section class="block" id="dove" aria-labelledby="dove-title">
    <div class="wrap">
      <header><div class="kicker">{t("Dove", "Where")}</div><h2 id="dove-title">{escape(X.get('dove_titolo') or t('Dove si denunciano più ' + nome, f'Where the most {conta} are {den_en}'))}</h2><p class="dek">{escape(X['dove_dek'])}</p></header>
      <div class="rt-grid">
        <article class="rt-card">
          <p class="rt-stage"><span>{t("Provincia per provincia", "Province by province")}</span><span>{periodo}</span></p>
          <h3>{t(f"{escape(D['nome'])} {den} ogni 100.000 abitanti{', media all’anno' if km > 1 else ''}", f"{escape(Conta)} {den_en} per 100,000 residents{', yearly average' if km > 1 else ''}")}</h3>
          <p class="rt-say" id="rt-map-say"></p>
          <div class="rt-mapgrid">
            <div><div class="rt-map" id="rt-map"></div><div class="rt-legend" id="rt-map-legend"></div></div>
            <div class="rt-stack">
              <div><h4>{t(f"Le dieci province con più {escape(nome)}", f"The ten provinces with the most {escape(conta)}")}</h4><ol class="rt-rank" id="rt-prov-top"></ol></div>
              <div><h4>{t(f"Le dieci con meno {escape(nome)}", f"The ten with the fewest {escape(conta)}")}</h4><ol class="rt-rank" id="rt-prov-bot"></ol></div>
            </div>
          </div>
          <p class="rt-src">{t("Fonte: ISTAT. La linea tratteggiata è la media italiana. In Sardegna i dati sono divisi nelle quattro province storiche.", "Source: ISTAT. The dashed line is the Italian average. In Sardinia the data are split into the four historical provinces.")}{t(f" In molte province i casi sono pochi e cambiano molto da un anno all’altro, quindi la carta mostra la media annua del {periodo}.", f" In many provinces the cases are few and vary a lot from year to year, so the map shows the yearly average for {periodo}.") if km > 1 else ""}</p>
        </article>
      </div>
    </div>
  </section>

  <section class="block" id="tempo" aria-labelledby="tempo-title">
    <div class="wrap">
      <header><div class="kicker">{t("Negli anni", "Over the years")}</div><h2 id="tempo-title">{t(f"{Art} {escape(nome)} {den} dal {Y[0]} al {Y[-1]}", f"{escape(Conta)} {den_en} from {Y[0]} to {Y[-1]}")}</h2></header>
      <div class="rt-grid">
        <article class="rt-card rt-side">
          <p class="rt-stage"><span>{fase(f_den)}</span><span>{Y[0]}–{Y[-1]}</span></p>
          <div class="rt-side-grid rt-side-top">
            <div>
              <h3>{t("Quante se ne denunciano ogni anno", f"How many are {den_en} each year")}</h3>
              <p class="rt-say" id="rt-trend-say"></p>
            </div>
            <div class="rt-chart" id="rt-trend"></div>
          </div>
          <p class="rt-src">{src_istat} {t("La fascia grigia segna il 2020 e il 2021, gli anni del Covid.", "The grey band marks 2020 and 2021, the Covid years.")}</p>
        </article>
        {sub_card}{vitt_card}
      </div>
    </div>
  </section>

  <section class="block" id="pene" aria-labelledby="pene-title">
    <div class="wrap">
      <header><div class="kicker">{t("Le pene", "Sentences")}</div><h2 id="pene-title">{escape(X['pene_titolo'])}</h2></header>
      <div class="rt-grid">
        <article class="rt-card">
          <p class="rt-stage"><span>{t("La legge", "The law")}</span><span>{t("oggi", "today")}</span></p>
          <div class="rt-side-grid rt-side-top rt-half">
            <div class="rt-law-left">
              <h3>{t("Che cosa dice il codice penale", "What the Criminal Code says")}</h3>
              <div class="rt-law-def">{cose}</div>
              <p class="rt-small rt-law-note">{escape(X['legge_note'])}</p>
            </div>
            <ul class="rt-law">{legge}</ul>
          </div>
          <p class="rt-src">{t("Fonte: ", "Source: ")}{escape(X['legge_fonte'])}</p>
        </article>
        <article class="rt-card rt-side">
          <p class="rt-stage"><span>{fase(f_pena)}</span><span>{C['anni'][-1]}</span></p>
          <div class="rt-side-grid rt-side-top">
            <div>
              <h3>{t("Le pene date dai giudici", "Sentences handed down by judges")}</h3>
              <p class="rt-big" id="rt-pena-big"></p>
              <p class="rt-say" id="rt-pena-say"></p>
              {f'<p class="rt-say rt-say-2">{escape(X["pena_nota"])}</p>' if X.get("pena_nota") else ""}
            </div>
            <div class="rt-chart" id="rt-pena"></div>
          </div>
          <p class="rt-src">{t(f"Fonte: ISTAT, condannati con sentenza definitiva. Se la sentenza riguarda più reati, la pena è quella complessiva. L’ISTAT pubblica le condanne divise per reato fino al {C['anni'][-1]}.", f"Source: ISTAT, people with a final conviction. If a ruling covers several crimes, the sentence is the overall one. ISTAT publishes convictions by crime up to {C['anni'][-1]}.")}</p>
        </article>
        <article class="rt-card rt-side">
          <p class="rt-stage"><span>{fase(f_carc)}</span><span>{car['anni'][0]}–{car['anni'][-1]}</span></p>
          <div class="rt-side-grid">
            <div>
              <h3>{t(f"Quante persone sono in carcere per {un} {escape(sing)}", f"How many people are in prison for {escape(per)}")}</h3>
              <p class="rt-big" id="rt-carc-big"></p>
              <p class="rt-say" id="rt-carc-say"></p>
            </div>
            <div class="rt-chart" id="rt-carc"></div>
          </div>
          <p class="rt-src">{t("Fonte: ISTAT su dati del Dipartimento dell’amministrazione penitenziaria. Detenuti adulti presenti al 31 dicembre.", "Source: ISTAT, from Department of Prison Administration data. Adults in prison on 31 December.")}</p>
        </article>
      </div>
    </div>
  </section>

  <section class="block" id="processo" aria-labelledby="proc-title">
    <div class="wrap">
      <header><div class="kicker">{t("Dalla denuncia al processo", "From report to trial")}</div><h2 id="proc-title">{t("Chi viene denunciato e che cosa succede dopo", "Who is reported and what happens next")}</h2></header>
      <div class="rt-caveat"><p>{t(f"Ogni riquadro conta una cosa diversa ({escape(nome)}, persone, casi giudiziari) e spesso in un anno diverso, quindi i numeri non si possono mettere in fila uno dopo l’altro. Per i dati delle procure divisi per reato, l’ultimo anno pubblicato dall’ISTAT è il {gy}.", f"Each panel counts something different ({escape(conta)}, people, court cases), often in a different year, so the numbers cannot be lined up one after the other. For prosecutor data by crime, the latest year ISTAT has published is {gy}.")}</p></div>
      <div class="rt-grid">
        {card("w6 pair", fase(f_den), f"{noto['anni'][0]}–{noto['anni'][-1]}", t(g("Di quante", "Di quanti") + " si conosce l’autore", "How many have a known offender"), '<p class="rt-big" id="rt-noto-big"></p><p class="rt-say" id="rt-noto-say"></p><div class="rt-chart rt-foot" id="rt-noto"></div>', t("Fonte: ISTAT, delitti di cui si è scoperto l’autore.", "Source: ISTAT, crimes for which the offender was identified."))}
        {card("w6 pair", fase(f_den), f"{sg['anni'][0]}–{sg['anni'][-1]}", t("Le persone denunciate o arrestate", "People reported or arrested"), '<p class="rt-big" id="rt-segn-big"></p><p class="rt-say" id="rt-segn-say"></p>' + segn_key + '<div class="rt-chart rt-foot" id="rt-segn"></div>', t(f"Fonte: ISTAT fino al {sg['anni'][-2]}, Ministero dell’Interno per il {sg['anni'][-1]}. Per il {sg['anni'][-1]} c’è solo il totale, perché i minorenni non sono ancora pubblicati.", f"Source: ISTAT up to {sg['anni'][-2]}, Ministry of the Interior for {sg['anni'][-1]}. For {sg['anni'][-1]} there is only the total, because the figures for minors are not yet published."))}
        <article class="rt-card rt-side">
          <p class="rt-stage"><span>{fase(f_ind)}</span><span>{gy}</span></p>
          <div class="rt-side-grid rt-side-top rt-narrow">
            <div>
              <h3>{t("Che cosa decide il pubblico ministero", "What the public prosecutor decides")}</h3>
              <p class="rt-big" id="rt-proc-big"></p>
              <p class="rt-say" id="rt-proc-say"></p>
            </div>
            <div id="rt-proc"></div>
          </div>
          <p class="rt-src">{t("Fonte: ISTAT, procedimenti con un indagato chiusi dal pubblico ministero, e imputati per tipo di reato. Un procedimento può riguardare più persone.", "Source: ISTAT, proceedings with a suspect closed by the public prosecutor, and defendants by type of crime. One proceeding can involve several people.")}</p>
        </article>
      </div>
    </div>
  </section>

  <section class="block" id="europa" aria-labelledby="eu-title">
    <div class="wrap">
      <header><div class="kicker">{t("In Europa", "In Europe")}</div><h2 id="eu-title">{t("L’Italia e gli altri paesi dell’Unione", "Italy and the other EU countries")}</h2><p class="dek">{escape(X.get('eu_dek') or t(f"{Art} {nome} registrat{g('e', 'i')} dalla polizia ogni 100.000 abitanti, secondo Eurostat. Ogni paese conta i reati con regole proprie, e una differenza di pochi punti non vuol dire molto.", f"{Conta} recorded by the police per 100,000 residents, according to Eurostat. Each country counts crimes by its own rules, and a difference of a few points means little."))}</p></header>
      <div class="rt-grid">
        <article class="rt-card">
          <p class="rt-stage"><span>{t("Paese per paese", "Country by country")}</span><span>{e.get('anno', '')}</span></p>
          <h3>{t("Dove si trova l’Italia", "Where Italy stands")}</h3>
          <p class="rt-say" id="rt-eu-say"></p>
          <ol class="rt-rank rt-cols" id="rt-eu-rank"></ol>
          <p class="rt-src">{t("Fonte: Eurostat. La linea tratteggiata è il valore di metà classifica: metà dei paesi sta sopra, metà sotto. ", "Source: Eurostat. The dashed line is the median: half of the countries are above it, half below. ")}{escape(eu_nota)}</p>
        </article>
      </div>
    </div>
  </section>
  </div>

  <section class="block" id="approfondire" aria-labelledby="more-title">
    <div class="wrap">
      <header><div class="kicker">{t("Per saperne di più", "Further reading")}</div><h2 id="more-title">{t("Ricerche, dati e altre pagine", "Studies, data and other pages")}</h2></header>
      <div class="rt-more">
        <div><h3>{t("Tre ricerche da leggere", "Three studies to read")}</h3><ol>{ric}</ol></div>
        <div><h3>{t("Altre fonti di dati", "Other data sources")}</h3><ul>{fonti}</ul></div>
        <div><h3>{t("Nell’Atlante", "In the Atlante")}</h3><ul>{inter}</ul></div>
      </div>
      <details class="rt-metodo"><summary>{t("Metodo e fonti", "Methods and sources")}</summary><div class="rt-metodo-body">
        <p>{metodo_1}</p>
        <p>{metodo_2}</p>
        <p>{metodo_3}</p>
        <p>{metodo_4}</p>
        <p>{metodo_5}</p>
      </div></details>
    </div>
  </section>
</main>
"""
    return body


def page_index(idx, en=False):
    t = (lambda i, e: e) if en else (lambda i, e: i)  # noqa: E731
    pronti = sorted({r["id"] for r in idx if r["id"]})
    n, k = len(idx), len(pronti)
    return f"""<main id="app">
  <section class="dd-head rt-head" aria-labelledby="rt-title">
    <div class="wrap">
      <p class="dd-crumb"><a href="../">Atlante della Sicurezza</a> · {t("Reato per reato", "Crime by crime")}</p>
      <h1 id="rt-title">{t("Reato per reato", "Crime by crime")}<span class="rt-h1-sub">{t("Cerca un reato e trova dove se ne denunciano di più in Italia, come è cambiato negli anni, che pene prevede la legge e che cosa decidono procure e giudici.", "Search for a crime and find where in Italy it is reported most, how it has changed over the years, what sentences the law sets and what prosecutors and judges decide.")}</span></h1>
      <div class="rt-index-search">{search(en, "Rapina, furto in casa, truffa…", "Robbery, burglary, fraud…")}</div>
    </div>
  </section>
  <section class="block" aria-labelledby="all-title">
    <div class="wrap">
      <header><div class="kicker">{t("Tutti i reati", "All crimes")}</div><h2 id="all-title">{t(f"{n} reati, {k} {'scheda pronta' if k == 1 else 'schede pronte'}", f"{n} crimes, {k} {'page ready' if k == 1 else 'pages ready'}")}</h2><p class="dek">{t("Per ogni reato, le denunce dell’ultimo anno in Italia e come sono cambiate. Le schede si aggiungono una alla volta.", "For each crime, the reports in the latest year in Italy and how they have changed. Pages are added one at a time.")}</p></header>
      <div class="rt-groups" id="rt-tiles"></div>
    </div>
  </section>
</main>
"""


def lingua(mast, href):
    """Il tasto della lingua porta alla pagina gemella nell'altra lingua."""
    mast, n = re.subn(r'(<a class="bar-lang" href=")[^"]*(")', rf"\g<1>{href}\2", mast)
    if n != 1:
        raise SystemExit("make_reati_pages: nella testata non trovo il tasto della lingua (bar-lang)")
    return mast


def write_all():
    with open(os.path.join(ROOT, "data", "reati", "index.json"), encoding="utf-8") as f:
        idx = json.load(f)["reati"]
    lab_en = {r["vc"]: r["en"]["label"] for r in idx}
    for en in (False, True):
        gtag, fonts, vcss, mast, foot = chrome(en)
        out = os.path.join(ROOT, "en", "reati") if en else os.path.join(ROOT, "reati")
        gemella = "../../reati/" if en else "../en/reati/"
        os.makedirs(out, exist_ok=True)
        for rid, X in (TESTI_EN if en else TESTI).items():
            with open(os.path.join(ROOT, "data", "reati", rid + ".json"), encoding="utf-8") as f:
                D = json.load(f)
            html = head(X["seo"], X["descr"], f"reati/{rid}.html", en, gtag, fonts, vcss) + lingua(mast, gemella + rid + ".html") + "\n" + page_reato(rid, X, D, en, lab_en) + "\n" + foot + "</body>\n</html>\n"
            with open(os.path.join(out, rid + ".html"), "w", encoding="utf-8") as f:
                f.write(html)
        titolo = "Crime by crime" if en else "Reato per reato"
        descr = ("Search for a crime and find its numbers in Italy: reports, where it happens, people reported, prosecutors, convictions, prison and Europe." if en
                 else "Cerca un reato e trova i suoi numeri in Italia: denunce, territorio, persone denunciate, procure, condanne, carcere ed Europa.")
        html = head(titolo, descr, "reati/", en, gtag, fonts, vcss) + lingua(mast, gemella) + "\n" + page_index(idx, en) + "\n" + foot + "</body>\n</html>\n"
        with open(os.path.join(out, "index.html"), "w", encoding="utf-8") as f:
            f.write(html)
    print(f"scritte reati/ e en/reati/: l'indice e {len(TESTI)} schede per lingua")


if __name__ == "__main__":
    write_all()
