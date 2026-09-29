> go ahead with improvements in claudebot series. do it all on a branch and dont merge it before my approval and this branch will obv have more branches u can take inspo from our best performing bot botv4 and nextchanges.md to implement in your own bot and also the input the claudeswarm wins locally but has no standing online . figure out why might that be and yeah just iterate on the claudebot series.

---

# Ladder analysis 2: all 330 ladder replays (2026-09-29)

This builds on `bots/claudebots/docs/ladder-analysis-2026-09-29.md` (the "first report", 20 lost games). It does not repeat that report's findings. It checks them on the full set and adds what is new.

## 0. Data, and three corrections to the brief

- **330 replays, not 326**, from 62 battle files (`replays/ladder/api/`). Battle b580037 has only 4 of its 5 replays.
- **Team A is not always us.** In 101 replays we are team B: these are the battles the opponent started (our battle-file side is `teamB`). The side with a non-empty team name is ours. I checked every game's winner against the battle files and `battles.json`: 0 mismatches.
- **There is a sixth submission, `10388`.** It played 70 games from 10:00 to 13:03. These were all the battles *opponents* started in that window, so it was the active ladder submission, even while we queued claudebot13 (11651) ourselves at 12:28. Its id is lower than claudeswarm2's (11431), so it is an older upload. It is not close in time to any one of the named versions, so I report it separately as **sub10388**. Its fingerprint: few dragons (median max 5 units), only "keep 2" trapped splits (9,637 of 9,693 splits), no sonar at all, and its stubs die by walking into kelp. That looks like an older botv-series build (botv2 or the first botv3, the "botv30" of the memory notes), but I cannot prove which.
- 60 games are unranked 10-game scrimmages that opponents started (Sarvottam x4, TeamPotato, Borgor). They are included. Excluding them changes nothing below.
- 11915 and 11926 are both botv4 and are merged as "botv4".

Method: I rebuilt the board event by event for every game (`la2/extract2.py`, 20 processes). I kept compact per-game records: units, total and longest per round, splits, sprints, pearls, deaths, and head-adjacency decisions. Teams are normalised so that U = us and O = opponent. Summaries: `results.py` (Q1), `opp.py` (Q2), `wins.py` (Q3), `maps.py` (Q4), `versions.py` (Q5), `timing.py`, `fh.py` and `tle.py` (Q6). All the scripts and their `.out` files are in `scratchpad/la2/`.

Definitions used below:
- A **trade** is a head-to-head death.
- **"Dive rate"** is how often a dragon steps into an enemy head that is adjacent at the start of its turn. It is split by whether the diver is shorter than, equal to or longer than that enemy.
- A **stub** is a 2-long dragon that dies boxed in within 3 rounds of splitting (the "keep 2" trapped split).
- The **merge start** is the first round with 3 deliberate deaths inside 25 rounds. A deliberate death is one where the dragon had a free move but died by no-action, its own body or kelp, next to a longer ally.

---

## 1. Results

### 1.1 Per version

| version | games | W-L | win % | vs >=1800 | ranked W-L | time on ladder (09-29) |
|---|---|---|---|---|---|---|
| claudeswarm2 (11431) | 49 | 4-45 | 8% | 2-28 (7%) | 4-45 | 09:29-09:38 |
| sub10388 | 70 | 29-41 | 41% | none played (all <1600) | 12-8 | 10:00-13:03 |
| claudebot13 (11651) | 60 | 4-56 | 7% | 4-56 (7%) | 4-56 | 12:28-12:30 |
| botv3 (11713) | 91 | 25-66 | 27% | 9-61 (13%) | 24-66 | 13:59-16:00 |
| botv4 (11915/11926) | 60 | 17-43 | 28% | 8-32 (20%) | 14-36 | 16:32-17:33 |
| **all** | **330** | **79-251** | 24% | 23-177 | | |

### 1.2 By opponent elo band

| band | claudeswarm2 | sub10388 | claudebot13 | botv3 | botv4 | all |
|---|---|---|---|---|---|---|
| <1600 | 2-3 | 29-41 | - | 16-5 | 9-11 | 56-60 |
| 1600-1800 | 0-14 | - | - | - | - | 0-14 |
| 1800-1900 | 2-18 | - | 4-41 | 6-39 | 6-14 | 18-112 |
| >1900 | 0-10 | - | 0-15 | 3-22 | 2-18 | 5-65 |

### 1.3 By map (W-L)

