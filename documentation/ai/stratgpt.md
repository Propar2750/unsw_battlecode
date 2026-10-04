# Battlecode dragon bot: strategy and implementation blueprint

This is a proposed bot design, not a claim that any one heuristic is already winning. It incorporates the ideas in the original [initialstrat.md](../../../initialstrat.md) (identical to [initialstrat_sabal.md](../onlyhuman/initialstrat_sabal.md)), the [official rules](../official/README.md), and the repository's [map storage design](../../bots/claudebots/docs/superpowers/specs/2026-09-21-map-storage-design.md). Rule facts below are separated from decisions to tune by matches. The implementation target is Python first, with clean interfaces so expensive search can be moved to C++ if judge points become limiting.

## 1. Winning policy

The game rewards two routes to victory: eliminate every enemy dragon while one of ours survives the round, or reach round 500 with the longest **living** dragon. Total team length only breaks a tie in longest dragon. A draw results if both teams are eliminated in the same round, or the two length comparisons tie. See [structure](../official/structure.md) and [execution order](../official/execution-order.md).

Our policy should therefore be:

1. Keep every dragon alive when a safe action exists, with extra protection for a long dragon that could win the length comparison.
2. Collect pearls efficiently, especially uncontested pearls and short chains, while retaining an escape route.
3. Split aggressively at the first safe opportunities in the opening to create collectors; later, raise the split threshold and protect the longest dragon. Do not aim for the 64-unit cap by default.
4. Use sprints selectively for a proven pearl chain, a safe escape, a decisive race, or a favourable head-on trade. An extra step costs one segment and can create a trap.
5. Re-evaluate from the latest observation every turn. Retain an old target only if it remains reachable, valuable, and safe.
6. As the 500-round limit approaches, give increasing priority to keeping the longest dragon alive and growing it. Do not pay several segments to win a low-value race when a normal move preserves the likely lead.

The bot cannot see the full enemy team or all enemy lengths. “We are ahead” is an estimate with a confidence level, not a fact. The exact round when behaviour changes should follow the observed and estimated score margin, remaining rounds, and threat, rather than a single hard-coded round.

## 2. Rules that the code must model exactly

| Mechanic | Consequence for decisions |
|---|---|
| A round starts with pearl attempts, then dragons act in ascending ID order. A newly split child has a fresh high ID and acts later that round. | A lower-ID dragon's action is already reflected in our observation; a higher-ID dragon may act after us. A child must have a viable first turn. |
| Map width and height are each 10–64 and queryable; both axes wrap. Dragons start at length 3 and cannot survive below length 2. | Build size-specific wrapped indices and portal transitions at init; enforce minimum body length in sprint and split simulations. |
| Vision is a wrapped 7×7 square centred on **our head**, not on the whole dragon. Portals do not extend vision. | Seeing an enemy body does not imply seeing its head, or that its head can see ours. An unknown portal exit cannot be assumed clear. |
| Kelp and portals are **edges**. Each portal pair has the same orientation; crossing emerges on the far side of its paired edge, retaining travel orientation. | Every movement edge needs its own transition. Geometric adjacency is wrong for portal moves. |
| Every sprint step is resolved separately: ability to pay, edge transition, collision, pearl, normal tail advance unless pearl, then an extra tail removal after step 1. | Simulate ordered body and pearls after each step. A pearl eaten during a sprint can make a subsequent step affordable. |
| Collision is checked before the tail advances; our current tail is blocked. An occupied enemy or friendly **head** causes both dragons to die. A non-head segment kills the moving dragon only. | Never treat a tail as automatically vacated this step. A head-on attack is a deliberate mutual death, regardless of lengths or teams. |
| Splitting is the whole action. Both parent and child must retain at least two segments, and the team must be below its unit limit. The parent stays at its head; the child is the rear segments reversed, headed at the old tail. | Splitting can stall or shorten a trapped parent, but it also creates a new dragon that may immediately be trapped. It does not move the parent to the tail. |
| Each visible tile reports its next pearl **attempt** countdown. The timer redraws after an attempt, even if blocked, from hidden per-tile bounds. Mirrored tiles share a countdown. | Record the next known attempt; after that it becomes uncertain until re-observed. A pearl is produced only if its tile is empty at the attempt. |
| Death drops pearls on every second segment of the dying body, starting at the head. | A sacrificed dragon loses its score contribution and creates food that either team may claim. |
| A dragon that outputs no valid action or exceeds its computation budget dies. | Always complete one valid action and `ENDTURN` within budget. The fallback must be part of the normal decision pipeline. |

Rule references: [movement](../official/movement.md), [splitting](../official/splitting.md), [pearls](../official/pearls.md), [death](../official/death.md), [portals](../official/kelp-and-portals.md), [vision](../official/vision.md), [timeouts](../official/timeouts.md).

One useful sprint invariant: with no pearls eaten during the action, a dragon of length `L` can make at most `L - 1` steps and finish with length at least 2. This is a **current-body** bound, not a fixed rule for a route that collects pearls. The simulator must test affordability immediately before every extra step.

## 3. High-level tactics and their limits

### Pearl economy

The best target is the one with the highest *expected gain after travel, competition, and risk*, not necessarily the closest pearl. Count a visible pearl as present now. For an observed countdown `c` at round `r`, store next attempt `r + c` (verify boundary behaviour in an engine test). At that attempt, spawning requires an empty tile. After it, the new countdown is hidden until observed again. An old sighting of a pearl can become stale if another dragon crossed it.

Look for routes that collect multiple visible pearls in one action, but compare the extra pearls with the body segments spent. A pearl on sprint step 1 grows the dragon; a pearl on a later step offsets that step's sprint cost. A route through a pearl to a target enemy is valid only when every intervening step and the terminal trade have been evaluated.

Use symmetry to infer static edges and whether a tile can spawn, after contradictions eliminate other symmetry candidates. Symmetric countdowns can predict a counterpart's next attempt, but counterpart occupancy and present pearl state remain separate. Unknown or stale pearls must be assigned probabilities rather than marked definitely present.

### Head-on trades

Moving onto another dragon's current head kills both, even if ours is shorter. A short dragon trading for a longer enemy may be excellent if a different ally survives and the opponent loses its current or likely longest dragon. It is not automatically good: the enemy may retain another longer dragon, our sacrificed dragon may be our last survivor, the enemy may collect the dropped pearls first, or the trade may make a draw instead of a win.

Evaluate a trade from the resulting *team state*: estimated longest surviving lengths, total surviving lengths, team elimination probabilities, remaining rounds, and who can reach the death pearls. Include body already spent on the attack sprint: the dying dragon drops pearls from its body **at the collision step**, not its original body. Enemy total length is not in the observation. A visible chain gives a lower bound; observations from prior rounds give estimates that can go stale after eating, sprinting, splitting, or death. A trade with an enemy head currently visible is immediate on our turn; a plan to hit that head in a future round is speculative because it may move or split first.

