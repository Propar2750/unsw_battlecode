# `.replay` file format

Written from the official decoder in the VS Code replay viewer shipped with **unswbc 1.1.0**
(`replay-viewer.vsix` -> `extension/dist/webview/webview.js`, viewer version 1.1.0). The decoder code is
vendored verbatim in `dev/official_decoder.js`. `dev/dump_golden.mjs` runs it under Node to produce the golden
JSON in `tests/golden/`, and `decode.py` + `to_json()` must reproduce that JSON exactly.

The viewer accepts `formatVersion <= 2`. All four golden replays are version 2.

## 1. Container: packed Cap'n Proto

The whole file is a single **Cap'n Proto message in the packed encoding**. There is no custom header: the
"binary header, map text, team names, event stream" seen in a hex dump are the capnp segment table, then
the text blobs (map text, bot names) and struct data of the root `Replay` struct.

Decoding is done in three steps:

1. **Unpack** (capnp packing). Read a tag byte. Each of its 8 bits says whether the matching byte of the next
   8-byte word is present (non-zero) in the stream. Two special cases:
   - tag `0x00`: the next byte `n` gives `n` more all-zero words after this one.
   - tag `0xFF`: the 8 bytes follow as-is, then a byte `n`, then `n` words copied verbatim.
2. **Segment table** (on the unpacked bytes, all little-endian): `u32 segmentCount-1`, then `u32` size in words
   for each segment, padded to a multiple of 8 bytes. The segments follow back to back. The golden replays have
   3 segments and use single far pointers (about 40k across the four files). Double-far pointers do not occur
   in them but are supported.
3. **Root pointer** at word 0 of segment 0: a struct pointer to `Replay`.

Pointer encoding (standard capnp, 64-bit word, little-endian):

| kind (low 2 bits) | layout |
|---|---|
| 0 struct | bits 2..31 signed offset in words (from the end of the pointer), bits 32..47 data words, 48..63 pointer count |
| 1 list | bits 2..31 signed offset, bits 32..34 element size (0 void, 1 bit, 2 byte, 3 two bytes, 4 four, 5 eight, 6 pointer, 7 composite), bits 35..63 element count (for composite: word count; the first word is a tag laid out like a struct pointer whose offset field is the element count) |
| 2 far | bit 2 double-far flag, bits 3..31 word offset of the landing pad, bits 32..63 segment id |
| 3 other (capability) | not used |

An all-zero pointer is null. A null struct reads as all fields zero. A null text reads as `""`, a null list as
empty. Text is a byte list with a trailing NUL, decoded as UTF-8.

A struct written smaller than the schema expects reads its missing fields as zero and missing pointers as null
(standard capnp). capnp-es gets there by copying the struct into a full-size one on first access (`getStruct` and
composite-list access upgrade it in place); `decode.py` just reads zero. On well-formed files the two agree. On
deliberately corrupted files where structs overlap, the in-place copy can make capnp-es throw where `decode.py`
still decodes.

## 2. Schema

Reconstructed from the generated classes in the bundle. Offsets are byte offsets in the data section, `ptr n` is
pointer slot n. Enums are `u16`.

```
struct Replay            # id bee8ca02914a028b, 2 data words, 5 pointers
  formatVersion  u32  @0
  seed           union @4 (u16 discriminant): 0 none | 1 value (u64 @8)
  map            Text  ptr 0     # the map in .map text format
  botA           Text  ptr 1     # team A bot path, e.g. "bots/botv1"
  botB           Text  ptr 2
  events         List(Event)  ptr 3
  result         GameResult   ptr 4

struct GameResult        # 1 data word, 2 pointers
  terminated     bool  bit 0
  endReason      u16   @2        # 0 TEAM_ELIMINATED, 1 ROUND_LIMIT
  winner         union @4: 0 noWinner | 1 winner (Team u16 @6)
  teamA          TeamStanding ptr 0
  teamB          TeamStanding ptr 1

struct TeamStanding      # 2 data words
  dragonCount i32 @0, longestDragon i32 @4, totalLength i32 @8

struct Point             # x i32 @0, y i32 @4

struct Event             # 1 data word, 1 pointer. Union discriminant u16 @0, every variant is a struct in ptr 0
  0  roundStart       EventRoundStart      round i32 @0
  1  turnStart        EventTurnStart       id i32 @0                     # dragon id whose turn it is
  2  pearlCountdown   EventPearlCountdown  countdown i32 @0, tile Point ptr0
  3  tileChange       EventTileChange      hasPearl bool bit0, tile Point ptr0
  4  dragonAction     EventDragonAction    id i32 @0, tle bool bit32, action PlayerAction ptr0, instructions InstructionUsage ptr1
  5  engineLog        EventEngineLog       id i32 @0, text Text ptr0
  6  dragonLog        EventDragonLog       id i32 @0, text Text ptr0
  7  dragonIndicator  EventDragonIndicator id i32 @0, text Text ptr0
  8  debugDraw        EventDebugDraw       id i32 @0, draw DebugDraw ptr0
  9  dragonUpdate     EventDragonUpdate    id i32 @0, facing u16 @4, head Point ptr0, tail Point ptr1
  10 dragonSplit      EventDragonSplit     parentId i32 @0, childId i32 @4, team u16 @8, childFacing u16 @10,
                                           parentBody List(Point) ptr0, childBody List(Point) ptr1
  11 dragonDeath      EventDragonDeath     id i32 @0, reason u16 @4
  12 sonarPing        EventSonarPing       senderId i32 @0, direction u16 @4, value u32 @8,
                                           result union @6: 0 noHit | 1 hitId i32 @12,
                                           value64 u64 @16, hitKind u16 @24, origin Point ptr0, end Point ptr1

struct PlayerAction      # union u16 @0: 0 move List(Direction) ptr0 | 1 split i32 @4 | 2 suicide
struct InstructionUsage  # count u64 @0, exceeded bool bit64
struct DebugDraw         # shape u16 @0 (0 line, 1 dot), red u8 @2, green u8 @3, blue u8 @4, from Point ptr0, to Point ptr1

enum Team       A=0 B=1
enum Direction  NORTH=0 EAST=1 SOUTH=2 WEST=3          -> "N" "E" "S" "W"
enum DragonDeathReason HIT_WALL=0 HIT_SELF=1 HIT_OTHER_BODY=2 HIT_HEAD_TO_HEAD=3 NO_VALID_ACTION=4
enum SonarHitKind UNKNOWN=0 EMPTY=1 KELP=2 ALLY=3 ALLY_HEAD=4 ENEMY=5 ENEMY_HEAD=6
```

