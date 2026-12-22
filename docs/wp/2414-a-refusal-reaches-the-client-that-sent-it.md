# WP-2414 — a refusal reaches the client that sent it

Milestone: unscheduled · Status: 🔄 2026-12-22 — the three local servers close in stages; the PR is open
Track: What fires, and what stays silent
Depends on: —

## Goal

A client of `rietx gui`, `rietx watch` or `rietx compare` reads the answer the server wrote, whether
or not the server read the request's body first. A client that leaves early prints nothing in the
terminal.

## Context

**Source.** `tests/test_gui_watching.py::test_every_route_that_writes_is_refused_and_the_rest_write_nothing`
fails on plain `main` on the Windows desktop, alone, with WinError 10053 (a review of other PRs,
2026-12-22). WP-2385 and WP-2397 each met one such failure and read it as load.

**The defect.** Some requests are answered before their body is read: a path with no route, a page on
another site, a route only the person may use, a route `rietx gui --watch` refuses, a method no
server has, an upload over `MAX_UPLOAD_BYTES`. The socket was then closed with the body unread or
still on its way. TCP answers unread bytes with a reset, and on Windows a reset throws away the
answer the client has not read yet.

**Practice.** RFC 9112 § 9.6 describes it: close the write side, read until the client closes, then
close. nginx calls it a lingering close, on by default, with 5 s without a byte and 30 s in all
(`lingering_timeout`, `lingering_time`; docs read 2026-12-22). Python's `http.server` does only the
first half.

**The seam.** `src/rietx/_http.py`, a mixin the three handlers share. A test finds every
`HTTPRequestHandler` subclass in the package and fails on one without it.

## Non-goals

The seed-16 collinearity test on Windows, which is WP-2385's task and Mike's call. This WP's
measurement of it is in WP-1419's `### Inherited`.

## Tasks

- [x] The cause measured on unchanged `main`, by a socket client and in chromium
- [x] `LingeringClose` in the three servers
- [x] A client that left is passed over on Windows as on POSIX
- [x] Tests (`tests/test_http_close.py`) — no refinement is touched, so no PNG
- [x] Skill: none — `attach()`'s refusals now arrive with the words the skill already describes

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_http_close.py tests/test_gui_watching.py
```

Both pass on Windows, and the first fails there with the mixin taken out.

## References

- RFC 9112 (2022), *HTTP/1.1*, § 9.6 Tear-down.
- nginx, `ngx_http_core_module`: `lingering_close`, `lingering_time`, `lingering_timeout`.

## Handover log

- **2026-12-22** — Filed and claimed. No open WP owned the servers' close: WP-2385 owns this machine's
  workflow, and its file is in PR #2447.
