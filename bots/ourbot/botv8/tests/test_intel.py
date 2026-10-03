"""intel.board: what a dragon remembers from sonar and what it sends (spec docs/specs/2026-10-02-sonar.md §2, §3)."""
import pytest

import actions
import communication as comm
import hyperparameters as hp
import intel
import pathfinding
import safety
from conftest import FakeCt
from helper import Direction, Team
from mapping import Map
from policy import NORMAL, QUEEN
from selfbody import SelfBody

W = H = 30
BODY3 = [(10, 10), (10, 11), (10, 12)]       # head (10, 10) facing north
END = 450                                    # inside the last MERGE_ROUNDS rounds


@pytest.fixture(autouse=True)
def fresh():
    actions.take()
    safety.clear_cache()
    pathfinding.clear_cache()
    yield


def enemies(xys, rnd, q=(25, 2), qrnd=None):
    """An ENEMIES word: enemy heads xys seen in round rnd, queen part q true in round qrnd (default rnd)."""
    return comm.encode_enemies(xys, rnd, q[0], q[1], rnd if qrnd is None else qrnd)


def setup(now, dragon_id=5, body_xys=BODY3, sonar=(), allies=(), enemies=(), team=Team.A):
    """A dragon of team `team` (A unless given); allies / enemies: [(xys head first, id)]."""
    other = Team.B if team == Team.A else Team.A
    ct = FakeCt(W, H, head=body_xys[0], pearl_time=-1, dragon_id=dragon_id, team=team)
    ct.set_body(body_xys)
    for xys, did in allies:
        ct.place(xys, did, team)
    for xys, did in enemies:
        ct.place(xys, did, other)
    ct.sonar_in = list(sonar)
    m = Map(W, H)
    body = SelfBody()
    m.update(ct, now)
    body.update(ct, m)
    return ct, m, body


def update(now, pol=NORMAL, **kw):
    ct, m, body = setup(now, dragon_id=0 if pol is QUEEN else 5, **kw)
    intel.board.update(ct, m, now, pol)
    return ct, m, body


def sent_words(ct):
    """The decoded words sent this turn, checking each went out in all four directions."""
    words = [(s.split()[1], int(s.split()[2])) for s in ct.sent if s.startswith("SONAR")]
    if not words:
        return None
    assert [d for d, _ in words] == ["N", "E", "S", "W"]
    assert len({w for _, w in words}) == 1
    return comm.decode(words[0][1])


def send(ct, m, body, now, pol=NORMAL):
    actions.move(ct, Direction.NORTH)          # head after the move: (10, 9)
    body.predict(ct, m)
    ct.sent.clear()
    intel.board.send(ct, m, body, now, pol)
    return sent_words(ct)


# --- receiving: the queen's position ---

def test_heard_queen_pos_is_stored_with_its_round():
    update(100, sonar=[comm.encode_queen(20, 21, 99)])
    assert intel.board.queen == (20, 21, 99)
    assert intel.board.queen_xy(100) == (20, 21)


def test_age_wraps_round_mod_4():
    update(4, sonar=[comm.encode_queen(1, 2, 3)])                # r4 3 heard at round 4: age 1
    assert intel.board.queen == (1, 2, 3)
    intel.board.reset()
    update(5, sonar=[comm.encode_queen(1, 2, 3)])                # age 2: still usable
    assert intel.board.queen == (1, 2, 3)
    intel.board.reset()
    update(102, sonar=[comm.encode_queen(1, 2, 99)])             # r4 3 at round 102 (r4 2): age 3
    assert intel.board.queen is None


def test_a_round_before_0_is_dropped():
    update(1, sonar=[comm.encode_queen(1, 2, 3)])                # age 2 would be round -1
    assert intel.board.queen is None


def test_heard_position_expires_after_queen_pos_max_age():
    update(100, sonar=[comm.encode_queen(20, 21, 100)])
    assert intel.board.queen_xy(100 + hp.QUEEN_POS_MAX_AGE) == (20, 21)
    assert intel.board.queen_xy(101 + hp.QUEEN_POS_MAX_AGE) is None
    assert intel.board.queen is None


