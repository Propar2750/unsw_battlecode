## Directory Structure

```text
.
├── arena/                         # Tournament runner and reference bots
│   ├── bench/                     # Benchmark map files
│   ├── genmaps/                   # Map generator (generate.py) and generated g01..g24 maps
│   ├── ladder/                    # The maps the ladder plays (verbatim from the API)
│   ├── results/                   # Local tournament output (git-ignored, kept empty)
│   ├── tests/                     # Tests for tournament.py and live.py
│   ├── refbots/                   # Reference bot implementations
│   │   ├── blocker/
│   │   ├── greedy/
│   │   ├── grower/
│   │   ├── hunter/
│   │   ├── swarm/
│   │   └── trader/
│   ├── __init__.py
│   ├── README.md
│   ├── live.py                    # Live results page (tournament.py --serve)
│   ├── tournament.py
│   ├── unswbc_lengths.py
│   └── variant.py
├── bots/                          # Bots developed for the competition 
│   ├── botgemini1/
│   ├── gptbot/
│   ├── claudebots/                # claudebot / claudeswarm / claudehive series (not developed further)
│   │   ├── tests/                 # their test suite (bots/claudebots/run_tests.sh)
│   │   └── docs/
│   ├── ourbot/                    # the working bot, C++ since 2026-10-04 (own docs/, tests/, run_tests.sh); older
│   │                              # versions are git tags (botv1..botv7, ladder names; v22 = the last Python one):
│   │                              # tools/getbot.sh <tag>
│   └── starterbot/
├── documentation/                 # Project and game documentation
│   ├── ai/                         # documentation to improve ai bots
│   ├── official/                   # official documentation
│   └── onlyhuman/                  # our own hand-writen documentation(any ai generated doc/strat to be not present in this)
│       └── ourbotstrat/
│       └── current_progress.md         # current progress tracking among all the bots
│       └── debug.md                    # debug ways, and edge cases found which need to be dealt with
│       └── initialstrat_sabal.md
│       └── parv.md
│       └── rudraksh.md
├── maps/                          # Official game maps (as shipped by unswbc)
├── tools/
│   ├── getbot.sh                  # Unpack our bot at a tag/branch/commit into lab/opp/<ref>
│   ├── submit.sh                  # Upload bots/ourbot at HEAD to the ladder as <name>, tag + push <name>
│   ├── cppport/                   # C++ port tools left: lockstep.py, v22 reference-table generators (README.md)
│   └── replayview/                # Read .replay files as text (python -m tools.replayview)
├── ladder_replays/                # Downloaded ladder replays, one folder per submission (git-ignored; see its README.md)
├── lab/                           # Scratch experiments and analysis tools (git-ignored)
├── .gitignore
├── pytest.ini
├── Readme.md
└── run_tests.sh                   # Arena tests + the working bot's (bots/ourbot) C++ tests
```

The `arena/bench/` and `arena/genmaps/` directories contain multiple generated
map variants. Build output and local environments such as `.unswbc-build/`,
`dist/`, `.venv/`, and Python `__pycache__/` directories are not
shown above.

## Important Notes where to add Documentation for any bot
For human writen documentation, like analysis docs, write them into /documentation/onlyhuman/, This includes
- Edge Cases you thought of
- Current Progress of all the bots, and issues
- Strat and Workflow you were thinking about

For ai generated documentation (conversion of your ideas and edge cases, their implementation and strat writen for implemetation), write them into the bots documentation itself
## Comments
You can add comments personally by writing "Human: " so we know that is a high quality comment
## Testing
Use AI to run testing commands, arena and tests are 2 different testing things made for the purpose 