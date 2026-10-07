// Shared helpers: fetch wrapper, DOM builder, formatting, state messages.

export class ApiError extends Error {}

// GET (or POST) JSON. Network failure, non-2xx and non-JSON bodies all become ApiError with a
// message that can be shown as-is.
export async function api(path, options = {}) {
  let res;
  try {
    res = await fetch(path, { headers: { Accept: 'application/json' }, cache: 'no-store', ...options });
  } catch {
    throw new ApiError("Can't reach the stats server. Check that it is running and that this device is on the tailnet.");
  }
  let body = null;
  try { body = await res.json(); } catch { /* handled below */ }
  if (!res.ok) {
    const why = body && body.error ? body.error : `HTTP ${res.status}`;
    const err = new ApiError(`The server refused the request: ${why}.`);
    err.status = res.status;
    throw err;
  }
  if (body === null) throw new ApiError('The server answered with something that is not JSON.');
  return body;
}

// h('div', {class: 'x', onclick: fn}, child, 'text', [more]) -> element. null/false children are skipped.
export function h(tag, attrs, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (k === 'class') el.className = v;
    else if (k === 'style' && typeof v === 'object') Object.assign(el.style, v);
    else if (k === 'dataset') Object.assign(el.dataset, v);
    else el.setAttribute(k, v === true ? '' : v);
  }
  append(el, children);
  return el;
}

function append(el, children) {
  for (const c of children) {
    if (c === null || c === undefined || c === false) continue;
    if (Array.isArray(c)) append(el, c);
    else el.append(c instanceof Node ? c : String(c));
  }
}

export function toTime(iso) {
  if (!iso) return NaN;
  return Date.parse(iso);
}

const dateFmt = new Intl.DateTimeFormat(undefined, { day: 'numeric', month: 'short' });
const dateYearFmt = new Intl.DateTimeFormat(undefined, { day: 'numeric', month: 'short', year: 'numeric' });
const dateTimeFmt = new Intl.DateTimeFormat(undefined, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });

// "7 Oct" (adds the year when it is not this year). Missing or bad dates -> em dash.
export function fmtDate(iso) {
  const t = toTime(iso);
  if (Number.isNaN(t)) return '—';
  const d = new Date(t);
  return (d.getFullYear() === new Date().getFullYear() ? dateFmt : dateYearFmt).format(d);
}

export function fmtDateTime(iso) {
  const t = toTime(iso);
  return Number.isNaN(t) ? '—' : dateTimeFmt.format(new Date(t));
}

// "just now", "4 min ago", "3 h ago", "2 days ago". Future times (clock skew) read as "just now".
export function timeAgo(iso) {
  const t = toTime(iso);
  if (Number.isNaN(t)) return null;
  const s = Math.max(0, (Date.now() - t) / 1000);
  if (s < 45) return 'just now';
  if (s < 3600) return `${Math.round(s / 60)} min ago`;
  if (s < 86400) return `${Math.round(s / 3600)} h ago`;
  const d = Math.round(s / 86400);
  return `${d} day${d === 1 ? '' : 's'} ago`;
}

export function fmtInt(n) {
  return n === null || n === undefined || Number.isNaN(Number(n)) ? '—' : String(Math.round(Number(n)));
}

// Signed integer with a real minus sign; null -> em dash.
export function fmtSigned(n) {
  if (n === null || n === undefined || Number.isNaN(Number(n))) return '—';
  const r = Math.round(Number(n));
  if (r === 0) return '0';
  return r > 0 ? `+${r}` : `−${Math.abs(r)}`;
}

export function signClass(n) {
  if (n === null || n === undefined) return 'flat';
  const r = Math.round(Number(n));
  return r > 0 ? 'up' : r < 0 ? 'down' : 'flat';
}

export function wdl(w, d, l) {
  return `${w ?? 0}–${d ?? 0}–${l ?? 0}`;
}

// Full-page states. kind: 'loading' | 'error' | 'empty'.
export function stateBlock(kind, title, text, action) {
  return h('div', { class: `state ${kind}`, role: kind === 'error' ? 'alert' : null },
    title && h('h2', null, title),
    text && h('p', null, text),
    action && h('button', { class: 'btn', type: 'button', onclick: action.onclick }, action.label));
}

// Sortable table header cell. sort = {key, dir}; onSort(key) toggles.
export function sortHeader(label, key, sort, onSort, cls = '') {
  const active = sort.key === key;
  return h('th', {
    scope: 'col',
    class: cls,
    'aria-sort': active ? (sort.dir > 0 ? 'ascending' : 'descending') : null,
  }, h('button', { class: 'sort-btn', type: 'button', onclick: () => onSort(key) },
    label, h('span', { class: 'sort-ind', 'aria-hidden': 'true' }, active ? (sort.dir > 0 ? '▲' : '▼') : '')));
}

// Compare with nulls always last regardless of direction.
export function cmp(a, b, dir) {
  const an = a === null || a === undefined || a === '';
  const bn = b === null || b === undefined || b === '';
  if (an && bn) return 0;
  if (an) return 1;
  if (bn) return -1;
  if (typeof a === 'string' || typeof b === 'string') return String(a).localeCompare(String(b)) * dir;
  return (a - b) * dir;
}
