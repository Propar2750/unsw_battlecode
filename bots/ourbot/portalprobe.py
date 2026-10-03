"""Portal probe: a sonar through every portal edge next to our head, read on the next turn.

Spec docs/specs/2026-10-03-portal-probe.md (issue #30, the fix for #24). User,
2026-10-03: "when we reach to a portal adjacent tile that turn we will send the
sonar if we get back an kelp echo we assume it is safe to go ... if we have echo
from a dragon that is level(1) and if we recieve the other dragons sonar(2) we
have confirmation that there is a bot in front".

One instance per process, `probe`. main.py calls probe.read right after
intel.board.update and probe.send after body.predict; send returns True when it
sent probes, and then intel.board.send does not run (echo counts are totals over
everything we send, so a probe turn sends nothing else).

read builds, for this turn only:
  wall_dirs   directions from our head that are a wall: a peer's probe came from
              that exit (level 2), our queen's known head is on that exit, or an
              unknown-exit edge matched by elimination (wall only, never a peer);
              their known exit tiles are added to m.reserved;
  avoid_dirs  level 1 (our probes echoed off a dragon) when we are longer than
              PORTAL_SMALL_LENGTH: planners skip that first step if they can;
  peers       (d, length, stuck, intent) of each level-2 probe, for step P.

Behaviour and edge cases:
  - nothing near a portal: read returns after one test, send returns False;
  - the queen: never probes, never reads (her sets stay empty);
  - echoes count only if last turn's probes were sent from this turn's head;
  - a packet from our own head tile is our own probe heard back: skipped (never a peer or a wall);
  - a probe packet whose (x, y) is no exit of a portal next to our head is
    dropped (its ray hit our body, not our head);
  - the edge behind the head (whose nbr is the predicted neck) is never probed:
    a sonar sent into our own body leaves from the tail;
  - several probed edges share one echo total: any dragon echo makes all of them level 1;
  - our own body on a probe's ray (traced over tiles seen this round) is
    subtracted from the dragon echoes;
  - next_dir is set by movement.sprint (the first planned direction not sent
    this turn) and reset to -1 at the start of every read.
"""
import communication
import config
import hyperparameters
import intel
import policy
from helper import Direction

_DIRS = (Direction.NORTH, Direction.EAST, Direction.SOUTH, Direction.WEST)


