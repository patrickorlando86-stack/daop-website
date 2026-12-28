#!/usr/bin/env python3
"""
Genera /luoghi.html: l'elenco filtrabile dei posti dove le famiglie ci vanno.

PERCHE' UNA PAGINA SOLA E NON UNA SCHEDA PER LUOGO
--------------------------------------------------
La domanda di partenza era "800 luoghi, faccio 800 schede?". No, e non per
pigrizia: il sitemap ha 270 URL, e 800 pagine su template identico con il nome
del posto scambiato sarebbero i tre quarti del sito fatti delle pagine piu'
deboli che abbiamo. E' la definizione che Google da' dello scaled content abuse,
e la penalizzazione non resta sulle pagine nuove: si porta dietro il dominio,
cioe' eventi.html, che e' la pagina che regge il traffico.

Quindi: **una pagina, tante righe, i filtri**. Esattamente come l'agenda, che di
schede ne tiene 294 in un file solo. Una scheda propria (/luoghi/<slug>.html) la
si scrive quando c'e' qualcosa da dire che sta solo li' - foto nostre, orari
verificati, dov'e' l'ombra ad agosto, dove si cambia il pannolino - e quel
momento coincide quasi sempre con il luogo che diventa premium, perche' e' il
gestore a darci il materiale.

DA DOVE ARRIVANO I LUOGHI
-------------------------
Due sorgenti, e non pesano uguale:

1. **Il catalogo** - il tab "Luoghi" dello stesso foglio Google degli eventi,
   con ripiego su `data/luoghi.json` quando la rete non c'e' (stessa regola di
   genera_eventi.py: senza rete si va avanti con l'istantanea, non ci si ferma).
   E' questo l'elenco vero.

2. **L'agenda** - `data/eventi.json` e `data/storico-comuni.json`. Serve a
   sapere **cosa c'e' in programma** in un posto del catalogo, che e' il dato
   per cui questa pagina non e' una directory come le altre: nessun altro puo'
   scrivere "qui DAOP ha seguito 7 eventi per famiglie, il prossimo e' sabato".

Fuori da AL, AT e CN non si pubblica: il foglio raccoglie anche gite oltre le
tre province, ma la tendina non sa dire "una gita fuori" - vedi
`solo_province_nostre()`.

I posti che stanno SOLO nell'agenda (le piazze e le vie in cui passa una sagra)
entrano come righe proprie soltanto finche' il catalogo e' piccolo - vedi
SOGLIA_CATALOGO. Con 800 luoghi scelti a mano, aggiungerne 170 dedotti da "qui
e' passata una festa" diluirebbe l'elenco invece di arricchirlo, e la domanda
"dove si fanno le cose" ha gia' una pagina migliore: eventi.html.

IL PREMIUM: AGGIUNGE, NON RIORDINA
----------------------------------
La regola editoriale e' la stessa gia' presa su "Adatto Famiglie": un elenco non
si spacca in due quando la separazione smentisce il criterio con cui e' fatto. Se
la riga di chi paga stesse piu' in alto, il resto diventerebbe la serie B di una
selezione che abbiamo fatto noi. Quindi la scheda premium **aggiunge** (foto,
descrizione lunga, orari, contatti) e sta nel suo posto in ordine alfabetico,
dentro il suo comune, come tutte.

L'unico spazio in cui la posizione si compra e' il riquadro "Sponsorizzati" in
cima (fino all'11/09/2026 si chiamava "In evidenza"), che e' separato, dichiarato,
segue i filtri di chi cerca e non toglie la riga dall'elenco. Ed e' anche un
obbligo, non una scelta di stile: art. 22 comma 4-bis del Codice del consumo -
in una lista ricercabile i parametri di ordinamento vanno dichiarati, e omettere
che una posizione e' stata pagata sta nella lista nera delle pratiche ingannevoli
"in ogni caso". Da qui il blocco #come-ordiniamo, che non e' decorativo.

"Consigliato DAOP" e' un'altra cosa e non si compra: e' il giudizio nostro, lo
stesso flag che gia' esiste in agenda. Le due pillole restano distinte apposta.

Uso:
    python3 scripts/genera_luoghi.py        # funziona offline, DOPO genera_eventi.py
"""
import os
import re
import io
import csv
import json
import datetime
import collections
import html
import urllib.request
import urllib.parse

import genera_eventi as G

ROOT = G.ROOT
OUT_PATH = os.path.join(ROOT, "luoghi.html")
JSON_PATH = os.path.join(ROOT, "data", "luoghi.json")
INDICE_COMUNI = G.INDICE_LUOGHI_PATH
EVENTI_JSON = G.JSON_PATH
STORICO_JSON = os.path.join(ROOT, "data", "storico-comuni.json")
SITEMAP_PATH = G.SITEMAP_PATH

PAGE_URL = f"{G.SITE_URL}/luoghi.html"
# L'EXPORT, non gviz (20/11/2026), come genera_eventi dal 31/08 e come l'app da
# sempre. gviz decide UN TIPO per colonna e restituisce VUOTE le celle dell'altro:
# CODICE, CAP, Eta_min ed Eta_max sono numeri su quasi tutte le righe, e i luoghi
# nuovi scritti come testo (5355-5405) uscivano dal sito senza codice, CAP ed
# eta' - 12 CODICE, 15 CAP, 15 Eta_min e 14 Eta_max su 1115 righe. L'export da'
# le celle come si vedono. La sua trappola sono i FILTRI del foglio: vedi il
# controllo in leggi_catalogo().
LUOGHI_GID = "668165408"
DEFAULT_CSV = (f"https://docs.google.com/spreadsheets/d/{G.SHEET_ID}"
               f"/export?format=csv&gid={LUOGHI_GID}")
SUPABASE_FOTO = "https://aaseyjdsldgjerjqlumu.supabase.co"

# Le miniature delle foto (26/12/2026). Il log di Supabase diceva che un terzo
# della banda erano i BOT che scaricavano le foto dei luoghi: per una persona la
# riga chiusa non chiede niente, ma l'indirizzo sta nell'HTML e un bot lo segue.
# Stessa cura delle locandine: in pagina va la miniatura in git, servita da
# GitHub Pages. Le fa genera_miniature.py; in una cartella a parte, perche' i
# nomi (`2019`, `comune-valenza`) non sono quelli delle locandine.
BUCKET_FOTO = SUPABASE_FOTO + "/storage/v1/object/public/luoghi-foto/"
MINI_FOTO_DIR = os.path.join(G.MINIATURE_DIR, "luoghi")
MINI_FOTO_HREF = G.MINIATURE_HREF + "/luoghi"


def nome_mini_foto(url):
    """Il nome della miniatura di una foto del bucket, '' se non e' nostra."""
    url = (url or '').strip()
    if not url.startswith(BUCKET_FOTO):
        return ''
    nome = urllib.parse.unquote(url[len(BUCKET_FOTO):].split('?')[0])
    return os.path.splitext(os.path.basename(nome))[0] + '.webp'


def foto_mini(url):
    """La miniatura se c'e' su disco, se no la foto com'e' (come loc_path)."""
    m = nome_mini_foto(url)
    if m and os.path.exists(os.path.join(MINI_FOTO_DIR, m)):
        return f"{MINI_FOTO_HREF}/{urllib.parse.quote(m)}"
    return url

# Quanti eventi passati bastano perche' un posto della sola agenda entri in
# elenco (cioe' solo quando il catalogo non c'e' per niente). A 1 entrerebbero
# anche le vie in cui e' passata una sfilata una volta: sono indirizzi, non
# luoghi dove si va.
MIN_EVENTI_AGENDA = 2

# Le categorie del foglio, indovinate dal nome. Serve SOLO ai luoghi dedotti
# dall'agenda, che una categoria non ce l'hanno: si riusano gli stessi slug del
# catalogo, cosi' colori, icone e filtro restano una cosa sola invece di due
# tassonomie da tenere allineate. Prima parola che vince, in quest'ordine.
INDOVINA_CAT = [
    ('acqua-mare', ('piscina', 'lido', 'spiaggia', 'lago', 'bagni ')),
    ('cultura-istruzione', ('museo', 'biblioteca', 'teatro', 'palazzo', 'castello',
                            'rocca', 'chiesa', 'santuario', 'oratorio', 'chiostro',
                            'villa ', 'cinema', 'auditorium', 'pinacoteca', 'torre ')),
    ('natura-aria-aperta', ('parco', 'giardin', 'bosco', 'sentiero', 'oasi',
                            'area verde', 'pineta', 'riserva')),
    ('fattorie-didattiche', ('fattoria', 'cascina', 'agrituris', 'azienda agricola',
                             'maneggio', 'centro equestre')),
    ('sport', ('campo', 'palestra', 'stadio', 'centro sportivo', 'polisportiv',
               'bocciofil', 'tennis', 'pista', 'palazzetto', 'sferisterio')),
    ('divertimento-avventura', ('luna park', 'area giochi', 'area feste', 'pro loco',
                                'circolo', 'ludoteca')),
]


def indovina_categoria(nome):
    n = ' ' + (nome or '').lower() + ' '
    for slug, chiavi in INDOVINA_CAT:
        if any(k in n for k in chiavi):
            return slug
    return 'altro'

NON_LUOGHI = re.compile(
    r'^(centro citt|centro storico|vie del (paese|centro)|vie e piazze|'
    r'varie (sedi|location)|tutto il paese|piu\' sedi|da definire|'
    r'sede da definire|vari luoghi|in paese|stand gastronomic|'
    r'sede della manifestazione)', re.I)
FRAZIONE = re.compile(r'\bfraz(\.|ione\b)', re.I)


# ── Le colonne del tab "Luoghi" ──────────────────────────────────────────────
#
# I nomi sono tollerati in piu' grafie perche' il foglio lo scrivono due persone
# e perche' una colonna rinominata non deve far uscire una pagina monca in
# silenzio. La prima grafia e' quella vera del foglio al 12/08/2026.
#
# Passaporto* e CircuitoNome si leggono ma NON si stampano: sono un'altra
# funzione (il passaporto dell'Esploratore), oggi vuota su tutte le righe, e
# inventarle un'interfaccia qui vorrebbe dire indovinare come funziona.
COLONNE = {
    'codice': ('codice', 'id'),
    'nome': ('nome', 'luogo', 'denominazione'),
    'icona': ('icona', 'emoji'),
    'categoria': ('categoria', 'tipo', 'tipologia'),
    'servizi': ('servizi', 'attività', 'attivita'),
    'tag': ('tag', 'tags', 'etichette'),
    'indirizzo': ('indirizzo', 'via', 'indirizzo completo'),
    'comune': ('città', 'citta', 'comune', 'paese'),
    'cap': ('cap',),
    'prov': ('provincia', 'prov', 'sigla'),
    'regione': ('regione',),
    'descr': ('descrizione', 'descr'),
    'descr_premium': ('descrizione premium',),
    'lat': ('lat', 'latitudine'),
    'lon': ('lng', 'lon', 'longitudine'),
    'premium': ('premium',),
    'premium_dal': ('premium_dal', 'premium dal'),
    'premium_al': ('premium_al', 'premium al', 'premium fino al', 'scadenza premium'),
    'consigliato': ('consigliato daop', 'consigliato'),
    'evidenza': ('in evidenza', 'evidenza', 'vetrina'),
    'gratuito': ('gratuito', 'gratis'),
    'passaporto': ('passaportoesploratore', 'passaporto esploratore'),
    'passaporto_codice': ('codicepassaporto', 'codice passaporto'),
    'passaporto_demo': ('passaportodemo', 'passaporto demo'),
    'circuito': ('circuitonome', 'circuito'),
    'orari': ('orari', 'orario', 'apertura'),
    'prezzo': ('prezzo', 'costo', 'ingresso'),
    'sito': ('website', 'sito', 'sito web', 'link'),
    'tel': ('telefono', 'tel'),
    'email': ('email', 'mail'),
    'foto1': ('foto_1', 'foto 1', 'foto'),
    'foto2': ('foto_2', 'foto 2'),
    'foto3': ('foto_3', 'foto 3'),
    'foto4': ('foto_4', 'foto 4'),
    'foto5': ('foto_5', 'foto 5'),
    'eta_min': ('eta_min', 'età min', 'eta min'),
    'eta_max': ('eta_max', 'età max', 'eta max'),
    # Dal 02/09/2026, in fondo al foglio. `place_id` non si legge qui: e' un
    # dato per riprendere la foto, non da stampare.
    'foto_autore': ('fotoautore', 'foto autore', 'autore foto'),
    'foto_licenza': ('fotolicenza', 'foto licenza', 'licenza foto'),
    # Dal 02/10/2026, colonna AN: meta / sede / servizio (vedi solo_mete()).
    'ruolo': ('ruolo',),
}


def _norm_head(s):
    return re.sub(r"\s+", " ", (s or '').strip().lower())


def si(v):
    return str(v or '').strip().lower() in ('si', 'sì', 'x', 'true', '1', 'vero')


# ── Il credito della foto ────────────────────────────────────────────────────
#
# Le foto dei luoghi vengono da DUE fonti, e tutt'e due chiedono il credito:
#
#   - Google PLACES (712 righe). I termini chiedono due cose: non conservarle
#     (noi le ri-ospitiamo: e' una scelta presa il 02/09, scritta nel TODO come
#     esposizione nota) e **citare l'autore accanto alla foto**. Questa e' la
#     seconda, e non ha zone grigie: vale dovunque la foto sia ospitata.
#   - Wikimedia COMMONS (203 righe): sono le `comune-<paese>.jpg`, la foto
#     rappresentativa del paese. Licenza pulita non vuol dire licenza libera:
#     Creative Commons vuole autore, licenza e un link al materiale.
#
# Le due fonti passano per le STESSE colonne (`FotoAutore` e, dal 02/09 sera,
# `FotoLicenza`) e si distinguono da sole: la licenza ce l'ha solo Commons, e
# l'host del link dice da dove viene la foto. Non c'e' una colonna "fonte" e non
# serve - un dato in piu' da tenere allineato a mano e' un dato in piu' che si
# sfasa.
#
# Quelle colonne contengono HTML SCRITTO DA TERZI, per esempio:
#   <a href="https://maps.google.com/maps/contrib/1034.../">Mario Rossi</a>
#   <a href="https://commons.wikimedia.org/wiki/File:Canelli.jpg">Phyrexian</a>
# Metterlo in pagina cosi' com'e' vorrebbe dire far scrivere HTML nel sito a
# una terza parte, dentro una stringa che passa per un foglio Google che
# scrivono in due persone. Quindi NON si stampa: si smonta, si tiene solo cio'
# che serve (nome e link), e il tag lo scriviamo noi.
#
# Il link si conserva quando c'e' - Google chiede che l'attribuzione resti
# cliccabile, e Creative Commons vuole il link al materiale - ma solo verso gli
# host che ci aspettiamo. Un href altrove e' un dato che non ci aspettiamo, e in
# quel caso resta il solo nome: citare l'autore senza link e' comunque meglio
# che non citarlo.
_RE_A = re.compile(r'<a\s[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>',
                   re.I | re.S)
_HOST_GOOGLE = re.compile(r'^(?:[a-z0-9-]+\.)*google\.com$', re.I)
_HOST_COMMONS = re.compile(r'^(?:[a-z0-9-]+\.)*wikimedia\.org$', re.I)
# La terza fonte (14/11/2026): le foto pubblicate dai Comuni sui loro siti, che
# nelle note legali le rilasciano in CC BY 4.0. Il dominio di un Comune ha una
# forma sola, `comune.<nome>.<provincia>.it`, ed e' riservato ai Comuni: e' per
# questo che puo' stare in una whitelist senza elencarli uno per uno.
_HOST_COMUNE = re.compile(r'^(?:[a-z0-9-]+\.)*comune\.[a-z0-9-]+\.[a-z]{2}\.it$', re.I)
# Solo per la colonna della licenza: li' l'unico link sensato e' il testo della
# licenza, che sta su creativecommons.org.
_HOST_LICENZA = re.compile(r'^(?:[a-z0-9-]+\.)*creativecommons\.org$', re.I)


def _smonta(grezzo, host_ok):
    """Da HTML di terzi a (testo, link) ripuliti. Senza testo torna ('', '')."""
    grezzo = (grezzo or '').strip()
    if not grezzo:
        return '', ''
    m = _RE_A.search(grezzo)
    if m:
        href, testo = m.group(1).strip(), m.group(2)
    else:
        # Capita che la colonna contenga il solo nome (riempita a mano, o un
        # domani in cui Google cambia formato): non e' un errore.
        href, testo = '', grezzo
    nome = html.unescape(re.sub(r'<[^>]+>', '', testo)).strip()
    nome = re.sub(r'\s+', ' ', nome)
    if not nome:
        return '', ''
    link = ''
    if href:
        href = html.unescape(href)
        try:
            u = urllib.parse.urlparse(href)
        except ValueError:
            u = None
        if u and u.scheme in ('http', 'https') and host_ok(u.hostname or ''):
            link = href
    return nome, link


def credito_foto(grezzo):
    """Da HTML dell'autore a (nome, link) ripuliti. Senza nome torna ('', '').

    Il nome e' l'unica cosa obbligatoria: se il link non e' di una fonte che
    conosciamo si cita l'autore e basta, perche' non citarlo affatto e' l'unico
    esito sbagliato.
    """
    return _smonta(grezzo, lambda h: bool(_HOST_GOOGLE.match(h) or
                                          _HOST_COMMONS.match(h) or
                                          _HOST_COMUNE.match(h)))


def licenza_foto(grezzo):
    """Da HTML della licenza a (nome, link). ('', '') per le foto di Places.

    Public domain e CC0 arrivano senza link: su Commons non hanno un
    `LicenseUrl`, e non c'e' un testo da linkare. Resta il solo nome, che e'
    esatto.
    """
    return _smonta(grezzo, lambda h: bool(_HOST_LICENZA.match(h)))


def fonte_foto(link_autore):
    """Da dove viene la foto, letto dall'host del link dell'autore.

    Senza link resta "Google Maps": e' la fonte delle righe vecchie riempite a
    mano, e le righe di Commons il link ce l'hanno sempre (glielo mettiamo noi,
    ed e' la pagina del file).

    Per una foto del sito di un Comune torna '': l'autore scritto e' gia' il
    Comune, e aggiungere "Google Maps" attribuirebbe la foto a chi non l'ha mai
    avuta. Chi chiama non scrive niente al posto della fonte.
    """
    if link_autore and 'wikimedia.org' in (link_autore or ''):
        return 'Wikimedia Commons'
    if link_autore:
        try:
            host = urllib.parse.urlparse(link_autore).hostname or ''
        except ValueError:
            host = ''
        if _HOST_COMUNE.match(host):
            return ''
    return 'Google Maps'


def html_credito_foto(grezzo, licenza_grezza=''):
    """Il paragrafo da mettere SOTTO la foto, o '' se l'autore non lo sappiamo.

    Vuoto resta il caso delle 51 righe di Places senza credito e di ogni riga
    nuova finche' il generatore non l'ha riempita: meglio niente che un "autore
    sconosciuto" scritto sotto ogni foto del sito.
    """
    nome, link = credito_foto(grezzo)
    if not nome:
        return ''
    chi = (f'<a href="{G.esc(link)}" target="_blank" rel="noopener nofollow">'
           f'{G.esc(nome)}</a>') if link else G.esc(nome)
    pezzi = [chi]
    lic, lic_link = licenza_foto(licenza_grezza)
    if lic:
        pezzi.append(f'<a href="{G.esc(lic_link)}" target="_blank" '
                     f'rel="noopener nofollow">{G.esc(lic)}</a>'
                     if lic_link else G.esc(lic))
    fonte = fonte_foto(link)
    if fonte:
        pezzi.append(fonte)
    return f'<p class="lg-credito">Foto: {" · ".join(pezzi)}</p>'


# ── La tassonomia ────────────────────────────────────────────────────────────
#
# Le categorie del foglio sono gerarchiche e scritte col separatore "›":
# "Sport › Arti marziali", "Cultura & Istruzione › Biblioteche". Il primo
# livello regge il filtro e il colore, il secondo si scrive in riga - ed e'
# quello che dice davvero cos'e' il posto ("Arti marziali" vale piu' di "Sport").
#
# NON si tiene un elenco fisso di categorie: il foglio ne aggiungera' altre e un
# elenco scritto a mano resterebbe indietro senza che nessuno se ne accorga.
# Colori e icone hanno un ripiego deterministico per le sconosciute, cosi' una
# categoria nuova esce colorata e distinta invece che grigia.
SEP_CAT = '›'

COLORI_NOTI = {
    'sport': ('#e8954a', 'rgba(232,149,74,0.15)', '#a75b15'),
    'cultura-istruzione': ('#6c63a6', 'rgba(108,99,166,0.14)', '#5c5493'),
    'fattorie-didattiche': ('#5c9a4a', 'rgba(92,154,74,0.14)', '#487a3a'),
    'acqua-mare': ('#3d8fc4', 'rgba(61,143,196,0.14)', '#2f7099'),
    'divertimento-avventura': ('#c9a227', 'rgba(201,162,39,0.16)', '#846a1a'),
    'servizi-per-bambini-famiglie': ('#6ba5a8', 'rgba(107,165,168,0.16)', '#467477'),
    'natura-aria-aperta': ('#188663', 'rgba(24,134,99,0.14)', '#146c51'),
    'mangiare': ('#c2704f', 'rgba(194,112,79,0.15)', '#96543a'),
    'altro': ('#7e8c99', 'rgba(126,140,153,0.16)', '#606d7a'),
}
# Ripiego per le categorie che il foglio aggiungera' dopo di noi. Non e' casuale:
# si sceglie con la somma dei caratteri dello slug, quindi la stessa categoria
# prende sempre lo stesso colore e il CSS non balla da una run all'altra.
PALETTE = [
    ('#a9793f', 'rgba(169,121,63,0.15)', '#8a6132'),
    ('#8a7f9b', 'rgba(138,127,155,0.16)', '#6f6580'),
    ('#4a90b9', 'rgba(74,144,185,0.14)', '#397293'),
    ('#b06a86', 'rgba(176,106,134,0.15)', '#8d5069'),
    ('#7d9a3c', 'rgba(125,154,60,0.15)', '#5f7630'),
]

