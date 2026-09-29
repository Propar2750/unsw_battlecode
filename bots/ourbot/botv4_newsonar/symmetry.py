"""
Symmetry inference and mirror-fill logic.
Separated to keep mapping.py clean.
"""

from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from mapping import Map

# Symmetry bits
SYM_X  = 0    # bit 0: vertical mirror
SYM_Y  = 1    # bit 1: horizontal mirror
SYM_XY = 2    # bit 2: 180 deg rotation

# Directions
N, E, S, W = 0, 1, 2, 3

PORTAL_ID_UNKNOWN = -2

class SymmetryTracker:
    __slots__ = ("sym_candidates", "_sym_resolved_round", "just_resolved", "_mirror_idx", "_mirror_dir")

    def __init__(self, w: int, h: int) -> None:
        self.sym_candidates = 0b111
        self._sym_resolved_round = -1
        self.just_resolved = False

        n = w * h
        # Build row permutations with C-level ranges; this also bounds newborn
        # initialization on 64x64 boards without a Python loop per tile.
        mx, my = [], []
        for y in range(h):
            mx.extend(range((y+1)*w-1,y*w-1,-1))
            my.extend(range((h-y-1)*w,(h-y)*w))
        mxy = list(range(n-1,-1,-1))

        self._mirror_idx = [mx, my, mxy]
        self._mirror_dir = [
            [N, W, S, E],    # SYM_X
            [S, E, N, W],    # SYM_Y
            [S, W, N, E],    # SYM_XY
        ]

    def symmetry(self) -> int | None:
        """Returns the resolved symmetry bit (0, 1, or 2), or None if unresolved."""
        c = self.sym_candidates
        if c == 1: return SYM_X
        if c == 2: return SYM_Y
        if c == 4: return SYM_XY
        return None

    def on_new_edge(self, m: Map, idx: int, d: int, edge_type: int) -> None:
        cands = self.sym_candidates
        if cands == 0 or (cands & (cands - 1)) == 0:
            return  # Already resolved

        for c in range(3):
            bit = 1 << c
            if cands & bit:
                md = self._mirror_dir[c][d]
                midx = self._mirror_idx[c][idx]
                m_etype = m.edge[midx * 4 + md]
                if m.provenance[midx * 4 + md] == 2 and m_etype != edge_type:
                    self.sym_candidates &= ~bit
                    cands = self.sym_candidates

        self._check_resolved()

    def on_new_spawn(self, m: Map, idx: int, spawn_type: int) -> None:
        cands = self.sym_candidates
        if cands == 0 or (cands & (cands - 1)) == 0:
            return

        for c in range(3):
            bit = 1 << c
            if cands & bit:
                midx = self._mirror_idx[c][idx]
                m_spawn = m.spawns[midx]
                if m_spawn != 0 and m_spawn != spawn_type:
                    self.sym_candidates &= ~bit
                    cands = self.sym_candidates
                    
        self._check_resolved()

    def _check_resolved(self) -> None:
        cands = self.sym_candidates
        if cands != 0 and (cands & (cands - 1)) == 0:
            if self._sym_resolved_round == -1:
                self.just_resolved = True

    def backfill_all_seen(self, m: Map, round_num: int) -> None:
        """Called exactly once, on the turn symmetry resolves."""
        self._sym_resolved_round = round_num
        self.just_resolved = False
                
        # Debug print so you can see it working in the console
        sym_names = ["X (Vertical Mirror)", "Y (Horizontal Mirror)", "XY (180° Rotation)"]
        resolved_sym = self.sym_candidates.bit_length() - 1
        import config
        if config.DEBUG:
            print(f"LOG -> [Dragon {m.my_id}] SYMMETRY RESOLVED: {sym_names[resolved_sym]} on round {round_num}! Mirror-filling {len(m.seen_history)} tiles.")

        
        for idx in m.seen_history:
            self.mirror_fill_tile(m, idx)

    def mirror_fill_tile(self, m: Map, idx: int) -> None:
        """Fills all static data for a single tile to its mirror."""
        c = self.sym_candidates.bit_length() - 1
        midx = self._mirror_idx[c][idx]
        mirror_dir = self._mirror_dir[c]

        # Spawns
        if m.spawns[idx] != 0 and m.spawns[midx] == 0:
            m.spawns[midx] = m.spawns[idx]

        # Pearl timings
        if m.next_spawn[idx] != 0 and m.next_spawn[midx] == 0:
            m.next_spawn[midx] = m.next_spawn[idx]

        if idx in m.pearl_tiles and midx not in m.pearl_tiles:
            m.pearl_tiles.add(midx)

        # Edges
        for d in range(4):
            slot = idx * 4 + d
            e = m.edge[slot]
            if e != 0:
                self.mirror_fill_edge(m, idx, d, e)

    def mirror_fill_edge(self, m: Map, idx: int, d: int, edge_type: int) -> None:
        """Fills a single discovered edge to the mirror."""
        c = self.sym_candidates.bit_length() - 1
        md = self._mirror_dir[c][d]
        midx = self._mirror_idx[c][idx]
        mslot = midx * 4 + md
        
        if m.edge[mslot] != 0:
            return

        if edge_type == 3:
            # Portal exists but we don't know the mirror's actual portal ID
            d2 = (md + 2) & 3
            slot2 = m._geo_nbr[mslot] * 4 + d2
            m.edge[mslot] = 3
            m.edge[slot2] = 3
            m.portal_id[mslot] = PORTAL_ID_UNKNOWN
            m.portal_id[slot2] = PORTAL_ID_UNKNOWN
            m.nbr[mslot] = -2
            m.nbr[slot2] = -2
        else:
            # open or kelp -> safe to use set_edge directly
            m.set_edge(midx, md, edge_type, -1, source=0)

    def mirror_fill_spawn(self, m: Map, idx: int) -> None:
        """Fills spawn data to the mirror immediately upon discovery."""
        c = self.sym_candidates.bit_length() - 1
        midx = self._mirror_idx[c][idx]
        
        if m.spawns[idx] != 0 and m.spawns[midx] == 0:
            m.spawns[midx] = m.spawns[idx]
        if m.next_spawn[idx] != 0 and m.next_spawn[midx] == 0:
            m.next_spawn[midx] = m.next_spawn[idx]
        if idx in m.pearl_tiles and midx not in m.pearl_tiles:
            m.pearl_tiles.add(midx)