| map | claudeswarm2 | sub10388 | claudebot13 | botv3 | botv4 | all | vs >=1800 |
|---|---|---|---|---|---|---|---|
| Portals | 0-3 | 4-3 | 3-2 | 6-1 | 4-2 | **17-11** | **11-6** |
| Autarky | 0-3 | 7-2 | 1-4 | 4-4 | 1-5 | 13-18 | 2-13 |
| Trauma | 0-3 | 8-0 | 0-6 | 1-9 | 3-2 | 12-20 | 2-17 |
| Slithery Fight | 1-6 | 4-2 | 0-8 | 3-5 | 3-5 | 11-26 | 4-23 |
| Queen Of Spades | 0-5 | 2-6 | 0-8 | 1-9 | 3-4 | 6-32 | 1-22 |
| Trophy | 2-5 | 1-7 | 0-6 | 2-10 | 1-5 | 6-33 | 1-20 |
| Prisoners Dilemma | 0-3 | 2-4 | 0-6 | 3-5 | 0-3 | 5-21 | 1-15 |
| Devil | 0-8 | 1-6 | 0-6 | 4-7 | 0-6 | **5-33** | **0-21** |
| Default | 1-2 | 0-5 | 0-5 | 0-4 | 1-4 | **2-20** | 0-12 |
| Schooltime | 0-7 | 0-6 | 0-5 | 1-12 | 1-7 | **2-37** | 1-28 |

### 1.4 How games end

| version | wins by elimination | wins at r500 | losses by elimination | losses at r500 |
|---|---|---|---|---|
| claudeswarm2 | 1 | 3 | 28 | 17 |
| sub10388 | 0 | 29 | 26 | 15 |
| claudebot13 | 0 | 4 | 23 | 33 |
| botv3 | 4 | 21 | 53 | 13 |
| botv4 | 2 | 15 | 31 | 12 |
| **all** | **7** | **72** | **161** | **90** |

- **We win on the longest-dragon tiebreak (72 of 79 wins).** We lose mostly by elimination (161 of 251 losses).
- **Against >=1800 teams:** 22 of our 23 wins came at r500. 112 of the 177 losses were eliminations.
- **Seven r500 games were tied on longest dragon.** Total length then decides, and we lost 6 of those 7: M581929, M589929, M590291, M591678, M594224 (claudebot13, 30-30), M616672 (botv4 on Portals, 33-33, total 61 vs 78). The only win was M596450.
- **18 r500 losses were by 3 or less on longest.** 9 of them were against >=1800 teams, for example M616673 (35-36), M594147 (13-14), M600478 (32-34) and M579978 (33-36).

---

## 2. Strategy census of the opponents

### 2.1 Per opponent team (their numbers, medians over their games against us)

Dive rate is "stepped into our adjacent head" when the diver is shorter / equal / longer. Sonar is pings per 1000 actions (4000 = all four directions every turn).

