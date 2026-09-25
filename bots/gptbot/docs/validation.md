# Validation and rollout record

This records observed results, not a claim that the game is solved.
The newest implementation and replay diagnosis are in
[long-snake analysis](long-snake-analysis.md); earlier sections retain their
original measurements and must not be interpreted as the current release. Voluntary
sprint attacks are now enabled after completing the requested attack-free baseline
comparison. The overlay preserves the economy policy. Forced-loss trades remain
enabled independently. The exploration fix has its own before/after reports.

## Historical correctness and CPU

- 77 unit/regression tests pass. Coverage includes exact ordered movement,
  growth, portals, split scheduling, body reconstruction, symmetry, goal arrival
  bodies, arrival-round spawn growth, both enemy ID orders and rescue decisions.
- 15 independent installed-engine fixtures pass, including affordability before
  entering a pearl, current-tail collision, death drops, same-round child turns,
  occupied spawn resets, score order and rounds 0–499. Two fixtures explicitly
  verify a pearl-funded terminal head attack and its failure when funding is absent.
- The latest synthetic sandbox suite checks 27 turns: lengths 2, 3, 64, 512,
  2000 and 4000 on a 64×64 map, plus nine historical early-food observations.
  Every chosen movement is checked for legality. The suite enforces a 90M-point
  ceiling to retain margin below the actual 100M limit. See [raw stress results](../results/stress.json).
  Pre-exploration measured maximum: **78,277,413 points**, with **22,151,168 bytes** peak
  memory, below the engine's 48 MB limit.
- The attack-enabled frozen stress build also checks a 7×7 observation in which
  a length-two dragon must eat two pearls to reach an enemy head. It emits
  `MOVE EEE` using **71,086,611 points**; the full attack-enabled suite has 28
  cases. See [attack stress results](../results/stress-attacks.json).
- A completed real-engine self-play audit checked 42,673 turns on arena,
  default_small and schooltime. No action certified safe caused its own collision
  death, and retained body predictions agreed with subsequent observations.
  This audit predates the last arrival-time and rescue-value refinements; it is
  not labelled as an exact-final-version competitive test.
- A recorded Claude 9 arena match was replayed for a death audit. Our 16 self-hit
  turns had no legal ordinary move, no adjacent enemy-head trade and length below
  four. Claude had eight self-hits, also with no legal ordinary move. This isolates
  the problem to earlier decisions/other actors, rather than an accepted illegal
  first action. It does not prove earlier traps unavoidable. See [our audit](../results/self-hit-audit.json)
  and [opponent audit](../results/self-hit-audit-opponent.json).

The tools use the locally installed `unswbc` 0.3.13 engine and its actual Python
WASI meter. Native elapsed time cannot certify judge CPU. Measured cases below
the limit are evidence, not a mathematical bound on every possible input.

## Completed development comparisons

All rows below use both colours on arena, default_small and schooltime. Each
report freezes a different source/configuration; do not combine them as one
version's win rate or silently attribute an earlier result to the final ZIP.

| Frozen experiment | Wins / games | Meaning |
|---|---:|---|
| [Food-budget fix, conservative startup](../results/claude9-food-budget.json) | 4 / 6 | Removed duplicate resource planning before economy selection |
| [Food fix, improved startup and expansion](../results/claude9-food-startup.json) | 5 / 6 | Attack-free candidate; 77,023,681 maximum points |
| [Broad rescue rewrite](../results/claude9-balanced-rescue.json) | 2 / 6 | Rejected applying large-piece rescue preference to short collectors |
| [Long-only rescue refinement](../results/claude9-long-rescue.json) | 5 / 6 | Attack-free; large-piece preference limited to long trapped dragons |
| [Initial sprint overlay](../results/claude9-long-rescue-attack.json) | 5 / 6 | Same economy path, with voluntary attacks; separate frozen version |

## Completed rollout comparison before exploration changes

| Configuration | Three original maps (six games) | Four generated maps (eight games) | Total |
|---|---:|---:|---:|
| Attack-free baseline | 5 wins | 5 wins | **10 / 14** |
| Filtered pearl-funded sprint overlay | 5 wins | 8 wins | **13 / 14** |

Sources: [baseline small](../results/claude9-baseline-final.json),
[baseline generated](../results/claude9-baseline-heldout-final.json),
[attack small](../results/claude9-filtered-attack.json), and
[attack generated](../results/claude9-filtered-attack-heldout.json).
The maps were arena, default_small, schooltime, g02_tiny_maze, g03_small_portals,
g08_rooms and g09_portal_heavy, each in both colours. This completed the user's
requested baseline-first check; it does not establish superiority on all maps.
The final baseline and overlay snapshots also contain minor inactive-attack-code
refinements. These are development comparisons, not a claim of statistical confidence.

## Exploration revision

See [diagnosis and design](exploration.md) for the rejected-fog-goal bug and the
visibility-value fix. The isolated 160-turn movement probe improved observed tiles
from 896 to 1,162 at lengths three/twelve and from 1,024 to 1,162 at length 24.