If a worthwhile trade is out of sprint range now, an **interception goal** can stage a safe position for a later attempt while collecting pearls along the way. Use the enemy head's current facing as one clue, but model turns, splits, and several possible future destinations; facing does not force its next move. The route planner must price the approach, resulting body, sprint budget, and escape if the attack is abandoned. Recheck the enemy after every observation. If an enemy just took our pearl, treat its new head as a fresh trade candidate, not as a reason for automatic retaliation. A pearl-then-head sprint is one composite candidate whose pearl and collision are simulated in order.

Positioning our body as a barrier can be safer than head-on sacrifice: an enemy that enters a non-head segment dies while ours lives. Avoid arrangements that block our own exits or friendly routes.

### Splitting and dragon roles

Splitting conserves total length at the instant of split but reduces the parent's length and may remove the team's longest-dragon advantage. It also costs the parent's move for that round. Useful reasons are gaining an independent collector in open territory, converting a long dragon into two viable routes through a constriction, or rescuing length from a pocket. In the opening, reaching length 4 should trigger the **first safe legal split** while the expansion target has not been met. Outside the opening, length 4 alone is not enough.

Use behavioural roles, without requiring shared memory:

- **Grower:** a long dragon, or a dragon selected by its persistent local state to preserve a long-body attempt. Values safe pearls and survival heavily; normally does not split.
- **Collector:** a shorter dragon that spreads to under-served food and maps new terrain. It may trade itself for a clearly more valuable enemy, but should not waste itself on ordinary body collisions.
- **Rescue mode:** temporary override when the current body has no credible route to remain alive. Evaluate split, safe sprint, or a favourable head-on trade with an exact simulator.

Each dragon knows only its own length, its team's **unit count**, visible parts, and received sonar; it has no authoritative global role registry or enemy unit count. A local role can persist across turns in its process. A new split child's process starts blank. Policies based on own length, birth context, unit count, and local terrain must remain sensible when no teammate message arrives. Avoid relying on ID parity to identify team roles.

### Turn-dependent population policy

`UNIT_COUNT` is the exact number of living friendly dragons **now**. A dragon also keeps `recent_friends[id] = (last_seen_round, last_seen_position)` for distinct friendly IDs observed in the past 10 rounds, excluding itself. Seeing only a body segment is enough to record the ID. The recent-ID count estimates **local crowding around the proposed child's old-tail location**, not global population: unseen friends may be alive elsewhere, and a recently seen one may have moved or died. Weight older and farther sightings less; do not use the raw 10-round count as a replacement for `UNIT_COUNT`.

Let `r` be the round, `L` this dragon's length, `U` current `UNIT_COUNT`, `A` estimated traversable map area, and `D10(tail)` the age- and distance-weighted recent-friendly density around its old tail. Initially use the known `width × height` as an upper-bound proxy for `A`; do not set `A` to the tiny area seen in the first 7×7 view. Refine it as static kelp and disconnected regions become known, conservatively accounting for reachable portals. Define tunable `R_expand`, `R_finish`, `cells_per_collector`, `U_cap`, `U_late`, and `L_late`. Starting points for testing, **not claimed optimal**, are `R_expand=50`, `R_finish=400`, `cells_per_collector=30`, `U_cap=8`, `U_late=2`, and `L_late=10`. Sweep them against maps of different sizes.

```text
U_expand(A) = min(UNIT_LIMIT, U_cap,
                  max(2, ceil(A / cells_per_collector)))
p = clamp((r - R_expand) / (R_finish - R_expand), 0, 1)
U_target(r, A) = ceil((1 - p) * U_expand(A) + p * U_late)
L_threshold(r) = ceil(4 + p * (L_late - 4))
```

The decreasing `U_target` means **stop creating units sooner**; SPLIT cannot reduce the units already alive. Do not kill friendly dragons to reach that target. Recompute `U` each turn so deaths can make a replacement split valuable later.

`population.decide_split(...)` uses the following rules:

1. **Opening (`r <= R_expand`):** If `U < U_expand(A)` and `L >= 4`, try to split on this turn, normally with a child of length 2 at `L=4`. This is a strong priority over ordinary pearl routing. It still requires `can_split(k)`, a known viable first action for the child after intervening turns, a credible next action for the stationary parent, and no immediate winning move sacrificed. If any guard fails, move safely and retry at the next opportunity.
2. **Middle (`R_expand < r < R_finish`):** Consider a population split only if `U < U_target(r,A)` and `L >= L_threshold(r)`. Score the extra collector's expected pearl coverage and elimination insurance against the parent's lost move, reduced longest length, collisions, and both descendants' survival. A low `U` makes splitting more attractive; high `D10` around the child's old-tail head suppresses it even if teammates elsewhere are few. Reject *confirmed* immediate crowding through collision/continuation checks; a stale 10-round sighting is a soft penalty, not a hard prohibition.
3. **Finish (`r >= R_finish`):** Do not make routine expansion splits from a likely longest dragon. A split can still win if `U` has fallen very low and the extra survivor materially reduces elimination risk, or if it is an exact rescue from a trap. Its team-outcome estimate must beat keeping the dragon long. A recent lack of visible friends alone is not enough to split.

For each phase, evaluate several legal child lengths `k`, rather than assuming a fixed 2: `k=2` grows the unit count at the earliest possible length, while a larger child may have a safer first turn or collect pearls faster. A concrete decision procedure is:

```text
decide_split(snapshot, body, recent_friends, role, threat, world):
    U = snapshot.unit_count       # authoritative global population
    A = estimated_traversable_area(world, default=width * height)
    target, min_length = phase_thresholds(snapshot.round, A)
    if U >= UNIT_LIMIT: return NO_SPLIT
    for k in 2 .. body.length - 2:
        parent, child = simulate_split(body, k)
        if not (credible_parent_continuation(parent, threat, world)
                and credible_child_first_action(child, threat, world)):
            continue
        density = sum(exp(-(snapshot.round - f.last_seen_round) / age_scale)
                      * exp(-wrapped_distance(child.head, f.last_seen_position)
                            / distance_scale)
                      for f in recent_friends.values()
                      if snapshot.round - f.last_seen_round < 10)
        proposals[k] = expected_team_value(parent, child, role, threat, world)
                       - density_penalty(density)
    if opening and U < target and any safe k:
        return highest-value safe k as OPENING_PRIORITY
    if U < target and body.length >= min_length:
        return proposals as SCORED_SPLIT_CANDIDATES
    if exact_rescue_or_decisive_tactic is plausible:
        return relevant proposals as EXCEPTION_SPLIT_CANDIDATES
    return NO_SPLIT
```

