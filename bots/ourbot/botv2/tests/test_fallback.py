import hyperparameters
import safety
from decisions import fallback_dir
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
    assert fallback_dir(m, body_at(m, UP_TO_POCKET), m.idx(6, 6), 1, N) == N


def test_fallback_turns_away_from_kelp_pocket():
    m = kelp_pocket(see_all(blank()))
    assert fallback_dir(m, body_at(m, MOUTH), m.idx(6, 4), 1, N) in (E, W)


def test_fallback_turns_away_from_enemy_pocket():
    m = see_all(blank())
    for x, y in [(5, 1), (5, 2), (5, 3), (7, 1), (7, 2), (7, 3), (6, 0)]:
        m.occ[m.idx(x, y)] = pack_occ(1, 0, 0, 9)
    assert fallback_dir(m, body_at(m, MOUTH), m.idx(6, 4), 1, N) in (E, W)


def test_fallback_no_safe_step():
    m = see_all(blank())
    h = m.idx(6, 6)
    for d in range(4):
        m.set_edge(h, d, 2, -1)
    assert fallback_dir(m, body_at(m, UP_TO_POCKET), h, 1, N) == -1
    assert fallback_dir(m, [], -1, 1, N) == -1


def test_fallback_without_body_takes_first_safe():
    m = see_all(blank())
    m.set_edge(m.idx(6, 6), N, 2, -1)
    assert fallback_dir(m, [], m.idx(6, 6), 1, N) == E


def test_fallback_all_unsafe_picks_most_room():
    m = blank()
    # head at (5, 5) facing north; west leads to a 2-tile pocket, east to a 4-tile pocket
    carve(m, [(3, 5), (4, 5), (5, 5), (6, 5), (7, 5), (8, 5), (9, 5), (5, 6), (5, 7)])
    body = body_at(m, [(5, 7), (5, 6), (5, 5)])
    assert fallback_dir(m, body, m.idx(5, 5), 1, N) == E


def test_fallback_nothing_passes_picks_roomiest_under_room_tiles(monkeypatch):
    monkeypatch.setattr(hyperparameters, "ROOM_TILES", 100)
    # 1-wide corridor y=1, x=0..130, head (90, 1) facing north into kelp, body from the south.
    # West: 90 tiles, east: 40; both dead ends under ROOM_TILES, so both fail.
    m = blank(150, 5)
    carve(m, [(x, 1) for x in range(131)] + [(90, 2), (90, 3)])
    body = body_at(m, [(90, 3), (90, 2), (90, 1)])
    h = m.idx(90, 1)
    safety.clear_cache()
    for d in (E, W):
        code, room = safety._safety(m, body, [m.nbr[h * 4 + d]], 1, eat=False)
        assert code == NO_WAY_BACK and room < hyperparameters.ROOM_TILES
    assert fallback_dir(m, body, h, 1, N) == W               # heading order would try E first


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
    monkeypatch.setattr(hyperparameters, "ROOM_TILES", 100)
    m, body, h = junction(west=8, east=10, unseen_end="W")   # east first in order, more tiles
    safety.clear_cache()
    assert fallback_dir(m, body, h, 1, N) == W


def test_fallback_takes_later_room_over_earlier_unknown(monkeypatch):
    monkeypatch.setattr(hyperparameters, "ROOM_TILES", 9)
    m, body, h = junction(west=10, east=8, unseen_end="E")   # east: 7 tiles then fog; west: 9
    safety.clear_cache()
    assert fallback_dir(m, body, h, 1, N) == W
