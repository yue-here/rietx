"""Indexing schemas — the fitted peak list an indexer consumes, and the answer
it is allowed to give.

The contract this module exists to establish is **per-line σ instead of a
global tolerance knob**.  Every indexing program in the literature takes a
single "position tolerance" and applies it to every line; a fitted peak list
carries σ(2θ) per line, propagated into σ(Q), so a strong sharp reflection and
a weak shoulder are weighted by what they actually determine.  That is the same
move the refinement side made with the file's esd column (CLAUDE.md, Weights).

Thresholds are pinned here and versioned by
:data:`INDEXING_THRESHOLDS_VERSION`, following ``report/schemas.py``: an agent
reading a peak list can reproduce the decisions that produced it.

**The answer's shape is a rule, not a convenience** (WP-1024).
:class:`IndexingResult` has no ``.cell`` and no ``.best``; the only way to a
singleton is :meth:`IndexingResult.best_or_none`, gated on
:data:`Confidence` reaching ``"high"``.  The FitReport's
never-a-confident-wrong-singleton rule, one rank up — and here the type enforces
it rather than a docstring asking for it.

**Q, not d, and not 2θ.**  ``Q = 1/d²`` is linear in the reciprocal metric
(:func:`rietx.crystallography.inv_d_squared`), which is what makes cell
refinement a linear least-squares problem downstream, so Q is propagated here
once rather than re-derived by each engine.
"""

from __future__ import annotations

from typing import Annotated, Literal

import numpy as np
from pydantic import Field, field_validator, model_validator

from .._nearmiss import check_choice
from ..background.select import BackgroundSelection
from .common import Base, Diagnostic, Parameter, Provenance
from .structure import Cell

#: Any change a consumer could observe bumps the last component by one, and
#: its note in ``docs/contracts/indexing-thresholds.md`` says what changed —
#: no classification, no digest (WP-1117).
#: The number moves once per release cycle.  The first change after a release
#: bumps it, and each later change before the next release adds its own line
#: under that number, so a PR rebased onto a ``main`` already bumped keeps
#: ``main``'s number.  Decided 2026-10-15, after six concurrent PRs had
#: renumbered one another after every merge.
INDEXING_THRESHOLDS_VERSION = "1.16"

#: Position esd, in ° 2θ, past which a fitted line locates nothing and is
#: flagged ``position_unmeasured``.
#:
#: 2θ spans at most 180°, so an uncertainty of 180° admits every angle the axis
#: has: the line is not a poorly-determined position, it is no position.  That
#: matters because every consumer downstream matches on a ±kσ window, so such a
#: line matches *whatever it is compared against* — on ``FAP.XRA`` an
#: unresolved shoulder at 64.330° came back at **±1 961°**, 17 times the whole
#: measured range of 115.04°, matched every strong reflection in the ghost
#: screen, and moved the indexed cell 1 376 ppm off the certified one
#: (WP-1442).
#:
#: It is the sibling of ``no_intensity`` (WP-1110 item 14) and catches what
#: that one cannot: there the position stops being identifiable *because* the
#: component refined to no intensity, and the intensity bound is what sees it.
#: Here the component has real intensity and its position is still
#: unidentifiable, so only the esd says so.
#:
#: **The bar is the axis, not the pattern**, and that is a deliberate
#: weakening: a line uncertain by half of a 115° pattern still passes.  The
#: corpus does not contain one — measured over 1 165 usable lines from 17
#: bundled laboratory patterns, the largest position esd outside this case is
#: **0.868°**, so the bar clears the next-worst line by 207× and drops exactly
#: one line.  Making it span-relative is the change to consider if a line ever
#: lands in between; it needs the pattern's range at
#: :func:`rietx.indexing.pick.peaks_of_group`, which is public and called by the
#: GUI editor, so it costs a signature rather than a constant.
PEAK_POSITION_ESD_MAX_DEG = 180.0

#: Fitted intensity, in units of its own esd, under which a component is
#: **flagged ``no_intensity``**: it is indistinguishable from none.  The
#: bar is 1σ, not the crystallographer's "unobserved reflection" 2σ(I): at 2σ
#: the floor also dropped eight real, weak fluorapatite lines (I/σ_I 1.2–1.9)
#: that the true cell indexes, and two slow indexing-acceptance rows moved.
#:
#: Detection's 5σ height test is on the *net* above an envelope
#: (``peaks._debiased_envelope``) and the group fit's intensity esd is a separate
#: number, so a flank the envelope under-tracks gives a net that clears 5σ and a
#: fit whose intensity is a third of its own esd.  Forward-modelled silicon on a
#: background falling from ~2300 to ~800 counts over 11–22°, with 8 true lines,
#: kept 3–4 usable "lines" below its first reflection (I/σ_I 0.33–0.38) and
#: ``index_pattern`` returned no cubic cell; cropped above the flank it returned
#: the F-centred 5.431 Å cell.  Over the 798 usable lines of the 16 IUCr
#: round-robin lab patterns the floor drops 6 (0.75 %); the 5th
#: percentile is 4.9.  Re-measured under 1.12 (WP-1909), after
#: ``width_capped`` and the merged splits took their share: 3 of 785
#: (I/σ_I 0.16–0.90), and 1 of 263 on 11-BM NAC (0.15).  The flank's four
#: components now carry ``width_capped`` as well, so the floor is one of two
#: flags keeping them out of ``usable()`` there.
PEAK_NO_INTENSITY_SIGMA = 1.0

#: False-discovery rate a picked list is held to: the expected fraction of the
#: lines ``pick_peaks`` keeps that are noise.  Applied by Benjamini & Hochberg's
#: (1995, *J. R. Stat. Soc. B* 57, 289) step-up rule to each fitted component's
#: one-sided p-value of I/σ_I, over **the pattern's resolution elements**
#: (``Detection.n_trials``: ∫ d2θ / FWHM(2θ) over the picked range, the number
#: of places a line could have been), so the bar adapts to the pattern: the more
#: real lines it holds, the lower the bar each further line must clear, and a
#: line-free pattern meets the Bonferroni bar q/m.  Astronomy settled on this
#: for source detection for exactly that reason (Miller et al. 2001, *AJ* 122,
#: 3492; Hopkins et al. 2002, *AJ* 123, 1086).  A component that fails is
#: flagged ``weak_line`` (reported, not refused; see ``PeakFlag``), and q × (lines
#: kept) is reported as the expected number of false lines
#: (``PEAK_EXPECTED_FALSE_LINES``).
#:
#: **The statistic is the fitted I/σ_I, not detection's net/σ**, and that is a
#: measured choice.  The junk on #728's steep-background silicon and on F2's
#: clean synthetic (M3) are *maxima* that cleared detection's 5σ on net/σ —
#: net is genuinely large on a strong line's tail or on a flank the envelope
#: under-tracks — and that then fitted to I/σ_I = 1.0–2.6, because the group fit
#: models the neighbour's tail and the local level that net/σ cannot see.  A
#: threshold on net/σ, FDR or not, passes them all; on I/σ_I every true line of
#: those patterns sits above 28.  What the rule does **not** reach is model
#: error: a component that absorbs a shape or background misfit carries real
#: intensity (I/σ_I 6–10 on the same patterns) and no statistical threshold
#: removes it.
#:
#: 0.01 is the rate F2's design names; at it the bar sits at I/σ_I 3.2 on the
#: IUCr round-robin ``cpd-4`` (914 resolution elements, 72 lines kept) and 3.5–3.9
#: on #728's synthetic silicon.  Over the 16 round-robin lab patterns it flags 13
#: of 789 usable components (``cpd-4`` 4, ``cpd-1b``/``1d`` 2 each).
PEAK_FDR_Q = 0.01

# ----------------------------------------------------------------------
# Detection
# ----------------------------------------------------------------------
#: Net height a candidate must reach, in units of the channel's own σ.  It is
#: **σ-normalised and never relative to the global maximum**: the prototype
#: indexer used ``prominence = net.max()·0.01``, which on a pattern that is one
#: enormous reflection plus a dozen weak lines (measured on
#: ``KD1-2_5_NaCoO2``, tag ``guillemot-study``) suppresses everything but the
#: giant.  A σ-normalised threshold has no coupling between unrelated parts of
#: the pattern.  5.0 matches the existing pattern-diagnostics census.
PEAK_MIN_HEIGHT_SIGMA = 5.0
#: Topographic prominence a candidate must reach, in units of the local σ.
#: Lower than the height floor because prominence is measured against the
#: neighbouring saddle rather than the baseline, and a genuine shoulder on a
#: strong line has small prominence by construction.
PEAK_MIN_PROMINENCE_SIGMA = 3.0
#: Significance a *curvature* (shoulder) seed must reach, in units of the
#: propagated noise of the second-derivative filter.  Higher than the prominence
#: floor for a multiple-comparison reason, not a physical one: the curvature test
#: is applied at every local dip in the pattern, i.e. of order (2θ range)/FWHM ≈
#: several hundred independent trials, so a 3σ per-trial threshold yields about
#: one false shoulder per pattern *by construction* — measured, one at 31.56° on
#: a three-peak synthetic.  At 5σ the expected count is ~1e-4.  A false line is
#: far worse here than a missed shoulder: it is the "confident wrong singleton"
#: the FitReport gates exist to prevent, one rank down.
PEAK_SHOULDER_MIN_SIGMA = 5.0
#: A candidate is an **Kα2 alias** — the same reflection's second emission line,
#: not a line of its own — if it sits within this fraction of a FWHM of the
#: Bragg-predicted Kα2 position of a stronger candidate.  Why this filter has to
#: exist: once a doublet resolves (Δ2θ = 2·tanθ·Δλ/λ exceeds half a FWHM) the Kα2
#: maximum is a separate detection, lands in its own group, and — because each
#: group is fitted independently, with its own full doublet — comes back as a
#: real line with real intensity.  Measured on a synthetic Cu Kα pattern: one
#: spurious line per resolved doublet.  Stripping is not the alternative (see
#: :mod:`rietx.indexing.peakfit`); recognising the alias is.  The screen adds
#: one sampling step on top (``indexing.peaks._alias_tolerance``): both positions
#: it compares are channel maxima, and on an undersampled profile the step, not
#: the FWHM, bounds their disagreement.
PEAK_ALIAS_TOL_FWHM_FRAC = 0.3
#: Observed height ratio, as multiples of the emission line's own ``weight``,
#: inside which an alias is accepted as such.  Wide on purpose: the ratio equals
#: the weight only for a fully resolved pair, and at partial overlap the apparent
#: height at the Kα2 maximum is inflated by the Kα1 tail.  A *genuine* line that
#: happens to sit at a stronger line's Kα2 position is indistinguishable from an
#: alias in one pattern, so the drop is reported (``PEAK_KALPHA2_ALIAS``) rather
#: than made silently.
PEAK_ALIAS_RATIO_RANGE = (0.25, 4.0)
#: How many of the most prominent detections the width census averages over.
#: **Rank first, then measure** (WP-1028, measured on third-party lab data): a
#: median FWHM over *all* detections above a prominence floor read 0.071° on a
#: noisy 0.01°-step pattern whose real lines are 0.389°, because smoothing
#: ripples survive the floor as weak maxima and drag the median down by a factor
#: of five.  The median of the twelve most prominent detections recovers 0.389°.
PEAK_WIDTH_CENSUS_N = 12

# ----------------------------------------------------------------------
# Per-group profile fitting
# ----------------------------------------------------------------------
#: A component's position is bounded to ±this fraction of its seed FWHM.  The
#: analogue of Layer 1's ``VALIDITY_RADIUS_FWHM = 0.4``, and the reasoning is
#: the same one rank down: a fit that wants to move a component further than
#: half a FWHM is not reporting a small offset, and should come back at its
#: bound with a flag rather than converge somewhere unrelated.  The cause is
#: not always detection: on the 16 IUCr round-robin patterns, 8 of the 24
#: usable components on this bound were shoulders on the low-angle tail of a
#: 4-23x stronger line, and freeing the bound moved seven of the eight further
#: from any lattice line (WP-2055).
PEAK_POSITION_BOUND_FWHM = 0.5
#: Lower bound on each fitted **component** FWHM (Γ_G, Γ_L separately), as a
#: multiple of the group's seed combined Γ.  It is a *positivity floor*, not a
#: physical constraint, and it is tiny on purpose: a genuinely Lorentzian line
#: has Γ_G → 0 and a genuinely Gaussian one has Γ_L → 0, so a floor at a
#: fraction like 0.2 would forbid both limits.  All it has to do is keep Γ
#: strictly positive, since the profile is (1/Γ)·f(x/Γ) — which is the only thing
#: a softplus reparameterisation was ever buying here, and native trust-region
#: bounds keep the analytic Jacobian in physical units with no chain factor.
PEAK_WIDTH_FLOOR_FACTOR = 1e-4
#: Both bounds on the same widths, in the same unit.  A component on the upper
#: one is flagged ``width_capped`` and left out of ``usable()``.
PEAK_WIDTH_BOUND_FACTORS = (PEAK_WIDTH_FLOOR_FACTOR, 5.0)
#: Half-width of a group's fitting window, in seed FWHM beyond the outermost
#: seed.  Far narrower than the refinement's area-criterion windows
#: (``forward.WINDOW_AREA_TOL``; up to tens of FWHM at high η), and for
#: a different reason: there the whole pattern is modelled and a truncated tail
#: shows up as missing intensity under its neighbours, whereas here each window
#: is fitted alone against a frozen background, so a wide window only buys more
#: baseline error.  Truncation does not bias the reported area — the profile is
#: unit-area and *not* renormalised over the window — it costs precision on the
#: Lorentzian fraction, which is why the window is not narrower still.
PEAK_WINDOW_FWHM_MULT = 4.0
#: Re-seeding (adding a component to a group whose residual demands one) is an
#: explicit extra pass, capped at this many.  The component count per group is
#: frozen *before* each fit and never changes inside it: a fitter that adds or
#: drops a component mid-solve has a discontinuous residual, which is the
#: frozen-per-stage invariant (CLAUDE.md) one level down.
PEAK_MAX_RESEED_PASSES = 2
#: ΔBIC an added component must clear to be kept (``report.layer2.delta_bic``,
#: which already charges ``n_added·ln N``).  6.0 rather than 0 is "strong"
#: evidence on the Kass & Raftery (1995) scale: peak fitting is unusually prone
#: to spending a component on noise, and a spurious component does not merely
#: add a line — it displaces the position of the real one it splits.
PEAK_KEEP_COMPONENT_MIN_DELTA_BIC = 6.0
#: |t| of the residual's odd-cubic projection above which a peak is flagged
#: asymmetric-beyond-the-model.  The *odd-cubic* direction, not the odd-linear
#: one, because a free position already absorbs the first odd moment exactly —
#: after fitting, the leading detectable signature of unmodelled axial
#: asymmetry is the next odd term.
PEAK_ASYMMETRY_MIN_SIGMA = 4.0

# ----------------------------------------------------------------------
# List level
# ----------------------------------------------------------------------
#: Usable lines below which the list cannot be **scored** — the bar for the
#: figures of merit only, never for the search (WP-1043).  Twenty is not a round
#: number: de Wolff's M₂₀ is defined on the first twenty lines and Smith's (1977)
#: volume envelope is quoted at N = 20.  Smith & Snyder define F_N for general N
#: and recommend N = 30, so the twenty this package scores it at is its own
#: choice, tied here so the precondition cannot drift from the figures
#: (``fom.FOM_N`` aliases this constant).  It is
#: **not** a precondition for searching — a search needs enough lines to
#: over-determine the metric, which is :data:`MIN_LINES_PER_DOF`'s per-system
#: question (18 lines against cubic's one free parameter is eighteen-fold
#: over-determined).  Conflating the two was measured to refuse a question the
#: package answers perfectly: fluorite's 18 clean lines, which all three engines
#: index at −5 ppm.  Below this bar the panel shrinks by the same members for
#: every candidate (``fom.panel_undefined``), each absent figure is reported
#: with its reason on ``DataQualityReport.fom_undefined``, and the
#: ``fom_panel_reduced`` caveat caps confidence at ``"medium"``.
PEAK_MIN_USABLE_LINES = 20
# ----------------------------------------------------------------------
# Data quality (WP-1019)
# ----------------------------------------------------------------------
#: Metric degrees of freedom of the quadratic form Q(hkl) per crystal system —
#: the number of independent entries of {A..F} in
#: ``Q = Ah² + Bk² + Cl² + Dkl + Ehl + Fhk``.  A search cannot be better
#: determined than this: with fewer *usable* lines than DOF the cell is not
#: over-determined at all, and any figure of merit computed on it is fitting
#: noise exactly.  The names are the seven ``sg.crystal_system_str()`` values
#: ``params.vector`` already ties cells by, so the vocabulary is not new.
METRIC_DOF: dict[str, int] = {
    "cubic": 1, "tetragonal": 2, "hexagonal": 2, "trigonal": 2,
    "orthorhombic": 3, "monoclinic": 4, "triclinic": 6,
}
#: Usable lines per metric degree of freedom below which the data are reported
#: as unable to support a search *in that system*.  Five is not a statistical
#: threshold; it is the smallest ratio at which a wrong cell is unlikely to
#: match every line by accident, and it is what makes the abstention system-
#: dependent: 20 lines is 20× over-determined for cubic and 3.3× for triclinic,
#: which is why "enough lines" is not a single number.
MIN_LINES_PER_DOF = 5.0
#: Fewest usable lines a list is searched with at all (Mike, #1059 answer 4).
#: Under :data:`MIN_LINES_PER_DOF` in every system, a list this long is searched
#: in cubic alone, whose metric has one parameter, and a cell must index every
#: line.  A shorter one is refused.
MIN_LINES_CUBIC = 4
#: Median σ(Q)/Q above which a *fitted* list's positions are too coarse to
#: separate close candidate cells.  Read it as a *resolving power*: Q goes as
#: 1/a², so 1e-3 in Q is 0.05 % in a cubic a, on one line.  It measures how finely
#: the lines were counted, and cannot see a shift or a wrong line shape (Mike on
#: #1059, 2026-12-26).  It caps each
#: candidate (``position_precision_low``) and refuses no search: until #1059's
#: answer 4 it did.
MAX_RELATIVE_SIGMA_Q = 1e-3
#: The three physical causes of a systematic 2θ shift, in the *same* names
#: ``report/layer2.py``'s ``_POSITION_ACTIONS`` uses, so one physical cause has
#: one name package-wide.  ``tan_theta`` is deliberately **absent**: a tanθ
#: deviation is a *cell* error, not an instrument shift, and offering it here
#: would let the screen "explain" a shift by changing the very answer indexing
#: is about to produce.  WP-1020 refines the cell and the chosen shift together,
#: where the tanθ direction belongs to the cell by construction.
SHIFT_TEMPLATES: tuple[str, ...] = ("constant", "cos_theta", "sin_2theta")
#: Shift sources a downstream tolerance may **trust** as measured.  Kept separate
#: from ``ShiftScreen.source`` so the label never has to lie: a shift fitted
#: against supplied references and one recovered from harmonic reflection pairs
#: are different measurements with different failure modes — a wrong reference
#: versus accidental agreement — and an agent's next action differs, so they get
#: different names.  Trust is the thing they share, and it lives here.
TRUSTED_SHIFT_SOURCES: frozenset[str] = frozenset({"measured", "reflection_pairs"})

