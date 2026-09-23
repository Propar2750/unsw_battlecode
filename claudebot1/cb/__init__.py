"""claudebot: a modular UNSW Battlecode dragon.

Layering (a module only imports modules to its left):

    config, geometry < world < dragons, pathing < movement, targets < strategy < main
    vision reads the official helper and writes into world; nothing else touches helper.
"""
