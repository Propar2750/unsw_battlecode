import gc
gc.disable()                                 # no GC pass while importing: main() freezes, then re-enables (spec docs/specs/2026-10-03-cpu-cuts.md §G2)
import config
import enemy_length
import helper as unswbc
import hyperparameters
import intel
import policy
import portalprobe
from mapping import Map
from selfbody import SelfBody
ct: unswbc.Controller
game: unswbc.Game
m: Map
body: SelfBody


def main() -> None:
    """Every turn: update the map, our body, enemy lengths and sonar intel, then this dragon's turn, then sonar.

    The queen (our dragon with id 0 or 1) plays queen_turn, every other dragon
    normal_turn; each process imports only its own (the first turn pays for
    imports). Specs docs/specs/2026-10-02-queen.md §5, 2026-10-02-splitting.md §6.

    The map's nbr is lazy (spec docs/specs/2026-10-02-first-turn-cpu.md §2.4):
    the process's first turn builds only the rows within FIRST_TURN_ROWS of
    the head's row (wrapped; a map at most 2*FIRST_TURN_ROWS+1 high gets every
    row), the next turn every other row, both before m.update. On that first
    turn a slot in an unbuilt row reads -1 (blocked, like kelp).

    GC (spec docs/specs/2026-10-03-cpu-cuts.md §G2): cyclic GC is off from
    the first import until the planner is imported; then everything made so
    far is frozen (gc.freeze: never scanned again) and GC is back on for the
    game. The planners' _load_rest does the same round the second turn's
    imports.
    """
    global ct, game, m, body
    ct, game = unswbc.init()
    m = Map(*game.get_map_size(), lazy=True)
    body = SelfBody()
    pol = policy.for_id(ct.get_id())
    role = pol.name
    if pol is policy.QUEEN:
        import queen_turn as planner         # only the queen's process pays for this import
    else:
        import normal_turn as planner
        planner.unit_limit = game.get_unit_limit()   # pocket routes: "team below the unit limit"
    gc.freeze()                              # what startup made lives all game: never scanned by a GC pass
    gc.enable()

    first = True
    while unswbc.update(ct, game):
        now = game.get_round_num()
        if not m.complete:                   # lazy nbr: the band round the head first, the rest next turn
            if first:
                m.build_rows(ct.get_position().y, hyperparameters.FIRST_TURN_ROWS)
            else:
                m.build_all()
        first = False
        m.update(ct, now)                    # vision -> map (pearls, edges, other dragons)
        body.update(ct, m)                   # last turn's prediction, checked -> self layer
        enemy_length.enemies.update(ct, m)   # enemy segments in view -> length estimates
        intel.board.update(ct, m, now, pol)  # sonar inbox -> queen position, enemy reports, merge messages, claimed pearls
        portalprobe.probe.read(ct, m, now, pol)   # portal probes: walls / avoid / peers for this turn
        did = planner.execute_turn(ct, m, body, now)
        if config.DEBUG:
            import safety                    # DEBUG only: friendly_check's flags this turn (safety has no ct)
            for line in safety.friendly_log:
                ct.output_log(*line)         # FRIENDLY <round> <idx> <ally head x,y>
            safety.friendly_log.clear()
            for line in portalprobe.probe.log:
                ct.output_log(*line)
            portalprobe.probe.log.clear()
            ct.output_log("TURN", now, role, did)   # what the turn did: pearl, explore, fallback, split, ...
        body.predict(ct, m)                  # replay this turn's action for next turn
        if not portalprobe.probe.send(ct, m, body, now, pol):   # next to a portal: probes only (echo counts are totals)
            intel.board.send(ct, m, body, now, pol)   # one sonar word: queen position, merge status, enemies, relay or pearl claim
        unswbc.end_turn()


if __name__ == "__main__":
    main()
