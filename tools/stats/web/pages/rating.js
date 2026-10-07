// #rating: Elo over time (us bold, top-5 + picked teams thin), version markers, version table.
import { api, h, fmtInt, fmtSigned, signClass, fmtDate, fmtDateTime, toTime, wdl, stateBlock } from '../lib.js';
import { chartsAvailable, noChartNote, tokens, baseOptions, versionMarkers, fmtTick } from '../charts.js';

const MAX_OVERLAYS = 7; // categorical slots 2..8; slot 1 is ours

// Page state kept across visits (in memory only).
const picked = new Map();   // team id -> name, added with the picker
const removed = new Set();  // top-5 team ids the user took off the chart
const slotOf = new Map();   // team id -> categorical slot index 1..7, stable while shown

function assignSlots(ids) {
  for (const id of [...slotOf.keys()]) if (!ids.includes(id)) slotOf.delete(id);
  for (const id of ids) {
    if (slotOf.has(id)) continue;
    const used = new Set(slotOf.values());
    for (let s = 1; s <= MAX_OVERLAYS; s++) if (!used.has(s)) { slotOf.set(id, s); break; }
  }
}

function points(history) {
  return (history || [])
    .map((p) => ({ x: toTime(p.date), y: p.elo }))
    .filter((p) => !Number.isNaN(p.x) && p.y !== null && p.y !== undefined)
    .sort((a, b) => a.x - b.x);
}

export async function render(ctx) {
  ctx.loading('Loading rating history');
  const [data, teams] = await Promise.all([
    api('/api/rating?top=5'),
    api('/api/teams').catch(() => null), // picker is optional; the chart still renders without it
  ]);
  const pickedIds = [...picked.keys()];
  const pickedHist = await Promise.all(pickedIds.map((id) =>
    api(`/api/team/${id}/history`).catch(() => ({ id, name: picked.get(id), history: [], failed: true }))));
  if (!ctx.isCurrent()) return;

  const us = data.team || {};
  const others = (data.others || []).filter((o) => o.id !== us.id && !removed.has(o.id));
  const overlays = [...others];
  for (const t of pickedHist) if (!overlays.some((o) => o.id === t.id)) overlays.push(t);
  overlays.splice(MAX_OVERLAYS);
  assignSlots(overlays.map((o) => o.id));

  const versions = [...(data.versions || [])].sort((a, b) => toTime(b.uploaded_at) - toTime(a.uploaded_at));
  const ourPoints = points(us.history);

  const head = [
    h('h1', null, 'Rating'),
    h('p', { class: 'lede' }, 'Elo after every ladder update. Dashed lines mark when each version was uploaded.'),
  ];

  // ---- chart section ----
  const section = h('section', { class: 'section', 'aria-label': 'Elo over time' });
  let canvas = null;
  if (!ourPoints.length && !overlays.some((o) => points(o.history).length)) {
    section.append(stateBlock('empty', 'No rating history yet', 'It appears after the first successful sync with the ladder.'));
  } else if (!chartsAvailable()) {
    section.append(noChartNote());
  } else {
    canvas = h('canvas', { role: 'img', 'aria-label': `Elo over time for ${us.name || 'our team'} and ${overlays.length} other teams` });
    section.append(h('div', { class: 'chart-box' }, canvas));
  }

  // legend doubles as the readable view: every shown team with its current Elo
  const t = tokens();
  const legend = h('ul', { class: 'legend', 'aria-label': 'Teams on the chart' },
    h('li', { class: 'us' },
      h('span', { class: 'swatch', style: { background: t.series[0] } }),
      h('span', { class: 'lname' }, us.name || 'Us'),
      h('span', { class: 'lelo num' }, fmtInt(us.elo))),
    overlays.map((o) => h('li', null,
      h('span', { class: 'swatch', style: { background: t.series[slotOf.get(o.id)] } }),
      h('span', { class: 'lname' }, o.name || `Team ${o.id}`),
      h('span', { class: 'lelo num' }, o.failed ? 'no data' : fmtInt(o.elo ?? lastElo(o.history))),
      h('button', { type: 'button', 'aria-label': `Remove ${o.name} from the chart`, onclick: () => removeTeam(o.id, ctx) }, '×'))));

  section.append(h('div', { style: { marginTop: '12px' } }, legend), picker(teams, us, overlays, ctx));

  // ---- version table ----
  const table = versions.length
    ? h('div', { class: 'table-wrap' }, h('table', null,
      h('thead', null, h('tr', null,
        h('th', { scope: 'col', class: 'sticky-col' }, 'Version'),
        h('th', { scope: 'col' }, 'Uploaded'),
        h('th', { scope: 'col', class: 'r' }, 'Rating'),
        h('th', { scope: 'col', class: 'r' }, 'Change'),
        h('th', { scope: 'col', class: 'r' }, 'W–D–L'))),
      h('tbody', null, versions.map((v) => h('tr', null,
        h('th', { scope: 'row', class: 'sticky-col' }, v.name),
        h('td', { title: fmtDateTime(v.uploaded_at) }, fmtDate(v.uploaded_at)),
        h('td', { class: 'r num' }, fmtInt(v.rating)),
        h('td', { class: `r num ${signClass(v.delta)}` }, fmtSigned(v.delta)),
        h('td', { class: 'r num' }, wdl(v.wins, v.draws, v.losses)))))))
    : stateBlock('empty', 'No versions yet', 'Uploaded versions show up here after a sync.');

  if (!ctx.commit(...head, section, h('h2', null, 'Versions'), table)) return;

  if (canvas) {
    const datasets = [
      ...overlays.map((o) => ({
        label: o.name || `Team ${o.id}`,
        data: points(o.history),
        borderColor: t.series[slotOf.get(o.id)],
        backgroundColor: t.series[slotOf.get(o.id)],
        borderWidth: 1.5,
        pointRadius: 0,
        pointHoverRadius: 4,
        order: 2,
      })),
      {
        label: us.name || 'Us',
        data: ourPoints,
        borderColor: t.series[0],
        backgroundColor: t.series[0],
        borderWidth: 3,
        pointRadius: 0,
        pointHoverRadius: 5,
        order: 1,
      },
    ];
    const opts = baseOptions(t);
    opts.scales.x.type = 'linear';
    opts.scales.x.ticks.callback = fmtTick;
    opts.scales.x.ticks.maxTicksLimit = 6;
    opts.plugins.tooltip.callbacks = {
      title: (items) => items.length ? fmtDate(new Date(items[0].parsed.x).toISOString()) : '',
      label: (item) => ` ${item.dataset.label}  ${fmtInt(item.parsed.y)}`,
    };
    opts.plugins.tooltip.itemSort = (a, b) => b.parsed.y - a.parsed.y;
    opts.plugins.versionMarkers = {
      markers: versions.map((v) => ({ t: toTime(v.uploaded_at), label: v.name })).filter((m) => !Number.isNaN(m.t)),
      color: t.marker,
      labelColor: t.ink2,
      font: t.fontNum,
    };
    opts.layout = { padding: { top: 4 } };
    ctx.track(new window.Chart(canvas, { type: 'line', data: { datasets }, options: opts, plugins: [versionMarkers] }));
  }
}

