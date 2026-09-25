# lab/hunt

Based on claudebot6 (frozen at 5c2f5c2), the current best.

## Hypothesis

Between strong bots every game goes to round 500 and is decided by the longest dragon, then total
length, and the colour decides many of them, so the margins are thin. claudebot6 never attacks. A dead
enemy dragon of length L drops ceil(L/2) pearls and takes L off the enemy's tiebreak. Candidate
offences: (1) cut-offs: steer so that a visible enemy head is shut into a pocket smaller than its
length; (2) head-on trades when the enemy dragon is longer than ours; (3) harvesting dropped pearls;
(4) late-game targeting of the enemy's longest dragon.

**Verdict: confirmed for (2), the head-on trade.** A dragon of length at most 4 that has a longer
enemy head on one of its four neighbour tiles steps onto it. The window shows the board as it is when
our move is applied, so the trade always happens: both dragons die. The other three ideas were measured
and did not help (see "Negative results").

## Measurements (claudebot6, before any change)

Scratch tools (in the session scratchpad, not the repo): `rec.py` wraps `unswbc run` and records every
round block that every dragon of both teams receives (round, id, team, length, window parts) and its
reply, plus every death. `analyze.py` finds the killer of each death: the part on the tile the victim
moved onto, in the victim's own last window. `batch.py` runs matches in parallel, each with private
bot copies. claudebot6 played claudebot5, swarm and hunter on all 9 maps in both colours (54 games).
The results matched the harness exactly (12-6, 15-3, 17-1).

Per game, from our side:

| vs | our turns | enemy head next to ours (start of our turn) | ... enemy longer (true length) | ... more enemy segments in view than our length | ... enemy is its team's longest | enemy head at distance 2 |
|---|---|---|---|---|---|---|
| claudebot5 | 8023 | **209** | 81 | 62 | 30 (21 with us shorter, 4.3 from round 400) | 937 |
| swarm | 7248 | 200 | 36 | 29 | 36 | 1611 |
| hunter | 4784 | 5.6 | 3.1 | 2.6 | 3.5 | 121 |

- Opportunities are common. On the crowded maps, a longer enemy head is next to one of ours about
  60 times a game. claudebot6 already moves into an enemy head 10 times a game, but only from the
  all-blocked fallback (our dragon 6.7 long, theirs 7.4).
- Enemies killed by running into our bodies without our help, by the victim's length: 521 of length
  0-4, 239 of 5-9, 102 of 10-14, 84 of 15-19, and ~200 of 20+ over 54 games. Short enemies already die
  in large numbers without our help.
- Once lab/hunt trades, it moves into an enemy head 16.8 times a game against claudebot5 (our dragon
  4.8 long on average, theirs 7.3) and 17.7 against claudebot6 (4.7 against 6.7).

## What changed

- **`cb/hunt.py` (new): `trade_direction(world, snap, dragons, cfg)`.** It returns the direction
  of an adjacent enemy head worth a trade, or None. All of these must hold:
  - `cfg.trade_enabled`;
  - our length <= `trade_max_length` (4), because a long dragon of ours may be the tiebreak dragon;
  - the team has at least `trade_min_units` dragons (0: off; see "Next");
  - the target is an enemy head, never a teammate's, on the destination of one of our four steps
    (through portals too, via `WorldMap.nbr`);
  - its visible segment count is at least max(`trade_min_enemy` = 4, our length + `trade_min_gain`
    = 1).

  The longest target wins. Its length is the visible segment count, a lower bound (exact when
  the whole body is in view).
- **`cb/strategy.py`.** `Brain.decide` asks `trade_direction` right after the first steps are
  classified and takes the trade ("trade") before anything else. This is the only deliberately fatal
  move. movement.py still owns legality and safety, and no survival rule was loosened.
- **`cb/config.py`.** New settings: `trade_enabled`, `trade_max_length`, `trade_min_gain`,
  `trade_min_enemy` and `trade_min_units`. `version = "lab-hunt"`.
- **`main.py`.** `hunt` is added to the preloaded module list.
- **Tests.** `tests/test_hunt_offence.py` (skipped for bots without `cb/hunt.py`):
  - a trade with an adjacent longer enemy;
  - no trade when the gain or the enemy length is too low, when our dragon is too long, when the
    feature is disabled, with a teammate, or with a head two steps away;
  - the longest adjacent enemy is chosen;
  - the team-size floor (`trade_min_units`);
  - Brain wiring: the "trade" reason, and no trade when disabled.

## Results

### Standard maps: `arena/results/20260924-135130-hunt-final.md`

lab/hunt, claudebot6, claudebot5, swarm and hunter on all 9 maps, both colours, 180 games, `--jobs 6`,
0 errors.

