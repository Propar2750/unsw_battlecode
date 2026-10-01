<!-- Source: https://game.battlecode.au/docs/helper (fetched 2026-10-01; previous copy fetched 2026-09-26) -->

# Helper reference

Everything the helper library gives you, taken from the `helper.py` that `unswbc init` put in your project. The helper is yours: you may edit it, or replace it with your own reader of the [wire protocol](protocol.md).

This page follows the helper the current toolkit ships. A project made with an earlier one keeps the copy it was given, so if a call listed here is missing from yours, upgrade the toolkit and take the helper from a fresh `unswbc init`. The three languages offer the same calls under each language's own names.

The site shows one language at a time; all three are reproduced below. The full helper sources embedded in the page are saved in [helper-source/](helper-source/) (`helper.py`, `helper.h`, `helper.hpp`).

## Python (`helper.py`)

### Constants

What the engine is fixed at: 500 rounds, a 7x7 window, length 3 at spawn, length 2 minimum.

### Direction

One of the four compass directions.
North is up, and y grows downwards.

| Signature | Description |
|---|---|
| `value() -> str` | The protocol letter, N, E, S or W. |
| `get_direction_list() -> list["Direction"]` | A fresh list of all four, north, east, south, west. |
| `get_offset() -> tuple[int, int]` | The (dx, dy) of one step this way, with y growing downwards. |
| `get_opposite() -> "Direction"` | The reverse direction. |
| `get_left() -> "Direction"` | A quarter turn anticlockwise. |
| `get_right() -> "Direction"` | A quarter turn clockwise. |

### Team

Which side a dragon plays for.

| Signature | Description |
|---|---|
| `get_enemy_team() -> "Team"` | The other team. |

### Position

A tile's x and y, with (0, 0) at the top left and y growing downwards.

| Signature | Description |
|---|---|
| `add_dir(direction: Direction) -> "Position"` | The position one step that way, wrapped around the map edges. |
| `is_in_map()` | Whether these coordinates are on the board, which only matters for ones you worked out yourself. |
| `is_in_vision()` | Whether this tile is inside your 7x7 window this turn. |

### Game

The board and the round number, which every dragon sees the same way.

| Signature | Description |
|---|---|
| `get_round_num() -> int` | The round being played; the game ends after 500 of them. |
| `get_map_size() -> tuple[int, int]` | The map's (width, height) in tiles. |
| `get_unit_limit() -> int` | The most dragons one team may have alive at once, which is what caps splitting. |

### Vision

The 7x7 block of tiles around your head, parsed as you ask for it.

| Signature | Description |
|---|---|
| `get_tiles() -> list["Tile"]` | All 49 tiles, row by row from the top left. |
| `get_tile(pos: Position) -> "Tile \| None"` | The tile at pos, or None if pos is outside the window. |

### Tile

One square of the board, with whatever stands on it and its four edges.

| Signature | Description |
|---|---|
| `edges() -> dict[Direction, "Edge"]` | The four edges keyed by direction. |
| `get_edge(direction: Direction) -> "Edge"` | The edge you would cross stepping that way. |
| `get_dragon() -> "DragonPart \| None"` | The dragon segment standing here, or None if the tile is clear. |
| `has_pearl() -> bool` | Whether a pearl is on this tile right now. |
| `get_pearl_time() -> int` | Rounds until this tile next tries to spawn a pearl, or -1 if it never does. |
| `get_position() -> Position` | This tile's position on the board. |

### DragonPart

One segment of a dragon, head or body.

| Signature | Description |
|---|---|
| `get_position() -> Position` | Where this segment is. |
| `get_id() -> int` | The dragon this segment belongs to. |
| `get_team() -> Team` | The team that dragon plays for. |
| `get_dir() -> Direction` | The direction this segment faces.<br>A head faces where it is heading, and a body segment faces towards the head. |
| `is_head() -> bool` | Whether this is the head; stepping into another dragon's head kills both of you. |

### EdgeType

What lies between two tiles: EMPTY, KELP or PORTAL.

### Edge

The boundary between two tiles.

| Signature | Description |
|---|---|
| `is_passable() -> bool` | Whether a dragon can cross this edge; kelp is the only thing that stops one. |
| `is_portal() -> bool` | Whether crossing this edge comes out at its partner edge. |
| `get_edge_type() -> EdgeType` | Whether this edge is EMPTY, KELP or PORTAL. |
| `get_portal_id() -> int` | The id this portal shares with its far edge, or -1 if this edge is not a portal. |

