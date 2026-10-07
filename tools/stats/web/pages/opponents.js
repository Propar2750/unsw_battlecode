// #opponents (table of every opponent) and #opponent/<id> (that opponent's series, map by map).
import { api, h, fmtInt, fmtSigned, signClass, fmtDate, fmtDateTime, toTime, wdl, stateBlock, sortHeader, cmp } from '../lib.js';

// Filters shared by both pages, kept in memory while the app is open.
const filter = { version: 'all', ranked: true };
let sort = { key: 'games', dir: -1 };

const query = () => `version=${encodeURIComponent(filter.version)}&ranked=${filter.ranked ? 1 : 0}`;

// Version list for the select; null when it could not be loaded (the select then offers "All" only).
const loadVersions = () => api('/api/maps').then((d) => d.versions || []).catch(() => null);

// Fall back to "all" when the chosen version no longer exists (e.g. it was hidden). Returns true if reset.
function checkVersion(versions) {
  if (filter.version === 'all' || !versions) return false;
  if (versions.some((v) => String(v.id) === String(filter.version))) return false;
  filter.version = 'all';
  return true;
}

function versionName(v, versions) {
  if (v === null || v === undefined || v === '') return 'before first upload';
  const hit = versions && versions.find((x) => String(x.id) === String(v));
  if (hit) return hit.name;
  return typeof v === 'number' ? `submission ${v}` : String(v);
}

function filters(versions, ctx) {
  const select = h('select', {
    'aria-label': 'Version',
    onchange: (e) => { filter.version = e.target.value; ctx.rerender(); },
  },
  h('option', { value: 'all', selected: filter.version === 'all' }, 'All versions'),
  (versions || []).slice().reverse().map((v) => h('option', { value: String(v.id), selected: String(v.id) === String(filter.version) }, v.name)));
  return h('div', { class: 'filters' },
    h('label', { class: 'field' }, h('span', null, 'Version'), select),
    h('label', { class: 'field' },
      h('input', { type: 'checkbox', checked: filter.ranked, onchange: (e) => { filter.ranked = e.target.checked; ctx.rerender(); } }),
      h('span', null, 'Ranked only')),
    versions ? null : h('span', { class: 'hint' }, 'Version list did not load.'));
}

// ---------- list ----------
export async function renderList(ctx) {
  ctx.loading('Loading opponents');
  const [versions, data] = await Promise.all([loadVersions(), api(`/api/opponents?${query()}`)]);
  if (!ctx.isCurrent()) return;
  if (checkVersion(versions)) { ctx.rerender(); return; }
  paintList(ctx, versions, data);
}

function paintList(ctx, versions, data) {
  const rows = (data.rows || []).map((r) => ({
    ...r,
    games: (r.wins || 0) + (r.draws || 0) + (r.losses || 0),
    last_t: toTime(r.last_met),
  }));
  const cov = data.coverage || { series: 0 };
  const head = [h('h1', null, 'Opponents'), filters(versions, ctx)];

  if (!cov.series || !rows.length) {
    ctx.commit(...head, stateBlock('empty', 'No series for this filter',
      filter.ranked ? 'Try another version, or untick “Ranked only” to include unranked challenges.' : 'Try another version.'));
    return;
  }

  const key = { name: 'name', games: 'games', wdl: 'wins', pct: 'win_pct', elo: 'elo', last: 'last_t' }[sort.key];
  rows.sort((a, b) => cmp(key === 'name' ? (a.name || '').toLowerCase() : a[key], key === 'name' ? (b.name || '').toLowerCase() : b[key], sort.dir)
    || b.games - a.games);
  const onSort = (k) => {
    sort = sort.key === k ? { key: k, dir: -sort.dir } : { key: k, dir: k === 'name' ? 1 : -1 };
    paintList(ctx, versions, data);
  };

  const coverage = h('p', { class: 'coverage' },
    `${cov.series} series from ${fmtDate(cov.first)} to ${fmtDate(cov.last)}. Counts are games; pending games are left out.`);
  const table = h('div', { class: 'table-wrap' }, h('table', null,
    h('thead', null, h('tr', null,
      sortHeader('Team', 'name', sort, onSort, 'sticky-col'),
      sortHeader('Games', 'games', sort, onSort, 'r'),
      sortHeader('W–D–L', 'wdl', sort, onSort, 'r'),
      sortHeader('Win %', 'pct', sort, onSort, 'r'),
      sortHeader('Their Elo', 'elo', sort, onSort, 'r'),
      sortHeader('Last met', 'last', sort, onSort))),
    h('tbody', null, rows.map((r) => h('tr', { class: 'link-row', onclick: (e) => { if (!e.target.closest('a')) location.hash = `#opponent/${r.team_id}`; } },
      h('th', { scope: 'row', class: 'sticky-col' }, h('a', { class: 'name-link', href: `#opponent/${r.team_id}`, title: r.name }, r.name || `Team ${r.team_id}`)),
      h('td', { class: 'r num' }, r.games),
      h('td', { class: 'r num' }, wdl(r.wins, r.draws, r.losses)),
      h('td', { class: 'r num' }, r.win_pct == null ? '—' : Number(r.win_pct).toFixed(1)),
      h('td', { class: 'r num' }, fmtInt(r.elo)),
      h('td', { title: fmtDateTime(r.last_met) }, fmtDate(r.last_met)))))));

  ctx.commit(...head, coverage, table);
}

