// eventi.html — le parti che vivono di JavaScript e che valida_jsonld.py non
// puo' vedere: righe che si aprono, link calendario ricostruito al volo,
// ricerca, filtri, vista calendario, ancore #ev-.
'use strict';

const fs = require('fs');
const path = require('path');
const { apri, esito, RADICE, piuGiorni } = require('./_aiuto');

module.exports = async function agenda(browser) {
  const r = esito();

  // ── telefono ──────────────────────────────────────────────────────────
  r.titolo('eventi.html — telefono 412px');
  let { ctx, page } = await apri(browser, 'eventi.html', 412);

  // Dal 25/09/2026 fra i filtri e il primo evento non c'e' piu' niente che
  // porti ALTROVE (Patrick: «troppi filtri nella prima pagina»): le righe
  // della provincia, di "quando" e dei paesi sono scese nell'indice in fondo.
  // Si controlla la posizione nel reso, non l'HTML: e' la stessa domanda
  // ("cosa vede chi apre la pagina?") e non dipende da come si chiamano i
  // blocchi il giorno che qualcuno ne rimette uno.
  const indice = await page.evaluate(() => {
    const ev = document.querySelector('.ev-hl-block, .event-card');
    const idx = document.querySelector('.ev-indice');
    const sopra = [...document.querySelectorAll('.ev-comuni a')].filter((a) =>
      a.compareDocumentPosition(ev) & Node.DOCUMENT_POSITION_FOLLOWING);
    return { c: !!idx, dopo: idx ? !!(ev.compareDocumentPosition(idx) & Node.DOCUMENT_POSITION_FOLLOWING) : false,
      sopra: sopra.map((a) => a.textContent.trim()) };
  });
  r.ok(indice.c && indice.dopo, indice.c
    ? (indice.dopo ? 'l\'indice delle zone sta sotto l\'agenda' : 'l\'indice delle zone è tornato sopra l\'agenda')
    : 'l\'indice delle zone non c\'è');
  r.ok(indice.sopra.length === 0, indice.sopra.length
    ? `pillole che portano altrove prima del primo evento: ${indice.sopra.slice(0, 6).join(', ')}`
    : 'prima del primo evento solo i filtri, nessuna pillola verso altre pagine');

  // La corsia "Appena aggiunti" (05/10/2026). Puo' mancare - sotto tre
  // candidati non si stampa - e allora non si pretende niente: nessun minimo.
  // Se c'e': solo eventi lontani (i vicini sono gia' in cima per data), ognuno
  // con la data scritta, l'ancora che esiste in agenda, e la corsia misurata.
  //
  // "Lontani" si conta dal giorno in cui la pagina e' NATA, non da oggi
  // (31/12/2026): la soglia e' di 8 giorni e la corsia non si rifiltra dopo,
  // quindi lanciando le prove la mattina prima della run un evento esattamente
  // sulla soglia era "entro la settimana" ed era rosso senza un guasto. Il
  // giorno lo dice eventi/oggi.html, scritta dalla stessa run.
  const generata = (fs.readFileSync(path.join(RADICE, 'eventi/oggi.html'), 'utf8')
    .match(/<main id="contenuto" data-generata="(\d{4}-\d{2}-\d{2})"/) || [])[1];
  r.ok(!!generata, `la run dice in che giorno ha girato (${generata || 'manca data-generata'})`);
  const nuovi = await page.evaluate((soglia) => {
    const b = document.querySelector('[data-rail="nuovi"]');
    if (!b) return null;
    const cards = [...b.querySelectorAll('.ev-hl-card')];
    return {
      cta: b.dataset.cta,
      visibili: b.querySelectorAll('.ev-hl-card:not(.is-hidden)').length === cards.length,
      vicini: cards.filter((c) => c.dataset.start <= soglia).map((c) => c.dataset.start),
      senzaData: cards.filter((c) => !/\d/.test(c.querySelector('.ev-hl-meta').textContent.split('·')[0])).length,
      orfane: cards.filter((c) => !document.getElementById(c.getAttribute('href').slice(1))).length,
      ordine: cards.every((c, i) => !i || cards[i - 1].dataset.start <= c.dataset.start),
    };
  }, piuGiorni(generata || new Date().toISOString().slice(0, 10), 7));
  if (nuovi) {
    r.ok(nuovi.cta === 'nuovi', 'appena aggiunti: la corsia porta data-cta="nuovi"');
    r.ok(nuovi.visibili, 'appena aggiunti: il JS delle corsie non la nasconde');
    r.ok(nuovi.vicini.length === 0, nuovi.vicini.length
      ? `appena aggiunti: eventi entro la settimana, già in cima: ${nuovi.vicini.join(', ')}`
      : 'appena aggiunti: solo eventi da qui a più di una settimana');
    r.ok(nuovi.senzaData === 0, `appena aggiunti: ${nuovi.senzaData} card senza la data`);
    r.ok(nuovi.orfane === 0, `appena aggiunti: ${nuovi.orfane} card verso un'ancora che non c'è`);
    r.ok(nuovi.ordine, 'appena aggiunti: in ordine di data');
  } else {
    console.log('  nota appena aggiunti: corsia assente stanotte (meno di tre candidati)');
  }

  const prima = page.locator('.event-card').first();
  r.ok(await prima.locator('.ev-det').evaluate((d) => d.hidden), 'il dettaglio parte chiuso');

  // Dal 12/12/2026 il dettaglio non sta nella pagina: arriva da
  // assets/eventi-dettagli.json alla prima apertura. Nella pagina resta solo
  // «Scheda completa», che e' anche quello che si vede se il file non arriva.
  // eventi.html sopra i 2 MB perde la sua parte finale in Google.
  const dimensione = fs.statSync(path.join(RADICE, 'eventi.html')).size;
  r.ok(dimensione < 1800 * 1000,
    `eventi.html pesa ${Math.round(dimensione / 1000)} KB (Googlebot legge i primi 2000)`);
  const segnaposto = await page.locator('#ev-dettagli').getAttribute('data-src');
  r.ok(/^\/assets\/eventi-dettagli\.json\?v=\w+$/.test(segnaposto || ''),
    'il segnaposto dei dettagli porta il file con la versione');
  const dettagli = JSON.parse(fs.readFileSync(path.join(RADICE, 'assets', 'eventi-dettagli.json'), 'utf8'));
  const idPrima = await prima.getAttribute('id');
  r.ok(Boolean(dettagli[idPrima]), 'il file ha il dettaglio della prima riga');
  r.ok(!(await prima.locator('.ev-det .event-desc').count()),
    'la descrizione non sta nella pagina');
  // Il link calendario e' la sola base: i campi li mette il JS all'apertura
  // della riga. Se qualcuno rimettesse l'URL intero nell'href tornerebbero i
  // 144 KB (ora nel file dei dettagli), e questa prova se ne accorge.
  const href0 = (dettagli[idPrima].match(/class="event-act ev-gcal" href="([^"]*)"/) || [])[1];
  r.ok(href0 === 'https://calendar.google.com/calendar/render?action=TEMPLATE',
    'href calendario e\' la sola base finche\' la riga e\' chiusa');

  await prima.locator('.ev-row').click();
  await prima.locator('.ev-det .ev-gcal').waitFor({ timeout: 5000 });
  await page.waitForTimeout(150);
  r.ok(!(await prima.locator('.ev-det').evaluate((d) => d.hidden)), 'il dettaglio si apre al tocco');
  r.ok(await prima.locator('.ev-row').evaluate((b) => b.getAttribute('aria-expanded') === 'true'),
    'aria-expanded segue l\'apertura');

  const cal = await prima.locator('.ev-gcal').evaluate((a) =>
    Object.fromEntries(new URL(a.href).searchParams.entries()));
  const dati = await prima.evaluate((c) => ({
    start: c.dataset.start, end: c.dataset.end,
    nome: c.querySelector('.ev-name').textContent.trim(),
    descr: c.querySelector('.event-desc').textContent.trim(),
  }));
  r.ok(cal.text === dati.nome, 'calendario: il titolo e\' il nome dell\'evento');
  const fine = new Date(dati.end + 'T00:00:00');
  fine.setDate(fine.getDate() + 1);
  const isoFine = fine.getFullYear() + String(fine.getMonth() + 1).padStart(2, '0') +
                  String(fine.getDate()).padStart(2, '0');
  // Google vuole la fine ESCLUSIVA: il giorno dopo l'ultimo. Sbagliarlo
  // accorcia ogni sagra di un giorno nel calendario di chi la salva.
  r.ok(cal.dates === dati.start.replace(/-/g, '') + '/' + isoFine,
    `calendario: date ${cal.dates}, fine esclusiva`);
  r.ok(cal.details === dati.descr.slice(0, 900), 'calendario: descrizione presa dal DOM');
  r.ok(!!cal.location, 'calendario: il luogo c\'e\'');

  await prima.locator('.ev-row').click();
  await page.waitForTimeout(100);
  r.ok(await prima.locator('.ev-det').evaluate((d) => d.hidden), 'il dettaglio si richiude');

  const tot = await page.locator('.event-card').count();
  await page.fill('#ev-q', 'alessandria');
  await page.waitForTimeout(300);
  const visti = await page.locator('.event-card:not(.is-hidden)').count();
  r.ok(visti > 0 && visti < tot, `la ricerca restringe: ${visti}/${tot}`);
  r.ok(/\d+ eventi? in agenda/.test(await page.textContent('#events-count')), 'il contatore si aggiorna');
  await page.fill('#ev-q', '');
  await page.waitForTimeout(300);
  r.ok(await page.locator('.event-card:not(.is-hidden)').count() === tot,
    'svuotando la ricerca tornano tutte');

  await page.selectOption('#f-dove', 'cn');
  await page.waitForTimeout(300);
  const cn = await page.locator('.event-card:not(.is-hidden)').count();
  r.ok(cn > 0 && cn < tot, `filtro provincia: ${cn}/${tot}`);
  r.ok(await page.$eval('#f-dove', (s) => s.classList.contains('is-on')), 'la tendina attiva si evidenzia');
  await page.selectOption('#f-dove', 'all');
  await page.waitForTimeout(200);

  // Filtro "Weekend": una sagra che comincia venerdi' e arriva a domenica resta
  // (si confronta la sovrapposizione, non l'inizio), ma la sua sezione si chiama
  // ancora "venerdi'", e senza una riga che lo spieghi sembra un filtro rotto -
  // segnalato il 20/08/2026, "filtro weekend e vedo giovedi'". Il numero a
  // destra dell'intestazione, poi, e' quello scritto dal generatore: con un
  // filtro attivo diceva 13 dove se ne vedevano 8.
  await page.selectOption('#f-quando', 'weekend');
  await page.waitForTimeout(300);
  const sezioni = await page.$$eval('.ev-day:not(.is-hidden)', (gs) => gs.map((g) => ({
    giorno: g.dataset.day,
    nota: (g.querySelector('.ev-daynote') || {}).textContent || '',
    scritto: (g.querySelector('.ev-daycount') || {}).textContent || '',
    vivi: String(g.querySelectorAll('.event-card:not(.is-hidden)').length),
  })));
  r.ok(sezioni.every((s) => s.scritto === s.vivi),
    `col filtro attivo ogni giorno conta quello che mostra (${sezioni.length} sezioni)`);
  const sab = await page.evaluate(() => {
    const d = new Date(); d.setHours(0, 0, 0, 0);
    const g = d.getDay();
    const s = new Date(d); s.setDate(d.getDate() + (g === 0 ? -1 : 6 - g));
    return s.getFullYear() + '-' + String(s.getMonth() + 1).padStart(2, '0') +
           '-' + String(s.getDate()).padStart(2, '0');
  });
  r.ok(sezioni.every((s) => (s.giorno !== 'in-corso' && s.giorno < sab)
    ? /weekend/.test(s.nota) : s.nota === ''),
    `la nota spiega tutti e soli i giorni prima di sabato ${sab}`);
  await page.selectOption('#f-quando', 'all');
  await page.waitForTimeout(300);
  r.ok(await page.locator('.ev-daynote').count() === 0,
    'tolto il filtro, la nota sparisce');
  r.ok(await page.locator('.event-card:not(.is-hidden)').count() === tot,
    'tolto il filtro tornano tutte le schede');

  // ── "Solo gratuiti" ───────────────────────────────────────────────────
  // Il comando si stampa solo se DIVIDE, e la prova guarda l'invariante nei due
  // versi: se e' acceso deve togliere almeno una dozzina di righe, se e' spento
  // quelle righe non devono esserci. Cosi' non diventa rossa a novembre, quando
  // in agenda resteranno due eventi a pagamento e la casella sparira' da
  // se': e' lo stesso difetto — una prova che pretende un'uniformita' che il
  // sito ha smesso di volere — gia' corretto sulla copertura delle coordinate.
  const prezzi = await page.evaluate(() => ({
    tot: document.querySelectorAll('.event-card').length,
    gratis: document.querySelectorAll('.event-card[data-free="1"]').length,
    accesa: !document.getElementById('ev-gratis-box').hidden,
    classe: document.getElementById('ev-toolbar').classList.contains('has-gratis'),
  }));
  const aPagamento = prezzi.tot - prezzi.gratis;
  r.ok(prezzi.accesa === (aPagamento >= 12 && aPagamento < prezzi.tot),
    `"Solo gratuiti" c'e' quando divide: ${aPagamento} righe a pagamento su ${prezzi.tot},`
    + ` casella ${prezzi.accesa ? 'accesa' : 'spenta'}`);
  r.ok(prezzi.classe === prezzi.accesa,
    'la classe has-gratis segue la casella (se no la ricerca cede il posto a nessuno)');

  if (prezzi.accesa) {
    // La barra e' appiccicosa: un controllo in piu' che la faccia crescere si
    // paga su OGNI schermata di scorrimento. A 412px le tre tendine occupano
    // 372px esatti, quindi la casella sta nella prima riga accanto alla
    // ricerca: qui si misura l'altezza renderizzata, non l'HTML — e' la lezione
    // della barra delle azioni che con l'HTML giusto veniva alta 915px.
    const altezze = await page.evaluate(() => {
      const b = document.getElementById('ev-toolbar');
      const con = Math.round(b.getBoundingClientRect().height);
      b.classList.remove('has-gratis');
      document.getElementById('ev-gratis-box').hidden = true;
      const senza = Math.round(b.getBoundingClientRect().height);
      document.getElementById('ev-gratis-box').hidden = false;
      b.classList.add('has-gratis');
      return { con, senza };
    });
    r.ok(altezze.con === altezze.senza,
      `la casella non fa crescere la barra appiccicosa: ${altezze.con}px con, ${altezze.senza}px senza`);

    // 900ms e non 400: l'URL si riscrive con mezzo secondo di ritardo, perche'
    // la ricerca scrive a ogni lettera e i browser limitano quante volte al
    // minuto si puo' toccare la cronologia.
    await page.click('#f-gratis');
    await page.waitForTimeout(900);
    const soloGratis = await page.locator('.event-card:not(.is-hidden)').count();
    r.ok(soloGratis === prezzi.gratis,
      `il filtro lascia esattamente le righe gratuite: ${soloGratis}/${prezzi.tot}`);
    // Il filtro e la riga devono dire la stessa cosa: e' la ragione per cui il
    // prezzo si legge in un posto solo (e_gratuito) nel generatore. Un
    // cartellino che manca su una riga rimasta vuol dire due letture divergenti.
    r.ok(await page.$$eval('.event-card:not(.is-hidden)',
      (cs) => cs.every((c) => c.querySelector('.ev-pill.is-free'))),
      'ogni riga rimasta porta il cartellino "Gratuito"');
    r.ok(await page.$eval('#ev-gratis-box', (l) => l.classList.contains('is-on')),
      'la casella attiva si evidenzia come le tendine');
    // L'URL segue i filtri: e' il link che si manda in giro senza scriverlo.
    r.ok(/(^|[?&])gratis=1([&]|$)/.test(await page.evaluate(() => location.search)),
      `l'URL porta gratis=1 (${await page.evaluate(() => location.search)})`);
    await page.click('#f-gratis');
    await page.waitForTimeout(900);
    r.ok(await page.locator('.event-card:not(.is-hidden)').count() === prezzi.tot,
      'togliendo la spunta tornano tutte');
    r.ok(!/gratis=/.test(await page.evaluate(() => location.search)),
      "e il parametro sparisce dall'URL");
  }

  // Prestazioni: due convenzioni che si smontano per distrazione.
  // La scheda si prende in fondo all'elenco e non a un indice fisso: il 21/08/2026
  // la prova cercava la 201esima su un'agenda scesa a 199 eventi, e la run
  // notturna e' diventata rossa per il calendario, non per un difetto. Il numero
  // di eventi in agenda cala da solo a fine stagione: qualunque indice scritto a
  // mano e' una data di scadenza.
  r.ok(await page.locator('.event-card').nth(tot - 1)
    .evaluate((c) => getComputedStyle(c).contentVisibility) === 'auto',
    `content-visibility:auto sulle schede (l'ultima delle ${tot})`);
  r.ok(/^\d+px$/.test(await page.evaluate(() =>
    getComputedStyle(document.documentElement).getPropertyValue('--ev-sticky').trim())),
    '--ev-sticky viene misurata dopo il primo disegno');

  // Sul telefono non c'e' :hover: il colore di categoria dev'esserci comunque.
  const bordo = await prima.locator('.ev-row').evaluate((b) => getComputedStyle(b).borderLeftColor);
  r.ok(bordo !== 'rgba(0, 0, 0, 0)' && bordo !== 'transparent',
    'il bordo di categoria si vede senza hover');

  await page.click('#v-cal');
  await page.waitForTimeout(400);
  r.ok(await page.locator('.ev-cal-grid').count() === 1, 'la vista calendario disegna la griglia');
  r.ok(await page.locator('.ev-cal-day.has').count() > 0, 'il calendario segna i giorni pieni');

  // Un giorno scelto. I gruppi dell'agenda sono per data di INIZIO: una sagra
  // che il 22 c'e' ancora sta nel gruppo del 16, o in "gia' iniziati". Lasciare
  // accese quelle intestazioni voleva dire rispondere "domenica 16 agosto" a chi
  // ha chiesto il 22, che e' il difetto per cui questa prova esiste.
  const pieni = await page.$$eval('.ev-cal-day.has', (bs) => bs
    .map((b) => ({ k: b.dataset.giorno, n: Number(b.querySelector('.ev-cal-n').textContent || 0) }))
    .sort((a, b) => b.n - a.n));
  if (pieni.length) {
    const g = pieni[0].k; // il giorno piu' pieno: e' li' che la divisione si vede
    await page.click(`.ev-cal-day[data-giorno="${g}"]`);
    await page.waitForTimeout(500);
    const vista = await page.evaluate(() => {
      const visibile = (e) => !e.hidden && getComputedStyle(e).display !== 'none';
      const capi = [...document.querySelectorAll('.ev-dayhead')].filter(visibile);
      const gruppi = [...document.querySelectorAll('.ev-day:not(.is-hidden)')];
      const y = (e) => e.getBoundingClientRect().top;
      return {
        deiGruppi: capi.filter((h) => h.closest('.ev-day')).length,
        nomi: capi.map((h) => h.querySelector('.ev-dayname').textContent),
        somma: capi.reduce((s, h) => s + Number(h.querySelector('.ev-daycount').textContent), 0),
        righe: document.querySelectorAll('.event-card:not(.is-hidden)').length,
        primo: gruppi.length ? gruppi.reduce((a, b) => (y(a) <= y(b) ? a : b)).dataset.day : null,
      };
    });
    r.ok(vista.deiGruppi === 0, 'con un giorno scelto le intestazioni dei gruppi si spengono');
    r.ok(vista.nomi.length > 0 &&
      new RegExp('\\b' + Number(g.slice(8)) + '\\b').test(vista.nomi[0]),
      `il primo capo e' il giorno scelto: "${vista.nomi[0]}"`);
    r.ok(vista.somma === vista.righe,
      `i capi contano tutte le righe mostrate: ${vista.somma}/${vista.righe}`);
    r.ok(vista.primo === g,
      'in cima sta il gruppo del giorno scelto, non quello di chi era iniziato prima');
    await page.click('[data-tutto]');
    await page.waitForTimeout(400);
    r.ok(await page.$$eval('.ev-day:not(.is-hidden) .ev-dayhead',
      (hs) => hs.some((h) => getComputedStyle(h).display !== 'none')),
      'tornando al mese le intestazioni dei giorni tornano');
  }
  await page.click('#v-agenda');
  await page.waitForTimeout(300);

  // content-visibility non deve impedire di arrivare a una scheda lontana.
  const id = await page.locator('.event-card').nth(Math.min(30, tot - 1)).getAttribute('id');
  await page.evaluate((x) => { location.hash = x; }, id);
  await page.waitForTimeout(500);
  r.ok(await page.evaluate((x) => !document.getElementById(x).querySelector('.ev-det').hidden, id),
    'un\'ancora #ev- apre la riga puntata');
  r.ok(await page.evaluate((x) => {
    const a = document.getElementById(x).querySelector('.ev-gcal');
    return !a || a.href.includes('&text=');
  }, id), 'arrivando da un\'ancora il link calendario risulta compilato');

  // Arrivando DA UN'ALTRA PAGINA su una riga lontana (25/09/2026): le pagine
  // di intenzione mandano a /eventi.html#ev-... gli eventi senza scheda, e la
  // riga si apriva ma si atterrava migliaia di pixel sopra («non si sa
  // dove»). Si misura nel reso: il titolo dell'evento sta nello schermo e
  // sotto tutto quello che e' appiccicoso (nav, barra, testa del giorno). La
  // riga e' l'ultima dell'agenda, cioe' il caso peggiore: tutte le stime di
  // content-visibility stanno in mezzo.
  const lontana = await page.locator('.event-card').last().getAttribute('id');
  const base = page.url().split('#')[0];
  await page.goto('about:blank');
  await page.goto(`${base}#${lontana}`);
  await page.waitForTimeout(2000);
  const atterra = await page.evaluate((x) => {
    const t = document.getElementById(x).querySelector('.ev-name').getBoundingClientRect();
    const tetto = Math.max(0, ...[...document.querySelectorAll('nav, #ev-toolbar, .ev-dayhead')]
      .filter((e) => /fixed|sticky/.test(getComputedStyle(e).position))
      .map((e) => e.getBoundingClientRect())
      .filter((q) => q.top < innerHeight / 2 && q.bottom > 0 && q.bottom <= t.top + 1 + 400)
      .map((q) => (q.bottom <= t.bottom ? q.bottom : 0)));
    return { top: Math.round(t.top), bottom: Math.round(t.bottom), tetto: Math.round(tetto), h: innerHeight };
  }, lontana);
  r.ok(atterra.top >= atterra.tetto && atterra.bottom <= atterra.h,
    `da un'altra pagina si atterra sulla riga: titolo a ${atterra.top}px, `
    + `sotto un tetto di ${atterra.tetto}px, schermo alto ${atterra.h}px`);
  await ctx.close();

  // ── la provincia si sceglie per nome ──────────────────────────────────
  // 11/09/2026, chiesto da Giovanni. Due punti, e nessuna prova qui conta
  // niente: "tre pillole" o "quattro opzioni" sarebbero rosse il giorno che
  // apre la quarta provincia, cioe' quando il sito fa la cosa giusta.
  //
  // L'invariante forte e' che i DUE posti in cui una provincia si sceglie -
  // la tendina della barra e la riga "La tua provincia" - la chiamino allo
  // stesso modo. Tiene insieme anche il resto: se uno dei due tornasse a
  // "Prov. AL" la prova e' rossa, e non c'e' un elenco di nomi da aggiornare
  // qui dentro quando ne nasce una nuova.
  r.titolo('eventi.html — scegliere la propria provincia');
  ({ ctx, page } = await apri(browser, 'eventi.html', 412));

  const righe = await page.$$eval('.ev-scorc-row', (rs) => rs.map((x) => ({
    lab: (x.querySelector('.ev-comuni-lab') || {}).textContent || '',
    voci: [...x.querySelectorAll('.ev-comuni a')].map((a) => ({
      testo: a.textContent.trim(), href: a.getAttribute('href'),
    })),
  })));
  const prov = righe.find((x) => /provincia/i.test(x.lab));
  const altre = righe.find((x) => /^quando$/i.test(x.lab.trim()));
  r.ok(!!prov && !!altre,
    `le scorciatoie sono due righe etichettate (${righe.map((x) => x.lab).join(' | ')})`);

  // La prima richiesta di Giovanni: dalle scorciatoie si va alla pagina di
  // TUTTA l'agenda della provincia, non a quella delle sole sagre - che a
  // Cuneo e' il 20% del lavoro del curatore.
  // Dal 25/09 l'indice ha anche un gruppo "Solo sagre e feste", apposta e
  // con quel nome: la regola vale per le righe che promettono la provincia
  // o un giorno.
  const sagre = [prov, altre].filter(Boolean).flatMap((x) => x.voci)
    .filter((v) => /sagre-provincia/.test(v.href));
  r.ok(sagre.length === 0, sagre.length
    ? `scorciatoie che promettono la provincia e consegnano le sagre: ${sagre.map((v) => v.testo).join(', ')}`
    : 'nessuna scorciatoia manda alla pagina delle sole sagre');
  const fuoriposto = (prov ? prov.voci : []).filter((v) => !/^\/eventi-provincia-[a-z-]+\.html$/.test(v.href));
  r.ok(prov && fuoriposto.length === 0, fuoriposto.length
    ? `voci nella riga della provincia che non portano a una pagina provincia: ${fuoriposto.map((v) => v.href).join(', ')}`
    : 'ogni voce di "La tua provincia" porta alla sua pagina provincia');

  // Le due righe sono complementari: una voce sola, in un posto solo.
  const doppie = (prov ? prov.voci : []).map((v) => v.href)
    .filter((h) => (altre ? altre.voci : []).some((v) => v.href === h));
  r.ok(doppie.length === 0, doppie.length
    ? `voci ripetute nelle due righe: ${doppie.join(', ')}`
    : 'nessuna voce compare in tutte e due le righe');

  const opzioni = await page.$$eval('#f-dove option', (os) => os
    .filter((o) => o.value !== 'all')
    .map((o) => ({ val: o.value, testo: o.textContent.trim() })));
  const sigle = opzioni.filter((o) => /^prov\b/i.test(o.testo)
    || o.testo.toLowerCase() === o.val);
  r.ok(opzioni.length > 0 && sigle.length === 0, !opzioni.length
    ? 'la tendina delle province non ha nessuna voce'
    : sigle.length
      ? `la tendina chiede di sapere la sigla: ${sigle.map((o) => o.testo).join(', ')}`
      : `le ${opzioni.length} province della tendina si leggono per esteso`);

  // Il cuore: stesso nome nei due posti. Solo in questo verso - la tendina
  // elenca le province che hanno eventi oggi, la riga le elenca tutte.
  const scollate = opzioni.filter((o) => !(prov ? prov.voci : [])
    .some((v) => v.testo === o.testo));
  r.ok(scollate.length === 0, scollate.length
    ? `la tendina e le pillole chiamano la stessa provincia in due modi: ${scollate.map((o) => o.testo).join(', ')}`
    : 'tendina e pillole chiamano le province allo stesso modo');
  await ctx.close();

  // ── "Vicino a me" ─────────────────────────────────────────────────────
  // Si riapre la pagina con una spia sulla Geolocation API: la regola numero
  // uno e' che la posizione non si chieda da sola. Il resto si prova dal
  // ripiego "parti da un comune", che non ha bisogno di permessi ed e' la
  // stessa strada che percorre chi il permesso l'ha negato.
  r.titolo('eventi.html — vicino a me');
  ({ ctx, page } = await apri(browser, 'eventi.html', 412, () => {
    window.__geo = 0;
    if (navigator.geolocation) {
      navigator.geolocation.getCurrentPosition = function () { window.__geo++; };
    }
  }));

  r.ok(await page.evaluate(() => window.__geo) === 0,
    'la posizione NON si chiede al caricamento (serve un tocco)');

  // Le coordinate arrivano da due colonne del foglio che si compilano a mano:
  // una riga che le lascia vuote non e' un difetto del generatore, e' una cella
  // da riempire — geo_attrs() stampa quello che trova, e senza le due colonne la
  // riga resta fuori dal raggio, che e' il comportamento voluto. Pretendere qui
  // il 100% rendeva la run notturna rossa alla prima riga incompleta: successo
  // il 26/08/2026, 186 su 188, con il sito che faceva la cosa giusta. Quello che
  // questa prova deve ancora intercettare e' la regressione vera, cioe'
  // geo_attrs() che smette di stampare: li' la copertura crolla, non scende di
  // due righe. Quindi una soglia, e le righe scoperte stampate come nota.
  const COPERTURA_MIN = 0.95;
  const conCoord = await page.locator('.event-card[data-lat][data-lon]').count();
  const tutte = await page.locator('.event-card').count();
  r.ok(tutte > 0 && conCoord >= Math.ceil(tutte * COPERTURA_MIN),
    `le righe portano le loro coordinate: ${conCoord}/${tutte}`
    + ` (soglia ${Math.ceil(tutte * COPERTURA_MIN)})`);
  if (conCoord < tutte) {
    const scoperte = await page.evaluate(() => Array.from(
      document.querySelectorAll('.event-card:not([data-lat]), .event-card:not([data-lon])'))
      // data-citta viaggia insieme alle coordinate — geo_attrs() stampa i tre
      // attributi o nessuno — quindi qui la citta' si legge dalla riga.
      .map((c) => `${(c.querySelector('.ev-line') || {}).textContent || ''}`
        .split('·')[0].trim() + ` — ${c.querySelector('.ev-name').textContent}`));
    console.log(`  --   ${scoperte.length} righe senza coordinate `
      + '(Lat/Lng da riempire nel foglio, non un difetto del generatore):');
    scoperte.slice(0, 8).forEach((x) => console.log('       ' + x));
  }
  r.ok(await page.locator('#ev-geo').isVisible(), 'il controllo compare quando il JS c\'e\'');

  // L'ordine del documento prima di toccare qualsiasi cosa: serve piu' sotto a
  // dimostrare che il raggio non riordina niente.
  const ordine0 = await page.evaluate(() =>
    Array.from(document.querySelectorAll('.event-card')).map((c) => c.id));

  // L'elenco dei comuni si costruisce all'apertura, non al caricamento.
  r.ok(await page.locator('#ev-geo-list option').count() === 0,
    'l\'elenco dei comuni non si costruisce al caricamento');
  await page.locator('#ev-geo-alt').click();
  await page.waitForTimeout(200);
  r.ok(await page.locator('#ev-geo-list option').count() > 0,
    'l\'elenco dei comuni si costruisce alla prima apertura');

  // Un comune con eventi: gradini, conteggi, e il filtro che filtra davvero.
  const primoComune = await page.locator('#ev-geo-list option').first().getAttribute('value');
  await page.fill('#ev-geo-q', primoComune);
  await page.waitForTimeout(350);
  r.ok((await page.locator('#ev-geo-from').textContent()).includes(primoComune),
    `il centro e' il comune scelto (${primoComune})`);

  const chip = page.locator('#ev-geo-chips button[aria-pressed="true"]');
  r.ok(await chip.count() === 1, 'un gradino solo e\' quello attivo');
  const attivo = parseInt(await chip.textContent(), 10);
  // Il gradino di partenza si sceglie sui dati: da un paese piccolo un raggio
  // stretto darebbe una pagina vuota, ed e' il difetto tipico di questi filtri.
  r.ok(await page.locator('.event-card:not(.is-hidden)').count() > 0,
    `il raggio di partenza (${attivo} km) non lascia la pagina vuota`);
  r.ok(/\(\d+\)/.test(await page.locator('#ev-geo-chips button').first().textContent()),
    'ogni gradino porta il suo conteggio: non si sceglie al buio');

  // La prova che conta: nessuna riga mostrata sta oltre il raggio, e ognuna
  // dichiara la propria distanza.
  const sbagliate = await page.evaluate((rag) => {
    const fuori = [];
    document.querySelectorAll('.event-card:not(.is-hidden)').forEach((c) => {
      const t = c.querySelector('.ev-km');
      if (!t) return fuori.push('riga senza distanza');
      const m = t.textContent.match(/a (\d+) km/);
      if (m && Number(m[1]) > rag) fuori.push(m[1] + ' km');
    });
    return fuori;
  }, attivo);
  r.ok(sbagliate.length === 0,
    `nessuna riga mostrata sta oltre il raggio (${sbagliate.slice(0, 3).join(', ') || 'ok'})`);

  // Il raggio filtra, non riordina: l'agenda e' un calendario e l'ordine di un
  // calendario e' la data (le righe "in corso" stanno in cima per gruppo, non
  // per data, quindi l'ordine giusto e' quello che il generatore ha scritto).
  // Le righe rimaste devono essere una sottosequenza di quell'ordine: se un
  // giorno qualcuno ordinasse per vicinanza, questa prova diventa rossa.
  const rimaste = await page.evaluate(() =>
    Array.from(document.querySelectorAll('.event-card:not(.is-hidden)')).map((c) => c.id));
  let k = -1;
  const inOrdine = rimaste.every((id) => {
    const i = ordine0.indexOf(id);
    if (i <= k) return false;
    k = i;
    return true;
  });
  r.ok(inOrdine && rimaste.length > 0,
    'il raggio filtra e non riordina: nessuna riga vicina scavalca le altre');

  // Un raggio stretto piu' una categoria stretta e' il modo piu' facile di
  // arrivare a zero: li' si deve dire dove sta la roba, non lasciare il vuoto.
  await page.selectOption('#f-tipo', 'laboratori');
  await page.waitForTimeout(300);
  if (await page.locator('.event-card:not(.is-hidden)').count() === 0) {
    const hint = await page.locator('#ev-geo-hint').textContent();
    r.ok(/Entro \d+ km/.test(hint),
      `a zero risultati dice dove guardare: "${hint}"`);
  }
  await page.selectOption('#f-tipo', 'all');
  await page.waitForTimeout(200);

  // Un comune che in agenda non c'e' deve dirlo, non restare muto.
  await page.fill('#ev-geo-q', 'Zzzznonesiste');
  await page.waitForTimeout(300);
  r.ok((await page.locator('#ev-geo-note').textContent()).includes('Nessun evento'),
    'un comune senza eventi lo dice invece di restare muto');

  // La ✕ rimette tutto com'era, distanze comprese.
  await page.fill('#ev-geo-q', primoComune);
  await page.waitForTimeout(300);
  await page.locator('#ev-geo-clear').click();
  await page.waitForTimeout(300);
  r.ok(await page.locator('.event-card:not(.is-hidden)').count() === tutte,
    'la ✕ rimette tutte le righe');
  r.ok(await page.locator('.ev-km').count() === 0, 'la ✕ toglie anche le distanze dalle righe');
  r.ok(await page.evaluate(() => window.__geo) === 0,
    'in tutto questo la posizione non e\' mai stata chiesta');
  await ctx.close();

  // ── il bottone resta in vista (26/12/2026) ────────────────────────────
  // «Quando vado giu' non rimane fisso»: sta nella barra appiccicosa, e da
  // meta' elenco il tocco deve riportare dove si vedono km, comune e note.
  // Se no il filtro si accende (o fallisce) fuori dallo schermo.
  r.titolo('eventi.html — "Vicino a me" fisso nella barra');
  for (const larga of [320, 360, 390, 412]) {
    ({ ctx, page } = await apri(browser, 'eventi.html', larga));
    const b = await page.evaluate(() => {
      const barra = document.getElementById('ev-toolbar');
      const su = (id) => Math.round(document.getElementById(id).getBoundingClientRect().top);
      return { alta: Math.round(barra.getBoundingClientRect().height),
        tendine: [su('f-quando'), su('f-dove'), su('f-tipo')],
        sborda: document.documentElement.scrollWidth - window.innerWidth };
    });
    r.ok(new Set(b.tendine).size === 1 && b.alta <= 160 && b.sborda <= 0,
      `${larga}px: le tre tendine su una riga sola, barra di ${b.alta}px`);
    await ctx.close();
  }
  for (const esito of ['trovata', 'negata']) {
    ({ ctx, page } = await apri(browser, 'eventi.html', 390, esito === 'trovata'
      ? () => { navigator.geolocation.getCurrentPosition = (ok) =>
        setTimeout(() => ok({ coords: { latitude: 44.7633, longitude: 8.7886, accuracy: 50 } }), 700); }
      : () => { navigator.geolocation.getCurrentPosition = (ok, no) => no({ code: 1 }); }));
    await page.evaluate(() => window.scrollTo({ top: 6000, behavior: 'instant' }));
    await page.waitForTimeout(300);
    const giu = await page.evaluate(() => {
      const g = document.getElementById('ev-geo-go').getBoundingClientRect();
      return { su: g.top, fuori: document.getElementById('ev-geo').getBoundingClientRect().bottom };
    });
    r.ok(giu.su > 60 && giu.su < 300 && giu.fuori < 0,
      `scorrendo il bottone resta in vista (a ${Math.round(giu.su)}px dall'alto)`);
    await page.locator('#ev-geo-go').click();
    if (esito === 'trovata') {
      r.ok(await page.locator('.dv-avviso[open] .dv-ruota').isVisible(),
        'mentre cerca, la rotellina gira al centro dello schermo');
    } else {
      // Il difetto del 26/12/2026: la tastiera si apriva da sola sopra
      // l'elenco intero, e sembrava il risultato della ricerca.
      r.ok(await page.locator('.dv-avviso[open]').isVisible()
        && !(await page.locator('.dv-ruota').isVisible())
        && await page.evaluate(() => document.activeElement.id !== 'ev-geo-q'),
        'posizione negata: lo dice l\'avviso, e la tastiera non si apre da sola');
      await page.locator('[data-dv="comune"]').click();
    }
    await page.waitForTimeout(1600);
    r.ok(await page.locator('.dv-avviso[open]').count() === 0, `posizione ${esito}: l'avviso si chiude`);
    const poi = await page.evaluate(() => ({
      riga: document.getElementById('ev-geo').getBoundingClientRect().top,
      barra: document.getElementById('ev-toolbar').getBoundingClientRect().bottom,
      go: document.getElementById('ev-geo-go').textContent,
      acceso: document.getElementById('ev-geo-go').classList.contains('is-on'),
      campo: !document.getElementById('ev-geo-q').hidden,
      da: document.getElementById('ev-geo-from').textContent,
      fuoco: document.activeElement.id,
    }));
    r.ok(poi.riga >= poi.barra - 1 && poi.riga < 500,
      `posizione ${esito}: il tocco riporta alla riga dei km, non coperta dalla barra`);
    r.ok(esito === 'trovata' ? poi.acceso && /Entro \d+ km/.test(poi.go)
      : !poi.acceso && poi.campo && poi.fuoco === 'ev-geo-q',
      `posizione ${esito}: ${esito === 'trovata' ? `il bottone dice il raggio («${poi.go}»)` : 'si apre la scelta del comune'}`);
    if (esito === 'trovata') r.ok(/zona .+/.test(poi.da), `si legge dove ti ha trovato: «${poi.da}»`);
    await ctx.close();
  }

  // ── desktop ───────────────────────────────────────────────────────────
  r.titolo('eventi.html — desktop 1280px');
  ({ ctx, page } = await apri(browser, 'eventi.html', 1280));
  // I paesi: nel DOM e visibili senza aprire niente (i primi; la coda sta
  // sotto "+ altri N", che Google segue lo stesso).
  const paesi = page.locator('.ev-indice .ev-comuni a[href^="/eventi/comune/"]');
  if (await paesi.count()) {
    r.ok(await paesi.first().isVisible(), 'i link ai comuni sono nell\'indice e si vedono');
  }

  // ?gratis=1 preimpostato da link. Vale la regola numero uno dei preset: si
  // imposta solo un valore che esiste davvero, quindi se la casella e' spenta
  // (fuori stagione) il parametro si ignora e la pagina apre intera, invece di
  // lasciare un filtro attivo con il suo comando invisibile.
  await page.goto(page.url().split('?')[0] + '?gratis=1&utm_source=prova');
  await page.waitForTimeout(700);
  const dopo = await page.evaluate(() => ({
    accesa: !document.getElementById('ev-gratis-box').hidden,
    spuntata: document.getElementById('f-gratis').checked,
    viste: document.querySelectorAll('.event-card:not(.is-hidden)').length,
    gratis: document.querySelectorAll('.event-card[data-free="1"]').length,
    tot: document.querySelectorAll('.event-card').length,
    utm: new URLSearchParams(location.search).get('utm_source'),
  }));
  r.ok(dopo.spuntata === dopo.accesa,
    "?gratis=1 imposta la casella solo se in questo momento c'e'");
  r.ok(dopo.viste === (dopo.accesa ? dopo.gratis : dopo.tot),
    `il link apre gia' filtrato: ${dopo.viste} righe`);
  // La querystring si MODIFICA, non si riscrive: cancellare gli utm_* mezzo
  // secondo dopo il caricamento faceva sparire l'attribuzione della campagna.
  r.ok(dopo.utm === 'prova', "gli utm_* di chi arriva da una campagna restano nell'URL");
  await ctx.close();

  // ── letta il giorno dopo ──────────────────────────────────────────────
  // L'agenda la scrive il generatore di notte, ma la run parte con ore di
  // ritardo: la mattina dopo la pagina contiene ancora gli eventi finiti ieri,
  // e apriva con "venerdi' 11 settembre" letto di sabato (12/09/2026). Si
  // simula quella mattina spostando l'orologio della pagina al giorno dopo la
  // fine piu' vicina, cioe' il primo giorno in cui qualche riga e' finita.
  // Nessun conteggio: si controllano rapporti fra il file e la pagina.
  r.titolo('eventi.html — letta il giorno dopo');
  const { orologio } = require('./_aiuto');
  const html = fs.readFileSync(path.join(RADICE, 'eventi.html'), 'utf8');
  const nelFile = [...html.matchAll(
    // La classe puo' portare altro dietro: "event-card is-ongoing" sono proprio
    // le righe gia' iniziate, cioe' quelle che togliFiniti() tocca.
    /<article class="event-card[^"]*" id="([^"]+)"[^>]*? data-start="([^"]+)" data-end="([^"]+)"/g)]
    .map((m) => ({ id: m[1], start: m[2], end: m[3] }));
  const piuUno = (iso) => piuGiorni(iso, 1);
  const domani = piuUno(nelFile.map((x) => x.end).sort()[0]);

  ({ ctx, page } = await apri(browser, 'eventi.html', 412, orologio(domani)));
  const st = await page.evaluate(() => {
    const d = new Date();
    return {
      oggi: d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') +
            '-' + String(d.getDate()).padStart(2, '0'),
      contatore: document.getElementById('events-count').textContent,
      gruppi: Array.from(document.querySelectorAll('#events-list > .ev-day')).map((g) => ({
        giorno: g.dataset.day,
        nome: (g.querySelector('.ev-dayname') || {}).textContent || '',
        conta: (g.querySelector('.ev-daycount') || {}).textContent || '',
        schede: Array.from(g.querySelectorAll('.event-card'))
          .map((c) => ({ id: c.id, start: c.dataset.start, end: c.dataset.end })),
      })),
    };
  });
  r.ok(st.oggi === domani, `l'orologio della pagina segna ${st.oggi} (atteso ${domani})`);
  const inPagina = st.gruppi.flatMap((g) => g.schede);
  const finite = inPagina.filter((c) => c.end < domani);
  r.ok(finite.length === 0, finite.length
    ? `${finite.length} schede gia' finite restano in agenda: ${finite.slice(0, 3).map((c) => c.id).join(', ')}`
    : 'nessuna scheda finita prima di oggi resta in agenda');
  const ids = new Set(inPagina.map((c) => c.id));
  const perse = nelFile.filter((x) => x.end >= domani && !ids.has(x.id));
  r.ok(perse.length === 0, perse.length
    ? `${perse.length} schede ancora vive sparite: ${perse.slice(0, 3).map((x) => x.id).join(', ')}`
    : `tutte le schede ancora vive restano (${ids.size})`);
  r.ok(st.gruppi.every((g) => g.giorno === 'in-corso' || g.giorno >= domani),
    'nessun gruppo intitolato a un giorno passato');
  r.ok(st.gruppi.every((g) => g.giorno === 'in-corso'
    ? g.schede.every((c) => c.start < domani)
    : g.schede.every((c) => c.start === g.giorno)),
  'ogni scheda sta nel gruppo giusto: il suo giorno d\'inizio, o "gia\' iniziati"');
  const corso = st.gruppi.findIndex((g) => g.giorno === 'in-corso');
  const datati = st.gruppi.some((g) => g.giorno !== 'in-corso');
  r.ok(corso === -1 || corso === (datati ? 1 : 0),
    `"gia' iniziati" subito dopo il giorno piu' vicino, come lo mette il generatore (posizione ${corso})`);
  if (corso !== -1) {
    const inizi = st.gruppi[corso].schede.map((c) => c.start);
    r.ok(inizi.every((s, i) => i === 0 || inizi[i - 1] <= s),
      '"gia\' iniziati" resta in ordine di inizio');
  }
  r.ok(st.gruppi.every((g) => g.conta === String(g.schede.length)),
    'ogni intestazione conta le schede che ha sotto');
  r.ok(st.gruppi.every((g) => /^Oggi · /.test(g.nome) === (g.giorno === domani)),
    '"Oggi" sta solo sul gruppo di oggi');
  r.ok(st.contatore.startsWith(ids.size + ' '), `il contatore dice ${st.contatore.trim()}`);
  // Una riga passata sotto "gia' iniziati" deve dirlo come quelle che il
  // generatore ci ha messo stanotte, se no in quel gruppo convivono due
  // specie di righe per la stessa cosa.
  const segni = await page.$$eval('#events-list .event-card', (cs) => cs.map((c) => ({
    corso: c.closest('.ev-day').dataset.day === 'in-corso',
    classe: c.classList.contains('is-ongoing'),
    pillole: c.querySelectorAll('.ev-pill.is-live').length,
    riga: (c.querySelector('.ev-line') || {}).textContent || '',
    end: c.dataset.end,
  })));
  r.ok(segni.every((s) => s.classe === s.corso && s.pillole === (s.corso ? 1 : 0)),
    '"In corso" (classe e una pillola) su tutte e sole le righe gia\' iniziate');
  r.ok(segni.filter((s) => s.corso).every((s) =>
    (s.end === domani) === s.riga.split(' · ').includes('ultimo giorno')),
  '"ultimo giorno" su tutte e sole le righe gia\' iniziate che finiscono oggi');
  await ctx.close();

  // Se l'orologio dice che e' finito tutto, non si toglie niente: e' un
  // orologio sbagliato, e una pagina vuota non aiuta nessuno.
  const dopoTutto = piuUno(nelFile.map((x) => x.end).sort().pop());
  ({ ctx, page } = await apri(browser, 'eventi.html', 412, orologio(dopoTutto)));
  const restano = await page.locator('#events-list .event-card').count();
  r.ok(restano === nelFile.length,
    `con tutto finito (orologio al ${dopoTutto}) la pagina non si svuota: ${restano}/${nelFile.length}`);
  await ctx.close();

  return r;
};
