"""Where a fit's residual is structured: three on-demand readings (WP-2074).

Three functions over a fit's **stored curves** (``y_obs``, ``y_calc``,
``y_background``, σ and the ticks), each a number in data units and none a
verdict:

* :func:`structured_residual` — the moving Σz/√n of the weighted residual
  z = (y_obs − y_calc)/σ at a few window widths, per contiguous fitted run,
  with each scale's white-noise 99 % point beside it; the signed sum over
  each run's first and last degrees; and the whole-pattern Σz/√N with the
  offset a perfect fit carries when σ comes from the observed counts.  It
  also carries the analytic null spreads of χ²_red and Durbin-Watson.
* :func:`background_bulge` — how far the fitted background rises above its
  own lower convex hull, feature by feature, wider than a few line widths.
* :func:`replica_scan` — for each isolated strong line, whether a shifted
  copy of the model's own line explains the residual beyond a per-line
  amplitude, shift and linear baseline, with a Monte Carlo p value.

**On demand, never printed by default** (ruled by the maintainer 2026-11-17,
WP-2074): on every real pattern measured (issues #1215, #1216) the scan is far
above its white-noise null and the replica count is never zero, so a
significance column alone says nothing χ²_red does not.  What each reading
adds is *where* and *how large*, in counts and as a share of the background or
the line.  No ``Diagnostic``, no threshold, nothing in the fit changes.

**What the replica scan cannot tell apart.**  On four single-phase standards
(#1216) most isolated lines carry a shifted copy of themselves at 1-4 % of the
line, mostly on the low-angle side: line-shape tails the model lacks.  A
count from one pattern cannot separate a 5 % second component from the
instrument's own line shape; the same table on a calibrant from the same
instrument can.  Known blind spots (#1216, synthetic): an asymmetry of 0.01
and a relative split of 3e-4 go unseen.

**Why the background bulge is not WP-1130.**  That WP refused a model-free
estimate of the background *level*.  The bulge is a shape fact about the
fitted curve, concave excess over its own hull, and claims nothing about
whether the fit is right.

Statistics cited: the scan, Naus (1982) *J. Am. Stat. Assoc.* 77, 177 and
Dümbgen & Spokoiny (2001) *Ann. Stat.* 29, 124 (multiscale); the replica scan's
nuisance present only under the alternative, Davies (1977) *Biometrika* 64,
247 and Davies (1987) *Biometrika* 74, 33, hence a Monte Carlo null; the
per-line q values, Benjamini & Hochberg (1995) *J. R. Stat. Soc. B* 57, 289;
Durbin-Watson's null spread, Durbin & Watson (1950) *Biometrika* 37, 409, in
Rietveld use Hill & Flack (1987) *J. Appl. Cryst.* 20, 356.
"""

from __future__ import annotations

import math

import numpy as np
from pydantic import Field

from ..schemas.common import Base
from ..schemas.results import one_pattern, require_two_theta_grid
from ..strategy.staged import HUMP_MIN_WIDTH_MULT
from .localisation import _emission_rank, _local_fwhm, _position_groups

#: Window widths of the structured-residual scan, degrees 2θ: about a lab
#: line's width (0.3, many line widths on synchrotron data), a cluster (1), a
#: background wave (3), a hump (10).  Issue #1215's
#: set, measured there on two synthetic families and four public patterns.
#: *(Chosen: WP-2074, 2026-12-09 — degrees rather than multiples of the line
#: width, since a background feature's width does not scale with resolution)*
SCAN_SCALES_DEG = (0.3, 1.0, 3.0, 10.0)

#: A scale is scanned on a run only where its window is at most this share
#: of the run's channels: a window as long as the run is one number, the
#: run's own edge sum, which the edge windows already report.  Issue #1215's
#: rule.
SCAN_MAX_RUN_FRACTION = 0.25

#: Edge windows, degrees: the signed Σz/√n over the first and last this many
#: degrees of each fitted run, where a range end or an excluded region meets
#: the fit.  Issue #1215's widths.
EDGE_WIDTHS_DEG = (1.0, 3.0)