# ----------------------------------------------------------------------
# The reflection-pair shift screen (WP-1038)
# ----------------------------------------------------------------------
#: Largest harmonic order ``m`` a reflection pair may have.  ``m·sin θ ≤ 1``
#: confines the low member of an m = 3 pair below ~39° 2θ and an m = 8 pair below
#: ~14°, so the supply above this is dominated by accidental sine ratios rather
#: than by harmonics of a real plane.
PAIR_MAX_M = 8
#: Implied shift (° 2θ) beyond which a candidate triple is not admitted as a pair.
#: Dong (1999) §3's own window, used there to find 11 pairs in a pattern carrying
#: −0.182°.  It is deliberately *wider* than any shift this package expects to
#: measure: narrowing it would bias the estimate toward zero by truncating the
#: very tail that says the shift is large.
PAIR_WINDOW_DEG = 0.20
#: Half-width (° 2θ) of the window the concentration statistic slides over the
#: implied shifts.  Measured (WP-1038 task 0): real clusters have σ 0.0033-0.0071°
#: across the corpus, so 0.010 holds a real cluster whole while spanning 1/20 of
#: the admission window.
PAIR_CLUSTER_HALF_WIDTH_DEG = 0.010
#: Structureless replicates the concentration is tested against.  200 puts the
#: empirical p floor at 1/201, which is below the bar and cheap: the whole screen
#: costs well under a second on every list in the corpus.
PAIR_NULL_REPLICATES = 200
#: Concentration z below which the pair method declines to report a shift.
#: **Measured, not asserted**: over 3600 null replicates (18 line lists × 200),
#: z ≥ 3.0 fires on 0.83 % and z ≥ 3.5 on 0.03 % — one replicate — while every
#: fitted list in the corpus scores z ≥ 4.2 and every bare position list scores
#: z ≈ 0.  So 4 admits all seven real lists at a measured false-positive rate of
#: 1 in 3600, and the gap on either side of it is wide rather than tuned.
PAIR_MIN_Z = 4.0
#: Pairs that must agree before an amplitude is quoted at all, independent of the
#: null.  Dong (1999) §3: "at least three reflection pairs should be used and the
#: calculated zero shifts ... should be close to one another."
PAIR_MIN_CLUSTERED = 3
#: Share of the leading template's clustered pairs at which another template
#: still **competes** with it.  Where one competes, the shift's cause is not
#: nameable (``ShiftScreen.separable``), so its law is adopted into the search
#: only if the competing laws predict the same correction
#: (``workflow._adopt_measured_shift``).  A margin rather than a comparison: on
#: zircon ``constant`` reaches k = 7 against ``cos_theta``'s 8, one accidental
#: pair.  Across the corpus ``sin_2theta`` sits at 0.30-0.50 of the winner
#: wherever a shift exists.  Mike's session measured the adoption on 1 439
#: simulated lists carrying a shift (#1059, 2026-12-26): at 0.6 a single law is
#: left on one list, the right one; at 0.95 on 234, of which 83 are the wrong law.
PAIR_REFUTE_K_FRACTION = 0.6
#: Standard errors of the fitted amplitude carried into
#: :attr:`ShiftScreen.allowance_deg` on top of the amplitude itself.  **One
#: formula for both roads** — a shift fitted against supplied references and one
#: recovered from harmonic pairs produce the same kind of number, so they open
#: the same kind of window, and ``lab6_calibrated`` no longer computes it by hand.
#:
#: **The headroom term is the dangerous one, and its size was measured against
#: the answer rather than argued.**  A window must span the shift, because
#: matching happens against uncorrected positions; every degree beyond that is
#: one more coincidence a wrong lattice is allowed to have.  Swept on the two
#: known-cell datasets (WP-1038): corundum keeps the certified trigonal *R*
#: lattice at σ_sys = 0, 0.05, 0.0639 (its own amplitude) and 0.070, and flips to
#: a wrong **hexagonal P** at 0.0767; SRM 660c keeps cubic *P* at 0.0345 and
#: 0.05, flips to tetragonal *P* at 0.0532, and at 0.060 returns a 35.9 Å³ cell
#: **293 000 ppm** from the certificate *at ``high`` confidence* — the
#: confident-wrong-singleton this package exists to prevent, manufactured by
#: window width alone.  Cost moves the same way: corundum takes 50 s at 0.05 and
#: 169 s at 0.085.
#:
#: So the amplitude is safe and the headroom must be small.  It is scaled by the
#: standard error of the cluster **mean**, not by the pair-to-pair **scatter**:
#: the scatter is dominated by each pair's own σ amplified through
#: :func:`~rietx.indexing.pairs.pair_shift_sensitivity`, and using it put
#: corundum at 0.0767 — past its own breaking point — while the standard error
#: puts it at 0.0681, inside it.
SHIFT_ALLOWANCE_K_ESD = 3.0
#: Smith (1977) volume envelope, ``V ≈ 0.6·d_N³/(1/N − 0.0052)``, evaluated for
#: **triclinic** at N = 20: 13.39·d₂₀³.  Kept as the two published constants
#: rather than the product, because the formula is used at other N.
SMITH_VOLUME_C1, SMITH_VOLUME_C2 = 0.6, 0.0052

# ----------------------------------------------------------------------
# Consensus and the confidence gate (WP-1024)
# ----------------------------------------------------------------------
#: Share of the **whole usable line list** a candidate must index before it can
#: be called ``"high"`` confidence, read in two roles against the one bar: the
#: share of the lines' *intensity* gates the refuting ``indexed_fraction_low``
#: caveat, and the share of their *count* below it caps the grade at
#: ``"medium"`` through ``indexed_lines_low`` (see the last paragraph).  Note the
#: denominator: the search is driven
#: by the first :data:`~rietx.indexing.engines.DEFAULT_SEARCH_LINES` lines and
#: may leave ``n_unindexed`` of *those* unexplained, so a cell can pass the
#: search having said nothing at all about lines 21 onwards — the first of the
#: three blind spots the Pawley validation exists for.  This bar is what makes the
#: whole list count.
#:
#: 0.9 rather than a count derived from ``n_unindexed``, and the difference is
#: the point: on a 75-line list ``n_unindexed = 2`` would demand 97 %, which no
#: real pattern with an impurity or an undetected weak line can meet, while on a
#: 20-line list it would demand only 90 % anyway.  A fixed fraction lets a couple
#: of foreign lines through on a long list and still refuses a cell that explains
#: only the low-angle half.
#:
#: **Read on the intensity the cell explains, not the line count** (WP-1969,
#: issue #933; ``indexed_intensity_fraction``, falling back to
#: ``indexed_fraction`` only for a panel built without it).  A count charges a
#: cell for its own impurities twice, once in the search's acceptance and again
#: here: on SRM 660c with k weak impurity lines (drawn from the weaker half of
#: the observed intensities) the certified cell indexes exactly its own 25
#: lines, so the count put it at 25/(25 + k) and refuted it from k = 3, while it
#: explains 0.93-1.00 of the intensity through k = 6.  The weighted reading also
#: refutes what the count passes: a cell missing one strong line.  The same six
#: impurity lines drawn from the *stronger* half take the share to 0.73-0.74,
#: and the caveat fires.  The bar is unchanged; on a position-only list every
#: line weighs 1 and the two readings are one number.
#:
#: **The count still acts, as a cap** (yue-here's ruling on #1042).  From the
#: line list alone a superlattice line and an impurity line look the same, and a
#: sub-cell missing a superstructure explains every strong line, so on intensity
#: alone it could reach ``"high"`` with nothing else refuting a smaller cell.  A
#: line count under this bar therefore adds ``indexed_lines_low``, which caps
#: and does not refute (GSAS-II scores cells by count only, M20 and X20).  The
#: weak-impurity LaB6 cell grades ``"medium"`` rather than ``"low"``.
INDEX_MIN_INDEXED_FRACTION = 0.9
#: Confidence in one candidate cell.  Three levels, and the top one is
#: **agreement between independent engines** rather than any statistic: the same
#: device as ``sequential.py``'s ``direction="both"`` and the cross-backend
#: Jacobian matrix.  Two agreeing engines is the ceiling (the whole-profile Monte
#: Carlo is a measured no-go, WP-1023), not a shortfall.
Confidence = Literal["high", "medium", "low"]
#: Closed vocabulary of the reasons a candidate is *not* ``"high"``.  Closed for
#: the same reason ``report/schemas.py``'s ``ActionKind`` is: a consumer branches
#: on these, and a free-text reason cannot be branched on.  The human detail
#: belongs in the accompanying ``INDEX_*`` diagnostic, not here.
#:
#: ``engines_disagree`` — fewer than every engine run found this lattice.
#: ``geometric_ambiguity`` — a distinct lattice fits the positions as well
#: (Mighell & Santoro 1975); the partner carries the reflections that would
#: break the tie.  ``ambiguity_unchecked`` — nobody looked for such a lattice:
#: the candidate was outside the checked set, the run's clock or a cancel
#: stopped the sweep, or the sweep refused the cell.  **Capping**, apart from
#: ``geometric_ambiguity`` since thresholds 1.16 (Mike's ruling of 2026-12-23,
#: #1059 answer 1): an unasked question is not evidence against a cell.
#: ``fom_panel_disagrees`` — the panel's members put different
#: candidates first, so at least one blind spot is active.  **Capping** since
#: 1.16 (answer 3): it is one flag for the whole list, seen about as often on
#: true cells as on wrong ones.  ``not_validated`` —
#: this candidate has no validation fit behind it, either because no pattern was
#: supplied at all (``IndexingResult.validated`` is then False) or because the
#: run's ceiling expired part-way down the shortlist, which
#: ``INDEX_BUDGET_EXHAUSTED`` counts: the run-level flag and this caveat are
#: therefore not each other's negation.  ``predicted_but_absent`` — the line
#: screen found reflections this lattice predicts, that no extinction could
#: remove, inside de Wolff's window (the first twenty lines), where the
#: pattern has nothing above the picker's background envelope
#: (``PawleyValidation.predicted_but_absent_uncancellable_in_window``).
#: **Capping** since thresholds 1.12: a true cell's weak general reflections
#: below detection read absent too (corundum 5 over the full range, 0 in the
#: window), so the count keeps ``high`` out of reach and the pairwise
#: ``supercell_refuted`` is what refutes.  ``indexed_fraction_low`` — below
#: :data:`INDEX_MIN_INDEXED_FRACTION` of the usable lines' intensity.
#: ``indexed_lines_low`` — the intensity passes that bar but the cell indexes
#: fewer than :data:`INDEX_MIN_INDEXED_FRACTION` of the usable lines by count
#: (both numbers are on the panel as ``indexed_intensity_fraction`` and
#: ``indexed_fraction``); capping, because from the line list alone a sub-cell
#: missing a superstructure and a cell beside an impurity look the same.
#: ``search_incomplete``
#: — a budget expired, so a *negative* result elsewhere in the domain means
#: nothing.  ``shift_allowance_assumed`` — the matching window was widened by an
#: *assumed* systematic (``INDEX_SHIFT_ALLOWANCE``), and a cell found inside a
#: widened window absorbs the shift.  ``bravais_ambiguous`` — the lattice
#: symmetry appears only at a loose tolerance, or the two methods disagree.
#: ``volume_too_small`` — the volume is below
#: :data:`~rietx.indexing.engines.DEFAULT_MIN_VOLUME`, the floor a search keeps
#: by default; a caller's lower ``min_volume`` leaves the test at the default
#: (Mike, #1059 answer 9).  ``volume_too_large`` — the volume is over
#: :data:`~rietx.indexing.quality.VOLUME_ENVELOPE_SLACK` times Smith's (1977)
#: estimate, so the cell predicts many more lines than the pattern shows down
#: to its N-th line's d-spacing.  One caveat until 1.13 (``volume_unphysical``);
#: a record written before reads the side its volume names
#: (:func:`_split_legacy_volume_caveat`).  **Both cap** since Yue's ruling of
#: 2026-12-03 (WP-2249): a fixed bound cannot call a true cell wrong.  The
#: one-atom primitive cell of fcc Cu or bcc Fe is about 11.8 Å³, and Smith's
#: estimate is 1.40·p times a true cell's volume (p the share of its lines
#: picked), so a true cell clears the slack whenever p is under about 0.48.
#: ``validation_failed`` — the validation fit ran and diverged, which is evidence
#: about the candidate and is kept distinct from ``not_validated`` (no fit was
#: attempted): absence of a test and a failed test are not the same statement.
#: ``validation_raised`` — the validation fit stopped with an error, so nothing
#: was measured.  **Capping**, apart from ``validation_failed`` since 1.16
#: (answer 2): a raised fit is no evidence (WP-2076), and a
#: ``two_theta_limits`` that leaves too few points raises on every candidate alike.
#: ``supercell_refuted`` — another reported candidate is a sublattice of this
#: one, and the lines this one adds that no extinction could remove are seen no
#: more often than chance (``CellCandidate.supercell_checks``); the candidate is
#: ranked directly below that parent.
#: ``fom_panel_reduced`` — the list is below :data:`PEAK_MIN_USABLE_LINES`, so
#: the panel that ranked this candidate lacks the classical figures
#: (``DataQualityReport.fom_undefined`` names them with reasons); the ranking
#: stands, the scoring does not, and ``"high"`` stays exactly as unreachable as
#: the pre-WP-1043 abstention made it — capping, not refuting, because a short
#: list is not evidence *against* a cell.
#: ``position_precision_low`` — a fitted list's median σ(Q)/Q is above
#: :data:`MAX_RELATIVE_SIGMA_Q`, so close cells fit these lines alike
#: (``PEAK_POSITION_PRECISION`` names the number); capping for the same reason,
#: a list of assumed σ never raises it.
IndexCaveat = Literal[
    "engines_disagree",
    "geometric_ambiguity",
    "ambiguity_unchecked",
    "fom_panel_disagrees",
    "fom_panel_reduced",
    "position_precision_low",
    "not_validated",
    "validation_failed",
    "validation_raised",
    "predicted_but_absent",
    "indexed_fraction_low",
    "indexed_lines_low",
    "search_incomplete",
    "shift_allowance_assumed",
    "bravais_ambiguous",
    "volume_too_small",
    "volume_too_large",
    "supercell_refuted",
]
#: Caveats that **refute** a candidate rather than merely qualifying it: each is
#: positive evidence against the cell, or evidence that the data cannot choose,
#: so any one of them puts the candidate at ``"low"``.  The others cap it at
#: ``"medium"``, which therefore says that nothing has been found against the
#: cell so far, and no more: a question nobody asked caps too, so several cells
#: can be ``"medium"`` and the true one may not be listed.  The split is the whole content of the gate, so it is one
#: constant read by :func:`rietx.indexing.consensus.grade` rather than
#: a chain of conditions.
INDEX_REFUTING_CAVEATS: frozenset[str] = frozenset({
    "geometric_ambiguity", "indexed_fraction_low", "validation_failed",
    "supercell_refuted"})


#: The caveat both volume tests wrote before thresholds 1.13 split it.
_LEGACY_VOLUME_CAVEAT = "volume_unphysical"


def _split_legacy_volume_caveat(names: list, volume) -> list:
    """A record's caveat list with the pre-1.13 ``volume_unphysical`` read as
    the side its own volume names.

    The old caveat fired when the volume was under
    :data:`~rietx.indexing.engines.DEFAULT_MIN_VOLUME` or over the slack times
    Smith's estimate, so a volume under the floor is the small side and any
    other the large side.  A record whose volume was under the floor and over
    the slack at once (an envelope below 10 Å³) reads the small side alone,
    since a record does not carry its envelope.  ``names`` holds strings or, in
    :class:`CandidateEvidence`, ``{"name": …}`` dicts.
    """
    from ..indexing.engines import DEFAULT_MIN_VOLUME

    side = ("volume_too_small"
            if volume is not None and float(volume) < DEFAULT_MIN_VOLUME
            else "volume_too_large")
    out = []
    for item in names:
        if item == _LEGACY_VOLUME_CAVEAT:
            item = side
        elif (isinstance(item, dict)
              and item.get("name") == _LEGACY_VOLUME_CAVEAT):
            item = {**item, "name": side}
        out.append(item)
    return out


def _migrate_volume_caveat(data, field: str):
    """The ``mode="before"`` body both caveat-carrying models share."""
    if isinstance(data, dict) and isinstance(data.get(field), list):
        names = data[field]
        if any(n == _LEGACY_VOLUME_CAVEAT
               or (isinstance(n, dict) and n.get("name") == _LEGACY_VOLUME_CAVEAT)
               for n in names):
            data = {**data,
                    field: _split_legacy_volume_caveat(names, data.get("volume"))}
    return data


def _migrate_pawley_names(data, renames: dict[str, str]):
    """Read a record's pre-WP-2062 key under its Pawley name (schema 0.63).

    The cell check's fields were named for Le Bail until WP-2062 renamed them
    for the Pawley fit they have held since WP-2011.  As every renamed
    field's migration does (``RefinementResult._migrate_v1_2_n_background_peaks``,
    ``results._fold_renamed``), an explicit new-name value wins, the legacy key
    being a leftover then.
    """
    if not isinstance(data, dict) or not any(old in data for old in renames):
        return data
    data = dict(data)
    for old, new in renames.items():
        if old in data:
            data.setdefault(new, data.pop(old))
    return data

#: σ(2θ) in degrees assumed by :meth:`PeakList.from_positions`, which receives
#: bare positions from a publication or another program.  A typical
#: well-aligned laboratory position precision — but the number is not the point:
#: the point is that it is *assumed*, so every such line carries
#: ``"sigma_assumed"`` and downstream gates must treat the precision as
#: unmeasured rather than quote it.
PEAK_ASSUMED_ESD_DEG = 0.02

