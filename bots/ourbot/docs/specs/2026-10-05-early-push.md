# Spec: early push (to the middle, then to the mirror of the birth tile)

Date: 2026-10-05
Branch: `feat/early-push` (off main b7c9840), worktree `../unsw_battlecode-early-push`
Test maps: issue #49
Status: **REVERTED** on main (branch `revert/early-push`). The code lives in tag `v29` (ladder sub 17885). Ladder
review `lab/ladder_review/v29/early_push_review.md` (v27b 60 games vs v29 151): heads 3.9 tiles nearer the centre in
r20-39, but spawn share and dragon counts unchanged, win rate flat (38% vs 38%), and on centre-poor maps spawn share
-9 pt and win rate about -22 pt. User: "yeah the map samples are small and ig we need a more robust strategy" and
"also revert the exploration change locally and i will make the older version the active version on the site". To
bring it back, revert the revert commit; don't re-merge.

## What the user said (verbatim)

> How can i implement a better exploration strategy ?

> im thinking it should a) have memory of targets b) choose targets in a way that she and all the other bots are not colliding on the same targets

> lets first focus on using target memory and forcing the bot to explore more and go towards the center and the opposing side first ,and if it cant then it shd return but how do these targets work and what the frick do i do think of some clever engineering sot hat the ideal behavior is that it is able to find the pearl rich areas faster and then obv the upper loops will work , or able to find enemies faster, while not strictly doing that

> changing layer 1 a bit ; we chose our spawn tile on the 180 degree opp side(assuming symmetry is 180deg) if we find out that is unreachable or that symmetry is different we check vertical then horizontal and if we find out all are unreachbble we fall back to our earlier targets, this will basically be our first target and we shall use A* to find the path till there .  and yeah it ends with reached, cant get there or times up . wont do anything if stalled . and yeah how does this sound

Answers to the design questions:

- "Which 'spawn tile' gets mirrored?" → **Each dragon's birth tile (Recommended)**
- "What do 'vertical' and 'horizontal' mean here?" → "doesnt matter "
- "Does the queen push too?" → **Queen too**
- "Round cut-off for 'time's up'?" → **60 (Recommended)**

> make a github issue to build a special test map for this. + i dont want the bots to wrap around and reach the other side. i want them to go through the center .

> i think a better idea is to have two starting goals , the symmetric end and the midpoint of both the current spawn location and the symmetric end. your goal is to reach both

> 1. i agree , 2. yes , 3.yeah i accept it like that .
> i dont want the no-wrap rule.

where 1-3 were:

1. M unreachable → skip M and go straight to E; E unreachable → next candidate; after the last candidate → back to
   the normal targets.
2. Symmetry resolves mid-walk to a different mapping → recompute M and E for the real mirror; if the old M was already
   reached, go straight to the new E, otherwise head for the new M.
3. On 180° maps every dragon's M is the map centre; accepted for v1.

> it looks right, tho before implementation im seeing one probable issue that what if the tiles can only be reached through portals we would waste so many turns just walking

> i can make a simple addition that if an unseen portal*2 is closer to me than my target (estimated walking distance -if some part is unseen) than i will test out the portal first.

> yeah queen just doesnt use this portal rule and go for the center. yeah go ahead.

where "go ahead" took the portal rule, the in-time rule and the queen's portal-free A* into this spec.

