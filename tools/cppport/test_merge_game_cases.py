"""merge_game_cases.py on small synthetic gameraw folders (Task 9)."""
import hashlib
from pathlib import Path

import pytest

from tools.cppport import merge_game_cases as mg


def case(qn, src, before, args, result="N"):
    return f"CASE {qn} {src}\nBEFORE {before}\nARGS {args}\nRESULT {result}\nAFTER {before} {args}\nSTDOUT []\n"


def put(raw, game, proc, qn, *cases):
    d = Path(raw) / game / proc
    d.mkdir(parents=True, exist_ok=True)
    with open(d / f"{qn}.cases", "a") as f:
        f.write("".join(cases))
    (Path(raw) / game / "COMPLETE").write_text("{}")


def read(out, qn):
    return (Path(out) / f"{qn}.cases").read_text()


def test_dedup_across_processes_and_games_keeps_first_in_sorted_order(tmp_path):
    raw, out = tmp_path / "raw", tmp_path / "out"
    put(raw, "g2", "5-1", "m.f", case("m.f", "game:g2:1:A:x:5:1", "b1", "a1"))
    put(raw, "g1", "9-7", "m.f", case("m.f", "game:g1:1:A:x:9:1", "b1", "a1"), case("m.f", "game:g1:1:A:x:9:2", "b2", "a1"))
    put(raw, "g1", "10-3", "m.f", case("m.f", "game:g1:1:A:x:10:1", "b1", "a1"))
    stats = mg.merge(raw, out, cap=5000)
    text = read(out, "m.f")
    # sorted sources: g1/10-3, g1/9-7, g2/5-1 ; (b1,a1) first seen in g1/10-3
    assert [l for l in text.splitlines() if l.startswith("CASE")] == [
        "CASE m.f game:g1:1:A:x:10:1", "CASE m.f game:g1:1:A:x:9:2"]
    assert stats["m.f"] == {"recorded": 2, "dropped_dedup": 2, "dropped_cap": 0}


def test_cap_keeps_at_most_n_and_counts_the_rest(tmp_path):
    raw, out = tmp_path / "raw", tmp_path / "out"
    put(raw, "g1", "1-1", "m.f", *[case("m.f", f"game:g1:1:A:x:1:{i}", f"b{i}", "a") for i in range(50)])
    stats = mg.merge(raw, out, cap=7)
    assert read(out, "m.f").count("CASE ") == 7
    assert stats["m.f"] == {"recorded": 7, "dropped_dedup": 0, "dropped_cap": 43}


def test_cap_selection_is_spread_not_just_the_first(tmp_path):
    raw, out = tmp_path / "raw", tmp_path / "out"
    put(raw, "g1", "1-1", "m.f", *[case("m.f", f"game:g1:1:A:x:1:{i}", f"b{i}", "a") for i in range(200)])
    mg.merge(raw, out, cap=20)
    rounds = [int(l.rsplit(":", 1)[1]) for l in read(out, "m.f").splitlines() if l.startswith("CASE")]
    assert rounds == sorted(rounds) and max(rounds) > 100          # original order kept, not a prefix


def test_deterministic_rerun_and_independent_of_directory_listing(tmp_path):
    raw = tmp_path / "raw"
    for g in ("gb", "ga", "gc"):
        for p in ("3-9", "12-1", "3-10"):
            put(raw, g, p, "m.f", *[case("m.f", f"game:{g}:1:A:x:{p}:{i}", f"b{i % 5}{p}", "a") for i in range(30)])
            put(raw, g, p, "m.h", case("m.h", f"game:{g}:1:A:x:{p}:1", "b", "a"))
    mg.merge(raw, tmp_path / "o1", cap=40)
    mg.merge(raw, tmp_path / "o2", cap=40)
    names = sorted(p.name for p in (tmp_path / "o1").iterdir())
    assert names == sorted(p.name for p in (tmp_path / "o2").iterdir()) and "SUMMARY.tsv" in names
    for n in names:
        assert (tmp_path / "o1" / n).read_bytes() == (tmp_path / "o2" / n).read_bytes()


def test_summary_tsv_and_stale_outputs_removed(tmp_path):
    raw, out = tmp_path / "raw", tmp_path / "out"
    out.mkdir()
    (out / "old.fn.cases").write_text("stale")
    put(raw, "g1", "1-1", "m.f", case("m.f", "s", "b", "a"), case("m.f", "s2", "b", "a"))
    put(raw, "g1", "1-1", "m.g", case("m.g", "s", "b", "a"))
    mg.merge(raw, out, cap=5000)
    assert not (out / "old.fn.cases").exists()
    rows = (out / "SUMMARY.tsv").read_text().splitlines()
    assert rows[0] == "qualname\trecorded\tdropped_dedup\tdropped_cap"
    assert rows[1:] == ["m.f\t1\t1\t0", "m.g\t1\t0\t0"]


def test_incomplete_games_are_ignored(tmp_path):
    raw, out = tmp_path / "raw", tmp_path / "out"
    put(raw, "g1", "1-1", "m.f", case("m.f", "s", "b", "a"))
    put(raw, "g2", "1-1", "m.f", case("m.f", "s", "b2", "a"))
    (raw / "g2" / "COMPLETE").unlink()
    mg.merge(raw, out, cap=5000)
    assert read(out, "m.f").count("CASE ") == 1


def test_malformed_case_file_raises(tmp_path):
    raw = tmp_path / "raw"
    put(raw, "g1", "1-1", "m.f", "CASE m.f s\nBEFORE b\n")
    with pytest.raises(ValueError):
        mg.merge(raw, tmp_path / "out", cap=5000)


def test_cap_hash_is_over_qualname_before_args():
    assert mg.rank("m.f", "b", "a") == hashlib.sha1(b"m.f\nb\na").hexdigest()
