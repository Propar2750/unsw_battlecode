"""Golden tests: the Python decoder must reproduce the official JS decoder's dump exactly."""

import gzip
import json
from pathlib import Path

import pytest

from tools.replayview.decode import ReplayError, decode, to_json

GOLDEN = Path(__file__).parent / "golden"
NAMES = sorted(p.stem for p in GOLDEN.glob("*.replay"))


def _golden(name: str) -> dict:
    plain = GOLDEN / f"{name}.json"
    if plain.exists():
        return json.loads(plain.read_text())
    return json.loads(gzip.decompress((GOLDEN / f"{name}.json.gz").read_bytes()))


def test_all_fixtures_present():
    assert NAMES == ["arena", "autarky1", "autarky2", "colosseum"]


@pytest.mark.parametrize("name", NAMES)
def test_matches_official_decoder(name):
    got = to_json(decode((GOLDEN / f"{name}.replay").read_bytes()))
    want = _golden(name)
    # Compare piecewise first so a failure points at the first differing part.
    for key in want:
        if key == "rounds":
            continue
        assert got[key] == want[key], key
    assert len(got["rounds"]) == len(want["rounds"])
    for g, w in zip(got["rounds"], want["rounds"]):
        assert g == w, f"round {w['round']}"
    assert got == want


def test_model_basics():
    m = decode((GOLDEN / "arena.replay").read_bytes())
    assert (m.team_a, m.team_b) == ("bots/botv1", "bots/claudebots/claudebot9")
    assert m.result.winner == "B"
    assert m.rounds[0].round == 0
    deaths = [e for r in m.rounds for e in r.events if e.type == "dragon_death"]
    assert deaths and all(e.reason for e in deaths)
    # A dragon that dies in a round is gone from that round's state_after.
    for r in m.rounds:
        for e in r.events:
            if e.type == "dragon_death":
                assert r.state_after.dragon(e.id) is None
            if e.type == "dragon_split":
                assert r.state_after.dragon(e.child_id) is not None


@pytest.mark.parametrize("cut", [0, 1, 7, 100, 1000, -1, -100])
def test_truncated_raises(cut):
    data = (GOLDEN / "arena.replay").read_bytes()
    data = data[:cut]
    with pytest.raises(ReplayError):
        decode(data)


@pytest.mark.parametrize("seed", range(5))
def test_garbage_raises(seed):
    import random

    rng = random.Random(seed)
    data = bytes(rng.randrange(256) for _ in range(4096))
    with pytest.raises(ReplayError):
        decode(data)


def test_text_file_raises():
    with pytest.raises(ReplayError):
        decode(b"MAP 11 11\nTILE_COUNT 0\n")


def test_error_has_offset():
    with pytest.raises(ReplayError) as info:
        decode(b"")
    assert info.value.offset == 0
