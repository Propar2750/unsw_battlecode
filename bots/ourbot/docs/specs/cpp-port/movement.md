# cpp-port: movement

User's request, verbatim:

> switch to c++ make the entire ourbot into c++ ,make a proper spec and plan on how you should go about switching our entire bot to c++
>
> the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)

Python source: `bots/ourbot/movement.py` (Task 20). C++: `cpp/movement.{hpp,cpp}`.

**State.** movement has no state of its own. It reads `Map.nbr/edge/occ/last_seen/pearl/reserved/w/h` (and `is_self`/`is_enemy`), `portalprobe::probe.wall_dirs`, `hp::QUEEN_FALLBACK_SPLIT`, `hp::SPRINT_MAX_CHECKS`, `config::DEBUG`, and the Policy fields. It writes `portalprobe::probe.next_dir` (sprint :402, :407), `actions::_sent` (through `actions::move` / `moves` / `split`), `intel::board.distress` (through `call_distress`), the safety caches (through enemy_check, friendly_check and safe_check), and protocol lines (`MOVE`, `SPLIT`, `LOG`, and call_distress's output).

**Constants.**
- `DIRS` = `[N, E, S, W]`. It is a `std::array<unswbc::Direction, 4>`, and every index `DIRS[d]` is a `py_at`. Python wraps a negative `d`: `DIRS[-1]` is WEST.
- `DIR_INT` = `{Direction: index}`. It is a constexpr object with `operator[](Direction)`, so `movement::DIR_INT[ct.get_dir()]` reads as in Python.

**Containers.**
- `body_tiles`, `dirs` and the entries of `bodies` are Python lists, so they are `std::vector<int>`.
- `targets` is only tested for membership (Python passes `()` or a set), so it is a `std::set<int>`.
- `ignore_heads` goes straight to safety, which takes a `std::vector<int>` and does not depend on its order.
- C++ cannot put a defaulted parameter before a non-defaulted one. So `targets` and `room_check` have no default, and the defaults start at `ignore_heads` (as with `eat` in safety).

**Slot indexing.** `nbr[slot]` and `edge[slot]` use `py_at` wherever `slot` can be negative: a `head < 0` passed to `why_not`, or a `d < 0`. Python wraps such an index. In the bot, every caller checks `head >= 0` and passes a `d` in 0..3, so the wrap never happens in a game.

| Python | C++ | Return | Hazards / edge cases |
|---|---|---|---|
| `why_not(m, head, d, now, *, pol)` :46 | `std::string why_not(const Map&, int, int, int, const Policy&)` | `""`, `"portal"`, `"kelp"`, `"self"`, `"dragon"` or `"queen"` | The order is: `wall_dirs` non-empty and `d` in it -> "portal"; `nbr == -1` -> "kelp"; `not cross_portals and edge == 3` -> "portal"; `nbr == -2` -> "" if `cross_unknown_portals` else "portal"; `is_self` -> "self"; `occ and now - last_seen <= 0` -> "dragon"; in `reserved` -> "queen"; else "". `slot = head*4 + d` uses `py_at`. |
| `can_move(...)` :85 | `bool can_move(...)` | bool | `why_not(...).empty()`. |
| `first_safe(m, head, d, now, *, pol)` :90 | `int` | d or -1 | It tries `d, (d+1)&3, (d+3)&3, (d+2)&3`, in that order. `&` on a negative `d` gives the same result in both languages (two's complement). `d` itself is tried unmasked. |
| `last_resort(m, head, now, *, pol)` :101 | `int` | d or -1 | `head < 0` or `not may_trade` -> -1. For d = N, E, S, W: `nxt >= 0 and (occ[nxt] & 4) and is_enemy(nxt, now, 0)` -> d. The `& 4` is parenthesised. |
| `portal_step(m, head, now)` :120 | `int` | d or -1 | `head < 0` -> -1. For d = N, E, S, W with `edge == 3`: a linked exit (`n >= 0`) that passes `can_enter(m, n, 1, now)` returns d at once; an exit with `n == -2` is remembered, and only the first such d counts; any other n is skipped. The result is the remembered unknown d, else -1. |
| `trapped(ct, m, head, now, *, pol)` :155 | `std::string trapped(Controller&, const Map&, int, int, const Policy&)` | "split", "portal", "trapped" or "none" | `std::get<0>(_trapped(...))`. |
| `_trapped(ct, m, head, now, pol)` :190 | `std::tuple<std::string,int> _trapped(...)` | (what, d) | `queen = &pol == &policy::QUEEN` (identity: an inline copy of QUEEN is not the queen). k = `QUEEN_FALLBACK_SPLIT` if queen, else `ct.get_length() - 2`. If `ct.can_split(k)`: `actions::split`, then (queen only) `intel::board.call_distress(ct, m, head, now)` -> ("split", -1). Then (queen only) `portal_step`; if d >= 0: DEBUG `LOG QUEEN portal <now> <d>`, `actions::move` -> ("portal", d). Then `last_resort`; if d >= 0: move -> ("trapped", d). Else ("none", -1). |
| `step(ct, m, head, d, now, *, pol)` :214 | `int` | d sent or -1 | If `why_not` gives a reason: DEBUG `LOG MOVE bad <now> dir <d> <reason> <pol.name>`, then `first_safe`. If that gives -1: `_trapped`, DEBUG `LOG MOVE trapped <now> <what> <alt>`, and return alt. `DIRS[d]` uses `py_at`. |
| `sprint_steps(m, body_tiles, head, dirs, now, targets=(), room_check=False, *, pol, ignore_heads=(), friendly=True)` :242 | `std::vector<int> sprint_steps(const Map&, const vector<int>&, int, const vector<int>&, int, const std::set<int>&, bool, const Policy&, const vector<int>& = {}, bool = true)` | prefix of dirs | `head < 0`, empty dirs or empty body -> []. `bubble = sprint_radius < VISION_RADIUS`. `hy, hx = divmod(head, w)` (head >= 0). `cap = min(len(dirs), free_steps(len(body)))`. Per step, in order: `no_portals and edge == 3` -> break. `nxt == -2 and i == 0` -> `[d]` if `cross_unknown_portals and d not in wall_dirs`, else []. Then the short-circuit chain `nxt < 0`, `(i and edge == 0)`, `last_seen != now`, `nxt in body`, `occ`, `nxt in reserved` -> break. Then (bubble only) `dx, dy = py_mod(nx - hx, w), py_mod(ny - hy, h)` (:334), and if `(dx > r and w - dx > r) or (dy > r and h - dy > r)` -> break. Each step builds a new body (`body + [nxt]`, minus the tail unless `pearl[nxt]`), so the entries of `bodies` never alias. Then `_shorter(..., len(bodies), ...)`. |
| `_shorter(m, body_tiles, bodies, top, dirs, now, targets, room_check, pol, ignore_heads=(), friendly=True)` :346 | `std::vector<int>` | `dirs[:k]` or [] | `top < 1` -> []. `ks = range(top, max(top - SPRINT_MAX_CHECKS, 0), -1)`, longest first. When `SPRINT_MAX_CHECKS <= 0`, ks is empty and `ks[-1]` raises IndexError, so C++ uses `py_at(ks, -1)` and throws. If `ks[-1] != 1`, 1 is appended. The first k whose `_end_ok` passes gives `dirs[:k]`, sliced with Python's clamp. |
| `_end_ok(m, body_tiles, bodies, k, now, targets, room_check, pol, ignore_heads=(), friendly=True)` :360 | `bool` | bool | `final = bodies[k-1]` and `end = final[-1]` (both `py_at`). `end in targets and not pearl[end]` -> False (`pearl[end]` is a `py_at`). `before` = `bodies[k-2]` if k >= 2, else `body_tiles`. Then, in order: `enemy_check(m, end, now, before, pol, ignore_heads)` -> False; `friendly and friendly_check(...)` -> False; `room_check and safe_check(m, final, [], now, false, pol) == NO_WAY_BACK` -> False. Else True. |
| `sprint(ct, m, body_tiles, head, dirs, now, targets=(), room_check=False, *, pol, ignore_heads=(), friendly=True)` :383 | `std::vector<int> sprint(Controller&, ...same as sprint_steps)` | dirs sent | k = `sprint_steps`. If `len(k) >= 2`: DEBUG `LOG SPRINT <now> [a, b, ...]`, then `actions::moves`, then `probe.next_dir = dirs[len(k)]` if `len(k) < len(dirs)` else -1, and return k. Else, empty dirs -> [] (next_dir is untouched). Else `sent = step(ct, m, head, k[0] if k else dirs[0], now, pol)`, then `next_dir = dirs[1]` if `sent == dirs[0] and len(dirs) >= 2` else -1, and return `[sent]`, or [] if sent < 0. |

## Monkeypatched tests

Many test_movement tests monkeypatch safety functions, and those produced no cases. Every function has golden cases. The hand tests (`cpptests/test_movement.cpp`) cover:
- the `SPRINT_MAX_CHECKS <= 0` crash;
- the negative-`%` wrap in the bubble;
- `last_resort`'s `& 4` with an occ whose bit 2 is 0 or 1, on both teams;
- the queen identity: an inline copy of QUEEN is not the queen;
- `DIRS[-1]`.
