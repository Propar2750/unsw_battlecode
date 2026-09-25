# Long snakes and retained attack missions

## Exact user recording

Analyzed `claudebot9-vs-gptbot-on-big_empty-2026-09-25-200751.replay`, using the
installed official viewer decoder and real-engine command replay. Claude is A;
GPTBot is B. The replay does not embed a source hash, so historical decisions are
not automatically attributed to the current working tree.

| Measure | Claude 9 | Recorded GPTBot |
|---|---:|---:|
| Pearls collected | 1,741 | 1,793 |
| Split commands | 95 | 239 |
| Self-collision deaths | 1 | 26 |
| Other-body collision deaths | 6 | 123 |
| Highest observed length | 86 | 57 |
| Final longest | 86 | 29 |
| Final total length | 953 | 582 |

This loss is principally length retention, not insufficient food collection.
GPTBot initiated 37 enemy-head kills, including lengths 55 and 56. Some were bad
or forced exchanges: at round 250, our length-48 snake sprinted into an enemy of
length 15; at round 293, our length-50 snake hit a length-four enemy with no legal
ordinary escape. Head kills alone therefore do not measure successful offense.
All 26 audited self-deaths had no legal ordinary escape on their final turn. The
mistakes to investigate are earlier confinement, fragmentation and lost routes;
this is not evidence of 26 accepted safe moves mis-simulating self-collision.

Claude's winning dragon **63** was itself a large rear child: its parent 18 split
into 3 + 43 at round 261. Dragon 63 never split again. It reached length 60 at
365, 70 at 460, 80 at 489, and 86 at 498. Claude does not invariably keep the big
piece as parent; its emergency cut can preserve a large child too.

After reaching 70, this dragon's head appeared in only five GPTBot observations:

| Round | Our dragon / length | Actual enemy length (offline) | Enemy segments visible to us |
|---|---|---:|---:|
| 495 | 146 / 8 | 85 | 8 |
| 496 | 309 / 3 | 85 | 1 |
| 496 | 317 / 13 | 85 | 2 |
| 497 | 317 / 13 | 86 | 3 |
| 498 | 317 / 13 | 86 | 3 |

The current routine attack filter requires more visible enemy segments than our
whole length; it would reject every row. It also requires the head itself to be
visible. Seeing a long body elsewhere is not enough to know a legal kill route.
These observations explain lack of targeting, but do not prove each encounter
contained an affordable unobstructed sprint. No omniscient replay lengths enter
runtime decisions.

Sources: [summary](../results/long-user-200751.json),
[full traces](../results/long-user-200751-traces.json),
[collision audit](../results/long-user-200751-audit.json).

## Source differences that matter

- Claude's `cb/movement.py` tests time-aware room and tail access both after the
  first move and at the food destination. Its foreign occupancy can vacate with
  a delay. GPTBot has analogous room tests, but its exact future route simulator
  keeps visible foreign bodies frozen. That mismatch can reject useful routes;
  changing it needs tests against eating/splitting opponents, not optimistic
  permission to enter a currently occupied cell.
- Claude's `closes_teammate` compares up to ten reachable cells before/after a
  move. GPTBot's `closes_friend` only detects loss of the last immediate exit.
  It can therefore leave a teammate one step into a dead pocket. This remains an
  implementation gap; it has not been silently treated as fixed by the mission.
- Claude stops voluntary splitting above length 24, uses a five-round split
  cooldown, and reserves slots for long emergency rescues. GPTBot protects
  growers from routine expansion but has a much broader rescue planner. The
  replay's repeated emergency fragmentation explains why more food did not
  produce a surviving champion. Large rear children also start without their
  parent's private map, so reversing a large body is not cost-free.
- GPTBot is mostly an opportunistic attacker. Normal pursuit is considered only
  when food/exploration has no shortlist. Existing parent attack setup used to
  lose its assignment on the following economy turn; the mission below fixes
  that specific gap. It does not add whole-map hunter coordination.

## Implemented mission lifecycle

A successful `stage head attacker` split stores the target ID, last observed head,
observed size estimate, and expiry in the original parent's persistent `Bot`.
The parent keeps its map/body memory. Its usual pearl goal is cleared. The large
rear child runs independently; the parent does not pretend it can command it.

On the next turn, before any economy selection:

1. Reconcile the real body and current observation. Check target identity, team,
   expiry and whether sacrificing this parent is still justified.