Here `recent_friends` is a per-ID deduplicated dictionary, not the number of sightings; wrapped distance is only a cheap local-density proxy and should use known portal reachability where relevant. A crowding penalty is soft because old friend positions are uncertain. The opening branch is a **priority override** over ordinary goals, but never over exact legality, the two descendants' viability, or a known immediate win. For middle/finish, `decide_split` only proposes candidates: `goals.generate` feeds them to the split evaluator, and `policy.choose` compares their team value with the best full non-split plan. This avoids making the split module assume the value of a movement plan it has not yet computed. The exception branch is available even when the population target is already met or the length threshold is unmet. Return the phase, target, and candidates with `(k, reason, expected_parent_state, expected_child_state, local_density)` to the policy layer. The opening priority is a proposed tactic to benchmark; if it reduces win rate or longest surviving length, adjust `R_expand` and `U_expand` rather than removing the safety guards.

For an expansion split, choose the **split point**, not merely child length. Check the ordered rear segments: the child should be able to see or otherwise reconstruct its own body from its old-tail head, and it should have a safe first move after intervening higher-ID turns. A short child is not guaranteed to see its whole body if its rear chain crossed a portal. The parent must also have a safe next-turn continuation.

The proposed “long dragon splits off size `k` to attack” is possible only from the **old tail**. Generate candidate `k` values from the child's starting position, body, reachable enemy head, and sprint cost; require parent length at least 2 and a legal unit count. The child acts later the same round, after any already-existing higher-ID dragons, so its target may move before it acts. Evaluate the split plus child action as a joint, turn-ordered plan. Do not treat the child as a new attacker spawned beside the parent's head.

### Portal pockets and rescue

Once both portal endpoints are known, model them as directed movement transitions in the map graph. Evaluate each entrance side independently. For a chamber with eight traversable cells and a dragon longer than eight, **area alone does not prove death**: its body can straddle the portal, and it may reach an exit before filling the chamber. The real question is whether a sequence of legal moves exists for the ordered body as tails move and pearls alter its length.

If the head entered a small pocket and the exact search finds no safe continuation, a split can preserve length. Prefer a rear child whose new head is still outside the pocket, while the shortened parent can move inside or exit. If the child is inside too, verify both branches; splitting can merely delay both deaths. The split action itself leaves the parent head stationary while other dragons still take turns, and the child must act later this round. Compare expected surviving team length and longest-dragon length after the split with sprinting through an exit and with a deliberate trade. Deliberate suicide is the final outcome to compare, not the default rescue.

An unknown portal endpoint is a special scouting gamble, not a known-safe route. Avoid sending a valuable grower through it when a safe alternative exists. A cheap collector may explore it when map information and prospective food justify the risk. Do not chain an unseen exit into a multi-step sprint.

Store a separate risk/escape rating for **each direction** through a known portal; entering from opposite sides leads to different exit cells and possibly different pockets. The suggested pocket-farming tactic—enter short, grow on local pearls, occupy the portal approach, and later leave—should be considered only when spawn density and an ordered-body escape plan support it. Growing can fill the pocket and block its own spawns or exit. Occupying a non-head portal exit may kill an entering enemy, but it does not guarantee control of the area. Compare this plan with collecting in open space before committing a grower.

## 4. Data model and module contracts

Keep two forms of knowledge: **observed facts with timestamps** and **inferences with confidence**. Neither a pathfinder nor a goal evaluator may turn a stale observation into a certain present-day object.

| Component | Inputs | Output and responsibility |
|---|---|---|
| `adapter.observe(ct, game)` | Official helper / wire protocol | Immutable `Snapshot`: round, ID, team, position, facing, length, unit count, 49 tiles, visible parts and edges, sonar. Only this module touches helper objects. |
| `world.update(snapshot)` | Prior per-dragon world | Static edge graph; timestamped tile countdowns, pearls and occupants; candidate symmetries; portal pair state. Own memory is local to this process. |
| `body.reconcile(snapshot, predicted_after_last_action)` | Persisted own ordered body, actual visible segments and length | Actual head-to-tail cells when possible; otherwise a partial body plus an `unknown_self` flag. Detect deviations caused by an uncertain pearl, split, or a process restart before any new planning. |
| `population.observe_friends(snapshot, memory)` | Visible friendly IDs/parts, current round, 10-round sightings | Exact `unit_count` from the snapshot plus aged local-density estimates around a proposed child's old tail. |
| `population.decide_split(snapshot, body, world, threats, memory)` | Round, length, exact unit count, map area, recent local friends, role and split simulation | Phase, population target, legal child sizes, both descendant states, reasons and provisional values; applies opening priority and later thresholds. Final scored choice belongs to `policy.choose`. |
| `beliefs.update(world, snapshot)` | Sightings and timestamps | `P(pearl at tile, arrival_round)`, confidence of unseen occupancy, enemy head/length estimates. Never alters observed facts. |
| `threat.build(snapshot, world, beliefs)` | Visible and remembered enemy heads, turn order | Reachable enemy head cells by plausible sprint length, likely next-turn approaches, and uncertainty. Records whether the enemy acts after us this round. |
| `movement.simulate(snapshot, body, world, action)` | One MOVE sequence or SPLIT amount | Exact immediate legality, step outcomes, final ordered body, consumed pearls, deaths/trade result, and reason. The sole source of action legality. |
| `movement.fallback(snapshot, body, world, threats)` | All one-step moves, short verified sprints, legal rescue splits | Best available survival action with a reason, even when the goal route fails. |
| `movement.preflight(action, ...)` | Chosen action and freshest snapshot | Final exact check before output; reject malformed or accidentally fatal actions. Intentional trade and forced no-survival outcomes need explicit classifications. |
| `space.evaluate(simulated_state, world, threat)` | Ordered body at any path node, especially arrival at a goal | Number and quality of legal continuations, tail access, chamber exits, likely traps and next-turn danger. |
| `goals.generate(...)` | World, beliefs, threat, phase, local role, population decision | Pearl, future-attempt, exploration, safe-region, immediate trade, conditional interception, portal-pocket, population split, and rescue candidates with base values and confidence. |
| `routes.plan(goal, ...)` | Goal, world graph, **ordered current body**, pearl beliefs, threats | Candidate sequences of turn actions, each intermediate body, arrival body, ETA, resource cost, uncertainty, and post-goal escape evidence. |
| `policy.choose(...)` | Goal-route pairs, their intermediate and arrival body states, continuation and score estimates | Chosen plan and its **first** action, plus optional sonar message. Applies hard safety constraints and compares estimated game value. |
| `emit(action)` | Validated action | One MOVE or SPLIT, optional SONAR, `ENDTURN`, one flush. |

