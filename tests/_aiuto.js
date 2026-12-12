// Impalcatura condivisa delle prove di fumo.
//
// Il sito e' statico e si apre da file://, quindi non serve un server: basta
// impedire ogni richiesta verso l'esterno. Le locandine stanno su Supabase e
// in CI non vanno scaricate - 300 immagini per una prova che non le guarda -
// quindi al loro posto arriva un pixel, che tiene i tempi bassi e rende la
// prova indipendente dal fatto che il bucket risponda.
'use strict';

const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const RADICE = path.resolve(__dirname, '..');

// Un PNG 1x1: sostituisce ogni locandina.
const PIXEL = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==',
  'base64');

async function avvia() {
  return chromium.launch({
    // In CI Playwright usa il browser che si e' installato da solo. In un
    // ambiente che ne ha gia' uno pronto si passa da CHROMIUM_PATH, cosi' la
    // prova non scarica niente.
    executablePath: process.env.CHROMIUM_PATH || undefined,
    args: ['--no-sandbox', '--disable-dev-shm-usage'],
  });
}

// `prima` e' uno script iniettato prima del caricamento: serve a spiare cosa
// fa la pagina mentre parte - per esempio se chiede la posizione da sola, che
// e' proprio quello che non deve fare.
async function apri(browser, file, larghezza = 412, prima = null) {
  const ctx = await browser.newContext({
    viewport: { width: larghezza, height: 915 },
    deviceScaleFactor: 2,
    isMobile: larghezza < 700,
    hasTouch: larghezza < 700,
  });
  const page = await ctx.newPage();
  if (prima) await page.addInitScript(prima);
  // fetch() da una pagina aperta da file:// non parte nemmeno: Chromium non
  // lo permette, e la richiesta non arriva alla route qui sotto. Online la
  // pagina e' su https e il problema non c'e'. Dal 12/12/2026 eventi.html
  // carica i dettagli delle righe con fetch('/assets/...'), quindi qui le
  // richieste che cominciano per '/' si girano su un'origine finta, che la
  // route serve dal repo come fa con gli script.
  await page.addInitScript(() => {
    if (location.protocol !== 'file:') return;
    const vero = window.fetch.bind(window);
    window.fetch = (u, o) => vero(typeof u === 'string' && u.startsWith('/')
      ? 'http://sito.prova' + u : u, o);
  });
  await page.route('**/*', (route) => {
    const u = route.request().url();
    if (u.startsWith('http://sito.prova/')) {
      const vero = path.join(RADICE, decodeURIComponent(new URL(u).pathname));
      const cors = { 'Access-Control-Allow-Origin': '*' };
      if (vero.startsWith(RADICE) && fs.existsSync(vero) && fs.statSync(vero).isFile()) {
        return route.fulfill({ path: vero, headers: cors });
      }
      return route.fulfill({ status: 404, headers: cors, body: '' });
    }
    if (u.startsWith('file://')) {
      // Le pagine generate linkano gli asset alla radice
      // (/assets/js/daop-vicino.js): da file:// quello diventa
      // file:///assets/... e risponde 404, ed e' la trappola descritta in
      // CLAUDE.md a proposito di GA4. Qui si rimappano sul repo, cosi' le
      // prove caricano gli stessi script che vanno online invece di girare su
      // una pagina a cui manca meta' del JavaScript.
      let p = decodeURIComponent(new URL(u).pathname);
      // Su Windows un src="/assets/..." dentro una pagina aperta da
      // file:///C:/... si risolve sulla RADICE DEL DISCO e non su quella del
      // repo: il browser chiede file:///C:/assets/js/daop-vicino.js. Senza
      // togliere quel "/C:" il join qui sotto costruisce un percorso che non
      // esiste, la richiesta va in 404 e la pagina gira senza meta' del suo
      // JavaScript - e le prove passano lo stesso, perche' quasi tutte
      // guardano l'HTML. Verificato il 20/08/2026: window.daopVicino era
      // undefined e la prova del "vicino a me" cadeva in timeout su un
      // datalist che nessuno aveva riempito. In CI (Linux) il pathname e'
      // gia' /assets/... e questa riga non fa niente.
      const disco = p.match(/^\/[A-Za-z]:(\/.*)$/);
      if (disco) p = disco[1];
      if (!path.normalize(p).startsWith(path.normalize(RADICE))) {
        const vero = path.join(RADICE, p);
        if (fs.existsSync(vero) && fs.statSync(vero).isFile()) {
          return route.fulfill({ path: vero });
        }
      }
      return route.continue();
    }
    if (/\.(jpe?g|png|webp|avif|gif)(\?|$)/i.test(u)) {
      return route.fulfill({ status: 200, contentType: 'image/png', body: PIXEL });
    }
    return route.abort();
  });
  await page.goto('file://' + path.join(RADICE, file), { waitUntil: 'load', timeout: 120000 });
  await page.waitForTimeout(400);
  return { ctx, page };
}

