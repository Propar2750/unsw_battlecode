# cpp-port: config (DEBUG flag)

User's request, verbatim:

> switch to c++ make the entire ourbot into c++ ,make a proper spec and plan on how you should go about switching our entire bot to c++
>
> the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)

## Measured working directories (2026-10-03, stub printing `LOG cwd <current_path()>` on turn 1)

| run | cwd of the bot process |
|---|---|
| native `unswbc run ... -v` | `/data/College/Competitions/unsw_battlecode/bots/ourbot/cpp/.unswbc-build` |
| `--sandbox` | `/` |

The native build keeps its binary (`bot`) and `.built-from` in `bots/ourbot/cpp/.unswbc-build/` (git-ignored).
bot.toml packages `*.cpp` and `*.hpp` only, so `debug.flag` never reaches the judge.

## Rule implemented

`config::_debug_enabled(start_dir)` is Python's `_debug_enabled`: check `debug.flag` in start_dir, then up to 3 parents,
stop at the filesystem root (`parent == d`). `config::init()` sets `DEBUG = _debug_enabled(current_path())`.

- Native: cwd = `cpp/.unswbc-build`, so `bots/ourbot/cpp/debug.flag` (1 parent up) is found. Local use: `touch bots/ourbot/cpp/debug.flag` (git-ignored).
- Sandbox / judge: cwd = `/`, the walk checks `/debug.flag` only; none exists, so DEBUG is false.
- Edge cases: unreadable/nonexistent dirs count as "no flag" (error_code overload, no throw); `exists` on a path component that is not a directory is false.

## Evidence
- Native, no flag: 0 LOG lines; with flag: LOG debug on every turn. Sandbox with or without flag: 0 LOG lines.
