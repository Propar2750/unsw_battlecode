# Strategy coverage and corrections

This is the implementation crosswalk for the supplied
[strat.md](../../../documentation/ai/strat.md) and
[initialstrat.md](../../../../initialstrat.md). “Implemented” means the mechanism
exists and is exercised; it does not mean complete information, exhaustive search
or guaranteed survival against every opponent action.

## Active policy versus experimental mechanisms

The default enables voluntary sprint trades after completed attack-free and
attack-overlay comparisons against Claude 9. `ATTACKS_ENABLED=False` remains a
control setting; both settings retain the same economy and forced rescue policy.
Interception, split attackers, portal-farming bonuses and alternate-arrival A*
remain in the general planner, which the economy path bypasses when it chooses
an action. This table does not claim every mechanism runs on every default turn.

Claude 9 informed release-time planning, conservative crowd handling, reserved
unit slots for long rescues, compiled-module loading and trade replacement/crowding
costs. The movement simulator and explicit goal predecessor/body states are ours.

## Strategy sections

| Requirement | Implementation | Boundary / correction |
|---|---|---|
| Win by elimination, otherwise longest then total | Growth, conservative trade guard, grower preference, final-round logic | No global enemy census; engine tests verify actual scoring |
| All movement/split rules | `physics.move`, `split`, `preflight` | Exact immediate rules, conditional future simulations |
| Pearl economy and countdown beliefs | `Map.pearl_probability`, local/remembered resource fields | One known attempt; hidden redraws and occupation remain uncertain |
| Exploration and coverage | Visibility gain, timestamped refresh value, observed frontier waypoints | Local memory only; no shared team map or fog safety guarantee |
| Body-dependent goal selection | `economy.choose`, `routes.to_goal`, `score_routes`, `navigation.space` | Intermediate/arrival bodies and arrival-time growth; shortlist/search caps |
| Different arrivals at the same goal | Body + consumed-set + time search keys; keep searching after trapped arrival | Regression finds a longer safe arrival after shortest one fails |
| Safe first action and post-goal escape | Immediate simulator, continuation beam, arrival space/tail checks | Two-to-four-turn continuation is not an eventual-survival proof |
| Ordinary pearl chains and sprint escape | Strict multi-letter enumeration | Four-letter general sprint horizon |
| Sprint attack, including pearl funding | Targeted body-state A* | Separate twelve-letter/80-expansion cap; actual affordability per step |
| Multi-turn attack approach | `combat.approach_scores` | Several heading/split scenarios, small bonus, fresh target check every turn |
| Team-aware trade value | `Threats.trade_value` | Marginal length, scarce-unit replacement, enemy-head crowding, finish and drop access |
| Grower, collector, rescue roles | Persistent local grower preference and candidate intents | Local roles; no ID-parity scheme or global leader fiction |
| First safe opening split | `population.proposals` and opening priority | Both descendant routes, child vision and stationary-parent threat checked |
| Round/area-dependent population | `thresholds`, exact unit count, aged distinct friends | Board area is a conservative proxy; observed local crowding is separate |
| Joint parent/child rescue | Reversed child body, child first move, both continuations | Other actors may disrupt either branch |
| Emergency split when joint search fails | `population.emergency` | Balanced default; no unconditional size-two peeling; child survival unproven |
| Long trapped dragon transfers useful length | Compare large rear children, balanced and adjacent-release cuts | Score credible surviving pieces; parent length three/four is considered |
| Doomed split versus enemy-head collision | Forced attack search and explicit escape-evidence gate | Any enemy length; unverified split is not proven rescue |
| Preserve rear and stage a small parent attacker | `combat.head_split_attack` | Split now, attack next turn only after fresh target and body checks |
| Split off attacker at tail | `combat.split_attacks` | Child vision and route checked; routine target must already have acted |
| Direction-specific portal risk | Actual directed transitions and per-turn `portal_ratings` | Body/occupancy-dependent ratings, not permanent safe/unsafe labels |
| Portal pocket farming | `pockets.chamber`, `evaluate` | Small fully observed chambers, spare growth room, body-state route out |
| Portal rescue with body spanning doorway | Common continuation/sprint/split candidates | Area alone never proves a death trap |
| Unknown portal scouting | One-letter `unknown` choice by short collectors | Population/phase/value gates, cooldown, deterministic diversity; also retains forced fallback |
| Observed versus inferred map | Separate direct arrays and revocable symmetry view | No inferred tile is used as direct evidence |
| Mirror/rotation symmetry | Static edge and spawn comparisons, portal-ID bijection | Clock candidates separate; no mirrored live pearls or dragons |
| Body reconstruction and fresh children | `body.reconcile`, prediction validation, unknown slots | No inherited map/process state; missing rear remains unknown |
| All enemy ID orders threaten | `Threats` immediate coverage plus bounded reach | Higher IDs later now, lower IDs before us next round; round 499 exception |
| Tail access and growth-sensitive room | `navigation.space`, exact body continuation | Foreign release estimates are heuristic and never immediate permissions |
| Teammate competition/last exits | Soft ETA/ID race discount; `closes_friend` | Rival ETA is geometric; actual visible heads/bodies remain hard blockers |
| Goal stolen, target split, route invalid | Fresh observation, body reconciliation, complete replanning | Previous goal gets only a small live-value preference |
| Optional coordination | Bounded aged pearl sonar hints and known delivery ray | Unauthenticated, expendable, no shared safety dependency |
| Last-turn and runtime handling | Zero-indexed final round, budgeted search, buffered output, EOF handling | Runtime and memory limits checked in actual sandbox |
| Evidence of improvement | Paired sandbox maps, archived reports, independent engine assertions | Parameter sweeps do not establish a universal win rate |

