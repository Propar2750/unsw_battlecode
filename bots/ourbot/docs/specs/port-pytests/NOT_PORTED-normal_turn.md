# Not ported: group normal_turn

> "1. we should stop doing the full golden-case_check but have tests similar to pytests dont u think ? like golden case isnt the aim" / "Yeah port the 805 pytest tests , to c++ unit tests but im doing a lot of changes right now in 6-7 more claude agents so communicate that the changes are appropriatelly communicated. use a swarm of subagents to get it ported really fast." (user, 2026-10-04, verbatim)

Files: test_normal_turn.py (40: 39 ported), test_merge.py (7: 7 ported), test_patrol.py (6: 6 ported), test_splitting.py (10: 9 ported).

| file | test | reason |
|---|---|---|
| test_normal_turn.py | test_split_when_splitting_says_so | monkeypatches splitting.decide; no C++ seam (it returns 2 for a length-3 dragon at round 350, which the real decide never does: the split rule is off at 350 and can_split(2) needs length >= 4; any board that makes it 2 is the control half of test_tagged_takes_the_last_pearl_without_asking_splitting) |
| test_splitting.py | test_rule3_helpers_are_gone | Python-only mechanic: `hasattr(splitting, name)` on the module; a removed C++ function can't be named at all |