ICONE_NOTE = {
    'sport': '⚽', 'cultura-istruzione': '📚', 'fattorie-didattiche': '🐮',
    'acqua-mare': '🌊', 'divertimento-avventura': '🎡',
    'servizi-per-bambini-famiglie': '👶', 'natura-aria-aperta': '🌳',
    'mangiare': '🍽️',
}


def spacca_categoria(testo):
    """(primo livello, secondo livello) dalla stringa del foglio."""
    t = (testo or '').replace('>', SEP_CAT)
    pezzi = [p.strip() for p in t.split(SEP_CAT) if p.strip()]
    if not pezzi:
        return ('Altro', '')
    return (pezzi[0], pezzi[1] if len(pezzi) > 1 else '')


def colore_cat(slug):
    if slug in COLORI_NOTI:
        return COLORI_NOTI[slug]
    return PALETTE[sum(map(ord, slug)) % len(PALETTE)]


def etichetta_filtro(primo):
    """Il nome corto della categoria, per la tendina.

    Chrome dimensiona una <select> sull'opzione PIU' LUNGA, non su quella
    scelta: con "Servizi per Bambini & Famiglie" dentro, la tendina da sola
    chiedeva mezzo schermo del telefono. In riga il nome resta per esteso -
    li' descrive un posto e ci sta."""
    t = (primo or '').split(' & ')[0].split(' per ')[0].strip()
    if len(t) > 14 and ' ' in t:
        t = t.split()[0]
    return t or 'Altro'


# ── "Se piove" ───────────────────────────────────────────────────────────────
#
# Non c'e' una colonna: sta dentro Tag, che e' una stringa a trattini scritta a
# mano ("biblioteca-...-al-coperto-tutto-anno", "fattoria-...-parcheggio-all-aperto").
# L'ordine dei controlli conta: "all-aperto" contiene "aperto" e
# "parcheggio-coperto" contiene "coperto", quindi si guarda prima la forma piu'
# lunga e piu' specifica.
RIPARO_DA_CAT = {
    'cultura-istruzione': 'chiuso', 'servizi-per-bambini-famiglie': 'chiuso',
    'fattorie-didattiche': 'aperto', 'natura-aria-aperta': 'aperto',
}


def riparo_da_tag(tag, primo_slug):
    # Spazi e virgole valgono come trattini, e "coperta"/"coperti" come
    # "coperto" (02/10/2026): 38 Tag scritti "parco aperto bambini" e tre
    # "piscina-coperta" non dicevano niente. Fra trattini, cosi' "scoperta" no.
    t = re.sub(r'[\s,;]+', '-', (tag or '').strip().lower())
    chiuso = 'meteo-pioggia' in t or bool(re.search(r'(^|-)copert[oaie](-|$)', t))
    aperto = 'all-aperto' in t or bool(re.search(r'(^|-)aperto(-|$)', t))
    # Tutt'e due nel Tag vuol dire tutt'e due (02/10/2026): un oratorio con
    # salone e campetto. Prima vinceva "coperto", e le 12 righe che lo dicevano
    # uscivano «Al chiuso». Il modulo «Correggi i dati» del downloader scrive
    # proprio cosi' la sua terza voce, e la regola gemella sta la' in
    # riparo_del_tag (daop_pipeline.py): vanno tenute uguali.
    if chiuso and aperto:
        return 'misto'
    if chiuso:
        return 'chiuso'
    if aperto:
        return 'aperto'
    # Senza indizi si va per categoria, e nel dubbio "misto": un misto compare
    # in tutte e due le risposte del filtro, quindi sbagliare qui nasconde meno
    # di quanto nasconderebbe scegliere.
    return RIPARO_DA_CAT.get(primo_slug, 'misto')


# Le poche etichette pratiche che vale la pena tirare fuori dal campo Tag. Il
# Tag e' lungo e ripete quello che Servizi dice meglio: qui si tiene solo quello
# che Servizi NON dice - il parcheggio, il passeggino, i cani, la prenotazione.
# Cioe' le cose che fanno decidere se partire.
#
# "carrozzina" e' il PASSEGGINO, "disabili" la SEDIA A ROTELLE (02/10/2026):
# scritte "Passa la carrozzina" e "Accessibile", il partner ha chiesto quale
# delle due fosse - e una famiglia che legge la pastiglia ha lo stesso dubbio
# senza nessuno a cui chiederlo. Le stesse parole del modulo «Correggi i dati»
# (TAG_MODULO_LUOGO nel downloader): chi spunta e chi legge vedono la stessa frase.
ETICHETTE_TAG = {
    'meteo-pioggia': 'Va bene se piove',
    'carrozzina': 'Ci passa il passeggino',
    'disabili': 'Accessibile in sedia a rotelle',
    'parcheggio': 'Parcheggio',
    'cani-ammessi': 'Cani ammessi',
    'prenotazione': 'Su prenotazione',
    'senza-glutine': 'Senza glutine',
    'compleanno': 'Feste di compleanno',
    'centri-estivi': 'Centri estivi',
    'picnic': 'Picnic',
}


# La torta della pillola «Feste di compleanno» (Lucide "cake", ISC, la stessa
# famiglia dello sprite). Scritta per esteso perche' luoghi.html non ha lo
# sprite inline: <use href> disegnerebbe il vuoto.
TORTA_SVG = ('<svg viewBox="0 0 24 24" width="11" height="11" fill="none" '
             'stroke="currentColor" stroke-width="2.4" stroke-linecap="round" '
             'stroke-linejoin="round" aria-hidden="true">'
             '<path d="M20 21v-8a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8"/>'
             '<path d="M4 16s.5-1 2-1 2.5 2 4 2 2.5-2 4-2 2.5 2 4 2 2-1 2-1"/>'
             '<path d="M2 21h20"/><path d="M7 8v3"/><path d="M12 8v3"/>'
             '<path d="M17 8v3"/></svg>')


def fa_feste(tag):
    """Il posto fa feste di compleanno: la parola `compleanno` nel Tag.

    Il Tag e non i Servizi, e non e' pignoleria: e' la casella che Giovanni
    accende e spegne dal modulo «Correggi i dati» (TAG_MODULO_LUOGO nel
    downloader). Due sorgenti per la stessa pillola si contraddirebbero alla
    prima correzione."""
    return ETICHETTE_TAG['compleanno'] in servizi_pratici(tag)


def servizi_pratici(tag):
    t = (tag or '').lower()
    return [testo for chiave, testo in ETICHETTE_TAG.items() if chiave in t]


def stesso_posto(a, b):
    """Due righe di catalogo con lo stesso nome nello stesso comune sono lo
    STESSO posto solo quando lo dicono i dati: indirizzo e coordinate uguali.
    Il nome da solo non basta e non e' un dettaglio - ad Alessandria ci sono
    due Gelateria Soban a un chilometro l'una dall'altra."""
    def via(d):
        return re.sub(r'[^a-z0-9]+', ' ', (d.get('indirizzo') or '').lower()).strip()
    def punto(d):
        return ((d.get('lat') or '').strip(), (d.get('lon') or '').strip())
    return (via(a) and via(a) == via(b)
            and punto(a) != ('', '') and punto(a) == punto(b))


def _elenca(righe):
    return ", ".join(f"{d.get('codice') or '?'} {d['nome']} ({d['comune']})"
                     for d in sorted(righe, key=lambda x: str(x.get('codice'))))


def _key(nome, comune):
    """Chiave di fusione fra catalogo e agenda.

    Sta tutta nel normalizzare: nel foglio eventi lo stesso posto si scrive
    "P.zza Garibaldi", "Piazza Garibaldi" e "piazza garibaldi" nella stessa
    settimana, e senza questo passaggio uscirebbero tre righe."""
    t = (nome or '').lower()
    t = t.replace("p.zza", "piazza").replace("p.za", "piazza").replace("pza ", "piazza ")
    t = t.replace("v.le", "viale").replace("c.so", "corso").replace("s.", "san ")
    t = re.sub(r"[^a-z0-9]+", " ", t).strip()
    # Le sigle puntate si riattaccano: "A.S.D. Karate" e "ASD Karate" sono lo
    # stesso posto, e senza questo passaggio sono due righe.
    t = re.sub(r"\b(?:[a-z] )+[a-z]\b", lambda m: m.group(0).replace(" ", ""), t)
    return f"{t}|{G.slugify(comune or '')}"


# Le parole che non dicono QUALE posto: articoli, preposizioni, e il nome del
# comune, che sta gia' nella chiave.
_VUOTE = frozenset('di del della dello dei degli delle da dal d de la il lo l '
                   'i gli le e ed a al alla in san s'.split())


def _parole_posto(nome, comune):
    c = set(G.slugify(comune or '').split('-'))
    return [w for w in _key(nome, '').split('|')[0].split()
            if w not in _VUOTE and w not in c]


def aggancia_per_nome(a, candidati):
    """La riga di catalogo a cui appartiene un luogo dell'agenda scritto in
    un altro modo, o None.

    Nel foglio eventi il luogo lo scrive chi legge la locandina, e la stessa
    biblioteca di Boves e' «Biblioteca Civica del Ricetto», «Biblioteca del
    Ricetto» e «Biblioteca di Boves», mentre nel catalogo e' «Biblioteca civica
    del Ricetto di Boves». Con la sola chiave esatta i suoi undici eventi in
    programma non arrivavano alla sua riga (Patrick, 06/11/2026). A Bra
    funzionava solo perche' i due nomi erano identici.

    Lo stesso posto quando, tolti articoli e nome del comune, le parole di un
    nome stanno tutte nell'altro E cominciano con la stessa (il tipo di posto:
    «Biblioteca», «Museo», «Teatro»). La prima parola tiene fuori «Piazza
    Italia» dentro «Bar Piazza Italia». E deve esserci UN candidato solo nel
    comune: con due non si sceglie. Le coordinate non si usano: molte righe
    dell'agenda hanno quelle del centro del comune, e ad Asti due gelaterie le
    condividono con un museo."""
    pa = _parole_posto(a['nome'], a['comune'])
    if not pa:
        return None
    presi = []
    for c in candidati:
        pc = _parole_posto(c['nome'], c['comune'])
        if not pc or pc[0] != pa[0]:
            continue
        corto, lungo = (pa, pc) if len(pa) <= len(pc) else (pc, pa)
        if set(corto) <= set(lungo):
            presi.append(c)
    if len(presi) > 1:
        print(f"[genera_luoghi] luogo dell'agenda ambiguo, non agganciato: "
              f"{a['nome']} ({a['comune']}) -> " + _elenca(presi))
        return None
    return presi[0] if presi else None


def prossimi_di(riga, righe, agenda):
    """Gli eventi in programma di UNA riga che non sta nell'elenco (uno
    sponsorizzato fuori lista, vedi pagine_luoghi.candidati), con le stesse
    regole di unisci(): prima la chiave esatta, poi il nome. `righe` sono le
    righe del catalogo fra cui il nome deve essere l'unico candidato."""
    com = G.slugify(riga['comune'])
    vicini = [r for r in righe if G.slugify(r['comune']) == com]
    chiavi = {_key(r['nome'], r['comune']) for r in vicini}
    mia = _key(riga['nome'], riga['comune'])
    out, visti = [], set()
    for k, a in agenda.items():
        if G.slugify(a['comune']) != com:
            continue
        if k == mia or (k not in chiavi and aggancia_per_nome(a, vicini) is riga):
            for p in a['prossimi']:
                if (p['href'], p['d']) not in visti:
                    visti.add((p['href'], p['d']))
                    out.append(p)
    return sorted(out, key=lambda p: p['d'])


def _alfabetico(s):
    """La chiave con cui si ordina, cioe' l'ordine alfabetico come lo legge una
    persona: senza accenti e senza punteggiatura, non con i trattini di slugify.

    Non e' un dettaglio da niente: slugify trasforma "A.S.D." in "a-s-d" e il
    trattino viene prima di ogni lettera, quindi l'elenco usciva in un ordine
    che a chi legge sembra sbagliato. E l'ordine alfabetico qui e' una promessa
    scritta in #come-ordiniamo, non una preferenza."""
    t = (s or '').lower()
    for a, b in (('à', 'a'), ('á', 'a'), ('è', 'e'), ('é', 'e'), ('ì', 'i'),
                 ('í', 'i'), ('ò', 'o'), ('ó', 'o'), ('ù', 'u'), ('ú', 'u')):
        t = t.replace(a, b)
    return re.sub(r"[^a-z0-9 ]", "", t)


# ── I nomi ───────────────────────────────────────────────────────────────────
#
# Nel foglio 126 nomi su 823 sono scritti TUTTI IN MAIUSCOLO, e in elenco
# stonano: "SCUOLA PARITARIA SACRO CUORE" sopra "Studio Danza My Balance" sembra
# un errore o un grido. Si normalizzano quelli, e SOLO quelli - un nome che ha
# gia' una minuscola e' scritto come lo vuole chi lo porta ("ToBE Together",
# "iPlay"), e riscriverlo sarebbe peggio del disordine.
#
# Non si sceglie il minuscolo (sui nomi propri e' sbagliato) e non si sceglie il
# maiuscolo (urla, e a Ctrl+F non cambia niente): si sceglie la maiuscola per
# parola, che e' come sono gia' scritti gli altri 697.

# Parole che restano minuscole quando non aprono il nome.
MINUSCOLE = {
    'di', 'da', 'de', 'del', 'dello', 'della', 'dei', 'degli', 'delle', 'dal',
    'dalla', 'dallo', 'dai', 'e', 'ed', 'il', 'lo', 'la', 'i', 'gli', 'le',
    'un', 'una', 'in', 'con', 'su', 'per', 'tra', 'fra', 'a', 'al', 'allo',
    'alla', 'ai', 'agli', 'alle', 'sul', 'sulla', 'che', 'non', 'nel', 'nella',
    'ad', 'od', 'o',
}
# Sigle che restano come sono. Il controllo automatico (parola corta senza
# vocali) prende SSD, MTB, SMS ma non ASD o SPA, che una vocale ce l'hanno.
ACRONIMI = {
    'ASD', 'SSD', 'ARL', 'SRL', 'SNC', 'SAS', 'SPA', 'MTB', 'GAG', 'SOMS',
    'SMS', 'CISA', 'FC', 'AC', 'US', 'AS', 'CAI', 'AVIS', 'CRI', 'GS', 'PGS',
    'CSI', 'UISP', 'ACLI', 'ARCI', 'ONLUS', 'APS', 'ODV', 'ANFFAS', 'AICS',
    'CONI', 'ANA', 'AIDO', 'TV', 'DJ', 'BB', 'SC', 'AC.', 'PMI', 'ITIS', 'IIS',
    'IC', 'IPSIA', 'CFP', 'CPIA', 'ATL', 'PRO',
}
# Numeri romani VERI, non "una parola fatta di I V X L C": con la forma larga
# anche "IL" passava per numero romano e restava maiuscolo in mezzo ai nomi.
ROMANI = re.compile(r'^(?=[IVXLCDM])M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})'
                    r'(IX|IV|V?I{0,3})[°ªº]?$')
# Forme elise che nel foglio hanno perso l'apostrofo ("SCUOLA DELL INFANZIA").
# Sono tutte parole che in italiano NON esistono da sole, quindi riattaccarle
# non puo' essere sbagliato.
ELISE = {'l', 'd', 'c', 'dell', 'all', 'nell', 'dall', 'sull', 'quell', 'un',
         'sant', 'grand', 'bell', 'anch'}


def _e_sigla(p):
    """Sigle da lasciare come sono: quelle elencate, quelle puntate (A.S.D.) e
    quelle corte senza vocali (SSD, MTB, SMS)."""
    if not p:
        return False
    nudo = p.strip('.,;:()«»"\'')
    return bool(nudo.upper() in ACRONIMI or '.' in p[:-1]
                or (2 <= len(nudo) <= 5 and not re.search(r'[AEIOUaeiou]', nudo)))


def _parola(p, prima):
    if not p:
        return p
    nudo = p.strip('.,;:()«»"\'')
    # Le parole comuni si controllano PRIMA dei numeri romani, perche' in
    # numeri romani "DI" vale 501 e "MI" 1001: senza questa riga usciva
    # "Il Giardino DI Peter Pan".
    if not prima and p.lower() in MINUSCOLE:
        return p.lower()
    if _e_sigla(p) or ROMANI.match(nudo):
        return p
    b = p.lower()
    if not prima and b in MINUSCOLE:
        return b
    # L'apostrofo gia' presente: "DELL'INFANZIA" e' un articolo eliso attaccato a
    # un nome, quindi vanno trattate come due parole - se no usciva
    # "Dell'infanzia", con la maiuscola sull'articolo e la minuscola sul nome.
    if "'" in b:
        testa, _, coda = b.partition("'")
        if testa in ELISE and coda:
            return (testa.capitalize() if prima else testa) + "'" + _alza(coda)
    # Il trattino: si alza solo la prima parte ("Micro-nidi", non "Micro-Nidi").
    return _alza(b)


def _alza(b):
    """Maiuscola alla prima LETTERA, non al primo carattere: un nome che comincia
    con un trattino o una virgoletta resterebbe tutto minuscolo."""
    for i, c in enumerate(b):
        if c.isalpha():
            return b[:i] + c.upper() + b[i + 1:]
    return b


def pulisci_nome(nome):
    """Spazi normalizzati sempre; maiuscole sistemate solo se il nome grida."""
    t = re.sub(r'\s+', ' ', (nome or '').strip())
    if not t or re.search(r'[a-zàèéìòùáíóú]', t):
        return t
    parole = t.split(' ')
    fuori, apre = [], True
    i = 0
    while i < len(parole):
        p = parole[i]
        # Apostrofo perduto: "DELL INFANZIA" -> "dell'Infanzia", "L ISOLA" ->
        # "L'Isola". "C E" diventa "c'è": e' l'unica lettura sensata, "c" da
        # sola non e' una parola e "c'e" senza accento resterebbe sbagliato.
        if p.lower() in ELISE and i + 1 < len(parole):
            testa = p.lower()
            coda = parole[i + 1]
            if testa == 'c' and coda.lower() == 'e':
                fuori.append("c'è")
                i += 2
                apre = False
                continue
            testa = testa.capitalize() if apre else testa
            fuori.append(testa + "'" + _parola(coda, True))
            i += 2
            apre = False
            continue
        fuori.append(_parola(p, apre))
        # Dopo una sigla di forma giuridica il nome VERO ricomincia, quindi
        # l'articolo che segue si tratta come primo: "ASD MTB I Cinghiali" e non
        # "ASD MTB i Cinghiali". Vale solo dopo una sigla, cosi' "L'Albero e le
        # Stelle" e "G. e V. Navone" restano com'e' giusto che siano.
        apre = _e_sigla(p)
        i += 1
    return ' '.join(fuori)


def _eta(v, ripiego):
    try:
        return max(0, min(99, int(str(v).strip())))
    except (TypeError, ValueError):
        return ripiego


# ── Sorgente 1: il catalogo ──────────────────────────────────────────────────

def _righe_grezze():
    """Le righe del tab "Luoghi" come dict con le intestazioni del foglio, o
    l'istantanea locale, o niente.

    "O niente" e' un esito normale, non un errore: finche' il tab non esiste la
    pagina si regge sull'agenda. L'istantanea e' salvata con le STESSE chiavi
    del foglio, cosi' i due percorsi passano dallo stesso normalizzatore e non
    c'e' un secondo formato da tenere allineato quando una colonna cambia nome.

    Il secondo valore dice se le righe sono FRESCHE (dal foglio): solo in quel
    caso ha senso riscrivere l'istantanea."""
    base = os.environ.get("LUOGHI_CSV_URL") or DEFAULT_CSV
    sep = '&' if '?' in base else '?'
    url = f"{base}{sep}_cb={int(datetime.datetime.now().timestamp())}"
    try:
        req = urllib.request.Request(url, headers={
            "User-Agent": "daop-luoghi-bot", "Cache-Control": "no-cache"})
        with urllib.request.urlopen(req, timeout=30) as r:
            testo = r.read().decode("utf-8", "replace")
        lettore = list(csv.reader(io.StringIO(testo)))
        head = [_norm_head(c) for c in lettore[0]] if lettore else []
        if any(h in COLONNE['nome'] for h in head) and any(h in COLONNE['categoria'] for h in head):
            righe = [dict(zip(head, r)) for r in lettore[1:] if any(c.strip() for c in r)]
            print(f"[genera_luoghi] {len(righe)} righe lette dal tab Luoghi")
            # L'export rispetta i FILTRI del foglio: un filtro attivo restituisce
            # un CSV corto e valido, senza errore. Il catalogo non ha stagioni -
            # cresce e basta - quindi un calo forte rispetto all'istantanea di
            # ieri e' il filtro, e si pubblica l'istantanea invece del buco.
            try:
                with open(JSON_PATH, encoding="utf-8") as fh:
                    ieri = len(json.load(fh))
            except Exception:
                ieri = 0
            if ieri and len(righe) < ieri * 0.8:
                print(f"[genera_luoghi] ATTENZIONE: {len(righe)} righe lette, ieri "
                      f"{ieri}: probabile FILTRO attivo sul tab Luoghi. Uso "
                      f"l'istantanea; togli il filtro dal foglio.")
            else:
                return righe, True
        # Il tab non c'e': gviz risponde comunque, col primo foglio o con una
        # pagina d'errore. Meglio accorgersene qui che pubblicare un elenco di
        # eventi travestito da elenco di luoghi.
        print("[genera_luoghi] il tab Luoghi non risponde con le colonne attese")
    except Exception as e:
        print(f"[genera_luoghi] tab Luoghi non raggiungibile ({e})")

    if os.path.exists(JSON_PATH):
        with open(JSON_PATH, encoding="utf-8") as fh:
            snap = json.load(fh)
        print(f"[genera_luoghi] uso l'istantanea {os.path.basename(JSON_PATH)}: {len(snap)} righe")
        return [{_norm_head(k): v for k, v in r.items()} for r in snap], False
    print("[genera_luoghi] nessun catalogo: la pagina si regge sull'agenda")
    return [], False