Out of scope (user, for later): (b) keeping dragons off each other's targets. Path planning through unlinked portals
(A* portal heuristics are shelved, #13).

## Why

v23 + v24 ladder elimination losses (`lab/ladder_review/v24/early_swarm.md`): the game is decided between r20 and
r40; in r < 100 we eat 27% of the map's spawns and they eat 60%; at r < 40 their heads are 2.7 tiles nearer the map
centre (Devil 12.1 vs 8.0). Today's explorer takes the nearest unseen tile, so dragons clear the fog near their start
first. The push sends every young dragon through the middle toward the opponent's side; the pearl steps above it
still eat whatever it walks past.

## Behaviour

New module `push.hpp` / `push.cpp`, namespace `push`. Each dragon is its own process, so namespace globals are per
dragon (like `probable::target`).

### Goals

- **Birth tile B**: the dragon's head tile on its first turn (the first round its process runs).
- **Candidates**, tried in this order: `ROT180`, `FLIP_LR`, `FLIP_TB` (the user left the two flips' order open).
- For candidate c: **E** = `symmetry::mirror_idx(m, c, B)`; **M** = the midpoint of B and E in plain map
  coordinates, no wrap: `((bx + ex) / 2, (by + ey) / 2)`, integer division. So M = the map centre
  `((w-1)/2, (h-1)/2)` for ROT180, `((w-1)/2, by)` for FLIP_LR, `(bx, (h-1)/2)` for FLIP_TB.
- The dragon walks to **M, then E**. Paths may cross the wrap border (the user dropped the no-wrap rule). M lies
  at most half the map from B on each axis, so with no walls the way to M is never shorter across the wrap: the
  M leg is what takes the dragon through the middle.
- **The queen** goes for the centre only: her push ends when M is reached (no E leg), she never uses the portal
  rule, and her A* never steps through any portal (her policy has `cross_portals = false`,
  `cross_unknown_portals = false`). A goal she can only reach by portal is "can't get there".

### Portal data (why the portal rule; throwaway script, ladder maps, every team-A start head)

| map | on foot | with portals |
|---|---|---|
| Trauma | M and E unreachable from every start | M 49-62 steps, E 98-124 |
| Default | M (centre) unreachable | M 22-26; E 2-16 on foot |
| Schooltime | 1 of 3 E unreachable, others 52-60 | E 31-40 |
| Portals | E unreachable even with portals (walled in) | - |
| Devil, Autarky, Dilemma, Slithery, QoS, Trophy | all reachable | same |

Legit on-foot walks are often far longer than the straight distance (Devil E 31-35 vs 7 across the wrap, Slithery up
to 8x), so a "path / straight distance" cap would kill the push on Devil; the in-time rule below is used instead.

### Turn order

- Normal dragons (`normal_turn::_chain`): routes → nearest → remembered → **push** → explore → probable → fallback.
- Queen (`queen_turn`): routes → nearest → remembered → **push** (M only) → explore → idle → fallback.

`push::act(ct, m, body_tiles, head, now, pol)` returns true iff it sent a move (the turn returns `"push"`).
Any earlier step that acts takes the turn and leaves the push state as it is.

### State (per dragon)

- `int birth = -1;` B. Set once, in `main.cpp` straight after `symmetry::sym.update` (so it is set on the first turn
  even when an earlier step takes that turn): `push::note_birth(head, now)`. It also stores the birth round.
- `bool done = false;` the push has ended for good.
- `int cand = -1;` the current candidate (0..2 = the symmetry ids), -1 none picked yet.
- `bool mid_done = false;` some M has been reached (in view).
- `int leg = MID or END;` the goal now being walked to.
- `int blocked = 0;` consecutive push runs where only dragons cut the current goal off.
- `int failed = 0;` bit mask of candidates given up (E cut off).

Hyperparameters (new): `PUSH = true` (on/off), `PUSH_UNTIL_ROUND = 60`, `PUSH_BLOCKED_TURNS = 5`,
`PUSH_PORTAL_FACTOR = 2` (the portal rule's 2; 0 = portal rule off).

`pathfinding::astar` gets a new last parameter `bool portals = true` (as `bfs` has): false = no step through any
portal edge, linked or not. Only the queen's push passes false; every existing caller is unchanged.

### One run of push::act

1. Off (`!hp::PUSH`), `done`, `head < 0`, or empty body → false.
2. **Time's up**: `now > PUSH_UNTIL_ROUND`, or the dragon was born after it → `done`, false.
3. **Possible candidates** = `symmetry::sym.candidates` (all three if it is 0 = off) minus `failed`. If symmetry is
   resolved, only the resolved one (unless it is in `failed`).
4. **Pick / switch candidate**: if `cand` is -1 or no longer possible, take the first possible one in the order
   above. On a switch, `leg = mid_done ? END : MID`, `blocked = 0` (rule 2). No possible candidate left →
   `done`, false (back to explore / probable / fallback).
5. **Reached**: the goal tile G (M or E of `cand`) is in the 7×7 view (`probable::in_view`).
   - M reached → `mid_done = true`; the queen: `done`, false; a normal dragon: `leg = END`, go on with E this run.
   - E reached → `done`, false.
6. **Plan**: `pathfinding::astar(m, head, G, now, 0, m.w * m.h, false, pol.cross_portals)` (fog counts as open, as
   probable; the queen's passes `portals = false`). It gives the **walk estimate W**:
   - FOUND → W = the path length;
   - UNREACHABLE → re-run with `ignore_dragons = true`: FOUND there → W = that path's length and the goal is
     **dragon-blocked**; still UNREACHABLE → W = ∞ (**walled**);
   - TOO_COSTLY can't happen with the node cap `w * h`; if it does: false, state unchanged.
   Rounds left: `R = PUSH_UNTIL_ROUND - now`; steps per round `f = pathfinding::free_steps(length)`.
7. **Portal rule** (normal dragons only; skipped when `PUSH_PORTAL_FACTOR == 0`): find the nearest **unlinked
   portal crossing** P with the explorer's BFS (`pathfinding::bfs`, cached, fog open, `pol.cross_portals`): a tile
   with a side whose `nbr == -2`, distance d = BFS distance + 1 (the crossing step; d = 1 when the head stands on it),
   the lowest such direction on that tile. Crossings refused by the portal probe this turn
   (`safety::portal_check(d)` on the head tile, or `portalprobe::probe.wall_dirs`) are skipped. If
   `PUSH_PORTAL_FACTOR * d < W` (strict; a tie walks to G) **and** `ceil(d / f) <= R`, go for P: sprint the BFS path
   plus the crossing direction exactly as an explore crossing candidate (`movement::sprint(..., true, pol)`). Sent →
   true (`blocked` unchanged). Refused → false, state unchanged. Nothing about P is stored: once crossed the
   portal is linked, so it is never an unlinked candidate again and A* can use it from then on.
8. **Can't get there**, checked in this order:
   - W = ∞ (walled; no portal took the turn in 7);
   - **in-time rule**: `ceil(W / f) > R`, the goal can't be reached by `PUSH_UNTIL_ROUND`;
   - dragon-blocked: `blocked += 1`; below `PUSH_BLOCKED_TURNS` (5) → false (wait; the turn falls through), at 5
     in a row → can't get there.
   Can't get there: M → `leg = END` and go back to step 5 this run (the queen: `done`, false); E → add `cand` to
   `failed`, back to step 3 this run.
9. **Walk**: FOUND and in time → `blocked = 0`; sprint along the path with the room check
   (`movement::sprint(..., true, pol)`). Sent → true. Refused (room / safety) → false, state unchanged (the turn falls
   through to explore).
10. There is no stall check (user).

### Edge cases

- **Born after r60** (or first push run after r60): never pushes.
- **Goal already in view when picked**, e.g. a dragon born in the middle or on a mirror axis (E = B or E in view):
  reached at once; the push ends, or moves on to E, the same run.
- **Pearls on the way**: routes / nearest / remembered take those turns; the push keeps `cand`, `leg` and `blocked`
  and continues afterwards.
- **Symmetry resolves to a different mapping mid-walk**: step 4 switches; mid_done decides M or E (rule 2).
- **Symmetry contradiction (`candidates == 0`)**: treated as unresolved, all three possible.
- **Wrong-symmetry E**: walls round E are usually only seen once E is in view, which already counts as reached, so a
  wrong guess mostly ends as "reached" rather than "unreachable". Resolution (step 4) is what corrects it.
- **180° maps**: every dragon's M is the centre (accepted, rule 3); their E's still differ.
- **Wrap maps**: distances, in_view and A* all wrap; M is computed without wrap (above).
- **Portals**: A* uses linked portals as usual; fog (unlinked portals) counts as open only through `nbr`'s rules,
  same as probable.
- **Queen**: her policy (`pol`) for the sprint's safety and room checks; M only; no portal rule; A* without portals.
- **Portal rule, early game**: fog counts as open, so W starts near the straight distance and the rule rarely fires;
  it fires once seen walls make the walk long or impossible, which is when testing a portal pays.
- **Portal rule, chains**: each crossing links a portal, so no portal is tested twice; a chain of tests is bounded by
  the number of portals and by r60. The portal's exit is unknown: same risk as an explore crossing (genmap portal
  maps: 123-155 explore deaths per 1k explore turns), same probe checks.
- **Portal rule, walled goal**: W = ∞, so any reachable unlinked crossing that is in time qualifies; the goal only
  fails once none is left.
- **In-time rule**: stricter as the round grows (at r50 a goal more than 10 rounds' walk away fails). A Devil walk of
  33 steps from r0 at 1 step per round still fits.
- **Split while pushing**: the parent keeps its state; the child is a new process with its own B (its head on its
  first turn) and its own push.

### DEBUG logs

`PUSH target <cand> <leg> <tile> <torus dist>` on a new goal, `PUSH reached <leg>`, `PUSH wall <leg> <tile>`,
`PUSH blocked <tile> <n>`, `PUSH late <leg> <W>` (in-time rule), `PUSH portal <tile> <dir> <d> <W>`,
`PUSH switch <old> <new>`, `PUSH end <reached|unreachable|time>`.

## Tests (`tests/pt_push.cp`; `run_tests.sh` is the gate)

- M and E for each candidate (incl. odd and even w, h).
- Candidate order; a ruled-out candidate is skipped; resolution switches with mid_done true / false.
- M reached → E same run; E reached → done.
- M walled → E; E walled → next candidate; all walled → done and false.
- Dragons only, 4 runs → still trying; 5th → treated as walled.
- now > 60 → done; born after 60 → never.
- Birth tile set once, on the first turn, even when another step takes that turn.
- Sprint refused → false and state unchanged.
- Queen: M reached → done (no E); her A* never crosses a portal; she never takes the portal rule.
- `astar(..., portals = false)` never steps through a portal edge; the default keeps today's paths.
- Portal rule: 2d < W → crosses P; 2d == W → walks to G; walled G with a reachable crossing → crosses; walled G with
  none → can't get there; a probe-refused crossing is skipped; ceil(d / f) > R → skipped.
- In-time rule: ceil(W / f) == R → walks; ceil(W / f) > R → can't get there (M → E; E → next candidate).
- normal_turn / queen_turn order: an earlier step acting leaves push state alone; push acting returns `"push"`.

## How it is measured

- Behaviour: DEBUG runs on the test maps from issue #49, plus Trauma and Default for the portal rule.
- Effect: re-runs of Devil / Autarky ladder games (`lab/ladder_review/rerun`) — r0-40 turn reasons, distance to the
  centre, spawns eaten, deaths on push turns (the queen's too) — then the ladder after upload. A few sandboxed
  `lab/cpucheck` runs to confirm no timeouts.
