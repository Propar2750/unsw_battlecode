# Not ported: portalprobe group

> "1. we should stop doing the full golden-case_check but have tests similar to pytests dont u think ? like golden case isnt the aim" / "Yeah port the 805 pytest tests , to c++ unit tests but im doing a lot of changes right now in 6-7 more claude agents so communicate that the changes are appropriatelly communicated. use a swarm of subagents to get it ported really fast." (user, 2026-10-04, verbatim)

| file | test | reason |
|---|---|---|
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
