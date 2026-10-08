# Spec: explore ally penalty removed (on its own)

Date: 2026-10-08
Branch: `revert/explore-ally-penalty`
Replaces: `2026-10-02-explore-ally-penalty.md` (the penalty is deleted)

## What the user said (verbatim)

> i want you to still remove the ally negative weightage in  exploration

Asked which one (explorer's EXPLORE_ALLY_PENALTY or the child-task sent / parent-birth boxes), and whether to delete
the code or set the knob to 0, the user chose **"A, full removal"**.

## Behaviour

A normal dragon's explore candidates sort by `(BFS distance, first step != heading)`, stable, as when no ally head
was in view before. Allies in view no longer change the explore order: before, a candidate got +3 distance when an
ally head (not our queen) was strictly nearer (Chebyshev) to it than our head. The queen is unchanged (her penalty
was already 0). The sticky-target margin compares plain distances (`_rank_dist`).

Deleted: `explorer::_allies`, the penalty in `_ranked`, the `EXPLORE ally <round> <old> -> <new>` DEBUG line,
`hp::EXPLORE_ALLY_PENALTY` and `Policy::explore_ally_penalty` (Policy now has 6 fields). Unchanged: the friendly
check (don't take an ally's last exit), pearl claims, the explore blacklist and sticky target.

Edge cases: two allies exploring side by side now pick the same nearest fog when it is nearest for both (the
penalty's purpose was to split them); nothing else reads the removed field.

## History

The same code change (338a125) was first merged as §1 of `2026-10-08-explore-enemy-pull.md` together with an enemy
pull and reverted with it after v49's ladder drop (ed715bd). This re-applies the removal alone; the enemy pull stays
reverted.
