# Spec: the queen's room check looks through our own dragons

Date: 2026-10-07
Branch: `feat/queen-room-allies`

## What the user said (verbatim)

> Also do one change: this is completely different from the change that we were earlier talking about. When the
> queen executes her room check she should consider all the friendly dragons as possible tiles. She should not
> consider friendly dragons as walls. This is only for the queen. This is because the queen can later send a
> distress signal for them to die and hence we can increase the queen's survival rate.

On the in-chat design:

> Go ahead

## Why

The room search (`safety::_room_search`, a BFS that counts reachable tiles) treats every dragon seen this round as
a wall, allies included. A queen in among our own dragons often fails her room check and falls back to worse
moves. Allies can be removed: when she is boxed in, distress (`intel::board.call_distress`) names the allies next
to her head, and they take no action on their turn and die (`normal_turn` "distress-die"). That frees their tiles.

## Design

1. `pathfinding::can_enter(m, idx, t, now, max_age, body, allies_open = false)`. With `allies_open`, an occupied
   tile seen within `max_age` blocks only if its occupant is not on our team (`((occ >> 1) & 1) != m.my_team`).
   Without it, nothing changes.
2. `pathfinding::Search` gets a member `allies_open` (default false) and a last constructor parameter. `run()`'s
   inlined occupancy test and `_expand_start` (through `can_enter`) apply the same rule. `bfs()` and its cache
   don't change: they never set it.
3. `safety::_room_search(..., portals = true, allies_open = false)` passes it to its `Search`.
4. `safety::_raw` passes `allies_open = (&pol == &policy::QUEEN)`. `SafetyKey` gets `bool allies_open` (in `==`
   and the hash), so a room result for one rule is never served to the other.

That covers every room check of the queen that goes through `_raw`: `safe_check`, `trap_class` (defense hiding
tiles) and `checks::checks` at R1-R3 (route end states, pearl targets, explore steps, fallback).

## Not changed

- `escape_check` and `split_trapped`: both search the split child's room with `max_age -1`, where no dragon
  blocks after the first step already, and the child is a normal dragon.
- `movement::boxed_after` and `movement::certain_death`: they decide when the queen calls distress, so an ally
  still blocks there.
- `certain_death` (R0.5) already treats allies as open tiles.
- Normal dragons: `NORMAL` is not `QUEEN`, so `allies_open` is false.
- Every first step: legal moves, sprints and paths still can't enter an ally's tile. Only the room count looks
  through allies.

## Behaviour and edge cases

- A queen whose only room is through ally bodies now gets ROOM where she got DEAD_END. She takes that move, and
  if she is later boxed against those allies, the existing distress names the ones next to her head.
- Distress names only allies **adjacent** to her head and only fires when she is boxed (no legal step, or boxed
  after her move: early distress). An ally further down a corridor gets called once she is boxed next to it.
- The called ally dies on its own turn: this round if its turn is after hers, else next round. She has to survive
  where she is until then. An enemy closing in at the same time can catch her.
- Ally heads count as open too: the search counts tiles, and she never moves onto one because of this.
- An ally seen in an earlier round never blocked the room search (`max_age 0`), so nothing changes for it.
- Our own body is handled by the VirtualBody segments before the occupancy test, as before.

## Tests (bots/ourbot/tests; run_tests.sh is the gate)

- `can_enter`: an ally tile blocks without `allies_open` and doesn't with it; an enemy tile blocks either way.
- `_room_search` / `safe_check`: a queen boxed so that her only room runs through an ally's body: ROOM with
  `policy::QUEEN`; the same board with an enemy body instead is DEAD_END; `policy::NORMAL` on the ally board is
  DEAD_END.
- The cache: the same final body checked with `NORMAL` then `QUEEN` in one turn gives each its own answer.
- `split_trapped` and `boxed_after` are unchanged next to an ally.
