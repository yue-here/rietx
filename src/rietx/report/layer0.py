"""FitReport Layer 0: model-free, agent-native fit diagnostics.

Everything here is computed without linearising the model, so it stays
trustworthy even when the refinement is far from converged — which is exactly
what the gated linear misfit attribution of :mod:`rietx.report.layer1`
cannot claim, and why that layer abstains rather than guessing:

* global agreement indices;
* the cumulative-χ² curve vs 2θ, whose steps localise the regions where the
  model fails (David, 2004, J. Res. NIST 109);
* per-region local Rwp / χ² share over peak-cluster regions segmented from the
  union of calculated tick positions and observed/residual peaks (so an
  unindexed impurity peak still gets a region);
* unmatched-peak lists: residual peaks with no calculated reflection nearby
  (impurity / missing-phase candidates, each with where it sits against the
  peaks the model draws) and calculated reflections with no observed
  intensity.

All quantities are 1/σ²-weighted; both Δ and Δ/σ views are reported.
"""

from __future__ import annotations

import warnings

import numpy as np
from scipy.signal import find_peaks, peak_prominences, peak_widths

from ..schemas.results import RefinementResult, require_two_theta_grid
from ..strategy.staged import BACKGROUND_ABSORPTION_GUARD, Stage
from .background import assess_background
from .schemas import (
    LEBAIL_GAP_TOL,
    OFF_REGION_CHI2_RED_HIGH,
    OFF_REGION_DW_LOW,
    VALIDITY_RADIUS_FWHM,
    BackgroundEvidence,
    FitReport,
    FlankEvidence,
    LeBailGap,
    Region,
    TOFRegion,
    TOFUnmatchedPeak,
    UnmatchedPeak,
)


def _segment_regions(tt: np.ndarray, positions: np.ndarray, gap_deg: float) -> list[tuple[float, float]]:
    """Merge peak positions closer than ``gap_deg`` into cluster regions."""
    if len(positions) == 0:
        return []
    pos = np.sort(positions)
    regions: list[tuple[float, float]] = []
    lo = hi = pos[0]
    for p in pos[1:]:
        if p - hi <= gap_deg:
            hi = p
        else:
            regions.append((lo - gap_deg / 2, hi + gap_deg / 2))
            lo = hi = p
    regions.append((lo - gap_deg / 2, hi + gap_deg / 2))
    return regions


def _channel_numbers(x: np.ndarray) -> np.ndarray:
    """Channel number of each point of a bank's ``x``, counting the channels
    an excluded range leaves out of it (#1978).

    A fitted grid closes over an excluded range, so its two sides are
    neighbours by index and one region would run across it.  A step is
    counted as the number of its smaller neighbouring steps it holds, from
    three up; below that it is one channel, because flight times written to a
    whole µs make neighbouring steps differ by a factor of two on a grid with
    nothing left out.  A bank's own step changes slowly.
    """
    step = np.diff(x)
    if len(step) == 0:
        return np.zeros(len(x))
    near = np.minimum(np.append(step[1:], step[-1]),
                      np.append(step[0], step[:-1]))
    held = np.floor(np.divide(step, near, out=np.ones_like(step),
                              where=near > 0) + 1e-9)
    return np.append(0.0, np.cumsum(np.where(held >= 3.0, held, 1.0)))


def residual_peak_indices(resid_norm: np.ndarray, *,
                          min_peak_sigma: float) -> np.ndarray:
    """Indices of the positive residual peaks — one definition, two readers.

    :func:`build_layer0` keeps the ones with no calculated tick within
    its radius as ``unmatched_obs`` and drops the rest; the satellite
    arm (:mod:`rietx.report.satellites`) needs the **whole** list, because a
    residual peak sitting on a nuclear line, or on a reciprocal-lattice point
    the nuclear structure factor forbids, is the k = 0 evidence — and it sorts
    them by the nearest line's radius and not the best one's (that module's
    docstring says why).  Factored out rather than repeated so the two cannot
    disagree about what a peak is.
    """
    peaks, _ = find_peaks(resid_norm, height=min_peak_sigma, distance=5)
    return peaks


def _flank_walks(y_obs: np.ndarray, y_calc: np.ndarray, sigma: np.ndarray,
                 i: int, *, min_sigma: float) -> list[tuple[int, float, float]]:
    """The walks :func:`on_drawn_flank` makes from channel ``i``.

    One ``(apex, valley over σ, prominence)`` per uphill direction whose apex
    is a drawn peak the data can see; a walk ending at the pattern edge, or at
    an apex below ``min_sigma`` σ of prominence, is left out.
    """
    n = len(y_calc)
    uphill = [s for s in (-1, 1) if 0 <= i + s < n and y_calc[i + s] > y_calc[i]]
    walks = []
    for step in uphill or [0]:
        # no uphill neighbour: channel i is itself a drawn apex, the case of a
        # line no tick marks (a blank's, a declared extra peak's)
        path = [i]
        j = i + step
        # strictly uphill: a flat run of the curve (a held background, a
        # masked span) would otherwise carry the walk to a peak far away
        while step and 0 <= j < n and y_calc[j] > y_calc[path[-1]]:
            path.append(j)
            j += step
        apex = path[-1]
        if apex in (0, n - 1):
            continue
        with warnings.catch_warnings():
            # a flat channel's prominence is 0, which is the answer here
            warnings.filterwarnings(
                "ignore", message="some peaks have a prominence of 0")
            prominence = float(peak_prominences(y_calc, [apex])[0][0])
        if prominence < min_sigma * sigma[apex]:
            continue
        p = np.asarray(path)
        seen = np.maximum.accumulate(y_obs[p])
        walks.append((apex, float(np.max((seen - y_obs[p]) / sigma[p])),
                      prominence))
    return walks


