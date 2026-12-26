// /luoghi.html: l'elenco filtrabile dei posti.
//
// Quello che si prova qui non e' "la pagina si apre", e' che reggano le tre
// decisioni su cui e' costruita, che sono anche le tre che qualcuno smonterebbe
// per distrazione:
//
//   1. la riga e' un <details>, quindi funziona senza JavaScript;
//   2. un gruppo comune svuotato dai filtri si porta via la sua intestazione;
//   3. il premium AGGIUNGE ma non RIORDINA - l'ordine resta alfabetico.
//
// La terza e' l'unica che vale anche come impegno verso chi legge (e verso
// l'art. 22 del Codice del consumo), quindi si controlla sull'output vero: se
// un giorno qualcuno ordinasse l'elenco per "premium prima", questa prova
// diventa rossa.
'use strict';

const fs = require('fs');
const path = require('path');
const { apri, esito, RADICE } = require('./_aiuto');

// Dal 12/12/2026 l'elenco sta in una pagina per provincia e /luoghi.html e'
// l'indice. Le prove che aprono una pagina usano la provincia piu' grande; quelle
// che leggono i file li leggono tutti (LISTE). Nessun nome di provincia scritto
// qui oltre a questo: le pagine si trovano su disco.
const LISTE = fs.readdirSync(RADICE).filter((f) => /^luoghi-provincia-[a-z-]+\.html$/.test(f)).sort();
const LISTA = LISTE.slice().sort((a, b) =>
  fs.statSync(path.join(RADICE, b)).size - fs.statSync(path.join(RADICE, a)).size)[0];
const leggi = (f) => fs.readFileSync(path.join(RADICE, f), 'utf8');

// Le righe dell'ELENCO. Il riquadro "Sponsorizzati" ne contiene delle copie,
// che passano dagli stessi filtri ma non si contano: vedi le prove sul riquadro.
const RIGA = '.lg-row[data-cat]:not(.lg-vetrina .lg-row)';
const visibili = (page) => page.locator(`${RIGA}:not([hidden])`).count();

