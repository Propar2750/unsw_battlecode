"""Normal dragons defending our queen. Called in normal_turn after the attack check, before pearls.

Spec docs/specs/2026-10-02-sonar.md §4 (skeleton from 2026-10-02-splitting.md
§4). The queen's position comes from sonar or our own sight
(intel.board.queen_xy): she sends it every turn, and every normal dragon that
knows it re-sends it with its age.

When a normal dragon defends the queen
--------------------------------------
User, 2026-10-02: "the first use case is for the queen to relay her position
so all the people who recieve this message will store that location. , it
will be a part of defend_queen.py which is the first priority for a normal
bot, so after they store this information. The defend_queen.py will make them
check if any enemy bot has view our queen bot. And if we deem them a threat as
in if we are unsure that it can attack or not or we are sure that it can
attack". So: we know where the queen is (seen or heard within
QUEEN_POS_MAX_AGE rounds), and an enemy head we see this round
  - can see her: wrapped Chebyshev distance to her head tile <= VISION_RADIUS;
  - can (or might) reach her head this turn: safety._can_reach with the
    queen's fear length (safety.reach_length under policy.QUEEN: a sure
    length as is, an unsure one + QUEEN_UNSURE_EXTRA, no record = full reach).

What it does
------------
User, 2026-10-02: "then we will sprint into the enemys head if we can." Of the
threats, closest to the queen first (Chebyshev, then Manhattan, then tile
index), the first one our sprint can reach (attacking.sprint_attack_viable)
gets a head-to-head trade (both heads die), at any length of ours. No viable
sprint: nothing, and the turn goes on (merge walk, pearls, ...).
"""
import attacking
import config
import intel
import policy
import safety
from helper import Constants


def threats(m, qt: int, now: int) -> list:
    """Enemy heads seen this round that can see the queen's head tile qt and can (or might) reach it this turn.

    Heads: m.enemy_view, occ bit 2, last_seen == now, each tile once. Sorted
    closest to qt first: wrapped Chebyshev, then wrapped Manhattan, then
    tile index. No blocking set is passed to _can_reach: the queen's body is
    known to us only as far as occ shows it.

    Cost: one _can_reach per enemy head within VISION_RADIUS of qt.

    Edge cases: a head on qt itself (she has moved off it) is no threat
    (_can_reach(h, h) is False); a head that sees her but can't reach her
    is left out.
    """
    w, bh = m.w, m.h
    qy, qx = divmod(qt, w)
    occ, last_seen = m.occ, m.last_seen
    r = Constants.VISION_RADIUS
    out, done = [], set()
    for h in m.enemy_view:
        if not occ[h] & 4 or h in done or last_seen[h] != now:    # bit 2: is_head
            continue
        done.add(h)
        hy, hx = divmod(h, w)
        dx = abs(hx - qx)
        dx = min(dx, w - dx)
        dy = abs(hy - qy)
        dy = min(dy, bh - dy)
        if dx > r or dy > r:
            continue                                # it can't see her
        length = safety.reach_length(m, h, policy.QUEEN)
        if safety._can_reach(m, h, qt, length, set(), now):
            out.append((max(dx, dy), dx + dy, h))
    out.sort()
    return [h for _, _, h in out]


def defend(ct, m, body, now: int) -> bool:
    """Trade into an enemy head that threatens the queen, if our sprint reaches it. Returns True if an action was sent.

    Edge cases:
      - no queen position (never heard, older than QUEEN_POS_MAX_AGE, or the
        queen is dead): False;
      - our head unknown or no body tiles: False;
      - the stored position may be up to 2 rounds old: we defend the tile
        she was on;
      - several of our dragons see the same threat: each trades if it can
        (the first to move kills it; the others then don't see it);
      - a threat next to us: a 1-step move into its head;
      - the enemy queen as a threat: kill_queen, earlier in the turn, already
        tried her; if it couldn't reach her, neither can this.
    """
    q = intel.board.queen_xy(now)
    if q is None:
        return False
    pos = ct.get_position()
    head = m.idx(pos.x, pos.y)
    tiles = body.tiles
    if head < 0 or not tiles:
        return False
    qt = m.idx(q[0], q[1])
    for h in threats(m, qt, now):
        dirs = attacking.sprint_attack_viable(m, tiles, head, h, now)
        if dirs:
            if config.DEBUG:
                ct.output_log("DEFENDQ", now, h, f"{q[0]},{q[1]}", now - intel.board.queen[2], len(dirs))
            attacking.attack(ct, dirs)
            return True
    return False
