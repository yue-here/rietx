# WP-2074 — The report says where the residual is structured: a structured-residual scan, the background's bulge, a replica scan on isolated lines

Milestone: unscheduled · Status: 🔄 2026-12-25 — three readings landed (#2119), under the names Yue ruled; the bulge under a line not built, by Rule 5; split_lines and stack_residuals wait for a case
Track: Render what the fit already knows
Depends on: — (2004 soft: the report's tiers and thresholds land there first; 2339 soft: the auto P-spline's low-edge error is what every row meets first)
Priority: P3 2026-11-28 — a view over what the fit already knows: on-demand functions over stored curves, no action, no code; the surface was ruled 2026-11-17 (#1585), the tier-3 choices are still owed

## Goal

A FitReport states, as numbers in data units, where its residual is structured and how large
that is, how far the fitted background bulges above its own lower hull, and which isolated
lines carry a shifted copy of their own profile. Nothing in the fit changes and no code fires.
*Since 2026-11-17:* each of these is a function a caller or agent runs on demand, and the
report prints no row for them by default (Yue's ruling; see the decision below).

## Context

**Source.** Three proposals from one study of slight misfits (mustachefeeling, 2026-10-29),
filed separately and combined here because they share one seam (`report/`, reading the stored
`y_obs`, `y_calc`, σ and ticks), one fixture set and one maintainer decision:
- #1215: a multi-scale coherent-residual scan with edge windows, a whole-pattern Σz/√N, the
  analytic null printed beside χ²_red and DW, and a background-bulge row;
- #1216: a replica scan on isolated lines, plus an on-demand `split_lines`;
- #1218 row S1: a residual stack over a series, `rx.stack_residuals`. Gated (last task).
The other parts of those issues went elsewhere: #1215's `AIR_SCATTER_UNDECLARED` retext to
WP-2005; #1218's replicate lack-of-fit (S2) to WP-1325.

**Checked against the tree at d87c8cc91.** `BackgroundEvidence` (`report/schemas.py:716`)
carries `rwp`, `rwp_background_subtracted`, `background_share`, `off_region_durbin_watson`,
`absorption` and `worst_absorption`; no coherent-residual or bulge field. No `line_shape`,
`replicas` or `split_lines` exists in `report/`. `report/background._pooled_durbin_watson`
already pools DW within contiguous runs, the per-run rule the scan proposes.

**What the issues measured** (their tables; not re-run in triage).
- Scan, synthetic (family A cubic perovskite capillary; family B rutile Bragg–Brentano Kα1+2;
  one source): a half-absorbed hump reads +36σ at 10° against a white-noise 99 % point of 4.0,
  +3.5 % of the background; exact-model nulls 0/20 and 0/20. With `auto_background`'s P-spline
  clean patterns fire 17/20 and 20/20, caused by a real low-edge error (#833's comment).
- Scan, four public patterns in the tree (SRM 660c, FAP, SRM 1976a, 11-BM LaB6 660a): far above
  the null on every one (+25σ at 10°). **So on real data the significance column says nothing
  χ²_red does not; the content is the span, the effect in data units and the on-peak share.**
- Bulge: 2.3 / 9.8 / 41 / 82 % above the hull for a hump at 0.1-1.2 × mean background; clean
  ≤ 0.33 %. The 11-BM capillary reads 45.6 % at 29.4°, 18.5 % of background counts, no code
  firing. The width skip (`HUMP_MIN_WIDTH_MULT` × FWHM) is unmeasured; without it a measured
  blank's sharp line reads as a 185 % bulge.
- Replica scan: synthetic 5 % second line flags 3-4 of 11 lines; Kα-doublet null 1 of 60. On
  the four public single-phase standards it flags 8/14 to 18/18 lines at 1-4 % of the line,
  mostly low-angle: line-shape tails the model lacks. **The pattern-level count cannot tell a
  5 % component from the instrument's own line shape**; only the same table on a calibrant from
  the same instrument can (`split_lines(calibrant=)`).

**Rules.** Each row reports and decides nothing: Rule 1's third kind. Rule 4's new-output test
holds only if each row carries its effect size in data units, so a reader can write the next
call. Not WP-1130 (🛑): the bulge is a shape fact about the fitted curve, not a model-free
background level. Tiers per the issues: statistics 2 (Naus 1982; Siegmund & Worsley 1995;
Davies 1977/1987; Benjamini & Hochberg 1995), nulls 1, the scale set, edge widths, on-peak cut,
isolation radius, 20σ floor and δ range tier 3 until ruled.

**Decision for the maintainer** (value judgement; the brief's trigger). Whether the report
grows always-printed residual-structure rows at all, given that on every real pattern measured
the scan is never quiet and the replica count is never zero. Options: always on (as proposed),
on demand only (a function a caller or agent runs), or the bulge alone always on. WP-2037's
"attention is a cost" ruling bears on it. Then the tier-3 choices, dated.

*Decided 2026-11-17 by Yue: on demand only.* The scan, the bulge and the replica table are
built as on-demand functions with no always-printed rows. Recorded in the maintainer's note on
#1585 (2026-11-17, "WP-2074, accepted by Yue") and in `### Inherited` below. The grounds: on
all four real patterns the scan is never quiet and the replica count is never zero; WP-2037
made quiet the default; the 2026-11-03 reversal ruled out summary lines that restate what a
reader inspects. The tier-3 choices are not decided. The ruling says their constants come back
as rows later.

### Inherited

- 2026-11-16, from the issue triage (issue #1568): the off-region residual per
  region, head (first 10 % of the fitted range), middle and tail (last 10 %),
  each with three numbers: the RMS of the binned mean z over off-peak channels
  (the range cut into 40 equal bins; off-peak = more than 3 FWHM from every
  reflection, with a valley fallback where a bin holds fewer than 3), the worst
  bin (signed mean and 2θ), and a wave count; printed beside
  `worst_absorption`. It is #1215's edge window in a simpler form, report only.
  The issue's measurement (seven public patterns in the tree, five backgrounds
  each, at 740931532; not re-run in triage): the ranking of backgrounds within a
  pattern matches a refiner's read on five of seven; no threshold holds across
  patterns (SRM 660c's tail at 0.6-1.0 σ went unflagged, SRM 1976a's at
  1.0-1.2 σ in arms B and D (0.57 in C) was flagged); the one miss, Cr₂WO₆ with a
  P-spline at λ = 0.01, is ranked best by every residual measure and caught by
  `BACKGROUND_ABSORPTION` alone (`worst_absorption` 0.157 against 0.074-0.083).
  So a residual row read alone rewards an over-flexible background, which bears
  on this WP's open ruling. A tail row must print its worst bin's on-peak share
  and the nearest lines' residual: on SRM 1976a every background under-fits the
  116-118° cluster by up to +8σ and the background rises under it. Its three
  open questions join the tier-3 choices: region width and bin count against
  #1215's 1° and 3° windows; the valley fallback's misfit or "no off-peak
  channels"; these rows here or in the summary line now. From #1569:
  `worst_absorption` is blind to a held background curve, so the pair cannot be
  read together on a held-SNIP fit. Checked against the tree at bc77a934e:
  `BackgroundEvidence` (`report/schemas.py:777`) carries the whole-pattern
  off-region χ²_red and Durbin-Watson and `worst_absorption`, and no per-region
  field; `report/background.py` builds one off-region mask over the whole range.
  No other open WP owns a residual row.
  **Accepted by Yue, 2026-11-17:** the coherent-residual scan, the bulge and the
  replica table are built as on-demand functions with no always-printed rows
  (#1215, #1216, #1218, and #1568 by this fold), since on all four real patterns
  the scan is never quiet and the replica count is never zero, WP-2037 made
  quiet the default, and the maintainer's 2026-11-03 reversal ruled out summary lines
  restating what a reader inspects. Their tier-3 constants come back as rows
  later. This settles the "always on, on demand, or the bulge alone" decision
  above for the per-region rows too.

## Non-goals

- Any `Diagnostic` code, threshold or action.
- `too_stiff` and the other report gates: WP-2004.
- `AIR_SCATTER_UNDECLARED`'s text: WP-2005.
- An asymmetry column with FCJ off: WP-2054. The SRM 1976a small-δ hits (up to 47 % at
  0.3 FWHM) are likely width or asymmetry. *Superseded in part 2026-12-09:* WP-2054 closed
  2026-11-05 on the FCJ column at a nominal aperture and built no width or odd-term
  decomposition, so no WP owns that nuisance question now; the replica scan keeps #1216's
  set (amplitude, shift, linear baseline) and its docstring names the blind spot.
- The auto P-spline's low-edge error: WP-2339 (moved from WP-1931, 2026-12-06).

## Tasks

- [x] The maintainer's ruling on surface (always on, on demand, bulge only): on demand only,
      Yue 2026-11-17 (#1585).
- [x] The tier-3 choices; rows into `_audit` with tiers. Settled by Claude 2026-12-09 under
      the funnel with a blind check (handover entry): degrees for the scan widths, net line ≥ 1σ
      for "on peak", a 3.5-FWHM replica window, the analytic null, #1215's edge windows over
      #1568's per-region rows, #1216's nuisance set. Thirteen rows in `rietx._audit`.
- [x] Null spreads of χ²_red (√(2/(N−P))) and DW (2/√N): fields on the on-demand
      `StructuredResidual`, printed nowhere (settled by Claude under the 2026-10-23 ruling).
- [x] Structured-residual scan + edge windows + Σz/√N with the counts-σ offset, per contiguous
      fitted run: `rietx.report.structured_residual`, with the Siegmund tail as its null.
- [x] Bulge: `rietx.report.background_bulge`. The width skip measured on 11-BM Si 640c with
      the Kapton blank held: the blank's noise spikes are skipped, its halo is reported.
- [x] Replica scan on isolated lines: `rietx.report.replica_scan`; blind spots in the docstring.
- [x] *Not built, 2026-12-25 (settled by Claude under Rule 5, "nothing is built before a case
      needs it"; handover entry).* The bulge under a sharp line: `background_bulge` reads each hull stretch from its
      highest point, so a line on a broad hump takes the reading or hides it (review
      finding, 2026-12-09). A grey opening at `HUMP_MIN_WIDTH_MULT` line widths before
      the hull is one fix; it changes what `n_narrow` counts.
- [ ] `split_lines(result, lines=, calibrant=)`: open. A calibrant comparison runs today as
      `replica_scan` on both fits; the refit, the per-family table and the name wait for a case.
- [ ] Gated: `stack_residuals` over a series (#1218 S1), only after a planted broad-overshoot
      case and one real series are measured.
- [x] Cost: on demand, outside the report build. Measured on five standards (5 332-116 001
      channels): scan 2-41 ms, bulge 4-224 ms, replica 24-347 ms.
- [x] Tests on both synthetic families (`tests/test_residual_structure.py`) and two public
      standards, slow, + PNGs to `tests/output/`; five standards read in the handover entry.
- [x] Skill: none. No report row gains a name; the functions are documented in the manual's
      report-evidence page.

## Acceptance

Exact-model nulls stay under their 99 % point on ≥ 19/20 per family; the planted hump, edge rise
and 5 % replica arms read as the issues report; the bulge on a measured blank's sharp line is
skipped. Every row prints its effect in data units.

```sh
.venv/bin/python -m pytest tests/test_fitreport_layers.py -n auto --dist loadgroup
.venv/bin/python -m ruff check src tests examples
```

## References

Naus 1982, JASA 77, 177; Siegmund & Worsley 1995, Ann. Stat. 23, 608; Dümbgen & Spokoiny 2001,
Ann. Stat. 29, 124; Page 1954, Biometrika 41, 100; Durbin & Watson 1950/1951; Hill & Flack 1987,
J. Appl. Cryst. 20, 356; Davies 1977, Biometrika 64, 247; Davies 1987, Biometrika 74, 33; Turin
1960; Benjamini & Hochberg 1995; Westfall & Young 1993; Nichols & Holmes 2002. Issues #1215,
#1216, #1218, #1219 (the series of proposals), #833 (comment), #1106 (comment).

## Handover log

- **2026-12-25** — The background's bulge under a sharp line stays unread, and nothing is built for
  it. The question asked first was Yue's: is this our call to make, and does a user need it?
  - *Who meets it.* Only a caller who holds a measured blank with a line taller than the hump under
    it. A Chebyshev does not draw a line that narrow, nor does a P-spline on `for_range`'s 5° knots.
    A declared hump or a manual curve is the caller's own drawing. A blank's line and its halo are
    the caller's own measurement, seen before the fit.
  - *Who asked.* Nobody: the source is a code review of this function (2026-12-09). FAP, the 11-BM
    LaB₆ capillary and NAC, fitted again today, have no narrow feature at all. The function prints
    nowhere by default.
  - *The listed fix does not work on the one real blank in the tree.* On `11BM_Kapton.xy` over
    10-45° the level is 24 counts. A 20-count hump, 6° wide, was added at 25°. The smoothed curve reads
    80 % above its hull. The function reads 333 %, and after a grey opening at four line widths
    (0.04°) 205 %. The hull runs along the lowest noise channels, and an opening keeps them. So the
    larger fault over a held blank is its counting noise, and a fix starts there.
  - *Done.* The docstring now says a height over a held noisy blank is not the hump's own, with
    those numbers. No behaviour changed.
  - *Settled by Claude* under `docs/DESIGN-RULES.md` Rule 5, *Direction*; no blind check, since a
    written rule decides it. The alternative: read the refined part of the background apart from the
    held curve, which has no noise. That is the design to start from if a case comes.
  - *What re-opens it.* A fit over a held blank where a caller has to know whether the refined part
    took up a hump.
  - *Next.* `split_lines` and `stack_residuals`, each only when its case comes.
- **2026-12-22** — The scan that says where a fit's residual has structure is now called
  `structured_residual`. Its first name used "coherent", which a diffraction reader takes
  for coherent scattering or a coherent domain size. The branch is merged with main.

  **Ruled by Yue 2026-12-22 ("go on all")**: rename `coherent_residual` to
  `structured_residual`, because "coherent" already means coherent scattering and coherent
  domain size to a diffraction reader. Keep `background_bulge` and `replica_scan`. Rename any
  result class or field that carries the old word. No release has shipped the functions, so
  no alias stays.

  *Done.* The function, its result class `StructuredResidual` (was `CoherentResidual`), the
  error texts, the manual's row and this file's header and tasks. No field carried the word.
  The entries below keep the names they were written with.

  *Measured* on the tree merged with main at 156d1d46a (`[dev]` venv, Windows 11, Python
  3.12.16). The table of 2026-12-09 was read again on its five standards, and every reading
  repeats: FAP's 10° window +24.8σ at 43-53°, 29 % of the background and 99 % on peaks; the
  11-BM capillary's bulge 45.6 % at 29.5°, 18.5 % of its counts; the replica counts 19/24,
  12/21, 36/66, 11/12 and 43/56. The times did not repeat. On this machine, loaded by other
  sessions, the replica scan of the 116 001-channel capillary pattern took 13-19 s, and 2.5 s
  with BLAS held to one thread, against 0.35 s on the Mac. The other four took 0.07-0.24 s.
  Its 2000-draw null is a matrix product that many BLAS threads contend for.

  *Next*: the bulge under a sharp line. `split_lines` waits for a case that needs the
  per-family table, and `stack_residuals` for its two measurements.
- **2026-12-09** — A caller can now ask a finished fit where its residual has structure and how
  large it is, without refitting. Three functions over the stored curves: a scan of the
  weighted residual at four widths, the background's rise above its own lower hull, and a test
  of each isolated line for a shifted copy of itself. None prints by default, per Yue's
  2026-11-17 ruling. On the public standards they reproduce the issues' own figures, for
  example FAP's misfit over 43-53° at 29 % of the background and the 11-BM capillary's
  background bulge of 45.6 % holding 18.5 % of its counts. They also confirm the issues'
  warning: on real data every reading is far above its null, so the content is where and how
  large, never whether. `split_lines` and `stack_residuals` are not built.
  *Done* (PR #2119): `src/rietx/report/residual_structure.py` (`coherent_residual`,
  `background_bulge`, `replica_scan`, exported from `rietx.report`); 13 rows in
  `rietx._audit` (9 tier 3 with the judge's approval, 4 tier 1);
  `tests/test_residual_structure.py` (20 fast, 2 slow); a section "Where the residual is
  structured" in `docs/docs/reference/report-evidence.md`. The Non-goals' WP-2054 pointer
  is marked superseded: 2054 closed 2026-11-05 without a width or odd-term decomposition.
  *Measured* (macOS arm64, worktree `[dev]` venv, Python 3.12; compare-page protocols,
  development data):

  | standard | N, runs | scan 10° (null 99 %) | bulge | replica at p<0.01, median amplitude |
  |---|---|---|---|---|
  | SRM 660c | 5332, 24 | not scanned; 0.3° +29σ (4.5) on a line | none | 19/24, 3.5 % |
  | FAP | 5750, 1 | +24.8σ (3.9), 43-53°, +29 % of bkg, 99 % on peak | 18.8 % at 121°, 16.5° wide, 1.3 % | 12/21, 1.9 % |
  | 11-BM LaB₆ 660a | 116001, 1 | +25.9σ (3.9), 10-20°, +14 %, 26 % on peak | 45.6 % at 29.5°, 31° wide, 18.5 % | 36/66, 0.9 % |
  | corundum (CPD) | 7251, 1 | +18.3σ (4.0), 39-49° | 59 % at 137°, 6.6 % | 11/12, 5.9 % |
  | NAC + CaF₂ | 22003, 1 | not scanned (22° run) | 12 % at 15°, 6.6 % | 43/56, 1.1 % |

  Cost per call: scan 2-41 ms, bulge 4-224 ms, replica 24-347 ms (5 332 to 116 001 channels).
  A 2000-draw Monte Carlo scan null took 13.3 s on the 116 001-channel pattern; the analytic
  tail that replaced it is held within 0.15 of a 4000-draw Monte Carlo on five configurations.
  Width skip on a real measured blank (11-BM Si 640c, Kapton blank held, Chebyshev 3): five
  features 0.001-0.004° wide, the blank's own noise, are skipped; the Kapton halo at 5.12°
  reads 184 % above the hull, 0.59° wide, and is kept. That halo is very likely #1215's
  "185 % bulge from a measured blank's sharp line": at about sixty Si line widths no width
  skip can remove it, and it is a true fact about the fitted curve, so the docstring says
  a declared blank's features read here. The acceptance line "the bulge on a measured blank's
  sharp line is skipped" holds for the blank's narrow features only.
  *Settled by Claude* (funnel step 3, blind `decision-check`, which agreed on every pick):
  null spreads of χ²_red and DW as fields on the on-demand result, printed nowhere (2026-10-23
  ruling; alternative: always printed); #1215's edge windows over #1568's per-region rows
  (close call: #1568 is the only measurement against a refiner's read; the edges reuse the
  scan's null and cover exclusion borders); scan widths in degrees (alternative: FWHM
  multiples; `scales_deg=` takes either); "on peak" = net line ≥ 1σ (alternative: Layer 0's
  regions, which read 37 % on a window centred on a line); replica window and isolation 3.5
  FWHM (alternative: #1216's 2.5, where amplitudes read up to 35 %); the analytic null
  (alternative: Monte Carlo, 13 s); #1216's nuisance set (alternative: add width and odd
  terms); 99 % and 1 % levels kept; `split_lines` deferred.
  *Question for Yue* (his trigger: a public API name with no standard term, rulings.md
  § Delegations): the three names, `rietx.report.coherent_residual`, `background_bulge` and
  `replica_scan`. They sit beside `cumulative_delta_chi2` and `split_localisation`, off the
  top-level `rx.`. The checker notes "coherent" collides with coherent scattering and the
  package's "coherent domain size". A rename is cheap until a release ships them.
  *Generality*: the `generality-review` judge's verdict lines, quoted unedited (its
  per-question tables are not repeated here).
  `EDGE_WIDTHS_DEG` **holds**; `NULL_LEVEL` **holds**; `ON_PEAK_NET_SIGMA` **holds** ("One
  quoted comparison in the evidence is not like for like and should be reworded": reworded);
  `REPLICA_COUNT_LEVEL` **holds**; `REPLICA_DELTA_FWHM` **holds**; `REPLICA_LINE_FLOOR_SIGMA`
  **holds**; `REPLICA_WINDOW_FWHM` **holds** ("The row should say in so many words that the
  other four are its held-out cases": now says so); `SCAN_MAX_RUN_FRACTION` **holds**;
  `SCAN_SCALES_DEG` **holds**; `RUN_GAP_NEIGHBOURS`, `RUN_GAP_STEPS`, `_NU_RHO` (tier 1)
  **hold**; the inline 8-channel guard, the nearest-tick width, the seed and the bisection
  **hold**. `NULL_DRAWS` (tier 1) **weak**: "The bar holds for each line's p value. The same
  draws also set a floor on the BH q". Author: the floor L/(NULL_DRAWS + 1) is now stated on
  `ReplicaLine.q_value`. `HUMP_MIN_WIDTH_MULT` reused as the bulge's width skip **weak**: "on a
  nanocrystalline specimen … the halo is dropped as narrow". Author: nothing is dropped now;
  a narrower feature goes to `BackgroundBulge.narrow` with its position and size. The row
  itself stays on `UNAUDITED_BASELINE`, owned by WP-2002's walk of `strategy/`.
  *Code review*: `/code-review high --fix` found eight. Seven fixed: the binomial
  tail overflowed past about 1030 lines (now `scipy.stats.binom.sf`); a line inside or across
  an excluded region was read on one flank (now skipped); `on_peak_share` read 0.0 with no
  background (now `None`); a non-positive width (now refused); a negative dof; two docstrings.
  Declined as a fix, kept open as a task: a sharp line on a broad hump takes the bulge's
  reading or hides the hump (a grey opening before the hull is one fix). The replica counts
  above were re-read after the excluded-region fix and did not move.
  *Gates*: fast selection 17 365 passed, 497 skipped, 31 xfailed, 0 failed (macOS
  arm64, worktree `[dev]` venv, Python 3.12, through the shift's suite queue; 13 min). The new
  file adds 23 fast cases (16 functions, 6.75 s in all by `tests.added_test_times`) and 2 slow
  cases (3-4 s each, a real fit apiece, hence slow). `tests.reader_output` exit 0, unchanged
  against the merge-base 1a814fc2d. ruff clean; `test_docs_consistency.py` and
  `test_manual.py` 127 passed, 1 skipped; Vale clean on the edited page. Full suite not run:
  nothing a fit computes changed.
  *Next*: Yue's answer on the names (rename in one commit if he picks others). Then
  `split_lines` only when a case needs the per-family table; `stack_residuals` stays gated on
  a planted broad-overshoot case and a real series.
- **2026-11-28** — Post-merge bookkeeping for PR #1585, merged on 2026-11-28 as merge commit
  fa28c2fc4. That PR folded issue #1568 into this WP's `### Inherited` and recorded Yue's
  2026-11-17 acceptance there. This entry marks the WP's open decision as decided. The report
  grows no always-printed residual-structure rows; the scan, the bulge and the replica table
  become functions a caller or agent runs. The tier-3 choices stay open.
  *Done* (PR #1888, docs only): the decision paragraph marked decided, with where the ruling
  is recorded; a dated note under the Goal; the first task split into its decided half (ticked)
  and the tier-3 half (open); the Priority line re-dated, tier unchanged. What decided it: the
  maintainer's note on #1585 of 2026-11-17, posted from Yue's account, files the WP-2074 item
  under "Yue's rulings" as "accepted by Yue". The parallel note on #1582 files Claude's
  settlements under a separate heading. Yue's 2026-11-23 review of #1585 said marking the
  paragraph decided falls to us after the merge.
  *Not settled by the ruling's text:* whether task 2's null texts beside χ²_red and DW are
  always-printed lines the ruling excludes. Read that before building task 2.
  *Next:* the tier-3 choices (scale set, edge widths, on-peak cut, isolation radius, 20σ floor,
  δ range, and #1568's region width and bin count), then the functions. WP-2004 and WP-1931
  are the soft dependencies to check first.
- **2026-10-31** — created from the issue triage (#1215, #1216, #1218 S1). No open WP owns a
  residual-structure row: WP-2004 tiers existing gates and adds none; WP-2054 owns the
  asymmetry direction only; WP-1931 owns the auto background's order; WP-1977 owns Layer 0's
  unmatched-peak rule.
