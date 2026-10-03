"""Endgame merge with the queen first: in the last MERGE_ROUNDS rounds, dragons give their length to longer allies.

Spec docs/specs/2026-10-02-attack-merge.md §2 (botv3/botv4's merge, reworked);
sonar v2, docs/specs/2026-10-02-sonar.md; merge v2 (equal lengths, target
relays), docs/specs/2026-10-03-merge-v2.md.
  - Every normal dragon without a merge target sonars a STATUS word (its
    head after this turn's move, its length) each endgame turn
    (intel.board.send, called by main after body.predict).
  - The queen sends her QUEEN_POS every turn; heard the round it was sent it
    counts as communication.MAX_LENGTH (1023), not her real length
    (intel.board.merge_msgs), so every other dragon hears her as the longest
    ally: she is always the first to be merged into. She never suicides or
    walks to anyone.
  - A normal dragon within vision range of a longer ally's head sends no
    action (suicide), so its dropped pearls feed that ally (suicide_now).
    User, 2026-10-03: "in equal length bots the one that hears the message
    should die": with MERGE_EQUAL_DIES an ally as long as us in range kills
    us too, but only if we have no merge target.
  - A normal dragon that heard a longer ally lately walks towards its head
    (walk), MergeTarget keeping the longest one heard: the queen when heard.
  - User, 2026-10-03: "if a snake is walking towards a longer snake, instead
    of relaying its position on those turns, it should relay the longer
    snake's known position and the round". With MERGE_RELAY a dragon with a
    merge target sends TARGET (the target's head, length and sighting round)
    instead of STATUS; a dragon hearing it takes it as a merge target (walk
    only, never a suicide) and relays it on with the same round, so it
    spreads hop by hop and dies MERGE_TARGET_MAX_AGE rounds after the
    sighting. The queen's position spreads this way too (length 1023).
"""
import communication
import config
import hyperparameters as hp
import intel
import movement
import pathfinding
import policy
import safety
from helper import Constants


def merging(now: int) -> bool:
    """In the last MERGE_ROUNDS rounds of the game."""
    return now >= Constants.MAX_ROUNDS - hp.MERGE_ROUNDS


def suicide_now(ct, m, now: int, body_tiles=()) -> bool:
    """A normal dragon's merge check, first thing in its endgame turn.

    Takes this turn's ally messages (intel.board.merge_msgs, filled by main
    before planning) and relays (intel.board.relay_msgs), remembers the
    longest ally longer than us (communication.merge_target; a relay with
    an older sighting replaces a valid remembered target only if it is
    longer: "Longer or not older"), and returns True if a longer ally's head
    is within vision range of ours: the caller then sends no action. With
    MERGE_EQUAL_DIES, an ally as long as us in range counts too if we have
    no merge target after hearing this turn (spec
    docs/specs/2026-10-03-merge-v2.md §1).

    Edge cases: a dragon walking to a longer ally (a target) walks on past
    an equal one; the queen is never equal (she counts as 1023); our
    length is the start of our turn's, the sender's the one after its
    move (a pearl eaten that turn can make them differ by one; accepted).
    body_tiles (body.tiles at the start of the turn, from normal_turn): a
    message on one of our own tiles is never a target (user: "Ignore
    targets on our body"; after a split a relay of our own old head is
    longer than us); the set is built once, only on a turn with messages.
    Empty (tests, or no body yet): nothing is filtered.
    """
    msgs = intel.board.merge_msgs
    relays = intel.board.relay_msgs
    length = ct.get_length()
    target = communication.merge_target
    own = set(body_tiles) if body_tiles and (msgs or relays) else ()
    target.hear(msgs, now, length, relays, own, m.w)          # relays: walk only, never a suicide
    ties = hp.MERGE_EQUAL_DIES and target.get(now, length) is None
    pos = ct.get_position()
    if communication.should_suicide(msgs, pos.x, pos.y, length, m.w, m.h, ties):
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