def on_drawn_flank(y_obs: np.ndarray, y_calc: np.ndarray, sigma: np.ndarray,
                   i: int, *, min_sigma: float) -> bool:
    """Whether the data leave residual peak ``i`` unresolved from a peak the
    model draws (WP-1977).

    A misfit of a peak's shape, width or asymmetry leaves a positive lobe on
    its flank, often 1-3 FWHM from the apex: 0.15-0.19° below strong zincite
    lines on cpd-1c, and 0.1-0.34° below each LaB₆ line on SRM 660c with the
    axial apertures at 0 (#1106).  A fixed matching window cannot tell such a
    lobe from a foreign line.  The difference curve tells part of it, and a
    refiner reads it so (McCusker et al. 1999): a line standing on its own has
    a valley between it and its neighbour.  Where there is none the data do
    not decide.  A shape or asymmetry misfit, an unmodelled Kα2, a split of
    the line by lower symmetry, a class of lines drawn narrower than it is and
    a foreign line all leave an unresolved shoulder.  So the answer is a measurement Layer 0 records on the row
    (:class:`~rietx.report.schemas.FlankEvidence`), and the row stays listed.

    From channel ``i`` it walks uphill along the calculated curve to the apex
    of the drawn peak it sits on.  Uphill can be either way at a valley of the
    curve, so both directions are tried, and a channel at an apex is its own.
    The answer is ``True`` when both hold:

    * the apex is a peak the data can see.  Its prominence in ``y_calc`` is at
      least ``min_sigma`` times σ at the apex.  This excludes a wiggle of a
      smooth background and a reflection the counting noise hides, and the
      pattern edge is never an apex;
    * the observed curve has no resolved valley on the way.  Along the path it
      never falls ``min_sigma`` σ below the highest point it has reached.

    The calculated curve is ``y_calc`` whole, so a line of a fixed background
    component (a measured blank, #1217) or of a declared extra peak counts as
    a drawn peak.  ``min_sigma`` is the level that made the residual a peak.
    How far "unresolved" reaches grows with the neighbour's height: a line
    8-12σ tall beside a Lorentzian of FWHM 0.1° stays unresolved out to 2 FWHM
    at 10³ counts, 3-4 at 10⁴ and 6 at 10⁵.
    """
    return any(valley < min_sigma for _, valley, _ in
               _flank_walks(y_obs, y_calc, sigma, i, min_sigma=min_sigma))


def _flank_evidence(rows: list[int], tt: np.ndarray, y_obs: np.ndarray,
                    y_calc: np.ndarray, sigma: np.ndarray, *,
                    min_sigma: float,
                    tof: bool = False) -> dict[int, FlankEvidence]:
    """One :class:`FlankEvidence` per ``unmatched_obs`` channel in ``rows``.

    Each row takes the walk with the shallowest valley, so a residual at a
    valley of the drawn curve is read against the neighbour it joins.  The
    recurrence counts read every row at once, which is why this builds them
    together.  ``tt`` is the fitted abscissa; with ``tof`` it is a flight time
    in µs, and the drawn peak's position and width go to ``peak_tof`` and
    ``peak_fwhm_us`` (#1978), the arithmetic unchanged.
    """
    names = (("peak_tof", "peak_fwhm_us") if tof
             else ("peak_two_theta", "peak_fwhm_deg"))
    n = len(y_calc)
    with warnings.catch_warnings():
        warnings.filterwarnings(
            "ignore", message="some peaks have a prominence of 0")
        maxima, props = find_peaks(y_calc, prominence=(None, None))
    prominence_of = dict(zip(maxima.tolist(), props["prominences"].tolist()))
    chosen: dict[int, tuple[int, float, float] | None] = {}
    for i in rows:
        walks = _flank_walks(y_obs, y_calc, sigma, i, min_sigma=min_sigma)
        chosen[i] = min(walks, key=lambda w: w[1]) if walks else None
        if chosen[i] is not None:
            prominence_of.setdefault(chosen[i][0], chosen[i][2])
    lobes = {(w[0], int(np.sign(tt[i] - tt[w[0]])))
             for i, w in chosen.items()
             if w is not None and w[1] < min_sigma}

    out: dict[int, FlankEvidence] = {}
    channels = np.arange(n, dtype=float)
    for i, walk in chosen.items():
        if walk is None:
            out[i] = FlankEvidence(
                on_flank=False, peak_two_theta=None,
                peak_prominence_over_sigma=None, peak_fwhm_deg=None,
                offset_fwhm=None, valley_over_sigma=None,
                lines_as_strong=None, lines_with_lobe=None)
            continue
        apex, valley, prominence = walk
        _, _, left, right = peak_widths(y_calc, [apex], rel_height=0.5)
        fwhm = float(np.interp(right[0], channels, tt)
                     - np.interp(left[0], channels, tt))
        on_flank = valley < min_sigma
        as_strong = with_lobe = None
        if on_flank:
            side = int(np.sign(tt[i] - tt[apex]))
            strong = [a for a, p in prominence_of.items() if p >= prominence]
            as_strong = len(strong)
            with_lobe = sum(1 for a in strong if (a, side) in lobes)
        place = {"peak_two_theta": None, "peak_fwhm_deg": None,
                 names[0]: float(tt[apex]), names[1]: fwhm}
        out[i] = FlankEvidence(
            on_flank=on_flank, **place,
            peak_prominence_over_sigma=prominence / float(sigma[apex]),
            offset_fwhm=float((tt[i] - tt[apex]) / fwhm) if fwhm > 0 else None,
            valley_over_sigma=valley,
            lines_as_strong=as_strong, lines_with_lobe=with_lobe)
    return out


