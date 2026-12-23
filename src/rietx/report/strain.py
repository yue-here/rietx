"""Layer-1 anisotropic-strain (Stephens) width diagnostic.

Per-region shape attribution (:mod:`.layer1`) sees *where* the widths are wrong,
and :func:`.layer1.analyse_trends` sees whether the width error follows 1/cosθ
(size) or tanθ (strain).  Neither can see the case this module is for: a width
error that is not a function of 2θ at all, but of **direction** — (00l) sharp
and (hk0) broad at the same angle.  That is the signature Stephens' model
(:mod:`rietx.crystallography.stephens`) exists to fit, and the question here
is the one that has to be answered *before* someone adds fifteen parameters:

    are this specimen's widths directional, and by how much?

Note the subject: the **specimen**, not the residual.  Refining a microstrain
block does not silence this diagnostic, it makes the two agree — which is the
cross-check that makes either believable, since they arrive at the number by
completely different routes.  Not re-suggesting an action whose parameters are
already free is the Layer-2 strategy veto's job.

Method
------
1. **Extract a per-reflection strain coefficient** (:func:`_strain_errors`) by
   damped Gauss-Newton on the residual, with two unknowns per reflection — an
   amplitude factor and Λ itself.  Solved jointly across reflections (peaks
   overlap), with the amplitude free (a peak that is simply too tall otherwise
   reads as a width error), against Λ rather than the combined width (a
   strained peak is broader *and* more Lorentzian), and iterated (Ω is
   strongly nonlinear in the widths, and the errors this looks for are a factor
   of two, not a few per cent).  Each of those three is load-bearing: measured
   on the injection test, dropping any one of them biases the recovered
   broad/narrow ratio by tens of per cent.  The iteration starts with one
   step shared by the whole phase and keeps every step inside a trust region
   (WP-2348): on a thousand overlapping reflections the bare iteration
   diverged and named the planted direction narrowest.
2. **Fit the Laue-allowed patterns.**  Λ² is *linear* in the S_HKL, so with
   T_kj = (basis row j)·(monomials of reflection k),

       Λ_k² / (C²·d_k⁴)  ≈  Σ_j θ_j T_kj,     C = (180/π)·10⁻⁶

   is an ordinary weighted least-squares problem — no grid search, unlike the
   nonlinear March-Dollase scan in :mod:`.texture`.  Λ_k is the phase's own
   strain width, or the whole tanθ width with the instrument's Y added where
   the phase's own reaches zero (``instrument_y_included``).  Whether that Y
   holds the specimen's strain or the instrument's width alone depends on
   where it was refined, so ``instrument_y_refined`` rides beside it.

Score
-----
``r2`` is measured against the **isotropic-only** fit (the single M² column,
which is exactly what ``lor_strain`` already models), so it reads as "how much
of the width variation is *directional*, over and above anything an isotropic
strain could do".  A specimen whose widths are fine, or wrong but isotropically
wrong, scores ~0.

``separable`` follows the Layer-1 rule that a collinear basis must be reported
non-separable rather than resolved into a confident singleton: the individual
S_HKL patterns are declared unresolved when the scale-normalised Gram of T over
the *sampled* reflections is ill-conditioned.  The headline ``r2`` and
``anisotropy`` survive that — "the widths are directional by 3×" is robust even
when "which patterns" is not.

Like :mod:`.texture`, this runs independently of the maturity gate: strong
uncorrected anisotropic broadening is a common *cause* of an immature fit, so
the diagnostic must still speak when Layer 1 otherwise abstains.  It reports;
acting on it (declaring a ``microstrain`` block) is the strategy engine's call.

Reference: Stephens (1999) J. Appl. Cryst. 32, 281.
"""

from __future__ import annotations

import numpy as np

from ..crystallography.lattice import d_spacings
from ..crystallography.stephens import monomial_matrix, stephens_basis
from ..crystallography.symmetry import resolve_group
from ..model.forward import CompiledModel
from ..optimize import lapack
from ..optimize.banded import banded_lstsq
from ..schemas.pattern import is_tof_model
from .schemas import (
    STRAIN_MAX_GRAM_CONDITION,
    STRAIN_MIN_ANISOTROPY,
    STRAIN_MIN_R2,
    STRAIN_MIN_REFLECTIONS,
    StrainAnalysis,
)

