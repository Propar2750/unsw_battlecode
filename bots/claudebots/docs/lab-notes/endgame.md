# lab/endgame

Based on claudebot8 (frozen). Version string `lab-endgame`. Topic: the round-500 tiebreak (longest living
dragon). Cut short by the orchestrator's deadline: measurements on 37 of 97 maps, bench partial.

## Measurements (claudebot8 as A vs claudebot7, 37 bench maps, instrumented copy logging every dragon turn)

Scratch tools (session scratchpad `endgame/`: `rlog.py` unswbc wrapper logging team/dragon/round/length/
action/reason per turn, `drive.py`, `ana.py`, `champ.py`, `deaths.py`; not in the repo).

- Team longest: peak 40.3 on average, max over rounds >= 400 31.6, final 27.3. Most of the peak is lost
  before round 400; rounds 400-500 cost ~4.3 more.
- Drops of the team longest, attributed to what its holder did (length lost, events), rounds >= 400:
  emergency split 477 (141), death on an all-blocked turn 213 (21), target 11 (5), all-trapped 5 (1).
  Over the whole game: emergency split 2680 (721), all-blocked death 840 (88), voluntary split 224 (174),
  all-trapped death 115 (23). Emergency splits cost ~3.5 per event (mostly keep_front / 2-segment waits);
  all-blocked deaths ~10 per event. No voluntary split touches the longest after round 400 (stop round).
- **The key finding**: deaths of a near-longest dragon (>= 10 long, within 3 of the team longest):
  211 all-blocked, 56 all-trapped, 39 target, 18 emergency-split. **210 of the 211 all-blocked deaths
  happened with the team at the 64-dragon unit limit** (58 of 58 from round 400), where no split is legal
  and the emergency split cannot save it. Examples: g06_max_open a 117-long and an 88-long champion,
  g07_max_maze 83 and 74, all dead with 65 dragons. emergency_split_max_units=64 lets every short
  dragon emergency-split, so the team sits at the limit on the crowded / big maps.
- Head-on and trade deaths of the longest are rare in this pairing (death:trade 2 events).

## Change (cb/split.py emergency_allowed, cb/config.py)

| switch | lab default | off | meaning |
|---|---|---|---|
| `emergency_reserve_units` | 8 | 0 (claudebot8) | a dragon shorter than `emergency_split_long_length` (10) may emergency-split only while the team has fewer than unit_limit - 8 dragons; the last slots stay free for long dragons |

Tests: `tests/test_endgame2_reserve.py` (4 tests; skipped without the switch). Full suite on lab/endgame:
509 passed, 11 skipped.

## Results

Bench vs claudebot8 (`--tag endgame-reserve8`), stopped at the deadline after **22 of 194 games: 10-12**.
These were the small/early maps (arena, default_small, g01-g06, Colosseum, default, big_empty). On 10 of
the 11 the same colour won both games; only big_empty went 2-0 to claudebot8. The reserve rarely matters
there, because the team seldom reaches 56+ dragons. **No signal yet.** The maps where it should matter
(g06-g15 and their seeds, where the team sits at 64) were not reached. No results file was written
(the run was killed).

## Not tried (next steps)

- Reserve size sweep (4 / 8 / 16), and a reserve only from round ~300.
- Late long dragons avoiding RISKY steps / contested areas; short dragons trading more late;
  sonar broadcast of the team longest: the measurements do not point at them (few head-on deaths
  of the longest in this pairing), so they were left out.
