"""claudeswarm2's adaptive merge: merge_start_for (the start from the team's size and our
length, the threat delay), leave_round (feeders spread their departures), the threat flag
on champion claims (comms F_THREAT) and plan_turn's use of them.
Skipped unless the bot under test is claudeswarm2 (CB_BOT=claudeswarm2)."""
import pytest

from cb.config import Config
if not Config.version.startswith("claudeswarm2"):
    pytest.skip("claudeswarm2 only", allow_module_level=True)

from cb import geometry as g
from cb import swarm
from cb.budget import Budget
from cb.comms import F_THREAT, T_CHAMP, Gossip, decode, encode
from cb.strategy import Brain
from cb.vision import Part, Snapshot
from cb.world import WorldMap

W = H = 40


def I(x, y):
    return (y % H) * W + x % W


def cfg(**over):
    base = dict(comms_enabled=True, merge_enabled=True, merge_adaptive=True, split_voluntary=False)
    base.update(over)
    return Config(**base)


def snap(rnd=300, my_id=5, length=4, units=20, head=None, parts=()):
    head = I(10, 10) if head is None else head
    return Snapshot(rnd, my_id, "A", length, units, 64, g.N, head, list(parts),
                    g.window_indices(head, 3, W, H), [], W, H)


# ------------------------------------------------------------------ merge_start_for

def test_start_grows_earlier_with_the_team():
    c = cfg()
    # 20 x 4 / 2 / 0.5 + 20 = 100 -> 499 - 2 - 100 = 397
    assert swarm.merge_start_for(c, snap(units=20, length=4), None) == 397
    # 50 x 4 -> 200 + 20 -> 277
    assert swarm.merge_start_for(c, snap(units=50, length=4), None) == 277
    # clamped to the earliest and to merge_start
    assert swarm.merge_start_for(c, snap(units=60, length=10), None) == c.merge_start_earliest
    assert swarm.merge_start_for(c, snap(units=3, length=2), None) == c.merge_start
    assert swarm.merge_start_for(cfg(merge_adaptive=False), snap(units=60, length=10), None) == c.merge_start
    # a length below 2 counts as 2
    assert swarm.merge_start_for(c, snap(units=20, length=1), None) == swarm.merge_start_for(c, snap(units=20, length=2), None)


def test_a_threatened_champion_delays_the_merge():
    c = cfg()
    go = Gossip(W, H, c)
    go.offer_champ(9, 30, I(20, 20), 300, g.N, 300)
    go.see_enemy(70, 40, I(30, 30), 300, g.N, 300)                  # the champion is behind
    s = snap(units=50, length=4)
    assert swarm.merge_start_for(c, s, go) == 277
    go.note_threat(9, 295)
    assert go.champion_threatened(300)
    assert swarm.merge_start_for(c, s, go) == c.merge_start
    assert swarm.merge_start_for(c, s, go, threat=False) == 277
    assert not go.champion_threatened(300 + c.merge_threat_hold)     # 20 rounds old: expired
    go.note_threat(11, 299)                                          # another dragon: not our champion
    assert not go.champion_threatened(300)


def test_leave_round_spreads_feeders_up_to_merge_start():
    c = cfg()
    rounds = [swarm.leave_round(c, i, 277) for i in range(200)]
    assert min(rounds) >= 277 and max(rounds) < c.merge_start
    assert len(set(rounds)) > 50                                     # spread, not one wave
    assert swarm.leave_round(c, 7, c.merge_start) == c.merge_start
    assert swarm.leave_round(cfg(merge_spread=0.0), 7, 277) == 277


# ------------------------------------------------------------------ the threat flag on sonar

def test_threat_flag_round_trips_and_is_relayed():
    c = cfg()
    word = encode(T_CHAMP, 9, 30, 20, 20, 300, g.N, F_THREAT)
    assert decode(word)[:7] == (T_CHAMP, 9, 30, 20, 20, 300, g.N)
    go = Gossip(W, H, c)
    go.hear([word], 301)
    assert go.champ[0] == 9 and go.champion_threatened(301)
    out = [w for w in go.outgoing(301, 0) if w is not None and decode(w)[0] == T_CHAMP]
    assert out and all(w & F_THREAT for w in out)
    quiet = Gossip(W, H, c)
    quiet.hear([encode(T_CHAMP, 9, 30, 20, 20, 300, g.N)], 301)
    assert not quiet.champion_threatened(301)
    assert not any(w & F_THREAT for w in quiet.outgoing(301, 0) if w is not None)


