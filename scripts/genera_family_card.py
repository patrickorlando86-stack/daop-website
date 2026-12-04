"""La pagina della DAOP Family Card su daop.it (04/12/2026).

/family-card.html. La tessera vive dentro Ginetto dal 27/11/2026 (vedi
daop-mobile, docs/memoria/family_card_iphone_ota.md); questa pagina e' la sua
porta dal sito, nata dal mockup scelto da Giovanni e rifatta nello stile delle
altre pagine generate.

Le decisioni, che non si ricavano dal codice:

- **Si costruisce dalla tab `sconti`**, la stessa che legge l'app (gid
  756052347, colonne `id luogo`, `place_name`, `tipo`, `valore`,
  `descrizione`, `valido_dal`, `valido_al`). Una riga nuova sul foglio = un
  vantaggio nuovo qui, la notte dopo. Nome, paese, icona e indirizzo del posto
  vengono dalla tab Luoghi (data/luoghi.json, riscritta da genera_luoghi.py
  poco prima nella stessa run), agganciati per `CODICE`.
- **Uno sconto con `valido_al` passato non si mostra**, la stessa regola di
  `_fcScontoScaduto` in app.js. Una data che non si legge non fa scadere niente.
- **Il codice sconto NON si stampa.** Nell'app e' dentro la tessera di chi e'
  iscritto: pubblicarlo qui vorrebbe dire regalarlo a chiunque cerchi il nome
  del negozio su Google.
- **Senza sconti attivi la pagina resta**, `noindex, follow`, fuori sitemap,
  con «i primi vantaggi arrivano». E' la regola di MIN_LANDING: l'indirizzo
  invecchia, i link girati continuano a funzionare. L'app, a foglio vuoto,
  nasconde la tessera: qui si dice la stessa cosa a parole.
- **Senza rete si usa l'istantanea** data/sconti.json, come genera_eventi.py
  con data/eventi.json. Una tab VUOTA letta davvero e' un dato (zero sconti),
  non un guasto: l'istantanea si riscrive vuota.
- **Nessuna data «aggiornato il» in pagina**, apposta: la pagina cambia solo
  quando cambiano gli sconti, e il lastmod della sitemap segue quello.
- **Non e' un catalogo con filtri.** Al 04/12 il vantaggio e' uno. Il giorno
  che saranno una dozzina si dividono per provincia (come fa l'app nel menu
  Sconti), non prima.
"""
import csv
import datetime
import io
import json
import os
import re
import urllib.parse
import urllib.request

import genera_eventi as G

ROOT = G.ROOT
PAGINA = os.path.join(ROOT, "family-card.html")
ISTANTANEA = os.path.join(ROOT, "data", "sconti.json")
LUOGHI = os.path.join(ROOT, "data", "luoghi.json")
REALTA = os.path.join(ROOT, "data", "realta-pagine.json")
SITEMAP = os.path.join(ROOT, "sitemap.xml")
URL = f"{G.SITE_URL}/family-card.html"
URL_FOGLIO = (f"https://docs.google.com/spreadsheets/d/{G.SHEET_ID}"
              "/export?format=csv&gid=756052347")
APP = "https://ginettoapp.it"
STORE_APPLE = "https://apps.apple.com/it/app/id6814767339"
STORE_PLAY = "https://play.google.com/store/apps/details?id=it.ginettoapp.app"
MAIL = "info@daop.it"
COLONNE = ("id luogo", "place_name", "tipo", "valore", "descrizione",
           "valido_dal", "valido_al", "localita")

# Il posto come lo cerca la gente, quando non e' il comune (04/12/2026,
# Patrick: «Ski Leader e' a Prato Nevoso, tecnicamente e' nel comune di
# Frabosa, ma Prato Nevoso deve comparire come parola chiave»). Chiave: il
# CODICE del luogo. Se la tab sconti ha la colonna `localita` (o `località`)
# piena, vince quella: questo elenco e' il ripiego finche' la colonna non c'e'.
LOCALITA = {"5492": "Prato Nevoso"}

e = G.esc


