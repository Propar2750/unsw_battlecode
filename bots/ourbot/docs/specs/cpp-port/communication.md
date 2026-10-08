# cpp-port: communication

User's request, verbatim:

> switch to c++ make the entire ourbot into c++ ,make a proper spec and plan on how you should go about switching our entire bot to c++
>
> the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)

Python source: `bots/ourbot/communication.py`. C++: `cpp/communication.{hpp,cpp}`. State: `merge_target` (Task 7).

## Bit layout (u64)
`type` bits 63..61 (1 QUEEN_POS .. 7 PORTAL_PROBE; 0 never sent), payload from bit 60 downward in field order, `check` = `popcount(word >> 6)` in bits 5..0.
- 1 QUEEN_POS: x6 y6 r4(2) at shifts 55, 49, 47.
- 2 ENEMIES: n-1 (2) at 59, three (x6,y6) slots at 53-12i / 47-12i, r4 at 21, qx 15, qy 9, qr4 7. (Superseded 2026-10-09, spec 2026-10-09-enoptl §8: 2 slots of (x6, y6, length5 capped at 31, sure1), n-1 >= 2 rejected; see `communication.hpp`. `reported_danger` does not read the lengths.)
- 3 STATUS: x 55, y 49, length10 at 39 (capped 1023 on encode).
- 4 DISTRESS: n-1 at 59, three 16-bit ids at 43-16i.
- 5 PEARL_CLAIM: x 55, y 49.
- 6 QUEEN_CLAIM: qx 55, qy 49, qr4 47, cx 41, cy 35.
- 7 PORTAL_PROBE: x 55, y 49, length10 39, stuck 38, intent 37.

| Python | C++ | Edge cases |
|---|---|---|
| `checksum(word)` :87 | `int checksum(uint64_t)` | `std::popcount(word >> 6)`. |
| `_seal(typ, fields)` :92 | `uint64_t _seal(int, const vector<pair<int64_t,int>>&)` | each value `& ((1<<bits)-1)` as two's complement (negative wraps), done in uint64 arithmetic; fields running past bit 0 throw (Python: negative shift ValueError). |
| `encode_queen/status/claim/queen_claim/probe` | same names, `uint64_t` results | status/probe length `min(length, 1023)`; probe `stuck & 1`, `intent & 1`; x, y masked to 6 bits. |
| `encode_enemies(xys, rnd, qx, qy, qrnd)` :107 | takes `vector<pair<int,int>>` | first 3 only; an EMPTY list packs n-1 = -1 -> 3 (decodes to None); unused slots 0. |
| `encode_distress(ids)` :135 | `vector<int>` | first 3; empty -> n-1 = 3 (None on decode); ids masked to 16 bits. |
| `decode(word)` :169 | `optional<Decoded>` (variant of one struct per type; type = index + 1) | None for: check mismatch; n-1 == 3 for ENEMIES/DISTRESS; type 0. `word < 0` and `word >> 64` cannot occur for a uint64 (the case adapter maps a recorded negative word to None). |
| `send_all(ct, word)` :211 | `void send_all(Controller&, uint64_t)` | `ct.send_sonar(d, word)` for N, E, S, W in that order; helper prints `SONAR d word`. |
| `should_suicide(msgs, x, y, length, w, h)` :217 | `bool` | only strictly longer allies; `abs(dx) % w` then `min(dx, w-dx) <= 3` on both axes; none -> False; w or h of 0 throws (Python ZeroDivisionError). |
| `MergeTarget.__init__` | default constructor (`best` empty) | |
| `MergeTarget.hear(msgs, now, length)` :248 | `void hear(...)` | `n > length and n >= best-so-far`: the LAST of equal length wins; any longer message this turn replaces the old target even if shorter than it; none: drop the old one when `now - heard > MERGE_TARGET_MAX_AGE`. |
| `MergeTarget.get(now, length)` :259 | `optional<pair<int,int>>` | None when absent, older than MAX_AGE, or `len <= length`. |

State: `MergeTarget.best`, read/written by hear and get; `communication.merge_target` singleton. Everything else is pure or prints through the Controller.
