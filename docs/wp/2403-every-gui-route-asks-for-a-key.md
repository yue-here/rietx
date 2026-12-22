# WP-2403 — every GUI route asks for a key

Milestone: agent-access · Status: 🔄 2026-12-22 — built in PR #2489; waits on Yue for the page's look and for whether `rietx watch` and `rietx compare` ask for a key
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

**Settled by Claude, 2026-12-22**, on the survey (`docs/practice.md` § The key to a local
server) and a blind check by the `decision-check` agent, which agreed on the first three.

- *A request without the key* is refused 403 with the code `KEY_REQUIRED`, on every route and
  static file, and the words name the printed link and `attach()`. The ruled page is the
  answer at the window's own address. Passed over: serving the static files to anyone.
- *The key does not survive a restart.* Jupyter and marimo make a new one each time, and
  `rietx gui` opens the window itself, so a paste is rare. Passed over: VS Code's stored key.
- *A request whose page comes from another port is refused*, marimo's check, since a browser
  sends the cookie to every port.
- *The clean address* comes from a page that replaces its own address, and the cookie is
  `SameSite=Strict`, as the task's brief asked. The checker preferred a redirect with a `Lax`
  cookie, because a later link from another site must open the window. The page asks once more
  from its own origin, which meets that. A browser test clicks both links.
- *The browser that `rietx gui` starts* is given an address that works once, because Linux
  shows a command line to every account. Passed over: Jupyter's redirect file, which a
  browser installed as an Ubuntu snap cannot read. What is left: a program that watches every
  new process could use that address first, and then the person's window asks for its key.

**Open, for Yue: do `rietx watch` and `rietx compare` ask for a key too?** The blind check sent
this one to him, because it widens his ruling and changes what each server does for every user.
Claude's lean is yes, for all three, on DESIGN-RULES Rule 5 (*Convention*). `gui/access.py` holds
the key and the page, so a yes reuses them. Two repairs stand either way. The watcher's `open`
button no longer passes the GUI's key on, so the copy's window opens its own tab. And the
watcher served any file under the folder it scans to any program: started in the home folder it
served `~/.rietx/servers/`, measured on `d3ee6cddd`. It now serves the files a listed run holds
and nothing else. What a no would leave: the watcher's reading routes check neither `Host` nor
a key, so any program can read the runs, and a hostile web page could by DNS rebinding.

**Who can read the private record**, measured. macOS: the folder is `0700` and the record
`0600`. Linux: `tests/test_gui_attach.py` asserts `0600`, and CI runs it there. Windows: the
folder is now made with mode `0o700`, which Python 3.12.4 and later turn into an access list for
the owner, administrators and the system. `tests/test_gui_access.py` reads that list with
`icacls`, and only the nightly Windows job runs it, so it is not yet seen to pass. Earlier
Pythons keep the list of the home folder.

**Tier.** No fit threshold. The key's length and source are security practice, cited from the
survey.

## Non-goals

- Access from another machine. The milestone puts it out of scope.
- The extension (WP-2404), which uses the key.
- Accounts, sign-in, or anything that leaves the machine. Milestone rule 5: nobody signs in to
  Anthropic through the app.

## Tasks

- [x] Survey, into `docs/practice.md`.
- [x] Measure who can read the private record on macOS, Linux and Windows.
- [x] The key: written to the private record at start, carried by the page's address, checked
      once in front of every route.
- [x] The page a keyless browser meets, and the cookie that remembers the key (ruled
      2026-12-22, § Context). It is a new screen, so its look is Yue's.
- [x] `attach()` reads it. `attach` loses its provisional mark in the manual and the skill.
- [x] Tests: each route refuses a request without the key, by a walk over the route table, so a
      new route cannot skip it. The page and `attach()` still work.
- [x] The manual's Power page, and the skill's paragraph on an open window (§ 9d.11).

- [ ] If Yue says yes: `rietx watch` and `rietx compare` behind the same check (§ Context,
      *Open, for Yue*).

## Acceptance

```sh
.venv/bin/python -m pytest -n auto --dist loadgroup tests/test_gui_server.py tests/test_gui_attach.py tests/test_gui_manual.py tests/test_skill.py
```

A request without the key to any route in the table is refused. The browser tests still pass
with the page's own key.

## Handover log

- **2026-12-22** (second entry) — a program under another account on the same computer can no
  longer open a person's window or change their project. Each start of `rietx gui` makes a key.
  The person's browser gets it from the printed link and remembers it, and a script gets it from
  `attach()`. A browser without it meets a page to paste it into. Building it found that
  `rietx watch` served any file under the folder it was started in, which is repaired. PR #2489
  (a ghostshift runner). It waits on two answers from Yue.

  *Done.* `src/rietx/gui/access.py` holds the key, the cookie and the page, and
  `gui/server.py::_dispatch` asks before every route. The tests walk the route table. The calls
  settled are in § Context.

  *Measured*, macOS arm64, Python 3.12, `[dev]` plus playwright: the fast suite on `60f1d3964` (main as
  of that merge) gave 19765 passed, 580 skipped, 31 xfailed in 17:40. Main then moved again, and
  the merge after it ran the acceptance command, the GUI and watcher tests and the lint steps;
  CI runs the whole fast suite there. Every `tests/*_browser.py`, before the merges: 342 passed,
  10 skipped (tooltips, for browsers not installed here) and 1 error in a test's own teardown,
  fixed since. The three browser files main or the fix touched pass on the last tree. The GUI's
  vitest: 1255 passed; svelte-check: no errors. The branch adds 16 tests (17 cases). One is a new
  skip off Windows, and the 5 browser ones skip in CI. The 15 that ran cost 22 s, one run on this
  Mac; the slowest is 4.2 s.

  *Review* (`/code-review high`): seven findings, all fixed. Two were tests this branch had
  broken. `attach()` sent a key to the port another computer's record named, so on a shared home
  folder another account could have received it. A browser that waits for its page blocked the
  server, because the tab was opened first. The watcher's `open` left a reader in another browser
  with no way in, so its terminal prints the link. The narrowed file service still served
  everything when the scanned folder was itself a run. A page on another port could send a plain
  `GET` with the cookie, which `Sec-Fetch-Site` now stops.

  *Gotchas.* A test's page opens `httpd.link`, and tabs that visit two windows share one browser
  context. `rietx-review` is a public repository. The Windows access list is read by the nightly
  job alone, so look at its next run.

  *Generality:* no row of the audit table changed, and no heuristic about a fit was added.

  Next: (1) Yue looks at the page, [615224f1e](https://github.com/yue-here/rietx-review/blob/615224f1ea4affd56e056eb7103b11f7ee026086/2403/README.md);
  (2) Yue answers whether the watcher and the comparison page ask for a key; (3) a yes is the
  last task above, in a PR of its own; a no closes this WP.

- **2026-12-22** — the one call this WP sent to Yue is ruled, so it can be built to the end
  (a ghostshift runner, docs only, PR #2461). A person who types the bare address without the key
  meets a short page that says to use the printed link or paste the key, and a cookie
  remembers it. § Context holds the ruling and the options he passed over; the open-call
  bullet is replaced and a task added. Next: the survey, then the private record's
  permissions.

- **2026-12-20** — created from WP-2390 § Follow-ons row D, by a ghostshift runner closing
  WP-2390. No open WP owns the server's access check. Next: the survey.