def lebail_gap(model, values: dict[str, float], *, rwp_rietveld: float,
               n_cycles: int = Stage.lebail_cycles,
               tol: float = Stage.lebail_tol,
               misfit_tol: float = LEBAIL_GAP_TOL) -> LeBailGap | None:
    """Evaluate-only Le Bail partition at the converged state → the gap.

    The one Layer-0 inventory item that takes the compiled model: like the
    rest of the layer it is a measured whole-profile statistic, never a
    linearisation, so it stays trustworthy on an abstained report.  The
    convention (and how to read the ratio) is the
    :class:`~rietx.report.schemas.LeBailGap` docstring.

    ``n_cycles``, ``tol`` and ``misfit_tol`` are the cap and the two stops of
    :meth:`~rietx.model.forward.CompiledModel.lebail_update`.  The first two
    are a Le Bail stage's own.  ``misfit_tol`` ends the partition once its Rwp
    has settled, which is all the ratio needs and comes well before the
    intensities a stage hands on have: at 2 900 reflections, after 26-39 % of
    the time.  A partition stopped by a small step leaves
    overlapped intensities part-way from the flat start, and the ratio then
    reads low.  With one occupancy 15 % off on a simulated 294-reflection
    pattern (Lorentzian size width 0.1°) it is 1.17 after five cycles and 1.93
    settled (2026-12-23).  A looser ``tol`` is no substitute: at 1e-3 the
    plain cycles stop while still crawling, 39 % low on issue #740's pattern,
    and below that the Newton solve runs to its end anyway.

    ``None`` outside Rietveld mode — a Le Bail/Pawley fit already *is* the
    intensity-free description, so the gap has nothing to triage there
    (absent for cause, not a failure).

    The model's mode, each phase's mode and the per-hkl buffers are flipped
    for the partition and restored before returning (a Pawley phase beside
    Rietveld ones is partitioned with the rest, WP-2321); θ is never touched, no least-squares runs, and
    every frozen structure (windows, reflection lists, FCJ node counts) is
    reused as compiled, so frozen-per-stage discreteness is untouched.
    """
    if model.mode != "rietveld":
        return None
    from ..model.forward import flat_intensity_start

    saved = [(cp.hkl_intensity, cp.mode) for cp in model.phases]
    try:
        model.mode = "lebail"
        seed = flat_intensity_start(model.y_obs)
        for cp in model.phases:
            cp.mode = "lebail"
            cp.hkl_intensity = np.full(len(cp.reflections), seed)
        run, settled = model.lebail_update(values, n_cycles=n_cycles, tol=tol,
                                           misfit_tol=misfit_tol)
        y_calc = model.evaluate(values)
    finally:
        model.mode = "rietveld"
        for cp, (buf, pmode) in zip(model.phases, saved, strict=True):
            cp.hkl_intensity, cp.mode = buf, pmode
    w = 1.0 / model.sigma**2
    delta = model.y_obs - y_calc
    denom = float((w * model.y_obs**2).sum())
    rwp_lb = float(np.sqrt((w * delta * delta).sum() / denom)) if denom > 0 else 0.0
    return LeBailGap(
        rwp_rietveld=rwp_rietveld, rwp_lebail=rwp_lb,
        ratio=float(rwp_rietveld / max(rwp_lb, 1e-12)), n_cycles=run,
        settled=settled)


def too_flexible(bg: BackgroundEvidence) -> bool:
    """The background can imitate a structural parameter (WP-1055).

    One predicate, consulted by the summary clause here and by the Layer-2
    emitter, so the sentence and the action cannot disagree about what the
    evidence says.  An unmeasured screen (``None``, WP-1465) says nothing
    either way, so it cannot fire.
    """
    return (bg.worst_absorption is not None
            and bg.worst_absorption >= BACKGROUND_ABSORPTION_GUARD)


