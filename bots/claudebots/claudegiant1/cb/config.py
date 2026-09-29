"""Every tunable number in one place.

Nothing outside this file hard-codes a strategy constant. Versions differ by
editing this file and the modules; the harness decides which one is better.

A plain class rather than a dataclass: in the judge's sandbox `import dataclasses`
costs ~11M points and applying `@dataclass` (it exec()s generated source) another
~12M, a quarter of the whole first-turn budget. Instances still carry their own copy
of every field, so `cfg.x = ...` on one Config never leaks into another.
"""


class Config:
    version: str = "claudegiant1"

    # --- output / debugging (every byte printed costs judge points) ---
    debug_log: bool = False        # LOG lines with decisions
    indicator: bool = False        # INDICATOR text on the dragon

    # --- budget (points in the judge, 1 point = 1 ns of perf_counter) ---
    # The judge kills a dragon at 100M points per turn, first turn included. Our
    # targets are < 35M on a steady turn and < 45M on the first. The clock runs from
    # just after the helper's round parse; the parse and the end_turn flush add ~5M
    # outside it. Python in the judge costs ~1.5k points per loop iteration, so a BFS
    # node costs ~20-30k points: these limits, not bfs_max_nodes, bound the search on
    # big maps. Locally the clock is wall time and they never trip.
    budget_search_ns: int = 16_000_000  # BFS stops expanding after this much
    budget_soft_ns: int = 24_000_000    # skip target scoring, take a safe local move
    budget_hard_ns: int = 30_000_000    # emit the fallback immediately
    # The first turn's clock starts at process start (imports and setup are charged to
    # it), with this much extra allowed on top of every threshold.
    budget_first_turn_credit_ns: int = 10_000_000

    # --- search sizes ---
    bfs_max_nodes: int = 900           # nodes expanded by the target BFS (the budget usually stops it first)
    bfs_min_nodes: int = 48            # nodes the BFS always expands, even over budget
    trap_fill_margin: int = 8          # reachable area must be >= length + margin
    trap_fill_ratio: float = 0.0       # ... + int(length * ratio)
    trap_fill_cap: int = 140           # never flood more nodes than this per candidate
    # Big dragons (movement.trap_limits; feat/c10-champion): at least big_length long (0 = off),
    # margin + int(length * big_trap_margin_ratio) and a flood cap of
    # max(trap_fill_cap, min(big_trap_cap_max, 2 * length)). Off: at 60 it lost 13-23 to
    # claudebot10 and 18-18 on top of the other champion rules (VERSION.md).
    big_length: int = 0
    big_trap_margin_ratio: float = 0.25
    big_trap_cap_max: int = 300
    trap_tail_slack: int = 1           # "tail reachable" needs this many spare steps (pearls we could still eat)
    occupancy_stale_turns: int = 3     # remembered (unseen) segments older than this are ignored
    flood_seen_only: bool = True       # survival flood counts never-seen tiles but does not expand them
    # --- crowd survival (lab/crowd/VERSION.md; all off = claudebot6's survival flood) ---
    # Calm heads: the survival flood blocks a risky tile (next to a foreign head) only when
    # that head has at most crowd_calm_max_free free steps (movement.pressing_risky), and
    # only on maps of at most crowd_calm_max_area tiles (0 = every map). The first step's
    # own RISKY status is unchanged. Wins crowded small maps, loses big ones.
    crowd_calm_heads: bool = True
    crowd_calm_max_free: int = 1
    crowd_calm_max_area: int = 400
    # Other dragons' segments vacate this many steps later in the survival flood (they
    # stand still on a turn they eat or split); our own body stays exact. 0 = off.
    crowd_body_slack: int = 1
    # A voluntary split's child whose head (our tail) is out of view needs this many safe,
    # survivable exits instead of split_child_exits (movement.split_child_viable). 0 = off.
    crowd_child_exits_unseen: int = 2
    # All-blocked fallback ranks an unlinked portal above a body and kelp (movement
    # .fallback_direction): its far side is unknown, not certain death.
    crowd_blind_portal_fallback: bool = True
    # Split instead of dying when every step is fatal (split.emergency_split). Off in
    # claudebot2 (it won 62 of 72 test games instead of 39 with a cap of 8); on from
    # claudebot3. See claudebot3/VERSION.md for the cap sweep.
    emergency_split: bool = True
    emergency_split_max_units: int = 64  # ... and only while the team has fewer dragons than this (8 until claudebot7; on the bench 32 beat 8 133-61 and 64 beat 32 130-64: always split rather than die),
    emergency_split_long_length: int = 10  # ... or we are at least this long (0: no exemption; claudebot5)
    emergency_split_long_max_units: int = 64  # ... while the team has fewer dragons than this (moot at a cap of 64)
    emergency_split_huge_length: int = 48  # ... or at least this long, whatever the team size (0: off; lab/maze)
    emergency_keep_front: bool = True  # a dragon that long keeps the bulk as the parent (split.emergency_split)
    # With no own segment next to the head to free, a keep_front dragon whose blocked
    # neighbour tile frees within this many turns splits off 2 segments (waits) instead
    # of its rear half (split.emergency_split `wait`; 0: off; lab/maze)
    emergency_wait_max: int = 8
    # feat/c10-champion: a dragon at least emergency_split_huge_length long always waits
    # (splits off 2) rather than halving when no own segment is next to its head
    emergency_wait_huge: bool = True
    # feat/c10-champion: an emergency split that would hand the bulk (2k > length) to a
    # child with no safe, survivable first step splits off 2 instead (split.emergency_choice)
    emergency_stuck_child: bool = True
    # Unit reserve for long dragons (lab/endgame/VERSION.md). A dragon shorter than
    # emergency_split_long_length may emergency-split only while the team has fewer than
    # unit_limit - emergency_reserve_units dragons, so the team never fills the unit limit
    # with short children and a long dragon boxed in still has a legal split. claudebot8
    # vs claudebot7: 210 of 211 all-blocked deaths of a near-longest dragon (>= 10 long,
    # within 3 of the team's longest) happened with the team at the 64-dragon limit.
    # 0 = off (claudebot8). feat/c10-champion: 12 (swept 8 / 12 / 16 with the exemption at 48).
    emergency_reserve_units: int = 12
    # feat/c10-champion: the reserve exempts only dragons at least this long (0: use
    # emergency_split_long_length, i.e. claudebot10's 10). Against botv3 the team sits at
    # 61-64 dragons and 450 self-hit deaths of dragons that had been 30+ long happened
    # at 64/64, where no split is legal. Voluntary splits obey the same reserve
    # (split_respect_reserve).
    emergency_reserve_min_length: int = 48
    # All-blocked fallback ranks a step into our own neck below kelp and every body, above
    # only a teammate's head (movement.neck_directions / fallback_direction). False =
    # claudebot9's order, where the neck tied with any body segment.
    fallback_avoid_neck: bool = True
    # On an all-trapped turn whose best pocket has fewer tiles than our length (and does not
    # reach our tail), split: the parent keeps count - trapped_split_margin front segments
    # (at least 2), the child takes the rest (split.trapped_split). Needs emergency_allowed
    # (unit limit, reserve) and a viable child. False = claudebot9 (walk in and die).
    trapped_split: bool = True
    trapped_split_margin: int = 4
    trapped_split_strict: bool = True  # ... and only if the pocket is too small even with every other dragon out of the way
    # feat/c10-sacrifice (split.emergency_choice / trapped_split): a doomed emergency split
    # keeps 2 at the front and hands the rest to the child when the child has a SAFE first
    # step; a trapped split accepts a child with a SAFE first step that can split again
    # (>= 4 long) or reaches trapped_loose_min_pearls pearls within trapped_loose_reach tiles.
    emergency_sacrifice_front: bool = True
    emergency_sacrifice_blind: bool = True   # ... also when our tail (the child's head) is out of sight
    emergency_doomed_free: int = 8           # ... doomed: no foreign neighbour frees within this many turns
    trapped_split_loose_child: bool = True
    trapped_loose_min_pearls: int = 2
    trapped_loose_reach: int = 12
    # Corridor harvest (cb/harvest.py): a pearl target (or a pocket step) whose path ends in
    # a dead-end pocket of at most harvest_max_depth tiles is taken when the pocket's pearls
    # - 2 >= harvest_min_net, an emergency split will be legal at the end, our tail there
    # (the child's head) has room for the child + harvest_child_margin outside the pocket, no
    # enemy head is within harvest_enemy_radius of the mouth, and fewer than
    # harvest_max_per_farm of our other dragons (no enemy) are in or next to the pocket.
    corridor_harvest: bool = False     # off: vs sacrifice alone 4-12 on dilemma/autarky/stronghold/trauma (VERSION.md)
    harvest_min_net: int = 2
    harvest_child_margin: int = 4
    harvest_max_depth: int = 10
    harvest_enemy_radius: int = 4
    harvest_max_per_farm: int = 1

    # --- voluntary splits (split.choose_split; values from the sweeps in claudebot3/VERSION.md) ---
    split_voluntary: bool = True
    split_min_length: int = 4          # a dragon at least this long may split ...
    split_max_length: int = 24         # ... and no longer than this (a longer one keeps growing for the tiebreak)
    split_child_length: int = 2        # segments the child takes ...
    split_child_ratio: float = 0.0     # ... or int(length * ratio) if larger (capped at length // 2)
    split_max_units: int = 16          # only while the team has fewer dragons than this
    split_respect_reserve: bool = True  # ... and never inside the emergency unit reserve (split.reserve_blocks)
    split_stop_round: int = 400        # no voluntary split from this round on (length tiebreak)
    split_cooldown: int = 5            # rounds between two splits of one dragon (a new child waits too)
    split_child_margin: int = 4        # the child's first step needs room for k + this
    split_child_exits: int = 1         # safe, survivable first steps the child must have
    target_checks: int = 3             # best targets whose path end is trap-checked (movement.after_path); 0 = off

    # --- target values ---
    value_visible_pearl: float = 1.0
    value_remembered_pearl: float = 0.6
    value_predicted_spawn: float = 0.55
    value_explore: float = 0.25
    explore_stale_rounds: int = 12     # tiles unseen for this long count as explore targets
    contested_penalty: float = 0.5     # multiplier when an enemy head is at least as close

    # --- risk ---
    head_on_penalty: float = 0.35      # multiplier for a step an enemy head could also take
    # A step through a portal whose far side is outside the window (movement.blind_step)
    # is dropped whenever any other step is open, even one into a pocket (strategy.decide).
    # claudebot6 on the portal maps of arena/genmaps: 39-58% of such steps died at once,
    # against 0.3% of other target steps and 1-2% of "all-trapped" steps (lab/robust/VERSION.md).
    avoid_blind_portals: bool = True
    # Portal exploration (strategy.decide, VERSION.md): an "exploring" dragon (for
    # blind_portal_idle_rounds rounds it has neither grown nor taken a visible pearl as
    # its target, or it sees at least blind_portal_crowd teammate heads) keeps its blind
    # portal steps, walks to tiles next to an unlinked portal (targets.KIND_PORTAL, worth
    # value_portal_explore) and steps through such a portal when that beats the target it
    # would take. Stronghold and trauma: the home rooms reach the rest of the map only
    # through portals whose far end is never in view from inside, so without this no
    # dragon of ours ever leaves its room.
    blind_portal_explore: bool = True
    blind_portal_idle_rounds: int = 20
    blind_portal_crowd: int = 6
    value_portal_explore: float = 0.5
    # A dragon at least giant_risky_length long (0 = off) whose only survivable steps are
    # RISKY next to an enemy head (or blind portals) takes a SAFE pocket step instead, if
    # one reaches at least giant_pocket_min_count tiles (strategy.decide, "giant-pocket").
    giant_risky_length: int = 48
    giant_pocket_min_count: int = 12
    straight_bonus: float = 0.02       # tiny preference to keep facing (fewer wiggles)

    # --- offence (cb/hunt.py; sweeps in VERSION.md) ---
    trade_enabled: bool = True         # step onto an adjacent enemy head (both die) when it pays
    trade_max_length: int = 4          # ... only while we are at most this long
    trade_min_gain: int = 1            # ... and the enemy has at least our length + this many segments in view
    trade_min_enemy: int = 4           # ... and at least this many
    trade_min_units: int = 3           # ... and only while our team has at least this many dragons
    trade_max_enemy_heads: int = 2     # ... and at most this many enemy heads are in view (0: no limit; lab/tight)
    # Sprint trades (hunt.sprint_trade): a head-on with an enemy head up to
    # sprint_max_steps steps away, reached by one sprinting MOVE. On, it replaces the
    # adjacent-only trade above (whose gates then no longer apply; trade_enabled still does).
    sprint_attack: bool = True
    sprint_attack_max_length: int = 16  # ... only while we are at most this long
    sprint_min_enemy: int = 5          # ... the enemy has at least this many segments in view
    sprint_min_gain: int = 2           # ... and at least our length + this many
    sprint_min_units: int = 3          # ... our team has at least this many dragons
    sprint_max_enemy_heads: int = 3    # ... at most this many enemy heads in view (0: no limit)
    sprint_max_steps: int = 8          # longest sprint searched (payment caps it further)
    sprint_max_nodes: int = 300        # simulated steps per turn, over every target

    # --- sprint defence (cb/threat.py) ---
    threat_defence: bool = True        # a SAFE first step a shorter enemy could sprint onto is RISKY
    threat_min_length: int = 20        # ... only for a dragon at least this long (a valuable one)
    threat_min_gain: int = 1           # an enemy counts if its known length <= ours - this
    threat_max_steps: int = 8          # the longest sprint assumed
    threat_pearl_slack: int = 1        # extra steps an enemy may pay for with pearls on the way
    threat_pearl_seen: bool = False    # ... only when its sprint BFS passes a remembered pearl
    threat_hidden_extra: int = 2       # extra length assumed for an enemy not wholly in view
    threat_max_nodes: int = 200        # tiles the threat BFS expands per turn, all enemies together
    # Decoy split (keep 2) when every survivable step is threatened (feat/c12-defence: the RISKY
    # marking alone rarely changes a step, the killers stand 1-2 tiles away; the split cut our
    # 20+ dragons' head-on deaths in the mirror from 503 to 365 over 112 games, VERSION.md)
    threat_split: bool = True
    threat_split_min_length: int = 20  # ... only for a dragon at least this long
    threat_split_child_clear: int = 5  # ... and the child's head (our tail) this far from every enemy head

    # --- sonar gossip (cb/comms.py, ported from claudeswarm1) ---
    # Every turn each dragon merges what it hears, claims the champion's place when it is
    # longer than the best claim it knows, records the enemy dragons of at least
    # comms_enemy_min_length in view, and sends the champion claim and the two longest
    # enemy records on its four rays. Claims older than comms_champ_stale rounds and
    # enemy records older than comms_enemy_stale are forgotten. Config() leaves it off
    # (the plain claudebot12 bot the older tests pin); main.py's apply_merge_profile turns
    # it on.
    comms_enabled: bool = False
    comms_champ_stale: int = 20
    comms_enemy_stale: int = 12
    comms_enemy_min_length: int = 6
    comms_enemy_keep: int = 6
    # also offer the champion's place to teammates whose whole body is in view (exact length)
    comms_view_claims: bool = True

    # --- the late-game merge (cb/merge.py, ported from claudeswarm1) ---
    # main.py's apply_merge_profile turns comms and the merge on when merge_profile is set
    # (Config() itself stays the plain bot). From merge_start every dragon but the
    # gossip's champion feeds it: walks to merge_front tiles in front of its head and,
    # with the champion's head in view within merge_feed_radius, dies there (ceil(L/2)
    # pearls). A feeder farther away leaves when round + distance * merge_travel_factor
    # >= merge_start (not before merge_travel_earliest). No feeding unless round +
    # distance + merge_eat_slack <= merge_last_round and the team has more than
    # merge_keep_units dragons.
    merge_profile: bool = True
    merge_enabled: bool = False
    # merge_start swept 380 / 400 / 420 (VERSION.md): 380 won 76 of 112 games against
    # c13base, botv3, gptbot and claudeswarm1, 400 67 and 72, 420 69 (noise is ~+-5)
    merge_start: int = 380
    merge_travel_earliest: int = 310
    merge_travel_factor: float = 1.5
    merge_front: int = 2
    merge_feed_radius: int = 4
    merge_eat_slack: int = 2
    merge_last_round: int = 499
    merge_keep_units: int = 4
    # A feeder in range waits while it sees at least merge_feed_pile pearls within
    # merge_pile_radius of the champion's head (0: never waits), and feeders never target
    # pearls within merge_reserve_radius of it (-1: they may).
    merge_feed_pile: int = 4
    merge_pile_radius: int = 4
    merge_reserve_radius: int = 5
    merge_block_radius: int = 2        # a feeder this close to the champion's head feeds anyway (0: off)
    merge_max_champion: int = 0        # no merge once the champion is this long (0: off)
    # From this round the gossip's champion plays as the champion: no trades, no voluntary
    # split, no blind-portal exploring (feeders still wait for the merge).
    merge_champion_round: int = 380
    # The champion runs the sprint defence (cb/threat.py: RISKY marking, no split while in
    # reach, decoy split from threat_split_min_length) from this length instead of
    # threat_min_length (the lone champion is the one dragon that decides the tiebreak).
    merge_champion_threat_length: int = 4
    # A visible pearl at most this many steps away is eaten before walking to the goal.
    goal_pearl_detour: int = 2

    # --- small-map profile (apply_map_profile, called once by main.py; VERSION.md) ---
    # On a map of at most small_map_area tiles the side with more dragons wins by
    # elimination, so the fields named in _SMALL_KEYS take their small_ value (looser
    # trap and child checks, sprint trades against any dragon longer than us), and an
    # opening rush splits every small_split_cooldown rounds while round <=
    # small_rush_rounds and the team has fewer than ceil(area / small_cells_per_dragon)
    # dragons (split_cooldown_now).
    small_map_profile: bool = True
    small_map_area: int = 256          # 16x16: arena, Colosseum, default_small among the official maps
    small_trap_fill_margin: int = 3
    small_split_child_margin: int = 2
    small_sprint_min_enemy: int = 3
    small_sprint_min_gain: int = 1
    small_sprint_min_units: int = 2
    small_sprint_max_enemy_heads: int = 0
    small_split_cooldown: int = 1
    small_rush_rounds: int = 50
    small_cells_per_dragon: int = 12
    # The champion rules (feat/c10-champion) were tuned vs botv3 on big maps and lost the
    # small ones (g02_tiny_maze 2-6, g04_thin_tall 1-7 on the bench): small maps keep the
    # pre-champion unit reserve (8, exemption at emergency_split_long_length), voluntary
    # splits ignore it, and no stuck-child rule.
    small_emergency_reserve_units: int = 8
    small_emergency_reserve_min_length: int = 0
    small_split_respect_reserve: bool = False
    small_emergency_stuck_child: bool = False
    small_blind_portal_explore: bool = False   # portal exploration is for the big maps
    small_map_active: bool = False     # set by apply_map_profile, not a tuning knob

    _SMALL_KEYS = ("trap_fill_margin", "split_child_margin", "sprint_min_enemy", "sprint_min_gain",
                   "sprint_min_units", "sprint_max_enemy_heads", "emergency_reserve_units",
                   "emergency_reserve_min_length", "split_respect_reserve", "emergency_stuck_child",
                   "blind_portal_explore")

    # --- giant profile (apply_giant_profile, called once by main.py; claudegiant1) ---
    # botv3's style on big maps: few dragons, one kept whole and very long. On a map of
    # more than small_map_area tiles (the small-map profile is left alone: there the side
    # with more dragons wins by elimination) every field in _GIANT_KEYS takes its giant_
    # value and giant_active is set. Config() itself stays claudebot13 (giant_active off).
    giant_profile: bool = True
    giant_active: bool = False         # set by apply_giant_profile, not a tuning knob
    # no voluntary splits (the team keeps the dragons it starts with, plus forced splits)
    giant_split_voluntary: bool = False
    # the gossip's champion (the longest claim) plays as the champion from this round:
    # no trades, no voluntary split, sprint defence at any length (cb/merge.py roles)
    giant_merge_champion_round: int = 0
    # every dragon at least this long marks shorter enemies' sprint reach (cb/threat.py)
    giant_threat_min_length: int = 8
    # ... and splits off all but 2 as a decoy when every survivable step is in that reach
    giant_threat_split_min_length: int = 8
    # short pieces are expendable: their sprint trades need less (hunt.sprint_trade)
    giant_sprint_min_units: int = 2
    giant_sprint_max_enemy_heads: int = 0
    giant_sprint_min_gain: int = 1
    giant_sprint_min_enemy: int = 4
    # Scouts: a dragon that played round 0 may still make this many voluntary splits
    # before round giant_scout_rounds (child split_child_length long; 0 = none).
    giant_scouts: int = 0
    giant_scout_rounds: int = 40
    # No dragon at least this long explores through blind portals (0: no limit); shorter
    # ones, the champion included, explore as claudebot13's ROLE_NORMAL dragons do.
    giant_portal_max_length: int = 24

    _GIANT_KEYS = ("split_voluntary", "merge_champion_round", "threat_min_length", "threat_split_min_length",
                   "sprint_min_units", "sprint_max_enemy_heads", "sprint_min_gain", "sprint_min_enemy")

    _FIELDS =tuple(k for k, v in list(locals().items())
                    if not k.startswith("_") and not callable(v))

    def __init__(self, **overrides):
        cls = type(self)
        for name in cls._FIELDS:
            setattr(self, name, getattr(cls, name))
        for name, value in overrides.items():
            if name not in cls._FIELDS:
                raise TypeError(f"Config() got an unexpected keyword argument {name!r}")
            setattr(self, name, value)

    def __repr__(self) -> str:
        return "Config(" + ", ".join(f"{k}={getattr(self, k)!r}" for k in self._FIELDS) + ")"

    def __eq__(self, other) -> bool:
        if not isinstance(other, Config):
            return NotImplemented
        return all(getattr(self, k) == getattr(other, k) for k in self._FIELDS)


