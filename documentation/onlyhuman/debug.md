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

# Special Points found in documentation
- There is an upper cap on the number of dragons which can be queried from helper funciton

# Edge Cases thought
## In path planning
- A pearl near tail should not at all be prefered because in any case if we get our tail and head face each other, and they get trapped, meaning no movement possible then the whole snake would die, very bad, splitting as well wont be able to safe us, as that would just delay the inevitable by one turn

# Current Problems




## Our bot