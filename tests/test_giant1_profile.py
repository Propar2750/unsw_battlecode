"""claudegiant1's giant profile: config.apply_giant_profile (big maps only, after the
small-map profile), giant.scout_ok and giant.may_explore, and choose_split's
`voluntary` override. Skipped unless the bot under test has cb/giant.py."""
import pytest

giant = pytest.importorskip("cb.giant")

from types import SimpleNamespace

from cb.config import Config, apply_giant_profile, apply_map_profile, apply_merge_profile
from cb.merge import ROLE_CHAMPION, ROLE_FEEDER, ROLE_NORMAL


def profiled(w, h, **over):
    cfg = Config(**over)
    apply_map_profile(cfg, w, h)
    apply_merge_profile(cfg)
    apply_giant_profile(cfg)
    return cfg


def test_config_defaults_stay_claudebot13():
    cfg = Config()
    assert not cfg.giant_active and cfg.split_voluntary and cfg.merge_champion_round == 380
    assert cfg.threat_min_length == 20 and cfg.sprint_min_units == 3


def test_big_map_takes_every_giant_twin():
    cfg = profiled(48, 24)
    assert cfg.giant_active and not cfg.small_map_active
    for key in Config._GIANT_KEYS:
        assert getattr(cfg, key) == getattr(cfg, "giant_" + key), key
    assert not cfg.split_voluntary and cfg.merge_champion_round == 0 and cfg.threat_min_length == 8


def test_small_map_keeps_the_small_profile():
    cfg = profiled(16, 16)
    assert cfg.small_map_active and not cfg.giant_active and cfg.split_voluntary
    assert cfg.merge_champion_round == 380


def test_profile_off_leaves_cfg_untouched():
    cfg = profiled(64, 64, giant_profile=False)
    assert not cfg.giant_active and cfg == profiled(64, 64, giant_profile=False)
    assert cfg.split_voluntary and cfg.threat_min_length == 20


def test_scout_ok_gates():
    cfg = profiled(64, 64, giant_scouts=1, giant_scout_rounds=40)
    assert giant.scout_ok(cfg, 5, 0, 0)
    assert not giant.scout_ok(cfg, 5, 0, 1)          # used up
    assert not giant.scout_ok(cfg, 40, 0, 0)         # too late
    assert not giant.scout_ok(cfg, 5, 3, 0)          # a split child never scouts
    assert not giant.scout_ok(cfg, 5, None, 0)
    assert not giant.scout_ok(profiled(64, 64), 5, 0, 0)          # default: no scouts
    assert not giant.scout_ok(profiled(16, 16, giant_scouts=2), 5, 0, 0)   # small map: not giant


def test_may_explore():
    plain = Config()
    assert giant.may_explore(plain, ROLE_NORMAL, 100)
    assert not giant.may_explore(plain, ROLE_CHAMPION, 5)
    cfg = profiled(64, 64, giant_portal_max_length=24)
    assert giant.may_explore(cfg, ROLE_CHAMPION, 23) and giant.may_explore(cfg, ROLE_NORMAL, 5)
    assert not giant.may_explore(cfg, ROLE_CHAMPION, 24)
    assert not giant.may_explore(cfg, ROLE_FEEDER, 5)
    assert giant.may_explore(profiled(64, 64, giant_portal_max_length=0), ROLE_NORMAL, 500)


def test_choose_split_voluntary_override_only_gates_the_switch():
    from cb.split import choose_split
    cfg = profiled(64, 64)
    snap = SimpleNamespace(round=500, unit_count=1, unit_limit=64, length=10)
    # split_voluntary is off in the profile; True passes the switch but the late round still refuses
    assert choose_split(None, None, snap, [], cfg, 99, True, None) == 0
    assert choose_split(None, None, snap, [], cfg, 99, True, None, True) == 0