def data_foglio(s):
    """Una data scritta a mano nel foglio: 31/12/2026, 31-12-26, 31.12.2026 o
    2026-12-31. None se vuota o se non si legge."""
    s = (s or '').strip()
    if not s:
        return None
    m = re.match(r'^(\d{4})-(\d{1,2})-(\d{1,2})', s)
    if m:
        a, mese, g = map(int, m.groups())
    else:
        m = re.match(r'^(\d{1,2})[/.-](\d{1,2})[/.-](\d{2,4})$', s)
        if not m:
            return None
        g, mese, a = map(int, m.groups())
        if a < 100:
            a += 2000
    try:
        return datetime.date(a, mese, g)
    except ValueError:
        return None


def premium_attivo(cella_premium, cella_al, oggi):
    """(attivo, scadenza, illeggibile) di una scheda a pagamento.

    `Premium_al` e' nata l'11/09/2026 perche' prima NIENTE SI SPEGNEVA DA SOLO:
    c'era solo `Premium_dal`, quindi uno spazio non piu' pagato restava
    pubblicato - riquadro Sponsorizzati, `rel="sponsored"`, Place nei dati
    strutturati - finche' qualcuno non se ne ricordava. Era un problema di cassa
    (nessun innesco per il rinnovo) e di correttezza.

    La scadenza vale TUTTO il giorno scritto: "al 31/12" vuol dire pagato anche
    il 31. Cella vuota = nessuna scadenza, cioe' il comportamento di prima.
    Una data che non si legge NON spegne la scheda: un refuso in una cella non
    deve togliere dalla pagina un cliente che ha pagato. Lo si urla nel log."""
    if not si(cella_premium):
        return False, None, False
    scadenza = data_foglio(cella_al)
    illeggibile = bool((cella_al or '').strip()) and scadenza is None
    if scadenza and scadenza < oggi:
        return False, scadenza, False
    return True, scadenza, illeggibile


def leggi_catalogo():
    righe, fresco = _righe_grezze()
    fuori = []
    for r in righe:
        d = {}
        for campo, nomi in COLONNE.items():
            d[campo] = ''
            for n in nomi:
                if (r.get(n) or '').strip():
                    d[campo] = r[n].strip()
                    break
        if not d['nome'] or not d['comune']:
            continue
        primo, secondo = spacca_categoria(d['categoria'])
        slug_cat = G.slugify(primo) or 'altro'
        premium, scadenza, illeggibile = premium_attivo(d['premium'], d['premium_al'],
                                                        datetime.date.today())
        if illeggibile:
            print(f"[genera_luoghi] Premium_al illeggibile per {d['nome']} "
                  f"('{d['premium_al']}'): resta premium finche' non si corregge")
        fuori.append({
            'nome': pulisci_nome(d['nome']),
            'comune': re.sub(r'\s+', ' ', d['comune'].strip()),
            'prov': d['prov'].upper(),
            'regione': d['regione'], 'cap': d['cap'],
            'cat': slug_cat, 'cat_nome': primo, 'cat_sotto': secondo,
            'cat_filtro': etichetta_filtro(primo),
            'icona': d['icona'] or ICONE_NOTE.get(slug_cat, '📍'),
            'colore': colore_cat(slug_cat),
            'servizi': [s.strip() for s in d['servizi'].split(',') if s.strip()],
            'pratici': servizi_pratici(d['tag']),
            'feste': fa_feste(d['tag']),
            'riparo': riparo_da_tag(d['tag'], slug_cat),
            'indirizzo': d['indirizzo'], 'lat': d['lat'], 'lon': d['lon'],
            'descr': d['descr'], 'descr_premium': d['descr_premium'],
            'orari': d['orari'], 'prezzo': d['prezzo'], 'gratuito': si(d['gratuito']),
            'sito': d['sito'], 'tel': d['tel'], 'email': d['email'],
            'foto': [d[f'foto{i}'] for i in range(1, 6) if d[f'foto{i}']],
            # L'attribuzione riguarda la SOLA Foto_1: e' quella che esce da
            # Places (`photos[0]`), le altre le abbiamo messe noi. Citare
            # l'autore sbagliato sarebbe peggio che non citarne nessuno.
            'foto_autore': d['foto_autore'],
            'foto_licenza': d['foto_licenza'],
            'eta_min': _eta(d['eta_min'], 0), 'eta_max': _eta(d['eta_max'], 99),
            'premium': premium, 'premium_dal': d['premium_dal'],
            'premium_al': scadenza.isoformat() if scadenza else '',
            'premium_scaduto': si(d['premium']) and not premium,
            'consigliato': si(d['consigliato']),
            # Il riquadro "Sponsorizzati" FA PARTE del premium (deciso
            # l'11/09/2026): chi paga ci entra da se', e la colonna "In
            # evidenza" serve solo a toglierlo scrivendo "no". Prima era il
            # contrario - ci voleva un "si" - e con la colonna vuota su tutte e
            # quattro le schede a pagamento il riquadro non e' mai comparso:
            # uno spazio venduto spento in silenzio. Per un giorno era stata
            # anche `premium and consigliato`, che lo spegneva per la stessa
            # via: sono due giudizi diversi, uno lo da' il cliente e l'altro noi.
            'evidenza': premium and (d['evidenza'] or '').strip().lower()
                        not in ('no', 'n', 'false', '0'),
            'codice': d['codice'],
            'ruolo': d['ruolo'].lower(),
            'n_eventi': 0, 'ultimo': '', 'ultimo_passato': '', 'prossimi': [], 'fonte': 'catalogo',
            '_grezzo': r if fresco else None,
        })
    return fuori


def solo_province_nostre(catalogo):
    """Fuori da AL, AT e CN la riga non si pubblica.

    Il foglio raccoglie anche posti oltre le tre province - l'Acquario di
    Genova, un parco a Voghera, qualche gita in Valle d'Aosta - e per un po'
    sono stati pubblicati apposta, con l'idea che "gita da Alessandria" li
    vuole. La pagina pero' e' l'elenco di un territorio dichiarato, lo stesso
    dell'agenda: una tendina che offre "Prov. GE" accanto a "Prov. AL" promette
    una copertura della Liguria che non c'e' (quattordici righe contro
    quattrocentosettantotto), e un elenco che dice di essere di Alessandria,
    Asti e Cuneo non si smentisce da solo alla prima riga.

    Si scartano qui e non nel foglio: la colonna resta, le righe restano, e
    riaprire una provincia domani vuol dire aggiungere una sigla a
    PROVINCE_PUBBLICATE - che e' la stessa da cui passa l'agenda, cosi' le due
    superfici non possono divergere in silenzio.

    L'istantanea NON si pota: `salva_istantanea()` riceve il catalogo intero,
    perche' e' lo specchio del foglio e non della pagina. Sara' il filtro a
    rifare il taglio anche quando si gira offline."""
    dentro = [l for l in catalogo if l['prov'] in G.PROVINCE_PUBBLICATE]
    fuori = collections.Counter(l['prov'] or '—' for l in catalogo
                                if l['prov'] not in G.PROVINCE_PUBBLICATE)
    if fuori:
        dettaglio = ", ".join(f"{p} {n}" for p, n in fuori.most_common())
        print(f"[genera_luoghi] {sum(fuori.values())} luoghi fuori da "
              f"{'/'.join(G.PROVINCE_PUBBLICATE)} non pubblicati ({dettaglio})")
    return dentro


# Sottocategorie che restano nel foglio ma non escono in pagina, per slug del
# secondo livello. I nidi (122 righe) ci sono finiti il 28/09/2026: erano un
# elenco importato, tutti con la stessa frase ("nido o micro-nido
# autorizzato") e niente altro, e in 14 comuni erano l'unico "posto per
# famiglie" - cioe' la riga "1 posto per famiglie a Solero" in fondo alle
# schede evento mandava a un asilo. Le righe restano sul foglio (e
# nell'istantanea): quando si fa la guida delle iscrizioni si riparte da li'.
SOTTOCATEGORIE_NASCOSTE = ('nidi-e-micro-nidi',)


def togli_nascoste(catalogo):
    """Toglie le righe delle sottocategorie in SOTTOCATEGORIE_NASCOSTE.

    Si taglia qui e non nel foglio per la stessa ragione delle province: i dati
    restano dove sono, e riaccenderli e' togliere una voce dalla tupla. Il
    numero si stampa a ogni run, cosi' non diventa un'esclusione dimenticata."""
    dentro = [l for l in catalogo
              if G.slugify(l.get('cat_sotto') or '') not in SOTTOCATEGORIE_NASCOSTE]
    tolte = len(catalogo) - len(dentro)
    if tolte:
        print(f"[genera_luoghi] {tolte} luoghi non pubblicati per sottocategoria "
              f"({', '.join(SOTTOCATEGORIE_NASCOSTE)}): restano sul foglio")
    return dentro


# Il Ruolo di un luogo (colonna del foglio dal 02/10/2026, la regola sta in
# mobile/lavorazioni/ruolo-luoghi-2026-10/LEGGIMI.md): `meta` e' un posto dove
# si va con i bambini, `sede` e' dove si tiene un corso (societa' sportive,
# scuole di musica e di danza), `servizio` e' a chi ci si rivolge (nidi, centri
# per le famiglie, animatori). La pagina si intitola "Dove andare con i
# bambini", quindi pubblica le mete: prima la prima riga era "Acqui F.C. -
# Calcio", e una riga su cinque era un posto dove ci si iscrive. Ginetto fa lo
# stesso taglio dallo stesso giorno. Le sedi hanno gia' corsi.html e le pagine
# realta'; i servizi a pagamento avranno la loro sezione.
# Cella vuota = si pubblica: il downloader le riempie da solo a ogni passata,
# e un'istantanea di prima del 02/10 la colonna non ce l'ha - in tutti e due i
# casi togliere la riga sarebbe un'esclusione decisa da nessuno.
RUOLI_NASCOSTI = ('sede', 'servizio')


def solo_mete(catalogo):
    """Toglie le righe con Ruolo `sede` o `servizio`. Solo per questa pagina:
    genera_idee.py sceglie i suoi codici a mano e passa da togli_nascoste()."""
    dentro = [l for l in catalogo if l.get('ruolo') not in RUOLI_NASCOSTI]
    tolte = collections.Counter(l['ruolo'] for l in catalogo
                                if l.get('ruolo') in RUOLI_NASCOSTI)
    if tolte:
        print(f"[genera_luoghi] non pubblicati per Ruolo: "
              f"{', '.join(f'{n} {r}' for r, n in tolte.most_common())} "
              f"(restano sul foglio)")
    vuoti = sum(1 for l in dentro if not l.get('ruolo'))
    if vuoti:
        print(f"[genera_luoghi] {vuoti} luoghi col Ruolo vuoto: pubblicati")
    return dentro


# ── Sorgente 2: l'agenda ─────────────────────────────────────────────────────

def leggi_agenda():
    """I luoghi che l'agenda conosce, con il conto degli eventi e i prossimi."""
    oggi = datetime.date.today()
    luoghi = {}

    def tocca(nome, comune, prov, **extra):
        if not nome or NON_LUOGHI.match(nome.strip()) or FRAZIONE.search(nome):
            return None
        if G.slugify(nome) == G.slugify(comune or ''):
            return None
        k = _key(nome, comune)
        d = luoghi.setdefault(k, {
            'nome': nome.strip(), 'comune': (comune or '').strip(),
            'prov': (prov or '').strip().upper(),
            'indirizzo': '', 'lat': '', 'lon': '',
            'n_eventi': 0, 'ultimo': '', 'ultimo_passato': '', 'prossimi': [],
        })
        for campo, val in extra.items():
            if val and not d.get(campo):
                d[campo] = val
        return d

    if os.path.exists(STORICO_JSON):
        with open(STORICO_JSON, encoding="utf-8") as fh:
            storico = json.load(fh)
        for _slug, com in storico.items():
            for _k, ev in com.get('eventi', {}).items():
                d = tocca(ev.get('luogo'), com.get('nome'), com.get('prov'))
                if d is None:
                    continue
                d['n_eventi'] += 1
                if (ev.get('ultima') or '') > d['ultimo']:
                    d['ultimo'] = ev.get('ultima') or ''
                if d['ultimo_passato'] < (ev.get('ultima') or '') < oggi.isoformat():
                    d['ultimo_passato'] = ev.get('ultima')

    if os.path.exists(EVENTI_JSON):
        with open(EVENTI_JSON, encoding="utf-8") as fh:
            eventi = json.load(fh)
        # Un evento rinominato sta ancora alla sua pagina di prima: il link non
        # si calcola dal solo nome (28/12/2026, i due 404 di Bra).
        G.riagganci_dal_registro()
        for e in eventi:
            d = tocca(e.get('luogo'), e.get('citta'), e.get('prov'),
                      indirizzo=e.get('indirizzo', ''),
                      lat=e.get('lat', ''), lon=e.get('lon', ''))
            if d is None:
                continue
            if e.get('d_end', '') >= oggi.isoformat():
                d['prossimi'].append({
                    'nome': e.get('nome', ''), 'd': e.get('d_start', ''),
                    # Alla scheda dell'evento, non all'agenda (25/09/2026:
                    # ogni evento ha la sua scheda, vedi G.ha_pagina).
                    'href': G._href_evento(e),
                })
            if (e.get('d_end') or '') > d['ultimo']:
                d['ultimo'] = e.get('d_end') or ''
            if d['ultimo_passato'] < (e.get('d_end') or '') < oggi.isoformat():
                d['ultimo_passato'] = e.get('d_end')

    for d in luoghi.values():
        d['prossimi'].sort(key=lambda p: p['d'])
        # Il conteggio non deve mai essere piu' piccolo di quello che la riga
        # elenca sotto, se no si legge "1 evento" con tre link in fila.
        d['n_eventi'] = max(d['n_eventi'], len(d['prossimi']))
    return luoghi


def unisci(catalogo, agenda):
    """Catalogo + agenda in un elenco solo, ordinato per provincia, comune, nome."""
    # Due righe di catalogo con lo stesso nome nello stesso comune non sono un
    # doppione per forza: "Gelateria Soban" ad Alessandria e' DUE gelaterie,
    # una in Via San Lorenzo e una in Corso Borsalino. Finche' questa e' stata
    # una dict comprehension l'ultima vinceva e la prima spariva dalla pagina
    # senza una parola - e a sparire era la sede principale, mentre restava
    # online la scheda che dice "seconda sede alessandrina".
    # A dire quali sono lo stesso posto sono i DATI, non il nome: indirizzo e
    # coordinate identici (Castello di Grinzane Cavour, codici 5131 e 5179).
    # Quelli non si pubblicano due volte - la pagina direbbe una cosa falsa -
    # ma il rimedio e' spegnerne uno sul FOGLIO, e finche' non si fa la riga
    # continua a portarsi dietro la sua foto pagata: per questo si stampa.
    # La prima riga tiene la chiave, e quindi gli eventi dell'agenda: quelli
    # sanno solo nome+comune e fra due sedi non potrebbero scegliere. Le altre
    # proseguono come righe a se'; l'ancora ripetuta la sistema gia' il
    # guardiano degli slug piu' sotto, che aggiunge il -2.
    fuori, doppi_catalogo, sovrapposti = {}, [], []
    for l in catalogo:
        k = _key(l['nome'], l['comune'])
        if k not in fuori:
            fuori[k] = l
        elif stesso_posto(fuori[k], l):
            sovrapposti.append(l)
        else:
            doppi_catalogo.append(l)
    if doppi_catalogo:
        print(f"[genera_luoghi] {len(doppi_catalogo)} sedi in piu' con lo stesso "
              f"nome nello stesso comune: pubblicate tutte - " + _elenca(doppi_catalogo))
    if sovrapposti:
        print(f"[genera_luoghi] ATTENZIONE: {len(sovrapposti)} righe sono lo "
              f"stesso posto di una gia' letta (indirizzo e coordinate uguali): "
              f"NON pubblicate, ma restano sul foglio e ognuna ha la sua foto "
              f"pagata. Da spegnere sul foglio - " + _elenca(sovrapposti))
    innestati = 0

    per_comune = collections.defaultdict(list)
    for d in fuori.values():
        per_comune[G.slugify(d['comune'])].append(d)
    agganciati = set()
    per_nome = 0
    for k, a in agenda.items():
        d = fuori.get(k)
        if d is None and catalogo:
            d = aggancia_per_nome(a, per_comune.get(G.slugify(a['comune']), ()))
            per_nome += d is not None
        if d is not None:
            # Piu' grafie dell'agenda possono finire sulla stessa riga: si
            # sommano, non si sovrascrivono.
            if id(d) not in agganciati:
                agganciati.add(id(d))
                d['n_eventi'], d['ultimo'], d['ultimo_passato'], d['prossimi'] = 0, '', '', []
            visti = {(p['href'], p['d']) for p in d['prossimi']}
            d['prossimi'] += [p for p in a['prossimi'] if (p['href'], p['d']) not in visti]
            d['prossimi'].sort(key=lambda p: p['d'])
            d['n_eventi'] = max(d['n_eventi'] + a['n_eventi'], len(d['prossimi']))
            d['ultimo'] = max(d['ultimo'], a['ultimo'])
            d['ultimo_passato'] = max(d.get('ultimo_passato', ''), a.get('ultimo_passato', ''))
            for campo in ('indirizzo', 'lat', 'lon'):
                if not d.get(campo):
                    d[campo] = a.get(campo, '')
            innestati += 1
            continue
        # Il catalogo, quando c'e', E' l'elenco: i posti dedotti dall'agenda non
        # entrano come righe proprie, restano solo ad arricchire le righe del
        # catalogo con "cosa c'e' in programma qui". Con 800 luoghi scelti a
        # mano, aggiungerne 170 dedotti da "qui e' passata una festa" li
        # diluirebbe - e "dove si fanno le cose" ha gia' una pagina migliore,
        # che e' eventi.html. Riempiono la pagina soltanto finche' un catalogo
        # non c'e' per niente, cioe' perche' non nasca vuota.
        if catalogo:
            continue
        if a['n_eventi'] < MIN_EVENTI_AGENDA and not a['prossimi']:
            continue
        slug_cat = indovina_categoria(a['nome'])
        fuori[k] = dict(
            a, cat=slug_cat, cat_nome='Luogo', cat_sotto='',
            cat_filtro=etichetta_filtro(slug_cat.split('-')[0].capitalize()),
            icona=ICONE_NOTE.get(slug_cat, '📍'), colore=colore_cat(slug_cat),
            servizi=[], pratici=[],
            riparo=RIPARO_DA_CAT.get(slug_cat, 'misto'),
            regione='', cap='', descr='', descr_premium='',
            orari='', prezzo='', gratuito=False, sito='', tel='', email='',
            foto=[], foto_autore='', foto_licenza='',
            eta_min=0, eta_max=99, premium=False, premium_dal='',
            premium_al='', premium_scaduto=False,
            consigliato=False, evidenza=False, codice='', fonte='agenda', _grezzo=None)

    elenco = [d for d in list(fuori.values()) + doppi_catalogo
              if d['nome'] and d['comune']]

    # Un comune scritto in due modi e' due comuni. Nel foglio convivono
    # "Montegrosso d'Asti" e "Montegrosso D'Asti": in pagina uscivano due gruppi
    # separati, e - peggio - due <h2> con lo STESSO id (c-montegrosso-d-asti),
    # che e' HTML non valido e manda l'ancora sul primo dei due. Si tiene la
    # grafia piu' usata; a pari merito la prima in ordine alfabetico, cosi' la
    # scelta non cambia da una run all'altra.
    grafie = collections.defaultdict(collections.Counter)
    for d in elenco:
        grafie[(d['prov'], G.slugify(d['comune']))][d['comune']] += 1
    unificati = 0
    for d in elenco:
        chiave = (d['prov'], G.slugify(d['comune']))
        if len(grafie[chiave]) > 1:
            buona = sorted(grafie[chiave].items(), key=lambda x: (-x[1], x[0]))[0][0]
            if d['comune'] != buona:
                unificati += 1
            d['comune'] = buona
    if unificati:
        print(f"[genera_luoghi] {unificati} righe avevano il comune scritto in un'altra grafia")

    for d in elenco:
        d['slug'] = 'lg-' + G.slugify(f"{d['nome']} {d['comune']}")[:70]
    # Slug duplicati: non dovrebbero esistere dopo _key(), ma un'ancora ripetuta
    # rompe i link in silenzio.
    visti = collections.Counter()
    for d in elenco:
        visti[d['slug']] += 1
        if visti[d['slug']] > 1:
            d['slug'] = f"{d['slug']}-{visti[d['slug']]}"
    elenco.sort(key=lambda d: (d['prov'], _alfabetico(d['comune']), _alfabetico(d['nome'])))
    if innestati:
        print(f"[genera_luoghi] {len(agganciati)} luoghi del catalogo hanno eventi in agenda "
              f"({per_nome} grafie dell'agenda agganciate per nome)")
    return elenco


# ── CSS e JS ─────────────────────────────────────────────────────────────────

