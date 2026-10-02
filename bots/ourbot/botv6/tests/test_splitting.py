"""splitting.decide: rules 0/1/2/3, rule E, child size (spec docs/specs/2026-10-02-splitting.md)."""
import pytest

import enemy_length
import hyperparameters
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
    # spec docs/specs/2026-10-02-queen-split.md: decide() gives the queen the same k as NORMAL
    long7 = [(10, 10 + i) for i in range(7)]
    long8 = [(10, 10 + i) for i in range(8)]
    cases = [(STRAIGHT4, 10, ()), (STRAIGHT4[:3], 10, ()), (long7, 100, ()), (long7, 350, ()),
             (COIL5, 100, ()), (COIL5, 100, {(13, 10)}), (long8, 10, {(10, 9), (10, 8)})]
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


def test_rule1_early_split_at_length_4():
    ct, m, body = setup(STRAIGHT4, 10)
    assert splitting.decide(ct, m, body, 10, pol=NORMAL) == 2
    ct, m, body = setup(STRAIGHT4[:3], 10)                         # length 3: nothing
    assert splitting.decide(ct, m, body, 10, pol=NORMAL) == 0
    ct, m, body = setup(STRAIGHT4, 124)                            # last round of rule 1 (issue #18)
    assert splitting.decide(ct, m, body, 124, pol=NORMAL) == 2
    ct, m, body = setup(STRAIGHT4, 125)                            # rule 1 off: length 4, no tail pearl
    assert splitting.decide(ct, m, body, 125, pol=NORMAL) == 0


def test_rule2_from_length_7_until_round_350():
    long7 = [(10, 10 + i) for i in range(7)]
    ct, m, body = setup(long7, 150)
    assert splitting.decide(ct, m, body, 150, pol=NORMAL) == 2
    ct, m, body = setup(long7, 350)                                 # no splits from round 350
    assert splitting.decide(ct, m, body, 350, pol=NORMAL) == 0


def test_rule3_needs_a_tail_pearl():
    ct, m, body = setup(COIL5, 150)                                 # length 5, round 150, no pearl
    assert splitting.decide(ct, m, body, 150, pol=NORMAL) == 0


def test_rule3_tail_wins_the_race():
    # pearl east of the tail: the child eats it this round; the head needs 5 steps (2 free a turn)
    ct, m, body = setup(COIL5, 150, pearls={(13, 10)})
    assert splitting.decide(ct, m, body, 150, pol=NORMAL) == 2


def test_rule3_tie_goes_to_the_head():
    # pearl next to both the head and the tail: both eat it this round
    body5 = [(11, 10), (11, 11), (12, 11), (13, 11), (13, 10)]      # head (11,10), tail (13,10)
    ct, m, body = setup(body5, 100, pearls={(12, 10)})
    assert splitting.race_child(m, body.tiles, m.idx(11, 10), 100, 5) == 0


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


def test_unknown_tail_gives_no_rule3_split():
    ct, m, body = setup(COIL5, 100, pearls={(13, 10)})
    tiles = [-1] + body.tiles[1:]
    assert splitting.race_child(m, tiles, m.idx(10, 10), 100, 5) == 0
    assert splitting.tail_pearls(m, tiles, 100, 2) == 0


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


def test_longer_child_when_only_a_sprint_wins(monkeypatch):
    # SPLIT_MIN_LEN raised to 9: length 8 is in rule 3's band. The pearl is 2 steps from the tail;
    # a child of 2-4 (1 free step) eats it next round, a tie with the head; 5 (2 free steps) wins.
    monkeypatch.setattr(hyperparameters, "SPLIT_MIN_LEN", 9)
    body8 = [(10, 10), (10, 11), (10, 12), (11, 12), (12, 12), (12, 11), (12, 10), (12, 9)]
    ct, m, body = setup(body8, 100, pearls={(12, 7)})
    monkeypatch.setattr(splitting, "head_round", lambda m_, head, c, now, length: now + 1)
    assert splitting.race_child(m, body.tiles, m.idx(10, 10), 100, 8) == 5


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
