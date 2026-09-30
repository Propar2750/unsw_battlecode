"""Every tunable number in one place.

claudeswarm4 (the ladder meta's economy on claudeswarm3; VERSION.md), all through swarm_
twins: splits to the unit limit all game (swarm_rush_rounds, swarm_cells_per_dragon 0,
split_stop_round, scarce_units, no unit reserve), pearls as room for short dragons and
survival margin 1 (pearl_room_max_length, trap_fill_margin), head safety (safety_*), idle
portals at any team size (blind_portal_min_units), the protected grower from round 150
(merge_champion_round, champion_avoid_all). Measured and left OFF in the profile, code kept:
the dead-end rule (deadend_*), the split-parent check (split_parent_check), the late caution
(late_caution_*), the merge cascade (cascade_*).

claudeswarm2 (claudeswarm1 improved; VERSION.md): the sprint defence (threat_*,
champion_threat, champion_split_min_length, from claudebot12), the bodyguards (guard_*),
the adaptive merge (merge_adaptive and the merge_* fields after it), the feeding rules
(merge_reserve_steps, merge_feed_front, merge_feed_colour, merge_space), anti-coil
(champion_big_length, merge_carpet_pile), champion unification (comms_champ_margin) and
the food-poor rule (scarce_*). The swarm profile turns most of them on through their
swarm_ twins; the sprint defence is on in Config() itself (as in claudebot12), and the
food-poor rule acts only while the swarm profile is active.

claudeswarm1 (a swarm bot built on claudebot10): the fields under "swarm" below, plus
apply_swarm_profile (the opening split rush on every map, the unit cap) and the swarm's
defaults for exploration and sprint trades, which differ from claudebot10's where marked
"swarm:". See VERSION.md for the design.

Nothing outside this file hard-codes a strategy constant. Versions differ by
editing this file and the modules; the harness decides which one is better.

A plain class rather than a dataclass: in the judge's sandbox `import dataclasses`
costs ~11M points and applying `@dataclass` (it exec()s generated source) another
~12M, a quarter of the whole first-turn budget. Instances still carry their own copy
of every field, so `cfg.x = ...` on one Config never leaks into another.
"""


