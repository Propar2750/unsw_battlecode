"""Protocol-3 sonar: candidate facts, bounded missions, and locally checked coordination.

The four-bit team code is a format filter, never authentication. All coordinates
use six bits per axis; only sender_id8 deliberately compresses an engine ID.
Static packets never carry identity/time and never update dynamic map evidence.
"""
from collections import namedtuple, deque
import hyperparameters as hp

PORTAL_ENDPOINT, STATIC_EDGES, CHILD_ASSIGN, ALLY_STATUS = range(4)
MERGE_OFFER, MERGE_READY, FACT_ACK, EXT_FRAGMENT, PORTAL_PAIR = range(4, 9)
NORMAL, PORTAL_EXPLORER, PORTAL_COURIER, ATTACKER, DEFENDER = range(5)
Packet = namedtuple('Packet', 'kind data sender_id8 sent_round', defaults=(None, None))
ReceivedEvents = namedtuple('ReceivedEvents', 'assignments static_changes peers')
RoleDecision = namedtuple('RoleDecision', 'action value', defaults=(None,))
SendSummary = namedtuple('SendSummary', 'direction kind key route')


def uint(value, bits):
    if type(value) is not int or not 0 <= value < 1 << bits:
        raise ValueError('unsigned field out of range')
    return value


def tile12(x, y, width, height):
    uint(x, 6); uint(y, 6)
    if not 1 <= width <= 64 or not 1 <= height <= 64 or x >= width or y >= height:
        raise ValueError('coordinate outside board')
    return y << 6 | x


def tile_index(value, width, height):
    uint(value, 12)
    tile12(value & 63, value >> 6, width, height)
    return (value >> 6) * width + (value & 63)


def canonical_edge(idx, direction, width, height):
    uint(direction, 2)
    if type(idx) is not int or not 0 <= idx < width * height:
        raise ValueError('tile outside board')
    x, y = idx % width, idx // width
    if direction == 1:
        x = (x + 1) % width
    elif direction == 2:
        y = (y + 1) % height
    return tile12(x, y, width, height) << 1 | (direction & 1)


def edge_slot(edge, width, height):
    uint(edge, 13)
    return tile_index(edge >> 1, width, height) * 4 + (3 if edge & 1 else 0)


def pack_header(team_code, kind, payload56):
    return uint(team_code, 4) << 60 | uint(kind, 4) << 56 | uint(payload56, 56)


def unpack_header(word):
    uint(word, 64)
    return word >> 60, (word >> 56) & 15, word & ((1 << 56) - 1)


# Listed most significant first; each schema totals exactly 56 bits.
_SCHEMAS = {
    PORTAL_ENDPOINT: (('edge', 13), ('portal_id', 42), ('urgent', 1)),
    CHILD_ASSIGN: (('round', 9), ('child_head', 12), ('role', 3), ('goal', 13), ('flags', 3), ('context', 16)),
    ALLY_STATUS: (('sender_id8', 8), ('round', 9), ('head', 12), ('length', 13), ('tail', 12), ('flags', 2)),
    MERGE_OFFER: (('sender_id8', 8), ('round', 9), ('collector_head', 12), ('donor_head', 12), ('token', 8), ('flags', 7)),
    MERGE_READY: (('sender_id8', 8), ('round', 9), ('collector_head', 12), ('donor_head', 12), ('token', 8), ('flags', 7)),
    FACT_ACK: (('sender_id8', 8), ('round', 9), ('head', 12), ('fact_digest', 27)),
    EXT_FRAGMENT: (('origin_head', 12), ('transfer', 4), ('index', 3), ('final', 1), ('chunk', 36)),
    PORTAL_PAIR: (('edge_a', 13), ('edge_b', 13), ('portal_id', 29), ('urgent', 1)),
}


def _child_goal(role, data, w, h):
    goal, flags, context = data['goal'], data['flags'], data['context']
    if flags not in (0, 1) or (not flags and context):
        raise ValueError('reserved child flags/context')
    if role == NORMAL:
        if context or (not flags and goal):
            raise ValueError('normal context')
        tile_index(goal, w, h)
    elif role == PORTAL_EXPLORER:
        edge_slot(goal, w, h)
    elif role == PORTAL_COURIER:
        edge_slot(goal, w, h)
        if flags:
            edge_slot(context, w, h)
            if goal == context or (goal & 1) != (context & 1):
                raise ValueError('invalid courier pair')
    elif role == ATTACKER:
        tile_index(goal, w, h)
    else:
        raise ValueError('unsupported child role')
    return data


