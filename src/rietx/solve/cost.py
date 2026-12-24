"""The solve cost: the whole-profile χ² at a frozen profile, as a quadratic form.

With the cell, the peak shapes and the background shape frozen at a converged
Le Bail or Pawley extraction, the calculated profile is linear in the
per-reflection |F|² of the phase being solved,

    y_calc = Xβ + s·ΩF,        F_k = |F_k|²,

where Ω (points × reflections) holds each reflection's unit-area profile summed
over the emission lines, with that line's per-hkl factor (multiplicity, Lp,
preferred orientation, absorption, roughness, line weight) folded into the
column; X holds the *nuisance* columns (the linear background terms, and the
other phases); anything else (a fixed background curve, humps, declared sharp
peaks) is held at the extraction's values and subtracted from y; s is the phase
scale and β the nuisance coefficients.  With W = diag(1/σ²), minimising the
weighted squared residual over β is a projection,

    P = W − WX(XᵀWX)⁺XᵀW,    M = ΩᵀPΩ,    b = ΩᵀPy,    c = yᵀPy,

and minimising over s ≥ 0 in closed form leaves

    χ²(F) = c − (bᵀF)²/(FᵀMF)    (bᵀF > 0; otherwise s = 0 and χ² = c).

Over free intensities I (sign unconstrained) the same form is
χ²(I) = χ²_min + (I − I_P)ᵀM(I − I_P) with I_P = M⁺b and χ²_min = c − bᵀM⁺b.
**The floor is this module's own unconstrained least-squares solve**, never
the extraction's intensities: the Le Bail update and the Pawley fit carry the
equal-split restraint rows, WP-1459's off-data ridge rows, the I ≥ 0 bounds and
a solver tolerance, none of which is in M, so χ²_min about their intensities is
not this form's minimum.  M is built from Ω directly for the same reason.  The
profile χ² at frozen profile is then a correlated-intensity χ² with weight
matrix M, with no intensity covariance inverted (M has no inverse under exact
overlap, and S0 needs none).  The form is derived here; what can fail is Ω, and
the acceptance test is Ω·F against Rietveld-mode ``evaluate`` at moved
structures (``tests/test_solve_cost.py``).  The equivalence of the Rietveld and the
correlated-integrated-intensity costs is published by David (2004), J. Appl.
Cryst. 37, 621; that paper is cited for the concept only, not for this form.

**Storage.**  ΩᵀWΩ is sparse and banded: two reflections couple only where
their windows overlap.  The projection adds a dense term of rank at most the
number of nuisance columns, so M is kept as M₀ − VVᵀ with M₀ = ΩᵀWΩ sparse and
V = ΩᵀWX·L, where L·Lᵀ is the pseudo-inverse of XᵀWX.  An evaluation costs
O(nnz(M₀) + N·rank), never O(N²); M is formed densely once, at construction,
for the least-squares solve that gives the floor, which is O(N³) in
reflections and is construction's cost, not an evaluation's.

**Nuisance modes.**  ``"pawley"`` projects every other phase out as free
per-reflection intensities (one column per reflection, its emission lines
tied at the ratios the compiled model gives them).  ``"scale"`` projects each
as a single column, its own calculated profile, from its atoms as declared
(:func:`blind_structure`).  The first discards whatever the solved phase
shares with a dense impurity pattern; the second keeps it.

Ω is built per emission line (:func:`omega_lines`) from the unit profiles of
``derivative_bases`` and a per-line factor taken by linearity, read off a
Rietveld-mode compile of the extraction's own cell, instrument and data with the
solved phase's atoms replaced by one dummy atom on a general position:
intensity/|F|² does not depend on the atoms.  So a lab Kα₁/Kα₂ doublet carries
each line's own Lp, which Le Bail and Pawley do not apply (Lp(Kα₂)/Lp(Kα₁) − 1
runs from −0.6 % to +1.3 % over 17–128° on the FAP pattern), and multi-line
data is supported.  Two private members are read,
:meth:`~rietx.model.forward.CompiledModel._line_f2` and
``Refinement._two_theta_limits``, so a rename of either fails this module's
tests.

**Refusals** (:class:`ExtractionRefused`, by ``reason``): no fit; a
Rietveld-mode fit; an unconverged or a poor extraction; a magnetic phase
anywhere in the model; two terms that are not linear, primary extinction on
the solved phase and a penalised background under projection; and three cases
the form would otherwise **leave out in silence**, by name.  A satellite
(WP-1326) inside the fitted range, on any phase: the Rietveld compile gives it
factor 0, so the solved phase's column, a ``"pawley"`` nuisance column and a
``"scale"`` impurity's profile are all empty there while the data carries the
peak.  And, under ``"pawley"``, a nuisance reflection only a line other than
line 0 reaches (a λ/n harmonic beyond line 0's sphere): its columns carry the
line ratios relative to line 0's intensity, which is zero there.  The solved
phase reads its factor off |F|², so a λ/n reflection is carried there, and
``"scale"`` draws every line (#580 review, item 5).  And, on the solved phase
or a ``"pawley"`` nuisance phase, an in-range reflection the compiled atoms
give zero intensity (#2081): an atom on a special position, or at a
coordinate adding a pseudo-translation, extinguishes reflections the group
allows, the factor read by linearity is then 0/0, and the column is dropped.
:meth:`SolveCost.from_pawley` compiles :func:`blind_structure`, whose dummy
atom sits on a general position, so it never meets this.

**Texture at a stated r** (WP-2109).  The solved phase's March-Dollase
factor T(a, r) (Dollase 1986, J. Appl. Cryst. 19, 267; March 1932,
Z. Kristallogr. 81, 285), the mean of
:func:`~rietx.model.preferred_orientation.march_term` over the reflection's
orbit with a the axis, is folded into Ω at the extraction's a₀ and r₀ as
T₀ (≡ 1 with no ``preferred_orientation`` block).  ``phase_peaks`` multiplies
it into a line-independent ``base`` before any per-line term, so it is one
number per reflection on every emission line, and with D = diag(T(a, r)/T₀)

    Ω(a, r) = Ω·D,   M(a, r) = D·M·D,   b(a, r) = D·b,   c unchanged,
    χ²(F; a, r) = χ²(D·F).

D is positive for every r > 0 (the March bracket is positive).  With
G = D·F, s the closed-form scale and D′ = diag((∂T/∂r)/T₀),

    ∂χ²/∂r = −2s·(b − s·M·G)ᵀ(D′·F),

the ∂s/∂r term dropping because χ² is stationary in s; where s = 0, χ² = c
and the derivative is 0, a kink at that boundary.  D is invertible, so
I ↦ D·I maps the free intensities onto themselves and ``chi2_floor`` (so
``ratio``) is the same at every r.  ``intensities`` (I_P = M⁺b) is not: M is
singular under exact overlap and the minimum-norm solution does not transform
by D⁻¹, so it belongs to r₀ alone.  The r is the solved phase's; a
``"scale"`` nuisance phase's own texture sits inside X and does not move.
:meth:`SolveCost.texture_ratio` gives D and D′, and
:meth:`SolveCost.chi2_at_texture` the value and the derivative; nothing in the
package calls either, and none chooses r (a search over r is S9's, #677).
The orbit exists at construction only where the phase declares the block, so
a cost with none needs the group passed in (``from_model(group=...)``;
:meth:`SolveCost.from_pawley` passes it).  A spherical-harmonics ``texture``
block on the solved phase is folded into Ω the same way and has no r, so an
evaluation over it is refused (:class:`TextureRefused`).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

import numpy as np
from scipy.sparse import csr_matrix

from ..crystallography.lattice import reciprocal_metric_tensor
from ..crystallography.symmetry import reflection_label, reflection_orbits, resolve_group
from ..model.forward import d_spacings
from ..model.preferred_orientation import march_dollase_and_dr, orbit_layout
from ..optimize import lapack
from ..optimize.statistics import column_rescale
from ..schemas.results import DataSupportShell
from ..schemas.structure import MARCH_R_MIN

_CELL_KEYS = ("a", "b", "c", "alpha", "beta", "gamma")

#: Eigenvalues of the equilibrated XᵀWX (unit diagonal) below this fraction of
#: the largest are dropped from the pseudo-inverse: a nuisance column that is a
#: linear combination of others (two coincident impurity reflections) carries
#: no direction of its own.  The χ² floor's M takes the same cut
#: (:func:`_floor_intensities`).
NUISANCE_RCOND = 1e-12

Refusal = Literal["not_an_extraction", "rietveld", "unconverged", "poor",
                  "magnetic", "nonlinear", "satellite", "secondary_line_only",
                  "empty_column"]

#: How many reflections a refusal names before it counts the rest.
NAMED_REFLECTIONS = 5


class ExtractionRefused(ValueError):
    """The extraction cannot carry a solve cost; ``reason`` says why.

    ``"not_an_extraction"``: no fit at all.  ``"rietveld"``: a Rietveld-mode
    fit, whose profile was refined with its intensities tied to a structure, so
    it is not a free-intensity extraction of the pattern.  ``"unconverged"``:
    the solver did not report ``converged``, so the frozen profile is not the
    extraction's.  ``"poor"``: the fit is not a fit of this pattern, by the
    package's own reading (``RefinementResult.usable``).  ``"magnetic"``: the
    compile draws a magnetic term for some phase; that term is a second function
    of the atoms (its own form factor, and under WP-1343 its own frozen
    windows) that one |F|² per reflection and the dummy-atom compile cannot
    carry.  ``"nonlinear"``: something in the frozen model is not linear in |F|²
    (primary extinction on the solved phase) or in the nuisance coefficients (a
    penalised background, whose coefficients are not free), so the quadratic
    form would not be the profile χ².  ``"satellite"``: some phase has
    satellite reflections in the fitted range, which the form has no column
    for.  ``"secondary_line_only"``: under ``"pawley"``, a nuisance reflection
    is reached only by a line other than line 0, so its free-intensity column
    would be empty.  ``"empty_column"``: the compiled atoms give an in-range
    reflection zero intensity (on the solved phase, or on a ``"pawley"``
    nuisance phase), so its column would be empty (#2081).  The last three
    name the phase and the reflections.
    """

    def __init__(self, reason: Refusal, message: str):
        super().__init__(message)
        self.reason = reason


TextureRefusal = Literal["r_below_floor", "texture_block", "no_group", "no_axis"]


class TextureRefused(ValueError):
    """The cost cannot be evaluated at the stated texture; ``reason`` says why.

    ``"r_below_floor"``: r below :data:`~rietx.schemas.structure.MARCH_R_MIN`
    (or not a number), where the March factor has its pole.
    ``"texture_block"``: the solved phase carries a spherical-harmonics
    ``texture`` block, which ``Phase`` refuses beside March-Dollase, so a stated
    r over it is a model the schema refuses.  ``"no_group"``: the extraction
    declared no ``preferred_orientation`` block and the cost was built without
    a group, so it holds no orbits to average over.  ``"no_axis"``: no block
    and no axis stated, so there is no axis to evaluate at.
    """

    def __init__(self, reason: TextureRefusal, message: str):
        super().__init__(message)
        self.reason = reason


def _refuse_magnetic_model(model) -> None:
    """Refuse where the compile draws a magnetic term.  The compile decides,
    not the schema: a moment under X-rays scatters nothing and is accepted."""
    for j, cp in enumerate(model.phases):
        if cp.magnetic is not None or cp.batch_mag is not None:
            raise ExtractionRefused(
                "magnetic", f"compiled phase {j} carries a magnetic term: the "
                "solve cost holds one |F|² per reflection and has no magnetic term")


def _in_range(cp) -> np.ndarray:
    """(N,) bool: the reflection has a nonempty frozen window on some line."""
    return np.asarray((cp.win[..., 1] > cp.win[..., 0]).any(axis=0))


def _named(cp, rows: np.ndarray) -> str:
    hklm = cp.reflections.hklm
    names = ", ".join(reflection_label(hklm[k]) for k in rows[:NAMED_REFLECTIONS])
    more = len(rows) - NAMED_REFLECTIONS
    return names + (f" and {more} more" if more > 0 else "")


def _refuse_silent_absence(model, values: dict, phase: int, nuisance: str) -> None:
    """Refuse, by name, a reflection the form would leave out in silence.

    Read-only: nothing here enters the arithmetic of a case it accepts.  A
    satellite's factor is 0 in the Rietveld compile (``_nuclear_f2``), so on
    the solved phase its column is empty, under ``"pawley"`` the ``live``
    filter drops it and under ``"scale"`` the impurity's profile is zero at
    it.  Under ``"pawley"`` a nuisance phase's columns are relative to line
    0's intensity (:func:`omega_lines`), zero for a reflection beyond line 0's
    sphere, so a reflection only another line's window holds is dropped too.
    """
    for j, cp in enumerate(model.phases):
        if cp.satellites is None:
            continue
        rows = np.flatnonzero(cp.reflections.is_satellite & _in_range(cp))
        if rows.size:
            role = "the solved phase" if j == phase else f"nuisance phase {j}"
            raise ExtractionRefused(
                "satellite", f"{role} has {rows.size} satellite reflection(s) in "
                f"the fitted range ({_named(cp, rows)}): a satellite has no "
                "nuclear |F|², so the solve cost has no column for it and would "
                "leave its intensity out of the form; drop the propagation "
                "vector, or the range that holds its satellites")
    if nuisance != "pawley":
        return
    for j, cp in enumerate(model.phases):
        if j == phase or cp.win.shape[0] < 2:
            continue
        peaks = model.phase_peaks(j, values)
        line0 = np.asarray(peaks[0][3], dtype=np.float64) > 0
        other = np.zeros_like(line0)
        for il in range(1, len(peaks)):
            other |= ((np.asarray(peaks[il][3], dtype=np.float64) > 0)
                      & (cp.win[il, :, 1] > cp.win[il, :, 0]))
        rows = np.flatnonzero(other & ~line0)
        if rows.size:
            raise ExtractionRefused(
                "secondary_line_only", f"nuisance phase {j} has {rows.size} "
                f"reflection(s) in the fitted range that only a line other than "
                f"line 0 reaches ({_named(cp, rows)}): under nuisance='pawley' "
                "its columns are the line ratios relative to line 0's "
                "intensity, which is zero there, so they would be left out; "
                "pass nuisance='scale', or narrow the range")


def _refuse_empty_columns(model, values: dict, phase: int, nuisance: str) -> None:
    """Refuse, by name, an in-range reflection whose column :func:`omega_lines`
    would drop because the compiled structure gives it no intensity (#2081).

    Read-only, like :func:`_refuse_silent_absence`, and run after it, so a
    satellite or a λ/n-only reflection keeps its own message.  The test is the
    one :func:`omega_lines` drops on: a column is empty where no line both
    reaches the reflection and carries a nonzero factor, the factor being the
    line's intensity over the reference (the held |F|² on the solved phase, its
    own where f′ differs between lines (WP-2416),
    line 0's intensity on a ``"pawley"`` nuisance phase) and 0 where the
    reference is not > 0.  The held atoms decide it, not the group: an atom on
    a special position, or at a coordinate adding a pseudo-translation (y = ¼
    in I m m m), extinguishes reflections the group allows, and which of them
    come out of the sum at exactly 0 rather than ~1e-28 is rounding.  Under
    ``"scale"`` a nuisance column is the impurity's own profile, where zero is
    the right value, so only ``"pawley"`` nuisance phases are read.
    """
    for j, cp in enumerate(model.phases):
        if j != phase and nuisance != "pawley":
            continue
        peaks = model.phase_peaks(j, values)
        if j == phase:
            cell = _cell(values, j)
            refs = [np.asarray(f2, dtype=np.float64) for f2 in model._line_f2(
                j, d_spacings(cp.reflections.index, *cell), values, cell)]
        else:
            refs = [np.asarray(peaks[0][3], dtype=np.float64)] * len(peaks)
        carried = np.zeros(len(cp.reflections), dtype=bool)
        for il, (p, ref) in enumerate(zip(peaks, refs, strict=True)):
            carried |= ((np.asarray(p[3], dtype=np.float64) != 0.0) & (ref > 0)
                        & (cp.win[il, :, 1] > cp.win[il, :, 0]))
        rows = np.flatnonzero(_in_range(cp) & ~carried)
        if not rows.size:
            continue
        fix = (f"compile blind_structure(structure, {phase}, {nuisance!r}) and build "
               "from that, or build with SolveCost.from_pawley")
        if j == phase:
            raise ExtractionRefused(
                "empty_column", f"the solved phase has {rows.size} reflection(s) in "
                f"the fitted range whose column would be empty ({_named(cp, rows)}): "
                "the compiled atoms give them zero intensity, and the factor is "
                "read as intensity over that |F|², so the form would carry no "
                f"intensity for them and the floor would sit too high; {fix}")
        raise ExtractionRefused(
            "empty_column", f"nuisance phase {j} has {rows.size} reflection(s) in the "
            f"fitted range whose free-intensity column would be empty "
            f"({_named(cp, rows)}): under nuisance='pawley' its columns are the line "
            "ratios relative to line 0's intensity, which its compiled atoms make "
            f"zero there, so they would be left out; {fix}, or pass nuisance='scale'")


def _cell(values: dict, ip: int) -> tuple:
    return tuple(values[f"phases.{ip}.cell.{k}"] for k in _CELL_KEYS)


def _fitted_d_range(model, values: dict) -> tuple[float, float]:
    """(least, greatest) d in Å some emission line brings inside the fitted
    points, at the zero shift; the compile's list runs a margin past both."""
    tt = np.asarray(model.tt, dtype=np.float64) - float(values["instrument.zero_shift"])
    s = np.sin(np.radians(np.clip([tt.max(), tt.min()], 1e-3, 180.0) / 2.0))
    lams = model.line_wavelengths
    return float(min(lams) / (2.0 * s[0])), float(max(lams) / (2.0 * s[1]))


def omega_lines(model, ip: int, values: dict, *, with_factor: bool = True
                ) -> list[csr_matrix]:
    """Ω for phase ``ip``, one (points × reflections) matrix per emission line.

    The unit-area profiles are the ``entries`` view of
    :meth:`~rietx.model.forward.CompiledModel.derivative_bases` (Ω alone,
    ``profile_derivs=False``).  The per-(line, reflection) factor is taken by
    linearity: :meth:`~rietx.model.forward.CompiledModel.phase_peaks`' intensity
    over the |F|² it was built from, so it carries whatever the compile applies
    per line — the line weight, Lp at that line's angle, absorption, roughness,
    preferred orientation, multiplicity and the scale.  A Le Bail or Pawley
    compile applies no per-line Lp, which is why the factor is read off a
    Rietveld-mode compile.  ``with_factor=False`` gives each line's columns its
    intensity relative to the first line's instead, which is what a
    free-intensity nuisance phase needs.
    """
    cp = model.phases[ip]
    n_refl = len(cp.reflections)
    bases = model.derivative_bases(values, profile_derivs=False)
    peaks = bases.peaks[ip]
    ref0 = np.asarray(peaks[0][3], dtype=np.float64)
    if with_factor or cp.line_sites is not None:
        cell = _cell(values, ip)
        # each line's own |F|² where the dummy atom's f′ moves between lines
        # (WP-2416), so the ratio stays free of the atoms
        refs = [np.asarray(f2, dtype=np.float64) for f2 in model._line_f2(
            ip, d_spacings(cp.reflections.index, *cell), values, cell)]
        if not with_factor:
            # |F_l|² · (I_0 / |F_0|²): I_l over it holds the per-line terms alone
            per_f2 = np.where(refs[0] > 0, ref0 / np.where(refs[0] > 0, refs[0], 1.0), 0.0)
            refs = [f2 * per_f2 for f2 in refs]
    else:
        refs = [ref0] * len(peaks)
    fac = [np.where(ref > 0, np.asarray(p[3], dtype=np.float64)
                    / np.where(ref > 0, ref, 1.0), 0.0)
           for p, ref in zip(peaks, refs, strict=True)]
    parts: list[tuple[list, list, list]] = [([], [], []) for _ in peaks]
    for il, k, i0, i1, prof, *_ in bases.entries[ip]:
        if fac[il][k] == 0.0:
            continue
        rows, cols, vals = parts[il]
        rows.append(np.arange(i0, i1))
        cols.append(np.full(i1 - i0, k))
        vals.append(np.asarray(prof, dtype=np.float64) * fac[il][k])
    shape = (len(model.tt), n_refl)
    out = []
    for rows, cols, vals in parts:
        if not rows:
            out.append(csr_matrix(shape))
            continue
        om = csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
                        shape=shape)
        om.sum_duplicates()
        out.append(om)
    return out


def _omega(model, ip: int, values: dict, *, with_factor: bool) -> csr_matrix:
    """Ω for phase ``ip`` summed over the emission lines (:func:`omega_lines`)."""
    lines = omega_lines(model, ip, values, with_factor=with_factor)
    om = lines[0]
    for extra in lines[1:]:
        om = om + extra
    return om.tocsr()


def _design(model, values: dict, phase: int, background: str, nuisance: str):
    """(y, w, Ω, X): the target, the weights, the solved phase's columns and
    the nuisance columns (``None`` when there are none), as the module
    docstring defines them; y already has every held term subtracted."""
    if not model.phases[phase].skip_extinction and values.get(f"phases.{phase}.extinction", 0.0) != 0:
        raise ExtractionRefused(
            "nonlinear", "primary extinction is on for the solved phase: its "
            "intensity is not linear in |F|² (hold extinction at 0)")
    y = np.asarray(model.y_obs, dtype=np.float64)
    w = 1.0 / np.asarray(model.sigma, dtype=np.float64) ** 2
    if model.peak_components:
        # declared sharp peaks are nonlinear in position and width: held
        y = y - np.asarray(model.extra_peak_curve(values), dtype=np.float64)
    xcols: list[np.ndarray] = []
    if background == "projected":
        if model.bkg_penalty is not None:
            raise ExtractionRefused(
                "nonlinear", "a penalised (P-spline) background cannot be "
                "projected as free coefficients; pass background='held'")
        design = np.asarray(model.bkg_design, dtype=np.float64)
        coeffs = np.array([values[p] for p in model.bkg_paths], dtype=np.float64)
        # the fixed curve and any humps are held; only the linear block moves
        y = y - (np.asarray(model.background(values), dtype=np.float64)
                 - (coeffs @ design if design.size else 0.0))
        if design.size:
            xcols.append(design.T)
    else:
        y = y - np.asarray(model.background(values), dtype=np.float64)
    others = [j for j in range(len(model.phases)) if j != phase]
    for j in others:
        if nuisance == "scale":
            xcols.append(np.asarray(model.phase_component(j, values),
                                    dtype=np.float64)[:, None])
            continue
        omj = _omega(model, j, values, with_factor=False)
        live = np.flatnonzero(omj.getnnz(axis=0))
        if live.size:
            xcols.append(omj[:, live].toarray())

    om = _omega(model, phase, values, with_factor=True)
    return y, w, om, (np.hstack(xcols) if xcols else None)


def _low_rank_pinv(X: np.ndarray, w: np.ndarray) -> np.ndarray:
    """L with WX·L·Lᵀ·XᵀW the projection term of P, for G = XᵀWX.

    G is equilibrated to unit diagonal before the cut (root ``CLAUDE.md``,
    the normal-matrix rule; :func:`rietx.optimize.statistics.normal_factors`
    is the same construction): with D = diag(G)^(-1/2), L = D·Q·Λ^(-1/2) from
    the eigenpairs of D·G·D above :data:`NUISANCE_RCOND`.  Rescaling a column
    of X leaves the column space and so the projection unchanged, and the cut
    no longer depends on a column's units: an impurity's stored scale, a free
    nuisance coefficient, otherwise sets the cutoff for the background columns
    (#580 review).  A zero column has no direction and is dropped.
    """
    sw = np.sqrt(w)[:, None] * X
    e = column_rescale(sw)             # exact powers of two, far columns only
    if e is not None:
        sw = sw * e
    G = sw.T @ sw
    G = 0.5 * (G + G.T)
    d = np.sqrt(np.diag(G))
    live = d > 0.0
    inv_d = np.where(live, 1.0 / np.where(live, d, 1.0), 0.0)
    lam, Q = lapack.eigh(G * np.outer(inv_d, inv_d))
    keep = lam > NUISANCE_RCOND * max(float(lam[-1]), 0.0)
    if e is not None:
        inv_d = inv_d * e
    return inv_d[:, None] * (Q[:, keep] / np.sqrt(lam[keep]))


def _floor_intensities(M: np.ndarray, b: np.ndarray) -> np.ndarray:
    """I = M⁺b, the minimum-norm intensities of the χ² floor.

    M is scaled to unit diagonal before the rank cut, as in
    :func:`_low_rank_pinv` and for the same reason: its diagonal goes as the
    square of the factor folded into Ω, so on M itself the cut moved with the
    texture.  NAC extracted at a March-Dollase r of 0.15 lost one measurable
    direction, and its floor rose by 2.2e-4 of itself (WP-1997).  The cut is
    :data:`NUISANCE_RCOND`, which clears the rounding of M = M₀ − V·Vᵀ on a
    column the background nearly reproduces (7e-14 at most, with a 5° list).
    The scaled solution is then taken off M's null space, which exact overlap
    leaves, since scaling changes which solution has the least norm.
    """
    d = np.sqrt(np.maximum(np.diag(M), 0.0))
    live = d > 0.0                      # a zero column has no intensity: 0
    inv_d = 1.0 / d[live]
    lam, Q = lapack.eigh(M[np.ix_(live, live)] * np.outer(inv_d, inv_d))
    keep = lam > NUISANCE_RCOND * max(float(lam[-1]), 0.0)
    x = inv_d * (Q[:, keep] @ ((Q[:, keep].T @ (inv_d * b[live])) / lam[keep]))
    if not np.all(keep):
        null = inv_d[:, None] * Q[:, ~keep]
        # unit columns, so this rank decision does not depend on scale either
        null = null / np.linalg.norm(null, axis=0)
        x = x - null @ lapack.lstsq(null, x, rcond=None)[0]
    out = np.zeros(len(b))
    out[live] = x
    return out


def _dummy(species: str):
    from ..schemas.structure import Atom, Parameter

    # a general position with incommensurate coordinates: no reflection the
    # group allows has |F|² = 0 by symmetry, so every column is defined
    return Atom(label="Dummy", species=species, x=Parameter(value=0.1234),
                y=Parameter(value=0.2345), z=Parameter(value=0.3456),
                biso=Parameter(value=0.0))


def blind_structure(structure, phase: int, nuisance: str):
    """A copy of ``structure`` that a solve compiles to read Ω and the factor.

    The solved phase keeps its cell and profile terms and gets one dummy atom
    and scale 1.  Under ``nuisance="pawley"`` every other phase gets a dummy
    atom too (its columns carry line ratios only).  A phase given a dummy loses
    its restraints, which name atoms it no longer has and which the cost does
    not read.  Under ``"scale"`` every other phase keeps its atoms **as
    declared**, and a positive scale: its calculated profile is the impurity's
    column, and nothing here can tell a real structure from a placeholder
    atom (the one Le Bail needs), whose |F|² is then projected as the
    impurity's profile.

    A phase given a dummy is drawn from it, whatever ``intensities`` it
    declares (WP-2321): a held table is zero at a reflection only the margin
    generated, and a Pawley phase's intensities are not |F|² times the factor
    Ω reads.  Under ``"scale"`` an ``"extracted"`` impurity keeps its table,
    which is its profile, and a ``"pawley"`` one is drawn from its atoms.
    """
    s = structure.model_copy(deep=True)
    for j, ph in enumerate(s.phases):
        blind = j == phase or nuisance == "pawley"
        if ph.intensities == "pawley" or (blind and ph.intensities == "extracted"):
            ph = s.phases[j] = ph.model_copy(
                update={"intensities": "structure", "extracted_intensities": None})
        if blind:
            ph.restraints = []
            ph.atoms = [_dummy(ph.atoms[0].species)]
        if j == phase or ph.scale.value <= 0:
            ph.scale.value = 1.0
    return s


@dataclass
class SolveCost:
    """χ²(F) at a frozen profile for one phase: the module docstring's form.

    ``F`` is the vector of |F|² over :attr:`hkl` in the units of
    :func:`~rietx.crystallography.structure_factor.structure_factors_squared`
    (electrons², or fm² for neutrons); the scale returned beside χ² multiplies
    the phase scale of the compile the cost was built from, which is 1.
    """

    hkl: np.ndarray            # (N, 3) the frozen reflection list's representatives
    d: np.ndarray              # (N,) d-spacings at the frozen cell, Å
    multiplicity: np.ndarray   # (N,)
    M0: csr_matrix             # (N, N) ΩᵀWΩ, sparse and banded
    V: np.ndarray              # (N, r): M = M0 − V·Vᵀ
    b: np.ndarray              # (N,)
    c: float
    chi2_floor: float          # c − bᵀM⁺b, the Pawley floor of the same form
    intensities: np.ndarray    # (N,) I_P = M⁺b, per-reflection |F|²·s at the floor, at r₀ only
    n_points: int
    background: Literal["projected", "held"]
    nuisance: Literal["pawley", "scale"]
    n_nuisance: int            # nuisance columns projected out, background included
    records: dict = field(default_factory=dict)
    # -- the solved phase's March-Dollase texture at extraction (WP-2109) -----
    gstar: np.ndarray | None = None        # (3, 3) G* at the frozen cell
    po_axis: np.ndarray | None = None      # (3,) a₀; None: no block at extraction
    po_r: float | None = None              # r₀; None: no block at extraction
    po_factors: np.ndarray | None = None   # (N,) T₀ folded into Ω; None: ≡ 1
    po_orbits: tuple[np.ndarray, np.ndarray, np.ndarray] | None = None
    #                                        (members, seg, counts); None: no group
    sh_texture: bool = False               # a spherical-harmonics block on the phase
    # -- what the pattern was measured with, for pairing with an instrument ----
    neutron: bool | None = None            # None: a cost built by hand states neither
    wavelength: float | None = None        # the primary line's, Å
    # -- where the extraction's reflections overlap (WP-2344) -------------------
    shells: list[DataSupportShell] | None = None  # the extraction's shells; None
    #                                    from from_model, which holds no extraction
    # -- the d the fitted points reach on some line, Å: wider than ``d``'s own
    # ends where the group extinguishes the outermost reflections (#2076) ----
    d_range: tuple[float, float] | None = None   # None: a cost built by hand

    # -- the form -------------------------------------------------------------
    def matvec(self, f: np.ndarray) -> np.ndarray:
        """M·f for a vector (N,) or a stack (R, N), without forming M."""
        f = np.asarray(f, dtype=np.float64)
        ft = f.T
        return (self.M0 @ ft - self.V @ (self.V.T @ ft)).T

    def dense(self) -> np.ndarray:
        """M as a dense array: for checks and one-off solves, never a loop."""
        return self.M0.toarray() - self.V @ self.V.T

    def chi2(self, f2: np.ndarray) -> tuple[float, float]:
        """χ² at the closed-form non-negative scale, and that scale."""
        f2 = np.asarray(f2, dtype=np.float64)
        q = float(f2 @ self.matvec(f2))
        p = float(self.b @ f2)
        if q <= 0.0 or p <= 0.0:
            return float(self.c), 0.0
        s = p / q
        return float(self.c - p * s), s

    def chi2_batch(self, f2: np.ndarray) -> np.ndarray:
        """χ² for a stack (R, N) of |F|² vectors, one per replica."""
        f2 = np.atleast_2d(np.asarray(f2, dtype=np.float64))
        q = np.einsum("rn,rn->r", self.matvec(f2), f2)
        p = f2 @ self.b
        ok = (q > 0) & (p > 0)
        out = np.full(len(f2), float(self.c))
        out[ok] = self.c - p[ok] ** 2 / q[ok]
        return out

    def ratio(self, chi2: float) -> float:
        """χ²/χ²_floor; ∞ when the floor is not positive."""
        return float(chi2 / self.chi2_floor) if self.chi2_floor > 0 else np.inf

    # -- texture at a stated r (WP-2109) ---------------------------------------
    def texture_ratio(self, r: float, axis=None) -> tuple[np.ndarray, np.ndarray]:
        """(D, D′), each (N,): T(axis, r)/T₀ and (∂T/∂r)/T₀ (module docstring).

        ``axis`` (integer hkl) defaults to the extraction's a₀; with no block
        at extraction it must be stated.  ``r`` is always stated: nothing here
        chooses it.  At the extraction's own (a₀, r₀) D is exactly 1, and with
        no block so is D at r = 1 on any axis.  An engine evaluates a stack
        through ``chi2_batch(D * F)``.  Refuses with :class:`TextureRefused`.
        """
        r = float(r)
        if not r >= MARCH_R_MIN:
            raise TextureRefused(
                "r_below_floor", f"March-Dollase r = {r!r} is below MARCH_R_MIN "
                f"({MARCH_R_MIN}), where the factor has its pole")
        if not np.isfinite(r):
            raise ValueError(f"March-Dollase r must be finite, got {r!r}")
        if self.sh_texture:
            raise TextureRefused(
                "texture_block", "the solved phase carries a spherical-harmonics "
                "texture block, folded into Ω; Phase refuses March-Dollase beside "
                "it, so a stated r over it is a model the schema refuses")
        if axis is None:
            if self.po_axis is None:
                raise TextureRefused(
                    "no_axis", "the extraction declared no preferred_orientation "
                    "block, so there is no axis to default to: state one")
            axis = self.po_axis
        if self.po_orbits is None:
            raise TextureRefused(
                "no_group", "the extraction declared no preferred_orientation "
                "block and the cost was built without a group, so it holds no "
                "reflection orbits: build it with from_model(..., group=...)")
        raw = np.asarray(axis)
        if (raw.shape != (3,) or not np.issubdtype(raw.dtype, np.number)
                or not np.all(np.isfinite(raw)) or np.any(raw != np.rint(raw))
                or not raw.any()):
            raise ValueError(f"axis must be three integers, not all zero, got {axis!r}")
        axis = raw.astype(np.int64)
        members, seg, counts = self.po_orbits
        T, dT = march_dollase_and_dr(members, seg, counts, axis, self.gstar, r)
        T, dT = np.asarray(T, dtype=np.float64), np.asarray(dT, dtype=np.float64)
        if self.po_factors is None:
            return T, dT
        return T / self.po_factors, dT / self.po_factors

    def chi2_at_texture(self, f2: np.ndarray, r: float, axis=None
                        ) -> tuple[float, float, float]:
        """(χ², s, ∂χ²/∂r) at a stated March-Dollase r and axis.

        χ² and s are :meth:`chi2` at D·F, so at the extraction's own texture
        they are :meth:`chi2`'s bit for bit; s is the scale at r.  The
        derivative is −2s·(b − s·M·D·F)ᵀ(D′·F), 0 where s = 0.  ``axis`` and
        the refusals are :meth:`texture_ratio`'s.
        """
        D, dD = self.texture_ratio(r, axis)
        f2 = np.asarray(f2, dtype=np.float64)
        g = D * f2
        chi2, s = self.chi2(g)
        if s == 0.0:
            return chi2, s, 0.0
        grad = -2.0 * s * (self.b - s * self.matvec(g))
        return chi2, s, float(grad @ (dD * f2))

    # -- construction ---------------------------------------------------------
    @classmethod
    def from_pawley(cls, refinement, data, *, phase: int = 0,
                    background: Literal["projected", "held"] = "projected",
                    nuisance: Literal["pawley", "scale"] = "pawley") -> SolveCost:
        """Build the cost from a converged Le Bail or Pawley ``refinement``.

        ``data`` is the pattern it was fitted to; the 2θ range is the fit's,
        and a fitted-point count other than the fit's is refused
        (``ValueError``).
        :attr:`shells` is the extraction's
        :attr:`~rietx.schemas.results.DataSupport.shells`: where in d the
        pattern's reflections overlap, at the intensities the fit extracted.
        Every phase is pooled, so on a two-phase extraction the shells count
        the other phase's reflections beside the solved one's.
        Refuses, with :class:`ExtractionRefused`, a magnetic structure, a
        refinement that holds no fit or a Rietveld fit, one whose solver did not
        converge, and one the package calls unusable
        (:attr:`~rietx.schemas.results.RefinementResult.usable`, WP-1902): an
        error-level diagnostic, which today is only ``MODEL_FAR_FROM_DATA``
        at Rwp above :data:`rietx.refine.MODEL_FAR_FROM_DATA_RWP` (0.8).  An
        error-level code added later refuses here with no edit.  That bar is
        the package's measured
        line between a bad fit and no fit of this model (WP-1028 §(c): Rwp = 1
        is y_calc ≡ 0, the zero-scale attractor converges at 0.99999, and the
        failures above it exceed it by orders of magnitude; a Le Bail fit of
        NAC with its cell 3 % off converges at Rwp ≈ 29).  It refuses a
        non-extraction; it is not a quality bar, and a tighter one needs a
        measurement on public data.
        """
        from ..model.forward import WINDOW_AREA_TOL, compile_model
        from ..params.vector import ParameterTable

        instrument = refinement.fitted_instrument
        # the dummy-atom compile drops every moment, so ask the fitted one
        _refuse_magnetic_model(compile_model(
            refinement.fitted_structure, instrument, data, mode="rietveld",
            two_theta_limits=refinement._two_theta_limits,
            window_area_tol=WINDOW_AREA_TOL))
        result = getattr(refinement, "result_", None)
        if result is None:
            raise ExtractionRefused(
                "not_an_extraction", "SolveCost.from_pawley needs a Le Bail or "
                "Pawley fit, got no fit: a solve cost is built at free intensities")
        if result.mode not in ("lebail", "pawley"):
            raise ExtractionRefused(
                "rietveld", f"SolveCost.from_pawley needs a Le Bail or Pawley fit, "
                f"got a {result.mode!r} fit: its profile was refined with the "
                "intensities tied to a structure, not extracted")
        if result.status != "converged":
            raise ExtractionRefused(
                "unconverged", f"the extraction's solver stopped with status "
                f"{result.status!r}, not 'converged'; refit before solving")
        rwp = float(result.statistics.rwp)
        if not result.usable:
            errors = ", ".join(sorted({dg.code for dg in result.diagnostics
                                       if dg.level == "error"}))
            raise ExtractionRefused(
                "poor", f"the extraction carries {errors} at Rwp {rwp:.3g}, so "
                "the package calls it unusable (RefinementResult.usable): it is "
                "not a fit of this pattern")
        structure = blind_structure(refinement.fitted_structure, phase, nuisance)
        # at the declared stages' windows, never a closing stage's (WP-2002):
        # those keep M0 banded, and at 1e-3 NAC's grew a third denser, so the
        # floor is this model's and can sit above the extraction's own χ²
        model = compile_model(structure, instrument, data, mode="rietveld",
                              two_theta_limits=refinement._two_theta_limits,
                              window_area_tol=WINDOW_AREA_TOL)
        if len(model.tt) != result.statistics.n_points:
            raise ValueError(
                f"data gives {len(model.tt)} fitted points where the extraction "
                f"fitted {result.statistics.n_points}: pass the pattern the "
                "refinement was fitted to, with its excluded regions")
        table = ParameterTable(structure, instrument)
        solved = structure.phases[phase]
        cost = cls.from_model(model, table.decode(table.x0()), phase=phase,
                              background=background, nuisance=nuisance,
                              group=resolve_group(solved.space_group,
                                                  solved.symmetry_operations))
        cost.records["extraction"] = {"mode": result.mode, "status": result.status,
                                      "rwp": rwp}
        # the extraction's own shells, read and never recomputed: the cost's
        # compile carries dummy-atom intensities, and the fraction is a
        # comparison of intensities (WP-2344)
        # copied, so an edit to the cost's table cannot reach the result's
        support = result.data_support
        cost.shells = (None if support is None or support.shells is None
                       else [s.model_copy() for s in support.shells])
        return cost

    @classmethod
    def from_model(cls, model, values: dict, *, phase: int = 0,
                   background: Literal["projected", "held"] = "projected",
                   nuisance: Literal["pawley", "scale"] = "pawley",
                   group=None) -> SolveCost:
        """Build from a **Rietveld-mode** compiled ``model`` at frozen ``values``.

        The lower rung of :meth:`from_pawley`, which compiles the model; this
        one reads whatever structure the model holds, since the per-hkl factor
        intensity/|F|² does not depend on it **where that |F|² is nonzero**.  So
        the structure must give every reflection in the fitted range nonzero
        intensity: compile :func:`blind_structure` for one that does.  Refuses by
        name, with :class:`ExtractionRefused`, satellites in the fitted range;
        under ``"pawley"``, a nuisance reflection only a line other than line 0
        reaches; and an in-range reflection the compiled atoms give zero
        intensity, on the solved phase or a ``"pawley"`` nuisance phase (the
        module docstring's last three refusals).

        The solved phase's March-Dollase a₀, r₀ and T₀ are kept, with its
        orbits, for :meth:`texture_ratio`.  Where the phase declares the block
        the orbits are the compile's own; where it does not, they come from
        ``group`` (what :func:`~rietx.crystallography.symmetry.resolve_group`
        returns for the solved phase), since neither the compile nor ``values``
        holds one.  Without either, the cost is built and an evaluation at a
        stated r is refused.
        """
        if model.mode != "rietveld":
            raise ValueError(
                f"SolveCost.from_model needs a Rietveld-mode compiled model (got "
                f"{model.mode!r}): the per-hkl factor is read as intensity/|F|²")
        if background not in ("projected", "held"):
            raise ValueError(f"background must be 'projected' or 'held', got {background!r}")
        if nuisance not in ("pawley", "scale"):
            raise ValueError(f"nuisance must be 'pawley' or 'scale', got {nuisance!r}")
        _refuse_magnetic_model(model)
        _refuse_silent_absence(model, values, phase, nuisance)
        _refuse_empty_columns(model, values, phase, nuisance)
        y, w, om, X = _design(model, values, phase, background, nuisance)
        wom = om.multiply(w[:, None]).tocsr()                 # WΩ
        M0 = (om.T @ wom).tocsr()
        M0 = (0.5 * (M0 + M0.T)).tocsr()
        b = np.asarray(wom.T @ y).ravel()
        c = float(y @ (w * y))
        n_x = 0
        V = np.zeros((len(b), 0))
        if X is not None:
            n_x = X.shape[1]
            wx = w[:, None] * X
            L = _low_rank_pinv(X, w)                          # L·Lᵀ = (XᵀWX)⁺, equilibrated
            yx = L.T @ (wx.T @ y)
            V = np.asarray(wom.T @ X) @ L                     # ΩᵀWX·L
            b = b - V @ yx
            c = c - float(yx @ yx)
        ip_sol = _floor_intensities(M0.toarray() - V @ V.T, b)  # once, for the floor
        cp = model.phases[phase]
        cell = _cell(values, phase)
        gstar = np.asarray(reciprocal_metric_tensor(*cell), dtype=np.float64)
        po_axis = po_r = po_factors = orbits = None
        if cp.po_axis is not None:
            # the compile's own frozen layout, axis and r: T₀ is the factor
            # phase_peaks folded into Ω, by the same call at the same G*
            orbits = (cp.po_members, cp.po_seg, cp.po_counts)
            po_axis = np.array(cp.po_axis, dtype=np.int64)
            po_r = float(values[f"phases.{phase}.preferred_orientation.r"])
            po_factors = np.asarray(march_dollase_and_dr(*orbits, po_axis, gstar, po_r)[0],
                                    dtype=np.float64)
        elif group is not None:
            orbits = orbit_layout(reflection_orbits(group, cp.reflections.index))
        return cls(
            hkl=np.asarray(cp.reflections.index, dtype=np.int64),
            d=np.asarray(d_spacings(cp.reflections.index, *cell), dtype=np.float64),
            multiplicity=np.asarray(cp.reflections.multiplicity, dtype=np.float64),
            M0=M0, V=V, b=b, c=c, chi2_floor=float(c - b @ ip_sol), intensities=ip_sol,
            n_points=len(y), background=background, nuisance=nuisance, n_nuisance=n_x,
            records={"nnz_omega": int(om.nnz), "nnz_M0": int(M0.nnz),
                     "rank_V": int(V.shape[1]), "n_reflections": int(len(b))},
            gstar=gstar, po_axis=po_axis, po_r=po_r, po_factors=po_factors,
            po_orbits=orbits, sh_texture=cp.tex_basis is not None,
            neutron=cp.sites.b_coh is not None, wavelength=float(model.wavelength),
            d_range=_fitted_d_range(model, values))
