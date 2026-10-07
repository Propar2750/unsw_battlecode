"""Compare two submissions' ladder games side by side (after ladder-pull's pull.py + analyze.py on both).

usage: python .claude/skills/push-and-test/compare.py OLD NEW [--since ISO] [--all]

OLD, NEW: ladder_replays/<subid>-<subname>/ folders; each needs analysis/ladder-pull/summary.json.
--since: NEW games whose series was requested before this time are dropped (the ladder may still have played the old
         bot while the new one was building). Default: NEW/challenges.json's active_at, if the file exists.
--all:   unranked games too (default: ranked only).
Prints a markdown report: headline metrics, the opponents both versions played, and the API's per-map ratings.
"""
import argparse
import collections
import json
import os
import statistics
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ladder-pull"))
import pull  # noqa: E402  (API, fetch)


def load(folder, since, ranked_only):
    rows = json.load(open(os.path.join(folder, "analysis", "ladder-pull", "summary.json")))
    dropped = 0
    if since:
        req = {}
        for sid in {r["series"] for r in rows}:
            p = os.path.join(folder, "series", f"{sid}.json")
            req[sid] = json.load(open(p))["match"]["requestedAt"] if os.path.exists(p) else ""
        keep = [r for r in rows if req.get(r["series"], "") >= since]
        dropped, rows = len(rows) - len(keep), keep
    if ranked_only:
        rows = [r for r in rows if r["ranked"]]
    return rows, dropped


def wl(rows):
    w = sum(r["result"] == "W" for r in rows)
    lo = sum(r["result"] == "L" for r in rows)
    d = len(rows) - w - lo
    return f"{w}-{lo}{f'-{d}' if d else ''} ({100 * w / len(rows):.0f}%)" if rows else "-"


def share(rows, pred):
    return f"{100 * sum(map(pred, rows)) / len(rows):.0f}%" if rows else "-"


def mean(vals):
    vals = [v for v in vals if v is not None]
    return f"{statistics.mean(vals):.1f}" if vals else "-"


def metrics(rows):
    ends = collections.Counter(r["end"] for r in rows if r["result"] == "L")
    nva = [r["deaths_us"].get("no_valid_action", 0) for r in rows]
    return {
        "games": str(len(rows)),
        "W-L (win %)": wl(rows),
        "queen died": share(rows, lambda r: r["q_us"] is not None),
        "queen died by r100": share(rows, lambda r: r["q_us"] is not None and r["q_us"][0] <= 100),
        "our dragons at r100 (mean)": mean(r["n100_us"] for r in rows),
        "their dragons at r100 (mean)": mean(r["n100_them"] for r in rows),
        "our peak dragons (mean)": mean(r["peak_us"] for r in rows),
        "no_valid_action deaths / game": mean(nva),
        "end reasons of losses": ", ".join(f"{k} {v}" for k, v in ends.most_common()) or "-",
        "CPU max instructions": f"{max((r['ins_max'] for r in rows), default=0) / 1e6:.1f}M",
        "games with exceeded / tle": f"{sum(r['exceeded'] > 0 for r in rows)} / {sum(r['tle'] > 0 for r in rows)}",
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("--since")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    since = a.since
    rec = os.path.join(a.new, "challenges.json")
    if since is None and os.path.exists(rec):
        since = json.load(open(rec)).get("active_at")
    old, _ = load(a.old, None, not a.all)
    new, dropped = load(a.new, since, not a.all)
    names = [os.path.basename(os.path.normpath(f)) for f in (a.old, a.new)]
    ids = [int(n.split("-")[0]) for n in names]
    subs = {s["id"]: s for s in json.loads(pull.fetch(f"{pull.API}/submissions"))}

    kind = "all" if a.all else "ranked"
    out = [f"# {names[0]} vs {names[1]} ({kind} games)", ""]
    if since:
        out += [f"{names[1]}: games requested before {since} dropped ({dropped}).", ""]
    out += [f"| metric | {names[0]} | {names[1]} |", "|---|---|---|",
            f"| API rating | {subs.get(ids[0], {}).get('rating')} | {subs.get(ids[1], {}).get('rating')} |"]
    mo, mn = metrics(old), metrics(new)
    out += [f"| {k} | {mo[k]} | {mn[k]} |" for k in mo]

    by_o, by_n = collections.defaultdict(list), collections.defaultdict(list)
    for r in old:
        by_o[r["opp"]].append(r)
    for r in new:
        by_n[r["opp"]].append(r)
    both = sorted(set(by_o) & set(by_n))
    out += ["", f"## Opponents both played ({len(both)})", "",
            f"| opponent | {names[0]} | {names[1]} |", "|---|---|---|"]
    out += [f"| {o} | {wl(by_o[o])} | {wl(by_n[o])} |" for o in both]
    pooled_o = [r for o in both for r in by_o[o]]
    pooled_n = [r for o in both for r in by_n[o]]
    out.append(f"| **all of them** | {wl(pooled_o)} | {wl(pooled_n)} |")
    # the headline table mixes opponent strength in (challenges go to the top teams); this one doesn't
    po, pn = metrics(pooled_o), metrics(pooled_n)
    out += ["", "### The same metrics on those opponents only", "",
            f"| metric | {names[0]} | {names[1]} |", "|---|---|---|"]
    out += [f"| {k} | {po[k]} | {pn[k]} |" for k in po]

    maps_o, maps_n = (subs.get(i, {}).get("byMap") or {} for i in ids)
    games_n = collections.defaultdict(list)
    for r in new:
        games_n[r["map"]].append(r)
    out += ["", "## Map ratings (API; a new version inherits the old one's, so read trends, not an A/B)", "",
            f"| map | {names[0]} | {names[1]} | change | {names[1]} games |", "|---|---|---|---|---|"]
    for mp in sorted(set(maps_o) | set(maps_n)):
        ro, rn = (maps_o.get(mp) or {}).get("rating"), (maps_n.get(mp) or {}).get("rating")
        delta = f"{rn - ro:+d}" if isinstance(ro, int) and isinstance(rn, int) else "-"
        out.append(f"| {mp} | {ro} | {rn} | {delta} | {wl(games_n[mp])} |")
    print("\n".join(out))


if __name__ == "__main__":
    main()
