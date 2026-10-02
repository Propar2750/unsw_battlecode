"""queen_turn.execute_turn: defense, pearls, exploring, then the queen's fallback (spec 2026-10-02 §3)."""
import pytest

import actions
import config
import defense
import enemy_length
import hyperparameters
import pathfinding
import queen_turn
import safety
import splitting
from conftest import FakeCt
from helper import Team
from mapping import Map
from selfbody import SelfBody

N, E, S, W = 0, 1, 2, 3
NOW = 5
OFF = ((0, -1), (1, 0), (0, 1), (-1, 0))


@pytest.fixture(autouse=True)
def fresh():
    actions.take()
    safety.clear_cache()
    pathfinding.clear_cache()
    enemy_length.enemies.table.clear()
    queen_turn._first = False                  # an ongoing process unless a test says otherwise
    queen_turn._load_rest()                     # its planning modules, as on any turn but the first
    yield


def setup(w, h, body_xys, box=None, kelp=(), now=NOW):
    """A queen (id 0) with body_xys (head first), no spawn tiles, seen in round now. box: tiles
    walled in by kelp; kelp: extra (x, y, d) kelp edges. Both must be set before the first
    Map.update, which never re-reads an edge it already knows (edges don't change in a game)."""
    ct = FakeCt(w, h, head=body_xys[0], pearl_time=-1)
    ct.set_body(body_xys)
    ct.kelp.update(kelp)
    if box is not None:
        inside = set(box)
        for x, y in inside:
            for d, (dx, dy) in enumerate(OFF):
                if ((x + dx) % w, (y + dy) % h) not in inside:
                    ct.kelp.add((x, y, d))
    m = Map(w, h)
    body = SelfBody()
    m.update(ct, now)
    body.update(ct, m)
    enemy_length.enemies.update(ct, m)
    return ct, m, body


def no_rule_split(monkeypatch):
    """Turn off her strategic split (step 1b): for tests about the steps after it at length 4+,
    which rule 1 would otherwise split at (docs/specs/2026-10-02-queen-split.md)."""
    monkeypatch.setattr(splitting, "decide", lambda *a, **k: 0)


def test_defense_goes_first(monkeypatch):
    monkeypatch.setattr(defense, "defend", lambda ct, m, body, now: True)
    ct, m, body = setup(20, 20, [(10, 10), (10, 11), (10, 12)])
    ct.pearls.add((10, 8))
    assert queen_turn.execute_turn(ct, m, body, NOW) == "defense"
    assert ct.sent == []


def test_pearl_before_exploring(monkeypatch):
    monkeypatch.setattr(hyperparameters, "ROUTES", False)
    ct, m, body = setup(20, 20, [(10, 10), (10, 11), (10, 12)])
    ct.pearls.add((10, 8))
    m.update(ct, NOW)
    assert queen_turn.execute_turn(ct, m, body, NOW) == "pearl"
    assert ct.sent == ["MOVE N"]                                   # length 3: one free step


def test_route_when_routes_on():
    ct, m, body = setup(20, 20, [(10, 10), (10, 11), (10, 12)])
    ct.pearls.add((10, 8))
    m.update(ct, NOW)
    assert queen_turn.execute_turn(ct, m, body, NOW) == "route"
    assert ct.sent == ["MOVE N"]


def test_explores_when_no_pearl():
    ct, m, body = setup(20, 20, [(10, 10), (10, 11), (10, 12)])   # tiles beyond the 7x7 view are unseen
    assert queen_turn.execute_turn(ct, m, body, NOW) == "explore"
    assert len(ct.sent) == 1


def spawn_tile(m, x, y, rnd):
    i = m.idx(x, y)
    m.pearl_tiles.add(i)
    m.next_spawn[i] = rnd
    return i


def test_patrol_when_nothing_to_explore(monkeypatch):
    monkeypatch.setattr(hyperparameters, "EXPLORE", False)
    ct, m, body = setup(20, 20, [(10, 10), (10, 11), (10, 12)])
    spawn_tile(m, 13, 10, NOW + 5)                               # 3 steps east
    assert queen_turn.execute_turn(ct, m, body, NOW) == "patrol"
    assert ct.sent == ["MOVE E"]