Decoder rules copied from the JS (`Tf`, `Nf`, `Mf`), all enforced by `decode.py`:

- `formatVersion > 2` is rejected.
- Unknown event kind, direction, team, death reason, debug shape, action kind, end reason or winner union value is
  rejected.
- `sonarPing.value` is `value` (u32) when `formatVersion < 2`, else `value64`. `hitKind` 0 (UNKNOWN) decodes
  to "no kind" (`null`).
- `dragonAction.action` is `null` when the pointer is null. `instructions` is only set when its pointer is non-null.
  `tle` is only true when the bit is set.

**What the golden replays contain**: `roundStart`, `turnStart`, `pearlCountdown`, `tileChange`, `dragonAction`
(moves and splits, no `instructions`, no `tle`), `dragonUpdate`, `dragonSplit`, `dragonDeath` (with reasons), plus a
`result` with the winner. They hold **no** `engineLog`, `dragonLog`, `dragonIndicator`, `debugDraw` or `sonarPing`
events. The schema has room for bot logs and indicators, but these replays did not record any.

**Known differences on corrupted files.** The four golden replays decode identically. Fuzzing them with random
byte flips, both decoders accept and agree, or both reject, in about 97% of cases. The rest are corrupted files
where capnp-es is laxer (for example it lets a capability or wrong-kind pointer through in some places, or keeps
`undefined` for a missing number in a map line) or stricter (its in-place struct upgrade can clobber
overlapping data). `decode.py` rejects the lax cases with `ReplayError` and reads the stricter ones by plain capnp rules.

## 3. Map text

`Replay.map` is the `.map` text format. Lines are trimmed, blank lines and `#` comments are skipped, `END` stops
parsing. `SNAKE` / `SNAKE_COUNT` are accepted as aliases of `DRAGON` / `DRAGON_COUNT`.

| line | meaning |
|---|---|
| `MAP w h` | size; must come first |
| `ROUNDS n` | ignored by the viewer |
| `UNIT_LIMIT n` | optional |
| `MAP_NAME name…` | optional, rest of the line |
| `SYMMETRY x\|y\|xy` | optional |
| `TILE_COUNT` / `EDGE_COUNT` / `DRAGON_COUNT n` | must equal the number of such lines when given |
| `TILE x y minRounds maxRounds` | pearl respawn window for that tile (tiles not listed have 0 0) |
| `EDGE id type portalId` | type 0 empty, 1 kelp, 2 portal (portalId ≥ 0, each id used by exactly 2 edges) |
| `DRAGON team n x0 y0 … x(n-1) y(n-1)` | initial dragon, head first; team 0 → A, else B; id = order in file |

Edge ids live on a `(w+1)`-wide boundary grid of `2h+1` rows: `row = id / (w+1)`, `col = id % (w+1)`. An even
row is the horizontal edge **N of tile (col, row/2)** (`col = w` is a padding slot and invalid). An odd row is the
vertical edge **W of tile (col, (row-1)/2)**; `col = w` is the east boundary. The board is a torus, so the
bottom row `y = h` and right column `x = w` are the same edges as `y = 0` / `x = 0`.

Portals are listed in ascending portal id. `label` is the viewer's display label: the index of the first portal
joining the same pair of (wrapped) edges.

## 4. Reconstructing rounds

This is the viewer's `So` / `bo` / `Xa` / `Va` logic, reproduced by `decode.py`:

- Events before the first `roundStart` are **init events** (the golden replays have a `pearlCountdown` per
  pearl tile and one `dragonUpdate` per initial dragon, which repeats its spawn position). The viewer does **not**
  apply them to the state.
