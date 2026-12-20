# WP-2303 — A glob a caller passes that matches nothing says so

Milestone: unscheduled · Status: ✅ 2026-12-19 — a caller's glob that matches nothing warns, in the five verbs, `suggest`, a series' `carry` and the GUI's consoles; PRs #1885, #2069 and #2117; the console line's look ruled A by Yue on 2026-12-12
Track: What fires, and what stays silent
Depends on: — (2300 soft: it owns how a series declares a parameter fixed)

## Goal

`set_vary`, `hold`, `unhold`, `untie` and `tie_equal` warn when a pattern the caller passed
matches no parameter. A plan's globs stay silent. A call that matched rows but changed none,
such as a repeated `hold`, stays silent too.

## Context

**The rule.** [DESIGN § Rules](../DESIGN.md#rules), 4, amended 2026-11-23: "A pattern the
caller passed that matches nothing warns. A pattern skips the rows it cannot change without a
word when it changed others." Rule 5: a convention that lets a caller's likeliest mistake pass
in silence is a convention found wrong, and is changed everywhere in one change. The review is
[`2302-batch/plans.md`](2302-batch/plans.md), Plan 2 C.

**Today** (measured 2026-11-22 on `f9adf0e57`). `Refinement.set_vary("phases.0.cel.*")` and
`Refinement.hold("phases.0.cel.*")` both return `[]` with no warning. A literal path the model
lacks already raises with the nearest path (WP-1951). `set_vary` already warns when a request
changes nothing it named for a retired spelling or a declined row (issue #896); extend that
channel rather than adding one. `set_vary`'s docstring gives WP-1414's reason for the silence:
a plan's glob may reach a component the model does not declare. That reason holds for plans
only.

**Why the public verbs can warn without touching plans.** A stage reaches the table directly,
`table.set_vary(stage.turn_on, True)` in `_run_stage` (`refine.py:5206` at `f9adf0e57`), not
the public verb.

**Internal callers of the five public verbs**, each to be read before the warning lands
(found by the blind review, `f9adf0e57`): `gui/session.py:1867, 1870, 4210`,
`gui/textdoc.py:1318`, `report/layer2.py:1434`, `strategy/parameter_interval.py:277`,
`strategy/fraction_profile.py:216`, `strategy/magnetic.py:1369`, `sequential.py:1286`. A
caller whose glob may legitimately match nothing goes through the table, or passes the globs
it knows exist. The GUI's callers need the GUI's own message channel, since a GUI user never
sees a python warning.

**Matches nothing and changes nothing are different.** `hold`'s docstring returns `[]` on a
repeat call. Warn only when no entry matched any pattern the caller passed.

**In the probe** (2302-batch/plans.md), all three agents that implemented a `hold` kept the
empty glob silent, copying the toy's `set_vary` docstring, and no reviewer flagged it. New code
copies this convention, so it is fixed everywhere at once.

Tier: none. The warning reports a fact about the call.

## Non-goals

- What `set_vary(path, False)` means through a plan: WP-2300.
- Literal paths, which already raise.
- A plan's globs, which keep WP-1414's silence.

## Tasks

- [x] Read each internal caller above; route those that may match nothing through the table.
- [x] Warn on a caller's pattern that matches nothing, in the five verbs, through the
  existing `_set_vary_findings` channel; keep "matched, changed nothing" silent.
- [x] The GUI callers report the same fact in the GUI's message channel.
- [x] Count warnings the change adds to the fast suite before and after; each new one is either
  a real typo in a test (fix the test) or a caller to route.
- [x] Tests: each verb warns on an empty match, stays silent on a repeat and on a plan.
- [x] Skill: a trap row only if the skill describes these verbs as silent; else none.
- [x] The same warning on the two other surfaces that take a caller's fnmatch patterns:
  `Refinement.suggest(include=, exclude=)` and `refine_sequential(carry=)` (found by
  the 2026-11-28 review; Rule 5's change-everywhere clause).

## Acceptance

`hold("phases.0.cel.*")` warns naming the pattern. `hold` twice on one path returns `[]` and
does not warn. A default-plan fit emits no new warning.

```sh
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow" -W error::UserWarning -k "hold or vary or tie"
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

## References

- Russell, R. (2008), "How Do I Make This Hard to Misuse?", ozlabs.org/~rusty, 30 March.

## Handover log

- **2026-12-19** — closed (a ghostshift runner, close-only batch, PR #2380). Every task had
  landed, the maintainer ruled the console line's look on 2026-12-12, and PR #2117 merged
  that day. So nothing was left, and this close changes only the records. The narrative
  moved to the v1.15 record. The work shipped in 1.14.0, but the record of a release in
  flight is where a close lands.

  *Done.* Status set to ✅ and the `Priority:` line removed. The WP had no `### Inherited`
  section. `docs/wp/2303-screenshots/README.md` stays: it is the review page's text, and its
  pictures left the repository under WP-2377.

  *Next:* none. Two limits the 2026-12-09 entry left unbuilt on purpose stay as written
  there: the values-only GUI callers print nothing, and a series run judges its `carry`
  globs at the PUT rather than again at the run.

- **2026-12-12** — the maintainer's ruling recorded, and `main` merged in (a ghostshift
  runner; PR #2117). The maintainer (Yue), 2026-12-12, on the review page's question: "A".
  Option A, as built, stays: the console draws the `warning:` line in the muted ink, like a
  call's answer. Nothing in the code changes. The visual question is closed, and the PR is
  ready to merge.

  *Next:* merge PR #2117. Then the WP closes.

- **2026-12-12** — main merged in and the look question put on a review page (a ghostshift
  runner; PR #2117). The branch conflicted with `main`, so CI could not run. Two source
  conflicts: `GuiSession.series_put` keeps `main`'s new `held` setting and this branch's
  `warnings` answer, and `next/Series.test.ts` keeps both sides' new cases. The committed
  dist was rebuilt with `npm run build`, never hand-merged. The question of how the
  console draws the `warning:` line is now on the review page,
  `2303-screenshots/README.md`, with A (the `output` kind's muted ink, built) beside B (a
  `warning` kind in the warning ink, drawn by restyling the page in the browser, not on
  the branch). **It waits on Yue.** `main`'s new `held` globs come from the Series
  panel's ticked groups, never typed, so they need no empty-match judgement.
  - *Measured* (`[dev]` venv plus playwright, darwin/arm64, node v24.22.1), on the merged
    tree: vitest 1190 of 1190 in 77 files; svelte-check 520 files, 0 errors; ruff and
    `ruff format --check` clean; Vale 0 errors; `skill_caps`, `skill_surface`,
    `audit_delta`, `code_references --delta`, `rulebook_limits` and `reader_output --cap`
    all exit 0. At 6e2ac42e5, the fast suite with the browser files set apart: 17800 passed, 524 skipped, 31 xfailed. All 13 `tests/*_browser.py` files (CI runs none): 214 passed.

  *Next:* Yue answers the review page's question. If B, add `warning` to
  `next/console.ts:LINE_KINDS`, draw it in `next/Console.svelte` and rebuild the dist. Then
  the WP closes.

- **2026-12-09** — The GUI now says when a glob matched nothing. Before, the warning reached
  only the server's terminal, which a GUI user never sees. Now the Parameters panel's Apply
  and bulk Free/Fix, the classic page's Background and Model panels, and both pages' Series
  carry box print each sentence the verbs warned in the console, as a `warning: …` line
  under the calls. Every task is done. What is left is how the line looks, which is
  Yue's question (below). PR #2117.
  - *Done.* `PATCH /api/params` returns `warnings` beside `changed`: every `UserWarning`
    the verbs raised on the real run (`session._warned`), never the rehearsal's copy.
    So #896's retired-spelling and declined-row sentences and the vanished-hold sentence
    reach the console too. `PUT /api/series` judges a sent `carry` against the working
    model with `sequential._carry_findings`, the function the run calls, and returns
    `warnings`. A PUT without `carry` answers `[]`. `lib/py.ts:warned` writes the lines;
    on `/next` they are the `output` kind. One manual sentence in
    `reference/gui-power.md`.
  - *Not generalised, on purpose.* The values-only callers (both Interactive panels,
    `/next`'s Instrument dialog) send no pattern, so they print nothing; a vanished-hold
    sentence on their answers is dropped there and printed by the next Parameters Apply.
    The `.rxt` editor needed nothing: its parser already refuses a glob line that matches
    nothing (`textdoc._glob_row`). The series run itself still warns only on stderr;
    the PUT judged the same globs when they were typed. A model edit between the PUT and
    the run could make that judgement stale; the fix then is to judge again in the run
    route before the worker starts.
  - *Review* (`/code-review high --fix`): five findings fixed. The classic Series panel
    also has a carry box and dropped its answer's warnings; a lock now guards the
    module's `catch_warnings` blocks, since the server answers on threads; re-emitted
    non-UserWarnings keep python's once-per-location memory; the classic bulk Free/Fix
    echoed its call before the request landed (pre-existing, fixed since the function
    was rewritten); two docstrings. Declined: answering `null` rather than `[]` to a PUT
    without `carry`. The docstring states the empty list, and judging the stored carry
    on every PUT would repeat the warning each time a file is added.
  - *Settled* (blind `decision-check` agent, given the evidence without the picks; it
    read the built code too, so the check was not fully blind). (A) The answer carries
    every `UserWarning`, not only the empty-match sentence, on the class rule. Lean; the
    checker agreed and noted a vanished hold repeats its sentence on every Apply, which
    is true and cleared by an unhold. (B) The carry is judged at the PUT, not in the run
    or on every GET. Lean; agreed. (C) The callers that send a pattern print it. Clear;
    agreed. (D) The line reads `warning: …`, as the console's `refused: …` lines read,
    on Rule 5's convention clause. The first build wrote `UserWarning: …`, as Python
    prints it; the checker picked `warning:` and the change followed it.
  - *Question for Yue (visual).* On `/next` the line is drawn in the `output` kind, the
    muted style of a call's answer. A new `warning` kind with its own colour is the
    alternative. Screenshot of the whole window, the line at the console's foot:
    `~/.cache/ghostshift/rietx/wp-2303/shots/next-series-carry-window.png`. The classic
    page prints a plain line, like its `refused:` lines.
  - *Measured* (`.venv` with `[dev]` plus `playwright` 1.65.3, macOS arm64).
    Fast suite on the branch merged with `origin/main` (`202b57d9c`): 17550 passed,
    485 skipped, 31 xfailed, 0 failed. A base run was not made; the branch adds 3 python
    tests (2 in `test_gui_server.py`, 1 in `test_gui_series_browser.py`) and 5 vitest
    cases. Added-test times, one local run: 0.93 s, 0.27 s and 0.13 s.
    GUI: vitest 1181 passed (77 files); svelte-check 519 files, 0 errors. Every
    `tests/*_browser.py` file, run together under `-n 4`: 212 passed, 1 failed; the
    failure was `test_the_viewer_draws_the_structure_and_asks_for_no_plotly`, a blank
    WebGL picture under load, and the file alone then passed 8 of 8. `tests.reader_output`:
    unchanged (exit 0). Ruff clean.
  - *Gotchas.* With `playwright` installed the browser files join the fast suite, since
    they carry no `slow` mark, so its counts are not comparable with a plain `[dev]` venv.
  - Next: Yue's answer on the line's kind. If it is a new kind, add `warning` to
    `next/console.ts:LINE_KINDS`, draw it in `next/Console.svelte`, rebuild the dist and
    close the WP; if the `output` kind stands, close the WP as it is.

- **2026-12-07** — `Refinement.suggest` and a series' `carry` now warn on a pattern that
  matches no parameter, as the five glob verbs have since #1885. Before, a misspelt
  `include` scored nothing, a misspelt `exclude` let its candidates through, and a misspelt
  `carry` glob restarted the parameter from the starting model on every pattern, each with no
  word. A single string passed as `exclude` or `carry` is now one pattern; before, it was
  split into characters, and the `*` among them matched everything. What is left is the
  GUI channel. PR #2069.
  - *Done.* `_empty_match_findings` gained `literals=True` for these two surfaces, since
    neither raised on an unknown literal; a literal there takes the nearest-path hint the
    raising verbs give (`_path_hint`). `suggest` judges both lists against its
    `parameters()` rows before any work. A series judges `carry` once, at the top of `fit`,
    against both numberings (declared, as `_carry_into` matches, and twin-merged, as the
    hook runs), and leaves `vars.` patterns to the hook, as `_check_declaration` does. The
    pointer names `Refinement(structure, instrument).parameters()`, a call a series caller
    can make. Manual: one sentence in `reference/parameter-table.md`; the `vars.`
    exception is in `SequentialRefinement`'s docstring.
  - *Review* (`/code-review high`, applied by hand since the fast suite was running): six
    findings. Fixed: the nearest-path hint for a literal, both numberings, the pointer, the
    bare-string split (pre-existing, same class). Declined: the finding that `carry` should
    keep a plan's silence; a blind check settled it (below). The variable-glob finding led
    first to a leading-`*` skip, which the blind check reversed.
  - *Settled* (blind `decision-check` agent, given the evidence without the pick):
    (A) `carry` warns as the verbs do, not silent as plan globs are, on Rule 4's "a pattern
    the caller passed" and this WP's last task; the default `["*"]` always matches, so a
    clean fit is silent. (B) Only `vars.` patterns are skipped, on Rule 5's convention
    clause and `_check_declaration`'s precedent; the alternative, skipping any pattern with
    a `*` in its first segment, would have silenced `*.cel.*`. A variable reached only
    through `*B_site` now warns falsely; checking after the first pattern's hook is the
    fallback if a real case appears. (C) A bare string is one pattern, as `include`,
    `tie_equal`, `untie`, `set_vary` and the joint verbs take it.
  - *Measured* (`.venv` with `[dev]`, macOS arm64). Fast suite on `fb472ab13` (the last commit,
    `a8becdbe4`, landed mid-run and touched only `_carry_findings` and one test): 17314
    passed, 497 skipped, 31 xfailed, 2 failed. Both failures were the manual's
    50 000-character page cap, fixed by `4d0f07dfa`. None of the new sentences appeared
    in the run's warnings. A base run was not made; the branch adds 2 tests. Touched files
    on the final tree (`test_sequential.py`, `test_suggest.py`, `test_params_surface.py`,
    `test_joint_verbs.py`, `test_manual.py`): 450 passed. Added-test times not taken.
    `tests.reader_output`: unchanged (exit 0). Ruff clean. Vale 0 errors; none of its 306
    warnings on a line this entry's commits wrote.
  - *Gotchas.* `reference/series.md` sits 30 characters under the manual's page cap, and
    `parameter-table.md`'s built twin about 15 under it, so a sentence added to either
    needs a cut beside it.
    `test_carrying_every_entry_equals_carrying_the_refined_ones` passes the
    McCusker plan's `turn_on` globs as `carry`; it now drops the ones LaB6 cannot match,
    which carried nothing before either.
  - Next: the GUI channel. `PATCH /api/params` (`session._apply_param_arms`), `.rxt` apply
    (`textdoc.apply`) and the GUI's series run (`session.py`, `carry=setup.carry`) can catch
    these warnings and return them beside `changed`. The client already has a console channel,
    `say(kind, …)` with kinds `call`, `comment`, `output` and `refusal`; a new kind or a reuse
    is a visual question for Yue. That means a rebuilt dist and the GUI tests.

- **2026-12-03** — PR #1885 is brought up to date with `main` by a merge, and two warning
  sentences changed after a blind check. A pattern written with `[0]` now names the same
  pattern written with dots, when that pattern matches a parameter. `set_vary`'s sentence for a
  retired spelling now says "matches no parameter", as the other four verbs do. The GUI channel
  and the two sibling surfaces remain, as on 2026-11-28.
  - *Merge.* `origin/main` at `c3a95a054` merged clean through the `wpindex` driver, and
    `wp_index.py --check` passes. No caller of the five verbs is new on `main`: the internal
    callers are the ones read on 2026-11-28, plus message text in `io/projects/fullprof.py`
    and `params/vector.py`. #1885 had no review comments.
  - *Blind check.* A fresh subagent judged the new sentences against this WP's Goal and
    Rule 4's empty-match clause, without the implementer's verdict. It accepted all five verbs
    and the silent cases, and required the two wording changes above. Its optional change, a
    hint naming the segment where the pattern stopped matching, is not done: the constant
    pointer to `Refinement.parameters()` still names an action.
  - *Measured* (`.venv` with `[dev]`, macOS arm64). Fast suite on the merge (`7c0006026`):
    16671 passed, 480 skipped, 31 xfailed, 1 failed. The failure was
    `test_the_wp_index_is_the_generators_output`, because this entry's status date was
    edited while the suite ran; after `wp_index.py`, `test_docs_consistency.py` passed 62.
    The fast suite was not rerun on the wording commit; no test outside
    `test_params_surface.py` pins either sentence (grepped).
    The touched files on the final head (`test_params_surface.py`, `test_gui_background.py`,
    `test_gui_server.py`): 360 passed, +2 bracket tests. `tests.reader_output`: unchanged
    (exit 0). Ruff clean; Vale 0 errors, none of its warnings on a line this WP wrote.
  - Next: as on 2026-11-28, the GUI channel, then `suggest(include=, exclude=)` and
    `refine_sequential(carry=)`.

- **2026-11-28** — A misspelt glob passed to `set_vary`, `hold`, `unhold`, `untie` or
  `tie_equal` now warns, naming the pattern, where before it returned `[]` and the parameter
  went on refining. A pattern that matched rows and changed none, such as a repeated `hold`,
  stays silent, and a plan's globs keep WP-1414's silence because a stage never calls the
  verbs. `tie_equal` now also refuses a literal path the model lacks, as its four siblings
  already did; before, such a path dropped out of the group without a word. What is left is
  the GUI, where these warnings still reach only the server's stderr, and two other surfaces
  that take a caller's patterns. PR #1885.
  - *Done.* One helper, `refine._empty_match_findings`, builds the sentence for all five
    verbs; `set_vary` routes it through `_set_vary_findings` and skips a pattern that #896's
    retired-spelling or site-glob message already answered, so no pattern warns twice. Each
    verb warns after it commits, as `set_vary` did. "Matches nothing" is judged against the
    table's paths for every verb, never against the declared holds or ties, so a repeated
    `unhold` or `untie` matches and stays silent. A pattern with `[` is told that brackets are
    a character set. Manual: `reference/parameter-table.md`.
  - *Internal callers read* (task 1): `layer2.py`, `parameter_interval.py`,
    `fraction_profile.py` and `topas_ties.py` pass literal paths; `magnetic.py` passes
    `phases.*.cell.*`, which always matches; `sequential.py` calls none of the five (its matches are docstring examples). None
    needed routing through the table. The GUI's `PATCH /api/params` and `.rxt` apply pass the
    user's own globs, so the warning is right there and only its channel is missing.
  - *Measured* (`.venv` with `[dev]`, macOS arm64). Fast suite before the review fixes,
    warnings shown: 15936 passed, 467 skipped, 30 xfailed. The new sentence appeared twice,
    both in GUI tests passing an empty pattern on purpose
    (`test_a_pending_glob_hold_is_held_as_the_hold_verb_resolves_it`,
    `test_a_bulk_glob_is_one_round_trip_and_one_history_node`); both now assert it. Net +10
    tests by construction (11 added, one silent case moved to the warning list); a base run
    was not made, so the count check rests on that. Touched files after the review: 351
    passed. `tests.reader_output`: unchanged. Added-test times were not taken with a junit
    file; `test_params_surface.py` whole ran 130 tests in 6.9 s.
  - *Acceptance gotcha.* The WP's `-W error::UserWarning -k "hold or vary or tie"` selection
    cannot pass on `main` either: `test_magnetic_group_symmetry.py` errors at collection
    (pytest's `PytestRemovedIn10Warning` for a generator passed to `parametrize`, a
    `UserWarning` subclass), and `test_an_extension_releases_a_hold_no_row_shows` trips
    `_apply_holds`' existing vanished-hold warning. Measured on an `origin/main` snapshot
    (`300853e90`). The selection otherwise ran 1042 passed with none of this WP's warnings.
  - *Review* (`/code-review high --fix`): four nits fixed (shared retired-spelling clause, the
    bracket sentence, `tie_equal`'s own manual sentence, two docstrings calling the hold verb
    silent); one sibling filed as the new last task. Generality judge not dispatched:
    `_audit.py` is untouched and the warning reports a fact about the call (tier none).
  - *Overlap.* No file overlaps open PR #1881 (`strategy/staged.py`, `lm.py`).
  - Next: (1) the GUI channel: `_apply_param_arms` and `textdoc.apply` could catch the verbs'
    warnings and return them beside `changed`, and the client must show them, which means a
    rebuilt dist; (2) `suggest(include=, exclude=)` and `refine_sequential(carry=)` through
    `_empty_match_findings`.

- **2026-11-23** — created from the API review (2302-batch/plans.md). No open WP owns the
  glob verbs' silence: WP-2300 owns how a series declares a parameter, and WP-1435's hold is
  closed. Next: read the internal callers.
