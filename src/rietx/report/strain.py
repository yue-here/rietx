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

``delta_bic`` is the same comparison as evidence, with each d-spacing's width as
one observation: n·ln[(χ²_iso − χ²_free)/(χ²_Stephens − χ²_free)] − (p − 1)·ln n
for n d-spacings and p patterns, the denominator held to n − p times the
pattern's own χ² per point (:func:`evidence`).  With one d-spacing more than the
patterns, noise alone takes it past 10 in 0.5 % of phases at six patterns, 3 % at
nine and 9 % at fifteen, and with two or more in under 0.1 %.

No field says whether the widths are directional.  Until WP-2004 ``detected``
did, on an r² of one half, a ratio of 1.3 and six reflections: a reader who
knows the specimen weighs the numbers better than a limit does.  ``settled``
False marks numbers whose solves were cut short.  True says the stop was met,
not that a minimum was: ``r2`` was then up to 0.052 off (:data:`_GAIN_TOL`).

``anisotropy`` is read off the Stephens fit, where both its widths are seen.

A width is seen where it stands ``STRAIN_WIDTH_SIGMA`` (3) of its esds from
zero, the number the package asks of a phase's scale (WP-1523).  The width and
not its square: near zero a peak answers in proportion to its Lorentzian width,
so 3 of the square's esds would ask 6 of the width's.  The esds are the Stephens
fit's own (:func:`_square_esds`).  A direction whose width is not seen is not
named, and the ratio is not quoted: on simulated acridine such ratios read 1.9
to 14 times too large (WP-2004).  ``narrowest_over_esd`` is the number the 3 is
compared with.  The least ratio those 3 esds allow is not reported either.  It
read "at least 2.5" to "at least 32" where the planted ones were 2 and 3.4,
since these esds leave out the error of what the arm holds, such as the
instrument's widths.

``gram_condition`` is the scale-normalised condition of T over the *sampled*
reflections.  Where it is large the individual S_HKL are not resolved, and
``r2`` and ``anisotropy`` survive that: "the widths are directional by 3×" is
robust even when "which patterns" is not.

Like :mod:`.texture`, this runs independently of the maturity gate: strong
uncorrected anisotropic broadening is a common *cause* of an immature fit, so
the diagnostic must still speak when Layer 1 otherwise abstains.  It reports;
acting on it (declaring a ``microstrain`` block) is the caller's.