| # | bot | W-L | points | as A | as B |
|---|---|---|---|---|---|
| 1 | **hunt** | 61-11 | **61** | 32 | 29 |
| 2 | claudebot6 | 47-25 | 47 | 24 | 23 |
| 3 | claudebot5 | 43-29 | 43 | 22 | 21 |
| 4 | swarm | 25-47 | 25 | 12 | 13 |
| 5 | hunter | 4-68 | 4 | 3 | 1 |

Head to head, and final lengths (mean longest and mean total, ours / theirs):

| hunt vs | W-L | as A | as B | games lost | longest | total |
|---|---|---|---|---|---|---|
| claudebot6 | **15-3** | 8-1 | 7-2 | schooltime (A); big_empty, default (B) | 40.7 / 31.2 | 301 / 250 |
| claudebot5 | **15-3** | 8-1 | 7-2 | big_empty (A); help, trophy (B) | 43.8 / 30.8 | 308 / 245 |
| swarm | 14-4 | 7-2 | 7-2 | Colosseum, help (A); Colosseum, schooltime (B) | 26.8 / 17.9 | 242 / 264 |
| hunter | 17-1 | 9-0 | 8-1 | schooltime (B) | 46.6 / 31.1 | 445 / 31 |

For reference, claudebot6 in the same run: 12-6 vs claudebot5, 15-3 vs swarm (lost arena A and
schooltime in both colours), 17-1 vs hunter (lost schooltime B).

- Per map (points out of 8): arena 8, default_small 8, queen_of_spades 8, default 7, trophy 7,
  Colosseum 6, big_empty 6, help 6, schooltime 5. claudebot6 scored 4-6 on each. The small
  crowded maps, claudebot5's and claudebot6's weak spot, gain the most. Against claudebot6 on arena,
  lab/hunt wins by elimination in both colours (rounds 335 and 192).
- **Swarm: 14-4 against claudebot6's 15-3, one game worse.** lab/hunt wins arena as A, which
  claudebot6 loses, but it is eliminated on Colosseum in both colours, which claudebot6 wins on length
  (4 against 3 dragons alive). Swarm fields about 45 dragons of length 2-4 there, and our short dragons
  trade 1 for 1 into them until our team of about 15 is gone. See "Next" for the fix I tried.
- **Deaths**:

  | bot | wall | no valid action | timeout | self-hits | self-hits per dragon |
  |---|---|---|---|---|---|
  | hunt | 0 | 0 | 0 | 1661 | **0.211** |
  | claudebot6 | 0 | 0 | 0 | 1668 | 0.214 |

### Generated maps (arena/genmaps, 22 maps)

- Scratch runner, `m4` (the shipped settings), both colours:
  - vs claudebot6 **27-17** (15-7 as A, 12-10 as B);
  - vs claudebot5 **27-17** (14-8 as A, 13-9 as B).

  The orchestrator measured claudebot6 vs claudebot5 at 21-23 on these maps, so the gain from
  trading carries over to unseen maps. The tiny maps (g01-g03) are won by elimination.
- **Harness run with swarm: `arena/results/20260924-141053-hunt-gen.md`** (lab/hunt, claudebot6 and
  swarm, 22 maps, both colours, 132 games):

  | bot | points | vs claudebot6 | vs swarm | self-hits per dragon |
  |---|---|---|---|---|
  | **hunt** | **64.5** / 88 | **28-1-15** (15-7 as A, 13-1-8 as B) | 36-8 | 0.295 |
  | claudebot6 | 53.5 / 88 | - | 38-6 | 0.298 |

  Final lengths vs claudebot6 (mean longest and mean total): 37.6 / 34.2 and 309 / 299. There were no
  wall, no-valid-action or timeout deaths.
- **Swarm on genmaps: 36-8, 2 games worse than claudebot6's 38-6.** Both lose g01_tiny_open,
  g03_small_portals, g11_coils, g16_odd_maze and g22_crowded_small in some colour. lab/hunt loses 3
  more (g01 B, g11 B, g22 A) and wins 1 more (g16 B). This is the same weakness as Colosseum: small
  maps crowded with short swarm dragons.

### Noise control

Games are deterministic, so the same pairing always gives the same 18 games, and a small change
reshuffles them. With min_gain = 2, for example, the result against claudebot6 went from 15-3 to
6-12. To measure against noise, I made four copies of claudebot6 with tiny changes
(`straight_bonus` 0.021 / 0.019, `value_explore` 0.26 / 0.24) and played them on the standard maps
(72 games):

| build | vs 4 perturbed claudebot6 | vs claudebot6 | vs claudebot5 |
|---|---|---|---|
| no trade (= claudebot6) | 41-31 | (mirror) | 12-6 |
| trade, max length 4 (**shipped**) | **46-26** | **15-3** | **15-3** |
| max length 6 | 45-27 | 13-5 | 13-5 |
| max length 8 | 45-27 | 14-4 | 13-5 |

Against the perturbed copies, all the trade builds gain about 4-5 games of 72. Against the two real
opponents they gain 4-6 of 36. Over all 108 standard games, the shipped build goes 76-32; claudebot6
goes 62-46 (counting its mirror as 9-9).

