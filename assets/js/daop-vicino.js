/* DAOP - "Vicino a me": filtro per distanza.
 *
 * Perche' esiste come file esterno: la funzione e' nata dentro eventi.html il
 * 15/08/2026, ma il JS in fondo a quella pagina non passa da _guscio() (che
 * ricopia solo <style>, nav e footer), quindi le pagine generate non lo
 * vedevano. Ricopiarlo in quattordici template sarebbe stato quattordici copie
 * da tenere allineate: e' la stessa ragione per cui daop-track.js e'
 * un file solo.
 *
 * Perche' il filtro esiste: la tendina "provincia" non risponde a "vicino".
 * Misurato da Alessandria, dei 128 eventi in provincia di AL la mediana sta a
 * 25 km e il massimo a 55, e 14 eventi entro 25 km sono in provincia di Asti.
 * La provincia include il lontano ed esclude il vicino.
 *
 * Il modulo non sa come si nasconde una riga: l'agenda usa una classe, le
 * pagine di intenzione l'attributo `hidden`. Espone `entro(voce)` e la pagina
 * lo somma ai propri filtri. E non manda niente a GA4: emette un evento DOM
 * `daop:vicino`, che daop-track.js raccoglie - cosi' gtag resta scritto in un
 * posto solo, come cookie-consent.js e' l'unico posto in cui GA4 si
 * inizializza.
 */
