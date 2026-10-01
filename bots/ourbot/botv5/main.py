import helper as unswbc
from mapping import Map
from selfbody import SelfBody
ct: unswbc.Controller
game: unswbc.Game
m: Map
body: SelfBody


def main() -> None:
    """Every turn: update the map from vision, then our own body. Sends no action yet,
    so the engine kills the dragon on its first turn (no valid action)."""
    global ct, game, m, body
    ct, game = unswbc.init()
    m = Map(*game.get_map_size())
    body = SelfBody()

    while unswbc.update(ct, game):
        m.update(ct, game.get_round_num())   # vision -> map (pearls, edges, other dragons)
        body.update(ct, m)                   # last turn's prediction, checked -> self layer
        body.predict(ct, m)                  # replay this turn's action (none yet) for next turn
        unswbc.end_turn()


if __name__ == "__main__":
    main()
