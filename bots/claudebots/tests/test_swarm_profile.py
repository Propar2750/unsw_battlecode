"""claudeswarm1's swarm profile: config.apply_swarm_profile switches the fields in
Config._SWARM_KEYS to their swarm_ twins (the small-map profile's keys win on small
maps), sets the unit cap and turns the opening split rush on for every map
(config.split_cooldown_now). Skipped for bots without it."""
import pytest

from cb import config as config_mod

if not hasattr(config_mod, "apply_swarm_profile"):
    pytest.skip("this bot has no swarm profile", allow_module_level=True)

from types import SimpleNamespace

from cb.config import Config, apply_map_profile, apply_swarm_profile, split_cooldown_now


def snap(rnd, units, w=32, h=32):
    return SimpleNamespace(round=rnd, unit_count=units, w=w, h=h)


def swarm(w, h, limit=64, **over):
    cfg = Config(**over)
    apply_map_profile(cfg, w, h)
    apply_swarm_profile(cfg, w, h, limit)
    return cfg


def test_big_map_takes_every_swarm_twin_and_the_cap():
    cfg = swarm(64, 64)
    assert cfg.swarm_active and cfg.swarm_unit_cap == 64          # ceil(4096 / 12) = 342 > 64
    assert cfg.split_max_units == 64
    for key in Config._SWARM_KEYS:
        assert getattr(cfg, key) == getattr(Config, "swarm_" + key), key


def test_cap_follows_the_area():
    # claudeswarm4's default is swarm_cells_per_dragon 0 (the unit limit); the area rule is pinned here
    cfg = swarm(32, 16, swarm_cells_per_dragon=12)               # 512 / 12 -> 43
    assert cfg.swarm_unit_cap == 43 and cfg.split_max_units == 43
    cfg = swarm(11, 11, swarm_cells_per_dragon=12)               # 121 / 12 -> 11 (never lowers split_max_units)
    assert cfg.swarm_unit_cap == 11 and cfg.split_max_units == Config.split_max_units


def test_small_map_keeps_its_own_values_for_shared_keys():
    cfg = swarm(16, 16)
    assert cfg.small_map_active
    assert cfg.emergency_reserve_units == Config.small_emergency_reserve_units
    assert cfg.emergency_reserve_min_length == Config.small_emergency_reserve_min_length
    assert cfg.sprint_min_gain == Config.small_sprint_min_gain
    assert cfg.value_explore == Config.swarm_value_explore       # not a small-map key


def test_profile_off_changes_nothing():
    cfg = Config(swarm_profile=False)
    assert not apply_swarm_profile(cfg, 64, 64, 64)
    assert cfg == Config(swarm_profile=False)


def test_bad_unit_limit_reads_as_64():
    assert swarm(64, 64, limit=0).swarm_unit_cap == 64


def test_rush_cooldown_until_the_cap_or_the_round_limit():
    cfg = swarm(32, 32)                                          # cap ceil(1024 / 12) = 86 -> 64
    assert split_cooldown_now(cfg, snap(0, 1)) == cfg.swarm_split_cooldown
    assert split_cooldown_now(cfg, snap(cfg.swarm_rush_rounds, 63)) == cfg.swarm_split_cooldown
    assert split_cooldown_now(cfg, snap(cfg.swarm_rush_rounds + 1, 5)) == cfg.split_cooldown
    assert split_cooldown_now(cfg, snap(10, 64)) == cfg.split_cooldown


def test_config_alone_is_claudebot10():
    cfg = Config()
    assert not cfg.swarm_active and split_cooldown_now(cfg, snap(0, 1)) == cfg.split_cooldown
    assert not cfg.spread_enabled and cfg.blind_portal_idle_turns == 0


def test_small_maps_can_stay_claudebot10():
    cfg = Config(swarm_small_maps=False)
    apply_map_profile(cfg, 16, 16)
    before = repr(cfg)
    assert not apply_swarm_profile(cfg, 16, 16, 64) and repr(cfg) == before
    big = Config(swarm_small_maps=False)
    apply_map_profile(big, 32, 32)
    assert apply_swarm_profile(big, 32, 32, 64) and big.swarm_active
