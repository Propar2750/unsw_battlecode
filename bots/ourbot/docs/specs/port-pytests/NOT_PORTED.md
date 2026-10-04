# Not ported: v22 pytest tests with no C++ test

> "1. we should stop doing the full golden-case_check but have tests similar to pytests dont u think ? like golden case isnt the aim" (user, 2026-10-04, verbatim)
>
> "Yeah port the 805 pytest tests , to c++ unit tests but im doing a lot of changes right now in 6-7 more claude agents so communicate that the changes are appropriatelly communicated. use a swarm of subagents to get it ported really fast." (user, 2026-10-04, verbatim)

Rules: `docs/specs/2026-10-04-port-pytests.md` §2. Every other v22 test is a `PT_TEST(<stem>__<test>)` in `tests/pt_<stem>.cp`.

## Not ported

| file | test | reason |
|---|---|---|
| test_explore.py | test_rejected_first_step_falls_through_to_another_direction | monkeypatches safety.safe_check; no C++ seam (asserts the exact safe_check call list) |
| test_explore_ally_penalty.py | test_same_first_steps_rejected_either_way | monkeypatches safety.safe_check; no C++ seam (asserts the call order differs but the set is the same) |
| test_routes.py | test_walk_does_not_search_round_our_body_when_the_pearl_is_out_of_reach | monkeypatches routes._leg; no C++ seam (spies on which legs get a body) |
| test_cpu_cuts.py | test_d1_skip_only_when_the_search_finds_nothing | monkeypatches pearls._remembered_in_reach; no C++ seam (compares against the unskipped search) |
| test_cpu_cuts.py | test_g2_main_imports_with_gc_off_then_freezes_and_enables | Python-only mechanics (gc, sys.modules, imports) |
| test_cpu_cuts.py | test_g2_load_rest_leaves_gc_on_and_freezes_the_modules | Python-only mechanics (gc, sys.modules); #9 removed `_load_rest` |
| test_config.py | test_marker_is_not_packaged | Python packaging check of bot.toml (`include = [ "*.py" ]`); skipped in v22 itself (no bot.toml), no C++ counterpart |
| test_fallback.py | test_first_turn_dir_edge_cases | #9 removed `first_turn_dir` |
| test_normal_turn.py | test_split_when_splitting_says_so | monkeypatches splitting.decide; no C++ seam (it returns 2 for a length-3 dragon at round 350, which the real decide never does: the split rule is off at 350 and can_split(2) needs length >= 4; any board that makes it 2 is the control half of test_tagged_takes_the_last_pearl_without_asking_splitting) |
| test_splitting.py | test_rule3_helpers_are_gone | Python-only mechanic: `hasattr(splitting, name)` on the module; a removed C++ function can't be named at all |
| test_pathfinding.py | test_goal_answered_from_already_reached_tiles_without_expanding | monkeypatches can_enter; no C++ seam |
| test_pathfinding.py | test_dist_to_uses_cached_value_without_searching | monkeypatches can_enter; no C++ seam |
| test_mapping_raw.py | test_raw_path_matches_object_path | Python-only: compares Map.update's raw-line path with _update_objects; C++ Map::update is the single path (spec section 5) |
| test_mapping_cost.py | test_second_update_over_known_view_calls_set_edge_zero_times | monkeypatches Map.set_edge; no C++ seam |
| test_mapping_cost.py | test_tile_with_one_unknown_edge_is_still_processed | monkeypatches Map.set_edge; no C++ seam |
| test_mapping_cost.py | test_portal_second_end_seen_later_links_after_first_end_skipped | monkeypatches Map.set_edge; no C++ seam |
| test_lazy_imports.py | test_first_turn_skips_the_planning_imports_and_the_second_turn_loads_them | Python imports; #9 removed (no lazy first turn) |
| test_lazy_imports.py | test_a_second_turn_that_dies_by_distress_still_loads_them | Python imports; #9 removed |
| test_mapping_lazy.py | test_build_all_gives_the_eager_table | lazy map (deleted on chore/remove-lazy-map) |
| test_mapping_lazy.py | test_eager_map_is_complete_and_building_is_a_no_op | lazy map |
| test_mapping_lazy.py | test_build_rows_builds_exactly_the_wrapped_band | lazy map |
| test_mapping_lazy.py | test_band_covering_the_board_builds_every_row | lazy map |
| test_mapping_lazy.py | test_band_one_short_of_the_board_is_not_complete_until_build_all | lazy map |
| test_mapping_lazy.py | test_built_rows_are_not_rebuilt_so_their_edges_stay | lazy map |
| test_mapping_lazy.py | test_lazy_then_build_all_matches_eager_with_edges | lazy map |
| test_mapping_lazy.py | test_set_edge_into_an_unbuilt_row_builds_both_rows | lazy map |
| test_mapping_lazy.py | test_portal_link_builds_the_partner_rows | lazy map |
| test_mapping_lazy.py | test_random_edges_lazy_matches_eager | lazy map |
| test_mapping_lazy.py | test_first_turn_update_on_a_lazy_map_matches_eager | lazy map; #9 removed |
| test_queen_turn.py | test_defense_goes_first | monkeypatches defense.defend; no C++ seam (the patch returns True without sending anything and the test asserts `ct.sent == []`; the real defend always sends a move when it returns True) |
| test_queen_turn.py | test_defense_acting_wins_over_the_split | monkeypatches defense.defend; no C++ seam (same as above: True with nothing sent) |