def test_champion_flags_a_shorter_enemy_head_in_view():
    world = WorldMap(W, H)
    world.last_seen = [0] * (W * H)
    me = [Part(I(10, 10 + i), 5, True, i == 0, g.N) for i in range(8)]
    foe = [Part(I(12, 9), 70, False, True, g.S), Part(I(12, 8), 70, False, False, g.S)]
    s = Snapshot(420, 5, "A", 8, 20, 64, g.N, I(10, 10), me + foe, g.window_indices(I(10, 10), 3, W, H), [], W, H)
    brain = Brain(cfg(), world)
    brain.decide(s, Budget(10 ** 15, 10 ** 15))
    assert brain.plan.role == swarm.ROLE_CHAMPION
    assert brain.gossip.threat == (5, 420)


# ------------------------------------------------------------------ plan_turn with the adaptive start

def test_feeders_start_at_their_leave_round():
    c = cfg(merge_spread=0.0)
    go = Gossip(W, H, c)
    go.offer_champ(9, 30, I(30, 10), 299, g.N, 299)                 # out of view
    go.see_enemy(70, 40, I(30, 30), 299, g.N, 299)
    s = snap(rnd=300, units=50, length=4)                            # start 277
    plan = swarm.plan_turn(c, s, go, {})
    assert plan.role == swarm.ROLE_FEEDER and plan.reason == "feed-travel"
    early = snap(rnd=270, units=50, length=4)
    assert swarm.plan_turn(c, early, go, {}).role == swarm.ROLE_NORMAL
    go.note_threat(9, 299)                                           # the champion is threatened: wait
    assert swarm.plan_turn(c, s, go, {}).role == swarm.ROLE_NORMAL


def test_champion_role_starts_at_the_adaptive_start_and_ignores_threats():
    c = cfg()
    s = snap(rnd=300, units=50, length=4)
    go = Gossip(W, H, c)
    go.offer_champ(s.my_id, s.length, s.head, 300, g.N, 300)
    go.note_threat(s.my_id, 299)
    assert swarm.plan_turn(c, s, go, {}).role == swarm.ROLE_CHAMPION
    assert swarm.plan_turn(cfg(merge_adaptive=False), s, go, {}).role == swarm.ROLE_NORMAL


# ------------------------------------------------------------------ champion unification

def test_champion_margin_keeps_the_holder_until_clearly_beaten():
    c = cfg(comms_champ_margin=2)
    go = Gossip(W, H, c)
    go.offer_champ(9, 30, I(20, 20), 300, g.N, 300)
    go.offer_champ(4, 32, I(5, 5), 300, g.N, 300)       # 2 longer: not enough
    assert go.champ[0] == 9
    go.offer_champ(4, 33, I(5, 5), 301, g.N, 301)       # 3 longer: takes over
    assert go.champ[0] == 4
    go.offer_champ(9, 31, I(20, 20), 302, g.N, 302)     # the old one is now the shorter: a feeder
    assert go.champ[0] == 4
    go.offer_champ(4, 2, I(5, 5), 303, g.N, 303)        # the same id's newer record always replaces
    assert go.champ == (4, 2, I(5, 5), 303, g.N)
    plain = Gossip(W, H, cfg(comms_champ_margin=0))
    plain.offer_champ(9, 30, I(20, 20), 300, g.N, 300)
    plain.offer_champ(4, 30, I(5, 5), 300, g.N, 300)     # tie: the lower id
    assert plain.champ[0] == 4


