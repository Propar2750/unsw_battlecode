# Spec: splitting and the normal dragons' turn (botv5)

Date: 2026-10-02
Strategy: [../strategy/splitting.md](../strategy/splitting.md)
Status: implemented on branch `feat/botv5-splitting`

## What the user said (verbatim)

> make a spec for splitting and implement it

Answer to the question asked before writing this spec:
- **Scope:** "Splitting + normal_turn (Recommended)". This means `splitting.py` with tests, plus `normal_turn.py` in the order the user gave on 2026-10-02: attack → `defendqueen.py` (skeleton) → pearl or split (rule E decides) → explore → fallback. `main.py` sends normal dragons to it. No pocket routes, and not yet attacking.md's enemy-queen rules.

The user's turn order, recorded in the queen spec:

> it will firstly do its attack check, if it can attack anyone, it will attack, we will have a defend queen.py, which will be checked and executed next, then the pearl or splitting, depending on the pearl splitting check of what it should do, that will happen, then it will explore it, and then it will explore it, and then it will be a it will fall back.

## 1. `splitting.py`: `decide(ct, m, body, now, *, pol) -> int`

This returns the number of segments to split off as a child this turn, or 0 for no split. The rules are checked in order, and the first match decides. `L = ct.get_length()`.

| # | Rule | Child size |
|---|---|---|
| 0 | `not pol.may_split` (the queen) | 0 |
| 1 | `now < SPLIT_FREE_UNTIL_ROUND` (125) and `L >= SPLIT_MIN_LEN_EARLY` (4) | `SPLIT_CHILD_LEN` (2) |
| 2 | `now < SPLIT_UNTIL_ROUND` (350) and `L >= SPLIT_MIN_LEN` (7) | `SPLIT_CHILD_LEN` |
| 3 | `now < SPLIT_UNTIL_ROUND`, `SPLIT_MIN_LEN_EARLY <= L < SPLIT_MIN_LEN`, and the tail wins a pearl race (§2) | the smallest `k` in `SPLIT_CHILD_LEN .. L-2` that wins |
| – | anything else | 0 |

Then two gates:
- **Rule E (eat first):** if `H - T > EAT_FIRST_MARGIN` (1), there is no split this turn (0).
  - `H`: pearls the head would eat this turn (§3).
  - `T`: pearls the child of size `k` would eat on its first turn (§3).
- **Legality:** if `ct.can_split(k)` is false, 0.

Under DEBUG, a split logs `SPLIT rule<n> <k> <L> H=<H> T=<T>`, and a split blocked by rule E logs `SPLIT eat-first <H> <T>`.

## 2. The tail's pearl race (rule 3)

For each child size `k` from `SPLIT_CHILD_LEN` to `L - 2`, smallest first:

1. **Bodies after the split.** The child's head is our tail `tiles[0]`, and its body is `tiles[0..k-1]`. The parent keeps `tiles[k:]` and doesn't move this turn.
2. **Tail search.** A BFS from `tiles[0]` over `m.nbr`, at most `TAIL_PEARL_RADIUS` (3) steps. It never enters:
   - kelp or an unknown portal;
   - any other tile of our body: the parent's tiles `tiles[k:]` (held still, since the parent only moves from next turn) and the child's own segments `tiles[1:k]`;
   - a dragon seen this round.

   The first tile it reaches that is a **candidate for arrival round `r`** is `c`, at distance `d_tail`.
3. **Candidates for arrival round `r`** (`splitting.md` §1), any one of:
   - **Seen recently:** `m.pearl[c]` and `now - m.last_seen[c] <= PAST_FEW_ROUNDS` (3).
   - **Spawned by arrival:** `0 < m.next_spawn[c] <= r`.
   - **Probable pearl from memory:** `0 < m.next_spawn[c] <= now` and `m.last_seen[c] < m.next_spawn[c]`.

   `r` is the child's arrival round, `now + ceil(d / free_steps(k)) - 1`, so the test is made per distance.
