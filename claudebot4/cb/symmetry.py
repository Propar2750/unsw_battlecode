"""Infers the map's symmetry from what this dragon has seen and mirror-fills the WorldMap.

What a bot can know (claudebot4/VERSION.md has the evidence):
  - Every map is symmetric under one of three maps of the torus (map-info.md): SYM_X
    (x -> w-1-x), SYM_Y (y -> h-1-y) or SYM_ROT (both). The engine never tells a bot which:
    the init block is ID, TEAM, MAP, UNIT_LIMIT only. So it is inferred here, per process;
    a split child starts again from nothing.
  - Static data (kelp, open edges, portal positions and pairings, whether a tile ever
    spawns) is symmetric. Portal ids are not: the mirror of portal pair p is some pair q.
  - Pearl countdowns are shared by a tile and its mirror only under the map's declared
    symmetry (the map file's SYMMETRY line, which not every map has). On maps without it
    the countdowns are independent, so timing is evidence, never a requirement.

Inference. Each candidate has two flags:
  static_ok  cleared when a tile seen for the first time and its mirror (also seen for
             real) disagree on any edge kind or on spawns. The true symmetry can never be
             cleared, so a sole survivor is certain.
  timing_ok  cleared when a tile in view and its mirror both hold a pending spawn round
             (next_spawn > now, so neither value is stale) and the rounds differ. Equal
             rounds on distinct tile pairs are counted as matches.
The symmetry is resolved when exactly one candidate is static_ok, or when exactly one is
both static_ok and timing_ok with at least `timing_matches` distinct matching pairs (the
declared symmetry shares countdowns; on an undeclared map a chance match survives six
distinct pairs with odds of about 1 in 10^6). Until then nothing is mirrored: a wrong
mirror kills. A map that is symmetric in more than one way (big_empty, arena, Colosseum)
resolves only through timing, or never, and then nothing is mirrored.

Mirror fill, once resolved (WorldMap.mirror_tile): every tile seen for the first time
fills its mirror at once; the tiles seen before the resolution are filled from a backlog,
`fill_per_turn` a turn, so the resolving turn stays cheap. Optionally (`mirror_timing`,
off in claudebot4's config), pearl timing is mirrored too once timing has confirmed the
symmetry: the mirror of each tile in view gets its pending spawn round, and an attempt
that fell due there since it was last seen leaves a probable pearl.

Safety net: a tile whose data was inferred is checked when it comes into view
(WorldMap.confirm_tile_edges); any disagreement undoes the fill (WorldMap.unmirror) and
stops inference for good.

Cost (judge points): only newly seen tiles are compared and filled, plus the 49 visible
tiles for timing while undecided, and at most `fill_per_turn` backlog tiles a turn. The
first update builds the three mirror tables (slice copies, ~1M on 64x64). Nothing runs on
a process's first turn (strategy.Brain attaches the tracker on the second).
"""
from .geometry import DIRS, SYM_ROT, SYM_X, SYM_Y, mirror_dir
from .world import SPAWN_NEVER, WorldMap

CANDIDATES = (SYM_X, SYM_Y, SYM_ROT)


def mirror_tables(w: int, h: int) -> list:
    """[tile -> mirror tile] for SYM_X, SYM_Y and SYM_ROT.

    Built from one list of tile ids by slice copies only, so the three tables share its
    int objects: in the judge's sandbox every new int (an allocation) and every Python
    level step costs, and 4096 of either on a 64x64 map is several million points.
    rotation: ids reversed; x mirror: column x is column w-1-x; y mirror = the x
    mirror reversed (y(idx) = n - 1 - x(idx))."""
    n = w * h
    ids = list(range(n))
    x_tab = ids[:]
    for x in range(w):
        x_tab[x::w] = ids[w - 1 - x::w]
    return [x_tab, x_tab[::-1], ids[::-1]]


