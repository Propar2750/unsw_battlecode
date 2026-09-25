# GPTBot design and rule audit

This bot implements the locally supplied [strategy](../../../documentation/ai/strat.md)
against the downloaded [official rules](../../../documentation/official/README.md).
The local rules are the specification for this project. This is a heuristic player,
not a solved game or a claim of competitive superiority.

## Corrections and refinements

1. **Starting length is input, not a constant.** The strategy's rule table says
   dragons start at three. That is the default, but map files explicitly provide
   arbitrary legal bodies. Read `LENGTH` on every turn, including the first.
2. **Timeout output is lost.** The death page's closing timeout sentence conflicts
   with the more specific execution-order and timeout pages. Printing a fallback
   before doing expensive work does not save a timed-out dragon. Finish and flush
   before the limit, with a measured reserve.
3. **The four overwriteable commands do not all overwrite each other.** MOVE and
   SPLIT share the action slot; SONAR and INDICATOR have separate slots. Follow
   execution-order, rather than the ambiguous wording in protocol.md.
4. **Visible length is a lower bound, never a sprint cap.** Threat search has a
   bounded horizon for cost, plus an uncertainty penalty; its absence of a threat
   does not certify safety against arbitrary long enemies.
5. **No global grower election is possible from local vision.** A persistent local
   grower preference and fresh visible teammate length bounds protect promising
   snakes. They do not imply that we know the team's longest dragon.
6. **Symmetry cannot copy portal IDs.** Mirrored portal pairs may have different
   IDs. Compare edge kinds and the pairing topology, allow a bijection of pair IDs,
   and infer destinations by reflecting an already linked pair. Never register a
   reflected edge under an observed ID: that could create a spurious third endpoint.
7. **Symmetric clocks and symmetric terrain are distinct evidence.** Custom maps
   may omit `SYMMETRY` even with symmetric terrain. Clock evidence may narrow clock
   candidates but must not destroy an otherwise valid terrain candidate. Do not
   mirror present pearls or occupancy under any circumstance.
8. **Unknown body does not prohibit a visible ordinary move.** Fresh occupancy
   proves whether its destination is empty. It does prohibit claiming exact unseen
   body shape or safe blind sprints. A split is still legal with an unknown rear;
   only a last-resort rescue may use it without a child-survival certificate.
9. **Splitting is a joint scheduling problem.** Check the child against the stationary
   parent and the parent's continuation against the child; do not independently
   remove the other body. The child has a fresh process, so require its initial
   body to fit its own geometric vision for routine expansion.
10. **There is no idle action.** Waiting for a timer means taking a legal route,
    not staying on the spawn tile. Never count a future attempt as certain growth.
11. **Area is a warning, not a death proof.** A finite continuation search can find
    an escape but cannot generally prove a pocket inescapable. Report “no route
    found within the horizon,” not “certain death,” unless all first actions fail.
12. **An opening split needs an economic stop condition.** Keep the requested first
    safe split policy, but scale the population by map area, cap it, penalize recent
    local crowding, and stop routine expansion late. Parameters remain experiments.
13. **Both enemy ID orders threaten our next position.** Higher IDs act later this
    round; lower IDs act next round before us. Discounting lower IDs as if we move
    first next round is incorrect. Only on the final protocol round are they done.
14. **The installed engine uses rounds 0–499.** The documentation describes 500
    rounds without establishing the protocol's initial index. A real-engine
    fixture verifies both boundaries; the implementation uses `LAST_ROUND=499`.

## Architecture

Runtime files are self-contained Python with no third-party dependencies.
`protocol.py` reads the official wire format directly. The unchanged official
helper and its adapter remain as a differential-test reference.

| Module | Responsibility |
|---|---|
| `main.py` | EOF-safe lifecycle, budget start, one buffered reply, exception fallback |
| `protocol.py` | Direct wire parsing; one entry per physical N/W edge |
| `model.py` | Compact snapshots, actions, simulation results, helper adapter |
| `mapping.py` | Flat observed arrays, wrapped edges, portal pairing, separate symmetry inference, beliefs |
| `body.py` | Ordered body reconstruction, partial unknown slots, prediction reconciliation |
| `physics.py` | Ordered movement and split transitions; sole immediate legality authority |
| `search.py` | Bounded graph routes, body continuation, space estimates, candidate sprints |
| `routes.py` | Goal-dependent ordered-body routes, arrival states, post-goal escape and value replacement |
| `economy.py` | Default attack-free policy: space, split, food shortlist, arrival-body validation |
| `forage.py` | Experimental alternative food field; disabled |
| `navigation.py` | Moving-tail access, growth-sensitive free space, foreign release estimates, teammate exits |
| `combat.py` | Targeted sprint attacks, multi-turn approach scenarios, rear-child attack proposals |
| `pockets.py` | Directional portal ratings and conditional farming with a verified route out |
| `tactics.py` | Turn-order threat estimates, visible length bounds, trade guardrails |
| `population.py` | Phase policy, recent friends, paired split survival checks |
| `comms.py` | Bounded, unauthenticated sonar hints, optional post-action transmission |
| `policy.py` | Persistent state, target selection, action scoring, final preflight |
| `config.py` | Central tunable parameters and CPU reserve |