- All 77 unit tests and 15 installed-engine fixtures pass with attacks enabled.
- [28-case WASI stress](../results/stress-exploration.json): maximum
  **78,318,000 points**. The length-two, two-pearl terminal head attack emits
  `MOVE EEE` at **71,155,067 points**. No CPU failure or runtime error.
- [Engine safety audit](../results/invariants-exploration.json): **30,424 turns**
  on arena and big_empty; 29,990 retained predictions checked. No action certified
  safe caused its own collision. Deaths caused by threats and forced-loss actions
  still occur; this is not a zero-death claim.
The controlled **attack-free** big_empty comparison completed in both colours:

| Side | Old result | New result | Old tiles seen at round 100 | New tiles seen at round 100 |
|---|---|---|---:|---:|
| A | Win | Win | 2,158 | 3,114 |
| B | Loss | Win | 2,161 | 3,342 |

Average round-100 coverage increased **49.5%**. On side A all 4,096 tiles were seen
by round 250; on side B 4,092 were seen by then. These are paired deterministic
games, not independent random trials. See [before](../results/exploration-before.json)
and [after](../results/exploration-after.json). Improved coverage is not itself the
victory condition: the engine's longest-survivor result decides these wins.

The combined exploration/attack candidate won **7/8** games: both colours on
arena, schooltime and big_empty, and side B on default_small. The remaining loss
is default_small side A. Maximum observed match CPU was **75,836,431 points**,
with zero logged runtime errors, invalid-action deaths or host timeouts.
Reports: [big_empty](../results/exploration-attack-big.json) and
[small maps](../results/exploration-attack-small.json). The package differs from
these frozen runtime sources only in the explanatory comment on the already
identical `ATTACKS_ENABLED=True` setting.

Coverage is the union of visible tiles across a team, measured outside the judge;
the runtime has independent per-dragon memory and cannot access that union.
The current ZIP passed a clean-extraction build and a complete sandbox match
(72,962,366 maximum points), and all archived runtime files match the working
source byte-for-byte. See [package report](../results/package.json).

## Bugs found and corrected

1. Duplicate food-field work exhausted the economy target-selection reserve.
   The cheap general-policy field now runs only if the economy path declines.
2. The old helper adapter and repeated imports consumed too much startup time.
   Direct wire parsing, compiled-module loading and a measured startup allowance
   restore useful first-turn decisions, including fresh split children.
3. Unbounded pending symmetry work could spike CPU. Each call processes at most
   64 changed edge slots with a reserve and retains the rest.
4. Existing pearls incorrectly inherited the wait for their next spawn timer.
   Food already present is scored without that wait.
5. Future arrival space used today's spawn timing. It now uses the actual arrival
   round, including accumulated growth and conservative foreign release estimates.
6. Long emergency fallback repeatedly shed two-segment children. It now defaults
   to balanced splits; checked long rescues compare large rear children leaving
   parent length three/four and score credible surviving length.
7. An unverified split could suppress a certain enemy-head rescue trade. It no
   longer counts as proof of escape. A split saving only one small piece can also
   be compared with removing a larger enemy, while a final friendly preserves a
   viable child instead of voluntarily eliminating its team.
8. The offensive score undervalued profitable pearl-through attacks. The new
   overlay compares enemy length removed with original own length lost, scarce
   unit replacement, local enemy-head crowding, finish value and forgone food.
   It does not double-charge sprint shrinkage. End-to-end tests select the whole
   pearl-through-head command and revoke it when the target shrinks.
9. Low-value attack searches were consuming movement time even when their results
   would be rejected. Routine targets now pass a cheap value filter before body
   A*. The economy alternative also counts an immediately eaten pearl only once.

10. Unknown exploration goals failed their own arrival-space test and sent the
    planner back to familiar routes. Exploration now rewards information gain and
    validates observed frontier waypoints, with duplicate waypoint checks removed.

## Reproduction and limitations

Use the commands in [workflow](workflow.md). Reports contain source hashes and
configuration overrides; newer reports also hash maps and the opponent project.
Logs/replays are local ignored artifacts. A host watchdog expiry is recorded
separately from bot CPU; older 600-second runs may have stopped before all maps.

The goal/space planners are bounded heuristics. Foreign future movement, hidden
body parts and spawn redraws remain uncertain. A finite safe continuation cannot
guarantee survival. Interception, split-attack and portal-farming code is tested
as a mechanism but is not active on every default economy turn; see the
[coverage crosswalk](strategy-coverage.md). No claim of exhaustive methodology
or universal superiority is made.

`package.py` builds a standalone ZIP, extracts it into a clean directory, compiles
it and runs a full sandbox match from that extraction. Its [package report](../results/package.json)
identifies the exact archive; regenerate it after any final runtime/config change.
No submission is uploaded or activated by these tools.

## Pocket fixes and repository relocation — 25 September 2026

