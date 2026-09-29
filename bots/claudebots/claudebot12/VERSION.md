# claudebot12

Based on claudebot11 (frozen, merged to main). Goal: robust long dragons (the ladder rewards them:
botv3 beats our claudebots there) and at least 90% vs gptbot and botv3 locally.

Focus (from the trap analysis of claudebot11, lab/c12_trapdbg, 28 games, 405k dragon-turns):
3,779 trapped splits and 6,226 emergency splits against 397 voluntary; children of forced splits die
within 10 turns 28-51% of the time. Causes: giants' split-off-2 wait loop (emergency_wait_huge),
knife-edge static after_path (room == need, frozen heads, open-at-cap), teammate crowding (a
teammate entered the region in 65% of bad runs), own coiling in pearl fields for 20+ dragons.

## Changes

- **Sprint defence for long dragons** (feat/c12-defence, measured as feat/c11-defence on
  claudebot11; `cb/threat.py`, ported from feat/c10-sprint-defence). `sprint_threats` maps the
  tiles a shorter enemy (known length <= ours - `threat_min_gain` 1) could sprint its head onto
  before our next turn: BFS from its head over visible, dragon-free tiles (our tail and its own
  tail free), reach min(`threat_max_steps` 8, E - 1 + `threat_pearl_slack` 1), +`threat_hidden_extra`
  2 for an enemy not wholly in view, lower ids skipped in round 499, `threat_max_nodes` 200. For a
  dragon >= `threat_min_length` 20: a SAFE first step onto a threatened tile is RISKY (the survival
  flood is unchanged), no voluntary split while our head is in reach, and the **decoy split**
  (`threat_split` on, `threat_split_min_length` 20): when every survivable step is threatened, split
  off length - 2 (the bulk lives on as the child at our tail) if the child's head is not threatened,
  is >= `threat_split_child_clear` 5 tiles from every enemy head, the split is legal, the unit
  reserve allows it and the child is viable. `threat_pearl_seen` (off): the pearl slack only counts
  once the sprint BFS passes a remembered pearl. Tests: tests/test_threat.py.
  Why the split and not just the marking: in the replays gptbot's killers of our 20+ dragons stand
  1-2 tiles from our head, so every step we have is in reach and RISKY marking changes nothing.

## Results

- Sprint defence, measured on claudebot11 (feat/c11-defence; same code), 14 official maps x 2
  colours x 2 repeats per pair (56 games), plain, `arena/results/20260929-06*..08*-c11def-*` (not
  committed). Wins of the variant; "h2h>=20": our dragons >= 20 long that died head-on (replays).

  | variant | vs c11base | vs gptbot | vs botv3 | h2h>=20 vs base (ours-theirs) | vs gptbot | vs botv3 |
  |---|---|---|---|---|---|---|
  | c11base (reference) | - | 44, 42 | 37, 38 | - | 241, 265 | 20, 11 |
  | marking >= 12 | 24 | 39 | 38 | 243-231 | 266 | 34 |
  | marking >= 20 | 28.5, 23.5 | 38, 42 | 40, 37 | 222-217, 240-214 | 272, 290 | 9, 14 |
  | marking >= 30 | 34.5 | 33 | 37 | 218-230 | 238 | 28 |
  | **marking + decoy split >= 20 (default)** | 26.5, 32.5 | 42, 41 | 38, 36 | **188-258, 177-245** | 259, 274 | 12, 17 |
  | marking >= 20 + decoy split >= 48 | 27 | 39 | 39 | 194-201 | 232 | 6 |

  Every difference in wins is inside the noise (two runs of the same pair differ by up to 5; base
  vs gptbot alone 44 and 42; marking >= 30, which cannot fire on the small maps, lost its games vs
  gptbot on Colosseum/arena/default). Over 112 games: decoy >= 20 vs base 59-53, vs gptbot 83 (base
  86), vs botv3 74 (base 75); marking alone vs base 52-60, gptbot 80, botv3 77. The only clear
  effect is the decoy split's in the mirror: our 20+ dragons' head-on deaths 365 against base's 503.
  Against gptbot the counts are not lower (more long dragons alive to die; not normalised).
  Default: on (design reason: the ladder rewards long dragons and botv3's HEAD split is
  ladder-proven; measured: not harmful).
- Confirming run on claudebot12 (`c12def-confirm`: help, big_empty, trophy, default, schooltime,
  devil x 2 colours, 1 repeat, round robin): claudebot12 vs c12base (claudebot12 before the
  defence) 6-6, vs gptbot 11-1 (base 11-1), vs botv3 10-2 (base 11-1). Head-on deaths of 20+
  dragons over all of each bot's games: 237 against base's 288.

- feat/c12-wait-spacing (wait cap 3 + requires-moving, team_repulsion 0.3, involuntary-split density
  cap 40 for dragons < 10), merged on top of 320b41b and played on the 14 official maps x 2 colours
  (`20260929-091025-c12-ws-check`): **lost 9-19 head to head**; vs gptbot 20-8 (claudebot12 22-6), vs
  botv3 20-8 (21-7). Not merged. The wait cap alone is untested (the density cap, which makes short
  dragons walk into pockets instead of splitting, is the likelier culprit).
- claudebot12 @ 320b41b (with long-dragon defence) in that run: vs gptbot 22-6 (79%), vs botv3 21-7 (75%).
- Sandbox timeout check of frozen claudebot11 (`lab/cpucheck/out/c11-vs-{botv3,gpt}`): 28 games on
  help, big_empty, stronghold, Colosseum, g06, g07, g22, both colours: **PASS** — max 50.2M, 0 turns
  > 100M, 0 hidden restarts (botv3 had 54 hidden restarts in the same games).
- Wait cap alone (cf9b7c7 cherry-picked on 320b41b; `20260929-094111-c12-waitcap-check`, 14 official maps
  x 2 colours): head to head 13-15, vs botv3 19-9 (without: 22-6), vs gptbot 24-4 (23-5). Neutral to
  slightly negative; not merged.
- feat/c12-robust-path (after_path headroom, moving heads, strict cap for 40+, growth control in pearl
  fields; all behind flags): none clearly reduced traps (bad starts -4%: runs after "target" turns
  64% -> 40%, but after "targets-trap" 6% -> 31%); all four together lost 15-37 to the base on the
  official maps (vs botv3 34-22, vs gptbot 42-14). Not merged. The real lever looks like the
  targets-trap fallback step and giants' pockets smaller than L/4 with the tail out of reach.
- Sandbox timeout check of claudebot12 (`lab/cpucheck/out/c12-vs-gpt`, 14 games vs gptbot on the 7 heavy
  maps): **PASS** — max 50.7M, 0 turns > 100M, 0 hidden restarts.

## Status

Frozen here (2026-09-29): claudebot11 + long-dragon sprint defence (threat marking + decoy split, >= 20).
Negative and not merged: wait cap + spacing + density (9-19), wait cap alone (13-15), robust after_path
+ growth control (15-37). Next: claudebot13 = claudebot12 + claudeswarm1's sonar gossip and late-game
champion merge (the swarm's merge lifted our longest at round 500 from 28 to 44 on average).
