# Attack setup, portals and long-body retention

The setup description below records the preceding implementation. The current
[persistent mission update](long-snake-analysis.md) supersedes its parent-size
cap, round-400 cutoff, discounted setup score, and normal next-turn replanning.

## Findings from the supplied recordings

The official viewer decoder was used to read the actual replay events. The offline
body reconstruction checks its final longest and total lengths against the replay
result. It does not expose full-map information to the bot.

| User recording | Claude / GPT pearls eaten | Claude / GPT portal transits | Claude / GPT splits | Final longest Claude / GPT |
|---|---:|---:|---:|---:|
| Queen of Spades, 12:44:49 | 295 / 47 | 42 / 3 | 84 / 11 | 26 / 6 |
| Big Empty, 12:44:07 | 1,846 / 1,859 | 0 / 0 | 119 / 292 | 40 / 26 |

GPTBot initiated 47 enemy-head kills in the Big Empty recording, including victims
of length 61, 59 and 56. The loss was not an absence of kills: it also lost too much
length and repeatedly fragmented its own dragons. On Queen of Spades, restricted
access to food and portal regions was a major weakness.

Sources: `results/user-queen-summary.json`, `user-big-summary.json`, and the
corresponding `*-audit.json` reports. The attack audit samples at most 200 eligible
observations with current weights and generous native budgets. Those hypothetical
routes are diagnostics, not proof that every one should have been selected by the
historical policy; grower protection, alternatives and metered budget also matter.

## Attack changes

Enemy removal is valued at 14 units per segment, compared with 11 for own growth.
Own sacrificed length, replacement/crowding costs and finish protection still count.
A regression chooses sacrificing three segments to remove four over collecting one
pearl, while declining that voluntary sacrifice when it is the last friendly snake.

`combat.head_split_attack` implements the small-parent/large-rear setup separately
from the older tail-child attacker. It searches parent lengths two through eight,
never retaining a parent larger than half the original body. This is a bounded
range, not a hard-coded three-to-five prescription. It:

1. Checks legal team capacity and a complete retained body, and excludes the last
   hundred rounds from speculative voluntary setup.
2. Tests current sprint affordability, including pearls and the retained rear as
   an obstacle; the current parent head cannot already be immediately threatened.
3. Accounts for visible ordinary enemy replies, including the old enemy head
   becoming an obstructing body segment. This is a route lower bound, not a proof
   against every future sprint, portal use or split.
4. Requires a visible legal child first step and two further simulated steps, and
   a parent escape if the target leaves. Both pieces remain obstacles.
5. Discounts the prospective kill by 20%, charges the parent sacrifice and setup,
   and compares it with immediate food before choosing the split.

Splitting uses the whole turn. The parent cannot attack until its next turn, and
all intervening actors may disrupt the setup. Only the split is committed; the
next turn rebuilds the attack from the actual body, target and pearls. A concrete
regression splits 12 into parent 3/rear 9, then attacks the enemy's new head.
The large child has a fresh process and no inherited map; its simulated continuation
is conditional, not a command sent to that child.

Running attack-approach scoring ahead of the ordinary food search regressed paired
matches. It now influences economy fallback only when no food/exploration shortlist
exists; the general planner retains its bounded approach scores. Immediate and
parent-setup attacks are compared on ordinary economy turns.

## Portal exploration and connectivity

Short collectors of length at most four, with at least three friendly snakes and
before round 350, can deliberately scout an unseen portal exit. There is a
32-round per-portal cooldown and reproducible ID/portal/round diversity; each
eligible encounter is selected in one of four phases. Immediate growth, a strong
nearby route, known single-exit cul-de-sacs and grower protection suppress scouting.
The command is exactly one step with `unknown` intent. Hidden exit occupancy is
not assumed safe. Death remains possible; long dragons are not spent on this gamble.

The economy shortlist also values observed waypoints next to unlinked or out-of-view
portal exits. This gives collectors a reason to approach portals instead of waiting
until ordinary moves are exhausted. The move into the exit remains a separate,
rechecked decision.

Portal IDs were already linked immediately in `Map.set_edge`. A new cross-turn
test observes one physical edge, then its reverse side, then its remote partner.
The reverse side is not mistaken for a partner; the third observation immediately
updates transitions from both remembered endpoints. Symmetry processing is not
required for linking, and the original endpoint need not be visible again.

Known kelp and linked portals define the graph used for resource paths. A fully
observed portal-only room cannot attract a path through its walls: a regression
makes its pearl unreachable until the matching external portal is observed.
Even after linking, the goal is rejected if the arriving body blocks its only exit.
No permanent "safe prison" label is used: escape depends on the current body,
pearl growth and occupancy. Unknown boundaries remain uncertain.

## Length retention and Schooltime pocket fix

The long rescue score counted absolute surviving length while ordinary moves
mostly counted incremental gain. A rescue split could therefore beat a credible
ordinary or sprint escape solely because the original body was long. Rescue and
unverified-emergency splits are now demoted when a clear, checked depth-two move
with adequate space exists. Normal opening expansion and deliberate attack setup
remain separate decisions.

In the supplied Schooltime recording, dragon 64 had length 56 at round 319. It
continued through a corridor, reached 58, then split 29/29, 15/14 and 8/7 on rounds
332–334 before the parent died on round 335. Round 319 had only one legal ordinary
move. A specific avoidable entry occurs at round 324: east offers 32 pearl-free
cells and four unknown frontier cells; north offers 64 pearl-free cells.

Two defects combined:

- Any two frontier cells used to count as plausible escape space regardless of
  body length. For bodies longer than eight, observed room plus twice the frontier
  count must now reach the length-based room requirement before that bonus applies.
- Economy cached negative space metrics, then the general planner reset the score
  without reapplying them. Cached warnings now carry into general scoring.

The actual historical observations and actions through round 323 are retained in
`tests/fixtures/school-dragon64-inputs.json`. The regression reconstructs the body
from those observations, not omniscient replay state. At round 324 the corrected
policy chooses north. A WASI run forced the recorded prefix and then let the bot
choose normally: `MOVE N`, 49,434,205 points. This proves the decision on that
historical state; only a new complete match can evaluate the changed trajectory.

All space/frontier checks remain bounded heuristics. The bot cannot guarantee an
exit against arbitrary hidden terrain or future opponents. A finite continuation
is not a proof of indefinite survival.