Suggested types (names are illustrative):

```text
Snapshot(round, my_id, team, head, facing, length, unit_count,
         visible_tiles, visible_parts, sonar_messages)
TileMemory(edge[4], portal_id[4], spawn_capability,
           last_seen, pearl_seen, next_attempt_round, occupant_seen)
Belief(value, confidence, observed_round, provenance)
BodyState(segments_head_to_tail, exact)
Goal(kind, target, value_inputs, expiry_round, confidence)
SearchState(round_offset, body, facing, consumed_pearls, uncertainty)
Plan(goal, actions_by_turn, intermediate_states, arrival_state,
     eta_rounds, post_goal_escape, predicted_outcome, uncertainty)
Action = Move(directions[1..]) | Split(child_length)
```

The existing [`bots/ourbot/mapping.hpp`](../../bots/ourbot/mapping.hpp) (C++ since 2026-10-04; the Python `mapping.py` is in tag v22) can supply the flat edge/portal and observation arrays. Its `spawns` flag is static, while `next_spawn`, pearl presence and occupancy are dynamic. Do **not** move the countdown into `spawns`: only the fact that a tile can ever spawn is static. Its `probable_pearl()` Boolean is too strong for long-unseen tiles; the belief layer should return a probability that falls as an observation becomes stale and accounts for blocked attempts and rivals. The optimistic neighbour for an unknown edge may help strategic exploration, but the exact immediate-action simulator must never treat unknown as proven safe. The present mapping implementation should be reconciled with this contract before plugging it into search.

### Per-dragon state

Store, across turns in the same process:

- confirmed terrain and portal pair transitions;
- `last_seen`, last observed pearl, next known attempt, and confidence;
- the dragon's ordered body, prior action, and predicted length after that action;
- previous goal and its last value, for mild goal persistence;
- observed enemy heads/partial lengths with age;
- distinct friendly IDs seen during the last 10 rounds, with last-seen positions and rounds; use this for local density while the snapshot's `unit_count` supplies global count;
- role, phase estimate, and a small record of recent tile visits to prevent oscillation.

On a fresh process, reconstruct what is visible and mark missing own segments unknown. A split child inherits no parent map or target. A crashed and restarted process may also lose memory. Protocol input is only a 7×7 window, so the bot must degrade gracefully rather than pretending to know unseen body or portal exits.

### Symmetry and uncertainty

Maintain candidate horizontal mirror, vertical mirror, and 180° rotation. Compare only trustworthy observations: static edges and spawn capability, and paired countdowns **only when both refer to the same still-future attempt**. Mirrored `has_pearl` or dragon occupancy can differ. Keep multiple candidates until contradicted; mirror-fill terrain only when unique, or use common facts agreed by all remaining candidates. Portal IDs and exits must be consistent with the paired edges; test inference on the supplied maps.

For memory, distinguish:

- `VISIBLE_NOW`: authoritative for the current action;
- `KNOWN_STATIC`: confirmed terrain/portal geometry;
- `PREDICTED_AT_ROUND`: an attempt is known until it occurs, but spawn success is not;
- `STALE_DYNAMIC`: prior pearl/occupant sighting with decay;
- `UNKNOWN`: no safe claim.

An observed countdown resets after an attempt, so the bot must replace its scheduled attempt on the next sighting. The hidden `min_gap`/`max_gap` can be estimated statistically from repeated sightings but should not be assumed known from a single countdown.

## 5. Exact movement and split simulator

`simulate(action)` is the contract between planning and the game engine. It must operate on a **copy** of ordered body and local pearls, never on a static blocked-tile set. At each MOVE letter:

```text
for step_index, direction in enumerate(directions):
    if step_index > 0 and current_length <= 2: fail(NO_SPRINT_BUDGET)
    source = body[0]
    edge = known edge at source in direction
    if edge is kelp: fail(HIT_WALL)
    destination = wrapped neighbour or known paired-portal exit
    if destination is unknown: mark action unproven; do not call it safe
    if destination is in current own body, including current tail: fail(HIT_SELF)
    if destination has another dragon's body: fail(HIT_OTHER_BODY)
    if destination has another dragon's head: return HEAD_ON_BOTH_DIE
    prepend destination to body
    if destination contains a pearl: remove pearl
    else: remove one tail segment
    if step_index > 0: remove one additional tail segment
    facing = direction
return body, facing, pearls_eaten
```

The collision map for other dragons is the current observation for this one action; other turns cannot interleave *within* our MOVE sequence. Only our own body and consumed pearls change between its steps. A portal transition may create a body chain whose successive coordinates are far apart; preserve sequence, not geometric adjacency. A tile's pearl countdown does not tick between sprint steps.

For SPLIT, verify `2 <= child_length <= L-2` and `unit_count < UNIT_LIMIT`, construct parent as the first `L-child_length` segments, and child as the reversed rear `child_length` segments. Model the parent as stationary this turn, the child as a new high-ID actor, and both bodies as obstacles. Do not claim the split is safe until each viable branch has a next action and later-ID threat is assessed.

Never use a simulated route beyond vision as a guaranteed current-turn action unless every crossed edge, destination occupancy, own-body interaction and portal exit is known reliably. A single ordinary step from the current head is normally visible; unknown exits and longer sprints are the main exceptions.

### Movement failsafes when the intended route is blocked

“Forward is blocked” is not itself a reason to split. The bot can move in any cardinal direction, and an ordinary safe turn preserves length and generally offers more options than a split. Apply this sequence on **every turn**, after using the latest observation:

1. Run `simulate` on the planned action. Reject a collision with kelp, our body (including the tail), another dragon's non-head body, or a friendly head. Reject an enemy-head collision too unless the policy explicitly chose the resulting mutual-death trade. A route through an unknown portal is classified as uncertain, never confirmed safe.
2. Generate all four one-step directions, even if none advances the old goal. For each, simulate the move and inspect the resulting body's next-turn exits and higher-ID enemy threats. If one or more survive credibly, use the highest-valued one and re-evaluate whether to keep the old goal or choose another.
3. Consider verified sprints when an ordinary safe turn leads to a trap, loses a critical race, or a sprint can reach a better escape. Simulate every letter and its resulting body. A sprint **cannot jump over** a blocked first step: if all four first steps are fatal, no sprint starts safely. A later sprint step may enter a tile vacated by an earlier step, including a former tail tile.
4. Consider SPLIT as an alternative action when it solves a real trap or creates a worthwhile second collector. Check legality, the stationary parent's exposure this round, its shortened body's next move, and the child's first move after intervening turns. If there is no safe movement at all, a viable rescue split may be the only survival action; if a safe turn exists, split must beat it on expected team outcome.
5. If no candidate is reliably safe, compare uncertain portal exploration, deliberate enemy-head trade, and any legal split by expected **team** outcome. Still send a syntactically valid action within the computation budget. Do not issue a known-fatal MOVE just because it followed the stored path.