| opponent | elo | games | us W-L | max units | units r100 | 2+2 share of splits | merge start | final longest med [range] | trades started /game | dive shorter / equal / longer | sonar |
|---|---|---|---|---|---|---|---|---|---|---|---|
| cheji bt | 2095 | 5 | 0-5 | 44 | 29 | 53% | 70 | 27 [3-53] | 21.6 | 63 / 35 / 35% | 3875 |
| dev test 1 :P | 1979 | 5 | 0-5 | 38 | 8 | 53% | 298 | 4 [3-46] | 12.2 | 88 / 64 / 13% | 2262 |
| Sabotage-d | 1979 | 10 | 1-9 | 45 | 27 | 88% | 225 | 16.5 [4-57] | 18.4 | 93 / 49 / 28% | 3899 |
| Peanut Butter | 1952 | 5 | 0-5 | 52 | 28 | 76% | 305 | 6 [4-39] | 18.8 | 59 / 32 / 10% | 2022 |
| ddabap | 1943 | 20 | 1-19 | 42 | 22 | 69% | 267 | 18.5 [3-97] | 24.3 | 69 / 49 / 36% | 3851 |
| 3.14159265 | 1942 | 10 | 1-9 | 40 | 22.5 | 52% | 301 | 10 [2-61] | 8.0 | 82 / 70 / 5% | 3801 |
| zitian | 1936 | 10 | 0-10 | 43.5 | 16 | 50% | 304 | 8 [3-64] | 11.7 | 80 / 45 / 14% | 2778 |
| SHINK AI 6500 | 1929 | 10 | 1-9 | 44.5 | 10 | 75% | 421 | 8 [0-70] | 14.6 | 47 / 55 / 3% | 1510 |
| WeHaveQuizzes | 1900 | 5 | 1-4 | 63 | 28 | 50% | 380 | 8 [3-48] | 12.0 | 100 / 13 / 17% | 676 |
| DESTINY 3 | 1898 | 10 | 0-10 | 45.5 | 25.5 | 60% | 301 | 23.5 [4-66] | 14.3 | 69 / 49 / 0% | 3826 |
| python.io | 1893 | 10 | 0-10 | 42.5 | 12.5 | 67% | 380 | 5.5 [3-50] | 20.1 | 77 / 63 / 44% | 3932 |
| Settlers of Battlecode | 1882 | 15 | **6-9** | 43 | 15 | 63% | 260 | 22 [3-68] | 13.1 | **30 / 23 / 20%** | 3053 |
| 𓎼𓃭𓅱𓂋𓇌 𓏏𓅱 𓂋𓄿 | 1882 | 5 | 1-4 | 55 | 27 | 55% | 300 | 27 [17-98] | 10.2 | 59 / 20 / 6% | 3884 |
| STAR | 1879 | 5 | 0-5 | 63 | 25 | 74% | 265 | 9 [4-36] | 26.4 | 92 / 26 / 2% | 1566 |
| C-- | 1875 | 5 | 0-5 | 32 | 24 | 66% | 405 | 29 [4-74] | 10.4 | 46 / 52 / 0% | 3905 |
| Quaker Qubits | 1873 | 10 | 1-9 | 54.5 | 12.5 | 86% | 420 | 4.5 [2-59] | 18.1 | 47 / 41 / 13% | 2375 |
| w daniel ma | 1867 | 10 | 2-8 | 50.5 | 28.5 | 79% | 85 | 29.5 [4-74] | 32.9 | 98 / 98 / 17% | 3891 |
| AGI ONE | 1852 | 5 | 1-4 | 61 | 27 | 51% | 317 | 33 [3-36] | 32.0 | 73 / 38 / 8% | 3875 |
| 中国人不准飞 | 1846 | 5 | 1-4 | 50 | 25 | 74% | 401 | 18 [5-37] | 10.4 | 67 / 29 / 18% | 1632 |
| Drago et al | 1840 | 5 | 2-3 | 58 | 22 | 79% | 370 | 3 [3-32] | 13.2 | 91 / 48 / 0% | 3860 |
| Heartbreaker | 1837 | 5 | 1-4 | 37 | 15 | 52% | none | 10 [4-19] | 10.6 | 93 / 67 / 33% | 3908 |
| BANG | 1824 | 5 | 1-4 | 37 | 23 | 90% | 353 | 4 [2-27] | 3.8 | 100 / 62 / - | 3925 |
| NUSW Battlecode | 1821 | 10 | 1-9 | 45 | 25.5 | 84% | 409 | 4.5 [3-45] | 21.0 | 57 / 40 / 0% | 3842 |
| hm | 1817 | 5 | 0-5 | 47 | 35 | 23% (keep2 main) | 134 | 8 [3-48] | 17.2 | 40 / 23 / 26% | 3851 |
| CURSEYOUBAYLE | 1817 | 10 | 0-10 | 52.5 | 19.5 | 79% | 139 | 21 [4-66] | 14.2 | 96 / 98 / 3% | 2241 |
| pizza | 1805 | 5 | 1-4 | 41 | 22 | 90% | 385 | 7 [4-25] | 7.8 | 94 / 64 / 0% | 3916 |
| uoa | 1795 | 5 | 0-5 | 53 | 24 | 73% | 380 | 34 [11-54] | 23.6 | 62 / 55 / 1% | 147 |
| food | 1785 | 4 | 0-4 | 24.5 | 16.5 | 66% | none | 4 [3-9] | 5.0 | 100 / 67 / 0% | 2099 |
| Sarvottam | 1593 | 45 | 15-30 | 33 | 20 | 74% | 281 | 7 [0-53] | 8.7 | 87 / 85 / 84% | 2454 |
| TeamPotato | 1526 | 10 | 4-6 | 18 | 9 | 32% (keep2) | 202 | 27 [7-85] | 4.2 | 39 / 38 / 32% | 709 |
| (other <1600 teams, 1-5 games each) | 1479-1522 | 57 | 35-22 | 10-55 | 5-16 | mixed | mostly none | 6-17 | 2-21 | mostly <45% | 0-3940 |

Full table: `la2/opp.out`.

### 2.2 Is every >=1800 team a B-style swarm?

**Yes, all 28 of them.** Every one has 2+2 as its most common split. The one exception is hm, whose main split is "keep 2", but it still reaches 47 units. Every one reaches a median of 24-63 units per game, and 26 of 28 show a late "die next to a longer ally" merge. The two exceptions have no clear merge: Heartbreaker (final longest 4-19) and food (4 games).

