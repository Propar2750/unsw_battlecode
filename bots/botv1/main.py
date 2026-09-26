import helper as unswbc
from helper import Direction
from mapping import Map

ct: unswbc.Controller
game: unswbc.Game
m: Map

def execute_turn() -> None:
    """Keep going the way the head already faces."""
    ct.make_move(ct.get_dir())

def main() -> None:
    global ct, game, m
    ct, game = unswbc.init()
    m = Map(*game.get_map_size())

    while unswbc.update(ct, game):
        m.update(ct, game.get_round_num())
        execute_turn()
        unswbc.end_turn()

if __name__ == "__main__":
    main()
