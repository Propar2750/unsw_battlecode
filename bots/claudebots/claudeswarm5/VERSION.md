# claudeswarm5

## What the user asked (verbatim)

> do it autnomously over the night u dont need my permission to imrpove the claudebotseries and generate more diverse variety of bots. no changes in any other bots though.

The next version of claudeswarm4 (copied verbatim from bots/claudebots/claudeswarm4 at
claudebot14 c3e2ac6; claudeswarm4 stays frozen). The brief: diagnose claudeswarm4's losses
to claudebot14 and botv4 on the ladder maps (portals 0-8, trophy 0-8, default 2-6), fix the
biggest causes, port claudebot14's portal head-on warning, and turn the swarm's total length
into a longest dragon that wins at round 500. The changes are listed under "claudeswarm5"
below; everything after it is claudeswarm4's own VERSION.md, kept as the starting point.

## claudeswarm5

Development was stopped early at the user's request. The bot is claudeswarm4 plus one
change, the portal warning; everything else below was measured and left out.

### How it was measured

- `arena/ladder` (the 10 real ladder maps), both colours, 2 repeats: 40 games per opponent,
  vs claudebot14 and vs botv4, plain runs (no sandbox), 4 jobs. A line moves by about +-4 wins
  in 20 between runs of the same code, so decisions lean on a mechanism metric from the replays.
- Variants were config overrides (`arena/variant.py`) of a snapshot, or code behind Config keys.

### Baseline (claudeswarm4 copy, b987ecd)

| opponent | W-L | our / their final longest (r500 games) | our / their total length (r500 games) |
|---|---|---|---|
| claudebot14 | 13-27 | 25.8 / 34.3 | 122 / 77 |
| botv4 | 18-22 | 26.3 / 35.5 | 117 / 63 |

Diagnosis (replays, `tools.replayview`, debug-log runs):

- **The round-500 longest, not the economy, loses most games that go the distance.** Our total
  length at r500 is about twice theirs, but our longest is ~75% of theirs. Over 560 games of the
  variants below (all close to the baseline): Portals **0-56**, always at r500, longest 16 vs 46
  with total 68 vs 56; Autarky longest 25 vs 40, Default 27 vs 40, Queen of Spades 18 vs 34,
  Prisoners Dilemma 13 vs 26; Schooltime (42 vs 45) and Slithery Fight (38 vs 40) are close.
- **Why the longest stays short.** Our longest dragons keep being cut down: "all-trapped" /
  "all-blocked" turns in crowds of our own 2-4-long dragons, then trapped-, threat- and
  emergency-splits (Portals: 18 -> 16 -> 15 -> 12 -> 10 -> 9 in 60 rounds), deaths of 12-21-long
  dragons on all-blocked turns at the 64-unit limit (no split is legal there), head-ons with
  enemy split children that appear at an enemy tail, and a flurry of 2-off voluntary splits of
  11-24-long dragons in rounds 450-499 (schooltime: 68 splits in the last 50 rounds). Long
  dragons spend 28-66% of their turns in all-trapped / targets-trap (young processes, which
  have seen only their window, the most), so they rarely eat.