The failsafe returns an action plus a classification such as `SAFE_NOW`, `RISK_AFTER_THIS_TURN`, `UNKNOWN_EXIT`, `INTENTIONAL_TRADE`, or `FORCED_LOSS`. The goal planner may replace this action with a higher-valued plan, but `movement.preflight` must simulate the final choice again before output. If that check fails, output the already computed fallback. “Safe now” proves only the action's immediate legality; later dragons and future rounds remain threat-model estimates.

## 6. Threat and space evaluation

### Enemy reachable heads

For each **visible enemy head**, build a set of destinations reachable in one action through known edges and portals. Include normal movement and plausible sprints; reject known kelp and collisions under simulated body occupancy. An enemy's own tail may vacate during its sprint, so static occupancy alone is too restrictive. Where its full body is hidden, keep an uncertainty range. Enemy length may be unknown even if its head is visible. Observed segments give a **lower** bound on length and thus do not cap sprint reach. Use an aged length estimate with an uncertainty band; for a valuable grower, also check a conservative longer-sprint scenario.

When an enemy ID is higher than ours, it can attack the head position we leave this round. When lower, it has already acted, but it can threaten next round. Distinguish a hostile action onto our **head** (mutual death) from one onto our **body** (enemy dies). The opponent may choose to split instead; no future head location should be treated as fixed. Unseen enemies add a fog risk near unexplored frontiers and portal exits.

For a visible enemy head already adjacent or within verified sprint reach, compute candidate endpoints under a small set of realistic choices: pearl pursuit, safe escape, direct head trade, and split. Evaluate our action against those outcomes. Do not give a far-away body segment the threat radius of its head.

### Traps and exits

A move can be legal now and fatal next turn. Apply the same checks to **every intermediate state and the state after goal arrival**: legal following actions from the new body, reachable free-space size, route to the moving tail, access to known portals, and whether a corridor can be exited before body growth closes it. A static flood fill is a cheap warning; it is not proof because tails move, pearls stop tail movement, sprints shorten the body, and portals can connect distant cells. For narrow or valuable positions, search 2–4 future own turns with exact body updates and a few enemy scenarios. If the goal lies farther away, do not claim its arrival body is proven safe until the search reaches it.

A pearl beside the tail is not inherently bad. It becomes dangerous when eating it prevents the tail from leaving and closes every exit. Simulate the post-pearl body and require a credible continuation before taking it. Splitting may rescue a trapped dragon only when the shortened parent and new child have viable routes; it is not a substitute for checking the space after a move.

Space quality should include `escape_count`, `reachable_area`, `tail_reachability`, `portal_exit_options`, `enemy_reachability`, and `unknown_fraction`. A move that leaves one exit beside a later-ID enemy is much worse than a move leaving three independent exits.

## 7. Goals, path planning, and action ranking

### Goal generation

Generate a small set each turn:

| Goal | Base value | Required checks |
|---|---|---|
| Visible pearl | +1 length to this dragon, amplified if it is or could become team longest | Current pearl still present; route; rival ETA and ID; post-eating escape. |
| Scheduled attempt | Expected length `P(spawn succeeds) × P(still available at arrival)` | Countdown relative to arrival round; tile occupancy at attempt; stale timer; route. |
| Pearl chain | Expected net length from several pearls | Exact per-step affordability, collision, and final escape; compare with normal turns. |
| Exploration frontier | Value of learning edges/portals/spawn tiles and discovering food | Distance, unseen risk, revisit penalty, scout/grower role. |
| Safe region | Reduced death risk / more future exits | Emergency status, portal knowledge, size and exit quality. |
| Enemy head trade | Expected gain in game outcome by killing both heads | Current head reachable now, own survival elsewhere, enemy length estimate, remaining enemy uncertainty, death-pearl ownership. |
| Enemy interception | Chance of a later favourable trade or body blockade | Plausible enemy destinations, our staged body and sprint budget, cost of waiting/approach, safe abort route. |
| Portal pocket farming | Expected local pearls and positional control | Direction-specific entry, spawn density, occupancy, body-state route out, opponent reach. |
| Population split | Extra collector coverage and team survival | Round phase, `L`, exact `UNIT_COUNT`, `U_target`, `L_threshold`, `D10` near child head, both descendants' routes. |
| Split / pocket rescue | Expected surviving length and future movement options | Legal split, exact segment partition, both branches, parent head exposure, unit capacity. |

The goal evaluator must ask the route planner for **arrival round, cost, and the complete body state on arrival**. For contention, compare arrival as `(round, dragon_id)` when both contestants would reach a tile on their own turns: an earlier ID gets it first in the same round. Current-round observations matter more than that projection because lower IDs have already acted. A scheduled pearl has little value if arrival precedes the attempt by many rounds and there is no safe waiting route, or if a rival probably takes it first. A goal can also be an intermediate waypoint: collect a pearl en route to a valuable destination rather than ranking the two independently.

### Body-state path planning

**Position-only shortest paths are insufficient.** Two routes can reach the same pearl from different sides with different bodies behind the head. One route may be fatal after eating because the tail stays put and every exit is blocked. The goal score must depend on the best *survivable route* to it, and a path can be called safe only as far as its terrain, occupancy, and future pearl assumptions justify.

Use two search layers, with the second carrying the body:

1. **Cheap distance bound:** Build a graph of tiles and directed moves using confirmed open edges and linked portals. Give unknown edges a separate exploration cost. Run bounded Dijkstra/BFS to estimate which goals might be reached in time. This ignores body shape and therefore only ranks candidates; it cannot prove reachability or safety. Wrapped Manhattan distance alone fails around kelp and portals. An A* heuristic must account for possible portal shortcuts, or use zero as the safe heuristic.
2. **Search over ordered body states:** Begin at `(current round, ordered head-to-tail body, facing, known pearls already consumed)`. Each movement successor is a *whole turn action*: one MOVE letter or a verified sprint sequence. Apply `movement.simulate` step by step to get the new body. A relevant SPLIT produces a joint parent/child state and goes through the separate split evaluator; it is not a one-body movement edge. Never merge two states solely because their heads occupy the same tile. Keep time/round offset, remaining length, body order, consumed pearls, and uncertainty attached to the state.
3. **Advance between turns carefully:** At a projected round boundary, apply known pearl-attempt timing before movement, then branch or discount uncertain spawn success, opponent movements, and teammate occupancy. Use a small set of plausible threat scenarios rather than pretending other snakes remain stationary across rounds. Exact legality applies to the currently observed turn; future-turn safety has a confidence level.
4. **Test the state after reaching the goal:** Eating the target pearl changes tail motion. For each arrival state, enumerate legal actions for at least the next turn, inspect exits and tail access, and run a longer bounded escape search for a narrow chamber or grower. If no continuation exists under known conditions, reject that route even though it collected the pearl. If survival depends on an unknown edge, future spawn, or another dragon moving favourably, retain the route only with an explicit risk penalty. The goal's value uses the best credible arrival *and* continuation, not merely the shortest path.
5. **Return a plan, then execute one action:** A plan contains its sequence of turn actions, predicted body after each, expected goal arrival and post-goal escape evidence. Emit only its first action. On the next turn, observe the actual board and recompute the plan from the actual body. The saved route is a useful prior or tie-breaker, never an instruction to follow blindly.

