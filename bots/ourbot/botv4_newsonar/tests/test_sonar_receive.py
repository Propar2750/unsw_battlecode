import hyperparameters as hp
import sonar as s
from conftest import FakeCt
from mapping import Map
from selfbody import SelfBody


def world(now=10,identity=7):
    ct=FakeCt(20,20,(5,5),dragon_id=identity)
    ct.set_body([(5,5),(5,6),(5,7)])
    m=Map(20,20);m.update(ct,now)
    body=SelfBody();body.update(ct,m)
    return ct,m,body,s.Sonar(ct.team,20,20)


def test_garbage_duplicates_and_shared_only():
    ct,m,b,son=world()
    edge=s.canonical_edge(m.idx(15,15),0,20,20)
    word=s.encode(s.PORTAL_ENDPOINT,dict(edge=edge,portal_id=42,urgent=1),10,20,20)
    ct.sonar_in=[-1,True,2**64,word,word]
    event=son.receive(ct,m,b,10,False)
    assert event.static_changes == 1 and ct.sonar_reads == 1
    assert m.last_seen[m.idx(15,15)] == -1
    assert son.receive(ct,m,b,10,False).static_changes == 0


def test_busy_inbox_rotates_and_caps_work(monkeypatch):
    monkeypatch.setattr(hp,'SONAR_RECEIVE_LIMIT',4)
    ct,m,b,son=world(); edge=s.canonical_edge(m.idx(15,15),0,20,20)
    ct.sonar_in=[0]*8+[s.encode(s.PORTAL_ENDPOINT,dict(edge=edge,portal_id=42,urgent=0),10,20,20)]
    for now in range(10,13):
        son.receive(ct,m,b,now,False)
        assert son.decoded <= 4
    assert 42 in m._portals


def test_extended_reordering_conflict_expiry():
    ct,m,b,son=world()
    edge=s.canonical_edge(m.idx(15,15),0,20,20)
    fields=s.endpoint_fragments(edge,2**64-1,1,0,0,20,20)
    words=[s.encode(s.EXT_FRAGMENT,d,10,20,20) for d in fields]
    ct.sonar_in=[words[2],words[0]];son.receive(ct,m,b,10,False)
    assert 2**64-1 not in m._portals
    ct.sonar_in=[words[1]];son.receive(ct,m,b,11,False)
    assert 2**64-1 in m._portals and not son.assemblies
    ct,m,b,son=world()
    ct.sonar_in=[words[0],s.encode(s.EXT_FRAGMENT,dict(fields[0],chunk=1),10,20,20),*words[1:]]
    son.receive(ct,m,b,10,False)
    assert not m._portals and not son.assemblies


def test_short_id_collision_uses_visible_full_identity():
    ct,m,b,son=world(identity=7)
    ct.place([(7,5),(7,6)],263,ct.team)
    m.update(ct,10)
    fields=dict(sender_id8=7,round=10,head=s.tile12(7,5,20,20),length=10,tail=0,flags=0)
    ct.sonar_in=[s.encode(s.ALLY_STATUS,fields,10,20,20)]
    son.receive(ct,m,b,10,False)
    assert 263 in son.peers and 7 not in son.peers
    fields['head']=s.tile12(5,5,20,20)
    ct.sonar_in=[s.encode(s.ALLY_STATUS,fields,10,20,20)]
    assert not son.receive(ct,m,b,10,False).peers


def test_ack_counts_full_ids_and_rejects_digest_collision():
    ct,m,b,son=world()
    ct.place([(6,5),(6,6)],263,ct.team)
    ct.place([(7,5),(7,6)],519,ct.team)
    m.update(ct,10)
    key=(0,2,42)
    son.urgent[key]=dict(start=10,attempts=1,acks=set())
    words=[son._encode(s.FACT_ACK,dict(sender_id8=7,round=10,head=s.tile12(x,5,20,20),fact_digest=s.pair_digest(*key))) for x in (6,7)]
    ct.sonar_in=words+words
    son.receive(ct,m,b,10,False)
    assert son.urgent[key]['acks']=={263,519}
