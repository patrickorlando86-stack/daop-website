// L'invariante fra robots e sitemap, nei DUE versi.
//
// Cosa difende. Il sito dichiara questa regola nel codice — sta scritta per
// esteso nel blocco CORSI di genera_corsi.py — ma fino al 31/08/2026 la
// applicava una sezione sola. Le altre no, e si vedeva:
//
//   . cinque pagine comune in noindex erano dentro la sitemap. Il blocco
//     PAGINE-COMUNE filtrava sulla soglia degli eventi, non sul robots, e una
//     pagina sopra soglia ma senza niente in programma va in noindex lo stesso.
//   . sei schede "ritirata" erano index, follow. Erano gia' fuori dalla
//     sitemap: era l'altro verso della stessa regola, rotto in silenzio.
//
// Nessuno dei due si vede guardando una pagina: si vede solo incrociando
// cinquecento file con la sitemap, che e' esattamente il lavoro che una prova
// deve fare al posto di una persona.
//
// PERCHE' UNA PROVA SOLA E NON DUE. Non sono due difetti, sono i due versi di
// un'affermazione unica: "la sitemap e' l'elenco delle pagine che chiediamo a
// Google di indicizzare". Separarli vorrebbe dire due file che possono
// divergere, e il verso B — quello dimenticato — e' proprio il piu' facile da
// non scrivere.
//
// QUELLO CHE LA PROVA NON PRETENDE, ed e' la parte che le impedisce di
// marcire. Non conta niente: non "27 pagine comune", non "sei ritirate", non
// "467 URL". Ogni numero scritto qui dentro sarebbe rosso la notte in cui una
// sagra finisce, cioe' quando il sito fa il suo mestiere. E' l'inciampo gia'
// pagato sei volte in questo repo — la copertura delle coordinate, il
// conteggio delle quattro porte, il robots delle pagine realta'. Qui si
// controlla il RAPPORTO fra due elenchi, che non ha una taglia giusta.
'use strict';

const fs = require('fs');
const path = require('path');
const { esito, RADICE, FUORI_DAL_SITO } = require('./_aiuto');

const SITE = 'https://www.daop.it';

// Cartelle che non sono il sito: sorgenti, dati, dipendenze delle prove, e le
// copie di lavoro dentro .claude/. L'elenco sta in _aiuto.js perche' lo usano
// in due (vedi il commento li'): scritto due volte, divergeva - ed e' successo.
const FUORI = FUORI_DAL_SITO;

function pagine(dir = RADICE, base = '') {
  const out = [];
  for (const voce of fs.readdirSync(dir, { withFileTypes: true })) {
    if (FUORI.includes(voce.name)) continue;
    const rel = base ? `${base}/${voce.name}` : voce.name;
    if (voce.isDirectory()) out.push(...pagine(path.join(dir, voce.name), rel));
    else if (voce.name.endsWith('.html')) out.push(rel);
  }
  return out;
}

// L'URL pubblica di un file. La home e' servita da "/" e in sitemap sta cosi'.
// L'indice di una cartella si annuncia con la barra, non col nome del file:
// /servizi/ e non /servizi/index.html (13/11/2026, la prima cartella col suo
// indice in sitemap). E' la stessa regola della home, un livello piu' giu'.
const urlDi = (rel) => '/' + rel.replace(/(^|\/)index\.html$/, '$1');

const robotsDi = (html) => {
  const m = html.match(/<meta\s+name="robots"\s+content="([^"]+)"/i);
  return m ? m[1].toLowerCase() : null;
};

