# Not ported: comms group (test_communication.py, test_enemy_length.py)

| file | test | reason |
|---|---|---|

None: all 54 tests are ported. One assertion inside `test_foreign_words_are_rejected` (`decode(-1)`) has no C++ counterpart because `decode` takes a `uint64_t`.
