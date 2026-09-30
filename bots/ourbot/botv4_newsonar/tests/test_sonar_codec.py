import pytest
import sonar as s

CASES = [
 (s.PORTAL_ENDPOINT, dict(edge=8191, portal_id=2**42-1, urgent=1)),
 (s.STATIC_EDGES, dict(entries=((0,0),(8191,1)))),
 (s.PORTAL_PAIR, dict(edge_a=0, edge_b=8190, portal_id=2**29-1, urgent=1)),
 (s.ALLY_STATUS, dict(sender_id8=255, round=500, head=4095, length=4096, tail=0, flags=3)),
 (s.MERGE_OFFER, dict(sender_id8=7, round=500, collector_head=4095, donor_head=0, token=255, flags=1)),
 (s.MERGE_READY, dict(sender_id8=7, round=500, collector_head=4095, donor_head=0, token=255, flags=0)),
 (s.FACT_ACK, dict(sender_id8=7, round=500, head=4095, fact_digest=2**27-1)),
 (s.EXT_FRAGMENT, dict(origin_head=4095, transfer=15, index=2, final=1, chunk=2**36-1)),
] + [(s.CHILD_ASSIGN, dict(round=500, child_head=4095, role=r, goal=2, flags=1, context=c))
     for r,c in ((s.NORMAL,0),(s.PORTAL_EXPLORER,65535),(s.PORTAL_COURIER,4),(s.ATTACKER,65535))]


@pytest.mark.parametrize('kind,fields', CASES)
def test_round_trip_and_independent_bit_vector(kind,fields):
    word = s.encode(kind,fields,10,64,64)
    p = s.decode(word,500,10,64,64)
    assert p is not None and p.kind == kind
    assert p.data == fields
    if kind in s._SCHEMAS:
        # Independent position arithmetic, including the full 56 static data bits.
        expected, remaining = 10 << 60 | kind << 56, 56
        for name,width in s._SCHEMAS[kind]:
            remaining -= width
            expected += fields[name] * 2**remaining
        assert word == expected
    assert s.decode(word,500,11,64,64) is None
    assert s.encode(kind,p.data,10,64,64) == word


@pytest.mark.parametrize('bad', [-1, True, False, 2**64, None, '12'])
def test_bad_words(bad):
    assert s.decode(bad,0,10,64,64) is None


@pytest.mark.parametrize('kind,fields', CASES)
def test_fields_do_not_silently_overflow_or_cross_schemas(kind,fields):
    for name,value in fields.items():
        if isinstance(value,int):
            for bad in (True, -1, 2**64):
                with pytest.raises(ValueError): s.encode(kind,dict(fields,**{name:bad}),10,64,64)
    with pytest.raises(ValueError): s.encode(kind,dict(fields,unknown=0),10,64,64)


def test_coordinate_canonical_wrap():
    assert s.canonical_edge(63,1,64,64) == 1
    assert s.canonical_edge(63*64,2,64,64) == 0
    with pytest.raises(ValueError): s.edge_slot(8191,10,10)


def test_rounds_roles_and_flags():
    fields = dict(round=0,child_head=0,role=0,goal=0,flags=0,context=0)
    word=s.encode(s.CHILD_ASSIGN,fields,10,64,64)
    assert s.decode(word,0,10,64,64)
    assert s.decode(word,1,10,64,64) is None
    for override in (dict(round=501),dict(role=4),dict(context=1),dict(flags=2)):
        with pytest.raises(ValueError): s.encode(s.CHILD_ASSIGN,dict(fields,**override),10,64,64)


def test_static_duplicates_and_conflicts():
    with pytest.raises(ValueError): s.encode(s.STATIC_EDGES,dict(entries=((0,0),(0,1))),10,64,64)
    assert s.decode(s.encode(s.PORTAL_ENDPOINT,dict(edge=0,portal_id=42,urgent=0),10,64,64),500,10,64,64).sent_round is None


@pytest.mark.parametrize('pid', [2**42,2**64-1])
def test_extended_record(pid):
    chunks=s.endpoint_fragments(8191,pid,1,4095,15,64,64)
    assert s.decode_endpoint_record([c['chunk'] for c in chunks],64,64) == (8191,pid,1)
    chunks[-1]['chunk'] |= 1
    assert s.decode_endpoint_record([c['chunk'] for c in chunks],64,64) is None
    with pytest.raises(ValueError): s.endpoint_fragments(0,2**64,0,0,0,64,64)


@pytest.mark.parametrize('role,context',[(0,0),(1,65535),(2,4),(3,65535)])
def test_child_role_codec_owns_32_bit_suffix(role,context):
    data=dict(goal=2,flags=1,context=context)
    bits=s._CHILD_ENCODERS[role](data,64,64)
    assert bits==2<<19|1<<16|context
    assert s._CHILD_DECODERS[role](bits,64,64)==data
    with pytest.raises(ValueError):s._CHILD_ENCODERS[role](dict(data,sender_id8=7),64,64)