def test_the_shorter_of_two_champions_becomes_a_feeder():
    c = cfg(comms_champ_margin=2, merge_spread=0.0)
    s = snap(rnd=420, units=20, length=20)
    go = Gossip(W, H, c)
    go.offer_champ(s.my_id, 20, s.head, 419, g.N, 419)   # we were a champion
    go.offer_champ(9, 40, I(30, 30), 419, g.N, 419)      # we hear of a longer one
    assert go.champ[0] == 9
    plan = swarm.plan_turn(c, s, go, {})
    assert plan.role == swarm.ROLE_FEEDER


# ------------------------------------------------------------------ food-poor maps

def test_scarce_needs_a_long_run_of_a_small_team():
    c = cfg(scarce_units=10, scarce_window=50)
    c.swarm_active = True
    s = snap(rnd=200, units=8)
    assert not swarm.scarce(c, s, None)
    assert not swarm.scarce(c, s, 160)
    assert swarm.scarce(c, s, 150)
    assert not swarm.scarce(cfg(scarce_units=0), s, 100)
    c.small_map_active = True
    assert not swarm.scarce(c, s, 100)


def test_brain_keeps_a_short_dragon_whole_on_a_scarce_map():
    world = WorldMap(W, H)
    world.last_seen = [0] * (W * H)
    from cb.world import SPAWN_NEVER, SPAWN_YES
    world.spawns = [SPAWN_NEVER] * 180 + [SPAWN_YES] * 20 + world.spawns[200:]   # 10% spawn
    parts = [Part(I(10, 10 + i), 5, True, i == 0, g.N) for i in range(6)]

    def run(**over):
        c = cfg(split_voluntary=True, merge_enabled=False, split_cooldown=0, **over)
        c.swarm_active = True
        brain = Brain(c, world)
        brain.split_round = 0
        reasons = []
        for rnd in (100, 130, 160):
            s = Snapshot(rnd, 5, "A", 6, 8, 64, g.N, I(10, 10), parts, g.window_indices(I(10, 10), 3, W, H), [], W, H)
            brain.body.segments = [p.idx for p in parts]
            reasons.append(brain.decide(s, Budget(10 ** 15, 10 ** 15)).reason)
        return reasons
    assert run(scarce_units=0)[-1] == "split"
    lean = run(scarce_units=10, scarce_window=50, scarce_split_min_length=10)
    assert lean[0] == "split" and lean[-1] != "split"


def test_a_champion_well_ahead_merges_at_merge_start():
    c = cfg()
    s = snap(units=50, length=4)
    go = Gossip(W, H, c)
    go.offer_champ(9, 30, I(20, 20), 300, g.N, 300)
    assert swarm.merge_start_for(c, s, go) == c.merge_start          # 30 >= 20, no enemy seen
    go.see_enemy(70, 21, I(30, 30), 290, g.N, 300)
    assert swarm.merge_start_for(c, s, go) == 277                    # 30 < 1.5 x 21
    assert go.longest_enemy(300) == 21 and go.longest_enemy(300 + c.comms_enemy_best_stale + 1) == 0
    small = Gossip(W, H, c)
    small.offer_champ(9, 12, I(20, 20), 300, g.N, 300)               # below merge_lead_min
    assert swarm.merge_start_for(c, s, small) == 277
    assert swarm.merge_start_for(cfg(merge_lead_ratio=0), s, go) == 277


def test_scarce_needs_few_spawning_tiles_when_the_world_is_known():
    from cb.world import SPAWN_NEVER, SPAWN_YES
    c = cfg(scarce_units=10, scarce_window=50, scarce_spawn_fraction=0.3, scarce_min_seen=100)
    c.swarm_active = True
    s = snap(rnd=200, units=8)
    world = WorldMap(W, H)
    assert not swarm.scarce(c, s, 100, world)                 # nothing classified yet
    world.spawns = [SPAWN_NEVER] * 150 + [SPAWN_YES] * 50 + world.spawns[200:]
    assert swarm.spawn_fraction(world) == (200, 0.25)
    assert swarm.scarce(c, s, 100, world)
    world.spawns = [SPAWN_NEVER] * 100 + [SPAWN_YES] * 100 + world.spawns[200:]
    assert not swarm.scarce(c, s, 100, world)                 # half the tiles spawn (default: all)
    assert swarm.scarce(c, s, 100)                            # no world: the units test alone