// Raccoglitore dei risultati: conta e stampa, senza far uscire il processo a
// meta' - chi chiama decide alla fine.
function esito() {
  const stato = { passati: 0, falliti: [] };
  stato.ok = (cond, msg) => {
    if (cond) {
      stato.passati++;
      console.log('  ok   ' + msg);
    } else {
      stato.falliti.push(msg);
      console.log('  FALLITO  ' + msg);
    }
  };
  stato.titolo = (t) => console.log('\n' + t);
  return stato;
}

// L'orologio della pagina spostato a un giorno scelto: parte dalle 10 e poi
// scorre. Serve alle prove "letta il giorno dopo" - la run notturna parte con
// ore di ritardo, e quello che si prova e' la pagina di ieri letta oggi. Va
// passato come `prima` ad apri().
function orologio(iso) {
  return `(() => {
    const D = Date, base = new D('${iso}T10:00:00').getTime(), t0 = D.now();
    class Finto extends D {
      constructor(...a) { if (a.length) super(...a); else super(base + D.now() - t0); }
      static now() { return base + D.now() - t0; }
    }
    window.Date = Finto;
  })();`;
}

// Una data ISO spostata di n giorni, senza passare dal fuso orario.
function piuGiorni(iso, n) {
  const t = new Date(iso + 'T12:00:00Z');
  t.setUTCDate(t.getUTCDate() + n);
  return t.toISOString().slice(0, 10);
}

// Due viste, UNA definizione di `.claude` - che e' il nome che mancava.
//
// Perche' sta qui e non in ogni prova (19/09/2026): la lista era scritta due
// volte con due contenuti diversi - sitemap.js ne saltava sette, porte.js due -
// e nessuna delle due conosceva `.claude`. Dentro `.claude/worktrees` git tiene
// le copie di lavoro di altri rami: sono pagine vere, con dentro l'HTML di un
// altro giorno, e le prove le leggevano come se fossero il sito pubblicato. Il
// 19/09 erano TRE rossi su undici - fra cui un elenco di 24 file che nessuno
// pubblica - e il costo non e' il rosso in se': e' che un rosso vero in mezzo a
// quelli non si distingue piu'.
//
// `node_modules` e `.git` c'erano gia': il nome che mancava era `.claude`.
//
// COPIE_DI_LAVORO: quello che non e' il repo com'e' scritto - git, le copie di
// lavoro degli altri rami, le dipendenze. Non e' roba di nessuno: e' roba di
// un altro giorno, e chiunque cammini per cartelle deve saltarla.
// FUORI_DAL_SITO: quelle piu' le cartelle che stanno nel repo ma non sono
// pagine che qualcuno apre (sorgenti e dati). La usa chi cerca il SITO
// PUBBLICATO, non chi cerca i file del repo.
const COPIE_DI_LAVORO = ['.git', '.claude', 'node_modules'];
const FUORI_DAL_SITO = [...COPIE_DI_LAVORO,
                        'tests', 'scripts', 'contenuti', 'data', 'assets'];

module.exports = { avvia, apri, esito, RADICE, orologio, piuGiorni,
                   FUORI_DAL_SITO, COPIE_DI_LAVORO };