## CPU (judge pricing, `--sandbox`)

`arena/results/20260924-144409-hunt-sandbox.md` (lab/hunt vs claudebot6 on big_empty, help and
schooltime, `--jobs 3`):

| bot | max points per turn | mean | turns sampled |
|---|---|---|---|
| hunt | **43.1M** | 25.7M | 37955 |
| claudebot6 | 42.6M | 25.7M | 37203 |

Both help games hit the harness's 600 s wall-clock limit under sandbox pricing, with 4 agents sharing
the machine. That is the harness's timeout per match, not a bot timeout, so help has no CPU sample.
On help, claudebot6 was measured at 44.2M earlier. The trade check is one pass over the visible
dragons and four table lookups, before any search, so it adds nothing measurable. The maxima are the
child first turns that claudebot6 already has.

## Negative results (all removed from the code except `trade_min_units`)

Scratch runner, standard maps, both colours; "sum" is out of 36 against claudebot6 + claudebot5.

| idea | vs claudebot6 | vs claudebot5 | sum | other |
|---|---|---|---|---|
| trade, max length 4 (shipped) | 15-3 | 15-3 | 30 | perturbed 46-26 |
| max length 3 | 12-6 | 12-6 | 24 | |
| max length 16 | 14-4 | 11-7 | 25 | |
| min gain 0 (equal lengths trade), max 8 | 13-5 | 12-6 | 25 | |
| min gain 2 | 6-12 | 15-3 | 21 | |
| min gain 4, max 8 | 12-6 | 11-7 | 23 | |
| min enemy 2, max 8 | 11-7 | 12-6 | 23 | |
| min enemy 6 | 8-10 | 11-7 | 19 | |
| late game: from round 450, trade up to length 12 | 15-3 | 15-3 | 30 | perturbed 42-30; genmaps vs claudebot6 28-16 |
| **cut-off** (below) | 11-7 | 15-3 | 26 | perturbed 42-30 |
| **approach** (below) | 13-5 | 13-5 | 26 | p1 11-7, p2 13-5 (shipped: 9-9, 13-5) |

- **Cut-off** (`hunt.cutoff_direction`). Among the SAFE, survivable first steps, prefer one that shuts
  a visible enemy head within 3 steps into a pocket smaller than its visible length + 1 (capped at
  16), when leaving that tile free would not. The pocket is judged with the time-aware teammate
  flood (movement._team_room). Instrumented (4 maps vs claudebot6, 8 games), it fired 13 times a game.
  After 62% of those, an enemy near the cut died within 6 rounds, against 16% after an ordinary
  target move with an enemy head as near. So the cut-offs work, but the victims are short, the
  detours cost pearls, and the result did not improve. Opportunity (1) is real but does not pay.
- **Approach.** A dragon that would trade steps next to a longer enemy head, so that a trade is on
  the next turn. The enemy moves first and simply steps away (claudebot-style bots treat tiles next to
  a head as risky), so this only costs pearls.
- **Late-game targeting** (opportunity 4) is the "late game" row. Trading longer dragons of ours from
  round 450 made no difference.
- **Harvesting dropped pearls** (opportunity 3) needs no new code. Dropped pearls are visible pearls,
  and targets.py already values them fully.

## Exploitability

- Could an aggressive ladder bot do this to us? A trade needs our head next to theirs at the start of
  their turn. Our movement already takes a RISKY step (one a foreign head can also reach) only when no
  SAFE step survives, and never splits with a foreign head next to ours. That is also why hunter
  (which never steps next to a head) gets only 5.6 adjacencies a game against us. The 200 a game
  against claudebot5 and swarm come from the crowded maps, where both sides are forced into risky
  tiles. A bot that trades exactly like lab/hunt is the mirror match. The one real weakness found is
  a numerous swarm of short dragons, which trade 1 for 1 with ours (Colosseum above).
- Our long dragons never trade (length 5 or more), so the tiebreak candidates are never spent.

## Next

- **`trade_min_units`** (in the code, 0 = off): trade only while the team has at least that many
  dragons. With 8, Colosseum vs swarm went from 0-2 to 1-1 (scratch, 2 games). It has not been
  screened against claudebot6, so it is not shipped.
- The four other candidate settings (max 6, max 8, late 12) are within noise of the shipped one. A
  larger opponent pool (the perturbed copies plus genmaps) is the way to separate them.

## Tests

`CB_BOT=lab/hunt ./run_tests.sh`: every test passes except 7 in `tests/test_robust_dragons.py` and
`tests/test_robust_strategy.py`. Those files belong to the lab/robust agent. They skip only
claudebot1-6 by name, so they run against any other bot and test features that lab/hunt does not have
(portal-aware reconstruct, blind-portal rules). They are not related to this change.
`tests/test_hunt_offence.py`: 8 passed; skipped on claudebot6.
