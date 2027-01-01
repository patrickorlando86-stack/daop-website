#!/usr/bin/env python3
"""
Genera corsi.html dal foglio Google, tab "Attivita".

COSA SONO. Le attivita' continuative: il corso che dura una stagione — scuola
di musica, societa' sportiva, danza, inglese, teatro. Non e' un evento (non ha
una data, ha una stagione) e non e' un luogo (la palestra dove ci vai solo se
sei iscritto non e' una meta di famiglia: il PASSO -1 della procedura di
inserimento la esclude apposta). E' il terzo livello, ed e' nato dal documento
MVP di Giovanni (Cuneo, 19/08/2026).

PERCHE' UNA PAGINA SOLA, E NON UNA PER CORSO. E' la stessa decisione di
luoghi.html: N pagine su template identico col nome scambiato sono la
definizione di scaled content abuse, e la penalizzazione si porta dietro il
dominio — cioe' eventi.html. Qui il rischio e' anche peggiore che sui luoghi,
perche' i corsi sono la cosa piu' fotocopiabile che ci sia: "Under 8", "Under
10", "Under 12" della stessa societa' differiscono per due cifre. Quindi una
pagina, con i corsi raggruppati per realta' e un'ancora per ognuna
(#r-pgs-roccavione): la societa' ha comunque un link suo da mandare su
WhatsApp, che era la richiesta vera, senza che nasca una pagina debole.
Le pagine dedicate si faranno per i clienti che pagano, scritte a mano, una
alla volta — come deciso il 13/08/2026 per i luoghi.

Uso:
    python3 scripts/genera_corsi.py          # richiede rete

Il nome della tab si puo' forzare con ATTIVITA_TAB.
"""
import os
import csv
import html as html_mod
import io
import json
import re
import datetime
import unicodedata
import urllib.request
import urllib.parse

import genera_eventi as G
import genera_family_card as FC  # noqa: E402  (riquadro Family Card, 04/12/2026)

ROOT = G.ROOT
SITE_URL = G.SITE_URL
SITEMAP_PATH = G.SITEMAP_PATH
FILE = 'corsi.html'
PATH = os.path.join(ROOT, FILE)
URL = f"{SITE_URL}/{FILE}"

# La tab si legge per NOME, prima senza accento e poi con.
#
# ATTENZIONE, questo commento diceva il falso e il falso e' costato una pagina
# pubblicata sbagliata: gviz su una tab che NON esiste non risponde con un
# errore e non risponde con zero righe — risponde col PRIMO foglio del
# documento, che qui e' "Luoghi". Provato il 20/08/2026:
# sheet=TabCheNonEsisteAffatto123 torna 895 righe col catalogo dei luoghi.
# genera_luoghi.py lo sapeva gia' ("gviz risponde comunque, col primo
# foglio") e guarda infatti DUE colonne; questo file era nato credendo il
# contrario e ne guardava una.
#
# Cosa e' successo il 20/08 alle 02:49, e sono TRE difetti in fila — nessuno
# dei quali stava nel foglio, che era a posto:
#   1. _scarica() non passava headers=1, quindi gviz ha indovinato male quante
#      righe fossero intestazione e ha reso la tab illeggibile (il perche' sta
#      nel commento dentro _scarica);
#   2. il ripiego su 'Attività' con l'accento, che non esiste, ha restituito
#      Luoghi — vedi sopra, gviz risponde col primo foglio;
#   3. il controllo si e' accontentato della colonna 'Nome', che Luoghi ha e ha
#      anche Eventi.
# Risultato: 895 schede di agriturismi al posto di 5 corsi. Il primo difetto e'
# la causa, gli altri due sono i due airbag che non si sono aperti.
#
# Quindi non basta chiedersi "ho letto qualcosa": va chiesto "quello che ho
# letto sono corsi".
TAB = os.environ.get('ATTIVITA_TAB')
TABS = [TAB] if TAB else ['Attivita', 'Attività']

# Le colonne che un foglio di CORSI ha e gli altri due fogli no: chi organizza,
# per quali annate, in quale stagione. Ne basta UNA.
#
# Non si guardano 'prova', 'iscrizioni' o 'referenti': un foglio minimo puo'
# non averle. E soprattutto non si guardano 'categoria', 'prezzo', 'orari',
# 'indirizzo' o 'telefono', che sembrano buone e non lo sono — quelle ce le ha
# anche Luoghi, quindi sarebbero un controllo che non controlla niente.
CHIAVI_CORSO = ('org', 'annate', 'stagione')

# I nomi delle colonne sono tollerati in piu' grafie, come nei centri: il foglio
# lo compila una persona e "Città" o "Comune" non devono fare differenza.
COLONNE = {
    'codice': ('codice', 'id corso', 'cod'),
    'nome': ('nome', 'attività', 'attivita', 'corso', 'titolo'),
    'org': ('organizzatore', 'realtà', 'realta', 'societa', 'società', 'ente', 'gestore', 'associazione'),
    'idluogo': ('id', 'id luogo', 'codice luogo'),
    'cat': ('categoria', 'tipo', 'disciplina'),
    'annate': ('annate', 'annata', 'anni di nascita'),
    'eta': ('età', 'eta', 'fascia', 'fascia età'),
    'stagione': ('stagione', 'anno sportivo'),
    'citta': ('città', 'citta', 'comune', 'paese'),
    'prov': ('provincia', 'prov'),
    'sede': ('sede', 'luogo', 'palestra', 'struttura', 'indirizzo'),
    'giorni': ('giorni', 'quando', 'orari', 'orario', 'allenamenti'),
    'periodo': ('periodo', 'durata', 'da/a'),
    'prezzo': ('prezzo', 'costo', 'quota', 'tariffa'),
    'prova': ('prova', 'prova disponibile', 'open day', 'lezione di prova'),
    'iscrizioni': ('iscrizioni', 'iscrizioni aperte', 'stato iscrizioni'),
    'descr': ('descrizione', 'note', 'dettagli'),
    'contatto': ('contatto', 'contatti', 'telefono', 'recapiti'),
    'referenti': ('referenti', 'referente'),
    'loc': ('locandina', 'immagine', 'foto'),
    'lat': ('latitude', 'lat'),
    'lng': ('longitude', 'lng', 'lon'),
    'premium': ('premium',),
    'verificato': ('verificatoil', 'verificato il', 'verificato'),
    # Chiesta da Giovanni il 20/08: "Scopri il corso →". Non c'era nessun campo
    # per il sito della realta', quindi la sua scheda finiva senza via d'uscita.
    'sito': ('sito', 'website', 'sito web', 'link', 'url'),
    # Come su luoghi.html: chi paga porta piu' TESTO, non una posizione migliore.
    'descr_premium': ('descrizione premium', 'descr premium', 'descrizione_premium'),
    # L'open day e' un EVENTO e la sua casa e' la tab Eventi: qui ci sta solo il
    # codice per agganciarlo, cosi' la scheda lo mostra e il calendario resta
    # l'unico posto in cui l'evento vive davvero.
    'openday': ('openday', 'open day', 'codice evento', 'id evento'),
    # L'interruttore del SINGOLO corso (02/09/2026). Fino a oggi l'unico modo di
    # togliere un corso dalla pagina era cancellarne la riga dal foglio: e' quello
    # che e' successo il 02/09 al "Coro Voci Bianche Allegretto" di Crome in
    # Movimento (A006), che la societa' aveva chiesto di non pubblicare. Cancellare
    # brucia il CODICE - che non si riusa mai, perche' e' l'ancora della scheda sul
    # sito - e butta via il lavoro fatto sulla locandina, che va rifatto a mano il
    # giorno che il corso torna. E' la stessa ragione per cui il 28/08 e' nata la
    # cella Stato sulle REALTA': li' spegneva una societa' intera, qui una riga.
    # Le parole sono le stesse (STATI_BOZZA): due vocabolari per la stessa domanda
    # sarebbero due cose da ricordare.
    'stato': ('stato', 'pubblica', 'pubblicato', 'visibile'),
    # LA DATA IN CUI IL CORSO FINISCE (04/09/2026). E' l'unica colonna della tab
    # che fa sparire una riga da sola, e chiude il buco scritto fin dal primo
    # giorno: un EVENTO si autopulisce (passa la data), un CENTRO pure (Data
    # fine), un CORSO no - la danza 2025/26 resta a catalogo finche' non la
    # toglie qualcuno a mano, e a un genitore che telefona a settembre risponde
    # una segreteria che quel corso non lo fa piu'.
    #
    # La stagione NON basta, ed e' il motivo per cui questa colonna esiste
    # accanto a quella: la stagione dichiara quando il corso doveva finire, la
    # scadenza quando e' finito davvero. Un corso 2026/2027 chiuso a marzo la
    # stagione lo tiene in pagina fino a luglio.
    #
    # Le grafie accettate sono le STESSE dell'app (_corsoScaduto in app.js del
    # repo mobile, 03/09): la tab la compilano persone diverse in momenti
    # diversi, e due liste che divergono vorrebbero dire un corso sparito su una
    # superficie e vivo sull'altra - cioe' peggio di non averla.
    'scadenza': ('scadenza', 'data scadenza', 'valida fino al', 'valido fino al',
                 'data fine', 'datafine', 'fine'),
    # CORSO O SERVIZIO (09/10/2026). Vuota = corso; "servizio" = sulla pagina
    # della societa' la riga sta nella sezione «Servizi su prenotazione» e non
    # fra i corsi, e va nell'indice /servizi/ (vedi pagina_realta e
    # scrivi_servizi). La scrive il downloader quando il pacco e' segnato
    # «Sono SERVIZI».
    'tipo': ('tipo',),
    # Il primo giorno di un CENTRO (20/11/2026, Tipo "centro"): l'ultimo e'
    # la Scadenza. Sulle righe di corso e' vuota.
    'dal': ('dal',),
}

# Fasce del filtro eta', quelle suggerite nel documento. Il confronto e' per
# SOVRAPPOSIZIONE, non per contenimento: un corso 6-10 deve uscire sia cercando
# "6-8" sia "9-11", perche' un bambino di 7 anni e uno di 10 ci stanno tutti e
# due. Contenimento vorrebbe dire nasconderlo a entrambi.
FASCE_ETA = [('0-3', '0-3 anni'), ('3-5', '3-5 anni'), ('6-8', '6-8 anni'),
             ('9-11', '9-11 anni'), ('12-14', '12-14 anni'), ('15-99', '15+ anni')]

ACCENTO = ('#5B9BD5', '#eef5fc', '#2c5d8f')

PROV_NOME = {'AL': 'Alessandria', 'AT': 'Asti', 'CN': 'Cuneo', 'TO': 'Torino',
             'NO': 'Novara', 'VC': 'Vercelli', 'BI': 'Biella', 'GE': 'Genova',
             'SV': 'Savona', 'IM': 'Imperia', 'PV': 'Pavia', 'MI': 'Milano'}


def _mappa(header):
    out = {}
    for i, h in enumerate(header):
        h_norm = (h or '').strip().lower()
        for campo, alias in COLONNE.items():
            if h_norm in alias and campo not in out:
                out[campo] = i
    return out


def _e_intestazione(riga):
    """Vero se questa riga e' l'intestazione di un foglio di CORSI.

    Serve il nome del corso E almeno una delle CHIAVI_CORSO, e le due
    condizioni fanno due lavori diversi: 'nome' dice che la riga e' una
    intestazione, le chiavi dicono che il foglio e' quello giusto. Chiedere
    solo la prima vuol dire pubblicare qualsiasi foglio del documento.

    Lo usano sia il controllo in cima a leggi_corsi() sia la ricerca della riga
    di intestazione: devono essere d'accordo, se no si valida una riga e poi si
    legge un'altra."""
    idx = _mappa(riga)
    return idx.get('nome') is not None and any(k in idx for k in CHIAVI_CORSO)


def _scarica(tab):
    # headers=1 NON e' cosmetico, ed e' la riga che ha rotto la pagina il
    # 20/08/2026 non essendoci. Senza quel parametro gviz *indovina* quante
    # righe sono intestazione, e indovina guardando i tipi: se le prime righe di
    # dati sono tutte testo, decide che sono intestazione anche loro e le fonde
    # in una sola, unendo le etichette con uno spazio. In questa tab e'
    # successo esattamente: CODICE, Nome, Organizzatore, Categoria, Annate sono
    # stringhe pure anche nei dati, quindi delle sei righe (intestazione +
    # A001-A005) gviz ne ha fuse cinque e ne ha lasciata una — A005, l'unica con
    # un numero secco in Annate (2012) invece di un intervallo, che rompeva il
    # motivo. Risultato: 1 riga al posto di 5, intestazione illeggibile, tab
    # scartata. Il foglio era e resta a posto.
    #
    # Le altre tab non ne soffrono per caso, non per merito: Eventi ha le date,
    # Luoghi e Centri hanno CAP e coordinate, cioe' un tipo diverso subito. Con
    # headers=1 non c'e' piu' niente da indovinare.
    url = (f"https://docs.google.com/spreadsheets/d/{G.SHEET_ID}/gviz/tq"
           f"?tqx=out:csv&sheet={urllib.parse.quote(tab, safe='')}"
           f"&headers=1"
           f"&_cb={int(datetime.datetime.now().timestamp())}")
    req = urllib.request.Request(url, headers={
        "User-Agent": "daop-corsi-bot", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def stagione_avvio(oggi=None):
    """L'anno in cui comincia la stagione in corso. I corsi ripartono a
    settembre: da luglio in poi si guarda gia' quella nuova (ad agosto le
    societa' stanno annunciando la 2026/2027), da gennaio a giugno e' ancora
    quella cominciata l'anno prima."""
    oggi = oggi or datetime.date.today()
    return oggi.year if oggi.month >= 7 else oggi.year - 1


def eta_range(c):
    """Da `Annate` + `Stagione` alla fascia d'eta'. L'eta' NON si scrive nel
    foglio: le annate sono il dato vero (e' quello che la societa' stampa sulla
    locandina) e l'eta' ne e' il derivato, che slitta di un anno a ogni
    stagione. Misurato su due locandine della PGS Roccavione: l'Under 8 della
    2025/26 dice "2018-2019", quella della 2026/27 dice "2019-2020". Una colonna
    scritta a mano invecchia da sola e ogni settembre pubblica una fascia
    sbagliata.

    ⚠️ La stessa regola vive in app.js (_attivitaEtaRange, repo daop-mobile) per
    la scheda dentro l'app, con la sua guardia in _test-attivita.mjs. Le due
    devono restare d'accordo: se cambi qui, cambia anche li'. Il banco di prova
    e' lo stesso, in tests/corsi.js.

    Nota per chi ci mette mano: al 07/09/2026 questa funzione non produce nulla su
    NESSUN corso vero (26 righe su 26 con le annate vuote), quindi una modifica qui
    non si vede in pagina. Quello che si vede e' eta_min_max(), cioe' il ripiego.
    """
    anni = [int(x) for x in _numeri4(c.get('annate'))]
    avvio = _numeri4(c.get('stagione'))
    if not anni or not avvio:
        return None
    a = int(avvio[0])
    lo, hi = a - max(anni), a - min(anni)
    return (lo, hi) if 0 <= lo <= hi <= 25 else None


def _numeri4(s):
    import re as _re
    return _re.findall(r'\d{4}', str(s or ''))


def _eta_numeri(t):
    """I numeri di un'eta' scritta a parole, ognuno convertito in ANNI.

    Nasce il 28/08/2026 da un corso vero: "Accarezzami - Corso di massaggio
    infantile", eta' "0-12 mesi". Letta come anni dava la fascia 0-12, cioe' il
    massaggio ai lattanti compariva nel filtro di chi cerca per un dodicenne, e
    la riga in pagina diceva "mesi" mentre il filtro contava anni. E' l'unica
    cosa che questa pagina non puo' permettersi: la riga e il filtro devono dire
    la stessa cosa, ed e' esattamente quello che tests/corsi.js sorveglia.

    L'unita' e' quella scritta DOPO il numero, e chi non ce l'ha prende quella
    del primo numero che la porta: in "0-12 mesi" e' il 12 a dire mesi e lo zero
    la eredita, in "da 6 mesi a 3 anni" ognuno ha la sua. Senza unita' scritta
    si legge in anni, che e' come e' sempre stato.

    I mesi si troncano all'anno (12 mesi = 1 anno, 6 mesi = 0): una fascia
    d'eta' non e' un compleanno, e un corso per lattanti sta nell'anno zero.
    """
    import re as _re
    # UN NUMERO A QUATTRO CIFRE NON E' UN'ETA' (11/09/2026). Con `\d{1,2}` la
    # cella "Anno di nascita 2024" - come la scrive una scuola di lingue, e come
    # e' arrivata dai corsi di Kids&Us Alba - si leggeva 20 e 24, cioe' un corso
    # per bimbi di due anni finiva nel filtro dei VENTENNI. Si prendono i numeri
    # interi e si tengono solo quelli corti; le annate le raccoglie
    # _annate_nella_cella_eta(), che e' il posto giusto per loro.
    pezzi = [m for m in _re.finditer(r'\d+', t) if len(m.group()) <= 2]
    unita = []
    for i, m in enumerate(pezzi):
        coda = t[m.end():pezzi[i + 1].start() if i + 1 < len(pezzi) else len(t)]
        unita.append('mesi' if _re.search(r'\bmes', coda)
                     else 'anni' if _re.search(r'\bann', coda) else None)
    # All'indietro: "0-12 mesi" ha l'unita' solo in fondo, ed e' di tutti e due.
    for i in range(len(unita) - 2, -1, -1):
        if unita[i] is None:
            unita[i] = unita[i + 1]
    return [int(m.group()) // 12 if u == 'mesi' else int(m.group())
            for m, u in zip(pezzi, unita)]


# Fra due numeri della stessa fascia ci sta solo questo: "3-6 anni", "3 a 6
# anni", "dai 3 ai 6 anni". Una parola vera in mezzo ("2a media (11") li separa.
_COLLA_ETA = r'\s*(?:-|–|—|/|a|ai|al|e|fino a|fino ai)?\s*'


def _eta_esplicita(t):
    """I soli numeri che hanno l'unita' SCRITTA (anni o mesi), in anni. [] se
    non ce n'e'.

    Nasce il 02/10/2026 per le celle che dicono gli anni E la classe, tipo
    "bambini 3-6 anni scuola dell'infanzia". eta_da_classi() la leggeva come
    l'infanzia col 6 contato DENTRO il ciclo, cioe' la fascia 5-5, mentre la
    riga chiusa stampa "3-6 anni": il filtro e la riga dicevano due cose. Gli
    anni scritti dalla societa' valgono piu' della classe da cui li deduciamo.

    Piu' stretta di _eta_numeri(), apposta: l'unita' deve stare SUBITO dopo il
    numero, e la eredita solo chi le sta attaccato con un trattino o un "a".
    Cosi' in "1a e 2a media (11-12 anni)" contano l'11 e il 12, non l'1 e il 2.
    Gemella di _etaEsplicita in app.js (repo daop-mobile).
    """
    import re as _re
    pezzi = [m for m in _re.finditer(r'\d+', t) if len(m.group()) <= 2]
    unita = []
    for m in pezzi:
        dopo = t[m.end():]
        unita.append('mesi' if _re.match(r'\s*mes', dopo)
                     else 'anni' if _re.match(r'\s*ann', dopo) else None)
    for i in range(len(pezzi) - 2, -1, -1):
        colla = t[pezzi[i].end():pezzi[i + 1].start()]
        if unita[i] is None and unita[i + 1] and _re.fullmatch(_COLLA_ETA, colla):
            unita[i] = unita[i + 1]
    return [int(m.group()) // 12 if u == 'mesi' else int(m.group())
            for m, u in zip(pezzi, unita) if u]


# Il ciclo scolastico -> gli anni che ci si passa dentro. Non e' anagrafe fine:
# e' la fascia in cui cade chi frequenta quella classe, che e' quello che serve a
# un filtro "che eta' ha mio figlio".
CICLI = [
    (('nido', 'asilo nido'),                       0, 2),
    (('materna', 'infanzia', r'asilo(?!\s*nido)'),  3, 5),
    (('elementar', 'primaria'),                    6, 10),
    (('media', 'medie'),                          11, 13),
    (('superior', 'liceo', 'istituto'),           14, 18),
]


def eta_da_classi(testo):
    """La fascia d'eta' di un'eta' scritta in CLASSI. (lo, hi) o None.

    IL CASO VERO (03/09/2026). Sul foglio l'ASD Atletica Mondovi' ha le eta'
    scritte come le dice una societa' sportiva - "1a e 2a media", "3a media e 1a
    superiore", "da 2a superiore", "scuole elementari" - e il filtro le leggeva
    come ANNI, perche' eta_da_testo() prende i numeri e basta:

        "1a e 2a media"            -> fascia  1-2   (aveva 11-12)
        "3a media e 1a superiore"  -> fascia  1-3   (aveva 13-14)
        "da 2a superiore"          -> fascia  2-18  (aveva 15-18)
        "3a media"                 -> fascia  3-18  (aveva 13)
        "scuole elementari"        -> NESSUNA       (aveva 6-10)

    Cosa si vedeva: filtrando 0-3 anni uscivano tutti i corsi di atletica delle
    medie e delle superiori (le fasce 1-2, 2-18 e 3-18 toccano tutte lo 0-3), e
    filtrando 6-8 anni ne usciva UNO SOLO - la 3a media, l'unico la cui fascia
    sbagliata arrivava fin la'. Chi cerca un corso per un bambino di 7 anni si
    vedeva proposto un corso per quattordicenni, e non vedeva le elementari.

    Il numero davanti alla classe si conta DENTRO il ciclo: 1a media = 11 anni,
    3a media = 13, 2a superiore = 15. Senza numero vale il ciclo intero.

    "da"/"a partire" apre in alto fino a 18, come per le eta' a parole: "da 2a
    superiore" e' un corso che accoglie anche i piu' grandi.
    """
    import re as _re
    t = (testo or '').strip().lower()
    if not t:
        return None
    # Dove comincia ogni parola di ciclo, in ordine di comparsa.
    punti = []
    for parole, lo, hi in CICLI:
        for p in parole:
            for m in _re.finditer(p, t):
                punti.append((m.start(), lo, hi))
                break       # una volta per sinonimo: "media"/"medie" e' lo stesso
    if not punti:
        return None
    punti.sort()
    anni = []
    prima = 0
    for pos, lo, hi in punti:
        # I numeri che stanno PRIMA di questa parola e dopo la precedente sono i
        # suoi: in "3a media e 1a superiore" il 3 e' della media e l'1 della
        # superiore.
        numeri = [int(x) for x in _re.findall(r'\d{1,2}', t[prima:pos])]
        prima = pos
        validi = [n for n in numeri if 1 <= n <= (hi - lo + 1)]
        if validi:
            anni += [lo + n - 1 for n in validi]
        else:
            anni += [lo, hi]
    if not anni:
        return None
    basso, alto = min(anni), max(anni)
    if _re.search(r'\b(da|dai|dalla|partire)\b', t) and alto < 18:
        alto = 18
    return (basso, alto) if 0 <= basso <= alto <= 25 else None


def eta_da_testo(testo):
    """La fascia (lo, hi) letta da un'eta' SCRITTA A PAROLE, o None.

    Nasce dal feedback di Giovanni del 26/08/2026 - "nella schedina manca
    l'eta': fondamentale, altrimenti non funzionano i filtri" - e dalla ragione
    per cui mancava: eta_range() la ricava dalle ANNATE, e una scuola di musica
    le annate non le stampa. Sui quattro volantini di Crome c'era scritto "per
    bambini 3-5 anni", "a partire dai 4 anni", "non ci sono limiti d'eta'":
    informazione buona, che nessun filtro poteva leggere.

    E' un'altra cosa dalle annate, e non le sostituisce: un'annata slitta di un
    anno a ogni stagione ("Under 8" = 2018-2019, poi 2019-2020), un'eta'
    stampata su un volantino no - "dai 3 ai 5 anni" descrive il corso, non una
    leva di nati. Per questo qui si puo' leggere senza che invecchi.

    Tre forme, e basta quelle: "3-5 anni" (due numeri), "dai 4 anni" (da la' in
    su), "fino a 10 anni" (da zero a la'). "Tutte le eta'" non da' nessuna
    fascia a posta: non e' un filtro, e' l'assenza di filtro.

    L'unita' la legge _eta_numeri(): "0-12 mesi" e' la fascia 0-1, non 0-12.
    """
    import re as _re
    t = (testo or '').strip().lower()
    if not t:
        return None
    # Le CLASSI prima dei numeri nudi, o si legge "1a e 2a media" come la fascia
    # 1-2 ANNI. Vedi eta_da_classi(): e' il caso vero del 03/09/2026.
    # Ma se la cella scrive ANCHE gli anni ("3-6 anni scuola dell'infanzia"),
    # vincono quelli: vedi _eta_esplicita(). Senza classi non cambia niente.
    # Un numero solo, senza "dai" o "fino a", accanto a una classe e' una
    # glossa ("3a media (13 anni)"), non una fascia aperta: lì vince la classe.
    classi = eta_da_classi(t)
    if classi:
        numeri = _eta_esplicita(t)
        if not numeri or (len(numeri) == 1 and not _re.search(
                r'\b(da|dai|dal|dalla|partire|fino|entro|max|massimo)\b', t)):
            return classi
    else:
        numeri = _eta_numeri(t)
    if not numeri:
        return None
    if len(numeri) >= 2:
        lo, hi = min(numeri[:2]), max(numeri[:2])
    elif _re.search(r'\b(fino|entro|max|massimo)\b', t):
        lo, hi = 0, numeri[0]
    else:
        # "dai 4 anni", "a partire dai 4 anni", "4+": il tetto e' quello del
        # sito (18), non 25: sopra i 18 non e' piu' un corso per bambini e la
        # fascia larghissima farebbe comparire il corso in ogni filtro.
        lo, hi = numeri[0], 18
    return (lo, hi) if 0 <= lo <= hi <= 25 else None


def _annate_nella_cella_eta(c):
    """La riga da dare a eta_range() quando le ANNATE sono finite nella cella
    "Eta". None se li' dentro di anni a quattro cifre non ce n'e'.

    Serve perche' quella colonna la scrivono anche le PERSONE - dal foglio, e dal
    modulo con cui il partner corregge un corso - e una scuola che ragiona per
    leve scrive "Anni di nascita 2021-2022" dove le viene comodo. La fonte
    (annate_dall_eta nel downloader) raddrizza quello che passa di la'; questo
    tiene su il resto.
    """
    if str(c.get('annate') or '').strip() or not _numeri4(c.get('eta')):
        return None
    return {'annate': c.get('eta'), 'stagione': c.get('stagione')}


def eta_min_max(c):
    """La fascia da usare PER FILTRARE: prima le annate, poi l'eta' scritta.

    Sta a parte da eta_range() a posta, e le due coppie non vanno confuse:
    eta_range() e' la gemella di _attivitaEtaRange in app.js (repo daop-mobile) e
    le due devono restare identiche; il RIPIEGO che sta qui ha da oggi il suo
    gemello, _attivitaEtaFallback, portato di la' il 07/09/2026.

    Fino a quel giorno qui c'era scritto che di la' il ripiego "non c'e' ancora" e
    che quindi il gemello "non e' rotto - fa quello che ha sempre fatto". La prima
    meta' era vera, la seconda no, e il numero che lo dice e' questo: 26 righe su
    26 hanno le annate VUOTE, cioe' la coppia gemella non produce niente per
    nessuno e tutta l'eta' dei corsi passa di qui. Su Ginetto "dai 4 anni" si
    leggeva 4-4 e le classi non si leggevano affatto.

    Se nasce una forma nuova (una classe, un "a partire da"), si tocca su tutte e
    due le sponde: guardia di qua tests/corsi.js, di la' _test-attivita.mjs.
    """
    finta = _annate_nella_cella_eta(c)
    return (eta_range(c) or (eta_range(finta) if finta else None)
            or eta_da_testo(c.get('eta')))


def eta_testo(c):
    """L'eta' come la legge la riga chiusa. E deve dire quello che dice il FILTRO.

    UN'ETA' SCRITTA IN CLASSI NON PORTA NESSUN NUMERO (07/09/2026). Il
    03/09 eta_da_classi() ha insegnato al filtro a leggere "scuole
    elementari" come la fascia 6-10 anni, e quel giorno la meta' che si
    STAMPA e' rimasta indietro: la riga continuava a portare la cella del
    foglio cosi' com'era. Il 07/09 l'ASD Atletica Mondovi' ha accesso i suoi
    poli e in pagina sono comparse quattro righe cosi' -

        "scuole elementari · 5 comuni"          filtro 6-10 anni
        "1a e 2a media · 5 comuni"              filtro 11-12 anni
        "3a media e 1a superiore · 4 comuni"    filtro 13-14 anni
        "3a media · Murazzano"                  filtro 13 anni

    - cioe' l'unica colonna dei tre dati in riga che si puo' confrontare col
    filtro non era confrontabile: chi sceglie "6-8 anni" nella tendina si
    trova una riga che di anni non ne nomina nessuno. Ed e' la cosa che
    tests/corsi.js sorveglia da sempre ("se no il filtro e la riga direbbero
    due cose"), che infatti e' diventata rossa quella notte.

    Le parole della societa' restano PRIME, e non e' cortesia: "scuole
    elementari" e' quello che c'e' sulla locandina e quello che un genitore
    riconosce del proprio figlio senza fare il conto. Gli anni le seguono fra
    parentesi, perche' sono l'unita' su cui filtra la pagina.

    Se la cella dice GIA' gli anni ("dai 4 anni", "3-5 anni") non si aggiunge
    niente: la si stampa com'e', come e' sempre stato.
    """
    finta = _annate_nella_cella_eta(c)
    r = eta_range(c) or (eta_range(finta) if finta else None)
    if r:
        return (f"{r[0]} {'anno' if r[0] == 1 else 'anni'}" if r[0] == r[1]
                else f"{r[0]}-{r[1]} anni")
    t = (c.get('eta') or '').strip()
    if not t or re.search(r'\bann', t.lower()):
        return t
    classi = eta_da_classi(t)
    if not classi:
        return t
    lo, hi = classi
    anni = f"{lo} anni" if lo == hi else f"{lo}-{hi} anni"
    return f"{t} ({anni})"


# ── LA PROVA CHE PORTA UNA DATA, E LA DATA E' PASSATA (05/09/2026) ────
#
# La cella Prova e' testo libero, e il commento dentro card() lo diceva gia' dal
# 21/08: "nel foglio la colonna Prova non dovrebbe portare date: se ne porta,
# sono date che nessuno viene ad aggiornare". Quel "nessuno" adesso e' misurato.
# Il 05/09/2026 i due corsi di Deborah Dalmasso dicevano "Primo incontro
# gratuito · lunedi 7 settembre (open day)", e il 7 settembre era due giorni
# dopo: passato quello, la riga sarebbe rimasta li' a invitare a una data finita.
#
# Tutto il resto della pagina si autopulisce - un evento passa e sparisce, una
# riga con la Scadenza esce da qui sotto, un open day finito non si annuncia
# (openday(), "sarebbe un invito a una porta chiusa") - questa cella era l'unica
# che non lo faceva, ed e' anche l'unica che una societa' scrive per invitarti.
#
# TRE REGOLE, e sono le stesse che valgono gia' altrove in questo file:
#   - si toglie la CELLA, non la riga. Il corso resta: quello che e' scaduto e'
#     l'invito, non il corso;
#   - una cella ILLEGGIBILE non toglie niente ("su appuntamento", "gratuita a
#     ottobre", "prima lezione libera"). E' la regola della Scadenza: una data
#     scritta di fretta non deve far sparire un dato buono. Serve un GIORNO e un
#     MESE - un mese da solo non dice quando;
#   - con piu' date ("10, 17 e 24 settembre") la riga vive finche' non e' passata
#     l'ULTIMA, che e' l'occasione a cui si fa ancora in tempo.
#
# Il separatore numerico ammesso e' solo la barra (7/9, 07/09/2026). Il trattino
# NO, ed e' voluto: "corso 7-9 anni" diventerebbe il 7 settembre, cioe' una
# fascia d'eta' che cancella una prova buona. E siccome anche la barra la usa
# qualcuno per le eta' ("corso 7/9 anni"), la data seguita da "anni" non conta:
# e' la stessa trappola, e costa una riga guardarla.
_RE_PROVA_TESTO = re.compile(r'\b(\d{1,2})\s*[°º]?\s+(?:di\s+)?([a-zA-Z]{3,9})\b')
_RE_PROVA_NUM = re.compile(r'\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b(?!\s*anni)')


def _mese_scritto(parola):
    """Il numero del mese da una parola italiana, intera o abbreviata. 0 se non lo e'."""
    p = (parola or '').strip().lower()
    for i, nome in enumerate(G.MESI_LUNGHI, start=1):
        if p == nome or (len(p) >= 3 and nome.startswith(p)):
            return i
    return 0


def _con_anno(giorno, mese, oggi):
    """La data giorno/mese nell'anno che la mette PIU' VICINA a oggi. None se non esiste.

    L'anno nella cella non c'e' quasi mai ("mercoledi 24 settembre"), e metterci
    sempre quello corrente sbaglia due volte l'anno: a dicembre "10 gennaio" e'
    l'anno prossimo, a gennaio "20 dicembre" e' quello passato. Fra i tre
    candidati vince il piu' vicino, che e' quello che intendeva chi ha scritto.
    """
    scelte = []
    for anno in (oggi.year - 1, oggi.year, oggi.year + 1):
        try:
            scelte.append(datetime.date(anno, mese, giorno))
        except ValueError:
            pass            # 31 novembre: non e' una data, e non lo diventa
    return min(scelte, key=lambda d: abs((d - oggi).days)) if scelte else None


def date_nel_testo(testo, oggi=None):
    """Le date GIORNO+MESE che si riconoscono in un testo libero. [] se non ce ne sono."""
    oggi = oggi or datetime.date.today()
    fuori = []
    for giorno, parola in _RE_PROVA_TESTO.findall(testo or ''):
        mese = _mese_scritto(parola)
        if mese:
            d = _con_anno(int(giorno), mese, oggi)
            if d:
                fuori.append(d)
    for giorno, mese, anno in _RE_PROVA_NUM.findall(testo or ''):
        mese = int(mese)
        if not 1 <= mese <= 12:
            continue        # 17/30 non e' una data: e' un orario scritto storto
        if anno:
            a = int(anno)
            try:
                fuori.append(datetime.date(a + 2000 if a < 100 else a,
                                           mese, int(giorno)))
            except ValueError:
                pass
        else:
            d = _con_anno(int(giorno), mese, oggi)
            if d:
                fuori.append(d)
    return fuori


def prova_ancora_valida(testo, oggi=None):
    """La cella Prova si puo' ancora stampare? Vero anche quando non c'e' data."""
    date = date_nel_testo(testo, oggi)
    if not date:
        return True
    return max(date) >= (oggi or datetime.date.today())


# ── COME CI SI ISCRIVE (19/09/2026) ───────────────────────────────────
#
# La colonna `Iscrizioni` stava in COLONNE dal primo giorno e non si stampava da
# nessuna parte: l'unico posto in cui finiva era il cartellino "Iscrizioni
# aperte/chiuse", tolto il 21/08/2026 su richiesta di Giovanni ("un dato che
# scade in silenzio e che nessuno viene ad aggiornare"). Con il cartellino e'
# uscito anche il TESTO, che e' un'altra cosa: "Iscriversi tramite WhatsApp al
# 3398550332" non e' uno stato che invecchia, e' l'istruzione per entrare.
#
# I numeri del 19/09, contati sul foglio: la cella e' piena su 19 righe su 97, e
# su SEI di quelle il Contatto e' VUOTO - cioe' li' dentro c'era l'unica
# indicazione su come si entra in quel corso, e in pagina non compariva. Nei
# CENTRI la stessa colonna e' alias di `sito` da sempre (genera_centri.py) e
# diventa il bottone "Informazioni e iscrizioni": nei corsi no. Era una
# dimenticanza, non una scelta.
#
# LA LEZIONE DEL 21/08 NON SI RIAPRE, ed e' il motivo per cui questa cella passa
# dalla stessa guardia della Prova (vedi prova_ancora_valida): se porta una data
# ed e' passata, si toglie la CELLA - non la riga. Un "entro il 30 settembre"
# letto a ottobre e' precisamente il dato che scade in silenzio.
_RE_URL = re.compile(r'https?://[^\s<>"\')]+')

# LO STATO DELLE ISCRIZIONI RESTA FUORI, ed e' la meta' della decisione del
# 21/08 che non si tocca. Quel giorno e' uscito un cartellino che diceva
# "Iscrizioni aperte/chiuse", e la ragione - scritta in card() e difesa da
# tests/corsi.js - e' che e' un dato che scade in silenzio: "alla pallavolo si
# entra quasi sempre, a un corso di teatro quasi mai, e la risposta vera ce l'ha
# la societa'". Una riga che dice "Aperte" a gennaio e' peggio di nessuna riga.
#
# Quello che torna in pagina dal 19/09/2026 e' l'ISTRUZIONE - "iscriversi
# tramite WhatsApp al ...", il link del modulo - che e' un'altra cosa e non
# invecchia allo stesso modo. Quando la cella, invece, dichiara che si e' aperti
# o chiusi, vince la regola vecchia e la cella si toglie: e' esattamente il
# dato che nessuno viene ad aggiornare.
# Niente apostrofi dentro questa espressione, ed e' una precauzione pratica:
# "gia'" e "e'" scritti all'italiana chiuderebbero la stringa. Le due grafie non
# servono - "iscrizioni gia' aperte" contiene comunque "iscrizioni ... aperte".
_RE_STATO_ISCRIZIONI = re.compile(
    # Fino a tre parole in mezzo: ci sta "le iscrizioni non sono ancora
    # aperte", che e' lo stesso dato scritto al contrario.
    r'iscrizioni\s+(?:\w+\s+){0,3}?(?:aperte|chiuse|riaperte|terminate)'
    r'|(?:a\s+)?numero\s+chiuso'
    r'|posti\s+(?:esauriti|terminati)'
    r'|al\s+completo'
    r'|sold\s*out', re.I)


def stato_iscrizioni(testo):
    """La cella dice se si e' aperti o chiusi? Allora non si stampa.

    Non e' un giudizio sulla frase intera: basta che ci sia dentro, perche' e'
    quella meta' a invecchiare. "Iscrizioni aperte, si scrive in segreteria"
    diventa falsa in tre mesi tutta insieme.
    """
    return bool(_RE_STATO_ISCRIZIONI.search(testo or ''))


def _gia_nei_contatti(testo, contatto):
    """I recapiti che questa cella ha in comune con la riga Contatti.

    Serve a non stampare due volte lo stesso numero cliccabile nella stessa
    scheda, e il motivo e' doppio (19/09/2026).

    Per chi legge: "Iscrizioni: info e iscrizioni al 346 812 7680" con due righe
    sotto "Contatti: 3468127680" e' la stessa ripetizione che le schede realta'
    tolgono quando c'e' gia' una pagina dedicata.

    E per chi misura: daop-track.js ha un antirimbalzo - stesso evento e stessa
    destinazione entro 800 ms non contano due volte, perche' il doppio tocco sul
    telefono e' comune - quindi il secondo `tel:` identico nella stessa scheda
    non produce nessun `click_telefono`. Il 19/09 in tests/corsi.js era "1 clic
    su 161 non attribuito", ed era esattamente questo.

    Si confrontano le sole CIFRE (e le mail per esteso): "346 812 7680" e
    "3468127680" sono lo stesso numero scritto in due modi.
    """
    def cifre(s):
        return {re.sub(r'\D', '', x) for x in re.findall(r'[\d\s.\-/+]{7,}', s or '')}

    def mail(s):
        return {x.lower() for x in re.findall(r'[\w.+-]+@[\w-]+\.[\w.-]+', s or '')}

    return (cifre(testo) & cifre(contatto)) | (mail(testo) & mail(contatto))


def _pezzo_contatti(x, doppi=frozenset()):
    """contatti_html su un frammento, senza mangiarne gli spazi ai bordi.

    contatti_html fa strip() sul testo che riceve - giustamente, e' nata per una
    cella intera - e qui invece i frammenti stanno attaccati a un link: senza
    questo si leggerebbe "Prenota qui:https://...".

    `doppi` sono i recapiti che la scheda ha gia' nella riga Contatti: quelli
    qui restano testo, e il frammento si scherma e basta.
    """
    if not x:
        return ''
    if doppi:
        cifre = {re.sub(r'\D', '', y) for y in re.findall(r'[\d\s.\-/+]{7,}', x)}
        mail = {y.lower() for y in re.findall(r'[\w.+-]+@[\w-]+\.[\w.-]+', x)}
        if (cifre | mail) & doppi:
            return html_mod.escape(x)
    dentro = G.contatti_html(x)
    if not dentro:
        return ' ' if x.strip() == '' else ''
    return (' ' if x[:1].isspace() else '') + dentro + (' ' if x[-1:].isspace() else '')


def iscrizioni_html(testo, contatto=''):
    """La cella come si legge in pagina: i recapiti e gli indirizzi cliccabili.

    Numeri e mail li fa contatti_html, la STESSA della riga "Contatti": due
    riconoscimenti diversi per la stessa cosa divergono al primo caso storto.
    Qui si aggiunge solo l'indirizzo web, che li' non e' previsto e in questa
    colonna capita - "https://teachernoemi.my.canva.site/corsi" e' un modulo
    d'iscrizione, e stampato come testo non ci porta nessuno.

    rel="sponsored" come per "Scopri il corso": la presenza nella guida e' una
    sola ed e' pagata (21/08/2026), e un link commerciale che passa PageRank e'
    uno schema di link.

    `contatto` e' la cella Contatti della stessa scheda: quando il recapito e'
    quello - il caso normale, "info e iscrizioni al <lo stesso numero>" - qui
    resta TESTO, e il link cliccabile lo tiene la riga Contatti che e' il suo
    posto. Vedi _gia_nei_contatti per le due ragioni.
    """
    t = (testo or '').strip()
    if not t:
        return ''
    doppi = _gia_nei_contatti(t, contatto)
    pezzi, pos = [], 0
    for m in _RE_URL.finditer(t):
        u = m.group(0).rstrip('.,;:')
        pezzi.append(_pezzo_contatti(t[pos:m.start()], doppi))
        pezzi.append(f'<a href="{G.esc(u)}" rel="sponsored noopener" '
                     f'target="_blank">{G.esc(u)}</a>')
        pos = m.start() + len(u)
    pezzi.append(_pezzo_contatti(t[pos:], doppi))
    return ''.join(pezzi)


def leggi_corsi():
    """Le righe della tab, filtrate sulla stagione in corso.

    Distingue due esiti, come leggi_centri():
      []   il foglio l'abbiamo letto e non c'e' niente -> si puo' riscrivere;
      None il foglio non l'abbiamo letto (rete, tab sparita, intestazione
           irriconoscibile) -> chi non sa niente non riscrive una pagina piena.

    Non e' teoria: il 19/08, alla prima run vera, un generatore che non faceva
    questa distinzione ha pubblicato "0 corsi" su una pagina che ne aveva 5."""
    testo = None
    for tab in TABS:
        try:
            t = _scarica(tab)
        except Exception as err:
            print(f"[genera_corsi] tab '{tab}' non leggibile ({err})")
            continue
        righe = [r for r in csv.reader(io.StringIO(t)) if any(x.strip() for x in r)]
        if righe and any(_e_intestazione(r) for r in righe):
            print(f"[genera_corsi] tab '{tab}': {len(righe) - 1} righe")
            testo = t
            break
        # I due casi si stampano diversi apposta: "manca Nome" e' una tab
        # storta da sistemare nel foglio, "c'e' Nome ma non le chiavi" e' quasi
        # sempre gviz che ha risposto con un'altra tab.
        if righe and any(_mappa(r).get('nome') is not None for r in righe):
            print(f"[genera_corsi] tab '{tab}': c'e' 'Nome' ma nessuna fra "
                  f"{', '.join(CHIAVI_CORSO)} — questo non e' un foglio di "
                  f"corsi (Luoghi ed Eventi hanno 'Nome' anche loro): "
                  f"non lo pubblico")
        else:
            print(f"[genera_corsi] tab '{tab}': nessuna colonna 'Nome' riconosciuta")
    if testo is None:
        return None

    righe = [r for r in csv.reader(io.StringIO(testo)) if any(x.strip() for x in r)]
    hi = next(i for i, r in enumerate(righe) if _e_intestazione(r))
    idx = _mappa(righe[hi])
    ignorate = [h.strip() for i, h in enumerate(righe[hi])
                if h.strip() and i not in idx.values()]
    print(f"[genera_corsi] colonne riconosciute: {', '.join(sorted(idx))}")
    if ignorate:
        print(f"[genera_corsi] colonne ignorate (aggiungere un alias in COLONNE "
              f"se servono): {', '.join(ignorate)}")

    avvio = stagione_avvio()
    oggi = datetime.date.today()
    out, vecchi, scaduti, prove = [], 0, 0, []
    # Le celle "Iscrizioni" con la data passata si contano A PARTE da quelle
    # della Prova (19/09/2026): sono due celle diverse, scritte da due mani
    # diverse, e sommarle vorrebbe dire non sapere piu' quale delle due regole
    # ha lavorato il giorno che una delle due sbaglia. E' la stessa ragione per
    # cui 'vecchi' e 'scaduti' non sono mai stati sommati.
    iscrizioni_vecchie = []
    for r in righe[hi + 1:]:
        def val(campo):
            i = idx.get(campo)
            return (r[i].strip() if i is not None and i < len(r) else '')
        if not val('nome'):
            continue
        c = {campo: val(campo) for campo in COLONNE}
        _url_nei_campi(c)
        # Una riga SENZA stagione non si scarta: c'e' chi non ragiona per
        # stagioni (un doposcuola tutto l'anno). Si scartano solo le stagioni
        # dichiarate e passate.
        st = _numeri4(c['stagione'])
        if st and int(st[0]) < avvio:
            vecchi += 1
            continue
        # La scadenza DOPO la stagione, e i due conti restano separati: sono due
        # motivi diversi di non pubblicare una riga, e sommarli vorrebbe dire non
        # sapere piu' quale dei due sta lavorando il giorno che uno dei due
        # sbaglia.
        #
        # Cella vuota o illeggibile -> il corso RESTA. E' la stessa regola dei
        # centri e dell'app: una data scritta di fretta ("a fine stagione") non
        # deve far sparire un corso buono. La data e' INCLUSA: un corso valido
        # "fino al 17 ottobre" si vede tutto il 17.
        fine = G.pdate(c['scadenza'])
        if fine and fine < oggi:
            scaduti += 1
            continue
        # LA PROVA CON LA DATA PASSATA: via la CELLA, non la riga. La regola sta
        # scritta per esteso sopra prova_ancora_valida().
        #
        # Il conto e' il TERZO, separato dagli altri due apposta: qui non e'
        # sparito un corso, e' sparita una riga di dettaglio. Se un giorno
        # questa regola sbaglia il danno e' un invito in meno, non un corso in
        # meno, e i due numeri non devono potersi confondere - e' la stessa
        # ragione per cui 'vecchi' e 'scaduti' non sono mai stati sommati.
        if c['prova'] and not prova_ancora_valida(c['prova'], oggi):
            prove.append((c['nome'], c['prova']))
            c['prova'] = ''
        # E la stessa cosa per "come ci si iscrive": e' l'altra cella che una
        # societa' scrive per farti entrare, e dal 19/09 si stampa - quindi da
        # oggi puo' anche restare li' a nominare un termine gia' passato.
        if c['iscrizioni'] and (not prova_ancora_valida(c['iscrizioni'], oggi)
                                or stato_iscrizioni(c['iscrizioni'])):
            iscrizioni_vecchie.append((c['nome'], c['iscrizioni']))
            c['iscrizioni'] = ''
        out.append(c)
    if vecchi:
        print(f"[genera_corsi] {vecchi} righe di stagioni passate, fuori dall'elenco")
    if scaduti:
        print(f"[genera_corsi] {scaduti} righe con la Scadenza passata, "
              f"fuori dall'elenco")
    # Queste si stampano UNA PER UNA, col testo che c'era dentro. Le altre due
    # sono numeri perche' sono righe che qualcuno aveva gia' deciso di far
    # scadere; una Prova tolta invece e' una cosa che una societa' aveva scritto
    # per essere letta, e chi legge il log deve poter dire "quella andava
    # RINNOVATA, non lasciata scadere" senza riaprire il foglio.
    if prove:
        print(f"[genera_corsi] {len(prove)} celle Prova con la data passata, "
              f"tolte dalla scheda (il corso resta pubblicato):")
        for nome, testo in prove:
            print(f"[genera_corsi]   - {nome}: {testo!r}")
    # Una per una come le Prove, e per la stessa ragione: e' una frase che
    # qualcuno aveva scritto per essere letta, e chi legge il log deve poter
    # dire "quella andava RINNOVATA, non lasciata scadere".
    if iscrizioni_vecchie:
        print(f"[genera_corsi] {len(iscrizioni_vecchie)} celle Iscrizioni tolte "
              f"dalla scheda - data passata, o dichiarano aperto/chiuso "
              f"(il corso resta pubblicato):")
        for nome, testo in iscrizioni_vecchie:
            print(f"[genera_corsi]   - {nome}: {testo!r}")
    return out


def _registro():
    """Il registro delle pagine evento, letto una volta sola e indicizzato per
    nome. E' la stessa fonte da cui nascono le schede: qui serve solo a
    risolvere il nome di un open day nella sua pagina e nella sua data."""
    if _registro.cache is None:
        _registro.cache = {}
        for slug, rec in G.carica_registro().items():
            chiave = G.slugify(rec.get('nome') or '')
            if chiave:
                _registro.cache.setdefault(chiave, []).append((slug, rec))
    return _registro.cache


_registro.cache = None


def openday(c, oggi=None):
    """La riga "Open day" di un corso: quando e', e il link alla sua scheda.

    IL LEGAME SI SCRIVE UNA VOLTA, nella colonna OpenDay del corso, e il valore
    e' il NOME dell'evento copiato dalla tab Eventi. Non un codice: un codice
    andrebbe inventato e ricordato, il nome ce l'hai gia' davanti. E la
    direzione e' questa e non l'opposta perche' un open day serve PIU' corsi —
    la PGS ne fa uno per cinque squadre: cosi' e' lo stesso nome in cinque
    celle, invece di cinque corsi elencati dentro una cella dell'evento.

    L'open day sta nella tab Eventi e non qui perche' HA UNA DATA, cioe' e' un
    evento: da li' si prende da solo la scheda, il calendario, il JSON-LD, la
    pagina del comune e il messaggio del giovedi' sul canale. Nessuna di quelle
    superfici va costruita una seconda volta.

    NON si ricalcola lo slug con slug_evento(): si cerca nel registro, che lo
    slug se lo porta scritto. Cosi' il legame non dipende dalle regole dello
    slug ne' dal fatto che nel foglio la citta' sia scritta giusta — e
    slug_evento() senza citta' restituisce "<nome>-evento", che sarebbe una
    pagina che non esiste.

    Un nome che non trova niente NON stampa un link rotto: tace, come fa
    link_luoghi() con le ancore inesistenti. Un link che scarica su una pagina
    sbagliata e' peggio di nessun link."""
    voce = (c.get('openday') or '').strip()
    if not voce:
        return None
    # UN OPEN DAY CHE IN AGENDA NON C'E'. Succede, e non e' un caso storto: la
    # realta' annuncia l'open day sul proprio sito settimane prima che l'evento
    # arrivi nel foglio, e finche' non c'e' la riga non c'e' la scheda. Allora
    # la cella porta l'indirizzo, e dopo una barra verticale la data e l'ora
    # scritte come vanno lette:
    #     https://esempio.it/corsi | Martedi' 22 settembre 2026 | 17:30
    # Il rimando esce dal sito e lo dice. Se la data manca resta il solo link:
    # meglio un link giusto senza data che una data inventata.
    # E' un ripiego DICHIARATO, non la strada maestra. Quando l'evento entra in
    # agenda si rimette il nome e si riprendono scheda, locandina, calendario,
    # JSON-LD e pagina del comune, che un link a casa d'altri non da'.
    if voce.lower().startswith(('http://', 'https://')):
        pezzi = [x.strip() for x in voce.split('|')]
        return {'url': pezzi[0],
                'quando': pezzi[1] if len(pezzi) > 1 else '',
                'ora': pezzi[2] if len(pezzi) > 2 else ''}
    trovati = _registro().get(G.slugify(voce))
    if not trovati:
        return None
    oggi = oggi or datetime.date.today()
    # Un open day passato non si annuncia: sarebbe un invito a una porta chiusa.
    # Fra piu' edizioni con lo stesso nome vince la prima che deve ancora
    # finire, che e' quella a cui si fa ancora in tempo ad andare.
    futuri = []
    for slug, rec in trovati:
        # Una scheda SPOSTATA porta lo stesso nome e la stessa data di quella
        # nuova, e a pari data vinceva l'ordine alfabetico: "<nome>-evento" (la
        # riga senza Citta') batte "<nome>-<citta'>", cioe' il link andava al
        # cartello "si e' spostata" (02/10/2026, La Canunia). Una RITIRATA per
        # la stessa ragione di eventi_a_nome_di(): e' una nostra smentita.
        if rec.get('spostata') or rec.get('ritirata'):
            continue
        try:
            di = datetime.date.fromisoformat(rec['d_start'])
            df = datetime.date.fromisoformat(rec['d_end'])
        except (KeyError, TypeError, ValueError):
            continue
        if df >= oggi:
            futuri.append((di, df, slug, rec))
    if not futuri:
        return None
    di, df, slug, rec = min(futuri, key=lambda x: (x[0], x[2]))
    return {'url': f"/eventi/{slug}.html",
            'quando': G.periodo_esteso({'d_start': di, 'd_end': df}),
            'ora': (rec.get('ora') or '').strip()}


def _a_openday(od, testo):
    """Il link di un open day, dentro il sito o fuori.

    Un rimando che porta via dal sito lo deve dire prima che uno ci clicchi:
    scheda nuova e rel="noopener", come ogni altro link a casa d'altri qui
    dentro. Sta in una funzione perche' i punti che lo stampano sono due — la
    riga del corso e la scheda della realta' — e divergerebbero al primo
    ritocco."""
    if od['url'].startswith('http'):
        return (f'<a href="{G.esc(od["url"])}" target="_blank" rel="noopener">'
                f'{testo}</a>')
    return f'<a href="{od["url"]}">{testo}</a>'


# ── LA TAB "Realta": una riga per societa', non per corso ─────────────────
#
# Giovanni (21/08/2026) vuole che #r-pgs-roccavione sia la scheda della societa':
# logo, descrizione, comune, indirizzo, sito, contatti, attivita' che organizza,
# corsi, appuntamenti speciali. Nella tab Attivita niente di tutto questo esiste,
# e non ci deve stare: sarebbero lo stesso logo e la stessa descrizione ricopiati
# su cinque righe, che e' il modo piu' sicuro di farli divergere.
#
# Quindi una tab a parte, LETTA SE C'E'. Se non c'e' la scheda si costruisce
# lo stesso, con quello che si ricava dai corsi (comuni, discipline, sede, sito,
# contatto): meno ricca, mai vuota, mai rotta. E' la regola di link_luoghi() —
# quello che manca non si stampa, non si inventa.

def _url_assoluto(v):
    """Un indirizzo scritto nel foglio senza schema («www.sito.it») diventa
    https://. Senza, nell'HTML era un link relativo (daop.it/corsi/www.sito.it,
    un 404) e nei dati strutturati un sameAs non valido: Search Console lo ha
    segnalato come «Tipo di valore non corretto» il 28/11/2026. Stessa regola
    di url_sito() in genera_luoghi.py. Un testo che non sembra un indirizzo
    (spazi, niente punto) resta com'e'."""
    v = (v or '').strip()
    if not v or v.startswith(('http://', 'https://', 'mailto:', '/')):
        return v
    if ' ' in v or '.' not in v:
        return v
    return 'https://' + v


def _url_nei_campi(d):
    for campo in ('sito', 'instagram', 'facebook'):
        if d.get(campo):
            d[campo] = _url_assoluto(d[campo])
    return d

COLONNE_REALTA = {
    # 'nome' NON accetta la parola secca "Nome", ed e' apposta: vedi il commento
    # su gviz sopra. Se la tab non esiste, gviz risponde col PRIMO foglio del
    # documento, che e' Luoghi — e Luoghi ha "Nome", "Descrizione", "Indirizzo",
    # "Citta'", "Website", "Telefono", "Email". Chiedendo una colonna che si
    # chiami "Organizzatore" (o "Realta'", o "Societa'") il ripiego non passa,
    # perche' quella colonna Luoghi non ce l'ha.
    'nome': ('organizzatore', 'realtà', 'realta', 'società', 'societa',
             'ente', 'associazione', 'nome realtà', 'nome realta'),
    # Lo STATO della trattativa, e da qui dipende se la pagina entra in Google
    # (vedi confermata()). Una parola in una cella, scritta da una persona: e'
    # l'unico passaggio del giro che una persona deve fare.
    'stato': ('stato', 'stato scheda', 'fase'),
    # L'OCCHIELLO: la riga sotto il nome, in cima alla pagina. Se c'e' vince su
    # quella calcolata dalle categorie dei corsi (vedi pagina_realta).
    'occhiello': ('occhiello', 'claim', 'sottotitolo', 'motto', 'payoff'),
    'descr': ('descrizione', 'descrizione breve', 'presentazione', 'note'),
    'logo': ('logo', 'immagine', 'stemma'),
    'citta': ('città', 'citta', 'comune', 'paese'),
    'indirizzo': ('indirizzo', 'sede', 'via'),
    'sito': ('sito', 'website', 'sito web', 'link', 'url'),
    'tel': ('telefono', 'tel', 'cellulare', 'contatto'),
    'email': ('email', 'mail', 'e-mail', 'posta'),
    # Due colonne e non una "Social" sola: chi compila il foglio incolla un URL
    # per volta, e una colonna unica diventa "ig: @tizio, fb: pagina" — cioe' un
    # testo da cui il generatore non ricava un link. Sono anche le due tappe
    # finali del percorso che si restituisce alle realta' (sito, telefono,
    # email, social) e senza un link cliccabile quella colonna resta vuota per
    # sempre: daop-track.js riconosce instagram.com e facebook.com da se'.
    'instagram': ('instagram', 'ig', 'profilo instagram'),
    'facebook': ('facebook', 'fb', 'pagina facebook'),
    # COME LA REALTA' CHIAMA I SUOI CORSI E LE SUE LEZIONI (02/10/2026). Vuote
    # dicono "corsi" e "lezioni"; piene cambiano la parola su tutta la pagina
    # della realta' (vedi Voce). Una parola sola per cella, al singolare o al
    # plurale: "percorsi", "sedute".
    'voce_corsi': ('parola corsi', 'chiama i corsi', 'nome dei corsi'),
    'voce_lezioni': ('parola lezioni', 'chiama le lezioni', 'nome delle lezioni'),
}


# ── IL LOGO DI UNA REALTA': dalla cella all'indirizzo ─────────────────────
#
# La cella "Logo" porta un NOME DI FILE, come la colonna Locandina degli eventi,
# e questo e' l'unico posto in cui quel nome diventa un indirizzo. Vale la stessa
# ragione di loc_path(): un f-string ricopiato in quattro punti e' un logo che si
# vede nella scheda e non nell'anteprima di WhatsApp il giorno che la cartella
# cambia nome.
#
# I LOGHI NON STANNO NEL BUCKET, stanno in git sotto assets/loghi. Sono la stessa
# cosa delle miniature: immagini piccole che compaiono in un ELENCO - corsi.html
# mostra la scheda di ogni societa', quindi una visita sola le scarica tutte - e
# il bucket ha un tetto di traffico che quella forma di uso aveva gia' sfondato
# una volta (08/08/2026, da ~10 a ~250 MB al giorno). In piu' il bucket viene
# potato ogni notte da chi non sa niente dei loghi: una societa' messa in bozza
# esce dalla pagina e sette giorni dopo il suo marchio non c'e' piu'.
#
# SE IL FILE NON C'E', NON SI STAMPA NIENTE. E' la regola di loc_path dopo il
# 07/09/2026: essendo questo l'unico punto in cui un nome diventa un indirizzo,
# basta tornare vuoto qui e spariscono insieme l'<img>, l'og:image e il "logo"
# dei dati strutturati. Una cella scritta a mano con un refuso fa una pagina
# senza marchio, non una pagina con un rettangolo rotto in cima.
DIR_LOGHI = os.path.join('assets', 'loghi')
HREF_LOGHI = '/assets/loghi'


def logo_path(valore):
    """URL del logo per il browser. Vuoto se la cella e' vuota o il file manca.

    Un indirizzo gia' scritto per esteso (http, o una / iniziale) resta com'e':
    la colonna si compila anche a mano, e chi ci ha incollato l'URL del proprio
    sito non deve vederselo cancellare da un controllo che riguarda i nostri file.
    """
    v = (valore or '').strip()
    if not v:
        return ''
    if v.startswith(('http://', 'https://', '/')):
        return v
    nome = os.path.basename(v.replace('\\', '/'))
    if not os.path.exists(os.path.join(ROOT, DIR_LOGHI, nome)):
        return ''
    # quote: i nomi che scrive il downloader sono slug ASCII, ma la colonna si
    # riempie anche a mano e uno spazio spezzerebbe l'attributo src.
    return f"{HREF_LOGHI}/{urllib.parse.quote(nome)}"


def logo_url(valore):
    """Lo stesso logo in forma ASSOLUTA, per og:image e per i dati strutturati.

    Non e' un vezzo: og:image con un indirizzo che comincia per "/" viene
    scartato da chi genera l'anteprima, e schema.org vuole URL assoluti. Erano
    i due punti in cui il valore della cella finiva grezzo dentro il meta."""
    p = logo_path(valore)
    if not p or p.startswith(('http://', 'https://')):
        return p
    return f"{SITE_URL}{p}"


TAB_REALTA = os.environ.get('REALTA_TAB')
TABS_REALTA = [TAB_REALTA] if TAB_REALTA else ['Realta', 'Realtà', 'Organizzatori']


def _mappa_realta(header):
    """Da intestazione a indice di colonna. VINCE L'ALIAS PIU' PRECISO.

    Prima vinceva la colonna piu' a SINISTRA, e su un foglio vissuto non e' la
    stessa cosa. Il 26/08/2026 la tab Realta aveva due colonne per il comune:
    "Comune" in D (rimasta da una versione vecchia) e "Città" in K, che e' quella
    che il downloader scrive. Il generatore leggeva D, cioe' la colonna vuota, e
    la pagina si salvava solo perche' _dati_realta ripiega sul comune dei corsi:
    su una societa' con la sede in un comune diverso da dove tiene i corsi
    avrebbe pubblicato quello sbagliato, e in silenzio.
    Ordinare per posizione nella lista degli alias risolve senza toccare il
    foglio di nessuno: il primo alias e' il nome canonico, quello che scriviamo
    noi, e i successivi restano ripieghi per le grafie di chi compila a mano.
    """
    out = {}
    for i, h in enumerate(header):
        h_norm = (h or '').strip().lower()
        for campo, alias in COLONNE_REALTA.items():
            if h_norm not in alias:
                continue
            preciso = alias.index(h_norm)
            if campo not in out or preciso < out[campo][0]:
                out[campo] = (preciso, i)
    return {campo: i for campo, (_p, i) in out.items()}


def leggi_realta(orgs):
    """Le schede delle realta', indicizzate per nome. {} se la tab non c'e'.

    `orgs` sono i nomi degli organizzatori che stanno davvero nei corsi, e sono
    il terzo airbag dopo il nome della colonna: una riga che non corrisponde a
    nessuna societa' in pagina viene buttata via. Cosi' anche se un giorno gviz
    rispondesse con un foglio a caso che per disgrazia ha una colonna
    "Organizzatore", quel foglio non riuscirebbe comunque a entrare in pagina.

    Il confronto e' sullo slug, cioe' a meno di maiuscole, accenti, spazi e
    punteggiatura AI BORDI: "crome in movimento" e "Crome in Movimento " sono la
    stessa societa' e non devono diventare due schede.

    ATTENZIONE a cosa NON fa, perche' qui c'era scritto il contrario e il
    contrario e' comodo da credere: slugify() non toglie la punteggiatura, la
    trasforma in trattini. "P.G.S. Roccavione" diventa `p-g-s-roccavione` e
    "PGS Roccavione" diventa `pgs-roccavione` - due slug diversi, quindi due
    societa' diverse in pagina, ognuna con la sua meta' dei corsi. Misurato il
    25/08/2026 con una prova, non dedotto. L'unico rimedio e' scrivere il nome
    allo stesso modo nel foglio: normalizzare piu' di cosi' vorrebbe dire
    decidere da soli che due nomi diversi sono lo stesso ente."""
    chiavi = {G.slugify(o) for o in orgs if o}
    for tab in TABS_REALTA:
        try:
            t = _scarica(tab)
        except Exception as err:
            print(f"[genera_corsi] tab realta' '{tab}' non leggibile ({err})")
            continue
        righe = [r for r in csv.reader(io.StringIO(t)) if any(x.strip() for x in r)]
        hi = next((i for i, r in enumerate(righe)
                   if _mappa_realta(r).get('nome') is not None), None)
        if hi is None:
            continue
        idx = _mappa_realta(righe[hi])
        out = {}
        for r in righe[hi + 1:]:
            def val(campo):
                i = idx.get(campo)
                return (r[i].strip() if i is not None and i < len(r) else '')
            k = G.slugify(val('nome'))
            if not k or k not in chiavi:
                continue
            out[k] = _url_nei_campi({campo: val(campo) for campo in COLONNE_REALTA})
        print(f"[genera_corsi] tab '{tab}': {len(out)} realta' riconosciute "
              f"su {len(chiavi)} in pagina")
        return out
    print("[genera_corsi] nessuna tab realta': le schede si ricavano dai corsi")
    return {}


def _uniche(valori):
    """I valori distinti, nell'ordine in cui si incontrano. Serve per i campi
    che si ricavano dai corsi: se cinque squadre della stessa societa' hanno la
    stessa palestra, l'indirizzo si scrive una volta."""
    out = []
    for v in valori:
        v = (v or '').strip()
        if v and v not in out:
            out.append(v)
    return out


def _dati_realta(org, corsi_org, info):
    """I dati di una realta': comune, indirizzo, attività, contatti, sito,
    social. Una lista di coppie, non HTML gia' impaginato.

    Sta fuori da scheda_realta() perche' li usano in due — la scheda in fondo a
    corsi.html e la pagina dedicata — e un secondo elenco scritto a mano
    divergerebbe al primo campo aggiunto. E' la stessa ragione per cui la nav
    si rilegge da eventi.html invece di essere copiata.

    Quello che il foglio non dice si ricava dai corsi: e' il motivo per cui
    questi dati non sono mai vuoti, nemmeno il primo giorno."""
    dati = []
    comuni = _uniche([info.get('citta')]) or _uniche(c['citta'] for c in corsi_org)
    if comuni:
        dati.append(('Dove', G.esc(', '.join(comuni))))
    indirizzi = _uniche([info.get('indirizzo')]) or _uniche(c['sede'] for c in corsi_org)
    if indirizzi:
        dati.append(('Indirizzo', G.esc(' · '.join(indirizzi[:2]))))
    # Le attivita' che organizza: e' la stessa disciplina che sta in riga sui
    # corsi, qui riunita. Detta una volta sola non e' una ripetizione, e' il
    # riassunto di cosa fa questa societa'.
    disc = _uniche(_cat_foglia(c) for c in corsi_org)
    if disc:
        dati.append(('Attività', G.esc(' · '.join(disc))))
    tel = (info.get('tel') or '').strip() or (
        _uniche(c['contatto'] for c in corsi_org)[:1] or [''])[0]
    if tel:
        # Vedi il commento in card(): un numero non cliccabile non si misura.
        dati.append(('Contatti', G.contatti_html(tel)))
    mail = (info.get('email') or '').strip()
    if mail:
        dati.append(('Email', f'<a href="mailto:{G.esc(mail)}">{G.esc(mail)}</a>'))
    sito = (info.get('sito') or '').strip() or (
        _uniche(c['sito'] for c in corsi_org)[:1] or [''])[0]
    if sito:
        # Stesso rel dei link "Scopri il corso": la presenza e' pagata, quindi
        # sponsored. Vedi il commento in card().
        dati.append(('Sito', f'<a href="{G.esc(sito)}" rel="sponsored noopener" '
                             f'target="_blank">{G.esc(G.trunc(sito, 46))}</a>'))
    social = []
    for campo, etichetta in (('instagram', 'Instagram'), ('facebook', 'Facebook')):
        u = (info.get(campo) or '').strip()
        if u:
            social.append(f'<a href="{G.esc(u)}" rel="sponsored noopener" '
                          f'target="_blank">{etichetta}</a>')
    if social:
        dati.append(('Social', ' · '.join(social)))
    return dati


def _paragrafi(testo, classe):
    """Il testo di una societa' in paragrafi, non in un muro.

    La descrizione della tab Realta la scrive una PERSONA, e chi scrive di se'
    va a capo: la presentazione arrivata il 26/08/2026 era in sei capoversi.
    Finiva tutta dentro un <p> solo, e in HTML gli a-capo valgono spazi - quindi
    sul sito diventava un blocco unico da leggere col dito. Si taglia sulle
    righe vuote e, se non ce ne sono, sui singoli a-capo: un testo scritto tutto
    di fila resta un paragrafo solo, com'e' giusto."""
    t = (testo or '').strip()
    if not t:
        return ''
    pezzi = [p.strip() for p in re.split(r'\n\s*\n', t) if p.strip()]
    if len(pezzi) == 1:
        pezzi = [p.strip() for p in t.split('\n') if p.strip()]
    return ''.join(f'<p class="{classe}">{G.esc(p)}</p>' for p in pezzi)


def scheda_realta(org, corsi_org, info):
    """La scheda di una societa': l'ancora #r-… che le si manda su WhatsApp.

    Sta IN FONDO alla pagina e non in mezzo all'elenco, che e' la seconda meta'
    della decisione del 21/08: in cima c'e' l'elenco dei corsi, perche' un
    genitore sceglie un corso e non una societa'. Ma la societa' e' il passo
    successivo, e la sua scheda deve esistere davvero — con un indirizzo, un
    numero, e i suoi corsi linkati uno per uno.

    QUANDO ESISTE ANCHE LA PAGINA DEDICATA la scheda non sparisce, ed e' voluto:
    resta il riassunto in fondo all'elenco (l'ancora #r-… gira nei messaggi da
    prima che le pagine esistessero) e guadagna un link verso la pagina. Toglierla
    romperebbe quei link per guadagnare niente."""
    a = _ancora(org)
    dentro = []
    # Il logo sta ACCANTO al nome, piccolo, e non sotto (11/09/2026): stessa
    # ragione della pagina della realta' — un blocco da 120px fra il nome e la
    # descrizione staccava da tutto, e in una lista fatta per scorrere si
    # prendeva lo spazio di tre righe.
    logo = logo_path(info.get('logo'))
    descr = (info.get('descr') or '').strip()
    if descr:
        # In fondo all'elenco basta l'attacco: la descrizione intera si legge
        # sulla pagina della realta', che e' anche la ragione per andarci.
        if ha_pagina(info):
            dentro.append(f'<p class="co-realta-d">'
                          f'{G.esc(G.trunc(descr, 220))}</p>')
        else:
            # Nessuna pagina dedicata: qui c'e' TUTTO il testo, quindi i
            # capoversi contano (vedi _paragrafi).
            dentro.append(_paragrafi(descr, 'co-realta-d'))

    # SINTETICA SE HA UNA PAGINA SUA (26/08/2026, Giovanni: "le schede
    # potrebbero essere anche piu' sintetiche, immaginando di avere piu' realta'
    # ancora, cosi' da scorrerle piu' facilmente"). Ha ragione, e la regola che
    # regge e' quella del doppione: contatti e elenco corsi non si perdono, sono
    # a un clic e su quella pagina stanno scritti meglio. Ripeterli qui allunga
    # una lista che serve a SCORRERE.
    # Quando la pagina NON c'e', invece, questa scheda e' l'unico posto dove
    # quelle informazioni esistono: resta piena com'era.
    if not ha_pagina(info):
        dati = _dati_realta(org, corsi_org, info)
        if dati:
            dentro.append('<dl class="co-dati">' + ''.join(
                f'<dt>{k}</dt><dd>{v}</dd>' for k, v in dati) + '</dl>')

        # I corsi che organizza, linkati alla loro riga: e' quello che rende
        # questa scheda una scheda e non un riquadro di contatti.
        voci = ' · '.join(f'<a href="#{_id_corso(c)}">{G.esc(c["nome"])}</a>'
                          for c in corsi_org)
        dentro.append(f'<p class="co-realta-corsi"><strong>'
                      f'{"Corsi" if len(corsi_org) > 1 else "Corso"}:</strong> {voci}</p>')
    else:
        # Un numero, non un elenco: dice la dimensione senza occupare tre righe.
        dentro.append(f'<p class="co-realta-corsi">'
                      f'{len(corsi_org)} '
                      f'{"corsi" if len(corsi_org) > 1 else "corso"}'
                      + (f' · {G.esc(", ".join(_uniche(_cat_foglia(c) for c in corsi_org)[:3]))}'
                         if _cat_foglia(corsi_org[0]) else '') + '</p>')

    # Gli appuntamenti speciali. Restano EVENTI e vivono nella tab Eventi: qui
    # se ne stampa solo il rimando, come fa la riga open day dei corsi. Un
    # saggio o una festa di Natale entra da li' e compare anche in agenda, nella
    # pagina del comune e nel messaggio del giovedi'.
    speciali, visti = [], set()
    for c in corsi_org:
        od = openday(c)
        if od and od['url'] not in visti:
            visti.add(od['url'])
            speciali.append(
                _a_openday(od, G.esc(od['quando']) or 'sul sito →'))
    if speciali:
        dentro.append('<p class="co-realta-ev"><strong>Open day e appuntamenti:'
                      '</strong> ' + ' · '.join(speciali) + '</p>')

    if ha_pagina(info):
        dentro.append(f'<p class="co-realta-vai"><a href="{url_realta(org)}">'
                      f'La pagina di {G.esc(org)} →</a></p>')

    # <div> e non <section>: section{padding:100px 24px} arriva dal CSS di
    # sistema, e una scheda nascosta dai filtri lascerebbe 200px di niente.
    # IL NOME E' CLICCABILE quando c'e' una pagina dove andare (26/08/2026,
    # Giovanni: "metterei cliccabile direttamente il nome"). Non sostituisce il
    # link in fondo alla scheda: il nome e' il primo posto dove uno clicca, e
    # trovarlo morto e' un clic che non risponde.
    titolo = (f'<a href="{url_realta(org)}">{G.esc(org)}</a>'
              if ha_pagina(info) else G.esc(org))
    testa = f'<h3>{titolo}</h3>'
    if logo:
        testa = (f'<div class="co-realta-testa"><img class="co-logo" '
                 f'src="{G.esc(logo)}" alt="Logo di {G.esc(org)}" width="600" '
                 f'height="600" loading="lazy" decoding="async">{testa}</div>')
    return (f'  <div class="co-realta" id="{a}" data-org="{G.slugify(org)}"'
            f' data-org-nome="{G.esc(org)}">\n'
            f'    {testa}\n    '
            + '\n    '.join(dentro) + '\n  </div>')


# ── LA PAGINA DELL'ORGANIZZATORE ─────────────────────────────────────────
#
# Chiesta da Giovanni il 21/08/2026: "mi ero immaginato che ci fosse proprio una
# pagina organizzatori, non solo la scheda nella pagina generale dei corsi, in
# modo da poterci mettere dentro gli eventi organizzati da quell'organizzatore
# li', con locandina e tutto".
#
# PERCHE' ADESSO SI PUO', VISTO CHE PER I LUOGHI SI ERA DETTO DI NO. Il rischio
# dello scaled content abuse e' di VOLUME: erano le 800 pagine su template
# identico col nome scambiato a essere il problema, non quaranta pagine con
# dentro materiale vero — sta gia' scritto in CLAUDE.md, ed e' la ragione per
# cui le pagine dedicate dei luoghi si fanno "per i clienti che pagano, una alla
# volta". Qui la condizione e' soddisfatta per costruzione: dal 21/08 la
# presenza nella guida e' una sola ed e' pagata, quindi ogni organizzatore con
# una pagina E' un cliente con del materiale. Gli organizzatori sono decine, non
# centinaia, e ognuno porta descrizione, logo, indirizzo, contatti, i suoi corsi
# e i suoi eventi.
#
# LA SOGLIA NON E' UN NUMERO DI CORSI, E' IL MATERIALE. Una societa' con otto
# squadre e nessuna descrizione farebbe una pagina piu' povera della scheda che
# ha gia' in corsi.html, cioe' un doppione debole del proprio riassunto. Quindi:
# serve una riga nella tab Realta (che e' l'atto deliberato — nessuno ci finisce
# per sbaglio) E una descrizione vera. Senza, resta la scheda e basta, che e'
# esattamente com'era fino a ieri.
#
# GLI EVENTI CHE CI FINISCONO DENTRO sono di due specie, e le raccoglie
# eventi_realta(): gli open day agganciati dai corsi (colonna OpenDay) e quelli
# che portano il nome della societa' in coda al proprio. Fino al 28/08/2026
# c'era solo la prima, e qui era scritto che per avere le altre serviva una
# colonna "Organizzatore" nella tab Eventi: NON serviva, il dato era gia' in
# coda al nome di ogni evento.
#
# COSA MANCA PER FARLA COMPLETA. Il verso opposto: dalla scheda dell'evento non
# si torna alla pagina di chi lo organizza, si va a /corsi.html e basta.
MIN_DESCR_REALTA = 120
DIR_REALTA = 'corsi'


# Gli stati che valgono "la societa' ha detto sì". Sono tre e non uno perche' il
# giro va avanti: il programma sposta "confermata" in "pubblicata" quando ha
# fatto il suo (vedi avanza_stati_realta nel downloader), e "fatturata" e' un
# fatto commerciale che non deve far uscire la pagina dall'indice.
# Il confronto e' sul PRIMO pezzo della cella: chi scrive a mano aggiunge le date
# ("confermata 26/08"), e una parola in piu' non deve valere un no.
STATI_CONFERMATI = ('confermata', 'confermato', 'pubblicata', 'pubblicato',
                    'fatturata', 'fatturato', 'ok', 'si', 'sì')


def confermata(info):
    """La societa' ha confermato i suoi dati?

    E' la condizione per mettere la sua pagina in Google, e sostituisce
    l'interruttore a mano che c'era prima. Il commento di CORSI_IN_INDICE lo
    diceva gia': "si riaccende quando i corsi in pagina sono dati verificati -
    non c'e' una soglia automatica apposta, il problema non e' quanti corsi ci
    sono, e' che quelli che ci sono vanno confermati da chi li organizza". Quel
    "chi li organizza" adesso ha una cella dove rispondere.

    Vuoto vuol dire NO. Una scheda appena nata non e' confermata, e il silenzio
    non si interpreta mai come un sì: e' la stessa regola dei luoghi ("senza un
    sì umano non si genera niente").
    """
    return _stato_e(info, STATI_CONFERMATI)


def _stato_e(info, parole):
    """La cella Stato dice una di queste parole?

    Il confronto e' sul PRIMO pezzo della cella *e* sulla cella intera: chi
    scrive a mano aggiunge le date ("confermata 26/08"), e una parola in piu'
    non deve valere un no — ma ci sono anche stati di due parole ("in attesa"),
    e li' il primo pezzo da solo direbbe "in", che non vuol dire niente.
    Sta in una funzione sola perche' i tre insiemi la leggono tutti e tre, e
    tre parsing della stessa cella divergerebbero al primo ritocco."""
    cella = (info or {}).get('stato', '').strip().lower()
    if not cella:
        return False
    return cella in parole or cella.split()[0].strip('.,;:') in parole


def ha_pagina(info):
    """Vero se questa realta' si merita una pagina sua.

    Due condizioni, e fanno due lavori diversi: la riga nella tab Realta dice
    che qualcuno l'ha decisa, la descrizione dice che c'e' qualcosa da leggere.
    Con la sola prima nascerebbero pagine vuote appena il foglio si popola; con
    la sola seconda non nascerebbe niente, perche' la descrizione sta li'."""
    return len((info or {}).get('descr', '').strip()) >= MIN_DESCR_REALTA


def slug_realta(org):
    return G.slugify(org or 'altre-realta')


def url_realta(org):
    return f"/{DIR_REALTA}/{slug_realta(org)}.html"


# ── LE REALTA' IN BOZZA: nel foglio ci sono, in pagina no ──────────────
#
# Chiesto il 28/08/2026 per la PGS Roccavione. "Non confermata" e "in bozza"
# NON sono la stessa cosa, ed e' la distinzione che regge tutto questo blocco:
#
#   Stato vuoto, o parola non riconosciuta -> la pagina esiste ed e' online,
#       ma noindex (confermata() dice no). Chi ha il link la vede, Google no.
#       E' il silenzio, e il silenzio non e' un ritiro.
#   Stato "bozza" -> non si vede affatto: i corsi escono dall'elenco, la
#       scheda in fondo a corsi.html sparisce, la pagina in corsi/ viene
#       CANCELLATA da scrivi_realta() (non trovandola piu' fra le vive) e il
#       link "Organizzatore" sulle schede evento smette di stamparsi al giro
#       dopo, quando genera_eventi.py rilegge data/realta-pagine.json.
#
# Serviva perche' fino a oggi l'unico modo di togliere una societa' dalla
# pagina era cancellarne le righe dal foglio, cioe' buttare via il lavoro
# fatto per doverlo riscrivere a mano il giorno che la societa' dice di si'.
STATI_BOZZA = ('bozza', 'draft', 'sospesa', 'sospeso', 'nascosta', 'nascosto',
               'ritirata', 'ritirato', 'no')

# I gradini di mezzo della trattativa: la scheda e' partita, la societa' non ha
# ancora risposto. Valgono esattamente quanto il vuoto — pagina online, noindex
# — e infatti nessuna riga di codice li guarda per decidere qualcosa.
#
# Esistono per una ragione sola: perche' il log NON li segnali come parole
# sbagliate. Senza questo insieme, 'inviata' (che al 28/08/2026 e' lo stato di
# Crome in Movimento, ed e' scritto giusto) finirebbe fra i refusi a ogni run
# notturna, e un avviso che suona tutte le notti smette di essere un avviso.
STATI_ATTESA = ('inviata', 'inviato', 'attesa', 'in attesa', 'da inviare',
                'contattata', 'contattato', 'da contattare', 'trattativa',
                'in trattativa', 'ricevuta', 'ricevuto', 'in lavorazione')

# LA LEVA DI EMERGENZA, E STA VUOTA APPOSTA.
#
# Serve solo il giorno in cui una societa' va tolta subito e il foglio non e'
# raggiungibile (o chi lo cura non e' raggiungibile). E' SEMPRE il secondo
# posto in cui vive un fatto che ne ha gia' uno, quindi si riempie per un
# giorno e si svuota appena la cella Stato dice la stessa cosa.
#
# Il 28/08/2026 c'e' finita dentro 'pgs-roccavione' per mezz'ora, prima di
# accorgersi che nel foglio la cella diceva gia' "bozza": la lista non serviva,
# bastava far girare il generatore. E' il caso tipico — la si riempie credendo
# che il foglio non sappia, e il foglio sa.
#
# L'unico modo in cui le due porte possono divergere — la lista dice "fuori",
# il foglio dice "confermata" — nascosta() lo urla nel log a ogni run, invece
# di lasciarlo scoprire fra sei mesi a chi si chiede perche' una societa' che
# ha pagato non compare da nessuna parte.
REALTA_NASCOSTE = ()


def nascosta(org, info=None):
    """Questa realta' va tenuta fuori dalla pagina?

    Due porte e una funzione sola che decide: la cella Stato del foglio e la
    lista qui sopra. Vuoto NON vuol dire nascosta — il silenzio vale "non
    confermata", che e' un'altra cosa e ha un'altra conseguenza."""
    if _stato_e(info, STATI_BOZZA):
        return True
    if slug_realta(org) in REALTA_NASCOSTE:
        if confermata(info):
            print(f"[genera_corsi] ATTENZIONE: '{org}' risulta confermata nel "
                  f"foglio ma sta in REALTA_NASCOSTE: la tengo fuori. Se il "
                  f"si' e' buono, va tolta dalla lista in genera_corsi.py")
        return True
    return False


def togli_nascoste(corsi, realta):
    """I corsi delle realta' in bozza, fuori dall'elenco.

    Il taglio si fa QUI, sui corsi, e non in ognuno dei posti che li usano:
    render(), raggruppa_per_realta() e scrivi_realta() partono tutti da questa
    stessa lista, quindi una riga tolta di qui sparisce da tutte e quattro le
    superfici insieme — elenco, scheda in fondo, pagina dedicata, registro.
    Tagliare in quattro punti vorrebbe dire quattro occasioni di divergere, e
    la peggiore sarebbe la piu' silenziosa: una pagina in corsi/ rimasta
    online per una societa' che dalla guida e' uscita."""
    orgs, conta = {}, {}
    for c in corsi:
        s = slug_realta(c.get('org') or '')
        orgs.setdefault(s, c.get('org') or '')
        conta[s] = conta.get(s, 0) + 1
    fuori = {s for s, nome in orgs.items() if nascosta(nome, realta.get(s, {}))}

    # Il registro degli stati si stampa SEMPRE, anche quando non nasconde
    # niente. E' l'unico posto in cui chi cura il foglio vede l'effetto di
    # quello che ha scritto: la cella e' a Cuneo, la pagina la fa una run
    # notturna, e in mezzo non c'e' nessuna conferma che le due cose si siano
    # parlate. Una riga di log non e' un lusso, e' il giro di ritorno.
    ignoti = []
    for s in sorted(orgs):
        info = realta.get(s, {})
        cella = (info.get('stato') or '').strip()
        if s in fuori:
            esito = f"fuori dalla pagina ({conta[s]} corsi)"
        elif confermata(info):
            esito = "in pagina, in Google"
        else:
            esito = "in pagina, ma noindex"
            if cella and not _stato_e(info, STATI_ATTESA):
                ignoti.append((orgs[s], cella))
        print(f"[genera_corsi]   {orgs[s]}: Stato "
              f"{cella or '(vuoto)'!r} -> {esito}")
    if ignoti:
        # Una parola non riconosciuta vale "non confermata", che e' il ripiego
        # prudente ma NON e' quello che ha in testa chi l'ha scritta. Va detto,
        # come per le stagioni dei centri: se qualcuno scrive "bozz" o
        # "sospesq" la societa' resta online e nessuno se ne accorge.
        print("[genera_corsi] parole non riconosciute nella colonna Stato: "
              + ", ".join(f"{n} = {c!r}" for n, c in ignoti)
              + f". Valgono 'non confermata'. Per nascondere: "
              + "/".join(STATI_BOZZA[:3]) + "; per pubblicare: "
              + "/".join(STATI_CONFERMATI[:3]))

    if not fuori:
        return corsi
    return [c for c in corsi if slug_realta(c.get('org') or '') not in fuori]


# ── L'ANTEPRIMA: la pagina da mostrare a una societa' che non ha detto si' ──
#
# Nata il 29/09/2026 per Rovereto Central Park (Alessandria). Per proporre la
# guida corsi a una societa' si prepara la sua pagina e le si manda il link. La
# scheda sulla tab Realta diceva "da inviare", e quello bastava a tenere fuori
# da Google la PAGINA. Ma i sei corsi avevano lo Stato vuoto, che su questa tab
# vuol dire "pubblica": stavano in corsi.html (in indice), nei conteggi dei
# comuni e nell'app, quindi Ginetto poteva mandare una famiglia a un corso di
# una societa' che non aveva ancora risposto. Patrick: "quando facciamo vedere
# una pagina di esempio pubblichiamo proprio sul sito gia'... non ha senso".
#
# "anteprima" nella cella Stato di un CORSO vuol dire: esiste SOLO sulla pagina
# della sua societa'. Fuori da corsi.html, dai conteggi, da data/corsi-comuni e
# dal registro delle pagine (niente link dalle schede evento); la pagina si
# scrive lo stesso, ma noindex e fuori sitemap qualunque cosa dica la tab
# Realta. Quando la societa' dice si' si svuota la cella e il corso diventa
# pubblico; se dice no, "bozza" e sparisce tutto, pagina compresa.
#
# E' una parola a parte e non una di STATI_BOZZA: un corso spento sparisce
# anche dalla sua pagina, questo no - il link gia' mandato deve funzionare.
# L'app ha la stessa parola (_STATI_ANTEPRIMA in app.js) e li' vale "spento",
# perche' l'app pagine delle societa' non ne ha.
STATI_ANTEPRIMA = ('anteprima',)


def separa_anteprime(corsi):
    """(pubblici, in_anteprima): i corsi con lo Stato "anteprima" da una parte.

    Vedi STATI_ANTEPRIMA. Si stampa sempre chi c'e' in anteprima: e' l'unico
    posto in cui si vede che un corso sul foglio NON e' sul sito, ed e' giusto
    cosi' solo finche' qualcuno se lo ricorda."""
    anteprime = [c for c in corsi if _stato_e({'stato': c.get('stato') or ''},
                                              STATI_ANTEPRIMA)]
    if not anteprime:
        return corsi, []
    per_org = {}
    for c in anteprime:
        per_org.setdefault(c.get('org') or '?', []).append(c)
    for org, cs in sorted(per_org.items()):
        print(f"[genera_corsi]   in anteprima: {org} ({len(cs)} corsi) — solo "
              f"su {url_realta(org)}, noindex, fuori dall'elenco")
    fuori = {id(c) for c in anteprime}
    return [c for c in corsi if id(c) not in fuori], anteprime


def togli_corsi_spenti(corsi):
    """I singoli corsi con lo Stato spento, fuori dall'elenco.

    E' togli_nascoste() un gradino piu' in basso: quella spegne una SOCIETA'
    guardando la sua riga sulla tab Realta, questa spegne UNA RIGA guardando la
    sua cella sulla tab Attivita. Stesse parole (STATI_BOZZA), stesso taglio in
    un punto solo - da questa lista discendono elenco, schede in fondo, pagine
    dedicate e registro, e tagliare in quattro posti sarebbe quattro occasioni
    di divergere.

    LA DIFFERENZA CHE CONTA rispetto alle realta': qui il vuoto e' un SI'
    pieno, non un silenzio. Una societa' senza Stato e' "non confermata" e va
    online noindex; un corso senza Stato e' semplicemente un corso, e va in
    pagina come ci e' sempre andato. Le 17 righe che stanno sul foglio oggi
    hanno tutte la cella vuota, e devono restare esattamente dove sono.

    Per lo stesso motivo qui NON si segnalano le parole non riconosciute: sulla
    tab Realta la cella Stato e' anche il funnel commerciale ('inviata',
    'da inviare'...), quindi una parola strana e' quasi sempre un refuso; qui
    la colonna nasce con un mestiere solo, e chi non la usa la lascia vuota.
    Chi ci scrive dentro qualcosa che non e' un "no" sta dicendo "pubblica".
    """
    spenti = [c for c in corsi if _stato_e({'stato': c.get('stato') or ''},
                                           STATI_BOZZA)]
    if not spenti:
        return corsi
    for c in spenti:
        print(f"[genera_corsi]   corso spento: {c.get('codice') or '?'} "
              f"{c.get('nome') or ''} ({c.get('org') or ''}) — Stato "
              f"{(c.get('stato') or '').strip()!r}")
    print(f"[genera_corsi] {len(spenti)} "
          + ("corso spento" if len(spenti) == 1 else "corsi spenti")
          + " dalla colonna Stato della tab Attivita")
    fuori = {id(c) for c in spenti}
    return [c for c in corsi if id(c) not in fuori]


def raggruppa_per_realta(corsi):
    """I corsi raggruppati per SOCIETA': una voce per realta' vera.

    La chiave e' lo SLUG del nome, non il nome. "Crome in Movimento" e "crome
    in  movimento" sono la stessa societa' scritta da due locandine diverse, e
    finche' si raggruppava sulla stringa grezza diventavano due voci: due schede
    con meta' dei corsi ciascuna, ma con la STESSA ancora e lo STESSO file in
    corsi/ - perche' quelli passano da slugify() da sempre. Cioe' un id doppio in
    pagina, il link mandato alla societa' che ne apriva una sola, l'altra meta'
    dei corsi invisibile a chi cliccava, e la pagina dedicata riscritta due volte
    con l'elenco dimezzato.

    Quello che questo NON risolve, e va detto qui perche' e' il posto dove uno
    viene a cercarlo: "P.G.S. Roccavione" e "PGS Roccavione" fanno due slug
    diversi (slugify trasforma i punti in trattini, non li toglie), quindi
    restano due societa'. Li' non c'e' codice che tenga: il nome va scritto
    uguale nel foglio.
    La tab Realta era gia' d'accordo con questa lettura (leggi_realta confronta
    gli slug, e il suo commento lo dice: "non devono diventare due schede"): era
    il raggruppamento a non esserlo.

    Il nome che si MOSTRA e' la grafia piu' frequente fra quelle trovate, a pari
    merito la piu' lunga - che di solito e' quella scritta per intero. Il nome lo
    stampa la scheda, quindi si sceglie quello che la societa' usa di piu', non
    il primo che capita nell'ordine dell'elenco.

    Due societa' DAVVERO diverse con lo stesso slug finirebbero insieme: e' un
    caso che l'ancora e il nome del file avevano gia', e tenerlo uguale in tutti
    e tre i posti e' meglio che avere un raggruppamento che non corrisponde ai
    link che pubblica."""
    per_slug = {}
    for c in corsi:
        nome = c['org'] or 'Altre realtà'
        per_slug.setdefault(G.slugify(nome), []).append((nome, c))
    gruppi = {}
    for voci in per_slug.values():
        grafie = {}
        for nome, _ in voci:
            grafie[nome] = grafie.get(nome, 0) + 1
        etichetta = max(grafie, key=lambda n: (grafie[n], len(n)))
        gruppi[etichetta] = [c for _, c in voci]
    return gruppi


# IL TAGLIO DEL NOME VIVE IN genera_eventi.py (taglia_coda), non qui: lo usano
# tutti e due i versi del legame - la pagina della realta' raccoglie i suoi
# eventi, e la scheda dell'evento rimanda alla realta' (link_realta la') - e due
# implementazioni della stessa regola divergerebbero al primo ritocco, dando due
# link che si contraddicono. Sta di la' e non di qua perche' questo modulo
# importa quello, non il contrario.


# Le paroline che da sole non finiscono un titolo. Se togliendo il nome della
# societa' la card resterebbe appesa a una di queste ("Saggio di"), il nome
# resta dov'e': una ripetizione si legge, una frase mozzata no.
CODA_APPESA = {
    # "insieme"/"assieme" stanno qui dal 19/09/2026: da soli non finiscono un
    # titolo piu' di quanto lo finisca "con", e "insieme a" e' una coda di due
    # parole - vedi _senza_coda_ripetuta, che le toglie in fila.
    'insieme', 'assieme',
    'di', 'del', 'dello', 'della', 'dei', 'degli', 'delle', 'da', 'dal',
    'dallo', 'dalla', 'dai', 'con', 'per', 'tra', 'fra', 'a', 'ad', 'al',
    'allo', 'alla', 'ai', 'agli', 'alle', 'in', 'nel', 'nello', 'nella',
    'nei', 'negli', 'nelle', 'su', 'sul', 'sullo', 'sulla', 'sui', 'sugli',
    'sulle', 'presso', 'e', 'ed', 'o', 'il', 'lo', 'la', 'i', 'gli', 'le',
    'un', "un'", 'uno', 'una', 'della', 'the', 'of',
}


def _senza_societa(nome, org):
    """Il nome dell'evento senza la coda, quando la coda e' questa societa'.

    In agenda e in corsi.html il nome della societa' serve a distinguere; sulla
    PAGINA di quella societa' no - sta nell'intestazione tre centimetri sopra,
    e ripeterlo su ogni card e' la stessa ripetizione che le pagine comune
    tolgono quando un gruppo e' tutto della stessa categoria.

    Si toglie SOLO se la coda e' davvero la sua: un evento organizzato con
    un'altra realta' tiene il nome per intero, perche' li' quella parola non e'
    una ripetizione, e' l'altro nome.

    E il nome puo' stare anche DENTRO il titolo, non solo dopo il trattino:
    "Inaugurazione sede Kids&Us Alba - Kids&Us Alba" tagliato sul trattino
    resta "Inaugurazione sede Kids&Us Alba", e la card ripeteva la realta' lo
    stesso (visto l'11/09/2026 su kids-us-alba.html, prova rossa in corsi.js).
    Quindi dopo il taglio si guarda anche la FINE della testa, con lo stesso
    confronto in slug - mai su tutto il titolo, che e' la cautela di
    eventi_a_nome_di() qui sotto."""
    testa, coda = G.taglia_coda(nome)
    if coda and G.chiave_realta(coda) == G.chiave_realta(org or ''):
        return _senza_coda_ripetuta(testa, org)
    # E QUANDO LA CODA NON E' LA SUA, si guarda la fine del titolo INTERO
    # (19/09/2026). "OpenDay - Inglese con Teacher Noemi" tagliato sul trattino
    # da' la coda "Inglese con Teacher Noemi", che non e' lo slug della societa'
    # - quindi fin qui non si tentava nemmeno, e nella pagina di Teacher Noemi
    # la card ripeteva "Teacher Noemi" due centimetri sotto l'intestazione.
    #
    # Il confronto resta quello di sempre, cioe' con la societa' DI QUESTA
    # PAGINA: un evento fatto insieme a un'altra realta' tiene il nome per
    # intero, perche' li' quella parola non e' una ripetizione, e' l'altro nome.
    # E _senza_coda_ripetuta non taglia mai tutto ne' lascia frasi mozzate.
    return _senza_coda_ripetuta((nome or '').strip(), org)


def _senza_coda_ripetuta(testa, org):
    """La testa senza il nome della societa', se ce l'ha anche lei in fondo.

    Non si taglia mai tutto il titolo (`range` si ferma prima) e non si lascia
    una parolina appesa: in tutti e due i casi torna la testa com'era."""
    parole = (testa or '').split()
    atteso = G.chiave_realta(org or '')
    for k in range(1, len(parole)):
        if G.chiave_realta(' '.join(parole[-k:])) != atteso:
            continue
        resto = ' '.join(parole[:-k]).strip(' -–—:,')
        if not resto:
            break
        if resto.split()[-1].lower().strip('.,') not in CODA_APPESA:
            return resto
        # LA PAROLINA SI TOGLIE ANCHE LEI, quando quello che resta si legge
        # (19/09/2026). Fino a ieri qui si rinunciava e basta, e su
        # teacher-noemi.html la card diceva "OpenDay - Inglese con Teacher
        # Noemi" dentro la pagina di Teacher Noemi - il nome ripetuto due
        # centimetri sotto l'intestazione, cioe' la cosa che questa funzione
        # esiste per togliere. Il difetto non era la protezione: era che la
        # protezione aveva una via sola.
        #
        # "OpenDay - Inglese con" -> "OpenDay - Inglese", che si legge.
        # "Saggio di" -> "Saggio", che e' una parola sola: li' si rinuncia
        # davvero, ed e' il caso che il commento qui sopra racconta - una
        # ripetizione si legge, una frase mozzata no.
        # Si tolgono TUTTE quelle in fila, non una: "insieme a" ne e' fatta di
        # due, e togliendo solo "a" resterebbe "Open day insieme", che e'
        # mozzato quanto prima.
        corto = resto.split()
        while corto and corto[-1].lower().strip('.,') in CODA_APPESA:
            corto = corto[:-1]
        corto = ' '.join(corto).strip(' -–—:,')
        if len(corto.split()) >= 2:
            return corto
        break
    return testa


def _pezzi_dentro(slug, cercato):
    """Vero se `cercato` compare in `slug` come sequenza INTERA di pezzi.

    Serve solo alle segnalazioni, mai a decidere un link, e non e' un `in` su
    stringa per un caso vero: lo slug del corso "Accarezzami" contiene la
    parola "carezza", quindi per sottostringa un corso di CàRezza si sarebbe
    attaccato la propria societa' addosso. A pezzi interi "accarezzami" e
    "carezza" sono due cose diverse."""
    if not cercato:
        return False
    a, b = (slug or '').split('-'), cercato.split('-')
    return any(a[i:i + len(b)] == b for i in range(len(a) - len(b) + 1))


def eventi_a_nome_di(reg, org, oggi):
    """Gli eventi del registro che portano in coda il nome di questa societa'.

    IL CONFRONTO E' SOLO SULLA CODA, ed e' stretto apposta. Cercare il nome
    della societa' dentro tutto il titolo prenderebbe di piu' e sbaglierebbe:
    il costo di un legame sbagliato e' una realta' che si vede in pagina
    l'evento di un'altra. E' la stessa cautela con cui collega_openday() nel
    downloader pretende tre condizioni invece di una.

    Quello che assomiglia ma non torna non si indovina: si stampa. Cosi' una
    convenzione di nomi che cambia nel foglio si vede nel log della run, invece
    di diventare una sezione che smette di riempirsi senza dirlo a nessuno.

    Un evento RITIRATO resta fuori: quella pagina dichiara di non essere
    attendibile, e annunciarla dalla pagina di chi la organizza vorrebbe dire
    mandare i suoi lettori a una nostra smentita.

    E resta fuori anche uno SPOSTATO (02/10/2026, Pony Games di Halloween di La
    Canunia due volte): la riga e' entrata nel foglio senza Citta', il giorno
    dopo la citta' c'era e lo slug e' cambiato. Il registro lo sapeva gia' - il
    vecchio slug porta il timbro 'spostata' verso il nuovo - ma qui si saltava
    solo il ritirato, quindi i due slug erano due eventi e si deduplicava
    sull'URL. La scheda vecchia e' un cartello che rimanda all'altra: la pagina
    della societa' annuncia la nuova, una volta."""
    # Il confronto e' senza forma giuridica (G.chiave_realta): "- La Canunia"
    # in coda e' La Canunia ASD. Resta stretto per tutto il resto.
    slug_org = G.chiave_realta(org)
    trovati, quasi = [], []
    for slug, rec in (reg or {}).items():
        if rec.get('ritirata') or rec.get('spostata'):
            continue
        titolo, coda = G.spezza_nome_evento(rec.get('nome'))
        if G.chiave_realta(coda) != slug_org:
            if _pezzi_dentro('-'.join(x for x in (titolo, coda) if x), slug_org):
                quasi.append(rec.get('nome') or slug)
            continue
        try:
            di = datetime.date.fromisoformat(rec['d_start'])
            df = datetime.date.fromisoformat(rec['d_end'])
        except (KeyError, TypeError, ValueError):
            continue
        # Un appuntamento finito non si annuncia: la stessa regola di openday().
        if df < oggi:
            continue
        trovati.append((slug, rec, di, df, titolo))
    if quasi:
        print(f"[genera_corsi] {org}: {len(quasi)} eventi col suo nome NON in "
              "coda, quindi non agganciati - " + ", ".join(sorted(quasi)[:5]))
    return trovati


def eventi_realta(corsi_org, org=None, oggi=None):
    """Gli eventi di questa realta': i suoi open day, piu' quelli a suo nome.

    DUE STRADE, E SI SOMMANO - non si sostituiscono, perche' rispondono a due
    domande diverse:
      - dai CORSI agli eventi (la colonna OpenDay): "vieni a provare QUESTO
        corso". E' l'unico legame fra un evento e un corso preciso, e infatti
        resta stampato anche dentro la riga del corso.
      - dagli EVENTI alla societa' (il nome in coda): "questa realta' fa ANCHE
        questo". Non appartiene a nessun corso, e vive solo qui in fondo.

    Fino al 28/08/2026 c'era solo la prima, e si vedeva: CàRezza aveva nove
    appuntamenti in agenda e ZERO sulla sua pagina - la sezione non si
    stampava nemmeno. La colonna OpenDay la riempie collega_openday() nel
    downloader, che pretende "open day" nel nome dell'evento, e fa bene: senza
    quel filtro il saggio di fine anno diventerebbe un open day. Ma era anche
    l'unica porta che c'era, quindi tutto quello che open day non e' restava
    fuori. Le due liste di CàRezza non hanno un nome in comune: i suoi eventi
    NON sono i suoi corsi, e infatti non si attaccano a nessun corso.

    Uno stesso open day serve piu' corsi - la PGS ne fa uno per cinque squadre -
    e lo stesso evento puo' arrivare da tutte e due le strade: si deduplica
    sull'URL, e vince quello trovato per primo, cioe' l'open day, che porta con
    se' l'ora scritta nella riga del corso.

    Restano EVENTI e vivono nella tab Eventi: da li' prendono scheda, locandina,
    calendario, JSON-LD e pagina del comune, e qui se ne stampa solo il rimando.
    Nessuna di quelle superfici va costruita una seconda volta."""
    reg = G.carica_registro()
    oggi = oggi or datetime.date.today()
    per_slug = {}
    for c in corsi_org:
        od = openday(c)
        if not od:
            continue
        # L'open day che sta fuori (vedi openday()) non ha una riga in agenda,
        # quindi non ha ne' locandina ne' nome: la scheda si fa lo stesso, col
        # segnaposto del calendario e la sede del corso, perche' su questa
        # pagina e' l'unica cosa che scade e sparire sarebbe peggio.
        if od['url'].startswith('http'):
            rec = {'nome': 'Open day', 'luogo': c['sede'] or c['citta'],
                   'loc': ''}
        else:
            rec = reg.get(od['url'].rsplit('/', 1)[-1].rsplit('.', 1)[0])
        if rec and od['url'] not in per_slug:
            per_slug[od['url']] = (od, rec)
    if org:
        # UN EVENTO CHE SI CHIAMA COME UN CORSO NON SI FONDE E NON SI SCEGLIE.
        # "Coccoliamo-ci" costa 15 euro *a incontro* e ha due date: e' a una
        # locandina di distanza dal diventare anche una riga di corso, e allora
        # la stessa cosa comparirebbe due volte sulla stessa pagina con due
        # vocabolari diversi. Il verdetto lo da' una persona guardando la
        # locandina, non una regola: qui si stampa e basta, come
        # segnala_senza_coordinate() fa con le celle vuote.
        nomi_corsi = {G.slugify(c.get('nome') or '') for c in corsi_org}
        nomi_corsi.discard('')
        doppi = []
        for slug, rec, di, df, titolo in eventi_a_nome_di(reg, org, oggi):
            url = f"/eventi/{slug}.html"
            if url in per_slug:
                continue
            if titolo in nomi_corsi:
                doppi.append(rec.get('nome') or slug)
            per_slug[url] = ({'url': url,
                              'quando': G.periodo_esteso({'d_start': di,
                                                          'd_end': df}),
                              'ora': (rec.get('ora') or '').strip()}, rec)
        if doppi:
            print(f"[genera_corsi] {org}: stesso nome in agenda e fra i corsi, "
                  "da guardare - " + ", ".join(sorted(doppi)))
    # Senza data si finisce in fondo e non in cima: davanti vanno gli
    # appuntamenti che si sanno collocare nel calendario.
    return sorted(per_slug.values(), key=lambda x: x[1].get('d_start') or '9')


def _card_evento(od, rec, org=None):
    """Un evento della realta', con la locandina. Qui la miniatura e non
    l'originale: sono immagini in elenco, ed e' la regola gia' scritta per le
    righe di agenda — l'originale sta sulla scheda dell'evento, dove si guarda
    davvero."""
    src = G.loc_path(rec.get('loc'), mini=True)
    img = (f'<img class="cr-ev-loc" src="{G.esc(src)}" alt="" loading="lazy" '
           f'decoding="async">' if src else
           # Il segnaposto di chi non ha locandina: il calendario dello
           # sprite, gia' scritto per esteso in genera_eventi (CAL_SVG). Era
           # un'emoji fino al 28/08/2026 — vedi ICONE_CAT per il perche' non
           # lo e' piu'.
           f'<span class="cr-ev-loc is-ph" aria-hidden="true">{G.CAL_SVG}</span>')
    quando = od['quando'] + (f", ore {od['ora']}" if od['ora'] else '')
    dove = (rec.get('luogo') or rec.get('citta') or '').strip()
    fuori = (' target="_blank" rel="noopener"'
             if od['url'].startswith('http') else '')
    nome = _senza_societa(rec.get('nome', ''), org) if org else rec.get('nome', '')
    return (f'    <a class="cr-ev" href="{G.esc(od["url"])}"{fuori}>{img}'
            f'<span class="cr-ev-t">'
            f'<span class="cr-ev-n">{G.esc(G.trunc(nome, 90))}</span>'
            f'<span class="cr-ev-q">{G.esc(quando)}'
            f'{" · " + G.esc(dove) if dove else ""}</span>'
            f'</span></a>')


CSS_REALTA = """
.cr-wrap{max-width:820px;margin:0 auto;padding:0 20px 48px}
/* Il breadcrumb sta dentro .page-hero, che ha lo sfondo scuro — e .page-hero
   veste h1, p, .section-label e a, cioe' nessuna delle due cose che ci sono qui
   dentro. Senza un colore suo il crumb ereditava quello del body: rgb(26,45,58)
   sopra un gradiente che parte da rgb(30,51,66), **contrasto 1,07:1**, cioe'
   invisibile. Peggio, `.cr-crumb a{color:inherit}` ha la stessa specificita' di
   `.page-hero a{color:var(--gold)}` e arriva dopo: la regola che doveva salvare
   il link se lo riportava nel buio, lasciandogli solo la sottolineatura. Da qui
   sembrava un link blu slavato, ed era invece testo dello stesso colore dello
   sfondo.
   I valori non sono nuovi: sono quelli con cui .ev-hero risolve lo stesso
   inciampo sulle schede evento (.62 la traccia, .82 il link, opacity rimessa a
   1 perche' l'alfa ora sta nel colore). Restano scritti scoped su .page-hero,
   cosi' la regola base continua a valere se un domani il crumb finisce su
   fondo chiaro. */
.cr-crumb{font-size:.85rem;opacity:.85;margin-bottom:10px}
.cr-crumb a{color:inherit}
.page-hero .cr-crumb{color:rgba(255,255,255,.62);opacity:1}
.page-hero .cr-crumb a{color:rgba(255,255,255,.82)}
/* Il logo nell'intestazione, sopra il nome: una tessera bianca e non
   l'immagine nuda, perche' quasi tutti i loghi arrivano col fondo bianco pieno
   (vedi pagina_realta). object-fit:contain dentro il padding: un logo largo e
   basso (Kids&Us, 600x242) resta intero e centrato, non si taglia. Era
   piccolo (12/10/2026, Patrick): a 96-116px un logo tondo con le scritte
   intorno (English School) non si leggeva. */
.cr-logo{display:block;width:140px;height:140px;box-sizing:border-box;padding:6px;
  margin:6px auto 16px;object-fit:contain;background:#fff;border-radius:22px;
  box-shadow:0 6px 18px rgba(0,0,0,.22)}
@media(min-width:768px){.cr-logo{width:180px;height:180px;padding:8px;border-radius:26px}}
.cr-descr{margin:18px 0 0;font-size:1.02rem;line-height:1.65}
/* Il paragrafo scritto dai dati (testo_realta): cosa, dove, per che eta'. */
.cr-intro{margin:24px 0 0;font-size:1.02rem;line-height:1.6}
/* La DAOP Family Card (04/12/2026): un riquadro sotto l'intro, solo se la
   societa' ha un vantaggio attivo sulla tab sconti. */
.cr-fc{display:flex;gap:16px;align-items:center;margin:22px 0 0;padding:14px 16px;
  border:1px solid #e6dccf;border-radius:16px;background:#fbf6ef}
.cr-fc img{flex:0 0 auto;width:96px;height:64px;border-radius:8px;transform:rotate(-3deg);
  box-shadow:0 4px 10px rgba(0,0,0,.18)}
.cr-fc p{margin:0;line-height:1.45}
.cr-fc .cr-fc-t{font-weight:700;font-size:1.05rem;color:var(--navy,#1a2d3a)}
.cr-fc .cr-fc-t b{color:#c4682a}
.cr-fc .cr-fc-d{font-size:.95rem;color:var(--text-mid,#5a6a75);margin-top:2px}
.cr-fc a{display:inline-block;margin-top:6px;font-weight:700;color:#0f5c4d}
@media(max-width:480px){.cr-fc{align-items:flex-start}.cr-fc img{width:72px;height:48px}}
.cr-h{font-size:1.22rem;margin:34px 0 12px}
/* La barra in alto e' fissa: senza margine il titolo della sezione ci finisce sotto. */
.cr-h,#servizi{scroll-margin-top:84px}
.cr-salta{display:flex;flex-wrap:wrap;gap:8px;margin:20px 0 0}
.cr-salta a{display:inline-flex;align-items:center;gap:6px;min-height:40px;padding:6px 14px;
  border-radius:999px;background:#eef5fc;color:#2c5d8f;font-weight:600;text-decoration:none}
.cr-salta a:hover{background:#dcebf9}
.cr-salta small{font-weight:500;opacity:.8}
.cr-ev{display:flex;gap:12px;align-items:center;padding:10px 12px;margin:0 0 8px;
  border:1px solid rgba(0,0,0,.09);border-radius:12px;background:#fff;
  text-decoration:none;color:inherit}
.cr-ev-loc{width:54px;height:54px;object-fit:cover;border-radius:8px;flex:0 0 54px}
.cr-ev-loc.is-ph{display:flex;align-items:center;justify-content:center;
  background:var(--surface,#f5f3f0);color:var(--text-light,#6b7280)}
/* CAL_SVG nasce a 14px per le righe dell'agenda: qui il riquadro e' 54, e la
   misura la detta il CSS, che batte gli attributi width/height dell'SVG. */
.cr-ev-loc.is-ph svg{width:22px;height:22px}
.cr-ev-t{display:flex;flex-direction:column;gap:2px;min-width:0}
.cr-ev-n{font-weight:700;font-size:.98rem}
.cr-ev-q{font-size:.86rem;opacity:.72}
.cr-torna{margin:30px 0 0;display:flex;flex-wrap:wrap;gap:10px}
.cr-torna .btn{text-decoration:none}
/* Il sottotitolo sotto l'H1: dice cosa fa la societa' e dove, che l'H1 (il solo
   nome) non dice. */
.cr-sub{margin:6px 0 0;font-size:1.02rem;opacity:.85}
/* "Chi e' ...": la descrizione che si apre e si chiude. Il triangolino di
   sistema non si tocca — e' l'unica cosa che dice "questo si apre" senza
   spiegarlo. */
.cr-chi{margin:22px 0 0}
.cr-chi>summary{cursor:pointer;font-weight:700;font-size:1.02rem;
  padding:10px 0;list-style:none}
.cr-chi>summary::-webkit-details-marker{display:none}
.cr-chi>summary::before{content:"▸ ";display:inline-block;transition:transform .15s}
.cr-chi[open]>summary::before{content:"▾ "}
.cr-chi>summary:hover{text-decoration:underline}
.cr-chi .cr-descr:first-of-type{margin-top:4px}
"""


# ── I TESTI CHE SI SCRIVONO DAI DATI (11/09/2026) ─────────────────────────
#
# Dall'analisi SEO di Giovanni sulla sezione corsi: "l'idea non e' scrivere piu'
# contenuti a mano, ma fare in modo che attivita' + eta' + comune + sede +
# organizzatore, che gia' raccogliamo, vengano usati anche nei testi".
#
# TRE REGOLE, e sono quelle che hanno cambiato la proposta di partenza:
#   - UN POSTO SI NOMINA SOLO SE CI SONO CORSI. La prima stesura elencava
#     "Cuneo, Alba, Bra, Mondovi', Fossano, Saluzzo, Savigliano": all'11/09
#     quattro su sette non avevano nessun corso. Un elenco scritto a mano coi
#     comuni che la gente cerca e' la pagina che promette quello che la riga
#     sotto non ha, e dei nomi di citta' messi li' senza niente dietro sono
#     riempitivo.
#   - NIENTE GIORNI, ORARI O COSTI PROMESSI: sono colonne facoltative per
#     decisione del 21/08 (all'11/09 i giorni ci sono su 41 corsi di 53, la
#     quota su 2). Era gia' scritto per l'hero, e la meta description se n'era
#     dimenticata: diceva "con eta', giorni, costi".
#   - UNA DOMANDA SENZA DATI NON SI STAMPA, e nessuna risposta dice "no". Una
#     prova che non c'e' nel foglio non vuol dire che non si possa provare:
#     vuol dire che la locandina non lo scriveva.
#
# LE FAQ SONO TESTO IN PAGINA, NIENTE FAQPage IN JSON-LD. Google ha spento i
# risultati FAQ il 7 maggio 2026 (dal 2023 li mostrava solo ai siti governativi
# e sanitari) e per le AI Overviews scrive che non serve nessuno schema: sarebbe
# una seconda copia dello stesso testo da tenere allineata, per niente.

# Le famiglie come si scrivono in una frase. "Movimento" e' la voce della
# tendina, ma chi cerca scrive "sport".
MACRO_PROSA = {'movimento': 'sport e movimento', 'sport': 'sport'}
# Quando la famiglia sta in coppia con un'altra: "musica e sport e movimento"
# sono due "e" di fila.
MACRO_BREVE = {'movimento': 'movimento', 'sport': 'sport'}
MAX_COMUNI_TESTO = 6
_LINGUE_ALTRE = re.compile(r'frances|tedesc|spagnol|cines|russo|arabo|giappones')
_SEDE_VIA = re.compile(r'(via|viale|v\.le|corso|c\.so|piazza|p\.za|piazzale|strada|'
                       r'str\.|vicolo|largo|localit|loc\.|frazione|fraz\.)\b', re.I)


def _n(n, uno, tanti):
    return f"{n} {uno if n == 1 else tanti}"


def _cap(s):
    return s[:1].upper() + s[1:]


def _e(voci):
    """['a', 'b', 'c'] -> 'a, b e c'."""
    voci = [v for v in voci if v]
    if len(voci) < 2:
        return ''.join(voci)
    return ', '.join(voci[:-1]) + ' e ' + voci[-1]


def _e_max(voci, massimo, coda):
    """Come _e(), ma oltre `massimo` voci chiude con la coda ("altri {n} comuni").
    Una voce sola in piu' si scrive: "e altri 1 comuni" occupa il suo posto."""
    voci = [v for v in voci if v]
    if len(voci) <= massimo + 1:
        return _e(voci)
    return ', '.join(voci[:massimo]) + ' e ' + coda.format(n=len(voci) - massimo)


def _contati(valori):
    """I valori col loro conteggio, dal piu' frequente; a parita', alfabetico.
    Il confronto e' sullo slug, come fanno la tendina e il filtro."""
    cont, nomi = {}, {}
    for v in valori:
        v = (v or '').strip()
        if not v:
            continue
        k = G.slugify(v)
        cont[k] = cont.get(k, 0) + 1
        nomi.setdefault(k, v)
    return [(nomi[k], q) for k, q in
            sorted(cont.items(), key=lambda kv: (-kv[1], nomi[kv[0]].lower()))]


def _parola_macro(macro, corsi, breve=False):
    """La famiglia in prosa. "Lingue" diventa "inglese" quando i corsi di lingue
    parlano solo di inglese: e' la parola che un genitore scrive, e dirla vale
    solo se e' vera per tutti. Se compare un'altra lingua resta "lingue"."""
    k = G.slugify(macro)
    if k == 'lingue':
        testo = ' '.join(f"{c.get('nome', '')} {c.get('cat', '')} {c.get('descr', '')}"
                         for c in corsi if G.slugify(_cat_macro(c)) == 'lingue').lower()
        if 'inglese' in testo and not _LINGUE_ALTRE.search(testo):
            return 'inglese'
    return (MACRO_BREVE if breve else MACRO_PROSA).get(k, macro.lower())


def _attivita(corsi):
    """Cosa fanno questi corsi in due-tre parole: "inglese", "atletica
    leggera", "musica e teatro". Vuoto con piu' di due famiglie: "corsi di
    benessere, movimento e musica" in un title e' un elenco, e CaRezza si
    presenta meglio col suo occhiello (vedi pagina_realta)."""
    macro = _uniche(_cat_macro(c) for c in corsi)
    if len(macro) == 1:
        foglie = _uniche(_cat_foglia(c) for c in corsi)
        if (len(foglie) == 1 and G.slugify(foglie[0]) != G.slugify(macro[0])
                and G.slugify(macro[0]) != 'lingue'):
            return foglie[0].lower()
        return _parola_macro(macro[0], corsi)
    if len(macro) == 2:
        return _e(_uniche(_parola_macro(m, corsi, breve=True) for m in macro))
    return ''


def _fascia(corsi):
    """(minimo, massimo) sugli anni che il FILTRO legge, o None."""
    rr = [r for r in (eta_min_max(c) for c in corsi) if r]
    if not rr:
        return None
    return min(r[0] for r in rr), max(r[1] for r in rr)


def _fascia_testo(lo, hi):
    anni = lambda x: 'anno' if x == 1 else 'anni'  # noqa: E731
    if lo == hi:
        return f"di {lo} {anni(lo)}"
    if lo == 0:
        # Zero e' un corso per lattanti (i mesi si troncano all'anno, vedi
        # _eta_numeri): "da 0 anni" non lo direbbe nessuno.
        return f"dai primi mesi fino a {hi} {anni(hi)}"
    return f"da {lo} a {hi} anni"


def _chi(hi):
    return 'bambini e ragazzi' if hi is None or hi >= 11 else 'bambini'


def _comuni_testo(corsi):
    """ "a Moretta, Borgo San Dalmazzo e in altri 8 comuni": solo comuni che
    hanno corsi, dal piu' fornito. La preposizione la mette a_citta()."""
    nomi = [n for n, _ in _contati(c.get('citta') for c in corsi)]
    if not nomi:
        return ''
    return G.a_citta(_e_max(nomi, MAX_COMUNI_TESTO, 'in altri {n} comuni')).strip()


def _prove_openday(corsi):
    """Quanti corsi hanno una riga Prova e quanti un open day ancora da fare.
    Sono due dati diversi e restano due numeri: la prova e' un attributo del
    corso, l'open day un evento con una data (vedi card)."""
    return (sum(1 for c in corsi if (c.get('prova') or '').strip()),
            sum(1 for c in corsi if openday(c)))


def testo_hero(corsi, dove):
    """La riga sotto l'H1 di corsi.html."""
    fonte = "Informazioni raccolte dalle locandine delle realtà, una società alla volta."
    if not corsi:
        return ("Le attività a cui un bambino si iscrive, con l'età che prendono "
                "e dove sono. " + fonte)
    cats = _e(_uniche(_parola_macro(m, corsi)
                      for m, _ in _contati(_cat_macro(c) for c in corsi)))
    comuni = _comuni_testo(corsi)
    return (f"Trova corsi e attività per bambini e ragazzi{f' {dove}' if dove else ''}"
            f"{': ' + cats if cats else ''}{', ' + comuni if comuni else ''}. " + fonte)


def testo_numeri(corsi):
    """Il paragrafo coi numeri, sopra quello che spiega cos'e' un corso."""
    n = len(corsi)
    realta = len(_uniche(c.get('org') for c in corsi))
    comuni = len(_contati(c.get('citta') for c in corsi))
    k, m = _prove_openday(corsi)
    s = (f"Cerchi un corso per tuo figlio? Al momento qui ne trovi "
         f"{'uno' if n == 1 else n}, di {_n(realta, 'realtà', 'realtà')}"
         f"{' in ' + _n(comuni, 'comune', 'comuni') if comuni else ''}")
    extra = []
    if k:
        extra.append(f"per {k} è prevista una lezione di prova")
    if m:
        extra.append(f"{m} {'ha' if m == 1 else 'hanno'} un open day in calendario")
    return s + (': ' + _e(extra) if extra else '') + '.'


def descr_corsi(corsi, dove):
    """La meta description di corsi.html: numeri, famiglie, comuni veri."""
    dove_sp = f' {dove}' if dove else ''
    if not corsi:
        return (f"Corsi per bambini e ragazzi{dove_sp}: le attività a cui un bambino "
                "si iscrive, raccolte dalle locandine delle realtà.")
    cats = _e(_uniche(_parola_macro(m, corsi)
                      for m, _ in _contati(_cat_macro(c) for c in corsi)))
    nomi = [x for x, _ in _contati(c.get('citta') for c in corsi)]
    dove_c = G.a_citta(_e_max(nomi, 3, 'altri {n} comuni')).strip()
    return (f"{_n(len(corsi), 'corso', 'corsi')} per bambini e ragazzi{dove_sp}"
            f"{': ' + cats if cats else ''}. {_cap(dove_c)}, con l'età e, dove "
            "ci sono, la lezione di prova e l'open day.")


def faq_corsi(corsi, dove):
    """Le domande in fondo a corsi.html, ognuna solo se i dati le rispondono."""
    if not corsi:
        return []
    voci = []
    dove_sp = f' {dove}' if dove else ''
    n = len(corsi)
    realta = len(_uniche(c.get('org') for c in corsi))

    macro = _contati(_cat_macro(c) for c in corsi)
    if macro:
        parti = [f"{q} di {_parola_macro(m, corsi)}" for m, q in macro]
        voci.append((f"Quali corsi per bambini ci sono{dove_sp}?",
                     f"Al momento {_n(n, 'corso', 'corsi')} di "
                     f"{_n(realta, 'realtà', 'realtà')}: {_e(parti)}. Nell'elenco "
                     "si scelgono per attività, età del bambino e comune."))

    comuni = _contati(c.get('citta') for c in corsi)
    if comuni:
        elenco = [f"{nome} ({_n(q, 'corso', 'corsi') if i == 0 else q})"
                  for i, (nome, q) in enumerate(comuni)]
        if len(comuni) == 1:
            risp = f"Per ora in un comune solo: {elenco[0]}."
        else:
            risp = (f"In {len(comuni)} comuni: {', '.join(elenco)}. Per vedere "
                    "solo quelli di un paese c'è il filtro per comune.")
        voci.append((f"In quali comuni ci sono corsi per bambini{dove_sp}?", risp))

    mov = [c for c in corsi if G.slugify(_cat_macro(c)) in MACRO_PROSA]
    foglie = [(f, q) for f, q in _contati(_cat_foglia(c) for c in mov)
              if G.slugify(f) not in MACRO_PROSA]
    if foglie:
        elenco = [f"{f.lower()} ({q})" if q > 1 else f.lower() for f, q in foglie]
        voci.append((f"Quali sport ci sono per bambini{dove_sp}?",
                     f"{_cap(_n(len(mov), 'corso', 'corsi'))} di sport e movimento: "
                     f"{_e(elenco)}. Ogni corso ha l'età e il comune scritti in riga."))

    coperte = _fasce_coperte(corsi)
    for domanda, dentro, fascia_filtro, cosa in (
            ("Ci sono corsi per bambini sotto i 3 anni?",
             lambda r: r[0] <= 2, None, "anche bambini sotto i 3 anni"),
            ("Ci sono corsi per bambini di 3, 4 o 5 anni?",
             lambda r: r[0] <= 5 and r[1] >= 3, '3-5', "bambini fra i 3 e i 5 anni")):
        sub = [c for c in corsi if eta_min_max(c) and dentro(eta_min_max(c))]
        if not sub:
            continue
        # Le famiglie e non le discipline: le discipline le scrive il modello e
        # cambiano a ogni rilettura (vedi _cat_macro), e in una risposta
        # diventavano "musica gioco, orchestra, musica pop, strumento musicale".
        att = _e(_uniche(_parola_macro(m, sub)
                         for m, _ in _contati(_cat_macro(c) for c in sub)))
        risp = (f"Sì: {_n(len(sub), 'corso accoglie', 'corsi accolgono')} {cosa}, "
                f"{_comuni_testo(sub)}{' (' + att + ')' if att else ''}.")
        if fascia_filtro and len(coperte) > 1 and fascia_filtro in coperte:
            risp += " Nel filtro Età c'è la voce «3-5 anni»."
        voci.append((domanda, risp))

    k, m = _prove_openday(corsi)
    if k or m:
        parti = []
        if k:
            parti.append(f"Per {_n(k, 'corso', 'corsi')} è prevista una lezione di "
                         "prova: è scritta nel dettaglio del corso, con la data quando c'è.")
        if m:
            s = f"{_n(m, 'corso ha', 'corsi hanno')} un open day in calendario"
            if 0 < m < n:
                s += ", e per vedere solo quelli c'è il filtro «Solo con open day»"
            parti.append(s + '.')
        con = sum(1 for c in corsi if (c.get('prova') or '').strip() or openday(c))
        if con < n:
            parti.append("Per gli altri conviene chiederlo a chi organizza: "
                         "i contatti sono nella scheda del corso.")
        voci.append(("Si può provare un corso prima di iscriversi?", ' '.join(parti)))
    return voci


def _prov_se_serve(corsi, comuni):
    """ "in provincia di Cuneo", ma non dopo "a Cuneo": col capoluogo sarebbe
    la stessa parola due volte in tre righe."""
    prov, nome = zona(corsi)
    if len(comuni) == 1 and nome and G.slugify(comuni[0][0]) == G.slugify(nome):
        return ''
    return prov


def _sede_prosa(sede):
    return f"in {sede}" if _SEDE_VIA.match(sede.strip()) else f"presso {sede}"


# ── IL VOCABOLARIO DI UNA REALTA' (02/10/2026) ─────────────────────────────
#
# Studio EleMenti, tramite Giovanni: le psicologhe chiedevano "percorsi" e
# "sedute" al posto di "corsi" e "lezioni". Non si sostituisce il paragrafo
# d'apertura con un testo a mano: "corsi" compare altre sette volte sulla
# stessa pagina (title, intestazione, domande), e la pagina parlerebbe due
# lingue. Si cambia la PAROLA, e il resto continua a scriversi dai dati.
#
# Le parole sono un elenco chiuso, e non per pignoleria: l'italiano accorda
# articoli e participi ("un incontro", "e' previsto"), e una parola che non so
# declinare darebbe "un attivita'" o "e' prevista un incontro". Una parola
# sconosciuta resta "corsi"/"lezioni" e si urla nel log, come gli stati. Per
# aggiungerne una basta una riga qui.
#
# Vale SOLO sulla pagina della realta'. corsi.html resta "corsi", perche' li'
# e' la sezione intera a chiamarsi cosi'.
VOCI_CORSO = {
    # singolare: (plurale, "un", "il", "i", "tutti i", "ciascun", "del", "dei singoli")
    'corso': ('corsi', 'un', 'il', 'i', 'tutti i', 'ciascun', 'del', 'dei singoli'),
    'percorso': ('percorsi', 'un', 'il', 'i', 'tutti i', 'ciascun', 'del', 'dei singoli'),
    'laboratorio': ('laboratori', 'un', 'il', 'i', 'tutti i', 'ciascun', 'del',
                    'dei singoli'),
    'incontro': ('incontri', 'un', "l'", 'gli', 'tutti gli', 'ciascun', "dell'",
                 'dei singoli'),
    'attività': ('attività', "un'", "l'", 'le', 'tutte le', 'ciascuna', "dell'",
                 'delle singole'),
}
VOCI_LEZIONE = {
    # singolare: (plurale, "una", "le", participio di "e' prevista")
    'lezione': ('lezioni', 'una', 'le', 'prevista'),
    'seduta': ('sedute', 'una', 'le', 'prevista'),
    'incontro': ('incontri', 'un', 'gli', 'previsto'),
    'allenamento': ('allenamenti', 'un', 'gli', 'previsto'),
}
_VOCI_URLATE = set()


def _con(art, parola):
    return f"{art}{parola}" if art.endswith("'") else f"{art} {parola}"


def _voce(cella, voci, quale, org):
    if not (cella or '').strip():
        return None
    v = G.slugify(cella)
    for sing, t in voci.items():
        if v in (G.slugify(sing), G.slugify(t[0])):
            return sing
    if (org, cella) not in _VOCI_URLATE:
        _VOCI_URLATE.add((org, cella))
        print(f"[genera_corsi] ATTENZIONE: {org}: «{cella}» non è una parola che "
              f"so usare per {quale} (conosco: {', '.join(t[0] for t in voci.values())}). "
              "Resta quella di sempre: per aggiungerla, VOCI_CORSO/VOCI_LEZIONE.")
    return None


class Voce:
    """Le parole con cui una realta' chiama corsi e lezioni, gia' accordate."""

    def __init__(self, info=None, org=''):
        info = info or {}
        self.cs = _voce(info.get('voce_corsi'), VOCI_CORSO, 'i corsi', org) or 'corso'
        self.ls = (_voce(info.get('voce_lezioni'), VOCI_LEZIONE, 'le lezioni', org)
                   or 'lezione')
        (self.cp, self._un, self._il, self._i, self._tutti, self._ciascun,
         self._del, self._singoli) = VOCI_CORSO[self.cs]
        self.lp, self._una, self._le, self._prevista = VOCI_LEZIONE[self.ls]

    def corsi(self, n):
        return _n(n, self.cs, self.cp)

    def un_corso(self):
        return _con(self._un, self.cs)

    def il_corso(self):
        return _con(self._il, self.cs)

    def i_corsi(self):
        return _con(self._i, self.cp)

    def tutti_i_corsi(self):
        return _con(self._tutti, self.cp)

    def ciascun_corso(self):
        return _con(self._ciascun, self.cs)

    def del_corso(self):
        return _con(self._del, self.cs)

    def dei_singoli_corsi(self):
        return _con(self._singoli, self.cp)

    def le_lezioni(self):
        return _con(self._le, self.lp)

    def prova(self):
        """ "e' prevista una lezione di prova", accordato."""
        return f"è {self._prevista} {_con(self._una, self.ls)} di prova"

    def corsi_hanno(self, n):
        return _n(n, f'{self.cs} ha', f'{self.cp} hanno')


def testo_realta(org, corsi_org, info):
    """Il paragrafo che apre la pagina di una realta'."""
    v = Voce(info, org)
    n = len(corsi_org)
    att = _attivita(corsi_org)
    comuni = _contati(c.get('citta') for c in corsi_org)
    prov = _prov_se_serve(corsi_org, comuni)
    fascia = _fascia(corsi_org)
    dove = f" {_comuni_testo(corsi_org)}" if comuni else ''
    s = (f"{org} propone {v.un_corso() if n == 1 else v.corsi(n)}"
         f"{' di ' + att if att else ''}{dove}{', ' + prov + ',' if prov else ''} "
         f"per {_chi(fascia[1] if fascia else None)}"
         f"{' ' + _fascia_testo(*fascia) if fascia else ''}.")
    sedi = _uniche([info.get('indirizzo')]) or _uniche(c.get('sede') for c in corsi_org)
    if len(sedi) == 1 and len(comuni) <= 1:
        s += f" {_cap(v.le_lezioni())} si tengono {_sede_prosa(sedi[0])}."
    k, m = _prove_openday(corsi_org)
    extra = []
    if k:
        extra.append(f"per {v.il_corso()} {v.prova()}" if n == 1 else
                     f"per {v.tutti_i_corsi() if k == n else v.corsi(k)} {v.prova()}")
    if m:
        extra.append(f"{v.il_corso()} ha un open day in calendario" if n == 1 else
                     f"{v.corsi_hanno(m)} un open day in calendario")
    if extra:
        s += f" {_cap(_e(extra))}: i dettagli sono nella scheda {v.del_corso()}."
    return s


def faq_realta(org, corsi_org, info):
    """Le domande in fondo alla pagina di una realta', solo quelle con risposta."""
    v = Voce(info, org)
    voci = []
    n = len(corsi_org)
    att = _attivita(corsi_org)
    comuni = _contati(c.get('citta') for c in corsi_org)
    prov = _prov_se_serve(corsi_org, comuni)
    # "Che corsi propone Kids&Us Alba ad Alba?": se il comune sta gia' nel nome
    # della societa', la domanda non lo ripete.
    dove = (G.a_citta(comuni[0][0]) if len(comuni) == 1
            and G.slugify(comuni[0][0]) not in G.slugify(org) else '')

    nomi = _uniche(c.get('nome') for c in corsi_org)
    if nomi:
        voci.append((f"Che {v.cp} propone {org}{dove}?",
                     f"{_cap(v.un_corso()) if n == 1 else v.corsi(n)}"
                     f"{' di ' + att if att else ''}: "
                     f"{_e_max(nomi, 6, 'altri {n}')}."))

    fascia = _fascia(corsi_org)
    if fascia:
        # Le fasce del FILTRO, non le celle del foglio: le celle della stessa
        # societa' dicevano "1a e 2a media", "1 e 2 media" e "1ª e 2ª media"
        # per la stessa fascia, e in fila sembravano tre corsi diversi.
        anni = lambda x: 'anno' if x == 1 else 'anni'  # noqa: E731
        valori = [(f"fino a {hi} {anni(hi)}" if lo == 0 else f"{lo} {anni(lo)}")
                  if lo == 0 or lo == hi else f"{lo}-{hi} anni"
                  for lo, hi in sorted({r for r in (eta_min_max(c) for c in corsi_org) if r})]
        risp = f"{_cap(_fascia_testo(*fascia))}."
        if len(valori) > 1:
            risp += f" Le fasce {v.dei_singoli_corsi()}: {_e_max(valori, 8, 'altre {n}')}."
        voci.append((f"Da che età si possono frequentare {v.i_corsi()} di {org}?", risp))

    if comuni:
        sedi = _uniche([info.get('indirizzo')]) or _uniche(c.get('sede') for c in corsi_org)
        coda = f", {prov}" if prov else ''
        if len(comuni) == 1:
            citta = comuni[0][0]
            a_c = G.a_citta(citta).strip()
            if len(sedi) == 1:
                risp = _cap(_sede_prosa(sedi[0]))
                if G.slugify(citta) not in G.slugify(sedi[0]):
                    risp += f", {a_c}"
                risp += f"{coda}."
            else:
                risp = f"{_cap(a_c)}{coda}."
                if sedi:
                    risp += f" Le sedi: {_e_max(sedi, 4, 'altre {n}')}."
        else:
            elenco = ', '.join(f"{nome} ({q})" for nome, q in comuni)
            risp = (f"In {len(comuni)} comuni{coda}: {elenco}. La sede di ogni "
                    f"{v.cs} è scritta nella sua scheda.")
        voci.append((f"Dove si tengono {v.i_corsi()} di {org}?", risp))

    k, m = _prove_openday(corsi_org)
    if k or m:
        parti = []
        if k:
            parti.append(f"per {v.il_corso()} {v.prova()}" if n == 1 else
                         f"per {v.tutti_i_corsi() if k == n else v.corsi(k)} {v.prova()}")
        if m:
            parti.append(f"{v.il_corso()} ha un open day in calendario" if n == 1 else
                         f"{v.corsi_hanno(m)} un open day in calendario")
        voci.append((f"{org} organizza {v.lp} di prova o open day?",
                     f"Sì: {_e(parti)}. I dettagli sono nella scheda di "
                     f"{v.ciascun_corso()}."))
    return voci


def blocco_faq(voci, titolo):
    """Domande e risposte come testo in pagina: <h3> e <p>, niente <details>
    (si leggono senza toccare niente) e niente JSON-LD (vedi sopra)."""
    if not voci:
        return ''
    return ('  <div class="co-faq" id="domande">\n'
            f'    <h2 class="co-faq-t">{G.esc(titolo)}</h2>\n'
            + ''.join(f'    <h3 class="co-faq-q">{G.esc(q)}</h3>\n'
                      f'    <p class="co-faq-a">{G.esc(a)}</p>\n' for q, a in voci)
            + '  </div>\n')


def jsonld_realta(org, corsi_org, info):
    o = {'@type': 'Organization', 'name': org,
         'url': f"{SITE_URL}{url_realta(org)}"}
    if info.get('descr'):
        o['description'] = info['descr']
    logo = logo_url(info.get('logo'))
    if logo:
        o['logo'] = logo
    if info.get('sito'):
        o['sameAs'] = [info['sito']]
    if info.get('tel'):
        o['telephone'] = info['tel']
    if info.get('email'):
        o['email'] = info['email']
    citta = (info.get('citta') or '').strip() or (
        _uniche(c['citta'] for c in corsi_org)[:1] or [''])[0]
    if citta:
        o['address'] = {'@type': 'PostalAddress', 'addressLocality': citta,
                        'addressRegion': 'Piemonte', 'addressCountry': 'IT'}
        if info.get('indirizzo'):
            o['address']['streetAddress'] = info['indirizzo']
    graph = [o]
    for c in corsi_org:
        # Una riga col Tipo "servizio" non e' un corso nemmeno per Google: la
        # pagina la mostra nella sezione dei servizi, e il dato dice lo stesso.
        graph.append({'@type': 'Course' if _e_corso(c) else 'Service',
                      'name': c['nome'],
                      'provider': {'@type': 'Organization', 'name': org},
                      'description': (c['descr'] or '').strip()
                      or f"{c['nome']} con {org}."})
    return json.dumps({'@context': 'https://schema.org', '@graph': graph},
                      ensure_ascii=False, indent=1)


def blocco_family_card(org):
    # LA FAMILY CARD (04/12/2026, Patrick: «metti il link alla Family Card
    # sulla pagina di Ski Leader»). Se un posto con un vantaggio attivo sulla
    # tab sconti porta a questa pagina (lo stesso aggancio per nome che usa
    # family-card.html), qui c'e' un riquadro che lo dice e porta alla sua
    # scheda. Il codice sconto non si stampa: e' nella tessera, dentro l'app.
    fc = FC.vantaggi_della_realta(url_realta(org))
    if not fc:
        return ''
    fcp = fc[0]
    s0 = next((x for x in fcp['sconti'] if FC.pillola(x)), fcp['sconti'][0])
    pill = FC.pillola(s0)
    dove = fcp['localita'] or fcp['citta']
    dove_t = G.a_citta(dove).strip() if dove else ''
    tit = (f'<b>{G.esc(pill)}</b> con la DAOP Family Card' if pill
           else 'Un vantaggio con la DAOP Family Card')
    det = s0.get('descrizione') or ''
    if FC.validita(s0):
        det = (det.rstrip('. ') + '. ' if det else '') + FC.validita(s0) + '.'
    return (
        f'<aside class="cr-fc" aria-label="DAOP Family Card">'
        f'<img src="/assets/ginetto/family-card-240.webp" alt="" width="96" height="64" decoding="async">'
        f'<div><p class="cr-fc-t">{tit}{" " + G.esc(dove_t) if dove_t else ""}</p>'
        + (f'<p class="cr-fc-d">{G.esc(det)}</p>' if det else '')
        + f'<a href="/family-card.html#v-{G.esc(fcp["cod"])}">La tessera gratuita delle famiglie: come funziona →</a>'
        f'</div></aside>')


def pagina_realta(org, corsi_org, info, css, nav, foot):
    """La pagina di una realta': chi e', dove, i suoi corsi, i suoi servizi,
    i suoi eventi."""
    # UNA PAGINA SOLA PER REALTA' (23/10/2026, Giovanni: «Carezza ha due URL
    # diversi, come organizzatore corsi e come servizi, mentre dovrebbe essere
    # unico»). Le righe col Tipo "servizio" stavano qui come corsi E su
    # /servizi/<slug>.html come servizi: la stessa offerta in due pagine, con
    # due presentazioni. Adesso stanno qui una volta, nella loro sezione
    # (#servizi, schede aperte e «Come si prenota», cioe' quello che era la
    # pagina servizi), e /servizi/ rimanda qui. Il conteggio, il title, le FAQ
    # e il JSON-LD «Course» parlano dei soli corsi; i dati della realta' (il
    # riquadro, gli eventi) di tutto. Vedi scrivi_servizi().
    servizi = [c for c in corsi_org if _e_servizio(c)]
    centri = [c for c in corsi_org if _e_centro(c)]
    corsi_veri = [c for c in corsi_org if _e_corso(c)]
    # Una realta' di soli servizi non ha corsi da contare: il testo e il title
    # li prendono dai servizi, che sono le uniche righe che ha.
    base = corsi_veri or corsi_org
    citta = (info.get('citta') or '').strip() or ', '.join(
        _uniche(c['citta'] for c in corsi_org))
    disc = _uniche(_cat_foglia(c) for c in corsi_org)
    # L'OCCHIELLO PORTA LA MACRO, NON LA DISCIPLINA (26/08/2026, Giovanni: "il
    # 'coro' secondo me e' troppo specifico, in fondo loro non fanno solo coro,
    # ma insegnano anche strumenti"). Prendeva disc[0], cioe' una disciplina a
    # caso fra le sei di una scuola di musica: la pagina si presentava come
    # "VEZZA D'ALBA · CORO". La macro le contiene tutte.
    macro = _uniche(_cat_macro(c) for c in corsi_org)
    # Il sottotitolo sotto l'H1, che e' anche l'H1 "parlante" che Giovanni
    # chiedeva nei suggerimenti SEO ("Corsi di musica per bambini a Vezza
    # d'Alba"): l'H1 resta il nome della societa', questo dice cosa fa e dove.
    # LA FRASE DEL FOGLIO BATTE QUELLA CALCOLATA (28/08/2026). Il conteggio delle
    # macro funziona su chi fa una cosa sola — "Corsi di musica per bambini a
    # Vezza d'Alba" — e cade su chi ne fa quattro: CaRezza usciva come "Corsi di
    # sport, altro per bambini a Racconigi", dove "altro" era il massaggio
    # infantile e il sostegno alle famiglie. Giovanni: "non e' 'corsi di sport,
    # altro', e' uno spazio multidisciplinare a misura di famiglia".
    # Una societa' sa dirlo in una riga meglio di qualsiasi conteggio; quando non
    # l'ha detto si ricade sul conteggio, che per una societa' di pallavolo e'
    # esatto. La colonna la scrive il downloader (CAMPI_REALTA, campo del modulo).
    # L'ATTIVITA' NEL TITLE, E "AD" DAVANTI A VOCALE (11/09/2026). Il title era
    # "Kids&Us Alba: corsi per bambini a Alba": un "a Alba" in pagina dei
    # risultati si nota, e mancava la parola che si cerca, "inglese". La
    # preposizione la mette G.a_citta(), la stessa delle schede evento.
    att = _attivita(base)
    di_att = f' di {att}' if att else ''
    v = Voce(info, org)
    claim = (info.get('occhiello') or '').strip()
    if claim:
        occhiello = f'<p class="cr-sub">{G.esc(claim)}</p>'
    elif not corsi_veri and not servizi:
        # Soli centri (20/11/2026): una societa' che da DAOP ha solo il suo
        # centro estivo. Le stagioni come le scrive il downloader.
        occhiello = (f'<p class="cr-sub">{G.esc(_cap(_stagioni_centri(centri)))} per bambini'
                     f'{" " + G.esc(G.a_citta(citta).strip()) if citta else ""}</p>')
    elif not corsi_veri:
        # Soli servizi: la riga della pagina servizi, non «Corsi di …».
        occhiello = (f'<p class="cr-sub">{G.esc(_cap(_e(_uniche(_cat_foglia(c).lower() for c in servizi))))}'
                     f' per le famiglie{" " + G.esc(G.a_citta(citta).strip()) if citta else ""}</p>')
    else:
        # Gli spazi FUORI da G.esc(), che li toglie: dentro, usciva
        # "Corsidi musica per bambinia Vezza d'Alba".
        occhiello = (f'<p class="cr-sub">{_cap(v.cp)}{" di " + G.esc(att) if att else ""} per bambini'
                     f'{" " + G.esc(G.a_citta(citta).strip()) if citta else ""}</p>')
    url = f"{SITE_URL}{url_realta(org)}"
    # "← Tutti i corsi in provincia di X" porta alla pagina di X (06/10/2026,
    # lo split): il testo lo prometteva gia', e l'hub di tutte e tre ne
    # mostrava di piu'. Una societa' su due province torna all'hub.
    p_torna = prov_della_pagina(corsi_org)
    torna = href_corsi_prov(p_torna) if p_torna else '/corsi.html'
    if corsi_veri:
        titolo = f"{org}: {v.cp}{di_att} per bambini{G.a_citta(citta)} | DAOP"
    elif not servizi:
        titolo = (f"{org}: {_stagioni_centri(centri)} per bambini"
                  f"{G.a_citta(citta)} | DAOP")
    else:
        disc_sv = _uniche(_cat_foglia(c).lower() for c in servizi)
        titolo = (f"{org}: {_e(disc_sv[:2]) or 'servizi'} per le famiglie"
                  f"{G.a_citta(citta)} | DAOP")
    # La description e' il paragrafo scritto dai dati, non la presentazione
    # della societa': in pagina dei risultati deve dire cosa, dove e per che
    # eta'. La presentazione resta in pagina, sotto "Chi e'".
    if corsi_veri:
        intro = testo_realta(org, corsi_veri, info)
        if servizi:
            intro += (f" Offre anche {_n(len(servizi), 'servizio', 'servizi')} "
                      f"su prenotazione, nella sezione qui sotto.")
    elif servizi:
        intro = testo_servizi(org, servizi, info)
    else:
        # Niente «date, eta', orari e costi qui sotto» (12/12/2026): il
        # paragrafo d'apertura non promette quello che il foglio puo' non dire,
        # la regola di tests/corsi.js per tutte le realta'. Lo dice la card.
        intro = (f"{org} organizza {_stagioni_centri(centri)} per bambini"
                 f"{G.a_citta(citta)}: li trovi nella sezione qui sotto.")
    if centri and (corsi_veri or servizi):
        intro += (f" Organizza anche {_stagioni_centri(centri)}, "
                  f"nella sezione qui sotto.")
    descr = G.trunc(intro, 300)
    # IN INDICE SE LA SOCIETA' HA CONFERMATO, una per una. L'interruttore globale
    # resta padrone dell'hub (/corsi.html, la nav, le quattro porte): quella e'
    # una decisione sulla sezione. Ma la singola pagina non ha bisogno di
    # aspettare le altre - i suoi dati li ha confermati chi li conosce, e quella
    # era l'unica condizione che mancava.
    robots = ('index, follow' if confermata(info) else 'noindex, follow')

    # IL LOGO STA ALL'ALTEZZA DEL NOME (11/09/2026, Giovanni e le societa':
    # "messo cosi' li' sotto stacca da tutto"). Stava da solo in un blocco da
    # 150px sotto l'intestazione, allineato a sinistra sotto un titolo centrato:
    # un quadrato bianco sul fondo crema, senza bordo, fra la testata e "Chi e'".
    # Adesso e' una tessera dentro l'intestazione, sopra l'H1: e' il marchio di
    # chi porta quel nome, e li' si legge come tale.
    # La tessera e' BIANCA con un margine interno perche' quattro loghi su cinque
    # arrivano col fondo bianco pieno (il downloader non scontorna): sul blu
    # dell'intestazione un quadrato bianco nudo sarebbe un buco, una tessera
    # e' un distintivo. Il logo trasparente ci sta dentro uguale.
    # Niente loading="lazy": e' nella prima schermata. width/height veri, cosi'
    # lo spazio e' riservato prima che l'immagine arrivi.
    logo = logo_path(info.get('logo'))
    logo_testa = (f'<img class="cr-logo" src="{G.esc(logo)}" alt="Logo di '
                  f'{G.esc(org)}" width="600" height="600" decoding="async">'
                  if logo else '')

    blocco_fc = blocco_family_card(org)
    riga_fc = f'\n  {blocco_fc}' if blocco_fc else ''

    testa = []
    if info.get('descr'):
        # LA DESCRIZIONE SI APRE E SI CHIUDE (26/08/2026, Giovanni: "posso anche
        # non volerla leggere"). E' il testo piu' lungo della pagina e sta sopra
        # i corsi, cioe' sopra la cosa per cui uno e' arrivato qui: chiusa, i
        # corsi partono subito; aperta, si legge tutta.
        # <details> e non un blocco in JS: il testo resta nell'HTML (Google lo
        # legge, ed e' la descrizione della societa'), funziona senza script e
        # non ha uno stato da sincronizzare.
        # `open` sulle descrizioni corte: se sta in tre righe, chiuderla e' un
        # clic chiesto per niente.
        aperto = ' open' if len(info['descr'].strip()) < 400 else ''
        testa.append(
            f'<details class="cr-chi"{aperto}><summary>Chi è {G.esc(org)}</summary>'
            + _paragrafi(info['descr'], 'cr-descr') + '</details>')

    # Gli stessi dati della scheda in corsi.html, e non un secondo elenco
    # scritto a mano: se un domani cambia l'ordine o si aggiunge un campo,
    # cambia in un posto solo. Qui si toglie solo l'elenco dei corsi, che
    # sotto c'e' per intero con le sue schede.
    dati = _dati_realta(org, corsi_org, info)
    riquadro = ('<dl class="co-dati">' + ''.join(
        f'<dt>{k}</dt><dd>{v}</dd>' for k, v in dati) + '</dl>') if dati else ''

    blocco_corsi = ''
    if corsi_veri:
        schede = "\n".join(card(c, i, qui_org=slug_realta(org), voce=v)
                           for i, c in enumerate(corsi_veri))
        blocco_corsi = (f'  <h2 class="cr-h" id="i-corsi">{_cap(v.i_corsi() if len(corsi_veri) > 1 else v.il_corso())} di {G.esc(org)}</h2>\n'
                        f'  <div class="events-list">\n{schede}\n  </div>')
    blocco_sv, css_sv = '', ''
    # I CENTRI (20/11/2026): la loro sezione, con le schede dei servizi (lo
    # stesso CSS) e il link alla pagina della stagione.
    blocco_ce = ''
    if centri:
        css_sv = SERVIZI_CSS
        schede_ce = sorted(centri, key=lambda c: G.pdate(c.get('dal')) or datetime.date.max)
        blocco_ce = ('  <section id="centri" aria-labelledby="centri-h">\n'
                     f'  <h2 class="cr-h" id="centri-h">{G.esc(_cap(_stagioni_centri(centri)))}</h2>\n'
                     '  <div class="sv-lista">\n'
                     + "\n".join(_card_centro(c, org) for c in schede_ce)
                     + '\n  </div>\n  </section>')
    if servizi:
        # L'id e' "servizi" e non "i-servizi": e' l'indirizzo che si scrive a
        # mano e che /servizi/ usa per mandare qui (/corsi/<slug>.html#servizi).
        css_sv = SERVIZI_CSS
        blocco_sv = (f'  <section id="servizi" aria-labelledby="servizi-h">\n'
                     f'  <h2 class="cr-h" id="servizi-h">Servizi su prenotazione</h2>\n'
                     f'  <div class="sv-lista">\n'
                     + "\n".join(_card_servizio(c, org, info) for c in servizi)
                     + f'\n  </div>\n  {_blocco_prenota(org, servizi, info)}\n'
                     f'  </section>')
    ev = eventi_realta(corsi_org, org)
    blocco_ev = ''
    if ev:
        blocco_ev = (f'  <h2 class="cr-h" id="gli-eventi">Open day ed eventi di {G.esc(org)}</h2>\n'
                     + "\n".join(_card_evento(od, rec, org) for od, rec in ev))
    # LE PORTE DELLA PAGINA (30/10/2026, Giovanni: arrivare «direttamente alle 3
    # sezioni con un click»). Su CaRezza i corsi stanno in cima e gli eventi sotto
    # dodici schede di servizi. Con una sezione sola non c'e' niente da scegliere.
    # Un <div role="navigation"> e non un <nav>: vedi porte_province().
    porte_pagina = [(f, t, n) for f, t, n in (
        ('#i-corsi', 'Corsi', len(corsi_veri)), ('#servizi', 'Servizi', len(servizi)),
        ('#centri', 'Centri', len(centri)),
        ('#gli-eventi', 'Eventi', len(ev))) if n]
    salta = ''
    if len(porte_pagina) > 1:
        salta = ('<div class="cr-salta" role="navigation" aria-label="Sezioni della pagina">'
                 + ''.join(f'<a href="{f}">{t} <small>{n}</small></a>'
                           for f, t, n in porte_pagina) + '</div>')

    return f"""<!DOCTYPE html>
<html lang="it">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{G.esc(titolo)}</title>
<meta name="description" content="{G.esc(descr)}">
<meta name="robots" content="{robots}">
<link rel="canonical" href="{url}">
<meta property="og:title" content="{G.esc(titolo)}">
<meta property="og:description" content="{G.esc(descr)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{url}">
<meta property="og:locale" content="it_IT">
<meta property="og:site_name" content="DAOP">
<meta property="og:image" content="{G.esc(logo_url(info.get('logo')) or G.ANTEPRIMA_IMG)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{G.esc(G.trunc(titolo, 60))}">
<meta name="twitter:description" content="{G.esc(G.trunc(descr, 120))}">
<meta name="twitter:image" content="{G.esc(logo_url(info.get('logo')) or G.ANTEPRIMA_IMG)}">
<meta name="daop:citta" content="{G.esc(citta)}">
<link rel="icon" href="/assets/images/favicon-96.png" type="image/png" sizes="96x96">
<link rel="apple-touch-icon" href="/assets/images/apple-touch-icon.png">
<link rel="preload" href="/assets/fonts/dm-sans-normal-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/assets/css/daop-system.min.css">
<style>{css}{G.GINETTO_CSS}{CSS}{CSS_REALTA}{css_sv}</style>
<script src="/assets/js/cookie-consent.js"></script>
<script src="/assets/js/daop-track.js" defer></script>
<script src="/assets/js/locandina.js" defer></script>
<script type="application/ld+json">
{jsonld_realta(org, corsi_org, info)}
</script>
</head>
<body>
{nav}
<main id="contenuto">
<header class="page-hero">
  <div class="page-hero-inner">
    <div class="cr-crumb" role="navigation" aria-label="Percorso">
      <a href="/">Home</a> › <a href="/corsi.html">Corsi per bambini</a> › <span>{G.esc(org)}</span>
    </div>
    {logo_testa}
    <span class="section-label">{G.esc(citta or 'Piemonte')}{' · ' + G.esc(' · '.join(macro[:2])) if macro else ''}</span>
    <h1>{G.esc(org)}</h1>
    {occhiello}{seguici_corsi(corsi_org)}
  </div>
</header>
<article class="cr-wrap" data-org="{slug_realta(org)}" data-org-nome="{G.esc(org)}">
  <p class="cr-intro">{G.esc(intro)}</p>{riga_fc}
{chr(10).join('  ' + t for t in testa)}
  {'<h2 class="cr-h">Informazioni e contatti</h2>' if riquadro else ''}
  {riquadro}
  {salta}
{chr(10).join(b for b in (blocco_corsi, blocco_sv, blocco_ce) if b)}
{blocco_ev}
{blocco_faq(faq_realta(org, corsi_veri, info), f'Domande frequenti su {org}')}
  <div class="cr-torna" role="navigation" aria-label="Corsi e servizi">
    <a class="btn btn-primary" href="{torna}#co-lista">Tutti i corsi {zona(corsi_org)[0]}</a>
{_bottone_servizi()}  </div>
{G.blocco_ecosistema('corsi')}
</article>
{G.blocco_ginetto()}</main>
{foot}
<script>
function toggleMobile(){{var m=document.getElementById('mobile-menu');if(m)m.classList.toggle('open');}}
function closeMobile(){{var m=document.getElementById('mobile-menu');if(m)m.classList.remove('open');}}
</script>
<script>{FILTER_JS}</script>
</body>
</html>
"""


# ── LA PAGINA SERVIZI: L'ESEMPIO IN ANTEPRIMA (07/10/2026) ────────────────
#
# Giovanni vuole una sezione SERVIZI (animatori, fotografi, benessere...) e
# per venderla gli serve una pagina d'esempio da far vedere. La prima e'
# CaRezza, e i dati sono quelli che ci sono gia': i suoi corsi della famiglia
# "Benessere" (massaggio infantile, MISP) sono servizi - su appuntamento,
# individuali o in piccolo gruppo, anche a domicilio - e gli altri restano
# corsi. Quindi la divisione si legge dalla CATEGORIA del foglio, non da un
# elenco di corsi scritto qui.
#
# E' UN'ANTEPRIMA, e vale tutto quello che vale per le anteprime dei corsi
# (STATI_ANTEPRIMA, 29/09): la pagina c'e' per chi ha il link, ma e' noindex,
# fuori sitemap, fuori dal registro, e nessuna pagina del sito ci porta. La
# sezione vera - un elenco, Ginetto, i link dalle schede - si costruisce coi
# primi si', non prima (TODO del downloader, "Sezione SERVIZI").
#
# DAL 09/10/2026 LO DICE LA COLONNA "Tipo" della tab Attivita: "servizio" =
# una cosa che si prenota quando serve. La scrive il downloader quando chi
# carica segna il pacco «Sono SERVIZI»; si puo' scrivere anche a mano. La riga
# resta in corsi.html (e nell'app) come prima.
# DAL 23/10/2026 UN INDIRIZZO SOLO PER REALTA': chi ha la pagina della realta'
# mostra i servizi li' (#servizi) e /servizi/<slug>.html e' un rimando; la
# pagina servizi qui sotto si scrive solo per chi quella pagina non ce l'ha.
# Vedi scrivi_servizi(). DAL 13/11/2026 l'indice /servizi/ e' pubblico per le
# sole societa' confermate (li' il perche'); Ginetto e i link dalle schede
# restano da fare (TODO del downloader, "Sezione SERVIZI").
DIR_SERVIZI = 'servizi'
TIPI_SERVIZIO = ('servizio', 'servizi')


def _e_servizio(c):
    return (c.get('tipo') or '').strip().lower() in TIPI_SERVIZIO


# I CENTRI (20/11/2026). Tipo "centro" = un centro estivo, invernale o
# pasquale, caricato dalla finestra con «Sono CENTRI» (solo chi paga). La sua
# pagina e' centri-*.html (genera_centri.py); qui sta solo sulla pagina della
# societa', nella sua sezione, e MAI fra i corsi: ha due date e non una
# stagione, e in corsi.html sarebbe un corso che dura due settimane.
TIPI_CENTRO = ('centro', 'centri')


def _e_centro(c):
    return (c.get('tipo') or '').strip().lower() in TIPI_CENTRO


def _e_corso(c):
    """Una riga che e' un corso vero: ne' servizio ne' centro."""
    return not _e_servizio(c) and not _e_centro(c)


def testo_servizi(org, servizi, info):
    """Il paragrafo che apre la pagina servizi: cosa, dove, per che eta'.
    Come testo_realta(), dice solo quello che i dati sanno - niente giorni,
    orari o prezzi, che nel foglio sono facoltativi."""
    disc = _uniche(_cat_foglia(c).lower() for c in servizi)
    comuni = _contati(c.get('citta') for c in servizi)
    fascia = _fascia(servizi)
    n = len(servizi)
    s = (f"{org} offre {_n(n, 'servizio', 'servizi')}"
         f"{' di ' + _e(disc) if disc else ''} per le famiglie"
         f"{' ' + _comuni_testo(servizi) if comuni else ''}"
         f", per {_chi(fascia[1] if fascia else None)}"
         f"{' ' + _fascia_testo(*fascia) if fascia else ''}.")
    return s


SERVIZI_CSS = """
/* La pagina servizi NON e' la pagina dei corsi con un'altra etichetta. Un corso
   ha il calendario dell'organizzatore (righe da scorrere, orari, filtri); un
   servizio lo prenota la famiglia quando le serve. Quindi qui poche schede
   APERTE - cosa ti fanno, per chi, dove - e un'azione sola: prenotare. */
.sv-lista{display:flex;flex-direction:column;gap:14px;margin:0 0 8px}
.sv-card{display:flex;gap:14px;align-items:flex-start;padding:16px;
  background:#fff;border:1px solid rgba(0,0,0,.09);border-radius:14px}
.sv-loc{flex:0 0 84px;display:block;line-height:0}
.sv-loc img{width:84px;height:84px;object-fit:cover;border-radius:10px}
.sv-body{min-width:0;flex:1}
.sv-nome{font-size:1.08rem;line-height:1.3;margin:2px 0 8px}
.sv-dati{display:grid;grid-template-columns:auto 1fr;gap:3px 10px;margin:0 0 8px;
  font-size:.92rem}
.sv-dati dt{opacity:.62}
.sv-dati dd{margin:0;font-weight:600}
.sv-descr{margin:0;font-size:.95rem;line-height:1.55}
@media(max-width:480px){.sv-card{flex-direction:column}
  .sv-loc{flex-basis:auto}.sv-loc img{width:100%;height:160px;object-position:top}}
.sv-prenota{margin:26px 0 0;padding:20px;border-radius:14px;
  background:var(--cream,#fdf8f3);border:1px solid rgba(45,74,92,.14)}
.sv-prenota h2{margin:0 0 6px;font-size:1.22rem}
.sv-prenota p{margin:0 0 12px;font-size:.96rem;line-height:1.55}
.sv-chiama{display:inline-flex;align-items:center;justify-content:center;gap:8px;
  min-height:48px;padding:0 22px;border-radius:999px;background:var(--navy,#2d4a5c);
  color:#fff;font-weight:700;text-decoration:none}
.sv-chiama:hover{background:var(--navy-dark,#1e3342)}
.sv-altro{margin:12px 0 0;font-size:.92rem}
.sv-altro a,.sv-torna a{color:var(--navy,#2d4a5c);font-weight:600}
"""


# Le pagine dei centri per stagione, come le scrive genera_centri.py: la
# colonna Stagione la scrive il downloader (STAGIONE_DEI_MESI_CENTRI).
PAGINE_CENTRI = {'estivi': ('centri estivi', '/centri-estivi.html'),
                 'invernali': ('centri invernali', '/centri-invernali.html'),
                 'carnevale': ('centri di Carnevale', '/centri-carnevale.html'),
                 'pasquali': ('centri pasquali', '/centri-pasquali.html')}


def _stagioni_centri(centri):
    """'centri estivi e invernali' dalle stagioni delle righe."""
    st = [k for k in PAGINE_CENTRI
          if any(k in (c.get('stagione') or '').lower() for c in centri)]
    if not st:
        return 'centri per le vacanze'
    agg = [PAGINE_CENTRI[k][0].split(' ', 1)[1] for k in st]
    return 'centri ' + (agg[0] if len(agg) == 1 else ', '.join(agg[:-1]) + ' e ' + agg[-1])


def _card_centro(c, org):
    """Una scheda centro sulla pagina della societa' (20/11/2026). Le classi
    sono quelle di _card_servizio: stessa forma, altre domande."""
    dati = []
    eta = eta_testo(c)
    if eta:
        dati.append(('Per chi', G.esc(eta)))
    di, df = G.pdate(c.get('dal')), G.pdate(c.get('scadenza'))
    quando = (c.get('periodo') or '').strip()
    if not quando and di:
        quando = (f"dal {di:%d/%m/%Y}" + (f" al {df:%d/%m/%Y}" if df and df != di else ''))
    if quando:
        dati.append(('Quando', G.esc(quando)))
    if c.get('giorni'):
        dati.append(('Orari', G.esc(c['giorni'])))
    dove = ', '.join(_uniche([c.get('sede'), c.get('citta')]))
    if dove:
        dati.append(('Dove', G.esc(dove)))
    if c.get('prezzo'):
        dati.append(('Costo', G.esc(c['prezzo'])))
    if c.get('iscrizioni'):
        dati.append(('Iscrizioni', G.esc(c['iscrizioni'])))
    loc = ''
    if c.get('loc'):
        mini, grande = G.loc_path(c['loc'], mini=True), G.loc_path(c['loc'])
        if mini and grande:
            loc = (f'<a class="sv-loc" href="{G.esc(grande)}" data-locandina '
                   f'target="_blank" rel="noopener" aria-label="Locandina di '
                   f'{G.esc(c["nome"])}"><img src="{G.esc(mini)}" alt="" '
                   f'width="84" height="84" loading="lazy" decoding="async"></a>')
    st = next((v for k, v in PAGINE_CENTRI.items()
               if k in (c.get('stagione') or '').lower()), None)
    altri = (f'<p class="sv-descr"><a href="{st[1]}">Tutti i {st[0]}</a></p>'
             if st else '')
    return (f'<article class="sv-card" id="c-{G.slugify(c.get("codice") or c["nome"])}" '
            f'data-org="{slug_realta(org)}" data-org-nome="{G.esc(org)}" '
            f'data-codice="{G.esc(_id_corso(c))}">{loc}<div class="sv-body">'
            f'<h3 class="sv-nome">{G.esc(c["nome"])}</h3>'
            + ('<dl class="sv-dati">' + ''.join(f'<dt>{k}</dt><dd>{v}</dd>'
                                                for k, v in dati) + '</dl>'
               if dati else '')
            + (f'<p class="sv-descr">{G.esc(c["descr"])}</p>' if c.get('descr') else '')
            + altri + '</div></article>')


def _card_servizio(c, org, info):
    """Una scheda servizio, aperta: per chi, dove, com'e' fatto. I dati sono
    quelli della riga del corso; cambia la domanda a cui rispondono."""
    dati = []
    eta = eta_testo(c)
    if eta:
        dati.append(('Per chi', G.esc(eta)))
    dove = ', '.join(_uniche([c.get('sede'), c.get('citta')]))
    # "anche a domicilio" solo se la descrizione lo dice: non si promette.
    if 'domicilio' in (c.get('descr') or '').lower():
        dove = f"{dove} · anche a domicilio" if dove else 'a domicilio'
    if dove:
        dati.append(('Dove', G.esc(dove)))
    if c.get('periodo'):
        dati.append(('Quando', G.esc(c['periodo'])))
    if c.get('prezzo'):
        dati.append(('Costo', G.esc(c['prezzo'])))
    if c.get('iscrizioni'):
        dati.append(('Prenotazione', G.esc(c['iscrizioni'])))
    loc = ''
    if c.get('loc'):
        mini, grande = G.loc_path(c['loc'], mini=True), G.loc_path(c['loc'])
        if mini and grande:
            loc = (f'<a class="sv-loc" href="{G.esc(grande)}" data-locandina '
                   f'target="_blank" rel="noopener" aria-label="Locandina di '
                   f'{G.esc(c["nome"])}"><img src="{G.esc(mini)}" alt="" '
                   f'width="84" height="84" loading="lazy" decoding="async"></a>')
    return (f'<article class="sv-card" id="s-{G.slugify(c.get("codice") or c["nome"])}" '
            f'data-org="{slug_realta(org)}" data-org-nome="{G.esc(org)}" '
            f'data-codice="{G.esc(_id_corso(c))}">{loc}<div class="sv-body">'
            f'<span class="co-cat">{G.esc(_cat_foglia(c))}</span>'
            f'<h3 class="sv-nome">{G.esc(c["nome"])}</h3>'
            + ('<dl class="sv-dati">' + ''.join(f'<dt>{k}</dt><dd>{v}</dd>'
                                                for k, v in dati) + '</dl>'
               if dati else '')
            + (f'<p class="sv-descr">{G.esc(c["descr"])}</p>' if c.get('descr') else '')
            + '</div></article>')


def _blocco_prenota(org, servizi, info):
    """"Come si prenota": l'unica cosa da fare su questa pagina. Il bottone
    chiama il primo numero dei recapiti (G.primo_telefono, lo stesso della
    barra delle schede evento); sotto, gli altri modi, se ci sono."""
    tel = (info.get('tel') or '').strip() or (
        _uniche(c.get('contatto') for c in servizi)[:1] or [''])[0]
    num = G.primo_telefono(tel)
    righe = []
    if num:
        righe.append(f'<a class="sv-chiama" href="tel:{G.esc(num)}">Chiama per prenotare</a>')
    altri = []
    if tel:
        altri.append(G.contatti_html(tel))
    mail = (info.get('email') or '').strip()
    if mail:
        altri.append(f'<a href="mailto:{G.esc(mail)}">{G.esc(mail)}</a>')
    for campo, etichetta in (('instagram', 'Instagram'), ('facebook', 'Facebook')):
        u = (info.get(campo) or '').strip()
        if u:
            altri.append(f'<a href="{G.esc(u)}" rel="sponsored noopener" '
                         f'target="_blank">{etichetta}</a>')
    if not righe and not altri:
        return ''
    indirizzo = ' · '.join(_uniche([info.get('indirizzo'), info.get('citta')]))
    return ('<section class="sv-prenota" aria-labelledby="sv-prenota-h">'
            '<h2 id="sv-prenota-h">Come si prenota</h2>'
            f'<p>Il giorno si concorda direttamente con {G.esc(org)}.'
            f'{" " + G.esc(indirizzo) + "." if indirizzo else ""}</p>'
            + ''.join(righe)
            + (f'<p class="sv-altro">{" · ".join(altri)}</p>' if altri else '')
            + '</section>')


def pagina_servizi(org, servizi, altri, info, css, nav, foot):
    """La pagina servizi di una realta' che NON ha la sua pagina: cosa ti
    fanno, per chi, come si prenota. Niente calendario: sarebbe il linguaggio
    dei corsi, ed e' quello che la faceva confondere con quella (07/10/2026).
    Chi la pagina ce l'ha, i servizi li mostra li' (pagina_realta, #servizi)."""
    slug = slug_realta(org)
    citta = (info.get('citta') or '').strip() or ', '.join(
        _uniche(c['citta'] for c in servizi))
    disc = _uniche(_cat_foglia(c).lower() for c in servizi)
    url = f"{SITE_URL}/{DIR_SERVIZI}/{slug}.html"
    titolo = (f"{org}: {_e(disc[:2]) or 'servizi'} per le famiglie"
              f"{G.a_citta(citta)} | DAOP")
    intro = testo_servizi(org, servizi, info)
    descr = G.trunc(intro, 300)
    claim = (info.get('occhiello') or '').strip()
    occhiello = (f'<p class="cr-sub">{G.esc(claim)}</p>' if claim else
                 f'<p class="cr-sub">{G.esc(_cap(_e(disc)))} per le famiglie'
                 f'{" " + G.esc(G.a_citta(citta).strip()) if citta else ""}</p>')
    logo = logo_path(info.get('logo'))
    logo_testa = (f'<img class="cr-logo" src="{G.esc(logo)}" alt="Logo di '
                  f'{G.esc(org)}" width="600" height="600" decoding="async">'
                  if logo else '')
    chi = ''
    if info.get('descr'):
        chi = (f'<details class="cr-chi"><summary>Chi è {G.esc(org)}</summary>'
               + _paragrafi(info['descr'], 'cr-descr') + '</details>')
    schede = "\n".join(_card_servizio(c, org, info) for c in servizi)
    # Il rimando «organizza anche corsi» non c'e' piu' (23/10/2026): questa
    # pagina si scrive solo per chi una pagina della realta' non ce l'ha
    # (scrivi_servizi), quindi non c'era niente a cui rimandare.
    return f"""<!DOCTYPE html>
<html lang="it">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{G.esc(titolo)}</title>
<meta name="description" content="{G.esc(descr)}">
<meta name="robots" content="noindex, follow">
<link rel="canonical" href="{url}">
<meta property="og:title" content="{G.esc(titolo)}">
<meta property="og:description" content="{G.esc(descr)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{url}">
<meta property="og:locale" content="it_IT">
<meta property="og:site_name" content="DAOP">
<meta property="og:image" content="{G.esc(logo_url(info.get('logo')) or G.ANTEPRIMA_IMG)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="daop:citta" content="{G.esc(citta)}">
<link rel="icon" href="/assets/images/favicon-96.png" type="image/png" sizes="96x96">
<link rel="apple-touch-icon" href="/assets/images/apple-touch-icon.png">
<link rel="preload" href="/assets/fonts/dm-sans-normal-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/assets/css/daop-system.min.css">
<style>{css}{G.GINETTO_CSS}{CSS}{CSS_REALTA}{SERVIZI_CSS}</style>
<script src="/assets/js/cookie-consent.js"></script>
<script src="/assets/js/daop-track.js" defer></script>
<script src="/assets/js/locandina.js" defer></script>
</head>
<body>
{nav}
<main id="contenuto">
<header class="page-hero">
  <div class="page-hero-inner">
    <div class="cr-crumb" role="navigation" aria-label="Percorso">
      <a href="/">Home</a> › <a href="/servizi/">Servizi per le famiglie</a> › <span>{G.esc(org)}</span>
    </div>
    {logo_testa}
    <span class="section-label">{G.esc(citta or 'Piemonte')} · Servizi per le famiglie</span>
    <h1>{G.esc(org)}</h1>
    {occhiello}{seguici_corsi(servizi)}
  </div>
</header>
<article class="cr-wrap" data-org="{slug}" data-org-nome="{G.esc(org)}">
  <p class="cr-intro">{G.esc(intro)}</p>
  <h2 class="cr-h" id="i-servizi">Cosa offre</h2>
  <div class="sv-lista">
{schede}
  </div>
  {_blocco_prenota(org, servizi, info)}
  {chi}
</article>
{G.blocco_ginetto()}</main>
{foot}
<script>
function toggleMobile(){{var m=document.getElementById('mobile-menu');if(m)m.classList.toggle('open');}}
function closeMobile(){{var m=document.getElementById('mobile-menu');if(m)m.classList.remove('open');}}
</script>
</body>
</html>
"""


# I BISOGNI DELL'INDICE /servizi/ (13/11/2026).
#
# Fino a oggi l'indice era una scheda per SOCIETA' con sotto l'elenco dei nomi.
# Ma chi arriva qui non cerca CaRezza: cerca «chi mi fa le foto al battesimo»,
# «un'animazione per il compleanno». La pagina entra dal bisogno, e la societa'
# e' la firma sotto la scheda - e' l'ordine delle directory di servizi, ed e'
# il contrario di corsi.html per una ragione: li' si filtra un calendario, qui
# si riconosce una cosa da prenotare.
#
# UNA LISTA CHIUSA E CORTA, ricavata per parole. Non si usa il secondo livello
# della categoria cosi' com'e' per la ragione scritta in _cat_macro: non e'
# stabile fra una rilettura e l'altra («Fotografia» / «Fotografia newborn»), e
# CaRezza da sola ne porta sei. Vince la PRIMA regola che trova una sua parola
# nella categoria o nel nome; quello che non ne trova va in «Altri servizi»,
# che e' il segnale per aggiungere una riga qui, non per scriverla sul foglio.
#
# NIENTE FILTRI NE' RICERCA, apposta: con una manciata di societa' filtrerebbero
# il vuoto. Le voci in cima sono ancore. Si riguarda sopra le 6-8 societa'.
#
# DAL 13/11/2026 (sera) E' LA TIPOLOGIA DEL FOGLIO. Giovanni ha chiesto la
# stessa lista nella tendina del carico, e ora una riga servizio nasce con la
# Categoria "Tipologia › Specifico" («Fotografia › Battesimo»): la prima meta'
# la sceglie una persona o il modello da TIPOLOGIE_SERVIZI nel downloader. I
# nomi qui sotto sono UNA COPIA di quella lista (piu' le parole, anche quelle
# copiate da _PAROLE_TIPOLOGIA): se cambia una cambia l'altra. Si legge prima
# la cella; le parole restano per le righe che la tipologia non ce l'hanno.
BISOGNI_SERVIZI = (
    ('Fotografia', ('fotograf', 'shooting', 'foto ')),
    ('Feste e animazione', ('compleann', 'festa', 'feste', 'animazion')),
    ('Benessere mamma e bambino',
     ('benessere', 'massaggi', 'gravidanz', 'pancione', 'rebozo', 'mamma',
      'neonat', 'misp', 'blessingway')),
)
# Sul foglio la tipologia di riserva e' «Altro»; in pagina, da titolo di una
# sezione, «Altro» da solo non dice di cosa.
BISOGNO_ALTRO = 'Altri servizi'


def bisogno_servizio(c):
    prima = _cat_macro(c).lower()
    for nome, _ in BISOGNI_SERVIZI:
        if prima == nome.lower():
            return nome
    testo = f"{c.get('cat') or ''} {c.get('nome') or ''} ".lower()
    for nome, parole in BISOGNI_SERVIZI:
        if any(p in testo for p in parole):
            return nome
    return BISOGNO_ALTRO


# NIENTE PIU' PACCHETTI (13/11/2026, Patrick: «perche' non possono esserci tutti
# i servizi delle singole pagine?»). Fino a oggi l'indice fondeva in una scheda
# le righe di una societa' con lo stesso inizio di nome (le prime due parole, o
# la testa prima di « - »): «Servizio Fotografico Natalizio / Battesimo /
# Comunione-Cresima» di Denis diventavano una scheda con tre «pacchetti», mentre
# «Sessione Newborn» o «Smash Cake» restavano a se'. La regola guardava come e'
# SCRITTO il nome, non cosa e' il servizio: un battesimo e il Natale non sono
# varianti dello stesso servizio. Ora l'indice ha UNA SCHEDA PER RIGA, come la
# pagina della societa' (#servizi): stesse schede, stesso conto.


def _frase(testo, massimo=170):
    """La prima frase di una descrizione, o le prime che stanno in `massimo`:
    nell'indice serve la riga che fa capire cos'e', il resto sta sulla scheda."""
    testo = ' '.join((testo or '').split())
    if len(testo) <= massimo:
        return testo
    frasi = re.split(r'(?<=[.!?])\s+', testo)
    out = ''
    for f in frasi:
        if out and len(out) + 1 + len(f) > massimo:
            break
        out = f"{out} {f}".strip()
    if len(out) > massimo:
        out = out[:massimo].rsplit(' ', 1)[0].rstrip(',;:') + '…'
    return out


def _card_indice_servizio(c, org, info, href):
    """Una scheda dell'indice: il servizio, chi lo fa, dove, e la strada per
    prenotarlo. `href` e' l'indirizzo dei servizi di quella societa'
    (scrivi_servizi): il link porta alla scheda di QUEL servizio (s-<codice>,
    lo stesso id di _card_servizio), che ha la descrizione intera e sotto
    «Come si prenota»."""
    primo = c
    base = href.split('#')[0]
    ancora = f"{base}#s-{G.slugify(primo.get('codice') or primo['nome'])}"
    img = ''
    mini = G.loc_path(primo['loc'], mini=True) if primo.get('loc') else ''
    foto = mini or logo_path(info.get('logo'))
    if foto:
        img = (f'<a class="sv-loc" href="{G.esc(ancora)}" tabindex="-1" aria-hidden="true">'
               f'<img src="{G.esc(foto)}" alt="" width="84" height="84" '
               f'loading="lazy" decoding="async"></a>')
    cc = [c]
    dove = ', '.join(_uniche(x.get('citta') for x in cc)) or (info.get('citta') or '').strip()
    if 'domicilio' in (c.get('descr') or '').lower():
        dove = f"{dove} · anche a domicilio" if dove else 'a domicilio'
    dati = []
    eta = _uniche(eta_testo(x) for x in cc)
    if len(eta) == 1:
        dati.append(('Per chi', G.esc(eta[0])))
    if dove:
        dati.append(('Dove', G.esc(dove)))
    prezzo = (c.get('prezzo') or '').strip()
    if prezzo:
        dati.append(('Costo', G.esc(prezzo)))
    d = _frase(c.get('descr'))
    corpo = f'<p class="sv-descr">{G.esc(d)}</p>' if d else ''
    return (f'<article class="sv-card" data-org="{slug_realta(org)}" '
            f'data-org-nome="{G.esc(org)}">{img}<div class="sv-body">'
            f'<h3 class="sv-nome"><a href="{G.esc(ancora)}">{G.esc(c["nome"])}</a></h3>'
            f'<p class="sv-chi">di <a href="{G.esc(href)}">{G.esc(org)}</a></p>'
            + ('<dl class="sv-dati">' + ''.join(f'<dt>{k}</dt><dd>{v}</dd>'
                                                for k, v in dati) + '</dl>'
               if dati else '')
            + corpo
            + f'<p class="sv-altro"><a href="{G.esc(ancora)}">Dettagli e come si prenota →</a></p>'
            '</div></article>')


# LE PAGINE PER PROVINCIA E LA FASCIA ILLUSTRATA (13/11/2026), chieste da
# Patrick: «la pagina corsi ha le pagine divise per provincia, con una bella
# immagine di header... rifarei la stessa struttura». Quindi /servizi/ resta
# l'hub e ogni provincia del sito ha la sua /servizi-provincia-<nome>.html,
# con la riga «Per provincia» in cima: e' lo split dei corsi del 06/10, con le
# stesse regole (vedi scrivi_province) - la pagina esiste anche vuota, perche'
# e' l'indirizzo che invecchia, ma non si propone e non va in indice.
# Quello che NON si copia dai corsi e' il corpo: niente elenco con i filtri,
# restano le sezioni per tipologia.
#
# L'IMMAGINE E' IN PRESTITO: e' la fascia dei corsi. Quando c'e' quella dei
# servizi (stesso formato: <nome>-1600.webp e <nome>-m.webp in
# assets/images/stagioni/) basta cambiare questa riga.
FASCIA_SERVIZI = '/assets/images/stagioni/corsi'


def href_servizi_prov(prov):
    p = (prov or '').strip().upper()
    return f"/servizi-provincia-{G.slugify(PROV_NOME.get(p, p))}.html"


def porte_servizi_province(conteggi, qui=None):
    """La riga delle province in cima ai servizi: il gemello di
    porte_province(), stessa regola - solo verso le province che un servizio
    ce l'hanno, col numero che la pagina mostra."""
    voci = [(p, conteggi[p]) for p in G.PROVINCE_PUBBLICATE
            if p != qui and conteggi.get(p)]
    if not voci:
        return ''
    etichetta = 'Altre province' if qui else 'Per provincia'
    link = ' '.join(
        f'<a href="{href_servizi_prov(p)}">{G.esc(PROV_NOME.get(p, p))} '
        f'<small>{n}</small></a>' for p, n in voci)
    return (f'  <div class="co-prov" role="navigation" aria-label="Servizi per provincia">'
            f'<span class="co-prov-t">{etichetta}:</span> {link}</div>\n')


# L'INTRODUZIONE DI /servizi/ (13/11/2026, Patrick: «testo introduttivo SEO
# friendly»). Prima la pagina apriva con una riga di conti («2 realta' e 18
# servizi per le famiglie: ...»), che a Google non dice per quali ricerche
# rispondere. Ora due paragrafi con le parole che una famiglia scrive davvero
# («fotografo battesimo», «animazione compleanno», «massaggio infantile»), ma
# SOLO per le tipologie che in pagina ci sono: un testo che promette un
# fotografo dove fotografi non ce ne sono e' una pagina che mente a chi arriva
# da Google. Le frasi seguono BISOGNI_SERVIZI: tipologia nuova = una riga qui.
_SERVIZI_TIPO = {
    'Fotografia': 'fotografi',
    'Feste e animazione': 'feste di compleanno con animazione',
    'Benessere mamma e bambino': 'benessere per mamma e bambino',
}


def testo_intro_servizi(voci, prov=None):
    """(html dei due paragrafi, meta description) dell'indice dei servizi.
    `voci` come in pagina_indice_servizi; vuote = None (ci pensa il chiamante)."""
    tutti = [c for _, servizi, _, _ in voci for c in servizi]
    if not tutti:
        return None
    presenti = [b for b, _ in BISOGNI_SERVIZI
                if any(bisogno_servizio(c) == b for c in tutti)]
    sigle = sorted({(c.get('prov') or '').strip().upper() for c in tutti if c.get('prov')})
    if prov:
        dove = f"in provincia di {PROV_NOME.get(prov, prov)}"
    elif sigle:
        nomi = [PROV_NOME.get(p, p) for p in sigle]
        dove = (f"in provincia di {nomi[0]}" if len(nomi) == 1
                else f"nelle province di {_e(nomi)}")
    else:
        dove = 'in Piemonte'
    # I comuni non vanno nel testo: le citta' sul foglio sono scritte come
    # vengono («Cuneo e dintorni»), e in fila diventano una frase storta. Le
    # dice ogni scheda.
    # IL TESTO E' QUELLO SCRITTO DA PATRICK (14/11/2026), parola per parola. Di
    # dinamico ci sono solo il posto («in provincia di Cuneo») e le frasi di una
    # tipologia, che si stampano solo se quella tipologia in pagina c'e': senza
    # fotografi, «se cerchi un fotografo...» sarebbe una promessa vuota.
    tipi = [_SERVIZI_TIPO[b] for b in presenti]
    foto = 'Fotografia' in presenti
    feste = 'Feste e animazione' in presenti
    mamma = 'Benessere mamma e bambino' in presenti
    domande = []
    if foto:
        domande.append("Cerchi un fotografo per il battesimo o per i primi giorni del tuo bambino?")
    if feste and mamma:
        domande.append("Stai organizzando una festa di compleanno o vorresti provare il massaggio infantile?")
    elif feste:
        domande.append("Stai organizzando una festa di compleanno?")
    elif mamma:
        domande.append("Vorresti provare il massaggio infantile?")
    p1 = ' '.join(domande + [
        f"Su DAOP trovi servizi per famiglie con bambini {dove}, proposti da "
        "professionisti e realtà del territorio che selezioniamo uno per uno."])
    p2 = ["Parti da quello che ti serve e guarda dove si svolge il servizio, a chi "
          "si rivolge e che cosa comprende."]
    if feste:
        p2.append("Se stai preparando una festa, puoi vedere che tipo di animazione viene proposta.")
    if foto:
        p2.append("Se cerchi un fotografo, puoi consultare le informazioni sulle sessioni "
                  "e sui pacchetti disponibili.")
    if mamma:
        p2.append("Per le attività dedicate a mamma e bambino, trovi le indicazioni "
                  "sull’età e su come si svolgono gli incontri, quando riportate nella scheda.")
    p3 = ("Nelle schede trovi anche il prezzo, quando indicato, e i contatti di chi "
          "offre il servizio. Puoi scrivere o telefonare direttamente per chiedere "
          "disponibilità, chiarire i dettagli e concordare la prenotazione per la "
          "data che ti serve.")
    numeri = (f"Oggi in elenco: {_n(len(voci), 'realtà', 'realtà')} e "
              f"{_n(len(tutti), 'servizio', 'servizi')}.")
    html = ''.join(f'  <p class="cr-intro{" sv-intro2" if k else ""}">{G.esc(t)}</p>\n'
                   for k, t in enumerate([p1, ' '.join(p2), p3]))
    html += f'  <p class="cr-intro sv-intro2 sv-numeri">{G.esc(numeri)}</p>\n'
    tipi_meta = _cap(_e(tipi)) if tipi else 'Servizi per famiglie con bambini'
    meta = (f"{tipi_meta} {dove}: i servizi per famiglie con bambini scelti "
            f"da DAOP, e come prenotarli.")
    if len(meta) > 160:
        meta = (f"Servizi per famiglie con bambini {dove}, scelti da DAOP: "
                f"per chi sono, dove, quanto costano e come si prenotano.")
    return html, meta


def _scheda_offerente(org, servizi, info, href):
    """La scheda di chi offre i servizi, nella linguetta «Chi li offre» di
    /servizi/. Lo stampo e' quello di scheda_realta() (logo accanto al nome,
    l'attacco della descrizione, una riga di numeri, il link alla pagina), ma
    conta SERVIZI e porta alla sezione #servizi della sua pagina. L'ancora e'
    la stessa (#r-<slug>), cosi' un link a una realta' apre questa vista."""
    logo = logo_path(info.get('logo'))
    nome = f'<a href="{G.esc(href)}">{G.esc(org)}</a>'
    testa = f'<h3>{nome}</h3>'
    if logo:
        testa = (f'<div class="co-realta-testa"><img class="co-logo" '
                 f'src="{G.esc(logo)}" alt="Logo di {G.esc(org)}" width="600" '
                 f'height="600" loading="lazy" decoding="async">{testa}</div>')
    dentro = []
    descr = (info.get('descr') or '').strip()
    if descr:
        dentro.append(f'<p class="co-realta-d">{G.esc(G.trunc(descr, 220))}</p>')
    tipi = _uniche(bisogno_servizio(c) for c in servizi)
    dove = ', '.join(_uniche(c.get('citta') for c in servizi)) or (info.get('citta') or '').strip()
    riga = [_n(len(servizi), 'servizio', 'servizi')] + ([', '.join(tipi)] if tipi else []) \
        + ([dove] if dove else [])
    dentro.append(f'<p class="co-realta-corsi">{G.esc(" · ".join(riga))}</p>')
    dentro.append(f'<p class="co-realta-vai"><a href="{G.esc(href)}">'
                  f'I servizi di {G.esc(org)} e come si prenotano →</a></p>')
    return (f'  <div class="co-realta" id="{_ancora(org)}" data-org="{G.slugify(org)}"'
            f' data-org-nome="{G.esc(org)}">\n    {testa}\n    '
            + '\n    '.join(dentro) + '\n  </div>')


# Lo script delle linguette di /servizi/: il gemello piccolo di quello dei
# corsi (vedi blocco_vista) - la vista la decide l'hash, al tocco la pagina non
# salta e l'indirizzo si aggiorna senza ricaricare.
SV_VISTA_JS = """<script>
(function(){var w=document.getElementById('sv-wrap'),b=document.getElementById('sv-vista');
if(!w||!b)return;w.classList.add('sv-js');
function vista(v){w.classList.toggle('is-realta',v==='realta');
[].forEach.call(b.querySelectorAll('[data-vista]'),function(a){var on=a.dataset.vista===v;
a.classList.toggle('is-on',on);if(on)a.setAttribute('aria-current','true');else a.removeAttribute('aria-current');});}
function daHash(){var id=(location.hash||'').slice(1),e=id&&document.getElementById(id),r=document.getElementById('realta');
if(e&&r&&r.contains(e))vista('realta');else if(e&&w.contains(e))vista('servizi');}
b.addEventListener('click',function(ev){var a=ev.target.closest('[data-vista]');if(!a)return;ev.preventDefault();
var p=b.getBoundingClientRect().top;vista(a.dataset.vista);
try{history.replaceState(null,'',a.dataset.vista==='realta'?'#realta':location.pathname+location.search);}catch(e){}
var d=b.getBoundingClientRect().top-p;if(d)window.scrollBy(0,d);});
window.addEventListener('hashchange',daHash);daHash();})();
</script>
"""


def pagina_indice_servizi(voci, css, nav, foot, in_indice=False, prov=None,
                          porte=''):
    """/servizi/: i servizi PER BISOGNO (vedi BISOGNI_SERVIZI), una scheda per
    servizio (una per riga del foglio, come sulla pagina della societa') e la societa'
    come firma. Lo stampo resta quello della pagina servizi - schede aperte,
    niente calendario. `voci` = (org, servizi, info, href)."""
    # `prov` = la sigla, sulla pagina di una provincia (le voci arrivano gia'
    # ristrette ai suoi servizi); None sull'hub. `porte` e' la riga di
    # porte_servizi_province(), gia' fatta.
    nome_prov = PROV_NOME.get(prov, prov) if prov else ''
    dove = f"in provincia di {nome_prov}" if prov else ''
    url = (f"{SITE_URL}{href_servizi_prov(prov)}" if prov
           else f"{SITE_URL}/{DIR_SERVIZI}/")
    titolo = f"Servizi per le famiglie{' ' + dove if dove else ''} | DAOP"
    voci = sorted(voci, key=lambda v: G.slugify(v[0]))
    n = sum(len(v[1]) for v in voci)
    if n:
        intro_html, descr = testo_intro_servizi(voci, prov)
        vuota = ''
    else:
        # La provincia senza servizi: la pagina c'e' (e' l'indirizzo che
        # invecchia), dice il vero e rimanda all'hub. E' fuori indice.
        descr = f"Servizi per le famiglie {dove}: in elenco non ce ne sono ancora."
        intro_html = f'  <p class="cr-intro">{G.esc(descr)}</p>\n'
        vuota = (f'  <p class="sv-altro"><a href="/{DIR_SERVIZI}/">Guarda tutti i '
                 f'servizi per le famiglie</a> delle altre province.</p>\n')
    if prov:
        percorso = (f'<a href="/">Home</a> › <a href="/{DIR_SERVIZI}/">Servizi per le '
                    f'famiglie</a> › <span>{G.esc(nome_prov)}</span>')
    else:
        percorso = '<a href="/">Home</a> › <span>Servizi per le famiglie</span>'
    # bisogno -> schede, nell'ordine di BISOGNI_SERVIZI e con «Altri» in coda.
    per_bisogno = {}
    for org, servizi, info, href in voci:
        suoi = {}
        for c in servizi:
            suoi.setdefault(bisogno_servizio(c), []).append(c)
        for b, cc in suoi.items():
            for c in cc:
                per_bisogno.setdefault(b, []).append(
                    _card_indice_servizio(c, org, info, href))
    ordine = [b for b, _ in BISOGNI_SERVIZI] + [BISOGNO_ALTRO]
    bisogni = [(b, per_bisogno[b]) for b in ordine if b in per_bisogno]
    salta = ''
    if len(bisogni) > 1:
        # Un <div role="navigation"> e non un <nav>: vedi porte_province().
        salta = ('  <div class="co-prov" role="navigation" aria-label="Che cosa cerchi">'
                 '<span class="co-prov-t">Che cosa cerchi?</span> '
                 + ' '.join(f'<a href="#b-{G.slugify(b)}">{G.esc(b)} '
                            f'<small>{len(schede)}</small></a>' for b, schede in bisogni)
                 + '</div>\n')
    sezioni = "\n".join(
        f'  <section class="sv-bisogno" id="b-{G.slugify(b)}" aria-labelledby="bh-{G.slugify(b)}">\n'
        f'  <h2 class="cr-h" id="bh-{G.slugify(b)}">{G.esc(b)}</h2>\n'
        f'  <div class="sv-lista">\n' + "\n".join(schede) + '\n  </div>\n  </section>'
        for b, schede in bisogni)
    # LE DUE LINGUETTE «Servizi / Chi li offre» (14/11/2026, Patrick: «come nella
    # pagina corsi»). Stesso interruttore di blocco_vista e stesse regole: due
    # link ad ancore, la vista la decide l'hash (un #r-<slug> apre chi li offre),
    # senza JS le schede delle realta' stanno in fondo. Con una realta' sola non
    # c'e' niente da scegliere e non si stampa. Le schede sono loro e non
    # scheda_realta(): quella conta «corsi» e linka righe della pagina corsi.
    vista, realta_html = '', ''
    if n and len(voci) > 1:
        vista = (
            '  <div class="co-vista" id="sv-vista" role="group" aria-label="Cosa mostrare">\n'
            f'    <a class="co-vista-b is-on" href="#sv-servizi" data-vista="servizi" aria-current="true">'
            f'Servizi <span>{n}</span></a>\n'
            f'    <a class="co-vista-b" href="#realta" data-vista="realta">'
            f'Chi li offre <span>{len(voci)}</span></a>\n'
            '  </div>\n')
        realta_html = (
            '  <div class="co-realta-wrap" id="realta">\n'
            '    <h2 class="co-realta-t">Chi offre i servizi</h2>\n'
            f'    <p class="co-realta-sub">{_n(len(voci), "realtà", "realtà")}'
            f'{" " + dove if dove else ""}: chi sono, dove lavorano, cosa offrono.</p>\n'
            + "\n".join(_scheda_offerente(org, servizi, info, href)
                        for org, servizi, info, href in voci)
            + '\n  </div>\n')
    corpo = (f'{porte}{vista}<div class="sv-wrap" id="sv-wrap">\n'
             f'<div id="sv-servizi">\n{salta}{sezioni}\n</div>\n{realta_html}</div>\n'
             if vista else f'{porte}{salta}{sezioni}')
    return f"""<!DOCTYPE html>
<html lang="it">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{G.esc(titolo)}</title>
<meta name="description" content="{G.esc(descr)}">
<meta name="robots" content="{'index, follow' if in_indice else 'noindex, follow'}">
<link rel="canonical" href="{url}">
<link rel="icon" href="/assets/images/favicon-96.png" type="image/png" sizes="96x96">
<link rel="apple-touch-icon" href="/assets/images/apple-touch-icon.png">
<link rel="preload" href="/assets/fonts/dm-sans-normal-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/assets/css/daop-system.min.css">
<style>{css}{G.GINETTO_CSS}{CSS}{CSS_REALTA}{SERVIZI_CSS}
/* padding:0 - il guscio del sito da' 100px a ogni <section>. */
.sv-bisogno{{scroll-margin-top:84px;margin:0;padding:0}}
.sv-bisogno .cr-h{{margin:30px 0 12px}}
.sv-nome{{margin:2px 0 2px}}
.sv-nome a{{color:inherit;text-decoration:none}}
.sv-nome a:hover{{text-decoration:underline}}
.sv-chi{{margin:0 0 8px;font-size:.92rem;opacity:.8}}
.sv-chi a{{color:var(--navy,#2d4a5c);font-weight:600}}
.sv-intro2{{margin-top:10px}}
.sv-numeri{{font-weight:600}}
/* Le linguette (vedi SV_VISTA_JS): le regole valgono solo con .sv-js, che
   mette lo script. Senza JS si vede tutto, le realta' in fondo. */
#sv-vista{{margin:18px 0 0}}
.sv-js:not(.is-realta) #realta{{display:none}}
.sv-js.is-realta #sv-servizi{{display:none}}
.sv-js.is-realta #realta{{margin-top:14px}}
.sv-wrap .co-realta{{scroll-margin-top:84px}}</style>
<script src="/assets/js/cookie-consent.js"></script>
<script src="/assets/js/daop-track.js" defer></script>
</head>
<body>
{nav}
<main id="contenuto">
<header class="page-hero hero-fascia co-hero" style="--fascia:url({FASCIA_SERVIZI}-1600.webp);--fascia-m:url({FASCIA_SERVIZI}-m.webp)">
  <div class="page-hero-inner">
    <div class="co-crumb" role="navigation" aria-label="Percorso">
      {percorso}
    </div>
    <span class="section-label">{G.esc(nome_prov) + ' · ' if nome_prov else ''}Famiglie</span>
    <h1>Servizi per le famiglie{f' <em>{G.esc(dove)}</em>' if dove else ''}</h1>
    <p>Quello che prenoti tu, quando ti serve.</p>{seguici_corsi([c for _, sv, _, _ in voci for c in sv], prov)}
  </div>
</header>
<article class="cr-wrap">
{intro_html}{corpo}{vuota}
</article>
{G.blocco_ginetto()}</main>
{foot}
<script>
function toggleMobile(){{var m=document.getElementById('mobile-menu');if(m)m.classList.toggle('open');}}
function closeMobile(){{var m=document.getElementById('mobile-menu');if(m)m.classList.remove('open');}}
</script>
{SV_VISTA_JS if vista else ''}
</body>
</html>
"""


def rimando_servizi(org, verso):
    """/servizi/<slug>.html di una realta' che ha la sua pagina: un rimando
    alla sezione #servizi di quella pagina, non un 404.

    E' la forma di rimando() in pagine_luoghi.py: GitHub Pages non fa redirect
    lato server, quindi refresh a zero piu' location.replace, canonical sul
    bersaglio. Niente noindex, per la ragione scritta in pagina_spostata() di
    genera_eventi.py: accanto a un canonical che punta altrove e' il segnale
    opposto, e rischia di passare alla pagina buona. In sitemap non c'era e
    non entra."""
    e = G.esc
    dest = f"{SITE_URL}{verso.split('#')[0]}"
    return f"""<!DOCTYPE html>
<html lang="it">
<head>
<meta charset="UTF-8">
<title>{e(org)}: servizi per le famiglie | DAOP</title>
<link rel="canonical" href="{e(dest)}">
<meta http-equiv="refresh" content="0; url={e(verso)}">
<script>location.replace({json.dumps(verso)});</script>
</head>
<body>
<p><a href="{e(verso)}">I servizi di {e(org)} su DAOP</a></p>
</body>
</html>
"""


def scrivi_servizi(gruppi, realta, css, nav, foot, anteprime=()):
    """I servizi di ogni societa' che ha righe col Tipo "servizio" (vedi
    TIPI_SERVIZIO): l'indice /servizi/ e, per ciascuna, un solo indirizzo.

    UN RIFERIMENTO UNICO PER REALTA' (23/10/2026). Se la realta' ha la sua
    pagina (ha_pagina), i servizi stanno li', nella sezione #servizi, e
    /servizi/<slug>.html diventa un rimando a quella sezione: l'indirizzo
    gia' mandato in giro (CaRezza, dal 07/10) continua a funzionare. Se la
    pagina non ce l'ha, la pagina servizi e' l'unica che ha, e si scrive come
    prima; il giorno che la realta' ha la sua pagina diventa un rimando da
    sola. Toglie le pagine delle societa' che i servizi non li hanno piu'.

    Restituisce (quanti servizi elenca l'indice PUBBLICO - 0 se e' ancora
    nascosto, vedi sotto - e i file delle pagine provincia in indice): li
    leggono corsi.html, la home e la sitemap."""
    import glob as _glob
    in_anteprima = {id(c) for c in anteprime}
    dest = os.path.join(ROOT, DIR_SERVIZI)
    vive, voci = set(), []
    for org, corsi_org in gruppi.items():
        slug = slug_realta(org)
        servizi = [c for c in corsi_org if _e_servizio(c)]
        if not servizi:
            continue
        altri = [c for c in corsi_org if _e_corso(c)]
        os.makedirs(dest, exist_ok=True)
        f = f"{slug}.html"
        vive.add(f)
        info = realta.get(G.slugify(org), {})
        if ha_pagina(info):
            href = f"{url_realta(org)}#servizi"
            pagina = rimando_servizi(org, href)
        else:
            href = f"/{DIR_SERVIZI}/{f}"
            pagina = pagina_servizi(org, servizi, altri, info, css, nav, foot)
        _scrivi_se_cambia(os.path.join(dest, f), f"{DIR_SERVIZI}/{f}",
                          pagina, len(servizi))
        voci.append((org, servizi, info, href))
    # L'INDICE (23/10/2026), chiesto da Giovanni: «/servizi non esiste, anche
    # solo per noi». Sparisce con l'ultima societa' (il glob qui sotto lo pota).
    #
    # DAL 13/11/2026 E' PUBBLICO, MA SOLO COI SI' (Patrick: «fallo vedere nel
    # sito»). Ci entrano le societa' con la scheda confermata() e, di quelle, i
    # servizi che non sono in anteprima: e' la regola dei corsi (una proposta
    # non esce in nessun elenco finche' non dice si'), e quel giorno c'erano
    # CaRezza confermata e Denis Dutto ancora proposta. Con almeno un si'
    # l'indice e' in indice, in sitemap e linkato da corsi.html; la societa'
    # entra da sola quando la sua cella Stato cambia.
    # Senza nessun si' resta com'era nato: tutte le societa', noindex, senza
    # link - la pagina «per noi» da far vedere a chi deve ancora rispondere.
    pubbliche = []
    for org, servizi, info, href in voci:
        suoi = [c for c in servizi if id(c) not in in_anteprima]
        if suoi and confermata(info):
            pubbliche.append((org, suoi, info, href))
    n_pubblici = sum(len(v[1]) for v in pubbliche)
    # Le pagine provincia (13/11/2026) nascono con l'indice pubblico e spariscono
    # con lui: finche' la sezione e' «per noi» non c'e' niente da dividere.
    conteggi_prov = {}
    for _org, suoi, _info, _href in pubbliche:
        for c in suoi:
            sigla = (c.get('prov') or '').strip().upper()
            if sigla in G.PROVINCE_PUBBLICATE:
                conteggi_prov[sigla] = conteggi_prov.get(sigla, 0) + 1
    prov_in_indice_sv = []
    for sigla in G.PROVINCE_PUBBLICATE:
        file = href_servizi_prov(sigla).lstrip('/')
        path = os.path.join(ROOT, file)
        if not pubbliche:
            if os.path.exists(path):
                os.remove(path)
                print(f"[genera_corsi] servizi: tolta {file}")
            continue
        sue = [(org, [c for c in suoi
                      if (c.get('prov') or '').strip().upper() == sigla],
                info, href) for org, suoi, info, href in pubbliche]
        sue = [v for v in sue if v[1]]
        quanti = conteggi_prov.get(sigla, 0)
        # In indice con la soglia delle altre pagine provincia (MIN_LANDING):
        # sotto, sarebbe un doppione sottile della pagina di una societa'.
        dentro = quanti >= G.MIN_LANDING
        _scrivi_se_cambia(path, file,
                          pagina_indice_servizi(
                              sue, css, nav, foot, in_indice=dentro, prov=sigla,
                              porte=porte_servizi_province(conteggi_prov, qui=sigla)),
                          quanti)
        if dentro:
            prov_in_indice_sv.append(file)
    if voci:
        vive.add('index.html')
        in_pagina = pubbliche or voci
        _scrivi_se_cambia(os.path.join(dest, 'index.html'), f"{DIR_SERVIZI}/index.html",
                          pagina_indice_servizi(
                              in_pagina, css, nav, foot,
                              in_indice=bool(pubbliche),
                              porte=porte_servizi_province(conteggi_prov)),
                          sum(len(v[1]) for v in in_pagina))
        fuori = [v[0] for v in voci if v[0] not in {p[0] for p in pubbliche}]
        if pubbliche and fuori:
            print(f"[genera_corsi] servizi: indice pubblico con {len(pubbliche)} "
                  f"societa'; fuori finche' non dicono si': {', '.join(sorted(fuori))}")
        elif not pubbliche:
            print("[genera_corsi] servizi: nessuna societa' confermata, "
                  "l'indice resta noindex e senza link")
    for path in _glob.glob(os.path.join(dest, '*.html')):
        if os.path.basename(path) not in vive:
            os.remove(path)
            print(f"[genera_corsi] servizi: tolta {os.path.basename(path)}")
    if vive:
        print(f"[genera_corsi] servizi: {len(vive)} "
              + ("pagina" if len(vive) == 1 else "pagine")
              + f" ({', '.join(sorted(vive))})")
    return n_pubblici, prov_in_indice_sv


def porta_servizi(n):
    """La riga «Cerchi un servizio?» in cima a corsi.html, sotto le province:
    il link che porta a /servizi/ (13/11/2026). Stesso stampo di
    porte_province() - e per la stessa ragione un <div role="navigation"> e non
    un <nav>. Non si stampa finche' l'indice non e' pubblico (n = 0)."""
    if not n:
        return ''
    return (f'  <div class="co-prov" role="navigation" aria-label="Servizi per le famiglie">'
            f'<span class="co-prov-t">Cerchi un servizio?</span> '
            f'<a href="/{DIR_SERVIZI}/">Servizi per le famiglie <small>{n}</small></a></div>\n')


def _francobollo(c):
    """Il quadrato a sinistra della riga: la MINIATURA della locandina se c'e',
    se no il disegno (illustrazione o pittogramma).

    09/09/2026, chiesto da Patrick due volte. Il no del giorno prima si reggeva
    su una frase sbagliata — «le tre righe dell'atletica che differiscono solo
    per l'eta' avrebbero tre francobolli identici, ed e' li' che si sceglie» —
    e a smontarla e' bastato guardare l'ORDINE della pagina invece dei soli
    conteggi. L'elenco e' disciplina -> eta' -> comune, quindi le tre righe che
    condividono il volantino (Esordienti/Ragazzi/Cadetti dello stesso comune)
    non sono MAI vicine: in mezzo ci stanno le altre sedi. Misurato: le righe
    col volantino uguale a quella SOPRA sono **2 su 32**, non 20.

    E il verso e' l'opposto di quello che avevo scritto. Le righe 6-10 sono
    cinque Esordienti in cinque comuni: stessa identica icona (il corridore) e
    cinque volantini diversi. Li' l'anteprima distingue e il disegno no.

    Resta vero che a 60px un volantino verticale non si legge — ma la regola di
    NN/g sui francobolli chiede che siano «recognizably different», non
    leggibili, e distinti lo sono.

    **La miniatura, non l'originale**, ed e' la differenza con i centri: questa
    e' la posizione dell'ELENCO, dove vale la regola gia' scritta per l'agenda.
    Le 20 locandine dei corsi hanno tutte la loro miniatura su disco (media
    25,7 KB contro ~86 dell'originale), quindi qui costa zero — mentre
    `centri-estivi.html`, che questa idea l'aveva per prima, serve ancora gli
    originali ed e' il difetto aperto dell'08/09.

    Il disegno NON sparisce: resta il ripiego per le righe senza locandina, che
    e' la regola di `loc_path()` — quello che manca non si stampa e non si
    inventa. Oggi sono zero, domani e' la prima riga che entra senza volantino.
    """
    src = G.loc_path(c['loc'], mini=True) if c['loc'] else ''
    if src:
        return (f'<img class="ev-thumb" src="{G.esc(src)}" alt="" '
                f'loading="lazy" decoding="async">')
    return f'<span class="ev-thumb is-ph" aria-hidden="true">{_icona(c)}</span>'


def indice_realta_path():
    """Dove va il registro delle pagine realta'. SEGUE `DIR_REALTA`.

    NON e' un secondo interruttore da ricordare, ed e' tutto il punto: il
    registro dice a genera_eventi.py quali pagine esistono *in quella
    cartella*, quindi se la cartella si sposta deve spostarsi anche lui.

    Con due variabili indipendenti chi deviava solo la prima — cioe'
    `prova_corsi.py`, che sposta `DIR_REALTA` su `corsi-prova/` — scriveva le
    realta' FINTE dentro il registro VERO. Nessun errore da nessuna parte, e al
    giro dopo la riga «Organizzatore: I corsi di …» sulle schede evento
    rimandava a `/corsi-prova/…`, che in produzione non esiste. Lo salvava solo
    il fatto che la run notturna riscrive il registro sempre: bastava
    committare il file per pubblicare ~400 link a un 404.

    Il ripiego non e' "non scrivere niente": e' la stessa scelta gia' fatta per
    le pagine, che la prova non salta ma REINDIRIZZA in una cartella sua. Cosi'
    la prova esercita lo stesso codice della produzione e resta ispezionabile.
    """
    if DIR_REALTA == 'corsi':
        return G.INDICE_REALTA_PATH
    return os.path.join(ROOT, DIR_REALTA, '_realta-pagine.json')


def _bottone_servizi():
    """Il bottone verso /servizi/ in coda alle pagine delle societa', solo se
    l'indice e' pubblico (01/01/2027: finiti i servizi, portava a una pagina
    tolta). Il numero lo scrive il primo giro, vedi main()."""
    if not G.conteggi_leggi().get('servizi'):
        return ''
    return (f'    <a class="btn btn-teal" href="/{DIR_SERVIZI}/">'
            'Tutti i servizi per le famiglie</a>\n')


def scrivi_realta(gruppi, realta, css, nav, foot, in_anteprima=()):
    """Scrive le pagine delle realta' che se le meritano, e toglie quelle che
    non se le meritano piu'.

    LA RIMOZIONE NON E' UNA SVISTA. Ovunque sul sito le pagine non si cancellano
    mai — una scheda evento resta online marcata "edizione conclusa", perche'
    l'anzianita' dell'URL e' l'unico asset che non si ricompra. Qui e' diverso, e
    la differenza e' che questa pagina e' UNO SPAZIO PAGATO: quando la presenza
    finisce, continuare a pubblicarla vuol dire pubblicare una realta' che non e'
    piu' nella guida. Era lo stesso problema che i luoghi hanno avuto aperto fino
    al 12/09/2026 ("Premium_al, la data di scadenza: niente si spegne da solo"),
    risolto qui nel verso giusto — e prima che li'.

    La scheda in corsi.html invece resta finche' la realta' ha corsi nel foglio,
    e con lei l'ancora #r-…: i link gia' girati non si rompono comunque.

    `in_anteprima`: gli slug delle societa' che hanno corsi in anteprima (vedi
    STATI_ANTEPRIMA). La loro pagina c'e', ma fuori da registro e sitemap."""
    import glob as _glob
    dest = os.path.join(ROOT, DIR_REALTA)
    os.makedirs(dest, exist_ok=True)
    vive, scritte, in_indice = set(), 0, set()
    # Il registro per il verso opposto: da una scheda evento alla pagina di chi
    # lo organizza (link_realta in genera_eventi.py). Si scrive QUI, dove si sa
    # quali pagine esistono davvero, e si legge con un giro di ritardo - lo
    # stesso patto di data/luoghi-comuni.json e data/conteggi.json.
    indice = {}
    for org, v in gruppi.items():
        info = realta.get(G.slugify(org), {})
        if not ha_pagina(info):
            continue
        f = f"{slug_realta(org)}.html"
        vive.add(f)
        # UNA SOCIETA' IN ANTEPRIMA (29/09/2026, vedi STATI_ANTEPRIMA): la
        # pagina si scrive, perche' il link e' gia' stato mandato, ma nessuno
        # ci arriva se non da quel link. Niente registro (le schede evento non
        # ci puntano), niente sitemap, e noindex anche se la tab Realta dicesse
        # "confermata": lo Stato vero, qui, e' quello dei suoi corsi.
        if slug_realta(org) in in_anteprima:
            info = dict(info, stato='anteprima')
        else:
            indice[slug_realta(org)] = {'nome': org,
                                        'url': f"/{DIR_REALTA}/{f}"}
        # Solo le confermate vanno in sitemap. Non e' una restrizione in piu':
        # e' l'invariante che aggiorna_sitemap dichiara gia' - una URL in
        # sitemap con robots noindex sono due ordini che si contraddicono.
        if confermata(info):
            in_indice.add(f)
        path = os.path.join(dest, f)
        nuovo = pagina_realta(org, v, info, css, nav, foot)
        vecchio = open(path, encoding='utf-8').read() if os.path.exists(path) else ''
        if nuovo != vecchio:
            open(path, 'w', encoding='utf-8').write(nuovo)
            scritte += 1
    tolte = []
    for path in _glob.glob(os.path.join(dest, '*.html')):
        if os.path.basename(path) not in vive:
            os.remove(path)
            tolte.append(os.path.basename(path))
    # Si riscrive SEMPRE, anche vuoto: una realta' che perde la pagina deve
    # perdere anche i link che ci puntano, e un file lasciato indietro li
    # terrebbe in piedi verso un 404. E' il contrario del patto di
    # centri-stagioni.json, che invece FONDE - li' un foglio non letto non deve
    # spegnere una voce di nav; qui la verita' e' cosa c'e' su disco, e questa
    # funzione l'ha appena stabilita.
    with open(indice_realta_path(), 'w', encoding='utf-8') as fh:
        json.dump(indice, fh, ensure_ascii=False, indent=1, sort_keys=True)
    print(f"[genera_corsi] pagine realta': {len(vive)} pubblicate "
          f"({scritte} riscritte), {len(in_indice)} in indice"
          + (f", {len(tolte)} tolte: {', '.join(tolte)}" if tolte else ""))
    if vive and not in_indice:
        # Va DETTO, non dedotto dal silenzio: una pagina online e fuori da
        # Google somiglia in tutto a una in indice, e la differenza la vede solo
        # chi guarda il sorgente.
        print(f"[genera_corsi] nessuna realta' ha lo Stato 'confermata' nella "
              f"tab Realta: le pagine sono online ma tutte noindex")
    if not vive:
        print(f"[genera_corsi] nessuna realta' ha una descrizione di almeno "
              f"{MIN_DESCR_REALTA} caratteri nella tab Realta: nessuna pagina "
              f"dedicata (resta la scheda in corsi.html)")
    return in_indice


# ── CHI RISPONDE A CHI SCRIVE ────────────────────────────────────────────
#
# Deciso da Patrick il 21/08/2026: Cuneo la segue Giovanni, Alessandria e Asti
# le seguiamo noi. Non e' una cortesia — e' il modello dei partner territoriali:
# chi cura un territorio e' quello che le societa' di quel territorio conoscono
# gia', e mandarle a un indirizzo che non risponde e' il modo piu' veloce di
# perdere una scheda.
#
# La riga si compone dai DATI, non da un testo scritto a mano: finche' i corsi
# sono tutti di Cuneo si legge un indirizzo solo, e la seconda mail compare da
# se' il giorno che entra la prima societa' di Alessandria. Un testo fisso con
# due indirizzi direbbe oggi una cosa non vera.
#
# Dal 15/09/2026 Giovanni scrive da cuneo@daop.it: prima era
# collabora@eventiperbambinicuneo.it, il dominio del suo vecchio sito, che dal
# 21/08 non si usa piu'. Il nome di quel sito non compare piu' in pagina.
# Gli indirizzi si leggono da PROVINCE_IG: sono gli stessi che il credito delle
# schede evento stampa per quella provincia, e due elenchi divergerebbero.
MAIL_PROV = {s: f['mail'] for s, f in G.PROVINCE_IG.items() if f.get('mail')}
MAIL_DEFAULT = G.MAIL_DAOP


def _mail_per(corsi):
    """[(province, mail)], nell'ordine in cui vanno scritte. Le province che
    condividono un indirizzo stanno insieme."""
    provs = sorted({(c['prov'] or '').strip().upper() for c in corsi if c['prov']})
    if not provs:
        return [([], MAIL_DEFAULT)]
    gruppi = {}
    for p in provs:
        gruppi.setdefault(MAIL_PROV.get(p, MAIL_DEFAULT), []).append(p)
    # Prima l'indirizzo che copre piu' province: e' quello che risponde a piu'
    # gente, e la frase comincia da li'.
    return sorted(((v, k) for k, v in gruppi.items()),
                  key=lambda kv: (-len(kv[0]), kv[1]))


def _elenco_prov(sigle):
    nomi = [PROV_NOME.get(s, s) for s in sigle]
    if len(nomi) == 1:
        return nomi[0]
    return ', '.join(nomi[:-1]) + ' e ' + nomi[-1]


def blocco_adesione(corsi):
    """L'invito alle societa', in coda alla pagina.

    NON DICE CHE E' GRATIS, e non e' una dimenticanza: fino al 21/08/2026 c'era
    scritto "la scheda e' gratuita e la compiliamo noi". Giovanni ha fatto
    notare che regalare tutto in vetrina rende impossibile far percepire il
    valore di quello che si vende — e la decisione presa e' che la presenza
    nella guida sia una sola, uguale per tutti, e pagata. Da qui la riga: non si
    scrive un prezzo (si tratta caso per caso) e non si scrive "gratuita", che
    e' una promessa che poi va ritirata.

    E non dice nemmeno "scopri di piu'": dice cosa comprende, perche' e' quello
    che una societa' deve sapere prima di scrivere."""
    caselle = _mail_per(corsi)
    parti = []
    for sigle, mail in caselle:
        eti = (f"In provincia di {_elenco_prov(sigle)} scrivi a "
               if len(caselle) > 1 else "Scrivici a ")
        parti.append(f'{eti}<a href="mailto:{mail}">{mail}</a>')
    return (
        '  <p class="co-nota"><strong>Sei una scuola, un\'associazione o una '
        'società sportiva e proponi attività per bambini e ragazzi?</strong> '
        'Stiamo costruendo una guida alle attività per famiglie: la presenza '
        'comprende la vostra realtà, i corsi che proponete, le informazioni '
        'utili per le famiglie, le prove e gli open day collegati al calendario '
        'degli eventi. ' + '. '.join(parti) + '.</p>')


def _cat_foglia(c):
    """"Sport › Pallavolo" -> "Pallavolo". Il secondo livello e' quello che dice
    davvero cos'e' il corso: "Pallavolo" vale piu' di "Sport".

    SI SCRIVE, NON SI FILTRA (26/08/2026, vedi _cat_macro)."""
    return (c.get('cat') or '').split('›')[-1].strip()


def _cat_macro(c):
    """"Sport › Pallavolo" -> "Sport". La famiglia, ed e' quella che FILTRA.

    Fino al 26/08/2026 la tendina era costruita sul secondo livello. Giovanni:
    "disciplina e' gia' sfuggito di mano: troppe! nel giro di poco ci metti piu'
    a cercare il filtro che ti serve che il corso stesso". Aveva ragione, e la
    ragione vera e' peggiore di quella che si vedeva in pagina: IL SECONDO
    LIVELLO NON E' STABILE. Le stesse quattro locandine, lette tre volte,
    davano "Coro"/"Canto corale", "Musica gioco"/"Musica per bambini",
    "Musica per bambini"/"Musica per l'infanzia", "Musica d'insieme"/"Musica
    pop" - mentre il primo livello ha detto "Musica" sei volte su sei. Filtrare
    su una parola che cambia a ogni rilettura vuol dire mandare due locandine
    identiche in due filtri diversi, e non e' un problema di UX: e' un filtro
    che perde delle righe.

    Il primo livello invece e' una lista chiusa dettata dal prompt (Sport,
    Musica, Danza, Teatro, Lingue, Arte, Studio, Natura, Altro), e una lista
    chiusa e' l'unica cosa su cui si possa filtrare.

    La disciplina non sparisce: resta scritta in riga sulla scheda, dove serve a
    leggere, e nell'elenco "Attivita'" della realta'. Cambia solo chi comanda la
    tendina.
    """
    testo = (c.get('cat') or '').strip()
    if not testo:
        return ''
    return testo.split('›')[0].strip()


def _ancora(org):
    """L'ancora della realta': #r-pgs-roccavione. E' il link che si manda a una
    societa' ("questa e' la tua pagina"), quindi il nome se lo porta scritto e
    non dipende dall'ordine dell'elenco."""
    return 'r-' + G.slugify(org or 'altre-realta')


def _id_corso(c):
    """L'ancora di un singolo corso. Serve alla scheda della realta', che elenca
    i suoi corsi e ci deve poter mandare: senza, quell'elenco sarebbe un elenco
    di nomi che non porta da nessuna parte.

    IL CODICE, e non il nome (07/09/2026). Finche' era societa'+nome, due sedi
    dello stesso corso davano LO STESSO id: l'ASD Atletica Mondovi' ha
    "Esordienti (Scuole Elementari)" a Mondovi' e a Dogliani, e "Atletica
    Ragazzi/e (1 e 2 Media)" in quattro paesi. Sulla sua pagina finivano 13 card
    con 4 id in tutto, e l'elenco "Corsi:" della scheda mandava tutti sulla
    prima: chi cercava Ceva atterrava su Mondovi'. Non si vedeva perche' fino al
    07/09 quelle righe erano FUSE in una card sola, e un doppione fuso e' un
    doppione che non si nota. La prova sui gruppi guardava la fusione, non gli
    id; adesso li conta prova_corsi_separati.py.
    Il comune non basterebbe: due corsi omonimi nello stesso paese sono un caso
    vero (ci girava sopra una prova). Il CODICE invece e' unico per costruzione,
    non si riusa mai - e' l'ancora della scheda anche sull'app - e sopravvive al
    cambio di nome, che e' la ragione per cui anche data-codice porta lui.
    Il ripiego con nome e comune resta per le righe senza codice: sono quelle
    scritte a mano nel foglio, e senza ripiego non avrebbero nessuna ancora."""
    cod = (c.get('codice') or '').strip()
    if cod:
        return 'c-' + G.slugify(cod)
    return 'c-' + G.slugify(
        f"{c.get('org', '')}-{c.get('nome', '')}-{c.get('citta', '')}")


# ANNULLATO IL 07/09/2026: lo stesso corso in piu' paesi NON si unisce piu'.
#
# Qui stava raggruppa_per_comune() (03/09/2026): le righe con lo stesso nome,
# stessa societa', stessa categoria e stessa fascia d'eta' in comuni diversi
# diventavano UNA card, con l'elenco delle sedi nel dettaglio. Il conto che
# l'aveva fatta nascere era buono - l'ASD Atletica Mondovi' ha 4 fasce d'eta' x
# 5 comuni, cioe' diciassette righe che dicono quattro cose - e la scelta era
# esplicitamente "si raggruppa solo per STAMPARE, il foglio resta com'e'".
#
# PERCHE' NON FUNZIONAVA. La card e' UNA, e i campi sono uno per card: la
# locandina, il referente, il contatto, la sede e i giorni restavano quelli
# della capofila. Cosi' sotto "Si tiene in 5 comuni" un genitore di Ceva
# leggeva il numero di Monica (Mondovi'), guardava la locandina di Mondovi' e
# telefonava alla persona sbagliata. Non era un difetto di dati - sul foglio le
# cinque righe sono complete e diverse, ognuna col suo referente e la sua
# locandina - era la pagina a nasconderle: raggruppare mostra i campi di UNA
# riga sopra i comuni di CINQUE, e non c'e' modo di scegliere quale mostrare.
#
# E il difetto si era gia' visto una volta, il 07/09 stesso, da un'altra porta:
# i comuni delle sedi finivano nella tendina del filtro senza avere una card a
# cui corrispondere, e sceglierli SVUOTAVA la pagina. La toppa di allora
# (data-comuni con tutte le sedi) e' sparita con la fusione: adesso ogni card
# ha il suo unico comune, che e' anche il solo modo in cui il filtro e il conto
# dei comuni dicono la verita' senza attributi in piu'.
#
# La leggibilita' resta un problema vero (16 card attive per una societa' sola)
# ma si risolve dove non si perde niente: nell'ORDINE e nei filtri, non
# fondendo righe che hanno dati diversi. Se un domani si riprova, la sola
# variante difendibile e' fondere solo quando locandina, referente, contatto,
# sede e giorni sono IDENTICI su tutte le sedi - cioe' quando non c'e' niente
# da scegliere. Sull'Atletica non scatterebbe mai.
#
# Con la funzione sono andati via _somiglianza_nome(), _parole_nome() e la
# soglia SOMIGLIANZA_STESSO_CORSO (misurata: le coppie da unire stavano tutte a
# 100, quelle da tenere separate a 50 o meno). Erano usati solo da lei.


def card(c, idx, pagine=(), qui_org=None, voce=None):
    """Una scheda in stile agenda: riga sempre visibile + dettaglio che si apre
    al tocco. Riusa le classi .event-card/.ev-* del resto del sito.

    LA RIGA CHIUSA PORTA TRE DATI, E SONO I TRE DEI FILTRI: disciplina, eta',
    comune. E' la richiesta di Giovanni del 21/08/2026, e la ragione e' che
    questa pagina si legge scorrendo: chi e' arrivato qui sta scremando, non
    ancora scegliendo. I giorni e gli orari — che prima stavano in riga —
    servono a chi ha gia' scremato, quindi scendono nel dettaglio: sono anche il
    dato piu' lungo e piu' fragile, perche' cambiano a stagione in corso.

    LA DISCIPLINA SI SCRIVE SEMPRE, ed e' un cambio rispetto a prima. Usciva
    solo dove il gruppo mescolava piu' discipline, perche' dentro una societa'
    di pallavolo "Pallavolo" ripetuto su cinque righe e' rumore. Quel
    ragionamento vale in un elenco raggruppato per realta'; qui l'elenco e'
    piatto e la riga sopra puo' essere un corso di musica, quindi la disciplina
    e' il primo dato utile e non una ripetizione.

    NIENTE PILLOLA "SCHEDA COMPLETA". Dal 21/08/2026 la presenza nella guida e'
    una sola e uguale per tutti: non esiste piu' un livello gratuito da cui
    distinguersi, quindi un bollino che dice "questa ha aderito" distinguerebbe
    da niente. Quello che il premium faceva davvero — descrizione lunga,
    locandina — ce l'ha adesso ogni scheda che abbia il materiale."""
    color, tint, ink = ACCENTO
    det_id = f"det-co-{idx}"
    r = eta_range(c)

    # Il comune, non la sede: l'indirizzo della palestra e' lungo e in riga non
    # aiuta a scegliere. La sede sta nel dettaglio, col suo segnaposto.
    bits = []
    et = eta_testo(c)
    if et:
        bits.append(G.esc(et))
    if c['citta']:
        bits.append(G.esc(G.trunc(c['citta'], 34)))

    tags = []
    # L'open day sta in RIGA e non solo nel dettaglio: e' l'unica cosa della
    # pagina che scade. Un corso lo trovi anche fra un mese, un open day no.
    od = openday(c)
    if od:
        tags.append('<span class="ev-pill is-openday">Open day</span>')
    # NIENTE CARTELLINO SULLA PROVA (26/08/2026, feedback di Giovanni).
    # Diceva "Prova gratuita" su qualunque riga con la colonna Prova piena, e il
    # 26/08 l'avevo corretto in "Lezione di prova" quando il campo non diceva
    # gratis. Ma il rilievo vero era un altro, e piu' a monte: "credo che tutti i
    # corsi di questo mondo ti permettano di provare, quelli che non lo fanno e'
    # perche' hanno da farti pagare l'entrata - quindi l'etichetta la
    # toglierei". Ha ragione, ed e' lo stesso argomento che il 12/08 ha ucciso
    # la colonna "Adatto Famiglie": un cartellino che ce l'hanno (quasi) tutti
    # non fa scegliere nessuno, occupa la riga e la fa sembrare piu' piena di
    # quanto sia.
    # IL DATO RESTA: la data della lezione di prova sta nel dettaglio, fra i
    # dati del corso ("Prova: lezione di prova venerdi 25 settembre"). Quella e'
    # informazione - via l'etichetta, non la riga.

    righe_det = []
    # Se c'e' una descrizione lunga vince quella, e non dipende piu' da un flag:
    # il testo migliore e' il testo migliore, e chi ce l'ha ce l'ha.
    testo = c['descr_premium'] or c['descr']
    if testo:
        righe_det.append(f'<p class="event-desc">{G.esc(testo)}</p>')
    if od:
        quando = od['quando'] + (f", ore {od['ora']}" if od['ora'] else '')
        # "SCOPRI L'OPEN DAY" e non "vedi la locandina" (26/08/2026, Giovanni:
        # "al momento riporta sempre a una stessa locandina, invece delle
        # singole"). Non era una lettura sbagliata: un open day serve PIU' corsi
        # - la PGS ne fa uno per cinque squadre - quindi sei corsi puntano allo
        # stesso evento, ed e' il legame giusto. Era l'etichetta a promettere
        # un'altra cosa: uno leggeva "la locandina" e si aspettava quella del
        # SUO corso, che sta gia' qui sotto in fondo al dettaglio.
        vedi = "vedi sul sito →" if od['url'].startswith('http') else "scopri l'open day →"
        testa = f'{G.esc(quando)} — ' if quando else ''
        righe_det.append(
            f'<p class="co-openday"><strong>Open day:</strong> {testa}'
            + _a_openday(od, vedi) + '</p>')
    dove = c['sede'] or c['citta']
    if dove:
        righe_det.append(f'<p class="ev-where">{G.PIN_SVG} {G.esc(dove)}</p>')

    dati = []
    # L'ORGANIZZATORE E' IL PRIMO DATO DEL DETTAGLIO, e non sta piu' in riga.
    # Nell'elenco un genitore sceglie il corso, non la societa'; la societa' e'
    # il passo dopo, e il link porta alla sua scheda in fondo alla pagina.
    # `pagine` sono gli slug delle realta' che hanno una pagina dedicata: se
    # c'e', il link ci va, se no resta l'ancora della scheda in fondo. Non e'
    # un'alternativa fra due indirizzi buoni — l'ancora esiste sempre e i link
    # gia' girati continuano a funzionare — e' che quando c'e' una pagina vera
    # mandare a un riassunto e' un passo in piu' per niente.
    # `qui_org` e' la realta' della pagina su cui siamo: sulla propria pagina la
    # riga non si stampa affatto, perche' e' l'intestazione che si sta leggendo.
    if c['org'] and G.slugify(c['org']) != qui_org:
        href = (url_realta(c['org']) if G.slugify(c['org']) in pagine
                else f"#{_ancora(c['org'])}")
        dati.append(('Organizzatore',
                     f'<a href="{href}">{G.esc(c["org"])}</a>'))
    if c['periodo']:
        dati.append(('Periodo', G.esc(c['periodo'])))
    # I giorni scendono qui dalla riga: servono a chi ha gia' scelto.
    if c['giorni']:
        dati.append(('Giorni', G.esc(c['giorni'])))
    # LA PROVA E' UNA CARATTERISTICA DEL CORSO, non un annuncio a se'. Fino al
    # 21/08/2026 stava in un paragrafo suo, sopra i dati e subito sotto la riga
    # dell'open day — e le due cose si accavallavano: l'open day porta le sue
    # date dalla tab Eventi, la colonna Prova ne porta altre scritte a mano
    # nella stessa cella ("Gratuita · open day 10, 17 e 24 settembre"), e a
    # schermo si leggevano due calendari diversi per la stessa cosa. Giovanni
    # l'ha chiamato "un po' di casino con le date", ed e' esatto.
    #
    # La divisione e' questa, e va tenuta: l'OPEN DAY e' un evento, ha una data
    # sola, sta nella tab Eventi e da li' prende la sua locandina; la PROVA e'
    # un attributo — si puo' provare o no — e sta qui in mezzo agli altri, sotto
    # i giorni. Nel foglio la colonna Prova non dovrebbe portare date: se ne
    # porta, sono date che nessuno viene ad aggiornare.
    if c['prova']:
        dati.append(('Prova', G.esc(c['prova'])))
    if c['prezzo']:
        dati.append(('Quota', G.esc(c['prezzo'])))
    # COME CI SI ISCRIVE, dal 19/09/2026. Sta fra la quota e i contatti perche'
    # e' l'ordine delle domande di chi ha appena deciso: quanto costa, cosa devo
    # fare, chi chiamo. Vedi iscrizioni_html() per il perche' la colonna fino a
    # ieri non si stampava da nessuna parte.
    if c['iscrizioni']:
        dati.append(('Iscrizioni', iscrizioni_html(c['iscrizioni'], c['contatto'])))
    # NIENTE "Iscrizioni aperte/chiuse", tolto il 21/08/2026 su richiesta di
    # Giovanni. E' un dato che scade in silenzio e che nessuno viene ad
    # aggiornare: alla pallavolo si entra quasi sempre, a un corso di teatro
    # quasi mai, e la risposta vera ce l'ha la societa' — che qui sotto ha il
    # suo numero. Una riga che dice "Aperte" a gennaio e' peggio di nessuna riga.
    if c['contatto']:
        # contatti_html() e non esc(): il numero diventa <a href="tel:">, che su
        # un telefono e' la differenza fra leggere un numero e chiamare. Non e'
        # solo comodita' — un numero stampato come testo NON PRODUCE UN CLIC, e
        # quindi non esiste in GA4: il telefono era l'unica tappa del percorso
        # che si voleva restituire alle realta' e che non si poteva misurare.
        # Il testo intorno resta come l'ha scritto chi compila il foglio.
        dati.append(('Contatti', G.contatti_html(c['contatto'])))
    # Il contatto e' UNO, quello della realta'. I referenti restano nomi: sulla
    # locandina di partenza erano cinque cellulari di volontarie e, a confronto
    # con quella dell'anno prima, erano cambiati quasi tutti. Ripubblicarli qui
    # vorrebbe dire mandare le famiglie a telefonare a chi non segue piu' quel
    # gruppo — e un numero personale dentro un archivio consultabile non e' la
    # stessa cosa dello stesso numero stampato su un manifesto.
    if c['referenti']:
        dati.append(('Referenti', G.esc(c['referenti'])))
    if dati:
        righe_det.append('<dl class="co-dati">' + ''.join(
            f'<dt>{k}</dt><dd>{v}</dd>' for k, v in dati) + '</dl>')
    # LE AZIONI SONO PILLOLE, COME NELL'AGENDA E NEI CENTRI (09/09/2026).
    #
    # Fino a qui i corsi erano l'unica delle tre liste a riga che NON usava
    # <div class="event-actions"> con le .event-act: l'agenda e i centri lo
    # fanno tutti e due, i corsi avevano un <p> col link e la locandina
    # incollata sotto a tutta larghezza. Il CSS non e' nuovo — arriva dal
    # <style> che _guscio() copia da eventi.html — quindi qui non si ricopia
    # niente: una seconda definizione dello stesso componente divergerebbe
    # alla prima modifica, come gia' scritto per .info-strip.
    #
    # Cosa cambia, misurato a 412px su tutte e 32 le righe aperte: il dettaglio
    # passa da 624px di mediana a ~304, perche' la locandina in linea ne
    # occupava 320 — il 51%, fino a 570px su un volantino verticale. Cioe' piu'
    # di meta' di quello che si vedeva aprendo un corso era il volantino, che e'
    # esattamente la cosa che il 26/08 Giovanni aveva messo per ultima ("prima
    # diamo le info che abbiamo estrapolato, e' quello il valore che stiamo
    # dando"). Quella decisione qui non si ribalta, si porta fino in fondo: il
    # volantino smette di essere contenuto e diventa un'azione.
    #
    # Due difetti si chiudono per strada, e nessuno dei due si vedeva
    # nell'HTML:
    #  - l'<img> non aveva width/height e il CSS diceva height:auto, quindi la
    #    scatola valeva 0px finche' l'immagine non arrivava e poi saltava a
    #    320-570px DENTRO una riga che uno sta leggendo. Con la pillola il
    #    salto non esiste, perche' non c'e' piu' niente da riservare.
    #  - aprire una riga scaricava l'ORIGINALE dal bucket (non la miniatura:
    #    una locandina si guarda). Adesso si scarica solo se uno la chiede, e
    #    il bucket ha 5 GB al mese.
    #
    # La lightbox continua a funzionare senza toccare locandina.js: quel file
    # riconosce gia' `a.event-act` con un href che finisce per estensione di
    # immagine, che e' esattamente cio' che diventa questa pillola. E resta un
    # <a href> vero, quindi senza JS, col tasto centrale o con "apri in una
    # scheda nuova" il volantino si vede lo stesso.
    #
    # "Scopri il corso" tiene rel="sponsored": la presenza nella guida e' una
    # sola ed e' pagata (21/08/2026), e un link commerciale che passa PageRank
    # e' uno schema di link — si paga con un'azione manuale sul DOMINIO, cioe'
    # su eventi.html, che regge il traffico. L'ordine e' quello dei centri: il
    # sito della realta' davanti, il volantino dopo.
    acts = []
    if c['sito']:
        acts.append(
            f'<a class="event-act" href="{G.esc(c["sito"])}" '
            f'rel="sponsored noopener" target="_blank">'
            f'{G.ACT_ARROW_SVG} Scopri {(voce or Voce()).il_corso()}</a>')
    if c['loc']:
        src = G.loc_path(c['loc'])
        if src:
            acts.append(
                f'<a class="event-act" href="{G.esc(src)}" target="_blank" '
                f'rel="noopener">{G.IMG_SVG} Locandina</a>')
    if acts:
        righe_det.append(
            '<div class="event-actions">' + ''.join(acts) + '</div>')
    if c['verificato']:
        # Un corso non scade da solo come un evento: senza questa riga una
        # scheda ferma da un anno e' identica a una aggiornata ieri.
        righe_det.append(
            f'<p class="co-verif">Dati verificati il {G.esc(c["verificato"])}</p>')

    # La fascia per i filtri: annate se ci sono, altrimenti l'eta' scritta sulla
    # locandina (vedi eta_min_max). Senza il ripiego, i corsi di una scuola di
    # musica restavano fuori dalla tendina eta' - che e' il rilievo numero uno
    # di Giovanni.
    fascia = eta_min_max(c)
    # `data-etada` dice DA DOVE viene la fascia, e non e' un dato per il
    # visitatore: serve alla prova (tests/corsi.js) per sapere quale invariante
    # controllare. Su "annate" la riga deve portare la fascia CALCOLATA ("6-7
    # anni"), su "testo" deve portare l'eta' come l'ha scritta la locandina
    # ("dai 4 anni"): sono due regole diverse, e senza questo attributo la prova
    # non puo' che confonderle.
    eta_attr = (f' data-etamin="{fascia[0]}" data-etamax="{fascia[1]}"'
                f' data-etada="{"annate" if eta_range(c) else "testo"}"'
                if fascia else '')
    cat = _cat_foglia(c)
    macro = _cat_macro(c)
    riga_cat = f'<span class="co-cat">{G.esc(cat)}</span>' if cat else ''
    # data-org-nome e data-codice esistono per il TRACCIAMENTO, ed e' l'unico
    # posto da cui daop-track.js li puo' sapere. Il nome per esteso non si
    # ricava dalla card (in riga non c'e', per la decisione del 21/08: qui si
    # sceglie un corso, non una societa') e ricostruirlo dallo slug darebbe
    # "pgs-roccavione" in un report che deve leggere una persona. Il codice e'
    # quello del foglio: e' l'identificativo che NON cambia se un domani il
    # corso si chiama "Volley U8" invece di "Volley Under 8 M/F" — lo slug
    # cambierebbe, e con lui si spezzerebbe la serie storica in GA4.
    cod_attr = f' data-codice="{G.esc(c["codice"])}"' if c.get('codice') else ''
    # UN COMUNE PER CARD, e per questo qui non c'e' nessun data-comuni.
    #
    # Il 07/09/2026, con le righe ancora fuse per comune, la card portava il
    # comune della sola CAPOFILA mentre nella tendina del filtro (che si compone
    # dalle righe del foglio) comparivano anche gli altri: sceglierli SVUOTAVA
    # la pagina — Bossolasco, Camerana, Carru', Ceva — cioe' il guasto che il
    # 26/08 aveva fatto nascere la prova sui filtri, con l'aggravante che il
    # corso a Ceva C'ERA ed era la riga fusa a nasconderlo. La toppa di allora
    # era un secondo attributo con tutte le sedi dentro; adesso che le righe
    # sono tornate separate non serve piu', perche' data-city dice la verita' da
    # solo. Ed e' anche quello che legge chi conta i comuni di una pagina
    # (genera_pdf.py).
    return f"""        <article class="event-card" id="{_id_corso(c)}" data-city="{G.slugify(c['citta'])}" data-prov="{(c['prov'] or '').lower()}" data-cat="{G.slugify(macro)}" data-disc="{G.slugify(cat)}" data-org="{G.slugify(c['org'] or 'altre-realta')}" data-org-nome="{G.esc(c['org'] or 'Altre realtà')}"{cod_attr} data-openday="{'1' if od else '0'}"{eta_attr} style="--cat-color:{color};--cat-tint:{tint};--cat-ink:{ink}">
          <h3 class="ev-h"><button class="ev-row" type="button" aria-expanded="false" aria-controls="{det_id}">
            {_francobollo(c)}
            <span class="ev-main">
              {riga_cat}
              <span class="ev-name">{G.esc(G.trunc(c['nome'], 110))}</span>
              <span class="ev-line">{" · ".join(bits)}</span>
              <span class="ev-tags">{"".join(tags)}</span>
            </span>
            {G.CHEV_SVG}
          </button></h3>
          <div class="ev-det" id="{det_id}" hidden>
            {chr(10) + "            ".join(righe_det)}
          </div>
        </article>"""


# Icone di categoria, disegnate qui per esteso e non prese dallo sprite:
# `corsi.html` e le pagine realta' non hanno `assets/icons.svg.html` inline (ce
# l'hanno l'agenda e la home), quindi un <use href="#i-..."> punterebbe a un id
# che in quelle pagine non esiste. E' la stessa ragione per cui genera_centri.py
# si scrive il suo SUN_SVG. Il set e' quello dello sprite — Lucide a linea — e
# la vestizione arriva da .icon in daop-system.css (fill:none,
# stroke:currentColor) piu' la regola .ev-thumb.is-ph .icon del guscio, che gli
# da' 24px e stroke 1.6.
#
# QUI C'ERANO LE EMOJI, e sono uscite il 28/08/2026 per la stessa ragione per
# cui erano uscite dall'agenda mesi prima (vedi ICONS in genera_eventi.py): "si
# vedevano diverse su ogni sistema operativo ed erano il segnale piu' evidente
# di sito fatto in casa". I corsi sono nati dopo quel passaggio e non l'avevano
# mai fatto, quindi erano rimasti l'unica superficie del sito col francobollo a
# emoji. La bandiera di "Lingue" non era nemmeno una bandiera: Chrome su
# Windows non compone i regional indicator e stampava "GB" — e una bandiera
# britannica per una famiglia che comprende anche francese e spagnolo diceva
# comunque la cosa sbagliata.
ICONE_CAT = {
    # Movimento e' il nome nuovo (28/08/2026), Sport quello vecchio: il foglio
    # puo' portare ancora righe scritte prima del rename.
    'movimento': '<circle cx="18.5" cy="17.5" r="3.5"/><circle cx="5.5" cy="17.5" r="3.5"/>'
                 '<circle cx="15" cy="5" r="1"/><path d="M12 17.5V14l-3-3 4-3 2 3h2"/>',
    'musica': '<path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/>'
              '<circle cx="18" cy="16" r="3"/>',
    'danza': '<circle cx="12" cy="5" r="1"/><path d="m9 20 3-6 3 6"/>'
             '<path d="m6 8 6 2 6-2"/><path d="M12 10v4"/>',
    'teatro': '<path d="M10 11h.01"/><path d="M14 6h.01"/><path d="M18 6h.01"/>'
              '<path d="M6.5 13.1h.01"/><path d="M22 5c0 9-4 12-6 12s-6-3-6-12c0-2 2-3 6-3s6 1 6 3"/>'
              '<path d="M17.4 9.9c-.8.8-2 .8-2.8 0"/>'
              '<path d="M10.1 7.1C9 7.2 7.7 7.7 6 8.6c-3.5 2-4.7 3.9-3.7 5.6 4.5 7.8 9.5 8.4 11.2 7.4.9-.5 1.9-2.1 1.9-4.7"/>'
              '<path d="M9.1 16.5c.3-1.1 1.4-1.7 2.4-1.4"/>',
    'lingue': '<circle cx="12" cy="12" r="10"/>'
              '<path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20"/><path d="M2 12h20"/>',
    'arte': '<circle cx="13.5" cy="6.5" r=".6" fill="currentColor" stroke="none"/>'
            '<circle cx="17.5" cy="10.5" r=".6" fill="currentColor" stroke="none"/>'
            '<circle cx="8.5" cy="7.5" r=".6" fill="currentColor" stroke="none"/>'
            '<circle cx="6.5" cy="12.5" r=".6" fill="currentColor" stroke="none"/>'
            '<path d="M12 2C6.5 2 2 6.5 2 12s4.5 10 10 10c.926 0 1.648-.746 1.648-1.688 '
            '0-.437-.18-.835-.437-1.125-.29-.289-.438-.652-.438-1.125a1.64 1.64 0 0 1 '
            '1.668-1.668h1.996c3.051 0 5.555-2.503 5.555-5.554C21.965 6.012 17.461 2 12 2z"/>',
    'studio': '<path d="M12 7v14"/><path d="M3 18a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h5a4 4 0 0 1 '
              '4 4 4 4 0 0 1 4-4h5a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1h-6a3 3 0 0 0-3 3 3 3 0 0 '
              '0-3-3z"/>',
    'natura': '<path d="M7 20h10"/><path d="M10 20c5.5-2.5.8-6.4 3-10"/>'
              '<path d="M9.5 9.4c1.1.8 1.8 2.2 2.3 3.7-2 .4-3.5.4-4.8-.3-1.2-.6-2.3-1.9-3-4.2 '
              '2.8-.5 4.4 0 5.5.8z"/>'
              '<path d="M14.1 6a7 7 0 0 0-1.1 4c1.9-.1 3.3-.6 4.3-1.4 1-1 1.6-2.3 1.7-4.6-2.7.1-4 1-4.9 2z"/>',
    'benessere': '<path d="M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 '
                 '2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7z"/>',
}
ICONE_CAT['sport'] = ICONE_CAT['movimento']
# Il ripiego: una scuola. Vale per "Altro", per una famiglia nuova che il foglio
# introduce prima che questa mappa la conosca, e per la riga che la categoria
# non ce l'ha proprio. Non e' un buco da riempire in fretta — la disciplina
# precisa sta scritta in chiaro nell'occhiello due millimetri a destra.
ICONA_ALTRO = ('<path d="M14 22v-4a2 2 0 1 0-4 0v4"/>'
               '<path d="m18 10 3.447 1.724a1 1 0 0 1 .553.894V20a2 2 0 0 1-2 2H4a2 2 0 0 '
               '1-2-2v-7.382a1 1 0 0 1 .553-.894L6 10"/><path d="M18 5v17"/>'
               '<path d="m4 6 7.106-3.553a2 2 0 0 1 1.788 0L20 6"/><path d="M6 5v17"/>'
               '<circle cx="12" cy="9" r="2"/>')


CARTELLA_ICONE = os.path.join(ROOT, 'assets', 'icone')

# Le due specie di francobollo, e non sono la stessa cosa vestita diversa.
#
# Un DISEGNO A LINEA (.svg) e' una .icon: 24px in mezzo al quadrato da 60,
# colorato dalla pagina. Un'ILLUSTRAZIONE (.webp) invece il quadrato lo
# RIEMPIE, e il colore ce l'ha suo.
#
# L'illustrazione e' arrivata dopo (08/09/2026) e la ragione e' che l'icona a
# linea era la cosa fuori posto: nella stessa posizione, sull'agenda, 155
# righe su 156 portano la miniatura della locandina, cioe' un quadrato PIENO.
# Un simbolino dentro un quadratino colorato assomigliava al resto del sito
# meno di quanto ci assomigli un disegno.
#
# Le due strade restano tutte e due, perche' rispondono a due domande
# diverse: un'illustrazione la disegna qualcuno e costa, un disegno a linea si
# prende dal set che il sito ha gia'. Dove l'illustrazione non c'e', il
# gradino dopo e' l'icona, e sotto c'e' il disegno scritto qui nel codice.
ESTENSIONI_RASTER = ('.webp', '.png', '.jpg', '.jpeg')

# IL DIZIONARIO CHIUSO DELLE DISCIPLINE (07/09/2026).
#
# Perche' esiste. L'icona era una per FAMIGLIA, e su "Movimento" - che tiene
# dentro atletica, pallavolo, nuoto, calcio e psicomotricita' - qualunque
# disegno dice una cosa precisa e sbagliata per tutte le altre: infatti c'era
# una BICICLETTA, e sui 22 corsi dell'ASD Atletica Mondovi' usciva il
# francobollo del ciclismo.
#
# Perche' NON si legge la disciplina dal foglio cosi' com'e'. Il secondo livello
# della categoria lo scrive il modello in libertà e cambia a ogni rilettura:
# misurato il 07/09 sulle 41 righe vere, la sola famiglia Musica dava OTTO
# diciture - "Educazione musicale", "Musica gioco", "Musica pop", "Musica
# dolce", "Musica per bambini", "Coro", "Orchestra", "Strumento musicale". Un
# francobollo appeso a quelle parole balla fra due riletture della stessa
# locandina, ed e' la ragione per cui il 26/08 la strada era stata chiusa.
#
# Quindi le parole le decidiamo NOI: la chiave e' la parola da cercare dentro il
# secondo livello, il valore e' il nome del file in assets/icone/. I sinonimi
# puntano allo stesso file (come fa gia' il vocabolario dei luoghi: "roller" ->
# pattinaggio, "mtb" -> ciclismo). Se il modello scrive una dicitura che qui non
# c'e', non esce un'icona sbagliata: si ripiega sulla famiglia.
#
# I termini vengono da [F] DISCIPLINE SPORTIVE e [E] TEMI del vocabolario dei
# luoghi (mappaDAOP/mobile/_TAG_DIZIONARIO.md, 11/08/2026), allungati con quello
# che i corsi hanno davvero e che li' non c'era - a partire dall'atletica, che
# oggi e' 22 righe su 41. Restano gli stessi termini a posta: due database che
# parlano la stessa lingua si confrontano, due che ne parlano due no.
#
# AGGIUNGERE UNA DISCIPLINA = una riga qui e un file la'. Una riga senza il suo
# file non costa niente e non rompe niente: si ripiega sulla famiglia finche'
# l'icona non arriva.
DISCIPLINE_ICONA = {
    # [F] del vocabolario luoghi
    'nuoto': 'nuoto', 'acquaticit': 'nuoto',
    'calcio': 'calcio',
    'basket': 'basket', 'pallacanestro': 'basket', 'minibasket': 'basket',
    'pallavolo': 'pallavolo', 'volley': 'pallavolo',
    'tennis': 'tennis',
    'judo': 'judo', 'karate': 'judo', 'arti marziali': 'judo',
    'equitazione': 'equitazione',
    'arrampicata': 'arrampicata',
    'pattinaggio': 'pattinaggio', 'roller': 'pattinaggio',
    'ciclismo': 'ciclismo', 'mtb': 'ciclismo',
    # quello che i corsi hanno e il vocabolario dei luoghi non aveva
    'atletica': 'atletica', 'corsa': 'atletica',
    'ginnastica': 'ginnastica',
    'psicomotricit': 'psicomotricita',
    'yoga': 'yoga',
    'triathlon': 'triathlon',
    # [E] TEMI: qui servono solo dove distinguono DENTRO una famiglia
    'coro': 'coro', 'canto': 'coro',
    'orchestra': 'orchestra',
    'strumento': 'strumento', 'pianoforte': 'strumento',
    'chitarra': 'strumento', 'violino': 'strumento',
    'inglese': 'inglese',
}

# Le icone lette dalla cartella, per nome. Un None ricordato vale come "quel
# file non c'e'": senza, ogni riga di ogni pagina ritenterebbe di aprirlo.
_ICONE_FILE = {}
_ICONE_RASTER = {}


def _icona_raster(nome):
    """L'indirizzo dell'illustrazione assets/icone/<nome>.<est>, o '' se non
    c'e'.

    NON si tocca il file e non si guarda dentro: quello che entra in pagina e'
    un <img>, e la misura la detta il CSS (.ev-thumb.is-ph .ev-ico). Il peso e
    le proporzioni le mette a posto scripts/genera_icone.py, che gira prima -
    stessa divisione del lavoro fra genera_miniature.py e loc_path().

    L'ORDINE DELLE ESTENSIONI NON E' ALFABETICO: .webp per primo perche' e'
    quello che genera_icone.py produce, quindi il PNG originale eventualmente
    rimasto in cartella non scavalca la versione buona. Un raster che arriva
    prima della conversione entra comunque in pagina, pesante: e' la regola di
    loc_path(), meglio una locandina grossa che un buco.
    """
    if nome in _ICONE_RASTER:
        return _ICONE_RASTER[nome]
    _ICONE_RASTER[nome] = ''
    for est in ESTENSIONI_RASTER:
        if os.path.exists(os.path.join(CARTELLA_ICONE, f'{nome}{est}')):
            _ICONE_RASTER[nome] = f'/assets/icone/{nome}{est}'
            break
    return _ICONE_RASTER[nome]


def _icona_dal_file(nome):
    """Il disegno di assets/icone/<nome>.svg pronto da incollare, o None.

    Prende SOLO il contenuto dentro <svg>...</svg> e lo rimonta in un tag
    nostro: cosi' larghezza, altezza e colore restano quelli del sistema (vedi
    .icon in daop-system.css) qualunque cosa dichiari il file.

    IL COLORE NON PUO' ARRIVARE DAL FILE. L'icona prende il colore della
    famiglia dalla pagina (`stroke: currentColor`), quindi un nero scritto
    dentro il disegno lo inchioderebbe a nero su tutte le categorie: i colori
    dichiarati si riscrivono in `currentColor`.

    E UN DISEGNO PIENO NON DEVE SPARIRE. Il CSS del sistema e' fatto per le
    icone a LINEA (`fill: none; stroke: currentColor`): un'icona disegnata a
    campiture - come la esporta di solito un programma di grafica - finirebbe
    invisibile, perche' il suo riempimento viene spento e un contorno non ce
    l'ha. Se non si vede dichiarato nessun tratto, allora e' piena, e si aggiunge
    la classe che rovescia la regola (.icon.is-piena). Meglio accorgersene qui
    che guardare una pagina di quadratini vuoti.

    Non solleva mai: un file illeggibile o senza <svg> dentro vale "non c'e'", e
    chi chiama ripiega."""
    if nome in _ICONE_FILE:
        return _ICONE_FILE[nome]
    _ICONE_FILE[nome] = None
    percorso = os.path.join(CARTELLA_ICONE, f'{nome}.svg')
    if not os.path.exists(percorso):
        return None
    try:
        with open(percorso, encoding='utf-8') as fh:
            testo = fh.read()
    except OSError as e:
        print(f"[genera_corsi] icona {nome}.svg illeggibile ({e}): uso quella di prima")
        return None

    apertura = re.search(r'<svg\b([^>]*)>', testo, re.I)
    if not apertura or '</svg>' not in testo:
        print(f"[genera_corsi] icona {nome}.svg: non ci trovo un <svg> dentro, "
              f"uso quella di prima")
        return None
    radice = apertura.group(1)
    dentro = testo[apertura.end():testo.rindex('</svg>')]

    # Quello che in una pagina non ci va: uno script, uno stile che sfugge
    # dall'icona, un'immagine incorporata (che il colore non lo prende e pesa).
    for cattivo in ('script', 'style', 'foreignObject', 'image', 'use'):
        if re.search(rf'<{cattivo}\b', dentro, re.I):
            dentro = re.sub(rf'<{cattivo}\b.*?</{cattivo}>', '', dentro,
                            flags=re.I | re.S)
            dentro = re.sub(rf'<{cattivo}\b[^>]*/?>', '', dentro, flags=re.I)
            print(f"[genera_corsi] icona {nome}.svg: tolto <{cattivo}> dal disegno")
    dentro = re.sub(r'\son[a-z]+\s*=\s*"[^"]*"', '', dentro, flags=re.I)

    # Il tratto lo si cerca nella radice E dentro: Lucide e i suoi lo mettono
    # sul tag <svg>, i programmi di grafica sui singoli tracciati.
    def ha_tratto(s):
        m = re.search(r'stroke\s*=\s*"([^"]*)"', s, re.I)
        return bool(re.search(r'stroke-width\s*=', s, re.I)) or \
            bool(m and m.group(1).strip().lower() not in ('none', ''))
    piena = not (ha_tratto(radice) or ha_tratto(dentro))

    def colore(m):
        attr, val = m.group(1), m.group(2).strip().lower()
        if val in ('none', 'currentcolor', 'transparent', ''):
            return m.group(0)
        return f'{attr}="currentColor"'
    dentro = re.sub(r'\b(fill|stroke)\s*=\s*"([^"]*)"', colore, dentro, flags=re.I)

    vb = re.search(r'viewBox\s*=\s*"([^"]*)"', radice, re.I)
    _ICONE_FILE[nome] = (dentro.strip(),
                         (vb.group(1).strip() if vb else '0 0 24 24'),
                         piena)
    return _ICONE_FILE[nome]


def _nome_disciplina(c):
    """Il nome del file per la DISCIPLINA di questo corso, o '' se non la
    riconosciamo. Confronto per contenimento sulla parola, non per uguaglianza:
    "Atletica leggera", "Atletica Esordienti" e "atletica" sono la stessa cosa,
    e le prime due non le scriveremmo mai in un elenco chiuso."""
    # Senza accenti e minuscolo: "Psicomotricità" e "psicomotricita" sono la
    # stessa parola, e nel dizionario ci sta una volta sola.
    testo = unicodedata.normalize('NFKD', _cat_foglia(c)) \
        .encode('ascii', 'ignore').decode().lower()
    for parola, file in DISCIPLINE_ICONA.items():
        if parola in testo:
            return file
    return ''


def _icona(c):
    """L'icona del francobollo: la DISCIPLINA se la riconosciamo e il disegno
    c'e', altrimenti la sua FAMIGLIA.

    IL RIPIEGO E' A CATENA, e ogni gradino e' piu' generico del precedente:
      1. assets/icone/<disciplina>.webp - l'illustrazione, se la disciplina
         sta nel dizionario chiuso (DISCIPLINE_ICONA) e il file esiste;
      2. assets/icone/<disciplina>.svg - il disegno a linea;
      3. assets/icone/<famiglia>.webp, se qualcuno l'ha messo li';
      4. assets/icone/<famiglia>.svg;
      5. il disegno scritto qui dentro (ICONE_CAT), che e' come ha sempre
         funzionato;
      6. ICONA_ALTRO per una famiglia che non conosciamo ancora.
    Cosi' un'icona nuova si aggiunge mettendo un file in una cartella, e
    togliere quel file rimette le cose come stavano.

    Fino al 26/08/2026 la mappa leggeva `cat + nome`, cioe' il testo libero, e
    l'icona ballava fra due riletture della stessa locandina. La differenza di
    oggi non e' che ci fidiamo di quel testo: e' che ci CERCHIAMO DENTRO le
    parole di un elenco NOSTRO, e se non ne trova nessuna si sale di un
    gradino. La disciplina precisa resta scritta in chiaro nell'occhiello della
    riga, dove si legge invece di doverla indovinare da un pittogramma.
    """
    for nome in (_nome_disciplina(c), G.slugify(_cat_macro(c))):
        if not nome:
            continue
        # DENTRO UN GRADINO L'ILLUSTRAZIONE VINCE SUL DISEGNO, e fra i due
        # gradini vince sempre il piu' specifico: atletica.svg batte
        # movimento.webp, perche' la disciplina giusta conta piu' del formato.
        # Se per lo stesso nome ci sono tutti e due i file lo si dice nel log:
        # un .svg dimenticato accanto all'illustrazione non deve restare a
        # chiedersi per mesi perche' non si vede.
        raster = _icona_raster(nome)
        if raster:
            if _icona_dal_file(nome):
                print(f"[genera_corsi] icona {nome}: c'e' sia l'illustrazione "
                      f"sia il disegno a linea, uso l'illustrazione")
            return (f'<img class="ev-ico" src="{G.esc(raster)}" alt="" '
                    f'loading="lazy" decoding="async" width="60" height="60">')
        pronta = _icona_dal_file(nome)
        if pronta:
            dentro, vb, piena = pronta
            classe = 'icon is-piena' if piena else 'icon'
            return (f'<svg class="{classe}" viewBox="{vb}" '
                    f'aria-hidden="true">{dentro}</svg>')
    dentro = ICONE_CAT.get(G.slugify(_cat_macro(c)), ICONA_ALTRO)
    # viewBox obbligatorio: senza, sotto i 24px l'icona viene tagliata.
    return f'<svg class="icon" viewBox="0 0 24 24" aria-hidden="true">{dentro}</svg>'


def _fasce_coperte(corsi):
    """Le fasce d'eta' che l'elenco tocca davvero, nell'ordine di FASCE_ETA.

    Il confronto e' per SOVRAPPOSIZIONE, come nel filtro: un corso 6-11 conta
    sia in "6-8" sia in "9-11", perche' un bambino di 7 anni e uno di 10 ci
    stanno tutti e due.

    Serve a due cose: decidere se la tendina eta' vale la pena (ne servono
    almeno due, se no non divide) e decidere QUALI voci stamparci dentro. La
    seconda non e' un dettaglio: una voce che non puo' che dare zero risultati
    e' un comando che non fa niente, cioe' la stessa cosa di una tendina con
    una voce sola, e chi la sceglie si trova la pagina vuota e pensa che sia
    rotta."""
    tocche = []
    for chiave, _ in FASCE_ETA:
        lo, hi = (int(x) for x in chiave.split('-'))
        if any(r and r[0] <= hi and r[1] >= lo for r in (eta_min_max(c) for c in corsi)):
            tocche.append(chiave)
    return tocche


def toolbar(corsi):
    """Un comando si stampa quando DIVIDE, non quando l'elenco e' lungo.

    Fino al 20/08/2026 c'era una soglia di conteggio: sotto MIN_FILTRI la barra
    non usciva, perche' con pochi elementi si scorre prima l'elenco che una
    tendina. La soglia e' caduta per decisione di Patrick, e il criterio che
    resta e' migliore perche' guarda i dati invece di contarli: una tendina con
    una voce sola non si stampa, e nemmeno una che non toglierebbe niente.

    Sui 5 corsi di oggi il conto lo fa da solo: disciplina e comune spariscono
    (una societa' sola, un paese solo), "solo con prova" sparisce (ce l'hanno
    tutti), resta l'eta' — che divide davvero, perche' vanno dai 6 ai 14 anni.
    Disciplina e comune ricompaiono da se' quando entra la seconda realta'.

    Se nessun campo si qualifica non esce nemmeno la casella di ricerca: una
    barra con dentro solo un campo di testo, sopra cinque righe, e' arredamento."""
    campi = []
    # LA TENDINA E' SULLA MACRO CATEGORIA, non sulla disciplina (26/08/2026,
    # vedi _cat_macro): una scuola di musica sola produceva sei voci, e quelle
    # voci cambiano a ogni rilettura della stessa locandina. "Musica" no.
    cats = {G.slugify(_cat_macro(c)): _cat_macro(c) for c in corsi if _cat_macro(c)}
    if len(cats) > 1:
        opts = "".join(f'<option value="{k}">{G.esc(v)}</option>'
                       for k, v in sorted(cats.items(), key=lambda kv: kv[1].lower()))
        campi.append('<select class="ev-select" data-campo="cat" aria-label="Filtra per tipo di attività">'
                     f'<option value="all">Attività</option>{opts}</select>')
    citta = {G.slugify(c['citta']): c['citta'] for c in corsi if c['citta']}
    if len(citta) > 1:
        opts = "".join(f'<option value="{k}">{G.esc(v)}</option>'
                       for k, v in sorted(citta.items(), key=lambda kv: kv[1].lower()))
        campi.append('<select class="ev-select" data-campo="citta" aria-label="Filtra per comune">'
                     f'<option value="all">Comune</option>{opts}</select>')
    # L'eta' entra se DIVIDE: servono almeno due fasce toccate. Prima si
    # guardava quante righe dichiarassero un'eta' e si chiedeva MIN_FILTRI, che
    # e' un'altra domanda — dodici corsi tutti 6-8 anni avrebbero acceso una
    # tendina inutile, e cinque corsi da 6 a 14 anni la tenevano spenta.
    coperte = _fasce_coperte(corsi)
    if len(coperte) > 1:
        opts = "".join(f'<option value="{v}">{t}</option>'
                       for v, t in FASCE_ETA if v in coperte)
        campi.append('<select class="ev-select" data-campo="eta" aria-label="Filtra per età del bambino">'
                     f'<option value="all">Età</option>{opts}</select>')
    # "SOLO CON OPEN DAY" al posto di "solo con prova" (26/08/2026, Giovanni:
    # "di conseguenza 'solo con prova' non so se lo lascerei come filtro,
    # piuttosto filtro open day"). La ragione e' la stessa che ha tolto il
    # cartellino: provare si puo' quasi sempre, quindi quel filtro non divide
    # niente. L'open day invece e' una data, cioe' l'unica cosa di questa pagina
    # per cui uno si muove entro una scadenza - ed e' anche la domanda vera di
    # settembre: "dove posso andare a vedere prima di decidere?".
    # La regola resta quella di sempre: si stampa solo se divide.
    con_od = sum(1 for c in corsi if openday(c))
    if 0 < con_od < len(corsi):
        campi.append('<label class="ev-chk"><input type="checkbox" data-campo="openday"> '
                     'Solo con open day</label>')
    if not campi:
        return ''
    # IL SEGNAPOSTO STA IN 179px, e non e' il CSS a deciderlo. Questa barra ha
    # tre tendine piu' la casella che prendono 586px degli 860 del contenitore,
    # e alla ricerca resta il fondo: 179px sul desktop, 220px a 760 e a 320px.
    # "Cerca un corso, una societa', un paese…" ne chiedeva 263 - usciva
    # tagliato a meta' parola su tre larghezze su cinque, ed era anche l'unico
    # testo di questa pagina con l'apostrofo al posto dell'accento.
    #
    # Nemmeno "Cerca un corso, un paese…" va bene, anche se i suoi 177px ci
    # STANNO: la larghezza delle tendine la decide il DATO - Chrome le
    # dimensiona sull'opzione piu' lunga, e "Borgo San Dalmazzo" da solo ne
    # prende 179 - quindi un comune piu' lungo domani se li riprende e 2px di
    # margine tornano rossi in silenzio. Serve un margine vero, non un pareggio.
    #
    # Delle tre parole si tiene "societa'" e non "paese" perche' il comune ha
    # la sua tendina due centimetri a destra, e la societa' no: digitarla e'
    # l'unica strada che c'e' (l'indice della ricerca e' il textContent della
    # card, che dentro ha "Organizzatore"). Gli articoli cadono per stare nello
    # spazio; l'aria-label resta la frase intera, quindi chi legge con lo
    # screen reader non perde niente.
    #
    # Allargare il campo invece di accorciare la frase vorrebbe dire mandare a
    # capo un controllo, e questa barra e' appiccicosa: si pagherebbe su ogni
    # schermata dello scorrimento, non una volta.
    #
    # E QUANTO E' ALTA, misurato l'11/09/2026 a cinque larghezze - perche' la
    # domanda "si puo' accorciare" torna ogni volta che qualcuno guarda questa
    # pagina sul telefono, e la risposta e' un conto, non un'opinione.
    #
    #   larghezze naturali a 412px (font del telefono, controlli fuori dal flex)
    #     ricerca 229 · Attivita' 112 · Comune 166 · Eta' 104 · casella 171
    #     = 782px piu' i quattro spazi = 810, su righe da 372
    #
    # 810 su 372 fa tre righe, e non c'e' CSS che le faccia diventare due: due
    # righe sono 744px di capienza. La barra sta a 160px a 360-600px, 207 a
    # 320 (li' la quarta riga nasce perche' Attivita'+Comune fanno 285 contro
    # 280 disponibili) e 68 da 900 in su. Per confronto l'agenda, con gli
    # stessi stili, sta a 156: non e' una pagina messa peggio delle altre, ha
    # un controllo in piu' e un'opzione piu' lunga dentro.
    #
    # Le uniche leve vere sono quindi due, e nessuna delle due e' CSS: un
    # controllo in meno (ma tutti e quattro dividono - l'open day toglie 48
    # righe su 55) oppure un'opzione piu' corta, e l'opzione piu' lunga e' il
    # nome di un comune. Accorciare per pareggiare i 372px e' la trappola gia'
    # descritta qui sopra: il comune piu' lungo di domani rimette tutto a capo
    # in silenzio. Quello che invece SI e' fatto e' smettere di far pagare
    # quell'altezza alle ancore - vedi scroll-margin-top in fondo al CSS.
    return f"""    <div class="ev-toolbar" id="co-toolbar">
      <div class="ev-search">
        <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>
        <input type="search" id="co-q" placeholder="Cerca corso o società…" aria-label="Cerca fra i corsi" autocomplete="off">
      </div>
{chr(10).join("      " + c for c in campi)}
    </div>
    <div class="ev-viewbar"><p class="events-count" id="co-count" role="status" aria-live="polite"></p></div>
"""


# La fascia illustrata di corsi.html e la sua anteprima (24/09/2026).
OG_CORSI = f"{G.SITE_URL}/assets/images/stagioni/corsi-og.jpg"

CSS = """
/* La fascia illustrata (24/09/2026): .hero-fascia arriva dal <style> di
   eventi.html (testo al centro; sotto i 900px il disegno scende sotto il testo
   e il blu sfuma nel cielo, con corsi-m). Su computer il disegno ha GIA' la
   penombra al centro, dove sta il testo: il velo radiale di eventi qui non si
   mette - era un alone in piu' (Patrick). Resta un'ombra sotto le lettere. */
@media(min-width:901px){
  .co-hero.hero-fascia::before{background:var(--fascia) center/cover no-repeat}
  /* L'altezza la da' il <style> di eventi.html, uguale per tutte le fasce
     (535px). Il paragrafo resta a 520px: piu' largo finisce sopra i
     personaggi, che stanno ai lati. */
  .co-hero h1,.co-hero p,.co-hero .co-crumb,.co-hero .section-label{text-shadow:0 1px 3px rgba(0,0,0,.55),0 0 12px rgba(0,0,0,.35)}
}
.co-wrap{max-width:900px;margin:0 auto;padding:0 20px 48px}
/* Il breadcrumb sta dentro .page-hero, che ha lo sfondo scuro — e .page-hero
   veste h1, p, .section-label e a, cioe' nessuna delle due cose che ci sono qui
   dentro. Senza un colore suo il crumb ereditava quello del body: rgb(26,45,58)
   sopra un gradiente che parte da rgb(30,51,66), **contrasto 1,07:1**, cioe'
   invisibile. Peggio, `.co-crumb a{color:inherit}` ha la stessa specificita' di
   `.page-hero a{color:var(--gold)}` e arriva dopo: la regola che doveva salvare
   il link se lo riportava nel buio, lasciandogli solo la sottolineatura. Da qui
   sembrava un link blu slavato, ed era invece testo dello stesso colore dello
   sfondo.
   I valori non sono nuovi: sono quelli con cui .ev-hero risolve lo stesso
   inciampo sulle schede evento (.62 la traccia, .82 il link, opacity rimessa a
   1 perche' l'alfa ora sta nel colore). Restano scritti scoped su .page-hero,
   cosi' la regola base continua a valere se un domani il crumb finisce su
   fondo chiaro. */
.co-crumb{font-size:.85rem;opacity:.85;margin-bottom:10px}
.co-crumb a{color:inherit}
.page-hero .co-crumb{color:rgba(255,255,255,.62);opacity:1}
.page-hero .co-crumb a{color:rgba(255,255,255,.82)}
.co-intro{margin:26px 0 20px;font-size:1.02rem;line-height:1.6}
/* Il paragrafo coi numeri sta sopra quello su cos'e' un corso: senza, i due
   margini da 26+20 si sommano e sembrano due blocchi staccati. */
.co-intro.co-numeri{margin-bottom:0}
.co-numeri+.co-intro{margin-top:12px}
/* Le domande frequenti, in fondo: testo in pagina, stesso passo delle schede
   delle realta' che le precedono. Un <div> e non <section>, per la stessa
   ragione (section{padding:100px 24px} dal CSS di sistema). */
.co-faq{margin:40px 0 0}
.co-faq-t{font-size:1.3rem;margin:0 0 4px}
.co-faq-q{font-size:1.02rem;margin:18px 0 4px}
.co-faq-a{margin:0;font-size:.95rem;line-height:1.6}
/* La disciplina scritta in riga. Stessi valori di .com-cat nelle pagine comune:
   e' la stessa cosa e deve leggersi allo stesso modo. Il colore viene da
   --cat-ink, che la card imposta. */
.co-cat{display:block;font-size:.72rem;font-weight:700;letter-spacing:.05em;
  text-transform:uppercase;color:var(--cat-ink,#606d7a);opacity:.78;margin-bottom:2px}
/* .ev-pill.is-prova e .co-prova sono via col cartellino della prova
   (26/08/2026, vedi card): regole senza piu' nessuno che le porti. */
.ev-pill.is-openday{background:#2E7D46;color:#fff}
.co-openday{margin:8px 0 0;color:#2E7D46}
.co-openday a{color:#2E7D46;font-weight:700}
.co-dati{display:grid;grid-template-columns:auto 1fr;gap:4px 14px;margin:12px 0 0;font-size:.93rem}
.co-dati dt{opacity:.65}
.co-dati dd{margin:0;font-weight:600}
.co-dati dd a{color:#2c5d8f}
.co-verif{margin:10px 0 0;font-size:.8rem;opacity:.6}
.co-nota{margin:26px 0 0;padding:14px 16px;border-radius:12px;background:var(--surface,#f5f3f0);font-size:.95rem}
.event-card.is-hidden{display:none}
.co-actions{display:flex;flex-wrap:wrap;gap:10px;margin-top:28px}
/* ── le schede delle realta', in fondo ──────────────────────────────────
   Sono <div> e non <section>: section{padding:100px 24px} arriva dal CSS di
   sistema, e una scheda nascosta dai filtri lascerebbe 200px di niente. */
.co-realta-wrap{margin:40px 0 0}
.co-realta-t{font-size:1.3rem;margin:0 0 4px}
.co-realta-sub{margin:0 0 16px;font-size:.93rem;opacity:.72}
.co-realta{padding:16px 18px;margin:0 0 14px;border:1px solid rgba(0,0,0,.09);
  border-radius:14px;background:#fff}
.co-realta h3{font-size:1.1rem;margin:0 0 6px}
.co-realta-d{margin:0 0 4px;font-size:.95rem;line-height:1.55;opacity:.85}
.co-realta-corsi,.co-realta-ev{margin:12px 0 0;font-size:.93rem;line-height:1.7}
.co-realta-corsi a,.co-realta-ev a{color:#2c5d8f}
.co-realta-vai{margin:12px 0 0;font-size:.95rem}
.co-realta-vai a{font-weight:700;color:#2c5d8f;text-decoration:none}
.co-realta-vai a:hover{text-decoration:underline}
/* Il logo accanto al nome della societa', come un avatar. Tessera bianca con
   bordo leggero: sul bianco della scheda un logo col fondo bianco pieno non
   avrebbe contorno. */
.co-realta-testa{display:flex;align-items:center;gap:12px;margin:0 0 8px}
.co-realta-testa h3{margin:0}
.co-logo{flex:0 0 52px;width:52px;height:52px;box-sizing:border-box;padding:4px;
  object-fit:contain;background:#fff;border:1px solid rgba(0,0,0,.09);
  border-radius:12px}
/* L'avviso di sezione in preparazione. Stesso giallo della fascia di
   corsi-prova.html: e' la stessa cosa — una pagina che dichiara di non essere
   ancora quello che sembra. */
.co-avviso{background:#fdf3e0;border:1px solid #e6c98a;border-radius:10px;
  padding:14px 16px;margin:0 0 18px;font-size:.94rem;line-height:1.55;color:#6b4a10}
/* Le province (06/10/2026, lo split): sull'hub "Per provincia", sulle
   /corsi-provincia-* "Altre province". Pillole come i filtri, con il numero
   dei corsi che la pagina mostra; vanno a capo da sole sul telefono. */
.co-prov{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin:24px 0 0;
  font-size:.92rem}
.co-prov-t{color:#555;font-weight:600}
.co-prov a{display:inline-flex;align-items:center;gap:6px;min-height:36px;
  padding:6px 14px;border-radius:999px;background:#eef5fc;color:#2c5d8f;
  border:1px solid #cfe1f3;text-decoration:none;font-weight:600}
.co-prov a:hover{background:#dcebf9}
.co-prov small{font-weight:500;opacity:.8}
/* ── Le ancore arrivavano sotto la barra, e 120px era una stima ───────────
   Misurato l'11/09/2026 a cinque larghezze, non dedotto. Sopra ogni ancora di
   questa pagina c'e' un tetto appiccicoso di due pezzi - la nav (69px) e la
   barra dei filtri - e il tetto NON e' un numero:

     <=600px   barra 160px (3 righe), 207 a 320px (4)  ->  tetto 228, 275
     601-899   barra 120px (2 righe)                   ->  tetto 188
     >=900px   barra  68px (1 riga)                    ->  tetto 136

   Contro quei tetti, i 120px di prima atterravano SOTTO la barra di 108px sul
   telefono, 68 a 760, 16 a 1280: il "← Tutti i corsi" delle nove pagine
   realta' portava all'elenco e dell'elenco non si vedeva la testa. Il commento
   che c'era qui diceva la cosa giusta ("senza, l'elenco atterra sotto la barra
   in cima") con un numero che non era mai stato misurato.

   Il numero giusto non si puo' scrivere qui, ed e' la stessa ragione per cui
   il segnaposto della ricerca si sceglie contando: l'altezza di quella barra
   la decide il DATO - Chrome dimensiona ogni <select> sull'opzione piu' lunga,
   e "Borgo San Dalmazzo" da solo prende 166px dei 372 di un telefono. Un
   comune piu' lungo domani manda a capo un controllo e rimette l'ancora sotto
   la barra, in silenzio. Quindi la si MISURA, con la stessa --ev-sticky che
   l'agenda scrive gia' per le intestazioni dei giorni: stessa variabile,
   stesso significato (nav + barra), un solo vocabolario su due pagine.

   I 12px sono un dito d'aria: senza, a 1280px si atterrava a 135 contro un
   tetto di 136, cioe' un pixel sotto la barra per un arrotondamento. Il 228
   del ripiego e' il tetto del telefono, che e' il caso in cui il JS non gira -
   dove pero' non girano nemmeno i filtri, quindi e' una rete, non un secondo
   progetto.

   E html{scroll-behavior:auto}: arriva smooth dal <style> di eventi.html che
   _guscio() copia dappertutto, e su questa pagina l'animazione parte, le righe
   che attraversa si disegnano (content-visibility:auto) e il bersaglio scende
   sotto i piedi dell'animazione - #r-carezza atterrava 355px oltre. E' lo
   stesso difetto gia' chiuso su luoghi.html il giorno prima, e la stessa cura:
   qui l'animazione vale meno dell'arrivare. */
html{scroll-behavior:auto}
/* L'interruttore "Corsi / Chi organizza" (blocco_vista). Con le realta' la
   barra dei filtri e l'elenco spariscono, e l'interruttore diventa lui il
   tetto appiccicoso: se no, per tornare ai corsi, bisognerebbe risalire. Le
   schede tornano tutte visibili (!important batte lo style="display:none"
   che apply() mette a quelle filtrate): qui si guarda chi organizza, non il
   risultato di un filtro che non si vede piu'. */
.co-vista{display:flex;gap:6px;margin:0 0 10px;padding:4px;border-radius:999px;background:#eef1f3;width:max-content;max-width:100%}
.co-vista-b{display:inline-flex;align-items:center;gap:6px;min-height:40px;padding:0 16px;border-radius:999px;font-weight:700;font-size:.93rem;color:#2c4a5c;text-decoration:none}
.co-vista-b span{font-weight:600;opacity:.6}
.co-vista-b.is-on{background:#fff;box-shadow:0 1px 3px rgba(0,0,0,.12)}
.co-wrap.is-realta #co-toolbar,.co-wrap.is-realta .ev-viewbar,.co-wrap.is-realta #co-lista{display:none}
.co-wrap.is-realta .co-vista{position:sticky;top:68px;z-index:40;box-shadow:0 0 0 6px #fff}
.co-wrap.is-realta #realta,.co-wrap.is-realta .co-realta{display:block!important}
.co-wrap.is-realta .co-realta-wrap{margin-top:14px}
/* #co-lista e' il bersaglio del "← Tutti i corsi"; .co-realta le ancore
   #r-<slug> che girano su WhatsApp; .event-card i #c-<codice> che apriDaHash()
   sa aprire. L'id davanti serve: .event-card porta gia' scroll-margin-top:160px
   dal guscio, e una classe sola non lo batterebbe. */
#co-lista,#co-lista .event-card,#realta,.co-realta,.co-faq{scroll-margin-top:calc(var(--ev-sticky,228px) + 12px)}
.co-realta h3 a{color:inherit;text-decoration:none}
.co-realta h3 a:hover{text-decoration:underline}
"""


FILTER_JS = """
(function(){
  var cards=[].slice.call(document.querySelectorAll('.event-card'));
  cards.forEach(function(c){
    var btn=c.querySelector('.ev-row'), det=c.querySelector('.ev-det');
    if(!btn||!det) return;
    btn.addEventListener('click',function(){
      var open=c.classList.toggle('is-open');
      btn.setAttribute('aria-expanded',open?'true':'false');
      det.hidden=!open;
    });
  });
  // Un link verso un corso (dalla scheda della realta') deve APRIRE la riga,
  // non solo scorrerci sopra: altrimenti si arriva su una riga chiusa che
  // sembra la stessa di prima, e il link pare rotto.
  function apriDaHash(){
    var id=(location.hash||'').replace('#','');
    if(!id) return;
    var c=document.getElementById(id);
    if(!c||!c.classList.contains('event-card')||c.classList.contains('is-open')) return;
    var btn=c.querySelector('.ev-row');
    if(btn) btn.click();
  }
  // LA VISTA (blocco_vista) la decide l'ancora: un #r-<slug> o #realta
  // apre le realta', un corso o #co-lista i corsi. Deve girare PRIMA di
  // apriDaHash e riallinea, che cercano un bersaglio visibile - per questo il
  // suo ascoltatore di hashchange e' registrato per primo.
  var wrap0=document.querySelector('.co-wrap'), vbar=document.getElementById('co-vista');
  function vista(v){
    if(!vbar||!wrap0) return;
    var r=v==='realta';
    wrap0.classList.toggle('is-realta',r);
    [].forEach.call(vbar.querySelectorAll('[data-vista]'),function(a){
      var on=a.dataset.vista===v;
      a.classList.toggle('is-on',on);
      if(on) a.setAttribute('aria-current','true'); else a.removeAttribute('aria-current');
    });
    if(typeof misuraSticky==='function') misuraSticky();
  }
  function vistaDaHash(){
    var id=(location.hash||'').replace('#',''), e=id&&document.getElementById(id);
    if(!e) return;
    var rw=document.getElementById('realta');
    if(rw&&rw.contains(e)) vista('realta');
    else if(e.id==='co-lista'||e.closest('#co-lista')) vista('corsi');
  }
  // Al tocco la pagina NON salta all'ancora (06/11/2026, Patrick: "si sposta
  // la visuale, io la terrei ferma"): l'interruttore resta dov'era sullo
  // schermo e cambia solo quello che c'e' sotto. Si misura prima e dopo e si
  // compensa la differenza - serve tornando ai corsi dal fondo delle realta',
  // dove l'interruttore era incollato in alto e da solo finirebbe altrove.
  // L'indirizzo si aggiorna senza salto (replaceState), cosi' il link copiato
  // apre la stessa vista; senza JS restano i due link alle ancore.
  if(vbar) vbar.addEventListener('click',function(ev){
    var a=ev.target.closest('[data-vista]');
    if(!a) return;
    ev.preventDefault();
    var prima=vbar.getBoundingClientRect().top;
    vista(a.dataset.vista);
    try{ history.replaceState(null,'',a.dataset.vista==='realta'
      ? '#realta' : location.pathname+location.search); }catch(e){}
    var d=vbar.getBoundingClientRect().top-prima;
    if(d) window.scrollBy(0,d);
  });
  window.addEventListener('hashchange',vistaDaHash);
  vistaDaHash();
  window.addEventListener('hashchange',apriDaHash);
  apriDaHash();
  var bar=document.getElementById('co-toolbar');
  // --ev-sticky = nav + barra, cioe' quanto copre il tetto appiccicoso. La
  // scrive gia' l'agenda per le intestazioni dei giorni; qui serve alle ancore
  // (vedi il commento accanto a scroll-margin-top nel CSS), perche' l'altezza
  // di quella barra la decide il dato e non il CSS. Stessa variabile e stesso
  // significato delle due pagine: due nomi per la stessa misura divergerebbero.
  //
  // Le due cautele sono quelle gia' pagate sull'agenda, e valgono anche qui
  // che le schede sono 55 e non 294: si scrive su <html>, quindi ogni scrittura
  // invalida lo stile dell'intero documento - solo se il valore e' cambiato
  // davvero - e si osserva la BARRA con un ResizeObserver invece del viewport,
  // perche' su Android la barra dell'indirizzo che si ritira e' un resize a
  // ogni scorrimento mentre i controlli vanno a capo due volte in tutto.
  var stickyPx=0;
  function misuraSticky(){
    var v=68+(bar?bar.offsetHeight:0);
    // Con le realta' la barra e' nascosta (offsetHeight 0) e il tetto e'
    // l'interruttore.
    if(wrap0&&vbar&&wrap0.classList.contains('is-realta')) v=74+vbar.offsetHeight;
    if(v===stickyPx) return;
    stickyPx=v;
    document.documentElement.style.setProperty('--ev-sticky',v+'px');
  }
  misuraSticky();
  if(bar){
    if(window.ResizeObserver) new ResizeObserver(misuraSticky).observe(bar);
    else window.addEventListener('resize',misuraSticky);
  }
  // Il salto all'ancora lo fa il browser su una stima: le schede portano
  // content-visibility:auto con 108px supposti, e il salto si calcola su
  // quelli. Poi si disegnano le schede vicine all'arrivo, che a 1280px sono
  // alte 105, e il bersaglio sale di 3px per ognuna - misurato il 23/09/2026:
  // con 88 schede #r-allinea-mente atterrava a 90px sotto un tetto di 136
  // (senza content-visibility: 148, esatto). Colpisce solo quello che sta
  // DOPO l'elenco (le realta'), e cresce con le schede: e' per questo che e'
  // diventato rosso da solo il 21/09, senza che nessuno toccasse il codice.
  // Una stima migliore non basta, le schede non sono alte uguali (a 105px
  // si atterrava comunque a 127). Si riallinea il bersaglio una volta
  // disegnato quello che ha intorno - e mai se nel frattempo chi legge ha
  // gia' iniziato a scorrere da se'.
  //
  // Si guarda per un TEMPO e non per un numero di frame. La prima versione
  // (23/09) smetteva appena il bersaglio restava fermo per due frame: su una
  // macchina carica le schede vicine si disegnano DOPO quei due frame, e il
  // bersaglio risaliva a 90px sotto un tetto di 136 - rosso una volta su due
  // nella suite intera su Windows, verde da solo (24/09/2026). Ora si
  // controlla ogni 100ms per un secondo e mezzo e si rimette a posto ogni
  // volta che si sposta: costa una getBoundingClientRect ogni 100ms, cioe'
  // niente, e non dipende da quando il browser decide di disegnare.
  var mosso=false, giro=0;
  ['wheel','touchstart','keydown','mousedown'].forEach(function(t){
    window.addEventListener(t,function(){mosso=true;},{passive:true});
  });
  function riallinea(){
    var id=(location.hash||'').replace('#','');
    var e=id&&document.getElementById(id);
    if(!e) return;
    var mio=++giro, fine=Date.now()+1500, dove=null;
    mosso=false;
    (function passo(){
      // Un riallinea() piu' recente (load e hashchange possono arrivare
      // insieme) prende il posto di questo: due giri paralleli si
      // contenderebbero lo scorrimento.
      if(mosso||mio!==giro||Date.now()>fine) return;
      var top=Math.round(e.getBoundingClientRect().top);
      if(top!==dove){
        e.scrollIntoView({block:'start'});
        dove=Math.round(e.getBoundingClientRect().top);
      }
      setTimeout(passo,100);
    })();
  }
  if(document.readyState==='complete') riallinea();
  else window.addEventListener('load',riallinea);
  window.addEventListener('hashchange',riallinea);
  if(!bar) return;
  var q=document.getElementById('co-q'), count=document.getElementById('co-count'),
      campi=[].slice.call(bar.querySelectorAll('[data-campo]'));
  function norm(s){return (s||'').toLowerCase();}
  function apply(){
    var term=norm(q&&q.value.trim()), vis=0, orgVivi={};
    cards.forEach(function(c){
      var ok=!term||norm(c.textContent).indexOf(term)>=0;
      campi.forEach(function(el){
        if(!ok) return;
        var campo=el.dataset.campo;
        if(campo==='openday'){ if(el.checked && c.dataset.openday!=='1') ok=false; return; }
        var v=el.value;
        if(!v||v==='all') return;
        if(campo==='eta'){
          var f=v.split('-').map(Number), lo=c.dataset.etamin, hi=c.dataset.etamax;
          // Senza eta' dichiarata il corso resta visibile: nasconderlo vorrebbe
          // dire far sparire una realta' vera per un dato che non ci ha dato.
          if(lo!==undefined&&hi!==undefined&&lo!==''&&hi!==''){
            if(!(Number(lo)<=f[1]&&Number(hi)>=f[0])) ok=false;
          }
          return;
        }
        if(campo==='citta'){
          // IL NOME DEL CAMPO NON E' SEMPRE IL NOME DELL'ATTRIBUTO. La tendina
          // del comune si chiama "citta" (come la colonna del foglio) ma la
          // scheda scrive data-city (come le pagine comune del resto del
          // sito): qui si leggeva c.dataset.citta, cioe' undefined, e
          // QUALUNQUE comune scelto nascondeva tutte le righe. Il filtro
          // comune non ha mai funzionato, e non si vedeva perche' la tendina
          // si stampa solo con due comuni in pagina: fino al 26/08/2026 di
          // comune ce n'era uno. Trovato dalla prova che sceglie ogni voce e
          // conta cosa resta.
          //
          // UNA CARD, UN COMUNE. Fra il 03/09 e il 07/09/2026 le righe dello
          // stesso corso in paesi diversi venivano fuse in una card sola, e qui
          // serviva un secondo attributo con tutte le sedi dentro perche' il
          // filtro le trovasse. Ora ogni sede e' una card sua: il comune di una
          // card e' uno, ed e' data-city.
          if(c.dataset.city!==v) ok=false;
          return;
        }
        if(c.dataset[campo]!==v) ok=false;
      });
      c.classList.toggle('is-hidden',!ok);
      if(ok){ vis++; orgVivi[c.dataset.org]=1; }
    });
    // Una realta' di cui non resta visibile nessun corso esce anche dalle
    // schede in fondo: se no il filtro "Musica" lascerebbe in pagina la scheda
    // della societa' di pallavolo, che e' esattamente cio' che si e' chiesto di
    // togliere. E con zero corsi visibili sparisce anche il titolo della
    // sezione, che altrimenti resta in aria sopra il vuoto.
    var schede=[].slice.call(document.querySelectorAll('.co-realta')), viveUna=false;
    schede.forEach(function(s){
      var viva=!!orgVivi[s.dataset.org];
      s.style.display=viva?'':'none';
      if(viva) viveUna=true;
    });
    var wrap=document.getElementById('realta');
    if(wrap) wrap.style.display=viveUna?'':'none';
    campi.forEach(function(el){
      if(el.tagName==='SELECT') el.classList.toggle('is-on',el.value&&el.value!=='all');
    });
    if(count) count.textContent=vis+(vis===1?' corso':' corsi');
  }
  campi.concat([q]).forEach(function(el){
    if(!el) return;
    el.addEventListener('input',apply); el.addEventListener('change',apply);
  });
  // ?comune=<slug>: la tendina Comune gia' accesa. Arriva dalla riga "N corsi
  // per bambini a X" in coda alle schede evento (link_corsi in
  // genera_eventi.py), che promette un numero: senza il filtro la pagina ne
  // mostrerebbe un altro. Si imposta solo un valore che nella tendina c'e' -
  // un comune che stanotte ha perso i suoi corsi apre la pagina intera invece
  // di un elenco vuoto con un filtro che nessuno ha scelto. L'indirizzo NON si
  // riscrive: gli utm di chi arriva da una campagna devono restare dove sono.
  try{
    var pre=new URLSearchParams(location.search).get('comune');
    if(pre) campi.forEach(function(el){
      if(el.dataset.campo!=='citta') return;
      for(var i=0;i<el.options.length;i++){ if(el.options[i].value===pre){ el.value=pre; break; } }
    });
  }catch(e){}
  apply();
})();
"""


def jsonld(corsi):
    graph = []
    for c in corsi:
        o = {'@type': 'Course', 'name': c['nome'],
             'provider': {'@type': 'Organization', 'name': c['org'] or 'DAOP'}}
        descr = (c['descr'] or '').strip()
        o['description'] = descr or (
            f"{c['nome']}" + (f" con {c['org']}" if c['org'] else '') +
            (f" a {c['citta']}" if c['citta'] else '') + '.')
        # Niente `offers`: la colonna Prezzo e' testo libero, e un prezzo non
        # numerico fa scartare l'offerta a Google. Lezione gia' imparata sugli
        # eventi, dove finiva in errore in Search Console.
        r = eta_range(c)
        if r:
            o['audience'] = {'@type': 'PeopleAudience',
                             'suggestedMinAge': r[0], 'suggestedMaxAge': r[1]}
        if c['citta']:
            o['location'] = {'@type': 'Place', 'name': c['sede'] or c['citta'],
                             'address': {'@type': 'PostalAddress',
                                         'addressLocality': c['citta'],
                                         'addressRegion': 'Piemonte',
                                         'addressCountry': 'IT'}}
        graph.append(o)
    return json.dumps({'@context': 'https://schema.org', '@graph': graph},
                      ensure_ascii=False, indent=1)


# Le province che questa pagina si aspetta di coprire. NON e' un filtro e non
# cambia una virgola di quello che esce: zona() continua a seguire i dati, per
# la ragione scritta nel suo docstring. Serve a una cosa sola — far RUMORE il
# giorno in cui la copertura cambia.
#
# PERCHE'. /corsi.html ha un indirizzo nazionale e un H1 provinciale, e al primo
# corso fuori Cuneo title e H1 diventano da soli "nelle province di ...". Il
# problema non e' il testo, che resta vero: e' che in quel momento va presa una
# decisione di architettura — se spaccare in /corsi-provincia-<p>.html, come
# gia' fanno sagre, oggi e weekend — e quella decisione verrebbe scavalcata da
# una run notturna, senza che nessuno se ne accorga.
#
# Congelare il titolo sarebbe stato peggio: la pagina direbbe "provincia di
# Cuneo" con dentro un corso di Asti, cioe' una bugia, che e' esattamente cio'
# che zona() esiste per evitare. Quindi la pagina resta sempre vera e il
# cambiamento smette di essere silenzioso.
#
# QUANDO SUONA: si gira CORSI_PER_PROVINCIA (qui sotto) e si aggiorna questa
# riga. Aggiornarla per far tacere il log e' l'unico modo di usarla male.
#
# SUONATA IL 06/10/2026 con il primo corso di Alessandria (Shorinji Kempo
# Casale Monferrato, un cliente della guida). Da allora sono le tre province
# del sito: se suona di nuovo e' una provincia che una pagina sua non ce l'ha
# (un "TO" sul foglio), e i suoi corsi stanno solo sull'hub.
CORSI_ZONA_ATTESA = ('AL', 'AT', 'CN')

# LA DECISIONE E' PRESA, E QUESTO E' L'INTERRUTTORE CHE LA ESEGUE (02/09/2026).
#
# Il commento qui sopra si fermava a "va presa una decisione di architettura".
# Patrick l'ha presa: al primo corso fuori Cuneo la sezione si spacca in
# /corsi-provincia-<nome>.html, una per provincia come gia' fanno le sagre, e
# /corsi.html NON sparisce - resta l'hub con l'elenco completo di tutti i corsi
# e le porte per provincia in cima. Non diventa un cartello di smistamento: e'
# la pagina che ha l'anzianita' e i link girati su WhatsApp, e l'elenco intero
# serve comunque a chi confronta due societa' di province diverse.
#
# PERCHE' A MANO E NON DA SOLO. Far scattare lo split sul dato - "vedo una
# provincia nuova, spacco" - e' precisamente il guasto che CORSI_ZONA_ATTESA
# e' nata per impedire: una cella Provincia scritta male sul foglio (un "AL"
# battuto al posto di "CN") spaccherebbe la sezione in tre pagine dentro una
# run notturna, senza che nessuno l'abbia chiesto. E' la stessa scelta gia'
# fatta per CORSI_IN_INDICE, con le stesse parole: "A mano, mettendo True. Non
# c'e' una soglia automatica apposta". Un numero non sa rispondere alla
# domanda "questa provincia merita una pagina sua".
#
# COSA SUCCEDE IL GIORNO CHE SI GIRA. Le province sotto MIN_LANDING nascono
# noindex e fuori sitemap, che e' la regola gia' scritta per le
# sagre-provincia-*: una pagina con due corsi resta raggiungibile ma non si
# annuncia. E l'elenco vuoto non promette niente - vedi il ramo `else` di
# render(), scritto il 02/09 apposta per quel giorno.
#
# COSA NON BASTA GIRARE. Questa riga da sola non fa lo split: restano da fare
# la sitemap a N hub, FAMIGLIE / voce_corsi() / link_landing() in
# genera_eventi.py, i breadcrumb delle pagine in corsi/, valida_jsonld.py e
# tests/porte.js. Sono stati lasciati indietro di proposito il 02/09 -
# scriverli senza dati veri di AL/AT voleva dire dichiarare "pronto" del codice
# mai eseguito.
#
# GIRATO IL 06/10/2026, e scritto il resto. Com'e' andato, voce per voce:
#   - le pagine: render(prov=...) e scrivi_province(), una per provincia del
#     sito (G.PROVINCE_PUBBLICATE) anche vuota, perche' l'URL invecchia;
#   - l'hub: resta tutto com'era, piu' porte_province() in cima;
#   - la sitemap: aggiorna_sitemap() riceve anche le province in indice;
#   - le pagine in corsi/: il "← Tutti i corsi" porta alla provincia;
#   - genera_eventi.py: link_corsi() manda alla provincia. FAMIGLIE,
#     voce_corsi() e link_landing() NON cambiano, apposta: la nav e le quattro
#     porte dicono "Corsi", e "Corsi" e' l'hub. Tre province in piu' nella
#     riga dei link_landing sarebbero la barra che nessuno guarda (stessa
#     ragione scritta la' per le sei d'incrocio);
#   - valida_jsonld.py prende gia' ogni *.html della radice: niente da fare;
#   - i file da committare: corsi-provincia-*.html nel workflow e in
#     FILE_GENERATI_SITO del downloader (le due liste vanno tenute uguali).
CORSI_PER_PROVINCIA = True


# L'indirizzo della pagina dei corsi di una provincia. Scritto UNA volta, in
# genera_eventi.py, perche' lo usano l'hub, le pagine delle realta' e le
# schede evento: un indirizzo ripetuto e' un indirizzo che un giorno cambia in
# due posti su tre.
href_corsi_prov = G.href_corsi_prov


def prov_della_pagina(corsi):
    """La sigla della provincia se i corsi stanno tutti in UNA provincia che ha
    la sua pagina, altrimenti ''. Serve a chi rimanda "a tutti i corsi": una
    societa' con sedi in due province torna all'hub, che le tiene tutte."""
    provs = {(c.get('prov') or '').strip().upper() for c in corsi}
    provs.discard('')
    if CORSI_PER_PROVINCIA and len(provs) == 1:
        p = next(iter(provs))
        if p in G.PROVINCE_PUBBLICATE:
            return p
    return ''


def prov_in_indice(n):
    """Una pagina provincia va su Google solo con abbastanza corsi dentro.

    E' MIN_LANDING, la soglia delle sagre-provincia-* e delle stagionali:
    sotto, la pagina resta online e raggiungibile ma non si annuncia - con un
    corso solo sarebbe un doppione sottile della pagina della sua societa'. E
    vale solo se la SEZIONE e' in indice (CORSI_IN_INDICE): una provincia non
    puo' stare su Google mentre l'hub ne e' fuori."""
    return bool(G.CORSI_IN_INDICE) and n >= G.MIN_LANDING


def _controlla_zona(corsi):
    """Avvisa se i corsi hanno smesso di stare nelle province attese."""
    viste = {(c['prov'] or '').strip().upper() for c in corsi}
    viste.discard('')
    nuove = sorted(viste - set(CORSI_ZONA_ATTESA))
    if not nuove:
        return
    nomi = ', '.join(PROV_NOME.get(p, p) for p in nuove)
    print(f"[genera_corsi] ATTENZIONE: primi corsi fuori dalle province attese "
          f"({nomi}). E' il giorno dello split: la decisione e' gia' presa "
          f"(una pagina /corsi-provincia-<nome>.html per provincia, corsi.html "
          f"resta l'hub con l'elenco intero), quindi controlla che la provincia "
          f"non sia una cella scritta male sul foglio e poi metti "
          f"CORSI_PER_PROVINCIA = True e aggiorna CORSI_ZONA_ATTESA. Finche' "
          f"resta False la pagina e' una sola e il title si allarga da solo, "
          f"che e' vero ma provvisorio.")


def zona(corsi):
    """Il titolo segue i DATI, non la copertura dichiarata. Oggi i corsi sono di
    una provincia sola: un H1 che ne promette tre sarebbe falso, e chi arriva da
    Google se ne accorge in due secondi. Si allarga da solo.

    Che si allarghi da solo e' giusto per il TESTO e pericoloso per la
    STRUTTURA: se ne occupa CORSI_ZONA_ATTESA, qui sopra."""
    provs = []
    for c in corsi:
        p = (c['prov'] or '').strip().upper()
        n = PROV_NOME.get(p, p)
        if n and n not in provs:
            provs.append(n)
    provs.sort()
    if not provs:
        # SENZA CORSI NON SI NOMINA UN POSTO. Fino al 02/09/2026 qui c'era
        # scritto 'in Piemonte', ed era il difetto peggiore dei due che questo
        # ramo aveva: una pagina di corsi vuota che si intitola "Corsi per
        # bambini in Piemonte" dichiara la regione in cui i corsi ce li abbiamo
        # davvero - undici, a Cuneo - e sotto non ne mostra nessuno. Il giorno
        # dello split sarebbe stato il titolo di /corsi-provincia-alessandria,
        # cioe' esattamente la bugia che questa funzione esiste per evitare,
        # solo piu' grande di quella che evitava.
        #
        # La stringa vuota non e' un ripiego: "Corsi per bambini" senza
        # geografia e' vero su qualunque pagina. Chi legge dove sta lo capisce
        # dall'indirizzo e dalla nota, che dicono "di questa zona".
        return '', ''
    if len(provs) == 1:
        return f'in provincia di {provs[0]}', provs[0]
    elenco = ', '.join(provs[:-1]) + ' e ' + provs[-1]
    return f'nelle province di {elenco}', elenco


# Il nome del file che resta l'hub di tutti i corsi. Serve a nota_vuota() per
# non linkare se stessa il giorno in cui a restare vuoto e' l'hub.
FILE_HUB = 'corsi.html'


def nota_vuota(file=None):
    """Cosa si scrive quando di corsi non ce n'e' NESSUNO.

    `file` e' la pagina su cui si stampa (06/10/2026): fino allo split ce n'era
    una sola e bastava il FILE del modulo. Una pagina provincia vuota deve
    mandare all'hub; l'hub vuoto no, perche' manderebbe a se stesso.

    Fino al 02/09/2026 qui c'era scritto "Le prime schede stanno arrivando", ed
    e' una promessa: dice che qualcosa sta per succedere, e chi legge se ne va
    aspettando. E' l'invariante fissata il 17/08 sui risultati di Ginetto -
    zero schede, intro onesta - che li' era nata per lo stesso identico difetto,
    un'intro che prometteva sopra il vuoto.

    Il ramo serve al giorno dello split (CORSI_PER_PROVINCIA): Alessandria e
    Asti nascono senza un corso, e una pagina che dice "arrivano" senza che
    stia arrivando niente e' peggio di una che dice "non ce ne sono".

    NON NOMINA LA PROVINCIA, e non e' pigrizia. zona() ricava il posto dai
    CORSI, quindi su una pagina vuota non ha niente da cui ricavarlo e torna
    "in Piemonte" - che su /corsi-provincia-alessandria.html sarebbe insieme
    strano e falso, visto che in Piemonte i corsi ce li abbiamo. "Di questa
    zona" e' vero comunque, e chi legge la zona ce l'ha nell'H1 sopra.
    """
    altrove = ("" if (file or FILE) == FILE_HUB else
               '<a href="/corsi.html">tutti i corsi che abbiamo</a> oppure ')
    return (
        '  <p class="co-nota"><strong>Qui non c\'è ancora nessun corso.</strong> '
        "Le schede le raccogliamo una società alla volta e le pubblichiamo solo "
        "dopo che chi organizza ha confermato i suoi dati: di questa zona non ne "
        "abbiamo ancora nessuna. Non è un elenco che si sta caricando, è vuoto "
        "davvero.</p>" + "\n" +
        f'  <p class="co-nota">Intanto puoi vedere {altrove}'
        '<a href="/eventi.html">cosa c\'è in agenda</a>.</p>')


def _grafo(corsi):
    """Il blocco dei dati strutturati, vuoto quando non c'e' niente da dichiarare.

    Con zero corsi jsonld() emette un @graph vuoto: un documento valido che non
    dice nulla, cioe' la versione per macchine della stessa promessa che
    nota_vuota() toglie agli umani."""
    if not corsi:
        return ""
    return '<script type="application/ld+json">' + "\n" + jsonld(corsi) + "\n</script>\n"


# Il paragrafo di prima (generico, vero ovunque): resta per le province che un
# testo scritto non ce l'hanno. Quello di Cuneo nomina danza, musica, teatro,
# inglese: ad Alessandria (11 corsi, 2 realta', un comune) sarebbe falso.
INTRO = (
    '  <p class="co-intro">Un corso non è un evento: dura nel tempo — una stagione intera,\n'
    '  qualche mese, a volte poche lezioni — e la domanda di un genitore non è "cosa si fa\n'
    '  sabato" ma "dove porto mio figlio quest\'anno". Qui trovi quello che c\'è, e lo scegli\n'
    '  come lo sceglieresti davvero: per tipo di attività, per età del bambino e per comune.\n'
    "  Dove c'è un open day per andare a vedere prima di decidere, è scritto.</p>\n"
)
PROV_CON_TESTO = {'CN'}


# I TESTI DI APERTURA SCRITTI DA PATRICK (14/11/2026): uno per corsi.html, uno
# per le pagine di provincia (scritto per Cuneo). Parola per parola; di dinamico
# solo le province e i quattro comuni piu' forniti, che cambiano col foglio.
# La riga coi numeri (testo_numeri) va SOTTO, senza la sua domanda iniziale:
# due «Cerchi un corso...?» di fila no.
def intro_corsi(corsi, prov=None):
    if prov and prov not in PROV_CON_TESTO:
        return (f'  <p class="co-intro co-numeri">{G.esc(testo_numeri(corsi))}</p>\n' + INTRO)
    if prov:
        nome = PROV_NOME.get(prov, prov)
        top = [n for n, _ in _contati(c.get('citta') for c in corsi)]
        if len(top) > 4:
            dove = G.a_citta(', '.join(top[:4])).strip() + ' e in altri comuni della provincia'
        elif top:
            dove = G.a_citta(_e(top)).strip()
        else:
            dove = ''
        paragrafi = [
            f"Cerchi un corso per bambini o ragazzi in provincia di {nome}? Su DAOP "
            "trovi attività da fare dopo la scuola o durante il fine settimana, a "
            "seconda del corso. Ci sono percorsi che durano tutta la stagione e "
            "proposte di poche lezioni. Puoi esplorare sport e movimento, danza, "
            "musica, teatro, inglese e laboratori creativi"
            + (f", con attività {dove}." if dove else "."),
            "Se cerchi una prima attività per un bambino piccolo, parti dall’età. Se "
            "invece sai già che cosa gli piacerebbe provare, scegli il tipo di corso e "
            "guarda in quali comuni è disponibile. Puoi anche cercare direttamente il "
            "nome di un corso o di una realtà che conosci.",
            "Raccogliamo le informazioni dalle locandine e dalle proposte degli "
            "organizzatori. Nelle schede trovi, quando disponibili, l’età consigliata, "
            "la sede, i giorni e gli orari, la locandina e i contatti. Se il corso "
            "prevede una lezione di prova o un open day, lo indichiamo nella scheda, "
            "così puoi capire come partecipare prima di decidere se iscriverlo.",
        ]
    else:
        sigle = sorted({(c.get('prov') or '').strip().upper() for c in corsi
                        if (c.get('prov') or '').strip()},
                       key=lambda p: PROV_NOME.get(p, p))
        nomi = [PROV_NOME.get(p, p) for p in sigle]
        dove = (f"nelle province di {_e(nomi)}" if len(nomi) > 1
                else f"in provincia di {nomi[0]}" if nomi else "in Piemonte")
        paragrafi = [
            "Cerchi un’attività da fare dopo la scuola o un corso da provare nel fine "
            f"settimana? Su DAOP trovi corsi per bambini e ragazzi {dove}. Il catalogo "
            "raccoglie proposte di sport e movimento, danza, musica, teatro, lingue e "
            "attività creative. Alcuni corsi durano tutta la stagione, altri si "
            "svolgono in pochi incontri.",
            "Puoi partire dal tuo comune o da quelli vicini e restringere la ricerca per "
            "età e tipo di attività. Se tuo figlio ha già in mente qualcosa che vorrebbe "
            "provare, cerca il nome della disciplina. Se stai ancora valutando, "
            "confronta le proposte della tua zona per vedere quali si adattano meglio "
            "ai suoi interessi e agli orari di famiglia.",
            "Raccogliamo le informazioni dalle locandine e dalle proposte degli "
            "organizzatori. Nelle schede trovi, quando disponibili, l’età consigliata, "
            "la sede, i giorni e gli orari, la locandina e i contatti. Se è prevista una "
            "lezione di prova o un open day, lo segnaliamo così puoi chiedere come "
            "partecipare prima di decidere se iscriverlo.",
        ]
    numeri = testo_numeri(corsi).replace('Cerchi un corso per tuo figlio? ', '', 1)
    return (''.join(f'  <p class="co-intro">{G.esc(t)}</p>\n' for t in paragrafi)
            + f'  <p class="co-intro co-numeri">{G.esc(numeri)}</p>\n')


def conta_province(corsi):
    """{sigla: quanti corsi} delle sole province che hanno una pagina."""
    n = {}
    for c in corsi:
        p = (c.get('prov') or '').strip().upper()
        if p in G.PROVINCE_PUBBLICATE:
            n[p] = n.get(p, 0) + 1
    return n


def porte_province(conteggi, qui=None):
    """La riga delle province in cima all'elenco: sull'hub "Per provincia",
    su una pagina provincia "Altre province". (06/10/2026)

    Solo verso le province che un corso ce l'hanno. E' la regola delle quattro
    porte (_porte_vive in genera_eventi.py): una porta non promette una cosa
    che non c'e', e Asti il giorno dello split ha una pagina ma zero corsi. La
    pagina c'e' lo stesso - e' l'URL che invecchia - ma non la si propone.

    Il numero accanto al nome e' quello che la pagina mostra: viene dalla
    stessa lista che la scrive."""
    voci = [(p, conteggi[p]) for p in G.PROVINCE_PUBBLICATE
            if p != qui and conteggi.get(p)]
    if not voci:
        return ''
    etichetta = 'Altre province' if qui else 'Per provincia'
    link = ' '.join(
        f'<a href="{href_corsi_prov(p)}">{G.esc(PROV_NOME.get(p, p))} '
        f'<small>{n}</small></a>' for p, n in voci)
    # Un <div role="navigation"> e non un <nav>, come il percorso in cima: nel
    # CSS del sito `nav` e' la barra in alto, position:fixed. Un <nav> qui si
    # e' piazzato sopra il menu, misurato il 06/10/2026 a 375px.
    return (f'  <div class="co-prov" role="navigation" aria-label="Corsi per provincia">'
            f'<span class="co-prov-t">{etichetta}:</span> {link}</div>\n')


def blocco_vista(n_corsi, n_realta):
    """L'interruttore "Corsi / Chi organizza", sopra la barra dei filtri
    (06/11/2026, Patrick: "devo scorrere 110 corsi" per arrivare alle realta').

    LE REALTA' RESTANO IN FONDO, ed e' la decisione del 21/08 che non si
    rifa': l'elenco e' dei corsi, perche' un genitore sceglie prima il corso.
    Quello che mancava era la strada per arrivarci, non il posto. Con "Chi
    organizza" il JS nasconde barra ed elenco dei corsi e lascia le schede
    subito sotto l'interruttore; "Corsi" torna com'era.

    Sono due LINK ad ancore che esistono gia' (#co-lista, #realta), non due
    bottoni: senza JS il secondo scende alle schede, e a decidere la vista e'
    l'hash - cosi' un #r-<slug> girato su WhatsApp apre la vista delle realta',
    e un link a un corso dalla scheda di una realta' riporta ai corsi.

    Non si stampa se non c'e' niente da scegliere: zero corsi, o una realta'
    sola, che sta comunque dentro ogni riga "Organizzatore"."""
    if not n_corsi or n_realta < 2:
        return ''
    return (
        '  <div class="co-vista" id="co-vista" role="group" aria-label="Cosa mostrare">\n'
        f'    <a class="co-vista-b is-on" href="#co-lista" data-vista="corsi" aria-current="true">'
        f'Corsi <span>{n_corsi}</span></a>\n'
        f'    <a class="co-vista-b" href="#realta" data-vista="realta">'
        f'Chi organizza <span>{n_realta}</span></a>\n'
        '  </div>\n')


def seguici_corsi(corsi, prov=None):
    """I tre bottoni Ginetto/Instagram/Facebook in testa alle pagine dei corsi.

    12/12/2026, Patrick: «mettili anche nelle pagine dei corsi». Gli stessi di
    schede, comuni, provinciali e luoghi (G.blocco_seguici), e la provincia si
    decide cosi': quella della pagina (/corsi-provincia-<x>.html), se no quella
    dei corsi che la pagina mostra, se sono tutti di una (oggi Cuneo, sia
    sull'hub sia sulle pagine delle realta'). Con piu' province i social dicono
    «scegli la provincia» e portano a /index.html#social: un profilo preso a
    caso sarebbe quello sbagliato per chi sta in un'altra.
    Dal 12/12 anche sulle pagine dei SERVIZI (indice, servizi-provincia-* e
    /servizi/<realta>.html), con la stessa regola: le righe hanno 'prov'.
    """
    if prov:
        return G.blocco_seguici(prov)
    sigle = {(c.get('prov') or '').strip().upper()
             for c in corsi if (c.get('prov') or '').strip()}
    if len(sigle) == 1:
        return G.blocco_seguici(next(iter(sigle)))
    return G.blocco_seguici_scelta()


def render(corsi, css, nav, foot, realta=None, prov=None, porte=''):
    """La pagina: un elenco piatto di corsi, e in fondo le schede delle realta'.

    `prov` (06/10/2026, lo split): la sigla di una provincia, e la pagina
    diventa /corsi-provincia-<nome>.html con dentro solo i suoi corsi. E' la
    STESSA pagina e non una sorella scritta a parte - stesse card, stessi
    filtri, stesse schede in fondo - perche' due template divergerebbero alla
    prima correzione. Cambiano l'indirizzo, il percorso in cima, la soglia
    del robots (prov_in_indice) e il posto nell'H1: sull'hub lo ricava zona()
    dai corsi, qui e' la provincia della pagina, che resta vera anche a
    elenco vuoto ("Corsi per bambini in provincia di Asti" sopra "qui non c'e'
    ancora nessun corso"). `porte` e' la riga di porte_province(), gia' fatta.

    L'ELENCO NON E' PIU' RAGGRUPPATO PER SOCIETA', ed e' il cambio piu' grosso
    del 21/08/2026. Prima ogni realta' aveva il suo <h2> con sotto i suoi corsi:
    si leggeva bene, ma obbligava chi cerca a scegliere prima la societa' e poi
    il corso — e nessun genitore ragiona in quell'ordine. Giovanni l'ha detto
    con le sue parole: "in questa pagina mi interessa che compaiano i corsi e io
    genitore possa sceglierli avendo visione di tutti". Coi filtri in cima,
    l'ordine per societa' era anche il modo piu' sicuro di rendere quei filtri
    inutili: filtrando per "Musica" restavano intestazioni sparse.

    LE SOCIETA' NON SPARISCONO, SCENDONO. La loro scheda — #r-pgs-roccavione, il
    link che si manda su WhatsApp — sta in fondo, e da ogni corso ci si arriva
    dalla riga "Organizzatore" del dettaglio. E' la stessa ancora di prima:
    nessun link gia' in giro si rompe.

    L'ORDINE E' disciplina, poi eta', poi comune. Non alfabetico per nome: due
    corsi di pallavolo di due societa' diverse stanno vicini, che e' quello che
    serve a chi confronta. E non per societa', per la ragione di sopra."""
    realta = realta or {}
    if prov:
        nome_prov = PROV_NOME.get(prov, prov)
        dove, zona_breve = f'in provincia di {nome_prov}', nome_prov
        file = href_corsi_prov(prov).lstrip('/')
    else:
        # Il controllo sulla copertura guarda TUTTI i corsi, quindi solo qui:
        # una pagina provincia per definizione non ne vede di altre.
        _controlla_zona(corsi)
        dove, zona_breve = zona(corsi)
        file = FILE
    url = f"{SITE_URL}/{file}"
    # Lo spazio sta QUI e non nelle f-string: con `dove` vuoto (zero corsi, vedi
    # zona()) "Corsi per bambini  | DAOP" avrebbe due spazi e l'H1 un <em>
    # vuoto. Le tre righe sotto sono le uniche che sanno che `dove` puo' non
    # esserci.
    dove_sp = f' {dove}' if dove else ''
    titolo = f"Corsi per bambini{dove_sp} | DAOP"
    # Dai dati, non scritta: fino all'11/09/2026 prometteva "giorni, costi" e
    # nominava la danza, che nell'elenco non c'era. Vedi testo_hero().
    descr = descr_corsi(corsi, dove)

    # L'ordine segue i filtri: prima la macro (che e' la tendina), poi la
    # disciplina, poi l'eta'. Con la sola disciplina, "Canto corale" e "Coro"
    # della stessa scuola finivano a distanza di mezza pagina.
    ordinati = sorted(corsi, key=lambda c: (
        _cat_macro(c).lower(), _cat_foglia(c).lower(),
        (eta_min_max(c) or (999, 999))[0],
        (c['citta'] or '').lower(), c['nome'].lower()))

    # Le realta' che hanno una pagina dedicata, per slug: le card ci mandano
    # il link "Organizzatore" invece che all'ancora del riassunto.
    pagine = {k for k, v in realta.items() if ha_pagina(v)}

    if ordinati:
        elenco = ('  <div class="events-list" id="co-lista">\n'
                  + "\n".join(card(c, i, pagine)
                                for i, c in enumerate(ordinati))
                  + '\n  </div>')
    else:
        elenco = nota_vuota(file)

    gruppi = raggruppa_per_realta(ordinati)
    if gruppi:
        blocchi = [scheda_realta(org, gruppi[org], realta.get(G.slugify(org), {}))
                   for org in sorted(gruppi, key=lambda s: s.lower())]
        quante = len(gruppi)
        sezione = ('  <div class="co-realta-wrap" id="realta">\n'
                   '    <h2 class="co-realta-t" id="co-realta-t">Chi organizza</h2>\n'
                   f'    <p class="co-realta-sub">{quante} realtà {dove}: '
                   'dove sono, come si contattano, cosa organizzano.</p>\n'
                   + "\n".join(blocchi) + '\n  </div>')
    else:
        sezione = ''
    vista = blocco_vista(len(ordinati), len(gruppi))

    # La pagina fuori indice lo dice anche a chi legge, non solo a Google. Un
    # link girato su WhatsApp continua a funzionare — e' tutto il senso di
    # lasciarla online — ma chi lo apre deve sapere che sta guardando un elenco
    # non finito, invece di dedurlo dal fatto che c'e' una societa' sola.
    avviso = '' if G.CORSI_IN_INDICE else (
        '  <div class="co-avviso"><strong>Sezione in preparazione.</strong> '
        'Stiamo raccogliendo i corsi con le società, una alla volta, e '
        'verifichiamo con loro ogni scheda prima di pubblicarla. Quello che vedi '
        'qui è un primo elenco: non è ancora completo.</div>\n')
    if prov:
        robots = 'index, follow' if prov_in_indice(len(corsi)) else 'noindex, follow'
        percorso = (f'<a href="/">Home</a> › <a href="/corsi.html">Corsi per bambini</a>'
                    f' › <span>Provincia di {G.esc(nome_prov)}</span>')
    else:
        robots = 'index, follow' if G.CORSI_IN_INDICE else 'noindex, follow'
        percorso = '<a href="/">Home</a> › <span>Corsi per bambini</span>'

    # Le due cose che con zero corsi diventerebbero una promessa sopra il vuoto,
    # e che quindi seguono l'elenco invece di essere stampate sempre: il
    # paragrafo che dice "qui trovi quello che c'e'" e il grafo di Course.
    # Il perche' esteso sta in nota_vuota().
    #
    # `corsi` e non `ordinati`: le due liste hanno gli stessi elementi, quindi
    # per "e' vuota?" sono identiche - ma jsonld() stampa nell'ordine che
    # riceve, e passargli quella ordinata riscriverebbe il @graph di corsi.html
    # senza che sia cambiato un corso. Un diff che non dice niente e' rumore
    # nella cronologia del sito, e su questo repo la cronologia si legge.
    intro = intro_corsi(corsi, prov) if corsi else ''
    faq = blocco_faq(faq_corsi(corsi, dove), 'Domande frequenti')
    dati = _grafo(corsi)

    return f"""<!DOCTYPE html>
<html lang="it">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{G.esc(titolo)}</title>
<meta name="description" content="{G.esc(descr)}">
<meta name="robots" content="{robots}">
<link rel="canonical" href="{url}">
<meta property="og:title" content="{G.esc(titolo)}">
<meta property="og:description" content="{G.esc(descr)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{url}">
<meta property="og:locale" content="it_IT">
<meta property="og:site_name" content="DAOP">
<meta property="og:image" content="{OG_CORSI}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{G.esc(G.trunc(titolo, 60))}">
<meta name="twitter:description" content="{G.esc(G.trunc(descr, 120))}">
<meta name="twitter:image" content="{OG_CORSI}">
<link rel="icon" href="/assets/images/favicon-96.png" type="image/png" sizes="96x96">
<link rel="apple-touch-icon" href="/assets/images/apple-touch-icon.png">
<link rel="preload" href="/assets/fonts/dm-sans-normal-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/assets/css/daop-system.min.css">
<style>{css}{G.GINETTO_CSS}{CSS}</style>
<script src="/assets/js/cookie-consent.js"></script>
<script src="/assets/js/daop-track.js" defer></script>
<script src="/assets/js/locandina.js" defer></script>
{dati}</head>
<body>
{nav}
<main id="contenuto">
<header class="page-hero hero-fascia co-hero" style="--fascia:url(/assets/images/stagioni/corsi-1600.webp);--fascia-m:url(/assets/images/stagioni/corsi-m.webp)">
  <div class="page-hero-inner">
    <div class="co-crumb" role="navigation" aria-label="Percorso">
      {percorso}
    </div>
    <span class="section-label">{G.esc(zona_breve) + ' · ' if zona_breve else ''}Famiglie</span>
    <h1>Corsi per bambini{f' <em>{G.esc(dove)}</em>' if dove else ''}</h1>
    <p>{G.esc(testo_hero(corsi, dove))}</p>{seguici_corsi(corsi, prov)}
  </div>
</header>
<article class="co-wrap">
{avviso}{porte}{intro}{vista}{toolbar(corsi)}
{elenco}
{sezione}
{faq}{blocco_adesione(corsi)}
{G.blocco_ecosistema('corsi')}
  <div class="co-actions">
    <a class="btn btn-teal" href="/eventi.html">Vedi cosa c'è in agenda</a>
  </div>
</article>
{G.blocco_ginetto()}</main>
{foot}
<script>
function toggleMobile(){{var m=document.getElementById('mobile-menu');if(m)m.classList.toggle('open');}}
function closeMobile(){{var m=document.getElementById('mobile-menu');if(m)m.classList.remove('open');}}
</script>
<script>{FILTER_JS}</script>
</body>
</html>
"""


def aggiorna_sitemap(pagine=(), province=(), servizi=False, servizi_prov=()):
    """Il blocco della sitemap: ci sta dentro solo quello che e' in indice.

    `province` (06/10/2026): i file delle pagine provincia IN INDICE, gia'
    filtrati da prov_in_indice() - la stessa funzione che ne scrive il robots,
    quindi le due cose non possono dire il contrario.

    L'invariante vale in tutti e due i versi. In sitemap nessuna URL con robots
    noindex: chiedere a Google di scansionare una pagina per poi dirgli di non
    tenerla e' il modo piu' veloce di far ignorare la sitemap intera. Ma anche
    il contrario: una pagina in indice che la sitemap non annuncia e' uno spazio
    pagato che Google fa fatica a trovare.

    Fino al 28/08/2026 il blocco si spegneva TUTTO con CORSI_IN_INDICE, hub e
    realta' insieme. Aveva senso finche' la decisione era una sola; da quando
    confermata() ha reso la pagina della societa' una decisione SUA, quella riga
    teneva fuori dalla sitemap proprio le pagine confermate, cioe' quelle
    pagate. Restavano raggiungibili dall'hub, che e' "noindex, FOLLOW" e quindi
    i link li fa seguire lo stesso — ma un noindex di lunga durata Google
    finisce per trattarlo come un nofollow, e il giro "confermano, indicizziamo,
    fatturiamo" si sarebbe spento da solo dopo qualche mese senza un errore da
    nessuna parte.

    Adesso l'hub segue CORSI_IN_INDICE e ogni realta' segue la sua cella Stato.
    Il blocco resta UNO: due blocchi vorrebbero dire due marker da tenere
    allineati in sitemap.xml per una distinzione che qui e' gia' una riga di
    codice. Se non ci finisce dentro niente, si toglie."""
    if not os.path.exists(SITEMAP_PATH) or not os.path.exists(PATH):
        return
    import re
    re_via = re.compile(r'  <!-- CORSI:START.*?<!-- CORSI:END -->\n?', re.S)
    oggi = datetime.date.today().isoformat()
    s = open(SITEMAP_PATH, encoding='utf-8').read()
    # L'hub e le pagine delle realta' stanno nello STESSO blocco, ma ci entrano
    # per due ragioni diverse: l'hub perche' la SEZIONE e' in indice, la realta'
    # perche' LEI ha confermato. Sotto, `pagine` sono gia' le sole confermate
    # (scrivi_realta restituisce in_indice, non vive).
    voci = [f"  <url>\n    <loc>{URL}</loc>\n    <lastmod>{oggi}</lastmod>\n"
            f"    <changefreq>weekly</changefreq>\n    <priority>0.8</priority>\n  </url>"]
    if not G.CORSI_IN_INDICE:
        voci = []
    for f in sorted(province):
        voci.append(f"  <url>\n    <loc>{SITE_URL}/{f}</loc>\n"
                    f"    <lastmod>{oggi}</lastmod>\n"
                    f"    <changefreq>weekly</changefreq>\n"
                    f"    <priority>0.7</priority>\n  </url>")
    for f in sorted(pagine):
        voci.append(f"  <url>\n    <loc>{SITE_URL}/{DIR_REALTA}/{f}</loc>\n"
                    f"    <lastmod>{oggi}</lastmod>\n"
                    f"    <changefreq>monthly</changefreq>\n"
                    f"    <priority>0.6</priority>\n  </url>")
    # L'indice dei servizi (13/11/2026): dentro solo quando e' pubblico, cioe'
    # quando scrivi_servizi() gli ha scritto "index" - la stessa invariante.
    if servizi:
        voci.append(f"  <url>\n    <loc>{SITE_URL}/{DIR_SERVIZI}/</loc>\n"
                    f"    <lastmod>{oggi}</lastmod>\n"
                    f"    <changefreq>weekly</changefreq>\n"
                    f"    <priority>0.6</priority>\n  </url>")
    for f in sorted(servizi_prov):
        voci.append(f"  <url>\n    <loc>{SITE_URL}/{f}</loc>\n"
                    f"    <lastmod>{oggi}</lastmod>\n"
                    f"    <changefreq>weekly</changefreq>\n"
                    f"    <priority>0.5</priority>\n  </url>")
    if not voci:
        fuori = re_via.sub('', s)
        if fuori != s:
            open(SITEMAP_PATH, 'w', encoding='utf-8').write(fuori)
        print("[genera_corsi] fuori sitemap: hub noindex e nessuna realta' confermata")
        return
    blocco = ("  <!-- CORSI:START (generato da scripts/genera_corsi.py — non modificare a mano) -->\n"
              + "\n".join(voci) + "\n  <!-- CORSI:END -->")
    re_blocco = re.compile(r'  <!-- CORSI:START.*?<!-- CORSI:END -->', re.S)
    if re_blocco.search(s):
        s = re_blocco.sub(blocco, s)
    else:
        s = s.replace('</urlset>', blocco + '\n</urlset>')
    open(SITEMAP_PATH, 'w', encoding='utf-8').write(s)
    print(f"[genera_corsi] sitemap: {'corsi.html + ' if G.CORSI_IN_INDICE else ''}"
          f"{len(province)} province + "
          f"{len(pagine)} pagine realta' confermate"
          + ('' if G.CORSI_IN_INDICE else " (l'hub e' noindex)"))


def indice_corsi_path():
    """Dove va il conteggio dei corsi per comune. SEGUE `DIR_REALTA`, per la
    stessa ragione di indice_realta_path(): prova_corsi.py sposta la cartella,
    e con lei deve spostarsi il registro, se no i corsi finti finirebbero nei
    link delle schede evento vere."""
    if DIR_REALTA == 'corsi':
        return G.INDICE_CORSI_PATH
    return os.path.join(ROOT, DIR_REALTA, '_corsi-comuni.json')


def scrivi_indice_corsi(corsi):
    """Quanti corsi ci sono in ogni comune e in ogni provincia, per la riga
    «N corsi per bambini a X» in coda alle schede evento (link_corsi() in
    genera_eventi.py). Nata il 14/09/2026 dall'analisi di Giovanni: le schede
    evento fanno il 77% dei clic del sito e da nessuna di loro si arrivava ai
    corsi, se non per le otto che hanno una realta' come organizzatore.

    Il numero e' quello che corsi.html CONSEGNA: la chiave del comune usa lo
    stesso G.slugify(citta) che la card stampa in data-city, e il link porta a
    corsi.html?comune=<slug>, che accende la tendina Comune su quel valore. Una
    riga che promette cinque corsi e ne mostra tre mente su una pagina che chi
    legge non ha ancora aperto.

    Le chiavi dei comuni hanno la forma di data/luoghi-comuni.json (`cn-alba`),
    cosi' dalla scheda si cercano con la stessa ancora dei luoghi.

    Si riscrive SEMPRE, come realta-pagine.json: la verita' e' la lista di
    stanotte, e un comune che perde i suoi corsi deve perdere anche il link.
    Quando il foglio non si legge main() esce prima, e resta il file di ieri."""
    comuni, province = {}, {}
    # I SINGOLI CORSI, dal 18/12/2026, per il riquadro «Corsi per bambini qui
    # vicino» delle schede evento (blocco_corsi_vicini in genera_eventi.py). La
    # riga «N corsi per bambini a X» in coda agli eventi vicini c'era dal 14/09
    # e nei 28 giorni al 16/12 ha preso ZERO clic: un numero in mezzo a dieci
    # link grigi non e' una ragione per toccare, un corso col suo nome si'.
    # `ancora` e' l'id della card (c-<codice>), uguale su corsi.html, sulle
    # pagine provincia e su quella della societa': il link apre la card giusta.
    elenco = []
    for c in corsi:
        p = (c.get('prov') or '').strip().upper()
        if not p:
            continue
        elenco.append({
            'nome': c.get('nome') or '',
            'org': c.get('org') or '',
            'org_slug': slug_realta(c.get('org')),
            'citta': c.get('citta') or '',
            'prov': p,
            'lat': (c.get('lat') or '').strip(),
            'lon': (c.get('lng') or '').strip(),
            'eta': eta_testo(c) or '',
            'ancora': f"c-{G.slugify(c.get('codice') or c.get('nome') or '')}",
        })
        province[p] = province.get(p, 0) + 1
        if not c.get('citta'):
            continue
        slug = G.slugify(c['citta'])
        v = comuni.setdefault(f"{p.lower()}-{slug}",
                              {'nome': c['citta'], 'slug': slug, 'n': 0})
        v['n'] += 1
    with open(indice_corsi_path(), 'w', encoding='utf-8') as fh:
        json.dump({'comuni': comuni, 'province': province, 'corsi': elenco}, fh,
                  ensure_ascii=False, indent=1, sort_keys=True)
        fh.write('\n')


def main():
    corsi = leggi_corsi()
    if corsi is None:
        # Il controllo sta QUI, prima di qualunque scrittura, e non in fondo.
        print("[genera_corsi] foglio non letto: lascio la pagina com'è")
        return 0
    # Le schede delle realta' si leggono DOPO i corsi e usando i loro nomi: e'
    # il filtro che impedisce a un foglio sbagliato di entrare in pagina. Vedi
    # leggi_realta().
    # I singoli corsi spenti escono PRIMA di leggere le realta', e l'ordine non e'
    # decorativo: leggi_realta() cerca le schede dei nomi che trova qui dentro, e
    # raggruppa_per_realta() piu' sotto decide da questa stessa lista quali pagine
    # in corsi/ restano vive. Spegnendo l'ultimo corso di una societa', la societa'
    # esce di scena tutta insieme - scheda e pagina dedicata comprese - invece di
    # restare online come un guscio senza corsi dentro.
    corsi = togli_corsi_spenti(corsi)
    # Quali locandine il bucket ha ancora, prima di stampare qualunque <img>.
    # Sui corsi e' il caso piu' bruciante: fino al 07/09/2026 la pulizia
    # notturna cancellava TUTTE le loro locandine sette giorni dopo il
    # caricamento, e la pagina continuava a mostrarle. Vedi G.scalda_locandine.
    G.scalda_locandine([c.get('loc') for c in corsi])
    realta = leggi_realta({c['org'] for c in corsi})
    # Le realta' in bozza escono di qui, PRIMA di tutto il resto: da questa
    # lista discendono l'elenco, le schede in fondo, le pagine dedicate e il
    # registro. Sta dopo leggi_realta() perche' la cella Stato che lo decide
    # arriva da li'.
    corsi = togli_nascoste(corsi, realta)
    # Le ANTEPRIME escono qui, DOPO le bozze (una societa' in bozza sparisce
    # tutta, anteprime comprese) e PRIMA di contare: da qui in giu' `corsi` e'
    # quello che il sito pubblica, e le anteprime tornano solo per scrivere la
    # pagina della loro societa'. Vedi STATI_ANTEPRIMA.
    corsi, anteprime = separa_anteprime(corsi)
    # I SERVIZI NON SONO CORSI (30/10/2026, Giovanni: «gli ultimi servizi aggiunti
    # a Carezza sono finiti anche nei CORSI»). La colonna Tipo era letta solo dalla
    # pagina della societa' e da /servizi/: corsi.html e le pagine provincia li
    # stampavano fra i corsi, e il conteggio li contava. `tutte` resta per quello
    # che parla della societa' intera (le sue pagine, /servizi/); `corsi`, da qui
    # in giu', e' quello che si conta e che va negli elenchi dei corsi.
    tutte = corsi
    # E i CENTRI (20/11/2026): stanno in centri-*.html, non fra i corsi.
    corsi = [c for c in tutte if _e_corso(c)]
    # Il proprio numero prima di render(), e DOPO il taglio: la riga delle
    # quattro porte lo rilegge, e deve contare i corsi che si vedono davvero.
    G.conteggio_scrivi('corsi', len(corsi))
    scrivi_indice_corsi(corsi)
    css, nav, foot = G._guscio()
    # Le pagine delle realta' PRIMA di corsi.html: render() deve sapere quali
    # esistono per decidere dove manda il link "Organizzatore". Fra le due
    # chiamate la fonte e' la stessa (ha_pagina sulla riga della tab Realta),
    # quindi non possono divergere.
    gruppi = raggruppa_per_realta(tutte + anteprime)
    in_anteprima = {slug_realta(c.get('org') or '') for c in anteprime}
    pagine = scrivi_realta(gruppi, realta, css, nav, foot,
                           in_anteprima=in_anteprima)
    # Le pagine servizi: dalle stesse societa', anteprime comprese. L'indice
    # /servizi/ invece e' dei soli confermati: vedi scrivi_servizi().
    n_servizi, servizi_prov = scrivi_servizi(gruppi, realta, css, nav, foot,
                               anteprime=anteprime)
    conteggi = conta_province(corsi)
    porte = porte_province(conteggi) if CORSI_PER_PROVINCIA else ''
    porte += porta_servizi(n_servizi)
    # Lo legge la fascia della home (blocco_ecosistema in genera_eventi.py), con
    # un giro di ritardo come gli altri conteggi: zero = nessuna porta.
    G.conteggio_scrivi('servizi', n_servizi)
    _scrivi_se_cambia(PATH, FILE,
                      render(corsi, css, nav, foot, realta, porte=porte),
                      len(corsi))
    province = scrivi_province(corsi, conteggi, realta, css, nav, foot)
    aggiorna_sitemap(pagine, province, servizi=bool(n_servizi),
                     servizi_prov=servizi_prov)
    return 0


def _scrivi_se_cambia(path, nome, nuovo, quanti):
    vecchio = open(path, encoding='utf-8').read() if os.path.exists(path) else ''
    if nuovo != vecchio:
        open(path, 'w', encoding='utf-8').write(nuovo)
        print(f"[genera_corsi] {nome} riscritta — {quanti} corsi")
    else:
        print(f"[genera_corsi] {nome} invariata — {quanti} corsi")


def scrivi_province(corsi, conteggi, realta, css, nav, foot):
    """Le /corsi-provincia-<nome>.html, una per provincia del sito. Restituisce
    i nomi dei file IN INDICE, per la sitemap. (06/10/2026)

    TUTTE E TRE, anche quella senza corsi: e' la regola delle stagionali e
    delle sagre-provincia-* - l'URL deve esistere prima per invecchiare, e
    sotto soglia resta fuori indice da solo. Il ramo vuoto (nota_vuota) e'
    scritto e provato dal 02/09 apposta per questo giorno.

    Non si cancella mai niente: le province sono una lista fissa
    (G.PROVINCE_PUBBLICATE), quindi una pagina scritta oggi si riscrive domani.
    Con CORSI_PER_PROVINCIA spento non se ne scrive nessuna, e quelle gia' su
    disco restano come sono (e fuori dalla sitemap): lo stesso "la pagina
    resta online" dell'interruttore della sezione."""
    if not CORSI_PER_PROVINCIA:
        return []
    in_indice = []
    for p in G.PROVINCE_PUBBLICATE:
        suoi = [c for c in corsi if (c.get('prov') or '').strip().upper() == p]
        file = href_corsi_prov(p).lstrip('/')
        _scrivi_se_cambia(os.path.join(ROOT, file), file,
                          render(suoi, css, nav, foot, realta, prov=p,
                                 porte=porte_province(conteggi, qui=p)),
                          len(suoi))
        if prov_in_indice(len(suoi)):
            in_indice.append(file)
    return in_indice


if __name__ == '__main__':
    raise SystemExit(main())
