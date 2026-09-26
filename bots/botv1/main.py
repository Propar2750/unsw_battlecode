import decisions
import helper as unswbc
import movement
from mapping import Map
from selfbody import SelfBody

ct: unswbc.Controller
game: unswbc.Game
m: Map
body: SelfBody


def execute_turn() -> None:
    """Step towards the nearest pearl; with none reachable, keep going the way we face."""
    now = game.get_round_num()
    pos = ct.get_position()
    head = m.idx(pos.x, pos.y)
    target = decisions.find_nearest_pearl(m, head, now)
    if target:
        d = target[2]
    else:
        # No planner here, so no bug to report: quietly pick a safe way on.
        d = movement.first_safe(m, head, movement.DIR_INT[ct.get_dir()], now)
        if d < 0:
            d = movement.DIR_INT[ct.get_dir()]
    movement.step(ct, m, head, d, now)


def main() -> None:
    global ct, game, m, body
    ct, game = unswbc.init()
    m = Map(*game.get_map_size())
    body = SelfBody()

    while unswbc.update(ct, game):
        m.update(ct, game.get_round_num())   # vision -> map (pearls, edges, other dragons)
        body.update(ct, m)                   # last turn's prediction, checked -> self layer
        execute_turn()                       # planner: reads m + body, sends via actions
        body.predict(ct, m)                  # must run before end_turn: needs this turn's pearls
        unswbc.end_turn()


if __name__ == "__main__":
    main()
