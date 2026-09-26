// Dump a .replay file to canonical JSON using the OFFICIAL decoder (unswbc 1.1.0 replay viewer).
//
// Usage:
//   node tools/replayview/dev/dump_golden.mjs <in.replay> <out.json|out.json.gz>
//   node tools/replayview/dev/dump_golden.mjs <in.replay>            (prints JSON to stdout)
//
// The decoder code itself lives in official_decoder.js next to this file: verbatim slices of
// extension/dist/webview/webview.js from replay-viewer.vsix shipped with unswbc 1.1.0.
// It is run in a node:vm context with only the globals it needs (no DOM).
//
// The JSON structure is documented in tools/replayview/FORMAT.md and is what
// tools/replayview/decode.py's to_json() must reproduce exactly. Keys are sorted at every level.
// Nothing is invented: every value comes from the official decoder's output (Pf) or its
// reconstruction of per-round state (So.roundAt). The only derived things are
//   - portal "id": the numeric portal id from the EDGE lines of the map text (the JS keeps the
//     portals in ascending-id order but drops the id itself),
//   - renaming to snake_case, points as [x, y], and enums spelled as the capnp schema names them.
//
// Development-time only. Python never runs this.

import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import zlib from 'node:zlib';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const DECODER_VERSION = 'unswbc 1.1.0 / battledragon-replay-viewer 1.1.0';

function loadDecoder() {
  const code = fs.readFileSync(path.join(HERE, 'official_decoder.js'), 'utf8') +
    '\n;globalThis.__official={Pf,Mf,So,Da,ka};';
  const ctx = { TextEncoder, TextDecoder, DataView, ArrayBuffer, Uint8Array, BigInt, console };
  vm.createContext(ctx);
  vm.runInContext(code, ctx);
  return ctx.__official;
}

const OFF = loadDecoder();

// JS death-reason letters (ka) -> capnp enum DragonDeathReason names.
const REASON = {
  [OFF.ka.HitWall]: 'hit_wall',
  [OFF.ka.HitSelf]: 'hit_self',
  [OFF.ka.HitOtherBody]: 'hit_other_body',
  [OFF.ka.HitHeadToHead]: 'hit_head_to_head',
  [OFF.ka.NoValidAction]: 'no_valid_action',
};
const END_REASON = { teamEliminated: 'team_eliminated', roundLimit: 'round_limit' };
const SHAPE = { 0: 'line', 1: 'dot' };

const pt = (p) => [p.x, p.y];
const edge = (e) => ({ x: e.x, y: e.y, side: e.side });

function event(e) {
  switch (e.type) {
    case 'roundStart': return { type: 'round_start', round: e.round };
    case 'turnStart': return { type: 'turn_start', id: e.id };
    case 'pearlCountdown': return { type: 'pearl_countdown', tile: pt(e.tile), countdown: e.countdown };
    case 'tileChange': return { type: 'tile_change', tile: pt(e.tile), has_pearl: e.hasPearl };
    case 'dragonAction': {
      let action = null;
      if (e.action) {
        if (e.action.kind === 'move') action = { kind: 'move', steps: [...e.action.steps] };
        else if (e.action.kind === 'split') action = { kind: 'split', child_segment_count: e.action.childSegmentCount };
        else action = { kind: 'suicide' };
      }
      return {
        type: 'dragon_action', id: e.id, action,
        instructions: e.instructions ? { count: e.instructions.count, exceeded: e.instructions.exceeded } : null,
        tle: e.tle === true,
      };
    }
    case 'engineLog': return { type: 'engine_log', id: e.id, text: e.text };
    case 'dragonLog': return { type: 'dragon_log', id: e.id, text: e.text };
    case 'dragonIndicator': return { type: 'dragon_indicator', id: e.id, text: e.text };
    case 'debugDraw': return {
      type: 'debug_draw', id: e.id,
      draw: { shape: SHAPE[e.draw.shape], from: pt(e.draw.from), to: pt(e.draw.to),
              red: e.draw.red, green: e.draw.green, blue: e.draw.blue },
    };
    case 'dragonUpdate': return { type: 'dragon_update', id: e.id, facing: e.facing, head: pt(e.head), tail: pt(e.tail) };
    case 'dragonSplit': return {
      type: 'dragon_split', parent_id: e.parentId, child_id: e.childId, team: e.team,
      child_facing: e.childFacing, parent_body: e.parentBody.map(pt), child_body: e.childBody.map(pt),
    };
    case 'dragonDeath': return { type: 'dragon_death', id: e.id, reason: REASON[e.reason] };
    case 'sonarPing': return {
      type: 'sonar_ping', sender_id: e.senderId, direction: e.direction, value: String(e.value),
      origin: pt(e.origin), end: pt(e.end),
      hit_id: e.hitId === undefined ? null : e.hitId, hit_kind: e.hitKind === undefined ? null : e.hitKind,
    };
    default: throw new Error(`unknown event type ${e.type}`);
  }
}

