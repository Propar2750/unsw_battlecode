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