Reference: Stephens (1999) J. Appl. Cryst. 32, 281.
"""

from __future__ import annotations

import copy
from functools import cached_property
from typing import NamedTuple

import numpy as np

from ..crystallography.lattice import d_spacings
from ..crystallography.stephens import monomial_matrix, stephens_basis
from ..crystallography.symmetry import resolve_group
from ..model import compiled
from ..model.forward import CompiledModel, accumulate_columns, accumulate_planes
from ..model.profiles.fcj import fcj_offsets_weights_batch
from ..optimize import lapack, lm, working_set
from ..optimize.statistics import PINV_RCOND, _psd_pinv, covariance_from_factors
from ..schemas.pattern import is_tof_model
from ..strategy.staged import STRAIN_SEED_PPM
from .layer2 import delta_bic
from .schemas import STRAIN_WIDTH_SIGMA, StrainAnalysis

#: (180/π)·10⁻⁶ — the constant of ``stephens.strain_width_deg``, from which
#: each trial width is built
_C = np.degrees(1.0) * 1e-6

#: The most unknowns, heights and widths together, a width fit's normal matrix
#: is formed over whole: 290 MB.  At 3 905 reflections the two routes took the
#: same time and the whole matrix twice the memory.
#: *(Chosen: WP-1335, 2026-12-27 — it moves cost and no answer.)*
_WHOLE_UNKNOWNS = 6000

#: leverage share below which a reflection informs the fit but is not allowed
#: to *name* the broadest or narrowest direction (see ``analyse_strain``)
_QUOTABLE_WEIGHT_FRAC = 0.01

#: How much χ² a width model may still have to gain when its solve stops, in
#: units of its own reduced χ² (one unit is what a parameter gains from noise
#: alone).  ``r2`` divides one fall in χ² by another, and noise alone makes the
#: divisor about one unit per reflection, so past two reflections a fiftieth of
#: a unit stays under the two decimals ``r2`` is read to.  It is a predicted
#: gain and no bound: with :data:`_GAIN_SHARE`, ``r2`` reads up to 0.052 high on
#: simulated acridine, where widths the data hardly hold keep creeping, and
#: 0.047 on LaMnO3.  See :func:`_solve`.
_GAIN_TOL = 0.02

#: The same, for the fit of a width per d-spacing, as a share of its fall in χ²,
#: which is ``r2``'s divisor: a twentieth of ``r2``'s second decimal.  It is
#: what one more step is predicted to gain and no bound on what is left, so it
#: is set below that decimal and not at it (WP-2004 § 2026-12-25).  The same fit
#: sets the scatter ``delta_bic`` is read against.
_GAIN_SHARE = 0.0005

#: Steps one solve may take before the row reads ``settled=False``.  A runaway
#: guard, never the stop.
_MAX_STEPS = 100

#: The fewest grid points in a block of the normal matrix
#: (:meth:`_Drawn.normal`).  A block is as long as the median peak window, so
#: its cost follows the peaks that share it and not reflections × points.
_BLOCK_POINTS = 512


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
    d = np.asarray(d_spacings(model._row_index(cp, values), *cell), dtype=np.float64)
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


class _Drawn:
    """One phase's peaks, redrawn at any strain coefficient per reflection.

    Everything else is held as the fit left it: the background, the other
    phases, the positions, the Gaussian widths and the Lorentzian width that
    is not this phase's strain.  A peak is redrawn through the model's own
    width combination and profile (``_peak_widths``, ``_omega_batch``), so a
    more strained peak is broader *and* more Lorentzian, as the physics has it.
    """

    def __init__(self, model: CompiledModel, values: dict[str, float], ip: int,
                 y_calc: np.ndarray | None = None):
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
        #: a member of each group, which carries the group's Λ
        self.first = np.unique(self.group, return_index=True)[1]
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
        #: the asymmetry images of each row, which no width moves
        self.nodes = {n: fcj_offsets_weights_batch(self.pos[rows], *self.apertures, n)
                      for n, rows in lay.buckets.items() if n}
        omega = self.omega(self.current)
        own = accumulate_planes(len(self.sw), [(lay, [(self.intensity, omega)])])
        # everything else the model draws stays, a magnetic component on
        # windows of its own included (WP-1343): ``phase_peaks`` is then the
        # nuclear one alone, and that is all ``own`` holds
        self.target = (model.y_obs - (
            (model.evaluate(values) if y_calc is None else y_calc) - own)) * self.sw
        #: the phase as the fit left it
        self.start = _Trial(self, self.current, np.ones(self.n_group), omega)

    def omega(self, width: np.ndarray, only: np.ndarray | None = None) -> np.ndarray:
        """Ω per row, at a strain coefficient Λ per reflection.  ``only`` masks
        the rows to draw, and the others stay zero."""
        lay, nodes = self.lay, self.nodes
        if only is not None and not only.all():
            lay = copy.copy(lay)
            lay.buckets = {n: rows[only[rows]] for n, rows in lay.buckets.items()}
            nodes = {n: tuple(a[only[self.lay.buckets[n]]] for a in pair)
                     for n, pair in nodes.items()}
        w1, w2 = self.model._peak_widths(
            self.gam_g, np.maximum(self.gam_l + width[self.lay.k] * self.tan, 0.0))
        return self.model._omega_batch(
            lay, self.pos, w1, w2, self.finite, *self.apertures,
            compiled.SPELL_BASIS, self.box, self.tail, nodes=nodes)

    def slope(self, width: np.ndarray, omega: np.ndarray,
              amp: np.ndarray | None = None) -> np.ndarray:
        """∂Ω/∂Λ per row, a forward difference of the model's own profile: a
        re-derivation here would have to duplicate the smear, the width
        combination and the shape dispatch, and could drift from them.
        A row the heights ``amp`` leave at zero has no width to
        move, and is zero."""
        step = 1e-6
        tall = self.intensity != 0.0
        if amp is not None:
            tall &= amp[self.group[self.lay.k]] != 0.0
        out = self.omega(width + step, tall)
        for j in np.flatnonzero(tall).tolist():
            n = int(self.lay.width[j])
            out[j, :n] = (out[j, :n] - omega[j, :n]) / step
        return out

    def planes(self, width: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """(Ω, ∂Ω/∂Λ) per row, at a strain coefficient Λ per reflection."""
        omega = self.omega(width)
        return omega, self.slope(width, omega)

    def residual(self, omega: np.ndarray, amp: np.ndarray) -> np.ndarray:
        """(observed − drawn)/σ over the grid, at an amplitude per group."""
        coef = self.intensity * amp[self.group[self.lay.k]]
        return self.target - self.sw * accumulate_planes(
            len(self.sw), [(self.lay, [(coef, omega)])])

    def normal(self, planes: tuple[np.ndarray, np.ndarray | None],
               amp: np.ndarray, jac: np.ndarray | None, resid: np.ndarray
               ) -> tuple[np.ndarray, np.ndarray]:
        """(JᵀJ, Jᵀr) over the group amplitudes, then the width parameters.

        ``jac`` is ∂Λ_k/∂p_j per reflection, or ``None`` where the parameters
        are the groups' own Λ.  Without a slope there are the amplitudes alone.
        Built a block of grid points at a time from the peaks whose windows
        reach it.  Its memory is the square of the unknowns, so on a crowded
        pattern a width fit reads :meth:`design` in its place (:attr:`whole`).
        """
        lay, ng = self.lay, self.n_group
        omega, d_omega = planes
        n_par = 0 if d_omega is None else ng if jac is None else jac.shape[1]
        jtj = np.zeros((ng + n_par, ng + n_par))
        jtr = np.zeros(ng + n_par)
        row_group = self.group[lay.k]
        drawn = self.intensity != 0.0
        block = _BLOCK_POINTS
        if len(lay.i0):     # a phase may have no line in range
            block = max(block, int(np.median(lay.i1 - lay.i0)))
        for c0 in range(0, len(self.sw), block):
            c1 = min(c0 + block, len(self.sw))
            rows = np.nonzero(drawn & (lay.i0 < c1) & (lay.i1 > c0))[0]
            if not len(rows):
                continue
            here, slot = np.unique(row_group[rows], return_inverse=True)
            n_here = len(here)
            wide_here = n_here if jac is None and n_par else n_par
            columns = np.zeros((n_here + wide_here, c1 - c0))
            for j, g in zip(rows.tolist(), slot.tolist(), strict=True):
                i0 = int(lay.i0[j])
                lo, hi = max(i0, c0), min(int(lay.i1[j]), c1)
                scale = self.intensity[j] * self.sw[lo:hi]
                columns[g, lo - c0:hi - c0] += scale * omega[j, lo - i0:hi - i0]
                if d_omega is None:
                    continue
                wide = (amp[row_group[j]] * scale) * d_omega[j, lo - i0:hi - i0]
                if jac is None:
                    columns[n_here + g, lo - c0:hi - c0] += wide
                else:
                    columns[n_here:, lo - c0:hi - c0] += jac[lay.k[j]][:, None] * wide
            at = np.concatenate([here, ng + here if wide_here and jac is None
                                 else np.arange(ng, ng + n_par)])
            jtj[np.ix_(at, at)] += lapack.gram(columns)
            jtr[at] += columns @ resid[c0:c1]
        return jtj, jtr

    def heights(self) -> tuple[np.ndarray, np.ndarray]:
        """:meth:`normal` over the heights alone, as the fit left the phase."""
        at = self.start
        return self.normal((at.omega, None), at.amp, None, at.resid)

    @cached_property
    def whole(self) -> bool:
        """Whether a width fit solves its steps over every unknown at once.  It
        does where few peaks overlap: the matrix is then nearly empty, most
        heights are settled by the data, and one sparse solve is the cheapest.
        A crowded pattern, or one past :data:`_WHOLE_UNKNOWNS`, solves on a
        working set (:mod:`.optimize.working_set`).  The answer is the same."""
        n = 2 * self.n_group
        if n <= lm.BVLS_MAX_COLUMNS:
            return True
        first = np.full(self.n_group, len(self.sw))
        last = np.zeros(self.n_group, dtype=np.int64)
        seen = self.intensity != 0.0
        group = self.group[self.lay.k[seen]]
        np.minimum.at(first, group, self.lay.i0[seen])
        np.maximum.at(last, group, self.lay.i1[seen])
        reach = last > first
        first, last = np.sort(first[reach]), last[reach]
        # the pairs one of which ends before the other starts share no point
        apart = len(first) * len(last) - int(np.searchsorted(first, last).sum())
        shared = len(first) ** 2 - 2 * apart
        return n <= _WHOLE_UNKNOWNS and shared <= working_set._SPARSE_FILL * self.n_group ** 2

    @cached_property
    def _rows_of(self) -> list[list[int]]:
        """The rows that draw each group."""
        out: list[list[int]] = [[] for _ in range(self.n_group)]
        reach = (self.intensity != 0.0) & (self.lay.i1 > self.lay.i0)
        for j in np.flatnonzero(reach).tolist():
            out[self.group[self.lay.k[j]]].append(j)
        return out

    def columns(self, plane: np.ndarray, coef: np.ndarray
                ) -> list[tuple[int, np.ndarray]]:
        """Each group's own column over σ, ``Σ coef_j·plane_j`` of its rows, as
        its first grid point and its values over its windows."""
        lay, out = self.lay, []
        for rows in self._rows_of:
            rows = [j for j in rows if coef[j] != 0.0]
            if not rows:
                out.append((0, np.zeros(0)))
                continue
            if len(rows) == 1:
                lo, hi = int(lay.i0[rows[0]]), int(lay.i1[rows[0]])
                out.append((lo, coef[rows[0]] * plane[rows[0], :hi - lo]
                            * self.sw[lo:hi]))
                continue
            lo = min(int(lay.i0[j]) for j in rows)
            hi = max(int(lay.i1[j]) for j in rows)
            drawn = np.zeros(hi - lo)
            for j in rows:
                i0, i1 = int(lay.i0[j]), int(lay.i1[j])
                drawn[i0 - lo:i1 - lo] += coef[j] * plane[j, :i1 - i0]
            out.append((lo, drawn * self.sw[lo:hi]))
        return out

    def design(self, at: _Trial, jac: np.ndarray | None) -> working_set.Columns:
        """The columns :meth:`normal` multiplies, over the group amplitudes and
        then the width parameters: memory grows with the peaks' windows, and a
        height on zero draws no width."""
        row_group = self.group[self.lay.k]
        slope = self.slope(at.width, at.omega, at.amp)
        wide = self.intensity * at.amp[row_group]
        columns = self.columns(at.omega, self.intensity)
        if jac is None:
            columns += self.columns(slope, wide)
        else:
            columns += [(0, c * self.sw) for c in accumulate_columns(
                len(self.sw), self.lay, slope, (wide[:, None] * jac[self.lay.k]).T)]
        return working_set.Columns(columns, at.resid)

    def leverage(self, at: _Trial) -> np.ndarray:
        """Σ(∂y/∂Λ/σ)² per reflection, how hard the data hold its width; a
        degenerate group's is shared out over its members."""
        wide = self.columns(self.slope(at.width, at.omega, at.amp),
                            self.intensity * at.amp[self.group[self.lay.k]])
        share = np.bincount(self.group, minlength=self.n_group)
        return (np.array([c @ c for _, c in wide]) / share)[self.group]