#: A channel is on a peak where the model's net line stands at least this
#: many σ: there a line-shape error of the line's own size can show in the
#: residual.  One σ, the counting noise's own unit.  *(Chosen: WP-2074,
#: 2026-12-09 — Layer 0's tick regions read SRM 660c's on-line window 37 %
#: on peak where #1215 measured 100 %)*
ON_PEAK_NET_SIGMA = 1.0

#: The quantile of the white-noise null printed beside each scale's largest
#: sum.  A reference to read against, never a test the function applies.
NULL_LEVEL = 0.99

#: Monte Carlo draws behind each replica p value: the smallest p it can
#: return is 1/(NULL_DRAWS + 1), five times under ``REPLICA_COUNT_LEVEL``'s
#: hundredth, and the p of a line at the level carries a binomial error of
#: ±0.0022.  ``tests/test_residual_structure.py`` holds the null's rate.
NULL_DRAWS = 2000

#: A step wider than this many times the median 2θ step breaks a fitted run:
#: one excluded channel doubles the step, and a reader's step jitter stays
#: far below half of one.
RUN_GAP_STEPS = 1.5

#: How many steps on each side the local median step is taken over.  Five
#: is enough to outvote one wide step on either side, and short enough to
#: follow a file whose step changes between scan segments.
RUN_GAP_NEIGHBOURS = 5

#: The replica scan's window about a line, in FWHMs of the line, and its
#: isolation rule: no other reflection's tick may lie inside it.  The
#: largest offset in ``REPLICA_DELTA_FWHM`` plus one FWHM, so the furthest
#: copy's core lies inside the window.  Issue #1216 used 2.5 for both; on
#: SRM 660c that put the furthest copy's centre on the window's edge, and
#: the amplitudes read 1.6-35 % (median 10 %) against 1.2-8.4 % (median 3.5 %)
#: at 3.5.  *(Chosen: WP-2074, 2026-12-09 — measured on the compare page's
#: SRM 660c reference fit)*
REPLICA_WINDOW_FWHM = 3.5

#: A line is scanned only where its net calculated peak stands this many σ
#: above the background: a weaker line cannot carry a few-percent copy of
#: itself above the noise.  Issue #1216's floor.
REPLICA_LINE_FLOOR_SIGMA = 20.0

#: The offsets of the shifted copy, in FWHMs of the line, both signs: under
#: 0.3 a copy is a width change, past 2.5 it leaves the window.  Issue #1216's
#: range; its real-data hits at both ends say it is a choice, not a fact.
REPLICA_DELTA_FWHM = (0.3, 2.5)

#: The p level the per-pattern count reports against Binomial(L, level).
REPLICA_COUNT_LEVEL = 0.01


# -- answer types ------------------------------------------------------------

class ScanFeature(Base):
    """One window of a structured-residual reading: where, how large, and in what units."""

    two_theta_min: float
    two_theta_max: float
    n_points: int
    #: Σz/√n over the window: N(0, 1) under a perfect fit, signed
    sum_z: float
    #: mean (y_obs − y_calc) over the window, counts
    mean_residual: float
    #: ``mean_residual`` over the window's mean fitted background, percent;
    #: ``None`` where the result carries no background or it is not positive
    percent_of_background: float | None = None
    #: share of the window's channels where the model's net line (y_calc −
    #: y_background) stands at least ``ON_PEAK_NET_SIGMA`` σ: near 1 the
    #: window is on peaks, and its percent of the background is the wrong unit;
    #: ``None`` where the result carries no background, so no net line exists
    on_peak_share: float | None = None


class ScanScale(Base):
    """The largest moving Σz/√n at one window width, and its white-noise null."""

    width_deg: float
    #: how many runs were long enough to scan at this width
    n_runs_scanned: int
    #: the window with the largest |Σz/√n|; ``None`` where no run was scanned
    largest: ScanFeature | None = None
    #: the ``NULL_LEVEL`` point of the largest |Σz/√n| over the same runs
    #: under i.i.d. N(0, 1) z; ``None`` where no run was scanned
    null_quantile: float | None = None