def test_queen_seen_in_view_beats_an_older_heard_one():
    update(100, sonar=[comm.encode_queen(20, 21, 99)], allies=[([(12, 9), (12, 10)], 0)])
    assert intel.board.queen == (12, 9, 100)


def test_seen_queen_wins_a_tie_with_a_heard_one():
    update(100, sonar=[comm.encode_queen(20, 21, 100)], allies=[([(12, 9), (12, 10)], 0)])
    assert intel.board.queen == (12, 9, 100)


def test_an_ally_that_is_not_the_queen_is_not_taken_for_her():
    update(100, allies=[([(12, 9), (12, 10)], 6)])
    assert intel.board.queen is None


def test_team_b_sees_its_queen_with_id_0():
    """Ladder: team B can hold id 0 (spec 2026-10-02-queen-id.md §5.1)."""
    ct, m, body = update(100, team=Team.B, allies=[([(12, 8), (12, 9)], 0)])
    assert intel.board.queen == (12, 8, 100)
    assert m.reserved == {m.idx(12, 7), m.idx(13, 8), m.idx(12, 9), m.idx(11, 8)}


@pytest.mark.parametrize("eid", [0, 1])
def test_an_enemy_queen_head_is_not_taken_for_ours(eid):
    """Spec 2026-10-02-queen-id.md §5.2: an enemy head with id 0 or 1 is never our queen."""
    ct, m, body = update(100, enemies=[([(12, 8), (12, 9)], eid)])
    assert intel.board.queen is None
    assert m.reserved == set()


def test_newest_heard_round_wins_and_the_stored_one_counts():
    update(100, sonar=[comm.encode_queen(1, 1, 98), comm.encode_queen(2, 2, 100), comm.encode_queen(3, 3, 99)])
    assert intel.board.queen == (2, 2, 100)
    update(101, sonar=[comm.encode_queen(4, 4, 99)])            # older than the stored one: kept
    assert intel.board.queen == (2, 2, 100)


def test_the_queen_ignores_queen_pos_and_a_normal_dragon_ignores_enemies():
    update(100, pol=QUEEN, sonar=[comm.encode_queen(20, 21, 100)])
    assert intel.board.queen is None and intel.board.merge_msgs == []
    update(100, sonar=[enemies([(20, 20)], 100)])
    assert intel.board.reported == []


def test_positions_off_the_map_are_dropped():
    update(100, sonar=[comm.encode_queen(40, 2, 100)])           # x >= W
    assert intel.board.queen is None


def test_normal_adopts_the_queen_part_of_enemies_up_to_age_2():
    for qrnd in (100, 99, 98):                                   # ages 0, 1, 2
        intel.board.reset()
        update(100, sonar=[enemies([(3, 3)], 100, q=(20, 21), qrnd=qrnd)])
        assert intel.board.queen == (20, 21, qrnd)
        assert intel.board.reported == []                        # the enemy slots stay ignored
    intel.board.reset()
    update(100, sonar=[enemies([(3, 3)], 100, q=(20, 21), qrnd=97)])   # age 3: no information
    assert intel.board.queen is None


def test_enemies_queen_part_and_queen_pos_newest_round_wins():
    update(100, sonar=[comm.encode_queen(1, 1, 99), enemies([(3, 3)], 100, q=(2, 2), qrnd=100)])
    assert intel.board.queen == (2, 2, 100)
    intel.board.reset()
    update(100, sonar=[enemies([(3, 3)], 100, q=(2, 2), qrnd=98), comm.encode_queen(1, 1, 99)])
    assert intel.board.queen == (1, 1, 99)
    update(101, sonar=[enemies([(3, 3)], 101, q=(4, 4), qrnd=98)])    # older than the stored one: kept
    assert intel.board.queen == (1, 1, 99)


def test_enemies_queen_part_never_goes_into_merge_msgs():
    update(END, sonar=[enemies([(3, 3)], END, q=(20, 21), qrnd=END)])
    assert intel.board.merge_msgs == []
    assert intel.board.queen == (20, 21, END)


def test_off_map_queen_part_is_dropped_and_off_map_slots_alone_are_dropped():
    update(100, sonar=[enemies([(3, 3)], 100, q=(40, 2))])        # queen x >= W
    assert intel.board.queen is None
    update(100, sonar=[enemies([(40, 3)], 100, q=(20, 21))])      # an off-map slot: queen part still used
    assert intel.board.queen == (20, 21, 100)