def too_stiff(bg: BackgroundEvidence) -> bool:
    """Systematic misfit between the peak regions — magnitude **and** shape.

    Both halves are required and the schema comment says why: the magnitude is
    σ-scaled and the Durbin-Watson d is not, so a pattern whose esds are
    merely mis-scaled cannot fire this on its own.

    Read by a time-of-flight bank's summary line alone (WP-2004).
    """
    return (bg.off_region_chi2_reduced >= OFF_REGION_CHI2_RED_HIGH
            and bg.off_region_durbin_watson is not None
            and bg.off_region_durbin_watson < OFF_REGION_DW_LOW)


def background_clause(bg: BackgroundEvidence, *,
                      tof: bool = False) -> str | None:
    """The summary's background lines, or None when there is nothing to say.

    A threshold here decides whether the summary *comments*, never whether the
    section publishes: :class:`~rietx.report.schemas.BackgroundEvidence` is
    on the report either way, and the Rwp pair — which no threshold can make
    newsworthy without firing on every lab pattern — is published and never
    quoted here (the schema docstring has the measurement).

    A scan's misfit between its regions has no line (WP-2004): the sentence
    was a verdict on two thresholds set on one LaB6 fixture.  Its four numbers
    are the section's ``off_region_*`` fields.

    ``tof`` is a time-of-flight bank's report (#1978), which keeps its line.
    Its regions are cut by :data:`TOF_REGION_GAP_CHANNELS` with no floor in
    µs, so on a fine grid the flanks of a lone line lie outside its region,
    and the line names them beside the background.
    """
    parts: list[str] = []
    if too_flexible(bg):
        parts.append(
            f"The background can reproduce {bg.worst_absorption:.0%} of "
            f"{bg.worst_absorption_path} (block projection R²).\n"
            f"ADPs, scales and any QPA fractions from this fit are biased, "
            f"and the bias lowers Rwp.")
    if tof and too_stiff(bg):
        parts.append(
            f"Outside the regions the residual is systematic "
            f"(χ²_red={bg.off_region_chi2_reduced:.1f} over "
            f"{bg.off_region_points} channels, Durbin-Watson "
            f"d={bg.off_region_durbin_watson:.2f} where 2 is uncorrelated).\n"
            f"On a bank a region reaches {TOF_REGION_GAP_CHANNELS / 2:.0f} "
            f"channels past a line, so this can be the flanks of wider "
            f"lines, a misfit background, or both.")
    return "\n".join(parts) if parts else None


#: How near a line a residual peak must be to count as *explained* by it, in
#: units of the FWHM the fit drew there: Sparrow's limit for two equal
#: Gaussians, 2σ = 0.849 FWHM (Sparrow 1916, Astrophys. J. 44, 76).  Two lines
#: closer than that show no dip between them.  A Lorentzian pair's limit is
#: shorter, 0.577.  The residual of a Gaussian line drawn slightly out of place
#: has its lobes at ±σ = 0.42 FWHM (a Lorentzian's at 0.29), so the 0.4
#: (:data:`~rietx.report.schemas.VALIDITY_RADIUS_FWHM`) the time-of-flight bank
#: and the satellite arm match within would list both lobes of every such line.
LAYER0_MATCH_FWHM = 0.85
#: The same question where the report has no model to read a width from, in
#: degrees 2theta.  It was the window everywhere until WP-2004, and on an 11-BM
#: pattern, whose lines are 0.006° wide, it hid 40 % of the foreign lines
#: planted at random.  ``EXTRA_PEAK_ON_REFLECTION`` still asks it of a declared
#: peak: moving a warning's threshold is the maintainer's call.
LAYER0_MATCH_TOL_DEG = 0.08


#: How a time-of-flight bank's misfit regions are cut (#1978): lines and
#: residual peaks at most this many channels apart share a region, and a
#: region reaches half of it past its outer ones.  The channel half of the
#: scan's ``max(20 * median_step, 0.15)``, inherited and not chosen for a
#: bank.  No other value has been tried on one.  On a finely binned bank a
#: lone line's region cuts off the line's flanks.
TOF_REGION_GAP_CHANNELS = 20.0


