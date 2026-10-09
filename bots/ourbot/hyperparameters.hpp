// Port of hyperparameters.py: every tunable number, same names, order and defaults.
// Mutable globals (a test case sets them; the world codec reads and writes them all), read at call time
// as hp::NAME, like hyperparameters.X in Python. Constant initialisers: no static-init order issue.
#pragma once

namespace hp {

inline int PEARL_RADIUS = 8;   // hyperparameters.py:7 (5; 8 since spec 2026-10-04-probable-pearl)
inline int MEMORY_PEARL_RADIUS = 12;   // hyperparameters.py:8
inline int MEMORY_PEARL_BUDGET = 25;   // hyperparameters.py:9
inline int PEARL_VETO_ROUNDS = 20;   // hyperparameters.py:10
// C++ only, spec 2026-10-09-pearl-enoptl §Part 2: a normal dragon's nearest pearl is refused when the worse ENOPTL
// of this turn's stop and the path's end is >= this (end >= it: vetoed PEARL_VETO_ROUNDS; only the stop: skipped this
// turn). 2.0 is the user's first guess ("if it is <2 ? maybe"); to be re-picked from the bench's death rate by bucket.
inline double PEARL_ENOPTL_MAX = 2.0;
inline int ROOM_TILES = 20;   // hyperparameters.py:11 (50; 40 since spec 2026-10-05-room-40; 20 since spec 2026-10-08-room20-queen-sprint2)
inline int QUEEN_ROOM_TILES = 20;   // hyperparameters.py:12 (75; 40 since spec 2026-10-05-room-40; 20 since spec 2026-10-08-room20-queen-sprint2)
inline int ROOM_LENGTH_MARGIN = 10;   // room-40: the room check needs max(its level's tile goal, length + this) tiles
inline int QUEEN_UNSURE_EXTRA = 4;   // hyperparameters.py:13
inline int QUEEN_FOG_TILES = 25;   // hyperparameters.py:14
inline int QUEEN_SPRINT_RADIUS = 1;   // hyperparameters.py:15 (2 in v52, reverted: no eating/length gain, sprint-into-fog queen deaths)
inline int QUEEN_FALLBACK_SPLIT = 2;   // hyperparameters.py:16
inline int QUEEN_SPLIT_UNTIL_ROUND = 75;   // hyperparameters.py:17
inline int SPLIT_UNTIL_ROUND = 350;   // hyperparameters.py:24 (400 in v33, 360 in v34, 325 in v35)
inline int SPLIT_MIN_LEN = 4;   // hyperparameters.py:25
inline int SPLIT_CHILD_LEN = 2;   // hyperparameters.py:26
inline int EAT_FIRST_MARGIN = 1;   // hyperparameters.py:27
inline int PAST_FEW_ROUNDS = 3;   // hyperparameters.py:28
inline int EAT_FIRST_MAX_STEPS = 4;   // hyperparameters.py:29
inline int TRAIL_GAP = 1;   // hyperparameters.py:30
inline bool IDLE_SPLIT = true;   // hyperparameters.py:31
inline int SPLIT_BEFORE_ROUND = 350;   // hyperparameters.py:32
inline int SPLIT_MIN_LENGTH = 4;   // hyperparameters.py:33
inline int SPRINT_ATTACK_MAX_STEPS = 5;   // hyperparameters.py:36
inline int CHASE_RADIUS = 20;   // hyperparameters.py:37
inline bool TRADE_ATTACK = true;   // #37 trade attack (spec 2026-10-04-trade-attack-37)
inline bool ATTACK_ENEMY_DROPS = true;   // attack pays for enemy-eaten drops (spec 2026-10-09-attack-enemy-drops)
inline int DROP_NEAR_STEPS = 3;   // ally/enemy near a hit: walking steps to it (spec 2026-10-09-attack-near-3)
inline bool TAIL_ATTACK = true;   // tail attack (spec 2026-10-07-tail-attack)
inline bool FRIENDLY_CHECK = true;   // hyperparameters.py:40
inline int SPRINT_MAX_CHECKS = 3;   // hyperparameters.py:44
inline bool EXPLORE = true;   // hyperparameters.py:46
inline int EXPLORE_RADIUS = 20;   // hyperparameters.py:47
inline int EXPLORE_TRIES = 7;   // hyperparameters.py:48
// C++ only, spec 2026-10-05-explore-target (explorer)
inline int EXPLORE_BLACKLIST_ROUNDS = 20;   // a dead-end refused candidate is skipped this many rounds; 0 = off
inline int EXPLORE_STICKY_MARGIN = 3;   // last round's target is dropped for one this many steps closer; 0 = off
// C++ only, spec 2026-10-05-explore-probe-blacklist (explorer)
inline int EXPLORE_PROBE_BLACKLIST_ROUNDS = 10;   // a step the portal probe refuses is skipped this many rounds; 0 = off
// C++ only, spec 2026-10-09-heuristic-explore (module heurexplore): a normal dragon's explore scores every reachable
// tile of its 7x7 view as an end state, in pearls (the "Balanced" weights). The queen keeps explorer::explore_dir.
inline bool HEXPLORE = false;  // false: normal dragons use explorer::explore_dir exactly as before (the A/B switch)
inline double HEXPLORE_W_NEW = 0.1;   // per never-seen tile in the 7x7 square round the end head
inline double HEXPLORE_W_STALE = 0.03;   // per tile there not seen for more than HEXPLORE_STALE_ROUNDS rounds
inline int HEXPLORE_STALE_ROUNDS = 50;   // a seen tile is stale when now - last_seen > this
inline double HEXPLORE_W_FRONTIER = 0.25;   // per step closer to the nearest never-seen tile (negative: farther)
inline double HEXPLORE_W_SPAWN = 1.0;   // per pearl spawn the path's body would sit on (pathfinding::spawn_penalty)
inline int HEXPLORE_MAX_PATH = 20;   // the candidate search's depth (steps)
inline int MERGE_ROUNDS = 50;   // hyperparameters.py:52 (75; 125 in v41, 50 since plan 2026-10-08-overnight-tuning)
inline int MERGE_TARGET_MAX_AGE = 7;   // hyperparameters.py:53
inline int MERGE_WALK_MAX_NODES = 200;   // hyperparameters.py:54
inline int QUEEN_POS_MAX_AGE = 2;   // hyperparameters.py:57
inline int ENEMY_REPORT_MAX_AGE = 1;   // hyperparameters.py:58
inline int ENEMY_REPORT_RADIUS = 5;   // hyperparameters.py:59
inline bool PEARL_CLAIMS = true;   // hyperparameters.py:62
inline int PEARL_CLAIM_ROUNDS = 2;   // hyperparameters.py:63
// C++ only, issue #43: a POCKET route claims all its targets; false = only targets[0] as before
inline bool POCKET_CLAIM_ALL = true;
inline bool PORTAL_PROBE = true;   // hyperparameters.py:66
inline int PORTAL_SMALL_LENGTH = 3;   // hyperparameters.py:67
inline bool ROUTES = true;   // hyperparameters.py:70
inline int ROUTE_MAX_PEARLS = 4;   // hyperparameters.py:71
inline int ROUTE_CANDIDATES = 7;   // hyperparameters.py:72 (5; 7 since spec 2026-10-04-routes-absorb-nearest)
inline int ROUTE_CHECKS = 8;   // hyperparameters.py:73 (4; 8 since spec 2026-10-04-routes-absorb-nearest)
inline int ROUTE_WALKS = 24;   // hyperparameters.py:74 (12; 24 since spec 2026-10-04-routes-absorb-nearest)
inline int ROUTE_LEG_SLACK = 4;   // hyperparameters.py:75
inline int ROUTE_LEG_MAX_TILES = 40;   // hyperparameters.py:76
inline bool POCKET_ROUTES = true;   // hyperparameters.py:77
inline int POCKET_MIN_PEARLS = 3;   // hyperparameters.py:78
// C++ only, spec 2026-10-07-pocket-unit-cap: a normal dragon starts a pocket route only while our team has at most
// this many dragons; a dragon already on one is not capped
inline int POCKET_MAX_UNITS = 60;
inline int ESCAPE_FOG_TILES = 8;   // hyperparameters.py:79
// C++ only, spec 2026-10-04-probable-pearl: find_nearest_probable_pearl (module probable)
inline bool PROBABLE_PEARL = true;   // the step after explore on/off
inline int PROBABLE_SPAWN_HORIZON = 35;   // rule (i): a spawn at most this many rounds from now
inline int PROBABLE_STALE_ROUNDS = 50;   // rule (ii): not seen for this many rounds (2 x MEMORY_PEARL_BUDGET)
inline int PROBABLE_BLACKLIST_ROUNDS = 20;   // how long a given-up target is skipped (as PEARL_VETO_ROUNDS)
inline int PROBABLE_BLOCKED_TURNS = 5;   // blocked runs in a row (dragons or failed checks) before blacklisting
// C++ only, spec 2026-10-06-child-task: the parent's TASK word to its split child (modules fogclusters, childtask)
inline bool CHILD_TASK = true;   // sending the TASK word and the child's walk on/off
inline int TASK_K = 3;   // k-means clusters: k = min(this, number of points) (revision 2: replaces the elbow's TASK_KMAX)
inline int TASK_KMEANS_ITERS = 10;   // Lloyd passes at most per k-means run (revision 2: 20 -> 10)
inline int TASK_BLOCKED_TURNS = 5;   // dragon-blocked runs in a row before the walk ends ("blocked")
inline int TASK_PORTAL_FACTOR = 2;   // portal rule: take a crossing d steps away when factor * d < W; 0 = off
inline int TASK_RETARGET_RADIUS = 5;   // revision 3: a walled target moves to the nearest reachable tile this close (no wrap)
inline int TASK_RETARGETS = 1;   // revision 3: retargets per walk at most
inline int TASK_TIME_FACTOR = 2;   // the walk ends this many times max(w, h) rounds after birth (was 1)
// C++ only, spec 2026-10-09-enoptl §2.2 (back from the reverted room-timed-bodies, #46): Search timed_bodies.
// Used by certaintrap::timed only: another dragon's cell opens at depth t when now + t >= vacate + this.
inline int BODY_VACATE_SLACK = 1;   // 1: survives one eaten pearl
// C++ only, spec 2026-10-09-enoptl §5-7 (ENOPTL, module enoptl; read by a normal dragon's fallback). Ladder v48-v52
// replays, lab/enoptl_recovery/results.md.
// R: the share of a dead dragon's ceil(L/2) dropped pearls our team eats back when it was boxed in by us (F1
// ally-closed, n 46,211 deaths). Used by the friend term (T4: len - R * ceil(len/2)). It was also the crowd term's
// factor (T5: -R * ceil(L/2), the user's round 3 answer "the same as friends length factor"; the crowd group alone
// measured 0.944) until T5 was removed (spec 2026-10-09-pearl-enoptl Part 1).
inline double ENOPTL_RECOVERY = 0.979;
// T6 portal alphas: raw death rate before the dragon's next turn (flat in L, round 3 "go ahead with flat values").
inline double ENOPTL_ALPHA_CROSS = 0.093;   // the move crossed a portal (76,576 turns; 0.098 at L 2-3, 0.045 at 11+)
inline double ENOPTL_ALPHA_ADJ = 0.0137;   // else the end tile is portal-adjacent (104,001 turns; baseline 0.0077)

}  // namespace hp
