# claudebot14 push: plan

## What the user asked (verbatim)

> go ahead with improvements in claudebot series. do it all on a branch and dont merge it before my approval and this branch will obv have more branches u can take inspo from our best performing bot botv4 and nextchanges.md to implement in your own bot and also the input the claudeswarm wins locally but has no standing online . figure out why might that be and yeah just iterate on the claudebot series.

> feel free to download more replays as well . if that effort is justified .

> do it autnomously over the night u dont need my permission to imrpove the claudebotseries and generate more diverse variety of bots. no changes in any other bots though.

> usebotv4 as ure competitor as well

## Ground rules

- Integration branch `claudebot14`; every feature is a `feat/c14-*` branch merged into it with `--no-ff`.
  Nothing goes to `main` until the user approves.
- Only `bots/claudebots/*`, `arena/ladder/` and docs change. botv*, gptbot, starterbot stay untouched.
- Opponent pool for every evaluation: `bots/ourbot/botv4`, `bots/ourbot/botv3`, `bots/gptbot`, plus
  claudehive1 once it exists (the ladder-meta sparring partner). Maps: `arena/ladder/` (the 10 ladder
  maps), both colours.
- Each frozen version passes the sandboxed CPU check (0 hidden restarts, max < ~70M points per turn).

## Why claudeswarm wins locally but not on the ladder

Full evidence: `ladder-analysis-2026-09-29.md`. In short:
- **Top teams play a mass swarm.** They split every length-4 dragon into 2+2 all game, up to the
  64-unit cap. Their typical dragon is 2-4 long, and they eat 2-50x our pearls. They trade heads
  whenever they are not the longer dragon (often with a 2-3 step sprint), and merge by "die next to a
  strictly longer ally" from ~r300.
- **Our local opponents never look like that.** gptbot, botv3 and botv4 stay under ~19 units, so a
  swarm eats them locally. On the ladder it meets a bigger, better-fed swarm and loses the 1-for-1
  trade attrition.
- **claudeswarm2 crippled its own economy.** A food-poor rule and a 12-unit reserve left it with 3
  splits all game on Schooltime. It also lost 598 of 975 dragons to itself: boxed in by teammates, in
  dead-end pockets, or as merge feeders.
- **Portals gave 0 pearls in both games.** A blind-portal rule needed 4+ units, but we start with 3
  dragons of length 3, which cannot split.
- **Local baseline on `arena/ladder` confirms it.** claudebot13, claudeswarm3, botv4, botv3 and gptbot
  all score 41-45% against each other. The local pool cannot separate them.

## Bots (a diverse set, each its own folder under bots/claudebots)

1. **claudehive1: a faithful clone of the ladder meta.** Fresh, small code. It is both a candidate and
   the local sparring partner we were missing.
2. **claudeswarm4: claudeswarm3 plus the meta economy.** It keeps our survival machinery, drops the
   rules that choked the economy, adds the ladder trade/avoid rule, fixes portals and self-kills, and
   uses the B-style merge cascade.
3. **Later, depending on results:**
   - claudebot14 as the chosen champion;
   - a counter-meta bot that exploits the "trade when not longer" rule;
   - finishing claudegiant1.

## Evaluation

- `arena/tournament.py <candidate> bots/ourbot/botv4 bots/ourbot/botv3 bots/gptbot bots/claudebots/claudehive1 --mapdir arena/ladder --maps all --repeats 1 --jobs 8`
- Head to head against the previous best of the same line.
- Ladder replays (`replays/ladder/api/`, read-only API) are re-analysed for new failure modes as they
  arrive.

## Status when development stopped (2026-09-30)

User, verbatim: "hi , stop development after completing whatever you are doing . close the unneccessary shells and agents and give me a final report"

Everything below is on the `claudebot14` integration branch; `main` is untouched.

**Bots.**
- **claudebot15**, the best candidate: botv4 + claudebot14's fixes + a portal probe + an idle split at round 0.
  - Devil/Schooltime/Trophy: 35-13, against 26-22 for its first change alone.
  - The full pool and the CPU check were not run (stopped).
- **claudebot14**: botv4 plus four fixes:
  - portal head-on warning (friendly head-ons 324 → 26);
  - CPU budget (max 67.4M, against botv4's 84.9M);
  - grower mode;
  - trapped-pearl memory.
  - Results: 20-20 vs botv4 (repeats 2), 27-13 vs claudeswarm4, 33-7 vs claudehive1.
- **claudeswarm4**: claudeswarm3 with the ladder meta's economy and head safety.
  - 20-20 vs botv4.
  - Meta-level units and pearls on Slithery Fight.
  - CPU max 57.5M.
- **claudeswarm5**: claudeswarm4 plus the portal warning. Everything else tried for the r500 longest lost. CPU not re-checked.
- **claudehive1 / claudehive2**: small copies of the meta. hive2 closes much of the economy gap but only goes 6-14 vs botv4. Useful as sparring partners.

**Next steps.**
1. Before any ladder upload: the full pool and `lab/cpucheck/run.py` on claudebot15 and claudeswarm5.
2. Test claudebot15 (and claudeswarm4/5) on the real ladder: local results can't separate our bots from the ladder meta.
3. Open problems:
   - length lost to trapped-split stubs (~220 segments per game);
   - jams at the 64-unit cap;
   - long dragons traded by 3-5 step sprints on Schooltime;
   - the r500 longest in the swarm line.