def mirror_table(sym: int, w: int, h: int) -> list[int]:
    """tile -> mirror tile for one symmetry (see mirror_tables)."""
    if sym not in CANDIDATES:
        raise ValueError(f"unknown symmetry {sym}")
    return mirror_tables(w, h)[sym]


class SymmetryTracker:
    """Per-process symmetry inference and mirror fill for one WorldMap (see the module doc).

    vision calls `update(now, visible)` once per turn, after the window is written into the
    world; `world.fresh` then holds the tiles seen for the first time.
    """
    __slots__ = ("world", "timing_matches", "mirror_timing", "fill_per_turn", "tabs", "perms",
                 "static_ok", "timing_ok", "matches", "resolved", "timing_confirmed", "broken",
                 "seen", "backlog", "filled")

    def __init__(self, world: WorldMap, timing_matches: int = 6, mirror_timing: bool = False,
                 fill_per_turn: int = 30):
        self.world = world
        self.timing_matches = timing_matches
        self.mirror_timing = mirror_timing
        self.fill_per_turn = fill_per_turn
        self.tabs = None              # built by the first update
        self.perms = [tuple(mirror_dir(c, d) for d in DIRS) for c in CANDIDATES]
        self.static_ok = [True, True, True]
        self.timing_ok = [True, True, True]
        self.matches: list[set] = [set(), set(), set()]
        self.resolved = -1            # SYM_X / SYM_Y / SYM_ROT once certain
        self.timing_confirmed = False
        self.broken = False           # a contradiction after resolving: mirror nothing, ever
        self.seen: list[int] = []     # tiles seen for real, in order
        self.backlog: list[int] = []  # seen tiles whose mirror is still to be filled
        self.filled: list[int] = []   # tiles mirror_tile wrote (for unmirror)

    def candidates(self) -> list[int]:
        """The symmetries still consistent with the static data seen."""
        return [c for c in CANDIDATES if self.static_ok[c]]

    def update(self, now: int, visible) -> None:
        """Consumes world.fresh (the tiles seen for the first time) and `visible` (this
        turn's window) for round `now`: inference while undecided, then mirror fill.

        The call that resolves the symmetry fills nothing: it already pays for the
        comparisons, so the fill starts on the next turn (the judge meters every turn
        separately). The mirror tables are built on the first call, which is why
        strategy.Brain attaches the tracker only from a process's second turn: the first
        turn already pays for interpreter start-up and imports. world.fresh keeps the
        tiles seen before that, so nothing is lost.
        """
        world = self.world
        fresh = world.fresh
        world.fresh = []
        if self.broken:
            return
        if world.sym_conflict:
            self._break()
            return
        self.seen.extend(fresh)
        if self.tabs is None:
            self.tabs = mirror_tables(world.w, world.h)
        if self.resolved < 0:
            if fresh:
                self._eliminate_static(fresh)
            self._check_timing(now, visible)
            self._decide()
            if self.resolved >= 0:
                self.backlog = self.seen[:]
            return
        if not self.timing_confirmed and self.mirror_timing and self.timing_ok[self.resolved]:
            self._check_timing(now, visible)
            self._confirm_timing()
        self._fill(fresh)
        if self.timing_confirmed and self.mirror_timing:
            self._mirror_timing(now, visible)
        if world.sym_conflict:
            self._break()
            return
        if world.relink_pending:
            world.relink_portals()

    # -------------------------------------------------------------- inference

    def _eliminate_static(self, fresh) -> None:
        world = self.world
        edge, spawns, last_seen = world.edge, world.spawns, world.last_seen
        for c in CANDIDATES:
            if not self.static_ok[c]:
                continue
            tab = self.tabs[c]
            ms = list(map(tab.__getitem__, fresh))
            if max(map(last_seen.__getitem__, ms)) < 0:
                continue            # no mirror seen yet: the common case, decided at C speed
            p0, p1, p2, p3 = self.perms[c]
            for t, m in zip(fresh, ms):
                if last_seen[m] < 0:
                    continue
                tb, mb = t * 4, m * 4
                if (spawns[t] != spawns[m] or edge[tb] != edge[mb + p0] or edge[tb + 1] != edge[mb + p1]
                        or edge[tb + 2] != edge[mb + p2] or edge[tb + 3] != edge[mb + p3]):
                    self.static_ok[c] = False
                    break

    def _check_timing(self, now: int, visible) -> None:
        live = [c for c in CANDIDATES if self.static_ok[c] and self.timing_ok[c]]
        if self.resolved >= 0:
            live = [self.resolved] if self.resolved in live else []
        if not live or not visible:
            return
        next_spawn = self.world.next_spawn
        cap = self.timing_matches
        get_ns = next_spawn.__getitem__
        for c in live:
            tab = self.tabs[c]
            ms = list(map(tab.__getitem__, visible))
            if max(map(get_ns, ms)) <= now:
                continue            # no mirror holds a pending round: nothing to compare
            found = self.matches[c]
            for t, m in zip(visible, ms):
                nm = next_spawn[m]
                if nm <= now or m == t:
                    continue
                ns = next_spawn[t]
                if ns <= now:
                    continue
                if nm != ns:
                    self.timing_ok[c] = False
                    break
                if len(found) < cap:
                    found.add((t if t < m else m, ns))

    def _decide(self) -> None:
        live = self.candidates()
        if len(live) == 1:
            self._resolve(live[0])
            return
        both = [c for c in live if self.timing_ok[c]]
        if len(both) == 1 and len(self.matches[both[0]]) >= self.timing_matches:
            self._resolve(both[0])

    def _confirm_timing(self) -> None:
        c = self.resolved
        if self.timing_ok[c] and len(self.matches[c]) >= self.timing_matches:
            self.timing_confirmed = True
            self.backlog = self.seen[:]      # carry the pending spawn rounds seen so far

    def _resolve(self, c: int) -> None:
        self.resolved = c
        self.world.set_mirror(self.tabs[c], self.perms[c])
        self.timing_confirmed = self.timing_ok[c] and len(self.matches[c]) >= self.timing_matches

    def _break(self) -> None:
        self.broken = True
        self.backlog = []
        self.world.unmirror(self.filled)
        self.filled = []

    # ------------------------------------------------------------------ fill

    def _fill(self, fresh) -> None:
        world = self.world
        tab = self.tabs[self.resolved]
        mirror_tile = world.mirror_tile
        filled = self.filled
        timing = self.timing_confirmed and self.mirror_timing
        for t in fresh:
            m = tab[t]
            if mirror_tile(t, m):
                filled.append(m)
        if self.backlog:
            # newest first: the dragon resolved the symmetry near an axis, so the tiles it
            # saw last have their mirrors near it
            chunk = self.backlog[-self.fill_per_turn:]
            del self.backlog[-self.fill_per_turn:]
            next_spawn = world.next_spawn
            for t in chunk:
                m = tab[t]
                if mirror_tile(t, m):
                    filled.append(m)
                if timing and next_spawn[t] > next_spawn[m]:
                    self._copy_spawn(t, m, -1)

    def _mirror_timing(self, now: int, visible) -> None:
        tab = self.tabs[self.resolved]
        last_seen = self.world.last_seen
        for t in visible:
            m = tab[t]
            if last_seen[m] != now:
                self._copy_spawn(t, m, now)

    def _copy_spawn(self, t: int, m: int, now: int) -> None:
        """Gives the unseen-this-turn tile m the pending spawn round of its mirror t.
        An attempt m had due since it was last looked at is kept as a probable pearl
        (the shared countdown fired there too, unless m was occupied)."""
        world = self.world
        ns = world.next_spawn[t]
        if ns <= 0 or ns <= now or world.spawns[m] == SPAWN_NEVER:
            return
        old = world.next_spawn[m]
        if old >= ns:
            return          # the same round, or a newer one seen at m itself
        if 0 < old < ns and world.last_seen[m] < old:
            world.pearl[m] = 1
        world.next_spawn[m] = ns
