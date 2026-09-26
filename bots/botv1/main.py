import actions
import helper as unswbc
from helper import Direction
from mapping import Map
from selfbody import SelfBody

ct: unswbc.Controller
game: unswbc.Game
m: Map
body: SelfBody


def execute_turn() -> None:
    """Keep going the way the head already faces."""
    actions.move(ct, ct.get_dir())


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