LUOGHI_CSS = """
/* Il padding in alto NON e' decorativo: e' l'unica pagina generata che non usa
   .ev-wrap, e .ev-wrap--hero mette 44px fra la fascia scura e il primo elemento.
   Senza, il corpo partiva incollato al bordo dell'hero (misurato: 329px la fine
   dell'hero, 329px l'inizio del primo paragrafo) e la fascia sembrava tagliata. */
.lg-wrap{max-width:940px;margin:0 auto;padding:40px 20px 40px}
@media(max-width:600px){.lg-wrap{padding:30px 20px 32px}}

/* L'hero e il corpo devono cominciare dalla STESSA x. Il guscio da' all'hero un
   inner da 820px (`.ev-hero .page-hero-inner`) e qui la colonna dell'elenco e'
   larga 900: l'H1 partiva 40px piu' a destra del primo comune, ed era il difetto
   che si vedeva senza saperlo nominare. Si allarga l'inner solo su questa pagina
   - toccare la regola nel guscio sposterebbe l'hero di 290 file. Sul telefono
   sono allineati dal padding: 20px l'hero, 20px .lg-wrap. */
.lg-hero .page-hero-inner{max-width:900px}
/* Le altre province, sotto l'intro delle pagine di provincia (12/12/2026). */
.lg-hero .lg-altre{margin:10px 0 0;font-size:.92rem}
.lg-hero .lg-altre a{color:inherit;text-decoration:underline;text-underline-offset:3px}
/* La fascia illustrata (24/09/2026): parte da .ev-hero--img di PAGINA_CSS (la
   stessa di /halloween.html), ma SENZA il velo scuro da sinistra - il disegno
   e' gia' in penombra a sinistra, dove sta il testo, e il velo ci aggiungeva
   un alone blu (Patrick). Al suo posto un'ombra sotto le lettere.
   Sotto i 900px il disegno scende sotto il testo, in una versione sua
   (luoghi-m, di giorno e piu' alta), come la fascia di eventi.html: blu pieno
   fin dove il disegno comincia, poi sfuma nel cielo. */
.lg-hero.ev-hero--img::before{background:var(--fascia) center/cover no-repeat}
.lg-hero.ev-hero--img h1,.lg-hero.ev-hero--img p,.lg-hero.ev-hero--img .ev-crumb{
  text-shadow:0 1px 3px rgba(0,0,0,.55),0 0 12px rgba(0,0,0,.35)}
@media(max-width:900px){
  .lg-hero.ev-hero--img{padding-bottom:calc(56.4vw - 8px);background:#0e1422}
  .lg-hero.ev-hero--img::before{background:linear-gradient(180deg,#0e1422 0%,#0e1422 calc(100% - 56vw),
    rgba(14,20,34,.8) calc(100% - 50vw),rgba(14,20,34,.45) calc(100% - 44vw),
    rgba(14,20,34,.18) calc(100% - 38vw),rgba(14,20,34,0) calc(100% - 32vw)),
    var(--fascia-m,var(--fascia)) center bottom/100% auto no-repeat,#0e1422}
  .lg-hero.ev-hero--img h1,.lg-hero.ev-hero--img p,.lg-hero.ev-hero--img .ev-crumb{text-shadow:none}
}
/* La frase che dice di cosa e' fatto l'elenco sta DENTRO l'hero, sotto
   l'occhiello d'oro: e' la stessa impaginazione dell'hero di eventi.html (titolo,
   riga di contesto, paragrafo). In fondo alla fascia, da sola sul crema, era un
   paragrafo grigio senza niente che lo tenesse su - e larga 900px passava i 100
   caratteri per riga, il doppio della misura usata in tutto il resto del sito.
   `.page-hero p` la centrerebbe (max-width 520 + margin auto): serve margin:0,
   perche' questo hero e' allineato a sinistra. */
.lg-hero .lg-intro{max-width:60ch;margin:12px 0 0;font-size:1.02rem;line-height:1.62;
  color:rgba(255,255,255,.72)}
/* Chrome dimensiona una <select> sull'opzione PIU' LUNGA: con dentro
   "Castelceriolo (Alessandria)" la tendina dei comuni da sola chiedeva mezza
   barra. Si limita e si taglia con i puntini - il valore scelto resta
   leggibile, e l'elenco aperto lo disegna il browser alla sua larghezza (sul
   telefono e' un pannello a tutto schermo). */
/* I filtri NON si allungano per riempire la riga. Con il flex-grow che eredita
   dall'agenda, l'ultimo rimasto da solo sulla seconda riga si stirava a tutta
   larghezza: "Età" diventava una pillola da 380px per una parola di tre lettere,
   e sembrava un campo di ricerca invece di un menu. Larghezza naturale, e la
   riga finisce dove finiscono i controlli. */
#lg-toolbar .ev-select{flex:0 1 auto}

/* Il campo comune e' un <input>, non una <select>: veste la stessa pillola ma
   gli servono le cose che .ev-select da' per scontate su un menu. */
input.ev-select.is-comune{max-width:150px;text-overflow:ellipsis;cursor:text;
  -webkit-appearance:none;appearance:none}
input.ev-select.is-comune::placeholder{color:var(--text-mid);opacity:1;font-weight:600}
input.ev-select.is-comune.is-on::placeholder{color:rgba(255,255,255,.75)}
/* La ✕ per svuotare e la freccetta dei suggerimenti le disegna il browser in
   scuro: sulla pillola attiva, che e' blu notte, sparivano. */
input.ev-select.is-comune.is-on::-webkit-search-cancel-button,
input.ev-select.is-comune.is-on::-webkit-calendar-picker-indicator{filter:invert(1) brightness(1.8)}
@media(max-width:600px){input.ev-select.is-comune{max-width:126px}}
.lg-count{font-size:0.8rem;font-weight:600;color:var(--text-light);margin:10px 0 0;min-height:1em}
.lg-reset{font-family:'DM Sans',sans-serif;font-size:0.8rem;font-weight:600;color:var(--text-mid);
  background:none;border:0;border-bottom:1px solid rgba(45,74,92,0.25);padding:0 0 1px;cursor:pointer}
.lg-reset:hover{color:var(--orange-ink,#a05714);border-color:currentColor}

/* padding:0 NON e' di troppo: il foglio di stile del sito ha una regola
   `section{padding:100px 24px}` (72px 20px sotto i 600px) pensata per le fasce
   della home, e il gruppo comune e' un <section> perche' ha un suo <h2>. Il
   risultato erano 72px di vuoto sopra e 72 sotto ogni comune: senza filtri non
   si notavano, perche' le sezioni sono alte; filtrando restano una o due righe
   e quei 144px diventano il buco che si vede fra un comune e l'altro. */
.lg-grp{margin:26px 0 0;padding:0}
.lg-grp-h{display:flex;flex-wrap:wrap;align-items:baseline;gap:2px 10px;margin:0 0 6px;padding:0 0 6px;
  border-bottom:1px solid rgba(45,74,92,0.10)}
/* flex-wrap (24/09/2026): con un comune dal nome lungo il link "Eventi a
   Castelnuovo Scrivia" non ci stava e usciva dallo schermo - a 360px la
   pagina scorreva di lato di 11px. Ora scende sulla riga sotto, a destra. */
.lg-grp-h h2{font-family:'Playfair Display',serif;font-size:1.24rem;font-weight:800;
  color:var(--navy);margin:0}
.lg-grp-h span{font-size:0.78rem;font-weight:600;color:var(--text-light)}
.lg-grp-h a{font-size:0.78rem;font-weight:600;color:var(--text-mid);margin-left:auto;white-space:nowrap}

/* ── La riga ──────────────────────────────────────────────────────────────
   E' un <details>, non una riga con del JS sopra: senza JavaScript si apre lo
   stesso, la tastiera la governa da sola e Ctrl+F la trova anche chiusa.
   content-visibility come nell'agenda - a centinaia di righe e' la voce piu'
   pesante della pagina, e il testo resta comunque nel DOM. */
.lg-row{content-visibility:auto;contain-intrinsic-size:auto 74px;
  border-left:3px solid var(--cat-color,#7e8c99);border-bottom:1px solid rgba(45,74,92,0.07);
  background:white;transition:background .18s ease}
.lg-row:hover{background:var(--cat-tint,rgba(45,74,92,0.04))}
/* Aperta la riga prende il crema neutro, non la tinta di categoria: quella e'
   pensata per una pillola da 36px, e stesa su mezzo schermo di scheda faceva
   un fondo lilla su cui il testo si legge peggio. Il colore della categoria
   resta dov'e' leggibile - il bordo a sinistra e il quadratino dell'icona. */
.lg-row[open]{background:var(--cream,#fdf8f0)}
.lg-row > summary{display:flex;align-items:center;gap:12px;padding:13px 14px;cursor:pointer;
  list-style:none;min-height:48px}
.lg-row > summary::-webkit-details-marker{display:none}
.lg-row > summary::marker{content:''}
.lg-row > summary:focus-visible{outline:2px solid var(--orange);outline-offset:-2px}
.lg-ico{flex:0 0 auto;width:36px;height:36px;border-radius:10px;display:flex;
  align-items:center;justify-content:center;font-size:1.15rem;line-height:1;
  background:var(--cat-tint,rgba(45,74,92,0.08))}
.lg-txt{min-width:0;flex:1 1 auto}
.lg-nome{display:block;font-size:0.99rem;font-weight:700;color:var(--navy);line-height:1.3}
.lg-meta{display:block;font-size:0.79rem;color:var(--text-light);margin-top:2px}
/* La categoria si scrive, non solo si colora: un verde e un blu senza etichetta
   sono due colori. Stessa regola delle pagine comune. */
.lg-cat{font-weight:700;color:var(--cat-ink,#606d7a)}
.lg-pills{flex:0 0 auto;display:flex;gap:5px;align-items:center}
/* inline-block e NON inline-flex: in un contenitore flex lo spazio in testa a
   un elemento figlio viene mangiato, e "2 eventi in programma" usciva
   "2EVENTI IN PROGRAMMA".
   Lo spazio sta dentro l'<i> apposta - cosi' se ne va insieme alla parola
   quando sul telefono resta il solo numero - ma serve un contesto in cui
   contenga davvero. */
.lg-tag{font-size:0.68rem;font-weight:700;letter-spacing:0.03em;text-transform:uppercase;
  border-radius:100px;padding:4px 9px;white-space:nowrap;display:inline-block;
  line-height:1.5;text-align:center}
.lg-tag i{font-style:normal}
.lg-tag.is-ev{background:rgba(24,134,99,0.12);color:#146c51}
.lg-tag.is-free{background:rgba(24,134,99,0.10);color:#167859}
.lg-tag.is-daop{background:rgba(232,149,74,0.16);color:#a75b15}
.lg-tag.is-feste{background:rgba(155,47,108,0.10);color:#8a2a60}
.lg-tag svg{width:11px;height:11px;vertical-align:-1px}
/* "Sponsorizzato" sopra il nome, in parole e su ogni schermo: e' la
   dichiarazione del pagamento, quindi non si nasconde sul telefono come le
   parole delle pillole. Grigio e non oro: e' un'avvertenza, non un fregio
   (Tripadvisor e Google Maps fanno lo stesso). #5c6975 su bianco = 5,6:1. */
.lg-spons{display:block;font-size:0.66rem;font-weight:700;letter-spacing:0.05em;
  text-transform:uppercase;color:#5c6975;line-height:1.3;margin:0 0 1px}
.lg-chev{flex:0 0 auto;width:17px;height:17px;fill:none;stroke:var(--text-light);
  stroke-width:2.2;stroke-linecap:round;stroke-linejoin:round;transition:transform .18s ease}
.lg-row[open] .lg-chev{transform:rotate(180deg)}
i.lg-chev{display:inline-block;background:var(--text-light);
  -webkit-mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpolyline points='6 9 12 15 18 9'/%3E%3C/svg%3E") center/contain no-repeat;
  mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpolyline points='6 9 12 15 18 9'/%3E%3C/svg%3E") center/contain no-repeat}
@media(max-width:600px){
  .lg-row > summary{padding:12px 8px;gap:10px}
  .lg-nome{font-size:0.94rem}
  /* Sul telefono resta il segno, non la parola: senza pillole le righe erano
     tutte identiche, con le parole intere tre pillole mangiavano il nome.
     La riga aperta ha spazio e riprende le parole. */
  .lg-tag i{display:none}
  .lg-tag{padding:4px 7px;min-width:24px}
  .lg-pills .lg-tag:nth-child(n+3){display:none}
  .lg-row[open] .lg-tag i{display:inline}
  .lg-row[open] .lg-pills .lg-tag:nth-child(n+3){display:inline-flex}
  /* Aperta, le parole intere delle pillole accanto al nome lo schiacciavano in una colonna di
     una parola per riga (15/11/2026, screenshot di Patrick sulla Luzzati di Casale): vanno sotto. */
  .lg-row[open] > summary{flex-wrap:wrap}
  .lg-row[open] .lg-txt{flex:1 1 0}
  .lg-row[open] .lg-chev{order:2}
  .lg-row[open] .lg-pills{order:3;flex-basis:100%;flex-wrap:wrap;padding-left:46px}
}

/* ── Il corpo aperto ─────────────────────────────────────────────────────── */
.lg-body{padding:2px 14px 18px 62px;font-size:0.9rem;line-height:1.62;color:var(--text-mid)}
@media(max-width:600px){.lg-body{padding:2px 8px 16px 8px}}
.lg-facts{list-style:none;margin:0 0 12px;padding:0;display:grid;gap:6px}
.lg-facts li{display:flex;gap:8px}
.lg-facts b{font-weight:700;color:var(--text-dark);flex:0 0 auto}
.lg-serv{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 12px;padding:0;list-style:none}
.lg-serv li{font-size:0.78rem;border-radius:100px;padding:4px 11px;
  background:rgba(24,134,99,0.09);color:#146c51;font-weight:600}
.lg-next{margin:12px 0 0;padding:12px 14px;background:var(--cream);border-radius:12px}
.lg-next p{margin:0 0 7px;font-size:0.8rem;font-weight:700;text-transform:uppercase;
  letter-spacing:0.04em;color:var(--text-light)}
.lg-next ul{list-style:none;margin:0;padding:0;display:grid;gap:5px}
.lg-next a{color:var(--navy);font-weight:600}
.lg-act{display:flex;flex-wrap:wrap;gap:9px;margin:14px 0 0}
.lg-act a{display:inline-flex;align-items:center;gap:6px;font-size:0.83rem;font-weight:600;
  color:var(--text-mid);background:white;border:1px solid rgba(45,74,92,0.14);
  border-radius:100px;padding:9px 15px;min-height:40px;transition:var(--transition)}
.lg-act a:hover{border-color:var(--orange);color:var(--orange-ink,#a05714)}
.lg-manca{margin:12px 0 0;font-size:0.83rem;color:var(--text-light)}
.lg-manca a{color:var(--text-mid);text-decoration:underline}
/* La foto sta DENTRO la riga chiusa, quindi non viene scaricata finche' non si
   apre: con loading="lazy" il browser non carica le immagini di un sottoalbero
   che non disegna. E' la ragione per cui 800 foto su Supabase non diventano
   800 richieste - lo stesso conto di banda gia' sbagliato una volta con le
   locandine, quando il bucket passo' da 10 a 250 MB al giorno. */
.lg-foto{display:block;width:100%;max-width:360px;height:auto;aspect-ratio:4/3;object-fit:cover;
  border-radius:12px;margin:0 0 12px;background:var(--cream)}
/* Il credito della foto: obbligatorio, quindi si legge, ma e' una didascalia e
   non un contenuto - piccolo, chiaro, attaccato all'immagine. Il margine sopra
   e' NEGATIVO e non si tocca quello di .lg-foto: il credito ce l'ha solo una
   riga su tre (le 712 vecchie non hanno l'autore), e ridurre il margine della
   foto avrebbe stretto la scheda anche a chi il paragrafo non ce l'ha.
   Senza il recupero il nome dell'autore galleggiava a mezza strada fra la foto
   e la descrizione, e non si capiva a quale delle due appartenesse. */
.lg-credito{max-width:360px;margin:-8px 0 12px;font-size:0.72rem;line-height:1.4;
  color:var(--text-light)}
.lg-credito a{color:var(--text-light);text-decoration:underline}
.lg-credito a:hover{color:var(--text-mid)}
.lg-galleria{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 12px}
.lg-galleria img{width:104px;height:78px;object-fit:cover;border-radius:8px;background:var(--cream)}
.lg-cura{margin:10px 0 0;font-size:0.76rem;color:var(--text-light)}
.lg-manca svg{width:12px;height:12px;vertical-align:-1px;color:#a75b15}

/* ── Sponsorizzati: l'unico posto in cui la posizione si compra, e si dice ── */
.lg-vetrina{margin:22px 0 0;padding:16px 16px 6px;border:1px solid rgba(201,162,39,0.35);
  border-radius:var(--radius-lg,16px);background:rgba(201,162,39,0.05)}
.lg-vetrina > p{margin:0 0 4px;font-size:0.75rem;font-weight:700;text-transform:uppercase;
  letter-spacing:0.05em;color:#846a1a}
.lg-vetrina > p span{font-weight:600;text-transform:none;letter-spacing:0;color:var(--text-light)}
.lg-vetrina .lg-row{background:transparent}

/* ── Le ancore di una pagina da 90.000px ───────────────────────────────────
   Due difetti misurati l'11/09/2026 a 412 e 1280px, ed erano lo stesso
   difetto visto da due parti: un'ancora, qui, non arriva dove dice.

   1. `html{scroll-behavior:smooth}` arriva dal <style> di eventi.html che
      _guscio() copia dappertutto, e su una pagina alta 90.000px non funziona:
      l'animazione parte, le righe che attraversa si disegnano (hanno
      content-visibility:auto, quindi fino a quel momento erano stimate) e il
      bersaglio si sposta sotto i piedi dell'animazione. Misurato sul link
      "come funziona" del riquadro Sponsorizzati: si atterra 217-685px OLTRE
      la sezione, cioe' sulla striscia di Ginetto, e di quello che spiega
      perche' quella riga sta li' non si vede niente. Senza smooth arriva a
      zero, esatto, tutte e due le larghezze. Non e' un capriccio di Chrome:
      sono le due funzioni che si contraddicono, e qui l'animazione vale meno
      dell'arrivare.
   2. Sopra c'e' un tetto appiccicoso di due pezzi - la nav (69px) e la barra
      dei filtri (156px sul telefono, 68px da 900px in su) - e un'ancora senza
      scroll-margin ci finisce sotto. Non riguarda solo il link della vetrina:
      le ~450 schede evento mandano a /luoghi.html#c-<prov>-<comune>, e
      l'intestazione del comune arrivava a 14px dal bordo (a 1280px addirittura
      a -31px), cioe' coperta. I due numeri sono i tetti misurati piu' un dito
      d'aria, non stime. */
html{scroll-behavior:auto}
.lg-ordine,.lg-grp-h h2,.lg-grp>.lg-row{scroll-margin-top:236px}
@media(min-width:900px){.lg-ordine,.lg-grp-h h2,.lg-grp>.lg-row{scroll-margin-top:148px}}
/* La mappa (24/09/2026). L'interruttore nasce `hidden` e lo accende il JS:
   senza, sarebbe un bottone che non fa niente. [hidden] va ribadito perche'
   .ev-viewtoggle e' inline-flex e batterebbe il display:none del browser -
   e' l'inciampo gia' pagato con .ev-chk. */
.lg-vista{margin-left:0}
.lg-vista[hidden]{display:none}
.lg-mappa{position:relative;margin:12px 0 6px;border:1px solid rgba(45,74,92,0.12);
  border-radius:16px;overflow:hidden;background:#eef2f4}
.dm-tela{height:min(60vh,440px)}
@media(min-width:900px){.dm-tela{height:500px}}
.dm-avviso{margin:0;padding:10px 14px;font-size:0.82rem;color:var(--text-mid);background:white}
.dm-avviso:empty{display:none}
.dm-pop{font-family:'DM Sans',sans-serif;max-height:260px;overflow:auto}
.dm-voce{display:block;padding:7px 2px;border-bottom:1px solid rgba(45,74,92,0.08);
  color:var(--navy);text-decoration:none}
.dm-voce:last-child{border-bottom:0}
.dm-voce b{display:block;font-size:0.9rem;line-height:1.3}
.dm-voce span{display:block;font-size:0.76rem;color:var(--text-light);margin-top:2px}
.dm-voce:hover b{text-decoration:underline}
.dm-altri{margin:6px 2px 0;font-size:0.76rem;color:var(--text-light)}

.lg-ordine{margin:30px 0 0;padding:16px 18px;background:var(--cream);border-radius:14px;
  font-size:0.85rem;line-height:1.65;color:var(--text-mid)}
.lg-ordine h2{font-family:'DM Sans',sans-serif;font-size:0.82rem;font-weight:700;
  text-transform:uppercase;letter-spacing:0.05em;color:var(--text-light);margin:0 0 8px}
.lg-ordine p{margin:0 0 8px}
.lg-ordine p:last-child{margin:0}
/* Senza, il link usciva nel blu di default del browser. */
.lg-ordine a{color:var(--navy);text-underline-offset:2px}

.lg-vuoto{margin:26px 0;padding:26px 20px;text-align:center;background:var(--cream);
  border-radius:14px;color:var(--text-mid)}
.lg-vuoto b{display:block;color:var(--navy);margin-bottom:4px}
"""

