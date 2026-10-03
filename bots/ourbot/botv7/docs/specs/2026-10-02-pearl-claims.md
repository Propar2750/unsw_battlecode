# Spec: pearl claims over sonar, 2-round blacklist (botv7, issue #16)

Date: 2026-10-02
Branch: `feat/botv7-pearl-claims` (worktree `../unsw_battlecode-claims`), off main 435e756 (friendly_check + pearl veto merged). Phase 2 (explore ally penalty, `feat/botv7-explore-ally-penalty`) is not merged yet. It touches `explorer.py`, `policy.py`, `hyperparameters.py` and `normal_turn.py`. Expect a small conflict in `hyperparameters.py` / `normal_turn.py`; whichever merges second keeps both.
Issue: #16. Earlier parts: docs/specs/2026-10-02-friendly-check.md (merged), 2026-10-02-explore-ally-penalty.md.
Status: merged into botv7 without its regression (user, 2026-10-03: "merge both into botv7"); merge 04d4bb3 kept the remembered-pearl veto (issue #21) alongside the claimed lookup in pearls.py. The §8 regression is still to run.

## What the user said (verbatim)

> lets also implement pearl target communication and subsequent blacklisting through sonar, the number of turns it is blacklisted for is 2. write the spec and consult about the behavior

Earlier in the same conversation, about this idea:

> in shape b: i was thinking about 2. and blacklisting those pearls basically letting them for 5 rounds imagine that there isnt actually any pearl there.

> first claim heard wins.
> i decided it to simply be 5 rounds. so ig i dont see much use of sonar except communicating pearl location, we have space but how do we use it . , nah we shall send the same word in each direction , pearl is the lowest priority communication. ig the reach is probably there

(The 5 rounds became 2 in the newest message.)

Answers to the questions asked before this spec:
- **Sending:** "you can have a code which means sharing both of these and it is encoded accordingly". That is a new packet type carrying the queen relay and the claim together (§1).
- **What to claim:** "This turn's target only (Recommended)".
- **2 rounds counted from:** "From when I hear it (Recommended)".
- **Queen:** "No, queen untouched (Recommended)".

## Why (measurement, `lab/allycomm`, 2026-10-02)

- About 7–8% of normal-dragon turns are spent heading for a pearl an ally then eats (16% of pearl-targeting turns). 65% of these episodes cost 1 turn.
- In a third of them, the ally that ate the pearl wasn't heading for it, so a claim can't help those.
- A straight sonar ray from the eater reaches the other dragon in only 28–32% of the cases (41–46% with one relay hop). Claims are not relayed (§3), so expect the effect to be small. The regression measures it (§8).

## 1. Packets (`communication.py`)

Two new types. The format and checksum are unchanged (type 3 bits, payload packed from bit 60 down, 6-bit popcount check).

| type | name | payload fields, in order (bits) | used for |
|---|---|---|---|
| 5 | `PEARL_CLAIM` | x 6, y 6 | "I am heading for the pearl on (x, y) this turn" |
| 6 | `QUEEN_CLAIM` | queen x 6, queen y 6, queen r4 2, claim x 6, claim y 6 | a `QUEEN_POS` relay and a `PEARL_CLAIM` in one word |

- **Functions:**
  - `encode_claim(x, y)`;
  - `encode_queen_claim(qx, qy, qrnd, cx, cy)`;
  - `decode` returns `(TYPE_PEARL_CLAIM, x, y)` / `(TYPE_QUEEN_CLAIM, qx, qy, qr4, cx, cy)`.
- **Accepted types** become 1..6. A random word now passes the check about 8% of the time instead of 5% (check ~1/9 × 6/8). A false claim blacklists a random tile for 2 rounds, which is harmless.
- **Claims carry no round.** The blacklist is counted from when it is heard (user's answer).
- **`QUEEN_CLAIM`'s queen part** means exactly what a `QUEEN_POS` word means: same r4, same relay rules.

## 2. What a dragon claims

**A normal dragon claims the one pearl it is moving towards this turn**, in `normal_turn`:
- `_send_route` sent a route: `r.targets[0]`. That covers room routes at step 3; pocket routes at step 2c also claim.
- step 3's pearl move was sent (`movement.sprint` returned non-empty): `t[0]` from `find_nearest_pearl` / `find_remembered_pearl`.
- anything else (attack, chase, defendqueen, merge, split, explore, fallback, first turn, trapped): no claim.

It is stored as `intel.board.claim` (tile index or -1). It is set to -1 at the start of each turn, before planning, and set when one of the moves above is sent. `intel.board.last_claim` keeps the previous turn's claim, for §4's "first claim heard wins".

The queen never claims (her `claim` stays -1).

## 3. What a dragon sends (`intel.board.send`, priority unchanged, pearl last)

The queen: unchanged (`DISTRESS`, else `QUEEN_POS`).

A normal dragon, the first that applies (merge > enemies > queen relay > pearl claim):
1. endgame with head known: `STATUS`;
2. knows the queen and sees enemy heads near her: `ENEMIES` (full, no claim);
3. knows the queen: **`QUEEN_CLAIM(queen…, claim)` if it has a claim this turn**, else `QUEEN_POS` as today;
4. **has a claim: `PEARL_CLAIM(x, y)`** (new);
5. nothing.

The same word goes in all four directions (`send_all`), as today. **Claims are not relayed:** a dragon only ever claims its own target.

So a claim goes out on every turn the dragon targets a pearl, except:
- in the endgame (`STATUS`), where claims stop for the last `MERGE_ROUNDS`;
- on turns when it reports enemies near the queen.

## 4. What a dragon hears (`intel.board.update`) and the blacklist

Normal dragons only (the queen ignores types 5 and 6, apart from type 6's queen part, which she ignores like any relayed `QUEEN_POS`).

For each `PEARL_CLAIM`, and each `QUEEN_CLAIM`'s claim part, at (x, y):
- **dropped** if x ≥ w or y ≥ h (garbage);
- **dropped if the tile is our own `last_claim`** (user: "first claim heard wins"). We were already heading there, so we keep it. This also drops our own ray coming back to us;
- else the tile is **blacklisted until round now + PEARL_CLAIM_ROUNDS − 1** (2 → this round and the next; user: "From when I hear it"). A claim heard again extends the window; it never shortens.

A `QUEEN_CLAIM`'s queen part is handled exactly like a `QUEEN_POS` word: `merge_msgs` at age 0, offered as the queen's position at age ≤ `QUEEN_POS_MAX_AGE`.

The blacklist is `pearls.claimed: dict[tile, last round]`, per process like `pearls.veto` (a split child starts empty). A tile counts as blacklisted while `now <= claimed[tile]`; stale entries are never pruned (a dict lookup either way).

**What the blacklist does** (user: "imagine that there isnt actually any pearl there"): a blacklisted tile is **not a candidate target** for:
- `pearls.find_nearest_pearl` (its `is_candidate`);
- `pearls.find_remembered_pearl`;
- `routes.candidates`.

It does **not** change:
- the map (`m.pearl`, `m.pearl_tiles`);
- safety and body prediction (eating it on the way still grows us, and the checks know it);
- paths, which may still cross the tile;
- the pearl veto.

**Pocket tag on: the blacklist is ignored.** This is the same exemption the user chose for friendly_check ("if pocket flag is on this check does not matter"). `routes.plan(..., in_pocket=True)` passes it on to `candidates`, so a claim can never make a tagged dragon miss its pocket route and split early.

## 5. Hyperparameters

```
PEARL_CLAIMS = True        # send pearl claims and skip pearls allies claimed (intel, pearls, routes); False = off
PEARL_CLAIM_ROUNDS = 2     # rounds a heard claim blacklists its pearl: the round it is heard and the next
```

## 6. Behaviour walkthrough (for review)

**Pearl finding (normal dragons): changes.**
- A pearl an ally claimed in a word we heard this round or last round is skipped as a target. The search takes the next pearl in BFS order, or another route, or explores.
- If the claimer stops claiming it (ate it, changed target, died), we skip it for at most 2 more rounds.
- **First claim heard wins:** if we claimed P last turn, we ignore others' claims for P and keep going.
  - If both of us pick P in the same round, each has already claimed before hearing the other, so both keep going. That's the same as today, never worse.
- **Consequence to know:** "first heard" is not "closest". An ally 10 tiles away that claimed P first makes us skip P even if we are next to it. The rays only reach dragons in a straight line with nothing in between, so claims mostly come from dragons in the same row or column as us.
- **A blacklisted pearl on our path to another pearl is still eaten** (the map isn't changed). It can also be eaten by our sprint.

**Routes:** routes are built only from non-blacklisted pearls (from `candidates`). A route that eats a blacklisted pearl on the way is fine.

**Pocket routes:** while the pocket tag is on, the blacklist is ignored (§4). A pocket route's first target is claimed like any route.

**Sonar traffic:**
- A normal dragon that knows the queen sends `QUEEN_CLAIM` instead of `QUEEN_POS` on turns it targets a pearl. Receivers get the same queen information, so the queen relay is unchanged.
- `ENEMIES` and `STATUS` words are unchanged and carry no claim.
- The queen's own `QUEEN_POS` is unchanged.

**Queen:** untouched. She sends no claims and ignores them.

**Not changed:** attacks, chase, defendqueen, defense, friendly_check, explore (and Phase 2's penalty), fallback, first turn, splitting, merge, distress, the pearl veto.

**Enemies:** they hear our words. A claim tells them where one of our dragons is heading, which is no new risk; the queen relay already gives away more.

**CPU:**
- per turn, a dict write per claim heard (a handful);
- one extra dict lookup per pearl candidate in the three searches, the same as the veto's;
- encoding is trivial.

## 7. Tests (`bots/ourbot/botv7/tests/`)

**Packets:**
- `encode_claim` / `encode_queen_claim` round-trip through `decode`;
- the checksum rejects a flipped bit;
- a type 7 word is dropped.

**`update`:**
- a heard claim blacklists the tile for exactly this round and the next;
- a repeated claim extends it;
- an off-map claim is dropped;
- a claim for our `last_claim` is ignored;
- the queen ignores claims;
- `QUEEN_CLAIM`'s queen part behaves exactly like `QUEEN_POS` (merge_msgs at age 0, offer).

**`send`:**
- priority order with and without a claim: `ENEMIES` beats a claim, a known queen + claim gives `QUEEN_CLAIM`, a claim alone gives `PEARL_CLAIM`, an endgame dragon sends `STATUS`;
- the queen's word is unchanged.

**Searches:**
- `find_nearest_pearl`, `find_remembered_pearl` and `routes.candidates` skip a blacklisted tile and take it once the window ends;
- the pocket re-plan (`in_pocket=True`) ignores the blacklist;
- a blacklisted pearl on the path is still eaten (path unchanged).

**`normal_turn`:**
- the claim is set for a sent route (`targets[0]`) and a sent pearl move, -1 otherwise;
- `last_claim` rolls over each turn.

**Switch:** `PEARL_CLAIMS = False` gives today's words and searches, byte for byte.

## 8. Regression (as Phases 1 and 2)

All plain (no `--sandbox`), at most 3 games at once, one run at a time on the machine (check with other sessions first).
1. **A/B:** branch vs botv7 main, 16 maps × both colours × 2 repeats = 64 games.
2. **vs botv5:** 32 games.
3. **Replay readout** (`lab/allycomm/analyze.py`, both sides): deaths, box events, stand-offs, per 1,000 turns.
4. **Logged run, 16 games** (ALLY-logged copies of both, 8 maps × both colours). Report:
   - **B1:** pearl lost to an ally (episodes and wasted-turn share);
   - **B2:** same-pearl rounds;
   - the mode mix and fallback share;
   - on the branch (from its logs; add a claim field to the ALLY line): claims sent per normal turn, claims heard, blacklist hits (a target skipped because claimed), and the share of blacklisted pearls that the claimer ate vs an enemy vs nobody within 5 rounds.
5. **Australia CPU test:** sandboxed, branch vs main, australia + help, seed 1, both colours.

**Success:**
- the A/B is not worse than main;
- B1 wasted turns drop;
- the fallback share doesn't rise noticeably;
- hidden restarts are no worse than main's.

Merging is the user's call.

## 9. Commits (atomic, on the branch)

1. this spec;
2. `communication.py` types 5/6 + tests;
3. `PEARL_CLAIMS` / `PEARL_CLAIM_ROUNDS` + `pearls.claimed` + the three searches + the pocket exemption + tests;
4. `intel` hear/blacklist + tests;
5. `normal_turn` claim/last_claim + `intel.send` priority + tests;
6. docstrings (communication module, intel, normal_turn order note);
7. results + spec status.

## 10. Implementation notes (2026-10-02)

Commits on `feat/botv7-pearl-claims`: e0a3ae4 (packets), 6618441 (hyperparameters, `pearls.claimed`, the three searches, the pocket exemption), 52f30b8 (`intel` hear), 0f0e561 (`normal_turn` claim, `intel.send` priority), d298eef (docstrings). Tests: 746 → 795 passed (`pytest bots/ourbot/botv7/tests`). No arena games or cpucheck were run (another regression was using the machine), so §8 is still to do.

Where the code differs from the text above, or fills a gap:
- **Where the blacklist dict lives.** It is created in `intel.py` as the module-level `intel.claimed`, and `pearls.claimed` is the same dict object (`claimed = intel.claimed`). `intel` is loaded on a process's first turn but `pearls` only on its second (lazy imports, first-turn-cpu spec §4), so `board.update` can write it without importing `pearls` early. Tests clear it with conftest's autouse fixture `fresh_pearl_claims` (clears `intel.claimed`, so `test_lazy_imports` still sees `pearls` unloaded). `routes` now imports `pearls` for `pearls.claimed`; both are lazy, so the lazy lists don't change.
- **Where the claim is reset.** `intel.board.update` rolls it over at its start (`last_claim, claim = claim, -1`), since update runs every turn before planning and needs `last_claim` for "first claim heard wins". `normal_turn._claim` sets it only after `movement.sprint` sent the route or pearl move. `board.reset()` clears both.
- **The switch.** `PEARL_CLAIMS = False`: `normal_turn` never sets a claim, and `update` drops type 5 and type 6 words whole, including type 6's queen part. Today's decoder rejected those types, so this keeps today's behaviour exactly, false-positive words included. `decode` itself accepts types 5 and 6 either way. The searches always do the dict lookup, but the dict stays empty.
- **Pocket exemption.** `routes.candidates` takes `claims=True`, and `routes.plan` passes `claims=not in_pocket`. `find_nearest_pearl` and `find_remembered_pearl` take no flag, because a tagged turn never reaches them: step 2c either sends an action or clears the tag first.
- **Search details.** A claimed pearl doesn't use up one of the `ROUTE_CANDIDATES` slots; the next pearl in BFS order takes it. `find_nearest_pearl` never judges a claimed candidate, so it can't be vetoed while claimed. This can delay a veto by up to 2 rounds.
- **The send fallback.** `_send_route`'s one-step safety net may send a different first direction. That still counts as sent, so `targets[0]` is still claimed.

Risks seen while implementing (not changed):
- `last_claim` is the claim the dragon *set* last turn, whether or not a claim word went out. On a turn it sent `ENEMIES` or `STATUS`, its claim wasn't broadcast, but it still keeps its pearl against others' claims next turn. Allies didn't hear that claim, so both may keep heading for the same pearl, as today.
- First heard, not closest (§6): a far ally can turn us away from a pearl right next to us for 2 rounds. The user accepted this.
- An enemy that copies our format could blacklist tiles. It would need our checksum and types, and each fake claim costs us at most 2 rounds per tile.

## 11. Decision

User, verbatim: "merge both into botv7". Merged as 04d4bb3 on top of the explore ally penalty, before the §8 regression ran. In `find_remembered_pearl` the merge keeps both the veto lookup (and the remembered-pearl veto write, `docs/specs/2026-10-02-pearl-veto-mem.md`) and the claimed lookup. 820 botv7 tests pass.
