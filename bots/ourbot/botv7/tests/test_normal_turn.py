"""normal_turn.execute_turn: attack, defend the queen, pearl or split, explore, fallback (spec 2026-10-02 §5)."""
import pytest

import actions
import attacking
import defendqueen
import enemy_length
import hyperparameters
import normal_turn
import pathfinding
import safety
import splitting
from conftest import FakeCt
from mapping import Map
from selfbody import SelfBody

NOW = 150                                      # past SPLIT_FREE_UNTIL_ROUND (125): split rule 1 is off


@pytest.fixture(autouse=True)
def fresh():
    actions.take()
    safety.clear_cache()
    pathfinding.clear_cache()
    enemy_length.enemies.table.clear()
    normal_turn._first = False                 # an ongoing process unless a test says otherwise
    normal_turn._load_rest()                     # its planning modules, as on any turn but the first
    yield


def setup(body_xys, pearls=(), kelp=(), w=20, h=20):
    ct = FakeCt(w, h, head=body_xys[0], pearl_time=-1, dragon_id=5)
    ct.set_body(body_xys)
    ct.pearls.update(pearls)
    ct.kelp.update(kelp)
    m = Map(w, h)
    body = SelfBody()
    m.update(ct, NOW)
    body.update(ct, m)
    enemy_length.enemies.update(ct, m)
    return ct, m, body


BODY3 = [(10, 10), (10, 11), (10, 12)]       # head (10, 10) facing north


def test_attack_comes_first(monkeypatch):
    monkeypatch.setattr(attacking, "find_attack", lambda *a: [0])
    monkeypatch.setattr(splitting, "decide", lambda *a, **k: 2)
    ct, m, body = setup(BODY3)
    assert normal_turn.execute_turn(ct, m, body, NOW) == "attack"
    assert ct.sent == ["MOVE N"]


def test_defend_queen_before_pearls(monkeypatch):
    monkeypatch.setattr(defendqueen, "defend", lambda *a: True)
    ct, m, body = setup(BODY3, pearls={(10, 9)})
    assert normal_turn.execute_turn(ct, m, body, NOW) == "defendqueen"
    assert ct.sent == []


def test_split_when_splitting_says_so(monkeypatch):
    monkeypatch.setattr(splitting, "decide", lambda *a, **k: 2)
    ct, m, body = setup(BODY3, pearls={(10, 9)})
    assert normal_turn.execute_turn(ct, m, body, NOW) == "split"
    assert ct.sent == ["SPLIT 2"]


def test_pearl_when_no_split():
    ct, m, body = setup(BODY3, pearls={(10, 8)})            # length 3, round 150: no split rule
    assert normal_turn.execute_turn(ct, m, body, NOW) in ("route", "pearl")
    assert ct.sent == ["MOVE N"]


def test_explore_then_fallback(monkeypatch):
    ct, m, body = setup(BODY3)                               # no pearls; unseen tiles beyond the view
    assert normal_turn.execute_turn(ct, m, body, NOW) == "explore"
    monkeypatch.setattr(hyperparameters, "EXPLORE", False)
    ct, m, body = setup(BODY3)
    assert normal_turn.execute_turn(ct, m, body, NOW) == "fallback"


def test_split_childs_first_turn_takes_an_adjacent_pearl():
    normal_turn._first = True
    ct, m, body = setup(BODY3, pearls={(9, 10)})             # pearl west of the head, heading north
    assert normal_turn.execute_turn(ct, m, body, NOW) == "first"
    assert ct.sent == ["MOVE W"]


def test_first_turn_of_the_game_is_cheap_too():
    # round 0 is a process's first turn as well: imports cost ~50M, so no full planning
    normal_turn._first = True
    ct, m, body = setup(BODY3, pearls={(10, 8)})
    assert normal_turn.execute_turn(ct, m, body, 0) == "first"
    assert ct.sent == ["MOVE N"]


