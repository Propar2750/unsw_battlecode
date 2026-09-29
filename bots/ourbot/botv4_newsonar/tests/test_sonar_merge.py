import pytest
import sonar as s
import hyperparameters as hp
from helper import Team,Direction
from test_sonar_receive import world


def merge_world(monkeypatch):
    monkeypatch.setattr(hp,'SONAR_MERGE',True)
    ct,m,b,son=world(now=450,identity=7)
    ct.place([(6,5),(7,5),(7,6),(6,6)],9,Team.A,heading=Direction.WEST)
    m.update(ct,450);b.update(ct,m)
    return ct,m,b,son


def offer(son,now=450,flags=0,token=11):
    return son._encode(s.MERGE_OFFER,dict(sender_id8=9,round=now,collector_head=s.tile12(6,5,20,20),donor_head=s.tile12(5,5,20,20),token=token,flags=flags))


def test_offer_cannot_skip_ready_and_renewed_commitment(monkeypatch):
    ct,m,b,son=merge_world(monkeypatch)
    ct.sonar_in=[offer(son,flags=1)]
    son.receive(ct,m,b,450,False)
    assert son.transaction is None
    ct.sonar_in=[offer(son),offer(son,flags=1)]
    son.receive(ct,m,b,450,False)
    assert son.transaction['stage']=='offered'
    assert son.plan_merge(ct,m,b,450) is None
    assert son.metrics['sacrifices']==0


@pytest.mark.parametrize('defect',['enemy','unknown_body','changed_id','stale','wrong_token','equal_length','blocked','no_commit'])
def test_sacrifice_gates(monkeypatch,defect):
    ct,m,b,son=merge_world(monkeypatch)
    son.transaction=dict(peer=9,token=11,collector=s.tile12(6,5,20,20),donor=s.tile12(5,5,20,20),side='donor',stage='ready_sent',sent=449,progress=449)
    ct.sonar_in=[offer(son,flags=1,token=12 if defect=='wrong_token' else 11)]
    if defect=='no_commit':ct.sonar_in=[]
    if defect=='stale':ct.sonar_in=[offer(son,448,flags=1)]
    if defect=='enemy':m.enemy_view=[0]
    if defect=='unknown_body':b.tiles[0]=-1
    if defect=='changed_id':m.occ[m.idx(6,5)]+=256<<5
    if defect=='equal_length':m.occ[m.idx(6,6)]=0
    if defect=='blocked':m.set_edge(m.idx(5,5),1,2,-1)
    son.receive(ct,m,b,450,False)
    decision=son.plan_merge(ct,m,b,450)
    assert decision is None or decision.action!='MERGE_SACRIFICE'
    assert son.metrics['sacrifices']==0


def test_fresh_renewal_and_locally_verified_collection_can_sacrifice(monkeypatch):
    ct,m,b,son=merge_world(monkeypatch)
    son.transaction=dict(peer=9,token=11,collector=s.tile12(6,5,20,20),donor=s.tile12(5,5,20,20),side='donor',stage='ready_sent',sent=449,progress=449)
    ct.sonar_in=[offer(son,flags=1)]
    son.receive(ct,m,b,450,False)
    assert son.plan_merge(ct,m,b,450).action=='MERGE_SACRIFICE'
    assert son.metrics['sacrifices']==1


def test_aggregate_echoes_or_restart_never_authorize_death(monkeypatch):
    ct,m,b,son=merge_world(monkeypatch)
    ct.sonar_echoes=object()
    ct.sonar_in=[offer(son,flags=1)]
    son.receive(ct,m,b,450,True)
    assert son.plan_merge(ct,m,b,450) is None


def test_collector_uses_explicit_drop_goal_and_aborts_contest(monkeypatch):
    ct,m,b,son=merge_world(monkeypatch)
    t=m.idx(4,5)
    m.pearl[t]=1
    son.collection=dict(peer=99,donor=s.tile12(4,5,20,20),drops=(t,),start=449)
    decision=son.plan_merge(ct,m,b,450)
    assert decision.action=='move' and decision.value==3
    m.enemy_view=[0]
    assert son.plan_merge(ct,m,b,450) is None and son.collection is None