#: (180/π)·10⁻⁶ — the constant of ``stephens.strain_width_deg``, needed here to
#: undo it and get back to σ²(M)
_C = np.degrees(1.0) * 1e-6

#: leverage share below which a reflection informs the fit but is not allowed
#: to *name* the broadest or narrowest direction (see ``analyse_strain``)
_QUOTABLE_WEIGHT_FRAC = 0.01

#: Gauss-Newton steps in the per-reflection strain extraction.  One step is a
#: plain linearisation and demonstrably biased on the width errors this looks
#: for; four converge on the injection test.  See :func:`_strain_errors`.
_GAUSS_NEWTON_ITERATIONS = 4

#: the trust region of one extraction step.  A step broadens a peak by at most
#: this many times its own FWHM (1: it at most doubles) ...
_STEP_BROADEN_FWHM = 1.0
#: ... narrows it by at most this many (0.5: it at most halves) ...
_STEP_NARROW_FWHM = 0.5
#: ... and changes its intensity by at most this fraction, either way.
#: *(Chosen: WP-2348, 2026-12-09 — the three steps' grounds and measurements
#: are their rows in ``rietx._audit``.)*
_STEP_AMPLITUDE = 0.5

#: most steps shared by the whole phase before the per-reflection ones.  They
#: stop at the first whose Λ no group's trust region holds, so this is a
#: runaway guard.  A step whose amplitude alone was held does not repeat.
#: *(Chosen: WP-2348, 2026-12-09 — a cost bound; ``rietx._audit`` has the row.)*
_SHARED_STEPS_MAX = 4


def _bounded(current: np.ndarray, step: np.ndarray | float,
             reach: np.ndarray, floor: np.ndarray) -> np.ndarray:
    """``current + step``, the step held inside the extraction's trust region.

    ``reach`` is the Λ that moves a group's narrowest member's FWHM by that
    FWHM.  A step may raise Λ by ``_STEP_BROADEN_FWHM`` reaches and lower it
    by ``_STEP_NARROW_FWHM``, so it at most doubles or halves the peak's
    width, as ``_STEP_AMPLITUDE`` at most halves its intensity.  It never
    goes below ``floor``, where a member's Lorentzian width reaches zero.
    Without this a near-collinear group took steps of 10⁴ FWHM (WP-2348), and
    the profile, which clamps a negative width to zero, stopped agreeing with
    the Λ the arm reported.
    """
    reach = np.where(np.isfinite(reach), reach, 0.0)
    return np.maximum(current + np.clip(
        step, -_STEP_NARROW_FWHM * reach, _STEP_BROADEN_FWHM * reach), floor)