#: What a bank's report says when it was built from the result alone (#1978).
#:
#: **Layer 0 runs on a time-of-flight bank in the bank's own abscissa**, into
#: :attr:`~rietx.report.schemas.FitReport.tof_regions` and
#: :attr:`~rietx.report.schemas.FitReport.tof_unmatched`, because
#: :class:`~rietx.report.schemas.Region` and
#: :class:`~rietx.report.schemas.UnmatchedPeak` name their positions
#: ``two_theta*`` and a consumer reading a field of that name is entitled to
#: degrees.  ``regions`` and ``unmatched`` stay empty on a bank.
#:
#: What it cannot do without the compiled model is match a residual peak to a
#: reflection.  ``match_tol_deg`` (0.08) is three orders too tight in µs, and
#: no fixed window in µs fits a bank, whose widths grow with the flight time.
#: So the radius is :data:`~rietx.report.schemas.VALIDITY_RADIUS_FWHM` times
#: the FWHM the fit drew at the nearest reflection, the radius the satellite
#: arm matches within on a scan, and the widths are the model's.  A report
#: built from the result alone has none, and abstains with this reason rather
#: than calling every peak unmatched.  What still speaks is everything whose
#: fields carry no axis: Rwp, GoF, the background evidence, the
#: identifiability section, the geometry table and the microstructure blocks.
TOF_LAYER0_ABSTENTION = (
    "the fitted abscissa is a flight time in microseconds, and a bank's "
    "unmatched-peak census matches within a radius read off the peak widths "
    "the fit drew, which a report built from the result alone does not have; "
    "Refinement.report(), or build_report with model= and values=, fills "
    "FitReport.tof_regions and FitReport.tof_unmatched. The residual "
    "statistics, the background evidence and the identifiability section "
    "below are axis-free and did run")

#: The reason a bank's report gives when its Layer 0 ran (#1978): Layer 1
#: and Layer 2 do not run on a bank (``build_report``'s time-of-flight arm
#: says why), and the reader is told where Layer 0's rows went.
TOF_LAYER1_ABSTENTION = (
    "the fitted abscissa is a flight time in microseconds: Layer 1 attributes "
    "misfit against templates in 2θ, so Layer 1 and Layer 2 did not run. "
    "Layer 0's regions and unmatched peaks are in FitReport.tof_regions and "
    "FitReport.tof_unmatched, in µs")

def _census_summary(n_total: int, kept: list, rest: list, obs: list, *,
                    flank_field: str = "UnmatchedPeak.flank") -> str:
    """Layer 0's summary lines, one text for a scan and a bank (#1978)."""
    # One sentence a line (WP-1985): a reader scans the lines, and the
    # statistics this used to open with are the report's own rwp and gof.
    summary = (f"{n_total} misfit regions. The top {len(kept)} carry "
               f"{sum(r.chi2_share for r in kept):.0%} of χ²")
    if rest:
        summary += (f" and the other {len(rest)} carry "
                    f"{sum(r.chi2_share for r in rest):.0%}")
    summary += f".\n{len(obs)} observed peak(s) match no reflection"
    # The one line every reader scans points at the evidence when any row
    # sits on a drawn flank (WP-1977, ruled 2026-11-02): the cause is the
    # reader's to weigh, so the count is read off the rows' own records.
    n_flank = sum(1 for u in obs if u.flank is not None and u.flank.on_flank)
    if n_flank:
        summary += f" ({n_flank} on a drawn flank: see {flank_field})"
    return summary + "."


