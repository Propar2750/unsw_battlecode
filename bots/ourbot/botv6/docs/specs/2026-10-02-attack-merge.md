# Spec: normal dragons' attack, and the endgame merge with the queen first (botv5)

Date: 2026-10-02
Strategy: [../strategy/attacking.md](../strategy/attacking.md), [../strategy/queen.md](../strategy/queen.md)
Status: implemented on branch `feat/botv5-attack-merge`

## What the user said (verbatim)

> alright update attacking.md that we do not track the queens body or do anything with it - only the head. and then implement the attacking for the normal bots. . Also update the endgame merge behavior so that the queen obviously never merges and queen is treated as first priority and queen sends the max length in her radio message so that other bots would give up their lengths to the queen .

## 1. Attack (normal dragons, step 1 of `normal_turn`)

The enemy queen is the enemy dragon with id 0 or 1. Which team holds id 0 isn't fixed (the ladder gives it to team B in about half the games), so both ids are checked and `m.my_team` doesn't pick one (spec 2026-10-02-queen-id.md). Only her **head** counts. It must be seen this round, in `m.enemy_view`, with the head bit set. Her body is never used.

In order, the first one that sends an action wins:

1. **Kill the enemy queen** (attacking.md 3a): if her head is in view and `attacking.sprint_attack_viable` finds a sprint into it, send it. There is **no length condition**: any normal dragon is worth trading for her. Returns `"attack-queen"`.
2. **Trade with a longer enemy** (attacking.md §1, botv4): `attacking.find_attack`, into an enemy head definitely longer than us. Returns `"attack"`.
3. **Chase the enemy queen** (attacking.md 3b/3c): if her head is in view but out of reach, walk towards her.
   - **The path:** this turn's head BFS (normal movement rules) to the nearest tile next to her head, at most `CHASE_RADIUS` (20) steps.
   - **Sending:** `movement.sprint(..., room_check=True, ignore_heads={her head}, pol=NORMAL)`. That's the free steps, with our normal enemy and room checks on where the move ends, except that **the enemy queen herself isn't a threat**: if she moves into our head, both die, which is the trade we want. Every other enemy head still counts.
   - **Returns** `"chase"`. Nothing to chase towards, or no step passes: go on with the turn.

The queen never runs any of this (she has no attack step, and `QUEEN.may_trade` is false).

**Supporting change:** `safety.enemy_check(..., ignore_heads=())` skips the listed enemy heads; it's part of the cache key. `movement.sprint` / `sprint_steps` pass `ignore_heads` through. The default is unchanged.

## 2. Endgame merge (botv3/botv4's, reworked so the queen comes first)

**Endgame:** the last `MERGE_ROUNDS` (75) rounds (`merge.merging(now)`). In a 500-round game, that's rounds 425–499.

- **Every dragon broadcasts** its head after this turn's move and its length, by sonar in all four directions, each endgame turn. It's sent after `body.predict`, before `end_turn` (`merge.send_status`). Nothing is sent if the head after the move is unknown.
- **The queen broadcasts the maximum length** (`communication.MAX_LENGTH`, 1023), not her real length. Every other dragon then hears her as the longest ally there is, so:
  - **Suicide next to her:** a normal dragon whose head is within vision range (Chebyshev ≤ 3) of a longer ally's head sends no action this turn (`communication.should_suicide`). It dies, its pearls drop round the ally, and the ally eats them with its normal pearl search. The queen is longer than everyone, so any dragon near her gives her its length.
  - **Walk to her:** a normal dragon that heard a longer ally within `MERGE_TARGET_MAX_AGE` (7) rounds walks towards that ally's head (`merge.walk_dir`: botv4's capped A* to within vision range, first step not flagged by `enemy_check`, not `NO_WAY_BACK`). `MergeTarget` keeps the **longest** ally heard, so whenever the queen is heard, she's the target.
- **The queen never merges:** she never suicides and never walks to anyone. She only broadcasts.
- **Non-queen allies keep botv4's rule:** a normal dragon still dies next to a longer *normal* ally if the queen isn't in range. That feeds the longest-dragon tiebreak. The queen's maximum length only decides who's *first*.

**Where it sits in `normal_turn`** (as in botv4):
- **Suicide check:** first, before the first-turn handling and the attack. Endgame only. Returns `"merge-suicide"` and sends nothing.
- **Merge walk:** after the attack and `defendqueen`, before pearl/split. Endgame only. Sent with `movement.step`. Returns `"merge-walk"`.

The new module `merge.py` holds `merging`, `send_status`, `walk_dir` and the suicide/walk steps; `main.py` calls `merge.send_status` for every dragon.

## Hyperparameters

| Name | Default | Notes |
|---|---|---|
| `CHASE_RADIUS` | 20 | new: BFS steps the chase looks within |
| `MERGE_ROUNDS` | 75 | botv4's |
| `MERGE_TARGET_MAX_AGE` | 7 | botv4's |
| `MERGE_WALK_MAX_NODES` | 200 | botv4's |

## Edge cases

- **The enemy queen is dead** (no enemy id 0/1 in view): no kill and no chase.
- **Her head is next to ours:** the kill is a 1-step attack.
- **Only her body in view:** no chase (attacking.md: head only).
- **Chasing into other enemies:** every enemy other than her is still checked at the end of our move.
- **Several of our dragons see her:** all of them attack or chase.
- **Sonar from the enemy team:** a word without our team tag is dropped (`communication.decode`). They can't fake being our queen.
- **Hearing our own message:** dropped (it names our own head).
- **The queen at length > 1023:** the field is capped anyway; she always sends 1023.
- **Endgame with the queen dead:** no 1023 messages, so normal dragons merge into the longest normal ally, as in botv4.
- **The queen's first endgame turn:** her message reaches allies on their next turn.

## Tests

- **Attack:** kill the enemy queen at any length; a normal trade into a definitely-longer enemy; chase towards her head when out of reach; no chase with only her body in view; the chase ignores her as a threat but not other enemies; the queen never attacks.
- **Merge:**
  - the queen sends 1023 in all four directions in the endgame, and nothing before it;
  - a normal dragon sends its real length;
  - a normal dragon suicides next to the queen and walks towards her when she's heard out of range;
  - the queen never suicides or walks.