def drawn_phases(model: CompiledModel, values: dict[str, float]) -> list[_Drawn]:
    """Every phase drawn once, for the strain and texture arms to share."""
    if model.mode != "rietveld" or is_tof_model(model):
        return []
    y_calc = model.evaluate(values)
    return [_Drawn(model, values, ip, y_calc)
            for ip in range(len(model.phases))]


class _Trial:
    """The phase drawn at one set of widths and amplitudes.

    Every width model is a map onto a Λ per group, so one normal matrix, over
    the groups' own amplitudes and Λ, serves them all: a model's own is its
    projection.  It is built when a step first starts from here, since most of
    a refused trial's cost would be a slope nothing reads.
    """

    def __init__(self, drawn: _Drawn, width: np.ndarray, amp: np.ndarray,
                 omega: np.ndarray | None = None):
        self.drawn, self.width, self.amp = drawn, width, amp
        self.omega = drawn.omega(width) if omega is None else omega
        self.resid = drawn.residual(self.omega, amp)
        self.chi2 = float(self.resid @ self.resid)

    @cached_property
    def normal(self) -> tuple[np.ndarray, np.ndarray]:
        """(JᵀJ, Jᵀr) over the group amplitudes, then the groups' own Λ."""
        return self.drawn.normal(
            (self.omega, self.drawn.slope(self.width, self.omega, self.amp)), self.amp,
            None, self.resid)

    def projected(self, jac: np.ndarray | None) -> tuple[np.ndarray, np.ndarray]:
        """:attr:`normal` over the amplitudes and a model's own parameters,
        ``jac`` = ∂Λ_k/∂p_j per reflection; ``None`` where those are Λ.  Where
        the steps are solved on a working set (:attr:`_Drawn.whole`) nothing
        else reads the groups' own, and it is built over those parameters
        directly, a quarter of the matrix."""
        ng = self.drawn.n_group
        if jac is not None and not self.drawn.whole:
            return self.drawn.normal(
                (self.omega, self.drawn.slope(self.width, self.omega, self.amp)), self.amp,
                jac, self.resid)
        jtj, jtr = self.normal
        if jac is None:
            return jtj, jtr
        per_group = jac[self.drawn.first]
        cross = jtj[:ng, ng:] @ per_group
        return (np.block([[jtj[:ng, :ng], cross],
                          [cross.T, per_group.T @ jtj[ng:, ng:] @ per_group]]),
                np.concatenate([jtr[:ng], per_group.T @ jtr[ng:]]))