For example, suppose two paths both reach a pearl in two turns. Path A reaches it with length 6 but coils the body across its only exit; the pearl stops the tail moving, and all next moves hit the body. Path B spends one sprint segment, reaches it with length 5, and leaves two open exits. Path B wins unless a separate tactical outcome makes A worthwhile. A plain distance-to-pearl search would choose incorrectly.

This avoids a circular dependency: `goals.generate` supplies candidate targets and intrinsic value; `routes.plan` supplies candidate body trajectories, ETA, cost, arrival state, and continuation; `policy.choose` computes the final value of each goal-route pair. Cache the coarse distance and threat maps within the turn so each pearl does not trigger a fresh full-board search. Keep a previous goal only if its freshly planned score is within a small hysteresis margin of the best alternative. Hard-invalidate it if consumed, unsafe, unreachable, or too stale.

A tractable Python starting budget is to coarse-rank all visible pearls/frontiers, carry roughly 6–10 goals forward, enumerate one-step moves and sprints of up to 3–4 steps on **verified** cells, then search 2–4 future turns over the strongest body states. These are initial search limits to benchmark, not game rules. If no acceptable action is found, widen the emergency search to longer known routes and legal splits before declaring the position lost. Prune equivalent `(round, ordered body, facing, consumed pearls)` states; position-only pruning can erase the safe route. For a distant goal beyond the verified search horizon, plan to a safe visible waypoint or frontier, label the ultimate route provisional, and update it as new tiles enter vision.

### Comparable value calculation

Start with the game's outcome, then use a practical approximation for each `Plan`:

```text
value(plan) =
    survival_value(role, estimated_score, rounds_left)
      × P(dragon_survives_next_enemy_turns | plan)
  + P(pearl_available_at_arrival) × marginal_length_value(role, estimated_score)
  + exploration_information_value(plan, rounds_left)
  + enemy_denial_or_trade_value(plan, estimated_score)
  + safe_space_value(plan)
  - sprint_segments_spent × marginal_length_value(role, estimated_score)
  - split_congestion_and_lost_turn_cost(plan)
  - stale_or_unknown_route_penalty(plan)
```

For a head-on trade, replace the ordinary survival term with estimated **team** outcome after both deaths; do not let the formula reject every intentional trade merely because this dragon dies. For a split, value both descendants and the lost parent move. For a rescue, compare expected surviving team length and longest length over at least the next turn. Calibrate weights from match outcomes; until there is evidence, enforce lexicographic guardrails: reject certain accidental death, strongly protect a dragon when `unit_count == 1`, reject uncertain attacks by the primary grower, then maximize score among remaining choices.

Recommended implementation of the weight functions:

```text
pearl_gain(g, path) =
    P_spawn_or_present(g, arrival_round)
  × P_not_eaten_by_other(g, arrival_round, arrival_id)
  × marginal_length_value(my_dragon)

route_cost(path) =
    segments_spent_on_sprint × marginal_length_value(my_dragon)
  + time_to_arrive × opportunity_cost_per_round
  + risk_of_death_along_route × value_of_surviving_dragon
  + arrival_body_trap_penalty
  + post_goal_escape_risk

goal_route_value(g, path) = non_pearl_value(g) + pearl_gain(g, path)
                            - route_cost(path)
```

Set `P_spawn_or_present = 1` for a currently visible pearl reachable **this turn** on a checked route; lower it for old sightings and scheduled attempts. `P_not_eaten_by_other` comes from visible rival routes and ID order, with an uncertainty allowance for unseen rivals. `non_pearl_value` covers exploration information, safer positioning, or tactical enemy damage, and is zero for a plain pearl goal so length is not counted twice. `marginal_length_value` is high for a likely longest dragon, lower for a collector until that collector can plausibly overtake the leader. `opportunity_cost_per_round` can be estimated from nearby alternative pearls, not a fixed board-wide constant. Route risk uses threats at intermediate states; arrival penalties use the **body after eating or trading** plus an escape search. These are calibrated estimates; only legality and currently visible occupancy are hard facts.

Functional dependencies for each important term:

| Function | Depends on | Notes |
|---|---|---|
| `P_pearl_available(tile, arrival)` | Visible pearl, `last_seen`, next attempt, predicted occupancy at attempt, rival ETA, symmetry | After a known attempt, future reset timing is unknown. Decay remembered pearls. |
| `ETA(route)` | Confirmed graph, unknown-edge cost, **body-state transitions**, candidate sprints, turn order | Return both rounds and segments spent; position-only distance is just a lower bound. |
| `P_survive(plan)` | Exact own transitions, intermediate and arrival bodies, later-ID enemy reach, fog, post-goal exits | Certain current-turn legality and future opponent uncertainty are different quantities. |
| `marginal_length_value(dragon)` | Its length, own known/estimated team maximum, time left, score uncertainty | Near round 500, a segment on likely longest matters more than one on a short scout. |
| `trade_value(enemy_head)` | Reachability now, our and enemy length bounds, own unit count, estimated survivors, dropped-pearl access | Do not infer enemy-last status from lack of visible enemies. |
| `intercept_value(enemy_track, staging_plan)` | Future head-position scenarios, planned own body/sprint reserve, trade value, approach risk, abort path | Recompute after every enemy sighting or split. |
| `split_value(k)` | Ordered body, child/parent routes, pocket topology, round, length, exact unit count, `D10`, score horizon | Opening population bonus; later compare collector value against reduced longest length. Child acts later this round without memory. |
| `safe_space_value(state)` | Full own body at each path state, known edges/portals, reachable area, exits, enemy reach | Evaluate arrival and post-goal continuation, not only the first endpoint. |

If a safety filter blocks the first step toward the old target, do not blindly choose a random detour. Re-score the old target from the new legal first actions; retain it only if a safe route exists. Otherwise choose the best alternative (pearl, safe region, exploration, or tactical trade). This directly handles a teammate taking a pearl, an enemy splitting, or a path closing unexpectedly.