// ---------- detail ----------
export async function renderDetail(ctx, id) {
  ctx.loading('Loading series');
  const [versions, data] = await Promise.all([
    loadVersions(),
    api(`/api/opponents/${id}?${query()}`).catch((e) => {
      if (e.status === 404) e.message = `No opponent with id ${id} in the stats yet.`;
      throw e;
    }),
  ]);
  if (!ctx.isCurrent()) return;
  if (checkVersion(versions)) { ctx.rerender(); return; }

  const team = data.team || { id };
  const series = [...(data.series || [])].sort((a, b) => toTime(b.requested_at) - toTime(a.requested_at));
  let w = 0, d = 0, l = 0, p = 0;
  for (const s of series) for (const g of s.games || []) {
    if (g.result === 'win') w++; else if (g.result === 'loss') l++; else if (g.result === 'draw') d++; else p++;
  }

  const back = h('a', { class: 'back', href: '#opponents' });
  back.innerHTML = '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M10 3 5 8l5 5" fill="none" stroke="currentColor" '
    + 'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>All opponents';

  const sub = h('p', { class: 'opp-sub' },
    h('span', null, 'Elo ', h('b', null, fmtInt(team.elo))),
    h('span', null, 'Rank ', h('b', null, team.rank != null ? `#${team.rank}` : '—')),
    h('span', null, 'Games ', h('b', null, wdl(w, d, l)), ' W–D–L'),
    p ? h('span', null, h('b', null, p), ' pending') : null);

  const head = [back, h('h1', null, team.name || `Team ${id}`), sub, filters(versions, ctx)];
  if (!series.length) {
    ctx.commit(...head, stateBlock('empty', 'No series for this filter',
      'Change the version or the ranked filter to see more of the history against this team.'));
    return;
  }

  const list = h('ol', { class: 'series-list', reversed: true }, series.map((s) => {
    const change = s.our_elo_change;
    const allDone = (s.games || []).every((g) => g.result !== 'pending');
    return h('li', null,
      h('div', { class: 'series-top' },
        h('span', { class: 'when', title: fmtDateTime(s.requested_at) }, fmtDateTime(s.requested_at)),
        h('span', null, versionName(s.version, versions)),
        s.ranked ? null : h('span', { class: 'tag' }, 'unranked'),
        s.our_elo != null || s.opp_elo != null
          ? h('span', { class: 'num' }, `${fmtInt(s.our_elo)} vs ${fmtInt(s.opp_elo)}`) : null,
        h('span', { class: `delta ${change == null ? 'flat' : signClass(change)}`, title: 'Our Elo change' },
          change != null ? fmtSigned(change) : (!s.ranked ? 'no Elo change' : allDone ? '—' : 'in progress'))),
      h('ul', { class: 'chips', 'aria-label': 'Game results' }, (s.games || []).map((g) => chip(g))));
  }));

  ctx.commit(...head, list);
}

const RESULT = {
  win: ['W', 'win'], loss: ['L', 'loss'], draw: ['D', 'draw'], pending: ['…', 'pending'],
};

function chip(g) {
  const [letter, word] = RESULT[g.result] || RESULT.pending;
  return h('li', { class: `chip ${word}`, title: `${g.map}: ${word}` },
    h('b', { 'aria-hidden': 'true' }, letter),
    h('span', null, g.map || '?'),
    h('span', { class: 'sr-only' }, word));
}
