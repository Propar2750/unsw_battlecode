# cpp-port: merge

User's request, verbatim:

> switch to c++ make the entire ourbot into c++ ,make a proper spec and plan on how you should go about switching our entire bot to c++
>
> the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)

Python source: `bots/ourbot/merge.py` (tag v22). C++: `cpp/merge.{hpp,cpp}`, `namespace merge`.

**Scope:** `merging` (Task 17: `intel.Intel.send` needs it), then `suicide_now`, `walk` and `walk_dir` (Task 23).

**State:** none of its own. Reads `intel::board.merge_msgs`; updates `communication::merge_target` (via `hear`); fills the safety caches (`enemy_check`, `safe_check`) and the protocol (`movement::step`); DEBUG `MERGE suicide` / `MERGE walk` LOG lines.

| Python | C++ | Return | Behaviour / edge cases |
|---|---|---|---|
| `merging(now)` :29 | `bool merging(int now)` | bool | `now >= Constants::MAX_ROUNDS - hp::MERGE_ROUNDS` (500 - 75 = 425 by default). Reads `hp::MERGE_ROUNDS` at call time (a case can change it). No state. |
| `suicide_now(ct, m, now)` :34 | `bool suicide_now(Controller&, const Map&, int now)` | bool | `merge_target.hear(board.merge_msgs, now, length)` first (always, even if no suicide), then `should_suicide(msgs, pos.x, pos.y, length, m.w, m.h)`. True: DEBUG `LOG MERGE suicide <now> <length>`. |
| `walk(ct, m, tiles, head, now)` :53 | `bool walk(Controller&, const Map&, const vector<int>& tiles, int head, int now)` | bool | `merge_target.get(now, length)` None: false (a returned tuple is never empty, so `not t` is only None). `walk_dir` < 0: false. DEBUG `LOG MERGE walk <now> <tx> <ty> <d>`, then `movement::step(ct, m, head, d, now, NORMAL)`; true even if step sends nothing. |
| `walk_dir(m, body_tiles, head, now, tx, ty)` :67 | `int walk_dir(const Map&, const vector<int>& body_tiles, int head, int now, int tx, int ty)` | direction or -1 | head < 0 or empty body: -1. `cheb(idx)`: wrapped Chebyshev with `idx % w`, `idx // w` (idx >= 0: head and A* tiles; ported with py_mod / py_floordiv anyway). near <= 1: -1. `reach = r if near > r else 1`. `avoid` = neighbours n of head (N, E, S, W, **including negative n**) with `enemy_check(m, n, now, body_tiles, NORMAL)`, called in that order. `astar_toward(m, head, m.idx(tx, ty), now, goal = cheb(idx) <= reach, MERGE_WALK_MAX_NODES, &avoid)` (an empty set is "no avoid"). d < 0: -1. `step = nbr[hb + d]`; `safe_check(m, body_tiles, [step], now, eat = bool(pearl[step]), NORMAL) == NO_WAY_BACK`: -1 (pearl read with py_at, Python's negative wrap). Else d. |