def test_trapped_without_a_split_sends_nothing():
    # length 3 boxed in: kelp N, W, E of the head, neck south
    ct, m, body = setup(BODY3, kelp={(10, 10, 0), (10, 10, 1), (10, 10, 3)})
    assert normal_turn.execute_turn(ct, m, body, NOW) == "none"
    assert ct.sent == []


def test_trapped_splits_off_all_but_2_before_dying():
    body5 = [(10, 10), (10, 11), (10, 12), (10, 13), (10, 14)]
    ct, m, body = setup(body5, kelp={(10, 10, 0), (10, 10, 1), (10, 10, 3)})
    assert normal_turn.execute_turn(ct, m, body, NOW) == "split"
    assert ct.sent == ["SPLIT 3"]


def test_first_turn_with_no_legal_step_splits():
    normal_turn._first = True
    body4 = [(10, 10), (10, 11), (10, 12), (10, 13)]
    ct, m, body = setup(body4, kelp={(10, 10, 0), (10, 10, 1), (10, 10, 3)})
    assert normal_turn.execute_turn(ct, m, body, NOW) == "split"
    assert ct.sent == ["SPLIT 2"]


def test_doomed_by_the_queens_distress_sends_nothing(monkeypatch):
    import communication
    import config
    import intel
    monkeypatch.setattr(config, "DEBUG", True)
    normal_turn._first = True                                    # before the first-turn step too
    ct, m, body = setup(BODY3, pearls={(10, 9)})
    ct.sonar_in = [communication.encode_distress([5])]           # setup's dragon is id 5
    intel.board.update(ct, m, NOW, normal_turn.POL)
    assert normal_turn.execute_turn(ct, m, body, NOW) == "distress-die"
    assert ct.sent == []
    assert ct.logs[-1] == f"DISTRESS die {NOW} 5"


# --- attack: the enemy queen (head only), then a definitely-longer enemy, then the chase

from helper import Team  # noqa: E402


def with_enemy(body_xys, enemy_xys, enemy_id, pearls=()):
    ct = FakeCt(20, 20, head=body_xys[0], pearl_time=-1, dragon_id=5)
    ct.set_body(body_xys)
    ct.place(enemy_xys, enemy_id, Team.B)
    ct.pearls.update(pearls)
    m = Map(20, 20)
    body = SelfBody()
    m.update(ct, NOW)
    body.update(ct, m)
    enemy_length.enemies.update(ct, m)
    return ct, m, body


def test_kills_the_enemy_queen_at_any_length():
    # we are team A and the enemy queen is id 1 (the local id order); her head is right in front of ours, and she is longer
    queen = [(10, 9), (10, 8), (10, 7), (10, 6), (10, 5)]
    ct, m, body = with_enemy(BODY3, queen, 1)
    assert normal_turn.execute_turn(ct, m, body, NOW) == "attack-queen"
    assert ct.sent == ["MOVE N"]


def test_kills_the_enemy_queen_with_id_0_too():
    # spec 2026-10-02-queen-id.md §5.3: we are team A, but on the ladder the enemy queen can hold id 0
    queen = [(10, 9), (10, 8), (10, 7), (10, 6), (10, 5)]
    ct, m, body = with_enemy(BODY3, queen, 0)
    assert normal_turn.execute_turn(ct, m, body, NOW) == "attack-queen"
    assert ct.sent == ["MOVE N"]


def test_does_not_attack_an_ordinary_enemy_that_is_not_longer():
    ct, m, body = with_enemy(BODY3, [(10, 9), (10, 8)], 7)       # id 7, length 2: not the queen, not longer
    assert normal_turn.execute_turn(ct, m, body, NOW) not in ("attack", "attack-queen")


def test_chases_the_enemy_queen_out_of_reach():
    # her head (13, 10) is 3 steps east: a length-3 dragon can't pay for that sprint, so it closes in
    queen = [(13, 10), (14, 10), (15, 10)]
    ct, m, body = with_enemy(BODY3, queen, 1)
    assert normal_turn.execute_turn(ct, m, body, NOW) == "chase"
    assert ct.sent == ["MOVE E"]