- **Eliminations** (Trophy 8-48 with 42 eliminations, Devil, Queen of Spades): the enemy farms
  the food areas (Trophy's cup, Devil's tubes, Queen's two pearl rooms) while our small dragons
  back off from their heads (the ladder-tuned head safety) or wander on explore targets; our
  pearl intake there is 5-15x lower. On Devil our 2-long dragons also die in the 1-wide tubes
  when the dragon ahead stops (all-blocked: 293 of 344 deaths in one game).
- **Friendly head-ons through portals**: 5.5 deaths a game vs claudebot14, 20-34 a game on Portals.

### Change 1: portal warning (cea2ee9) - kept

claudebot14's fix, ported to the swarm's gossip: a head that ends its turn on a tile with a
portal edge sends a T_DEAD | F_WARN word naming that tile through each such edge (not the one
behind it), in place of that ray's gossip word (`comms.portal_warning`, `Brain._warn`). A
teammate that hears it (this round's or last round's word) treats the tile as a teammate's
head (`Gossip.warned`, `Brain._warned_heads`): a step onto it is BLOCKED, a higher-id sender
makes the tiles next to it RISKY, and while a named head is out of view no idle blind step goes
through an unlinked portal and the all-blocked fallback does not rank one first. Tests:
`tests/test_swarm5_portal_warning.py`.

| | vs claudebot14 | vs botv4 |
|---|---|---|
| friendly head-on deaths (40 games) | 220 -> **6** | 272 -> **14** |
| W-L | 12-28 (base 13-27) | 21-19 (base 18-22) |

### Measured and left out (all on top of change 1; 40 games per opponent)

| variant | vs claudebot14 | vs botv4 | final longest us/them (cb14; v4) | mechanism |
|---|---|---|---|---|
| change 1 alone (reference) | 12-28 | 21-19 | 26.7/35.1; 26.9/32.7 | |
| late splits: from r300 only dragons <= 5 split, none from r420 | 12-28 | 21-19 | 26.4/36.6; 28.2/39.2 | no longer longest |
| no voluntary split from r200 (botv4's cut-off) | 10-30 | 15-25 | 26.4/41.0; 29.3/40.4 | no longer longest; worse |
| unit reserve 4 slots for dragons >= 8 (emergency_reserve 4/8) | 14-26 | 19-21 | 25.5/37.2; 27.7/35.4 | self-deaths of 10+-long dragons at the unit limit 55 -> 16 per 40 games; longest unchanged |
| ladder cascade merge in the last 60 rounds (cascade from r440) | 14-26 | 16-24 | 22.8/36.7; 27.1/36.5 | no longer longest |
| big-dragon trap margin from length 8 (big_length 8, ratio 0.25) | 11-29 | 19-21 | 24.3/35.4; 27.1/39.9 | none |
| ... from length 12, ratio 0.34 | 11-29 | 20-20 | 24.5/37.2; 29.0/35.2 | none |
| trapped split only when the pocket's edge is seen (unknown tiles and unlinked portals open) | 14-26 | 20-20 | 27.7/33.9; 30.3/35.8 | keep-2 splits of 8+-long dragons 5.1-5.9 -> 5.7-6.0 a game: unchanged |
| + portal escape (step through an unlinked portal before any split when trapped) | 17-23 | 18-22 | 29.3/34.8; 28.0/38.9 | Portals still 1-7 (longest 16 vs 48) |
| portal escape alone | 14-26 | 21-19 | 24.8/35.7; 29.1/33.8 | Portals 0-8 |

None moved the longest dragon beyond noise, so none is in the bot. The code was reverted.
Built but not measured (reverted): an endgame horizon (in the last 40-80 rounds a pocket only
has to hold the moves left in the game), and no voluntary split with 3+ teammate heads in view.

### CPU

Not re-measured (development stopped before the sandboxed check). The only new per-turn work
is the warning: at most 4 edge lookups to build it and one pass over the named tiles (usually
none) on receipt; claudeswarm4's check was max 57.5M, 0 hidden restarts.

### Gaps and next steps

- The round-500 longest is the main gap (Portals 0-56). Every cheap lever above (split
  cut-offs, late cascade, trap margins, reserve) left it at ~75% of the opponent's. The
  next things to try are the two built above that were not measured: the endgame horizon (so
  long dragons stop splitting and can eat into pockets in the last rounds) and the crowd rule
  for voluntary splits (Portals: our 30 dragons of <= 9 box each other in; body_team deaths
  100-160 a game there).
- Long split children forget the map (a new process), and our survival flood treats unseen
  tiles and unlinked portals as walls, so a long child is "trapped" 44-66% of its turns.
- Food on sparse maps (Trophy, Queen of Spades, Autarky): the enemy farms the pearl areas while
  our dragons back off from their heads; the swarm's exploration finds 5-15x fewer pearls there.
- The friendly head-ons left (6-14 per 40 games) are split children whose heads appear on the
  far side of a portal before they can warn anybody.

---

# claudeswarm4

## What the user asked (verbatim)

> do it autnomously over the night u dont need my permission to imrpove the claudebotseries and generate more diverse variety of bots. no changes in any other bots though.

The next version of claudeswarm3 (copied verbatim from bots/claudebots/claudeswarm3 at
claudebot14 d7857f8; claudeswarm3 stays frozen). It is "claudeswarm3 plus the ladder-meta
economy" from docs/c14-plan.md; the evidence is docs/ladder-analysis-2026-09-29.md (20 lost
ladder replays vs 1770-2100 teams that all run the same swarm, "B"). The changes are listed
under "claudeswarm4" below; everything after it is claudeswarm3's own VERSION.md, kept as the
starting point.

## claudeswarm4

### What is on (swarm profile; `Config()` itself is still claudebot10's bot)

1. **Economy** (66271e0, fcfe8d1). Every dragon of 4+ splits (2 off the rear) all game while
   the team is below the unit limit: no area cap (`swarm_cells_per_dragon` 0), no round
   cut-off (`swarm_rush_rounds` 500, `split_stop_round` 500), no 12-unit reserve
   (`emergency_reserve_units` 0, so escape splits are legal up to the limit), no food-poor
   rule (`scarce_units` 0). Second part, found in replays: the survival flood counted a pearl
   tile as no room and wanted length + 4 free tiles, so 2-4-long dragons never entered the
   kelp classrooms where Schooltime's food is (5-60 pearls by round 100, botv4 230-350). Now
   a dragon of <= 5 that can still split counts pearls as room (`Occupancy.pearl_room`,
   `pearl_room_max_length` 5) and the survival margin is 1 (`trap_fill_margin`; small maps
   keep 3).
2. **Head safety tuned to the ladder teams** (1a249d4; `safety_*`, `threat.near_threats`,
   `hunt.even_trade`, `Brain._least_exposed`, `Brain._back_off`). Every dragon: a step onto a
   tile an enemy head not longer than us (unknown length counts) reaches by a step or a
   2-step sprint is RISKY, and no voluntary split while our head is in that reach; with no
   SAFE survivable step, a sprint-reach tile beats one next to an enemy head; an adjacent
   enemy head at least as long as us is traded first ("even-trade", team of 2+); with 2+
   enemy heads in view and no more of ours, the first step keeps as far from them as it can.
3. **Portals** (2796a36): idle blind-portal crossing at any team size
   (`blind_portal_min_units` 1, was 4).
4. **Merge**: claudeswarm3's adaptive merge is kept (the cascade lost, below), plus a
   **protected grower** (1fe5a70, 8b6bdfb): the gossip's champion plays as the champion (no
   split, no trade, bodyguards) from round 150 instead of 400, and keeps out of a step or
   2-step sprint of every enemy head, longer ones too (`champion_avoid_all`).

### Built, measured, left off (code kept behind Config keys)

- **Dead-end rule** (f0a5b71; `movement.dead_end`, `deadend_max_length`): a 2-3-long dragon
  never steps into a closed, cycle-free region (it can neither turn round nor split out).
  Off since 8869cbb: it lost three times (below). Short dragons eat the pockets' pearls and
  split out at 4.
- **Split-parent check** (2ba3ef8; `movement.split_parent_viable`): a voluntary split also
  needs a way out for the 2-long front (2 of 3 split-parent deaths in the fed games were
  such fronts). Off since 8c7e446.
- **Late caution** (0057811; `late_caution_*`): from round 400 dragons of 8+ use margin 4,
  no pearls as room, no farming. Off since 8c7e446.
- **Merge cascade** (131a5b6, 1fe5a70, 0e954a5; `swarm.cascade_feed`, `cascade_*`): the
  ladder teams' merge (from round 300, or at the unit limit, die next to a strictly longer
  teammate within 3), with a lead hold (no cascade while our champion leads the longest
  enemy seen) and early recycling only for 2-long dragons. Off since 1739fed.

### How it was measured

- `arena/ladder` as first handed over had every tile at spawn window 0-0 (the replay's map
  text zeroes spawns), so no pearl ever spawned: those runs measure fights only (mostly
  draws; swarm4 vs botv4 10-4-6 at change 1). I first rebuilt the windows from the 20 ladder
  replays' spawn events ("ladderfed": local `maps/` windows where the replays matched them,
  estimates for Portals, Slithery Fight, Dilemma, Queen); then claudebot14 got the real maps
  from the API (6147ae1), used for everything below as `lab/ladderreal` (the merge of
  claudebot14 into this branch was not allowed in this session, so the maps were read from
  claudebot14 with `git archive`). 10 maps x 2 colours, local engine, 5 jobs, plain runs.
