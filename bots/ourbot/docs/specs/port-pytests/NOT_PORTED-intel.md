# Not ported: intel group (test_intel.py, test_config.py, test_actions.py)

> "Yeah port the 805 pytest tests , to c++ unit tests but im doing a lot of changes right now in 6-7 more claude agents so communicate that the changes are appropriatelly communicated. use a swarm of subagents to get it ported really fast." (user, 2026-10-04, verbatim)

| file | test | reason |
|---|---|---|
| test_config.py | test_marker_is_not_packaged | Python packaging check of bot.toml (`include = [ "*.py" ]`); skipped in v22 itself (no bot.toml), no C++ counterpart |