# --- receiving: enemy reports (the queen) ---

def test_the_queen_ignores_the_queen_part_and_uses_the_enemy_slots():
    update(100, pol=QUEEN, sonar=[enemies([(20, 20), (22, 22)], 100, q=(25, 25), qrnd=100)])
    assert intel.board.queen is None and intel.board.merge_msgs == []
    assert intel.board.reported == [20 * W + 20, 22 * W + 22]
    update(100, pol=QUEEN, sonar=[enemies([(20, 20)], 100, q=(25, 25), qrnd=97)])   # queen part age 3: slots still used
    assert intel.board.reported == [20 * W + 20]


def test_the_queen_uses_enemy_slots_when_the_queen_part_is_off_map():
    update(100, pol=QUEEN, sonar=[enemies([(20, 20), (40, 1)], 100, q=(63, 63))])
    assert intel.board.reported == [20 * W + 20]

def test_queen_keeps_reports_up_to_age_1_each_tile_once():
    words = [enemies([(20, 20), (21, 20)], 100), enemies([(21, 20), (1, 25)], 99),
             enemies([(5, 25)], 98)]                             # age 2: dropped
    update(100, pol=QUEEN, sonar=words)
    assert intel.board.reported == [20 * W + 20, 20 * W + 21, 25 * W + 1]


def test_reports_inside_the_queens_view_are_dropped():
    words = [enemies([(13, 13), (14, 10), (7, 7)], 100), enemies([(10, 6)], 100)]
    update(100, pol=QUEEN, sonar=words)                          # her head (10, 10)
    assert intel.board.reported == [10 * W + 14, 6 * W + 10]


def test_reports_are_rebuilt_each_turn():
    update(100, pol=QUEEN, sonar=[enemies([(20, 20)], 100)])
    assert intel.board.reported
    update(101, pol=QUEEN)
    assert intel.board.reported == []


# --- receiving: merge messages ---

def test_own_status_echo_is_dropped_from_merge_msgs():
    update(END, sonar=[comm.encode_status(10, 10, 3), comm.encode_status(15, 15, 9)])
    assert intel.board.merge_msgs == [(15, 15, 9)]


def test_queen_pos_of_age_0_is_a_max_length_merge_msg():
    update(END, sonar=[comm.encode_queen(20, 21, END), comm.encode_queen(5, 5, END - 1),
                       comm.encode_status(15, 15, 9)])
    assert intel.board.merge_msgs == [(20, 21, comm.MAX_LENGTH), (15, 15, 9)]


def test_garbage_words_are_ignored():
    update(100, sonar=[0, 12345, (1 << 64) - 1])
    assert intel.board.merge_msgs == [] and intel.board.queen is None


# --- sending ---

def test_queen_sends_her_head_after_the_move_with_round_now():
    ct, m, body = update(100, pol=QUEEN)
    assert send(ct, m, body, 100, QUEEN) == (comm.TYPE_QUEEN_POS, 10, 9, 100 % 4)


def test_queen_sends_queen_pos_in_the_endgame_too():
    ct, m, body = update(END, pol=QUEEN)
    assert send(ct, m, body, END, QUEEN) == (comm.TYPE_QUEEN_POS, 10, 9, END % 4)


def test_normal_sends_status_in_the_endgame_even_with_enemies_near_the_queen():
    ct, m, body = update(END, sonar=[comm.encode_queen(12, 12, END)], enemies=[([(13, 13), (14, 13)], 9)])
    assert send(ct, m, body, END) == (comm.TYPE_STATUS, 10, 9, 3)


def test_normal_sends_the_closest_3_enemy_heads_and_the_queen_over_a_relay():
    queen = comm.encode_queen(10, 7, 100)
    enemies = [([(13, 13), (13, 14)], 9),          # cheb 6 from the queen: outside the box
               ([(12, 7), (12, 8)], 11),           # cheb 2, manh 2
               ([(7, 9), (6, 9)], 13),             # cheb 3, manh 5
               ([(9, 8), (8, 8)], 15),             # cheb 1, manh 2
               ([(11, 8), (11, 9)], 17),           # cheb 1, manh 2: same as (9, 8), higher tile index
               ([(13, 10), (13, 11)], 19)]         # cheb 3, manh 6: fifth, left out
    ct, m, body = update(100, sonar=[queen], enemies=enemies)
    assert send(ct, m, body, 100) == (comm.TYPE_ENEMIES, [(9, 8), (11, 8), (12, 7)], 0, 10, 7, 0)