module.exports = async function () {
  const st = esito();
  st.titolo("Sitemap e robots — l'invariante nei due versi");

  const xml = path.join(RADICE, 'sitemap.xml');
  if (!fs.existsSync(xml)) {
    st.ok(false, 'sitemap.xml esiste');
    return st;
  }
  const inSitemap = new Set(
    [...fs.readFileSync(xml, 'utf8').matchAll(/<loc>([^<]+)<\/loc>/g)]
      .map((m) => m[1].trim().replace(SITE, '')),
  );
  st.ok(inSitemap.size > 0, `sitemap.xml elenca ${inSitemap.size} URL`);

  const tutte = pagine();
  const meta = new Map();
  for (const rel of tutte) {
    meta.set(rel, robotsDi(fs.readFileSync(path.join(RADICE, rel), 'utf8').slice(0, 6000)));
  }

  // VERSO A — niente di escluso dentro l'elenco che diamo a Google.
  const dentroMaEscluse = tutte.filter(
    (r) => inSitemap.has(urlDi(r)) && (meta.get(r) || '').includes('noindex'),
  );
  st.ok(
    dentroMaEscluse.length === 0,
    'nessuna pagina noindex sta in sitemap' +
      (dentroMaEscluse.length ? ` — ${dentroMaEscluse.join(', ')}` : ''),
  );

  // VERSO B — tutto quello che si dichiara indicizzabile e' annunciato.
  //
  // Il confronto e' sulla dichiarazione ESPLICITA "index", non sull'assenza di
  // "noindex", e la differenza non e' un cavillo: le schede "spostata" non
  // hanno affatto il meta robots, ed e' deliberato (il commento nel generatore
  // dice perche': un noindex accanto a un canonical che punta altrove rischia
  // di propagarsi alla pagina di destinazione). Sono rimandi, non pagine, e
  // pretenderle in sitemap sarebbe pretendere il difetto. Fuori dal confronto
  // per lo stesso motivo lo sprite delle icone e il file di verifica di Search
  // Console, che non hanno nemmeno un titolo.
  const indexMaFuori = tutte.filter(
    (r) => (meta.get(r) || '').includes('index') &&
      !(meta.get(r) || '').includes('noindex') && !inSitemap.has(urlDi(r)),
  );
  st.ok(
    indexMaFuori.length === 0,
    'nessuna pagina index, follow resta fuori dalla sitemap' +
      (indexMaFuori.length ? ` — ${indexMaFuori.join(', ')}` : ''),
  );

  // E il corollario che tiene onesto l'elenco: una URL in sitemap deve esistere
  // su disco. Una pagina cancellata e non tolta dal suo blocco e' un 404
  // annunciato a Google, cioe' il modo piu' rapido di far smettere Google di
  // fidarsi della sitemap.
  const vive = new Set(tutte.map(urlDi));
  const fantasmi = [...inSitemap].filter((u) => !vive.has(u));
  st.ok(
    fantasmi.length === 0,
    'ogni URL in sitemap corrisponde a un file che esiste' +
      (fantasmi.length ? ` — ${fantasmi.join(', ')}` : ''),
  );

  // Un evento si apre sulla sua scheda, non sull'agenda (25/09/2026). Dal
  // giorno in cui ogni evento ha una scheda, un link /eventi.html#ev-... da
  // un'altra pagina e' un passaggio in piu' (Patrick: «e' un click in piu'
  // che e' inutile») e un atterraggio in mezzo a trecento righe. Solo
  // eventi.html usa le sue ancore, dentro se stessa. E il verso che conta
  // davvero: ogni scheda linkata esiste su disco.
  const allAgenda = [];
  const schedeMancanti = new Set();
  // «Cosa c'e' oggi» in coda alle schede: quelle di Cuneo vanno alla pagina
  // della loro provincia, le altre alla generale (OGGI_PROV_SCHEDE in
  // genera_eventi.py dice perche' solo Cuneo).
  const oggiSbagliato = [];
  for (const r of tutte) {
    const html = fs.readFileSync(path.join(RADICE, r), 'utf8');
    if (r !== 'eventi.html' && /href="(?:\/|\.\.\/)?eventi\.html#ev-/.test(html)) allAgenda.push(r);
    const coda = (html.match(/data-cta="vicini">.*?<p class="ev-vic-all">(.*?)<\/p>/s) || [])[1] || '';
    if (coda) {
      const giusto = coda.includes('/eventi-provincia-cuneo.html')
        ? '/eventi/oggi-provincia-cuneo.html' : '/eventi/oggi.html';
      const link = [...coda.matchAll(/href="(\/eventi\/oggi[^"]*)"/g)].map((m) => m[1]);
      if (link.length !== 1 || link[0] !== giusto) oggiSbagliato.push(r);
    }
    for (const m of html.matchAll(/href="\/eventi\/([a-z0-9-]+)\.html/g)) {
      if (!fs.existsSync(path.join(RADICE, 'eventi', `${m[1]}.html`))) schedeMancanti.add(m[1]);
    }
  }
  st.ok(allAgenda.length === 0,
    allAgenda.length
      ? `${allAgenda.length} pagine mandano un evento all'agenda invece che alla scheda — ${allAgenda.slice(0, 5).join(', ')}`
      : 'nessuna pagina manda un evento all\'agenda: si apre la sua scheda');
  st.ok(oggiSbagliato.length === 0,
    oggiSbagliato.length
      ? `${oggiSbagliato.length} schede col link «oggi» alla pagina sbagliata — ${oggiSbagliato.slice(0, 5).join(', ')}`
      : 'il link «oggi» delle schede va alla pagina giusta (Cuneo la sua, le altre la generale)');
  st.ok(schedeMancanti.size === 0,
    schedeMancanti.size
      ? `${schedeMancanti.size} schede linkate che non esistono — ${[...schedeMancanti].slice(0, 5).join(', ')}`
      : 'ogni scheda linkata esiste');

  // Non e' un'asserzione, e' il numero che rende leggibile il verde: se un
  // domani scende di colpo, e' li' che si guarda.
  const idx = tutte.filter((r) => (meta.get(r) || '').includes('index') &&
    !(meta.get(r) || '').includes('noindex')).length;
  console.log(`  --   ${tutte.length} pagine sul disco, ${idx} si dichiarano indicizzabili, ` +
    `${inSitemap.size} annunciate in sitemap`);

  return st;
};
