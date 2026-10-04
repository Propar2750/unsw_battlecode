# Not ported: explore group (test_explore, test_explore_ally_penalty, test_routes, test_cpu_cuts)

> "1. we should stop doing the full golden-case_check but have tests similar to pytests dont u think ? like golden case isnt the aim" / "Yeah port the 805 pytest tests , to c++ unit tests but im doing a lot of changes right now in 6-7 more claude agents so communicate that the changes are appropriatelly communicated. use a swarm of subagents to get it ported really fast." (user, 2026-10-04, verbatim)

| file | test | reason |
|---|---|---|
| test_explore | test_rejected_first_step_falls_through_to_another_direction | monkeypatches safety.safe_check; no C++ seam (asserts the exact safe_check call list) |
| test_explore_ally_penalty | test_same_first_steps_rejected_either_way | monkeypatches safety.safe_check; no C++ seam (asserts the call order differs but the set is the same) |
| test_routes | test_walk_does_not_search_round_our_body_when_the_pearl_is_out_of_reach | monkeypatches routes._leg; no C++ seam (spies on which legs get a body) |
| test_cpu_cuts | test_d1_skip_only_when_the_search_finds_nothing | monkeypatches pearls._remembered_in_reach; no C++ seam (compares against the unskipped search) |
| test_cpu_cuts | test_g2_main_imports_with_gc_off_then_freezes_and_enables | Python-only mechanics (gc, sys.modules, imports) |
| test_cpu_cuts | test_g2_load_rest_leaves_gc_on_and_freezes_the_modules | Python-only mechanics (gc, sys.modules); #9 removed `_load_rest` |

## Ported with a changed seam or a dropped assert (counted as ported)

| file | test | change |
|---|---|---|
| test_explore | test_unknown_no_path_is_accepted, test_all_rejected_gives_minus_one, test_on_an_unlinked_portal_tile_crosses | safe_check patch replaced by a policy copy (room_tiles 1000, TRAIL_GAP 1000) that makes the real safe_check give the code |
| test_explore | test_first_step_movement_refuses_is_not_taken | can_move patch replaced by portalprobe.probe.wall_dirs = {N} |
| test_explore | test_tries_cap | safe_check patch replaced by a real enemy head beside the north step (two boards, sighting round 1 and 2) |
| test_explore_ally_penalty | test_a_penalised_candidate_is_still_taken_when_the_others_are_rejected | safe_check patch replaced by a real enemy head beside the east step |
| test_explore_ally_penalty | test_our_queen_as_the_only_ally_head_gives_no_penalty, test_queen_and_penalty_0_sort_exactly_as_today, test_no_ally_head_sorts_as_today_without_distances | the "intel._cheb is never called" assert is dropped (monkeypatch); the behavioural asserts are kept |
| test_cpu_cuts | test_d2_*, test_d1_single_pass_* | random boards come from std::mt19937_64, not Python's Random: same properties, different boards |