def test_no_chase_with_only_her_body_in_view():
    # her head (10, 5) is out of view (5 north); only the tail end of her body is in view
    queen = [(10, 5), (10, 6), (10, 7)]
    ct, m, body = with_enemy(BODY3, queen, 1)
    assert normal_turn.execute_turn(ct, m, body, NOW) not in ("chase", "attack-queen")


# --- pocket routes (spec docs/specs/2026-10-02-pocket-routes.md §5)
#
# A 1-wide dead end north of the mouth (10, 10): (10, 9), (10, 8), (10, 7), kelp on
# both sides and north of (10, 7). Open ground round the mouth.

import routes  # noqa: E402

DEAD_END = [(10, 9), (10, 8), (10, 7)]
DEAD_END_KELP = {(x, y, d) for x, y in DEAD_END for d in (1, 3)} | {(10, 7, 0)}
EARLY = 20                                     # round < SPLIT_FREE_UNTIL_ROUND: split rule 1 is on


@pytest.fixture(autouse=True)
def no_pocket(monkeypatch):
    # every test starts untagged, below the unit limit as main.py would set it (FakeCt's 10)
    monkeypatch.setattr(normal_turn, "pocket_left", 0)
    monkeypatch.setattr(normal_turn, "unit_limit", 10)


def pocket_setup(body_xys, pearls=(), now=EARLY, kelp=DEAD_END_KELP):
    """Our dragon on the board; the open ground south of the mouth was seen last round
    (from (10, 13), as on the way in), so the child's way out isn't fog."""
    ct = FakeCt(20, 20, head=body_xys[0], pearl_time=-1, dragon_id=5)
    ct.set_body(body_xys)
    ct.pearls.update(pearls)
    ct.kelp.update(kelp)
    m = Map(20, 20)
    ct.head_xy = (10, 13)
    m.update(ct, now - 1)
    ct.head_xy = tuple(body_xys[0])
    body = SelfBody()
    m.update(ct, now)
    body.update(ct, m)
    enemy_length.enemies.update(ct, m)
    return ct, m, body


AT_MOUTH = [(10, 10), (10, 11)]                # length 2, head on the mouth facing north
IN_4 = [(10, 8), (10, 9), (10, 10), (10, 11)]  # length 4: 2 of 3 pearls eaten, (10, 7) left
AT_END_5 = [(10, 7), (10, 8), (10, 9), (10, 10), (10, 11)]   # length 5: all 3 eaten


def spy_decide(monkeypatch):
    calls = []
    real = splitting.decide

    def spy(*a, **k):
        calls.append(1)
        return real(*a, **k)
    monkeypatch.setattr(splitting, "decide", spy)
    return calls


def test_pocket_of_three_from_the_mouth_is_a_route_and_tags():
    ct, m, body = pocket_setup(AT_MOUTH, DEAD_END)
    assert normal_turn.execute_turn(ct, m, body, EARLY) == "route"
    assert ct.sent == ["MOVE N"]
    assert normal_turn.pocket_left == 4        # 3 steps + the split turn


def test_pocket_of_two_is_not_taken():
    ct, m, body = pocket_setup(AT_MOUTH, DEAD_END[:2])
    assert normal_turn.execute_turn(ct, m, body, EARLY) in ("explore", "pearl", "fallback")
    assert ct.sent and ct.sent[0] != "MOVE N"  # never into the corridor
    assert normal_turn.pocket_left == 0


def test_tagged_takes_the_last_pearl_without_asking_splitting(monkeypatch):
    # control: untagged, the same board splits by rule 1 (length 4, round < 50)
    ct, m, body = pocket_setup(IN_4, [(10, 7)])
    assert normal_turn.execute_turn(ct, m, body, EARLY) == "split"
    assert ct.sent == ["SPLIT 2"]
    assert safety.safe_check(m, body.tiles, [], EARLY, eat=False, pol=normal_turn.POL) != safety.ROOM
    # tagged: the gate skips decide; the in-pocket re-plan takes the 1-pearl route
    actions.take()
    safety.clear_cache()
    pathfinding.clear_cache()
    calls = spy_decide(monkeypatch)
    normal_turn.pocket_left = 2
    ct, m, body = pocket_setup(IN_4, [(10, 7)])
    assert normal_turn.execute_turn(ct, m, body, EARLY) == "route"
    assert ct.sent == ["MOVE N"]
    assert calls == []
    assert normal_turn.pocket_left == 2        # refreshed: 1 step + 1


