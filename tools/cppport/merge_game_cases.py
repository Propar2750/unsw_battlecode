"""Merge the per-process game case folders into one case file per function (spec §7.1, Task 9).

> "switch to c++ make the entire ourbot into c++ ,make a proper spec and plan on how you should go about switching our entire bot to c++"
>
> "the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)"

    .venv/bin/python -m tools.cppport.merge_game_cases [--raw lab/cppport/gameraw] [--out lab/cppport/cases_game] [--cap 5000]

Input: <raw>/<game key>/<dragon id>-<pid>/<qualname>.cases, for every game folder holding a COMPLETE marker
(a game without it was interrupted and is ignored). Output: <out>/<qualname>.cases and <out>/SUMMARY.tsv
(qualname, recorded, dropped_dedup, dropped_cap), in the tracer's case format.

Behaviour:
- Sources are visited in sorted order: game key, then process folder name (plain string order, so "10-3"
  comes before "9-7"), then the order of the cases in the file. A case is a duplicate of an earlier one when
  (qualname, BEFORE sha, ARGS sha) match, across processes and games; the first one wins.
- At most `cap` cases per function (default 5000). When more than `cap` survive dedup, the kept ones are
  those with the smallest rank = sha1("<qualname>\\n<BEFORE>\\n<ARGS>") (a fixed pseudo-random draw, so the
  sample is spread over all maps, not the alphabetically first ones), written in their original order.
- Deterministic: the same gameraw always gives byte-identical output; nothing depends on directory listing
  order, pids or time. Stale `*.cases` in <out> are removed first; a function with no cases gets no file.
- A case file that is not whole 6-line cases (CASE/BEFORE/ARGS/RESULT/AFTER/STDOUT) raises ValueError.
"""
import argparse
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "lab" / "cppport"
CASE_LINES = 6
TAGS = ("CASE ", "BEFORE ", "ARGS ", "RESULT ", "AFTER ", "STDOUT ")


def rank(qn, before, args):
    return hashlib.sha1(f"{qn}\n{before}\n{args}".encode()).hexdigest()


def read_cases(path):
    """[(before sha, args sha, text)] of a case file."""
    lines = Path(path).read_text(encoding="utf-8").split("\n")
    if lines[-1] != "":
        raise ValueError(f"{path}: file does not end with a newline")
    lines = lines[:-1]
    if len(lines) % CASE_LINES:
        raise ValueError(f"{path}: {len(lines)} lines is not a whole number of cases")
    out = []
    for i in range(0, len(lines), CASE_LINES):
        block = lines[i:i + CASE_LINES]
        if not all(b.startswith(t) for b, t in zip(block, TAGS)):
            raise ValueError(f"{path}: malformed case at line {i + 1}")
        out.append((block[1][len("BEFORE "):], block[2][len("ARGS "):], "\n".join(block) + "\n"))
    return out


def sources(raw):
    """Sorted [process folder] of every complete game."""
    procs = []
    for g in sorted(p for p in Path(raw).iterdir() if p.is_dir()):
        if (g / "COMPLETE").exists():
            procs += sorted(p for p in g.iterdir() if p.is_dir())
    return procs


def merge(raw, out, cap=5000):
    """Write <out>/<qualname>.cases and SUMMARY.tsv; returns {qualname: {recorded, dropped_dedup, dropped_cap}}."""
    raw, out = Path(raw), Path(out)
    procs = sources(raw)
    qns = sorted({f.name[:-len(".cases")] for p in procs for f in p.glob("*.cases")})
    out.mkdir(parents=True, exist_ok=True)
    for f in out.glob("*.cases"):
        f.unlink()
    stats = {}
    for qn in qns:
        seen, kept, dup = set(), [], 0
        for p in procs:
            f = p / f"{qn}.cases"
            if not f.exists():
                continue
            for before, args, text in read_cases(f):
                if (before, args) in seen:
                    dup += 1
                else:
                    seen.add((before, args))
                    kept.append((before, args, text))
        over = max(0, len(kept) - cap)
        if over:
            keep = set(sorted(range(len(kept)), key=lambda i: rank(qn, kept[i][0], kept[i][1]))[:cap])
            kept = [c for i, c in enumerate(kept) if i in keep]
        tmp = out / f".{qn}.tmp"
        tmp.write_text("".join(c[2] for c in kept), encoding="utf-8")
        tmp.replace(out / f"{qn}.cases")
        stats[qn] = {"recorded": len(kept), "dropped_dedup": dup, "dropped_cap": over}
    rows = ["qualname\trecorded\tdropped_dedup\tdropped_cap"]
    rows += [f"{qn}\t{s['recorded']}\t{s['dropped_dedup']}\t{s['dropped_cap']}" for qn, s in stats.items()]
    (out / "SUMMARY.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    return stats


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--raw", default=str(LAB / "gameraw"))
    ap.add_argument("--out", default=str(LAB / "cases_game"))
    ap.add_argument("--cap", type=int, default=5000)
    a = ap.parse_args(argv)
    stats = merge(a.raw, a.out, a.cap)
    print(f"{len(stats)} functions, {sum(s['recorded'] for s in stats.values())} cases -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
