# WP-2074 — The report says where the residual is structured: a coherent-residual scan, the background's bulge, a replica scan on isolated lines

Milestone: unscheduled · Status: ⬜
Track: Render what the fit already knows
Depends on: — (2004 soft: the report's tiers and thresholds land there first; 2339 soft: the auto P-spline's low-edge error is what every row meets first)
Priority: P3 2026-11-28 — a view over what the fit already knows: on-demand functions over stored curves, no action, no code; the surface was ruled 2026-11-17 (#1585), the tier-3 choices are still owed

## Goal

A FitReport states, as numbers in data units, where its residual is coherent and how large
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

- **From WP-2113 (2026-11-09).** Layer 0's `unmatched_obs` reads every local maximum of a smooth Δ/σ ≥ 5
  band as its own observed peak, so a background a fit cannot follow reports dozens of lines (72 on the
  steep synthetic silicon under four Chebyshev terms). WP-2113 fixed the indexing validation only, by
  sizing that fit's background from the data; every other `FitReport` under a stiff declared background
  still counts the band. A coherent-residual scan that names the band would let Layer 0 count it once,
  or not at all, for every caller (the code review's altitude finding on PR #1472).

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
  0.3 FWHM) are likely width or asymmetry; whether the replica scan's nuisance set holds
  2054's width and odd terms is a question for both.
- The auto P-spline's low-edge error: WP-2339 (moved from WP-1931, 2026-12-06).

## Tasks

- [x] The maintainer's ruling on surface (always on, on demand, bulge only): on demand only,
      Yue 2026-11-17 (#1585).
- [ ] The tier-3 choices; rows into `_audit` with tiers.
- [ ] Null texts beside χ²_red (sd √(2/(N−P))), DW (≈ 2/√N) and the off-region pair: text only.
- [ ] Coherent-residual scan + edge windows + Σz/√N with the counts-σ offset, per contiguous
      fitted run; cached Monte Carlo null (or the Siegmund–Worsley tail, as ruled).
- [ ] Bulge row, with the width skip measured on a measured-blank case before it lands.
- [ ] Replica scan on isolated lines, and `split_lines(result, lines=, calibrant=)`; blind spots
      (asymmetry 0.01, split 3e-4) in the docstring.
- [ ] Gated: `stack_residuals` over a series (#1218 S1), only after a planted broad-overshoot
      case and one real series are measured.
- [ ] Cost: within WP-1335's budget (the issues quote 0.15 s first call, then < 1 ms; 7 ms for
      9 lines).
- [ ] Tests on both synthetic families and the four public patterns + PNGs to `tests/output/`.
- [ ] Skill: none unless a row gains a name an agent reads; then its reference row.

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
