"""The generated robustness maps (arena/genmaps) and the bot's reading of portals.

- arena/genmaps/generate.py is deterministic for a seed and every map it writes passes
  its own validator (format, symmetry, portal pairing, dragons, connectivity); the
  checked-in maps are exactly what the fixed seed produces.
- The validator accepts the official maps' format and symmetry (maps/), so its reading of
  edge indices and SYMMETRY names matches the engine's.
- WorldMap.nbr, built edge by edge in a random order, equals the generator's model of the
  engine's movement rule (kelp blocks, a portal leads out of its partner edge, wrap) on
  every tile and direction of every map. The generator's rule was checked against the
  engine with a probe bot (see arena/genmaps/README.md).
"""
import random
import sys
from pathlib import Path

import pytest

from cb.world import EDGE_KELP, EDGE_OPEN, EDGE_PORTAL, WorldMap

ROOT = Path(__file__).resolve().parent.parent
GENDIR = ROOT / "arena" / "genmaps"
sys.path.insert(0, str(GENDIR))
import generate as gen  # noqa: E402

GEN_MAPS = sorted(GENDIR.glob("*.map"))
ALL_MAPS = GEN_MAPS + sorted((ROOT / "maps").glob("*.map"))


def _load(path: Path) -> gen.Map:
    rows = [ln.split() for ln in path.read_text().splitlines() if ln.strip()]
    w, h = int(rows[0][1]), int(rows[0][2])
    m = gen.Map("t", max(w, gen.MIN_SIZE), max(h, gen.MIN_SIZE), "xy", random.Random(0))
    m.w, m.h = w, h
    for p in rows:
        if p[0] == "EDGE":
            e = gen.edge_from_index(int(p[1]), w, h)
            if p[2] == "1":
                m.kelp.add(e)
            elif p[2] == "2":
                m.portal[e] = int(p[3])
    return m


def test_there_are_about_twenty_generated_maps():
    assert len(GEN_MAPS) >= 20
    assert {p.stem for p in GEN_MAPS} == {s["name"] for s in gen.SPECS}


@pytest.mark.parametrize("spec", gen.SPECS, ids=lambda s: s["name"])
def test_generator_is_deterministic_and_matches_the_checked_in_maps(spec):
    text = gen.build(spec, gen.SEED).text()
    assert gen.validate(text) == []
    assert text == gen.build(spec, gen.SEED).text()
    assert text == (GENDIR / f"{spec['name']}.map").read_text()


def test_generated_set_covers_sizes_symmetries_portals_and_dragons():
    sizes, syms, portals, teams = set(), set(), 0, []
    for p in GEN_MAPS:
        rows = [ln.split() for ln in p.read_text().splitlines() if ln.strip()]
        sizes.add((int(rows[0][1]), int(rows[0][2])))
        syms |= {r[1] for r in rows if r[0] == "SYMMETRY"}
        portals += sum(1 for r in rows if r[0] == "EDGE" and r[2] == "2")
        teams.append(sum(1 for r in rows if r[0] == "DRAGON"))
    assert syms == {"x", "y", "xy"}
    assert (10, 10) in sizes and (64, 64) in sizes and (10, 64) in sizes and (64, 10) in sizes
    assert portals >= 100
    assert min(teams) == 2 and max(teams) >= 24


@pytest.mark.parametrize("path", ALL_MAPS, ids=lambda p: p.stem)
def test_validator_accepts_format_and_symmetry(path):
    errs = [e for e in gen.validate(path.read_text()) if "disconnected" not in e]
    assert errs == []      # official maps may have sealed rooms; ours are checked above


@pytest.mark.parametrize("path", ALL_MAPS, ids=lambda p: p.stem)
def test_worldmap_neighbours_match_the_engine_rule(path):
    m = _load(path)
    w, h = m.w, m.h
    world = WorldMap(w, h)
    order = [(x, y, d) for y in range(h) for x in range(w) for d in range(4)]
    random.Random(path.stem).shuffle(order)
    for x, y, d in order:
        e = gen.side_edge(x, y, d, w, h)
        kind = EDGE_KELP if e in m.kelp else EDGE_PORTAL if e in m.portal else EDGE_OPEN
        world.set_edge(y * w + x, d, kind, m.portal.get(e, -1))
    for y in range(h):
        for x in range(w):
            for d in range(4):
                dest = m.dest(x, y, d)
                want = -1 if dest is None else dest[1] * w + dest[0]
                assert world.nbr[(y * w + x) * 4 + d] == want, (x, y, d)
