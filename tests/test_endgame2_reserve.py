"""lab/endgame's unit reserve (cb/split.py emergency_allowed, Config.emergency_reserve_units):
short dragons stop emergency-splitting near the unit limit so long dragons keep a legal split.
Skipped for bots without Config.emergency_reserve_units."""
import pytest

from cb.config import Config
from cb.split import emergency_allowed

if not hasattr(Config, "emergency_reserve_units"):
    pytest.skip("this bot has no emergency unit reserve", allow_module_level=True)


# feat/c10-champion moved the reserve exemption to 48 by default; these tests pin claudebot8's
# rule (exempt from emergency_split_long_length on)
OLD_RESERVE = {"emergency_reserve_min_length": 0} if hasattr(Config, "emergency_reserve_min_length") else {}

class Snap:
    def __init__(self, length, units, limit=64):
        self.length, self.unit_count, self.unit_limit = length, units, limit


def test_short_dragon_stops_inside_reserve():
    cfg = Config(emergency_reserve_units=8, **OLD_RESERVE)
    assert emergency_allowed(Snap(6, 55), cfg)
    assert not emergency_allowed(Snap(6, 56), cfg)
    assert not emergency_allowed(Snap(9, 63), cfg)


def test_long_dragon_uses_reserve():
    cfg = Config(emergency_reserve_units=8, **OLD_RESERVE)
    assert emergency_allowed(Snap(10, 56), cfg)
    assert emergency_allowed(Snap(30, 63), cfg)
    assert not emergency_allowed(Snap(30, 64), cfg)   # at the limit a split is illegal


def test_reserve_off_is_claudebot8():
    cfg = Config(emergency_reserve_units=0)
    assert emergency_allowed(Snap(6, 63), cfg)


def test_no_long_exemption_means_everyone_stops():
    cfg = Config(emergency_reserve_units=8, emergency_split_long_length=0, **OLD_RESERVE)
    assert not emergency_allowed(Snap(100, 60), cfg)
