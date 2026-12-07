/* Selector de idioma, menú móvil y aviso de idioma. Sin dependencias. */
(function () {
  'use strict';
  var NOMBRES = {
    es: ['Español', 'Esta web también está en español.', 'Ver en español'],
    ca: ['Català', 'Aquesta web també està en català.', 'Veure en català'],
    en: ['English', 'This website is also available in English.', 'View in English'],
    fr: ['Français', 'Ce site est aussi disponible en français.', 'Voir en français'],
    de: ['Deutsch', 'Diese Website gibt es auch auf Deutsch.', 'Auf Deutsch ansehen'],
    pt: ['Português', 'Este site também está disponível em português.', 'Ver em português'],
    it: ['Italiano', 'Questo sito è disponibile anche in italiano.', 'Vedi in italiano']
  };
  var ACTUAL = (document.documentElement.lang || 'es').slice(0, 2);
  var CLAVE = 'cg-idioma';
  function leer() { try { return localStorage.getItem(CLAVE); } catch (e) { return null; } }
  function guardar(v) { try { localStorage.setItem(CLAVE, v); } catch (e) {} }
  function ruta(l) { return l === 'es' ? '/' : '/' + l + '/'; }

  /* Menú de idiomas: se cierra al pulsar fuera o con Escape; recuerda la elección */
  var lang = document.getElementById('lang');
  if (lang) {
    document.addEventListener('click', function (e) { if (lang.open && !lang.contains(e.target)) lang.open = false; });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && lang.open) { lang.open = false; lang.querySelector('summary').focus(); } });
    lang.addEventListener('click', function (e) {
      var a = e.target.closest && e.target.closest('a[hreflang]');
      if (a) guardar(a.getAttribute('hreflang'));
    });
  }

  /* Menú móvil */
  var nav = document.getElementById('nav'), burger = document.getElementById('burger');
  if (nav && burger) {
    function cerrar() { nav.classList.remove('open'); burger.setAttribute('aria-expanded', 'false'); }
    burger.addEventListener('click', function () {
      var abierto = nav.classList.toggle('open');
      burger.setAttribute('aria-expanded', abierto ? 'true' : 'false');
      if (abierto && lang) lang.open = false;
    });
    nav.querySelectorAll('#navmenu a').forEach(function (a) { a.addEventListener('click', cerrar); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') cerrar(); });
    document.addEventListener('click', function (e) { if (nav.classList.contains('open') && !nav.contains(e.target)) cerrar(); });
    window.addEventListener('resize', function () { if (window.innerWidth > 1260) cerrar(); });
  }

  /* Aviso si el navegador está en otro idioma que la página (una sola vez, sin redirigir) */
  function sessionStorageVisto() { try { return sessionStorage.getItem('cg-aviso') === '1'; } catch (e) { return false; } }
  function marcarVisto() { try { sessionStorage.setItem('cg-aviso', '1'); } catch (e) {} }

  var guardado = leer();
  var preferido = guardado;
  if (!preferido) {
    var ls = navigator.languages && navigator.languages.length ? navigator.languages : [navigator.language || ''];
    for (var i = 0; i < ls.length; i++) {
      var c = String(ls[i]).slice(0, 2).toLowerCase();
      if (NOMBRES[c]) { preferido = c; break; }
    }
  }
  if (!preferido || preferido === ACTUAL || !NOMBRES[preferido] || sessionStorageVisto()) return;

  var caja = document.createElement('div');
  caja.className = 'idioma-aviso';
  caja.setAttribute('role', 'region');
  caja.setAttribute('aria-label', NOMBRES[preferido][0]);
  var txt = document.createElement('span');
  txt.lang = preferido;
  txt.textContent = NOMBRES[preferido][1];
  var ir = document.createElement('a');
  ir.href = ruta(preferido);
  ir.hreflang = preferido;
  ir.lang = preferido;
  ir.textContent = NOMBRES[preferido][2];
  ir.addEventListener('click', function () { guardar(preferido); });
  var no = document.createElement('button');
  no.type = 'button';
  no.textContent = '×';
  no.setAttribute('aria-label', '×');
  no.addEventListener('click', function () { marcarVisto(); guardar(ACTUAL); caja.remove(); });
  caja.appendChild(txt); caja.appendChild(ir); caja.appendChild(no);
  document.body.appendChild(caja);
})();