LUOGHI_JS = r"""<script>
// La frase «Manca qualcosa?» non sta nella pagina (vedi alleggerisci()):
// si rimette in fondo alla riga quando si apre, una volta. Prima di tutto il
// resto, e fuori dal controllo sulla barra qui sotto: vale per ogni riga.
document.addEventListener('toggle', function (ev) {
  var d = ev.target;
  if (!d.open || !d.hasAttribute || !d.hasAttribute('data-m')) return;
  d.removeAttribute('data-m');
  var b = d.querySelector('.lg-body');
  if (!b) return;
  var p = document.createElement('p');
  p.className = 'lg-manca';
  p.innerHTML = 'Manca qualcosa o è cambiato? <a href="/index.html#social">Scrivicelo</a>.';
  b.appendChild(p);
}, true);
(function () {
  var bar = document.getElementById('lg-toolbar');
  if (!bar) return;
  var q = document.getElementById('lg-q');
  var conta = document.getElementById('lg-count');
  var vuoto = document.getElementById('lg-vuoto');
  var reset = document.getElementById('lg-reset');
  var sel = [].slice.call(bar.querySelectorAll('select.ev-select'));
  var inpCom = bar.querySelector('input[data-campo="comune"]');
  var listaCom = document.getElementById('lg-comuni');
  var comuniTutti = listaCom
    ? [].map.call(listaCom.options, function (o) { return { v: o.value, p: o.dataset.prov }; })
    : [];
  // Le righe del riquadro "Sponsorizzati" sono COPIE di righe dell'elenco, con
  // gli stessi data-*: passano dagli stessi filtri - e' questo che lo fa
  // seguire la ricerca, cosi' chi sceglie Cuneo non vede in cima un posto di
  // Alessandria che ha pagato - ma non si contano nel "N luoghi", se no una
  // scheda sponsorizzata varrebbe due.
  var tutte = [].slice.call(document.querySelectorAll('.lg-row[data-cat]'));
  var righe = tutte.filter(function (r) { return !r.closest('.lg-vetrina'); });
  var vetr = tutte.filter(function (r) { return !!r.closest('.lg-vetrina'); });
  var boxV = document.getElementById('lg-vetrina');
  var postiV = boxV ? (parseInt(boxV.dataset.posti, 10) || 3) : 0;

  // Lo stesso slug che il generatore mette in data-comune, rifatto in JS: cosi'
  // "Novi" scritto a mano trova "novi-ligure" senza dover scrivere tutto, e
  // "Città" trova "citta".
  function slugifica(s) {
    return (s || '').normalize('NFKD').replace(/[̀-ͯ]/g, '')
      .replace(/[^a-zA-Z0-9]+/g, '-').replace(/^-+|-+$/g, '').toLowerCase();
  }
  var gruppi = [].slice.call(document.querySelectorAll('.lg-grp'));
  if (!righe.length) return;

  // L'ordine di partenza, che e' quello del generatore (alfabetico per comune)
  // e quello a cui si torna togliendo il centro. Il segnaposto sta subito dopo
  // l'ultimo gruppo: i gruppi si rimettono davanti a lui, cosi' niente di quello
  // che segue (come e' ordinato l'elenco, i link in fondo) si sposta.
  var righeDi = new Map(gruppi.map(function (g) {
    return [g, [].slice.call(g.querySelectorAll(':scope > .lg-row[data-cat]'))];
  }));
  var fineGruppi = gruppi.length ? document.createComment('fine gruppi') : null;
  var inizioGruppi = gruppi.length ? document.createComment('inizio gruppi') : null;
  if (fineGruppi) {
    var ultimo = gruppi[gruppi.length - 1];
    ultimo.parentNode.insertBefore(fineGruppi, ultimo.nextSibling);
    gruppi[0].parentNode.insertBefore(inizioGruppi, gruppi[0]);
  }
  var posGruppo = new Map(gruppi.map(function (g, i) { return [g, i]; }));
  var posRiga = new Map();
  righeDi.forEach(function (rr) { rr.forEach(function (r, i) { posRiga.set(r, i); }); });

  // L'indice si costruisce alla PRIMA ricerca, non al caricamento: leggere il
  // testo di centinaia di righe e' lavoro che quasi nessun visitatore usa.
  // Si legge il <details> INTERO e non la sola intestazione, cosi' la ricerca
  // trova anche i servizi ("compleanno", "centro estivo", "carrozzina") che
  // stanno nel corpo. content-visibility non e' un ostacolo: nasconde il
  // disegno, non il testo.
  var testo = null;
  function indice() {
    if (!testo) {
      testo = new Map(tutte.map(function (r) {
        return [r, r.textContent.toLowerCase().replace(/\s+/g, ' ')];
      }));
    }
    return testo;
  }

  // "Vicino a me": la logica sta in /assets/js/daop-vicino.js, la stessa
  // dell'agenda e delle pagine di intenzione. Qui restano gli innesti che il
  // modulo non puo' indovinare. Le voci sono TUTTE le righe, copie del riquadro
  // comprese: anche una scheda sponsorizzata deve sparire oltre il raggio e
  // dire a quanti km sta. Nei conteggi dei gradini pero' le copie non entrano,
  // per la stessa ragione per cui non entrano nel "N luoghi".
  var vicino = window.daopVicino ? window.daopVicino.avvia({
    voci: tutte,
    riga: function (r) { return r.querySelector('.lg-meta'); },
    nomi: ['luogo', 'luoghi'],
    dove: 'in elenco',
    // L'indice della ricerca e' il testo delle righe, che con un centro
    // impostato contiene anche "a 12 km": se era gia' costruito va rifatto.
    alRitocco: function () { testo = null; },
    alCambio: function () { applica(); }
  }) : null;

  // La mappa: una VISTA dell'elenco, non una seconda copia. La logica sta in
  // /assets/js/daop-mappa.js; qui solo i tre innesti che il modulo non puo'
  // indovinare - quali righe si vedono, cosa scrivere nel fumetto, come si
  // apre una riga. Le copie del riquadro Sponsorizzati restano fuori: sulla
  // mappa ogni posto e' un segnaposto solo, uguale per chi paga e chi no.
  var nodoMappa = document.getElementById('lg-mappa');
  var vista = document.getElementById('lg-vista');
  var mappa = (window.daopMappa && nodoMappa && vista) ? window.daopMappa.avvia({
    nodo: nodoMappa,
    tipo: 'luoghi',
    voci: function () {
      return [].filter.call(document.querySelectorAll('.lg-grp > .lg-row[data-cat]'),
        function (r) { return !r.hidden; });
    },
    scheda: function (r) {
      var n = r.querySelector('.lg-nome'), m = r.querySelector('.lg-meta');
      return { titolo: n ? n.textContent : '', sotto: m ? m.textContent : '' };
    },
    vai: function (r) {
      r.open = true;
      history.replaceState(null, '', location.pathname + location.search + '#' + r.id);
      // 'start' e non 'center': una riga aperta e' alta, e centrata finiva col
      // nome sotto la barra appiccicosa. Lo scroll-margin della riga (stesso
      // tetto delle ancore dei comuni) la ferma subito sotto.
      r.scrollIntoView({ block: 'start' });
    }
  }) : null;
  if (mappa) {
    var bElenco = document.getElementById('lg-v-elenco');
    var bMappa = document.getElementById('lg-v-mappa');
    var scegli = function (conMappa) {
      bElenco.setAttribute('aria-pressed', String(!conMappa));
      bMappa.setAttribute('aria-pressed', String(conMappa));
      if (conMappa) mappa.apri(); else mappa.chiudi();
    };
    bElenco.addEventListener('click', function () { scegli(false); });
    bMappa.addEventListener('click', function () { scegli(true); });
    vista.hidden = false;
  }

  function applica() {
    var t = q ? q.value.trim().toLowerCase() : '';
    var f = {};
    sel.forEach(function (s) {
      f[s.dataset.campo] = s.value;
      s.classList.toggle('is-on', s.value !== 'all');
    });
    var eta = f.eta && f.eta !== 'all' ? parseInt(f.eta, 10) : null;
    var com = inpCom ? slugifica(inpCom.value) : '';
    if (inpCom) inpCom.classList.toggle('is-on', !!inpCom.value.trim());
    function passaAltri(r) {
      return (!f.prov || f.prov === 'all' || r.dataset.prov === f.prov) &&
             (!com || (r.dataset.comune || '').indexOf(com) > -1) &&
             (!f.cat || f.cat === 'all' || r.dataset.cat === f.cat) &&
             (eta === null || (eta >= +r.dataset.etamin && eta <= +r.dataset.etamax)) &&
             (!t || indice().get(r).indexOf(t) > -1);
    }
    function passa(r) { return passaAltri(r) && (!vicino || vicino.entro(r)); }
    // I gradini contano quanti luoghi si vedrebbero DAVVERO a ogni distanza,
    // cioe' dentro gli altri filtri: "30 km (6)" con una categoria scelta vuol
    // dire sei posti di quella categoria, non sei in tutto.
    if (vicino) {
      vicino.conta(function (r) { return !r.closest('.lg-vetrina') && passaAltri(r); });
    }
    var visti = 0;
    righe.forEach(function (r) {
      var ok = passa(r);
      r.hidden = !ok;
      if (ok) visti++;
    });
    // Il riquadro: le prime `postiV` fra quelle che passano, nell'ordine del
    // generatore - che ruota ogni notte. Nessuna che passa: il riquadro sparisce
    // con la sua intestazione, invece di restare un titolo sopra il vuoto.
    ordina();
    var inV = 0;
    vetr.forEach(function (r) {
      var ok = inV < postiV && passa(r);
      if (ok) inV++;
      r.hidden = !ok;
    });
    if (boxV) boxV.hidden = inV === 0;
    // Un gruppo svuotato dai filtri si porta via la sua intestazione: se no
    // resta in pagina il nome di un comune con niente sotto. E' il guasto che
    // si vede solo filtrando, quindi va scritto adesso.
    gruppi.forEach(function (g) {
      g.hidden = !g.querySelector('.lg-row[data-cat]:not([hidden])');
    });
    var filtrato = !!t || !!com || sel.some(function (s) { return s.value !== 'all'; }) ||
      (vicino !== null && vicino.attivo());
    conta.textContent = filtrato
      ? visti + (visti === 1 ? ' luogo' : ' luoghi') + ' con questi filtri'
      : '';
    if (vuoto) vuoto.hidden = visti !== 0;
    if (mappa) mappa.aggiorna();
  }

  // Con un punto di partenza l'elenco va dal piu' vicino al piu' lontano: i
  // comuni per il loro luogo visibile piu' vicino, e dentro ogni comune i luoghi
  // per distanza. Senza, torna l'ordine del generatore. Il gruppo per comune
  // resta, perche' l'intestazione e' anche l'ancora #c-... che arriva dalle
  // schede evento. Il riquadro Sponsorizzati non si tocca: e' l'unica posizione
  // che si compra, e chi paga non guadagna niente da questo ordine - conta solo
  // la distanza, scritta in #come-ordiniamo.
  // Si spostano SOLO i gruppi visibili, in testa: con un raggio attivo sono
  // una manciata su trecento, e quelli nascosti possono stare dove vogliono -
  // non si vedono. Spostarli tutti costava ~300 ms su un telefono di fascia
  // media (CPU 4x), quasi il triplo del filtro stesso; cosi' costa quanto
  // sposta. Tolto il centro, un giro solo rimette l'ordine del generatore.
  var sporchi = new Set(), rimescolato = false;
  function ordina() {
    if (!fineGruppi) return;
    if (!(vicino && vicino.attivo())) {
      sporchi.forEach(function (g) {
        righeDi.get(g).forEach(function (r) { g.appendChild(r); });
      });
      sporchi.clear();
      if (rimescolato) {
        gruppi.forEach(function (g) { fineGruppi.parentNode.insertBefore(g, fineGruppi); });
        rimescolato = false;
      }
      return;
    }
    function d(r) {
      var x = vicino.distanza(r);
      return x === undefined ? Infinity : x;
    }
    var visibili = [], chiave = new Map();
    // Visibile = ha almeno una riga visibile. NON g.hidden: applica() lo
    // aggiorna DOPO questa funzione, quindi li' c'e' ancora lo stato del giro
    // prima - ed e' cosi' che passando da Ovada a Cuneo restavano ordinati i
    // gruppi di Ovada.
    gruppi.forEach(function (g) {
      var min = Infinity, visto = false;
      righeDi.get(g).forEach(function (r) {
        if (r.hidden) return;
        visto = true;
        min = Math.min(min, d(r));
      });
      if (!visto) return;
      chiave.set(g, min);
      visibili.push(g);
    });
    // Dentro ogni gruppo visibile i luoghi per distanza.
    visibili.forEach(function (g) {
      var rr = righeDi.get(g).slice().sort(function (a, b) {
        return (d(a) - d(b)) || (posRiga.get(a) - posRiga.get(b));
      });
      var gia = [].slice.call(g.querySelectorAll(':scope > .lg-row[data-cat]'));
      if (gia.every(function (r, i) { return r === rr[i]; })) return;
      rr.forEach(function (r) { g.appendChild(r); });
      sporchi.add(g);
    });
    var voluto = visibili.slice().sort(function (a, b) {
      return (chiave.get(a) - chiave.get(b)) || (posGruppo.get(a) - posGruppo.get(b));
    });
    // visibili e' nell'ordine del generatore, non in quello della pagina:
    // l'ordine vero si legge dal DOM.
    var inPagina = [].filter.call(document.querySelectorAll('.lg-grp'),
      function (g) { return chiave.has(g); });
    if (voluto.every(function (g, i) { return g === inPagina[i]; })) return;
    // Davanti al segnaposto d'inizio, uno dopo l'altro: il segnaposto non si
    // sposta mai, quindi l'ordine d'inserimento e' l'ordine in pagina. (Con un
    // gruppo come riferimento, il primo spostato scavalcava gli altri.)
    voluto.forEach(function (g) { inizioGruppi.parentNode.insertBefore(g, inizioGruppi); });
    rimescolato = true;
  }

  // La tendina dei comuni segue quella delle province: scegliendo "Prov. AL"
  // restano i comuni di AL. Senza, si poteva scegliere "Prov. AT" + un comune
  // di Alessandria e ottenere un elenco vuoto senza capire perche' - due
  // filtri che si contraddicono sono peggio di un filtro in meno. Se il comune
  // gia' scelto non appartiene piu' alla provincia, si azzera invece di
  // restare selezionato e invisibile.
  var selProv = bar.querySelector('select[data-campo="prov"]');
  function accordaComuni() {
    if (!selProv || !listaCom) return;
    var p = selProv.value;
    var buoni = comuniTutti.filter(function (c) { return p === 'all' || c.p === p; });
    listaCom.innerHTML = buoni.map(function (c) {
      return '<option value="' + c.v.replace(/"/g, '&quot;') + '"></option>';
    }).join('');
    // Un comune scritto che non sta piu' nella provincia scelta si cancella:
    // due filtri che si contraddicono danno un elenco vuoto senza spiegare
    // perche', ed e' peggio di un filtro in meno.
    if (inpCom && inpCom.value.trim()) {
      var scritto = slugifica(inpCom.value);
      var resta = buoni.some(function (c) { return slugifica(c.v).indexOf(scritto) > -1; });
      if (!resta) inpCom.value = '';
    }
  }
  if (selProv) selProv.addEventListener('change', accordaComuni);
  accordaComuni();

  if (q) q.addEventListener('input', applica);
  if (inpCom) {
    inpCom.addEventListener('input', applica);
    inpCom.addEventListener('change', applica);
  }
  sel.forEach(function (s) { s.addEventListener('change', applica); });
  if (reset) reset.addEventListener('click', function () {
    if (q) q.value = '';
    if (inpCom) inpCom.value = '';
    sel.forEach(function (s) { s.value = 'all'; });
    if (vicino) vicino.azzera();
    accordaComuni();
    applica();
    bar.scrollIntoView({ block: 'start' });
  });

  // Un link con la ricerca gia' scritta (02/10/2026): /luoghi.html?q=feste+di+
  // compleanno&prov=cn, da mandare a chi chiede «dove facciamo la festa?» e da
  // usare nelle telefonate. Si scrive nei controlli VERI - la casella di
  // ricerca, la tendina della provincia - cosi' chi arriva vede cosa e' attivo
  // e lo toglie da solo. Un valore che la tendina non ha si ignora: un filtro
  // invisibile e' peggio di nessun filtro (la regola dei preset dell'agenda).
  // L'indirizzo non si riscrive: gli utm di chi arriva restano.
  try {
    var par = new URLSearchParams(location.search);
    var pq = (par.get('q') || '').trim().slice(0, 80);
    if (q && pq) q.value = pq;
    var pp = (par.get('prov') || '').trim().toLowerCase();
    if (selProv && pp) {
      var op = [].filter.call(selProv.options, function (o) {
        return o.value !== 'all' &&
          (o.value === pp || o.textContent.trim().toLowerCase() === pp);
      })[0];
      if (op) { selProv.value = op.value; accordaComuni(); }
    }
  } catch (e) { /* senza URLSearchParams la pagina parte intera */ }
  applica();

  // Link diretto a un luogo (/luoghi.html#lg-...). Un <details> non si apre da
  // solo quando e' il bersaglio dell'ancora, e se un filtro attivo lo tiene
  // nascosto il browser scrollerebbe nel vuoto: si azzera tutto, si apre, si va.
  function vaiAncora() {
    var id = (location.hash || '').slice(1);
    if (!id) return;
    var r = document.getElementById(id);
    if (!r || !r.classList.contains('lg-row')) return;
    if (r.hidden) {
      if (q) q.value = '';
      if (inpCom) inpCom.value = '';
      sel.forEach(function (s) { s.value = 'all'; });
      // Anche il raggio: un link diretto a un posto a 60 km da qui deve
      // aprirlo, non scorrere nel vuoto perche' e' oltre il gradino scelto.
      if (vicino) vicino.azzera();
      accordaComuni();
      applica();
    }
    r.open = true;
    r.scrollIntoView({ block: 'center' });
  }
  window.addEventListener('hashchange', vaiAncora);
  vaiAncora();
})();
</script>
"""


# ── Render ───────────────────────────────────────────────────────────────────

CHEV = ('<svg class="lg-chev" viewBox="0 0 24 24" aria-hidden="true">'
        '<polyline points="6 9 12 15 18 9"/></svg>')
# Una risposta alla domanda «Se piove:», non un'etichetta (15/11/2026, Patrick: «Se piove: Al chiuso
# non e' molto capibile»). Dice se ci si va e perche'. La usano anche le schede (pagine_luoghi.py).
RIPARO_LABEL = {'chiuso': "Si va lo stesso, è al chiuso",
                'aperto': "Meglio un altro giorno, è all'aperto",
                'misto': "Una parte è al chiuso"}


def maps_href(l):
    if l.get('lat') and l.get('lon'):
        return f"https://www.google.com/maps/search/?api=1&query={l['lat']},{l['lon']}"
    query = ", ".join(x for x in (l['nome'], l['comune'], l['prov']) if x)
    return "https://www.google.com/maps/search/?api=1&query=" + G.urllib.parse.quote(query)


def data_lunga(iso):
    try:
        d = datetime.date.fromisoformat(iso)
    except (TypeError, ValueError):
        return ''
    return f"{d.day} {G.MESI_LUNGHI[d.month - 1]} {d.year}"


def data_breve(iso):
    try:
        d = datetime.date.fromisoformat(iso)
    except (TypeError, ValueError):
        return ''
    return f"{d.day} {G.MESI[d.month - 1]}"


def eta_testo(l):
    """La fascia d'eta' scritta una volta sola, e solo se dice qualcosa.

    0-99 vuol dire "tutte le eta'": stamparlo e' rumore. E la fascia NON si
    ripete dentro la descrizione - e' gia' successo con gli eventi, dove una
    cifra scritta due volte faceva sembrare l'indicazione un requisito
    d'ingresso invece che di massima."""
    a, b = l.get('eta_min', 0), l.get('eta_max', 99)
    if a <= 0 and b >= 99:
        return ''
    if b >= 99:
        return f"da {a} anni"
    if a <= 0:
        return f"fino a {b} anni"
    return f"da {a} a {b} anni"


def _indirizzo_utile(l):
    """L'indirizzo si stampa solo se aggiunge qualcosa al nome e al comune."""
    ind = (l.get('indirizzo') or '').strip()
    if not ind:
        return False
    resto = ind.lower()
    for pezzo in (l['nome'], l['comune'], f"({l['prov']})", l['prov']):
        if pezzo:
            resto = resto.replace(pezzo.lower(), ' ')
    return len(re.sub(r'[^a-z0-9]+', '', resto)) >= 4