function lastElo(history) {
  const p = points(history);
  return p.length ? p[p.length - 1].y : null;
}

function removeTeam(id, ctx) {
  picked.delete(id);
  removed.add(id);
  ctx.rerender();
}

// Searchable team picker (datalist). Options read "Name (#rank)" so equal names stay distinct.
function picker(teams, us, overlays, ctx) {
  if (!teams) return h('p', { class: 'hint' }, 'The team list did not load, so other teams cannot be added right now.');
  const full = overlays.length >= MAX_OVERLAYS;
  const shown = new Set([us.id, ...overlays.map((o) => o.id)]);
  const byLabel = new Map();
  const listId = 'team-options';
  const options = teams
    .filter((tm) => !shown.has(tm.id))
    .sort((a, b) => (a.rank ?? 1e9) - (b.rank ?? 1e9))
    .map((tm) => {
      const label = tm.rank != null ? `${tm.name} (#${tm.rank})` : `${tm.name} (id ${tm.id})`;
      byLabel.set(label.toLowerCase(), tm);
      return h('option', { value: label });
    });
  const input = h('input', {
    type: 'text', list: listId, placeholder: 'Add a team to compare', 'aria-label': 'Team to add', disabled: full, autocomplete: 'off',
  });
  const note = h('p', { class: 'hint', 'aria-live': 'polite' },
    full ? `Up to ${MAX_OVERLAYS} other teams fit on the chart. Remove one to add another.` : '');
  const add = () => {
    const raw = input.value.trim().toLowerCase();
    if (!raw) return;
    let tm = byLabel.get(raw);
    if (!tm) {
      const exact = teams.filter((x) => (x.name || '').toLowerCase() === raw && !shown.has(x.id));
      if (exact.length === 1) tm = exact[0];
    }
    if (!tm) { note.textContent = 'Pick a team from the list.'; return; }
    picked.set(tm.id, tm.name);
    removed.delete(tm.id);
    ctx.rerender();
  };
  input.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); add(); } });
  input.addEventListener('change', () => { if (byLabel.has(input.value.trim().toLowerCase())) add(); });
  return h('div', null,
    h('div', { class: 'picker' }, input, h('datalist', { id: listId }, options),
      h('button', { class: 'btn', type: 'button', onclick: add, disabled: full }, 'Add team')),
    note);
}