# ─────────────────────────── dati ───────────────────────────

def leggi_foglio():
    """Le righe della tab sconti, o None se il foglio non si legge."""
    try:
        if os.environ.get("SCONTI_CSV"):
            testo = open(os.environ["SCONTI_CSV"], encoding="utf-8").read()
        else:
            req = urllib.request.Request(URL_FOGLIO, headers={"User-Agent": "daop-family-card-bot"})
            with urllib.request.urlopen(req, timeout=30) as r:
                testo = r.read().decode("utf-8", "replace")
    except Exception as ex:
        print(f"[family-card] foglio non letto ({str(ex)[:80]}): uso l'istantanea")
        return None
    righe = list(csv.DictReader(io.StringIO(testo.lstrip("﻿"))))
    campi = [c.strip() for c in (csv.reader(io.StringIO(testo.lstrip("﻿"))).__next__()
                                 if testo.strip() else [])]
    # La colonna `id luogo` c'e' solo nella tab sconti (e' la stessa guardia di
    # lib/specchio-foglio.js nell'app): senza, il testo e' un'altra tab.
    if "id luogo" not in campi:
        print("[family-card] il testo letto non e' la tab sconti: uso l'istantanea")
        return None
    out = []
    for r in righe:
        r = {(k or "").strip(): (v or "").strip() for k, v in r.items() if k}
        if r.get("id luogo"):
            r.setdefault("localita", r.get("località", ""))
            out.append({c: r.get(c, "") for c in COLONNE})
    return out


def leggi_istantanea():
    try:
        d = json.load(open(ISTANTANEA, encoding="utf-8"))
        return d.get("sconti", []) if isinstance(d, dict) else d
    except (OSError, ValueError):
        return []


def salva_istantanea(righe):
    os.makedirs(os.path.dirname(ISTANTANEA), exist_ok=True)
    with open(ISTANTANEA, "w", encoding="utf-8") as f:
        json.dump({"sconti": righe}, f, ensure_ascii=False, indent=1)
        f.write("\n")


def data_iso(v):
    """Le due forme che l'app legge (_fcDataIso): 31/3/2027 e 2027-03-31."""
    s = str(v or "").strip()
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        return f"{m[1]}-{m[2]}-{m[3]}"
    m = re.match(r"^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})$", s)
    return f"{m[3]}-{int(m[2]):02d}-{int(m[1]):02d}" if m else None


def scaduto(s, oggi):
    al = data_iso(s.get("valido_al"))
    return bool(al and al < oggi.isoformat())


def pillola(s):
    """«-20%» / «-€5», come _fcPill nell'app. Vuota se il foglio non dice."""
    v = str(s.get("valore") or "").strip().rstrip("%€ ").replace(",", ".")
    if not v:
        return ""
    if s.get("tipo") == "percentuale":
        return f"−{v}%"
    if s.get("tipo") == "fisso":
        return f"−{v} €"
    return ""


def _data_bella(v):
    iso = data_iso(v)
    if not iso:
        return str(v or "").strip()
    d = datetime.date.fromisoformat(iso)
    return f"{d.day} {G.MESI_LUNGHI[d.month - 1]} {d.year}"


def validita(s):
    dal, al = s.get("valido_dal"), s.get("valido_al")
    if dal and al:
        return f"Dal {_data_bella(dal)} al {_data_bella(al)}"
    if al:
        return f"Fino al {_data_bella(al)}"
    if dal:
        return f"Dal {_data_bella(dal)}"
    return ""


def _parole(s):
    return {p for p in G.slugify(s).split("-") if len(p) >= 3}


def realta_di(nome, realta):
    """La pagina corsi della stessa societa', se c'e' e se e' una sola:
    tutte le parole del nome del posto stanno nello slug della realta'
    («Scuola Sci Ski Leader» → ski-leader-scuola-sci-e-snowboard-…)."""
    p = _parole(nome)
    if not p:
        return None
    trovate = [(slug, r) for slug, r in realta.items() if p <= set(slug.split("-"))]
    return trovate[0] if len(trovate) == 1 else None


