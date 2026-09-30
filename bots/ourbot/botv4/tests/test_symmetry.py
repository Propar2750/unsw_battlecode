from __future__ import annotations
import pytest
from helper import Team, Direction
from mapping import Map, N, E, S, W
from symmetry import SYM_X, SYM_Y, SYM_XY, PORTAL_ID_UNKNOWN
from conftest import FakeCt

def test_symmetry_elimination():
    ct = FakeCt(10, 10, head=(2, 2))
    m = Map(10, 10)
    
    ct.kelp.add((2, 2, E))
    ct.kelp.add((2, 7, E)) 
    
    ct.head_xy = (2, 2)
    m.update(ct, 1)
    ct.head_xy = (2, 7)
    m.update(ct, 2)
    ct.head_xy = (7, 2)
    m.update(ct, 3)
    
    assert m.sym.sym_candidates == 0b010
    assert m.sym.symmetry() == SYM_Y

def test_mirror_fill_portals():
    # Use 20x20. Head at (5, 5). Vision is [2..8].
    # Mirror of (5,5) under SYM_X is (14, 5). 14 is out of vision!
    ct = FakeCt(20, 20, head=(5, 5))
    m = Map(20, 20)
    
    # Fake that symmetry just resolved to SYM_X
    m.sym.sym_candidates = 0b001
    m.sym.just_resolved = True
    
    # Add a portal at (5, 5) East
    ct.portals[(5, 5, E)] = 5
    
    m.update(ct, 1)
    
    assert m.edge[(5 * 20 + 5) * 4 + E] == 3
    assert m.portal_id[(5 * 20 + 5) * 4 + E] == 5
    
    # Under SYM_X, mirror of (5, 5) is (14, 5). 
    # East edge mirrors to West edge.
    m_slot = (5 * 20 + 14) * 4 + W
    
    assert m.edge[m_slot] == 3
    assert m.portal_id[m_slot] == PORTAL_ID_UNKNOWN # -2
    assert m.nbr[m_slot] == -2