2. Search a strict current-turn sprint to that target. Every substep rechecks
   occupied cells, body movement, growth and affordability. Pearls are funding
   along the same action, not competing economy goals. A found mission kill is
   selected without comparing it to ordinary pearl utility or grower status.
3. If the target is still visible but no kill exists, allow a safe ordinary step
   closer to the same target, with depth-two and room checks. No food goal is
   chosen during this pursuit. The mission lasts at most three turns after setup.
4. Missing target, expired mission, observed shrinkage, no safe continuation,
   last-survivor status or disabled attacks cancels the mission and restores the
   normal survival/economy fallback. A stale planned sprint is never executed.

Partial size remains uncertain. A complete visible chain or stationary head
(which may indicate a split) replaces the old estimate with the visible count.
Otherwise the short-lived estimate decays by two segments per observed turn,
never below the current visible count. This is a **belief**, not a certified
lower bound: a hidden split followed by movement may make the trade unprofitable.
The route is mechanically checked; profit against an incompletely visible target
cannot be guaranteed. Preserving an assignment cannot guarantee an evasive enemy
will be killed.

Setup tries parent sizes 2 through `min(MAX_ATTACK_STEPS + 1, original_length/2)`.
Enemy visible length must exceed the proposed sacrifice, rather than the original
snake length. The existing child/parent viability and enemy ordinary-reply reach
checks still apply. Utility charges only the small parent sacrifice, with enemy
removal valued at 14 and own length at 11. Setup remains available late in the
match, through round 498; it cannot start on the last turn. These are bounded
search candidates, not a hard-coded choice of a three- or five-segment head.

## Additional safeguards and remaining endgame caveat

The eight-slot reserve for small snakes now applies to checked rescue proposals
as well as unverified emergency fallback. Long dragons may still consume those
slots; this is not a guarantee the team never reaches its unit cap.

On the last turn, an ordinary move preserving length with no immediate visible
head threat takes precedence over future-room heuristics. No next-round escape
is needed. However, the replay's length-57 dragon 61 at round 499 is **not** such
a clear case: both legal moves, N and W, are adjacent to later-moving enemy head
88. The exact-history sandbox still chooses `SPLIT 28` there. Calling that split
unconditionally unnecessary would be wrong; deciding whether taking the risk
wins requires a counterfactual opponent response. The safer final-turn case has
its own regression, without claiming this recorded split is resolved.

## Validation and experiment contract

98 unit tests and 15 official-engine fixtures pass. The 31-case real sandbox
stress suite includes the same parent process emitting `SPLIT 9` then a retained
mission `MOVE E` despite an alternative pearl. Maximum is 78,396,793 points;
the mission continuation uses 19,606,309. No measured case exceeds 100M.
The final-code real-engine invariant run covered nine repository official maps,
122,801 turns and 119,603 body predictions with no certified-safe collision
(`mission-release-invariants.json`). Native invariant checks validate mechanics;
only sandbox results measure judge CPU.

The first paired comparison used Big Empty, Default, Queen of Spades and Schooltime,
both colors against unchanged Claude 9, frozen from one runtime source.
`ATTACKS_ENABLED=False` disables voluntary attack/setup/mission behavior; forced
head trades when no survival option exists remain enabled in both settings.
These are official maps. Big Empty and Default in the repository serialize
additional duplicate wrap-edge rows but have the same canonical physical edges,
tiles and starting dragons as the installed official templates; the supplied
replay embeds the repository Big Empty serialization exactly.

Its results are recorded separately in `mission-on.json` and `mission-off.json`.
A final review added teammate clearance and profitable-attack checks to the new
last-turn shortcut, and kept the small-snake reserve exclusive to rescue so
low-unit-limit opening expansion remains available. The final runtime is rerun on
Big Empty and Default in both colors and both settings, recorded in
`mission-final-on.json` and `mission-final-off.json`. These versions must not be
combined into one win rate. See
[validation](validation.md) for the completed comparison. This experiment measures
the whole voluntary attack layer, not the isolated contribution of mission memory.

The completed final-code comparison is **3/4 wins enabled vs 1/4 disabled**,
with Big Empty 1/2 vs 0/2 and Default 2/2 vs 1/2. All eight games are valid;
maximum match CPU is 76,657,007. The preceding four-map candidate was 5/8 vs 3/8.
These results support retaining attacks for the tested maps, not a claim that
mission memory alone caused the difference.
