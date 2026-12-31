#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Controlla il RIAGGANCIO DELL'EDIZIONE: che la sagra dell'anno prossimo aggiorni
la pagina di quest'anno invece di aprirne una nuova che riparte da zero.

PERCHE' ESISTE (30/08/2026). Lo slug e' evergreen apposta - slug_evento toglie
l'anno e il numero di edizione - ma si ricava dal NOME, e il nome lo riscrive
ogni anno chi compila il foglio. Basta che la coda "- Pro Loco Grondona" ci sia
un anno e manchi l'altro, e l'indirizzo cambia: sul registro del 30/08/2026 sono
107 nomi su 412 a portare quella coda, e fra le 40 schede piu' visitate sono 5 -
ma dentro ci sono la prima pagina del sito (Grondona, 490 clic) e la quarta per
impressioni nelle AI features (Belforte, 265). C'era anche un buco in cifre: il
numero di edizione in numeri ROMANI ("XXVII Sagra delle Trofie al Pesto") non
veniva tolto affatto.

Le sette cose che questo script tiene ferme:
  1. il ROMANO in testa al nome esce dallo slug, e la XXVIII aggiorna la XXVII;
  2. un romano che NON e' un numero di edizione resta ("Settembre II"), e cosi'
     le preposizioni che sono romani validi ("Il", "Di", "Mi");
  3. il RIAGGANCIO: nome scritto diversamente, stesso comune, stesso periodo ->
     stessa pagina;
  4. la PRUDENZA: due candidati non si scelgono, si apre una pagina nuova (che
     e' quello che succederebbe comunque senza tutto questo);
  5. il CONFINE: un evento diverso nello stesso comune non viene mai
     agganciato, e nemmeno lo stesso nome a sei mesi di distanza;
  6. la PRECEDENZA: uno slug gia' preso da un altro evento della stessa run non
     si ruba - e' la guardia sui sotto-eventi della stessa manifestazione;
  7. l'INVARIANTE SUL REGISTRO VERO: simulando i nomi del 2027 su tutte le
     schede, gli agganci SBAGLIATI devono essere ZERO. E' l'unica proprieta'
     che conta davvero: una URL nuova e' una perdita, una pagina scritta sopra
     quella di un altro evento e' un danno.

Uso:
    python scripts/prova_riaggancio.py

Esce 0 se tutto torna, 1 al primo controllo che salta. Non tocca il sito: il
registro vero si legge e basta.
"""
import datetime
import glob
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import genera_eventi as g

if hasattr(sys.stdout, "buffer"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

errori = []


def ok(cond, testo, extra=""):
    print(("  ok  " if cond else "  NO  ") + testo + (f"   [{extra}]" if extra and not cond else ""))
    if not cond:
        errori.append(testo)


def rec(nome, citta, di, **kw):
    d = datetime.datetime.strptime(di, "%d/%m/%Y").date()
    r = {'nome': nome, 'citta': citta, 'di': di, 'd_start': d.isoformat()}
    r.update(kw)
    return r


def ev(nome, citta, di):
    return {'nome': nome, 'citta': citta, 'd_start': datetime.datetime.strptime(di, "%d/%m/%Y").date()}


print("\n1. Il numero di edizione romano esce dallo slug")
s26 = g.slug_evento(ev("XXVII Sagra delle Trofie al Pesto", "Belforte Monferrato", "26/08/2026"))
s27 = g.slug_evento(ev("XXVIII Sagra delle Trofie al Pesto", "Belforte Monferrato", "25/08/2027"))
ok(s26 == s27, "XXVII e XXVIII danno lo stesso slug", f"{s26} != {s27}")
ok("xxvii" not in s26, "il numero romano non finisce nell'indirizzo", s26)

print("\n2. Un romano che non e' un numero di edizione resta dov'e'")
for nome, pezzo in [("A Calosso Museo e Dintorni - Settembre II", "settembre-ii"),
                    ("Il Borgo Diventa Osteria", "il-borgo"),
                    ("Di Vino in Vino", "di-vino"),
                    ("Mi Ci Vedo", "mi-ci-vedo")]:
    sl = g.slug_evento(ev(nome, "Calosso", "05/09/2026"))
    ok(pezzo in sl, f"\"{nome}\" tiene il suo inizio", sl)

print("\n3. Il riaggancio riconosce l'edizione dopo col nome riscritto")
reg = {
    "sagra-della-capra-e-della-fersulla-pro-loco-grondo-grondona":
        rec("Sagra della Capra e della Fersulla - Pro Loco Grondona", "Grondona", "22/08/2026"),
}
nuovo = ev("41ª Sagra della Capra e della Fersulla 2027", "Grondona", "21/08/2027")
cand = g.candidati_edizione(nuovo, reg, set())
ok(cand == ["sagra-della-capra-e-della-fersulla-pro-loco-grondo-grondona"],
   "senza la coda dell'organizzatore ritrova la sua pagina", str(cand))

print("\n3b. Il link segue la pagina riagganciata (31/10/2026: il 404 di Racconigi)")
vero_carica, vero_ha_pagina = g.carica_registro, g.ha_pagina
vecchia = "una-serata-tutta-per-voi-anima-bimbi-carezza-racconigi"
g.carica_registro = lambda: {vecchia: rec("Una Serata Tutta per Voi - Anima Bimbi / CàRezza",
                                          "Racconigi", "14/11/2026")}
g.ha_pagina = lambda _e: True
serata = dict(ev("Una Serata Tutta per Voi con Anima Bimbi - CàRezza", "Racconigi", "14/11/2026"))
ok(g.slug_evento(serata) != vecchia, "prima del riaggancio lo slug e' quello del nome nuovo")
g.prepara_riagganci([serata])
ok(g.slug_evento(serata) == vecchia, "dopo, il link porta alla pagina che esiste", g.slug_evento(serata))
ok(vecchia in g.aggiorna_registro([serata])[0], "e la scheda si scrive allo stesso indirizzo")
# genera_luoghi.py e' un altro processo: parte con la mappa vuota e ha solo il
# registro (28/12/2026: due 404 nella riga della biblioteca di Bra).
reg_dopo = g.aggiorna_registro([serata])[0]
g._SLUG_RIAGGANCIATI.clear()
g.riagganci_dal_registro(reg_dopo)
ok(g.slug_evento(serata) == vecchia, "anche chi gira dopo, col solo registro, linka la pagina che esiste",
   g.slug_evento(serata))
g._SLUG_RIAGGANCIATI.clear()
nome_nuovo = g.slug_evento(serata)
g.riagganci_dal_registro(dict(reg_dopo, **{nome_nuovo: dict(serata)}))
ok(g.slug_evento(serata) == nome_nuovo, "ma se la pagina col nome nuovo esiste, il link resta li'",
   g.slug_evento(serata))
g.carica_registro, g.ha_pagina = vero_carica, vero_ha_pagina
g._SLUG_RIAGGANCIATI.clear()

print("\n4. Due candidati: non si sceglie")
reg_amb = {
    "apertura-stand-gastronomico-con-shary-band-rocchetta-tanaro":
        rec("Apertura Stand Gastronomico con Shary Band", "Rocchetta Tanaro", "14/08/2026"),
    "apertura-stand-gastronomico-e-shary-band-rocchetta-tanaro":
        rec("Apertura Stand Gastronomico e Shary Band", "Rocchetta Tanaro", "14/08/2026"),
}
cand = g.candidati_edizione(ev("Apertura Stand Gastronomico con Shary Band 2027",
                               "Rocchetta Tanaro", "13/08/2027"), reg_amb, set())
ok(len(cand) == 2, "i due candidati si vedono tutti e due", str(cand))

print("\n5. Il confine: cosa NON si aggancia")
reg_altro = {
    "sagra-della-trippa-novi-ligure": rec("Sagra della Trippa", "Novi Ligure", "20/08/2026"),
    "sagra-della-zucca-castelletto-monferrato": rec("Sagra della Zucca", "Castelletto Monferrato", "20/08/2026"),
}
ok(g.candidati_edizione(ev("Sagra del Raviolo", "Novi Ligure", "20/08/2027"), reg_altro, set()) == [],
   "un evento diverso nello stesso comune non si aggancia")
ok(g.candidati_edizione(ev("Sagra della Trippa", "Castelletto Monferrato", "20/08/2027"), reg_altro, set()) == [],
   "lo stesso nome in un altro comune non si aggancia")
ok(g.candidati_edizione(ev("Sagra della Trippa", "Novi Ligure", "20/02/2027"), reg_altro, set()) == [],
   "lo stesso nome a sei mesi di distanza non si aggancia")
ok(g.candidati_edizione(ev("Sagra della Trippa", "Novi Ligure", "28/08/2027"), reg_altro, set()) != [],
   "ma un weekend piu' in la' si")
reg_rit = {"x": rec("Sagra della Trippa", "Novi Ligure", "20/08/2026", ritirata=True),
           "y": rec("Sagra del Bollito", "Novi Ligure", "20/08/2026", spostata="z")}
ok(g.candidati_edizione(ev("Sagra della Trippa", "Novi Ligure", "20/08/2027"), reg_rit, set()) == [],
   "una pagina ritirata o spostata non si riusa")

print("\n6. Uno slug gia' preso in questa run non si ruba")
cand = g.candidati_edizione(ev("41ª Sagra della Capra e della Fersulla 2027", "Grondona", "21/08/2027"),
                            reg, {"sagra-della-capra-e-della-fersulla-pro-loco-grondo-grondona"})
ok(cand == [], "lo slug rivendicato da un altro evento resta suo", str(cand))

print("\n7. Sul registro vero: zero agganci sbagliati coi nomi del 2027")
ROOT = g.ROOT
vero = json.load(open(os.path.join(ROOT, "data", "pagine-evento.json"), encoding="utf-8"))
# Le pagine ritirate e quelle spostate restano fuori dalla simulazione, come
# restano fuori dai candidati: non sono pagine da aggiornare, sono cartelli. Ed
# e' un caso vero, non teorico - il foglio ha avuto due righe per lo stesso
# laboratorio a Crissolo, una delle due ritirata: la sua edizione 2027 va sulla
# gemella viva, ed e' la cosa giusta, non un aggancio sbagliato.
schede = {s: r for s, r in vero.items()
          if isinstance(r, dict) and r.get('nome') and r.get('di')
          and not r.get('ritirata') and not r.get('spostata')}


def nome_2027(n):
    n = re.sub(r'\b2026\b', '2027', n)
    n = re.sub(r'(?<!\w)(\d+)\s*([°ºª^])', lambda m: f"{int(m.group(1)) + 1}{m.group(2)}", n)
    return g.ORGANIZZATORE_RE.sub('', n).strip(' -–—')


uguali = giusti = ambigui = sbagliati = persi = 0
esempi_sbagliati = []
for slug, r in schede.items():
    n2 = nome_2027(r['nome'])
    d = datetime.datetime.strptime(r['di'], "%d/%m/%Y").date()
    try:
        d2 = d.replace(year=d.year + 1) + datetime.timedelta(days=4)
    except ValueError:
        continue
    e2 = {'nome': n2, 'citta': r.get('citta'), 'd_start': d2}
    if g.slug_evento(e2) == slug:
        uguali += 1
        continue
    cand = g.candidati_edizione(e2, schede, set())
    if len(cand) == 1 and cand[0] == slug:
        giusti += 1
    elif len(cand) == 1:
        sbagliati += 1
        esempi_sbagliati.append((r['nome'], cand[0]))
    elif cand:
        ambigui += 1
    else:
        persi += 1
print(f"     {len(schede)} schede: slug identico {uguali}, riagganciate {giusti}, "
      f"ambigue {ambigui}, pagina nuova {persi}, SBAGLIATE {sbagliati}")
for n, c in esempi_sbagliati[:5]:
    print(f"       \"{n[:44]}\" -> {c}")
ok(sbagliati == 0, "nessuna edizione scrive sulla pagina di un altro evento")
ok(uguali + giusti >= 0.9 * len(schede),
   "almeno il 90% delle schede sopravvive a un nome riscritto",
   f"{uguali + giusti}/{len(schede)}")

print("\n8. Il doppione RISCRITTO si vede nel log")
import contextlib


def doppioni(righe):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        g._doppioni_riscritti([dict(r, riga=0) for r in righe], {})
    return buf.getvalue()


stessa_sera = [ev("Apertura Stand Gastronomico con Shary Band - Pro Loco", "Rocchetta Tanaro", "14/08/2026"),
               ev("Apertura Stand Gastronomico e Shary Band - Pro Loco", "Rocchetta Tanaro", "14/08/2026")]
ok("1 coppie" in doppioni(stessa_sera),
   "lo stesso volantino letto due volte in due modi diventa un avviso")
ok(doppioni([ev("Sagra della Trippa", "Novi Ligure", "20/08/2026"),
             ev("Sagra del Raviolo", "Novi Ligure", "20/08/2026")]) == "",
   "due eventi diversi nello stesso giorno non sono un doppione")
ok(doppioni([ev("I Giovedì in Biblioteca", "Casalnoceto", "06/08/2026"),
             ev("I Giovedì in Biblioteca", "Casalnoceto", "13/08/2026")]) == "",
   "una ricorrenza non e' un doppione: cambia la data")
# La finestra qui e' zero giorni apposta: due serate diverse della stessa sagra
# hanno lo stesso nome e non vanno unite.
ok(doppioni([ev("Apertura Stand Gastronomico con Shary Band", "Rocchetta Tanaro", "14/08/2026"),
             ev("Apertura Stand Gastronomico e Luigi Gallia", "Rocchetta Tanaro", "15/08/2026")]) == "",
   "due serate della stessa sagra restano due serate")

print("\n9. Una festa con la storia tiene la sua pagina, comunque la si chiami")
# contenuti/storie-eventi/: la Lachera di Rocca Grimalda (28/12/2026).
FISSO = "carnevale-rocca-grimalda"
g.ha_pagina = lambda _e: True
reg_lac = {FISSO: rec("Carnevale Rocca Grimalda 2027", "Rocca Grimalda", "30/01/2027")}
SFILATA = "Sfilata di Carnevale - Lachera dei bambini"


def dove_scrive(*righe):
    _m, ria, _a = g._migliori_e_riagganci([ev(n, c, d) for n, c, d in righe], reg_lac)
    return {n: v for _s, v, n, _v in ria}


for nome in ("La Lachera - Carnevale di Rocca Grimalda 2027", "Lachera 2028",
             "Carnevale Storico della Lachera"):
    esito = dove_scrive((nome, "Rocca Grimalda", "19/02/2028"), (SFILATA, "Rocca Grimalda", "20/02/2028"))
    ok(esito == {nome: FISSO}, f"\"{nome}\" scrive sulla pagina della Lachera", str(esito))
ok(FISSO not in dove_scrive(("Lachera 2028", "Ovada", "19/02/2028")).values(), "in un altro comune no")
ok(FISSO not in dove_scrive(("Lachera d'estate", "Rocca Grimalda", "10/07/2028")).values(), "fuori stagione no")
ok(FISSO not in dove_scrive((SFILATA, "Rocca Grimalda", "20/02/2028")).values(),
   "la sfilata dei bambini tiene la sua")
ok(FISSO not in dove_scrive(("Lachera - il rogo", "Rocca Grimalda", "19/02/2028"),
                            ("Lachera - le danze", "Rocca Grimalda", "20/02/2028")).values(),
   "due righe che le somigliano: non si sceglie")
n_file = len([f for f in os.listdir(g.STORIE_DIR) if f.endswith(".json")])
ok(len(g.storie_eventi()) == n_file, "tutti i file delle storie si leggono")
for s_, st in g.storie_eventi().items():
    # Il file puo' nascere prima della riga sul foglio: allora la scheda non c'e' ancora.
    ok(s_ not in vero or g._key(vero[s_].get('citta')) == g._key(st['citta']),
       f"la storia {s_} sta sulla scheda del suo comune")
    ok(g.esc(st["titolo"]) in g.blocco_storia(s_), f"la storia {s_} si stampa")
    ok(len(st["titolo_seo"].replace("{anno}", "2027")) + 7 <= 66, f"il titolo di {s_} sta nei risultati")
    altre = [x for x, r in vero.items() if x != s_ and r.get('d_start') and g._e_la_festa(
        dict(r, d_start=datetime.date.fromisoformat(r['d_start'])), st)]
    ok(not altre, f"nel registro vero nessun altro evento passa per {s_}", str(altre[:3]))
# Gelindo: scheda corta ma con la storia, quindi in indice; e la pagina fissa.
GEL = "gelindo-la-divota-cumedia-alessandria"
if GEL in vero:
    ok(g.merita_indice(dict(vero[GEL], slug=GEL)), "il Gelindo di Alessandria va in Google")
ok(g.e_gelindo(ev("Gelindo ritorna", "Asti", "20/12/2027")), "un Gelindo di dicembre si riconosce")
ok(not g.e_gelindo(ev("Cena da Gelindo", "Asti", "20/07/2027")), "un Gelindo di luglio no")
for quando, righe in ((datetime.date(2027, 1, 2), [dict(ev("Gelindo", "Alessandria", "09/01/2027"),
                                                      d_end=datetime.date(2027, 1, 9), prov="AL",
                                                      categoria="Teatro")]),
                      (datetime.date(2027, 6, 1), [])):
    sp = g.spec_gelindo(righe, quando)
    ok(sp["robots"].startswith("index") and sp["eventi"] == len(righe)
       and ("non ci sono spettacoli" in sp["corpo"]) == (not righe),
       f"la pagina di Gelindo regge il {quando}")
    ok("storie/gelindo.webp" in sp["corpo"] and "Immagine di fantasia" in sp["corpo"]
       and (sp["og_img"] or "").endswith("gelindo-og.jpg")
       and "gelindo-card.webp" in g.carta_storia(g.voce_gelindo()),
       "Gelindo ha la sua immagine, in pagina, sulla carta e nelle condivisioni")
ok(len(g.racconti()) == len([f for f in os.listdir(g.RACCONTI_DIR) if f.endswith(".json")]),
   "tutti i racconti dei paesi si leggono")
for s_, ra in g.racconti().items():
    sp = g.spec_racconto(s_, [], datetime.date(2027, 6, 1))
    ok(len(sp["titolo"]) <= g.MAX_TITLE and len(sp["descr"]) <= 155 and "None" not in sp["corpo"],
       f"la pagina {s_} regge anche senza eventi")
    ok(s_ not in vero, f"{s_} non copre la scheda di un evento")
    ok(all(f'id="{i}"' in sp["corpo"] for i, _t in ra.get("bottoni") or ()),
       f"i bottoni di {s_} portano da qualche parte")
    paesi = [z["comune"] for z in ra["sezioni"] if z.get("comune")] if ra.get("raccolta") \
        else [ra["comune"]]
    ok(all(g.porta_racconto(c, raccolta=True) for c in paesi)
       and not g.porta_racconto("Nonesiste", raccolta=True), f"{s_} e' linkata dai suoi comuni")
    interni = set(re.findall(r'href="/([^"#]+\.html)', sp["corpo"]))
    ok(all(os.path.exists(os.path.join(g.ROOT, h)) or os.path.basename(h)[:-5] in g.racconti()
           or f'/{h}' in (g.STORIE_HREF, g.CARNEVALI_HREF)
           for h in interni), f"i link interni di {s_} esistono")
    volume = not ra.get("raccolta") and g.volume_ginetto(ra["comune"])
    libro = f'/{volume["copertina"]}' if volume else "/esploratore.html" if ra["prov"] == "AL" else ""
    ok(sp["corpo"].count('data-cta="libro"') == bool(libro) and sp["corpo"].count('data-cta="ginetto"') == 1
       and libro in sp["corpo"],
       f"{s_} porta a Ginetto, e al libro solo dove c'e'")
ok("#san-giorgio-monferrato" in g.porta_racconto("San Giorgio Monferrato", raccolta=True)
   and not g.porta_racconto("San Giorgio Monferrato"),
   "la storia breve sta sulla pagina del comune, non su ogni scheda evento")
ok("#gavi" not in g.porta_racconto("Gavi", raccolta=True), "chi ha la pagina lunga linka quella")
ok(g._titolo("Carnevale di Fossano 2027", "Fossano", 2027) == "Carnevale di Fossano 2027 | DAOP",
   "il titolo non ripete il comune")
ok(g._titolo("Sagra del Raviolo", "Novi Ligure", 2027).startswith("Sagra del Raviolo 2027 a Novi Ligure"),
   "se il nome non dice il comune il titolo lo aggiunge")
nuova = "Carlevé 'd Mondvì 2027"
_m, ria, _a = g._migliori_e_riagganci([ev(nuova, "Mondovì", "07/02/2027")], {})
ok([v for _s, v, _n, _v in ria] == ["carnevale-di-mondovi"], "la prima riga nasce gia' all'indirizzo giusto", str(ria))
_m, ria, _a = g._migliori_e_riagganci([ev("Carnevale in biblioteca", "Mondovì", "07/02/2027")], {})
ok(not ria, "il carnevale in biblioteca di Mondovi' non e' il Carnevale di Mondovi'", str(ria))

# COME CI SI ARRIVA (29/12/2026): l'indice, i carnevali storici, le carte, le foto.
D = datetime.date
def riquadro(q):   # tanti eventi finti di Carnevale: la soglia del riquadro non c'entra qui
    finti = [dict(ev(f"Carnevale {i}", "Mondovì", "07/02/2027"), d_end=D(2027, 2, 7), prov="CN",
                  categoria="Sagra & Festa")
             for i in range(9)]
    return g.blocco_stagione(finti, q)
ok("stag-poi" in riquadro(D(2026, 12, 29)) and "stag-poi" in riquadro(D(2027, 1, 6)),
   "da Natale alla Befana sotto il riquadro c'e' la porta sui carnevali storici")
# La Befana fra Capodanno e Carnevale (31/12/2026): solo finche' non ha il riquadro suo.
def con_befana(q, n=9):
    return g.blocco_stagione([dict(ev(f"Festa della Befana {i}", "Mondovì", "06/01/2027"),
                                   d_end=D(2027, 1, 6), prov="CN", categoria="Sagra & Festa")
                              for i in range(n)], q)
b_ = con_befana(D(2026, 12, 31))
ok(0 <= b_.find('stag-poi--befana') < b_.find(g.CARNEVALI_HREF) and "9 feste" in b_,
   "a Capodanno sotto c'e' la Befana, prima del Carnevale")
ok("stag--befana" in con_befana(D(2027, 1, 1)) and "stag--befana" not in b_,
   "dal 1° gennaio il riquadro grande e' della Befana")
ok([g._voci_menu(oggi=D(*q))[1][2][1] for q in ((2026, 12, 31), (2027, 1, 1), (2027, 1, 6), (2027, 1, 7))]
   == ["Capodanno", "Befana", "Befana", "Carnevale"], "e il menu dice la stessa festa del riquadro")
ok("stag-poi--befana" not in con_befana(D(2027, 1, 1)) + con_befana(D(2026, 12, 20))
   + con_befana(D(2026, 12, 31), 0), "la porta non c'e' dal 1° gennaio, prima di Natale o senza feste")
ok("stag--carnevale" in riquadro(D(2027, 1, 7)) and "stag-poi" not in riquadro(D(2027, 1, 7))
   and g.CARNEVALI_HREF in riquadro(D(2027, 1, 7)), "dal 7 gennaio c'e' il riquadro del Carnevale")
ok(g.CARNEVALI_HREF not in riquadro(D(2027, 6, 1)) + riquadro(D(2026, 12, 20)),
   "fuori stagione non si parla di Carnevale")
for q in (D(2026, 12, 29), D(2027, 6, 1)):
    sc, ss = g.spec_carnevali([], q), g.spec_storie([], q)
    for sp in (sc, ss):
        ok(sp["robots"].startswith("index") and len(sp["titolo"]) <= g.MAX_TITLE
           and len(sp["descr"]) <= 155 and "None" not in sp["corpo"], f"{sp['path']} regge il {q}")
    ok(all(f'href="/eventi/{s_}.html"' in ss["corpo"] for s_ in g.racconti())
       and g.CARNEVALI_HREF in ss["corpo"] and g.GELINDO_HREF in ss["corpo"],
       "dall'indice si arriva a tutte le storie")
    ok(all(f'id="{s_}"' in sc["corpo"] and any(g.esc(p) in sc["corpo"] for p in st["paragrafi"])
           for s_, st in g.storie_eventi().items() if g.e_storia_carnevale(st)),
       "la pagina dei carnevali ha una sezione per ognuno")
    ag = g.blocco_storie_agenda([], q)
    ok(ag.count('class="sto-c"') == 6 and g.STORIE_HREF in ag, f"sei carte nell'agenda il {q}")
# «Storie» nel menu (29/12/2026, Patrick): nelle pagine a mano, in cima e nel menu del telefono.
A_MANO = [x for x in sorted(glob.glob(os.path.join(g.ROOT, "*.html")))
          if "NAV-MENU:START" in open(x, encoding="utf-8").read()]
SENZA = [os.path.basename(x) for x in A_MANO
         if f'<li><a href="{g.STORIE_HREF}">Storie e leggende</a></li>' not in open(x, encoding="utf-8").read()
         or f'<a href="{g.STORIE_HREF}" onclick="closeMobile()">' not in open(x, encoding="utf-8").read()]
ok(len(A_MANO) > 10 and not SENZA, f"«Storie» e' nel menu delle {len(A_MANO)} pagine a mano {SENZA or ''}")
# Le briciole: le storie sono un ramo di «Storie e leggende», in pagina e in JSON-LD.
for sp in [g.spec_gelindo([], D(2027, 6, 1)), g.spec_carnevali([], D(2027, 6, 1))] + [
        g.spec_racconto(s_, [], D(2027, 6, 1)) for s_ in g.racconti()]:
    passi = [x for x in json.loads(sp["jsonld"])["@graph"] if x["@type"] == "BreadcrumbList"
             ][0]["itemListElement"]
    ok(sp["ramo"] == g.RAMO_STORIE and passi[1]["name"] == "Storie e leggende"
       and [x["position"] for x in passi] == list(range(1, len(passi) + 1)),
       f"{sp['path']} sta sotto Storie e leggende")
# Il calendario delle tradizioni.
TR = json.load(open(g.TRADIZIONI_PATH, encoding="utf-8"))
ok(len({t["id"] for t in TR}) == len(TR) and all(
    t["tipo"] in dict(g.TIPI_TRADIZIONE) and t["prov"] in g.PROVINCE_NOMI and (t["mese"] == "pasqua" or t["mese"] in t["mesi"])
    and t["fonte"].startswith("https://") and t["nome_con"] and t["quando"] and t["riga"] for t in TR),
   "ogni tradizione ha tipo, provincia, mese, regola e fonte")
for t in TR:   # dietro ogni festa c'e' davvero la sua storia
    f_, _, a_ = os.path.basename(t["link"]).partition("#")
    ra = g.racconti().get(f_[:-5])
    ok(ra and (not a_ or any(z.get("id") == a_ for z in ra["sezioni"])), f"{t['id']}: la storia c'e'")
for q in (D(2026, 12, 29), D(2027, 7, 1)):
    cal = g.blocco_calendario([], q)
    ok(cal.count('data-tipo="') == len(TR) + 1 + sum(map(g.e_storia_carnevale, g.storie_eventi().values()))
       and "None" not in cal and "In agenda" not in cal and "<nav" not in cal, f"il calendario c'e' tutto il {q}")
    ok(cal.index(">" + g.MESI_LUNGHI[q.month - 1][:3].capitalize() + "<") < cal.index(
        ">" + g.MESI_LUNGHI[q.month % 12][:3].capitalize() + "<"), "si parte dal mese in corso")
# La storia in apertura: sempre una, con immagine, didascalia e un invito a leggerla.
for q in (D(2026, 12, 29), *(D(2027, m, 10) for m in range(1, 13))):
    ap = g.blocco_apertura(g.tradizioni([], q), q)
    ok(ap.count("<figure") == ap.count("<figcaption>") == ap.count("Leggila ai bambini") == 1
       and "None" not in ap and 'loading="lazy"' not in ap, f"una storia in apertura il {q}")
ok("La storia di aprile" in g.blocco_apertura(g.tradizioni([], D(2027, 4, 10)), D(2027, 4, 10)),
   "ad aprile apre il drago")
ok(all(f"La storia di {g.MESI_LUNGHI[m - 1]}" in g.blocco_apertura(g.tradizioni([], D(2027, m, 10)), D(2027, m, 10))
       for m in range(2, 13)), "da febbraio a dicembre apre una storia di quel mese")
ok(all(len(t.get("esca") or ()) == 2 for t in g.tradizioni([], D(2027, 1, 2))), "ogni tradizione ha la sua esca")
asini = dict(ev("Corsa degli Asini", "Cocconato", "26/09/2027"), d_end=D(2027, 9, 26), prov="AT",
             categoria="Sagra & Festa")
ok("domenica 26 settembre</a>" in g.blocco_calendario([asini], D(2027, 9, 1))
   and "In agenda" not in g.blocco_calendario([asini], D(2027, 10, 1)),
   "la data esce quando e' in agenda, e sparisce dopo")
ok({t["mese"] for t in g.tradizioni([], D(2026, 12, 29))} >= set(range(2, 13)) and all(
    not t.get("foto") or os.path.isfile(os.path.join(g.ROOT, g.FOTO_STORIE, t["foto"] + "-card.webp"))
    for t in TR), "nessun mese vuoto da febbraio a dicembre, e le miniature ci sono")
uova = lambda q, ev_=(): [t["mese"] for t in g.tradizioni(ev_, q) if t["id"] == "cante-jeuv"][0]
canta = dict(ev("Cantè j'euv del Roche", "Montaldo Roero", "03/04/2027"), d_end=D(2027, 4, 3), prov="CN",
             categoria="Sagra & Festa")
ok((uova(D(2026, 12, 29)), uova(D(2027, 6, 1)), uova(D(2027, 3, 1), [canta])) == (3, 4, 4),
   "il cantè j'euv segue la Quaresima, o la data in agenda in qualunque paese")
ok(g.tradizione_del_mese(D(2027, 7, 5)).startswith("a luglio: ")
   and g.tradizione_del_mese(D(2027, 11, 5)).startswith("a novembre: "), "la tradizione del mese in home")
ok(g.STORIE_HREF in g.blocco_footer() and g.STORIE_HREF in g.blocco_ecosistema()
   and g.STORIE_HREF not in g.blocco_ecosistema("corsi"), "l'indice sta nel footer e in home")
ok(all(st.get("prov") in g.PROVINCE_NOMI for st in g.storie_eventi().values()
       if g.e_storia_carnevale(st)), "ogni carnevale storico dice la sua provincia")


def le_foto(d):
    """Tutti i dizionari foto di un JSON, a qualunque livello."""
    for k, v in d.items():
        if k.startswith("foto") and isinstance(v, dict):
            yield k, v
        elif isinstance(v, list):
            for x in v:
                if isinstance(x, dict):
                    yield from le_foto(x)


for s_, d in {**g.racconti(), **g.storie_eventi()}.items():
    for k, f in le_foto(d):
        base = os.path.join(g.ROOT, g.FOTO_STORIE, f["img"])
        ok(os.path.isfile(base + ".webp") and os.path.getsize(base + ".webp") < 260000
           and f["alt"] and f["w"] and f["h"] and g.foto_storia(f), f"{s_}: la foto {f['img']} c'e'")
        ok(f.get("credito") or any(x in f.get("testo", "") for x in ("Dal libro", "Disegno", "Immagine di fantasia")), f"{s_}: {f['img']} dice di chi e'")
    # "senza_carta": foto di un altro posto, buona solo accanto alla sua didascalia.
    if d.get("foto") and d["foto"].get("senza_carta"):
        ok(not os.path.isfile(os.path.join(g.ROOT, g.FOTO_STORIE, d["foto"]["img"] + "-card.webp")),
           f"{s_}: la foto di un altro posto non finisce sulla carta")
    elif d.get("foto"):
        ok(all(os.path.isfile(os.path.join(g.ROOT, g.FOTO_STORIE, d["foto"]["img"] + x))
               for x in ("-card.webp", "-og.jpg")), f"{s_}: la carta e l'anteprima ci sono")

g.ha_pagina = vero_ha_pagina

print()
if errori:
    print(f"{len(errori)} controlli falliti:")
    for e in errori:
        print("   -", e)
    sys.exit(1)
print("Tutto a posto.")
