"""claudeswarm4: idle blind-portal crossing needs no team size (blind_portal_min_units 1): on
the ladder's Portals map our three 3-long dragons (which cannot split) never crossed.
Skipped unless the bot under test is claudeswarm4."""
import pytest

from cb.config import Config
if not Config.version.startswith("claudeswarm4"):
    pytest.skip("claudeswarm4 only", allow_module_level=True)

from cb.config import apply_map_profile, apply_swarm_profile
from tests.test_swarm_blind import W, H, board, decide
from cb import geometry as g


def test_a_lone_idle_dragon_takes_the_unseen_portal_with_the_swarm_profile():
    c = Config(split_voluntary=False)
    apply_map_profile(c, 32, 16)
    apply_swarm_profile(c, 32, 16, 64)
    c.split_voluntary = False
    assert c.blind_portal_min_units <= 1 and c.blind_portal_idle_turns > 0
    dec, _ = decide(c, idle=c.blind_portal_idle_turns, b=board())
    assert dec.reason == "blind-portal" and dec.action.dirs == [g.N]