- 20 games per line; a null test of three identical copies went 21 / 20 / 19 of 40, so
  about +-4 wins in 20 is noise.

### Per-change results (real ladder maps, 20 games per opponent)

| build (commit) | vs claudeswarm3 | vs botv4 | our units at r100 (vs botv4) | our pearls / game (vs botv4) |
|---|---|---|---|---|
| copy = claudeswarm3 (7472b4d) | 6-14 (mirror) | 7-13 | 13.8 | 418 |
| 1a economy: splits (66271e0) | 12-8 | 4-16 | 14.6 | 450 |
| 1b pearls as room, margin 1 (fcfe8d1) | 14-6 | 6-14 | 17.6 | 670 |
| 2 head safety (1a249d4) | 14-6 | **12-8** | 18.0 | 654 |
| 3 dead-end rule (f0a5b71) | 10-10 | 5-15 | 18.9 | 599 |
| 4 cascade merge (131a5b6) | 4-16 | 4-16 | 19.4 | 701 |
| 5 portals (2796a36) | 5-15 | 5-15 | 18.6 | 665 |
| 3b split-parent check (2ba3ef8) | 6-14 | - | - | - |

Reconstructed-spawn maps ("ladderfed", 40 games per opponent): change 1a alone 15-24 vs
claudeswarm3 and 8-32 vs botv4; with 1b 35-5 and 18-22. Margin sweep there (5 maps, 10 games
vs botv4): margin 4 2-8, 2 6-4, **1 8-2**, 0 7-3; margin 1 beat 0 and 2 head to head 6-4.
Pearls-as-room for <= 5 beat off 8-2 head to head.

### A/Bs that decided what stays on (real ladder maps)

| A/B (games per pair) | result |
|---|---|
| adaptive merge vs cascade (40) | adaptive 32-8; vs botv4 adaptive 16-24, cascade 6-34 |
| grower from 150 vs from 400 (20) | 150 won 12-8; vs botv4 9-11 against 6-14 |
| dead-end rule off vs on (20, at 1739fed) | off won 11-9; vs botv4 11-9 against 6-14 |
| dead-end off vs on, and farming from 4 vs 2 (20, at 8b6bdfb) | off won 11-9 and 13-7; farming length made no difference (11-9) |
| split-parent check off vs on (20, at 8869cbb) | off won 14-6 |
| late caution off vs on (20, at 8869cbb) | off won 14-6 (and 13-7 over "parent check off") |

Why the cascade lost: it fired ~55 times a game in rounds 100-299 (recycling at the unit
limit) and ~60 more in 300-399; our total length fell from 82 to 46 between r300 and r400
while botv4's grew, and our longest at r500 was 23 against 39.

### Final build (8c7e446): the pool

