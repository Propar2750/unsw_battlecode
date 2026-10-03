"""claudeswarm1's sonar gossip: cb/comms.py (word layout, Gossip merge rules, outgoing
slots), protocol 3 parsing (ECHOES) and the Brain wiring (Decision.sonar). Skipped for
bots without a Gossip."""
import io

import pytest

comms = pytest.importorskip("cb.comms")
if not hasattr(comms, "Gossip"):
    pytest.skip("this bot has no sonar gossip", allow_module_level=True)

from cb import geometry as g
from cb import protocol
from cb.budget import Budget
from cb.comms import T_CHAMP, T_ENEMY, Gossip, decode, encode
from cb.config import Config
from cb.strategy import Brain
from cb.vision import Part, Snapshot
from cb.world import WorldMap

W = H = 20


def I(x, y):
    return y * W + x


def gossip(**over):
    base = dict(comms_enabled=True)
    base.update(over)
    return Gossip(W, H, Config(**base))


# ------------------------------------------------------------------ words

def test_roundtrip_and_widths():
    word = encode(T_ENEMY, 16000, 300, 63, 5, 499, 3)
    assert 0 <= word < 1 << 64
    assert decode(word) == (T_ENEMY, 16000, 300, 63, 5, 499, 3)
    assert decode(encode(T_CHAMP, 16384 + 7, 5000, 1, 2, 3, 0)) == (T_CHAMP, 7, 4095, 1, 2, 3, 0)
    assert decode(encode(T_CHAMP, 1, -3, 0, 0, 0, 0))[2] == 0
    assert encode(T_CHAMP, 0, 0, 0, 0, 0, 0) == 0


def test_hear_rejects_off_map_future_or_short():
    go = gossip()
    assert go.hear([encode(T_CHAMP, 4, 10, 25, 1, 5, 0)], 10) == 0        # x off the 20-wide map
    assert go.hear([encode(T_CHAMP, 4, 10, 1, 1, 11, 0)], 10) == 0        # from the future
    assert go.hear([encode(T_CHAMP, 4, 1, 1, 1, 5, 0), 0], 10) == 0       # length 1; a zero word
    assert go.champ is None
    assert go.hear([encode(T_CHAMP, 4, 10, 1, 2, 5, 1)], 10) == 1
    assert go.champ == (4, 10, I(1, 2), 5, 1)


# ------------------------------------------------------------------ champion

def test_champion_longest_then_lowest_id_and_newer_records():
    go = gossip()
    go.offer_champ(9, 10, I(1, 1), 5, 0, 5)
    go.offer_champ(3, 9, I(2, 2), 5, 0, 5)                   # shorter: ignored
    assert go.champ[0] == 9
    go.offer_champ(3, 10, I(2, 2), 5, 0, 5)                  # tie: the lower id
    assert go.champ[0] == 3
    go.offer_champ(3, 8, I(4, 4), 6, 2, 6)                   # same dragon, newer: taken even if shorter
    assert go.champ == (3, 8, I(4, 4), 6, 2)
    go.offer_champ(3, 12, I(5, 5), 4, 2, 6)                  # same dragon, older: ignored
    assert go.champ[3] == 6


def test_champion_goes_stale():
    go = gossip(comms_champ_stale=5)
    go.offer_champ(3, 50, I(1, 1), 10, 0, 10)
    assert go.champion(15) is not None and go.champion(16) is None
    go.offer_champ(7, 4, I(2, 2), 16, 0, 16)                 # the stale giant no longer blocks
    assert go.champ[0] == 7
    go.offer_champ(3, 50, I(1, 1), 10, 0, 16)                # a stale claim is never taken
    assert go.champ[0] == 7


# ------------------------------------------------------------------ enemies

def test_enemy_records_min_length_newer_position_max_length():
    go = gossip(comms_enemy_min_length=6)
    go.see_enemy(40, 5, I(1, 1), 10, 0, 10)
    assert go.enemies == {}
    go.see_enemy(40, 9, I(1, 1), 10, 0, 10)
    go.see_enemy(40, 7, I(2, 1), 12, 1, 12)                  # newer: position; length stays 9
    assert go.enemies[40] == (9, I(2, 1), 12, 1)
    go.see_enemy(40, 20, I(0, 0), 11, 1, 12)                 # older but longer: length only
    assert go.enemies[40] == (20, I(2, 1), 12, 1)
    assert go.big_enemies(12) == [(20, 40, I(2, 1), 12, 1)]
    assert go.big_enemies(12 + go.enemy_stale + 1) == []


def test_enemy_table_keeps_the_longest():
    go = gossip(comms_enemy_keep=2, comms_enemy_min_length=2)
    for i, ln in enumerate((5, 9, 7)):
        go.see_enemy(100 + i, ln, I(i, 0), 3, 0, 3)
    assert sorted(go.enemies) == [101, 102]


