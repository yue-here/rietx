# WP-2113 — a background band read as unmatched peaks

Milestone: unscheduled · Status: ✅ 2027-01-02 — opt-in `size_background=True` sizes the validation's Chebyshev background from the data; the default fits it as declared (ruled by Mike on #1472)
Track: What fires, and what stays silent
Depends on: —

## Goal

A smooth band of background misfit in an indexing validation fit is not counted as dozens of unmatched
observed peaks, so `unmatched_observed` and `INDEX_IMPURITY_LINES` mean what a reader takes them to
mean: lines the cell does not own.

## Context

**Source.** Issue #1382, finding 1, left open when WP-1909 closed (PR #1380). Its finding 2 went to
WP-2078.

**Measured at `541f0daf7`** (`[dev]` venv, arm64 Mac): `tests._synthetic_silicon.silicon_pattern("steep")`,
a background falling from about 2300 to about 800 counts over 11-22°.
`rx.index_pattern(peaks, data=data, instrument=rx.Instrument.bragg_brentano(radiation="CuKa"),
two_theta_limits=(10.0, 110.0), preset="quick")` ranks cubic F a = 5.431 Å first, 8 of 8 lines, found
by all three engines. Its validation fit reports Rwp 0.0981, GoF 3.42 and **72 `unmatched_observed`**,
starting at 10.03°, on a pattern with no line below 28.4°. The next two candidates report 67 each. The
issue's reading matches: Δ/σ runs from about +10 at 10-17° to about −9 at 22-26° and +5 again above 108°.
Its plot is `tests/output/indexing_silicon_steep_validation.png`, once #1380 has landed the writer.

**The seam.** `indexing/workflow.py`, `validate_by_lebail`: `validation_plan(...)` chooses the fit, and
`build_layer0(result).unmatched` supplies the count (kind `unmatched_obs`). Layer 0 reads a residual
channel at Δ/σ ≥ 5 with no tick within 0.08° as a peak, one row per local maximum, so a band gives many
rows. `indexing/diagnostics.py` turns the count into `INDEX_IMPURITY_LINES`, whose suggestion ends "If
most of the pattern is unmatched, treat the cell as wrong". `consensus.py` deliberately does not read the
count, which is why the ranking does not move.

**What exists beside it.** WP-1977 (closed) gave each residual peak flank evidence, which covers the flank
lobe of a *profile* misfit, not a smooth band of *background* misfit. WP-1542 is about a Le Bail background
left at its seed, and this validation is Pawley (`VALIDATION_MODE`). WP-2074 (closed 2026-12-26) reports on demand where a
residual is coherent, fires no code and does not change this count.

**Two routes, not yet compared.** Let the validation's background follow the data (a higher order, or the
P-spline). Or let the unmatched count require a peak's shape, so a run of channels along one band counts
once or not at all. The first changes a fit every `index_pattern` call pays for, and the second touches
Layer 0, which every report reads.

**Decided 2026-11-09 (Michael): route A.** The validation fit's background is sized with the existing
`auto_background(kind="chebyshev")` over the fitted range, once per `index_pattern` call. Grounds, from
task 1's table: on the steep silicon it takes the count from 72 to 0 and Rwp/GoF from 0.098/3.42 to
0.029/1.01, keeps all six planted impurity lines (two of them on the band), leaves the flat silicon
unchanged, and is machinery the package already has and has audited (B12), where route B adds a tier-3
constant to the Layer 0 every `FitReport` reads and leaves the validation at Rwp 0.098.

