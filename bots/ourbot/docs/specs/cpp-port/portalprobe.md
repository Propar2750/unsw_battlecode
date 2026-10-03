# cpp-port: portalprobe

User's request, verbatim:

> switch to c++ make the entire ourbot into c++ ,make a proper spec and plan on how you should go about switching our entire bot to c++
>
> the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)

Python source: `bots/ourbot/portalprobe.py` (tag v22). C++: `cpp/portalprobe.{hpp,cpp}`, `namespace portalprobe`. Plan Task 18.

## State (`Probe.__slots__` order)

| Python | C++ | Notes |
|---|---|---|
| `sent` | `vector<int>` (a Python tuple) | directions probed last turn, ascending d. |
| `sent_from` | `int` | head they left from; `read` never resets it. |
| `self_expected` | `int` | |
| `wall_dirs`, `avoid_dirs` | `std::set<int>` | small-int sets (0..3): CPython iterates them in ascending order too. |
| `peers` | `vector<tuple<int,int,int,int>>` | (d, length, stuck, intent), heard order. |
| `next_dir` | `int` | written by movement.sprint (ported later); `read` resets it to -1. |
| `log` | `vector<PyLogLine>` | DEBUG lines main prints; `reset` empties it, `read` only appends. |
| `probe` :185 | `inline Probe probe` | the singleton. |

Reads `intel::board.probes` and calls `intel::board.queen_xy` (which may forget the queen). Writes `m.reserved` (a new union).

## Functions (callee first)

| Python | C++ | Return | Hazards / edge cases |
|---|---|---|---|
| `Probe.__init__` :51 | `Probe()` (member defaults == `reset()`) | | no cases (import only); hand test that it encodes like `reset()`. |
| `Probe.reset` :54 | `void reset()` | | every field to its default, `log` emptied. |
| `_stuck(m, tiles, head, now)` :149 | `bool _stuck(const Map&, const vector<int>& tiles, int head, int now)` | bool | portal edges skipped; a step is free iff `nbr >= 0`, not in `tiles[1:]` (tail moves off), not in `m.reserved`, and not (`occ != 0` and `now - last_seen <= 0`). Any free step → false. |
| `_hits_self(m, tiles, head, d, now)` :166 | `int _hits_self(const Map&, const vector<int>& tiles, int head, int d, int now)` | 0/1 | at most `w + h` steps over `nbr`: `t < 0` → 0; `t` in tiles → 1; `last_seen != now` or `occ != 0` → 0; cap reached → 0. |
| `Probe.read(ct, m, now, pol)` :65 | `void read(Controller&, Map&, int now, const Policy&)` | | see "read order". |
| `Probe.send(ct, m, body, now, pol)` :124 | `bool send(Controller&, const Map&, const SelfBody&, int now, const Policy&)` | bool | see "send order". |

`pol is policy.QUEEN` (:75, :127) is `&pol == &policy::QUEEN`.

### read order (:67-122)

1. `next_dir = -1`; `wall_dirs`, `avoid_dirs`, `peers` emptied.
2. `sent`, `heard = intel.board.probes`. Return with `sent = ()` if both are empty, `!PORTAL_PROBE`, or the queen.
3. `sent = ()`, `expected = self_expected`, `self_expected = 0`. `portal` = d (0..3) with `edge == 3`; `unknown` = those with `nbr == -2`.
4. Each heard (x, y, length, stuck, intent): off-map dropped; our own head tile dropped; `d` = first portal d whose `nbr` is that tile, else -1; d >= 0 → wall + peer; else exactly one unknown exit → that is a wall (no peer). DEBUG: `("PORTAL peer", now, d, "x,y", "len=L", "stuck=s", "intent=i")` for every packet that got past the two drops (d may be -1).
5. `q = intel.board.queen_xy(now)` (side effect: may forget her); on map → every portal d whose `nbr` is her head is a wall.
6. If `sent` and `sent_from == head`: `dragons = ally + ally_head + enemy + enemy_head - expected`; `level1 = dragons > 0`; `level1 && ct.get_length() > PORTAL_SMALL_LENGTH` → `avoid_dirs = set(sent) - walls`. DEBUG: per sent d, `("PORTAL", now, d, "L<lvl>", "echo=k,a,ah,e,eh", "self=<expected>")`, lvl 2 if d is a wall, else 1 if level1, else 0.
7. walls non-empty → `wall_dirs = walls`; their exits with `nbr >= 0` are unioned into `m.reserved` (a new set; skipped if none). `peers = peers`.

### send order (:127-146)

False (nothing sent) if `!PORTAL_PROBE`, the queen, `predicted` None/empty, or `predicted[-1] < 0`. `neck = predicted[-2]` (or -3 for a 1-tile body). `dirs` = d in 0..3 with `edge == 3` and `nbr != neck`; none → false. Else one `encode_probe(x, y, len, stuck, d == next_dir)` per d **in d order**, `ct.send_sonar(DIRS[d], word)`; `sent = dirs`, `sent_from = head`, `self_expected = Σ _hits_self`; true (main then skips `intel.board.send`: a probe turn sends nothing else).
