// Analyze page: pick the data (Yahoo ticker, sample, CSV), run /api/analyze, show the results.
let source = 'yahoo', ticker = null, result = null, folders = [];

function setSource(s) {
  source = s;
  document.querySelectorAll('#src button').forEach(b => b.classList.toggle('on', b.dataset.s === s));
  $('#yahoo').style.display = s === 'yahoo' ? '' : 'none';
  $('#picked').style.display = s === 'yahoo' ? '' : 'none';
  $('#upload').style.display = s === 'upload' ? '' : 'none';
  $('#srchint').innerHTML = s === 'yahoo'
    ? t('Prices from Yahoo Finance (delayed). Intraday candles: Yahoo keeps 5–30 minute candles for 60 days and hourly ones for 2 years.')
    : s === 'sample' ? t('Sample: VN30 index futures, 5-minute candles (comes with the library).')
    : t('A CSV with Open, High, Low and Close columns (any case); Date/Time optional; Binance millisecond timestamps work.') +
      ' ' + t('Example') + ': <a href="/sample.csv" download>sample.csv</a>. ' + t('Up to 8 MB.');
}
function pickTicker(q) {
  ticker = q;
  $('#picked').innerHTML = `<span class="picked">✔ <b>${esc(q.symbol)}</b> ${esc(q.name || '')}
    <span class="muted">${esc([q.type, q.exchange].filter(Boolean).join(' · '))}</span></span>`;
}

async function run() {
  $('#err').textContent = ''; $('#wlmsg').textContent = '';
  const p = new URLSearchParams({source, kind: $('#kind').value, last: $('#last').value});
  let body;
  if (source === 'yahoo') {
    if (!ticker) { $('#err').textContent = t('Search a ticker and choose it from the list first.'); $('#q').focus(); return; }
    p.set('symbol', ticker.symbol); p.set('period', $('#period').value); p.set('interval', $('#interval').value);
  } else if (source === 'upload') {
    const f = $('#file').files[0];
    if (!f) { $('#err').textContent = t('Choose a CSV file first.'); return; }
    if (f.size > 8 * 1024 * 1024) { $('#err').textContent = t('The file is larger than 8 MB: keep only the rows you need.'); return; }
    body = f;
  }
  $('#go').disabled = true; $('#go').textContent = t('Working…');
  try {
    result = await api('/api/analyze?' + p, {method: 'POST', body});
    showHead(p); $('#out').style.display = ''; Results.show(result);
    if (source === 'yahoo') history.replaceState(null, '', '/?' + new URLSearchParams({symbol: ticker.symbol,
      name: ticker.name || '', period: $('#period').value, interval: $('#interval').value}));
  } catch (e) { $('#err').textContent = e.message; }
  finally { $('#go').disabled = false; $('#go').textContent = t('Find patterns'); }
}

function showHead(p) {
  const info = result.info || {}, c = result.candles, lastC = c[c.length - 1], prev = c[c.length - 2];
  $('#hsym').textContent = info.symbol || t('Your file');
  $('#hname').textContent = info.name && info.name !== info.symbol ? info.name : '';
  const ch = prev ? (lastC[4] - prev[4]) / prev[4] * 100 : null;
  const parts = [info.exchange, info.interval && t('{interval} candles', {interval: info.interval})].filter(Boolean).map(esc);
  parts.push(`${t('last close')} <b>${fmt(lastC[4])}</b> ${esc(info.currency || '')} ` +
             `<span class="${ch >= 0 ? 'pos' : 'neg'}">${pct(ch)}</span>`, esc(lastC[0]));
  $('#hmeta').innerHTML = parts.join(' · ');
  const yahoo = source === 'yahoo';
  $('#wladd').style.display = yahoo ? '' : 'none';
  $('#dlseries').style.display = yahoo ? '' : 'none';
  if (yahoo) {
    $('#dlseries').href = '/api/series.csv?' + new URLSearchParams({symbol: p.get('symbol'), period: p.get('period'), interval: p.get('interval')});
    loadFolders();
  }
}

async function loadFolders() {
  try { folders = (await api('/api/folders')).folders; } catch (e) { folders = []; }
  const has = f => f.items.some(i => i.symbol === ticker.symbol);
  $('#wlfolder').innerHTML = folders.map(f => `<option value="${f.id}">${kindIcon(f.kind)} ${esc(f.name)}${has(f) ? ' ✓' : ''}</option>`).join('')
    + '<option value="new">＋ ' + t('New folder…') + '</option>';
  const guess = folders.find(f => !has(f) && f.kind === guessKind(ticker.type));
  if (guess) $('#wlfolder').value = guess.id;
}
function guessKind(type) {
  const t = (type || '').toLowerCase();
  return t.includes('etf') ? 'etf' : t.includes('crypto') ? 'crypto' : t.includes('currency') ? 'forex' :
    t.includes('index') ? 'index' : t.includes('future') ? 'futures' : t.includes('fund') ? 'funds' : 'stocks';
}
async function addToWatchlist() {
  $('#wlmsg').textContent = ''; $('#err').textContent = '';
  let id = $('#wlfolder').value;
  try {
    if (id === 'new') {
      const kind = guessKind(ticker.type), name = prompt(t('Name of the new folder:'), kindLabel(kind).replace(/^\S+\s/, ''));
      if (!name) return;
      id = (await api('/api/folders', {method: 'POST', json: {name, kind}})).id;
    }
    const r = await api(`/api/folders/${id}/items`, {method: 'POST', json: ticker});
    await loadFolders(); $('#wlfolder').value = id;
    const f = folders.find(x => x.id == id);
    const link = `<a href="/watchlists#${id}">${esc(f ? f.name : t('the folder'))}</a>`, symbol = esc(ticker.symbol);
    $('#wlmsg').innerHTML = r.added ? '⭐ ' + t('{symbol} added to {folder}.', {symbol, folder: link})
      : t('{symbol} was already in {folder}.', {symbol, folder: link});
  } catch (e) { $('#err').textContent = e.message; }
}

document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('#src button').forEach(b => b.onclick = () => setSource(b.dataset.s));
  tickerSearch($('#q'), $('#qr'), pickTicker);
  $('#f').onsubmit = e => { e.preventDefault(); run(); };
  $('#wlbtn').onclick = addToWatchlist;
  $('#dlpat').onclick = () => {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([Results.patternsCsv()], {type: 'text/csv'}));
    a.download = `${(result.info && result.info.symbol) || 'my-file'}-patterns.csv`; a.click(); URL.revokeObjectURL(a.href);
  };
  // Opened from a watchlist (or a shared link): /?symbol=ENI.MI&name=Eni&period=1y&interval=1d
  const u = new URLSearchParams(location.search);
  if (u.get('symbol')) {
    pickTicker({symbol: u.get('symbol').toUpperCase(), name: u.get('name') || '', type: u.get('type') || '', exchange: u.get('exchange') || ''});
    if (u.get('period')) $('#period').value = u.get('period');
    if (u.get('interval')) $('#interval').value = u.get('interval');
    run();
  }
});