# ------------------------------------------------------------------ outgoing

def test_outgoing_slots_and_rotation():
    go = gossip()
    assert go.outgoing(3, 0) == []
    go.offer_champ(2, 10, I(3, 4), 3, 1, 3)
    c = encode(T_CHAMP, 2, 10, 3, 4, 3, 1)
    assert go.outgoing(3, 0) == [c, c, c, c]
    go.see_enemy(50, 12, I(7, 8), 3, 2, 3)
    e = encode(T_ENEMY, 50, 12, 7, 8, 3, 2)
    assert go.outgoing(3, 0) == [c, e, c, e]
    go.see_enemy(51, 30, I(9, 9), 3, 0, 3)
    e2 = encode(T_ENEMY, 51, 30, 9, 9, 3, 0)
    assert go.outgoing(3, 0) == [c, e2, c, e]
    assert go.outgoing(3, 1) == [e2, c, e, c]
    fresh = gossip()
    fresh.see_enemy(50, 12, I(7, 8), 3, 2, 3)
    assert fresh.outgoing(3, 0) == [None, e, None, e]


def test_gossip_spreads_between_two_dragons():
    a, b = gossip(), gossip()
    a.offer_champ(1, 30, I(1, 1), 7, 0, 7)
    b.offer_champ(5, 12, I(9, 9), 7, 0, 7)
    b.hear([w for w in a.outgoing(7, 0) if w is not None], 8)
    assert b.champ[0] == 1 and b.champ[1] == 30


# ------------------------------------------------------------------ protocol 3

def test_protocol_reads_echoes_when_present():
    from tests.test_protocol import turn_text
    from tests.fakes import Board, parse_map
    from tests.conftest import ROOT
    board = Board(parse_map(str(ROOT / "maps" / "arena.map")))
    plain = turn_text(board, 0, 5, sonar=(2 ** 63 + 5,))
    head, _, rest = plain.partition(str(2 ** 63 + 5) + "\n")
    text = head + str(2 ** 63 + 5) + "\nECHOES 1 2 0 0 3\n" + rest + turn_text(board, 0, 6, init=False)
    read = io.StringIO(text).readline
    turn = protocol.init(read)
    assert protocol.update(turn, read)
    assert turn.sonar == [2 ** 63 + 5] and turn.echoes == (1, 2, 0, 0, 3)
    first = turn.tile_lines[:]
    assert protocol.update(turn, read)                   # the next block has no ECHOES line
    assert turn.echoes is None and turn.tile_lines == first and len(turn.tile_lines) == 49


def test_end_turn_asks_for_protocol_3(capsys):
    protocol.end_turn()
    assert capsys.readouterr().out == "PROTOCOL 3\nENDTURN\n"


# ------------------------------------------------------------------ Brain wiring

def _snap(sonar=(), rnd=4, parts=None, units=2):
    head = I(5, 5)
    parts = parts or [Part(I(5, 5), 3, True, True, g.E), Part(I(4, 5), 3, True, False, g.E),
                      Part(I(3, 5), 3, True, False, g.E)]
    length = sum(1 for p in parts if p.dragon_id == 3)
    return Snapshot(rnd, 3, "A", length, units, 64, g.E, head, parts, g.window_indices(head, 3, W, H),
                    list(sonar), W, H)


def test_brain_sends_its_own_claim_and_merges_what_it_hears():
    brain = Brain(Config(comms_enabled=True, split_voluntary=False), WorldMap(W, H))
    dec = brain.decide(_snap(), Budget(10 ** 15, 10 ** 15))
    mine = encode(T_CHAMP, 3, 3, 5, 5, 4, g.E)
    assert dec.sonar == [mine] * 4
    longer = encode(T_CHAMP, 9, 40, 1, 1, 3, 0)
    dec = brain.decide(_snap(sonar=[longer], rnd=5), Budget(10 ** 15, 10 ** 15))
    assert brain.gossip.champ[0] == 9 and dec.sonar[0] == longer


def test_brain_records_enemies_in_view_and_is_silent_without_comms():
    enemy = [Part(I(7, 7), 50, False, True, g.W)] + [Part(I(x, 7), 50, False, False, g.W) for x in (8, 9, 10, 11, 12)]
    me = [Part(I(5, 5), 3, True, True, g.E), Part(I(4, 5), 3, True, False, g.E)]
    brain = Brain(Config(comms_enabled=True, split_voluntary=False, trade_enabled=False), WorldMap(W, H))
    brain.decide(_snap(parts=me + enemy), Budget(10 ** 15, 10 ** 15))
    assert 50 in brain.gossip.enemies and brain.gossip.enemies[50][1] == I(7, 7)
    off = Brain(Config(split_voluntary=False), WorldMap(W, H))
    assert off.gossip is None and not off.decide(_snap(), Budget(10 ** 15, 10 ** 15)).sonar
