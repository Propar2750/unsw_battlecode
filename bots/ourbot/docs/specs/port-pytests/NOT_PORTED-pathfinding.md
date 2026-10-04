# Not ported: pathfinding group

> "Yeah port the 805 pytest tests , to c++ unit tests but im doing a lot of changes right now in 6-7 more claude agents so communicate that the changes are appropriatelly communicated. use a swarm of subagents to get it ported really fast." (user, 2026-10-04, verbatim)

| file | test | reason |
|---|---|---|
| test_pathfinding.py | test_goal_answered_from_already_reached_tiles_without_expanding | monkeypatches can_enter; no C++ seam |
| test_pathfinding.py | test_dist_to_uses_cached_value_without_searching | monkeypatches can_enter; no C++ seam |
| test_mapping_raw.py | test_raw_path_matches_object_path | Python-only: compares Map.update's raw-line path with _update_objects; C++ Map::update is the single path (spec section 5) |
| test_mapping_cost.py | test_second_update_over_known_view_calls_set_edge_zero_times | monkeypatches Map.set_edge; no C++ seam |
| test_mapping_cost.py | test_tile_with_one_unknown_edge_is_still_processed | monkeypatches Map.set_edge; no C++ seam |
| test_mapping_cost.py | test_portal_second_end_seen_later_links_after_first_end_skipped | monkeypatches Map.set_edge; no C++ seam |
