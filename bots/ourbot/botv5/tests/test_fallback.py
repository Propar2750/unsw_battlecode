from policy import NORMAL
import enemy_length
import hyperparameters
import safety
from fallback import SPLIT, fallback_dir
from mapping import pack_occ
from safety import NO_WAY_BACK
from trapboard import blank, carve, see_all, stamp_self, tiles

N, E, S, W = 0, 1, 2, 3


def body_at(m, xys_tail_first):
    b = tiles(m, xys_tail_first)
    stamp_self(m, b)
    return b


POCKET = [(6, 1), (6, 2), (6, 3)]                 # 1-wide dead end, mouth at (6, 4)
UP_TO_POCKET = [(6, 8), (6, 7), (6, 6)]           # head (6, 6) facing north


def kelp_pocket(m):
    for x, y in POCKET:
        m.set_edge(m.idx(x, y), E, 2, -1)
        m.set_edge(m.idx(x, y), W, 2, -1)
    m.set_edge(m.idx(6, 1), N, 2, -1)
    return m


# --- fallback_dir ---

MOUTH = [(6, 6), (6, 5), (6, 4)]                  # head at the pocket mouth, facing north


def test_fallback_keeps_heading_in_open_ground():
    m = see_all(blank())
    assert fallback_dir(m, body_at(m, UP_TO_POCKET), m.idx(6, 6), 1, N, pol=NORMAL) == N


def test_fallback_turns_away_from_kelp_pocket():
    m = kelp_pocket(see_all(blank()))
    assert fallback_dir(m, body_at(m, MOUTH), m.idx(6, 4), 1, N, pol=NORMAL) in (E, W)


def test_fallback_turns_away_from_enemy_pocket():
    m = see_all(blank())
    for x, y in [(5, 1), (5, 2), (5, 3), (7, 1), (7, 2), (7, 3), (6, 0)]:
        m.occ[m.idx(x, y)] = pack_occ(1, 0, 0, 9)
    assert fallback_dir(m, body_at(m, MOUTH), m.idx(6, 4), 1, N, pol=NORMAL) in (E, W)


def test_fallback_no_safe_step():
    m = see_all(blank())
    h = m.idx(6, 6)
    for d in range(4):
        m.set_edge(h, d, 2, -1)
    assert fallback_dir(m, body_at(m, UP_TO_POCKET), h, 1, N, pol=NORMAL) == -1
    assert fallback_dir(m, [], -1, 1, N, pol=NORMAL) == -1


def test_fallback_without_body_takes_first_safe():
    m = see_all(blank())
    m.set_edge(m.idx(6, 6), N, 2, -1)
    assert fallback_dir(m, [], m.idx(6, 6), 1, N, pol=NORMAL) == E


def test_fallback_all_unsafe_picks_most_room():
    m = blank()
    # head at (5, 5) facing north; west leads to a 2-tile pocket, east to a 4-tile pocket
    carve(m, [(3, 5), (4, 5), (5, 5), (6, 5), (7, 5), (8, 5), (9, 5), (5, 6), (5, 7)])
    body = body_at(m, [(5, 7), (5, 6), (5, 5)])
    assert fallback_dir(m, body, m.idx(5, 5), 1, N, pol=NORMAL) == E


def test_fallback_nothing_passes_picks_roomiest_under_room_tiles(monkeypatch):
    pol = NORMAL._replace(room_tiles=100)
    # 1-wide corridor y=1, x=0..130, head (90, 1) facing north into kelp, body from the south.
    # West: 90 tiles, east: 40; both dead ends under ROOM_TILES, so both fail.
    m = blank(150, 5)
    carve(m, [(x, 1) for x in range(131)] + [(90, 2), (90, 3)])
    body = body_at(m, [(90, 3), (90, 2), (90, 1)])
    h = m.idx(90, 1)
    safety.clear_cache()
    for d in (E, W):
        code, room = safety._safety(m, body, [m.nbr[h * 4 + d]], 1, eat=False, pol=pol)
        assert code == NO_WAY_BACK and room < pol.room_tiles
    assert fallback_dir(m, body, h, 1, N, pol=pol) == W               # heading order would try E first


# --- fallback_dir: ROOM, then UNKNOWN_NO_PATH, then most tiles ---

