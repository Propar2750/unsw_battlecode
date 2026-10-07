---
name: push-and-test
description: Use when the user asks to push or upload a new bot version and test it on the ladder with ranked challenges ("push and test", "push nd test"), or to challenge the top teams ranked and review how the new version did against the previous one.
---

# push-and-test

User (verbatim):

> And also make a skill called push nd test
> 1. Upload the bot.
> 2. Wait for the build to complete.
> 3. It will challenge the top 12 players, which we can play a ranked battle against.
>  To note we won't challenge unranked battles. We will only challenge ranked battles and we won't challenge the devs or people who cannot play a ranked battle and have that setting disabled. Then after those battles are over we'll also pull the ladder and analyze what we changed and how it affected our gameplay.
> Also a general thing to note is that sometimes when you try to upload, it fails and does not give any output. You can know that in less than 15 seconds. You don't need to buffer it for a lot of time and wait for its response. It will definitely tell you that it is uploaded in less than 15 seconds.
>
> It generally takes 5 to 6 minutes to build it on their side. That is how much time you will need to at least wait before sending the rank battles.
>
> And pushandtest should push to github aswell

Invoking this skill is the go-ahead for the upload, the GitHub push of the shipped branch, and the 12 ranked
challenges. Stop and ask only where a step
says so. Run from the repo root, on the commit to ship, with `env -u PYTHONPATH .venv/bin/python` for the scripts
(`ranked.py`, `compare.py` here; `pull.py`, `analyze.py` in `.claude/skills/ladder-pull/`).

## Steps

1. **Name and gate.** The name is `v<N+1>`, where N is the newest `version` in `GET /api/v1/submissions`, unless the
   user gives one. Version names are the ladder names and the git tags. If this commit hasn't passed
   `bots/ourbot/run_tests.sh`, run it and stop on a failure. `bots/ourbot` must be committed (submit.sh checks).
2. **Upload:** `PYTHONUNBUFFERED=1 timeout 25 tools/submit.sh <name> "<what changed>"`. Success prints
   `submitted <name> as <name> (processing)` within 15 s, then tags HEAD and pushes the tag. No such line within
   15 s means a silent failure. Don't wait longer: run `ranked.py build` once, which prints the newest upload. If
   `<name>` is missing, upload again. If it's there but untagged (the timeout cut submit.sh short), tag and push the
   tag by hand as submit.sh would. The limit is 12 uploads an hour. On 2026-10-07 the first try hung in three of
   four uploads (v34-v36), and the retry went through within 5 s each time.
   **Then push to GitHub:** `git fetch -q origin`. If `origin/<branch>` is an ancestor of HEAD (usually `main`),
   run `git push origin HEAD:<branch>`. submit.sh has already pushed the tag. Never force: if it isn't a
   fast-forward, tell the user and carry on with the test.
3. **Wait for the build:** `ranked.py build`, run in the foreground with a 10-minute tool timeout. It takes 5-6
   minutes. Exit 1 means the build failed: show the log tail and stop. v27 once failed on a server glitch, and the
   user chose to re-upload the same commit as v27b.
4. **Challenge:** `ranked.py targets`, keeping the list for the report, then `ranked.py send`. The script sends ranked
   only, to the top 12 by Elo, and skips us, dev teams, teams without a bot and teams with ranked off. 12 series of 5
   games is 60 games, the hourly limit. If the previous run's challenges went out less than an hour ago (the last
   `at` in its `challenges.json`), run `send` in the background after `sleep` until that time + 61 min, chained with
   `wait`. If it stops on a 429, tell the user and re-run `send` after the hour (it continues from
   `challenges.json`). If it stops on "no answer" or a 5xx, check `GET /api/v1/battles` for a series against that
   team before re-running: that challenge may have gone out. In v34's run a 502, and in v35's a 500, had created
   nothing, and the re-run sent the rest. A repeat batch against the same teams with the same version (the user
   asked for one on v36) needs its own record: `send --record challenges-2.json`, then
   `wait --record challenges-2.json`.
5. **Wait for the games:** `ranked.py wait` with `run_in_background`. It polls every 2 min and exits when every
   series is finished (in v33's run, 7 of 12 were done within 6 minutes).
6. **Pull and analyse:**
   - Run ladder-pull's `pull.py`, then `analyze.py`, for the new submission. Run `analyze.py` on the previous
     version's folder too if it has no `analysis/ladder-pull/summary.json`.
   - Run `compare.py ladder_replays/<old> ladder_replays/<new>` and save its output as
     `ladder_replays/<new>/analysis/push-and-test/compare.md`. It drops new games requested before `send` ran
     (`challenges.json` `active_at`), because the old bot may have played them. The headline table mixes in
     opponent strength, since the challenges go to the top 12. Read the **same-opponents** table instead.
   - Split the same-opponent W-L by end reason: elimination vs round limit. The two respond to different changes.
     At r500 the tiebreaks are, in order (`documentation/official/structure.md`): the longer queen (a dead queen is
     0), then the longest living dragon, then the total length. So also split round-limit games by which tiebreak
     decided them. In v33 the whole drop was in round-limit games.
   - **What changed:** `git log --first-parent --oneline <old tag>..<new tag>` and each change's spec in
     `bots/ourbot/docs/specs/`. For each change, take what its spec says should happen in a game and measure it
     from the replays (`tools.replayview.decode`), for example splits by round or deaths by team size. If it can't
     be seen in replays, say so: it needs the ladder re-run bench, and you ask before running that.
   - Write `ladder_replays/<new>/analysis/push-and-test/report.md`. It opens with the user's request verbatim, then
     covers what changed, the tables, the findings for each change, a recommendation, and the caveats: 60 games is
     a small sample, opponents update their bots, and map ratings are inherited. Give the user the headline in
     chat. Example: `ladder_replays/19232-v33/analysis/push-and-test/report.md`.

## Common mistakes

| Mistake | Instead |
|---|---|
| Waiting a minute or more on a silent upload | 15 s is enough: check the submissions list, then retry |
| Challenging while the build is still processing | The old bot would play them; `send` refuses until active |
| Re-sending after "no answer" without looking | Check `GET /api/v1/battles` first: it may be a double challenge |
| Reading map ratings as an A/B | A new version inherits the old one's ratings: a trend, not a test |
| Calling a 60-game swing a result | Give W-L with the sample size; compare on the same opponents |
