import actions
import hyperparameters as hp
import sonar as s
from conftest import FakeCt
from mapping import Map
from selfbody import SelfBody
from test_sonar_receive import world
from helper import Direction


def test_post_move_status_and_single_flush(monkeypatch):
    monkeypatch.setattr(hp,'SONAR_MERGE',True)
    ct,m,b,son=world(now=450)
    actions.move(ct,Direction.EAST);b.predict(ct,m)
    summary=son.flush(ct,m,b,450)
    assert len(summary)==4 and len({v.direction for v in summary})==4
    words=[int(c.split()[-1]) for c in ct.sent if c.startswith('SONAR')]
    assert all(s.decode(w,450,10,20,20).data['head']==s.tile12(6,5,20,20) for w in words)
    assert son.flush(ct,m,b,450)==[]


def test_split_handoff_reserves_rear_and_override_cancels(monkeypatch):
    monkeypatch.setattr(hp,'SONAR_CHILDREN',True)
    for override in (False,True):
        ct,m,b,son=world()
        ct.set_body([(5,5),(5,6),(5,7),(5,8)]);m.update(ct,10);b.update(ct,m)
        assert son.pass_memory_to_child(m,b,2,s.NORMAL,None,10)
        actions.split(ct,2)
        if override: actions.move(ct,Direction.EAST)
        b.predict(ct,m)
        m.set_edge(0,0,2,-1)
        son.share_static_map(m,10)
        summary=son.flush(ct,m,b,10)
        children=[v for v in summary if v.kind==s.CHILD_ASSIGN]
        assert len(children)==int(not override)
        if children: assert children[0].direction==2
        assert len({v.direction for v in summary})==len(summary)


def test_no_action_and_empty_fact_queue_emit_nothing():
    ct,m,b,son=world();b.predict(ct,m)
    assert son.flush(ct,m,b,10)==[]
    actions.move(ct,Direction.EAST);b.predict(ct,m)
    assert son.flush(ct,m,b,11)==[]


def test_directed_word_aborted_if_source_moves():
    ct,m,b,son=world()
    son.communicate_with_ally(m,263,s.MERGE_OFFER,dict(collector_head=s.tile12(5,5,20,20),donor_head=s.tile12(7,5,20,20),token=1,flags=0),10)
    actions.move(ct,Direction.EAST);b.predict(ct,m)
    assert not son.flush(ct,m,b,10)


def test_large_portal_id_rotates_independently_useful_endpoints():
    ct,m,b,son=world()
    m.set_edge(m.idx(15,15),0,3,2**29)
    m.set_edge(m.idx(16,15),0,3,2**29)
    son.share_static_map(m,10)
    actions.move(ct,Direction.EAST);b.predict(ct,m)
    first=son.flush(ct,m,b,10)
    word=int(ct.sent[-1].split()[-1]);p=s.decode(word,10,10,20,20)
    assert p.kind==s.PORTAL_ENDPOINT
    son.share_static_map(m,11)
    son.flush(ct,m,b,11)
    q=s.decode(int(ct.sent[-1].split()[-1]),11,10,20,20)
    assert q.kind==s.PORTAL_ENDPOINT and q.data['edge']!=p.data['edge']


def test_pair_priority_and_lower_tier_fairness():
    ct,m,b,son=world()
    m.set_edge(m.idx(15,15),0,3,42);m.set_edge(m.idx(16,15),0,3,42)
    m.set_edge(0,0,2,-1)
    son.share_static_map(m,10)
    assert son._routine(m)[1][0]==s.PORTAL_PAIR
    son._remember_fact(('edge',0,2),2,(s.STATIC_EDGES,dict(entries=((0,1),))))
    results=[son._routine(m)[1][0] for _ in range(hp.SONAR_FAIR_INTERVAL)]
    assert s.STATIC_EDGES in results


def test_split_geometry_blocks_targeted_rays_even_without_child_feature(monkeypatch):
    monkeypatch.setattr(hp,'SONAR_CHILDREN',False)
    ct,m,b,son=world()
    ct.set_body([(5,5),(5,6),(5,7),(5,8)])
    m.update(ct,10);b.update(ct,m)
    actions.split(ct,2);b.predict(ct,m)
    assert son._ray(m,b.predicted,0,2,10,tuple(b.tiles[:2]))[0]=='child'
    b.predicted[0]=-1
    assert son._ray(m,b.predicted,0,0,10)[0]=='uncertain'