#: Flags on a line.  ``ghost_kbeta`` / ``ghost_tungsten`` — a contamination
#: line, flagged and **excluded, never subtracted** (Rachinger stripping
#: redistributes the noise and biases what is left; see
#: :mod:`rietx.indexing.peakfit`).  ``excluded`` — the caller removed it.
#: ``fit_failed`` — the group solve did not converge, so position and σ are the
#: seed, not a measurement.  ``sigma_assumed`` — σ(2θ) was supplied, not fitted.
#: ``unresolved_shoulder`` — a component kept in a group where it never
#: separated from its neighbour by half a FWHM.  ``position_at_bound`` — the fit
#: pushed to :data:`PEAK_POSITION_BOUND_FWHM`: a misplaced seed, or a component
#: absorbing profile shape the fit does not carry.  ``asymmetry_unmodelled`` — see
#: :data:`PEAK_ASYMMETRY_MIN_SIGMA`.  ``background_extrapolated`` — the line
#: stands where the background envelope was extrapolated rather than measured
#: (WP-1028 §(i)): its prominence is over a level nobody observed, so it is
#: real intensity that may not be a line.  Report, do not refuse — the
#: consumer that can weigh that should be given the chance — so it is
#: deliberately **not** in :data:`PEAK_UNUSABLE_FLAGS`, and it is a flag of its
#: own rather than a reuse of ``position_at_bound``, which means something
#: else and caught only two of the five cases that motivated this.
#: ``no_intensity`` — the component refined onto its zero intensity bound, or
#: sits under :data:`PEAK_NO_INTENSITY_SIGMA` of its own esd, so it contributes
#: nothing the data can tell from zero and its own position stops being
#: identifiable (a peak reaches the data only through ``intensity × profile``).
#: It **is** unusable: unlike the report-do-not-refuse flags above, there is no
#: judgement left for a consumer to make.  It stays in ``peaks`` for the same
#: reason ``not_separable`` does — a report must be able to say why a line went,
#: and a component a *human* placed is theirs to see and remove.
#: ``position_unmeasured`` — the fitted position esd reached
#: :data:`PEAK_POSITION_ESD_MAX_DEG`, so the line has no position at all.  Like
#: ``no_intensity`` it **is** unusable rather than reported, because there is no
#: judgement left for a consumer to make: a ±kσ window built from it admits the
#: whole axis.  It stays in ``peaks`` for the same reason the other two do.
#: ``duplicate_line`` — a component of one group within
#: :data:`~rietx.model.forward.PAWLEY_OVERLAP_FWHM_FRAC` of a better-measured
#: component of *another* group, which is one physical line fitted twice (WP-1510).
#: Detection puts every seed in exactly one group and the groups are separated by
#: that same fraction, so two groups can only meet on one line through a re-seed
#: pass, which proposes the neighbour's unmodelled maximum.  The copy stays in
#: ``peaks`` because it is what let the first group's window fit its own line,
#: and is unusable because a list that offers one line twice makes the
#: second copy a "line no candidate explains".
#: ``weak_line`` — the component's fitted I/σ_I fails the pattern's
#: false-discovery threshold (:data:`PEAK_FDR_Q`), so the list cannot tell it
#: from noise at the rate it promises for the rest.  **Reported, not refused**,
#: like ``axial_tail``: on the known-cell lab patterns a component under the bar
#: is often a real weak line — refusing them took the round-robin corundum truth
#: from 45 indexed lines to 44 and the GSAS-II fluorapatite truth to 115 of 122,
#: and moved three more indexing-acceptance rows — while on synthetic silicon
#: the same flag marks the steep-flank and tail junk and no silicon line.  The
#: consumer that can weigh it decides; the search's driven set is the place
#: F2 (§ 3, G7) puts that exclusion.  A component a human placed
#: (``origin="manual"``) is never tested: its position is the caller's claim,
#: not detection's.
#: ``unresolved_split`` — a component closer to a comparable group-mate (area
#: ratio ≥ :data:`PEAK_SATELLITE_MAX_RATIO`) than two lines of the group's
#: fitted shape can be and still show a dip — Sparrow's resolution limit
#: (:func:`rietx.indexing.peakfit.unresolved_mates`).  The pair is one line:
#: the stronger component reports it, its σ(2θ) widened to reach the merged
#: component, and the merged one stays in ``peaks``, unusable, because it is
#: part of the shape that let the line fit.
#: ``width_capped`` — the group's fitted width ran into its upper bound
#: (:data:`PEAK_WIDTH_BOUND_FACTORS`, 5 × the pattern's own width law at that
#: angle per component): a hump the fit wanted broader still, not a line of
#: the phase that set the law.  Unusable.  Raised on 6 components across the 16
#: IUCr round-robin lab patterns, every one at I/σ_I ≤ 3.9 and three at the
#: scan's opening degree (5.1–5.3°), and on 129 flank components of #728's
#: steep-background silicon.
#: ``unnamed_neighbour`` — only :func:`~rietx.indexing.fit_peaks` can raise it
#: (WP-1101): detection saw a component inside this window that the caller's
#: position list did not name, so the fit apportioned that intensity among the
#: named components and biased their positions.  The only other numeric trace
#: is χ²_red.  **Reported, not refused**: naming a subset is a legitimate
#: request — one line of a cluster is all a d-spacing lookup wants — and the
#: esd inflation by √max(χ²_red, 1) already carries the cost.  It is absent
#: from :data:`PEAK_UNUSABLE_FLAGS` for that reason, and it does not move
#: :data:`INDEXING_THRESHOLDS_VERSION`: no ``pick_peaks`` answer changes, and a
#: list that can carry the flag comes from a call that did not exist at 1.3.
#: ``tail_shoulder`` — the component carries both ``axial_tail`` and
#: ``position_at_bound`` (WP-2120).  It is a weak shoulder on the axial-tail side
#: of a much stronger group-mate, and the fit pushed it from detection's seed to
#: its position bound.  The flag **reports** the conjunction and the line stays
#: usable, as ``axial_tail`` and ``position_at_bound`` alone do (``axial_tail``
#: for WP-1043's reason, ``position_at_bound`` because real lines carry it
#: alone at I/σ_I up to 29): the maintainer ruled report-only on 2026-11-16
#: (decision 7, "keep flag, line stays usable").  On the development data every
#: component carrying both was the strong line's own tail (a census finding, not
#: a property of the conjunction: a real weak line 0.6-1.0 FWHM below a strong
#: one can carry both), which is why it is reported and a caller may exclude
#: it with the ``excluded`` flag.  Measured on three
#: unrelated lab families (the IUCr round robin, SRM 660c and SRM 1976a; the
#: fluorapatite pattern has none), 11 of 11 sit 0.62-0.95 FWHM below a mate that
#: is on the lattice line nearest to them.  Ten have no other lattice line there,
#: and the eleventh (brucite 71.80°) has one with 0.25 % of its mate's
#: intensity where the component carries 24 %.  It stays in ``peaks``, and in
#: ``usable()``, for the reason ``not_separable`` stays in ``peaks``: it is shape
#: that lets the strong line fit.
PeakFlag = Literal[
    "ghost_kbeta",
    "ghost_tungsten",
    "excluded",
    "fit_failed",
    "sigma_assumed",
    "unresolved_shoulder",
    "position_at_bound",
    "asymmetry_unmodelled",
    "not_separable",
    "background_extrapolated",
    "axial_tail",
    "kalpha2_residual",
    "no_intensity",
    "unnamed_neighbour",
    "position_unmeasured",
    "duplicate_line",
    "weak_line",
    "unresolved_split",
    "width_capped",
    "tail_shoulder",
]

#: FWHM multiple within which a weak component may be read as a stronger
#: group-mate's **axial-divergence tail** (WP-1043, acting on WP-1028's
#: census).  3.5 spans the measured census — the farthest SRM 660c tail sits
#: 2.99 fitted FWHM out — with margin.  This is nevertheless not the distance
#: knob the census ruled out (widening ``PEAK_SATELLITE_NEAR_FWHM`` reaches
#: four of six): the screen is **one-sided**, requiring the offset's sign to
#: match the aberration's 90° flip — tails point to low 2θ below 90° and to
#: high 2θ above it, and nothing else in a powder pattern flips there — which
#: is a physics signature ``PEAK_SATELLITE_NEAR_FWHM`` could never express.
#: Both flags this screen family writes are deliberately absent from
#: :data:`PEAK_UNUSABLE_FLAGS`: measured across the six real lab patterns the
#: screens hit 11 further usable components nobody has verified, so refusing
#: them blind risks losing real lines — the flag reports the evidence and the
#: consumer judges, the same rule as ``background_extrapolated`` and the
#: WP-1043 gate itself.
PEAK_AXIAL_TAIL_MAX_FWHM = 3.5

#: Flags that take a line out of :meth:`PeakList.usable`.  ``sigma_assumed``
#: and ``unresolved_shoulder`` are deliberately absent: those lines are still
#: evidence, just less precise evidence, and their σ already says so.  Dropping
#: them would discard the input the bethanechol benchmark arrives as.
#:
#: ``not_separable`` **is** here, and it is the one flag that marks a component
#: the fitter believes in as a *shape* and disbelieves as a *line* — see
#: :func:`rietx.indexing.pick._not_separable`.  It stays in ``peaks`` (a report must be able
#: to say why a line went, and the component genuinely improves the group's fit,
#: so removing it from the *model* would bias the position of the line it sits
#: on) while never being offered as evidence of a lattice.
#: ``position_unmeasured`` is here on the same footing, and it is the one that
#: shows why ``unresolved_shoulder``'s exemption needed a companion: "their σ
#: already says so" holds while σ is finite and a consumer can act on it, and
#: stops holding at ±1 961° (WP-1442).
#: ``tail_shoulder`` is **not** here (WP-2120, ruled report-only on 2026-11-16):
#: neither flag that defines it is, and the conjunction only reports.
PEAK_UNUSABLE_FLAGS: frozenset[str] = frozenset(
    {"ghost_kbeta", "ghost_tungsten", "excluded", "fit_failed", "not_separable",
     "no_intensity", "position_unmeasured", "duplicate_line",
     "unresolved_split", "width_capped"})

#: Flags that keep a line in :meth:`PeakList.usable` (scored, reported) and out
#: of the set a search is **driven** by
#: (:func:`rietx.indexing.engines.search_line_order`).  The middle ground
#: between ``usable()`` and the reported list (#934 (c)): a line the list cannot
#: tell from noise is still evidence a candidate may explain, and cheap to keep
#: in the scoring, but every driven line is one an accepted cell must index, so
#: a noise line there is a line the truth is charged for missing.
#:
#: ``weak_line`` only.  On #916's flat synthetic silicon (12.1–60°, seed 1)
#: the usable list carries 6 ``weak_line`` components (7 under the tuned
#: profile), all off the silicon lines (0.014–0.147° away, I/σ_I 1.3–2.7), and
#: with fewer than 20 usable lines every one of them was driven.  A cubic search
#: with a declared count of 2 then returned no cell on the tuned list, and an
#: all-systems search ranked the truth sixth on the untuned one and lost it on
#: the tuned one.  Driven by the 11 silicon lines, the cubic search ranks it
#: first and the all-systems searches fourth and fifth, behind trigonal and
#: tetragonal descriptions that an 11-line list cannot refute.  No
#: indexing-acceptance list drives a ``weak_line`` line, so none moves.
#: ``position_at_bound`` is not here: on the silicon every component carrying
#: it carries ``weak_line`` too, while on the real acceptance lists 2–10
#: usable components carry it alone at I/σ_I up to 29.
PEAK_UNDRIVEN_FLAGS: frozenset[str] = frozenset({"weak_line"})

#: Standard deviations above χ²_red = 1 at which a group's fit is **refuted**, and
#: therefore above which a ΔBIC verdict on adding one more component to it cannot
#: be read as evidence of a line.
#:
#: Not a flat χ²_red bar, because the groups differ in size by 5× across one
#: pattern and χ²_red's own scatter is ν-dependent: for ν degrees of freedom
#: σ(χ²_red) = √(2/ν), so the bar is ``1 + 3·√(2/ν)`` — 1.48 on an 83-point
#: window, 1.27 on a 300-point one.  Three σ, the same 99.7 % convention
#: :data:`~rietx.indexing.fom.MATCH_SIGMA` uses on positions, so one number
#: means one thing across the package.
#:
#: This is the constant that closes WP-1026's real-data obstruction, and the
#: reason it is needed is a limit of ΔBIC rather than a bad threshold in it.
#: :data:`PEAK_KEEP_COMPONENT_MIN_DELTA_BIC` asks "does the data prefer n+1
#: components to n?", which is only the same question as "is there a line here?"
#: when the n-component model is *capable of fitting*.  Measured on the bundled
#: qarr corundum pattern (Cu Kα, lab Bragg-Brentano): the strong 104 line at
#: 35.09° fits with χ²_red = **17.4** at n = 1 and **4.6** at n = 2, so both
#: models are refuted, the ΔBIC gain is enormous, and the component bought sits
#: 0.17° (≈ 1 FWHM) below the real line at 10 % of its area — carrying a small
#: esd, so it reads downstream as a well-measured line.  Detection never proposed
#: it: ``detect_peaks`` returned 41 groups with **one seed each**, and the fitter
#: returned 63 components.
#:
#: **The consequence was total, not marginal.**  With those satellites in the
#: list neither engine could index a pattern whose cell is certified; with them
#: out, both do (a = 4.7583/4.7626 Å against the certified 4.759355).  That is
#: also why the earlier diagnosis of the same failure — that the matching
#: tolerance was too tight — was wrong; see
#: :data:`rietx.indexing.engines.DEFAULT_UNKNOWN_SHIFT_DEG`.
#:
#: **It is a "the model is refuted" bar, not a goodness bar**, and its failure
#: mode is stated rather than eliminated: on a *well*-fitted group a weak close
#: neighbour is kept, and on a badly-fitted one a genuine weak neighbour is
#: demoted to ``not_separable``.  The second is the deliberate direction — a line
#: the fitter cannot separate from its neighbour's shape is not evidence, and the
#: flag says exactly that rather than deleting the component.
PEAK_REFUTED_SIGMA = 3.0
#: Distance, in the group's fitted FWHM, within which a component lies *inside* a
#: neighbour's own profile rather than beside it.  Paired with
#: :data:`PEAK_SATELLITE_MAX_RATIO`: both must hold, plus the component must have
#: come from a re-seed pass rather than from a detected maximum.
PEAK_SATELLITE_NEAR_FWHM = 1.5
#: Area ratio below which a component is a *satellite* of a group-mate — small
#: enough that the stronger line's shape error can account for it.  Measured
#: satellite ratios on the qarr lab patterns are 0.08-0.14.
PEAK_SATELLITE_MAX_RATIO = 0.25


def q_of_two_theta(two_theta_deg: np.ndarray, wavelength: float) -> np.ndarray:
    """Q = 1/d² = 4·sin²θ/λ² (Å⁻²) from 2θ in degrees."""
    tt = np.asarray(two_theta_deg, dtype=np.float64)
    return 4.0 * np.sin(np.radians(0.5 * tt)) ** 2 / wavelength ** 2


def q_esd_of_two_theta(two_theta_deg: np.ndarray, two_theta_esd: np.ndarray,
                       wavelength: float) -> np.ndarray:
    """σ(Q) from σ(2θ), by the exact derivative of :func:`q_of_two_theta`.

        dQ/d(2θ°) = (π/90)·sin(2θ)/λ²

    Note the constant: differentiating 4sin²θ/λ² with respect to 2θ *in degrees*
    gives 2·(π/180)·sin(2θ)/λ², i.e. π/90 — half of it is the θ = (2θ)/2 chain
    and the other half is the degree conversion, and it is easy to apply only
    one of the two.  Checked against a central difference in
    ``tests/test_peak_picking.py``.
    """
    tt = np.asarray(two_theta_deg, dtype=np.float64)
    esd = np.asarray(two_theta_esd, dtype=np.float64)
    return (np.pi / 90.0) * np.abs(np.sin(np.radians(tt))) / wavelength ** 2 * esd


class ObservedPeak(Base):
    """One measured line: a fitted position with its esd, width, shape, area.

    ``q``/``q_esd`` are derived from ``two_theta`` and the owning
    :class:`PeakList`'s wavelength; the list validates that they agree, so a
    consumer may use either without checking which is authoritative.

    ``fwhm`` and ``eta`` are the *group's*, not per-component values: within a group (a fraction of a degree) the widths are not
    separately identifiable, and pretending otherwise is what lets a doublet fit
    absorb an unresolved neighbour.

    Attributes
    ----------
    two_theta
        The fitted position, in degrees 2θ, at the source's first emission line. For
        a Kα doublet that is Kα1.
    two_theta_esd
        Its esd, in degrees 2θ. It is counting error, multiplied by √``chi2_red``
        where that is above 1. It leaves out an error in the zero, the specimen
        height and the line shape. Infinite where the fit could not measure the
        position. On a line that close components were merged into, it is widened to
        reach them. On a list made from positions it is assumed.
    two_theta_esd_fit
        The esd before that widening. ``None`` where nothing was merged into the
        line, since the two are then one number.
    intensity
        The area of the peak at the first emission line, in the pattern's intensity
        units times degrees. On a list made from positions, the intensity given for
        the line, or 1.
    intensity_esd
        Its esd, in the same unit. Infinite where the fit could not measure the
        area, and on a list made from positions.
    q
        1/d², in Å⁻², from ``two_theta`` and the list's ``wavelength``.
    q_esd
        The esd of ``q``, in Å⁻², from ``two_theta_esd``.
    fwhm
        The full width at half maximum, in degrees 2θ. All the lines of a group
        share it. On a list made from positions it is assumed.
    eta
        The peak shape, from 0 for a Gaussian to 1 for a Lorentzian. All the lines
        of a group share it. 0.5 on a list made from positions, where nothing was
        fitted.
    group
        A number for the group of close lines that was fitted together. Lines with
        the same number share a group.
    n_in_group
        How many lines that fit held, this one included.
    chi2_red
        The reduced χ² of that fit. Well above 1, the peak shape does not describe
        the data. Not a number (NaN) on a list made from positions.
    flags
        What was noticed about the line ([Peak flags](settings.md#peak-flags)). Some
        flags keep it out of indexing, and ``usable`` says whether one did.
    origin
        ``fitted`` for a line rietx detected, ``manual`` for one placed by a person
        or named in a call to ``fit_peaks``, ``edited`` for one a person moved.
    """

    two_theta: float               # ° 2θ of the **Kα1** (primary-line) component
    two_theta_esd: float           # ° 2θ, carrying the √max(χ²_red,1) inflation
    #: The ``unresolved_split`` merge (#934).  Written by
    #: :func:`rietx.indexing.pick.peaks_of_group`; read by the duplicate-line
    #: ranking, which must not demote a line for having absorbed a split.
    two_theta_esd_fit: float | None = None
    intensity: float               # integrated area of the primary line
    intensity_esd: float
    q: float                       # Å⁻², = 1/d²
    q_esd: float
    fwhm: float                    # ° 2θ, the group's combined Γ
    eta: float                     # pseudo-Voigt mixing (0 = Gaussian)
    group: int                     # index of the fitted group this came from
    n_in_group: int                # components fitted simultaneously with it
    chi2_red: float                # reduced χ² of that group's fit
    flags: list[PeakFlag] = Field(default_factory=list)
    #: Provenance, not a judgement.  A ``"manual"`` line's position was still
    #: *fitted*, and an ``"edited"`` line's group was refitted.  A reader weighs these differently
    #: (WP-1027's panel shows which is which); no gate in this package branches
    #: on it, because a human's decision is input, not evidence to discount.
    origin: Literal["fitted", "manual", "edited"] = "fitted"

    @property
    def d(self) -> float:
        """d-spacing (Å)."""
        return float(self.q ** -0.5)

    @property
    def usable(self) -> bool:
        return not (set(self.flags) & PEAK_UNUSABLE_FLAGS)