def apply_map_profile(cfg: Config, w: int, h: int) -> bool:
    """Switches cfg to the small-map profile when cfg.small_map_profile is on and the map
    has at most cfg.small_map_area tiles: every field in Config._SMALL_KEYS takes the
    value of its small_ twin and cfg.small_map_active is set. Returns whether it did;
    on a bigger map (or with the profile off) cfg is left untouched."""
    if not cfg.small_map_profile or w * h > cfg.small_map_area:
        return False
    for key in Config._SMALL_KEYS:
        setattr(cfg, key, getattr(cfg, "small_" + key))
    cfg.small_map_active = True
    return True


def split_cooldown_now(cfg: Config, snap) -> int:
    """Rounds between two voluntary splits of one dragon this turn: cfg.small_split_cooldown
    during the small-map opening rush (profile active, snap.round <= cfg.small_rush_rounds
    and fewer than ceil(area / cfg.small_cells_per_dragon) dragons), else cfg.split_cooldown."""
    if (cfg.small_map_active and snap.round <= cfg.small_rush_rounds
            and snap.unit_count * cfg.small_cells_per_dragon < snap.w * snap.h):
        return cfg.small_split_cooldown
    return cfg.split_cooldown


def apply_merge_profile(cfg: Config) -> bool:
    """Turns on the sonar gossip and the late-game merge (cfg.comms_enabled and
    cfg.merge_enabled) when cfg.merge_profile is set; returns whether it did. With the
    profile off cfg is left untouched (the plain bot, claudebot12's behaviour). Called
    once by main.py after apply_map_profile; it applies on every map size."""
    if not cfg.merge_profile:
        return False
    cfg.comms_enabled = True
    cfg.merge_enabled = True
    return True


def apply_giant_profile(cfg: Config) -> bool:
    """Turns cfg into the giant (claudegiant1) when cfg.giant_profile is on and the map is
    not small (cfg.small_map_active unset, so call it after apply_map_profile): every
    field in Config._GIANT_KEYS takes the value of its giant_ twin and cfg.giant_active
    is set. Returns whether it did; on a small map, or with the profile off, cfg is left
    untouched (small maps keep claudebot13's small-map profile: elimination decides
    there, and the side with more dragons wins it).

    Edge cases: calling it twice is harmless (the twins are constants); it never touches
    the merge switches (apply_merge_profile does) or the small-map keys."""
    if not cfg.giant_profile or cfg.small_map_active:
        return False
    for key in Config._GIANT_KEYS:
        setattr(cfg, key, getattr(cfg, "giant_" + key))
    cfg.giant_active = True
    return True
