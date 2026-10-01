"""QUEEN vs NORMAL: each place the queen's policy changes a decision (spec docs/specs/2026-10-02-queen.md §2)."""
import enemy_length
import explorer
import hyperparameters
import movement
import safety
from mapping import pack_occ
from policy import NORMAL, QUEEN
from safety import NO_WAY_BACK, ROOM, UNKNOWN_NO_PATH, safe_check
from trapboard import blank, carve, see_all, tiles

N, E, S, W = 0, 1, 2, 3
NOW = 5


def fresh():
    safety.clear_cache()
    enemy_length.enemies.table.clear()


# --- safety: room needed, unknown way out ------------------------------------

def test_queen_needs_75_tiles_of_room():
    fresh()
    m = blank(80, 3, now=NOW)
    carve(m, [(x, 1) for x in range(62)])                      # 1-wide dead end, 59 tiles east of the head
    body = tiles(m, [(0, 1), (1, 1), (2, 1)])
    assert safe_check(m, body, [], NOW, pol=NORMAL) == ROOM    # 50 tiles reached
    assert safe_check(m, body, [], NOW, pol=QUEEN) == NO_WAY_BACK


def test_queen_reads_unknown_no_path_as_no_way_back():
    fresh()
    m = blank(now=NOW)
    carve(m, [(x, 5) for x in range(2, 9)] + [(8, 6), (8, 7)], unseen=[(8, 7, S)])
    body = tiles(m, [(2, 5), (3, 5), (4, 5)])
    path = tiles(m, [(5, 5), (6, 5), (7, 5)])
    assert safe_check(m, body, path, NOW, pol=NORMAL) == UNKNOWN_NO_PATH
    assert safe_check(m, body, path, NOW, pol=QUEEN) == NO_WAY_BACK


def test_queen_escape_check_never_counts_fog():
    from test_safety import _fog_strip
    fresh()
    m, F = _fog_strip(hyperparameters.ESCAPE_FOG_TILES + 1)
    assert safety.escape_check(m, F, 1, pol=NORMAL) is True
    assert safety.escape_check(m, F, 1, pol=QUEEN) is False


# --- enemy_check: every head that can reach, unsure + 4, unknown = full reach

def enemy_board():
    """Open 16x16 board seen this round; our body south of (5, 5), which is the step checked."""
    fresh()
    m = see_all(blank(16, 16, now=NOW))
    m.my_team = 0
    return m, tiles(m, [(5, 8), (5, 7), (5, 6)]), m.idx(5, 5)


def enemy_head(m, x, y, did=9):
    i = m.idx(x, y)
    m.occ[i] = pack_occ(1, 1, 0, did)
    m.last_seen[i] = NOW
    m.enemy_view.append(i)


def test_queen_fears_a_head_that_does_not_see_us_as_longer():
    m, body, idx = enemy_board()
    enemy_head(m, 6, 5)                                        # next to the step
    enemy_length.enemies.table[9] = (NOW, True, 10)            # longer than the 4 tiles it sees of us
    assert not safety.enemy_check(m, idx, NOW, body, pol=NORMAL)
    assert safety.enemy_check(m, idx, NOW, body, pol=QUEEN)


def test_queen_adds_4_to_an_unsure_length():
    m, body, idx = enemy_board()
    enemy_head(m, 7, 5)                                        # 2 steps from the step
    enemy_length.enemies.table[9] = (NOW, False, 2)            # "at least 2": 1 free step, can't pay a 2nd
    assert not safety.enemy_check(m, idx, NOW, body, pol=NORMAL)
    assert safety.enemy_check(m, idx, NOW, body, pol=QUEEN)    # 2 + 4 = 6: 2 free steps


def test_queen_assumes_full_reach_for_an_unmeasured_enemy():
    m, body, idx = enemy_board()
    enemy_head(m, 8, 5)                                        # 3 steps away, no length record
    assert not safety.enemy_check(m, idx, NOW, body, pol=NORMAL)
    assert safety.enemy_check(m, idx, NOW, body, pol=QUEEN)


# --- movement: unknown portals, trades ----------------------------------------

def test_queen_treats_an_unknown_portal_as_unsafe():
    fresh()
    m = see_all(blank(now=NOW))
    head = m.idx(5, 5)
    m.set_edge(head, N, 3, 4)                                  # exit not seen
    assert movement.why_not(m, head, N, NOW, pol=NORMAL) == ""
    assert movement.why_not(m, head, N, NOW, pol=QUEEN) == "portal"
    body = tiles(m, [(5, 7), (5, 6), (5, 5)])
    assert movement.sprint_steps(m, body, head, [N], NOW, pol=NORMAL) == [N]
    assert movement.sprint_steps(m, body, head, [N], NOW, pol=QUEEN) == []


def test_queen_never_trades_as_a_last_resort():
    fresh()
    m = see_all(blank(now=NOW))
    m.my_team = 0
    enemy_head(m, 5, 4)                                        # next to our head (5, 5)
    assert movement.last_resort(m, m.idx(5, 5), NOW, pol=NORMAL) == N
    assert movement.last_resort(m, m.idx(5, 5), NOW, pol=QUEEN) == -1


# --- explorer: no unlinked portals --------------------------------------------

def test_queen_explorer_skips_unlinked_portals():
    fresh()
    m = see_all(blank(21, 21, now=0))                          # every tile seen: only the portal is left
    m.next_spawn = [-1] * m.n
    head = m.idx(10, 10)
    m.set_edge(head, N, 3, 4)
    body = tiles(m, [(10, 12), (10, 11), (10, 10)])
    for i, t in enumerate(body):
        m.self_seq[t] = i
    m.head_seq, m.my_length = 2, 3
    assert explorer.explore_dir(m, body, head, 1, N, pol=NORMAL) == [N]
    assert explorer.explore_dir(m, body, head, 1, N, pol=QUEEN) is None


def test_queen_counts_wide_fog_as_room():
    # 1-wide corridors east of the head that end in fog (an unseen edge): no trail, no 50 tiles
    def corridor(n):
        fresh()
        m = blank(80, 3, now=NOW)
        carve(m, [(x, 1) for x in range(n)], unseen=[(n - 1, 1, E)])
        return m, tiles(m, [(0, 1), (1, 1), (2, 1)])

    m, body = corridor(31)                                     # 28 tiles reached, then fog
    assert safe_check(m, body, [], NOW, pol=NORMAL) == UNKNOWN_NO_PATH
    assert safe_check(m, body, [], NOW, pol=QUEEN) == ROOM     # >= QUEEN_FOG_TILES (25): wide fog
    m, body = corridor(20)                                     # 17 tiles, then fog
    assert safe_check(m, body, [], NOW, pol=NORMAL) == UNKNOWN_NO_PATH
    assert safe_check(m, body, [], NOW, pol=QUEEN) == NO_WAY_BACK   # too little known before the fog


def test_enemy_check_can_ignore_a_head():
    m, body, idx = enemy_board()
    enemy_head(m, 6, 5)                                        # next to the step
    enemy_length.enemies.table[9] = (NOW, True, 2)
    h = m.idx(6, 5)
    assert safety.enemy_check(m, idx, NOW, body, pol=QUEEN)
    safety.clear_cache()
    assert not safety.enemy_check(m, idx, NOW, body, pol=QUEEN, ignore_heads={h})
