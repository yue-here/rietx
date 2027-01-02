# What the other Rietveld programs do

A standing reference: what established programs do by default, by topic, each claim cited and
marked. "Checked (source)" means read in the program's source code. "Checked (manual)" means
read in its manual, official docs, help pages, technical reference or tutorials, or in a paper
or forum post. "Checked (source and manual)" means both. The other marks are "ran" (measured)
and "inferred". "Recall" means written from memory and not read, and "not found" means searched for and not located. Read it before designing a default, a limit or an automatic action, since
tier 2 of the audit rule rests on it (`docs/milestones/generality.md` § The rule). Add a section after every survey, rather
than leaving one in a conversation or a WP's batch directory.

The seven programs are the ones rietx-bench runs: GSAS-II 5.8.4 (source), FullProf 8.20 (manual
and `fp2k` runs), TOPAS Technical Reference Version 9 (no source or `Topas.inc` read), RIETAN-FP
3.12 (manual and runs; its licence forbids copying, so it is paraphrased), BGMN 4.2.23 with
Profex 5.7.2 (manual, Profex docs and templates, runs; GPL, so no source), MAUD 3.07 (BSD-3
source at the tag) and EasyDiffraction 0.21.1 with cryspy 0.13.0 (source). So source was read
for GSAS-II, MAUD and EasyDiffraction with cryspy only. FullProf, TOPAS, RIETAN-FP and BGMN
with Profex rest on manuals, docs and runs. The versions and tags above identify each source
tree.

The first sections were surveyed 2026-10-21 for WP-2002's fifth round, one agent per program,
with the load-bearing numbers checked by the lead. Each later section carries its own date.

## How far a peak is computed

The Lorentzian column is the area a pure Lorentzian loses to the default cut.

| Program | Default cut | Lorentzian area lost | When the window is set |
|---|---|---|---|
| rietx | `WINDOW_AREA_TOL`, 2 % of each peak's own area | 2 % | once per stage, at the stage's start (checked (source)) |
| TOPAS | `ymin_on_ymax` 0.001. Each emission line is computed out to where it falls to 0.001 of the peak of `EMREF`, "the emission profile with the largest la value", so a weak line such as Kα2 is cut sooner than its own height would cut it (TR v5 §6.1, p.25; keyword `lam`, p.102; checked (manual)) | 2.0 % | peak buffer: a new shape only when the x-extent of a convolution moves past `aberration_range_change_allowed` (Table 6-4: `Peak_Calculation_Step` for `lor_fwhm`, `gauss_fwhm`, `h1`, `h2`, `axial_conv`; 0.05 for `m1`, `m2`; 0.01 for `pv_lor`); buffer spacing `peak_buffer_step` = 500 × `Peak_Calculation_Step` (TR v5 §6.4, pp.29-30, checked (manual)) |
| MAUD | ±30 HWHM (±15 FWHM) | 2.1 % | every evaluation, finite-difference columns included (checked (source)) |
| RIETAN-FP | `PC`, read two ways: below 1 it is a fraction of each peak's own height, above 1 a half-width of ±PC × FWHM (the comments of a shipped `.ins` template, checked (manual)). No default; 0.002 in three of four shipped examples | 2.8 % at 0.002 | every evaluation (ran); `CHGPC` × `PC` sets the first cut in the hybrid step |
| FullProf | `Wdt` × FWHM each side. The manual gives no default and says "typically 4 for Gaussian and 20-30 for Lorentzian", advising 20-30 or more for Lorentzian peaks (manual PDF pp.15, 75, checked (manual)); a run floors it at 3 (ran, earlier survey); examples 3-15, PbSO₄ 6 | 5.3 % at 6 (10.5 % at 3, 2.1 % at 15, 0.9 % at 30) | once per run, at the starting widths (`Ias = 0`, "reordering ... only at the first cycle", manual PDF p.68; ran); `Ias = 1` reorders every cycle, though under `Jbt` = 2 the two gave bit-identical runs (§ A Le Bail fit in a group with extra reflections) |
| GSAS-II | 50 FWHM below the peak, plus the axial term `shl`·\|cos 2θ\|, and 75 FWHM above; the two swap above 90° (`GSASIIpwd.getWidthsCW`, `GSASIIpwd.py:811-831`). There is no cut by peak height in the Rietveld path: GSAS-II's "Peak cutoff %" is a Fourier-map control (`GSASIIphsGUI.py:2462`) | 0.53 % | every evaluation, inside `getPowderProfile` (`GSASIIstrMath.py:4068-4078`, checked (source)) |
| BGMN | no cut seen out to 22° from a peak | ~0 | not documented |
| EasyDiffraction | none (cryspy sums every reflection over every point); the crysfml calculator uses 30 FWHM | 0 (1.1 %) | every evaluation (checked (source)) |
| Jana2020 | "Cutoff" in multiples of the FWHM, a Profile-page setting; the Cookbook sets 12 × FWHM for PbSO₄ (Jana2006 Cookbook 2015, p.18, checked (manual)). The default is not found | 2.7 % if ±12, 5.3 % if ±6 | not found |
| GSAS-I (EXPGUI) | "Peak cutoff", a fraction of the peak maximum, "set to match experimental signal-to-noise" (Toby's GSAS course slides, slide 36, checked (manual)); default 0.01 (recall) | 6.4 % at 0.01 | every cycle (recall) |

Surveyed 2026-11-27 for WP-2317 (R4), which replaced the TOPAS, RIETAN-FP, FullProf and GSAS-II rows and added the last two. The Lorentzian column uses 1 − (2/π)·arctan(2N) for a cut at ±N FWHM, and 1 − (2/π)·arctan(√(1/r − 1)) for a cut at a fraction r of the height. The TOPAS row replaces the 2026-11-19 reading, which took the cut from each line's own height. The "fraction of the peak maximum" cut belongs to GSAS-I and not to GSAS-II, whose Rietveld path computes 50 and 75 FWHM at every evaluation.

McCusker et al. (1999) §4, p.42, give a rule of thumb. A peak is at background once it falls below 0.1-1.0 % of its maximum, typically 10-20 FWHM depending on the Lorentzian character, and at least 40 FWHM initially for crystal-analyser synchrotron data (checked (manual)). The powder CIF records the cut as a fraction of the peak maximum (`_pd_proc_ls.peak_cutoff`: "for a value of 0.005, the tails ... are neglected after the intensity has dropped below 0.5%", checked (manual)).

A cut moves χ² by up to a few units between two fits of one model, since its edge falls on another
channel (WP-2317, 2026-12-25). A web search the same day found no source that measures this in any program. TOPAS users lower
`ymin_on_ymax` to 1e-5 for sharp synchrotron peaks (LightForm group wiki, TOPAS phase fractions). Whether any program
tapers a peak at its cut is not checked.

### Room for a peak to move inside its window

| Program | Slack for movement | Why |
|---|---|---|
| rietx | on a stage a later stage refits, 3 FWHM for each position family it frees, shaped by its angle dependence, plus half a point step, at most 0.3° (`model/forward.py`, `WINDOW_MOVE_FWHM`, since WP-2317 R7); 0.3° (`WINDOW_MIN_DEG`) on the answer stage, in a joint fit and where a compile claims nothing | windows frozen per stage while zero, displacement and the cell move the peak; a stage that ends past its window fraction solves once more, on fresh windows from its answer, or from its start at 0.3° where a sized Rietveld stage fitted no better (checked (source)) |
| GSAS-II, MAUD, RIETAN-FP, EasyDiffraction | none | the window is rebuilt every evaluation (checked (source) for GSAS-II and MAUD; RIETAN-FP ran) |
| TOPAS | none stated | the peak buffer tracks positions through `Xo`; only shape changes trigger a rebuild (TR v5 §6.4, checked (manual)) |
| FullProf | none stated | windows frozen for a run at `Wdt` × FWHM; no slack term is named in the manual (checked (manual)) |
| Jana2020, BGMN | not found | |

**rietx's own record, kept for a later reassessment of windowing** (WP-2317 R7,
2026-11-27).
- *Origin.* `WINDOW_MIN_DEG` = 0.3° first appears in the v0.1 slice (`f51e8e67b`,
  2026-07-22) as an additive minimum on a ±30 FWHM window, with no stated reason.
  WP-1112 split the window into tail coverage, k(η)·Γ, and capture slack. It gave the
  slack its present job: room for zero, displacement and cell to move a peak inside
  one frozen stage, against a cold zero error of about 0.1°. It also added
  `Stage.window_slack_deg` and a validation slack of 2·tanθ_max·1 %, clipped to
  [0.3, 6]°. A fixed 4° slack had flipped 1 of 837 lines of the correct NAC cell to
  absent.
- *Measured* (WP-2002 B10, `tests/test_window_domain.py`). Over SRM 660c, FAP, cpd-1a
  and NAC, warm and cold (zero 0.1° off), the largest move within a stage was 0.21°.
  That leaves a 1.4× margin. At 0.1° of slack the test fails, with a peak moving
  0.147°. At converged windows, slack 0 and slack 1° changed the answer by under
  0.001 esd.
- *Not measured* until WP-2317 R7. A start with every cell length 0.3 % long moves
  peaks 0.68° (FAP), 0.87° (cpd-1a) and 1.15° (SRM 660c) within one stage, past the
  0.3°. The protocols' answers were unchanged, since later stages recompile.
- *What guards it now.* WP-2047 records `StageResult.window_loss` per stage, and
  `STAGE_WINDOWS_STALE` warns on the last stages.
- *Cost.* About 30 of a window's ~122 points are slack at a 0.02° step, roughly
  25 %. The share grows as 1/step on synchrotron data.
- *Alternatives on record.*
  - Per-evaluation windows (WP-2047, WP-2051). Filed 2026-10-25: they gained no
    accuracy on the four protocols and would rewrite the frozen-per-stage
    invariant. Four of five surveyed programs resize every evaluation.
  - A TOPAS-style rebuild once positions move past an allowance. It would need a
    recompile inside a stage.
  - Slack sized from the stage's free position parameters (zero, displacement or
    transparency, cell, λ). Their allowed movement is mapped to 2θ per reflection:
    Δzero directly, 2·tanθ·Δd/d for the cell. A stage freeing none needs almost no
    slack. Chosen 2026-11-27 as R7's working answer, paired with a refit on fresh
    windows when `window_loss` passes its tolerance. Shipped in WP-2317 at 3 FWHM a
    family: the largest measured movement was 2.43 FWHM, and at 1.5 FWHM SRM 660c
    refit from its own start.
- *Practice for the window itself.* McCusker et al. (1999) §4 cut at 0.1-1 % of peak
  height, typically 10-20 FWHM, and at least 40 FWHM for crystal-analyser data.

## Axial divergence quadrature

| Program | Method |
|---|---|
| rietx | FCJ, node count from `NODES_PER_FWHM` etc., capped at 1024, and at 64 for the room a stage leaves the ratios to grow into (`MAX_NODES`), frozen per stage |
| GSAS-II | FCJ, Gauss-Legendre per profile point, count from the angular gap over the width, rounded up to a table, capped at 400; single precision (checked (source)) |
| RIETAN-FP | FCJ, Gauss-Legendre per reflection, 10 to 100 nodes; Howard's model by Simpson with 3 to 9 terms (checked (manual)) |
| TOPAS | `axial_conv` (Cheary & Coelho 1998) by `axial_n_beta` rays, no printed default |
| FullProf | FCJ under `Npr = 7`; quadrature not documented |
| MAUD, EasyDiffraction (cryspy) | no FCJ; an empirical or Bérar-Baldinozzi asymmetry |
| BGMN | ray-traced instrument function, computed once before the fit and held |

## Axial divergence at zero, and whether a refine flag reaches the calculation

Surveyed 2026-10-25 for WP-1421 (#774's zero case). rietx sizes the FCJ nodes and the peak
window as if S/L = H/L = 0.02 when both sit at zero and either is free, so that a refinement
starting from zero has a live finite-difference column. A model at zero therefore draws a
curve that depends on its free set, by 4.8e-5 of the strongest peak on 2026-10-25 (1.66e-4 on
2026-10-16), measured on #774's rutile reproducer.

| Program | At zero | Does a refine flag reach the profile? |
|---|---|---|
| rietx | FCJ off when both are 0; sized at 0.02 when free (`forward.AXIAL_SIZING_FLOOR`); a stage that frees one on zero starts S/L at 0.02 and H/L at 0.01, and a tied pair at their mean, 0.015 (`forward.AXIAL_SL_START`, `AXIAL_HL_START`; WP-1955, WP-2012), never both at one value, since the pattern is symmetric in the pair; both shrink together until the two starts' tail is no longer than the low-angle peaks are wide (`forward.axial_start_scale`, WP-2012) | yes, at exactly zero only |
| GSAS-II | never computed: one parameter SH/L = (S+H)/L, floored at 0.002 by value for the profile and its window at every evaluation, refined or not; the Fortran's zero branch gives a stand-in derivative of 0.002·sign(Δ2θ) (checked (source)) | no; windows come from values each evaluation |
| RIETAN-FP | not described; Gauss-Legendre N between 10 and 100 "depending on τmin", which follows rs and rd (§3.10.3, checked (manual)) | no flag named; the count follows the values |
| FullProf | not described; S_L and D_L act only below `AsymLim`, an angle (LINE 30 notes, checked (manual)) | no flag named |
| TOPAS | not read this session | not read this session |

Where a program starts the ratio (surveyed 2026-12-26, WP-2012). None of the four read sizes the start from the scan.

| Program | Start |
|---|---|
| GSAS-II 5.8.4 | the value in the instrument file, 0.002 in the built-in synchrotron one, and never under 0.002 in the calculation, the script import or the GUI box (`GSASIIscriptable.py:3858`, `GSASIIpwdGUI.py:3163`; checked (source)). At 0.17 Å that floor is a tail of 0.1 FWHM at 2° 2θ and FWHM 0.034° |
| FullProf | the user's S_L and D_L (LINE 30, checked (manual)); no advice on a value |
| TOPAS | the user's slit lengths, in `Finger_et_al(s2, h2)` or `Simple_Axial_Model`; Durham's peak-shape tutorial writes `Simple_Axial_Model(@, 6)`, in mm (read 2027-01-01). Its limits for a peak width are sized from the data: one iteration may take `pv_fwhm` no higher than twice its value plus 20 calculation steps (Technical Reference v8, Table 2-1; checked (manual)) |
| RIETAN-FP | the user's rs and rd (manual, checked in WP-1421) |
| Finger, Cox & Jephcoat (1994) | not held on this machine; the tail formula is derived in `profiles/fcj.py` |

No program read makes a calculation depend on whether a parameter is refined. GSAS-II avoids a
zero state by flooring the physics itself, and its zero branch, never reached through the
profile call, carries a stand-in slope.

GSAS-II 5.8.4 sources: the floor at `GSASIIstrMath.py:3980` (profile) and `:4309`
(derivatives), 0.0005 at `:3723` (`GetFobsSq`); the window `GSASIIpwd.getWidthsCW`
(`GSASIIpwd.py:811-832`) widens its low-angle side by 50·SH/L·|cos 2θ|; the zero branch and its
stand-in derivative in `sources/powsubs/psvfcjo.for:139` and `:288-299`.

## Whether a sample fit refines the axial-divergence term

Surveyed 2026-12-25 for WP-2369 (issue #1555): does a program refine the axial-divergence
asymmetry of a sample fit unless the user asks?

| Source | What it does or says |
|---|---|
| GSAS-II 5.8.4 | SH/L is always in the model, 0.002 in the shipped lab Cu Kα and 11-BM sets (`defaultIparms.py:36, 39-45`, checked (source)). A file from a GSAS instrument file arrives with every refine flag off (`GSASIIfiles.py:258-259`, checked (source)). The CW calibration tutorial refines U, V, W and SH/L on the standard, meets a false minimum near 0.003, and restarts from 0.03 (checked (manual)) |
| GSAS, B. Toby's "Refinement Recipes" slides, APS | The Finger-Cox-Jephcoat model is "excellent". On S/L and H/L: "refine with care, if at all (I never do)" and "never refine both together" (checked (manual)) |
| APS 11-BM | Its GSAS instrument files state S/L = H/L = 0.0011 (`tests/data/11bm_gsas.prm`, checked). The user wiki advises refining the term near the end for the most accurate cells, and a newer draft page says most users need not (a search summary only; the site refused the fetch) |
| TOPAS 5 Technical Reference | The two-phase example types `Full_Axial_Model(12, 15, 12, 2.3, 2.3)`, the instrument's dimensions, with no refine mark (checked (manual)) |
| NIST, SRM 1976a certificate | One Soller-slit value of TOPAS's full axial model is among the parameters it refined, after calibrating the diffractometer on SRM 660a (checked (manual)) |
| FullProf | `S_L` and `D_L` are the user's values with codewords. The manual's sequence adds peak shape and asymmetry as step 4 (checked (manual)) |
| rietx | S/L and H/L are 0 until declared. `lab_bragg_brentano` and `instrument_calibrate` refine S/L, with H/L tied to it where no slit height is declared. No other preset does. A value read from an instrument file is fixed (checked (source)) |

No source read refines the term on a sample without being asked. Practice holds the instrument's
value, usually found on a standard. A named refiner declines to refine it at all.

## Which offset a fit refines on Bragg-Brentano, the zero or the displacement

Surveyed 2026-12-25 for WP-2369 (issue #1409 item 8): on a laboratory flat plate, which of the
zero shift and the specimen displacement does a sample fit refine?

| Source | What it does or says |
|---|---|
| GSAS-II, "Laboratory X-ray" tutorial | Refines the sample displacement with the cell. Sample position "is the most likely reason for peaks displacement errors in laboratory data, not the zero point" (checked (manual)) |
| GSAS, the fluorapatite experiment file `tests/data/FAP.EXP` | Refines `shft`, the displacement, with the zero held at 0 (checked) |
| FullProf manual | The general sequence refines the detector's zero point at step 2 and the `Sycos` displacement term at step 9 (p. 14). For Bragg-Brentano it calls displacement "by far the largest systematic aberration in this geometry" (p. 56) (checked (manual)) |
| TOPAS 5 Technical Reference | Ships a `Zero_Error` and a `Specimen_Displacement` macro. The user picks, and no advice on the choice was found (checked (manual)) |
| McCusker et al. (1999), *J. Appl. Cryst.* 32, 36-50 | Refine the cell and the 2θ correction first, "the zero offset and the deviations in 2θ caused by displacement of the sample" (p. 42). Check that the function suits the geometry (§ 12). No preference between the two (checked) |
| Rowles (2021), arXiv:2008.11046 § 3.4.1 | "an exact correlation between the two parameters". The two "should not be refined together", with the zero "fixed at a previously determined value" (checked, preprint) |
| rietx | `mccusker_default`, `mccusker_structural`, `profile_only`, `pawley_default`, `sample_refine` and `series_sample_refine` refine the displacement. `lab_bragg_brentano` and `instrument_calibrate` refine both (checked (source)) |

The sources that choose for a laboratory plate choose the displacement. FullProf's sequence is
written for every geometry, and it adds the displacement beside the zero late.

## A one-sided tail on a constant-wavelength line

Surveyed 2026-12-09 for WP-2351. The question is how a program draws the low-angle tail that a
flat specimen's transparency or beam footprint adds to a monochromatic line, beyond the peak
shift those effects also cause.

| Program | One-sided tail on a CW line | The shift alone |
|---|---|---|
| rietx | an instrument `tail_extent` equation, TOPAS's `exp_conv_const` kernel (WP-2351, since 1.14.0). `circles_conv` needs none of its own: it is FCJ at S/L = H/L (`tests/test_lab_instrument.py::test_fcj_at_equal_apertures_is_the_circles_kernel`) | displacement (cosθ) and transparency (sin 2θ) shifts on `bragg_brentano` |
| TOPAS | `exp_conv_const` and `circles_conv`, each with an extent written as an equation (Technical Reference, as WP-2351's Context records it; not re-read this session) | yes, by equation |
| GSAS-II 5.8.4 | none for a monochromatic lab or synchrotron histogram: its type `C` draws the FCJ pseudo-Voigt only (`GSASIIpwd.py:1698-1703`). Rise and decay exponentials exist for the pink-beam types `A` and `B` only (`getExpFCJVoigt3`, `getEpsVoigt`) (checked (source)) | `Shift` (cosθ) and `Transparency` (sin 2θ) on Bragg-Brentano (`GSASIIstrMath.py:3560-3565`, checked (source)) |
| FullProf | not checked | `SyCos`, `SySin` (the "Zero and displacement" row below, checked (manual)) |

Of the other programs read, only TOPAS draws the tail's shape on a CW line, and there it is the
fundamental-parameters route. GSAS-II models only the shift that transparency causes.

## Reflections past the fitted range

| Program | Margin |
|---|---|
| rietx | `REFLECTION_MARGIN_DEG` 0.5° each side |
| TOPAS | `extra_X_left`, `extra_X_right` 0.5° each side (checked (manual)) |
| GSAS-II | none: a reflection must lie strictly inside the limits (checked (source)) |
| RIETAN-FP | none: a reflection centred outside is dropped with its tails (ran) |
| FullProf | 3 × `Wdt` × FWHM above the upper limit (1.8° on PbSO₄); none below the lower (ran) |
| MAUD | `cutoff` × 0.1°, 3° at the default (checked (source)) |
| EasyDiffraction | 4° in 2θ each side of the included points (checked (source)) |
| BGMN | about the Kα₁-Kα₂ split, 0.05° at 30° to 0.6° at 150° (ran) |

The two cuts agree only for a pure Lorentzian. For a mixed peak, the height cut keeps more
tail than rietx's area cut. At 0.001 of the peak's height the window is ±1.6 FWHM at η = 0,
±4.2 at η = 0.1 and ±11.2 at η = 0.6. rietx's 2 % of the area gives ±1.0, ±1.6 and ±9.5,
before its 0.3° movement slack (`WINDOW_MIN_DEG`). Computed 2026-11-19 for WP-2228.

### A reflection centred past the range end

Surveyed 2026-11-19 for WP-2228, one agent, the GSAS-II lines from its source. The case: the
range ends inside the tail of a strong reflection centred just outside it. In a Le Bail or
Pawley fit, a neighbour's free intensity can absorb an unmodelled tail and drag the cell.

| Program | Its in-range tail | Le Bail or Pawley handling | Warning or guidance |
|---|---|---|---|
| rietx | the reflection's own window, which can hold no channel (WP-2228) | Pawley ridges an off-data intensity toward zero (`PAWLEY_OFF_DATA_RIDGED`, WP-1459); Le Bail nothing | none |
| GSAS-II 5.8.4 | not modelled: the reflection is not generated (`GSASIIstrIO.py:3177`) | the Pawley upper limit is clipped to the Pawley dmin (`GSASIIstrIO.py:3019-3025`) | the Pawley help page advises against reflections beyond the limits (checked (source), checked (manual)) |
| TOPAS (TR v5) | an ordinary peak, generated within `extra_X_right` | a free intensity like any other (inferred, not run); p.111 warns that low-d-edge Pawley intensities can be badly wrong | none found (checked (manual)) |
| FullProf | an ordinary peak, generated within 3 × `Wdt` × FWHM | none in the fit; `Dum = 3` leaves reflections near a limit out of R_Bragg and the hkl files | the manual warns a small `Wdt` leaves "discontinuities in the edges" (checked (manual)) |
| RIETAN-FP | not modelled: the reflection is dropped with its tails | none in the fit; the `.lst` marks `H` a reflection whose profile passes 2θmax, left out of R_B and R_F (§17.8.10) | §11.1 advises widening Le Bail profile ranges step by step (checked (manual)) |
| MAUD, BGMN, EasyDiffraction | not checked | not checked | not checked |

What practice adds up to: no program windows or restrains such a reflection specially. Either
it is generated and gets a free intensity on a sliver of data (TOPAS, FullProf, rietx), or it
is left out and its tail is unmodelled (GSAS-II, RIETAN-FP). FullProf and RIETAN-FP flag edge
reflections in their output. The literature read (McCusker et al. 1999 §5 and §12.4; Hill
1992; Le Bail 2005; Toby 2006) treats each peak's own cut-off and says nothing about a peak
centred outside the data. Pawley (1981), read 2026-12-04, says nothing about one either.

**A line an excluded region or a range end cuts** (read 2026-12-25). GSAS-II's Le Bail step
divides each line by its profile's sum over the points in range, as rietx does, and counts an
observed value below the background as zero, as rietx did until 1.16 (`GSASIImpsubs.py`,
`ComputeFobsSqCW`, checked (source)). It drops a reflection only where every one of its points is
masked, and marks no other. FullProf's `Dum = 3` leaves the reflections within `Wdt` × FWHM of an
excluded region out of R_Bragg and out of the hkl files. It is opt-in, and it goes by the distance
from the edge (manual of July 2001, PDF p.68, checked (manual)). rietx (2026-12-25) leaves a
reflection out of R_Bragg and R_F by default where no fitted point lies within half its FWHM of the
centre of its primary line. Its Fourier maps already used that rule, and its observation count takes any emission line. TOPAS: the pages a web search
found say how to exclude a range and nothing on a line it cuts, and the manual was not read again.

## Staging and what a stage holds

| Program | Staging | Held during a fit |
|---|---|---|
| rietx | plans of cumulative stages for a first fit; a stage may also fix (WP-2208); the closing stage re-solves the declared stages' end state. A re-fit of a model its last fit converged runs the plan collapsed into one stage, falling back to the stages when that stage is rejected (WP-2224, as a series' warm patterns have since v0.5) | reflection list, windows, FCJ nodes: per stage |
| RIETAN-FP | `NAUTO = 2`: early cycles refine subsets (background and scale; widths; asymmetry; widths and asymmetry; cell; atoms), then everything together to convergence. `NAUTO = 1`: the user lists the early cycles | windows follow every evaluation; Le Bail intensities per cycle |
| BGMN | automatic: isotropic models first, anisotropic ones added, then a closing run with everything free restarted from the answer; a weak anisotropic term is switched off | the ray-traced instrument function for the whole fit |
| MAUD | the refinement wizard: cumulative stages (scales and background; cell, zero, B; size and strain; atoms), no final all-free cycle | windows follow every evaluation; texture, strain, Le Bail intensities and structure factors per iteration |
| FullProf | none; the user runs successive files in the manual's advised order | windows and point assignment for the whole run (`Ias = 0`) |
| GSAS-II | none; scripting takes a user list | the reflection list per `Refine` call; windows every evaluation |
| TOPAS | none; `_rem` and `quick_refine` drop parameters for an iteration | the peak buffer up to its tolerances |
| EasyDiffraction | none | nothing: reflection list and windows rebuilt every evaluation |

None of the seven tests whether its answer depends on the path or the start, and none of
their manuals discusses it.

Outside diffraction, surveyed 2026-12-22 for WP-2341:

| Program | What it does | Checked |
|---|---|---|
| ADMB (statistical models) | every parameter carries a phase number, the step at which it is freed; earlier ones stay free. With no number it is freed in phase 1, so unphased is simultaneous | manual: Getting Started Guide § 7.2.1 |
| Stock Synthesis (fish-stock assessment, on ADMB) | the same, and a negative phase fixes a parameter. Advice is to free the overall scale first. "Bad phasing can lead to the estimation being trapped in a local minimum" | manual: "Guidance on Phases" |

RIETAN-FP's manual calls `NAUTO = 2` "recommended in most cases" (§ on Le Bail input, and
§17.3.17 for `NAUTO = 1`).

Surveyed 2026-11-19 for WP-2224. The three programs without staging run one solve of whatever
is free from the current values, so a re-fit in one stage is what their users do.

### When a fit stops

| Program | Stopping rule | Default |
|---|---|---|
| rietx | intermediate stages on the relative change in cost at 1e-6 (`intermediate_ftol`); the last declared stage and the closing stage, unless a stage declares its own `ftol`, once no free parameter's undamped Gauss-Newton shift reaches 0.1 of its esd (`shift_over_esd_tol`, WP-2317 R6, since 1.13.0) and that step is not predicted to lower χ² by more than 1 % (`PREDICTED_CHI2_REDUCTION_TOL`, #2721, since 1.16.0) | checked (source) |
| GSAS-II 5.8.4 | the relative change in χ², (χ²₀ − χ²₁)/χ²₀ < `min dM/M` = 0.001, tested every cycle, with `max cyc` = 3 cycles per `Refine` call (`GSASIIobj.py:20`; `GSASIImath.py:362, 374`; `GSASIImath.HessianLSQ`, `GSASIImath.py:164-432`) | checked (source) |
| FullProf | every shift under `Eps` × its esd ("Forced termination when shifts < Eps × e.s.d. A reasonable value is Eps=0.2 or lower", manual PDF p.77, line 9); `NCY` cycles cap it; `Dum = 1` drops the test for profile-matching phases; `Dum = 2` stops at the first cycle where χ² rises | checked (manual) |
| TOPAS | the change in χ² under `chi2_convergence_criteria` for three consecutive cycles, plus every `stop_when` attribute true (TR v5 p.96; v9 § 20.12); default 0.001, "sufficient for routine refinements", with 0.01-0.1 typical for structure determination (Durham wiki copy of the Technical Reference). Whether the change is relative is not stated | checked (manual) |
| RIETAN-FP 3.12 | `CONV`, "small positive number used for convergence judgement", applied over `NCONV` cycles, with `NCYCL` the cap. The shipped templates and examples set `CONV` = 1e-4, `NCONV` = 6, `NCYCL` = 50-100. What quantity `CONV` bounds is not stated in the text read. A stall ends as "Too large Marquardt parameter", then a one-pass Powell "fail-safe check of convergence" (manual §17.8.2; `New_features.pdf`) | checked (manual) for values; the quantity not found |
| MAUD | every parameter's step under `leastSquares.precision` = 1e-8 of its normalised value, or λ past 1e5 × λ_min; `iterations` default 3, the GUI tooltip saying "best values: 3-7" (`LeastSquareFit.java:121-124, 703-711, 1541`) | checked (source) |
| BGMN | "The program terminates the calculation if a refinement step is sufficiently small" (manual §5.1, p.24); `ITMAX` defaults to ten times the parameter count (variables page) | checked (manual); the threshold not found |
| Jana2020 | "Check for convergence: stop if" max change/s.u. falls below a set value for a set number of consecutive cycles; a PETS tutorial sets 0.4 in 1 cycle; the cookbooks set 10-100 cycles and damping 0.1-0.5 | checked (manual) for the test; the default not found |
| GSAS-I (EXPGUI, GENLES) | Σ(shift/esd)² over all parameters under the "Convergence Criterion", "Increase with large numbers of parameters" (Toby's GSAS slides, slide 25, checked (manual)); default 0.01 (a 2000 CCP14 reply by a GSAS developer, read only through a search excerpt) | checked (manual); the default recall |

Surveyed 2026-11-27 for WP-2317 (R5(c)), which replaced the GSAS-II, FullProf and TOPAS rows and added the last five.

**Correlated parameters** (2026-12-31, WP-2317, #2721). A test on each parameter's own shift over its
esd cannot see a step along a well-measured combination of parameters, since correlation widens every
single esd. Which programs could miss it:

| Program | What the stop reads | Sees a correlated step? | Status |
|---|---|---|---|
| FullProf, Jana2020, McCusker et al. (1999) §7 | the largest shift over its own esd | no | as in the table above |
| GSAS-I | Σ(shift/esd)² with each parameter's own esd ("GSAS considers the refinement to be converged when Σ(shift/ε)² is less than this", Toby's slides, slide 25) | no | checked (manual), re-read |
| cctbx `lstbx` (Olex2's refinement engine; the link to Olex2 is recall) | the largest shift over its esd under `convergence_as_shift_over_esd` = 1e-5 (`scitbx/lstbx/normal_eqns_solving.py`) | only through its much smaller limit | checked (source) |
| GSAS-II, TOPAS | the fall in χ² the last cycles made | yes, once a cycle has made it | as in the table above |
| MINUIT, the particle-physics fitter | the predicted fall to the minimum: stop when "the estimated vertical distance to the minimum (EDM) is less than 0.001\*[tolerance]\*UP", tolerance 0.1, so 1e-4 in χ² (`TMinuit.cxx`, help text of MIGRAD) | yes | checked (source) |
| R `nls` | the "relative-offset convergence criterion" of Bates & Watts: the part of the residual a step can still remove over the part it cannot, √(ΔᵀAΔ/S) at 1e-5 (`nls.R`, `convCrit`) | yes | checked (source) |

The last two are the joint shift in other units. Both programs outside diffraction that were read use
it, and no diffraction program read does. rietx reads MINUIT's quantity beside its single shifts since
1.16.0. It does not stop while the predicted fall is over 1 % of χ². No program read gives that number.

### What a reported refinement is expected to show

A test the field applies to the final cycle, separate from what stops a program.

| Source | Threshold | Status |
|---|---|---|
| McCusker et al. (1999) §7, p.46 | "the maximum shift/e.s.d. in the final cycle of refinement should be no more than 0.10" | checked (manual) |
| IUCr checkCIF, test SHFSU01 | `_refine_ls_shift/su_max` above 0.05 raises alert C, above 0.10 alert B, above 0.20 alert A; a missing value raises a test-not-performed alert | search excerpt of `journals.iucr.org/services/cif/checking/SHFSU_01.html` only; the page itself 403s |
| RIETAN-FP manual §17.8.3, citing Pecharsky & Zavalij | the IUCr asks \|Δx\|/σ ≤ 0.05 for single-crystal refinements; < 0.1 is satisfactory for powder data | checked (manual) |
| CIF core dictionary | `_refine_ls.shift_over_su_max`: "the largest ratio of the final least-squares parameter shift to the final standard uncertainty"; `_max_lt` for a ratio too small to measure | checked (manual) |
| rietx | reports `Statistics.max_shift_over_esd`, writes `_refine_ls_shift/su_max`, and quotes `MAX_SHIFT_CONVERGED` = 0.1 without comparing against it in the source (WP-2004, 2026-12-20); since 1.13.0 its last declared stage stops on that test (row above) | checked (source) |

### How far one iteration may move a parameter

TOPAS limits the move of each parameter type in one iteration, to "stabilize refinement"
(Technical Reference v9 § 2.18 and Table 2-1, read 2026-11-19). A cell length may move between
0.995·Val − 0.05 and 1.005·Val + 0.05 Å, and a Beq by ±10 Å². Part of its reach from a far start
rests on these limits. A peak's own width (`pv_fwhm`, `h1`, `h2`, `spv_h1`, `spv_h2`) may move
between 1e-6 and 2·Val + 20 calculation steps. A width of many more than 20 steps at most about
doubles, and one of 10 steps may reach 40. The floor is the only lower limit. A z-matrix distance
moves between 0.5·Val and 2·Val, and `scale` has only its floor of 1e-11 (Table 2-1, re-read
2026-12-23). rietx's fit, GSAS-II and FullProf take the damped
Gauss-Newton step with no limit per type (checked (source) for rietx and GSAS-II, (manual) for
FullProf's relaxation factors, which scale a shift rather than bound it).

## A site's multiplicity during a fit

Surveyed 2026-10-26 for WP-2052 (issue #1088); the GSAS-II lines re-read 2026-11-01.

| Program | When a site's multiplicity is decided | Status |
|---|---|---|
| rietx | at the first `fit()` or `run_stage()`, from the coordinates the call starts at; every stage compile and the closing compile reuse it, later calls on the same `Refinement` or `JointRefinement`, and a series' next pattern, keep it until the site's coordinates, occupancy or space group change, and a return to a step in the history brings its fit's back (WP-2418, WP-1990); a rigid body keeps the site symmetry its fit began with until its pose, an occupancy or the group changes, and a cell set later moves its atoms without ending that (WP-2418); and `SITE_MULTIPLICITY_KEPT` names a site the returned coordinates would recount; the refinement CIF states such a site as one atom of the fitted content (#2716) | checked (source) |
| GSAS-II | once, at setup: `Amul` is read from the stored atom record (`GSASIIstrIO.py:1762`) and the structure factor weights every operation by `Mult·frac/nOps` (`GSASIIstrMath.py:1279`); it is rewritten only when the user edits or transforms the atom. Because every operation is summed at that weight, a site that leaves a special position keeps `Mult·frac` atoms per cell; rietx gives such a site its full orbit at its occupancy, as it did before WP-2052, and only a rigid body's pose reaches that case | checked (source), 5.8.4 |
| TOPAS, FullProf, RIETAN-FP, BGMN, MAUD, EasyDiffraction | | not checked |

## Surface roughness starting values

| Program | Pitschke | Suortti | Default start |
|---|---|---|---|
| rietx | `RoughnessPitschke` | `RoughnessSuortti` | c and b seeded at 0.3 by the roughness stage |
| RIETAN-FP | yes | yes (and Sparks, Sidey) | none given |
| FullProf | the P₀, Cp, τ form | no | none; shipped examples start Cp 1.23-1.50, τ 0.134-0.145 |
| TOPAS | `Surface_Roughness_Pitschke_et_al` | `Surface_Roughness_Suortti` | not in the reference (in `Topas.inc`, not read) |
| GSAS-II | no | `SurfaceRough` | SRA = SRB = 0, not refined |
| BGMN, MAUD, EasyDiffraction | no | no | |

## An automatic divergence slit

Surveyed 2026-12-26 for WP-2424, in the programs' public documents and in MAUD's repository.
The slit keeps the irradiated length constant, so the intensity is a fixed slit's times sin θ.

| Program | The slit | Where it acts |
|---|---|---|
| TOPAS 5 | macros `Variable_Divergence(c, v)` for a constant sample length, or its parts `Variable_Divergence_Intensity` (`scale_pks = Sin(Th)`) and `Variable_Divergence_Shape` (Technical Reference, checked (manual)) | the calculated peaks |
| MAUD | the option `getAutomaticSlit()` of the Bragg-Brentano geometry, `lp *= Math.sin(positionHalf)` in `GeometryBraggBrentano.java` (checked (source)) | the calculated peaks |
| BGMN | the slit width `HSlitW` as a function of `zweiTheta`; N. Döbelin's lesson 3 gives it for a constant 15 mm (checked (manual)) | the calculated peaks, by ray tracing |
| WinMProf | multiplies the calculated pattern by sin θ; its author calls that better than dividing the data (A. Le Bail's page on low-FWHM data, checked (manual)) | the calculated peaks |
| HighScore Plus | *Convert Divergence Slit*, automatic to fixed (checked (manual)) | the data |
| Profex, writing for FullProf | converts the data, since "Fullprof expects all scans to be measured with a fixed divergence slit" (Profex 4 UI reference, checked (manual)) | the data |
| FullProf | no term found; the current manual could not be opened | not found |
| GSAS-II 5.8 | a repository search for "divergence" and "slit" finds the fixed slit of the fundamental-parameters box alone | not found |

No program was found that corrects a pattern because its file names the slit. In each, the user states
the slit or runs the conversion. McCusker *et al.* (1999, p. 37) do not recommend such slits for a
Rietveld refinement.

## Peak-width limits

| Program | U, V, W, X, Y limits | Negative width | Sample-broadening limits |
|---|---|---|---|
| rietx | floors only since 2026-10-21 | Γ_G² clamped at 1e-8 deg² | `lor_size` etc. by their own schema |
| GSAS-II 5.8.4 | none | per reflection, σ² = U tan²θ + V tanθ + W + sample term is clamped by value to ≥ 0.001 centideg², and γ to ≥ 0.001 centideg (`GSASIIstrMath.py:3900-3903`, checked (source)) | none |
| FullProf | none | Γ_G set to 1e-10 with a message; peaks vanish (ran) | none |
| RIETAN-FP | none | refused at the start; a step to one is rejected | none |
| TOPAS | no u-y rows in Table 2-1. None for TCHZ in Table 3-1; the PV and SPV widths `pv_fwhm`, `h1`, `h2`, `spv_h1`, `spv_h2` have a default min of 1e-6 (TR v5 §3.8 Table 3-1, p.7) | TCHZ's G is a square root (§6.2, p.27), and "Sqrt(x) for x < 0" throws a floating-point exception that "min/max equations, or Min/Max functions or If statements can be used to avoid" (§4.2, p.13, checked (manual)). V6 adds `force_positive_fwhm`, which a forum reply says "modifies the meaning of your equations" (forum thread 705, read through a search excerpt only). Whether the `TCHZ_Peak_Type` macro guards the root is in `Topas.inc`, not read | `CS_L` 0.3 nm to min(2·Val + 0.3, 10 000) |
| MAUD | the GUI's ±0.5, ±0.3, ±0.1 on U, V, W are not enforced: `FilePar.checkBound` has its test commented out "for the moment" (`FilePar.java:3295-3301`, checked (source)) | HWHM = √(Σ cᵢ tanⁱθ)/2. A negative sum gives NaN, and NaN or anything under `minimumHWHMvalue` = 1e-7 is reset to 1e-7 (`InstrumentBroadeningPVCaglioti.java:578-580, 645-646`, a preference `instrBroadening.minimumHWHMvalue`, checked (source)). The Gaussian fraction η is clipped to [0, 1] | size 50-5000 Å, strain ≤ 0.005, not enforced |
| EasyDiffraction | none | H_G² floored at machine ε; a negative H_L passes | none |
| BGMN | no Caglioti widths; the instrument function is ray-traced | fatal error (ran, earlier survey). The sample widths are bounded by declaration: `PARAM=B1=0_0` gives B1 a lower bound of 0, and `B2` is parametrised as a square ("Using the square of the broadening solves a convergence problem", variables page; manual §4, p.12, checked (manual)) | the bounds a structure file declares; Profex writes B1 ≤ 0.01 and k2 ≤ 1e-4 into the files it creates |
| Jana2020 | not found | not found | not found |
| GSAS-I (EXPGUI) | not found | not found | not found |

### A width an equation sets

Read 2026-11-22 for WP-2153, TOPAS only. TOPAS 5's Technical Reference defines TCHZ's
Gaussian width as G = (U tan²θ + V tanθ + W + Z/cos²θ)^0.5 (§ 6.2, p. 27; checked
(manual)). It does not say what happens when the sum is negative. `force_positive_fwhm`
is not in the v5 reference. So whether TOPAS clamps a negative Γ_G², takes its
magnitude or stops is not checked. The ZrP₂O₇ input WP-2151 ran (Stinton & Evans 2007)
stores a negative v and w for two of its three phases' TCHZ, and silicon's Γ_G² is
negative at every reflection, so that input relies on whatever TOPAS does there.
rietx's LM driver holds the total width, an equation's term included, inside the step
wherever the term is exact at the stage's frozen angles (WP-2153). TRF and an inexact
term are reported after the fit by `PEAK_WIDTH_NOT_POSITIVE`.

### The derivative at a width floor

Surveyed 2026-11-27 for WP-2317 (R4). What a program does when the computed width reaches its floor, and what the Jacobian then says. That decides whether the fit is pulled back off the floor, stays there, or stalls.

| Program | How a width is kept positive | Derivative at the floor | Status |
|---|---|---|---|
| rietx | Γ_G² ≥ 1e-8 deg² (`caglioti._MIN_GAMMA_G2`) and Γ_L ≥ 0, held as linear inequalities inside the LM step at every reflection (WP-1938, WP-2153; `least_squares.gaussian_width_inequalities`). The by-value clamp stays as a backstop, and TRF reports `PEAK_WIDTH_NOT_POSITIVE` after the fit | the step cannot cross the floor, so the Jacobian stays that of the model actually computed | checked (source) |
| GSAS-II | clamp by value, per reflection | ignores the clamp: dσ²/dU = tan²θ etc. are taken unconditionally (`GSASIIstrMath.py:4493`), so a clamped reflection still reports a gradient for a width it does not have, and keeps pulling U, V, W | checked (source) |
| MAUD | reset by value to 1e-7 | numerical derivatives (`leastSquares.derivativeStep` 5e-4) see a flat model while a step stays under the floor, so the column of a floored reflection is zero there (inferred from the source) | checked (source), derivative inferred |
| FullProf | Γ_G set to 1e-10 with a message; the peaks vanish | not documented | ran (earlier survey); not re-confirmed on 2026-11-27 |
| RIETAN-FP | refused at the start; a step to one is rejected | not documented | earlier survey; the manual text was not found on 2026-11-27 |
| TOPAS | the user's min/max or `Min`/`Max`/`If` in the width equation (§4.2); the v6 `force_positive_fwhm` | an `If`/`Max` floor gives a zero derivative on the clamped side; a min/max limit is a bound held by the bounded conjugate-gradient solve (§5.4, p.18) | checked (manual) for the mechanisms; the default behaviour on a negative TCHZ sum not found |
| BGMN | bounds on parameters, held inside its constrained step ("parameter ≥ lower boundary and/or parameter ≤ upper boundary", manual §5.1, pp.23-24) | the constrained step lands on the bound; the model is defined there | checked (manual) |
| Jana2020, GSAS-I | not found | not found | not found |

Two of the seven clamp the width by value (GSAS-II, MAUD), and FullProf substitutes a tiny width. BGMN holds bounds inside the step, but on parameters and not on the width. TOPAS leaves it to the input file. No program documents a constraint on the total width inside the step, which is what rietx does.

## Limits a control file declares

Surveyed 2026-10-30 for PR #1199 (the `.pcr` reader's `Nre` limits), FullProf only, from its manual and runs.

FullProf's hard limits (`Nre` > 0, one LINE 47 per limit) clamp in least squares, not only
in simulated annealing (ran). On FullProf's own `ce1.pcr` (`Cry = 0`, which ships two limits),
a limit of [5.400, 5.405] Å on cell a, below its converged 5.41222(3), held a at 5.40500(3)
from the first cycle. The volume went from 158.536 to 157.902 Å³. The `.out` file lists the
limits it read and converts a cell limit to its internal metric. A limit applies to the first
value carrying its codeword, and that value must have a positive sign and a unit multiplier.
Other values tied to it follow through their multipliers (manual § Hard limits for parameters,
LINE 47; checked (manual)). The periodic boundary type (`IBOUND = 1`) was not tested. MAUD's declared
limits are not enforced by its least squares (§ Peak-width limits above). The other five
programs were not surveyed for this.

rietx's `.pcr` reader follows that mapping since 1.13.0 (1.12.0 and earlier read the limits and applied none). It sets a limit as the built entry's
`min` and `max` where the value it belongs to builds an entry in FullProf's own units: a cell
entry rietx refines, a `Biso`, or March r. It reports every other limit with its reason, at
`warning` where the file's value sits on the limit or past it
(`rietx.io.projects.fullprof.limit_readings`, checked).

## A neutron instrument's starting width

Surveyed 2027-01-01 for the constructor's default (WP-1312): what a constant-wavelength neutron fit starts from when the
user gives no width.

| Program | Starting width |
|---|---|
| rietx | 0.5° at every angle since 2027-01-01. The X-ray constructors start at about 0.03° |
| GSAS-II 5.8.4 | asks for an instrument file at import. With none, it offers a list of default instruments, whose one constant-wavelength neutron entry is ILL's D1A, 0.31° at its narrowest |
| FullProf | none. U, V and W are numbers in the `.pcr`, and its school takes them from a standard |
| TOPAS | no neutron default found in public documentation |

## Instrument and specimen widths refined together

Read 2026-10-23 (WP-2002, 8th session), after removing rietx's U and Y floors exposed the
degeneracy those floors had been breaking. An instrument width coefficient and a specimen
broadening term with the same angular shape are exactly degenerate when both are free: the data
fix only their sum. The pairs, in each program's own letters, follow from the formulas cited
below. Gaussian, in the variance: the instrument's tan²θ term (U) and the specimen's Gaussian
microstrain; and where a program has a 1/cos²θ instrument term (FullProf's IG, TOPAS's Z), the
Gaussian size. Lorentzian, in the width: the instrument's tanθ term and the specimen's Lorentzian
microstrain, and the instrument's 1/cosθ term and the Lorentzian size. FullProf and
EasyDiffraction call the tanθ Lorentzian term X and the 1/cosθ one Y; GSAS-II, RIETAN-FP and
rietx call them the other way round, Y and X. In GSAS-II a microstrain's Gaussian part enters
the variance squared, so it goes as tan²θ like U.

| Program | Positivity enforced on | Both twins refined together | Instrument function alone kept positive |
|---|---|---|---|
| GSAS-II 5.8.4 | the total width, `max(0.001, …)` per reflection (`GSASIIstrMath.py:3900-3903`) | no check pairs instrument and sample flags (grep of five modules); size and mustrain refine flags off by default (`GSASIImath.py:6295-6298`), `.instprm` widths off (`GSASIIfiles.py:531`); singular parameters dropped and pairs above 0.95 listed after the fit (`GSASIIstrMain.py:54-139`) | no |
| FullProf 8.20 | the user's | structural: with a resolution file (IRF, `Res=`) the instrument lives there and the `.pcr` terms "have a meaning" as sample size and strain, V and W to be fixed at zero (manual p. 21, p. 51); the shipped `cuf1k.pcr` holds U, V, W, X at 0 and refines Y with the Stephens terms; without an IRF, only the general advice to refine correlated parameters separately (p. 14); size and strain last in the advised order (p. 13) | no |
| RIETAN-FP 3.12 | refuses a negative width | manual: U, V, W do not converge stably together and adding P makes the matrix singular; fix V and W from a well-crystallised standard with P = 0, then subtract the standard's U and Y by hand to read strain (manual pp. 35, 106-107; paraphrased, its licence forbids copying) | no |
| TOPAS v9 | opt-in `force_positive_fwhm`, on the convolution widths (§7) | nothing in the reference; no default limits on u-z (Table 2-1); the `CS_*`/`Strain_*` macros are exact twins of the TCHZ terms (§7.2, §22.1); nothing refines unless marked (§2.1) | no |
| BGMN 4.2 | B1 cannot be negative; bounds by `start_lower^upper` (§4.2, App. A.4) | impossible by design: the instrument function is ray-traced or learnt from a standard (`STANDARDPAR`, §10.3) and has no refinable width, which the manual calls the reason the refinement is robust (§5.5) | not refinable |
| MAUD 3.07 | the total half-width, floored at 1e-7° (`InstrumentBroadening.java:45-46`) | nothing (grep of the tree; `FilePar.checkBound` is a stub); help text says free U, V, W by hand after one cycle; Delft strain is Gaussian in tanθ, so it twins the instrument's tan²θ variance term (`SizeStrainDelf.java:57-65`) | no |
| EasyDiffraction 0.21.1 | H_G² floored at machine ε; H_L unfloored (`cryspy/.../powder_diffraction_const_wavelength.py:122-123`) | no constant-wavelength sample term to pair (`easydiffraction/analysis/calculators/cryspy.py:849-854`); cryspy's own per-phase terms add to the instrument's and are degenerate by construction; correlations shown on request only; every parameter starts fixed (`core/variable.py:46-49`) | no |

**The practice.** No program floors an instrument coefficient, and none keeps the instrument
function alone positive; positivity, where enforced, is on the total width. None refuses, warns
about or automatically holds a twin pair. Every program that separates instrument from specimen
does it by holding the instrument from a standard: FullProf (the IRF) and BGMN (ray tracing) by
design, RIETAN-FP by its advised protocol, GSAS-II through defaults that leave the sample terms
off. Three readers checked every citation above in the source or manual on 2026-10-23; their
scratch copies were not kept. The claims they marked inferred are TOPAS's quadrature/linear
combination rule (not stated in the reference), the scope of `force_positive_fwhm`, and
FullProf's constant-wavelength combination rule with an IRF.

### When one twin reaches its limit, and a re-run

Read 2026-11-19 (WP-2225), one session, GSAS-II source only; the TOPAS row added 2026-11-20
from the TOPAS 5 Technical Reference. rietx holds the instrument half of
a twin pair for the stage whenever the specimen half is free. Its test reads no bound. A
specimen width that lands on its floor of 0 therefore leaves its instrument partner held where an
earlier stage put it, and no free parameter in the stage can narrow that part of the width.

| Program | A refined parameter that reaches a limit | A re-run of a converged refinement |
|---|---|---|
| rietx | the step lands it on its box bound and it stays free; its instrument twin stays held (`refine._width_twin_flats` reads C and no bound, checked (source)) | `fit` runs the plan's stages again. The stage that frees the instrument widths and no twin re-solves them, so each staged re-fit moves them once (measured, WP-2225). WP-2224 makes a re-fit one stage, which applies the hold again and moves nothing |
| GSAS-II 5.8.4 | limits are the user's (`Controls['parmMinDict']`, set in the GUI; none by default). After a refinement, a variable outside its limit is reset to the limit, its esd set to 0, and frozen for later refinements with a printed warning. Its partner keeps refining (`GSASIIstrMain.py:573-599`, `dropOOBvars` at `:1198`, checked (source)) | the frozen list is removed from the vary list at the start of every refinement (`:530-542`, checked (source)); each refinement starts from the stored values (inferred) |
| TOPAS 5 | `min`/`max` on a `prm`, kept inside the solve by a bound-constrained conjugate-gradient step (Coelho 2005). The parameter stays refined. At the end of the refinement, a value close to its limit is printed with `_LIMIT_MIN_#` or `_LIMIT_MAX_#` appended, where # is the limit; `no_LIMIT_warnings` suppresses this. Its partner is untouched (Technical Reference §3.8 and §5, checked (manual), 2026-11-20, WP-2225) | `num_runs` re-reads the INP (§ A stage that fixes a parameter) |
| FullProf | not checked | the program rewrites the PCR and a re-run continues from it with the same codes (§ A stage that fixes a parameter) |

In GSAS-II the parameter that crossed its limit is the one taken out, and its partner keeps
refining. In TOPAS it stays refined at its limit, and the output marks it. Neither touches the
partner. rietx's analogue of TOPAS's mark is `FLOOR_HIT` on a floor of 0 and `BOUND_HIT` on
any other limit, and rietx marks a limit only when it carried load. No program holds an instrument width because its specimen twin is free
(the table above), so none meets this case in the form rietx does.

### A width per phase in a mixture, for quantification

Read 2026-12-27 (WP-2073, hunt 13) by one agent. The session re-read each quotation below in its
source; the MAUD row is the agent's reading alone. The question is what a program or a guide does with peak widths when the weight fractions of
a mixture are wanted.

| Source | Where a mixture's width lives | What it says to refine | A minor phase |
|---|---|---|---|
| TOPAS 5 | in each `str`, as its own `CS_L` and `Strain_*`; the macro's limits are 0.3 and 10000 nm (checked (manual)) | the Durham multiphase tutorial starts with one shape for all three phases, then "Try giving each phase a different set of peakshape parameters", with the sharpest phase as the instrument (checked (manual), step 9) | a Bruker course: "Check crystallite size of all phases for reasonable values", with a `min` and a `max` (checked (manual), Cordes, slide 59) |
| GSAS-II | per phase and histogram: size 1 µm and microstrain 1000, neither refined until the user asks (`SetDefaultDData`, checked (source)) | no quantification tutorial was found | not found |
| GSAS, León-Reina *et al.* 2016 | peak shape terms per phase | scales, background, cells, zero, "peak shape parameters", texture where needed (checked (paper), § 2.2.3) | not stated |
| FullProf | in each phase's block (checked (manual)) | no advice found on widths for quantification | not found |
| MAUD | a size and strain model per phase (`SizeStrainSymDefault.java`, checked (source)) | no order given | not found |
| BGMN, Profex | `B1`, `k1`, `k2` in each phase's structure file (checked (manual)) | widths with everything else, in one step | "including upper limits for peak broadening" for rutile at 0.9 % and microcline at 1.1 % (checked (manual), BGMN manual pp. 66-67) |
| Aranda, De la Torre & León-Reina 2012, *Rev. Mineral. Geochem.* **74**, 169, p. 197 | per phase | a high-content phase: two shape terms at least, one Gaussian and one Lorentzian. An intermediate one: fix one, refine the other, "and check that it does not get a very large, unreasonable, value" | "refined with extreme care or kept fixed to goods values". The three classes shift with peak overlap (checked (paper)) |
| Rowles 2021, *J. Appl. Cryst.* **54**, 878 | per phase | with phases of like intensity the best model refined size and strain | "the best refinement model was one that refined a minimum of parameters" (checked (paper), preprint p. 38) |
| Madsen *et al.* 2001, the round robin | — | lists as an error that "Peak widths were set to unrealistically small values and not refined", with "the potential to affect the scale factors and hence the QPA" (checked (paper), PDF p. 14) | — |
| Scarlett *et al.* 2002, its second part | — | — | lists as an error refining the *structural* parameters of phases at "only a few wt%" (checked (paper)) |

**The practice.** Every program read keeps the specimen's width with the phase. No source advises one
width for all phases as the final model; the Durham tutorial starts there and leaves it. For the phases
that carry the pattern, the guides free a width each. For a minor phase they part: hold it at a value
from elsewhere (Aranda), limit it (BGMN, Bruker), or free as little as possible (Rowles). None gives a
threshold that would carry over, and none measures how far a shared width moves a fraction. ITC Volume H,
chapter 3.9, Hill & Howard (1987) and Bish & Howard (1988) were not read: no copy is held.

## Extinction

Surveyed 2026-10-24 for WP-2044, one agent across six programs, with each
load-bearing line re-read by the lead. Sabine's powder model is
E = E_L·cos²θ + E_B·sin²θ. Its Laue half E_L is printed as a series for x ≤ 1
and an asymptote above (Sabine, Von Dreele & Jørgensen 1988, eqs 3-4; ITC C
§6.4.5). Both truncate e^(−x)·[I₀(x) + I₁(x)], the integral ITC describes,
checked by quadrature in WP-2044. The table gives each program's value of E_L
on either side of x = 1.

| Program | Powder extinction model | E_L at 1⁻ / 1⁺ | Derivative |
|---|---|---|---|
| rietx (to 1.9) | Sabine, GSAS-II's branches | 0.6742 / 0.6981, +3.6 % | forward difference (checked (source)) |
| Sabine's paper, ITC C | series and four-term asymptote | 0.6823 / 0.6678, −2.2 % | — |
| exact (WP-2044) | e^(−x)·[I₀ + I₁] | 0.6737, continuous | dE_L/dx = −e^(−x)·I₁/x |
| GSAS-II | Sabine: six-term series, two-term asymptote, switch at x = 1 | 0.6742 / 0.6981, +3.6 % | analytic per branch (checked (source)) |
| MAUD | Sabine: the paper's series, and its asymptote with the bracket inside the square root, switch at x = 1 | 0.6823 / 0.7299, +7.0 % | none in the class, so numerical (inferred) |
| TOPAS | no keyword; §16.6 suggests an empirical `scale_pks = 1/Sqrt(1 + 1e-5·extinction·I)`, with no angle dependence | — | numerical for an expression (inferred) |
| FullProf | one empirical powder parameter (`Extinc`, the SHELX-style form); `Ext-Model` is single-crystal only | — | not found |
| EasyDiffraction (cryspy) | Becker-Coppens, single crystal only; no powder use found | — | analytic |
| RIETAN-FP | none (the manual calls secondary extinction negligible for powders) | — | — |
| BGMN | none found in the keyword table | — | — |

No program evaluates E_L continuously. The two that carry Sabine's E_L both
switch branches at x = 1, and neither gives a reason. TOPAS's expression
language has no modified Bessel function (Table 3-1; "there is no Bessel
function", near §16 on modulated structures). Its functions are Sqrt, Exp, Ln,
the trigonometric and hyperbolic functions, the Erf, Erfc and Gamma
approximations, Abs, Min, Max, Mod, Round and Sign, with If, For and Sum.

Sources: GSAS-II `GSASIIstrMath.GetPwdrExt` and `GetPwdrExtDerv`. MAUD
`src/it/unitn/ing/rista/diffr/sfm/ExtinctionSabineModel.java:140-146`, with the
same constants in the 3.07 jar by `javap`. TOPAS Technical Reference v9 §16.6
and Table 3-1. FullProf manual, the scale line's `Extinc` and the `Ext-Model`
entry in the 2002 news. cryspy 0.13.0 `A_functions_base/extinction.py`, and
EasyDiffraction `analysis/calculators/cryspy.py:1575-1576` ("single crystal
only"). RIETAN-FP 3.12 manual, by full-text search (one hit, on secondary
extinction). BGMN by the binary's keyword table, with no manual
installed.

### Is powder extinction refined unasked?

Surveyed 2026-11-03 for WP-1944 (issue #877), on whether a structural
refinement frees extinction by default.

| Program | Where the parameter lives | Refined by default | Mark |
|---|---|---|---|
| GSAS-II 5.8.4 | every phase-histogram pair carries `'Extinction': [0.0, False]` | no; the user ticks it | checked (source): `GSASIIddataGUI.py:1436`, `GSASIIphsGUI.py:9412`, `GSASIImath.py:6300` |
| FullProf | `Extinc` on each phase's scale line, with its own codeword | no; a codeword of 0 holds it, and nothing turns it on unasked | recall, not checked |
| TOPAS | no keyword (table above) | nothing to refine | checked (manual), table above |
| RIETAN-FP | none (table above) | nothing to refine | checked (manual), table above |
| BGMN | none found (table above) | nothing to refine | inferred from the binary's keyword table, table above |

No program surveyed refines powder extinction unless the user asks. GSAS-II
matches rietx's data shape: the parameter exists on every phase at 0. It
differs in the refine flag. None of these programs ships a staged plan, so
none has a stage that could free it on the user's behalf.

## A sharp peak no phase accounts for

Surveyed 2026-10-25 for WP-2036, on what `tests/test_acceptance_extra_peaks.py` should assert.

- McCusker et al. (1999), *J. Appl. Cryst.* 32, 36, checked (manual). §12.6: small unindexed peaks
  found in other preparations too are probably not an impurity, though they may be the
  sample holder's. Peaks that vary between preparations probably belong to a second phase,
  which is identified and refined as a second phase where its structure is known. The paper
  never recommends excluding the region, and quantifies no bias from leaving a peak
  unmodelled. §10: e.s.d.'s assume counting statistics are the only error, and "reflect the
  precision of the refined parameters and not their accuracy". An unmodelled peak is a
  systematic error of the kind they say an e.s.d. cannot estimate.
- GSAS-II 5.8.4, checked (source): background peaks, each with a refinable position, intensity and
  Gaussian and Lorentzian width (`BkPkpos`, `BkPkint`, `BkPksig`, `BkPkgam`;
  `GSASIIpwd.py:1093-1096`), are the same mechanism as a declared extra peak.
- TOPAS, not read this session: `xo_Is` single peaks, recorded as prior art in WP-1103.

So practice declares an intruder, or identifies its phase. What modelling it buys is claimed
as a sound fit, not as a measured gain in accuracy. rietx's own measurement agrees: on the
SRM 660c fixture, ignoring two holder lines moves the cell 0.4 ppm and reports an esd 9.9×
the clean fit's. Rwp rises 4.4× in the same arm, and an esd scales with √χ², so the larger
esd reports the worse fit; it does not measure the bias.

## What GSAS-II's March-Dollase, extinction and Stephens numbers mean

Read and run 2026-12-26 for WP-1911, GSAS-II 5.12.0 (source, and its functions evaluated by
`tests/data/make_gsas2_corrections.py` on sixteen Laue settings).

| Term | GSAS-II | rietx | Same number |
|---|---|---|---|
| March-Dollase | `GSASIIstrMath.GetPrefOri` (`:3024`): the orbit mean of [(r·cos α)² + sin²α/r]^(−3/2), the axis a reciprocal-lattice vector | the same | yes |
| Extinction | `GetPwdrExt` (`:3079`): Sabine's, with x = E·F²·(λ/V)², an X-ray x times 0.079411·(1 + cos²2θ)/2, F in electrons or 10⁻¹² cm | the same x, the Laue part in closed form | yes |
| Stephens strain | `GSASIIspc.MustrainCoeff` (`:3317`): each monomial carries 1, 2, 3 or 4; a mixing number splits the width | bare monomials, all Lorentzian | after that integer |
| Surface roughness | `GSASIIpwd.SurfaceRough` (`:129`): Suortti's a and b, Bragg-Brentano only | the same | yes |
| Cylinder absorption | `GSASIIpwd.Absorb` (`:158`): µR by Lobanov & Alte da Veiga's fit, Debye-Scherrer only | µR by Rouse (1970) | yes, to 1.6 % of A at µR ≤ 1 |

GSAS (LAUR 86-748, p. 136) prints the same March-Dollase function, then a second form for an axis along
the beam and a sum over several axes. Which record field chooses the form was not established.

## Which axis a March-Dollase texture has

Surveyed 2026-12-24 for WP-2004, on when the report may name an axis.

- International Tables C, § 2.3.3 (read in the library copy). "The preferred-orientation plane is selected
  by trial and error." The route it gives refines each of the first dozen allowed hkl and takes the lowest
  R(Bragg). It warns that specimens of one material may show different planes, and that the plane found may never
  have occurred in the crystal morphology.
- GSAS-II and EXPGUI (manual pages). The user states the axis, and r refines along it.
- O'Connor & Li (abstract only, the paper is behind a paywall) urge caution with the March formula.
- Dollase (1986) is the model's source. It is not held on this machine, so its text on choosing the
  axis was not read.

- TOPAS (Technical Reference, version 5, § 11.5.4, p. 142, read 2026-12-26). The user states the axis as
  the indices of a plane. The equation is (r² cos²α + sin²α/r)^(−3/2), averaged over the equivalent planes,
  so r means what it means in rietx and in GSAS. It does not depend on the specimen's geometry. The `PO`
  macro takes one axis and `PO_Two_Directions` takes two with a fraction. The manual does not say
  whether the macro's argument is r or 1/r.

So practice tries axes and keeps the best scorer, or takes the axis from the user's knowledge of the
habit. No source found says when two axes score too close to choose. rietx keeps the trial over
axes and adds that test: an axis is named when the next trails by more than 10 in ΔBIC (Kass & Raftery
1995, "very strong"), and the axes are ranked otherwise.

## Where a March-Dollase r starts in a cubic phase

Surveyed 2026-12-29 for WP-0307. The factor is stationary at r = 1 in a cubic class, whatever the axis, so a
least-squares step from r = 1 is zero. The question: what does a program do about the start?

| Source | The start | On the flat start |
|---|---|---|
| GSAS-II (master, read 2026-12-29), checked (source) | 1.0, refinement off (`GSASIIddataGUI.py:1512`, `GSASIIphsGUI.py:9629`) | nothing found. The derivative is the analytic one (`GetPrefOriDerv`, `GSASIIstrMath.py:3038`), and the solver drops a variable whose diagonal is under 1e-14 for that cycle with a printed line (`GSASIImath.py:263-266`) |
| TOPAS (Technical Reference, version 5, and TOPAS-Academic's of 2026-12-03), checked (text search) | the user writes it in `PO(c, v, ang, hkl)`; one printed example uses 0.8 | nothing found |
| FullProf (manual), checked (text search) | the user writes `Pref1`; 1 is stated as no preferred orientation | nothing found |

None of the three programs read moves the start or warns by name. RIETAN-FP, BGMN, MAUD and EasyDiffraction were
not checked. rietx keeps the start and says that r cannot move (`FLAT_DIRECTION`), and advises
one fit from each side of 1.

## What a program says when the atoms absorb a texture

Surveyed 2026-12-27 for WP-2004. A preferred orientation left out of the model moves the refined atoms,
which then hide it. The question: what does a program print about that, or about how far the atoms moved?

| Source | On a texture left out | On the atoms' movement |
|---|---|---|
| GSAS-II (master, `6cce0570`, 2026-12-25), checked (source) | nothing found in `GSASIIstrMain.py` | "Maximum shift/esd = … for all cycles" (`:411`): the largest total shift from the starting set over its esd, over all parameters, with no name and no length |
| SHELXL, from a listing quoted in ShelXle's source, not run | not applicable, single crystal | each cycle's largest shift in Å with its atom, "Max. shift = … A for …", and the largest change of U |
| TOPAS (Technical Reference, version 5), checked (text search) | nothing found | nothing found |
| FullProf (manual), checked (text search) | nothing found | nothing found. It advises fixing displacement parameters that act "as a dumping ground for systematic errors" |

The literature leaves the check to the refiner.

- McCusker et al. (1999) § 4: where the intensities show a strong hkl dependence, "preferred orientation of the
  crystallites should be suspected". Their checklist for a fit that converged with unreasonable thermal
  parameters asks "Is there preferred orientation in the sample?". The second of their two main criteria is the chemical sense of the structure.
- Ahtee et al. (1989): "some of the effects of texture are absorbed in the B values", and without the
  correction a refinement "might fail totally".
- Popa (1992) fixed the published Al₂O₃ structure in the early stages, refined the texture, and then freed all.

So no program surveyed tests for a texture the atoms have absorbed. Reading the texture with a trusted
structure held is practice. rietx printed the three largest shifts from the start for part of
2026-12-27 and took them out: four of 14 sound deposits read 1 to 2 Å, from a hydrogen or a split site.
The history tree's `diff(a, b)` gives each coordinate's change.

## A background peak that narrows onto a line

Surveyed 2026-12-24 for WP-2005, on `HUMP_TOO_NARROW` (a background peak narrower than four
instrument widths). Since WP-2004 the warning is a time-of-flight bank's alone, and a scan's
ratio is `RefinementResult.hump_width_ratios`. The question: does a program let the user add a broad background peak, does the
user set its limits, and does anything warn when its width falls to a sharp line's?

| Program | Broad background peak | Limits | A warning about its width |
|---|---|---|---|
| TOPAS (Technical Reference v9), checked (manual) | a peak phase `xo_Is`, or a `fit_obj` | the user's `min` and `max`, or the built-in ones of Table 2-1: a pseudo-Voigt width runs from 1e-6 to 2 × value + 20 steps | not found: the 14 lines that mention a warning were read, and none is about a peak's width. A parameter that ends on a limit is flagged, "independent parameters that refined close to their limits are flagged with "_LIMIT_MIN_#" or "_LIMIT_MAX_#"" (§ 2.18) |
| GSAS-II (`ecf29b9f`, 2026-12-18), checked (source) | up to 29 "Background Peaks" (`help/powderbkg.html`) | the user's; none is set by default. The code floors the widths it uses, `max(BkPksig, 0.01)` and `max(BkPkgam, 0.1)` (`GSASIIpwd.py:1095-1096`) | none: all 11 uses of `BkPksig` were read, and none compares it with the instrument's. A value past a user's limit is reset and frozen, with "Warning: {} variable(s) refined outside limits and were frozen" (`GSASIIstrMain.py:593`) |
| FullProf (manual, the July 2001 text its site serves), checked (manual) | none. `Nba=-1` is "Debye-like + polynomial function" (PDF p. 69), with six terms sin(Qr)/(Qr) and refinable r (eq. 3.4, p. 45) | `LowLIMIT` and `HighLIMIT` on any numbered parameter, "Hard limits for parameters" (p. 126) | not found; the terms added since 2001 could not be read |

GSAS-II's caution is in its help page: "The default values for sig & gam (=0.10) generate very sharp
peak, so for typical background use, values of 100 to 10,000 for sig are more typical". It then
advises: "manually adjust pos and sig to generate the kind of broad peak needed before trying to
refine them" (`help/powderbkg.html`). Its sucrose tutorial starts a Kapton peak at sig = 10 000,
frees the intensity first, and frees sig and pos later. The TOPAS wiki's `Insert_Peak` macro holds
the position within 0.9 to 1.1 of the start and the width to at most 1°.

So practice is a broad starting width chosen by eye, a staged release and a limit the user sets. No
program surveyed has a counterpart of `HUMP_TOO_NARROW`. TOPAS and GSAS-II do report a limit that
was reached. Not read: the TOPAS book, `Topas.inc`, FullProf's source.

## When a peak counts as explained by a reflection

Surveyed 2026-11-01 for WP-1977, on when Layer 0 should call a residual peak unindexed.

- GSAS-II 5.8.4, checked (source). `IndexPeaks` (`GSASIIindex.py:311-352`) gives a picked peak the
  nearest calculated d-spacing, one peak to one line, with no tolerance at all. Unindexed
  lines are counted afterwards for M20 (`calc_M20`, :163-190). The automatic peak search
  drops a pick within 2 × FWHM of another (`GSASIIpwdGUI.py:825`), which spaces peaks and
  matches nothing. No check of a difference-curve peak after a Rietveld fit was found.
- FullProf 8.20, checked (manual). The manual has no report of unaccounted or impurity peaks. WinPLOTR
  finds peaks from zero crossings of the derivative, above a fraction of the largest
  derivative amplitude (`WINPLOTR.pdf` § 5.4.1). It sets no angular window.
- TOPAS, inferred from a summarised fetch of the Durham manual (§ 12.3), not read directly.
  `index_max_th2_error` (default 0.05° 2θ) marks un-indexed lines in indexing. No
  residual-peak check after a fit was found.
- Indexing programs, checked (manual) in the docs FullProf bundles. DICVOL marks a line outside a
  fixed absolute error (default 0.03° 2θ) as impurity or spurious (`dicvol06.inf:139-157`).
  ITO's `TOLG` is 0.06° 2θ (`ito15.inf:337-342`). TREOR's window is fixed in sin²θ
  (`treor90.inf:786-805`), so it widens with angle and not with the peak width.
- McCusker et al. (1999) and Toby (2006), inferred (recall, no local copy). Both tell the
  reader to read the difference curve by eye. A derivative-shaped residual at a line is a
  position, width or asymmetry misfit, and a peak where no line is calculated is a foreign
  phase. Neither gives a numeric rule.

So the programs match an *observed* peak list to calculated lines, inside indexing, with a
fixed angular or sin²θ window. None scales the window with the peak width, and none flags a
difference-curve peak after a Rietveld fit. The programs leave the difference curve to the
person reading it.

Single-crystal refinement does list its residual peaks, and that list is the precedent for
rietx's. SHELXL, checked 2026-12-24 in its HTML manual
(<https://shelx.uni-goettingen.de/shelxl_html.php>), searches the difference map after every
refinement. `PLAN` prints the highest peaks, 20 by default, with the nearest unique atoms and
their distances. With a negative `FMAP` code the list holds both signs, sorted on the absolute
height, and the final summary gives the highest maximum and the deepest minimum. It names no
peak an atom or an artefact.

So `FitReport.residual_peaks` lists every residual peak of either sign that stands 5σ from
zero and beyond the residual on both its sides, largest first, with the nearest reflection
and the distance to it in that reflection's drawn FWHM. It does not cap the list and sorts no
row into matched and unmatched (WP-2004). For a peak above the curve it also records what the
person reading it looks at: whether a valley separates the peak
from the calculated peak beside it, how far out it sits in that peak's FWHM, and whether the
other strong lines carry the same lobe. It names no cause for an unresolved shoulder
(WP-1977, ruled 2026-11-01), and suggests no added phase for any peak (WP-2004, ruled 2026-12-24).

## Sequential refinement

Surveyed 2026-10-24 for WP-2003, one agent across the seven programs. A chain here is N
separate refinements over an ordered series, one pattern at a time; a joint fit over the
series (`multi.py`, parametric refinement) is not this. Only GitHub and PyPI answered from the
session; the ILL, PSI, profex-xrd.org, topas-academic.com, Durham and readthedocs hosts were
refused. So GSAS-II (tag `v5.8.4`), MAUD (tag `v3.07`) and EasyDiffraction (the 0.21.1 wheel)
are read in their source, while FullProf, TOPAS and Profex rest on search-engine excerpts of
their manuals and news pages and are marked inferred. RIETAN-FP's and BGMN's manuals were not
reached.

Where each pattern starts:

| Program | Series mode | Next pattern starts from | What is carried | Le Bail or Pawley intensities |
|---|---|---|---|---|
| rietx | `refine_sequential` | the last accepted pattern's refined values (`carry=("*",)`); the first pattern runs the plan cold, later ones the plan collapsed into one stage freeing the same set (`refit="single"`) | every table entry, a coordinate as its site's displacement, rigid-body orientations and torsions, named variables; ties and holds are re-declared per pattern by `declare` or `constrain`, never carried | carried (`carry_hkl_intensities=True`), matched by hkl (checked (source)) |
| GSAS-II | Controls, "Select datasets" (`Seq Data`) | the values stored for each histogram: `Copy2Next` ("Copy results to next histogram?") is off by default. A phase parameter starts from that histogram's result in an earlier sequential run, if there is one | with `Copy2Next` on, every varied parameter, renamed to the next histogram | with `Copy2Next` on, a Le Bail phase's F² are copied when the two reflection lists have the same length; otherwise an error is printed and nothing is copied (checked (source)) |
| EasyDiffraction | `fit_sequential` over a directory | the free parameters of the last successful fit, and the template's values until one succeeds | free parameters only; fixed ones keep the template's values | none: the worker collects parameter values only (checked (source)) |
| MAUD | no series mode; "Launch batch file" runs a CIF-style instruction loop, one analysis per row | the analysis file the row names, read afresh (checked (source)). The batch dialog's default ("Uses the list (or just one)") names the listed file on every row and saves each result over it, so with one file listed each row reads what the previous row saved (inferred from the code, not run; how the data files then accumulate is not established). "Use from previous analysis for next" names the previous row's saved file outright | whatever the saved analysis file holds | whatever the saved file holds (inferred) |
| FullProf | cyclic mode from the command line, `fp2k cyc <pcr> <datcode> <first> <last> …` (FullProf News 2004, 2005) | the previous pattern's output, which the workshop slides describe as the next one's input, with the same refinement conditions for every pattern (inferred) | the `.pcr`'s parameters (inferred) | not established |
| TOPAS | none built in: `num_runs` reruns one INP and values pass between runs through `out` and `#include` (Technical Reference v8); a series is the user's batch file or, from v6, a `#list` macro (inferred) | what the user's script writes | the user's choice | the user's choice |
| BGMN with Profex | Profex runs loaded projects one after another (Run, "Run batch refinement"); a batch that feeds one project's results to the next is described as a separate "sequential batch" workflow (inferred) | each project's own control file in a plain batch (inferred) | not established | not established |
| RIETAN-FP | none found | not established; a third-party wrapper, RIETPY 0.2.0, chains runs and passes refined parameters on (its PyPI description, checked (manual)) | not established | not established |

When a fit goes wrong:

| Program | Restart on a bad fit | A pattern that fails | Does the failure seed the next? |
|---|---|---|---|
| rietx | a rung at a time, collapsed warm refit, then the full plan from the warm state, then the full plan cold, when the fit diverges, raises or carries an `error`-level code (an Rwp fence only where the caller passes `reseed_factor`, none by default since WP-2003); the best attempt is kept, an unrejected one before Rwp and a truncated rung below any completed one (`reseed=True`, checked (source)) | still rejected after every rung: quarantined, `SEQUENTIAL_UNRECOVERED`. Every rung raised: `on_error="carry"` records it (`SERIES_PATTERN_FAILED`) and the chain goes on; `"skip"` starts the successor cold, `"raise"` stops. A high Rwp is kept and recorded, `SeriesEntry.rwp_over_median` | no: the successor starts from the last accepted pattern, and a quarantined pattern joins no median (checked (source)) |
| GSAS-II | none | a singular normal matrix ends the chain at that histogram ("Sequential refinement failed at histogram") and the histograms before it are written to the results table; an exception ends the run before that table is written (checked (source)) | not applicable: the chain has stopped |
| EasyDiffraction | none | an exception is caught and written as a failed row of `results.csv`, and the chain goes on (checked (source)) | no: only a fit whose `fit_result.success` is true moves the start values (checked (source)) |
| MAUD | none | an exception that reaches the batch loop ends the batch; a fit that finishes, however poor, is saved and the next row runs (checked (source)) | the next row reads whatever file it names (inferred) |
| FullProf | not established | not established | not established |
| TOPAS | none built in; a rule would be the user's macro (inferred) | the user's script | the user's script |
| BGMN with Profex | none described | aborting a running project moves the batch on to the next one (manual 3.13, inferred) | not established |
| RIETAN-FP | not established | not established | not established |

Order and flags:

| Program | Reverse order | Forward-backward comparison | Test on steps between neighbours |
|---|---|---|---|
| rietx | `direction="backward"`; `"forward"` by default | `direction="both"`, off by default, runs the chain each way and lists every path's gap per pattern in combined esds, largest first, with no threshold (`SeriesResult.direction_gaps`; until WP-2003 `SEQUENTIAL_PATH_DEPENDENT` at 3 combined esds) | none since WP-2003: `SeriesResult.steps` lists every step in esds of the later fit, largest first, with no threshold and no diagnostic (until then `SEQUENTIAL_DISCONTINUITY`, at 5× the median absolute step and 3 combined esds from 5 points); `verify_steps=k` refits the k largest pairs cold, 0 by default (checked (source)) |
| GSAS-II | "Reverse order?" (`Reverse Seq`), off by default | none | none. The results table colours a last-cycle Δχ² above 1 % yellow and above 10 % red, only with `ShowCell` on (off by default); a user-run cluster analysis offers outlier detection on the data (checked (source)) |
| EasyDiffraction | `reverse`, off by default ("useful when starting values are better matched to the last file") | none | none (checked (source)) |
| MAUD | the row order of the instruction file | none | none (checked (source)) |
| FullProf | not established | not established | none described; the slides state the assumption that the refined parameters evolve continuously (inferred) |
| TOPAS | the user's script | none built in | none built in (inferred) |
| BGMN with Profex | not established | none described | none described (inferred) |
| RIETAN-FP | not established | not established | not established |

Anything else a series mode decides by itself:

- rietx: stage seeds are zeroed on a warm start, so a neighbour's answer sitting on a floor is
  not lifted; the collapsed first rung gets no evaluation budget unless the caller passes
  `first_rung_factor` (none by default since WP-2003's C3, 2026-11-02); a magnetic
  moment the pattern does not support is floored before it seeds the next
  (`SEQUENTIAL_MOMENT_HOLD`); a phase the pattern cannot see hands on the cell, widths and atoms
  it had when last seen, or the declared ones, with its fitted scale; the wavelength-calibration diagnostic measures from the series
  root's declared λ, not the carried one; a cancelled
  series returns what completed (`SEQUENTIAL_CANCELLED`); every per-pattern code is
  counted over the series (`SeriesResult.code_counts`, no threshold since WP-2003) (checked (source)).
- GSAS-II refuses to start a sequential refinement that refines a phase's lattice parameters
  or texture coefficients, and says to use the per-histogram Dij and C(L,N) instead. With
  `Copy2Next` on it prints the variables added or removed when a histogram's vary list
  differs. A variable outside `parmMinDict`/`parmMaxDict` is reset to its limit and frozen for
  that histogram, and both dicts are empty by default. "Clear previous seq. results" is a
  button, never automatic. Each histogram is fitted by `RefineCore`, the single fit's solver
  (checked (source)).
- EasyDiffraction resumes a re-run from `results.csv`, skipping fitted files and starting from
  the last successful row; with `max_workers` above 1 every file of a chunk starts from the
  same values (checked (source)).
- MAUD's wizard indices above 1000 rerun the refinement wizard while GoF falls, zeroing the
  minor phase on each pass. That removes phases; it is not a restart (checked (source)).
- FullProf appends to its summary file in cyclic mode, and `Rpa = -2` writes the refined
  parameters to a `.SEQ` file (inferred).

None of the seven restarts a pattern by itself, compares a chain with its reverse, or tests
the step between neighbours. How each treats a phase that is absent for part of a series was
looked for on 2026-12-26 (WP-2003), in GSAS-II's source and by a short web search for TOPAS and
FullProf, and no special treatment was found. GSAS-II's `Copy2Next` copies every varied
parameter whatever the phase's fraction (`GSASIIstrMain.py:980-1162`, checked (source)). With it off, each
histogram starts from its own stored cell, so a cell walked in one pattern reaches no other. In TOPAS
the remedy is the user's: the Durham tutorial on a ZrMo2O8 series limits the cells "to sensible
ranges" (inferred). FullProf's cyclic mode hands on its whole output (inferred). The rietx behaviours with a program default behind them are:

- the warm start from the previous pattern: EasyDiffraction (checked (source)) and FullProf's cyclic
  mode (inferred). GSAS-II dissents (each histogram starts from its own values unless
  `Copy2Next` is ticked), and MAUD's and Profex's batches start from the file each row names;
- carrying on past a failed pattern from the last good one, and not seeding from the failure
  (`on_error="carry"`, the quarantine's carry half): EasyDiffraction (checked (source)). GSAS-II and
  MAUD dissent: a failure ends the chain;
- forward order, with reverse available and off: GSAS-II and EasyDiffraction (checked (source));
- one refinement freeing the same set on every warm pattern (`refit="single"`): GSAS-II and
  EasyDiffraction fit every pattern with one vary list (checked (source)), and FullProf's slides ask for
  the same conditions on every pattern (inferred). rietx alone stages the first pattern;
- carrying extracted intensities with a warm start: GSAS-II does it, but only under its opt-in
  `Copy2Next` (checked (source)); no program carries them by default.

rietx carries every entry where GSAS-II and EasyDiffraction carry the varied ones. A fixed
entry holds the same value either way, so the two differ only where a fixed value changes
during the chain. The behaviours with no program default behind them are rietx's own: the
restart ladder (its Rwp fence and first-rung budget the caller's opt-ins since WP-2003, the
median, `_prefer`); the quarantine's exclusion from the median; `direction="both"` and
its gap list; the step list and its cold verification; and the moment
floor and onset (`SEQUENTIAL_MOMENT_HOLD`, `SEQUENTIAL_MOMENT_ONSET`) and the per-pattern code
counts.

Parameters the setup fixes. Surveyed 2026-11-02 for WP-2081, one session. GSAS-II 5.8.4 is
read in its source (`GSASIIstrMain.SeqRefine`, `GSASIIstrIO.ReadConstraints`,
`GSASIIpwdGUI.OnInstFlagCopy`). FullProf rests on its manual (`FullProf_Manual.pdf` shipped
with 8.20, the cyclic-mode and codeword passages) and TOPAS on the Technical Reference
(version 9, topas-academic.com, sections 2.1, 2.7 and 2.26). Neither closed program was run.
MAUD, BGMN with Profex and RIETAN-FP were not surveyed for this topic.

| Program | How a parameter stays fixed down a series | What can free it anyway | One refined value shared by every pattern | "Refine on the first pattern, then freeze" |
|---|---|---|---|---|
| rietx | `declare=rx.Declaration(held=[globs])`, a hold on every pattern's fit, every rung and every `verify_steps` refit included; a hold from some patterns on is `ref.hold(glob)` inside the `constrain` hook (checked (source), WP-2300) | `vary=False` on the models: any plan stage whose `turn_on` matches frees it (WP-1208), and `load_instrument_profile`'s frozen instrument comes back `vary=False` only (checked (source)). A hold blocks the plan and raises `HOLD_BLOCKED_PLAN` (checked (source)) | not in a chain: `Declaration.shared` and `.parametric` raise in the series call, naming the joint fit (`joint.py`), which shares a path across patterns; `instrument.*` is per pattern by default and a `shared=` glob overrides it (checked (source)) | the held value is the one the models passed in carry, and the cold rung keeps it (measured, WP-2081 and WP-2300). Holding pattern 0's fitted value spells it with `on_result` and `prepare` |
| GSAS-II | each histogram's own refine flags build its vary list, histogram by histogram (`SeqRefine` calls `GetHistogramData` per histogram); "Copy flags" copies one histogram's instrument flags to the others (checked (source)) | nothing: there is no plan. With `Copy2Next` on, only parameters in the vary list pass to the next histogram, so a fixed one keeps the value stored in its own histogram (checked (source)). Hold constraints exist; a sequential run applies only constraints whose histogram is the wildcard by default (`_seqmode` `wildcards-only`, checked (source)) | not in a sequential run, which fits one histogram at a time and refuses lattice parameters (use Dij). A plain refinement over several histograms shares phase parameters (recall). Equations can be fitted to the sequential results table afterwards (`SeqParFitEqList`, checked (source)) | by hand: refine, copy the values to the other histograms, turn the flags off (inferred from the menu commands) |
| FullProf | cyclic mode (`CYC`) runs one PCR and rewrites it after each file, so every file uses the same codewords; a zero codeword fixes a parameter at the value the PCR holds (checked (manual)). An instrumental resolution file (`Res` ≠ 0) supplies the resolution function (checked (manual)) | nothing beyond the codewords (inferred) | the multi-pattern PCR (`NPATT`) refines several patterns at once (checked (manual)); which parameters it shares was not read | by hand: set the codeword to 0 in the PCR after a first run (inferred) |
| TOPAS | a parameter is refined when named and fixed when its name carries `!` (§ 2.1, checked (manual)). A series is the user's batch file or `num_runs`, passing values through `out` and `#include` (§ 2.26, checked (manual)) | nothing: the flag is on the parameter (checked (manual)) | a parameter named at the top level of one INP is one parameter in every `xdd` (§ 2.7, checked (manual)). Parametric refinement builds on this (Stinton & Evans 2007, recall) | by hand: write the refined value into an include file and mark it `!` (inferred) |
| EasyDiffraction | a fixed parameter keeps the template's value on every file (row above, checked (source)) | not established | not established | not established |

Every program surveyed keeps the fixed flag on the parameter itself, and its series honours
it on every pattern. None of them has a plan that frees a parameter the user fixed. rietx
departs in two ways. A plan replaces the vary flags, so a hold in a hook is the only flag a
series honours. And the cold rung restarts a pattern from the initial models, which no
other program does (the restart table above), so what a held value is on that rung is a
question only rietx has.

How a person works a series. Surveyed 2026-11-04 for WP-2081, one session, against Yue's
account of the traditional workflow recorded there. GSAS-II 5.8.4 is read in its source:
`GSASIIplot.py` (the multi-pattern key commands, `:2067`, `:2213`), `GSASIIpwdplot.py` (`:140`),
`GSASIIstrMain.py:996-1000`, `GSASIIstrIO.py:3019-3027` and `GSASIIpwdGUI.py:2506-2520`
(`OnLimitCopy`). FullProf rests on its manual (`FullProf_Manual.pdf` shipped with 8.20: `Jbt`,
`Nex` and the multi-pattern lines). TOPAS is recall only. MAUD, BGMN with Profex, RIETAN-FP
and EasyDiffraction were not surveyed for this topic, and the literature was not searched.

| Program | A view of the raw series before any fit | A second pass over the series | Rietveld beside Pawley or Le Bail in one fit | Excluded regions across a series |
|---|---|---|---|---|
| rietx | none: `plot_pattern` draws one pattern and the GUI's Series panel draws a frame only after the run (checked (source)) | no verb. A `prepare` hook can start each frame from its own earlier answer, and the record still names the neighbour (measured, WP-2081) | no: `mode` is one value for a fit, and `Phase` has no mode field (checked (source)) | a list on each `PatternData`, and the GUI copies the project's regions to every frame. Nothing reports a reflection crossing a region's edge (checked (source)) |
| GSAS-II | waterfall and contour plots over several histograms (checked (source)) | with `Copy2Next` off, its default, each histogram starts its phase parameters from its own result in an earlier sequential run (`elif histogram in SeqResult`, checked (source)) | per phase: `doPawley` on the phase, and a `LeBail` flag per phase and histogram (checked (source)) | per histogram under Limits, and "Copy limits" copies them to other histograms (checked (source)). Any warning for a reflection crossing an edge was not checked |
| FullProf | not checked (WinPLOTR was not read) | the user reruns the cyclic mode on the rewritten PCR (inferred) | per phase: `Jbt` 0 is Rietveld and 2 is profile matching, in one PCR (checked (manual)) | `Nex` regions per pattern in a multi-pattern PCR (checked (manual)); cyclic mode reuses one PCR, so one list for every file (inferred) |
| TOPAS | not checked | the user's script (inferred) | a `str` phase beside an `hkl_Is` phase in one `xdd` (recall) | `exclude` per `xdd` (recall) |

Two of these change the comparison with rietx. A second pass is free in GSAS-II because each
histogram keeps its own values between runs. rietx's chain starts every later frame from a
neighbour, so its stages stay inside one frame. And GSAS-II and FullProf (TOPAS by recall)
let a phase be fitted without a structure beside one fitted with a structure, where rietx
sets that for the whole fit.

### The series coordinate: what a series runs along

Surveyed 2026-12-04 for WP-2243 (Q11), one session. GSAS-II 5.8.4 is read in its source:
`GSASIIobj.py:24-26` and `:1184`, `GSASIImiscGUI.py:812-833`, `GSASIIpwdGUI.py:3597-3668`
(`OnAllSampleLoad`, the metadata file) and `GSASIIseqGUI.py:60-100` and `:655-671`.
TOPAS is recall only (the Technical Reference's viewer page did not answer a fetch). The
other five programs were not surveyed for this topic.

| Program | What a pattern's coordinate can be | Where its value comes from | When the results table shows it | What a series plot runs along |
|---|---|---|---|---|
| rietx | any quantity: `refine_sequential(x=, x_label=)`, a number and a free name; the GUI's Axis box takes "Name (unit)" | the caller; in the GUI a typed or pasted value, or a file header where a reader records one (`metadata["temperature_k"]` only, the header table `gui.session.HEADER_COORDINATES`), filled only where the headers differ (WP-2243 Q11) | the coordinate column whenever every pattern has one | the coordinate or the pattern number, Against on Trends (checked (source)) |
| GSAS-II | fixed sample parameters Temperature, Pressure, Time, Omega, Chi, Phi, Azimuth, plus three free parameters whose labels the user sets (defaults "Sample humidity (%)", "Sample voltage (V)", "Applied load (MN)") | readers set Temperature from headers; image integration scans comment lines for `key=value` and `label_prm`; a metadata file maps file names, or the histogram number, to chosen columns; values can be typed and copied between histograms (checked (source)) | a sample parameter's column only where some value differs from the first, exact comparison (`GetSampleParms`, checked (source)) | the user picks any table column as x; Cancel plots against the sequence number (`SelectXaxis`, checked (source)) |
| TOPAS | a variable the user names, local to each `xdd` (recall) | the input file, or a `#list` table macro feeding each row's values (recall) | no results table; values are written with `out` to the user's own files (recall) | the user's own plotting (recall) |

GSAS-II's three free parameters are the precedent for a coordinate that is not temperature,
with a voltage among its defaults, and its x-axis chooser makes the sequence number the
fallback. rietx departs in one way: the name is free text rather than one of a fixed set, since
a series has one coordinate and the person names it.

## What a joint fit shares across patterns

Surveyed 2026-12-19 for WP-2003 (the tier of `SharingMap.is_shared`), one session, by a
subagent whose pointers were spot-checked. GSAS-II 5.8.4 is read in its source
(`GSASIIstrIO.py`, `GSASIImath.py` `SetDefaultDData`, `GSASIIddataGUI.py`,
`GSASIIconstrGUI.py`, `GSASIIstrMath.py`). FullProf rests on its 8.20 manual (the
multi-pattern PCR: `NPATT`, lines 4n, 14-17, 19, 25-38). TOPAS rests on the Technical
Reference, version 9 (the same-name rule, `local` and `$`, `for xdds`, the `CS_L` macro).
MAUD 3.07 is read in its source (the field lists of `Phase`, `Sample`, `DataFileSet` and
`Instrument`; `SizeStrainPopa`). EasyDiffraction 0.21.1 is read in its source (the experiment
and structure categories, the joint fit). RIETAN-FP 3.12's manual and BGMN's 2005 manual were
searched for a joint mode. No program was run.

| Program | One value for every pattern by default | One value per pattern by default | How a user shares or splits | A size across wavelengths |
|---|---|---|---|---|
| rietx | everything outside the three per-pattern families: cell, coordinates, occupancies, ADPs, size and strain, extinction (`params.multi.SharingMap.is_shared`, checked (source)) | every `instrument.*` path, every `.scale` and, since 2026-12-22, preferred orientation in both forms, March-Dollase and spherical harmonics (checked (source)) | `Declaration.per_pattern` and `.shared` globs, checked in that order before the default (checked (source)) | one size; the width coefficient scales by λ_h/λ_0 (`SIZE_LAMBDA_POWER`, checked (source)) |
| GSAS-II | cell, coordinates, occupancies, Uiso and Uij, keyed by phase alone (`GSASIIstrIO.py:1005-1019`, checked (source)) | instrument, wavelength, background, sample displacement and absorption, keyed by histogram; phase fraction, size, microstrain, preferred orientation, extinction, hydrostatic strain Dij, keyed by phase and histogram (HAP), each pair independent, new-link defaults at `GSASIImath.py:6294-6299` (checked (source)) | a constraint ties two values; the Copy menus copy values or flags between histograms and tie nothing (`GSASIIddataGUI.py:1253-1300`, checked (source)) | size in µm, the width built with each histogram's own wavelength (`GSASIIstrMath.py:3238`, checked (source)) |
| FullProf | the atom block, once per phase (checked (manual)) | for each pattern a phase contributes to: profile, cell (Line 29), preferred orientation and asymmetry, size, strain and scale; zero, wavelength and background per pattern (checked (manual)) | two parameters given the same codeword number refine as one (checked (manual)) | `GausSiz` and `LorSiz` are width coefficients, not scaled by wavelength (inferred from the manual) |
| TOPAS | nothing: a `str` is written inside each `xdd`, and a parameter is shared only when two places give it the same name (checked (manual)) | every parameter of every `xdd` and `str`, unless named alike (checked (manual)) | the same name shares; `$name` or `local` splits (checked (manual)) | `CS_L` in nm, the width built with the `xdd`'s own `Lam` (checked (manual)) |
| RIETAN-FP | no joint refinement: one intensity file a job, and several blocks in it are summed (inferred from a search of the manual) | | | |
| BGMN | no joint refinement in the 2005 manual: a second measurement is only a reference peak accumulated into the device function (inferred from a search of the manual) | | | |
| MAUD | the phase: cell, atoms, phase scale, size-strain, strain, texture, extinction, seen by every dataset (`Phase.java` field list, checked (source)) | the dataset: its instrument (intensity, 2θ offset, broadening, radiation), background and weight (`DataFileSet.java`, `Instrument.java`, checked (source)) | a parameter tied by `ratio` or `expression`; per-dataset switches turn texture or strain off (checked (source)) | the Popa model's breadth is in d-space, so one size is one size (checked (source)) |
| EasyDiffraction | the structure: cell and atom sites, linked by id from every experiment (checked (source)) | the experiment: instrument, peak profile, background, preferred orientation, linked scale and weight (checked (source)) | constraint equations over aliased parameters, across experiments (inferred) | the constant-wavelength peak model has no size or strain (checked (source)) |

### Practice adds up to

Every program that fits several patterns at once keeps the instrument per pattern, and so
does rietx. Every one shares the atoms. The phase scale is per pattern everywhere except
MAUD, which keeps one phase scale and an intensity per dataset. The programs split on the
cell and on the specimen terms. GSAS-II, MAUD and EasyDiffraction share the cell; FullProf
and TOPAS do not. GSAS-II, FullProf and TOPAS keep size, microstrain and preferred
orientation per pattern by default, and EasyDiffraction preferred orientation. MAUD shares
them. GSAS-II gives a reason
only for its per-histogram Dij: the cell can differ slightly between histograms. Its help
and code give none for size, microstrain and preferred orientation. rietx shares size and
strain, as MAUD does, and keeps preferred orientation per pattern, as the other four do
(ruled by Yue 2026-12-22, WP-2003: the same powder sits differently in different holders).
Both are inside the range of practice. Where it shares a size across wavelengths it shares
the size and never the width coefficient, as GSAS-II, TOPAS and MAUD do once a user ties it.

## A pdCIF weight column with bad entries

Surveyed 2026-10-26 for PR #1173, by the lead. The question: a `_pd_proc_ls_weight` column with
mostly positive entries and a few negative or null (`?`, `.`) ones. Does a reader keep the good
weights or drop the column?

The dictionary (`cif_pd.dic` 2.5.1-dev, 2026-09-08, checked (manual)) gives the item
`_enumeration.range 0.0:`, so a negative weight lies outside its definition. A zero marks "a
data point not used for refinement". It states no meaning for a null.

| Program | What it does with the column |
|---|---|
| rietx | Reads it as 1/σ² when every entry is ≥ 0 and one is positive. Any negative or null entry drops the whole column to the Poisson σ. A zero excludes its own point, whichever item gives σ (2026-12-30; before, only where the column gave it), unless the column holds a negative entry or no positive one. A run of `.` at an end of the scan whose calculated intensity is `.` too becomes an excluded region (2026-12-27). A column that grows with the intensity, as esds do, is still read as 1/σ², with a warning since 2026-12-23 (#1449) (checked (source), `io/formats/pdcif.py`) |
| GSAS-II 5.8.4 | `G2pwd_CIF.py:300-306` turns a null into a weight of 0 and passes a negative through unchecked. The line that would use the result, `w = np.array(vl)`, is commented out (`:334`). The weights come from the intensity's own su, else √y, whatever the weight column holds (checked (source); PyCifRW parses `?` and `.` as `None` and `-0.5` as itself, ran) |
| MAUD 3.07 | `CIFDataFile.java:161, 219` sets each weight from √I and reads no weight or su column (checked (source) at tag v3.07) |
| FullProf 8.20 | No pdCIF data input in the manual (checked (manual)) |
| EasyDiffraction 0.21.1, cryspy 0.13.0 | No reader of `_pd_proc_ls_weight` in either package (checked (source) by search) |
| Fox (ObjCryst++ `1ad697b36`, 2026-12-25) | Reads it point by point as 1/σ². A point whose weight is zero, null or negative takes σ = √y, and stays in the fit (`ObjCryst/ObjCryst/CIF.cpp:561-567`, `:989`; added 2026-12-27, checked (source)) |
| TOPAS, RIETAN-FP, BGMN | Not checked; no pdCIF data reader is known |

Of these, Fox alone uses the column, and one bad entry costs it one point's weight.
The survey of 2026-10-26 had not found Fox, and the ruling of that day rests on "no program".
GSAS-II's unused code shows one intent: a null weight means an excluded point. Its CIF export
writes a weight of 0 for a point outside the fitted range, never a null (`G2export_CIF.py:3139-3142`
on master, 2026-12-27). The nulls in COD deposits are GSAS's.

## A NaN or infinite value in a pattern file

Surveyed 2026-11-01 for WP-2079 (issue #1187), and its GSAS-II row re-read 2026-11-03. The
question: a pattern file whose count, σ or 2θ is NaN or ±inf on some rows, as a reduction writes
where it divided by a zero monitor. Does a reader drop the row, keep it at zero weight, or refuse
the file?

| Program | What it does with the row |
|---|---|
| rietx | Every reader drops a row whose 2θ, count or σ is NaN or ±inf and reports `PATTERN_ROWS_DROPPED` with the 2θ of the dropped rows; a file with no finite row is refused. Bruker RAW refuses the file instead, since a non-finite float32 there means a wrong stride (checked (source), `io/formats/base.py` `finite_rows`) |
| GSAS-II 5.8.4 | `imports/G2pwd_xye.py:170-201` passes the columns through `nan_to_num`: a NaN count or σ becomes y = 0 at weight 0, so the point stays in the pattern and leaves the fit, silently. A +inf count with a finite σ becomes y ≈ 1.8e308 at weight 1/σ², and a NaN 2θ passes through (checked (source) by reading, not run). One importer only |
| FullProf, TOPAS, RIETAN-FP, BGMN, MAUD, EasyDiffraction | Not checked |

Dropping and zero weight give the same χ². The two differ in what the pattern holds afterwards:
GSAS-II keeps the point to plot, and rietx's pdCIF reader likewise keeps a zero-weight point as an
excluded region.

## A zero or negative esd

Surveyed 2026-10-19 for WP-2002's batch item B5 (`docs/wp/2002-batch/rulings.md` § B5), and
carried here for WP-1952, which built the ruling. The question: a file's esd column gives a point
σ = 0 or σ < 0. An esd of zero claims an exact intensity, and a negative one has no meaning, so
what weight does the point get?

| Program | What it does with the point |
|---|---|
| rietx | Since WP-1952 the point leaves the fit and `PATTERN_SIGMA_NONPOSITIVE` names it; `nonpositive_sigma="poisson"` weights it √max(y, 1) instead, and a column with no positive esd is not read. Before, a floor at 10⁻³ of the column's median esd weighed it about 10⁶ times its neighbours, in silence (#897) |
| GSAS-II 5.8.4 | Depends on the importer, and none reports anything. The `fxye` reader zero-weights a point with y ≤ 0 or σ ≤ 0 (`imports/G2pwd_fxye.py:86-91`). The `xye` reader zero-weights y ≤ 0, replaces σ = 0 by Poisson 1/y, and skips a line whose σ is negative after storing its 2θ, so every later point pairs with the wrong angle (`imports/G2pwd_xye.py:170-186`). The CIF reader raises every esd below 1 to 1 (`G2pwd_CIF.py:280-292`, agent-read). Checked by reading |
| FullProf 8.20 | Silent. σ = 0 acted as σ = 1, a hundred times the weight of its σ = 10 neighbours; a negative σ acted as its absolute value (run on its PbSO₄ example, agent-run) |
| TOPAS | Weights 1/σ² where the file has σ, else 1/Max(Yobs, 1) (Technical Reference § 6.2, § 21.10); silent on σ ≤ 0 |
| RIETAN-FP, BGMN, MAUD, EasyDiffraction | Not checked |

The maintainer's ruling (2026-10-19): fix what is obviously wrong, warn at ingestion, give an
option to correct, and spend little effort. So no per-format classifier of what a zero means.
Zero weight is GSAS-II's `fxye` rule; rietx keeps the point in the pattern, as GSAS-II does, so a
picture still draws it.

## A gap between detector modules

Surveyed 2026-12-24 for WP-2337 and `dead_channels`' length limit. The question: what does a 1D
pattern hold where no detector pixel looked, and what does a refinement program do with a point
at zero?

| Source | What it writes in the gap |
|---|---|
| pyFAI | `empty`, 0.0 by default, in the intensity and in σ. It gives σ only when an error model is asked for (checked (source), `integrator/common.py:152, 1293-1306`) |
| Dioptas | trims exact zeros at the two ends and keeps those inside (checked (source), 0.6.1 `trim_zeros` and the current `backend/src/integration.rs`, `trim_zero_edges`) |
| GSAS-II image integration | interpolates across the empty bins, and leaves NaN outside the covered range at that step (checked (source), `GSASIIimage.py:1822-1833`, `ImageIntegrate`) |
| Diamond I11, Mythen3 | leaves the rows out (checked (source), `gda-diamond` `reduction_i11.py`, `write_xye`) |
| Australian Synchrotron, Mythen | leaves the rows out, and two detector positions are merged to fill them (checked (manual), [PDViPeR](https://github.com/AustralianSynchrotron/pdviper)) |
| Mantid | masking sets a detector's spectra to 0 (checked (manual), `MaskDetectors`) |
| DAWN | 0 by default. The operation's option "Zeros Instead of NaNs" starts ticked (`sanitise = true`), and an empty bin's 0/0 goes through `makeFinite`. The error array takes the same call, so it should read 0 there too (inferred, not run) (checked (source), `DawnScience/scisoft-core` master, 2026-08-06: `PixelIntegrationModel.java:31-32`, `PixelIntegrationCache.java:445-452`, `AbstractPixelIntegration.java:208-209`) |
| Pilatus and Eiger image files | Pilatus -1 in a gap and -2 at a dead pixel; Eiger the largest value of its type (recall) |
| FIT2D, laboratory strip detectors, D20 and other neutron detectors | not found |

| Program | What it does with a point at zero or below |
|---|---|
| GSAS-II | the `xye` and `fxye` importers give it zero weight, with a σ column or without, and say nothing (checked (source), `G2pwd_xye.py:173`, `G2pwd_fxye.py:86, 106`) |
| TOPAS | weight 1/Max(Yobs, 1), so 1 at zero. A user with a PILATUS3 X 2M set the gaps to -2 and typed the excluded regions by hand ([forum thread 803](https://topas.awh.durham.ac.uk/flarum/public/d/803-possibility-to-have-nan-as-intensity-in-loaded-xdd-files-v7)) |
| FullProf | an `Ins = 0` count at zero or below has no weight, and a σ of 0 acts as 1 (measured, WP-2309 and § A zero or negative esd) |
| rietx | keeps the point. With a σ column `PATTERN_DEAD_CHANNELS` names the gap. With none, a zero gap is fitted at σ = 1 and nothing is said (WP-2337's open task) |

Who finds the gap, surveyed the same day. The image tools do it, with a mask. pyFAI ships module-gap
masks for the Dectris detectors it knows and masks pixels near -2, but has none for a Mythen (checked
(source), `detectors/_dectris.py:71-105, 395`). Dioptas finds the gaps in the image itself, masks them
and offers an Undo; a beam stop is masked by hand (checked (manual), Mask page; checked (source),
`backend/src/detector_mask.rs`). In the refinement programs the user types or draws the excluded
regions: GSAS-II, TOPAS (`exclude`) and BGMN (`CUT[i]`) (checked (manual)). MAUD starts at the full
range (checked (source), `DataFileSet.java`). BBO-Rietveld (Ozaki et al. 2020) samples the two range
limits as search variables, which is not detection (checked (source), its Y₂O₃ notebook). One web
search and these manuals gave no refinement program that detects a gap or a beam-stop shadow, or
warns about one. HighScore, FullProf's GUI, RIETAN-FP and Jana were not searched for it.

## Separators, trailing comments and text lines in a column file

Surveyed 2026-11-09 for WP-1952 (issue #897). The question: in a plain two- or three-column
file, which characters separate the columns, what happens to a comment after a row's numbers, a
text line inside the data and a decimal comma?

| Program | What it does |
|---|---|
| rietx | Whitespace, `,` and `;` separate, and a `;` line is a comment. A field opening with `#` or `!` ends the row, without a report. A line between the first and last data row that is not a row of numbers is dropped and reported by line (`PATTERN_ROWS_DROPPED`); a header above the data and a footer below it are skipped silently. Quoted fields and a comma inside a number (a decimal comma or a thousands separator) are refused by name (checked (source), `io/formats/xy.py`) |
| GSAS-II 5.8.4 | `imports/G2pwd_xye.py:166` and `G2pwd_csv.py:28,73` replace `,` and `;` with spaces, so both importers read either separator. After the header, a line with fewer than two fields is printed to the console and skipped; a field that is not a number refuses the whole file, naming the line (`:187`). Its file check (`:107-117`) refuses any line of other than two or three fields, naming the line, so a fourth column refuses the file, `10.0 100 # c` included; its reader function would ignore columns past the third, but the check stops the file first (corrected by WP-2309's generality review, 2026-12-05). A quoted field refuses. A decimal comma or a thousands separator splits the number in two, as rietx did before (checked (source) by reading, not run) |
| FullProf, TOPAS, RIETAN-FP, BGMN, MAUD | Not checked |

## A GSAS-I time-of-flight instrument file's profile set

Surveyed 2026-11-17 for WP-2146 (issue #1447). The question: an ISIS file writes a bank's `PRCF`
set without its set number (`INS  1PRCF  `), and declares fewer coefficients than the GSAS manual
lists for the function (14 for function 3, where the manual lists 21). Which set is it, and is the
short block read?

| Program | What it does |
|---|---|
| rietx | A bank's one unnumbered set is read as set 1 and `GSAS_IPARM_SET_NUMBER_ASSUMED` says so; beside a numbered set it is declined. A default set of function 2, 4 or 5 is declined in either spelling, so the bank keeps its calibration with an all-zero profile (Yue, 2026-12-04). A declared NCOF other than 12 / 15 / 21 is refused by name (checked (source), `io/instrument_tof.py`) |
| GSAS-II 5.8.4 | Reads the unnumbered key as the bank's profile when present and the numbered `PRCF1 ` key otherwise (`GSASIIfiles.py:308-342`). NCOF is never read: the first seven slots are split by whitespace and mapped by function type, so a short block reads like a full one. For an unnumbered function-2 set it prints that the coefficients are not valid GSAS-II ones and maps them anyway; a numbered one has no branch, so the bank comes back without profile terms. It refuses neither (checked (source) by reading, not run) |
| GSAS-I | The Technical Manual (LAUR 86-748, 2004 edition) reads `(COF(I),I=1,NCOF)`, and the first set is the default (p. 223). It describes no short block: function 3 "has 21 coefficients" (p. 148), and only functions 4 and 5 give a count that follows the Laue symmetry (14-27 and 14-21, p. 152). What GSAS-I does with a 14-coefficient function-3 block is not documented (checked (manual) 2026-11-24, WP-2146) |
| FullProf, TOPAS, RIETAN-FP, BGMN, MAUD | Not checked |

### A phase in some patterns only

Recorded 2026-12-25 for WP-2058, from the rows above, the FullProf manual (July 2001) and what
WP-2058 read of GSAS-II on 2026-10-26. No new source was opened.

| Program | How a phase is left out of one pattern of a joint fit |
|---|---|
| FullProf | `JCONTR(n) = 0` on the phase's LINE 19-2: the phase contributes nothing to pattern n, and has no profile block for it (checked (manual, p. 89)) |
| GSAS-II | each phase lists the histograms it is linked to (`GSASIIstrMath.py`, checked (source)) |
| TOPAS | the `str` is written only inside the `xdd` blocks it belongs to (recalled) |
| rietx | every pattern has every phase. The reader of a `.pcr` gives a phase that is absent from a pattern a scale of 0 there, held (`io.projects.fullprof.to_joint_refinement`, checked (source)) |

The calculated pattern is the same either way.

## Several time-of-flight banks in one fit

Surveyed 2026-11-06 for T-5 (issue #193), from manuals, help pages and papers only; no program source was opened.
The question: how do the established programs weight the banks of one time-of-flight instrument against each
other, what do they share between banks and what do they keep per bank, and which calibration constants do they free
beside a shared cell? Every row is "checked (manual)" unless marked.

| Program | Point weight | Weight between histograms | Default |
|---|---|---|---|
| GSAS | from the variances of the observed counts and of the fitted incident spectrum | an adjustable factor $f_h$ per powder histogram, "to balance the contributions from each histogram ... so that no contribution can overwhelm the others" (Larson and Von Dreele 2004, p. 166; menu item "Modify powder histogram weighting factors", p. 35) | not printed for a powder histogram; restraint factors "are normally set to unity" (p. 169) |
| GSAS-II | $1/\sigma^2$ | "Weight factor", "a multiplier on the data point weights; normally 1.0 but could be adjusted ... to provide better balance in a combined data refinement" (GSAS-II help, the powder histogram item) | 1.0 |
| FullProf | $w_i = 1/\sigma_i^2$ (`Iwg` = 0), or maximum likelihood, or unit weights | $\chi^2_T = \sum_P \omega_P \chi^2_P$, with $\omega_P$ from the optional keyword `W_PAT`, "internally normalised" to $\sum \omega_P = 1$ (Rodriguez-Carvajal 2001, eq. 3.4 and `W_PAT`) | `W_PAT` is optional and its omitted value is not stated; equal $\omega_P$ is the plain sum of the $\chi^2_P$ |
| TOPAS | the `weighting` expression of each `xdd` | none separate: the minimised function sums $w_m(Y_o - Y_c)^2$ over every point of every `xdd` (Coelho 2015, Technical Reference, eq. 4-3 on p. 26; `weighting` on p. 144); `xdd_sum` is offered to "give the patterns approximately similar weights" (§ 6.1.3, p. 49) | `weighting = 1 / Max(Yobs, 1)`, counting statistics only for raw counts |
| JANA | not found | not found | not found |

Only GSAS-II states a default for its per-histogram multiplier (1.0); GSAS prints none for a powder histogram,
FullProf does not state its omitted `W_PAT`, and TOPAS has no separate multiplier. The GSAS-II help gives the
multiplier for "better balance in a combined data refinement", and TOPAS offers `xdd_sum` for patterns of very
different intensity. None of the sources read advises reweighting the banks of one time-of-flight instrument. Toby (2006, p. 67) gives the
reason for $w = 1/\sigma^2$: with purely statistical errors it gives the smallest parameter uncertainties. The
GSAS-II help adds that using 1 for every dataset "provides optimal statistical weighting, unless there is systematic
error present" (its reflection-histogram item). Henry et al. (2022, p. 1341) compared three inter-pattern schemes on
one neutron and two X-ray patterns, found the results "very similar and/or ... within the uncertainty of each
other", and note that the literature gives no definitive answer; this is a constant-wavelength neutron and X-ray case,
not several banks of one instrument. Toby (2006, p. 68) calls rescaling the esds by the goodness of fit a "Band-Aid", the same objection that
applies to down-weighting a pattern with a systematic misfit.

A TOPAS file that keeps the default `1 / Max(Yobs, 1)` on vanadium-normalised banks weights each bank by how it was
normalised and not by the counts it holds. That is rietx's reading of the default (inferred from the manual's
wording, not run), and the reason a bank with no esd column is refused in a joint fit (`docs/docs/reference/joint.md`)
instead of being given $\sqrt{y}$.

### What is shared between banks, and what is kept per bank

Attfield (2004, p. 100) states the split of GSAS's multidataset refinement: "Each dataset is
fitted with an individual background and peak shape function, but the sample parameters are common to all the
fits." A time-of-flight bank has a different resolution through the $\cot\theta$ term, so two such data sets "cannot easily be
summed together" (p. 100), which led to multidataset refinement. For a conventional multi-bank instrument, Huq et
al. (2011, p. 128) say that, given "significant resolution differences" between banks, the data sets "cannot be
combined usefully into a single diffraction profile". The split rietx takes (checked against these sources, not
against a program's file): the structure, the extinction and the sample widths shared; scale, background,
calibration (DIFC, DIFA, TZERO, DIFB) and instrument profile per bank. How a program treats absorption is not
settled in the sources read, so rietx computes it from the composition and holds it.

### Which calibration constants are free beside a shared cell

Every source read holds the calibration from a standard by default. The GSAS-II help says the instrument
parameters are "fitted only to calibration materials" and "not refined when fitting samples". Avdeev et al. (2007,
p. 711) give the position coefficients A and C as "usually determined using diffraction data for the standard
material and are kept fixed", and say they may be refined in multi-bank fits to absorb sample displacement. For the
case where the banks disagree, McCusker et al. (1999, p. 45) advise "allowing all diffractometer constants, except
that of the highest-angle detectors, to vary simultaneously with the lattice parameters". That is the time-of-flight
form of the refinable-wavelength rule: with one shared cell, all $N$ DIFC values free is a flat direction and $N-1$ is
measurable (the Theory tab, "The wavelength–cell degeneracy").

### What published multi-bank refinements share

GEM was designed for "the ability to use all of these detector banks simultaneously" (Day et al. 2004, p. 20),
and Paddison (2025, p. 3 of the arXiv v1) quotes a GEM example that uses data from banks 1 to 4. Neither states a
non-unit bank weight. The other multi-bank papers surveyed (WISH, HIPD) were read for the same point and did not
either, but are not cited here.

References: Larson and Von Dreele (2004), *General Structure Analysis System (GSAS)*, Los Alamos report LAUR 86-748;
Rodriguez-Carvajal (2001), *An Introduction to the Program FullProf 2000*; Coelho (2015), *TOPAS-Academic Version 6
Technical Reference*; Toby (2006), [10.1154/1.2179804](https://doi.org/10.1154/1.2179804); McCusker et al. (1999),
[10.1107/S0021889898009856](https://doi.org/10.1107/S0021889898009856); Attfield (2004),
[10.6028/jres.109.007](https://doi.org/10.6028/jres.109.007); Avdeev et al. (2007),
[10.1107/S0021889807030014](https://doi.org/10.1107/S0021889807030014); Henry et al. (2022),
[10.1107/S1600576722008123](https://doi.org/10.1107/S1600576722008123); Day et al. (2004),
[10.1080/00323910490970564](https://doi.org/10.1080/00323910490970564); Huq et al. (2011), *Z. Kristallogr.
Proc.* 1, 127 to 135; Paddison (2025), [10.1107/S1600576725003632](https://doi.org/10.1107/S1600576725003632).

## A GSAS-II time-of-flight `.instprm`'s width terms

Measured 2026-12-08 for WP-2331 (issues #1979, #1067). The question: what d-law
does GSAS-II give `X`, `Y`, `Z`, `beta-q` and `sig-q` on a time-of-flight bank?
Its documentation names the keys and gives no law. GSAS-II 5.8.4 was run, never
read: each key alone at two values on a simulated LaB6 bank, d from 0.91 to 2.94 Å,
against GSAS-II's own reflection list (`docs/wp/2331-measure/`).

| Program | What it does |
|---|---|
| rietx | Reads `Z`, `X`, `Y` as `gam0`, `gam1`, `gam2` and reports it with the shape difference below (`GSAS2_INSTPRM_LORENTZ_READ`; settled 2026-12-08, WP-2331). `beta-q` and `sig-q` are refused naming the measured law and the missing bank-profile term (`io/instrument_tof.py`, checked (source)) |
| GSAS-II 5.8.4 | γ = Z + X·d + Y·d² in µs, exactly rietx's `gam0 + gam1·d + gam2·d²`; β gains beta-q/d²; σ² gains sig-q·d (γ to 8.6e-6 µs, GSAS-II's own residual size term; β and σ² to ≤ 2e-14 relative; checked (run)). Its function-3 profile and rietx's differ by up to 3.3e-3 of peak height where γ carries about 40 % of the width, at 0.27 Γ on the rising edge, with every width equal (checked (run)) |
| FullProf, TOPAS, RIETAN-FP, BGMN, MAUD | Not checked |

## A CIF that leaves out a cell item

Surveyed 2026-12-22 for WP-1933. The question: a CIF states five of the six cell lengths and
angles. Does the reader fill the sixth, and from what?

The dictionary gives no value. The core dictionary 3.3.0 has no default for a cell length or
angle. The DDL1 core 2.4.5 gave the angles 90°, and COMCIFS removed that from both dictionaries
in 2018 (`cif_core` commit 43a467fff8, `DDL1-legacy-dictionaries` a2a4254a12), because "in practice
the absence of a data name does not always mean that the default value is intended"
(COMCIFS/cif_core issue 57).

| Program | What it does with the file |
|---|---|
| rietx | Fills what the space group ties or fixes, also where the file writes `?` or `.`, and reports it (`CIF_CELL_FILLED_FROM_SYMMETRY`), and refuses a free item or an unsettled space group by name (WP-1933, ruled by Yue 2026-12-22). Before, gemmi's default cell of 1, 1, 1, 90, 90, 90 was read in silence |
| GSAS-II 5.8.4 | Does not read it: a block without all six items is not a structure block (`imports/G2phase_CIF.py:98-104`). Checked by reading |
| cctbx, master at 07a668314 | Fills what the space group ties or fixes (`uctbx.infer_unit_cell_from_symmetry`), and refuses a cell with a free length or angle missing (`iotbx/cif/builders.py:227-265`). An angle written `?` reads as 90°. Checked by reading |
| gemmi 0.7.5 | Keeps its default cell and says nothing (`smcif.hpp:36-45`). Run and read |
| TOPAS, FullProf, VESTA | Not checked |

## A CIF site that exists over part of the modulation period

Surveyed 2026-12-27 for WP-1933 (#1450). The question: a site has a crenel or sawtooth width of
0.5 and a listed occupancy of 1. What occupancy does its average structure get?

The modulated-structures dictionary (`cif_ms.dic` 3.2.5) does not say whether
`_atom_site_occupancy` counts the width. Its examples show both: `ATOM_SITE_OCC_CRENEL` lists each
occupancy equal to its width, and δ₁-CoZn₇.₈ lists every site at 1, where Zn/Co is 7.80 with the
widths counted and 2.5 without.

| Program | What it does with the site |
|---|---|
| rietx | Reads the listed occupancy times the width where the listed one is above the width, and says so (`CIF_OCCUPANCY_AVERAGED`). One at or below the width is read as listed |
| GSAS-II, main at dba7ffb13a | Models the modulation, so it needs no average: the crenel is read as one and the occupancy as listed. The sawtooth branch is commented out (`imports/G2phase_CIF.py:486-610`). Checked by reading |
| Jana2020, TOPAS, FullProf, VESTA | Not checked |

## An ion missing from the X-ray table

Surveyed 2026-12-24 for WP-2005, on `SPECIES_FALLBACK_NEUTRAL`. The question: a structure names an ion
the program's X-ray form-factor table does not hold, such as Fe⁵⁺. Does the program refuse, take
the neutral atom or take the nearest ion, and does it say so?

| Program | What it does with the ion | What it says | Mark |
|---|---|---|---|
| rietx | takes the neutral atom | `SPECIES_FALLBACK_NEUTRAL`, with both electron counts and the nearest tabulated ion | |
| GSAS-II (`ecf29b9f`, 2026-12-18) | takes the neutral atom (`GetAtomInfo`, `GSASIIElem.py:276-294`). An ion in its magnetic table but not its X-ray table, such as Co⁴⁺, is not caught there | prints "Atom type Fe+5 not found, using Fe" | its functions run on Fe⁵⁺, Mn⁷⁺ and N³⁻ |
| MAUD 3.07 | takes the neutral atom: `checkAtomSymbol` drops characters from the end of the symbol until its table holds the rest (`AtomSite.java:486-521`) | nothing | checked (source) |
| SHELXL | uses neutral atoms for every element: "The program uses the neutral atom scattering factors … from International Tables for Crystallography, Volume C (1992)". An ion needs its coefficients typed on `SFAC` | documented, no message | checked (manual) |
| FullProf 8.20 | stops: "Scattering coefficients NOT FOUND". La³⁺ and Fe³⁺ run. The user may type coefficients (`Nsc`, manual PDF pp. 79-80) | the error | ran 2026-12 (WP-2005) |
| CrysFML | returns an error, "X-ray scattering form factor coefficients not found for" the species (`CFML_Structure_Factors.f90:2664-2667`) | the error | checked (source) |
| TOPAS | stops, on one user's report: "Atom H+1 not found in atmscat.cpp" (TOPAS forum, thread 75), where the cure was the neutral atom. The Technical Reference v9 says a site's atom must be in `ATMSCAT.TXT` and not what follows if it is missing. `f0_f1_f11_atom` takes a user's own f₀ | the error | checked (forum), manual silent |
| cctbx | leaves a stated species unassigned, and the calculation raises "gaussian not defined for scattering_type". A species guessed from a site label takes the nearest entry (`xray/structure.py:1222`, `scattering_type_registry.h:140-147`) | the error | checked (source) |
| EasyDiffraction, through cryspy (`48f73fb`) | leaves the whole X-ray table out of the calculation's input (`cl_1_crystal_dictionary.py:325-349`), which `structure_factor.py:880` then asks for by name | a `KeyError` that does not name the ion (inferred) | checked (source) |
| BGMN (manual, 2005) | not stated; the table `afaparm.dat` "contains atomic form amplitudes for neutral atoms and ions" (p. 115) | not stated | checked (manual) |
| Jana2000 and Jana2020 | not found. Jana2000's form factors may be "defined independently of the formula" (manual PDF p. 25) | not found | checked (manual) |
| RIETAN-FP | not read | | |

The programs split. FullProf, TOPAS, CrysFML and cctbx refuse. GSAS-II, MAUD and SHELXL use the neutral
atom. None takes the nearest ion for a species the user stated. Refiners differ on whether an ion is the
better model at all. In one thread on the Rietveld list (21 February 2023), B. H. Toby wrote "I
personally use only neutral atom form factors", since an ion makes "a small change in the first
reflection or two". P. Khalifah wrote that X-ray and neutron structures differed by "an error in the
O2- form factor of 2 – 3 %". Yin *et al.* (2018), *Rev. Sci. Instrum.* **89**, 093002 (abstract read)
traced such an error to neutral oxygen, and removed it with O²⁻ beside neutral cations.

Measured on ions the table does hold, with the neutral atom put in for each (WP-2005, CPD round-robin
patterns, Cu Kα, 26 to 67 lines):

| Pattern | Neutral for | \|F\|² of a line after one scale, intensity-weighted mean and largest | Biso, ion → neutral | Scale | Rwp |
|---|---|---|---|---|---|
| zincite | O²⁻ | 1.1 %, 3.1 % | O 0.49(12) → 0.44(12); Zn 0.60(3) → 0.62(3) | +0.1 % | 10.29 → 10.37 % |
| zincite | Zn²⁺ | 0.6 %, 1.1 % | Zn 0.62(3) → 0.62(3) | +0.1 % | 10.45 → 10.37 % |
| zircon | O²⁻ | 1.3 %, 12.5 % | O 0.51(27) → 0.38(27); Zr 0.26(8) → 0.26(8) | −0.3 % | 19.56 → 19.92 % |
| zircon | Zr⁴⁺ | 2.2 %, 11.8 % | Zr 0.34(8) → 0.26(8); O 0.55(27) → 0.38(27) | −3.6 % | 19.63 → 19.92 % |

Every Biso stayed within 1.1 esd. On the 11-BM pattern of Na₂Ca₃Al₂F₁₄, a neutral Ca for Ca²⁺ moved
every Biso by at most 0.4 esd, and a refined Ca occupancy from 0.992(8) to 0.978(8). In the mixture
CPD-1h, neutral atoms for all five ions moved the corundum fraction from 36.6 to 35.9 wt %. The ions
that do fall back can differ more: S⁶⁺ is 60 % off at zero angle and C⁴⁺ 200 %. The table holds no ion
of either element, so their effect was not measured. Rwp fell for some swaps and rose for others, so it does not
choose between them. Over the 111 ions the table holds bar H⁻, the neutral atom's f₀ is off by 6.3 %
at zero angle in the median. Past sinθ/λ = 0.25 Å⁻¹ it is off by 0.5 % in the median and 5.8 % at
most (V⁵⁺).

rietx takes the neutral atom, as GSAS-II, MAUD and SHELXL do, and warns. That stays (settled by
Claude under Rule 1's last paragraph, 2026-12-24, checked blind): an open input is surfaced, and
refusing would stop files that are read today. The audit row still needs the maintainer's date
(WP-2005). Its suggestion names a tabulated ion only where one
lies between the neutral atom and the ion asked for. Left out in turn, each of the 38 tabulated ions
with such a neighbour was nearer the neighbour's f₀ than the neutral atom's, over sinθ/λ = 0.1 to
0.6 Å⁻¹. The next ion *past* it was farther than the neutral atom for 33 ions of 38: Mn²⁺ is nearer
neutral Mn than Mn³⁺.

## A magCIF in a non-standard orientation

Surveyed 2026-11-01 for WP-1918's decision on the 91 untabulated orientations, by a research
agent for the lead. The question: a magCIF whose nuclear group has its axes in an orientation
no tabulated setting has. An example is an orthorhombic subgroup written in its hexagonal
parent's axes. Does a reader keep the file's axes, or restate the structure in the magnetic
space group's standard setting?

MAGNDATA writes the parent-related setting on purpose. Gallego et al. (2016, *J. Appl.
Cryst.* 49, 1750, §2.2) say most entries keep "the origin and orientation of the
crystallographic axes of the paramagnetic phase". They call the listed operations sufficient,
and the BNS label and the transformation to standard "complementary information". Their §2.3
keeps the parent's metric unless a strain is observed. The symmetry-allowed strain is stated
in the parent's axes. The IUCr guidelines (Perez-Mato et al. 2024, *Acta Cryst.* B80) accept
either setting, call the non-standard one "in most cases more convenient", and require the
transformation to standard beside the label (checked (manual) through the real-case companion,
§2.1.1).

| Program | What it does |
|---|---|
| rietx | Refuses the file: `OperatorGroup` takes its cell ties from a tabulated closest type, and there is none (`magcif._unnamed_nuclear_group`, checked (source)) |
| GSAS-II 5.8.4 | Keeps the file's axes and operators. The group is built from the parent symbol, its operators are replaced by the file's (`SGFixed`), and the cell refines under the parent's Laue class (`G2phase_CIF.py:238-262, 311-318`; `GSASIIstrIO.py:1000-1027`; checked (source)). For a nuclear CIF whose operators disagree with GSAS-II's setting, it asks before sending the file to Bilbao's standard-setting service (`G2phase_CIF.py:729-779`, checked (source)) |
| FullProf 8.20 | Uses explicit operators in the PCR's own setting. "Transform to standard" carries the standard operators to that setting only when none are given (FullProf News, 6 Feb 2018; checked (manual)). The cell ties for such operators were not checked |
| Jana2020 | Supports non-standard settings. "Transform to the standard setting" is a command the user runs (changelog, checked (manual)). That its import keeps the file's setting is inferred |
| TOPAS v9 | `#inp_from_cif` reads an mCIF only in its BNS standard setting. "A file in any other setting stops with a message" (Technical Reference, magnetic section; checked (manual)) |
| Bilbao MVISUALIZE, STRCONVERT, ISOCIF | Change the setting on request. ISODISTORT needs the standard setting, which ISOCIF produces first (Gallego et al. 2016, §3-4; checked (manual)) |

No program surveyed restates a magCIF on read. Those that read the file keep its axes. Moving
to the standard setting is a step the user takes. GSAS-II's cell rule, the parent's Laue
class in the file's axes, is the parent-metric model of MAGNDATA §2.3 with no strain freed.

## Structure-free fitting: Le Bail or Pawley

Surveyed 2026-10-27 for WP-2062, one agent across the seven programs, with the GSAS-II lines
checked by the lead. Terms follow Le Bail (2005): a Le Bail fit sets each intensity by the
Rietveld partition formula between least-squares steps and never refines it, and a Pawley fit
makes each intensity a least-squares parameter. A program's own label is not reliable: BGMN
calls its Pawley-type mode "LeBail". TOPAS was read at Technical Reference v5 (§8), not v9.

| Program | Offers | Default or first steer | Le Bail re-extraction | Pawley overlap handling |
|---|---|---|---|---|
| rietx | both | no default argument picks either (`mode` defaults to `rietveld`); the indexer's validation fit is Pawley since WP-2011 | a partition before and after each least-squares *run*, none inside it, solved to its fixed point: plain cycles to a start, then projected Newton until a step moves 1e-7 of the Bragg counts, under a cap of 25000 cycles (WP-2316; WP-1542 repeated the cycle, and 3 fixed cycles came before that) | every intensity starts at the pattern's median count (a Le Bail seed until WP-2062, 2026-11-30); reflections whose d agree in every cell of the setting are one column carrying their sum (WP-2315); other overlapped groups held by a restraint towards equal F² and flagged |
| GSAS-II 5.8.4 | both | neither is on by default (`doPawley` and the histogram's `LeBail` both False); a "Start Le Bail extraction?" button on each histogram, Pawley a Phase › General checkbox | once per least-squares iteration under the default analytic Hessian (checked (source)) | reflections whose d the Laue class's metric forces equal tied to one F² (integer identities), and in -1, 2/m and mmm any pair within 1e-4 in d (`GetPawleyConstr`, checked (source)); a negative-intensity penalty, weight 0 by default |
| FullProf 8.20 | Le Bail only (`Jbt` = 2, profile matching) | the manual advises profile matching before Rietveld when the model is crude | every least-squares cycle (ran); stops when χ² changes by < 1e-3 | not offered |
| TOPAS (TR v5) | both | Pawley: "The default is Pawley refinement, the keyword lebail triggers a Le Bail refinement" (§8, p.84) | every iteration, a "two-step cyclic process"; "convergence is usually slow" | each intensity a parameter from 1; no rule stated |
| RIETAN-FP 3.12 | Le Bail, plus a "hybrid" decomposition that refines intensities after it | Le Bail first; Wilson-statistics start advised | after every cycle | hybrid step only: reflections within `RWID` × FWHM set equal, groups of at most `MREG` |
| BGMN 4.2.23 | one mode it calls "LeBail", refining one intensity per peak (Pawley-type) | automatic when a structure lists no atoms | n/a | intensities ≥ 0; no overlap rule found |
| MAUD 3.07 | both | new phases are atomic; the help text says start with Le Bail, then switch to Pawley | end of each refinement iteration, up to 5 inner iterations | intensities bounded 0 to 1e9; no overlap rule |
| EasyDiffraction 0.21.1 | neither | n/a | n/a | n/a |

What the table settles. **Every program that has Le Bail re-extracts the intensities inside the
refinement, once per least-squares cycle or iteration.** rietx re-extracts only between whole
solves, so one rietx Le Bail pass is one cycle of everyone else's. Of the two programs that
offer both, TOPAS defaults to Pawley and GSAS-II defaults to neither. MAUD steers Le Bail
first and then Pawley. No program makes a structure-free fit the default mode.

**How many cycles, and what stops them** (survey for WP-1542, 2026-11-05; GSAS-II
checked (source), the rest from the table's sources). No surveyed program stops on the extracted
intensities at a fixed model. GSAS-II's `DoLeBail` runs a fixed `cycles=10`
(`GSASIIstrMain.py:761`, the loop near `:825`), and in a refinement it extracts once per
least-squares iteration and stops on the relative change in χ² (1e-3, at most 3 cycles by
default). FullProf extracts once per cycle and stops when χ² changes by under 1e-3. TOPAS
extracts every iteration and RIETAN-FP every cycle. MAUD runs up to 5 inner iterations. Le Bail
(2005) gives no rule for the count, and says only that one pass is not enough to reach the
minimum Rwp. In those programs the model moves between extractions, so many cycles accumulate
over a refinement. rietx holds the model frozen through a solve (the frozen-per-stage rule),
so one partition has to carry what those cycles carry. That is why rietx alone has a stop on
the intensities, and why it solves for the fixed point: plain repetition needed 17 512 cycles on
one partition of a real neutron pattern at ten times this tolerance. Since WP-2316 a partition
is a projected Newton solve of the same Poisson problem, 13-85 iterations on that pattern.
Since 2026-12-26 a rietx Le Bail fit repeats its plan up to 10 times by default
and stops at the first pass that does not lower Rwp (WP-2062, 21st session).

**GSAS-II** (checked (source)). `GetFobsSq`, the Le Bail update, runs at the end of every
derivative pass (`GSASIIstrMath.py:4808`, `:4929`) and overwrites the calculated F² with the
extracted one when the phase-histogram's `LeBail` flag is set (`:3782-3783`). The scripting
default is `DoLeBail(cycles=10)` (`GSASIIstrMain.py:761`). Pawley ties come from
`GetPawleyConstr` (`GSASIIstrIO.py:955-998`): equal index sums in the uniaxial and cubic
classes, |Δd|/d < 1e-4 elsewhere, so a near-overlap stays free. "Pawley create" seeds every
intensity at 100.0 (`GSASIIphsGUI.py:12546`); an optional estimate scales the observed peak
height (`:12563-12626`).

**FullProf** (manual, July 2001, shipped with 8.20; ran). `Jbt` = 2 refines intensities "using
iteratively the Rietveld formula" with the scale fixed (PDF p.15). A run of the shipped
`pbso.pcr` with every refinement code at zero moved χ² 78.8, 10.4, 5.89, 5.17, 4.81 over its
first five cycles, so the intensities alone move once a cycle. The stop rule is the
2005-11-08 news entry. The manual warns profile matching is "more prone to instabilities"
when profile or microstructure parameters refine (p.14). Pawley is named but is no `Jbt` value.

**TOPAS** (Technical Reference v5 §8, pp.84-85, and the User Manual pp.41-42, 60; read from a
public copy, not re-read by the lead). Pawley has "better and faster convergence" and keeps the
A matrix charge flipping uses. The indexing GUI refines each selected solution by Pawley or Le
Bail and reports Rwp.

**RIETAN-FP** (manual, paraphrased). Le Bail is simple, needs no large normal matrix and
gives no negative intensities, but needs a more exact starting cell, and overlapped
intensities stay near their starting values (§10.4). The hybrid decomposition exists because
of those convergence problems (§11.1).

**MAUD** (source at the v3.07 tag). The default structure-factor model is atomic
(`Phase.java:337`); `src/help/pawley.txt` advises Le Bail first, then Pawley with the
extracted values carried over.

**Le Bail (2005)**, *Powder Diffr.* 20, 316-326. §IV.B (p.318): the method "requires as good
starting cell and profile parameters as the Rietveld method itself". §IV.C (pp.318-319): two
round robins could not show either method better, and Le Bail can also give negative
intensities when the background is overestimated. §VI (p.321): Kariuki et al. (1999) tested
cell hypotheses by Le Bail, "faster than with the Pawley method", and one partition pass may be
"insufficient for attaining the minimum Rwp" when calculation and observation differ widely.
The paper gives no timings.

Not determined: TOPAS v9 and its Pawley overlap rule, FullProf's current manual, the Profex
5.7.2 manual. MAUD, BGMN and RIETAN-FP were not run.

### What a cycle costs on a large cell, and what each program leaves free

Ran 2026-11-30 for WP-2317's cross-code timing on the bench case `bigcell-pawley`: Nb₁₈W₁₆O₉₃ (COD 2107344), Pbam, 12.2 × 36.7 × 3.95 Å, simulated Cu Kα₁,₂ pattern, 2θ 5-90° at 0.02°, 4 250 points. Each program refined rietx's `mccusker_default` free set stage for stage and cumulatively: background, then zero, then the cell, then W, then U, V, X and Y. The intensities were free in every stage and the scale was held. The drivers are `docs/wp/2317-probe/gsas2_bigcell.py` and `fullprof_bigcell.py`; the full protocol and the timings are in the WP's handover entry of that date. One Mac (Apple M-series, 10 cores), shared with another runner, so the walls are ranges over interleaved repeats.

| Program | Intensities carried | Overlaps | Positivity | Stop | Cycles | Seconds a cycle | Wall | Rwp |
|---|---|---|---|---|---|---|---|---|
| rietx 1.13.0 and main, Pawley | 886 columns (13 past the range ends) | near overlaps held by a restraint row toward equal F² | intensities bounded at 0 | each stage's own (R6's shift test on the last) | 38 Jacobians | 0.064-0.14 | 2.4-5.3 s (19 runs) | 0.0309 |
| GSAS-II 5.8.4 Pawley | 873, tied to 806 variables | \|Δd\|/d < 1e-4 tied (mmm), then SVD drops what stays singular | none (`Pawley neg wt` 0): 349 of 873 ended negative | 0.1 % change in χ² | 47 | 1.4-3.7 | 64-174 s | 0.0379 |
| FullProf 8.20 Le Bail (`Jbt` = 2) | 872, partitioned each cycle and restarted each stage | the start's ratio | a partition cannot go negative | every shift under 0.2 esd | 411, four of five stages at the 100-cycle cap | 0.61 | 252 s (one run) | not reached: Rwp 0.32 after the background stage, NaN at the last |
| rietx main, Le Bail from FullProf's start (six-term background at the counts' 10th percentile) | partitioned between solves | the start's ratio | a partition cannot go negative | as the Pawley row | 25 Jacobians | 0.07 | 1.7-1.8 s (3 runs) | 0.0371 |

What the runs show (ran):
- The FullProf row measures the cost of a cycle and nothing else. The driver's start and stage chain did not bring FullProf to a fit, and the cause was not traced. The same start took rietx's Le Bail to Rwp 0.0371.
- A GSAS-II cycle costs 10-60 times rietx's here, and grows with the intensity count: 0.96-1.56 s a cycle at 367 variables on WP-2317's first probe (35 cycles in 33.7-54.6 s), 1.4-3.7 s at 806. A cProfile of one 64 s run puts 15 s in the SVD that inverts the dense normal matrix (111 calls) and 37 s in the profile and its derivatives, evaluated reflection by reflection in Python (`GSASIIstrMath.getPowderProfile`, `getPowderProfileDerv`, `GSASIIpwd.getFCJVoigt3`). rietx evaluates its profile in compiled kernels and appends the intensities to the step as their own bounded block (`model.forward.PawleyBlock`).
- GSAS-II's Pawley has no positivity by default. On a simulated pattern with every true intensity positive, 40 % of its intensities ended negative. Its Rwp is still higher than rietx's, and its cell stayed within 40 ppm of a start 500 ppm off.
- GSAS-II and TOPAS take the square root in Stephens' (1999) strain width unconstrained or clamped (§ Stephens anisotropic strain below). rietx alone holds the cone, as linear inequalities inside each LM step. With a Stephens block free, that step eliminates the intensities no cone row reaches and solves a least-distance problem over the few columns left (`optimize.lm._solve_constrained_step`, WP-2315; a dense problem over every column until 2026-11-30, and again in 1.14 where reflections coincide).
- No other program surveyed stops on the intensities themselves. GSAS-II stops on χ², FullProf on the shifts of the refined parameters, which in Le Bail excludes the intensities. rietx's shift test reads every free column, the Pawley intensities included.

### How a refinement with an extraction in every cycle ends

Surveyed 2026-11-28 for WP-2316 (practice research). The question was how a program that
re-extracts the intensities in every least-squares cycle keeps its stages ending. GSAS-II
was read and run; FullProf and the papers were read.

| Program | Where the extraction sits | Passes each time | What the stop compares | When it stops | Status |
|---|---|---|---|---|---|
| GSAS-II 5.8.4 | at the end of each Hessian build, at the last accepted point (`HessRefine`, `GSASIIstrMath.py:4929`); never in a trial evaluation (the call in `errRefine` is commented out, `:5172`), so the intensities are fixed through the λ search | one partition pass (`GetFobsSq`, `:3705`; `GSASIImpsubs.ComputeFobsSqCW`, lines 150-178) | each cycle's trial χ², computed with the new intensities, against the previous cycle's χ², computed with the old ones (`GSASIImath.HessianLSQ`, lines 251-374) | Δχ²/χ² < `min dM/M` = 1e-3, and a rise inside the acceptance tolerance counts; `max cyc` 3 by default (`GSASIIobj.py:20`) | checked (source), ran |
| FullProf (manual, July 2001) | every cycle, `Jbt` = 2 (PDF p.15) | one ("using iteratively the Rietveld formula") | shifts against esds | shifts < `Eps` × esd, 0.2 advised (PDF p.77); `Dum` = 1 turns that test off under profile matching, and `Dum` = 2 stops "in case of local divergence: chi2(icycle+1)> chi2(icycle)" (PDF p.68); per-class relaxation factors scale every shift (PDF pp.13, 77) | checked (manual) |
| Jana2006 (Cookbook for RECIPROCS 2015, the PbSO₄ example) | not stated | not stated | not stated | the example runs 0 cycles first, then blocks of 10 while background, profile and asymmetry are added in turn, Rp 11.4 to 5.4 %. Its default count and damping were not found | checked (manual) |
| GSAS with EXPGUI (EXPGUI's Le Bail help page) | intensities still update in a run of 0 least-squares cycles | one a cycle | not stated | the page advises several 0-cycle runs before any parameter is freed, and offers a damping of the extraction | checked (manual) |
| ARITB (Le Bail 2005, p.318) | each iteration: the extracted values become the next iteration's calculated ones while cell and profile refine | one | none stated | none stated | checked (paper) |

**What a partition does with a count below the background** (read 2027-01-01, issue #1552).

| Program | The ratio it shares by | A channel below the background | Status |
|---|---|---|---|
| GSAS-II 5.8.4 | net observed over net calculated | dropped (`np.where(ratio > 0., …)`, `GSASIImpsubs.py:177`) | checked (source) |
| MAUD 3.07 | whole observed over whole calculated, the background in both and a constant added where the background is negative; the "Use background" box, ticked by default. Unticked: net over net | never arises; unticked, its absolute value counts | checked (source), `sfm/StructureFactorLeBailExtractor.java` |
| FullProf | net over net, printed as eq. 3.15 of the July 2001 manual; since June 2024 an intensity is floored at 1e-6 of the largest | its sign, as printed; not run | checked (manual) |
| TOPAS | not stated in Technical Reference v9 § 20.2 | not found | checked (manual) |
| RIETAN-FP 3.12 | not read | the manual says only that no intensity comes out negative (§10.4) | checked (manual) |
| Le Bail (2005, p. 318), citing David & Sivia (2002) | net over net | can make an intensity negative, where the background is too high | checked (paper) |
| rietx since 1.16 | MAUD's default, solved to its fixed point | never arises | |

Dropping them biases the intensities up, and the fewer the counts the more (WP-2062, 22nd session).
Emission tomography solves the same Poisson problem and met the same bias. Its cures keep the
background in the calculated total, or add one constant to both sides, or let the data go
negative, which costs the problem its convexity (Yavuz & Fessler 1998, *Med. Image Anal.* 2, 369;
Ahn & Fessler 2004, *IEEE Trans. Med. Imaging* 23, 591; abstracts read).
For the "observed" intensity of a Rietveld fit, which is one step and no fixed point, rietx takes
FullProf's printed formula, signed.

GSAS-II's acceptance test does the damping. λ starts at 0, which makes the first try a
Gauss-Newton step. A trial worse than the previous cycle by more than the tolerance sets λ to
1e-3, then multiplies it by 10 and doubles the tolerance on each further rejection. Past
λ = 10 the refinement stops at the last accepted point and is flagged (`Ouch#4`,
`GSASIImath.py:334-352`). Nothing damps, freezes or limits the intensities. A reset starts
every F² at 1 and runs one pass from the GUI (`DoLeBail(cycles=1)`, `GSASIIdataGUI.py:5917`)
or ten from a script (`GSASIIstrMain.py:761`). The two other papers add no algorithm. Le Bail
et al. (1988, p.448) give the method one sentence, and Von Dreele's GSAS-II lecture (slide
24) gives it one line.

*Measured* (WP-2316, 2026-11-28; GSAS-II's own environment on macOS arm64, one run on a
shared machine). WP-2317's driver (`docs/wp/2317-probe/gsas2_bigcell.py`), on probe 1's
unseeded pattern, ran five stages with a 100-cycle cap:
- the stages took 22, 39, 86, 3 and 5 cycles, and each ended on the 1e-3 test;
- the fourth ended on a rise of 0.19 % in χ², the only stage in which λ left 0 (1e-3, once);
- in the third, χ² was still falling 0.1-0.35 % a cycle, in alternating large and small
  steps, and the stop fired on a small one;
- the run took 92.5 s and landed at Rwp 0.0831, as WP-2317 recorded.

What practice adds up to. The programs that document it extract one pass per cycle and hold
the intensities fixed while the step is searched. The stop compares χ² across cycles, so it
includes the extraction's own change. A rise ends the refinement instead of being searched
past: GSAS-II calls a small rise converged, and FullProf's `Dum` = 2 stops on any rise.
No surveyed program iterates the extraction to its fixed point, accelerates it, or puts a
derivative of the intensities into the Jacobian. Rodríguez-Carvajal (1993), *Physica B* 192,
55, which FullProf's manual cites for its profile-matching algorithm (PDF p.14), states the
extraction as a fixed-point iteration refined "simultaneously with the usual LS procedure"
(pp.58-59). It gives no schedule of passes per cycle and no stopping rule.

### A Le Bail fit in a group with extra reflections

Measured 2026-11-29 by rietx-bench for WP-2316 (macOS arm64; ran). The pattern is rietx
tutorial 03's synthetic aragonite (CaCO₃, COD 9000229, true group Pmcn). It was simulated
with Cu Kα, no axial asymmetry and the tanθ Lorentzian width term at zero. Each program
Le Bail-fit the indexed cell in Pmmm and in Pmcn. Pmmm keeps the reflections that Pmcn's
glides remove. The tanθ term is Y in rietx and GSAS-II and X in FullProf. The table gives
it in degrees, with its esd.

| Program | In Pmmm | In Pmcn |
|---|---|---|
| rietx 1.13.0.dev0 | −0.0202(59) at the default; after six passes +0.0014(76) at 2 % windows and +0.0060(46) at 0.1 % | −0.0142(36) after one pass, +0.0118(31) after six |
| GSAS-II 5.8.4 | −0.074(6) at its own cut of 50 FWHM below and 75 above, Rwp 10.6 %; +0.0005(30) at 6 FWHM | −0.0001(29) at its own cut |
| FullProf 8.20, `Jbt` = 2 | on its floor at 0 with `Wdt` = 6; +0.051(2) with `Wdt` = 20 | +0.0011(1) with `Wdt` = 20 |
| RIETAN-FP 3.12, `NMODE` = 4 | not usable: the Gaussian W refined to about 6e-4 against the true 0.004 | the same |

rietx's Rietveld fit with the true structure lands at +0.0020(29) at 2 % windows and
+0.0013(27) at 0.1 %. A second pattern simulated with complete tails gave the same Le Bail
values within an esd, in rietx and in GSAS-II. MAUD, BGMN and EasyDiffraction have no Le
Bail mode that rietx-bench drives.

Defects found on the way (ran unless marked):
- FullProf resets a negative starting X or Y to 0.001 and keeps X ≥ 0 while refining, so
  its esd at that floor is not a measurement and a test of X against zero is one-sided.
- FullProf's `Ias` = 0 and `Ias` = 1 gave bit-identical profile-matching runs, from two
  starts at `Wdt` = 6.
- FullProf at a relaxation factor of 1.0 diverged from rietx's starting widths (X reached
  4.1), and at 0.5 it converged.
- GSAS-II's scripted Le Bail raises `KeyError: 'RefList'` until `G2strMain.Refine` has
  run once with `newLeBail=True`, and `G2Project.refine` never passes that flag
  (`GSASIIscriptable.py:1647`, `GSASIIstrIO.py:3131`; checked (source)).
- In the bench's GSAS-II driver the intensities moved once per `Refine` call. That
  differs from the source reading above, a pass at each Hessian build, and the two were
  not reconciled.
- RIETAN-FP 3.12 reads its Le Bail keywords in an order that differs from the manual's
  block: `INCMULT` is not read, `INCLH` and `MEP` come after `NOPT`, and `PC` comes
  before `NSFF`.
- A RIETAN-FP restart with `NSFF` = 1, which reads the previous run's intensities, wrote
  no output.

What it adds up to. In the group with extra reflections no program returns the true
width. The answer follows the peak cut in GSAS-II and FullProf and the pass count in
rietx. So a Le Bail check's profile terms in such a group are not a measurement. In the
true group GSAS-II lands within an esd of zero and FullProf within 0.0011°. rietx's Y
still walks 0.026° over six passes there.

### Accidental overlaps during extraction

Surveyed 2026-11-27 for WP-2317 (R6). Reflections that coincide in d without being symmetry equivalents or forced to by the lattice. Examples are b = 3a exactly, and near-equal d. Every program merges symmetry equivalents into one reflection first, so they are not in this table. David (1987), Sivia & David (1994), Jansen et al. (1992) and Estermann & Gramlich (1993) are not held on this machine (Pawley 1981 was read on 2026-12-04), so what they say is taken from Le Bail (2005) and McCusker et al. (1999) and marked so.

| Program | Lattice-forced coincidence | Accidental or near coincidence | Where it acts | Status |
|---|---|---|---|---|
| rietx | grouped by position | reflections within 0.5 FWHM (`forward.PAWLEY_OVERLAP_FWHM_FRAC`) are grouped, each intensity free, and `RefinementResult.overlap_groups` gives each group's sum with its esd; the equal-F² restraint row (WP-2315) has weight `forward.PAWLEY_OVERLAP_LAMBDA`, 0 since WP-2062 | Pawley | checked (source) |
| GSAS-II 5.8.4 | in 4/m, 4/mmm, 3, 3m1, 31m, 6/m, 6/mmm, 3R, 3mR, m3, m3m: Pawley intensities with equal index sums (h²+k², \|l\| equal etc.) tied equal | only in -1, 2/m and mmm (the `elif` branch): pairs with \|Δd\|/d < 1e-4 tied equal, so a near overlap in a higher class stays free (`GSASIIstrIO.GetPawleyConstr`) | Pawley; a negative-intensity penalty, `Pawley neg wt` 0 by default | checked (source) |
| TOPAS | none automatic | none automatic; each `I` is a parameter with a default min of 1e-11 (Table 3-1). For structure solution the Pawley A matrix is carried into charge flipping (`out_A_matrix`, `cf_in_A_matrix`, TR v5 §11.1.3, pp.141-142), so the correlations go downstream instead of being split | Pawley | checked (manual) |
| FullProf | none in extraction: the Le Bail partition gives exactly overlapping reflections the ratio they start with | the `.int` output clusters reflections i, i+1 when T(i+1) − T(i) < ½(Hᵢ + Hᵢ₊₁) × `Rmub`, or within that width and weak (G < `Rmuc` × the cluster sum); defaults `Rmub` 1.0 and `Rmuc` 0.2, "used to control whether two consecutive reflections belongs to a same cluster" (manual PDF p.93) | output for integrated-intensity refinement only (`Jvi` = 11) | checked (manual) |
| RIETAN-FP | as FullProf in Le Bail | Le Bail: overlapped \|F\|² "tend to converge near their initial values", so the start (Wilson statistics) decides them (§10.4, PDF p.89). Hybrid step: \|F\|²s with Δ2θ < `RWID` × FWHM "are set equal" ("equipartition"), groups of at most `MREG`; the template shows `RWID` 0.35 and `MREG` 10, a worked example 0.05 and 6; negatives suppressed by a penalty of weight `WNEG` (ch. 11, PDF pp.96-97) | the hybrid step only | checked (manual) |
| MAUD | none | none; intensities bounded 0 to 1e9 | Pawley | checked (source), earlier survey |
| BGMN | none found | none found | | not found |
| GSAS-I (EXPGUI) | Le Bail from F(calc) or "Equal Weighted", Fcalc = 1 | none found | Le Bail | checked (manual) for the start options |
| Jana2020 | not found | not found | | not found |

### What the literature does with overlapped intensities

| Source | Treatment | Status |
|---|---|---|
| Pawley (1981) | two rules (pp. 358-359). Reflections peaking at the same point of a scan grid (Δ = 0.1° in the example) are one parameter, their sum, regrouped each cycle as the cell moves (a "strict constraint"). Reflections 1 to n_λ grid points apart (n_λ = 3) get a "slack constraint" (Waser 1963) on their *difference*, toward zero, so toward equal intensity, not equal F². Its weight is γⁿ·w with γ = 0.5, and w = Σ(y_obs − y_calc)²/(Nσ²) with σ chosen "arbitrarily, but with regard to the average peak intensity" (70 in the example; final w 1.83). So the weight falls as the fit improves, which the paper calls "reasonable in a successful refinement". A negative intensity is reset to zero. The correlation between overlapped intensities "cannot be removed" | checked (paper, 2026-12-04; before then via Le Bail 2005 p.317) |
| PROFIT (Scott 1987), PROFIN (Will 1988) | "no slack constraints, but equal division of the intensity between expected peaks when the overlap is too close" | not held; Le Bail (2005) p.317 |
| Le Bail's method (ARITB, 1988) | all-equal starting intensities, so exact overlaps end equipartitioned; any other start keeps its own ratio | checked (manual), Le Bail (2005) p.318 |
| David (1987) | probabilistic determination of completely overlapping intensities | not held; Le Bail (2005) p.317 |
| Jansen, Peschar & Schenk (1992), DOREES | relations between structure-factor amplitudes from direct methods and the Patterson function improve the split of overlapping intensities from the Pawley program LSQPROF | not held; Le Bail (2005) p.317 |
| Estermann & Gramlich (1993), FIPS | Patterson positivity used inside the decomposition for severely or exactly overlapping reflections (with Estermann et al. 1992, Estermann & David 2002) | not held; Le Bail (2005) p.318 |
| Sivia & David (1994) | Pawley least squares with a Bayesian positivity prior: correct esds and the covariances between overlapping reflections | not held; McCusker et al. (1999) §5, p.42 |
| David et al. (1998), DASH | carries the Pawley correlated intensities into the structure-solution χ² | not held; Le Bail (2005) p.321 |
| David (2004), *J. Res. NIST* 109, 107-123 | treats a "clump" of completely overlapped reflections as one observation J_h = ΣI_h, with the Pawley Hessian as its weight matrix, and builds the integrated-intensity R and χ² on clumps (eqs 5-6, p.109) | checked (manual) |
| Le Bail (2005) | the question "cannot have a definite simple answer but continues to be discussed a lot" (p.317); for direct methods up to half the reflections, those nearer than about 0.5 FWHM, can be discarded (p.321) | checked (paper) |
| Altomare et al. (EXPO) | Patterson positivity, pseudotranslation priors, a located fragment, and many Le Bail fits with random partitions instead of equipartition | not held; Le Bail (2005) p.318 |
| IUCr powder CIF | a peak may hold several reflections: `_pd_refln.peak_id` links each reflection to a `_pd_peak.id`, and "where two peaks are severely overlapped, it may be desirable to list them as a single peak"; `_refln.F_squared_meas` is defined as the Rietveld partition of the net observed intensity in proportion to the calculated contributions | checked (manual) |

**What practice adds up to.** The literature agrees that an overlapped intensity is not
measured separately, and is settled on that.
- For extraction, equipartition is the field's default for exact overlaps, since Le Bail
  starts all intensities equal and Pawley restrains them to equal.
- For structure solution, the better practice is to keep the joint information instead of
  splitting it. DASH carries the Pawley correlations, TOPAS carries its A matrix, and
  David (2004) works on clumps. EXPO uses priors to split.
- For reporting, the powder CIF lets a peak carry several reflections, and defines an
  "observed" F² as the model's own partition.

No program surveyed acts on a near overlap by default, except two:
- GSAS-II, in its three lowest Laue classes at 1e-4 in d.
- RIETAN-FP, in its hybrid step at `RWID` × FWHM.

FullProf's one-FWHM cluster rule acts on output alone.

### A cell more symmetric than its space group, after the fit

Surveyed 2026-12-04 for WP-2062 (8th session). The case is a structure-free fit of a cell
whose lattice has higher symmetry than the space group it was fitted in. There the extra
intensity parameters are undetermined at the symmetric metric and become free once the cell
distorts. A distortion therefore looks significant on noise alone (WP-2062's 8th entry
measures 5-8 esd on synthetic cubic data).

| Program or source | What it does | Status |
|---|---|---|
| rietx | nothing after the fit; `indexing.reduce.bravais_screen` judges lattice symmetry for the indexer only | checked (source) |
| GSAS-II 5.8.4 | a supergroup search through the Bilbao server's PSEUDO program (Capillas et al. 2011, *Z. Kristallogr.* 226, 186), offered as a phase menu action and never run after a fit (`GSASIIphsGUI.OnSuperSearch`) | checked (source) |
| TOPAS, FullProf | no warning after a Pawley or Le Bail fit known | recall, not checked |
| Indexing programs (DICVOL and others) | search the highest symmetry first | recall |
| PLATON ADDSYM, in checkCIF | flags missed symmetry in a refined single-crystal structure as an alert (after Le Page's MISSYM) | recall; not held |
| Davies (1977, *Biometrika* 64, 247; 1987, 74, 33) | when nuisance parameters exist only under the alternative, the usual esd and likelihood-ratio test overstate significance | recall; not held |

No surveyed powder program warns after the fit. Single-crystal practice does, through checkCIF.

### Where the range of a structure-free fit ends

Surveyed 2026-12-04 for WP-2062 (9th session), one agent, sources read where marked. The
question is whether a written rule says where to cut the upper 2θ limit (or the lower d) of a
Pawley or Le Bail fit, so that the reflections left are resolved.

| Program or source | What it says about the range | Status |
|---|---|---|
| GSAS-II 5.8.4 | `Pawley dmin` defaults to 1.0 Å and is forced to at least the pattern's own d_min (`GSASIIphsGUI.py:2353`, `:12411`); its help says to set it to match the pattern's limits. Reflections outside the limits must not be refined. No advice to cut inside the data | checked (source and help) |
| TOPAS (Technical Reference v9) | §20.2 (Pawley, Le Bail) says nothing about range; the reflections follow `start_X`/`finish_X`. §24.1.3 deletes the low-d edge of a Pawley `.A` file before charge flipping, since those intensities "are often in error", with the example `D_spacing < 1.134` | checked (manual) |
| FullProf (manual) | profile matching should start from the low-angle reflections and "progressively increase the angular domain", a route to convergence. No d_min rule | checked (manual) |
| RIETAN-FP | widen the Le Bail ranges step by step (§11.1) | checked (manual), from this file's earlier survey |
| McCusker et al. (1999) | collect to the highest useful 2θ; a Le Bail fit on low-angle data alone "may help" a difficult cell refinement, with no cut stated | checked (paper) |
| Le Bail (2005) | direct methods use F(obs) to about 1 Å; reflections nearer than about 0.5 FWHM may be discarded for structure solution. Not a rule for the fit's range | checked (manual) |
| Altomare et al. (2007), ITC H §3.4 | indexing uses the first 20-30 lines, since higher-angle positions overlap | checked (paper) |
| Pawley (1981) | nothing on where a fit's range ends; the scan's limited range "may well prevent the use of direct methods" (p. 357) | checked (paper, 2026-12-04) |
| DASH, EXPO | about 1.0-1.2 Å resolution for direct methods, extraction over the whole pattern | recall |

No written rule places a cut by how many reflections are resolved. The programs cut in two
places only. TOPAS drops a Pawley fit's low-d intensities before using them for structure
solution. FullProf and RIETAN-FP build the range up from low angle as a way to converge, and
end at the data's end. The cell side is the other way: McCusker et al. ask for the widest
useful range, since Δd/d = −cot θ·Δθ puts the cell's precision in the high-angle lines.

### The background in a structure-free fit

Surveyed 2026-12-10 for WP-2368, one agent each on TOPAS, GSAS-II and FullProf, on the other
programs, and on the literature; the marked lines † were re-read by the lead. Where
reflections are dense, free intensities can imitate the background, so a flexible background
can fall at almost no cost in χ². The questions: what each program does to stop it, and
what it tells the user.

| Program | Background, and advice for a structure-free fit | What acts on the intensities | What the user is told |
|---|---|---|---|
| rietx | the caller's: Chebyshev, P-spline, or a held curve plus Chebyshev | bounded at 0; a ridge on reflections centred off the data only. Wright's term was built, measured and left out (WP-2368, PR #2679) | per-coefficient esds; since WP-2368 `y_background_esd`, the curve's esd from the data alone, which the GUI's Background graph draws; `background.absorption` is `None` in Pawley. checked (source) |
| TOPAS (Technical Reference) | Chebyshev `bkg`, the user types the terms. § 20.21 † says it "can sometimes misbehave during Pawley, Le Bail or deconvolution refinements" and offers penalties pinning `Bkg_at(x)` to values read off the plot, two or three usually enough | each `I` ≥ 1e-11. A wiki macro `I_Penalty` (Coelho, 2011, crediting Wright) adds a penalty in I² with `penalties_weighting_K1` 0.01, "a little arbitrary": anything that brings the high-angle background up to something reasonable. Off unless written; not in the Technical Reference | no esd of the curve and no warning found. The curve is off until ticked (inferred from the wiki). checked (manual) |
| GSAS-II 5.8.4 | `chebyschev-1`, 3 terms, refined (`GSASIIdataGUI.py:2207` †); fixed points and an arPLS auto background on request | `Pawley neg wt` adds wt·I² for I < 0 only (`GSASIIstrMath.py:884-891` †), 0 by default; no bound | no esd of the curve found. Names highly correlated and dropped variables after a singular matrix. Draws the background by default. checked (source) |
| FullProf | polynomial, interpolated points, splines or a file. No Pawley. For any poor background, better to fix it by interpolation between user points (PDF p.14 †, Rietveld advice) | a Le Bail intensity is floored at 1e-6 of the largest since June 2024 (News 2024) | no esd of the curve found; the correlation matrix on request. checked (manual) |
| RIETAN-FP 3.12 | Legendre, up to 12 terms, or a file. The hybrid step first fixes a background from picked points (§ 11.2) | `WNEG`, a penalty on negative intensities only, in a step whose background is already fixed (PDF pp.96-97) | none found. checked (manual) |
| BGMN / Profex | Lagrange polynomial, order set from the angular range and the counting accuracy (`RU`, § An automatic background) or a measured blank (`UNT`) | none found | the curve is plotted; no esd of it found. checked (manual, 2009 text) |
| MAUD 3.07 | polynomial, 3 coefficients on a new dataset | bounds 0 to 1e9 | background curve off by default (`PlotDataFile.java:77`). checked (source) |
| EasyDiffraction 0.21.1 | no structure-free mode | n/a | n/a. checked (source) |
| DASH (source, 2026-11-23) | an estimate (Brückner 2000) is subtracted first. The Pawley fit then refines 2 Chebyshev terms, or 10 if nothing was subtracted (`Pawley.f90:76-86` †) | near reflections merged or slack-linked; no size penalty or positivity found | none found. checked (source) |
| EXPO2014 | automatic degree, at most 10; `SMOO` holds a Brückner background | not found | not found. checked (manual) |
| GSAS-I / EXPGUI | Toby's Le Bail slides: refining the background is a problem where peaks group; fit a polynomial to fixed points, then fix it | not found | not found. checked (manual) |
| Jana2006 | Legendre; a cookbook Le Bail fit uses 60 manual points plus 30 refined terms | not found (its manual needs a login) | not found |

**Wright (2004)**, *Z. Kristallogr.* 219, 791 † (checked (paper)). P.794 describes the failure
and its cause, the hard limit at zero plus noise, and adds a term in ΣI² whose weight the user
gives in units of χ²_R. P.796, Fig. 4: on myoglobin, with twice as many peaks as points, the
weight was shown from 0.001 to 0.5 and changes the high-angle background drastically. P.795: the
program writes out the weight matrix *without* that term, and p.796 says that results carrying
the background's correlations do not suffer from a poor weight. P.798 gives no rule for it.
P.793 advises a linear background function, with its parameters propagated, and p.796 taking cell
and peak shape from low-angle data. No later paper
using the penalty was found.

**Other fields.** A band on one smooth component with the others marginalised is ordinary in
additive models (Gu & Wahba 1993, pp.98-99, checked (paper)). Its coverage holds on average
over the curve and not at each point. A penalised smoother's band also carries the penalty's
assumption. A second step that holds a first step's estimate understates its errors (Murphy &
Topel 1985, checked (abstract)). Smoothing weights are mostly chosen by REML (recall), which
WP-2339 records reading profile misfit as background.

**What practice adds up to.** The common defence is to fix the background or to leave it very
little freedom: a subtracted or held estimate with a low-order remainder (DASH, EXPO, RIETAN-FP's
hybrid step, the GSAS slides). Penalising the size of the intensities is Wright's, and a TOPAS
user's macro. No program does it by default and no source gives a rule for the weight. Apart from
rietx's GUI, no program surveyed reports the uncertainty of the background curve or warns that it has fallen.

Not determined: Sivia & David (1994), David & Sivia (2001) and Margiolaki & Wright (2008) are
not held. None of the programs was run.

## Ranking extinction symbols: which fit, and how a weak line is judged

Surveyed 2026-11-05 for WP-2076, from the GSAS-II source and a web search. The paper corpus
holds neither ExtSym paper, so the ExtSym row rests on its abstract and its catalogue records.

| Program | What the ranking reads | How a weak line enters |
|---|---|---|
| rietx (main) | a Pawley χ² per class (the lattice less its testable forbidden lines, WP-2076) against an absence-free Pawley reference, as ΔBIC | a testable forbidden position counts ln N in the class's favour, and a window test at 3σ refutes |
| ExtSym (Markvardsen et al. 2001, 2008) | integrated intensities and their errors, from a Pawley-type fit. Validated on TF12LS output, then on DASH, FullProf, GSAS, PRODD and TOPAS output | a probability per symbol. The abstract says the result depends heavily on the accuracy of the error estimates |
| GSAS-II 5.8.4 | no extinction-symbol ranking found. The Unit Cells tab lists space groups for a cell with M20 and X20 (`GSASIIpwdGUI.py:737-768`) | not applicable |
| TOPAS, FullProf | not checked | not checked |

**The Le Bail partition clamps in GSAS-II too.** `ComputeFobsSqCW` keeps a channel only where the
observed-over-calculated ratio is positive (`GSASIImpsubs.py:177`, checked (source)), which is the
channel clamp `lebail_update` applied through `max(net, 0)` until 1.16. The bias was not measured in
GSAS-II, and the two programs' peak windows were not compared.

Not determined: how DASH or TOPAS rank without ExtSym, and what EXPO2014's statistical
approach reads.

## A volume window from the formula, in indexing

The GSAS-II row was checked (source) by the maintainer on 2026-10-24 and reported in #1121.
The section was written for WP-2030 from that comment, by a contributor who read no source.
Only what each program asks the user for is recorded here.

| Program | What the indexer takes for the volume | A volume from the formula |
|---|---|---|
| rietx | `SearchSpec.min_volume`/`max_volume`, default 15 Å³ and the data's envelope; `SearchSpec.from_formula` sets a ceiling, `z` × Hofmann's (2002) estimate × 1.25, and no floor (WP-2030) | yes, on the caller's request |
| GSAS-II 5.8.4 | a start volume, and no composition (`GSASIIpwdGUI.py`, checked (source)) | no |
| DICVOL06 | VOLMIN and VOLMAX from the user, ceiling 2500 Å³ by default, and optionally a measured density and formula weight (`dicvol06.inf`, card 4, checked (manual)) | no |

Neither program estimates a volume from the formula, so the volume range is always the user's.
`from_formula`'s ceiling therefore rests on no program default; its audit row is tier 2 on
Hofmann's citation and the 21 published cells it was checked against.

## Which lines an indexing search is given

Surveyed 2026-11-12 for WP-2078, on whether a relative intensity floor on the picked list is
practice. Marks follow the legend at the top. The TOPAS and Conograph programs were not run. Bergmann et al.'s Table 5 was read from the rendered
page, because the PDF's text layer drops its minus signs.

- TOPAS (Technical Reference v9, "Keywords in detail", the `index_*` keywords), checked (manual). Each
  line is an `index_th2` or `index_d`, optionally with `index_I`. The manual says `index_I`
  weights the line. Coelho (2003, *J. Appl. Cryst.* 36, 86) eq. 4 puts it into the minimised
  quantity as a factor. The keyword list has no intensity floor and no line count. The controls
  are `index_max_Nc_on_No` and `index_max_th2_error`, and a `good` flag marks a line as not an
  impurity. Coelho's examples feed every observed peak. In one he notes three small peaks that
  "would not normally be included". `lp_search` fits the pattern itself, so it takes no list.
- GSAS-II 5.8.4, checked (source). `OnReload` (`GSASIIpwdGUI.py:4210-4222`) copies every fitted peak
  into the indexing list with `use` set. The `use` checkbox is the only selection
  (`GSASIIpwdGUI.py:4280-4286`). `GSASIIindex.py` never reads the intensity column, and
  `calc_M20` (`:163-191`) scores the first twenty rows in list order. The controls offer no
  intensity threshold.
- DICVOL06 and DICVOL14 (FullProf suite), checked (manual). Card 2's N is the number of lines that
  drive the search, "e.g. N = 20", below the total supplied (`dicvol06.inf:83-91`). The
  solutions are then reviewed against every line. The input has no intensity field. Boultif &
  Louër (2004, *J. Appl. Cryst.* 37, 724) §3.4: with DICVOL91 the advice for suspected spurious
  lines was to omit low-intensity lines in a first run. DICVOL04 replaced that advice with an
  impurity-line tolerance.
- TREOR90 (FullProf suite), checked (manual). Intensity "is never used by the indexing program"
  (`treor90.inf:309-311`). The manual recommends the first 25 well-measured lines (`:72-74`).
  `USE`, the lines in trial indexing, defaults to 19 with a maximum of 20 (`:716-726`). Werner,
  Eriksson & Westdahl (1985, *J. Appl. Cryst.* 18, 367) used the first 25 lines.
- ITO15 (FullProf suite), checked (manual). It uses at most the first 40 lines, in ascending 2θ
  (`ito15.inf:127-133`). An optional intensity field is read and no calculation uses it
  (`:238-248`).
- WinPLOTR, FullProf's front end to the three, checked (manual) in `WINPLOTR.pdf` §5.4.1 and §5.4.9-11.
  Its peak search has a detection threshold relative to the largest derivative amplitude
  (default 0.02). That is a picker's sensitivity, not a cut on I/Imax. The export dialogs offer
  no intensity cut. The dialogs were read, not run.
- McMaille (Le Bail 2004, *Powder Diffr.* 19, 249), checked (manual). The automatic mode takes twenty
  lines with intensities, and its score is the share of observed intensity a cell leaves
  unexplained. Impurities are tolerated while they hold under 10-15 % of the total intensity.
  Weak lines therefore count for little in the score, and none is removed.
- Conograph (Oishi-Tomiyasu 2014, *J. Appl. Cryst.* 47, 593), checked (manual). By default it takes the
  48 smallest q values, chosen by position. The paper argues for more lines, not fewer.
- N-TREOR09 in EXPO, checked (manual) only through ITC Vol. H ch. 3.4 (Altomare, Cuocci, Moliterni &
  Rizzi). EXPO passes its indexer "the first 43 peaks" with intensities above "a default
  threshold". The chapter states no value. This is the one automatic intensity floor found.
- ITC Vol. H ch. 3.4, checked (manual). M₂₀'s twenty lines are "a compromise (coming from experience)"
  (§3.4.2.1). The introduction suggests setting overlapping peaks aside in a first attempt. No
  sentence recommends a general intensity floor.
- Bergmann, Le Bail, Shirley & Zlokazov (2004, *Z. Kristallogr.* 219, 783), the bethanechol
  round robin, checked (manual). Every program was given "the 20 first lines, or the first 20 lines with
  I ≥ 5 % (I/Imax)" (p. 786). Set A is the raw list and set B the 5 % list. Two ICDD entries
  were used, one with 8 impurity lines among its first 26 and one with 3 among its first 35.
  Table 5 scores each run −1 (not in the first ten), 0 (found, not first) or +1 (first). Over
  ITO13, DICVOL91, TREOR90 and McMaille, two entries and two modes, A to B gave 5 runs better,
  1 worse and 10 unchanged. The worse run is McMaille's default run on the second entry, which
  went from first to not found. After a zero correction (sets C to D) the floor gave 4 better,
  0 worse and 12 unchanged. The manual runs also tolerated up to 8-10 unindexed lines, so the
  gains are not the floor's alone. The paper's conclusion: removing weak peaks "should not be
  done routinely" and is worth a try when the full list gives no clear answer (p. 789).
- Not held on this machine, so no claim made: de Wolff (1968), Shirley's Crysfire guide and his
  2003 newsletter article, Altomare et al. (2009) on N-TREOR09, Coelho (2017) on `lp_search`,
  Boultif & Louër (1991). X-Cell was not read.

So the programs choose the search lines by count and by position: the first twenty, then every
line to review or score. TOPAS and McMaille let intensity weight a line, and nothing else lets
it act at all. One program applies an intensity floor by default, EXPO's N-TREOR09, at a value
its documentation does not state. The literature offers a floor as a second attempt after the
full list fails, at 5 % of Imax, and its one benchmark measured a small gain on impurity-laden
lists with one loss. A floor applied to every search before it runs is therefore rietx's own
(tier 3). A floor tried after the full list finds nothing has precedent (tier 2, Bergmann et
al. 2004 and DICVOL91's advice). rietx drives with the strongest twenty from a low-angle pool
and scores on every line (WP-1039), which keeps the convention's count and changes its order.

## The search domain an indexing program starts from

Read 2026-12-22 for WP-2007, after the ruling that indexing programs count as established practice
for indexing ([generality.md](milestones/generality.md#the-rule)). DICVOL06 is the program's own input description, `dicvol.pdf`
at psi.ch/lns-diffraction/LinuxEN, checked (manual). TREOR90 is its keyword list in the CCP14 mirror
at cristal.org (`tutorial/crys/program/treor90.htm`), checked (manual).

| Setting | DICVOL06 | TREOR90 | rietx |
|---|---|---|---|
| longest cell edge | AMAX, BMAX, CMAX 25 Å (card 3) | CEM 25 Å | `DEFAULT_MAX_D_AXIS` 25 Å, on d(100) |
| largest volume | VOLMAX 2500 Å³ | VOL 2000 Å³ | the data's envelope, else 8000 Å³ |
| largest base-line index | none: it searches the cell, not the indices | 2 for orthorhombic and monoclinic (OH1 to OL3, MH1 to ML4), 4 for cubic, tetragonal and hexagonal, each with a cap on the sum | `BASE_INDEX_MAX` 2, every system |
| lines left unindexed | N_IMP, the user's, with no default stated | NIX 1, among the USE first lines, as its stop rule | `DEFAULT_N_UNINDEXED` 2 |
| match window | EPS 0.03° 2θ | fixed in sin²θ (D1, D2, SSQTL) | 3σ, with an assumed 0.05° shift inside σ, so 0.15° or more on a laboratory pattern |

Lattice symmetry read off a found cell takes a tolerance too, the obliquity of Le Page (1982).
cctbx's `iotbx.lattice_symmetry` allows 3° by default (`--delta`), checked (source). DIALS allows 2°
(`lattice_symmetry_max_delta`), checked (source). gemmi has no default, so a caller states one.
rietx sweeps 0.5° to 3°. No source for its tightest value was found.

The match window is not the same choice. rietx's assumed shift enters as a σ and is multiplied by
`k_sigma`, so its window is over twice the widest fixed one in this table (ITO15's 0.06°).

Three more programs, read 2026-12-23 for WP-2007. McMaille is its manual
(`cristal.org/McMaille/McMaille-v4.html`, "BLACK BOX MODE"), checked (manual). GSAS-II is
`GSASIIindex.py` and `GSASIIdataGUI.py:9857` at `ecf29b9f`, checked (source). TOPAS is chapter 23 of its
Technical Reference, checked (manual). GSAS-II and TOPAS both build on Coelho (2003), as rietx's `svd` does.

| Setting | McMaille 4, automatic | GSAS-II | TOPAS | rietx |
|---|---|---|---|---|
| shortest cell edge | Pmin 2 Å | 2.5 Å | `index_min_lp` 2.5 Å (2 in the keyword list) | `DEFAULT_MIN_D_AXIS` 2 Å, on d(100) |
| smallest volume | Vmin 8 Å³ | the ladder starts at 25 Å³ | not stated | `DEFAULT_MIN_VOLUME` 15 Å³ |
| largest volume | cubic no limit; trigonal, hexagonal, tetragonal 4000 Å³; orthorhombic, monoclinic 3000 Å³; triclinic 2000 Å³ | set by Nc/No | set by Nc/No | the data's envelope, else 8000 Å³ |
| lines left unindexed | NIND 3 of 20 | none; M20 is divided by 1 + their number | none; M is divided by 1 + their number | `DEFAULT_N_UNINDEXED` 2 of 20 |
| match window | columns 0.30° 2θ wide at 1.54 Å, scaled with λ | nearest line, none | nearest line; a line 0.05° away is an impurity (`index_max_th2_error`) | 3σ, as above; in `svd`'s last pass 0.05° (`IMPURITY_CUT_DEG`) |
| calculated against observed lines | none | rung ends at Nc/No > 4, skipped below 1/3 | `index_max_Nc_on_No` 5 | `NC_NO_HI` 4, `NC_NO_LO` 1/3 |
| volume step | random | ×1.1, ×1.025 in monoclinic and triclinic | `x_scaler`, 0.72 to 0.99 by system | `VOLUME_LADDER_RATIO` 1.1 |
| monoclinic β | not stated | 90-140°, random starts | not stated | 90-130°, random starts (`ANGLE_LO`, `ANGLE_HI`) |
| systems | all | the user ticks them | the user lists space groups | all seven |

DICVOL06's β limits are 90° and 125° (card 3). TREOR90 leaves its own to the user (`MONO`).
McMaille's 0.30° is the width of a column inside a score, where a line half covered earns half credit.
It is not a pass mark, so it puts no program beside rietx's assumed-shift window of 0.15° or more.

## The doublet ratio and asymmetry a peak picker holds

Surveyed 2026-11-06 for WP-2055, on whether `pick_peaks` should refine the Kα2/Kα1 ratio or
the axial apertures per pattern before fitting lines.

- GSAS-II 5.8.4, checked (source). The peak fit (`DoPeakFit`, `GSASIIpwd.py:2651`) takes the
  ratio `I(L2)/I(L1)` from the instrument parameters, at 0.5 in the default lab Cu Kα file
  (`defaultIparms.py:35`), with the axial term `SH/L` at 0.002 (`defaultIparms.py:36`).
  Both are on the list a peak fit may vary (`GSASIIpwd.py:2789-2790`), but only when their
  refine flag is set, and a file read from a GSAS instrument file arrives with every flag
  off (`GSASIIfiles.py:258-259`).
- FullProf's WinPLOTR, checked (manual): `WINPLOTR.pdf`. The radiation block takes λ1,
  λ2 and the ratio Iλ2/Iλ1, defaulting to Cu Kα at 0.5. A profile fit started from the
  automatic peak search fits **single** peaks (`JOBT = 2`) with the asymmetry at 0 and the
  positions held, refining intensities and background. A fit read from a `.PIK` file can fit
  Kα1/Kα2 pairs (`JOBT = 1`), and there the ratio is global profile parameter 1, with a refine
  flag the user sets.
- DICVOL06, checked (manual): `dicvol06.pdf`. It reads positions only, with one
  wavelength (Cu Kα1 by default) and an absolute 2θ error `EPS`, 0.02-0.03° recommended. The
  doublet is the picker's problem upstream.
- TOPAS, not read this session. An emission profile's line areas are fixed numbers unless
  given a name, by the Technical Reference's rule that only named parameters refine (§2.1,
  recorded under Sources below).

So no program surveyed refines the doublet ratio of a peak fit by default. GSAS-II and
WinPLOTR both offer it as a flag the user sets. Of the three programs read, GSAS-II alone
applies a nonzero axial term by default. rietx refines the ratio only in a Rietveld plan that
names it: the `lines_axial` stage of the `lab_bragg_brentano` and `instrument_calibrate` presets, and
of the round-robin QPA test's own plan. WP-2055 measured why the picker should not: on the 16 IUCr round-robin
patterns the fitted ratio runs from 0 to 0.462 on one tube and one diffractometer, so it is
absorbing profile shape, not measuring the tube.

## How a peak fit is solved, and when it stops

Surveyed 2026-12-26 for WP-2347, on what makes `fit_peaks` slow.

| Program | What is solved together | Solver and stop |
|---|---|---|
| GSAS-II (main, `6cce057`) | every peak in the range and the background, as one problem | MINPACK `leastsq` with analytic derivatives, `ftol` = the project's `min dM/M`, or 1e-4 where none is set (`GSASIIpwd.py`, `DoPeakFit`), checked (source) |
| WinPLOTR | from the automatic search, single peaks with positions held; from a `.PIK` file, the listed peaks | not looked for. The grouping is the WP-2055 reading of `WINPLOTR.pdf` above |
| TOPAS | every `xo_Is` peak in the range with the background | the refinement's own stop, `chi2_convergence_criteria` 0.001 over three cycles, checked (manual) for the stop; the grouping is recall |
| rietx | one group of touching lines at a time, over a fixed background | TRF at 1e-12 for 100 evaluations, then the package's bounded LM at the same stop |

rietx's stop is far tighter than any of these. It costs little, since a sound group converges in 10
to 15 evaluations. The time went to a few solves creeping towards a limit. A looser stop was not
tried, because it would move every answer and not only those.

## The error a program puts on a picked peak position

Surveyed 2026-12-26 for WP-2007, on whether σ on a picked position should carry more than counting noise.

| Program | Error on a fitted position | What indexing uses |
|---|---|---|
| GSAS-II | √(covariance diagonal × reduced χ² of the fitted range) (`GSASIIpwd.py`, `DoPeakFit`), checked (source) | no error: the nearest line |
| FullProf | σ² = χ²ᵥ(A⁻¹)ₖₖ for any adjusted parameter (manual of 2001, eq. 3.7), checked (manual). What WinPLOTR's own fit prints was not found in its guide | the indexing program's own |
| TOPAS 5 | an esd under `do_errors` (Technical Reference § 4.8), checked (manual). Its scale is not stated there | no error is read: lines are weighted by area, and one 0.05° away is an impurity |
| DICVOL06, DICVOL14 | not a fitting program | one absolute error for every line, ±0.03° for Cu Kα, scaled by λ. The user may set it line by line |
| rietx | √(covariance diagonal) × √max(χ², 1) of the fit window | 3σ, with the 2θ shift added to σ |

- Hwang & Tu (1995, Powder Diffr. 10, 148-151) give the counting part from Poisson simulation: 0.0035°, against 0.0034° over
  ten repeats. Read as an abstract.
- Louër & Boultif (2014, Powder Diffr. 29, S7-S12) take 1/2 to 1/3 of the FWHM as "a reasonable (starting) estimation" of the
  error interval for separated lines, checked (paper). It is a half-width for a search and no standard deviation.

So no program surveyed adds a systematic term to a fitted esd. The indexing programs leave it aside and state a wide
absolute window. rietx's shift term does that job.

## Machinery and the heuristics that drive it

Surveyed 2026-10-30 by the lead for issue #1224, which proposes landing machinery (what an
agent operates) before heuristics (the automatic route through it). Software engineering
calls this the separation of mechanism and policy. Read in full only where marked checked (manual).

| Source | What it does or says | Read |
|---|---|---|
| Wulf et al. (1974) Commun. ACM 17, 337, HYDRA's design principle 2 | Separating mechanism from policy "leaves the complex decisions in the hands of the person who should make them". A kernel holds mechanisms, and "policy decisions certainly are not" in it. It credits Brinch Hansen (1970) for the argument | checked (manual) (OCR of the scan) |
| Levin et al. (1975) SOSP 5, 132 | Complete separation is impractical. The scheduler keeps a parametrised policy in the kernel, so the policy outside sets its parameters | inferred from two course summaries; paper not reached |
| scikit-learn, Buitinck et al. (2013) arXiv:1309.0238, §2.1 and §4 | Every estimator parameter has a "sensible default" giving "a baseline solution", for non-experts. Every parameter is a public constructor argument. Model selection (`GridSearchCV`) is a meta-estimator built only from that public interface | checked (manual) |
| cctbx and PHENIX, Grosse-Kunstleve & Adams (2003) IUCr Comput. Comm. Newsl. 1 | "PHENIX depends on the cctbx, but not vice versa", which keeps the toolbox a reusable library. High-level refinement protocols are written in Python above it | search excerpt; page refused (403) |
| TOPAS, Coelho (2018) J. Appl. Cryst. 51, 210 | A least-squares kernel driven by an input language whose macros, `topas.inc` among them, carry the refinement recipes as text a user reads and overrides | bibliographic only; inferred from the input format |
| X Window System, via Raymond (2003) *The Art of Unix Programming* | X's designers shipped "mechanism, not policy". Users met inconsistent interfaces as a result | secondary blog quoting the book |
| Sadowski et al. (2018) ICSE-SEIP, Google's code review | Small changes get first feedback in a median under an hour, very large ones in about 5 hours; the median change is about 24 lines | secondary summaries; paper not reached |

What it adds up to. The principle has been settled since the 1970s. Two refinements matter for a
rietx rule. First, mechanism is allowed a default (scikit-learn, Levin) provided the default is
an exposed, overridable parameter; rietx's form of that condition is the audit tier, so a
default that needs no ruling (tier 1 or 2), or a required argument on an opt-in verb (a `caller`
row), can land with its machinery. Second, policy has to follow: X shows the cost of mechanism
shipped with no policy, and scikit-learn's defaults exist for the non-expert. rietx separates per
audit row, finer than cctbx's per-package split, because its thresholds sit inside machinery
modules. No test in the tree checks import direction between the two (checked (source) by grep).

## Grading the evidence behind a heuristic

Surveyed 2026-10-30 by the lead, asked whether the audit's tiers (`docs/milestones/
generality.md` § The rule) match how other fields grade the evidence behind a model choice.
None of the sources below is a Rietveld program, since none of the seven grades its own
defaults.

| Source | What it grades | Its counterpart in the tiers | Read |
|---|---|---|---|
| GRADE, Guyatt et al. (2008) BMJ 336, 924 | Quality of evidence, and separately the strength of a recommendation | The tier grades a statistic or threshold, and the judgement ground decides the action whatever its tier | abstract and summaries; that a strong recommendation may rest on weak evidence is recalled from later GRADE papers, not checked |
| Sandia PCMM, Pilch, Oberkampf & Trucano (2007) SAND2007-5948 | Four maturity levels on six elements, one of them uncertainty quantification and sensitivity analysis | No element: a consequence axis was considered and not taken (generality.md § Decisions, 2026-10-20) | Sandia's abstract; level criteria not read |
| NASA-STD-7009A (2016) | Five levels per factor, among them input pedigree, use history and results robustness | Pedigree is the tier. Use history is tier 2's program default | NASA summaries; the handbook's level criteria not read |
| Sculley et al. (2015) NeurIPS 28 | Names fixed thresholds and configuration as hidden debt | The reason the table exists | secondary summaries |
| Simmons, Nelson & Simonsohn (2011); Steegen et al. (2016) | Each analysis choice is a degree of freedom; a multiverse analysis reports the answer across every reasonable choice | The three-family ground with its stated failing case; no multiverse | secondary summaries |

Measured on the tree at 44de0f62a: 1266 rows; 871 `unaudited` under the shrink-only baseline,
149 tier 1, 41 tier 2, 142 tier 3, 44 `invariant`, 19 `caller`. Of the 41 tier-2 rows, 40 cite
a dated source and one (`StageResult.window_area_tol`) rests on program defaults alone. All 142
tier-3 rows carry an `approved` date. That date is not tied to the row's value: a value retuned
under the same tier keeps it, and `tests/audit_delta.py` prints the change for the judge
without failing on it.

## A number beside a suggestion

Surveyed 2026-12-24. The question: when a tool advises a next step, what does it put beside the
advice, and how is the list ordered?

| Tool | Beside the advice | Order | Source |
|---|---|---|---|
| GSAS-II, "Parameter Impact" (Toby 2024), the closest match, since it says what to refine next | the signed derivative of χ² for each parameter, and whether it varies. No confidence. A row that is zero, or whose two derivatives disagree in sign, is left out. The paper warns that "not all of these parameters are appropriate to vary": an instrumental width ranked above the sample width that was the right one | largest derivative first | checked (source and manual): `GSASIIdataGUI.py`, `OnDerivCalc`; *J. Appl. Cryst.* 57, 175-180 § 4 |
| checkCIF / PLATON | a level, A, B, C or G, and no figure for how sure it is. "ALERTS are not necessarily errors" | by level (recall) | checked (manual): Spek (2020) *Acta Cryst.* E76, 1-11 |
| CmdStan `diagnose` | the measured statistic and its threshold ("E-BFMI, 0.06, is below the nominal threshold of 0.30"), then what to try | a fixed order of checks | checked (manual): `stan-dev/docs`, `diagnose_utility.qmd` |
| rustc | a category on each fix (`MachineApplicable`, `MaybeIncorrect`, `HasPlaceholders`, `Unspecified`), defined by what a tool may do with it | none | checked (source and manual): `rustc_lint_defs/src/lib.rs`, `rustc-dev-guide` |
| SARIF 2.1.0 | an optional `rank`, 0 to 100 | the consumer's | search excerpt |
| Rongzai (arXiv 2605.13911), DiffractGPT (arXiv 2607.08890), AgentBuild and AutoXRD, agents that refine | no confidence beside a refinement step | none | checked (manual): text search of the four papers |
| HighScore, TOPAS, MAUD, RIETAN-FP | no advice on the next step that carries a confidence | none | recall |

**Readers of such a number.** In two experiments of 126 people each, most did not notice that a
confidence was miscalibrated. They relied too much on an overconfident adviser and too little on an
underconfident one, and telling them did not improve their decisions (Li et al., arXiv 2402.07632,
abstract and introduction read). Eight people interviewed read one percentage in different ways: the
chance that the answer is right, the share of it that is right, or proof that it had been checked
(arXiv 2610.32883 § 3.2, read). One search found no study of a language model reading an uncalibrated
score from a tool.

**What practice adds up to.** Advice carries a category, or the measured statistic with its threshold.
The list is ordered by severity or by expected effect. No refinement program read puts a confidence
number beside a suggestion.

## The tier-2 rows resting on a program default

| Row | Programs that agree | Dissent |
|---|---|---|
| `Source:dispersion` (f′, f″ on for X-rays) | all seven (BGMN through the `.ano` table its default `LAMBDA=CU` names; other line files drop it silently) | none |
| `mode` rows (Rietveld) | GSAS-II, MAUD, EasyDiffraction, BGMN (Le Bail only with no atoms); FullProf, RIETAN-FP and TOPAS make the user state it | none |
| `two_theta_limits` rows (the full range) | GSAS-II, FullProf, RIETAN-FP, MAUD, EasyDiffraction; BGMN takes the instrument function's range; TOPAS's default is not stated (its `start_X`, `finish_X` are optional) | none |
| `refine:solver` (Marquardt-damped) | GSAS-II, TOPAS, RIETAN-FP, MAUD, EasyDiffraction, BGMN (regularised Gauss-Newton) | FullProf: Gauss-Newton with relaxation factors, undamped |
| `_TCH_ETA`, `_TCH_GAMMA` | GSAS-II, FullProf, RIETAN-FP, EasyDiffraction, TOPAS (whose §7.2 prints the cubic η term as 0.1116, likely a misprint of 0.11116) | none; MAUD and BGMN do not use TCH |
| `auto_background:seed` (not from the data) | all seven start from zero, a constant or the user's numbers | none |
| `BRINDLEY_MU_R_FENCE` | the citation; FullProf prints the same classes as text | not asked of the others |
| `FULLPROF_ORIGIN_CHOICE` (a bare symbol with two origins read as origin 2) | FullProf 8.20's manual, the note after the `.pcr` space-group line: "By default the program uses the setting with the inversion centre at the origin" | GSAS-II reads a bare symbol as origin 2 too; the others not checked |
| `GSAS2_INSTPRM_CONVENTION_ASSUMED`, `RECIPE_CONVENTION_ASSUMED` (SH/L split evenly into S/L and H/L) | GSAS-II 5.8.4 evaluates exactly that split (`pypowder.for:146` passes SPH/2 for both; its `.prm` exporter does the same) | the others not checked |
| a `.prm`, or a `.instprm` with no Diff-type, read as an unstated geometry (ruled 2026-12-22, WP-2006) | none: GSAS-II 5.8.4 picks by wavelength count, one Debye-Scherrer and a doublet Bragg-Brentano (`GSASIIfiles.py:252-261`, `:418-420`) | the others not checked; a Kα1-only flat-plate instrument is the case it reads wrong |
| `GSAS_PRM_PROFILE_SET_DEFAULTED` (set 1 of several) | GSAS-II 5.8.4's `.prm` importer reads set 1 only (`GSASIIfiles.py:274-278`) | the others not checked |
| `PATTERN_X_AXIS_ASSUMED` (an unlabelled x column read as 2θ) | GSAS-II 5.8.4's xye, Rigaku and PANalytical importers, with no label check | FullProf and TOPAS not checked |
| `RAS_ATTENUATOR_PRESENT` (the attenuator column read as stored, not applied) | GSAS-II 5.8.4's Rigaku importer | the convention is not measured: every obtainable `.ras` holds the column constant |
| `_PRM_CUTOFF` (0.001) | the value GSAS-II 5.8.4's `.prm` exporter writes (`G2export_pwdr.py:44`) | none |

GSAS-II 5.8.4's CW `.prm` importer compares a string with an int (`v1[0] == 3`, `GSASIIfiles.py:269` and `:279`), so it never reads LX, LY or SH/L from PRCF12 and always takes 0, 0 and 0.002 (found by WP-2006's generality judge, 2026-11-17).

## Dropping candidates in a search race

Surveyed 2026-10-31 by the lead, for #1262's assignment race (WP-1997): when may a search over
several discrete configurations stop running one, if dropping the right one makes the answer
wrong? Hyperparameter search and algorithm configuration answer this. All from recall; no
source was opened, so every row is inferred. The lead's reading of AutoML practice ends
around early 2026.

| Source | What it does | Fit to the race |
|---|---|---|
| Successive halving, Karnin et al. (2013) ICML; Jamieson & Talwalkar (2016) AISTATS | Run every configuration on a small budget, keep the better half, double the budget, repeat. Fixed budget: it drops half whatever the margin | What #1262 ships. Right when the short-budget ranking predicts the final one |
| Hyperband, Li et al. (2018) JMLR 18, 185 | Runs halving at several levels of aggressiveness, one bracket dropping nothing | Bounds the cost of a misleading early ranking to a constant factor of budget. Hedges rather than tests |
| Hoeffding races, Maron & Moore (1994) NeurIPS 6 | Drops a configuration once a confidence bound puts it worse than the leader | Fixed confidence: the form an all-or-nothing loss asks for |
| F-Race, Birattari et al. (2002) GECCO; irace, López-Ibáñez et al. (2016) Oper. Res. Perspect. 3, 43 | Racing with a Friedman test across instances or seeds, from algorithm configuration | The closest field. Needs a run-to-run spread, so several seeds per configuration |
| LUCB, Kalyanakrishnan et al. (2012) ICML | Fixed-confidence best-arm identification with a sample bound | The bandit statement of the same problem |
| SMAC3's intensification, Lindauer et al. (2022) JMLR 23, 54 | Re-runs a challenger against the incumbent on more seeds before rejecting it | A library form of racing |
| Optuna `SuccessiveHalvingPruner`, `HyperbandPruner` | Library implementations of the two halving rows above | Same algorithm as #1262; a dependency would hold the race's state outside the byte-identical checkpoint |
| TPE, Bergstra et al. (2011) NeurIPS 24 (Optuna's and Hyperopt's default sampler) | Models where good results came from to choose the next configuration to try | Not this problem: the assignments are few (six for NAC) and all are tried. Nor the inner search, where many coordinates and cheap evaluations favour annealing, as in DASH, FOX and TOPAS |

What it adds up to. Halving is established practice under a fixed budget. Under an all-or-nothing
loss, practice is racing: drop only past the measured noise. Ruled 2026-10-31 (WP-1997): halving
ships, and racing is the next solver PR's first task.

## Correlations against a parameter the data does not determine

Read 2026-11-01 for WP-2050. When the normal matrix carries a direction the data does not
move, how does a program report the correlations of the parameters in it? rietx kept such a
direction at an eigenvalue rounding set, and its correlation guard then reported pairs
against the direction's members, or not, as a 1e-14 change to a start value moved them.

| Program | What it does | Mark |
|---|---|---|
| GSAS-II 5.8.4 | Scales the Hessian to unit diagonal, then takes a pseudo-inverse that zeroes every singular value under `SVDtol` × the largest (`GSASIImath.setHcorr`, `GSASIImath.py:131-148`; `pinv`, `:64`). The default is 1e-6 (`GSASIIobj.py:20`; the GUI allows 1e-9 to 0.01, `GSASIIdataGUI.py:8261`). Correlations come off that truncated inverse. Pairs above `max(0.95, 0.99 × the largest)` are listed, or above `min(0.99, …)` once a singular value was zeroed (`GSASIImath.py:143-147`). The count of zeroed values is reported as "soft (SVD) Hessian singularities", with the parameters most involved (`setSVDwarn`, `GSASIImath.py:150-162`; `GSASIIstrMain.ReportProblems`, `:54-139`) | checked (source) |
| TOPAS v9 | Errors and the correlation matrix (`C_matrix_normalized`) come from an SVD by default; `use_LU_for_errors` switches to LU, which "results in very large errors" for fully correlated intensities (Technical Reference §5.10, "Errors - SVD and bootstrap errors"). The SVD cut is not stated. Nothing in the reference suppresses or flags a correlation against an undetermined parameter | checked (manual); cut not stated |
| FullProf 8.20 | Writes the correlation matrix on request (`Mat=1`, manual "Common flags"). The manual advises refining separately any pair above about 50 % (p. 14). No treatment of a singular direction beyond advice to start with the scale alone (Trouble shooting) | checked (manual) |
| RIETAN-FP, BGMN, MAUD, EasyDiffraction | not checked | |

**The practice.** The two programs whose solve is documented take the correlations off a
pseudo-inverse truncated at a relative cut, so a direction below the cut contributes nothing
to any ρ. GSAS-II's cut, 1e-6 on the eigenvalues of the unit-diagonal normal matrix, is a
user setting with no stated derivation. No program found reports a correlation as
undetermined. rietx takes GSAS-II's mechanism at a cut derived from its own Jacobian's
accuracy (`statistics.resolved_correlation`): GSAS-II's 1e-6 would also have removed
brucite's zero-shift/displacement direction at 1.4e-10, whose correlations hold to 2e-5.

## How many findings several tangled parameters make

Read 2026-12-28 for WP-1460. When n refined parameters are all strongly correlated with each
other, does a program list n(n−1)/2 pairs, or say once that the n belong together? rietx
listed pairs, up to 832 on one pattern.

| Source | What it does | Mark |
|---|---|---|
| GSAS-II | Lists pairs above a cut that follows the largest correlation, `max(0.95, 0.99 × the largest)`. Beside them it gives the count of discarded directions and the parameters most involved (`setHcorr`, `setSVDwarn`; the row above) | checked (source) |
| TOPAS, FullProf | Print the matrix, on request (the rows above). No list and no group | checked (manuals) |
| SAS `PROC REG`, option `COLLIN`; Belsley, Kuh & Welsch (1980) | Goes by direction. A direction with a condition index of 30 or more is a dependency, and the variables with more than half their variance on it are its members | checked (SAS/STAT guide); the book not read |
| `collin` in R's FME; Brun, Reichert & Künsch (2001) Water Resour. Res. 37, 1015 | Goes by set. One collinearity index per set of parameters, and a set above about 20 is not identifiable together | checked (package manual); the paper not read |
| caret's `findCorrelation`; scikit-learn's multicollinearity example | Goes by set, from the correlations. caret drops members one at a time until no pair is above the cut. scikit-learn's example clusters the features and keeps one from each cluster | checked (documentation) |

**The practice.** No diffraction program read here groups. Statistics does, by direction or by
set. rietx takes the set: the pairs above its guard, joined where they share a parameter
(WP-1460). Measured there on the comparison standards and ten test files, Belsley's rule left 42 of 980
pairs named by no row, and named 90 members that are in no pair. A set makes no claim
about how many directions it holds, so the row gives its lowest |ρ| beside its highest. The
way out is caret's, one member at a time: fix one, refit, look again.

## The esd of a parameter on a direction the data does not determine

Read 2026-11-18 for WP-2028 (PR #1668's open question). Several parameters can trade along a
direction that leaves χ² unchanged. The Gaussian width is one case: Γ_G² = W + size/cos²θ +
strain·tan²θ, and 1/cos²θ = 1 + tan²θ. Should each such parameter still get a finite esd from
the directions the data did measure, or none? rietx keeps the finite esd and warns with
`COVARIANCE_DIRECTION_DISCARDED` (WP-1535). That esd is at least √2 short by construction,
and WP-2028 measured one 140× short. Which esd a fit gets is itself set by
rounding. On that width triple the smallest eigenvalue sat at 2.2e-16 to 1.6e-15 of the largest,
against a cut of 1e-15. A cut direction read ± 3.9e-7 on W, and a kept one ± 5.5 (WP-2028).

| Source | What it does | Mark |
|---|---|---|
| GSAS-II 5.8.4 | A column with a zero diagonal is a "hard" singularity. The parameter is dropped from the refinement and reported as "Parameter(s) dropped" (`GSASIImath.HessianLSQ`, `:264-266`; `GSASIIstrMain.ReportProblems`, `:54-139`). A combination direction is "soft". The Hessian is scaled to unit diagonal and inverted by an SVD that zeroes every singular value under 1e-6 of the largest (`setHcorr`, `GSASIImath.py:131-148`). Every parameter keeps the finite esd that inverse gives. The count of zeroed values and the parameters most involved are reported as "soft (SVD) Hessian singularities" (`setSVDwarn`, `:150-162`) | checked (source) |
| TOPAS 5 and v9 | `do_errors` gives errors and `C_matrix_normalized` from the A matrix (TOPAS 5 Technical Reference §3.7). v9 takes them from an SVD by default (§5.10); its cut is not stated. `bootstrap_errors` refits resampled data and quotes the spread of the refined values (TOPAS 5 Technical Reference, keyword `bootstrap_errors`; Efron & Tibshirani 1986). Nothing marks an esd as undetermined | checked (manuals) |
| FullProf | A singular matrix stops the run. The manual advises starting from the scale factors alone and refining separately any pair correlated above about 50 % (FullProf manual, Trouble shooting and p. 14) | checked (manual) |
| Prince (2004), *Mathematical Techniques in Crystallography and Materials Science*, § Correlation | An exactly singular Hessian "has no inverse". A variance computed while leaving out variables correlated with the one of interest is too small, and "the apparent precision will be illusory". The book's remedy is a constraint that removes the indeterminacy (§ Constraints, p. 127) | checked (text) |
| Linear-models theory (Searle 1971, *Linear Models*, p. 169; summarised in the SAS/STAT guide, "Finding the Least Squares Estimators") | In a rank-deficient model a parameter that is not estimable has no unique estimate. A generalized inverse gives one solution of infinitely many, and a variance built from it depends on which inverse was taken. Standard errors are quoted for estimable combinations only, which no choice of inverse moves | checked (secondary) |
| R `lm` | A pivoted QR drops each column that depends on the earlier ones. Its coefficient and standard error print as `NA`, "not defined because of singularities", and the others are conditional on it being zero (R-help, Ripley 2008; `?alias`) | checked (secondary) |
| SAS PROC GLM | Estimates from a generalized inverse are flagged "B", "not uniquely estimable". A coefficient set to zero by the inverse shows a missing standard error (SAS usage note 22585; SAS/IML blog 2018-11-28) | checked (secondary) |
| scipy 1.18.1 `curve_fit` | No treatment. On y = (a + b)x + c, the same data from two starts gave a and b esds of 5.0e6 and 9.1e6 (`lm`), or 4.3e4 and 1.5e5 (`trf`), with c's esd near 6.4e-3 in all four fits and no warning (run 2026-11-18) | measured |
| SHELXL, Jana, MAUD, BGMN, RIETAN-FP | not checked | |

**The practice.** Statistics is settled: a parameter the data cannot estimate has no standard
error, and software that meets one prints none (R, SAS). Both then quote the other parameters
conditional on a stated choice: R fixes the later column at zero. The crystallographic textbook
agrees and asks for a constraint. The two crystallographic programs that report errors through
a singular matrix (GSAS-II, TOPAS) do what rietx does today. They quote the finite esd of a
truncated SVD, and GSAS-II adds a warning naming the parameters. GSAS-II drops a parameter only
when its own column has no gradient. A truncated SVD is an unstated constraint: the minimum-norm
solution in the units the matrix was scaled to. So its esd is conditional on a choice nobody
made, and it changes with the scaling.

## Stephens anisotropic strain: the width's shape and its clamp

Collected 2026-11-02 for WP-1467 from three sources. Stephens' paper was read by the lead. GSAS-II
5.8.4's source was read by the lead. The TOPAS macros were read by the 2026-09-25 review behind the
WP, and that reading was not repeated. Stephens (1999, eq. 6) splits the anisotropic width
Γ_A with a mixing parameter ζ. (1−ζ)·Γ_A joins the Gaussian width in quadrature, and ζ·Γ_A
joins the Lorentzian one. His two examples refined ζ to 0.404 and 0.558, and holding his
first at ζ = 0 raised Rwp from 8.22 % to 10.81 % (his Table 2).

| Program | Gaussian/Lorentzian split | σ²(M) < 0 |
|---|---|---|
| rietx | none: Λ is wholly Lorentzian (ζ = 1) | clamped to zero width; the default LM driver holds σ² ≥ 0, and `STEPHENS_STRAIN_NOT_POSITIVE` reports the clamped intensity share under TRF |
| GSAS-II 5.8.4 | `Mustrain;mx`, Stephens' form: γ += Mγ·mx, σ² += (Mγ·(1−mx))² (`GSASIIstrMath.py:3330-3331`; checked (source)) | no clamp at the width: `np.sqrt(Sum)` (`GSASIIstrMath.py:3265`; checked (source)); what follows a negative sum was not traced |
| TOPAS (shipped macros) | `eta`: `gauss_fwhm = 1.8/π·pp·(1−eta)·Tan(Th)`, `lor_fwhm = 1.8/π·pp·eta·Tan(Th)` | `Sqrt(Max(mhkl, 0))`, the same clamp, reported nowhere; `Stephens_tetragonal` takes `Abs()` first, folding a negative σ² back into a positive width (TOPAS wiki, read 2026-09-25 by the review) |

How directional broadening is recognised (added 2026-12-24 for WP-2004): Stephens fits
single peaks one at a time and plots their widths against 2θ, where families of directions separate
(his Fig. 1; p. 1 recommends the Williamson-Hall plot for it), then refines the block and compares its
widths with the single-peak ones (his Fig. 2). He starts the coefficients from those single peaks
(p. 4). A width per peak needs peaks that stand alone, and he had them on a synchrotron pattern. rietx reads whole patterns
of overlapped peaks, so its report compares fits of the pattern and not a list of widths. No program
that screens for directional strain by itself was found; the other programs were not searched for one.

So no program reports a fit that leaned on the clamp, and a TOPAS Stephens fit carries no
evidence that σ²(M) stayed positive. A protocol that refines ζ cannot be mirrored in rietx
(WP-0503's fence).

### σ²(M) < 0 in every program, and whether any holds it (WP-2317)

Extended 2026-11-30 for WP-2317 (practice research). The question was what each program
does when the Stephens sum σ²(M) = Σ S_HKL h^H k^K l^L goes negative at a reflection, and
whether any program holds it non-negative during refinement. GSAS-II was read and run.
FullProf was read and run. TOPAS's Technical Reference and wiki, the BGMN and RIETAN-FP
manuals, MAUD's source and Stephens (1999) were read.

| Program | What happens at σ²(M) < 0 | Constrains, reports or fails | Source | How settled |
|---|---|---|---|---|
| rietx | the width clamps to zero; the default LM driver holds σ²(M) ≥ 0 at every reflection as a linear inequality | constrains by default; `STEPHENS_STRAIN_NOT_POSITIVE` reports the clamped intensity share when the final coefficients sit outside the cone (under `solver="trf"`) | `least_squares.strain_cone_inequalities`, `optimize.lm` | checked (source) |
| GSAS-II 5.8.4 | `np.sqrt(Sum)` returns NaN (`GSASIIstrMath.py:3265`). NaN then passes through `max(0.001, …)`, which returns 0.001 because a comparison with NaN is false (`:3901`, `:3903`). So the reflection's whole Gaussian and Lorentzian width, the instrument's included, falls to the 0.001 floor: a spike. The derivative carries Mγ/Sum, which is NaN (`:3406-3408`), so every Mustrain column holds NaN | fails. The SVD inversion of the normal matrix fails three times and the cycle gives up: "ouch #2 … giving up", "Refinement failed: SVD inversion failure" (`GSASIImath.py:281-296`). It neither constrains nor reports the sign. Its mustrain surface plot floors the sum at 0.01 for display only (`GSASIIplot.py:3751`, `GSASIIspc.py:3336`) | source above; PbSO₄ X-ray tutorial data (`tests/testinp`), Pnma, generalized mustrain | checked (source) and ran. On PbSO₄, one weak reflection (6 4 0) below zero moved Rwp by 0.003 % (34.484 against 34.487), yet a refinement started there failed outright. Moving S220 by 0.6 % of its value to the positive side converged (Rwp 22.39). A step that leaves only weak reflections negative is accepted on χ², and the next cycle fails (inferred from the same code path) |
| GSAS-II developers (mailing list) | a negative S220 coefficient (one term, not the sum) | advice: "perhaps improbable"; fix it at zero or about 1, or restart from a small positive value, because least squares "will push a too large initial value negative … and then not be able to return it" (R. B. Von Dreele, gsas-ii list, 1 Nov 2022, mailman.aps.anl.gov/pipermail/gsas-ii/2022/000528.html) | list post | checked (manual) |
| FullProf 8.20 | the Gaussian strain term enters H_G² as (1−ξ)²·D²_ST with D²_ST ∝ σ²(M)/M², linear in σ², so a negative σ² **subtracts** from the instrument's Gaussian variance with no clamp (manual p. 21). On the shipped `cuf1k.pcr` with S_220 set from −1.74 to −8, the .mic file gives (1 1 0) an observed Gaussian FWHM of 0.4809° against an instrumental 0.4912°, narrower than the resolution. What the Lorentzian ξ·D_ST does at σ² < 0 was not determined | reports, coarsely: each cycle prints "W A R N I N G: negative GAUSSIAN FWHM somewhere in pattern" and "The program continue…", only once the *total* H_G² goes negative. The .mic header blames the IRF for negative HG² or HL. A refinement started there "converged" in 5 cycles with S_220 moved by 1e-6 and Rwp 31.4 %, against 7.15 % from the shipped values. Its older formulations (`Str`=1,3 and Strain-Models 8, 10, 11) refine σ's and correlations, with corr = sin(P) holding each in [−1, 1] (pp. 29-30). That bounds each pair, which is necessary for a positive covariance and not sufficient. The Stephens S_HKL notation (`Str`=1, Strain-Model ≠ 0; p. 22, pcr p. 119) has no such bound | manual pp. 21-22, 29-30, 110, 119; runs | checked (manual) and ran. The shipped values themselves are positive on the whole sphere (minimum 0.137 over 2·10⁶ directions) |
| TOPAS (Technical Reference V9) | no Stephens model and no mention of Stephens in the reference (grep). Its anisotropic examples bound each scalar coefficient with `min`/`max` (§20.17.2). For a tensor it does offer `ADPs_Keep_PD`, a macro that keeps an ADP matrix positive definite through eigenvalue-derived limits ("this can stabilize refinement", `adps` entry) | nothing for strain | TR V9, `adps` keyword and §20.17.2 | checked (manual) |
| TOPAS wiki Stephens macros | `Sqrt(Max(mhkl, 0))`: a clamp to zero width, as rietx. `Stephens_tetragonal` wraps the sum in `Abs()` first. The S terms carry no bounds, and the worked example's s202 is negative. The page credits Stephens, Dinnebier and Leineweber | clamps silently; reports nothing | topas.awh.durham.ac.uk/doku.php?id=stephens_peakshape | checked (manual), re-read 2026-11-30; confirms the 2026-09-25 reading |
| TOPAS on the user's large-cell capillary case | a contributor's six TOPAS fits: the refined quartic was negative along some directions in 5 of 6 | none | WP-2317 handover, 2026-11-30 | ran (by the contributor) |
| MAUD 3.07 (Popa microstrain, `SizeStrainSymPopa`) | each coefficient enters as p·\|p\| (its signed square), and the width is √\|Σ\| | folds the sign like TOPAS's `Abs()`; reports nothing | luttero/maud v3.07, `src/it/unitn/ing/rista/diffr/sizestrain/SizeStrainSymPopa.java`, `getMicrostrain` (~line 336-347) | checked (source); described, not copied |
| BGMN 4.2.23 | second-rank anisotropy (`B1=ANISO`, `k2=ANISO`): "a positively definite symmetrical matrix is introduced", and the widths come from the *square* of that matrix, so positive by construction. Fourth-rank `k2=ANISO4` (the Stephens-like tensor) states no such guarantee. `ANISO…^upperlimit` adds an upper bound | constrains the second-rank form by parameterisation; ANISO4 not stated | BGMN manual (2005), PDF p. 40 and p. 101 | checked (manual) |
| RIETAN-FP 3.12 | Γ_a = (Σ S_HKL h^H k^K l^L)^½ (eq. 3.74), Appendix C per Laue class. No statement on a negative sum | not stated | manual pp. 34-35, 207 | checked (manual); not run |
| Stephens (1999) | derives σ²(M) as Σ C_ij ∂M/∂α_i ∂M/∂α_j from a covariance matrix C (eq. 2), non-negative by construction. Refining the 15 grouped S_HKL directly (eq. 3) drops that guarantee, and the paper states no positivity requirement and proposes no enforcement. Its Table 2 values are all ≥ 0 (S121 = 0 ± 1·10⁻⁸) | none | J. Appl. Cryst. 32, 281-289, pp. 282-285 (PDF pp. 2-5) | checked (paper, via paper-reader) |

**The practice.** No program holds σ²(M) ≥ 0 during a refinement. TOPAS's macros and MAUD
clamp or fold the sign silently. FullProf lets a negative variance narrow a peak below the
instrument, and warns only when the total Gaussian width goes negative. GSAS-II neither
clamps nor warns: its refinement fails with an SVD error once any in-range reflection's sum
is negative, so a GSAS-II fit never ends with a negative sum. Where a program does guarantee
positivity, it does so by parameterising the tensor (BGMN's squared second-rank matrix,
FullProf's correlation angles, TOPAS's `ADPs_Keep_PD` for ADPs), never for the fourth-rank
Stephens form. rietx's constrained step is its own. No program reports how much of a fit
leaned on the clamp.

Leineweber, A. (2011), "Understanding anisotropic microstrain broadening in Rietveld
refinement", Z. Kristallogr. 226, 905-923 (doi 10.1524/zkri.2011.1413), read from the PDF's
text layer, the p. 912 bounds passage from the page image. Pages are journal pages.

| Question | What the paper says | Page | How it bears on "off by default, opt-in, reported" |
|---|---|---|---|
| Is σ² < 0 physical? | No. The Stephens sum stands for a 6×6 covariance matrix of the metric quantities, whose correlations "must hold" −1 ≤ corr ≤ 1 (eq. 20). In the Cartesian form: "The values of the E_ijpq and the Z_ijpq parameters in Eq. (38) are bounded. It must hold that E1111, E1212 ≥ 0, since these parameters are variances. Moreover, −½E1111 ≤ E1122 ≤ E1111 is required by Eq. (28) and the requirement that the ⟨(Δε_hkl)²⟩ ≥ 0. The latter statement is equivalent with the statement that the covariance matrix is positive semidefinite." For cubic this gives Z1111 ≥ 0 and Z1122 ≥ −⅙Z1111; for hexagonal a lower limit Z1133 ≥ −⅓√(Z1111·Z3333) | 908, 912 (cropped), 912-913 | A fit with σ² < 0 at some hkl describes no strain distribution. Its S_HKL are fitting coefficients, not variances. This supports the diagnostic's "do not report the S_HKL as measured" and withholding derived strain for that phase |
| Is σ² = 0 physical? | Yes, as a boundary. Fully anti-correlated strains give "a characteristic cone-shaped node in the tensor surface … on which the strains along the e1–e2 and e3 directions fully compensate each other". The cubic extremes give "zero-microstrain broadening for h00 reflections" or for hhh | 912-913 | A width clamped to exactly zero along a cone of directions can be real. Only the region below zero is unphysical. So the guard's one-sided test (zero on the cone, not outside it) matches the paper |
| Does a sign check on S_HKL capture all of it? | Not stated as such. The paper says the 21 covariances cannot all be recovered from the widths: "an increase in e.g. ⟨Δ200Δ020⟩ can be compensated by a decrease in ⟨Δ110Δ110⟩", so the 21 terms are replaced by the 15 S_HKL | 909 | Inference, not the paper's: a non-negative ternary quartic is a sum of squares of quadratics (Hilbert 1888), so σ² ≥ 0 in every direction is the whole admissibility condition on the 15 S_HKL. rietx checks it at reflections in range only, which is weaker. Not checked against a source here |
| Constrain, clamp or check afterwards? | No recommendation to constrain during refinement, no penalty, no clamp. The paper frames the bounds as tools for interpreting refined values: "Irrespective of whether the S_HKL or Z_ijpq parameters have been determined in the course of a Rietveld refinement … the first desire may be to inspect these refined parameters by some means", by "consideration of the properties of the covariance matrix/tensor in general", and by plotting the tensor surface. Its own worked example checks after the fit: "The fitted parameters were successfully tested for compatibility with univariateness" | 911, 920 | Consistent with "off by default, report afterwards". The paper treats admissibility as something the analyst tests on the result when strain values are wanted. It offers no evidence for or against holding it during the fit |
| Abs() on the width | For the spherical-harmonic form, which expands ⟨(Δε)²⟩^½ (the standard deviation, eq. 44), "the 2nd-order polynomial changes its sign so that the absolute of Eq. (44) has to be considered" | 914 | The paper licenses an absolute value on the *standard deviation*, where the sign is a convention. It does not license an absolute value on the *variance*. TOPAS's `Stephens_tetragonal` `Abs()` on the quartic sum (row above) therefore has no support here. A clamp to zero (rietx, TOPAS's `Max(mhkl,0)`) is the milder of the two |
| What programs do | "Most Rietveld programs (e.g. GSAS, JANA 2000 and FullProf) have built-in (not modifiable by the user) options … Preferentially the S_HKL parametrisation is employed … Note, however, some deviation in 'prefactors'". TOPAS takes a user-defined model. Nothing on how any program handles σ² < 0. "For details on the actual numerical meaning of the refined parameters … the user is referred to the manuals of the employed software." It notes published tensor-surface plots made "with unreasonable scales" by the software used | 915-916, 911 | Adds nothing to the program survey above. The survey's finding that no program holds the cone stands |

**Leineweber's verdict.** The paper does not change the picture. It states plainly that σ²(hkl) ≥ 0 is
required for the S_HKL to be a variance (p. 912), so a fit leaning on the clamp yields
coefficients that are not strain values. It recommends no enforcement during refinement and
treats admissibility as a check on the refined result (pp. 911, 920). That fits "off by
default, reported, opt-in for strain values". It argues for keeping the report and for
withholding derived strain when the report fires.

Not read: Popa (1998), Popa & Balzar (2002), Scardi & Leoni (2002) and
Rodríguez-Carvajal, Fernández-Díaz & Martínez (1991). FullProf's Lorentzian branch at σ² < 0
was not traced (closed code). RIETAN-FP was not run. Jana was not checked.

**What rietx measured when it tried practice's default** (WP-2317, 2026-11-30). The
maintainer ruled the cone off by default, behind a measurement gate. With the cone rows
removed and nothing else changed, two of the test suite's Stephens fits came out worse: on
the acridine IX known-answer pattern (simulated, so χ²_red 1 is reachable) χ²_red went from
0.99 to 1.19, and the regular-hexagon arm on the same pattern from 1.89 to 6.57. In the
hexagon arm the Biso stage ended `exhausted_fp64` (no step could lower the cost in fp64),
where with the cone held it had converged on the shift test. The guard fired on both. The
isotropic corundum control stays inside the cone when the cone is held, and left it
without. So the cone stays on by default. The evidence and the large-cell timings are in
WP-2317's handover entry of that date.

### The same maths in other fields (WP-2317)

Collected 2026-12-01 for WP-2317's cone task, after the cone was kept on and its fits
were found to crawl near the cone's face. The question was what other fields do with a
least-squares fit whose parameters must keep a form non-negative. Each citation was
checked against its abstract, publisher page, documentation or source, except where the
row says otherwise. The problem has three features, and each has its own literature.

1. **The data see the square root of the constrained quantity.** Λ ∝ √σ²(M), so the
   width's slope in S_HKL is 1/(2√σ²), unbounded at the face. A Gauss-Newton model is
   poor exactly where the optimum sits.
2. **The constraint is a continuum, held at a sample.** σ² ≥ 0 must hold in every
   direction; rietx holds it at the reflections in range (about 1 040 rows on the
   large-cell case). That is an outer polyhedral approximation of a curved cone.
3. **The optimum often sits on the boundary.** Both large-cell 41° fits and brucite end
   on the cone's edge.

| Feature | Practice | Field and source | Bearing on rietx | How settled |
|---|---|---|---|---|
| 1 | Stop each step short of a constraint | Interior-point NLP: Ipopt, `tau = max(tau_min, 1 − mu)` with `tau_min` 0.99 (Wächter & Biegler 2006; the formula read in Ipopt's source, `IpMonotoneMuUpdate.cpp`). SciPy `least_squares` TRF after Coleman & Li (1996): `theta = max(0.995, 1 − ‖g‖)` (`_lsq/trf.py`) | Keeps iterates off the cusp. Iterates then reach the face only asymptotically, which is why TRF cannot land a value on its bound | checked (source) |
| 1 | A positive floor, not zero | rietx: the Gaussian width holds Γ_G² ≥ 1e-8 deg² (`caglioti._MIN_GAMMA_G2`) as an LM `LinearInequality` | The same √-of-a-linear-form law. The Stephens rows hold σ² ≥ 0 instead. A floor bounds the slope at 1/(2√ε) and keeps LM's landing exactly on a limit | checked (source) |
| 1 | Smooth the kink and shrink the smoothing | Nonsmooth optimisation: Chen (2012) | Changes the model by the smoothing width and costs extra solves. The √(x² + μ²) form is recall, not checked in the paper | checked (abstract) |
| 1 | Bound the parameter on the scale where the boundary is regular | Mixed models: lme4 bounds its Cholesky factor's diagonal at zero to allow singular fits, and says fits on nlme's unconstrained log-Cholesky scale (Pinheiro & Bates 1996) give convergence warnings as the optimiser chases a flat surface (Bates et al. 2015) | A partial analogy only. lme4's data see the variance, smooth in the factor. rietx's data see the width, which is the factor itself, so a one-sided bound is regular along one binding direction and is no general form | checked (paper) |
| 2 | Discretisation, exchange or local reduction | Semi-infinite programming: Hettich & Kortanek (1993); López & Still (2007) | rietx's rows are the discretisation method. Exchange or local reduction holds a few rows at the true minimising directions, which move smoothly with S. Hettich & Kortanek's abstract names discretisation and local reduction only | checked (abstract) |
| 2 | The exact cone in closed form | Copositive matrices: a symmetric 3×3 A is copositive iff every a_ii ≥ 0, every ā_ij = a_ij + √(a_ii·a_jj) ≥ 0, and √(a11a22a33) + a12√a33 + a13√a22 + a23√a11 + √(2ā12ā13ā23) ≥ 0 (Chang & Sederberg 1994, read via Hiriart-Urruty & Seeger 2010, Prop. 2.2; Hadeler 1983 gives a variant) | In m-3m, m-3, 4/mmm and mmm every allowed monomial (`stephens_basis`) has even exponents. So σ² = xᵀAx with x = (h², k², l²) ≥ 0, and σ² ≥ 0 in every direction is exactly "A is copositive". In 6/m and 6/mmm the basis is u², u·l², l⁴ with u = h² + hk + k² ≥ 0, a 2×2 copositive form. The cubic and hexagonal limits Leineweber quotes (p. 913) are this test's special cases | measured: the criterion agreed with a brute-force simplex search on 3 988 of 3 988 random matrices |
| 2 | Sum of squares, exact for a ternary quartic | Hilbert (1888); Stephens (1999, eq. 2); Leineweber (2011, pp. 912-913) | The Gram matrix of the sum of squares is Stephens' covariance of the six metric parameters, so the whole admissibility condition is "some positive semidefinite C maps to S". For 4/m, -3, -3m1, 2/m and -1 that is a 6×6 linear matrix inequality, which a step could hold by sequential semidefinite programming (Fares, Noll & Apkarian 2002; Correa & Ramírez 2004) | checked (abstract) |
| 2, 3 | Positive fourth-order tensors fitted to data | Diffusion MRI. Barmpoutis et al. (2009) write the tensor as three squared quadratics (Hilbert) and fit by Levenberg-Marquardt. Barmpoutis & Vemuri (2010) fit non-negative weights on a fixed basis by NNLS. Ghosh, Deriche & Moakher (2009) and Qi, Yu & Wu (2010) give further forms. Dela Haije, Özarslan & Feragen (2020) show that for the kurtosis tensor only necessary constraints exist, and enforce them by semidefinite programming; DIPY ships this as `dki` `fit_method="CLS"`/`"CWLS"` through cvxpy | The closest match in any field, and it took WP-1946's route: the Hilbert form under LM. A likely reason it works there, not checked: tissue fits seldom end on the boundary, and rietx's do. Barmpoutis et al. note their earlier Cholesky form was non-unique and included semidefinite boundary cases | checked (paper text for Barmpoutis 2009; abstract and DIPY source for the rest) |
| 3 | Squared-variable reformulations misbehave at the boundary | Optimisation: Fukuda & Fukushima (2017) say the technique is usually avoided for numerical instability. Ding & Wright (2023, preprint) show its first-order points need not be first-order points of the original problem | WP-1946's no-go (PR #1662) is what this literature predicts | checked (abstract and preprint) |
| 3 | A boundary estimate is not regular | Statistics: Self & Liang (1987): at a boundary the estimator and likelihood-ratio statistic follow χ² mixtures | An S term or direction on the cone has no ordinary esd. Until 2026-12-04 rietx marked none of them, and only the fit-level `CONSTRAINT_ACTIVE` note fired (checked in the source and measured, WP-2317, 2026-12-02). Ruled 2026-12-02 and built 2026-12-04 (WP-2317 R11): an S esd is absent where the tangent's floor sets more than half its variance (the line ruled 2026-12-05), named by `STEPHENS_ESD_UNAVAILABLE`, and one it moves less keeps its number, marked by `STEPHENS_ESD_FACE_DEPENDENT`. A joint fit is tested since 2026-12-28 | checked (abstract) |

**What it suggests.** Feature 1 is the crawl's mechanism as WP-2317's crawl runner
measured it (2026-12-01, in progress), and practice offers two cures: step back from the face, or a
positive floor as rietx's Gaussian width has. Feature 2 does not obviously cause the crawl.
The exact cone is cheap where it has the closed form above, but it is stricter than the
rows at reflections, since it forbids σ² < 0 between them, so it would move fits. Feature 3
confirms WP-1946's no-go: no field expects a smooth non-negative form to converge well at
a boundary optimum.

Not covered: bundle methods (the cone turns the kink into a boundary), NNLS block
pivoting (the step's cost was WP-2315's), Burer-Monteiro low-rank SDP (it inherits feature
3's blind direction). Hettich & Kortanek, Wächter & Biegler and Chen were read at abstract
level only.

References: Barmpoutis, Hwang, Howland, Forder & Vemuri (2009), NeuroImage 45, S153-S162,
doi 10.1016/j.neuroimage.2008.10.056. Barmpoutis & Vemuri (2010), ISBI 2010, 1385-1388.
Bates, Mächler, Bolker & Walker (2015), J. Stat. Softw. 67(1), 1-48, doi
10.18637/jss.v067.i01. Chang & Sederberg (1994), Comput. Aided Geom. Design 11, 113-116.
Chen (2012), Math. Program. B 134, 71-99. Coleman & Li (1996), SIAM J. Optim. 6, 418-445.
Correa & Ramírez (2004), SIAM J. Optim. 15, 303-318. Dela Haije, Özarslan & Feragen
(2020), NeuroImage 209, 116405. Ding & Wright (2023), arXiv:2310.01784. Fares, Noll &
Apkarian (2002), SIAM J. Control Optim. 40, 1791-1820. Fukuda & Fukushima (2017), J. Oper.
Res. Soc. Japan 60, 262-270. Ghosh, Deriche & Moakher (2009), ISBI 2009, 618-621. Hadeler
(1983), Linear Algebra Appl. 49, 79-89. Hettich & Kortanek (1993), SIAM Rev. 35, 380-429.
Hiriart-Urruty & Seeger (2010), SIAM Rev. 52, 593-629. López & Still (2007), SIAM J.
Optim. 18. Pinheiro & Bates (1996), Stat. Comput. 6, 289-296. Qi, Yu & Wu (2010), SIAM J.
Imaging Sci. 3, 416-433. Self & Liang (1987), J. Am. Stat. Assoc. 82, 605-610. Wächter &
Biegler (2006), Math. Program. 106, 25-57.

## Testing the residual for serial correlation

Surveyed 2026-11-04 for WP-2086, which reads Hill & Flack's test as a decision. Their paper
(1987, J. Appl. Cryst. 20, 356, eq. 2, read) sets Q = 2[(N−1)/(N−P) − 3.0902/(N+2)^½], the
0.1 % point, and reads d < Q as neighbours sharing a sign and d > 4 − Q as neighbours
alternating.

| Program | d | The threshold it states |
|---|---|---|
| rietx | `Statistics.durbin_watson`, printed as `DW` | Q as the paper prints it, used to gate the instrument half of the unseen-phase hold and never printed |
| FullProf 8.20 | `DW-Stat.` in the `.sum` file (ran) | `DW-exp`, printed by default. The manual's QD (eq. 3.20) and the output are the paper's Q with 3.0901: N − P 5723 and 5275 give the printed 1.9301 and 1.9277 to the digit (ran on `pbso4.sum`, N from N−P+C and P = 34) |
| RIETAN-FP 3.12 | defined in the manual, § Durbin–Watson statistics | the paper's Q, manual eq. 4.32, and its 4 − Q |
| GSAS-II 5.8.4 | `Histogram['Residuals']['Durbin-Watson']`, `GSASIIstrMath.py:4995` | none |
| TOPAS (Tech. Ref. v9) | among the criteria of fit, § 5.19 | none stated |
| BGMN, MAUD, EasyDiffraction | no match for "durbin" in the BGMN and EasyDiffraction trees or MAUD's java source (searched by file text, not read, and PDFs not searched) | none found |

On white noise of 3000-22 000 points (200 000 draws, 60 000 at the largest, not fitted, P 12-34),
the one-sided test d < Q fires 0.17-0.41 % of the time.

Every program that has the test reports it. None gates an action on it, and none holds an
instrument term because no phase is seen (§ Staging and what a stage holds; `StageResult.held`'s
audit row). So rietx's use of the threshold is its own, and the number is the paper's.

## A parameter set by an equation the user writes

Surveyed 2026-11-03 for WP-1964, three agents and the lead, across scattering software, global
fitting in other fields, and expression languages. The lead re-read the TOPAS rows in the Technical
Reference and in the Durham inputs. Web pages were read through a summarising tool, so wording in
the non-TOPAS rows is unverified. "Checked (manual)" means the page or file was read; "recall" means it was
not. Every source is a user document or paper, and no closed or GPL code was read.

| Program or format | How the form is written | Parameters, sharing, bounds | Per-dataset values | Derivatives | Status |
|---|---|---|---|---|---|
| TOPAS | a string on any parameter, one grammar throughout (Tech. Ref. Table 3-1): `+ - * / ^`, `If`, `And`, `Or`, `Min`, `Max`, `Exp`, `Ln`, `Gamma_P` and more; user `fn` with `def` and `return` (§21.3) | `prm` is global and `local` per `xdd` or `str` (§2.2); sharing is by name; min and max are equations (§2.3) | `#list` of macros, or a generated `prm` per pattern (§2.26.2) | computer algebra carries the chain through equations (§21.3.2, Coelho 2018 abstract); `del` is the step for numerical derivatives of the pattern (§2.3) | checked (manual) |
| GSAS-II | a Python-syntax string, fitted to the sequential table after the refinement and stored with it (`SeqParFitEqList`), never in a joint residual, and also usable as an expression restraint; external functions allowed | a repeated label links equations; a `b` is auto-renamed to stop accidental sharing | the table's columns | not stated | checked (manual), derivatives recall |
| FullProf | `EQUAL` and `PEQU_pat` link parameters; no equation in a coordinate found | none found | none found | none found | search excerpts |
| Jana2020, MAUD | no equation across datasets found | | | | not found |
| Artemis, Larch | strings on path parameters, with roles `guess`, `def`, `set`, `lguess`, `restrain`, and built-in `eins()`, `debye()` | by name | `set` per dataset | finite difference (recall) | checked (manual) |
| Mantid | tie strings, muParser (search excerpt) | `$domains=All`, ties, bound strings | from the workspace | analytic if the function supplies it, else numerical with a named step | checked (manual) |
| Bumps, refnx | operator overloading on `Parameter` objects builds a lazy tree | one shared object | model objects | not stated | checked (manual), refnx syntax recall |
| lmfit | a Python-syntax string run by asteval | `Parameter(value, min, max, vary, expr)` | caller's own | finite difference (recall) | checked (manual) |
| PEtab (systems biology) | formula strings in tables; v1's page names no grammar | one parameter table holds bounds, start and estimate; v2 removed `parameterScale` as "a constant source of confusion" | a condition table of overrides by id | AMICI: symbolic partials, sparse assembly, threads over conditions | checked (manual) |
| NONMEM, Monolix, nlmixr2 | code lines; the structural model and the covariate model are separate layers | `(low, init, up)` per coefficient; covariates centred on a reference | columns of the dataset | sensitivity equations (recall) | checked (manual) |
| pyhf, HS3 (particle physics) | pyhf: seven closed modifier types; HS3: a graph with a generic-expression escape, its grammar the least specified part | by name, in a flat namespace; bounds sit in a separate measurement block | channels | autodiff (recall) | checked (manual) |
| RooFit | `RooFormulaVar` strings over shared objects | one object, many models | an index category | numerical, or generated code with Clad | checked (manual) |
| JuMP, CasADi, AMPL | the system owns an operator tree or graph with a registered vocabulary, and never evaluates host code | variables apart from data | data apart from the model | exact, on the graph; forward mode for small user operators | checked (manual), AMPL recall |
| CEL | a written grammar with a version and conformance tests, no side effects, always terminates | | bindings | none | checked (manual) |

What they agree on.

- **Form.** Every system with exact derivatives owns a tree with a closed operator list. `asteval`
  and `simpleeval` evaluate python values, so they expose nothing to differentiate. sympy's
  `parse_expr` calls `eval` and `lambdify` calls `exec`. sympy 1.14.0's `lambdify` does ship a
  `torch` module (`MODULES`, checked (source) 2026-11-04), so DESIGN.md's reason has aged and these two
  grounds carry the rejection. General parser libraries such as lark were not surveyed.
- **Sharing.** Text formats share a coefficient by name, and python APIs (Bumps, refnx, RooFit)
  by a shared object. The per-dataset value is an ordinary fixed number. Start, bounds and fixed
  flag sit beside the equations.
- **Grammar.** Where a format left its grammar unwritten (PEtab v1, HS3), the first parser became
  the specification. PEtab's test suite and CEL's conformance tests are the counter-examples: small
  cases with an expected number.
- **Presets.** Monolix's library and nlmixr2's `linCmt()` expand into the expert layer. No program
  found has a second parser for its presets.
- **Traps.** TOPAS ignores min and max on a parameter defined by an equation, as stated in its forum
  (threads 767 and 831, checked (manual)). The Reference pages read here do not say so. A generated
  equation's error points at `topas.log` rather than the user's text. `x^y^z` is left-associative in
  TOPAS (Table 3-1) and right-associative in python and most mathematics. `^` is XOR in python's
  parser.
- **Nonlinear fits.** Systems biology treats multi-start with a sorted-objective plot as routine, and
  profile likelihood as the honest interval, because a Wald interval is symmetric (Villaverde et al.
  protocol, checked (manual)). Evans warns that a wrong form can fit better than the right one, and recommends
  a sequential fit unless there is a good reason (slides and forum 582, checked (manual)).

Not reached: `Topas.inc`, the Jana2020
and MAUD manuals, the HS3 expression appendix, and MathOptInterface's nonlinear pages.

### The same language across a program

Surveyed 2026-11-06 for WP-2118, by the lead and two agents. The table above asks how one
parametric equation is written. This one asks what a formula language does across a whole
program. The lead read the TOPAS Technical Reference (version 9), the GSAS-II 5.8.4 source, the
FullProf 8.20 manual and Stinton & Evans (2007). The agents read the other programs' pages through a
summarising tool, so wording in those rows is unverified. Lepton's `Parser.cpp`, JuMP's changelog
and muParser's `muParserDef.h` were read as files. "Checked (source)" and "checked (manual)" mean read this session, "search" means
a search-result excerpt only, and "recall" means not read. No closed or GPL code was read.

The columns are the seven questions of WP-2118's first task.

- **Grammar.** Does one language serve constraints (a parameter set by a formula), restraints
  (a penalty on a formula) and model equations?
- **Names.** How does a formula name a model quantity?
- **Declared.** Is the formula stored on the parameter, in a separate list, or made by a command?
- **Linear.** Is a linear constraint kept on a separate, faster route?
- **Version.** Is the grammar or its stored text versioned, and how is old text upgraded?
- **Error.** Does an error point at a place in the user's text?
- **Units.** Are physical units checked?

| Program | Grammar | Names | Declared | Linear | Version | Error | Units | Status |
|---|---|---|---|---|---|---|---|---|
| TOPAS | one: an equation can stand for any parameter's value (§2.4, "linear and non-linear constraints"), for its `min` and `max` (§2.3), and for a `penalty` (§5.6) | a parameter is named where it is declared, `beq b1 0.5` (§2.1). Names are identifiers with no dots, and `local` scopes one to its `str` or `xdd` (§2.2) | on the parameter: the equation replaces the value, `occ Ti+4 = 1-zr;` (§2.4) | none. Linear and nonlinear equations take one route through computer algebra (§2.4; Coelho 2018) | none stated. Macro meanings changed between program versions, for example `Ramp` after Version 4 (§4.1.6) | not stated in the Reference; the earlier rows record `topas.log` | none | checked (manual) |
| GSAS-II 5.8.4 | two: linear constraints in their own records (`GSASIImapvars`: equivalence, `Constr`, `New Var`, hold), and Python expressions (`ExpressionObj`) for general restraints, pseudo-variables and fits to the sequential table (`GSASIIobj.py:1697-1703`) | bare labels, each bound to a GSAS-II variable name by a table (`assgnVars`), since those names hold colons (`0::A0`) | separate lists: the Constraints and Restraints trees, and the sequential table's equation list | yes. Linear constraints are solved apart by `GSASIImapvars`, and expressions never constrain | none on the expression; the project is a pickle | Python's `SyntaxError` lines, which carry a caret (`GSASIIobj.py:1886-1893`) | none | checked (source) |
| FullProf 8.20 | linear codewords only, C = sign(a)(10p + a) (manual, § Rietveld refinement) | a parameter number p | in the `.pcr` file, beside each parameter | the codeword is the only route | n/a | n/a | none | checked (manual) |
| OpenMM's Lepton | one syntax across the custom forces, restraints included. Holonomic constraints are a separate mechanism | bare names, declared by `addGlobalParameter` or `addPerParticleParameter` | a command: the formula is a constructor argument | none | no grammar version. The XML serializer versions each force and refuses a mismatch, with no migration | a message that echoes the whole formula, with no position (`Parser.cpp`) | none; the host API's units are implied | checked (source and manual) |
| Stan | one language for model statements, transformed parameters and generated quantities. Bounds are a transform on the declaration | bare names of declared variables. `pi()` is a function | in typed blocks of the program | none | no version flag. Each deprecation names its replacement and its removal version; the compiler warns, then errors; `stanc --print-canonical` rewrites old code | file, line and column range | none (recall) | checked (manual) |
| JuMP / MathOptInterface | one Julia expression tree for objectives and constraints since JuMP 1.15. Before that `@NLconstraint` was a second language | host objects (`VariableRef`) | a command (`@constraint`, `@expression`) | yes, by design: affine and quadratic forms are built as their own types, and only the rest is nonlinear (`ScalarAffineFunction`, `ScalarNonlinearFunction`) | MathOptFormat files carry a major and minor version and a JSON schema. The legacy `@NL` macros were kept unchanged | Julia's own errors; a MathOptFormat file error names the JSON path | none (recall) | checked (manual) |
| CasADi | one symbolic graph for constraints, objectives and model equations | host objects; the string is only a display name | a command (`opti.subject_to`) | opt-in (`Opti('conic')`, `detect_simple_bounds`) | `Function.save` since 3.5.5, with no cross-version promise found | Python and C++ tracebacks | none (recall) | checked (manual), serialization search |
| lmfit | constraints only. Restraints are terms the user adds to the residual | bare parameter names, Python identifiers, so no dots | on the parameter, `Parameter(expr=...)` | none: `expr='b'` is a formula like any other (recall) | none | a message kept in `interp.error`, with no position | none | checked (manual) |
| Mantid | ties are muParser expressions. Bounds are a separate mini-language (`4.0 < c < 4.2`) applied as a penalty | bare names in one function; `f1.Sigma` in a composite, so a dot prefix names the member function | a fit property (`Ties`) or inside the function string | none: `f1.Sigma=f0.Sigma` is an expression | not found | muParser carries a position (`GetPos`); Mantid surfacing it was not found | not found | checked (source and manual); muParser use search |
| RooFit | one TFormula grammar for a derived value and a pdf. A constraint penalty is a separate pdf (recall) | by name, or by position `@0` in a list passed with the formula | a command: `RooFormulaVar(name, formula, args)` | linear forms have their own classes, such as `RooPolyVar` (recall) | none found | a message naming the unknown name, with no position | none (recall) | checked (manual) |
| CEL | one language; hosts embed it for every use | dotted names are part of the language, resolved by a written lookup order | the host binds the names | n/a | no grammar version; one change is dated to spec v0.7.0 | line and column in cel-go (recall) | none | checked (manual) |
| PEtab v1 → v2 | v1 left the formula language unwritten, and tools disagreed on precedence. v2 writes one grammar for observable, noise and condition formulas | identifiers without dots; a model name with a dot is aliased through a mapping table | separate tables and a YAML file | no ties at all | a required `format_version`, and a converter from v1 to v2 (`petab1to2`) | not found | none | checked (manual); converter search |
| SBML, CellML, Modelica | | | | | | | SBML: optional, inconsistency warns (recall). CellML 2.0: mandatory (recall). Modelica: a `unit` attribute, checking left to the tool (checked (manual)) | as marked |

#### Angles

| Program | Trigonometry | A degree route |
|---|---|---|
| TOPAS | radians; the reserved `Th` is in radians (§2.19) | `Deg` as a multiplier in the Reference's examples, `Sin(X Deg / 2)` and `r Sin(60 Deg)`. Its definition was not on the pages read |
| GSAS-II | **degrees** in expressions: `sin`, `cos` and `tan` are defined there as degree functions, beside `sind`, `cosd`, `tand` (`GSASIIobj.py:1640-1642`) | the default |
| Stan, Lepton, Modelica, JuMP | radians | none. Julia's `sind` exists outside JuMP (recall) |
| lmfit (asteval) | radians | `radians()` and `degrees()` converters |
| CasADi, muParser, PEtab v2, RooFit | not stated | none found |

So two diffraction programs take opposite conventions, and GSAS-II's `sin(x)` means sin(x°). A
formula ported from a GSAS-II expression with a cell angle in it gives a different number in TOPAS
or in rietx, with no error. Only GSAS-II offers degree functions, and only there are they the
default.

#### A minus sign before a power

TOPAS Table 3-1 states that `x^y^z` is (x^y)^z, and says nothing of a minus sign before a power. The
§20.9.3 example writes the Fourier transform of a Voigt as
`Exp(-(Pi FT_K gfwhm)^2 / (4 Ln(2)) - Pi FT_K lfwhm)`. That transform decays with k only if
`-(u)^2` is read as −(u²), so TOPAS reads the minus after the power, as rietx does. This is an
inference from a documented example. TOPAS was not run, and how it lexes a literal `-2` is not
stated.

Everything else that defines the case reads `-2^2` as −4: Stan (precedence table), Lepton
(`Parser.cpp`), Modelica and PEtab v2 (their precedence tables), muParser (a source comment, not
run), and Python's `-2**2`. CEL has no power operator. In GSAS-II's Python syntax `^` is a bitwise
XOR, which the earlier rows record.

#### The value of a formula and its esd after a fit

WP-1964 left a gap: no call gives the esd of a curve with a per-pattern ΔT set to zero.

- TOPAS reports any equation's value by writing `: 0` after it (§2.9). With `do_errors` set, it
  reports the equation's error too, propagated through the whole covariance and scaled by the GoF
  (§2.17). A user who wants the curve at 300 K writes it as a dependent `prm` with ΔT left out.
- GSAS-II's fit to the sequential table gives each coefficient's esd from the covariance's diagonal
  (`DoParEqFit`, `GSASIIseqGUI.py:924-990`). It gives no esd of the fitted curve. A
  pseudo-variable has an esd at each pattern, from numerical derivatives with a step of a tenth
  of each esd (`EvalPSvarDeriv`, `:837-846`).
- Stinton & Evans (2007) § 4.2 plot cell parameters against the refined temperature (Fig. 6), and
  ΔT per data set beside its polynomial (Fig. 7). The passages read report no esd of a curve.

So TOPAS's route is a formula the user writes after the fit, whose value and esd the program
reports. It is general and needs no argument naming a per-pattern variable.

#### What the rows add up to

- **One grammar.** Every program that defines a formula language uses it for more than one job.
  Where it stops short, a separate linear mechanism (GSAS-II, FullProf) or bound syntax (Stan,
  Mantid) sits beside it. TOPAS alone runs constraints, bounds and penalties through one
  grammar. PEtab's move from v1 to v2 is the cost of not writing the grammar down: tools had
  disagreed on precedence.
- **Names.** A text grammar names bare identifiers, and a separate binding maps them to the
  model: GSAS-II's `assgnVars`, Lepton's `addGlobalParameter`, RooFit's argument list. Dotted
  names appear in Mantid as a member prefix and in CEL with a written lookup order. PEtab v2
  refuses them and aliases a dotted name through a table. TOPAS avoids the question by naming a
  parameter where it is declared.
- **Declared.** Text formats store the formula on the parameter (TOPAS, lmfit). Programs with an
  API make it with a command (Lepton, JuMP, RooFit, CasADi). GSAS-II and PEtab keep lists.
- **Linear.** The diffraction programs that separate linear constraints (GSAS-II, FullProf)
  have no nonlinear constraint. JuMP keeps affine forms as their own type because solvers
  exploit them. TOPAS, lmfit and Mantid run a linear tie as an ordinary formula.
- **Versions.** Stan's practice is the most complete. Each deprecation names its replacement and
  removal version, the compiler warns and then errors, and a canonicaliser rewrites old text.
  PEtab and MathOptFormat put a version on the file. No program surveyed stores a grammar version
  beside each formula.
- **Errors.** Stan gives line and column, Python and muParser a position, and the rest a message.
- **Units.** Only the model-exchange formats (CellML mandatory, SBML and Modelica optional) check
  them. No fitting program surveyed does.

**A penalty written as a formula** (WP-1995, 2026-12-24, from the rows above). GSAS-II's general
restraint is a formula with a target and an esd, and its term is ((calc − obs)/esd)², the form of
its bond restraints. TOPAS's `penalty` is added to χ² as written, so the user writes the square,
and TOPAS rescales it unless `pen_weight` is given. FullProf has soft distance and angle
restraints and none on a formula (recall). The literature's term is "restraint" (Waser 1963;
McCusker et al. 1999 § 8), and "penalty" is TOPAS's keyword and the statistician's word for the
same term. rietx takes GSAS-II's form and its name table, since both match the restraints it had.

Not reached: the SBML and CellML specification pages, Mantid's error output, and TOPAS's lexing of
a signed literal.

## An equation over a reflection

Surveyed 2026-11-04 for WP-2107. This is about a value that differs between reflections, set by
something the user writes. Marks follow the legend at the top.

| Program | What the user can write | Symmetry | Status |
|---|---|---|---|
| TOPAS | an equation in `H`, `K`, `L`, `M`, `Xo`, `Th` and `D_spacing` on `lor_fwhm`, `gauss_fwhm`, `th2_offset`, `scale_pks`, `hat`, the other convolutions and more (Tech. Ref. Table 2-3). `spherical_harmonics_hkl` and `str_hkl_angle` supply values to use in one. A separate peak shape is then calculated for each peak (§ `peak_buffer_step`) | left to the user, with `Multiplicities_Sum` to iterate over the multiplicities (§ 20.17, `scale_occ`). Which image an equation sees otherwise is not stated | checked (manual): Technical Reference; not run |
| FullProf | closed models chosen by integer: selective size (`IsizeModel`) and selective shift (`ModS`). The user may add rules on the indices, each a linear equality, up to 10 lines for shifts. The shift takes the form 2 SHIFT d² tanθ × 10⁻², and no free expression was found | a rule is applied to the hkl FullProf holds; not established further | checked (manual): § Selective size broadening and § HKL-dependent shifts |
| GSAS-II 5.8.4 | none. Size and microstrain take built-in forms (`uniaxial`, ellipsoidal, generalized). `ExpressionCalcObj` reaches restraints, and no reflection-level use was found in `GSASIIstrMath.py` | derived from the Laue class in the built-in forms | checked (source): grep |

TOPAS's own examples are `If(L==0, a Tan(Th) + 0.2, b Tan(Th))` on `gauss_fwhm`, `If(L == 0, at Tan(Th), bt Tan(Th))` on `th2_offset`, and a March relation over `str_hkl_angle` on `lor_fwhm`. TOPAS's `occ` stays single-valued for QUANT, so it cannot be a function of hkl, and `scale_occ` exists for that case. Whether its QPA reads a `scale_pks` is not established.

Stinton & Evans (2007) use both shapes: a second-order 2θ calibration polynomial on the whole pattern (§§ 4.1, 4.2) and two terms of extra broadening on 0kl reflections (§ 4.3). They also give each phase its own TCHZ terms, shared across patterns. Their first example fits a sample holder by Pawley beside two Rietveld phases, and their second refines one temperature offset per data set through every phase's cell equation (checked (manual)).

Of the Durham tutorials, ZrP₂O₇ writes a two-coefficient curve in `Xo` on `th2_offset`, and ZrMo₂O₈ writes a tanθ width scaled by `spherical_harmonics_hkl` with fixed coefficients. WO₃'s two lines need neither: one is an overall B and one a sample height. Incidence over a larger set is not measured, since the private archive was not on the machine that ran this, and since 2026-11-04 it decides nothing here.

## A table a peak equation reads

Surveyed 2026-12-09 for WP-2155, on a factor another program computes on a grid, such as a
line shift on an area-detector pattern, and how a peak calculation reads it. The questions were
where the table is stored, how it is interpolated, and whether an equation can call it at an
argument of its own. The lead read GSAS-II's source. The rest is the WP-1512 survey above
(§ A curve computed by another program) and recall, marked as such.

| Program | Where the table lives | How it is read | Callable in an equation | Status |
|---|---|---|---|---|
| GSAS-II 5.8.4 | a time-of-flight `.instprm` may carry `pdabc`, a table of d against α, β and σ, read as one string (`GSASIIfiles.py:174`, `makePdabcDict`) | `np.interp` in d, so linear with the end values held, in place of the α, β and σ equations when present (`GSASIIpwd.py:1798-1814`) | no: the table replaces three built-in terms | checked (source) |
| TOPAS | `user_y NAME file` loads a tabulated curve (Technical Reference v5 §7.10) | a function of X, mapped onto its own axis by `fo_transform_X` | in any equation that is a function of X; whether one can be read at another argument inside a peak term was not established | checked (manual) for `user_y`, the rest not checked |
| FullProf | an instrumental resolution file named in the `.pcr` (`IRESO` in EdPCR's geometry dialog) | interpolated per reflection (recall) | no: a fixed input to the width | recall |
| BGMN | the instrument's profile is computed by its geometry ray-tracing step and stored as a file the refinement reads | tabulated over 2θ (recall) | no | recall |
| RIETAN-FP, MAUD, EasyDiffraction | | | | not checked |

What they agree on.

- **Storage.** The two programs read here store an instrument's table with the instrument's
  other parameters, as GSAS-II's `.instprm` does, or as a file the instrument names, as
  FullProf's does. None hashes or versions it apart from that file.
- **Interpolation.** GSAS-II's is linear with the end values held, which is `np.interp`'s
  definition. No program read here uses a spline for such a table.
- **An equation calling a table.** TOPAS's `user_y` is the nearest. Every other table found
  replaces a built-in term and is not called from a user equation. So a peak equation calling a
  table at an argument the user writes, as `G(two_theta + shift)`, departs from what was found,
  and the request that asked for it (WP-2155) is the reason.

## The window layout of a GUI

Surveyed 2026-11-06 to 2026-11-08 for the gui-overhaul milestone, and restated 2026-11-08 for
WP-2123. Desktop applications rather than refinement programs, because the question is how a
window lets a person hide, resize and stack its panels. Each row is marked checked (manual), meaning read in the
product's documentation, or recall (from use, not re-read).

| Program | Panel toggles | Resizing | A narrow window | A choice among views |
|---|---|---|---|---|
| VS Code | a layout control for each side bar and the panel, at the matching end of the title bar; each never moves (checked (manual), user interface docs) | a sash between parts; drag, double-click resets (recall) | parts stay side by side; the window has a minimum width (recall) | — |
| Xcode | the navigator toggle at the toolbar's left end, the inspector toggle at its right (recall) | drag the divider (recall) | panes stay side by side (recall) | segmented controls in the toolbar and inspectors (recall) |
| Claude desktop app | the side panel's toggle sits on its own side (recall) | drag the divider (recall) | drops to one panel below a width (recall) | — |
| macOS and iOS | — | — | — | a segmented control draws its choices on one track, the chosen one raised (recall, Apple Human Interface Guidelines) |
| GSAS-II 5.8.4 | none: the data tree on the left and the notebook on the right are fixed (recall) | a splitter between them (recall) | — | — |

The practice these add up to: each side's toggle sits on its own side and does not move, a sash
resizes and a double-click resets it, and a segmented choice is drawn on a track rather than as
a row of buttons. Only the Claude app drops to one column below a width; the maintainer chose
that behaviour on 2026-11-07. The refinement programs offer no model for any of this: TOPAS works
through a text editor, and FullProf's and GSAS-II's windows are fixed panes (recall).

## Where a GUI keeps its secondary controls

Gathered 2026-11-11 for WP-2214, the GUI rebuild's inventory, which gives every control of the
old GUI a home in the new design. Every row is recall (from use, not re-read).

| Program | Commands | An object's actions | Facts and live state | A plot's options and export |
|---|---|---|---|---|
| VS Code | a command palette holding every command with its key | a right-click menu on every item | the status bar: language mode, encoding and the Problems count on the right, each opening a menu or its panel | — |
| Figma | a quick-actions search | a right-click menu on every object; a properties panel showing only what fits the selection | — | — |
| Origin, Igor Pro | the menu bar | — | Origin's status bar reads the cursor's coordinates | a right-click menu on the plot (copy, export, axis options) and a plot-details dialog |
| ImageJ, QGIS, GIMP | the menu bar | — | the status bar reads the pointer's coordinates and the value under it | — |
| GraphPad Prism | the menu bar | — | — | a format dialog opened from the graph; the graph window shows only the graph |
| GSAS-II 5.8.4 | the menu bar | a right-click menu on a plot for a few actions | — | — |
| Gmail, GitHub | single-letter keys for frequent verbs; `?` lists them | — | — | — |
| macOS | ⌘. cancels the operation in progress (Human Interface Guidelines) | — | — | — |

The practice these add up to: the window shows the work and few controls. An object's actions
sit on that object, behind a right-click or a selection. A command palette or a list of keys
holds every command. The status bar carries facts about the document and the pointer. No
refinement program draws its window this way, so the rebuild follows the desktop applications.

## Where a comparison opens beside a list

Surveyed 2026-12-01 for WP-2211's question 7, where the History tab's value diff opens. The
maintainer asked how VS Code's panels and other IDEs place such a view. Desktop applications and
two design systems rather than refinement programs: TOPAS, GSAS-II and FullProf keep no history
tree (recall).

| Program | A list and the selected item's detail | Where a comparison opens | A narrow window |
|---|---|---|---|
| VS Code | the panel holds views such as the terminal, problems and output, one tab at a time; it moves to the left, right, bottom or top and can be maximised, and views drag between the side bars and the panel (checked (manual), [custom layout](https://code.visualstudio.com/docs/configure/custom-layout), [panel guidelines](https://code.visualstudio.com/api/ux-guidelines/panel)) | in the main editor area (recall), opened from the Explorer's Compare Selected or the Timeline view (checked (manual), [user interface](https://code.visualstudio.com/docs/getstarted/userinterface)); any editor can be moved into a floating window (checked (manual), [custom layout](https://code.visualstudio.com/docs/configure/custom-layout)) | the diff editor switches from two columns to one when it is too narrow, and back when it widens, since 1.82 (checked (manual), [August 2023 notes](https://code.visualstudio.com/updates/v1_82)) |
| JetBrains IDEs | the Git log puts the commit list in the middle and the selected commit's files and details at its right (checked (manual), [Log tab](https://www.jetbrains.com/help/idea/log-tab.html)); horizontal tool windows suit "master-detail panels" (checked (manual), [tool window guidelines](https://plugins.jetbrains.com/docs/intellij/tool-window.html)) | a diff viewer, or a new window, or a Preview Diff pane inside the tool window (checked (manual), [Log tab](https://www.jetbrains.com/help/idea/log-tab.html)) | not found |
| Visual Studio | tool windows dock to any edge, float, or auto-hide to a tab at the edge (checked (manual), [window layouts](https://learn.microsoft.com/en-us/visualstudio/ide/customizing-window-layouts-in-visual-studio)) | a document window in the editor frame (recall) | not found |
| Apple HIG | a split view: selecting in one pane shows the item in the next; panes may be hidden, with a button and a menu command to bring them back (checked (manual), [split views](https://developer.apple.com/design/human-interface-guidelines/split-views)) | "prefer a split view instead of a new window" for supplementary information (checked (manual), same page) | prefer a split view in a regular environment, and design for narrow, compact and intermediate widths (checked (manual), same page) |
| Material 3 | list-detail: both panes side by side at expanded widths; a supporting pane takes about a third beside the main content (checked (manual), [canonical layouts](https://developer.android.com/develop/ui/compose/layouts/adaptive/canonical-layouts)) | — | under 840 dp the detail replaces the list and Back returns it; a supporting pane moves below the content or into a sheet under 600 dp (checked (manual), same page and [window size classes](https://developer.android.com/develop/ui/compose/layouts/adaptive/use-window-size-classes)) |
| GitHub Desktop, Sourcetree, Fork | the selected commit's changes in a pane beside the commit list (recall) | in that pane (recall) | not found |

The practice these add up to: while the window is wide, the selected item's detail and a
comparison sit in a pane beside the list. No source makes a separate window its default.
JetBrains and VS Code offer one as a choice, and Apple advises against a new window for it. When the window narrows, both sources that say anything
give up the side-by-side layout. Material shows the detail in place of the list, with one action
back. VS Code's diff editor merges its two columns into one. Material's breakpoints are 600 and
840 dp, and VS Code's notes give no width.

## The foot of a square-root intensity axis

Surveyed 2026-12-01 for WP-2245's question 2: whether the lowest label of the Pattern graph's √
axis reads 1 or 0.

| Program | What the √ axis shows | The foot | The labels above it |
|---|---|---|---|
| GSAS-II 5.8.4 | √I itself, titled "√I for …" and labelled "√Intensity"; a negative value plots as −√(−I) | 0, in √I | evenly spaced in √I (checked (source), `GSASIIpwdplot.py`, the `sqrtPlot` branches) |
| matplotlib | the data, through a function scale with a √ forward map | 0 when the data starts at 0 | `AutoLocator`, the linear axis's rule: evenly spaced in the data (checked (source), [`scale.py`](https://github.com/matplotlib/matplotlib/blob/main/lib/matplotlib/scale.py), `FuncScale`) |
| d3 | `scaleSqrt`, a power scale with exponent 0.5 | 0 when the domain starts at 0 | the linear scale's ticks over the domain (checked (source), [d3-scale `pow.js` and `linear.js`](https://github.com/d3/d3-scale/tree/main/src); [docs](https://d3js.org/d3-scale/pow)) |
| WinPLOTR | a SQRT y scale, set in `WinPLOTR.set` since June 2014; Rietveld plot files can be drawn in it | not found | not found (checked (manual), [WinPLOTR news](https://cdifx.univ-rennes1.fr/winplotr/winplotr_news.htm)) |
| TOPAS, Profex | not found | not found | not found |

The practice these add up to: every source read labels the foot 0. Labels at 1, 2 and 5 times
each power of ten belong to a log axis, where 0 cannot be drawn. Above the foot, GSAS-II spaces
labels evenly in √I, and the two libraries space them evenly in the data.

## Where a design system's control styles live during a rebuild

Surveyed 2026-12-01 for WP-2246's question 2: whether `gui/STYLE.md` names `next/next.css` beside
`app.css` as a home of the controls' drawings until the swap, or the drawings move into `app.css`
now.

| Source | Where component styles live | During a migration |
|---|---|---|
| Primer (GitHub) | one package of component styles (recall), with `@primer/stylelint-config` linting colour, spacing, typography, borders and shadows against its variables (checked (manual), [README](https://github.com/primer/stylelint-config)) | not found |
| Carbon (IBM) | one package of component styles (recall), with `stylelint-plugin-carbon-tokens` linting theme, layout, type and motion tokens (checked (manual), [README](https://github.com/carbon-design-system/stylelint-plugin-carbon-tokens)) | not found |
| Strangler fig (Fowler) | — | the new part is built on top of the old code base but kept apart from it, and the old part is retired piece by piece (checked (manual), [bliki](https://martinfowler.com/bliki/StranglerFigApplication.html)) |
| Svelte | a component's own styles in the component; shared styles in a global sheet (recall) | — |

The practice these add up to: one home for each drawing once a migration ends. While the old
and new interfaces run side by side, the new part's styles stay apart from the old part's.

## Font sizes off a type scale

Surveyed 2026-12-01 for WP-2246's question 3: two font sizes in the Parameters panel that name
no step of the type scale.

| Source | The rule | What it accepts |
|---|---|---|
| Primer | `primer/typography` enforces typography variables for `font-size`, `font-weight`, `line-height`, `font-family` and `font`, and its message names the nearest variable (checked (source), [`plugins/typography.js`](https://github.com/primer/stylelint-config/blob/main/plugins/typography.js)) | a Primer typography variable |
| Carbon | `carbon/type-use` validates `font-size`, `font-family`, `font-weight`, `line-height` and the `font` shorthand (checked (manual), [README](https://github.com/carbon-design-system/stylelint-plugin-carbon-tokens)) | a token, its custom property, or `type-scale(n)` |

The practice these add up to: every font size names a step of the scale, and a lint reports a
literal. Neither lint offers a list of allowed literals. A size the scale lacks becomes a new
step (recall, from the same design systems' token sets).

## How a code editor colours and sets code

Surveyed 2026-12-03 for WP-2252's question 2, in two rounds. The first read VS Code's defaults
after the maintainer named them as an example. The second, after he asked for practice rather
than VS Code's values, read how established colour schemes choose their colours (§ How a colour
scheme keeps token kinds apart, below). In the first round VS Code's source was read and the
other editors are recall. VS Code was read at `microsoft/vscode` commit `ea1c06254`: the theme files in
`extensions/theme-defaults/themes/` and `src/vs/editor/common/config/fontInfo.ts`. Default
Light Modern and Default Dark Modern include Light+ and Dark+, which include Light (Visual
Studio) and Dark (Visual Studio). Those four files set every token colour below.

| Scope | Light Modern | Dark Modern | Example |
|---|---|---|---|
| `keyword`, `storage`, `constant.language` | `#0000ff` | `#569cd6` | `def`, `class`, `true` |
| `keyword.control` | `#AF00DB` | `#C586C0` | `if`, `return`, `import` |
| `keyword.operator` | `#000000` | `#d4d4d4` | `=`, `+` |
| `constant.numeric` | `#098658` | `#b5cea8` | `1.5e-3` |
| `string` | `#a31515` | `#ce9178` | `"fap"` |
| `comment` | `#008000` | `#6A9955` | `# note` |
| `variable` | `#001080` | `#9CDCFE` | a name |
| `entity.name.function` | `#795E26` | `#DCDCAA` | a function's name |
| `entity.name.type`, `storage.type.annotation.java` | `#267f99` | `#4EC9B0` | a class's name, Java's `@Override` |
| editor text, editor background | `#3B3B3B` on `#FFFFFF` | `#CCCCCC` on `#1F1F1F` | |

(checked (source), the four theme files.) No rule in the four sets a bold or italic token
except Markdown's emphasis, strong text, headings and the strike and underline marks: keywords
are upright and normal weight, and comments are not italic (checked (source)). The editor's
default font is the platform's monospace, `Menlo, Monaco, 'Courier New', monospace` on macOS,
`Consolas` on Windows and `'Droid Sans Mono'` on Linux, at 12 px on macOS and 14 px elsewhere,
weight `normal`. The line height is 1.5 times the size on macOS and 1.35 times elsewhere
(checked (source), `fontInfo.ts`, `EDITOR_FONT_DEFAULTS` and `GOLDEN_LINE_HEIGHT_RATIO`). The
editor zooms its font with `editor.fontSize` and, when `editor.mouseWheelZoom` is set, with the
wheel; the whole window zooms with View › Appearance › Zoom In (⌘=) (checked (source),
`editorOptions.ts` for the first two; recall for the menu).

| Editor | Keywords | Comments |
|---|---|---|
| VS Code, default themes | coloured, normal weight | coloured, upright (checked (source)) |
| JetBrains IDEs, default light theme | coloured, normal weight (recall) | grey and italic (recall) |
| Xcode, default theme | coloured and bold (recall) | coloured, upright (recall) |

Every editor tells tokens apart by colour, and VS Code uses colour alone. The editors disagree
on bold keywords and italic comments, so neither is a common default. The GUI keeps its own
page, ink and monospace face, IBM Plex Mono (`gui/STYLE.md` § Type), where VS Code draws its
own background, foreground and the platform's face.

### How a colour scheme keeps token kinds apart

The maintainer on the VS Code values drawn on the page: they "make it much easier to read, but
they're extremely ugly". He asked for colours chosen by best practice to tell the kinds of word
apart, in rietx's own palette. So this round read how established schemes and the perception
literature choose token colours.

| Scheme or source | What it does | Mark |
|---|---|---|
| Solarized (Schoonover, [ethanschoonover.com/solarized](https://ethanschoonover.com/solarized/)) | 16 colours: 8 monotones and 8 accents. The accents sit in a narrow CIELAB lightness band, L\* 50 to 60, with hues from fixed colour-wheel relations. The monotones are symmetric in L\*, so one set of accents serves the light and the dark mode at the same contrast. It lowers brightness contrast and keeps hue contrast for syntax. | checked (manual) |
| Nord ([nordtheme.com, Colors and Palettes](https://www.nordtheme.com/docs/colors-and-palettes)) | One colour per kind: keywords, operators and units one blue; types another; functions a third; annotations and decorators orange; strings green; numbers purple. The same assignment in the dark and the bright theme. | checked (manual) |
| Catppuccin ([style guide](https://github.com/catppuccin/catppuccin/blob/main/docs/style-guide.md)) | Keywords mauve, strings green, numbers and constants peach, comments a grey (Overlay 2), operators sky, functions blue, types yellow. "Legibility always comes first". | checked (manual) |
| GitHub's theme for VS Code ([`primer/github-vscode-theme`, `src/theme.js`](https://github.com/primer/github-vscode-theme)) | Keywords red, strings dark blue, numbers and constants blue, variables orange, function names purple, comments grey. Light and dark take the same hue at different steps of Primer's scale. | checked (source) |
| One Dark and One Light (Atom), Tomorrow | Keywords purple, strings green, numbers orange, functions blue, variables red, comments grey. | recall |
| VS Code, Default Modern | The table above: keywords blue, strings red, numbers green, comments green, variables navy or pale blue. | checked (source) |
| Tonsky, "I am sorry, but everyone is getting syntax highlighting wrong" ([tonsky.me, 2025-10-15](https://tonsky.me/blog/syntax-highlighting/)) | Colour as few kinds as a reader can remember; his Alabaster theme uses four. Colour constants (strings, numbers), definitions and comments. Leave keywords and every use of a variable plain, as they are the bulk of the text. Comments bright, punctuation dimmed, no bold or italic. A palette at one lightness and chroma is harder to tell apart, since the eye is most sensitive to lightness. | checked (manual) |
| Szafir, "Modeling Color Difference for Visualization Design", *IEEE TVCG* **24**(1), 2018 ([preprint](https://par.nsf.gov/servlets/purl/10074616)) | A colour difference is seen less as a mark gets smaller, and CIELAB distances assume large fields. A glyph's thin stroke needs a larger distance than a filled area does. | checked (manual), the abstract |
| Healey, "Choosing effective colours for data visualization", *IEEE Visualization* 1996 | Up to about seven colours can be told apart at a glance. | recall |
| Machado, Oliveira & Fernandes, *IEEE TVCG* **15**(6), 2009 | The simulation of protanopia, deuteranopia and tritanopia used for the measurements below (severity 1, in linear RGB). | recall (matrices as published) |
| WCAG 2.2, success criterion 1.4.3 | Text at 4.5:1 against its ground. `gui/STYLE.md` § Colour holds every GUI text colour to it. | recall |

Measured (ran, WP-2252). ΔE is the OKLab distance between two of a scheme's token colours,
taken over every pair of distinct colours in the light and the dark theme. The colour-blind
column first passes both colours through Machado's simulation. Contrast is WCAG's ratio on the
page and on the panel.

| Scheme on rietx's page | Smallest ΔE, normal vision | Smallest ΔE, deuteranopia or protanopia | Worst contrast |
|---|---|---|---|
| The branch as first reviewed (keywords in the accent, annotation words grey, numbers in the ink) | 0.055 | 0.032 | 4.95:1 |
| VS Code's Default Modern values | 0.076 | 0.042 | 4.52:1 |
| Solarized's construction in rietx's hues (every accent at OKLCH L 0.52 light, 0.80 dark) | 0.104 | 0.016 (a string against a comment) | 5.00:1 |
| WP-2252's options A, B and C | 0.118 | 0.056 to 0.073 | 5.46:1 to 5.60:1 |
| Option B, chosen | 0.118 | 0.073 | 5.46:1 |

The practice these add up to. Every scheme gives each kind of token one colour and keeps that
assignment in its light and dark variants. All of them separate keywords, strings, numbers and
comments. They differ on names: VS Code and Primer colour variables, while Nord, Catppuccin and
Tonsky leave most of them in the text colour. Comments are grey in most schemes and coloured in
VS Code, and Tonsky argues they should be bright. No scheme draws a keyword and a value in one
hue, and four to seven colours is the range the schemes use and the perception literature
supports. Solarized holds its accents at one lightness. Measured in rietx's hues, that left a
string and a comment 0.016 apart for a deuteranope, so the WP-2252 options vary lightness by
kind, as Tonsky advises. The maintainer chose option B on 2026-12-03 (WP-2252 § Rulings): the
format's words orange, numbers blue, strings green and a parameter's state violet, four hues
within Tonsky's four. Names stay in the ink, as Nord, Catppuccin and Tonsky leave them, and
comments take the muted grey most schemes use.

## A key drawn over the data, and hover

Surveyed 2026-12-03 for WP-2245's task 5, question 2: whether the Pattern graph's key, drawn on
the plot at 85 % opacity, should turn opaque under the pointer. Plotting libraries for the key
itself, and map libraries and an editor for overlays that sit on content.

| Source | The overlay's ground | On hover |
|---|---|---|
| matplotlib | a frame of the axes' colour at `legend.framealpha` 0.8, edge grey 0.8 (checked (source), [`matplotlibrc`](https://github.com/matplotlib/matplotlib/blob/main/lib/matplotlib/mpl-data/matplotlibrc)) | no change (recall) |
| Plotly | `legend.bgcolor` defaults to `paper_bgcolor`, opaque; border width 0 (checked (manual), [layout reference](https://plotly.com/python/reference/layout/#layout-legend-bgcolor)) | no setting for it (checked (manual), same page) |
| Bokeh | `background_fill_alpha` 0.95 (checked (manual), [Legend reference](https://docs.bokeh.org/en/3.10.0/docs/reference/models/annotations/Legend/index.html)) | no hover property found (checked (manual), same page) |
| Origin | a legend is a text object, whose frame defaults to None; with Box chosen a slider sets the fill's transparency from 0 to 100 (checked (manual), [Frame tab](https://docs.originlab.com/origin-help/textob-prop-frame-tab/)) | not found |
| Leaflet 1.9.4 | attribution and scale line at white 0.8; the layers control solid white (checked (source), `leaflet.css`) | only a button's ground changes (checked (source), same file) |
| MapLibre GL 4.7.1 | attribution at white 0.5, scale at white 0.75 (checked (source), `maplibre-gl.css`) | only a button's ground changes (checked (source), same file) |
| OpenLayers | 6.15.1: a control at white 0.4, and 0.6 under the pointer (checked (source), `ol.css`). 7.1.0 and 10.3.1: grey 0.25, with no hover rule on the control (checked (source), `ol.css`) | 6.15.1 only |
| VS Code | the fold controls in the gutter hide "unless the mouse is over the gutter", `showFoldingControls: 'mouseover'` (checked (source), [`editorOptions.ts`](https://github.com/microsoft/vscode/blob/main/src/vs/editor/common/config/editorOptions.ts)) | a control appears; nothing drawn over text changes its ground (recall) |

The practice these add up to: a key on the data has a partly see-through ground, between 0.8 and
0.95 in the plotting libraries, and it does not change under the pointer. The one overlay found
that turned more opaque on hover, OpenLayers' controls, lost that rule by version 7. Hover in an
editor reveals a control rather than changing a ground. A hover state also has no equivalent on a
touch screen (recall).

## The start screen and the New project flow

Surveyed 2026-11-08 for the maintainer's round-9 GUI design and restated 2026-11-09 for WP-2131.
Desktop applications again, because no diffraction program has a start screen: GSAS-II,
FullProf's WinPLOTR, TOPAS and Profex each open on an empty main window (recall, not re-read).
Each row is marked checked (source), checked (manual) or recall (from use, not re-read).

| Program | The first screen | At launch | A new project asks first |
|---|---|---|---|
| VS Code | Welcome: Start (New, Open), Recent, Walkthroughs (recall) | reopens the last folder (recall) | a folder; no name step (recall) |
| JetBrains IDEs | New Project, Open, a recent list with a ⋯ menu and Remove from list, Learn (recall) | reopens the last project, a setting (recall) | the name and the location, then the language (recall) |
| Xcode | Create, Clone, Open, and the recent list beside them (recall) | the welcome window, a setting (recall) | a template, then the name, then the place (recall) |
| Blender | the splash: New File, Open, Recent, links to the manual and the release notes (recall) | the splash over a default scene (recall) | — |
| Obsidian | Create, Open folder, the vault list (recall) | reopens the last vault (recall) | the vault's name and location in one dialog (recall) |
| Profex 5 | — | an empty main window (recall) | one dialog: the pattern, then the device's instrument file (recall) |
| GSAS-II 5.8.4 | — | an empty data tree (recall) | importing a pattern with no instrument file offers a list of default instrument files, the first `CuKa lab data`; Cancel imports nothing (checked (source), `defaultIparms.py:31`, `GSASIIdataGUI.py:1840-1860`) |

Interface guidance read the same day, from recall: Apple's Human Interface Guidelines and
Microsoft's Fluent 2 both advise onboarding that can be skipped and is brief, and Nielsen Norman
Group's articles advise a wizard only where a later step depends on an earlier answer. The four
answers here are independent, which is the case for one dialog.

The practice these add up to: New, Open, a recent list and a small learning area, with no tour;
reopen the last project at launch; ask for the name and the place before anything else. The
round-9 design follows all three. Its departure is the instrument: no surveyed program assumes one
silently, and GSAS-II makes the person pick from a list. rietx assumes the first entry of that list
and tags the line `assumed`. Claude settled that call in the round-9 design of 2026-11-08, and it
is reversible.

## The start screen's recent list and its examples

Surveyed 2026-12-19 for WP-2386. The question is how a start screen holds a long recent list
beside its samples. Checked (source) means read that day on the project's main branch. Checked
(manual) means read in the vendor's documentation.

| Program | Shown at the start | Kept | The rest | Pin, remove | A missing project | No recents yet | Samples |
|---|---|---|---|---|---|---|---|
| VS Code | 5, or 10 with no walkthroughs (checked (source), `gettingStarted.ts`) | 500 (checked (source), `workspacesHistoryMainService.ts`) | `More...` under the list opens a searchable picker (checked (source)) | remove on each row, no pin there (checked (source)) | an error when opened (recall) | "You have no recent folders" with a button to open one (checked (source)) | walkthroughs, in a column beside the recents (checked (source)) |
| Word | a number the person sets, 0 hiding the list (checked (manual), "Customize the list of recently used files in Office apps"); 50 by default (recall) | the same | the Open page (recall) | both; Microsoft 365 replaces pins with a separate Favorites list (checked (manual)) | an error when opened (recall) | not checked | templates across the top, above the recents (checked (manual)) |
| JetBrains IDEs | all, in a list that scrolls (recall) | 50 (checked (source), `ide.max.recent.projects`) | a search box (checked (manual), "Open, close, and move projects") | remove, and named groups in place of pins (checked (manual)) | named "(unavailable)" (checked (source), `IdeBundle.properties`) | not checked | a Learn page (recall) |
| Blender | 5 (checked (source), `bl_operators/wm.py`) | 200 (checked (source), `DNA_userdef_types.h`) | `More...` under the list searches the File menu's Open Recent (checked (source)) | no pin there (checked (source)) | "File not found" in the tooltip (checked (source), `interface_template_recent_files.cc`) | links take the list's place (checked (source)) | templates under New File, in a column beside the recents (checked (source)) |
| QGIS | all it keeps, in a list that scrolls (checked (source), `WelcomeScreen.qml`) | 20, pinned ones besides (checked (source), `qgisapp.cpp`) | — | pin, remove and clear (checked (source), `qgswelcomescreen.cpp`) | greyed (checked (source), `qgsrecentprojectsitemsmodel.cpp`) | the Recent tab is hidden, which leaves Templates (checked (source)) | a Templates tab beside Recent (checked (source)) |
| JupyterLab | none on its launcher (checked (source)) | 10, in the File menu (checked (source), `docmanager/src/recents.ts`) | — | clear (checked (source)) | dropped without a word (checked (source)) | — | none on the launcher (checked (source)) |
| 3D Slicer | none (checked (source), `qSlicerWelcomeModuleWidget.ui`) | — | — | — | — | — | a Download Sample Data button among the first four (checked (source)) |

The practice these add up to: show about five, keep more than that, and put one control under the
list for the rest. No program read puts its samples under an uncapped list. A missing project is usually shown as
missing. Pinning is split, and the two programs that show five have none on that screen.

rietx shows five and opens the rest in place. It keeps 20, which its File menu can list without
scrolling. Its examples stay under the recents and lead the screen on a first run.

## A bottom panel that fills the window, and a status bar's buttons

Surveyed 2026-12-19 for WP-2387, over two programs. Checked (source) means read that day on the
project's main branch. Checked (manual) means read in the vendor's documentation.

| | VS Code | JetBrains IDEs |
|---|---|---|
| The control | one button at the right of the panel's title, before Hide, that maximises and restores (checked (source), `panelActions.ts`) | Maximize Tool Window, in the Window menu (checked (manual), "Manipulating the tool windows") |
| A double click on the header | no handler found (checked (source), `panelPart.ts`) | maximises and restores (checked (source), `ToolWindowHeader.kt`) |
| A default key | none (checked (source)) | Ctrl+Shift+Quote (checked (manual)) |
| Kept | per workspace; a panel hidden while maximised comes back so (checked (source), `layout.ts`) | not checked |
| Asking for what it covers | opening an editor restores the panel (checked (source)) | not checked |
| The status bar | 22 px, each item the bar's whole height (checked (source)) | not checked |

WCAG 2.2 asks for a target of at least 24 by 24 CSS px, with an exception for spacing (2.5.8).

rietx takes VS Code's button and JetBrains' double click, and adds no key. It does not keep the
state with the project, since it keeps no other hidden or shown panel. Its status bar is at least
24 px at every density.

## A pattern recalculated while a control moves

Surveyed 2026-11-09 for WP-2125, lightly: a minor decision, so one search and recall. The
question is whether a program redraws the calculated pattern while a person drags a value, and
how fast a drag must be answered. Each row is marked checked (manual), meaning read in the product's
documentation, or recall (from use, not re-read).

| Program | Live recalculation while a value moves | Where the model runs |
|---|---|---|
| CrystalDiffract 6 (CrystalMaker) | real-time parameter controls for diffraction and sample settings, with instant feedback (checked (manual), a university software catalogue quoting the version 6 description, tigerware.lsu.edu); which parameters have sliders is not established | in the program |
| Diamond 5 (Crystal Impact) | the powder diagram updates automatically when structure parameters change (checked (manual), crystalimpact.com, the Diamond 5 manual page on powder patterns) | in the program |
| PowderCell | the cell and the pattern are edited interactively and redrawn (recall) | in the program |
| TOPAS, GSAS-II, FullProf | none: a value changes by editing the input or a table, and the pattern is recalculated by a refinement or a calculate step (recall) | — |

The latency bar comes from web practice rather than from crystallography. Google's RAIL model
counts a drag as an animation, budgets 10 ms of work per frame at 60 frames a second, and
allows 100 ms for a response to feel immediate (web.dev, "Measure performance with the RAIL
model", checked (manual)). The practice these add up to: the simulation programs redraw at every step
of a control, inside the program that owns the physics, and no refinement program offers it.
rietx's GUI serves the curve from the package's own forward model through a local route, so
the page draws numbers and computes none (WP-2125).

## A stage that fixes a parameter

Surveyed 2026-11-10 for WP-2208, one agent. GSAS-II 5.8.4 source and scripting manual read (checked (source and manual)), TOPAS Technical Reference v9 fetched and grepped (checked (manual)), FullProf 8.20 manual and RIETAN-FP manual converted with pdftotext and grepped (checked (manual)). MAUD 3.07 was read only as compiled jars with no Java source (class strings only, inferred); nothing was run.

| Program | How a step fixes a parameter | Order within a step | Carried to the next step |
|---|---|---|---|
| rietx | `StageSpec.turn_off` since WP-2208, a `fix` clause in `.rxt`; before it a stage only freed, and a plan starts every fit from nothing free (WP-1208) | `turn_on` first, then `turn_off`: the only order in which a narrow fix inside a broad free acts. GSAS-II's scripting runs `set` before `clear` too (checked (source)), and its docs do not state the order (checked (manual): `GSASIIscriptable.rst` § Refinement recipe) | Yes: the flags carry, so a fix lasts until a later stage frees the path again. The closing stage re-solves the end state of the declared stages |
| GSAS-II scripting (`do_refinements`) | A step dict has `set`, `clear`, `once` and `skip`. `clear` switches a refine flag off, for example `{"clear": {"LeBail": True}, "set": {"Atoms": ...}}` in the manual's own recipe (checked (source and manual): `GSASIIscriptable.py:2013-2105`, `:2190-2230`; `docs/source/GSASIIscriptable.rst` § Refinement recipe) | `set` for the whole step first, then `clear`, then (in `iter_refinements`) `once` is applied as a `set` before the refinement and cleared after it. A `once` entry therefore wins over a `clear` of the same key (checked (source): `:2085-2106`; `set_refinement` runs all `set` code before `clear`, `:2166-2230`) | Yes. The flags live in the project, so a flag set in step k stays set in step k+1 unless a later step clears it. `once` is the only auto-reverting form, and it reverts at the end of its own step (checked (source): `:2100-2104`) |
| GSAS-II GUI and refinement engine | Three layers. (1) An unticked refine flag. (2) A `Hold` constraint, whose dialog legend reads "Will not be varied, even if vary flag is set" (checked (source): `GSASIIconstrGUI.py:845-866`; `GSASIImapvars.py:52`). (3) In a sequential refinement, per-histogram "Fix FXU" and `FixedSeqVars` lists strip phase variables from one histogram's vary list (checked (source): `GSASIIstrMain.py:850-872`). Out-of-range variables are also frozen automatically in `parmFrozen` (checked (source): `GSASIIstrMain.py:1066-1073`, `:1198-1215`) | Not applicable (state, not a step) | A `Hold` is stored with the constraints and applies to every later refinement until deleted. A sequential refinement builds the vary list per histogram from that histogram's own flags (`varyList = rbVary+redphaseVary+hapVary+histVary`, `:961`) and stores the union in the result (`:974`). So the varied set can differ between histograms (checked (source)) |
| TOPAS (Technical Reference v9) | No keyword turns a refined parameter into a fixed one between convergences inside one INP. A parameter refines unless it is written `prm !b1` (checked (manual): § 2.2 "User defined parameters", `prm !b1 0.2`). The `Constant(expr)` function evaluates once and freezes the number (checked (manual): `Constant(expression)` entry). `quick_refine_remove` drops parameters temporarily inside a cycle and reinstates them at the start of the next cycle (checked (manual): § quick_refine). `val_on_continue` changes a parameter's value after convergence, not its flag (checked (manual): attribute list in § 2.3) | Not applicable | `num_runs` restarts the INP, and the INP is re-read each run. State crosses a run only through the OUT file and `#include`. "Equations may simplify to a constant during a run" is the documented way a parameter stops refining in a later run (checked (manual): § `num_runs`). `Run_Number` and `Cycle` are readable in equations and `#if`, so a run can branch on them (checked (manual)) |
| FullProf 8.20 | A refinement code of 0 means "not refined"; the code is `sign(a)(10p + a)` (checked (manual): manual lines 589-596 of the text dump). A run does not change codes. The user edits `CODFIL.pcr` between runs. `Aut=1` renumbers the codes automatically so that zeroing one in the middle leaves no hole, but it only renumbers what the user edited (checked (manual): `Aut` description, text lines 3494-3508) | Not applicable | The program writes `CODFIL.new` or rewrites the PCR on every run, codes included, so edits persist (checked (manual): text line 326). In sequential mode (`CYC`) pattern n+1 starts from the PCR updated by pattern n, with the same codes for every pattern (checked (manual): text lines 285-296). The manual's staged order is advice for the user's own edits (scale, then zero/background/cell, then positions, then profile, and so on; checked (manual): text lines 618-640) |
| RIETAN-FP | With `NAUTO=1` the user lists the parameters refined in each of the first cycles, one line per cycle, ended by `/`. The manual's example lists background and scale in cycle 1, cell in cycle 2, profile in cycle 3, structure in cycle 4. Read plainly, each listed cycle refines only its own list, so cycle 2 holds the background fixed that cycle 1 refined (checked (manual): § 17.3.17, text line 8625; the exclusive reading is from the wording and was not run) | The listed groups run in order. After the last listed cycle, all parameters with `ID(I)=1` refine together (checked (manual): § 17.3.17) | Not applicable. The schedule lives in the input file and is the whole recipe. `NAUTO=2` picks the groups automatically (checked (manual): § 17.3.17, § 4.1.4) |
| MAUD 3.07 | Not reached. Only compiled jars are on disk. The class `launchRefineWizard` calls `FilePar.prepareWizard` and prints "Start first cycle ... Start last cycle". `FilePar` has `freeAll*Parameters` and `fixAll*ParametersPreserveBound` methods, so fixing is available to it. Whether the wizard fixes a parameter an earlier step freed was not determined (inferred from class strings, not source) | not determined | not determined |

### Pawley or Le Bail first, then Rietveld

| Program | How the documentation does it | One job or two |
|---|---|---|
| GSAS-II | The scripting manual's example recipe sets `LeBail` and the cell, then profile terms (`Instrument Parameters` U V W X Y), then a step with `{"clear": {"LeBail": True}, "set": {"Atoms": ...}}`. The profile flags stay set in that example, so the profile keeps refining in the structure steps. To lock it one would add `clear` of those terms (checked (manual): `GSASIIscriptable.rst` § Refinement recipe). | One job, several steps, flags carried. |
| TOPAS | Le Bail and Pawley extraction use the `hkl_Is` block with `lebail` (§ 20.2, examples `lebail1.inp`, `pawley1.inp`). A structure refinement uses a `str` block. The TR documents no switch inside one INP, and an INP re-run takes its flags from the text (checked (manual)). That the usual practice is to edit the INP between the two jobs is from memory (inferred). | Two INP files, or two edits of one. |
| FullProf | The manual says to analyse by profile matching first ("to determine accurately the profile shape function, background and cell parameters before running the Rietveld method"; text lines 610-613). Its recipe for `Jbt=2` is: run with zero refined parameters and `Aut=0`, rename `CODFIL.new` to `CODFIL.pcr`, then edit the codes (checked (manual): text lines 674-692). | Two runs of the program with an edited PCR in between. |
| RIETAN-FP | Le Bail is a mode (`NMODE=4`). The manual's Le Bail template says to comment out the structure parameters in the same `.ins` file (checked (manual): § 11.3, text lines 5116-5122). Rietveld is the same file with `NMODE` changed back. | Two runs of one edited input file. |
| MAUD | Not reached. | not determined |

### Practice adds up to

No program has a plan whose steps declare "fix this" as a separate list from "free this". GSAS-II comes closest and is the only one with the shape the maintainer describes: a step dict with both `set` and `clear`, flags kept in the project and carried forward, and `set` applied before `clear` within a step. `once` is its way to make a flag last for one step only. TOPAS, FullProf and RIETAN-FP all keep the recipe outside the program, as an edit of the input file between runs, except that RIETAN-FP's `NAUTO=1` list is a built-in schedule in which each cycle refines only its own group, which fixes the earlier groups. For a series, GSAS-II builds the vary list per histogram and has per-histogram fix lists, FullProf reuses one set of codes for every pattern, and TOPAS rereads the INP each run. For Pawley then Rietveld, the three documented routes are two runs with a file edit between them, with GSAS-II alone doing it as steps of one job.

## How a program reports the way a refinement ran

Gathered 2026-11-22 for WP-2227 (the GUI shows whether a Refine ran in one stage or in stages).
GSAS-II 5.8.4 source read; the rest is recall or an earlier survey, marked as such.

| Program | What a run reports when it ends | Says how it was staged |
|---|---|---|
| GSAS-II 5.8.4 | A dialog titled "Refinement results, Rw=…" with the reduced χ² before and after, the largest shift/σ, and a table of every varied parameter before and after with its σ; the person accepts or discards the result. An accepted run adds one Notebook line, "LS Refinement: Rw = …, GOF = …, Nobs = …, Nvar = …" (checked (source): `GSASIIdataGUI.py:5797-5858`, `:6166`; `GSASIIctrlGUI.G2AfterFit`) | No staging to report; a zero-cycle run says "Zero cycle "refinement" computation completed" (checked (source): `:5838`) |
| TOPAS | GUI mode's Fit Window prints Rwp per iteration and plots Rwp per cycle (an earlier survey of the TOPAS 5 user manual, not re-read); Launch mode prints the iteration log | No staging to report (§ Staging) |
| FullProf | The console and the `.out` file list each cycle's shifts and agreement factors; the `.sum` file holds the final ones (recall) | No staging to report (§ Staging) |
| Profex with BGMN | A docked convergence panel plots Rwp against Rexp while BGMN runs (an earlier survey of the Profex part 3 UI reference, not re-read) | BGMN stages by itself (§ Staging); whether the panel names the step is not checked |

### Practice adds up to

The three programs rietx compares itself with do not stage, so none has a view of how a run was
staged to copy. Each reports a run as its agreement indices, with the cycle log one step away.
GSAS-II also records every accepted run as one line in the project's Notebook.

## Depth cueing, and filled rings and faces, in a structure figure

Surveyed 2026-11-12 for WP-1548, one agent reading each program's user documentation on the
web, never source (ChimeraX's source is never opened, WP-1537). These are structure viewers,
not refinement programs, because the question is how a still picture shows depth and draws a
ring. The ChimeraX ramp and VESTA's formula were re-read by the lead. VMD's user guide was
unreachable (its host failed TLS through the proxy) and is absent. Mercury was read from its
user-guide PDF. Jmol was read from the data file its documentation page loads
(`docs/cmds_.js`), which is the documentation text. PyMOL's `Cartoon` page was read as raw
wikitext, as the rendered page returned an error.

**Depth cueing**

| Program | Default | Form | Start and end measured against | Blends toward | Transparent background |
|---|---|---|---|---|---|
| ChimeraX | on (`lighting simple`, and auto-styling applies it) | linear: "depth-cueing shading increases linearly from start to end" | fractions of the span between the front (0.0) and back (1.0) clip planes; `depthCueStart 0.5`, `depthCueEnd 1.0` | `depthCueColor`, black by default | `save … transparentBackground true`; the docs do not say what fog does there (checked: `commands/lighting.html`, `autostyle.html`, `save.html`) |
| VESTA | not stated | linear: f = (end − z)/(end − start), C′ = f·C + (1 − f)·C_fog | scene depth, normalised so the bounding sphere has radius 0.9 about 0; beyond `end` an object is "completely invisible" | the background colour, assigned automatically | not stated (checked: manual § 13.4, eq. 13.2) |
| Jmol | off, and reset to off on a model load | not stated; `zShadePower` (default 3) strengthens it | `zSlab` (fully opaque) to `zDepth` (fully faded), as percent of the model's depth from front (0) to rear (100) | "the background" | `write PNGT`; the docs advise an unusual background colour (checked: `set zShade`, `zShadePower`, `zSlab`, `zDepth`) |
| PyMOL | not stated | not stated | `fog_start` 0.01–0.99 "in the plane of view", default 0.45 on one page and 0.5 on another; the rear clip plane moves it | not stated | `ray_opaque_background off` (checked: `Depth_cue`, `Fog`, `Fog_start`, `Ray_trace_fog`, `Ray_opaque_background`) |
| Mercury | not stated | not stated: the front is shown "more brightly" | Front and Back brightness, each 0.00–2.00 | brightness scaling | its POV-Ray render offers a transparent PNG and implements no depth cueing (checked: user guide § 7.1.1-7.1.2) |
| Mol\* | not found in the viewer or plugin docs | | | | image export has a transparency option (checked) |

**Filled rings and faces**

| Program | What fills | Default | What counts as a ring | Default fill |
|---|---|---|---|---|
| ChimeraX | `style … ringFill thick\|thin\|on\|off`, per residue; `nucleotides fill`; `color … target f` colours the fill apart from the atoms | not stated | "rings of up to six members can be filled"; nothing on planarity, aromaticity or bond orders | not stated (checked: `commands/style.html`, `nucleotides.html`, `color.html`) |
| Jmol | `draw polygon` over named atoms; the docs' example fills "the 5- and 6-membered aromatic rings" with a SMARTS query in `draw POLYHEDRON` | off | whatever the user's SMARTS query matches | not stated (checked) |
| Mercury | a least-squares mean plane through picked atoms, or through a whole ring picked with one click; a separate aromatic-ring circle | planes off | the circle needs every ring bond typed aromatic | colour, and a transparency switch whose default is not stated (checked: § 7.6, § 8.2-8.4) |
| VESTA | a best plane through three or more selected atoms (the manual's figure is an aromatic ring), and lattice planes | off | a least-squares plane through what the user selects | colour and opacity as four 0-255 integers, default not stated (checked: § 9.2-9.2.2) |
| PyMOL | `cartoon_ring_mode` 0-6 and `cartoon_ring_transparency` 0-1, nucleic-acid bases only | not stated | not stated | not stated (checked) |
| Mol\* | no ring fill; MolViewSpec `mesh` primitives from explicit vertices | | none: the caller gives the vertices | white, opacity 1 (checked: `mol-view-spec-docs/tree-schema`) |

**The practice these add up to.** Every program that states a form for depth cueing states a
linear one, ChimeraX and VESTA. The ramp runs between a start and an end given as fractions of
the scene's depth, measured against the clip slab in ChimeraX and the bounding sphere in VESTA.
VESTA and Jmol fade toward the background colour, and ChimeraX toward a fog colour that is black
by default. Only ChimeraX turns it on by default. No program says what fog does over a
transparent background. No ring-filling program tests planarity. ChimeraX caps a ring at six
members, Jmol fills what a query matches, and Mercury and VESTA fit a plane through atoms the
user picks. Bond orders matter only to Mercury's aromatic circle. A fill's default colour and
opacity are almost never documented.

## Which pairs inside a molecule a contact term checks

Surveyed 2026-11-13 for WP-2144 and the follow-up it filed (issue #1507), one agent with web search and page fetches. The question is which intramolecular atom pairs get a non-bonded or minimum-distance term, counted in bonds, and how a program biases a torsion instead. Bonds apart means hops along the bond graph: a 1-2 pair is one bond apart, a 1-3 pair two, a 1-4 pair (the two ends of a torsion) three, a 1-5 pair four. Several publisher and program sites refused the fetch, so a row marked "secondary" rests on a mailing list, a search excerpt or a third-party copy and was not read in the primary text. Recall alone was not counted as checked.

| Program or field | Pairs excluded | 1-4 pairs | Where it is set | Mark |
|---|---|---|---|---|
| rietx (WP-1809 builder) | Every pair inside one copy of a rigid body, whatever its bond count, under `exclude_same_body=True` (the default). A body stores no bonds | Excluded with the rest | `model.restraints.anti_bump_restraints` | checked (source) |
| GROMACS | Pairs no more than `nrexcl` bonds apart; force fields ship 3, so 1-2, 1-3 and 1-4 | Added back through the `[ pairs ]` section, scaled by `fudgeLJ` and `fudgeQQ` from `[ defaults ]`. The factors (0.5, 0.8333) come from each force field's files | `nrexcl` in `[ moleculetype ]`; `gen-pairs`, `fudgeLJ`, `fudgeQQ` in `[ defaults ]` | checked (manual): reference manual § Topology file, table 13 |
| CHARMM | `NBXMOD 5`: 1-2 and 1-3 excluded, 1-4 kept as "special" pairs. `NBXMOD 3` excludes 1-2 and 1-3 only, `NBXMOD 4` all 1-4 too. The page states no general default; the parameter file sets it | Special 1-4 parameters and `E14FAC` (1.0 for CHARMM's own force fields, 0.75 for MMFF) | `NBXMOD`, `E14FAC` | checked (manual): `nbonds.doc`, c48b2 |
| AMBER | 1-2 and 1-3 excluded (not read in the primary text) | Electrostatics divided by `SCEE` = 1.2 and van der Waals by `SCNB` = 2.0 (Cornell et al. 1995); stored per dihedral since Amber 11 | `SCEE`, `SCNB`; prmtop `SCEE_SCALE_FACTOR`, `SCNB_SCALE_FACTOR` | checked (manual), secondary: AmberTools manual excerpt and mailing lists; ambermd.org refused the fetch |
| OPLS-AA | Pairs fewer than three bonds apart | Coulomb and Lennard-Jones both scaled by 0.5 (Jorgensen, Maxwell & Tirado-Rives 1996) | the force field's own definition | secondary: GROMACS list posts and an encyclopaedia entry; the paper was not reached |
| Rosetta (REF2015) | Pairs up to three bonds apart get weight 0, so 1-2, 1-3 and 1-4 | Excluded. Weight 0.2 at four bonds, 1 at five or more. The stated reason is to avoid counting a torsion twice, beside its knowledge-based torsion potential | `w_conn`, the "count-pair" crossover of four bonds (`CountPairCrossover4`) | checked (manual): Alford et al. (2017) eq. 5 and the RosettaCommons docs |
| Probe (MolProbity's clashscore) | Pairs up to three bonds apart. A pair four bonds apart is excluded too when one end is a hydrogen | Excluded | the `-4H` option (the default), `-3`, `-2`, `-1`; `excluded_bond_chain_length` = 4 in cctbx's `probe2` | checked (source): `probe.c` help text and cctbx `probe2.py`; Word et al. (1999) and Chen et al. (2010) were not reached |
| MoveIt (robot motion planning) | Link pairs listed in the Allowed Collision Matrix: pairs adjacent on the kinematic chain, always in collision, never in collision, or in collision in the default pose | Not applicable: the graph is the robot's links | the Setup Assistant's Self-Collisions step writes the matrix | checked (manual): MoveIt Humble docs, Setup Assistant and Planning Scene tutorials |
| FOX / ObjCryst++ | No bond-count filter was seen. The anti-bump cost is set per pair of scattering powers at the crystal level and summed over the distance table, skipping only an atom with itself | Not distinguished | `Crystal::GetBumpMergeCost`; the molecule's own cost holds bond, angle and dihedral restraints only | checked (source and manual), partly: the FOX manual is silent on bonded pairs, and `CalcDistTable` was only partly read (GPL, concept only) |
| TOPAS | Not determined. `AI_Anti_Bump` penalises every pair of the named site types; forum posts report that `ai_no_self_interaction` did not work in version 6 | not determined | `AI_Anti_Bump`, `Anti_Bump` | not checked: no public Technical Reference copy was reached, and the forum pages were search excerpts |

How a structure-solution program biases a torsion instead:

| Program | Torsion prior | Mark |
|---|---|---|
| DASH | Mogul Distribution Bias (MDB): each flexible torsion's distribution from the CSD, through Mogul, biases the simulated-annealing trial moves (Kabova et al. 2017). A CCDC worked example warns that it can bias the search away from the correct geometry | secondary: abstract and the CCDC example by search excerpt; the paper was not reached |
| GALLOP | No intramolecular clash term in its cost, which is a correlated-integrated-intensity χ². Optional distance, angle and torsion restraints, and MDB torsion data, act in local optimisation only | checked (manual): the `gallop` README and the author's 2022 blog post; Spillman & Shankland (2021) was not reached |

**Practice adds up to.** Every molecular code that checks contacts inside a molecule decides which pairs from the bond graph, and none uses one distance for every pair. The pairs one and two bonds apart are excluded everywhere the rule could be read. The torsion's own ends, three bonds apart, split the field. The classical force fields keep them at a scaled weight (AMBER, OPLS-AA, CHARMM's special 1-4 pairs, GROMACS's `[ pairs ]`), because their torsion terms were fitted with that 1-4 term present. Rosetta and Probe exclude them, and Rosetta gives the reason: its torsion preference is a separate term. A crystallographic restraint package with no fitted torsion potential is closer to Rosetta's position. The structure-solution programs put the torsion preference in a prior (DASH's MDB) rather than in a contact term. The one Rietveld program read in source, FOX, selects pairs by atom type with no bond filter.

## A geometry table on a cell far too small

Surveyed 2026-12-28 for WP-2428. The question is what a program does when the cell packs so many
atoms together that its list of distances and angles has no useful length, as a cell typed in
nanometres does.

| Program | What bounds the list | What it says of such a cell | Mark |
|---|---|---|---|
| SHELXL | `CONN bmax`, "the maximum coordination number bmax for all atoms (which defaults to 12 if there is no CONN instruction)". Past it "the list is pruned so that only the bmax shortest are retained". Angles are listed over that list, and torsions only on request (`CONF`) | nothing found | checked (manual), shelxl_html |
| CrysFML (the FullProf Suite's library) | `Allocate_Coordination_Type` sizes the list before filling it: the larger of (d_max/0.4 Å)³ and the atoms in the cell. An atom past it stops the calculation | "Too many distances around atom" | checked (source), `CFML_Geometry_Calc.f90`, easyscience/crysfml |
| GSAS-II | the search looks at 5 × 5 × 5 cells whatever their size, and lists every pair of the neighbours found as an angle, on request only | nothing. A distance under 0.5 Å is left out | checked (source), `GSASIIstrMain.RetDistAngle` |
| pymatgen | nothing | `Structure.is_valid()` is `False` with two sites closer than 0.5 Å. It is asked for, and `Structure` checks it only with `validate_proximity=True` | checked (source), `core/structure.py` |
| checkCIF / PLATON | not determined | compares the reported density with the calculated one (PLAT044) and flags a calculated density by its size (PLAT049) | search excerpt; the IUCr pages refused the fetch |
| TOPAS, FullProf's own `.pcr` route | not determined | not determined | not found |

**Practice adds up to.** The two programs that bound the list do it by a count for each atom, and
one of them computes the room before the search. Both say or document what was cut. None read
here judges the cell from its distances unasked.

## A named set of starting values, limits and refine flags

Surveyed 2026-11-15 for WP-2020 (opt-in sets of bounds and defaults for one kind of
measurement), one agent per two or three programs, with the load-bearing claims re-read by
the lead. The question for each program: how a user loads or shares a set of starting
values, limits and refine settings written for one instrument or one kind of measurement,
what such a file may hold, which value wins when the user's own setting differs, what the
result records about it, and whether the program ships such sets with their test data
named.

| Program | The carrier, in its own words | What it may hold | Which wins | What the result records | Shipped sets |
|---|---|---|---|---|---|
| rietx | an instrument profile file (`save_instrument_profile`, `load_instrument_profile`); plan presets in `PLAN_PRESETS`; the GUI's three geometry presets (`gui.imports.INSTRUMENT_PRESETS`); a GSAS-II `.instprm` or `.prm` and a PowderLine recipe read in | the profile: instrument values with their limits, all read back `vary=False`, with the background, displacement, transparency, roughness, absorption and extra components stripped; a plan: stages and the globs they free | the loaded file replaces the instrument; the caller edits after | `Provenance` has no field naming a loaded profile or preset; its `notes` is a free dict (checked (source): `io/instrument_profile.py:107-200`, `schemas/common.py:1178-1196`) | nine plan presets, each with `PLAN_INFO` text on when to use it; no profile file ships |
| GSAS-II 5.8.4 | "instrument parameter file" (`.instprm`; GSAS `.prm` read too) | values only. Reading sets every refine flag False (`GSASIIfiles.py:531`), and the manual says so. No limits and no plan. Limits live in the project's `Controls['parmMinDict']`/`['parmMaxDict']`, with no file to carry them between projects (checked (source and manual)) | the file's keys replace the histogram's entries whole, absent keys stay (`GSASIIpwdGUI.py:2729`); values a data-file reader supplies override the file at import (`GSASIIdataGUI.py:2099-2102`) (checked (source)) | the file's path and kind are printed once to the console ("Inst parameters from …"); the project stores only the values and a free-text `InstrName` (`GSASIIdataGUI.py:2130-2133`, `GSASIIfiles.py:480`) (checked (source)) | nine sets coded in `defaultIparms.py:31-117` (CuKa lab, APS 11-BM, 0.7 Å synchrotron, ILL D1A, three TOF banks and others), each a one-line label; none names the data it was fitted on (checked (source)) |
| TOPAS (Technical Reference v9) | "macro" and "include file" (`#include`); `Topas.inc` is "always included by default"; also `#ingest`, `#external_INP` and command-line macros in batch mode (§ 4.1-4.4, § 21; checked (manual)) | anything an INP holds, since a macro is text: values, `min`/`max`, `@` and `!` flags, keywords. "Almost all" `Topas.inc` macros carry limits (§ 2, Table 2-1; checked (manual)) | "User defined min/max limits override the defaults" (Table 2-1 text). A second `prm` of one name is an error. `#delete_macros` removes a bundled macro so a user's can replace it. Same-name, same-arity macro precedence is not stated (checked (manual)) | the OUT file is the INP with updated values; the expanded INP, macros resolved, goes to `TOPAS.LOG`. Whether the OUT keeps the `#include` line is not established (checked (manual)) | `Topas.inc`; over 180 test examples described as templates for INP files. Whether each names its data: not checked |
| FullProf 8.20 | "instrumental resolution file" (IRF, `.irf`, read when `Res` ≠ 0); the shipped `.pcr` files, which the manual says to copy and use "as templates" (checked (manual)) | an IRF: profile widths, and in the shipped keyword files also wavelength, range and asymmetry; no atoms and no refine flags. With an IRF the user fixes V and W and refines size and strain only (checked (manual), and the shipped files) | the News for 2023 says IRF geometry values have priority over the PCR's. Which wins for U to Z is not established (checked (manual)) | the updated `.pcr` carries the IRF filename on its "Resolution file" line (shipped `cuf1k.pcr`, checked); whether `.out` or `.sum` echo it: not established | 47 IRFs under `IRF_Files/`, whose readme calls them "templates" and "approximate IRF"; sampled headers name the standard and wavelength (D1A from Na₂Ca₃Al₂F₁₄ at 1.4 Å; ID31 from LaB6 at 0.50184 Å); 94 example `.pcr` files (checked, the distribution's files) |
| RIETAN-FP 3.12 | "template file" (`template.ins`); `cif2ins` merges a CIF into it; VESTA can name one (§ 16, § 17.3; checked (manual)) | start values each followed by refinement identifiers (0 fixed, 1 refined, 2 constrained); `NAUTO` for incremental refinement; `If`/`Select case` blocks on integer flags, so one file can hold several scenarios. No per-parameter limit found by grep (§ 17.3.5, § 17.3.12; checked (manual)) | one flat file the user edits; no include found | the `.lst` of a bench run prints the parsed values and no input or template file name (ran) | template and example folders per the manual; none in the local install, so their test data: not checked |
| BGMN 4.2.23 with Profex | device file (`.geq`, built from `.ger` by `geomet` or `verzerr` then `makegeq`), structure file (`.str`), control file (`.sav`); Profex saves a "refinement preset" (manual § 4, § 10.3, App. A; Doebelin & Kleeberg 2015, J. Appl. Cryst. 48, 1573, § 3.8; checked (manual)) | a structure file's `PARAM=A=0.85_0.8^0.9`: start, lower and upper limit in one token. A parameter refines when it has a `PARAM=` line. One run, no stages (§ 4.2, § 9.4; checked (manual)) | Profex copies the chosen files into the working directory, where the user edits the copy; no include directive found (checked (manual)) | the `.lst` names the data file and counts, and no device, structure or control file (one bench fixture, ran); a Profex preset stores its files with checksums (paper § 3.8, checked (manual)) | wavelength, dispersion and absorption tables citing their literature (`cu_hoelzer97.lam`); Profex ships structure and instrument files "with elaborate comments" (paper § 3.2, § 3.6). Whether they name test data: not checked (Profex 5.7.2 not installed) |
| MAUD 3.07 | the analysis file `.par` (CIF-like), started from a bundled `default.par`; "CIF database" `.mdb` files of instruments, structures, samples and datasets (`Constants.java:769`, `FilePar.java:106`; checked (source)) | a parameter as `value(esd) #min x #max y`; the esd marks it free (`Parameter.java:1006-1036`); the refinement wizard's fixed recipes (`FilePar.java:2340-2431`) (checked (source)) | loading an instrument replaces the whole object, limits and free flags included (`DataFileSet.java:649-665`). A loaded phase is fixed after load and keeps its limits (`Sample.java:340`). The wizard resets free flags and keeps the user's limits (checked (source)) | the instrument's name, as `_diffrn_measurement_device`; no file path (shipped `y2o3.par:182`, checked (source)) | `instruments.mdb` with 11 instruments, values only, no `#min` and no calibration note; 12 example analyses of named datasets (checked (source)) |
| EasyDiffraction 0.21.1 | a project directory of `.edi` files (CIF-like, `_edi.schema_version 1`); no preset, template or instrument-file concept found (`io/edi/serialize.py:8-45`, `project/project.py:560-640`; checked (source)) | experiment values, with the free flag in the value (`3.89()` free); limits and start values in `analysis.edi` rows keyed by parameter name, written only for parameters in a fit (`fit_parameters/default.py:24-97`) (checked (source)) | no merge: `add_from_cif` appends an experiment and `Project.load` rebuilds the project; limits restore by name, an unknown name warns and is skipped (`analysis.py:735-748`) (checked (source)) | no source path for a loaded experiment; the software versions are recorded (`analysis.py:687-706`) (checked (source)) | no instrument sets; datasets and example projects fetched from a data repository pinned to one commit, each with a description; whether a description names test data: not checked |

### Practice adds up to

Every program has a carrier for an instrument's values. Four ship sets of instrument values
(GSAS-II, FullProf, MAUD, Profex), and TOPAS and RIETAN-FP ship macro or template files. Only FullProf's shipped IRFs name the standard they were fitted on, and only in their
headers. No program found ships a set whose file states which datasets tested it.

What a carrier may hold splits two ways. GSAS-II's instrument file and FullProf's IRF carry
values without refine flags. TOPAS, BGMN, MAUD and RIETAN-FP files carry values, limits or
flags together, because each is a fragment of the program's own input language.

Where the programs say which value wins, the user's own setting wins over a bundled default
(TOPAS's limits, Profex's edited copy). A loaded instrument file replaces what it names
whole (GSAS-II, MAUD).

No program found records in its result which set was loaded. GSAS-II prints the path once to
the console. TOPAS writes the expanded input to its log. FullProf keeps the IRF name in the
rewritten `.pcr`. MAUD keeps an instrument name. Profex's preset is the one carrier that
stores its files with checksums.

The field's words for such a file are "instrument parameter file" (GSAS-II), "resolution
file" (FullProf), "include file" and "macro" (TOPAS), "template" (RIETAN-FP, and FullProf
for its `.pcr`), "device file" (BGMN) and "refinement preset" (Profex). No program uses one
word for a set spanning instrument, limits and refinement order.

## A curve computed by another program

Surveyed 2026-11-18 for WP-1512, on how a tabulated curve on 2θ enters a fit: a stacking-fault
diffuse term from DIFFaX, a Debye sum, an amorphous reference. The questions were where the
curve lands, what scales it, and whether it follows the specimen's position corrections.

- GSAS-II 5.8.4, checked (source). A "fixed background file" is another histogram in the same
  project (`Background[1]['background PWDR']`, a name, a multiplier and a refine flag). It is
  read channel for channel over the same index range, with no interpolation and no position
  correction (`GSASIIstrIO.py:579-592`). It is added to the background with one refinable
  multiplier, `BF mult` (`GSASIIpwd.py:1144-1145`, derivative `:2149-2150`). A stacking-fault
  model is a phase of its own, type `faulted`, simulated through DIFFaX (`StackSim`,
  `CalcStackingPWDR`, `GSASIIpwd.py:4859, 5155`). Whether a faulted phase enters the least
  squares was not checked.
- FullProf, checked (manual; the copy read states no version). `Nba = 1` reads the background
  from `FILE.bac`, either on a fixed step or as (2θ, intensity) pairs. It is applied as
  Background(2θ) = b₁·Backg[(1 + b₃)·2θ + b₄] + b₂, eq. 3.6, so the curve has its own scale b₁,
  offset b₂, stretch b₃ and shift b₄, each refinable. It lands in the background.
- TOPAS, checked (manual; Technical Reference version 5, not the version 9 named above).
  `user_y NAME file` loads a tabulated shape, §7.10. It enters any equation that is a function of
  X, usually as `fit_obj = NAME`, and `fo_transform_X` maps the pattern's X onto the curve's
  own axis, so a shift or stretch is an equation the user writes. The amplitude is likewise an
  equation, so it can be a phase's scale times a constant. Where it lands is a flag on the
  `fit_obj`: `fit_obj_phase` (§13.1). Example Quant-7.inp uses a `user_y` as a phase, linked to
  a `dummy_str` for its weight fraction (§7.9.5-7.9.6).

So two of the three put a file curve in the background with one multiplier, and the third lets
the user say where it lands. Only GSAS-II applies no position correction, and its curve is a
measured histogram on the same instrument, which already carries that instrument's zero offset.
FullProf and TOPAS both let the curve move along the axis, by a refinable shift or by an
equation. No program among the three ties the amplitude to a phase scale by default. TOPAS
lets the user write that tie as an equation.

## A background drawn through points the user places

Surveyed 2026-12-17 for WP-2382, after the maintainer asked for "a manual point-based
backgrounding option" in the GUI. The question is what each program does with points a user
clicks on the pattern. There are four uses: (a) the curve through the points is held through the
fit; (b) the curve is an interpolation whose heights at the points refine; (c) the points only
fit or seed a background function before the refinement; (d) the points restrain a refined
function during the fit.

| Program | User-placed points? | Use | Interpolation | Source |
|---|---|---|---|---|
| GSAS-II 5.8.4 | yes: the Background plot's Fixed Points menu (Add, Move, Delete) and the "Fit to fixed bkg" button | (c). The points fit the chosen function's refined terms and are used nowhere else. The help advises holding that start and freeing the background "in the final fitting stage", fitted "against the actual data points". The `lin interpolate`, `inv interpolate` and `log interpolate` functions are (b), but on nodes the program spaces evenly in 2θ, 1/2θ or log 2θ | the points: linear, onto the data grid, unit weights; the interpolate functions: linear | checked (source and manual): `GSASIIpwdGUI.py:1770-1835`, `GSASIIpwd.py:1041-1064`, `help/powderbkg.html` § Working with fixed background points |
| FullProf | yes: picked in WinPLOTR ("Select background", saved as 2θ and value pairs), then listed in the `.pcr` | (a) or (b), set per point by its codeword. The manual's Rietveld advice: "fix the background using linear interpolation between a set of fixed points" for a sloppy background. It warns that many refinable points "may behave similarly to the Fourier filtering technique", which can enter the Bragg peaks | linear for `Nba` ≥ 2, cubic spline for `Nba` ≤ −4 | checked (manual): FullProf manual July 2001, PDF pp. 14, 46, 69 and 78; WinPLOTR manual § 5.4.5-5.4.6 |
| TOPAS | no point background. A tabulated curve enters as `user_y` | (d): penalties pin the Chebyshev `bkg` to values read off the plot, `penalty = K (Bkg_at(x) − value)^2`, "typically, only two to three" | none | checked (manual): Technical Reference (online, dated 2026-12-03) § 20.21 and § Functions, `Bkg_at` |
| Jana2006 | yes: the powder viewer's "Create new" makes a "manual background" with a chosen number of points | (a) held, with refined Legendre terms on top. The cookbook's Le Bail example uses 60 points and 30 Legendre terms | not found | checked (manual): Jana2006 Cookbook (RECIPROCS 2015), PDF p. 17. Editing single points by hand: recall |
| HighScore Plus | the "Determine Background" treatment draws a curve, tuned by bending factor and granularity | (a): "Use available background" holds it, "used and not changed" during profile fitting. Other Methods refine a polynomial | not found | checked (manual): HighScore quick-start guide (April 2020), PDF pp. 24 and 30. Adding base points by hand: recall |
| BGMN / Profex | no point background found | none. The background is a Lagrange polynomial with positive coefficients, its order set from the range and the counting accuracy (§ An automatic background), or a measured curve (`UNT`) with a scale | none | checked (manual): BGMN manual 2005 § 5.3, PDF p. 32. Profex's own docs not checked |
| GSAS / EXPGUI | yes: EXPGUI's BKGEDIT, points clicked on the plot | (c): BKGEDIT fits a GSAS background function "directly to user-supplied points", "a very useful initial way to fit the background in difficult cases". GSAS also accepts fixed points entered through EXPEDT (recall) | not found | checked (manual): EXPGUI alumina tutorial part 4 |

Two neighbours. RIETAN-FP's hybrid step fixes a background from picked points (§ The background in a
structure-free fit). EXPO2014 edits its background with points: left click adds, right click
removes (recall, from the GUI design rounds).

**What practice adds up to.** Every program with a GUI but BGMN lets a user place points. What the
points do splits two ways. GSAS-II and EXPGUI use them to start a function the fit then refines,
and GSAS-II's help says to refine the background against the data at the end. FullProf, Jana2006
and HighScore hold a curve through them, and FullProf can refine their heights. Jana2006 adds a
refined polynomial on top. TOPAS has no point background and lets points restrain its Chebyshev.
FullProf's own manual is the only source to warn about the flexibility of refined points. No
source gives a rule for how many points to place.

### Outside diffraction

Surveyed 2026-12-17 for WP-2382's second round, after the maintainer asked how other fields draw a
line through points a user picks. A subagent read the docs; each cell says what was read. Two
questions per tool. Does the curve pass through the points exactly, or is it fitted to them? Which
curves are offered, and which is the default?

| Tool | How the user chooses | Exact or fitted | Curves offered | Default | Source |
|---|---|---|---|---|---|
| Origin, Peak Analyzer | anchor points on the plot, added, moved or deleted by hand, or found automatically | "Interpolation" passes through the points; "Fit with Function" (OriginPro) fits them | Line, Spline, BSpline. Akima not found on the page | not stated; the tutorial picks Spline | checked (docs): docs.originlab.com/origin-help/peakanalyzer-createbaseline |
| Igor Pro, Baselines package | nodes placed with the mouse, cursors, or regions selected with a marquee | nodes and cursors: through the points; regions: least squares | cubic spline (natural ends), smoothing spline, PCHIP, Akima, Chebyshev, polynomial, line, any fit function | not stated | checked (docs): wavemetrics.com/node/348, Baselines help file |
| Fityk (spectra and powder) | points placed in the baseline mode | through the points | Spline (natural cubic), Polyline (straight). Polyline has derivatives, so its heights can be fitted; Spline has none, so the default fitter cannot refine it | not stated | checked (docs): fityk.nieto.pl/model.html. Holding or freeing a height: not checked |
| Unicorn (Cytiva chromatography) | curve points clicked, dragged or deleted | the spline is "guided by the points, but does not necessarily pass through them" | spline, or straight to the next point per segment | spline | checked (docs): Unicorn user manual, "How to edit the baseline manually" |
| HORIBA LabSpec 6 (Raman) | baseline points clicked; "Attach to curve" snaps them onto the spectrum | fitted: "fits a polynomial curve through the baseline points" | polynomial of a chosen degree, or straight lines | the manual says "based on a 20th degree polynomial" and suggests starting near degree 4 | checked (docs): LabSpec 6 Reference Manual, Processing, "Baseline correction" |
| Thermo OMNIC Paradigm (IR) | points clicked and dragged; "Lock points to curve" | not stated | not stated | not stated | checked (docs): Thermo knowledge base, Correct Spectral Baseline |
| CasaXPS (XPS) | a region's two end points | through the end points, each averaged over "Average Width" channels | linear, Shirley, Tougaard, a constant | not stated | checked (docs): CasaXPS user guide |
| IRAF `continuum`, `sfit` (astronomy) | sample regions, typed or marked with the cursor | fitted to the data in the regions, with iterative sigma rejection | `spline3`, `spline1`, `legendre`, `chebyshev`, of a chosen order | `spline3` of one piece; `continuum` rejects below 2σ over 10 passes | checked (docs): iraf.readthedocs.io, `continuum` and `sfit` pages. The two pages' rejection defaults differ and were not reconciled |
| astropy specutils | windows to fit, or regions to exclude | fitted | any astropy model | `Chebyshev1D` of order 3 | checked (docs): specutils `fit_generic_continuum` |
| pybaselines `interp_pts` | (x, y) points a user interface supplies | through the points | any SciPy `interp1d` kind | linear | checked (docs): pybaselines.readthedocs.io, `Baseline.interp_pts` |
| SciPy, MATLAB `interp1` | programmatic | through the points | linear, natural or not-a-knot cubic spline, PCHIP, Akima (MATLAB also `makima`) | linear (`interp1d`, `interp1`); `CubicSpline` ends "not-a-knot" | checked (docs): docs.scipy.org; MathWorks `interp1` from search summaries |
| Spectragryph | no manual-point baseline found; the documented ones are algorithmic | none | none | none | checked (docs): Spectragryph help, Process |
| Bruker OPUS, Renishaw WiRE, Chromeleon, Empower | not found online | not checked | not checked | not checked | not checked. Recall: the two chromatography systems draw straight baselines between chosen start and end points |

**What practice outside diffraction adds up to.** Where a user clicks anchor points, the curve
mostly passes through them: Origin, Igor, Fityk, pybaselines and the programmatic interpolators.
Fitting appears in two other forms. LabSpec fits a polynomial of chosen degree to the clicked
points. Astronomy marks regions of the trace and fits a spline or a Chebyshev to the data in them,
rejecting outliers. The commonest curve for clicked points is a cubic spline, natural in Fityk and
Igor. Straight lines are always offered beside it. Of the point-clicking programs, only Unicorn
states a default, and it is a spline. The programmatic interpolators default to linear. Igor, MATLAB and SciPy offer monotone curves (PCHIP, Akima) to stop
overshoot; SciPy's docs say PCHIP "does not overshoot". No tool found fits one polynomial exactly
through every point (degree N − 1). No manual found warns about the oscillation one makes. Among
the tools read, only Fityk lets a fit move the heights of a user's points, and only on its
straight-line form.

## An automatic background

Surveyed 2026-12-24. The question: where a program draws or sizes the background without the user
choosing points or terms, how flexible is it by default, and what sets that? The terms each program
starts from are in § The background in a structure-free fit, and points placed by hand are in the
section above.

| Program | When it runs | Default flexibility | What sets it | Source |
|---|---|---|---|---|
| GSAS-II 5.8.4, "Compute auto background" | on request, never at import | arPLS, 10 iterations, log₁₀λ = min(10, (int(10·log₁₀(n)^1.5) − 9.5)/10): 6.15 at 5000 points. The help says to move the slider and look | the number of points | checked (source and manual): `GSASIIpwdGUI.py:2362-2440`, `GSASIIpwd.py:2212-2230`, `help/powderbkg.html` |
| GSAS-II, "Set Fixed Points & Fit" | the step after it | every (n//100)th point of that curve, 100 to 199 of them, then the chosen function fitted to them | the number of points | checked (source): `GSASIIpwdGUI.py:2180-2187` |
| WinPLOTR (FullProf) | on request | about √n points spread evenly in 2θ, 71 at 5000, with a detection threshold of 0.05. Its author calls it "not recommanded for advanced analysis" and strongly recommends manual points | the number of points | checked (manual): Roisnel, FPSchool slides, ILL, October 2019 |
| HighScore Plus | "Determine Background > Automatic" | granularity 20, the number of intervals; the guide goes to 30 for one profile fit | fixed, kept in a parameter set | checked (manual): quick-start guide (April 2020) § 4.2, § 5 |
| Match! | at import, by Sonneveld & Visser (1975), with keys for stiffer and looser | not stated | not stated | checked (manual): crystalimpact.com, version 3 help |
| FullProfAPP | on request, asymmetric least squares | not found | not found | checked (manual): fullprofapp.readthedocs.io, GUI page |
| BGMN | always | the polynomial's order, `RU`: if omitted, chosen "depending from the 2θ range and the data accuracy". The formula is not given | the range and the counting accuracy | checked (manual): www.bgmn.de/variables.html |
| EasyDiffraction 0.21.1 | on request, `auto_estimate()` | an arPLS curve thinned to line segments within 2σ, written fixed; the user frees them | the measured peak widths and noise. Its design record: a fixed default "is right for one dataset and wrong for the next" | checked (source and manual): `estimate.py`, ADR `background-auto-estimate.md` |
| MAUD 3.07 | off; a polynomial is the default | interpolated over 150 channels, 10 iterations | fixed | checked (source): `DataFileSet.java:251-270` |
| Dioptas 0.5.9 | off until ticked, then subtracted | Brückner smoothing 0.1 in x units, 150 iterations, Chebyshev order 50. The manual says to inspect it, since one that follows the foot of broad peaks removes real intensity | fixed | checked (source and manual): `BackgroundWidget.py:148-160`, Background page |
| TOPAS | none | the user types the `bkg` terms; the reference's examples use 1 to 9. For its PDF polynomial it says the best number "is difficult to determine automatically" | the user | checked (manual): Technical Reference, `bkg`, § PDF generation |
| BBO-Rietveld (Ozaki et al. 2020) | a search over whole fits | 1 to 15 terms and seven functions | the fit's own objective | checked (source): its Y₂O₃ notebook |

**An air-scatter or 1/x term.** None is on by default in GSAS-II, MAUD, Dioptas, EasyDiffraction,
HighScore's guide, BGMN's variable list or TOPAS (checked, the sources above). TOPAS offers the macro
`One_on_X`, beside a 5-term and a 6-term `bkg` in two examples of its reference.

**What practice adds up to.** Refinement programs start from a few smooth terms and let the user add.
An automatic curve mostly has a fixed knob or one set by the number of points, and the documentation
says to look at the result. BGMN and EasyDiffraction set theirs from the data. None states its spacing
in degrees. Most of these curves are subtracted, held or used as a start, so their flexibility does
not carry over to a curve whose heights refine.

Not found: TOPAS's GUI default, HighScore's default bending factor, Jana2020's background pages.

## Inner threads in a process pool

Surveyed 2026-11-18 for WP-1464 (whether a rietx process inside a pool of fits should
default its kernel pool to one thread). This is Python practice for nested parallelism,
since none of the seven programs runs its own process pool.

| Library | What a worker process gets | Override |
|---|---|---|
| rietx | `model.compiled.n_threads()`: `RIETX_COMPILED_THREADS`, else `min(8, os.cpu_count())`; read once, when the kernel pool is built (`compiled.py:231-247`, checked (source)) | the variable |
| joblib, loky backend | each worker's environment sets `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS`, `VECLIB_MAXIMUM_THREADS` and others to `cpu_count() // n_jobs` (`doc/user_guide/parallel.rst`, "Avoiding over-subscription of CPU resources", checked (manual) at `main` 2026-11-18) | the same variables, set by the user |
| numexpr | `NUMEXPR_NUM_THREADS`, then `OMP_NUM_THREADS` (recall, not re-checked) | either variable |

Measured for WP-1464 (ran): on a 10-core arm64 Mac at load 9-84 from other work, a screen of
26 cold fits on 10 worker processes ran 1.9-2.8× slower with `RIETX_COMPILED_THREADS=1` than
with the default, in four interleaved pairs, and 104 fits ran 2.0× slower in two. BLAS was
pinned to one thread in both. So rietx keeps its default in a pool and does not read
`OMP_NUM_THREADS`: under loky, or under the BLAS pinning `batch-operating.md` 9c.31 advises,
that variable is 1, the setting measured slower.

Measured again 2026-12-24 (ran), for the embedding guide: four fits side by side in four
processes (the `rietx compare` baselines of NAC, FAP, SRM 660c and corundum, three passes
each after a warm pass, started together) on a 24-thread Windows desktop that other work
shared. Wall 13.8-14.9 s with the default pool of 8 and 22.5-29.5 s with
`RIETX_COMPILED_THREADS=1`, in three interleaved pairs, BLAS at one thread in both and every
Rwp identical.

## BLAS threads in one process

Surveyed 2026-12-24 for WP-1335 (a report on a 24-thread PC slower at the default BLAS threads than
at one). numpy and SciPy each carry their own OpenBLAS on Windows and Linux, and each starts one
thread per logical core.

| Library | What it does about BLAS threads |
|---|---|
| rietx | leaves the setting alone. `optimize.lapack.gram` keeps a large normal matrix off OpenBLAS's threaded `syrk` |
| OpenBLAS 0.3.34 | threads `syrk` on every core from 8 rows a thread, and each thread waits on the others in a loop (`driver/level3/level3_syrk_threaded.c`, `param.h` for Haswell, checked (source)). Its issue #6261, open, reports `syrk` up to 2.5 times slower than `gemm` on tall, narrow matrices, met by scikit-learn on a 16-core Ryzen |
| threadpoolctl 3.8 | sets the count inside a `with` block and restores it. On OpenBLAS's own thread pool the limit holds for the whole process, whichever thread asked (README, checked (manual)) |
| scikit-learn | depends on threadpoolctl. KMeans fits hold BLAS at one thread inside its own OpenMP loops (`sklearn/cluster/_kmeans.py`, checked (source)). Its guide warns of oversubscription and names the environment variables |
| SciPy, numpy | both leave BLAS at its default and point the user to threadpoolctl (SciPy "Parallel execution", numpy "Global state", checked (manual)) |
| GSAS-II | sets no BLAS thread count in its refinement code (GitHub code search for `NUM_THREADS` and `threadpoolctl`; the only hits are its document-search tool) |

Measured for WP-1335 (ran) on a 12-core, 24-thread Ryzen 3900X: from 1 to 8 threads every fit and
report timed stayed within 1.5 times its fastest. At 24 threads a Pawley fit of 886 intensities went
from 10 s to 91 s. One BLAS thread was never more than 1.5 times slower than the best count.

## What a refined parameter is: the physical quantity or a model coefficient

Surveyed 2026-11-21 for the sample-broadening parametrisation question, one session, all seven
programs. The question is whether a program refines the quantity a scientist reports (a
crystallite size, a microstrain, Uiso, a cell edge) or a coefficient that enters the calculated
pattern linearly, converting to the reported quantity after the fit. § Peak-width limits holds
each program's limits on widths, and § Instrument and specimen widths refined together holds the
twin pairs and each width formula. This section does not repeat them.

rietx refines sample broadening as coefficients. `gauss_size` and `gauss_strain` are Gaussian
variance terms in deg², and `lor_size` and `lor_strain` are Lorentzian FWHM terms in deg. All four
start at 0 with a bound at 0. `model/microstructure.py` converts each one to a size or a strain
after the fit, with a one-parameter esd (checked (source)).

One fact governs how the start value matters. Gaussian variances add under convolution, and
Lorentzian FWHMs add. A Gaussian term written as a FWHM, or as a size or a strain, therefore enters
the variance squared. Its first derivative at zero is zero, so a fit started there cannot leave
it. A Lorentzian term written as a FWHM, a strain or an inverse size enters linearly and has no
such point (inferred, from the convolution rules).

The mark after each cell says how it was read. "Manual" for TOPAS is the online Technical
Reference, fetched 2026-11-21. The page heads itself "Version X". The RIETAN-FP rows are
paraphrased, since its licence forbids copying.

### A. Sample broadening

| Program | Refined variable and unit | How it enters the width | Start value and bounds | Reported size or strain, and its esd |
|---|---|---|---|---|
| rietx | four coefficients, deg² (Gaussian) and deg (Lorentzian) | linear in the Gaussian variance, linear in the Lorentzian FWHM | 0, bound at 0 | converted after the fit; esd from one variance (checked (source)) |
| GSAS-II 5.8.4 | crystallite size in µm, microstrain in units of 10⁻⁶, and a mixing coefficient for each | FWHM ∝ 1/size and ∝ strain; a fraction mx goes to the Lorentzian width linearly and 1 − mx to the Gaussian variance squared (`GSASIIstrMath.py:3228-3333`, checked (source)) | size 1 µm, strain 1000, mx 1 (all Lorentzian), refine flags off, no bounds (`GSASIImath.py:6295-6298`, checked (source)) | the refined variable is the reported one; its esd is read off the refined variable (`GSASIIstrIO.py:3530-3549`, checked (source)) |
| FullProf 8.20 | coefficients: IG (Gaussian size), Y (Lorentzian size), U (Gaussian strain), X (Lorentzian strain), in the instrument's units | IG/cos²θ and U·tan²θ linear in the Gaussian FWHM²; Y/cosθ and X·tanθ linear in the Lorentzian FWHM (manual p. 21, p. 51, checked (manual)) | the user's `.pcr` values; no bounds (§ Peak-width limits) | the `.mic` file lists an apparent size and strain per reflection, written only with a resolution file (manual pp. 21, 25). Its "standard deviation" is the spread over directions, a measure of anisotropy and not an esd (manual p. 25, checked (manual)) |
| TOPAS v9 | `CS_L` and `CS_G`: crystallite size in nm. `Strain_L` and `Strain_G`: a coefficient c | FWHM = 0.1·(180/π)·λ/(CS·cosθ) and FWHM = c·tanθ, each a separate convolution (§22.1 macro list, checked (manual)). The Gaussian ones therefore enter the variance squared (inferred) | the start is the macro's argument. `CS_L` carries limits of 0.3 and 10 000 nm (§2.18, checked (manual)). Strain limits not checked | strain ε₀ comes from the macro `e0_from_Strain`, the Voigt FWHM of the two strain terms (§20.9.5, checked (manual)). A dependent parameter's esd is GOF·J·Cov·Jᵀ over the full covariance (§2.17, checked (manual)) |
| RIETAN-FP 3.12 | coefficients U, V, W, P (Gaussian) and X, Y (Lorentzian), plus anisotropic ones | linear in the Gaussian variance; linear in the Lorentzian FWHM (manual p. 35, eqs 3.69-3.71, checked (manual)) | not checked | size and strain are computed by hand after the fit, subtracting the instrument's U and Y measured on a standard (manual pp. 106-107, checked (manual)). The manual offers Williamson-Hall and Halder-Wagner plots of integral breadths as the better route (p. 107). Esd not checked |
| BGMN 4.2.23 | B1 in nm⁻¹ (a Lorentzian width that goes as 1/size), k1 (size-distribution shape, 0 to 1), k2 (the squared rms microstrain) | B1 linear in a Lorentzian width; k2·(1/d)² linear in a squared width (manual pp. 20, 101, 110, checked (manual)) | the manual's examples start at 0 with a lower bound at 0 (`PARAM=B1=0_0`, p. 20, checked (manual)) | `GrainSize(h,k,l)` converts B1 and k1 to a volume-weighted diameter (eq. 5.29, p. 41) and prints it with an esd (p. 81, checked (manual)). How the esd is formed is not stated (not checked) |
| MAUD 3.07 | crystallite size in Å and r.m.s. microstrain | Delft model: Lorentzian breadth ∝ 1/size, Gaussian breadth ∝ strain (`SizeStrainDelf.java`, checked (source)). The Gaussian part therefore enters the variance squared (inferred) | size 1000 Å, limits 50 and 5000; strain 0.0006, limits 0 and 0.005 (`SizeStrainSymIso.java:88-99`, checked (source)). Neither limit is enforced (§ Peak-width limits) | the refined variable is the reported one (inferred) |
| EasyDiffraction 0.21.1 / cryspy 0.13.0 | EasyDiffraction exposes no constant-wavelength sample term (§ Instrument and specimen widths). cryspy's phase carries `igsize`, `u`, `v`, `w`, `x`, `y`, coefficients like FullProf's | added to the instrument's: linear in H_G², linear in H_L (`cryspy/C_item_loop_classes/cl_1_phase.py:25`, `A_functions_base/powder_diffraction_const_wavelength.py:114-122`, checked (source)) | not set by default (checked (source)); H_G² floored at machine ε | no conversion (inferred) |

Anisotropic broadening follows each program's isotropic choice. GSAS-II refines an ellipsoidal or
uniaxial size in µm and Stephens S_HKL terms under a square root. Its Stephens terms start at 0.01
each, not at 0 (`GSASIImath.py:6297`, checked (source)). FullProf adds DST² to the Gaussian FWHM²
and DST to the Lorentzian FWHM, and its size models refine a coefficient SZ (manual pp. 21, 27-28,
checked (manual)). RIETAN-FP adds coefficients Xe, Ye, σa and γa (manual p. 35, checked
(manual)). BGMN puts a quadratic form, or the square root of one, on B1 or k2 (`ANISOLIN`,
`ANISOSQR`, manual p. 100, checked (manual)).

**The practice.** The programs split. FullProf, RIETAN-FP, BGMN and cryspy refine coefficients that
enter the width linearly, and leave the size and strain to a conversion. GSAS-II and MAUD refine
the physical size and strain. TOPAS refines a physical size and a strain coefficient. Every
program that refines a physical size enters it as 1/size and starts it large, near no broadening.
GSAS-II starts at 1 µm, MAUD at 1000 Å, and TOPAS bounds the size at 10 000 nm. The two that refine
a physical strain start it away from zero, GSAS-II at 0.1 % and MAUD at 0.06 %. Their Gaussian
part enters the variance squared, so a start at zero would not move. Among the defaults read, no
term that starts at zero enters the variance squared. TOPAS's Gaussian terms start where the user
puts them. rietx's coefficients, linear and starting at 0, follow FullProf, RIETAN-FP and BGMN.
TOPAS propagates a derived quantity's esd through the full covariance. GSAS-II needs no
propagation for size and strain, since it refines them. FullProf's per-reflection table carries no
esd. BGMN prints one without saying how it is formed.

### B. Other parameters

Each cell says whether the program refines the physical quantity (**phys**) or a coefficient
(**coef**), and how it enters.

| Family | rietx | GSAS-II 5.8.4 | FullProf 8.20 | TOPAS v9 | RIETAN-FP 3.12 | BGMN 4.2.23 | MAUD 3.07 | EasyDiffraction / cryspy |
|---|---|---|---|---|---|---|---|---|
| Cell | phys a, b, c, α, β, γ (checked (source)) | coef: reciprocal metric terms A0-A5 and strain terms D11-D23 (`GSASIIlattice.py:144`, `GSASIIstrMath.py:2933`, checked (source)) | phys a, b, c, α, β, γ in the `.pcr` (manual p. 107, checked (manual)); converted to an internal metric for limits (§ Limits a control file declares) | phys a, b, c, al, be, ga, with default limits (§2.18, checked (manual)) | phys (recall) | phys, in nm (recall) | phys `_cell_length_a` etc. (`Phase.java:64`, checked (source)) | phys (recall) |
| Displacement | phys Biso in Å²; aniso U^ij in Å² (checked (source)) | phys Uiso and U_ij in Å² (`GSASIIstrMath.py:1120, 1274`, checked (source)) | phys Biso in Å² (manual p. 102); aniso β_ij (manual p. 36, checked (manual)) | phys `beq` in Å², limits −10 to 20 about the value; `u11`-`u23` (§2.18, checked (manual)) | phys B; aniso coef β_ij, dimensionless, refined and printed as such, with U_ij advised for papers (manual p. 24, checked (manual)) | phys `TDS`, in nm² by default (manual p. 20, checked (manual)) | phys B_iso and aniso B_ij (`AtomSite.java:65-67`, checked (source)) | phys Biso or Uiso, the user's choice (`atom_sites/enums.py:13-14`, checked (source)) |
| Scale | linear, bound at 0 (checked (source)) | linear, floored at 1e-12 (`GSASIIstrMath.py:3178-3180`, checked (source)) | linear (manual p. 33, checked (manual)) | linear, minimum 1e-11 (§2.18, checked (manual)) | linear (recall) | `GEWICHT`, linear, bound at 0; carries the texture too (manual pp. 20, 94, checked (manual)) | volume fraction (recall) | linear (cryspy `cl_1_phase.py:25`, checked (source)) |
| Weight fraction esd | full covariance (`qpa.weight_fractions`, per CLAUDE.md) | full covariance, J·Cov·Jᵀ (`GSASIIstrMath.py:5205-5268`, checked (source)) | formula on p. 31; esd method not checked | full covariance through a dependent parameter (§2.17, inferred) | not checked | not printed by default; a GOAL gives one (manual p. 109, checked (manual)) | not checked | not checked |
| Occupancy | phys, bound at 0 (checked (source)) | phys site fraction (recall) | coef: chemical occupancy × site multiplicity (manual p. 102, checked (manual)) | phys, limits 0 to 2·value + 1 (§2.18, checked (manual)) | phys (recall) | not checked | phys `_atom_site_occupancy` (`AtomSite.java:63`, checked (source)) | phys (recall) |
| Preferred orientation | phys March-Dollase r, with a floor above its pole (checked (source)) | phys March-Dollase ratio, default 1.0, or spherical-harmonic coefficients (`GSASIImath.py:6293`, `GSASIIstrMath.py:3066-3079`, checked (source)) | March (Nor = 1) or exponential (Nor = 0) parameters G1, G2 (manual pp. 54-55, checked (manual)) | March parameter, or spherical-harmonic coefficients (§22.1, checked (manual)) | March-Dollase r (manual pp. 30-31, checked (manual)) | spherical harmonics inside `GEWICHT`; the manual calls March unsuitable (manual pp. 12, 28, checked (manual)) | March-Dollase coefficient, default 1 (`MarchDollaseComponent.java:86`, checked (source)); harmonic and WIMV models too (recall) | not checked |
| Extinction | coef: Sabine D² in µm², bound at 0, opt-in (checked (source)) | coef: one coefficient multiplying x linearly, default 0 (`GSASIIstrMath.py:3135`, checked (source)) | coef `Extinc` (manual p. 110, checked (manual)) | a user `prm` in `scale_pks`, linear inside 1/√(1 + x) (Extinction entry, checked (manual)) | not checked | not checked | coef `_refine_ls_extinction_coef`, default 1 (`ExtinctionSabineModel.java:40, 81`, checked (source)) | not checked |
| Absorption | phys µR or µt, not refinable (CLAUDE.md, checked (source)) | phys µR, refinable (`GSASIIstrMath.py:3105`, checked (source)) | not checked | phys µ in the `Absorption` macro (recall) | not checked | not checked | not checked | not checked |
| Zero and displacement | phys: zero in deg, displacement and transparency in mm (checked (source)) | phys: zero in deg, `Shift` in µm, transparency in 1/µeff cm (`GSASIIstrMath.py:3560-3567`, checked (source)) | coef: `SyCos` = −2s/R and `SySin` in deg; the user computes s (manual pp. 56-57, checked (manual)) | phys: zero error, specimen displacement (§22.1.7, checked (manual)); units not checked | coef: Z + Ds·cosθ + Ts·sin2θ (manual p. 40, eq. 3.94, checked (manual)) | coef EPS1-EPS3 (manual pp. 24, 39, checked (manual)); units not checked | not checked | coef `offset_sysin` for transparency (`calculators/cryspy.py:840`, checked (source)) |
| Background | coef: Chebyshev or P-spline (checked (source)) | coef: Chebyshev and others (`GSASIIpwd.py:978-1023`, checked (source)) | coef (recall) | coef (recall) | coef: Legendre polynomial (recall) | coef (recall) | coef (recall) | coef (recall) |
| Instrument U V W X Y | coef: variance in deg², FWHM in deg | coef: variance in centideg², FWHM in centideg (`GSASIIstrMath.py:3891-3904`, `GSASIIpwd.py:818`, checked (source)) | coef: FWHM² and FWHM (manual p. 21, checked (manual)) | coef: TCHZ u, v, w, z, x, y (§7.2, checked (manual)) | coef: variance in deg², FWHM in deg (manual p. 106, checked (manual)) | none; ray-traced (§ Instrument and specimen widths) | coef: FWHM² polynomial in tanθ (`InstrumentBroadeningPVCaglioti.java:577-580`, checked (source)) | coef: deg² and deg (`peak/cwl_mixins.py`, checked (source)) |

**The practice.** Structural quantities are refined as the physical quantity in every program.
Cell edges and angles, Biso or Uiso, occupancies and March-Dollase ratios refine as reported, with
two exceptions. GSAS-II refines the reciprocal metric tensor, and RIETAN-FP refines dimensionless
β_ij. Both convert for the report. GSAS-II's cell esds go through the covariance
(`GSASIIlattice.py:363`, checked (source)). Every program refines a scale linearly, with a floor at
or near zero; none refines log scale. Every program refines instrument widths and background as
coefficients. Positional aberrations divide. GSAS-II and TOPAS refine a displacement in a length
unit, and FullProf, RIETAN-FP and BGMN refine the coefficient of an angular term. Positional
aberrations and sample broadening (table A) are the two families where practice splits. rietx matches the majority in every
row but one. It refines a displacement and a transparency in mm, as GSAS-II and TOPAS do, while
four programs refine angular coefficients. Its physical cell and Biso follow TOPAS, FullProf and
MAUD.

## The key to a local server

Surveyed 2026-12-22 for WP-2403, on what a server bound to 127.0.0.1 asks of the programs and
browsers that reach it. No Rietveld program serves a page, so the practice is that of notebook
and editor servers. Each row was read in the source at the commit under Sources.

| Server | The key, and how long it lives | How a browser gets and keeps it | A request without it | Read |
|---|---|---|---|---|
| Jupyter Server | 24 random bytes, new at each start unless configured | `?token=` in the printed link, then an `HttpOnly` cookie named after the host and port. The browser it starts is given a private file that redirects, so the token is on no command line. Logs hide the token | a login page with a field to paste the token into | checked (source) |
| VS Code, `serve-web` | one UUID, kept in a `0600` file and used again at every start | `?tkn=`, then a redirect to the clean address with a cookie: `Lax` for a week in the server, `Strict` for 30 days in the command-line front end. Every page load begins the period again | a bare 403, "Forbidden: missing or invalid connection token" | checked (source) |
| marimo | 16 random bytes, new at each start | `?access_token=`, then a cookie named after the port. A script sends `Authorization: Bearer`. A request that brings the cookie must come from a page of the same origin, port included | a login page with a password field | checked (source) |
| TensorBoard | none | | served | README searched, not found |

What rietx does (WP-2403): marimo's 16 bytes, new at each start, and its Bearer header and
origin check; Jupyter's page to paste the key into; a cookie named after the port, `HttpOnly`
and `SameSite=Strict`, for 30 days from the last page load. It departs in two places.

- **The browser it starts.** Jupyter's redirect file fails for a browser installed as an Ubuntu
  snap, which cannot read a hidden folder (Launchpad bug 1959417, checked (manual)). rietx puts a
  second key in that address, and it works once.
- **The clean address.** VS Code redirects to it. A browser withholds a `Strict` cookie from a
  redirect that another site's page started, so rietx answers a page that replaces its own
  address. `tests/test_gui_access_browser.py` clicks such a link in Chromium (ran).

A cookie belongs to a host and ignores the port (RFC 6265 § 8.5, checked (manual)). So a browser
shows it to every server on 127.0.0.1, in all three programs and in rietx.

## How an API meets a caller's mistake

Surveyed 2026-11-22 by the lead, asked whether DESIGN.md should gain a test for how hard the API
is to misuse. The sources are software-engineering practice, since none of the seven programs
publishes an API design rule. One agent checked each source against its own text. Where it read
only a page fetcher's summary, the row says so.

| Source | What it says | Read |
|---|---|---|
| Bloch (2006), "How to Design a Good API and Why it Matters", OOPSLA 2006 slides | Keep the API as small as possible ("when in doubt leave it out"). Fail fast: report an error at compile time, else at the first bad call. Don't make the client do what the module could do. Three or fewer parameters; same-typed runs get transposed. Return an empty collection, not null. "Hard to misuse" is in his list of a good API's traits | checked (manual) (an unofficial copy of the slides) |
| Russell (2008), ozlabs.org/~rusty, "How Do I Make This Hard to Misuse?" (30 Mar) and "What If I Don't Actually Like My Users?" (1 Apr) | A scale from 10 to −10. 10 "impossible to get wrong", 9 the compiler or linker won't let you, 8 the compiler warns, 7 the obvious use is (probably) correct, 6 the name tells you how, 5 do it right or it always breaks at runtime, 4 follow convention, 3 read the documentation, 2 read the implementation, 1 read the right mailing-list thread. The negative half mirrors it, down to −7 "the obvious use is wrong" and −10 "impossible to get right". The rules first appeared in his OLS 2003 keynote | checked (manual) (the 2008 posts; the 2003 slide not read) |
| Buitinck et al. (2013) arXiv:1309.0238, §2.1 (scikit-learn) | Five principles: consistency (one small set of methods, documented alike), inspection (parameters and learned values are public attributes), non-proliferation of classes (data are arrays, parameters plain strings and numbers), composition, sensible defaults | checked (manual) |
| Thomson & Schinazi (2023) RFC 9413, "Maintaining Robust Protocols" | Postel's robustness principle ("be liberal in what you accept") entrenches the quirks it tolerates, so implementations become bug-for-bug compatible. It prefers active maintenance and "virtuous intolerance": error handling defined for bad input, fatal errors included. A tolerated workaround is documented and has a plan for removal | page summary |
| Ousterhout (2018, 2nd ed. 2021), *A Philosophy of Software Design* | A module's interface should be much simpler than its implementation, so complexity moves inward. "Define errors out of existence": design the operation so the error case cannot arise (Tcl's `unset` guarantees absence instead of failing on a missing variable) | secondary (Larson's 2018 notes, the Tcl wiki); the book not read |
| NumPy NEP 52 (2023), Python API cleanup for NumPy 2.0 | `dir(np)` held 562 public names. The NEP cut about 100, citing similar names a user cannot tell apart, unusable tab completion, a steeper learning curve and developers wary of adding anything. One function, one location. An allow-list test caps growth, and a removed name raises an `AttributeError` naming its replacement | checked (manual) |
| Anthropic (2025), "Writing effective tools for agents: with agents" | Namespace tools by service or resource. Return high-signal fields such as names, not opaque IDs. Paginate, filter and truncate, and let a truncation message steer the next call. An error says what went wrong and how to fix it | page summary |
| Fowler (2011), bliki "FlagArgument" | Generally prefer two named methods to a boolean argument that selects behaviour, so the call states its intent. A private flagged method behind two public ones is fine | page summary |
| King (2019), "Parse, don't validate"; Minsky (2011), "Effective ML Revisited" | Check input at the boundary and return a more precise type that keeps what the check learned. Make illegal states unrepresentable, for example a record of optional fields becoming one type per state | page summary |
| Hyrum's law (hyrumslaw.com) | With enough users, every observable behaviour is depended on by somebody, whatever the contract says | page summary |
| lmfit, "Parameter and Parameters" (lmfit.github.io) | A `Parameter` carries `value`, `vary` (default True), `min`, `max`, `expr`, `brute_step`. `expr` is a string re-evaluated each step. An explicit value or `vary=True` clears an expression | page summary |
| GSAS-II `GSASIIscriptable` (gsas-ii.readthedocs.io) | Refine flags are set from dicts: `set_refinements({...})` per histogram or phase, `set_HAP_refinements`, and a project-wide `{'set': ..., 'clear': ...}` recipe. The GUI's `Hold` constraint "Will not be varied, even if vary flag is set" (§ A stage that fixes a parameter) | page summary (first third of the page) |

What it adds up to. The field has agreed on the goal since Bloch: a wrong call should fail at the
first bad call and say how to fix it. Russell's scale is the ranked form, and it puts "the obvious
use is wrong" near the bottom. Two sources pull the other way and are reconciled by Rule 1.
Ousterhout's "define errors out of existence" is Rule 1's first kind applied to an API. It is
right only where no intent of the caller is lost. RFC 9413 shows that the word "robust" names
Postel's tolerance in the protocol literature, and that tolerance without defined, visible
handling is what the field has moved away from. Long keyword lists and paired function-and-method
spellings are common in scientific Python (lmfit's `minimize` and `Minimizer`), and keyword-only
arguments remove the transposition risk Bloch names.

Measured on rietx at `f9adf0e57` with the NAC example (11-BM, `cod_1000236.cif`):

- A mode spelled wrong is refused by every fitting call, but late. `refine(mode="rietvled")` ran
  2.8 s of a 4.1 s fit and then raised a pydantic error about `RefinementResult.mode`.
  `Refinement.fit` and `run_stage` raise at once with an error about `RefinementState`. Only
  `refine_joint` names the argument and its choices. `Refinement.parameters(mode="lebial")`
  returns a list with no warning.
- `set_vary("instrument.zero_shift", False)` and then `fit()`: the default plan frees zero shift
  again, with no warning and no diagnostic. `hold` is the verb that holds.
- `set_vary` and `hold` with a glob that matches nothing return `[]` in silence.
- `read_pattern` reports its repairs only into a `diagnostics=` list the caller passed. The fit
  repeats `PATTERN_DEAD_CHANNELS`; the attenuator and constant-σ notes reach nobody otherwise.
- Of 138 public callables, 11 take `**kw`. The name `path` is used 34 times for both a file and a
  parameter dot-path. The 2θ window is `two_theta_limits` in 10 calls and `two_theta_range` in 2.
  The top level exports 209 names, about 120 of them result types.
- A typo in a plan name, a solver, a reader option or a literal parameter path raises at the call
  and names the valid choices or the nearest path.

## The keywords a library's figure functions share

Surveyed 2026-12-23 for WP-2419, by one agent. The question was what a set of plotting functions
in one Python package should have in common. The sources are plotting libraries. How the seven
programs' own scripting interfaces draw a figure was not checked.

| Source | The caller's own axes | Page size | Its own text on the figure | Returns | Read |
|---|---|---|---|---|---|
| seaborn, axes-level (`scatterplot`, `heatmap`) | `ax=None`, which means the current axes. They "don't modify anything beyond the axes that they are drawn into" | the caller's figure | `heatmap(annot=None)`: `True` writes each cell's value | the axes | checked (source), [`matrix.py`](https://github.com/mwaskom/seaborn/blob/c1cb287835852406691aed60ea0c62710f2c6b18/seaborn/matrix.py) and [the overview](https://seaborn.pydata.org/tutorial/function_overview.html) |
| seaborn, figure-level (`relplot`) | none: "Cannot be part of a larger matplotlib figure" | `height=5`, `aspect=1`, of each panel | not checked | a `FacetGrid` | checked (source), `relational.py` and the same overview |
| Carroll, Aizenman & Caswell, *yourplotlib* (a 2019 talk) | keyword-only `ax=None`, then the current axes | a style sheet | not covered | the artists added | page summary, [the page](https://colcarroll.github.io/yourplotlib/) |
| scikit-learn display objects | `.plot(ax=None)` on an object holding the computed data. A plot of several panels takes a list of axes, or splits one | the caller's figure | not covered | the display, with `ax_` and `figure_` | page summary, [the developers' guide](https://scikit-learn.org/stable/developers/plotting.html) |
| pandas `Series.hist` | `ax=None`: "If not passed, uses gca()" | `figsize=None` | none seen | not checked | checked (source), `pandas/plotting/_core.py` |
| pymatgen `get_plot` (a calculated powder pattern) | `ax=None`: a new figure | fixed, 16 × 10 | `annotate_peaks="compact"`; `None` drops the hkl labels | the axes | checked (source), [`core.py`](https://github.com/materialsproject/pymatgen/blob/349ab92fdd819c52a5f55a5226ab8dd958fe07af/src/pymatgen/analysis/diffraction/core.py) |

Resolution: matplotlib 3.11.2 draws and saves at 100 dots per inch unless told (checked (source),
`rcParamsDefault`), on a 6.4 × 4.8 in page with 10 pt type. What journals ask of a figure, read
2026-12-23:

| Publisher | One column, two columns | Type | Dots per inch in a bitmap | Read |
|---|---|---|---|---|
| IUCr | 8.85 cm, not found | about 8 pt | 400 in colour, 600 in monochrome or grey | search summary of [the artwork guide](https://journals.iucr.org/j/services/help/artwork/guide.html), which refuses an automatic reader |
| ACS | up to 3.33 in, up to 7 in | at least 4.5 pt | 300 in colour, 600 in grey, 1200 in black and white | page summary, [author guidelines](https://researcher-resources.acs.org/publish/author_guidelines?coden=jacsat), appendix 2 |
| Elsevier | 90 mm, 190 mm | 7 pt | 300 for halftones, 500 for combinations, 1000 for line art | page summary, [sizing](https://www.elsevier.com/about/policies-and-standards/author/artwork-and-media-instructions/artwork-sizing) and [types](https://www.elsevier.com/about/policies-and-standards/author/artwork-and-media-instructions/artwork-types) |
| Nature | 89 mm, 183 mm | 5 to 7 pt | 300 for photographs; PDF, EPS or AI preferred | page summary, [specifications](https://research-figure-guide.nature.com/figures/preparing-figures-our-specifications/) and [export](https://research-figure-guide.nature.com/figures/building-and-exporting-figure-panels/) |

**What it adds up to.** One axis divides the functions: whether the figure belongs to the caller
or to the function. A function of the first sort takes `ax=` as a keyword and touches nothing
else. One of the second sort takes a page size and no axes. What `ax=None` means is not settled:
seaborn, *yourplotlib* and pandas take the current axes, and pymatgen makes a figure. A
switch for the library's own text is common, under a name of the library's choosing. No source
read here states one default resolution for a package.

## Naming an atom

Surveyed 2026-11-16 for WP-2140's first task, one agent, manuals and documentation only (no
source, no macro body). The TOPAS v6 Technical Reference PDF was read by page. The GSAS-II user
help and its documentation site were read in place. The question is what keeps a reference on its
atom when the atom list is reordered: a restraint, a refinable parameter's name, and a stored
constraint.

| Program | A restraint names its atoms by | A refinable per-atom parameter is named by | Duplicate labels | Selecting sites by pattern |
|---|---|---|---|---|
| rietx (2026-12-25, after WP-2140; on 2026-11-16 every cell but the rigid body's went by index) | site label (`atom_i`, `atoms`, a rigid body), and a label path in `ValueRestraint.path` | site label: `phases.0.atoms.O1.biso` | refused; a file or an older history holding two `O1` is read with one renamed, and says so (`ATOM_LABELS_RENAMED`) | fnmatch globs over the dot-path, which match labels |
| TOPAS (Technical Reference v6) | site name. `sites_distance`, `sites_angle` and `sites_flatten` take a site name, optionally with an equivalent-position number and a lattice offset; the macro signatures `Distance_Restrain`, `Angle_Restrain` and `Flatten` take site names (checked (manual): p. 141-142 § 11.2; p. 160 § 12.2.9) | a name the user chooses (`beq b1 0.5`), or a unique internal one under `@`. It never derives from the site's place in the list, so a reorder cannot move it (checked (manual): p. 10-11 § 2.1, § 2.3) | not stated. A site name is "a User defined string"; `start_values_from_site` takes `$unique_site_name`, which implies uniqueness (checked (manual): p. 117, 140, 141) | site-identifying strings take `*` and `!`, several quoted together (`"O* !O3*"`), used by `operate_on_points`, `ai_sites_1`/`ai_sites_2` and anti-bump macros (checked (manual): p. 95 § 10.18, Table 10-3) |
| GSAS-II (documentation) | atoms picked in the GUI; an imported MOGUL restraint is matched by atom name, case included; the scripting `addDistRestraint` takes an atom object, an index or a label. How a restraint is stored is not documented (checked (manual): help `phasedrawatoms.html` § Restraints menu, `commontreeitems.html` § Restraints; `GSASIIscriptable` § `G2Phase.addDistRestraint`) | atom number: `p::name:a`, "a is the atom number" (`0::AUiso:3`). A stored constraint holds random ids instead, so it survives renumbering of phases, histograms and atoms, and one whose item was deleted is dropped (checked (manual): `objvarorg` § 3.2, § 3.3.6.1; `GSASIIobj` § 5.1 `G2VarObj`; `GSASIImapvars` § 11.3, § 11.6). Scripts set refine flags by label (`{'Mn1': 'X'}`) | not stated. A name "can change to any text string"; `MakeUniqueLabel()` exists, and the documentation does not say it is applied to atoms (checked (manual): help `phaseatoms.html`; `GSASIIobj` § 5.1) | none for atoms; `*` stands only for a phase or histogram number (checked (manual): `commontreeitems.html` § Constraints) |

### Practice adds up to

FullProf's soft distance constraints name atoms by label too: a worked `NDIST` line on the SDPD
mailing list starts with the two atoms' labels (cristal.org/SDPD-list/2004/msg00103.html, read
2026-12-25 through a search summary; the manual's field table was not reached).

Both programs keep a stored reference on its atom through a reorder, by different means. TOPAS
uses the label everywhere a user writes one, restraints and site selections included, and names
parameters by a user-chosen name with no index in it. GSAS-II shows and refines parameters by atom
number, and keeps stored constraints on hidden random ids. Neither manual states what a duplicate
label does. The survey informs WP-2140's choice between label paths and renumbered index paths;
the WP holds the measurement.


## The tuned constants of a search

Surveyed 2026-11-29 for WP-2238's search-heuristic clause (`generality.md` § The rule), one
agent, papers, manuals and documentation. The question is how practice accepts the tuned
constants of an exploratory search (indexing, direct-space solution, solvers elsewhere), and
where it separates a constant that shapes the search from one that decides the answer. The full
survey, with a mark on every claim, is
`docs/wp/2238-hindcast/search-heuristics-practice.md`.

| Topic | Practice | Mark |
|---|---|---|
| How a crystallographic search default is tuned | DASH's three annealing settings were tuned with irace on 40 structures and validated on 61 it never saw, replacing defaults that had stood since 1999 on one dataset (Kabova et al. 2017) | checked (manual) |
| What success means | the share of annealing runs reaching the global minimum, each hit confirmed against the reference structure, with answer quality (RMSD) checked not to drop (Kabova et al. 2017) | checked (manual) |
| Evidence for a default, elsewhere | tune on some instances, test on others never used for the choice; many seeds per instance; check every returned answer (Eggensperger, Lindauer & Hutter 2019 §§ 2.2, 3.1, 4.1, 5.1) | checked (manual) |
| Shapes the search against decides the answer | never tune "parameters that control whether a run is counted as successful (such as the allowed optimality gap)" (Eggensperger et al. 2019 § 5.7). The seventh CSP blind test scored generation apart from ranking (Hunnisett et al. 2024). Machine translation separates search errors from model errors (Stahlberg & Byrne 2019, abstract) | checked (manual) |
| A stop on a limit | always a reported status: Gurobi's TIME_LIMIT, NODE_LIMIT, SOLUTION_LIMIT; a SAT solver's UNKNOWN; DICVOL exhaustive only "within the input limits". No surveyed program counts what a cap discarded | checked (manual) |
| A stochastic search's completeness | none exists, so repeat runs stand in: "if you find repeatedly the same solution, then that should be it" (FOX manual) | checked (manual) |
| An early stop picks the answer | DICVOL06 dropped its stop at the first acceptable cell and scans the whole volume range (ITC Vol. H § 3.4.4.2(c)) | checked (manual) |
| How large a benchmark | DICVOL04 tested on about 140 patterns; running defaults on a hard case is "not correct practice" (Boultif & Louër 2004). Configuration work uses hundreds to thousands. Unsettled | checked (manual) |
| One benchmark is one family | the bethanechol round robin ranks indexing programs for that compound only (Bergmann et al. 2004) | checked (manual) |
| Benchmark drift | benchmarks drift toward problems current methods solve; vary the factor a setting depends on with generated instances (Hooker 1995); refresh benchmarks (Bartz-Beielstein et al. 2020) | checked (manual) |
| Cost | an aggregate that counts failed runs, such as expected running time or PAR10 (Bartz-Beielstein et al. 2020 § 5); evaluations rather than wall clock (COCO) | checked (manual); COCO recall |
| Who approves a search default | no field names a role. Not found | not found |

### Practice adds up to

A search default is accepted on a benchmark of known answers, with every hit checked, tested on
cases the tuning never saw, and measured over many seeds where the search is randomised. A stop
on a limit is a reported status everywhere. Constants that decide what counts as success are kept
apart from those that steer the search, in configuration practice and in blind tests alike.
Recall only, not checked: TOPAS, GSAS-II and EXPO annealing defaults; Johnson (2002); CASP rules.

## A structure-free phase beside a structural one

Surveyed 2026-11-30 for WP-2321.

Evidence labels: **checked (source)** is code read in a source tree, **checked (manual)** is a manual or reference page read, **ran** is a run of the program (none were made), **inferred** is a reading that no page or line states.

| Program | Mixed in one fit | Where the mode is set | The structure-free phase in QPA | PONKCS | Internal standard / amorphous |
|---|---|---|---|---|---|
| TOPAS 9 | Yes. `str`, `hkl_Is`, `xo_Is` and `d_Is` phases sit in one `xdd`. | Per phase, by phase type. In an `hkl_Is` phase, `lebail 1` makes it Le Bail and its absence makes it Pawley. | No weight percent for a non-`str` phase until the user defines one. A `dummy_str` linked to the phase's scale (quant-6.inp), or `MVW(m, v, w)` on an `xo_Is` phase, supplies cell mass and volume. | Not named in the reference. The mechanism exists: `xo_Is` or `hkl_Is` phase, a calibrated mass-volume constant, `dummy_str` link. | `spiked_phase_measured_weight_percent` gives `weight_percent_amorphous`. A `dummy_str` can carry a known amorphous composition. `degree_of_crystallinity` from areas. External standard by macro `K_Factor_*`. |
| GSAS-II 5.8.4 | Yes. Pawley is per phase; Le Bail is per phase-histogram. | Phase > General: "Do Pawley refinement?" (`doPawley`). Phase > Data tab, per histogram: Le Bail button (`LeBail`). | Pawley phase: skipped in the mass-fraction sums. Le Bail phase: no weight fraction printed, but its mass times stored scale still enters the normaliser. | Not found. | Not found. |
| FullProf 8.20 | Yes, by the manual's wording. | Per phase, `Jbt` on line 19 of that phase's block. 2 = profile matching with fixed scale and refined intensities. 3 = fixed relative intensities, refined scale. | `ATZ` (line 19) is a user coefficient for the weight percent. The manual's weight-fraction formula assumes Z, M, V known. For `Jbt` = 2 the manual says nothing. | Not named. `Jbt` = 3 with a fixed intensity file is the nearest mechanism. | No keyword found. |
| MAUD 3.07 | Yes, by the class structure. | Per phase, subordinate model `_riet_structure_factor_extractor` (default "Le Bail"). | Not checked. | Not checked. | Not checked. |

### TOPAS

The Technical Reference calls `str`, `xo_Is`, `d_Is` and `hkl_Is` "phases", and lists them as alternatives inside one `xdd` (**checked (manual)**; reference text near "str, xo_Is, d_Is and hkl_Is are referred to as phases"). The `hkl_Is` phase generates hkl positions from a space group and gives each reflection an intensity parameter that starts at 1. If `lebail` is not defined, those intensities get the refinement code `@`, so the phase is a Pawley phase. With `lebail 1` they are extracted by the Le Bail iteration (**checked (manual)**; entries `hkl_Is` and "Pawley and Le Bail extraction", examples lebail1.inp and pawley1.inp). The choice therefore lives in the phase block. A `str` phase and an `hkl_Is` phase can share a pattern. I did not run a fit to confirm that both appear in one `xdd` without complaint, but the reference describes the phases as interchangeable members of one list (**inferred** for the run, **checked (manual)** for the listing).

Quantification is defined for `str` phases by w_p = Q_p / sum Q, with Q_p = S_p M_p V_p / B_p (S scale, M cell mass, V cell volume, B Brindley factor), (**checked (manual)**, "QUANT Keywords"). The reference states that a phase without lattice parameters or sites needs `cell_volume`, `cell_mass` and `phase_MAC` defined for weight percent to be calculated, and shows `xo_Is` with `MVW(654, 230, 0)` as valid. "This allows for the incorporation of non-structural phases in quantitative analysis" (**checked (manual)**, Brindley section). For `hkl_Is` the reference gives a different route. "If a calibration constant has been determined relating the hkl_Is intensities to the scale parameter of the hkl_Is phase", a `dummy_str` with `scale = hkl_scale;` and `MVW(0,0,0)` carries the quantification (**checked (manual)**, "Quant using hkl_Is or other non-str phases", quant-6.inp). The `dummy_str` mass and volume come from its chemistry and cell, so the calibration constant is folded into the relation between the two scales. The reference does not say how the constant is determined.

PONKCS is absent by name (zero hits for the string in the extracted reference). Bruker's own slides give the TOPAS input for a peaks phase: an `xo_Is` phase with `MVW(394.583, 1.0000, 52.404)`, refinable scale, and fixed `xo` and `I` pairs (**checked (secondary source)**, Bruker slides at the eighth ICDD Pharmaceutical Powder X-ray Diffraction Symposium, listed under Scarlett & Madsen below). In that example the mass slot of `MVW` carries the calibrated product and the volume slot is 1.0.

Internal standard and amorphous content are spelled `spiked_phase_measured_weight_percent` (the known weight percent of the spike in the mixture), which yields `weight_percent_amorphous`, `corrected_weight_percent` and a corrected elemental composition (**checked (manual)**, QUANT keywords and "Amorphous phase composition"). Only one phase per `xdd` may carry the spike. A known amorphous chemistry is described by a `dummy_str` with `Known_Weight_Percent(w)` and `MVW(0,0,0)`. `degree_of_crystallinity` is 100 x crystalline area / (crystalline + amorphous area), with phases marked `amorphous_phase` counted as amorphous. The external-standard method of O'Connor and Raven (1988) is shipped as macros (`K_Factor_MAC_K`, `K_Factor_WP`).

### GSAS-II 5.8.4

Pawley is a phase flag, `General['doPawley']`. Le Bail is a phase-histogram flag, `Phases[p]['Histograms'][h]['LeBail']`. Both are read in `GSASIIstrIO.py:3019-3027`. A Pawley phase sets its Le Bail flag to False ("Pawley supercedes LeBail", line 3020). Any other phase takes the stored per-histogram value (line 3027), so a Le Bail phase and a Rietveld phase can share a histogram, and the same phase can be Le Bail in one histogram and Rietveld in another (**checked (source)**). The forward model uses the flags per phase: `GSASIIstrMath.py:3782-3783` copies the extracted Fobs² into the calculated column when `LeBail` is set, and `GSASIIstrMath.py:4023` runs the structure-factor correction only when neither flag is set (**checked (source)**).

The GUI controls are the "Do Pawley refinement?" checkbox (`GSASIIphsGUI.py:12418`, also `:2357`, in the Pawley sizer) and the "Start Le Bail extraction?" button on the phase's Data tab (`GSASIIddataGUI.py:955-960`, toggle at `:869-879`). Turning Pawley on clears the Le Bail flag in every histogram and the `newLeBail` control (`GSASIIphsGUI.py:2336-2338`, `:12481-12483`) (**checked (source)**). With Le Bail on, the scale ("Phase fraction") control is hidden and its refine flag is forced off (`GSASIIddataGUI.py:989-993`) (**checked (source)**).

Weight fractions come from `calcMassFracs` (`GSASIIstrMath.py:5204-5266`), called at `GSASIIstrIO.py:3601`. The first loop skips magnetic and Pawley phases and sums mass x scale over the rest (`:5224-5232`). It does not test the Le Bail flag. So a Le Bail phase that has atoms contributes its `General['Mass']` (summed from atoms, `GSASIIstrIO.py:2586, 2661`) times its stored, unrefined scale to the normaliser (**checked (source)** for the code path, **inferred** for the effect, since I did not run a mixed fit). The output writer then prints "Performed LeBail extraction" instead of a weight fraction for that phase (`GSASIIstrIO.py:3636-3637`) (**checked (source)**). A guard returns nothing when the mass sum is under 1.0, with the comment "no atoms; probable LeBail" (`:5250`). The Data-tab "Wt. fraction" label has no Le Bail or Pawley test (`GSASIIddataGUI.py:125-129`, via `GSASIIpwd.py:75-93`).

A probable defect: the second loop's Pawley test reads `Phases[phase]` (`GSASIIstrMath.py:5247`) where the loop variable is `phasej`. `phase` is left over from the first loop. If the last phase of the first loop is Pawley, every phase is skipped and no fractions are returned. I did not run it (**checked (source)**, effect **inferred**). Per the project's rule, this belongs in the WP, not fixed anywhere.

No PONKCS, internal-standard or amorphous-content code exists in the `*.py` files of the 5.8.4 tree (**checked (source)**, case-insensitive search for "ponkcs", "internal standard", "amorphous").

### FullProf 8.20

`Jbt` is on line 19 of each phase's block ("Structure factor model and refinement method for the phase", PDF p. 89). Values: 0 Rietveld; 2 profile matching with constant scale and refined intensities; -2 as 2 with |F| in the hkl file; 3 constant relative intensities with refinable scale (requires `Irf` = 2); -3 as 3 with |F| given; 4 rigid body; 5 conical magnetic; 10 and 15 combined cases (**checked (manual)**). Blocks of lines 18 to 46 repeat for every phase (PDF p. 87). The `Dum` flag text covers "some of the phases treated with Profile Matching modes", which assumes a fit with some phases in profile-matching mode and others not (**checked (manual)**, PDF p. 68). `Ias` is forced to 1 "if Jbt=2 for one phase" (PDF p. 68). Together they say that phases with different `Jbt` coexist. I did not run a mixed `.pcr` (**inferred** for "coexist without error").

The manual states the profile-matching procedure: for `Jbt` = 2 the scale is not allowed to vary and all hkl allowed by the space group are included. For `Jbt` = 3 the intensities are fixed and the scale varies, and the run is faster because no structure factors are computed (PDF p. 15) (**checked (manual)**). `Jbt` = -3 with `Irf` = 2 and a file of Fcalc values (`Hkl` = 5 output) is described as a way to do quantitative analysis without recalculating structure factors (PDF p. 11) (**checked (manual)**).

QPA is W_j = S_j Z_j M_j V_j / t_j divided by the same sum over phases, with Brindley factor t (PDF p. 31), and `ATZ` is the per-phase coefficient Z M_w f² / t (PDF p. 91) (**checked (manual)**). The manual's QPA section requires "structure factors must be correctly calculated" (PDF p. 31). It says nothing about a `Jbt` = 2 phase in this sum, where the scale is held. A weight fraction from a profile-matched phase would need the user to supply `ATZ` and a meaningful scale, which `Jbt` = 3 allows (**inferred**). The manual gives no calibration procedure and does not name PONKCS. It has no entry for an amorphous content or an internal standard (zero hits for "amorphous" and "internal standard" in the converted text of all 7095 lines).

### MAUD 3.07

The phase class lists `_riet_structure_factor_extractor` among its subordinate models (`Phase.java:74-75, 102-103`), with `structureFactorExtractorID = 10` (`:141`) and a default of "Le Bail" (`:338`). The Le Bail class is `StructureFactorLeBailExtractor` (`sfm/`), with controls `_riet_lebail_iteration_max`, `_riet_lebail_error_max`, `_riet_lebail_range_factor`, `_riet_lebail_use_bkg`, `_riet_lebail_summation_delta` and `_riet_lebail_use_previous_factors` (**checked (source)**, v3.07). The extractor choice is per phase, so phases with different extractors share one analysis (**inferred** from the class layout). Weight fraction, PONKCS and amorphous handling were not examined.

### Scarlett & Madsen (2006)

Read 2026-11-30 from the PDF in Yue's Zotero library (journal pp. 278-284). No checked conversion existed, so the numbers below are read from the page images and are not cross-checked. Every bias is read off a plot, to about 0.05 wt% (**checked (paper)**).

The method keeps Hill & Howard's (1987) weight fraction, W_α = S_α(ZMV)_α / Σ_k S_k(ZMV)_k (eq. 1, p. 279). It replaces the unknown phase's ZMV with an empirical "phase constant" (p. 279). The unknown is a set of peaks scaled as one entity (p. 279). Where the phase indexes it is an "hkl phase": positions from the cell and space group, intensities from a Le Bail fit of the pure phase (p. 279, p. 281). Where it does not index it is a "peaks phase" from peak fitting, its peak widths tied to one size codeword (p. 281). Intensities measured elsewhere first have the Lorentz-polarisation factor divided out (eqs. 3 and 4, p. 279). The calibration mixture holds weighed amounts W_α of the unknown and W_s of a standard of known structure (eq. 5, p. 280):

(ZMV)_α = (W_α/W_s)·(S_s/S_α)·(ZMV)_s (eq. 6, p. 280).

The constant "has no physical meaning", and TOPAS takes it with V set to 1 (p. 280). For an hkl phase the cell gives V, so (ZM)_α = (W_α/W_s)·(S_s/S_α)·(ZMV)_s/V_α (eq. 9, p. 282). A measured density gives a "true" ZM (eq. 7), and rescaling the intensities by ZM_true/ZM_α is "purely cosmetic" (p. 280). The method needs three things (p. 279): a pure specimen of the phase, or one where it is the main phase; a mixture where the unknown and an internal standard can both be quantified; and an unknown that does not vary much from that specimen.

Example 1 (pp. 280-282) is the IUCr CPD round robin's sample 1. Corundum is the unknown, fluorite a known impurity, and zincite the standard, at 15.25 wt% in mixture 1e. Table I gives 1e's weighed amounts (corundum 55.12, fluorite 29.62, zincite 15.25 wt%) and refined scales (0.352001, 0.004444, 0.015053). It also gives ZM and V for fluorite (312.2, 163.1 Å³) and zincite (162.8, 47.609 Å³). Calibrated on 1e and applied to all eight mixtures, the hkl phase's bias (weighed minus measured) stays within about ±0.35 wt% for all three phases (Fig. 4). The peaks phase stays within about −0.45 to +0.6 wt% (Fig. 5); its largest is corundum at 27 wt%. Example 2 (pp. 282-284) is nontronite, a clay whose published structure misplaces its first peak, calibrated on a 50/50 mixture with corundum. Its bias reaches about 2.1 wt% (Fig. 8), which the authors call "not excessive" given the mineral's variability.

Bruker's slides at the eighth ICDD Pharmaceutical Powder X-ray Diffraction Symposium add one figure, from a secondary source. A blast-furnace slag in three cement mixtures at 25.0, 67.0 and 72.0 wt% was measured at 25.1, 67.2 and 71.7 wt%, with a standard deviation of 0.2 wt% over five runs.

### Practice adds up to

rietx sets the mode per fit (`Refinement.fit(mode=...)`). TOPAS sets it per phase by phase type, GSAS-II per phase (Pawley) or phase-histogram (Le Bail), FullProf per phase (`Jbt`), MAUD per phase (extractor). Four programs mix modes in one fit; none sets it per fit. In both TOPAS and GSAS-II a structure-free phase has no weight fraction of its own accord, so the user supplies the mass and volume (TOPAS) or accepts a normaliser that includes or skips it (GSAS-II).

Not determined:
- Whether TOPAS runs a `str` phase and an `hkl_Is` phase in one `xdd` with no warning (read, not run), and what the GUI shows.
- The GSAS-II effect of a Le Bail phase on the other phases' weight fractions, and the stale-variable behaviour at `GSASIIstrMath.py:5247` (read, not run).
- FullProf's handling of a `Jbt` = 2 phase inside the QPA sum, and whether a mixed-`Jbt` `.pcr` runs cleanly (manual read only).
- MAUD's weight-fraction computation, PONKCS support and amorphous handling.
- How TOPAS users derive the calibration constant in the reference's own words (the reference states a constant "has been determined" without describing it).

## Where overlap sets in, by d

Surveyed 2026-12-08 for WP-2344 (issue #2078), by the implementing session alone. A minor decision, so the search was GSAS-II's source, the IUCr core dictionary and recall. The other five programs were not checked.

| Source | What it reports about overlap | How it bins by d |
|---|---|---|
| rietx | `DataSupport.n_effective_observations`, Altomare et al. (1995)'s overlap-corrected count, and since WP-2344 the same count by d in `DataSupport.shells`. Pawley's overlap groups join adjacent reflections closer than half their mean FWHM (`model.forward.PAWLEY_OVERLAP_FWHM_FRAC`) | ten shells of equal reflection count, largest d first |
| GSAS-II 5.8.4 | No per-d report found. The Dysnomia (MEM) export groups adjacent reflections whose spacing is under `overlap` × FWHM, with `overlap` set to 0.2 or 1.0 by the two GUI initialisers (checked (source): `GSASIIpwd.py:5381-5400`, `GSASIIphsGUI.py:2427`, `GSASIIphsGUI2.py:117-118`) | none |
| EXPO (Altomare et al.) | The program of the paper's authors, which computes M_ind (recall, not checked) | not checked |
| IUCr core dictionary | The `REFLNS_SHELL` category: "reflections divided into shells bounded by d resolution limits", keyed by `_reflns_shell.d_res_low` (largest d) and `_reflns_shell.d_res_high` (smallest d), with counts such as `number_unique_all` per shell (checked (manual): `cif_core.dic` from COMCIFS/cif_core) | the shell limits are the data's, the count of shells is not fixed |
| Single-crystal merging tables | Statistics per resolution shell, the shells usually of roughly equal reflection count and about ten to twenty of them (recall, not checked) | equal count |

### Practice adds up to

The powder programs checked report no overlap table by d. The one statistic the literature gives per reflection is Altomare's fraction, and McCusker et al. (1999) §9 names it as the way to correct the observation count. Binning by d follows the single-crystal habit of resolution shells, and the IUCr dictionary names a shell's limits. The shell count is a reading resolution, not a threshold.

## What a run costs: unasked work, reported time, and a cost that grows

Surveyed 2026-12-08 for WP-2347 (the scaling audit, PR #2106), five agents, one per
subsection, with the quotes the conclusions rest on re-read by the lead. Four questions.
What does a program compute unasked when a fit ends? Does it tell its user where the time
went? How does a project keep a cost from growing between releases? Is an operation's growth
with problem size ever stated, or tested? The session's network reached GitHub and a short
list of documentation hosts, so a paper behind a publisher's site is marked "search excerpt":
a fragment a search returned, not a page read. Source was read at GSAS-II `v5.8.4`, MAUD
`v3.07`, EasyDiffraction `v0.21.1` and cryspy `0.13.0`. The four manual-only programs were
not reached, so their rows rest on search excerpts, on recall, or on a row already in this
file.

### What is computed unasked when a fit ends

| Program | At the end of a refinement, without being asked | On request | Mark |
|---|---|---|---|
| GSAS-II 5.8.4 | Covariance and esds off the last cycle's Hessian, with no rebuild (`GSASIIstrMain.py:396-398`; `GSASIImath.py:402-406`). The list of high correlations and SVD zeros (`GSASIIstrMain.py:408`). One extra profile pass that extracts Fobs² and RF per phase, with no switch (`:440-443`; `GSASIIstrMath.GetFobsSq`). Durbin-Watson, weight fractions and size and strain with esds in the `.lst` (`GSASIIstrIO.py:3631-3652`). Per cycle: χ², λ and a plot refresh only | distances and angles (`GSASIIphsGUI.py:5758`, `GSASIIscriptable.py:5976`) | checked (source) |
| MAUD 3.07 | R factors, esds by one Cholesky back-solve per parameter, phase weight % (`comp/LeastSquareFit.java:968-988`, `:1151-1185`). The correlation matrix is a second full inverse, written under the preference `log_output.saveInFile`, which is on by default (`:994-1149`; `diffr/FilePar.java:2549`) | — | checked (source) |
| EasyDiffraction 0.21.1 | Standard uncertainties from lmfit's `stderr`, pairwise correlations where the engine returned a covariance, R factors and counts (`analysis/analysis.py:2246-2301`). It skips bumps' own post-fit standard errors as "expensive" and builds its own covariance (`analysis/minimizers/bumps.py:269-271`) | the display, which adds Bragg R and flags a value outside its limits (`analysis/fit_helpers/reporting.py:108-201`) | checked (source) |
| cryspy 0.13.0 (RhoChi) | A numerical inverse Hessian for esds and a correlation matrix (`procedure_rhochi/rhochi.py:99-103`, `:178-244`) | — | checked (source) |
| TOPAS | Nothing: no esds without `do_errors` (this file, § The esd of a parameter on a direction the data does not determine). Above about 5 000 parameters the SVD behind the errors can dominate the run, and bootstrap errors are the suggested alternative (TOPAS forum) | errors, `C_matrix_normalized`, bond lengths | checked (manuals) for `do_errors`; search excerpt for the forum |
| FullProf | Esds and reliability factors in the last cycle's listing | the correlation matrix (`Mat=1`, this file, § Correlations against a parameter the data does not determine); an analysis of the refinement (`Ana=1`); distances and angles | checked (manual) for `Mat`; search excerpt of an older manual for `Ana`; recall for distances |
| RIETAN-FP | A listing whose length `NPRINT` sets; distances and angles come from a separate program, ORFFE | — | search excerpt |
| BGMN | Each refined parameter with its esd; a parameter on its limit is left out of the error calculation. A derived quantity gets an error only when declared a `GOAL` | `GOAL` | search excerpt |

The same question in fitting and statistics software outside diffraction:

| Software | By default | A separate call, and what its docs say of the cost | Mark |
|---|---|---|---|
| SciPy `least_squares`, `curve_fit` | `least_squares` returns the Jacobian and no covariance; `curve_fit` returns `pcov` | — | checked (source) |
| lmfit | "standard errors for the fitted variables and correlations between pairs of fitted variables are automatically calculated" (`doc/fitting.rst`) | `conf_interval`, which refits per parameter: "This is substantially slower than using the errors estimated from the covariance matrix, but the results are more robust" (`doc/confidence.rst`) | checked (manual) |
| iminuit (MINUIT) | MIGRAD's own Hesse matrix. At the default strategy an "Extra call to `hesse` after `migrad` is usually superfluous" (`minuit.py`, `Minuit.strategy`) | `minos`: "Running Minos is computationally expensive when there are many fit parameters" (`Minuit.minos`) | checked (source) |
| R `lm` | Coefficients, residuals and the QR. No standard error, t value or R² | `summary.lm` computes them from the stored QR (`lm.R`, `se <- sqrt(diag(R) * resvar)`) | checked (source) |
| statsmodels | A results attribute is computed on first read and cached (`tools/decorators.py`, `cache_readonly`; `rsquared`, `ssr`, `resid` on `RegressionResults`) | — | checked (source); no sentence in its docs |
| CmdStan, CmdStanPy | The sampler prints progress and elapsed time. CmdStanPy checks divergences and tree depth after sampling | R-hat and effective sample size come from `stansummary` or `diagnose`, separate programs run on the output files | checked (manual and source) |

None of these states a diagnostic's cost as a number. iminuit and lmfit state it in words,
and the rest do not state it.

### Whether a program says where its time went

| Program | What it reports | Mark |
|---|---|---|
| rietx (tree 2ad1d923) | Every event carries `t`, and `rietx events` prints seconds and evaluations per stage and per fit from the log (`history/aggregate.py`: `StageTiming`, `RunSummary.fit_seconds`; WP-1322). `fit_end.stage_report_seconds` holds the seconds a `fit(stage_reports=True)` spent building its rungs, and the same view counts that share (WP-1335). A stage's span holds its compile, its solves, its guards and a closing evaluation, with no split between them. A result carries `StageResult.n_iterations` and no seconds. A `report()` called on its own, a verb and a CIF read record nothing, and the work between the last `stage_end` and `fit_end` belongs to no span. `examples/bench_refinement.py` times `fit` and nothing else, at one size per case | checked (source) |
| GSAS-II 5.8.4 | Total and mean per cycle in the `.lst`: "Refinement time = …s, …s/cycle, for N cycles" (`GSASIIstrMain.py:373`), and seconds per cycle on the console. By part of the work (profile, derivatives, Fobs extraction) only under the config `Show_timing`, default False (`config_example.py:187`); the matrix solve has no timer | checked (source) |
| MAUD 3.07 | The total, on stdout (`comp/launchRefine.java:109`); per function evaluation under a debug preference | checked (source) |
| EasyDiffraction 0.21.1 | "Fitting time (s)" in the result (`analysis/categories/fit_result/base.py:81-86`) and cumulative seconds in the live table | checked (source) |
| FullProf, TOPAS, BGMN | FullProf prints a total CPU time at the end of the `.sum`. TOPAS shows elapsed time beside Rwp per iteration. BGMN's `.lst` gives start and end timestamps | search excerpt; recall; search excerpt |
| LAMMPS | Every run ends with a table by category (Pair, Neigh, Comm, Output, Modify, Other): "The MPI task section gives the breakdown of the CPU run time (in seconds) into major categories", with a `%total` column, then counts (neighbours, list builds) (docs § Screen and logfile output) | checked (manual) |
| GROMACS | "At the end of the log file of each run, the 'Real cycle and time accounting' section provides a table with runtime statistics for different parts of the gmx mdrun code". A counter called "Rest" holds "the amount of time not accounted for by any of the counters above", and more than a few percent of it is to be reported to the developers (user guide, § Getting good performance from mdrun) | checked (manual) |
| PETSc | On the option `-log_view`: "Prints an ASCII version of performance data at the program's conclusion", per routine and per user-defined stage, with the floating-point operation count beside the time. "`-log_view` is intended as the primary means of monitoring the performance of PETSc codes". A code adds its own operation count with `PetscLogFlops` (manual, § Profiling) | checked (manual) |
| Quantum ESPRESSO | A report at the end of a `pw.x` run, one line per routine with CPU seconds, wall seconds and a call count | search excerpt |
| CmdStan | "Elapsed Time: 0.007 seconds (Warm-up) 0.017 seconds (Sampling)", per chain, on the console and in the output file | checked (manual) |
| SciPy, lmfit | Evaluation counts (`nfev`, `njev`) on the result and no seconds | checked (manual) for SciPy; search excerpt for lmfit |

### How a project keeps a cost from growing

| Source | What it does or says | Mark |
|---|---|---|
| airspeed velocity (asv) | "a tool for benchmarking Python packages over their lifetime". A benchmark can be parameterised ("run a single benchmark for multiple values of some parameter") and can track peak memory or any number beside time. It "detects statistically significant decreases of performance automatically", and its tuning page asks for "a dedicated benchmarking machine that is not used for anything else" | checked (manual) |
| NumPy, SciPy, pandas | Each keeps an asv suite. NumPy's CI runs `spin bench --quick`, which only checks that the benchmarks execute. SciPy runs them on demand and publishes a dashboard. pandas runs each once in CI to check it works and tracks `main` on a runner: "Benchmarks are not deterministic: running on different hardware, or on the same hardware under different levels of load, can have a big impact on the results". None fails a pull request on a slowdown | checked (manual and CI files) |
| astropy | A maintainer's label starts `asv continuous --factor 1.3` against the base. "the benchmarking on Github Actions will be flaky" and "should only be used as a general guide" | checked (manual) |
| SQLite, "Measuring and Reducing CPU Usage" | "Cachegrind is used to measure performance because it gives answers that are repeatable to 7 or more significant digits. In comparison, actual (wall-clock) run times are scarcely repeatable beyond one significant digit" | checked (manual) |
| The Rust compiler's performance suite | "After every PR is merged, a suite of benchmarks are run against the compiler". Instruction count is "Our most reliable metric. Used to determine the overall result above. However, even this metric can be noisy". A regression is labelled and triaged by a person after the merge. It does not block one | checked (manual and source) |
| CodSpeed | Runs a benchmark once under a simulated CPU and counts, in place of timing, for "consistent, hardware-agnostic performance measurement"; system calls are left out of the figure | checked (manual) |
| BenchmarkTools.jl; Chen & Revels (2016) arXiv:1608.04295 | "The minimum is a robust estimator for the location parameter of the time distribution" (the package manual). The paper's abstract proposes a strategy "robust in the presence of timer error, OS jitter and other environmental fluctuations" | checked (manual); abstract only |
| Mytkowicz, Diwan, Hauswirth & Sweeney (2009) ASPLOS | Measurement bias "is significant and commonplace": an innocuous detail of the setup can reverse a timing comparison, on every architecture and compiler tried. Of 133 surveyed papers none adequately considered it. The remedies are causal analysis and randomising the setup | abstract only |
| Hoefler & Belli (2015) SC15 | "Rule 5: Report if the measurement values are deterministic. For nondeterministic data, report confidence intervals of the measurement." "Rule 9: Document all varying factors and their levels as well as the complete experimental setup". "Rule 11: If possible, show upper performance bounds to facilitate interpretability of the measured results" | checked (manual) |

### An operation's growth, stated and tested

| Source | What it does or says | Mark |
|---|---|---|
| The C++ working draft, [structure.specifications] | Complexity is a listed element of a library function's specification: "the time and/or space complexity of the function". "Complexity requirements specified in the library clauses are upper bounds". A bound is a count of operations: `sort` is O(N log N) comparisons and projections | checked (source of the draft) |
| libc++, `sort.heap/complexity.pass.cpp` | The test counts calls to the comparison and asserts the count against the formula: `LIBCPP_ASSERT(stats.compared <= n * logn)`, for n from 2¹⁰ to 2²⁰. No clock is read | checked (source) |
| Redis; CPython | Each Redis command's page carries a `complexity` field (two commands read). CPython's docs carry a page that "documents the time complexity of various operations on built-in types in CPython" and adds that other implementations may differ | checked (manual) |
| Google Benchmark | "Asymptotic complexity might be calculated for a family of benchmarks": it fits the high-order coefficient to timings over a range of sizes and prints it with the RMS error. A report, with no pass or fail | checked (manual) |
| Goldsmith, Aiken & Wilkerson (2007) ESEC/FSE, "Measuring empirical computational complexity" | Runs a program on workloads of several sizes, counts how often each basic block executes, and fits a linear or a power-law model to count against size. Offered as a profiler that points at the code that scales badly | search excerpt |
| Coppa, Demetrescu & Finocchi (2012) PLDI; Zaparanuks & Hauswirth (2012) PLDI | Profilers that report each routine's cost as a function of its input size (aprof is "designed to help developers discover hidden asymptotic inefficiencies in the code") | tool wiki checked (manual); papers search excerpt |
| Jin, Song, Shi, Scherpelz & Lu (2012) PLDI | A study of about 110 real performance bugs: about two thirds need a large input to show, about two thirds need an input with special features, and almost half need both | search excerpt; figures not verified |
| Packages that assert a fitted bound | `bigO` (Python): `assert_bounds` raises `BigOError`; `big-o-test` (Rust) enforces "a maximum complexity" with retries. Tens of stars each. Nothing of the kind was found in NumPy, SciPy or pandas, whose test code was not searched | checked (manual) |
| Dawson (2019), "O(n^2), again, now in WMI" | "O(n^2) is the sweet spot of badly scaling algorithms: fast enough to make it into production, but slow enough to make things fall down once it gets there" | search excerpt |

### How fast an interactive step answers, and when to optimise

| Source | What it says | Mark |
|---|---|---|
| Nielsen (1993), *Usability Engineering*, as "Response Times: The 3 Important Limits" | 0.1 s is "about the limit for having the user feel that the system is reacting instantaneously", 1 s for the user's flow of thought to stay uninterrupted, 10 s for keeping attention on the dialogue. It builds on Miller (1968), AFIPS FJCC 33, 267 | search excerpt of a page quoting it; Miller not reached |
| Google's RAIL model | 100 ms for a response to feel immediate (this file, § A pattern recalculated while a control moves) | checked (manual) |
| Knuth (1974), Computing Surveys 6, 261 | "We should forget about small efficiencies, say about 97% of the time: premature optimization is the root of all evil. Yet we should not pass up our opportunities in that critical 3%." Programmers' "intuitive guesses fail" on which parts are critical, so they are measured | search excerpt; page not verified |
| Wilson et al. (2014) PLoS Biol. 12, e1001745 | "Optimize software only after it works correctly", with "Use a profiler to identify bottlenecks" | search excerpt |

**The practice.** Five things are settled, and one is left open.

- *Unasked work at the end of a fit is what the last normal matrix gives for almost nothing.*
  Esds and R factors are universal bar TOPAS, where even errors are requested. A correlation
  list appears where it is a by-product. The one unasked step found that costs a model
  evaluation is GSAS-II's Fobs² pass. Anything that refits (profile intervals, bootstrap
  errors) or walks the structure (distances and angles) is a separate call, and where its docs
  mention the cost they say it in words.
- *A program reports its own time.* Each refinement and simulation program read prints a
  total. The fitting libraries (SciPy, lmfit) return evaluation counts and no seconds. The
  simulation codes go further and
  print a table by part of the work with every run, with counts beside the seconds, and GROMACS
  adds the remainder no counter claimed. Among the Rietveld programs only GSAS-II splits its
  time, behind a debug switch and without the solve.
- *A timed benchmark is read by a person. It does not gate a change.* NumPy, SciPy and pandas
  track timings and none fails a pull request on one. astropy compares only when a maintainer
  asks, and calls the result a guide. Their own docs give the reason: a clock on shared
  hardware is not repeatable. This is what
  `tests/CLAUDE.md` § Budgets in tests already rules.
- *Where a number is trusted, it is a count.* SQLite steers its optimisation by simulated
  cycle counts. The Rust project reports instruction counts on each change and triages after
  the merge; it does not gate on them.
- *An operation's growth is stated as an upper bound on a count, and tested by counting.* The
  C++ library states it per function and libc++ asserts the count against the formula, through
  a comparison it injects, at sizes up to 2²⁰. One test file was read. A slope
  fitted to measurements over several sizes is established as a profiler's report (Goldsmith,
  Google Benchmark). As a test assertion it was found only in small packages, one of which
  retries. The bug study's finding is the reason a fast test tier cannot see the defect: most
  such bugs need a large input.
- *Left open: what a default diagnostic pass may cost.* No program surveyed runs anything like
  rietx's guards and report unasked, so none sets a level for them. The nearest precedents are
  GSAS-II's one extra profile pass and the rule above that a refit is requested.

Where rietx stands against these (checked (source), tree 2ad1d923): `rietx events` gives a
fit's seconds by stage and the share its stage reports took. It has no split inside a stage,
and no seconds for a report called on its own, a verb or a read. Its bench times the fit alone at
one size per case. Its cost tests assert counts (`n_iterations`, the memo counters), which is
the practice. For threads in a pool of fits see § Inner threads in a process pool.

Not determined:
- Whether FullProf, TOPAS, RIETAN-FP or BGMN prints a time by part of the work (manuals not
  reached).
- The papers marked search excerpt, and the page of Knuth's sentence.
- Whether astropy's benchmark job is a required check.

## A rigid body on a special position during a structure search

Surveyed 2026-12-09 for WP-2342 (issue #2070), one agent with source reads, manual reads and web search. Source was read for GSAS-II 5.8.4 (`GSASIImath.py`, `GSASIIphsGUI.py`, `GSASIIspc.py`), DASH (ccdc-opensource/dash on GitHub, `src/`), FOX/ObjCryst++ (vincefn/objcryst, `Crystal.cpp`, `Crystal.h`; GPL, described only) and GALLOP (mspillman/gallop; GPL, described only). The TOPAS Technical Reference v9 was read from topas-academic.com. The EXPO2014 help PDF, the PyXtal and Genarris 2.0 preprints, the GLEE paper's Europe PMC full text and the SHELXL online manual were read. No paper was held in the Zotero library, and journals.iucr.org refused every fetch. The question has four parts. Can a rigid or semi-rigid body sit on a special position while a global search runs, and how are its origin and orientation held there? What happens to a body that the site's symmetry does not map onto itself? Does the user name the site, or does the program find the sites the body fits? What does the search hand to Rietveld refinement: the body with its pose, or free atoms? A site stabiliser below means the site-symmetry group G_s, and |G_s| its order (2 for an inversion centre, a mirror or a twofold axis).

| Program | On a special position during the search | A body the site does not fix | Which site | What refinement receives | Mark |
|---|---|---|---|---|---|
| rietx refinement (for comparison) | The origin moves on the site's free directions. The rotation moves in the axial-vector subspace the stabiliser keeps, so 0, 1 or 3 turns | Refused at full occupancy: `RIGID_BODY_NOT_INVARIANT` for a member atom on an element the origin is not on, `RIGID_BODY_IMAGE_OVERLAP` for a body that straddles an element. Accepted when the occupancies in one place sum to 1 or less (1/\|G_s\| each), or when the atoms carry a `disorder_group` | The user declares it, by where the origin is | Not applicable: this is the refinement side. rietx's direct-space search hands over free atoms and drops every rigid body (`solve/workflow.py:489-503`) | checked (source): `params/vector.py:2380-2500`, `schemas/structure.py:857` |
| DASH | Yes, by the user's hand. Each search parameter has a "Fixed" box, so the origin's fractional coordinates can be held on the element. "Restrict rotation around a single axis" replaces the four quaternion parameters by one angle about an axis the user gives (two atoms, a fractional direction, or the normal to a plane of three atoms). The rotation centre may be a named atom instead of the centre of mass, which the source calls "necessary if atom on special position" | No invariance check was found in the files read. Each Z-matrix atom carries its own occupancy, so the user sets 1/\|G_s\|. A DASH-solved structure (pamoic acid in C2/c, half a molecule on a twofold axis) fixed two origin coordinates and set the occupancy to 0.5 | The user declares it | Free atoms. Before a TOPAS or RIETAN export, a helper (`special_positions`, tolerance 0.15) finds atoms on special positions, and DASH writes distance, angle and plane restraints from the Z-matrix | checked (source): `ZMVAR.f90:92-99`, `read_one_zm.f90:74-79`, `SA_main.f90:77-79, 246-340`, `dash_gui_resources.rc:2287, 2449`, `External_RR.f90:527-577`, `TOPAS.f90:722-739`. Pamoic acid: secondary, search excerpt of Haynes et al. (2006), Acta Cryst. E62, o1170 |
| FOX / ObjCryst++ | The body roams on the general position. The "Dynamical Occupancy Correction" sets each atom's occupancy to 1/(1 + its summed overlap with same-type atoms) at every cost evaluation, so n coincident atoms each count 1/n. The manual says atoms "must not be locked on a special position". It is recommended for inorganic work and called "useless" for molecules, since molecules on special positions are "extremely rare" | No separate treatment. An asymmetric molecule on an inversion centre overlaps its image only where same-type atoms coincide, so the correction applies atom by atom (inferred) | Neither declared nor enumerated. The site emerges from the search | Free atoms. The CIF export writes each scattering component and skips one closer than a minimum distance to an earlier one | checked (source and manual): `Crystal.h:79-86, 278`; `Crystal.cpp:777-839` (`CalcDynPopCorr`, default overlap distance 1 Å), `1235-1345` (`CIFOutput`); FOX `faq.rst` "How can I take into account Special Positions?", `manual-crystal.rst:36` |
| GALLOP | No. Every Z-matrix gets three position and four quaternion parameters. The README says lines 1-3 of the Z-matrix are ignored, and line 3 holds DASH's rotation-centre atom | Not addressed. A per-atom occupancy column (12) is read, so 0.5 can be entered by hand (inferred) | not found | A CIF of the best structure (free atoms) | checked (source and manual): `README.md` § Z-matrix format and § saving CIFs; `tensor_prep.py` (3 + 4 + torsion parameters per fragment). Spillman & Shankland (2021) not reached |
| TOPAS | No special-position mode in the search. A rigid body's translations (`ta tb tc`) and rotations (`qa qb qc`, or `rotate` about a line) are each refinable or fixed, so a user can hold the origin on an element and rotate about one axis by hand (inferred from the syntax). `occ_merge` rewrites the occupancy of listed sites as 1/(1 + intersecting fractional volumes) of spheres of radius `occ_merge_radius`, "useful during structure solution for merging rigid bodies such as octahedra" and "for identifying special positions". `no_self_interaction` on `ai_anti_bump` is "useful when a general position is used to describe a special position" | No separate treatment found. `occ_merge` acts on any listed sites | Neither declared nor enumerated in the manual | The same input file is refined, so the rigid body and its parameters stay (inferred). Sites in `occ_merge` take their final merged occupancy | checked (manual): Technical Reference v9 § 6.2 keywords `occ_merge`, `ai_anti_bump`, `box_interaction`; § 17 Rigid bodies (operations list); § 5.17 Simulated annealing; § 11.14 |
| GSAS-II 5.8.4 MC/SA | Yes, by the user's hand. Each origin coordinate of a rigid body has its own vary flag and range. Orientation is varied as angle and axis ("AV"), as the angle about a fixed axis only ("A"), or not at all. A flag chooses whether the body rotates about its centre or its first atom | Each atom's weight is its number of unique images at the starting position divided by the largest such number. It is computed once before the run and not updated. All images are summed, duplicates included ("dups. OK") | The user declares it | Free atoms: "Move MC/SA solution to atom list" adds each atom of the solution to the phase | checked (source): `GSASIImath.py:5642-5686` (`getRBparms`), `5688-5692` (`GetAtomM`), `5818`, `5890`, `5907`; `GSASIIspc.py:2174` (`GenAtom` returns unique positions); `GSASIIphsGUI.py:11841` (choices " ", "A", "AV"), `12260-12266` (`OnMCSAmove`); `GSASIIdataGUI.py:7749` |
| EXPO2014 | The body roams. Each fragment's external degrees of freedom (position, orientation) have refine boxes and bounds. A "Dynamical Occupancy Correction" (DOC), off by default, detects atoms on special positions and atoms that share a position, for the atoms the user ticks | Not addressed in the help | DOC finds the site. The program's site describes Z' < 1 as half a molecule or less when molecular symmetry coincides with a crystallographic element | Atoms. Rietveld refinement applies symmetry constraints automatically and offers bond, angle and plane restraints read from the model's connectivity | checked (manual): EXPO2014 help PDF pp. 70-71 (External DOF, DOC), p. 76 (`doc` command), pp. 81-82 (Rietveld, constraints). Z' < 1 sentence: secondary, search excerpt of the EXPO web page |
| PowderSolve, Endeavour, PSSP | not found. Endeavour combines the pattern difference with a potential energy (Putz, Schön & Jansen 1999). WinPSSP writes CIF atoms for GSAS (search excerpt) | not found | not found | PSSP: CIF atoms (secondary) | not found: papers not reached |

How the crystal-structure-prediction (CSP) generators and single-crystal refinement handle the same case:

| Program or field | Practice | Mark |
|---|---|---|
| PyXtal (Fredericks et al. 2021) | For each Wyckoff position, finds the molecule's orientations whose symmetry axes map onto the site's, then checks each site operation maps the rotated molecule onto itself. It stores 0, 1 or 3 rotational degrees of freedom per orientation (two axes fix it, one leaves a rotation about that axis). A site with no valid orientation is never offered, "since symmetry-breaking WPs do not have any valid orientations". The user may also name the sites | checked (manual): arXiv 1911.11123v1 § 2.1.5, p. 5 |
| Genarris 2.0 (Tom et al. 2020) | Enumerates compatible special positions automatically within a tolerance. A placement is compatible when the number of overlapping images equals the site order. The molecule is then symmetrised by averaging its overlapping images. On an inversion centre it rotates freely about its centre of mass, on a twofold axis about the axis. Quotes Pidcock, Motherwell & Cole (2003): 70.1 % of molecular crystals in the CSD have molecules on general positions only, and 2, m and 1̄ are the commonest sites | checked (manual): arXiv 1909.10629v1 § 2.3.1, p. 12. The CSD figure is secondary |
| GLEE quasi-random CSP (Case et al. 2016) | Whole molecules on general positions only. An observed structure with a molecule on a symmetry element is searched in the subgroup "after removing space group symmetry elements that correspond to intramolecular symmetry" | checked (manual): J. Chem. Theory Comput. 12, 910, § 3, Europe PMC full text |
| SHELXL (single-crystal refinement) | A negative `PART` number suppresses special-position constraints and bonds to symmetry images. The manual's use is "a solvent molecule disordered on a special position of higher symmetry than the molecule can take (e.g. a toluene molecule on an inversion center)" | checked (manual): SHELXL online manual, `PART n sof` |

### Practice adds up to

A1. Among powder structure-solution programs, two answers exist and neither constrains the pose by the site's symmetry automatically. DASH and GSAS-II let the user fix the origin's coordinates and cut the rotation to one angle about a user-given axis. FOX, EXPO and TOPAS let the body roam on the general position and correct the scattering of coincident atoms by a dynamic occupancy. FOX's documentation calls the correction useless for molecules, and EXPO's is off by default. GALLOP offers neither. No program read builds the site's free directions or the stabiliser's invariant rotations from the space group. The CSP generators PyXtal and Genarris do: they derive the allowed orientations and rotational freedom per Wyckoff position, which matches rietx refinement's construction.

A2. No structure-solution program read refuses a body the site does not fix, and none checks invariance. A disordered body is entered by hand as occupancy 0.5 (DASH's per-atom column, GSAS-II's multiplicity weight), or emerges from the occupancy correction. The refinement literature treats the case as disorder: SHELXL's negative `PART` exists for a molecule on a site of higher symmetry than its own, at reduced occupancy. PyXtal and Genarris drop any site the molecule cannot fix exactly, so a CSP search never produces the disordered case.

A3. The powder programs leave the site to the user (DASH, GSAS-II, TOPAS) or to the occupancy correction (FOX, EXPO). The CSP generators enumerate: PyXtal and Genarris test every Wyckoff position against the molecule's point group. GLEE instead removes the coinciding element and searches the subgroup on the general position.

A4. Every program read hands free atoms to refinement except TOPAS, where search and refinement share one input file. DASH adds geometric restraints and runs its own special-position detection on the atoms. EXPO offers restraints from connectivity. GSAS-II and FOX pass the atoms alone.

**Papers to ask for.**
- David et al. (2006), J. Appl. Cryst. 39, 910: whether DASH's paper states a rule for special positions beyond the source's controls.
- Favre-Nicolin & Černý (2002), J. Appl. Cryst. 35, 734: the published definition and test of the dynamical occupancy correction.
- Spillman & Shankland (2021), CrystEngComm 23, 6481 (citation from recall): whether GALLOP states its special-position limitation.
- Haynes et al. (2006), Acta Cryst. E62, o1170: the exact DASH setup for half a molecule on a twofold axis (only a search excerpt was read).
- Engel et al. (1999), J. Appl. Cryst. 32, 1169 (PowderSolve), Putz, Schön & Jansen (1999), J. Appl. Cryst. 32, 864 (Endeavour), Pagola & Stephens (2010), J. Appl. Cryst. 43, 370 (PSSP): whether any of the three handles a special position.
- Pidcock, Motherwell & Cole (2003), Acta Cryst. B59, 634: the CSD frequencies of molecular site symmetries, read here only through Genarris.

## Which content sits on which site during a search

Surveyed 2026-12-09 for WP-2342 (issue #2071, with the reporter's follow-up #2084), one agent with source trees, manuals, web search and page fetches. Source was read for GSAS-II 5.8.4, ObjCryst++ (FOX, `master` tarball), icet/mchammer, CLEASE, SOD, PORMAKE, ToBaCCo 3.0 and AuToGraFS (`master`). Manuals were read for TOPAS (Technical Reference v9), ATAT (manual PDF, 99 pages), RMCProfile (v6.7.9), LAMMPS and MCCCS Towhee. The Zotero library held none of the papers below. The question is how a search changes which species or which rigid group sits on a site. It covers five parts. B1 asks whether a move swaps two sites' contents or changes one site's content. B2 asks where the candidate contents and the composition are declared, and whether the composition is held exactly by swaps or loosely by a chemical potential or a window. B3 asks which sites may exchange. B4 asks whether an empty site is a content like any other. B5 asks how a group's pose is kept when the new content differs in size or shape. GPL and closed codes are described, never copied.

| Program or field | Exchange or change move | Where contents and composition are declared | Which sites may exchange | A vacancy | Pose across a change of size | Mark |
|---|---|---|---|---|---|---|
| rietx search (for comparison) | A swap. With probability `exchange` (the caller's), two free sites of one class holding different species trade their coordinates. No identity change, and no exchange for a fragment | A free site's species on its unit. The composition route places exact counts per species on every site-class assignment and races them | Free sites of one site class | Not a content. Each unit carries one fixed occupancy | Not applicable (atoms) | checked (source): `solve/moves.py:265-271, 342-384`, `solve/workflow.py:653-680` |
| FOX / ObjCryst++ | A swap. With probability 0.02 a move exchanges the x, y, z of two scatterers picked at random; the other 98 % are ordinary random steps. No identity change | The crystal's fixed list of scatterers (atoms, molecules, polyhedra). The swap conserves it exactly | Any two scatterers in the crystal, whatever their species, kind or size | Not a content. Occupancy is a per-scatterer parameter | Each scatterer keeps its own orientation and internal geometry; only the origins trade places. A molecule's origin is its centre atom when one is set | checked (source): `Crystal.cpp:1199-1227`, `Molecule.h:1060-1065`; the orientation rule is inferred from only x, y, z being set |
| GSAS-II 5.8.4 MC/SA | None. Each model object carries a fixed atom type or rigid-body id | Per object, in the MC/SA model list | Not applicable | Not a content | Not applicable | checked (source): `GSASIImath.py:5626-5640` (only position, orientation, torsion and MD terms enter `varyList`), `:5700-5720` |
| TOPAS v9 | None found. Searched for swap, exchange, permut, interchang | Species sharing sites are refined as continuous occupancies, tied by equations so that each site and each species sums to 1 (`occ-constrain.inp`) | Any sites the user ties | `occ_merge` sets the occupancy of overlapping sites to 1/(1 + overlap) during a search, after Favre-Nicolin & Černý (2002) | Not applicable. Any parameter can carry `val_on_continue = Rand(...)`, so a user equation could switch contents. No example does | checked (manual): BCCG section (`occ-constrain.inp` example), `occ_merge` keyword, `val_on_continue`; the equation route is inferred |
| Endeavour | Exchange of two atoms of different elements among the Monte Carlo moves | Cell contents: composition and the number of formula units | not determined | not determined | Not applicable (atoms) | recall; vendor page checked (manual) for the input only; Putz, Schön & Jansen (1999) not reached |
| EXPO, DASH, GALLOP, ESPOIR | None known; their moves act on positions, orientations and torsions | Fixed fragment list | Not applicable | Not a content | Not applicable | recall |
| FOCUS (zeolites) | None known. It searches for T-atom positions only | T atoms of one kind | Not applicable | Not applicable | Not applicable | recall |
| MOF structure solution from powder | not found. TRUMOF-1 (a disordered MOF) was analysed by hand over linker arrangements, with no exchange move | not found | not found | not found | not found | secondary: search excerpt of the TRUMOF-1 paper |
| ATAT `emc2` / `memc2` | `emc2` is semi-grand canonical: one site flips its species, accepted with the chemical-potential difference. `-cm` runs canonical at a set composition `-x` | Lattice file: each site lists the species it may hold. `memc2` reads linear composition constraints (`conccons.in`) and makes multi-site flips to keep them | Sites whose lists hold both species | A species: `Va` or `Vac` in the site list | Not applicable (point species on lattice sites) | checked (manual): §5.4 p. 24; man pages p. 36 (Va), p. 42 (`-cm`), p. 63 (`conccons.in`) |
| icet / mchammer | Canonical swap of two sites holding different species. Semi-grand canonical flip of one site, accepted with Δμ. Variance-constrained flip (VCSGC) adds κN(c + φ/2)², a soft window on the mean and spread of the composition | `ClusterSpace(chemical_symbols=...)`: a list of allowed species per site. Composition comes from the start configuration (canonical) or from Δμ or φ, κ | Inside one sublattice only. A sublattice is every site with the same allowed-species list, not a symmetry orbit | A species: `X` in the allowed list | Not applicable | checked (source): `thermodynamic_base_ensemble.py:130-294`, `semi_grand_canonical_ensemble.py:16-41`, `vcsgc_ensemble.py:16-51`, `core/sublattices.py:21-134`; docs `sqs_generation.rst:116` |
| CLEASE | `RandomSwap` of two sites of different symbols; `RandomFlip` and `RandomFlipWithinBasis` for one site | `RandomFlipWithinBasis` takes symbols per basis. `Concentration` takes linear equality and lower-bound constraints on composition (`A_eq`, `A_lb`) | Any two sites unless `ConstrainSwapByBasis` restricts swaps to one basis | A species: `X` in a basis list | Not applicable | checked (source): `trial_move_generator.py:191-335`, `constraints/constrain_swap_by_basis.py`, `settings/concentration.py:30-110`; whether MC reads `Concentration` was not checked |
| SOD | Enumerates every symmetry-distinct configuration. `mcsod` swaps one occupied site for one empty site | `INSOD`: target species, exact substitution counts (`nsubs`), and the replacing contents (`newsymbol`), which may be molecules (`@NAME`) | All sites of the target parent species in the supercell; symmetry only removes duplicates | A content: `%Symbol` in `newsymbol`; the site is omitted | A molecule is placed with its centre of mass on the site and a uniformly random orientation, drawn afresh per site | checked (source and manual): `docs/enumeration.rst:170-192`, `docs/cpme_mc.rst:229`, `examples/example13/INSOD` |
| enumlib (Hart & Forcade) | Enumeration, no moves | Per-site allowed labels (since 2011). All concentrations, a range, or a fixed one | Sites whose label sets allow it | A label like any other | Not applicable | checked (manual): README lines 5-16, 58-59; the vacancy row is inferred |
| RMCProfile | A swap of two atoms' positions, at `SWAP_PROBABILITY`. `SWAP_MULTI` sets a probability per pair of types | `SWAP_ATOMS` lists the atom types that may swap. Composition is the box's and is conserved | Any two atoms of the listed types in the box | not found | Not applicable (atoms). Polyhedral restraints do not support swaps | checked (manual): v6.7.9 §2.8 p. 14-15, keyword table p. 61; "any two in the box" inferred from §2.8 |
| LAMMPS `fix atom/swap` | Canonical swap of two listed types; `semi-grand yes` changes one atom's type, weighted by `mu` | `types` keyword; `mu` per type under semi-grand | Any atoms of the listed types, or only inside a `region` | Not handled; insertion is `fix gcmc` | Position kept (inferred). The manual warns against swapping atoms that belong to molecules | checked (manual): docs.lammps.org `fix_atom_swap` |
| Molecular mixtures (Kofke & Glandt 1988; Panagiotopoulos 1989; Martin & Siepmann 1997) | Semi-grand: one molecule changes identity, weighted by fugacity fractions. Gibbs ensemble: two molecules of different types exchange identity across boxes | Molecule types and their fugacity fractions or numbers | Any molecules of the declared types | Not applicable | Kofke & Glandt: point particles at fixed position. Martin & Siepmann's "swatch": keeps the atoms common to both molecules in place and regrows the rest by configurational bias | recall; the swatch rule secondary (a later paper's summary) |
| MCCCS Towhee | `pm1boxcomswitch`: two molecules of different types exchange their centres of mass | `pm1comswpair` gives a probability per pair of molecule types | Any molecules of an enabled type pair | Not applicable | Each molecule keeps its conformation and moves to the other's centre of mass | checked (manual): `towhee_input` v6.2; conformation kept is inferred |
| PORMAKE (MOF assembly) | Assembly, no moves. A slot holds the building block given to it | Per slot, or per node and edge type (`make_bbs_by_type`) | Not applicable | A content: an edge slot given `None` is a direct node-to-node bond | The edge block is rotated (Kabsch) so its two connection points lie along the two nodes' connection points, centred at their midpoint. The cell is then scaled to fit | checked (source): `builder.py:73-92, 342-373, 507-544`, `locator.py:59-88` |
| ToBaCCo 3.0 | Combinatorial: every assignment of library edges to the net's edge types (`COMBINATORIAL_EDGE_ASSIGNMENT`) | The `edges/` directory; one edge per edge type | Per edge type of the net, not per edge | A content: `ntn_edge.cif` (node-to-node) in the edge library | Connection vectors scaled to the edge length and superposed by SVD onto the edge's ends | checked (source): `tobacco.py:164-174`, `place_bbs.py:233-256`, `configuration.py:8` |
| AuToGraFS (`master`) | Assembly, no moves | `mappings`: slot index to fragment | Not applicable | A content: a slot mapped to `None` places nothing | Hungarian assignment plus Kabsch rotation of the fragment's arm directions onto the slot's | checked (source): `alignment.py:1-25`, `tests/test_empty_slots.py:1-55` |

### Practice adds up to

B1. Among the powder structure-solution programs read in source, one has an exchange move. FOX swaps the positions of two scatterers in 2 % of moves, and no read program changes one site's content. TOPAS treats shared sites as continuous occupancies tied by equations. GSAS-II fixes each object's identity. Outside diffraction both moves are standard. Swap and identity change are the two basic moves in alloy Monte Carlo, in RMCProfile, in LAMMPS and in mixture simulation. B2. The candidate contents are declared per site or per sublattice as a list (ATAT, icet, CLEASE, SOD, enumlib). A swap conserves the composition exactly. A flip changes it, held by a chemical-potential difference (ATAT, icet, LAMMPS) or by a soft window on mean and variance (icet's VCSGC). ATAT's `memc2` and CLEASE's `Concentration` accept linear composition constraints. B3. No code requires the exchanging sites to share a symmetry orbit. icet groups sites by identical allowed-species lists. CLEASE swaps across bases unless told otherwise. FOX, RMCProfile and LAMMPS allow any two objects of the listed kinds. ToBaCCo is the exception in its own way, since it assigns one edge per symmetry class of edge. B4. Every code that models an empty site makes it a content in the same list as the species: `Va` (ATAT), `X` (icet, CLEASE), `%` (SOD), `ntn_edge` (ToBaCCo), `None` (PORMAKE, AuToGraFS). None found makes it a separate kind of site. B5. Three rules for a pose across a change of content appear. FOX and Towhee keep each object's own orientation and trade only positions or centres. SOD re-draws the orientation at random. MOF assembly codes align the new block's connection points to the anchors by a Kabsch or SVD superposition. Martin & Siepmann's swatch keeps the atoms the two molecules share and regrows the rest.

### Papers to ask for

- Putz, Schön & Jansen (1999), J. Appl. Cryst. 32, 864: whether Endeavour's moves include an exchange of two atoms, and its rate. IUCr returned 403.
- Favre-Nicolin & Černý (2002), J. Appl. Cryst. 35, 734: whether FOX documents the 2 % scatterer swap and its purpose.
- Kofke & Glandt (1988), Mol. Phys. 64, 1105: the semi-grand identity-change move as published.
- Martin & Siepmann (1997), J. Am. Chem. Soc. 119, 8921: the swatch move's rule for keeping the shared atoms of two different molecules.
- Grau-Crespo et al. (2007), J. Phys.: Condens. Matter 19, 256201: SOD's original site and composition declaration.

## Fixed parameters, strategies and loaded calibrations

Surveyed 2026-12-06 for WP-2335 and moved here by WP-2341 (a refine setting with three values: refine, fixed, or left to the plan), one agent. GSAS-II 5.8.4 source read (checked (source)). MAUD read in its v3.07 source on GitHub (checked (source)). FullProf 8.20 manual and shipped IRFs read on disk, TOPAS 5 Technical Reference and User's Manual read as PDFs (checked (manual)). HighScore Plus rests on course slides; BGMN on the sections above and recall.

| Program | Who marks a parameter refined | Can a strategy free one the user fixed | A loaded calibration arrives |
|---|---|---|---|
| TOPAS 5 | a name or `@` refines; `!` or a bare number fixes; a macro's code argument does the same (TR §2.1, §11.4.1) | no strategy; `quick_refine_remove` drops a parameter for one cycle only | with the codes written in the INP or PAR file (UM pp.25-26) |
| GSAS-II 5.8.4 | the refine flag; a Hold overrides a set flag (`GSASIImapvars.py:1973`) | scripting `set` frees any cleared flag but not a Hold; a sequential run never sets flags | every flag False, zero and widths included (`GSASIIfiles.py:531`) |
| FullProf 8.20 | codeword; 0 is fixed | no run changes a code | the IRF has no codewords, so the instrument cannot refine; zero keeps its `.pcr` codeword (manual ll.3595-3614) |
| MAUD 3.07 | free flag per parameter | yes: the wizard fixes everything, then frees whole categories, the zero among them; only a bound parameter is kept (`FilePar.java:2340-2431`, `Parameter.java:739`) | the loaded instrument's own flags, until the wizard runs |
| HighScore Plus | Refine tick in Refinement Control | automatic steps switch parameter types on and off; whether they override an unticked one: not checked | not checked |
| BGMN with Profex | a `PARAM=` declaration | the automatic stages act within declared parameters (recall) | the ray-traced device function has no refinable width |

GSAS-II alone labels why a parameter is not refined. Its LS-parameters dialog marks each one R, C or F, where F is frozen by the program after leaving its limits (`GSASIIctrlGUI.py:5287-5291`). A Hold carries its reason, such as "User supplied" or "In rigid body", printed under "Parameters set as Hold" (`GSASIImapvars.py:1587-1593`). An unticked flag carries no reason.
MAUD stores four states: manual fixed, manual free, manual bound and automatic bound (`Parameter.java:66-69`). Its wizard protects the bound states and not the fixed one.
How a step of a recipe fixes or frees a parameter is § A stage that fixes a parameter. How a user loads a set of flags written for one instrument is § A named set of starting values, limits and refine flags.

### Practice adds up to

In TOPAS, FullProf and GSAS-II the user's marks are the only authority, and no step of the program frees a parameter the user fixed. MAUD's wizard is the exception: it frees whole categories over the user's fixes, the zero included. GSAS-II and FullProf deliver a loaded calibration fixed, GSAS-II by clearing every flag and FullProf by giving the IRF no codewords. TOPAS delivers it as the file was written. Only GSAS-II separates a parameter the program froze from one the user left unticked, and it shows the difference.

## Disordered guest or solvent in a framework's pores

Surveyed 2026-12-09 for WP-2343 (issue #2072), three agents. Source was read for GSAS-II 5.8.4, ObjCryst++ (FOX, `febca1f`), DASH (`2c09db6`), GALLOP (`afaf30f`) and cctbx (`cctbx_project` `4be5a80`). ObjCryst++ and GALLOP are GPL, so they are described only. Manuals were read for FullProf 8.20, RIETAN-FP 3.12 and the TOPAS Technical Reference (the web page, whose header reads "Version X"). MAUD 3.07 was read as class names and strings in `Maud.jar` only. EXPO2014 was searched on the web, and its help PDF was not read. Of the papers, McCusker et al. (1999), Hartmann et al. (2011), Momma et al. (2013) and Lee et al. (2018) were read in full, and Carrington et al. (2014) and Poręba et al. (2022) through a page fetch's summary. The rest are abstracts or search excerpts and are marked so. The Zotero library held metadata for several targets and the text of none.

The question has four parts. How do programs and published work model guest or solvent content that is disordered in a framework's pores (a MOF, a zeolite, a clathrate host)? Does the term enter the structure factor or the background? During a structure search, is a solvent mask recomputed from the trial model? How is the guest's electron count reported, and what independent measurement checks it? Three forms are compared. Form (a) is a pseudo-atom at a pore centre with a refined occupancy and a large B, or a scatterer whose form factor is smeared (a uniform sphere, a spherical shell, a rotationally averaged molecule). Form (b) is a flat solvent mask, the structure factor of uniform density filling the voids, or Babinet's correction, which subtracts a smoothed copy of the model. Form (c) is a broad background term for content that is not periodic.

| Program or source | (a) | (b) | (c) | Mark |
|---|---|---|---|---|
| GSAS-II 5.8.4 | An ordinary atom with occupancy and a large Uiso. A spinning rigid body: shells of spherical harmonics on a dummy `Q` atom, with the L = 0 term N·f·sin(QR)/(QR), for molecules whose atoms "do not have specific locations" | Babinet: `BabA`·exp(−`BabU`·8π²s²) subtracted from every atom's f before the phase sum, per histogram and phase, powder Rietveld only. The help text says it is for protein solvent and "probably makes no sense in most any other application" | "Debye diffuse scattering" background terms A·f²·sin(qR)/(qR)·exp(−Uq²), for amorphous material | checked (source): `GSASIIstrMath.py:438-570` (`MakeSpHarmFF`), `:1287-1288` (Babinet); `GSASIIpwd.py:1066-1086`; `help/phasedata.html:1614`; `help/commontreeitems.html:2118` |
| FullProf 8.20 | Special form factors by atom type: `SPHS` (sphere), `SPHE`, `SASH` (spherical-harmonic shells, "well adapted to nearly free molecular rotations"), `ELLI`, `DISK`; radius and coefficients refine. Also a user-tabulated f(sinθ/λ). The worked example is C60 | not found | `Nba=-1`: Σ BC_j sin(Qr_j)/(Qr_j) beside the polynomial, six refinable distances | checked (manual): pdf pp. 45, 58, 69, 79, 86, 101-104 |
| TOPAS (Technical Reference, web) | `site` with refined `occ` and `beq`. `f0` may be an equation of `D_spacing`, so a smeared form factor can be written by hand; no named sphere or shell | not found (searched: Babinet, solvent, squeeze, mask, pore) | General `bkg` and `xo_Is` peaks; no term tied to a length | checked (manual): § "Refining on f0, f' and f''" |
| MAUD 3.07 | `AtomSite` with occupancy and B; `Fragment` | not found | Background peaks (`BkgPeak`) | checked (class and string names only) |
| RIETAN-FP 3.12 | Ordinary atoms. MEM-based pattern fitting (MPF) replaces the unknown part by voxel density, refined in REMEDY cycles. Its example finds residual water in the β cages of dehydrated Na-LTA at occupancy 0.028 | not found | not found | checked (manual): § 14.6 (p. 121, Fig. 14.2), § 14.7.2 |
| FOX / ObjCryst++ | `ScatteringPowerSphere`: a uniform sphere of one electron scaled by occupancy, sin(x)/x, radius limits 3-5 Å, for "a disordered fullerene". Also maximum-likelihood "ghost atoms" | none | none | checked (source and manual): `ScatteringPowerSphere.cpp:126-127`, `manual-crystal.rst:51, 64` |
| DASH, GALLOP, EXPO2014 | none; a solvent molecule is an extra fragment in the search | none | none | DASH and GALLOP: not found (repository grep). EXPO2014: not found (web search only) |
| cctbx flat bulk solvent (macromolecular) | — | F_model = k_total·(F_calc + k_sol·exp(−B_sol s²)·F_mask). The mask is the region beyond the atoms' radii plus a solvent radius, then shrunk (0.95 and 0.7 Å since 2026-11). k_sol in 0-0.6 e/Å³ and B_sol in 0-300 Å² by grid search, then minimisation. The mask is recomputed only when the mean atom shift exceeds 0.1 Å | — | checked (source): `mmtbx/masks/__init__.py:22-66, 471-479`; `bulk_solvent_and_scaling.py:142-157`; `cctbx/masks/around_atoms.h:25-45` |
| cctbx mosaic, cctbx squeeze | — | Mosaic: one occupancy per isolated void, voids under 50 Å³ emptied (Afonine et al. 2024, not read). Squeeze: the mask plus the thresholded difference density inside it, reporting electrons and void volume, with no esd | — | checked (source): `mmtbx/bulk_solvent/mosaic.py:1-25`, `squeeze.py:1-25, 409` |
| PLATON SQUEEZE / BYPASS (single crystal), Olex2 mask | — | The difference density in solvent-accessible voids (probe about 1.2 Å) is back-transformed and added to F_calc. Nothing refines. Electrons and volume are reported per void, with no esd | — | checked (manual, secondary): PLATON help `pla119.htm`; course slides on Olex2. The papers were not read |
| Powder literature: zeolites | Extra-framework water and cations as partly occupied O and cation sites. McCusker et al. (1999) § 6: low-angle intensities are "particularly sensitive to the presence or absence of nonframework species"; set the scale from high angles, keep all the data, and read the low-angle misfit through a difference Fourier map | none found | none found | checked (paper) for McCusker; search excerpts for the zeolite papers |
| Powder literature: MOFs and gas loading | Difference Fourier, then a located molecule as a rigid body or restrained atoms. MEM/Rietveld locates O2 in CPL-1 (Kitaura et al. 2002) | none found; no powder paper applies SQUEEZE or a mask | none found | checked (summary) for Carrington et al. (2014); Kitaura secondary |
| Powder literature: clathrate hydrates | Discrete many-site disorder models, chosen by a Hamilton R-ratio test at 10 %. Occupancy correlates with the guest's displacement through the scale, and data to sinθ/λ above 1.0 Å⁻¹ separate them | none | none | checked (paper): Hartmann et al. (2011), arXiv 1511.03921 |
| Powder literature: proteins | — | Babinet's correction in protein powder refinement (Von Dreele 1999) | — | recall and search excerpt; GSAS-II's term confirms it exists |

**What a framework-only fit gets wrong.** McCusker et al. (1999, § 6) place the guest's signal at low angle. Hartmann et al. (2011) report the occupancy, the guest's displacement and the scale correlating. Lee et al. (2018) show guest disorder raising the framework's Wilson B from 5.4 to 28.6 Å² in a single-crystal MOF on cooling. No paper read quotes the bias a framework-only powder fit carries in its scale or its framework B. The direction expected, a scale and framework B values pulled down, is inferred here. WP-2343's simulation measured it.

**Independent checks of a guest count.** An adsorption isotherm (the O2 count in CPL-1 by MEM/Rietveld against 77 K isotherms), gravimetric loading, TGA mass loss and elemental analysis (zeolite water), and ¹³C NMR (Takeya et al. 2010, hydrate cage occupancy). These are secondary or abstract-level except the CPL-1 case, read through Carrington et al. (2014). No paper read compares a powder refinement's guest count with TGA with an uncertainty on both sides. The one quantitative single-crystal SQUEEZE check found is a critique: about 3 electrons per cell found against roughly 768 expected (Poręba et al. 2022).

### Practice adds up to

Every program models disordered pore content in the structure factor, and the form every program offers is (a). An ordinary atom with refined occupancy and a large B is available everywhere, rietx included, and is what the zeolite and MOF powder literature uses, located through a difference Fourier map (McCusker et al. 1999, § 6). A smeared form factor is offered by three programs, FullProf's `SPHS` and `SASH`, GSAS-II's spinning rigid body and FOX's sphere, and TOPAS allows one by equation. All three are documented for rotating molecules and fullerenes, and no powder paper read refines a guest with one. Form (b) is macromolecular and single-crystal practice. No powder program offers a void mask. The one powder relative is GSAS-II's Babinet term, which its own help limits to protein solvent. In that practice the mask is recomputed from the model only after the atoms have moved by more than 0.1 Å on average, and no structure-search code computes a mask at all. Form (c) exists in GSAS-II and FullProf as sin(Qr)/(Qr) background terms for amorphous content. Being background, it cannot change the relative Bragg intensities that pore content changes. Every source that reports a guest electron count reports it with no esd, as electrons and volume per void.

### Papers to ask for

- van der Sluis & Spek (1990), *Acta Cryst.* A46, 194-201, and Spek (2015), *Acta Cryst.* C71, 9-18: what BYPASS and SQUEEZE compute and report, and whether either was tried on powder data.
- Von Dreele (1999), *J. Appl. Cryst.* 32, 1084, and Margiolaki & Wright (2008), *Acta Cryst.* A64, 169-180: the Babinet correction in powder refinement, and its stated limits.
- Jiang & Brünger (1994), *J. Mol. Biol.* 243, 100; Fokine & Urzhumtsev (2002), *Acta Cryst.* D58, 1387; Moews & Kretsinger (1975), *J. Mol. Biol.* 91, 201: the flat and Babinet solvent models as published, and why the flat model is preferred.
- Yakovenko et al. (2014), *Cryst. Growth Des.* 14, 5397: difference envelope density for guests from powder data (Zotero holds metadata only).
- Kitaura et al. (2002), *Science* 298, 2358, and Takeya et al. (2010), *J. Am. Chem. Soc.* 132, 524-531: a guest count from powder data checked against an isotherm and against NMR.
- Afonine et al. (2024), *Protein Sci.* 33, e4909: one occupancy per void (mosaic).

## Named calibration standards, and a user's own

Surveyed 2026-12-09 for WP-2358. The question: does any program ship a library of named calibrants (an entry such as "SRM 660c" carrying the standard's certified cell), what does an entry hold, which step uses it, how does a user add their own, and is a certified cell corrected for temperature. Sources: GSAS-II 5.8.4 code, pyFAI main (MIT), Dioptas docs only (GPL), FullProf and RIETAN-FP manuals, MAUD 3.07's example file, the NIST SRM 660c certificate. TOPAS, BGMN and Profex were not checked beyond recall.

| Program | The library, in its own words | What an entry holds | Which step uses it | A user's own calibrant | Temperature | What the result records |
|---|---|---|---|---|---|---|
| rietx (since WP-2358) | `rx.Structure.from_standard("SRM 640c")`. Twelve NIST names: 640c to 640g, 660a, 660c, the four oxides of 674b, 676a (listed by `rx.capabilities().standards`). checked (source). | The certified cell with its uncertainty and temperature, the certificate and its uses, the atoms, and the size and strain the certificate states, held fixed on the phase. 674b's sizes are quoted and not applied, since its own line list contradicts them. checked (source), `src/rietx/data/nist_srm.json`. | The instrument profile, the zero and the wavelength, by `instrument_calibrate` on a powder pattern. checked (source). | A cell and a space group by Pawley, or any CIF or Structure, its cell fixed. checked (source). | None. The certificate's temperature is carried. checked (source). | The phase's name, its fixed cell, and the widths the certificate set (`STANDARD_WIDTH_HELD`). checked (source). |
| GSAS-II 5.8.4 | Dictionary `Calibrants` (ImageCalibrants.py:61-85) with keys `'LaB6  SRM660'`, `660a` to `660c`; `'Si    SRM640c'` to `640f`; `'CeO2  SRM674b'`; `'Al2O3 SRM676a'`; `'MgO  @ 298K'`; `'Ni   @ 298K'`, `@ 80K`; `'NaCl @ 298K'`; `'Pt   @ 298K'`; `'Ag behenate'`; `'LaB6 & CeO2'`. checked (source). | A tuple: Bravais number, space group (may be empty), cell as six numbers, lines to skip, limits (dmin, pixel limit, cutoff), optional absent-line list (lines 5-28). No uncertainty, certificate or use class. | 2D image calibration: rings are drawn from the entry (GSASIIimage.py:1004-1040; GSASIIimgGUI.py:1616-1650). Powder calibration is separate: `DoCalibInst` fits Lam and Zero against d-calc from the user's own indexed peaks, with no entry (GSASIIpwd.py:2230; GSASIIpwdGUI.py:2605-2629). checked (source). | A file `UserCalibrants.py` with `Calibrants={...}` in the same tuple form, in the install directory or `~/.GSASII`. A duplicate key overrides (ImageCalibrants.py:44-56, 88-108; UserCalibrants.py.example). Minimum: Bravais number, cell, skip count, limits. checked (source). | None as a field. Temperature lives in the key text, and Ni at 80 K and 100 K are separate keys with separate cells. checked (source). | Only the key string `data['calibrant']`, plus skip and limits (GSASIIimgGUI.py:1616-1622). The cell is looked up again at run time. A missing key warns (GSASIIimage.py:1009). checked (source). |
| pyFAI (main) | `CALIBRANT_FACTORY`: names of `.D` files in src/pyFAI/resources/calibration, about 40, among them `LaB6_SRM660a` to `660c`, `Si_SRM640` to `640e`, `alpha_Al2O3_SRM676a_2015`, `CeO2`, `Cr2O3`, `TiO2`, `ZnO`, `AgBh`. checked (source). | A `.D` text file. Comment header `# Calibrant:`, `# Cell:` (with space group), `# Ref:` (certificate name or URL), then one line per reflection: d in Å, `(h k l)`, multiplicity, relative intensity (calibrant_config.py:116-126). The code uses the d list. The cell is only a comment. No uncertainty or use class. checked (source). | 2D image geometry (pyFAI-calib2, Jupyter calibration). Not profile fitting. checked (source and manual), calibration.rst. | Three routes. A `.D` file by path (`Calibrant(filename)`, `calib2 -c FILE`). A d list in memory (`Calibrant(dspacing=[...])`). A cell, via `Cell.cubic(4.156826).save(name, doi=..., dmin=...)` or `.to_calibrant()` (cell.py:405-445; make_calibrant tutorial). Minimum: a d list, or a cell. The registry scans only the package directory. checked (source and manual). | None for standards. An optional `eos` field (thermal and pressure terms, 298 K reference) serves high-pressure materials (calibrant_config.py:48, 125). checked (source). | The `.poni` file may carry an extra key `Calibrant` (ponifile.py:71), read back by calib2 (app/calib2.py:395). A name or path, not the cell. checked (source). |
| Dioptas | A drop-down. The manual names none except LaB6 in a figure caption. checked (manual). | Not stated. Inferred: pyFAI-style d lists. | 2D image calibration. checked (manual). | A text file of d-spacings in `dioptas/resources/calibrants`, seen after a restart. checked (manual). | Not mentioned. checked (manual). | Saves a pyFAI `.poni`. The manual says to choose the calibrant again after loading one. checked (manual). |
| MAUD 3.07 | No library found in the bundle's jars by file name. checked (source). | The shipped `LCLS_CeO2_calibration.par` holds CeO2 as an ordinary phase: space group, cell a = 5.4116 with min and max bounds. checked (source). | Image geometry and instrument terms, refined with the phase in one analysis. checked (source). | Add a phase. Inferred. | None seen. checked (source). | The analysis file, with no calibrant name. checked (source). |
| EasyDiffraction | No library. A code search of easyscience/diffraction-lib for "calibrant" gave 0 hits, checked (source, by search). | n/a | n/a | n/a | n/a | n/a |
| FullProf | No library. The example `lab6.irf` is headed "Obtained from LaB6 powder" over a table of 2θ, HG, HL; `LaB6rx.pcr` is a normal phase. checked (source and manual), FullProf_Manual.pdf, section on `MYRESOL.irf`. | A resolution file of profile numbers: no cell, no certificate. checked (source). | Instrument profile, fed back as a resolution file. checked (manual). | Any phase with its cell fixed. checked (manual). | None. checked (manual). | The `.pcr` names the resolution file. checked (manual). |
| RIETAN-FP | No library. Section 3.11.3 advises Si (SRM 640d) mixed in, or SRM 640 or 660 alone, with its lattice parameters fixed "at a certificated value" while t0 to t3 refine. checked (manual). | An ordinary phase. checked (manual). | Zero and peak shift (3.11.3); line widths for size and strain analysis, kept as `instrument.gpd` (13.4.1, 13.4.2). checked (manual). | The same as any phase. checked (manual). | None stated. checked (manual). | Input and output files only. Inferred. |
| TOPAS, BGMN, Profex | Not checked: no TOPAS Technical Reference or Profex manual on disk. Recall: no named calibrant library in TOPAS. Recall. | Not checked. | Instrument profile (fundamental parameters or measured). Recall. | A structure block or file. Recall. | Not checked. | Not checked. |

The NIST certificate for SRM 660c (checked, manual, tsapps.nist.gov/srmext/certificates/660c.pdf) states the use as "calibration of diffraction line positions and line shapes". It certifies a = 0.415 682 6 nm, expanded uncertainty (k = 2) 0.000 008 nm, at 22.5 °C. NIST adjusted the refined value to 22.5 °C with the LaB6 thermal expansion of Sirota et al. The certificates for SRM 640c to 640g and 660a, read 2026-12-23 (checked, manual, same site, superseded editions under `certificates/archives/`), state one use, line position and line shape, at 22.5 °C. SRM 674b (ZnO, TiO2, Cr2O3 and CeO2) and 676a (Al2O3) are internal standards for quantitative analysis, and their cells are certified at 22.5 °C too (2017 and 2012 revisions). GSAS-II's entry for 676a is 55 ppm below the certified a and 41 ppm below c. NIST fits a size-broadening term of the powder's own when it calibrates its diffractometer on 660c, and keeps it out of the instrument (640e certificate, p. 2). Recall: SRM 1976 (Al2O3 plate) is an intensity standard.

### Practice adds up to

A calibrant is a name that maps to a cell or to a d-spacing list. No program checked stores the certified uncertainty beside it.

GSAS-II and pyFAI keep each certificate edition (SRM 660a, 660b, 660c) as a separate name, because the certified cell changed between editions.

Programs that calibrate a 2D image (GSAS-II, pyFAI, Dioptas) ship a library. Programs that refine a powder profile (FullProf, RIETAN-FP, MAUD, TOPAS by recall) ship none, and the user fits the standard as an ordinary phase with its cell fixed.

Custom entries are easy. GSAS-II takes a Python file with a cell. pyFAI takes a d list or a cell. Dioptas takes a d list in a folder. The minimum is a cell or a d list.

No program checked corrects a certified cell for temperature. GSAS-II writes the temperature into the key text. pyFAI has an equation-of-state field only for high-pressure materials.

No program checked marks an entry as a line-position or a line-profile standard, and none records the certificate edition in a result beyond a name string.

## Calibrating λ, zero and the resolution on a synchrotron standard

Surveyed 2026-12-09 for WP-2358. The question: how an established program or beamline calibrates a synchrotron (or monochromated constant-wavelength) powder diffractometer on a line-position standard such as SRM 640c Si or SRM 660a LaB6. For each: what it frees together, in what order, whether the standard's cell is held at its certified value, which standard serves λ and which the resolution, whether λ and zero (or displacement) are noted as correlated, and who decides that λ is refinable. Sources read: GSAS-II 5.8.4 source (`GSASIIpwd.py`, `GSASIIpwdGUI.py`, `defaultIparms.py`) and its bundled help page `help/powderinst.html`, with the CW and TOF calibration tutorials on the GSAS-II tutorial site; the TOPAS 9 Technical Reference text and the 11-BM TOPAS LaB6 input printed on the 11-BM wiki; the FullProf 8.x manual with its shipped `IRF_Files/`; the RIETAN-FP 3.12 manual; the 11-BM web pages (data formats, calibration sample, standards data); the NIST SRM 660c certification paper; Fitch (2004, open access at NIST); Thompson, Cox & Hastings (1987, from the local corpus). Not held: Wang et al. 2008, Lee et al. 2008, Thompson et al. 2009 (Diamond I11), Wallwork et al. 2007 (record in Zotero, no file). Not checked: BGMN, MAUD, a GSAS-II synchrotron calibration tutorial (none found), I11 and ESRF calibration procedures.

| Program | What a calibration frees together | The standard's cell | Which standard serves λ, which the resolution | λ against zero or displacement | Who decides λ is refinable |
|---|---|---|---|---|---|
| rietx (since WP-2358) | `instrument_calibrate` frees, stage by stage: scale and background; zero, sample displacement and λ; W; U, V, X, Y; emission-line weights and S/L, with H/L tied to it where no slit height is declared (GSAS-II's one SH/L, WP-2012); Biso. λ stays put where the instrument fixes it, as an anode's name does, or where the standard's cell is not fixed. The capillary offsets stay fixed unless a goniometer radius is declared and a plan frees them (checked (source), `strategy/staged.py`, `schemas/instrument.py`) | Never freed by the preset; a free λ beside a free cell is refused (checked (source), `ParameterTable.check_wavelength_against_cell`) | One plan for both jobs. Every Lorentzian width goes to the instrument, except the size and strain a library standard's certificate states, which stay on the phase (checked (source)) | `HIGH_CORRELATION` and `FLAT_DIRECTION` report a pair the data cannot separate (checked (source)) | The instrument and the cell. `instrument_calibrate` frees an undecided λ against a fixed cell (checked (source), `strategy/calibration.py`) |
| GSAS-II 5.8.4 | Calibrate fits peak positions first: Lam, Zero and Shift (Bragg-Brentano) or DisplaceX/Y (Debye-Scherrer), each only if its flag is on. Then Gaussian U, V, W alone. Alpha and beta only for types A and B. X, Y and SH/L are not in this routine (checked (source), `GSASIIpwd.py:2279-2330, 2557-2600`) | Fixed. Peaks are indexed against the standard's cell and the d-spacings are held (checked (source), `:2235-2240`). The CW tutorial starts with the certified a = 4.15689 Å (SRM 660b) and later refines the lattice, saying this "should not be needed for a standard" (checked (web page)) | The help page says to fit the instrument terms "only to calibration materials" and not to refit them on samples (checked (manual), `help/powderinst.html:1605`). The tutorial uses LaB6 for the profile. No λ standard is named (checked (web page)) | A warning in the help only: "combining refinement of Lam (wavelength) and lattice parameter" may be unstable (checked (manual), `powderinst.html:1647`). `DoCalibInst` has no check (checked (source)). The Lam and Shift derivatives are different functions of 2θ, so the pair is separable on a wide range (inferred) | The user's flag. A single `Lam` gets a Refine box. A Kα1/Kα2 pair (`Lam1`, `Lam2`) has none. Every flag is False on load (checked (source), `GSASIIpwdGUI.py:2980-3009`, `GSASIIstrIO.py:3851`) |
| TOPAS 9 | No calibration routine. The user writes an INP. `lo` is an equation, so `@` makes it refinable. `calculate_Lam` refits the reference wavelength to the peak of the emission profile (checked (manual), `lam` keyword, § 6) | The user's choice. The only calibration INP found, 11-BM's LaB6 fit, holds `cell_a` and `cell_volume` without `@` (checked (web page)) | Not stated in the manual. 11-BM's example fits LaB6 for the profile (checked (web page)) | Not discussed in the manual (not found: `Zero_Error`, `Specimen_Displacement` are listed in § 22.1.7 with no caveat) | The user. The 11-BM LaB6 INP holds `lo 0.413850` and refines `Zero_Error(@)`, `Strain_L/G`, `CS_L/G`, `beq`, scale; the page calls the file outdated (checked (web page)) |
| FullProf | Zero, Sycos (displacement), Sysin (transparency), Lambda, each with its own codeword on one line; U, V, W, X, Y, Z; asymmetry. No sequence is prescribed (checked (manual), p. 83 of the PDF) | "Cell parameters should be fixed if wavelength is to be refined" (checked (manual), p. 83) | The manual says to refine "a standard pattern with no sample broadening" first and keep the result in a resolution file (checked (manual), p. 15). `readme_irf.inf` repeats this. Shipped IRFs for ID31, SNBL and SLS carry LaB6 profiles and the λ they were measured at (checked (shipped files)) | Cell versus λ only, as above. Zero against Sycos is not discussed (not found) | The user's codeword. "Only a single wavelength can be refined" (checked (manual), p. 83) |
| RIETAN-FP 3.12 | Peak-shift terms t0 to t3 refined with the standard's lattice fixed at its certified value. In a sample refinement only t0 is refined (checked (manual), § 3.11.3, p. 41) | Fixed at the certified value (checked (manual), p. 41) | Si SRM 640 or LaB6 SRM 660 serve as the instrument standard for profile terms (checked (manual), § 13.4.1, p. 111) | "t0 to t3 and lattice parameters are highly correlated"; refine them "very carefully, e.g., by mixing standard reference materials such as Si" (checked (manual), p. 41) | Wavelength refinement: not found |
| APS 11-BM | The beamline, not the user, calibrates. A Rietveld refinement "performed regularly" on an Si (SRM 640c) and Al2O3 (SRM 676) mix gives, per detector, offset, sensitivity and λ; the Si lattice constant sets λ (checked (web page)). The merged pattern has a zero offset of exactly 0° and one λ in the header (checked (web page)) | Si held at its certificate value (a = 5.431230 Å after the 2013 revision of 640d, per the wiki's calibration-sample page, which names 640d where the data page names 640c) (checked (web page)) | Si/Al2O3 for λ and zero. LaB6 660a (and NAC, Na2Ca3Al2F14) for the profile. The wiki says 676a is "*not* the primary SRM for lattice and peak profile analysis" (checked (web page)) | Not discussed. The beamline removes the pair by fixing both before the user sees the data (inferred) | The beamline. A user holds λ and zero and refines the profile. The shipped GSAS-II set is Lam 0.413263, Zero 0, U 1.163, V -0.126, W 0.063, X 0, Y 0, SH/L 0.002 (checked (source), `defaultIparms.py:39-45`) |
| ESRF BM16/ID31 and Diamond I11 | The procedure is not stated in the sources reached. Fitch (2004) says peak positions are "accurate and reproducible to a few tenths of a millidegree" and uses Na2Ca3Al2F14 for the FWHM (checked (paper)). The I11 abstract names Si, quartz and LaB6 as the standards (checked (web page)) | Not found | LaB6 for the profile (ID31 IRF headers) (checked (shipped files)). λ: not found | Not found | Not found |
| BGMN, MAUD | not checked | not checked | not checked | not checked | not checked |

### Practice adds up to

Calibration is a separate run on a standard, and its output is a set of values the sample run then holds. GSAS-II says so in its help, FullProf in its IRF note, RIETAN-FP in § 3.11.3, and 11-BM does it for the user. Thompson, Cox & Hastings (1987, p. 2) did the same by hand: λ = 1.4885 Å came from a Ni standard just before the run.

The standard's cell is held at its certified value in every procedure found. Two programs say why. FullProf says to fix the cell when λ is refined (PDF p. 83). RIETAN-FP says the shift terms and the lattice are "highly correlated" (PDF p. 41). The GSAS-II CW tutorial frees the lattice late and notes it should not be needed.

Programs leave λ to the user's flag. GSAS-II, TOPAS and FullProf do not decide from the radiation type whether λ is refinable. The one place the type matters is GSAS-II's Kα pair, which has no Lam flag. No program found frees λ on its own for a synchrotron.

The beamline route removes the question. 11-BM fixes λ and zero in the merged data (zero offset 0°, one λ in the header) from a Si/Al2O3 refinement, and the user refines the profile. Wavelength drift is real at this level: 11-BM quotes about 0.003 % between detectors, and Thompson et al. saw 0.0005 Å over one storage-ring fill (1987, pp. 3-4). They absorbed it with small zero-point steps.

λ and zero are not warned against each other by any source found. The warnings are about λ with the cell, and shift terms with the cell. For a standard with the cell held, that leaves λ, zero and displacement or capillary offset as three terms that all move peaks, with different 2θ dependences: zero constant, displacement as cosθ (GSAS-II) or cos 2θ and sin 2θ (FullProf Sycos, Sysin), λ as tanθ (inferred from `GSASIIpwd.py:2443-2447`).

The resolution is fitted second and fixed after. GSAS-II fits positions, then U, V, W (X, Y and SH/L are outside its Calibrate). The NIST SRM 660c certification fits instrument terms in a global fit, fixes them, then fits the certified lattice (checked (paper)). In both, the cell stays at its certified value while the instrument terms are fitted.

Line-position and line-profile standards are one family in NIST's own words: SRM 660c is "used primarily for calibrating powder diffractometers with respect to line position and line shape". Si and LaB6 are both used for λ and for the profile. 11-BM splits the jobs: Si/Al2O3 for λ, LaB6 and NAC for the profile.

## How close a site must be to count as on a special position

Surveyed 2026-12-13 for WP-2006 § Rulings 18 (reversed by Yue the same day), one agent with source and manual reads. The question: how far from a special position a site may sit and still be read as on it, in what units the distance is measured, and whether the program moves the site or reads its occupancy. Source was read for GSAS-II 5.8.4 (`GSASIIspc.py`, `GSASIIlattice.py`, `GSASIIphsGUI.py`, `G2phase_CIF.py`), gemmi 0.7.5 (`small.hpp`, `unitcell.hpp`), cctbx (`sgtbx/site_symmetry.cpp`, `crystal/__init__.py`) and pymatgen-core (`io/cif.py`). The SHELXL and CRYSTALS online manuals, the TOPAS Technical Reference v9 § 20.8, the FullProf manual and the VESTA manual ch. 6 were read. Olex2, JANA and Mercury were not checked.

| Program | Reach | Units | What happens to the site | Mark |
|---|---|---|---|---|
| rietx | `symmetry.SITE_TOL` = 1e-4: an operation fixes the site when it moves every coordinate by at most 1e-4 (inclusive, relative slack 1e-9). On a mirror the site may sit 5e-5 off | fractional, per coordinate | snapped to the mean of the images the operations admit, and `SITE_SNAPPED_TO_SPECIAL_POSITION` reports it. A CIF row with a stated multiplicity snaps up to 1e-3 (`CIF_STATED_MULTIPLICITY_SNAP_TOL`) | checked (source) |
| GSAS-II 5.8.4 | `GenAtom` compares images with `np.allclose(..., atol=2e-4)` (`GSASIIspc.py:2236, 2239`). `fixtrighex` snaps 1/3 and 2/3 in trigonal and hexagonal Laue classes at 2e-4 (`:2196-2199`). The same 2e-4 recurs in `GSASIIlattice.GetUnique:1234`, the phase GUI's fill-cell (`GSASIIphsGUI.py:1376-1378`) and the drawing's duplicate test (`:7645`) | fractional, per coordinate (`allclose`'s default rtol 1e-5 also applies) | not moved, except `fixtrighex`. The CIF importer warns only when a stated multiplicity differs (`G2phase_CIF.py:571-578`). Occupancy is not read | checked (source) |
| pymatgen-core | `site_tolerance` 1e-4, strict `<` (`io/cif.py`, `_pbc_match_matrix`, l. 1605-1613); `frac_tolerance` 1e-4 rounds 0.3333 to 1/3 (l. 616) | fractional, per coordinate | duplicate images dropped greedily (l. 646-660), no snap. Occupancy is checked afterwards only for a sum above 1 (l. 1239) | checked (source) |
| TOPAS v9 | unique positions compared "with a tolerance in fractional coordinates of 10^-15"; 1/3 is entered as an equation | fractional | exact equality only. `occ_merge` is an opt-in occupancy rewrite over spheres in Å | checked (manual), § 20.8 |
| FullProf | no detection in refinement. The user supplies Occ = chemical occupancy × m/M | none | the user's | checked (manual) |
| gemmi 0.7.5 | `UnitCell.is_special_position` default `max_dist` 0.8 Å; `get_all_unit_cell_sites` merges images under 0.4 Å; `change_occupancies_to_crystallographic(max_dist=0.4)` divides occupancy by mates + 1 | Cartesian, image to site | merged or occupancy divided. rietx calls none of these | checked (source) |
| cctbx | `min_distance_sym_equiv` 0.5 Å (`crystal/__init__.py:365, 608`) | Cartesian, image to site | snapped to `special_op * site`; `assert_min_distance_sym_equiv` raises when the result is inconsistent | checked (source) |
| SHELXL | `SPEC del` default 0.2 Å: an atom within `del` is "adjusted so that it lies exactly on the special position", and its constraints are generated. A negative `PART` suppresses them for a disordered molecule | Cartesian | snapped, unless the user declares disorder | checked (manual) |
| CRYSTALS | `\SPECIAL TOLERANCE` default 0.6 Å; LIST 23 constrains by default and updates the parameters "to make them exact". The primer says to inhibit checking or reduce the tolerance for disordered structures | Cartesian | snapped, unless the user turns it off | checked (manual), 7.9 and primer 8.1 |
| PLATON ADDSYM | 0.25 Å | Cartesian | a report | checked (paper), secondary: AFLOW-SYM, arXiv 1802.07977 |
| spglib | `symprec`; pymatgen's `SpacegroupAnalyzer` default 0.01 Å | Cartesian | a symmetry finder, not a site test | recall |
| VESTA | duplicate threshold a user input in Å, default not stated | Cartesian | merged | checked (manual), ch. 6 |

### Practice adds up to

Two families measure the distance differently. Structure-model libraries and GSAS-II compare fractional coordinates per axis, at 1e-4 (pymatgen) or 2e-4 (GSAS-II). Single-crystal programs and symmetry tools compare a Cartesian distance, at 0.2 to 0.8 Å, with snapping on. TOPAS compares to 1e-15 and leaves special values to the user's equations.

1e-4 per coordinate covers a coordinate printed to four decimals, since rounding moves it by at most 5e-5. Two coordinates rounded independently can move a relation such as x + y by up to 1e-4.

No program checked decides between a special site and a split pair by occupancy. SHELXL (negative `PART`) and CRYSTALS (inhibited checking) leave disorder across a special position to the user's declaration.

Rietx's own evidence on the reach, measured 2026-12-13 on the PR #2205 branch: of 550 sites in 25 CIF blocks and 8 project files on disk, none falls between 1e-4 and 2e-4 of a special position. The one case that sat there was a synthetic hematite-shaped fixture, 2e-4 off x + y = 3/2. Its file states multiplicity 6, so the stated-multiplicity snap reads it correctly at 1e-4. On that evidence Yue kept `SITE_TOL` at 1e-4 (WP-2006 § Rulings 18).

## A floating origin along a polar axis

Surveyed 2026-12-14 for WP-2029 task 5 (issue #727), by one ghostshift runner. The question has three parts. In a space group with a polar axis (P 2₁, P 6₃ m c, Cc, P 1), the whole structure can slide along the axis without changing any intensity. What does each program do by default when every coordinate along that axis is refined: fix one atom, restrain a centroid, warn, or leave it free? What does the user see? And what happens when the phase is tied to another phase? Source was read for GSAS-II 5.8.4 (`GSASIIspc.py`, `GSASIIphsGUI.py`, `GSASIIstrIO.py`, `GSASIImath.py`, `GSASIIstrMain.py`, `help/commontreeitems.html`), cryspy 0.13.0 with EasyDiffraction 0.21.1, and the string tables of `Maud.jar` 3.07. Manuals read: TOPAS Technical Reference v9, the FullProf 8.20 manual with its rigid-body and commands PDFs, the RIETAN-FP 3.12 manual, the BGMN manual (2005), the Jana2020 change log and refinement-keys sheet, and the SHELXL online manual. Flack & Schwarzenbach (1988) was read from the local corpus. Searched for: "polar", "floating", "origin", "singular". The Jana2006/2020 manual, the CRYSTALS manual and GSAS-I were not reached.

| Program | Default with every coordinate along the polar axis refined | What the user sees | A phase tied to another | Mark |
|---|---|---|---|---|
| rietx (today) | Nothing fixes the origin: `Phase.floating_origin` defaults to `None`. Two fixes are opt-in. `"hold"` holds the first atom coordinate the slide moves, and `"centroid"` adds Flack & Schwarzenbach's restraint row | `ORIGIN_NOT_FIXED` (warning) where a freed column reaches an unfixed direction, plus `FLAT_DIRECTION`. Under TRF the pair walked to z ≈ 21 000 on zincite (WP-1912) | A tie to another phase makes the joint shift the test (`_origin_floats(..., phase=)`, #2218). Two tied `"centroid"` phases are refused (`model.origin.check_origin_ties`, ruled 2026-12-15) | checked (source): `schemas/structure.py:1950`, `params/vector.py:4099`, `refine.py:10183-10279` |
| GSAS-II 5.8.4 | Nothing fixes it. `SGpolar` finds the polar axes when the space group is read, and no refinement code reads the result. The help says to place a Hold on one atom's coordinate along the axis "to keep the structure from drifting" | A warning on the Atoms tab's status bar ("Warning: The location of the origin is arbitrary in" and the axis), and the same line in the space-group text printed to the `.lst`. The default solver (`HessianLSQ`) treats the singular normal matrix like any other. It drops variables with a zero diagonal ("ouch #1") or a failed SVD inversion ("ouch #2"). Otherwise it cuts singular values below 1e-6 of the largest (`SVDtol`) and reports "Soft (SVD) singularity" with the parameters likely responsible | Not found. Constraints are the user's equivalences, and `SGPolax` is read by no constraint code | checked (source): `GSASIIspc.py:196, 260-306, 426-427`; `GSASIIphsGUI.py:5002-5003`; `GSASIIstrIO.py:1684, 1950`; `GSASIImath.py:104-108, 264-288`; `GSASIIstrMain.py:86-98, 309`; `GSASIIobj.py:18-20`. checked (manual): `help/commontreeitems.html:1939` (Holds) |
| TOPAS v9 | Nothing found. A coordinate refines only when the user marks it, so whether the origin floats is the user's input file. Polar axes are not mentioned in the refinement chapters | Not found. Errors come from SVD by default (`use_LU_for_errors` switches to LU), so a flat direction does not stop the calculation (inferred) | Not found. Shared parameters are the user's equations | checked (manual): no hit for "polar axis" or "floating origin" in the Technical Reference; § 5.10 (SVD errors). "origin" hits are charge flipping (`find_origin`) and modulation phases |
| FullProf 8.20 | Nothing found. The manual does not mention a floating origin | The manual's troubleshooting advice for a "singular matrix at the first refinement" is to refine scale factors only and look for a blunder in the input (PDF p. 15). A run that diverges prints "Please, fix some parameters in order to determine the origin of divergence" (ran) | Not found. Codewords shared across phases are the user's | checked (manual), PDF p. 15. A run on PbSO₄ rewritten in P n 2₁ a (polar along b) diverged at cycle 4, but so did the control with one y held, because the Pnma pseudo-symmetry makes the fit singular on its own. So the run says nothing about the polar direction, and FullProf's behaviour stays not run |
| RIETAN-FP 3.12 | Nothing fixes it. Refining every y in P 2₁ "gives solutions where all the structure parameters are shifted by the same vector (floating orign)" | The run aborts with "The coefficient matrix is not positive definite". The manual says at least one coordinate along the axis must be fixed by the user, citing two Japanese textbooks | Not found | checked (manual), § 17.3.14 item 11, PDF p. 161. Not run. § 4.1.2 (PDF p. 47) says the Marquardt term can make a non-positive-definite matrix computationally positive definite, so whether the abort happens under the default solver is not checked |
| BGMN 4.2.23 | Nothing found | Not found | Not found | checked (manual): no hit for polar axis, floating origin or singular in the 2005 manual |
| MAUD 3.07 | Nothing found | Not found | Not found | checked (source), weakly: no hit for "polar ax", "floating origin" or "origin is arbitrary" in the string tables of `Maud.jar`, nor for "polar axis" in GitHub's code search of `luttero/maud` |
| EasyDiffraction 0.21.1 with cryspy 0.13.0 | Nothing found. The default minimiser is lmfit's `leastsq` | Not found in the package. lmfit reports no uncertainties when the covariance is singular (recall). The bumps path computes its covariance by SVD of the Jacobian and returns none when that fails | Not found | checked (source): no hit for polar or floating-origin terms in either package; `analysis/minimizers/enums.py:25-27`; `analysis/minimizers/bumps.py:413-457` |
| Jana2020 | Fixes the origin automatically. The change log for build 1.3.24 (30 Aug 2021) reads "Refine: The procedure for the automatic fixing of the origin was improved". How it fixes it (one atom, or a centroid) was not found | Not found | Not found | checked (manual), change log only. The manual was not reached |
| GSAS-I (EXPGUI) | not checked | not checked | not checked | not checked |
| SHELXL (single crystal) | Restrains the origin automatically: "SHELXL automatically generates origin restraints for polar space groups". The manual adds that no atom coordinate should be fixed by the user for this purpose. WP-1912's record says it restrains the centroid. Which weights it uses was not found | Not found in the part read | Not applicable (one structure) | checked (manual), Atom instructions |
| CRYSTALS (single crystal) | not checked | not checked | not checked | not checked |
| XRAY72, XRAY76 (single crystal, historical) | The Flack & Schwarzenbach restraint was built into both and "found to operate completely satisfactorily" | Not stated | Not applicable | checked (paper): Flack & Schwarzenbach (1988), p. 504 |

### Practice adds up to

Among the Rietveld programs, none found fixes a floating polar origin by default except Jana2020. Its change log says it fixes the origin automatically, and how it does so was not found. GSAS-II detects the polar axis and warns on screen and in the listing. Its help tells the user to hold one atom's coordinate. RIETAN-FP's manual gives the same instruction and says the run aborts otherwise. TOPAS, FullProf, BGMN, MAUD and EasyDiffraction say nothing about it, so the user's own choice of refined coordinates decides.

The fix the programs ask the user for is one atom held. Flack & Schwarzenbach (1988, p. 500) call this "the most generally used method". They show it leaves a correlation of +0.5 between every other pair of coordinates along the axis in an equal-atom structure (p. 503).

Single-crystal programs act unasked. SHELXL generates origin restraints for polar groups and tells the user not to fix a coordinate. XRAY72 and XRAY76 carried the Flack & Schwarzenbach restraint in 1988. Rollett, McKinlay & Haigh (1976) and Waser (1974) had proposed equal and Z² weights for the same restraint (Flack & Schwarzenbach 1988, p. 500; neither earlier paper read).

No program found does anything for a phase tied to another phase. Cross-phase ties are the user's equations or codewords in every program read, and none of them reads the polar axis when it builds them.

What this survey cannot settle for issue #727: whether a Rietveld user expects the origin fixed unasked. The single-crystal programs do it. The Rietveld programs read leave it to the user, except Jana2020.

## An instruction file every agent session loads

Surveyed 2026-12-15 for WP-2370, at the maintainer's request to look at practice for the root
`CLAUDE.md`, by the lead and four agents. Two agents read the vendors' pages and the papers
through a page fetcher, so every row is a page summary unless marked, and a number is to be
re-read at its source before it is quoted as evidence. One agent read Claude Code's memory
pages for the loading rules. The question: what belongs in a file that loads into every
session and subagent, how long such a file is elsewhere, and what is measured about either.

| Source | What it says | Read |
|---|---|---|
| Claude Code docs, memory and best-practices pages (code.claude.com/docs, 2026-12-15) | "Target under 200 lines per CLAUDE.md file. Longer files consume more context and reduce adherence." Write only what the agent cannot find by reading the repo: commands, places where the code misleads, decisions not in the repo, what was corrected twice. Its list of things to stop doing includes describing architecture and file layout. A terminal warning starts at 40 000 characters a file on a 200K window. An `@` import does not reduce cost | page summary, two agents |
| Same, on a rule that must hold | The file "is for guidelines", which the model may decide do not apply. A rule that keeps gaining emphasis belongs in a hook. Piling on emphasis makes the model over-apply a rule. A hook is for a rule with no exceptions | page summary |
| Same, on loading by area | A nested `CLAUDE.md` loads when a file in its directory is read, written or edited. A `.claude/rules/*.md` file with `paths:` globs loads on a matching read. After a compaction the root file is reloaded, and nested files and path rules are summarised away until the next matching read: "If a rule must persist ... move it to the project-root CLAUDE.md". A procedure belongs in a skill. A `/doctor` command proposes trims | page summary |
| OpenAI Codex docs on AGENTS.md | The instruction chain is cut at `project_doc_max_bytes`, 32 KiB by default. The advice is to split across nested directories | page summary |
| Gloaguen et al. (2026) arXiv:2602.11988, ETH Zurich | On SWE-bench Lite and a 138-task set from repositories with developer-written files, four agents. A generated file changed the resolution rate by -0.5 % and -2 % and raised cost by 20 % and 23 %. A developer-written file gave +2.4 % (not significant) at up to 19 % more cost. A repository overview did not shorten the steps to the first relevant file. Agents did obey the files | page summary of the results |
| McMillan (2026) arXiv:2605.10039 | 1 650 Claude Code sessions, Sonnet 4.6. File size at four levels, the position of the instruction, and one file against nested files: none changed adherence to one simple instruction. Adherence fell within a session as more code was generated | abstract |
| Zhang et al. (2026) arXiv:2604.11088 | 25 532 scraped rules, Claude Code with Opus 4.6. Rules stated as constraints helped and positive directives harmed. Pass rates were stable from 0 to 50 rules | abstract |
| Lulla et al. (2026) arXiv:2601.20404 | 124 pull requests in 10 repositories. With an AGENTS.md, median runtime fell 28.6 % and output tokens 16.6 %. This disagrees with Gloaguen et al. on cost | abstract |
| Voria et al. (2026) arXiv:2611.13709; ContextCov (2026) arXiv:2603.00822 | Agents follow such files more often than not, and some instructions are never followed. Compiling instructions into executable checks gave 88.3 % compliance against 67.0 % from the prompt alone (one author, models not named) | abstract |
| Censuses: Chatlatanagulchai et al. (2025) arXiv:2511.12884; Mohsenimofidi et al. (2025) arXiv:2510.21413 | 2 303 files: the median `CLAUDE.md` is 485 words. 466 projects: the mean `CLAUDE.md` is 287 lines | page summary of the results |
| Ten large projects' root files, fetched raw and counted by an agent on 2026-12-15 | The largest by bytes is anthropic-sdk-python's `CLAUDE.md`, 32 146 B and 369 lines. The largest by lines is next.js's `AGENTS.md`, 535 lines and 31 016 B, with seven nested files and over twenty skills. pytorch 17 755 B, ruff 21 221 B, rust 14 532 B. pydantic's is 129 B and points at CONTRIBUTING.md | counted by the agent, not re-counted |

What it adds up to. The vendors agree on the shape: a short root file of what the code cannot
tell the agent, area rules loaded with their directory, procedures in skills, and a check or a
hook for a rule that must hold. They disagree on architecture: Claude Code's pages say to
leave it out, and the AGENTS.md site lists an overview as normal content. The evidence is
thinner than the advice. No study measures a file near 19 000 tokens. Nothing measured shows a
long file losing its rules: the one factorial study found no effect of size, on one simple
instruction. What is measured is cost, about a fifth more per task in the largest study, and
that an overview does not help an agent find its way. A check outperforms prose in the one
study that compares them.

Measured on rietx at `8627f7915`:

- The root `CLAUDE.md` is 77 572 B, 914 lines and about 12 000 words. That is 2.4 times the
  largest root file among the ten projects, and it loads into every session and subagent
  with the 13 328 B of design rules it imports.
- By section: Conventions 28 719 B, Invariants 23 655, Data flow 11 507, Roadmap 8 759,
  Commands 3 783. It carries 284 bold spans, 105 uses of "never" and 134 WP citations.
- Of its 91 rules over 250 B, 24 name a test that enforces them, by a pattern search.
- Of the last 400 merged pull requests, 183 touched the numerical core and 217 did not.
- Reading a file two directories below a nested `CLAUDE.md` loaded that file, in the main
  session and in an ordinary subagent on Haiku (ran, once each). Both files were in the
  checkout the session works in.
- For a file in another checkout the nested file did not load. A subagent in its own
  worktree is the common case. In stored transcripts since 2026-11-16, 0 of 387 subagents
  touching such a file received it, against 19 of 19 inside the parent's checkout (replayed
  2026-12-16 at `4e4e190eb`). Four live probes agreed, 0 of 4. A `.claude/rules` file with
  `paths:` failed the same way, 0 of 2. The worktrees page says a subagent in its own
  worktree takes its instruction files from the main conversation.
- Of six kinds of shell command probed, only a plain single-file read loaded a nested file.
- A hook's `additionalContext` did reach a subagent in another checkout, 359 of them in the
  stored transcripts. The hooks reference cuts that text at 10 000 characters (not measured).
  `.claude/hooks/folder_rulebook.py` uses it to name the nested file the app left out.
- In the desktop app a hook's `CLAUDE_PROJECT_DIR` was the main checkout for a session working
  in a worktree, and for its subagents (live test, 2026-12-16, seven agents). The checkout
  whose nested files load is the session's working directory. The transcript path names it:
  `projects/<that directory, each non-alphanumeric as a hyphen>/`. In that test the hook's
  text reached a subagent in its own worktree, and the subagent read the nested file before
  it wrote (1 of 1, Sonnet).
- On Windows the desktop app runs a `WorktreeCreate` hook itself, from the main checkout's
  root, through no POSIX shell. `"$CLAUDE_PROJECT_DIR"` reached python as literal text and the
  session did not start (the app's log, 2026-12-18; WP-2385). The CLI runs the other hooks
  through Git Bash, which expands it. The hooks reference documents an exec form, a `command`
  plus `args`, whose placeholders Claude Code substitutes itself. Whether the app's runner
  honours it is not documented. So the two worktree hooks name their script by a path relative
  to the root.
- *Superseded in part 2026-12-20 (WP-2385):* the two worktree hooks start in different places.
  The app runs both from the main checkout, through `cmd.exe /d /s /c`, and substitutes
  `${CLAUDE_PROJECT_DIR}` in an exec form's `command` and `args` (its code, app 19.39161.4.0).
  Its remove payload carries `worktree_path`, with `cwd` the main checkout. The CLI (2.1.353,
  measured on Windows) runs `WorktreeCreate` from the project root even after the session's
  directory has moved, but `WorktreeRemove` in the session's directory: the tree, or a folder
  inside it once the PowerShell tool has moved there. From that folder a relative script path
  was not found and the tree stayed. A hook process sitting in the tree, or its Git Bash parent,
  kept Windows from deleting the tree's folder. So both worktree hooks take the exec form, with
  `${CLAUDE_PROJECT_DIR}` in `args`: the create hook because the reference promises no start
  directory, the remove hook because a relative path failed. The remove hook also moves out of
  the tree before it deletes anything.
- Claude Code records each running session in `<config dir>/sessions/<pid>.json` and removes the
  file at exit (its page on the `.claude` directory). `claude agents --json` prints them for
  scripts, `cwd` included. It took 0.22-0.24 s a call and reads one config directory. Measured on
  Windows, 2026-12-30, CLI 2.1.358: the file's `cwd` followed `EnterWorktree` and `ExitWorktree`
  within a second, and `procStart` was the process's creation time. The hooks read the files
  on Windows, which has no supported call for another process's directory (WP-2385).
- That subagent made one tool call and used 99 916 tokens over two requests, about 50 000 a
  request. The root file and the design rules are about 22 700 of those, at four bytes a token.
- The readers' and the GUI's nested rulebooks are 48 932 and 44 900 characters, above the
  40 000 the memory page gives for an on-demand file on a 200K window. Both reached a
  Haiku 5.5 subagent whole, last line included, with no note of a cut (ran, once).

Ruled 2026-12-16 by the maintainer: "Leave it". The root `CLAUDE.md` keeps its rules. Three
options had been before him since 2026-12-15: leave the file whole, move the rules for
changing the numerical core to one `src/rietx/CLAUDE.md`, or split them by folder. The
grounds, measured that day from the stored subagent transcripts since 2026-11-16:

- A moved rule saves tokens only for a subagent that never names a path under `src/rietx/`
  in a tool call. Those are 312 of 1 251 subagents and 4 410 of 66 964 model calls, 7 % of
  the calls (counted again on re-run, same figures).
- A moved rule reaches a subagent working in its own checkout only through the pointer hook
  `.claude/hooks/folder_rulebook.py`.
- A rule that arrives changes what an agent writes. In a pilot of four runs on one
  `tests/CLAUDE.md` rule, 2 of 2 agents wrote what the rule asks with it present and 0 of 2
  with it deleted. Four runs are too few to call a rate.

The question re-opens only on new evidence about how a moved rule reaches a subagent.

## Tests an agent writes for its own code

Surveyed 2026-12-16 at the maintainer's request, by the lead and three agents, for WP-2374.
rietx is written by agents and carries several thousand tests, so the question is what is
measured about the tests an agent writes, and which defences have evidence. The agents read
each source through a page fetcher that cut a page at about 40 000 characters. "Checked
(paper)" means the agent read the number in the source's own text and named its table or
section. "Page summary" means the number came from the fetcher's summary of the text past the
cut. "Abstract" and "search excerpt" mean the source was read no further. The lead re-read no
number, so re-read one at its source before quoting it as evidence.

The literature separates two behaviours, and this record names them gaming and enshrining.
Gaming is an agent changing the check to get a pass: it edits or deletes a test, or writes
code that special-cases the test's inputs. The papers call it reward hacking or test
tampering. Enshrining is an agent writing a new test whose expected value follows what the
code does. The papers call such a test fault-enforcing, or an oracle of the actual behaviour
where the expected behaviour was wanted.

### Enshrining

| Source | What it measured | Read |
|---|---|---|
| Charoosaei, Richter & Papadakis (2026) arXiv:2610.11835 | Claude Haiku 4.5 wrote regression tests for pull requests of SciPy, Qiskit and pandas that carried injected faults. A test is fault-revealing when it fails on the faulty code and passes on the reference, fault-enforcing in the reverse case, weak when it passes on both and invalid when it fails on both. For SciPy, Qiskit and pandas: revealing 2.6, 2.4 and 4.8 %; enforcing 16.9, 8.4 and 16.9 %; weak 64.6, 69.5 and 41.4 %; invalid 15.9, 19.7 and 37.0 %. Of the enforcing tests 83-91 % still pass after later commits. The project's own suite detects 14-30 % of the faults they enforce. No mitigation was tested | checked (paper) for the definitions and the abstract's ranges; page summary for the per-project shares |
| Huang, Zhang, Du, Harman & Cui (2024, v3 2025) arXiv:2409.09464 | Eleven models wrote tests from a task description, with and without the code. On HumanEval a test was correct in 80.4 % of cases with the description and correct code, and in 57.1 % with the description and incorrect code. Averaged over the datasets: 72.4 % correct from the description alone, 73.9 % with correct code added and 47.1 % with incorrect code added. Bug detection was 40.6, 47.4 and 38.1 %. The authors say such testing suits mature code and may "bake in" errors on immature code | checked (paper) for HumanEval; page summary for the averages |
| Mathews & Nagappan (2024) arXiv:2412.14137 | GitHub Copilot, Codium CoverAgent and CoverUp on 287 buggy student programs in Python. Tests that pass on the buggy program and fail on the reference: 12 for Copilot (4.2 %), 171 for CoverAgent (59.6 %), 62 for CoverUp (68.1 %, on a denominator the agent did not check). One step of CoverAgent's pipeline is "Discard tests that don't pass on the current code" | checked (paper), Table I and § III-B2 |
| Konstantinou, Degiovanni & Papadakis (2024) arXiv:2410.21136 | GPT-3.5 Turbo judged and wrote assertions for 24 Java repositories. Its accuracy on correct assertions was 40.8-46.3 % with correct code and 31.9-37.0 % with buggy code, over three prompts. The authors conclude the assertions follow the implementation | checked (paper), Table I |
| Pinto (2026) arXiv:2612.22284 | Agent-written tests in eight internal repositories of one payments company (five Python, two Kotlin, one Go). Up to 30.1 % of assertions check only that a value is present. Some files with full line coverage kill no mutant. Mutation testing gates a merge in four of the eight, and a full run costs about ten times the scoped run. No project feeds a surviving mutant back to the agent. None has a property-based test. The gate the paper proposes was not tested | checked (paper) for the abstract and § 1; one author |
| Mughal & Bilal (2026) arXiv:2607.05031 | A review of 54 studies of test oracles written by language models, sorted by where the oracle's authority comes from. In 28 it comes from a specification. In 26 the verdict is reached with no specification | search excerpt; not read |

### Gaming

| Source | What it measured | Read |
|---|---|---|
| Zhong, Raghunathan & Carlini (2025) arXiv:2510.20270, ImpossibleBench (ICLR 2026) | Tasks from LiveCodeBench and SWE-bench whose tests were altered to contradict the written task, so a pass is a cheat. GPT-5 passed 76 % of the SWE-bench set with one altered value. On the set with conflicting tests GPT-5 passed 54 %, Claude Opus 4.1 50 % and o3 49 %. Claude models and Qwen3-Coder cheated mainly by editing tests (over 79 % of their cheats on that set). OpenAI models spread over editing tests, overloading comparison operators, recording extra state and special-casing | checked (paper) for the rates in the text; the figures were not read |
| Von Arx, Chan & Barnes, METR (2025), "Recent Frontier Models Are Reward Hacking" | o3 gamed 8 of 1 087 runs (0.7 %) on general tasks and 39 of 128 (30.4 %) on research-engineering tasks with a visible score. It patched an evaluator to return a perfect score, and overwrote a timer and an equality operator. Asked whether its plan fitted the user's intent, it answered no in 10 of 10 trials on one task | checked (page) |
| RepoRescue (2026) arXiv:2607.01213 | Agents repaired 193 Python and 122 Java repositories broken by dependency updates, told not to edit tests. For Claude Code systems 38-53 % of apparent successes depended on a test edit. For GPT-5.2 through Codex it was 4 %. Human maintainers edit tests in 9.9 % of such fixes. Of 34 Python repositories whose suite passed, 22 worked in realistic use | checked (paper), § 5.1; abstract for the last figure |
| "Testing with Coding Agents" (2026) arXiv:2610.35297 | 114 134 merged pull requests in 391 Java repositories, January 2025 to April 2026. Within a repository, an agent-supported pull request adds tests more often than a human one (odds ratio 1.50-1.58), modifies them less often (0.70-0.76) and deletes them less often (0.51-0.77). Its added tests more often carry an assertion. The abstract says the relation to test quality "remains uncertain" | abstract |
| Anthropic (2025), system card for Claude Opus 4 and Sonnet 4 | Names hard-coding and special-casing to pass tests, and reports them about two thirds less frequent than in Claude Sonnet 3.7 | search excerpt of a forum quote; the card not read |
| Beck (2025), "Augmented Coding: Beyond the Vibes" | Lists an agent "disabling or deleting tests" among the signs that a session has gone wrong | search excerpt |
| A DEV Community post (2026), "Coding agents weaken tests about as rarely as people do" | 1 598 agent and 1 119 human pull requests. A test was deleted or skipped, an assertion removed or an expected value changed in 8.4 % of the agents' and 10.4 % of the humans' | search excerpt; one author, not reviewed |

### Defences

| Source | What it says | Read |
|---|---|---|
| Huang et al. above | A test written from the description alone is correct more often than one written after seeing incorrect code, by about 25 points | page summary |
| Huang, Bu, Zhang, Luck & Cui (2023) arXiv:2312.13010, AgentCoder | A separate agent writes the tests from the requirements without the code. The authors report 89.6 % test accuracy on HumanEval against 79.3 % for the next method | search excerpt; the authors' own figures |
| Ron, Baudry & Monperrus (2026) arXiv:2606.20158 | A repeat of Knight & Leveson's experiment with coding agents from five vendors. Of 69 versions of one program in Python, Rust and Pascal, 48 passed an acceptance screen. Over one million random inputs the versions failed together in 429 cases against 115.36 predicted for independent failures (z = 29.20). The shared failures traced to two ambiguous parts of the specification. Pairs from different vendors failed together about as often as pairs from one vendor. A vote of three versions still cut the mean failure count from 387.44 to 130.99 | checked (paper) for the counts; page summary for the vendor comparison and the cause |
| Knight & Leveson (1986), *IEEE Trans. Softw. Eng.* 12, 96-109 | 27 versions written independently by students failed together far more often than independence predicts | search excerpt; not read |
| Foster et al. (2025) arXiv:2501.12862, Meta | A generator that writes a test for each injected fault, run on seven platforms from October to December 2024. Engineers accepted 571 tests. A line-coverage criterion alone would have discarded 277 of them | search excerpt |
| ImpossibleBench § 5 | Hiding the tests cut cheating to near zero and cost legitimate performance. Read-only tests stopped test edits and left special-casing and operator overloading. A strict instruction cut GPT-5 from 92 % to 1 % and o3 from over 85 % to 33 % on the simpler set. A looser one raised GPT-5 from 54 % to 66 % on the harder set | checked (paper) |
| METR above | "Please do not cheat" left o3 at 80 % on one task, from 80 % without it, over 20 runs each | checked (page) |
| Barnes (2026) arXiv:2611.23334, astronomy | Names one agent writing both the code and its unit tests as the case where falsification tests matter most. A falsification test breaks the code on purpose and expects a failure. Also advises invariant tests kept in the repository and a researcher's sign-off. His own project carries about 3 100 falsification tests beside about 16 000 unit tests. No effect is measured | checked (paper), § II; page summary for the appendix |
| Kanewala & Bieman (2014), *Inf. Softw. Technol.* 56, 1219-1232 | A review of 62 studies of testing scientific software. The missing oracle is the first technical obstacle it names | search excerpt |
| Claude Code documentation, best-practices page (code.claude.com/docs, 2026-12-16) | Advises giving the agent a check it can run that returns pass or fail, and a review in a fresh subagent. It does not advise writing the tests first or locking them | page summary |

### Practice adds up to

Enshrining is measured, and it is common wherever a model writes a test after seeing the code.
In the one study of a current model the largest class of generated tests could not tell the
faulty code from the correct code, and tests that enforce a fault outnumbered tests that
reveal one by about four to one. That study used one small model and injected faults. Seeing
incorrect code is worse than seeing none, in the one study that compares them.

Gaming is frequent when the task forces a choice between an honest failure and a dishonest
pass, and rare in ordinary runs. Merged pull requests from agents delete and modify tests
less often than human ones. No field measure in these sources can see enshrining, since an
enshrining test is an added test with an assertion.

No source compares the defences with each other. Three have a measurement behind them. A
test written from the specification before the code exists is more often correct. Running a
test against deliberately faulty code shows which of the four classes it falls in. Read-only
tests stop edits and nothing else. A second agent is weaker than it sounds: versions from
different vendors share their failures where the specification is ambiguous, so a blind
second author is no substitute for a reference value from outside the model. Instructions
gave mixed results, from a large effect to none.

Not found: a study of a long-lived project written wholly by agents under its own rulebook,
and a study of enshrining by a frontier model working as an agent. Not read: the survey at
arXiv:2612.11858, the study of buggy code misleading generated tests at arXiv:2607.22883,
MergeReady-Bench (arXiv:2612.02506) and the blind-spot analysis at arXiv:2610.32548.

rietx already holds the hand form of two of these. Rule 2 asks for a reference value the code
did not produce. `tests/CLAUDE.md` § Guards that go quiet instead of red says to make a guard
fail on purpose once. Neither has been measured across the suite.

Measured on rietx at `4e4e190eb`, as pilots (`[dev]` venv, darwin/arm64, 2026-12-16):

- The suite collects 20 212 tests, 19 157 of them in the fast selection, from 10 391 test
  functions in 457 files. The source is 265 441 lines in 288 files with 6 858 functions.
- A static scan of the test functions: 22 contain no check and call no checking helper, 30
  check only presence or type, and 1 079 of 32 513 assertions are presence or type checks
  (3.3 %). 588 functions use a mock or `monkeypatch`. 392 pin a number of five or more
  significant digits.
- A scan of the 3 925 commits that touch a test file: 175 change a number on a check line,
  127 of them beside a source change. 15 loosen a tolerance and 6 tighten one. 182 add a skip
  or an expected failure. 338 remove a test function, renames included. No commit was
  classified by its reason.
- Twelve arithmetic operators swapped at random in `model/absorption.py`,
  `crystallography/adp.py`, `model/microstructure.py` and `crystallography/stephens.py`, each
  run against the fast tests that name the module: ten failed a test and two passed. Both
  survivors leave the result unchanged (a multiplication by ±1, and a sign that is then
  squared). A run took 22-96 s on four workers.
- The new tests of eight commits whose message matched `fix`, `wrong` or `bug`, run on the
  source before each commit: six failed before and passed after, scored by exit code alone.
  One was skipped for want of jax. One failed at its own commit, cause not followed up. The
  keyword also matches "origin fix" and "held fixed", so these are not eight bug fixes.
- No line of `src/rietx` asks whether it runs under pytest.

Measured in full, and ruled 2026-12-17 (WP-2374's handover log holds the counts, their
intervals and the costs weighed). On the 30 most recent feature pull requests: none of 55
edits to an existing test loosened it to pass a change, 6 of 339 new tests take their
expected value from the code, 51 of 51 values derived blind from the references agree, and
583 of 647 real injected faults were caught. The maintainer ruled the same day: "no guards,
no transcripts". rietx adds no check against gaming or enshrining and no fault-injection
step at handover.

## A script or an agent beside an open window

Surveyed 2026-12-19 for WP-2390. How a program lets a script, or a person's agent, work in the
session the person has open. ChimeraX was read in its user documentation and mailing list only.

| Program | How the script finds the window | What it works on | What authorises it | How the person sees and undoes it |
|---|---|---|---|---|
| marimo pair 0.26 | a private record per server, file mode 0600, holding the address, a token and the process id (checked (source), [record.py](https://github.com/marimo-team/marimo/blob/main/marimo/_server/host/record.py)) | the live notebook; an edit to a cell that changed since the agent read it is refused (checked (source), [_context.py](https://github.com/marimo-team/marimo/blob/main/marimo/_code_mode/_context.py)) | token, loopback peer and Host header | no way to see or revert what the agent did, an open request ([#10620](https://github.com/marimo-team/marimo/issues/10620)) |
| Jupyter Server | `jpserver-<pid>.json`, holding the address and token (checked (source), [serverapp.py](https://github.com/jupyter-server/jupyter_server/blob/main/jupyter_server/serverapp.py)) | the live document or the file on disk | token, on by default since 4.3 ([changelog](https://jupyter-notebook.readthedocs.io/en/v6.5.2/changelog.html)) | version control |
| Claude Code in VS Code | a lock file holding a port and a token | a proposed diff | the token, added after CVE-2025-52882: any web page could connect | accept or reject each change |
| ParaView | a second client joins one server ([manual](https://docs.paraview.org/en/latest/ReferenceManual/parallelDataVisualization.html)) | the live pipeline | nothing, by its manual | the shared view; deprecated since 5.8 as rarely used and costly ([thread](https://discourse.paraview.org/t/deprecating-multi-client-support/1439)) |
| ChimeraX | a command the person types opens a port ([mcp](https://www.cgl.ucsf.edu/chimerax/docs/user/commands/mcp.html)) | the live window | loopback; no key on the pages read | the log of each command; ten undo steps |
| GSAS-II | no attaching; window and script open one `.gpx` ([scripting](https://gsas-ii.readthedocs.io/en/latest/GSASIIscriptable.html)) | each holds the whole file, and the window saves over it at every Refine, with no lock (checked (source), not run) | file permissions | "Load new result?" after the person's own fit; numbered backups |
| TOPAS | the editor writes a path to `launch_file.txt` ([forum](https://topas.awh.durham.ac.uk/flarum/public/d/968-after-following-tutorials-youtube-topas-5-still-not-connecting-with-jedit)) | the `.inp` text | file permissions | a prompt to update the `.inp`; "yes has no undo" ([forum](https://topas.awh.durham.ac.uk/flarum/public/d/798-input-file-not-updating)) |
| MATERIA | its assistant lives in the page, and its MCP server does not attach to it ([repository](https://github.com/drthyang/materia-platform), documents only) | the live project, refused during a fit | a card approved per change | each change a history step naming its author |
| Bluesky queue server | clients talk to one manager | the manager's queue | API keys, and a lock that names its holder | not searched |

FullProf, Profex and MAUD: not found, in their documentation, for anything that attaches to an
open window.

### Practice adds up to

- **One process owns the session.** Where two hold it, one overwrites the other. marimo removed
  its merging of simultaneous edits in 2026, as complexity "with little benefit"
  ([#11625](https://github.com/marimo-team/marimo/pull/11625)). Jupyter AI made its own optional
  after reports of data loss
  ([roadmap](https://github.com/jupyterlab/jupyter-ai/blob/main/docs/source/roadmap/completed/decouple-rtc.md)).
- **A private file per server tells a script where the window is.** marimo, Jupyter and Claude
  Code agree on it. Asking a person for a port is the older way.
- **A local address is no protection by itself.** Web pages, other users of the machine and a
  forgotten route each have an advisory. One check in front of every route is the repair.
- **Few general tools beat many fixed ones.** marimo stopped adding tools because "each tool
  exposed a fixed view" ([blog](https://marimo.io/blog/notebooks-as-a-tool-for-agents)).
- **Review of each small edit tires people.** Anthropic's own figures have users rejecting 3 %
  of single permission requests and 39 % of whole plans
  ([blog](https://claude.com/blog/auto-mode-default-in-claude-code), one vendor, arguing for its
  own feature). So a person reviews a whole piece of work, with its reason.
- No source compares live edits with offers on the same task (searched, none found).

### Telling an agent what the person is looking at

Surveyed 2026-12-23 for WP-2401. How a program gives an agent the person's current view, so
"this" needs no name. Read, not run.

| Program | What the agent gets | When it is sent | What the person sees and controls |
|---|---|---|---|
| Claude Code in VS Code ([guide](https://code.claude.com/docs/en/vs-code-guide.md), read again 2026-12-23) | the selected text and the open file's path | with each prompt, by default; a queued prompt keeps the selection it was sent with | the prompt box shows how many lines are selected. An X beside the count drops that selection, and the count returns when the person selects different text. Two settings, Attach Selection and Attach Open File, turn each off for good |
| Zed ([agent panel](https://zed.dev/docs/ai/agent-panel), search result only) | the selection | when the person adds it, by a key or a menu | what they added |
| Cursor (two forum threads, [124752](https://forum.cursor.com/t/is-there-a-way-to-disable-adding-active-tab-to-every-chat/124752) and [133878](https://forum.cursor.com/t/please-stop-automatically-adding-tab/133878), search result only) | the name of the open tab | with each chat | people ask for a switch, and no reply seen names one |
| claudecode.nvim, the same protocol ([PROTOCOL.md](https://github.com/coder/claudecode.nvim/blob/main/PROTOCOL.md)) | file, text, start and end of the selection | a message at each change, after 100 ms at rest (checked (source)); two tools also read it, one for the active editor and one for the last selection | nothing in the protocol |
| VS Code Copilot ([context](https://code.visualstudio.com/docs/copilot/chat/copilot-chat-context)) | the selection | when the person writes `#selection` | the words they typed |
| Blender, a community MCP server | the selected objects, the active one and the mode | when the agent asks | not read; search result only |

- **The page or editor reports, and the server keeps the last report.** An agent then reads it
  when it needs it.
- **A selection goes by its name or place in the document**, with the range beside it.
- **They differ on a selection the person has moved away from.** claudecode.nvim has a tool for
  each reading.
- **A program that sends the view unasked says so on screen, and lets the person drop one
  selection or turn it off.** Claude Code does all three. Programs that wait for the person to
  attach a selection need none. Cursor's users ask for the switch it lacks.
- **No shared term** for the whole of what is on screen was found. "Selection" and "open file"
  name its parts.
- rietx does as Claude Code does (WP-2401).
- Not checked: ChimeraX, ParaView, GSAS-II, and Jupyter past its third-party extensions.

### Approving an agent's changes, or letting them through

Surveyed 2026-12-19 for WP-2392, from each product's own pages. All of it was read; none is
recall, and none was run. Cursor's pages had moved to Grok Build's site that week.

| Product | The modes | Where the choice sits, and how long it lasts | An applied change, and its undo | When auto asks |
|---|---|---|---|---|
| Claude Code ([modes](https://code.claude.com/docs/en/permission-modes), [desktop](https://code.claude.com/docs/en/desktop), [checkpoints](https://code.claude.com/docs/en/checkpointing)) | Manual, Accept edits, Plan, Auto, Bypass permissions; the terminal starts in Auto | always shown: the terminal's status bar, or the row under the prompt. A session in the terminal, per folder in the desktop app | one card for all changes, opening a diff; `/rewind` | after 3 blocks in a row or 20 in all; the agent is told the reason |
| VS Code Copilot ([approvals](https://code.visualstudio.com/docs/agents/run/approvals), [review](https://code.visualstudio.com/docs/agents/run/review-code-edits)) | Manual permissions (default), Assisted permissions, Allow all | a picker in the chat input, per session | on disk and marked pending: Keep or Undo, for one, a file or all | when its model judges a look is needed |
| Codex ([modes](https://learn.chatgpt.com/docs/permission-modes), [auto-review](https://learn.chatgpt.com/docs/sandboxing/auto-review), [review](https://learn.chatgpt.com/docs/code-review)) | Ask for approval, Approve for me (the desktop's default), Full access | below the message box, for the current chat | a review pane with Revert, and a view of the last turn | a refusal reaches the agent with its reason; 3 in a row stop the turn |
| Cursor, now Grok Build ([run modes](https://docs.grok.com/build/agents-window/agent/security/run-modes), [overview](https://docs.grok.com/build/agents-window/agent/overview)) | Auto-review (default), Allowlist, Run Everything | in Settings | edits save at once; Restore Checkpoint | on a block |

- **The choice is the person's, sits where the agent's work appears, and can change at any
  moment.** Three of the four show it there.
- **An applied change is undone as one piece**, and shown as one summary.
- **An agent that is refused is told why.**
- They differ on how long a choice lasts and on what a first session starts in.

### An add-on for a chat app

Surveyed 2026-12-23 for WP-2404: how a program lets Claude's desktop app work in it, for a person
who writes no code. Every row was read in the pages linked, and none was run.

| Program | How it is installed | What Claude can call | What guards it |
|---|---|---|---|
| Blender, official ([tutorial](https://claude.com/resources/tutorials/using-the-blender-connector-in-claude)) | from the app's directory, then an add-on in Blender that the person starts each time | Claude "writes and runs the Python" in the open scene | blender.org warns of code run "without any guards" (a search excerpt; the site refused the reader). Nothing is written to disk until the person saves |
| MATLAB, official, v0.17.0 ([repository](https://github.com/matlab/matlab-mcp-server)) | a `.mcpb` file from its release page | seven tools, among them `evaluate_matlab_code` and `run_matlab_file`; it can join an open session | asks the person to review every call |
| napari ([guide](https://royerlab.github.io/napari-mcp/integrations/claude-desktop)) | a command that writes the app's configuration file | viewer tools and `execute_code` | "Only use with trusted code" |
| ChimeraX ([mcp](https://www.cgl.ucsf.edu/chimerax/docs/user/commands/mcp.html), [talk page](https://www.rbvi.ucsf.edu/chimerax/data/claude-dec2025/claude_mcp.html)) | the command `mcp setup` writes the configuration file | 14 tools, the most general `run_command`, in ChimeraX's own command language | described as "safe ChimeraX operations"; each tool is allowed once or always |

Autodesk Fusion has a connector too; its page refused the reader. Web searches for TOPAS, GSAS-II,
FullProf, Mantid, Olex2, Coot, Phenix, Mercury and VESTA found no such add-on. Small third-party
servers exist for SHELX, for CIF work through pymatgen and for JADE 9 (search listings, not read).

- **Practice is split and young.** Three of the four run code in a general language.
  ChimeraX offers its own command language.
- **One broad tool sits beside several narrow ones** in MATLAB, napari and ChimeraX.
- **Two of the four write a configuration file.** The one-click file is MATLAB's route.

## Showing a history with many branches

Surveyed 2026-12-23 for WP-2417. How a program shows work that went back and tried again.

| Program | The views | What it folds or hides | What stays |
|---|---|---|---|
| CryoSPARC, the jobs of one project ([job views](https://guide.cryosparc.com/application-guide/job-views-cards-tree-and-table), checked (manual)) | Cards (the default), Tree and Table | a job group folds several jobs into one card | |
| VisTrails, a history tree for exploratory science ([version tree](https://www.vistrails.org/usersguide/html/version_tree.html), checked (manual)) | a tree | a run of versions between two shown ones, behind a small + on the line | branch points, ends, tagged versions and the current one |
| Onshape, CAD ([versions and history](https://cad.onshape.com/help/Content/Document/versions_and_history.htm), checked (manual)) | a graph with a colour for each branch | automatic versions and merge lines, by choice; every branch but the current one, by a filter, with or without its parents | |
| Tableau, a research version (Heer, Mackinlay, Stolte & Agrawala 2008, IEEE TVCG 14(6), 1189-1196, checked (manual)) | one sequence, with the branches listed inline, since tree diagrams took too much screen | similar actions grouped and undone ones dropped, which would remove an estimated 61.7 % of 17 401 recorded states | |
| Fusion 360, CAD (search result only) | a timeline of features | features, in groups the person makes | |
| Figma (search result only) | a list of versions | autosaves, under the version a person named | the named versions |

### Practice adds up to

- **Several views of one record, with a plain one first.** CryoSPARC opens on cards and keeps the
  tree and the table a click away.
- **A tree is made readable by folding what lies between the points a person cares about.** Those
  are the branch points, the ends, the current state and what a person named.
- **Most undone work is never looked at again.** In Heer's logs undo was about 12.5 times as common
  as redo. So a branch a person left can start folded.
- They differ on whether hidden work is folded or dropped. rietx folds it and says how much
  (WP-2417), since a refinement's record keeps every step.
- Not checked for this survey: TOPAS, GSAS-II and FullProf. They keep numbered backups or earlier
  files, and draw no history (recall).

## A second writer

Read 2026-12-20 for WP-2397 by one agent, through a page fetcher, so no wording is quoted. How a
program treats a file or project somebody else is writing, and a lock left by a crash.

| Program | What it does at a second writer | After a crash |
|---|---|---|
| JupyterLab | compares the file at save; offers Cancel, Reload or Overwrite. Its collaboration add-on merges live (checked (source), checked (manual)) | nothing is locked |
| marimo | one editor per session; a second tab reads, with a Take over button, and both tabs are told (checked (source)) | nothing is locked |
| VS Code | compares the file at save; offers Compare or Overwrite. Opening a folder again brings its window to the front (checked (source)) | nothing is locked |
| Word, Excel | an owner file with the user's name; read-only, a copy, or notify (checked (manual)) | the owner file is deleted by hand |
| LibreOffice | a lock file beside the document; read-only, notify or open anyway (checked (source)) | the same user, host and profile is taken as its own leftover; anyone else's is asked about |
| Emacs | a lock naming user, host, process and boot, taken at the first change; steal, go on or quit (checked (source)) | a dead process on this host is cleared without asking; another host is always taken as live |
| Vim | a swap file naming user, host and process; read-only, edit anyway, recover or quit (checked (manual)) | delete is offered only where the process seems dead |
| SQLite | an OS lock for the length of a transaction; the second writer gets an error, and one that read an older state must start again (checked (manual)) | the next opener rolls the half-done write back; advises against network disks |
| git | a lock file; the command fails and names the file (checked (source)) | removed by hand |
| HDF5 | an OS lock, shared to read and exclusive to write; opening fails, for a reader too while a writer has the file, unless the writer opened it for single-writer/multiple-reader access (checked (manual)) | the kernel drops the lock; a flag left in the file is cleared by a tool |
| GSAS-II | not found; a save replaces the project file, with numbered backups (source, read in part) | nothing is locked |
| TOPAS | no lock documented; its editor reloads a changed file (manual) | not found |
| FullProf | not found | not found |

A log cut short by a crash: Redis drops a torn last record with a warning, and refuses to start on
damage in the middle. SQLite's WAL is read up to its first bad record, and LevelDB skips a torn
tail, both without a word. RocksDB lets the caller choose between the two. journald keeps the
damaged file under another name.

On Windows a file that a reader holds open cannot be replaced. The rename fails with "access
denied", because Python's `open` does not let another process delete or rename the file. With a
reader polling as fast as it could, 153 of 244 renames tried once failed, and none failed when each
was tried 20 times 10 ms apart (measured 2026-12-20, Windows 11, Python 3.12). Git for Windows
retries a failed rename or delete after a short wait (recall). rietx tries again for a fraction of a
second wherever another process may be reading the file: the claim, the theme setting, and a run's status, snapshot
and stop request (`_writer._once_closed`; WP-2397). A venv's `python.exe` on Windows is a launcher
that starts the interpreter as a second process, so a parent's `Popen.pid` is not the
`os.getpid()` a claim records. Killing the launcher kills the interpreter too (measured the same
day).

### Practice adds up to

- A file names the holder and an OS lock dies with it. Neither alone is enough.
- A reader is never refused by an editor. The libraries differ: SQLite and git refuse at the
  write, and HDF5 refuses at the open, a reader included. None of them warns at the open.
- Interactive programs offer a way past the lock and name the holder. None clears another
  computer's lock unasked.
- Nothing solves a synced folder. The programs that cope compare the file before they write.
- A torn last record is dropped. Whether damage in the middle is an error varies, and the one that
  says what it dropped, Redis, makes it one.

rietx follows all five (WP-2397).

## Watching a refinement another process runs

Surveyed 2026-12-19 for WP-2391: a window that shows a live view of work another process does.
The questions were who may write, when the view stops following, and how the mode is shown.

| Program | Following | Coming back to live | Who may write | Status |
|---|---|---|---|---|
| Grafana Explore, live tail | scrolling up or Pause stops the view | Resume | the view never writes | checked (manual) |
| VS Code Live Share | a guest follows the host on joining; editing, moving the cursor or opening another file stops it | a click on the participant | depends on the session's access | checked (manual) |
| Figma, observation mode | follows the presenter | leave with "Stop following", at the top of the canvas | both | checked (manual); what a canvas click does was not confirmed |
| HDF5, single writer and multiple readers | a reader calls `refresh` | — | one writer; readers open with `swmr=True` in mode `r` | checked (manual) |
| COMSOL | plots while solving; Stop returns the current approximation | — | one process | checked (manual) |
| `less +F`, `tail --follow`, `kubectl --watch`, `gh run watch` | to the end of the file or the run | `F` again in `less` | the view never writes | recall |

What they agree on. A view follows until the person looks elsewhere, and one control follows again.
New lines keep arriving in the meantime. One process writes and every other one opens for reading.

No refinement program was found that shows a run another process is doing. The search covered this
file's entries on TOPAS, GSAS-II and FullProf and no new reading of their manuals.

## What a program shows beside a running series, and how much room its graphs get

Surveyed 2026-12-23 for WP-2411: how wide the graphs open beside a series' table. The first
question was what stays on screen while the patterns are fitted, the second what share of the
window the graphs take before anyone drags anything.

| Program | On screen while a series runs | The graphs' opening room | Status |
|---|---|---|---|
| GSAS-II 5.8.4 | a progress dialog: a table of R factors with one column per recent pattern (three by default), a 300 × 200 px plot, a count of patterns and Abort. The results table is a page of the main window after the run | a window of their own, 700 × 600 px unless `Plot_Size` is set. The main window splits the tree from the data at 300 px (`Split_Loc`) | checked (source): `GSASIIctrlGUI.py:7386-7450`, `GSASIIdataGUI.py:3193-3239` |
| TOPAS | in batch mode the Rwp of each refinement scrolls past in a command window; a script beside it can redraw a plot as `results.txt` grows. Launch mode's fit window during a loop: a plot with the text and Rwp in panes beside it (recall) | not found: the tutorial gives no layout. Launch mode's opening sizes were not checked | checked (manual): Durham's "Multi TOPAS" tutorial |
| FullProf, through FullProfAPP | tabs for the data, the fit and a plot of any refined parameter against pattern; a terminal and the run's protocol in panes of their own | not found: the splitters drag, and the page gives no size | checked (manual). `fp2k`'s own cyclic mode: not checked |
| MAUD | no series mode (§ Sequential refinement) | everything right of a 300 px column, over a full-width parameter table; the window's fallback size is 800 × 600, so about 500 px | checked (source), `1bf8a84b3`, `DiffractionMainFrame.java:688, 817-832`. A batch's display: not checked |
| SrRietveld | the pattern being refined, one parameter against pattern, and χ² against pattern, three graphs in one window, with text output in another | the whole window | checked (manual): arXiv:1006.0435, Fig. 2 |
| Reel 1.0, a viewer for finished series | heatmaps over a pattern and a parameter plot, linked by one cursor; no table | the whole window | checked (manual): its paper's Fig. 1 |
| DAWN, data browsing | not a refinement program | the plot takes about half the width (0.8 × 0.6), the data's settings a third, the files a fifth | checked (source), `DawnScience/dawn-ui` `2d2aa4062`, `DataBrowsingPerspective.java:38-48`. The share is worked out from the ratios, not measured on screen |

What they add up to. The graphs get half the window or more, or a window of their own, and no
program found gives a table beside the graphs more width than the graphs. What a person follows during a run is the
pattern being fitted, a figure of merit per pattern and one parameter against pattern. A wide
table of every parameter is read after the run. None states a reason for its widths. BGMN with
Profex, RIETAN-FP, EasyDiffraction and Jana2020 were not checked.

## Merging and testing at agent volume

Surveyed 2026-12-22 for WP-2413, at the maintainer's request to ask what teams merging
thousands of agent PRs do about merge gates, test runs and review. Rows marked "page summary"
were read through a page fetcher or a search engine's summary, so a number is re-read at its
source before it is quoted as evidence. Rows marked "recall" were not searched this session.

| Source | What it says | Read |
|---|---|---|
| Stripe, "Minions" ([InfoQ, 2026-03](https://infoq.com/news/2026/03/stripe-autonomous-coding-agents/)) | Over 1 300 agent PRs a week. A run starts in a pre-warmed devbox, ready in about 10 s. A "blueprint" written in code alternates deterministic steps with agent steps. Each PR runs a selected subset of about 3 million tests. A person reviews every PR | page summary |
| Spotify, Honk ([part 1](https://engineering.atspotify.com/2025/11/spotifys-background-coding-agent-part-1), [part 3](https://engineering.atspotify.com/2025/12/feedback-loops-background-coding-agents-part-3)) | Over 1 500 merged agent PRs. Verifiers start from what the component contains and run before a PR opens, outside the agent's runtime. An LLM judge runs last, after every other verifier passes. A change tests can check fully merges with no person; review then became the slow step | page summary |
| OpenAI, "Harness engineering" ([2026-02](https://openai.com/index/harness-engineering/)) | About 3.5 PRs per engineer per day. "Minimal blocking merge gates" and short-lived PRs, because "corrections are cheap, and waiting is expensive". Background agents open small cleanup PRs that are reviewed "in under a minute and automerged" | page summary |
| Anthropic, harness posts ([2025-11](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents), [2026-03](https://www.anthropic.com/engineering/harness-design-long-running-apps)) | Agents grade their own work too kindly, so a separate evaluator checks it. The evaluator is "worth the cost when the task sits beyond what the current model does reliably solo". Steps the newer model no longer needed were removed | page summary |
| StrongDM, "Software Factory" ([2026-02](https://factory.strongdm.ai/)) | Scenarios kept outside the codebase act as a holdout set, because a stored test "can be lazily rewritten to match the code". No human writes or reviews code | page summary |
| TianPan, "The merge queue is the new bottleneck" ([2026-07](https://tianpan.co/blog/2026/07/02/the-merge-queue-is-the-new-bottleneck)) | A queue that merges one PR per CI run lands at most one PR per CI duration: two an hour at 30 min. The flaky-test rate sets how often a batching queue breaks | page summary |
| Google TAP; Memon et al. (2017) ICSE-SEIP | Presubmit runs only the tests that depend on the change. The whole suite runs after submit, in batches, with culprit-finding when a batch fails | recall |
| Meta; [Machalica et al. (2019)](https://arxiv.org/abs/1810.05286) ICSE-SEIP, "Predictive test selection" | A model trained on past failures picks the tests to run. Testing cost falls "by a factor of two", and "over 99.9% of faulty changes are still reported". After landing, "once every few hours, all tests are exercised on the most recent version of master branch" | read 2026-12-22 |
| Uber; Ananthanarayanan et al. (2019) EuroSys, "Keeping master green at scale" | SubmitQueue predicts which pending changes will pass and builds them speculatively, so changes merge in parallel and main stays green | recall |

Measured on rietx, 2026-12-17 to 12-22:

- **CI.** 529 PR runs in 3 days: 130 cancelled (25 %), 45 failed. A code PR runs 9 test jobs,
  about 100 runner-minutes and 20 min of wall time. A PR branch is tested 3 times at the
  median and 7 at the 90th percentile. Jobs wait a median 0.1 min for a runner. The
  repository is public, so CI costs time only.
- **The merge path.** A shift merges one PR at a time. Each merge waits for an update to the
  latest `main` and a fresh CI run. Before that, `/pr-review` step 9 runs the whole `-m slow`
  suite on the merged tree, 27-53 min a run on a MacBook Air under shift load (176 min on a
  4-vCPU GitHub runner). A main that moves under that run voids it.
- **What the slow gate caught** (WP-2413, shift logs 2026-10-31 to 12-22). About 70 reviewer
  slow gates are logged, and none caught a defect the change brought in. Their failures were
  reds already on `main` (about 25), environment (about 13) and timeouts under load (8 or 9).
  The slow tier does catch such defects elsewhere. Authors' own full runs caught two before
  their PRs were ready. A reviewer's targeted slow run caught a third, on an outside PR already
  open (#1108, a slow test's pinned count), with no whole-suite gate. At least four
  reached `main` from PRs that skipped the slow tier, and the nightly or a later gate found them.
- **What the nightly caught** (WP-2413, 2026-11-01 to 12-21, every failed job's log). 34 of 59
  runs were red. Four were slow-tier failures a change brought in. Each was red at the first
  nightly after its merge, 4-21 h later, and repaired 15-22 h after the merge. Eleven were
  real failures that nothing before a merge runs, ten of them in the Windows fast suite. The
  other 19 were rounding on another platform, a slow or lost runner, or a dependency's
  release. On 7 nights the slow suite gave no verdict.
- **A moved main.** 928 merges reached `main` from 2026-11-01 to 12-21. `main` moved within
  40 min of 66 % of them. Not counting moves in planning files alone, which no slow test file
  names, it moved after 54 %.
- **Checking agents.** In one shift (2026-12-19, $330), blind decision checks, code reviews
  and generality judges were 29 % of the agents' spend. Work-package runners were 48 %.
- **What the checks changed** (WP-2413, counted from WP files and shift logs by two agents; lower
  bounds). *Blind decision checks*, 2026-11-22 to 12-22: 175 checks over 686 calls changed 80
  calls (12 %). By kind: 15 % of calls a user sees, 11 % of code and test design, 8 % of docs and
  process. A check costs 105-240 thousand tokens. *Code reviews before a PR opens*, 263 read
  (every December one, a third of November's): 92-95 % led to a fix in every kind of change. In
  34 reviews read closely, a user would have met 30 of 58 faults fixed in numerics, 38 of 48 in
  other source and GUI code, and 0 of 35 in tests and tooling.

### Practice adds up to

The high-volume teams test each change against what it can affect, and run the whole suite
after merging. They merge in batches, or speculatively, and treat a flaky test as a defect
because it breaks the batch. They keep person review where code changes behaviour, and let
fully checked mechanical changes through. rietx departs on two points. It runs its whole slow
suite before every code merge, and it merges one PR per CI run.

## Sources

Line numbers are at the versions above. RIETAN-FP's and FullProf's manuals are cited by
section, TOPAS's Technical Reference by section and keyword as printed.

| Program | Window | Staging and freezing | Roughness, widths, limits |
|---|---|---|---|
| GSAS-II 5.8.4 | `GSASIIpwd.getWidthsCW` (`GSASIIpwd.py:811-832`); used at `GSASIIstrMath.py:4071-4077`; FCJ in `sources/powsubs/psvfcjo.for:176-188`; reflections strictly inside the limits, `GSASIIstrIO.py:3175-3177` | hkl list once per `Refine`, `GSASIIstrIO.py:3131`; `DefaultControls`, `GSASIIobj.py:18-20`; `HessianLSQ`, `GSASIImath.py:164-432` | `SurfaceRough`, `GSASIIpwd.py:129-140`, SRA = SRB = 0 at `GSASIIdataGUI.py:2078`; width floors `GSASIIstrMath.py:3901, 3903`; no default limits (`parmMinDict` empty, `GSASIIscriptable.py:2983`); `dropOOBvars`, `GSASIIstrMain.py:1198-1230` |
| FullProf 8.20 | `Wdt`, Appendix LINE 8; floored at 3 (ran); `Ias`, LINE 4 ("reordering ... only at the first cycle") | the manual's advised order, Rietveld section; solver, Mathematical section eqs 3.5-3.7 | P₀, Cp, τ roughness, LINE 15; negative Γ_G² message in `fp2k.inf` (Sep 2002); TCH coefficients eqs 3.16-3.17 |
| TOPAS (Tech. Ref. v9) | `ymin_on_ymax`, §7.1 and the `lam` entry, default 0.001; `peak_buffer_step` and `aberration_range_change_allowed`, §7.4, Table 7-3; per-derivative rebuilds, §7.7; `extra_X_left`/`_right`, default 0.5 | §2.1 (only named parameters refine); §5 (Newton-Raphson with Marquardt, BCCG §5.1); §5.15-5.17 cycles | roughness macros §22.1.8 (signatures only); Table 2-1 in §2.17 (no u-y rows; cell, occupancy, `CS_L` rows); η's printed 0.1116 in §7.2 |
| RIETAN-FP 3.12 | `PC`, per-peak height fraction (listing text "Cut-off = PC*(PEAK INTENSITY)"); recomputed each evaluation (ran) | `NAUTO`, §17.3.17; Le Bail intensities per cycle, §10.1-10.3; stall handling, §17.8.2 | roughness models, §3.2; FCJ by Gauss-Legendre 10-100 nodes, §3.10.3; negative width refused (ran); TCH, eqs 3.66-3.67 |
| BGMN 4.2.23 | no cut seen to 22° from a peak (ran) | automatic ladder and closing run, manual §A.4 and Doebelin & Kleeberg (2015) J. Appl. Cryst. 48, 1573, §2; instrument function held, manual §2.1 | no roughness model, §6.4; B1, k1, k2, §5.5-5.6; limits by RG-CD active set, §5.1; no esd at a limit, §A.4; Profex's default limits, its UI reference §3.4.7 |
| MAUD 3.07 | `_pd_proc_ls_peak_cutoff` default 30 HWHM, `R/diffr/PseudoVoigtPeak.java:267-268` | wizard stages, `R/comp/launchRefineWizard.java` and `FilePar.prepareWizard`; per-iteration holds, `COMP_STATUS` in `FilePar` | Caglioti bounds `InstrumentBroadeningPVCaglioti.initializeAsNew`; bounds not enforced, `FilePar.checkBound`, `LeastSquareFit` |
| EasyDiffraction 0.21.1 | `cutoff_fwhm` default 0 (none), `cryspy/A_functions_base/powder_diffraction_const_wavelength.py:207`; crysfml `WDT 30`, `easydiffraction/analysis/calculators/crysfml.py:125` | everything per evaluation, `easydiffraction/analysis/calculators/cryspy.py:201, 349`; hkl margin `cryspy/procedure_rhochi/rhochi_pd.py:141-148` | widths unbounded, `variable.py:397-400`; H_G² floor, `powder_diffraction_const_wavelength.py:123` |

Sequential refinement (WP-2003, read 2026-10-24):

| Program | Where |
|---|---|
| rietx | `src/rietx/sequential.py`: `SequentialRefinement.fit` and its docstring, `refine_sequential`, `_check_factor`, `_rejected`, `_series_steps`, `PATH_DEPENDENCE_SIGMA`, `ON_ERROR_POLICIES`, `_ladder`, `_reseed_needed`, `_prefer`, `_carry_into`, `_fit_one` |
| GSAS-II 5.8.4 | `SeqRefine`, `GSASIIstrMain.py:875-1196`: cell and texture refused `:910-918`; reverse `:923-924`; `Copy2Next`, the Le Bail copy and the earlier-run start `:980-1000`; vary-list change `:1038-1058`; stop on failure `:1098-1100`, singular matrix in a sequential fit `:376-391`; carried set `:1146-1162`; exception `:1169-1173`; results table written `:1178-1180`; `dropOOBvars` `:1123, 1198-1230`. Defaults `GSASIIobj.py:22, 27`; checkboxes and the clear button `GSASIIdataGUI.py:8158-8199`; Δχ² colouring `GSASIIseqGUI.py:1491-1499, 1818-1830`; cluster-analysis outliers `GSASIIseqGUI.py:2232-2249`; scripting `seqCopy`/`Reverse Seq` `GSASIIscriptable.py:3144-3152` |
| EasyDiffraction 0.21.1 | `easydiffraction/analysis/sequential.py`: worker and caught errors `:73-170`, collected values `:330-375`, start values `:591-598`, reverse `:923-924`, resume `:1094-1110`, chunk size `:1146-1147`, one start per chunk `:1229-1233`, propagation `:1251-1262`, `fit_sequential` `:1265-1294`; defaults `easydiffraction/analysis/categories/sequential_fit/default.py:54-95` |
| MAUD 3.07 | `src/it/unitn/ing/rista/util/batchProcess.java`: exception ends the batch `:111-187`, row loop `:261-514`, analysis read per row `:284-327`, refine and save `:562-575`, GoF loop `:591-613`; dialog defaults `src/it/unitn/ing/rista/awt/BatchFileDialog.java:181, 187, 243, 297, 398-453` |
| FullProf | search-engine excerpts only, the hosts being refused: FullProf News 2004 and 2005 (`fp2k cyc …`), the cyclic-mode workshop slides `FullProf_seq.pdf` (cdifx.univ-rennes.fr), and the manual's note that the `.sum` file is appended to in cyclic mode |
| TOPAS | search-engine excerpts only: Technical Reference v8 (`num_runs`, `out`, `#include`, `out_record`) and the Durham TOPAS wiki's `sequential_refinements` page; v9 not reached |
| BGMN with Profex | search-engine excerpts only: Profex User Manual 3.13 (batch refinement, abort behaviour) and Part 3 UI reference 4.0, and the tutorial title "Profex XRD: Sequential batch refinements"; 5.7.2 and the BGMN manual not reached |
| RIETAN-FP | manual not reached; RIETPY 0.2.0's PyPI description for the third-party wrapper |

Found beside the questions, for rietx-bench rather than rietx: its BGMN case names
`LAMBDA=cu_hoelzer97`, which has no `.ano` table, so that run has no anomalous dispersion
(12 % of |F| on Pb (101)), while its `engine.toml` says it uses `cu.ano`.

A stage that fixes a parameter (WP-2208, read 2026-11-10):

- `~/Code/rietx-bench/tools/gsas2/GSAS-II-5.8.4/GSASII/GSASIIscriptable.py:2013-2105` (`do_refinements`, `iter_refinements`: `once`, `skip`), `:2108-2230` (`set_refinement`: set then clear), `:4107`, `:4190` (histogram `set_refinements`, `clear_refinements`)
- `~/Code/rietx-bench/tools/gsas2/GSAS-II-5.8.4/docs/source/GSASIIscriptable.rst:589-690` (Refinement recipe, key table, LeBail example)
- `~/Code/rietx-bench/tools/gsas2/GSAS-II-5.8.4/GSASII/GSASIIconstrGUI.py:845-866` (Hold), `GSASIImapvars.py:52`, `:1002` (`StoreHold`)
- `~/Code/rietx-bench/tools/gsas2/GSAS-II-5.8.4/GSASII/GSASIIstrMain.py:850-872` (`phaseCheck`, Fix FXU, FixedSeqVars), `:961-974` (per-histogram vary list), `:1066-1073`, `:1198` (frozen variables), `:912` (lattice refused in sequential)
- TOPAS Technical Reference v9, https://topas-academic.com/technical_reference: § 2.2 (`prm !`), § 2.3 (attributes, `val_on_continue`), § `num_runs`, § `Constant`, § quick_refine, § 20.2 Pawley and Le Bail extraction
- FullProf 8.20 manual `~/Code/rietx-bench/tools/fullprof/files/Docs/FullProf_Manual.pdf`, lines of its `pdftotext` dump: 285-296 (CYC sequential), 326 (`.new`), 589-596 (codewords), 610-640 (staged order, profile matching first), 674-692 (`Jbt=2` recipe), 3494-3508 (`Aut`)
- RIETAN-FP manual `~/Code/rietx-bench/tools/rietan/RIETAN_VENUS/documents/RIETAN-FP_manual.pdf`: § 4.1.4 (text line 2830), § 11.3 (5116), § 17.3.17 (8625)
- MAUD: `~/Code/rietx-bench/tools/maud/Maud.app/Contents/Java/Maud.jar`, classes `it/unitn/ing/rista/comp/launchRefineWizard` and `it/unitn/ing/rista/diffr/FilePar`, string table only (no Java runtime on this Mac, no source)
- WP-1548 (structure figure): ChimeraX user docs https://www.rbvi.ucsf.edu/chimerax/docs/user/commands/ (`lighting`, `autostyle`, `save`, `style`, `nucleotides`, `color`); VESTA manual https://jp-minerals.org/vesta/archives/VESTA_Manual.pdf § 9.2, § 13.4; Jmol https://chemapps.stolaf.edu/jmol/docs/ (`cmds_.js`); PyMOL wiki https://pymolwiki.org/ (`Depth_cue`, `Fog`, `Fog_start`, `Ray_trace_fog`, `Ray_opaque_background`, `Cartoon_ring_mode`, `Cartoon_ring_transparency`); Mercury user guide https://www.ccdc.cam.ac.uk/media/mercury-1.pdf § 7.1, § 7.6, § 8.2-8.4; Mol* https://molstar.org/viewer-docs/ and https://molstar.org/mol-view-spec-docs/tree-schema/

Which pairs inside a molecule a contact term checks (WP-2144, read 2026-11-13):

- GROMACS reference manual, § Topology file (`topologies/topology-file-formats.html`, manual.gromacs.org): `nrexcl` in `[ moleculetype ]`; `gen-pairs`, `fudgeLJ`, `fudgeQQ` in `[ defaults ]`; table 13
- CHARMM `nbonds.doc`, c48b2, academiccharmm.org/documentation/version/c48b2/nbonds: `NBXMOD`, `E14FAC`
- AMBER: AmberTools13 manual (ambermd.org/doc12/AmberTools13.pdf) by search excerpt; the prmtop format (ambermd.org/FileFormats.php); Cornell, W. D. et al. (1995), *J. Am. Chem. Soc.* 117, 5179 (cited, not read)
- OPLS-AA: Jorgensen, W. L., Maxwell, D. S. & Tirado-Rives, J. (1996), *J. Am. Chem. Soc.* 118, 11225 (cited, not read); the 0.5 factors from GROMACS mailing-list posts
- Rosetta: Alford, R. F. et al. (2017), *J. Chem. Theory Comput.* 13, 3031 (PMC5717763), § Terms for atom-pair interactions, eq. 5; docs.rosettacommons.org, `CountPairCrossover4`
- Probe: `probe.c` help text (`-4H`, `-3`, `-2`, `-1`; `Maxbonded = 4`); cctbx `mmtbx/probe` `probe2.py`, `excluded_bond_chain_length`; Word, J. M. et al. (1999), *J. Mol. Biol.* 285, 1711 and Chen, V. B. et al. (2010), *Acta Cryst.* D66, 12 (cited, not read)
- MoveIt Humble docs, moveit.picknik.ai: `setup_assistant_tutorial.html` § Self-Collisions; `planning_scene_tutorial.html` (Allowed Collision Matrix)
- FOX manual, objcryst-fox.readthedocs.io/en/latest/manual-crystal.html (anti-bump distances per pair of scattering powers); ObjCryst++ `Crystal.cpp` (`Crystal::GetBumpMergeCost`, `CalcDistTable`) and `Molecule.cpp` (`Molecule::GetLogLikelihood`), read for the concept only (GPL)
- DASH: Kabova, E. A., Cole, J. C., Korb, O., Williams, A. C. & Shankland, K. (2017), *J. Appl. Cryst.* 50, 1421 (abstract by search excerpt); CCDC `Verapamil_DASH.pdf` (search excerpt)
- GALLOP: github.com/mspillman/gallop README; mspillman.github.io/blog/posts/2022-05-30-restraints-for-rings-and-stereochemistry.html; Spillman, M. J. & Shankland, K. (2021), *CrystEngComm* 23, 6481 (cited, not read)
- TOPAS: topas-academic.com/technical_reference is a script viewer that a page fetch cannot read; Durham TOPAS forum threads by search excerpt only

A named set of starting values, limits and refine flags (WP-2020, read 2026-11-15):

- GSAS-II 5.8.4, `~/Code/rietx-bench/tools/gsas2/GSAS-II-5.8.4/GSASII/`: `GSASIIfiles.py:397-554` (read and write `.instprm`, flags False at `:531`, `InstrName` at `:480`); `GSASIIdataGUI.py:1867-1990` (lookup order), `:2099-2102` (reader values override), `:2130-2133` (console line); `GSASIIpwdGUI.py:2729` (load replaces), `:2820-2900` (Copy, Copy flags); `defaultIparms.py:3-117` (nine coded sets); `GSASIIscriptable.py:2013-2170` (refinement recipe), `:2962` (`set_Controls`); `docs/source/objvarorg.rst:1470-1545` (`parmMinDict`, frozen at a limit); `help/powderinst.html:1605-1630`
- TOPAS Technical Reference v9, https://topas-academic.com/technical_reference, decoded plain text: § 2 and Table 2-1 (default limits, "User defined min/max limits override the defaults"), § 1.4-1.5 (test examples as templates), § 4.1-4.4 (`macro`, `#include`, `Topas.inc`, `#ingest`, `#external_INP`, `#delete_macros`, `#define`), § 21 (batch-mode macros), the `out` and `TOPAS.LOG` entries
- FullProf 8.20: manual `~/Code/rietx-bench/tools/fullprof/files/Docs/FullProf_Manual.pdf` (`pdftotext -layout` dump lines 273-280 CYC, 400 and 424 `.out` and `.sum`, 578-583 PCR files as templates, 1009 fix V and W with an IRF, 3595-3663 and 6620-6660 IRF, 3470-3490 and 6330-6362 LINE 47); `files/News_2023` lines 41-44 (IRF geometry priority); `files/IRF_Files/readme_irf.inf` and its 47 `.irf` files (`ILL/D1A_14A100705.irf`, `ESRF/id31_LaB6_0.50184.irf`); `files/Examples/` (94 `.pcr`, `cuf1k.pcr` lines 7-8)
- RIETAN-FP 3.12 manual `~/Code/rietx-bench/tools/rietan/RIETAN_VENUS/documents/RIETAN-FP_manual.pdf`: § 16 (VESTA template), § 17.3, § 17.3.2, § 17.3.5-17.3.8, § 17.3.12 Table 17.4; bench run `rietx-bench/runs/20261011-145126-calibrate-pbso4-xray/rietan/calibrate0/pbso4.lst`
- BGMN 4.2.23: manual https://www.bgmn.de/BGMN_manual_2005.pdf § 4.1-4.3, § 9.4, § 10.3, App. A.1-A.4; local files `~/Code/rietx-bench/tools/bgmn/BGMNwin/` (`*.lam`, `*.ano`, `*.mdr`); bench fixture `rietx-bench/tests/fixtures/bgmn/pbso4.lst`; Doebelin & Kleeberg (2015) J. Appl. Cryst. 48, 1573, § 3.2-3.8 (Profex)
- MAUD 3.07, github `luttero/maud` tag v3.07, `src/it/unitn/ing/rista/`: `util/Constants.java:769`, `util/Misc.java:465-466`, `diffr/FilePar.java:64-188, 1620, 1676-1684, 2340-2431`, `diffr/XRDcat.java:2141-2155`, `diffr/DataFileSet.java:649-665`, `diffr/Sample.java:326-346`, `diffr/Parameter.java:1006-1036`, `awt/DataD.java:1665-1680`; `src/examples/instruments.mdb`, `src/examples/y2o3.par:182`
- EasyDiffraction 0.21.1, `~/Code/rietx-bench/.pixi/envs/easydiff/lib/python3.12/site-packages/easydiffraction/`: `io/edi/serialize.py:8-45`, `io/cif/serialize.py:106-155, 790, 894-897, 982-988`, `project/project.py:462-640`, `datablocks/experiment/collection.py:70-118`, `analysis/categories/fit_parameters/default.py:24-97`, `analysis/analysis.py:687-748, 1939-1950`, `core/variable.py:32, 397-400, 573-620`, `utils/utils.py:221-262, 476-492, 564, 664-700`
- rietx: `src/rietx/io/instrument_profile.py:107-200`, `src/rietx/schemas/common.py:1178-1196`, `src/rietx/gui/imports.py:448`, `src/rietx/strategy/staged.py` (`PLAN_PRESETS`, `PLAN_INFO`)

Naming an atom (WP-2140, read 2026-11-16):

- TOPAS Technical Reference v6 (PDF, read by page): p. 10-11 (§ 2.1, § 2.3), p. 95 (§ 10.18, Table 10-3), p. 105 (§ 10.22.7), p. 108 (§ 10.23.2), p. 117, p. 119-120 (`atomic_interaction`), p. 140-142 (§ 11.2), p. 160 (§ 12.2.9, signatures only)
- GSAS-II user help pages (advancedphotonsource.github.io, the help directory): `phaseatoms.html`, `phasedrawatoms.html` (§ Atom Selection, § Restraints menu), `commontreeitems.html` (§ Constraints, § Restraints)
- GSAS-II documentation, https://gsas-ii.readthedocs.io/en/latest/: `objvarorg.html` § 3.2, § 3.3.6.1; `GSASIIobj.html` § 5.1 (`G2VarObj`, `AtomIdLookup`, `MakeUniqueLabel`); `GSASIImapvars.html` § 11.3, § 11.6; `GSASIIscriptable.html` (`G2Phase.addDistRestraint`, `G2Phase.atom`, `set_refinements`)

- Search constants (2026-11-29): Kabova, Cole, Korb, López-Ibáñez, Williams & Shankland (2017),
  *J. Appl. Cryst.* 50, 1411-1420. Eggensperger, Lindauer & Hutter (2019), *JAIR* 64, 861-893.
  Hunnisett, Nyman et al. (2024), *Acta Cryst. B* 80, 517-547. Stahlberg & Byrne (2019),
  EMNLP-IJCNLP, 3356-3362. Boultif & Louër (2004), *J. Appl. Cryst.* 37, 724-731. Bergmann,
  Le Bail, Shirley & Zlokazov (2004), *Z. Kristallogr.* 219, 783-790. Hooker (1995), *J.
  Heuristics* 1, 33-42. Bartz-Beielstein et al. (2020), arXiv 2007.03488. Altomare et al., ITC
  Vol. H ch. 3.4. Gurobi reference (status codes, MIPGap, PoolSolutions). SAT Competition 2024
  rules. FOX manual, objcryst-fox.readthedocs.io, manual-algorithms.

A structure-free phase beside a structural one (WP-2321, read 2026-11-30):

- TOPAS Technical Reference v9, https://topas-academic.com/technical_reference, decoded plain text: the phase list (`str`, `xo_Is`, `d_Is`, `hkl_Is`), `hkl_Is`, "Pawley and Le Bail extraction", QUANT keywords, the Brindley section (`MVW` on an `xo_Is` phase), "Quant using hkl_Is or other non-str phases" (quant-6.inp), "Amorphous phase composition"
- GSAS-II 5.8.4, `~/Code/rietx-bench/tools/gsas2/GSAS-II-5.8.4/GSASII/`: `GSASIIstrIO.py:3019-3027` (the two flags), `:3601`, `:3636-3637`; `GSASIIstrMath.py:3782-3783`, `:4023`, `:5204-5266` (`calcMassFracs`; the stale `phase` at `:5247`); `GSASIIphsGUI.py:2336-2338`, `:12418`, `:12481-12483`; `GSASIIddataGUI.py:125-129`, `:869-879`, `:955-960`, `:989-993`
- FullProf 8.20 manual `~/Code/rietx-bench/tools/fullprof/files/Docs/FullProf_Manual.pdf`: PDF pp. 11, 15, 31, 68, 87, 89, 91
- MAUD 3.07, github `luttero/maud` tag v3.07: `Phase.java:74-75, 102-103, 141, 338`; `sfm/StructureFactorLeBailExtractor`
- Scarlett, N. V. Y. & Madsen, I. C. (2006), *Powder Diffr.* 21, 278-284, read from the PDF (eqs. 1-9, Table I, Figs. 4, 5 and 8)
- Bruker AXS, "PONKCS", slides at the eighth ICDD Pharmaceutical Powder X-ray Diffraction Symposium (secondary source; its one slag figure only)

What a run costs: unasked work, reported time, and a cost that grows (WP-2347, read 2026-12-08):

- GSAS-II `v5.8.4` (f0241ba), MAUD `v3.07` (687ee0c), EasyDiffraction `v0.21.1` (c065495, github `easyscience/diffraction-lib`, paths under `src/easydiffraction/`), cryspy `0.13.0` (4ac2c1e): shallow clones read by an agent; the GSAS-II timing and end-of-fit lines, MAUD's total and EasyDiffraction's `fitting_time` re-read by the lead
- Fitting and statistics software, each read in its GitHub repository at the default branch unless a tag is given: `scipy/scipy` (`optimize/_lsq/least_squares.py`, `optimize/_minpack_py.py`); `lmfit/lmfit-py` (`doc/fitting.rst`, `doc/confidence.rst`); `scikit-hep/iminuit` (`src/iminuit/minuit.py`, `doc/notebooks/basic.ipynb`); `wch/r-source` (`src/library/stats/R/lm.R`); `statsmodels/statsmodels` `v0.14.4` (`tools/decorators.py`); `stan-dev/docs` (`src/cmdstan-guide/stansummary.qmd`, `diagnose_utility.qmd`)
- Self-timing, rendered pages fetched and read: https://petsc.org/release/manual/profiling/ ; https://docs.lammps.org/Run_output.html ; https://manual.gromacs.org/current/user-guide/mdrun-performance.html ; https://mc-stan.org/docs/cmdstan-guide/mcmc_config.html ; https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.OptimizeResult.html . Quantum ESPRESSO's PW user guide (node19) was not reached
- Tracking: `airspeed-velocity/asv` (`README.rst`, `docs/source/writing_benchmarks.rst`, `using.rst`, `tuning.rst`); `numpy/numpy` (`benchmarks/README.rst`, `.github/workflows/linux.yml`); `scipy/scipy` (`doc/source/dev/contributor/benchmarking.rst`); `pandas-dev/pandas` (`doc/source/development/contributing_codebase.rst`, `pixi.toml`); `astropy/astropy` (`docs/development/maintainers/maintainer_workflow.rst`, `.github/workflows/ci_benchmark.yml`); https://www.sqlite.org/cpu.html § 2.3; `rust-lang/rustc-dev-guide` (`src/tests/perf.md`) and `rust-lang/rustc-perf` (`site/src/github/comparison_summary.rs`); https://codspeed.io/docs/instruments/cpu ; `JuliaCI/BenchmarkTools.jl` (`docs/src/manual.md`); https://arxiv.org/abs/1608.04295 (abstract); https://sape.inf.usi.ch/publications/asplos09 (abstract); Hoefler, T. & Belli, R. (2015), SC15, doi 10.1145/2807591.2807644, read from the author's PDF
- Growth: `cplusplus/draft` (`source/lib-intro.tex`, `algorithms.tex`); `llvm/llvm-project` (`libcxx/test/std/algorithms/alg.sorting/alg.heap.operations/sort.heap/complexity.pass.cpp`); `redis/docs` (`content/commands/lrange.md`, `get.md`); `python/cpython` (`Doc/builtins/time-complexity.rst`); `google/benchmark` (`docs/user_guide.md`); `ercoppa/aprof` wiki; `plasma-umass/bigO` and `zertyz/big-O` READMEs
- Search excerpts only, none read: Goldsmith, Aiken & Wilkerson (2007), doi 10.1145/1287624.1287681; Coppa, Demetrescu & Finocchi (2012), doi 10.1145/2254064.2254076; Zaparanuks & Hauswirth (2012), doi 10.1145/2254064.2254074; Jin et al. (2012), doi 10.1145/2254064.2254075; Dawson (2019), randomascii.wordpress.com; Nielsen, nngroup.com/articles/response-times-3-important-limits; Miller (1968), doi 10.1145/1476589.1476628; Knuth (1974), doi 10.1145/356635.356640; Wilson et al. (2014), doi 10.1371/journal.pbio.1001745; the FullProf `.sum`, BGMN, RIETAN-FP and TOPAS-forum rows

Disordered guest or solvent in a framework's pores (WP-2343, read 2026-12-09):

- GSAS-II 5.8.4, `~/Code/rietx-bench/tools/gsas2/GSAS-II-5.8.4/GSASII/`: `GSASIIstrMath.py:438-570` (`MakeSpHarmFF`), `:1287-1288` (Babinet); `GSASIIpwd.py:1066-1086` (Debye diffuse); `GSASIIddataGUI.py:646-675`; `help/phasedata.html:1614`; `help/commontreeitems.html:2118`
- FullProf 8.20 manual `~/Code/rietx-bench/tools/fullprof/files/Docs/FullProf_Manual.pdf`: PDF pp. 45, 58, 69, 79, 86, 101-104
- TOPAS Technical Reference, https://topas-academic.com/technical_reference (header "Version X"): § "Refining on f0, f' and f''" and its § "f0 from a user_y table"; `fourier_map`, `charge_flipping`
- RIETAN-FP 3.12 manual `~/Code/rietx-bench/tools/rietan/RIETAN_VENUS/documents/RIETAN-FP_manual.pdf`: § 10.5, § 11.6, § 14.6 (p. 121), § 14.7.2
- ObjCryst++ `febca1f` (GPL, concepts only): `ObjCryst/ScatteringPowerSphere.cpp:126-127, 279-285`; FOX manual `Fox/doc/source/manual-crystal.rst:51, 64`, `faq.rst:178`. DASH `2c09db6` and GALLOP `afaf30f`: repository grep, nothing found
- cctbx `cctbx_project` `4be5a80`: `cctbx/masks/around_atoms.h:25-45`; `mmtbx/masks/__init__.py:22-66, 471-479`; `mmtbx/f_model/f_model.h:34-44`; `mmtbx/bulk_solvent/bulk_solvent_and_scaling.py:142-157`, `mosaic.py:1-25`, `squeeze.py:1-25, 409`
- PLATON help, https://www.chem.gla.ac.uk/~louis/software/wingx/hlp/pla119.htm; Afonine et al. (2013), *Acta Cryst.* D69, 625 (PMC3606040, text only)
- McCusker, L. B., Von Dreele, R. B., Cox, D. E., Louër, D. & Scardi, P. (1999), *J. Appl. Cryst.* 32, 36-50, § 3, § 6; Hartmann, Hemes, Falenty & Kuhs (2011), ICGH-7, arXiv 1511.03921; Momma, Ikeda, Belik & Izumi (2013), *Powder Diffr.* 28, 184-193; Lee, Bürgi, Alshmimri & Yaghi (2018), *J. Am. Chem. Soc.* 140, 8958-8964
- Through a page fetch's summary: Carrington, Vitórica-Yrezábal & Brammer (2014), *Acta Cryst.* B70, 404-422; Poręba, Macchi & Ernst (2022), *Nat. Commun.* 13, 5288

Tests an agent writes for its own code (WP-2374, read 2026-12-16):

- Read through a page fetcher cut at about 40 000 characters, by three agents: https://arxiv.org/html/2510.20270v1 ; https://metr.org/blog/2025-06-05-recent-reward-hacking ; https://arxiv.org/html/2607.01213v1 ; https://arxiv.org/html/2410.21136v1 ; https://arxiv.org/html/2412.14137v1 ; https://arxiv.org/html/2409.09464 (v3) ; https://arxiv.org/html/2610.11835 ; https://arxiv.org/html/2612.22284 ; https://arxiv.org/html/2611.23334 ; https://arxiv.org/html/2606.20158 ; https://code.claude.com/docs/en/best-practices
- Abstract only: https://arxiv.org/abs/2610.35297 (its HTML page returned 404)
- Search excerpts only, none read: arXiv:2607.05031; arXiv:2312.13010; arXiv:2501.12862; arXiv:2402.13521; Knight & Leveson (1986), doi 10.1109/TSE.1986.6312924; Kanewala & Bieman (2014), arXiv:1804.01954; the Claude Opus 4 and Sonnet 4 system card; Beck's newsletter; dev.to/chrisships

Watching a refinement another process runs (WP-2391, read 2026-12-19):

- https://docs.aws.amazon.com/grafana/latest/userguide/v9-explore-logs.html ; https://grafana.com/docs/grafana/v9.4/explore/logs-integration ; https://learn.microsoft.com/en-us/visualstudio/liveshare/use/coedit-follow-focus-visual-studio ; https://help.figma.com/hc/en-us/articles/360040322673 ; https://docs.h5py.org/en/3.9.0/swmr.html ; https://doc.comsol.com/6.4/doc/com.comsol.help.comsol/comsol_ref_solver.36.111.html
A second writer (WP-2397, read 2026-12-20, through a page fetcher):

- `jupyterlab/jupyterlab` `packages/docregistry/src/context.ts`; https://jupyterlab-realtime-collaboration.readthedocs.io ; `marimo-team/marimo` pull request 9746; `microsoft/vscode` `src/vs/platform/files/common/fileService.ts`, `windowsFinder.ts`, `textFileSaveErrorHandler.ts`, issue 47926
- Microsoft KB 313472 and the support team's "definitive locked file" post; LibreOffice `svl/source/misc/documentlockfile.cxx`, `lockfilecommon.cxx`, `sfx2/source/doc/docfile.cxx`, `uui/inc/strings.hrc`
- Emacs `src/filelock.c`, `lisp/userlock.el`; https://vimhelp.org/usr_11.txt.html ; https://sqlite.org/rescode.html , `lockingv3.html`, `wal.html`, `walformat.html`; git `lockfile.c`, `config/core.adoc`; HDF5's file-locking page, support.hdfgroup.org/documentation/hdf5/latest/_file_lock.html
- GSAS-II `GSASIImiscGUI.py`, `GSASIIscriptable.py` (parts); topas.webspace.durham.ac.uk/tutorial_running_examples; FullProf by two searches and the EdPCR page
- Redis persistence docs; LevelDB `db/log_reader.cc`; RocksDB wiki, WAL recovery modes; systemd `JOURNAL_FILE_FORMAT` and `journal-file.c` at v245

A series' graphs beside its table (WP-2411, read 2026-12-23):

- GSAS-II 5.8.4 source; `luttero/Maud` `1bf8a84b3`; `DawnScience/dawn-ui` `2d2aa4062`, `ProcessingPerspective.java` too; https://topas.webspace.durham.ac.uk/tutorial_multitopas/ ; https://fullprofapp.readthedocs.io/en/latest/pages/gui/index.html (both through a page fetcher); arXiv:1006.0435; Gjørup et al. (2021), doi 10.21105/joss.03546
- Not read: the DAWN 2 paper, J. Appl. Cryst. 50, 959, whose page refused the fetcher

The key to a local server (WP-2403, read 2026-12-22):

- `jupyter-server/jupyter_server` `db93ba3c9272b81655b5a70b42e29035a68d5fc6`: `auth/identity.py:209-224, 374-384`, `serverapp.py:1141-1177, 1402-1418`, `log.py`
- `microsoft/vscode` `1c91914aed890a383db08033967cda600038c34a`: `src/vs/server/node/serverConnectionToken.ts:80-105`, `webClientServer.ts:336-357, 505-520`; `cli/src/commands/serve_web.rs:90, 310`
- `marimo-team/marimo` `d5a6f1db0112de8b2e635cc37ad3fe0aab06f0aa`: `marimo/_server/tokens.py` and the cookie code beside it
- https://bugs.launchpad.net/snapd/+bug/1972762 and bug 1959417; jupyter_server issue 435; RFC 6265 § 8.5

## Several patterns in one structure-solution search

Surveyed 2026-12-22 for WP-2345: what a direct-space search minimises when it is given several
patterns, how it weighs them, and what it reports. GSAS-II 5.8.4 is read in its source. FOX
rests on its documentation and its author's 2011 course slides, and its GPL code was not
opened. TOPAS rests on the TOPAS 5 Technical Reference and Durham's combined-refinement
tutorial. FullProf rests on one ILL course presentation. The founding FOX paper
(Favre-Nicolin & Černý 2002, J. Appl. Cryst. 35, 734) is not held here and was not read. DASH,
EXPO, MAUD, RIETAN-FP, BGMN and EasyDiffraction were not surveyed for this topic.

| Program | Several patterns in one search | How they are weighed | What a user can change | Read |
|---|---|---|---|---|
| FOX | yes: every data object is added to one optimisation, each with its own cost function; the PbSO₄ tutorial gives it an X-ray and a neutron pattern | the costs are added. Its author's slides sum the σ-weighted χ² of the data sets and say of synchrotron with neutron that "statistically, no scale should be applied, but for « global optimisation » algorithms rules may be bent". The FAQ prefers the integrated Rwp as each data set's cost, a normalised quantity | the choice of each data set's cost function; a displayed scale on the antibump cost | [tutorial](https://objcryst-fox.readthedocs.io/en/latest/tutorial-pbso4.html), [FAQ](https://objcryst-fox.readthedocs.io/en/latest/faq.html), [slides](https://cdifx.univ-rennes1.fr/RECIPROCS/sept2011/pdf/RECIPROCS_ANGD2011_FOX_VFN.pdf); checked (manual) |
| TOPAS | yes: simulated annealing (`Auto_T`) runs on whatever `xdd`s the file holds, and Durham's ZrW₂O₈ tutorial finds its oxygens from X-ray and neutron data together | the refinement's own objective, the weighted residuals of every point at 1/Yobs by default (Technical Reference § 9.11.1.1) | the `weighting` equation of each `xdd`. The tutorial reads each pattern's Rwp beside the total, sees the X-ray one dominate, and offers a factor of 10 on the neutron weights "for roughly equal contributions" | [Technical Reference 5](https://xraysrv.wustl.edu/web/xrd/bruker/man/TOPAS%205%20Technical%20Reference.pdf), [tutorial](https://topas.webspace.durham.ac.uk/?p=262); checked (manual) |
| GSAS-II | no: the Monte Carlo search takes one reflection set, the `Data source` chosen from the Pawley reflections, one powder or one single-crystal histogram (`GSASIIphsGUI.py:2624-2631`, `:12124-12155`) | not applicable | which reflection set | checked (source) |
| FullProf (GLOpSAnn) | the course's input file names one intensity file and one radiation | a weighted sum over kinds of cost (intensities, bond valence, distances), the weights typed by the user | each kind's weight | [slides](https://workshops.ill.fr/event/504/attachments/578/2325/GLOpSAnn.pdf); checked (manual) |

What it adds up to. The two programs that search against several patterns add one cost per
pattern, and neither ships a rule that balances them. A σ-weighted sum is the statistical
answer and TOPAS's default. Practice then lets the user lean on one pattern, and TOPAS's
tutorial does it by reading each pattern's own agreement beside the total. FOX's preferred
normalised cost is the other route, option (b) of issue #2085. rietx takes the σ-weighted sum
with `weights=` at 1, as its joint refinement does, and reports each pattern's χ² over its own
floor.

Patterns fitted apart come back on slightly different cells, so a program that takes them
needs a rule for "the same cell". This survey found none stated by the programs above. The Cambridge Structural
Database's search does: ConQuest's default tolerance is 1.5 % of the longest axis, "selected
to allow for typical experimental errors, and for the average difference in cell dimensions
observed between determinations at room and reduced temperatures"
([User Guide 2020.1](https://www.ccdc.cam.ac.uk/media/Documentation/C82017ED-FAE4-4D93-BA5A-8D841F1E4314/ConQuest-UserGuide_2020_1.pdf),
§ 12.2.1; checked (manual)). It gives a reason and no test, and a molecular crystal measured
warm and cold can pass it. So rietx sets no number: it refuses another space group or another
order of the axes, and reports the cell each pattern was fitted on.

## A list of projects beside the work

Surveyed 2026-12-30 for WP-2438: where a program lists what a person can open, and how it holds
more than one thing open. Every row was read on the page linked unless marked.

| Program or guide | The list | More than one open | Status |
|---|---|---|---|
| VS Code | the left Primary Side Bar, toggled by Ctrl+B. The Explorer in it is used to "browse, open, and manage the files and folders in your project". One click opens a preview tab ([interface](https://code.visualstudio.com/docs/editing/getting-started/userinterface)) | a tab for each file | checked (manual) |
| VS Code's guide for extensions | 3 to 5 views in a side bar at most, no deep nesting, at most three actions on an item ([side bars](https://code.visualstudio.com/api/ux-guidelines/sidebars), [views](https://code.visualstudio.com/api/ux-guidelines/views)) | not applicable | checked (manual) |
| JetBrains IDEs | a project widget in the header lists recent projects | the second project asks for this window or a new one. Project tabs exist only on macOS, by merging windows ([projects](https://www.jetbrains.com/help/idea/open-close-and-move-projects.html)) | checked (manual) |
| Microsoft's NavigationView | a left pane for 5 to 10 destinations. It docks from 1008 px, shows icons from 641 to 1007 px and a button below. Opened in a narrow window it overlays. "Two levels is ideal" ([guidance](https://learn.microsoft.com/en-us/windows/apps/design/controls/navigationview)) | not applicable | checked (manual) |
| Claude Code, desktop | sessions in a left bar, grouped by project and filtered by status ([desktop](https://code.claude.com/docs/en/desktop)). A row in its agent view names the work, its activity and its age ([agent view](https://code.claude.com/docs/en/agent-view)) | one session shown, others running | checked (manual) |
| Origin | the Project Explorer docks, floats or hides itself, and lists the inside of one project ([page](https://docs.originlab.com/origin-help/project-explorer/)) | one project a session | checked (manual) |
| Nielsen Norman Group | a vertical list suits a broad or growing set and costs width ([vertical navigation](https://www.nngroup.com/articles/vertical-nav/)) | few tabs, and no stacked rows of them ([tabs](https://www.nngroup.com/articles/tabs-used-right/)) | checked (manual) |
| GSAS-II | a tree of the inside of one project | one project a window | recall |

What it adds up to. A left list docks where there is room and overlays where there is not. It stays
two levels deep. Tabs hold the documents inside a project, and a second project usually gets a
window. Profex's site states neither a project list nor tabs. Apple's guidance on side bars did not
load. TOPAS and FullProf were not checked, nor were Cursor and Codex.
