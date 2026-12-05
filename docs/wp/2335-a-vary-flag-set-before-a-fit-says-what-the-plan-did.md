# WP-2335 — A vary flag set before a fit says what the plan did with it

Milestone: unscheduled · Status: 🔄 2026-12-05 — ruled D; built, in review
Depends on: —
Priority: P2 2026-12-05 — was P3: measured, the trap moves NAC's cell 9 esd with nothing fired

## Goal

Measure which calls still read a vary flag a caller set before a fit, then decide how the
single fit answers `Refinement.set_vary(path, False)` followed by `fit()`, which today
refines the path again without a word.

## Context

From the API review of 2026-11-23 (WP-2302's batch, `2302-batch/plans.md`), carried by
WP-2300 and moved here at its close. On the NAC example (`f9adf0e57`),
`Refinement.set_vary("instrument.zero_shift", False)` and then `fit()` refines zero shift
again, with no warning and no diagnostic, because a plan starts every fit from nothing free
(WP-1208). DESIGN Rule 4 says a literal the call cannot honour raises before any work, and
Rule 5 that a convention letting the likeliest mistake pass in silence is found wrong.

Three fixes were weighed in WP-2302 and none taken: a diagnostic when a plan re-frees a
path the caller fixed (withdrawn: it needs state outside the models, and no `set_vary` node
is recorded before the first fit); making `set_vary(..., False)` a hold (changes the verb
for every user, a trigger for the maintainer); splitting the verb into two named verbs
(renames the top-level surface, also his). WP-2300 built the series' and the joint fit's
answer, `declare=rx.Declaration(held=[...])`, which is a hold, so a fit over several
patterns no longer needs `vary=False` at all. The single fit's verb is still the trap.

## Tasks

- [x] Measure: list the calls that read a vary flag a caller set before a fit (a plan's
      `turn_on`, `refit`, `fit(plan=None)`, `run_stage`), and on which a flag survives.
      `2335-measure/measure.py`, output `measure.txt`; numbers in the 2026-12-05 entry.
- [x] Bring the decision to the maintainer with the measurement, under his trigger "changes
      what a default does for every user", unless the measurement shows a fix that changes
      no default. Brought 2026-12-05: no fix changes no default (entry below).
- [x] Build the fix the maintainer picks, with a test that makes the misuse call on NAC.
      Option D (§ Rulings); `tests/test_params_surface.py`'s WP-2335 block.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_params_surface.py
```

## Rulings

- **2026-12-05, Yue**, on the four options of the 2026-12-05 entry, verbatim: "2335: This
  is important. Consider also what agents would expect when running this. You're absolutely
  right that if something is fixed by a user, a human or a machine, they wouldn't expect it
  to be later freed." Read as D — settled by Claude on his words; alternative C (refuse
  before work). A parameter the caller fixes, a person through the GUI's untick or a script,
  or an agent, stays fixed through any plan, as a cleared refine flag does in GSAS-II, a
  codeword in FullProf and a `!` in TOPAS; a plan frees only what nobody fixed.

## Handover log

- **2026-12-05** — measured (a ghostshift runner, branch `wp2335-set-vary-measure`, no PR:
  the fix waits on the maintainer). `docs/wp/2335-measure/measure.py` on NAC 11-BM
  (`tests/data/11BM_NAC.fxye`, 2-24°), arm64 macOS, worktree venv; output in `measure.txt`.
  - **What each call does with `set_vary(P, False)` set before it** (P =
    `instrument.zero_shift`):

    | Call | P stays fixed? | What the caller is told |
    |---|---|---|
    | `fit()`, default plan | no, its `zero` stage frees it: −0.000242(71)° | nothing: no warning, no diagnostic, `summary()` silent, `parameters()` reads `vary=True` |
    | `fit()` again on the converged model (WP-2224's one-stage re-fit) | no, `warm_refit` frees it | nothing |
    | `run_stage`, `turn_on` not matching P | yes | — |
    | `run_stage`, `turn_on=["instrument.*"]` | no | nothing |
    | `fit(plan=None)` | — | `AttributeError: 'NoneType' object has no attribute 'stages'` |
    | `hold(P)` then `fit()` | yes | `HOLD_BLOCKED_PLAN`, `StageResult.blocked_by_hold` |

  - **What it costs.** Holding P at 0 against letting the plan refine it moves cell a from
    10.251394(20) to 10.251212(57) Å, 9 esd of the held fit. That is the size of a silent
    change to a number a user quotes.
  - **How many presets undo it.** On NAC, 6 of the 8 rietveld presets free P, and
    `profile_only` and `pawley_default` free it under Le Bail and Pawley; only
    `lab_sample_refine` and `magnetic_width` do not. Each preset frees 7-30 of the 44
    refinable entries, so a `set_vary(path, True)` on any of the other 14-37 is dropped.
  - **The other direction is the same trap.** `set_vary("phases.*.atoms.*.biso", True)` then
    `fit(plan="profile_only")` refines no biso, with nothing said (WP-1208's own case). The
    GUI's plan panel lists such paths as `set_aside`; the python API says nothing.
  - **Flags on the models are dropped too.** `Instrument.zero_shift.vary=False` (as
    `load_instrument_profile` and the TOPAS, GSAS and GSAS-II project readers leave a fixed
    parameter, and as `topas_ties.apply_ties` declares a file's `!`) is refined by `fit()`.
    A file's refine flags therefore survive only `run_stage`.
  - **Who writes `set_vary(..., False)` on a `Refinement`.** In the shipped text: the GUI's
    model-apply arm (`gui/session.py:1939`, an untick), three internal trials
    (`report/layer2.py:1428`, `strategy/fraction_profile.py:218`,
    `strategy/parameter_interval.py:277`, each followed by `run_stage`), the skill's
    width-profile recipe (`references/judging.md:380`, also `run_stage`), one manual line
    (`reference/parameter-table.md:386`), and `topas_ties.apply_ties`. The other 34 lines
    the scan found call it on a `ParameterTable`, which no fit reads.
  - **`set_vary`'s docstring never says a fit replaces the flag.** Only `hold`'s does.
  - **The options, brought to the maintainer 2026-12-05** (brief in the runner's report of
    this date): (A) nothing but a docstring line; (B) `fit()` warns when its plan contradicts
    a `set_vary` made since the last fit; (C) `fit()` refuses before any work in that case,
    naming `hold`; (D) `set_vary(path, False)` becomes a hold. B changes only what a fit
    prints, which Claude may settle, but DESIGN Rule 4 asks a refusal, not a warning, for a
    literal the call cannot honour. C and D change what a verb does for every user, his
    trigger. B and C need a record of the `set_vary` requests since the last fit, since the
    flag itself cannot tell a request from a default. Claude's lean is C.
  - **Found, not fixed (outside this WP's scope):** `fit(plan=None)` raises an
    `AttributeError` rather than refusing at the call (DESIGN Rule 4; WP-2302's
    `_nearmiss.check_choice` class).
  - **Settled by Claude under the TEMPLATE's priority rubric:** P3 → P2. A silent wrong
    number on a shipped path is P1 only when every run pays it; this one is paid by every
    fit after the call, and `hold` is a workaround the caller has to know about.

- **2026-12-04** — filed at WP-2300's close (a ghostshift runner). No open WP owns the
  single fit's `set_vary` trap: WP-2302, which found it, is closed, and WP-2300 answered only
  the fits over several patterns.