class Config:
    version: str = "claudeswarm5"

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
    # claudeswarm4: a dragon at most this long, while the team is below the unit limit,
    # counts pearl tiles as room in the survival flood (Occupancy.pearl_room; 0 = off). The
    # flood's "a pearl is no room" rule kept 2-4-long swarm dragons out of Schooltime's kelp
    # classrooms (5-60 pearls eaten by round 100, botv4 230-350); a dragon that splits at 4
    # sheds what it eats as children, so it does not coil in there.
    pearl_room_max_length: int = 0
    # claudeswarm4: a dragon at most this long (too short to split out) never steps into a
    # static dead end, a closed cycle-free region of fewer than deadend_cap tiles behind the
    # step (movement.dead_end; 0 = off). claudeswarm2 lost 179 2-3-long dragons in such pockets.
    deadend_max_length: int = 0
    deadend_cap: int = 24
    # claudeswarm4: a voluntary split also needs a way out for the front we keep
    # (movement.split_parent_viable: a first step next turn that survives the trap check at
    # the parent's length and, when that is <= deadend_max_length, no dead end)
    split_parent_check: bool = False
    # claudeswarm4: from late_caution_round (0 = off) a dragon at least late_caution_length long
    # uses a survival margin of at least late_trap_margin, counts no pearls as room and does
    # not farm (no late pocket dives: each one costs a keep-2 split of a would-be champion)
    late_caution_round: int = 0
    late_caution_length: int = 8
    late_trap_margin: int = 4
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

    # --- voluntary splits (split.choose_split; values from the sweeps in claudebot3/VERSION.md) ---
    split_voluntary: bool = True
    split_min_length: int = 4          # a dragon at least this long may split ...
    split_max_length: int = 24         # ... and no longer than this (a longer one keeps growing for the tiebreak)
    split_child_length: int = 2        # segments the child takes ...
    split_child_ratio: float = 0.0     # ... or int(length * ratio) if larger (capped at length // 2)
    split_max_units: int = 16          # only while the team has fewer dragons than this (apply_swarm_profile raises it)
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
    # claudeswarm1: while our team has fewer than sprint_small_team dragons (0: off), a
    # trade needs sprint_small_team_gain instead of sprint_min_gain
    sprint_small_team: int = 0
    sprint_small_team_gain: int = 4
    sprint_max_steps: int = 8          # longest sprint searched (payment caps it further)
    sprint_max_nodes: int = 300        # simulated steps per turn, over every target

    # --- sprint defence (cb/threat.py, copied from claudebot12 f112e7d with its values) ---
    threat_defence: bool = True        # a SAFE first step a shorter enemy could sprint onto is RISKY
    threat_min_length: int = 20        # ... only for a dragon at least this long (a valuable one)
    threat_min_gain: int = 1           # an enemy counts if its known length <= ours - this
    threat_max_steps: int = 8          # the longest sprint assumed
    threat_pearl_slack: int = 1        # extra steps an enemy may pay for with pearls on the way
    threat_pearl_seen: bool = False    # ... only when its sprint BFS passes a remembered pearl
    threat_hidden_extra: int = 2       # extra length assumed for an enemy not wholly in view
    threat_max_nodes: int = 200        # tiles the threat BFS expands per turn, all enemies together
    # Decoy split (keep 2) when every survivable step is threatened (claudebot12: the RISKY
    # marking alone rarely changes a step, the killers stand 1-2 tiles away)
    threat_split: bool = True
    threat_split_min_length: int = 20  # ... only for a dragon at least this long
    threat_split_child_clear: int = 5  # ... and the child's head (our tail) this far from every enemy head
    # claudeswarm2: the merge's champion (swarm.ROLE_CHAMPION) defends at any length
    # (champion_threat) and decoy-splits from champion_split_min_length
    champion_threat: bool = True
    champion_split_min_length: int = 6
    # claudeswarm4 head safety (docs/ladder-analysis-2026-09-29.md; strategy.py, threat.near_threats,
    # hunt.even_trade), every dragon: a SAFE first step within cfg.safety_reach steps (a step
    # or a 2-step sprint) of an enemy head not longer than us is RISKY, and no voluntary split
    # while our head is in such reach (safety_enabled); an adjacent enemy head at least as long
    # as we are is traded first (safety_trade_first, with safety_trade_min_units dragons); with
    # safety_crowd_heads or more enemy heads in view and no more of ours (us included), the
    # first step keeps as far from them as it can (safety_crowd). Off in Config(); on through
    # the swarm profile.
    safety_enabled: bool = False
    safety_reach: int = 2
    safety_max_nodes: int = 120
    safety_trade_first: bool = False
    safety_trade_min_units: int = 2
    safety_crowd: bool = False
    safety_crowd_heads: int = 2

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
    small_map_active: bool = False     # set by apply_map_profile, not a tuning knob

    # --- swarm (claudeswarm1; VERSION.md) ---
    # Config() itself is claudebot10's bot (the old tests pin it); main.py applies
    # apply_swarm_profile, which switches every field named in _SWARM_KEYS to the value
    # of its swarm_ twin (below; on a small map the small-map profile's own values win
    # for the keys both profiles set) and turns on the opening rush on every map
    # (split_cooldown_now): voluntary splits every swarm_split_cooldown rounds (fresh
    # children too) while round <= swarm_rush_rounds and the team has fewer than the
    # swarm cap, ceil(area / swarm_cells_per_dragon) capped at the unit limit;
    # split_max_units becomes that cap.
    swarm_profile: bool = True
    swarm_small_maps: bool = True      # False: a small map (small_map_active) stays claudebot10's bot
    swarm_split_cooldown: int = 1
    # claudeswarm4 economy (the ladder meta, docs/ladder-analysis-2026-09-29.md): every dragon of
    # 4+ splits all game while the team is below the unit limit (claudeswarm3: 300 rounds and
    # ceil(area / 12) dragons; its food-poor rule and 12-unit reserve left 3 splits all game on
    # Schooltime, where the ladder teams reach 64 dragons by round ~100)
    swarm_rush_rounds: int = 500
    swarm_cells_per_dragon: int = 0
    swarm_active: bool = False         # set by apply_swarm_profile, not a tuning knob
    swarm_unit_cap: int = 0            # set by apply_swarm_profile, not a tuning knob
    # Exploration spread (targets.score_targets, swarm.spread_tables): a pearl a teammate
    # head in view is strictly closer to (within spread_team_radius) is worth x
    # spread_team_contested; an explore target within spread_team_radius of a teammate
    # head x spread_team_repel; an explore target on our preferred side (swarm.sector_dir:
    # by id, rotating every spread_sector_period rounds) x (1 + spread_sector_bonus).
    spread_enabled: bool = False
    spread_team_radius: int = 3
    spread_team_contested: float = 0.5
    spread_team_repel: float = 0.5
    spread_sector_bonus: float = 0.5
    spread_sector_period: int = 60
    spread_max_heads: int = 6          # teammate heads used (the nearest in window order)
    # Idle blind portals (strategy.decide): after blind_portal_idle_turns turns in a row
    # without a pearl target, a short dragon (<= blind_portal_max_length) of a big team
    # (>= blind_portal_min_units) with no enemy head in view may step through a portal
    # whose far side is unseen (claudebot10 never does while another step is open). 0 = off.
    blind_portal_idle_turns: int = 0
    blind_portal_max_length: int = 8
    # claudeswarm4: 1 (was 4). On the ladder's Portals map we start with 3 dragons of length 3, which
    # cannot split, so the team never reached 4 and circled a 2x2 block for 500 rounds (0 pearls)
    blind_portal_min_units: int = 1
    # claudeswarm3: a dragon that may take a blind portal (as above, idleness aside) also
    # scores the tiles next to a portal whose other end it never saw as explore targets
    # worth this much (targets.score_targets `frontier`; 0 = off), and steps through at once
    # once it stands there with nothing better to do
    portal_explore_value: float = 0.0
    # Sonar gossip (cb/comms.py): every turn each dragon merges what it hears, claims the
    # champion's place when it is longer than the best claim it knows, records the enemy
    # dragons of at least comms_enemy_min_length in view, and sends the champion claim and
    # the two longest enemy records on its four rays. Claims older than comms_champ_stale
    # rounds and enemy records older than comms_enemy_stale are forgotten.
    comms_enabled: bool = False
    comms_champ_stale: int = 20
    comms_enemy_stale: int = 12
    comms_enemy_min_length: int = 6
    comms_enemy_keep: int = 6
    # claudeswarm2 food-poor maps (swarm.scarce): a team that has had at most scarce_units
    # dragons for scarce_window rounds (0: off; not on small maps), on a map where at most
    # scarce_spawn_fraction of the tiles seen (at least scarce_min_seen) can spawn pearls,
    # makes no voluntary split of a dragon shorter than scarce_split_min_length (fewer,
    # longer dragons). Final runs vs botv3 (14 maps x 2 x 2): 46-10 with the units test
    # alone, 38-18 without the rule; but the units test alone feeds itself (no splits keep
    # the team small) and lost default 1-3 to gptbot (every tile spawns there, slowly), hence
    # the spawn test (VERSION.md).
    scarce_units: int = 12
    scarce_spawn_fraction: float = 0.3
    scarce_min_seen: int = 100
    scarce_window: int = 50
    scarce_split_min_length: int = 10
    # claudeswarm2: a different dragon takes the champion's place only when it is more than
    # this much longer than the claim held (0: longer, ties to the lower id; comms.offer_champ)
    comms_champ_margin: int = 0
    # also offer the champion's place to teammates whose whole body is in view (exact length)
    comms_view_claims: bool = True
    # Hunting (swarm.hunt_goal): a dragon short enough to sprint-trade, in a team of at
    # least hunt_min_units, walks towards the longest fresh (<= hunt_max_age rounds) enemy
    # sighting at least max(hunt_min_enemy, our length + sprint_min_gain) long within
    # hunt_radius (wrapped Manhattan). A visible pearl at most goal_pearl_detour steps
    # away is eaten first (any goal: hunting or, later, the merge).
    hunt_enabled: bool = False
    hunt_min_enemy: int = 10
    hunt_radius: int = 16
    hunt_max_age: int = 6
    hunt_min_units: int = 6
    goal_pearl_detour: int = 2
    # The merge (cb/swarm.py plan_turn; the round-500 tiebreak is the longest living
    # dragon): from merge_start every dragon but the gossip's champion feeds it: walks to
    # merge_front tiles in front of its head and, with the champion's head in view within
    # merge_feed_radius, dies there (ceil(L/2) pearls). A feeder farther away leaves when
    # round + distance * merge_travel_factor >= merge_start (not before
    # merge_travel_earliest). No feeding unless round + distance + merge_eat_slack <=
    # merge_last_round and the team has more than merge_keep_units dragons. A short
    # feeder hunts enemies at least merge_hunt_ratio x the champion's length instead.
    merge_enabled: bool = False
    merge_start: int = 400
    merge_travel_earliest: int = 330
    merge_travel_factor: float = 1.5
    merge_front: int = 2
    merge_feed_radius: int = 4
    merge_eat_slack: int = 2
    merge_last_round: int = 499
    merge_keep_units: int = 4
    merge_hunt_ratio: float = 0.75
    # A feeder in range waits while it sees at least merge_feed_pile pearls within
    # merge_pile_radius of the champion's head (0: never waits), and feeders never target
    # pearls within merge_reserve_radius of it (-1: they may).
    merge_feed_pile: int = 4
    merge_pile_radius: int = 4
    merge_reserve_radius: int = 5
    merge_block_radius: int = 2        # a feeder this close to the champion's head feeds anyway (0: off)
    # claudeswarm2 feeding (swarm.plan_turn, strategy): a feeder never steps onto a pearl
    # within merge_reserve_radius of the champion's head while another first step is open
    # (merge_reserve_steps); it does not die behind the champion's head (merge_feed_front,
    # swarm.behind); and it waits a step while the pearls near the champion are mostly of
    # its head's colour (merge_feed_colour, swarm.colour_ok: its own pearls would all be
    # of that colour, and the champion alternates colours step by step).
    # Anti-coil: the champion's trap check treats it as a big dragon from
    # champion_big_length (movement.trap_limits: margin + length * big_trap_margin_ratio,
    # a flood cap of up to 2 x length; 0: off), and a feeder within merge_block_radius does
    # not feed into a pile of merge_carpet_pile or more pearls (0: off).
    champion_big_length: int = 0
    merge_carpet_pile: int = 0
    # a feeder not dying this turn takes no first step within merge_space (Manhattan) of
    # the champion's head in view while another is open (0: off)
    merge_space: int = 0
    merge_reserve_steps: bool = False
    merge_feed_front: bool = False
    merge_feed_colour: bool = False
    merge_max_champion: int = 0        # no merge once the champion is this long (0: off)
    # From this round the gossip's champion plays as the champion (no trades, no voluntary
    # split: it grows while the others keep splitting); feeders still wait for the merge.
    merge_champion_round: int = 400
    # The champion's first step avoids tiles within sprint reach of a visible enemy head
    # (swarm.sprint_threats: visible length - 1, at least champion_guard_unknown for a
    # dragon not wholly in view, at most champion_guard_cap; 0 = off) when it can.
    champion_guard_cap: int = 8
    champion_guard_unknown: int = 5
    # claudeswarm2 bodyguards (swarm.guard_targets, hunt.guard_trade): once the champion
    # plays as the champion (merge_champion_round), any other dragon of ours with the
    # champion's head in its window sprint-trades an enemy head that threatens it: a shorter
    # enemy (known length < the champion's) whose head is within its sprint reach
    # (threat_max_steps, known length - 1 + threat_pearl_slack, + threat_hidden_extra when
    # not wholly in view) + guard_margin (wrapped Manhattan) of the champion's head.
    guard_enabled: bool = False
    guard_margin: int = 1
    # claudeswarm2 adaptive merge start (swarm.merge_start_for, leave_round): with
    # merge_adaptive the merge starts at merge_last_round - merge_eat_slack -
    # (unit_count * length / 2 / merge_eat_rate + merge_travel_rounds), clamped to
    # [merge_start_earliest, merge_start], or at merge_start while the champion's claim
    # carries a threat flag at most merge_threat_hold rounds old; the champion plays as
    # the champion from then, and each feeder leaves at start + its id's share of
    # merge_spread x (merge_start - start).
    merge_adaptive: bool = False
    merge_start_earliest: int = 250
    merge_eat_rate: float = 0.5
    merge_travel_rounds: int = 20
    merge_threat_hold: int = 15
    merge_spread: float = 1.0
    # ... but a champion at least merge_lead_min long and merge_lead_ratio x the longest enemy
    # sighting of the last comms_enemy_best_stale rounds merges at merge_start (0: off)
    merge_lead_ratio: float = 1.5
    merge_lead_min: int = 20
    comms_enemy_best_stale: int = 150
    # claudeswarm3 every-round tile farming (cb/farm.py; hot tiles: world.note_countdowns).
    # A dragon at least farm_min_length long, not a feeder, with at least farm_unit_slack
    # free unit slots, may step into a dead end (closed within farm_max_pocket tiles, no
    # other dragon's part seen in it within farm_recent rounds) holding at least
    # farm_min_hot hot tiles or farm_min_food pearls (a pearl target there may be walked
    # to despite the after-path check), keeps farming for farm_memory rounds after each step,
    # and splits off all but 2 segments at the end. With nothing better to eat it walks to
    # the nearest hot tile within farm_approach_dist BFS steps. Claims (comms T_HOT): a
    # teammate inside a corridor keeps others out of hot tiles within farm_cluster_radius
    # for farm_busy_rounds, one walking to it for farm_claim_rounds if it is longer.
    farm_enabled: bool = False
    farm_min_length: int = 2
    farm_small_maps: bool = False      # farm on small maps too (config.apply_map_profile)
    farm_unit_slack: int = 2
    farm_max_pocket: int = 20
    farm_min_hot: int = 2
    farm_min_food: int = 4             # ... or this many hot tiles and pearls together
    farm_recent: int = 3
    farm_memory: int = 8
    farm_approach_dist: int = 30
    farm_cluster_radius: int = 8
    farm_busy_rounds: int = 15
    farm_claim_rounds: int = 10
    # On a lean map (farm.lean_map: at most farm_lean_fraction of the tiles seen spawn) no
    # voluntary split once the team has farm_lean_units dragons (0 = off); a process that
    # is at least 5 long makes none in its first farm_fresh_rounds rounds (0 = off)
    farm_lean_units: int = 0
    farm_lean_fraction: float = 0.22
    farm_fresh_rounds: int = 0
    # claudeswarm4 merge cascade (swarm.cascade_feed, the ladder teams' merge): from
    # cascade_start, or whenever the team is at the unit limit, a dragon with a strictly longer
    # teammate head within cascade_radius (Chebyshev) dies into its own neck so that teammate
    # eats it; never after cascade_last_round or with merge_keep_units dragons or fewer.
    cascade_enabled: bool = False
    cascade_start: int = 300
    cascade_radius: int = 3
    cascade_last_round: int = 490
    cascade_recycle_max_length: int = 2   # before cascade_start: at the unit limit, only this short
    # ... and not while our champion claim already leads the longest enemy seen (below the
    # unit limit; swarm.cascade_feed): a tied longest goes to total length, which merging spends
    cascade_lead_hold: bool = False
    # claudeswarm4 protected grower: the merge's champion keeps out of a step or 2-step
    # sprint of EVERY enemy head, longer ones too (threat.near_threats any_length); strong
    # ladder teams dive 28-44% of the time even when longer (docs/ladder-analysis-2)
    champion_avoid_all: bool = False
    # A dragon at least this long that holds the champion claim (the longest it knows of)
    # makes no voluntary split (0 = off)
    champion_keep_length: int = 0
    # claudeswarm5 portal warning (comms.portal_warning, strategy.Brain._warn/_warned_heads;
    # claudebot14's fix): a head that ends its turn on a portal tile sonars its tile through
    # the portal edges; a teammate that hears it treats that tile as a teammate's head
    portal_warning: bool = False
    # the swarm profile's values (twins of the fields in _SWARM_KEYS)
    # claudebot10's champion reserve (12 units, exempt from 48): with 6 / 16 a 226-long
    # dragon died of a self-hit on help at 63-64 units (no split was legal any more).
    # claudeswarm4: off (0). On the ladder it blocked 40 escape splits of 4-10-long dragons at
    # 52-55 units, and it stops the voluntary splits 12 units short of the limit.
    swarm_emergency_reserve_units: int = 0
    swarm_emergency_reserve_min_length: int = 48
    # claudeswarm4: no voluntary-split cut-off (the ladder teams split until round 499) and no
    # food-poor rule (swarm.scarce: it switched splitting off exactly where they exploded)
    swarm_split_stop_round: int = 500
    swarm_scarce_units: int = 0
    swarm_pearl_room_max_length: int = 5
    # claudeswarm4: survival margin 1 (claudebot10's 4 starved the swarm: on 5 fed ladder
    # maps vs botv4 margin 4 went 2-8, 2 6-4, 1 8-2, 0 7-3; small maps keep their own 3)
    swarm_trap_fill_margin: int = 1
    swarm_safety_enabled: bool = True
    swarm_safety_trade_first: bool = True
    swarm_safety_crowd: bool = True
    # claudeswarm4 no self-kills: the dead-end rule for 2-3-long dragons (deadend_max_length 3,
    # farm_min_length 4) is OFF: on the real ladder maps it lost three times (change 3 alone:
    # 5-15 vs botv4 where change 2 had 12-8; without it 11-9 and 11-9 head to head at two later
    # builds, 13-7 against keeping it with farming from 2; more pearls eaten without it).
    # Short dragons eat the pockets' pearls and split out at 4.
    swarm_deadend_max_length: int = 0
    swarm_farm_min_length: int = 2
    # claudeswarm4: both OFF after the real-ladder ablation (20 games per pair, a null test of
    # three identical copies went 21/20/19 of 40): the build with both lost 6-14 to the same
    # build without the split-parent check and 6-14 to it without the late caution
    swarm_split_parent_check: bool = False
    swarm_late_caution_round: int = 0
    # claudeswarm4 merge: claudeswarm3's adaptive merge (travelling feeders, the champion from
    # min(400, the adaptive start)) beat the ladder teams' cascade on the real ladder maps,
    # 32-8 head to head and 16-24 vs 6-34 against botv4 (2 repeats). The cascade stays in the
    # code, off. With it on: merge_start and merge_travel_earliest 500, not adaptive, the
    # champion from 350.
    swarm_cascade_enabled: bool = False
    swarm_merge_start: int = 400
    swarm_merge_travel_earliest: int = 330
    # claudeswarm4 protected grower: the gossip's champion plays as the champion (no split, no
    # trade, keeps out of every enemy head's step or 2-step sprint) from round 150. Leading on
    # longest at r300 decides >= 1800 games (docs/ladder-analysis-2); real ladder maps: 12-8
    # against the same build with 400, and 9-11 vs botv4 against 6-14
    swarm_merge_champion_round: int = 150
    swarm_cascade_lead_hold: bool = True
    swarm_champion_avoid_all: bool = True
    swarm_value_explore: float = 0.35
    swarm_explore_stale_rounds: int = 10
    swarm_sprint_min_gain: int = 1
    swarm_sprint_min_units: int = 2
    swarm_sprint_max_enemy_heads: int = 0
    swarm_spread_enabled: bool = True
    swarm_blind_portal_idle_turns: int = 3
    swarm_comms_enabled: bool = True
    swarm_hunt_enabled: bool = True
    swarm_merge_enabled: bool = True
    # claudeswarm2: the champion's sprint defence (cb/threat.py, champion_threat) replaces
    # claudeswarm1's Manhattan guard, and the bodyguards trade enemies that threaten it
    swarm_champion_guard_cap: int = 0
    swarm_guard_enabled: bool = True
    swarm_merge_adaptive: bool = True
    swarm_merge_reserve_radius: int = 8
    swarm_merge_reserve_steps: bool = True
    swarm_merge_feed_front: bool = True
    swarm_merge_feed_colour: bool = True
    swarm_champion_big_length: int = 40
    swarm_merge_carpet_pile: int = 8
    swarm_comms_champ_margin: int = 2
    swarm_merge_space: int = 2
    swarm_merge_front: int = 3         # the feed-travel goal stays outside that space
    swarm_farm_enabled: bool = True
    swarm_portal_explore_value: float = 0.35
    swarm_farm_lean_units: int = 0      # off: vs claudeswarm2 39-17 without, 30-26 with; vs botv3 on the lean maps 10-10 without, 11-9 with
    swarm_farm_fresh_rounds: int = 0    # off with the lean rule (it is part of it)
    swarm_portal_warning: bool = True

    _SWARM_KEYS = ("emergency_reserve_units", "emergency_reserve_min_length", "value_explore",
                   "explore_stale_rounds", "sprint_min_gain", "sprint_min_units", "sprint_max_enemy_heads",
                   "spread_enabled", "blind_portal_idle_turns", "comms_enabled",
                   "hunt_enabled", "merge_enabled", "champion_guard_cap", "guard_enabled",
                   "merge_adaptive", "merge_reserve_radius", "merge_reserve_steps", "merge_feed_front",
                   "merge_feed_colour", "champion_big_length", "merge_carpet_pile", "comms_champ_margin",
                   "merge_space", "merge_front", "farm_enabled", "portal_explore_value",
                   "farm_lean_units", "farm_fresh_rounds", "split_stop_round", "scarce_units", "pearl_room_max_length",
                   "trap_fill_margin", "safety_enabled", "safety_trade_first", "safety_crowd",
                   "deadend_max_length", "farm_min_length", "split_parent_check", "late_caution_round", "cascade_enabled", "merge_start",
                   "merge_travel_earliest", "merge_champion_round", "cascade_lead_hold", "champion_avoid_all",
                   "portal_warning")

    _SMALL_KEYS = ("trap_fill_margin", "split_child_margin", "sprint_min_enemy", "sprint_min_gain",
                   "sprint_min_units", "sprint_max_enemy_heads", "emergency_reserve_units",
                   "emergency_reserve_min_length", "split_respect_reserve", "emergency_stuck_child")

    _FIELDS = tuple(k for k, v in list(locals().items())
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


def apply_swarm_profile(cfg: Config, w: int, h: int, unit_limit: int) -> bool:
    """Turns cfg into the swarm (claudeswarm1) when cfg.swarm_profile is on: every field in
    Config._SWARM_KEYS takes the value of its swarm_ twin, except the keys the small-map
    profile already set (cfg.small_map_active and the key is in _SMALL_KEYS);
    cfg.swarm_unit_cap = min(unit_limit, ceil(w * h / cfg.swarm_cells_per_dragon)),
    cfg.split_max_units is raised to that cap (never lowered) and cfg.swarm_active is
    set. Returns whether it did; with the profile off (or on a small map with
    cfg.swarm_small_maps off) cfg is left untouched.

    Edge cases: a unit_limit <= 0 (malformed init) is read as 64; swarm_cells_per_dragon
    <= 0 means the unit limit alone; a cap below 1 is 1. Applied after apply_map_profile,
    whose own rush (small maps) keeps working: split_cooldown_now takes the shorter.
    """
    if not cfg.swarm_profile or (cfg.small_map_active and not cfg.swarm_small_maps):
        return False
    for key in Config._SWARM_KEYS:
        if cfg.small_map_active and key in Config._SMALL_KEYS:
            continue
        setattr(cfg, key, getattr(cfg, "swarm_" + key))
    limit = unit_limit if unit_limit > 0 else 64
    cells = cfg.swarm_cells_per_dragon
    cap = limit if cells <= 0 else min(limit, -(-(w * h) // cells))
    cap = max(1, cap)
    cfg.swarm_unit_cap = cap
    if cfg.split_max_units < cap:
        cfg.split_max_units = cap
    cfg.swarm_active = True
    return True


def split_cooldown_now(cfg: Config, snap) -> int:
    """Rounds between two voluntary splits of one dragon this turn: cfg.small_split_cooldown
    during the small-map opening rush (profile active, snap.round <= cfg.small_rush_rounds
    and fewer than ceil(area / cfg.small_cells_per_dragon) dragons), cfg.swarm_split_cooldown
    during the swarm rush (apply_swarm_profile applied, snap.round <= cfg.swarm_rush_rounds
    and fewer than cfg.swarm_unit_cap dragons), else cfg.split_cooldown. When both rushes
    apply the shorter cooldown wins."""
    best = cfg.split_cooldown
    if (cfg.small_map_active and snap.round <= cfg.small_rush_rounds
            and snap.unit_count * cfg.small_cells_per_dragon < snap.w * snap.h):
        best = min(best, cfg.small_split_cooldown)
    if cfg.swarm_active and snap.round <= cfg.swarm_rush_rounds and snap.unit_count < cfg.swarm_unit_cap:
        best = min(best, cfg.swarm_split_cooldown)
    return best
