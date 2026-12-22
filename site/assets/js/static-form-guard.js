(function () {
  'use strict';
  // Blocca qualsiasi invio verso backend Webflow/terzi: la copia statica non ha un backend form.
  function blocked(form) {
    var notice = form.querySelector('.static-form-notice');
    if (!notice) {
      notice = document.createElement('div');
      notice.className = 'static-form-notice';
      notice.setAttribute('role', 'note');
      notice.textContent = "Questo modulo non è attivo nella copia statica: l'invio richiede un servizio backend dedicato. Per contattarci usa email o telefono.";
      var submit = form.querySelector('input[type="submit"], button[type="submit"]');
      if (submit && submit.parentNode) submit.parentNode.insertBefore(notice, submit);
      else form.appendChild(notice);
    }
    notice.hidden = false;
    if (notice.scrollIntoView) notice.scrollIntoView({ behavior: 'smooth', block: 'center' });
  }
  document.addEventListener('submit', function (event) {
    var form = event.target;
    if (!form || !form.closest) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    blocked(form);
  }, true);
})();