class StructuredResidual(Base):
    """Where a fit's weighted residual is structured, and how large that is (WP-2074).

    Built by :func:`~rietx.report.residual_structure.structured_residual`.  No
    verdict field: on real patterns every scale sits far above its null, so
    the content is each feature's span, its effect in counts and its share
    on peaks.
    """

    #: the contiguous fitted runs, as (2θ start, 2θ end)
    runs: list[tuple[float, float]]
    scales: list[ScanScale]
    #: each run's first and last ``EDGE_WIDTHS_DEG``, in run order
    edges: list[ScanFeature]
    n_points: int
    #: Σz/√N over every fitted channel
    sum_z: float
    #: what Σz/√N reads on a perfect fit whose σ is √(observed counts),
    #: Σ 1/(2√y)/√N (#1215 measured +0.0160 per channel against +0.0159);
    #: ``None`` where σ is not the counting fallback
    sum_z_counts_offset: float | None = None
    chi2_reduced: float
    #: √(2/(N − P)), the spread of χ²_red under a correct model
    chi2_reduced_null_sd: float | None = None
    durbin_watson: float | None = None
    #: 2/√N, the spread of Durbin-Watson d about 2 under white noise
    durbin_watson_null_sd: float


class BulgeFeature(Base):
    """One stretch where the fitted background rises above its own lower hull."""

    two_theta: float
    #: the excess at its highest point over the hull there, percent
    height_percent: float
    #: full width at half the excess's maximum, degrees
    width_deg: float
    #: Σ excess over Σ background on the fitted channels
    share_of_background: float


class BackgroundBulge(Base):
    """The fitted background's excess over its lower convex hull (WP-2074).

    Built by :func:`~rietx.report.residual_structure.background_bulge`.
    ``features`` holds every stretch at least ``HUMP_MIN_WIDTH_MULT`` line
    widths wide, largest share first; ``narrow`` holds the narrower ones,
    in the same form, which a measured blank's noise spikes are.  The width
    is the fitted line's, instrument and specimen together, so on a broad-
    lined specimen a halo a few line widths wide lands in ``narrow``: it is
    sorted there, never dropped.
    """

    features: list[BulgeFeature] = Field(default_factory=list)
    narrow: list[BulgeFeature] = Field(default_factory=list)


class ReplicaLine(Base):
    """The replica scan's reading on one isolated line."""

    phase: str
    #: the reflections at this position, one hkl each (two where they coincide)
    hkl: list[list[int]]
    two_theta: float
    fwhm_deg: float
    #: net calculated peak over σ there
    peak_sigma: float
    #: the one-sided Δχ² of the best shifted copy
    delta_chi2: float
    #: Monte Carlo p value of ``delta_chi2`` under white noise through the same design
    p_value: float
    #: Benjamini-Hochberg q over the pattern's lines; it cannot fall below
    #: L/(NULL_DRAWS + 1) for L lines, the Monte Carlo's resolution, so a lone
    #: strongest line on a pattern of 21 or more lines never reads q < 0.01
    q_value: float
    #: the copy's offset, degrees 2θ (positive: on the high-angle side)
    delta_deg: float
    delta_fwhm: float
    #: the same offset as a relative d-spacing change, Δd/d
    delta_d_over_d: float
    #: the copy's amplitude as a share of the line, a lower bound on a real
    #: component's ratio since the widths took the rest
    amplitude: float


class ReplicaScan(Base):
    """Which isolated lines carry a shifted copy of their own profile (WP-2074).

    Built by :func:`~rietx.report.residual_structure.replica_scan`.  A count
    on one pattern cannot tell a second component from the instrument's line
    shape; compare the same table on a calibrant from the same instrument.
    """

    lines: list[ReplicaLine] = Field(default_factory=list)
    #: lines at p < ``REPLICA_COUNT_LEVEL``
    n_below_level: int = 0
    #: P(X ≥ n_below_level) for X ~ Binomial(len(lines), REPLICA_COUNT_LEVEL)
    binomial_p: float | None = None
    #: tick groups left out: not isolated, under the floor, no width measured,
    #: or centred in or windowed across an excluded region; a phase without
    #: ``tick_hkl`` cannot be grouped and counts each of its ticks
    n_skipped: int = 0


# -- shared arrays -----------------------------------------------------------

