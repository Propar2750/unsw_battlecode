# Goal dependencies and arrival-state planning

The dependency runs from **action → ordered body at every step → arrival body →
escape/space/risk → goal value**. A pearl's coordinate or geometric distance alone
cannot certify its value. This implements the central requirement in both
`initialstrat.md` and section 7 of `strat.md`.

## Functions and their dependencies

| Function | Inputs that matter | Output / authority |
|---|---|---|
| `Map.pearl_probability` | Fresh/aged pearl sighting, one next spawn attempt, occupancy, clock evidence, arrival round | Resource belief only |
| `Threats.competition` | Visible heads, wrapped distance, own route ETA, ID order | Soft race discount; not a body-aware rival proof |
| `search.local_goal_field`, `goal_field` | Current/remembered resources, terrain, body obstacles, previous goal, sonar | Provisional goals and discounted direction values |
| `physics.move` | Ordered body, all action letters, paid-step index, consumed pearls, actual edges and occupancy | Exact current action; explicitly conditional future state |
| `routes.to_goal` | Candidate's post-action body, target, graph lower bound, future body transitions | Plan with actions, intermediate states, arrival body, ETA, post-goal escape |
| `economy.information_gain` | Wrapped endpoint vision and per-cell last-seen timestamps | Bounded information utility; no occupancy or safety authority |
| `economy.targets`, `choose` | Legal first actions, release-time shortlist, explicit predecessors, timed food value | Default coarse route then actual intermediate/arrival-body validation |
| `navigation.space` | Arrival body, consumed pearls, release estimates, spawn attempts, enemy danger | Tail slack, pearl-free room, reachable cells, frontier uncertainty |
| `routes.score_routes` | Full plan, pearl beliefs at actual arrival times, race discount, intermediate risk, arrival space | Replacement for rough resource value |
| `combat.immediate_attacks` | Current head target, body shape, actual pearls, sprint budget, other bodies | Checked deliberate trade path |
| `combat.approach_scores` | Several enemy move/split scenarios, resulting own body, attack capacity, safe ordinary candidates | Small conditional staging bonus |
| `population.proposals`, `combat.split_attacks` | Both descendant bodies, scheduling, child vision, global cap, crowding | Joint expansion/rescue/attack proposals |
| `pockets.evaluate` | Component topology, fertile unoccupied space, arrival body and a simulated route outside | Conditional farming value |

## Ranking a checked pearl route

The default economy path shortlists cheap timed targets, reconstructs the actual
path, simulates each body, and checks arrival space plus a further move. Its
coarse `(tile, first direction)` search is not an exhaustive body search. The
general scorer below uses `routes.to_goal` to keep alternate arrival bodies.
Unknown exploration targets use their last observed route waypoint before the
same arrival checks. The information reward cannot authorize an unseen first
step or certify a hidden escape. See [exploration](exploration.md).

Arrival space uses the **arrival round**, not today's round, for spawn growth and
foreign release estimates; otherwise it can overestimate pearl-free room.

`basic_score` pays for net length change in the immediate action, including sprint
costs, and initially adds a rough resource-field value. For a checked route:

```text
expected_future_gain = sum(P(pearl at its arrival round)
                           for newly consumed pearls after action 1)
expected_future_gain *= (1 - rival_race_discount)

checked_future_value = marginal_length_value * expected_future_gain / ETA
                      - intermediate_risk_penalty
                      + min(0, arrival_space_score)

score_adjustment = checked_future_value - old_resource_field_value
```

If two post-goal moves cannot be found, the route receives a trap penalty. This
is a finite-search warning, not a proof of inevitable death. An interrupted
escape check is discarded, not labelled a proven trap. If the target cannot be
reached within the search budget, its resource field remains provisional.

An immediate pearl is already counted as growth; it must not earn a second full
reward merely because it is also the goal. Future pearls earn discounted value
only after their body effects have been simulated. `Plan.states` records each
intermediate `Result`; `Plan.arrival` is the final one. Two states at the same head
coordinate remain distinct when body, consumed pearls or arrival time differ.

The current default values are in `config.py`, and experimental reports record
overrides. They are heuristic utilities, not calibrated win probabilities.

## Replanning and limits

Only the first action is emitted. The next observation validates the predicted
body and replaces pearl/occupancy facts. The bot does not execute a stored second
action after a teammate takes its pearl, an enemy splits, a portal reveals a new
exit, or a rescue changes its body. Previous goals receive a small tie-breaking
preference only when still useful.

Goal A* searches ordinary future turns, up to twelve, with distinct bodies. It
checks a small shortlist; current-turn sprint candidates are handled separately
with exact per-letter simulation. Future other bodies stay fixed in body search,
while the space estimate can consider conservative release times. Upcoming known
growth is pessimistic; unknown reset intervals and enemy actions are uncertain.
This is intentionally bounded planning, not exhaustive multi-agent search.

Regression tests cover pearl-by-pearl arrival-body growth, a safe first step
leading to a trapped target, budget interruption, and maintaining a teammate's
last exit. Combat tests separately cover pearl-funded attacks, six-letter routes,
target shrink/disappearance, staging and old-tail split launch.

The offensive overlay compares a complete pearl-through-head route with the
economy alternative in segment-value units. The entire original attacking body
is lost, so paid sprint segments are not charged again. Fresh target shrinkage
revokes an obsolete attack. Tests exercise the complete policy choosing the
composite command over collecting its first pearl alone.