class Probe:
    __slots__ = ("sent", "sent_from", "self_expected", "wall_dirs", "avoid_dirs", "peers", "next_dir", "log")

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        """Forget everything (a new process, and tests)."""
        self.sent = ()           # directions probed last turn
        self.sent_from = -1      # the head they were sent from
        self.self_expected = 0   # how many of them should echo off our own body
        self.wall_dirs = set()
        self.avoid_dirs = set()
        self.peers = []
        self.next_dir = -1
        self.log = []            # DEBUG lines for main.py

    def read(self, ct, m, now: int, pol) -> None:
        """This turn's wall_dirs, avoid_dirs and peers (module docstring). Call after intel.board.update."""
        self.next_dir = -1
        if self.wall_dirs:
            self.wall_dirs = set()
        if self.avoid_dirs:
            self.avoid_dirs = set()
        if self.peers:
            self.peers = []
        sent, heard = self.sent, intel.board.probes
        if not (sent or heard) or not hyperparameters.PORTAL_PROBE or pol is policy.QUEEN:
            self.sent = ()
            return
        self.sent, expected = (), self.self_expected
        self.self_expected = 0
        pos = ct.get_position()
        head = m.idx(pos.x, pos.y)
        base = head * 4
        nbr, edge = m.nbr, m.edge
        portal = [d for d in range(4) if edge[base + d] == 3]
        walls, peers = set(), []
        unknown = [d for d in portal if nbr[base + d] == -2]
        for x, y, length, stuck, intent in heard:
            if x >= m.w or y >= m.h:
                continue
            t = m.idx(x, y)
            if t == head:
                continue                              # our own probe, delivered to us (it may hit the sender)
            d = next((d for d in portal if nbr[base + d] == t), -1)
            if d >= 0:
                walls.add(d)
                peers.append((d, length, stuck, intent))
            elif len(unknown) == 1:
                walls.add(unknown[0])                 # wall only: can't tell it came from that exit
            if config.DEBUG:
                self.log.append(("PORTAL peer", now, d, f"{x},{y}", f"len={length}", f"stuck={stuck}", f"intent={intent}"))
        q = intel.board.queen_xy(now)
        if q is not None and q[0] < m.w and q[1] < m.h:
            qt = m.idx(q[0], q[1])
            for d in portal:
                if nbr[base + d] == qt:
                    walls.add(d)
        if sent and self.sent_from == head:
            e = ct.get_sonar_echoes()
            dragons = e.ally + e.ally_head + e.enemy + e.enemy_head - expected
            level1 = dragons > 0
            if level1 and ct.get_length() > hyperparameters.PORTAL_SMALL_LENGTH:
                self.avoid_dirs = set(sent) - walls
            if config.DEBUG:
                for d in sent:
                    lvl = 2 if d in walls else (1 if level1 else 0)
                    self.log.append(("PORTAL", now, d, f"L{lvl}", f"echo={e.kelp},{e.ally},{e.ally_head},{e.enemy},{e.enemy_head}", f"self={expected}"))
        if walls:
            self.wall_dirs = walls
            tiles = {nbr[base + d] for d in walls if nbr[base + d] >= 0}
            if tiles:
                m.reserved = m.reserved | tiles       # a new set: intel rebuilds m.reserved every turn
        self.peers = peers

    def send(self, ct, m, body, now: int, pol) -> bool:
        """Probe through every portal edge next to our predicted head (not behind it).
        True if it sent probes (then nothing else is sent this turn), else False."""
        if not hyperparameters.PORTAL_PROBE or pol is policy.QUEEN:
            return False
        tiles = body.predicted
        if not tiles or tiles[-1] < 0:
            return False
        head = tiles[-1]
        base = head * 4
        neck = tiles[-2] if len(tiles) >= 2 else -3
        edge, nbr = m.edge, m.nbr
        dirs = [d for d in range(4) if edge[base + d] == 3 and nbr[base + d] != neck]
        if not dirs:
            return False
        stuck = 1 if _stuck(m, tiles, head, now) else 0
        x, y = m.xy(head)
        length, nd = len(tiles), self.next_dir
        for d in dirs:
            ct.send_sonar(_DIRS[d], communication.encode_probe(x, y, length, stuck, 1 if d == nd else 0))
        self.sent, self.sent_from = tuple(dirs), head
        self.self_expected = sum(_hits_self(m, tiles, head, d, now) for d in dirs)
        return True


def _stuck(m, tiles, head: int, now: int) -> bool:
    """True if no non-portal step from head leads to a tile that is on the map (>= 0), not
    our predicted body bar its tail (tiles[0] moves off), not in m.reserved, and holds no
    dragon seen this round. A 1-step guess about next turn (spec §4.2)."""
    base = head * 4
    edge, nbr, occ, seen, reserved = m.edge, m.nbr, m.occ, m.last_seen, m.reserved
    body = set(tiles[1:])
    for d in range(4):
        if edge[base + d] == 3:
            continue
        t = nbr[base + d]
        if t < 0 or t in body or t in reserved or (occ[t] and now - seen[t] <= 0):
            continue
        return False
    return True


def _hits_self(m, tiles, head: int, d: int, now: int) -> int:
    """1 if the probe from head in direction d should stop on our own body, else 0.
    Walks the ray over m.nbr (straight on, through linked portals) for at most w + h
    tiles; stops with 0 at kelp, an unknown exit, a tile not seen this round, or a
    dragon seen there (we can't know what the engine will hit first)."""
    body = set(tiles)
    nbr, seen, occ = m.nbr, m.last_seen, m.occ
    t = head
    for _ in range(m.w + m.h):
        t = nbr[t * 4 + d]
        if t < 0:
            return 0
        if t in body:
            return 1
        if seen[t] != now or occ[t]:
            return 0
    return 0


probe = Probe()