def riga(l, oggi):
    """Una riga dell'elenco. Chiusa dice cos'e' e dov'e'; aperta dice il resto.

    Niente immagine nell'INTESTAZIONE: al posto della miniatura c'e' l'emoji del
    foglio, che si legge meglio a 36px e non costa una richiesta. La foto vera
    sta nel corpo, cioe' non viene scaricata finche' la riga resta chiusa."""
    e = G.esc
    prossimi = l.get('prossimi') or []

    # L'ordine delle pillole non e' casuale: sul telefono si vedono solo le
    # prime due, quindi davanti sta quello che chi legge non puo' dedurre
    # dall'elenco.
    pillole = []
    # Chi paga NON sta fra le pillole: sul telefono le pillole perdono la parola
    # e resta il segno, e un segno da solo non dichiara un pagamento. Si dichiara
    # con la parola sopra il nome (`spons`, piu' sotto).
    if l.get('consigliato'):
        pillole.append(f'<span class="lg-tag is-daop">{G.CONSIGLIATO_SVG}'
                       f'<i> Consigliato DAOP</i></span>')
    # «Feste di compleanno» nella riga CHIUSA (02/10/2026). Il dato c'era gia'
    # nella riga aperta, fra i pratici: qui sale dove si vede scorrendo, perche'
    # e' la domanda con cui uno arriva («dove facciamo la festa?») e la riga
    # chiusa non lo diceva. Viene subito dopo il cuore: sul telefono le pillole
    # visibili sono due, e questa non si deduce da nient'altro nella riga.
    if l.get('feste'):
        pillole.append(f'<span class="lg-tag is-feste" title="Feste di compleanno">'
                       f'{TORTA_SVG}<i> Feste di compleanno</i></span>')
    if prossimi:
        # "1 evento in programma" e non "1 in programma": la pillola deve dire
        # di CHE COSA e' il numero. Senza il sostantivo la frase e' la sola
        # spiegazione di un dato mai nominato, e si legge come se fosse il
        # posto a essere "in programma". Le parole spariscono comunque sul
        # telefono (.lg-tag i), dove resta il solo numero: la riga non si
        # allunga dove lo spazio manca.
        n_ev = len(prossimi)
        pillole.append(f'<span class="lg-tag is-ev"><b>{n_ev}</b>'
                       f'<i> {"evento" if n_ev == 1 else "eventi"} in programma</i>'
                       f'</span>')
    elif l.get('gratuito'):
        pillole.append('<span class="lg-tag is-free">€<i> Gratis</i></span>')

    # ── corpo ──
    corpo = []
    foto = l.get('foto') or []
    if foto:
        corpo.append(f'<img class="lg-foto" src="{e(foto_mini(foto[0]))}" alt="{e(l["nome"])}, '
                     f'{e(l["comune"])}" loading="lazy" decoding="async" width="360" height="270">')
        # Il credito va ATTACCATO alla foto, non in fondo alla scheda: i termini
        # di Places chiedono l'attribuzione vicino all'immagine, e il paragrafo
        # subito sotto e' il posto in cui si legge come una didascalia. Riguarda
        # la sola foto[0]; la galleria premium sotto non ne ha (vedi commento in
        # leggi_catalogo).
        corpo.append(html_credito_foto(l.get('foto_autore'),
                                       l.get('foto_licenza')))
    if l.get('premium') and len(foto) > 1:
        corpo.append('<div class="lg-galleria">' + "".join(
            f'<img src="{e(foto_mini(u))}" alt="" loading="lazy" decoding="async" width="104" height="78">'
            for u in foto[1:5]) + '</div>')

    testo = (l.get('descr_premium') if l.get('premium') and l.get('descr_premium')
             else l.get('descr'))
    if testo:
        corpo.append(f"<p>{e(G.trunc(testo, 600 if l.get('premium') else 400))}</p>")

    # Pillola verde SOLO per i pratici. I Servizi stavano nella stessa fila
    # con lo sfondo grigio, e due pillole di colore diverso una accanto
    # all'altra si leggono come "attiva" e "spenta" - non come due cose
    # diverse. Sono due cose diverse: i pratici (10 etichette chiuse, dai Tag)
    # fanno decidere se partire, i Servizi sono testo libero del foglio e
    # DESCRIVONO. Quindi i Servizi scendono fra i fatti, dove il registro
    # "Etichetta: valore" dice da solo che non sono un filtro.
    pratici = l.get('pratici') or []
    if pratici:
        corpo.append('<ul class="lg-serv">' + "".join(
            f'<li class="is-pratico">{e(p)}</li>' for p in pratici) + '</ul>')

    fatti = []
    # La stessa cosa e' spesso scritta in tutt'e due le colonne, e la scheda la
    # mostrava due volte di fila - verde e poi grigia. Misurato il 18/08/2026:
    # 89 schede su 894, quasi tutte "Parcheggio" (58) e "Picnic" (49).
    gia_detto = {x.strip().lower() for x in pratici}
    cose = [s.strip() for s in (l.get('servizi') or [])[:12]
            if s.strip() and s.strip().lower() not in gia_detto]
    if cose:
        fatti.append(f"<li><b>Cosa c'è:</b> <span>{e(', '.join(cose))}</span></li>")
    if _indirizzo_utile(l):
        fatti.append(f"<li><b>Dove:</b> <span>{e(G.trunc(l['indirizzo'], 90))}</span></li>")
    fatti.append(f'<li><b>Se piove:</b> <span>{RIPARO_LABEL[l["riparo"]]}</span></li>')
    if l.get('orari'):
        fatti.append(f"<li><b>Orari:</b> <span>{e(G.trunc(l['orari'], 200))}</span></li>")
    if l.get('prezzo'):
        fatti.append(f"<li><b>Ingresso:</b> <span>{e(G.trunc(l['prezzo'], 90))}</span></li>")
    elif l.get('gratuito'):
        fatti.append('<li><b>Ingresso:</b> <span>Gratuito</span></li>')
    et = eta_testo(l)
    if et:
        fatti.append(f"<li><b>Età:</b> <span>{et}</span></li>")
    if l.get('tel'):
        num = re.sub(r'[^0-9+]', '', l['tel'])
        fatti.append(f'<li><b>Telefono:</b> <a href="tel:{e(num)}">{e(l["tel"])}</a></li>')
    corpo.append(f'<ul class="lg-facts">{"".join(fatti)}</ul>')

    # La memoria dell'agenda: e' il dato che questa pagina ha e le altre no.
    # Solo gli eventi GIA' PASSATI (16/11/2026): «ha seguito … l'ultimo il 30
    # novembre» detto il 16 era una data futura al passato, su 45 righe. Quelli
    # in programma stanno nell'elenco qui sotto, e lì si contano.
    passati = l['n_eventi'] - len(l.get('prossimi') or [])
    if passati > 0:
        quanti = ("1 evento per famiglie" if passati == 1
                  else f"{passati} eventi per famiglie")
        quando = ""
        if l.get('ultimo_passato'):
            dl = data_lunga(l['ultimo_passato'])
            # «l'8», «l'11»: davanti a una vocale l'articolo si apostrofa.
            quando = f", l'ultimo {'l' + chr(39) if dl[:1] == '8' or dl[:2] == '11' else 'il '}{dl}"
        corpo.append(f'<p class="lg-manca">Qui DAOP ha seguito {quanti}{quando}.</p>')

    if prossimi:
        elenco = "".join(
            f'<li><a href="{p["href"]}">{e(G.trunc(p["nome"], 70))}</a> '
            f'<span>· {data_breve(p["d"])}</span></li>' for p in prossimi[:5])
        corpo.append(f'<div class="lg-next"><p>In programma qui</p><ul>{elenco}</ul></div>')

    azioni = [f'<a href="{maps_href(l)}" target="_blank" rel="noopener">Apri nelle mappe</a>']
    # La pagina dello sponsorizzato (05/10/2026, pagine_luoghi.py): lista
    # gratuita, pagina a pagamento. Primo bottone, perche' e' la cosa comprata.
    if l.get('pagina'):
        azioni.insert(0, f'<a href="{e(l["pagina"])}">La pagina di {e(l["nome"])}</a>')
    if url_sito(l.get('sito')):
        sito = url_sito(l['sito'])
        # Un link verso il sito di chi ci paga e' un link commerciale, e le
        # policy di Google chiedono `rel="sponsored"` (o almeno `nofollow`): un
        # link a pagamento che passa PageRank e' uno schema di link, e si paga
        # con un'azione manuale sul dominio - cioe' su eventi.html. `nofollow`
        # basterebbe, ma dice solo "non seguire"; `sponsored` dice cos'e', ed e'
        # la parola giusta proprio sui quattro link che qualcuno potrebbe
        # guardare. Le righe non a pagamento restano `nofollow`: sono
        # segnalazioni nostre, non rapporti commerciali.
        rel = 'sponsored' if l.get('premium') else 'nofollow'
        testo_btn, _ = etichetta_sito(sito)
        azioni.append(f'<a href="{e(sito)}" target="_blank" rel="noopener {rel}">{testo_btn}</a>')
    if l.get('email'):
        azioni.append(f'<a href="mailto:{e(l["email"])}">Scrivi al luogo</a>')
    corpo.append(f'<div class="lg-act">{"".join(azioni)}</div>')

    # Il bollino si nomina dove sta il cuore, cioe' nella riga che ce l'ha: un
    # link in fondo alla pagina lo vedrebbe solo chi e' gia' arrivato in fondo,
    # e chi apre la scheda di una biblioteca col cuore arancione la domanda se
    # la fa proprio li'.
    if l.get('consigliato'):
        corpo.append(f'<p class="lg-manca">{G.CONSIGLIATO_SVG} Questo posto ha il '
                     '<a href="/bollino.html">bollino Family Friendly</a> di DAOP.</p>')

    if l.get('premium'):
        corpo.append('<p class="lg-cura">Sponsorizzato: la scheda la scrive chi gestisce '
                     'il luogo, che paga questo spazio. '
                     '<a href="#come-ordiniamo">Come funziona</a>.</p>')
    else:
        corpo.append('<p class="lg-manca">Manca qualcosa o è cambiato? '
                     '<a href="/index.html#social">Scrivicelo</a>.</p>')

    # "Sponsorizzato" SOPRA il nome, in parole, su ogni schermo. Cercato
    # l'11/09/2026: e' la parola di Google Maps in italiano e una di quelle
    # ammesse dalla Digital Chart IAP; per la FTC l'etichetta va "davanti o sopra
    # il titolo" e un segno o un logo da soli non bastano; e "sponsorizzato" si
    # riconosce molto piu' di "presentato da" o di un'etichetta sul contenuto.
    # "Scheda curata" era proprio quello: diceva com'e' fatta la scheda, non che
    # qualcuno la paga - e sul telefono ne restava solo la stella.
    spons = '<span class="lg-spons">Sponsorizzato</span>' if l.get('premium') else ''
    sigla = f' ({l["prov"]})' if l['prov'] else ''
    etichetta = l.get('cat_sotto') or l.get('cat_nome') or 'Luogo'
    classe = f'lg-row cat-{l["cat"]}' + (' is-prem' if l.get('premium') else '')
    return (
        f'<details class="{classe}" id="{l["slug"]}" data-cat="{l["cat"]}" '
        f'data-prov="{l["prov"].lower()}" data-comune="{G.slugify(l["comune"])}" '
        f'data-etamin="{l.get("eta_min", 0)}" data-etamax="{l.get("eta_max", 99)}"'
        # Le coordinate per "vicino a me" (24/09/2026). La funzione e' quella
        # dell'agenda, G.geo_attrs(), cosi' le due pagine non possono scrivere
        # le stesse tre cose in due modi: ~55 byte per riga, ~50 KB su 2,1 MB.
        f'{G.geo_attrs({"lat": l.get("lat"), "lon": l.get("lon"), "citta": l["comune"]})}>'
        f'<summary>'
        f'<span class="lg-ico" aria-hidden="true">{e(l.get("icona") or "📍")}</span>'
        f'<span class="lg-txt">{spons}<span class="lg-nome">{e(l["nome"])}</span>'
        f'<span class="lg-meta"><span class="lg-cat">{e(etichetta)}</span> · '
        f'{e(l["comune"])}{sigla}</span></span>'
        f'<span class="lg-pills">{"".join(pillole)}</span>{CHEV}</summary>'
        f'<div class="lg-body">{"".join(corpo)}</div></details>'
    )


# Le fasce del filtro eta'. Non sono intervalli da scegliere: sono UN'eta',
# quella del bambino che si ha in mente, e la riga passa se la sua fascia la
# contiene. E' la domanda che si fa davvero ("ho un bimbo di 4 anni, dove lo
# porto?") ed evita di dover spiegare cosa succede quando due fasce si
# sovrappongono.
FASCE_ETA = [(1, 'Fino a 2 anni'), (4, '3-5 anni'), (7, '6-9 anni'),
             (11, '10-13 anni'), (15, 'Dai 14 anni')]


def filtri(elenco):
    """La barra dei filtri. Sotto MIN_FILTRI non si stampa niente (si scorre
    prima l'elenco che una tendina), e una tendina senza una scelta da fare non
    si stampa mai - e' un comando che non fa niente.

    Sono quattro, e sul telefono vanno a capo su due righe. E' il contrario
    della scelta fatta quando la pagina aveva 173 righe dedotte dall'agenda, e
    il motivo e' che il dato e' cambiato: con centinaia di luoghi scelti a mano
    l'elenco NON si scorre, si filtra, e i 47px di barra in piu' si ripagano
    alla prima ricerca. Le etichette restano corte lo stesso: Chrome dimensiona
    una <select> sull'opzione piu' lunga."""
    if len(elenco) < G.MIN_FILTRI:
        return ''
    campi = []

    prov = sorted({l['prov'] for l in elenco if l['prov']})
    if len(prov) > 1:
        # Il nome per esteso e non la sigla (24/09/2026), come nella barra
        # dell'agenda dall'11/09: "Prov. AL" chiede a chi legge il codice
        # della propria provincia. Il nome viene da PROVINCE_NOMI, un posto solo.
        opts = "".join(f'<option value="{p.lower()}">{G.PROVINCE_NOMI.get(p, p)}</option>'
                       for p in prov)
        campi.append('<select class="ev-select" data-campo="prov" aria-label="Filtra per provincia">'
                     f'<option value="all">Provincia</option>{opts}</select>')

    # Il comune NON e' una <select>, ed e' una scelta obbligata. Con 297 voci il
    # selettore nativo di Android diventa un pannello che copre quasi tutto lo
    # schermo, senza un pulsante per chiuderlo: chi non vuole scegliere niente
    # deve indovinare che si esce toccando fuori o col tasto indietro. Quel
    # pannello lo disegna il sistema operativo e non si puo' vestire, quindi
    # l'unico modo di non averlo e' non usare una <select>.
    #
    # Al suo posto un campo di testo con <datalist>: si scrive "novi" e i
    # suggerimenti compaiono sotto, in linea, senza coprire niente; si svuota
    # con la ✕ del campo. Resta un controllo nativo - niente finestre finte da
    # tenere in piedi con il JavaScript - e senza JS e' comunque un campo che si
    # puo' leggere. Il confronto e' per pezzo di slug, quindi "novi" trova
    # "Novi Ligure" senza dover scrivere tutto.
    per_prov = collections.OrderedDict()
    for l in elenco:
        per_prov.setdefault(l['prov'], {}).setdefault(G.slugify(l['comune']), l['comune'])
    tutti = sum(len(v) for v in per_prov.values())
    if tutti > 1:
        voci = []
        for p in sorted(per_prov):
            for _s, n in sorted(per_prov[p].items(), key=lambda x: _alfabetico(x[1])):
                voci.append(f'<option value="{G.esc(n)}" data-prov="{p.lower()}"></option>')
        campi.append(
            '<input class="ev-select is-comune" type="search" data-campo="comune" '
            'id="lg-comune" list="lg-comuni" placeholder="Comune" '
            'aria-label="Filtra per comune" autocomplete="off">'
            f'<datalist id="lg-comuni">{"".join(voci)}</datalist>')

    cats = {}
    for l in elenco:
        cats.setdefault(l['cat'], l.get('cat_filtro') or l.get('cat_nome') or 'Altro')
    if len(cats) > 1:
        opts = "".join(f'<option value="{c}">{G.esc(n)}</option>'
                       for c, n in sorted(cats.items(), key=lambda x: _alfabetico(x[1])))
        campi.append('<select class="ev-select" data-campo="cat" aria-label="Filtra per tipo di luogo">'
                     f'<option value="all">Tipo</option>{opts}</select>')

    # NON c'e' la tendina "se piove", tolta il 13/08/2026. Non perche' non
    # dividesse - divideva benissimo, 52% al chiuso contro 47% all'aperto - ma
    # perche' rispondeva male alla domanda che ha in testa chi la usa. Con
    # "Al chiuso" restavano dentro le gelaterie, i nidi e le scuole di lingue:
    # tutti al coperto, nessuno un posto dove passi il pomeriggio di pioggia.
    # Il dato resta scritto nella riga aperta, dove e' un'informazione e non una
    # promessa; se un giorno serve di nuovo come filtro, qui bastano cinque
    # righe e in riga_() torna un data-riparo.

    # L'eta' entra solo se le righe la dichiarano davvero: con tutte 0-99 la
    # tendina non toglierebbe mai niente, cioe' sarebbe un comando che non fa
    # niente con cinque voci invece che con una.
    if sum(1 for l in elenco if eta_testo(l)) >= G.MIN_FILTRI:
        opts = "".join(f'<option value="{v}">{t}</option>' for v, t in FASCE_ETA)
        campi.append('<select class="ev-select" data-campo="eta" aria-label="Filtra per età del bambino">'
                     f'<option value="all">Età</option>{opts}</select>')

    if not campi:
        return ''
    # "Vicino a me" (24/09/2026): lo stesso markup delle pagine di intenzione,
    # scritto da G._landing_geo(), e lo stesso posto dell'agenda - FUORI dalla
    # barra appiccicosa, che sul telefono e' gia' alta 156px e con una riga in
    # piu' ricrescerebbe per tutto lo scorrimento. coord() legge 'lat'/'lon',
    # che sono proprio le chiavi di un luogo.
    geo = G._landing_geo(elenco)
    return f"""    <div class="ev-toolbar" id="lg-toolbar">
      <div class="ev-search">
        <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>
        <input type="search" id="lg-q" placeholder="Cerca un posto, un paese, un'attività…" aria-label="Cerca fra i luoghi" autocomplete="off">
      </div>
{chr(10).join("      " + c for c in campi)}
    </div>
    {geo}
    <div class="ev-viewbar">
      <p class="lg-count" id="lg-count" role="status" aria-live="polite"></p>
      <button type="button" class="lg-reset" id="lg-reset" style="margin-left:auto">Azzera i filtri</button>
      <div class="ev-viewtoggle lg-vista" id="lg-vista" role="group" aria-label="Come vedere i luoghi" hidden><button type="button" id="lg-v-elenco" aria-pressed="true">Elenco</button><button type="button" id="lg-v-mappa" aria-pressed="false">Mappa</button></div>
    </div>
    <div class="lg-mappa" id="lg-mappa" hidden></div>"""


def _per_comune(elenco):
    ordinati = collections.OrderedDict()
    for l in elenco:
        ordinati.setdefault((l['prov'], l['comune']), []).append(l)
    return list(ordinati.items())


def ancora_comune(prov, comune):
    """L'id dell'<h2> del gruppo comune, cioe' il bersaglio dei link in arrivo.

    La provincia sta NELL'id, non solo nel testo: "Ronco Scrivia" compare in AL e
    in GE (nel foglio uno dei due e' un refuso, ma non tocca a noi indovinare
    quale), e due <h2> con lo stesso id sono HTML non valido - l'ancora
    porterebbe sempre al primo dei due.

    Sta in una funzione perche' la usano in due: chi disegna la pagina e chi
    scrive l'indice che le altre pagine leggono per linkarla. Se le due
    divergessero, i link arriverebbero su un'ancora che non esiste."""
    pag = G.slugify(comune)
    return f"c-{prov.lower()}-{pag}" if prov else f"c-{pag}"


# Una pagina per provincia (12/12/2026). luoghi.html era a 1,94 MB contro i 2 MB
# che Googlebot legge di un HTML, e ogni luogo nuovo la avvicinava: alleggerirla
# spostava il problema di qualche mese. Le righe adesso stanno in
# /luoghi-provincia-<nome>.html (la grammatica di /eventi-provincia-<nome>.html),
# e /luoghi.html e' l'indice: le tre province, i comuni, gli sponsorizzati.
# Gli indirizzi si compongono SOLO qui: li usano questa pagina, pagine_luoghi,
# genera_idee, genera_ginetto e (dall'indice dei comuni) genera_eventi.
def pagina_prov(prov):
    """Il file della pagina luoghi di una provincia, o '' se non e' nostra."""
    nome = G.PROVINCE_NOMI.get((prov or '').upper())
    return f"luoghi-provincia-{G.slugify(nome)}.html" if nome else ''


def href_prov(prov):
    f = pagina_prov(prov)
    return f"/{f}" if f else "/luoghi.html"


def href_riga(l):
    """Dove sta la riga di un luogo: /luoghi-provincia-<nome>.html#lg-..."""
    return f"{href_prov(l.get('prov'))}#{l['slug']}"


def href_comune(prov, comune):
    return f"{href_prov(prov)}#{ancora_comune(prov, comune)}"


def gruppi_comune(elenco, oggi):
    """Le righe raggruppate per comune. Il raggruppamento e' anche la risposta a
    "con che ordine sono messi": comune in ordine alfabetico, luoghi in ordine
    alfabetico dentro. Nessun criterio che si compra."""
    fuori = []
    for (prov, comune), righe in _per_comune(elenco):
        n = len(righe)
        pag = G.slugify(comune)
        # Il link alla pagina comune solo se la pagina esiste davvero: un
        # collegamento a una 404 vale meno di nessun collegamento.
        link = ''
        if os.path.exists(os.path.join(ROOT, 'eventi', 'comune', f'{pag}.html')):
            link = f'<a href="/eventi/comune/{pag}.html">Eventi a {G.esc(comune)} →</a>'
        ancora = ancora_comune(prov, comune)
        fuori.append(
            f'<section class="lg-grp">'
            f'<div class="lg-grp-h"><h2 id="{ancora}">{G.esc(comune)}</h2>'
            f'<span>{prov} · {n} {"luogo" if n == 1 else "luoghi"}</span>{link}</div>'
            + "".join(riga(l, oggi) for l in righe) + '</section>')
    return "\n".join(fuori)


VETRINA_POSTI = 3


def vetrina(elenco, oggi, fuori_lista=()):
    """Il riquadro "Sponsorizzati". Esiste solo se qualcuno l'ha comprato, e lo
    dice in chiaro nella prima riga: e' l'unico punto della pagina in cui la
    posizione non dipende dall'ordine alfabetico.

    ANCHE CHI LA LISTA NON PUBBLICA (23/10/2026): `fuori_lista` sono gli
    sponsorizzati con Ruolo sede/servizio - i tre campeggi di Cuneo. Avevano
    la loro pagina dal 05/10, ma nessun link del sito ci portava: il riquadro
    pescava solo da `elenco`, cioe' dopo solo_mete(). Qui stanno da soli, senza
    la riga gemella nei gruppi per comune, e quindi nemmeno sulla mappa.

    SEGUE LA RICERCA, come su Ginetto: si stampano TUTTE le schede candidate e
    il JS mostra le prime VETRINA_POSTI fra quelle che passano i filtri. Chi
    sceglie Cuneo non si vede proporre in cima un posto di Alessandria che ha
    pagato - che non serve a lui e non serve nemmeno a chi paga.

    RUOTA OGNI GIORNO: la pagina si rigenera ogni notte e l'elenco parte da un
    punto diverso. Cosi' il quarto cliente non e' un problema da decidere con
    qualcuno che ha gia' pagato: tutti hanno lo stesso turno. La base della
    rotazione e' alfabetica e non l'ordine del foglio, che cambia quando
    qualcuno riordina le righe.

    Senza JavaScript restano visibili le prime VETRINA_POSTI (le altre nascono
    `hidden`): il riquadro non diventa mai una colonna di tutte le schede
    pagate."""
    candidati = sorted((l for l in list(elenco) + list(fuori_lista)
                        if l.get('evidenza') and l.get('premium')),
                       key=lambda l: (G.slugify(l['nome']), l['slug']))
    if not candidati:
        return ''
    k = oggi.toordinal() % len(candidati)
    giro = candidati[k:] + candidati[:k]
    righe = []
    for i, l in enumerate(giro):
        html_riga = riga(dict(l, slug=l['slug'] + '-ev'), oggi)
        if i >= VETRINA_POSTI:
            html_riga = html_riga.replace('<details ', '<details hidden ', 1)
        righe.append(html_riga)
    return (f'<div class="lg-vetrina" id="lg-vetrina" data-posti="{VETRINA_POSTI}">'
            f'<p>Sponsorizzati '
            f'<span>· spazi a pagamento, <a href="#come-ordiniamo">come funziona</a></span></p>'
            f'{"".join(righe)}</div>')


