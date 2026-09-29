import pytest
import actions
import hyperparameters as hp
import sonar as s
import enemy_length
import attacking
from helper import Direction,Team
from test_sonar_receive import world


def child_world(monkeypatch):
    monkeypatch.setattr(hp,'SONAR_CHILDREN',True)
    ct,m,b,son=world(identity=8)
    ct.set_body([(5,5),(5,6)],heading=Direction.NORTH)
    ct.place([(5,8),(5,7)],0,Team.A,heading=Direction.SOUTH)
    m.update(ct,10);b.update(ct,m)
    return ct,m,b,son


def assignment(ct,role=s.NORMAL,goal=0,flags=0,context=0):
    return s.encode(s.CHILD_ASSIGN,dict(round=10,child_head=s.tile12(*ct.head_xy,20,20),role=role,goal=goal,flags=flags,context=context),10,20,20)


def test_birth_accepts_only_addressed_unambiguous_context(monkeypatch):
    ct,m,b,son=child_world(monkeypatch)
    ct.sonar_in=[assignment(ct)]
    son.receive(ct,m,b,10,True)
    assert son.role['role']==s.NORMAL
    son.role=None
    son.receive(ct,m,b,11,True)
    assert son.role is None
    ct,m,b,son=child_world(monkeypatch)
    ct.sonar_in=[assignment(ct),assignment(ct,goal=1,flags=1)]
    son.receive(ct,m,b,10,True)
    assert son.role is None
    ct,m,b,son=child_world(monkeypatch)
    ct.sonar_in=[assignment(ct)]
    son.receive(ct,m,b,10,False)
    assert son.role is None


def test_no_parent_geometry_or_disabled_role_falls_back(monkeypatch):
    ct,m,b,son=child_world(monkeypatch)
    ct.sonar_in=[assignment(ct,s.ATTACKER,goal=0)]
    son.receive(ct,m,b,10,True)
    assert son.role is None
    ct,m,b,son=child_world(monkeypatch)
    m.occ[m.idx(5,7)]=0
    ct.sonar_in=[assignment(ct)]
    son.receive(ct,m,b,10,True)
    assert son.role is None


def test_unknown_or_bent_split_does_not_claim_handoff(monkeypatch):
    monkeypatch.setattr(hp,'SONAR_CHILDREN',True)
    ct,m,b,son=world()
    ct.set_body([(5,5),(5,6),(6,6),(6,7)])
    m.update(ct,10);b.update(ct,m)
    assert not son.pass_memory_to_child(m,b,2,s.NORMAL,None,10)
    b.tiles[0]=-1
    assert not son.pass_memory_to_child(m,b,2,s.NORMAL,None,10)


def test_attacker_rebinds_only_fresh_matching_target(monkeypatch):
    monkeypatch.setattr(hp,'SONAR_CHILDREN',True)
    monkeypatch.setattr(hp,'SONAR_ATTACKERS',True)
    ct,m,b,son=world()
    ct.place([(5,3),(6,3),(7,3),(8,3)],99,Team.B,heading=Direction.WEST)
    m.update(ct,10);enemy_length.enemies.update(ct,m)
    son.role=dict(role=s.ATTACKER,goal=s.tile12(5,3,20,20),flags=1,context=99,started=10)
    assert son.plan_role(ct,m,b,10).action=='attack'
    son.role['context']=100;son.role.pop('bound_id')
    assert son.plan_role(ct,m,b,10) is None and son.role is None


def test_attack_split_uses_reversed_child_and_rejects_low_bound(monkeypatch):
    ct,m,b,son=world()
    ct.set_body([(5,5),(5,6),(5,7),(5,8)])
    ct.place([(5,9),(6,9)],99,Team.B,heading=Direction.WEST)
    # The parent knows the enemy from this observation; its child head is (5,8).
    ct.head_xy=(5,6)
    m.update(ct,10)
    ct.head_xy=(5,5);m.update(ct,10);b.update(ct,m)
    enemy_length.enemies.table[99]=(10,False,7)
    m.enemy_view=[m.idx(5,9)]
    m.last_seen[m.idx(5,9)]=10
    proposal=attacking.split_attack(m,b.tiles,10,ct.can_split)
    assert proposal and proposal[0]==2 and proposal[1]==m.idx(5,9)
    enemy_length.enemies.table[99]=(10,False,6)
    assert attacking.split_attack(m,b.tiles,10,ct.can_split) is None
    ct.unit_count=ct.unit_limit
    enemy_length.enemies.table[99]=(10,False,7)
    assert attacking.split_attack(m,b.tiles,10,ct.can_split) is None


def test_role_timeout_and_flag_disable(monkeypatch):
    ct,m,b,son=child_world(monkeypatch)
    monkeypatch.setattr(hp,'SONAR_PORTALS',True)
    son.role=dict(role=s.PORTAL_COURIER,goal=0,context=2,flags=1,started=0)
    assert son.plan_role(ct,m,b,12) is None and son.role is None
    son.role=dict(role=s.NORMAL,goal=0,context=0,flags=1,started=10)
    monkeypatch.setattr(hp,'SONAR_CHILDREN',False)
    son.plan_role(ct,m,b,10)
    assert son.role is None