class PeakList(Base):
    """Every resolvable line in one pattern, with per-line σ.

    Downstream gates read ``source`` rather than inferring precision from the
    numbers; the σ of a handed list is :data:`PEAK_ASSUMED_ESD_DEG`.

    Attributes
    ----------
    peaks
        Every line, in order of angle, with those kept out of indexing.
        ``PeakList.usable`` returns the others.
    wavelength
        The wavelength of the source's first emission line, in Å. The positions are
        read at it.
    two_theta_min, two_theta_max
        The first and last angle of the data that were searched for lines, in
        degrees 2θ. On a list made from positions, the lowest and the highest
        position.
    source
        ``fitted`` where each line was fitted to a pattern, ``positions`` where the
        positions were given and their esds assumed.
    instrument_undeclared
        What the instrument left at its default when the lines were picked, as a
        sentence under ``instrument.geometry`` or ``instrument.profile``. Such a
        default makes the positions less precise. Empty where both were declared.
        ``None`` where nobody checked: the source is not a laboratory tube, the list
        was made from positions, or it was stored before the field.
    thresholds_version
        The version of the limits that the peak search and indexing use.
    diagnostics
        What was noticed about the list as a whole.
    """

    peaks: list[ObservedPeak]
    wavelength: float                        # primary emission line, Å
    two_theta_min: float
    two_theta_max: float
    source: Literal["fitted", "positions"] = "fitted"
    #: Written by
    #: :func:`~rietx.indexing.pick_peaks` and :func:`~rietx.indexing.fit_peaks`
    #: from :func:`~rietx.indexing.diagnostics.picked_undeclared` (WP-2030),
    #: since schema 0.60.  It is how ``index_pattern(peaks)`` with no instrument can still name the instrument first in ``PEAK_POSITION_PRECISION``.
    instrument_undeclared: dict[str, str] | None = None
    thresholds_version: str = INDEXING_THRESHOLDS_VERSION
    diagnostics: list[Diagnostic] = Field(default_factory=list)

    @model_validator(mode="after")
    def _q_matches_two_theta(self) -> "PeakList":
        """Q and σ(Q) are derived, so neither may drift from 2θ and σ(2θ).

        Cheap (one vectorised pass) and it makes the derived fields
        self-guarding: a caller that builds a peak by hand and forgets Q gets an
        error here rather than a silently mis-indexed pattern later.

        ``q_esd`` is checked the same way (#1236): the engines weight lines by
        :meth:`q_esd`, so an edit to ``two_theta_esd`` that left the stored
        ``q_esd`` behind would never reach the search, and nothing would say
        so.  The tolerance is relative only: σ(Q) is ~1e-5 Å⁻², so the position
        check's floor of 1.0 would make it an absolute 1e-9 Å⁻², blind to an
        edit of a line whose σ(2θ) is below ~1e-7°.  A pair where both
        numbers are non-finite agrees: an infinite σ(2θ) gives an infinite or
        undefined σ(Q), and both mean "unmeasured".
        """
        if not self.peaks:
            return self
        tt = np.array([p.two_theta for p in self.peaks])
        want = q_of_two_theta(tt, self.wavelength)
        got = np.array([p.q for p in self.peaks])
        bad = np.abs(got - want) > 1e-9 * np.maximum(np.abs(want), 1.0)
        if bad.any():
            k = int(np.flatnonzero(bad)[0])
            raise ValueError(
                f"peak {k} at 2θ = {tt[k]:.4f}° carries q = {float(got[k])!r} "
                f"but 1/d² at λ = {self.wavelength} Å is {float(want[k])!r}; "
                "build peaks with PeakList.from_positions or "
                "indexing.pick_peaks rather than setting q by hand")
        esd = np.array([p.two_theta_esd for p in self.peaks])
        with np.errstate(invalid="ignore"):
            want_esd = q_esd_of_two_theta(tt, esd, self.wavelength)
        got_esd = np.array([p.q_esd for p in self.peaks])
        agree = (np.isclose(got_esd, want_esd, rtol=1e-9, atol=0.0)
                 | (~np.isfinite(got_esd) & ~np.isfinite(want_esd)))
        if not agree.all():
            k = int(np.flatnonzero(~agree)[0])
            raise ValueError(
                f"peak {k} at 2θ = {tt[k]:.4f}° carries q_esd = "
                f"{float(got_esd[k])!r} but two_theta_esd = {float(esd[k])!r}° gives "
                f"σ(1/d²) = {float(want_esd[k])!r} at λ = {self.wavelength} Å; "
                "set both fields together, deriving q_esd with "
                "rietx.schemas.indexing.q_esd_of_two_theta, or rebuild the "
                "list with indexing.pick_peaks or PeakList.from_positions "
                "(which marks every σ assumed)")
        return self

    def usable(self) -> list[ObservedPeak]:
        """Lines fit to index: ghosts, failed fits and caller exclusions out.

        Every screen and every engine runs on this, not on ``peaks`` — the
        excluded lines are kept in the list so a report can say *why* a line was
        dropped, which a filtered-at-source list cannot.
        """
        return [p for p in self.peaks if p.usable]

    def two_theta(self) -> np.ndarray:
        return np.array([p.two_theta for p in self.usable()], dtype=np.float64)

    def two_theta_esd(self) -> np.ndarray:
        return np.array([p.two_theta_esd for p in self.usable()], dtype=np.float64)

    def q(self) -> np.ndarray:
        return np.array([p.q for p in self.usable()], dtype=np.float64)

    def q_esd(self) -> np.ndarray:
        return np.array([p.q_esd for p in self.usable()], dtype=np.float64)

    def intensity(self) -> np.ndarray:
        return np.array([p.intensity for p in self.usable()], dtype=np.float64)

    def __str__(self) -> str:
        """One row per peak between a count line and every diagnostic (WP-1545).

        The generic tree spent fourteen lines on each peak, so a 105-line list
        printed 1500 lines.  It reads fields only; ``usable`` is a filter over
        each peak's flags, as :meth:`IndexingResult.best_or_none` is over the
        candidates.
        """
        return "\n".join(self._text_lines())

    def _text_lines(self, notebook: bool = False) -> list[str]:
        from .._display import diagnostic_lines
        head = [f"PeakList: {len(self.peaks)} peaks, {len(self.usable())} usable, "
                f"{self.two_theta_min:g}–{self.two_theta_max:g}° 2θ, "
                f"λ = {self.wavelength:g} Å, source {self.source}",
                f"  {'#':>3}  {'two_theta':>10}  {'two_theta_esd':>13}  {'intensity':>10}  "
                f"{'fwhm':>6}  {'origin':7}  flags"]
        rows = [f"  {i:>3}  {p.two_theta:10.4f}  {p.two_theta_esd:13.4f}  "
                f"{p.intensity:10.1f}  {p.fwhm:6.3f}  {p.origin:7}  {', '.join(p.flags)}".rstrip()
                for i, p in enumerate(self.peaks)]
        # ``where`` names lines no row shows, such as the Kα2 aliases dropped
        # before the list was built, so it prints as IndexingResult's does
        tail = []
        for d in self.diagnostics:
            tail += diagnostic_lines(d, "  ", notebook=notebook)
        return head + rows + tail

    def _repr_html_(self) -> str:
        """The notebook form: the text in one ``<pre>``, each diagnostic's
        explanation under its ``help:`` line (WP-2039)."""
        from .._display import pre_html
        return pre_html("\n".join(self._text_lines(notebook=True)))

    @classmethod
    def from_positions(cls, two_theta: np.ndarray, wavelength: float, *,
                       intensity: np.ndarray | None = None,
                       two_theta_esd: float | np.ndarray = PEAK_ASSUMED_ESD_DEG,
                       fwhm: float = 0.1,
                       ) -> "PeakList":
        """A peak list from bare positions — a publication, or another program.

        Every line is flagged ``"sigma_assumed"`` and ``source`` is
        ``"positions"``, because an assumed σ is *unmeasured*: it must not be
        quoted as a precision, and a gate that weights lines by 1/σ² is being
        handed a constant rather than information.  Intensities default to equal
        weight, which is what a position-only list actually says.
        """
        tt = np.asarray(two_theta, dtype=np.float64)
        if tt.ndim != 1 or not len(tt):
            raise ValueError("two_theta must be a non-empty 1-D array")
        esd = np.broadcast_to(np.asarray(two_theta_esd, dtype=np.float64), tt.shape)
        inten = (np.ones_like(tt) if intensity is None
                 else np.asarray(intensity, dtype=np.float64))
        q = q_of_two_theta(tt, wavelength)
        q_esd = q_esd_of_two_theta(tt, esd, wavelength)
        order = np.argsort(tt)
        peaks = [
            ObservedPeak(
                two_theta=float(tt[i]), two_theta_esd=float(esd[i]),
                intensity=float(inten[i]), intensity_esd=float("inf"),
                q=float(q[i]), q_esd=float(q_esd[i]),
                fwhm=fwhm, eta=0.5, group=int(k), n_in_group=1,
                chi2_red=float("nan"), flags=["sigma_assumed"])
            for k, i in enumerate(order)
        ]
        return cls(peaks=peaks, wavelength=wavelength,
                   two_theta_min=float(tt.min()), two_theta_max=float(tt.max()),
                   source="positions")


class FigureOfMerit(Base):
    """One figure of merit, and **what it cannot see**.

    ``blind_spot`` is not documentation, it is a field: the panel exists because
    every published figure of merit has a failure mode, and a consumer that reads
    a value without its blind spot is one step from the confident wrong singleton
    the FitReport gates exist to prevent.

    Attributes
    ----------
    name
        Which figure it is: ``m20``, ``f_n``, ``indexed_fraction``,
        ``indexed_intensity_fraction``, ``predicted_seen_fraction``, ``m_rev`` or
        ``m_sym``.
    value
        The figure, or 0 where it could not be computed. Larger is better for all
        seven. The three fractions run from 0 to 1. Compare a value only with the
        same figure of another cell.
    n_lines
        How many observed lines it was computed from. The fractions read every
        usable line, and the others the 20 at lowest angle, or all where there are
        fewer.
    n_possible
        How many lines the lattice predicts, in the range the figure reads. 0 where
        too few lines were observed to compute it.
    k_sigma
        How close a predicted line had to lie to count as an observed one, in
        multiples of that line's esd. Only the three fractions use it. For
        ``indexed_fraction`` and ``indexed_intensity_fraction`` the esd is first
        widened by the shift allowance, as in the search.
        ``predicted_seen_fraction`` uses the esd alone, and takes the width of the
        peak instead where that is larger.
    mean_discrepancy
        The mean distance from a line to the nearest line of the other kind, each
        observed line to a predicted one for ``m20`` and ``f_n``, and each predicted
        line to an observed one for ``m_rev`` and ``m_sym``. In degrees 2θ for
        ``f_n`` and in Å⁻² for the others. For ``m20`` and ``f_n`` the worst few
        lines are left out, as ``blind_spot`` says. -1 for the three fractions,
        which do not compute it, and where there was no line to compare.
    blind_spot
        A sentence that says when this figure misleads.
    """

    name: str
    value: float
    n_lines: int
    n_possible: int
    k_sigma: float
    #: −1 is *not* zero discrepancy: nothing was measured
    mean_discrepancy: float = -1.0
    blind_spot: str = ""


class AmbiguityPartner(Base):
    """A distinct lattice whose calculated line *positions* match this one's.

    Mighell & Santoro (1975): a powder pattern carries only the **length** of the
    reciprocal vector, so distinct lattices can be indistinguishable in it.  This
    is reported, never resolved — and ``discriminating_reflections`` is what makes
    it actionable rather than merely honest: the hkl that would break the tie, with
    the 2θ where a line would have to appear (or be absent) to do so.  The
    structural twin of Layer 2's "extend the fit range".

    Attributes
    ----------
    cell
        The other lattice: a, b, c in Å and α, β, γ in degrees. It is larger than
        this candidate's cell and built from it.
    transformation
        The integer matrix that turns this candidate's axes into the other's, one
        row for each new axis.
    index
        How many times larger the other cell's volume is: 2, 3 or 4. Larger
        multiples were not tried.
    system
        ``triclinic`` for every partner, since its lines are predicted without
        assuming symmetry. It does not say what symmetry the lattice has.
    volume
        Its volume, in Å³.
    discriminating_reflections
        The indices, in the other lattice, of up to six reflections that it predicts
        and this candidate does not. All lie outside the measured range, nearest
        first. Measure there: a line at one of them favours the other lattice. Empty
        where it predicts none below 1.5 times the highest measured angle.
    discriminating_two_theta
        Where each of them would be, in degrees 2θ, in the same order.
    """

    cell: tuple[float, float, float, float, float, float]
    transformation: list[list[int]]
    index: int                      # |det| of the transformation
    system: str
    volume: float
    discriminating_reflections: list[tuple[int, int, int]] = Field(
        default_factory=list)
    discriminating_two_theta: list[float] = Field(default_factory=list)


class SupercellCheck(Base):
    """This candidate asked as a superlattice of another reported candidate.

    Written by the consensus ranking for every pair in which another reported
    candidate is a sublattice of this one, of index 2 to 4 (WP-1449).  The
    extras are this lattice's lines that the parent's lattice does not predict,
    counted only where no space-group extinction could remove them
    (:func:`rietx.indexing.ambiguity.uncancellable`), and each is *seen* when it
    falls inside an observed line's window: the matching window on the
    sublattice route, the reversed window at the resolution on containment's.
    ``p0`` is the chance of that for a position no line is at, in the same
    windows (#1263), and ``p_value`` the one-sided binomial chance of at least
    ``n_seen`` of ``n_extra``.

    ``verdict`` is ``"refuted"`` when the extras are seen no more often than
    chance and the test had the power to say otherwise, and the candidate then
    sits directly below this parent, with the refuting ``supercell_refuted``
    caveat.  ``"supported"`` means the extras seen on lines the parent leaves
    unexplained (``n_seen_unexplained``) are beyond chance, so the larger cell
    is a lattice statement the data make, and the candidate then sits directly
    above this parent unless another check refutes it (WP-1510).
    ``"undecided"`` means not even every extra seen could have reached the
    significance level at ``p0_power`` (``p0`` where that is ``None``), which
    includes a parent whose lines this one only
    repeats, or that the extras are seen beyond chance only on lines the parent
    explains.  An undecided check moves nothing.
    """

    parent_cell: tuple[float, float, float, float, float, float]
    parent_system: str
    parent_centring: str
    #: how many of the parent's primitive cells one of this lattice's holds;
    #: 0 when the parent is not a sublattice (``relation="containment"``)
    index: int
    #: ``"sublattice"``: the parent is an index-2-to-4 sublattice of this
    #: lattice.  ``"containment"`` (thresholds 1.12): every observed line the
    #: parent indexes, this lattice indexes, and this one's line set is the
    #: denser — the relation ``indexing.screen.contains`` asks, which reaches
    #: cubic I √2·a₀ over cubic F a₀ and a trigonal description of a cubic
    #: truth, neither a sublattice pair
    relation: Literal["sublattice", "containment"] = "sublattice"
    n_extra: int
    n_seen: int
    p0: float
    p_value: float
    #: of the ``n_seen``, those seen on an observed line the parent's lattice
    #: leaves unexplained; ``"supported"`` is the binomial chance of at least
    #: this many falling below α at the same ``p0``.  ``None`` in a record
    #: written before thresholds version 1.7, which did not count them
    n_seen_unexplained: int | None = None
    #: the chance rate the power check read, counted in windows floored at the
    #: assumed shift bound: refuted needs ``p0_power ** n_extra`` below α.
    #: ``None`` where no floor was declared (the check then reads ``p0``), and
    #: in a record written before #1263, whose ``p0`` was itself the floored
    #: rate
    p0_power: float | None = None
    verdict: Literal["supported", "refuted", "undecided"]
    #: ° 2θ of the extras nothing was seen at, lowest first and at most six:
    #: where to look in the pattern for the lines the larger cell needs
    absent_two_theta: list[float] = Field(default_factory=list)


class BravaisOpinion(Base):
    """What gemmi and spglib each say about a candidate's lattice symmetry.

    The serialisable face of :class:`rietx.indexing.reduce.BravaisScreen`, and
    it keeps the two opinions **apart** on purpose: gemmi's tolerance is a Le Page
    obliquity in *degrees* and spglib's is a ``symprec`` in *Å*, so a
    disagreement between them is information about the cell rather than a bug in
    either — it is what genuine pseudosymmetry looks like.  ``ambiguous``
    raises ``INDEX_BRAVAIS_AMBIGUOUS``.

    Attributes
    ----------
    system
        The crystal system both programs support at their strictest tolerance: the
        lower of ``system_gemmi`` and ``system_spglib``.
    system_loosest
        The highest crystal system either program reports at any tolerance tried.
    obliquity_deg
        How far the lattice is from the symmetry of ``system_loosest``, in degrees.
        It is the smallest angle allowed between a lattice direction and the plane
        normal it should lie along at which gemmi reports that symmetry. ``None``
        where gemmi does not report it within 3°, and in a result stored before the
        field.
    system_gemmi
        What gemmi reports with 0.5° allowed.
    system_spglib
        What spglib reports with one esd of the cell lengths allowed. ``triclinic``
        also where spglib refused the cell.
    ambiguous
        ``True`` where ``system_loosest`` is higher than ``system``. Refine in
        ``system`` and test the higher one.
    methods_disagree
        ``True`` where ``system_gemmi`` and ``system_spglib`` differ.
    reduced_cell
        The primitive Niggli-reduced cell that both programs were given: a, b, c in
        Å and α, β, γ in degrees.
    """

    system: str
    system_loosest: str
    #: Le Page (1982)'s obliquity of a would-be twofold axis; since thresholds
    #: 1.15
    obliquity_deg: float | None = None
    system_gemmi: str
    system_spglib: str
    ambiguous: bool = False
    methods_disagree: bool = False
    reduced_cell: tuple[float, float, float, float, float, float] = (0.0,) * 6


#: how a summary line names :attr:`PawleyValidation.mode`
_MODE_NAMES = {"lebail": "Le Bail", "pawley": "Pawley"}

#: the fits a cell check can run: :attr:`PawleyValidation.mode`'s vocabulary
#: and ``validate_by_pawley``'s ``mode=`` choices, so the two cannot drift
ValidationMode = Literal["lebail", "pawley"]


class PawleyValidation(Base):
    """A candidate cell tested against the **whole pattern** by a structure-free fit.

    The fit is Pawley since WP-2011 and was Le Bail before it, and
    :func:`~rietx.indexing.workflow.validate_by_pawley` still runs Le Bail when
    asked; :attr:`mode` says which ran.  The class was ``LeBailValidation``
    until WP-2062 named it for the fit it runs.

    Why this is mandatory rather than optional: the figure-of-merit panel is
    computed on ≤20 lines and is structurally blind to three things the whole
    profile sees — lines beyond the panel, reflections *predicted where there is
    no intensity*, and impurity content.  The middle one is the classic
    doubled-cell false positive and M₂₀ cannot see it at all (Oishi-Tomiyasu
    2013): its ``N_poss`` denominator penalises an oversized cell only weakly.
    Layer 0's strong-negative-residual detector sees it directly, and
    :attr:`predicted_but_absent` is that count.

    ``rwp`` is the figure the indexing literature reports as the Le Bail Rwp.  It is
    deliberately *not* a member of the ranking panel: the panel ranks every
    candidate and this costs a refinement, so it is computed for the shortlist
    only and used to *validate* rather than to order.  Reading it as a rank would
    also reintroduce the blind spot it exists to close: a converged fit of a
    bigger cell fits at least as well.

    The fit is **single-phase**, since a candidate is one lattice.

    Attributes
    ----------
    background_terms
        The number of Chebyshev terms in the fit's background, where
        ``size_background=True`` chose it from the data. Never fewer than the
        instrument declared. ``None`` where the background was fitted as
        declared, either because sizing was not asked for or because its scan
        raised (``INDEX_VALIDATION_BACKGROUND_UNSIZED``).
    background_selection
        The scan that chose ``background_terms``: every order it tried, with its BIC
        and Durbin-Watson d. ``index_pattern`` scans once for all its candidates and
        keeps the scan on ``IndexingResult.background_selection``, so here it is
        ``None`` after that call, and wherever ``background_terms`` is ``None``.
    """

    rwp: float
    gof: float
    #: the **absence-free lattice** group the fit used — not a space group, which
    #: is not known yet (WP-1025).  An absence-carrying group would hide exactly
    #: the reflections whose absence is not yet established.
    space_group: str
    n_reflections: int
    #: lines the lattice predicts where the pattern has no intensity.  Since
    #: thresholds 1.12 the line screen's count (``indexing/screen.py``): merged
    #: predicted lines, testable (resolved from every picked component and
    #: quiet in the peak-list model) and with nothing above the picker's
    #: background envelope at the measured width — inputs the candidate
    #: cannot buy.  With no peak list supplied it is the older count against
    #: the fit's own background (``absent_source``).  ``None`` when the check
    #: did not run (``status="failed"``) or the screen was asked and measured
    #: nothing (``absent_source="line_screen"`` with ``n_lines_screened``
    #: ``None``), since a count of 0 reads as "none absent" (WP-2329, #1612;
    #: a record written before schema 0.63 carries 0 there)
    predicted_but_absent: int | None = None
    #: of those, the lines no space group of this lattice could extinguish
    #: (``ambiguity.uncancellable``); ``None`` before C3 (thresholds 1.12) or without a screen
    predicted_but_absent_uncancellable: int | None = None
    #: of *those*, the lines inside de Wolff's window — positions up to the
    #: Q of the 20th usable line, where a true cell's lines are strong enough
    #: to be detected.  The ``predicted_but_absent`` caveat fires on this one.
    predicted_but_absent_uncancellable_in_window: int | None = None
    #: which detector produced the count.  "line_screen" with
    #: n_lines_screened None means the screen was asked and measured
    #: nothing (a peak list with no usable line): predicted_but_absent is
    #: then ``None``, not a count, and every absence count below is None
    absent_source: Literal["line_screen", "fitted_background"] = "fitted_background"
    #: the screen's denominator: predicted lines merged at the resolution in
    #: the peak list's range.  ``n_reflections`` is the fit's and counts every
    #: reflection, so ``predicted_but_absent`` is a share of *this* number
    n_lines_screened: int | None = None
    #: of those, the lines inside de Wolff's window: the denominator of the
    #: absence density below
    n_lines_screened_in_window: int | None = None
    #: ``predicted_but_absent_uncancellable_in_window`` over
    #: ``n_lines_screened_in_window``: the share of the lines this cell
    #: asserts inside the window that read absent where no extinction could
    #: explain it.  The density form of the count, as Smith & Snyder's (1979)
    #: F_N weighs its lines by N/N_poss.  Reported only; the caveat fires on
    #: the count
    predicted_but_absent_density_in_window: float | None = None
    #: the windowed uncancellable absences above what the lowest density
    #: among the run's screened candidates implies for this cell's window
    #: lines, A − N_w·d_min: the density compared across candidates, as
    #: WRIP20 (Altomare et al. 2009) is read against the best candidate.
    #: 0 for the cleanest candidate and for a lone one, so it cannot stand in
    #: for the count.  Written by ``index_pattern``; reported only
    predicted_but_absent_excess_in_window: float | None = None
    #: observed peaks with no calculated reflection nearby — impurity content, or
    #: a wrong cell: each stands 5 esds above the calculated curve with no
    #: tick within 0.08°·λ/1.5405 Å or half a line's width, the larger of the
    #: two and never over 0.08° (``indexing.workflow``).  Compare the count
    #: between cells on one pattern: a correct cell reads from 0 to tens.  A
    #: laboratory instrument whose axial divergence is not declared leaves extra
    #: peaks beside correct lines, so a difference of a few peaks says nothing.
    #: For a second phase read the candidate's ``unindexed_two_theta``.
    #: ``None`` when the check did not run, as for ``predicted_but_absent``
    unmatched_observed: int | None = None
    #: ° 2θ of each, so the report is actionable rather than a count.
    #: ``None`` when the check did not run; ``[]`` is a check that ran and
    #: found none absent
    predicted_but_absent_two_theta: list[float] | None = None
    #: the reflection each of those is, paired with it by index (WP-2329):
    #: the position is in the check's own frame, so a reader that wants the
    #: line on another axis (a candidate's ticks) finds it by its hkl, never by
    #: the nearest position.  A line the screen merged at the resolution
    #: carries its first member.  ``None`` on a record written before schema
    #: 0.63 and on a check that failed
    predicted_but_absent_hkl: list[tuple[int, int, int]] | None = None
    #: ° 2θ of each unmatched peak; ``None`` when the check did not run
    unmatched_observed_two_theta: list[float] | None = None
    #: the underlying refinement's status; ``"failed"`` when the fit
    #: raised, which measured nothing and is no evidence against the candidate
    status: str = "converged"
    n_stages: int = 0
    diagnostics: list[Diagnostic] = Field(default_factory=list)
    #: the decomposition the fit ran.  ``validate_by_pawley`` writes
    #: ``"pawley"`` unless asked for ``"lebail"``, and has since WP-2011 (schema
    #: 0.60).  A record written before then carries no key and was a Le Bail
    #: fit, which is what the default reads.
    mode: ValidationMode = "lebail"
    #: the Chebyshev terms the fit's background carried, when
    #: ``size_background=True`` chose them from the data (WP-2113): never fewer
    #: than the instrument declared.  ``None`` when the background was fitted as
    #: declared: sizing was not asked for, or its scan raised
    #: (``INDEX_VALIDATION_BACKGROUND_UNSIZED``).  A scan that stopped at its cap
    #: says ``BACKGROUND_ORDER_AT_CAP``, on the run from ``index_pattern`` and in
    #: ``diagnostics`` from ``validate_by_pawley``
    background_terms: int | None = None
    #: the order scan behind :attr:`background_terms`, from a direct
    #: ``validate_by_pawley(size_background=True)``.  ``None`` when nothing was
    #: scanned or the scan raised, and on an ``index_pattern`` candidate, whose
    #: run holds the one scan (:attr:`IndexingResult.background_selection`).
    #: ``selected`` is the scan's order; the fit carries more where more were
    #: declared
    background_selection: BackgroundSelection | None = None

    @model_validator(mode="after")
    def _absent_hkl_pairs_with_its_positions(self):
        hkl, tt = self.predicted_but_absent_hkl, self.predicted_but_absent_two_theta
        if hkl is not None and (tt is None or len(hkl) != len(tt)):
            raise ValueError(
                f"predicted_but_absent_hkl has {len(hkl)} rows for "
                f"{'no' if tt is None else len(tt)} positions in "
                "predicted_but_absent_two_theta; they are paired by index")
        return self


