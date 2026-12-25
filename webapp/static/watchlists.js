// Watchlists page: folders of tickers with last prices; add (Yahoo search), move, remove, analyse, download.
let folders = [], current = null, editing = null, quotes = {};

async function load(selectId) {
  try { folders = (await api('/api/folders')).folders; }
  catch (e) { $('#pane').innerHTML = `<div class="err">${esc(e.message)}</div>`; return; }
  const want = selectId ?? (+location.hash.slice(1) || (current && current.id));
  current = folders.find(f => f.id === want) || folders[0] || null;
  renderFolders(); renderPane();
}

function renderFolders() {
  $('#folders').innerHTML = folders.map(f => `<div class="folder ${current && f.id === current.id ? 'on' : ''}" data-id="${f.id}">
    <span>${kindIcon(f.kind)}</span><span class="n">${esc(f.name)}</span><span class="c">${f.items.length}</span></div>`).join('')
    || `<div class="empty">${t('No folder yet.')}</div>`;
  document.querySelectorAll('.folder').forEach(d => d.onclick = () => {
    current = folders.find(f => f.id === +d.dataset.id); history.replaceState(null, '', '#' + current.id);
    renderFolders(); renderPane();
  });
}

function renderPane() {
  const pane = $('#pane');
  if (!current) {
    pane.innerHTML = `<div class="empty">${t('Create your first folder, for example:')}</div><div class="quick" style="justify-content:center">
      ${['stocks', 'etf', 'crypto', 'forex', 'index', 'portfolio'].map(k => `<button type="button" data-k="${k}">${esc(kindLabel(k))}</button>`).join('')}</div>`;
    pane.querySelectorAll('[data-k]').forEach(b => b.onclick = () => createFolder(kindLabel(b.dataset.k).replace(/^\S+\s/, ''), b.dataset.k));
    return;
  }
  const f = current, others = folders.filter(x => x.id !== f.id);
  pane.innerHTML = `
    <div class="head"><div><h2>${kindIcon(f.kind)} ${esc(f.name)}</h2><span class="kind">${esc(kindLabel(f.kind))} · ${tn('{n} ticker', '{n} tickers', f.items.length)}</span></div>
      <div class="actions"><button type="button" class="small" id="refresh" title="${t('Reload the prices')}">↻ ${t('Prices')}</button>
      <button type="button" class="small" id="editf">✎ ${t('Rename')}</button><button type="button" class="small danger" id="delf">🗑 ${t('Delete')}</button></div></div>
    <div class="row" style="margin:6px 0 10px"><label class="f search">${t('Add a ticker')}<input type="search" id="q"
      placeholder="${t('Search Yahoo Finance: name or symbol')}" autocomplete="off" spellcheck="false"><div class="results" id="qr"></div></label></div>
    <div class="err" id="perr"></div>
    ${f.items.length ? `<div class="tablebox" style="max-height:none"><table><thead><tr><th>${t('Symbol')}</th><th>${t('Name')}</th><th>${t('Type')} · ${t('Exchange')}</th>
      <th class="num">${t('Last')}</th><th class="num">${t('Day')}</th><th></th></tr></thead><tbody>
      ${f.items.map(i => {
        const q = quotes[i.symbol], cls = q && q.change_pct != null ? (q.change_pct >= 0 ? 'pos' : 'neg') : '';
        const link = '/?' + new URLSearchParams({symbol: i.symbol, name: i.name, period: '1y', interval: '1d'});
        return `<tr><td><a href="${link}"><b>${esc(i.symbol)}</b></a></td><td>${esc(i.name)}</td>
          <td class="muted">${esc([i.type, i.exchange].filter(Boolean).join(' · '))}</td>
          <td class="num">${q === undefined ? '…' : q ? fmt(q.price) : '–'}</td><td class="num ${cls}">${q ? pct(q.change_pct) : q === undefined ? '' : '–'}</td>
          <td style="white-space:nowrap;text-align:right">
            <a href="${link}" title="${t('Chart and patterns')}"><button type="button" class="small">📈</button></a>
            <a href="/api/series.csv?${new URLSearchParams({symbol: i.symbol, period: '5y', interval: '1d'})}" title="${t('Download 5 years of daily prices (CSV)')}"><button type="button" class="small">⬇</button></a>
            ${others.length ? `<select class="small move" data-s="${esc(i.symbol)}" title="${t('Move to another folder')}" style="padding:3px 4px">
              <option value="">${t('Move…')}</option>${others.map(o => `<option value="${o.id}">${kindIcon(o.kind)} ${esc(o.name)}</option>`).join('')}</select>` : ''}
            <button type="button" class="small danger rm" data-s="${esc(i.symbol)}" title="${t('Remove from this folder')}">✕</button></td></tr>`;
      }).join('')}</tbody></table></div>
      <div class="hint">${t('Last daily close and change from the previous close (Yahoo Finance, delayed). ⬇ downloads 5 years of daily prices.')}</div>`
      : `<div class="empty">${t('This folder is empty: search a ticker above to add it.')}</div>`}`;
  tickerSearch($('#q'), $('#qr'), async q => {
    try { const r = await api(`/api/folders/${f.id}/items`, {method: 'POST', json: q});
      if (!r.added) $('#perr').textContent = t('{symbol} is already in this folder.', {symbol: q.symbol}); else await load(f.id); }
    catch (e) { $('#perr').textContent = e.message; }
  });
  $('#refresh').onclick = () => { f.items.forEach(i => delete quotes[i.symbol]); renderPane(); };
  $('#editf').onclick = () => openDialog(f);
  $('#delf').onclick = async () => {
    if (!confirm(f.items.length ? t('Delete the folder "{name}" and its tickers ({n})?', {name: f.name, n: f.items.length})
      : t('Delete the folder "{name}"?', {name: f.name}))) return;
    try { await api(`/api/folders/${f.id}`, {method: 'DELETE'}); current = null; history.replaceState(null, '', '#'); await load(); }
    catch (e) { $('#perr').textContent = e.message; }
  };
  pane.querySelectorAll('.rm').forEach(b => b.onclick = async () => {
    try { await api(`/api/folders/${f.id}/items/${encodeURIComponent(b.dataset.s)}`, {method: 'DELETE'}); await load(f.id); }
    catch (e) { $('#perr').textContent = e.message; }
  });
  pane.querySelectorAll('.move').forEach(s => s.onchange = async () => {
    if (!s.value) return;
    try { await api(`/api/folders/${f.id}/items/${encodeURIComponent(s.dataset.s)}/move`, {method: 'POST', json: {to: +s.value}}); await load(f.id); }
    catch (e) { $('#perr').textContent = e.message; }
  });
  loadQuotes();
}