def _components(model: CompiledModel, values: dict[str, float], ip: int
                ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """(d, Γ_G, Γ_L, tanθ, current total strain coefficient) for phase ``ip``.

    The three width arrays are per **(emission line, reflection)**: the Kα2
    satellite of a reflection sits at its own Bragg angle, so it has its own
    Γ_G, Γ_L and tanθ even though the strain coefficient it carries is the same
    number.  That is exactly why the unknown fitted below is the strain
    coefficient and not a width — one unknown, consistently applied to every
    line.  Recomputed here rather than read off ``phase_peaks``, which returns
    only the *combined* pair.
    """
    from ..model.peak_equations import WIDTH_TARGETS
    from ..model.profiles.caglioti import gaussian_fwhm, lorentzian_fwhm

    cp = model.phases[ip]
    cell = tuple(values[f"phases.{ip}.cell.{k}"]
                 for k in ("a", "b", "c", "alpha", "beta", "gamma"))
    # the position a row's peak sits at — H + m·k on a satellite (WP-1326),
    # never the parent, whose (0, 0, 0) would be d = ∞
    d = np.asarray(d_spacings(cp.reflections.index, *cell), dtype=np.float64)
    aniso = np.asarray(model.strain_width(ip, values, d)) \
        if cp.strain_monomials is not None else np.zeros(len(d))
    # the whole tanθ coefficient, isotropic part included: a Stephens block
    # *replaces* lor_strain (its isotropic direction is the same column, which
    # is why declaring one locks it, and the width law then reads 0 for it —
    # CompiledModel.lor_strain_term, WP-1467), so the quantity to fit and to
    # report the anisotropy of is the total the model draws.
    iso = model.lor_strain_term(ip, values)
    strain_total = aniso + iso
    gam_g, gam_l, tan_theta = [], [], []
    for lam in model.line_wavelengths:
        with np.errstate(invalid="ignore"):
            theta = np.degrees(np.arcsin(np.clip(lam / (2.0 * d), -1.0, 1.0)))
        # a phase's width equations add where the forward adds them (WP-2107)
        extra_g2 = extra_l = None
        if cp.peq is not None and cp.peq.has(*WIDTH_TARGETS):
            extra_g2, extra_l = model._width_terms(ip, values, 2.0 * theta, d)
        gam_g.append(np.asarray(gaussian_fwhm(
            theta, values["instrument.profile.u"], values["instrument.profile.v"],
            values["instrument.profile.w"], values[f"phases.{ip}.gauss_size"],
            values[f"phases.{ip}.gauss_strain"], extra_squared=extra_g2)))
        lor = np.asarray(lorentzian_fwhm(
            theta, values["instrument.profile.x"] + values[f"phases.{ip}.lor_size"],
            values["instrument.profile.y"] + iso, aniso))
        gam_l.append(lor if extra_l is None else lor + np.asarray(extra_l))
        tan_theta.append(np.tan(np.radians(theta)))
    return d, np.array(gam_g), np.array(gam_l), np.array(tan_theta), strain_total


def _degenerate_groups(d: np.ndarray, rtol: float = 1e-9) -> np.ndarray:
    """Group index per reflection: reflections sharing a d-spacing are one.

    In a trigonal Laue class (h,k,l) and (h,k,-l) can be inequivalent yet
    coincide exactly, which makes their profile columns literally identical.
    Their widths are one unknown, not two — solving them separately leaves the
    system singular in a direction the Gauss-Newton iteration then walks along
    (measured: a reflection oscillating between 0.004 and 0.117° per step).
    """
    order = np.argsort(-d)
    group = np.empty(len(d), dtype=np.int64)
    n_group = 0
    last = None
    for i in order:
        if last is not None and abs(d[i] - d[last]) <= rtol * d[last]:
            group[i] = n_group - 1
        else:
            group[i] = n_group
            n_group += 1
            last = i
    return group


def _magnetic_curve(model: CompiledModel, values: dict[str, float], ip: int,
                    sl: float, hl: float) -> np.ndarray:
    """Phase ip's magnetic component alone, on its own frozen windows.

    WP-1343.  Only called for a phase whose magnetic component is drawn
    separately (:meth:`~rietx.model.forward.CompiledModel.mag_split`); the
    per-reflection loop is the one ``_phase_component_scalar`` runs, so the
    two cannot disagree about the curve.
    """
    cp = model.phases[ip]
    y = np.zeros(len(model.tt), dtype=np.float64)
    peaks = model.phase_peaks(ip, values, component=1)
    boxes = model.box_widths(values, peaks)
    tails = model.tail_extents(values, peaks)
    for il, (pos, gamma, eta, intensity) in enumerate(peaks):
        for k in range(len(pos)):
            prof = model._reflection_profile(
                cp, il, k, pos[k], gamma[k], eta[k], sl, hl, component=1,
                box=None if boxes is None else boxes[il][k],
                tail=None if tails is None else tails[il][k])
            if prof is None:
                continue
            i0, i1 = int(cp.win_mag[il, k, 0]), int(cp.win_mag[il, k, 1])
            y[i0:i1] += np.asarray(intensity[k] * prof, dtype=np.float64)
    return y


def _strain_errors(model: CompiledModel, values: dict[str, float], ip: int,
                   n_iter: int = _GAUSS_NEWTON_ITERATIONS, *,
                   min_reflections: int = 0
                   ) -> tuple[np.ndarray, np.ndarray]:
    """(ΔΛ, weight) per reflection of phase ``ip``, by damped Gauss-Newton.

    Each iteration rebuilds the pattern at the current per-group (strain,
    amplitude) corrections and solves the residual jointly against every
    group's own pair of columns — I_k·Ω_k and I_k·∂Ω_k/∂Λ.  Jointly, because
    overlapped peaks share points and a per-reflection dot product would hand
    each of them the other's misfit; and *with* the amplitude columns, because
    a peak that is simply too tall reads as a width error to any basis that
    lacks them (the non-orthogonality argument Layer 1 makes for its five
    regional columns, one level down).

    Two details do the real work:

    * The unknown is **Λ, not Γ.**  Perturbing the combined width alone holds
      the mixing η fixed, but a genuinely more-strained peak is both broader
      *and* more Lorentzian; a fixed-η basis can only match it by overshooting
      the width.  Feeding the perturbation through the model's own
      ``_peak_widths`` moves both slots together, the way the physics does.
    * It **iterates.**  Ω is strongly nonlinear in the widths, and the errors
      this diagnostic exists to find are large — a factor of two, not a few per
      cent.  Reporting a single linear step would be exactly the
      confident-but-wrong number the FitReport is not allowed to produce.

    ``weight`` is the group's width-column squared norm, shared out over its
    members — the leverage that reflection has on the residual, which is what
    the downstream fit should trust in proportion to.

    ``min_reflections`` is :func:`analyse_strain`'s floor, and the reason it
    is here (WP-1335).  The weights are re-formed every iteration at the
    updated Λ, so the count the floor tests is the *last* iteration's and
    cannot be known before the solves.  What can is an upper bound on it: a
    reflection with no leverage at the start has none at any iteration,
    since the amplitude factor never reaches zero and ∂Ω/∂Λ vanishes only
    where tanθ does.  So when fewer than ``min_reflections`` reflections
    have leverage and a positive tanθ before the first solve, no iteration
    can lift the count over the floor, and the first iteration's weights
    are returned with no solve.  ``n_reflections_used`` on such a phase is
    then counted at the fitted widths rather than four steps on; the two
    differ only where a reflection's leverage crosses the relative cut
    between them.  The saving is small by construction, because a phase
    under the floor has few groups.

    A group's two columns are held over its own window alone, and
    :func:`~rietx.optimize.banded.banded_lstsq` solves them without forming
    the npts × 2·n_group design (WP-1335).  What is left grows as the cube of
    the group count, and its memory as the square.
    """
    cp = model.phases[ip]
    sl = values["instrument.geometry.axial_sl"]
    hl = values["instrument.geometry.axial_hl"]
    peaks = model.phase_peaks(ip, values)
    boxes = model.box_widths(values, peaks)
    tails = model.tail_extents(values, peaks)
    _d, gam_g, gam_l, tan_theta, _tot = _components(model, values, ip)
    # analyse_strain's own test, so the bound below counts what it counts
    tan_ok = np.isfinite(tan_theta[0]) & (tan_theta[0] > 0.0)
    n = len(cp.reflections)
    npts = len(model.tt)
    sw = 1.0 / model.sigma
    group = _degenerate_groups(np.asarray(cp.reflections.d, dtype=np.float64))
    n_group = int(group.max()) + 1 if n else 0
    # the (line, reflection) pairs that draw anything, and the rows each
    # group's columns can be non-zero on
    drawn = [(il, k) for il, (pos, _g, _e, intensity) in enumerate(peaks)
             for k in range(n)
             if cp.win[il, k, 1] > cp.win[il, k, 0]
             and np.isfinite(pos[k]) and intensity[k] != 0.0]
    first_row = np.full(n_group, npts)
    end_row = np.zeros(n_group, dtype=np.int64)
    for il, k in drawn:
        first_row[group[k]] = min(first_row[group[k]], cp.win[il, k, 0])
        end_row[group[k]] = max(end_row[group[k]], cp.win[il, k, 1])
    # everything this phase does not own stays fixed: background, other phases
    y_other = model.evaluate(values) - model.phase_component(ip, values)
    if model.mag_split(ip):
        # WP-1343: the loop below redraws the phase from ``peaks``, which is
        # the nuclear component only where the magnetic one has its own
        # frozen family.  That component is held here as drawn — the widths
        # this arm infers are the nuclear reflections' — or every
        # magnetic-only reflection would read as a missing peak.
        y_other = y_other + _magnetic_curve(model, values, ip, sl, hl)

    d_lambda = np.zeros(n_group)
    amp_factor = np.ones(n_group)   # multiplicative: each step scales the current
    weight = np.zeros(n_group)
    h_lambda = 1e-6
    # the shared steps run until no group's trust region holds the step in Λ,
    # at most ``_SHARED_STEPS_MAX`` of them
    shared, n_shared, done, first = n_iter > 0, 0, 0, True
    while done < max(n_iter, 1):
        y = y_other.copy()
        # each group's amplitude and Λ columns, over its own rows
        columns = [np.zeros((max(int(hi - lo), 0), 2))
                   for lo, hi in zip(first_row, end_row, strict=True)]
        # the trust region, per group in Λ units: the step that would move
        # the narrowest member's FWHM by its own size, and the Λ at which a
        # member's Lorentzian width reaches zero
        reach = np.full(n_group, np.inf)
        floor = np.full(n_group, -np.inf)
        for il, k in drawn:
            pos, _g, _e, intensity = peaks[il]
            i0, i1 = int(cp.win[il, k, 0]), int(cp.win[il, k, 1])
            g = group[k]
            gl = max(gam_l[il, k] + d_lambda[g] * tan_theta[il, k], 0.0)
            amp = float(intensity[k]) * amp_factor[g]
            w1, w2 = model._peak_widths(gam_g[il, k], gl)
            bx = None if boxes is None else boxes[il][k]
            tl = None if tails is None else tails[il][k]
            prof = model._reflection_profile(cp, il, k, pos[k], w1, w2, sl, hl,
                                             box=bx, tail=tl)
            # ∂Ω/∂Λ by forward difference of the model's own profile: the
            # FCJ smear, the width combination and the shape dispatch all
            # come along, which a re-derivation here would have to
            # duplicate and could drift from
            w1h, w2h = model._peak_widths(
                gam_g[il, k], gl + h_lambda * tan_theta[il, k])
            dp = (model._reflection_profile(cp, il, k, pos[k], w1h, w2h, sl, hl,
                                            box=bx, tail=tl)
                  - prof) / h_lambda
            y[i0:i1] += amp * prof
            at = slice(i0 - first_row[g], i1 - first_row[g])
            columns[g][at, 0] += (amp * sw[i0:i1]) * prof
            columns[g][at, 1] += (amp * sw[i0:i1]) * dp
            tan_k = float(tan_theta[il, k])
            if tan_k > 0.0:
                reach[g] = min(reach[g], float(model.peak_fwhm(w1, w2)) / tan_k)
                floor[g] = max(floor[g], -float(gam_l[il, k]) / tan_k)
        weight = np.array([(c[:, 1] * c[:, 1]).sum() for c in columns])
        live = weight > 0.0
        if not live.any():
            return np.zeros(n), np.zeros(n)
        if first and min_reflections and int(
                (live[group] & tan_ok).sum()) < min_reflections:
            counts = np.bincount(group, minlength=n_group)
            return np.zeros(n), weight[group] / counts[group]
        first = False
        delta = (model.y_obs - y) * sw
        if shared:
            # one amplitude and one Λ for the whole phase: the isotropic part
            # of the misfit, which the data determine well, landed before any
            # group is asked for its own.  A fit that never refined a strain
            # starts every width far from its answer, and per-reflection steps
            # from there wandered (WP-2348: a 50° pattern of 1 175 reflections
            # ended with amplitudes 0.06 to 2.6 and h00 named narrowest)
            design = np.zeros((npts, 2))
            for g in np.nonzero(live)[0]:
                design[first_row[g]:end_row[g]] += columns[g]
            try:
                step, *_ = lapack.lstsq(design, delta, rcond=None)
            except np.linalg.LinAlgError:
                return np.zeros(n), np.zeros(n)
            amp_factor[live] *= 1.0 + np.clip(
                step[0], -_STEP_AMPLITUDE, _STEP_AMPLITUDE)
            free = d_lambda[live] + step[1]
            d_lambda[live] = _bounded(d_lambda[live], step[1], reach[live],
                                      floor[live])
            n_shared += 1
            held = np.isfinite(reach[live]) & (d_lambda[live] != free)
            shared = bool(held.any()) and n_shared < _SHARED_STEPS_MAX
            continue
        # rcond, not the machine-precision default: peaks that merely *overlap*
        # strongly leave near-collinear columns whose split the data does not
        # determine; truncating those singular values spreads the correction
        # over the group instead of letting the iteration walk along them
        try:
            step = banded_lstsq([(int(first_row[g]), columns[g])
                                 for g in np.nonzero(live)[0]], delta, rcond=1e-6)
        except np.linalg.LinAlgError:
            # ``least_squares._guarded_covariance``'s rule (#225): a solve that
            # does not converge must not take the fit down.  The rounds that
            # completed are the answer, and with none the phase has no reading.
            # Met in a stage report on 11-BM NAC (WP-2002): a rank-deficient
            # 22003 x 102 design that macOS's system LAPACK gelsd did not
            # converge on and SciPy's gelsd, gelss and gelsy all solved.
            # Shared steps alone are not a reading: they move every group by
            # one Λ, so the widths they leave are isotropic by construction
            # and would read as a measured "nothing directional" (WP-2348)
            if not done:
                return np.zeros(n), np.zeros(n)
            break
        amp_factor[live] *= 1.0 + np.clip(
            step[:, 0], -_STEP_AMPLITUDE, _STEP_AMPLITUDE)
        d_lambda[live] = _bounded(d_lambda[live], step[:, 1], reach[live],
                                  floor[live])
        done += 1
    counts = np.bincount(group, minlength=n_group)
    return d_lambda[group], weight[group] / counts[group]


def _fit(templates: np.ndarray, y: np.ndarray, w: np.ndarray) -> tuple[np.ndarray, float]:
    """Weighted least squares of ``y`` on ``templates``; returns (θ, residual SS)."""
    sw = np.sqrt(w)[:, None]
    coef, *_ = lapack.lstsq(templates * sw, y * np.sqrt(w), rcond=None)
    resid = (templates @ coef - y) * np.sqrt(w)
    return coef, float(resid @ resid)


def _zero_width(width: np.ndarray, fitted: np.ndarray) -> bool:
    """Whether a quotable reflection's width is zero: asked for (``width``,
    the extraction's) or fitted.  Either way the reading has no ratio."""
    return bool((width <= 0.0).any() or (fitted <= 0.0).any())


def _read(templates: np.ndarray, width: np.ndarray, d: np.ndarray,
          lev: np.ndarray) -> tuple[float, np.ndarray]:
    """(r², fitted Λ) of the Laue-allowed patterns over the live reflections.

    ``width`` is the strain coefficient each reflection asks for.  A negative
    one is unreachable (Λ ≥ 0) and is clipped: "this peak wants to be
    narrower than a zero-strain model" is a statement about the *instrument*
    width, not about anisotropy.
    """
    target = np.maximum(width, 0.0)
    scale = (_C * d ** 2) ** 2          # y = Λ²/scale
    y = target ** 2 / scale
    # Weight in **Λ** space, propagated: the fit is linear in σ²(M), but σ²
    # spans three orders of magnitude across a powder pattern (it carries a
    # 1/d⁴), so least squares on it alone is decided entirely by the
    # high-angle reflections and returns negative — unphysical — variances
    # for the low-index ones.  Dividing by (∂y/∂Λ)² makes the solve a
    # weighted least squares in the width itself, which is the quantity the
    # residual actually measured.
    # The propagation factor blows up as Λ → 0, so it is floored at a
    # quarter of the median: a reflection whose extracted Λ came out at (or
    # clipped to) zero is the *least* informative one there is, and without
    # the floor it would carry the largest weight in the solve.
    floor = 0.25 * max(float(np.median(target)), 1e-12)
    w = lev * (scale / (2.0 * np.maximum(target, floor))) ** 2
    # the isotropic baseline: one column, the M² = 1/d⁴ ray — exactly what
    # lor_strain already spans.  R² against it is the directional content.
    _, ss_iso = _fit((1.0 / d ** 4)[:, None], y, w)
    coef, ss_full = _fit(templates, y, w)
    r2 = float(1.0 - ss_full / ss_iso) if ss_iso > 0 else 0.0
    return r2, np.sqrt(np.maximum(templates @ coef, 0.0) * scale)


def analyse_strain(model: CompiledModel, values: dict[str, float], *,
                   min_weight_frac: float = 1e-6,
                   instrument_y_refined: bool | None = None
                   ) -> list[StrainAnalysis]:
    """Detect directional (Stephens) width misfit, one result per phase.

    Runs whether or not the phase already carries a ``microstrain`` block: with
    one, the question becomes "is there anisotropy *left*", which is how the
    result gets checked after refining it.  It also runs on a phase with no
    free structural parameter, a scale-only impurity or a phase whose widths
    are held from an instrument profile (WP-1335, #250).  The question is
    about the specimen's widths, and a held width model is where a
    directional misfit has nowhere else to show.  Whether the strategy
    should act on the finding is the Layer-2 veto's call, as for a refined
    block.  Rietveld mode only — Le Bail and
    Pawley widths are shared with empirical intensities, so a width error there
    is not separable from an intensity one.

    ``instrument_y_refined`` is the runner's record of whether Y was refined
    on this pattern, copied to every row.  It changes no number here: the
    model cannot say where its Y came from, and the reader needs it to know
    what a ratio read with Y means.
    """
    # Empty on a model whose grid is not an angle, and the reason runs through
    # the whole module rather than sitting on one line: it iterates
    # ``line_wavelengths`` (a white beam declares none), takes an ``arcsin`` to
    # get θ, and reads the Caglioti and FCJ parameter paths, which a bank's
    # table does not carry.  ``compile_tof_model`` refuses a declared Stephens
    # block outright, so there is nothing to look for here either — but this is
    # the boundary, and a check at the boundary is what stops the module being
    # reached with the wrong quantity.
    if model.mode != "rietveld" or is_tof_model(model):
        return []
    out: list[StrainAnalysis] = []
    for ip, cp in enumerate(model.phases):
        basis = stephens_basis(resolve_group(
            cp.reflections.spacegroup,
            cp.reflections.operations)).astype(np.float64)
        min_refl = max(STRAIN_MIN_REFLECTIONS, len(basis) + 1)
        # the floor goes in, so a phase that cannot reach it pays no solve
        d_lambda, weight = _strain_errors(model, values, ip,
                                          min_reflections=min_refl)
        d, _gam_g, _gam_l, tan_theta, current = _components(model, values, ip)
        # ``live`` only excludes reflections with no leverage at all — the
        # solve is already weighted by leverage, so a weak one costs nothing
        # and a tight cut just throws away information (measured on zircon,
        # whose leverage spans 10⁶ in amplitude: a 10⁻³ cut left *one*
        # reflection).  Which directions may be *named* is a separate, much
        # stricter question — see ``_QUOTABLE_WEIGHT_FRAC`` below.  The cut is
        # on √weight because weight is a squared column norm.
        live = (np.sqrt(weight) > min_weight_frac
                * max(float(np.sqrt(weight.max(initial=0.0))), 1e-300)) \
            & np.isfinite(tan_theta[0]) & (tan_theta[0] > 0.0)
        n_used = int(live.sum())
        if n_used < min_refl:
            out.append(StrainAnalysis(phase_index=ip, n_reflections_used=n_used,
                                      n_patterns=len(basis),
                                      instrument_y_refined=instrument_y_refined))
            continue

        # the direction the width is measured along, which for a satellite is
        # H + m·k — the same array compile_model built strain_monomials from
        mono = monomial_matrix(cp.reflections.index)
        templates = (mono @ basis.T)[live]
        lev = weight[live]
        # The headline ratio is quoted only over reflections that carry real
        # leverage.  The fit is informed by every live reflection, but naming a
        # direction — and dividing by its width — on the strength of a weak
        # high-angle peak is how a diagnostic ends up overstating: the model
        # extrapolates freely where nothing holds it down.
        # A satellite informs the fit (its direction is H + m·k) but is never
        # *named*: ``broadest_hkl`` is three integers and a satellite's
        # direction is rational, so only nuclear rows may be quoted (WP-1326)
        nuclear = ~np.asarray(cp.reflections.is_satellite)[live]
        idx = np.nonzero((lev > _QUOTABLE_WEIGHT_FRAC * lev.max())
                         & nuclear)[0]
        width = (current + d_lambda)[live]
        r2, fitted = _read(templates, width, d[live], lev)
        if len(idx) < 2:
            # one quotable direction is no contrast at all: a pattern whose
            # leverage sits on a single peak cannot say anything about
            # anisotropy, and naming that peak as both extremes would dress
            # "no information" up as a measurement
            out.append(StrainAnalysis(phase_index=ip, n_reflections_used=n_used,
                                      r2=max(r2, 0.0), n_patterns=len(basis),
                                      instrument_y_refined=instrument_y_refined))
            continue
        # The instrument's Y is the same tanθ column as the phase's strain
        # (``lorentzian_fwhm`` adds them), and a plan that frees Y and not
        # ``lor_strain`` (``mccusker_default``) puts the specimen's strain
        # there.  The specimen-only widths then sit about zero, half of them
        # negative, and the fitted width reaches zero along some direction.
        # That reading has no ratio, so the arm reads the whole tanθ width,
        # Y included, and says so (WP-2348).
        y_inst = float(values.get("instrument.profile.y", 0.0))
        with_y = bool(_zero_width(width[idx], fitted[idx]) and y_inst > 0.0)
        if with_y:
            width = width + y_inst
            r2, fitted = _read(templates, width, d[live], lev)
        norm = templates / np.maximum(np.linalg.norm(templates, axis=0), 1e-300)
        cond = float(lapack.cond(norm.T @ norm)) if len(basis) > 1 else 1.0
        common = dict(phase_index=ip, n_reflections_used=n_used, r2=max(r2, 0.0),
                      n_patterns=len(basis), gram_condition=cond,
                      separable=bool(cond <= STRAIN_MAX_GRAM_CONDITION),
                      instrument_y_included=with_y,
                      instrument_y_refined=instrument_y_refined)
        hi_i = idx[int(np.argmax(fitted[idx]))]
        lo_i = idx[int(np.argmin(fitted[idx]))]
        lo, hi = float(fitted[lo_i]), float(fitted[hi_i])
        if _zero_width(width[idx], fitted[idx]):
            # a zero width along a quotable direction: the ratio has no
            # value, and the pair it would name is not a measurement
            out.append(StrainAnalysis(**common))
            continue
        anisotropy = hi / lo
        hkl_live = cp.reflections.hkl[live]
        detected = (r2 >= STRAIN_MIN_R2 and anisotropy >= STRAIN_MIN_ANISOTROPY
                    and n_used >= STRAIN_MIN_REFLECTIONS)
        out.append(StrainAnalysis(
            **common, anisotropy=anisotropy,
            broadest_hkl=tuple(int(v) for v in hkl_live[hi_i]),
            narrowest_hkl=tuple(int(v) for v in hkl_live[lo_i]),
            detected=detected,
        ))
    return out
