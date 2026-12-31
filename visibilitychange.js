/* EDIXA student visibility monitoring.
   Requires existing global send(data) and a <select id="role">.
   Paste this once inside your existing index.html script, or load this JS
   after the main script using <script src="visibilitychange.js"></script>.
*/
(function () {
  'use strict';
  document.addEventListener('visibilitychange', function () {
    const role = document.getElementById('role');
    if (!role || role.value !== 'student') return;
    if (typeof send !== 'function') {
      console.warn('EDIXA: send() is unavailable');
      return;
    }
    send({ type: 'visibility', hidden: document.hidden });
  });
})();