def build_layer0(result: RefinementResult, *, top_n: int = 15,
                 match_tol_deg: float | None = None,
                 min_peak_sigma: float = 5.0, model=None,
                 values: dict[str, float] | None = None) -> FitReport:
    """Layer 0 only.  :func:`rietx.build_report` adds Layers 1-2 on top.

    On a time-of-flight bank the regions and the census run in µs into
    ``tof_regions`` and ``tof_unmatched`` when ``model`` (the compiled bank
    model) and ``values`` are given, and abstain without them; see
    :data:`TOF_LAYER0_ABSTENTION`.  A scan reads the widths of its lines from
    them, and matches within :data:`LAYER0_MATCH_TOL_DEG` without them.
    ``match_tol_deg`` is a fixed window in degrees, in place of either.
    """
    if result.axis == "tof":
        if match_tol_deg is not None:
            raise ValueError(
                f"match_tol_deg={match_tol_deg!r} is in degrees 2θ, and this "
                "result is a time-of-flight bank's: its unmatched peaks are "
                "matched within a radius read off the drawn peak widths, "
                "TOFUnmatchedPeak.match_tol_us. Leave match_tol_deg out")
        if model is None or values is None:
            return _layer0_abstained(result)
        return _layer0_tof(result, model, values, top_n=top_n,
                           min_peak_sigma=min_peak_sigma)
    # empty, never a NaN scalar, for a result with no curve (#1548 item 13)
    tt = require_two_theta_grid(result, "build_layer0()")
    y_obs = np.asarray(result.y_obs)
    y_calc = np.asarray(result.y_calc)
    if len(tt) == 0:
        raise ValueError("result carries no pattern arrays")
    sigma = result.sig()   # esds, or the pre-v0.2 Poisson fallback

    w = 1.0 / sigma**2
    delta = y_obs - y_calc
    wd2 = w * delta * delta

    # --- cumulative χ² breakpoints (David 2004): flag jumps > 5% of total
    cum = np.cumsum(wd2)
    total = float(cum[-1]) if cum[-1] > 0 else 1.0
    step = np.diff(cum) / total
    jump_idx = np.nonzero(step > 0.05)[0]
    breakpoints = [float(tt[i]) for i in jump_idx]

    # --- region segmentation from calc ticks ∪ residual peaks
    ticks = np.concatenate([np.asarray(v) for v in result.ticks.values()]) if result.ticks else np.array([])
    resid_norm = delta / sigma
    peaks_obs = residual_peak_indices(resid_norm, min_peak_sigma=min_peak_sigma)
    all_pos = np.concatenate([ticks, tt[peaks_obs]]) if len(peaks_obs) else ticks
    median_step = float(np.median(np.diff(tt)))
    regions_bounds = _segment_regions(tt, all_pos, gap_deg=max(20 * median_step, 0.15))

    total_wd2 = float(wd2.sum())
    regions: list[Region] = []
    for lo, hi in regions_bounds:
        m = (tt >= lo) & (tt <= hi)
        if not np.any(m):
            continue
        denom = float((w[m] * y_obs[m] ** 2).sum())
        local_rwp = float(np.sqrt(wd2[m].sum() / denom)) if denom > 0 else 0.0
        regions.append(Region(
            two_theta_lo=float(lo), two_theta_hi=float(hi),
            local_rwp=local_rwp,
            chi2_share=float(wd2[m].sum() / total_wd2) if total_wd2 > 0 else 0.0,
            max_abs_delta_over_sigma=float(np.abs(resid_norm[m]).max()),
            n_reflections=int(np.sum((ticks >= lo) & (ticks <= hi))) if len(ticks) else 0,
        ))
    regions.sort(key=lambda r: -r.chi2_share)

    # --- unmatched peaks: no tick within the window.  Each carries where it
    # sits against the peaks the model draws (WP-1977): a measurement, never
    # a filter
    unmatched: list[UnmatchedPeak] = []
    if match_tol_deg is None and model is not None and values is not None:
        lines, widths = scan_lines(model, values)
    else:
        window = LAYER0_MATCH_TOL_DEG if match_tol_deg is None else match_tol_deg
        lines, widths = ticks, None

    def matched(at):
        if widths is not None:
            dist, radius = _match_radius(tt, at, lines, widths,
                                         reach=LAYER0_MATCH_FWHM)
        else:
            dist = np.array([np.min(np.abs(lines - tt[i])) if len(lines) else np.inf
                             for i in at])
            radius = np.full(len(at), window if len(lines) else np.nan)
        return dist <= radius, [None if np.isnan(r) else float(r) for r in radius]

    near, tol = matched(peaks_obs)
    radius_at = {int(i): r for i, r in zip(peaks_obs, tol, strict=True)}
    rows = [int(i) for i in peaks_obs[~near]]
    flank = _flank_evidence(rows, tt, y_obs, y_calc, sigma,
                            min_sigma=min_peak_sigma)
    for i in rows:
        unmatched.append(UnmatchedPeak(
            two_theta=float(tt[i]), height_over_sigma=float(resid_norm[i]),
            kind="unmatched_obs", flank=flank[i], match_tol_deg=radius_at[i]))
    # calc reflections with no observed intensity: strong negative residual peak
    peaks_neg, _ = find_peaks(-resid_norm, height=min_peak_sigma, distance=5)
    near, tol = matched(peaks_neg)
    for i, r in zip(peaks_neg[near], np.array(tol, dtype=object)[near], strict=True):
        unmatched.append(UnmatchedPeak(
            two_theta=float(tt[i]), height_over_sigma=float(-resid_norm[i]),
            kind="unmatched_calc", match_tol_deg=r))

    stats = result.statistics
    n_total = len(regions)
    kept = regions[:top_n]
    rest = regions[top_n:]
    obs = [u for u in unmatched if u.kind == "unmatched_obs"]
    summary = _census_summary(n_total, kept, rest, obs)

    # The background section takes the *full* segmentation, not the top-N kept
    # above: a channel outside the fifteen largest regions is in a small one,
    # not off-region, and the off-region share is the whole point.
    background = assess_background(result, regions_bounds)
    if background is not None:
        clause = background_clause(background)
        if clause is not None:
            summary += "\n" + clause

    return FitReport(
        rwp=stats.rwp, gof=stats.gof,
        cumulative_chi2_breakpoints=breakpoints,
        regions=kept, n_regions_total=n_total,
        unmatched=unmatched, background=background, summary=summary,
    )