function dragon(d) {
  return { id: d.id, team: d.team, facing: d.facing, body: d.body.map(pt) };
}

function state(roundState) {
  const dragons = [...roundState.bodies.dragons.values()].map(dragon).sort((a, b) => a.id - b.id);
  const m = roundState.map;
  const pearls = [];
  for (let y = 0; y < m.height; y++)
    for (let x = 0; x < m.width; x++)
      if (m.tiles[y * m.width + x] === OFF.Da.Pearl) pearls.push([x, y]);
  return { dragons, pearls };
}

function portalIds(mapText) {
  const ids = new Set();
  for (const raw of mapText.split('\n')) {
    const f = raw.replace(/\r$/, '').trim().split(/\s+/);
    if (f[0] === 'END') break;
    if (f[0] === 'EDGE' && Number(f[2]) === 2) ids.add(Number(f[3]));
  }
  return [...ids].sort((a, b) => a - b);
}

function mapInfo(sm, text) {
  const pearl_respawn = [];
  sm.pearlRespawn.forEach((r, i) => {
    if (r.minRounds !== 0 || r.maxRounds !== 0) {
      const { x, y } = sm.indexToLocation(i);
      pearl_respawn.push({ x, y, min_rounds: r.minRounds, max_rounds: r.maxRounds });
    }
  });
  const ids = portalIds(text);
  // kelpEdges() lives on the Va board; build one from the static map.
  const board = OFF.So.fromMapText(text).roundAt(0).map;
  return {
    width: sm.width, height: sm.height,
    name: sm.mapName ?? null, symmetry: sm.symmetry ?? null, unit_limit: sm.unitLimit ?? null,
    pearl_respawn,
    kelp_edges: board.kelpEdges().map(edge),
    portals: sm.portals.map((ends, i) => ({ id: ids[i], label: sm.portalLabels[i], ends: ends.map(edge) })),
    dragons: sm.initialDragons.map(dragon),
    text,
  };
}

function standing(s) {
  return { dragon_count: s.dragonCount, longest_dragon: s.longestDragon, total_length: s.totalLength };
}

export function dump(bytes) {
  const raw = OFF.Mf(bytes);
  const r = OFF.Pf(bytes);
  const m = r.match;
  const rounds = [];
  const starts = r.events.filter((e) => e.type === 'roundStart');
  for (let i = 0; i < m.maxRound; i++) {
    rounds.push({ round: starts[i].round, events: m.deltaAt(i).map(event), state_after: state(m.roundAt(i + 1)) });
  }
  return {
    format_version: raw.formatVersion,
    seed: r.seed === null ? null : String(r.seed),
    teams: { A: r.teams.A.botId, B: r.teams.B.botId },
    result: {
      terminated: r.result.terminated,
      end_reason: END_REASON[r.result.endReason],
      winner: r.result.winner,
      team_a: standing(r.result.teamA),
      team_b: standing(r.result.teamB),
    },
    map: mapInfo(m.map, r.map),
    init_events: m.initEvents.map(event),
    initial_state: state(m.roundAt(0)),
    rounds,
  };
}

export function canonical(v) {
  if (Array.isArray(v)) return v.map(canonical);
  if (v && typeof v === 'object') {
    const o = {};
    for (const k of Object.keys(v).sort()) o[k] = canonical(v[k]);
    return o;
  }
  return v;
}

if (process.argv[1] && fileURLToPath(import.meta.url) === path.resolve(process.argv[1])) {
  const [inPath, outPath] = process.argv.slice(2);
  if (!inPath) {
    console.error('usage: dump_golden.mjs <in.replay> [out.json|out.json.gz]');
    process.exit(2);
  }
  const bytes = new Uint8Array(fs.readFileSync(inPath));
  const text = JSON.stringify(canonical(dump(bytes))) + '\n';
  if (!outPath) process.stdout.write(text);
  else if (outPath.endsWith('.gz')) fs.writeFileSync(outPath, zlib.gzipSync(text, { level: 9 }));
  else fs.writeFileSync(outPath, text);
  if (outPath) console.error(`${inPath} -> ${outPath} (${DECODER_VERSION})`);
}