def posti(sconti, luoghi, realta, oggi):
    """Gli sconti vivi raggruppati per posto, in ordine di provincia e nome."""
    per_cod = {str(l.get("codice", "")).strip(): l for l in luoghi}
    gruppi = {}
    for s in sconti:
        cod = str(s.get("id luogo", "")).strip()
        if cod and not scaduto(s, oggi):
            gruppi.setdefault(cod, []).append(s)
    out = []
    for cod, ss in gruppi.items():
        l = per_cod.get(cod, {})
        nome = ss[0].get("place_name") or l.get("nome") or ""
        if not nome:
            continue
        rr = realta_di(l.get("nome") or nome, realta)
        logo = ""
        if rr and os.path.isfile(os.path.join(ROOT, "assets", "loghi", f"{rr[0]}.webp")):
            logo = f"/assets/loghi/{rr[0]}.webp"
        cat = (l.get("categoria") or "").split("›")[-1].strip()
        loc = next((s.get("localita") for s in ss if s.get("localita")), "") or LOCALITA.get(cod, "")
        out.append({
            "localita": loc,
            "cod": cod, "nome": nome, "sconti": ss,
            "citta": l.get("città") or l.get("citta") or "",
            "prov": (l.get("provincia") or "").upper(),
            "indirizzo": l.get("indirizzo") or "",
            "icona": l.get("icona") or "🎁", "cat": cat, "logo": logo,
            "realta": rr[1] if rr else None,
        })
    ordine = {s: i for i, s in enumerate(G.PROVINCE_PUBBLICATE)}
    out.sort(key=lambda x: (ordine.get(x["prov"], 99), x["nome"].lower()))
    return out


_CACHE = {}


def vantaggi_della_realta(url_pagina, oggi=None):
    """I posti con un vantaggio attivo che portano alla pagina corsi
    `url_pagina` (/corsi/<slug>.html). La usa genera_corsi.py per il
    riquadro sulla pagina della societa'. Legge l'istantanea della notte
    prima (data/sconti.json): genera_corsi gira prima di questo script,
    quindi uno sconto nuovo arriva sulla pagina della societa' al giro dopo,
    lo stesso ritardo di realta-pagine.json."""
    oggi = oggi or datetime.date.today()
    if oggi not in _CACHE:
        try:
            luoghi = json.load(open(LUOGHI, encoding="utf-8"))
        except (OSError, ValueError):
            luoghi = []
        try:
            realta = json.load(open(REALTA, encoding="utf-8"))
        except (OSError, ValueError):
            realta = {}
        _CACHE[oggi] = posti(leggi_istantanea(), luoghi, realta, oggi)
    return [p for p in _CACHE[oggi] if p["realta"] and p["realta"].get("url") == url_pagina]


# ─────────────────────────── pagina ───────────────────────────