def test_tagged_trapped_with_no_pearl_left_does_the_planned_split(monkeypatch):
    import config
    monkeypatch.setattr(config, "DEBUG", True)
    normal_turn.pocket_left = 1
    ct, m, body = pocket_setup(AT_END_5)
    assert normal_turn.execute_turn(ct, m, body, EARLY) == "split"
    assert ct.sent == ["SPLIT 3"]              # the old tail (3 segments) walks out, 2 stay
    assert normal_turn.pocket_left == 0
    assert f"POCKET split {EARLY} 3" in ct.logs


def test_tagged_not_trapped_clears_the_tag_and_runs_the_ordinary_turn(monkeypatch):
    # no pearls, open ground: no route, safe_check is ROOM -> untagged turn, where split
    # rule 1 (round < 50) gives 2 segments, not the planned split's L - 2 = 3
    body5 = [(10, 10), (10, 11), (10, 12), (10, 13), (10, 14)]
    calls = spy_decide(monkeypatch)
    normal_turn.pocket_left = 3
    ct, m, body = pocket_setup(body5, kelp=())
    assert safety.safe_check(m, body.tiles, [], EARLY, eat=False, pol=normal_turn.POL) == safety.ROOM
    assert normal_turn.execute_turn(ct, m, body, EARLY) == "split"
    assert ct.sent == ["SPLIT 2"]
    assert calls == [1]
    assert normal_turn.pocket_left == 0


def test_tagged_trapped_split_blocked_clears_the_tag(monkeypatch):
    import config
    monkeypatch.setattr(config, "DEBUG", True)
    normal_turn.pocket_left = 1
    ct, m, body = pocket_setup(AT_END_5)
    ct.unit_count = ct.unit_limit                  # the team is full
    assert normal_turn.execute_turn(ct, m, body, EARLY) != "split"
    assert not any(s.startswith("SPLIT") for s in ct.sent)
    assert normal_turn.pocket_left == 0
    assert f"POCKET split blocked {EARLY} 3" in ct.logs


def test_no_pocket_route_at_the_unit_limit():
    ct, m, body = pocket_setup(AT_MOUTH, DEAD_END)
    ct.unit_count = ct.unit_limit
    assert normal_turn.execute_turn(ct, m, body, EARLY) != "route"
    assert ct.sent and ct.sent[0] != "MOVE N"
    assert normal_turn.pocket_left == 0


def test_pocket_routes_off_gives_room_routes_only(monkeypatch):
    monkeypatch.setattr(hyperparameters, "POCKET_ROUTES", False)
    ct, m, body = pocket_setup(AT_MOUTH, DEAD_END)
    assert normal_turn.execute_turn(ct, m, body, EARLY) != "route"
    assert ct.sent and ct.sent[0] != "MOVE N"
    assert normal_turn.pocket_left == 0


# --- friendly_check (spec docs/specs/2026-10-02-friendly-check.md §5): the chase and a
# tagged dragon's pocket route ignore it

def test_chase_ignores_the_friendly_flag():
    # the chase's step east onto (11, 10) takes the last way out of an ally head on (11, 9)
    ct = FakeCt(20, 20, head=BODY3[0], pearl_time=-1, dragon_id=5)
    ct.set_body(BODY3)
    ct.place([(13, 10), (14, 10), (15, 10)], 1, Team.B)       # the enemy queen, 3 east
    ct.place([(11, 9), (11, 8)], 4, Team.A)
    ct.kelp.update({(11, 9, 1), (11, 9, 3)})
    m = Map(20, 20)
    body = SelfBody()
    m.update(ct, NOW)
    body.update(ct, m)
    enemy_length.enemies.update(ct, m)
    assert m.ally_heads == [m.idx(11, 9)]
    assert safety.friendly_check(m, m.idx(11, 10), NOW, body.tiles, pol=normal_turn.POL)
    assert normal_turn.execute_turn(ct, m, body, NOW) == "chase"
    assert ct.sent == ["MOVE E"]


