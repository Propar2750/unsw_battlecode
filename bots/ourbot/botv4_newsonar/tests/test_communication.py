"""Migration: the legacy wire format and proximity suicide are completely removed."""
from pathlib import Path
import main
from conftest import FakeCt
from test_main import setup, run_turn


def test_legacy_file_and_entry_points_removed():
    assert not Path(main.__file__).with_name('communication.py').exists()
    assert not hasattr(main, 'send_status')
    assert not hasattr(main, 'merging')


def test_old_or_hostile_message_never_causes_proximity_suicide():
    ct = FakeCt(10, 10, (5,5), pearl_time=50)
    ct.set_body([(5,5),(5,6),(5,7)])
    ct.pearls.add((7,5))
    ct.sonar_in = [2**64-1, 12345]
    setup(ct)
    run_turn(ct, 450)
    assert ct.sent == ['MOVE E']