They differ in three ways that matter:
- **Dive when longer.** Most >=1800 teams dive into an adjacent head of ours in 0-17% of the cases where they are the longer dragon. A few trade even then: python.io 44%, ddabap 36%, cheji bt 35%, Heartbreaker 33%, Sabotage-d 28%. These count units, not length.
- **Merge timing.** Most start around r260-420. Four teams "merge" from r70-140: cheji bt (70), w daniel ma (85), hm (134) and CURSEYOUBAYLE (139). That is the unit-cap recycler the first report saw on Schooltime.
- **Sonar.** 26 of 28 send 1,500-3,900 pings per 1000 actions, which is 2-4 sonars every turn. They probably use them as a long-range head detector or for messages. uoa (147) and WeHaveQuizzes (676) barely use sonar. Our botv3/botv4 send 125-171.

Strong teams do adapt to the map. In some games a >=1800 team kept few dragons and grew long ones:
- M600468: SHINK AI on Autarky, max 8 units, 249 keep-2 splits, final longest 70.
- M594213: w daniel ma on Trauma, max 10 units, final longest 35.

So the "few long dragons" style appears inside the swarm teams, on pocket-heavy maps.

### 2.3 Strong teams with a different style?

**None at >=1800.** The teams whose median max units is 22 or less are all rated below 1600:

| team | elo | max units | final longest | us |
|---|---|---|---|---|
| TeamPotato | 1526 | 18 | 27 | 4-6 |
| HowaryaMate | 1501 | 13 | 10 | 4-1 |
| Submarine.exe | 1497 | 10 | 6 | 1-0 |
| low_cortisol | 1487 | 15 | 7 | 2-3 |
| Khiva | 1486 | 22 | 9 | 2-3 |
| goblin gooners | 1485 | 13 | 17 | 3-2 |

We are **16-15** against them. Our own few-dragon build (sub10388) had the same profile and sat at ~1550.

### 2.4 The one strong team we beat regularly

**Settlers of Battlecode (1882): 6-9 overall, and botv4 went 4-1** (M616650-54). Settlers is the most passive >=1800 team: it dives when shorter in only 30% of cases (the others are 47-100%). botv4 out-grew it:
- r100 units: 27 vs 8 on Portals, and 63 vs 33 on Schooltime.

---

## 3. Our wins

All 79 wins are listed in `la2/wins.out`.

### 3.1 Wins against >=1800 teams (23)

| game | ver | opponent (elo) | map | end | longest us/them | their longest r300 / r400 | our longest r300 / r400 |
|---|---|---|---|---|---|---|---|
| M600437 | botv3 | 3.14159265 (1942) | Portals | r500 | 67/35 | 6/24 | 30/45 |
| M613417 | botv4 | ddabap (1941) | Portals | r500 | 54/24 | 7/11 | 15/24 |
| M617349 | botv4 | Sabotage-d (1930) | Portals | r500 | 67/43 | 13/25 | 17/30 |
| M600470 | botv3 | SHINK AI (1929) | Prisoners Dilemma | elim r244 | 16/0 | - | - |
| M600481 | botv3 | WeHaveQuizzes (1900) | Portals | r500 | 53/8 | 4/20 | 17/37 |
| M594177 | claudebot13 | Settlers (1882) | Portals | r500 | 18/12 | 11/8 | 10/8 |
| M600488 | botv3 | 𓎼𓃭𓅱𓂋𓇌 (1882) | Portals | r500 | 45/27 | 16/27 | 34/36 |
| M601910 | botv3 | Settlers (1879) | Slithery Fight | r500 | 76/56 | 20/28 | 40/42 |
| M616650 | botv4 | Settlers (1875) | Portals | r500 | 57/23 | 10/20 | 20/32 |
| M616651 | botv4 | Settlers (1875) | Queen Of Spades | r500 | 29/27 | 10/11 | 13/16 |
| M616652 | botv4 | Settlers (1875) | Schooltime | r500 | 52/17 | 17/25 | 19/23 |
| M616654 | botv4 | Settlers (1875) | Trauma | r500 | 33/22 | 5/16 | 12/18 |
| M616666 | botv4 | Quaker Qubits (1873) | Trauma | r500 | 25/18 | 4/4 | 14/17 |
| M579977 | claudeswarm2 | w daniel ma (1867) | Trophy | r500 | 40/21 | 3/4 | 4/6 |
| M594217 | claudebot13 | w daniel ma (1863) | Autarky | r500 | 35/31 | 3/5 | 17/17 |
| M616670 | botv4 | AGI ONE (1852) | Slithery Fight | r500 | 44/33 | 19/22 | 13/15 |
| M594226 | claudebot13 | 中国人不准飞 (1846) | Portals | r500 | 25/18 | 8/4 | 8/8 |
| M601913 | botv3 | Drago et al (1840) | Slithery Fight | r500 | 35/32 | 17/20 | 19/24 |
| M601914 | botv3 | Drago et al (1840) | Autarky | r500 | 45/18 | 4/5 | 11/26 |
| M594228 | claudebot13 | Heartbreaker (1837) | Portals | r500 | 23/10 | 10/15 | 7/12 |
| M601922 | botv3 | BANG (1824) | Portals | r500 | 65/27 | 12/25 | 32/56 |
| M579998 | claudeswarm2 | NUSW (1821) | Slithery Fight | r500 | 42/20 | 6/7 | 7/9 |
| M608501 | botv3 | pizza (1805) | Portals | r500 | 61/21 | 4/12 | 32/43 |