(function () {
  'use strict';

  /* I gradini sono fissi e non uno slider: su un telefono uno slider e'
     impreciso e i risultati saltano comunque a scatti. Ognuno porta il suo
     conteggio, perche' scegliere fra "20 km" e "30 km" senza sapere che sono
     26 e 135 eventi e' scegliere al buio. */
  var STEPS = [10, 20, 30, 50];

  /* Stessa soglia di MIN_FILTRI nel generatore: sotto questo numero di voci si
     scorre prima la lista che a decidere in un controllo. */
  var MIN_VOCI = 12;

  /* Il gradino di partenza e' il primo che ha almeno tanti eventi: da Cuneo
     entro 10 km ce ne sono 4, e una pagina che nasce vuota e' il difetto
     tipico di questi filtri nelle zone rade. */
  var SOGLIA_PARTENZA = 5;

  function distanza(la1, lo1, la2, lo2) {
    var R = 6371, r = Math.PI / 180;
    var dLa = (la2 - la1) * r, dLo = (lo2 - lo1) * r;
    var a = Math.sin(dLa / 2) * Math.sin(dLa / 2) +
      Math.cos(la1 * r) * Math.cos(la2 * r) * Math.sin(dLo / 2) * Math.sin(dLo / 2);
    return 2 * R * Math.asin(Math.sqrt(a));
  }

  function norm(s) {
    return (s || '').toLowerCase().normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '').replace(/[^a-z0-9]+/g, ' ').trim();
  }

  function scriviKm(d) {
    return d < 1 ? 'meno di 1 km' : Math.round(d) + ' km';
  }

  window.daopVicino = {
    /* opz.voci      elementi con data-lat/data-lon (righe o schede)
       opz.alCambio  la pagina rifa' i suoi filtri
       opz.riga      dove appendere la distanza dentro una voce (opzionale)
       opz.nomi      [singolare, plurale] di quello che la pagina elenca:
                     ['evento', 'eventi'] se manca. Su luoghi.html sono
                     ['luogo', 'luoghi'], e le due frasi che il modulo scrive
                     da se' (il suggerimento a zero risultati e il comune che
                     non c'e') devono dire la cosa giusta.
       opz.dove      dove sta l'elenco, nella frase del comune che non c'e':
                     'in agenda' se manca.
       opz.fisso     il bottone sta in una barra appiccicosa, lontano dalla riga
                     #ev-geo: non sparisce mai (col filtro attivo dice il
                     raggio) e ogni tocco riporta alla riga, dove ci sono i km,
                     il comune e le note. Senza GPS apre il comune.
       Torna null se il controllo non si e' acceso: la pagina prosegue senza. */
    avvia: function (opz) {
      var nodo = document.getElementById('ev-geo');
      if (!nodo) return null;

      var voci = (opz.voci || []).filter(function (v) {
        return v.getAttribute('data-lat') && v.getAttribute('data-lon');
      });
      if (voci.length < MIN_VOCI) return null;

      var go = document.getElementById('ev-geo-go');
      var alt = document.getElementById('ev-geo-alt');
      var campo = document.getElementById('ev-geo-q');
      var lista = document.getElementById('ev-geo-list');
      var da = document.getElementById('ev-geo-from');
      var chips = document.getElementById('ev-geo-chips');
      var azzera = document.getElementById('ev-geo-clear');
      var hint = document.getElementById('ev-geo-hint');
      var nota = document.getElementById('ev-geo-note');

      var nomi = opz.nomi || ['evento', 'eventi'];
      var dove = opz.dove || 'in agenda';
      var centro = null, raggio = null, comuni = null, richiesta = 0;
      var dist = new Map();
      var alCambio = opz.alCambio || function () {};
      var fisso = !!(opz.fisso && go);

      /* Il bottone com'e' adesso: fermo, o acceso col raggio scelto. */
      function vesti() {
        if (!go) return;
        go.disabled = false;
        var acceso = fisso && centro && raggio !== null;
        go.textContent = acceso ? '📍 Entro ' + raggio + ' km' : '📍 Vicino a me';
        if (!fisso) return;
        go.classList.toggle('is-on', !!acceso);
        if (acceso) go.setAttribute('aria-label', 'Vicino a me: entro ' + raggio + ' km. Cambia distanza');
        else go.removeAttribute('aria-label');
      }

      /* Da meta' elenco la riga dei km e' sopra lo schermo: senza riportarci
         chi tocca, filtro, errori e scelta del comune succederebbero dove non
         guarda nessuno. Se la riga si vede gia' la pagina non si muove. */
      function tornaAllaRiga(subito) {
        var barra = go.parentNode.getBoundingClientRect();
        var r = nodo.getBoundingClientRect();
        if (r.top < barra.bottom - 1 || r.bottom > window.innerHeight) {
          /* `subito`: lo scorrimento morbido lo interrompe la tastiera che si
             apre, e la pagina resta a meta' elenco col campo fuori vista. */
          nodo.scrollIntoView({ block: 'start', behavior: subito ? 'instant' : 'smooth' });
        }
      }

      function segnala(quale, extra) {
        var d = { metodo: quale, raggio: raggio };
        for (var k in extra) d[k] = extra[k];
        try {
          document.dispatchEvent(new CustomEvent('daop:vicino', { detail: d }));
        } catch (e) { /* browser antichi: il filtro funziona lo stesso */ }
      }

      /* Una voce senza coordinate non e' "lontana", e' sconosciuta: con un
         raggio attivo resta fuori, perche' dire "e' a 5 km" senza saperlo e'
         peggio che non mostrarla. */
      function entro(voce) {
        if (!centro || raggio === null) return true;
        var d = dist.get(voce);
        return d !== undefined && d <= raggio;
      }

      function attivo() { return !!centro && raggio !== null; }

      function impostaCentro(la, lo, etichetta, metodo) {
        /* Scrivere un comune nel campo scatena `input` e poi `change`, cioe'
           due volte lo stesso centro: senza questo si ricalcolavano le distanze
           di tutte le voci due volte e partiva un evento doppio. */
        if (centro && centro.la === la && centro.lo === lo) return;
        centro = { la: la, lo: lo };
        dist.clear();
        voci.forEach(function (v) {
          var d = distanza(la, lo, parseFloat(v.getAttribute('data-lat')),
            parseFloat(v.getAttribute('data-lon')));
          dist.set(v, d);
          var dove = opz.riga ? opz.riga(v) : null;
          if (!dove) return;
          var tag = v.querySelector('.ev-km');
          if (!tag) {
            tag = document.createElement('span');
            tag.className = 'ev-km';
            dove.appendChild(tag);
          }
          tag.textContent = ' · a ' + scriviKm(d);
        });
        if (opz.alRitocco) opz.alRitocco();
        var ordinate = [];
        dist.forEach(function (d) { ordinate.push(d); });
        raggio = null;
        for (var i = 0; i < STEPS.length && raggio === null; i++) {
          var n = 0;
          for (var j = 0; j < ordinate.length; j++) { if (ordinate[j] <= STEPS[i]) n++; }
          if (n >= SOGLIA_PARTENZA) raggio = STEPS[i];
        }
        if (raggio === null) raggio = STEPS[STEPS.length - 1];
        da.textContent = 'da ' + etichetta;
        /* Se il comune sta gia' scritto nel campo qui accanto, "da Acqui Terme"
           lo ripete e basta: due etichette per la stessa cosa, su una riga che
           sul telefono e' gia' stretta. Si stampa solo quando il posto non si
           legge da nessun'altra parte, cioe' con il GPS. */
        da.hidden = !campo.hidden && norm(campo.value) === norm(etichetta);
        azzera.hidden = false;
        /* Il campo del comune NON si chiude qui: la ricerca e' viva, e chi sta
           ancora battendo "novi" ha gia' un centro su un prefisso. Chiudergli
           il campo sotto le dita lo lascerebbe con un comune che non ha scelto
           e senza il modo di correggerlo. */
        if (fisso) vesti();
        else if (go) go.hidden = true;
        /* Con un centro impostato il ripiego non serve piu' e competerebbe con
           l'etichetta del posto: la ✕ e' li' accanto e rimette tutto. */
        if (alt) alt.hidden = true;
        /* La promessa sulla posizione si fa solo quando una posizione e' stata
           davvero letta: chi ha scelto un comune da un elenco non ha dato
           niente, e rassicurarlo su un dato che non ha ceduto e' rumore - oltre
           a costare due righe sul telefono. */
        nota.textContent = metodo === 'gps'
          ? 'Distanze in linea d\'aria. La posizione resta nel tuo browser.'
          : 'Distanze in linea d\'aria dal centro di ' + etichetta + '.';
        segnala(metodo);
        alCambio();
      }

      function togliCentro(tieniAperto) {
        centro = null; raggio = null; dist.clear();
        voci.forEach(function (v) {
          var t = v.querySelector('.ev-km');
          if (t) t.parentNode.removeChild(t);
        });
        if (opz.alRitocco) opz.alRitocco();
        da.hidden = true;
        azzera.hidden = true;
        chips.textContent = '';
        hint.textContent = '';
        if (!tieniAperto) {
          campo.hidden = true; campo.value = '';
          if (alt) alt.hidden = false;
        }
        if (go) { go.hidden = !fisso && !gpsUsabile; vesti(); }
        nota.textContent = '';
        alCambio();
      }

      /* Un gradino vuoto resta visibile ma spento: dice che li' non c'e'
         niente, che e' una risposta, invece di sparire e far ballare la barra. */
      function disegnaChip(per) {
        STEPS.forEach(function (s, i) {
          var b = chips.children[i];
          if (!b) {
            b = document.createElement('button');
            b.type = 'button';
            b.className = 'ev-geo-chip';
            b.addEventListener('click', function () {
              raggio = s;
              if (fisso) vesti();
              segnala('gradino');
              alCambio();
            });
            chips.appendChild(b);
          }
          b.textContent = s + ' km (' + per[i] + ')';
          b.disabled = per[i] === 0;
          b.setAttribute('aria-pressed', String(raggio === s));
        });
      }

      /* La pagina passa il predicato dei SUOI filtri: i conteggi dei gradini
         devono dire quanti eventi si vedrebbero davvero, non quanti ce ne sono
         in totale a quella distanza. */
      function conta(passaAltri) {
        if (!centro) { chips.textContent = ''; hint.textContent = ''; return; }
        var per = STEPS.map(function () { return 0; });
        var dentro = 0;
        voci.forEach(function (v) {
          if (passaAltri && !passaAltri(v)) return;
          var d = dist.get(v);
          if (d === undefined) return;
          STEPS.forEach(function (s, i) { if (d <= s) per[i]++; });
          if (d <= raggio) dentro++;
        });
        disegnaChip(per);
        /* A zero risultati si dice dove guardare. E' il difetto tipico dei
           filtri per distanza nelle zone rade, e l'unica correzione e' non
           lasciare il vuoto: da Cuneo entro 10 km ci sono 4 eventi, entro 30
           quaranta. */
        var prossimo = -1;
        for (var i = 0; i < STEPS.length; i++) {
          if (STEPS[i] > raggio && per[i] > 0) { prossimo = i; break; }
        }
        hint.textContent = (dentro === 0 && prossimo >= 0)
          ? 'Niente entro ' + raggio + ' km. Entro ' + STEPS[prossimo] + ' km ' +
            (per[prossimo] === 1 ? 'c\'è 1 ' + nomi[0] + '.' : 'ce ne sono ' + per[prossimo] + '.')
          : '';
      }

      /* L'elenco dei comuni si ricava dalle voci alla prima apertura: un
         <datalist> generato sarebbe HTML in pagina per tutti e utile a pochi.
         Il punto di un comune e' la media dei suoi eventi - per una misura in
         linea d'aria basta e avanza. */
      function elencoComuni() {
        if (comuni) return comuni;
        var m = new Map();
        voci.forEach(function (v) {
          var n = v.getAttribute('data-citta');
          if (!n) return;
          var k = norm(n);
          if (!m.has(k)) m.set(k, { nome: n, la: 0, lo: 0, n: 0, k: k });
          var o = m.get(k);
          o.la += parseFloat(v.getAttribute('data-lat'));
          o.lo += parseFloat(v.getAttribute('data-lon'));
          o.n++;
        });
        comuni = [];
        m.forEach(function (o) {
          comuni.push({ nome: o.nome, la: o.la / o.n, lo: o.lo / o.n, k: o.k });
        });
        comuni.sort(function (a, b) { return a.nome.localeCompare(b.nome, 'it'); });
        comuni.forEach(function (c) {
          var o = document.createElement('option');
          o.value = c.nome;
          lista.appendChild(o);
        });
        return comuni;
      }

      function apriComune() {
        elencoComuni();
        campo.hidden = false;
        if (alt) alt.hidden = true;
        /* Col bottone nella barra la pagina sta gia' tornando alla riga: il
           salto del focus si metterebbe di mezzo. */
        campo.focus(fisso ? { preventScroll: true } : undefined);
      }

      function provaComune() {
        var t = norm(campo.value);
        /* Svuotare il campo e' il modo naturale di disdire: lasciare "da Novi
           Ligure" acceso sopra una casella vuota e' uno stato che non si
           spiega. */
        if (!t) { if (centro) togliCentro(true); return; }
        var l = elencoComuni(), hit = null, i;
        for (i = 0; i < l.length && !hit; i++) { if (l[i].k === t) hit = l[i]; }
        if (!hit && t.length >= 3) {
          for (i = 0; i < l.length && !hit; i++) { if (l[i].k.indexOf(t) === 0) hit = l[i]; }
          for (i = 0; i < l.length && !hit; i++) { if (l[i].k.indexOf(t) > -1) hit = l[i]; }
        }
        if (hit) { impostaCentro(hit.la, hit.lo, hit.nome, 'comune'); return; }
        /* Il catalogo dei comuni e' quello della pagina, non l'anagrafe: un
           paese senza eventi in programma semplicemente non c'e'. Dirlo, invece
           di lasciare la casella muta, e' la differenza fra una risposta e un
           guasto. */
        if (t.length >= 3) {
          if (centro) togliCentro(true);
          nota.textContent = 'Nessun ' + nomi[0] + ' ' + dove + ' a «' + campo.value.trim() +
            '». Prova un comune vicino.';
        }
      }

      /* L'avviso al centro dello schermo (26/12/2026). Prima l'attesa la diceva
         solo il bottone, e se la posizione non arrivava si apriva da solo il
         campo del comune, tastiera compresa: chi intanto aveva ripreso a
         scorrere si trovava la tastiera sopra l'elenco INTERO e lo leggeva come
         il risultato («mi manda subito su Asti»). Ora si aspetta e si sbaglia
         qui, dove uno guarda, e la tastiera si apre solo dopo un tocco.
         Lo stile sta qui e non nelle pagine: il modulo lo usano in quattordici. */
      var avviso = null;
      function creaAvviso() {
        var st = document.createElement('style');
        st.textContent =
          '.dv-avviso{position:fixed;inset:0;width:100%;height:100%;max-width:none;max-height:none;margin:0;padding:20px;border:0;box-sizing:border-box;background:rgba(30,50,63,.45);touch-action:none}' +
          '.dv-avviso[open]{display:flex;align-items:center;justify-content:center}' +
          '.dv-avviso::backdrop{background:none}' +
          '.dv-box{box-sizing:border-box;width:100%;max-width:320px;background:#fff;border-radius:22px;padding:26px 22px 18px;text-align:center;font-family:"DM Sans",sans-serif;color:#2D4A5C;box-shadow:0 18px 50px rgba(30,50,63,.28)}' +
          '.dv-ruota{width:46px;height:46px;margin:0 auto 14px;box-sizing:border-box;border:4px solid rgba(45,74,92,.14);border-top-color:#E8954A;border-radius:50%;animation:dv-gira .9s linear infinite}' +
          '.dv-ruota[hidden],.dv-btn[hidden]{display:none}' +
          '@keyframes dv-gira{to{transform:rotate(360deg)}}' +
          '.dv-tit{margin:0;font-size:1.05rem;font-weight:700;line-height:1.35}' +
          '.dv-txt{margin:6px 0 18px;font-size:.88rem;line-height:1.5}' +
          '.dv-btn{display:block;width:100%;min-height:44px;margin-top:8px;padding:10px 14px;border:1px solid rgba(45,74,92,.2);border-radius:100px;background:#fff;color:#2D4A5C;font:600 .9rem "DM Sans",sans-serif;cursor:pointer}' +
          '.dv-btn.is-pieno{background:#2D4A5C;border-color:#2D4A5C;color:#fff}' +
          '.dv-btn.is-testo{border-color:transparent;background:none}';
        document.head.appendChild(st);
        var d = document.createElement('dialog');
        d.className = 'dv-avviso';
        d.setAttribute('aria-labelledby', 'dv-tit');
        d.innerHTML = '<div class="dv-box"><div class="dv-ruota" aria-hidden="true"></div>' +
          '<p class="dv-tit" id="dv-tit" role="status"></p><p class="dv-txt"></p>' +
          '<button type="button" class="dv-btn is-pieno" data-dv="riprova">Riprova</button>' +
          '<button type="button" class="dv-btn" data-dv="comune">Scegli un comune</button>' +
          '<button type="button" class="dv-btn is-testo" data-dv="chiudi">Annulla</button></div>';
        d.addEventListener('click', function (ev) {
          var cosa = ev.target.getAttribute('data-dv');
          if (cosa === 'riprova') { chiediPosizione(); return; }
          if (cosa === 'comune') {
            smetti();
            if (fisso) tornaAllaRiga(true);
            apriComune();
          }
          if (cosa === 'chiudi') smetti();
        });
        /* Esc, o il tasto indietro di Android. */
        d.addEventListener('cancel', function (ev) { ev.preventDefault(); smetti(); });
        document.body.appendChild(d);
        return d;
      }

      function mostraAvviso(titolo, testo, gira) {
        if (!avviso) avviso = creaAvviso();
        avviso.querySelector('.dv-tit').textContent = titolo;
        avviso.querySelector('.dv-txt').textContent = testo;
        avviso.querySelector('.dv-ruota').hidden = !gira;
        avviso.querySelector('[data-dv="riprova"]').hidden = !!gira;
        if (avviso.open) return;
        if (avviso.showModal) avviso.showModal(); else avviso.setAttribute('open', '');
      }

      function chiudiAvviso() {
        if (!avviso || !avviso.open) return;
        if (avviso.close) avviso.close(); else avviso.removeAttribute('open');
      }

      /* Chi annulla o passa al comune ha gia' scelto: una risposta che arriva
         dopo non deve cambiargli l'elenco sotto gli occhi. */
      function smetti() {
        richiesta++;
        vesti();
        chiudiAvviso();
      }

      /* Il comune dell'elenco piu' vicino al punto: scritto accanto ai km, fa
         vedere subito se il telefono ha capito male dove sei. */
      function zona(la, lo) {
        var meglio = null, min = Infinity;
        elencoComuni().forEach(function (x) {
          var d = distanza(la, lo, x.la, x.lo);
          if (d < min) { min = d; meglio = x; }
        });
        return meglio && min <= 15 ? 'dove sei (zona ' + meglio.nome + ')' : 'dove sei';
      }

      function chiediPosizione() {
        var mio = ++richiesta, grezza = null;
        go.disabled = true;
        go.textContent = '📍 Cerco…';
        nota.textContent = '';
        mostraAvviso('Cerco dove sei…', 'Se il telefono chiede il permesso, tocca «Consenti».', true);

        /* La sveglia e' nostra ed e' necessaria: il `timeout` della Geolocation
           API misura solo il tempo per AGGANCIARE la posizione, non l'attesa
           del permesso. Se l'avviso del browser resta li' senza risposta non
           arriva ne' successo ne' errore. Qui cambia solo il testo: un
           "consenti" tardivo vale lo stesso, finche' l'avviso e' aperto. */
        var sveglia = setTimeout(function () {
          if (mio !== richiesta) return;
          mostraAvviso('Ci sto mettendo un po\'…', 'Puoi aspettare ancora, oppure partire da un comune.', true);
        }, 10000);

        function trovata(c) {
          clearTimeout(sveglia);
          chiudiAvviso();
          impostaCentro(c.latitude, c.longitude, zona(c.latitude, c.longitude), 'gps');
          vesti();
          if (fisso) tornaAllaRiga(true);
        }
        function persa(err) {
          clearTimeout(sveglia);
          vesti();
          if (err && err.code === 1) {
            mostraAvviso('Il telefono non mi dà la posizione',
              'Il permesso è spento per questo sito: si accende dall\'icona accanto all\'indirizzo, alla voce Posizione. Oppure parti da un comune.', false);
          } else {
            mostraAvviso('Non riesco a trovare dove sei',
              'Controlla che la posizione del telefono sia accesa e riprova, oppure parti da un comune.', false);
          }
        }

        /* Primo giro senza GPS: il gradino piu' stretto e' 10 km, quindi di
           solito basta, ed e' veloce. Se pero' fallisce, o la posizione e'
           cosi' larga da poter cadere nella citta' accanto, si riprova una volta
           sola con quella precisa; se nemmeno quella arriva vale la prima. */
        function giro(preciso) {
          navigator.geolocation.getCurrentPosition(function (pos) {
            if (mio !== richiesta) { clearTimeout(sveglia); return; }
            if (!preciso && pos.coords.accuracy > 5000) { grezza = pos.coords; giro(true); return; }
            trovata(pos.coords);
          }, function (err) {
            if (mio !== richiesta) { clearTimeout(sveglia); return; }
            if (grezza) { trovata(grezza); return; }
            if (!preciso && !(err && err.code === 1)) { giro(true); return; }
            persa(err);
          }, preciso
            ? { enableHighAccuracy: true, timeout: 12000, maximumAge: 60000 }
            : { enableHighAccuracy: false, timeout: 8000, maximumAge: 300000 });
        }
        giro(false);
      }

      var gpsUsabile = !!(navigator.geolocation && window.isSecureContext);
      if (go) {
        go.hidden = !fisso && !gpsUsabile;
        go.addEventListener('click', function () {
          if (fisso && centro) { tornaAllaRiga(); return; }
          if (fisso && !gpsUsabile) { tornaAllaRiga(true); apriComune(); return; }
          chiediPosizione();
        });
      }
      if (alt) alt.addEventListener('click', apriComune);
      azzera.addEventListener('click', function () { togliCentro(false); });
      campo.addEventListener('change', provaComune);
      campo.addEventListener('input', provaComune);
      nodo.hidden = false;

      /* Se il permesso e' gia' stato negato il bottone non serve: chiederlo di
         nuovo non riapre nessun avviso, il browser rifiuta e basta. Meglio
         portare subito al ripiego che offrire un comando che non fa niente. */
      if (go && navigator.permissions && navigator.permissions.query) {
        navigator.permissions.query({ name: 'geolocation' }).then(function (p) {
          /* Nella barra il bottone resta, e l'avviso dice come riaccenderlo. */
          if (p.state === 'denied' && !centro && !fisso) { gpsUsabile = false; go.hidden = true; }
        }).catch(function () {});
      }

      /* "Azzera i filtri" della pagina deve togliere anche il raggio: se no
         il bottone che promette l'elenco intero lascia fuori tutto quello che
         sta oltre i 20 km, e la sola traccia del perche' e' una riga sopra. */
      function spegni() { if (centro) togliCentro(false); }

      /* La distanza di una voce dal centro, in km; undefined senza centro o
         senza coordinate. Serve a chi ordina per vicinanza (luoghi.html): il
         modulo misura e basta, l'ordine resta una decisione della pagina. */
      function distanzaDi(voce) { return centro ? dist.get(voce) : undefined; }

      return { entro: entro, attivo: attivo, conta: conta, azzera: spegni,
               distanza: distanzaDi };
    }
  };
})();
