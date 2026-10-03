# .claude: what gets committed

Request (verbatim):

> in the meanwhile commit or gitignore other changes as well like.claude skills maps ladder_replays and yeah if some of these need a rule that what should be commited js add a claude.md file in the folder with that so it isnt done manually again

- Commit project skills: `.claude/skills/<name>/` with its `SKILL.md` and any scripts it runs. Commit a skill
  once it has a SKILL.md and works; not a half-written one.
- Never commit Claude Code's local state: `.claude/worktrees/`, `.claude/scheduled_tasks.lock`,
  `.claude/settings.local.json` (all git-ignored). Shared settings go in `.claude/settings.json`.
- Skill scripts read secrets (BC_API_KEY) from the environment or the git-ignored root `.env`, never from
  a committed file.
