# C++ port: final report

> "switch to c++ make the entire ourbot into c++ ,make a proper spec and plan on how you should go about switching our entire bot to c++" (user, 2026-10-03, verbatim)
>
> "the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)" (user, 2026-10-03, verbatim)
>
> "you do not need to run extensive checks after every task. run one at the end of L0 and one fater L1 and so on.. trust in your abilities to be able to copy the same logic exactly .. do less number of checks and do a ful lsurity check at the end." (user, 2026-10-03, verbatim)
>
> "ok go ahead, parallelize modules where you can , and go ahead with autoconfirm and just write them down somewhere and ill read them all in the end. whatever behavior decisions u took," (user, 2026-10-03, verbatim)

## Result
**The C++ bot in `bots/ourbot/cpp/` plays move for move identically to the Python bot at tag `v22`.** All 185 Python functions and methods are ported, with the same module, function and field names. No logic was changed: Python oddities are copied as they are (listed in `FOUND.md`). Every decision taken on your behalf is in `DECISIONS.md` (25 entries).

**Not done, and waiting for you:** the cutover (plan Task 29), which deletes the Python from `bots/ourbot/`, moves `cpp/` up into it and merges into `main`. Also not done: uploading to the ladder.

## Evidence

| Check | Result |
|---|---|
| Golden function cases, recorded from the pytest suite | **37,517 / 37,517** match, 179 functions, strict, 0 dropped |
| Golden function cases, recorded from 26 real games | **420,045 / 420,045** match, 151 functions, 0 port bugs found |
| Fuzz: pathfinding / safety / movement on 1,820 random boards | 439,730 / 439,738. The 8 misses were a test-harness ambiguity, now fixed |
| Open-loop replay: each recorded Python dragon's stdin fed to the C++ bot, stdout compared turn by turn | **80,651 / 80,651 processes, 2,483,912 / 2,483,912 turns identical**, with DEBUG on and off, in 152 games on every map. That includes 79,853 split-child first turns and 659,359 turns at the 64-dragon unit limit. |
| Same replay under ASan+UBSan (8k-process subset), then the full corpus under bounds checks + UBSan | 100% identical, 0 reports |
| Lockstep games vs the Python bot, all 23 maps, both colours | 46/46 identical; DEBUG on 12/12; seeds 2-3 24/24 |
| Lockstep vs botv7 / botv1 / botv4 | 46/46, 8/8, 8/8 identical |
| Native build vs the judge's wasm32 build (`--sandbox`), all 23 maps | 46/46 identical |
| CPU on the judge's sandbox | C++: **0 hidden restarts**, worst turn 16.5M points, median 4.4-5.5M. Python v22: 209 hidden restarts (208 on help.map), worst turn 99.9M, median 17-27.5M |

Process followed:
- **Infrastructure:** golden-case tracer, world-state codec, case runner, replay recorder, lockstep comparer.
- **Porting:** 7 waves of parallel module ports, each gated on its golden cases.
- **Reviews:** three line-by-line level reviews (perception, core engines, planners), whose findings went out in one fix wave.
- **Final checks:** the replay, the lockstep games and an independent whole-branch review.

## Things to know before you switch
1. **On the judge, the C++ bot will not reproduce v22's ladder results on CPU-heavy maps** (DECISIONS 24). v22 was silently restarted every time a turn went over 100M points, losing its memory; the C++ never is. On help.map and the 64×64 maps the C++ plays the way the Python was meant to. Compare ladder results with that in mind.
2. **The C++ engine helper is stricter than Python's.** Any protocol change on the judge would crash every C++ dragon, where Python's line-by-line parser might have carried on. Watch the first ladder games after upload for crashes or restarts.
3. **The golden-case harness is tied to v22.** About 6.9k lines of C++ (`cpptests/world*`, `adapters_*.cpp`) plus 4.6k lines of Python (`tools/cppport/`) encode v22's exact state layout. The first intentional C++ change will make the golden cases stale. Your call at cutover:
   - (a) keep it as a frozen "v22 parity" suite tied to tag v22; or
   - (b) keep only the hand tests plus `replay.py` / `lockstep.py`, which still work as regression checks against any reference bot.
4. **Minor clean-ups** found by the final review, left for the "improve" phase because they are not logic:
   - the LOG printer exists three times (`main.cpp`, `normal_turn.cpp`, `pyfmt.hpp`);
   - the sanitizer test build is slow (one ~6-minute g++ call; a Makefile would make it incremental);
   - code comments point at v22 Python line numbers.
5. **Coverage narrower than the spec named** (all recorded in DECISIONS):
   - game cases cover 14 of 23 maps (replay and lockstep cover all 23);
   - seeds 2-3 ran on a subset of maps;
   - the L3 perception-dump tool wasn't built, because game cases and the replay covered it;
   - per-function line-by-line reviews were replaced by level reviews, per your instruction.

## Where everything is
- **Code:** `bots/ourbot/cpp/` (the bot), `bots/ourbot/cpptests/` (C++ tests and the golden-case runner), `tools/cppport/` (tracer, recorders, `replay.py`, `lockstep.py`; README).
- **Docs:**
  - the spec: `docs/specs/2026-10-03-cpp-port.md`;
  - the plan: `docs/plans/2026-10-03-cpp-port-plan.md`;
  - in `docs/specs/cpp-port/`: one spec per module, `DECISIONS.md`, `FOUND.md`, `config.md`, and this report.
- **Data (git-ignored):** in `lab/cppport/`: `cases/`, `cases_game/`, `blobs/` (12 GB), and `io/` (the replay corpus, 3.1 GB). Delete them whenever you like; the scripts regenerate them.
- **Branch:** `feat/cpp-port`. Not pushed, not merged into `main`.
