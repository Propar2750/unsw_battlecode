# cpp-port: merge

User's request, verbatim:

> switch to c++ make the entire ourbot into c++ ,make a proper spec and plan on how you should go about switching our entire bot to c++
>
> the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)

Python source: `bots/ourbot/merge.py` (tag v22). C++: `cpp/merge.{hpp,cpp}`, `namespace merge`.

**Scope so far:** `merging` only (Task 17: `intel.Intel.send` needs it). `suicide_now`, `walk` and `walk_dir` are ported later; their porters extend this spec.

| Python | C++ | Return | Behaviour / edge cases |
|---|---|---|---|
| `merging(now)` :29 | `bool merging(int now)` | bool | `now >= Constants::MAX_ROUNDS - hp::MERGE_ROUNDS` (500 - 75 = 425 by default). Reads `hp::MERGE_ROUNDS` at call time (a case can change it). No state. |
