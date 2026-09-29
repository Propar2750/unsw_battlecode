"""Sonar messages and gossip (claudeswarm1).

Dragons share no memory; the only channel is sonar (documentation/official/sonar.md):
up to four u64 rays per turn, N, E, S, W from the head (a ray opposite our facing leaves
from the tail), through portals and the wrap, stopping at the first kelp or dragon
body, whose owner reads it at the start of its next turn. So a message reaches whoever
happens to stand in that line, possibly the sender itself; nothing says who sent it.
Information spreads by gossip: every dragon re-sends the best it knows every turn, so a
fact travels the swarm in relays, one hop per turn at most.

We assume the enemy neither reads nor forges our rays (the orchestrator's call): all 64
bits are payload, with a cheap range check on decode (a zero or garbage word, or one of
our own rays come back to us, is either rejected or harmless: merging is idempotent).

Word layout, most significant bit first:

    bits 62-63  type     T_CHAMP (0): our team's champion claim; T_ENEMY (1): a big enemy;
                         T_DEAD (2): our champion seen dead (id; length, x, y unused but valid)
    bits 48-61  id       dragon id (14 bits, ids above 16383 wrap: harmless, see below)
    bits 36-47  length   known length (12 bits, clamped to 4095)
    bits 30-35  x        head column
    bits 24-29  y        head row
    bits 15-23  round    the round the facts were true (9 bits: 0-511)
    bits 13-14  facing   the head's heading, N E S W = 0-3
    bit     12  threat   (claudeswarm2, T_CHAMP only) the champion saw a shorter enemy head
                         within cfg.merge_threat_hold rounds of `round` (F_THREAT)
    bits  0-11  spare    0

Gossip state (class Gossip, one per process):
  champ    (id, length, head, round, facing) of the best champion claim heard or made:
           the longest dragon of our team, ties to the lower id. A newer record of the
           same id replaces an older one; a record older than cfg.comms_champ_stale
           rounds is forgotten (its dragon may be dead), after which the next claim wins.
  dead     id -> round of champions seen dead (swarm.champion_gone): a claim of that id
           no newer than the death is refused, and the notice is gossiped on (one ray)
           for cfg.comms_champ_stale rounds; a newer claim (the dragon was alive after
           all) clears it.
  threat   (claudeswarm2) (id, round): the latest round a champion claim carried the threat
           flag (the champion saw a shorter enemy head then; Brain.decide sets it for
           ourselves); relayed on our champion claim while it is at most cfg.merge_threat_hold
           rounds old and names the champion of the claim (swarm.merge_start_for delays the
           merge while it is fresh).
  enemy_best (claudeswarm2) (length, round) of the longest enemy sighting, kept for
           cfg.comms_enemy_best_stale rounds (longest_enemy).
  enemies  id -> (length, head, round, facing) of enemy dragons at least
           cfg.comms_enemy_min_length long, seen by us or heard of; kept for
           cfg.comms_enemy_stale rounds, at most cfg.comms_enemy_keep of them (longest).
Edge cases: a word whose x, y are off the map, whose round is in the future or whose
length is below 2 is ignored; ids are compared as sent (a 14-bit wrap could only confuse
two dragons 16384 ids apart, which a 500-round game never makes).
"""

T_CHAMP, T_ENEMY, T_DEAD = 0, 1, 2
F_THREAT = 1 << 12
_ID_MASK = (1 << 14) - 1
_LEN_MAX = (1 << 12) - 1


def encode(kind: int, dragon_id: int, length: int, x: int, y: int, rnd: int, facing: int, flags: int = 0) -> int:
    """One u64 sonar word (see the module docstring). Fields are clamped or masked to
    their widths: id & 16383, length to 0..4095, x and y & 63, round & 511, facing & 3,
    flags & 8191 (the low 13 bits: F_THREAT)."""
    if length > _LEN_MAX:
        length = _LEN_MAX
    elif length < 0:
        length = 0
    return (((kind & 3) << 62) | ((dragon_id & _ID_MASK) << 48) | (length << 36) | ((x & 63) << 30)
            | ((y & 63) << 24) | ((rnd & 511) << 15) | ((facing & 3) << 13) | (flags & 8191))