Real ladder maps (`lab/ladderreal` = claudebot14's arena/ladder), 10 maps x 2 colours x 1
repeat, one tournament per opponent:

| opponent | W-L | our units at r100 | our pearls / game |
|---|---|---|---|
| bots/ourbot/botv4 | 11-9 | 18.0 | 582 |
| bots/ourbot/botv3 | 15-5 | 18.9 | 661 |
| bots/gptbot | 18-2 | 26.6 | 812 |
| bots/claudebots/claudeswarm3 | 12-8 | 26.2 | 760 |
| bots/claudebots/claudebot13 | 16-4 | 25.2 | 860 |
| claudehive1 (claudebot14, the ladder-meta clone) | 19-1 | 19.9 | 662 |
| all | **91-29 (76%)** | | |

**Against the ladder teams ("B", docs/ladder-analysis-2026-09-29.md).** Schooltime, our 12
pool games: units at r100 38.7 (6-64), 64 at the peak in every game; pearls 117 by r100 and
1,452 per game. B on the ladder: 64 and 32 units at r100, 358 and 94 pearls by r100 (656 and
817 per game, both games cut short by our elimination); claudeswarm2 there: 3 and 9 units.
Slithery Fight, 12 games: 63.7 units at r100, 484 pearls by r100, 2,015 per game; B: 46-64
units (mean 58.5), 239-618 by r100, 1,599-2,827 per game (mean 2,238). So the economy is at
B's level on these maps (different opponents, so a rough match only).

Portals: 733-1,084 pearls eaten per game (claudeswarm2 ate 0 there on the ladder), but only
6 of 12 won: we lose it on the final longest (e.g. 22-28 vs botv4's 52-59).

### CPU (sandboxed, hidden restarts counted)

`lab/cpucheck/run.py` from the main repo, final build vs botv4 on the real slithery_fight and
schooltime, seed 1, both colours (tag sw4-cpu-final; the cpucheck does not log unit counts, but in the
plain pool games of the same pairing our team peaked at 64 dragons on both maps):
4 games, 92,527 of our turns, max **57.5M** points (a fresh split child's first turn,
slithery_fight r369), warm max 39.5M, 0 turns over 80M, 0 over 100M, **0 hidden restarts**:
pass. (botv4 in the same games: max 84.9M, 10 turns over 80M.)

### Known weaknesses

- The final longest: most losses to botv4 are at round 500 on length (Portals, Devil,
  Slithery Fight: our longest ~20-30 against 40-60). The grower from 150 helped (12-8) but
  the merge still converts little of a 64-dragon economy into one dragon.
- Devil vs botv4: 0-2 (one elimination at r379); the orchestrator's second analysis has
  Devil as our worst ladder map (0-21).
- Self-kills stay high (split parents boxed in pockets, 2-3-long dragons crowding teammates);
  the three rules built against them all lost locally and are off.
- 20-game lines move by +-4; several decisions rest on one or two such runs.
- Not handled: friendly head-ons through portal exits (docs/ladder-analysis-2, item 4).

---

# claudeswarm3

The next version of claudeswarm2 (copied verbatim from bots/claudebots/claudeswarm2 at main
be53c7a; claudeswarm2 stays frozen). The changes are listed under "claudeswarm3" below;
everything after it is claudeswarm2's own VERSION.md, kept as the starting point.

## claudeswarm2 in brief

claudeswarm1 (claudebot10's survival machinery + a swarm rush to ~area/12 dragons, spread,
sonar gossip, sprint-trade hunting, and a merge into one champion for the round-500 tiebreak)
plus: a champion sprint guard and bodyguards, an adaptive merge start (250-400), feeding rules
(reserve radius 8, feed in front, colour balance), anti-coil for big champions, champion
unification with a 2-length margin, and a food-poor split rule. On the 97-map bench
claudeswarm1 went 181-13 vs gptbot and 185-9 vs botv3; claudeswarm2 is within noise of it vs
both (official maps: vs botv3 ~75%, vs gptbot ~88-93%) and 32-24 head to head. Its remaining
losses: trauma and stronghold vs botv3 (the race for the every-round pearl tiles), g06_max_open
vs botv3 (a single giant), tiny/small maps vs gptbot by elimination.

## claudeswarm3

### Design

Everything new is behind Config keys that are off in `Config()` and on through the swarm
profile (`swarm_` twins), except where noted.

1. **Hot tiles** (cb/world.py `note_countdowns`, `mark_hot`; 03cd76b). The map's spawn gaps
   are hidden, but every tile in view shows its countdown, and a 1-1 tile always shows 1 on
   our turn (the countdown ticks and redraws before anyone moves). A tile that shows <= 1 on
   two different rounds and never more than 3 is hot (a 1-200 tile does that about once in
   20,000 watches; one countdown above 3 rules it out for good). Always on (world model).
2. **Farming** (cb/farm.py, `farm_enabled`; 04f6478, 569e14b). A step that fails the trap
   check only because it leads into a static dead end (closed within `farm_max_pocket` 20
   tiles, never-seen tiles counted but not expanded, no other dragon's part seen in it for 3
   rounds) holding >= 2 hot tiles or >= 4 pearls is taken ("farm"); the dragon keeps farming
   for 8 rounds after each such step, and when every step is fatal (or every open step is a
   pocket smaller than us that does not reach our tail) it splits off all but 2
   ("farm-split": the 2-long parent dies at the dead end, the child - the bulk, head on the
   old tail - walks out facing away; this is the "sacrifice front" botv3 uses; claudeswarm2
   had no such path: its emergency split kept the front bulk or halved). A pearl target
   whose path fails the after-path check may still be walked to when it lies in such a
   pocket ("farm-target", `farm.pocket_target`), and with nothing better to eat a dragon
   walks to the nearest hot tile the BFS reaches ("farm-approach"). Eligible: not a feeder,
   not the merge's champion (its exit split would hand its body to a new id; d38aa69), 2
   free unit slots, not on a small map (7076780). A farmer makes no voluntary split.
3. **Farm claims over sonar** (comms `T_HOT`, the fourth word type; 04f6478). Word:
   hot tile x, y; claimant id (16383 = nobody) and length; round; F_INSIDE. One hot word a
   turn replaces the second champion slot (our own fresh claim first, else the known hot
   tiles in turn); a heard word marks the tile hot in the world (a split child learns the
   corridors this way). A claim inside a corridor keeps teammates out of hot tiles within 8
   for 15 rounds; a walking claim of a longer dragon for 10 rounds.
4. **Portal frontier** (`portal_explore_value` 0.35; a504a22). Tiles next to a portal
   whose other end was never seen are explore targets even in rooms that never spawn, and a
   dragon allowed a blind portal (<= 8 long, team >= 4, no enemy head in view, before the
   merge) steps through at once when it stands there idle. claudeswarm2 as team B never
   left its home room on stronghold and trauma (0 head-rounds in x 11..36 in 500 rounds);
   now ~1,500-6,000.
5. **Lean maps** (`farm_lean_units`, `farm_lean_fraction` 0.22, `farm_fresh_rounds`;
   773e63e, 9025d72): at most 22% of the tiles seen spawn -> no voluntary split from 6
   dragons (flag F_LEAN on T_HOT / T_CHAMP words). **Off** (d5aebd2): vs claudeswarm2 30-26
   with it, 39-17 without (56 games each); vs botv3 on the five lean maps 11-9 vs 10-10.
6. `champion_keep_length` (the claim holder at least that long makes no voluntary split):
   off; 8 and 12 were 10-10 and 11-9 vs botv3 on the lean maps (full: 9-11). (Its code went
   in with d38aa69/7076780.)

### Results (plain runs, local engine, 5 jobs; the machine was shared)

**Final build** (7076780), 14 official maps x 2 colours x 2 repeats:

| opponent | claudeswarm3 | claudeswarm2 (its VERSION.md) |
|---|---|---|
| botv3 | 44-12 (79%) | 42-14 (75%) |
| gptbot | 51-5 (91%) | 49-1-6 (88%) |
| claudeswarm2 | 33-23 (59%) | - |

Per map vs botv3: stronghold 0/4, trauma 0/4, autarky 2/4, dilemma 3/4, schooltime 3/4,
every other map 4/4. Vs gptbot: default_small 2/4, Colosseum, autarky, queen 3/4, the rest
4/4. Vs claudeswarm2: devil and queen 1/4, dilemma and help 4/4, the rest 2-3/4.

Bench (g06_max_open, s1_g06_max_open, g02_tiny_maze, g03_small_portals, g01_tiny_open x 2
colours x 2): vs botv3 17-3 (g06 2/4, s1_g06 3/4), vs gptbot 15-5 (g02 1/4), vs
claudeswarm2 9-11. No crash in any run (`errors=0`).

**Measured changes** (A/B on the same day):
- Farming, all 14 maps x 2 x 2 vs claudeswarm2: with 30-26, without 22-34. Vs gptbot on
  devil, queen, schooltime x 2 x 3: with 18-0, without 13-5.
- Portal frontier vs claudeswarm2 (56 games): with 30-26, without 26-30.
- No farming on small maps, vs gptbot on g01, g02, g03, g22, Colosseum x 2 x 3: 27-3
  (farming there: 20-10; the 2-long exit parents cost units that decide eliminations).
- Champion does not farm, vs botv3 on stronghold, trauma, autarky: 7/18 (before: 10/32 over
  three runs).

**Every-round tiles (A).** The swarm now eats the corridors: stronghold/trauma vs botv3,
hot-tile pearls eaten per game went from 0 (claudeswarm2 ate none in 4 games) to 20-90, and
all pearls eaten from ~100-400 to 250-500 (trauma: 9-45 -> 240-480; botv3 eats 35-170). But
trauma and stronghold are still lost on length (final 0/4 each; 1-2/4 in some earlier
runs): the swarm spreads that food over 10-20 dragons, loses about half of it in
collisions, farm-exit parents and feeding, and in these kelp mazes sonar hardly travels,
so there is no shared champion and the merge fails (trauma: 43 feeders gave 123 segments,
the longest grew 16 -> 17). botv3 keeps one 35-135 dragon. Fewer dragons (the lean rule)
and a non-splitting champion did not change that locally.

**Big open maps (B).** g06_max_open vs botv3 went 7-1 on the day's first run and 5-3 in
the final bench (claudeswarm1's bench: 4 of 9): the swarm's total is 1,500-2,200 there and
its merged champion 150-220; nothing g06-specific was built.

**Small maps (C).** The g02_tiny_maze losses to gptbot were head-on trades and 2-3-long
dragons dying in walls; the wall deaths were farm-exit parents, hence no farming on small
maps. g02 stays noisy (5/6 then 1/4).

### CPU

Sandboxed timeout check from the main repo (lab/cpucheck, hidden restarts counted engine-
side), final build copied to lab/sw3_final, vs botv3 on help, big_empty, stronghold and
g06_max_open, seed 1, both colours (tag sw3-cpu): 8 games, 139,537 of our turns, max 59.9M
(a fresh child's first turn), warm max 45.2M, 0 turns over 80M, 0 over 100M, 0 hidden
restarts: **pass** (claudeswarm2: 56.6M / 42.0M). botv3 had 42 hidden restarts. The new
per-turn work is small: one countdown pass over the window, at most a few 20-tile pocket
searches (only for steps or targets that failed a trap check), a hot-tile scan of the BFS
result, and one sonar word.

### Next steps

- A maze merge: a champion that the team can find without sonar (e.g. feed the longest
  teammate in view, and only one that is not itself feeding), or no merge in mazes.
- Keep a farmer lineage whole: the exit split's child is a new process that does not know
  it was farming; a handoff word (the parent's backward ray leaves from its tail, which
  hits the child only in a straight corridor) or a length rule.

---

# claudeswarm2

The next version of claudeswarm1 (copied verbatim from bots/claudebots/claudeswarm1 at main
d449bfb; claudeswarm1 stays frozen). The changes are listed under "claudeswarm2" below;
everything after it is claudeswarm1's own VERSION.md, kept as the starting point.

## claudeswarm2

### How the swarm plays

**Growth and attack.** As in claudeswarm1: every dragon splits as soon as it can (a rush to
~ceil(area / 12) dragons, capped by the unit limit and a 12-unit reserve), the dragons spread
out by id-based sectors, and they gossip over sonar (the champion claim, big-enemy sightings,
champion deaths). A dragon short enough to sprint-trade walks towards the longest fresh enemy
sighting and trades heads when it can reach it in one MOVE. New: dragons of 20+ and the
champion keep out of sprint reach of shorter enemy heads (claudebot12's cb/threat.py), and
once a champion exists every other dragon that sees it trades any shorter enemy head that
could sprint onto it ("bodyguards").

**Merge into one.** The champion is the longest claim in the gossip (a rival must be more than
2 longer to take over, so two champions that hear of each other settle and the shorter becomes
a feeder). The merge no longer starts at a fixed 400: each dragon computes
`start = 497 - (units x own length / 2 / 0.5 + 20)`, clamped to [250, 400], i.e. early enough
for a champion eating half a pearl a turn to eat what the team would drop; it stays at 400 while
the champion's claim carries the new threat flag (the champion saw a shorter enemy head in the
last 15 rounds) or while the champion is already at least 20 long and 1.5x every enemy seen in
the last 150 rounds. From its start the champion stops splitting and trading; every feeder
leaves at `start` plus its id's share of the rounds up to 400 (departures spread out), walks to
3 tiles in front of the champion's head, and dies into its own neck when the champion's head is
in view within 4 tiles, in front of or level with it, and there are fewer than 4 pearls around
the champion (else it waits alive). A dead dragon's pearls all lie on one checkerboard colour
and the champion alternates colours each step, so a feeder whose colour is already the
majority near the champion waits a step first. Feeders never eat (or step on) pearls within 8
of the champion's head, and no dragon but the champion steps within 2 of its head.

### Changes (each behind Config keys, turned on by the swarm profile; one commit each)

1. **Champion guard** (f6e7617). cb/threat.py copied from claudebot12 (f112e7d): a SAFE first
   step that a shorter enemy could reach by a sprint (BFS over visible free tiles, reach
   E - 1 + 1, + 2 when the enemy is not wholly in view, max 8) becomes RISKY; no voluntary split
   while our head is in such reach; decoy split (keep 2, the bulk leaves as the child) when every
   survivable step is threatened. As in claudebot12 for dragons >= 20; for the merge's champion
   at any length (`champion_threat`) with the decoy from 6 (`champion_split_min_length`). It
   replaces claudeswarm1's Manhattan guard (`swarm_champion_guard_cap` 0).
   **Bodyguards** (`guard_enabled`, `guard_margin` 1): swarm.guard_targets + hunt.guard_trade
   (sprint_trade's search with no length, crowd or team-size gate).
2. **Adaptive merge start** (f9d1d22, 1ae9c20): swarm.merge_start_for, leave_round; sonar
   T_CHAMP bit 12 = F_THREAT (comms.Gossip.note_threat / champion_threatened; claudeswarm1's
   words had 0 there); Gossip.longest_enemy. Keys `merge_adaptive`, `merge_start_earliest` 250,
   `merge_eat_rate` 0.5, `merge_travel_rounds` 20, `merge_threat_hold` 15, `merge_spread` 1.0,
   `merge_lead_ratio` 1.5, `merge_lead_min` 20, `comms_enemy_best_stale` 150.
3. **Feeding** (1d41ac5, 98defa1): `merge_reserve_radius` 8 (was 5) and `merge_reserve_steps`
   (no first step onto those pearls either), `merge_feed_front` (swarm.behind),
   `merge_feed_colour` (swarm.colour_ok), `merge_space` 2 and `merge_front` 3 (Plan.space).
4. **Anti-coil** (eb773fe): the champion's trap check uses claudebot10's big-dragon limits from
   length 40 (`champion_big_length`: margin + 25% of its length, flood cap up to 2x its
   length); a feeder in the block radius does not die into a pile of 8+ pearls
   (`merge_carpet_pile`). The space rule (3.) came from the same analysis: on help a 240-long
   champion was boxed in by waiting teammates and split off 2 segments a turn for 30 turns.
5. **Champion unification** (85ff511): `comms_champ_margin` 2 (comms.offer_champ).
6. **Food-poor maps** (3920f7f, 9c499e1): swarm.scarce: a team that has had at most 12
   dragons for 50 rounds, on a map where at most 30% of the tiles seen (100+) can spawn
   pearls, makes no voluntary split of a dragon shorter than 10 (`scarce_*`). The spawn test
   was added after the first version (units test only) fed itself on default (every tile
   spawns, slowly): no splits kept the team at 8-9 dragons and gptbot won 3 of 4 there.

Not built: feeders laying their bodies along the champion's heading (a line of pearls). With a
7x7 window the choreography did not look reliable enough to attempt in the time available; the
colour rule and the "in front" rule are the cheap part of the same idea.

### Results

All plain runs (no --sandbox), 4 jobs, local engine; the machine was shared (load 10-30), and
local bots use wall-clock budgets, so treat everything as a rough guide. 14 official maps x 2
colours x 2 repeats = 56 games per line; claudeswarm1 was re-run the same day as the reference.

| build | vs botv3 | vs gptbot | vs claudeswarm1 |
|---|---|---|---|
| claudeswarm1 (reference, same day) | 45-11 (80%) | 51-5 (91%) | - |
| **claudeswarm2 final** (9c499e1) | 42-14 (75%) | 49-1-6 (88%) | 32-24 (57%) |
| same, food-poor rule off (93da5c8) | 38-18 (68%) | 50-6 (89%) | 26-30 (46%) |
| same, food-poor rule by team size only (1ae9c20) | 46-10 (82%) | 47-9 (84%) | 29-27 (52%) |

Per map, final build (wins of 4; claudeswarm1's same-day reference in brackets where they
differ): vs botv3 schooltime 2 (4), autarky 1 (1), dilemma 3 (3), stronghold 0 (1), trauma 0
(0), every other map 4. Vs gptbot default_small 3 (4), devil 3 (4), dilemma 2 (4), trauma 1.5
(3), Colosseum 4 (3), default 4 (3), queen_of_spades 4 (2), every other map 4. Vs claudeswarm1:
help 4, default, devil and schooltime 3, dilemma 1, the rest 2.

Bench maps (arena/bench g06_max_open, g07_max_maze, help, big_empty; 2 colours): vs botv3 6-2
(lost g06 and help as B), vs gptbot 8-0, vs claudeswarm1 9-7 (2 repeats). claudeswarm1's own
bench runs were 6-2 and 8-0.

No crash (`LOG ERROR`) in any run.

**What the numbers say.** Against botv3 and gptbot claudeswarm2 is within noise of
claudeswarm1: a 56-game line moves by about +-5 between runs of the same code (the three
claudeswarm2 builds span 38-46 wins vs botv3), and single maps swing between 0/4 and 4/4 from
one run to the next (vs claudeswarm1: big_empty 4/4 then 2/4, dilemma 0/4 then 3/4 then 1/4).
Against claudeswarm1 itself the three builds went 29-27, 26-30 and 32-24 (87-81 in all): at
best a small edge. The maps we lose did not change: trauma 0/4 and stronghold 0-1/4 vs botv3,
autarky 1-2/4. I cannot claim a measured improvement in win rate; the changes are kept
because each fixes a failure seen in replays (below) and none showed a loss beyond noise, except
the food-poor rule's first version, which was fixed.

**Merge statistics** (final build vs botv3, the 22 games that reached round 400, help left out
because its 1000+ pearl carpets swamp every count; claudeswarm1's same-day reference in
brackets, 20 games): our longest 16.5 at round 399 -> 39.5 at the end (13.3 -> 37.8);
feeders 22.2 per game dropping 85.4 pearls (23.9, 84.0); the final champion ate 17.4 of them
(15.4) and other dragons of ours 60.2 (57.5); our final longest beat the enemy's in 8 of 22
(9 of 20). Vs gptbot (31 games): 17.2 -> 39.0 (17.3 -> 35.3); the final champion ate 9.5 of
74.5 feeder pearls (7.9 of 75.8), other dragons of ours 48.3 (56.5). The development runs
suggested the feeding rules cut the share of feeder pearls eaten by other feeders from ~80% to
54-60% (merge maps vs botv3), but the same-day final runs show little difference (70% vs 68%
vs botv3, 65% vs 75% vs gptbot). The champion still eats only about one pearl every 5 turns,
and on the maps we lose (stronghold, autarky, trauma) the whole team is only ~100 long at round
399 while botv3's longest reaches 60-120: there is not enough length to merge, however it is
fed.

Replay findings behind the changes (claudeswarm1 vs botv3 and gptbot, 1 repeat):
- the longest dragon at round 399 was 3-5 long on autarky, dilemma, queen, stronghold and
  trauma (the rush keeps everyone at 2-4 until the merge), so a merge from 400 had to build a
  champion from nothing at <= 1 pearl a turn (-> the adaptive start);
- other feeders ate ~80% of the feeders' pearls and dropped half of them again (-> reserve 8
  and no stepping on it);
- on help a 240-long champion was boxed in by teammates for 30 turns, 2 segments a turn
  (-> merge_space, the carpet rule, the big-dragon trap check);
- the merge from 250 lost big_empty 0-2 to claudeswarm1 in a mirror where our team was already
  winning on length (-> the lead rule: no early merge when the champion is well ahead).

Development runs (merge maps = autarky, dilemma, help, queen_of_spades, schooltime, stronghold,
trauma, trophy; vs botv3; 2 colours x 2): claudeswarm1 17-15; + guard 15-17; + adaptive start,
feeding rules and anti-coil 19-13. Guard alone vs claudeswarm1 on all 14 maps: 13-15.
Food-poor rule (units test) on trauma, dilemma, stronghold, autarky, queen x 2 colours x 3 vs
botv3: 11-19 on, 7-23 off.

### CPU

Sandboxed timeout check (the main repo's lab/cpucheck, which counts hidden restarts
engine-side), final build (9c499e1, copied to lab/sw2_final) vs botv3 on help, big_empty,
g06_max_open and g07_max_maze, seed 1, both colours (tag sw2-cpu-final): 8 games, 106,750 of
our turns, max 56.6M (a fresh child's first turn, imports included), warm max 42.0M, 0 turns
over 80M, 0 over 100M, 0 hidden restarts: **pass**. The same check on 1ae9c20 (tag sw2-cpu):
157,933 turns, max 56.9M, warm max 42.6M, 0 / 0 / 0. (botv3 had 21 hidden restarts in the
first run.) The new per-turn work is small and bounded: the champion's threat BFS (<= 200
tiles), a bodyguard's sprint search (<= 300 steps, only with a guard target in view), two
window passes (pile and colour) for a feeder near the champion, and two C-level list counts
for the food-poor test.

### Known weaknesses and next steps

- The merge cannot win maps where the whole swarm is shorter than the enemy's longest (trauma,
  stronghold, autarky vs botv3: team total ~100 at round 399). There the swarm loses the food
  race, not the merge: botv3 farms the few pearl tiles (gap-1 "fountains" in kelp rooms) with
  one long dragon, and our 2-4-long dragons cannot hold them. The food-poor rule (fewer,
  longer dragons) is a first step; trauma stayed 0/4 in every run.
- The champion's intake is ~0.2 pearls a turn in practice (the rules allow 0.5-1). The pearl
  line along its heading is the next thing to try.
- The adaptive start estimates the team's length from the deciding dragon's own length (no
  dragon sees the others'); a gossiped team-length word would make it consistent.
- The mirror against claudeswarm1 is a coin flip with large swings; a sprint-trading swarm is
  the champion's worst opponent and the guard only sees the 7x7 window.
- Local win rates are noisy (+-5 per 56 games) and the ladder differs; botv3 is strong there.

---

# claudeswarm1 (the starting point)

A swarm bot built on claudebot10 (frozen at 7598efa; copied verbatim in bab6cf3). claudebot10's
whole survival machinery (exact movement legality, trap checks, emergency and trapped splits,
sprint head-on trades, the small-map profile) is kept for every dragon; on top of it the team
commits to swarm play: split into as many short dragons as the map holds, spread out, gang up on
big enemy dragons, talk over sonar, and at the end merge the whole swarm into one champion for
the round-500 longest-dragon tiebreak.

## Design

`Config()` is still claudebot10's bot (the old tests pin it). `main.py` applies
`apply_map_profile` (claudebot10's small-map profile) and then `apply_swarm_profile`, which sets
every field in `Config._SWARM_KEYS` to its `swarm_` twin (the small-map profile's values win for
the keys both set) and turns on the rush below.

- **Swarm growth** (config.apply_swarm_profile, split_cooldown_now): on every map, voluntary
  splits every round (fresh children too) while round <= 300 and the team has fewer than
  ceil(area / 12) dragons, capped at the unit limit; split_max_units becomes that cap. The unit
  reserve stays claudebot10's 12 (dragons shorter than 48 stop splitting at 52; with 6 / 16 a
  226-long dragon died of a self-hit on help at 63-64 units).
- **Exploration spread** (cb/swarm.py spread_tables, targets.score_targets `spread`): a pearl a
  teammate head in view is strictly closer to is worth x0.5; an explore target within 3 of a
  teammate head x0.5; an explore target on the dragon's preferred side (id mod 4, rotating every
  60 rounds, so split siblings head different ways) x1.5. Explore value 0.35 (claudebot10 0.25),
  stale after 10 rounds (12).
- **Idle blind portals** (strategy, Brain._blind_idle_ok): after 3 turns in a row without a
  pearl target, a dragon <= 8 long of a team of >= 4 with no enemy head in view steps through a
  portal whose far side is out of view, or whose other end it has never seen (claudebot10 never
  does while another step is open). Before the merge only.
- **Sonar gossip** (cb/comms.py; protocol 3, cb/protocol.py reads the ECHOES line). One u64
  word: `type:2 | id:14 | length:12 | x:6 | y:6 | round:9 | facing:2 | spare:13`. Types:
  T_CHAMP (a champion claim), T_ENEMY (a big enemy sighting), T_DEAD (our champion seen dead).
  No tag or checksum (the enemy is assumed not to read or forge our rays); decode only drops
  words off the map, from the future, or shorter than 2. Every turn each dragon merges its inbox,
  claims the champion's place for itself when it is longer than the best claim it knows (ties:
  lower id; a newer record of the same id wins), offers teammates whose whole body is in view,
  records enemy dragons of >= 6 visible segments, and sends on its four rays: the champion claim
  twice, the two longest fresh enemy sightings (or the claim again), a fresh death notice in
  place of the second claim; the slots rotate by (id + round). Claims expire after
  comms_champ_stale rounds, sightings after 12. CPU: a few dozen bytecodes per word.
- **Coordinated attack**: sprint trades with looser gates (min gain 1, no enemy-head crowd limit,
  min 2 units; claudebot10: 2 / 3 heads / 3 units). Hunting (swarm.hunt_goal): a dragon short
  enough to sprint-trade (<= 16) in a team of >= 6 walks towards the longest fresh (<= 6 rounds)
  enemy sighting of >= max(10, own + 1) within 16 tiles; every dragon that heard of it
  converges and the first that can reach its head in one MOVE trades. Goals are walked with
  swarm.goal_target (the BFS tile closest to the goal) plus the usual end-of-path trap check; a
  visible pearl <= 2 steps away is eaten first.
- **Merge** (swarm.plan_turn; roles NORMAL / CHAMPION / FEEDER). The champion is the gossip's
  best claim. From merge_champion_round it plays safe (no trades, no voluntary split). From
  merge_start (400) every other dragon is a feeder: it walks to 2 tiles in front of the
  champion's head (seen, else gossiped) and, once the champion's head is in its window within 4
  tiles, moves into its own neck (swarm.feed_direction): a certain self-hit that turns its body
  into ceil(L/2) pearls, the first on its head tile, which is in the champion's window; the
  champion's ordinary pearl targeting eats them. Far feeders leave early (round + 1.5 x
  distance >= 400, not before 330). No feeding if round + distance + 2 > 499 or the team has <= 2
  dragons (the champion alone could be eliminated). During the merge a short feeder hunts an
  enemy sighting >= 0.75 x the champion's length instead. A champion seen dead (its fresh
  position in view, no segment of it there) is dropped and a T_DEAD notice spreads, so the next
  longest takes over.

  The champion also keeps its head out of every visible enemy head's sprint reach (visible
  length - 1, >= 5 when the enemy is not wholly in view, <= 8) when it has another survivable
  step, and feeding stops at 4 dragons (vs claudebot10 on devil a 4-long dragon sprint-traded a
  36-long champion at round 491 with our team down to 2).