def _arrays(result, where: str):
    result = one_pattern(result, f"{where}()")
    tt = require_two_theta_grid(result, where)
    y_obs = np.asarray(result.y_obs, dtype=np.float64)
    y_calc = np.asarray(result.y_calc, dtype=np.float64)
    if tt.size < 2 or y_obs.size != tt.size or y_calc.size != tt.size:
        raise ValueError(f"{where} needs a fit's stored curves; this result carries none")
    bkg = np.asarray(getattr(result, "y_background", None) or [], dtype=np.float64)
    if bkg.size != tt.size:
        bkg = None
    return tt, y_obs, y_calc, bkg, np.asarray(result.sig(), dtype=np.float64)


def fitted_runs(tt: np.ndarray) -> list[tuple[int, int]]:
    """Index ranges ``[a, b)`` of the contiguous fitted runs of a 2θ grid.

    A run breaks where a step exceeds ``RUN_GAP_STEPS`` times the median of
    the ``2 × RUN_GAP_NEIGHBOURS`` steps around it: the result carries the
    fitted channels only, so an excluded region shows as a wide step, and a
    file that changes its step part-way (NIST's SRM 660c counts its lines at
    0.008° and the stretches between at 0.016°) changes the median with it.
    """
    steps = np.diff(tt)
    if steps.size == 0:
        return [(0, tt.size)]
    k = RUN_GAP_NEIGHBOURS
    padded = np.pad(steps, k, mode="edge")
    win = np.lib.stride_tricks.sliding_window_view(padded, 2 * k + 1)
    local = np.median(np.delete(win, k, axis=1), axis=1)
    breaks = np.nonzero(steps > RUN_GAP_STEPS * local)[0] + 1
    edges = [0, *breaks.tolist(), tt.size]
    return [(a, b) for a, b in zip(edges[:-1], edges[1:]) if b > a]


def _on_peak(y_calc: np.ndarray, bkg: np.ndarray | None,
             sigma: np.ndarray) -> np.ndarray | None:
    if bkg is None:
        return None
    return (y_calc - bkg) >= ON_PEAK_NET_SIGMA * sigma


def _feature(tt, resid, z, bkg, on_peak, a, b) -> ScanFeature:
    n = b - a
    mean = float(resid[a:b].mean())
    pct = None
    if bkg is not None:
        level = float(bkg[a:b].mean())
        if level > 0.0:
            pct = 100.0 * mean / level
    return ScanFeature(two_theta_min=float(tt[a]), two_theta_max=float(tt[b - 1]),
                       n_points=n, sum_z=float(z[a:b].sum() / math.sqrt(n)),
                       mean_residual=mean, percent_of_background=pct,
                       on_peak_share=(float(on_peak[a:b].mean())
                                      if on_peak is not None else None))


def _window_points(tt: np.ndarray, a: int, b: int, width: float) -> int:
    step = float(np.median(np.diff(tt[a:b]))) if b - a > 1 else float(np.median(np.diff(tt)))
    return max(1, int(round(width / step)))


#: −ζ(1/2)/√(2π): the constant of Siegmund's discrete-sampling correction
#: ν(x) ≈ exp(−0.5826·x) (Siegmund 1985, *Sequential Analysis*, Springer,
#: ch. X; Siegmund & Yakir 2007, *The Statistics of Gene Mapping*, §4.4).
_NU_RHO = 1.4603545088095868 / math.sqrt(2.0 * math.pi)


def _scan_exceedance(b: float, lengths: tuple[tuple[int, int], ...]) -> float:
    """P(max |moving Σz/√w| > b) over runs of i.i.d. N(0, 1) z.

    The moving sum is a stationary Gaussian sequence with correlation
    1 − k/w at lag k, so a crossing of ``b`` arrives at rate b·φ(b)/w per
    channel, times Siegmund's correction ν(b·√(2/w)) for sampling it at
    whole channels; the first window of each run adds its own tail, and two
    signs double both (Siegmund & Worsley 1995, *Ann. Stat.* 23, 608;
    Siegmund 1985).  Runs are independent, so their rates add.
    """
    phi = math.exp(-0.5 * b * b) / math.sqrt(2.0 * math.pi)
    tail = 0.5 * math.erfc(b / math.sqrt(2.0))
    rate = 0.0
    for n, w in lengths:
        nu = math.exp(-_NU_RHO * b * math.sqrt(2.0 / w))
        rate += 2.0 * tail + 2.0 * (n - w) / w * b * phi * nu
    return 1.0 - math.exp(-rate)


