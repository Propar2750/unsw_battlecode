"""claudeswarm4's economy (the ladder meta): with the swarm profile every dragon of 4+ splits
all game while the team is below the unit limit: no area cap, no round cut-off, no unit
reserve, no food-poor rule. Skipped unless the bot under test is claudeswarm4."""
import pytest

from cb.config import Config
if not Config.version.startswith("claudeswarm4"):
    pytest.skip("claudeswarm4 only", allow_module_level=True)

from types import SimpleNamespace

from cb import geometry as g
from cb.actions import Split
from cb.budget import Budget
from cb.config import apply_map_profile, apply_swarm_profile, split_cooldown_now
from cb.split import emergency_allowed, reserve_blocks
from cb.strategy import Brain
from cb.vision import Part, Snapshot
from cb.world import WorldMap

W, H = 60, 40


def I(x, y):
    return (y % H) * W + x % W


def swarm_cfg(w=W, h=H, **over):
    cfg = Config(**over)
    apply_map_profile(cfg, w, h)
    apply_swarm_profile(cfg, w, h, 64)
    return cfg


def test_profile_splits_to_the_unit_limit_all_game():
    cfg = swarm_cfg()
    assert cfg.swarm_unit_cap == 64 and cfg.split_max_units == 64
    assert cfg.split_stop_round >= 500 and cfg.scarce_units == 0 and cfg.emergency_reserve_units == 0
    s = SimpleNamespace(round=480, unit_count=63, w=W, h=H)
    assert split_cooldown_now(cfg, s) == cfg.swarm_split_cooldown == 1
    s.unit_count = 64
    assert split_cooldown_now(cfg, s) == cfg.split_cooldown        # at the limit: no rush (no split is legal)


def test_short_dragons_enter_pearl_rooms_with_a_small_margin():
    cfg = swarm_cfg()
    assert cfg.pearl_room_max_length >= 4 and cfg.trap_fill_margin == 1
    assert swarm_cfg(16, 16).trap_fill_margin == Config.small_trap_fill_margin   # small maps keep theirs
    assert Config().pearl_room_max_length == 0                                      # off without the profile


def test_small_ladder_maps_get_the_unit_limit_too():
    cfg = swarm_cfg(32, 16)                                         # Portals, Prisoners Dilemma
    assert cfg.swarm_unit_cap == 64


def test_no_reserve_blocks_escape_splits_near_the_limit():
    cfg = swarm_cfg()
    s = SimpleNamespace(round=200, unit_count=60, unit_limit=64, length=5)
    assert not reserve_blocks(s, cfg)
    assert emergency_allowed(s, cfg)
    s.unit_count = 64
    assert not emergency_allowed(s, cfg)                           # an illegal split kills the parent


def _brain_turn(cfg, rnd, units):
    world = WorldMap(W, H)
    world.last_seen = [0] * (W * H)          # the open water around us has been seen
    parts = [Part(I(10, 10 + i), 5, True, i == 0, g.N) for i in range(4)]
    brain = Brain(cfg, world)
    brain.split_round = 0
    brain.body.segments = [p.idx for p in parts]
    s = Snapshot(rnd, 5, "A", 4, units, 64, g.N, I(10, 10), parts, g.window_indices(I(10, 10), 3, W, H), [], W, H)
    return brain.decide(s, Budget(10 ** 15, 10 ** 15))


def test_a_four_long_dragon_splits_two_two_late_and_near_the_limit():
    cfg = swarm_cfg(merge_enabled=False)
    cfg.merge_enabled = False
    d = _brain_turn(cfg, 470, 60)
    assert d.reason == "split" and isinstance(d.action, Split) and d.action.count == 2
    d = _brain_turn(cfg, 470, 64)
    assert d.reason != "split"
