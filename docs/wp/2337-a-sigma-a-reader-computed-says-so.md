# WP-2337 — a σ a reader computed says so

Milestone: unscheduled · Status: 🔄 2026-12-09 — claimed by @yue-here (ghostshift runner)
Track: What fires, and what stays silent
Depends on: — (2309 soft: its question 2 is this WP's origin)
Priority: P3 2026-12-05 — no fitted number moves (the weights match FullProf's); a label and two diagnostics name the wrong source of σ, and one suggestion steers toward a worse fit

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
- **B. Kind B keeps its label, and the dead-channel gate declines it.** This was the
  checker's option (b), and the author adopted it. The author had sent the gate to Yue
  as option 2, on the premise that only a stored field could carry the fact. The
  checker showed a fact that is neither stored nor public, so the premise was stale.
  The label stays "σ from file" under WP-1003's documented meaning and the root
  invariant. The gate declines because of `dead_channels`' own docstring: under a
  Poisson-shaped σ "every low channel would look dead", and a derived σ is √(raw count)
  times a scale. The carrier is `PatternFormat.sigma_from_counts`, set on `uxd`, `ras`,
  `rasx`, `bruker_raw`, `xrdml` and `brml`. `read_pattern` stores the computed σ in a
  private attribute (`schemas.pattern._sigma_from_counts`), so a σ the caller assigns
  later is judged again. `CompiledModel.sigma_from_counts` carries it to the fit's gate.
  The class is closed in `background.diagnose` too. Its two other measures that read σ
  for what it says about the experiment, `counting_coverage` and the cutoffs' precision
  penalty, take the same σ. Before the change, a `_CPS` read reported a coverage plateau
  of 1/t, which says nothing about the detectors. Alternatives: option 2, option 3, and
  leaving the gate open. *Superseded in part, the same day:* the Context's claim that
  the coverage ratio is constant under a derived σ holds only where the scale is
  constant (the generality judge). An `.xrdml` with a counting time per point, or an
  `.xrdml` or `.brml` with an attenuator or absorber in part of the scan, has
  σ²/max(y, 1) = s, the scale itself, so declining coverage there loses a reading. It
  stays declined, settled by Claude under `counting_coverage`'s own rule, "nothing
  here looks at the intensities except through that ratio". The reading only restates
  the schedule the file already declares, and a correct σ is already the whole
  handling. The alternative was to keep coverage open on a varying scale, with a new
  marker saying the dead-channel test was not run.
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
- [x] The dead-channel gate, decided and tested on a derived σ. Done 2026-12-09: declined
      at read, at fit and in `background.diagnose`, with coverage and cutoffs beside it.
- [x] Tests: the pins listed above updated; a `uxd` `_CPS` and an Ins = 0 read assert the
      recorded σ source; `npm --prefix gui test` and a rebuilt dist if a GUI label moves.
      Done 2026-12-09: no GUI label moved, so neither GUI pin changes; each new gate test
      failed with the gate disabled.
- [x] Manual: `reference/project.md`'s `has_sigma` row, if its meaning moves. Its meaning
      does not move; `pattern-files.md`'s `Ins = 0` row and paragraph changed instead.
- [x] Skill: none expected. One row changed after all: `PATTERN_ZERO_WEIGHT_EXCLUDED` now
      names both readers (`diagnostics-reading.md`). The labels and the diagnostics are the package's own output
      (WP-1338).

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

- **2026-12-05** — created (ghostshift runner, filing only). A σ that a reader works out
  for itself now has a WP. Today the GUI calls it "σ from file", and on FullProf's Ins = 0
  files two checks either skip or blame the file. No open WP owns σ provenance. WP-2309
  is still open but asked for this as a separate WP. WP-1952's remaining task is the
  pdCIF naming. WP-2304 is closed. The shift lead settled on 2026-12-05 that the class is
  one WP. Seven readers compute a σ: `fullprof_ins0` restates the Poisson rule, and six
  derive it from a counting time or a scale. The probes are in
  `~/.cache/ghostshift/rietx/wp-file-sigma/`. *Next:* choose among the four options.