## 8. Coordination and sonar

Friendly dragons are independent processes. A later-ID teammate observes the board after an earlier teammate's move, which prevents many same-pearl collisions if its action simulator honours current occupancy. An earlier-ID teammate cannot know a later teammate's chosen move. Reduce collisions with deterministic local conventions: prefer the dragon with shorter **verified route time**, break near ties by lower ID, and have the loser choose its next-best target. A visible head is always a hard occupancy check even on a pearl; entering it kills both teammates.

Sonar sends one 32-bit unsigned value **after** a surviving action, along the new facing, through portals and wrap, stopping at first kelp or dragon part; enemies or even the sender itself can receive it. A higher-ID recipient reads it later this round, a lower-ID one next round. There is no sender or team metadata in the engine message. See [sonar](../official/sonar.md). Use optional messages for compact map/portal/pearl sightings or urgent danger. Include type, coordinates (6 bits each for maps at most 64×64), a short round stamp, and payload/quality bits. Validate age and plausibility; never make collision avoidance depend on message delivery or trust an unauthenticated message as an observed fact. `SONAR` need not displace the MOVE/SPLIT action.

## 9. Edge cases to handle explicitly

| Situation | Required response |
|---|---|
| Pearl scheduled to spawn at the next round start | Evaluate occupancy **before** any dragon moves that round. Standing on the tile blocks its attempt and resets its timer. |
| Pearl target was eaten after our last observation | Fresh visible state overrides memory. Re-score goals before moving; never pursue a missing pearl as certain. |
| Teammate with lower ID took a contested pearl | It has already moved in our round; current board shows it or its new body. Avoid its head/body and choose another goal. |
| Teammate with higher ID wants same pearl | Our move may win the race, but leave it a safe alternative. Stable ID tie-breaking reduces repeated conflicts. |
| Enemy head appears in our vision but its body extends out of view | Visible length is a lower bound only. Do not assume limited sprint range or exact trade value. |
| Enemy body is visible but its head is not | Treat visible parts as occupied; do not invent a head threat centred on them. |
| Our tail is the only apparent step | It is blocked **now**. A sprint helps only if some other first step is safe and vacates the tail before a later step. Otherwise evaluate a legal rescue split or a deliberate game-value trade. |
| Pearl beside our tail blocks the only exit after eating | Tail does not advance on the eating step. Recompute the whole body and reject the route if there is no next-turn escape. |
| Shortest route reaches a pearl but leaves no post-goal move | Reject that route; search an arrival from another side, a different goal, or a safe staging waypoint. |
| Two routes have the same arrival tile but different body shapes | Keep both states until their post-goal safety is compared; head position alone is not enough. |
| Sprint touches a pearl before a later step | Update length/body immediately and then test ability to pay for the next step. |
| Sprint first steps are safe but last step hits kelp or body | Entire command is fatal at that later step; never use approximate endpoint-only checks. |
| Crossing a portal with unknown partner | Destination cannot be checked; classify as risky exploration. Do not continue a blind sprint beyond it. |
| Crossing a known portal onto an occupied tile | Collision occurs at the exit destination. Check both directions of the portal edge independently. |
| Body crosses a portal or wrapped edge | Keep ordered segment coordinates; ordinary geometric adjacency may fail. This also affects a split child's visibility. |
| Entered a chamber smaller than our length | Run ordered-body escape search. If none, evaluate split so a rear child can remain outside and a shorter parent can move; count intervening turns. |
| A portal pocket appears safe for a small dragon but attractive for farming | Score both entrance directions, future spawn occupancy, growth, and a body-state route back out before committing. |
| Split would be legal but child has no first move | Reject expansion split. Rescue split is worthwhile only if it actually preserves useful team survival/length. |
| Opening dragon just reached length 4, with population below the opening target | Try the earliest legal split (normally 2+2), but keep moving if either descendant lacks a credible continuation or the parent is exposed while stationary. Recheck next turn. |
| Few distinct friends were seen in 10 rounds, but `UNIT_COUNT` is high | Do not infer team losses from local isolation; respect the exact global count and cap. |
| `UNIT_COUNT` is low, but many distinct friends were seen recently near the old tail | A replacement may still be useful, but penalize a child spawned into local crowding; consider another parent's tail region if possible. |
| Round increases and `U_target` falls below the current unit count | Stop routine expansion splits. Do not attempt to reduce the count by sacrificing living dragons. |
| Split child is intended to attack | Start its simulated route at the old tail, schedule its turn after existing higher IDs, and re-evaluate whether the target still exists. |
| Team unit count is already at `UNIT_LIMIT` | Do not emit SPLIT; an illegal split kills the parent. |
| Length 2 wants to sprint | Only step 1 is available unless it eats a pearl and grows before step 2. Test dynamically. |
| Our final dragon attacks enemy head | Both dying may produce a draw; compare with survival, especially if already ahead. |
| Our scout can trade for a longer enemy | Compare surviving longest dragons, other enemies, possible pearl recovery, and risk of an unfavorable draw. |
| Enemy could head-on us after our move | Later-ID reach map must include our endpoint and paths blocked by bodies; prefer an endpoint with multiple exits. |
| Death pearls appear where bodies stood | Recompute targets after deaths; prior occupant memory is stale. Do not expect every drop to be available if another dragon acts first. |
| No known safe action | Compare uncertain exploration, portal, split, and deliberate trade by team outcome. Still emit a valid action within budget. |
| Fresh split process or restart lost body memory | Mark unknown segments. Avoid assumptions about full self shape, and rebuild from observation/action history as it becomes possible. |
| A stored route disagrees with the next observation | Discard its remaining actions, reconcile the actual body and pearls, then plan anew. Do not issue the second action of an obsolete route. |
| Near round 500 with likely length lead | Prefer preserving the longest dragon, avoid speculative portals and trades, and grow safely if possible. |
| Near round 500 while clearly behind | Accept more calculated risk for a decisive pearl chain or favourable trade; pure survival loses the tiebreak. |

## 10. Turn workflow

