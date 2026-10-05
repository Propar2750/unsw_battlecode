# Spec: body tracking (vacate round per cell of another dragon)

Date: 2026-10-05
Branch: `feat/body-tracking`

## What the user said (verbatim)

> Alright so firstly i think in mapping we need to add a feature of bodytracking , in which if you can find out u label the body parts with the round that they are expected to move out of your way like if u see a tail it will definitely move out in the next round.

On the 2026-09-30 decision not to build "other dragons' bodies free on a schedule":

> yeah i decided that i need to work on this now.

Answers to the design questions:

- "What should read these labels?" → **1. mapping only as groundwork and then ill move onto implementing them in
  the various functions.** Nothing reads the labels in this branch: moves must not change.
- "What about pearl eating?" → **1. Raw earliest round**: the label means "free from round R if this dragon neither
  eats nor splits". Consumers add their own slack.
- "Should labels carry over between rounds?" → **2. Carry over** (rules in §3).
- Design (sections A-C below) → "sounds right go ahead and implement it".

## 1. The rule

Number another dragon's segments from its tail (tail k = 0). Segment k is free from **our turn in round
`now + k + 1`**, if the dragon neither eats nor splits.

Why it does not depend on turn order: our step t (one step per round) happens in round `now + t - 1`. A dragon with
a lower id has already moved this round (we see its post-move body) and moves t - 1 more times before our step t.
A dragon with a higher id has not moved yet (we see its pre-move body) and moves in rounds now .. now + t - 2,
also t - 1 times. After t - 1 moves, segment k is gone if k + 1 <= t - 1. That is the same formula as
`pathfinding::can_enter`'s self rule (`my_length - self_index > t - 1` blocks).

What breaks the label:

| Event | Effect on the real free round | Direction |
|---|---|---|
| The dragon eats a pearl | tail stays one round: +1 per pearl | later (label too early) |
| The dragon splits | the cells become the child's (new id) | later / different |
| The dragon sprints | extra tail segments removed | earlier (safe) |
| The dragon dies | body becomes pearls / empty | earlier (safe) |

Eat and split are the stated assumption, not modelled (user's answer 1). In view, both get caught: a cell still
held by the same id at `R <= now`, or held by a new id, loses its label (§3 step 1).

## 2. Data and placement

New fields on `mapping::Map` (dynamic layer, size n, set by the constructor):

- `std::vector<int> vacate`: the round from which our turn may enter the cell (rule §1). **0 = no label.**
- `std::vector<int> vacate_id`: the dragon id the label belongs to (meaningful only where `vacate != 0`).
- `std::vector<int> window`: the 49 tile idxs of this turn's 7x7 view in `Map::update`'s order (row-major from the
  top left), refilled by `Map::update` every turn. bodytrack iterates it; no rescan of the controller.

New module `bodytrack.cpp/.hpp`, namespace `bodytrack`:

- `void update(mapping::Map& m, int now)`: steps 1-3 of §3.
- helpers (internal or exposed for tests): `bool confirmed_tail(const mapping::Map& m, int idx, int now)` and
  `void walk(mapping::Map& m, int idx, int label, int now, bool fresh)`.

Call site in `main.cpp`: right after `symmetry::sym.update(m, now)` (mirror-filled portal links are in `nbr`
before tails are checked), before `body.update`.

Our own cells are never labelled: `Map::update` leaves `occ` 0 for them (the self layer `self_seq` does this job).

Reading a cell of another dragon in view (from `occ`): id `v >> 5`, head bit `(v >> 2) & 1`, facing `(v >> 3) & 3`.
A body segment's facing points to the next segment toward the head (`nbr[c*4 + facing]`, through linked portals);
a head's facing is its heading.

## 3. `bodytrack::update(m, now)`, every turn

"In view" = `last_seen[i] == now`.

**Step 1: check carried labels against the view.** For each cell i of `m.window` with `vacate[i] != 0`:

- `occ[i] == 0` (empty now), or `occ[i] >> 5 != vacate_id[i]` (another dragon, e.g. a split child) → clear.
- same id and `vacate[i] <= now` → clear (it ate or split: drop, never guess).
- same id and `vacate[i] > now` → keep.

Labels on cells outside the window are left untouched (consumers judge them by `last_seen`).

**Step 2: fresh tails.** For each cell c of `m.window` with `occ[c] != 0`, not a head: `confirmed_tail(m, c, now)`
checks the four `q = nbr[c*4 + d]`:

- `q == -1` (kelp) → fine;
- `q < 0` otherwise (`-2`, unknown portal exit) → not sure → false;
- `last_seen[q] != now` → not sure → false;
- `occ[q]` is a **non-head** part with the same id as c and `nbr[q*4 + facing(q)] == c` → c is not the tail → false;
- a **head** of the same id facing c is ignored (its facing is its heading: a dragon may face its own tail).

All four fine → true. A confirmed tail is labelled `now + 1` (overrides any carried label) and walked from (fresh).

**Step 3: walk toward the head.** `walk` starts from every confirmed tail (fresh) and from every cell of the window
that still has a carried label after step 1 (not fresh). From cell c with label R: if c is a head, stop. Else
`nx = nbr[c*4 + facing(c)]`; stop if `nx < 0`, `last_seen[nx] != now`, or `occ[nx]` is not the same id. Otherwise
label nx with R + 1 (id = this dragon) and continue from nx. Cap: 49 steps (cycle guard).

Precedence: a fresh walk overwrites any label; a carried walk does not overwrite a label already written by a fresh
walk this turn. Fresh walks run first (all tails), carried walks after, and a carried walk only writes a cell that
has no label or has a carried one.

### Edge cases

- Length-2 dragon: tail now + 1, head now + 2.
- Head and tail adjacent, head facing the tail: the head is skipped as a predecessor, so the tail is still
  confirmed (if its other neighbours allow).
- Tail with a neighbour out of view, or an unknown portal exit next to it: unlabelled this turn (a carried label
  may still cover it).
- Body crossing a linked portal: the walk follows `nbr` through it; if the exit is out of view the walk stops.
- A segment whose predecessor is across a portal we can't see: not confirmed (rule above).
- Two dragons touching: the id checks keep chains apart.
- Not done (kept minimal): starting a walk from an out-of-view labelled cell into the view; any debug overlay.

## 4. Testing and gate

- `tests/test_bodytrack.cp` (hand tests, `Map` built directly as in `test_neck.cp`, `occ` set with
  `mapping::pack_occ`): confirmed tail chain (k labels); tail neighbour out of view → no label; head facing its own
  tail; unknown portal exit by the tail → no label; carried label kept; id change → cleared; `R <= now` same id →
  cleared; empty cell → cleared; fresh tail overrides carried; walk from a carried label labels the next segment;
  out-of-window label untouched; our own cells never labelled; `Map::update` fills `window` (49, row-major).
- Gate: `bots/ourbot/run_tests.sh` passes.
- Behaviour-neutral: same-seed `unswbc run -v --seed N` logs identical to main on a few maps (only wall time differs).
- CPU: a few sandboxed `lab/cpucheck` runs (max 3 jobs): zero timeouts, zero hidden restarts.
