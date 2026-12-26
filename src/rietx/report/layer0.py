"""FitReport Layer 0: model-free, agent-native fit diagnostics.

Everything here is computed without linearising the model, so it stays
trustworthy even when the refinement is far from converged — which is exactly
what the gated linear misfit attribution of :mod:`rietx.report.layer1`
cannot claim, and why that layer abstains rather than guessing:

* global agreement indices;
* the cumulative-χ² curve vs 2θ, whose steps localise the regions where the
  model fails (David, 2004, J. Res. NIST 109);
* per-region local Rwp / χ² share over peak-cluster regions segmented from the
  union of calculated tick positions and every residual maximum over 5σ (so an
  unindexed impurity peak still gets a region, on a stronger misfit's shoulder
  too, where the list of residual peaks leaves it out);
* the residual peaks: every peak of the difference curve, above it and below,
  each with the reflection nearest it and where it sits against the peaks the
  model draws.

All quantities are 1/σ²-weighted; both Δ and Δ/σ views are reported.
"""

from __future__ import annotations

import warnings

import numpy as np
from scipy.signal import find_peaks, peak_prominences, peak_widths

from ..model.components import EXTRA_TICK_KEY
from ..schemas.results import RefinementResult, one_pattern, require_two_theta_grid
from ..strategy.staged import Stage
from .background import assess_background
from .satellites import _peak_widths
from .schemas import (
    LEBAIL_GAP_TOL,
    OFF_REGION_CHI2_RED_HIGH,
    OFF_REGION_DW_LOW,
    BackgroundEvidence,
    FitReport,
    FlankEvidence,
    LeBailGap,
    Region,
    ResidualPeak,
    TOFRegion,
    TOFResidualPeak,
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


def _bank_regions(x: np.ndarray, channel: np.ndarray, at: np.ndarray,
                  fwhm: np.ndarray) -> list[tuple[float, float]]:
    """A bank's cluster regions, in µs, around the positions ``at``.

    Each position covers half of :data:`TOF_REGION_GAP_CHANNELS` each side, or
    :data:`TOF_REGION_REACH_FWHM` times its ``fwhm`` (µs) where that reaches
    further, and positions whose covers meet share a region.  Where no width
    reaches past the channels this is :func:`_segment_regions` at that gap.
    """
    if len(at) == 0:
        return []
    half = TOF_REGION_GAP_CHANNELS / 2
    here = np.interp(at, x, channel)
    lo, hi = (reach(here + sign * half, np.interp(
        at + sign * TOF_REGION_REACH_FWHM * fwhm, x, channel))
        for sign, reach in ((-1.0, np.minimum), (1.0, np.maximum)))
    order = np.argsort(lo, kind="stable")
    ends = [[lo[order[0]], hi[order[0]]]]
    for a, b in zip(lo[order[1:]], hi[order[1:]], strict=True):
        if a <= ends[-1][1]:
            ends[-1][1] = max(ends[-1][1], b)
        else:
            ends.append([a, b])
    return [(float(np.interp(a, channel, x)), float(np.interp(b, channel, x)))
            for a, b in ends]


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
                          min_peak_sigma: float,
                          stands_clear: bool = False) -> np.ndarray:
    """Indices of the positive residual peaks, the one definition of a peak.

    :func:`build_layer0` lists them all, and those of the negated residual
    beside them.  The satellite arm (:mod:`rietx.report.satellites`) sorts
    them by its own radius, and the indexing validation counts the ones with
    no tick within ``LAYER0_MATCH_TOL_DEG``.

    ``stands_clear`` asks the peak to rise ``min_peak_sigma`` σ above the
    residual on both its sides too, which Layer 0's list does, on a scan and
    on a bank.  Where a stiff
    background leaves a broad hump over 5σ, height alone makes a peak of every
    noise maximum on it: 146 on one LaB₆ pattern with no foreign line, against
    3 (WP-2004).  On synthetic banks with such a hump it made 220 to 360 a
    pattern, against 4 to 8.  A bank's slow decay does not make the rule wrong:
    in misfitted patterns it leaves out 10 % of the foreign lines over 8σ that
    height alone lists, and 6 % where the lines are as wide and symmetric
    (WP-2004, 2026-12-24).  The satellite arm, the indexing validation and the misfit
    regions read height alone.
    """
    peaks, _ = find_peaks(resid_norm, height=min_peak_sigma, distance=5,
                          prominence=min_peak_sigma if stands_clear else None)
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
    """One :class:`FlankEvidence` per positive residual peak in ``rows``.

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


def background_clause(bg: BackgroundEvidence) -> str | None:
    """A time-of-flight bank's background line, or None for nothing to say.

    A scan's summary has no background line.  Its misfit between the regions
    (WP-2004) and the background's absorption of a structural parameter
    (WP-2005) were verdicts on thresholds set on one LaB6 fixture each, and
    both are numbers on :class:`~rietx.report.schemas.BackgroundEvidence`.

    A bank (#1978) keeps its line for the misfit.  A strong line's exponential
    or Lorentzian tail runs past its region (:data:`TOF_REGION_REACH_FWHM`), so
    the line names the tails beside the background.
    """
    if not too_stiff(bg):
        return None
    return (f"Outside the regions the residual is systematic "
            f"(χ²_red={bg.off_region_chi2_reduced:.1f} over "
            f"{bg.off_region_points} channels, Durbin-Watson "
            f"d={bg.off_region_durbin_watson:.2f} where 2 is uncorrelated).\n"
            f"On a bank a region reaches {TOF_REGION_REACH_FWHM:.0f} line "
            f"widths past a line, or {TOF_REGION_GAP_CHANNELS / 2:.0f} channels "
            f"where that is further, so this can be the tails of strong lines, "
            f"a misfit background, or both.")


#: How near a predicted position an observed peak must be to count as *on* it,
#: in deg 2θ.  Two readers: ``EXTRA_PEAK_ON_REFLECTION`` (WP-1103) asks it of a
#: declared component, and the indexing validation of a residual peak
#: (``PawleyValidation.unmatched_observed``).  The report's own list matches
#: nothing: it says how far each peak lies from its nearest reflection.
LAYER0_MATCH_TOL_DEG = 0.08

#: How far a residual peak must stand, in esds, both above zero and above the
#: residual on each side of it (:func:`residual_peak_indices`), to be listed, on
#: a scan or on a time-of-flight bank.  *(Chosen: WP-2004, 2026-12-24 — both,
#: over the height above zero alone)*
LAYER0_PEAK_SIGMA = 5.0


#: How a time-of-flight bank's misfit regions are cut (#1978): lines and
#: residual peaks at most this many channels apart share a region, and a
#: region reaches at least half of it past its outer ones.  The channel half of
#: the scan's ``max(20 * median_step, 0.15)``, inherited and not chosen for a
#: bank.
TOF_REGION_GAP_CHANNELS = 20.0

#: How far a bank's region reaches each side of a line at least, in the line's
#: drawn FWHM, so that a finely binned line's flanks lie in its region.  A
#: residual peak takes the width of the line nearest it.  Two whose reaches
#: meet share a region.  *(Chosen: WP-2328, 2026-12-23 — ruled by Mike on
#: PR #2253)*
TOF_REGION_REACH_FWHM = 2.0


#: What a bank's report says when it was built from the result alone (#1978).
#:
#: **Layer 0 runs on a time-of-flight bank in the bank's own abscissa**, into
#: :attr:`~rietx.report.schemas.FitReport.tof_regions` and
#: :attr:`~rietx.report.schemas.FitReport.tof_residual_peaks`, because
#: :class:`~rietx.report.schemas.Region` and
#: :class:`~rietx.report.schemas.ResidualPeak` name their positions
#: ``two_theta*`` and a consumer reading a field of that name is entitled to
#: degrees.  ``regions`` and ``residual_peaks`` stay empty on a bank.
#:
#: What it cannot do without the compiled model is place its lines.  The two
#: exponentials put the top of a drawn line late or early of its flight time
#: by up to a good part of its width.  The regions are cut around the tops,
#: so a report built from the result alone has none, and says so with this
#: reason.  It lists the residual peaks all the same, as a scan's does: the
#: difference curve is on the result (#2584).  Each names its reflection by
#: flight time, and ``reflection_tof`` and the offset, which are counted from
#: the top, are ``None``.
TOF_LAYER0_ABSTENTION = (
    "the fitted abscissa is a flight time in microseconds, and a bank's "
    "misfit regions are cut around the lines the fit drew, which a report "
    "built from the result alone does not have; Refinement.report(), or "
    "build_report with model= and values=, fills FitReport.tof_regions and "
    "each residual peak's distance to its reflection. The residual peaks are "
    "in FitReport.tof_residual_peaks, in µs. Each names the reflection nearest "
    "in flight time; where lines crowd or phases overlap, that can be another "
    "one, or another phase, than the full report names. The residual "
    "statistics, the background evidence and the identifiability section did "
    "run")

#: The reason a bank's report gives when its Layer 0 ran (#1978): Layer 1
#: and Layer 2 do not run on a bank (``build_report``'s time-of-flight arm
#: says why), and the reader is told where Layer 0's rows went.
TOF_LAYER1_ABSTENTION = (
    "the fitted abscissa is a flight time in microseconds: Layer 1 attributes "
    "misfit against templates in 2θ, so Layer 1 and Layer 2 did not run. "
    "Layer 0's regions and residual peaks are in FitReport.tof_regions and "
    "FitReport.tof_residual_peaks, in µs")

def _local_rwp(wd2: np.ndarray, w: np.ndarray, y_obs: np.ndarray) -> float | None:
    """Rwp over one region's channels.  ``None`` where every count is zero:
    Σw·y² is then zero and the ratio is not defined, where 0 would read as a
    perfect fit (WP-2334)."""
    denom = float((w * y_obs ** 2).sum())
    return float(np.sqrt(wd2.sum() / denom)) if denom > 0 else None


def _region_line(n_total: int, kept: list, rest: list) -> str:
    """Layer 0's summary line on its regions, one text for a scan and a bank."""
    # One sentence a line (WP-1985): a reader scans the lines, and the
    # statistics this used to open with are the report's own rwp and gof.
    line = (f"{n_total} misfit regions. The top {len(kept)} carry "
            f"{sum(r.chi2_share for r in kept):.0%} of χ²")
    if rest:
        line += (f" and the other {len(rest)} carry "
                 f"{sum(r.chi2_share for r in rest):.0%}")
    return line + ".\n"


def _residual_peak_line(peaks: list, min_peak_sigma: float) -> str:
    """Layer 0's summary line on its residual peaks, one text for both."""
    if not peaks:
        return f"No residual peak is listed at {min_peak_sigma:g}σ."
    top = peaks[0]
    at = (f"{top.tof:.0f} µs" if isinstance(top, TOFResidualPeak)
          else f"{top.two_theta:.2f}°")
    if top.reflection_offset_fwhm is not None:
        # the row's own number, so a peak of no phase here reads as far off
        at += f", {abs(top.reflection_offset_fwhm):.1f} FWHM from the nearest reflection"
    above = sum(p.height_over_sigma > 0 for p in peaks)
    return (f"{len(peaks)} residual peak(s): {above} above the calculated curve and "
            f"{len(peaks) - above} below, the largest {top.height_over_sigma:+.0f}σ "
            f"at {at}.")


def _nearest(sorted_values: np.ndarray, to: np.ndarray) -> np.ndarray:
    """Index into ``sorted_values`` of the entry nearest each of ``to``; the
    first of equal entries."""
    k = np.clip(np.searchsorted(sorted_values, to), 0, len(sorted_values) - 1)
    below = np.maximum(k - 1, 0)
    nearer = np.abs(sorted_values[below] - to) < np.abs(sorted_values[k] - to)
    return np.where(nearer, below, k)


def _nearest_reflection(at: np.ndarray, result: RefinementResult, drawn,
                        where: str) -> list[dict]:
    """For each residual position in ``at``, the fields of a row that name the
    line nearest it, the first where two share a position.

    The lines are ``result.ticks``, so a row and the tick marks cannot
    disagree.  A declared extra peak is one of them, under its reserved key
    with no indices: left out, a residual on it would read as far from every
    line.  Its width is the caller's own parameter, so its offset is ``None``.
    ``drawn`` is ``(tick position, place, FWHM)`` of every line the model
    draws: ``place`` is where a line stands for this purpose, and ``None``
    leaves the ticks where they are and the offset unmeasured.  ``where``
    names the position field.  On a bank that field is the top of the drawn
    line, so without ``drawn`` it is ``None`` too.
    """
    names: list[str] = []
    hkls: list[list[int] | None] = []
    ticks: list[float] = []
    for name, positions in (result.ticks or {}).items():
        rows = result.tick_hkl.get(name) or [None] * len(positions)
        names += [name] * len(positions)
        hkls += rows
        ticks += positions
    if not ticks or not len(at):
        return [{} for _ in at]
    place = np.asarray(ticks, dtype=np.float64)
    phases = np.asarray([name != EXTRA_TICK_KEY for name in names])
    fwhm = None
    if drawn is not None and len(drawn[0]):
        order = np.argsort(drawn[0], kind="stable")
        line = order[_nearest(drawn[0][order], place)]
        place = np.where(phases, drawn[1][line], place)
        fwhm = np.where(phases, drawn[2][line], 0.0)
    order = np.argsort(place, kind="stable")
    untold = result.axis == "tof" and fwhm is None
    out = []
    for x, j in zip(at, order[_nearest(place[order], at)], strict=True):
        wide = fwhm is not None and fwhm[j] > 0
        out.append({
            "phase": names[j], "hkl": hkls[j],
            where: None if untold else float(place[j]),
            "reflection_offset_fwhm": (float((x - place[j]) / fwhm[j])
                                       if wide else None)})
    return out


def _residual_peaks(x: np.ndarray, y_obs: np.ndarray, y_calc: np.ndarray,
                    sigma: np.ndarray, result: RefinementResult, drawn, *,
                    min_peak_sigma: float) -> list:
    """The report's row for every peak of the difference curve that stands
    clear, above it and below, largest first."""
    resid_norm = (y_obs - y_calc) / sigma
    above, below = (residual_peak_indices(z, min_peak_sigma=min_peak_sigma,
                                          stands_clear=True)
                    for z in (resid_norm, -resid_norm))
    tof = result.axis == "tof"
    row = TOFResidualPeak if tof else ResidualPeak
    at, where = (("tof", "reflection_tof") if tof
                 else ("two_theta", "reflection_two_theta"))
    flank = _flank_evidence([int(i) for i in above], x, y_obs, y_calc, sigma,
                            min_sigma=min_peak_sigma, tof=tof)
    idx = np.concatenate([above, below]).astype(np.intp)
    height = resid_norm[idx]
    near = _nearest_reflection(x[idx], result, drawn, where)
    peaks = [row(**{at: float(x[i])}, height_over_sigma=float(h), **n,
                 flank=flank.get(int(i)))
             for i, h, n in zip(idx, height, near, strict=True)]
    peaks.sort(key=lambda p: -abs(p.height_over_sigma))
    return peaks


def build_layer0(result: RefinementResult, *, top_n: int = 15,
                 min_peak_sigma: float = LAYER0_PEAK_SIGMA, model=None,
                 values: dict[str, float] | None = None) -> FitReport:
    """Layer 0 only.  :func:`rietx.build_report` adds Layers 1-2 on top.

    On a scan a residual peak stands ``min_peak_sigma`` σ from zero and from
    the residual on both its sides.  With ``model`` (the compiled model) and
    ``values`` each one's distance from the nearest reflection is counted in
    that reflection's drawn width.  The regions are cut around every residual
    maximum of that height, so one the list leaves out still lies in a region.

    On a time-of-flight bank the residual peaks run in µs into
    ``tof_residual_peaks``.  The regions run into ``tof_regions`` when
    ``model`` and ``values`` are given, and abstain without them; see
    :data:`TOF_LAYER0_ABSTENTION`.
    """
    result = one_pattern(result, "build_layer0()")
    if result.axis == "tof":
        if model is None or values is None:
            return _layer0_abstained(result, min_peak_sigma=min_peak_sigma)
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
    # height alone: a maximum on a stronger misfit's shoulder is not listed,
    # and its χ² still belongs to a region (WP-2004)
    over = residual_peak_indices(resid_norm, min_peak_sigma=min_peak_sigma)
    all_pos = np.concatenate([ticks, tt[over]]) if len(over) else ticks
    median_step = float(np.median(np.diff(tt)))
    regions_bounds = _segment_regions(tt, all_pos, gap_deg=max(20 * median_step, 0.15))

    total_wd2 = float(wd2.sum())
    regions: list[Region] = []
    for lo, hi in regions_bounds:
        m = (tt >= lo) & (tt <= hi)
        if not np.any(m):
            continue
        regions.append(Region(
            two_theta_lo=float(lo), two_theta_hi=float(hi),
            local_rwp=_local_rwp(wd2[m], w[m], y_obs[m]),
            chi2_share=float(wd2[m].sum() / total_wd2) if total_wd2 > 0 else 0.0,
            max_abs_delta_over_sigma=float(np.abs(resid_norm[m]).max()),
            n_reflections=int(np.sum((ticks >= lo) & (ticks <= hi))) if len(ticks) else 0,
        ))
    regions.sort(key=lambda r: -r.chi2_share)

    # --- the residual peaks, every one of them (WP-2004)
    drawn = None
    if model is not None and values is not None:
        pos, fwhm = _peak_widths(model, values)
        drawn = (pos, pos, fwhm)
    peaks = _residual_peaks(
        tt, y_obs, y_calc, sigma, result, drawn, min_peak_sigma=min_peak_sigma)

    stats = result.statistics
    n_total = len(regions)
    kept = regions[:top_n]
    rest = regions[top_n:]
    summary = (_region_line(n_total, kept, rest)
               + _residual_peak_line(peaks, min_peak_sigma))

    # The background section takes the *full* segmentation, not the top-N kept
    # above: a channel outside the fifteen largest regions is in a small one,
    # not off-region, and the off-region share is the whole point.
    background = assess_background(result, regions_bounds)

    return FitReport(
        rwp=stats.rwp, gof=stats.gof,
        cumulative_chi2_breakpoints=breakpoints,
        regions=kept, n_regions_total=n_total,
        residual_peaks=peaks, background=background, summary=summary,
    )


def _drawn_lines(model, values: dict[str, float]
                 ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(flight time, apex, FWHM) of every reflection of a bank model, in µs.

    The bank twin of :func:`rietx.report.satellites._peak_widths`: read from
    :meth:`~rietx.model.forward_tof.CompiledTOFModel.phase_peaks`, so the
    width is the one the fit drew there, the specimen's broadening
    included, and :meth:`~rietx.model.forward_tof.CompiledTOFModel.peak_fwhm`
    of its four shape parameters.  The place is where the drawn profile is
    highest, not the reflection's flight time: the back-to-back exponentials
    put the maximum of the peak late or early, and a residual on top of a
    drawn line would read as lying off it.  A line whose
    position or width is not finite is left out, and one with no calculated
    intensity is kept, as a scan's ticks keep it.
    """
    # the maximum lies within one FWHM of the reflection; steps of 0.01 FWHM
    # place it far closer than any use of it needs.  The profile has one
    # maximum (a symmetric resolution function with one maximum, convolved with
    # log-concave exponentials: Ibragimov 1956, Theory Probab. Appl. 1, 255), so
    # every tenth step brackets it and the steps between find it: 40 points a
    # line for the 201 of the whole grid, and the same point (#2583)
    span = np.linspace(-1.0, 1.0, 201)
    coarse = np.arange(0, len(span), 10)
    between = np.arange(-9, 10)
    pos: list[np.ndarray] = []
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
            shape = [v[good][:, None] for v in shape]
            at = np.broadcast_to(coarse, (len(p), len(coarse)))
            for _ in range(2):
                drawn = np.asarray(model.profile_at(f[:, None] * span[at], *shape),
                                   dtype=np.float64)
                top = at[np.arange(len(p)), np.argmax(drawn, axis=1)]
                at = np.clip(top[:, None] + between, 0, len(span) - 1)
            pos.append(p)
            apex.append(p + f * span[top])
            fwhm.append(f)
    if not apex:
        return np.zeros(0), np.zeros(0), np.zeros(0)
    return np.concatenate(pos), np.concatenate(apex), np.concatenate(fwhm)


def _layer0_tof(result: RefinementResult, model, values: dict[str, float],
                *, top_n: int, min_peak_sigma: float) -> FitReport:
    """Layer 0 on a time-of-flight bank, in µs (#1978, ruled 2026-12-04).

    The arithmetic is the scan's: the same flank walk, the same region
    statistics, the same residual peaks and the same summary.  Two things are
    the bank's own:

    * a residual peak's distance is counted from the top of a reflection's drawn profile
      (:func:`_drawn_lines`);
    * regions are segmented :data:`TOF_REGION_GAP_CHANNELS` apart, the scan
      rule's channel half, counted on the bank's own grid.  In place of its
      0.15° floor a region reaches :data:`TOF_REGION_REACH_FWHM` drawn widths
      past a line.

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

    drawn = _drawn_lines(model, values)
    apex = drawn[1]

    # --- regions: segmented on channel number, so the gap is a channel count
    # wherever the bank's step is, and an excluded range counts its channels
    # height alone, as on a scan: a maximum the list leaves out keeps its region
    over = residual_peak_indices(resid_norm, min_peak_sigma=min_peak_sigma)
    # the drawn apexes, as for the residual peaks, not the flight times: a region
    # built on those could end short of the top of its own line
    all_pos = np.concatenate([apex, x[over]])
    wide = np.zeros(len(all_pos))
    if len(apex):
        order = np.argsort(apex, kind="stable")
        wide = drawn[2][order][_nearest(apex[order], all_pos)]
    inside = (all_pos >= x[0]) & (all_pos <= x[-1])
    all_pos, wide = all_pos[inside], wide[inside]
    # the scan's rule is max(20 * median_step, 0.15°); its channel half is
    # read here on the bank's own grid, whose step grows with the flight time
    # (spaced in Δt/t), so the gap is counted in channels where they are
    channel = _channel_numbers(x)
    # a line inside an excluded range has no channel, and a row of them would
    # chain its two sides into one region
    after = np.clip(np.searchsorted(x, all_pos), 1, max(len(x) - 1, 1))
    if len(x) > 1:
        fitted = np.diff(channel)[after - 1] == 1.0
        kept_pos = fitted | np.isin(all_pos, x)
        all_pos, wide = all_pos[kept_pos], wide[kept_pos]
    regions_bounds = _bank_regions(x, channel, all_pos, wide)
    total_wd2 = float(wd2.sum())
    regions: list[TOFRegion] = []
    for lo, hi in regions_bounds:
        m = (x >= lo) & (x <= hi)
        if not np.any(m):
            continue
        regions.append(TOFRegion(
            tof_lo=lo, tof_hi=hi,
            local_rwp=_local_rwp(wd2[m], w[m], y_obs[m]),
            chi2_share=float(wd2[m].sum() / total_wd2) if total_wd2 > 0 else 0.0,
            max_abs_delta_over_sigma=float(np.abs(resid_norm[m]).max()),
            n_reflections=int(np.sum((apex >= lo) & (apex <= hi))),
        ))
    regions.sort(key=lambda r: -r.chi2_share)

    peaks = _residual_peaks(
        x, y_obs, y_calc, sigma, result, drawn, min_peak_sigma=min_peak_sigma)

    stats = result.statistics
    kept, rest = regions[:top_n], regions[top_n:]
    summary = (_region_line(len(regions), kept, rest)
               + _residual_peak_line(peaks, min_peak_sigma))
    background = assess_background(result, regions_bounds)
    if background is not None:
        clause = background_clause(background)
        if clause is not None:
            summary += "\n" + clause
    return FitReport(
        rwp=stats.rwp, gof=stats.gof,
        tof_regions=kept, n_regions_total=len(regions),
        tof_residual_peaks=peaks, background=background,
        abstained_reason=TOF_LAYER1_ABSTENTION, summary=summary,
    )


def _layer0_abstained(result: RefinementResult, *,
                      min_peak_sigma: float) -> FitReport:
    """What a bank's report holds without the compiled model, and why no more.

    The residual peaks are listed, since the difference curve is on the result
    (#2584).  The regions are not cut.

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
    peaks = _residual_peaks(
        x, np.asarray(result.y_obs, dtype=np.float64),
        np.asarray(result.y_calc, dtype=np.float64), result.sig(), result, None,
        min_peak_sigma=min_peak_sigma) if x.size else []
    return FitReport(
        rwp=stats.rwp, gof=stats.gof,
        background=assess_background(result, bounds),
        tof_residual_peaks=peaks, abstained_reason=TOF_LAYER0_ABSTENTION,
        summary=("The misfit regions need the compiled model: "
                 "Refinement.report() cuts them.\n"
                 + _residual_peak_line(peaks, min_peak_sigma)),
    )