# Tre righe, non quattro paragrafi. Cancellarlo del tutto non si puo': l'art. 22
# comma 4-bis del Codice del consumo chiede che i parametri di ordinamento siano
# dichiarati in una sezione raggiungibile dai risultati, e tacere che una
# posizione e' pagata sta nella lista nera delle pratiche ingannevoli in ogni
# caso. Ma l'obbligo e' dire la cosa, non scriverci sopra un tema: quello che
# serve e' l'ordine (alfabetico), cosa cambia pagare (il contenuto, non il
# posto) e dov'e' l'unica posizione comprabile. Il resto era prosa.
# Il 24/09/2026 era tornato a quattro paragrafi, e cercando un comune con due
# luoghi sotto c'era piu' testo nostro che risultati (Patrick: "pappardella").
# Riportato a due righe; "Scrivicelo" non serve qui, ce l'ha ogni riga aperta.
COME_ORDINIAMO = """    <section class="lg-ordine" id="come-ordiniamo">
      <h2>Come è ordinato questo elenco</h2>
      <p>Per comune, in ordine alfabetico; con «Vicino a me», dal più vicino, in
      linea d'aria. Chi paga ha una scheda più ricca e può comparire fra gli
      <b>Sponsorizzati</b> in cima (tre alla volta, a rotazione), ma nell'elenco
      non sale di posizione.</p>
      <p>Il cuore, <a href="/bollino.html">Consigliato DAOP</a>, non si compra.</p>
    </section>"""


def jsonld(elenco, url=None, nome="Dove andare con i bambini"):
    """ItemList delle voci + Place completo SOLO per le schede curate.

    Un Place per ognuno degli 800 luoghi sarebbe mezzo mega di dati strutturati
    che non produce nessun rich result: Google non ha un risultato ricco per un
    "luogo" generico. Le schede curate hanno orari, telefono e foto dati da chi
    gestisce il posto: quelle si possono dichiarare, e sono poche."""
    # Fino al 12/12/2026 qui c'era anche un ItemList con tutte le voci: 138 KB,
    # scritti in fondo alla pagina a partire dal byte 1,79 milioni, cioe' a un
    # passo dai 2 MB che Googlebot legge di un HTML (eventi.html ci era gia'
    # caduta: blocco tagliato, «"}" mancante» in Search Console). E non rendeva
    # niente: le voci erano solo nome e un'ancora di questa stessa pagina, e il
    # carosello di Google vuole per ogni voce una scheda completa del suo tipo.
    grafo = [{
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "@id": url or PAGE_URL,
        "url": url or PAGE_URL,
        "name": nome,
        "isPartOf": {"@type": "WebSite", "name": "DAOP", "url": G.SITE_URL},
    }]
    for l in elenco:
        if not l.get('premium'):
            continue
        p = {"@context": "https://schema.org", "@type": "Place",
             "@id": f"{url or PAGE_URL}#{l['slug']}", "name": l['nome'],
             "address": {"@type": "PostalAddress", "addressLocality": l['comune'],
                         "addressRegion": l.get('regione') or l['prov'] or "Piemonte",
                         "addressCountry": "IT"}}
        if l.get('indirizzo'):
            p['address']['streetAddress'] = l['indirizzo']
        if l.get('cap'):
            p['address']['postalCode'] = l['cap']
        if l.get('lat') and l.get('lon'):
            p['geo'] = {"@type": "GeoCoordinates", "latitude": l['lat'], "longitude": l['lon']}
        testo = l.get('descr_premium') or l.get('descr')
        for valore, chiave in ((testo, 'description'),
                               (l.get('tel'), 'telephone'), (l.get('orari'), 'openingHours')):
            if valore:
                p[chiave] = valore
        # `url` e' l'indirizzo canonico della COSA; un profilo social e'
        # `sameAs`, che schema.org definisce come la pagina che identifica
        # l'elemento altrove. Non e' pignoleria: al 05/09/2026 DUE delle quattro
        # schede a pagamento dichiaravano una pagina Facebook o Instagram come
        # sito ufficiale del luogo - cioe' proprio quelle che vendiamo - e una
        # delle due la dichiarava pure senza schema, come URL non valida.
        u = url_sito(l.get('sito'))
        if u:
            social = etichetta_sito(u)[1]
            p['sameAs' if social else 'url'] = [u] if social else u
        if l.get('foto'):
            p['image'] = l['foto'][:3]
        grafo.append(p)
    return "\n".join(
        '<script type="application/ld+json">' + json.dumps(g, ensure_ascii=False, separators=(',', ':'))
        + '</script>' for g in grafo)


# I profili social nella colonna Website: il bottone dice CHE COSA sono.
#
# PERCHE'. Per un posto piccolo la pagina Facebook *e'* la sua presenza in rete,
# quindi la riga non e' sbagliata - e' sbagliata l'etichetta. "Sito del luogo"
# su un link che apre Facebook promette una cosa e ne consegna un'altra, e al
# 05/09/2026 succedeva su 31 righe delle 191 che quel bottone ce l'hanno (27
# Facebook, 4 Instagram). Non si nasconde il link: si chiama col suo nome.
#
# I tre domini sono ESATTAMENTE quelli che daop-track.js gia' riconosce
# (`nome_evento()` -> `click_social`). Non e' una seconda lista che vive per
# conto suo: e' la stessa regola scritta di qua, e questo commento sta in tutti
# e due i posti. Se un giorno se ne aggiunge un quarto, sono due file.
SOCIAL_SITO = (
    ('facebook.com', 'Pagina Facebook'),
    ('instagram.com', 'Profilo Instagram'),
    ('youtube.com', 'Canale YouTube'),
)


def url_sito(raw):
    """L'indirizzo normalizzato, '' se non c'e'.

    In un posto solo perche' lo usano il bottone e il JSON-LD - e finora il
    secondo NON normalizzava: una riga scritta `www.facebook.com/p/...` finiva
    nei dati strutturati senza schema, cioe' come URL non valida. Capitava
    davvero, su una delle quattro schede a pagamento."""
    v = (raw or '').strip()
    if not v:
        return ''
    return v if v.startswith(('http://', 'https://')) else 'https://' + v


def etichetta_sito(url):
    """(testo del bottone, e' un social?)."""
    u = (url or '').lower()
    for dominio, testo in SOCIAL_SITO:
        if dominio in u:
            return testo, True
    return 'Sito del luogo', False


def dove_siamo(elenco):
    """"Alessandria, Asti e Cuneo", e solo le province che hanno righe davvero.

    Qui c'era la logica opposta - "e dintorni" per le province di contorno -
    perche' il catalogo usciva dalla regione. Da quando `solo_province_nostre()`
    pota tutto quello che non e' AL/AT/CN quel ramo non era piu' irraggiungibile
    e basta: era diventato sbagliato, perche' con una provincia sotto il 5% delle
    righe avrebbe chiamato Cuneo "dintorni".

    Si nominano solo le presenti perche' questa funzione serve anche a un
    sottoinsieme (le piscine), dove una provincia puo' non avere niente."""
    presenti = {l['prov'] for l in elenco if l['prov']}
    dentro = [p for p in G.PROVINCE_PUBBLICATE if p in presenti]
    if not dentro:
        return "Piemonte"
    return G.province_in_elenco(dentro)


def _css_categorie(elenco):
    """Le tinte stanno in classi, non in uno style= sulla riga: 800 righe per
    ~90 byte di custom property sarebbero 70 KB di attributi ripetuti, che e'
    esattamente il difetto tolto dall'agenda con i link del calendario."""
    visti = {}
    for l in elenco:
        visti.setdefault(l['cat'], l.get('colore') or colore_cat(l['cat']))
    return "\n" + "\n".join(
        f".cat-{slug}{{--cat-color:{c};--cat-tint:{t};--cat-ink:{i}}}"
        for slug, (c, t, i) in sorted(visti.items())) + "\n"


# Due cose ripetute su ogni riga di luoghi.html e che nella pagina non
# servono (12/12/2026): la freccina, disegnata per intero 727 volte (57 KB), e
# la frase «Manca qualcosa o e' cambiato? Scrivicelo», 725 volte (71 KB). La
# pagina era a 1,94 MB, contro i 2 MB che Googlebot legge di un HTML. La
# freccina diventa un <i> che il CSS disegna (LUOGHI_CSS, «i.lg-chev»); la
# frase la rimette LUOGHI_JS quando la riga si apre, dove la riga porta
# data-m. Solo qui: riga() la usano anche /idee/ ed esploratore, che restano
# com'erano.
MANCA_GENERICA = ('<p class="lg-manca">Manca qualcosa o è cambiato? '
                  '<a href="/index.html#social">Scrivicelo</a>.</p>')
CHEV_LEGGERA = '<i class="lg-chev" aria-hidden="true"></i>'


def alleggerisci(pagina):
    pagina = pagina.replace(CHEV, CHEV_LEGGERA)
    return re.sub(r'(<details [^>]*class="lg-row[^"]*"[^>]*)(>(?:(?!</details>).)*?)'
                  + re.escape(MANCA_GENERICA) + r'(</div></details>)',
                  r'\1 data-m\2\3', pagina, flags=re.S)


def _documento(titolo, descr, url, testa, hero, corpo, css_extra='', js=''):
    """La pagina intera attorno a un corpo: guscio, testa, hero, Ginetto, footer.
    La usano le pagine di provincia e l'indice (/luoghi.html)."""
    css, nav, foot = G._guscio()
    e = G.esc
    alt_og = ("Illustrazione: Ginetto e Briciola indicano un parco giochi in una "
              "piazza di paese")
    # L'anteprima per WhatsApp e Facebook (24/09/2026): lo stesso disegno
    # della fascia, ritagliato 1200x630 sui personaggi.
    og_img = f"{G.SITE_URL}/assets/images/stagioni/luoghi-og.jpg"
    return f"""<!DOCTYPE html>
<!-- PAGINA GENERATA da scripts/genera_luoghi.py: le modifiche scritte a mano
     qui dentro spariscono alla run successiva, senza avvisare. Si tocca il
     generatore. Il CSS della nav, del footer e dei componenti comuni arriva da
     eventi.html tramite _guscio(): anche quello non si modifica qui. -->
<html lang="it">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{e(titolo)}</title>
<meta name="description" content="{e(descr)}">
<meta name="robots" content="index, follow">
<link rel="canonical" href="{url}">
<meta property="og:title" content="{e(titolo)}">
<meta property="og:description" content="{e(descr)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{url}">
<meta property="og:locale" content="it_IT">
<meta property="og:site_name" content="DAOP">
<meta property="og:image" content="{og_img}">
<!-- Misure e alt dell'immagine sociale: senza, WhatsApp e Facebook devono
     scaricarla per sapere come impaginarla, e finche' non ci riescono mostrano
     l'anteprima senza figura. Sono i valori veri di luoghi-og.jpg. -->
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{alt_og}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{e(titolo)}">
<meta name="twitter:description" content="{e(G.trunc(descr, 120))}">
<meta name="twitter:image" content="{og_img}">
<meta name="twitter:image:alt" content="{alt_og}">
<link rel="icon" href="/assets/images/favicon-96.png" type="image/png" sizes="96x96">
<link rel="apple-touch-icon" href="/assets/images/apple-touch-icon.png">
<link rel="preload" href="/assets/fonts/dm-sans-normal-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/assets/css/daop-system.min.css">
<!-- COMUNE_CSS serve per .com-link, la riga di link in fondo: senza, i tre
     link uscivano attaccati ("Tutta l'agenda DAOPCome verifichiamoLe zone")
     perche' quella regola vive li' e non nel guscio. Si include invece di
     ricopiarla, come fanno le pagine di intenzione: la regola sta in un posto
     solo. Nessun selettore generico dentro, quindi non tocca le classi lg-*. -->
<style>{css}{G.PAGINA_CSS}{G.COMUNE_CSS}{LUOGHI_CSS}{css_extra}</style>
<script src="/assets/js/cookie-consent.js"></script>
<script src="/assets/js/daop-track.js" defer></script>
{testa}
</head>
<body>
{nav}
<main id="contenuto">
<header class="page-hero ev-hero lg-hero ev-hero--img" style="--fascia:url(/assets/images/stagioni/luoghi-1600.webp);--fascia-m:url(/assets/images/stagioni/luoghi-m.webp)">
  <div class="page-hero-inner">
{hero}  </div>
</header>
{corpo}
{G.blocco_ginetto()}</main>
{foot}
<script>
function toggleMobile(){{var m=document.getElementById('mobile-menu');if(m)m.classList.toggle('open');}}
function closeMobile(){{var m=document.getElementById('mobile-menu');if(m)m.classList.remove('open');}}
</script>
{js}</body>
</html>
"""


ZONE_PROV = {
    'AL': ("dal Monferrato casalese all'Acquese e all'Ovadese, dal Gaviese e dal "
           "Novese al Tortonese, con la Val Borbera e la Val Curone"),
    'AT': ("dal Monferrato astigiano alla Valle Belbo, fra Nizza Monferrato e "
           "Canelli, fino alla Langa Astigiana"),
    'CN': ("dalle Langhe e dal Roero alle valli Po, Varaita, Maira, Stura, Gesso e "
           "Pesio, fino alle piste di Prato Nevoso e Limone"),
}


JS_ELENCO = """<!-- Senza defer, come nelle pagine di intenzione: LUOGHI_JS qui sotto ha
     bisogno di window.daopVicino subito, e uno script differito girerebbe
     dopo. -->
<script src="/assets/js/daop-vicino.js"></script>
<!-- La mappa: questo file e' piccolo; la libreria vera (~280 KB compressi) e
     le mappe di sfondo le carica lui, e solo quando qualcuno tocca «Mappa». -->
<script src="/assets/js/daop-mappa.js"></script>
""" + LUOGHI_JS


def _conta(elenco):
    return len(elenco), len({(l['prov'], l['comune']) for l in elenco})


def _data_agg(oggi):
    return f'{oggi.day} {G.MESI_LUNGHI[oggi.month - 1]} {oggi.year}'


def render(elenco, oggi, fuori_lista=(), prov=None, province=()):
    """La pagina di UNA provincia: l'elenco con filtri, mappa e vicino a me.

    `province` sono le coppie (sigla, numero di luoghi) di tutte le province
    pubblicate, per la riga che porta alle altre."""
    e = G.esc
    n, comuni = _conta(elenco)
    nome_prov = G.PROVINCE_NOMI.get(prov, prov)
    url = G.SITE_URL + href_prov(prov)

    # Senza "| DAOP" in coda, come le pagine di intenzione: il nome del sito sta
    # gia' in og:site_name, e in SERP quei sette caratteri sono quelli che fanno
    # tagliare il titolo.
    titolo = f"Dove andare con i bambini in provincia di {nome_prov}"
    # «Cosa fare con i bambini» in testa (12/12/2026): e' come scrivono le
    # famiglie, piu' spesso di «dove andare», che resta nel title e nell'H1.
    # Niente «quando piove» come promessa di un filtro (vedi sotto): «al
    # chiuso» dice la stessa cosa senza promettere un comando.
    # «Tutto l'anno» distingue questa pagina da /eventi-provincia-<nome>.html,
    # che risponde alla stessa domanda con una data: qui i posti, la' gli
    # appuntamenti. Le due si linkano.
    descr = (f"Cosa fare con i bambini in provincia di {nome_prov}, tutto l'anno: "
             f"{n} luoghi in {comuni} comuni fra parchi, fattorie didattiche, musei, "
             "piscine e posti al chiuso.")
    # Diceva "e se piove": quel filtro e' stato tolto il 13/08/2026, e la
    # descrizione e' la riga che Google mostra - prometteva un comando che la
    # pagina non ha (corretto il 24/09/2026).

    # Corta apposta. Il conteggio e la zona stanno gia' due righe sopra,
    # nell'occhiello, e i filtri si vedono subito sotto: elencarli a parole era
    # spiegare una cosa che si tocca. Qui resta solo quello che l'intestazione
    # non dice - di che roba e' fatto l'elenco, e cosa succede se apri una riga.
    # L'elenco degli esempi e' scritto a mano e non dedotto dai numeri. Provato:
    # ordinando per quantita' la frase cominciava con "Nidi e Micro-nidi", che e'
    # la categoria piu' numerosa (123) e la meno invitante su una pagina che si
    # intitola "Dove andare con i bambini". I nidi sono poi usciti dalla pagina
    # (28/09) e la frase li nominava ancora: tolti il 02/10/2026.
    # Niente coda "in N c'e' gia' un evento in programma": il numero e' piccolo
    # (9 su 823) e prometteva poco a costo di una riga in piu'. Chi ha un evento
    # lo dice gia' da solo, con la pillola verde sulla riga.
    # Sta nell'HERO, non in cima al corpo: sotto la fascia scura era un paragrafo
    # grigio appoggiato sul crema senza niente che lo tenesse su, e la sua CSS
    # spiega perche' (vedi .lg-hero .lg-intro). Nell'hero e' il terzo gradino di
    # una scala che si legge: titolo, dove e quanti, di cosa e' fatto.
    # Le zone della provincia, con i nomi che usano le famiglie (12/12/2026). Chi
    # scrive di gite con i bambini non dice «provincia di Cuneo»: dice Langhe,
    # Valle Maira, Monferrato. Scritte a mano e non dedotte dai dati, ma solo
    # zone dove ci sono luoghi in elenco.
    zone = ZONE_PROV.get(prov, '')
    intro = ('    <p class="lg-intro">Fattorie didattiche, musei, parchi e panchine giganti, '
             'piscine, gelaterie e biblioteche: scelti uno per uno'
             + (f', {e(zone)}' if zone else '') + '. '
             'Apri una riga per orari, prezzi e contatti.</p>')

    # La data in cima, come su /halloween.html (24/09/2026): e' li' che chi
    # legge si chiede "e' ancora vero?". In fondo non la leggeva nessuno.
    agg = _data_agg(oggi)

    vuoto = ('<div class="lg-vuoto" id="lg-vuoto" hidden><b>Nessun luogo con questi filtri.</b>'
             'Prova a togliere il comune o il tipo di luogo.</div>')

    # Le altre province stanno a un tocco, nell'hero: chi arriva da Google su
    # Alessandria e cerca un posto a Nizza Monferrato non deve passare dal menu.
    altre = [(p, k) for p, k in province if p != prov]
    riga_altre = ''
    if altre:
        voci = [f'<a href="{href_prov(p)}">{e(G.PROVINCE_NOMI.get(p, p))}</a> ({k})'
                for p, k in altre]
        riga_altre = ('    <p class="lg-altre">Anche in provincia di '
                      + (", ".join(voci[:-1]) + " e " + voci[-1] if len(voci) > 1 else voci[0])
                      + ' · <a href="/luoghi.html">tutte le province</a></p>\n')

    corpo = "\n".join(x for x in [
        '  <div class="lg-wrap">',
        filtri(elenco),
        vetrina(elenco, oggi, fuori_lista),
        vuoto,
        gruppi_comune(elenco, oggi),
        COME_ORDINIAMO,
        # In fondo due porte e basta, piu' Ginetto subito sotto (24/09/2026).
        # Erano sei blocchi: bollino, metodo e zone stanno gia' nel footer, e
        # la riga delle quattro porte ripeteva eventi e corsi. Si tiene quello
        # che serve a chi ha appena cercato un posto: cosa c'e' da fare questo
        # weekend, e un'idea gia' pronta. Chi non ha trovato niente ha Ginetto.
        '    <div class="com-link"><a href="/eventi/weekend.html">Cosa c\'è questo weekend</a>'
        + f'<a href="{G.href_eventi_prov(prov)}">Eventi in provincia di {e(nome_prov)}</a>'
        + _link_idee() + '</div>',
        '  </div>',
    ] if x)

    hero = f"""    <div class="ev-crumb" role="navigation" aria-label="Percorso">
      <a href="/">Home</a> › <a href="/luoghi.html">Luoghi</a> › <span>Provincia di {e(nome_prov)}</span>
    </div>
    <h1>Dove andare <em>con i bambini</em> in provincia di {e(nome_prov)}</h1>
    <p class="ev-when">{n} luoghi in {comuni} comuni</p>
    <p class="ev-agg">Ultimo aggiornamento: {agg}</p>{G.blocco_seguici(prov)}
{intro}
{riga_altre}"""
    return alleggerisci(_documento(titolo, descr, url, jsonld(elenco, url, titolo), hero, corpo,
                                   _css_categorie(elenco), JS_ELENCO))



HUB_CSS = """
.lg-prov{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:14px;margin:0}
.lg-prov a.lg-pc{display:block;padding:18px 18px 16px;background:#fff;border:1px solid rgba(0,0,0,.08);
  border-radius:16px;color:var(--navy);text-decoration:none;box-shadow:0 1px 3px rgba(0,0,0,.05)}
.lg-prov a.lg-pc:hover,.lg-prov a.lg-pc:focus-visible{border-color:var(--navy)}
.lg-pc h2{font-family:'Playfair Display',serif;font-size:1.3rem;font-weight:800;margin:0 0 4px}
.lg-pc .lg-pc-n{display:block;font-size:.85rem;font-weight:700;color:var(--text-mid)}
.lg-pc .lg-pc-cat{display:block;margin:8px 0 10px;font-size:.84rem;line-height:1.5;color:var(--text-mid)}
.lg-pc .lg-pc-vai{font-size:.88rem;font-weight:700;text-decoration:underline;text-underline-offset:3px}
.lg-hub-q{margin:0 0 14px;padding:12px 14px;background:var(--cream);border-radius:12px;font-size:.92rem}
.lg-hub-sp{margin:26px 0 0;padding:14px 16px;border:1px solid rgba(201,162,39,0.35);border-radius:14px}
.lg-hub-sp > p{margin:0 0 6px;font-size:.75rem;font-weight:700;text-transform:uppercase;letter-spacing:.06em}
.lg-hub-sp > p span{font-weight:600;text-transform:none;letter-spacing:0;color:var(--text-light)}
.lg-hub-sp ul{list-style:none;margin:0;padding:0}
.lg-hub-sp li{padding:7px 0;border-top:1px solid rgba(0,0,0,.06);font-size:.92rem}
.lg-hub-sp li:first-child{border-top:0}
.lg-hub-sp li a{font-weight:700;color:var(--navy)}
.lg-hub-sp li span{color:var(--text-light)}
.lg-wrap .lg-com{margin:30px 0 0;padding:0}
.lg-com h2{font-family:'Playfair Display',serif;font-size:1.24rem;font-weight:800;margin:0 0 4px}
.lg-com > p{margin:0 0 10px;font-size:.88rem;color:var(--text-mid)}
.lg-com details{border-top:1px solid rgba(0,0,0,.08);padding:10px 0}
.lg-com summary{cursor:pointer;font-weight:700;color:var(--navy)}
.lg-com ul{list-style:none;margin:10px 0 0;padding:0;columns:3 180px;column-gap:18px;font-size:.88rem}
.lg-com li{break-inside:avoid;padding:3px 0}
.lg-com li a{color:var(--navy)}
.lg-com li span{color:var(--text-light)}
"""