The current release passes 86 unit tests and 15 official-engine fixtures. The
30-case attack-enabled sandbox stress report (`stress-pocket-fix.json`) peaks at
78,365,987 judge points, below the 100,000,000 limit. This is measured coverage,
not a guarantee for every possible state. The invariant checks cover 18,052
turns and 17,825 predicted bodies with no action certified safe hitting itself.
Unknown portal gambles are explicitly outside that certification.

The recorded Schooltime dragon's exact history through round 323 now produces
`MOVE N` at round 324, avoiding the observed pocket entry; the real sandbox meter
uses 49,434,205 points (`school324-meter.json`). See
[the replay diagnosis](attacks-portals-and-pockets.md) for the limitations.

The final paired Claude 9 benchmark is **4 wins / 8 games**: big_empty 1/2,
default 2/2, queen_of_spades 0/2, schooltime 1/2. These are the
`pocket-verified-maps.json` and `pocket-verified-regression.json` reports. The
preceding length-preservation candidate won 8/10 on a different five-map set;
that result does not apply to this release. Queen remains a weakness. Eight
interrupted-reorganization games in `pocket-fix-maps.json` and
`pocket-fix-regression.json` are marked invalid because the opponent could not
import its modules; none count as wins. The benchmark now rejects invalid actions
from either team.

GPTBot now lives in `bots/gptbot`; relocating it changes no runtime source.
Repository tests pass with 509 passed and 11 version-specific skips. Standalone
build/first-turn checks for runnable projects are recorded in
[structure-check.json](../results/structure-check.json). Packaging builds and
runs the extracted archive in sandbox self-play; this checks deployment, not
competitive strength. No compatibility link at the old location is required.

## Persistent mission comparison — 25 September 2026

The original head-split setup did not retain an attack assignment. It now saves
the target in the parent and searches its legal sprint before economy planning.
See [the implementation and exact replay diagnosis](long-snake-analysis.md).

The first frozen mission candidate, before the final-turn shortcut review, ran
16 sandbox matches on four official maps in both colors against Claude 9:

| Official map | Attacks enabled | Voluntary attacks disabled |
|---|---:|---:|
| Big Empty | 1/2 wins | 0/2 wins |
| Default | 2/2 wins | 1/2 wins |
| Queen of Spades | 0/2 wins | 0/2 wins |
| Schooltime | 2/2 wins | 2/2 wins |
| Total | **5/8 wins** | **3/8 wins** |

[Exact final-length scorecard](../results/mission-comparison-initial.json),
[enabled raw report](../results/mission-on.json),
[disabled raw report](../results/mission-off.json). Forced-loss head trades and
defensive sprints remain enabled in both settings; the toggle controls voluntary
attacks, attack setup and missions. These are single paired games per map, not a
statistical proof of superiority or a measurement of mission memory alone.

The final code adds profitable-attack and teammate-clearance checks to the
last-turn shortcut and keeps the reserve exclusive to rescue. Its independent
comparison uses Big Empty and Default, with the same two colors/settings. Do not
combine this later source hash with the table above.

Current verification: **98 unit tests**, **15 official-engine fixtures**,
**31 sandbox stress cases** (maximum **78,396,793 / 100,000,000 points**), and
**122,801 invariant turns / 119,603 body predictions** across nine maps without
a certified-safe collision. The retained parent mission uses **19,606,309 points**
in the two-turn split/attack fixture. The release archive passes extracted sandbox
self-play; measured package maximum is **78,029,434 points**. No finite test set
guarantees the CPU bound for all possible inputs.

Known remaining failure: in the first candidate's Big Empty B game, GPTBot reached
86 but lost an 80-segment snake to self-collision at round 479 and finished 47
versus Claude's 49. The mission does not solve earlier confinement or coordinated
team routing. The user's recorded final-turn 57-to-29/28 split also remains a
threatened-position decision, not a demonstrated avoidable split.

### Completed final-code paired result

| Official map | Attacks enabled | Voluntary attacks disabled |
|---|---:|---:|
| Big Empty | 1/2 wins | 0/2 wins |
| Default | 2/2 wins | 1/2 wins |
| Total | **3/4 wins** | **1/4 wins** |

All eight games were competitively valid, without invalid-action failures or CPU
violations. Maximum measured match CPU was **76,657,007 points**. On Big Empty,
the enabled final version finished 65 vs 48 in side A and 43 vs 58 in side B;
disabled finished 34 vs 56 and 28 vs 33. These are exact final longest lengths
decoded from the replays, not start-of-last-turn approximations.

[Final scorecard](../results/mission-comparison-final.json),
[enabled report](../results/mission-final-on.json),
[disabled report](../results/mission-final-off.json),
[reproducible runtime archives](../results/mission-final-artifacts.json).
The submitted ZIP uses the enabled setting. The eight-game final comparison
favors the voluntary attack layer on these two maps; it does not establish
universal superiority or resolve the surviving-long-snake problem.