class CellCandidate(Base):
    """One candidate lattice, with everything needed to rank or reject it.

    Deliberately *not* named "solution" and deliberately carrying no "is correct"
    field.  ``found_by`` is the engines that produced it — agreement between
    independent engines is the confidence, the same device as the cross-backend
    Jacobian matrix and ``direction="both"`` — plus ``"prior"`` for a checked
    prior cell, which is not an engine and counts toward no agreement
    (WP-2082); ``ambiguity`` is populated
    whenever a geometrically indistinguishable partner exists.

    ``cell`` is a bare (a, b, c, α, β, γ) tuple in Å and degrees, kept so for
    the JSON shape; ``a`` … ``gamma`` name its members and :meth:`to_cell`
    builds a :class:`~rietx.schemas.structure.Cell` from it (WP-1510).  Two
    settings of one lattice are one candidate: a prior declared twice, once
    with an acute and once with an obtuse monoclinic angle, is checked as two
    priors, each named in ``INDEX_PRIOR_USED``, and the consensus merges them
    into one row, because its deduplication compares reduced cells.

    Attributes
    ----------
    cell
        a, b, c in Å and α, β, γ in degrees, in the conventional setting. A
        monoclinic cell has b as its unique axis and β obtuse.
    cell_esd
        Their esds, in the same order and units. 0, or a rounding error from it, for
        an angle the symmetry fixes. They come from how precisely the lines were
        measured, and leave out a displaced specimen or a wrong zero, which can move
        the cell by many esds.
    system
        The crystal system.
    centring
        The Bravais centring letter: ``P``, ``A``, ``B``, ``C``, ``I``, ``F`` or
        ``R``. ``R`` is on hexagonal axes.
    lattice_group
        The most symmetric space group with this crystal system and centring. It has
        no absences beyond the centring's. The crystal's own space group is not
        known yet.
    volume
        The volume of ``cell``, in Å³.
    volume_esd
        Its esd, in Å³.
    af
        The six numbers A to F the search refined, in Å⁻². They predict each line
        from 1/d² = A·h² + B·k² + C·l² + D·kl + E·hl + F·hk, with the indices of
        ``cell``.
    engine_cell
        The cell as the search found it, before it was changed to the conventional
        setting. Equal to ``cell`` where nothing changed. ``None`` for a candidate
        that indexing did not build, such as one made by hand.
    change_of_basis
        The integer matrix that turns the axes of ``engine_cell`` into those of
        ``cell``, one row for each new axis. The identity where nothing changed.
        ``None`` where ``engine_cell`` is.
    n_indexed
        How many observed lines the cell accounts for.
    n_lines
        How many usable lines it was tried against.
    n_search_unindexed
        How many of the lines the search worked from the cell leaves unaccounted
        for. Those are normally 20 strong lines at low angle. ``None`` where they
        were not counted.
    unindexed_two_theta
        The angle of every usable line the cell leaves unaccounted for, in degrees
        2θ, ascending. They can belong to a second phase. ``None`` where they were
        not listed.
    engines_unfinished
        The engines that did not finish searching this crystal system. One of them
        missing from ``found_by`` is no evidence against the cell. Empty where all
        finished. ``None`` where it was not recorded.
    chi2_red
        The reduced χ² of the cell against the lines it accounts for. Each line's
        esd is first widened by the shift allowance, so a value well below 1 is
        usual where that is assumed. Well above 1, the cell does not explain the
        positions.
    shift_template
        The systematic 2θ shift refined with the cell: ``constant`` for a zero
        error, ``cos_theta`` for a displaced specimen, ``sin_2theta`` for
        transparency. ``None`` where none was refined.
    shift_coefficient
        Its size, in degrees 2θ, multiplied by 1, cos θ or sin 2θ to give the shift
        at each angle. Positive where the lines were observed at too high an angle.
        0 where none was refined.
    shift_esd
        Its esd, in degrees 2θ. 0 where none was refined.
    fom
        The figures of merit the candidate was ranked by. ``m20`` and ``f_n`` are
        left out where there are fewer than 20 usable lines. Empty where the cell
        predicts too many lines to score.
    found_by
        The engines that found this lattice. ``prior`` stands for a cell you gave,
        and does not count as an engine.
    ambiguity
        Larger lattices that would put lines at the same measured positions. Empty
        where none was found, and also where nobody looked. An entry in
        ``confidence_caveats`` then tells the two apart.
    supercell_checks
        One check for each other candidate that this one is a larger version of.
        Empty where there is none. ``None`` where nobody looked, as for a cell you
        gave that no engine found.
    bravais
        What symmetry gemmi and spglib find in the lattice. ``None`` where one of
        them stopped with an error on it, and where nobody asked.
    pawley
        How well the cell fits the whole pattern. ``None`` where that fit did not
        run: no pattern was given, validation was turned off, the candidate was not
        among those checked, or the time ran out.
    confidence
        ``high`` where every engine that ran found the lattice and there is no
        caveat. ``low`` where the grading has not run, fewer than two engines found
        it, or a caveat counts against it. ``medium`` otherwise. It grades the
        evidence, and does not say the cell is right.
    confidence_caveats
        Every caveat on the candidate ([The confidence
        gate](indexing.md#the-confidence-gate)). Any one of them keeps the grade
        below ``high``.
    diagnostics
        Findings about this candidate alone.
    formula_units
        How many formula units the volume would hold, from average atomic volumes. A
        guide to Z: close for an organic crystal, and often far too low for an
        inorganic one. ``None`` where no ``formula`` was given.
    """

    cell: tuple[float, float, float, float, float, float]
    #: Precision, never accuracy.  Calibrate the instrument on a
    #: standard with its certified cell held (``instrument_calibrate``) before quoting
    cell_esd: tuple[float, float, float, float, float, float]
    system: str
    centring: str = "P"
    #: what the FoM denominators count, and the starting point for WP-1025's
    #: extinction-symbol screen
    lattice_group: str = ""
    volume: float = 0.0
    volume_esd: float = 0.0
    #: carried into the setting :attr:`cell` is reported in
    af: tuple[float, float, float, float, float, float] = (0.0,) * 6
    #: WP-1923.  Written by :func:`~rietx.indexing.engines.to_cell_candidate`
    #: on every candidate it builds
    engine_cell: tuple[float, float, float, float, float, float] | None = None
    #: M, integer and unimodular, with (reported basis rows) = M · (engine
    #: basis rows): a monoclinic cell is re-set to b unique, a and c the
    #: shortest translations normal to b, β obtuse
    #: (:func:`~rietx.indexing.reduce.conventional_setting`).  Same writer as
    #: :attr:`engine_cell`
    change_of_basis: tuple[tuple[int, int, int], tuple[int, int, int],
                           tuple[int, int, int]] | None = None
    n_indexed: int = 0
    n_lines: int = 0
    #: driven lines (``engines.search_line_order``) this cell leaves unindexed:
    #: since the inlier rule the search's acceptance reports this count rather
    #: than capping it (``engines.INLIER_FRACTION``).  Written by
    #: :func:`~rietx.indexing.engines.to_cell_candidate` when it is handed the
    #: driven set
    n_search_unindexed: int | None = None
    #: the residue a second-phase pass would index next.  Same writer as
    #: :attr:`n_search_unindexed`
    unindexed_two_theta: list[float] | None = None
    #: under the rule the answer rests on: stopped inside the system, by a
    #: clock, a cancel or a size cap, or never reached it (Mike, #1059 answer
    #: 5).  It moves no rank and no grade.  Written by
    #: :func:`~rietx.indexing.consensus.consensus`
    engines_unfinished: list[str] | None = None
    chi2_red: float = 0.0
    shift_template: str | None = None
    shift_coefficient: float = 0.0
    shift_esd: float = 0.0
    fom: list[FigureOfMerit] = Field(default_factory=list)
    found_by: list[str] = Field(default_factory=list)
    ambiguity: list[AmbiguityPartner] = Field(default_factory=list)
    #: ``None`` until the consensus ranking has asked, so an unasked question
    #: never reads as "no parent"
    supercell_checks: list[SupercellCheck] | None = None
    #: WP-1020's screen
    bravais: BravaisOpinion | None = None
    #: ``None`` caps the candidate at ``"medium"`` rather than being silently
    #: ignored.  ``lebail`` until WP-2062; a record carrying that key reads it here
    pawley: PawleyValidation | None = None
    #: filled by the consensus gate, and deliberately **not** an "is correct"
    #: field
    confidence: Confidence = "low"
    confidence_caveats: list[IndexCaveat] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _split_volume_caveat(cls, data):
        """A record written before thresholds 1.13 still loads (schema 0.63)."""
        return _migrate_volume_caveat(
            _migrate_pawley_names(data, {"lebail": "pawley"}), "confidence_caveats")

    diagnostics: list[Diagnostic] = Field(default_factory=list)
    #: Hofmann's (2002) average atomic volumes (WP-2030): :attr:`volume` over one formula unit's volume at the
    #: run's temperature (``IndexingResult.formula`` and ``.temperature``).
    #: Written by :func:`rietx.index_pattern`.  A number, judged by no diagnostic.
    #: On an organic or metal-organic cell the true Z usually lies within a few
    #: per cent of it (one crystal scatters about 4 %, Hofmann Fig. 1).  An
    #: ionic or mainly inorganic cell reads low, often far low (his § 3 (iii)):
    #: the 16 inorganic standards measured read 0.38-0.87 of their Z.  The one
    #: bound that holds for any formula is the window's ceiling, so the true Z
    #: is at least this number over 1.25, short of a porous framework whose
    #: formula leaves its pore contents out.
    formula_units: float | None = None

    @property
    def a(self) -> float:
        return self.cell[0]

    @property
    def b(self) -> float:
        return self.cell[1]

    @property
    def c(self) -> float:
        return self.cell[2]

    @property
    def alpha(self) -> float:
        return self.cell[3]

    @property
    def beta(self) -> float:
        return self.cell[4]

    @property
    def gamma(self) -> float:
        return self.cell[5]

    def to_cell(self) -> Cell:
        """The candidate's cell as a :class:`~rietx.schemas.structure.Cell`,
        every parameter fixed.  The esds stay on ``cell_esd``: a ``Parameter``
        carries none."""
        return Cell(**{k: Parameter(value=float(v)) for k, v in zip(
            ("a", "b", "c", "alpha", "beta", "gamma"), self.cell)})

    def fom_value(self, name: str) -> float | None:
        """One panel member by name, or None — never a KeyError, because which
        members exist depends on what could be computed."""
        for f in self.fom:
            if f.name == name:
                return f.value
        return None


class ShiftTemplateFit(Base):
    """One systematic-shift template fitted **alone** to the deviations.

    The separability ratio is computed on ``residual_ss`` and not on R², because
    every template scores R² ≈ 0.99 against a clean trend
    (``report/schemas.py``'s ``SEPARABILITY_MIN_SS_RATIO``).

    Attributes
    ----------
    name
        The template: ``constant`` for a zero-point shift, ``cos_theta`` for a
        displaced specimen, ``sin_2theta`` for a transparent one.
    coefficient
        The template's amplitude, in degrees 2θ. The shift of a line, observed less
        true position, is this times 1, cos θ or sin 2θ. From reflection pairs it is
        NaN where no pair fits the template.
    stderr
        The standard error of ``coefficient``, in degrees 2θ. It comes from the
        scatter of the lines about the template, or of the reflection pairs that
        agree. ``None`` where fewer than two pairs do, since one pair has no scatter.
    r2
        The share of the lines' weighted squared shifts that the template accounts
        for, from 0 to 1. ``None`` from reflection pairs, which do not compute it, and
        where every shift is exactly 0, which leaves nothing to account for.
    residual_ss
        What the template leaves. It is the sum over the lines of the squared shift
        left, each divided by its squared esd, and has no unit. From reflection
        pairs it is 1 over the number of pairs that agree, and 1 where none does.
        Smaller is better in both.
    """

    name: str
    coefficient: float
    stderr: float | None
    r2: float | None
    residual_ss: float


class ReflectionPairScreen(Base):
    """Evidence behind a shift measured from harmonic reflection pairs.

    Reported in full rather than summarised because the method's failure mode is
    *accidental agreement*, and the only way a reader can judge that is to see how
    much agreement there was against how much a structureless list of the same
    size produces.  ``z`` is that comparison; everything else is what it was
    computed from.

    Attributes
    ----------
    n_pairs
        How many of the pairs examined imply a shift of at most 0.2° 2θ either way.
        This and the numbers below are for the template that gathers the most pairs.
    n_candidate_triples
        How many pairs of lines were examined: those whose sin θ stand in a ratio
        that rounds to a whole number from 2 to 8.
    n_clustered
        The most pairs whose shifts all lie within 0.01° 2θ of one pair's. The shift
        reported is averaged over them.
    null_k_mean, null_k_std
        The mean and the standard deviation of ``n_clustered`` over random lists,
        each with as many lines over the same range and no lattice behind them.
    z
        ``n_clustered`` less ``null_k_mean``, divided by ``null_k_std``. A shift is
        reported from 4 upwards, with three pairs or more. Infinite where the random
        lists all gave one smaller number.
    p_value
        The share of the random lists that gather at least as many pairs, with this
        list counted as one of them. With 200 lists it cannot be below 1/201.
    null_replicates
        How many random lists were drawn.
    seed
        The seed they were drawn with.
    scatter_deg
        The standard deviation of the shifts of the ``n_clustered`` pairs, in degrees
        2θ. 0 for fewer than two pairs.
    n_clustered_by_template
        ``n_clustered`` under each of the three templates, by name. A template that
        gathers far fewer pairs than another is not the cause. Empty on a record
        stored before the field.
    declined_reason
        Why no shift was reported, as a sentence. ``None`` where one was.
    """

    #: the window is :data:`PAIR_WINDOW_DEG`, the ratio's limit :data:`PAIR_MAX_M`
    n_pairs: int
    n_candidate_triples: int
    #: the cluster's half-width is :data:`PAIR_CLUSTER_HALF_WIDTH_DEG`
    n_clustered: int
    #: drawn uniformly in sin²θ
    null_k_mean: float
    null_k_std: float
    z: float
    p_value: float
    null_replicates: int
    seed: int
    scatter_deg: float
    #: On corundum ``sin_2theta`` gathers 3 pairs where the others gather 10, and
    #: ``constant`` and ``cos_theta`` tie to within one pair on every dataset
    #: measured.  Empty before thresholds 1.15.
    n_clustered_by_template: dict[str, int] = Field(default_factory=dict)
    declined_reason: str | None = None

    @model_validator(mode="before")
    @classmethod
    def _drop_refuted_templates(cls, data):
        """A record written before thresholds 1.15 still loads.  Its list of
        templates called refuted has no field now (#1059, 2026-12-26)."""
        if isinstance(data, dict) and "refuted_templates" in data:
            data = {k: v for k, v in data.items() if k != "refuted_templates"}
        return data


