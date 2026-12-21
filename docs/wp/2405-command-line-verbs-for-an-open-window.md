# WP-2405 — command-line verbs for an open window

Milestone: agent-access · Status: ⬜
Depends on: — (starts when a person or an agent working without Python asks for a verb)
Priority: P4 2026-12-20 — was P3, a convenience the Python API covers; down a rung because nothing in it starts until someone asks

## Goal

A person or an agent without Python can list the rietx windows open on their machine, and do
whatever else the case that asked for this WP needs, from the command line.

## Context

**Source.** Row F of WP-2390 § Follow-ons, filed when WP-2390 closed (2026-12-20). Row F read:
"the command-line verbs accepted on 2026-11-06, such as listing the open windows", to start when
"a person or an agent that works without Python asks for one". The milestone is
[agent-access](../milestones/agent-access.md). No open WP owns it.

**The rulings.** Agent access was accepted in outline on 2026-11-06: Python attached to the live
session, a few command-line verbs, and a `propose` that a person accepts (WP-2390 § Context,
given in a session). Which verbs was never ruled.

**Why it waits.** WP-2390 § Settled by Claude: "no command-line verbs yet, kept as row F",
under DESIGN-RULES Rule 5, *Direction*: nothing is built before a case needs it. WP-2390's
trial was no evidence either way, because the paragraph the agents read shows Python alone. So
the first task is to record the case that asks.

**What exists** (read on `ac75008a5`). `rietx gui`, `rietx watch`, `rietx runs`, `rietx events`
and others in `src/rietx/cli.py`. `attach()` already lists the open windows from
`<state dir>/servers/` when it cannot choose one (`src/rietx/gui/attached.py`), so a listing verb
reads the same records.

**Open calls.** The verbs' names are public names with no standard term, so they go to the
maintainer (`docs/rulings.md`, the entry of 2026-11-23 and his confirmation of 2026-12-02). Which
verbs to build follows from the case.

### Inherited

- From WP-2409 (2026-12-20): `/api/version` now carries `watching`: `None` in a window a person
  works in, `"project"` or `"folder"` in a `rietx gui --watch` window. `attach()` takes a
  person's window first, a watched project only where nothing else matches, and never a watched
  folder of runs, and it lists each watch window as watching. A listing verb that reads the same
  records marks them the same way.

## Non-goals

- A second API. Milestone rule 2: the Python API is the interface. A verb wraps it and adds no
  behaviour the Python call lacks.
- The extension (WP-2404), the other route for a person without Python.

## Tasks

- [ ] Record the case: who asked, what they were doing, and which verb would have served.
- [ ] Bring the maintainer the verbs and their names.
- [ ] Build them over the Python calls, with `--help` text from `help.py` where a name needs one.
- [ ] Tests in a new file for the verbs, the manual's command-line page, and a skill row if an
      agent needs the verb.

## Acceptance

```sh
.venv/bin/python -m pytest -n auto --dist loadgroup tests/test_gui_attach.py tests/test_skill.py
```

## Handover log

- **2026-12-20** — created from WP-2390 § Follow-ons row F, by a ghostshift runner closing
  WP-2390. No open WP owns the command-line verbs. Next: wait for a case.
