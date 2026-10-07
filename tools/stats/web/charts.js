// Chart.js glue: colours from CSS tokens, shared options, version-marker plugin.
import { h } from './lib.js';

export const chartsAvailable = () => typeof window.Chart === 'function';

// Placeholder when the Chart.js CDN could not load (offline, blocked). Tables still work.
export function noChartNote() {
  return h('p', { class: 'chart-note' }, 'The chart library did not load (no internet?). The tables below still have every number.');
}

export function tokens() {
  const s = getComputedStyle(document.documentElement);
  const v = (name) => s.getPropertyValue(name).trim();
  return {
    ink: v('--ink'), ink2: v('--ink-2'), muted: v('--muted'), line: v('--line'), lineStrong: v('--line-strong'),
    surface: v('--surface'), accent: v('--accent'), marker: v('--marker'),
    series: [1, 2, 3, 4, 5, 6, 7, 8].map((i) => v(`--series-${i}`)),
    font: v('--font'), fontNum: v('--font-num'),
  };
}

// Recessive hairline grid, muted ticks, crosshair tooltip.
export function baseOptions(t) {
  const tick = { color: t.muted, font: { family: t.fontNum, size: 12 } };
  return {
    responsive: true,
    maintainAspectRatio: false,
    animation: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? false : { duration: 250 },
    interaction: { mode: 'nearest', axis: 'x', intersect: false },
    plugins: {
      legend: { display: false },
      tooltip: {
        backgroundColor: t.surface,
        titleColor: t.ink,
        bodyColor: t.ink2,
        borderColor: t.lineStrong,
        borderWidth: 1,
        padding: 10,
        boxPadding: 4,
        usePointStyle: true,
        titleFont: { family: t.font, weight: '600' },
        bodyFont: { family: t.fontNum, size: 13 },
      },
    },
    scales: {
      x: { grid: { color: t.line, drawTicks: false }, border: { color: t.lineStrong }, ticks: { ...tick, padding: 6, maxRotation: 0, autoSkipPadding: 16 } },
      y: { grid: { color: t.line, drawTicks: false }, border: { display: false }, ticks: { ...tick, padding: 6 } },
    },
  };
}

// Dashed vertical line per marker {t, label}; labels run up the line and are skipped when they would
// overlap a newer label (newest versions win the space). Drawn under the data lines.
export const versionMarkers = {
  id: 'versionMarkers',
  beforeDatasetsDraw(chart, _args, opts) {
    const markers = (opts && opts.markers) || [];
    if (!markers.length) return;
    const { ctx, chartArea: { top, bottom, left, right }, scales: { x } } = chart;
    ctx.save();
    ctx.strokeStyle = opts.color;
    ctx.globalAlpha = 0.7;
    ctx.lineWidth = 1;
    ctx.setLineDash([4, 4]);
    ctx.font = `500 11px ${opts.font}`;
    ctx.fillStyle = opts.labelColor;
    ctx.textAlign = 'right';
    ctx.textBaseline = 'bottom';
    let lastLabel = Infinity;
    const sorted = [...markers].sort((a, b) => b.t - a.t);
    for (const m of sorted) {
      const px = Math.round(x.getPixelForValue(m.t)) + 0.5;
      if (!(px >= left && px <= right)) continue;
      ctx.beginPath();
      ctx.moveTo(px, top);
      ctx.lineTo(px, bottom);
      ctx.stroke();
      if (lastLabel - px >= 14 && px - left >= 12) {
        ctx.save();
        ctx.globalAlpha = 1;
        ctx.translate(px - 2, top + 4);
        ctx.rotate(-Math.PI / 2);
        ctx.fillText(m.label, 0, 0);
        ctx.restore();
        lastLabel = px;
      }
    }
    ctx.restore();
  },
};

const tickDate = new Intl.DateTimeFormat(undefined, { day: 'numeric', month: 'short' });
export const fmtTick = (v) => tickDate.format(new Date(v));
