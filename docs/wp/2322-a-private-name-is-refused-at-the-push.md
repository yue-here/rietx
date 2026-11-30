# WP-2322 — a private name is refused at the push

Milestone: unscheduled · Status: 🔄 2026-11-30 — claimed by a ghostshift runner
Track: The repo's own process
Depends on: —
Priority: P2 2026-11-30 — the one leak class nothing flags: a name from unpublished data in a commit or PR text is public the moment it is pushed

## Goal

A Claude Code `PreToolUse` hook refuses a `git push` or a `gh` post whose new
text contains a term from a local private list. The list lives outside the
repository, so the repository names no private term.

## Context

The rule: names, file names and refined values from unpublished experiments
never go public (maintainer, 2026-11-30). Public means commits, files, PR and
issue text, the wheel and notifications. Until now the rule was prose in the
maintainer's memory, and a subagent never loads memory. On 2026-11-30 a
handover written by Claude let a rounded cell out. The maintainer approved a
hook "if it's lightweight" the same day.

- **Where the terms live.** `~/rietx-local-data/**/PRIVATE_TERMS.txt`, or under
  `$RIETX_LOCAL_DATA` where set (the local-only data root, `tests/local_data.py`).
  One term per line, `#` comment lines, case-insensitive substring match. Each
  dataset directory keeps its own list beside its data.
- **What is checked.** For `git push`: the messages and the added lines (file
  names included) of every commit that no remote ref has yet. For
  `gh pr create|edit|comment`, `gh issue create|edit|comment` and
  `gh release create`: the command text and any `--body-file`/`-F` file.
- **Refusal.** Exit 2 with the list's path and line number on stderr, never the
  term. An internal error fails open with exit 1, as `worktree_only.py` does.
- **Cost.** Stdlib only, about 40 lines. Every Bash call pays the Python start;
  a command that publishes nothing exits after one regex. With no list the
  hook must stay under 0.25 s, the SessionStart hook's bar.
- **Tier.** Workflow tooling. It adds no heuristic to the package and no row
  to `rietx._audit`.

## Non-goals

- Refined values. A number is not a substring a list can hold usefully, and
  the maintainer ruled a cell like the capillary one is not identifying.
- Scanning `main`'s history. The rule says never rewrite history for this.
- Commands run outside Claude Code. A person's own terminal push is theirs.

## Tasks

- [x] `.claude/hooks/private_terms.py`, registered in `.claude/settings.json` beside `no_top_level_cd.py`
- [ ] Tests on a synthetic term list in a temp dir: `tests/test_private_terms.py`
- [ ] Measure the cost with and without a list; seed the capillary list locally and confirm a dry push is refused
- [ ] Skill: none. The hook is for sessions changing the package; an agent driving rietx never pushes to it

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_private_terms.py
.venv/bin/python -m ruff check src tests examples
```

## References

—

## Handover log

- **2026-11-30** — created. No open WP owns a publication guard: the index's
  process rows cover claims, handovers and closed-WP writes, none of them
  the text a push carries.