CSS = """
.fc-hero{padding:132px 24px 56px;text-align:left}
.fc-hero .page-hero-inner{max-width:1080px;display:grid;grid-template-columns:1.05fr .95fr;gap:40px;align-items:center}
.fc-hero h1{font-family:'Playfair Display',serif;font-size:clamp(2.3rem,5vw,3.6rem);font-weight:800;
  color:#fff;line-height:1.05;margin:0 0 14px;letter-spacing:-.02em}
.fc-hero .fc-sotto{font-size:1.22rem;font-weight:700;color:#fff;line-height:1.4;margin:0 0 10px}
.fc-hero .fc-sotto2{font-size:1rem;color:rgba(255,255,255,.78);margin:0 0 22px;line-height:1.55}
.fc-btns{display:flex;flex-wrap:wrap;gap:10px}
.fc-btn{display:inline-flex;align-items:center;gap:8px;min-height:48px;padding:11px 20px;border-radius:12px;
  font-weight:700;text-decoration:none!important;font-size:1rem}
.page-hero .fc-btn.pieno,.fc-btn.pieno{background:#e8954a;color:#1a2d3a}
.page-hero .fc-btn.vuoto{border:1.5px solid rgba(255,255,255,.7);color:#fff}
.fc-btn.blu{background:#0f5c4d;color:#fff}
.fc-tessera{position:relative;margin:0;transform:rotate(-2.5deg);filter:drop-shadow(0 18px 30px rgba(0,0,0,.4))}
.fc-tessera img{display:block;width:100%;height:auto;border-radius:22px}
/* Il riquadro «Codice Tessera» del disegno e' vuoto: qui dice dove sta il codice vero. */
.fc-tessera figcaption{position:absolute;left:32.4%;right:6%;top:71.5%;height:12.5%;display:flex;
  align-items:center;justify-content:center;font-weight:700;color:#0f5c4d;font-size:clamp(.72rem,1.7vw,1rem);text-align:center}
.fc-fatti{display:flex;flex-wrap:wrap;gap:8px 18px;margin:22px 0 0;padding:0;list-style:none;color:rgba(255,255,255,.85);font-size:.95rem}
.fc-fatti li::before{content:"✓ ";color:#e9c46a;font-weight:800}
.fc-main{max-width:1080px;margin:0 auto;padding:48px 24px 24px}
.fc-main h2{font-family:'Playfair Display',serif;font-size:clamp(1.7rem,3.4vw,2.4rem);color:var(--navy,#1a2d3a);margin:0 0 6px}
.fc-main .fc-lead{color:var(--text-mid,#5a6a75);margin:0 0 22px;font-size:1.02rem}
/* section{padding:100px 24px} del CSS di sistema vale per ogni <section>: qui si azzera. */
.fc-sez{margin:0 0 56px;padding:0}
/* Ci si arriva da #v-<codice> (la pagina della societa'): sotto la nav fissa. */
.fc-v{scroll-margin-top:90px}
.fc-v{display:grid;grid-template-columns:200px 1fr;border:1px solid #e6dccf;border-radius:20px;overflow:hidden;background:#fff;margin:0 0 18px}
.fc-v-logo{display:flex;align-items:center;justify-content:center;background:linear-gradient(135deg,#f6eee2,#fbf6ef);padding:22px}
.fc-v-logo img{width:120px;height:120px;object-fit:contain;background:#fff;border-radius:18px;padding:10px;box-shadow:0 6px 18px rgba(0,0,0,.08)}
.fc-v-logo span{font-size:3.4rem;line-height:1}
.fc-v-corpo{padding:22px 26px}
.fc-v h3{font-family:'Playfair Display',serif;font-size:clamp(1.45rem,2.6vw,1.9rem);color:var(--navy,#1a2d3a);margin:0 0 4px;line-height:1.15}
.fc-v h3 b{color:#b4531a}
.fc-v-dove{font-weight:600;color:#4a5a66;margin:0 0 10px}
.fc-v-off{margin:0 0 4px;line-height:1.55}
.fc-v-quando{margin:0 0 14px;color:#5a6a75;font-size:.95rem}
.fc-v-azioni{display:flex;flex-wrap:wrap;align-items:center;gap:10px 18px}
.fc-v-azioni a.fc-link{color:var(--navy,#1a2d3a);font-weight:700;text-underline-offset:3px}
.fc-vuoto{padding:22px;border-radius:16px;background:#f6f1e9;border:1px dashed #d9c9b2}
.fc-passi{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin:0 0 18px;padding:0;list-style:none;counter-reset:p}
.fc-passi li{counter-increment:p;display:flex;gap:12px;align-items:flex-start;padding:18px;border:1px solid #e6dccf;border-radius:16px;background:#fff;line-height:1.45}
.fc-passi li::before{content:counter(p);flex:none;width:32px;height:32px;border-radius:50%;background:#dff0ea;color:#0f5c4d;
  font-weight:800;display:flex;align-items:center;justify-content:center}
.fc-passi b{display:block;color:var(--navy,#1a2d3a)}
.fc-store{display:flex;flex-wrap:wrap;gap:10px;align-items:center}
.fc-store img{display:block;height:44px;width:auto}
.fc-perche{padding:26px 28px;border-radius:20px;background:#eef5f2;border:1px solid #d5e7df}
.fc-perche h2{margin-bottom:10px}
.fc-perche p{max-width:760px;line-height:1.6;margin:0 0 10px}
.fc-faq dt{font-weight:700;color:var(--navy,#1a2d3a);margin:16px 0 4px}
.fc-faq dd{margin:0;line-height:1.55;max-width:760px}
.fc-attivita{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:12px;
  padding:22px 26px;border-radius:18px;background:#1a2d3a;color:#fff}
.fc-attivita p{margin:0;font-weight:700;font-size:1.05rem}
.fc-attivita a{color:#f4d58d;font-weight:700;white-space:nowrap}
@media(max-width:860px){
  .fc-hero .page-hero-inner{grid-template-columns:1fr;gap:28px}
  .fc-tessera{max-width:460px;transform:rotate(-1.5deg)}
  .fc-passi{grid-template-columns:1fr}
}
@media(max-width:600px){
  .fc-hero{padding:112px 18px 40px}
  .fc-main{padding:36px 18px 16px}
  .fc-v{grid-template-columns:1fr}
  .fc-v-logo{padding:16px;justify-content:flex-start}
  .fc-v-logo img{width:76px;height:76px}
  .fc-v-logo span{font-size:2.6rem}
  .fc-v-corpo{padding:16px 18px 20px}
  .fc-btn{flex:1 1 auto;justify-content:center}
}
"""