def decode(word: int) -> tuple:
    """(kind, id, length, x, y, round, facing) of a u64 word; no range checks."""
    return ((word >> 62) & 3, (word >> 48) & _ID_MASK, (word >> 36) & _LEN_MAX, (word >> 30) & 63,
            (word >> 24) & 63, (word >> 15) & 511, (word >> 13) & 3)


class Gossip:
    """What this dragon knows about the team's champion and the enemy's big dragons.
    See the module docstring for the rules."""
    __slots__ = ("w", "h", "champ", "enemies", "dead", "champ_stale", "enemy_stale", "enemy_min", "enemy_keep",
                 "threat", "threat_hold", "champ_margin", "enemy_best", "enemy_best_stale")

    def __init__(self, w: int, h: int, cfg):
        self.w, self.h = w, h
        self.champ = None                 # (id, length, head, round, facing)
        self.enemies: dict[int, tuple] = {}
        self.dead: dict[int, int] = {}
        self.champ_stale = cfg.comms_champ_stale
        self.enemy_stale = cfg.comms_enemy_stale
        self.enemy_min = cfg.comms_enemy_min_length
        self.enemy_keep = cfg.comms_enemy_keep
        self.threat = None                # (id, round) of the latest threat flag
        self.threat_hold = cfg.merge_threat_hold
        self.champ_margin = max(0, cfg.comms_champ_margin)
        self.enemy_best = None            # (length, round) of the longest enemy sighting
        self.enemy_best_stale = cfg.comms_enemy_best_stale

    # ----------------------------------------------------------------- receiving

    def hear(self, words, now: int) -> int:
        """Merges every well-formed word in `words` (this turn's sonar inbox). Returns how
        many were used."""
        w, h = self.w, self.h
        used = 0
        for word in words:
            kind = (word >> 62) & 3
            x = (word >> 30) & 63
            y = (word >> 24) & 63
            rnd = (word >> 15) & 511
            length = (word >> 36) & _LEN_MAX
            if x >= w or y >= h or rnd > now or length < 2:
                continue
            did = (word >> 48) & _ID_MASK
            facing = (word >> 13) & 3
            if kind == T_CHAMP:
                self.offer_champ(did, length, y * w + x, rnd, facing, now)
                if word & F_THREAT:
                    self.note_threat(did, rnd)
            elif kind == T_ENEMY:
                self.see_enemy(did, length, y * w + x, rnd, facing, now)
            elif kind == T_DEAD:
                self.mark_dead(did, rnd)
            else:
                continue
            used += 1
        return used

    def offer_champ(self, did: int, length: int, head: int, rnd: int, facing: int, now: int) -> None:
        """Takes a champion claim if it beats ours: ours is missing or stale, or the claim
        is a newer record of the same dragon (same round: the longer), or a fresh claim of
        a different dragon that is longer (ties: the lower id). A stale claim is ignored.
        claudeswarm2 (cfg.comms_champ_margin = m > 0): a different dragon must be more than
        m longer than the claim we hold (no id tie-break), so two champions of about the
        same length do not swap roles back and forth as they eat; the shorter of two that
        hear of each other stays a feeder of the other (swarm.plan_turn)."""
        if now - rnd > self.champ_stale:
            return
        dead = self.dead
        if dead and did in dead:
            if rnd <= dead[did]:
                return
            del dead[did]
        c = self.champ
        if c is None or now - c[3] > self.champ_stale:
            self.champ = (did, length, head, rnd, facing)
            return
        if did == c[0]:
            if rnd > c[3] or (rnd == c[3] and length > c[1]):
                self.champ = (did, length, head, rnd, facing)
            return
        m = self.champ_margin
        if length > c[1] + m or (m == 0 and length == c[1] and did < c[0]):
            self.champ = (did, length, head, rnd, facing)

    def note_threat(self, did: int, rnd: int) -> None:
        """Records that champion `did` saw a shorter enemy head in round `rnd` (the threat
        flag): kept when it is newer than the one we have (any id; the query checks it
        names the current champion)."""
        t = self.threat
        if t is None or rnd > t[1] or (rnd == t[1] and did != t[0]):
            self.threat = (did, rnd)

    def champion_threatened(self, now: int) -> bool:
        """Whether the current champion (champion(now)) carries a threat flag at most
        threat_hold rounds old. No champion, or a flag for another id, is False."""
        t = self.threat
        if t is None or now - t[1] > self.threat_hold:
            return False
        c = self.champion(now)
        return c is not None and c[0] == t[0]

    def mark_dead(self, did: int, rnd: int) -> None:
        """Records that champion `did` was seen dead in round `rnd` and forgets its claim
        unless the claim is newer than that."""
        if self.dead.get(did, -1) >= rnd:
            return
        self.dead[did] = rnd
        c = self.champ
        if c is not None and c[0] == did and c[3] <= rnd:
            self.champ = None

    def see_enemy(self, did: int, length: int, head: int, rnd: int, facing: int, now: int) -> None:
        """Records an enemy dragon of at least cfg.comms_enemy_min_length (shorter ones are
        ignored). The newer report gives the position; while the older one is still fresh
        the length is the larger of the two (a length seen is a lower bound). The table is
        then pruned: stale entries go, and only the enemy_keep longest stay."""
        if length < self.enemy_min or now - rnd > self.enemy_stale:
            return
        best = self.enemy_best
        if best is None or length >= best[0] or now - best[1] > self.enemy_best_stale:
            self.enemy_best = (length, rnd)
        old = self.enemies.get(did)
        if old is not None:
            if rnd < old[2]:
                if length > old[0]:
                    self.enemies[did] = (length, old[1], old[2], old[3])
                return
            if now - old[2] <= self.enemy_stale and old[0] > length:
                length = old[0]
        self.enemies[did] = (length, head, rnd, facing)
        if len(self.enemies) > self.enemy_keep:
            self.prune(now)

    def prune(self, now: int) -> None:
        """Drops stale enemy entries, then all but the enemy_keep longest."""
        stale = self.enemy_stale
        live = [(v[0], k) for k, v in self.enemies.items() if now - v[2] <= stale]
        live.sort(reverse=True)
        keep = {k for _, k in live[:self.enemy_keep]}
        self.enemies = {k: v for k, v in self.enemies.items() if k in keep}

    # ------------------------------------------------------------------- queries

    def champion(self, now: int):
        """The champion record if fresh, else None."""
        c = self.champ
        if c is None or now - c[3] > self.champ_stale:
            return None
        return c

    def longest_enemy(self, now: int) -> int:
        """The longest enemy sighting (a visible-segment count: a lower bound) seen or
        heard within cfg.comms_enemy_best_stale rounds (claudeswarm2), 0 when none. Kept
        apart from the enemy table, which forgets a sighting after cfg.comms_enemy_stale."""
        b = self.enemy_best
        if b is None or now - b[1] > self.enemy_best_stale:
            return 0
        return b[0]

    def big_enemies(self, now: int) -> list[tuple]:
        """Fresh enemy records as (length, id, head, round, facing), longest first."""
        stale = self.enemy_stale
        out = [(v[0], k, v[1], v[2], v[3]) for k, v in self.enemies.items() if now - v[2] <= stale]
        out.sort(reverse=True)
        return out

    # ------------------------------------------------------------------- sending

    def outgoing(self, now: int, rotate: int) -> list:
        """The words to send this turn for N, E, S, W in that order (None: that direction
        stays silent): the champion claim on two rays and the two longest fresh enemy
        records on the other two (the champion again when there are fewer), a fresh death
        notice (T_DEAD, the latest) in place of the second champion claim (the claim carries
        F_THREAT while champion_threatened), rotated by
        `rotate` so every kind leaves in every direction over a few turns. Nothing known:
        an empty list."""
        c = self.champion(now)
        w = self.w
        cw = None
        if c is not None:
            head = c[2]
            cw = encode(T_CHAMP, c[0], c[1], head % w, head // w, c[3], c[4],
                        F_THREAT if self.champion_threatened(now) else 0)
        big = self.big_enemies(now) if self.enemies else ()
        ew = [encode(T_ENEMY, e[1], e[0], e[2] % w, e[2] // w, e[3], e[4]) for e in big[:2]]
        slots = [cw, ew[0] if ew else cw, cw, ew[1] if len(ew) > 1 else (ew[0] if ew else cw)]
        if self.dead:
            did, rnd = max(self.dead.items(), key=lambda kv: kv[1])
            if now - rnd <= self.champ_stale:
                slots[2] = encode(T_DEAD, did, 2, 0, 0, rnd, 0)
        if cw is None and not ew and not self.dead:
            return []
        r = rotate & 3
        slots = slots[r:] + slots[:r]
        return slots
