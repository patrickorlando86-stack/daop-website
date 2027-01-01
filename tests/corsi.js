// /corsi.html: i corsi che durano una stagione, una pagina sola.
//
// Quello che si prova qui non e' "la pagina si apre": sono le quattro decisioni
// su cui e' costruita, cioe' quelle che qualcuno smonterebbe per distrazione.
//
//   1. UNA pagina, non una per corso. Non si controlla qui (non c'e' niente da
//      guardare in una pagina che non esiste), ma e' il motivo per cui questa
//      pagina e' fatta cosi': N pagine su template identico col nome scambiato
//      sono scaled content abuse, e i corsi sono la cosa piu' fotocopiabile che
//      abbiamo ("Under 8", "Under 10", "Under 12" della stessa societa').
//   2. Un comando si stampa quando DIVIDE, non quando l'elenco e' lungo.
//   3. L'eta' si CALCOLA da annate + stagione, non si copia dal foglio.
//   4. Nei referenti vanno i NOMI, mai i numeri di telefono.
//   5. Quello che sta in pagina sono CORSI, e ogni realta' ha la sua ancora.
//   6. La riga chiusa porta TRE dati, e sono i tre dei filtri: disciplina,
//      eta', comune. Niente giorni, niente orari, niente nome della societa'.
//   7. Non esistono due livelli di scheda. La presenza e' una sola.
//
// La quinta e' nata da un guasto vero, e le prime quattro non l'avevano preso.
// Il 20/08/2026 alle 02:49 la run notturna ha pubblicato qui le 895 schede del
// catalogo Luoghi al posto dei 5 corsi della PGS Roccavione: la tab del foglio
// era diventata illeggibile, gviz aveva risposto col primo foglio del documento
// e il generatore si era accontentato della colonna 'Nome'. Le quattro prove
// sopra sono passate tutte — l'eta' e i referenti non c'erano, quindi non
// avevano niente da controllare, e i filtri c'erano perche' 895 schede stanno
// sopra la soglia. Passare a vuoto e passare non sono la stessa cosa, e una
// prova che non sa distinguere le due e' una prova che non serve.
//
// La quarta e' l'unica che vale come impegno verso persone vere: sulle
// locandine di partenza c'erano cinque cellulari di volontarie e, a confronto
// con la stagione prima, erano cambiati quasi tutti. Se un giorno qualcuno li
// rimettesse in pagina, questa prova diventa rossa.
'use strict';

const fs = require('fs');
const path = require('path');
const { apri, esito, RADICE } = require('./_aiuto');

// Il contrasto si MISURA sul reso, non si legge nel CSS.
//
// Il breadcrumb dei corsi e' nato con testo rgb(26,45,58) — il colore del body
// — sopra un hero che parte da rgb(30,51,66): contrasto 1,07:1, cioe'
// letteralmente lo stesso colore dello sfondo. L'HTML era corretto, il CSS
// leggendolo sembrava a posto (`.co-crumb a{color:inherit}`), e nessuna prova
// se n'e' accorta per una settimana. E' lo stesso genere di guasto della barra
// delle azioni alta 915px: si vede solo misurando quello che il browser
// disegna.
//
// La trappola dentro la trappola: `.co-crumb a{color:inherit}` e
// `.page-hero a{color:var(--gold)}` hanno la STESSA specificita' (0,1,1), e la
// prima arriva dopo. La regola che doveva salvare il link se lo riportava nel
// buio lasciandogli solo la sottolineatura — da cui l'aspetto di link blu
// slavato, che e' il sintomo sbagliato da inseguire.
//
// Si pretende il 4,5:1 di WCAG AA per il testo normale, e si misura contro la
// PRIMA tappa del gradiente, che e' la piu' scura: il caso peggiore per un
// testo chiaro.
const AA = 4.5;

async function contrastoCrumb(page, sel) {
  return page.evaluate((s) => {
    const el = document.querySelector(s);
    if (!el) return null;
    const hero = el.closest('.page-hero');
    if (!hero) return null;
    // Con la fascia illustrata (24/09/2026) il fondo non e' piu' un gradiente
    // ma un disegno, e il colore solido sta in background-color: e' quello su
    // cui le briciole stanno davvero sul telefono. Senza questo ripiego la
    // prova confrontava il testo chiaro col BIANCO e diceva 1:1.
    const cs = getComputedStyle(hero);
    const g = cs.backgroundImage.match(/rgb\((\d+),\s*(\d+),\s*(\d+)\)/)
      || cs.backgroundColor.match(/rgba?\((\d+),\s*(\d+),\s*(\d+)(?:,\s*1)?\)$/);
    const bg = g ? [+g[1], +g[2], +g[3]] : [255, 255, 255];
    const lin = (v) => {
      v /= 255;
      return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
    };
    const L = (c) => 0.2126 * lin(c[0]) + 0.7152 * lin(c[1]) + 0.0722 * lin(c[2]);
    const misura = (n) => {
      const p = getComputedStyle(n).color.match(/[\d.]+/g).map(Number);
      let a = p.length > 3 ? p[3] : 1;
      // ogni opacity da qui all'hero moltiplica l'alfa: e' il modo in cui il
      // difetto si nascondeva (colore chiaro ma opacity del padre bassa).
      for (let x = n; x && x !== hero; x = x.parentElement) {
        a *= parseFloat(getComputedStyle(x).opacity);
      }
      const eff = [0, 1, 2].map((i) => p[i] * a + bg[i] * (1 - a));
      const [hi, lo] = [L(eff), L(bg)].sort((m, q) => q - m);
      return Math.round(((hi + 0.05) / (lo + 0.05)) * 100) / 100;
    };
    const link = el.querySelector('a');
    return { traccia: misura(el), link: link ? misura(link) : null };
  }, sel);
}

