import enemy_length
import helper as unswbc
import policy
from mapping import Map
from selfbody import SelfBody
ct: unswbc.Controller
game: unswbc.Game
m: Map
body: SelfBody


def main() -> None:
    """Every turn: update the map, our body and enemy lengths, then this dragon's turn.

    The queen (our dragon with id 0 or 1) plays queen_turn, imported only by
    her process. Other dragons have no turn yet (normal_turn.py is deferred
    until splitting exists), so they send no action and the engine kills them
    on their first turn. Spec docs/specs/2026-10-02-queen.md §5.
    """
    global ct, game, m, body
    ct, game = unswbc.init()
    m = Map(*game.get_map_size())
    body = SelfBody()
    planner = None
    if policy.for_id(ct.get_id()) is policy.QUEEN:
        import queen_turn as planner         # only the queen's process pays for this import

    while unswbc.update(ct, game):
        now = game.get_round_num()
        m.update(ct, now)                    # vision -> map (pearls, edges, other dragons)
        body.update(ct, m)                   # last turn's prediction, checked -> self layer
        enemy_length.enemies.update(ct, m)   # enemy segments in view -> length estimates
        if planner is not None:
            planner.execute_turn(ct, m, body, now)
        body.predict(ct, m)                  # replay this turn's action for next turn
        unswbc.end_turn()


if __name__ == "__main__":
    main()
