# WP-2404 — the Claude Desktop extension

Milestone: agent-access · Status: ⬜
Depends on: 2403 (the key); 2398, on draft PR #2413 (the window shows the offer); 2402 soft (which agent proposed)
Priority: P3 2026-12-20 — was P2, the milestone's last piece; down a rung until WP-2403 and WP-2398 ship

## Goal

A person who does not use Python asks Claude in Claude Desktop to look at the project they have
open, and Claude's work reaches their window as a proposal. A coding agent doing a Python task
with the extension installed does not call it.

## Context

**Source.** Row E of WP-2390 § Follow-ons, filed when WP-2390 closed (2026-12-20). Row E read:
"the Claude Desktop extension. Accepted when session 5 of the milestone holds: an agent doing a
Python task in the desktop app's Code tab, extension installed, does not call it. Headless runs
gave 0 calls in 5 with the present wording; the Code tab is untested. Windows is untested too".
The milestone is [agent-access](../milestones/agent-access.md), piece 6. No open WP owns it.

**The rulings.**

- Milestone rule 6. The extension is the one exception to having no MCP server (2026-10-18,
  [DESIGN.md](../DESIGN.md)). The maintainer allowed it on 2026-12-19, "this mcp is allowed",
  answering a description of it as "a small add-on for people who don't use Python, and it lets
  Claude press a few buttons in the rietx window they have open".
- His condition of 2026-11-06 holds: an agent running the Python API must not be drawn into
  using the extension.
- Milestone rule 5: the app hosts no model, and nobody signs in to Anthropic through it.

**The maintainer's call, still open.** The milestone record, § The panel, "The Claude Desktop
user": "One choice is open until piece 6 is built, and it is the maintainer's. The extension
presses a few buttons in the window, as he allowed. Or it runs Python through the app's own
interpreter, as Blender's connector does inside Blender. The second is wider than what he
allowed." This WP brings him that call before building. It does not pre-decide it.

**Facts the record holds.** Claude's own sandbox runs on Anthropic's servers and cannot reach a
server on the person's machine (Cowork safety, read 2026-12-19). The extension runs on that
machine. Nothing pushes into a Desktop chat, so Claude learns of a note when it next calls a
tool.

**Why it comes last.** It uses the key (WP-2403). Its user has no terminal, so it depends on
the window showing the offer (WP-2392, shipped, and WP-2398's panel). Naming which agent proposed
(WP-2402) helps that user and is a preferred order only.

**Practice to read first.** The current Claude Desktop extension format and its manifest, and
how other scientific programs ship one. Agent tooling moves fast, so read the docs at the time
of building and date what was read.

### Inherited

- From WP-2403 (2026-12-22, PR #2489): every route asks for the window's key. `attach()` finds and
  carries it, so an extension that goes through Python needs nothing. One that starts its own
  window reads the key off `url` in the `--machine` line, and sends it as
  `Authorization: Bearer <key>`. A page of its own cannot call the routes, since a request from
  another origin is refused.

## Non-goals

- An MCP server for coding agents. Ruled out on 2026-10-18; they keep the Python API.
- A model inside the app, or a chat in the window (milestone rule 5).
- The desktop app itself.

## Tasks

- [ ] Read the extension format and its install path on macOS and Windows, dated.
- [ ] Bring the maintainer the open call (buttons, or Python through the app's interpreter) as a
      brief, with a sketch of each one's tools. Record his ruling.
- [ ] Build the extension as ruled, using the key of WP-2403.
- [ ] Trial, milestone session 5: a person with no Python completes session 2 through Claude
      Desktop, on a public example.
- [ ] Trial, the condition: an agent doing a Python task in the desktop app's Code tab, with the
      extension installed, does not call it. Five runs at least, on macOS and on Windows.
- [ ] The manual: a page for the person without Python.

## Acceptance

Milestone session 5 holds, as its row states, with the two trials' counts recorded here.

```sh
.venv/bin/python -m pytest -n auto --dist loadgroup tests/test_gui_attach.py tests/test_gui_manual.py
```

## Handover log

- **2026-12-20** — created from WP-2390 § Follow-ons row E, by a ghostshift runner closing
  WP-2390. No open WP owns the extension. The choice between buttons and Python through the
  app's interpreter is the maintainer's and was not settled. Next: once WP-2403 and WP-2398
  ship, the first task.
