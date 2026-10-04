# cpp-port: policy

User's request, verbatim:

> switch to c++ make the entire ourbot into c++ ,make a proper spec and plan on how you should go about switching our entire bot to c++
>
> the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)

Python source: `bots/ourbot/policy.py`. C++: `cpp/policy.{hpp,cpp}`. The 16 fields and the globals `NORMAL`, `QUEEN` were declared in Task 7; unchanged.

`using PolicyValue = variant<bool,int,string>`. The functions are member functions of `Policy` (it stays an aggregate), plus free `init` and `for_id`.

| Python | C++ | Return | Hazards / edge cases |
|---|---|---|---|
| `Policy.__init__(*values)` :53 | `Policy policy::init(const vector<PolicyValue>&)` | the new Policy | not 16 values: `TypeError` -> `std::invalid_argument` ("Policy takes 16 values, got n"). A value of the wrong C++ type for its field also throws (Python would store anything; the bot never does). |
| `_values()` :60 | `vector<PolicyValue> _values() const` | the 16 values in `_fields` order | |
| `_replace(**changes)` :63 | `Policy _replace(const vector<pair<string,PolicyValue>>&) const` | a NEW Policy (never one of the globals; `&copy != &QUEEN`) | an unknown field name: `ValueError` -> `std::invalid_argument`, checked before anything is built. The copy equals the original when `changes` is empty. |
| `__eq__` :70 | `bool operator==(const Policy&) const` | by value over all 16 fields | `isinstance` check is the C++ type. |
| `__hash__` :73 | `size_t hash() const` | any hash consistent with `==` (equal policies hash equal) | no golden cases (Python's is hash-seed dependent); hand test in `cpptests/test_policy.cpp`. |
| `__repr__` :76 | `string repr() const` | `Policy(name='NORMAL', may_split=True, ...)` | text identical to CPython (str repr picks `"` if the name has `'` and no `"`); hand-tested against strings produced by running Python. |
| `for_id(dragon_id)` :84 | `const Policy& for_id(int)` | `QUEEN` for id <= 1 (also negatives), else `NORMAL`; the globals themselves | identity: callers compare `&pol == &policy::QUEEN` (spec §5). |

State: reads only its arguments and the globals; writes nothing.