def test_enemies_word_carries_the_stored_queen_position_and_its_round():
    ct, m, body = update(101, sonar=[comm.encode_queen(10, 7, 99)], enemies=[([(12, 7), (12, 8)], 11)])
    assert send(ct, m, body, 101) == (comm.TYPE_ENEMIES, [(12, 7)], 101 % 4, 10, 7, 99 % 4)


def test_enemy_bodies_are_not_reported():
    ct, m, body = update(100, sonar=[comm.encode_queen(10, 7, 100)])
    ct.place([(25, 25), (12, 7)], 9, Team.B, facings={(25, 25): Direction.NORTH, (12, 7): Direction.NORTH})
    m.update(ct, 100)
    assert intel.board.enemies_near_queen(m, (10, 7), 100) == []


def test_relay_carries_the_stored_round():
    ct, m, body = update(101, sonar=[comm.encode_queen(20, 21, 99)])
    assert send(ct, m, body, 101) == (comm.TYPE_QUEEN_POS, 20, 21, 99 % 4)


def test_nothing_sent_when_nothing_is_known():
    ct, m, body = update(100)
    assert send(ct, m, body, 100) is None


def test_endgame_with_unknown_head_falls_through_to_the_relay():
    ct, m, body = update(END, sonar=[comm.encode_queen(20, 21, END)])
    body.predicted = None
    intel.board.send(ct, m, body, END, NORMAL)
    assert sent_words(ct) == (comm.TYPE_QUEEN_POS, 20, 21, END % 4)


# --- distress (spec docs/specs/2026-10-02-distress.md §2) ---

def test_named_normal_dragon_is_doomed():
    update(100, sonar=[comm.encode_distress([7, 5])])            # we are id 5
    assert intel.board.doomed


def test_a_distress_naming_others_dooms_nobody():
    update(100, sonar=[comm.encode_distress([7, 9])])
    assert not intel.board.doomed


def test_the_queen_ignores_distress():
    update(100, pol=QUEEN, sonar=[comm.encode_distress([0])])     # even one naming her id
    assert not intel.board.doomed


def test_doomed_and_distress_are_cleared_each_turn():
    update(100, sonar=[comm.encode_distress([5]), comm.encode_distress([5])])
    assert intel.board.doomed
    intel.board.distress = [9]
    update(101)
    assert not intel.board.doomed and intel.board.distress == []


def test_queen_sends_distress_instead_of_queen_pos():
    ct, m, body = update(100, pol=QUEEN)
    intel.board.distress = [7, 9]
    assert send(ct, m, body, 100, QUEEN) == (comm.TYPE_DISTRESS, [7, 9])


def test_call_distress_names_friendly_neighbours_seen_now_in_nesw_order():
    # queen (id 0) head (10, 10) facing north, neck south; ally 9 west, ally 7 north, enemy 11 east
    ct, m, body = update(100, pol=QUEEN, allies=[([(9, 10), (8, 10)], 9), ([(10, 9), (10, 8)], 7)],
                         enemies=[([(11, 10), (12, 10)], 11)])
    intel.board.call_distress(ct, m, m.idx(10, 10), 100)
    assert intel.board.distress == [7, 9]


def test_call_distress_skips_enemies_her_own_body_and_old_sightings():
    ct, m, body = update(100, pol=QUEEN, allies=[([(9, 10), (8, 10)], 9)],
                         enemies=[([(11, 10), (12, 10)], 11)])
    m.last_seen[m.idx(9, 10)] = 99                               # the ally was seen last round
    intel.board.call_distress(ct, m, m.idx(10, 10), 100)
    assert intel.board.distress == []
    intel.board.call_distress(ct, m, -1, 100)                    # head unknown
    assert intel.board.distress == []