# The dead end (10, 9), (10, 8), (10, 7), open north into an ally head on (10, 6) (body
# (11, 6), kelp north and west of it; its neighbours are all in our view). We are 5 long (2 free steps), head on (10, 9), pearls
# on (10, 8) and (10, 7): the 2-step sprint ends on (10, 7), the ally's last way out.
ALLY_END_KELP = (DEAD_END_KELP - {(10, 7, 0)}) | {(10, 6, 0), (10, 6, 3)}
IN_5 = [(10, 9), (10, 10), (10, 11), (10, 12), (11, 12)]   # all in view of the head


def ally_pocket():
    """pocket_setup's board (seen last round from (10, 13) too) with the ally on it."""
    ct = FakeCt(20, 20, head=(10, 13), pearl_time=-1, dragon_id=5)
    ct.set_body(IN_5)
    ct.place([(10, 6), (11, 6)], 4, Team.A)
    ct.pearls.update([(10, 8), (10, 7)])
    ct.kelp.update(ALLY_END_KELP)
    m = Map(20, 20)
    ct.head_xy = (10, 13)
    m.update(ct, NOW - 1)
    ct.head_xy = IN_5[0]
    body = SelfBody()
    m.update(ct, NOW)
    body.update(ct, m)
    enemy_length.enemies.update(ct, m)
    assert m.ally_heads == [m.idx(10, 6)] and -1 not in body.tiles
    return ct, m, body


def test_tagged_pocket_route_sprint_ignores_the_friendly_flag():
    normal_turn.pocket_left = 2
    ct, m, body = ally_pocket()
    assert normal_turn.execute_turn(ct, m, body, NOW) == "route"
    assert ct.sent == ["MOVE NN"]                       # the end on (10, 7) isn't cut shorter


def test_send_route_cuts_the_sprint_unless_told_not_to():
    ct, m, body = ally_pocket()
    head = m.idx(10, 9)
    r = routes.plan(m, head, NOW, body.tiles, True, True, pol=normal_turn.POL)
    assert r is not None and r.path[:2] == [0, 0]
    assert normal_turn._send_route(ct, m, body.tiles, head, NOW, r)
    assert ct.sent == ["MOVE N"]                        # untagged default: the end boxing the ally in is cut
    ct.sent.clear()
    assert normal_turn._send_route(ct, m, body.tiles, head, NOW, r, friendly=False)
    assert ct.sent == ["MOVE NN"]


# A split child's first turn: an ally head on (10, 8) (body (10, 7), kelp east and west of
# it) has (10, 9), our step north, as its last way out.

def ally_north(pearls=(), kelp=()):
    normal_turn._first = True
    ct = FakeCt(20, 20, head=BODY3[0], pearl_time=-1, dragon_id=5)
    ct.set_body(BODY3)
    ct.place([(10, 8), (10, 7)], 4, Team.A)
    ct.pearls.update(pearls)
    ct.kelp.update({(10, 8, 1), (10, 8, 3)} | set(kelp))
    m = Map(20, 20)
    body = SelfBody()
    m.update(ct, NOW)
    body.update(ct, m)
    enemy_length.enemies.update(ct, m)
    return ct, m, body


def test_first_turn_prefers_a_step_that_does_not_box_in_an_ally():
    ct, m, body = ally_north()
    assert normal_turn.execute_turn(ct, m, body, NOW) == "first"
    assert ct.sent == ["MOVE E"]                        # N, its heading, boxes the ally in