4. **The race.**
   - The child eats in round `now + t_child - 1`, where `t_child = ceil(d_tail / free_steps(k))`.
   - The head, if we moved instead, eats in round `max(now + t_head - 1, m.next_spawn[c])` (the second term only if `c` has no pearl now). Here `t_head = ceil(d_head / free_steps(L))`, and `d_head` is the head's BFS distance to `c` (this turn's cached search, normal movement rules).
   - If the head can't reach `c` within `PEARL_RADIUS + TAIL_PEARL_RADIUS` steps, the head never eats it.
   - The child wins if it eats strictly earlier. A tie goes to the head.

The first `k` that wins is the child size. Nothing in the code assumes the defaults (4, 7, 2): with `SPLIT_MIN_LEN >= 9`, a length 7–8 dragon can give a 5-long child 2 free steps.

## 3. Eat-first counts (rule E): this turn only

- **`H`:** the most pearls on any path of at most `min(free_steps(L), EAT_FIRST_MAX_STEPS)` steps from the head. The path follows the sprint rules (`movement.sprint_steps`): no kelp, no unknown portal, no unseen edge after the first step, tiles seen this round only, and no body (simulated: a pearl keeps the tail) or other dragon. Pearls counted are `m.pearl` now.
- **`T`:** the same count from the tail for the child of size `k`. It uses at most `min(free_steps(k), EAT_FIRST_MAX_STEPS)` steps, blocks the parent's tiles, and counts the candidates for arrival round `now` (§2.3).
- `EAT_FIRST_MAX_STEPS` (4) caps the path enumeration for CPU. Paths can only branch three ways per step, so at most 81 paths.

## 4. `defendqueen.py` (skeleton)

`defend(ct, m, body, now) -> bool`, like `defense.py`: sections for the user to write ("When a normal dragon defends the queen", "What it does"). It never acts for now.

## 5. `normal_turn.py`: `execute_turn(ct, m, body, now) -> str`

Everything here uses `policy.NORMAL`. The first step that sends an action wins:

0. **A fresh process after round 0 (a split child):** a cheap first turn, because its imports already cost about 60M on the judge.
   - Of the legal steps (heading, right, left, back) that `safety.enemy_check` doesn't flag, take one onto a pearl (`m.pearl`) if there is one, so rule 3's child eats `c`; else the first.
   - If every legal step is flagged, split off all but 2 if legal; else `movement.first_safe`.
   - With no legal step, `movement.last_resort`.

   Returns `"first"`.
1. **Attack:** `attacking.find_attack`, botv4's trade into an enemy head that is definitely longer, sent with `attacking.attack`. Returns `"attack"`.
2. **Defend the queen:** `defendqueen.defend` (skeleton: never acts). Returns `"defendqueen"`.
3. **Pearl or split:** `k = splitting.decide(...)`. If `k`, `actions.split(ct, k)` and return `"split"`. Otherwise:
   - `routes.plan(..., can_split_later=False)`, so room routes only and no pockets;
   - else the nearest pearl, else a remembered pearl;
   - sent with `movement.sprint(..., targets=...)`. Returns `"route"` or `"pearl"`.