def dove_breve(p):
    """«Prato Nevoso» se il posto ha una localita', se no il comune."""
    return p["localita"] or p["citta"]


def dove_lungo(p):
    """«Prato Nevoso (Frabosa Sottana)»: la parola che si cerca, e il comune vero."""
    if p["localita"] and p["citta"] and p["localita"].lower() != p["citta"].lower():
        return f'{p["localita"]} ({p["citta"]})'
    return dove_breve(p)


def _dove(p):
    pezzi = [x for x in (p["cat"], dove_lungo(p)) if x]
    s = " · ".join(pezzi)
    nome_prov = G.PROVINCE_NOMI.get(p["prov"])
    if nome_prov and nome_prov.lower() != (p["citta"] or "").lower():
        s += f", provincia di {nome_prov}"
    return s


def _vantaggio(p):
    ss = p["sconti"]
    pill = next((pillola(s) for s in ss if pillola(s)), "")
    titolo = (f'<b>{e(pill)}</b> con {e(p["nome"])}' if pill else e(p["nome"]))
    offerte = "".join(
        f'<p class="fc-v-off">{e(s.get("descrizione") or "Un vantaggio per le famiglie con la tessera")}</p>'
        + (f'<p class="fc-v-quando">📅 {e(validita(s))}</p>' if validita(s) else "")
        for s in ss)
    if p["logo"]:
        logo = f'<img src="{e(p["logo"])}" alt="Il logo di {e(p["nome"])}" width="120" height="120" loading="lazy">'
    else:
        logo = f'<span aria-hidden="true">{e(p["icona"])}</span>'
    altri = []
    if p["realta"]:
        corto = re.split(r"\s+[-–]\s+", p["realta"]["nome"])[0]
        altri.append(f'<a class="fc-link" href="{e(p["realta"]["url"])}">I corsi di {e(corto)} →</a>')
    if p["indirizzo"] and p["citta"]:
        q = urllib.parse.quote_plus(f'{p["nome"]}, {p["indirizzo"]}, {p["citta"]}')
        altri.append(f'<a class="fc-link" href="https://www.google.com/maps/search/?api=1&amp;query={q}" '
                     'target="_blank" rel="noopener">Come arrivare</a>')
    return f"""<article class="fc-v" id="v-{e(p['cod'])}">
  <div class="fc-v-logo">{logo}</div>
  <div class="fc-v-corpo">
    <h3>{titolo}</h3>
    <p class="fc-v-dove">{e(_dove(p))}</p>
    {offerte}
    <div class="fc-v-azioni"><a class="fc-btn blu" href="{APP}" target="_blank" rel="noopener">Mostra la tessera in Ginetto</a>{''.join(altri)}</div>
  </div>
</article>"""