**How we won:**
- **Portals: 10 of the 23 wins.** One of our dragons grew steadily from r200 (typically 20-30 at r300, 30-56 at r400) and was never traded. The opponent's longest was only 4-16 at r300.
- **Being ahead at r300 predicts the result.** Against >=1800, in games alive at r300: when our longest beat theirs at r300 we won **18 of 50**; otherwise we won **4 of 57**.
- **Unit parity helps less.** Against >=1800, when we had at least as many units as them at r100 we won 10 of 35. When they had more than twice ours we won 9 of 104.

**What the opponent did wrong:**
1. **Their merge failed on Portals.** On Portals, 23% of the opponents' deliberate deaths had no longer ally within 3 tiles on the plain grid. On all other maps it is 8% (195 of 854 vs 774 of 9,621). The partner is visible through a portal, but the dropped pearls land in another room. Examples:
   - M600481: the opponent's 31-long dragon killed itself into its own body at r487 with a free move and no longer ally nearby. Their longest fell 33 → 8.
   - M600437: their 10-, 8- and 7-long dragons did the same at r331-350.
   - Their final longest on Portals was 8-43 against our 45-67.
2. **They kept 2-4 long dragons until ~r400.** At r300 their longest was 3-20 in all 23 wins, so a single 30-50 dragon of ours was out of reach once they started merging late (merge start r222-421 in these games).
3. **They lost their champion to a stub.** M616652 r477: Settlers' 48-long dragon was traded by our 5-long dragon. Their longest went 47 → 17 and we won 52-17.
4. **Early elimination on a small map.** M600470 (Prisoners Dilemma): SHINK AI peaked at 5 units and we killed all of them by r244.

### 3.2 Wins against <1600 teams (56)

- 50 of the 56 came at r500, by the same one-long-dragon pattern.
- Their final longest was often only 4-17, and many of those teams never merge ("no merge" in `wins.out`).
- sub10388 got all 29 of its wins this way. It usually had 1-3 dragons at the end, for example M596449 (75 vs 6) and M590292 (70 vs 43).

---

## 4. Per map

| map | size | W-L | vs >=1800 | lost by elim / at r500 | median elim round | units r100 us/them | pearls <r100 us/them | final longest us/them (r500 games) |
|---|---|---|---|---|---|---|---|---|
| Portals | 32x16 | 17-11 | 11-6 | 4 / 7 | 207 | 5/24 | 68/145 | **46.5/19.5** |
| Autarky | 54x18 | 13-18 | 2-13 | 12 / 6 | 217 | 9/22 | 56/103 | 46/35.5 |
| Trauma | 48x24 | 12-20 | 2-17 | 9 / 11 | 330 | 5/7 | 12/24 | 21/18 |
| Slithery Fight | 63x27 | 11-26 | 4-23 | **0 / 26** | - | 32/60 | 342/517 | 38/47 |
| Queen Of Spades | 25x35 | 6-32 | 1-22 | 25 / 7 | 255 | 3.5/8 | 31/34 | 16/20 |
| Trophy | 25x25 | 6-33 | 1-20 | 31 / 2 | **131** | 4/19 | 47/90 | 29/13 |
| Prisoners Dilemma | 32x16 | 5-21 | 1-15 | 11 / 10 | **88** | 2/5 | 48/68 | 13/19 |
| Devil | 32x16 | **5-33** | **0-21** | **31 / 2** | 143 | **4/31.5** | **38/153** | 27/10 |
| Default | 32x32 | 2-20 | 0-12 | 16 / 4 | 230 | 9/13 | 22.5/44 | 16/19.5 |
| Schooltime | 60x40 | 2-37 | 1-28 | 22 / 15 | 211 | 8/27 | 28/102 | 31/44 |

**Where we lose most:** Schooltime (2-37), Devil (5-33), Trophy (6-33), Queen Of Spades (6-32) and Default (2-20).

