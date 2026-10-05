# Spec: early push (to the middle, then to the mirror of the birth tile)

Date: 2026-10-05
Branch: `feat/early-push` (off main b7c9840), worktree `../unsw_battlecode-early-push`
Test maps: issue #49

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

Out of scope (user, for later): (b) keeping dragons off each other's targets.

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

### Turn order

- Normal dragons (`normal_turn::_chain`): routes → nearest → remembered → **push** → explore → probable → fallback.
- Queen (`queen_turn`): routes → nearest → remembered → **push** → explore → idle → fallback.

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

Hyperparameters (new): `PUSH = true` (on/off), `PUSH_UNTIL_ROUND = 60`, `PUSH_BLOCKED_TURNS = 5`.

### One run of push::act

1. Off (`!hp::PUSH`), `done`, `head < 0`, or empty body → false.
2. **Time's up**: `now > PUSH_UNTIL_ROUND`, or the dragon was born after it → `done`, false.
3. **Possible candidates** = `symmetry::sym.candidates` (all three if it is 0 = off) minus `failed`. If symmetry is
   resolved, only the resolved one (unless it is in `failed`).
4. **Pick / switch candidate**: if `cand` is -1 or no longer possible, take the first possible one in the order
   above. On a switch, `leg = mid_done ? END : MID`, `blocked = 0` (rule 2). No possible candidate left →
   `done`, false (back to explore / probable / fallback).
5. **Reached**: the goal tile G (M or E of `cand`) is in the 7×7 view (`probable::in_view`).
   - M reached → `mid_done = true`, `leg = END`, and go on with E this same run.
   - E reached → `done`, false.
6. **Walk**: `pathfinding::astar(m, head, G, now, 0, m.w * m.h)` (fog counts as open, same call as probable).
   - FOUND → `blocked = 0`; sprint along the path with the room check (`movement::sprint(..., true, pol)`). Sent →
     true. Refused (room / safety) → false, state unchanged (the turn falls through to explore).
   - UNREACHABLE → re-run ignoring dragons (`ignore_dragons = true`):
     - still UNREACHABLE (walls) → **can't get there** for this goal: M → `leg = END`, retry this run;
       E → add `cand` to `failed`, back to step 3 this run.
     - otherwise only dragons block it → `blocked += 1`, false. At `PUSH_BLOCKED_TURNS` (5) in a row it counts as
       can't get there (as walls above) on that run.
   - TOO_COSTLY can't happen with the node cap `w * h`; if it does: false, state unchanged.
7. There is no stall check (user).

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
- **Queen**: same rules with her policy (`pol`) for the sprint's safety and room checks.
- **Split while pushing**: the parent keeps its state; the child is a new process with its own B (its head on its
  first turn) and its own push.

### DEBUG logs

`PUSH target <cand> <leg> <tile> <torus dist>` on a new goal, `PUSH reached <leg>`, `PUSH wall <leg> <tile>`,
`PUSH blocked <tile> <n>`, `PUSH switch <old> <new>`, `PUSH end <reached|unreachable|time>`.

## Tests (`tests/pt_push.cp`; `run_tests.sh` is the gate)

- M and E for each candidate (incl. odd and even w, h).
- Candidate order; a ruled-out candidate is skipped; resolution switches with mid_done true / false.
- M reached → E same run; E reached → done.
- M walled → E; E walled → next candidate; all walled → done and false.
- Dragons only, 4 runs → still trying; 5th → treated as walled.
- now > 60 → done; born after 60 → never.
- Birth tile set once, on the first turn, even when another step takes that turn.
- Sprint refused → false and state unchanged.
- normal_turn / queen_turn order: an earlier step acting leaves push state alone; push acting returns `"push"`.

## How it is measured

- Behaviour: DEBUG runs on the test maps from issue #49.
- Effect: re-runs of Devil / Autarky ladder games (`lab/ladder_review/rerun`) — r0-40 turn reasons, distance to the
  centre, spawns eaten, deaths on push turns (the queen's too) — then the ladder after upload. A few sandboxed
  `lab/cpucheck` runs to confirm no timeouts.
