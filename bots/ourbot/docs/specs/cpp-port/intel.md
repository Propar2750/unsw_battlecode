# cpp-port: intel

User's request, verbatim:

> switch to c++ make the entire ourbot into c++ ,make a proper spec and plan on how you should go about switching our entire bot to c++
>
> the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)

Python source: `bots/ourbot/intel.py` (tag v22). C++: `cpp/intel.{hpp,cpp}`, `namespace intel`. Plan Task 17.

## State

| Python | C++ | Notes |
|---|---|---|
| `claimed: dict[int, int]` :60 | `inline PyDict<int,int> claimed` | tile -> last round skipped. `pearls::claimed` is a reference to it; never rebound, only `set`. Insertion order kept (an overwrite keeps the slot). |
| `Intel.merge_msgs` | `vector<tuple<int,int,int>>` | (x, y, length). Python rebinds a new list each update; C++ clears (nobody holds an alias). |
| `Intel.probes` | `vector<tuple<int,int,int,int,int>>` | PORTAL_PROBE words (x, y, length, stuck, intent), inbox order. |
| `Intel.queen` | `optional<tuple<int,int,int>>` | (x, y, round) or None. |
| `Intel.reported` | `vector<int>` | first-heard order (the dict's insertion order, §6.4). Only the queen writes it; a normal dragon's stays as it was. |
| `Intel.distress` | `vector<int>` | ids. |
| `Intel.doomed`, `claim`, `last_claim` | `bool`, `int`, `int` | |
| `board` :427 | `inline Intel board` | the singleton. |

Writes outside the module: `m.reserved` (replaced every `update`); `claimed`.

## Functions (callee first)

| Python | C++ | Return | Hazards / edge cases |
|---|---|---|---|
| `_cheb(m, a, b)` :63 | `int _cheb(const Map&, int a, int b)` | wrapped Chebyshev | `divmod` via `py_floordiv`/`py_mod` (operands are tiles, never negative in the bot; kept Python-exact anyway). |
| `_manh(m, a, b)` :73 | `int _manh(const Map&, int a, int b)` | wrapped Manhattan | same. |
| `Intel.__init__` :109 | `Intel()` (default member values == `reset()`) | | no cases (import only); hand test: a fresh `Intel` encodes the same as one after `reset()`. |
| `Intel.reset` :112 | `void reset()` | | every field to its default. |
| `Intel._hear_claim(x, y, w, h, now)` :240 | `void _hear_claim(int,int,int,int,int)` | | off-map (x >= w or y >= h) dropped; `t == last_claim` dropped; `claimed.get(t,-1) < until` → `claimed[t] = until` (a repeat extends, never shortens; overwrite keeps dict position). |
| `Intel.ring(m, now)` :256 | `std::set<int> ring(const Map&, int now) const` | set of tiles | queen None or `q[2] != now` → empty. `m.nbr[b:b+4]` is a Python slice: emulated (clamped, negative start wraps) so an odd `b` can't read out of range. |
| `Intel._offer(x, y, rnd)` :280 | `void _offer(int,int,int)` | | `>=`: among equal rounds the LAST offered wins (§6.6). |
| `Intel._look(m, now)` :285 | `void _look(const Map&, int now)` | | first ally head in `m.ally_heads` order with `occ >> 5 <= 1` is offered with round `now`, then return. |
| `Intel.update(ct, m, now, pol)` :123 | `void update(Controller&, Map&, int now, const Policy& pol)` | | see "update order". |
| `Intel.call_distress(ct, m, head, now)` :306 | `void call_distress(Controller&, const Map&, int head, int now)` | | N,E,S,W; `nbr < 0` skipped; `occ != 0 && last_seen == now && ((occ >> 1) & 1) == my_team` (C++ `==` binds tighter than `&`: parenthesised); id `!= ct.get_id()` and not already listed. head < 0: `distress = []`. Called by movement (ported later). |
| `Intel.queen_xy(now)` :334 | `optional<tuple<int,int>> queen_xy(int now)` | (x, y) or None | `now - q[2] > QUEEN_POS_MAX_AGE` → forgets (`queen = None`) and returns None. |
| `Intel.enemies_near_queen(m, q, now)` :344 | `vector<pair<int,int>> enemies_near_queen(const Map&, const tuple<int,int>& q, int now) const` | list of (x, y) | `enemy_view` order, skip `!(occ & 4)`, repeats, `last_seen != now`; keep cheb <= ENEMY_REPORT_RADIUS; sort by (cheb, manh, t) (t unique, so a plain sort is exact); first MAX_REPORTED (3). |
| `Intel.send(ct, m, body, now, pol)` :366 | `void send(Controller&, const Map&, const SelfBody&, int now, const Policy& pol)` | | see "send order". |

`pol is policy.QUEEN` (:176, :397) is `&pol == &policy::QUEEN`: a `_replace` copy of QUEEN is a normal dragon (hand test `intel_update_queen_copy_is_not_the_queen`).

### update order (:173-238)

1. `distress = []`, `doomed = false`, `last_claim = claim`, `claim = -1`.
2. `is_queen`; `pos = ct.get_position()`; `merge_msgs` and `probes` emptied; `probe_on = PORTAL_PROBE && !is_queen`; `reported` a fresh insertion-ordered dict; hp values read once.
3. For each word of `ct.get_sonar_messages()` in inbox order, `decode`; None skipped:
   - PORTAL_PROBE (7): appended to `probes` only if `probe_on`; never a claim.
   - PEARL_CLAIM (5) / QUEEN_CLAIM (6): dropped whole if `!PEARL_CLAIMS`; a normal dragon `_hear_claim(msg[-2], msg[-1])` (the claim x, y); PEARL_CLAIM stops there; QUEEN_CLAIM **falls through as a QUEEN_POS** with (qx, qy, qr4).
   - DISTRESS: a normal dragon whose `ct.get_id()` is listed: `doomed = true`.
   - STATUS: appended as (x, y, length) unless (x, y) is our head.
   - QUEEN_POS: `age = py_mod(now - r4, 4)` (§6.7: now < 3); dropped if queen, `x >= w`, `y >= h` or `age > now`; `age == 0` → `merge_msgs += (x, y, MAX_LENGTH)`; `age <= QUEEN_POS_MAX_AGE` → `_offer(x, y, now - age)`.
   - ENEMIES, queen: `age = py_mod(now - r4, 4)`; if `age <= ENEMY_REPORT_MAX_AGE && age <= now`, each on-map slot `y*w+x` into `reported` (first insertion keeps its place).
   - ENEMIES, normal: queen part `age = py_mod(now - qr4, 4)`; on map, `age <= now`, `age <= QUEEN_POS_MAX_AGE` → `_offer`; never into `merge_msgs`.
4. Queen: `reported = [t in reported order if _cheb(t, head) > VISION_RADIUS]`, `m.reserved = {}`. Normal: `_look` (so seeing her beats any heard word of the same round), then `m.reserved = ring(m, now)`.

### send order (:395-423)

`head = predicted[-1]` if `predicted` is non-empty (None and [] both mean -1).
- Queen: `distress` non-empty → `send_all(encode_distress(distress))`; else head >= 0 → `send_all(encode_queen(x, y, now))`. Return.
- Normal: head >= 0 and `merge::merging(now)` → STATUS(head, len(predicted)). Else `q = queen_xy(now)` (may forget the queen); q None → PEARL_CLAIM(claim) if `claim >= 0`; else ENEMIES(xys, now, q, queen[2]) if any; else QUEEN_CLAIM(q, queen[2], claim) if `claim >= 0`; else QUEEN_POS(q, queen[2]).
- Every word goes N, E, S, W (`communication::send_all`).
