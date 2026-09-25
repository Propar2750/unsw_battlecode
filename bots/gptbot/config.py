"""Heuristic parameters, deliberately separate from game rules."""
TURN_SECONDS = 0.060  # virtual judge seconds; 100M points = .1 s
FIRST_TURN_SECONDS = 0.050  # direct parser/preloader measured below 78M on paired small maps
LONG_FIRST_TURN_SECONDS = 0.030  # retain preflight/reconciliation margin for huge custom-map bodies
LAST_ROUND = 499  # installed engine protocol is zero-indexed: 0..499
SEARCH_NODES = 240
GRAPH_NODES = 180
BEAM_WIDTH = 8
LOOKAHEAD = 4
MAX_SPRINT = 4
MAX_ATTACK_STEPS = 12
COMBAT_SECONDS = 0.010
ATTACK_NODES = 80
ATTACKS_ENABLED = True  # enabled after paired attack-free and attack-overlay comparisons
THREAT_STEPS = 6  # a horizon, NOT an upper bound on enemy length
THREAT_SCALE = 1.0
LENGTH_VALUE = 11.0
GROWER_LENGTH_VALUE = 13.0
GOAL_ROUTE_BONUS = 5.0
REPLACE_GOAL_ESTIMATE = True
MIDDLE_SPLIT_BONUS = 13
EXPAND_UNTIL = 50
FINISH_FROM = 400
CELLS_PER_COLLECTOR = 12
POPULATION_CAP = 16
RECENT_FRIEND_ROUNDS = 10
CALM_SPACE = True  # future space on small boards; immediate attack risk stays unchanged
TIME_AWARE_FORAGE = False  # experimental alternative; retained for controlled comparisons
SIMPLE_ECONOMY = True
EMERGENCY_RESERVE = 8
LATE_POPULATION = 2
LATE_SPLIT_LENGTH = 10
SONAR_ENABLED = True
DEBUG = False
HEAD_SPLIT_ATTACKS = True
PORTAL_SCOUTING = True

ENEMY_REMOVAL_VALUE = 14.0  # removal has priority over equal food gain (11.0)

ATTACK_MISSION_TURNS = 3  # short commitment; revalidate target and route each turn