### Controller

Your dragon: what it sees, how long it is, and the commands it sends this turn.

| Signature | Description |
|---|---|
| `get_length() -> int` | Segments your dragon has, counting the head. |
| `get_unit_count() -> int` | Dragons your team has alive, this one included. |
| `get_head() -> DragonPart` | Your dragon's head segment. |
| `get_id() -> int` | Your dragon's id, which is also its place in the turn order. |
| `get_team() -> Team` | The team you play for. |
| `get_dir() -> Direction` | The way your head points at the start of this turn. |
| `get_vision() -> Vision` | The tiles around your head. |
| `get_tiles() -> list[Tile]` | All 49 tiles in view, row by row from the top left. |
| `get_tile(pos: Position) -> "Tile \| None"` | The tile at pos, or None if pos is outside the window. |
| `get_position() -> Position` | Your head's position, already wrapped into the map. |
| `make_move(direction: Direction)` | Steps one tile that way; of everything you send, the last action is the one applied. |
| `make_moves(directions: list[Direction])` | Sprints one step per direction in the list.<br>The helper sends whatever you pass. A dragon of length L takes its first ceil(L / 4) steps free and pays a segment for each step after them, and it must keep at least 2 segments. |
| `can_split(child_size: int) -> bool` | Whether a child of that many segments is legal this turn. |
| `do_split(child_size: int)` | Splits that many segments off your tail.<br>The child is those segments reversed, and it takes its own turn later in the same round. |
| `output_log(*message)` | Prints a line that shows against this turn in the replay.<br>Every line costs points, so keep logging light: see the Timeouts page. |
| `draw_indicator_dot(pos: Position, r: int, g: int, b: int)` | Draws a dot on the replay's board, which changes nothing in the game. |
| `draw_indicator_line(start: Position, end: Position, r: int, g: int, b: int)` | Draws a line on the replay's board. |
| `set_indicator_string(message: str)` | Labels your dragon with this text for the turn. |
| `get_sonar_messages() -> list[int]` | Values that reached you since your last turn, in the order they were sent. |
| `get_sonar_echoes() -> SonarEchoes` |  |
| `send_sonar(direction_or_message: Direction \| int, message: int \| None = None) -> bool` |  |

### helper

The module itself, imported as unswbc.

| Signature | Description |
|---|---|
| `init() -> tuple[Controller, Game]` | Reads the spawn block and returns your (controller, game), which stay valid all match. |
| `update(controller: Controller, game_state: Game) -> bool` | Reads the next turn into the controller, and returns False once the game is over or your dragon has died. |
| `end_turn()` | Ends the turn and flushes everything you printed. |

## C (`helper.h`)

### UnswbcDirection

The protocol's direction letters.

| Signature | Description |
|---|---|
| `UNSWBC_NORTH = 'N'` |  |
| `UNSWBC_EAST = 'E'` |  |
| `UNSWBC_SOUTH = 'S'` |  |
| `UNSWBC_WEST = 'W'` |  |

### UnswbcTeam

The protocol's team letters.

| Signature | Description |
|---|---|
| `UNSWBC_TEAM_A = 'A'` |  |
| `UNSWBC_TEAM_B = 'B'` |  |

### UnswbcEntityType

What is standing on a tile.

| Signature | Description |
|---|---|
| `UNSWBC_ENTITY_NONE = 0` |  |
| `UNSWBC_ENTITY_DRAGON` |  |
| `UNSWBC_ENTITY_PEARL` |  |

### UnswbcEdgeType

What lies on the edge between two tiles.

| Signature | Description |
|---|---|
| `UNSWBC_EDGE_EMPTY = 0` |  |
| `UNSWBC_EDGE_KELP` |  |
| `UNSWBC_EDGE_PORTAL` |  |

### UnswbcPosition

Board coordinates, with y growing south from 0 at the top.

| Signature | Description |
|---|---|
| `int x` |  |
| `int y` |  |

### UnswbcEntity

A pearl, or one segment of a dragon, standing on a tile.

