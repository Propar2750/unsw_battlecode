# Spec: pocket routes for normal dragons (botv6, issue #20)

Date: 2026-10-02
Status: spec only, not implemented (branch `feat/botv6-pocket-routes`)
Issue: #20 "fix/Not taking trapped pearls if it is benefitial"

## What the user said (verbatim)

> Read issue #20 and should that be happening

> okay yeah that is exactly what i want write up a spec for that

"That" is the proposal made in reply to the first message: bring botv4's pocket routes back
for normal dragons, with a gate so that `splitting.decide` doesn't split partway through
a pocket. Then measure it paired against the current botv6, and run a sandboxed CPU check.

## 1. The problem

Issue #20 (screenshot, round 11): dragon 22, length 2, stands under 3 pearls at the end of a
1-wide dead-end corridor and walks away from them.

botv6 does this on purpose today:

- `normal_turn` calls `routes.plan(m, head, now, tiles, False, False, pol=POL)`. Its
  `can_split_later=False` rules out every pocket route. A pocket route is a route whose
  end is a trap, so the tail half splits out after the last pearl. This was the
  scope of the botv5 rebuild: "No pocket routes" (`2026-10-02-splitting.md`, scope and §5).
- `pearls.find_nearest_pearl` never takes a `NO_WAY_BACK` pearl.

So in the screenshot no pearl qualifies, and the dragon explores.

Taking them is worth it. Eat 3 pearls (length 2 → 5), then split off all but 2. The
3-segment child walks out, and the 2 head segments stay in the dead end. That is +1 length
for the dragon that walks out. botv4 already prices this as `(pearls − 2) / (steps + 1)`,
and with `POCKET_MIN_PEARLS = 3` it only allows a pocket when the result is a net gain.
botv4 with pocket routes: 28-12 against its main build, 8-0 on Autarky, about 13% more
pearls per game (memory: multi-pearl routes, 2026-09-30).

All the planning code is still in botv6 and unchanged: `routes.plan` (POCKET kind, `need`,
the escape check), `safety.escape_check`, `POCKET_MIN_PEARLS`, `ESCAPE_FOG_TILES`. This spec
only wires it into `normal_turn` and adds the gate that botv6's split rules need.

## 2. What changes

### 2.1 `hyperparameters.py`

| Name | Default | Meaning |
|---|---|---|
| `POCKET_ROUTES` | `True` | Normal dragons may plan pocket routes. `False` gives today's botv6 (room routes only), for the A/B run. |

`POCKET_MIN_PEARLS` (3) and `ESCAPE_FOG_TILES` (8) are reused as they are, and become
"used" again (the splitting spec listed them as unused).

### 2.2 `normal_turn.py`: the pocket tag

A module global, per process, as in botv4:

```python
pocket_left = 0   # turns left on a pocket route, the split turn included; 0 = not in a pocket
```

It is set when the turn sends a POCKET route: `pocket_left = route.steps + 1`. It is cleared
(set to 0) when the turn sends a ROOM route, when the planned split is sent, or as described in §2.3.
Each tagged turn takes 1 off before planning, so a tag that stops being refreshed (for example
because attack fires on that turn) runs out by itself.

A split child is a new process, so it starts with `pocket_left = 0`.

### 2.3 Turn order

Steps D, E, 0, 1 (attack, kill queen, chase) and 2 (defendqueen) are unchanged and still
come first. If one of them sends an action, the pocket plan is dropped for that turn.
The tag is kept and runs down.

New step 2c, **in a pocket**, runs only when `pocket_left > 0` (after taking 1 off):

1. `r = routes.plan(m, head, now, tiles, in_pocket=True, can_split_later=<team below the unit limit>, pol=POL)`.
   `in_pocket=True` means that 1 pearl is enough for a pocket route from now on.
2. If `r` is not None and `movement.sprint(...)` sends it: set the tag from `r.kind` as in
   §2.2, and return `"route"`.