**Ruled 2026-12-25 (Mike, PR #1472): route A only when the caller asks.** Yue left the default to Mike on
2026-12-15 and kept the name `size_background=`. Grounds: on the eleven real datasets of the table the
crystal system ranked first is the same with and without it, and seven of them ran to the scan's cap of
16; and the sized background follows a broad hump, which then leaves the count (#1496's cases, measured on
synthetic patterns). It helps to reject wrong cells, so it stays as an option.

**Tier.** A shape test on the residual is new judgement: name the families (this silicon, the indexing
acceptance lists, and a two-phase list where the unmatched lines are real), with the known impurity as
the reference. It answers by kind 3: report the number with its meaning.

**Folded in from the former Inherited section; not consumed by route A, not measured under it (WP closed).** **2026-11-15, from WP-2041 (PR #1570): a third family, a strong line's tail past the fit's
  profile window.** Tutorial 03's synthetic aragonite (one phase, true Lorentzian X = 0.05),
  cut to 10-45° 2θ and indexed with the notebook's `spec`, ranks the true cell first and reports
  `unmatched_observed` 1, `INDEX_IMPURITY_LINES` "strongest region near 25.540°". That is the
  low-angle tail of the 26.22° line, the pattern's strongest. The Pawley validation's calculated
  curve is 211 counts (its background) from 25.42° to 25.60° and jumps to 268 at 25.62°, so the
  line's profile starts there. The truth over 25.42-25.60° is 251-282 counts, so 40-70 counts of
  tail stay in the residual, and a noise high at 25.54° (307 observed, 269 true) reaches Δ/σ 5.5.
  Over the full 10-80° range the same pattern reports 0 unmatched. Measured on `978bf43c1`, arm64
  venv `[dev]`, macOS; probe in WP-2041's handover entry. The tutorial now quotes this warning
  and says the region is the tail, so a fix here changes notebook 03's output: rebuild it with
  `examples/tutorials/build.py` and reread the paragraph after "The row also raises".
- **2026-12-10, from WP-1986 (guide 18): a real-data case, the shipped fluorapatite pattern.**
  `FAP.XRA`, `pick_peaks` over the whole scan (130 usable lines), `index_pattern` with
  `SearchSpec.from_formula("Ca5(PO4)3F", z=2, systems=("hexagonal", "trigonal"))` and `data=`.
  The true cell ranks first (a 9.375, c 6.890 Å, all three engines). Its validation fit reports
  Rwp 0.183 and **35 `unmatched_observed`**: 18 rows 0.1-0.6° apart over 15.04-18.78° (the scan
  starts at 15°), 6 near strong lines at 25.6-32.9° and 49.3°, and 11 over 115.7-130.0°. A
  user Pawley fit of the same cell (`pawley_default`, six Chebyshev terms, cell free) reaches
  Rwp 0.090 and leaves 12, ten of them on a drawn peak's flank and two at 129.1-129.2°. So the
  low-angle run looks like this WP's band, at the scan's start. The validation holds the cell,
  which also raises its Rwp; `validation_plan`'s docstring quotes 5 unmatched with widths free
  (WP-2011), so the count has moved since. Measured on `9b4230466`, arm64 venv `[dev]`, macOS.
  `docs/docs/guides/indexing.md` prints the validation Rwp but not the count, so a fix moves its
  quoted "Pawley Rwp" only if the Rwp moves.

## Non-goals

- The ranking, which this count does not enter.
- `FitReport` Layer 0 reading on an ordinary fit, unless the chosen route is there.

## Tasks

- [x] Measure both routes on the steep and flat silicon and on a two-phase list with real impurity lines: the count, the fit's cost, and whether a real line stays counted. (2026-11-08, table in the handover log; the choice between them waits on a ruling.)
- [x] Land the chosen route, with its `_audit` row. (2026-11-09: `_size_validation_background`, `validate_by_pawley(size_background=)`, `PawleyValidation.background_terms`; tier-3 action row, approval owed.)
- [x] Tests: the steep silicon reports no unmatched line below 28°, and a planted impurity line stays reported. PNGs to `tests/output/`. (2026-11-09: `tests/test_indexing_validation_background.py`, with the switch-off arm.)
- [x] Skill: the `INDEX_IMPURITY_LINES` row if its meaning changes. (2026-11-09: it does not, the count now means what the row says; its LaB6 measurement re-measured unchanged. No edit.)

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_peak_picking_flank.py tests/test_acceptance_indexing.py
```

## References

- Issue #1382; WP-1909; WP-1977; WP-2074.

## Handover log

- **2027-01-02** — the scan's scores travel with its pick, and the texts follow the third review of PR #1472.
  `background_selection` holds the `BackgroundSelection` the scan returned: on `IndexingResult` from
  `index_pattern`, which scans once for every candidate, and on `PawleyValidation` from a direct
  `validate_by_pawley`. It is `None` where nothing was scanned, the scan raised, or no fit ran. Design
  rule 1 has a pick return its ranking, so the field was adopted under that rule. Mike has not looked at it.
  No number, threshold, message level or default is new. The note of a failed scan now says first what was
  fitted, then why. The schema note is under 0.65 and the milestone entry in v1.16, since 1.15.0 shipped
  without this work. `reference/indexing.md` had about 160 characters left under its page cap, so its
  section "What a size cap left out" moved unchanged to `reference/indexing-evidence.md`.

  *Reviewed.* Two notes said something false and are fixed, each with a test that failed first. With as many
  terms declared as the scan gives, the cap note said to declare fewer, which with the option still on fits
  the scan's 16 again; it now says to leave the option out too. After a fit that raised, both notes still
  said what had been fitted; they now need a fit that ran. Found and left as it is: `peak_mask` takes a
  sharp rise at the start of the range for a peak, so the scan stops early and says nothing. On synthetic silicon with
  such a rise (2000 to 20 000 counts, 1/e in 1 to 1.5°) it chose 10 or 11 terms and left 3 to 57 unmatched
  lines on the true cell, where 16 declared terms left 0 to 2 and a range starting at 16° left none. The guide
  says so. The scan also reads a hump declared as a `HumpComponent` as background, and takes more terms than
  it needs; the unmatched counts did not move (0, and 6 with six lines planted).

  *Not covered here.* Layer 0 reads every maximum of a smooth band of misfit as a peak, in every report and
  not only in this check. That wider cause has no owner yet: WP-2074 closed without it, and the rest of #1382
  is left to Yue.
  *Next:* nothing here.
- **2026-12-25** — the sizing is opt-in (PR #1472, the ruling under Context). `size_background=False` is the
  default of `index_pattern` and `validate_by_pawley`, and `rietx index --size-background` asks for it; a
  call that says nothing returns what `main` returns. Declared as `flag_contamination` is (a keyword, a
  command-line flag, refused where it would change nothing, a call-time input in
  `tests/test_search_controls.py`), and off by default as `freeze_profile` is. `background_terms` is now `None`
  unless the caller asked. The action row is at tier `caller`, so it needs no dated approval. Main withdrew
  `INDEX_IMPURITY_LINES` (WP-2007), so the band shows only in `unmatched_observed`. The entries below
  describe the default this ruling replaced; two of their counts are corrected in place (9 of 11 datasets
  fell, seven stopped at the cap).

  *Measured* for the ruling (#1496's cases, 2026-12-18, synthetic patterns with counting noise, three seeds
  each, 492 fits; `validate_by_pawley` with and without the sizing on the branch of that day, where sizing was
  the default). Counts are `unmatched_observed`, declared terms → sized.

  | planted | configurations | declared → sized | reading |
  |---|---|---|---|
  | hump 10° wide, 300 counts (about 9σ) | flat at 25° and 40°, steep at 40° | 20-21, 44-50, 62-68 → 0 | hidden on every seed |
  | hump 5° wide or 1000 counts | 11 | 23-87 → 0-41 | kept on every seed in eight; hidden on one seed of three in the others |
  | line 1-2° wide, 8σ or more | 24, off the band | 5-32 → 7-25 | kept |
  | line 1-2° wide, 4-5σ | 12, off the band | 0-20 → 0-4 | hidden on some seeds in five, revealed in two |
  | line 1° wide in a 5° window | 4 | 4-9 → 0-6 | hidden on one seed of three in three of them |
  | cell 1 % off, LaB6, steep and exponential | 4 (12 patterns) | told from the truth in 3 of 12 → 12 of 12 | the truth read 36-65 with three declared terms, 0 sized |

  "Told from the truth" was fixed beforehand: at least 10 more lines than the true cell, and more than 20.
  The cap note does not mark a hump: it fired on a steep pattern without one, and was absent on two of three
  seeds where one was hidden at 15 terms.

  *Reviewed.* A fresh defect read found four things now fixed and tested: appended terms inherited a declared
  `vary=False` and never refined; the cap note sent a reader with 16 or more declared terms to compare two
  identical fits; `plot_indexing` scanned again over the whole pattern instead of taking the recorded count;
  and a run cancelled during the scan kept a note about a background nobody fitted.
  *Next:* nothing here. The band in every other report has no owner yet (see 2027-01-02).
- **2026-11-09** — closed (PR #1472). An indexing run no longer reports dozens of impurity lines on a pure
  phase because the validation fit's background could not follow the data: the fit now takes its
  background's flexibility from the pattern, through the order scan the package already has, once per run.
  On the steep silicon the true cell's 72 phantom lines are gone and six planted impurity lines all stay
  reported; on the real known-cell corpus no rank, grade, status or absent count moved, and the unmatched
  counts fell on 9 of 11 validated datasets. What it costs: the scan returns its cap of 16 on most real
  patterns, the evidence is one synthetic family plus that corpus, and the action is a tier-3 row that waits
  for the maintainer's approval.

  *Done.* Route A, ruled by Michael 2026-11-09 (recorded under Context): `_size_validation_background`
  (`select_chebyshev_order` over the fitted range, never below the declared order, any other background kind
  or a failed scan left as declared), called once by `index_pattern` when a candidate will be validated and by
  `validate_by_pawley` unless `size_background=False`; `PawleyValidation.background_terms` (schema 0.63 note;
  thresholds 1.13, 1.12 having shipped in 1.11.0); tier-3 action row on that field with `PawleyValidation` in
  `RECORD_SCHEMAS` and its other 19 fields in `OTHER_RECORD_FIELDS`; manual table row and paragraph in
  `reference/indexing.md`; skill API index regenerated (both copies); release note; indexing CLAUDE.md clause;
  the gallery sidecar records the order; `tests/test_indexing_validation_background.py` (4 tests, PNGs
  `indexing_silicon_steep_{validation_sized,planted_validation}.png`). The module table re-measured unchanged;
  its wrong-metric absent count was misquoted as 14/28 and reads 14/30 either way.

  *Measured* (`[dev]` venv, macOS arm64; the workstation did not answer, so
  the Mac). `tests/test_acceptance_indexing.py` on the tip: 45 passed (780 s, `-n 4`, alone). Control arm, the
  same file on base `5ae35232c` in a detached tree with its own venv: 45 passed (1022 s). Ranked-first
  candidate, base → tip, from the gallery sidecars: brucite unmatched 11 → 7, corundum 34 → 31, corundum_shift
  12 → 11, FAP 7 → 7, fluorite 5 → 3, LaB6 16 → 15, LaB6 calibrated 17 → 18, magnetite 4 → 0, NAC 171 → 106,
  zincite 8 → 5, zircon 10 → 9; Rwp down on every one (NAC 0.126 → 0.123, magnetite 0.180 → 0.164); order
  16 on the other seven, 15 on both corundums, 10 on both LaB6; system, centring, confidence, status and
  `predicted_but_absent` identical on all eleven. Fast suite (`-m "not slow"`, `-n 4`): 6 failed, 14339 passed,
  415 skipped, 32 xfailed (757 s); five of the six fixed in `4bec49cb1` and the WP index regenerated (the
  re-run of those files: 253 passed, 1 failed), the sixth is the audit approval. The 4 added tests cost
  0.94 s together (`tests.added_test_times`). Touched area before the review: 453 passed. ruff clean, Vale
  0 errors, `test_docs_consistency.py` 25 passed, `tests.reader_output` exit 0 (unchanged).

  *Code review* (`/code-review high --fix`, 9 findings): applied four (scan called directly, skipping
  `diagnose()` and a process-wide warnings filter on the GUI's worker thread; any scan failure keeps the
  declared background; a failed fit records its terms; no scan when nothing is validated), and the appended
  terms now carry the declared `vary` flag. Declined: 16 terms on a narrow window (a physics question, #1496);
  Layer 0's band counting for every `FitReport` (no owner yet, see 2027-01-02).

  *Generality* (`generality-review`, run on the branch before the row was added; summarised): the action
  **weak** (one synthetic family, LaB6 a null arm, the scan mostly at its cap on real data and the cap's
  "says so" ground not met here); the missing row **fails** (owed as a tier-3 action; added); unanimity
  **weak**, with two dissenters named: a refiner whose second-phase evidence is an amorphous hump, which a
  polynomial may absorb, and one with dense weak organic lines who keeps a Pawley background stiff. Author's
  answer: the row is added at tier 3 without `approved`; the real-corpus control above is the second family
  set; the four unmeasured cases are #1496.

  *Next:* Yue rules on the tier-3 row (approve, or name the measurement it needs; #1496 lists four). The Layer 0
  band in every other report has no owner yet (see 2027-01-02).
- **2026-11-08** — measured both routes, landed nothing (PR #1472, draft). Tree `63d7c120a`, `[dev]` venv,
  arm64 Mac. Candidate: the cubic F a = 5.4311 Å cell `index_pattern(..., preset="quick")` ranks first on the
  steep silicon (72 unmatched, Rwp 0.0981, reproduced), validated with `validate_by_pawley(..., peaks=,
  two_theta_limits=(10, 110), with_result=True)`. Route A swaps `Instrument.background` before the fit; route B
  re-reads the default fit's residual with `find_peaks(..., prominence=5)` (B1; adding a 0.5° cap on the width at
  half prominence changed one row by one). "+imp" plants six pseudo-Voigt lines (FWHM 0.06°, 400-1500 counts,
  Poisson seed 2) at 20, 24, 35, 41, 52 and 63°; 20 and 24° sit on the band.

  | pattern | route | bkg terms | unmatched | below 28° | planted kept | Rwp | GoF |
  |---|---|---|---|---|---|---|---|
  | steep | default Chebyshev | 4 | 72 | 56 | — | 0.0981 | 3.42 |
  | steep | A: `auto_background(kind="chebyshev")` | 16 | 0 | 0 | — | 0.0289 | 1.01 |
  | steep | A: Chebyshev 12 | 12 | 0 | 0 | — | 0.0295 | 1.03 |
  | steep | A: `auto_background()` P-spline, λ 1 | 15 knots | 16 | 16 | — | 0.0450 | 1.57 |
  | steep | B1: prominence ≥ 5σ | 4 | 5 | 0 | — | 0.0981 | 3.42 |
  | steep+imp | default | 4 | 73 | 55 | 6/6 | 0.1028 | 3.59 |
  | steep+imp | A: auto Chebyshev | 16 | 6 | 2 | 6/6 | 0.0454 | 1.59 |
  | steep+imp | A: P-spline | 15 knots | 20 | 16 | 6/6 | 0.0566 | 1.98 |
  | steep+imp | B1 | 4 | 10 | 2 | 6/6 | 0.1028 | 3.59 |
  | flat | default, A (all three), B1 | 4/5/12/15 knots | 0 | 0 | — | 0.027-0.030 | 1.00-1.12 |
  | flat+imp | default, A (all three), B1 | 4/5/12/15 knots | 6 | 2 | 6/6 | 0.040-0.042 | 1.49-1.57 |

  Cost: every validation fit took 0.06-0.11 s whichever background (eight reflections; real patterns not timed),
  and `auto_background` takes 0.02-0.04 s, paid once per `index_pattern` call since it reads the data only. B1's
  five steep rows all sit above 49° (four of them 49.16, 59.57, 66.53 and 108.28°, the last in the band's
  upper end); their cause was not read.
  Reading: route A with the existing data-sized Chebyshev (`auto_background`, BIC + Durbin-Watson) removes the
  band entirely, keeps every planted line including the two on the band, and is machinery the package already
  has; the P-spline at its default λ is too stiff for this band. Route B also keeps every planted line but adds
  a tier-3 constant to the Layer 0 every `FitReport` reads, and leaves the validation at Rwp 0.098.
  **Question for the maintainer:** land route A (validation background sized by
  `auto_background(kind="chebyshev")` over `two_theta_limits`, once per call), which changes a fit every
  `index_pattern` call pays and the validation Rwp/GoF each candidate reports, or route B, or neither? Not
  measured yet, and owed before either lands: `tests/test_acceptance_indexing.py` under the chosen route (the
  ranking does not read the count, but the grade's inputs were not checked). Next: the ruling, then tasks 2-4.
  Probe script kept outside the repo (maintainer-local scratch).
- **2026-11-05** — created, from the 2026-11-05 issue triage (issue #1382, finding 1). Checked against the tree at `541f0daf7`: reproduced to the issue's numbers, 72 unmatched at Rwp 0.098 and GoF 3.42; no open WP owns it: WP-1977 is closed and covers flanks, WP-1542 is the Le Bail route, and WP-2074 fires nothing. Next: measure the two routes.
