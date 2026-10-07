// App shell: hash router, top bar (status), sync button, page lifecycle.
import { api, timeAgo, fmtInt, stateBlock } from './lib.js';
import * as rating from './pages/rating.js';
import * as maps from './pages/maps.js';
import * as opponents from './pages/opponents.js';

const $ = (id) => document.getElementById(id);
const page = $('page');

// ---------- routing ----------
// #rating (default), #maps, #opponents, #opponent/<id>. Anything else falls back to #rating.
function parseRoute() {
  const hash = location.hash.replace(/^#\/?/, '');
  const [name, arg] = hash.split('/');
  if (name === 'maps') return { tab: 'maps', render: maps.render };
  if (name === 'opponents') return { tab: 'opponents', render: opponents.renderList };
  if (name === 'opponent' && arg && /^\d+$/.test(arg)) {
    return { tab: 'opponents', render: (ctx) => opponents.renderDetail(ctx, Number(arg)) };
  }
  return { tab: 'rating', render: rating.render };
}

let token = 0;
let charts = [];
let lastRouteKey = null;

// Render the current route. refresh=true keeps the old page visible (dimmed) until new data arrives.
function route({ refresh = false } = {}) {
  const r = parseRoute();
  const my = ++token;
  for (const a of document.querySelectorAll('.tabs a')) {
    if (a.dataset.tab === r.tab) a.setAttribute('aria-current', 'page');
    else a.removeAttribute('aria-current');
  }
  const routeKey = location.hash || '#rating';
  const sameRoute = routeKey === lastRouteKey;
  lastRouteKey = routeKey;
  const keepOld = refresh && sameRoute && page.childElementCount > 0;

  const ctx = {
    isCurrent: () => my === token,
    loading(text) {
      if (my !== token) return;
      if (keepOld) { page.classList.add('is-stale'); return; }
      destroyCharts();
      page.replaceChildren(stateBlock('loading', null, text || 'Loading'));
    },
    // Swap in the page's new content. Returns false if the user navigated away meanwhile.
    commit(...nodes) {
      if (my !== token) return false;
      destroyCharts();
      page.classList.remove('is-stale');
      page.replaceChildren(...nodes.filter((n) => n !== null && n !== undefined && n !== false));
      return true;
    },
    error(err, retry) {
      if (my !== token) return;
      destroyCharts();
      page.classList.remove('is-stale');
      page.replaceChildren(stateBlock('error', 'Could not load this page', err.message || String(err),
        { label: 'Try again', onclick: retry || (() => route()) }));
    },
    track(chart) { if (chart) charts.push(chart); return chart; },
    rerender: () => route({ refresh: true }),
  };

  Promise.resolve()
    .then(() => r.render(ctx))
    .catch((err) => { console.error(err); ctx.error(err); });
  if (!refresh && !sameRoute) window.scrollTo(0, 0);
}

function destroyCharts() {
  for (const c of charts) c.destroy();
  charts = [];
}

window.addEventListener('hashchange', () => route());
// Charts read colours from CSS tokens at creation, so a theme switch re-renders the page.
window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => route({ refresh: true }));

// ---------- top bar ----------
let status = null;
let statusError = null;

function paintStatus() {
  const team = status && status.team;
  $('team-name').textContent = team && team.name ? team.name : 'Kaizen';
  $('team-elo').textContent = team && team.elo != null ? fmtInt(team.elo) : '—';
  $('team-rank').textContent = team && team.rank != null ? `#${team.rank}` : '';
  let synced;
  if (statusError) synced = 'Server unreachable';
  else if (!status) synced = 'Connecting';
  else if (status.syncing) synced = 'Syncing';
  else synced = status.last_sync ? `Synced ${timeAgo(status.last_sync)}` : 'Never synced';
  $('synced').textContent = synced;

  const err = status && status.last_error;
  $('err-badge').hidden = !err;
  if (!err && bannerSource === 'status') hideBanner();
  if (err && bannerSource === 'status') $('banner-text').textContent = err;
}

async function loadStatus() {
  try {
    status = await api('/api/status');
    statusError = null;
  } catch (e) {
    statusError = e;
  }
  paintStatus();
  return status;
}

// Banner: shows either the sync error from /api/status (badge tap) or a client-side message.
let bannerSource = null;
function showBanner(text, source) {
  bannerSource = source;
  $('banner-text').textContent = text;
  $('banner').hidden = false;
  $('err-badge').setAttribute('aria-expanded', String(source === 'status'));
}
function hideBanner() {
  bannerSource = null;
  $('banner').hidden = true;
  $('err-badge').setAttribute('aria-expanded', 'false');
}
$('banner-close').addEventListener('click', hideBanner);
$('err-badge').addEventListener('click', () => {
  if (bannerSource === 'status') hideBanner();
  else if (status && status.last_error) showBanner(`Last sync failed: ${status.last_error}`, 'status');
});

// ---------- sync ----------
let syncing = false;
const refreshBtn = $('refresh');

function setSyncing(on) {
  syncing = on;
  refreshBtn.disabled = on;
  refreshBtn.classList.toggle('is-syncing', on);
  refreshBtn.setAttribute('aria-label', on ? 'Syncing' : 'Sync now');
  refreshBtn.querySelector('.refresh-label').textContent = on ? 'Syncing' : 'Sync';
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// Poll /api/status every 2 s until syncing is false. Gives up after 3 failed polls in a row.
async function waitForSync() {
  let failures = 0;
  for (;;) {
    await sleep(2000);
    try {
      status = await api('/api/status');
      statusError = null;
      failures = 0;
      paintStatus();
      if (!status.syncing) return true;
    } catch (e) {
      statusError = e;
      paintStatus();
      if (++failures >= 3) {
        showBanner(`Lost contact with the server while syncing. ${e.message}`, 'client');
        return false;
      }
    }
  }
}

// POST /api/sync ("already syncing" is fine: we just wait for that one), wait, then reload page data.
async function syncNow() {
  if (syncing) return;
  setSyncing(true);
  if (bannerSource === 'client') hideBanner();
  try {
    await api('/api/sync', { method: 'POST' });
    if (status) { status.syncing = true; paintStatus(); }
  } catch (e) {
    setSyncing(false);
    showBanner(`Sync did not start. ${e.message}`, 'client');
    return;
  }
  const done = await waitForSync();
  setSyncing(false);
  if (done) route({ refresh: true });
}
refreshBtn.addEventListener('click', syncNow);

// ---------- start ----------
(async function start() {
  route();
  const st = await loadStatus();
  // The server syncs once at start-up: show it and reload the page when it finishes.
  if (st && st.syncing) {
    setSyncing(true);
    const done = await waitForSync();
    setSyncing(false);
    if (done) route({ refresh: true });
  }
})();

// Keep "synced X ago" fresh; a quiet status poll also picks up syncs started elsewhere.
setInterval(() => { if (!syncing && document.visibilityState === 'visible') loadStatus(); }, 60000);
document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible' && !syncing) loadStatus(); });

if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('sw.js').catch((e) => console.warn('service worker not registered', e));
  });
}