class _Widths(NamedTuple):
    """One width model's answer: :func:`_solve`."""

    at: _Trial            # Λ per reflection, and an amplitude per group
    par: np.ndarray       # the model's own parameters
    settled: bool
    at_1: np.ndarray | None = None   # ∂Λ²/∂par per reflection, a Stephens fit's

    @property
    def width(self) -> np.ndarray:
        return self.at.width

    @property
    def amp(self) -> np.ndarray:
        return self.at.amp

    @property
    def chi2(self) -> float:
        return self.at.chi2


def _solve(drawn: _Drawn, amp: np.ndarray, par: np.ndarray, low: np.ndarray,
           width_of, jac_of, cone: np.ndarray | None = None,
           at: _Trial | None = None, share_of: float | None = None) -> _Widths:
    """Fit one width model, every group's amplitude free beside it.

    ``width_of(par)`` is Λ per reflection and ``jac_of(par)`` its derivative.
    ``at`` is the start where an earlier fit already drew it, and
    ``share_of`` the χ² the answer's own fall is counted from, where that fall
    is another's divisor (:data:`_GAIN_SHARE`).
    ``low`` holds each parameter, and the rows of ``cone`` hold
    ``cone @ par ≥ 0``.  Each step is the fit's own, over both
    (:func:`.lm._trial_step`), with Marquardt's (1963) scaling.  On a
    crowded pattern (:attr:`_Drawn.whole`) it is solved on the heights and
    widths that are not held on their bounds (:mod:`.optimize.working_set`),
    and certified over them all.
    A step is kept only where it lowers χ² (Levenberg-Marquardt).  The solve stops
    when the most a further step is predicted to gain is under
    :data:`_GAIN_TOL`, at the damping the last refused step left (so a
    minimum on a zero width, where the slope is unbounded, ends it too).
    It aims at the accuracy its reader needs: the arm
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
    whole = drawn.whole
    rows = [] if cone is None else [lm.LinearInequality(
        T=np.hstack([np.zeros((len(cone), ng)), cone]) if whole else cone,
        c=np.zeros(len(cone)), label="strain", interior=True)]
    if at is None:
        at = _Trial(drawn, width_of(par), amp)
    n_points = len(at.resid)
    # a pattern the model itself drew has no noise to measure against, and
    # its χ² stops falling at rounding
    floor = 1e-12 * float(drawn.target @ drawn.target)
    held = None         # the bounds the last step was solved onto, a large solve's start
    for _ in range(_MAX_STEPS):
        if whole:
            step_at = _whole_step(at.projected(jac_of(x[ng:])), x, low, high, rows,
                                  n_points)
        else:
            columns = drawn.design(at, jac_of(x[ng:]))

            def step_at(damp, held, columns=columns):
                return columns.step(damp, x, low, rows, held)
        while True:
            step, held, gain = step_at(damp, held)
            if not np.isfinite(gain):   # no damping mends it: not a minimum
                return _Widths(at, x[ng:], False)
            enough = _GAIN_TOL * at.chi2 / n_points + floor
            if share_of is not None:
                enough = max(enough, _GAIN_SHARE * (share_of - at.chi2))
            if gain <= enough:
                return _Widths(at, x[ng:], True)
            landed = lm._landed(step, held, x, low, high)
            trial = _Trial(drawn, width_of(landed[ng:]), landed[:ng])
            if trial.chi2 < at.chi2:
                break
            damp = max(10.0 * damp, 1e-3)
        ratio = (at.chi2 - trial.chi2) / gain
        damp = max(damp * (0.1 if ratio > 0.75 else 1.0 if ratio > 0.25 else 4.0), 1e-9)
        x, at = landed, trial
    return _Widths(at, x[ng:], False)


def _whole_step(normal: tuple[np.ndarray, np.ndarray], x: np.ndarray,
                low: np.ndarray, high: np.ndarray,
                rows: list[lm.LinearInequality], n_points: int):
    """:meth:`.working_set.Columns.step` off a whole normal matrix."""
    jtj, jtr = normal
    # a peak past the end of the pattern reaches it by the last of its
    # tail, and as that peak narrows its column's square underflows.  The
    # step solve divides by it, so such a column is made exactly zero,
    # which the solve steps by zero
    gone = np.diag(jtj) < np.finfo(np.float64).tiny / np.finfo(np.float64).eps
    if gone.any():
        jtj, jtr = jtj.copy(), jtr.copy()     # the trial's own is read again
        jtj[gone], jtj[:, gone], jtr[gone] = 0.0, 0.0, 0.0
    jtj = working_set._as_solved(jtj)

    def step(damp: float, held: np.ndarray | None):
        out, side, _ = lm._trial_step(jtj, jtr, damp, x, low, high, rows,
                                      n_rows=n_points, scale=None, check=None, start=held)
        return out, side, float(2.0 * jtr @ out - out @ jtj @ out)

    return step


def _isotropic(drawn: _Drawn, amp: np.ndarray, start: float,
               at: _Trial | None = None) -> _Widths:
    """One Λ ≥ 0 for the whole phase: what ``lor_strain`` spans."""
    ones = np.ones((len(drawn.group), 1))
    return _solve(drawn, amp, np.array([start]), np.zeros(1),
                  lambda p: np.full(len(ones), p[0]), lambda p: ones, at=at)


def _per_reflection(drawn: _Drawn, start: _Widths) -> _Widths:
    """A Λ of its own for every degenerate group, down to a Lorentzian width
    of zero: the most any description of the widths can gain."""
    rows = (drawn.intensity != 0.0) & (drawn.tan > 0.0)
    low = np.full(drawn.n_group, -np.inf)
    np.maximum.at(low, drawn.group[drawn.lay.k[rows]],
                  -drawn.gam_l[rows] / drawn.tan[rows])
    par = np.maximum(np.full(drawn.n_group, start.par[0]), low)
    return _solve(drawn, start.amp, par, low, lambda p: p[drawn.group],
                  lambda p: None,
                  at=start.at if np.all(par == start.par[0]) else None,
                  share_of=start.chi2)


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
                 lambda p: _root_slope(width(p), at_1), cone=pooled,
                 at=start.at if start.par[0] > 0.0 else None)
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
    says why), built from the blocks :attr:`_Trial.normal` sums, since the
    whole design is points × reflections.  It is marginal over every peak
    height and holds what the arm holds: the instrument's widths, the
    background and the other phases.  A coefficient with no gradient leaves
    every width it reaches at an infinite esd.
    """
    jtj, _ = fit.at.projected(_root_slope(fit.width, fit.at_1))
    diag = np.diag(jtj)
    live = diag >= np.finfo(np.float64).tiny / np.finfo(np.float64).eps
    inv_d = np.where(live, 1.0 / np.sqrt(np.where(live, diag, 1.0)), 0.0)
    k = _psd_pinv(jtj * np.outer(inv_d, inv_d), PINV_RCOND)
    k *= fit.chi2 / max(len(fit.at.resid) - int(live.sum()), 1)
    par = slice(drawn.n_group, None)
    cov = covariance_from_factors(k[par, par], np.where(live, inv_d, 1.0)[par])
    esd = np.sqrt(np.maximum(np.einsum("ij,jk,ik->i", fit.at_1, cov, fit.at_1), 0.0))
    esd[(fit.at_1[:, ~live[par]] != 0.0).any(axis=1)] = np.inf
    return esd