def test_call_distress_names_a_dragon_once():
    # one ally wrapped round her head: its body on two of her neighbours
    ct, m, body = update(100, pol=QUEEN, allies=[([(11, 9), (10, 9), (9, 9), (9, 10)], 9)])
    intel.board.call_distress(ct, m, m.idx(10, 10), 100)
    assert intel.board.distress == [9]


# --- pearl claims: receiving (spec docs/specs/2026-10-02-pearl-claims.md §4) ---

def test_a_heard_claim_blacklists_the_tile_this_round_and_the_next():
    update(100, sonar=[comm.encode_claim(4, 5)])
    assert intel.claimed == {5 * W + 4: 100 + hp.PEARL_CLAIM_ROUNDS - 1}
    assert intel.claimed == {5 * W + 4: 101}


def test_a_repeated_claim_extends_and_never_shortens():
    update(100, sonar=[comm.encode_claim(4, 5)])
    update(101, sonar=[comm.encode_claim(4, 5)])
    assert intel.claimed == {5 * W + 4: 102}
    intel.claimed[5 * W + 4] = 110
    update(102, sonar=[comm.encode_claim(4, 5)])
    assert intel.claimed == {5 * W + 4: 110}


def test_several_claims_in_one_turn_are_all_kept():
    update(100, sonar=[comm.encode_claim(4, 5), comm.encode_queen_claim(20, 21, 100, 6, 7)])
    assert intel.claimed == {5 * W + 4: 101, 7 * W + 6: 101}


def test_an_off_map_claim_is_dropped():
    update(100, sonar=[comm.encode_claim(40, 5), comm.encode_claim(4, 30),
                       comm.encode_queen_claim(20, 21, 100, 63, 1)])
    assert intel.claimed == {}
    assert intel.board.queen == (20, 21, 100)                   # an off-map claim part leaves the queen part usable


def test_a_claim_for_our_last_claim_is_ignored():
    intel.board.claim = 5 * W + 4                               # what we claimed last turn
    update(100, sonar=[comm.encode_claim(4, 5), comm.encode_queen_claim(20, 21, 100, 4, 5),
                       comm.encode_claim(6, 7)])
    assert intel.claimed == {7 * W + 6: 101}
    assert intel.board.last_claim == 5 * W + 4 and intel.board.claim == -1


def test_claim_rolls_over_into_last_claim_every_update():
    intel.board.claim = 77
    update(100)
    assert (intel.board.last_claim, intel.board.claim) == (77, -1)
    update(101)
    assert (intel.board.last_claim, intel.board.claim) == (-1, -1)
    update(102, sonar=[comm.encode_claim(17, 2)])               # last_claim -1: 77 was two turns ago
    assert intel.claimed == {77: 103}


def test_the_queen_ignores_claims():
    update(100, pol=QUEEN, sonar=[comm.encode_claim(4, 5), comm.encode_queen_claim(20, 21, 100, 6, 7)])
    assert intel.claimed == {}
    assert intel.board.queen is None and intel.board.merge_msgs == []


@pytest.mark.parametrize("age", [0, 1, 2, 3])
def test_queen_claim_queen_part_is_exactly_a_queen_pos(age):
    now = END                                                    # merge_msgs too
    update(now, sonar=[comm.encode_queen(20, 21, now - age), comm.encode_status(15, 15, 9)])
    want = (intel.board.queen, intel.board.merge_msgs)
    intel.board.reset()
    update(now, sonar=[comm.encode_queen_claim(20, 21, now - age, 4, 5), comm.encode_status(15, 15, 9)])
    assert (intel.board.queen, intel.board.merge_msgs) == want
    assert intel.claimed == {5 * W + 4: now + 1}


def test_queen_claim_queen_part_off_map_or_before_round_0_is_dropped():
    update(100, sonar=[comm.encode_queen_claim(40, 2, 100, 4, 5)])
    assert intel.board.queen is None and intel.claimed == {5 * W + 4: 101}
    intel.claimed.clear()
    update(1, sonar=[comm.encode_queen_claim(1, 2, 3, 4, 5)])     # age 2 would be round -1
    assert intel.board.queen is None and intel.claimed == {5 * W + 4: 2}


def test_a_target_word_is_not_read_as_a_claim():
    update(END, sonar=[comm.encode_target(4, 5, 9, END)])
    assert intel.claimed == {}
    assert intel.board.queen is None and intel.board.merge_msgs == []
    assert intel.board.relay_msgs == [(4, 5, 9, END)]