def _scan_null(lengths: tuple[tuple[int, int], ...], level: float) -> float:
    """The ``level`` point of max |moving Σz/√w| over runs of white noise.

    ``lengths`` holds (run length, window points) per scanned run.  Solved by
    bisection on :func:`_scan_exceedance`; ``tests/test_residual_structure.py``
    holds it against a Monte Carlo of the same scan.
    """
    lo, hi = 0.0, 40.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if _scan_exceedance(mid, lengths) > 1.0 - level:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


# -- the structured-residual scan ----------------------------------------------

def structured_residual(result, *, scales_deg: tuple[float, ...] = SCAN_SCALES_DEG,
                      edge_widths_deg: tuple[float, ...] = EDGE_WIDTHS_DEG
                      ) -> StructuredResidual:
    """Where the weighted residual is structured, at several widths, in data units.

    For each width in ``scales_deg`` the moving Σz/√n is computed within each
    contiguous fitted run (no window spans an excluded region), and the
    largest |Σz/√n| is returned with its span, its mean residual in counts,
    that as a percent of the fitted background, and the share of the window
    on peaks, beside the white-noise ``NULL_LEVEL`` point at the same run
    lengths.  A run shorter than a window divided by
    ``SCAN_MAX_RUN_FRACTION`` is not scanned at that width.

    The edge windows are the signed Σz/√n over each run's first and last
    ``edge_widths_deg``, each N(0, 1) under a perfect fit.

    Read the span and the effect, not the size of Σz/√n: on the four public
    standards #1215 measured, every scale sat 5-25 times above its null.
    A window mostly on peaks is a line-shape misfit, and its percent of the
    background is the wrong unit there.  Constant-wavelength fits only.
    """
    for name, widths in (("scales_deg", scales_deg), ("edge_widths_deg", edge_widths_deg)):
        if any(not (math.isfinite(w) and w > 0.0) for w in widths):
            raise ValueError(f"structured_residual: every {name} width must be a positive "
                             f"number of degrees 2θ; got {tuple(widths)}")
    tt, y_obs, y_calc, bkg, sigma = _arrays(result, "structured_residual")
    resid = y_obs - y_calc
    z = resid / sigma
    on_peak = _on_peak(y_calc, bkg, sigma)
    runs = fitted_runs(tt)

    scales = []
    for width in scales_deg:
        best, lengths = None, []
        for a, b in runs:
            w = _window_points(tt, a, b, width)
            if w > SCAN_MAX_RUN_FRACTION * (b - a):
                continue
            lengths.append((b - a, w))
            c = np.concatenate([[0.0], np.cumsum(z[a:b])])
            s = (c[w:] - c[:-w]) / math.sqrt(w)
            i = int(np.argmax(np.abs(s)))
            if best is None or abs(s[i]) > abs(best[0]):
                best = (float(s[i]), a + i, a + i + w)
        scales.append(ScanScale(
            width_deg=float(width), n_runs_scanned=len(lengths),
            largest=(_feature(tt, resid, z, bkg, on_peak, best[1], best[2])
                     if best is not None else None),
            null_quantile=(_scan_null(tuple(lengths), NULL_LEVEL)
                           if lengths else None)))

    edges = []
    for a, b in runs:
        for width in edge_widths_deg:
            if tt[b - 1] - tt[a] < width:
                continue
            head = int(np.searchsorted(tt[a:b], tt[a] + width, side="right"))
            tail = int(np.searchsorted(tt[a:b], tt[b - 1] - width, side="left"))
            edges.append(_feature(tt, resid, z, bkg, on_peak, a, a + head))
            edges.append(_feature(tt, resid, z, bkg, on_peak, a + tail, b))

    n = tt.size
    counts_sigma = np.sqrt(np.maximum(y_obs, 1.0))
    offset = (float(np.sum(0.5 / counts_sigma) / math.sqrt(n))
              if np.allclose(sigma, counts_sigma, rtol=1e-9, atol=0.0) else None)
    stats = getattr(result, "statistics", None)
    n_free = getattr(stats, "n_free_parameters", None)
    dof = n - n_free if n_free is not None else None
    if dof is not None and dof <= 0:
        dof = None                     # no positive N − P: divide by N, no null spread
    pair = np.ones(n - 1, dtype=bool)
    for a, b in runs[1:]:
        pair[a - 1] = False            # never difference across an excluded gap
    d = np.diff(z)[pair]
    return StructuredResidual(
        runs=[(float(tt[a]), float(tt[b - 1])) for a, b in runs],
        scales=scales, edges=edges, n_points=n,
        sum_z=float(z.sum() / math.sqrt(n)), sum_z_counts_offset=offset,
        chi2_reduced=float(z @ z / dof) if dof else float(z @ z / n),
        chi2_reduced_null_sd=math.sqrt(2.0 / dof) if dof else None,
        durbin_watson=float(d @ d / (z @ z)) if z @ z > 0 else None,
        durbin_watson_null_sd=2.0 / math.sqrt(n))


