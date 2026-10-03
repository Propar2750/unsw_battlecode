# cpp-port: enemy_length

User's request, verbatim:

> switch to c++ make the entire ourbot into c++ ,make a proper spec and plan on how you should go about switching our entire bot to c++
>
> the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)

Python source: `bots/ourbot/enemy_length.py`. C++: `cpp/enemy_length.{hpp,cpp}`. State: `EnemyLengths.table` (`PyDict<int, tuple<int,bool,int>>`, insertion order, NEVER pruned) and the singleton `enemies` (Task 7).

| Python | C++ | Behaviour |
|---|---|---|
| `EnemyLengths.__init__` :62 | default constructor | empty table. |
| `EnemyLengths.update(ct, m)` :66 | `void update(Controller&, Map&)` (ct unused, as in Python) | see below |

`update` order (mirrored exactly):
1. `m.enemy_view` empty: return, table untouched. `now = last_seen[enemy_view[0]]`.
2. Group by id in `enemy_view` order: `segs[id][idx] = (occ>>3)&3` (a dict by idx, so tiles repeated by narrow boards count once); `heads[id] = idx` for `(occ>>2)&1` (the last head listed wins).
3. For each id in first-seen order: `seen = len(segs[id])`; head known: walk tail-ward: from t the first d in 0..3 with `p = nbr[4t+d] >= 0`, `p` in the id's segments, not visited, and `nbr[4p + facing[p]] == t`; `visited` starts with the head. Sure iff every segment was visited and each of the last tile's neighbours is kelp (-1) or stamped `now` (a negative non-kelp exit = unknown portal -> unsure).
4. `table[id] = (now, sure, seen)` overwrite (keeps its dict position); ids out of view keep their record.

Edge cases: no head in view -> unsure, min = seen; the head sees itself first so a head facing its own body is never a successor. State written: only `table`.