def encode_child_normal(data, w, h): return _child_goal(NORMAL, data, w, h)
def decode_child_normal(data, w, h): return _child_goal(NORMAL, data, w, h)
def encode_child_portal_explorer(data, w, h): return _child_goal(PORTAL_EXPLORER, data, w, h)
def decode_child_portal_explorer(data, w, h): return _child_goal(PORTAL_EXPLORER, data, w, h)
def encode_child_portal_courier(data, w, h): return _child_goal(PORTAL_COURIER, data, w, h)
def decode_child_portal_courier(data, w, h): return _child_goal(PORTAL_COURIER, data, w, h)
def encode_child_attacker(data, w, h): return _child_goal(ATTACKER, data, w, h)
def decode_child_attacker(data, w, h): return _child_goal(ATTACKER, data, w, h)
_CHILD_ENCODERS = (encode_child_normal, encode_child_portal_explorer, encode_child_portal_courier, encode_child_attacker)
_CHILD_DECODERS = (decode_child_normal, decode_child_portal_explorer, decode_child_portal_courier, decode_child_attacker)


def _validate(kind, data, w, h, decoding=False):
    if not 1 <= w <= 64 or not 1 <= h <= 64:
        raise ValueError('unsupported board')
    for name in ('head', 'tail', 'child_head', 'collector_head', 'donor_head', 'origin_head'):
        if name in data:
            tile_index(data[name], w, h)
    for name in ('edge', 'edge_a', 'edge_b'):
        if name in data:
            edge_slot(data[name], w, h)
    if 'round' in data and data['round'] > 500:
        raise ValueError('round out of range')
    if kind == PORTAL_PAIR and (data['edge_a'] >= data['edge_b'] or (data['edge_a'] & 1) != (data['edge_b'] & 1)):
        raise ValueError('pair must be canonical, distinct and parallel')
    if kind == CHILD_ASSIGN:
        role = data['role']
        if role >= len(_CHILD_ENCODERS):
            raise ValueError('unsupported child role')
        (_CHILD_DECODERS if decoding else _CHILD_ENCODERS)[role](data, w, h)
    elif kind == ALLY_STATUS:
        if not 2 <= data['length'] <= w * h or (not data['flags'] & 1 and data['tail']):
            raise ValueError('invalid status')
    elif kind == MERGE_OFFER and data['flags'] not in (0, 1):
        raise ValueError('reserved offer flags')
    elif kind == MERGE_READY and data['flags']:
        raise ValueError('reserved ready flags')
    elif kind == EXT_FRAGMENT:
        if data['index'] > 2 or data['final'] != int(data['index'] == 2):
            raise ValueError('invalid fragment index/final')
    return data


def _encode_fields(kind, data, w, h):
    schema = _SCHEMAS[kind]
    if set(data) != {name for name, _ in schema}:
        raise ValueError('wrong fields for subcase')
    bits = 0
    for name, width in schema:
        bits = bits << width | uint(data[name], width)
    _validate(kind, data, w, h)
    return bits


def _decode_fields(kind, bits, w, h):
    uint(bits, 56)
    data = {}
    for name, width in reversed(_SCHEMAS[kind]):
        data[name] = bits & ((1 << width) - 1)
        bits >>= width
    return _validate(kind, data, w, h, True)


