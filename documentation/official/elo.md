<!-- Source: https://game.battlecode.au/docs/elo (fetched 2026-09-21) -->

# ELO System

There is one ladder and one rating per team. Every ranked battle moves both teams along it; unranked battles leave it alone.

## Rating

Every team starts at **1500**. Ratings are updated by Elo with K = 96, applied once per battle rather than per game. Against a team rated *R*<sub>B</sub>, a team rated *R*<sub>A</sub> has expected share 1 / (1 + 10<sup>(*R*<sub>B</sub> − *R*<sub>A</sub>) / 400</sup>). Its actual share is the fraction of the battle's games it won, with a draw counting as half. The rating changes by K times the difference, rounded, and the two teams' changes sum to zero.

A battle is settled only when all of its games have finished, so a five-game series changes the rating once. Unranked battles do not affect ratings. The autoscrim draw is ranked, so those battles move your rating too, and they are most of what you play.

## Tiers

| Tier | Rating |
|---|---|
| Fishing Boat | 2800+ |
| Leviathan | 2500–2799 |
| Orca | 2200–2499 |
| Shark | 1900–2199 |
| Swordfish | 1600–1899 |
| Tunafish | 1300–1599 |
| Shrimp | 1000–1299 |
| Plankton | 0–999 |

[PreviousGame Format](game-format.md) [NextCLI](cli.md)
