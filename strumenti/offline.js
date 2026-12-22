// Versione offline: salva tutto sul dispositivo (service worker) e avvisa quando c'è una versione nuova.
(function () {
  if (!('serviceWorker' in navigator) || location.protocol === 'file:') return;
  var bar = document.getElementById('off-update'), go = document.getElementById('off-update-go');
  var reloading = false;
  navigator.serviceWorker.addEventListener('controllerchange', function () { if (reloading) return; reloading = true; location.reload(); });
  function offer(worker) {
    bar.hidden = false;
    go.onclick = function () { go.disabled = true; go.textContent = '…'; worker.postMessage('skipWaiting'); };
  }
  navigator.serviceWorker.register('sw.js', { updateViaCache: 'none' }).then(function (reg) {
    if (reg.waiting && navigator.serviceWorker.controller) offer(reg.waiting);
    reg.addEventListener('updatefound', function () {
      var w = reg.installing; if (!w) return;
      w.addEventListener('statechange', function () {
        // prima installazione: nessun avviso; aggiornamento: avviso
        if (w.state === 'installed' && navigator.serviceWorker.controller) offer(w);
      });
    });
    // controlla se c'è una versione nuova a ogni apertura e quando l'app torna in primo piano
    function check() { if (navigator.onLine) reg.update().catch(function () {}); }
    document.addEventListener('visibilitychange', function () { if (!document.hidden) check(); });
    window.addEventListener('online', check);
  }).catch(function () {});
})();

// Anteprima di "Invia il tuo pantalone": la scheda si apre e mostra l'immagine, ma Instagram, WhatsApp e "Invia ad altri" non inviano niente
(function () {
  var ids = { 'cfg-dm-ig': 'Instagram', 'cfg-dm-wa': 'WhatsApp', 'cfg-share-go': 'Invia ad altri' };
  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('#cfg-dm-ig, #cfg-dm-wa, #cfg-share-go');
    if (!b) return;
    e.preventDefault(); e.stopImmediatePropagation();
    var h = document.getElementById('cfg-dm-hint');
    if (h) { h.textContent = 'Anteprima: qui il pantalone verrebbe inviato con ' + ids[b.id] + '. Nella versione offline l\u2019invio non parte.'; h.classList.add('off-demo'); }
  }, true);
})();

// Pulsante "Banca sete" (solo nell'app, non sul sito): apre la banca sete su Claude in una nuova finestra. Serve la connessione.
(function () {
  var URL_BANCA = 'https://claude.ai/artifact/EXnMhQZCA1WRGy2FakbK4e';
  var a = document.createElement('a');
  a.className = 'off-banca'; a.href = URL_BANCA; a.target = '_blank'; a.rel = 'noopener';
  a.textContent = 'Banca sete';
  var note = document.createElement('span'); note.className = 'off-banca__note'; note.hidden = true;
  note.textContent = 'Per aprire la banca sete serve la connessione';
  a.addEventListener('click', function (e) {
    if (navigator.onLine) return;
    e.preventDefault(); note.hidden = false;
    clearTimeout(a._t); a._t = setTimeout(function () { note.hidden = true; }, 3500);
  });
  function add() { document.body.appendChild(a); document.body.appendChild(note); }
  if (document.body) add(); else document.addEventListener('DOMContentLoaded', add);
})();
