# WP-2337 — a σ a reader computed says so

Milestone: unscheduled · Status: 🔄 2026-12-22 — PR #2121 cut down to the `Ins = 0` reader: no σ, and a count of zero or below becomes an excluded region; every check stays on for a derived σ (Yue's rulings of 2026-12-22). Left: whether the dead-channel check should read raw counts
Track: What fires, and what stays silent
Depends on: — (2309 soft: its question 2 is this WP's origin)
Priority: P3 2026-12-22 — a dead cell in a raw-count file goes unreported, and no user has reported one

## Goal

A σ that a pattern reader computed is recorded as computed. The GUI and the text
document stop saying "σ from file" for it. The checks that need a σ the file measured
(`PATTERN_INTENSITY_NOT_COUNTS`, `PATTERN_DEAD_CHANNELS`) treat it as what it is. A σ ≤ 0 that the reader wrote is not reported as the file's.

## Context

**The rule this breaks.** Root CLAUDE.md § Invariants: "`weighted` is `DataRef.has_sigma`
(σ *measured*, not σ *present* — what `textdoc` renders as 'σ from file')". WP-1003
blessed one wider reading and documented it (`schemas/project.py`, the `DataRef.has_sigma`
comment; `docs/docs/reference/project.md:155`): a σ the reader derived from the format's
own counting convention (a counting time, an attenuator) counts as measured, because the
flag means "σ is not the Poisson fallback". Two kinds of reader output fall outside what
the labels say.

**How it surfaced.** WP-2309 (PR #2037, merged 2026-12-05) added the `fullprof_ins0`
reader. It returns σ = √y, with σ = 0 at a count of zero or below, so that such a count
drops out of the fit as FullProf drops it. WP-2309's handover put the consequence to Yue
as its question 2, and its runner reported the same shape in `uxd`. The shift lead
settled on 2026-12-05 that the fix is one WP for the class (memory
`generalise-the-fix-close-the-class`). This is that WP.

**Every reader that hands back a σ it computed**, from a grep of `src/rietx/io/` for
`sqrt`, `sigma_from_scaled`, `sigma_from_cps` and `sigma_by_arithmetic` (tree at
`131608eac`):

| Reader | σ returned | When | Kind |
|---|---|---|---|
| `fullprof_ins0` (`formats/fullprof_ins0.py:222`) | √y; 0 at y ≤ 0 | always | **A**: the Poisson fallback restated |
| `uxd` (`formats/uxd.py:198`, `_sigma`) | √(y·t)/t | a `_CPS`/`_2THETACPS` block with a usable `_STEPTIME` | **B**: derived from a counting time |
| `ras` (`formats/ras.py:260`) | √(y·t)/t | `sigma_by_arithmetic`: y not integral, y·t integral | B |
| `rasx` (`formats/rasx.py:290`) | √(y·t)/t | as `ras` | B |
| `bruker_raw` (`formats/bruker_raw.py:729`) | √(y·t)/t | as `ras` | B |
| `xrdml` (`formats/xrdml.py:402`) | √max(y/s, 1)·s | a scale ≠ 1 (cps unit, attenuator) | B: derived from a stated scale |
| `brml` (`formats/brml.py:434`) | √max(y/s, 1)·s | a scale ≠ 1 (absorber, counting time) | B |

Each B reader returns `None` on raw counts, so the Poisson fallback applies there and the
label is right. `udf` calls `sigma_by_arithmetic` with no counting time, so it never
derives a σ. **Not in the class**, each because the file states the σ or the weight:
`xy` and `chi` (a third column, which `xy` multiplies by a stated factor), `gsas` (the
ESD and FXYE columns), `pdcif` (an su loop or `_pd_proc_ls_weight`, with √max(y, 1)
written only on channels the zero weight already excludes), and `io/recipe.py` (a
payload's weights, with σ = 1 on excluded channels). `philips_rd`, an STD `gsas` bank and
a `_COUNTS` `uxd` block return `None`.

**What each kind does wrong.** Measured with
`~/.cache/ghostshift/rietx/wp-file-sigma/probe.py` and `probe_dead.py`.

- *Both kinds* read as "σ from file". `has_sigma` is `data.sigma is not None`
  (`project.py:530`, `gui/imports.py:301`), and the compiled model's peer is
  `sigma_measured = pattern.sigma is not None` (`model/forward.py:6189`,
  `model/forward_tof.py:1616`). The labels: `gui/textdoc.py:382` ("σ from file", which is
  also the `.rxt` comment), `gui/src/App.svelte:1277`, `gui/src/panels/Series.svelte:689`
  and `:705`, `gui/src/lib/wizard.ts:422` ("esd from the file"), and
  `watch/static/watch-core.mjs:266` (the residual axis). `SigmaRule.n_file_sigma`'s
  comment says "weighted by the file's own σ" (`schemas/pattern.py:100`). A synthetic
  `uxd` `_2THETACPS` block with `_STEPTIME=2` reads with σ present; the same data as
  `_2THETACOUNTS` reads with σ `None`.
- *Kind A only*: `_not_counts_diagnostics` (`io/readers.py:218`) returns early on any σ,
  so `PATTERN_INTENSITY_NOT_COUNTS` never runs on an Ins = 0 file. WinPLOTR writes summed
  and monitor-normalised data in this format, and two of the three vendored files say
  their σ "will not be rigourously right".
- *Kind A only*: a count of zero gets σ = 0, and `read_pattern`'s σ ≤ 0 rule reports it
  as `PATTERN_SIGMA_NONPOSITIVE`. `MAB_100K.dat` and `MAB_200K.dat` each fire it on their
  last channel. The message reads as the file's σ, and the suggestion says "if … the file
  wrote σ = √0, read it with `nonpositive_sigma='poisson'`". The file wrote no σ.
  Following that suggestion weights the zero count at σ = 1. WP-2309 measured what that
  does on `MAB_200K.dat`: about 2×10⁸ of χ² from that one point, against about 900 from
  the rest.
- *Both kinds*: `PATTERN_DEAD_CHANNELS` (at read and at fit, `refine.py:12626`) answers
  only on a measured σ. The `dead_channels` docstring gives the reason: under a
  Poisson-shaped σ "every low channel would look dead". A computed σ passes that gate.
  `counting_coverage` sits behind the same gate but is harmless here: its ratio σ/√y is
  constant under either kind (1, or 1/√t), so it crosses no threshold. Probe: three channels of 2-3 counts
  under a 2000-count background fire `PATTERN_DEAD_CHANNELS` on both an Ins = 0 read and
  a `uxd` `_CPS` read, and nothing with σ withheld. The σ column there carries no evidence
  of a dead cell either way. Only a σ the file measured can separate the two cases, by the
  docstring's own argument.

**The fix shape, as options.** The session that starts this WP chooses. Option 2 changes
a stored format, so under the global triggers it goes to Yue with a brief.

1. *Kind A returns no σ.* `fullprof_ins0` returns σ `None`. A count ≤ 0 leaves the fit by
   another route, for example a reader-set excluded region as `pdcif` writes for a zero
   weight, reported by the reader. The fallback √max(y, 1) equals √y wherever y ≥ 1, so
   the weights match today's on every counted channel. `has_sigma` becomes false, the
   not-counts check runs, and the σ ≤ 0 message disappears. Kind B stays labelled "from
   file". No stored-format change.
2. *A provenance field.* `PatternData` gains a field naming where σ came from (the file,
   a counting convention, or the Poisson rule restated). `DataRef` records it beside
   `has_sigma`, a `PROJECT_FORMAT_VERSION` bump. Each label then names the source, the
   not-counts and σ ≤ 0 checks read it, and the dead-channel gate can decline a derived
   σ. This covers both kinds and is the "(c)" WP-2309's handover leaned toward.
3. *Labels only.* The six label sites say "σ measured or derived" against "Poisson
   fallback", matching `has_sigma`'s documented meaning. Kind A stays wrong.
4. *Do nothing.* Every label above stays as it is.

Options 1 and 3 combine. Option 2 subsumes both. Whether a derived σ should open the
dead-channel gate is open under every option: the probe shows it can fire, and the
fixtures hold no real `_CPS` or Rigaku-cps file with low channels to say how often.

**Reader output.** Each option changes what a reader sees (a GUI label, an `.rxt`
comment, a diagnostic). Memory `reader-output-changes-come-to-yue`: Claude reads every
added line, a fresh subagent judges the diff blind, and only a disagreement goes to Yue.
`python -m tests.reader_output` reads an `.xye` with an esd column, so none of the
options should move it. Run it anyway.

**Tests that pin today's behaviour**: `tests/test_readers.py::test_the_deposit_files_read_with_the_range_their_count_line_states`
and `::test_a_count_of_zero_or_below_has_no_weight` (σ = √y, σ ≤ 0 reported);
`tests/test_project.py:239`, `:251` and `tests/test_gui_server.py:453`, `:686`, `:3442`,
`:4221` (`has_sigma`); `gui/src/App.test.ts:921` and `gui/src/lib/rxt.test.ts:73` (the
label text).

**Practice.** Not checked whether TOPAS, GSAS-II or FullProf label where their weights
came from. `docs/practice.md` § A zero or negative esd covers zero weights only. FullProf
8.20 weights an Ins = 0 file `var = y` and gives a count ≤ 0 no weight (WP-2309,
measured).

**Tier.** Option 1's routing of a count ≤ 0 out of the fit is FullProf's practice
(WP-2309). Option 2 adds no threshold. A change to the dead-channel gate changes when an
audited diagnostic fires, so it takes a `_audit` review.

### Decisions (2026-12-09)

Four calls, each settled by Claude under the funnel (`docs/rulings.md`) and checked
blind by the `decision-check` agent, which was given the evidence and the options but not
the author's pick. No stored format changes. The measurements are in
`~/.cache/ghostshift/rietx/wp-2337/` (`measure.py`, `fit_note.py`).

- **A. Kind A takes option 1.** `fullprof_ins0` returns σ `None`, and each run of counts
  ≤ 0 becomes a reader-set excluded region. Settled by Claude under `io/CLAUDE.md` § σ
  ("`None` means the Poisson fallback") and Rule 5 *Convention*. The reader's √y equals
  √max(y, 1) on every channel that counted one or more, so no weight on a counted
  channel moves. The checker agreed (clear call). Three things follow. `has_sigma`, the
  GUI and the `.rxt` comment now read the fallback. `PATTERN_INTENSITY_NOT_COUNTS` can
  run. WinPLOTR's "Sigmas will not be rigourously right" warning now reaches the fit.
  Until now `refine._reader_note_settled` dropped it, because the fit took √y for a
  measured σ. Alternatives: option 2 (a stored-format change no fact needs), option 3
  (it relabels a σ that is not derived), and doing nothing.
- **B. Withdrawn by § Rulings 1.** Kind B keeps its σ and its label, and no check
  declines it. The gate built here is gone from PR #2121; its design is in the PR's
  history up to `115c4baca`.
- **C. The exclusion is reported by `PATTERN_ZERO_WEIGHT_EXCLUDED` (info).** pdCIF uses
  it for the same act, so Rule 5 *Convention* settles it. Its audit evidence now names
  FullProf's convention as well, and GSAS-II 5.8.4's (`G2pwd_FP.py` sets w = 0 at a count
  ≤ 0). The checker agreed (lean). Alternatives: a new code,
  and no note. No note is ruled out by "a pattern reader may repair a file only where it
  can say that it did".
- **D. `fullprof_ins0` drops the `nonpositive_sigma` option.** With no σ it acts on
  nothing, so a caller who passes it gets `READER_OPTION_IGNORED`. That follows the
  root invariant "a declared name is a claim". The help entry already listed only the
  formats whose σ is a column. The checker agreed (clear call). A caller who wants a
  count ≤ 0 back in the fit removes its excluded region.


### Inherited

- **2026-12-26, from a trial on public series (branch `absent-cell-1226`): a Poisson σ far too large,
  and nothing says so.** The 61 synchrotron patterns of a cement series (Zenodo 2565904, CC-BY 4.0)
  carry a σ column that is zero throughout. `PATTERN_SIGMA_NONPOSITIVE` says so, and σ = √y is used.
  The intensities are not counts: the scatter from point to point is 0.7 % of that σ. So GoF
  reads 0.47 to 0.66 on fits with visible misfit, and every test in σ asks for far more than it says,
  the 3σ line under which a phase is unseen among them. `PATTERN_INTENSITY_NOT_COUNTS`, this WP's
  check, stays silent. Whether it should speak where σ is the fallback is this WP's question.

## Rulings

**Ruled by Yue 2026-12-22** ("your leans"), on PR #2121's two open questions.

1. The dead-channel check, the counting-coverage screen and the cutoffs' precision penalty
   stay on for a σ a reader derived from a counting time. PR #2121 drops the gate it built,
   and § Decisions B with it. Its probe planted 2-3 counts under a 2000-count background and
   called them an honest low count. Counting noise there is about 45 counts, so no live
   channel reads that, and the warning was right. *Measured* on a source snapshot of
   `ad06b85a2`: 192 simulated Poisson scans (background 0.3 to 2000 counts a step, σ derived at
   2 s) gave no warning. A planted dead pair was found in 48 of 48 scans at 300 counts or
   more, in 8 of 24 at 100, and in none at 30 or fewer. `bruker_absorber.brml` and
   `panalytical_attenuator.xrdml`, the two bundled files with a derived σ that were read, gave
   none. The precision penalty was not tested. The NeXus/HDF5 reader needs no change.
2. A count of zero or below in an `Ins = 0` file carries no weight, at tier 2 (established
   practice: FullProf and GSAS-II). With a mean of a few counts neither treatment is right: a
   true 1.0 fits as 1.30 with zeros left out and 0.74 with them in.

## Non-goals

- The weights. Every option keeps √y on a counted Ins = 0 channel and √(y·t)/t on a
  rate, as FullProf, GSAS-II and the vendors' conventions give them.
- `topas_input.py:481` writes `pattern.sig()`, the fallback included, as the third column
  of a TOPAS export. Re-read into rietx, that column would read as a file σ. No workflow
  re-reads a TOPAS export into rietx, so it stays out.
- `pdcif`'s and `recipe.py`'s filler σ on channels already excluded: no fit reads it.

## Tasks

- [x] Choose among the options above. If option 2, brief Yue (stored-format change). Done
      2026-12-09: A option 1, B (b), C reuse, D drop (§ Decisions); no stored format moves.
- [x] The reader change(s) and every label site in the table's consumer list. Done
      2026-12-09: `fullprof_ins0` returns no σ, so every label site reads the fallback with
      no edit of its own; kind B's labels stay under WP-1003 (§ Decisions B).
- [x] `PATTERN_SIGMA_NONPOSITIVE` and `PATTERN_INTENSITY_NOT_COUNTS` on an Ins = 0 file say
      what the reader did. Done 2026-12-09: the σ ≤ 0 note no longer fires,
      `PATTERN_ZERO_WEIGHT_EXCLUDED` names the reader's exclusion, and the not-counts check
      runs.
- [x] The dead-channel gate, decided and tested on a derived σ. Ruled 2026-12-22: no gate.
      The check judges a derived σ as it judges the file's own (§ Rulings 1), and two tests
      in `tests/test_readers.py` pin it.
- [x] Tests: the pins listed above updated; a `uxd` `_CPS` and an Ins = 0 read assert the
      recorded σ source; `npm --prefix gui test` and a rebuilt dist if a GUI label moves.
      Done 2026-12-09: no GUI label moved, so neither GUI pin changes; each new gate test
      failed with the gate disabled.
- [x] Manual: `reference/project.md`'s `has_sigma` row, if its meaning moves. Its meaning
      does not move; `pattern-files.md`'s `Ins = 0` row and paragraph changed instead.
- [x] Skill: none expected. One row changed after all: `PATTERN_ZERO_WEIGHT_EXCLUDED` now
      names both readers (`diagnostics-reading.md`). The labels and the diagnostics are the package's own output
      (WP-1338).

- [x] A project 1.14.0 made over an `Ins = 0` file gains the reader's regions when it opens
      (the 2026-12-20 entry's (2)). Done 2026-12-22: keyed on the recorded `has_sigma`, which
      only the old reader set, so no stored field is new.
- [ ] **Follow-up: the dead-channel check on raw counts.** A file with no σ passes `None`, so
      a dead cell in a counts file is never reported, `Ins = 0` files included. The § Rulings 1
      arithmetic covers the Poisson fallback too: it needs a level about 100 times the count.
      The lead's check of 24 bundled raw-count files gave no false warning (2026-12-22). A
      wider one the same day (every file under `tests/data` that reads with no σ on 2θ, 50
      files, σ = √max(y, 1)) warned on two: `bruker_raw4_scrambled.raw`, whose counts are
      scrambled on purpose, and `FAP.XRA`, whose last two channels are zeros after 84 counts.
      Those two are padding the fit weights at σ = 1, so the warning would be right there.
      It would add a warning for every counts file, so it is Yue's to approve.
      Measured again 2026-12-24, and the harm with it (the handover entry of that day). A second
      form of the check fits counts files better, and the choice waits for Yue.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_readers.py tests/test_project.py tests/test_gui_server.py -k "sigma or ins0 or uxd"
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
.venv/bin/python -m tests.reader_output
npm --prefix gui test && npm --prefix gui run check
```

## References

- WP-2309 and PR #2037 (the `fullprof_ins0` reader; its handover's question 2 and
  generality item 8).
- WP-1003 (`has_sigma` blessed as "σ not Poisson-fallback").
- WP-1952 and WP-2002 B5 (the σ ≤ 0 rule), WP-1415 (`dead_channels`).

## Handover log

- **2026-12-24, later** — the cap on the level's repair is gone (a ghostshift runner, branch
  `chores-1224`). `dead_channels` withholds suspect channels from its level and takes the level
  again. It stopped after six rounds, and doubling that changed which runs it named, so tier 1 was
  wrong. It now runs until nothing changes. A withheld channel stays withheld, so it must end, and a
  plain fixed point gave the same runs on every planted case. The constant and its audit row are
  deleted, which answers the doubt in the entry below.

  *Measured* (Windows, `[dev]`), old against new. All 119 bundled patterns answer the same, 66 of
  them with a σ column. So do 1 872 planted patterns with a dead cell under 1° or an empty gap up to
  30°, 432 with a dead cell between peaks or on one, and 432 with one inside a brighter shadow.
  Shadows of 2 to 30° counting 0.02 to 10 a channel do change. Each row below is 540 planted
  patterns, half with peaks.

  | Level, counts | Patterns with a warning | Pieces named | Most in one pattern |
  |---|---|---|---|
  | 300 | 351 → 308 | 2 825 → 2 846 | 44 → 42 |
  | 3 000 | 388 → 218 | 2 850 → 923 | 38 → 23 |
  | 40 000 | 401 → 82 | 2 861 → 130 | 40 → 10 |

  Those pieces were parts of stretches the 1° limit declines. So fewer shadows are hinted at, and an
  interior one can now pass in silence. Under 300 counts they are still named in pieces. All of this
  is on planted data. The slowest call was 0.6 s at 5 750 points or fewer and 3.8 s at 57 500, on
  deep shadows only.
  The `generality-review` agent: the deletion holds. It asked that the loss be stated, and it asked
  for the dead cells near a peak and inside a shadow.

- **2026-12-24** — a detector gap longer than 1° is now named (a ghostshift runner, branch
  `dead-gap-long`). A file with a σ column whose gap between detector modules was filled with 0, -1
  or -2 at a small σ got no warning above 1° of 2θ, or one naming only the gap's first points. The
  warning now names the whole gap. A file with no σ column still gets none.

  *Why it was silent.* The level a run is judged against is a rolling 3° median. A gap wider than
  half of that is most of its own window. An unbroken run of one value at or below zero is what a
  program wrote for no reading. Once it is a quarter of the window long it is now withheld from the
  level first, and its length does not count. The quarter is arithmetic: the median mirrors its data
  at an end of the range, so a run there fills half the window. The 1° limit stays for every other
  run. Dropping it there too was built and measured: a shadowed detector that counted 20 honest
  counts beside 20 000 then gave up to 23 warnings, where the check had been silent.

  *Measured.* Planted gaps of 0.3 to 20°, four background shapes, filled with 0 or -1 under a level
  of 130 counts or more: 88 of 88 found at each width with their exact ends. 648 Poisson scans
  with no gap gave no warning. All 115 bundled files answer as before. A shadow so deep that 0.75°
  in a row reads zero is now named too, in up to 19 pieces where it still counts now and then. Main
  gives up to 43 pieces for a brighter shadow, which is not fixed here. Nor is a fault found on the
  way: under 300 counts, a shadow counting 0.1 to 3 a channel changes its pieces when the repair cap
  (`_DEAD_REPAIR_PASSES`) is doubled, on main too, so that row's tier 1 is in doubt. All positives are planted: no
  real file with a long gap at a small positive σ was found. pyFAI writes σ = 0 there, which already
  leaves the fit and is reported. A gap filled with a positive value is still missed.

  *Checked blind* (`decision-check`, 2026-12-24): repair the level estimate, a clear call. The checker
  asked for the shadow measurement that narrowed it. The `generality-review` agent then found the
  repair cap's evidence untrue for a mostly empty shadow, and its test silent on one. The rule was
  narrowed to an unbroken run, the evidence states the exception, and the test covers long empty
  stretches. No audit row is
  dated here: `PATTERN_DEAD_CHANNELS`, its suggestion and the three `DEAD_*` limits still wait for
  Yue, and this exception belongs in the first row's evidence when it is written.

  *The harm of an empty gap at σ = 1*, in esds of the fit with no gap. Leaving the same points out
  instead moves no cell edge, scale or Biso listed here by more than 5.1 esd with a gap on a peak, or
  by 1 off one. Each fit reads `converged` unless marked.

  | Pattern | Gap off any peak | Rwp, % | What moved |
  |---|---|---|---|
  | fluorapatite, laboratory, no σ | 0.3° | 9.3 → 27 | Biso 14 to 16 esd |
  | | 1° | 38 | cell 12 esd, scale 28, Biso 42 to 104 |
  | | 5° | 52 | scale 200 esd, Biso 247 to 264 |
  | 11-BM NAC, σ in the file | 0.3° | 9.3 → 78 (`max_iter`) | cell 9 esd, Biso 133 |
  | | 2° | 72 | cell 12 esd, scale 154, Biso 290 |
  | CPD-1a mixture, background 20 counts, no σ | 1° | 16.3 → 16.9 | corundum 1.7 → 33 wt% (weighed: 1.15) |

  The first two spoilt fits also report cell esds 12 to 150 times the clean ones, so they look
  poor. The mixture's do not grow that way: its corundum reads 33 ± 5 wt%.
  On the strongest peak a gap of 0.3° drops the phase in the first two. In the mixture Rwp hardly
  moves, no diagnostic names the gap, and it shows only in a plot zoomed on the background.

  *Open, for Yue.* Whether a file with no σ column gets the warning, and in which form. pyFAI's
  default output is such a file (`docs/practice.md` § A gap between detector modules).

- **2026-12-22** — PR #2121 cut down after Yue's two rulings. A dead detector cell is still
  reported on a Rigaku, Bruker or PANalytical file whose counts were divided by a counting
  time. An earlier version of this PR would have silenced that warning. A FullProf `Ins = 0`
  file now says its weights are the Poisson ones, and its zero counts leave the fit as an
  excluded region.

  *Done.* Main merged in. The gate is gone: `PatternFormat.sigma_from_counts`,
  `schemas.pattern._sigma_from_counts`, `CompiledModel.sigma_from_counts`, the `level_free`
  σ in `background.diagnose`, the fit's condition, their tests and their text. Those source
  files are main's again. `dead_channels`' docstring no longer says every low channel looks
  dead under a Poisson-shaped σ. Two tests pin the ruling through a `_2THETACPS` file: 24
  Poisson scans over eight backgrounds (0.3 to 2000 counts a step) give no warning, and a
  dead pair at 300 and 2000 counts is found in 6 of 6. The `Ins = 0` audit row is tier 2,
  dated 2026-12-22. The 2026-12-20 entry's (2) is built: a project 1.14.0 made over such a
  file gains the reader's regions when it opens.

  *Settled by Claude.* (a) The old project is recognised by its recorded `has_sigma`, which
  only 1.14.0's reader set, in place of the entry's example `package_version`. Clearing it
  marks the change as made, so no stored field is new. (b) A project that recorded
  `nonpositive_sigma="poisson"` gains no region, because its user asked for those counts to
  be fitted at σ = 1. (c) The audit row takes one tier for its three readers, the weakest.
  (d) This WP stays open for the raw-count follow-up, since no session reads a closed one.

  *Next.* The follow-up task: measure the check on raw counts and bring it to Yue.

- **2026-12-20** — the decision funnel on PR #2121 (a ghostshift runner, docs only, PR #2432).
  Two of the PR's settled calls rested on "no release contains the `Ins = 0` reader". That is
  now false: 1.14.0 shipped it (`docs/releases/1.14.0.md:504`). Both were re-settled, each
  checked blind by a `decision-check` agent.
  (1) **A caller who passes `nonpositive_sigma=` to this reader** gets `READER_OPTION_IGNORED`,
  as built. *Settled by Claude under `src/rietx/io/CLAUDE.md` § Options* (an option a format
  does not take is dropped and reported). Under the PR the reader returns no σ, so no σ ≤ 0
  reaches the option. The 1.14.0 diagnostic advised passing it, and that weights a zero count
  at σ = 1: about 2×10⁸ of χ² from one point against about 900 from the rest of
  `MAB_200K.dat` (WP-2309's measurement). The checker agreed, a clear call, and suggested the
  ignored-option message say how to fit the point anyway (remove its excluded region).
  Alternatives: keep honouring the option; refuse it; accept it silently.
  (2) **A project 1.14.0 saved over such a file with a count ≤ 0**: on open, add the reader's
  zero-count excluded regions when the project predates the change, with a diagnostic, keyed
  (for example on `ProjectDoc.package_version`) so a region the user removed is not re-added,
  and written to disk only on the user's save. The author's pick was to leave it (nobody holds
  a `.rex` archive). The checker's facts decided it: `Project.open` already keeps an old
  project's fit unchanged across a reader change (`project.py:301-317`, `:547-563`), and
  without the region the zero count enters the next run at σ = 1, the 2×10⁸ case. *Settled by
  Claude by reason* (`docs/rulings.md` funnel step 3), under that convention and the root
  CLAUDE.md's "a pattern reader may repair a file only where it can say that it did". If the
  key needs a new `DataRef` field, that is a stored-format change and goes to Yue.
  Alternatives: leave it; warn only.
  *Still with Yue* (brief held with the shift's batch): Q1, the three checks that decline a
  derived σ, and Q2, the tier of the `Ins = 0` exclusion; both are audit rows needing his date.
  Next: rebase #2121 (schema note to 0.64) and build (2).

- **2026-12-10** — the decision funnel's pass over PR #2121 (a ghostshift runner, no code).
  Settled by Claude under the reader-output delegation (`docs/rulings.md` § Delegations) and
  `io/CLAUDE.md` § σ: an `Ins = 0` file returns σ `None`, and its zero counts become excluded
  regions under the existing `PATTERN_ZERO_WEIGHT_EXCLUDED`. A blind `decision-check`
  agreed. It corrected one premise: weights do move on this unreleased reader, from √y to 1
  for a count between 0 and 1.

  **Brought to Yue**, by the checker's routing, adopted under the 2026-12-04 rule because it
  rests on a trigger the author missed. The derived-σ gate (dead channels, counting coverage
  and the cutoffs' precision penalty declined on six released lab readers) is an automatic
  action on the default path with no audit row. `generality.md` § The rule lets the judge
  approve only constants and suggestions, and the judge rated the gate weak. The checker
  called the dead-channel decline clear: a σ derived from the counts holds nothing the counts
  do not. It called the coverage decline under a varying counting time a close call, a value
  judgement. The same question carries the tier of the `Ins = 0` exclusion (practice, so
  tier 2, which needs a dated ruling). The checker also suggests a record field saying the
  checks were declined.

- **2026-12-09** — closed (ghostshift runner). A FullProf `Ins = 0` file now reads as what
  it is, a pattern with no σ of its own. The GUI and the project record say the weights
  are the Poisson fallback, WinPLOTR's "σ not right" warning reaches the fit, and a count
  of zero leaves the fit with a note saying the reader did it. Before, the note said the
  file had written σ = 0. No weight on a counted channel moved. A σ six other readers
  derive from a counting time or an attenuator keeps its weight and its "σ from file"
  label. The dead-channel check no longer reads it as evidence, because it falls with the
  level as the fallback does. No stored format changed, so nothing waited on Yue. The
  four calls are in § Decisions, each checked blind.

  *Done.* Commits `e21f2ab32` (the calls), `cc87ad242` (the readers, gates, tests and
  docs), `a3c6d7e80` (fixes from the blind reader-text check) and `94c6ecbb3` (fixes from
  `/code-review` and the generality judge). The excluded-runs builder moved from `pdcif`
  to `base.excluded_runs`, shared by both readers.

  *Measured* (`~/.cache/ghostshift/rietx/wp-2337/measure.py`, tree `328bc2712`). On the
  three vendored `Ins = 0` files the old σ/√max(y, 1) was exactly 1 on every y ≥ 1
  channel. `MAB_100K` and `MAB_200K` fired `PATTERN_SIGMA_NONPOSITIVE` on their last
  channel. The fit dropped WinPLOTR's warning: `_reader_note_settled` returned True with
  `sigma_measured=True` and False without it. Of the real fixtures with a derived σ, only
  `panalytical_attenuator.xrdml` (σ/√max(y, 1) from 1 to 13.7) and `bruker_absorber.brml`
  (1 to 2.88) return one. A synthetic `_2THETACPS` read with three channels of 2-3
  counts under 2000 fired `PATTERN_DEAD_CHANNELS` before and fires nothing now. Its
  coverage plateau was 0.5 (that is 1/t) and is now `None`. Each new gate test failed
  with the gate disabled. `python -m tests.reader_output` exited 0. Vale reported 0
  errors. Fast suite on `94c6ecbb3` (`[dev]`, darwin/arm64, serial lock held, so alone):
  17340 passed, 497 skipped, 31 xfailed and 1 failed. The failure was
  `test_manual_api.py::test_derived_surface_is_partitioned`: pydantic writes
  `model_post_init` on a model with a private attribute, so `PatternData` grew one.
  `tests/api_surface.py` now filters it with the other pydantic class attributes. That file
  then gave 19 passed, and the fast suite was not run again. The 4 added tests cost 0.48 s
  in all, the slowest 0.27 s (`tests.added_test_times`, local junit). No baseline on
  `main` was run (tests/CLAUDE.md § Running), so the +4 rests on CI's count.

  *Generality* (the `generality-review` agent's report, unedited; author's answers after it):

  **`PATTERN_ZERO_WEIGHT_EXCLUDED` (code row, changed: second firing site in the FullProf `Ins = 0` reader)**

  **weak**: the evidence for the act is stronger than the case against it, but one realistic file makes the row's response ("info, nothing to do") wrong, and a gate elsewhere in this change stops any other code from warning about that file. (`Ins = 0` is FullProf's free-format count file: header lines, a line giving 2θ start, step and end, then bare counts. An "excluded region" is a 2θ interval the fit leaves out.)

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | "each run of counts ≤ 0 becomes a reader-set excluded region" (WP § Decisions A); evidence: "FullProf 8.20 fits an Ins = 0 count of zero or below at variance 1e6" (`_audit.py:2297-2303`) | The reader takes a count of 0 or below out of the fit, keeps its value and reports it. The previous reader excluded the same points through σ = 0 (WP-2309). What is new is the route, the code, and the level: the old route fired `PATTERN_SIGMA_NONPOSITIVE` at warning, and the new one fires this code at info. The caller undoes it by removing the region. | clear |
  | 2. Kind of ambiguity | `ambiguity=1` (`_audit.py:2297`) | Kind 1 holds for this format. Both programs that read `Ins = 0` take the act by default (row 5). | agrees |
  | 3. Case against acting | none given | Two situations. (a) An honest zero count in a low-count scan. TOPAS weights it 1/Max(Yobs, 1) and keeps it, and rietx's fallback does the same for every other format. This table cites that as "the floor's purpose" (`PATTERN_INTENSITY_NOT_COUNTS` row, `_audit.py:2122-2125`). Whether TOPAS reads `Ins = 0` at all was not checked (WP-2309 generality item 8). (b) A background-subtracted `Ins = 0` file with many negative values. Excluding every negative point keeps only the positive noise, which pushes the background up. The `PATTERN_INTENSITY_NOT_COUNTS` row says that on such a column "√y is wrong at every point, not only at the floor". After this change no warning reaches that file. The checkout's `src/rietx/io/readers.py:225-227` (a WP-2337 comment, absent from the diff file) now skips reader-excluded points in `PATTERN_INTENSITY_NOT_COUNTS`. On a subtracted file of whole numbers, only this info code fires, with "nothing" as its response. Before the change, `PATTERN_SIGMA_NONPOSITIVE` warned. How often such files occur: none given. | (a) weak; (b) real, against the response level, not against the act |
  | 4. Case for acting | "7 of the deposit's 9 files end in such a 0 ... σ = 1 adds about 2×10⁸ to χ² against about 900 from the rest" (`fullprof_ins0.py` docstring; WP-2309) | Strong. The final zero is padding, not a measurement, and fitted at σ = 1 that one point outweighs the rest of the pattern by about 10⁵. FullProf measured (tests/data/README.md § FullProf Ins = 0). GSAS-II 5.8.4 does the same, checked in this session: `GSASII/imports/G2pwd_FP.py:117-123` sets w = 0 (and y = 0) where f ≤ 0. The row does not cite GSAS-II. | strong |
  | 5. Tier and source | tier 1, "the format's own convention ... excluding it is arithmetic" (`_audit.py:2298-2303`) | Once the weight is 0, excluding the point is arithmetic. The zero weight itself is not stated by the file, which states a count. It is the default of the two programs that read the format, which is tier-2 evidence (FullProf 8.20 measured black-box; GSAS-II 5.8.4 checked in source). Tier 1 is defensible for the pdCIF site. The `Ins = 0` site's evidence should name GSAS-II's line and read as practice. | slightly over-claimed |
  | 6. Families / threshold | no threshold | No threshold. The firing data are one Mendeley deposit (one lab) plus FullProf 8.20's example files, all development data. | n/a |
  | 7. What says it fired | the code itself, `value` = number of points excluded (`fullprof_ins0._no_weight_note`) | The message gives the count and the 2θ runs. `excluded_regions` holds the intervals. | met |

  Evidence that would change the verdict: a code at warning for a mostly-negative `Ins = 0` file (or `PATTERN_INTENSITY_NOT_COUNTS` counting reader-excluded negative points again) → holds. A survey showing subtracted `Ins = 0` files do not occur in practice → holds.

  **Gate on a σ the reader derived from counts: `dead_channels`, `counting_coverage` and the cutoffs' precision penalty (a heuristic the table cannot see; `PatternFormat.sigma_from_counts`)**

  **weak**: for the dead-channel check, the case for declining is stronger. It rests on arithmetic and on applying the Poisson-fallback convention everywhere. For `counting_coverage`, the author's stated ground is false for three of the six formats, and a real reading is lost there. Terms: the dead-channel check (`PATTERN_DEAD_CHANNELS`) flags short runs near zero that outweigh their neighbours, as a dead detector cell does. `counting_coverage` reports where σ²/y departs from its bulk level, meaning fewer detectors or shorter counting. The "precision penalty" is `SignalCutoff.relative_error_ratio`, σ/y at a dead end of the range over σ/y in the interior. A derived σ is √(raw count) × a scale the file names, such as 1/t for a rate or an attenuator factor.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | "the dead-channel gate declines [a derived σ] ... `counting_coverage` and the cutoffs' precision penalty, take the same σ" (WP § Decisions B) | Six readers (uxd, ras, rasx, bruker_raw, xrdml, brml) now get no dead-channel answer at read or at fit, `coverage_plateau = None`, and no precision penalty whenever they derived σ. Weights and labels do not move. The caller loses three report readings. A σ the caller assigns later is judged again (`_sigma_from_counts`). | clear |
  | 2. Kind of ambiguity | none stated; the grounds read as arithmetic: "a derived σ is √(raw count) times a scale" (WP § Decisions B) | For the dead-channel check, kind 1. A derived σ is a function of y and s only, so it holds no evidence of a dead cell that y does not. That reduces the weight-ratio test to a level test, which the docstring refuses under the fallback. For coverage, kind 1 only where the scale is constant. | partly |
  | 3. Case against acting (for keeping the gate open) | none given | (a) Dead channels: the author's own probe fires on three channels of 2-3 counts under a 2000-count background (WP § Context). An honest Poisson count cannot produce that, so a competent refiner would call it a dropout and exclude it. The refusal under the fallback rests on the docstring's "every low channel would look dead" (`diagnostics.py:1213-1216`), which is unmeasured. Its own fixture numbers (honest low channels at weight ratios 0.94-3.00, `diagnostics.py:400-401`) suggest a Poisson-shaped σ rarely crosses 100. That argues against the convention everywhere, not against applying it to a derived σ. (b) Coverage: `xrdml` takes a per-point `countingTimes` (`xrdml.py:279-284, 316`), and `xrdml`/`brml` apply a per-point attenuator or absorber. There v = σ²/max(y, 1) tracks s(2θ), the counting schedule. `counting_coverage`'s docstring counts that as information ("a variable counting-time or slit schedule", SRM 660c, `diagnostics.py:1460-1461`). The WP's "its ratio σ/√y is constant under either kind (1, or 1/√t)" (§ Context) is false for these files. | (a) real but convention-level; (b) real gap, unstated |
  | 4. Case for acting (declining) | "under a Poisson-shaped σ 'every low channel would look dead'"; "a `_CPS` read reported a coverage plateau of 1/t, which says nothing about the detectors" (WP § Decisions B) | Rule 5 *Convention* supports it: the fallback already declines all three, and a derived σ carries the same information as the fallback on the raw counts. A constant-scale coverage plateau of 1/t would be misread, since the field says a value away from 1 means "merged detectors, a monitor normalisation" (`diagnostics.py:730-733`). Declining coverage also keeps `coverage_plateau = None` honest as the documented sign that dead channels were not checked (`diagnostics.py:749-751`). Splitting the two would need its own marker. Each new gate test failed with the gate disabled (WP Tasks). | strong for dead channels and constant scales |
  | 5. Tier and source | none given | `PATTERN_DEAD_CHANNELS` is still unaudited, with no tier (`_audit.py:2077`, on `UNAUDITED_BASELINE` at `:9701`). The gate is an inline condition the table cannot see, so no row records this change. Practice: "Not checked whether TOPAS, GSAS-II or FullProf label where their weights came from" (WP § Practice). I did not check whether any of the seven programs has a dead-channel screen. This is not a constant row, so it goes to the maintainer whatever my verdict. | none |
  | 6. Families | none given | No real file. The WP says "the fixtures hold no real `_CPS` or Rigaku-cps file with low channels to say how often" (§ Context). The evidence is two synthetic tests (`test_readers.py::test_a_sigma_computed_from_the_counts_is_declined_by_the_dead_channel_check`, `test_reader_notes.py::test_the_fit_declines_dead_channels_on_a_sigma_computed_from_counts`). No test covers a per-point-scale file. | none |
  | 7. What says it fired | none given | `PatternDiagnostics.coverage_plateau = None` in `background.diagnose`. At read and at fit nothing records that the check was declined, the same as under the fallback. `_counted_sigma` is private and never serialised, so a pattern rebuilt from JSON reopens the gate. I did not find whether a default path does that. | partial |

  Evidence that would change the verdict: keeping `counting_coverage` open where the derived scale varies across the scan, with its own "dead channels not checked" marker, or a measurement showing no variable-scale xrdml or brml file reaches a coverage region → holds. A measurement of the level-only test's false positives on real files, fallback included, would settle the shared convention behind the dead-channel decline.

  **`fullprof_ins0` returns σ `None` (the reader change)**

  **holds**: the case for acting is stronger. The file carries no σ, so `None` is the package's stated meaning (`io/CLAUDE.md` § σ). The weights on every channel of one count or more are unchanged, and the departures are reported.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | "`fullprof_ins0` returns σ `None` ... `has_sigma`, the GUI and the `.rxt` comment now read the fallback" (WP § Decisions A) | The labels say "Poisson", `PATTERN_INTENSITY_NOT_COUNTS` runs, and WinPLOTR's "Sigmas will not be rigourously right" warning now reaches the fit (`test_reader_notes.py::test_an_ins0_file_s_sigma_warning_reaches_the_fit`). The `nonpositive_sigma` option is dropped (§ Decisions D). A caller who wants a count ≤ 0 back now removes its excluded region. | clear |
  | 2. Kind of ambiguity | Rule 5 *Convention* and `io/CLAUDE.md` § σ | Kind 1: arithmetic and convention. | agrees |
  | 3. Case against acting | "no weight on a counted channel moves" (§ Decisions A) | One unstated move. For 0 < y < 1, σ goes from √y to 1. FullProf (var = y) and GSAS-II (`G2pwd_FP.py:123`, w = 1/y) both weight such a value at √y. The new value matches TOPAS's 1/Max(Yobs, 1), so it is inside the range of practice. `PATTERN_INTENSITY_NOT_COUNTS` reports it (`test_an_ins0_file_reads_as_the_poisson_fallback_it_is`). No other case against found. | minor; disclosed by a code, not by the handover |
  | 4. Case for acting | "√y equals √max(y, 1) on every channel that counted one or more"; WinPLOTR's warning "Until now ... dropped" (§ Decisions A) | Confirmed: √max(y, 1) = √y for y ≥ 1. A label claiming "σ from file" for a σ the file never wrote broke the root rule that `has_sigma` means a measured σ. The χ² trap that kept √y in WP-2309 (the final zero at σ = 1) is closed by the excluded region instead. | strong |
  | 5. Tier and source | FullProf 8.20 measured (tests/data/README.md § FullProf Ins = 0) | var = y matches FullProf (measured) and GSAS-II (checked in source this session). | tier 2 |
  | 6. Families | WP-2309's deposit and FullProf's examples | No threshold. The weights equal the previous reader's on every counted channel of the vendored files (`test_the_deposit_files_read_with_the_range_their_count_line_states`). | n/a |
  | 7. What says it fired | `DataRef.has_sigma` false; `PATTERN_ZERO_WEIGHT_EXCLUDED`; `READER_OPTION_IGNORED` for a passed `nonpositive_sigma` | All three are present and tested. | met |

  Evidence that would change the verdict: a real `Ins = 0` file whose values sit mostly between 0 and 1, where the fallback's σ = 1 departs from FullProf's weights by enough to move a refined value → weak.

  *Author.* Row 1 (weak): the not-counts check counts every point again (`94c6ecbb3`),
  so a background-subtracted `Ins = 0` file is warned, and the audit row cites
  GSAS-II's w = 0 as practice beside FullProf's. Row 2 (weak): the dead-channel
  decline stands. Declining coverage on a varying scale is kept and recorded in
  § Decisions B: there σ²/max(y, 1) is the scale itself, which restates the schedule
  the file declares. Row 3 (holds): the 0 < y < 1 move is reported by
  `PATTERN_INTENSITY_NOT_COUNTS` and now named here.

  *Review.* `/code-review high --fix` found three things. `PatternData.crop` dropped the
  counted-σ fact: fixed and tested. The WinPLOTR warning claimed every point was
  weighted: fixed. A project created on a dev build since 2026-12-05 over an `Ins = 0`
  file with a zero count reopens with no region for it, so that count is fitted at
  σ = 1. Not fixed: settled by Claude on the grounds that the reader is in no release
  (v1.13.0 predates it). Re-adding reader regions on every open would also bring back a
  region a person removed. The blind reader-text check judged every change as
  belonging. Three of its wording fixes landed in `a3c6d7e80`.

  *Gotchas.* `PatternFormat.sigma_from_counts` is the one declaration. A seventh reader
  that derives σ sets it, or its σ opens the gates again. The fact is a private
  attribute (`PatternData._counted_sigma`), so a pattern rebuilt from JSON, or built by
  hand from another's σ, reads as measured. Two internal twins do this,
  `Refinement`'s suggest probe (`refine.py`, the rebuild from `model.sigma`) and
  `report` (its `grid`). Both rebuild even a fallback σ as present, which was true
  before this WP. Not generalised: `io/recipe.py` keeps its own `_runs`, which pads by
  the median step rather than halfway to each neighbour; `xy` with a third column equal
  to √y has the same hole as kind B and no declaration can see it.

  *Next:* none in this WP. If a real `_CPS`, Rigaku-cps or variable-scale `.xrdml` file
  with low channels arrives, measure whether the dead-channel decline hides a real dead
  cell.

- **2026-12-05** — created (ghostshift runner, filing only). A σ that a reader works out
  for itself now has a WP. Today the GUI calls it "σ from file", and on FullProf's Ins = 0
  files two checks either skip or blame the file. No open WP owns σ provenance. WP-2309
  is still open but asked for this as a separate WP. WP-1952's remaining task is the
  pdCIF naming. WP-2304 is closed. The shift lead settled on 2026-12-05 that the class is
  one WP. Seven readers compute a σ: `fullprof_ins0` restates the Poisson rule, and six
  derive it from a counting time or a scale. The probes are in
  `~/.cache/ghostshift/rietx/wp-file-sigma/`. *Next:* choose among the four options.