```text
on each successful helper.update:
    snapshot = adapter.observe()
    world.update(snapshot)
    body.reconcile(snapshot, memory.predicted_after_last_action)
    population.observe_friends(snapshot, memory)  # distinct IDs, last 10 rounds
    if own body differs, target is now visibly absent, or route became unsafe:
        invalidate remaining saved plan
    beliefs.update(world, snapshot)
    role_and_phase = policy.update_role(snapshot, memory)
    threats = threat.build(snapshot, world, beliefs)
    split_decision = population.decide_split(snapshot, body, world,
                                              threats, memory)
    fallback = movement.fallback(snapshot, body, world, threats)

    if split_decision.safe_opening_priority:
        action = split_decision.action  # first safe legal split below opening cap
    else if computation budget remains:
        goals = goals.generate(world, beliefs, threats, role_and_phase,
                               split_decision, memory.previous_goal)
        shortlist = routes.coarse_rank(goals, world, body, threats)
        plans = routes.search_body_states(shortlist, body, world, threats)
        for each plan:
            check all simulated intermediate bodies
            if goal arrival was simulated:
                check arrival body and credible post-goal continuation
            else:
                mark distant goal provisional; rank its safe waypoint
            score goal value - full-route cost - trap/uncertainty risk
        chosen_plan = policy.best(plans, fallback, split_decision)
        action = chosen_plan.first_action
    else:
        action = fallback

    if movement.preflight(action, snapshot, body, world) fails:
        action = fallback
    optional_message = comms.choose(snapshot, world, action)
    memory.predicted_after_last_action = movement.simulate(action).own_body_after
    memory.previous_plan = chosen_plan if a plan was chosen else none
    memory.previous_goal = chosen_plan.goal if a plan was chosen else none
    emit(action, optional_message)
    helper.end_turn()
```

`fallback` is an actual validated MOVE or SPLIT candidate, not merely a direction default. Under extreme uncertainty, it is the least damaging valid action found. The other planned actions are never emitted this turn. On every later turn the bot rebuilds or repairs the plan using the **actual** observation and body. It may keep the same goal if a newly safe route still makes sense; otherwise it switches goals. Budget checks should reduce search depth before the 100-million-point judge limit; reaching the limit delivers no action. The first turn pays for imports and setup, and Python's helper itself has a material parsing cost. Local unsandboxed matches do not certify judge-point use; measure with `unswbc run --sandbox -v` for Python. See [timeouts](../official/timeouts.md) and [protocol](../official/protocol.md).

## 11. Implementation sequence and evidence of improvement

1. **Rule oracle:** Write an independent small local movement/split simulator and differential-test it against hand-made engine replays. Cover every cell in the edge-case table that has a deterministic expected result. A wrong simulator invalidates all later strategy work.
2. **Safe baseline:** Integrate current map storage, snapshot, body reconciliation, exact one-step legality, fallback, a short body-state continuation search, and visible-pearl / frontier routing. Run on all bundled maps in both colours.
3. **Economy:** Add timestamped pearl beliefs, coarse graph distances, goal hysteresis, arrival-body checks, and short pearl-chain sprints. Measure pearls collected, net length gained, traps after collecting a pearl, and accidental deaths.
4. **Population:** Add first-safe-opportunity opening splits under a map-scaled unit cap, then round/length-dependent split scoring using exact `UNIT_COUNT` and distinct teammates observed in the previous 10 rounds. Require both descendants' routes to be viable. Sweep `R_expand`, `R_finish`, `U_cap`, `cells_per_collector`, `L_late`, and local-density weights; compare win rate and the distribution of longest living dragon at round 500, not just total length.
5. **Tactics:** Add later-ID threat reach, opponent ETA, head-on trade evaluation, and pocket rescue splits. Measure trades by **game result after the trade**, not by enemy length killed.
6. **Information:** Add cautious symmetry inference and sonar messages. Keep only features that improve paired match outcomes after CPU cost and new failure modes are counted.
7. **Optimize:** Profile point use in the judge-like sandbox. Cache searches, cap candidate counts, and port hot loops or the complete bot to C++ only if the Python design's strength is limited by the 100M-point turn budget.

Use a fixed battery of maps, random seeds or reproducible replays, both team colours, and opponents that collect greedily, split aggressively, preserve a grower, trade heads, and camp portals. Compare each candidate to the previous bot with paired games. Record win/draw/loss, longest living dragon, total length, pearl gain, split survival, intentional and accidental death reasons, timeout/no-valid-action count, and maximum per-turn points. Inspect a sample of losses; turn them into regression cases. Local replays and the CLI are described in [quickstart](../official/quickstart.md) and [CLI](../official/cli.md).

The highest-priority unresolved experiments are: how many collectors help on each map class; how much an uncertain pearl attempt is worth; whether the enemy-head trade rule improves actual win rate; how deep pocket search must be; and whether symmetry/sonar information repays its CPU and complexity. These are tuning questions, not game-rule assumptions.

## 12. Coverage of the original `initialstrat.md`

This table records where each original idea went. “Conditional” means the idea remains a candidate strategy, with a test for when to use it. “Corrected” means the original wording conflicted with the official mechanics or assumed information a dragon does not have.

| Original idea | Disposition in this blueprint |
|---|---|
| Turn advantage, scoring, wrapped map, vision, symmetry | Covered in rules and world model. Turn order is ascending ID, not guaranteed side alternation; scoring prioritizes survival and the longest living dragon. |
| Forecast pearl attempts, compete for pearls, recheck stolen targets | Covered by timestamped beliefs, rival ETA/ID, goal-route scoring, and replanning. Attempts after the next known one are probabilistic. |
| Choose between growth and attacking, including a pearl-then-attack route | Covered by comparable team-value scoring and ordered-step simulation of composite routes. |
| Approach an enemy until a sprint trade becomes affordable; predict its direction | Conditional interception goal. Facing is a clue only; the enemy may turn or split, so refresh the plan each turn. |
| Safe path around moving snakes; reconsider the goal after a forced detour | Covered by body-state search, movement failsafes, goal hysteresis, and one-action execution followed by replanning. |
| Split to pause, rescue a portal entry, or launch a child attacker | Conditional split evaluator. Parent stays at its head, child starts at the old tail and acts later that round; evaluate both bodies and the intervening turns. |
| Classify portal sides and exploit a small pearl-rich pocket | Covered by directional portal risk and conditional pocket-farming/rescue search. Chamber area alone does not prove safety or death. |
| Sonar to coordinate teammates | Covered as optional, interceptable, timing-dependent communication; decisions do not rely on delivery. |
| Avoid own tail, friendly head collisions, oversprinting, and invalid output | Covered by exact action simulation, fallback ordering, final preflight, and point-budget rules. |
| Defend a long dragon against a smaller sprinter | Covered by turn-order-aware enemy head reach and endpoint threats. Enemy length alone does not determine danger. |
| Split early to cover the map, then preserve a longest dragon | Explicit first-safe-opportunity opening rule. Later split threshold rises with round and length; exact `UNIT_COUNT` restores population after losses, while distinct friendly IDs seen over 10 rounds measure local crowding. |
| Suicide if a portal pocket is fatal | Replaced by comparing escape sprint, rescue split, trade, and forced loss by surviving team value. |

The self-loop proposal from the original notes is intentionally excluded. This is a **strategy specification**, not an implemented bot; its performance still needs engine tests and match evidence.
