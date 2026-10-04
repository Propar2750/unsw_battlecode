# cpp-port: actions

User's request, verbatim:

> switch to c++ make the entire ourbot into c++ ,make a proper spec and plan on how you should go about switching our entire bot to c++
>
> the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)

Python source: `bots/ourbot/actions.py`. C++: `cpp/actions.{hpp,cpp}`. State: `_sent` (`std::optional<Action>`, declared in Task 7).

| Python | C++ | Return | Hazards / edge cases |
|---|---|---|---|
| `move(ct, d)` :17 | `void move(Controller&, Direction)` | None | `_sent = ("move",[d])` is set BEFORE `ct.make_move(d)`; the call prints `MOVE <d>` (helper.hpp:339 = helper.py:418). Last call wins. |
| `moves(ct, dirs)` :24 | `void moves(Controller&, const vector<Direction>&)` | None | `dirs = list(dirs)` copy; `_sent = ("move", copy)` BEFORE `ct.make_moves(copy)`; prints `MOVE ` + the letters (empty list prints `MOVE `). helper.hpp:346 == helper.py:422-427. |
| `split(ct, k)` :33 | `void split(Controller&, int)` | None | `_sent = ("split", k)` BEFORE `ct.do_split(k)`; prints `SPLIT <k>` (helper.hpp:359 == helper.py:435). No `can_split` check here. |
| `take()` :40 | `optional<Action> take()` | the record or None | returns `_sent` and clears it; a second call returns None. |

Helper text check (controller ruling): helper.hpp `make_move`, `make_moves`, `do_split`, `send_sonar(Direction, u64)` print byte-identical lines to helper.py:418-472 (`MOVE x`, `MOVE xyz`, `SPLIT n`, `SONAR d msg`). No difference found.

State read/written: `actions._sent` (read and cleared by `take`, written by the other three).