3. Otherwise, check `safety.safe_check(m, tiles, [], now, eat=False)`:
   - **ROOM:** we are not trapped. Either we are still on the way in, or the pocket's pearls
     have gone. Clear the tag and go on with the ordinary turn (2b onward, the split rules included).
   - **anything else:** this is the planned split. Split off `L − 2` segments if `ct.can_split(L − 2)`,
     clear the tag, log `POCKET split`, and return `"split"`. If the split isn't legal, log
     `POCKET split blocked`, clear the tag, and go on with the ordinary turn. That turn ends in
     pearl, explore or fallback; from there, if trapped, `movement.trapped`.

While tagged, **step 2b (merge walk) and step 3's `splitting.decide` are skipped**. This is
the gate. Without it, split rule 1 (before round 50, length ≥ 4: split off 2) fires right
after the 2nd pearl of the issue's pocket and cuts the body in the wrong place.

Step 3, **not tagged**: `splitting.decide` as today. Then
`routes.plan(..., in_pocket=False, can_split_later=POCKET_ROUTES and <team below the unit limit>)`.
A POCKET route sets the tag. The rest (nearest pearl, remembered pearl, explore, fallback)
is unchanged.

"Team below the unit limit" is botv4's test: `ct.get_unit_count() < unit limit`
(botv4: `game.get_unit_limit()`; `execute_turn` has no `game`, so the plan picks how to pass
it in, e.g. once from `main.py`).

### 2.4 Unchanged

- `routes.py`, `safety.py`, `pearls.py`, `splitting.py`: no code change.
- `queen_turn`: the queen never plans pockets.
- Sprints: a route is sent with `movement.sprint(..., targets=..., room_check=False)`, as room
  routes are today. Steps inside the pocket are not room-checked, but they are still
  enemy-checked at the end of each turn.
- The child's first turn: `normal_turn.first_turn`, unchanged.

## 3. Behaviour

**The issue's case** (length 2, 3 pearls in a 1-wide dead end, round < 50, team below the limit):

| Turn | Length | What happens |
|---|---|---|
| t | 2 | not tagged; `decide` → 0 (length 2); `plan` → POCKET route over the 3 pearls (score (3−2)/(steps+1), escape_check passes); 1 step sent; tag set |
| … | 3, 4 | tagged: `decide` skipped (at length 4, rule 1 would split here); re-plan with `in_pocket=True` → POCKET route over the remaining pearls; step |
| last bite | 5 | the 3rd pearl is eaten |
| t+k | 5 | tagged: no pearl left, so no route; `safe_check` ≠ ROOM → split off 3: the child (old tail) walks out, the parent keeps 2 segments in the dead end |

**The parent afterwards:** a length-2 dragon at the end of a 1-wide dead end has no legal step.
Its next turn goes through fallback to `movement.trapped`. It can't split (length 2), so it
trades into an adjacent enemy head if there is one; otherwise it sends nothing and dies. The
pearls its body drops stay in the dead end. `find_nearest_pearl` won't follow them in
(NO_WAY_BACK), and a pocket route needs 3 pearls to start, so our dragons don't come back for them.

## 4. Edge cases