def _elenco(nomi):
    return nomi[0] if len(nomi) == 1 else ", ".join(nomi[:-1]) + " e " + nomi[-1]


def render(pp, nav, foot, css_sito):
    n = len(pp)
    prov = [G.PROVINCE_NOMI[s] for s in G.PROVINCE_PUBBLICATE if any(p["prov"] == s for p in pp)]
    titolo = "DAOP Family Card: la tessera gratuita con sconti per le famiglie | DAOP"
    if n:
        dove = f"in provincia di {_elenco(prov)}" if prov else "nel territorio DAOP"
        posti_brevi = [dove_breve(p) for p in pp if dove_breve(p)]
        if 0 < len(posti_brevi) <= 3:
            dove = G.a_citta(_elenco(posti_brevi)).strip() + ", " + dove
        descr = (f"La tessera gratuita delle famiglie DAOP, dentro l'app Ginetto: "
                 f"{'un vantaggio attivo' if n == 1 else f'{n} posti con un vantaggio'} {dove}.")
        # La coda si aggiunge solo se ci sta intera: tagliata a metà
        # («Si…») in pagina dei risultati si legge come un errore.
        if len(descr) + 36 <= 158:
            descr += " Si mostra alla cassa dal telefono."
    else:
        descr = ("La DAOP Family Card è la tessera digitale gratuita per le famiglie, dentro l'app Ginetto: "
                 "sconti e vantaggi nei posti convenzionati, da mostrare alla cassa dal telefono.")
    descr = G.trunc(descr, 158)
    robots = "index, follow" if n else "noindex, follow"
    img = f"{G.SITE_URL}/assets/ginetto/family-card.webp"

    if n:
        conto = "Un posto" if n == 1 else f"{n} posti"
        lead = (f"{conto} dove la tessera vale oggi"
                + (f", in provincia di {_elenco(prov)}" if prov else "")
                + ". Ne arrivano altri: questa pagina si aggiorna da sola.")
        vantaggi = "\n".join(_vantaggio(p) for p in pp)
    else:
        lead = "I vantaggi li offrono le attività del territorio, e stanno arrivando."
        vantaggi = ('<div class="fc-vuoto">In questo momento non ci sono vantaggi attivi: '
                    'i primi arrivano presto, e la tessera si accende da sola nell\'app.</div>')
    fatti = ["Gratis", "Dentro l'app Ginetto", "Nessun pagamento"]

    if n == 1:
        p = pp[0]
        dove_1 = G.a_citta(dove_breve(p)).strip() if dove_breve(p) else ""
        primo = (f"<p>Il primo vantaggio è {e(dove_1)}: "
                 f"{e(pillola(p['sconti'][0]) or 'uno sconto')} con {e(p['nome'])}, "
                 "secondo le condizioni scritte qui sopra.</p>")
    else:
        primo = ""

    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebPage", "@id": URL, "url": URL, "name": titolo, "description": descr,
         "inLanguage": "it", "image": img,
         "isPartOf": {"@type": "WebSite", "name": "DAOP", "url": G.SITE_URL}},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": G.SITE_URL + "/"},
            {"@type": "ListItem", "position": 2, "name": "DAOP Family Card", "item": URL}]},
    ]}

    return f"""<!DOCTYPE html>
<!-- PAGINA GENERATA da scripts/genera_family_card.py dal foglio, tab sconti.
     Le modifiche scritte a mano spariscono alla run successiva. -->
<html lang="it">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{e(titolo)}</title>
<meta name="description" content="{e(descr)}">
<meta name="robots" content="{robots}">
<link rel="canonical" href="{URL}">
<meta property="og:title" content="DAOP Family Card">
<meta property="og:description" content="{e(descr)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{URL}">
<meta property="og:locale" content="it_IT">
<meta property="og:site_name" content="DAOP">
<meta property="og:image" content="{img}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="{img}">
<link rel="icon" href="/assets/images/favicon-96.png" type="image/png" sizes="96x96">
<link rel="apple-touch-icon" href="/assets/images/apple-touch-icon.png">
<link rel="preload" href="/assets/fonts/dm-sans-normal-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/assets/css/daop-system.min.css">
<style>{css_sito}{G.PAGINA_CSS}{CSS}</style>
<script src="/assets/js/cookie-consent.js"></script>
<script src="/assets/js/daop-track.js" defer></script>
<script type="application/ld+json">
{json.dumps(ld, ensure_ascii=False, indent=1)}
</script>
</head>
<body>
{nav}
<main id="contenuto">
<header class="page-hero fc-hero">
  <div class="page-hero-inner">
    <div>
      <div class="ev-crumb" role="navigation" aria-label="Percorso"><a href="/">Home</a> › <span>DAOP Family Card</span></div>
      <h1>DAOP Family Card</h1>
      <p class="fc-sotto">La tessera gratuita delle famiglie DAOP: sconti e vantaggi nei posti del territorio.</p>
      <p class="fc-sotto2">Sta dentro Ginetto, l'app di DAOP. Si apre dal telefono e si mostra alla cassa: niente plastica, niente punti da raccogliere.</p>
      <div class="fc-btns">
        <a class="fc-btn pieno" href="#vantaggi">Dove vale ↓</a>
        <a class="fc-btn vuoto" href="{APP}" target="_blank" rel="noopener">Apri Ginetto →</a>
      </div>
      <ul class="fc-fatti">{''.join(f'<li>{e(f)}</li>' for f in fatti)}</ul>
    </div>
    <figure class="fc-tessera">
      <img src="/assets/ginetto/family-card.webp" alt="La DAOP Family Card con Ginetto e Briciola" width="1080" height="720" loading="eager" fetchpriority="high">
      <figcaption>Il tuo codice è nell'app</figcaption>
    </figure>
  </div>
</header>
<div class="fc-main">
  <section class="fc-sez" id="vantaggi" data-cta="family-card">
    <h2>Dove vale la tessera</h2>
    <p class="fc-lead">{e(lead)}</p>
    {vantaggi}
  </section>
  <section class="fc-sez">
    <h2>Come la trovi</h2>
    <p class="fc-lead">Tre tocchi, e la prima volta serve iscriversi: la tessera nasce con il tuo account.</p>
    <ol class="fc-passi">
      <li><span><b>Apri Ginetto</b>dal telefono, con l'app o su ginettoapp.it.</span></li>
      <li><span><b>Iscriviti gratis</b>basta l'email: la tessera è già pronta, col tuo codice.</span></li>
      <li><span><b>Tocca 🎫 in alto</b>e mostra la tessera alla cassa del posto convenzionato.</span></li>
    </ol>
    <div class="fc-store">
      <a href="{STORE_APPLE}" target="_blank" rel="noopener" aria-label="Scarica Ginetto dall'App Store"><img src="/assets/images/app-store-badge-it.svg" alt="Scarica su App Store" width="132" height="44" loading="lazy"></a>
      <a href="{STORE_PLAY}" target="_blank" rel="noopener" aria-label="Scarica Ginetto su Google Play"><img src="/assets/images/google-play-badge-it.png" alt="Disponibile su Google Play" width="114" height="44" loading="lazy"></a>
    </div>
  </section>
  <section class="fc-sez fc-perche">
    <h2>Perché c'è la Family Card</h2>
    <p>Con i bambini anche il costo di un corso, di una giornata sulla neve o di un pomeriggio fuori conta. La Family Card serve a trovare i posti del territorio che danno un vantaggio alle famiglie, e a farlo valere senza tessere da ritirare.</p>
    <p>Gli sconti li offrono le attività, ognuna con le sue condizioni, scritte qui sopra e nella tessera. Dentro Ginetto non si paga niente: la tessera non costa e non chiede dati di pagamento.</p>
    {primo}
  </section>
  <section class="fc-sez">
    <h2>Domande veloci</h2>
    <dl class="fc-faq">
      <dt>Quanto costa?</dt><dd>Niente. La tessera è gratuita e resta gratuita.</dd>
      <dt>Serve scaricare un'app?</dt><dd>Ginetto si apre anche dal browser, su <a href="{APP}" target="_blank" rel="noopener">ginettoapp.it</a>. Con l'app sul telefono la tessera è più a portata di mano alla cassa.</dd>
      <dt>Cosa mostro alla cassa?</dt><dd>La tessera aperta nell'app, col tuo codice. Lo sconto vale alle condizioni del posto, scritte nel vantaggio.</dd>
    </dl>
  </section>
  <section class="fc-sez fc-attivita">
    <p>Hai un'attività e vuoi offrire un vantaggio alle famiglie DAOP?</p>
    <a href="mailto:{MAIL}?subject={urllib.parse.quote('Un vantaggio per la DAOP Family Card')}">Scrivici a {MAIL} →</a>
  </section>
</div>
</main>
{foot}
<script>
function toggleMobile(){{var m=document.getElementById('mobile-menu');if(m)m.classList.toggle('open');}}
function closeMobile(){{var m=document.getElementById('mobile-menu');if(m)m.classList.remove('open');}}
</script>
</body>
</html>
"""