def _drawn_lines(model, values: dict[str, float]
                 ) -> tuple[np.ndarray, np.ndarray]:
    """(apex, FWHM) of every reflection of a bank model, in µs.

    The bank twin of :func:`rietx.report.satellites._peak_widths`: read from
    :meth:`~rietx.model.forward_tof.CompiledTOFModel.phase_peaks`, so the
    radius is the width the fit drew there, the specimen's broadening
    included, and :meth:`~rietx.model.forward_tof.CompiledTOFModel.peak_fwhm`
    of its four shape parameters.  The place is where the drawn profile is
    highest, not the reflection's flight time: the back-to-back exponentials
    put the maximum of the peak late or early by up to a radius, and a
    residual on top of a drawn line would read as matching none.  A line whose
    position or width is not finite is left out, and one with no calculated
    intensity is kept, as a scan's ticks keep it.
    """
    # the maximum lies within one FWHM of the reflection; steps of 0.01 FWHM
    # are far inside a radius of VALIDITY_RADIUS_FWHM
    span = np.linspace(-1.0, 1.0, 201)
    apex: list[np.ndarray] = []
    fwhm: list[np.ndarray] = []
    for ip in range(len(model.phases)):
        for p, alpha, beta, sig, gam, _i in model.phase_peaks(ip, values):
            p = np.asarray(p, dtype=np.float64)
            one = np.ones_like(p)
            shape = [np.asarray(v, dtype=np.float64) * one
                     for v in (alpha, beta, sig, gam)]
            f = np.asarray(model.peak_fwhm(*shape), dtype=np.float64)
            good = np.isfinite(p) & np.isfinite(f)
            if not good.any():
                continue
            p, f = p[good], f[good]
            dt = f[:, None] * span[None, :]
            drawn = np.asarray(model.profile_at(
                dt, *(v[good][:, None] for v in shape)), dtype=np.float64)
            apex.append(p + dt[np.arange(len(p)), np.argmax(drawn, axis=1)])
            fwhm.append(f)
    if not apex:
        return np.zeros(0), np.zeros(0)
    return np.concatenate(apex), np.concatenate(fwhm)


def scan_lines(model, values: dict[str, float]) -> tuple[np.ndarray, np.ndarray]:
    """(position, FWHM) of every line a scan's fit draws, in degrees 2θ: each
    phase's reflections on every emission line, and each declared extra peak."""
    from .satellites import _peak_widths

    pos, fwhm = _peak_widths(model, values)
    declared = model.peak_components
    if declared:
        # an image on another emission line is as wide as the peak declared
        images = np.asarray(model.extra_peak_tick_positions(values))
        centre = np.array([values[c.paths["center"]] for c in declared])
        width = np.array([values[c.paths["fwhm"]] for c in declared])
        pos = np.append(pos, images)
        fwhm = np.append(fwhm, width[np.argmin(
            np.abs(images[:, None] - centre[None, :]), axis=1)])
    return pos, fwhm


def _match_radius(x: np.ndarray, rows: np.ndarray, apex: np.ndarray,
                  fwhm: np.ndarray, *, reach: float = VALIDITY_RADIUS_FWHM
                  ) -> tuple[np.ndarray, np.ndarray]:
    """Distance from each channel of ``rows`` to the drawn line that explains
    it best, and the radius it is judged by.

    A line's radius is ``reach`` × its own FWHM, by default the satellite
    arm's ``_radius`` read on a bank, and never under
    half a channel: a residual peak is placed to the channel, so a line
    inside its channel is at it.  The line kept is the one the peak lies the
    fewest radii from, not the fewest µs: beside a broad line of one phase, a
    sharp line of another can be nearer and not reach.
    """
    at = x[rows]
    if not len(apex) or not len(at):
        return np.full(len(at), np.inf), np.full(len(at), np.nan)
    step = np.diff(x)
    half = (0.5 * np.minimum(np.append(step, step[-1]),
                             np.append(step[0], step))[rows]
            if len(step) else np.zeros(len(at)))
    dist = np.abs(at[:, None] - apex[None, :])
    radius = np.maximum(reach * fwhm[None, :], half[:, None])
    row = np.arange(len(at))
    best = np.argmin(dist / np.maximum(radius, 1e-300), axis=1)
    return dist[row, best], radius[row, best]


