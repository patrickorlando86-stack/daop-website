"""Le stagionali prendono la festa dal nome dell'evento, non dal nome del posto.

Nata il 10/10/2026: «Un Mondo di Mattoncini - Centro per le Famiglie Villa
Zucca» finiva su /halloween.html e su /halloween-provincia-alessandria.html,
perche' la zucca nel titolo vale Halloween (TEMI_SOLO_TITOLO) e Villa Zucca e'
un posto di Arquata Scrivia. Qui si prova in_tema() nei due versi: il posto
non basta, la zucca vera si'. Offline, nessun dato del foglio.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import genera_eventi as G  # noqa: E402

esito = True


def verifica(cosa, ok):
    global esito
    print(("  OK  " if ok else "  NO  ") + cosa)
    esito = esito and ok


def ev(nome, descr=''):
    return {'nome': nome, 'descr': descr}


print("── il nome di un posto non e' la festa ──")
for nome in ("Un Mondo di Mattoncini - Centro per le Famiglie Villa Zucca",
             "Sicurezza e Benessere Neonato - Centro per le Famiglie Villa Zucca / CSP Arquata Scrivia",
             "Pranzo in Cascina Zucca",
             "Mercato di Piazza Zucca"):
    verifica(f"fuori: {nome}", not G.in_tema(ev(nome), 'halloween'))

print("\n── la zucca come tema resta ──")
for nome in ("Ciaurin - L'Orto delle Zucche",
             "Zucche in Fuga - Az. Agricola La Cascinetta",
             "Sale in Zucca - Pro Loco di Sale",
             "Laboratorio: intaglia la tua zucca"):
    verifica(f"dentro: {nome}", G.in_tema(ev(nome), 'halloween'))

print("\n── Villa Zucca con Halloween scritto resta Halloween ──")
verifica("la festa di Halloween a Villa Zucca entra",
         G.in_tema(ev("Festa di Halloween - Centro per le Famiglie Villa Zucca"),
                   'halloween'))

print("\n── le pagine delle feste prendono solo la festa ──")
# /natale.html diceva «22 eventi di dicembre» e di Natale ce n'erano due: il
# resto erano laboratori settimanali con una data in dicembre.
import datetime  # noqa: E402

stagioni = {s.chiave: s for s in G.STAGIONI}
oggi = datetime.date(2026, 10, 10)


def riga(nome, giorno, descr=''):
    return {'nome': nome, 'descr': descr, 'citta': 'Bra',
            'd_start': giorno, 'd_end': giorno}


dic = datetime.date(2026, 12, 12)
eventi = [riga("Magic English - Playing & Learning", dic),
          riga("Bibliobebè con Floriana", dic),
          riga("Arriva Babbo Natale in piazza", dic),
          riga("Presepe vivente", dic)]
nomi = {e['nome'] for e in G._stagione_dati(stagioni['natale'], eventi, oggi)[3]}
verifica(f"Natale: solo le feste di Natale ({sorted(nomi)})",
         nomi == {"Arriva Babbo Natale in piazza", "Presepe vivente"})

cap = datetime.date(2026, 12, 29)
eventi = [riga("Laboratorio di pittura", cap),
          riga("Presepe vivente", cap),
          riga("Countdown dei bambini", datetime.date(2026, 12, 31))]
nomi = {e['nome'] for e in G._stagione_dati(stagioni['capodanno'], eventi, oggi)[3]}
verifica(f"Capodanno: la sua festa e i presepi ancora aperti ({sorted(nomi)})",
         nomi == {"Presepe vivente", "Countdown dei bambini"})

ago = datetime.date(2027, 8, 15)
eventi = [riga("Laboratorio di pittura", ago)]
verifica("Ferragosto resta un filtro di date",
         len(G._stagione_dati(stagioni['ferragosto'], eventi, oggi)[3]) == 1)

# ---- La colonna Festa, scritta dal modello nel downloader (06/11/2026) ----
cris = riga("Mercatini sotto il Monviso - Comune di Crissolo", datetime.date(2026, 11, 29),
            "Mercatini di Natale tra le strade di Crissolo")
cris['festa'] = 'mercatino di natale'
verifica("Festa = mercatino di natale: e' un mercatino e un evento di Natale",
         G.e_mercatino_natale(cris) and G.in_tema(cris, 'natale'))
ceci = riga("Festa dei Ceci & Shopping", datetime.date(2026, 11, 15), "shopping natalizio")
ceci['festa'] = 'nessuna'
verifica("Festa = nessuna vince sulle parole («natalizio» nel programma)", not G.in_tema(ceci, 'natale'))
pres = riga("Rassegna", datetime.date(2026, 12, 8), "")
pres['festa'] = 'Presepe '
verifica("Festa = presepe (maiuscole e spazi non contano): sta nel Natale, non fra i mercatini",
         G.in_tema(pres, 'natale') and not G.e_mercatino_natale(pres))
vuota = riga("Arriva Babbo Natale in piazza", dic)
verifica("cella vuota: decidono le parole come prima", G.in_tema(vuota, 'natale'))
strana = riga("Arriva Babbo Natale in piazza", dic)
strana['festa'] = 'natalle'
verifica("valore sconosciuto (refuso): decidono le parole", G.in_tema(strana, 'natale'))

# ---- La riga di Natale in cima all'agenda (06/11/2026) ----
def merc(citta, prov, g, festa='mercatino di natale'):
    e = riga(f"Mercatino di {citta}", g)
    e.update(citta=citta, prov=prov, festa=festa)
    return e
nov = datetime.date(2026, 11, 6)
ev = ([merc(f"C{i}", 'CN', datetime.date(2026, 11, 21 + i)) for i in range(3)]
      + [merc("A1", 'AT', datetime.date(2026, 11, 29))]
      + [dict(riga(f"Natale {i}", datetime.date(2026, 12, 2 + i)), festa='natale', prov='AL')
         for i in range(5)])
r = G.blocco_stagione(ev, nov)
verifica("riquadro di Natale: i mercatini della provincia in indice, col numero",
         'href="/mercatini-di-natale-provincia-cuneo.html"' in r and '<span>Cuneo</span><b>3</b>' in r)
verifica("…ed e' un riquadro (<aside class=stag stag--natale>), non una riga", r.startswith('<aside class="stag stag--natale"'))
verifica("…non la provincia sotto soglia (Asti, 1 mercatino)", 'provincia-asti' not in r)
verifica("…«cominciano il 21 novembre» prima che comincino", 'cominciano il 21 novembre' in r)
verifica("…e /natale.html col numero della sua pagina",
         'href="/natale.html">Tutto il Natale: 5 eventi' in r)
verifica("prima del 6 novembre la riga non c'e'", G.blocco_stagione(ev, datetime.date(2026, 11, 5)) == '')

# ---- Il riquadro per tutte le feste (06/11/2026) ----
def fake(nome, d, prov):
    e = riga(f"{nome} {prov}", d)
    e.update(prov=prov, citta='C' + prov, categoria='Sagra & Festa', eta='', prezzo='Gratuito',
             ora='', anchor='ev-x', lat='', lon='', loc='', luogo='', indirizzo='', manifest='',
             di=d.strftime('%d/%m/%Y'), df=d.strftime('%d/%m/%Y'), consigliato='No')
    return e
for chiave, oggi_f, nome in (('halloween', datetime.date(2027, 10, 20), "Festa di Halloween"),
                             ('befana', datetime.date(2027, 1, 3), "Arriva la Befana"),
                             ('capodanno', datetime.date(2026, 12, 28), "Capodanno dei bambini"),
                             ('carnevale', datetime.date(2027, 1, 20), "Sfilata di Carnevale"),
                             ('pasqua', datetime.date(2027, 3, 14), "Caccia alle uova di Pasqua"),
                             ('ferragosto', datetime.date(2027, 8, 10), "Festa di Ferragosto")):
    da_f = max(G.prossima_finestra(stagioni[chiave].finestra, oggi_f)[0], oggi_f)
    evs = [fake(f"{nome} {i}", da_f + datetime.timedelta(days=i % 2), p)
           for p in ('AL', 'AT', 'CN') for i in range(4)]
    r = G.blocco_stagione(evs, oggi_f)
    verifica(f"{chiave}: riquadro coi colori della festa", r.startswith(f'<aside class="stag stag--{chiave}"'))
    verifica(f"{chiave}: il bottone porta alla pagina della festa",
             f'href="{stagioni[chiave].href}"' in r)
    if chiave in ('halloween', 'befana', 'capodanno', 'carnevale', 'pasqua'):
        verifica(f"{chiave}: le province col numero della loro pagina",
                 f'href="/{chiave}-provincia-cuneo.html"' in r and '<span>Cuneo</span><b>4</b>' in r)
r = G.blocco_stagione([fake("Capodanno dei bambini", datetime.date(2026, 12, 31), p) for p in ('AL',) * 6],
                      datetime.date(2026, 12, 28))
verifica("capodanno: l'anno e' quello della pagina (2027)", 'Capodanno 2027' in r)

# ---- /capodanno.html: prima il 31 e il 1°, e in alto solo le feste (27/12/2026) ----
OGGI_C = datetime.date(2026, 12, 27)
def cap_ev(nome, dal, al=None):
    e = fake(nome, dal, 'CN')
    al = al or dal
    e.update(nome=nome, d_end=al, df=al.strftime('%d/%m/%Y'))
    return e
G27, G30, G31, G1 = (datetime.date(2026, 12, 27), datetime.date(2026, 12, 30),
                     datetime.date(2026, 12, 31), datetime.date(2027, 1, 1))
evs = ([cap_ev(f"Presepe vivente {i}", G27) for i in range(3)]
       + [cap_ev("Presepe lungo", datetime.date(2026, 12, 8), datetime.date(2027, 1, 6)),
          cap_ev("Presepe a cavallo", G30, G31),
          cap_ev("Fiaccolata di fine anno", G30),
          cap_ev("Presepe del 31", G31)]
       + [cap_ev(f"Capodanno dei bimbi {i}", G31) for i in range(5)]
       + [cap_ev("Brindisi di Capodanno", G1)])
spec = stagioni['capodanno'].spec(stagioni['capodanno'], evs, OGGI_C, [])
corpo = spec['corpo']
capi = [corpo.find(f"<h3>{t}</h3>") for t in
        ("Giovedì 31 dicembre", "Venerdì 1 gennaio", "Capodanno in anticipo",
         "Nei giorni prima", "Anche in quei giorni")]
verifica(f"capodanno: 31, 1°, anticipo, giorni prima, lunghi ({capi})",
         -1 not in capi and capi == sorted(capi))
verifica("…nessun evento della finestra resta fuori dalla pagina",
         all(e['nome'] in corpo for e in evs))
verifica("…chi sta sotto il 31 non si ripete nei giorni prima",
         "Presepe a cavallo" not in corpo[capi[3]:])
verifica("…sotto il 31 le feste di Capodanno passano davanti ai presepi",
         corpo.find("Capodanno dei bimbi 4") < corpo.find("Presepe del 31"))
verifica(f"…in alto si contano solo le feste di Capodanno ({spec['sotto']})",
         spec['sotto'].startswith("7 eventi di Capodanno")
         and "7 eventi di Capodanno" in spec['descr'])
verifica("…e il riquadro in home dice lo stesso numero",
         "7 eventi per bambini" in G.blocco_stagione(evs, OGGI_C))
il_primo = stagioni['capodanno'].spec(
    stagioni['capodanno'], [cap_ev("Capodanno in fattoria", G31, G1),
                            cap_ev("Brindisi di Capodanno", G1)], G1, [])['corpo']
verifica("…il 1° gennaio il blocco del 31 non c'e' piu'",
         "31 dicembre</h3>" not in il_primo and "Capodanno in fattoria" in il_primo)
solo_natale = stagioni['capodanno'].spec(
    stagioni['capodanno'], [cap_ev(f"Presepe {i}", G27) for i in range(6)], OGGI_C, [])
verifica(f"…senza feste di Capodanno la pagina non ne promette ({solo_natale['sotto']})",
         "eventi di Capodanno" not in solo_natale['sotto'])

# ---- /befana.html: prima il 6 e la vigilia, sotto solo la Befana (27/12/2026) ----
G3, G5, G6 = (datetime.date(2027, 1, d) for d in (3, 5, 6))
evs = ([cap_ev(f"Presepe vivente {i}", G3) for i in range(3)]
       + [cap_ev("Presepe lungo", datetime.date(2026, 12, 8), datetime.date(2027, 1, 10)),
          cap_ev("Presepe del 6", G6), cap_ev("Aspettando la Befana", G3),
          cap_ev("Tombola della Befana", G5), cap_ev("Due giorni con la Befana", G5, G6)]
       + [cap_ev(f"Arriva la Befana {i}", G6) for i in range(4)])
spec = stagioni['befana'].spec(stagioni['befana'], evs, datetime.date(2027, 1, 2), [])
corpo = spec['corpo']
capi = [corpo.find(f"<h3>{t}</h3>") for t in
        ("Mercoledì 6 gennaio", "Martedì 5 gennaio", "La Befana in anticipo",
         "Presepi e appuntamenti di Natale", "Anche in quei giorni")]
verifica(f"befana: 6, 5, anticipo, presepi, lunghi ({capi})",
         -1 not in capi and capi == sorted(capi))
verifica("…nessun evento della finestra resta fuori dalla pagina",
         all(e['nome'] in corpo for e in evs))
verifica("…sotto il 6 c'e' solo la Befana, il presepe di quel giorno sta piu' in basso",
         corpo.count("Presepe del 6") == 1 and corpo.find("Presepe del 6") > capi[3])
verifica("…un evento di due giorni dice da quando a quando, e sta dopo quelli del giorno",
         "dal 5 al 6 gen" in corpo[:capi[1]]
         and corpo.find("Due giorni con la Befana") > corpo.find("Arriva la Befana 3"))
verifica(f"…in alto si contano solo gli eventi della Befana ({spec['sotto']})",
         spec['sotto'].startswith("7 eventi della Befana") and "7 eventi della Befana" in spec['descr'])
verifica("…e il riquadro in home dice lo stesso numero",
         "7 eventi per bambini" in G.blocco_stagione(evs, datetime.date(2027, 1, 2)))

# ---- /carnevale.html: i weekend prima e la domenica dopo (27/12/2026) ----
for anno_c in (2027, 2028, 2030):
    d1, mg, d2 = G._finestra_carnevale(anno_c)
    verifica(f"carnevale {anno_c}: da sabato {d1} a domenica {d2}, martedi' grasso {mg}",
             (d1.weekday(), mg.weekday(), d2.weekday()) == (5, 1, 6))
GEN30, GEN31 = datetime.date(2027, 1, 30), datetime.date(2027, 1, 31)
evs = [cap_ev("Carnevale di paese", GEN30, GEN31),
       cap_ev("Sfilata di Carnevale", datetime.date(2027, 2, 9)),
       cap_ev("Carnevale della domenica dopo", datetime.date(2027, 2, 14)),
       cap_ev("Laboratorio di pittura", datetime.date(2027, 2, 6))]
spec = stagioni['carnevale'].spec(stagioni['carnevale'], evs, datetime.date(2027, 1, 10), [])
verifica(f"…entrano i weekend prima e la domenica dopo, non il resto ({spec['sotto']})",
         spec['eventi'] == 3 and "Laboratorio di pittura" not in spec['corpo'])
verifica("…in indice, e la provincia pure con tre eventi",
         spec['robots'].startswith('index')
         and G.spec_carnevale_prov('CN', evs, datetime.date(2027, 1, 10), [])['robots'].startswith('index'))
verifica("…la provincia senza eventi resta fuori indice",
         G.spec_carnevale_prov('AT', evs, datetime.date(2027, 1, 10), [])['robots'].startswith('noindex'))
dom = stagioni['carnevale'].spec(stagioni['carnevale'], evs, GEN31, [])['corpo']
verifica("…il 31 il blocco del 30 non c'e' piu'",
         "30 gennaio</h3>" not in dom and "Carnevale di paese" in dom)

# ---- /pasqua.html: due settimane prima, e a Pasquetta conta la data (27/12/2026) ----
for anno_p in (2027, 2028, 2030):
    d1, dom_p, lun_p = G._finestra_pasqua(anno_p)
    verifica(f"pasqua {anno_p}: da sabato {d1}, domenica {dom_p}, lunedi' {lun_p}",
             (d1.weekday(), dom_p.weekday(), lun_p.weekday()) == (5, 6, 0))
MAR = lambda g: datetime.date(2027, 3, g)
evs = [cap_ev("Caccia alle uova di Pasqua", MAR(20)), cap_ev("Pranzo di Pasqua", MAR(28)),
       cap_ev("Grigliata in cascina", MAR(29)), cap_ev("Sagra di tre giorni", MAR(27), MAR(29)),
       cap_ev("Laboratorio di pittura", MAR(24)),
       cap_ev("Mostra lunga", datetime.date(2027, 2, 1), datetime.date(2027, 5, 1))]
OGGI_P = datetime.date(2027, 3, 14)
spec = stagioni['pasqua'].spec(stagioni['pasqua'], evs, OGGI_P, [])
corpo = spec['corpo']
verifica(f"…a Pasquetta entra anche chi non scrive Pasqua, prima e per settimane no ({spec['sotto']})",
         spec['eventi'] == 4 and "Grigliata in cascina" in corpo and "Sagra di tre giorni" in corpo
         and "Laboratorio di pittura" not in corpo and "Mostra lunga" not in corpo)
capi = [corpo.find(f"<h3>{t}</h3>") for t in
        ("Domenica 28 marzo", "Lunedì 29 marzo", "Aspettando la Pasqua")]
verifica(f"…Pasqua, Pasquetta, poi i giorni prima ({capi})", -1 not in capi and capi == sorted(capi))
verifica("…la provincia mostra gli stessi eventi della generale",
         G.spec_pasqua_prov('CN', evs, OGGI_P, [])['eventi'] == 4)
verifica("…la provincia senza eventi resta fuori indice",
         G.spec_pasqua_prov('AT', evs, OGGI_P, [])['robots'].startswith('noindex'))
verifica("sotto MIN_LANDING nessun riquadro",
         G.blocco_stagione([fake("Festa di Halloween", datetime.date(2027, 10, 30), 'AL')], datetime.date(2027, 10, 20)) == '')

print("\nTUTTO OK" if esito else "\nQUALCOSA NON VA")
sys.exit(0 if esito else 1)
