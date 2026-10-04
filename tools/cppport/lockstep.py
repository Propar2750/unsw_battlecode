"""Lockstep game comparer (spec §7.3, Task 11).

> "switch to c++ make the entire ourbot into c++ ,make a proper spec and plan on how you should go about switching our entire bot to c++"
>
> "the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)"

    .venv/bin/python -m tools.cppport.lockstep --a lab/cppport/pyref --b bots/ourbot --vs lab/cppport/pyref \
        --maps maps/default_small.map --seeds 1 2 [--sandbox-b] [--jobs 1]

For each map, seed and colour (bot X as team A, then as team B) it plays the same seeded game twice with the
engine's verbose log, `unswbc run -v --no-replay --seed N <map> <X> <VS>` (arguments swapped for team B), once
with X = A and once with X = B, normalises both logs (see normalise) and reports whether they are identical.
`--sandbox-b` adds --sandbox to the B runs only (native vs wasm32 build of the same bot).

Output: one line per game (identical, or the first differing normalised line with 5 lines of context from
both sides), then `identical games: n/N`. Exit code 0 only if every game is identical and every run worked.
At most 2 runs at once (--jobs is clamped), and each launch waits while less than --min-free-gb is available.
"""
import argparse
import itertools
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAX_JOBS = 2
CONTEXT = 5
RUN_TIMEOUT_S = 3 * 3600

# Rules measured on pyref vs pyref, same seed, run twice (README "lockstep"): only these differ.
PROGRESS_RE = re.compile(r"last: \S+\s+eta: \S+")                                  # engine progress timing
RESULT_TIME_RE = re.compile(r"^((?:team \w wins|draw) after \d+ rounds.*) \((?:\d+m)?\d+(?:\.\d+)?s\)$")  # wall time
POINTS_RE = re.compile(r"\bpoints \d+ memory \d+")                                 # --sandbox CPU and memory
PERTURN_RE = re.compile(r"^(team \w points per turn:).*?(\(\d+ turns\))$")                # --sandbox summary
LOADED_RE = re.compile(r"^loaded .* vs .*$")                                       # kinds of the two bots
# Native vs --sandbox (--sandbox-b only): lines just one runtime prints, matched after normalise.
UNSANDBOXED_RE = re.compile(r"^without --sandbox the seed repeats")                # native-only warning
SANDBOX_ONLY_RE = re.compile(r"^(round \d+: bot \d+ \(team \w\) points <N> memory <N>"
                             r"|team \w points per turn: <N> \(\d+ turns\))$")      # sandbox-only CPU lines


def free_gb():
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) / 1048576
    return 1e9


def identifiers(botdir):
    """Strings that name a bot folder in a log, longest first: given path, resolved path, folder name."""
    p = str(botdir)
    out = {p.rstrip("/"), str(Path(p).resolve()), Path(p).resolve().name}
    return sorted((s for s in out if s), key=len, reverse=True)


def normalise(text, us, vs):
    """Log text -> list of lines in which only legitimate run-to-run differences are removed.

    us / vs are the bot folders of the bot under test and of the opponent; their paths and folder names become
    <US> and <VS>. Then: progress timings, the wall time of the result line, sandbox points and memory (also the
    "points per turn" summary, whose turn count is kept), and the
    "loaded <kind> vs <kind>" line (a C++ bot is not "python") are replaced by fixed tokens. Nothing else.
    """
    subs = [(re.compile(r"(?<![\w./-])" + re.escape(s) + r"(?![\w-])"), tok)
            for tok, d in (("<US>", us), ("<VS>", vs)) for s in identifiers(d)]
    subs.sort(key=lambda t: -len(t[0].pattern))
    out = []
    for line in text.replace("\r\n", "\n").split("\n"):
        for rx, tok in subs:
            line = rx.sub(tok, line)
        line = PROGRESS_RE.sub("last: <T> eta: <T>", line)
        line = POINTS_RE.sub("points <N> memory <N>", line)
        line = PERTURN_RE.sub(r"\1 <N> \2", line)
        line = LOADED_RE.sub("loaded <kinds>", line)
        line = RESULT_TIME_RE.sub(r"\1 (<T>)", line)
        out.append(line)
    while out and out[-1] == "":
        out.pop()
    return out


def drop_runtime_only(lines):
    """Normalised lines minus the ones only a native or only a --sandbox run prints (used with --sandbox-b).

    Native prints "without --sandbox the seed repeats the pearls but not ..."; the sandbox prints a
    "points <N> memory <N>" line per bot turn and a "points per turn" summary per team. Found on
    the C++ bot (then bots/ourbot/cpp) native vs sandboxed, default_small seed 1: with these gone, the logs were identical.
    """
    return [l for l in lines if not UNSANDBOXED_RE.match(l) and not SANDBOX_ONLY_RE.match(l)]


