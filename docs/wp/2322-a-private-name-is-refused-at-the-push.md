# WP-2322 — a private name is refused at the push

Milestone: unscheduled · Status: ✅ 2026-11-30 — the hook refuses a push or gh post carrying a listed term
Track: The repo's own process
Depends on: —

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
- **What is checked.** For `git push`: the messages, file names and added
  lines of every commit that no remote ref has yet, merge resolutions
  included. For the `gh` verbs that write (`pr create|edit|comment|review|merge|close`,
  `issue create|edit|comment|close`, `release create|edit`, `api`): the command
  text and any `--body-file`/`--notes-file`/`-F` file.
- **Refusal.** Exit 2 with the list's path and line number on stderr, never the
  term. An internal error fails open with exit 1, as `worktree_only.py` does.
- **Cost.** Stdlib only, about 40 lines asked for, 98 with its docstring
  delivered. Every Bash call pays the Python start;
  a command that publishes nothing exits after one regex. With no list the
  hook must stay under 0.25 s, the SessionStart hook's bar.
- **Tier.** Workflow tooling. It adds no heuristic to the package and no row
  to `rietx._audit`.

## Non-goals

- Refined values. A number is not a substring a list can hold usefully, and
  the maintainer ruled a cell like the capillary one is not identifying.
- Scanning `main`'s history. The rule says never rewrite history for this.
- Commands run outside Claude Code. A person's own terminal push is theirs.
- A push of a ref other than HEAD's history, and a pushed tag's message. This
  project pushes `HEAD`, never a typed name, and parsing refspecs tripled the
  hook in review.

## Tasks

- [x] `.claude/hooks/private_terms.py`, registered in `.claude/settings.json` beside `no_top_level_cd.py`
- [x] Tests on a synthetic term list in a temp dir: `tests/test_private_terms.py`
- [x] Measure the cost with and without a list; seed the capillary list locally and confirm a dry push is refused
- [x] Skill: none. The hook is for sessions changing the package; an agent driving rietx never pushes to it

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_private_terms.py
.venv/bin/python -m ruff check src tests examples
```

## References

—

## Handover log

- **2026-11-30** — closed, PR #1915. A Claude Code session can no longer push
  a commit, or post a PR, issue or release text, that names a term from a
  private list. Each list sits beside its data under the local-only data
  root, so the repository holds none of the names it guards. A refusal says
  which list and line matched and never prints the term. With no list on a
  machine the hook costs about 30 ms a Bash call and refuses nothing. The
  capillary series' list was seeded locally (11 terms, outside the repo), and
  a throwaway commit carrying one of them was refused.

  *Done.* `.claude/hooks/private_terms.py` (98 lines with its docstring),
  registered on Bash beside `no_top_level_cd.py`; 23 tests on a synthetic
  list in `tests/test_private_terms.py`. The capillary list holds the model
  formula names, the private analysis repository's name and the five data
  file stems. It leaves out the cell, which was ruled not identifying. It
  also leaves out one common formula that public files here already name.

  *Review.* `/code-review high --fix` found nine gaps and wrote a 154-line
  fix. Seven were taken in a compact form: undecodable bytes and a BOM, a
  failed git call announced rather than read as clean, renames and empty
  files by name, merge resolutions (`--cc`), git global options before
  `push`, quoted and `~` body-file paths with `--notes-file` and
  `-F field=@file`, and the remaining `gh` verbs that write. Declined: refspec
  and tag parsing, which made most of the growth. The Non-goals name the gap.
  Also not covered, from the review: `gh gist create`, and base64 contents
  sent through `gh api`.

  *Measured* (`/usr/bin/python3` 3.9.6 as the hook runs, darwin/arm64,
  20 calls each, after the suite finished): a command that publishes nothing
  27.6 ms median; a `gh` post with no list 29.0 ms; a push with no list
  36.0 ms; a `gh` post with lists 44.2 ms; a push with lists 85.4 ms (max
  111 ms). Under the fast suite's load the same rows ran 93-190 ms median,
  245 ms worst. Dry push on a throwaway branch: exit 2, stderr names no term,
  branch deleted. Fast suite (`.venv` `[dev]`, darwin/arm64, run beside a
  GSAS-II benchmark through the shared lock): 16099 passed, 468 skipped,
  30 xfailed. That run collected the first, 10-test version of the new file;
  the final 23 tests and the tree-wide meta-tests (`test_portability`,
  `test_docs_consistency`) ran again on the final tree: 95 passed, 1 skipped.
  The added tests took 3.36 s in the fast run's junit. Full suite not run:
  the change cannot move a measured number. Lint: ruff and vale as CI runs
  them, clean.

  *For the maintainer.* The memory note on unpublished data can now point at
  this hook and at the list format. A new dataset's names go in a
  `PRIVATE_TERMS.txt` beside it. Next: none for this WP.
- **2026-11-30** — created. No open WP owns a publication guard: the index's
  process rows cover claims, handovers and closed-WP writes, none of them
  the text a push carries.
