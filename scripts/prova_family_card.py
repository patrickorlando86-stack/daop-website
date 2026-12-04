"""Prova della pagina DAOP Family Card (04/12/2026). Offline, senza Chromium.

Difende quello che sbaglia in silenzio, senza contare gli sconti di oggi
(sarebbe rossa il giorno che ne arriva uno nuovo):
  1. uno sconto scaduto non si mostra, una data che non si legge non fa scadere;
  2. il codice sconto non finisce mai nella pagina;
  3. senza sconti la pagina e' noindex e fuori sitemap, con sconti index e dentro;
  4. sulla pagina vera: robots e sitemap dicono la stessa cosa.
"""
import datetime
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import genera_family_card as F  # noqa: E402

errori = []


def ok(cond, msg):
    if not cond:
        errori.append(msg)


oggi = datetime.date(2026, 12, 4)
luoghi = [{"codice": "1", "nome": "Posto Uno", "città": "Ovada", "provincia": "AL", "categoria": "Sport › Piscine"},
          {"codice": "2", "nome": "Posto Due", "città": "Asti", "provincia": "AT"}]
sconti = [
    {"id luogo": "1", "tipo": "percentuale", "valore": "20", "descrizione": "Sui corsi", "valido_al": "31/3/2027",
     "codice_sconto": "SEGRETO123"},
    {"id luogo": "2", "tipo": "fisso", "valore": "5", "descrizione": "Vecchio", "valido_al": "2026-11-30"},
    {"id luogo": "2", "tipo": "fisso", "valore": "3", "descrizione": "Data storta", "valido_al": "fine stagione"},
]

# 1. scadenze
pp = F.posti(sconti, luoghi, {}, oggi)
descr = [s["descrizione"] for p in pp for s in p["sconti"]]
ok("Vecchio" not in descr, "uno sconto scaduto il 30/11 e' ancora in pagina")
ok("Data storta" in descr, "una data che non si legge ha fatto scadere lo sconto")
ok(F.pillola(sconti[0]) == "−20%" and F.pillola(sconti[1]) == "−5 €", "pillole sbagliate")

# 2. il codice non si pubblica
html = F.render(pp, "<nav></nav>", "<footer></footer>", "")
ok("SEGRETO123" not in html, "il codice sconto e' finito nella pagina pubblica")
ok('content="index, follow"' in html, "con sconti attivi la pagina non e' index")

# 3. a foglio vuoto
vuota = F.render([], "<nav></nav>", "<footer></footer>", "")
ok('content="noindex, follow"' in vuota, "senza sconti la pagina dovrebbe essere noindex")

# 4. la pagina vera e la sitemap
pagina = os.path.join(F.ROOT, "family-card.html")
if os.path.exists(pagina) and os.path.exists(F.SITEMAP):
    h = open(pagina, encoding="utf-8").read()
    sm = open(F.SITEMAP, encoding="utf-8").read()
    in_sm = F.URL in sm
    noindex = 'content="noindex' in h
    ok(in_sm != noindex, f"family-card.html: noindex={noindex} ma in sitemap={in_sm}")
    ok(not re.search(r"codice_sconto", h), "la pagina vera nomina codice_sconto")
else:
    print("nota: family-card.html o sitemap.xml mancano, salto il punto 4")

if errori:
    print("ROSSO:\n  " + "\n  ".join(errori))
    sys.exit(1)
print("prova_family_card: verde")
