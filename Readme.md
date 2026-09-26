## Directory Structure

```text
.
├── arena/                         # Tournament runner and reference bots
│   ├── bench/                     # Benchmark map files
│   ├── genmaps/                   # Map-generation utilities and maps
│   ├── refbots/                   # Reference bot implementations
│   │   ├── blocker/
│   │   ├── greedy/
│   │   ├── grower/
│   │   ├── hunter/
│   │   ├── swarm/
│   │   └── trader/
│   ├── __init__.py
│   ├── README.md
│   ├── tournament.py
│   ├── unswbc_lengths.py
│   └── variant.py
├── bots/                          # Bots developed for the competition 
│   ├── botgemini1/
│   ├── gptbot/
│   ├── claudebots/
│   ├── ourbot/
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
├── maps/                          # Shared game maps
│   ├── Colosseum.map
│   ├── arena.map
│   ├── big_empty.map
│   ├── default.map
│   ├── default_small.map
│   ├── help.map
│   ├── queen_of_spades.map
│   ├── schooltime.map
│   └── trophy.map
├── tests/                         # Project-wide test suite
│   ├── fixtures/                  # Replay and test data
│   ├── __init__.py
│   ├── conftest.py
│   ├── fakes.py
│   └── test_*.py
├── .gitignore
├── pytest.ini
├── Readme.md
└── run_tests.sh
```

The `arena/bench/` and `arena/genmaps/` directories contain multiple generated
map variants. Build output and local environments such as `.unswbc-build/`,
`dist/`, `results/`, `.venv/`, and Python `__pycache__/` directories are not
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