| Signature | Description |
|---|---|
| `UnswbcPosition position` |  |
| `UnswbcEntityType type` |  |
| `int dragon_id;` | which dragon this segment belongs to |
| `UnswbcTeam team` | A pearl, or one segment of a dragon, standing on a tile. */ typedef struct { UnswbcPosition position; UnswbcEntityType type; int dragon_id; /* which dragon this segment belongs to |
| `head. */` |  |
| `UnswbcDirection dir` | A head's facing is its heading.<br>A body segment's points towards the head. |
| `bool is_head` |  |

### UnswbcEdge

One side of a tile, which a dragon crosses to leave it.

| Signature | Description |
|---|---|
| `bool is_horizontal;` | the north and south sides |
| `bool present;` | false if this turn's window did not carry it |
| `UnswbcEdgeType type` | One side of a tile, which a dragon crosses to leave it. */ typedef struct { bool is_horizontal; /* the north and south sides */ bool present; /* false if this turn's window did not carry it |
| `int portal_id;` | -1 unless this is a portal |

### UnswbcTile

One of the 49 tiles the dragon can see this turn.

| Signature | Description |
|---|---|
| `UnswbcPosition position;` | already wrapped |
| `int pearl_time;` | rounds until a pearl tries to spawn; -1 if it never does |
| `bool has_pearl` | One of the 49 tiles the dragon can see this turn. */ typedef struct { UnswbcPosition position; /* already wrapped */ int pearl_time; /* rounds until a pearl tries to spawn; -1 if it never does |
| `UnswbcEntity entity;` | UNSWBC_ENTITY_NONE when the tile is empty |
| `UnswbcEdge edges[4];` | north, east, south, west |

### UnswbcSonarEchoes

| Signature | Description |
|---|---|
| `int kelp` |  |
| `int ally` |  |
| `int ally_head` |  |
| `int enemy` |  |
| `int enemy_head` |  |

### UnswbcController

What the dragon knows about itself and what it can see this turn.

| Signature | Description |
|---|---|
| `int length;` | segments, head included |
| `int unit_count;` | living dragons on this dragon's team |
| `int unit_limit;` | per team |
| `UnswbcEntity head` | What the dragon knows about itself and what it can see this turn. */ typedef struct { int length; /* segments, head included */ int unit_count; /* living dragons on this dragon's team */ int unit_limit; /* per team |
| `UnswbcTile tiles[UNSWBC_VISION_TILES];` | the 7x7 window, row by row |
| `int tile_count` | What the dragon knows about itself and what it can see this turn. */ typedef struct { int length; /* segments, head included */ int unit_count; /* living dragons on this dragon's team */ int unit_limit; /* per team */ UnswbcEntity head; UnswbcTile tiles[UNSWBC_VISION_TILES]; /* the 7x7 window, row by row |
| `uint64_t *sonar;` | owned by the controller; replaced each update |
| `int sonar_count` | What the dragon knows about itself and what it can see this turn. */ typedef struct { int length; /* segments, head included */ int unit_count; /* living dragons on this dragon's team */ int unit_limit; /* per team */ UnswbcEntity head; UnswbcTile tiles[UNSWBC_VISION_TILES]; /* the 7x7 window, row by row */ int tile_count; uint64_t *sonar; /* owned by the controller; replaced each update |
| `int sonar_cap;` | room in the array, not a message count |
| `UnswbcSonarEchoes sonar_echoes` | What the dragon knows about itself and what it can see this turn. */ typedef struct { int length; /* segments, head included */ int unit_count; /* living dragons on this dragon's team */ int unit_limit; /* per team */ UnswbcEntity head; UnswbcTile tiles[UNSWBC_VISION_TILES]; /* the 7x7 window, row by row */ int tile_count; uint64_t *sonar; /* owned by the controller; replaced each update */ int sonar_count; int sonar_cap; /* room in the array, not a message count |

### UnswbcGame

The board, and the round being played.

| Signature | Description |
|---|---|
| `int round_num` |  |
| `int width` |  |
| `int height` |  |
| `int unit_limit` |  |

### Functions

| Signature | Description |
|---|---|
| `void unswbc_init(UnswbcController **ct, UnswbcGame **game)` | Reads the spawn block, and sets stdout to a full buffer so that a turn's output costs one write. |
| `int unswbc_update(UnswbcController *ct, UnswbcGame *game)` | Reads the next turn into the controller.<br>False once the game is over or the dragon has died. |
| `void unswbc_end_turn(void)` | Ends the turn and flushes, which is the one write a turn costs. |
| `void unswbc_offset(UnswbcDirection direction, int *dx, int *dy)` | The step a direction makes, as dx east and dy south. |
| `UnswbcDirection unswbc_opposite(UnswbcDirection direction)` |  |
| `UnswbcDirection unswbc_left(UnswbcDirection direction)` |  |
| `UnswbcDirection unswbc_right(UnswbcDirection direction)` |  |
| `UnswbcTeam unswbc_enemy(UnswbcTeam team)` |  |
| `UnswbcPosition unswbc_add(UnswbcPosition position, UnswbcDirection direction)` | The tile one step away, wrapped around the map. |
| `int unswbc_in_map(UnswbcGame const *game, UnswbcPosition position)` |  |
| `int unswbc_in_vision(UnswbcController const *ct, UnswbcPosition position)` | True if the position is inside the dragon's window this turn. |
| `int unswbc_round(UnswbcGame const *game)` |  |
| `int unswbc_unit_limit(UnswbcGame const *game)` |  |
| `UnswbcPosition unswbc_position(UnswbcController const *ct)` | Where the dragon's head is. |
| `int unswbc_length(UnswbcController const *ct)` | Segments, head included. |
| `int unswbc_unit_count(UnswbcController const *ct)` | Living dragons on this dragon's team. |
| `int unswbc_id(UnswbcController const *ct)` | Unique within the game, and a split child gets the next one. |
| `UnswbcTeam unswbc_team(UnswbcController const *ct)` |  |
| `UnswbcDirection unswbc_facing(UnswbcController const *ct)` |  |
| `int unswbc_tile_count(UnswbcController const *ct)` |  |
| `UnswbcTile const *unswbc_tile_at(UnswbcController const *ct, int index)` | Null if the index is outside the window. |
| `UnswbcTile const *unswbc_tile(UnswbcController const *ct, UnswbcPosition position)` | Null outside the 7x7 window. |
| `UnswbcEdge const *unswbc_edge(UnswbcTile const *tile, UnswbcDirection direction)` | Null if the tile is null, or if that side was not seen. |
| `int unswbc_passable(UnswbcEdge const *edge)` | False for kelp, and for a null edge. |
| `int unswbc_is_portal(UnswbcEdge const *edge)` | True if crossing the edge teleports the dragon to the partner edge. |
| `int unswbc_portal_id(UnswbcEdge const *edge)` | The id the partner edge shares, -1 when the edge is not a portal. |
| `UnswbcEntity const *unswbc_entity(UnswbcTile const *tile)` | Null on an empty tile. |
| `int unswbc_has_pearl(UnswbcTile const *tile)` |  |
| `uint64_t const *unswbc_sonar(UnswbcController const *ct, int *count)` | This turn's sonar messages, in the order they were sent. |
| `UnswbcSonarEchoes unswbc_sonar_echoes(UnswbcController const *ct)` |  |
| `int unswbc_move(UnswbcDirection direction)` | The last action printed in a turn is the one the engine applies. |
| `int unswbc_moves(UnswbcController const *ct, UnswbcDirection const *directions, int count)` | One tile per direction, all in this turn.<br>The helper sends whatever you pass. A dragon of length L takes its first ceil(L / 4) steps free and pays a segment for each step after them, and it must keep at least 2 segments. |
| `int unswbc_can_split(UnswbcController const *ct, int child_size)` | True if child_size segments can be split off this turn. |
| `int unswbc_split(UnswbcController const *ct, int child_size)` | Splits child_size segments off the tail as a new dragon.<br>The child is those segments reversed, and takes its own turn later in the same round. |
| `void unswbc_log(char const *message)` | Attaches a message to this turn, which the replay shows.<br>Each line costs points, see the Timeouts page. |
| `void unswbc_dot(UnswbcPosition position, int r, int g, int b)` | Draws a dot on the board in the replay. |
| `void unswbc_line(UnswbcPosition from, UnswbcPosition to, int r, int g, int b)` | Draws a line on the board in the replay. |
| `void unswbc_indicator(char const *message)` | Labels the dragon for this turn in the replay. |
| `int unswbc_send_sonar_to(UnswbcDirection direction, uint64_t message)` |  |
| `int unswbc_send_sonar(uint64_t message)` |  |

## C++ (`helper.hpp`)

### Direction

The protocol's direction letters.

| Signature | Description |
|---|---|
| `static std::array<Direction, 4> get_direction_list()` | North, east, south and west, in that order. |
| `std::pair<int, int> get_offset() const` | The step this direction makes, as dx east and dy south. |
| `Direction get_opposite() const` |  |
| `Direction get_left() const` |  |
| `Direction get_right() const` |  |

### Team

The protocol's team letters.

| Signature | Description |
|---|---|
| `Team get_enemy_team() const` |  |

### Position

Board coordinates, with y growing south from 0 at the top.

| Signature | Description |
|---|---|
| `Position add_dir(Direction direction) const` | The tile one step away, wrapped around the map. |
| `bool is_in_map() const` |  |
| `bool is_in_vision() const` | True if the position is inside the dragon's window this turn. |

### Game

The board, and the round being played.

| Signature | Description |
|---|---|
| `int get_round_num() const` |  |
| `std::pair<int, int> get_map_size() const` | Width then height. |
| `int get_unit_limit() const` |  |

### DragonPart

A segment of a dragon, standing on a tile.

| Signature | Description |
|---|---|
| `Position get_position() const` |  |
| `int get_id() const` |  |
| `Team get_team() const` |  |
| `Direction get_dir() const` | The way this segment faces.<br>A head's facing is its heading, a body segment's points towards the head. |
| `bool is_head() const` |  |

### Edge

One side of a tile, which a dragon crosses to leave it.

| Signature | Description |
|---|---|
| `bool is_passable() const` | False for kelp. |
| `bool is_portal() const` | True if crossing the edge teleports the dragon to the partner edge. |
| `EdgeType get_edge_type() const` |  |
| `int get_portal_id() const` | -1 when the edge is not a portal. |

### Tile

One of the 49 tiles the dragon can see this turn.

| Signature | Description |
|---|---|
| `Edge const& get_edge(Direction direction) const` |  |
| `Edge& get_edge(Direction direction)` |  |
| `DragonPart const* get_dragon() const` | Null if no dragon segment is on the tile. |
| `DragonPart* get_dragon()` |  |
| `bool has_pearl() const` |  |
| `int get_pearl_time() const` | Rounds until a pearl tries to spawn; -1 if it never does. |
| `Position get_position() const` |  |

### Vision

The 7x7 window of tiles the dragon can see.

| Signature | Description |
|---|---|
| `std::vector<Tile> const& get_tiles() const` | Row by row, starting three tiles north and three west of the head. |
| `Tile const* get_tile(Position position) const` | Null outside the 7x7 window. |
| `Tile* get_tile(Position position)` |  |

### Controller

What the dragon knows about itself and what it can see this turn.

| Signature | Description |
|---|---|
| `int get_length() const` | Segments, head included. |
| `int get_unit_count() const` | Living dragons on this dragon's team. |
| `DragonPart& get_head()` |  |
| `DragonPart const& get_head() const` |  |
| `int get_id() const` | Unique within the game, and a split child gets the next one. |
| `Team get_team() const` |  |
| `Direction get_dir() const` |  |
| `Position get_position() const` | Where the dragon's head is. |
| `Vision& get_vision()` |  |
| `Vision const& get_vision() const` |  |
| `std::vector<Tile> const& get_tiles() const` |  |
| `Tile const* get_tile(Position position) const` | Null outside the 7x7 window. |
| `Tile* get_tile(Position position)` |  |
| `void make_move(Direction direction)` | The last action printed in a turn is the one the engine applies. |
| `void make_moves(std::vector<Direction> const& directions)` | One tile per direction, all in this turn.<br>The helper sends whatever you pass. A dragon of length L takes its first ceil(L / 4) steps free and pays a segment for each step after them, and it must keep at least 2 segments. |
| `bool can_split(int child_size) const` | True if child_size segments can be split off this turn. |
| `void do_split(int child_size)` | Splits child_size segments off the tail as a new dragon.<br>The child is those segments reversed, and takes its own turn later in the same round. |
| `void draw_indicator_dot(Position position, int r, int g, int b)` | Draws a dot on the board in the replay. |
| `void draw_indicator_line(Position start, Position end, int r, int g, int b)` | Draws a line on the board in the replay. |
| `void set_indicator_string(std::string_view message)` | Labels the dragon for this turn in the replay. |
| `std::vector<std::uint64_t> get_sonar_messages() const` | This turn's messages, in the order they were sent. |
| `SonarEchoes get_sonar_echoes() const` |  |
| `void send_sonar(Direction direction, std::uint64_t message)` |  |
| `bool send_sonar(std::uint64_t message)` |  |

### unswbc

Free functions in the unswbc namespace.

| Signature | Description |
|---|---|
| `std::tuple<Controller&, Game&> init()` | Reads the spawn block.<br>The full buffer it sets is what makes a turn's output cost one write. |
| `bool update(Controller& controller, Game& game_state)` | Reads the next turn into the controller.<br>False once the game is over or the dragon has died. |
| `void end_turn()` | Ends the turn and flushes, which is the one write a turn costs. |

[PreviousStandard Library](libraries.md) [NextIO Protocol](protocol.md)