class ShiftScreen(Base):
    """Which physical cause a systematic 2θ shift has, or that it has none
    that can be named over the range measured.

    ``best`` always names the template that fits best; ``separable`` says
    whether that name means anything.  The asymmetry is the point: when the
    templates are collinear over the sampled angles the *magnitude* is still
    well determined (all three remove the same amount at those angles, so a cell
    refined against any of them lands in the same place) while the *cause* is
    not, and reporting the cause anyway is the confident-wrong-singleton failure
    one rank up from the FitReport's.

    Attributes
    ----------
    n_lines
        How many lines the screen was given.
    templates
        The three templates, each fitted on its own. Empty where no shift was
        measured, and with fewer than two lines.
    best
        The template that fits best. Read ``separable`` before you take it as the
        cause. ``None`` where ``templates`` is empty.
    separable
        Whether the lines tell ``best`` from the other two. Against reference
        positions the next best has to leave more than twice its ``residual_ss``.
        From reflection pairs both others have to gather fewer than 60 % as many
        pairs. ``False`` also where no shift was measured.
    separability_ratio
        The ``residual_ss`` of the next best template over that of ``best``, at most
        1e6. 0 where it was not computed: from reflection pairs, and where no shift
        was measured.
    max_collinearity
        How alike two of the templates are over the angles of these lines, as the
        largest cosine between two, from 0 to 1. Near 1, lines at these angles cannot
        name the cause, however well they are measured. 1 for fewer than two lines.
    sigma_sys_deg
        The scatter that ``best`` leaves, in degrees 2θ: the standard deviation of
        the shifts left, or of the reflection pairs that agree. Where neither was
        tried it is the value the caller declared. 0 where nothing gave one, and
        with only two lines.
    prediction_spread_deg
        What naming the wrong cause would cost: the largest difference between the
        shifts that the templates predict at any of the lines, in degrees 2θ. A
        template that fits clearly worse than ``best`` is left out, by the limits of
        ``separable``. 0 where one template is left, and where no shift was measured.
    allowance_deg
        How far from an observed line a search has to look for a calculated one, in
        degrees 2θ. It is the size of the ``best`` amplitude plus three times its
        standard error, since a search compares with uncorrected positions. 0 where
        no shift was measured.
    source
        ``measured`` where the lines were compared with reference positions,
        ``reflection_pairs`` where the shift came from the list alone, and
        ``unavailable`` where no shift was measured. That last is not a shift of zero.
    pairs
        The evidence from the reflection pairs, also where they gave no shift.
        ``None`` where they were not tried.
    """

    n_lines: int
    templates: list[ShiftTemplateFit] = Field(default_factory=list)
    best: str | None = None
    separable: bool = False
    separability_ratio: float = 0.0
    max_collinearity: float = 0.0
    #: the σ_sys floor WP-1020's tolerance model adds in quadrature to each
    #: line's own σ
    sigma_sys_deg: float = 0.0
    #: Only the **competitive** templates count, within
    #: ``SEPARABILITY_MIN_SS_RATIO`` of the best residual sum of squares, and
    #: the qualifier is load-bearing.  Measured (WP-1019) on a 0.10° cos θ
    #: displacement sampled over 10-25° 2θ, where the screen correctly refuses to
    #: name a cause: over **all three** templates the predictions differ by
    #: 0.046°, nearly half the shift — but ``sin_2theta`` is not competitive
    #: there (it fits worse by more than the ratio bar), and over the two that
    #: are, the spread is **0.0011°**, about 1 % of the shift.  So the plan's
    #: conclusion holds — the *cell* stands while the *cause* does not — but only
    #: with "competitive" in it: a template the data rejects is not a candidate
    #: cause, and averaging it in overstates the risk forty-fold.  Read this field
    #: rather than inferring the risk from ``separable``.
    prediction_spread_deg: float = 0.0
    #: **Not** ``sigma_sys_deg``, and the difference is the whole reason this
    #: field exists: ``refine_with_shift`` fits the template only after a
    #: candidate survives.  Measured on SRM 660c the two are 0.0078° and
    #: 0.037°, a factor 4.3, and declaring the smaller one makes the search find
    #: **nothing** while declaring the larger one recovers the certificate.  The
    #: standard errors are added so a list whose shift is consistent with zero
    #: (11-BM NAC: 0.0003°) still opens a window wide enough for the precision
    #: behind that zero.
    allowance_deg: float = 0.0
    #: Written by :func:`rietx.indexing.quality.assess_peak_list`.  Which of the
    #: first two produced a number matters because their failure modes differ (a
    #: wrong reference versus accidental agreement); what they share is trust,
    #: and that is :data:`TRUSTED_SHIFT_SOURCES` rather than a widened label.
    source: Literal["measured", "reflection_pairs", "unavailable"] = "unavailable"
    pairs: "ReflectionPairScreen | None" = None


class DataQualityReport(Base):
    """Is this peak list fit to index, and what does it already say?

    ``supports_indexing`` answers "can this list be **searched**" — the
    per-system :data:`MIN_LINES_PER_DOF` question, with
    :data:`MIN_LINES_CUBIC` lines enough for a cubic search — and is read by ``index_pattern`` before any budget is spent.  **Abstention
    is a result**: a list that cannot support a search in any system comes back
    with ``supports_indexing = False`` and a reason, never as an exception and
    never as a ranked list of cells with nothing behind it.  "Can it be
    **scored**" is a separate, weaker precondition (WP-1043): a list short of
    :data:`PEAK_MIN_USABLE_LINES` is still searched over
    ``systems_supported``, with the undefined figures named in
    ``fom_undefined`` and confidence capped by the ``fom_panel_reduced``
    caveat.

    Every threshold this verdict rests on is a module constant in
    ``schemas/indexing.py`` with its reasoning.

    Attributes
    ----------
    n_usable
        How many lines indexing may use, as ``PeakList.usable`` returns them.
    n_total
        How many lines the list holds, those kept out of indexing included.
    two_theta_min, two_theta_max
        The first and last angle of the data that were searched for lines, in
        degrees 2θ. On a list made from positions, the lowest and the highest
        position.
    source
        ``fitted`` where each line was fitted to a pattern, ``positions`` where the
        positions were given, with esds that were assumed or given beside them.
    sigma_two_theta_median, sigma_two_theta_worst
        The median and the largest esd of a usable line's position, in degrees 2θ.
        NaN with fewer than two usable lines, as the next two are.
    relative_sigma_q_median
        The median of σ(Q)/Q over the usable lines, with no unit. Above 1e-3 cells
        that lie close together are hard to tell apart. A fitted list is still
        searched there, and no candidate is then graded ``high``.
    sigma_over_spacing
        The median σ(Q) over the mean gap between neighbouring lines in Q, with no
        unit. Above about 1 the lines are not resolved, and no search can tell a
        right cell from a wrong one.
    lines_per_dof
        For each crystal system, the usable lines per free parameter of its cell.
        Empty with fewer than two usable lines.
    systems_supported
        The crystal systems with at least 5 usable lines per free cell parameter. On
        four lines it is ``cubic`` alone, and a cell then has to index every line.
        Empty where the list cannot be searched.
    fom_undefined
        The figures of merit that need more lines than the list has, each with the
        reason. The ranking does without them. Empty from 20 usable lines upwards,
        and with fewer than two, where nothing was assessed.
    volume_envelope
        For each crystal system, Smith's (1977) estimate of the cell volume, in Å³.
        It is read from the d-spacing of the 20th usable line, or of the last where
        there are fewer. The caller can name another line, and from the 193rd on the
        estimate is infinite. It is a mean and not a limit, so a search goes up to
        1.5 times it. Empty with fewer than two usable lines.
    shift
        What is known of a systematic shift of the lines. ``None`` with fewer than
        two usable lines.
    supports_indexing
        Whether the list can be searched in any crystal system. It takes four usable
        lines.
    abstained_reason
        Why it cannot be searched, as a sentence. ``None`` where it can.
    thresholds_version
        The version of the limits the report was made with.
    diagnostics
        What was noticed, as messages with a code.
    """

    n_usable: int
    n_total: int
    two_theta_min: float
    two_theta_max: float
    source: Literal["fitted", "positions"]
    sigma_two_theta_median: float
    sigma_two_theta_worst: float
    #: judged against :data:`MAX_RELATIVE_SIGMA_Q`
    relative_sigma_q_median: float
    sigma_over_spacing: float
    #: the system-dependent half of "enough lines" (:data:`MIN_LINES_PER_DOF`)
    lines_per_dof: dict[str, float] = Field(default_factory=dict)
    #: ``["cubic"]`` on a list of :data:`MIN_LINES_CUBIC` lines
    systems_supported: list[str] = Field(default_factory=list)
    #: A property of the *peak list* — its line count — not of any candidate
    #: (WP-1043), so the panel shrinks by exactly these members for every
    #: candidate alike and Borda ranks over what remains.  Filled from
    #: ``fom.panel_undefined``, the one authority, at
    #: :data:`PEAK_MIN_USABLE_LINES`.
    fom_undefined: dict[str, str] = Field(default_factory=dict)
    #: **Per system** because the estimate differs by up to 96× across them (a
    #: cubic F lattice shows ~96× fewer distinct lines than a primitive triclinic
    #: one of the same volume, so the same N lines admit a correspondingly larger
    #: cell).  One number would therefore either exclude the true cubic cell or
    #: be useless for triclinic.
    volume_envelope: dict[str, float] = Field(default_factory=dict)
    shift: ShiftScreen | None = None
    supports_indexing: bool = True
    abstained_reason: str | None = None
    thresholds_version: str = INDEXING_THRESHOLDS_VERSION
    diagnostics: list[Diagnostic] = Field(default_factory=list)


# ----------------------------------------------------------------------
# the search controls — one spec behind every chair (WP-1045)
# ----------------------------------------------------------------------
class SearchSpecSpec(Base):
    """Mirrors ``indexing.engines.SearchSpec``; every engine reads the same one.

    Flat and complete rather than a handful of convenience knobs, because the
    engines' **agreement** is the confidence and that only means something if
    they were given identical bounds: a per-engine option would make ``high``
    a statement about two different searches.

    **This is the one control surface** (WP-1045).  It lived in ``agent.py``
    (WP-1024) until the GUI needed the same fields; now the agent re-exports
    it (the ``StageSpec``/``PlanSpec`` precedent), the project document embeds
    it (``ProjectDoc.indexing``), and the GUI form renders it — held
    field-for-field against the frozen dataclass by
    ``tests/test_search_controls.py``, so a control added to one chair fails
    a test until every chair has it.  Vocabulary validators import the live
    registries lazily (engines register on package import, and
    ``engines.py`` imports this module); the neutral descriptions here are
    deliberate — the live-quoted ones belong to the surface that *exports* a
    schema (``agent.py``'s field descriptions), never to the shared model.
    """

    systems: list[str] | None = Field(None, description=(
        "crystal systems to search; None = all seven, run in decreasing "
        "symmetry order because a cubic answer costs seconds and a triclinic "
        "search costs minutes, so whoever gets the cubic answer first can "
        "stop"))
    centrings: dict[str, list[str]] | None = Field(None, description=(
        "Bravais centrings to try, per system (e.g. {'cubic': ['P', 'I']}); "
        "None or an absent system = the centrings searched by default. "
        "Monoclinic also takes 'A' and 'I', and orthorhombic 'A' and 'B', which "
        "only a caller who asks gets; A and B are reported as C. An "
        "empty list is refused — omitting the key is how a system keeps its "
        "default set, and skipping a system entirely is `systems`' job"))
    min_d_axis: float = Field(2.0, gt=0.0, description=(
        "shortest principal d-spacing (Å) to consider — a bound on d(100), which "
        "for an oblique cell is slightly stronger than a bound on a"))
    max_d_axis: float = Field(25.0, gt=0.0, description=(
        "longest principal d-spacing (Å); raising it costs exponentially, since "
        "domain size is what an exhaustive search pays for"))
    min_volume: float = Field(15.0, gt=0.0)
    max_volume: float | None = Field(None, description=(
        "cell-volume ceiling (Å³), taken verbatim — explicit narrowing is the "
        "caller's own act. None takes Smith's (1977) per-system envelope from "
        "the data-quality report (which differs by up to 96x across systems), "
        "with the calibration slack the engines apply to a mean line"))
    n_unindexed: Annotated[int, Field(ge=0)] | Literal["inliers"] | None = Field(
        None, description=(
            "None (default): a cell may leave 2 search lines unindexed, and a "
            "run that ends with no lattice two engines agree on is searched "
            "again under 'inliers' (INDEX_INLIER_RETRY), then, still with no "
            "agreement, on the lines at or above 5 % of the strongest "
            "(INDEX_WEAK_LINE_RETRY). 'inliers': accept a "
            "cell indexing at least 60 % of the search lines (and n_dof + 4) "
            "including the 5 strongest — a list whose lines carry one "
            "intensity has no 'strongest' and keeps 2; no retry. An int: that "
            "absolute count, no retry; raising it MANUFACTURES cells — every tolerated "
            "line is one more coincidence a wrong metric is allowed — so it is "
            "a statement about the specimen. Every rule reports what a cell "
            "left (CellCandidate.n_search_unindexed)"))
    n_search_lines: int = Field(20, ge=2, description=(
        "observed lines the search is DRIVEN by — the strongest N, scored "
        "afterwards against every usable line. Raising it is not free and not "
        "safe: under a declared n_unindexed a cell must index all but that "
        "many of THESE, an absolute budget, so every extra foreign line "
        "admitted can refute the true cell rather than merely rank it lower "
        "(measured: a 68-line list loses its certified lattice entirely at "
        "32); the default inlier rule scales with N instead"))
    k_sigma: float = Field(3.0, gt=0.0, description=(
        "matching window in units of each line's own sigma; 3 is a calibrated "
        "99.7 % window, not a knob"))
    shift_allowance_deg: float = Field(0.0, ge=0.0, description=(
        "systematic 2theta allowance (deg) you have MEASURED, e.g. from an "
        "internal standard — the shift's AMPLITUDE the matching window must "
        "span (ShiftScreen.allowance_deg), never the residual scatter a "
        "template leaves (ShiftScreen.sigma_sys_deg): the two differ 4.3x on "
        "a certified pattern and declaring the scatter finds no cell at all. "
        "Leave 0 and the engines assume 0.05 deg and say so with "
        "INDEX_SHIFT_ALLOWANCE — which caps confidence, because a cell found "
        "inside a widened window absorbs the shift (+1400 ppm measured)"))
    shift_template: str | None = Field(None, description=(
        "'constant' | 'cos_theta' | 'sin_2theta' — re-fit a surviving candidate "
        "with this shift column, which is the fix for the allowance above; a "
        "shift is only identifiable against reference positions and a candidate "
        "cell is what supplies them"))
    budget_seconds: float = Field(30.0, gt=0.0, description=(
        "wall clock per (engine x crystal system) SLICE of the search, not per "
        "run: a default three-engine, seven-system call is up to 3x7x30 s of "
        "search before the probe and validation. An engine stopped by it "
        "reports search_complete[system] = false, and a negative result there "
        "is not evidence. total_budget_seconds is the whole-run bound, and "
        "under it no slice runs longer than the search's time divided by "
        "the number of engines"))
    total_budget_seconds: float | None = Field(None, gt=0.0, description=(
        "wall-clock ceiling for the WHOLE run — search, probe and validation "
        "together. The run still returns a complete IndexingResult over what "
        "was reached; systems_searched/search_complete distinguish searched, "
        "truncated and not reached, and INDEX_BUDGET_EXHAUSTED names them. "
        "None (default) leaves the ceiling to `preset`; setting it overrides "
        "the preset's and the result records preset='custom'"))
    preset: str | None = Field(None, description=(
        "search preset governing the whole-run ceiling, from the live "
        "SEARCH_PRESETS registry. None resolves to the default ('quick', a "
        "measured ceiling with truncation reported loudly); 'full' is the "
        "unbounded pre-1.0 behaviour, one rerun away"))
    max_candidates: int = Field(12, ge=1)
    seed: int = 0
    prior_cells: list[tuple[float, float, float, float, float, float]] | None = \
        Field(None, description=(
            "structural-analogue cells (a, b, c in Å; alpha, beta, gamma in "
            "deg) to try FIRST — each one's crystal system jumps the search "
            "queue, its metric seeds the stochastic engine's starting basin, "
            "and the cell itself is checked against the peak list, entering "
            "the answer as finder 'prior' only if it indexes the search "
            "lines. A prior STEERS, never gates: no system dropped, no range "
            "changed, prior-only candidates appended after the ranked list — "
            "a wrong prior costs time, not truth — and INDEX_PRIOR_USED "
            "records what was supplied and what it changed"))
    prior_spacegroups: list[str] | None = Field(None, description=(
        "space-group symbols from a structural analogue (e.g. 'R -3 c'): "
        "each contributes its crystal system to the queue jump and, beside a "
        "matching prior cell, its centring. What a powder measures is the "
        "extinction symbol, so the symbol steers the search rather than "
        "labelling the answer"))

    @field_validator("prior_cells")
    @classmethod
    def _sane_prior_cells(cls, v):
        for cell in v or ():
            a, b, c, al, be, ga = cell
            if min(a, b, c) <= 0.0:
                raise ValueError(f"prior cell {cell} has a non-positive axis")
            if not all(0.0 < x < 180.0 for x in (al, be, ga)):
                raise ValueError(f"prior cell {cell} has an angle outside "
                                 "(0, 180) degrees")
        return v

    @field_validator("prior_spacegroups")
    @classmethod
    def _known_prior_spacegroups(cls, v):
        for symbol in v or ():
            from ..indexing.priors import spacegroup_prior

            spacegroup_prior(symbol)  # raises naming the symbol
        return v

    @field_validator("systems")
    @classmethod
    def _known_systems(cls, v):
        from ..indexing.engines import check_search_words

        check_search_words(systems=v)
        return v

    @field_validator("centrings")
    @classmethod
    def _known_centrings(cls, v):
        from ..indexing.engines import check_search_words

        check_search_words(centrings=v)
        return v

    @field_validator("budget_seconds", "total_budget_seconds", mode="before")
    @classmethod
    def _a_time_above_zero(cls, v, info):
        from ..indexing.engines import check_time_budget

        if isinstance(v, (int, float)):       # pydantic answers for the rest
            check_time_budget(info.field_name, v)
        return v

    @field_validator("shift_template")
    @classmethod
    def _known_template(cls, v):
        from ..indexing.engines import check_search_words

        check_search_words(shift_template=v)
        return v

    @field_validator("preset")
    @classmethod
    def _known_preset(cls, v):
        from ..indexing.engines import SEARCH_PRESETS

        if v is not None:
            check_choice("preset", v, SEARCH_PRESETS)
        return v

    def to_spec(self):
        from ..indexing.engines import SYSTEM_ORDER, SearchSpec

        return SearchSpec(
            systems=tuple(self.systems) if self.systems else SYSTEM_ORDER,
            centrings=({k: tuple(v) for k, v in self.centrings.items()}
                       if self.centrings else None),
            min_d_axis=self.min_d_axis, max_d_axis=self.max_d_axis,
            min_volume=self.min_volume, max_volume=self.max_volume,
            n_unindexed=self.n_unindexed, n_search_lines=self.n_search_lines,
            k_sigma=self.k_sigma, shift_allowance_deg=self.shift_allowance_deg,
            shift_template=self.shift_template,
            budget_seconds=self.budget_seconds,
            total_budget_seconds=self.total_budget_seconds,
            max_candidates=self.max_candidates, seed=self.seed,
            prior_cells=tuple(tuple(c) for c in self.prior_cells or ()),
            prior_spacegroups=tuple(self.prior_spacegroups or ()))


class IndexingControls(Base):
    """Everything an indexing *run* is asked with that is not the data itself.

    ``SearchSpecSpec`` plus the ``index_pattern`` call options that are not
    ``SearchSpec`` fields.  The project document embeds this (control state is
    a project setting, persisted on the verb), the agent request carries the
    same fields, and ``tests/test_search_controls.py`` holds all three to
    ``index_pattern``'s own signature.  ``two_theta_limits`` is deliberately
    absent: the project document already owns it (one authority per fact).

    ``formula`` and ``temperature`` are the specimen's, stored here because
    they are search settings that sit beside the volume limits (WP-2030, the
    2026-11-02 ruling).  The GUI's indexing form writes them, and its index run
    passes them to ``index_pattern``.  A bad pair is refused in the words
    ``rietx index`` uses (:func:`~rietx.crystallography.atomic_volume.check_formula_input`),
    on load and on assignment alike.

    Attributes
    ----------
    search
        The settings of the search itself, such as the crystal systems, the limits
        on the cell and the time allowed.
    """

    search: SearchSpecSpec = Field(default_factory=SearchSpecSpec)
    engines: list[str] | None = Field(None, description=(
        "indexing engines to run; None = all registered, and keep it — "
        "'high' confidence MEANS every engine that ran found the same "
        "lattice, so naming a subset narrows what the answer can say"))
    validate_candidates: bool = Field(True, description=(
        "run the Pawley validation when a pattern is "
        "available; turning it off caps every candidate at medium, so do it "
        "only to save time on a first look"))
    check_top: int | None = Field(None, ge=1, description=(
        "candidates given the expensive per-candidate checks (geometrical "
        "ambiguity + Pawley validation); None = the package default plus "
        "every candidate the gate could promote, which never removes a "
        "candidate that might grade high"))
    formula: str | None = Field(None, description=(
        "the specimen's chemical formula; each candidate then records the "
        "formula units its volume holds (formula_units). It never narrows "
        "the search; None = no formula"))
    temperature: float | None = Field(None, description=(
        "the pattern's temperature in K, for the formula's volumes; None = "
        "298 K. Needs a formula"))

    @field_validator("engines")
    @classmethod
    def _known_engines(cls, v):
        from ..indexing.engines import engine_names

        for name in v or ():
            check_choice("engines", name, engine_names())
        return v

    @model_validator(mode="after")
    def _readable_formula(self):
        from ..crystallography.atomic_volume import check_formula_input

        check_formula_input(self.formula, self.temperature)
        return self


