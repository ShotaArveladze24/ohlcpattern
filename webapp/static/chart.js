// Candlestick chart with pattern marks, pattern chips and the list of candles with a pattern.
// Results.show(data) fills #stats, #chips, #chartbox and #rows; data comes from /api/analyze.
const Results = (() => {
  let D = null, off = {}, view = {start: 0, n: 100}, sel = -1, hover = -1, idx = () => -1;
  const PR = 64, PB = 22, PT = 14;
  const box = () => $('#chartbox'), cv = () => $('#chart');
  const active = names => names.filter(n => !off[n]);

  function show(data) {
    D = data; off = {}; sel = -1;
    const n = D.candles.length;
    view.n = Math.min(n, Math.max(40, Math.round(box().clientWidth / 7)));
    view.start = n - view.n;
    refresh();
  }
  function refresh() {
    const n = D.candles.length;
    $('#stats').innerHTML = `<span>${t('Candles analysed')}: <b>${n}</b>${D.total > n ? ` (${t('the last of {n}', {n: D.total})})` : ''}</span>
      <span>${t('With a pattern')}: <b>${D.found.length}</b></span><span>${t('Pattern types')}: <b>${Object.keys(D.patterns).length}</b></span>`;
    $('#chips').innerHTML = Object.entries(D.patterns).map(([k, p]) =>
      `<span class="chip ${p.dir} ${off[k] ? 'off' : ''}" data-k="${esc(k)}" title="${t('Show or hide')}">${p.dir === 'up' ? '▲' : p.dir === 'down' ? '▼' : '●'}
       ${esc(p.label)}<b>${p.count}</b></span>`).join('') || `<span class="hint">${t('No pattern found in this window.')}</span>`;
    document.querySelectorAll('#chips .chip').forEach(c => c.onclick = () => { off[c.dataset.k] = !off[c.dataset.k]; refresh(); });
    rows(); draw();
  }
  function rows() {
    $('#rows').innerHTML = D.found.filter(([, ns]) => active(ns).length).slice().reverse().map(([i, ns]) => {
      const c = D.candles[i];
      return `<tr class="hit ${i === sel ? 'sel' : ''}" data-i="${i}"><td>${esc(c[0])}</td>
        <td class="num">${fmt(c[1])}</td><td class="num">${fmt(c[2])}</td><td class="num">${fmt(c[3])}</td>
        <td class="num">${fmt(c[4])}</td><td>${active(ns).map(k => `<span class="chip ${D.patterns[k].dir}"
        style="cursor:default">${esc(D.patterns[k].label)}</span>`).join(' ')}</td></tr>`;
    }).join('') || `<tr><td colspan="6" class="hint">${t('Nothing to show.')}</td></tr>`;
    document.querySelectorAll('#rows tr.hit').forEach(r => r.onclick = () => focusOn(+r.dataset.i));
  }
  function focusOn(i) {
    sel = i; const n = D.candles.length;
    view.start = Math.max(0, Math.min(n - view.n, i - view.n / 2)); draw(); rows();
    box().scrollIntoView({behavior: 'smooth', block: 'nearest'});
  }
  function draw() {
    if (!D) return;
    const dpr = window.devicePixelRatio || 1, W = box().clientWidth, H = box().clientHeight, c = cv();
    c.width = W * dpr; c.height = H * dpr; const g = c.getContext('2d'); g.scale(dpr, dpr);
    const n = D.candles.length, cw = (W - PR) / view.n;
    const s = Math.max(0, Math.floor(view.start)), e = Math.min(n, Math.ceil(view.start + view.n));
    let lo = Infinity, hi = -Infinity;
    for (let i = s; i < e; i++) { lo = Math.min(lo, D.candles[i][3]); hi = Math.max(hi, D.candles[i][2]); }
    if (!isFinite(lo)) return; const pad = (hi - lo) * 0.08 || 1; lo -= pad; hi += pad;
    const y = v => PT + (hi - v) / (hi - lo) * (H - PT - PB), x = i => (i - view.start + 0.5) * cw;
    g.fillStyle = '#0f1418'; g.fillRect(0, 0, W, H);
    g.font = '11px system-ui'; g.textBaseline = 'middle';
    for (let k = 0; k <= 5; k++) { const yy = y(lo + (hi - lo) * k / 5);
      g.strokeStyle = '#1e272f'; g.beginPath(); g.moveTo(0, yy); g.lineTo(W - PR, yy); g.stroke(); }
    const hit = {}; D.found.forEach(([i, ns]) => { const a = active(ns); if (a.length) hit[i] = a; });
    const step = Math.max(1, Math.ceil(90 / cw)); g.fillStyle = '#7d8a96'; g.textAlign = 'center';
    for (let i = s; i < e; i += step) { const d = String(D.candles[i][0]); g.fillText(d.length > 16 ? d.slice(5, 16) : d, x(i), H - 9); }
    g.textAlign = 'left';
    for (let i = s; i < e; i++) {
      const [, o, h, l, cl] = D.candles[i], xx = x(i), up = cl >= o;
      if (i === sel || i === hover) { g.fillStyle = i === sel ? '#26303a' : '#1b242c'; g.fillRect(xx - cw / 2, PT, cw, H - PT - PB); }
      g.strokeStyle = g.fillStyle = up ? '#26a69a' : '#ef5350';
      g.beginPath(); g.moveTo(xx, y(h)); g.lineTo(xx, y(l)); g.stroke();
      const bw = Math.max(1, cw * 0.7), top = y(Math.max(o, cl)), bh = Math.max(1, y(Math.min(o, cl)) - top);
      g.fillRect(xx - bw / 2, top, bw, bh);
      if (hit[i]) {
        const dirs = hit[i].map(k => D.patterns[k].dir), m = Math.max(4, Math.min(7, cw * 0.45));
        if (dirs.includes('up')) { const yy = y(l) + 6; g.fillStyle = '#3ddc84';
          g.beginPath(); g.moveTo(xx, yy); g.lineTo(xx - m, yy + m * 1.6); g.lineTo(xx + m, yy + m * 1.6); g.fill(); }
        if (dirs.includes('down')) { const yy = y(h) - 6; g.fillStyle = '#ff6b6b';
          g.beginPath(); g.moveTo(xx, yy); g.lineTo(xx - m, yy - m * 1.6); g.lineTo(xx + m, yy - m * 1.6); g.fill(); }
        if (dirs.includes('')) { g.fillStyle = '#f6c344'; g.beginPath(); g.arc(xx, y(h) - 8, m * 0.7, 0, 7); g.fill(); }
      }
    }
    g.fillStyle = '#0f1418'; g.fillRect(W - PR, 0, PR, H - PB);
    for (let k = 0; k <= 5; k++) { const v = lo + (hi - lo) * k / 5; g.fillStyle = '#7d8a96'; g.fillText(fmt(v), W - PR + 6, y(v)); }
    idx = px => Math.floor(view.start + px / cw);
  }
  function clampView() { const n = D.candles.length; view.n = Math.max(15, Math.min(n, view.n));
    view.start = Math.max(0, Math.min(n - view.n, view.start)); }
  function zoom(f, px) {
    if (!D) return; const W = box().clientWidth - PR, p = px ?? W / 2, at = view.start + p / W * view.n;
    if (f === 0) { view.n = D.candles.length; view.start = 0; }
    else { view.n = view.n / f; clampView(); view.start = at - p / W * view.n; }
    clampView(); draw();
  }
  function patternsCsv() {
    const lines = ['Date,Open,High,Low,Close,Candle,Patterns'];
    D.found.forEach(([i, ns]) => { const c = D.candles[i], a = active(ns); if (!a.length) return;
      lines.push(['"' + c[0] + '"', c[1], c[2], c[3], c[4], c[5], '"' + a.join('; ') + '"'].join(',')); });
    return lines.join('\n') + '\n';
  }

  document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('.zoom button').forEach(b => b.onclick = () => zoom(+b.dataset.z));
    box().addEventListener('wheel', e => { if (!D) return; e.preventDefault(); zoom(e.deltaY < 0 ? 1.15 : 1 / 1.15, e.offsetX); }, {passive: false});
    let drag = null; const c = cv();
    c.addEventListener('pointerdown', e => { if (!D) return; drag = {x: e.clientX, s: view.start, moved: false};
      c.setPointerCapture(e.pointerId); c.style.cursor = 'grabbing'; });
    c.addEventListener('pointerup', e => { if (drag && !drag.moved) { const i = idx(e.offsetX);
      if (D.found.some(([k]) => k === i)) { sel = i; rows(); draw(); } } drag = null; c.style.cursor = 'grab'; });
    c.addEventListener('pointermove', e => {
      if (!D) return;
      if (drag) { const W = box().clientWidth - PR, dx = e.clientX - drag.x; if (Math.abs(dx) > 3) drag.moved = true;
        view.start = drag.s - dx / W * view.n; clampView(); }
      const i = idx(e.offsetX), tip = $('#tip');
      hover = i >= 0 && i < D.candles.length ? i : -1; draw();
      if (hover < 0 || drag) { tip.style.display = 'none'; return; }
      const k = D.candles[i], ps = (D.found.find(([j]) => j === i) || [0, []])[1].filter(p => !off[p]);
      tip.innerHTML = `<b>${esc(k[0])}</b><br>O ${fmt(k[1])} · H ${fmt(k[2])}<br>L ${fmt(k[3])} · C ${fmt(k[4])}` +
        (k[5] ? `<br>${t('Candle')}: ${esc(k[5].replace(/_/g, ' '))}` : '') +
        (ps.length ? '<br>' + ps.map(p => `<span style="color:${D.patterns[p].dir === 'up' ? '#7ee2a8' :
          D.patterns[p].dir === 'down' ? '#ff9b9b' : '#f6c344'}">${esc(D.patterns[p].label)}</span>`).join('<br>') : '');
      tip.style.display = 'block';
      tip.style.left = Math.min(e.offsetX + 14, box().clientWidth - tip.offsetWidth - 4) + 'px';
      tip.style.top = Math.max(4, e.offsetY - tip.offsetHeight - 10) + 'px';
    });
    c.addEventListener('pointerleave', () => { hover = -1; $('#tip').style.display = 'none'; if (D) draw(); });
    window.addEventListener('resize', () => D && draw());
  });
  return {show, patternsCsv};
})();