# ─────────────────────────── sitemap ───────────────────────────

def sitemap(indicizzata, cambiata, oggi):
    if not os.path.exists(SITEMAP):
        return
    s = open(SITEMAP, encoding="utf-8").read()
    ini = "  <!-- FAMILY-CARD:START (generato da scripts/genera_family_card.py — non modificare a mano) -->\n"
    fin = "  <!-- FAMILY-CARD:END -->\n"
    # Il lastmod si sposta solo quando la pagina cambia davvero.
    m = re.search(r"<!-- FAMILY-CARD:START.*?<lastmod>([\d-]+)</lastmod>", s, flags=re.S)
    lastmod = oggi.isoformat() if (cambiata or not m) else m[1]
    voce = (f"  <url>\n    <loc>{URL}</loc>\n    <lastmod>{lastmod}</lastmod>\n"
            "    <changefreq>weekly</changefreq>\n    <priority>0.7</priority>\n  </url>\n"
            if indicizzata else "")
    blocco = ini + voce + fin
    if "<!-- FAMILY-CARD:START" in s:
        s = re.sub(r"  <!-- FAMILY-CARD:START.*?<!-- FAMILY-CARD:END -->\n", lambda _: blocco, s,
                   count=1, flags=re.S)
    else:
        s, k = re.subn(r"(?=</urlset>)", lambda _: blocco, s, count=1)
        if k != 1:
            print("[family-card] sitemap: non trovo dove mettere la pagina")
            return
    open(SITEMAP, "w", encoding="utf-8").write(s)