def _rimando_vecchi_link(elenco):
    """Lo script in testa a /luoghi.html che porta i link vecchi nel posto nuovo.

    Fino al 12/12/2026 ogni luogo stava qui, e in giro ci sono link a
    /luoghi.html#lg-<luogo>, #c-<prov>-<comune> e ?prov=: nelle pagine scritte
    a mano, nelle chat, nei segnalibri. GitHub Pages non fa redirect e
    l'ancora non arriva mai al server, quindi si fa qui: prima che la pagina si
    disegni, con location.replace (il passaggio non resta nella cronologia).
    La mappa luogo -> provincia costa ~30 KB, ed e' la sola strada per
    un'ancora che non dice la sua provincia."""
    codici = [p for p in G.PROVINCE_PUBBLICATE if pagina_prov(p)]
    dest = {p.lower(): href_prov(p) for p in codici}
    nomi = {G.slugify(G.PROVINCE_NOMI[p]): p.lower() for p in codici}
    per_prov = {}
    for l in elenco:
        if l.get('prov') in codici:
            per_prov.setdefault(l['prov'].lower(), []).append(l['slug'][3:])
    mappa = {k: " ".join(sorted(v)) for k, v in per_prov.items()}
    dati = json.dumps({'d': dest, 'n': nomi, 'm': mappa}, ensure_ascii=False,
                      separators=(',', ':'))
    return ('<script>(function(){var X=' + dati + ';'
            'var h=location.hash.slice(1),p="",s=location.search;'
            'try{p=(new URLSearchParams(s).get("prov")||"").trim().toLowerCase();}catch(e){}'
            'p=X.n[p]||p;'
            'var c=/^c-([a-z]{2})-/.exec(h);if(c)p=c[1];'
            'else if(h.indexOf("lg-")===0){var t=h.slice(3);'
            'for(var k in X.m){if((" "+X.m[k]+" ").indexOf(" "+t+" ")>-1){p=k;break;}}}'
            'if(X.d[p])location.replace(X.d[p]+s+location.hash);})();</script>')


def render_hub(elenco, oggi, fuori_lista=()):
    """/luoghi.html dal 12/12/2026: l'indice delle province, non l'elenco.

    Tiene l'indirizzo che ha l'anzianita' e i link (nav di tutto il sito,
    footer, pagine di intenzione), il titolo di sempre e il riquadro
    Sponsorizzati - che chi ha pagato ha comprato QUI. Le righe stanno nelle
    pagine di provincia; i link vecchi ci arrivano da soli (vedi sopra)."""
    e = G.esc
    n, comuni = _conta(elenco)
    zona = dove_siamo(elenco)
    titolo = f"Dove andare con i bambini in {zona}"
    descr = (f"{n} luoghi per famiglie in {comuni} comuni: parchi, fattorie didattiche, "
             "musei, piscine, sport e spazi al chiuso, provincia per provincia.")
    codici = [p for p in G.PROVINCE_PUBBLICATE if pagina_prov(p)
              and any(l['prov'] == p for l in elenco)]

    carte = []
    for p in codici:
        righe = [l for l in elenco if l['prov'] == p]
        k, c = _conta(righe)
        cat = collections.Counter(l.get('cat_nome') for l in righe if l.get('cat_nome'))
        tipi = ", ".join(t.lower() if i else t for i, (t, _) in enumerate(cat.most_common(4)))
        nome = e(G.PROVINCE_NOMI[p])
        carte.append(f'<a class="lg-pc" href="{href_prov(p)}" data-prov="{p.lower()}">'
                     f'<h2>Provincia di {nome}</h2>'
                     f'<span class="lg-pc-n">{k} luoghi in {c} comuni</span>'
                     + (f'<span class="lg-pc-cat">{e(tipi)}…</span>' if tipi else '')
                     + f'<span class="lg-pc-vai">Vedi i luoghi in provincia di {nome} →</span></a>')

    # Gli sponsorizzati restano qui, a rotazione come nella lista (vetrina()),
    # ma come link: ognuno porta alla sua pagina, o alla sua riga.
    cand = sorted((l for l in list(elenco) + list(fuori_lista)
                   if l.get('evidenza') and l.get('premium')),
                  key=lambda l: (G.slugify(l['nome']), l['slug']))
    spons = ''
    if cand:
        k0 = oggi.toordinal() % len(cand)
        giro = (cand[k0:] + cand[:k0])[:VETRINA_POSTI]
        voci = "".join(
            f'<li><a href="{e(l.get("pagina") or href_riga(l))}">{e(l["nome"])}</a> '
            f'<span>· {e(l.get("cat_sotto") or l.get("cat_nome") or "")}'
            f'{" · " if (l.get("cat_sotto") or l.get("cat_nome")) else ""}{e(l["comune"])}</span></li>'
            for l in giro)
        spons = (f'<div class="lg-hub-sp"><p>Sponsorizzati <span>· spazi a pagamento, '
                 f'<a href="#come-ordiniamo">come funziona</a></span></p><ul>{voci}</ul></div>')

    gruppi = []
    for p in codici:
        voci = "".join(
            f'<li><a href="{href_comune(pr, com)}">{e(com)}</a> <span>{len(r)}</span></li>'
            for (pr, com), r in _per_comune(elenco) if pr == p)
        gruppi.append(f'<details><summary>Provincia di {e(G.PROVINCE_NOMI[p])}</summary>'
                      f'<ul>{voci}</ul></details>')

    intro = ('    <p class="lg-intro">Fattorie didattiche, musei, parchi e panchine giganti, '
             'piscine, gelaterie e biblioteche: scelti uno per uno. '
             'Scegli la provincia: dentro si filtra per comune, tipo ed età.</p>')
    hero = f"""    <div class="ev-crumb" role="navigation" aria-label="Percorso">
      <a href="/">Home</a> › <span>Luoghi</span>
    </div>
    <h1>Dove andare <em>con i bambini</em></h1>
    <p class="ev-when">{e(zona)} · {n} luoghi in {comuni} comuni</p>
    <p class="ev-agg">Ultimo aggiornamento: {_data_agg(oggi)}</p>{G.blocco_seguici_scelta()}
{intro}
"""
    corpo = "\n".join(x for x in [
        '  <div class="lg-wrap">',
        '    <p class="lg-hub-q" id="lg-hub-q" hidden></p>',
        '    <div class="lg-prov">' + "".join(carte) + '</div>',
        spons,
        '    <section class="lg-com"><h2>Tutti i comuni</h2>'
        '<p>Il numero è quanti luoghi ci sono.</p>' + "".join(gruppi) + '</section>',
        COME_ORDINIAMO,
        '    <div class="com-link"><a href="/eventi/weekend.html">Cosa c\'è questo weekend</a>'
        + _link_idee() + '</div>',
        '  </div>',
    ] if x)

    grafo = {"@context": "https://schema.org", "@type": "CollectionPage",
             "@id": PAGE_URL, "url": PAGE_URL, "name": "Dove andare con i bambini",
             "isPartOf": {"@type": "WebSite", "name": "DAOP", "url": G.SITE_URL},
             "hasPart": [{"@type": "CollectionPage", "url": G.SITE_URL + href_prov(p),
                          "name": f"Dove andare con i bambini in provincia di {G.PROVINCE_NOMI[p]}"}
                         for p in codici]}
    testa = (_rimando_vecchi_link(elenco) + '\n<script type="application/ld+json">'
             + json.dumps(grafo, ensure_ascii=False, separators=(',', ':')) + '</script>')
    # Una ricerca arrivata qui (/luoghi.html?q=...) non si perde: le carte
    # delle province la portano con se'.
    js = """<script>
(function () {
  try {
    var q = (new URLSearchParams(location.search).get('q') || '').trim().slice(0, 80);
    if (!q) return;
    var box = document.getElementById('lg-hub-q');
    box.textContent = 'Cerchi «' + q + '»: scegli la provincia.';
    box.hidden = false;
    [].forEach.call(document.querySelectorAll('a.lg-pc'), function (a) {
      a.href = a.getAttribute('href') + '?q=' + encodeURIComponent(q);
    });
  } catch (e) {}
})();
</script>"""
    return _documento(titolo, descr, PAGE_URL, testa, hero, corpo, HUB_CSS, js)


# /piscine.html e' stata TOLTA il 24/09/2026 (Patrick). Era nata il 17/08 come
# scommessa dichiarata ("se fra sei mesi non prende niente, toglierla, non
# moltiplicarla"): dopo cinque settimane faceva 1.352 impressioni e 10 clic in
# 28 giorni, quasi tutte ricerche su UNA piscina precisa ("piscina Quattordio"),
# cioe' lo stesso problema di luoghi.html. Il file resta come rimando a
# /luoghi.html (schema di ilpiattosano.html), cosi' i link vecchi non danno 404.
# Il generatore non la scrive piu': render_piscine() e' in git log (b5f53645d).


def _link_idee():
    """I link verso le pagine /idee/, o '' (li mette nella riga in fondo).

    Le idee sono cinque posti scelti a mano (vedi scripts/genera_idee.py), e
    senza un link dal CORPO di una pagina nascono orfane: e' esattamente il
    motivo per cui /piscine.html non prendeva niente, misurato il 14/08/2026.

    Si linka solo quello che ESISTE gia' su disco: un link a una 404 vale meno
    di nessun link. Quindi una pagina appena decisa compare qui il giro dopo -
    lo stesso ritardo di un giro che si accetta gia' per l'indice dei comuni, e
    per la stessa ragione: sbaglia dalla parte buona.

    Il file si legge qui invece di importare genera_idee, che a sua volta
    importa questo modulo: l'import girerebbe in tondo. Quello che serve sono
    due campi, non la logica.
    """
    percorso = os.path.join(ROOT, "data", "idee.json")
    try:
        with open(percorso, encoding="utf-8") as fh:
            idee = json.load(fh).get("idee") or []
    except Exception:
        return ''
    voci = []
    for idea in idee:
        slug = (idea.get('slug') or '').strip()
        titolo = (idea.get('titolo_corto') or idea.get('briciola')
                  or idea.get('titolo') or '').strip()
        if not slug or not titolo:
            continue
        if not os.path.exists(os.path.join(ROOT, 'idee', f'{slug}.html')):
            continue
        voci.append(f'<a href="/idee/{slug}.html">{G.esc(titolo)}</a>')
    return "".join(voci)


def salva_istantanea(elenco):
    """L'istantanea che fa da ripiego quando il foglio non risponde.

    Si salvano le righe GREZZE del foglio, con le sue intestazioni: cosi' il
    ripiego e il CSV passano dallo stesso normalizzatore e non c'e' un secondo
    formato da tenere allineato quando una colonna cambia nome. Si scrive solo
    se le righe arrivano davvero dal foglio: rigenerare l'istantanea da se'
    stessa non aggiunge niente e la farebbe ricommittare ogni notte."""
    # L'ordine e' quello della pagina (provincia, comune, nome) e non quello del
    # foglio: da qui passa un file committato ogni notte, e un ordinamento che
    # segue le righe del foglio farebbe un diff di 16.000 righe la prima volta
    # che qualcuno riordina il tab.
    grezzi = [l['_grezzo'] for l in sorted(
        elenco, key=lambda d: (d['prov'], _alfabetico(d['comune']), _alfabetico(d['nome'])))
        if l.get('_grezzo')]
    if not grezzi:
        return
    with open(JSON_PATH, "w", encoding="utf-8") as fh:
        json.dump(grezzi, fh, ensure_ascii=False, indent=1)
    print(f"[genera_luoghi] istantanea aggiornata: {len(grezzi)} righe di catalogo")


def salva_indice_comuni(elenco):
    """L'indice dei comuni con almeno un luogo, per chi vuole linkare qui dentro.

    Nasce il 14/08/2026 per un problema misurato: `luoghi.html` e' nella nav di
    292 pagine e in nessun CORPO di pagina (a parte le due stagionali), ed e' il
    motivo per cui non prende traffico mentre le schede evento ne fanno l'82%.
    Il link dalla scheda al proprio comune usa questo file.

    Perche' un file e non un controllo al volo: chi linka deve sapere se
    l'ancora esiste DAVVERO, come gia' si fa qui per le pagine comune
    (`os.path.exists`) - un link a un'ancora che non c'e' scarica in cima a una
    pagina da 800 righe, che e' peggio di nessun link. Riscriverne la logica in
    `genera_eventi.py` vorrebbe dire duplicare la normalizzazione del foglio (le
    grafie doppie, il dedup) e vederla divergere alla prima colonna che cambia
    nome.

    Si accetta un giro di ritardo: `genera_eventi.py` gira PRIMA di questo (deve,
    vedi CLAUDE.md), quindi legge l'indice della notte prima. Su un catalogo in
    cui un comune nuovo compare una volta ogni tanto e' un prezzo giusto, e
    sbaglia dalla parte buona: un comune appena nato resta senza link per un
    giorno, invece di avere un link rotto subito."""
    indice = {}
    for (prov, comune), righe in _per_comune(elenco):
        voce = {'comune': comune, 'prov': prov, 'n': len(righe),
                'pagina': href_prov(prov)}
        # Chi paga, per la riga "Sponsorizzato" sulle schede evento dello
        # stesso comune (link_sponsor() in genera_eventi.py). Stessa regola del
        # riquadro in cima a questa pagina - premium e non "In evidenza = no" -
        # e stessa base alfabetica, cosi' la rotazione giornaliera non dipende
        # dall'ordine delle righe nel foglio.
        sp = sorted((l for l in righe if l.get('premium') and l.get('evidenza')),
                    key=lambda l: (G.slugify(l['nome']), l['slug']))
        if sp:
            voce['sponsor'] = [{'nome': l['nome'], 'ancora': l['slug'],
                                'tipo': l.get('cat_sotto') or l.get('cat_nome') or ''}
                               for l in sp]
        indice[ancora_comune(prov, comune)] = voce
    with open(INDICE_COMUNI, "w", encoding="utf-8") as fh:
        json.dump(indice, fh, ensure_ascii=False, indent=1, sort_keys=True)
    print(f"[genera_luoghi] indice comuni: {len(indice)} comuni con almeno un luogo")


def update_sitemap(n, url=None):
    """Aggiunge (o aggiorna) la voce di una pagina luoghi nella sitemap.

    priority 0.8 come le pagine comune: e' una pagina che vale tutto l'anno.
    changefreq weekly e non daily - i posti non cambiano ogni notte, cambiano i
    riquadri "in programma" che ci stanno dentro."""
    url = url or PAGE_URL
    nome = url.rsplit('/', 1)[-1]
    if not os.path.exists(SITEMAP_PATH) or not n:
        return
    oggi = datetime.date.today().isoformat()
    s = open(SITEMAP_PATH, encoding="utf-8").read()
    voce = (f"  <url>\n    <loc>{url}</loc>\n    <lastmod>{oggi}</lastmod>\n"
            f"    <changefreq>weekly</changefreq>\n    <priority>0.8</priority>\n  </url>")
    if f"<loc>{url}</loc>" in s:
        s = re.sub(r'  <url>\s*<loc>' + re.escape(url) + r'</loc>.*?</url>',
                   lambda _: voce, s, count=1, flags=re.S)
    else:
        s, k = re.subn(r'(?=  <url>\s*<loc>https://www\.daop\.it/eventi\.html</loc>)',
                       lambda _: voce + "\n", s, count=1)
        if k != 1:
            print(f"[genera_luoghi] sitemap: non trovo dove inserire {nome}, salto")
            return
    open(SITEMAP_PATH, "w", encoding="utf-8").write(s)
    print(f"[genera_luoghi] sitemap: {nome} -> {oggi}")


def controlla_crollo(catalogo):
    """Blocca la rigenerazione se il catalogo e' crollato rispetto all'istantanea.

    E' lo stesso guasto gia' visto sugli eventi il 05/08/2026: l'export CSV di
    Google **rispetta i filtri** del foglio, e con un filtro attivo sul tab
    restituisce solo le righe visibili. Quel giorno erano 26 invece di 193.
    Qui vorrebbe dire pubblicare 40 luoghi al posto di 800, con la pagina
    dimezzata e nessun errore da nessuna parte - il tipo di guasto che si
    scopre tre settimane dopo guardando un grafico piatto.

    Si confronta solo con righe FRESCHE: se stiamo gia' usando l'istantanea non
    c'e' niente da proteggere, e' lei il riferimento."""
    if not os.path.exists(JSON_PATH):
        return True
    fresche = [l for l in catalogo if l.get('_grezzo')]
    if not fresche:
        return True
    with open(JSON_PATH, encoding="utf-8") as fh:
        prima = len(json.load(fh))
    if prima >= 20 and len(fresche) < prima * 0.6:
        print(f"[genera_luoghi] ATTENZIONE: il tab Luoghi da' {len(fresche)} righe "
              f"contro le {prima} dell'ultima volta. Sembra un filtro attivo sul "
              f"foglio, non una potatura: lascio la pagina com'è.")
        return False
    return True


def main():
    oggi = datetime.date.today()
    foglio = leggi_catalogo()
    # Il crollo si controlla sulle righe del FOGLIO, prima di potare: se il
    # taglio per provincia venisse prima, un filtro rimasto attivo che lascia
    # fuori solo AL/AT/CN darebbe zero righe fresche e la guardia lo leggerebbe
    # come "sto girando sull'istantanea", cioe' tacerebbe.
    if not controlla_crollo(foglio):
        raise SystemExit(1)
    # `base` tiene anche sedi e servizi: la LISTA pubblica solo le mete, ma la
    # PAGINA di uno sponsorizzato sta sopra le liste (un campeggio paga e non e'
    # una meta). Vedi pagine_luoghi.py.
    base = togli_nascoste(solo_province_nostre(foglio))
    catalogo = solo_mete(base)
    agenda = leggi_agenda()
    elenco = unisci(catalogo, agenda)
    if not elenco:
        print("[genera_luoghi] nessun luogo: lascio la pagina com'è")
        return
    import pagine_luoghi
    pagine = pagine_luoghi.scrivi(base, elenco, agenda)
    for l in elenco:
        if pagine.get(l['slug']):
            l['pagina'] = pagine[l['slug']]
    # Gli sponsorizzati che la lista non pubblica (un campeggio e' `servizio`):
    # niente riga nei gruppi, ma il riquadro Sponsorizzati si', se no la pagina
    # che hanno comprato resta senza un link che ci porti. Vedi vetrina().
    in_elenco = {l.get('codice') for l in elenco if l.get('codice')}
    fuori_lista = [x for x in pagine_luoghi.candidati(base, elenco, agenda)
                   if x.get('codice') not in in_elenco and pagine.get(x['slug'])]
    for x in fuori_lista:
        x['pagina'] = pagine[x['slug']]
    da_cat = sum(1 for l in elenco if l.get('fonte') == 'catalogo')
    premium = sum(1 for l in elenco if l.get('premium'))
    consigliati = sum(1 for l in elenco if l.get('consigliato'))
    in_vetrina = sum(1 for l in elenco + fuori_lista if l.get('evidenza') and l.get('premium'))
    # Se ci sono schede a pagamento e la vetrina resta vuota, lo si dice: e' il
    # tipo di cosa che non si vede guardando la pagina (manca un blocco, non
    # compare un errore) e che costa a chi ha pagato.
    if premium and not in_vetrina:
        print('[genera_luoghi] riquadro Sponsorizzati vuoto: tutte le schede a '
              'pagamento hanno "In evidenza = no" nel foglio')
    # L'innesco del rinnovo: un mese prima lo si legge qui, il giorno dopo la
    # scadenza la scheda e' gia' tornata una riga normale.
    for l in elenco:
        if l.get('premium_scaduto'):
            print(f"[genera_luoghi] premium SCADUTO il {l['premium_al']}: {l['nome']} "
                  f"({l['comune']}) torna una riga normale")
        elif l.get('premium') and l.get('premium_al'):
            giorni = (datetime.date.fromisoformat(l['premium_al']) - oggi).days
            if giorni <= 30:
                print(f"[genera_luoghi] premium in scadenza fra {giorni} giorni: "
                      f"{l['nome']} ({l['comune']})")
    # Il proprio numero prima di scrivere: la riga delle quattro porte lo
    # rilegge, e le altre pagine lo vedranno alla loro run — cioe' domani. E' lo
    # stesso ritardo di un giro di data/luoghi-comuni.json, e va bene per la
    # stessa ragione: un numero di ieri sbaglia di poco e sbaglia gratis.
    G.conteggio_scrivi('luoghi', len(elenco))
    # Una pagina per provincia, poi l'indice (12/12/2026, vedi pagina_prov()).
    province = [(p, sum(1 for l in elenco if l['prov'] == p))
                for p in G.PROVINCE_PUBBLICATE if pagina_prov(p)]
    province = [(p, k) for p, k in province if k]
    for p, k in province:
        righe = [l for l in elenco if l['prov'] == p]
        fuori = [x for x in fuori_lista if x.get('prov') == p]
        f = os.path.join(ROOT, pagina_prov(p))
        open(f, "w", encoding="utf-8").write(render(righe, oggi, fuori, p, province))
        update_sitemap(k, G.SITE_URL + href_prov(p))
        print(f"[genera_luoghi] {pagina_prov(p)}: {k} luoghi, "
              f"{os.path.getsize(f) / 1024:.0f} KB")
    senza = sum(1 for l in elenco if not pagina_prov(l['prov']))
    if senza:
        print(f"[genera_luoghi] ATTENZIONE: {senza} luoghi in province senza pagina")
    open(OUT_PATH, "w", encoding="utf-8").write(render_hub(elenco, oggi, fuori_lista))
    salva_istantanea(foglio)
    salva_indice_comuni(elenco)
    update_sitemap(len(elenco))
    peso = os.path.getsize(OUT_PATH) / 1024
    print(f"[genera_luoghi] luoghi.html: {len(elenco)} luoghi "
          f"({da_cat} da catalogo, {len(elenco) - da_cat} dall'agenda), "
          f"{premium} schede curate ({in_vetrina} in vetrina), "
          f"{consigliati} scelti da DAOP, {peso:.0f} KB")


if __name__ == "__main__":
    main()