**Devil (32x16) needs something special.** The map is a row of 1-wide vertical tubes that wrap top to bottom, with open strips at x 0-4 and x 27-31 and a middle band at y 7-9. See M614023 at r60: the opponent holds the centre band and the left side with ~20 dragons, and we have 10 on the right.
- We lost 31 of 33 losses by elimination, at a median of r143.
- The opponents reach 31.5 units by r100 while we have 4, and they eat 4x our pearls in the first 100 rounds (153 vs 38).
- Most of our Devil deaths in losses are head trades, often 10-40 per game. For example botv4 M617029 had 41 trades (28 started by the opponent), and M613164 had 37.
- In a 1-wide tube two heads that meet cannot pass each other: somebody trades. The swarm wins those exchanges on numbers.
- All 5 Devil wins came against <1600 teams that never merged (M605800, M604769, M602714, M601183, M591680). In those we kept 1-2 long dragons alive to r500.
- **What Devil needs:**
  - Grab the tubes' pearls early with more units, since pearl intake by r100 is 4x behind.
  - Never enter a tube with an enemy head in the same tube column unless we are the shorter one.
  - Keep one long dragon in the side strips (x 0-4 / 27-31) away from the tubes after ~r150. That was the winning pattern against weak teams.

**Portals (32x16) is our best map, not our worst.** The first report said swarm2 ate 0 pearls there; that is now fixed in the other versions. botv3 went 6-1 and botv4 4-2, winning with one 50-67 long dragon. There are two costs:
1. **Our dragons step through portals into allies' heads.** botv4 had 144 of these friendly head-ons on Portals in 6 games, which is 24 per game with 2 dragons lost each (section 5.3).
2. **Losses still happen when a strong swarm merges well.** M614026 (Sabotage-d): 48 vs 54. M616672 (AGI ONE): tied 33-33, lost on total length 61-78.

**Slithery Fight (63x27): we are never eliminated; we lose the race at r500.**
- 26 losses, all at r500, by a median of 16 on longest.
- botv4 eats 2,180 pearls per game against the opponents' 2,806, and botv3 1,989 against 2,667.
- The trapped-split stubs are **not** our special problem: the opponents also leave 308-368 stubs per game there, and botv4 leaves 427.
- The gap is intake plus the endgame. Their final longest was 42-89 against our 28-54 in botv4's losses (M612964 54/89, M613415 28/67, M617352 39/57).

**Other maps:**
- **Trophy (25x25) and Prisoners Dilemma (32x16)** end fast, at median r131 and r88. On Trophy each side starts with 2 dragons. In M601919 (BANG) botv3 was eliminated at r12: our 3-long and 7-long dragons were both traded by 3-long opponents (sprint NE at r10, step E at r12). On these maps the opening head-safety is the whole game.
- **Default (32x32)** has portals too. botv4's friendly head-ons there are all through portals (M617031: 21; M616668: 12).
- **Schooltime (60x40)** is the big-economy map. The opponents are at 27 units by r100 against our 8, with 102 pearls against 28. The only win (botv4 M616652) came with 63 units at r100.

---

## 5. Our versions compared

### 5.1 Economy and shape (medians per game, all opponents)

| metric | claudeswarm2 | sub10388 | claudebot13 | botv3 | botv4 |
|---|---|---|---|---|---|
| max units | 11 | 5 | 12.5 | 11 | **24** |
| units r100 (ours / theirs) | 7 / 25 | 2 / 14 | 8.5 / 20.5 | 6 / 14 | **15 / 18.5** |
| longest at r100 | 3 | **17** | 3 | 7 | 4 |
| longest at r300 | 0 | 17.5 | 3 | 0 | 11 |
| max longest in game | 8 | **30** | 13.5 | 16 | 22 |
| pearls eaten, game | 51 | 145.5 | 114 | 104 | **277** |
| pearls eaten, first 100 rounds | 20 | 36 | 27.5 | 51 | **75.5** |
| splits (2+2 / keep2) | 2040 / 202 | 56 / 9637 | 1955 / 5901 | 2401 / 7833 | **7420** / 4497 |
| trades we start /game (median) | 1 | 0 | 0.5 | 2 | 6 |
| median elimination round (our losses) | 192 | 122 | 215 | 168 | 209 |
| max CPU per turn | 54.9M | 82.5M | 52.3M | 89.3M | **100.0M (1 timeout)** |
| turns over 80M | 0 | 2 | 0 | 257 | 139 |

Against >=1800 only (median, games alive at r300):

| | claudeswarm2 | claudebot13 | botv3 | botv4 |
|---|---|---|---|---|
| W-L | 2-28 | 4-56 | 9-61 | **8-32** |
| units r100 us/them | 7/31 | 8.5/20.5 | 5/18 | **15/21.5** |
| pearls <r100 us/them | 23.5/141 | 27.5/85 | 50.5/103 | **75/108.5** |
| longest at r300 us/them | 5/11 | 7/6 | 16.5/11.5 | 13/13 |
| losses by elimination | 19 | 23 | **49** | 21 |