## Knowledge invariants

- Row-major tile `y*w+x`; directions N/E/S/W = 0/1/2/3; edge slot `4*tile+d`.
- Both slots of a physical edge are written together. Kelp is an edge, not a tile.
- Observed terrain is authoritative. Symmetry is a revocable read-through view;
  it never overwrites observations or feeds its own evidence back into inference.
- Unknown edges can be optimistic for coarse planning, never for a safe-now action.
- Portal destinations preserve direction; the partner's opposite-side tile is the
  destination. A known entrance with unknown partner remains unknown.
- Occupancy is hard only in this turn's vision, plus tracked own body. Stale enemy
  occupancy is a risk hint, not a permanent wall.
- An observed countdown gives one absolute attempt round. Old attempts and old
  pearl sightings become decaying beliefs. Hidden reset intervals are not invented.
- Body tuples are head first; `-1` means an unrecovered segment. Prediction is kept
  only if its head, length, and all visible own occupancy agree with observation.
- Enemy/friendly lengths reconstructed from visible parts remain lower bounds
  unless the chain is demonstrably complete. No unseen enemy count is invented.

## Decision policy

**Current rollout:** voluntary attacks are enabled (`ATTACKS_ENABLED=True`).
The requested attack-free comparison completed before enabling the filtered
pearl-funded sprint overlay: 10/14 baseline wins versus 13/14 overlay wins against
Claude 9. These are fixed-map development results, not universal superiority.
See validation for subsequent exploration changes and their independent tests.
Forced-loss enemy trades are enabled independently.

The default economy path studies Claude 9's strengths: conservative release
times, local space checks, a timed food shortlist and an actual arrival-body
check. It uses our own simulator, predecessor paths and joint split checks.
Cramped or entirely threatened ordinary choices yield to the general rescue
pipeline. Do not build both food fields before this decision: duplicated work
previously exhausted the allowance before economy target selection.

Each turn reconciles actual state, finds a legal fallback, then spends the remaining
budget improving it. Current-turn MOVE sequences simulate every step with no enemy
interleaving. Later-turn continuations use a frozen-other-body approximation and
uncertain pearl growth: they are planning evidence, never a guarantee.

Survival, credible exits and hostile reach dominate resource score. Goal candidates
include visible pearls, remembered pearls, scheduled attempts, exploration and safe
positioning. Graph distance shortlists goals; `routes.to_goal` retains each body
through arrival, and `routes.score_routes` evaluates the arrival's escape and
space. Once checked, route value replaces the provisional field value, rather
than rewarding a pearl twice. Unreached goals stay provisional. Replan every turn;
a small target bonus avoids indecision without
preserving an eaten pearl. Normal movement has no length cost; a sprint pays one
segment per additional step and must justify that loss through escape, resource
gain or a deliberate trade. Only this turn's action is emitted.

Opening safe splits have priority below the map-scaled population target. The
economy baseline also prioritizes later splits when stricter phase/length/count/
crowding gates pass; the general scorer compares them against movement. Both
protect growers. Rescue splits can
override routine population thresholds, but never the engine's unit limit. A
known enemy-head trade needs another living teammate and a strong visible enemy
length lower bound; a last-dragon trade is only a forced-loss fallback. No claim
that an enemy is its team's last dragon is made from local visibility.

Targeted attack A* has a separate time allowance and searches up to twelve letters,
including pearls that pay for later sprint steps. Conditional interception scores
several enemy headings and a stationary split; it never stores a command to attack
a stale head. Split-launch proposals start at the **old tail**, retain the parent,
filter to the child's own vision and only assume an already-acted enemy remains
stationary until the child's turn. Other actors can still disrupt the plan.

Unknown portals are terminal one-step gambles, used after known safe continuations
and rescue options. Never append blind sprint letters. Directional portal risks
come from the actual exit, resulting body, occupancy and continuation score.
Small fully observed chambers receive a modest farming bonus only with spare
space, unoccupied spawn tiles and a body-state route through a known doorway to
an outside continuation. There is no assertion of permanent portal control.

Sonar is optional advisory data. A format tag and age check reject noise, but do
not authenticate it. Hints can attract exploration with a small bounded weight;
they cannot authorize movement, alter terrain, trigger splitting, or justify a
trade. Missing messages must leave a fully functional bot.

## Budget and rollout

Use deterministic expansion caps and the judge's virtual `perf_counter` clock.
Reserve time for preflight, reconciliation bookkeeping and one stdout write. Avoid
whole-board body search and per-candidate full flood fills. First-turn imports and
initialization count toward the budget. Normal desktop timing does not certify
judge points; run the installed toolkit's sandbox separately.

Develop in this order: mechanic regression tests; independent real-engine fixtures;
safe movement; body-aware economy; population; threats/trades; symmetry/sonar;
paired maps and sandbox profiling. Record actual outcomes, limitations and remaining
tuning work in `validation.md`, and keep this design aligned with the shipped code.
