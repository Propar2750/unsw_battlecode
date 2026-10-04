# cpp-port: splitting

User's request, verbatim:

> switch to c++ make the entire ourbot into c++ ,make a proper spec and plan on how you should go about switching our entire bot to c++
>
> the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)


Python source: `bots/ourbot/splitting.py`. C++: `cpp/splitting.{hpp,cpp}`. State: none; reads `Map.pearl/last_seen/next_spawn/edge/nbr/occ`, `hp::SPLIT_*`, `EAT_FIRST_*`, `PAST_FEW_ROUNDS`, `config::DEBUG`; writes only protocol lines (`LOG ...`).

| Python | C++ | Return | Hazards / edge cases |
|---|---|---|---|
| `decide(ct, m, body, now, *, pol)` :29 | `int decide(Controller&, const Map&, const SelfBody&, int, const Policy&)` | k or 0 | `not pol.may_split` -> 0 (before any ct call). Round >= SPLIT_UNTIL_ROUND or L < SPLIT_MIN_LEN -> 0. head = `m.idx(pos)`. `h - t > EAT_FIRST_MARGIN` strict: DEBUG `LOG SPLIT eat-first now h t`, return 0. `ct.can_split(k)` false -> 0 (no log). Else DEBUG `LOG SPLIT rule1 now k L H=<h> T=<t>`, return k. |
| `is_candidate(m, idx, now, arrive)` :64 | `bool is_candidate(const Map&, int, int, int)` | bool | `pearl and now - last_seen <= PAST_FEW_ROUNDS`; else `0 < next_spawn <= arrive` (-1 never and 0 unknown are false). |
| `head_pearls(m, tiles, head, now, length)` :78 | `int head_pearls(...)` | int | head < 0 or empty tiles -> 0. depth = `min(free_steps(length), EAT_FIRST_MAX_STEPS)`. eats = `pearl[idx]`; ok = `last_seen == now and (step == 0 or edge[slot] != 0)`. Body copied (tiles may hold -1). |
| `tail_pearls(m, tiles, now, k)` :100 | `int tail_pearls(...)` | int | empty tiles or `tiles[0] < 0` -> 0. child = `reversed(tiles[:k])` (tail first, its head last), parent = `{t for t in tiles[k:] if t >= 0}` as blocked; eats = `is_candidate(m, idx, now, now)`; ok always true. Slice bounds follow Python for k > len and negative k. |
| `_most_pearls(m, start, body, blocked, depth, now, eats, ok)` :121 | `int _most_pearls(..., std::function)` | int | DFS up to `depth`, result is a max so neighbour order is irrelevant. Skips n < 0, blocked, in body (simulated: head added, tail dropped unless eaten), `occ[n] and last_seen[n] == now`, or `not ok(n, step, slot)` (checked last, short-circuit). Zero golden cases (callables); hand test `cpptests/test_splitting.cpp`. |
