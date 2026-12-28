# WP-2007 batch, part 1: the inventory, the proposed tiers, the clash table

What this folder holds: WP-2007's tasks 1, 3 and 4 done, and task 2's tiers *proposed*. **No row of the
audit table moved.** Every tier here is this WP's reading for the maintainer's batch (task 5), never a
ruling. It follows WP-2006's and WP-2005's part 1 (`../2006-batch/`, `../2005-batch/`).

| File | What it is |
|---|---|
| `inventory.json` | One row per code (raise sites with level, enclosing function, guarding conditions and the module constants that function names; files; suggestion sites; tests naming it), per module-level number in `indexing/`, `solve/` and `schemas/indexing.py` (value, shape, comment above it, citations in it, every function or class body reading it, whether the audit walk sees it), per default at the eight seats, the suggestion rows, and the eight B13 constants pending hand-over. Each code, constant and default carries the hand-written judgement and its current tier. Made by `collate_inventory.py`. |
| `judgements.json` | The only hand-written input. Per code: the condition in words, the kind of ambiguity (DESIGN.md § Rules, 1), a proposed tier for each part (statistic, threshold, action), the families it was measured on, the evidence and, where one is owed, a question. Per constant and default: role, what it decides, measured on, proposed tier, evidence, question. |
| `collate_inventory.py` | Derives the rest from the tree and refuses an item with no judgement, a judgement for an item the tree no longer has, a tier or role outside its vocabulary, and a text cut short (WP-2006's rule). `--skeleton` prints what a judgement reads. |
| `guard_sweep.py` | Changes one engine constant at a time and searches synthetic lists of known cells. Its counts are in § The guard sweep. |
| `pick_sweep.py` | Halves and doubles each of the peak picker's numbers on eleven measured patterns of known structure. Its counts are in § The picker sweep. |
| `position_error.py` | Compares σ on a picked position with known positions, on Poisson replicates and on the eleven patterns. Its numbers are in § The error on a picked position. |
| `clashes.md` | Task 4: grading × gating × the `best_or_none` gates, eleven clashes (K1-K11), each with `file:line`, two measured on the Mac. |

Run it with `.venv/bin/python docs/wp/2007-batch/collate_inventory.py`.

**Refreshed on 2026-12-19, at `4d5bea8b5`.** The 2026-11-16 snapshot (`94a35558b`) had gone stale on 32
items that landed after it and one that left (the 2026-12-07 handover counted twelve; twenty more
arrived by this date). `INDEX_VOLUME_UNPHYSICAL` is gone: WP-2249 split it into `INDEX_VOLUME_TOO_SMALL`
and `INDEX_VOLUME_TOO_LARGE`, both capping under Yue's ruling of 2026-12-03. The other new items are
`INDEX_WEAK_LINE_RETRY` and its `engines.WEAK_LINE_RETRY_FLOOR` (WP-2078), `K_SEARCH_PARTNER` and
`kvector._BLOCK`, `_CHUNK` and `_PAD` (WP-1418), `extinction.SILENT_POSITIONS_UNDECIDED` (WP-2076),
`trial_error.MAX_SEEN` (WP-2110), `solve.workflow._KIND_ORDER`, and 21 defaults at six new seats: four
`kvector` scoring functions, `solve_structure` and `SolveSpec`. Every one the audit walk sees arrived
with a tier in the audit table, entered by its own WP; `_KIND_ORDER` is a dict and has no row. Each judgement here proposes that tier and checks its evidence.
Two add a question, and one finds work the row still owes (`MAX_SEEN`, below the counts).

**2026-12-22: some rows have now moved.** Yue ruled three questions (the WP file § Rulings). 41 rows
that follow from them, from a paper or from arithmetic are in `_audit.py`, and so is the ghost-line
exclusion with its B13 constants. `inventory.json` is regenerated and carries each current tier. The
counts below are the 12-19 snapshot. Task 3's five default callers and the GUI's extinction pick are
gone. So clash K7 is settled.

**2026-12-23: 104 of 225 rows have moved, and 121 are left.** Two codes, their two suggestion rows and one
constant are gone, and the rest took a tier in `_audit.py`. Each row still `unaudited` now carries a `settles` line in
`judgements.json`: one sentence on what would settle it. `collate_inventory.py` refuses an unaudited
row without one, and a settled row that keeps one. `inventory.json` is regenerated.

### The guard sweep (2026-12-23)

`guard_sweep.py` changes one engine constant at a time and searches synthetic lists of known cells:
four lattices each in cubic, tetragonal, hexagonal, trigonal and, for two engines, orthorhombic. The
true cell ranked first wherever the base search found it, and no change moved a first cell or the true
cell's rank. "Lists moved" counts a change anywhere in the list, down to the last candidate. The second
number is the part that moved with both searches finished; the rest were cut by the 120 s clock.
Monoclinic and triclinic were not run. `DEDUP_EVERY` at 200 binds on one list only, an orthorhombic
one of 452 leaves that the clock cut. This Windows desktop, `[dev]`, under load.

| Engine (lists, finished) | Constant | Tried | Lists moved | Finished ones |
|---|---|---|---|---|
| dichotomy (20, 18) | `DEDUP_EVERY` 2 000 | 200; 1e9 | 1; 0 | 0; 0 |
| | `MAX_DEPTH` 60 | 40; 200 | 0; 0 | 0; 0 |
| | `MAX_ANGLE_COSINE` cos 30° | cos 20° | 0 | 0 |
| | `MAX_ASSIGN_PASSES` 4 | 3; 8 | 4; 4 | 2; 1 |
| | `ANNEAL_FACTOR` 4 | 3; 6 | 5; 5 | 3; 3 |
| | `_SAME_BOX_RTOL` 1e-3 | 1e-4; 3e-3 | 0; 1 | 0; 0 |
| | `engines.DEDUP_VOLUME_RTOL` 0.01 | 0.005; 0.05 | 0; 0 | 0; 0 |
| trial_error (16, 16) | `engines.SAME_SOLUTION_RTOL` 1e-3 | 3e-4; 3e-3 | 0; 3 | 0; 3 |
| | `engines.DEDUP_VOLUME_RTOL` 0.01 | 0.05 | 0 | 0 |
| | `MAX_ASSIGN_PER_BASE` 4e6 | 8e6 | 0 | 0 |
| svd (20, 16) | `KAPPA_PROBES` 24 | 12; 96 | 5; 4 | 2; 1 |
| | `KAPPA_VOLUME` 500 | 250; 1 000 | 12; 11 | 9; 8 |
| | `MAX_BOX_INDEX` 40 | 25; 80 | 0; 2 | 0; 0 |
| | `TRIM_RETRY` 1 | 2 | 3 | 0 |
| | `ZERO_ERROR_LIMIT_DEG` 0.10 | 0.05; 0.2 | 9; 6 | 6; 3 |

`svd.MAX_ITERATIONS` is a default argument, so it was measured apart, on the four exact lists of
`tests/test_indexing_engines.py`. The cap of 20 ended 16 of 240 calls in cubic, 290 of 2 649 in
tetragonal, 658 of 1 289 in hexagonal and 376 of 1 686 in trigonal. A cap of 10 or 40 moved the
cubic and trigonal lists and left the other two.

### The picker sweep (2026-12-26)

*Later the same day* Mike answered on #1059, and some of the numbers below are gone from the tree. They were swept on
branch `audit-1226`, whose `pick_sweep.py` still holds them. `inventory.json` is a snapshot of before.

`pick_sweep.py` halves and doubles each of the peak picker's numbers on eleven measured patterns of known
structure: four round-robin patterns, SRM 660c, SRM 1976a on an X'Pert, GSAS-II's fluorapatite, NAC and
LaB₆ at 11-BM, LaMnO₃ on BT-1 and Cr₂WO₆ on HB-2A. The structure is refined first and its line positions
are the reference. As shipped, the picker gives 486 usable lines: 428 sit on a true line, 5 on a Kα₂ line
only, and 53 on none (axial tails, impurities, noise). The table gives the change in the true lines and in
those on no line, summed over the patterns, and how many patterns changed. Brucite's reference fit is poor
(Rwp 0.47, a textured specimen), so its counts are the least sure.

| Number | Half: true, none | Twice: true, none | Patterns changed, half and twice | What else moved |
|---|---|---|---|---|
| `PEAK_MIN_HEIGHT_SIGMA` 5 | +13, +144 | −54, −41 | 11, 10 | |
| `PEAK_MIN_PROMINENCE_SIGMA` 3 | 0, +157 | −12, −11 | 10, 7 | |
| `PEAK_SHOULDER_MIN_SIGMA` 5 | +4, +18 | 0, 0 | 5, 0 | at 2.5 `PEAK_SHOULDER_SEEDED` joins on 9 patterns |
| `PEAK_DETECT_SEPARATION_FWHM_FRAC` 0.25 | 0, 0 | 0, 0 | 0, 0 | flags on two patterns at 0.5 |
| `PEAK_ALIAS_TOL_FWHM_FRAC` 0.3 | 0, 0 | 0, 0 | 0, 0 | at 0.15 unusable copies return on two patterns |
| `PEAK_ALIAS_RATIO_RANGE` (¼, 4) | 0, 0 | 0, 0 | 0, 0 | nothing: (½, 2) and (⅛, 8) give the same lists |
| `PEAK_WIDTH_CENSUS_N` 12 | −4, +3 | 0, +4 | 3, 3 | positions by up to 3 σ, one 11-BM line by 44 |
| `PEAK_POSITION_BOUND_FWHM` 0.5 | −3, −6 | −3, 0 | 6, 8 | positions on 11 and 8 patterns |
| `PEAK_WIDTH_BOUND_FACTORS` upper, 5 | −12, −7 | 0, +3 | 4, 3 | 28 more lines capped at 2.5, 5 fewer at 10 |
| `PEAK_WINDOW_FWHM_MULT` 4 | −11, −13 | −6, +28 | 9, 10 | positions on all 11, `asymmetry_unmodelled` −83 and +151 |
| `PEAK_WIDTH_SCALE_BOUNDS` (0.5, 50) | 0, +1 | 0, 0 | 2, 0 | the floor binds at 1.0 on two patterns |
| `PEAK_MAX_RESEED_PASSES` 2 | −8, −13 | +2, +6 | 6, 5 | |
| `PEAK_ASYMMETRY_MIN_SIGMA` 4 | 0, 0 | 0, 0 | 0, 0 | flagged lines +146 and −121 of 179; the warning fires on all 11, and on 10 at 8 σ |
| `PEAK_NO_INTENSITY_SIGMA` 1 | 0, 0 | −1, −1 | 1, 2 | |
| `PEAK_FDR_Q` 0.01 | 0, 0 | 0, 0 | 0, 0 | one line's `weak_line` flag each way |
| `PEAK_AXIAL_TAIL_MAX_FWHM` 3.5 | 0, 0 | 0, 0 | 0, 0 | flagged lines −25 and +9 of 84 |
| `PEAK_REFUTED_SIGMA` 3 | −1, −3 | 0, +14 | 3, 3 | |
| `PEAK_SATELLITE_NEAR_FWHM` 1.5 | +1, +51 | −4, −6 | 8, 6 | |
| `PEAK_SATELLITE_MAX_RATIO` 0.25 | +1, +2 | 0, 0 | 4, 2 | `axial_tail` −18 and +20 |

`WIDTH_MISMATCH_RATIO` (3) moves only its warning: three more patterns at 1.5, two fewer at 6. The measured
over the declared width runs from 0.6 to 2.2 on the seven patterns with a declared instrument and from 4.4
to 8.8 on the round robin, whose instrument is left at its default widths.

### The search sweep on real lists (2026-12-26)

The same halving and doubling, on `index_pattern` with the picked lists of SRM 660c, fluorite, zincite and
Cr₂WO₆. Only the known crystal system was searched, with `validate=False`, 30 s a unit and 90 s in all.
As shipped the known cell is ranked first on all four, at medium confidence on the first three and at low
on Cr₂WO₆, whose list has 16 usable lines and four of them on no line of the cell. Every number below was
tried on the first three lists. The numbers marked † were also tried on Cr₂WO₆.

| What happened to the known cell | Numbers |
|---|---|
| Lost its rank on Cr₂WO₆ only | `INLIER_FRACTION`† at 0.9, `DEFAULT_UNKNOWN_SHIFT_DEG`† at 0.1, `MATCH_SIGMA`† at 6 and `VOLUME_ENVELOPE_SLACK`† at 3: not in the list. `DEFAULT_UNKNOWN_SHIFT_DEG` at 0.025: rank 8. `MATCH_SIGMA` at 1.5: rank 4 |
| Kept rank 1, changed confidence or a caveat | `INDEX_MIN_INDEXED_FRACTION`† (fluorite falls to low at 0.99), `MATCH_SIGMA` at 1.5, `SEARCH_POOL_MULTIPLE`† at 1 and `MAX_TRIAL_HKL`† at 100 000, which left the search incomplete on three lists |
| Kept both; the list below it moved | `MAX_ASSIGN_PASSES`†, `ANNEAL_FACTOR`†, `ACCEPT_SPACING_FRAC`†, `ANCHOR_LINES`†, `INLIER_DOF_MARGIN`†, `ENGINE_POOL_MULTIPLE`†, `VOLUME_ENVELOPE_SLACK`†, `DEFAULT_MAX_CANDIDATES` at 6, `PEAK_MIN_USABLE_LINES` at 40, the svd engine's seed† (1 and 2) |
| Nothing moved | `MAX_GRID_CELLS`, `_SAME_BOX_RTOL`, `DEDUP_VOLUME_RTOL`, `SAME_SOLUTION_RTOL`, `WIDTH_ALLOWANCE_FWHM`†, `WIDTH_ALLOWANCE_QUANTILE`, `KAPPA_PROBES`, `KAPPA_VOLUME`, `MAX_BOX_INDEX`, `MAX_ITERATIONS`, `TRIM_RETRY` (0 and 2), `ZERO_ERROR_LIMIT_DEG`, `BASE_INDEX_MAX` (1 and 4), `BASE_POOL_MIN`, `MAX_ASSIGN_PER_BASE`, `CELL_EQUALITY_CHI2`, `CELL_EQUALITY_RELATIVE`, `AMBIGUITY_DISCREPANCY_SLACK` (1.2 and 3), `SUPERCELL_CHANCE_ALPHA`, `CONSENSUS_CHECK_TOP` (1 and 6), `SHIFT_ALLOWANCE_K_ESD`, `UNCANCELLABLE_METRIC_RTOL` |

`MAX_AMBIGUITY_INDEX` at 8 ran two of the three searches out of time and found no partner.
The three easy lists are cubic and hexagonal, so "nothing moved" is weak evidence. It does not cover a
monoclinic or triclinic cell.

Two more measurements bear on open rows.

- **A picked position is further from its line than its σ says.** The distance divided by σ has a median of
  0.9 to 7.6 over the eleven patterns. It would be 0.67 if counting noise were the only error. So `MATCH_SIGMA` = 3
  does not carry its Gaussian meaning on a picked list; the shift allowance added to σ makes the matches. The cause
  is in § The error on a picked position.
- **The Bravais warning on 18 bundled structures.** `INDEX_BRAVAIS_AMBIGUOUS` fires on 8 of them, 4 with the
  obliquities halved and 9 with them doubled. The multiples in `BRAVAIS_SYMPREC_SIGMAS` moved none at half or
  twice. No change moved the reported system.

These are the patterns the picker's `settles` lines in `judgements.json` wait for. The tiers stay Mike's.

### The error on a picked position (2026-12-26)

σ on a picked position is the least-squares error of its fit, times √χ² of the fit window where χ² is above 1. That
arithmetic is right. The distances above are larger because the line shape and the 2θ zero carry errors that no counting
statistic sees.

*Known positions.* `position_error.py mc` picks Poisson patterns with a peak of 100 to 100 000 counts, 80 to 160 lines a
row. The table gives the median distance over σ, where 0.67 is calibrated.

| Pattern | Median distance over σ | Mean shift, in widths |
|---|---|---|
| single lines, a Cu Kα doublet, three points a width | 0.50 to 0.69 | under 0.003 |
| pairs 1.5 or 3 widths apart | 0.39 to 0.73 | under 0.003, bar 0.015 for a 10 to 3 pair at 100 counts |
| a steep slope, a curved background | 0.36 to 0.64 | under 0.004, bar 0.019 on the slope at 100 counts (4 of 80 lines found) |
| an axial tail the instrument declares | 0.54 to 0.71 | under 0.003 |
| an equal pair 1 width apart | 0.63 to 0.68, and 14 at 100 counts, where one line is found midway | under 0.003 |
| the same axial tail, not declared (S/L = H/L = 0.03) | 4 at 100 counts, 17, 34 and 42 | −0.09 to −0.11 |
| a low-angle side 15 % wider than the high | 1.5, 6.6, 13 and 2.2 | −0.01 to −0.04 |

χ² does not catch the undeclared tail. It is 1.1 at 100 counts and 1.4 at 10 000.

*Measured patterns.* The reference is the refined line. "Smooth shift" is a + b cosθ + c sin2θ fitted to the distances:
the zero, the displacement, the transparency, and the part of an axial tail that moves with angle. "Axial fitted" picks
and refines with both apertures refined. Three terms fitted to 12 lines take up some scatter, so Cr₂WO₆'s
later columns flatter it.

| Pattern | Lines | σ, in widths | As shipped | Smooth shift removed | Axial fitted | Both |
|---|---|---|---|---|---|---|
| fluorapatite | 51 | 0.017 | 1.0 | 0.6 | 0.9 | 0.6 |
| LaMnO₃, BT-1 | 52 | 0.033 | 1.0 | 0.9 | 1.0 | 0.9 |
| corundum | 42 | 0.017 | 1.3 | 1.0 | 1.1 | 1.1 |
| Cr₂WO₆, HB-2A | 12 | 0.007 | 2.1 | 1.0 | 2.0 | 1.1 |
| SRM 660c | 24 | 0.007 | 2.6 | 1.4 | 1.6 | 1.0 |
| brucite (Rwp 0.47) | 25 | 0.014 | 4.0 | 4.5 | 8.2 | 3.4 |
| fluorite | 16 | 0.009 | 4.0 | 1.1 | 1.4 | 0.8 |
| SRM 1976a, X'Pert | 34 | 0.016 | 5.3 | 1.3 | 3.2 | 1.1 |
| NAC, 11-BM | 59 | 0.004 | 5.5 | 4.3 | 4.4 | 4.2 |
| LaB₆, 11-BM | 86 | 0.002 | 6.1 | 3.3 | 3.6 | 3.0 |
| zincite | 27 | 0.008 | 7.6 | 1.3 | 1.7 | 1.3 |

- One smooth shift is nearly the whole excess on the laboratory patterns. The search already allows for it, with a shift
  of 0.05° added to σ or read from the pairs.
- The axial tail makes most of that shift. On zincite the picker's instrument has none and the refinement wants 0.032.
- What is left is 0.01 to 0.04 of a line's width, brucite apart. σ is smaller than that at 11-BM, so 3 to 4 σ remain
  there at about 10⁻⁴°.
- Overlap, Kα₂ and the picker's own bias are small. Picking the calculated pattern with the fitted instrument returns the
  lines to 0.3 σ. With noise added the median is 0.2 to 0.8.

*A floor under σ.* Adding 0.02 or 0.05 of a line's width in quadrature, before the search, left the known cell's rank and
grade alone on SRM 660c, zincite, fluorite, Cr₂WO₆ (all rank 1) and fluorapatite. On the X'Pert's corundum 0.02 changed
nothing and 0.05 took the known cell from rank 5 to rank 1. One pattern does not choose a number. The options are Mike's.
*Later that day:* the rank 5 did not come back. Run alone, the same list and settings rank the known cell first without a floor.

### The count of unmatched peaks (2026-12-25)

Leftover peaks more than the tolerance from every line, in a Pawley fit with the cell held. "Wrong" is a cell 0.5 % too
large, one 1 % too large, and an unrelated cubic one. "Scaled" is 0.08° × λ/1.5405, at most 0.08°. The last column is what
the package uses: scaled, never under half the fitted width there, at most 0.08°. The simulations are NAC with an axial
S/L = H/L the instrument does not declare.

| Pattern | Line width | 0.08°: right, wrong | Scaled | Scaled, half a width at least |
|---|---|---|---|---|
| CeO₂, 0.70 Å, measured | 0.14° | 25; 76, 78, 99 | 26; 81, 82, 102 | 26; 78, 80, 99 |
| CeO₂, 0.40 Å, measured | 0.08° | 68; 92, 113, 106 | 71; 109, 122, 114 | 71; 97, 114, 107 |
| LaB₆, 0.1665 Å, measured | 0.03° | 0; 0, 8, 12 | 0; 29, 31, 28 | 0; 21, 18, 28 |
| NAC at 11-BM, 0.41 Å, measured | 0.005° | 83; 82, 167, 112 | 89; 154, 226, 189 | 89; 110, 205, 168 |
| NAC, Mo Kα, axial 0.03 | 0.4° | 21; 32, 31, 24 | 22; 48, 45, 32 | 21; 32, 31, 24 |
| NAC, Ag Kα, axial 0.03 | 0.4° | 14; 20, 23, 15 | 16; 32, 34, 25 | 14; 20, 23, 15 |
| NAC, Ag Kα, axial 0.015 | 0.1° | 5; 39, 32, 24 | 28; 108, 97, 87 | 14; 48, 40, 50 |
| NAC, Ag Kα, axial 0.03 | 0.1° | 19; 69, 30, 29 | 101; 121, 81, 75 | 20; 69, 31, 38 |

With 0.2° lines and an axial 0.03 at Ag Kα the right cell counts 22 against 18. On the two-phase `example_DRX_33` at
0.1665 Å no tolerance tells the cells apart. One whole width in place of the half loses the 0.5 % error on LaB₆ (0 against 0).

The same half width decides whether a predicted line is absent (`ABSENT_WINDOW_FWHM`). At 3 σ, between ¼ and 1 width, the
absent count of the known cell moves by at most one on SRM 660c and fluorite. It is 8 of 35 on zincite at each, and 22, 19
and 20 of 39 on Cr₂WO₆. At the half width, 1.5, 3 and 6 σ give 18, 19 and 26 there.

### Lattice symmetries near 90° (2026-12-26)

`UNCANCELLABLE_METRIC_RTOL` is sin 3°, compared with a metric element that a two-fold at obliquity δ moves by up to
2 sinδ/(1 − sinδ). A monoclinic cell with β = 91.4° counts as orthorhombic here and one with 91.6° does not. A Le Page
search at 3° counts it up to 92.9°. Over 12 596 two-folds of distorted lattices, the check admits 73.5 % of those within 3°.

The number decides how many absent lines of a doubled cell count against it. For 120 doubled cells of random monoclinic
truths at each β, with noise-free positions, the table gives the cells with one absent line or more that no symmetry could
explain, and the median count of such lines.

| β | As shipped | Le Page obliquity up to 3° | Exact symmetry only |
|---|---|---|---|
| 90.5° | 115, 6 | 115, 6 | 120, 9.5 |
| 91.2° | 119, 6 | 117, 5 | 120, 10 |
| 91.8° | 120, 9 | 116, 5 | 120, 10 |
| 92.5° | 120, 10 | 116, 6 | 120, 10 |
| 93.5° | 120, 10 | 120, 9 | 120, 10 |

So the wider reading sees 4 of 120 doubled cells fewer between 91.6° and 93°, and about half the lines. The value stands
and the choice is Mike's.

### The ambiguity window (2026-12-28)

`ambiguity_window.py`, for #2526: does the sweep for lattices with the same lines find a true partner, and does the wider
window invent one? 0.005° of noise, about 12 % of the lines lost, no shift. The first question asks for the cubic partner of
a half-volume tetragonal cell, on 42 lists of 14 cubic P cells from 3.6 to 6.2 Å.

| c short by | Partner found at the bare σ | In `absence_window` |
|---|---|---|
| 0 | 42 | 42 |
| 2.0e-4 | 0 | 42 |
| 4.6e-4 (LaB6's fitted cell) | 0 | 37 |
| 1.0e-3 | 0 | 3 |

`AMBIGUITY_DISCREPANCY_SLACK` at 1.2, 1.5 and 3 gives the same counts. The median window sets the limit there, so the run
does not test the slack. A cell a part in a thousand off still loses most of its partners.

The second question asks 68 true cells for any partner: eight lists each of cubic, tetragonal, hexagonal, trigonal and
orthorhombic lattices, 16 monoclinic and 12 triclinic. The bare σ gives none. The wider window gives none with Cu Kα and five
at 0.4139 Å with 0.001° of noise: one tetragonal, one monoclinic, three triclinic. There the assumed shift of 0.05° reaches
0.15°, wider than the gap between many neighbouring lines, so the partner's extra lines count as seen.

A cell close to a higher symmetry shows the same. The half-volume tetragonal cell of 2.9395 Å with c longer than √2·a by
0.5 % is not cubic, and its lines split by up to 0.15° at 0.4139 Å (5-30°). The wider window calls the cubic cell its partner.
It stops doing so between 0.5 % and 1 % there, and between 0.1 % and 0.2 % with Cu Kα (18-120°). The bare σ splits them at 0.1 %.

## The counts, at `4d5bea8b5` (2026-12-19)

- **53 codes**, not the WP's 48, at 63 raise sites: 44 `unaudited`, 5 tier 3, 1 tier 2, 3 tier 1. Kind:
  27 the data settle, 20 the data can rank, 6 the data cannot settle. Proposed, by part: statistic 32
  tier 1, 9 tier 2, 12 tier 3; threshold 3 / 5 / 33 (11 have none, 1 is the caller's); action 13 tier 1,
  1 tier 2, 37 tier 3, 2 `caller`. 53 suggestion rows (46 `unaudited`), tiered with their code.
- **195 module-level numbers**, not 76: 169 the audit walk sees (148 `unaudited`, 7 tier 1, 3 tier 2,
  8 tier 3, 3 `invariant`) and 26 it cannot (dicts, lists, enumerations; mostly crystallographic tables,
  plus `engines.SEARCH_PRESET_INFO`, `svd.CONTROL`, `schemas.indexing.METRIC_DOF` and
  `solve.workflow._KIND_ORDER`). Proposed: 53 tier 1, 21 tier 2, 104 tier 3, 16 invariant, and none for
  `DEFAULT_MAX_CANDIDATES`: the cap sets the population
  the refuting `fom_panel_disagrees` is read over (clash K9), so it is not a pure listing cap, and its
  tier is the maintainer's call (its row states the effect). Two names the walk drops are recorded by hand in the default rows:
  `engines.DEFAULT_SEARCH_PRESET = "quick"` (under `index_pattern:preset`) and `workflow.VALIDATION_MODE
  = "pawley"` (under `index_pattern:validate`). `engines.SEARCH_PRESETS` holds names, not numbers, so the
  120 s is `QUICK_TOTAL_BUDGET_SECONDS`'s row. `fom.FOM_N` (an alias of `PEAK_MIN_USABLE_LINES`) and
  `ambiguity.UNCANCELLABLE_METRIC_RTOL` (a sine of `reduce.BRAVAIS_OBLIQUITIES`) hold no literal and are
  kept because the walk sees them.
- **53 defaults** at eight seats: `index_pattern` (15), `SearchSpec` (17), `solve_structure` (9),
  `SolveSpec` (3) and four `kvector` functions (9). Tier now: 31 `unaudited`, 12 `caller`, 6 `invariant`,
  4 tier 1. Proposed: 21 `caller`, 14 tier 3, 7 tier 1, 6 `invariant`, 3 tier 2, 2 `n/a` (`spec` and
  `quality` hand off to other rows; whether `n/a` is allowed there is a question).
- **One action row** (`PeakList.instrument_undeclared`, tier 1). **Eight B13 constants**
  (`background.diagnostics`' seven `GHOST_*` and `_ANODE_MATCH_TOL`; `_KBETA` is a dict, which the walk cannot see, so it has no row) stay
  WP-2002's until the maintainer rules the hand-over; they are listed, not judged.
- **Fewer than the WP's names.** `Z_INTEGER_TOLERANCE` and `INDEX_Z_NOT_INTEGER` are gone (WP-2030,
  PR #1237, `schemas/indexing.py:218`). Of PR #1016's six `solve/chemistry.py` constants none is in the
  tree; `OCCUPANCY_MAX_DENOMINATOR` and `_CELLS27` are.
- **A third cap owes the search-heuristic clause.** `trial_error.MAX_SEEN` (4 000 000 solution keys a
  unit, tier 3, approved 2026-11-17) ends a unit at a size, as `dichotomy.MAX_HARVEST` and `MAX_GRID_BYTES`
  do. The clause ruled on 2026-11-29 (`generality.md` § The rule) asks all three for a benchmark firing
  rate on cases with known cells and for the override that lifts them. The WP's 2026-12-17 inherited
  entry lists the other two; this is the same work.

## Task 3: `best_or_none()` is called on five default paths and one requested route

The WP asks to confirm that no default path calls it. **It does not hold.** `IndexingResult.best_or_none`
(`schemas/indexing.py:2245`) is called by the result's own text display (`_verdict_lines`, `:2231`,
printing `CELL:` or `NO CELL`), by `index_diagnostics`, which raises `INDEX_ABSTAINED` on every run it
returns `None` (`indexing/diagnostics.py:893`, a report), by `workflow._emit_end`'s `index_end` event (`workflow.py:1211`, its
`cell` and `abstained` fields), by the CLI's exit code (`cli.py:374`) and by the GUI's `picked` row and
adopt label (`gui/session.py:2593`, `:2836`). These five are default paths. A different pick,
`ExtinctionScreen.best_or_none` (`schemas/indexing.py:2614`), is called once, by the GUI's extinction
route (`gui/session.py:2803`), which badges the class. That route runs only when the user clicks
"Screen extinctions" (`gui/src/panels/Peaks.svelte:865`, `POST /api/index/extinction`); no library or
CLI default path runs the screen. None of the six applies a cell or a class unasked: since WP-2124
(ruling B, 2026-11-08) every row can be adopted. They present a first-kind pick on top of a
second-kind ranking.

`EXTINCTION_SCREEN_UNRELIABLE`'s approved grounds (`_audit.py:684`, "no default path calls the pick")
are about the extinction pick, not the cell pick, and nothing has moved since they were ruled: the GUI
call came in with WP-1027 (`04f028dad`, 2026-08-01), before the 2026-10-21 ruling (PR #939). So the
question is not whether the grounds are out of date but what the ruling's "no default path" meant:
did it exclude a screen the user asks for, or was its wording loose from the start (clash K7)?

The gate's margin. For cells there is no number: the pick needs exactly one candidate at `high` and no
ambiguity partner, and `high` needs zero caveats, so the margin is "every engine that ran found it,
validated, nothing refuting or capping". The gate's own rule is arithmetic over the grade (proposed tier
1); what it inherits is the tiers of the caveats and of `MIN_AGREEMENT`. It abstains on two `high` cells
the data separate (K10). For extinction classes the margin is `DECISIVE_DELTA_BIC` behind the
`REFERENCE_NET_RWP_MAX` gate.

## What the walk cannot see

- A number inside a function body (an inline literal). This inventory reads module level only; the
  constants each raising function names are listed per code, the literals are not.
- A rule expressed as a set of strings: `INDEX_REFUTING_CAVEATS` (which caveats refute and which cap) is
  judged under `INDEX_MIN_INDEXED_FRACTION`'s evidence and in `clashes.md`.
- Readers are found by name, so a constant reached through an alias (`FOM_N`) is listed under the alias.
- The proposals come from four read-only agents, one per slice, each told the rule, the tier
  vocabulary and the held-out fence; this session checked a sample against the tree (Z_INTEGER_TOLERANCE's
  removal, the caveat builder at `consensus.py:640-700`, the practice survey's windows, every
  `best_or_none` call site). The 89 questions they and the review raised ride in `judgements.json`.
