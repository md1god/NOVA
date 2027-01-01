export function renderStatus(el, msg) { el.textContent = msg; }
const el = document.getElementById('status');
if (el) renderStatus(el, 'NOVA template loaded');
