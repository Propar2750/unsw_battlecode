"""Writes the C++ case runner's test fixture (Task 12): bots/ourbot/tests/fixtures/cases/.

    env -u PYTHONPATH .venv/bin/python -m tools.cppport.gen_cases_fixture

Hand-made golden cases in the tracer's exact format (tools/cppport/README.md, tracer section), for
test-only adapters registered by bots/ourbot/tests/test_cases.cp. The worlds are the real
world.encode_world() of the real bot modules; the ARGS blobs are written the way trace._encode_args
writes them (each top-level value through world.encode_value, a world singleton as &<module>.<name>).

  cpptests.echo          3 cases: a match; an AFTER with PEARL_RADIUS 6 where the adapter writes 7
                         (must be a mismatch naming hp.PEARL_RADIUS); a Python raise (the adapter throws)
  cpptests.board_ref     arg 0 is &intel.board; the adapter sets claim = 40 on it, the AFTER world shows it
  cpptests.map_ref       arg 0 is a Map that pathfinding._cache_m references (&arg0); the adapter returns
                         whether they are the same object and sets my_length = 9 (AFTER args show it)
  cpptests.search_ref    arg 0 is a Search whose m is the implicit map (&arg1), which _cache_m also is;
                         keyword k=3; the adapter returns (s.m is _cache_m, k)
  cpptests.drop          2 cases: a match, and a BEFORE with pearls.claimed inline (aliasing broken): C++
                         can't load it -> dropped
  cpptests.drop_all      only that dropped case (a function with cases and 0 matches fails the run)
  cpptests.no_adapter    a case file with no adapter registered
  cpptests.skip_listed   a case file with no adapter whose qualname is in no_cases.txt (skipped, passes)
  cpptests.untouched     arg 0 a list the adapter never reads; Python appended to it (AFTER [1,2,3]): the
                         re-emitted recorded value differs -> mismatch at args[0]
  cpptests.raise_after   Python set PEARL_RADIUS 7 and then raised; the echo adapter throws first -> the
                         AFTER world differs -> mismatch even though both raised
  cpptests.inline_enemies  arg 0 a fresh EnemyLengths (inline, not &enemy_length.enemies); the adapter
                         adds an entry: the AFTER args show it, the world's enemies stay empty

Deterministic: the blobs are gzip with mtime 0, so a re-run writes identical bytes.
"""
import gzip
import hashlib
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "bots" / "ourbot" / "tests" / "fixtures" / "cases"


def _bot():
    from tools.cppport import pyref
    bot = str(pyref.require())          # the v22 Python bot (bots/ourbot is C++ since the cutover)
    if bot not in sys.path:
        sys.path.insert(0, bot)
    import config
    config.DEBUG = False            # a local debug.flag would make it True at import
    import enemy_length
    import hyperparameters
    import intel
    import mapping
    import pathfinding
    import pearls
    return hyperparameters, intel, mapping, pathfinding, pearls, enemy_length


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
    hp, intel, mapping, pathfinding, pearls, enemy_length = _bot()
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
    add("cpptests.drop", _case("cpptests.drop", "fixture:drop_match", w0, a0, "N", w0, a0, []))
    add("cpptests.drop", _case("cpptests.drop", "fixture:drop", wd, a0, "N", wd, a0, []))
    add("cpptests.drop_all", _case("cpptests.drop_all", "fixture:drop_all", wd, a0, "N", wd, a0, []))
    add("cpptests.untouched", _case("cpptests.untouched", "fixture:untouched", w0, _args(["[1,2]"]), "N", w0,
                                    _args(["[1,2,3]"]), []))
    add("cpptests.raise_after", _case("cpptests.raise_after", "fixture:raise_after", w0, am, "!raise ValueError",
                                      w7, am, []))
    el = enemy_length.EnemyLengths()
    ae0 = _args([world.encode_value(el)])
    el.table[7] = (3, True, 4)
    ae1 = _args([world.encode_value(el)])
    assert world.encode_world() == w0 and "@EnemyLengths{table={}}" in ae0
    add("cpptests.inline_enemies", _case("cpptests.inline_enemies", "fixture:inline_enemies", w0, ae0, "T", w0,
                                         ae1, []))
    add("cpptests.no_adapter", _case("cpptests.no_adapter", "fixture:no_adapter", w0, a0, "N", w0, a0, []))
    add("cpptests.skip_listed", _case("cpptests.skip_listed", "fixture:skip_listed", w0, a0, "N", w0, a0, []))

    for qn, text in files.items():
        (OUT / f"{qn}.cases").write_text(text, encoding="utf-8")
    (OUT / "no_cases.txt").write_text(
        "# test no_cases list (test_cases.cp): qualname, then the reason\n"
        "cpptests.listed test-only: registered with no cases and listed here\n"
        "cpptests.skip_listed test-only: case file without an adapter, cases not replayable\n", encoding="utf-8")
    print(f"wrote {len(files)} case files to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