def test_idle_with_nothing_to_do_takes_a_safe_step(monkeypatch):
    # no pearl, nothing to explore, no pearl tile: she just keeps moving, heading first
    monkeypatch.setattr(hyperparameters, "EXPLORE", False)
    monkeypatch.setattr(config, "DEBUG", True)
    ct, m, body = setup(20, 20, [(10, 10), (10, 11), (10, 12)])
    assert queen_turn.execute_turn(ct, m, body, NOW) == "idle"
    assert ct.sent == ["MOVE N"]
    assert ct.logs[-1] == f"IDLE {NOW} {N}"


def test_idle_never_takes_a_self_trapping_step(monkeypatch):
    # north is a one-tile pocket (kelp all round it): a dead end, so she turns right instead
    monkeypatch.setattr(hyperparameters, "EXPLORE", False)
    pocket = {(10, 9, N), (10, 9, E), (10, 9, W)}
    ct, m, body = setup(20, 20, [(10, 10), (10, 11), (10, 12)], kelp=pocket)
    assert queen_turn.execute_turn(ct, m, body, NOW) == "idle"
    assert ct.sent == ["MOVE E"]


def test_idle_keeps_off_a_pearl_tile_before_its_spawn(monkeypatch):
    monkeypatch.setattr(hyperparameters, "EXPLORE", False)
    monkeypatch.setattr(hyperparameters, "PATROL_RADIUS", 0)    # no patrol target: straight to idle
    ct, m, body = setup(20, 20, [(10, 10), (10, 11), (10, 12)])
    spawn_tile(m, 10, 9, NOW + 10)
    assert queen_turn.execute_turn(ct, m, body, NOW) == "idle"
    assert ct.sent == ["MOVE E"]


def test_idle_takes_the_pearl_tile_when_it_is_the_only_safe_step(monkeypatch):
    monkeypatch.setattr(hyperparameters, "EXPLORE", False)
    monkeypatch.setattr(hyperparameters, "PATROL_RADIUS", 0)
    sides = {(10, 10, E), (10, 10, W)}                           # only north is legal
    ct, m, body = setup(20, 20, [(10, 10), (10, 11), (10, 12)], kelp=sides)
    spawn_tile(m, 10, 9, NOW + 10)
    assert queen_turn.execute_turn(ct, m, body, NOW) == "idle"
    assert ct.sent == ["MOVE N"]


DEAD_END = [(x, 9) for x in range(8, 13)]                      # 1-wide corridor x=8..12, closed at both ends


def test_general_fallback_moves_rather_than_splits(monkeypatch):
    # length 4 facing east into a dead end: her room check fails, but with no enemy around
    # the general fallback moves (user 2026-10-02: move before splitting)
    monkeypatch.setattr(config, "DEBUG", True)
    no_rule_split(monkeypatch)
    ct, m, body = setup(20, 20, [(11, 9), (10, 9), (9, 9), (8, 9)], box=DEAD_END)
    assert queen_turn.execute_turn(ct, m, body, NOW) == "fallback"
    assert ct.sent == ["MOVE E"]


def test_runs_with_the_least_risky_move_when_every_step_is_in_enemy_reach(monkeypatch):
    import fallback
    monkeypatch.setattr(config, "DEBUG", True)
    monkeypatch.setattr(fallback, "fallback_dir", lambda *a, **k: fallback.SPLIT)
    ct, m, body = setup(20, 20, [(10, 10), (10, 11), (10, 12), (10, 13)])
    assert queen_turn._fallback(ct, m, body.tiles, m.idx(10, 10), NOW, N) == "risky"
    assert ct.logs[-1].startswith("QUEEN fallback 5 risky")


def test_splits_only_when_no_step_is_legal(monkeypatch):
    monkeypatch.setattr(config, "DEBUG", True)
    no_rule_split(monkeypatch)
    box = {(10, 10, N), (10, 10, E), (10, 10, W)}            # kelp on three sides, neck south
    ct, m, body = setup(20, 20, [(10, 10), (10, 11), (10, 12), (10, 13)], kelp=box)
    assert queen_turn.execute_turn(ct, m, body, NOW) == "split"
    assert ct.sent == ["SPLIT 2"]
    assert ct.logs[-1] == "QUEEN fallback 5 split 2 4"


