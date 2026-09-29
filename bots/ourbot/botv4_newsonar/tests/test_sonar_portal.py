import hyperparameters as hp
import sonar as s
import actions
from helper import Direction
from test_sonar_receive import world


def test_urgent_pair_dedup_timeout_and_echoes_are_not_acks(monkeypatch):
    monkeypatch.setattr(hp,'SONAR_PORTALS',True)
    ct,m,b,son=world()
    m.set_edge(15*20+15,0,3,42);m.set_edge(16*20+15,0,3,42)
    son.share_static_map(m,10)
    # Drain dirty feed until the new pair is selected.
    for now in range(11,20): son.share_static_map(m,now)
    assert son.urgent
    key=next(iter(son.urgent));start=son.urgent[key]['start']
    ct.sonar_echoes=type('Echoes',(),dict(ally=100,ally_head=100))()
    son.receive(ct,m,b,20,False)
    assert not son.urgent[key]['acks']
    son.share_static_map(m,start+hp.SONAR_COURIER_TTL)
    assert key not in son.urgent
    son.share_static_map(m,start+hp.SONAR_COURIER_TTL+1)
    assert key not in son.urgent
    assert son.facts


def test_courier_coordinates_do_not_invent_portal_id(monkeypatch):
    monkeypatch.setattr(hp,'SONAR_CHILDREN',True)
    monkeypatch.setattr(hp,'SONAR_PORTALS',True)
    ct,m,b,son=world()
    son.role=dict(role=s.PORTAL_COURIER,goal=0,context=2,flags=1,started=10)
    son.plan_role(ct,m,b,10)
    assert not m._portals and son.protects_information(10)


def test_explorer_observes_exit_before_courier_split(monkeypatch):
    monkeypatch.setattr(hp,'SONAR_CHILDREN',True)
    monkeypatch.setattr(hp,'SONAR_PORTALS',True)
    ct,m,b,son=world()
    ct.set_body([(5,5),(5,6),(5,7),(5,8)])
    ct.portals[(5,5,1)]=42;ct.portals[(10,5,3)]=42
    m.update(ct,10);b.update(ct,m)
    m.set_edge(m.idx(5,5),1,3,42)
    entry=s.canonical_edge(m.idx(5,5),1,20,20)
    son.role=dict(role=s.PORTAL_EXPLORER,goal=entry,context=42,flags=1,started=10)
    decision=son.plan_role(ct,m,b,10)
    assert decision.action=='move' and decision.value==1
    actions.move(ct,Direction.EAST);b.predict(ct,m)
    # Actual next input supplies the exit and survived body; no split on entry turn.
    ct.set_body([(10,5),(5,5),(5,6),(5,7)],heading=Direction.EAST,facings={(5,5):Direction.EAST})
    m.update(ct,11);b.update(ct,m)
    decision=son.plan_role(ct,m,b,11)
    assert son.role['role']==s.PORTAL_COURIER
    assert decision is None or decision.action=='split'
    assert len(m._portals[42])==2
