// #maps: heatmap (rows = maps, columns = versions oldest -> newest), rating/offset toggle,
// tap a map for its rating across versions next to the overall rating.
import { api, h, fmtInt, fmtSigned, wdl, stateBlock } from '../lib.js';
import { chartsAvailable, noChartNote, tokens, baseOptions } from '../charts.js';

let mode = 'rating';     // 'rating' | 'offset'
let selectedMap = null;  // map name with the detail chart open
let scrollToDetail = false;

const games = (c) => (c.wins || 0) + (c.draws || 0) + (c.losses || 0);

// Offset colour: diverging, grey at 0, full pole at |offset| >= scaleMax.
function cellColour(offset, scaleMax) {
  if (offset === null || offset === undefined) return null;
  const p = Math.min(1, Math.abs(offset) / scaleMax);
  if (p < 0.02) return 'var(--div-mid)';
  const pole = offset > 0 ? 'var(--div-pos)' : 'var(--div-neg)';
  return `color-mix(in oklab, ${pole} ${Math.round(p * 100)}%, var(--div-mid))`;
}

// Overall rating per version, recovered from any cell: overall = rating - offset.
function overallByVersion(data) {
  const out = new Map();
  for (const m of data.maps) {
    for (const [sid, c] of Object.entries(data.cells[m] || {})) {
      if (!out.has(sid) && c.rating != null && c.offset != null) out.set(sid, c.rating - c.offset);
    }
  }
  return out;
}

export async function render(ctx) {
  ctx.loading('Loading map ratings');
  const data = await api('/api/maps');
  if (!ctx.isCurrent()) return;
  data.versions = data.versions || [];
  data.maps = data.maps || [];
  data.cells = data.cells || {};
  paint(ctx, data, null);
}

// Toggle and map taps repaint from the data already loaded, keeping the table's scroll position.
function paint(ctx, data, keepScroll) {
  const repaint = () => paint(ctx, data, wrap.scrollLeft);

  const head = [
    h('h1', null, 'Maps'),
    h('p', { class: 'lede' }, 'Rating on each map for every version. Colour shows how far the map sits above or below that version’s overall rating.'),
  ];
  if (!data.versions.length || !data.maps.length) {
    ctx.commit(...head, stateBlock('empty', 'No map ratings yet', 'Per-map ratings appear once a version has played ladder games and a sync has run.'));
    return;
  }
  if (selectedMap && !data.maps.includes(selectedMap)) selectedMap = null;

  // scale from cells that actually played, rounded up to 25, at least 25
  let maxAbs = 0;
  for (const m of data.maps) for (const c of Object.values(data.cells[m] || {})) {
    if (games(c) > 0 && c.offset != null) maxAbs = Math.max(maxAbs, Math.abs(c.offset));
  }
  const scaleMax = Math.max(25, Math.ceil(maxAbs / 25) * 25);

  const toggle = h('div', { class: 'seg', role: 'group', 'aria-label': 'Cell value' },
    ['rating', 'offset'].map((m) => h('button', {
      type: 'button', 'aria-pressed': String(mode === m),
      onclick: () => { if (mode !== m) { mode = m; repaint(); } },
    }, m === 'rating' ? 'Rating' : 'Vs overall')));

  const legend = h('div', { class: 'heat-legend' },
    h('span', { class: 'heat-scale' },
      h('span', { class: 'num' }, fmtSigned(-scaleMax)), h('span', { class: 'bar', 'aria-hidden': 'true' }), h('span', { class: 'num' }, fmtSigned(scaleMax)),
      h('span', null, 'vs version overall')),
    h('span', { class: 'key' }, h('span', { class: 'sw dim', 'aria-hidden': 'true' }), 'Faded: no games on this map, rating carried over from the previous version'),
    h('span', { class: 'key' }, h('span', { class: 'sw none', 'aria-hidden': 'true' }), 'Blank: the ladder has no rating for this map and version'));

  const newestId = String(data.versions[data.versions.length - 1].id);
  const table = h('table', { class: 'heat' },
    h('thead', null, h('tr', null,
      h('th', { scope: 'col', class: 'sticky-col' }, h('span', { class: 'sr-only' }, 'Map')),
      data.versions.map((v) => h('th', { scope: 'col', class: String(v.id) === newestId ? 'newest' : null }, v.name)))),
    h('tbody', null, data.maps.map((m) => {
      const row = data.cells[m] || {};
      const open = m === selectedMap;
      return h('tr', { class: open ? 'selected' : null },
        h('th', { scope: 'row', class: 'sticky-col' },
          h('button', {
            class: 'map-btn', type: 'button', 'aria-expanded': String(open), title: m,
            onclick: () => { selectedMap = open ? null : m; scrollToDetail = !open; repaint(); },
          }, m)),
        data.versions.map((v) => {
          const c = row[String(v.id)];
          if (!c) return h('td', { class: 'cell none', title: `${v.name}, ${m}: no rating` }, '');
          const played = games(c);
          const text = mode === 'rating' ? fmtInt(c.rating) : fmtSigned(c.offset);
          const tip = `${v.name}, ${m}: rating ${fmtInt(c.rating)} (${fmtSigned(c.offset)} vs overall), ` +
            (played ? `${wdl(c.wins, c.draws, c.losses)} W–D–L` : 'no games, rating carried over');
          return h('td', {
            class: `cell${played ? '' : ' dim'}`,
            title: tip,
            'aria-label': tip,
            style: { background: cellColour(c.offset, scaleMax) },
          }, text);
        }));
    })));
  const wrap = h('div', { class: 'table-wrap' }, table);

  const detail = selectedMap ? mapDetail(selectedMap, data) : null;
  if (!ctx.commit(...head, h('div', { class: 'heat-tools' }, toggle, legend), wrap, detail ? detail.node : null)) return;

  // newest versions are on the right: start scrolled there on narrow screens
  wrap.scrollLeft = keepScroll ?? wrap.scrollWidth;
  if (detail) {
    detail.draw(ctx);
    if (scrollToDetail) detail.node.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
    scrollToDetail = false;
  }
}