## Ported with a changed seam or weakened assert

These count as ported. Each is also explained in a comment in its `.cp`.

| file | test | change |
|---|---|---|
| test_communication.py | test_foreign_words_are_rejected | the `decode(-1)` assertion is dropped: C++ `decode` takes a `uint64_t` |
| test_explore.py | test_unknown_no_path_is_accepted, test_all_rejected_gives_minus_one, test_on_an_unlinked_portal_tile_crosses | safe_check patch replaced by a policy copy (room_tiles 1000, TRAIL_GAP 1000) that makes the real safe_check give the code |
| test_explore.py | test_first_step_movement_refuses_is_not_taken | can_move patch replaced by `portalprobe.probe.wall_dirs = {N}` |
| test_explore.py | test_tries_cap | safe_check patch replaced by a real enemy head beside the north step (two boards, sighting round 1 and 2) |
| test_explore_ally_penalty.py | test_a_penalised_candidate_is_still_taken_when_the_others_are_rejected | safe_check patch replaced by a real enemy head beside the east step |
| test_explore_ally_penalty.py | test_our_queen_as_the_only_ally_head_gives_no_penalty, test_queen_and_penalty_0_sort_exactly_as_today, test_no_ally_head_sorts_as_today_without_distances | the "intel._cheb is never called" assert is dropped (monkeypatch); the behavioural asserts are kept |
| test_cpu_cuts.py | test_d2_*, test_d1_single_pass_* | random boards come from std::mt19937_64, not Python's Random: same properties, different boards |
| test_queen_survival.py | test_first_turn_keeps_off_a_portal_side_tile, test_normal_first_turn_keeps_off_the_ring | rewritten for #9 (the first turn runs the normal chain; both explore east and avoid the tile); each has a control board without the hazard, where the step is taken |
| test_normal_turn.py | test_first_turn_prefers_a_step_that_does_not_box_in_an_ally | rewritten for #9 (was "first"; now "explore", still MOVE E); a control board without the ally takes N |
| test_queen_survival.py | test_queen_turn_returns_portal_from_her_fallback_and_first_turn | the loop over `first` in (False, True) is one pass (#9) |
| test_queen_survival.py | test_a_flagged_room_tile_beats_..., test_checks_stop_at_the_first_unflagged_room, test_checks_are_capped | Python monkeypatches `safety.trap_class` and asserts the list of tiles it was asked about; ported through the safety turn cache (the seam test_defense.cp uses): the ordered `calls` list is not visible, only its length (choose's `checked`) |
| test_queen_turn.py | (fixture) `no_rule_split` | patched `splitting.decide` -> 0 replaced by `hp::SPLIT_UNTIL_ROUND = 0`, so the real decide returns 0 before any log |
| test_queen_turn.py | test_runs_with_the_least_risky_move_when_every_step_is_in_enemy_reach | patched `fallback.fallback_dir` -> SPLIT replaced by an enemy head whose reach covers all three of her steps, so the real fallback_dir returns SPLIT |
| test_queen_turn.py | test_no_split_when_an_enemy_in_view_can_reach_her_tile | patched `defense.defend` -> False replaced by an enemy in a kelp pocket that opens only onto her tail, so the real defend returns False and only the split guard (body after the split) sees it reach her |
| test_queen_turn.py | test_split_when_the_enemy_in_view_cannot_reach_her_tile | patched `defense.defend` -> False: same board; the real defend returns False |
| test_queen_turn.py | test_split_guard_checks_her_body_after_the_split | spy on `safety.enemy_check` replaced by reading the argument from enemy_check's cache key; a far enemy is added in view so enemy_check gets past its empty-view early return |
| test_queen_turn.py | test_no_strategic_split_from_round_75 | spy on `splitting.decide` replaced by: with DEBUG on, decide on this board always logs `SPLIT ...`, so no such log means it was never called |
| test_queen_turn.py | test_queens_first_turn_is_cheap_and_takes_an_adjacent_pearl | #9 rewrite (the first turn runs the normal chain): now "route", MOVE W |
| test_queen_turn.py | test_queens_first_turn_splits_only_with_no_legal_step | #9 rewrite: now step 1b's split, SPLIT 2 |
| test_queen_turn.py | test_first_turn_trapped_by_a_friendly_calls_distress | #9 rewrite: now step 1b's split, SPLIT 2; distress [7] as in Python (docs/specs/2026-10-04-queen-ally-distress.md) |
| test_queen_turn.py | test_first_turn_never_takes_the_split_step | #9 rewrite: now "split", SPLIT 2 |
| test_defendqueen.py | (fixture) | the `normal_turn._first = False` line is dropped (#9 removed `_first`); no test changes |
