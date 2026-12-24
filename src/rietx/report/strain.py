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
Three width models are fitted to the pattern itself, each with a free
amplitude per reflection beside it (:func:`_solve`) and everything the phase
does not own held as the fit left it:

* one strain coefficient Λ for the whole phase, what ``lor_strain`` spans
  (:func:`_isotropic`);
* the Laue-allowed Stephens patterns, Λ_k² = C²·d_k⁴·Σ_j θ_j T_kj with
  T_kj = (basis row j)·(monomials of reflection k) and C = (180/π)·10⁻⁶
  (:func:`_directional`);
* a Λ of its own for every reflection (:func:`_per_reflection`).

Reflections at one d-spacing carry one Λ in all three, so each model holds the
one before it.

The amplitude is free because a peak that is simply too tall otherwise reads
as a width error.  The unknown is Λ and not the combined width, because a
strained peak is broader *and* more Lorentzian.  Λ_k is the phase's own strain
width, or the whole tanθ width with the instrument's Y added where the
phase's own reaches zero (``instrument_y_included``).  Whether that Y holds
the specimen's strain or the instrument's width alone depends on where it was
refined, so ``instrument_y_refined`` rides beside it.

The second model used to be fitted to widths extracted one reflection at a
time by four Gauss-Newton steps (WP-2004).  Two peaks at one position do not
determine a width each, so those widths kept moving with the step count, and
on CPD brucite the verdict moved with them.  A χ² at its minimum does not
depend on where along such a direction the widths sit, so the arm now compares
χ² alone.

Score
-----
``r2`` = (χ²_iso − χ²_Stephens)/(χ²_iso − χ²_free): of what the pattern could
gain from a width per reflection over one isotropic strain, the share the
Laue-allowed patterns gain.  So it reads as "how much of the width variation
is *directional*, over and above anything an isotropic strain could do".  A
specimen whose widths are fine, or wrong but isotropically wrong, scores ~0.
``anisotropy`` is read off the Stephens fit, where both its widths are seen.  A
row whose solves did not reach their minima (``settled`` False) gives its
numbers and no verdict.

A width is seen where it stands ``STRAIN_WIDTH_SIGMA`` (3) of its esds from
zero, the number the package asks of a phase's scale (WP-1523).  The width and
not its square: near zero a peak answers in proportion to its Lorentzian width,
so 3 of the square's esds would ask 6 of the width's.  The esds are the Stephens
fit's own (:func:`_square_esds`).  A direction whose width is not seen is not
named, and the ratio is not quoted: on simulated acridine such ratios read 1.9
to 14 times too large (WP-2004).  ``narrowest_over_esd`` is the number the 3 is
compared with.  Where the narrowest alone is not seen, ``detected`` holds the
ratio at the upper end of its 3 esds to ``STRAIN_MIN_ANISOTROPY`` instead.
That ratio is not reported.  It read "at least 2.5" to "at least 32" where the
planted ones were 2 and 3.4, since these esds leave out the error of what the
arm holds, such as the instrument's widths.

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

from typing import NamedTuple

import numpy as np

from ..crystallography.lattice import d_spacings
from ..crystallography.stephens import monomial_matrix, stephens_basis
from ..crystallography.symmetry import resolve_group
from ..model import compiled
from ..model.forward import CompiledModel, accumulate_planes
from ..optimize import lapack, lm
from ..optimize.statistics import PINV_RCOND, _psd_pinv, covariance_from_factors
from ..schemas.pattern import is_tof_model
from ..strategy.staged import STRAIN_SEED_PPM
from .schemas import (
    STRAIN_MAX_GRAM_CONDITION,
    STRAIN_MIN_ANISOTROPY,
    STRAIN_MIN_R2,
    STRAIN_MIN_REFLECTIONS,
    STRAIN_WIDTH_SIGMA,
    StrainAnalysis,
)

#: (180/π)·10⁻⁶ — the constant of ``stephens.strain_width_deg``, from which
#: each trial width is built
_C = np.degrees(1.0) * 1e-6

#: leverage share below which a reflection informs the fit but is not allowed
#: to *name* the broadest or narrowest direction (see ``analyse_strain``)
_QUOTABLE_WEIGHT_FRAC = 0.01

#: How much χ² a width model may still have to gain when its solve stops, in
#: units of its own reduced χ² (one unit is what a parameter gains from noise
#: alone).  ``r2`` divides one fall in χ² by another, and noise alone makes the
#: divisor about one unit per reflection, so a tenth of a unit stays under the
#: two decimals ``r2`` is read to.  See :func:`_solve`.
_GAIN_TOL = 0.1