function mapDetail(map, data) {
  const overall = overallByVersion(data);
  const row = data.cells[map] || {};
  const labels = data.versions.map((v) => v.name);
  const mapVals = data.versions.map((v) => { const c = row[String(v.id)]; return c && c.rating != null ? c.rating : null; });
  const playedFlags = data.versions.map((v) => { const c = row[String(v.id)]; return !!c && games(c) > 0; });
  const overallVals = data.versions.map((v) => overall.get(String(v.id)) ?? null);

  const canvas = chartsAvailable() ? h('canvas', { role: 'img', 'aria-label': `Rating on ${map} and overall rating across versions` }) : null;
  const node = h('section', { class: 'section map-detail', 'aria-label': `${map} across versions` },
    h('div', { class: 'map-detail-head' },
      h('h2', null, map),
      h('button', { class: 'btn', type: 'button', onclick: () => { selectedMap = null; node.remove(); document.querySelector('tr.selected')?.classList.remove('selected'); } }, 'Close')),
    canvas ? h('div', { class: 'chart-box short' }, canvas) : noChartNote(),
    h('ul', { class: 'legend', style: { marginTop: '10px' } },
      h('li', { class: 'us' }, h('span', { class: 'swatch', style: { background: tokens().series[0] } }), map),
      h('li', { style: { paddingRight: '12px' } }, h('span', { class: 'swatch', style: { background: tokens().muted } }), 'Overall rating')),
    h('p', { class: 'chart-note' }, 'Hollow points: no games on this map in that version, so the rating was carried over.'));

  const draw = (ctx) => {
    if (!canvas) return;
    const t = tokens();
    const opts = baseOptions(t);
    opts.interaction = { mode: 'index', intersect: false };
    opts.plugins.tooltip.callbacks = {
      label: (item) => ` ${item.dataset.label}  ${fmtInt(item.parsed.y)}`,
      afterBody: (items) => {
        const i = items[0] && items[0].dataIndex;
        const c = i != null ? row[String(data.versions[i].id)] : null;
        if (!c) return 'No rating on this map';
        return games(c) ? `${wdl(c.wins, c.draws, c.losses)} W–D–L` : 'No games, carried over';
      },
    };
    ctx.track(new window.Chart(canvas, {
      type: 'line',
      data: {
        labels,
        datasets: [
          {
            label: map, data: mapVals, borderColor: t.series[0], backgroundColor: t.series[0], borderWidth: 2,
            pointRadius: 4, pointHoverRadius: 6, pointBorderWidth: 2,
            pointBackgroundColor: playedFlags.map((p) => (p ? t.series[0] : t.surface)),
            spanGaps: false,
          },
          {
            label: 'Overall', data: overallVals, borderColor: t.muted, backgroundColor: t.muted, borderWidth: 2,
            pointRadius: 0, pointHoverRadius: 4, spanGaps: true,
          },
        ],
      },
      options: opts,
    }));
  };
  return { node, draw };
}
