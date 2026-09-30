"""Protocol-3 sonar: candidate facts, bounded missions, and locally checked coordination.

The four-bit team code is a format filter, never authentication. All coordinates
use six bits per axis; only sender_id8 deliberately compresses an engine ID.
Static packets never carry identity/time and never update dynamic map evidence.
"""
from collections import deque
import hyperparameters as hp
import budget

PORTAL_ENDPOINT, STATIC_EDGES, CHILD_ASSIGN, ALLY_STATUS = range(4)
MERGE_OFFER, MERGE_READY, FACT_ACK, EXT_FRAGMENT, PORTAL_PAIR = range(4, 9)
NORMAL, PORTAL_EXPLORER, PORTAL_COURIER, ATTACKER, DEFENDER = range(5)
class Packet:
    __slots__ = ('kind', 'data', 'sender_id8', 'sent_round')
    def __init__(self, kind, data, sender_id8=None, sent_round=None):
        self.kind, self.data, self.sender_id8, self.sent_round = kind, data, sender_id8, sent_round


class ReceivedEvents:
    __slots__ = ('assignments', 'static_changes', 'peers')
    def __init__(self, assignments, static_changes, peers):
        self.assignments, self.static_changes, self.peers = assignments, static_changes, peers


class RoleDecision:
    __slots__ = ('action', 'value')
    def __init__(self, action, value=None):
        self.action, self.value = action, value


class SendSummary:
    __slots__ = ('direction', 'kind', 'key', 'route')
    def __init__(self, direction, kind, key, route):
        self.direction, self.kind, self.key, self.route = direction, kind, key, route


def uint(value, bits):
    if type(value) is not int or not 0 <= value < 1 << bits:
        raise ValueError('unsigned field out of range')
    return value


def tile12(x, y, width, height):
    uint(x, 6); uint(y, 6)
    if type(width) is not int or type(height) is not int or not 1 <= width <= 64 or not 1 <= height <= 64 or x >= width or y >= height:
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


def _encode_child_role(role, data, w, h):
    if set(data) != {'goal', 'flags', 'context'}:
        raise ValueError('wrong child subcase fields')
    goal, flags, context = uint(data['goal'],13), uint(data['flags'],3), uint(data['context'],16)
    _child_goal(role,data,w,h)
    return goal << 19 | flags << 16 | context


def _decode_child_role(role, bits, w, h):
    uint(bits,32)
    return _child_goal(role,dict(goal=bits>>19,flags=(bits>>16)&7,context=bits&65535),w,h)


def encode_child_normal(data, w, h): return _encode_child_role(NORMAL, data, w, h)
def decode_child_normal(bits, w, h): return _decode_child_role(NORMAL, bits, w, h)
def encode_child_portal_explorer(data, w, h): return _encode_child_role(PORTAL_EXPLORER, data, w, h)
def decode_child_portal_explorer(bits, w, h): return _decode_child_role(PORTAL_EXPLORER, bits, w, h)
def encode_child_portal_courier(data, w, h): return _encode_child_role(PORTAL_COURIER, data, w, h)
def decode_child_portal_courier(bits, w, h): return _decode_child_role(PORTAL_COURIER, bits, w, h)
def encode_child_attacker(data, w, h): return _encode_child_role(ATTACKER, data, w, h)
def decode_child_attacker(bits, w, h): return _decode_child_role(ATTACKER, bits, w, h)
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
        _child_goal(role, data, w, h)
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
def encode_child_assignment(data, w, h):
    payload = _encode_fields(CHILD_ASSIGN, data, w, h)
    suffix = _CHILD_ENCODERS[data['role']]({name:data[name] for name in ('goal','flags','context')},w,h)
    return (payload >> 32 << 32) | suffix


def decode_child_assignment(bits, w, h):
    data = _decode_fields(CHILD_ASSIGN, bits, w, h)
    data.update(_CHILD_DECODERS[data['role']](bits & (2**32-1),w,h))
    return data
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


def pair_digest(a, b, pid):
    """Deterministic 27-bit digest; collisions are checked against pending pairs."""
    a, b = sorted((a, b))
    value = (a << 77) | (b << 64) | pid
    digest = 0x1342F
    for _ in range(12):
        digest = ((digest ^ (value & 255)) * 16777619) & ((1 << 27) - 1)
        value >>= 8
    return digest


