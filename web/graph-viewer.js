(function () {
  function esc(s) { return String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }
  function render(view) {
    const meta = document.getElementById('meta');
    const graph = document.getElementById('graph');
    const edgesEl = document.getElementById('edges');
    const inspEl = document.getElementById('inspection');
    if (!view || view.format !== 'nova.graph-view/0.1') {
      meta.textContent = 'Invalid view format';
      return;
    }
    meta.innerHTML = '<strong>Graph:</strong> ' + esc(view.name) + ' &nbsp; <strong>Order:</strong> ' + esc((view.order||[]).join(' → ')) + ' &nbsp; <strong>Effects:</strong> ' + esc((view.effects||[]).join(', ') || 'none');
    const byId = {};
    (view.nodes||[]).forEach(n => { byId[n.id] = n; });
    graph.innerHTML = '';
    (view.waves||[]).forEach((wave, i) => {
      const w = document.createElement('div');
      w.className = 'wave';
      w.innerHTML = '<h3>Wave ' + i + '</h3>';
      wave.forEach(id => {
        const n = byId[id] || {id:id, op:'?'};
        const d = document.createElement('div');
        d.className = 'node';
        d.innerHTML = '<div class="id">' + esc(n.id) + '</div><div class="op">' + esc(n.op || '') + '</div>';
        w.appendChild(d);
      });
      graph.appendChild(w);
    });
    edgesEl.innerHTML = '<h3>Edges</h3>' + (view.edges||[]).map(e => '<div><code>' + esc(e.from + '.' + e.from_port) + '</code> → <code>' + esc(e.to + '.' + e.to_port) + '</code></div>').join('');
    const insp = view.inspection || {};
    const steps = insp.steps || [];
    inspEl.innerHTML = steps.length ? ('<table><thead><tr><th>step</th><th>wave</th><th>source node</th><th>op</th><th>reads</th><th>writes</th></tr></thead><tbody>' +
      steps.map(s => '<tr><td>' + s.step + '</td><td>' + esc(s.wave) + '</td><td><code>' + esc(s.source_node) + '</code></td><td>' + esc(s.op) + '</td><td>' + esc(JSON.stringify(s.reads||{})) + '</td><td>' + esc(JSON.stringify(s.writes||{})) + '</td></tr>').join('') +
      '</tbody></table>') : '<em>No inspection data.</em>';
  }
  async function boot() {
    const params = new URLSearchParams(location.search);
    const src = params.get('src');
    if (src) {
      const res = await fetch(src);
      render(await res.json());
      return;
    }
    if (window.NOVA_GRAPH_VIEW) render(window.NOVA_GRAPH_VIEW);
    else document.getElementById('meta').textContent = 'Provide ?src=view.json or set window.NOVA_GRAPH_VIEW';
  }
  window.NOVA_GRAPH_VIEWER = { render, boot };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot); else boot();
})();