# -- the background's bulge --------------------------------------------------

def _lower_hull(x: np.ndarray, y: np.ndarray) -> list[int]:
    """Indices of the lower convex hull's vertices, left to right (Andrew 1979)."""
    hull: list[int] = []
    for i in range(x.size):
        while len(hull) >= 2:
            o, a = hull[-2], hull[-1]
            if (x[a] - x[o]) * (y[i] - y[o]) - (y[a] - y[o]) * (x[i] - x[o]) <= 0.0:
                hull.pop()
            else:
                break
        hull.append(i)
    return hull


def _fwhm_near(tt: np.ndarray, net: np.ndarray, ticks: np.ndarray, at: float) -> float | None:
    if ticks.size == 0:
        return None
    order = np.argsort(np.abs(ticks - at))
    for t in ticks[order[:5]]:
        w = _local_fwhm(tt, net, float(t))
        if w is not None:
            return w
    return None


def background_bulge(result) -> BackgroundBulge:
    """How far the fitted background rises above its own lower convex hull.

    Every stretch between two hull vertices where the curve lies above the
    hull is one feature: its highest excess as a percent of the hull there,
    its full width at half that excess, and its counts as a share of the
    background's.  A feature narrower than ``HUMP_MIN_WIDTH_MULT`` times the
    FWHM of the nearest line goes to ``narrow`` instead, so a measured
    blank's counting noise does not read as a bulge.  A result
    with no ticks has no line width to compare, so every feature is kept.

    A shape fact about the fitted curve, with no null: a broad hump the
    background absorbed (an amorphous component, a capillary's scattering)
    shows here though no residual statistic moves.  A declared blank's own
    features are part of that curve and read here too: on 11-BM Si 640c with
    the empty Kapton capillary held, the halo at 5.1° reads 184 % above the
    hull and 0.59° wide, about sixty line widths, while five spikes of the
    blank's noise, 0.001-0.004° wide, go to ``narrow`` (WP-2074).

    Over a held blank with counting noise, or a sharp line on a broad hump, a
    height is not the hump's own.  The hull runs along the lowest channels and
    a stretch is read from its highest: 20 counts added over 6° to that blank's
    24 read 333 %, where the smoothed curve reads 80 %, and a 30-count halo
    under a 100-count line goes to ``narrow``.  Raises
    where the result carries no background curve.
    """
    tt, _, y_calc, bkg, _ = _arrays(result, "background_bulge")
    if bkg is None:
        raise ValueError("background_bulge needs the fit's background curve; "
                         "this result carries none")
    hull_idx = _lower_hull(tt, bkg)
    hull = np.interp(tt, tt[hull_idx], bkg[hull_idx])
    excess = bkg - hull
    net = y_calc - bkg
    ticks = (np.concatenate([np.asarray(v, dtype=np.float64)
                             for v in (getattr(result, "ticks", None) or {}).values()])
             if getattr(result, "ticks", None) else np.array([]))
    total = float(bkg.sum())
    feats, narrow = [], []
    for a, b in zip(hull_idx[:-1], hull_idx[1:]):
        if b - a < 2:
            continue
        seg = excess[a:b + 1]
        k = int(np.argmax(seg))
        top = float(seg[k])
        if top <= 0.0 or hull[a + k] <= 0.0:
            continue
        above = seg >= top / 2.0
        lo = hi = k
        while lo > 0 and above[lo - 1]:
            lo -= 1
        while hi < seg.size - 1 and above[hi + 1]:
            hi += 1
        width = float(tt[a + hi] - tt[a + lo])
        fwhm = _fwhm_near(tt, net, ticks, float(tt[a + k]))
        feature = BulgeFeature(
            two_theta=float(tt[a + k]), height_percent=100.0 * top / float(hull[a + k]),
            width_deg=width,
            share_of_background=float(seg.sum() / total) if total > 0 else 0.0)
        if fwhm is not None and width < HUMP_MIN_WIDTH_MULT * fwhm:
            narrow.append(feature)
        else:
            feats.append(feature)
    feats.sort(key=lambda f: -f.share_of_background)
    narrow.sort(key=lambda f: -f.share_of_background)
    return BackgroundBulge(features=feats, narrow=narrow)