def main(oggi=None):
    oggi = oggi or datetime.date.today()
    righe = leggi_foglio()
    if righe is None:
        righe = leggi_istantanea()
    else:
        salva_istantanea(righe)
    try:
        luoghi = json.load(open(LUOGHI, encoding="utf-8"))
    except (OSError, ValueError):
        luoghi = []
    try:
        realta = json.load(open(REALTA, encoding="utf-8"))
    except (OSError, ValueError):
        realta = {}
    pp = posti(righe, luoghi, realta, oggi)
    css, nav, foot = G._guscio()
    html_nuovo = render(pp, nav, foot, css)
    vecchio = open(PAGINA, encoding="utf-8").read() if os.path.exists(PAGINA) else ""
    cambiata = html_nuovo != vecchio
    if cambiata:
        open(PAGINA, "w", encoding="utf-8").write(html_nuovo)
    sitemap(bool(pp), cambiata, oggi)
    senza = [str(s.get("id luogo")) for s in righe
             if str(s.get("id luogo", "")).strip() not in {p["cod"] for p in pp} and not scaduto(s, oggi)]
    if senza:
        print(f"[family-card] sconti senza un luogo col CODICE giusto (non in pagina): {', '.join(senza)}")
    print(f"[family-card] family-card.html {'riscritta' if cambiata else 'invariata'}: "
          f"{len(pp)} posti con un vantaggio attivo"
          + ("" if pp else " (noindex, fuori sitemap)"))


if __name__ == "__main__":
    main()
