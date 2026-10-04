"""Writes the Search.run reference table for bots/ourbot/tests/test_pathfinding.cp (Task 14).

> "switch to c++ make the entire ourbot into c++ ,make a proper spec and plan on how you should go about switching our entire bot to c++"
>
> "the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)"

Search.run with a goal or cross callable is never recorded by the tracer, but its call order is spec §6.2's
trap (callers count goal calls as caps). This script builds seeded random boards (kelp, seen-open edges,
linked and unlinked portals, unseen edges, other dragons, our body or a VirtualBody, a reserved ring, avoid_first), then
runs 3 queries in a row on one Search: each with a goal that turns True on its k-th call (or never, or
None), a cross that does the same, and a max_dist. It logs every goal call (1, idx, t) and cross call
(2, cur, nxt) in order, each query's found, and the final order, queue, unseen_skipped and the
dist / first / parent of every reached tile, and prints a 64-bit FNV-1a hash of that sequence per board.

    env -u PYTHONPATH .venv/bin/python tools/cppport/gen_search_run_table.py > bots/ourbot/tests/search_run_table.inc
"""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pyref  # noqa: E402

sys.path.insert(0, str(pyref.require()))      # the v22 Python bot (bots/ourbot is C++ since the cutover)
from mapping import Map, pack_occ  # noqa: E402
from pathfinding import Search, VirtualBody  # noqa: E402

MASK = (1 << 64) - 1


def fnv(seq):
    h = 1469598103934665603
    for x in seq:
        h = ((h ^ (x & 0xFFFFFFFF)) * 1099511628211) & MASK
    return h


def opens(slot, pct, seed):
    return ((slot * 2654435761 + seed) & 0xFFFFFFFF) % 100 < pct


def cpp_list(xs):
    return "{" + ",".join(str(x) for x in xs) + "}"


def nth_true(k, log, tag):
    calls = [0]

    def f(a, b):
        log.extend((tag, a, b))
        calls[0] += 1
        return calls[0] == k
    return f


def main():
    rng = random.Random(1414)
    rows = []
    while len(rows) < 300:
        w, h = rng.randint(7, 12), rng.randint(7, 12)
        n = w * h
        kelp = [rng.randrange(4 * n) for _ in range(rng.randint(0, n // 2))]
        open_pct, open_seed = rng.choice((0, 50, 90, 100)), rng.randrange(1000)
        portals = []
        for pid in range(rng.randint(0, 2)):
            portals += [rng.randrange(4 * n), rng.randrange(4 * n), 50 + pid]
        if rng.random() < 0.3:                        # a portal whose exit we haven't seen (nbr -2)
            portals += [rng.randrange(4 * n), -1, 60]
        occ = [rng.randrange(n) * 2 + rng.choice((0, 1)) for _ in range(rng.randint(0, n // 8))]
        start = rng.randrange(n) if rng.random() > 0.03 else -1
        body = []
        if start >= 0:
            body, cur = [start], start
            for _ in range(rng.randint(0, 8)):
                cur = (cur + rng.choice((1, -1, w, -w))) % n
                if cur in body:
                    break
                body.append(cur)
        reserved = rng.sample(range(n), rng.randint(0, 4)) if rng.random() < 0.3 else []
        vb = None
        if rng.random() < 0.3:
            vb = [rng.randrange(n) if rng.random() > 0.1 else -1 for _ in range(rng.randint(0, 8))]
        known_only = rng.random() < 0.3
        portals_flag = rng.random() < 0.7
        max_age = rng.choice((0, 0, 1, -1))
        avoid = None
        if start >= 0 and rng.random() < 0.3:
            avoid = sorted({Map(w, h).nbr[start * 4 + d] for d in range(4) if rng.random() < 0.5} | {-1})
        queries = [(rng.choice((-1, 0, 1, 2, 5, 20)), rng.choice((-1, -1, 0, 1, 3)), rng.choice((-1, -1, 0, 1, 2, 4)))
                   for _ in range(3)]

        m = Map(w, h)
        m.last_seen = [1] * n
        for s in range(4 * n):                        # seen-open edges, so known_only has something to follow
            if opens(s, open_pct, open_seed):
                m.set_edge(s // 4, s % 4, 1, -1)
        for s in kelp:
            m.set_edge(s // 4, s % 4, 2, -1)
        for i in range(0, len(portals), 3):
            m.set_edge(portals[i] // 4, portals[i] % 4, 3, portals[i + 2])
            if portals[i + 1] >= 0:
                m.set_edge(portals[i + 1] // 4, portals[i + 1] % 4, 3, portals[i + 2])
        for o in occ:
            m.occ[o // 2] = pack_occ(1, 0, 0, 7)
            m.last_seen[o // 2] = o % 2
        L = len(body)
        for k, idx in enumerate(body):
            m.self_seq[idx] = L - 1 - k
        m.head_seq, m.my_length = (L - 1, L) if L else (0, 0)
        m.reserved = set(reserved)

        s = Search(m, start, 1, max_age, VirtualBody(vb) if vb is not None else None, known_only,
                   set(avoid) if avoid is not None else None, portals_flag)
        seq = []
        for gk, ck, md in queries:
            log = []
            goal = nth_true(gk, log, 1) if gk >= 0 else None
            cross = nth_true(ck, log, 2) if ck >= 0 else None
            s.run(goal, md, cross)
            seq += log + [-7, s.found]
        seq += s.order + [-10] + list(s.queue) + [-11, int(s.unseen_skipped)]
        for idx in s.order:
            seq += [s.dist[idx], s.first[idx], *s.parent[idx]]
        rows.append("    {%d,%d,%s,%d,%d,%s,%s,%s,%d,%s,%s,%s,%s,%s,%s,%d,%s,%s,%dull}," % (
            w, h, cpp_list(kelp), open_pct, open_seed, cpp_list(portals), cpp_list(occ), cpp_list(body), start,
            cpp_list(reserved), "true" if vb is not None else "false", cpp_list(vb or ()),
            "true" if known_only else "false", "true" if portals_flag else "false", cpp_list(avoid or ()),
            max_age, "true" if avoid is not None else "false",
            cpp_list(x for q in queries for x in q), fnv(seq)))
    print("// Generated by tools/cppport/gen_search_run_table.py: Python's Search.run call log on seeded random boards.")
    print("// w, h, kelp slots, open_pct, open_seed (slot open iff ((slot*2654435761 + seed) mod 2^32) % 100 < pct), portals (slot, slot or -1, pid)..., occ (idx*2 + last_seen), body (head")
    print("// first), start, reserved, has_vb, vb tiles, known_only, portals, avoid, max_age, has_avoid,")
    print("// queries (goal_k, cross_k, max_dist)..., FNV-1a of the log")
    print("\n".join(rows))


if __name__ == "__main__":
    main()