# -- the replica scan --------------------------------------------------------

def _bh(p: np.ndarray) -> np.ndarray:
    """Benjamini-Hochberg q values, in the input's order."""
    m = p.size
    order = np.argsort(p)
    q = p[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    out = np.empty(m)
    out[order] = np.minimum(q, 1.0)
    return out


def _binom_sf(k: int, n: int, p: float) -> float:
    """P(X ≥ k) for X ~ Binomial(n, p); scipy's, since an open-coded sum
    overflows a float at ``math.comb(n, n/2)`` from n ≈ 1030 lines."""
    from scipy.stats import binom

    return float(binom.sf(k - 1, n, p))


def _replica_line(tt, r, sigma, net, centre, fwhm, rng):
    """(Δχ², p, δ, amplitude) of the best one-sided shifted copy, or ``None``."""
    m = (tt >= centre - REPLICA_WINDOW_FWHM * fwhm) & (tt <= centre + REPLICA_WINDOW_FWHM * fwhm)
    idx = np.nonzero(m)[0]
    if idx.size < 8:
        return None
    x, s = tt[idx], sigma[idx]
    p0 = net[idx]
    dp = np.gradient(net, tt)[idx]
    base = np.column_stack([p0, dp, np.ones_like(x), x - centre]) / s[:, None]
    q, _ = np.linalg.qr(base)
    step = float(np.median(np.diff(x)))
    lo, hi = REPLICA_DELTA_FWHM
    mags = np.arange(max(1, int(math.ceil(lo * fwhm / step))),
                     int(math.floor(hi * fwhm / step)) + 1) * step
    if mags.size == 0:
        return None
    deltas = np.concatenate([-mags[::-1], mags])
    cols = np.stack([np.interp(x - dl, tt, net) / s for dl in deltas])
    resid_cols = cols - (cols @ q) @ q.T
    norms = np.linalg.norm(resid_cols, axis=1)
    ok = norms > 1e-12 * np.linalg.norm(cols, axis=1).clip(min=1e-300)
    if not ok.any():
        return None
    u = resid_cols[ok] / norms[ok, None]
    deltas, norms = deltas[ok], norms[ok]
    proj = u @ (r[idx] / s)
    stat = np.maximum(proj, 0.0) ** 2
    j = int(np.argmax(stat))
    null = (np.maximum(u @ rng.standard_normal((idx.size, NULL_DRAWS)), 0.0) ** 2).max(axis=0)
    p = (1.0 + float(np.sum(null >= stat[j]))) / (NULL_DRAWS + 1.0)
    return float(stat[j]), p, float(deltas[j]), float(proj[j] / norms[j])


def replica_scan(result) -> ReplicaScan:
    """Which isolated lines carry a shifted copy of the model's own line.

    A line is scanned when it is the shortest-wavelength image of its
    reflection, no other reflection's tick lies within
    ``REPLICA_WINDOW_FWHM`` of its FWHMs, that window lies inside one fitted
    run (no excluded region in it or under the line), and its net calculated peak
    stands ``REPLICA_LINE_FLOOR_SIGMA`` σ above the background.  Within that
    window the residual is regressed, weighted by 1/σ, on the model's own net
    curve P (its other emission lines included), P′ and a linear baseline,
    and then on c·P(2θ − δ) with c ≥ 0 for every channel offset |δ| in
    ``REPLICA_DELTA_FWHM`` FWHMs.  The largest one-sided Δχ² over δ is the
    statistic; its p value is a Monte Carlo of white noise through the same
    design, since δ exists only under the alternative (Davies 1977, 1987).

    The amplitude is the copy's share of the line, a lower bound on a real
    component's ratio.  On the single-phase standards in the test data more
    than half the lines read a copy, at a median of 1-6 % of the line, so
    the table speaks only beside the same table on a calibrant from the same
    instrument.  Blind spots (#1216, synthetic): an asymmetry of 0.01, a
    relative split of 3e-4.  The nuisance set holds no width or asymmetry
    term, so a width or asymmetry misfit can read as a copy at the smallest
    offset (#1216's SRM 1976a: up to 47 % at 0.3 FWHM).
    """
    tt, y_obs, y_calc, bkg, sigma = _arrays(result, "replica_scan")
    if bkg is None:
        raise ValueError("replica_scan needs the fit's background curve to take a "
                         "line's net profile; this result carries none")
    net = y_calc - bkg
    r = y_obs - y_calc
    ticks = getattr(result, "ticks", None) or {}
    hkls = getattr(result, "tick_hkl", None) or {}
    every = [(ph, i, float(t)) for ph, v in ticks.items() for i, t in enumerate(v)]
    all_pos = np.array([t for _, _, t in every])
    run_of = np.empty(tt.size, dtype=np.intp)
    runs = fitted_runs(tt)
    for j, (a, b) in enumerate(runs):
        run_of[a:b] = j
    rng = np.random.default_rng(2074)
    found, skipped = [], 0
    for ph, pos in ticks.items():
        pos = np.asarray(pos, dtype=np.float64)
        hk = hkls.get(ph)
        if hk is None or len(hk) != pos.size:
            skipped += pos.size
            continue
        rank = _emission_rank(hk)
        for group in _position_groups(pos, rank):
            if rank[group[0]] != 0:
                continue
            centre = float(pos[group[0]])
            if not (tt[0] <= centre <= tt[-1]):
                continue
            k = int(np.argmin(np.abs(tt - centre)))
            a_run, b_run = runs[run_of[k]]
            if not (tt[a_run] <= centre <= tt[b_run - 1]):
                skipped += 1           # the line's centre is in an excluded region
                continue
            fwhm = _local_fwhm(tt, net, centre)
            peak = float(net[k] / sigma[k])
            if fwhm is None or peak < REPLICA_LINE_FLOOR_SIGMA:
                skipped += 1
                continue
            # the line's own ticks: every emission line of every reflection at
            # this position, so its Kα2 is part of P and not a neighbour
            mine = {tuple(hk[i]) for i in group}
            own = {(ph, i) for i in range(pos.size) if tuple(hk[i]) in mine}
            near = np.abs(all_pos - centre) <= REPLICA_WINDOW_FWHM * fwhm
            if any(near[j] and (e[0], e[1]) not in own for j, e in enumerate(every)):
                skipped += 1
                continue
            half = REPLICA_WINDOW_FWHM * fwhm
            lo_i = int(np.searchsorted(tt, centre - half, side="left"))
            hi_i = int(np.searchsorted(tt, centre + half, side="right")) - 1
            if run_of[lo_i] != run_of[hi_i]:
                skipped += 1           # the window spans an excluded region
                continue
            got = _replica_line(tt, r, sigma, net, centre, fwhm, rng)
            if got is None:
                skipped += 1
                continue
            stat, p, dl, amp = got
            theta = math.radians(centre / 2.0)
            found.append(dict(
                phase=ph, hkl=[[int(v) for v in hk[i]] for i in group], two_theta=centre,
                fwhm_deg=fwhm, peak_sigma=peak, delta_chi2=stat, p_value=p, delta_deg=dl,
                delta_fwhm=dl / fwhm,
                delta_d_over_d=-math.radians(dl / 2.0) / math.tan(theta),
                amplitude=amp))
    if not found:
        return ReplicaScan(n_skipped=skipped)
    q = _bh(np.array([f["p_value"] for f in found]))
    lines = [ReplicaLine(q_value=float(qi), **f) for f, qi in zip(found, q)]
    k = sum(ln.p_value < REPLICA_COUNT_LEVEL for ln in lines)
    return ReplicaScan(lines=lines, n_below_level=k,
                       binomial_p=_binom_sf(k, len(lines), REPLICA_COUNT_LEVEL),
                       n_skipped=skipped)