### 5.2 Our deaths per game by cause

| cause | claudeswarm2 | sub10388 | claudebot13 | botv3 | botv4 |
|---|---|---|---|---|---|
| traded: enemy moved into us | **22.5** | 3.2 | 15.2 | 8.9 | **23.0** |
| traded: we moved into the enemy | 2.5 | 0.7 | 1.5 | 4.7 | 7.2 |
| stub / boxed, walks into kelp | 9.3 | **127.7** | **99.8** | 0 | 0 |
| stub / boxed, no action | 0 | 0 | 0 | 100.9 | **157.7** |
| into ally body, boxed | 14.7 | 4.2 | 17.4 | 0.7 | 2.0 |
| own body with a free move (feeder) | 8.9 | 0 | 7.1 | 0 | 0 |
| friendly head-on (each kills 2) | 0.1 | 0.7 | 0.9 | 1.4 | **6.3** |
| endgame merge no-action (free move, longer ally) | 0 | 0 | 0 | 3.0 | 4.0 |
| unexplained no-action | 0 | 0 | 0 | 0 | 0 |

Trades in more detail:
- **Who was longer.** In the trades the opponent started, our dragon was the longer one in 139/221 (sub10388), 555/807 (botv3) and 639/1382 (botv4).
- **Long dragons lost.** Dragons of length 10+ lost to such trades: 55 (sub10388), 43 (claudebot13), 67 (botv3), 69 (botv4).
- **Local odds.** 2 or more enemy heads were within 3 tiles in 74% of these trades (botv4: 1020/1382).
- **We now take trades when shorter.** botv3 and botv4 step into an adjacent enemy head when shorter 91-92% of the time (181/198 and 151/165). The swarm bots did so in 8% (claudeswarm2 26/309, claudebot13 25/311).

### 5.3 Failure modes specific to each version (beyond the first report)

**claudeswarm2 (4-45): out-swarmed by real swarms.**
- It was never a big swarm on the ladder: median max 11 units, 7 at r100 against the opponents' 25 (31 against >=1800).
- It ate the least food: 51 pearls per game, and 23.5 in the first 100 rounds against >=1800 teams' 141.
- It dies mostly to trades (22.5/game) and hardly ever takes one itself.
- **This answers the user's question.** Locally it beats botv3/gptbot-style bots that do not split. On the ladder every >=1800 team is a faster 2+2 swarm with a trade rule, so claudeswarm2 is the smaller swarm in every game.

**sub10388 (29-41, all against <1600): the few-dragon style.**
- It keeps 1-5 dragons and grows one long dragon early (17 at r100), then wins the r500 tiebreak against weak teams.
- It loses by early elimination (median r122) whenever a swarm trades into its 2-3 dragons. Examples: Sarvottam on Default M584860/M589927/M595248, and Schooltime M589923/M595244.
- It dies into kelp 128 times per game, from keep-2 stubs; that is 832 per game on Slithery.

**claudebot13 (4-56): no champion.**
- Its longest at r300 has a median of 3, and its final longest a median of 8.5. It merges from r380 but has nothing big to merge into.
- 59% of its losses went to r500 and were lost on length: 33 of 56 games, with margins of 1-66.
- It also has 17.4 boxed deaths into ally bodies per game and 100 stubs into kelp per game.

**botv3 (25-66): early eliminations against strong teams.**
- 49 of its 61 losses against >=1800 were eliminations, the most of any version. 11 came before r100: M601919 at r12, and 10 others at r55-96.
- It has 5 units at r100 against 18. With few, longer dragons, each trade costs a bigger share of the team.
- 257 turns were over 80M CPU (max 89.3M), all on Slithery/Trophy-type maps.

**botv4 (17-43): the best version, with three specific leaks.**
1. **Friendly head-ons through portals.** 377 events in 60 games, every one of which crossed a portal (`fh.py`). botv3 had 125 (all through portals) and the opponents had ~4 per game (1,317 through portals in 330 games). Each kills 2 of our dragons, so botv4 lost ~750 dragons this way.
   - Portals: 144 events. Slithery: 74. Default: 43. Queen Of Spades: 42.
   - Example: M617031 r39, #14 (len 2) steps N through portal 9 into ally #17's head at (12,16). It had 2 free moves.
   - In 193 of the 377 (51%) the mover had another free first step. The other 184 were boxed in and could have used the no-action "prefer to die" rule the user described instead of also killing the ally.