class Sonar:
    def __init__(self, team, width, height):
        self.team, self.w, self.h = team, width, height
        self.role = None
        self.pending_child = None
        self.peers = {}
        self.assemblies = {}
        self.retired = {}
        self.recent = {}
        self.offset = 0
        self.decoded = 0
        self.cursor = 0
        self.portal_neighborhood = set()
        self.portal_neighborhood_ends = set()
        self.facts = {}
        self.rotation = [deque(), deque(), deque()]
        self.routine_sends = 0
        self.urgent = {}
        self.urgent_history = set()
        self.ack_pending = deque(maxlen=8)
        self.directed = []
        self.stream = None
        self.transfers = {}
        self.last_flush = -1
        self.start_round = None
        self.last_summary = []
        self.echoes = None
        self.transaction = None
        self.collection = None
        self.token = 0
        self.metrics = dict(assignments=0, pairs=0, courier_timeouts=0, sacrifices=0)

    def _encode(self, kind, data):
        return encode(kind, data, hp.SONAR_TEAM_CODE, self.w, self.h)

    def _tile(self, idx):
        return tile12(idx % self.w, idx // self.w, self.w, self.h)

    def _edge(self, slot):
        return canonical_edge(slot // 4, slot & 3, self.w, self.h)

    def _identity(self, p, m, body, now):
        data = p.data
        name = 'collector_head' if p.kind == MERGE_OFFER else ('donor_head' if p.kind == MERGE_READY else 'head')
        tile = tile_index(data[name], self.w, self.h)
        if body.tiles and tile == body.tiles[-1] and m.my_id % 256 == p.sender_id8:
            return None
        value = m.occ[tile]
        if (m.last_seen[tile] != now or not value & 4 or not m.is_friend(tile, now, 0)
                or value >> 5 == m.my_id or (value >> 5) % 256 != p.sender_id8):
            return None
        return value >> 5

    def _fragment(self, data, now):
        key = data['origin_head'], data['transfer']
        if key in self.retired:
            return None
        entry = self.assemblies.get(key)
        if entry is None:
            if len(self.assemblies) >= hp.SONAR_ASSEMBLY_LIMIT:
                return None
            entry = self.assemblies[key] = (now, {})
        chunks = entry[1]
        index, chunk = data['index'], data['chunk']
        if index in chunks and chunks[index] != chunk:
            del self.assemblies[key]
            self.retired[key] = now
            return None
        chunks[index] = chunk
        if len(chunks) != 3:
            return None
        del self.assemblies[key]
        self.retired[key] = now
        return decode_endpoint_record(chunks, self.w, self.h)

    def _birth_context(self, m, body, now):
        # Positive, visible split-boundary evidence. This cannot authenticate birth;
        # an unverified/restarted process always keeps normal action safety checks.
        tiles = body.tiles
        if len(tiles) < 2 or min(tiles) < 0 or m.my_id < 2:
            return False
        tail, following = tiles[:2]
        links = [d for d in range(4) if m.nbr[tail * 4 + d] == following]
        if len(links) != 1:
            return False
        parent_tail = m.nbr[tail * 4 + ((links[0] + 2) & 3)]
        if parent_tail < 0 or not m.is_friend(parent_tail, now, 0):
            return False
        value = m.occ[parent_tail]
        return value >> 5 < m.my_id and not value & 4

    def receive(self, ct, m, body, now, first_turn):
        if self.start_round is None:
            self.start_round = now
        self.directed.clear()
        self.pending_child = None
        self.echoes = ct.get_sonar_echoes()  # aggregate diagnostics only
        self.decoded = 0
        self.recent = {k:v for k,v in self.recent.items() if now - v <= 1}
        for key, entry in list(self.assemblies.items()):
            if now - entry[0] >= hp.SONAR_ASSEMBLY_TTL:
                del self.assemblies[key]
                self.retired[key] = now
        self.retired = {k:v for k,v in self.retired.items() if now - v <= hp.SONAR_ASSEMBLY_TTL}
        while len(self.retired) > hp.SONAR_CACHE_LIMIT:
            del self.retired[next(iter(self.retired))]
        self.peers = {i:p for i,p in self.peers.items() if now - p['round'] <= 1}
        words = ct.get_sonar_messages()  # helper's own copy is outside the decode budget
        receive_budget = min(hp.SONAR_RECEIVE_LIMIT, hp.SONAR_STARTUP_RECEIVE_LIMIT) if self.start_round == now else hp.SONAR_RECEIVE_LIMIT
        count = min(len(words), receive_budget)
        assignments, reports, changes = [], [], 0
        for step in range(count):
            if budget.exhausted(hp.SONAR_RECEIVE_POINTS):
                break
            word = words[(self.offset + step) % len(words)]
            self.decoded += 1
            p = decode(word, now, hp.SONAR_TEAM_CODE, self.w, self.h)
            if p is None or word in self.recent:
                continue
            self.recent[word] = now
            while len(self.recent) > hp.SONAR_CACHE_LIMIT:
                del self.recent[next(iter(self.recent))]
            data, kind = p.data, p.kind
            if kind in (PORTAL_ENDPOINT, PORTAL_PAIR, STATIC_EDGES, EXT_FRAGMENT):
                if not hp.SONAR_STATIC:
                    continue
                facts = []
                if kind == PORTAL_ENDPOINT:
                    facts = [('edge', edge_slot(data['edge'], self.w, self.h), 3, data['portal_id'])]
                elif kind == PORTAL_PAIR:
                    facts = [('pair', edge_slot(data['edge_a'], self.w, self.h), edge_slot(data['edge_b'], self.w, self.h), data['portal_id'])]
                elif kind == STATIC_EDGES:
                    facts = [('edge', edge_slot(e, self.w, self.h), state + 1, -1) for e, state in data['entries']]
                else:
                    record = self._fragment(data, now)
                    if record:
                        facts = [('edge', edge_slot(record[0], self.w, self.h), 3, record[1])]
                for fact in facts:
                    if m.merge_static_fact(fact):
                        changes += 1
                        pid=fact[-1]
                        ends=m._portals.get(pid,())
                        if len(ends)==2:
                            self.metrics['pairs'] += 1
                            digest=pair_digest(self._edge(ends[0]),self._edge(ends[1]),pid)
                            if digest not in self.ack_pending:
                                self.ack_pending.append(digest)
                continue
            if kind == CHILD_ASSIGN:
                if (hp.SONAR_CHILDREN and first_turn and body.tiles
                        and tile_index(data['child_head'], self.w, self.h) == body.tiles[-1]
                        and self._birth_context(m, body, now)):
                    assignments.append(data)
                continue
            identity = self._identity(p, m, body, now)
            if identity is None:
                continue
            reports.append((identity, p))
            if kind == ALLY_STATUS:
                if len(self.peers) < hp.SONAR_CACHE_LIMIT or identity in self.peers:
                    self.peers[identity] = data
            elif kind == FACT_ACK:
                matches = [key for key in self.urgent if pair_digest(*key) == data['fact_digest']]
                if len(matches) == 1:
                    self.urgent[matches[0]]['acks'].add(identity)
        if words:
            self.offset = (self.offset + count) % len(words)
        if len(assignments) == 1:
            data = assignments[0]
            enabled = (data['role'] == NORMAL or data['role'] in (PORTAL_EXPLORER, PORTAL_COURIER) and hp.SONAR_PORTALS
                       or data['role'] == ATTACKER and hp.SONAR_ATTACKERS)
            if enabled:
                self.role = dict(data, started=now, stage='active')
                self.metrics['assignments'] += 1
        elif assignments:
            self.role = None
        self._receive_merge(reports, m, body, now)
        return ReceivedEvents(assignments, changes, reports)

    def _receive_merge(self, reports, m, body, now):
        # Implemented by the local transaction planner below. Never act while parsing.
        if not hp.SONAR_MERGE or now < 500 - hp.MERGE_ROUNDS:
            self.transaction = None
            return
        tx = self.transaction
        if tx and now - tx['progress'] > hp.SONAR_MERGE_TTL:
            self.transaction = tx = None
        for identity, p in reports:
            if p.kind not in (MERGE_OFFER, MERGE_READY):
                continue
            d = p.data
            mine = 'donor_head' if p.kind == MERGE_OFFER else 'collector_head'
            if not body.tiles or d[mine] != self._tile(body.tiles[-1]):
                continue
            if tx is None:
                if p.kind != MERGE_OFFER or d['flags']:
                    continue
                tx = self.transaction = dict(peer=identity, token=d['token'], collector=d['collector_head'],
                    donor=d['donor_head'], stage='offered', progress=now, side='donor')
                break  # a second packet in this same batch cannot advance this state
            if (tx['peer'] != identity or tx['token'] != d['token'] or tx['collector'] != d['collector_head']
                    or tx['donor'] != d['donor_head']):
                continue
            if p.kind == MERGE_READY and tx['side'] == 'collector' and tx['stage'] == 'offer_sent':
                tx.update(stage='ready_received', progress=now)
                break
            if (p.kind == MERGE_OFFER and d['flags'] and tx['side'] == 'donor'
                    and tx['stage'] == 'ready_sent' and now > tx['sent']):
                tx.update(stage='committed', progress=now)
                break

    def _remember_fact(self, key, tier, record):
        if key in self.facts:
            return
        if len(self.facts) >= hp.SONAR_QUEUE_LIMIT:
            # Queues contain unique keys; eviction doesn't forget map knowledge.
            old = next(iter(self.facts))
            old_tier, _ = self.facts.pop(old)
            self.rotation[old_tier].remove(old)
        self.facts[key] = tier, record
        self.rotation[tier].append(key)

    def _add_neighborhood(self, m, slot):
        if slot in self.portal_neighborhood_ends:
            return
        self.portal_neighborhood_ends.add(slot)
        radius=hp.SONAR_PORTAL_RADIUS
        for tile in (slot//4,m._geo_nbr[slot]):
            x,y=m.xy(tile)
            for dy in range(-radius,radius+1):
                for dx in range(-radius,radius+1):
                    self.portal_neighborhood.add(((y+dy)%m.h)*m.w+(x+dx)%m.w)

    def _portal_near(self, m, slot):
        return slot//4 in self.portal_neighborhood or m._geo_nbr[slot] in self.portal_neighborhood

    def share_static_map(self, m, now):
        # Leave import/initial map construction budget for the first decision.
        # Child assignments retain their reserved ray even on this turn.
        if self.start_round == now or not hp.SONAR_STATIC or budget.exhausted(hp.SONAR_BACKGROUND_POINTS):
            return
        # Half new facts, half a persistent round-robin cursor: no full-board scan.
        slots = []
        for _ in range(min(len(m.portal_dirty),hp.SONAR_FACT_BUDGET//2)):
            slot=m.portal_dirty.pop()
            m.static_dirty.discard(slot)
            slots.append(slot)
        for _ in range(hp.SONAR_FACT_BUDGET // 2 - len(slots)):
            if m.static_dirty:
                slots.append(m.static_dirty.pop())
        for _ in range(min(hp.SONAR_FACT_BUDGET - len(slots), len(m.static_slots))):
            slots.append(m.static_slots[self.cursor % len(m.static_slots)])
            self.cursor += 1
        for slot in slots:
            if not m.provenance[slot] or slot in m.quarantined:
                continue
            state, pid = m.edge[slot], m.portal_id[slot]
            edge = self._edge(slot)
            if state == 3 and 0 <= pid < 2**64:
                self._add_neighborhood(m,slot)
                ends = m._portals.get(pid, [])
                if len(ends) == 2 and ends[0] & 3 == ends[1] & 3:
                    a,b = sorted(self._edge(c) for c in ends)
                    key = a,b,pid
                    if hp.SONAR_PORTALS and key not in self.urgent_history and len(self.urgent_history) < hp.SONAR_CACHE_LIMIT:
                        self.urgent_history.add(key)
                        self.urgent[key] = dict(start=now, attempts=0, acks=set())
                    if pid < 2**29:
                        self._remember_fact(('pair',)+key, 0, (PORTAL_PAIR, dict(edge_a=a,edge_b=b,portal_id=pid,urgent=0)))
                        continue
                self._remember_fact(('endpoint',edge,pid), 0, (PORTAL_ENDPOINT, dict(edge=edge,portal_id=pid,urgent=0)))
            elif state in (1,2):
                near = self._portal_near(m,slot)
                if near or state == 2:
                    self._remember_fact(('edge',edge,state), 1 if near else 2, (STATIC_EDGES, dict(entries=((edge,state-1),))))
        for key, info in list(self.urgent.items()):
            if len(info['acks']) >= 2 or now-info['start'] >= hp.SONAR_COURIER_TTL:
                if len(info['acks']) < 2:
                    self.metrics['courier_timeouts'] += 1
                del self.urgent[key]

    def _valid_fact(self, m, kind, data):
        if kind == STATIC_EDGES:
            return all(m.provenance[edge_slot(e,self.w,self.h)] and m.edge[edge_slot(e,self.w,self.h)] == s+1 for e,s in data['entries'])
        edges = (data['edge_a'],data['edge_b']) if kind == PORTAL_PAIR else (data['edge'],)
        return all(m.provenance[edge_slot(e,self.w,self.h)] and m.edge[edge_slot(e,self.w,self.h)] == 3
                   and m.portal_id[edge_slot(e,self.w,self.h)] == data['portal_id'] for e in edges)

    def _routine(self, m):
        tiers = (2,1,0) if self.routine_sends % hp.SONAR_FAIR_INTERVAL == hp.SONAR_FAIR_INTERVAL-1 else (0,1,2)
        for tier in tiers:
            queue = self.rotation[tier]
            for _ in range(min(len(queue),hp.SONAR_FACT_BUDGET)):
                key = queue.popleft()
                _, record = self.facts[key]
                if not self._valid_fact(m,*record):
                    del self.facts[key]
                    continue
                queue.append(key)
                self.routine_sends += 1
                return key, record
        return None

    def _heading(self, ct, body):
        from movement import DIR_INT
        action = body.last_action
        return DIR_INT[action[1][-1]] if action and action[0] == 'move' and action[1] else DIR_INT[ct.get_dir()]

    def _ray(self, m, tiles, heading, direction, now, child=()):
        """Return ('ally'/'self'/'child'/'blocked'/'uncertain'/'lost', full_id).

        Known-route checks require direct terrain and current vision all the way.
        Opposite-heading TIR uses the retained tail/next link, matching engine bends.
        """
        if not tiles or min(tiles) < 0 or any(t < 0 for t in child):
            return 'uncertain', None
        pos = tiles[-1]
        if direction == (heading+2)&3:
            if len(tiles) < 2 or tiles[0] < 0 or tiles[1] < 0:
                return 'uncertain', None
            links = [d for d in range(4) if m.nbr[tiles[0]*4+d] == tiles[1]]
            if len(links) != 1:
                return 'uncertain', None
            pos, direction = tiles[0], (links[0]+2)&3
        occupied = set(t for t in tiles if t >= 0)
        child = set(child)
        for _ in range(m.w+m.h):
            slot = pos*4+direction
            if m.provenance[slot] != 2:
                return 'uncertain', None
            pos = m.nbr[slot]
            if pos == -1:
                return 'blocked', None
            if pos < 0:
                return 'uncertain', None
            if pos in child:
                return 'child', None
            if pos in occupied:
                return 'self', m.my_id
            if m.last_seen[pos] != now:
                return 'uncertain', None
            value = m.occ[pos]
            if value and value >> 5 != m.my_id:
                return ('ally' if m.is_friend(pos,now,0) else 'blocked'), value >> 5
        return 'lost', None

    def pass_memory_to_child(self, m, body, child_size, role, goal, now):
        if not hp.SONAR_CHILDREN or not 2 <= child_size <= len(body.tiles)-2:
            return False
        child = tuple(reversed(body.tiles[:child_size]))
        if min(child) < 0:
            return False
        heading=m.self_view.get(body.tiles[-1])
        if heading is None or self._ray(m,body.tiles[child_size:],heading,(heading+2)&3,now,child)[0]!='child':
            return False
        context, flags = 0, 0
        if isinstance(goal, dict):
            context, flags, goal = goal.get('context',0), goal.get('flags',0), goal['goal']
        elif goal is not None:
            flags = int(role == NORMAL)
        else:
            goal = 0
        data = dict(round=now,child_head=self._tile(child[-1]),role=role,goal=goal,flags=flags,context=context)
        try:
            self._encode(CHILD_ASSIGN,data)
        except ValueError:
            return False
        self.pending_child = dict(size=child_size,child=child,data=data)
        return True

    def communicate_with_ally(self, m, ally_id, purpose, context, now):
        if purpose not in (MERGE_OFFER,MERGE_READY,FACT_ACK) or len(self.directed) >= 4:
            return False
        data = dict(context, sender_id8=m.my_id%256, round=now)
        try:
            word = self._encode(purpose,data)
        except (ValueError,TypeError):
            return False
        self.directed.append((ally_id,purpose,data,word))
        return True  # route and post-action positions are checked at flush

    def _background(self, m, body, now):
        if not hp.SONAR_STATIC or budget.exhausted(hp.SONAR_BACKGROUND_POINTS):
            return None
        if self.stream:
            if now-self.stream['start'] >= hp.SONAR_ASSEMBLY_TTL or not self._valid_fact(m,*self.stream['record']):
                self.stream = None
            else:
                chunk = self.stream['chunks'].popleft()
                if not self.stream['chunks']:
                    # Retire from the last chunk, not the start of transmission.
                    self.transfers[chunk['origin_head'],chunk['transfer']] = now
                    self.stream = None
                return EXT_FRAGMENT, chunk, 'fragment'
        chosen = None
        if hp.SONAR_PORTALS:
            for key,info in self.urgent.items():
                a,b,pid = key
                if pid < 2**29:
                    record = PORTAL_PAIR, dict(edge_a=a,edge_b=b,portal_id=pid,urgent=1)
                else:
                    record = PORTAL_ENDPOINT, dict(edge=(a,b)[info['attempts']%2],portal_id=pid,urgent=1)
                if self._valid_fact(m,*record):
                    chosen = key,record
                    info['attempts'] += 1
                    break
        if chosen is None:
            chosen = self._routine(m)
        if chosen is None:
            return None
        key,(kind,data) = chosen
        if kind == PORTAL_ENDPOINT and data['portal_id'] >= 2**42:
            if not body.predicted or body.predicted[-1] < 0:
                return None
            origin = self._tile(body.predicted[-1])
            self.transfers = {k:v for k,v in self.transfers.items() if now-v <= hp.SONAR_ASSEMBLY_TTL+1}
            transfer = next((i for i in range(16) if (origin,i) not in self.transfers),None)
            if transfer is None:
                return None
            self.transfers[origin,transfer] = now
            chunks = deque(endpoint_fragments(data['edge'],data['portal_id'],data['urgent'],origin,transfer,self.w,self.h))
            self.stream = dict(start=now,chunks=chunks,record=(kind,data))
            return EXT_FRAGMENT,chunks.popleft(),key
        return kind,data,key

    def flush(self, ct, m, body, now):
        if self.last_flush == now:
            return []
        self.last_flush = now
        self.last_summary = []
        if body.last_action is None:
            self.pending_child = None
            return []  # deliberate or last-resort death cannot cast
        tiles = body.predicted
        heading = self._heading(ct,body)
        scheduled = {}
        child = self.pending_child
        child_tiles = tuple(body.tiles[:body.last_action[1]]) if body.last_action[0] == 'split' else ()
        if child and body.last_action == ('split',child['size']):
            child_tiles = child['child']
            rear = (heading+2)&3
            route = self._ray(m,tiles,heading,rear,now,child_tiles)
            if route[0] == 'child':
                scheduled[rear] = CHILD_ASSIGN,child['data'],'child',route[0]
        self.pending_child = None
        # Position-sensitive words are discarded after an overriding move/split.
        for identity,kind,data,word in self.directed:
            source_name = 'collector_head' if kind == MERGE_OFFER else ('donor_head' if kind == MERGE_READY else 'head')
            if not tiles or tiles[-1] < 0 or data[source_name] != self._tile(tiles[-1]):
                continue
            for d in range(4):
                if d not in scheduled and self._ray(m,tiles,heading,d,now,child_tiles) == ('ally',identity):
                    scheduled[d] = kind,data,identity,'ally'
                    if self.transaction and kind in (MERGE_OFFER,MERGE_READY):
                        self.transaction['sent'] = now
                        self.transaction['stage'] = ('ready_sent' if kind == MERGE_READY else ('committed_sent' if data['flags'] else 'offer_sent'))
                    break
        self.directed.clear()
        background = None
        if self.ack_pending and hp.SONAR_PORTALS and tiles and tiles[-1] >= 0:
            background = FACT_ACK,dict(sender_id8=m.my_id%256,round=now,head=self._tile(tiles[-1]),fact_digest=self.ack_pending.popleft()),'ack'
        elif hp.SONAR_PORTALS and self.urgent:
            background = self._background(m,body,now)
        if (background is None and hp.SONAR_MERGE and now >= 500-hp.MERGE_ROUNDS
                and tiles and tiles[-1] >= 0 and 2 <= len(tiles) <= m.n):
            tail = self._tile(tiles[0]) if tiles[0] >= 0 else 0
            background = ALLY_STATUS,dict(sender_id8=m.my_id%256,round=now,head=self._tile(tiles[-1]),length=len(tiles),tail=tail,flags=2+int(tiles[0]>=0)),'status'
        if background is None:
            background = self._background(m,body,now)
        if background:
            kind,data,key = background
            for d in range(4):
                if d not in scheduled:
                    route=self._ray(m,tiles,heading,d,now,child_tiles)[0]
                    if route=='child' and child_tiles:
                        edges=([e for e,state in data['entries']] if kind==STATIC_EDGES else
                               [data['edge_a'],data['edge_b']] if kind==PORTAL_PAIR else
                               [data['edge']] if kind==PORTAL_ENDPOINT else [])
                        if edges and all(self._in_window(m,body.tiles[0],edge_slot(e,self.w,self.h)) for e in edges):
                            continue
                    scheduled[d] = kind,data,key,route
        from movement import DIRS
        encoded = {}
        for direction in sorted(scheduled):
            kind,data,key,route = scheduled[direction]
            cache_key = kind, id(data)
            if cache_key not in encoded:
                encoded[cache_key] = self._encode(kind,data)
            ct.send_sonar(DIRS[direction],encoded[cache_key])
            self.last_summary.append(SendSummary(direction,kind,key,route))
        return self.last_summary

    def _in_window(self, m, head, slot):
        hx,hy = m.xy(head)
        for t in (slot//4,m._geo_nbr[slot]):
            x,y = m.xy(t)
            if min((x-hx)%m.w,(hx-x)%m.w) <= 3 and min((y-hy)%m.h,(hy-y)%m.h) <= 3:
                return True
        return False

    def child_mission(self, ct, m, body, size, now):
        """Choose a useful mission for an already legal ordinary split."""
        if not hp.SONAR_CHILDREN or not hp.SONAR_PORTALS or len(body.tiles) < size+2 or min(body.tiles[:size]) < 0:
            return NORMAL,None
        child_head = body.tiles[0]
        # Only inspect the child's initial visible window, not the whole map.
        x,y = m.xy(child_head)
        for dy in range(-3,4):
            for dx in range(-3,4):
                t = ((y+dy)%m.h)*m.w+(x+dx)%m.w
                for d in range(4):
                    slot=t*4+d
                    if m.edge[slot] == 3 and m.nbr[slot] == -2:
                        pid=m.portal_id[slot]
                        return PORTAL_EXPLORER,dict(goal=self._edge(slot),flags=int(0<=pid<65536),context=pid if 0<=pid<65536 else 0)
        return NORMAL,None

    def protects_information(self, now):
        if not hp.SONAR_PORTALS:
            return False
        return bool(self.urgent) or bool(self.role and self.role['role']==PORTAL_COURIER
                                        and now-self.role['started']<hp.SONAR_COURIER_TTL)

    def plan_role(self, ct, m, body, now):
        import attacking
        import explorer
        import movement
        if not hp.SONAR_CHILDREN:
            self.role = None
            return None
        role = self.role
        if role is None:
            if hp.SONAR_ATTACKERS and not self.protects_information(now):
                proposal = attacking.split_attack(m,body.tiles,now,ct.can_split)
                if proposal:
                    size,target,identity = proposal
                    goal=dict(goal=self._tile(target),flags=int(identity<65536),context=identity if identity<65536 else 0)
                    return RoleDecision('split',(size,ATTACKER,goal))
            return None
        kind = role['role']
        ttl = hp.SONAR_ATTACK_TTL if kind==ATTACKER else (hp.SONAR_COURIER_TTL if kind==PORTAL_COURIER else hp.SONAR_EXPLORER_TTL)
        if (now-role['started'] >= ttl or kind in (PORTAL_EXPLORER,PORTAL_COURIER) and not hp.SONAR_PORTALS
                or kind==ATTACKER and not hp.SONAR_ATTACKERS):
            self.role=None
            return None
        head=body.tiles[-1]
        if kind==ATTACKER:
            target=tile_index(role['goal'],self.w,self.h)
            identity=role.get('bound_id',role['context'] if role['flags'] else None)
            dirs=attacking.assigned_attack(m,body.tiles,head,target,identity,now)
            if not dirs:
                self.role=None
                return None
            role['bound_id']=m.occ[target]>>5
            return RoleDecision('attack',dirs)
        if kind==NORMAL:
            if not role['flags']:
                self.role=None
                return None
            target=tile_index(role['goal'],self.w,self.h)
            if head==target:
                self.role=None
                return None
            d=explorer.goal_dir(m,body.tiles,head,target,now)
            return RoleDecision('move',d) if d>=0 else None
        slot=edge_slot(role['goal'],self.w,self.h)
        if kind==PORTAL_COURIER:
            if not role['flags']:
                self.role=None
                return None
            other=edge_slot(role['context'],self.w,self.h)
            pid=m.portal_id[slot] if m.provenance[slot] else -1
            if pid<0 and m.provenance[other]:
                pid=m.portal_id[other]
            if pid>=0:
                m.merge_static_fact(('pair',slot,other,pid))
                key=(*sorted((role['goal'],role['context'])),pid)
                if key in self.urgent_history and key not in self.urgent:
                    self.role=None
            return None  # normal safe exploration carries the fact; no elective trades
        # Portal explorer: observation after entry, never entry and split together.
        if role.get('entry'):
            entry=role['entry']
            if now<=entry['round']:
                return None
            actual=body.last_action
            exit_slot=head*4+((entry['direction']+2)&3)
            if (actual != ('move',[movement.DIRS[entry['direction']]]) or m.provenance[exit_slot]!=2
                    or m.edge[exit_slot]!=3 or m.portal_id[exit_slot]!=entry['pid']):
                self.role=None
                return None
            pair=m._portals.get(entry['pid'],[])
            if len(pair)!=2:
                self.role=None
                return None
            a,b=sorted(self._edge(c) for c in pair)
            self.role=dict(role=PORTAL_COURIER,goal=a,context=b,flags=1,started=now,stage='active')
            if ct.can_split(2) and len(body.tiles)>=4 and min(body.tiles[:2])>=0:
                # The child must see a real endpoint ID in its own first input.
                can_inherit=any(self._in_window(m,body.tiles[0],c) and m.provenance[c]==2 for c in pair)
                if can_inherit:
                    return RoleDecision('split',(2,PORTAL_COURIER,dict(goal=a,context=b,flags=1)))
            return None
        if role['flags'] and m.portal_id[slot]>=0 and m.portal_id[slot]!=role['context']:
            self.role=None
            return None
        if m.edge[slot]!=3:
            return None
        # Select the accessible side of the physical entrance, preserving direction.
        options=(slot,m._geo_nbr[slot]*4+((slot+2)&3))
        for entrance in sorted(options,key=lambda e:e//4!=head):
            d=explorer.goal_dir(m,body.tiles,head,entrance//4,now,entrance)
            if d<0:
                continue
            if head==entrance//4:
                role['entry']=dict(round=now,direction=d,pid=m.portal_id[entrance],slot=entrance)
            return RoleDecision('move',d)
        return None

    def _visible_peer_body(self, m, identity, now):
        # Use the current 7x7 observation rather than scanning the whole board.
        head = next((t for t in m.self_view if m.self_index(t)==0),None)
        if head is None:
            return []
        hx,hy=m.xy(head)
        parts=[]
        for dy in range(-3,4):
            for dx in range(-3,4):
                t=((hy+dy)%m.h)*m.w+(hx+dx)%m.w
                if m.last_seen[t]==now and m.occ[t] and m.occ[t]>>5==identity and m.is_friend(t,now,0):
                    parts.append(t)
        return list(set(parts))

    def _peer_chain(self, m, identity, head, expected, now):
        chain=[head]
        while len(chain)<expected:
            prev=[]
            for d in range(4):
                t=m.nbr[chain[-1]*4+d]
                if t<0 or t in chain or m.last_seen[t]!=now:
                    continue
                value=m.occ[t]
                if value and value>>5==identity and not value&4 and m.nbr[t*4+((value>>3)&3)]==chain[-1]:
                    prev.append(t)
            if len(set(prev))!=1:
                return None
            chain.append(prev[0])
        return list(reversed(chain))

    def _collection_opportunity(self, m, body, peer, collector, now):
        """Conservative local gate. Unknown body/terrain or any visible contest rejects.

        Drops are head-first every second segment. Require an immediately reachable
        drop plus a fully visible, empty local region. Hidden enemies remain a risk,
        so the feature is separately gated by arena evidence.
        """
        if not body.tiles or min(body.tiles)<0 or m.enemy_view or now>=499:
            return None
        collector_tile=tile_index(collector,self.w,self.h)
        value=m.occ[collector_tile]
        if not value & 4 or value>>5!=peer or not m.is_friend(collector_tile,now,0):
            return None
        visible=self._visible_peer_body(m,peer,now)
        if len(visible)<=len(body.tiles):
            return None  # reported length alone cannot authorize sacrifice
        drops=tuple(body.tiles[::-2])
        for tile in body.tiles:
            if m.last_seen[tile]!=now:
                return None
            for d in range(4):
                slot=tile*4+d
                nb=m.nbr[slot]
                if m.provenance[slot]!=2 or nb<0 or m.last_seen[nb]!=now:
                    return None
                if m.occ[nb] and m.occ[nb]>>5!=peer:
                    return None
        for d in range(4):
            slot=collector_tile*4+d
            if m.provenance[slot]==2 and m.nbr[slot] in drops:
                # Collector must act after donor this round; no inferred cross-round promise.
                if peer>m.my_id:
                    return drops
        return None

    def plan_merge(self, ct, m, body, now):
        if not hp.SONAR_MERGE or now<500-hp.MERGE_ROUNDS or self.protects_information(now):
            self.transaction=None
            self.collection=None
            return None
        import explorer
        head=body.tiles[-1]
        if self.collection:
            record=self.collection
            if now-record['start']>hp.SONAR_COLLECTION_TTL or m.enemy_view:
                self.collection=None
            else:
                donor=record['peer']
                old_head=tile_index(record['donor'],self.w,self.h)
                if m.last_seen[old_head]!=now:
                    self.collection=None
                elif m.occ[old_head] and m.occ[old_head]>>5==donor:
                    self.collection=None
                else:
                    for t in record['drops']:
                        if m.last_seen[t]==now and m.pearl[t]:
                            d=explorer.goal_dir(m,body.tiles,head,t,now)
                            if d>=0:
                                return RoleDecision('move',d)
        tx=self.transaction
        if tx:
            mine=tx['donor'] if tx['side']=='donor' else tx['collector']
            peer_tile=tile_index(tx['collector'] if tx['side']=='donor' else tx['donor'],self.w,self.h)
            if (self._tile(head)!=mine or now-tx['progress']>hp.SONAR_MERGE_TTL
                    or m.last_seen[peer_tile]!=now or not m.occ[peer_tile]&4
                    or m.occ[peer_tile]>>5!=tx['peer'] or not m.is_friend(peer_tile,now,0) or m.enemy_view):
                self.transaction=None
                return None
            fields=dict(collector_head=tx['collector'],donor_head=tx['donor'],token=tx['token'],flags=0)
            if tx['side']=='donor':
                drops=self._collection_opportunity(m,body,tx['peer'],tx['collector'],now)
                if drops is None:
                    self.transaction=None
                    return None
                if tx['stage']=='committed' and tx['progress']==now:
                    self.metrics['sacrifices']+=1
                    self.transaction=None
                    return RoleDecision('MERGE_SACRIFICE')
                if tx['stage']=='offered':
                    self.communicate_with_ally(m,tx['peer'],MERGE_READY,fields,now)
            elif tx['stage']=='ready_received':
                peer=self.peers.get(tx['peer'])
                parts=self._visible_peer_body(m,tx['peer'],now)
                if peer is None or len(parts)!=peer['length'] or len(parts)>=len(body.tiles):
                    self.transaction=None
                    return None
                peer_chain=self._peer_chain(m,tx['peer'],peer_tile,peer['length'],now)
                if peer_chain is None:
                    self.transaction=None
                    return None
                fields['flags']=1
                self.communicate_with_ally(m,tx['peer'],MERGE_OFFER,fields,now)
                self.collection=dict(peer=tx['peer'],donor=tx['donor'],drops=tuple(peer_chain[::-2]),start=now)
            # A legal split is the only stationary action. Reserve enough collector
            # length to remain strictly longer, otherwise cancel through normal movement.
            peer_status=self.peers.get(tx['peer'])
            can_hold=(ct.can_split(2) and len(body.tiles)>=4 and min(body.tiles)>=0
                      and (tx['side']=='donor' or peer_status is not None and len(body.tiles)-2>peer_status['length']))
            if can_hold:
                return RoleDecision('split',(2,NORMAL,None))
            return None
        # One peer reservation; require local body evidence to corroborate status.
        for identity,peer in self.peers.items():
            if peer['length']>=len(body.tiles) or not peer['flags']&2:
                continue
            t=tile_index(peer['head'],self.w,self.h)
            if m.last_seen[t]!=now or m.occ[t]>>5!=identity or not m.occ[t]&4 or m.enemy_view:
                continue
            if len(self._visible_peer_body(m,identity,now))!=peer['length']:
                continue
            self.token=(self.token+1)%256
            fields=dict(collector_head=self._tile(head),donor_head=peer['head'],token=self.token,flags=0)
            if self.communicate_with_ally(m,identity,MERGE_OFFER,fields,now):
                self.transaction=dict(peer=identity,token=self.token,collector=fields['collector_head'],donor=fields['donor_head'],
                                      stage='offered',side='collector',progress=now)
                if ct.can_split(2) and len(body.tiles)-2>peer['length'] and min(body.tiles)>=0:
                    return RoleDecision('split',(2,NORMAL,None))
                break
        return None