def test_least_risky_avoids_an_enemy_head_in_reach():
    # length 3 in a 1-tall corridor y=9, x=7..13, head (10, 9) facing N into kelp; W and E are legal
    corridor = [(x, 9) for x in range(7, 14)] + [(10, 10), (10, 11)]
    ct, m, body = setup(20, 20, [(10, 9), (10, 10), (10, 11)], box=corridor)
    ct.place([(13, 9), (14, 9)], 9, Team.B)                      # enemy head 2 east of the E step
    m.update(ct, NOW)
    enemy_length.enemies.update(ct, m)
    enemy_length.enemies.table[9] = (NOW, True, 6)               # 2 free steps: reaches (11, 9)
    assert queen_turn._least_risky(m, body.tiles, m.idx(10, 9), NOW) == W


def test_nothing_legal_sends_nothing_and_never_trades():
    # head (10, 9): kelp N, W, E; south is our neck; an enemy head would be the only "move"
    ct, m, body = setup(20, 20, [(10, 9), (10, 10), (10, 11)], box=[(10, 9), (10, 10), (10, 11)])
    assert queen_turn.execute_turn(ct, m, body, NOW) == "none"
    assert ct.sent == []


def test_queen_turn_never_moves_into_an_adjacent_enemy_head():
    box = [(10, 9), (10, 10), (10, 11), (10, 8)]
    ct, m, body = setup(20, 20, [(10, 9), (10, 10), (10, 11)], box=box)
    ct.place([(10, 8), (11, 8)], 9, Team.B)                      # enemy head right in front
    m.update(ct, NOW)
    assert queen_turn.execute_turn(ct, m, body, NOW) == "none"
    assert ct.sent == []


def test_queens_first_turn_is_cheap_and_takes_an_adjacent_pearl():
    queen_turn._first = True
    ct, m, body = setup(20, 20, [(10, 10), (10, 11), (10, 12)])
    ct.pearls.add((9, 10))
    m.update(ct, NOW)
    assert queen_turn.execute_turn(ct, m, body, NOW) == "first"
    assert ct.sent == ["MOVE W"]
    assert queen_turn._first is False


def test_queens_first_turn_splits_only_with_no_legal_step():
    queen_turn._first = True
    box = {(10, 10, N), (10, 10, E), (10, 10, W)}
    ct, m, body = setup(20, 20, [(10, 10), (10, 11), (10, 12), (10, 13)], kelp=box)
    assert queen_turn.execute_turn(ct, m, body, NOW) == "split"
    assert ct.sent == ["SPLIT 2"]


# --- trapped: split, and the distress call (spec docs/specs/2026-10-02-distress.md) ---

import communication  # noqa: E402
import intel  # noqa: E402
import policy  # noqa: E402


def test_trapped_by_a_friendly_splits_and_calls_distress_on_it(monkeypatch):
    no_rule_split(monkeypatch)
    # head (10, 10): kelp N and W, neck south, our dragon 7's body east
    kelp = {(10, 10, N), (10, 10, W)}
    ct, m, body = setup(20, 20, [(10, 10), (10, 11), (10, 12), (10, 13)], kelp=kelp)
    ct.place([(11, 9), (11, 10), (12, 10)], 7, Team.A)
    m.update(ct, NOW)
    intel.board.update(ct, m, NOW, policy.QUEEN)
    assert queen_turn.execute_turn(ct, m, body, NOW) == "split"
    assert ct.sent == ["SPLIT 2"]
    assert intel.board.distress == [7]
    body.predict(ct, m)
    ct.sent.clear()
    intel.board.send(ct, m, body, NOW, policy.QUEEN)
    words = {int(x.split()[2]) for x in ct.sent}
    assert len(ct.sent) == 4 and len(words) == 1
    assert communication.decode(words.pop()) == (communication.TYPE_DISTRESS, [7])


