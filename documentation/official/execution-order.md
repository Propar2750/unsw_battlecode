<!-- Source: https://game.battlecode.au/docs/execution-order (fetched 2026-10-01; previous copy fetched 2026-09-26) -->

# Execution order

This page gives the engine loop in the order it runs. Most surprising replays come down to two facts: dragons act one at a time in id order, and a multi-step move is a sequence of separate moves.

## The round

1. **Pearls tick.** Every tile's countdown decreases by one, top row to bottom, left to right. At zero the tile spawns a pearl if it is free, and draws a new countdown either way. See [Pearl spawns](pearls.md).
2. **Each living dragon takes a turn**, in ascending id order. A dragon that died earlier this round is skipped. A dragon created by a split this round is appended to the list and takes its turn later this round.
3. **The round ends.** The game ends if a team has no dragons, or if this was round 500.

## One turn

1. The dragon's sonar inbox and echo counts are written to the bot's input and emptied.
2. Defaults are set: **action = suicide**, sonars = none, indicator = none.
3. The bot's output is read line by line until `ENDTURN`.
4. The action is applied.
5. Sonars are cast in the order N, E, S, W, if the dragon is alive.

```
LOG heading for the pearl at 4,7
DOT 4 7 0 255 0
MOVE NNE
SONAR E 90210
PROTOCOL 3
ENDTURN
```

### Commands

`MOVE`, `SPLIT` and `INDICATOR` each overwrite the previous value, and `SONAR` overwrites the previous one in the same direction. The last one read takes effect, and none is applied until reading ends. `LOG`, `DOT` and `LINE` are applied immediately, in the order printed. A line that cannot be parsed is skipped, with an engine log entry, and does not change the action already set.

```
MOVE N
MOVE E
ENDTURN
```

That pair moves east.

## Applying a move

> **Interactive replay:** Three steps east asked for. The third is blocked, so the dragon dies after two.

Starting map:

```
MAP 13 7
TILE_COUNT 0
EDGE_COUNT 0
DRAGON_COUNT 2
DRAGON 0 5 4 3 3 3 2 3 1 3 0 3
DRAGON 1 4 8 2 8 3 8 4 8 5
```

For each step, in order:

1. If this is not one of the first ceil(*L* / 4) steps, where *L* is the dragon's length when the move starts, check that the dragon can pay for it. A dragon of length 2 cannot, and dies with *no valid action*.
2. The dragon's facing is set to the step's direction. The destination is the tile across the edge now faced: kelp kills the dragon, a portal leads out of its partner edge, and otherwise the destination is the adjacent tile, wrapped.
3. The destination is checked against **the dragon's own body first**, then against other dragons. Another dragon's head there dies first, then this dragon. Any other segment kills only this dragon.
4. The head moves. A pearl on the destination is eaten. The tail advances unless a pearl was eaten. If this is not one of the free steps, one further tail segment is removed.

A death on any step discards the remaining steps and the turn's sonar. Steps already taken stand.

### The dragon's own tail

> **Interactive replay:** Coiling inward until the only tile left is its own tail, which has not moved yet.

Starting map:

```
MAP 13 7
TILE_COUNT 0
EDGE_COUNT 0
DRAGON_COUNT 1
DRAGON 0 6 4 2 3 2 2 2 2 3 3 3 4 3
```

The self-collision check in step 3 includes the tail and runs *before* the tail advances, so the tail's tile is blocked for that step. Within a multi-move, the second step is checked against the body as the first step left it, so a tile that is fatal as a first step may be safe as a second.

## Applying a split

The conditions are checked before anything moves: child length at least 2, parent length at least 2, team below `UNIT_LIMIT`. Failing any of them kills the parent with *no valid action*. The child is the rear segments in reverse, appended to the live list with the next id, and takes its own turn later this round from a new process.

## Casting sonar

After the action, if the dragon survived, one ray for each direction set, in the order N, E, S, W. Each ray leaves the head. A ray opposite to a dragon's direction instead leaves the tail, in the direction the tail points away from the body. Each ray goes through portals, around the wrap, and stops at kelp or at the first living dragon (including the sender's own body). The value is placed in that dragon's inbox and read at the start of its next turn, so a higher id receives it this round and a lower id next round. The sender gets one echo count for what each ray stopped on.

## The death sequence

1. The death is recorded with its reason.
2. Every second segment of the body *as it stands* becomes a pearl: head, skip one, next. Pearl countdowns are not changed.
3. The dragon is removed from the board.
4. Its remaining steps and its sonars are discarded.

In a head-on collision, the other dragon's sequence runs first, then this dragon's.

## When a turn ends

A turn ends at the first of: the bot printing `ENDTURN`, the bot blocking to read its next turn, the bot exiting, or the bot reaching its limit (see [Timeouts](timeouts.md)). In the first two cases the turn's output is delivered to the engine. In the last two nothing is delivered, the action stays at its default of suicide, and the bot is restarted as a new process with a fresh init block.

[PreviousCLI](cli.md) [NextTimeouts](timeouts.md)
