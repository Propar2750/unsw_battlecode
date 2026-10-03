"""Writes the C++ case runner's test fixture (Task 12): bots/ourbot/cpptests/fixtures/cases/.

    env -u PYTHONPATH .venv/bin/python -m tools.cppport.gen_cases_fixture

Hand-made golden cases in the tracer's exact format (tools/cppport/README.md, tracer section), for
test-only adapters registered by bots/ourbot/cpptests/test_cases.cpp. The worlds are the real
world.encode_world() of the real bot modules; the ARGS blobs are written the way trace._encode_args
writes them (each top-level value through world.encode_value, a world singleton as &<module>.<name>).

  cpptests.echo          3 cases: a match; an AFTER with PEARL_RADIUS 6 where the adapter writes 7
                         (must be a mismatch naming hp.PEARL_RADIUS); a Python raise (the adapter throws)
  cpptests.board_ref     arg 0 is &intel.board; the adapter sets claim = 40 on it, the AFTER world shows it
  cpptests.map_ref       arg 0 is a Map that pathfinding._cache_m references (&arg0); the adapter returns
                         whether they are the same object and sets my_length = 9 (AFTER args show it)
  cpptests.search_ref    arg 0 is a Search whose m is the implicit map (&arg1), which _cache_m also is;
                         keyword k=3; the adapter returns (s.m is _cache_m, k)
  cpptests.drop          BEFORE has pearls.claimed inline (aliasing broken): C++ can't load it -> dropped
  cpptests.no_adapter    a case file with no adapter registered

Deterministic: the blobs are gzip with mtime 0, so a re-run writes identical bytes.
"""
import gzip
import hashlib
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BOT = ROOT / "bots" / "ourbot"
OUT = BOT / "cpptests" / "fixtures" / "cases"


def _bot():
    if str(BOT) not in sys.path:
        sys.path.insert(0, str(BOT))
    import config
    config.DEBUG = False            # a local debug.flag would make it True at import
    import hyperparameters
    import intel
    import mapping
    import pathfinding
    import pearls
    return hyperparameters, intel, mapping, pathfinding, pearls


def _put(text):
    data = text.encode()
    sha = hashlib.sha1(data).hexdigest()
    p = OUT / "blobs" / sha[:2] / f"{sha}.gz"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(gzip.compress(data, mtime=0))
    return sha


def _args(pos, kw=(), implicit=()):
    """The ARGS 3-tuple text from already-encoded top-level values."""
    p = "(" + ",".join(pos) + ("," if len(pos) == 1 else "") + ")"
    k = "{" + ",".join(f'"{n}":{v}' for n, v in kw) + "}"
    return "(" + p + "," + k + ",[" + ",".join(implicit) + "])"


def _case(qn, source, before, args, result, after, after_args, stdout):
    from tools.cppport.pyval import encode
    return (f"CASE {qn} {source}\nBEFORE {_put(before)}\nARGS {_put(args)}\nRESULT {result}\n"
            f"AFTER {_put(after)} {_put(after_args)}\nSTDOUT {encode(stdout)}\n")


def main():
    from tools.cppport import world
    hp, intel, mapping, pathfinding, pearls = _bot()
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    files = {}

    def add(qn, text):
        files[qn] = files.get(qn, "") + text

    w0 = world.encode_world()
    radius = hp.PEARL_RADIUS
    hp.PEARL_RADIUS = 7
    w7 = world.encode_world()
    hp.PEARL_RADIUS = 6
    w6 = world.encode_world()
    hp.PEARL_RADIUS = radius
    assert world.encode_world() == w0

    a5, a1, am = _args(["5"]), _args(["1"]), _args(["-1"])
    add("cpptests.echo", _case("cpptests.echo", "fixture:echo_match", w0, a5, "6", w7, a5, ["LOG echo 5"]))
    add("cpptests.echo", _case("cpptests.echo", "fixture:echo_wrong_after", w0, a1, "2", w6, a1, ["LOG echo 1"]))
    add("cpptests.echo", _case("cpptests.echo", "fixture:echo_raise", w0, am, "!raise ValueError", w0, am, []))

    ab = _args(["&intel.board"])
    claim = intel.board.claim
    intel.board.claim = 40
    wb = world.encode_world()
    intel.board.claim = claim
    add("cpptests.board_ref", _case("cpptests.board_ref", "fixture:board_ref", w0, ab, "N", wb, ab, []))

    m = mapping.Map(3, 2)
    pathfinding._cache_m = m
    wm = world.encode_world(args=[m])
    am0 = _args([world.encode_value(m, args=[m])])
    m.my_length = 9
    am1 = _args([world.encode_value(m, args=[m])])
    add("cpptests.map_ref", _case("cpptests.map_ref", "fixture:map_ref", wm, am0, "T", wm, am1, []))

    s = pathfinding.Search(m, 0, 10)
    ids = [s, m]
    ws = world.encode_world(args=ids)
    as_ = _args([world.encode_value(s, args=ids)], kw=[("k", "3")], implicit=[world.encode_value(m, args=ids)])
    add("cpptests.search_ref", _case("cpptests.search_ref", "fixture:search_ref", ws, as_, "(T,3)", ws, as_, []))
    pathfinding._cache_m = None
    assert world.encode_world() == w0

    pearls.claimed = {}               # no longer intel.claimed: written inline, which C++ can't load
    wd = world.encode_world()
    pearls.claimed = intel.claimed
    assert "claimed={}}" in wd and world.encode_world() == w0
    a0 = _args([])
    add("cpptests.drop", _case("cpptests.drop", "fixture:drop", wd, a0, "N", wd, a0, []))
    add("cpptests.no_adapter", _case("cpptests.no_adapter", "fixture:no_adapter", w0, a0, "N", w0, a0, []))

    for qn, text in files.items():
        (OUT / f"{qn}.cases").write_text(text, encoding="utf-8")
    (OUT / "no_cases.txt").write_text(
        "# test no_cases list (test_cases.cpp): qualname, then the reason\n"
        "cpptests.listed test-only: registered with no cases and listed here\n", encoding="utf-8")
    print(f"wrote {len(files)} case files to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