def first_diff(a, b):
    """Index of the first differing line of two line lists (the shorter's length if one is a prefix), or None."""
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return i
    return None if len(a) == len(b) else min(len(a), len(b))


def show_diff(a, b, i, context=CONTEXT):
    """Readable report of the first difference: shared lines before it, then 5 lines after it from each side."""
    lo = max(0, i - context)
    lines = ["  first difference at normalised line %d" % (i + 1)]
    lines += ["    %6d   %s" % (k + 1, a[k]) for k in range(lo, i)]
    for tag, side in (("A", a), ("B", b)):
        seg = side[i:i + 1 + context]
        if not seg:
            lines.append("    %s: <end of log>" % tag)
        for k, s in enumerate(seg):
            lines.append("    %s %6d %s %s" % (tag, i + k + 1, ">" if k == 0 else " ", s))
    return "\n".join(lines)


def build_cmd(x, vs, colour, map_file, seed, sandbox):
    bots = [x, vs] if colour == "A" else [vs, x]
    cmd = ["env", "-u", "FORCE_COLOR", "unswbc", "run", "-v", "--no-replay", "--seed", str(seed)]
    if sandbox:
        cmd.append("--sandbox")
    return cmd + [str(map_file)] + [str(b) for b in bots]


def run_game(x, vs, colour, map_file, seed, sandbox, min_free_gb=6.0, runner=subprocess.run, cwd=ROOT):
    """Play one game and return (stdout+stderr text, returncode). Waits while RAM is short."""
    while free_gb() < min_free_gb:
        time.sleep(10)
    p = runner(build_cmd(x, vs, colour, map_file, seed, sandbox), cwd=cwd, stdout=subprocess.PIPE,
               stderr=subprocess.STDOUT, text=True, errors="replace", timeout=RUN_TIMEOUT_S)
    return p.stdout, p.returncode


def compare_game(a, b, vs, colour, map_file, seed, sandbox_b=False, min_free_gb=6.0, runner=subprocess.run,
                 pool=None):
    """-> (identical: bool, report text). A run that fails (non-zero exit, no result line) is not identical."""
    jobs = [(a, False), (b, sandbox_b)]
    run = lambda j: run_game(j[0], vs, colour, map_file, seed, j[1], min_free_gb, runner)
    res = list(pool.map(run, jobs)) if pool else [run(j) for j in jobs]
    head = "%s seed %s colour %s" % (Path(map_file).name, seed, colour)
    for (txt, rc), who in zip(res, "AB"):
        if rc != 0 or not re.search(r"(wins|draw) after \d+ rounds", txt):
            return False, "%s: ERROR: run %s failed (exit %s); last lines:\n%s" % (
                head, who, rc, "\n".join("    " + l for l in txt.splitlines()[-8:]))
    na, nb = normalise(res[0][0], a, vs), normalise(res[1][0], b, vs)
    if sandbox_b:
        na, nb = drop_runtime_only(na), drop_runtime_only(nb)
    i = first_diff(na, nb)
    if i is None:
        return True, "%s: identical (%d lines)" % (head, len(na))
    return False, "%s: DIFFERENT\n%s" % (head, show_diff(na, nb, i))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--a", required=True, help="bot folder A (reference)")
    ap.add_argument("--b", required=True, help="bot folder B (candidate)")
    ap.add_argument("--vs", required=True, help="opponent bot folder")
    ap.add_argument("--maps", nargs="+", required=True)
    ap.add_argument("--seeds", nargs="+", type=int, required=True)
    ap.add_argument("--sandbox-b", action="store_true", help="--sandbox on the B runs only")
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--min-free-gb", type=float, default=6.0)
    a = ap.parse_args(argv)
    jobs = max(1, min(a.jobs, MAX_JOBS))
    ident = 0
    games = list(itertools.product(a.maps, a.seeds, "AB"))
    # jobs counts concurrent runs of one game (A and B side by side at 2); games go one after another.
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for m, s, colour in games:
            ok, rep = compare_game(a.a, a.b, a.vs, colour, m, s, a.sandbox_b, a.min_free_gb, pool=pool)
            ident += ok
            print(rep, flush=True)
    print("identical games: %d/%d" % (ident, len(games)))
    return 0 if ident == len(games) else 1


if __name__ == "__main__":
    sys.exit(main())
