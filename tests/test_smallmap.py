"""Small-map profile (claudebot10 on): config.apply_map_profile switches the fields in
Config._SMALL_KEYS to their small_ values on maps of at most small_map_area tiles, and
config.split_cooldown_now shortens the voluntary split cooldown during the opening rush.
Skipped for bots without it."""
import pytest

from cb import config as config_mod

if not hasattr(config_mod.Config, "small_map_profile"):
    pytest.skip("this bot has no small-map profile", allow_module_level=True)

from types import SimpleNamespace

from cb.actions import Split
from cb.budget import Budget
from cb.config import Config, apply_map_profile, split_cooldown_now
from cb.strategy import Brain
from cb.vision import observe
from cb.world import WorldMap
from tests.test_split_policy import cfg as split_cfg
from tests.test_split_policy import open_board
from tests.fakes import FakeController, make_game


def snap(rnd, units, w=11, h=11):
    return SimpleNamespace(round=rnd, unit_count=units, w=w, h=h)


# ------------------------------------------------------------------ apply_map_profile

@pytest.mark.parametrize("w,h", [(10, 10), (11, 11), (12, 12), (14, 14), (16, 16)])
def test_profile_applies_at_or_below_the_area(w, h):
    cfg = Config()
    assert w * h <= cfg.small_map_area
    assert apply_map_profile(cfg, w, h) and cfg.small_map_active
    for key in Config._SMALL_KEYS:
        assert getattr(cfg, key) == getattr(Config, "small_" + key)
    assert cfg.trap_fill_margin == cfg.small_trap_fill_margin
    assert cfg.sprint_max_enemy_heads == cfg.small_sprint_max_enemy_heads


@pytest.mark.parametrize("w,h", [(17, 16), (11, 24), (20, 20), (32, 32), (64, 64)])
def test_profile_leaves_bigger_maps_untouched(w, h):
    cfg = Config()
    assert w * h > cfg.small_map_area
    assert not apply_map_profile(cfg, w, h)
    assert cfg == Config() and not cfg.small_map_active


def test_profile_off_leaves_small_maps_untouched():
    cfg = Config(small_map_profile=False)
    assert not apply_map_profile(cfg, 10, 10)
    assert cfg == Config(small_map_profile=False)


def test_threshold_is_inclusive():
    cfg = Config(small_map_area=120)
    assert not apply_map_profile(cfg, 11, 11)
    cfg = Config(small_map_area=121)
    assert apply_map_profile(cfg, 11, 11)


def test_profile_is_per_instance():
    cfg = Config()
    apply_map_profile(cfg, 10, 10)
    assert Config().trap_fill_margin == Config.trap_fill_margin and not Config().small_map_active


# ------------------------------------------------------------------ split_cooldown_now

def test_rush_cooldown_while_round_and_units_are_below_the_limits():
    cfg = Config()
    apply_map_profile(cfg, 11, 11)          # 121 tiles: ceil(121 / 12) = 11 dragons
    assert split_cooldown_now(cfg, snap(0, 1)) == cfg.small_split_cooldown
    assert split_cooldown_now(cfg, snap(cfg.small_rush_rounds, 10)) == cfg.small_split_cooldown


def test_rush_ends_after_the_round_limit():
    cfg = Config()
    apply_map_profile(cfg, 11, 11)
    assert split_cooldown_now(cfg, snap(cfg.small_rush_rounds + 1, 1)) == cfg.split_cooldown


def test_rush_ends_at_the_unit_target():
    cfg = Config()
    apply_map_profile(cfg, 11, 11)
    assert split_cooldown_now(cfg, snap(10, 11)) == cfg.split_cooldown
    cfg = Config()
    apply_map_profile(cfg, 12, 12)          # 144 tiles: exactly 12 dragons
    assert split_cooldown_now(cfg, snap(10, 11, 12, 12)) == cfg.small_split_cooldown
    assert split_cooldown_now(cfg, snap(10, 12, 12, 12)) == cfg.split_cooldown


def test_no_rush_without_the_profile():
    cfg = Config()
    apply_map_profile(cfg, 32, 32)
    assert split_cooldown_now(cfg, snap(0, 1, 32, 32)) == cfg.split_cooldown
    assert split_cooldown_now(Config(), snap(0, 1)) == Config.split_cooldown   # never applied


# ------------------------------------------------------------------ Brain wiring

def brain_on_arena(profile: bool):
    board = open_board()                    # arena.map, 11x11, our dragon of length 10
    world = WorldMap(board.w, board.h)
    cfg = split_cfg()
    if profile:
        assert apply_map_profile(cfg, board.w, board.h)
    return board, world, Brain(cfg, world)


def decide(board, world, brain, rnd):
    return brain.decide(observe(FakeController(board, 0), make_game(board, rnd), world), Budget(10**12, 10**12))


@pytest.mark.parametrize("profile,splits", [(True, True), (False, False)])
def test_brain_splits_again_after_the_rush_cooldown(profile, splits):
    board, world, brain = brain_on_arena(profile)
    brain.split_round = 30
    dec = decide(board, world, brain, 30 + brain.cfg.small_split_cooldown)
    assert (dec.reason == "split" and isinstance(dec.action, Split)) == splits


def test_a_fresh_process_in_the_rush_waits_only_the_rush_cooldown():
    board, world, brain = brain_on_arena(True)
    assert decide(board, world, brain, 30).reason != "split"      # a child: waits
    assert brain.split_round == 30
    brain.last_moves = []                   # the fake board did not move; keep our body as it is
    assert decide(board, world, brain, 31).reason == "split"


def test_after_the_rush_a_split_waits_the_normal_cooldown():
    board, world, brain = brain_on_arena(True)
    rnd = brain.cfg.small_rush_rounds + 5
    brain.split_round = rnd - brain.cfg.small_split_cooldown
    assert decide(board, world, brain, rnd).reason != "split"
