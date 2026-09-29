import pytest
from mapping import Map


def board():
    m=Map(10,10); m.sym.sym_candidates=0
    return m


@pytest.mark.parametrize('reverse',[False,True])
def test_pair_out_of_order_and_direct_correction(reverse):
    m=board(); a,b=44,88
    facts=[('edge',a,3,42),('edge',b,3,42)]
    for fact in facts[::(-1 if reverse else 1)]: assert m.merge_static_fact(fact)
    assert m.nbr[a] >= 0 and m.nbr[b] >= 0
    assert not m.merge_static_fact(facts[0])
    m.set_edge(a//4,0,1,-1)
    assert m.nbr[b] == -2 and m._portals[42] == [b]
    assert m.nbr[a] == m._geo_nbr[a]
    assert not m.merge_static_fact(facts[0])


def test_shared_conflict_quarantined_and_direct_upgrades():
    m=board(); a=44
    assert m.merge_static_fact(('edge',a,2,-1))
    assert not m.merge_static_fact(('edge',a,1,-1))
    assert m.edge[a] == 0 and a in m.quarantined
    assert not m.merge_static_fact(('edge',a,2,-1))
    m.set_edge(a//4,0,2,-1)
    assert m.provenance[a] == 2 and a not in m.quarantined
    m2=board(); m2.merge_static_fact(('edge',a,2,-1)); m2.set_edge(a//4,0,2,-1)
    assert m2.provenance[a] == 2


def test_pair_atomic_conflict_and_dynamic_arrays_unchanged():
    m=board(); m.set_edge(11,0,2,-1)
    before=[v[:] for v in (m.last_seen,m.occ,m.pearl,m.next_spawn,m.self_seq)]
    assert not m.merge_static_fact(('pair',44,88,7))
    assert m.edge[88] == 0 and not m._portals
    assert before == [m.last_seen,m.occ,m.pearl,m.next_spawn,m.self_seq]
    assert not m.merge_static_fact(('pair',44,91,7))


def test_direct_third_endpoint_evicts_false_shared_link():
    m=board();m.set_edge(11,0,3,7)
    assert m.merge_static_fact(('edge',88,3,7))
    m.set_edge(33,0,3,7)
    assert m._portals[7] == [44,132]
    assert m.edge[88] == 0
    assert not m.merge_static_fact(('edge',88,3,7))