module.exports = async function corsi(browser) {
  const r = esito();
  const file = path.join(RADICE, 'corsi.html');
  if (!fs.existsSync(file)) {
    // La pagina nasce solo quando il foglio ha una tab "Attivita". Finche' non
    // c'e', non si inventa un rosso: si dice che si e' saltato.
    console.log('\ncorsi.html — non presente, prove saltate');
    return r;
  }

  r.titolo('corsi.html — telefono 412px');
  const { ctx, page } = await apri(browser, 'corsi.html', 412);

  const schede = await page.locator('.event-card').count();
  r.ok(schede > 0, `${schede} corsi in pagina`);

  // ── il francobollo e' un'icona, non un'emoji ───────────────────────────
  // Fino al 28/08/2026 i corsi erano l'ultima superficie del sito col
  // segnaposto a emoji: l'agenda le aveva perse mesi prima ("si vedevano
  // diverse su ogni sistema operativo ed erano il segnale piu' evidente di
  // sito fatto in casa", vedi ICONS in genera_eventi.py) e i corsi, nati dopo,
  // non avevano mai fatto quel passaggio.
  //
  // La prova MISURA il reso invece di leggere l'HTML, ed e' la lezione della
  // barra delle azioni alta 915px: un SVG senza viewBox, o senza una regola che
  // lo dimensioni, esce grande quanto il suo contenitore o alto zero, con
  // l'HTML perfettamente giusto.
  // Il confronto e' "si disegna come un'emoji", non "e' un simbolo":
  // Extended_Pictographic da solo prende anche il TM di "MISP™", che nel
  // foglio e' un marchio scritto da chi organizza e non un pittogramma nostro
  // (l'ha fatto diventare rossa la prima volta che e' girata). Emoji_Presentation
  // sono quelli che il carattere disegna a colori da soli, i regional indicator
  // sono le bandiere, e FE0F e' la richiesta esplicita di presentazione emoji su
  // un simbolo che di suo sarebbe testo. Restano fuori, e devono restarci: →,
  // ←, ·, ✕ e ★ sono tipografia, e il sito li usa.
  const EMOJI = /[\p{Emoji_Presentation}\p{Regional_Indicator}]|\p{Extended_Pictographic}️/u;
  // IL DISEGNO PUO' ESSERE DI DUE SPECIE, e la prova le conosce tutte e due.
  // Fino all'08/09/2026 cercava solo un <svg>: era giusto finche' i francobolli
  // erano pittogrammi, ed e' diventato rosso il giorno che e' arrivata la prima
  // ILLUSTRAZIONE (assets/icone/movimento.webp), cioe' quando il meccanismo del
  // 07/09 ha fatto la cosa per cui esiste. E' l'ottava volta che una prova qui
  // pretende un'uniformita' che il sito ha smesso di volere.
  //
  // Il vecchio rosso diceva anche «fuori misura: 0x0», e quello 0 NON era una
  // misura: veniva dal ripiego di questa stessa funzione quando l'svg non c'e'.
  // Misurato in un browser vero, le illustrazioni sono 52x52 e caricano. Quindi
  // si misura l'elemento che c'e' davvero, e non uno che si presume.
  const francobolli = await page.$$eval('.ev-thumb.is-ph', (ns) => ns.map((n) => {
    const dis = n.querySelector('svg, img.ev-ico');
    const b = dis ? dis.getBoundingClientRect() : null;
    const box = n.getBoundingClientRect();
    return {
      disegno: dis ? dis.tagName.toLowerCase() : null,
      testo: n.textContent.trim(),
      w: b ? Math.round(b.width) : 0,
      h: b ? Math.round(b.height) : 0,
      box: Math.round(box.width),
    };
  }));
  // NON si pretende che ce ne SIA uno, ed e' la nona volta che questa prova
  // rischiava di marcire nello stesso modo: dal 09/09 il francobollo porta la
  // miniatura della locandina dove c'e', e il disegno e' il RIPIEGO. Oggi tutte
  // e 32 le righe hanno un volantino, quindi i disegni in pagina sono zero —
  // e zero e' lo stato giusto, non un guasto. Quello che si controlla e' che
  // OGNI riga abbia il suo quadrato, di una delle due specie.
  const conMini = await page.$$eval('img.ev-thumb', (ns) => ns.length);
  const righe = await page.$$eval('.ev-row', (ns) => ns.length);
  r.ok(conMini + francobolli.length === righe,
    `${righe} righe = ${conMini} miniature + ${francobolli.length} disegni`);
  r.ok(francobolli.every((f) => f.disegno && !f.testo),
    "ogni francobollo e' un disegno (<svg> o illustrazione), e non ha testo dentro");
  // L'invariante che vale per tutte e due le specie: il disegno c'e' e sta nel
  // suo riquadro. Sotto i 16px e' sparito, sopra il riquadro ha sfondato — e il
  // riquadro si MISURA (52 sul telefono, 60 su desktop) invece di scriverlo qui,
  // se no la prova diventa rossa al primo ritocco del CSS.
  const fuoriMisura = francobolli.filter(
    (f) => f.w < 16 || f.h < 16 || f.w > f.box || f.h > f.box);
  r.ok(fuoriMisura.length === 0, fuoriMisura.length
    ? `francobolli fuori misura: ${fuoriMisura.map((f) => `${f.disegno || 'niente'} ${f.w}x${f.h} in un riquadro da ${f.box}`).join(', ')}`
    : `${francobolli.filter((f) => f.disegno === 'svg').length} pittogrammi e `
      + `${francobolli.filter((f) => f.disegno === 'img').length} illustrazioni, `
      + `tutti dentro il riquadro da ${francobolli.length ? francobolli[0].box : 0}px`);
  // Il pittogramma ha la sua forbice stretta, che l'illustrazione non ha: sta
  // dentro il riquadro tinto e non lo riempie (.ev-thumb.is-ph .icon lo mette a
  // 24), mentre l'illustrazione lo riempie apposta (object-fit:contain).
  const svgFuori = francobolli.filter(
    (f) => f.disegno === 'svg' && (f.w < 16 || f.w > 32 || f.h < 16 || f.h > 32));
  r.ok(svgFuori.length === 0, svgFuori.length
    ? `pittogrammi fuori dalla forbice 16-32: ${svgFuori.map((f) => f.w + 'x' + f.h).join(', ')}`
    : 'i pittogrammi stanno nella forbice 16-32px');
  // E in tutta la riga non ne deve restare nessuna: il francobollo era il posto
  // piu' visibile, non l'unico possibile.
  //
  // FUORI la descrizione (.event-desc), ed e' lo stesso confine che ha gia'
  // fatto restringere EMOJI per il TM di "MISP(TM)": quello che si difende sono
  // i pittogrammi NOSTRI, non quello che scrive chi organizza. La descrizione e'
  // testo libero del foglio, arriva verbatim, e un'emoji dentro e' la sua voce -
  // il 02/09/2026 questa prova e' diventata rossa per la ☺️ in fondo alla
  // descrizione del Coro Voci Bianche Allegretto ("nessuno e' stonato! E' solo
  // una questione di ascolto profondo"), che e' esattamente cio' che la scuola
  // ha scritto. L'alternativa era ripulire la descrizione nel generatore, cioe'
  // riscrivere in silenzio il testo di chi ce lo manda: peggio del difetto.
  const conEmoji = await page.$$eval('.event-card', (cs, re) => cs
    .filter((c) => {
      const q = c.cloneNode(true);
      q.querySelectorAll('.event-desc').forEach((d) => d.remove());
      return new RegExp(re, 'u').test(q.textContent);
    })
    .map((c) => c.id), EMOJI.source);
  r.ok(conEmoji.length === 0, conEmoji.length
    ? `righe con un'emoji dentro: ${conEmoji.slice(0, 4).join(', ')}`
    : 'nessuna emoji nel testo delle righe (fuori la descrizione: e la loro voce)');

  // ── il breadcrumb si deve leggere sull'hero scuro ──────────────────────
  const cr = await contrastoCrumb(page, '.co-crumb');
  if (!cr) {
    console.log('  --   nessun breadcrumb dentro .page-hero: niente da misurare');
  } else {
    r.ok(cr.traccia >= AA,
      `il breadcrumb si legge sull'hero: ${cr.traccia}:1 (minimo ${AA})`);
    r.ok(cr.link === null || cr.link >= AA,
      `e il link "Home" pure: ${cr.link}:1`);
    // Il link deve staccarsi dalla traccia, se no e' testo che sembra testo.
    r.ok(cr.link === null || cr.link > cr.traccia,
      `il link e' piu' chiaro della traccia (${cr.link} > ${cr.traccia})`);
  }

  // ── 2. un comando si stampa quando DIVIDE, non quando l'elenco e' lungo ─
  // La soglia di conteggio (sotto 12 corsi niente barra) e' caduta il
  // 20/08/2026, per decisione di Patrick. Il criterio che resta guarda i dati
  // invece di contarli, ed e' migliore: dodici corsi tutti 6-8 anni non hanno
  // bisogno di una tendina eta', cinque corsi da 6 a 14 anni si'.
  //
  // La prova e' a DUE facce apposta: se nessun campo dividerebbe la barra NON
  // deve esserci, se almeno uno divide deve esserci. Una prova che controlla
  // solo il caso in cui la barra c'e' passerebbe a vuoto su una pagina che non
  // la stampa piu' per sbaglio.
  const toolbar = await page.locator('#co-toolbar').count();
  const distinti = await page.$$eval('.event-card', (cs) => {
    const quanti = (f) => new Set(cs.map(f).filter(Boolean)).size;
    // Le stesse fasce di FASCE_ETA, confrontate per sovrapposizione come nel
    // generatore: un corso 6-11 tocca sia "6-8" sia "9-11".
    const FASCE = [[0, 3], [3, 5], [6, 8], [9, 11], [12, 14], [15, 99]];
    const fasce = new Set();
    cs.forEach((c) => {
      const lo = Number(c.dataset.etamin);
      const hi = Number(c.dataset.etamax);
      if (!Number.isFinite(lo) || !Number.isFinite(hi)) return;
      FASCE.forEach(([a, b]) => { if (lo <= b && hi >= a) fasce.add(a + "-" + b); });
    });
    return {
      cat: quanti((c) => c.dataset.cat),
      citta: quanti((c) => c.dataset.city),
      fasce: fasce.size,
    };
  });
  const divide = distinti.cat > 1 || distinti.citta > 1 || distinti.fasce > 1;
  r.ok(toolbar === (divide ? 1 : 0),
    `attivita ${distinti.cat}, comuni ${distinti.citta}, fasce eta ${distinti.fasce}`
    + ` -> ${divide ? "almeno un comando divide" : "nessun comando dividerebbe"}`
    + `, barra ${toolbar ? "stampata" : "non stampata"}`);

  if (toolbar) {
    // Una tendina con una voce sola e' un comando che non fa niente.
    const inutili = await page.$$eval('#co-toolbar select', (sels) =>
      sels.filter((s) => s.options.length <= 2).map((s) => s.getAttribute('data-campo')));
    r.ok(inutili.length === 0, inutili.length
      ? `tendine con una scelta sola: ${inutili.join(', ')}`
      : 'ogni tendina ha almeno due scelte vere');
    // Nessuna voce di tendina puo' dare zero risultati. E' la stessa regola
    // della tendina con una voce sola, un gradino piu' in la': "0-3 anni" su
    // una pagina che parte dai 6 e' un comando che non fa niente, e chi lo
    // sceglie si trova la pagina vuota e pensa che il filtro sia rotto.
    const aVuoto = [];
    for (const campo of await page.$$eval('#co-toolbar select',
      (ss) => ss.map((s2) => s2.getAttribute('data-campo')))) {
      const sel = page.locator(`#co-toolbar [data-campo="${campo}"]`);
      const valori = await sel.evaluate((s2) => [...s2.options].map((o) => o.value).slice(1));
      for (const v of valori) {
        await sel.selectOption(v);
        await page.waitForTimeout(120);
        const rimaste = await page.$$eval('.event-card',
          (cs) => cs.filter((c) => c.offsetParent !== null).length);
        if (rimaste === 0) aVuoto.push(`${campo}=${v}`);
      }
      await sel.selectOption('all');
      await page.waitForTimeout(120);
    }
    r.ok(aVuoto.length === 0, aVuoto.length
      ? `voci di tendina che svuotano la pagina: ${aVuoto.join(', ')}`
      : 'nessuna voce di tendina porta a zero risultati');

    // Con zero corsi visibili non deve restare in piedi la sezione delle
    // realta' in fondo: sono schede di societa' di cui in pagina non e'
    // rimasto nessun corso, cioe' esattamente il vuoto sospeso di prima
    // spostato piu' giu'. Il titolo della sezione sta FUORI dalle schede, ed e'
    // il pezzo che resta in aria se ci si dimentica di nasconderlo.
    await page.locator('#co-q').fill('zzzznessuno');
    await page.waitForTimeout(250);
    const rimaste = await page.$$eval('.co-realta',
      (hs) => hs.filter((h) => h.offsetParent !== null).length);
    r.ok(rimaste === 0, 'con zero risultati non resta nessuna scheda realtà');
    const titolo = await page.locator('#realta').evaluate(
      (el) => el.offsetParent !== null).catch(() => false);
    r.ok(titolo === false, 'e nemmeno il titolo della sezione, sospeso sul vuoto');
    await page.locator('#co-q').fill('');
    await page.waitForTimeout(250);

    // Un filtro che lascia in piedi i corsi di una sola societa' deve lasciare
    // in piedi una sola scheda: se restassero tutte, la sezione in fondo
    // smentirebbe il filtro appena usato.
    const cat = page.locator('#co-toolbar [data-campo="cat"]');
    if (await cat.count()) {
      const primo = await cat.evaluate((s2) => s2.options[1].value);
      await cat.selectOption(primo);
      await page.waitForTimeout(200);
      const orgVivi = await page.$$eval('.event-card',
        (cs) => [...new Set(cs.filter((c) => c.offsetParent !== null)
          .map((c) => c.dataset.org))]);
      const schedeVive = await page.$$eval('.co-realta',
        (hs) => hs.filter((h) => h.offsetParent !== null).map((h) => h.dataset.org));
      r.ok(schedeVive.length === orgVivi.length
        && schedeVive.every((o) => orgVivi.includes(o)),
        `filtrando "${primo}" restano ${orgVivi.length} realtà nei corsi `
        + `e ${schedeVive.length} schede in fondo`);
      await cat.selectOption('all');
      await page.waitForTimeout(200);
    }
  }


  // ── «Corsi / Chi organizza»: le realta' senza scorrere tutti i corsi ──
  // (06/11/2026). Le schede restano in fondo (decisione del 21/08), e
  // l'interruttore e' la strada per arrivarci. Nessun conteggio: si chiede
  // che con due realta' o piu' ci sia, che la vista mostri TUTTE le schede
  // (anche quelle che un filtro aveva spento) subito sotto l'interruttore e
  // senza i corsi, e che si torni indietro. In piu' l'hash comanda: #r-<slug>
  // apre le realta', e un'ancora a un corso riporta ai corsi - se no il link
  // dalla scheda della realta' a un suo corso atterrerebbe su una riga nascosta.
  r.titolo('corsi.html — «Corsi / Chi organizza»');
  const nRealta = await page.locator('.co-realta').count();
  const vbar = page.locator('#co-vista');
  r.ok(nRealta < 2 || await vbar.count() === 1,
    nRealta < 2 ? `${nRealta} realtà: l'interruttore non serve`
      : `${nRealta} realtà, e c'è l'interruttore per arrivarci`);
  if (nRealta >= 2 && await vbar.count()) {
    const stato = () => page.evaluate(() => {
      const vis = (e) => !!e && e.offsetParent !== null;
      const v = document.getElementById('co-vista').getBoundingClientRect();
      const t = document.getElementById('co-realta-t').getBoundingClientRect();
      return {
        corsi: [...document.querySelectorAll('.event-card')].filter(vis).length,
        schede: [...document.querySelectorAll('.co-realta')].filter(vis).length,
        barra: vis(document.getElementById('co-toolbar')),
        titoloSotto: t.top >= v.bottom - 1 && t.top < innerHeight,
      };
    });
    const cat2 = page.locator('#co-toolbar [data-campo="cat"]');
    if (await cat2.count()) {
      await cat2.selectOption(await cat2.evaluate((x) => x.options[1].value));
      await page.waitForTimeout(150);
    }
    // La pagina sta ferma: l'interruttore resta dov'era sullo schermo.
    const topVista = () => page.evaluate(() => Math.round(
      document.getElementById('co-vista').getBoundingClientRect().top));
    await page.evaluate(() => document.getElementById('co-vista').scrollIntoView({ block: 'center' }));
    await page.waitForTimeout(150);
    const t0 = await topVista();
    await page.locator('[data-vista="realta"]').click();
    await page.waitForTimeout(400);
    const t1 = await topVista();
    r.ok(Math.abs(t1 - t0) <= 2, `toccando «Chi organizza» l'interruttore resta a ${t0}px (ora ${t1}px)`);
    const s1 = await stato();
    r.ok(s1.corsi === 0 && !s1.barra, s1.corsi === 0 && !s1.barra
      ? 'con «Chi organizza» corsi e filtri spariscono'
      : `con «Chi organizza» restano ${s1.corsi} corsi, barra ${s1.barra}`);
    r.ok(s1.schede === nRealta, `si vedono ${s1.schede} schede su ${nRealta}, anche con un filtro acceso`);
    r.ok(s1.titoloSotto, s1.titoloSotto ? 'il titolo della sezione è a schermo, sotto l\'interruttore'
      : 'il titolo della sezione finisce sotto l\'interruttore o fuori schermo');
    await page.evaluate(() => scrollBy(0, 400));
    await page.waitForTimeout(150);
    const t2 = await topVista();
    await page.locator('[data-vista="corsi"]').click();
    await page.waitForTimeout(300);
    const t3 = await topVista();
    r.ok(Math.abs(t3 - t2) <= 2, `tornando a «Corsi» dal fondo l'interruttore resta a ${t2}px (ora ${t3}px)`);
    const s2 = await stato();
    r.ok(s2.corsi > 0 && s2.barra, `tornando a «Corsi» ritornano ${s2.corsi} corsi e la barra`);
    if (await cat2.count()) { await cat2.selectOption('all'); await page.waitForTimeout(150); }
    const idR = await page.locator('.co-realta').first().getAttribute('id');
    await page.evaluate((h) => { location.hash = h; }, idR);
    await page.waitForTimeout(300);
    r.ok((await stato()).corsi === 0, `#${idR} apre la vista delle realtà`);
    const idC = await page.locator('.event-card').first().getAttribute('id');
    await page.evaluate((h) => { location.hash = h; }, idC);
    await page.waitForTimeout(300);
    const s3 = await page.evaluate((h) => document.getElementById(h).offsetParent !== null, idC);
    r.ok(s3, `#${idC} riporta ai corsi, e la riga si vede`);
    await page.evaluate(() => { history.replaceState(null, '', location.pathname); });
    if (await page.locator('.event-card.is-open').count()) {
      await page.locator('.event-card.is-open .ev-row').first().click();
    }
    await page.evaluate(() => scrollTo(0, 0));
  }

  // ── il dettaglio si apre e dice qualcosa ──────────────────────────────
  await page.locator('.event-card .ev-row').first().click();
  await page.waitForTimeout(200);
  const det = page.locator('.event-card .ev-det').first();
  r.ok(await det.evaluate((d) => !d.hidden), 'la riga si apre al tocco');
  r.ok((await det.innerText()).trim().length > 20, 'aperta, la riga dice qualcosa');

  // ── 3. l'eta' in riga: O calcolata dalle annate, O scritta sulla locandina ─
  // Fino al 26/08/2026 qui si provava una regola sola: la fascia in riga DEVE
  // essere quella calcolata da annate + stagione. Nasceva giusta - un'eta'
  // dedotta dalle annate slitta di un anno a ogni stagione, e una colonna
  // scritta a mano a settembre pubblica la fascia dell'anno prima.
  //
  // Ma le annate le stampano le societa' sportive, non le scuole di musica: sui
  // volantini di Crome c'era "per bambini 3-5 anni", "a partire dai 4 anni".
  // Buttarle voleva dire sei corsi su sei fuori dalla tendina eta', ed e' stato
  // il primo rilievo di Giovanni sulla pagina ("manca l'eta': fondamentale,
  // altrimenti non funzionano i filtri"). Un'eta' STAMPATA non invecchia:
  // descrive il corso, non un gruppo di nati.
  //
  // Quindi le regole sono due, e la scheda dice quale vale (data-etada). La
  // prova le tiene separate a posta: se un domani il ramo "annate" tornasse a
  // copiare una colonna scritta a mano, questa resta rossa come prima.
  const incoerenti = await page.$$eval('.event-card[data-etamin]', (cards) =>
    cards.filter((c) => {
      const lo = c.dataset.etamin, hi = c.dataset.etamax;
      const riga = c.querySelector('.ev-line').textContent;
      if (c.dataset.etada === 'testo') {
        // Il ramo "scritta": in riga ci deve stare l'eta' come l'ha scritta la
        // locandina, e almeno il numero di partenza deve tornare con la fascia
        // usata dal filtro - se no il filtro e la riga direbbero due cose.
        //
        // "0-12 mesi" (il massaggio infantile) e' il caso in cui le due
        // unita' non coincidono: la riga tiene quella della locandina, il
        // filtro conta anni. Quello che deve tornare e' che la CONVERSIONE ci
        // sia stata, e la conversione e' quella di _eta_numeri in
        // genera_corsi.py: mesi // 12, troncati (12 mesi = 1 anno, 6 mesi = 0
        // - una fascia d'eta' non e' un compleanno).
        //
        // QUI C'ERA UNA SOGLIA FISSA, `hi <= 2`, e il 19/09/2026 e' andata
        // rossa su un corso scritto bene: "Danzatricita'®", eta' "0-36 mesi",
        // filtro 0-3 anni. Trentasei mesi SONO tre anni; la soglia era nata
        // sull'unico caso che allora esisteva (0-12) ed e' rimasta a
        // descriverlo invece di descrivere la regola. Adesso si fa il conto:
        // vale per 0-12, per 0-36 e per quello che arrivera'.
        //
        // E IL 28/09/2026 E' ANDATA ROSSA LA SECONDA VOLTA, per la stessa forma:
        // "Dai 15 mesi ai 7 anni" (Percorsi di Psicomotricita', filtro 1-7).
        // La prova leggeva TUTTA la riga in mesi appena ci compariva la parola,
        // e prendeva solo i numeri seguiti da "mesi": trovava il 15 e basta.
        // Ma nel generatore ogni numero ha la sua unita' (_eta_numeri: quella
        // scritta dopo, e chi non ce l'ha eredita quella del numero dopo), e
        // qui si rifa' lo stesso conto invece di un caso particolare.
        if (/mes/i.test(riga)) {
          const eta = riga.split('·').find((p) => /mes/i.test(p));
          const pezzi = [...eta.matchAll(/\d+/g)].filter((m) => m[0].length <= 2);
          const unita = pezzi.map((m, i) => {
            const coda = eta.slice(m.index + m[0].length,
              i + 1 < pezzi.length ? pezzi[i + 1].index : eta.length);
            return /mes/i.test(coda) ? 'mesi' : /ann/i.test(coda) ? 'anni' : null;
          });
          for (let i = unita.length - 2; i >= 0; i--) if (!unita[i]) unita[i] = unita[i + 1];
          const anni = pezzi.map((m, i) => (unita[i] === 'mesi'
            ? Math.floor(Number(m[0]) / 12) : Number(m[0])));
          if (!anni.length) return true;
          return Number(lo) !== Math.min(...anni) || Number(hi) !== Math.max(...anni);
        }
        return !new RegExp(`\\b${lo}\\b`).test(riga) || !/ann/i.test(riga);
      }
      // Singolare: la scheda scrive "1 anno" (genera_corsi.py, _eta_riga) e fino
      // all'11/09/2026 questa prova cercava "1 anni" — rossa su un corso giusto
      // (il Mousy di Kids&Us, primo corso con fascia 1-1).
      const atteso = lo === hi ? `${lo} ${lo === '1' ? 'anno' : 'anni'}` : `${lo}-${hi} anni`;
      return !riga.includes(atteso);
    }).map((c) => `${c.querySelector('.ev-name').textContent.trim()}`
      + ` [${c.dataset.etada}]`));
  const daAnnate = await page.$$eval('.event-card[data-etada="annate"]', (c) => c.length);
  const daTesto = await page.$$eval('.event-card[data-etada="testo"]', (c) => c.length);
  r.ok(incoerenti.length === 0, incoerenti.length
    ? `eta' in riga incoerente: ${incoerenti.join(', ')}`
    : `l'eta' in riga torna su tutte: ${daAnnate} calcolate dalle annate, `
      + `${daTesto} scritte sulla locandina`);

  // ── 4. nei referenti i nomi, mai i numeri ─────────────────────────────
  const conNumero = await page.$$eval('.co-dati', (dls) => {
    const fuori = [];
    dls.forEach((dl) => {
      const dts = [...dl.querySelectorAll('dt')];
      dts.forEach((dt) => {
        if (!/referent/i.test(dt.textContent)) return;
        const dd = dt.nextElementSibling;
        // sei cifre di fila = un numero di telefono, comunque sia spaziato
        if (dd && /(\d[\s.\-/]*){6,}/.test(dd.textContent)) fuori.push(dd.textContent.trim());
      });
    });
    return fuori;
  });
  r.ok(conNumero.length === 0, conNumero.length
    ? `numeri di telefono dentro i Referenti: ${conNumero.join(' | ')}`
    : 'i referenti sono nomi, senza numeri personali');

  // ── il titolo non promette province che non ci sono ───────────────────
  const h1 = (await page.locator('h1').first().innerText()).toLowerCase();
  const provInPagina = await page.$$eval('.event-card[data-prov]',
    (cs) => [...new Set(cs.map((c) => c.dataset.prov).filter(Boolean))]);
  const NOMI = { al: 'alessandria', at: 'asti', cn: 'cuneo', to: 'torino' };
  const promesse = Object.entries(NOMI)
    .filter(([sigla, nome]) => h1.includes(nome) && !provInPagina.includes(sigla))
    .map(([, nome]) => nome);
  r.ok(promesse.length === 0, promesse.length
    ? `il titolo nomina province senza corsi: ${promesse.join(', ')}`
    : 'il titolo nomina solo le province che hanno davvero dei corsi');

  // ── le schede realta' non sono <section> ──────────────────────────────
  // section{padding:100px 24px} arriva dal CSS di sistema: una scheda nascosta
  // dai filtri lascerebbe 200px di niente in fondo alla pagina.
  r.ok(await page.$$eval('.co-realta', (hs) => hs.every((h) => h.tagName !== 'SECTION')),
    'le schede realta\' sono <div>, non <section> (la trappola del padding)');
  const wrap = await page.locator('#realta').evaluate((el) => el.tagName)
    .catch(() => 'ASSENTE');
  r.ok(wrap !== 'SECTION', `il contenitore delle realtà è <${wrap.toLowerCase()}>`);

  // ── 5a. ogni realta' ha la sua ancora, e non sono tutte nel raccoglitore ─
  // E' il link che Giovanni manda alle societa' ("guarda, questa e' la tua
  // paginetta"): #r-pgs-roccavione. Nasce dalla colonna Organizzatore, e quando
  // il generatore legge il foglio sbagliato quella colonna non c'e' — quindi
  // TUTTO finisce nel gruppo di scarto "Altre realta'" e l'ancora non esiste
  // piu'. Il browser, davanti a un frammento che non trova, non sbaglia in modo
  // visibile: resta in cima alla pagina. Ed e' esattamente il sintomo con cui il
  // guasto e' stato segnalato.
  const gruppi = await page.$$eval('.co-realta', (hs) => hs.map((h) => ({
    id: h.id, testo: h.textContent.trim().slice(0, 60) })));
  r.ok(gruppi.length > 0, `${gruppi.length} gruppi realta' in pagina`);

  const senzaAncora = gruppi.filter((g) => !/^r-.+/.test(g.id)).map((g) => g.testo);
  r.ok(senzaAncora.length === 0, senzaAncora.length
    ? `gruppi senza ancora linkabile: ${senzaAncora.join(' | ')}`
    : "ogni gruppo realta' ha la sua ancora r-…");

  const doppie = gruppi.map((g) => g.id).filter((id, i, a) => a.indexOf(id) !== i);
  r.ok(doppie.length === 0, doppie.length
    ? `ancore doppie, il link va sul gruppo sbagliato: ${doppie.join(', ')}`
    : "le ancore delle realta' sono tutte diverse");

  // Un gruppo "Altre realta'" ci sta: una riga puo' non avere l'organizzatore.
  // Che ci sia SOLO quello vuol dire che la colonna non e' stata letta.
  const vere = gruppi.filter((g) => g.id !== 'r-altre-realta');
  r.ok(vere.length > 0, vere.length
    ? `${vere.length} realta’ con un nome proprio e un link da mandare in giro`
    : "tutti i corsi sono in \"Altre realta'\": la colonna Organizzatore non e' "
      + "stata letta (foglio sbagliato?), e nessuna societa’ ha un link suo");

  // ── 6. la riga chiusa porta TRE dati, e non uno di piu' ──────────────
  // Richiesta di Giovanni del 21/08/2026: disciplina, eta', comune. Quello che
  // NON ci sta e' altrettanto deciso — i giorni e gli orari (troppo lunghi, e
  // servono a chi ha gia' scelto) e il nome della societa' (in questa pagina si
  // sceglie un corso, non una societa'). Sono le due cose che qualcuno
  // rimetterebbe in riga pensando di aggiungere informazione.
  const inRiga = await page.$$eval('.event-card', (cs) => cs.map((c) => ({
    nome: c.querySelector('.ev-name').textContent.trim(),
    linea: c.querySelector('.ev-line').textContent.trim(),
    cat: (c.querySelector('.co-cat') || {}).textContent || '',
    org: c.dataset.org || '',
  })));
  // Un giorno della settimana o un orario in riga: e' il segno che i giorni
  // sono risaliti dal dettaglio.
  const GIORNI = /luned|marted|mercoled|gioved|venerd|sabato|domenica|\d{1,2}[.:]\d{2}/i;
  const conGiorni = inRiga.filter((c) => GIORNI.test(c.linea)).map((c) => c.nome);
  r.ok(conGiorni.length === 0, conGiorni.length
    ? `giorni o orari tornati in riga: ${conGiorni.join(', ')}`
    : "in riga non ci sono giorni ne' orari");
  // La disciplina invece ci deve stare, e su ogni riga: e' il primo dato utile
  // in un elenco che mescola pallavolo e teatro.
  const senzaCat = inRiga.filter((c) => !c.cat.trim()).map((c) => c.nome);
  r.ok(senzaCat.length === 0, senzaCat.length
    ? `righe senza disciplina scritta: ${senzaCat.join(', ')}`
    : `la disciplina e' scritta su tutte e ${inRiga.length} le righe`);

  // ── 7. non esistono due livelli di scheda ────────────────────────────
  // Dal 21/08/2026 la presenza nella guida e' una sola e uguale per tutti: una
  // pillola "scheda completa" distinguerebbe da niente, e un invito che dice
  // "gratuita" e' una promessa che poi va ritirata. Sono le due cose che
  // tornerebbero se qualcuno ripescasse la versione di prima.
  const pillole = await page.$$eval('.ev-pill',
    (ps) => [...new Set(ps.map((p2) => p2.textContent.trim()))]);
  r.ok(!pillole.some((t) => /completa|premium|★/i.test(t)),
    `pillole in pagina: ${pillole.join(' | ') || 'nessuna'}`);
  const testo = fs.readFileSync(file, 'utf8');
  r.ok(!/scheda è gratuita|scheda e' gratuita|gratuit[ao] e la compiliamo/i.test(testo),
    "l'invito alle societa' non promette una scheda gratuita");
  // E l'invito deve comunque dire a chi si scrive: senza un indirizzo e' un
  // cartello, non un invito.
  const mail = await page.$$eval('.co-nota a[href^="mailto:"]',
    (as) => as.map((a) => a.getAttribute('href').replace('mailto:', '')));
  r.ok(mail.length > 0, mail.length
    ? `l'invito porta un indirizzo: ${mail.join(', ')}`
    : "l'invito alle societa' non dice a chi scrivere");

  // ── l'organizzatore sta nel dettaglio, e il suo link arriva a destinazione ─
  // E' l'altra meta' della decisione: tolto dalla riga, deve esserci sotto — e
  // deve portare a un'ancora che esiste davvero. Un link a un frammento
  // inesistente non sbaglia in modo visibile: il browser resta dov'e', ed e'
  // il sintomo con cui si segnalano questi guasti.
  const legami = await page.$$eval('.co-dati dt', (dts) => dts
    .filter((dt) => /organizzator/i.test(dt.textContent))
    .map((dt) => {
      const a = dt.nextElementSibling.querySelector('a');
      return a ? a.getAttribute('href') : null;
    }));
  r.ok(legami.length > 0 && legami.every(Boolean),
    `${legami.length} corsi rimandano al loro organizzatore`);
  // Due destinazioni possibili e nessuna delle due puo' essere inventata: se la
  // realta' ha una pagina dedicata si va li', se no all'ancora del riassunto in
  // fondo. Sono due controlli diversi — un'ancora si cerca nel DOM, un file si
  // cerca su disco — e confonderli e' facile: page.locator('/corsi/x.html')
  // non e' un selettore, e' un errore.
  const persi = [];
  for (const h of [...new Set(legami.filter(Boolean))]) {
    if (h.startsWith('#')) {
      if (await page.locator(h).count() === 0) persi.push(h + ' (ancora)');
    } else if (!fs.existsSync(path.join(RADICE, h.replace(/^\//, '')))) {
      persi.push(h + ' (file)');
    }
  }
  r.ok(persi.length === 0, persi.length
    ? `link organizzatore che non arrivano da nessuna parte: ${persi.join(', ')}`
    : 'ogni link organizzatore arriva a destinazione');

  // ── niente "Iscrizioni aperte/chiuse" ────────────────────────────────
  // Tolto il 21/08/2026: e' un dato che scade in silenzio e che nessuno viene
  // ad aggiornare. Se torna, torna sbagliato a gennaio.
  //
  // DAL 19/09/2026 LA RIGA «Iscrizioni» PUO' ESSERCI, e questa guardia guarda
  // il DD invece di contare i DT. La differenza e' fra due cose che portavano
  // lo stesso nome: lo STATO ("aperte", "chiuse", "a numero chiuso", "posti
  // esauriti") invecchia da solo ed e' quello che il 21/08 e' uscito;
  // l'ISTRUZIONE ("iscriversi tramite WhatsApp al ...", il link del modulo) no,
  // e fino a ieri non si stampava da nessuna parte pur essendo compilata su 19
  // righe su 97 - su sei delle quali era l'unica indicazione su come si entra,
  // perche' il Contatto era vuoto.
  //
  // Il filtro vero sta nel generatore (stato_iscrizioni in genera_corsi.py);
  // questo lo ricontrolla dall'altro capo, sul file pubblicato - come per i
  // luoghi qui sotto. E stampa le righe colpevoli: un conto da solo non dice
  // quale cella andava riscritta.
  const stati = await page.$$eval('.co-dati dt', (dts) => dts
    .filter((dt) => /iscrizion/i.test(dt.textContent))
    .map((dt) => (dt.nextElementSibling || {}).textContent || '')
    .filter((txt) => /iscrizioni\s+(\w+\s+){0,3}?(aperte|chiuse|riaperte|terminate)|numero\s+chiuso|posti\s+(esauriti|terminati)|al\s+completo|sold\s*out/i
      .test(txt)));
  r.ok(stati.length === 0, stati.length
    ? `${stati.length} schede dichiarano lo stato delle iscrizioni: ${stati.join(' | ')}`
    : 'nessuna scheda dichiara "iscrizioni aperte/chiuse"');

  // ── 5b. questa pagina non e' il catalogo dei luoghi ─────────────────
  // Il controllo vero sta nel generatore (CHIAVI_CORSO in genera_corsi.py), che
  // rifiuta un foglio senza Organizzatore/Annate/Stagione. Questo lo ricontrolla
  // dall'altro capo, sul file pubblicato: se un domani il ripiego cambia, il
  // rosso arriva qui e non da un lettore che ci scrive.
  //
  // La soglia e' larga apposta: una societa' sportiva sta legittimamente in
  // tutti e due i cataloghi — la PGS Roccavione e' un corso E un luogo. Quello
  // che non e' legittimo e' che si somiglino per meta'.
  // Dal 12/12/2026 le righe dei luoghi stanno nelle pagine di provincia.
  const fileLuoghi = fs.readdirSync(RADICE)
    .filter((f) => /^luoghi-provincia-[a-z-]+\.html$/.test(f)).map((f) => path.join(RADICE, f));
  if (fileLuoghi.length) {
    const nomi = (testo, cls) => new Set(
      [...testo.matchAll(new RegExp(`class="${cls}"[^>]*>([^<]{2,90})`, 'g'))]
        .map((m) => m[1].trim().toLowerCase()).filter(Boolean));
    const qui = nomi(fs.readFileSync(file, 'utf8'), 'ev-name');
    const la = nomi(fileLuoghi.map((f) => fs.readFileSync(f, 'utf8')).join('\n'), 'lg-nome');
    const comuni = [...qui].filter((n) => la.has(n));
    const quota = qui.size ? comuni.length / qui.size : 0;
    r.ok(quota < 0.5,
      `${comuni.length} nomi su ${qui.size} stanno anche fra i luoghi `
      + `(${Math.round(quota * 100)}%)`
      + (quota < 0.5 ? '' : ' — questa pagina sta pubblicando i LUOGHI, non i corsi'));
  }

  // ── 6. un open day non manda mai su una pagina che non esiste ─────────
  // Il legame lo scrive una persona in una cella (colonna OpenDay del corso, e
  // dentro va il NOME dell'evento). Una persona scrive male, o rinomina
  // l'evento in Eventi e si dimentica del corso: allora openday() deve tacere,
  // non stampare un link che scarica su un 404.
  //
  // Oggi nel foglio non c'e' nessun open day, quindi questa prova conta zero
  // link — e il conteggio si stampa APPOSTA. E' la lezione del 20/08: una prova
  // che passa a vuoto e una che passa si somigliano troppo, e per un mese
  // nessuno se ne accorge.
  const openday = await page.$$eval('.co-openday a', (as) => as.map((a) => ({
    href: a.getAttribute('href'), testo: a.closest('.co-openday').textContent.trim() })));
  // Un OpenDay scritto come INDIRIZZO WEB non e' un link rotto: e' il ripiego
  // dichiarato in openday() - la realta' annuncia la data sul proprio sito
  // settimane prima che l'evento entri in agenda - e finche' quella riga non
  // c'e' la scheda non esiste. Su disco non si cerca, e va detto qui perche'
  // prima questa prova lo contava fra i guasti: sarebbe diventata rossa la
  // prima volta che qualcuno usava una funzione documentata.
  const rotti = openday.filter((o) => {
    const h = o.href || '';
    if (/^https?:/.test(h)) return false;
    if (!/^\/eventi\/[^/]+\.html$/.test(h)) return true;
    return !fs.existsSync(path.join(RADICE, h.replace(/^\//, '')));
  }).map((o) => o.href);
  const fuori = openday.filter((o) => /^https?:/.test(o.href || '')).length;
  r.ok(rotti.length === 0, rotti.length
    ? `open day che puntano a pagine inesistenti: ${rotti.join(', ')}`
    : `${openday.length} link a open day, tutti buoni`
      + (fuori ? ` (${fuori} fuori dal sito, ripiego dichiarato)` : ''));

  // ── 7. ogni riga sa di chi e', e il tracciamento lo legge ────────────
  // Chiesto da Giovanni il 21/08/2026: restituire a ogni realta' il proprio
  // percorso (scheda aperta -> sito -> telefono -> email -> social) senza
  // ricostruire l'organizzatore dall'URL di destinazione. Il legame e' un
  // attributo nel DOM, e se sparisce non si rompe NIENTE di visibile: la
  // pagina resta identica e i report si svuotano in silenzio. Per questo la
  // prova sta qui e non nella pagina.
  const senzaOrg = await page.$$eval('.event-card, .co-realta', (els) => els
    .filter((e) => !(e.dataset.org || '').trim() || !(e.dataset.orgNome || '').trim())
    .map((e) => e.id || e.textContent.trim().slice(0, 40)));
  r.ok(senzaOrg.length === 0, senzaOrg.length
    ? `righe senza attribuzione (data-org / data-org-nome): ${senzaOrg.join(' | ')}`
    : "ogni corso e ogni realta' portano id e nome dell'organizzatore");

  // Il telefono e' una TAPPA DEL PERCORSO, e un numero stampato come testo non
  // produce un clic: in GA4 quella colonna resterebbe vuota per sempre. Vale
  // anche per chi legge — su un telefono si chiama toccando.
  const telSpenti = await page.$$eval('.co-dati', (dls) => {
    const fuori = [];
    dls.forEach((dl) => {
      [...dl.querySelectorAll('dt')].forEach((dt) => {
        if (!/contatt/i.test(dt.textContent)) return;
        const dd = dt.nextElementSibling;
        if (!dd) return;
        // sei cifre di fila = un numero, comunque sia spaziato
        if (!/(\d[\s.\-/]*){6,}/.test(dd.textContent)) return;
        if (!dd.querySelector('a[href^="tel:"]')) fuori.push(dd.textContent.trim());
      });
    });
    return fuori;
  });
  r.ok(telSpenti.length === 0, telSpenti.length
    ? `numeri non cliccabili nei Contatti: ${telSpenti.join(' | ')}`
    : 'i numeri nei Contatti sono link tel:, quindi si chiamano e si contano');

  // ── i testi scritti dai dati (11/09/2026) ────────────────────────────
  // Hero, description, paragrafo coi numeri e domande frequenti li scrive
  // genera_corsi.py dai corsi (testo_hero, faq_corsi...). La prima stesura,
  // quella scritta a mano, nominava sette comuni di cui quattro senza corsi e
  // prometteva giorni e costi: e' la forma di difetto che non rompe niente di
  // visibile, quindi la guardia sta qui. Le regole di dettaglio le difende
  // scripts/prova_testi_corsi.py sui corsi finti; qui si guarda la pagina vera.
  //
  // NESSUN CONTEGGIO FISSO: si confrontano i numeri scritti con quelli in
  // pagina, che e' un rapporto e regge qualunque foglio.
  r.titolo('corsi.html — i testi scritti dai dati');
  const testiDati = await page.evaluate(() => {
    const t = (s) => [...document.querySelectorAll(s)].map((n) => n.textContent).join(' ');
    return {
      tutti: [t('.page-hero p'), t('.co-numeri'), t('.co-faq'),
        (document.querySelector('meta[name="description"]') || {}).content || ''].join(' '),
      promesse: [t('.page-hero p'), t('.co-numeri'),
        (document.querySelector('meta[name="description"]') || {}).content || ''].join(' '),
      numeri: t('.co-numeri'),
      faq: [...document.querySelectorAll('.co-faq-q')].map((q) => ({
        q: q.textContent.trim(),
        a: q.nextElementSibling && q.nextElementSibling.matches('.co-faq-a')
          ? q.nextElementSibling.textContent.trim() : '',
      })),
      citta: [...new Set([...document.querySelectorAll('.event-card[data-city]')]
        .map((c) => c.dataset.city))],
      od: document.querySelectorAll('.event-card[data-openday="1"]').length,
      carte: document.querySelectorAll('.event-card').length,
    };
  });
  // Un comune si nomina solo se ha corsi. L'elenco dei nomi da cercare e' quello
  // dei comuni del catalogo luoghi (ci sono Bra, Fossano, Saluzzo...): i nomi
  // lunghi si tolgono prima, se no "Alba" si troverebbe dentro "Vezza d'Alba".
  const slug = (s) => s.normalize('NFD').replace(/[̀-ͯ]/g, '')
    .toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
  const fileLc = path.join(RADICE, 'data', 'luoghi-comuni.json');
  const noti = fs.existsSync(fileLc)
    ? [...new Set(Object.values(JSON.parse(fs.readFileSync(fileLc, 'utf8')))
      .map((v) => v.comune).filter(Boolean))].sort((a, b) => b.length - a.length)
    : [];
  let resto = testiDati.tutti.replace(/provincia di [\p{Lu}][\p{L}' ]+?(?=[,.:;)]|\s(?:e|a|ad|in|per)\s|$)/gu, ' ');
  // E il plurale (06/10/2026): col primo corso di Alessandria l'hub dice
  // "nelle province di Alessandria e Cuneo", e "Alessandria" li' e' la
  // provincia, non il comune. Le province sono un elenco chiuso, quindi si
  // tolgono per nome e non con un'espressione che indovina dove finisce.
  resto = resto.replace(/province di (?:Alessandria|Asti|Cuneo)(?:(?:, | e )(?:Alessandria|Asti|Cuneo))*/g, ' ');
  const nominati = [];
  for (const nome of noti) {
    const esc = nome.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const re = new RegExp(`(?<![\\p{L}])${esc}(?![\\p{L}])`, 'gu');
    if (re.test(resto)) {
      nominati.push(nome);
      resto = resto.replace(re, ' ');
    }
  }
  // Il comune del foglio puo' portare la localita' dietro ("Frabosa Sottana -
  // Prato Nevoso", 01/12/2026): il nome del comune c'e', e i corsi pure.
  const senzaCorsi = nominati.filter((n) => !testiDati.citta
    .some((c) => c === slug(n) || c.startsWith(`${slug(n)}-`)));
  r.ok(noti.length > 0 && senzaCorsi.length === 0, !noti.length
    ? 'data/luoghi-comuni.json manca: non so quali nomi di comune cercare'
    : senzaCorsi.length
      ? `comuni nominati nei testi senza nessun corso: ${senzaCorsi.join(', ')}`
      : `${nominati.length} comuni nominati nei testi, tutti con almeno un corso`);
  const promesseTesti = testiDati.promesse.match(/\b(giorni|orari|costi|prezzi)\b/gi);
  r.ok(!promesseTesti, promesseTesti
    ? `hero/description promettono ${[...new Set(promesseTesti)].join(', ')}: sono colonne facoltative`
    : 'hero e description non promettono giorni, orari o costi');
  const nNum = (testiDati.numeri.match(/ne trovi (\d+|uno)\b/) || [])[1];
  r.ok(nNum && (nNum === 'uno' ? 1 : Number(nNum)) === testiDati.carte,
    `il paragrafo dice ${nNum} corsi, in pagina ce ne sono ${testiDati.carte}`);
  r.ok(testiDati.faq.length > 0 && testiDati.faq.every((x) => x.a),
    `${testiDati.faq.length} domande frequenti, ognuna con la sua risposta`);
  const dicoNo = testiDati.faq.filter((x) => /^no\b/i.test(x.a));
  r.ok(dicoNo.length === 0, dicoNo.length
    ? `risposte che dicono no (un dato che manca non e' un no): ${dicoNo.map((x) => x.q).join(' | ')}`
    : 'nessuna risposta dice "no"');
  const odFaq = testiDati.faq.map((x) => x.a).join(' ')
    .match(/(\d+) cors[oi] (?:ha|hanno) un open day/);
  r.ok(odFaq ? Number(odFaq[1]) === testiDati.od : testiDati.od === 0,
    `le domande dicono ${odFaq ? odFaq[1] : 0} corsi con open day, in pagina ${testiDati.od}`);
  r.ok(!fs.readFileSync(file, 'utf8').includes('FAQPage'),
    'nessun FAQPage in JSON-LD: Google ha spento quei risultati il 07/05/2026');

  // I servizi stanno sulla pagina della societa', non fra i corsi (30/10/2026).
  const fileCar = path.join(RADICE, 'corsi', 'carezza.html');
  if (fs.existsSync(fileCar)) {
    const car = fs.readFileSync(fileCar, 'utf8');
    const lista = fs.readFileSync(file, 'utf8');
    const sv = [...car.matchAll(/<h3 class="sv-nome">([^<]+)<\/h3>/g)].map((m) => m[1]);
    const dentro = sv.filter((n) => lista.includes(`>${n}<`));
    r.ok(sv.length > 0 && dentro.length === 0,
      `${sv.length} servizi sulla pagina della societa', in corsi.html ${dentro.length}`);
    // Solo se le sezioni ci sono tutte e due: il 01/01/2027 i corsi di CaRezza
    // erano scaduti, e un link a una sezione che non c'e' sarebbe il difetto.
    if (/id="i-corsi"/.test(car) && /id="servizi"/.test(car)) {
      r.ok(/<div class="cr-salta"[^>]*>(?:(?!<\/div>).)*#i-corsi(?:(?!<\/div>).)*#servizi/.test(car),
        'la pagina con corsi e servizi ha i link alle sezioni');
    }
  }

  // Finiti i servizi, /servizi/ si toglie: nessuna pagina di societa' la linka.
  const dirSoc = path.join(RADICE, 'corsi');
  const versoServizi = fs.existsSync(path.join(RADICE, 'servizi', 'index.html')) ? []
    : fs.readdirSync(dirSoc).filter((f) => f.endsWith('.html')
      && fs.readFileSync(path.join(dirSoc, f), 'utf8').includes('href="/servizi/"'));
  r.ok(versoServizi.length === 0, versoServizi.length
    ? `/servizi/ non c'e' e la linkano: ${versoServizi.join(', ')}`
    : 'nessuna pagina di societa\' porta a un indice servizi che non c\'e\'');

  await ctx.close();

  // ── 9. le pagine dedicate delle realta' ──────────────────────────────
  // Chieste da Giovanni il 21/08/2026 ("una pagina organizzatori, non solo la
  // scheda nella pagina generale"). Sono la cosa piu' vicina allo scaled
  // content che questo sito abbia: N pagine su un template solo, col nome
  // scambiato. Quello che le rende legittime non e' il numero, e' il
  // MATERIALE — descrizione vera, contatti, corsi, eventi — quindi la prova
  // guarda proprio quello, non che il file esista.
  //
  // Il caso "nessuna pagina" e' legittimo e va detto, non saltato in silenzio:
  // finche' la tab Realta non ha descrizioni, la pagina non deve nascere.
  const dedicate = fs.existsSync(path.join(RADICE, 'corsi'))
    ? fs.readdirSync(path.join(RADICE, 'corsi')).filter((f) => f.endsWith('.html'))
    : [];
  r.titolo(`pagine realtà — ${dedicate.length} in /corsi/`);
  if (!dedicate.length) {
    console.log('  --   nessuna realtà ha materiale a sufficienza: '
      + 'nessuna pagina dedicata, ed è il comportamento voluto');
  }
  // Ogni pagina dedicata dev'essere raggiungibile da corsi.html: una pagina che
  // non riceve link dal corpo di nessun'altra e' orfana, ed e' il guasto gia'
  // costato tutto il traffico a luoghi.html.
  // Dal 14/11 una realta' che ha SOLO servizi (0 corsi: il fotografo, gli
  // animatori) sta nella linguetta «Chi li offre» di servizi/index.html, non
  // in corsi.html: vale l'uno o l'altro hub. Il 14/11 la prova guardava solo
  // corsi.html ed e' diventata rossa su Denis Dutto, che era linkato da /servizi/.
  const hub = fs.readFileSync(file, 'utf8');
  const fileHubServizi = path.join(RADICE, 'servizi', 'index.html');
  const hubServizi = fs.existsSync(fileHubServizi)
    ? fs.readFileSync(fileHubServizi, 'utf8') : '';
  // Dal 12/12/2026 vale anche un hub dei CENTRI: una realta' che ha SOLO centri
  // (Pazzanimazione, centri invernali a Novi) sta in centri-<stagione>.html, che
  // la linka dalla card del centro. Con corsi.html e servizi/ soltanto la prova
  // la dava orfana, mentre la linkavano centri-invernali.html, luoghi.html e la
  // Family Card. I file si prendono per nome, non da un elenco: una stagione
  // nuova entra da se'.
  const hubCentri = fs.readdirSync(RADICE)
    .filter((n) => /^centri-[a-z]+\.html$/.test(n))
    .map((n) => fs.readFileSync(path.join(RADICE, n), 'utf8')).join('\n');
  const fileSitemap = path.join(RADICE, 'sitemap.xml');
  const sitemap = fs.existsSync(fileSitemap)
    ? fs.readFileSync(fileSitemap, 'utf8') : '';
  // Il registro delle schede evento: lo leggono le tre prove sulla sezione
  // "Open day ed eventi" qui sotto. Una volta sola, non una per pagina.
  const fileReg = path.join(RADICE, 'data', 'pagine-evento.json');
  const registro = fs.existsSync(fileReg)
    ? JSON.parse(fs.readFileSync(fileReg, 'utf8')) : {};
  // Le pagine realta' PUBBLICHE, come le scrive genera_corsi.py: quelle in
  // corsi/ che qui non ci sono sono anteprime (vedi la prova in fondo al ciclo).
  const fileRealta = path.join(RADICE, 'data', 'realta-pagine.json');
  const realtaPubbliche = fs.existsSync(fileRealta)
    ? JSON.parse(fs.readFileSync(fileRealta, 'utf8')) : {};
  // La data di OGGI in locale, non toISOString: quello e' UTC, e d'estate
  // fra mezzanotte e le due direbbe gia' domani. Una prova che diventa rossa
  // solo di notte e' peggio di una prova che manca.
  const ora = new Date();
  const OGGI = ora.getFullYear() + '-'
    + String(ora.getMonth() + 1).padStart(2, '0') + '-'
    + String(ora.getDate()).padStart(2, '0');
  for (const f of dedicate) {
    const q = await apri(browser, `corsi/${f}`, 412);
    const h1 = (await q.page.locator('h1').first().innerText()).trim();
    const org = await q.page.locator('[data-org-nome]').first()
      .getAttribute('data-org-nome').catch(() => null);
    r.ok(!!h1 && h1 === (org || h1), `${f}: l'H1 è la realtà (${h1})`);

    // Corsi O servizi (13/11/2026): una realta' di soli servizi - il fotografo -
    // di .event-card non ne ha nessuna, e la sua pagina e' piena lo stesso.
    const corsiQui = await q.page.locator('.event-card').count();
    const serviziQui = await q.page.locator('.sv-card').count();
    r.ok(corsiQui + serviziQui > 0,
      `${f}: ${corsiQui} corsi e ${serviziQui} servizi in pagina`);

    // Il materiale che giustifica la pagina. Senza descrizione questa pagina
    // dice meno della scheda che la realta' ha gia' in corsi.html, cioe' e' un
    // doppione piu' debole del proprio riassunto.
    // textContent e non innerText, e su TUTTI i paragrafi. Due ragioni, ed
    // entrambe sono cambiamenti del 26/08/2026: la descrizione esce in
    // paragrafi (una persona che scrive di se' va a capo, e prima finivano
    // schiacciati in un <p> solo), e sta dentro un <details> che nasce chiuso
    // (Giovanni: "posso anche non volerla leggere"). innerText su un elemento
    // chiuso torna vuoto, e su un locator che pesca sei paragrafi non torna
    // affatto. Quello che questa prova deve garantire non e' "si vede adesso":
    // e' "il materiale che giustifica la pagina c'e'".
    const descr = await q.page.$$eval('.cr-descr',
      (ps) => ps.map((p) => p.textContent).join(' ')).catch(() => '');
    r.ok(descr.trim().length >= 120,
      `${f}: descrizione di ${descr.trim().length} caratteri`);

    // Stesso hero scuro, altra classe: .cr-crumb e' nata copiando .co-crumb e
    // ne ha ereditato il difetto. Due classi per la stessa cosa vogliono due
    // misure — controllarne una sola e' come non controllarne nessuna.
    const crR = await contrastoCrumb(q.page, '.cr-crumb');
    if (crR) {
      r.ok(crR.traccia >= AA,
        `${f}: il breadcrumb si legge sull'hero (${crR.traccia}:1)`);
      r.ok(crR.link === null || crR.link >= AA,
        `${f}: e i suoi link pure (${crR.link}:1)`);
    }

    // Sulla propria pagina la riga "Organizzatore" non si stampa: sarebbe un
    // link all'intestazione che si sta leggendo.
    const seStesso = await q.page.$$eval('.co-dati dt',
      (dts) => dts.filter((dt) => /organizzator/i.test(dt.textContent)).length);
    r.ok(seStesso === 0, `${f}: nessuna riga "Organizzatore" verso se stessa`);

    // robots e sitemap d'accordo, che e' l'invariante che aggiorna_sitemap
    // dichiara di se': una URL in sitemap con robots noindex sono due ordini
    // che si contraddicono.
    //
    // NON si confronta piu' con l'hub, e il perche' vale la pena saperlo. Dal
    // 26/08/2026 la pagina di una realta' entra in indice quando la SUA riga
    // dice "confermata" (confermata() in genera_corsi.py), mentre
    // CORSI_IN_INDICE resta padrone del solo hub: sono due decisioni
    // deliberatamente indipendenti - una sulla sezione, una sulla societa'.
    // "Uguale all'hub" diventava rossa alla prima realta' che confermava,
    // cioe' proprio quando il sito faceva la cosa giusta.
    const rob = await q.page.locator('meta[name="robots"]')
      .getAttribute('content').catch(() => '');
    r.ok(/^(no)?index, follow$/.test(rob), `${f}: robots "${rob}"`);
    // Vale in tutti e due i versi, ed e' il verso "in indice ma non annunciata"
    // quello che il 28/08/2026 non tornava: carezza.html era index, follow e
    // fuori sitemap, perche' il blocco si spegneva tutto con CORSI_IN_INDICE.
    // Una pagina pagata che Google fa fatica a trovare e' il difetto che si
    // scopre sei mesi dopo, guardando perche' non ha mai preso un'impressione.
    const inSitemap = sitemap.includes(`/corsi/${f}<`);
    const inIndice = !/noindex/.test(rob);
    r.ok(inSitemap === inIndice,
      `${f}: robots "${rob}" e ${inSitemap ? 'in sitemap' : 'fuori sitemap'}`);

    const can = await q.page.locator('link[rel="canonical"]')
      .getAttribute('href').catch(() => '');
    r.ok(can.endsWith(`/corsi/${f}`), `${f}: canonical su se stessa (${can})`);

    // Il title porta "ad" davanti a vocale: era "corsi per bambini a Alba".
    const tit = await q.page.title();
    r.ok(!/\sa [AEIOUÀÈÉÌÒÙ]/.test(tit), `${f}: title "${tit}"`);
    // Il paragrafo scritto dai dati c'e', e non promette giorni, orari o costi.
    const introR = await q.page.$eval('.cr-intro', (p) => p.textContent.trim())
      .catch(() => '');
    const promR = introR.match(/\b(giorni|orari|costi|prezzi)\b/i);
    r.ok(introR.length > 0 && !promR, !introR
      ? `${f}: manca il paragrafo d'apertura scritto dai dati`
      : promR ? `${f}: il paragrafo promette "${promR[1]}"` : `${f}: ${introR}`);
    const faqR = await q.page.$$eval('.co-faq-q', (qs) => qs.map((x) => ({
      q: x.textContent.trim(),
      a: x.nextElementSibling ? x.nextElementSibling.textContent.trim() : '' })));
    r.ok(faqR.every((x) => x.a && !/^no\b/i.test(x.a)),
      `${f}: ${faqR.length} domande, tutte con una risposta che non dice "no"`);

    // Le locandine degli eventi: se ce ne sono, i link devono esistere.
    const ev = await q.page.$$eval('.cr-ev', (as) => as.map((a) => a.getAttribute('href')));
    // Un OpenDay scritto come INDIRIZZO WEB e' il ripiego dichiarato in
    // openday() - la realta' annuncia la data sul proprio sito prima che
    // l'evento entri in agenda - e non e' un link rotto: e' un link a casa
    // d'altri, che su disco non si cerca.
    const evRotti = ev.filter((h) => !/^https?:/.test(h)
      && !fs.existsSync(path.join(RADICE, h.replace(/^\//, ''))));
    r.ok(evRotti.length === 0, evRotti.length
      ? `${f}: eventi verso pagine inesistenti: ${evRotti.join(', ')}`
      : `${f}: ${ev.length} eventi, tutti verso schede che esistono`);

    // ── gli eventi della societa', non solo i suoi open day ───────────────
    // Fino al 28/08/2026 questa sezione la riempiva SOLO la colonna OpenDay
    // dei corsi, e CàRezza aveva nove appuntamenti in agenda e ZERO qui - la
    // sezione non si stampava nemmeno. Quella colonna la scrive
    // collega_openday() nel downloader, che pretende "open day" nel nome
    // dell'evento: fa bene (se no il saggio di fine anno diventerebbe un open
    // day) ma era anche l'unica porta che c'era, quindi tutto il resto restava
    // fuori. Ora eventi_realta() cerca anche gli eventi che portano il nome
    // della societa' in coda al proprio.
    //
    // LA PROVA NON RIFA' IL CONFRONTO DEL GENERATORE, ed e' deliberato: un
    // secondo posto dove si decide chi si aggancia a chi divergerebbe al primo
    // ritocco, ed e' lo stesso motivo per cui i dati della realta' si scrivono
    // in un posto solo (_dati_realta). Chiede una cosa piu' DEBOLE, che per
    // costruzione non puo' divergere: se in registro c'e' qualcosa di
    // ovviamente suo e ancora da fare, qui sotto non ci puo' essere il vuoto.
    // E' la regressione vera - la sezione che sparisce - non l'algoritmo.
    const suoi = Object.values(registro).filter((rec) => !rec.ritirata
      && (rec.nome || '').includes(h1) && (rec.d_end || '') >= OGGI);
    r.ok(suoi.length === 0 || ev.length > 0, suoi.length
      ? `${f}: ${suoi.length} eventi a suo nome in registro, ${ev.length} in pagina`
      : `${f}: nessun evento a suo nome in registro, e infatti niente in pagina`);

    // Nessuna scheda gia' passata: un appuntamento finito non si annuncia,
    // che e' la regola che openday() ha da sempre ("un invito a una porta
    // chiusa"). Qui vale per tutti e due i modi di arrivarci.
    const conclusi = ev
      .map((h) => registro[h.replace('/eventi/', '').replace('.html', '')])
      .filter((rec) => rec && (rec.d_end || '') < OGGI);
    r.ok(conclusi.length === 0, conclusi.length
      ? `${f}: annuncia eventi gia' conclusi: ${conclusi.map((x) => x.nome).join(', ')}`
      : `${f}: nessun evento concluso fra quelli annunciati`);

    // Nessuna scheda SPOSTATA (02/10/2026, La Canunia): una riga corretta nel
    // foglio cambia slug, e il vecchio resta in registro come cartello verso il
    // nuovo. Annunciarlo vuol dire lo stesso evento due volte in fila, una delle
    // due verso una pagina che dice "si e' spostata".
    const spostati = ev
      .map((h) => registro[h.replace('/eventi/', '').replace('.html', '')])
      .filter((rec) => rec && rec.spostata);
    r.ok(spostati.length === 0, spostati.length
      ? `${f}: annuncia schede spostate: ${spostati.map((x) => x.slug).join(', ')}`
      : `${f}: nessuna scheda spostata fra quelle annunciate`);

    // E il nome della societa' non si ripete su ogni card: sta nel titolo
    // della sezione tre centimetri sopra, e ripeterlo e' la stessa
    // ripetizione che le pagine comune tolgono quando un gruppo e' tutto
    // della stessa categoria. Si guarda la FINE del titolo, che e' esattamente
    // il pezzo che _senza_societa() taglia: un evento fatto INSIEME a
    // un'altra realta' tiene il nome per intero, e li' non e' una ripetizione.
    const titoliEv = await q.page.$$eval('.cr-ev-n',
      (ns) => ns.map((n) => n.textContent.trim()));
    const ripetono = titoliEv.filter((t) => t.endsWith(h1));
    r.ok(ripetono.length === 0, ripetono.length
      ? `${f}: card che ripetono "${h1}": ${ripetono.join(' · ')}`
      : `${f}: ${titoliEv.length} card, nessuna ripete il nome della realtà`);

    // L'ANTEPRIMA (29/09/2026, Rovereto Central Park) e' orfana APPOSTA: e' la
    // pagina di esempio mandata a una societa' che non ha ancora detto si', e
    // ci si arriva solo dal link che le abbiamo mandato (STATI_ANTEPRIMA in
    // genera_corsi.py). La si riconosce dal registro: data/realta-pagine.json
    // e' l'elenco delle pagine PUBBLICHE, e un'anteprima non ci entra. Per lei
    // la regola si rovescia, e vale tutta: niente link dall'hub, noindex e
    // fuori sitemap - se una delle tre cade, l'anteprima e' uscita in pubblico.
    const slug = f.replace(/\.html$/, '');
    if (!(slug in realtaPubbliche)) {
      r.ok(!hub.includes(`/corsi/${f}`) && !hubServizi.includes(`/corsi/${f}`)
        && !hubCentri.includes(`/corsi/${f}`),
        `${f}: in anteprima, e né corsi.html né servizi/ né i centri la linkano`);
      r.ok(/noindex/.test(rob) && !inSitemap,
        `${f}: in anteprima, noindex e fuori sitemap`);
    } else {
      const daCorsi = hub.includes(`/corsi/${f}`);
      const daServizi = hubServizi.includes(`/corsi/${f}`);
      const daCentri = hubCentri.includes(`/corsi/${f}`);
      r.ok(daCorsi || daServizi || daCentri, daCorsi
        ? `${f}: corsi.html la linka (non è orfana)`
        : daServizi
          ? `${f}: servizi/ la linka (non è orfana: ha solo servizi)`
          : daCentri
            ? `${f}: una pagina dei centri la linka (non è orfana: ha solo centri)`
            : `${f}: né corsi.html né servizi/ né i centri la linkano (è orfana)`);
    }
    await q.ctx.close();
  }

  // ── 8. l'attribuzione arriva davvero in GA4 ──────────────────────────
  // Si riapre la pagina con uno stub al posto di gtag: quello che si prova non
  // e' che il DOM abbia gli attributi (l'ha appena detto la 7), e' che
  // daop-track.js li sappia risalire. Il preventDefault sta su window e non su
  // document APPOSTA: in fase di capture window viene prima, quindi il clic
  // arriva comunque all'ascoltatore del tracciamento ma la pagina non naviga.
  const spia = () => {
    window.addEventListener('click', (e) => e.preventDefault(), true);
  };
  const b = await apri(browser, 'corsi.html', 412, spia);
  // Il consenso si accende DOPO il caricamento, non nello script iniziale:
  // cookie-consent.js parte mettendo `daopConsensoAnalytics = false`, quindi un
  // flag acceso prima verrebbe spento da lui e la prova misurerebbe il banner.
  await b.page.evaluate(() => {
    window.__ga = [];
    window.daopConsensoAnalytics = true;
    window.gtag = function () { window.__ga.push([].slice.call(arguments)); };
  });

  // L'APERTURA DELLA SCHEDA: e' il denominatore di tutto il resto. Senza, a una
  // realta' si puo' dire "3 clic al tuo sito" ma non su quante volte.
  await b.page.locator('.event-card[data-org] .ev-row').first().click();
  const aperture = await b.page.evaluate(
    () => window.__ga.filter((e) => e[1] === 'apri_corso').map((e) => e[2]));
  r.ok(aperture.length === 1, `apri_corso: ${aperture.length} evento/i su un'apertura`);
  const a0 = aperture[0] || {};
  r.ok(!!(a0.organizer_id && a0.organizer_name && a0.course_id && a0.course_name),
    aperture.length
      ? `apri_corso porta ${JSON.stringify(a0.organizer_id)} / ${JSON.stringify(a0.course_name)}`
      : "apri_corso non e' arrivato: l'apertura di una scheda non si misura");
  // Richiudere non e' un secondo interessamento.
  await b.page.locator('.event-card[data-org] .ev-row').first().click();
  r.ok((await b.page.evaluate(
    () => window.__ga.filter((e) => e[1] === 'apri_corso').length)) === 1,
    'la chiusura di una scheda non conta come una seconda apertura');

  // I clic in uscita DENTRO una scatola con un padrone: sito, telefono, email,
  // social. Il conteggio si stampa apposta — oggi il foglio ha poche colonne
  // compilate, e una prova che passa a vuoto va distinta da una che passa.
  // I dettagli si aprono prima: i recapiti di un corso vivono dentro
  // `.ev-det[hidden]`, e un link nascosto non si puo' cliccare. E' anche
  // l'ordine vero — nessuno telefona senza aver aperto la scheda.
  for (const riga of await b.page.locator('.event-card[data-org] .ev-row').all()) {
    await riga.click();
  }
  // SI ITERA SUGLI ELEMENTI, NON SUGLI HREF. Prima si raccoglievano gli href e
  // per ognuno si cliccava `[href="..."]`.first(): con due corsi che portano lo
  // stesso numero — cioe' con una societa' che ha sei corsi e un telefono solo,
  // il caso normale — si cliccava tre volte la STESSA ancora e le ripetizioni
  // risultavano non tracciate. Il sito non c'entrava niente: era la prova a
  // contare male, e lo si e' visto solo il 26/08/2026, quando in pagina e'
  // entrata la prima societa' con piu' di un corso allo stesso recapito.
  const esterni = await b.page.locator(
    '[data-org] a[href^="tel:"], [data-org] a[href^="mailto:"], '
    + '[data-org] a[href^="http:"], [data-org] a[href^="https:"]').all();
  let orfani = 0;
  const orfaniHref = [];
  for (const ancora of esterni) {
    const href = await ancora.getAttribute('href');
    await b.page.evaluate(() => { window.__ga = []; });
    await ancora.click();
    // Non `__ga[0]`: aprendo i dettagli la pagina cambia altezza e uno
    // `scroll_depth` puo' infilarsi davanti al clic. Si cerca la destinazione.
    const p = await b.page.evaluate((h) => {
      const e = window.__ga.find((x) => x[2] && x[2].destination_url === h);
      return e ? e[2] : null;
    }, href);
    if (!p || !p.organizer_id) { orfani += 1; orfaniHref.push(href); }
  }
  // IL MESSAGGIO DICE QUALE, e non e' pignoleria: il 19/09/2026 "1 clic su 161"
  // e' costato mezz'ora di diagnosi con una prova usa-e-getta, e la risposta
  // era un href - lo stesso numero due volte nella stessa scheda, il secondo
  // scartato dall'antirimbalzo di daop-track.js (800 ms).
  r.ok(orfani === 0, orfani
    ? `${orfani} clic su ${esterni.length} non sono attribuiti a nessuna `
      + `realta': ${orfaniHref.join(', ')}`
    : `${esterni.length} clic in uscita dentro una scheda, tutti attribuiti`);

  // E IL CONTRARIO, che e' la meta' che si dimentica: un link che non sta
  // dentro la scheda di nessuno — l'invito alle societa' in fondo, il footer —
  // non deve prendersi l'attribuzione dell'ultima realta' della pagina.
  await b.page.evaluate(() => { window.__ga = []; });
  const fuoriBox = b.page.locator('.co-nota a[href^="mailto:"]').first();
  if (await fuoriBox.count()) {
    const suo = await fuoriBox.getAttribute('href');
    await fuoriBox.click();
    const p = await b.page.evaluate((h) => {
      const e = window.__ga.find((x) => x[2] && x[2].destination_url === h);
      return e ? e[2] : null;
    }, suo);
    r.ok(!!p && !p.organizer_id,
      !p
        ? "il clic fuori dalle schede non ha prodotto nessun evento (stub muto?)"
        : p.organizer_id
          ? `un link fuori dalle schede e' attribuito a ${p.organizer_id}`
          : "un link fuori dalle schede non e' attribuito a nessuna realta'");
  }

  await b.ctx.close();

  // ── le ancore arrivano SOPRA la barra, non sotto ───────────────────────
  // Difetto misurato l'11/09/2026: il "← Tutti i corsi" delle nove pagine
  // realta' punta a #co-lista, e #co-lista atterrava 108px SOTTO la barra
  // appiccicosa sul telefono (68 a 760px, 16 a 1280). Stessa cosa per le
  // ancore #r-<slug>, che sono quelle che girano su WhatsApp. Il CSS aveva un
  // scroll-margin-top:120px e un commento che diceva la cosa giusta ("senza,
  // l'elenco atterra sotto la barra in cima"): il numero pero' non era mai
  // stato misurato contro la barra vera, che sta a 160px sul telefono.
  //
  // LA PROVA MISURA IL RESO, e non legge il CSS: e' la lezione della barra
  // delle azioni alta 915px e del crumb a 1,07:1. E il tetto lo MISURA anche
  // lui, invece di scriverlo qui - se no diventa rossa al primo ritocco della
  // barra, che e' alta quanto la decide il dato (Chrome dimensiona ogni
  // <select> sull'opzione piu' lunga, e i comuni cambiano col foglio).
  //
  // Le ancore si pescano DALLA PAGINA e non si scrivono qui: un elenco di
  // slug invecchierebbe alla prima realta' nuova, che e' l'inciampo gia'
  // pagato piu' volte in questo repo.
  //
  // Si arriva con una navigazione vera, hash compreso, e non impostando
  // location.hash a pagina ferma: meta' del difetto era html{scroll-behavior:
  // smooth} ereditato dal guscio, che parte, attraversa righe che si disegnano
  // mentre passa (content-visibility:auto) e si lascia il bersaglio sotto i
  // piedi - #r-carezza finiva 355px oltre. Quel pezzo si vede solo al
  // caricamento.
  r.titolo('corsi.html — le ancore non finiscono sotto la barra');
  for (const larghezza of [412, 1280]) {
    const a = await apri(browser, 'corsi.html', larghezza);
    const bersagli = await a.page.evaluate(() => {
      const id = (s) => { const e = document.querySelector(s); return e && e.id ? '#' + e.id : null; };
      return ['#co-lista', id('.co-realta[id]'), id('#co-lista .event-card[id]'), '#domande']
        .filter((x) => x && document.querySelector(x));
    });
    r.ok(bersagli.length >= 2,
      `${larghezza}px: ${bersagli.length} ancore da controllare (${bersagli.join(' ')})`);
    for (const h of bersagli) {
      await a.page.goto('file://' + path.join(RADICE, 'corsi.html') + h,
        { waitUntil: 'load', timeout: 120000 });
      await a.page.waitForTimeout(700);
      const m = await a.page.evaluate((sel) => {
        const e = document.querySelector(sel);
        const b = e.getBoundingClientRect();
        const nav = document.querySelector('nav');
        const bar = document.querySelector('.ev-toolbar');
        // Il tetto e' di due pezzi: la nav fissa e la barra dei filtri, che
        // resta incollata sotto di essa per tutta la pagina.
        let tetto = nav ? nav.getBoundingClientRect().bottom : 0;
        if (bar && getComputedStyle(bar).position === 'sticky') {
          const bb = bar.getBoundingClientRect();
          if (bb.top <= tetto + 4) tetto = Math.max(tetto, bb.bottom);
        }
        // Il punto e' appena dentro il bordo alto e non a meta': questi
        // bersagli sono anche contenitori alti migliaia di pixel, e il loro
        // centro sta fuori schermo.
        const sopra = document.elementFromPoint(Math.round(b.left + 4), Math.round(b.top + 4));
        return { top: Math.round(b.top), tetto: Math.round(tetto),
                 vh: window.innerHeight, suo: !!(sopra && e.contains(sopra)) };
      }, h);
      // Tre cose insieme, come per le ancore di luoghi.html: sotto il tetto,
      // dentro lo schermo (se no si e' atterrati OLTRE - e' l'altra meta' del
      // difetto, quella dello smooth) e in quel punto non c'e' nient'altro
      // sopra.
      r.ok(m.top >= m.tetto && m.top < m.vh && m.suo,
        m.top < m.tetto
          ? `${larghezza}px: ${h} arriva a ${m.top}px, COPERTO di ${m.tetto - m.top}px dalla barra`
          : m.top >= m.vh
            ? `${larghezza}px: ${h} arriva a ${m.top}px, cioe' OLTRE lo schermo (alto ${m.vh})`
            : !m.suo
              ? `${larghezza}px: ${h} arriva a ${m.top}px ma in quel punto c'e' qualcos'altro sopra`
              : `${larghezza}px: ${h} arriva scoperto, a ${m.top}px sotto un tetto di ${m.tetto}px`);
    }
    // E --ev-sticky dice la stessa cosa del tetto misurato: e' la variabile
    // con cui l'agenda tiene ferme le intestazioni dei giorni, e qui la
    // scrivono le ancore. Due misure della stessa cosa che divergono sarebbero
    // il difetto di domani, non di oggi.
    const v = await a.page.evaluate(() => {
      const bar = document.querySelector('.ev-toolbar');
      return {
        scritta: parseInt(getComputedStyle(document.documentElement)
          .getPropertyValue('--ev-sticky'), 10) || 0,
        vera: bar ? 68 + Math.round(bar.getBoundingClientRect().height) : 68,
      };
    });
    r.ok(Math.abs(v.scritta - v.vera) <= 1,
      `${larghezza}px: --ev-sticky vale ${v.scritta}px e la barra ne misura ${v.vera}`);
    await a.ctx.close();
  }

  // ── il verso opposto: dalla scheda evento alla pagina di chi organizza ──
  // Senza questo il legame e' mezzo: la pagina di CàRezza raccoglie i suoi
  // appuntamenti, ma chi arriva da Google su "Sogni d'Oro Racconigi" trovava
  // solo /corsi.html generico. Lo stampa link_realta() in genera_eventi.py,
  // leggendo data/realta-pagine.json che scrive genera_corsi.py.
  //
  // Si legge dai file, non col browser: sono ~400 schede, e aprirle tutte per
  // un attributo costerebbe piu' di tutta la suite messa insieme.
  //
  // LA PROVA GUARDA IL VERSO PERICOLOSO, e solo quello. "Ogni realta' con
  // eventi deve ricevere il link dalle sue schede" sarebbe rossa per un giro
  // ogni volta che nasce una realta' nuova: in CI genera_eventi gira PRIMA di
  // genera_corsi, quindi legge il registro della notte prima - e' il ritardo
  // di un giro dichiarato in indice_realta(), e una prova che non lo ammette
  // diventa rossa proprio quando il sito fa la cosa giusta (e' successo tre
  // volte: la copertura delle coordinate, il conteggio delle quattro porte, il
  // robots delle pagine realta'). Il verso opposto invece non ha scuse: un
  // link a una pagina che genera_corsi ha appena cancellato e' un 404.
  r.titolo('il rimando dalla scheda evento alla realtà');
  const dirEventi = path.join(RADICE, 'eventi');
  const schedeEv = fs.existsSync(dirEventi)
    ? fs.readdirSync(dirEventi).filter((n) => n.endsWith('.html')) : [];
  const rimandi = [];
  for (const n of schedeEv) {
    const html = fs.readFileSync(path.join(dirEventi, n), 'utf8');
    const m = html.match(/Organizzatore:<\/strong>\s*<a href="(\/corsi\/[^"]+)"/);
    if (m) rimandi.push({ scheda: n, verso: m[1] });
  }
  const rimandiRotti = rimandi.filter((x) => !fs.existsSync(path.join(RADICE, x.verso.slice(1))));
  r.ok(rimandiRotti.length === 0, rimandiRotti.length
    ? `schede che rimandano a pagine realtà inesistenti: ${rimandiRotti.map((x) => x.scheda + ' -> ' + x.verso).join(', ')}`
    : `${rimandi.length} schede rimandano a una realtà, tutte verso pagine che esistono`);

  // E il rimando non si stampa su una scheda RITIRATA: quella pagina dichiara
  // di non essere attendibile e manda all'agenda, quindi non e' il posto da
  // cui presentare una realta'. Lo garantisce `facts = []` in render_pagina, e
  // questa prova e' li' perche' quella riga si toglie per distrazione.
  const suRitirate = rimandi.filter((x) => fs
    .readFileSync(path.join(dirEventi, x.scheda), 'utf8').includes('Scheda ritirata:'));
  r.ok(suRitirate.length === 0, suRitirate.length
    ? `schede ritirate che presentano una realtà: ${suRitirate.map((x) => x.scheda).join(', ')}`
    : 'nessuna scheda ritirata presenta una realtà');

  return r;
};