- **Feeding rate** (merge_feed_pile, merge_reserve_radius): the champion eats at most one pearl a
  turn, so a feeder in range waits alive ("feed-wait") while it sees 4+ pearls within 4 of the
  champion's head, and no feeder targets pearls within 5 of it (targets.score_targets `forbid`).
  In the first runs 40 feeders dumped ~220 pearls a game for a ~31 gain (help: ~1000 pearls).

## Results

All runs plain (no --sandbox), local engine; the ladder differs, so these are a rough guide.
Opponents: botv3 (bots/ourbot/botv3), gptbot, claudebot10. "vs X a-b" is wins-losses.

**Final build** (feed gating, champion guard, reserve 12/48, blind portals from 4 units;
merge at 400; 9ad9b25, i.e. HEAD without merge_block_radius, which was adopted afterwards on
the A/B below), 14 official
maps x 2 colours x 2 repeats (`final-*`):

| opponent | W-L | win rate | claudebot10 (7598efa) in its own final run |
|---|---|---|---|
| botv3 | 42-14 | 75% | 37-19 (66%) |
| gptbot | 52-4 | 93% | 41-15 (73%) |
| claudebot10 | 38-18 | 68% | - |

Per map, losses: vs botv3 trauma 0/4, autarky 1/4, dilemma 1/4, stronghold 1/4, help 3/4;
vs gptbot trauma 1/4, devil 3/4; vs claudebot10 dilemma 0/4, Colosseum 1/4, default_small 1/4,
default 2/4, devil 2/4.

