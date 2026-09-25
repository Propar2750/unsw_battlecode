## Debug Ways
In the helper.py, found 3 functions:
- def output_log(self, *message):
        """Prints a line that shows against this turn in the replay.
        Every line costs points, so keep logging light: see the Timeouts page."""
        print("LOG", *message)

- def draw_indicator_dot(self, pos: Position, r: int, g: int, b: int):
        """Draws a dot on the replay's board, which changes nothing in the game."""
        print(f"DOT {pos.x} {pos.y} {r} {g} {b}")

- def draw_indicator_line(self, start: Position, end: Position, r: int, g: int, b: int):
        """Draws a line on the replay's board."""
        print(f"LINE {start.x} {start.y} {end.x} {end.y} {r} {g} {b}")

# Edge Cases thought
## In path planning
- A pearl near tail should not at all be prefered because in any case if we get our tail and head face each other, and they get trapped, meaning no movement possible then the whole snake would die, very bad, splitting as well wont be able to safe us, as that would just delay the inevitable by one turn

# Current Problems
## Claude Bot
- In a match claude bot vs claude bot, output shows dragon hitting themself, when inspected it looks like dragon tried to do an invalid move, that is moving its head into own(towards it body), which killed it, even saw one dragon who could have simply split to save himself, but didnt, 

- Gpt bot was allowed to take inspiration completely from claude bot, but is still not able to perform like claude bot with sprint attack off, not able to understand why, is it the iterations in claude bot that was able to tune things so good, that it became perfect in movements and survival considering completely passive environment (that is no one attacks no one)

## Gpt Bot
- Our current gptbot outperforms claudebot9 due to shear effect of sprint attack, attack strat in gpt bot, but without that sprint bot, the claude bot outperform gptbot, we can use claudebot9 as a baseline comparison for mapping, movement, pearl collection, death avoidation, and most importantly maintaing a long snake length(that is not entrapping it by itself), Claudebot9 excels at this and on large empty maps is able to keep upto 70 size snakes alive

## Our bot