def junction(west, east, unseen_end=None):
    """1-wide corridor on y=1 of a 30 x 5 board, head (10, 1) facing north into kelp, body
    from the south. `west` tiles run west of the head, `east` tiles east. unseen_end 'W' or
    'E' leaves that far end's outward edge unseen. A step west reaches west - 1 new tiles
    (east likewise). Returns (m, body, head)."""
    m = blank(30, 5)
    xy = [(x, 1) for x in range(10 - west, 11 + east)] + [(10, 2), (10, 3)]
    unseen = []
    if unseen_end == "W":
        unseen = [(10 - west, 1, W)]
    elif unseen_end == "E":
        unseen = [(10 + east, 1, E)]
    carve(m, xy, unseen=unseen)
    body = body_at(m, [(10, 3), (10, 2), (10, 1)])
    return m, body, m.idx(10, 1)


def test_fallback_prefers_unknown_over_bigger_certain_trap(monkeypatch):
    pol = NORMAL._replace(room_tiles=100)
    m, body, h = junction(west=8, east=10, unseen_end="W")   # east first in order, more tiles
    safety.clear_cache()
    assert fallback_dir(m, body, h, 1, N, pol=pol) == W


def test_fallback_takes_later_room_over_earlier_unknown(monkeypatch):
    pol = NORMAL._replace(room_tiles=9)
    m, body, h = junction(west=10, east=8, unseen_end="E")   # east: 7 tiles then fog; west: 9
    safety.clear_cache()
    assert fallback_dir(m, body, h, 1, N, pol=pol) == W


# --- fallback_dir: enemy heads (safety.enemy_check) ---

LONG = [(6, 5 + i) for i in range(6, -1, -1)]     # 7 long, tail first, head (6, 5) facing north


def long_open(body=LONG):
    m = see_all(blank(20, 20))
    m.my_team = 0
    return m, body_at(m, body), m.idx(*body[-1])


def enemy_head(m, x, y, is_head=1, now=1, length=3, did=9):
    """An enemy segment on (x, y) seen in round `now`, listed in m.enemy_view as Map.update
    would, and its dragon's known minimum length (enemy_length.enemies) set to `length`."""
    i = m.idx(x, y)
    m.occ[i] = pack_occ(1, is_head, 0, did)
    m.last_seen[i] = now
    m.enemy_view.append(i)
    enemy_length.enemies.table[did] = (now, False, length)


def test_clear_direction_beats_one_next_to_an_enemy_head():
    m, body, h = long_open()
    enemy_head(m, 5, 4)                               # next to N's (6, 4) and W's (5, 5); sees 4 of us
    assert fallback_dir(m, body, h, 1, N, pol=NORMAL) == E
    assert fallback_dir(m, body, h, 1, N, avoid_heads=False, pol=NORMAL) == N


def test_every_legal_direction_next_to_an_enemy_head_splits():
    m, body, h = long_open()
    enemy_head(m, 5, 4)
    enemy_head(m, 7, 4, did=8)                        # N, E and W all next to a head; S is the neck
    assert fallback_dir(m, body, h, 1, N, pol=NORMAL) == SPLIT
    assert fallback_dir(m, body, h, 1, N, avoid_heads=False, pol=NORMAL) == N


def test_enemy_heads_not_shorter_than_what_they_see_are_ignored():
    m, body, h = long_open()
    enemy_head(m, 5, 4, length=4)                     # each sees 4 of us after any step
    enemy_head(m, 7, 4, length=4, did=8)
    assert fallback_dir(m, body, h, 1, N, pol=NORMAL) == N


def test_short_snake_is_checked_too():
    m, body, h = long_open(LONG[4:])                  # 3 long: no length gate
    enemy_head(m, 5, 4, length=2)
    enemy_head(m, 7, 4, length=2, did=8)
    assert fallback_dir(m, body, h, 1, N, pol=NORMAL) == SPLIT


def test_enemy_body_or_old_sighting_is_not_a_head_threat():
    m, body, h = long_open()
    enemy_head(m, 5, 4, is_head=0)
    enemy_head(m, 7, 4, now=0, did=8)
    assert fallback_dir(m, body, h, 1, N, pol=NORMAL) == N


