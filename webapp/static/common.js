// Shared helpers: API calls, formatting, the ticker search box and the watchlist folders.
// The page language: the server puts the texts in window.T (English text -> translation); English needs none.
const t = (s, v) => ((window.T || {})[s] || s).replace(/\{(\w+)\}/g, (m, k) => v && k in v ? v[k] : m);
const tn = (one, many, n) => t(n === 1 ? one : many, {n});
const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const fmt = v => v == null || isNaN(v) ? '–' :
  (Math.abs(v) >= 1000 ? v.toLocaleString('en-US', {maximumFractionDigits: 1}) : Math.abs(v) >= 1 ? v.toFixed(2) : v.toPrecision(4));
const pct = v => v == null || isNaN(v) ? '–' : (v > 0 ? '+' : '') + v.toFixed(2) + '%';

async function api(path, opts = {}) {
  const o = {method: opts.method || 'GET', headers: {}};
  if (opts.json !== undefined) { o.headers['Content-Type'] = 'application/json'; o.body = JSON.stringify(opts.json); }
  else if (opts.body !== undefined) { o.body = opts.body; o.headers['Content-Type'] = 'text/csv'; }
  const r = await fetch(path, o);
  let j = null;
  try { j = await r.json(); } catch (e) { /* not JSON */ }
  if (!r.ok) throw new Error((j && j.error) || `${r.status} ${r.statusText}`);
  return j;
}

// A search box that asks Yahoo Finance for tickers as you type; onPick({symbol, name, exchange, type})
function tickerSearch(input, list, onPick) {
  let timer = null, items = [], act = -1, last = '';
  const render = () => {
    list.innerHTML = items.map((q, i) => `<div data-i="${i}" class="${i === act ? 'act' : ''}"><b>${esc(q.symbol)}</b>
      <span>${esc(q.name)}</span><i>${esc(q.type)} · ${esc(q.exchange)}</i></div>`).join('') ||
      (last ? '<div class="muted" style="cursor:default">' + t('No ticker found') + '</div>' : '');
    list.style.display = list.innerHTML ? 'block' : 'none';
    list.querySelectorAll('[data-i]').forEach(d => d.onmousedown = e => { e.preventDefault(); pick(+d.dataset.i); });
  };
  const pick = i => { const q = items[i]; if (!q) return; list.style.display = 'none'; input.value = ''; items = []; onPick(q); };
  const run = async () => {
    const q = input.value.trim();
    if (!q) { items = []; last = ''; render(); return; }
    try { items = await api('/api/search?q=' + encodeURIComponent(q)); last = q; act = items.length ? 0 : -1; }
    catch (e) { items = []; list.innerHTML = `<div class="err" style="cursor:default">${esc(e.message)}</div>`;
      list.style.display = 'block'; return; }
    if (input.value.trim() === q) render();
  };
  input.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(run, 300); });
  input.addEventListener('keydown', e => {
    if (e.key === 'ArrowDown') { act = Math.min(items.length - 1, act + 1); render(); e.preventDefault(); }
    else if (e.key === 'ArrowUp') { act = Math.max(0, act - 1); render(); e.preventDefault(); }
    else if (e.key === 'Enter') { e.preventDefault(); if (items.length) pick(Math.max(0, act));
      else if (input.value.trim()) { clearTimeout(timer); run(); } }
    else if (e.key === 'Escape') { list.style.display = 'none'; }
  });
  input.addEventListener('blur', () => setTimeout(() => list.style.display = 'none', 150));
  input.addEventListener('focus', () => { if (items.length) render(); });
}

function kindLabel(k) { return (window.FOLDER_KINDS || {})[k] || '📁 ' + t('Other'); }
function kindIcon(k) { return kindLabel(k).split(' ')[0]; }
function kindOptions(sel) {
  return Object.entries(window.FOLDER_KINDS || {}).map(([k, v]) =>
    `<option value="${k}" ${k === sel ? 'selected' : ''}>${esc(v)}</option>`).join('');
}
