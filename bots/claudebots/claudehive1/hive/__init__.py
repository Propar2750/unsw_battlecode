"""claudehive1: a small clone of the swarm strategy every 1800-2100 ladder team plays.

Layering (a module imports only modules to its left):

    grid < world < view < search < danger < trade, merge, economy, roam, steer < brain < main

protocol reads the engine's stdin (cheaper than the official helper's import); view
turns a round block into plain ints and writes the map memory in world. Every rule
module is a pure function of (View, WorldMap), so each can be unit-tested alone.

CPU: the judge prices Python at roughly 0.5k points per bytecode and 4k per call, with a
100M cap per turn that includes the first turn's imports. Searches are bounded by node
counts; nothing is printed except the action.
"""