def test_first_turn_takes_a_pearl_among_the_unflagged_steps_only():
    ct, m, body = ally_north(pearls={(9, 10)})
    assert normal_turn.execute_turn(ct, m, body, NOW) == "first"
    assert ct.sent == ["MOVE W"]
    actions.take()
    ct, m, body = ally_north(pearls={(10, 9)})          # the pearl is on the flagged step
    assert normal_turn.execute_turn(ct, m, body, NOW) == "first"
    assert ct.sent == ["MOVE E"]


def test_first_turn_takes_the_flagged_step_when_it_is_the_only_one():
    ct, m, body = ally_north(kelp={(10, 10, 1), (10, 10, 3)})
    assert normal_turn.execute_turn(ct, m, body, NOW) == "first"
    assert ct.sent == ["MOVE N"]


# --- pearl claims (spec docs/specs/2026-10-02-pearl-claims.md §2, §3) ---

import communication  # noqa: E402
import intel  # noqa: E402


def new_turn(ct, m, now):
    """What main does before execute_turn: intel.board.update (claim -> last_claim, claim = -1)."""
    intel.board.update(ct, m, now, normal_turn.POL)


def sonar_word(ct, m, body, now):
    """What main does after execute_turn: body.predict, then intel.board.send; the decoded word."""
    body.predict(ct, m)
    intel.board.send(ct, m, body, now, normal_turn.POL)
    words = {int(s.split()[2]) for s in ct.sent if s.startswith("SONAR")}
    assert len(words) <= 1
    return communication.decode(words.pop()) if words else None


def test_a_sent_route_claims_its_first_pearl():
    ct, m, body = pocket_setup(AT_MOUTH, DEAD_END)
    new_turn(ct, m, EARLY)
    assert normal_turn.execute_turn(ct, m, body, EARLY) == "route"
    assert intel.board.claim == m.idx(10, 9)
    assert sonar_word(ct, m, body, EARLY) == (communication.TYPE_PEARL_CLAIM, 10, 9)


def test_a_tagged_pocket_route_claims_too():
    normal_turn.pocket_left = 2
    ct, m, body = pocket_setup(IN_4, [(10, 7)])
    new_turn(ct, m, EARLY)
    assert normal_turn.execute_turn(ct, m, body, EARLY) == "route"
    assert intel.board.claim == m.idx(10, 7)


def test_a_sent_pearl_move_claims_its_pearl(monkeypatch):
    monkeypatch.setattr(hyperparameters, "ROUTES", False)
    ct, m, body = setup(BODY3, pearls={(10, 8)})
    new_turn(ct, m, NOW)
    assert normal_turn.execute_turn(ct, m, body, NOW) == "pearl"
    assert intel.board.claim == m.idx(10, 8)


def test_a_remembered_pearl_move_claims_its_pearl(monkeypatch):
    monkeypatch.setattr(hyperparameters, "ROUTES", False)
    ct, m, body = setup(BODY3, pearls={(10, 7)})               # seen, 3 north
    ct.pearls.clear()
    monkeypatch.setattr(hyperparameters, "PEARL_RADIUS", 2)    # beyond the near search: the remembered one
    new_turn(ct, m, NOW)
    assert normal_turn.execute_turn(ct, m, body, NOW) == "pearl"
    assert intel.board.claim == m.idx(10, 7)


def test_explore_fallback_attack_and_split_claim_nothing(monkeypatch):
    ct, m, body = setup(BODY3)
    new_turn(ct, m, NOW)
    assert normal_turn.execute_turn(ct, m, body, NOW) == "explore"
    assert intel.board.claim == -1
    monkeypatch.setattr(hyperparameters, "EXPLORE", False)
    ct, m, body = setup(BODY3)
    new_turn(ct, m, NOW)
    assert normal_turn.execute_turn(ct, m, body, NOW) == "fallback"
    assert intel.board.claim == -1
    monkeypatch.setattr(splitting, "decide", lambda *a, **k: 2)
    ct, m, body = setup(BODY3, pearls={(10, 9)})
    new_turn(ct, m, NOW)
    assert normal_turn.execute_turn(ct, m, body, NOW) == "split"
    assert intel.board.claim == -1
    monkeypatch.setattr(attacking, "find_attack", lambda *a: [0])
    ct, m, body = setup(BODY3, pearls={(10, 9)})
    new_turn(ct, m, NOW)
    assert normal_turn.execute_turn(ct, m, body, NOW) == "attack"
    assert intel.board.claim == -1