def encode_portal_endpoint(data, w, h): return _encode_fields(PORTAL_ENDPOINT, data, w, h)
def decode_portal_endpoint(bits, w, h): return _decode_fields(PORTAL_ENDPOINT, bits, w, h)
def encode_portal_pair(data, w, h): return _encode_fields(PORTAL_PAIR, data, w, h)
def decode_portal_pair(bits, w, h): return _decode_fields(PORTAL_PAIR, bits, w, h)
def encode_child_assignment(data, w, h): return _encode_fields(CHILD_ASSIGN, data, w, h)
def decode_child_assignment(bits, w, h): return _decode_fields(CHILD_ASSIGN, bits, w, h)
def encode_ally_status(data, w, h): return _encode_fields(ALLY_STATUS, data, w, h)
def decode_ally_status(bits, w, h): return _decode_fields(ALLY_STATUS, bits, w, h)
def encode_merge_offer(data, w, h): return _encode_fields(MERGE_OFFER, data, w, h)
def decode_merge_offer(bits, w, h): return _decode_fields(MERGE_OFFER, bits, w, h)
def encode_merge_ready(data, w, h): return _encode_fields(MERGE_READY, data, w, h)
def decode_merge_ready(bits, w, h): return _decode_fields(MERGE_READY, bits, w, h)
def encode_fact_ack(data, w, h): return _encode_fields(FACT_ACK, data, w, h)
def decode_fact_ack(bits, w, h): return _decode_fields(FACT_ACK, bits, w, h)
def encode_ext_fragment(data, w, h): return _encode_fields(EXT_FRAGMENT, data, w, h)
def decode_ext_fragment(bits, w, h): return _decode_fields(EXT_FRAGMENT, bits, w, h)


def encode_static_edges(data, w, h):
    if set(data) != {'entries'} or not 1 <= len(data['entries']) <= 4:
        raise ValueError('one to four static facts required')
    entries = {}
    for edge, state in data['entries']:
        edge_slot(edge, w, h); uint(state, 1)
        if edge in entries and entries[edge] != state:
            raise ValueError('conflicting edges')
        entries[edge] = state
    ordered = sorted(entries.items())
    ordered += [ordered[-1]] * (4 - len(ordered))
    bits = 0
    for edge, state in ordered:
        bits = bits << 14 | edge << 1 | state
    return bits


def decode_static_edges(bits, w, h):
    uint(bits, 56)
    entries = tuple(((bits >> shift) >> 1 & 8191, (bits >> shift) & 1) for shift in (42, 28, 14, 0))
    data = {'entries': entries}
    if encode_static_edges(data, w, h) != bits:
        raise ValueError('noncanonical static packet')
    return {'entries': tuple(dict(entries).items())}


_ENCODERS = (encode_portal_endpoint, encode_static_edges, encode_child_assignment,
             encode_ally_status, encode_merge_offer, encode_merge_ready,
             encode_fact_ack, encode_ext_fragment, encode_portal_pair)
_DECODERS = (decode_portal_endpoint, decode_static_edges, decode_child_assignment,
             decode_ally_status, decode_merge_offer, decode_merge_ready,
             decode_fact_ack, decode_ext_fragment, decode_portal_pair)


def encode(kind, fields, team_code, width, height):
    uint(kind, 4)
    if kind >= len(_ENCODERS):
        raise ValueError('unsupported kind')
    return pack_header(team_code, kind, _ENCODERS[kind](fields, width, height))


def decode(word, now, team_code, width, height):
    try:
        code, kind, payload = unpack_header(word)
        if code != uint(team_code, 4) or kind >= len(_DECODERS):
            return None
        data = _DECODERS[kind](payload, width, height)
        sent = data.get('round')
        if sent is not None and not 0 <= now - sent <= (0 if kind == CHILD_ASSIGN else 1):
            return None
        return Packet(kind, data, data.get('sender_id8'), sent)
    except (ValueError, TypeError, KeyError):
        return None


def endpoint_fragments(edge, portal_id, urgent, origin_head, transfer, w, h):
    edge_slot(edge, w, h); uint(portal_id, 64); uint(urgent, 1)
    # type=0, body length=78; 87 bits plus 21 zero padding bits.
    record = (((78 << 13 | edge) << 64 | portal_id) << 1 | urgent) << 21
    return [dict(origin_head=origin_head, transfer=transfer, index=i, final=int(i == 2),
                 chunk=record >> (72 - i * 36) & ((1 << 36) - 1)) for i in range(3)]


def decode_endpoint_record(chunks, w, h):
    bits = (chunks[0] << 72) | (chunks[1] << 36) | chunks[2]
    if bits & ((1 << 21) - 1):
        return None
    bits >>= 21
    urgent = bits & 1; bits >>= 1
    pid = bits & ((1 << 64) - 1); bits >>= 64
    edge = bits & 8191; bits >>= 13
    if bits != 78:
        return None
    try:
        edge_slot(edge, w, h)
    except ValueError:
        return None
    return edge, pid, urgent