- Each `roundStart` opens a round. Its events are the ones up to the next `roundStart` (the `roundStart` itself
  is not in the list). Rounds are numbered from `roundStart.round` (0-based in the golden replays).
- The initial state is the map's `DRAGON` lines (facing from the first two segments, default `E`) and **no pearls**.
  Pearls only appear through `tileChange` events.
- State after round i = state before it with every event of the round applied in order:
  - `tileChange`: that tile has a pearl iff `hasPearl`.
  - `dragonUpdate`: if the dragon exists, set its facing, put `head` in front of the body, then drop tail
    cells while the body has more than one cell and the last cell is not `tail`. (A dragon that ate grows by one;
    a normal move keeps its length.)
  - `dragonSplit`: the parent's body becomes `parentBody` (if the parent exists). A new dragon `childId`
    is added with `team`, `childFacing`, `childBody`.
  - `dragonDeath`: the dragon is removed.
  - Other events do not change the state.

## 5. Golden JSON (= `to_json(decode(bytes))`)

Keys are sorted at every level. Points are `[x, y]`. Enum values: team `"A"`/`"B"`, direction `"N" "E" "S" "W"`,
death reason `hit_wall | hit_self | hit_other_body | hit_head_to_head | no_valid_action`, end reason
`team_eliminated | round_limit`, draw shape `line | dot`, sonar hit kind
`empty | kelp | ally | allyHead | enemy | enemyHead | null`. u64 values (`seed`, sonar `value`) are decimal strings.

```
{
  "format_version": int,
  "seed": str | null,
  "teams": {"A": botA, "B": botB},
  "result": {"terminated", "end_reason", "winner": "A"|"B"|null,
             "team_a": {"dragon_count","longest_dragon","total_length"}, "team_b": {...}},
  "map": {"width","height","name"|null,"symmetry"|null,"unit_limit"|null,
          "pearl_respawn": [{"x","y","min_rounds","max_rounds"}],   # only tiles with a non-zero window, row-major
          "kelp_edges": [{"x","y","side": "N"|"W"}],                # horizontal edges row by row, then vertical
          "portals": [{"id","label","ends": [{"x","y","side"}, {"x","y","side"}]}],
          "dragons": [dragon],                                      # initial dragons from the map text
          "text": str},                                             # raw map text
  "init_events": [event],
  "initial_state": state,
  "rounds": [{"round": int, "events": [event], "state_after": state}]
}
state  = {"dragons": [dragon sorted by id], "pearls": [[x, y] row-major]}
dragon = {"id","team","facing","body": [[x, y], ...]}       # body[0] is the head
```

Events, by `type`:

| type | other keys |
|---|---|
| `round_start` | `round` (only appears in `init_events` in theory; round lists never hold it) |
| `turn_start` | `id` |
| `pearl_countdown` | `tile`, `countdown` |
| `tile_change` | `tile`, `has_pearl` |
| `dragon_action` | `id`, `action` (`null` \| `{"kind":"move","steps":[dir]}` \| `{"kind":"split","child_segment_count"}` \| `{"kind":"suicide"}`), `instructions` (`null` \| `{"count","exceeded"}`), `tle` |
| `engine_log` / `dragon_log` / `dragon_indicator` | `id`, `text` |
| `debug_draw` | `id`, `draw`: `{"shape","from","to","red","green","blue"}` |
| `dragon_update` | `id`, `facing`, `head`, `tail` |
| `dragon_split` | `parent_id`, `child_id`, `team`, `child_facing`, `parent_body`, `child_body` |
| `dragon_death` | `id`, `reason` |
| `sonar_ping` | `sender_id`, `direction`, `value`, `origin`, `end`, `hit_id` (int\|null), `hit_kind` |

## 6. Python model (`model.py`)

| JSON | Python |
|---|---|
| top level | `Match(format_version, seed: int \| None, team_a: str, team_b: str, result: GameResult, map: MapInfo, init_events, initial_state: Snapshot, rounds: tuple[Round])` |
| `result` | `GameResult(terminated, end_reason, winner, team_a: TeamStanding, team_b: TeamStanding)` |
| `map` | `MapInfo(width, height, name, symmetry, unit_limit, pearl_respawn: tuple[PearlRespawn], kelp_edges: tuple[Edge], portals: tuple[Portal], dragons: tuple[DragonState], text)` |
| edge | `Edge(x, y, side)`; portal `Portal(id, label, ends)`; respawn `PearlRespawn(x, y, min_rounds, max_rounds)` |
| state | `Snapshot(dragons: tuple[DragonState], pearls: tuple[Point])` |
| dragon | `DragonState(id, team, facing, body: tuple[Point])`, `.head` = `body[0]` |
| round | `Round(round, events: tuple[Event], state_after: Snapshot)` |
| event | `Event(type, …)`: one frozen class; fields not used by the type are `None` (see the table above). `action` is `Action(kind, steps, child_segment_count)`, `instructions` is `Instructions(count, exceeded)`, `draw` is `DebugDraw(shape, from_, to, red, green, blue)`, sonar `value` is an `int` |

`Point` is `tuple[int, int]`.
