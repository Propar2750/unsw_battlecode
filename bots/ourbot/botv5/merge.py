"""Endgame merge with the queen first: in the last MERGE_ROUNDS rounds, dragons give their length to longer allies.

Spec docs/specs/2026-10-02-attack-merge.md §2 (botv3/botv4's merge, reworked).
  - Every dragon broadcasts its head (after this turn's move) and length by
    sonar each endgame turn (send_status, called by main after body.predict).
  - The queen broadcasts communication.MAX_LENGTH (1023), not her real length,
    so every other dragon hears her as the longest ally: she is always the
    first to be merged into. She never suicides or walks to anyone.
  - A normal dragon within vision range of a longer ally's head sends no
    action (suicide), so its dropped pearls feed that ally (suicide_now).
  - A normal dragon that heard a longer ally lately walks towards its head
    (walk), MergeTarget keeping the longest one heard: the queen when heard.
"""
import communication
import config
import hyperparameters as hp
import movement
import pathfinding
import policy
import safety
from helper import Constants


def merging(now: int) -> bool:
    """In the last MERGE_ROUNDS rounds of the game."""
    return now >= Constants.MAX_ROUNDS - hp.MERGE_ROUNDS


def send_status(ct, m, body, now: int, pol) -> None:
    """While merging, sonar our head after this turn's move and our length (the queen: MAX_LENGTH).

    Call after body.predict (sonars are cast after the action). Sends nothing
    before the endgame, or if the head after the move is unknown.
    """
    if not merging(now):
        return
    tiles = body.predicted
    if not tiles or tiles[-1] < 0:
        return
    x, y = m.xy(tiles[-1])
    length = communication.MAX_LENGTH if pol is policy.QUEEN else len(tiles)
    communication.send_all(ct, communication.encode_status(x, y, length))


def suicide_now(ct, m, now: int) -> bool:
    """A normal dragon's merge check, first thing in its endgame turn.

    Reads this turn's ally messages, remembers the longest ally longer than
    us (communication.merge_target), and returns True if a longer ally's head
    is within vision range of ours: the caller then sends no action.
    """
    pos = ct.get_position()
    msgs = []
    for word in ct.get_sonar_messages():
        msg = communication.decode(word)
        if msg is not None and msg[0] == communication.TYPE_STATUS and (msg[1], msg[2]) != (pos.x, pos.y):
            msgs.append(msg[1:])                   # our own ray coming back names our head: left out
    length = ct.get_length()
    communication.merge_target.hear(msgs, now, length)
    if communication.should_suicide(msgs, pos.x, pos.y, length, m.w, m.h):
        if config.DEBUG:
            ct.output_log("MERGE suicide", now, length)
        return True
    return False


def walk(ct, m, tiles, head: int, now: int) -> bool:
    """A normal dragon walks one step towards the longer ally it heard lately (the queen first). True if sent."""
    t = communication.merge_target.get(now, ct.get_length())
    if not t:
        return False
    d = walk_dir(m, tiles, head, now, t[0], t[1])
    if d < 0:
        return False
    if config.DEBUG:
        ct.output_log("MERGE walk", now, t[0], t[1], d)
    movement.step(ct, m, head, d, now, pol=policy.NORMAL)
    return True


def walk_dir(m, body_tiles, head: int, now: int, tx: int, ty: int) -> int:
    """First direction of a capped A* walk from head towards an ally's head at (tx, ty), or -1 (botv4's).

    Out of vision range (wrapped Chebyshev distance > VISION_RADIUS), the goal
    is the nearest tile within VISION_RADIUS of (tx, ty): there we hear its
    sonar and suicide. Already in range, the goal is the nearest tile within
    1 of (tx, ty). pathfinding.astar_toward, capped at MERGE_WALK_MAX_NODES
    nodes. The first step is not flagged by safety.enemy_check, and
    safe_check after it is not NO_WAY_BACK.

    Edge cases: head < 0 or no body_tiles: -1; already within 1 of (tx, ty):
    -1; boxed in, or the first step fails safe_check: -1.
    """
    if head < 0 or not body_tiles:
        return -1
    pol = policy.NORMAL
    w, h = m.w, m.h

    def cheb(idx):
        dx = abs(idx % w - tx)
        dy = abs(idx // w - ty)
        return max(min(dx, w - dx), min(dy, h - dy))

    near = cheb(head)
    r = Constants.VISION_RADIUS
    if near <= 1:
        return -1
    reach = r if near > r else 1
    hb = head * 4
    avoid = {n for n in m.nbr[hb:hb + 4] if safety.enemy_check(m, n, now, body_tiles, pol=pol)}
    d = pathfinding.astar_toward(m, head, m.idx(tx, ty), now, lambda idx: cheb(idx) <= reach,
                                 hp.MERGE_WALK_MAX_NODES, avoid)
    if d < 0:
        return -1
    step = m.nbr[hb + d]
    if safety.safe_check(m, body_tiles, [step], now, eat=bool(m.pearl[step]), pol=pol) == safety.NO_WAY_BACK:
        return -1
    return d