def pocket_beside_head(unseen_end=False):
    """20 x 20, head (5, 5) facing north, 7 long, body straight south. North (5, 4) is in an
    open area, rows 0..4, with an enemy head on (4, 4) next to it. East is a 2-tile dead end
    (6, 5), (7, 5), kelp on its north side, its far edge left unseen if unseen_end. West is
    kelp."""
    m = blank(20, 20)
    body_xy = [(5, 11 - i) for i in range(7)]
    open_xy = body_xy + [(6, 5), (7, 5)] + [(x, y) for x in range(12) for y in range(5)]
    carve(m, open_xy, unseen=[(7, 5, E)] if unseen_end else [])
    m.set_edge(m.idx(6, 5), N, 2, -1)
    m.set_edge(m.idx(7, 5), N, 2, -1)
    m.my_team = 0
    body = body_at(m, body_xy)
    enemy_head(m, 4, 4)
    return m, body, m.idx(5, 5)


def test_clear_directions_all_certain_traps_split():
    m, body, h = pocket_beside_head()
    safety.clear_cache()
    assert safety.safe_check(m, body, [m.idx(6, 5)], 1, eat=False, pol=NORMAL) == NO_WAY_BACK
    assert fallback_dir(m, body, h, 1, N, pol=NORMAL) == SPLIT
    assert fallback_dir(m, body, h, 1, N, avoid_heads=False, pol=NORMAL) == N     # room up there


def test_clear_unknown_no_path_is_taken_over_a_split():
    m, body, h = pocket_beside_head(unseen_end=True)
    safety.clear_cache()
    assert fallback_dir(m, body, h, 1, N, pol=NORMAL) == E
    assert fallback_dir(m, body, h, 1, N, avoid_heads=False, pol=NORMAL) == N


def test_no_enemy_head_near_keeps_todays_roomiest_trap():
    # like test_fallback_all_unsafe_picks_most_room, 7 long, an enemy head far away
    m = blank(20, 20)
    body_xy = [(10, 7 - i) for i in range(7)]         # head (10, 1) facing north into kelp
    carve(m, [(x, 1) for x in range(5, 14)] + body_xy)   # west: 5 tiles, east: 3
    m.my_team = 0
    body = body_at(m, body_xy)
    enemy_head(m, 0, 15)
    h = m.idx(10, 1)
    safety.clear_cache()
    assert fallback_dir(m, body, h, 1, N, pol=NORMAL) == W
    assert fallback_dir(m, body, h, 1, N, avoid_heads=False, pol=NORMAL) == W


def test_unlinked_portal_is_taken_when_nothing_clear_was_checked():
    m, body, h = long_open()
    enemy_head(m, 5, 4)                               # N and W next to a head
    m.set_edge(h, E, 3, 7)                            # E: a portal with an unknown exit
    assert fallback_dir(m, body, h, 1, N, pol=NORMAL) == E


def test_unlinked_portal_beats_a_split_when_a_checked_direction_is_a_trap():
    # next to an enemy head, a portal step (landing unknown, not a certain trap) beats splitting
    m, body, h = pocket_beside_head()
    m.set_edge(h, W, 3, 7)                            # W: a portal with an unknown exit
    safety.clear_cache()
    assert fallback_dir(m, body, h, 1, N, pol=NORMAL) == W


def test_enemy_heads_and_no_legal_direction_is_minus_one():
    m, body, h = long_open()
    enemy_head(m, 5, 4)
    for d in (N, E, W):
        m.set_edge(h, d, 2, -1)
    assert fallback_dir(m, body, h, 1, N, pol=NORMAL) == -1
    assert fallback_dir(m, body, -1, 1, N, pol=NORMAL) == -1


def test_first_turn_dir_edge_cases():
    from fallback import first_turn_dir
    from mapping import Map
    m = Map(8, 8)
    m.last_seen = [1] * m.n
    assert first_turn_dir(m, [], -1, 1, 0, pol=NORMAL) == -1
    h = m.idx(3, 3)
    for d in range(4):
        m.set_edge(h, d, 2, -1)                  # boxed in by kelp
    assert first_turn_dir(m, [h], h, 1, 0, pol=NORMAL) == -1     # no legal step