4. **Explore:** `explorer.explore_dir`, sent with `movement.sprint(..., room_check=True)`. Returns `"explore"`.
5. **Fallback** (botv4's): `fallback.fallback_dir`.
   - If it answers `SPLIT` (every step worth taking is in reach of an enemy head), split off all but 2 if legal (`"split"`), else take `fallback_dir(avoid_heads=False)`.
   - A direction is sent with `movement.step` (`"fallback"`).
   - If none is legal (`-1`), split off all but 2 if legal (`"split"`), else `movement.last_resort` (`"trapped"`): into an adjacent enemy head, else nothing.

## 6. `main.py`

```python
planner = queen_turn if the policy is QUEEN else normal_turn   # each imported only by its own process
```

The queen is unchanged.

## New hyperparameters

| Name | Default |
|---|---|
| `SPLIT_FREE_UNTIL_ROUND` | 125 (was 50, issue #18) |
| `SPLIT_MIN_LEN_EARLY` | 4 |
| `SPLIT_UNTIL_ROUND` | 350 |
| `SPLIT_MIN_LEN` | 7 |
| `EAT_FIRST_MARGIN` | 1 |
| `SPLIT_CHILD_LEN` | 2 |
| `PAST_FEW_ROUNDS` | 3 |
| `TAIL_PEARL_RADIUS` | 3 |
| `EAT_FIRST_MAX_STEPS` | 4 (CPU cap) |

botv4's `IDLE_SPLIT`, `SPLIT_BEFORE_ROUND`, `SPLIT_MIN_LENGTH` and the pocket settings stay in `hyperparameters.py` but are unused.

## Edge cases

- **Queen:** `decide` returns 0 (`may_split` is false). The queen never runs `normal_turn`.
- **Length 2–3:** no rule matches (and `can_split` is false anyway).
- **Unknown tail** (`tiles[0] == -1`) or empty body: rule 3 can't be checked, so no split by rule 3. Rules 1 and 2 still split. In the `T` count, an unknown tail gives `T = 0`.
- **Unknown tiles inside the parent's body:** `-1` entries are skipped when blocking.
- **64 dragons:** `can_split` is false, so no split; the turn goes on to pearls.
- **Rule E delays rule 1:** a dragon that can eat 2+ more pearls with its head than the child would eats first and splits on a later turn, by then longer.
- **The child's cheap first turn takes an adjacent pearl** if no enemy head can reach it. A rule-3 child whose `c` is 2 or more steps away (a child longer than 4) only goes for it from its second turn, through the normal pearl search.
- **The parent is held still in the tail search,** although from next turn it moves on. That's conservative: some paths look blocked that will open.
- **Enemy reaching `c` first:** deferred (`splitting.md`).
- **Probable pearls:** kept as a candidate source; whether to keep them is still splitting.md's open question 1, to be tested.

## Results against botv4 (scratch, nothing committed)

26 games on unswbc 1.2.3: 13 maps (all but `autarky`) × both colours, botv5 (this branch, DEBUG logs on) against botv4.

- **botv5 won 9, lost 17.** About half the losses were by elimination, the rest on length at round 500. No tracebacks.
- **Splits fired by every rule.** Summed over the 26 games: rule 1 = 647, rule 2 = 2,533, rule 3 = 2,611 (`help` alone accounts for about half). Rule E blocked a split on 12,963 turns, almost all on `help`, where a long dragon can always eat more than its child.
- **The queen died in 25 of 26 games**, mostly "lost a head-to-head", the rest "no valid action". Replay of `trophy`: by round 117 she was down to length 3 (from fallback splits), surrounded by about 13 small botv4 dragons. She took a least-risky step and an adjacent enemy head moved into hers. So she wasn't blind to the threat: every step she had was in some enemy's reach. Defending her is `defense.py`'s job (the user's to write).
- **Body-tracking length mismatches** (`BODY len`) up to 34 per game on maps with portals, the same pattern as before (single steps through portals).

## Tests

- **`decide` rules 0/1/2/3:** round and length bands, legality, the queen, rule E blocking, the smallest winning `k`, and a longer child when `SPLIT_MIN_LEN` is raised.
- **Race edge cases:** a tie goes to the head; the head can't reach `c`; pearl sources (seen 3 vs 4 rounds ago, spawning by arrival, probable).
- **Eat-first counts:** `H` with a sprint over 2 pearls; `T` blocked by the parent's body.
- **`normal_turn` order:** attack first; split when `decide` says so; pearl, explore and fallback otherwise; the child's first turn takes an adjacent pearl.
