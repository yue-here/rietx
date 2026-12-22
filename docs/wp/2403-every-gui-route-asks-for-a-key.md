# WP-2403 — every GUI route asks for a key

Milestone: agent-access · Status: 🔄 2026-12-22 — claimed by @yue-here
Depends on: —
Priority: P2 2026-12-20 — a piece the milestone was opened for (piece 5); `attach` keeps its provisional mark until it lands, and the extension (WP-2404) waits on it

## Goal

Only the person's own page and their own programs can call the window's server. One check in
front of every route asks for a key, which the page carries from its own address and a script
reads from the private record `attach()` already uses.

## Context

**Source.** Row D of WP-2390 § Follow-ons, filed when WP-2390 closed (2026-12-20). Row D read:
"one check in front of every route: a token from the private record, carried by the page's own
address". The milestone is [agent-access](../milestones/agent-access.md), piece 5, "A door with
a key": "`attach` loses its provisional mark only after it". No open WP owns the server's access
check.

**What the server does today** (read on `ac75008a5`).

- It listens on 127.0.0.1 and asks for no key.
- `_origin_ok` in `src/rietx/gui/server.py` refuses a request whose `Host`, `Origin` or `Referer`
  is not a local name. That stops a web page and DNS rebinding (a hostile site's name made to
  point at this machine).
- Any program on the machine, under any account, may call every route (WP-2390 § The facts).
- `rietx gui` writes `<state dir>/servers/<pid>.json` (`src/rietx/gui/attached.py`, opened with
  mode `0o600`). On Windows Python applies only the read-only bit of that mode, so the record's
  privacy there is unchecked. Measure it before relying on it.

**Why one check.** WP-2390 § Settled by Claude kept the new routes keyless: "they reach nothing
the open routes do not; Rule 5, a convention is changed everywhere at once". DESIGN-RULES Rule 5,
*Convention*, says a convention found wrong is changed everywhere in one change. So every route
gains the key in one change, behind one check.

**Practice to read first.** Jupyter Server's token in the opened URL, then a cookie; VS Code's
and other local servers' connection tokens. Record the survey in `docs/practice.md`.

**Open calls.** These go through the decision funnel (`docs/rulings.md`) when built:

- What a request without the key meets, and in what words. The page a person meets is ruled
  below.
- Whether the key survives a restart. One that does would spare a person the paste each time.
- What `rietx watch` and `rietx compare`, the other two local servers, do. Rule 5 asks whether
  the same convention covers them.

**Ruled by Yue, 2026-12-22** ("3. a", his answer to a brief of three options): the bare
address without a key shows a short page. The page says to use the link that `rietx gui`
printed, or to paste the key. A cookie then remembers the key, so the bare address works in
that browser until the key changes. Jupyter Server does the same. The options he passed over:
the bare address opens the GUI as today, which hands the key to any program that asks for the
page; or no key is built. The first would leave the key guarding nothing, by reasoning from the
design and not by a test. Nothing else is in this WP's way.

**Tier.** No fit threshold. The key's length and source are security practice, cited from the
survey.

## Non-goals

- Access from another machine. The milestone puts it out of scope.
- The extension (WP-2404), which uses the key.
- Accounts, sign-in, or anything that leaves the machine. Milestone rule 5: nobody signs in to
  Anthropic through the app.

## Tasks

- [ ] Survey, into `docs/practice.md`.
- [ ] Measure who can read the private record on macOS, Linux and Windows.
- [ ] The key: written to the private record at start, carried by the page's address, checked
      once in front of every route.
- [ ] The page a keyless browser meets, and the cookie that remembers the key (ruled
      2026-12-22, § Context). It is a new screen, so its look is Yue's.
- [ ] `attach()` reads it. `attach` loses its provisional mark in the manual and the skill.
- [ ] Tests: each route refuses a request without the key, by a walk over the route table, so a
      new route cannot skip it. The page and `attach()` still work.
- [ ] The manual's Power page, and the skill's paragraph on an open window (§ 9d.11).

## Acceptance

```sh
.venv/bin/python -m pytest -n auto --dist loadgroup tests/test_gui_server.py tests/test_gui_attach.py tests/test_gui_manual.py tests/test_skill.py
```

A request without the key to any route in the table is refused. The browser tests still pass
with the page's own key.

## Handover log

- **2026-12-22** — the one call this WP sent to Yue is ruled, so it can be built to the end
  (a ghostshift runner, docs only, PR #2461). A person who types the bare address without the key
  meets a short page that says to use the printed link or paste the key, and a cookie
  remembers it. § Context holds the ruling and the options he passed over; the open-call
  bullet is replaced and a task added. Next: the survey, then the private record's
  permissions.

- **2026-12-20** — created from WP-2390 § Follow-ons row D, by a ghostshift runner closing
  WP-2390. No open WP owns the server's access check. Next: the survey.
