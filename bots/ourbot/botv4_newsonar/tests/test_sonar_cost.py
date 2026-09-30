import hyperparameters as hp
import sonar as s
from mapping import Map
from test_sonar_receive import world


def test_map_cursor_and_queue_are_bounded_on_64_square(monkeypatch):
    m=Map(64,64);m.sym.sym_candidates=0
    for tile in range(m.n):m.set_edge(tile,0,2,-1)
    son=s.Sonar(0,64,64)
    for now in range(40):
        before=len(m.static_dirty)
        son.share_static_map(m,now)
        assert before-len(m.static_dirty)<=hp.SONAR_FACT_BUDGET
        assert len(son.facts)<=hp.SONAR_QUEUE_LIMIT
        assert sum(map(len,son.rotation))==len(son.facts)
    assert len(m.static_slots)==4096


def test_fragment_and_word_caches_bounded_under_flood(monkeypatch):
    ct,m,b,son=world()
    for now in range(10,40):
        ct.sonar_in=[son._encode(s.EXT_FRAGMENT,dict(origin_head=s.tile12(i%20,i//20,20,20),transfer=now%16,index=0,final=0,chunk=i)) for i in range(100)]
        son.receive(ct,m,b,now,False)
        assert son.decoded<=hp.SONAR_RECEIVE_LIMIT
        assert len(son.assemblies)<=hp.SONAR_ASSEMBLY_LIMIT
        assert len(son.recent)<=hp.SONAR_CACHE_LIMIT
        assert len(son.retired)<=hp.SONAR_CACHE_LIMIT


def test_symmetry_permutations_match_coordinates_on_large_map():
    m=Map(64,64)
    mx,my,mxy=m.sym._mirror_idx
    for t in (0,1,63,64,1234,4095):
        x,y=m.xy(t)
        assert mx[t]==m.idx(63-x,y)
        assert my[t]==m.idx(x,63-y)
        assert mxy[t]==m.idx(63-x,63-y)


def test_budget_pause_preserves_search_and_never_proves_a_trap(monkeypatch):
    import budget,pathfinding,safety
    from trapboard import see_all,blank,stamp_self,tiles
    m=see_all(blank(20,20,now=10));body=tiles(m,[(5,7),(5,6),(5,5)]);stamp_self(m,body)
    search=pathfinding.Search(m,body[-1],10)
    monkeypatch.setattr(budget,'exhausted',lambda limit=None:True)
    search.run()
    assert not search.complete() and search.found==-1
    assert safety.safe_check(m,body,[m.idx(6,5)],10)==safety.UNKNOWN_NO_PATH
    monkeypatch.setattr(budget,'exhausted',lambda limit=None:False)
    search.run(max_dist=1)
    assert len(search.dist)>1


def test_virtual_budget_reserves_points(monkeypatch):
    import budget
    monkeypatch.setattr(budget,'_virtual',True)
    monkeypatch.setattr(budget,'_started',None)
    ticks=[100]
    monkeypatch.setattr(budget,'monotonic_ns',lambda:ticks[0])
    budget.begin()
    assert not budget.exhausted(10)
    ticks[0]=110
    assert budget.exhausted(10)
