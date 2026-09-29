import pytest
from sonar_world import SonarWorld


@pytest.mark.parametrize('coords,delivered', [
    ('4 3 3 3 2 3 1 3', True),  # straight
    ('4 3 3 3 3 4 2 4', False),  # bent at split boundary
    ('2 3 1 3 0 3 12 3', True), # wrapped
])
def test_engine_newborn_receives_u64_before_first_reply(coords, delivered):
    world = SonarWorld(f'MAP 13 7\nTILE_COUNT 0\nEDGE_COUNT 0\nDRAGON_COUNT 2\nDRAGON 0 4 {coords}\nDRAGON 1 2 10 1 11 1\n')
    world.run(lambda i, r, text: 'SPLIT 2\nSONAR W 18446744073709551615' if i == 0 else '')
    assert world.inbox(2) == ([2**64 - 1] if delivered else [])


def test_engine_fatal_action_suppresses_sonar():
    world = SonarWorld('MAP 13 7\nTILE_COUNT 0\nEDGE_COUNT 0\nDRAGON_COUNT 2\nDRAGON 0 4 4 3 3 3 2 3 1 3\nDRAGON 1 2 10 3 11 3\n')
    world.run(lambda i, r, text: 'MOVE W\nSONAR E 42' if i == 0 else '')
    assert world.inbox(1) == []