def evidence(gain: float, scatter: float, noise: float, n_width: int,
             n_pattern: int) -> float | None:
    """ΔBIC (Schwarz 1978) for the Stephens widths over one isotropic strain.

    ``gain`` is the χ² the ``n_pattern`` patterns buy over one strain, and
    ``scatter`` what a width per d-spacing still buys over them.  Each of the
    ``n_width`` widths is one observation.  ``noise`` is the pattern's own χ²
    per point, and the widths left over scatter by that each at least: lines
    that overlap determine few of their widths, and the rest scatter by nothing.
    """
    left = max(scatter, (n_width - n_pattern) * noise)
    return delta_bic(gain + left, left, n_width, n_pattern - 1)


def analyse_strain(model: CompiledModel, values: dict[str, float], *,
                   min_weight_frac: float = 1e-6,
                   instrument_y_refined: bool | None = None,
                   drawn: list[_Drawn] | None = None
                   ) -> list[StrainAnalysis]:
    """Measure directional (Stephens) width misfit, one result per phase.

    Runs whether or not the phase already carries a ``microstrain`` block: with
    one, the question becomes "is there anisotropy *left*", which is how the
    result gets checked after refining it.  It also runs on a phase with no
    free structural parameter, a scale-only impurity or a phase whose widths
    are held from an instrument profile (WP-1335, #250).  The question is
    about the specimen's widths, and a held width model is where a
    directional misfit has nowhere else to show.  Rietveld mode only — Le Bail and
    Pawley widths are shared with empirical intensities, so a width error there
    is not separable from an intensity one.

    ``instrument_y_refined`` is the runner's record of whether Y was refined
    on this pattern, copied to every row.  It changes no number here: the
    model cannot say where its Y came from, and the reader needs it to know
    what a ratio read with Y means.  ``drawn`` is :func:`drawn_phases`'s
    answer for this model and these values, where the caller has it.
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
    phases = drawn_phases(model, values) if drawn is None else drawn
    for ip, (cp, drawn) in enumerate(zip(model.phases, phases, strict=True)):
        basis = stephens_basis(resolve_group(
            cp.reflections.spacegroup,
            cp.reflections.operations)).astype(np.float64)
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
        # one d-spacing more than the patterns is the first that can disagree
        # with them; fewer pay no solve (WP-1335)
        n_width = len(np.unique(drawn.group[live]))
        if n_width <= len(basis):
            out.append(StrainAnalysis(**common))
            continue

        # the direction the width is measured along, which for a satellite is
        # H + m·k — the same array compile_model built strain_monomials from
        templates = monomial_matrix(cp.reflections.index) @ basis.T
        # A satellite informs the fit (its direction is H + m·k) but is never
        # *named*: ``broadest_hkl`` is three integers and a satellite's
        # direction is rational, so only nuclear rows may be quoted (WP-1326)
        nameable = live & ~np.asarray(cp.reflections.is_satellite)

        def read(iso):
            """The directional answer, and what may be named."""
            fitted = _directional(drawn, templates, iso)
            # The ratio is quoted only over reflections that carry real
            # leverage.  Every live reflection informs the fit, but naming a
            # direction, and dividing by its width, on the strength of a weak
            # high-angle peak overstates: the model extrapolates freely where
            # nothing holds it down.
            lev = np.where(live, drawn.leverage(fitted.at), 0.0)
            return fitted, np.nonzero(
                nameable & (lev > _QUOTABLE_WEIGHT_FRAC * lev.max()))[0]

        # The instrument's Y is the same tanθ column as the phase's strain
        # (``lorentzian_fwhm`` adds them), and a plan that frees Y and not
        # ``lor_strain`` (``mccusker_default``) puts the specimen's strain
        # there.  The phase's own width then reaches zero along some
        # direction, or along every one.  That reading has no ratio, so the arm
        # reads the whole tanθ width, Y included, and says so (WP-2348).
        y_inst = float(values.get("instrument.profile.y", 0.0))
        lam = float(np.median(drawn.current[live]))
        iso = _isotropic(drawn, np.ones(drawn.n_group), lam,
                         drawn.start if np.all(drawn.current == lam) else None)
        with_y = y_inst > 0.0 and iso.par[0] <= 0.0
        if not with_y:
            fitted, idx = read(iso)
            with_y = (y_inst > 0.0 and len(idx) >= 2
                      and bool((fitted.width[idx] <= 0.0).any()))
        if with_y:
            # the same peaks, their tanθ width counted from Y down
            iso.at.drawn = drawn = copy.copy(drawn)
            drawn.gam_l = drawn.gam_l - y_inst * drawn.tan
            iso.at.width = iso.at.width + y_inst
            iso = _isotropic(drawn, iso.amp, float(iso.par[0]) + y_inst, iso.at)
            fitted, idx = read(iso)
        # ``r2``: of what a width of its own for every reflection would gain
        # over one isotropic strain, the share the Laue-allowed patterns gain.
        # All three are χ² of nested models at their minima, so no choice
        # among widths the data cannot tell apart enters it (WP-2004).
        free = _per_reflection(drawn, iso)
        most = iso.chi2 - min(free.chi2, fitted.chi2)
        r2 = (iso.chi2 - fitted.chi2) / most if most > 0.0 else 0.0
        gain = iso.chi2 - fitted.chi2
        common |= dict(
            r2=r2, settled=iso.settled and fitted.settled and free.settled,
            delta_bic=evidence(gain, most - gain, free.chi2 / len(free.at.resid),
                               n_width, len(basis)))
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
        common |= dict(gram_condition=cond, instrument_y_included=with_y)
        # directions one symmetry ties have one width to rounding, and the
        # first of them is named
        wide, tied = fitted.width[idx], 1e-9 * fitted.width[idx].max()
        hi_i = idx[int(np.argmax(wide >= wide.max() - tied))]
        lo_i = idx[int(np.argmax(wide <= wide.min() + tied))]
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
        if lo_seen >= STRAIN_WIDTH_SIGMA:
            common |= dict(anisotropy=hi / lo,
                           narrowest_hkl=tuple(int(v) for v in hkl[lo_i]))
        out.append(StrainAnalysis(**common))
    return out