def test_claims_switched_off_drop_type_5_and_6_whole(monkeypatch):
    monkeypatch.setattr(hp, "PEARL_CLAIMS", False)
    update(100, sonar=[comm.encode_claim(4, 5), comm.encode_queen_claim(20, 21, 100, 6, 7)])
    assert intel.claimed == {}
    assert intel.board.queen is None and intel.board.merge_msgs == []


# --- pearl claims: sending (spec docs/specs/2026-10-02-pearl-claims.md §3) ---

def test_a_claim_alone_sends_pearl_claim():
    ct, m, body = update(100)
    intel.board.claim = m.idx(4, 5)
    assert send(ct, m, body, 100) == (comm.TYPE_PEARL_CLAIM, 4, 5)


def test_a_known_queen_and_a_claim_send_queen_claim_with_her_stored_round():
    ct, m, body = update(101, sonar=[comm.encode_queen(20, 21, 99)])
    intel.board.claim = m.idx(4, 5)
    assert send(ct, m, body, 101) == (comm.TYPE_QUEEN_CLAIM, 20, 21, 99 % 4, 4, 5)


def test_a_known_queen_without_a_claim_still_sends_queen_pos():
    ct, m, body = update(101, sonar=[comm.encode_queen(20, 21, 99)])
    assert intel.board.claim == -1
    assert send(ct, m, body, 101) == (comm.TYPE_QUEEN_POS, 20, 21, 99 % 4)


def test_enemies_near_the_queen_beat_a_claim():
    ct, m, body = update(100, sonar=[comm.encode_queen(10, 7, 100)], enemies=[([(12, 7), (12, 8)], 11)])
    intel.board.claim = m.idx(4, 5)
    assert send(ct, m, body, 100) == (comm.TYPE_ENEMIES, [(12, 7)], 0, 10, 7, 0)


def test_the_endgame_sends_status_not_a_claim():
    ct, m, body = update(END, sonar=[comm.encode_queen(20, 21, END)])
    intel.board.claim = m.idx(4, 5)
    assert send(ct, m, body, END) == (comm.TYPE_STATUS, 10, 9, 3)
    ct, m, body = update(END)
    intel.board.claim = m.idx(4, 5)
    assert send(ct, m, body, END) == (comm.TYPE_STATUS, 10, 9, 3)


def test_endgame_with_unknown_head_falls_through_to_the_claim():
    ct, m, body = update(END)
    intel.board.claim = m.idx(4, 5)
    body.predicted = None
    intel.board.send(ct, m, body, END, NORMAL)
    assert sent_words(ct) == (comm.TYPE_PEARL_CLAIM, 4, 5)


def test_the_queens_word_ignores_a_claim():
    ct, m, body = update(100, pol=QUEEN)
    intel.board.claim = m.idx(4, 5)                              # can't happen; her branch never reads it
    assert send(ct, m, body, 100, QUEEN) == (comm.TYPE_QUEEN_POS, 10, 9, 100 % 4)


# --- merge relays: receiving (spec docs/specs/2026-10-03-merge-v2.md §2) ---

def test_a_heard_target_goes_into_relay_msgs_with_its_sighting_round():
    update(END, sonar=[comm.encode_target(20, 21, 50, END - 3), comm.encode_status(15, 15, 9)])
    assert intel.board.relay_msgs == [(20, 21, 50, END - 3)]
    assert intel.board.merge_msgs == [(15, 15, 9)]                # a relay is never a merge msg (walk only)


def test_a_target_older_than_max_age_is_dropped():
    age = hp.MERGE_TARGET_MAX_AGE
    update(END, sonar=[comm.encode_target(20, 21, 50, END - age), comm.encode_target(1, 2, 50, END - age - 1)])
    assert intel.board.relay_msgs == [(20, 21, 50, END - age)]
    update(END, sonar=[comm.encode_target(20, 21, 50, END + 3)])   # r16 wraps: age 13
    assert intel.board.relay_msgs == []


