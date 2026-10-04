# Not ported: queen_survival group (test_queen_survival.py, test_queen_policy.py)

| file | test | reason |
|---|---|---|
| (none) | | All 54 tests are ported. Rewritten or partial: see below. |

Notes on tests that differ from the Python:

- `test_queen_survival.py::test_first_turn_keeps_off_a_portal_side_tile`, `::test_normal_first_turn_keeps_off_the_ring`: rewritten for #9 (the first turn runs the normal chain; both explore east and avoid the tile).
- `::test_queen_turn_returns_portal_from_her_fallback_and_first_turn`: the loop over `first` in (False, True) is one pass (#9).
- `::test_a_flagged_room_tile_beats_...`, `::test_checks_stop_at_the_first_unflagged_room`, `::test_checks_are_capped`: Python monkeypatches `safety.trap_class` and asserts the list of tiles it was asked about. Ported through the safety turn cache (the seam test_defense.cp uses); the ordered `calls` list is not visible, only its length (choose's `checked`).
