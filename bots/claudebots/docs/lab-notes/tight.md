# lab/tight

Based on claudebot7 (frozen, b16a28a). Topic: the remaining eliminations by swarm on small crowded
maps and coiled starts. Version string `lab-tight`. One change, two config switches, in `cb/hunt.py`.

## Diagnosis (claudebot7 vs swarm, instrumented copy: one LOG line per turn with reason, team size, length)

- **Not an opening problem.** On g11_coils and s3_g11_coils no dragon dies in rounds 0-5 beyond the
  usual head-on; the team reaches the 16-dragon split cap by round ~17. Swarm then fills the map with
  its unit limit of 64 short dragons (length 2-4, it re-splits at 4) and we lose by slow attrition:
  g22 team size 12 (round 12) -> 6-8 (rounds 50-240) -> 1-3 (rounds 250-345) -> eliminated;
  s3_g11 16 (round 37) -> 5 (77) -> eliminated at 110.
- **Trades throw lives away.** Deaths of our dragons, paired with the dragon's last decision:
  g11_coils 82 of 262 (31%) were `trade` (cb/hunt.py), g22 26 of 200, s3_g11 18 of 72, s1_g03 20 of 312.
  Trades happened at every team size (g11: team sizes 3-16), and s3_g11 ended with five trades in
  12 rounds at team sizes 5, 4, 3, 2, 2, then the last dragon. A trade is one of our lives (length
  2-4) for one swarm dragon of length 4, which swarm replaces with its next split; against 40-64
  enemy dragons that only thins our team.
- The rest are the known crowd deaths (all-blocked: hit another dragon / head-on; all-trapped
  head-ons), unchanged by this lab. Children are not the issue: `split` / `emergency-split` were
  the last decision of <= 10 deaths per game.

## Change (cb/hunt.py `trade_direction`, cb/config.py)

| switch | default | off | meaning |
|---|---|---|---|
| `trade_min_units` (existing, was 0) | 3 | 0 | no trade while our team has fewer than 3 dragons |
| `trade_max_enemy_heads` (new) | 2 | 0 | no trade while more than 2 enemy heads are in view (the enemy has lives to spare) |

With both off the bot plays claudebot7 exactly. Against swarm the crowd gate removes every trade
(0 trades in g22 and s3_g11; before 26 and 18).

Tests: `tests/test_tight_trade.py` (4 tests: small team, crowd gate, switches off, teammate heads
not counted); skipped on bots without `Config.trade_max_enemy_heads`. Full suite on lab/tight: 505
passed, 11 skipped.

## Results

**Swarm check** (lab/tight_vA = this config via arena/variant.py; every problem map, both colours):

| maps | claudebot7 | lab/tight |
|---|---|---|
| g11, s3_g11, g22, s1_g22, s2_g22, s3_g22, s1_g03, s2_g03 (16 games) | 4-12 | **13-3** |
| g16_odd_maze, g18_border_kelp, s2_g17_deadends, s1_g11 (8 games) | 4-4 | **7-1** |
| total (24 games) | 8-16 | **20-4** |

Remaining losses: s1_g22 as A and s3_g22 as B (elimination, s3_g22 at round 121: the early crowd),
s2_g03 as A (elimination), s1_g11 as A (length). Files: `arena/results/20260924-174250-tight-vA-swarm.md`,
`arena/results/20260924-175457-tight-vA-swarm2.md` (vB: `20260924-174250-tight-vB-swarm.md`). After the change g22 and s3_g11 survive to round 500 and win on
length (13 vs 4, 21 vs 5): 312 / 308 dragons fielded instead of 200 / 72.

**Bench vs claudebot7** (194 games): **93-101** (`arena/results/20260924-175447-tight-gate.md`).
-8, about one standard deviation: within noise, leaning negative. Standard maps 12-6 for lab/tight,
genmaps + seeds 81-95; no map family stands out (g05 6-2 and g16 6-2 for us, g12 and g13 2-6 against).
Errors 0.

Verdict: **fixes the swarm elimination losses (8-16 -> 20-4 on the problem maps) at no bench cost
beyond noise (93-101)**; not a bench improvement over claudebot7.

## Negative / not tried

- `trade_enabled=False` (lab/tight_vB) vs swarm on the 16 problem games: 13-3, the same as the gate.
  Not benched; the gate keeps trades against opponents with few dragons in view, where lab/hunt
  measured them to pay.
- Not tried for time: a bench run of each switch alone (is the -8 the crowd gate or noise?), raising
  `trade_max_enemy_heads` to 3, and the other hinted fixes (early split on coiled starts: not needed,
  see diagnosis; stricter child placement: children are not where the lives go).