def test_a_target_off_the_map_or_before_round_0_is_dropped():
    update(END, sonar=[comm.encode_target(40, 2, 50, END), comm.encode_target(2, 40, 50, END)])
    assert intel.board.relay_msgs == []
    update(2, sonar=[comm.encode_target(1, 2, 50, 15)])              # age 3 would be round -1
    assert intel.board.relay_msgs == []


def test_relay_msgs_are_rebuilt_each_turn():
    update(END, sonar=[comm.encode_target(20, 21, 50, END)])
    update(END + 1)
    assert intel.board.relay_msgs == []


def test_the_queen_ignores_target_words():
    update(END, pol=QUEEN, sonar=[comm.encode_target(4, 5, 9, END)])
    assert intel.board.relay_msgs == [] and intel.board.merge_msgs == [] and intel.claimed == {}


def test_relay_switched_off_drops_target_words(monkeypatch):
    monkeypatch.setattr(hp, "MERGE_RELAY", False)
    update(END, sonar=[comm.encode_target(4, 5, 9, END)])
    assert intel.board.relay_msgs == [] and intel.board.merge_msgs == [] and intel.claimed == {}


# --- merge relays: sending (spec docs/specs/2026-10-03-merge-v2.md §2) ---

def test_a_walker_sends_its_target_with_the_original_sighting_round():
    ct, m, body = update(END)
    comm.merge_target.best = (20, 21, 50, END - 3)
    assert send(ct, m, body, END) == (comm.TYPE_TARGET, 20, 21, 50, (END - 3) % 16)


def test_a_walker_relays_the_queen_as_max_length():
    ct, m, body = update(END, sonar=[comm.encode_queen(20, 21, END)])
    comm.merge_target.hear(intel.board.merge_msgs, END, 3, intel.board.relay_msgs)
    assert send(ct, m, body, END) == (comm.TYPE_TARGET, 20, 21, comm.MAX_LENGTH, END % 16)


def test_a_walker_sends_target_even_with_its_head_unknown():
    ct, m, body = update(END)
    comm.merge_target.best = (20, 21, 50, END)
    body.predicted = None
    intel.board.send(ct, m, body, END, NORMAL)
    assert sent_words(ct) == (comm.TYPE_TARGET, 20, 21, 50, END % 16)


def test_a_walker_sends_target_not_its_claim():
    ct, m, body = update(END)
    comm.merge_target.best = (20, 21, 50, END)
    intel.board.claim = m.idx(4, 5)
    assert send(ct, m, body, END) == (comm.TYPE_TARGET, 20, 21, 50, END % 16)


def test_no_valid_target_sends_status():
    ct, m, body = update(END)
    comm.merge_target.best = (20, 21, 3, END)                      # not longer than us (length 3)
    assert send(ct, m, body, END) == (comm.TYPE_STATUS, 10, 9, 3)
    comm.merge_target.best = (20, 21, 50, END - hp.MERGE_TARGET_MAX_AGE - 1)    # expired
    assert send(ct, m, body, END) == (comm.TYPE_STATUS, 10, 9, 3)


def test_the_queen_sends_queen_pos_or_distress_even_with_a_target():
    ct, m, body = update(END, pol=QUEEN)
    comm.merge_target.best = (20, 21, 50, END)                     # can't happen; her branch never reads it
    assert send(ct, m, body, END, QUEEN) == (comm.TYPE_QUEEN_POS, 10, 9, END % 4)
    intel.board.distress = [7]
    assert send(ct, m, body, END, QUEEN) == (comm.TYPE_DISTRESS, [7])


def test_no_target_relay_before_the_endgame():
    ct, m, body = update(400)
    comm.merge_target.best = (20, 21, 50, 400)
    assert send(ct, m, body, 400) is None
    ct, m, body = update(401, sonar=[comm.encode_queen(20, 21, 400)])
    comm.merge_target.best = (20, 21, 50, 401)
    assert send(ct, m, body, 401) == (comm.TYPE_QUEEN_POS, 20, 21, 400 % 4)


def test_relay_switched_off_a_walker_sends_status(monkeypatch):
    monkeypatch.setattr(hp, "MERGE_RELAY", False)
    ct, m, body = update(END)
    comm.merge_target.best = (20, 21, 50, END)
    assert send(ct, m, body, END) == (comm.TYPE_STATUS, 10, 9, 3)
