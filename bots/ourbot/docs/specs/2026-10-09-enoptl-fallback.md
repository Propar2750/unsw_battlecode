# Spec: ENOPTL in the normal dragon's fallback

Date: 2026-10-09
Branch: `feat/enoptl-fallback` (off `feat/enoptl`)
Follows: `2026-10-09-enoptl.md`

## What the user said (verbatim)

> now implement it in
> When the routes outputs candidates and ranks them by oearl_in_first_step right now. instead our first criteria should
> be payoff = pearls gained - enoptl . and you can also route the trapped places as well with pearls gained - 2 -
> enoptl. Also only take it if this value is >0 .
> Also implement it in fallback where you take the lowest enoptl value . Think if this is appropriate behavorially

Answers to the follow-up questions (verbatim):

> fallback 5. lowest enoptl first then whats today order? . and no keep the clamping 6. yes they should . 7. this does
> not apply to quuen
> Skipping routes for now since i need to figure out how to properly implement it there, lets start with fallback

After the first implementation the tests showed that boxing in an ally can cost nothing: the boxed ally counts toward
the crowd term, which cancels its friend term, and the total clamps to 0. Two fixes were offered: (a) an ally this
move boxes in doesn't count toward the crowd; (b) the crowd term only offsets our own death terms. The user (verbatim):

> Yeah go with a)

Scope: **normal dragons' fallback only.** Routes are out of scope (the user is still designing that). The queen's
fallback is unchanged: `fallback_dir` keeps today's code for `&pol == &policy::QUEEN`.

## 1. Today's fallback (normal dragon), for reference

`normal_turn::_fallback` → `fallback::fallback_dir(..., avoid_heads = true)`:

1. Legal directions (`movement::can_move`), in the order heading, right, left, back.
2. F1: if some directions neither close an ally's last side (`friendly_check`) nor are a portalprobe avoid-dir
   (`portal_check`), and dropping the others still leaves a ROOM or fog pick, take that pick.
3. `_decide`: if some directions are enemy-flagged (`enemy_check` E1): none left → SPLIT; else pick among the
   unflagged; if that pick is a DEAD_END, a portal step with an unknown exit wins, else SPLIT.
4. `_pick`: the first direction (in the step-1 order) whose room check is ROOM, else the first fog one
   (UNCERTAIN_DEAD_END), else the DEAD_END one with the most room tiles counted (first of equals).
5. SPLIT → `_fallback` splits off `L - 2` if `may_split`; otherwise asks `fallback_dir` again without the enemy filter.

## 2. New fallback (normal dragon)

1. Legal directions as today (step 1). None → -1 (`_trapped`, unchanged).
2. **Portalprobe avoid-dirs stay a soft veto**, as in today's step 2: drop the directions `safety::portal_check`
   flags if at least one direction is left. (A user-chosen mechanism; ENOPTL's portal term doesn't replace it.)
3. Score every remaining direction with `enoptl::step_value(m, body, head, d, now, pol)` (clamped at 0, the user's
   choice: no ranking on the unclamped sum).
4. **Lowest ENOPTL wins. Ties** (most often several directions at 0) go to today's `_pick` order over the tied
   directions: first ROOM, else first fog, else the DEAD_END one with the most room tiles, in heading / right / left /
   back order. "Tied" = equal within 1e-9.
5. **Split:** `s = enoptl::split_value(m, body, L - 2, now, pol)` (today's split size). If `L - 2 >= MIN_SIZE` and
   `s < best` (strictly), return SPLIT. Equal → step: a split can't be undone. `_fallback` is unchanged: it splits if
   `may_split`, else steps; on `may_split` false it now steps the best direction from 3–4 (instead of re-asking
   without the enemy filter, which no longer exists).
6. The F1 filter, the enemy filter and today's DEAD_END → SPLIT rule are gone for normal dragons. ENOPTL's friend
   term (T4), enemy term (T2) and trap / room terms (T1, T3) replace them.

Behaviour to expect:
- In open space every step scores 0, so the dragon moves exactly as today's `_pick` would (heading first, ROOM first).
- A step that closes in an ally now costs `friend_loss(friend_len)` instead of being vetoed; it can win if every
  other step is worse (e.g. a certain trap, T1 = L).
- An enemy longer than us or of equal length doesn't count against a step (T2 is clamped at 0). Today's E1 check also
  flags only when we're longer (#26), so this matches.
- With more allies than enemies in view, the crowd term often brings every option to 0. The tie then goes to today's
  room order, and the split rule (strict `<`) never fires.
- A step into kelp is never legal (`can_move`), so T1 = L only comes from the timed trap check.

## 2b. Crowd count leaves out allies this end state boxes in (user: "go with a)")

ENOPTL's T5 counts ally heads in view (spec 2026-10-09-enoptl §6). An ally head that T4 counts as closed in by this end
state (every open neighbour in our end body) is left out of that count: it is about to die, so it won't eat our
pearls. This is part of `enoptl::terms()` itself, so every caller gets it, not just fallback. Example: the only ally in
view is boxed in by the step, no enemy in view → allies 0, enemies 0 → no crowd term; the step pays T4 in full.

## 3. split_value: each half sees the other as an ally body (user answer 6)

Today each half is scored alone and the other half's tiles are our own cells (`occ` 0), so they are see-through. New
rule: when scoring the child, the parent's body after the split is another dragon's body, and vice versa:
- **Trap check (timed):** its tiles block, each opening on its tail timer. The segment j from that body's tail (tail =
  0) gets `vacate = now + j + 1`, the bodytrack rule for a confirmed tail (spec 2026-10-05-body-tracking), and opens at
  `vacate + BODY_VACATE_SLACK` like any labelled cell.
- **Room search (untimed):** its tiles block, as any dragon seen this round does today.
- **Enemy reach:** its tiles block enemy sprints, as any dragon seen this round does.
- **Friend term:** not extended (an ally closed in only by both halves together still isn't counted).

Implementation note: the simplest way is a copy of the Map with the other half's tiles labelled as an ally (`occ`
with our team, head bit on its head, `last_seen = now`, `vacate` / `vacate_id` as above). Every cache keyed on the Map
address (`safety::_turn_cache`, `pathfinding`'s per-turn searches, `_friendly_*`, `_enemy_*`) must not see the copy's
results under the real Map's address, or the real Map's results under a reused copy address: clear them before and
after scoring on a copy (or use an explicit cache key), and document which.

## Tests

- `pt_fallback.cp`: normal-dragon cases follow the new rule. Every case where the old answer changes gets a comment
  saying why (which ENOPTL term moved it). New cases: tie at 0 follows today's room order; a step that closes an ally
  is taken only when every other step is worse; split beats a step only when strictly lower; `may_split` false steps
  the best direction; portal avoid-dir dropped when another direction is left, kept when it's the only one; queen
  path unchanged (existing queen tests untouched).
- `pt_enoptl.cp`: split halves see each other — a child spawned into a pocket sealed only by the parent's body is a
  trap now (it was not); the parent's tail timer opens a cell in time / too late; the room count stops at the other
  half; caches are clean after a split_value call (a step_value on the real Map afterwards gives the same answer as
  before it).
- `pt_normal_turn.cp`: `_fallback`'s `may_split` false path.

## Measurement (before any upload)

Target metrics (change-specific): fallback turns that die before their next turn, deaths with no legal move, and
ally-closed boxes, per 1,000 normal-dragon turns, on the ladder re-run bench, old vs new. Plus a cpucheck run (ENOPTL
adds a timed search per direction and two per split check).
