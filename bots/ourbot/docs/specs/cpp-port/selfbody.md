# cpp-port: selfbody

User's request, verbatim:

> switch to c++ make the entire ourbot into c++ ,make a proper spec and plan on how you should go about switching our entire bot to c++
>
> the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)

Python source: `bots/ourbot/actions.py`. C++: `cpp/actions.{hpp,cpp}`. State: `_sent` (`std::optional<Action>`, declared in Task 7).
Python source: `bots/ourbot/selfbody.py`. C++: `cpp/selfbody.{hpp,cpp}`. State: the nine `SelfBody` fields (Task 7, order unchanged). `predicted` is `std::optional<std::vector<int>>`: None and `[]` are different values.

| Python | C++ | Return | Hazards / edge cases |
|---|---|---|---|
| `__init__` :51 | `SelfBody() = default` | - | empty tiles, 0 ints, `predicted` None, `last_action` None. |
| `head()` :64 | `int head() const` | `tiles[-1]` | empty tiles: IndexError, ported as `std::out_of_range` (`py_at`). |
| `tail()` :67 | `int tail() const` | `tiles[0]` | same. |
| `known()` :70 | `int known() const` | count of tiles >= 0 | -1 = unknown. |
| `predict(ct, m)` :75 | `void predict(Controller&, Map&)` | None | Calls `actions::take()` first (hidden coupling: reads and clears `actions::_sent`), stores it in `last_action` even when tiles is empty. Empty tiles: `predicted` = None, return. `free = (length + 3) // 4` fixed at the move start (:99). Per step: `nbr[head*4 + dir]` only if head >= 0; any negative (kelp -1, unknown portal exit -2) becomes -1 (:101-103). Sprint cost k = 0 if i < free else 1; +1 unless the tile had a pearl (then `eaten` gets t) (:107-111). `drop(k)` clamps to `len-1` (always keep head), so a split larger than the body leaves 1 tile; a negative k (never produced) follows Python's negative-slice rule. `predicted_seq` = head_seq + steps. |
| `update(ct, m)` :126 | `void update(Controller&, Map&)` | None | Step 1: no prediction -> `[-1]*(length-1) + [head]` (empty prefix when length is 0 or less, :138), seq = length-1 on a pristine body else `head_seq + length`. Step 2 length: too long -> `del tiles[:len-length]`; too short -> prepend `[-1]*(need-len(back)) + back`, `back = dropped[-need:]` if need <= len(dropped) else all of dropped (:162-166). Step 3 head: tiles walked this turn (the last `added`) set to -1, head fixed. Step 4: first matching neighbour in N,E,S,W (:184-191); the window overwrites. Step 5 stamps tail to head so a revisited tile keeps its head-side stamp (:212-216), clears `pearl`. Step 6 occ for own unstamped parts. Python crashes are C++ throws: length 0 (tiles = [head], then all deleted, `tiles[-1]` IndexError after `predicted` is already cleared). DEBUG lines `BODY start/len/head/window` use Python reprs (`('move', [<Direction.NORTH: 'N'>])`, `('split', 2)`, `None`, list reprs). |

Known oddity (copied, see FOUND.md): the step-5 loop variable `i` overwrites step 4's `i`, so after the loop `i == n - 1` (enumerate leaves the last index) and the step-6 guard is `len(view) > n - (n-1)` = `len(view) > 1`. The C++ sets `i = n - 1` after the step-5 loop to copy this (a plain `for` would leave `i == n`, i.e. `len(view) > 0`). Hand test `selfbody_step6_guard_is_len_view_gt_1` covers it.

State read/written: `actions._sent` (cleared by predict); `Map.nbr, pearl, last_seen, self_view, self_seq, occ, my_team, my_id` read; `Map.self_seq, pearl, head_seq, my_length, occ` written by update; all nine SelfBody fields.

Tests: golden cases (`selfbody.SelfBody.*`), and a DEBUG-on hand test `cpptests/test_selfbody.cpp` (BODY logs, length restore, head mismatch, split, length 0, fresh start), expected text from CPython.
