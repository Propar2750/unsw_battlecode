# Implementation guide

## What is implemented

The bot is a complete playable project, with independent state for every dragon.
The runtime consists only of the files enumerated in `bot.toml`. Tests and tools
are development dependencies, not submission dependencies. `helper.py` is an
unchanged copy of the downloaded official Python helper.

The default enables the checked sprint-attack overlay (`ATTACKS_ENABLED=True`).
The preceding attack-free baseline won 10/14 paired Claude 9 games; the filtered
attack overlay won 13/14 on the same seven maps. Exploration changes have separate
reports and must not inherit those results. Attacks retain the same economy
pipeline, and forced-loss trades are enabled independently. Interception and
tail-child split-launch remain in the general planner. Small parent-head attack
setup is also evaluated by the default economy path. A committed setup stores a
three-turn target mission in the parent; it runs before economy planning on the
following turn. See [mission lifecycle](long-snake-analysis.md). Enemy removal is valued at
14 per segment versus 11 for our own length; see the
[attack and portal implementation](attacks-portals-and-pockets.md).

`protocol.py` parses the official wire directly, emitting 112 physical N/W edges
instead of four helper edge objects per tile. Differential tests compare snapshots
and resulting maps against the official helper. Under WASI, `main.py` directly
loads trusted compiled modules to avoid repeated import searches, inspired by
Claude 9. Native execution uses normal imports.

### Map and symmetry

`mapping.Map` stores flat arrays for observed edge kind, portal ID and neighbour,
spawn capability, last-seen round, pearl, next attempt and occupant. Geometry wraps
in both axes and is computed on demand to avoid first-turn initialization loops.
`set_edge` writes both physical sides and links a portal only with two observed,
same-orientation endpoints. Unknown exits use a distinct sentinel from kelp.

`update_symmetry` eliminates x-mirror, y-mirror and half-turn hypotheses using
newly observed physical edges and spawn capability. Runtime calls examine at most
64 changed slots with a time reserve; unexamined slots remain pending. It verifies an involutive
bijection between portal IDs on reflected pairs, rather than requiring equal IDs.
Linked transitions must reflect consistently too. Inferred data is never evidence
for inference. `transition(..., infer=True)` supplies a tentative transition only
if every remaining hypothesis yields the same answer. Static observations always
take precedence. Immediate action physics calls this with inference disabled.

Symmetric countdown hypotheses are separate because some bundled custom maps omit
the shared-clock directive. Countdown disagreement only compares still-future
absolute attempts. A unique surviving clock hypothesis can give a small resource
belief for an unseen counterpart; it cannot assert an existing pearl.

### Body and exact actions

`body.reconcile` first checks the previous predicted length/head and visible own
occupancy. Otherwise it follows visible non-head segment directions toward their
predecessors and rebuilds a known prefix. Unknown rear segments remain `-1`, never
imaginary coordinates. After an uncertain one-step portal crossing, the next
observed head and length recover the updated previous body: growth decides whether
the old tail stayed. Fresh split children reconstruct independently.

Partial-body reconstruction stops at the first unrecoverable link. It does not
iterate thousands of unknown slots. Set operations handle membership bookkeeping
in the interpreter's built-in loops. This matters for valid very long starting
dragons as well as ordinary length-three spawns.

`physics.move` checks the ability to pay each extra sprint step **before** its
destination, then the edge, own body including tail, other bodies/heads, pearl,
normal tail removal and extra sprint tail removal. It consumes each pearl once.
It returns the pre-collision body on failure or a terminal intentional trade.
Every strictly safe destination must be observed this turn and every edge directly
known; an unseen portal exit is `unknown`, even if terrain memory knows its location.

`physics.split` checks both minimum lengths and exact friendly unit count, then
returns the parent prefix and reversed child suffix. A partial body can certify
the immediate split's legality, but cannot certify the child's safety; routine
splits reject it. `preflight` repeats the chosen action before output.

### Resource routes and space

The default economy planner checks ordinary moves with space and one future body
step, then tries gated splits. Its food search explores at most 160 coarse states
keyed by `(tile, first direction)` and twelve turns. It scores current pearls,
known attempts with up to eight turns' wait, and stale/unseen exploration.
A separate bounded visibility-gain score rewards revealing unseen terrain, even
where pearls cannot spawn. Unknown targets are shortened to observed frontier
waypoints and deduplicated before expensive body checks; see [exploration](exploration.md).
Existing pearls do not inherit the wait for their next spawn timer. A future
spawn target is a moving waypoint, never an idle command.

The best four routes are reconstructed through predecessor indices. Each step
updates the ordered body and consumed pearls. The arrival must have credible
space and one further move. The coarse search can merge body shapes; unlike the
general A* below, it does not exhaust alternate arrivals. Only the first action
is emitted. All-threatened or cramped ordinary choices yield to the general
rescue planner, where defensive sprints can escape the first-step danger.

