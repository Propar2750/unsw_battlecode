"""Open-loop replay: pipe every recorded process's stdin into the native C++ bot and compare its stdout (spec §7.2, Task 10).

> "switch to c++ make the entire ourbot into c++ ,make a proper spec and plan on how you should go about switching our entire bot to c++"
>
> "the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)"

    .venv/bin/python -m tools.cppport.replay [--bin lab/cppport/bin/ourbot] [--bot-src bots/ourbot] [--io lab/cppport/io]
                                             [--sanitize] [--only GAME-KEY ...] [--max-procs N] [--jobs N]

- Build: `g++ -std=c++20 -O2 -o <bin> <bot-src>/*.cpp` (unswbc's local flags) when --bot-src is given or --bin
  does not exist yet (default source bots/ourbot; its tests/*.cp are not globbed). --sanitize adds -fsanitize=address,undefined (binary
  `<bin>_san`). With --bin only and an existing file, nothing is built: any executable works (the tests pass a
  shell script).
- Corpus: --io is lab/cppport/io (holding `debug/` and `nodebug/`) or one of those two folders. For each
  <game>/<pid>.in the binary runs with that file as stdin in a fresh temp cwd that holds `debug.flag` for the
  debug corpus and is empty for nodebug, 10 s timeout, stdout captured.
- Compare: both stdouts are split into turns after each `ENDTURN` line (the line stays in its turn); the text after
  the last ENDTURN is a final partial turn and is compared too (a Python crash mid-turn leaves one). A missing
  or extra turn counts as a difference. The round of turn k is the k-th `ROUND n` line of the .in.
- Report per differing process: game, pid, dragon id, turn index (1-based), round, the Python turn's
  `LOG TURN <round> <role> <did>` line when there is one, and the first differing line with +-3 lines of both
  outputs. Totals per corpus: processes and turns identical out of all. Exit code 0 only at 100%.
- Split-child first turns: processes whose first round (procs.tsv, else the .in) is > 0; the run asserts there
  are at least 50 (skipped when --only or --max-procs narrows the run).
- The end of a recording cut off by the engine's kill (no ENDGAME): the C++ helper throws "unexpected end of
  controller input" at that EOF, which is accepted (Python was blocked in readline there).
- A timeout, a crash (other non-zero exit) or a binary that cannot run counts as a difference; the exit status and the
  tail of stderr are printed.
"""
import argparse
import os
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MIN_SPLIT_CHILDREN = 50
TIMEOUT_S = 10
CONTEXT = 3
CORPORA = ("debug", "nodebug")


def build(src, out, sanitize=False):
    """g++ -std=c++20 -O2 [-fsanitize=address,undefined] -o out src/*.cpp. Returns the binary path."""
    out = Path(out)
    if sanitize:
        out = out.with_name(out.name + "_san")
    out.parent.mkdir(parents=True, exist_ok=True)
    srcs = sorted(str(p) for p in Path(src).glob("*.cpp"))
    cmd = ["g++", "-std=c++20", "-O2"] + (["-fsanitize=address,undefined"] if sanitize else []) + ["-o", str(out)] + srcs
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.stderr.write(r.stderr[-4000:])
        raise SystemExit(f"build failed: {' '.join(cmd[:4])} ... ({len(srcs)} files)")
    return out


def split_turns(text):
    """Split at each ENDTURN line (kept in its turn). The remainder after the last ENDTURN, if any, is a last turn."""
    turns, cur = [], []
    for line in text.splitlines(keepends=True):
        cur.append(line)
        if line.rstrip("\r\n") == "ENDTURN":
            turns.append("".join(cur))
            cur = []
    if cur:
        turns.append("".join(cur))
    return turns


def rounds_of(in_text):
    """The `ROUND n` value of each turn block of a recorded stdin, in order."""
    return [int(m[1]) for m in re.finditer(r"^ROUND (-?\d+)", in_text, re.M)]


def first_diff(py_turns, cpp_turns):
    """None when equal, else (turn index 0-based, python turn text, cpp turn text)."""
    for i in range(max(len(py_turns), len(cpp_turns))):
        a = py_turns[i] if i < len(py_turns) else None
        b = cpp_turns[i] if i < len(cpp_turns) else None
        if a != b:
            return i, a, b
    return None


def render_diff(a, b):
    """Readable first differing line of two turn texts (None = turn missing) with +-CONTEXT lines of each side."""
    la = [] if a is None else a.splitlines()
    lb = [] if b is None else b.splitlines()
    n = next((i for i in range(max(len(la), len(lb))) if (la[i] if i < len(la) else None) != (lb[i] if i < len(lb) else None)),
             0)
    out = [f"  first differing line: {n + 1}"]
    for name, txt, ls in (("python", a, la), ("cpp   ", b, lb)):
        if txt is None:
            out.append(f"  {name}: (no such turn)")
            continue
        out.append(f"  {name}:")
        lo, hi = max(0, n - CONTEXT), min(len(ls), n + CONTEXT + 1)
        for i in range(lo, hi):
            out.append(f"    {'>' if i == n else ' '} {i + 1:3d} {ls[i]}")
        if n >= len(ls):
            out.append(f"    > {n + 1:3d} (end of output)")
    return "\n".join(out)