def _layer0_tof(result: RefinementResult, model, values: dict[str, float],
                *, top_n: int, min_peak_sigma: float) -> FitReport:
    """Layer 0 on a time-of-flight bank, in µs (#1978, ruled 2026-12-04).

    The arithmetic is the scan's: the same residual peaks
    (:func:`residual_peak_indices`), the same flank walk, the same region
    statistics and the same summary.  Two thresholds are in degrees on a
    scan and are read here as the bank's own:

    * a residual peak is matched when it lies within
      :data:`~rietx.report.schemas.VALIDITY_RADIUS_FWHM` of a reflection's
      FWHM from the top of its drawn profile (:func:`_match_radius`), the
      radius the satellite arm already matches within, rather than
      ``match_tol_deg``;
    * regions are segmented :data:`TOF_REGION_GAP_CHANNELS` apart, the scan
      rule's channel half, counted on the bank's own grid; its 0.15° floor has
      no bank reading and is not carried.

    The cumulative-χ² breakpoints stay empty: their field holds degrees.
    """
    x = result.x()
    y_obs = np.asarray(result.y_obs, dtype=np.float64)
    y_calc = np.asarray(result.y_calc, dtype=np.float64)
    if len(x) == 0:
        raise ValueError("result carries no pattern arrays")
    sigma = result.sig()
    w = 1.0 / sigma**2
    delta = y_obs - y_calc
    wd2 = w * delta * delta
    resid_norm = delta / sigma

    apex, fwhm = _drawn_lines(model, values)

    # --- regions: segmented on channel number, so the gap is a channel count
    # wherever the bank's step is, and an excluded range counts its channels
    peaks_obs = residual_peak_indices(resid_norm, min_peak_sigma=min_peak_sigma)
    # the drawn apexes, as in the census, not the flight times: a region
    # built on those could end short of the top of its own line
    all_pos = np.concatenate([apex, x[peaks_obs]])
    all_pos = all_pos[(all_pos >= x[0]) & (all_pos <= x[-1])]
    # the scan's rule is max(20 * median_step, 0.15°); its channel half is
    # read here on the bank's own grid, whose step grows with the flight time
    # (spaced in Δt/t), so the gap is counted in channels where they are
    channel = _channel_numbers(x)
    # a line inside an excluded range has no channel, and a row of them would
    # chain its two sides into one region
    after = np.clip(np.searchsorted(x, all_pos), 1, max(len(x) - 1, 1))
    if len(x) > 1:
        fitted = np.diff(channel)[after - 1] == 1.0
        all_pos = all_pos[fitted | np.isin(all_pos, x)]
    bounds_ch = _segment_regions(channel, np.interp(all_pos, x, channel),
                                 gap_deg=TOF_REGION_GAP_CHANNELS)
    regions_bounds = [(float(np.interp(lo, channel, x)),
                       float(np.interp(hi, channel, x)))
                      for lo, hi in bounds_ch]
    total_wd2 = float(wd2.sum())
    regions: list[TOFRegion] = []
    for lo, hi in regions_bounds:
        m = (x >= lo) & (x <= hi)
        if not np.any(m):
            continue
        denom = float((w[m] * y_obs[m] ** 2).sum())
        regions.append(TOFRegion(
            tof_lo=lo, tof_hi=hi,
            local_rwp=float(np.sqrt(wd2[m].sum() / denom)) if denom > 0 else 0.0,
            chi2_share=float(wd2[m].sum() / total_wd2) if total_wd2 > 0 else 0.0,
            max_abs_delta_over_sigma=float(np.abs(resid_norm[m]).max()),
            n_reflections=int(np.sum((apex >= lo) & (apex <= hi))),
        ))
    regions.sort(key=lambda r: -r.chi2_share)

    # --- the census, each row with the radius it was matched within
    unmatched: list[TOFUnmatchedPeak] = []
    dist, radius = _match_radius(x, peaks_obs, apex, fwhm)
    rows = [int(i) for i, d, r in zip(peaks_obs, dist, radius, strict=True)
            if not d <= r]
    tol = dict(zip(peaks_obs.tolist(), radius.tolist(), strict=True))
    flank = _flank_evidence(rows, x, y_obs, y_calc, sigma,
                            min_sigma=min_peak_sigma, tof=True)
    for i in rows:
        unmatched.append(TOFUnmatchedPeak(
            tof=float(x[i]), height_over_sigma=float(resid_norm[i]),
            kind="unmatched_obs",
            match_tol_us=None if np.isnan(tol[i]) else float(tol[i]),
            flank=flank[i]))
    peaks_neg, _ = find_peaks(-resid_norm, height=min_peak_sigma, distance=5)
    dist, radius = _match_radius(x, peaks_neg, apex, fwhm)
    for i, d, r in zip(peaks_neg, dist, radius, strict=True):
        if d <= r:
            unmatched.append(TOFUnmatchedPeak(
                tof=float(x[i]), height_over_sigma=float(-resid_norm[i]),
                kind="unmatched_calc", match_tol_us=float(r)))

    stats = result.statistics
    kept, rest = regions[:top_n], regions[top_n:]
    obs = [u for u in unmatched if u.kind == "unmatched_obs"]
    summary = _census_summary(len(regions), kept, rest, obs,
                              flank_field="TOFUnmatchedPeak.flank")
    background = assess_background(result, regions_bounds)
    if background is not None:
        clause = background_clause(background, tof=True)
        if clause is not None:
            summary += "\n" + clause
    return FitReport(
        rwp=stats.rwp, gof=stats.gof,
        tof_regions=kept, n_regions_total=len(regions),
        tof_unmatched=unmatched, background=background,
        abstained_reason=TOF_LAYER1_ABSTENTION, summary=summary,
    )


def _layer0_abstained(result: RefinementResult) -> FitReport:
    """The report a flight-time fit gets: the axis-free half, and why.

    ``assess_background`` still runs, over one region covering the whole fitted
    window: with no peak-cluster segmentation to cut regions out, the
    off-region set is empty and the projection half of the section — the R²
    of a structural Jacobian column on the background span, which is the part
    that catches a background able to imitate the peaks — is unaffected,
    because it is read from ``result.identifiability`` rather than from the
    segmentation.  The residual half of the section reports zero off-region
    channels, which is true of a report with no regions.
    """
    stats = result.statistics
    x = result.x()
    bounds = [(float(x[0]), float(x[-1]))] if x.size else []
    return FitReport(
        rwp=stats.rwp, gof=stats.gof,
        background=assess_background(result, bounds),
        abstained_reason=TOF_LAYER0_ABSTENTION,
        summary=(f"Rwp={stats.rwp:.4f} GoF={stats.gof:.2f}; "
                 "region segmentation and the unmatched-peak census need the "
                 "compiled model: Refinement.report() runs them"),
    )