The general resource planner explores at most 180 graph cells and keeps twelve promising
nearby goals. Goals combine fresh/aged pearl beliefs, scheduled attempts, exploration,
soft competition discounts, bounded sonar hints and a small prior-goal preference.
A cheap current-window field supplies fallback food direction after the economy
path has declined the turn. A larger backward field estimates goal approach. It can route
through learned portals and provisional unknown terrain, but does not authorize
the actual move.

Normal moves are simulated first, then short strict sprints up to four letters.
Candidates retain ordered resulting bodies and consumed pearls. Continuation search
uses a beam of up to eight body states through two to four future own turns, subject
to the shared budget. Positions with the same head but different bodies are distinct.
Future searches pessimistically include growth at known upcoming spawn attempts;
other dragons remain static obstacles. These are scenarios, not future facts.

`routes.to_goal` searches ordered-body states to a shortlisted goal, keeping all
intermediate states, consumption, arrival time and the actual arrival body. A bad
arrival does not immediately end the search: another approach may leave an exit.
`score_routes` checks two post-goal turns and arrival space, then replaces the
coarse goal value with expected future gain per ETA and risk. Immediate growth is
already paid in the action score. See [goal dependencies](goals.md) for the formula.

Time-aware free-space search is capped at 100 cells (64 for arrival checks).
Own segments release only after their collision-check turn; route pearls delay
that release. It counts pearl-free room and tail-access slack, and avoids immediate
enemy head destinations. Complete visible foreign chains supply conservative
release estimates. A headless chain can expose a known tail only when all possible
predecessor cells are observed; other uncertain chains stay blocked. These are ranking estimates,
never authorization to enter a currently occupied cell. A chamber smaller than
the body receives a penalty, but is not automatically rejected: moving tails and
bodies straddling a portal can invalidate an area-only death prediction.
Safety and space evaluation run before the expensive resource field. The final
round skips unnecessary next-turn planning and prioritizes net length and attacks
from enemies who still have a turn.

### Population and roles

Opening defaults are 50 protocol rounds, about one collector per 12 map cells,
and a cap of sixteen collectors. The earliest safe short-child split is prioritized
below that target. From the end of the opening to round 400, the population target
falls toward two and the minimum split length rises toward ten. Falling targets
stop expansion; they never cause deliberate friendly elimination.

Routine expansion tries child lengths 2, 3, half the body and all but two segments.
Rescue prioritizes a rear child leaving parent length three or four, a balanced
split, and cuts which may free an adjacent segment. Both bodies remain obstacles.
For routine splits both need credible continuations, the initial child body must
fit its own vision, and its first proposed destination must be in that vision.
The child is simulated before the parent's next move. Exact team count gates
legality; distinct friendly IDs seen over ten rounds provide only a local density
penalty at the old tail.

A dragon reaching length twelve after the opening keeps a local grower preference
until shrinking below eight. The finish also protects length-eight-plus dragons.
This is not an authoritative global leader election. Rescue can bypass routine
phase/population targets but not the engine cap. When ordinary
movement has no continuation, a split may save a viable child even if the parent
has no continuation found; this scores below a rescue that preserves both.
If all searched moves fail and no jointly viable split is found, `emergency`
offers a legal stationary-parent split, including with an unknown rear body. It
explicitly risks the child. Its default is now a balanced split; it no longer
  unconditionally peels two segments from long parents. Checked rescues score the
length of descendants with credible continuations, including a viable large rear
child when the parent cannot escape. A reachable enemy head wins over unverified
emergency splitting when no credible move or descendant has been found. This replaced avoidable immediate collision deaths;
it must not be confused with a verified two-survivor expansion plan.

### Threats and trades

Every visible enemy head contributes immediate risk before optional search. A
round-robin multi-source search, capped at 160 expansions and six million points,
builds a graph-reach threat field up to six
steps. The range is a computation horizon, never an inferred maximum sprint length.
The map deliberately overestimates some paths by allowing enemy/self bodies to
vacate. Recent enemy-head sightings contribute a smaller three-round risk cloud;
a body-only sighting never creates a fictitious head.

Both ID orders threaten our endpoint before our next action. Higher IDs act later
this round; lower IDs act next round before us. On protocol round 499, lower IDs
are done. Visible foreign heads are hard collision obstacles except explicit enemy
trade candidates; friendly heads cannot become trade candidates.