def test_first_turn_claims_nothing():
    normal_turn._first = True
    ct, m, body = setup(BODY3, pearls={(9, 10)})
    new_turn(ct, m, NOW)
    assert normal_turn.execute_turn(ct, m, body, NOW) == "first"
    assert intel.board.claim == -1


def test_last_claim_rolls_over_and_our_own_claim_coming_back_is_ignored():
    ct, m, body = pocket_setup(AT_MOUTH, DEAD_END)
    new_turn(ct, m, EARLY)
    assert normal_turn.execute_turn(ct, m, body, EARLY) == "route"
    p = m.idx(10, 9)
    # next turn: an ally (or our own ray) claims the same pearl: first claim heard wins, ours
    ct.sonar_in = [communication.encode_claim(10, 9), communication.encode_claim(3, 3)]
    new_turn(ct, m, EARLY + 1)
    assert (intel.board.last_claim, intel.board.claim) == (p, -1)
    assert intel.claimed == {m.idx(3, 3): EARLY + 2}


def test_a_heard_claim_makes_us_take_the_next_pearl(monkeypatch):
    monkeypatch.setattr(hyperparameters, "ROUTES", False)
    ct, m, body = setup(BODY3, pearls={(10, 8), (12, 10)})     # 2 north, 2 east: north first (BFS order)
    new_turn(ct, m, NOW)
    assert normal_turn.execute_turn(ct, m, body, NOW) == "pearl"
    assert intel.board.claim == m.idx(10, 8)
    actions.take()
    safety.clear_cache()
    pathfinding.clear_cache()
    intel.board.reset()
    ct, m, body = setup(BODY3, pearls={(10, 8), (12, 10)})
    ct.sonar_in = [communication.encode_claim(10, 8)]          # an ally heads for the north one
    new_turn(ct, m, NOW)
    assert normal_turn.execute_turn(ct, m, body, NOW) == "pearl"
    assert intel.board.claim == m.idx(12, 10)


def test_claims_off_send_todays_words(monkeypatch):
    monkeypatch.setattr(hyperparameters, "PEARL_CLAIMS", False)
    ct, m, body = pocket_setup(AT_MOUTH, DEAD_END)
    ct.sonar_in = [communication.encode_queen(3, 3, EARLY), communication.encode_claim(10, 9)]
    new_turn(ct, m, EARLY)
    assert intel.claimed == {}
    assert normal_turn.execute_turn(ct, m, body, EARLY) == "route"
    assert ct.sent[0] == "MOVE N"                               # the claim heard didn't change the route
    assert intel.board.claim == -1
    assert sonar_word(ct, m, body, EARLY) == (communication.TYPE_QUEEN_POS, 3, 3, EARLY % 4)
    actions.take()
    safety.clear_cache()
    pathfinding.clear_cache()
    intel.board.reset()
    ct, m, body = pocket_setup(AT_MOUTH, DEAD_END)
    new_turn(ct, m, EARLY)
    assert normal_turn.execute_turn(ct, m, body, EARLY) == "route"
    assert sonar_word(ct, m, body, EARLY) is None              # no queen, no claim: nothing, as before


def test_claims_on_with_a_known_queen_send_queen_claim():
    ct, m, body = pocket_setup(AT_MOUTH, DEAD_END)
    ct.sonar_in = [communication.encode_queen(3, 3, EARLY)]
    new_turn(ct, m, EARLY)
    assert normal_turn.execute_turn(ct, m, body, EARLY) == "route"
    assert sonar_word(ct, m, body, EARLY) == (communication.TYPE_QUEEN_CLAIM, 3, 3, EARLY % 4, 10, 9)
