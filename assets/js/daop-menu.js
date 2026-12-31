/* Le tendine del menu su computer (31/12/2026). Il mouse le apre da solo, col CSS
   (.nav-g:hover in daop-system.css): qui ci sono tastiera e tocco, cioe' la
   freccina che apre e chiude, Esc, e il clic fuori. In testa il cassetto del
   telefono: lo aprono toggleMobile()/closeMobile() delle pagine, qui si tiene
   aria-expanded d'accordo e lo si chiude con Esc o toccando fuori. */
(function () {
  'use strict';
  function cassetto() {
    var m = document.getElementById('mobile-menu');
    var h = document.querySelector('.hamburger');
    if (!m || !h) return;
    new MutationObserver(function () {
      h.setAttribute('aria-expanded', m.classList.contains('open') ? 'true' : 'false');
    }).observe(m, { attributes: true, attributeFilter: ['class'] });
    document.addEventListener('click', function (e) {
      if (!m.contains(e.target) && !h.contains(e.target)) m.classList.remove('open');
    });
    document.addEventListener('keydown', function (e) {
      if (e.key !== 'Escape' || !m.classList.contains('open')) return;
      m.classList.remove('open');
      h.focus();
    });
  }
  cassetto();
  var gruppi = [].slice.call(document.querySelectorAll('.nav-links .nav-g'));
  if (!gruppi.length) return;
  function metti(g, su) {
    g.classList.toggle('is-open', su);
    g.querySelector('button').setAttribute('aria-expanded', su ? 'true' : 'false');
  }
  function chiudi(tranne) {
    gruppi.forEach(function (g) { if (g !== tranne) metti(g, false); });
  }
  gruppi.forEach(function (g) {
    var b = g.querySelector('button');
    b.addEventListener('click', function () {
      var su = !g.classList.contains('is-open');
      chiudi(g);
      metti(g, su);
    });
    // Col Tab si esce dal gruppo: la tendina non resta aperta alle spalle.
    g.addEventListener('focusout', function (e) {
      if (e.relatedTarget && !g.contains(e.relatedTarget)) metti(g, false);
    });
    // Passando col mouse su un altro gruppo, quello aperto col clic si chiude:
    // se no se ne vedono due insieme.
    g.addEventListener('mouseenter', function () { chiudi(g); });
  });
  document.addEventListener('click', function (e) {
    if (!e.target.closest('.nav-g')) chiudi();
  });
  document.addEventListener('keydown', function (e) {
    if (e.key !== 'Escape') return;
    gruppi.forEach(function (g) {
      if (!g.classList.contains('is-open')) return;
      metti(g, false);
      g.querySelector('button').focus();
    });
  });
})();