| Case | Behaviour |
|---|---|
| A pocket with only 2 pearls, from outside | Not taken (`POCKET_MIN_PEARLS` = 3): length 2 → 4, then a 2 + 2 split gains nothing. |
| A room route scores better than the pocket route | The room route is taken (`plan` picks the highest score). Unchanged. |
| A ROOM route turns up partway in (tagged) | It is taken and the tag is cleared. We leave the pocket having eaten some pearls without splitting, and `decide` runs normally from next turn. |
| The pocket's pearls vanish (eaten, or a spawn didn't come) while we're still not trapped | No route; `safe_check` is ROOM → tag cleared, ordinary turn. |
| Pearls vanish once we're trapped | No route; not ROOM → the planned split now, with whatever length we have. If length 3 (`L − 2` = 1, illegal) → `POCKET split blocked`, then the ordinary turn and `trapped`: the dragon probably dies. |
| Only 1 pearl left once we're in | `in_pocket=True` allows a 1-pearl pocket route. Its score is negative ((1−2)/(steps+1)), but if it's the only route it is still the best. Already-eaten pearls are not counted: the score is myopic. botv4 behaves the same way. |
| The team reaches the unit limit before the split | `can_split_later` was true at planning time; the split is blocked → `POCKET split blocked`, and the whole dragon is stuck. botv4 has the same gap; accepted. |
| `escape_check` fails on re-planning (for example, the way out changed) | That route is rejected; with no other route → planned split now, possibly early (logged `ESCAPE fail pocket` when `routes.escape_fails`). |
| An ally or enemy blocks the corridor mouth at split time | `escape_check` ignores other dragons (user, 2026-09-30: they move out). The child may be boxed in for a turn or two. Unchanged from botv4. |
| The child's first step differs from `escape_check`'s model | `escape_check` models botv4's `fallback.first_turn_dir`: heading, right, left, back; first step that isn't kelp, own body or parent. botv6's `first_turn` uses the same order but prefers a pearl and skips enemy-flagged steps and ring tiles. In a 1-wide mouth there is one step, so they agree. In a wide mouth the child may step differently from the model. Known gap; not fixed here (keep it minimal). |
| attack / defendqueen / chase fires while tagged | That action is sent and the tag just runs down (`pocket_left −1` per turn). If the dragon survives and is still trapped once the tag is out, the ordinary turn runs and ends in fallback → `trapped` (split all but 2). |
| The endgame (last `MERGE_ROUNDS`) | Merge suicide (step E) is unchanged and still first. Merge walk is skipped while tagged: we're committed, and a trapped body can't walk out anyway. A new pocket route can still start in the endgame. |
| The queen | Never: `queen_turn` doesn't change. |
| `POCKET_ROUTES = False` | Exactly today's botv6. |

## 5. Tests (`tests/test_normal_turn.py`, `tests/test_routes.py`)

On a board with a 1-wide dead-end corridor:

1. Length 2 at the mouth, 3 pearls inside → `"route"`, and the tag is set.
2. Same setup, but 2 pearls → no pocket route (the turn is `"explore"`/`"pearl"`, never into the corridor).
3. Tagged, length 4, round < 50, trapped, 1 pearl left → `"route"`, and `splitting.decide` is not called (no `"split"`).
4. Tagged, no pearl left, trapped, length 5 → `"split"` with child size 3.
5. Tagged, not trapped, no route → tag cleared, and the ordinary turn runs (rule 1 split at length 4, round < 50).
6. Tagged, trapped, split illegal (team at the unit limit) → not `"split"`, tag cleared.
7. Team at the unit limit, not tagged → no pocket route.
8. `POCKET_ROUTES = False` → today's behaviour (case 1 gives no route into the corridor).

All existing tests must still pass (`run_tests.sh`).

## 6. Measuring

- Paired arena: this branch against botv6 main, same seeds and maps, including Autarky and
  (if we can identify it) the map in the issue's screenshot. Report the win rate with a CI, pearls
  per game, pocket routes taken, `POCKET split` / `POCKET split blocked` / `ESCAPE fail pocket` counts.
- Also against botv4, for continuity with the 2026-10-02 78-game check.
- CPU: a few sandboxed runs with `lab/cpucheck` (zero timeouts and zero hidden restarts are
  required). Pocket planning was the source of botv4's last known hidden restart (memory:
  multi-pearl routes). The child's first turn is botv6's cheap `first_turn`.
- At most 3 heavy games at once (RAM limit).

## 7. Not in scope

- A pearl preference in `escape_check`'s child model (§4).
- Counting already-eaten pearls in the in-pocket score.
- Pocket routes for the queen.
- Changes to `find_nearest_pearl` (it still never takes NO_WAY_BACK).
