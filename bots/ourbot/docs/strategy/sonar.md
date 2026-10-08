# Sonar strategy (botv5)

Date: 2026-10-02
Status: implemented on `feat/botv5-sonar`. The full contract is the spec, [../specs/2026-10-02-sonar.md](../specs/2026-10-02-sonar.md); this note is the short version.

## What the user said (verbatim)

> I want to implement a sonar change the sonar will now be communicated in a format the the first 3 bits will tell the task or basically which type of info this message contains, the last 6 bits will be the sum of all the earlier 58 bits which will be our way of encoding and verifying that this packet is ours.
> Then the first use case is for the queen to relay her position so all the people who recieve this message will store that location. , it will be a part of defend_queen.py which is the first priority for a normal bot, so after they store this information.
> The defend_queen.py will make them check if any enemy bot has view our queen bot. And if we deem them a threat as in if we are unsure that it can attack or not or we are sure that it can attack, then we will sprint into the enemys head if we can.
> Also in a 11*11 box around the queen if we see any enemy we will send that information over sonar, we can send 4 locations at most at once. so the closest 4 to the queen is what we will send.
> Queen will store this information and will not move to a place where an enemy can possibly attack her. such moves should not be taken unless it is unavoidable. so basically it will want to not go in the view of an enemy dragon. Queen bots location u can treat the same uptill 2 more turns and u can treat the enemy locations the same for one more turn. it should know that it is stale but it is still a decent guess for 1/2 move.

Answers before the spec (verbatim): relay — "Re-send with age (Recommended)"; priority per direction — "Merge > Enemies >queen relay"; the tiles the queen avoids — "if it reaches a tile from where an enemy can see it (that enemy wasnt currently in her view) those tiles count as dangerous and the queen is obviously not going outside its 7*7 view but within that also it can find such things out".

## The idea

- **One word per dragon per turn**, the same in all four directions: 3 type bits, a payload, and a 6-bit popcount check (`communication.py`). Types: `QUEEN_POS`, `ENEMIES`, `STATUS` (endgame merge).
- **The queen says where she is every turn.** A sonar ray stops at the first dragon, so her word reaches only the dragons in line with her; every normal dragon that knows her position re-sends it with its original round (mod 4), so it ages correctly however far it travels. A position is used for 2 rounds.
- **Normal dragons report enemy heads near her**: those they see within the 11x11 box round her stored position, the closest 2, each with its `enemy_length` length (capped at 31) and sure flag (spec 2026-10-09-enoptl §8; was the closest 3 with no length), plus that stored position with its round (so a report also relays her position; amendment 2026-10-02). Priority per word: merge `STATUS` in the endgame, then enemies, then the relay (`intel.py`).
- **Normal dragons defend her** (`defendqueen.py`): an enemy head that can see her and can, or might, reach her this turn gets a sprint into its head (a trade) from any of our dragons that can reach it.
- **The queen avoids reported enemies** (`safety.reported_danger`): a tile within the 7x7 window of a reported enemy head (one she can't see herself, reported this round or last) is flagged by her enemy check, so she takes it only when nothing else passes. It still assumes every reported head can sprint its full reach (`4 * SPRINT_ATTACK_MAX_STEPS`): the reported lengths are not used here. The queen stores them raw in `intel.board.reported_len` for ENOPTL. Her hiding (`defense.py`) is still triggered only by enemies she sees, but where it hides avoids reported ones too.

## Behaviour to watch (edge cases)

- The queen's position may be up to 2 rounds old, the reports 1 round old: a decent guess, not exact.
- In the endgame normal dragons send only `STATUS`, so reports and relays stop for the last 75 rounds.
- The queen dead: no fresh position, every dragon forgets her within 2 rounds, and defending, reporting and relaying stop by themselves.
- A random enemy word passes the check about 4% of the time (accepted).
- A third enemy head near the queen is not reported (2 slots); she knows it only if she sees it herself.
- A reported length is the sender's estimate when it saw the head; the enemy may have eaten since. The same tile reported twice keeps the larger length, and is sure only if both reports were sure.
- More reported danger can push the queen into her fallback more often; measure it (spec §9).