async function loadQuotes() {
  if (!current) return;
  const want = current.items.map(i => i.symbol).filter(s => quotes[s] === undefined);
  if (!want.length) return;
  try { Object.assign(quotes, await api('/api/quotes?symbols=' + encodeURIComponent(want.join(',')))); }
  catch (e) { want.forEach(s => quotes[s] = null); }
  renderPane();
}

function openDialog(f) {
  editing = f || null;
  $('#dlgt').textContent = f ? t('Rename folder') : t('New folder');
  $('#fname').value = f ? f.name : ''; $('#fkind').innerHTML = kindOptions(f ? f.kind : 'stocks');
  $('#dlgerr').textContent = ''; $('#dlg').showModal(); $('#fname').focus();
}
async function createFolder(name, kind) {
  try { const r = await api('/api/folders', {method: 'POST', json: {name, kind}}); history.replaceState(null, '', '#' + r.id); await load(r.id); }
  catch (e) { alert(e.message); }
}

document.addEventListener('DOMContentLoaded', () => {
  $('#newf').onclick = () => openDialog(null);
  $('#dlgcancel').onclick = () => $('#dlg').close();
  $('#dlgf').onsubmit = async e => {
    e.preventDefault();
    const name = $('#fname').value.trim(), kind = $('#fkind').value;
    try {
      if (editing) { await api(`/api/folders/${editing.id}`, {method: 'PATCH', json: {name, kind}}); $('#dlg').close(); await load(editing.id); }
      else { const r = await api('/api/folders', {method: 'POST', json: {name, kind}}); $('#dlg').close();
        history.replaceState(null, '', '#' + r.id); await load(r.id); }
    } catch (err) { $('#dlgerr').textContent = err.message; }
  };
  load();
});