HEAD (0cf1f72, with merge_block_radius 2), 14 official maps x 2 colours x 1 repeat (`head-*`):
vs botv3 20-8, vs gptbot 27-1, vs claudebot10 18-10. No crashes (`LOG ERROR`) or stderr in any
run.

Bench maps (arena/bench g06_max_open, g07_max_maze, help, big_empty; 2 colours): vs botv3 6-2,
vs gptbot 8-0, vs claudebot10 6-2.

**Merge statistics** (final official runs, the 103 games that reached round 400): our longest
dragon went from 28.0 (mean, round 399) to 43.6 at the end and grew in 91 games; 28.5 feeders
died per game dropping 125 pearls (the champion eats at most one a turn, so ~12% of them reach
it; the rest feed later feeders, the enemy or nobody). Our longest at round 399 already beat
the enemy's final longest in 29 of the 103 games; after the merge it did in 73, and we won 73.
Typical cases: stronghold vs botv3 4 -> 52, autarky 4 -> 44, big_empty 61 -> 78; on help
(abundant pearls) the merge can hurt: a 240-long champion coiled in the pearl carpet and paid
116 segments in 2-segment emergency waits (see merge_max_champion below).

**Tuning runs** (big = the 11 non-small official maps):
- Baseline at 8bc5bfc-era code (merge 400, no gating), official x 2 colours: vs botv3 20-8,
  gptbot 26-2, claudebot10 17-11.
