"""splitting.decide: rules 0/1, rule E, legality (specs docs/specs/2026-10-02-splitting.md, 2026-10-03-split-rule-v2.md)."""
import pytest

import enemy_length
import pathfinding
import safety
import splitting
from conftest import FakeCt
from mapping import Map
from policy import NORMAL, QUEEN
from selfbody import SelfBody


@pytest.fixture(autouse=True)
def fresh():
    safety.clear_cache()
    pathfinding.clear_cache()
    enemy_length.enemies.table.clear()
    yield


def setup(body_xys, now, pearls=(), w=20, h=20, dragon_id=5):
    """A normal dragon (head first body_xys), no spawn tiles, pearls placed before the first look."""
    ct = FakeCt(w, h, head=body_xys[0], pearl_time=-1, dragon_id=dragon_id)
    ct.set_body(body_xys)
    ct.pearls.update(pearls)
    m = Map(w, h)
    body = SelfBody()
    m.update(ct, now)
    body.update(ct, m)
    return ct, m, body


STRAIGHT4 = [(10, 10), (10, 11), (10, 12), (10, 13)]
# length 5 coiled so the tail (12, 10) is in view, two east of the head
COIL5 = [(10, 10), (10, 11), (11, 11), (12, 11), (12, 10)]


def test_queen_splits_by_the_same_rules_as_a_normal_dragon():
    # spec docs/specs/2026-10-02-queen-split.md: decide() gives the queen the same k as NORMAL;
    # spec 2026-10-03-split-rule-v2.md: at any round (her round-75 cutoff lives in queen_turn)
    long7 = [(10, 10 + i) for i in range(7)]
    long8 = [(10, 10 + i) for i in range(8)]
    cases = [(STRAIGHT4, 10, ()), (STRAIGHT4[:3], 10, ()), (long7, 100, ()), (long7, 350, ()),
             (COIL5, 100, ()), (COIL5, 100, {(13, 10)}), (long8, 10, {(10, 9), (10, 8)}),
             (STRAIGHT4, 75, ()), (STRAIGHT4, 200, ()), (STRAIGHT4, 349, ())]
    for xys, now, pearls in cases:
        got = []
        for pol, dragon_id in ((NORMAL, 5), (QUEEN, 0)):
            safety.clear_cache()
            pathfinding.clear_cache()
            ct, m, body = setup(xys, now, pearls, dragon_id=dragon_id)
            got.append(splitting.decide(ct, m, body, now, pol=pol))
        assert got[0] == got[1], (xys, now, pearls, got)
    ct, m, body = setup(STRAIGHT4, 10, dragon_id=0)
    assert splitting.decide(ct, m, body, 10, pol=QUEEN) == 2         # rule 1 at length 4


def test_rule1_split_at_length_4_until_round_350():
    for now in (10, 124, 125, 200, 349):                           # no band at 125 any more (v2)
        safety.clear_cache()
        pathfinding.clear_cache()
        ct, m, body = setup(STRAIGHT4, now)
        assert splitting.decide(ct, m, body, now, pol=NORMAL) == 2, now
    ct, m, body = setup(STRAIGHT4, 350)                            # no splits from round 350
    assert splitting.decide(ct, m, body, 350, pol=NORMAL) == 0
    ct, m, body = setup(STRAIGHT4[:3], 10)                         # length 3: nothing
    assert splitting.decide(ct, m, body, 10, pol=NORMAL) == 0
    ct, m, body = setup(STRAIGHT4[:3], 200)
    assert splitting.decide(ct, m, body, 200, pol=NORMAL) == 0


def test_long_dragon_splits_off_only_2():
    # rule 2 (>= 7) is gone; a long dragon gets rule 1's child of 2 (no tail pearl needed)
    long7 = [(10, 10 + i) for i in range(7)]
    ct, m, body = setup(long7, 200)
    assert splitting.decide(ct, m, body, 200, pol=NORMAL) == 2
    ct, m, body = setup(COIL5, 150)                                # length 5, no pearl: splits now
    assert splitting.decide(ct, m, body, 150, pol=NORMAL) == 2


def test_rule3_helpers_are_gone():
    for name in ("race_child", "tail_nearest", "head_round"):
        assert not hasattr(splitting, name), name


def test_rule_e_eat_first_blocks_the_split():
    long8 = [(10, 10 + i) for i in range(8)]                        # length 8: 2 free steps
    ct, m, body = setup(long8, 10, pearls={(10, 9), (10, 8)})       # head eats 2, the child 0
    assert splitting.decide(ct, m, body, 10, pol=NORMAL) == 0
    ct, m, body = setup(long8, 10, pearls={(10, 9)})                # head eats 1: split
    assert splitting.decide(ct, m, body, 10, pol=NORMAL) == 2


def test_illegal_split_is_not_sent():
    ct, m, body = setup(STRAIGHT4, 10)
    ct.unit_count = ct.unit_limit                                   # the team is full
    assert splitting.decide(ct, m, body, 10, pol=NORMAL) == 0


def test_unknown_tail_still_splits_by_rule1():
    # rule 1 needs no tail; rule E's T is 0 with an unknown tail
    ct, m, body = setup(COIL5, 100, pearls={(13, 10)})
    tiles = [-1] + body.tiles[1:]
    assert splitting.tail_pearls(m, tiles, 100, 2) == 0
    body.tiles = tiles
    assert splitting.decide(ct, m, body, 100, pol=NORMAL) == 2


def test_candidate_sources():
    m = Map(20, 20)
    i = m.idx(3, 3)
    m.pearl[i], m.last_seen[i] = 1, 97                              # seen 3 rounds ago: counts
    assert splitting.is_candidate(m, i, 100, 100)
    m.last_seen[i] = 96                                             # 4 rounds ago: too old
    assert not splitting.is_candidate(m, i, 100, 100)
    m.pearl[i] = 0
    m.next_spawn[i] = 102                                           # spawns by arrival round 102
    assert splitting.is_candidate(m, i, 100, 102)
    assert not splitting.is_candidate(m, i, 100, 101)
    m.next_spawn[i], m.last_seen[i] = 99, 90                        # came due while out of view
    assert splitting.is_candidate(m, i, 100, 100)


def test_tail_pearls_blocked_by_the_parent():
    # the pearl sits on the parent's own body tile: the child can't count it
    ct, m, body = setup(COIL5, 100)
    i = m.idx(11, 11)
    m.pearl[i], m.last_seen[i] = 1, 100
    assert splitting.tail_pearls(m, body.tiles, 100, 2) == 0


def test_head_pearls_counts_a_free_step_sprint():
    long9 = [(10, 10 + i) for i in range(9)]                        # 3 free steps
    ct, m, body = setup(long9, 10, pearls={(10, 9), (10, 7)})
    assert splitting.head_pearls(m, body.tiles, m.idx(10, 10), 10, 9) == 2