def list_procs(io_dir):
    """[(game dir, pid, dragon id or '?', first round or None)] of one corpus folder, sorted."""
    procs = []
    for g in sorted(p for p in Path(io_dir).iterdir() if p.is_dir()):
        info = {}
        tsv = g / "procs.tsv"
        if tsv.exists():
            for line in tsv.read_text().splitlines():
                f = line.split()
                if len(f) == 3:
                    info[f[0]] = (f[1], int(f[2]) if f[2].lstrip("-").isdigit() else None)
        for f in sorted(g.glob("*.in"), key=lambda p: int(p.stem) if p.stem.isdigit() else 0):
            did, rnd = info.get(f.stem, ("?", None))
            if rnd is None:
                rs = rounds_of(f.read_text(errors="replace"))
                rnd = rs[0] if rs else None
            procs.append((g, f.stem, did, rnd))
    return procs


def run_bin(binary, in_path, debug, timeout=TIMEOUT_S):
    """(stdout text, note) with note '' on a clean run, else timeout / exit status + stderr tail."""
    with tempfile.TemporaryDirectory() as cwd:
        if debug:
            Path(cwd, "debug.flag").touch()
        try:
            with open(in_path, "rb") as fh:
                r = subprocess.run([str(Path(binary).resolve())], stdin=fh, capture_output=True, cwd=cwd, timeout=timeout)
        except subprocess.TimeoutExpired as e:
            return (e.stdout or b"").decode(errors="replace"), f"timeout after {timeout}s"
        except OSError as e:
            return "", f"cannot run binary: {e}"
    err = r.stderr.decode(errors="replace")
    # a recording of a process the engine killed ends without ENDGAME: helper.hpp's update throws at the EOF,
    # exactly where the Python process was blocked on its next readline. Not a difference.
    benign = r.returncode != 0 and "unexpected end of controller input" in err
    note = "" if r.returncode == 0 or benign else f"exit status {r.returncode}: {err[-300:].strip()}"
    return r.stdout.decode(errors="replace"), note


def compare_proc(binary, game, pid, debug):
    """Returns dict: turns (python turn count), same (identical turns before the first difference... counted per turn),
    diff (None or text), where (turn index) ."""
    in_path = game / f"{pid}.in"
    py_out = (game / f"{pid}.out").read_text(errors="replace")
    cpp_out, note = run_bin(binary, in_path, debug)
    pt, ct = split_turns(py_out), split_turns(cpp_out)
    total = max(len(pt), len(ct))
    same = sum(1 for i in range(total) if i < len(pt) and i < len(ct) and pt[i] == ct[i])
    d = first_diff(pt, ct)
    res = {"game": game.name, "pid": pid, "turns": total, "same": same, "diff": None}
    if d is None and not note:
        return res
    rounds = rounds_of(in_path.read_text(errors="replace"))
    if d is None:     # same output but a bad exit
        res["diff"] = f"outputs equal but {note}"
        return res
    i, a, b = d
    rnd = rounds[i] if i < len(rounds) else "?"
    logline = next((ln for ln in (a or "").splitlines() if ln.startswith("LOG TURN ")), None)
    head = f"turn {i + 1} (round {rnd})" + (f"  python: {logline}" if logline else "")
    res["diff"] = head + "\n" + render_diff(a, b) + (f"\n  note: {note}" if note else "")
    return res


def corpora_in(io):
    io = Path(io)
    if io.name in CORPORA:
        return [(io.name, io)]
    found = [(c, io / c) for c in CORPORA if (io / c).is_dir()]
    if not found:
        raise SystemExit(f"{io}: no debug/ or nodebug/ corpus folder")
    return found


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--bin", default=str(ROOT / "lab/cppport/bin/ourbot"))
    ap.add_argument("--bot-src", help="directory of the C++ sources: build --bin from it first")
    ap.add_argument("--io", default=str(ROOT / "lab/cppport/io"))
    ap.add_argument("--sanitize", action="store_true", help="build with -fsanitize=address,undefined (binary <bin>_san)")
    ap.add_argument("--only", nargs="+", help="game keys")
    ap.add_argument("--max-procs", type=int)
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    ap.add_argument("--show", type=int, default=20, help="print at most this many differing processes")
    a = ap.parse_args(argv)
    binary = Path(a.bin)
    if a.sanitize:
        binary = binary.with_name(binary.name + "_san")
    if a.bot_src or a.sanitize or not binary.exists():
        t0 = time.monotonic()
        binary = build(a.bot_src or ROOT / "bots/ourbot", Path(a.bin), a.sanitize)
        print(f"built {binary} in {time.monotonic() - t0:.0f}s", flush=True)
    narrowed = bool(a.only or a.max_procs)
    ok = True
    children = 0
    for name, folder in corpora_in(a.io):
        procs = list_procs(folder)
        if a.only:
            procs = [p for p in procs if p[0].name in a.only]
        children += sum(1 for p in procs if p[3] is not None and p[3] > 0)
        if a.max_procs:
            procs = procs[:a.max_procs]
        with ThreadPoolExecutor(a.jobs) as pool:
            results = list(pool.map(lambda p: compare_proc(binary, p[0], p[1], name == "debug") | {"dragon": p[2]}, procs))
        bad = [r for r in results if r["diff"]]
        for r in bad[:a.show]:
            print(f"DIFF [{name}] {r['game']} pid {r['pid']} dragon {r['dragon']}: {r['diff']}")
        if len(bad) > a.show:
            print(f"... {len(bad) - a.show} more differing processes not shown")
        turns, same = sum(r["turns"] for r in results), sum(r["same"] for r in results)
        print(f"[{name}] processes identical {len(results) - len(bad)}/{len(results)}, turns identical {same}/{turns}")
        ok &= not bad
    print(f"split-child first turns (first round > 0): {children}")
    if not narrowed and children < MIN_SPLIT_CHILDREN:
        print(f"FAIL: fewer than {MIN_SPLIT_CHILDREN} split-child first turns")
        ok = False
    print("RESULT:", "100% identical" if ok else "DIFFERENCES")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