## Original ideas that required correction

- Turns are ascending ID, not alternating teams. Both lower and higher IDs can
  attack before our next action. A new child acts later in the same round.
- Seeing a body does not imply seeing its head or reciprocal head-centred vision.
- Splitting keeps the parent's head stationary; only the new child's head is at
  the old tail. It cannot teleport the parent out of a trap.
- A length-two snake can grow on the first pearl and then sprint. It cannot borrow
  a pearl from the destination of a step it cannot yet afford.
- A spawn countdown predicts an attempt, not a guaranteed pearl. Occupation blocks
  spawning and resets the timer. Symmetric terrain does not prove shared clocks
  on a custom map lacking the symmetry directive.
- An enemy head collision kills both regardless of relative lengths. A favourable
  trade is a team-value decision, never physical dominance of the longer snake.
- The suggested self-loop/split siege is explicitly excluded by the revised
  `strat.md`. Current-tail entry is illegal; finite splitting cannot provide
  indefinite waiting or guarantee containment. Normal body barriers can arise
  from safe routing, but the bot does not spend teammates to maintain a speculative
  enclosing loop.
- “Suicide when trapped” is replaced by checked moves, sprints, rescue splits,
  deliberate trades and uncertain single-step exploration before a forced loss.

## What is still approximate

The game hides future enemy actions, unobserved bodies, map regions and spawn
redraws. The bot does not claim to cover every future world state. Score horizon
uses round-based phases and local grower evidence; it cannot certify a global
length lead. Interception, drop recovery, future rival ETA and foreign-tail release
are bounded estimates. Resource paths that cannot be fully checked in budget
remain provisional. Small pocket escape checks do not guarantee an indefinitely
safe farm. Children receive no reliable command channel, so split-launch is
conditional even when the current joint simulation works.

These limitations are visible in the code and tests. Extending the search is useful
only if it preserves strict action legality and improves paired sandbox results.

Recent replay findings and detailed boundaries are in [attack/portal/pocket notes](attacks-portals-and-pockets.md).

## Persistent parent attack assignment

The parent retained by a head-attacker split now saves its target ID, last head,
short-lived size estimate and expiry. It validates and attacks that target before
food planning, including pearl-funded sprint routes. Safe pursuit can continue
for up to three turns; missing/shrunken/unreachable targets trigger the documented
fallback. Late setups can occur through turn 498. This does not imply global
enemy tracking or guaranteed interception. See [the exact replay analysis and
mission design](long-snake-analysis.md).