module.exports = async function luoghi(browser) {
  const r = esito();

  // ── l'indice e i link di prima ────────────────────────────────────────
  // /luoghi.html non ha piu' le righe, ma tutti i link vecchi (#lg-…, #c-…,
  // ?prov=) devono arrivare alla provincia giusta, con la riga aperta.
  r.titolo('luoghi.html — l\'indice delle province');
  r.ok(LISTE.length > 0, `${LISTE.length} pagine di provincia: ${LISTE.join(', ')}`);
  let { ctx, page } = await apri(browser, 'luoghi.html', 412);
  const carte = await page.$$eval('a.lg-pc', (a) => a.map((x) => x.getAttribute('href').slice(1)));
  r.ok(carte.length === LISTE.length && carte.every((c) => LISTE.includes(c)),
    `l'indice porta a ogni pagina di provincia (${carte.length})`);
  const hubCom = await page.$$eval('.lg-com a', (a) => a.map((x) => x.getAttribute('href')));
  const idDi = {};
  for (const f of LISTE) idDi[f] = new Set([...leggi(f).matchAll(/ id="([^"]+)"/g)].map((m) => m[1]));
  const hubRotti = hubCom.filter((h) => { const [f, a] = h.slice(1).split('#'); return !(idDi[f] && idDi[f].has(a)); });
  r.ok(hubCom.length > 0 && hubRotti.length === 0, hubRotti.length
    ? `comuni dell'indice verso ancore che non ci sono: ${hubRotti.slice(0, 3).join(', ')}`
    : `ogni comune dell'indice porta al suo gruppo (${hubCom.length})`);
  r.ok(await page.locator(RIGA).count() === 0, 'l\'indice non ripete le righe');
  await ctx.close();
  const rigaLista = [...leggi(LISTA).matchAll(/<details class="lg-row[^"]*" id="(lg-[^"]+)"/g)]
    .map((m) => m[1]).find((x) => !x.endsWith('-ev'));
  const gruppoLista = [...leggi(LISTA).matchAll(/<h2 id="(c-[^"]+)"/g)][0][1];
  for (const [vecchio, atteso, aperta] of [
    [`luoghi.html#${rigaLista}`, `${LISTA}#${rigaLista}`, rigaLista],
    [`luoghi.html#${gruppoLista}`, `${LISTA}#${gruppoLista}`, null],
    [`luoghi.html?prov=${gruppoLista.slice(2, 4)}`, `${LISTA}?prov=${gruppoLista.slice(2, 4)}`, null]]) {
    ({ ctx, page } = await apri(browser, vecchio, 412));
    await page.waitForTimeout(600);
    const dove = page.url().replace(/^.*\//, '');
    const ok = dove === atteso && (!aperta ||
      await page.evaluate((id) => document.getElementById(id).open, aperta));
    r.ok(ok, `/${vecchio} -> /${dove}${aperta ? ', riga aperta' : ''}`);
    await ctx.close();
  }

  r.titolo(`${LISTA} — telefono 412px`);
  ({ ctx, page } = await apri(browser, LISTA, 412));

  // Il peso (12/12/2026): Googlebot di un HTML legge i primi 2 MB e taglia li'.
  // Qui la descrizione dei luoghi esiste solo in questa pagina, quindi sopra
  // quella soglia una parte dell'elenco sparisce da Google senza un errore.
  for (const f of ['luoghi.html', ...LISTE]) {
    const peso = fs.statSync(path.join(RADICE, f)).size;
    r.ok(peso < 1800 * 1000,
      `${f} pesa ${Math.round(peso / 1000)} KB (Googlebot legge i primi 2000)`);
  }
  // «Manca qualcosa?» non sta nella pagina: la rimette il JS quando la riga
  // si apre, una volta sola anche riaprendola.
  const idM = await page.locator('details.lg-row[data-m]').first().getAttribute('id');
  if (idM) {
    const rM = page.locator('#' + idM);
    await rM.locator('summary').click();
    await rM.locator('summary').click();
    await rM.locator('summary').click();
    await page.waitForTimeout(200);
    const frasi = await rM.locator('.lg-manca a[href="/index.html#social"]').count();
    r.ok(frasi === 1, `«Manca qualcosa?» aprendo la riga: ${frasi} (attesa 1)`);
    await rM.locator('summary').click();
  } else {
    r.ok(false, 'nessuna riga con data-m: la frase «Manca qualcosa?» non torna da nessuna parte');
  }
  const tot = await page.locator(RIGA).count();
  r.ok(tot > 0, `${tot} luoghi in pagina`);

  // ── senza JavaScript la riga si apre lo stesso ────────────────────────
  r.ok(await page.evaluate(() =>
    [...document.querySelectorAll('.lg-row')].every((d) => d.tagName === 'DETAILS')),
    'ogni riga e\' un <details>: si apre anche senza JS');
  await page.locator('.lg-row summary').first().click();
  await page.waitForTimeout(200);
  r.ok(await page.locator('.lg-row').first().evaluate((d) => d.open),
    'la riga si apre al tocco');
  r.ok((await page.locator('.lg-row').first().locator('.lg-body').innerText()).trim().length > 20,
    'aperta, la riga dice qualcosa');
  await page.locator('.lg-row summary').first().click();
  await page.waitForTimeout(150);

  // ── la categoria si scrive, non solo si colora ────────────────────────
  r.ok((await page.locator('.lg-cat').first().textContent()).trim().length > 0,
    'la categoria si legge in riga, non e\' solo un colore');

  if (!(await page.locator('#lg-toolbar').count())) {
    r.ok(tot < 12, `niente barra filtri con ${tot} luoghi (sotto la soglia)`);
    await ctx.close();
    return r;
  }

  r.ok(await visibili(page) === tot, `a riposo si vedono tutti: ${tot}`);
  r.ok((await page.textContent('#lg-count')).trim() === '', 'a riposo il conteggio resta muto');
  // Quattro tendine sul telefono vanno a capo: 156px invece di 109. E' voluto,
  // ed e' il contrario della scelta fatta quando la pagina aveva solo i luoghi
  // dedotti dall'agenda. Il dato e' cambiato: con centinaia di luoghi scelti a
  // mano l'elenco non si scorre, si filtra. La soglia resta per accorgersi se
  // un giorno diventassero sei.
  r.ok(await page.locator('#lg-toolbar').evaluate((b) => b.offsetHeight) <= 170,
    'la barra filtri non supera le due righe sul telefono');

  // Una tendina che offre solo "tutti" non si stampa: e' un comando che non fa
  // niente. Due voci (tutti + una scelta) sono un comando vero, quindi la
  // soglia e' >1, non >2.
  r.ok(await page.evaluate(() =>
    [...document.querySelectorAll('#lg-toolbar select.ev-select')]
      .every((s) => s.options.length > 1)),
    'nessuna tendina senza una scelta da fare');

  // ── i filtri ──────────────────────────────────────────────────────────
  const cat = await page.$eval('#lg-toolbar [data-campo="cat"]', (s) => s.options[1].value);
  await page.selectOption('#lg-toolbar [data-campo="cat"]', cat);
  await page.waitForTimeout(250);
  const n = await visibili(page);
  r.ok(n > 0 && n < tot, `filtro tipo di luogo "${cat}": ${n}/${tot}`);
  r.ok(await page.evaluate((c) =>
    [...document.querySelectorAll('.lg-row[data-cat]:not([hidden])')]
      .every((l) => l.dataset.cat === c), cat), 'restano solo le righe del tipo scelto');
  r.ok(/\d+ luogh?[io] con questi filtri/.test(await page.textContent('#lg-count')),
    'il conteggio compare quando si filtra');

  // Il guasto che si vede solo filtrando: il nome di un comune rimasto in aria
  // sopra il vuoto.
  r.ok(await page.evaluate(() =>
    [...document.querySelectorAll('.lg-grp')]
      .every((g) => g.hidden === !g.querySelector('.lg-row[data-cat]:not([hidden])'))),
    'i gruppi comune rimasti vuoti spariscono con la loro intestazione');

  // Il comune NON e' una tendina: con 297 voci il selettore nativo di Android
  // copre quasi tutto lo schermo e non si capisce come chiuderlo. E' un campo
  // di testo con <datalist>, e si scrive un pezzo di nome.
  const com = page.locator('#lg-toolbar input[data-campo="comune"]');
  if (await com.count()) {
    await page.selectOption('#lg-toolbar [data-campo="cat"]', 'all');
    r.ok(await page.locator('#lg-toolbar select[data-campo="comune"]').count() === 0,
      'il comune non e\' una <select>: niente pannello a tutto schermo su Android');
    const quante = await page.locator('#lg-comuni option').count();
    r.ok(quante > 1, `${quante} comuni suggeriti`);

    const nome = await page.locator('#lg-comuni option').first().getAttribute('value');
    await com.fill(nome);
    await page.waitForTimeout(300);
    const n2 = await visibili(page);
    r.ok(n2 > 0 && n2 < tot, `filtro comune "${nome}": ${n2}/${tot}`);
    r.ok(await page.evaluate((c) => {
      const s = c.normalize('NFKD').replace(/[̀-ͯ]/g, '')
        .replace(/[^a-zA-Z0-9]+/g, '-').replace(/^-+|-+$/g, '').toLowerCase();
      return [...document.querySelectorAll('.lg-row[data-cat]:not([hidden])')]
        .every((l) => l.dataset.comune.indexOf(s) > -1);
    }, nome), 'resta solo quel comune');

    // Basta un pezzo di nome: e' il punto del campo di testo.
    await com.fill(nome.slice(0, 4));
    await page.waitForTimeout(300);
    r.ok(await visibili(page) >= n2, `scrivendo solo "${nome.slice(0, 4)}" li trova lo stesso`);

    const altra = await page.evaluate(() => {
      const p = document.querySelector('select[data-campo="prov"]');
      return p && p.options.length > 2 ? p.options[p.options.length - 1].value : null;
    });
    if (altra) {
      await com.fill(nome);
      await page.selectOption('#lg-toolbar [data-campo="prov"]', altra);
      await page.waitForTimeout(300);
      r.ok(await com.inputValue() === '',
        'cambiando provincia il comune incompatibile si cancella, non resta scritto e senza risultati');
      r.ok(await page.locator('#lg-comuni option').count() < quante,
        'restano suggeriti i comuni della sola provincia scelta');
      await page.selectOption('#lg-toolbar [data-campo="prov"]', 'all');
    }
    await com.fill('');
    // Il filtro categoria era stato azzerato qui sopra per isolare il comune:
    // va rimesso, se no la prova che li somma parte da uno stato diverso da
    // quello che crede.
    await page.selectOption('#lg-toolbar [data-campo="cat"]', cat);
    await page.waitForTimeout(200);
  }

  const prov = await page.locator('#lg-toolbar [data-campo="prov"]');
  if (await prov.count()) {
    const p = await prov.evaluate((s) => s.options[1].value);
    await page.selectOption('#lg-toolbar [data-campo="prov"]', p);
    await page.waitForTimeout(250);
    r.ok(await page.evaluate((a) =>
      [...document.querySelectorAll('.lg-row[data-cat]:not([hidden])')]
        .every((l) => l.dataset.cat === a.c && l.dataset.prov === a.p), { c: cat, p }),
      'i due filtri si sommano');
    await page.selectOption('#lg-toolbar [data-campo="prov"]', 'all');
  }

  // IL BUCO. Il gruppo comune e' un <section>, e il foglio di stile del sito ha
  // `section{padding:100px 24px}` per le fasce della home: senza un padding:0
  // ogni comune si portava dietro 72px di vuoto sopra e 72 sotto. Senza filtri
  // non si vedeva (le sezioni sono alte), filtrando restava una riga in mezzo a
  // 144px di niente. Si controlla che la sezione sia alta quanto il suo
  // contenuto, ed e' proprio quando si filtra che il difetto salta fuori.
  r.ok(await page.evaluate(() => {
    const male = [];
    for (const s of document.querySelectorAll('.lg-grp')) {
      if (s.hidden) continue;
      const box = s.getBoundingClientRect();
      const figli = [...s.children].filter((c) => c.getBoundingClientRect().height > 0);
      if (!figli.length) continue;
      const primo = figli[0].getBoundingClientRect();
      const ultimo = figli[figli.length - 1].getBoundingClientRect();
      if (box.bottom - ultimo.bottom > 12 || primo.top - box.top > 12) male.push(s.id);
    }
    return male.length === 0;
  }), 'nessun gruppo comune si porta dietro spazio vuoto (il <section> del sito)');
  await page.selectOption('#lg-toolbar [data-campo="cat"]', 'all');
  await page.waitForTimeout(200);

  await page.fill('#lg-q', 'zzzznientedeltutto');
  await page.waitForTimeout(300);
  r.ok(await visibili(page) === 0, 'ricerca senza risultati: nessuna riga');
  r.ok(!(await page.locator('#lg-vuoto').evaluate((n) => n.hidden)),
    'compare il messaggio "nessun luogo con questi filtri"');
  await page.click('#lg-reset');
  await page.waitForTimeout(300);
  r.ok(await visibili(page) === tot, '"azzera i filtri" li fa tornare tutti');
  r.ok(await page.locator('#lg-vuoto').evaluate((n) => n.hidden), 'il messaggio sparisce');

  // ── «Feste di compleanno» nella riga chiusa (02/10/2026) ─────────────
  // Nessun conteggio: «64 posti» sarebbe rosso il giorno che Giovanni spegne
  // una casella, cioe' quando il sito fa la cosa giusta. Si prova che pillola
  // e riga aperta dicano la stessa cosa, NEI DUE VERSI (la pillola viene dal
  // Tag come il pratico: due sorgenti si contraddirebbero), e che sul telefono
  // la pillola stia fra le due che si vedono.
  const feste = await page.evaluate(() => {
    const righe = [...document.querySelectorAll('.lg-grp > .lg-row[data-cat]')];
    let soloPillola = 0, soloCorpo = 0, nascoste = 0, con = 0;
    for (const d of righe) {
      const pill = d.querySelector('.lg-pills .is-feste');
      const corpo = [...d.querySelectorAll('.lg-serv .is-pratico')]
        .some((li) => li.textContent.trim() === 'Feste di compleanno');
      if (pill && !corpo) soloPillola++;
      if (corpo && !pill) soloCorpo++;
      if (pill) {
        con++;
        if (getComputedStyle(pill).display === 'none') nascoste++;
      }
    }
    return { soloPillola, soloCorpo, nascoste, con };
  });
  if (feste.con) {
    r.ok(feste.soloPillola === 0 && feste.soloCorpo === 0,
      feste.soloPillola || feste.soloCorpo
        ? `pillola e riga aperta non d'accordo: ${feste.soloPillola} solo pillola, ${feste.soloCorpo} solo corpo`
        : 'la pillola «Feste di compleanno» c\'e\' dove la riga aperta lo dice, e solo li\'');
    r.ok(feste.nascoste === 0,
      feste.nascoste ? `${feste.nascoste} pillole compleanno nascoste sul telefono`
        : 'sul telefono la pillola compleanno si vede (sta fra le prime due)');
  } else {
    console.log('  nota  nessun posto con feste di compleanno: prove della pillola saltate');
  }
  await ctx.close();

  // ── il link con la ricerca gia' scritta ───────────────────────────────
  r.titolo('luoghi.html?q=&prov= — il link da mandare');
  ({ ctx, page } = await apri(browser, 'luoghi.html?q=feste+di+compleanno&prov=cuneo', 412));
  const pre = await page.evaluate(() => {
    const q = document.getElementById('lg-q');
    const p = { value: (location.pathname.match(/luoghi-provincia-cuneo/) ? 'cn' : location.pathname) };
    const righe = [...document.querySelectorAll('.lg-grp > .lg-row[data-cat]')];
    const viste = righe.filter((d) => !d.hidden);
    const attese = righe.filter((d) => d.dataset.prov === 'cn' && d.querySelector('.is-feste'));
    return {
      q: q ? q.value : null, prov: p ? p.value : null,
      viste: viste.length,
      fuori: viste.filter((d) => d.dataset.prov !== 'cn' ||
        !d.textContent.toLowerCase().includes('feste di compleanno')).length,
      perse: attese.filter((d) => d.hidden).length,
    };
  });
  r.ok(pre.q === 'feste di compleanno', `?q= scrive nella casella di ricerca (${pre.q})`);
  r.ok(pre.prov === 'cn', `?prov=cuneo porta alla pagina di Cuneo (${pre.prov})`);
  r.ok(pre.fuori === 0, pre.fuori ? `${pre.fuori} righe mostrate che non c'entrano`
    : 'si vedono solo righe di Cuneo che parlano di feste di compleanno');
  r.ok(pre.perse === 0, pre.perse ? `${pre.perse} posti di Cuneo con la pillola restano nascosti`
    : 'ogni posto di Cuneo con la pillola e\' nell\'elenco');
  await ctx.close();
  ({ ctx, page } = await apri(browser, 'luoghi.html?prov=torino', 412));
  await page.waitForTimeout(400);
  r.ok(/\/luoghi\.html\?prov=torino$/.test(page.url()),
    'una provincia che non abbiamo si ignora: resta l\'indice');
  await ctx.close();

  // ── le convenzioni che qualcuno smonterebbe per distrazione ───────────
  r.titolo(`${LISTA} — convenzioni`);
  ({ ctx, page } = await apri(browser, LISTA, 412));

  r.ok(await page.evaluate(() =>
    getComputedStyle(document.querySelector('.lg-row')).contentVisibility === 'auto'),
    'content-visibility:auto sulle righe: e\' la voce piu\' pesante della pagina');

  // Il premium aggiunge, non riordina. Se l'elenco fosse ordinato per "chi
  // paga prima" questa prova diventa rossa - ed e' anche quello che il blocco
  // #come-ordiniamo promette a chi legge.
  r.ok(await page.locator('#come-ordiniamo').count() === 1,
    'la pagina dichiara come e\' ordinata (art. 22 Codice del consumo)');

  // La coda corta (24/09/2026): la data sta in cima, come su /halloween.html,
  // e una volta sola; in fondo non tornano la riga delle porte e la nota
  // "Pagina rigenerata". Cercando un comune con due luoghi, sotto c'era piu'
  // testo nostro che risultati.
  const agg = await page.evaluate(() => ({
    inCima: !!document.querySelector('header.page-hero .ev-agg'),
    volte: (document.body.textContent.match(/Ultimo aggiornamento/g) || []).length,
    coda: !!document.querySelector('main .eco, main .ev-firma-nota'),
  }));
  r.ok(agg.inCima && agg.volte === 1, agg.inCima
    ? `la data dell'aggiornamento sta in cima (${agg.volte} volta/e in pagina)`
    : 'la data dell\'aggiornamento non sta nell\'intestazione');
  r.ok(!agg.coda, 'in fondo niente riga delle porte ne\' nota di rigenerazione');

  // Due id uguali sono HTML non valido e mandano ogni ancora sul primo dei due.
  // Ci si arriva dai DATI, non dal codice: un comune scritto in due grafie
  // ("Montegrosso d'Asti" e "Montegrosso D'Asti") o lo stesso nome in due
  // province ("Ronco Scrivia" in AL e in GE). Non si vede guardando la pagina.
  r.ok(await page.evaluate(() => {
    const visti = new Set();
    for (const e of document.querySelectorAll('[id]')) {
      if (visti.has(e.id)) return false;
      visti.add(e.id);
    }
    return true;
  }), 'nessun id ripetuto in pagina');

  // I nomi non gridano. Nel foglio 126 righe su 823 sono scritte tutte in
  // maiuscolo, e in elenco "SCUOLA PARITARIA SACRO CUORE" sopra "Studio Danza
  // My Balance" sembra un errore. Si controlla che in pagina non ne resti
  // nessuno tutto maiuscolo, salvo le sigle (ASD, A.S.D., SSD).
  r.ok(await page.evaluate(() => {
    const grida = [...document.querySelectorAll('.lg-nome')]
      .map((n) => n.textContent.trim())
      .filter((t) => t.length > 4 && !/[a-zàèéìòù]/.test(t))
      .filter((t) => t.split(/\s+/).some((p) => p.replace(/[^A-Za-z]/g, '').length > 5));
    return grida.length === 0;
  }), 'nessun nome tutto in maiuscolo');

  // Un link verso il sito di chi paga e' un link commerciale: senza
  // rel="sponsored" (o almeno nofollow) e' uno schema di link, e Google lo paga
  // con un'azione manuale sul DOMINIO - cioe' su eventi.html, che e' la pagina
  // che regge il traffico. Il rischio non resta su questa pagina.
  r.ok(await page.evaluate(() => {
    const fuori = [...document.querySelectorAll('.lg-row a[href^="http"]')]
      .filter((a) => !/daop\.it|google\.com\/maps/.test(a.href));
    return fuori.length > 0 && fuori.every((a) => {
      const rel = (a.getAttribute('rel') || '');
      const pagata = !!a.closest('.lg-row.is-prem');
      return pagata ? /sponsored/.test(rel) : /nofollow|sponsored/.test(rel);
    });
  }), 'i link in uscita sono qualificati: sponsored sulle schede a pagamento, nofollow sulle altre');
  r.ok(await page.evaluate(() => {
    const norm = (s) => s.trim().toLowerCase().normalize('NFD').replace(/[^a-z0-9 ]/g, '');
    return [...document.querySelectorAll('.lg-grp')].every((g) => {
      const nomi = [...g.querySelectorAll('.lg-row[data-cat] .lg-nome')].map((n) => norm(n.textContent));
      return nomi.every((v, i) => i === 0 || nomi[i - 1] <= v);
    });
  }), 'dentro ogni comune l\'ordine e\' alfabetico: nessuna riga comprata sale');
  r.ok(await page.evaluate(() => {
    const prem = [...document.querySelectorAll('.lg-row.is-prem')];
    // Fuori dalla vetrina dichiarata, una scheda curata non sta mai in cima al
    // suo gruppo per il fatto di essere curata: sta dove la mette l'alfabeto.
    return prem.every((p) => p.closest('.lg-vetrina') || p.closest('.lg-grp'));
  }), 'le schede sponsorizzate stanno nell\'elenco, non sopra di esso');

  // ── chi paga si dichiara, a parole e su ogni schermo ──────────────────
  // Fino all'11/09/2026 una scheda a pagamento diceva "★ Scheda curata", e sul
  // telefono le pillole perdono la parola: a 412px restava la sola stella. Un
  // segno da solo non dichiara un pagamento (FTC, Digital Chart IAP). Si guarda
  // lo stile CALCOLATO e non l'HTML: una regola che nasconde l'etichetta sotto
  // i 600px lascerebbe l'HTML perfettamente giusto.
  const spons = await page.evaluate(() => {
    const prem = [...document.querySelectorAll('.lg-row.is-prem')].filter((d) => !d.hidden);
    const male = prem.filter((d) => {
      const s = d.querySelector('.lg-txt > .lg-spons');
      if (!s || s.textContent.trim() !== 'Sponsorizzato') return true;
      for (let n = s; n && n !== d; n = n.parentElement) {
        const st = getComputedStyle(n);
        if (st.display === 'none' || st.visibility === 'hidden' || +st.opacity === 0) return true;
      }
      return parseFloat(getComputedStyle(s).fontSize) < 10;
    });
    // Il verso che si dimentica: la parola su una scheda che NON paga e' la
    // stessa bugia girata al contrario.
    const bugie = [...document.querySelectorAll('.lg-spons')]
      .filter((s) => !s.closest('.lg-row.is-prem')).length;
    return { prem: prem.length, male: male.length, bugie };
  });
  if (spons.prem) {
    r.ok(spons.male === 0,
      `ogni scheda a pagamento dice "Sponsorizzato" sopra il nome, anche sul telefono (${spons.male} su ${spons.prem} no)`);
  } else {
    console.log('  nota nessuna scheda a pagamento in pagina: la dichiarazione non si prova');
  }
  r.ok(spons.bugie === 0, `nessuna scheda gratuita porta la parola "Sponsorizzato" (${spons.bugie})`);

  // Il Consigliato DAOP e' il cuore DISEGNATO: un carattere ♥ o ★ su Android
  // diventa un'emoji, e la stella voleva dire "a pagamento". Nessuna stella
  // resta nell'elenco.
  r.ok(await page.evaluate(() =>
    [...document.querySelectorAll('.lg-tag.is-daop')].every((t) => t.querySelector('svg'))
      && !/[★♥]/.test(document.querySelector('.lg-wrap').textContent)),
    'Consigliato DAOP col cuore disegnato, e nessuna stella o cuore come carattere');

  // ── il riquadro Sponsorizzati segue la ricerca ────────────────────────
  // Come su Ginetto: chi sceglie una provincia non vede in cima un posto di
  // un'altra che ha pagato. Nessun numero di schede e' scritto qui - sarebbe
  // rosso il giorno che entra il quinto cliente, cioe' quando il sito fa la
  // cosa giusta. Si controllano rapporti: quante stanno nei posti, di che
  // provincia sono, e che il riquadro vuoto sparisca col suo titolo.
  if (await page.locator('#lg-vetrina').count()) {
    const riposo = await page.evaluate(() => {
      const b = document.getElementById('lg-vetrina');
      const vis = [...b.querySelectorAll('.lg-row')].filter((d) => !d.hidden);
      return {
        vis: vis.length, posti: +b.dataset.posti,
        pagate: vis.every((d) => d.classList.contains('is-prem')),
        testa: (b.querySelector(':scope > p') || {}).textContent || '',
      };
    });
    r.ok(riposo.vis > 0 && riposo.vis <= riposo.posti,
      `a riposo il riquadro mostra ${riposo.vis} schede, al massimo ${riposo.posti}`);
    r.ok(riposo.pagate, 'nel riquadro stanno solo schede a pagamento');
    r.ok(/sponsorizzat/i.test(riposo.testa), 'il riquadro si intitola "Sponsorizzati"');

    const province = await page.$$eval('#lg-toolbar [data-campo="prov"] option',
      (o) => o.map((x) => x.value).filter((v) => v !== 'all'));
    let segue = true;
    let conta = true;
    for (const p of province) {
      await page.selectOption('#lg-toolbar [data-campo="prov"]', p);
      await page.waitForTimeout(200);
      const s = await page.evaluate((a) => {
        const b = document.getElementById('lg-vetrina');
        const vis = [...b.querySelectorAll('.lg-row')].filter((d) => !d.hidden);
        const elenco = document.querySelectorAll(`${a.riga}:not([hidden])`).length;
        const n = parseInt(((document.getElementById('lg-count').textContent || '')
          .match(/\d+/) || ['-1'])[0], 10);
        return {
          provincia: vis.every((d) => d.dataset.prov === a.p),
          vuotoNascosto: vis.length > 0 || b.hidden,
          posti: vis.length <= +b.dataset.posti,
          conta: n === elenco,
        };
      }, { p, riga: RIGA });
      if (!s.provincia || !s.vuotoNascosto || !s.posti) segue = false;
      if (!s.conta) conta = false;
    }
    // Su una pagina di provincia la tendina non c'e' (una provincia sola):
    // il riquadro e' gia' quello della provincia, e il ciclo non gira.
    if (province.length) {
      await page.selectOption('#lg-toolbar [data-campo="prov"]', 'all');
      await page.waitForTimeout(200);
    }
    r.ok(segue,
      'il riquadro segue la provincia scelta, sta nei suoi posti, e senza schede di quella provincia sparisce col titolo');
    r.ok(conta, 'il conteggio "N luoghi" non conta due volte le schede del riquadro');
  } else if (spons.prem) {
    // Non e' un errore per forza: "In evidenza = no" su tutte toglie il riquadro
    // apposta, e il generatore lo stampa nel log.
    console.log('  nota ci sono schede a pagamento ma il riquadro Sponsorizzati non c\'e\'');
  }

  // ── l'apertura di una scheda arriva in GA4 ────────────────────────────
  // Il denominatore che mancava: senza, a un cliente si puo' dire "47 hanno
  // chiesto le indicazioni" ma non su quante aperture. Il consenso si accende
  // DOPO il caricamento, come in tests/corsi.js: cookie-consent.js parte
  // mettendo il flag a false.
  await page.evaluate(() => {
    window.__ga = [];
    window.daopConsensoAnalytics = true;
    window.gtag = function () { window.__ga.push([].slice.call(arguments)); };
  });
  const rigaElenco = page.locator(RIGA).first();
  const idElenco = await rigaElenco.getAttribute('id');
  await rigaElenco.locator('summary').click();
  await page.waitForTimeout(150);
  await rigaElenco.locator('summary').click();
  await page.waitForTimeout(150);
  const aperte = await page.evaluate(
    () => window.__ga.filter((e) => e[1] === 'apri_luogo').map((e) => e[2]));
  r.ok(aperte.length === 1, `apri_luogo: ${aperte.length} evento/i su un'apertura e una chiusura`);
  r.ok(!!aperte[0] && aperte[0].organizer_id === idElenco && aperte[0].posizione === 'elenco'
    && !!aperte[0].organizer_name,
  `apri_luogo porta l'id della riga, il nome e la posizione (${JSON.stringify(aperte[0] || {})})`);
  const inRiquadro = page.locator('#lg-vetrina .lg-row:not([hidden])').first();
  if (await inRiquadro.count()) {
    const idV = await inRiquadro.getAttribute('id');
    await inRiquadro.locator('summary').click();
    await page.waitForTimeout(150);
    const dalRiquadro = await page.evaluate(
      () => window.__ga.filter((e) => e[1] === 'apri_luogo').map((e) => e[2]).slice(1));
    // La copia nel riquadro ha "-ev" in coda all'id: nei report deve essere lo
    // stesso posto dell'elenco, se no un cliente avrebbe due righe.
    r.ok(dalRiquadro.length === 1 && dalRiquadro[0].organizer_id === idV.replace(/-ev$/, '')
      && dalRiquadro[0].posizione === 'sponsorizzati',
    `dal riquadro: stesso id del posto e posizione "sponsorizzati" (${JSON.stringify(dalRiquadro[0] || {})})`);
  }

  // La banda di Supabase. Nell'INTESTAZIONE non ci vanno immagini: al posto
  // della miniatura c'e' l'emoji del foglio. La foto sta nel corpo, cioe'
  // dentro un <details> chiuso, che il browser non disegna: con loading="lazy"
  // non parte nessuna richiesta finche' non si apre la riga.
  r.ok(await page.evaluate(() =>
    [...document.querySelectorAll('.lg-row > summary img')].length === 0),
    'nessuna immagine nelle intestazioni: sarebbero centinaia di richieste');
  r.ok(await page.evaluate(() =>
    [...document.querySelectorAll('.lg-row img')].every((i) => i.loading === 'lazy')),
    'ogni foto e\' lazy');
  await ctx.close();

  // ── "Vicino a me" ─────────────────────────────────────────────────────
  // Lo stesso modulo dell'agenda (/assets/js/daop-vicino.js), arrivato qui il
  // 24/09/2026. Si prova dal ripiego "parti da un comune", che non chiede
  // permessi, con una spia sulla Geolocation API: la posizione non si chiede
  // mai da sola. Nessun conteggio scritto nella prova: solo rapporti fra quello
  // che il controllo promette e quello che l'elenco mostra.
  r.titolo(`${LISTA} — vicino a me`);
  ({ ctx, page } = await apri(browser, LISTA, 412, () => {
    window.__geo = 0;
    if (navigator.geolocation) {
      navigator.geolocation.getCurrentPosition = function () { window.__geo++; };
    }
  }));
  r.ok(await page.evaluate(() => window.__geo) === 0,
    'la posizione NON si chiede al caricamento (serve un tocco)');

  // Le coordinate si compilano a mano nel foglio: una soglia e non il 100%,
  // per la ragione scritta in tests/agenda.js (la run rossa del 26/08/2026).
  // La regressione vera - geo_attrs() che smette di stampare - fa crollare la
  // copertura, non la fa scendere di una riga.
  const tutteL = await page.locator(RIGA).count();
  const conXY = await page.locator(`${RIGA}[data-lat][data-lon][data-citta]`).count();
  r.ok(tutteL > 0 && conXY >= Math.ceil(tutteL * 0.95),
    `le righe portano coordinate e comune: ${conXY}/${tutteL}`);
  r.ok(await page.locator('#ev-geo').isVisible(), 'il controllo compare quando il JS c\'e\'');

  // Il controllo sta FUORI dalla barra appiccicosa: dentro la farebbe crescere
  // per tutto lo scorrimento.
  r.ok(await page.locator('#lg-toolbar #ev-geo').count() === 0,
    'il controllo non sta dentro la barra appiccicosa');

  const ordineL = await page.evaluate((sel) =>
    Array.from(document.querySelectorAll(sel)).map((x) => x.id), RIGA);
  r.ok(await page.locator('#ev-geo-list option').count() === 0,
    'l\'elenco dei comuni non si costruisce al caricamento');
  await page.locator('#ev-geo-alt').click();
  await page.waitForTimeout(200);
  const comuneL = await page.locator('#ev-geo-list option').first().getAttribute('value');
  r.ok(!!comuneL, 'l\'elenco dei comuni si costruisce alla prima apertura');
  await page.fill('#ev-geo-q', comuneL);
  await page.waitForTimeout(350);

  const chipL = page.locator('#ev-geo-chips button[aria-pressed="true"]');
  r.ok(await chipL.count() === 1, `un gradino attivo, centro ${comuneL}`);
  const raggioL = parseInt(await chipL.textContent(), 10);
  // Il numero sul gradino e' una promessa: deve essere quello che l'elenco
  // mostra, non il totale a quella distanza.
  const promessi = async () => parseInt(
    (await chipL.textContent()).match(/\((\d+)\)/)[1], 10);
  let mostrati = await visibili(page);
  r.ok(mostrati > 0 && mostrati === await promessi(),
    `il gradino ${raggioL} km promette ${await promessi()} luoghi e l'elenco ne mostra ${mostrati}`);

  const oltre = await page.evaluate(([sel, rag]) => {
    const fuori = [];
    document.querySelectorAll(`${sel}:not([hidden])`).forEach((x) => {
      const t = x.querySelector('.ev-km');
      if (!t) return fuori.push(x.id + ' senza distanza');
      const m = t.textContent.match(/a (\d+) km/);
      if (m && Number(m[1]) > rag) fuori.push(x.id + ' a ' + m[1] + ' km');
    });
    return fuori;
  }, ['.lg-row[data-cat]', raggioL]);
  r.ok(oltre.length === 0,
    `ogni riga mostrata, copie sponsorizzate comprese, dice la distanza e sta nel raggio (${oltre.slice(0, 3).join(', ') || 'ok'})`);

  // Con un punto scelto l'elenco va dal piu' vicino: i comuni per il loro
  // luogo visibile piu' vicino, e dentro ogni comune i luoghi per distanza. Si
  // legge la distanza dal testo della riga ("a 12 km"), cioe' da quello che
  // vede chi legge: un ordine giusto nel codice e sbagliato in pagina sarebbe
  // rosso lo stesso. Il testo e' arrotondato al km, quindi si confronta coi km
  // interi e un pareggio non e' un errore.
  const ordinePerDistanza = () => page.evaluate(() => {
    const km = (r) => {
      const t = r.querySelector('.ev-km');
      const m = t && t.textContent.match(/a (\d+) km|meno di 1 km/);
      return !m ? Infinity : (m[1] ? Number(m[1]) : 0);
    };
    const errori = [];
    let prima = -1;
    document.querySelectorAll('.lg-grp:not([hidden])').forEach((g) => {
      const rr = Array.from(g.querySelectorAll(':scope > .lg-row[data-cat]:not([hidden])'));
      const ds = rr.map(km);
      const min = Math.min(...ds);
      if (min < prima) errori.push(`${g.querySelector('h2').textContent} (${min} km) dopo un comune a ${prima} km`);
      prima = min;
      for (let i = 1; i < ds.length; i++) {
        if (ds[i] < ds[i - 1]) errori.push(`${g.querySelector('h2').textContent}: ${ds[i]} km dopo ${ds[i - 1]} km`);
      }
    });
    return errori;
  });
  const disordine = await ordinePerDistanza();
  r.ok(disordine.length === 0,
    `con un punto scelto l'elenco va dal piu' vicino, comuni e luoghi (${disordine.slice(0, 2).join('; ') || 'ok'})`);
  // Cambiando punto l'ordine si rifa' da capo. E' il caso che la prima
  // versione sbagliava: leggeva la visibilita' dei gruppi del giro prima, e
  // passando da un comune all'altro restava ordinato il vecchio.
  const altroComune = await page.locator('#ev-geo-list option').last().getAttribute('value');
  await page.fill('#ev-geo-q', altroComune);
  await page.waitForTimeout(350);
  const disordine2 = await ordinePerDistanza();
  r.ok(disordine2.length === 0,
    `cambiando punto (${altroComune}) l'ordine si rifa' (${disordine2.slice(0, 2).join('; ') || 'ok'})`);
  await page.fill('#ev-geo-q', comuneL);
  await page.waitForTimeout(350);
  // Il riquadro Sponsorizzati sta dov'e': l'ordine per distanza non lo scavalca
  // e non gli da' niente. Si controlla che resti prima di tutti i gruppi.
  r.ok(await page.evaluate(() => {
    const v = document.getElementById('lg-vetrina');
    const g = document.querySelector('.lg-grp');
    return !v || !g || !!(v.compareDocumentPosition(g) & Node.DOCUMENT_POSITION_FOLLOWING);
  }), 'il riquadro Sponsorizzati resta sopra l\'elenco');
  r.ok((await page.locator('#come-ordiniamo').textContent()).includes('più vicino'),
    'come-ordiniamo dichiara l\'ordine per distanza');

  r.ok(await page.evaluate(() => Array.from(document.querySelectorAll('.lg-grp'))
    .every((g) => g.hidden === !g.querySelector('.lg-row[data-cat]:not([hidden])'))),
  'un comune fuori raggio si porta via la sua intestazione');

  // Con un tipo scelto il gradino conta dentro il filtro, non sul totale.
  const tipo = await page.locator('select[data-campo="cat"] option').nth(1).getAttribute('value');
  await page.selectOption('select[data-campo="cat"]', tipo);
  await page.waitForTimeout(300);
  mostrati = await visibili(page);
  r.ok(mostrati === await promessi(),
    `con un tipo scelto il gradino conta dentro il filtro (${await promessi()} promessi, ${mostrati} mostrati)`);
  if (mostrati === 0) {
    const hint = await page.locator('#ev-geo-hint').textContent();
    r.ok(hint === '' || /Entro \d+ km/.test(hint), `a zero risultati dice dove guardare: "${hint}"`);
  }

  await page.fill('#ev-geo-q', 'Zzzznonesiste');
  await page.waitForTimeout(300);
  r.ok((await page.locator('#ev-geo-note').textContent()).includes('Nessun luogo'),
    'un comune senza luoghi lo dice con la parola giusta');

  // "Azzera i filtri" promette l'elenco intero: deve togliere anche il raggio.
  await page.fill('#ev-geo-q', comuneL);
  await page.waitForTimeout(300);
  await page.locator('#lg-reset').click();
  await page.waitForTimeout(300);
  r.ok(await visibili(page) === tutteL && await page.locator('.ev-km').count() === 0,
    '"Azzera i filtri" toglie anche il raggio e le distanze');
  const ordineDopo = await page.evaluate((sel) =>
    Array.from(document.querySelectorAll(sel)).map((x) => x.id), RIGA);
  r.ok(ordineDopo.join('|') === ordineL.join('|'),
    'tolto il punto, l\'elenco torna nell\'ordine alfabetico del generatore');

  // Un link diretto a un posto fuori raggio lo apre, invece di scorrere nel
  // vuoto sotto un filtro che chi arriva non ha scelto.
  await page.locator('#ev-geo-alt').click();
  await page.fill('#ev-geo-q', comuneL);
  await page.waitForTimeout(300);
  const lontano = await page.evaluate((sel) => {
    const x = document.querySelector(`${sel}[hidden]`);
    return x ? x.id : null;
  }, RIGA);
  if (lontano) {
    await page.evaluate((id) => { location.hash = id; }, lontano);
    await page.waitForTimeout(400);
    r.ok(await page.evaluate((id) => {
      const x = document.getElementById(id);
      return !x.hidden && x.open;
    }, lontano), `un link diretto a un luogo fuori raggio lo apre (${lontano})`);
  }
  r.ok(await page.evaluate(() => window.__geo) === 0,
    'in tutto questo la posizione non e\' mai stata chiesta');
  await ctx.close();

  // ── La mappa ──────────────────────────────────────────────────────────
  // Una VISTA dell'elenco (/assets/js/daop-mappa.js). Le mappe di sfondo di
  // OpenFreeMap qui non si scaricano: al loro posto uno stile finto, solo lo
  // sfondo, cosi' la prova non dipende dalla rete ma la libreria vera parte
  // lo stesso. Nessun conteggio: il numero di segnaposto si confronta con le
  // righe che l'elenco mostra, qualunque sia.
  r.titolo(`${LISTA} — la mappa`);
  ({ ctx, page } = await apri(browser, LISTA, 412, () => {
    window.__mappa = 0;
    document.addEventListener('daop:mappa', () => { window.__mappa++; });
  }));
  const STILE_FINTO = JSON.stringify({ version: 8, sources: {},
    layers: [{ id: 'sfondo', type: 'background', paint: { 'background-color': '#e8eef0' } }] });
  await page.route('https://tiles.openfreemap.org/**', (x) =>
    x.fulfill({ status: 200, contentType: 'application/json', body: STILE_FINTO }));
  const richMappa = [];
  page.on('request', (q) => { if (/maplibre|openfreemap/i.test(q.url())) richMappa.push(q.url()); });

  // Chi non la apre non paga niente: ne' la libreria ne' le mappe di sfondo.
  await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight / 2));
  await page.waitForTimeout(300);
  await page.evaluate(() => window.scrollTo(0, 0));
  // Si guarda anche la pagina, non solo le richieste: quelle partite durante
  // il caricamento arrivano prima che questa prova cominci ad ascoltare.
  const giaCaricata = await page.evaluate(() =>
    !!window.maplibregl || !!document.querySelector('script[src*="maplibre"],link[href*="maplibre"]'));
  r.ok(richMappa.length === 0 && !giaCaricata,
    `senza toccare «Mappa» non si carica niente (${richMappa.length} richieste,`
    + ` libreria ${giaCaricata ? 'gia\' in pagina' : 'assente'})`);
  r.ok(await page.locator('#lg-vista').isVisible(), 'l\'interruttore Elenco/Mappa compare quando il JS c\'e\'');
  r.ok(await page.locator('#lg-mappa').isHidden(), 'la mappa parte chiusa: l\'elenco resta la vista principale');

  await page.locator('#lg-v-mappa').click();
  await page.waitForFunction(() => {
    const n = document.getElementById('lg-mappa');
    return n.dataset.pronta || /non /.test((n.querySelector('.dm-avviso') || {}).textContent || '');
  }, null, { timeout: 30000 }).catch(() => {});
  // La libreria sta su daop.it: una CDN esterna sarebbe un altro indirizzo IP
  // regalato a terzi, e la cookie policy dice che non ce ne sono.
  const esterne = richMappa.filter((u) => /maplibre/i.test(u) && !u.startsWith('file://'));
  r.ok(richMappa.some((u) => /maplibre-gl\.js/.test(u)) && esterne.length === 0,
    `al tocco si carica la libreria, ospitata sul sito (${esterne.length} da fuori)`);
  r.ok(await page.evaluate(() => window.__mappa) === 1, 'aprire la mappa manda daop:mappa, una volta');

  const righeConXY = () => page.evaluate(() =>
    document.querySelectorAll('.lg-grp > .lg-row[data-cat][data-lat]:not([hidden])').length);
  const punti = () => page.evaluate(() => Number(document.getElementById('lg-mappa').dataset.punti));
  r.ok(await punti() === await righeConXY(),
    `un segnaposto per ogni riga visibile, copie sponsorizzate escluse (${await punti()})`);
  // Il tipo di luogo e non la provincia: dal 12/12/2026 ogni pagina ne ha una.
  const provM = await page.locator('select[data-campo="cat"] option').nth(1).getAttribute('value');
  await page.selectOption('select[data-campo="cat"]', provM);
  await page.waitForTimeout(600);
  r.ok(await punti() === await righeConXY(),
    `la mappa segue i filtri (${provM}: ${await punti()} segnaposto, ${await righeConXY()} righe)`);

  const pronta = await page.evaluate(() => !!document.getElementById('lg-mappa').dataset.pronta);
  if (!pronta) {
    // Senza WebGL MapLibre non parte, e la pagina lo dice. Non e' un difetto
    // del sito: le prove che servono una mappa disegnata si saltano.
    console.log('  nota la mappa non si e\' disegnata (niente WebGL?): '
      + await page.locator('.dm-avviso').textContent());
  } else {
    r.ok(await page.locator('.maplibregl-cooperative-gesture-screen').count() === 1,
      'la mappa si sposta con due dita: un dito continua a scorrere la pagina');
    // Un posto solo in elenco: la mappa lo centra, lo si tocca, e deve aprire
    // la riga vera, col nome sotto la barra appiccicosa e non dietro.
    await page.selectOption('select[data-campo="cat"]', 'all');
    const nomeUnico = await page.evaluate(() => {
      const t = [...document.querySelectorAll('.lg-grp > .lg-row[data-lat] .lg-nome')].map((x) => x.textContent);
      return t.find((n) => t.filter((m) => m === n).length === 1 && n.length > 10);
    });
    await page.fill('#lg-q', nomeUnico);
    await page.waitForTimeout(1200);
    await page.evaluate(() => document.querySelectorAll('[id*=cookie],[class*=cookie]').forEach((x) => x.remove()));
    await page.locator('#lg-mappa').evaluate((n) => n.scrollIntoView({ block: 'end' }));
    await page.waitForTimeout(500);
    const tela = await page.locator('.dm-tela canvas').boundingBox();
    await page.mouse.click(tela.x + tela.width / 2, tela.y + tela.height / 2);
    await page.waitForTimeout(400);
    const nelFumetto = await page.locator('.dm-voce b').allTextContents();
    r.ok(nelFumetto.length === 1 && nelFumetto[0] === nomeUnico,
      `toccando il segnaposto il fumetto dice il suo posto (${nelFumetto.join(', ') || 'niente'})`);
    if (nelFumetto.length) {
      await page.locator('.dm-voce').first().click();
      await page.waitForTimeout(500);
      const esito = await page.evaluate((n) => {
        const riga = [...document.querySelectorAll('.lg-grp > .lg-row')]
          .find((x) => x.querySelector('.lg-nome').textContent === n);
        const tetto = Math.max(document.querySelector('nav').getBoundingClientRect().bottom,
          document.getElementById('lg-toolbar').getBoundingClientRect().bottom);
        return { aperta: riga.open, hash: location.hash === '#' + riga.id,
                 top: Math.round(riga.getBoundingClientRect().top), tetto: Math.round(tetto) };
      }, nomeUnico);
      r.ok(esito.aperta && esito.hash && esito.top >= esito.tetto - 1 && esito.top < 915,
        `dal fumetto si apre la riga, sotto la barra (a ${esito.top}px, tetto ${esito.tetto}px)`);
    }
  }
  await page.locator('#lg-v-elenco').click();
  r.ok(await page.locator('#lg-mappa').isHidden(), '«Elenco» richiude la mappa');
  await page.locator('#lg-v-mappa').click();
  r.ok(await page.evaluate(() => window.__mappa) === 1, 'riaprirla non conta una seconda volta');
  await ctx.close();

  // ── la prova che conta davvero sulla banda ────────────────────────────
  // Il bucket Supabase ha 5 GB al mese e l'08/08/2026 le locandine lo hanno
  // quasi bruciato. Qui si controlla sul browser vero, non sul markup: si
  // scorre TUTTA la pagina e non deve partire nessuna richiesta di foto.
  r.titolo(`${LISTA} — la banda delle foto`);
  ({ ctx, page } = await apri(browser, LISTA, 412));
  const foto = [];
  page.on('request', (req) => {
    if (/supabase\.co|\/assets\/miniature\/luoghi\//.test(req.url())) foto.push(req.url());
  });
  await page.evaluate(async () => {
    for (let y = 0; y < document.body.scrollHeight; y += 800) {
      window.scrollTo(0, y);
      await new Promise((r) => setTimeout(r, 20));
    }
  });
  await page.waitForTimeout(800);
  // I bot non guardano loading="lazy": seguono gli indirizzi scritti nell'HTML,
  // e il 26/12/2026 erano un terzo della banda di Supabase. Quindi l'originale
  // non ci deve essere proprio. Tolleranza: le foto aggiunte oggi, che hanno la
  // miniatura solo dalla notte dopo.
  const conta = await page.evaluate(() => {
    const tutte = [...document.querySelectorAll('.lg-foto')];
    return { tutte: tutte.length, orig: tutte.filter((i) => /supabase\.co/.test(i.src)).length };
  });
  r.ok(conta.orig <= Math.max(5, conta.tutte * 0.1),
    `le foto in pagina sono miniature nostre (${conta.orig} originali su ${conta.tutte})`);
  r.ok(foto.length === 0,
    `scorrendo tutta la pagina non si scarica nessuna foto (${foto.length})`);

  // Si aspetta LA foto di QUELLA riga, non "una richiesta qualsiasi entro
  // 900ms". Con 823 righe su un runner lento quell'attesa fissa non bastava e
  // la prova lampeggiava: verde in locale, rossa in CI. Una prova che lampeggia
  // e' peggio di nessuna prova, perche' insegna a ignorare il rosso.
  const conFoto = await page.evaluate(() => {
    const d = [...document.querySelectorAll('.lg-row')].find((x) => x.querySelector('img'));
    return d ? { id: d.id, src: d.querySelector('img').src } : null;
  });
  if (conFoto) {
    await page.evaluate((id) => {
      const d = document.getElementById(id);
      d.open = true;
      d.scrollIntoView({ block: 'center' });
    }, conFoto.id);
    const fine = Date.now() + 15000;
    while (!foto.includes(conFoto.src) && Date.now() < fine) {
      await page.waitForTimeout(150);
    }
    r.ok(foto.includes(conFoto.src), 'aprendo una riga arriva la sua foto, e solo quella');
  } else {
    r.ok(true, 'nessuna riga con foto in questo catalogo');
  }

  // Il link diretto a un luogo deve aprire la riga, non lasciarla chiusa.
  const id = await page.locator('.lg-row').nth(5).getAttribute('id');
  await page.evaluate((h) => { location.hash = h; }, id);
  await page.waitForTimeout(400);
  r.ok(await page.locator(`#${id}`).evaluate((d) => d.open),
    `l'ancora #${id} apre la riga`);

  // ── il ponte dalle schede evento ──────────────────────────────────────
  // Le schede /eventi/*.html fanno l'82% dei clic, questa pagina ne faceva
  // zero: l'unico link che riceveva veniva dalla nav. Dal 14/08/2026 ogni
  // scheda manda ai luoghi del suo comune, e sono due cose che si rompono in
  // silenzio - il link sparisce, oppure punta a un'ancora che non c'e' e
  // scarica in cima a una pagina da 800 righe. Nessuna delle due fa rumore.
  r.titolo('luoghi.html — i link in arrivo dalle schede evento');
  const ancore = new Set(LISTE.flatMap((f) =>
    [...leggi(f).matchAll(/<h2 id="(c-[^"]+)"/g)].map((m) => `${f}#${m[1]}`)));
  const vecchi = [];
  const schede = ['eventi', 'eventi/comune'].flatMap((d) =>
    fs.readdirSync(path.join(RADICE, d))
      .filter((f) => f.endsWith('.html'))
      .map((f) => path.join(d, f)));
  const bersagli = new Map();
  let conLink = 0;
  for (const f of schede) {
    const html = fs.readFileSync(path.join(RADICE, f), 'utf8');
    let trovato = false;
    for (const m of html.matchAll(/href="\/(luoghi-provincia-[a-z-]+\.html#c-[a-z0-9-]+)"/g)) {
      trovato = true;
      if (!bersagli.has(m[1])) bersagli.set(m[1], f);
    }
    if (/href="\/luoghi\.html#/.test(html)) vecchi.push(f);
    if (trovato) conLink++;
  }
  r.ok(bersagli.size > 0,
    `il ponte esiste: ${bersagli.size} comuni linkati da ${conLink}/${schede.length} pagine`);
  const rotti = [...bersagli].filter(([a]) => !ancore.has(a));
  r.ok(rotti.length === 0, rotti.length
    ? `ancore inesistenti: ${rotti.slice(0, 3).map(([a, f]) => `#${a} (${f})`).join(', ')}`
    : 'ogni ancora linkata esiste davvero nella sua pagina di provincia');
  r.ok(vecchi.length === 0, vecchi.length
    ? `schede che linkano ancora /luoghi.html#…: ${vecchi.slice(0, 3).join(', ')}`
    : 'nessuna scheda passa dal rimando di /luoghi.html');

  // ── un'ancora che c'e' ma non porta ───────────────────────────────────
  // L'esistenza non basta, ed e' il difetto trovato l'11/09/2026 sul link
  // "come funziona" della vetrina: l'ancora c'era, e si atterrava 217-685px
  // OLTRE la sezione. Due cause che si sommano, e nessuna delle due si vede
  // leggendo l'HTML - lo `scroll-behavior:smooth` che il guscio copia da
  // eventi.html non ce la fa su una pagina alta 90.000px le cui righe si
  // disegnano mentre l'animazione le attraversa, e sopra c'e' un tetto
  // appiccicoso (nav + barra dei filtri) sotto cui l'ancora finisce comunque.
  //
  // La prova quindi MISURA il reso, come quella della barra alta 915px, e non
  // legge il CSS. E il tetto non e' scritto qui dentro: si misura anche lui
  // (nav e barra sono alte diversamente a 412 e a 1280px, e cambiano al primo
  // ritocco della barra), se no la prova diventa rossa quando il sito e' giusto.
  const atterra = async (p, quale, vai) => {
    await vai(p);
    await p.waitForTimeout(1200);
    return p.evaluate((sel) => {
      const t = document.querySelector(sel);
      if (!t) return { manca: true };
      const b = t.getBoundingClientRect();
      const nav = document.querySelector('nav');
      const bar = document.getElementById('lg-toolbar');
      const tetto = Math.max(nav ? nav.getBoundingClientRect().bottom : 0,
                             bar ? bar.getBoundingClientRect().bottom : 0);
      const sopra = document.elementFromPoint(Math.round(b.left + 4),
                                              Math.round(b.top + b.height / 2));
      return { top: Math.round(b.top), tetto: Math.round(tetto),
               vh: window.innerHeight,
               suo: !!(sopra && t.contains(sopra)) };
    }, quale);
  };

  for (const larghezza of [412, 1280]) {
    const a = larghezza === 412 ? { ctx, page } : await apri(browser, LISTA, larghezza);

    // 1. il link "spazi a pagamento, come funziona". Lo stampano DUE posti, e
    //    tutti e due esistono solo finche' qualcuno paga: la testa del riquadro
    //    Sponsorizzati e il corpo di ogni scheda a pagamento. Il 17/09/2026
    //    l'ultimo `Premium_al` era scaduto (quattro schede, tutte al
    //    01/09/2026), il riquadro era sparito com'e' giusto - e qui si moriva
    //    su un querySelector nullo, cioe' la prova era ROSSA proprio nello
    //    stato in cui il sito fa la cosa per cui `Premium_al` e' nata. E non si
    //    portava dietro solo se stessa: il crash saltava il controllo 2 - il
    //    ponte delle ~450 schede evento, che e' quello che conta - e le sei
    //    suite dopo questa, perche' run.js non incapsula le suite.
    //
    //    Quello che si difende e' l'ATTERRAGGIO, non il clic. Senza un link in
    //    pagina si salta col solo hash, che e' esattamente la strada del
    //    controllo 2 e la stessa su cui lo `scroll-behavior:smooth` del guscio
    //    sbagliava: l'invariante e' identica, e del clic resta una nota. Non e'
    //    un rosso - zero schede a pagamento e' uno stato legittimo (nessuna
    //    posizione venduta da dichiarare) e la sezione resta in pagina
    //    comunque, che e' quello che l'art. 22 comma 4-bis chiede.
    const viaLink = await a.page.evaluate(() =>
      [...document.querySelectorAll('a[href="#come-ordiniamo"]')].some((x) => x.offsetParent));
    const v = await atterra(a.page, '#come-ordiniamo h2', (p) => p.evaluate(() => {
      window.scrollTo(0, 0);
      // Resi, non presenti: il link della scheda a pagamento vive dentro un
      // <details> chiuso, quindi non e' cliccabile - e uno non cliccabile non
      // proverebbe niente. La testa del riquadro viene prima perche' e' quella
      // che ha trovato il difetto dell'11/09.
      const resi = [...document.querySelectorAll('a[href="#come-ordiniamo"]')]
        .filter((x) => x.offsetParent);
      const l = resi.find((x) => x.closest('#lg-vetrina')) || resi[0];
      if (l) { l.click(); return; }
      location.hash = '';
      location.hash = 'come-ordiniamo';
    }));
    r.ok(!v.manca && v.top >= v.tetto && v.top < v.vh && v.suo, v.manca
      ? `${larghezza}px: la sezione #come-ordiniamo non c'e'`
      : `${larghezza}px: #come-ordiniamo si raggiunge ${viaLink ? 'dal suo link' : 'col suo hash'}`
        + ` e arriva a ${v.top}px sotto un tetto di ${v.tetto}px`);
    if (!viaLink) {
      console.log(`  nota ${larghezza}px: nessun link a #come-ordiniamo in pagina`
        + ' (niente schede a pagamento), quindi si prova l\'atterraggio e non il clic');
    }

    // 2. il verso che arriva da fuori: /luoghi.html#c-<prov>-<comune>, cioe'
    //    il ponte delle ~450 schede evento. Qui non c'e' nessun clic: e' il
    //    browser che salta al caricamento, ed e' l'altra meta' dello stesso
    //    difetto - l'intestazione del comune arrivava sotto la nav.
    const primo = ([...bersagli.keys()].find((k) => k.startsWith(LISTA + '#')) || '#').split('#')[1];
    const c = await atterra(a.page, `#${primo}`, (p) => p.evaluate((h) => {
      window.scrollTo(0, 0);
      location.hash = '';
      location.hash = h;
    }, primo));
    r.ok(!c.manca && c.top >= c.tetto && c.top < c.vh && c.suo, c.manca
      ? `${larghezza}px: #${primo} non esiste`
      : `${larghezza}px: #${primo} arriva scoperto, a ${c.top}px sotto un tetto di ${c.tetto}px`);

    if (larghezza !== 412) await a.ctx.close();
  }

  // -- la riga "Sponsorizzato" in coda alle schede evento ---------------
  // Porta a una riga di QUESTA pagina, quindi si controlla come il ponte qui
  // sopra: l'ancora deve esistere, e la parola deve venire prima del nome.
  // Che la riga porti a una scheda ancora pagata NON e' una prova ma una nota:
  // l'indice arriva con un giro di ritardo, quindi il giorno dopo una scadenza
  // la scheda evento puo' ancora nominare chi ha appena smesso di pagare.
  // Le righe si leggono dai file: quelle della vetrina hanno l'id con -ev e
  // non entrano.
  const righeElenco = new Set(LISTE.flatMap((f) =>
    [...leggi(f).matchAll(/<details class="lg-row[^"]*" id="(lg-[^"]+)"/g)]
      .map((m) => `${f}#${m[1]}`).filter((x) => !x.endsWith('-ev'))));
  const pagate = new Set(LISTE.flatMap((f) =>
    [...leggi(f).matchAll(/<details class="lg-row[^"]* is-prem[^"]*" id="(lg-[^"]+)"/g)]
      .map((m) => m[1]).filter((x) => !x.endsWith('-ev'))));
  const sRotte = [];
  const sMute = [];
  const sDoppie = [];
  const sNonPagate = [];
  let fileSpons = null;
  for (const f of schede) {
    const html = fs.readFileSync(path.join(RADICE, f), 'utf8');
    const blocchi = [...html.matchAll(/<p class="ev-spons">([\s\S]*?)<\/p>/g)];
    if (!blocchi.length) continue;
    fileSpons = fileSpons || f;
    if (blocchi.length > 1) sDoppie.push(f);
    for (const [, dentro] of blocchi) {
      if (!/^<span class="ev-spons-l">Sponsorizzato<\/span> <a /.test(dentro)) sMute.push(f);
      const m = dentro.match(/href="\/(luoghi-provincia-[a-z-]+\.html)#(lg-[a-z0-9-]+)"/);
      if (!m || !righeElenco.has(`${m[1]}#${m[2]}`)) sRotte.push(`${f} -> ${m ? m[1] + '#' + m[2] : '?'}`);
      else if (!pagate.has(m[2])) sNonPagate.push(m[2]);
    }
  }
  if (fileSpons) {
    r.ok(sRotte.length === 0, sRotte.length
      ? `righe "Sponsorizzato" verso ancore inesistenti: ${sRotte.slice(0, 3).join(', ')}`
      : 'ogni riga "Sponsorizzato" porta a una riga che esiste nella sua provincia');
    r.ok(sMute.length === 0, sMute.length
      ? `la parola "Sponsorizzato" non viene prima del nome: ${sMute.slice(0, 3).join(', ')}`
      : 'la parola "Sponsorizzato" viene prima del nome, su ogni scheda');
    r.ok(sDoppie.length === 0, sDoppie.length
      ? `schede con piu' righe sponsorizzate: ${sDoppie.slice(0, 3).join(', ')}`
      : 'una riga sponsorizzata per scheda, al massimo');
    if (sNonPagate.length) {
      console.log(`  nota ${sNonPagate.length} righe nominano un posto che oggi non paga (giro di ritardo dell'indice): ${[...new Set(sNonPagate)].slice(0, 3).join(', ')}`);
    }
    // Il clic si conta: e' uno spazio venduto, e a chi lo compra si deve poter
    // dire quante volte e' stato toccato.
    const spia = () => { window.addEventListener('click', (e) => e.preventDefault(), true); };
    const s = await apri(browser, fileSpons, 412, spia);
    await s.page.evaluate(() => {
      window.__ga = [];
      window.daopConsensoAnalytics = true;
      window.gtag = function () { window.__ga.push([].slice.call(arguments)); };
    });
    await s.page.locator('.ev-spons a').first().click();
    const cs = await s.page.evaluate(
      () => window.__ga.filter((e) => e[1] === 'click_sponsorizzato').map((e) => e[2]));
    r.ok(cs.length === 1 && /^lg-/.test(cs[0].organizer_id || '') && cs[0].posizione === 'scheda_evento',
      cs.length
        ? `click_sponsorizzato porta ${JSON.stringify(cs[0].organizer_id)} da ${JSON.stringify(cs[0].posizione)}`
        : "click_sponsorizzato non e' arrivato: il clic sullo spazio venduto non si misura");
    await s.ctx.close();
  } else if (pagate.size) {
    console.log('  nota ci sono schede a pagamento ma nessuna scheda evento le nomina ancora (l\'indice arriva al giro dopo)');
  }

  // -- Ginetto: c'e', una volta sola, e nel posto giusto ----------------
  // Fino al 04/09/2026 questo blocco difendeva l'invito al canale WhatsApp.
  // Il canale non c'e' piu' e Ginetto e' rimasta l'unica richiesta del sito,
  // quindi quello che si difende adesso e' lui - e sono gli stessi guasti
  // silenziosi di prima, che non rompono niente e percio' non si notano: il
  // blocco sparisce da una famiglia di pagine, oppure ce n'e' due sulla
  // stessa pagina, che e' la stessa richiesta fatta a chi ha gia' detto di no.
  //
  // I tre eventi/box-*.html restano fuori, e non e' una dimenticanza: sono i
  // riquadri da incorporare, che vivono dentro l'iframe del sito di qualcun
  // altro, e usare lo spazio di un altro per portargli via il pubblico e' la
  // stessa ragione per cui quei tre file non chiedono il consenso ai cookie.
  // Fuori restano anche le schede SPOSTATE, per un motivo affine: sono
  // cartelli, non pagine - una correzione sul foglio ha cambiato l'indirizzo e
  // questa e' rimasta solo per rimandare alla nuova con un refresh a zero
  // secondi. Li' la coda in cui il blocco dovrebbe stare non esiste proprio.
  const cartello = (f) => fs.readFileSync(path.join(RADICE, f), 'utf8')
    .includes('http-equiv="refresh"');
  const nostre = schede.filter((f) => !/\bbox-[a-z]{2}\.html$/.test(f) && !cartello(f));

  // Le tre famiglie che finiscono in questo elenco, riconosciute SENZA tenere
  // a mano una lista di file: le pagine comune stanno nella loro cartella;
  // fra quelle in eventi/ la SCHEDA e' quella che porta la firma di chi l'ha
  // verificata, e quello che resta sono le otto landing (oggi, weekend e le
  // sei d'incrocio). Un elenco scritto a mano invecchierebbe alla prima
  // pagina nuova, che e' il difetto gia' pagato piu' volte qui dentro.
  const famiglia = (f, html) => f.split(path.sep).join('/').startsWith('eventi/comune')
    ? 'comune'
    : (html.includes('class="ev-firma"') ? 'scheda' : 'landing');

  let senzaGinetto = [], doppi = [], conCanale = [],
      conclusePosto = [], vivePosto = [], hubPosto = [],
      oraSuViva = [], oraFuoriPosto = [], oraRipetuti = [], oraRotti = [],
      firmaPrima = [], briciole = [];
  let conOra = 0, concluse = 0;
  // Si cerca l'attributo class INTERO e non il solo nome: quei nomi stanno
  // anche nel <style> di ogni pagina (GINETTO_CSS e' incollata dappertutto),
  // quindi un includes sul nome secco direbbe "c'e'" su tutte le pagine.
  for (const f of nostre) {
    const html = fs.readFileSync(path.join(RADICE, f), 'utf8');
    const alto = (html.match(/class="ev-ginetto-alto"/g) || []).length;
    const coda = (html.match(/class="bg-cream ev-ginetto"/g) || []).length;
    const conclusa = html.includes('<strong>Edizione conclusa</strong>');
    if (alto + coda === 0) senzaGinetto.push(f);
    if (alto + coda > 1) doppi.push(f);
    if (/whatsapp\.com\/channel|class="ev-canale/.test(html)) conCanale.push(f);
    const dove = famiglia(f, html);
    // Su una CONCLUSA sta in cima, sotto l'avviso: quella pagina non ha piu'
    // niente da dare, e chi ci arriva da Google ha gia' in testa "e allora
    // cosa faccio?". Su una scheda VIVA no: li' Ginetto e' una richiesta e
    // porterebbe fuori dal sito prima che la pagina abbia dato l'orario della
    // sagra - un servizio si mette davanti, una richiesta no.
    // Dal 25/09/2026 in cima a una conclusa ci va PRIMA quello che c'e' nei
    // prossimi giorni li' vicino (blocco_ora_vicino), e Ginetto scende nella
    // fascia in fondo; se eventi vicini non ce ne sono, Ginetto torna su.
    // Quindi su una conclusa in cima c'e' sempre UNA delle due cose.
    const ora = html.includes('class="ev-vicini ev-ora"');
    if (dove === 'scheda' && conclusa) {
      concluse++;
      if (ora) conOra++;
      if (!alto && !ora) conclusePosto.push(f);
      if (ora && (alto || !coda)) conclusePosto.push(f + ' (Ginetto non e\' sceso in fondo)');
      if (ora) {
        // Subito sotto l'avviso, prima dei fatti della scheda: e' tutto il punto.
        const iAvv = html.indexOf('<strong>Edizione conclusa</strong>');
        const iOra = html.indexOf('class="ev-vicini ev-ora"');
        const iFatti = html.indexOf('<ul class="ev-facts"');
        if (!(iAvv < iOra && (iFatti < 0 || iOra < iFatti))) oraFuoriPosto.push(f);
        // Gli eventi mostrati in cima non si ripetono nella lista in fondo.
        const blocco = html.slice(iOra, html.indexOf('</section>', iOra));
        const suoi = [...blocco.matchAll(/<li><a href="([^"]+)"/g)].map((m) => m[1]);
        const giu = html.indexOf('data-cta="vicini"');
        const fondo = giu < 0 ? '' : html.slice(giu, html.indexOf('</section>', giu));
        if (suoi.some((h) => fondo.includes(`<li><a href="${h}"`))) oraRipetuti.push(f);
        // Il verso pericoloso: un link in cima verso una scheda che non c'e'.
        for (const h of suoi) {
          if (h.startsWith('/eventi/') && !fs.existsSync(path.join(RADICE, h.slice(1)))) {
            oraRotti.push(`${f} -> ${h}`);
          }
        }
      }
    }
    if (dove === 'scheda' && !conclusa && ora) oraSuViva.push(f);
    // Dal 25/09/2026 gli eventi vicini vengono subito dopo i bottoni, PRIMA
    // del riquadro "Scheda verificata": messo in mezzo, diceva "la pagina e'
    // finita" proprio dove doveva cominciare la lista.
    // Le briciole passano dal comune, o dalla provincia (25/09/2026). Si
    // difende il verso pericoloso - il gradino porta a una pagina che esiste -
    // e che i dati strutturati dicano la stessa strada che si vede.
    if (dove === 'scheda' && !cartello(f)) {
      const m = html.match(/Eventi<\/a> › <a href="(\/[^"]+)">([^<]+)<\/a> › <span>/);
      if (!m) briciole.push(`${f} (manca il gradino del comune)`);
      else {
        if (!fs.existsSync(path.join(RADICE, m[1].slice(1)))) briciole.push(`${f} -> ${m[1]}`);
        if (!html.includes(`"item": "https://www.daop.it${m[1]}"`)
            && !html.includes(`"item":"https://www.daop.it${m[1]}"`)) {
          briciole.push(`${f} (BreadcrumbList senza ${m[1]})`);
        }
      }
    }
    if (dove === 'scheda') {
      const iVic = html.indexOf('data-cta="vicini"');
      const iFirma = html.indexOf('class="ev-firma"');
      if (iVic > 0 && iFirma > 0 && iFirma < iVic) firmaPrima.push(f);
    }
    if (dove === 'scheda' && !conclusa && alto) vivePosto.push(f);
    // Sulle pagine comune e sulle landing Ginetto ha preso il posto che era
    // dell'invito al canale (04/09/2026): dentro l'articolo, subito dopo
    // l'elenco, invece che in fondo sotto altri tre blocchi di coda.
    if (dove !== 'scheda' && !alto) hubPosto.push(f);
  }
  r.ok(senzaGinetto.length === 0, senzaGinetto.length
    ? `Ginetto manca su ${senzaGinetto.length} pagine (es. ${senzaGinetto[0]})`
    : `Ginetto c'e' su tutte le nostre pagine: ${nostre.length}/${nostre.length}`);
  r.ok(doppi.length === 0, doppi.length
    ? `Ginetto due volte sulla stessa pagina: ${doppi.length} (es. ${doppi[0]})`
    : 'mai due volte Ginetto sulla stessa pagina');
  r.ok(conCanale.length === 0, conCanale.length
    ? `invito al canale WhatsApp ancora su ${conCanale.length} pagine (es. ${conCanale[0]})`
    : "nessuna traccia dell'invito al canale WhatsApp");
  r.ok(conclusePosto.length === 0, conclusePosto.length
    ? `edizioni concluse senza niente in cima: ${conclusePosto.length} (es. ${conclusePosto[0]})`
    : `su ogni conclusa in cima ci sono gli eventi vicini o Ginetto (eventi vicini: ${conOra}/${concluse})`);
  r.ok(oraFuoriPosto.length === 0, oraFuoriPosto.length
    ? `eventi vicini non sotto l'avviso: ${oraFuoriPosto.length} (es. ${oraFuoriPosto[0]})`
    : "gli eventi vicini stanno subito sotto l'avviso, prima dei fatti");
  r.ok(oraRipetuti.length === 0, oraRipetuti.length
    ? `eventi vicini ripetuti nella lista in fondo: ${oraRipetuti.length} (es. ${oraRipetuti[0]})`
    : 'gli eventi in cima non si ripetono in fondo');
  r.ok(oraRotti.length === 0, oraRotti.length
    ? `eventi vicini che portano a una scheda inesistente: ${oraRotti.length} (es. ${oraRotti[0]})`
    : 'ogni evento vicino in cima porta a una pagina che esiste');
  r.ok(briciole.length === 0, briciole.length
    ? `briciole delle schede sbagliate: ${briciole.length} (es. ${briciole[0]})`
    : 'le briciole passano da una pagina comune o provinciale che esiste, anche nei dati strutturati');
  r.ok(firmaPrima.length === 0, firmaPrima.length
    ? `il riquadro della firma sta ancora prima degli eventi vicini: ${firmaPrima.length} (es. ${firmaPrima[0]})`
    : 'gli eventi vicini vengono prima della firma');
  r.ok(oraSuViva.length === 0, oraSuViva.length
    ? `eventi vicini in cima su ${oraSuViva.length} schede vive (es. ${oraSuViva[0]})`
    : 'sulle schede vive il blocco in cima non c\'e\'');
  r.ok(vivePosto.length === 0, vivePosto.length
    ? `Ginetto in cima su ${vivePosto.length} schede che hanno ancora qualcosa da dare (es. ${vivePosto[0]})`
    : 'sulle schede vive Ginetto resta in fondo');
  // La riga di Ginetto nell'intestazione delle schede (06/11/2026, prova): una sola,
  // sotto quando e dove, su ogni scheda VIVA; mai su una conclusa (li' in cima ci
  // sono gli eventi vicini) ne' su una ritirata. Il riquadro in fondo resta.
  {
    const testaStorte = [];
    for (const f of nostre) {
      const html = fs.readFileSync(path.join(RADICE, f), 'utf8');
      if (famiglia(f, html) !== 'scheda') continue;
      const n = (html.match(/data-cta="ginetto-testa"/g) || []).length;
      const finita = html.includes('<strong>Edizione conclusa</strong>')
        || html.includes('<strong>Scheda ritirata</strong>');
      if (finita ? n !== 0 : n !== 1) testaStorte.push(`${f} (${n})`);
      if (n === 1 && html.indexOf('data-cta="ginetto-testa"') > html.indexOf('class="ev-actions')
          && html.indexOf('class="ev-actions') > 0) testaStorte.push(`${f} (non in cima)`);
    }
    r.ok(testaStorte.length === 0, testaStorte.length
      ? `riga di Ginetto in cima alle schede: ${testaStorte.length} storte (es. ${testaStorte[0]})`
      : 'ogni scheda viva ha una riga di Ginetto sotto il titolo, le concluse no');
  }
  // Dal 12/12/2026 quella riga sono tre bottoni (Ginetto, Instagram, Facebook): i
  // social devono essere quelli della PROVINCIA della scheda, cioe' lo stesso
  // profilo che il credito in fondo nomina. Nessun conteggio di bottoni: una
  // provincia senza Facebook ne ha due, ed e' giusto.
  {
    const socialStorti = [];
    let viste = 0;
    for (const f of nostre) {
      const html = fs.readFileSync(path.join(RADICE, f), 'utf8');
      if (famiglia(f, html) !== 'scheda') continue;
      const m = html.match(/<div class="ev-seg[^"]*" data-cta="ginetto-testa"[\s\S]*?<\/div>/);
      if (!m) continue;
      viste++;
      if (!m[0].includes('class="ev-seg-btn ev-seg-gin"')) socialStorti.push(`${f} (senza Ginetto)`);
      const ig = (m[0].match(/instagram\.com\/([A-Za-z0-9_.]+)/) || [])[1];
      const resto = html.slice(html.indexOf(m[0]) + m[0].length);
      const credito = (resto.match(/instagram\.com\/([A-Za-z0-9_.]+)/) || [])[1];
      if (credito && ig !== credito) socialStorti.push(`${f} (${ig || 'nessuno'} in cima, ${credito} nel credito)`);
    }
    r.ok(viste > 0 && socialStorti.length === 0, socialStorti.length
      ? `bottoni social in cima alle schede: ${socialStorti.length} storti (es. ${socialStorti[0]})`
      : `in cima alle schede vive Ginetto e i social della provincia della scheda (${viste} schede)`);
  }
  r.ok(hubPosto.length === 0, hubPosto.length
    ? `Ginetto ancora in fondo su ${hubPosto.length} pagine comune o landing (es. ${hubPosto[0]})`
    : "su pagine comune e landing Ginetto sta nel posto che era del canale");

  await ctx.close();

  // ── la barra delle azioni in fondo allo schermo ───────────────────────
  // Nata il 28/08/2026 perche' .ev-actions - "Come arrivare" e "Aggiungi al
  // calendario", cioe' le due cose che uno viene a fare - e' interamente in
  // vista solo dopo il 25% dello scroll, e al 25% ci arriva meta' di chi apre
  // la pagina. Il conto per esteso sta nel commento di .ev-barra.
  //
  // Quello che qui si difende non e' che la barra sia bella: sono le tre cose
  // che si rompono in silenzio.
  r.titolo('schede evento — la barra delle azioni sul telefono');
  let conBarra = 0, barraDoppia = [], barraSuConclusa = [], senzaSpazio = [],
      hrefFuori = [], telDiverso = [];
  for (const f of nostre) {
    const html = fs.readFileSync(path.join(RADICE, f), 'utf8');
    const barre = html.match(/<div class="ev-barra" role="group"/g) || [];
    if (!barre.length) continue;
    conBarra++;
    if (barre.length > 1) barraDoppia.push(f);
    if (html.includes('<strong>Edizione conclusa</strong>') ||
        html.includes('<strong>Scheda ritirata</strong>')) barraSuConclusa.push(f);
    if (!html.includes('class="ev-barra-spazio"')) senzaSpazio.push(f);
    const dentro = html.slice(html.indexOf('<div class="ev-barra" role="group"'));
    const corpo = html.slice(0, html.indexOf('<div class="ev-barra" role="group"'));
    for (const m of dentro.matchAll(/href="([^"]+)"/g)) {
      const h = m[1];
      // Il telefono e' l'unico che nel corpo sta dentro la riga "Contatti:".
      if (!corpo.includes('href="' + h + '"')) hrefFuori.push(f + ' -> ' + h.slice(0, 40));
      if (h.startsWith('tel:') && !corpo.includes('href="' + h + '"')) telDiverso.push(f);
    }
  }
  r.ok(conBarra > 0, `la barra c'e': ${conBarra} schede su ${nostre.length}`);
  r.ok(barraDoppia.length === 0, barraDoppia.length
    ? `barra ripetuta in ${barraDoppia.length} pagine (es. ${barraDoppia[0]})`
    : 'mai due barre sulla stessa pagina');
  // La piu' importante: su una scheda conclusa o ritirata "Come arrivare" e
  // "Aggiungi al calendario" mandano in macchina, e scrivono in agenda, verso
  // un appuntamento che non esiste. render_pagina() li toglie gia' dal corpo:
  // se un domani la barra li rimettesse, sarebbe peggio di prima, perche' li
  // rimetterebbe FISSI.
  r.ok(barraSuConclusa.length === 0, barraSuConclusa.length
    ? `barra su ${barraSuConclusa.length} schede concluse o ritirate (es. ${barraSuConclusa[0]})`
    : 'mai una barra su una scheda conclusa o ritirata');
  r.ok(senzaSpazio.length === 0, senzaSpazio.length
    ? `barra senza lo spazio sotto il footer in ${senzaSpazio.length} pagine`
    : `dove c'e' la barra c'e' lo spazio che tiene il footer leggibile`);
  // GA4 ricava il nome dell'evento dall'href (nome_evento() in daop-track.js):
  // finche' la barra usa gli STESSI href del corpo, i due posti mandano lo
  // stesso evento con lo stesso destination_url, senza una riga di codice in
  // piu'. Se un domani divergono - un maps_url costruito a mano, un tel
  // normalizzato in un altro modo - il report si spacca in due secchi senza
  // che niente diventi rosso. Questa e' la prova che lo impedisce.
  r.ok(hrefFuori.length === 0, hrefFuori.length
    ? `la barra usa link che nel corpo non esistono: ${hrefFuori.slice(0, 2).join(', ')}`
    : `ogni link della barra e' lo stesso del corpo (stesso evento GA4, stesso destination_url)`);

  // ── e come si comporta davvero, nel browser ───────────────────────────
  // Il guasto che questa prova ha gia' preso una volta: il <style> del guscio
  // ha una regola di ELEMENTO nav{position:fixed;top:0;left:0;right:0}, e la
  // barra - che allora era un <nav> - si ritrovava top:0 E bottom:0 insieme,
  // cioe' alta 915px, tutto lo schermo. L'HTML era giusto e la pagina era
  // coperta. Solo una misura nel browser lo vede.
  const conBarraFile = nostre.find((f) => fs.readFileSync(path.join(RADICE, f), 'utf8')
    .includes('<div class="ev-barra" role="group"'));
  if (conBarraFile) {
    const mob = await apri(browser, conBarraFile, 412);
    const m = await mob.page.evaluate(() => {
      const b = document.querySelector('.ev-barra');
      const sp = document.querySelector('.ev-barra-spazio');
      const rb = b.getBoundingClientRect();
      return { h: Math.round(rb.height), display: getComputedStyle(b).display,
               giu: Math.round(innerHeight - rb.bottom),
               spazio: Math.round(sp.getBoundingClientRect().height),
               tocco: Math.min(...[...b.querySelectorAll('a')].map((a) => Math.round(a.getBoundingClientRect().height))),
               n: b.querySelectorAll('a').length };
    });
    r.ok(m.display === 'flex', `a 412px la barra si vede (${m.display})`);
    r.ok(m.h > 0 && m.h < 120,
      `la barra e' alta ${m.h}px, non tutto lo schermo (la trappola di nav{top:0})`);
    r.ok(m.giu === 0, `sta attaccata in fondo (${m.giu}px dal bordo)`);
    r.ok(m.spazio >= m.h - 4,
      `lo spazio sotto il footer (${m.spazio}px) copre l'altezza della barra (${m.h}px)`);
    r.ok(m.tocco >= 44, `l'area toccabile e' alta ${m.tocco}px (minimo 44)`);
    r.ok(m.n >= 2, `almeno due azioni nella barra (${m.n})`);
    await mob.ctx.close();

    // Su desktop non deve esserci: li' i bottoni del corpo si vedono senza, e
    // una barra fissa toglierebbe schermo a chi non ne ha bisogno.
    const desk = await apri(browser, conBarraFile, 900);
    const d = await desk.page.evaluate(() => {
      const b = document.querySelector('.ev-barra');
      const sp = document.querySelector('.ev-barra-spazio');
      return { b: getComputedStyle(b).display, sp: getComputedStyle(sp).display };
    });
    r.ok(d.b === 'none' && d.sp === 'none',
      `a 900px la barra e lo spazio spariscono (${d.b}/${d.sp})`);
    await desk.ctx.close();
  }

  // ── Il bottone dice dove porta ──────────────────────────────────────────
  //
  // Fino al 05/09/2026 il bottone diceva "Sito del luogo" anche quando apriva
  // Facebook o Instagram: 31 righe su 388. Non era il link a essere sbagliato -
  // per un posto piccolo la pagina Facebook *e'* la sua presenza in rete - era
  // l'etichetta, che prometteva una cosa e ne consegnava un'altra.
  //
  // L'invariante e' un RAPPORTO, non un conteggio: non "27 Facebook", che
  // sarebbe rosso alla prima riga che il foglio cambia, ma *nessun bottone
  // promette una cosa e ne apre un'altra*. Vale in tutti e due i versi, ed e'
  // il verso B quello che si dimentica: un bottone che dice "Pagina Facebook"
  // e apre il sito del comune e' lo stesso difetto specchiato.
  const SOCIAL = [[/facebook\.com/i, 'Pagina Facebook'],
    [/instagram\.com/i, 'Profilo Instagram'],
    [/youtube\.com/i, 'Canale YouTube']];

  for (const f of LISTE) {
    const html = fs.readFileSync(path.join(RADICE, f), 'utf8');
    const bottoni = [...html.matchAll(
      /<a href="(https?:\/\/[^"]+)"[^>]*>(Sito del luogo|Pagina Facebook|Profilo Instagram|Canale YouTube)<\/a>/g)]
      .map((m) => ({ href: m[1], testo: m[2] }));
    r.ok(bottoni.length > 0, `${f}: ${bottoni.length} bottoni verso il sito di un luogo`);

    const bugiardi = bottoni.filter((b) => {
      const atteso = (SOCIAL.find(([rx]) => rx.test(b.href)) || [null, 'Sito del luogo'])[1];
      return atteso !== b.testo;
    });
    r.ok(bugiardi.length === 0, bugiardi.length
      ? `${f}: ${bugiardi.length} bottoni mentono, es. "${bugiardi[0].testo}" apre ${bugiardi[0].href.slice(0, 46)}`
      : `${f}: ogni bottone dice dove porta (${bottoni.length} controllati)`);

    // Ogni href e' assoluto: la colonna del foglio si scrive spesso come
    // "www.tal-dei-tali.it", e senza schema il browser lo risolve come percorso
    // relativo dentro daop.it. Il regex qui sopra pretende gia' http(s), quindi
    // il controllo vero e' che non ne sia rimasto FUORI nessuno.
    const senzaSchema = [...html.matchAll(
      /<a href="(?!https?:|mailto:|tel:|#|\/)([^"]*)"[^>]*>(?:Sito del luogo|Pagina Facebook|Profilo Instagram|Canale YouTube)<\/a>/g)];
    r.ok(senzaSchema.length === 0, senzaSchema.length
      ? `${f}: ${senzaSchema.length} bottoni senza schema, es. ${senzaSchema[0][1].slice(0, 40)}`
      : `${f}: nessun bottone con un indirizzo senza http`);
  }

  // I dati strutturati dicono la stessa cosa del bottone. `url` e' l'indirizzo
  // canonico della COSA; un profilo social e' `sameAs`. Al 05/09/2026 DUE delle
  // quattro schede a pagamento dichiaravano una pagina Facebook o Instagram
  // come sito ufficiale del luogo - proprio quelle che vendiamo.
  const pagina = LISTE.map(leggi).join('\n');
  const posti = [...pagina.matchAll(
    /<script type="application\/ld\+json">\s*([\s\S]*?)\s*<\/script>/g)]
    .map((m) => { try { return JSON.parse(m[1]); } catch (e) { return null; } })
    .filter((g) => g && g['@type'] === 'Place');
  // Il conteggio qui era `posti.length > 0`, e il crash qui sopra lo teneva
  // nascosto: il Place lo stampa SOLO una scheda a pagamento (un Place per
  // ognuno degli 800 luoghi sarebbe mezzo mega di dati strutturati che non
  // produce nessun rich result), quindi scadute tutte e quattro le `Premium_al`
  // quel minimo era rosso mentre il generatore faceva la cosa giusta. E' la
  // forma di prova invecchiata gia' pagata piu' volte qui dentro - *una prova
  // che pretende un'uniformita' che il sito ha smesso di volere*.
  //
  // L'invariante giusta e' un RAPPORTO fra due insiemi, che non ha una taglia
  // giusta e regge in tutti e due i versi: ogni scheda a pagamento ha il suo
  // Place, e nessuna gratuita ce l'ha. Con zero clienti e' verde; il giorno che
  // il generatore smette di stamparlo per un cliente, o lo stampa per chi non
  // paga, e' rossa.
  const conPlace = new Set(posti
    .map((p) => String(p['@id'] || '').split('#')[1]).filter(Boolean));
  const senzaPlace = [...pagate].filter((id) => !conPlace.has(id));
  const placeGratis = [...conPlace].filter((id) => !pagate.has(id));
  r.ok(senzaPlace.length === 0 && placeGratis.length === 0,
    senzaPlace.length || placeGratis.length
      ? `Place e schede a pagamento non combaciano: ${senzaPlace.length} pagate senza Place`
        + ` (${senzaPlace.slice(0, 3).join(', ')}), ${placeGratis.length} Place di schede che`
        + ` non pagano (${placeGratis.slice(0, 3).join(', ')})`
      : `un Place per ogni scheda a pagamento e per nessun'altra (${posti.length})`);
  // I tre controlli qui sotto sono rapporti anche loro, quindi con zero Place
  // passano a vuoto: si dice, se no si legge tre volte "ok" credendo di aver
  // provato qualcosa.
  if (!pagate.size) {
    console.log('  nota nessuna scheda a pagamento in pagina: i tre controlli sui Place'
      + ' passano a vuoto');
  }

  const social = (u) => SOCIAL.some(([rx]) => rx.test(u || ''));
  const urlSocial = posti.filter((p) => social(p.url));
  r.ok(urlSocial.length === 0, urlSocial.length
    ? `${urlSocial.length} Place dichiarano un social come url ufficiale, es. ${urlSocial[0].name}`
    : 'nessun Place dichiara un profilo social come proprio url');
  const sameAsNonSocial = posti.filter(
    (p) => p.sameAs && [].concat(p.sameAs).some((u) => !social(u)));
  r.ok(sameAsNonSocial.length === 0, sameAsNonSocial.length
    ? `${sameAsNonSocial.length} Place mettono in sameAs un indirizzo che non è un social`
    : 'sameAs contiene solo profili social');
  const relativi = posti.filter(
    (p) => [p.url].concat(p.sameAs || []).filter(Boolean).some((u) => !/^https?:\/\//i.test(u)));
  r.ok(relativi.length === 0, relativi.length
    ? `${relativi.length} Place hanno un indirizzo senza schema, es. ${relativi[0].name}`
    : 'ogni indirizzo nei dati strutturati è assoluto');

  return r;
};