def test_trapped_by_enemies_only_splits_without_distress(monkeypatch):
    no_rule_split(monkeypatch)
    kelp = {(10, 10, N), (10, 10, W)}
    ct, m, body = setup(20, 20, [(10, 10), (10, 11), (10, 12), (10, 13)], kelp=kelp)
    ct.place([(11, 10), (12, 10)], 9, Team.B)
    m.update(ct, NOW)
    intel.board.update(ct, m, NOW, policy.QUEEN)
    assert queen_turn.execute_turn(ct, m, body, NOW) == "split"
    assert ct.sent == ["SPLIT 2"]
    assert intel.board.distress == []


def test_first_turn_trapped_by_a_friendly_calls_distress():
    queen_turn._first = True
    kelp = {(10, 10, N), (10, 10, W)}
    ct, m, body = setup(20, 20, [(10, 10), (10, 11), (10, 12), (10, 13)], kelp=kelp)
    ct.place([(11, 10), (12, 10)], 7, Team.A)                    # ally head facing west into hers
    m.update(ct, NOW)
    assert queen_turn.execute_turn(ct, m, body, NOW) == "split"
    assert intel.board.distress == [7]


def test_no_split_possible_means_no_distress():
    kelp = {(10, 10, N), (10, 10, W)}
    ct, m, body = setup(20, 20, [(10, 10), (10, 11), (10, 12)], kelp=kelp)   # length 3: can't split 2
    ct.place([(11, 10), (12, 10)], 7, Team.A)
    m.update(ct, NOW)
    assert queen_turn.execute_turn(ct, m, body, NOW) == "none"
    assert ct.sent == [] and intel.board.distress == []


# --- step 1b: she splits by the normal rules (spec docs/specs/2026-10-02-queen-split.md) ---

QUEEN4 = [(10, 10), (10, 11), (10, 12), (10, 13)]               # length 4 at round 5: rule 1 splits 2


def test_splits_by_the_normal_rules_when_her_tile_is_safe(monkeypatch):
    monkeypatch.setattr(config, "DEBUG", True)
    ct, m, body = setup(20, 20, QUEEN4)
    assert queen_turn.execute_turn(ct, m, body, NOW) == "split"
    assert ct.sent == ["SPLIT 2"]
    assert ct.logs[-1] == f"QUEEN split {NOW} 2 4"


def test_no_split_when_decide_says_no():
    ct, m, body = setup(20, 20, QUEEN4[:3])                        # length 3: no rule splits
    assert queen_turn.execute_turn(ct, m, body, NOW) != "split"
    assert not any(c.startswith("SPLIT") for c in ct.sent)


def test_no_split_when_an_enemy_in_view_can_reach_her_tile(monkeypatch):
    monkeypatch.setattr(defense, "defend", lambda ct, m, body, now: False)   # the guard alone
    ct, m, body = setup(20, 20, QUEEN4)
    ct.place([(12, 10), (13, 10)], 9, Team.B)                      # enemy head 2 east of hers
    m.update(ct, NOW)
    enemy_length.enemies.update(ct, m)
    enemy_length.enemies.table[9] = (NOW, True, 6)                 # 2 free steps: reaches (10, 10)
    assert not queen_turn._split_safe(m, body.tiles, m.idx(10, 10), 2, NOW)
    assert queen_turn.execute_turn(ct, m, body, NOW) != "split"
    assert not any(c.startswith("SPLIT") for c in ct.sent)


def test_split_when_the_enemy_in_view_cannot_reach_her_tile(monkeypatch):
    monkeypatch.setattr(defense, "defend", lambda ct, m, body, now: False)
    ct, m, body = setup(20, 20, QUEEN4)
    ct.place([(13, 10), (13, 9)], 9, Team.B)                       # enemy head 3 east of hers
    m.update(ct, NOW)
    enemy_length.enemies.update(ct, m)
    enemy_length.enemies.table[9] = (NOW, True, 2)                 # 1 free step, can't pay more
    assert queen_turn._split_safe(m, body.tiles, m.idx(10, 10), 2, NOW)
    assert queen_turn.execute_turn(ct, m, body, NOW) == "split"
    assert ct.sent == ["SPLIT 2"]


def test_no_split_when_a_reported_enemy_could_see_her_tile(monkeypatch):
    import intel
    ct, m, body = setup(20, 20, QUEEN4)
    # injected 3 east: a real report never lies inside her 7x7 view (intel drops those), so
    # this only pins the guard's wiring to reported_danger
    intel.board.reported = [m.idx(13, 10)]
    assert not queen_turn._split_safe(m, body.tiles, m.idx(10, 10), 2, NOW)
    assert queen_turn.execute_turn(ct, m, body, NOW) != "split"
    assert not any(c.startswith("SPLIT") for c in ct.sent)