#: Steps one solve may take before the row reads ``settled=False``.  A runaway
#: guard, never the stop.
_MAX_STEPS = 100

#: Grid points per block of the normal matrix (:meth:`_Drawn.normal`), so its
#: cost follows the peaks that share a block and not reflections × points.
_BLOCK_POINTS = 2048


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
    Their widths are one unknown, not two, in every model the arm fits.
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


class _Drawn:
    """One phase's peaks, redrawn at any strain coefficient per reflection.

    Everything else is held as the fit left it: the background, the other
    phases, the positions, the Gaussian widths and the Lorentzian width that
    is not this phase's strain.  A peak is redrawn through the model's own
    width combination and profile (``_peak_widths``, ``_omega_batch``), so a
    more strained peak is broader *and* more Lorentzian, as the physics has it.
    """

    def __init__(self, model: CompiledModel, values: dict[str, float], ip: int):
        cp = model.phases[ip]
        lay = self.lay = cp.batch
        self.model = model
        self.apertures = (values["instrument.geometry.axial_sl"],
                          values["instrument.geometry.axial_hl"])
        peaks = model.phase_peaks(ip, values)
        self.d, gam_g, gam_l, tan_theta, self.current = _components(model, values, ip)
        self.tan_ok = np.isfinite(tan_theta[0]) & (tan_theta[0] > 0.0)
        self.group = _degenerate_groups(np.asarray(cp.reflections.d, dtype=np.float64))
        self.n_group = int(self.group.max()) + 1 if len(self.group) else 0
        # per row of the frozen layout, one row per (emission line, reflection):
        # the Kα2 satellite of a reflection has its own widths and tanθ, and
        # carries the same strain coefficient
        pos = lay.gather(peaks, 0)
        tan = tan_theta[lay.il, lay.k]
        self.finite = np.isfinite(pos) & np.isfinite(tan)
        self.pos = np.where(self.finite, pos, 0.0)
        self.tan = np.where(self.finite, tan, 0.0)
        self.gam_g = np.where(self.finite, gam_g[lay.il, lay.k], 1.0)
        #: the Lorentzian FWHM without this phase's strain
        self.gam_l = np.where(
            self.finite, gam_l[lay.il, lay.k] - self.current[lay.k] * self.tan, 0.0)
        self.intensity = np.where(self.finite, lay.gather(peaks, 3), 0.0)
        self.box = model._gather_box(lay, values, peaks)
        self.tail = model._gather_tail(lay, values, peaks)
        self.sw = 1.0 / model.sigma
        y_other = model.evaluate(values) - model.phase_component(ip, values)
        if model.mag_split(ip):
            # WP-1343: ``phase_peaks`` is the nuclear component only where the
            # magnetic one has its own frozen family.  That component is held
            # as drawn, or every magnetic-only reflection would read as a
            # missing peak.
            y_other = y_other + _magnetic_curve(model, values, ip, *self.apertures)
        self.target = (model.y_obs - y_other) * self.sw

    def planes(self, width: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """(Ω, ∂Ω/∂Λ) per row, at a strain coefficient Λ per reflection.

        The derivative is a forward difference of the model's own profile: a
        re-derivation here would have to duplicate the smear, the width
        combination and the shape dispatch, and could drift from them.
        """
        step = 1e-6

        def omega(lam):
            w1, w2 = self.model._peak_widths(
                self.gam_g, np.maximum(self.gam_l + lam[self.lay.k] * self.tan, 0.0))
            return self.model._omega_batch(
                self.lay, self.pos, w1, w2, self.finite, *self.apertures,
                compiled.SPELL_BASIS, self.box, self.tail)

        base = omega(width)
        return base, (omega(width + step) - base) / step

    def residual(self, omega: np.ndarray, amp: np.ndarray) -> np.ndarray:
        """(observed − drawn)/σ over the grid, at an amplitude per group."""
        coef = self.intensity * amp[self.group[self.lay.k]]
        return self.target - self.sw * accumulate_planes(
            len(self.sw), [(self.lay, [(coef, omega)])])

    def normal(self, planes: tuple[np.ndarray, np.ndarray], amp: np.ndarray,
               jac: np.ndarray | None, resid: np.ndarray
               ) -> tuple[np.ndarray, np.ndarray]:
        """(JᵀJ, Jᵀr) over the group amplitudes, then the width parameters.

        ``jac`` is ∂Λ_k/∂p_j per reflection, or ``None`` where the parameters
        are the groups' own Λ.  Built a block of grid points at a time from
        the peaks whose windows reach it.
        """
        lay, ng = self.lay, self.n_group
        omega, d_omega = planes
        n_par = ng if jac is None else jac.shape[1]
        jtj = np.zeros((ng + n_par, ng + n_par))
        jtr = np.zeros(ng + n_par)
        row_group = self.group[lay.k]
        drawn = self.intensity != 0.0
        for c0 in range(0, len(self.sw), _BLOCK_POINTS):
            c1 = min(c0 + _BLOCK_POINTS, len(self.sw))
            rows = np.nonzero(drawn & (lay.i0 < c1) & (lay.i1 > c0))[0]
            if not len(rows):
                continue
            here, slot = np.unique(row_group[rows], return_inverse=True)
            n_here = len(here)
            columns = np.zeros((n_here + (n_here if jac is None else n_par), c1 - c0))
            for j, g in zip(rows.tolist(), slot.tolist(), strict=True):
                i0 = int(lay.i0[j])
                lo, hi = max(i0, c0), min(int(lay.i1[j]), c1)
                scale = self.intensity[j] * self.sw[lo:hi]
                columns[g, lo - c0:hi - c0] += scale * omega[j, lo - i0:hi - i0]
                wide = (amp[row_group[j]] * scale) * d_omega[j, lo - i0:hi - i0]
                if jac is None:
                    columns[n_here + g, lo - c0:hi - c0] += wide
                else:
                    columns[n_here:, lo - c0:hi - c0] += jac[lay.k[j]][:, None] * wide
            at = np.concatenate([here, ng + here if jac is None
                                 else np.arange(ng, ng + n_par)])
            jtj[np.ix_(at, at)] += columns @ columns.T
            jtr[at] += columns @ resid[c0:c1]
        return jtj, jtr

    def leverage(self, width: np.ndarray, amp: np.ndarray) -> np.ndarray:
        """Σ(∂y/∂Λ/σ)² per reflection, how hard the data hold its width; a
        degenerate group's is shared out over its members."""
        jtj, _ = self.normal(self.planes(width), amp, None, np.zeros(len(self.sw)))
        share = np.bincount(self.group, minlength=self.n_group)
        return (np.diag(jtj)[self.n_group:] / share)[self.group]


class _Widths(NamedTuple):
    """One width model's answer: :func:`_solve`."""

    width: np.ndarray     # Λ per reflection
    amp: np.ndarray       # amplitude factor per degenerate group
    par: np.ndarray       # the model's own parameters
    chi2: float
    settled: bool
    at_1: np.ndarray | None = None   # ∂Λ²/∂par per reflection, a Stephens fit's


def _solve(drawn: _Drawn, amp: np.ndarray, par: np.ndarray, low: np.ndarray,
           width_of, jac_of,
           cone: np.ndarray | None = None) -> _Widths:
    """Fit one width model, every group's amplitude free beside it.

    ``width_of(par)`` is Λ per reflection and ``jac_of(par)`` its derivative.
    ``low`` holds each parameter, and the rows of ``cone`` hold
    ``cone @ par ≥ 0``.  Each step is the fit's own, over both
    (:func:`.lm._trial_step`), with Marquardt's (1963) scaling.
    A step is kept only where it lowers χ² (Levenberg-Marquardt), so the
    answer is a minimum and not a point on the way to one.  The solve stops
    when the most a further step is predicted to gain is under
    :data:`_GAIN_TOL`, at the damping the last refused step left (so a
    minimum on a zero width, where the slope is unbounded, ends it too).
    That is the only accuracy its reader needs: the arm
    compares the χ² of three width models.  Widths the data do not determine,
    such as those of two peaks at one position, may still be anywhere along
    their flat direction, and no number the arm reports depends on where.

    Amplitudes are free because a peak that is too tall otherwise reads as a
    width error, and joint because overlapped peaks share points.
    """
    ng = drawn.n_group
    damp = 1e-3
    x = np.concatenate([amp, par])
    low = np.concatenate([np.zeros(ng), low])
    high = np.full(len(x), np.inf)
    rows = [] if cone is None else [lm.LinearInequality(
        T=np.hstack([np.zeros((len(cone), ng)), cone]), c=np.zeros(len(cone)),
        label="strain", interior=True)]
    planes = drawn.planes(width_of(par))
    resid = drawn.residual(planes[0], amp)
    chi2 = float(resid @ resid)
    # a pattern the model itself drew has no noise to measure against, and
    # its χ² stops falling at rounding
    floor = 1e-12 * float(drawn.target @ drawn.target)
    for _ in range(_MAX_STEPS):
        jtj, jtr = drawn.normal(planes, x[:ng], jac_of(x[ng:]), resid)
        # a peak past the end of the pattern reaches it by the last of its
        # tail, and as that peak narrows its column's square underflows.  The
        # step solve divides by it, so such a column is made exactly zero,
        # which the solve steps by zero
        gone = np.diag(jtj) < np.finfo(np.float64).tiny / np.finfo(np.float64).eps
        jtj[gone], jtj[:, gone], jtr[gone] = 0.0, 0.0, 0.0
        while True:
            step, side, _ = lm._trial_step(jtj, jtr, damp, x, low, high, rows,
                                           n_rows=len(resid), scale=None, check=None)
            gain = float(2.0 * jtr @ step - step @ jtj @ step)
            if not np.isfinite(gain):   # no damping mends it: not a minimum
                return _Widths(width_of(x[ng:]), x[:ng], x[ng:], chi2, False)
            if gain <= _GAIN_TOL * chi2 / len(resid) + floor:
                return _Widths(width_of(x[ng:]), x[:ng], x[ng:], chi2, True)
            trial = lm._landed(step, side, x, low, high)
            t_planes = drawn.planes(width_of(trial[ng:]))
            t_resid = drawn.residual(t_planes[0], trial[:ng])
            t_chi2 = float(t_resid @ t_resid)
            if t_chi2 < chi2:
                break
            damp = max(10.0 * damp, 1e-3)
        ratio = (chi2 - t_chi2) / gain
        damp = max(damp * (0.1 if ratio > 0.75 else 1.0 if ratio > 0.25 else 4.0), 1e-9)
        x, planes, resid, chi2 = trial, t_planes, t_resid, t_chi2
    return _Widths(width_of(x[ng:]), x[:ng], x[ng:], chi2, False)


def _isotropic(drawn: _Drawn, amp: np.ndarray, start: float) -> _Widths:
    """One Λ ≥ 0 for the whole phase: what ``lor_strain`` spans."""
    ones = np.ones((len(drawn.group), 1))
    return _solve(drawn, amp, np.array([start]), np.zeros(1),
                  lambda p: np.full(len(ones), p[0]), lambda p: ones)


def _per_reflection(drawn: _Drawn, start: _Widths) -> _Widths:
    """A Λ of its own for every degenerate group, down to a Lorentzian width
    of zero: the most any description of the widths can gain."""
    rows = (drawn.intensity != 0.0) & (drawn.tan > 0.0)
    low = np.full(drawn.n_group, -np.inf)
    np.maximum.at(low, drawn.group[drawn.lay.k[rows]],
                  -drawn.gam_l[rows] / drawn.tan[rows])
    par = np.maximum(np.full(drawn.n_group, start.par[0]), low)
    return _solve(drawn, start.amp, par, low, lambda p: p[drawn.group],
                  lambda p: None)


def _directional(drawn: _Drawn, templates: np.ndarray, start: _Widths) -> _Widths:
    """The Laue-allowed Stephens patterns, from the isotropic answer.

    The isotropic strain is one direction of the block, so its answer is the
    start, and the block can never end above it.  At Λ = 0 the root has no
    slope to follow, so the start is then the seed a plan frees a block at
    (``STRAIN_SEED_PPM``).
    """
    at_1 = templates * (_C * drawn.d ** 2)[:, None] ** 2      # Λ² per coefficient
    # Reflections at one position have one width between them, and the
    # variance of their summed peak is the intensity-weighted mean of theirs.
    # Left apart, (1 0 1) took all the width and (1 0 -1) none, a ratio of
    # 400 between two lines no pattern separates (brucite, WP-2004).
    weight = np.bincount(drawn.lay.k, drawn.intensity, minlength=len(at_1))
    total = np.bincount(drawn.group, weight, minlength=drawn.n_group)
    weight = np.where(total[drawn.group] > 0.0, weight, 1.0)
    total = np.bincount(drawn.group, weight, minlength=drawn.n_group)
    pooled = np.zeros((drawn.n_group, at_1.shape[1]))
    np.add.at(pooled, drawn.group, at_1 * weight[:, None])
    pooled /= total[:, None]
    at_1 = pooled[drawn.group]
    unit = lapack.lstsq(at_1, np.ones(len(at_1)), rcond=None)[0]
    lam0 = float(start.par[0]) or _C * STRAIN_SEED_PPM

    def width(p):
        square = at_1 @ p
        # a step that lands on σ²(M) = 0 lands a rounding either side of it
        return np.sqrt(np.where(square > lm._ON_FACE * square.max(), square, 0.0))

    # σ²(M) ≥ 0 at every reflection, held as the fit holds a declared block
    out = _solve(drawn, start.amp, unit * lam0 ** 2,
                 np.full(at_1.shape[1], -np.inf), width,
                 lambda p: _root_slope(width(p), at_1), cone=pooled)
    if out.chi2 > start.chi2:
        out = start._replace(par=unit * start.par[0] ** 2, settled=out.settled)
    return out._replace(at_1=at_1)


def _root_slope(width: np.ndarray, at_1: np.ndarray) -> np.ndarray:
    """∂Λ/∂par per reflection, where Λ² = ``at_1 @ par``."""
    # the root's slope is unbounded at zero, where χ² decides the step
    root = np.maximum(width, max(1e-3 * float(width.max()), 1e-300))
    return (0.5 * (width > 0.0) / root)[:, None] * at_1


def _square_esds(drawn: _Drawn, fit: _Widths) -> np.ndarray:
    """The esd of Λ² per reflection, from a Stephens fit's own covariance.

    Of Λ² and not Λ: Λ² is linear in the Stephens coefficients, so its esd
    stays finite as a width goes to zero.  The covariance is the package's, χ²_red times the
    pseudo-inverse of the normal matrix at unit diagonal
    (:func:`~rietx.optimize.statistics.normal_covariance`, whose docstring
    says why), built from the blocks :meth:`_Drawn.normal` sums, since the
    whole design is points × reflections.  It is marginal over every peak
    height and holds what the arm holds: the instrument's widths, the
    background and the other phases.  A coefficient with no gradient leaves
    every width it reaches at an infinite esd.
    """
    planes = drawn.planes(fit.width)
    resid = drawn.residual(planes[0], fit.amp)
    jtj, _ = drawn.normal(planes, fit.amp, _root_slope(fit.width, fit.at_1), resid)
    diag = np.diag(jtj)
    live = diag >= np.finfo(np.float64).tiny / np.finfo(np.float64).eps
    inv_d = np.where(live, 1.0 / np.sqrt(np.where(live, diag, 1.0)), 0.0)
    k = _psd_pinv(jtj * np.outer(inv_d, inv_d), PINV_RCOND)
    k *= fit.chi2 / max(len(resid) - int(live.sum()), 1)
    par = slice(drawn.n_group, None)
    cov = covariance_from_factors(k[par, par], np.where(live, inv_d, 1.0)[par])
    esd = np.sqrt(np.maximum(np.einsum("ij,jk,ik->i", fit.at_1, cov, fit.at_1), 0.0))
    esd[(fit.at_1[:, ~live[par]] != 0.0).any(axis=1)] = np.inf
    return esd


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
        drawn = _Drawn(model, values, ip)
        # ``live`` only excludes a reflection drawn with no intensity to speak
        # of.  A weak one costs nothing, since every solve weighs it by what
        # the data say of it.  Which directions may be *named* is a separate,
        # much stricter question: see ``_QUOTABLE_WEIGHT_FRAC`` below
        seen = drawn.intensity > min_weight_frac * drawn.intensity.max(initial=0.0)
        live = np.zeros(len(drawn.group), dtype=bool)
        live[drawn.lay.k[seen]] = True
        live &= drawn.tan_ok
        n_used = int(live.sum())
        common = dict(phase_index=ip, n_reflections_used=n_used,
                      n_patterns=len(basis),
                      instrument_y_refined=instrument_y_refined)
        if n_used < min_refl:          # and it pays no solve (WP-1335)
            out.append(StrainAnalysis(**common))
            continue

        # the direction the width is measured along, which for a satellite is
        # H + m·k — the same array compile_model built strain_monomials from
        templates = monomial_matrix(cp.reflections.index) @ basis.T
        # A satellite informs the fit (its direction is H + m·k) but is never
        # *named*: ``broadest_hkl`` is three integers and a satellite's
        # direction is rational, so only nuclear rows may be quoted (WP-1326)
        nameable = live & ~np.asarray(cp.reflections.is_satellite)

        def read(start, amp):
            """The isotropic and directional answers, and what may be named."""
            iso = _isotropic(drawn, amp, start)
            fitted = _directional(drawn, templates, iso)
            # The ratio is quoted only over reflections that carry real
            # leverage.  Every live reflection informs the fit, but naming a
            # direction, and dividing by its width, on the strength of a weak
            # high-angle peak overstates: the model extrapolates freely where
            # nothing holds it down.
            lev = np.where(live, drawn.leverage(fitted.width, fitted.amp), 0.0)
            return iso, fitted, np.nonzero(
                nameable & (lev > _QUOTABLE_WEIGHT_FRAC * lev.max()))[0]

        iso, fitted, idx = read(float(np.median(drawn.current[live])),
                                np.ones(drawn.n_group))
        # The instrument's Y is the same tanθ column as the phase's strain
        # (``lorentzian_fwhm`` adds them), and a plan that frees Y and not
        # ``lor_strain`` (``mccusker_default``) puts the specimen's strain
        # there.  The phase's own width then reaches zero along some
        # direction.  That reading has no ratio, so the arm reads the whole
        # tanθ width, Y included, and says so (WP-2348).
        y_inst = float(values.get("instrument.profile.y", 0.0))
        with_y = None
        if len(idx) >= 2:
            with_y = bool((fitted.width[idx] <= 0.0).any() and y_inst > 0.0)
            if with_y:
                drawn.gam_l = drawn.gam_l - y_inst * drawn.tan
                iso, fitted, idx = read(float(iso.par[0]) + y_inst, iso.amp)
        # ``r2``: of what a width of its own for every reflection would gain
        # over one isotropic strain, the share the Laue-allowed patterns gain.
        # All three are χ² of nested models at their minima, so no choice
        # among widths the data cannot tell apart enters it (WP-2004).
        free = _per_reflection(drawn, iso)
        most = iso.chi2 - min(free.chi2, fitted.chi2)
        r2 = (iso.chi2 - fitted.chi2) / most if most > 0.0 else 0.0
        common |= dict(r2=r2, settled=iso.settled and fitted.settled and free.settled)
        if len(idx) < 2:
            # one quotable direction is no contrast at all: a pattern whose
            # leverage sits on a single peak cannot say anything about
            # anisotropy, and naming that peak as both extremes would dress
            # "no information" up as a measurement
            out.append(StrainAnalysis(**common))
            continue
        at_live = templates[live]
        norm = at_live / np.maximum(np.linalg.norm(at_live, axis=0), 1e-300)
        cond = float(lapack.cond(norm.T @ norm)) if len(basis) > 1 else 1.0
        common |= dict(gram_condition=cond,
                       separable=bool(cond <= STRAIN_MAX_GRAM_CONDITION),
                       instrument_y_included=with_y)
        hi_i = idx[int(np.argmax(fitted.width[idx]))]
        lo_i = idx[int(np.argmin(fitted.width[idx]))]
        lo, hi = float(fitted.width[lo_i]), float(fitted.width[hi_i])
        # each width over its esd, σ(Λ) = σ(Λ²)/2Λ
        esd2 = _square_esds(drawn, fitted)
        with np.errstate(divide="ignore"):    # a pattern with no noise at all
            lo_seen, hi_seen = (
                0.0 if width == 0.0 else float(2.0 * width ** 2 / esd2[i])
                for i, width in ((lo_i, lo), (hi_i, hi)))
        common |= dict(narrowest_over_esd=lo_seen)
        if hi_seen < STRAIN_WIDTH_SIGMA:
            # no strain width is seen in any direction
            out.append(StrainAnalysis(**common))
            continue
        hkl = cp.reflections.hkl
        common |= dict(broadest_hkl=tuple(int(v) for v in hkl[hi_i]))
        if lo_seen < STRAIN_WIDTH_SIGMA:
            # the verdict's alone, never quoted: see the module docstring
            ratio = hi / float(np.sqrt(lo ** 2 + STRAIN_WIDTH_SIGMA * esd2[lo_i]))
        else:
            ratio = hi / lo
            common |= dict(anisotropy=ratio,
                           narrowest_hkl=tuple(int(v) for v in hkl[lo_i]))
        # a solve that did not reach its minimum has no verdict to give
        out.append(StrainAnalysis(
            **common, detected=(common["settled"] and r2 >= STRAIN_MIN_R2
                                and ratio >= STRAIN_MIN_ANISOTROPY)))
    return out