class CaveatEvidence(Base):
    """One caveat, with the half of it the gate never wrote out: its kind.

    ``confidence_caveats`` is a bare name list, and whether a member *refutes*
    the cell or merely *caps* its grade lives in
    :data:`INDEX_REFUTING_CAVEATS` — a package constant a JSON consumer cannot
    see.  An agent told ``predicted_but_absent`` and ``not_validated`` in the
    same breath needs to know the first argues against the cell and the second
    only says a question was never asked; that distinction is what this model
    puts in the answer (WP-1043).

    Attributes
    ----------
    name
        The caveat, as ``CellCandidate.confidence_caveats`` gives it.
    kind
        ``refuting`` where it counts against the cell and holds the grade at
        ``low``. ``capping`` where it says something was not established and holds
        the grade at ``medium``.
    """

    name: IndexCaveat
    kind: Literal["refuting", "capping"]


class CandidateEvidence(Base):
    """One candidate's evidence, collected for a consumer that can reason.

    **No new physics** — every field is a projection of
    :class:`CellCandidate`, assembled so the inputs to the gate's judgement
    arrive together instead of scattered (WP-1043).  The magnetite pair is the
    argument for the three whole-profile figures sitting side by side: on the
    correct cell ``predicted_but_absent`` read 2 and on its wrong rival **0**
    — the detector was backwards there — while Rwp read 0.2545 against 0.7884
    (before the line screen and #1552; the two fits now read alike).
    A reasoner given both can see the detector has failed; the gate, reading
    one number, cannot.  That is an argument for *surfacing* Rwp, never for
    scoring on it: WP-1020 kept the fit's Rwp off the ranking panel because
    it rewards flexibility, and the retraction recorded in WP-1043 is what
    reading it as evidence cost once already.
    """

    #: position in ``IndexingResult.candidates`` — candidates arrive ranked,
    #: so 0 is the panel's first choice, and this index is what
    #: adopt/extinction calls address
    index: int
    cell: tuple[float, float, float, float, float, float]
    cell_esd: tuple[float, float, float, float, float, float]
    system: str
    centring: str
    volume: float
    confidence: Confidence
    #: every caveat with its refuting/capping kind — the field
    #: ``confidence_caveats`` withholds
    caveats: list[CaveatEvidence] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _split_volume_caveat(cls, data):
        """A record written before thresholds 1.13 still loads (schema 0.63)."""
        return _migrate_volume_caveat(_migrate_pawley_names(
            data, {"lebail_status": "pawley_status", "lebail_rwp": "pawley_rwp"}),
            "caveats")

    found_by: list[str] = Field(default_factory=list)
    n_indexed: int = 0
    n_lines: int = 0
    #: the panel members that ranked this candidate, name → value.  Which
    #: members exist is a property of the peak list, not of the candidate —
    #: ``IndexingEvidence.fom_undefined`` names the absent ones with reasons
    fom: dict[str, float] = Field(default_factory=dict)
    #: ``True`` when a validation fit measured *this* candidate, so a fit that
    #: raised reads ``False`` — distinct from ``IndexingResult.validated`` (the
    #: run's): under a budget the shortlist can be validated only partway down
    validated: bool = False
    #: the validation fit's status and Rwp; ``lebail_status`` and
    #: ``lebail_rwp`` until WP-2062, and a record carrying those keys reads them here
    pawley_status: str | None = None
    pawley_rwp: float | None = None
    predicted_but_absent: int | None = None
    unmatched_observed: int | None = None
    ambiguity_partners: int = 0


def _screen_declined(v: PawleyValidation) -> bool:
    """The line screen was asked and measured nothing: a peak list with no
    usable line (#1612).  The fit ran, so ``rwp`` is a measurement; the
    absence count is ``None``."""
    return v.absent_source == "line_screen" and v.n_lines_screened is None


def candidate_evidence(index: int, c: CellCandidate) -> CandidateEvidence:
    """One candidate's evidence-view row — the **one** projection (WP-1042/43).

    Shared by :meth:`IndexingResult.evidence` and the per-system streaming
    snapshot the scheduler emits, so the shape a candidate takes mid-run can
    never fork from the shape the answer reports — the two WPs deliberately
    share this schema rather than each writing its own dict.
    """
    return CandidateEvidence(
        index=index, cell=c.cell, cell_esd=c.cell_esd,
        system=c.system, centring=c.centring, volume=c.volume,
        confidence=c.confidence,
        caveats=[CaveatEvidence(
            name=v, kind=("refuting" if v in INDEX_REFUTING_CAVEATS
                          else "capping"))
                 for v in c.confidence_caveats],
        found_by=list(c.found_by),
        n_indexed=c.n_indexed, n_lines=c.n_lines,
        fom={f.name: f.value for f in c.fom},
        validated=c.pawley is not None and c.pawley.status != "failed",
        pawley_status=None if c.pawley is None else c.pawley.status,
        pawley_rwp=None if c.pawley is None else c.pawley.rwp,
        predicted_but_absent=(None if c.pawley is None
                              else c.pawley.predicted_but_absent),
        unmatched_observed=(None if c.pawley is None
                            else c.pawley.unmatched_observed),
        ambiguity_partners=len(c.ambiguity))


class IndexingEvidence(Base):
    """The reasoning consumer's view of an :class:`IndexingResult` (WP-1043).

    The gate returns three levels and ``best_or_none()``; a consumer that can
    reason wants the *inputs* to that judgement.  This is those inputs in one
    machine-readable place: per candidate the caveats with kinds, the ranked
    figures beside the names of the ones that could not be computed, and the
    three whole-profile numbers together; result-wide, what the search
    covered and what the list supports.  Everything here is a projection —
    built by :meth:`IndexingResult.evidence` from the fields the result
    already carries, so the two can never disagree.
    """

    candidates: list[CandidateEvidence] = Field(default_factory=list)
    #: what the search covered — tried, and per system whether the domain was
    #: exhausted (the two answer different questions; see ``IndexingResult``)
    systems_searched: list[str] = Field(default_factory=list)
    search_complete: dict[str, bool] = Field(default_factory=dict)
    #: what the peak list supports at all (``MIN_LINES_PER_DOF``)
    systems_supported: list[str] = Field(default_factory=list)
    n_usable_lines: int = 0
    #: panel members that ranked every candidate — uniform by construction
    fom_ranked: list[str] = Field(default_factory=list)
    #: members undefined on this list, name → reason — absent for cause is a
    #: different statement from silently zero (WP-1043)
    fom_undefined: dict[str, str] = Field(default_factory=dict)
    #: :attr:`IndexingResult.validated`
    validated: bool = False


def _floor_note(c: CellCandidate) -> str:
    """What a row says of a cell under the gate's agreement floor, which no
    caveat names: the grade is low for want of a second engine, whatever else
    holds it there (#1059, answer 6).  Nothing where the grade is not ``low``:
    an older record can hold a cell the floor did not grade."""
    from ..indexing.engines import MIN_AGREEMENT, _engines_behind

    n = _engines_behind(c.found_by)
    if c.confidence != "low" or not c.found_by or n >= MIN_AGREEMENT:
        return ""
    return (" (one engine found it, so it grades low)" if n == 1
            else " (no engine found it, so it grades low)")


def _candidate_label(c: CellCandidate) -> str:
    """Which candidate a finding is about, as its ``on:`` line says it."""
    return f"candidate {c.system} {c.centring} V={c.volume:.1f}"


class IndexingResult(Base):
    """What :func:`rietx.index_pattern` returns: a list of candidates, with no ``.cell`` or ``.best``.

    Attributes
    ----------
    candidates
        The cells found, best first, each with its grade and its evidence. Empty
        where none was found, or where the lines were too poor to search.
    engines_run
        The search methods that ran. A cell that several of them found has better
        support.
    systems_searched
        The crystal systems at least one method searched.
    search_complete
        By crystal system, ``True`` where every method finished its search. Under
        ``False``, finding no cell there proves nothing.
    engine_stats
        Counts from each method, named ``method.counter``, such as how many trial
        cells it tested.
    fom_panel_disagrees
        ``True`` where the figures of merit put different cells first. No
        candidate is then graded above ``medium``.
    quality
        What the line list itself allows: how many lines are usable, and how precise
        their positions are.
    validated
        ``True`` where a pattern was given, so the leading cells were also fitted to
        it. ``False`` without one, or where every fit stopped with an error, and no cell
        is then graded above ``medium``.
    wavelength
        The wavelength the lines were read at, in Å.
    n_usable_lines
        The number of lines good enough to search with.
    provenance
        The rietx version, the time and every search setting.
    preset
        The preset that set the time limit, such as ``quick``. ``custom`` means your
        own limit did, and ``None`` is a result from before presets.
    formula
        The chemical formula you gave, which each candidate's formula units per cell
        were worked out from. It does not narrow the search. ``None`` where you gave
        none.
    temperature
        The temperature in K for the atomic volumes used with ``formula``. ``None``
        without a formula.
    background_selection
        The scan that sized the validation fits' background, with every order it tried
        and the scores. ``None`` unless the run was given ``size_background=True``, and
        then also where the scan raised or no fit ran.
    thresholds_version
        The version of the rules behind the grades. Grades compare only between
        results that share it.
    diagnostics
        Findings about the whole run, such as a search that ran out of time.

    Notes
    -----
    **The founding rule is enforced by the type.**  There is no ``.cell``, no
    ``.best`` and no ``.solution`` attribute; :attr:`candidates` is always a list,
    and the only singleton accessor is :meth:`best_or_none`, which returns a cell
    only when the confidence gate is fully satisfied.  That is the same species of
    guard as ``Geometry.mu_r`` being a plain ``float`` so the type forbids
    refining it: the *shape* of the API holds the rule, not a caller's discipline.
    An indexer that hands back one cell confidently is the failure this whole
    milestone exists to prevent, and this repo has already met it on its own data
    (the withdrawn multiphase claim recorded at the tag ``guillemot-study``).

    **A restricted search is not a verdict.**  :attr:`systems_searched` is beside
    :attr:`search_complete` because the two answer different questions: the first
    is what was *tried*, the second whether the domain was *exhausted*.  Failure
    is reported as "no cell found in the systems searched"
    (``INDEX_SYSTEMS_NOT_COVERED``), never as "this pattern is multiphase" —
    measured, a restricted engine's coverage bands overlap between single-phase
    low-symmetry patterns and genuine mixtures, and a claim built on that
    ambiguity was withdrawn.
    """

    candidates: list[CellCandidate] = Field(default_factory=list)
    #: engines that actually ran, from the live registry.  This is the
    #: denominator of the agreement gate, so it must be what ran and not what was
    #: requested.
    engines_run: list[str] = Field(default_factory=list)
    #: systems any engine covered, merged across engines
    systems_searched: list[str] = Field(default_factory=list)
    #: per system: did *every* engine that searched it exhaust its domain?  An
    #: exhaustive engine that finished and found nothing has said "no such cell
    #: within these bounds"; the same engine stopped by its budget has said
    #: nothing, and the two must not be one field.
    search_complete: dict[str, bool] = Field(default_factory=dict)
    #: per-engine counters, prefixed ``<engine>.`` so two engines' numbers never
    #: collide
    engine_stats: dict[str, float] = Field(default_factory=dict)
    #: do the panel's members put different candidates first?  A *result*-level
    #: fact (it is a statement about the comparison, not about one cell) that
    #: caps every candidate through the ``fom_panel_disagrees`` caveat
    fom_panel_disagrees: bool = False
    quality: DataQualityReport | None = None
    #: was a pattern supplied, i.e. did the Pawley validation run at all?  ``False``
    #: too when every fit that ran raised, since nothing was measured.  ``False``
    #: caps every candidate at ``"medium"`` and fires ``INDEX_NOT_VALIDATED`` —
    #: the *result* abstains rather than one field being quietly downgraded
    validated: bool = False
    wavelength: float = 0.0
    n_usable_lines: int = 0
    provenance: Provenance
    #: which search preset governed the run's ceiling (WP-1042):
    #: ``engines.SEARCH_PRESETS`` names, or ``"custom"`` when the caller's own
    #: ``total_budget_seconds`` did, or ``None`` on a result recorded before
    #: presets existed.  The ceiling itself is in ``provenance.notes``.
    preset: str | None = None
    #: the chemical formula each candidate's
    #: :attr:`~CellCandidate.formula_units` was read against (WP-2030), written
    #: verbatim by :func:`rietx.index_pattern` from its ``formula=``.  ``None``
    #: means no formula was given, so no candidate was read against one; a
    #: result recorded before 0.60 also reads ``None``.  It never narrowed the
    #: search.
    formula: str | None = None
    #: the temperature in K Hofmann's (2002) volumes were read at,
    #: written by :func:`rietx.index_pattern` beside :attr:`formula` and
    #: ``None`` whenever :attr:`formula` is, since without a formula no
    #: temperature was read.
    temperature: float | None = None
    #: the order scan ``size_background=True`` ran, once for every validation
    #: fit of the call (WP-2113): each candidate's
    #: :attr:`PawleyValidation.background_terms` is its pick, or the declared
    #: count where that is larger.  ``None`` when nothing was scanned, when the
    #: scan raised, and when no fit used it.
    background_selection: BackgroundSelection | None = None
    thresholds_version: str = INDEXING_THRESHOLDS_VERSION
    diagnostics: list[Diagnostic] = Field(default_factory=list)

    @model_validator(mode="after")
    def _temperature_needs_a_formula(self):
        if self.formula is None and self.temperature is not None:
            raise ValueError("IndexingResult.temperature is the temperature "
                             "the formula's volumes were read at, so it needs a "
                             "formula")
        return self

    def __str__(self) -> str:
        """The candidate table and every diagnostic (WP-1544).

        ``rietx index`` prints exactly this, so the CLI, a script's ``print``
        and a notebook cell are one view. It reads fields only, and it names
        no single cell: :meth:`best_or_none` is asked, never printed (Yue,
        2026-12-22, WP-2007).
        """
        return "\n".join(self._text_lines())

    def _text_lines(self, notebook: bool = False) -> list[str]:
        """The run line, the candidate lines and every diagnostic; ``notebook`` adds each code's explanation
        (:func:`rietx._display.diagnostic_lines`)."""
        from .._display import diagnostic_lines
        result = self
        lines: list[str] = []
        lines.append(f"engines: {', '.join(result.engines_run) or 'none'}   "
                     f"systems: {', '.join(result.systems_searched) or 'none'}   "
                     f"lines: {result.n_usable_lines}   "
                     f"validated: {'yes' if result.validated else 'no'}")
        incomplete = [s for s, done in result.search_complete.items() if not done]
        if incomplete:
            lines.append(f"search INCOMPLETE in: {', '.join(incomplete)} — a negative "
                         "result there is not evidence")
        lines.append("")
        if not result.candidates:
            lines.append("no candidate cell in the systems searched.")
        for i, c in enumerate(result.candidates, start=1):
            a, b, cc, al, be, ga = c.cell
            lines.append(f"{i:2}. [{c.confidence:^6}] {c.system} {c.centring}"
                         f"   {a:.5f} {b:.5f} {cc:.5f} Å  {al:.3f} {be:.3f} {ga:.3f}°"
                         f"   V = {c.volume:.2f} Å³")
            lines.append(f"      found by {', '.join(c.found_by)}"
                         f"{_floor_note(c)};  indexed "
                         f"{c.n_indexed}/{c.n_lines} lines;  chi2_red {c.chi2_red:.2f}"
                         + ("" if c.pawley is None else
                            # a check that did not run measured no Rwp and
                            # no absences, so it says that (WP-2329); a record
                            # written before 0.63 carries 0 there, so the
                            # status is read too
                            f";  {_MODE_NAMES[c.pawley.mode]} check {c.pawley.status}"
                            if (c.pawley.status == "failed"
                                or (c.pawley.predicted_but_absent is None
                                    and not _screen_declined(c.pawley))) else
                            f";  {_MODE_NAMES[c.pawley.mode]} Rwp {c.pawley.rwp:.4f}, "
                            + (f"{c.pawley.predicted_but_absent} of "
                               f"{c.pawley.n_lines_screened} lines absent"
                               if c.pawley.n_lines_screened is not None else
                               # asked and measured nothing (#1612): the fit
                               # ran, and its absence count is None
                               "absences not screened (no usable line)"
                               if _screen_declined(c.pawley) else
                               f"{c.pawley.predicted_but_absent} of "
                               f"{c.pawley.n_reflections} reflections absent")))
            if c.confidence_caveats:
                lines.append(f"      not higher because: {', '.join(c.confidence_caveats)}")
        if result.diagnostics or any(c.diagnostics for c in result.candidates):
            lines.append("")
        # ``where`` is load-bearing for the run-level codes: it names which
        # systems INDEX_BUDGET_EXHAUSTED left truncated or unreached, which no
        # message restates, and ``str(diag)`` prints it as ``at:``
        for diag in result.diagnostics:
            lines += diagnostic_lines(diag, "  ", notebook=notebook)
        for c in result.candidates:
            for diag in c.diagnostics:
                lines += diagnostic_lines(diag, "  ", on=_candidate_label(c), notebook=notebook)
        return lines

    def _repr_html_(self) -> str:
        """The notebook form: the text in one ``<pre>``, each diagnostic's
        explanation under its ``help:`` line (WP-2039)."""
        from .._display import pre_html
        return pre_html("\n".join(self._text_lines(notebook=True)))

    def best_or_none(self) -> CellCandidate | None:
        """The single candidate, or None.

        Returns a cell only when exactly one candidate has
        ``confidence == "high"`` and no ambiguity partners.  Every other
        situation — nothing found, two cells that both explain the pattern, a
        geometrically ambiguous winner, an unvalidated search, an assumed
        tolerance — returns ``None``, and the reason is in
        :attr:`diagnostics` and in each candidate's ``confidence_caveats``.

        The ambiguity re-check is redundant with the gate (which already refuses
        ``"high"`` to a candidate with partners) and is kept anyway: this method
        is the single place the rule is *guaranteed*, so it does not delegate the
        guarantee to whoever filled the field.
        """
        high = [c for c in self.candidates if c.confidence == "high"]
        if len(high) != 1:
            return None
        return None if high[0].ambiguity else high[0]

    def evidence(self) -> IndexingEvidence:
        """The machine-readable evidence view (WP-1043).

        A projection, never a second copy that could disagree: every field is
        computed from this result on each call.  ``fom_ranked`` is read from
        the first candidate carrying a panel — membership is uniform by
        construction (a property of the peak list), and a candidate with an
        *empty* panel hit the reflection ceiling, which its
        ``indexed_fraction_low`` caveat already reports.
        """
        ranked: list[str] = []
        for c in self.candidates:
            if c.fom:
                ranked = [f.name for f in c.fom]
                break
        q = self.quality
        return IndexingEvidence(
            candidates=[candidate_evidence(i, c)
                        for i, c in enumerate(self.candidates)],
            systems_searched=list(self.systems_searched),
            search_complete=dict(self.search_complete),
            systems_supported=([] if q is None
                               else list(q.systems_supported)),
            n_usable_lines=self.n_usable_lines,
            fom_ranked=ranked,
            fom_undefined={} if q is None else dict(q.fom_undefined),
            validated=self.validated)