The offensive policy requires another living ally, a non-grower, and a visible
enemy-length lower bound greater than ours. It compares segment value removed
against our whole original length lost, a replacement cost depending on surviving
unit count, and late-game protection for a likely longest dragon. No fixed
four-segment difference determines eligibility. The economy overlay compares this
value with forgone immediate growth, the checked food target, and collector value.
Pearls on an attack route fund subsequent steps inside that same command; there
is no separate pearl-grabbing decision that can cancel a profitable composite route.
It does not estimate a guaranteed win, enemy-last status, or a hidden enemy maximum.
`combat.immediate_attacks` reserves a ten-million-point allowance after immediate
threat construction. A cheap trade-value filter rejects routine targets whose
possible upside cannot beat the minimum economy opportunity cost before spending
that allowance. It uses body-state A* up to twelve letters and eighty
expansions, and can find pearl-then-head routes beyond the ordinary four-letter
sprint horizon. Incremental attack steps carry their paid-step index. The full
command is checked again before emission. A last-dragon trade is allowed
only as a forced-loss alternative, and can produce a draw rather than a win.
Forced rescue searches may target any enemy length, including for a grower or
last survivor. An unverified emergency split does not establish a credible escape.

`approach_scores` rewards safe staging steps for several possible future headings
and an enemy split. `split_attacks` tests reversed rear children, their own vision,
actual affordable attacks and the retained parent's continuation. It only plans
against a target that has already acted this round. Children inherit no target
and independently reconsider the attack. Trade scores also consider visible
remaining leader bounds and a small drop-recovery estimate using the actual
pre-collision body, with no claim of a global team census.

### Portal pockets

`pockets.chamber` identifies fully observed open-edge components of at most 24
tiles, with portal transitions as directional doorways. `evaluate` checks fertile,
unoccupied space, room for growth, an ordered route to a doorway, the portal move,
and two outside continuation steps before adding a small farming bonus. Opposite
entrance directions get separate current-body ratings. Large, unknown or crowded
regions use the normal routing/rescue machinery. Farming does not mean remaining
stationary, forcing a loop or assuming an enemy cannot enter.

### Sonar and runtime

The 32-bit hint layout is tag:4, kind:2, round:9, x:6, y:6, quality:5. Only pearl
hint kind 0 is currently used. At most 64 received values are processed and 24 hints
retained; data older than three rounds or contradicted by fresh vision is dropped.
Hints have small bounded exploration utility and never alter collision facts.

The bot sends at most once every four turns, and only if a directly known
post-action ray first reaches another friendly. The ray handles kelp, portals,
wrap, own body, and the WIDTH+HEIGHT limit. Sonar delivery is never required.

`main.py` exits normally on EOF despite the helper raising `EOFError`. It disables
line buffering and writes action, optional sonar/debug and ENDTURN together, then
flushes once. Strategy exceptions produce `GPTBOT_ERROR`, preserve the earlier
fallback when available and invalidate body/goal predictions. Tests consider any
such marker a failure.

The deadline is 60 million virtual nanoseconds after the per-turn start, with a
50-million startup allowance (30 million for starting lengths over 64). Input
parsing is included in that interval. First-turn module loading is also included
from the earliest application clock read; interpreter work before that read and
final preflight/output still need a measured reserve. Searches also
share a 240-expansion soft cap and phase-specific reserves. These are empirical
guardrails, not a mathematical worst-case CPU proof.
Per-turn structures have no reference cycles. Cyclic garbage collection is
disabled to avoid unpredictable scans inside a metered turn; ordinary reference
counting releases discarded states. Adding cyclic search-node references requires
revisiting this choice and rerunning long-match memory checks.

## Deliberate approximation boundaries

- There is no omniscient team-length ledger, enemy count, or shared process memory.
- Future enemy routes are risk estimates; a six-step threat search does not prove
  safety against longer sprints, hidden portals or unseen enemies.
- Future body search freezes other dragons and models only selected pearl-growth
  scenarios. It is not minimax or exhaustive pocket solvability.
- Rival ETA uses wrapped geometric distance as a soft discount; it is not a verified
  body/portal-aware racing proof.
- Goal search is capped at twelve turns and a small number of expansions for the
  best candidates. Unreached goals retain provisional field estimates, not a
  claimed arrival certificate. Alternate arrivals are searched within that cap.
- Interception is a small scenario-based positioning bonus, not minimax prediction.
- Pocket farming checks a short route out; it cannot guarantee safety after
  arbitrary future growth, unseen occupation or an enemy's chosen action.
- Split-launched attacks are proposals, not shared-process commands. Intervening
  actors may invalidate them; the new child always replans.
- CPU cutoffs can change decisions between native and sandbox matches. Judge-like
  sandbox outcomes are the relevant performance evidence.

These boundaries keep an executable, tested bot honest about what it knows. Future
extensions should enter through the same strict physics/preflight interface and
earn their cost in paired sandbox experiments.