def test_split_guard_checks_her_body_after_the_split():
    # the body enemy_check simulates (final_body of what it is given, plus idx = head) is
    # exactly her body after the split, tiles[k:]
    ct, m, body = setup(20, 20, QUEEN4)
    seen = []
    real = safety.enemy_check

    def spy(m_, idx, now, body_tiles, *, pol, ignore_heads=()):
        seen.append(safety.final_body(body_tiles, [idx], eat=bool(m_.pearl[idx])))
        return real(m_, idx, now, body_tiles, pol=pol, ignore_heads=ignore_heads)

    safety.enemy_check = spy
    try:
        assert queen_turn._split_safe(m, body.tiles, m.idx(10, 10), 2, NOW)
    finally:
        safety.enemy_check = real
    assert [[t for t in b if t >= 0] for b in seen] == [body.tiles[2:]]


def test_split_guard_without_head_or_body_is_false():
    m = Map(20, 20)
    assert not queen_turn._split_safe(m, [], m.idx(10, 10), 2, NOW)
    assert not queen_turn._split_safe(m, [1, 2, 3, 4], -1, 2, NOW)


def test_defense_acting_wins_over_the_split(monkeypatch):
    monkeypatch.setattr(defense, "defend", lambda ct, m, body, now: True)
    ct, m, body = setup(20, 20, QUEEN4)
    assert queen_turn.execute_turn(ct, m, body, NOW) == "defense"
    assert ct.sent == []


# --- step 1b's round cutoff (spec docs/specs/2026-10-03-split-rule-v2.md §2) ---

def test_strategic_split_until_round_74(monkeypatch):
    monkeypatch.setattr(config, "DEBUG", True)
    last = hyperparameters.QUEEN_SPLIT_UNTIL_ROUND - 1
    ct, m, body = setup(20, 20, QUEEN4, now=last)
    assert queen_turn.execute_turn(ct, m, body, last) == "split"
    assert ct.sent == ["SPLIT 2"]
    assert ct.logs[-1] == f"QUEEN split {last} 2 4"


def test_no_strategic_split_from_round_75(monkeypatch):
    calls = []
    real = splitting.decide

    def spy(*a, **k):
        calls.append(1)
        return real(*a, **k)
    monkeypatch.setattr(splitting, "decide", spy)
    cutoff = hyperparameters.QUEEN_SPLIT_UNTIL_ROUND
    for now in (cutoff, 200):
        actions.take()
        ct, m, body = setup(20, 20, QUEEN4, now=now)
        assert queen_turn.execute_turn(ct, m, body, now) != "split", now
        assert not any(c.startswith("SPLIT") for c in ct.sent)
    assert calls == []                                             # step 1b never asks decide
    # a normal dragon at the same round still gets k = 2 from decide (the cutoff is the queen's)
    from policy import NORMAL
    ct, m, body = setup(20, 20, QUEEN4, now=cutoff)
    assert real(ct, m, body, cutoff, pol=NORMAL) == 2


def test_trapped_queen_still_splits_from_round_75(monkeypatch):
    monkeypatch.setattr(config, "DEBUG", True)
    cutoff = hyperparameters.QUEEN_SPLIT_UNTIL_ROUND
    box = {(10, 10, N), (10, 10, E), (10, 10, W)}                  # kelp on three sides, neck south
    ct, m, body = setup(20, 20, QUEEN4, kelp=box, now=cutoff)
    assert queen_turn.execute_turn(ct, m, body, cutoff) == "split"
    assert ct.sent == ["SPLIT 2"]
    assert ct.logs[-1] == f"QUEEN fallback {cutoff} split 2 4"     # 4.3, not step 1b


def test_first_turn_never_takes_the_split_step():
    queen_turn._first = True
    ct, m, body = setup(20, 20, QUEEN4)
    assert queen_turn.execute_turn(ct, m, body, NOW) == "first"
    assert ct.sent == ["MOVE N"]