class ExtinctionPrior(Base):
    """Declared facts about the specimen that remove space groups from a class.

    A powder pattern cannot separate the members of an extinction class — a
    centre of symmetry, an enantiomorph or a mirror leaves no absence — so the
    choice inside a class is chemistry.  This is where the chemistry is
    *declared* rather than applied by hand afterwards: an enantiopure compound
    (``sohncke=True``) cannot occupy a group with an inversion centre, a mirror
    or a glide; a second-harmonic signal says ``centrosymmetric=False``; a
    pyroelectric response says ``polar=True``.  ``None`` declares nothing.

    **The content per cell** (WP-2033): ``z`` formula units of ``formula``, or
    a measured ``density`` that fixes Z through the formula weight and the
    screened cell.  A group whose orbits cannot hold some element's atoms per
    cell is named in ``count_notes`` and kept; only under ``ordered=True`` is
    it removed, the count being the test of an ordered model.  A
    fractional formula count declares a shared site and is not counted,
    unless ``ordered``: then it belongs to the formula unit (a hemihydrate)
    and is counted where count × Z is whole
    (:func:`rietx.indexing.extinction.content_exclusion`).  Where Z is not a
    whole multiple of a member's general multiplicity (Z′ < 1, as for #935's
    P 2₁ salt against P 2₁/m) the member is kept and the special positions a
    formula unit then needs are named, since a molecule's own symmetry is not
    declared (:func:`rietx.indexing.extinction.special_site_note`).

    **A filter, never evidence.**  It decides which members of each class are
    admissible and is reported as ``EXTINCTION_PRIOR_APPLIED`` with every group
    it removed; it never enters a ΔBIC, every class is still fitted, and a class
    it empties stays in the ranking, so a declaration the data contradict is
    visible rather than silently obeyed.  A density that does not give the
    declared ``z`` (or, alone, any whole number) on the screened cell
    filters nothing and makes the screen abstain; one that fits several whole
    numbers (above Z ≈ 33) only filters nothing.

    **A count its orbits cannot hold is a statement, not a removal, unless the
    model is declared ordered.**  A disordered alloy written with whole counts
    (CuAu, Cu₃Au) puts its atoms on a shared site and its true group fails the
    count, which a competent refiner would not remove.  So by default the
    screen keeps the group and names the failure
    (``ExtinctionCandidate.count_notes``); ``ordered=True`` removes it.
    """

    #: only Sohncke groups (proper rotations, screws and translations): an
    #: enantiopure chiral compound.  ``False`` keeps only the others
    sohncke: bool | None = None
    #: only groups with (``True``) or without (``False``) an inversion centre
    centrosymmetric: bool | None = None
    #: only groups whose point group leaves a direction fixed (``True``: the
    #: ten polar classes) or none (``False``)
    polar: bool | None = None
    #: formula units per cell.  With :attr:`formula` and :attr:`ordered` it
    #: removes the groups whose orbits cannot hold that content (without
    #: ``ordered`` it only names the failure); alone it names only what a
    #: Z′ below one needs
    z: int | None = Field(default=None, ge=1)
    #: measured density in g/cm³, which fixes Z through :attr:`formula`'s
    #: weight and the screened cell's volume
    density: float | None = Field(default=None, gt=0.0)
    #: the formula unit as a chemist writes it (``"Cu12Sb4S13"``, brackets and
    #: ``·`` adducts allowed); a fractional count declares a shared site,
    #: unless :attr:`ordered`
    formula: str | None = None
    #: every site is one element at full occupancy (no mixed or partial
    #: sites): only then does a group whose orbits cannot hold the declared
    #: content get **removed**, instead of named in ``count_notes``
    ordered: bool | None = None

    @model_validator(mode="after")
    def _consistent(self) -> "ExtinctionPrior":
        if self.sohncke is True and self.centrosymmetric is True:
            raise ValueError("sohncke=True and centrosymmetric=True cannot both "
                             "hold: a Sohncke group has no inversion centre")
        if self.polar is True and self.centrosymmetric is True:
            raise ValueError("polar=True and centrosymmetric=True cannot both "
                             "hold: an inversion centre reverses every direction")
        if self.density is not None and self.formula is None:
            raise ValueError("a density gives Z only through the formula "
                             "weight: declare the formula with it")
        if self.formula is not None:
            if self.z is None and self.density is None:
                raise ValueError("a formula alone filters nothing: declare "
                                 "it with a z or a density")
            from ..crystallography.atomic_volume import formula_counts

            formula_counts(self.formula)       # a symbol that is no element raises
        if self.ordered and self.formula is None:
            raise ValueError("ordered=True removes groups by the declared "
                             "content: declare the formula with a z or a density")
        return self

    def declared(self) -> dict[str, bool | int | float | str]:
        """The facts actually declared, by name."""
        return {k: v for k, v in (("sohncke", self.sohncke),
                                  ("centrosymmetric", self.centrosymmetric),
                                  ("polar", self.polar), ("z", self.z),
                                  ("density", self.density),
                                  ("formula", self.formula),
                                  ("ordered", self.ordered)) if v is not None}


class ExtinctionCandidate(Base):
    """One **extinction class**: the space groups that share an absence set.

    The observable is the extinction symbol, never the space group.  Groups in
    one class differ only by symmetry elements a powder pattern cannot see —
    centrosymmetric/non-centrosymmetric pairs, enantiomorphs, the mirror that
    turns ``P 63`` into ``P 63/m`` — so they produce **identical** patterns by
    construction, not for want of counting time.  That is why
    :attr:`space_groups` is a list and why
    ``EXTINCTION_GROUPS_NOT_SEPARABLE`` fires whenever it holds more than one:
    the cleanest instance in the package of "never a confident wrong singleton",
    since here the singleton is not merely unsupported but *unmeasurable*.

    Two counts carry the evidence and they answer different questions.
    :attr:`n_absent` is how many lines of the absence-free lattice this class
    forbids; :attr:`n_testable` is how many of those the data could actually
    check — the rest fall outside the fitted range, coincide with a line the
    class still allows, or sit in a window this class's own fit already fills
    with a neighbour's tail, and none of the three is an observation.
    :attr:`n_present` is the refutation: a forbidden position that carries
    intensity.
    """

    #: IT-style extinction symbol, **derived** from the class members rather than
    #: transcribed (see :func:`rietx.indexing.extinction.extinction_symbol`).
    #: A label, not a key: two classes can in principle carry the same string,
    #: and :attr:`representative` is what identifies the class.
    symbol: str
    #: the H-M symbol whose reflections were generated for this class
    representative: str
    #: **every** space group in the class, in IT number order.  A list because
    #: the data cannot choose between them — see the class docstring.  With a
    #: declared :class:`ExtinctionPrior` it holds only the members the
    #: declaration admits, and may be empty
    space_groups: list[str] = Field(default_factory=list)
    #: members the declared :class:`ExtinctionPrior` removed (empty without one)
    excluded_groups: list[str] = Field(default_factory=list)
    #: for each of :attr:`excluded_groups`, the declared facts it fails
    #: (``"sohncke=True"``, ``"z=2: S 26 per cell is no sum of its orbits …"``)
    exclusion_reasons: dict[str, str] = Field(default_factory=dict)
    #: for each admitted member at which the declared Z is not a whole multiple
    #: of its general multiplicity (Z′ not whole): the special positions a
    #: formula unit then sits on.  A statement, never an exclusion — a molecule
    #: there must carry the site's symmetry, which nothing declared says.
    #: Filled for the classes the data leave standing, never for a refuted one
    special_positions: dict[str, str] = Field(default_factory=dict)
    #: for each admitted member whose orbits cannot hold some element's atoms
    #: per cell at the declared Z (``"Cu 2 per cell is no sum of its orbits
    #: …"``): kept, since a disordered model can share a site, and removed only
    #: under ``ExtinctionPrior.ordered`` (then in :attr:`exclusion_reasons`).
    #: Filled for the classes the data leave standing
    count_notes: dict[str, str] = Field(default_factory=dict)
    #: :attr:`space_groups` grouped by Laue class (gemmi's symbol).  More than
    #: one key means the members differ in which reflections are *equivalent*
    #: — the intensity partition inside an overlapped multiplet — and not in any
    #: position or absence, so a structure solution that follows runs once per
    #: Laue class (``LAUE_CLASS_NOT_SEPARABLE``)
    laue_classes: dict[str, list[str]] = Field(default_factory=dict)
    #: derived reflection conditions ("0kl: k = 2n"), for a human to check
    conditions: list[str] = Field(default_factory=list)
    #: False when the derivation left some absences unnamed; the absence set
    #: itself is authoritative either way (measured: 1 of 550 gemmi settings)
    conditions_complete: bool = True
    #: distinct lines (not orbits) this class predicts in the fitted range
    n_lines: int = 0
    #: lattice lines this class forbids
    n_absent: int = 0
    #: of those, the ones the data can test — inside the range, separable from
    #: every line the class still allows, and left **quiet by this class's own
    #: fitted pattern**.  This is ``n_added`` in the nested comparison: a
    #: forbidden line coinciding with an allowed one never was an independently
    #: determined intensity, so removing it costs no parameter.
    #:
    #: ``None`` until this class's own fit has run (and after that fit raised,
    #: which leaves no pattern to ask), and that is not bookkeeping.  A class
    #: whose scoring fit raised keeps its count while :attr:`screened` is False.  The third
    #: clause is a question about the class's *fit* — a window filled by a
    #: neighbour's tail measures the profile model rather than the absence
    #: (WP-1077) — so before the fit the count is unknown rather than zero, and
    #: a geometric count published in the meantime would be an over-estimate
    #: reading as a measurement.
    n_testable: int | None = None
    #: testable forbidden positions carrying net intensity above the fitted
    #: background — each one refutes the class
    n_present: int = 0
    #: the refuting reflections, so the refutation can be checked in the pattern
    forbidden_hkl: list[tuple[int, int, int]] = Field(default_factory=list)
    forbidden_two_theta: list[float] = Field(default_factory=list)
    #: the :attr:`n_testable` forbidden positions themselves, one reflection
    #: each, so a reader can see where two classes the screen could not
    #: separate disagree (``EXTINCTION_SYMBOL_AMBIGUOUS`` names them).  Empty
    #: until :attr:`screened`
    tested_hkl: list[tuple[int, int, int]] = Field(default_factory=list)
    tested_two_theta: list[float] = Field(default_factory=list)
    #: the largest net residual, in σ, over the windows left out of
    #: :attr:`n_testable` because this class's own fit fills them with a
    #: neighbour's tail (#2649).  Signed: observed minus this class's calculated
    #: pattern, summed over the window the absence test reads, over the σ of the
    #: same channels.  It refutes nothing and enters no score.  A forbidden line
    #: under a tail raises it, and so does a neighbour the model misplaces or
    #: misshapes, so it can be large for the true class.  ``None`` before the
    #: class's fit, and where no window is filled
    filled_residual_sigma: float | None = None
    #: whole-pattern Pawley fit of this class (WP-2076; Le Bail before it);
    #: ``inf`` when the class was never fitted (:attr:`screened` False) or its
    #: fit raised
    rwp: float = float("inf")
    gof: float = float("inf")
    #: the absolute χ² the ranking reads: a Pawley fit of the lattice less only
    #: this class's :attr:`n_testable` forbidden lines (WP-2076), so the
    #: comparison with :attr:`ExtinctionScreen.reference_chi2` is nested and
    #: charges the class for exactly the absences it is counted for.  It is this
    #: class's own fit when every forbidden line is testable, and the
    #: reference's when none is.  Stays ``inf`` when that second fit raised,
    #: and the class is then unscored (:attr:`screened` False, not refuted)
    #: with its own fit's :attr:`rwp` and :attr:`n_testable` kept
    chi2: float = float("inf")
    #: BIC(this class) − BIC(the absence-free lattice), from
    #: ``report.layer2.delta_bic``: **negative favours this class**.  Differences
    #: between two classes' values are themselves a ΔBIC, because both are taken
    #: against the same reference.
    delta_bic: float = 0.0
    #: Hamilton's (1965) R-factor ratio test in the same direction: True when
    #: restoring the forbidden reflections is *justified*, i.e. the class's
    #: absences are contradicted by the fit
    absences_rejected: bool = False
    #: was this class scored?  False when ``max_classes`` truncated the screen,
    #: ``cancel`` stopped it first, or one of its two fits raised.  A raised fit
    #: is no evidence about the absences, so the class is left unscored rather
    #: than refuted, and ``EXTINCTION_SYMBOL_AMBIGUOUS`` names the error.  The
    #: absence test reads this class's own fit, so it never runs before one
    screened: bool = False
    #: **One-sided by construction.** A class asserts *absences*, so intensity at
    #: a position it forbids contradicts it — while a class claiming too *few*
    #: absences asserts nothing the data can falsify and is outranked rather than
    #: refuted.  A fit that raised is not a way in: it leaves the class
    #: unscored (:attr:`screened`), and the screen abstains.
    refuted: bool = False
    refuted_reason: str | None = None
    diagnostics: list[Diagnostic] = Field(default_factory=list)


class ExtinctionScreen(Base):
    """What :func:`rietx.determine_extinction_symbol` returns.

    Same shape rule as :class:`IndexingResult` one rank down: no ``.symbol`` and
    no ``.space_group`` on the screen itself, only a ranked :attr:`candidates`
    list and :meth:`best_or_none`.  And even ``best_or_none()`` returns a *class*
    — which lists its space groups — so the API cannot express "the space group
    is P2₁/c" where the powder can only say "the extinction symbol is P 1 21/c 1".

    The ranking is by :attr:`ExtinctionCandidate.delta_bic` with refuted classes
    last, and ties broken toward **fewer** absences: an absence you cannot see is
    not an absence you may claim.
    """

    candidates: list[ExtinctionCandidate] = Field(default_factory=list)
    #: the absence-free lattice group every class is compared against
    lattice_group: str = ""
    cell: tuple[float, float, float, float, float, float] = (0.0,) * 6
    system: str = ""
    centring: str = "P"
    wavelength: float = 0.0
    #: fitted 2θ range the classes were enumerated and judged over.  It is part
    #: of the answer: two classes differing only outside it are one class here.
    two_theta_range: tuple[float, float] = (0.0, 0.0)
    #: classes enumerated / classes whose screen fit was run
    n_classes: int = 0
    n_screened: int = 0
    #: the absence-free class's own screen fit — the reference model
    reference_rwp: float = float("inf")
    reference_chi2: float = float("inf")
    reference_lines: int = 0
    n_points: int = 0
    #: Rwp of the shared profile fit that produced the frozen instrument every
    #: class is then fitted with
    profile_rwp: float = float("inf")
    #: the declared facts the members were filtered by (``restrict=``)
    prior: ExtinctionPrior | None = None
    #: Rwp of the cell-free ``pawley_default`` Pawley fit the screen ran first
    #: (``refine_cell=True``, the default); ``None`` when the cell was held
    prefit_rwp: float | None = None
    #: the reference fit's background-subtracted Rwp (Toby 2006): the weighted
    #: misfit as a fraction of the net signal.  Above
    #: :data:`~rietx.indexing.extinction.REFERENCE_NET_RWP_MAX` the screen is
    #: ``"unreliable"``; ``None`` until the reference fit ran
    reference_rwp_net: float | None = None
    #: what ``reference_rwp_net`` would read for a fit that left only the
    #: counting noise: √(N/(N + S)), N the fitted channels and S the weighted
    #: net Bragg power.  Past the bound too, either the data are too weak for the
    #: gate (S < N) or the picker's envelope sits inside the lines over this range
    #: (the pair cannot tell which); below it, the gap to ``reference_rwp_net`` is
    #: misfit.  ``None``
    #: until the reference fit ran
    perfect_fit_rwp_net: float | None = None
    #: formula units per cell the member filter used: the declared ``z``, or
    #: the one whole number the declared density gives on :attr:`cell`.
    #: ``None`` with no Z declared, and when a declared density does not give
    #: one — then nothing is filtered by Z and :meth:`best_or_none` abstains
    z: int | None = None
    #: Z the declared density and formula give on :attr:`cell`, not rounded;
    #: ``None`` without a declared density
    z_from_density: float | None = None
    #: every whole Z within the density's tolerance of :attr:`z_from_density`,
    #: when no ``z`` is declared; more than one is an ambiguity (a measured
    #: density at Z ≳ 33), none a contradiction
    z_candidates: list[int] = Field(default_factory=list)
    #: ``"converged"``; ``"failed"`` (no reference fit, nothing ranked);
    #: ``"unreliable"`` (ranked, but the reference fit left more of the net
    #: signal unexplained than any absence test can be read against, so
    #: :meth:`best_or_none` abstains); ``"cancelled"``
    status: str = "converged"
    thresholds_version: str = INDEXING_THRESHOLDS_VERSION
    diagnostics: list[Diagnostic] = Field(default_factory=list)

    def density_contradicts_z(self) -> bool:
        """Did a declared density fail to give the Z on the screened cell?

        True when :attr:`prior` declares a density, one was computed
        (:attr:`z_from_density`), and it names no Z: it is outside the
        tolerance of the declared ``z``, or, with none declared, of every
        whole number.  A density that fits *several* whole numbers is an
        ambiguity, not a contradiction, and is False; so is a screen that never
        computed one (cancelled, failed, or no reflections).
        """
        return (self.prior is not None and self.prior.density is not None
                and self.z_from_density is not None and self.z is None
                and (self.prior.z is not None or not self.z_candidates))

    def best_or_none(self) -> ExtinctionCandidate | None:
        """The one extinction class, or None.

        Returns a class only when the reference fit passed its gate (``status``
        is not ``"unreliable"``), the class was fitted, is not refuted, rests on
        at least one absence the data could **test** (or is the absence-free
        class itself, whose claim is that there is nothing to see), leads the
        next surviving class by **more than** max(``DECISIVE_DELTA_BIC``,
        2·ln N + d) in ΔBIC, d the tested positions where the two differ
        (WP-2076, ruled 2026-11-13: a position that shows nothing buys ln N
        alone, so two of them never decide), and **no
        unrefuted class was left unfitted** — a ``max_classes`` cap or a
        cancelled run leaves an unasked question, which must not read as a clean
        answer.  Every other situation returns None with the reason in
        :attr:`diagnostics`.

        With a declared :attr:`prior`, only classes it leaves a member in can be
        returned and the margin is taken to the next such class — that is the
        declaration used — but a class it emptied that the data prefer by the
        decisive margin makes this abstain: the data contradict the declaration.
        So does a declared density that gives another Z than the one declared,
        or no whole Z, on the screened cell (:meth:`density_contradicts_z`); a
        density that fits several whole Z does not.

        A returned class still lists every space group it admits.  There is no
        accessor anywhere in this module that yields one space group from the
        data alone.
        """
        from ..indexing.extinction import DECISIVE_DELTA_BIC, _decisive_margin

        if self.status == "unreliable":
            return None                 # the absence tests read the misfit
        if any(not c.refuted and not c.screened for c in self.candidates):
            return None                 # an unasked question, not a clean answer
        if self.density_contradicts_z():
            return None                 # the declaration disagrees with the cell
        alive = [c for c in self.candidates if not c.refuted]
        admissible = [c for c in alive if c.space_groups]
        if not admissible:
            return None
        top = admissible[0]
        if any(not c.space_groups
               and top.delta_bic - c.delta_bic >= DECISIVE_DELTA_BIC
               for c in alive):
            return None                 # the data contradict the declaration
        if top.n_absent and top.n_testable == 0:
            return None
        if len(admissible) > 1:
            need, _d = _decisive_margin(self.n_points, top, admissible[1])
            if not admissible[1].delta_bic - top.delta_bic > need:
                return None             # not strictly exceeded: undecided
        return top
