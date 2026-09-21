<!-- Source: https://game.battlecode.au/docs/sonar (fetched 2026-09-21) -->

# Sonar

## Sending

> **Interactive replay:** Two teammates. Each turn the ray leaves the sender and stops at the first body it meets.

Starting map:

```
MAP 13 7
TILE_COUNT 0
EDGE_COUNT 0
DRAGON_COUNT 2
DRAGON 0 3 2 3 1 3 0 3
DRAGON 0 3 10 3 11 3 12 3
```

Once per turn a dragon may send one unsigned 32-bit integer. After the dragon's action has been applied, if the dragon is still alive, the signal travels in a straight line from its head in the direction it now faces. This signal, wraps around the board and passes through portals, stopping at the first kelp or dragon part it hits. If it hits a dragon, the message is delivered to that dragon, which may be the sender itself. If it reaches no dragon within `WIDTH + HEIGHT` tiles, it is lost.

**Python**

```python
ct.send_sonar(1806)

for message in ct.get_sonar_messages():
    ct.output_log(f"heard {message}")
```

**C**

```c
unswbc_send_sonar(1806);

int count = 0;
uint32_t const* messages = unswbc_sonar(ct, &count);
for (int i = 0; i < count; i++)
{
    char note[32];
    snprintf(note, sizeof note, "heard %u", messages[i]);
    unswbc_log(note);
}
```

**C++**

```cpp
ct.send_sonar(1806);

for (auto const message : ct.get_sonar_messages())
{
    ct.output_log("heard", message);
}
```

**Raw**

```text
# what you print
SONAR 1806
ENDTURN

# what the engine sends the dragon you hit, on its next turn
NUM_MSGS 1
1806
```

## Receiving

> **Interactive replay:** The first message reaches our friend, but then an enemy gets in the way and intercepts all our later messages.

Starting map:

```
MAP 13 7
TILE_COUNT 0
EDGE_COUNT 0
DRAGON_COUNT 3
DRAGON 0 3 2 3 1 3 0 3
DRAGON 1 3 7 2 8 2 9 2
DRAGON 0 3 11 3 11 4 11 5
```

Signals are read at the start of the recipient's next turn. A dragon with a higher id than the sender therefore receives the signal later in the same round, and a dragon with a lower id receives it in the following round. Several signals may arrive in one turn, in the order they were sent. A signal is lost if the sender died during its move, since no signal is cast, or if it reached nothing. The replay shows the ray in either case. A signal may be received by a dragon on either team. No information about the sender or team is carried.

[PreviousSplitting](splitting.md) [NextDeath](death.md)