2. **The champion timed out.** M616673 (Schooltime vs AGI ONE, 1852): our 35-long leader used 100,000,000 points at r438 (flagged `exceeded`) and died with no action. Our longest fell 35 → 19. We lost at r500 **35 vs 36**. It is the only CPU death in all 330 games for either team apart from one opponent turn (M579997). 139 other botv4 turns were over 80M, mostly at 88-89M on Slithery Fight.
3. **The most trades suffered: 23 per game.** They peak in r100-149 at 5.4 per game, because botv4 fields more small units into the opponents' swarm.
   - The endgame merge is also costly: in the last 100 rounds 38 of its 15+ long dragons died by merge no-action (free move, longer ally near) and 13 were traded.
   - In M616673 two feeders of 20 and 22 died at r430-437 for the leader that then timed out.

---

## 6. What the first report missed

1. **Portals is a winning map, and the opponents' merge is a weakness there.**
   - We are 11-6 on Portals against >=1800 and 12-171 on every other map.
   - The swarm teams' "die next to a longer ally" merge misfires there: 23% of their deliberate deaths had no plain-grid partner, against 8% elsewhere, and in M600481 their 31-long leader killed itself.
   - The same may hold on other portal-heavy maps (Default, Queen Of Spades, Autarky and Schooltime all have portals).
2. **Being ahead at r300 is what wins.**
   - Against >=1800, leading on longest at r300 gives 36% wins; otherwise 7%.
   - Winning the unit count at r100 matters less (29%).
   - The swarms keep their longest at 3-20 until ~r400.
   - So a protected grower that is already 20-30 long at r300 is the best path to a win. botv3 and botv4 already do this on Portals.
3. **The tie-break is total length.** 7 games tied on longest and we lost 6 of them on total length (M594224, M616672). Late merge suicides that do not make a *strictly* longer dragon only lower our total.
4. **Stubs are not our unique weakness.** The opponents also do trapped "keep 2" splits: 56-85 stubs per game overall and 308-368 per game on Slithery. The first report blamed botv4's 771 stubs in one game. The real Slithery gap is ~20-25% lower pearl intake and a smaller final merge.
5. **Some strong teams trade even when longer.** python.io 44%, ddabap 36%, cheji bt 35%, Heartbreaker 33% and Sabotage-d 28%. Against them "they will only dive if they are not longer" is false: a long dragon of ours must keep 2+ tiles from every enemy head.
6. **Timing.**
   - The opponents' trades against us peak in r50-199 (botv4: 3.7, 5.4 and 4.3 per game in r50-99, r100-149 and r150-199), then fall to 0.3 by r450.
   - Eliminations cluster at r90-250.
   - Small maps are decided even earlier: Prisoners Dilemma median r88, Trophy r131. On Trophy and Prisoners Dilemma the first 20 rounds can end the game (M601919 r12, M616665 r37).
7. **Sonar.** 26 of 28 >=1800 teams send 2-4 sonars every turn. We have not decoded what they carry. The echo counts alone give each dragon a free long-range "enemy head in this line" signal that our bots do not use.
8. **The ladder's active submission is not always the one we queued.** Opponent-started battles from 10:00 to 13:03 used sub10388, not claudebot13. When comparing versions by ladder rating, check the submission id in the replay.

---

## 7. Top 5 implications for our bots

1. **Protect a grower from ~r150 so it leads at r300.** One dragon that avoids every enemy head within 2 tiles, including sprint reach and including enemies longer than it (some teams dive anyway). It farms safe pearls. In 18 of our 23 wins against >=1800 we led at r300, and why Portals is 11-6.
2. **Fix botv4's portal head-ons before anything else.** Check ally heads at portal exits: 377 events, ~12.6 dragons per game, all through portals. Also cap CPU so the leader can never time out: the M616673 loss was by 1 length after a 100M timeout. Keep turns under ~70M. There are 139 botv4 turns over 80M.
3. **Match the opening economy on the big and tube maps.** Schooltime, Devil and Trophy are where we lose 2-37, 5-33 and 6-33, with 4-8x fewer units and pearls by r100. botv4's 2+2 splitting is the right direction: it has the best r100 units (15) and the best record against >=1800 (20%). On Devil, avoid shared 1-wide tubes with enemy heads, and park the grower in the side strips.
4. **Make the endgame merge strictly net-positive, and remember the total-length tiebreak.** Only feed a partner if the result beats the enemy's longest. Otherwise keep total length (we lost 6 of 7 ties on total). Don't let 20+ dragons suicide for a leader that is not safe (M616673).
5. **Exploit the opponents' portal-map merge failures and their late champions.** Their longest is 3-20 at r300 in our wins, and a 5-long stub of ours killed Settlers' 48-long leader at r477 (M616652). A late hunter rule could pay off: trade a short dragon for an enemy dragon of length 15+ when it is adjacent. Portals and other portal maps are our best chance of wins against >=1800 teams.