- merge_champion_round 250 + comms_champ_stale 40 (vB): 19-9 / 23-5 / 14-14; + merge 330 (vC):
  24-4 / 25-3 / 13-15; with the guard (vD): 23-5 / 23-5 / 14-14; merge 300 (vE): 21-7 / 24-4 /
  14-14. Big maps x 3 repeats: merge 400 (vP) vs claudebot10 45-21, vs botv3 43-23; merge 330
  + champion round 250 (vQ): 31-35 and 45-21. Kept 400 (an early merge leaves a lone champion
  that claudebot10's swarm trades off).
- Ablations, big maps x 2 repeats (vs claudebot10 / vs botv3): no hunting 27-17 / 28-16, no
  spread 30-14 / 30-14, no merge 27-17 / 28-16 (full: ~68% / ~65%). All within noise; kept.
- Refinements, 8 length-heavy maps (help, big_empty, stronghold, autarky, schooltime, default,
  devil, dilemma) x 2 colours x 3 repeats, vs botv3 / vs claudebot10: before 33-15 / 29-19;
  merge_block_radius 2 33-15 / 35-13 (adopted: a waiting feeder next to the champion's head
  only boxes it in); + merge_max_champion 100 34-14 / 24-24 (not adopted, stays 0).
- Small maps (arena, Colosseum, default_small x 4 repeats) with the swarm on or off there
  (swarm_small_maps): identical results, 13-11 vs claudebot10, 22-2 vs gptbot. Kept on.

## CPU

No sandboxed run was made for this version (the task asked for plain runs only). The swarm
adds, per turn: decoding a handful of sonar words, one champion offer and an enemy record per
dragon in view, 4 words encoded and ~120 bytes of SONAR lines (~0.5M points), spread tables
(<= 6 heads x 25 offsets and one w- or h-long list, ~1.5M), and for a dragon with a goal one
pass over the BFS order with two table lookups per tile (~5M, replacing most of the target
scoring). Everything runs after claudebot10's budgeted phases or is bounded by them. A
sandboxed check on help / big_empty / g06 / g07 (hidden restarts counted) is still owed before
this goes to the ladder.

## Known weaknesses

- trauma (0/4 vs botv3) and dilemma (0/4 vs claudebot10): food-poor maps where the team's whole
  length is ~20-40, so even a perfect merge (at most ~0.5-1 pearl a turn for the champion)
  cannot catch a single grower of 30-40.
- The merge costs ~50-88% of the dropped pearls (one pearl a turn is the champion's limit);
  on pearl-rich maps (help) the carpet can coil a giant champion into 2-segment emergency waits.
- A lone champion is a target for sprint-trading swarms (claudebot10): the guard only looks
  one step ahead and at visible heads.
- Election is by length only; two sub-swarms that cannot hear each other grow two champions.
- Local win rates are noisy (28-game runs moved by +-5) and the ladder differs.
