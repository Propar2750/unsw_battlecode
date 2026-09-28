# claudebot10

Based on claudebot9 (frozen at 5b692a7). Goal of this push: win at least 90% (preferably 95%) of games
against gptbot and botv3 (bots/ourbot/botv3), by adding attacking (sprint head-on trades), defending
(sprint-aware threat avoidance) and exploring on top of claudebot9's survival and growth.

## Changes

- **Sprint defence (`cb/threat.py`, branch feat/c10-sprint-defence).** `sprint_threats` maps
  the tiles a shorter enemy (known length <= ours - `threat_min_gain`) could sprint its head
  onto before our next turn: BFS from its head over the visible, dragon-free tiles (our tail
  and its own tail free), reach min(`threat_max_steps` 8, E - 1 + `threat_pearl_slack` 1),
  +`threat_hidden_extra` 2 for an enemy not wholly in view; lower-id enemies skipped in round
  499; at most `threat_max_nodes` 200 expansions. For a dragon >= `threat_min_length` 8:
  a SAFE first step onto a threatened tile becomes RISKY (the survival flood is unchanged),
  and no voluntary split while our own head is in sprint reach. The decoy split
  (`threat_split`: keep 2 segments when every survivable step is threatened, child viable,
  child head unthreatened, unit reserve respected) is implemented but **off**: it lost the bench.
  Tests: tests/test_threat.py (skips without cb.threat).

## Results

- Sprint defence, 14 maps x both colours (28 games per pair), `arena/results/20260928-*`,
  `20260929-001456-*` (not committed):

  | variant | vs claudebot9 | vs gptbot |
  |---|---|---|
  | defence + decoy split, min length 8 | 11-17 | 22-6 |
  | defence + decoy split, min length 12 | 9.5-18.5 | 24-4 |
  | **defence, no decoy split, min length 8 (default)** | 17-11, 14-14 (31-25) | 21-7, 19-9 (40-16) |
  | claudebot9 in the same runs, vs gptbot | - | 22-6, 18.5-9.5, 21-7 |

  The decoy split costs clearly; the RISKY marking alone is neutral to slightly positive vs
  claudebot9 and about even with claudebot9 vs gptbot (noise at 28 games is +-5).
