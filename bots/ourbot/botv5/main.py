import config
import enemy_length
import helper as unswbc
import intel
import policy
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
    """
    global ct, game, m, body
    ct, game = unswbc.init()
    m = Map(*game.get_map_size())
    body = SelfBody()
    pol = policy.for_id(ct.get_id())
    role = pol.name
    if pol is policy.QUEEN:
        import queen_turn as planner         # only the queen's process pays for this import
    else:
        import normal_turn as planner

    while unswbc.update(ct, game):
        now = game.get_round_num()
        m.update(ct, now)                    # vision -> map (pearls, edges, other dragons)
        body.update(ct, m)                   # last turn's prediction, checked -> self layer
        enemy_length.enemies.update(ct, m)   # enemy segments in view -> length estimates
        intel.board.update(ct, m, now, pol)  # sonar inbox -> queen position, enemy reports, merge messages
        did = planner.execute_turn(ct, m, body, now)
        if config.DEBUG:
            ct.output_log("TURN", now, role, did)   # what the turn did: pearl, explore, fallback, split, ...
        body.predict(ct, m)                  # replay this turn's action for next turn
        intel.board.send(ct, m, body, now, pol)   # one sonar word: queen position, merge status, enemies or relay
        unswbc.end_turn()


if __name__ == "__main__":
    main()
