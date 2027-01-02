"""The Rietveld forward model.

Assembles

    y_calc(2θ_i) = y_bkg(2θ_i)
                 + Σ_p Σ_l Σ_k I_{pk} · w_l · Ω_lk(2θ_i)

where the sums run over phases p, source emission lines l (Kα1/Kα2 …, each
diffracting at its own Bragg angle so the splitting grows with tanθ) and
reflections k.  For **Rietveld mode** the integrated reflection intensity is

    I_{pk} = S_p · m_{pk} · |F_{pk}|² · Lp(2θ_{lk})            (Rietveld 1969)

(|F|² depends only on sinθ/λ = 1/2d and is shared across lines; Lp is
evaluated per line) and for **Le Bail mode** I_{pk} are empirical per-hkl
values updated between least-squares cycles by observed-intensity
partitioning summed over lines (Le Bail, Duroy & Fourquet, 1988, Mater. Res.
Bull. 23, 447).  Ω_lk is the unit-area TCHZ pseudo-Voigt
(profiles.pseudovoigt), optionally smeared by the Finger-Cox-Jephcoat
axial-divergence aberration (profiles.fcj) into a fixed-node quadrature sum
of images that still integrates to exactly 1.

Peak positions:  2θ_lk = 2θ_Bragg(d_k, λ_l) + zero
                       [+ displacement/transparency shifts, Bragg-Brentano]

Differentiability invariants honoured here (see docs/DESIGN.md):
* the reflection list is frozen in the compiled model (regenerate between
  stages);
* each (line, reflection) pair is evaluated only inside a *frozen*
  point-index window, chosen wide enough at compile time (incl. the FCJ
  smear extent) that the profile is ≈ 0 at the edges;
* FCJ quadrature node counts are frozen per stage; node positions follow
  the refined parameters smoothly.
"""

from __future__ import annotations

import functools
import math
from collections.abc import Callable
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field, replace
from typing import ClassVar

import numpy as np
import scipy.linalg as sla
import scipy.sparse as sp

from .. import _atom_paths
from ..backend import get_backend
from ..background.models import (
    bspline_design_matrix,
    chebyshev_design_matrix,
    hump_curve,
    interpolate_fixed,
    manual_design_matrix,
    pspline_penalty_scale,
    second_difference_matrix,
)
from ..crystallography.adp import U_NAMES, reciprocal_axis_lengths
from ..crystallography.cif import species_spelling_hint
from ..crystallography.dispersion import (
    resolve as resolve_dispersion,
)
from ..crystallography.dispersion import (
    resolve_lines as resolve_line_dispersion,
)
from ..crystallography.lattice import (
    cell_volume,
    d_spacings,
    reciprocal_metric_tensor,
    two_theta_deg,
)
from ..crystallography.magnetic.scattering import (
    MAGNETIC_SOURCE_KINDS,
    NON_MAGNETIC_SOURCE_KINDS,
    MagneticSites,
    anti_centring_absences,
    check_form_factor_range,
    compile_magnetic_sites,
    d_magnetic_f2_d_dofs,
    magnetic_f2,
    magnetic_f2_angle_block,
    magnetic_family_rows,
    magnetic_reflections,
    merge_magnetic,
)
from ..crystallography.neutron import b_coh as neutron_b_coh
from ..crystallography.neutron import (
    normalize_species as neutron_normalize_species,
)
from ..crystallography.satellites import (
    merge_satellites,
    parent_margin,
    satellite_reflections,
    satellite_rows,
)
from ..crystallography.scattering import normalize_species
from ..crystallography.spherical_harmonics import (
    TextureBasis,
    reflection_directions,
    sphere_points,
    texture_basis,
)
from ..crystallography.stephens import S_NAMES, monomial_matrix, strain_width_deg
from ..crystallography.structure_factor import (
    PhaseSites,
    compile_phase_sites,
    d_f2_d_sites,
    structure_factors_squared,
    structure_factors_squared_columns,
    structure_factors_squared_lines,
)
from ..crystallography.symmetry import (
    D_RANGE_SLACK,
    ReflectionSet,
    _laue_rotations,
    _refuse_large_range,
    as_group,
    generate_reflections,
    lattice_coincidences,
    reflection_orbits,
    resolve_group,
)
from ..optimize import lapack
from ..optimize.statistics import measured_mask
from ..schemas.common import Mode, phase_modes
from ..schemas.instrument import (
    CAPILLARY_OFFSETS,
    HUMP_FIELDS,
    NEUTRON_SOURCE_KINDS,
    PEAK_FIELDS,
    BackgroundChebyshev,
    BackgroundFixedPlusChebyshev,
    BackgroundManual,
    BackgroundPSpline,
    Instrument,
)
from ..schemas.pattern import PatternData, SigmaRule, is_tof_model, require_two_theta

# PHASE_SUPPORT_SIGMA is re-exported beside the screen it is read against
# (``phase_support``); the plan carries the number since WP-2002 B1, so it is
# defined beside the mirror
from ..schemas.plan import (
    CLOSING_WINDOW_TOL,
    PHASE_SUPPORT_SIGMA,  # noqa: F401
)
from ..schemas.project import check_interval
from ..schemas.structure import (
    BANK_SIZE_UNITS,
    MOMENT_MODEL_FIELDS,
    SCAN_SIZE_UNITS,
    Phase,
    Structure,
    refuse_moment_model_with_k,
)
from . import compiled
from .absorption import (
    cylinder_absorption,
    flat_plate_reflection_absorption,
    flat_plate_transmission_absorption,
)
from .components import COMPONENT_AGGREGATE, EXTRA_TICK_KEY
from .corrections import (
    capillary_displacement_shift_deg,
    displacement_shift_deg,
    lorentz_polarization,
    surface_roughness_pitschke,
    surface_roughness_suortti,
    transparency_shift_deg,
)
from .divergence_slit import automatic_slit_intensity
from .extinction import sabine_extinction, sabine_extinction_and_dx
from .origin import CompiledOrigin, origin_residual
from .peak_equations import (
    WIDTH_TARGETS,
    CompiledPeakEquation,
    PhasePeakEquations,
    check_orbits,
    compile_equation,
    compile_frame,
    evaluate_angle,
)
from .peak_equations import evaluate as evaluate_peak_equation
from .peak_equations import gradient as peak_equation_gradient
from .preferred_orientation import (
    TEXTURE_SAMPLE_PSI_DEG,
    TEXTURE_SPHERE_SAMPLES,
    march_dollase_and_dr,
    march_dollase_factors,
    march_flat_at_one,
    orbit_layout,
    refuse_unstated_texture,
    sphere_minimum,
    texture_factors,
    texture_index,
    texture_term_weights,
)
from .profiles.box import box_width, pv_box, pv_box_basis, pv_box_derivs
from .profiles.caglioti import _MIN_GAMMA_G2, gaussian_fwhm, lorentzian_fwhm
from .profiles.fcj import (
    fcj_extent_deg,
    fcj_live,
    fcj_node_count,
    fcj_node_counts,
    fcj_offsets_weights,
    fcj_offsets_weights_batch,
)
from .profiles.pseudovoigt import (
    pseudo_voigt,
    pseudo_voigt_basis,
    pseudo_voigt_derivs,
    tch_gamma_eta,
    tch_gamma_eta_partials,
)
from .profiles.tail import pv_tail, pv_tail_basis, pv_tail_derivs, tailed_fwhm
from .profiles.voigt import (
    GAUSS_FWHM_TO_SIGMA,
    fwhm_to_voigt_params,
    voigt,
    voigt_basis,
    voigt_derivs,
    voigt_fwhm,
)
from .restraints import (
    CompiledRestraints,
    resolve_phase_restraints,
    resolve_structure_restraints,
    restraint_residual,
)

#: Evaluation windows extend ±(k(η)·Γ_est + WINDOW_MIN_DEG + FCJ extent),
#: where k(η) is the smallest half-width in FWHM units at which the
#: **discarded area** of the unit-area pseudo-Voigt stays at or below this
#: tolerance (WP-1112; :func:`window_fwhm_mult` has the closed forms).  Area,
#: not height, is the criterion because reflection intensities are areas: a
#: pseudo-Voigt cut at ±k·FWHM discards ≈ η/(π·k) of its integral — the
#: two-sided Lorentzian CDF tail — so the pre-1112 fixed ±30 FWHM carried an
#: η-dependent intensity bias it never stated (≈ 0.64 % at η = 0.6, ≈ 1.1 %
#: at η = 1) while spending ~70× FWHM on near-Gaussian lab peaks whose tail
#: dies at ±2.  The tolerance was **chosen by measurement**, not principle
#: (WP-1112's task-4 record has the sweep): the Lorentzian tail makes small
#: tolerances expensive — 1e-3 grows every lab window (k(0.6) ≈ 190) and
#: even 5e-3 reproduces the old widths (k(0.5) ≈ 32) — while on the IUCr
#: QPA round-robin the *answers* are flat in the tolerance: from 5e-3 to
#: 5e-2 the weighed-truth deviations moved < 0.3 wt % (the fits' own
#: systematics dominate at ~0.6/2.9 wt %, bands ±2/±6) as the protocol
#: fits ran 1.9-2.4× faster.  2e-2 is the knee: k(0.6) ≈ 9.5, k(1) ≈ 16,
#: k(0) ≈ 1.05, cpd-1a/cpd-2 1.9×/1.8× faster than the shipped ±30 FWHM at
#: fractions within 0.25 wt % of it, and the discarded area is a stated
#: bound instead of an accident of the margin (the old default's own bias
#: was ≈ 0.64 % at η = 0.6, unstated).  Rwp rises in the third digit as the
#: truncated tail residue becomes visible — Rwp is an identity check here,
#: not the metric.
#:
#: Since WP-2002 it is the **declared stages'** fraction, and since WP-2222
#: also a default fit's answer, which has no closing stage unless it frees a
#: magnetic width.  A stage run by hand and ``evaluate`` before a fit use it
#: too.  A closing stage, and every compile that does not say otherwise, uses
#: ``schemas.plan.CLOSING_WINDOW_TOL``: a ``predict`` on a grid before any
#: fit, a synthetic pattern.  After a fit, ``predict`` on a grid compiles
#: at the last stage's fraction (WP-2235).  The plan runner asks for this
#: one by name, through :func:`recorded_window_tol`.
WINDOW_AREA_TOL = 2e-2
#: Absolute slack added to every half-width: windows are frozen per stage,
#: so a peak must stay inside its window while zero-shift, displacement and
#: the cell move it during the stage.  It was chosen as movement headroom
#: (a cold fit's zero error is instrument-scale, ~0.1°), and it is tail room
#: as well, which the next paragraph's answer stage depends on.
#:
#: Since WP-2317 (R7) it is the slack of every compile but the stage compile
#: of a stage that a later stage of its plan refits (``compile_model``'s
#: ``movement_slack``), and the **ceiling** of the slack that stage sizes from
#: what it frees (:data:`WINDOW_MOVE_FWHM`), so no stage computes more points
#: than before.  Its tail room is load-bearing on the stage whose answer is
#: the result: sized from the frees there, a series' cell esds doubled.
WINDOW_MIN_DEG = 0.3
#: How far a stage may move a peak inside its frozen window, in multiples of
#: that peak's own FWHM, for each position family the stage can move (WP-2317
#: R7, ruled 2026-11-27).  A family is zero shift, specimen displacement,
#: transparency, each capillary offset, and the strain a free cell or a free
#: wavelength carries.  Each family's 2θ shape is the physics' (1 for the
#: zero, cos θ for displacement, sin 2θ for transparency and the along-beam
#: offset, cos 2θ for the across-beam one, tan θ for Δd/d), scaled so that the
#: reflection in range it moves most gets the whole allowance; a stage's slack
#: at a reflection is the sum over the families it moves, capped at
#: :data:`WINDOW_MIN_DEG`.  A stage moving none gets half the local point
#: step and nothing more (:func:`movement_slack_deg`), since nothing in it can
#: move a peak.
#:
#: The bound on a stage's movement is not this number but the re-solve the
#: staged runner makes, once, when a stage ends past its window tolerance
#: (``StageResult.window_refit_loss``): the allowance only sets how often that
#: re-solve is paid.  Where a Rietveld walk that outgrew it fits no better,
#: the re-solve starts over on :data:`WINDOW_MIN_DEG`: from a cell about 2 % off,
#: peaks must widen until they overlap the real ones, past any modest
#: allowance.  It sizes only a stage that a later stage refits, since
#: the answer stage's tail room is in the esds a result reports.  3 covers the movements measured on the four acceptance
#: protocols with room: 1.17 FWHM at most from their own starts and 2.43 from a
#: zero 0.1° off (cpd-1a, the ``zero_disp`` stage).  A cell 0.3 % off moves
#: peaks 6-21 FWHM in a stage, past any modest allowance and past the old
#: 0.3° too (1.15° on SRM 660c); the refit and the next stage's recompile
#: carry that case.  *(Chosen: WP-2317, 2026-11-27 — the measured movements,
#: with the refit as the bound.)*
WINDOW_MOVE_FWHM = 3.0

#: The 2θ shape of each position family's shift, as a function of θ in
#: radians (``corrections``' formulas, the scale dropped): what
#: :data:`WINDOW_MOVE_FWHM` is spread over.  The monochromator box's two
#: coefficients (WP-2324) are families too: a box widening by Δb moves each
#: edge of its line Δb/2, by 1 for box_a and tan θ for box_b, so a stage
#: freeing one is sized as one more family by the same rule and cap.
_MOVE_SHAPES = {
    "zero": lambda th: np.ones_like(th),
    "displacement": np.cos,
    "transparency": lambda th: np.sin(2.0 * th),
    "capillary_along": lambda th: np.sin(2.0 * th),
    "capillary_across": lambda th: np.cos(2.0 * th),
    "strain": np.tan,
    "box_a": lambda th: np.ones_like(th),
    "box_b": np.tan,
}


def moving_position_families(moving_paths: set[str] | None, ip: int,
                             geometry_kind: str) -> tuple[str, ...] | None:
    """The position families a stage can move for phase ``ip`` (WP-2317 R7).

    ``None`` where no claim is made (``moving_paths is None``), which sizes
    the uniform :data:`WINDOW_MIN_DEG`.  Read off ``moving_paths``, so a tie
    or a variable driving a cell counts as the cell (root ``CLAUDE.md``: "can
    this parameter move?" is ``moving_paths``).
    """
    if moving_paths is None:
        return None
    if any(p.startswith(f"phases.{ip}.modulation.") for p in moving_paths):
        # a modulation's q moves each satellite by its own order and direction
        # (WP-2420), a shape no family below has, so no claim is made
        return None
    out = []
    if "instrument.zero_shift" in moving_paths:
        out.append("zero")
    if geometry_kind == "bragg_brentano":
        if "instrument.geometry.sample_displacement" in moving_paths:
            out.append("displacement")
        if "instrument.geometry.sample_transparency" in moving_paths:
            out.append("transparency")
    elif geometry_kind == "debye_scherrer":
        if f"instrument.geometry.{CAPILLARY_OFFSETS[0]}" in moving_paths:
            out.append("capillary_along")
        if f"instrument.geometry.{CAPILLARY_OFFSETS[1]}" in moving_paths:
            out.append("capillary_across")
    # the wavelength's spelling has one authority, ``params.vector``'s, which
    # imports from this package's neighbours, hence the late import
    from ..params.vector import _is_wavelength
    cell = f"phases.{ip}.cell."
    if any(p.startswith(cell) or _is_wavelength(p) for p in moving_paths):
        out.append("strain")
    for name in ("box_a", "box_b"):
        if f"instrument.profile.{name}" in moving_paths:
            out.append(name)
    return tuple(out)


def window_slack_shape(families: tuple[str, ...], theta_deg: np.ndarray,
                       in_range: np.ndarray) -> np.ndarray:
    """Σ over ``families`` of each one's 2θ shape at every reflection, each
    scaled to 1 at the reflection in range it moves most (``in_range``; every
    finite one where none is).  Times :data:`WINDOW_MOVE_FWHM` and the
    reflection's FWHM it is the stage's movement slack (WP-2317 R7)."""
    th = np.radians(np.asarray(theta_deg, dtype=np.float64))
    total = np.zeros_like(th)
    for fam in families:
        s = np.nan_to_num(np.abs(_MOVE_SHAPES[fam](th)), nan=0.0, posinf=0.0)
        ref = s[in_range] if in_range.any() else s
        top = float(ref.max()) if ref.size else 0.0
        if top > 0.0:
            total = total + s / top
    return total


def movement_slack_deg(shape: np.ndarray, gamma: np.ndarray,
                       half_step: np.ndarray) -> np.ndarray:
    """The movement slack a stage's rule gives each window, in degrees.

    ``half_step`` (:func:`grid_half_step`) is added under the cap because a
    window takes the points within ±half of the peak, so the cells it draws
    can stop up to half a step short of ±half.  Without it a stage moving
    nothing drops up to 2.02 % of a peak's area against
    :data:`WINDOW_AREA_TOL`'s 2 % (FAP and NAC ``scale_bkg``, measured
    2026-11-27); the old uniform slack hid that.
    """
    return np.minimum(WINDOW_MIN_DEG, WINDOW_MOVE_FWHM * gamma * shape + half_step)


def grid_half_step(tt: np.ndarray, pos: np.ndarray) -> np.ndarray:
    """Half the grid's point step at each peak position, interpolated
    between the steps and clamped at the grid's ends."""
    tt = np.asarray(tt, dtype=np.float64)
    pos = np.asarray(pos, dtype=np.float64)
    if tt.size < 2:
        return np.zeros_like(pos)
    p = np.where(np.isfinite(pos), pos, tt[0])
    return 0.5 * np.interp(p, tt[1:], np.diff(tt))

def recorded_window_tol(tol: float | None) -> float:
    """A stage's window fraction as a record or a plan states it, for a compile.

    ``None`` in ``StageResult.window_area_tol``, ``NodeAction.window_area_tol``
    and ``RefinementPlan.stage_window_tols()`` is a declared stage, which ran
    at :data:`WINDOW_AREA_TOL`.  Every history written before WP-2002 says
    ``None`` and ran there.  :func:`compile_model`'s own ``None`` is the
    closing stage's fraction instead, so a caller rebuilding a stage from its
    record passes the value through here first.  Read at call time, so a
    patched ``WINDOW_AREA_TOL`` reaches every declared stage.
    """
    return WINDOW_AREA_TOL if tol is None else tol


#: 2·√(ln 2) — the Gaussian tail argument: a unit-area Gaussian of FWHM Γ
#: has σ = Γ/(2√(2 ln 2)), so the area outside ±k·Γ is erfc(2√(ln 2)·k)
_GAUSS_TAIL_C = 2.0 * np.sqrt(np.log(2.0))


def window_fwhm_mult(eta: np.ndarray, tol: float | None = None) -> np.ndarray:
    """k(η): FWHM multiples holding all but ``tol`` of the area.

    ``tol`` defaults to ``WINDOW_AREA_TOL``; a plan's closing stage passes its
    own (``RefinementPlan.closing_window_tol``).

    The two-sided discarded area of the unit pseudo-Voigt outside ±k·Γ is

        D(k) = η·(2/π)·arctan(1/(2k)) + (1−η)·erfc(2√(ln 2)·k)

    (Lorentzian CDF tail + Gaussian tail; both components share the FWHM Γ
    by the TCHZ construction).  D is monotone in k, so k is solved by
    vectorised bisection to machine-level precision; the Lorentzian term
    dominates for any η ≳ tol, giving k ≈ η/(π·tol) — the fat tail is the
    price of a Lorentzian mix and is why the criterion must know η.

    ``tol`` defaults to :data:`WINDOW_AREA_TOL`, the constant-wavelength arm's
    tolerance, so nothing about that arm changes.  It is an argument because
    the flight-time arm needs a **different** number and needs it for a
    measured reason — see ``forward_tof.TOF_WINDOW_AREA_TOL``.  D is the
    *two-sided* discard, so a caller wanting a per-side fraction f passes 2f.
    """
    from scipy.special import erfc

    eta = np.clip(np.asarray(eta, dtype=np.float64), 0.0, 1.0)
    tol = WINDOW_AREA_TOL if tol is None else tol

    def discard(k):
        with np.errstate(divide="ignore"):
            lor = np.where(k > 0.0, np.arctan(1.0 / np.maximum(2.0 * k, 1e-300)),
                           np.pi / 2.0)
        return eta * (2.0 / np.pi) * lor + (1.0 - eta) * erfc(_GAUSS_TAIL_C * k)

    lo = np.zeros_like(eta)
    hi = np.full_like(eta, 1.0 / (np.pi * tol) + 3.0)
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        too_wide = discard(mid) <= tol
        hi = np.where(too_wide, mid, hi)
        lo = np.where(too_wide, lo, mid)
    return hi


@functools.lru_cache(maxsize=16)
def _fwhm_mult_table(tol: float) -> tuple[np.ndarray, np.ndarray]:
    # a uniform grid for η near 1, a geometric one for the knee at η ~ tol,
    # where k turns from the Gaussian value to η/(π·tol) (WP-2051)
    eta = np.unique(np.concatenate([np.linspace(0.0, 1.0, 4097),
                                    np.geomspace(1e-9, 1.0, 4096)]))
    k = window_fwhm_mult(eta, tol)
    eta.flags.writeable = k.flags.writeable = False
    return eta, k


def window_fwhm_mult_interp(eta: np.ndarray, tol: float | None = None) -> np.ndarray:
    """:func:`window_fwhm_mult` read off a table built once per ``tol``.

    For :func:`window_sizing` (:func:`rewindow`), which sizes at every call it
    gets and spent 70-88 % of its time in the bisection: 60 steps of a few
    numpy calls each, so ~0.36 ms per phase and emission line whatever the
    reflection count (WP-2051).  Linear interpolation on the table's 8192
    nodes is within 1.2e-5 of the bisection's k, relative, at tolerances
    0.02, 1e-3 and 5e-5 (40 000 η, measured 2026-10-25).  ``compile_model``
    keeps the bisection, so no compiled window moves.  ``np.interp`` holds
    the end values outside [0, 1], which is the bisection's clip.
    """
    tol = WINDOW_AREA_TOL if tol is None else tol
    grid, k = _fwhm_mult_table(float(tol))
    return np.interp(np.asarray(eta, dtype=np.float64), grid, k)


#: quadrature nodes are sized as if the axial S/L, H/L were at least this
#: large.  Applied **by value** whenever either is positive, so that
#: ``predict()`` at given values does not depend on which parameters are free
#: (#774); and, for the optimiser, when either is about to be *refined* from
#: zero, so the finite-difference Jacobian sees a live parameter instead of a
#: frozen zero-node profile.  It is not where a lifted ratio starts: that is
#: :data:`AXIAL_SL_START` / :data:`AXIAL_HL_START`, kept apart so that a
#: change to this floor cannot move a start (WP-1955, the review of #1372).
AXIAL_SIZING_FLOOR = 0.02

#: Where a stage starts S/L, and H/L, when it frees one sitting on zero, at
#: most (:func:`axial_lift_start`, WP-1955; :func:`axial_start_scale` lowers
#: both, WP-2012).  Two numbers and not one, because the
#: pattern is symmetric in the pair: at S/L = H/L the two columns are
#: identical and a step keeps them equal, so a fit started on that line can
#: stop on it, 0.005 to 0.017 from the truth, with an esd that excludes the
#: truth (the review of #1372, synthetic rutile at lab counts).  No code needs
#: either to equal :data:`AXIAL_SIZING_FLOOR`; ``compile_model`` reads
#: ``max(value, AXIAL_SIZING_FLOOR)``.
AXIAL_SL_START = 0.02
AXIAL_HL_START = 0.01

#: The longest tail a lifted pair may start with, in FWHM of the peaks that
#: show it (:func:`axial_start_scale`, WP-2012).  Past it the two numbers above
#: shrink together.  One FWHM is a tail as long as its peak is wide.
AXIAL_START_TAIL_FWHM = 1.0

#: Step of the forward second-order difference that gives a node's derivative
#: with respect to an aperture (:func:`_aperture_node_derivs`).
AXIAL_NODE_STEP = 3e-6

#: The two FCJ axial ratios, S/L and H/L.
AXIAL_PATHS = ("instrument.geometry.axial_sl", "instrument.geometry.axial_hl")


def apertures_to_lift(freed: list[str]) -> list[str]:
    """The paths in ``freed`` that are an FCJ axial ratio, the rows a stage
    may lift when they sit on zero (WP-1955), S/L's before H/L's.

    A path may carry a joint scope (``pattern.{h}.``).  The runner's
    ``seed_floored`` then writes only a row on its floor: a row whose value
    equals its lower bound is moved (a typed 0 and a value = min = 0.005 alike),
    and one above its bound is not.

    Why a lift.  The FCJ profile is quadratic in an aperture at zero, so the
    exact column there is nearly zero: 0.047 against a largest of 1.8e6 with
    the other aperture live, and smaller still with both at zero.
    Gauss-Newton sees no way off the bound, and a step taken from it is tens
    to thousands of units long.  Measured on this branch (WP-1955's handover
    entry), **on the route that frees both ratios, which no shipped plan takes
    since WP-2012**: #1075's repro 1 ends ``converged`` at S/L = H/L = 0 and
    Rwp 0.0834, lifted at 0.0453 beside TRF's 0.0454.  On the shipped
    ``lab_bragg_brentano`` route (S/L alone) it goes from S/L 0.00008 ± 1.29,
    Rwp 0.0831, to 0.04531 ± 0.00018, Rwp 0.0630 (the review of #1372).
    WP-2003 X17's warm CPD 1c collapses to Rwp 10.7, lifted converges at
    0.10881 in 43 evaluations against the independent fit's 0.10901; and the
    calibrate guide's second calibration stays on zero.  The review moved the
    start alone over 0.001 to 0.05 on that one pattern (S/L alone, H/L held at
    0) and every start returned the same answer: it is leaving zero that
    cures the stall, not the value left to.  From the lift the fit can still
    walk back to zero: CPD 1b does, ending on its floor.
    """
    return sorted((p for p in freed
                   if (p.split(".", 2)[2] if p.startswith("pattern.") else p)
                   in AXIAL_PATHS),
                  key=lambda p: p.endswith("axial_hl"))


def axial_partner(path: str) -> str:
    """The other FCJ axial ratio of ``path``'s own instrument or pattern."""
    scope, name = path.rsplit(".", 1)
    sl_name, hl_name = (p.rsplit(".", 1)[1] for p in AXIAL_PATHS)
    return f"{scope}.{hl_name if name == sl_name else sl_name}"


def axial_start_scale(model: CompiledModel, values: dict[str, float]) -> float:
    """What a stage multiplies :data:`AXIAL_SL_START` and :data:`AXIAL_HL_START`
    by, so the pair's tail starts no longer than :data:`AXIAL_START_TAIL_FWHM`
    (WP-2012).

    The FCJ profile reaches a = S/L + H/L below a peak by about
    (a²/2)·cot 2θ radians (Finger, Cox & Jephcoat, 1994, J. Appl. Cryst. 27,
    892, from cos 2φ = cos 2θ·√(1 + a²)).  At the two starts' a of 0.03, that
    is 0.8 FWHM at a laboratory LaB6's first line and over 20 at 2° 2θ on a
    0.17 Å scan.  In FWHM the tail is a²·g, g = |cot 2θ|/(2Γ).

    Many peaks show it and one a serves them all, so g is averaged, each
    reflection weighted by what the data see of its response to a²: (z·g)²,
    with z its contribution ‖y/σ‖ (:meth:`CompiledModel.reflection_support`).
    A strong low-angle line then sets the start, and a line too weak to see
    does not.  The two starts' sum is what is sized, and a tied pair's sum is
    the same.  ``model`` is a compile of the pattern and ``values`` the state
    the stage found.  Capped at 1, and 1 where nothing is seen.
    """
    weight = moment = 0.0
    for ip in range(len(model.phases)):
        support = model.reflection_support(ip, values)
        for z, (pos, w1, w2, _) in zip(support, model.phase_peaks(ip, values),
                                       strict=True):
            fwhm = np.radians(np.asarray(model.peak_gamma_eta(w1, w2)[0]))
            seen = (z > 0.0) & np.isfinite(pos) & (fwhm > 0.0)
            g = 0.5 * np.abs(1.0 / np.tan(np.radians(pos[seen]))) / fwhm[seen]
            w = (z[seen] * g) ** 2
            weight += float(w.sum())
            moment += float((w * g).sum())
    if not moment > 0.0:
        return 1.0
    reach = np.sqrt(AXIAL_START_TAIL_FWHM * weight / moment)
    return min(1.0, float(reach) / (AXIAL_SL_START + AXIAL_HL_START))


def axial_lift_start(path: str, table, scale: float = 1.0) -> float:
    """Where ``path`` (one of :func:`apertures_to_lift`'s answer) starts:
    S/L at :data:`AXIAL_SL_START`, H/L at :data:`AXIAL_HL_START`, each times
    ``scale`` (:func:`axial_start_scale` of the pattern), but never at the
    value its partner ratio has when it is written (WP-1955).  ``table`` is the
    pattern's ``ParameterTable`` and ``path`` its own name there.

    **A tied pair starts at the mean of the two numbers, 0.015**, so its sum,
    and the tail that goes as (S/L + H/L)², are those of an untied pair
    (WP-2012).  From 0.0125 and below, two laboratory patterns end on or near 0,
    where a second minimum or a flat stretch stands.  From 0.015 they end at 0.030 and 0.020.

    Equal values put the pair on the S/L = H/L line, where the two columns are
    identical and a step keeps them so, and a fit there can end ``converged``
    0.005 to 0.017 from the truth with an esd that excludes it (the review of
    #1372).  A start that would meet the partner takes the other ratio's
    number instead.  Callers write S/L first and read the partner's *live*
    value, so a partner that was lifted counts at its start and one that
    could not be (a start the caller chose, above its floor) at its own.  Both
    lifted: S/L 0.02, H/L 0.01, times ``scale``.  By the symmetry of the pair
    either order is a valid answer, so two patterns of one instrument may land
    on opposite orders in a joint fit.
    """
    own, other = ((AXIAL_SL_START, AXIAL_HL_START) if path.endswith("axial_sl")
                  else (AXIAL_HL_START, AXIAL_SL_START))
    own, other = own * scale, other * scale
    partner = next((e for e in table.entries if e.path == axial_partner(path)), None)
    if partner is None:
        return own
    if partner.tie is not None and [src for src, _ in partner.tie.terms] == [path]:
        return 0.5 * (own + other)
    return other if table.decode(table.x0())[partner.path] == own else own


def axial_tie_fits(table, *, carried_hl: float | None = None) -> bool:
    """May a stage tie H/L to S/L on ``table``, one ``ParameterTable`` (WP-2012)?

    ``Stage.tie_axial_ratios="auto"``'s whole question, asked once the stage's frees
    and fixes are on the table, for one pattern.  Yes where S/L refines and no
    slit height is declared: H/L stands at 0, since a receiving slit of no
    height passes no signal, so 0 is only ever the default (the maintainer's
    ruling of 2026-11-30).  The caller's own word on either ratio outranks the
    plan's.  A fixed, held or tied S/L does not refine.  An H/L the caller
    fixed, held, tied, set to refine or tied something else to is theirs, and
    so is one bounded more tightly than S/L, which says the two differ and
    which the tied value could leave.

    ``carried_hl`` is an H/L a warm start brought from a fit whose plan tied
    the pair (``sequential``).  It equals that fit's S/L and declares no slit,
    so it reads as 0 does.
    """
    rows = {e.path: e for e in table.entries}
    sl, hl = (rows.get(p) for p in AXIAL_PATHS)
    if sl is None or hl is None or sl.tie is not None:
        return False
    if not sl.vary and table.setting(sl.path) is not True:
        return False
    if hl.locked or hl.held or hl.tie is not None or table.setting(hl.path) is True:
        return False
    if hl.value != 0.0 and hl.value != carried_hl:
        return False
    if any(src == hl.path for e in table.entries if e.tie is not None
           for src, _ in e.tie.terms):
        return False
    return hl.lo <= sl.lo and sl.hi <= hl.hi


#: How far outside the fitted range, in °2θ, a reflection is still generated
#: (``compile_model``, and the satellite report arm, through
#: :func:`generation_window`).  A peak centred just outside the range still puts its
#: tail inside it, and the reflection list is frozen for the stage while the
#: zero and the geometry move.  The margin is on top of the geometry's own
#: shift at the values the stage compiles from, which the window follows
#: (WP-1908).  A stage that frees the zero or a geometry shift from those
#: values still has only this margin for what it moves during the stage.
#:
#: At the closing stage's windows this margin leaves 0.186σ and 0.124σ at the
#: last points of FAP and cpd-1a against a bar of 0.1σ, the answers moving 0.026
#: and 0.043 esd (``tests/test_window_domain.py``).  Generating out to the widest
#: edge window removed that, at 1.3× the FAP fit's time, and let tail-only
#: reflections lift the scale-B separation (``refine._scale_b_separation``) over
#: its floor on a narrow scan, so a closing stage freed a ridge its declared
#: stages held: tried and reverted in WP-2002's seventh round, and the eighth
#: round kept 0.5° for WP-2017's second pass.
REFLECTION_MARGIN_DEG = 0.5

#: WP-1343.  When a magnetic broadening term is about to be *refined* from
#: zero, the magnetic component's windows and FCJ node counts are sized as if
#: it were at least this wide (deg 2θ).  The exact twin of
#: :data:`AXIAL_SIZING_FLOOR`, and for the same reason: a component sized from
#: a value the stage is about to move off would be drawn on windows that clip
#: its own broadened tails, and the finite-difference column would then read
#: the clipping rather than the width.  0.1 deg is about a 100 nm magnetic
#: domain at a 2.4 A cold-neutron wavelength — the order the term is for —
#: and, like the axial floor, it costs only window width: the *value* drawn is
#: always the refined one.
MAGNETIC_SIZING_FLOOR = 0.1

#: Recent keys :meth:`CompiledModel._memo` holds per slot, *beside* the pinned
#: expansion point (:class:`_MemoSlot`).  The pin is what a Jacobian's
#: alternation needs; this list is only the residual's trail between
#: Jacobians, and that method carries the measurement sizing it.
_MEMO_DEPTH = 2

#: Set while :meth:`CompiledModel.derivative_bases` builds the expansion
#: point's peaks, so :meth:`CompiledModel._memo` pins what it hands back there
#: (WP-1945).  Private and scoped by :func:`_pinning_expansion_point`.
_MEMO_PIN: ContextVar[bool] = ContextVar("_MEMO_PIN", default=False)


@contextmanager
def _pinning_expansion_point():
    """Every memo lookup inside the block pins its entry (WP-1945)."""
    token = _MEMO_PIN.set(True)
    try:
        yield
    finally:
        _MEMO_PIN.reset(token)


#: The model whose forward Ω planes are kept while the block runs, and the
#: planes, one entry a layout: (layout, inputs, Ω).  See :func:`_holding_planes`.
_HELD_PLANES: ContextVar[tuple | None] = ContextVar("_HELD_PLANES", default=None)


@contextmanager
def _holding_planes(model: "CompiledModel"):
    """``model``'s forward Ω is drawn once per set of inputs inside the block.

    For an at-rest reader that evaluates one model at one state several times:
    the report draws its curve for the misfit, for the width arms and twice for
    the Le Bail gap, and only the intensities differ.  Input equality decides,
    as in :meth:`CompiledModel._memo`, so a hit is the array a miss would have
    built.  The planes go when the block ends, since they are the largest
    arrays the model draws.
    """
    token = _HELD_PLANES.set((model, {}))
    try:
        yield
    finally:
        _HELD_PLANES.reset(token)


class _MemoSlot:
    """One memo slot: the pinned expansion point and the recent keys.

    ``pin`` is the ``(key, value)`` the last :meth:`derivative_bases` asked
    for, and no run of other keys evicts it; ``recent`` is a most-recent-first
    list of at most :data:`_MEMO_DEPTH` other entries.
    """

    __slots__ = ("pin", "recent")

    def __init__(self) -> None:
        self.pin: tuple | None = None
        self.recent: list[tuple] = []


class _BatchedRead(Exception):
    """A memo key read an entry a :class:`ColumnBatch` varies (WP-1945)."""


class ColumnBatch(dict):
    """Decoded values for K Jacobian columns at once (WP-1945).

    A plain value dict in every entry no column of the batch moves, and a
    (K, 1) array in each entry one does, row k the value column k's
    forward difference decodes to.  :meth:`CompiledModel.phase_peaks` takes
    it as ``values``, so one call builds the per-reflection scalars of all
    K columns: the builders broadcast the column axis down, and a block
    comes back (K, n) where an entry it reads varies and (n,) where none
    does.  Row k of each output is the bits the one-column call at row k's
    values builds, since every operation on it is the same elementwise
    arithmetic.

    The memo never stores a batched block, and its keys stay plain floats
    (``_memo``'s docstring, the leak it names).  While a key is built,
    :attr:`keying` is set and reading a varied entry raises
    :class:`_BatchedRead`, so ``_memo`` builds that block outside the memo
    and looks up every other block as the one-column call would.

    ``.get`` and ``[]`` are the reads a key may make.  A key built from
    ``.items()`` or ``.values()`` would bypass the test, and none is.
    """

    __slots__ = ("varied", "keying")

    def __init__(self, base: dict, varied: dict[str, np.ndarray]) -> None:
        super().__init__(base)
        self.update(varied)
        self.varied = frozenset(varied)
        self.keying = False

    def __getitem__(self, key):
        if self.keying and key in self.varied:
            raise _BatchedRead(key)
        return dict.__getitem__(self, key)

    def get(self, key, default=None):
        if self.keying and key in self.varied:
            raise _BatchedRead(key)
        return dict.get(self, key, default)


def _column_cells(cell: tuple) -> list[tuple]:
    """A batched cell's six entries, (K, 1) arrays or floats, as K tuples of
    floats: each column's own cell (WP-1945)."""
    n = max(len(c) for c in cell if type(c) is np.ndarray)
    return [tuple(float(c[k, 0]) if type(c) is np.ndarray else c for c in cell)
            for k in range(n)]


#: the :class:`ColumnBatch` a :meth:`CompiledModel.phase_peaks` call is
#: building, read by :meth:`CompiledModel._memo` (WP-1945)
_COLUMN_BATCH: ContextVar["ColumnBatch | None"] = ContextVar(
    "_COLUMN_BATCH", default=None)


def _freeze(value) -> None:
    """Mark every ndarray inside a memoised block read-only, in place.

    Walks lists and tuples because the blocks are per-emission-line sequences,
    and ignores anything else — a block may legitimately be a plain float (an
    absorption factor of exactly 1.0, a zero anisotropic-strain width), and a
    float cannot be written through anyway.  A view is frozen without touching
    its base, which is what is wanted: the base may be a caller's own array.
    """
    if isinstance(value, np.ndarray):
        value.setflags(write=False)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _freeze(item)


def _cached_fcj_nodes(cp: "CompiledPhase", il: int, k: int, variant: int,
                      two_theta_deg, sl, hl, n_nodes: int):
    """``fcj_offsets_weights`` memoised per (line, reflection, call variant) on
    exact input equality (WP-0605 task 0).

    Each slot remembers the last ``(2θ, S/L, H/L)`` it was evaluated at and the
    nodes that came back; it is reused iff all three compare bit-equal, else
    recomputed and replaced.  Equal inputs give bit-equal outputs (the function
    is deterministic), so a hit can never be stale and a reused value is not a
    reordered accumulation — the six backend goldens stay bit-identical by
    construction.  This is *not* a hash of θ: three float compares against the
    node generation they guard (~15 numpy dispatches, ~27 µs measured).

    Why input equality rather than the stage-scoped dirty flag first proposed:
    the shipped plans free parameters *cumulatively* (strategy/staged.py), so
    once a position mover is freed every later stage carries it and a
    per-stage flag almost never clears (measured: 5 % of calls on the SRM 660c
    protocol, none on corundum).  The redundancy is really *within-iteration*
    — the residual and the Jacobian evaluate at the same θ, and FD
    perturbations of non-position parameters leave the nodes untouched — which
    input equality captures wherever it occurs, static stage or not.

    ``variant`` separates evaluation points so they occupy distinct slots.
    Since WP-1112 only the forward evaluation reads this memo (variant 0):
    ``derivative_bases`` generates its nodes batched per frozen count
    (``fcj_offsets_weights_batch``), where regenerating is cheaper than the
    per-row cache reads ever were.  The numpy-name gate
    keeps traced (jax/torch) evaluations honest: they run this same code under
    ``backend.traced.active`` with tracer arguments, and a tracer deposited
    here would leak into later numpy calls (while a cached numpy array would
    silently constant-fold the node positions out of a trace).
    """
    cache = cp.fcj_cache
    if cache is None or get_backend().name != "numpy":
        return fcj_offsets_weights(two_theta_deg, sl, hl, n_nodes)
    tt, s, h = float(two_theta_deg), float(sl), float(hl)
    key = (il, k, variant)
    hit = cache.get(key)
    if hit is not None and hit[0] == tt and hit[1] == s and hit[2] == h:
        return hit[3], hit[4]
    phi, omega = fcj_offsets_weights(two_theta_deg, sl, hl, n_nodes)
    cache[key] = (tt, s, h, phi, omega)
    return phi, omega


def _aperture_node_derivs(nodes, two_theta_deg, sl: float, hl: float, n: int,
                          h: float, which: int) -> tuple[np.ndarray, np.ndarray]:
    """∂(2φ_q, ω_q)/∂(S/L or H/L) for the FCJ nodes, by a forward
    second-order difference (``which`` 0 is S/L, 1 is H/L).

    (−3f(0) + 4f(h) − f(2h)) / 2h steps only into the feasible side, so it is
    the same rule at an aperture on its bound of zero as above it.  A
    first-order forward difference was not good enough there (WP-1955): at
    one zero aperture the column is the residue of node terms about 1e5 times
    its size, which cancel because the profile is quadratic in that aperture,
    and the difference's O(h) error, 0.013 in norm, was 23 % of a column of
    0.047.  The O(h²) form costs one more node evaluation per aperture.

    The caller's step, 3e-6, is from a scan against jax's exact column: below
    it rounding grows as 1/h, above it the h² term.  At one zero aperture
    1e-7 sat 8.9e-3 rel-L2 off and 3e-6 sits 5.3e-4; at interior apertures
    every step from 3e-7 to 1e-5 is under 2e-7.

    The nodes have a kink at S/L = H/L (``min(sl, hl)`` in the overlap
    weight).  An aperture lying under the other by at most 2h would step
    across it, and the stencil would mix the two sides: 2.2e-3 rel-L2 off
    jax's column at a gap of 1e-6, where the first-order rule sat at 3e-6.
    There the stencil mirrors to (3f(0) − 4f(−h) + f(−2h)) / 2h, which stays
    on the aperture's own side and is feasible whenever the aperture is at
    least 2h.
    """
    own, other = (sl, hl) if which == 0 else (hl, sl)
    step = -h if 0.0 < other - own <= 2.0 * h and own >= 2.0 * h else h

    def at(k):
        return fcj_offsets_weights_batch(
            two_theta_deg, sl + (k if which == 0 else 0.0),
            hl + (k if which == 1 else 0.0), n)

    f1, f2 = at(step), at(2.0 * step)
    return tuple((4.0 * b - 3.0 * a - c) / (2.0 * step)
                 for a, b, c in zip(nodes, f1, f2, strict=True))


@dataclass
class BatchLayout:
    """Compile-frozen index planes for the batched derivative bases (WP-1112).

    One row per non-empty (emission line, reflection) window, in the
    (il, k)-major order the pre-batch loop iterated — which is what lets a
    row-ordered scatter reproduce its accumulation order.  Everything here is
    an index or a gather of the frozen fit grid, so none of it violates
    frozen-per-stage discreteness: the planes are compile-time constants,
    never θ-dependent.  Rows whose window is padded past their own width
    read a clipped in-window index; the consumer slices ``[:width[j]]`` (the
    ragged view) or masks (the batched accumulators).
    """

    il: np.ndarray            # (R,) emission-line index per row
    k: np.ndarray             # (R,) reflection index per row
    i0: np.ndarray            # (R,) window start (point index)
    i1: np.ndarray            # (R,) window stop
    width: np.ndarray         # (R,) = i1 - i0
    w_max: int                # padded window axis
    idx: np.ndarray           # (R, w_max) point indices, clipped into window
    x: np.ndarray             # (R, w_max) = tt[idx], the frozen 2θ gather
    mask: np.ndarray          # (R, w_max) bool, True in-window, False on the pad tail
    fcj: np.ndarray           # (R,) frozen node count per row (0 = symmetric)
    #: frozen node count → row indices; the key 0 is the symmetric block, and
    #: each nonzero key is one batched-quadrature bucket (no node-axis padding
    #: — the pad layout measured 0.8× on the gate's trigger case)
    buckets: dict[int, np.ndarray]
    #: (n_lines + 1,) prefix pointers into the rows per emission line — rows
    #: are il-major, so line il occupies rows line_ptr[il]:line_ptr[il + 1]
    line_ptr: np.ndarray

    def gather(self, peaks: list[tuple], slot: int) -> np.ndarray:
        """(R,) gather of ``peaks[il][slot][k]`` onto the rows.

        ``peaks`` is a ``phase_peaks`` result (one (pos, w₁, w₂, intensity)
        tuple per emission line); ``slot`` picks the quantity.
        """
        out = np.empty(len(self.i0))
        for il in range(len(self.line_ptr) - 1):
            a, b = int(self.line_ptr[il]), int(self.line_ptr[il + 1])
            out[a:b] = np.asarray(peaks[il][slot])[self.k[a:b]]
        return out


#: rows per chunk of the batched FCJ kernel stage in ``derivative_bases``:
#: bounds the transient (chunk, nodes, w_max) planes (~7 live at once) to
#: tens of MB at a 64-node, 400-point worst case, and measured at parity
#: with unchunked evaluation on the WP-1112 gate cases
_BASES_CHUNK_ROWS = 128


def _node_mix(w: np.ndarray, planes: np.ndarray) -> np.ndarray:
    """Node-weighted sum: (B, M) weights against (B, M, W) planes → (B, W)."""
    return np.matmul(w[:, None, :], planes)[:, 0, :]


def accumulate_planes(n_points: int, parts) -> np.ndarray:
    """One ``bincount`` over every (row, term, point) contribution (WP-1112).

    ``parts`` is ``[(layout, [(coef, plane), ...]), ...]`` in the caller's
    phase order.  Contributions are laid out row-major as (row, term, point)
    per part, then concatenated, and ``np.bincount`` accumulates its input
    sequentially from zero — so for any output point the additions arrive in
    exactly the order the pre-batch loop's per-row ``window_add`` sequence
    produced them (phase-major, row-major, terms in call order), and the
    result is **bit-identical** to that loop.  A term whose coefficient
    vector is all-zero must be omitted by the caller (the loop never added
    it); a zero coefficient *within* a live term contributes ±0.0, which is
    neutral under addition.  Planes arrive pad- and NaN-row-zeroed
    (``PhasePlanes``), which is what licenses scattering whole planes
    through ``layout.idx`` — a pad slot aliases a real in-window index.

    Since WP-1115 a compiled kernel does the same walk without materialising
    ``contrib`` or the index array, and does it **bit-identically**: no library
    function enters the sum, so the two produce the same doubles rather than
    close ones (``model/compiled.py``).  It declines on anything it was not
    written for and the numpy expression below is what runs then.
    """
    parts = list(parts)
    if compiled.enabled():
        got = compiled.accumulate(n_points, parts)
        if got is not None:
            return got
    flats_i: list[np.ndarray] = []
    flats_w: list[np.ndarray] = []
    for lay, terms in parts:
        if not terms or not len(lay.i0):
            continue
        contrib = np.empty((len(lay.i0), len(terms), lay.w_max))
        for j, (coef, plane) in enumerate(terms):
            np.multiply(coef[:, None], plane, out=contrib[:, j])
        flats_i.append(
            np.broadcast_to(lay.idx[:, None, :], contrib.shape).ravel())
        flats_w.append(contrib.ravel())
    if not flats_w:
        return np.zeros(n_points)
    idx = flats_i[0] if len(flats_i) == 1 else np.concatenate(flats_i)
    w = flats_w[0] if len(flats_w) == 1 else np.concatenate(flats_w)
    return np.bincount(idx, weights=w, minlength=n_points)


def accumulate_columns(n_points: int, lay, plane: np.ndarray,
                       coefs: np.ndarray) -> np.ndarray:
    """Many intensity-only columns over one phase's Ω, in one call (WP-2314).

    ``coefs`` is (K, rows): column n's coefficient on each row of ``lay``.
    Row n of the (K, n_points) answer is
    ``accumulate_planes(n_points, [(lay, [(coefs[n], plane)])])`` to the bit,
    and zeros where ``coefs[n]`` has no nonzero entry, which is what that
    call gives once the caller drops the dead term.  The compiled tier runs
    the columns across its pool (:func:`~rietx.model.compiled.accumulate_columns`);
    the numpy expression is the one-column call, once a column.
    """
    if compiled.enabled():
        got = compiled.accumulate_columns(n_points, lay, plane, coefs)
        if got is not None:
            return got
    out = np.zeros((len(coefs), n_points))
    for n, coef in enumerate(coefs):
        if np.any(coef != 0.0):
            out[n] = accumulate_planes(n_points, [(lay, [(coef, plane)])])
    return out


def _window_bounds(tt: np.ndarray, pos: np.ndarray, half: np.ndarray,
                   valid: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Each peak's window ``[i0, i1)`` on the grid ``tt``, empty where not ``valid``.

    The one rule ``compile_model`` and :func:`rewindow` both size by, so the
    two cannot drift apart.
    """
    pos_v = np.where(valid, pos, 0.0)
    half_v = np.where(valid, half, 0.0)
    i0 = np.searchsorted(tt, pos_v - half_v, side="left")
    i1 = np.searchsorted(tt, pos_v + half_v, side="right")
    i0[~valid] = 0
    i1[~valid] = 0
    return i0, i1


def _batch_layout(win: np.ndarray, fcj_n: np.ndarray, tt: np.ndarray
                  ) -> BatchLayout:
    """Build the frozen planes off the just-computed windows (compile time)."""
    il, k = np.nonzero(win[..., 1] > win[..., 0])  # row-major = (il, k) order
    i0 = win[il, k, 0]
    i1 = win[il, k, 1]
    width = i1 - i0
    w_max = int(width.max()) if len(width) else 0
    ar = np.arange(w_max, dtype=np.int64)[None, :]
    idx = np.minimum(i0[:, None] + ar, np.maximum(i1 - 1, 0)[:, None])
    x = tt[idx] if len(width) else np.zeros((0, 0), dtype=np.float64)
    mask = ar < width[:, None]
    nf = fcj_n[il, k]
    buckets = {int(v): np.nonzero(nf == v)[0] for v in np.unique(nf)}
    line_ptr = np.searchsorted(il, np.arange(win.shape[0] + 1))
    return BatchLayout(il=il, k=k, i0=i0, i1=i1, width=width, w_max=w_max,
                       idx=idx, x=x, mask=mask, fcj=nf, buckets=buckets,
                       line_ptr=line_ptr)


#: two reflections are treated as "strongly overlapped" for Pawley conditioning
#: when their primary-line centres sit within this fraction of their mean FWHM
PAWLEY_OVERLAP_FWHM_FRAC = 0.5
#: weight of the soft equal-split rows on overlapped Pawley groups, 0 by
#: default: no rows are built, so the data alone set each split, as TOPAS and
#: MAUD do (WP-2062, ruled 2026-12-04).  Any weight above 0 pulls the cell
#: toward the equal-F² split, and on a pseudo-symmetric cell turns a flat β
#: into one reported 12-19 esd from 90° (WP-2062, 7th and 9th sessions).  Unweighted,
#: a split the data cannot see is a direction the covariance discards, so its
#: members' esds are absent and ``overlap_groups`` holds the sum's.
#: A weight λ > 0 gives the split an esd ≈ s/√λ, s the group's intensity.
#: *(Chosen: WP-2062, 2026-12-04 — TOPAS's and MAUD's default over any
#: weight, ruled by the maintainer.)*
PAWLEY_OVERLAP_LAMBDA = 0.0
#: weight of the off-data ridge in ``build_pawley_restraint``, which pulls a
#: reflection centred past the data toward zero (WP-1459).  Without it such an
#: intensity ran to 1.45e8 against a median of 81; at 1 it stays within a few
#: hundred times the median.  Split from ``PAWLEY_OVERLAP_LAMBDA`` in WP-2062:
#: the ridge moves the cell by at most 0.036 esd on seven synthetic crystal
#: families and the real standards (10th session).  In cpd-1a, corundum at
#: 1.15 wt % has two lines just past the data, and half or twice the weight
#: moves its c axis by 0.4 of the reported esd (WP-2017, 2026-12-26).
#: *(Chosen: WP-2062, 2026-12-04 — WP-1459's unit weight kept, split from the
#: overlap weight.)*
PAWLEY_OFF_DATA_LAMBDA = 1.0
#: floor on the scale of the off-data ridge in ``build_pawley_restraint``, in
#: the Pawley block's intensity units: the ridge is as wide as the phase's
#: largest on-data intensity, and never narrower than this, which a phase
#: with no on-data reflection falls back to (WP-1459, outside PR #453)
PAWLEY_OFF_DATA_SCALE_FLOOR = 1.0
#: floor on an overlap group's restraint scale, as a fraction of its phase's
#: largest on-data intensity, so the scale is never read off a seed the
#: partition emptied (WP-2311).  A pair on ``LEBAIL_INTENSITY_FLOOR`` had
#: rows weighing (1 − 1/2)·√λ/1e-10 = 5e9, which equilibration turned into a group sum
#: the trust region could not move, rebuilt from the stuck value every stage.
#: Synthetic LaB6 under a declared background 10x and 100x the data: any value
#: from 1 down to 1e-8 recovers the true start's fit exactly, 1e-9 locks again.
#: *(Chosen: WP-2311, 2026-11-26 — four decades inside that window either
#: side; below it a group is weaker than any line a pattern resolves.)*
PAWLEY_GROUP_SCALE_FLOOR_REL = 1e-4



def _line_image_deg(tt_primary, lam_ratio: float, xp):
    """2θ of an emission line, given the **primary** line's 2θ — Bragg's law.

    sin θ_l = (λ_l/λ_0)·sin θ_0, which is the same ghost transform
    ``background.diagnostics`` uses and the same one
    ``indexing.peakfit._GroupModel._line_pos`` applies to a fitted position.  Written in
    ``xp`` ops because ``tt_primary`` is θ-derived: this is on the traced path
    for every backend.

    ``lam_ratio`` is 1.0 for the primary line and the identity is exact there,
    so a single-line source reproduces the pre-1103 arithmetic bit for bit.
    """
    if lam_ratio == 1.0:
        return tt_primary
    s = lam_ratio * xp.sin(xp.radians(0.5 * tt_primary))
    return 2.0 * xp.degrees(xp.arcsin(s))


# Keeps a reflection the partition emptied a positive share of the next cycle.
LEBAIL_INTENSITY_FLOOR = 1e-10
#: floor on the flat start every reflection's intensity takes at compile in
#: Le Bail and Pawley mode (and in report layer 0's Le Bail gap), in the
#: pattern's count units: the start is the median observed count, and never
#: under this.  A Le Bail partition multiplies the start away in its first
#: cycle, so there the floor only keeps a pattern whose median is 0 from
#: starting at 0/0.  A Pawley start is refined, and a first stage also reads
#: it as each overlap group's restraint scale and as the off-data ridge's
#: width (``build_pawley_restraint``), so where the floor binds (a pattern
#: scaled to a maximum of 1) it sets those widths for that stage.
#: *(Chosen: WP-2062, 2026-12-02 — the literal it names, kept: on three
#: families the answer did not move where it binds; ``_audit`` has the runs.)*
HKL_INTENSITY_START_FLOOR = 1.0


def flat_intensity_start(y_obs) -> float:
    """The flat start of a Le Bail or Pawley intensity block: the median
    observed count, floored at ``HKL_INTENSITY_START_FLOOR``.  Flat, as in
    GSAS-II (every Pawley intensity starts at 100) and TOPAS (each from 1),
    scaled to the pattern by the median (WP-2062)."""
    return max(float(np.median(y_obs)), HKL_INTENSITY_START_FLOOR)


#: where a settled partition hands over from Richardson-Lucy cycles to Newton:
#: the first cycle moving no more than this share of the Bragg counts.  From a
#: flat start a Newton step only doubles y at a point whose y is far below its
#: net (a quadratic model of −net·log y is poor there), so EM, which multiplies,
#: carries the start.  The fixed point does not read it, since the problem is
#: convex.  *(Chosen: WP-2316, 2026-11-29 — the probe's value, measured on
#: #740, LaMnO₃ and the bench case at 1-101 cycles before the hand-over.)*
LEBAIL_NEWTON_START_SHARE = 1e-3
#: the Newton decrement gᵀH⁻¹g at which a partition is at its fixed point, for
#: data in counts (scaled by the data's variance per unit of intensity).  Near
#: the minimiser it is the squared distance left in the intensities' esds, so
#: 2e-9 is 4.5e-5 esd, under the arithmetic of a fit and far under its esds.
#: *(Chosen: WP-2316, 2026-11-29 — the probe's value; bar 1 against a solve
#: stopped on rounding alone is 1e-8 to 4e-6 σ on its six patterns, and 1e-9 to
#: 6e-6 σ on the whole patterns' ratio, 2027-01-01.)*
LEBAIL_NEWTON_DECREMENT = 2e-9
#: how many Newton iterations running must predict that the misfit is within
#: ``misfit_tol`` of its settled value before a partition stops there.  One is
#: not enough: while reflections are still leaving the floor the prediction can
#: fall to nothing for an iteration and rise again.  *(Chosen: WP-2004, 2026-12-23 — a dip of one
#: iteration came twice in 504 traced partitions, and none was longer.  At a
#: ``misfit_tol`` of 0.1 % stopping on one iteration ended up to 1.7 % short, on
#: two 0.47 % and on three 0.44 %.)*
LEBAIL_MISFIT_STREAK = 3


#: Grid points at most in a dense block of :func:`_newton_partition`'s Hessian.
#: A block multiplies every column that reaches it, so one longer than the peaks'
#: windows multiplies zeros: a block is as long as the median window, between half
#: of this and this.  *(Chosen: WP-1335, 2026-12-28 — of 128, 256 and 512, on eight
#: matrices with median windows of 103 to 4 603 points.  Under 320 points and from
#: 886 reflections up, a block of 256 takes 0.5 to 0.9 of the time of 512.  With 206
#: reflections the two are within 0.2 ms a step.  On longer windows 256 costs
#: as much or more, and 128 more again.)*
_PARTITION_BLOCK = 512

#: The share of its Hessian's rows that the band may reach before the Newton step
#: takes the full factor.  *(Chosen: WP-1335, 2026-12-30 — of 0.05 to 0.75, on made
#: matrices of 60 to 3 000 rows on 1, 4 and 24 BLAS threads.  Up to 0.2 the band is
#: 3 to 40 times faster at 3 000 rows, and slower by 4 ms at most: at 700 rows on 24
#: threads, and by hundredths of a millisecond at 150 and under.  Past it the threads
#: decide: at 3 000 rows and 0.25 the band took 45 ms against 255 on one and 0.6 s
#: against 0.3 on 24.)*
_PARTITION_BAND = 0.2


def _split_product(b: sp.csr_matrix) -> Callable[[np.ndarray], np.ndarray]:
    """``b @ v`` for a vector or a matrix ``v``, its rows shared over the compiled
    tier's pool where the product is long enough to pay for it.  Each row is
    summed as the whole product sums it, so the split moves no bit."""
    parts: list[tuple[int, sp.csr_matrix]] = []
    n_parts = compiled.n_threads()

    def product(v: np.ndarray) -> np.ndarray:
        if n_parts < 2 or b.nnz * (v.size // len(v)) < compiled._THREAD_MIN_NS:
            return b @ v        # about a nanosecond an entry
        if not parts:
            edge = np.linspace(0, b.shape[0], n_parts + 1).astype(int).tolist()
            parts.extend((lo, b[lo:hi]) for lo, hi in zip(edge, edge[1:], strict=False)
                         if hi > lo)
        out = np.empty((b.shape[0], *v.shape[1:]))

        def run(first: int, last: int) -> None:
            for lo, rows in parts[first:last]:
                out[lo:lo + rows.shape[0]] = rows @ v

        compiled._spread(run, len(parts), True)
        return out

    return product


def _partition_blocks(b: sp.csr_matrix) -> list[tuple[slice, np.ndarray, np.ndarray]]:
    """``b`` a block of points at a time, dense over the columns whose windows reach
    it: ``(points, columns, values)``.  A Lorentzian's window covers much of a
    pattern, where a dense product costs a tenth of a sparse one (WP-2004).
    ``b`` holds each entry once."""
    points, n = b.shape
    reached = np.bincount(b.indices, minlength=n)
    window = int(np.median(reached[reached > 0])) if reached.any() else 0
    length = min(max(window, _PARTITION_BLOCK // 2), _PARTITION_BLOCK)
    blocks = []
    place = np.empty(n, dtype=np.intp)      # a column's place among a block's own
    for lo in range(0, points, length):
        rows = b.indptr[lo:lo + length + 1]
        entries = slice(rows[0], rows[-1])
        reach = np.flatnonzero(np.bincount(b.indices[entries], minlength=n))
        if not reach.size:
            continue
        place[reach] = np.arange(reach.size)
        dense = np.zeros((rows.size - 1, reach.size))
        dense[np.repeat(np.arange(rows.size - 1), np.diff(rows)),
              place[b.indices[entries]]] = b.data[entries]
        blocks.append((slice(lo, lo + rows.size - 1), reach, dense))
    return blocks


def _partition_hessian(blocks: list[tuple[slice, np.ndarray, np.ndarray]],
                       weight: np.ndarray, free: np.ndarray) -> np.ndarray:
    """bᵀ·diag(``weight``)·b over the columns ``free`` marks, from b's ``blocks``.

    Each block is the product of √weight·b with itself, by :func:`~rietx.optimize.lapack.gram`,
    whose blocks do not stall on many BLAS threads.  Every term is a product of
    numbers ≥ 0, so an element is within (n + 4)·u of itself of the exact sum, for n
    points and a unit roundoff u, whatever order the blocks add in (Higham 2002,
    *Accuracy and Stability of Numerical Algorithms*, 2nd ed., SIAM, §3.1).
    """
    slot = np.cumsum(free) - 1
    root = np.sqrt(weight)
    out = np.zeros((int(free.sum()),) * 2)
    for points, reach, dense in blocks:
        in_play = free[reach]
        part = dense if in_play.all() else dense[:, in_play]
        at = slot[reach[in_play]]
        if not at.size:
            continue
        # reflections in order of angle reach a block as one run, which adds in place
        together = at[-1] - at[0] + 1 == at.size
        here = (slice(at[0], at[-1] + 1),) * 2 if together else np.ix_(at, at)
        out[here] += lapack.gram(part.T * root[points])
    return out


def _partition_reach(first: np.ndarray, last: np.ndarray) -> int:
    """How far from its diagonal the Hessian of some columns can hold an entry.

    ``first`` and ``last`` are the points each column's curve starts and ends on.
    Two columns with no point in common have a zero between them, so column i
    reaches no further than the last j whose curve starts by ``last[i]``.
    """
    # the first point that column j or any after it starts on
    onward = np.minimum.accumulate(first[::-1])[::-1]
    return int((np.searchsorted(onward, last, side="right") - 1 - np.arange(len(last))).max())


def _partition_step(hessian: np.ndarray, grad: np.ndarray, reach: int) -> np.ndarray:
    """−H⁻¹·``grad``, for a symmetric H with nothing further than ``reach`` from its diagonal.

    A Cholesky factor fills nothing outside the band its matrix has, so it takes
    about n·reach² operations in band storage and n³/3 in full (Golub & Van Loan
    2013, *Matrix Computations*, 4th ed., §4.3).  Both are backward stable, so the
    choice moves no answer beyond rounding.
    """
    n = len(grad)
    if reach + 1 > _PARTITION_BAND * n:
        factor = sla.cho_factor(hessian, lower=True, check_finite=False)
        return -sla.cho_solve(factor, grad, check_finite=False)
    # row j is the diagonal's jth entry and those below it, LAPACK's column j
    band = np.zeros((n, reach + 1))
    for j in range(n):
        row = hessian[j, j:j + reach + 1]
        band[j, :row.size] = row
    return -sla.solveh_banded(band.T, grad, lower=True, overwrite_ab=True, check_finite=False)


def _newton_partition(cycle: Callable[[np.ndarray], tuple[np.ndarray, float]],
                      x: np.ndarray, cap: int, tol: float, area: np.ndarray,
                      a: sp.spmatrix, counts: np.ndarray, groups: list[list[int]],
                      check: Callable[[], None] | None,
                      variance: float = 1.0,
                      near: Callable[[np.ndarray, float], bool] | None = None,
                      under: np.ndarray | float = 0.0,
                      ) -> tuple[np.ndarray, int, bool]:
    """Solve a Le Bail partition's fixed point, in at most ``cap`` cycles.

    With the profiles frozen, the cycle ``cycle`` repeats is the Richardson-Lucy
    step (Richardson 1972, *J. Opt. Soc. Am.* 62, 55; Lucy 1974, *Astron. J.* 79,
    745), an expectation-maximisation step on a Poisson likelihood (Shepp &
    Vardi 1982, *IEEE Trans. Med. Imaging* 1, 113).  Its fixed point is the
    minimiser of

        f(I) = Σ_k A_k·I_k − Σ_i n_i·log y_i,   y = b + A·I,   I ≥ floor,

    with ``counts`` the n_i, ``under`` the b_i beneath the peaks and ``area`` the
    A_k, a convex problem wherever no n_i is negative.  EM reaches it at a linear rate
    that slows towards 1 where reflections overlap: thousands of cycles on a
    dense pattern, and a stop on the step reads a crawl as convergence.  So
    plain cycles run only until one moves :data:`LEBAIL_NEWTON_START_SHARE`,
    and projected Newton (Bertsekas 1982, *SIAM J. Control Optim.* 20, 221)
    takes it from there on the gradient Aᵀ(1 − n/y) and the Hessian
    Aᵀ·diag(n/y²)·A.  A reflection is held on the floor for a step where its
    gradient points out and a diagonal step would cross the floor; it takes a
    diagonally scaled gradient step, the rest the reduced Newton step.  An
    Armijo search runs along the projection arc (Nocedal & Wright 2006, §3.1),
    and where it fails an EM step is taken, which never raises f.

    **Each reflection group of ``groups`` is one variable**, its members kept
    at the ratio they arrive with.  Those are the lattice coincidences
    (``CompiledPhase.lattice_groups``), whose columns of A are equal, so no
    data can split them and EM keeps their ratio too.  An overlap the data
    barely separate stays two variables: Newton takes it to its maximum, where
    EM would drift along it for thousands of cycles.

    The stop is the cycle's share: a full Newton step that moves a share
    ``tol`` of the Bragg counts.  Newton converges quadratically, so where a
    step moves ``tol`` the distance left is of order tol², where a plain cycle
    moving ``tol`` can leave reflections hundreds of counts short.  The Newton
    decrement gᵀH⁻¹g stops it too, at :data:`LEBAIL_NEWTON_DECREMENT`·``variance`` or rounding.  Where
    y ≈ n, H is the Poisson Fisher information of the intensities in counts,
    so near the minimiser the decrement is the squared distance to it measured
    in their esds, and 2e-9 is 4.5e-5 esd.  Data scaled by c from counts scale
    the decrement by c, so ``variance`` is the data's variance per unit of
    intensity, Σσ²/Σy: 1 on counts, c on counts scaled by c.  A cycle
    of the plain start that meets ``tol`` stops it as well.  ``near``, given the
    curve and the decrement in counts, stops it once true for
    :data:`LEBAIL_MISFIT_STREAK` iterations running.  ``check`` runs
    before every cycle and every Newton iteration, and each counts once
    against ``cap``.  Returns the intensities, the cycles run and whether the
    stop was met.
    """
    run = 0
    while run < cap:
        x, share = cycle(x)
        run += 1
        if share <= tol:
            return x, run, True
        if share <= LEBAIL_NEWTON_START_SHARE:
            break
    if run >= cap:
        return x, run, False
    floor = LEBAIL_INTENSITY_FLOOR
    n = x.size
    # one variable per group, its members at the ratio they arrived with
    lead = np.arange(n)
    for g in groups:
        lead[g] = g[0]
    firsts, col = np.unique(lead, return_inverse=True)
    # the variables in order of their curves' centres, so that those sharing a
    # point stand near each other whichever phase they belong to
    centre = np.divide(a.T @ np.arange(a.shape[0], dtype=np.float64), area,
                       out=np.zeros(n), where=area > 0.0)[firsts]
    order = np.argsort(centre, kind="stable")
    place = np.empty_like(order)
    place[order] = np.arange(order.size)
    firsts, col = firsts[order], place[col]
    s = np.bincount(col, weights=x, minlength=firsts.size)
    ratio = sp.csr_matrix((x / s[col], (np.arange(n), col)), shape=(n, firsts.size))
    b = a.tocsr() if np.array_equal(firsts, np.arange(n)) else (a @ ratio).tocsr()
    bt = b.T        # the same arrays, read by column
    drawn = _split_product(b)
    blocks = _partition_blocks(b)
    # b's squares, on b's own indices
    squares = sp.csr_matrix((b.data * b.data, b.indices, b.indptr), shape=b.shape,
                            copy=False).T
    area_b = ratio.T @ area
    dead = area_b <= 0.0
    # the points each curve starts and ends on; an empty column is dead, and never read
    by_column = b.tocsc()
    by_column.sort_indices()
    ends = by_column.indptr
    first = by_column.indices[np.minimum(ends[:-1], b.nnz - 1)]
    last = by_column.indices[ends[1:] - 1]

    # log y is read against log n, a constant in I, so that f keeps the size of
    # the Bragg counts and its rounding does not grow with the background
    unit = np.where(counts > 0.0, counts, 1.0)

    def curve(v: np.ndarray) -> np.ndarray:
        y = drawn(v)
        return y + (under if y.ndim == 1 or np.ndim(under) == 0 else under[:, None])

    def objective(v: np.ndarray, y: np.ndarray | None = None) -> float:
        # clamped where the cycle drops a point, so f has no step for a trial
        # that empties a point holding counts
        y = curve(v) if y is None else y
        return float(area_b @ v) - float(counts @ np.log(np.maximum(y, 1e-12) / unit))

    def em(v: np.ndarray) -> np.ndarray:
        y = curve(v)
        r = np.divide(counts, y, out=np.zeros_like(y), where=y > 1e-12)
        return np.maximum(np.divide(v * (bt @ r), area_b, out=v.copy(), where=~dead), floor)

    fs = objective(s)
    streak = 0
    while run < cap:
        if check is not None:
            check()
        run += 1
        y = curve(s)
        live = y > 1e-12
        r = np.divide(counts, y, out=np.zeros_like(y), where=live)
        grad = area_b - bt @ r
        weight = np.divide(r, y, out=np.zeros_like(y), where=live)
        diag = squares @ weight
        positive = diag[diag > 0.0]
        scale = float(np.median(positive)) if positive.size else 1.0
        safe = np.maximum(diag, 1e-8 * scale)
        held = dead | ((grad > 0.0) & (s - grad / safe <= floor))
        free = ~held
        step = -grad / safe
        step[dead] = 0.0
        # the Hessian's free block alone: a held column needs only its diagonal
        reduced = _partition_hessian(blocks, weight, free)
        # a ridge for rounding in EM's own metric, A_k/I_k, which is at least
        # the diagonal and leaves equal columns at the ratio they arrived with;
        # and a column the data never reach
        reduced[np.diag_indices_from(reduced)] += (
            1e-10 * area_b[free] / s[free] + (diag[free] <= 1e-14 * scale) * 1e-8 * scale)
        if free.any():
            try:
                step[free] = _partition_step(
                    reduced, grad[free], _partition_reach(first[free], last[free]))
            except np.linalg.LinAlgError:
                step[free] = -lapack.lstsq(reduced, grad[free], rcond=None)[0]
        # the Newton decrement squared, twice the fall the quadratic model predicts,
        # with the move a held reflection above the floor has still to make
        out = held & ~dead
        moved = np.maximum(s[out] + step[out], floor) - s[out]
        decrement = -float(grad[free] @ step[free]) - float(grad[out] @ moved)
        if decrement <= max(LEBAIL_NEWTON_DECREMENT * variance,
                            64 * np.finfo(float).eps * abs(fs)):
            break
        if near is not None:
            streak = streak + 1 if near(y, decrement / variance) else 0
            if streak == LEBAIL_MISFIT_STREAK:
                break
        # as many lengths drawn at once as were tried before them: one product
        # of eight curves costs a third of eight products, and where many
        # reflections overlap a search halves the step a dozen times
        tried, most, accepted = 0, 40, False
        while tried < most and not accepted:
            trials = []
            for halvings in range(tried, min(max(2 * tried, 1), most)):
                trial = np.maximum(s + 0.5 ** halvings * step, floor)
                trial[dead] = s[dead]
                trials.append(trial)
            curves = (curve(trials[0])[:, None] if len(trials) == 1
                      else curve(np.stack(trials, axis=1)))
            for halvings, trial in enumerate(trials, start=tried):
                f_trial = objective(trial, curves[:, halvings - tried])
                if f_trial <= fs and f_trial <= fs + 1e-4 * float(grad @ (trial - s)):
                    accepted = True
                    break
            tried += len(trials)
        if not accepted:
            trial = em(s)
            f_trial = objective(trial)
        held_counts = float(area_b @ trial)
        share = (float(area_b @ np.abs(trial - s)) / held_counts
                 if held_counts > 0.0 else 0.0)
        s, fs = trial, f_trial
        # a fallback cycle's share is a crawl's, so only a full step may stop
        if share <= tol and accepted and halvings == 0:
            break
    else:
        return np.maximum(ratio @ s, floor), run, False
    return np.maximum(ratio @ s, floor), run, True


@dataclass(frozen=True)
class _PartitionLine:
    """One phase's one emission line, flattened for a Le Bail cycle.

    ``omega``, ``channel`` and ``owner`` run over the window points of every
    reflection with a non-empty profile, in reflection order.  ``spans`` and
    ``start`` say where each window sits in them, ``first`` the reflection it
    belongs to and ``mass`` its profile sum.
    """

    weight: np.ndarray
    w_line: float
    omega: np.ndarray
    channel: np.ndarray
    owner: np.ndarray
    spans: list[tuple[int, int]]
    start: np.ndarray
    first: np.ndarray
    mass: np.ndarray


@dataclass
class CompiledExtraPeak:
    """One declared :class:`~rietx.schemas.instrument.PeakComponent`, frozen.

    The peak-landing half of the component seam
    (:data:`rietx.model.components.COMPONENT_AGGREGATE`).  What is frozen here
    is exactly what the frozen-per-stage invariant asks for and no more: how
    many peaks there are, which emission lines each one images onto, and the
    **index range** of each (line, peak) window.  Where the peak sits, how wide
    it is and how much of it there is are smooth, so they are read from the
    θ-decoded values on every call.

    **The windows are sized from the parameter's bounds, never from its value.**
    That is the whole reason
    :class:`~rietx.schemas.instrument.PeakComponent` requires finite bounds on
    ``center`` and ``fwhm``: the half-width is ``k(η_max)·fwhm_max + slack``
    and the span is the Bragg image of ``[center.min, center.max]``, so a centre
    free to move anywhere its bounds allow is inside its frozen window *by
    construction*.  The alternative — sizing from the compile-time value and
    widening for the free ones — would need ``free_paths`` plumbed into
    ``compile_model`` and would still be a claim about how far a solver step can
    go.
    """

    #: index in ``Instrument.extra_components``, so a diagnostic can name the
    #: dot-path a user declared
    index: int
    label: str | None
    #: field name → dot-path, from the one field list the table registers
    paths: dict[str, str]
    #: ``(n_lines, 2)`` frozen [i0, i1) index ranges into ``tt``; a line this
    #: peak does not image onto carries ``[0, 0)``
    win: np.ndarray
    #: λ_l/λ_0 per line — the Bragg-image ratio, frozen at compile with the
    #: window it sizes.  A wavelength *is* a table row since WP-1134, so the
    #: freeze is a declaration and not a fact about θ: a stage that frees λ
    #: moves every Bragg peak and leaves this ratio where the stage found it.
    #: Legitimate at the scale a calibration moves λ (ppm, against a ratio the
    #: window's slack covers many times over) and required by the
    #: frozen-per-stage contract the window rests on — the ``f_anom`` argument
    #: in ``scalar_chain_supported``, one member over.
    lam_ratio: np.ndarray
    #: dot-path of each line's weight; line 0 is structurally locked at 1
    weight_paths: tuple[str, ...]
    #: ``False`` restricts the peak to the primary line: something that does not
    #: diffract has no Kα2 image, and placing one would be a claim about physics
    #: that is not happening
    all_lines: bool



@dataclass(frozen=True)
class RowContribution:
    """One scattering kind's term in a phase's |F|², over every row (WP-2380).

    ``f2(model, ip, d, values, cell)`` returns the kind's |F|² on every row of
    the phase's reflection list, in fm² for a neutron phase, before
    ``support``; it owns any coherent sum within its kind, and the kinds'
    intensities add (:meth:`CompiledModel._family_f2`).  It may return
    ``None``, a kind with nothing to add this stage, which is skipped rather
    than added as zeros.

    ``support`` is (N,) 1.0/0.0, the rows on which the kind has a structure
    factor at all, or ``None``.  ``None`` is not an array of ones: the
    multiply never happens, so a phase with neither a propagation vector nor a
    moment reaches the arithmetic it reached before WP-1326 and WP-1327.

    ``kind`` names the scattering kind, ``"nuclear"`` or ``"magnetic"``: the
    two ``compile_model`` writes.

    ``f2`` may read the cell and the atoms' scalars and moment DOFs, and
    nothing else: ``phase_peaks`` memoises each family's |F|² on those alone
    (``_atom_key``) and the analytic structural columns are dispatched by
    parameter name, so an ``f2`` reading any other entry of ``values`` is
    served a stale |F|² and a short Jacobian column, silently, until both
    are taught to see it.
    """
    kind: str
    f2: Callable
    support: np.ndarray | None = None


@dataclass(frozen=True)
class RowBlock:
    """Every reflection row of one phase, labelled, with its contributions
    (WP-2380, the forward seam).

    Built once per phase at stage compile (:func:`_row_block`) and never
    changed during a least-squares run, so it is frozen-per-stage data like
    the windows.  Both WP-1326's propagation vector and WP-1327's magnetic
    space group fill it, and every structure-factor reader of the forward
    model reads it rather than re-deriving which rows carry which kind.

    * ``harmonic`` (N,) int: the harmonic index of each row, the m of
      Q = H + m·k, 0 on every main reflection.  Its own array: the
      reflection list's ``satellite_order`` is ``None`` on a phase without k
      and the history format stores it that way.
    * ``contributions``: the nuclear one always first, then the magnetic one
      where ``magnetic_wanted`` holds.  Their order is the order the kinds
      add in, which is what keeps every number bit-identical.
    * ``width`` (N, len(contributions)) int: the frozen width family each row
      of each contribution is drawn on, in ``phase_peaks``' ``component``
      numbering: 0 is the phase's own family (``CompiledPhase.win``), 1 is
      WP-1343's separate magnetic family (``CompiledPhase.win_mag``), written
      only where that family was built.
    * ``families``: per contribution, the set of families it was declared on,
      kept apart from the rows.  On a phase with rows it is exactly the set
      of values in that contribution's ``width`` column (checked here); on a
      phase with **no** reflection rows in the pattern's range, where
      ``width`` is (0, k) and names nothing, it still says which families
      were built, so :meth:`draws` and every reader of it agree with the
      windows ``compile_model`` built (WP-2380).
    """
    harmonic: np.ndarray
    contributions: tuple[RowContribution, ...]
    width: np.ndarray
    families: tuple[frozenset[int], ...]

    def __post_init__(self):
        k = len(self.contributions)
        if len(self.families) != k or self.width.shape != (len(self.harmonic), k):
            raise ValueError(
                f"RowBlock: {k} contribution(s), {len(self.families)} family "
                f"set(s) and a width of shape {self.width.shape} for "
                f"{len(self.harmonic)} row(s)")
        if len(self.harmonic):
            for j, fams in enumerate(self.families):
                named = frozenset(int(f) for f in np.unique(self.width[:, j]))
                if named != fams:
                    raise ValueError(
                        f"RowBlock: contribution {j} is declared on families "
                        f"{sorted(fams)} but its rows name {sorted(named)}")

    def index(self, kind: str) -> int | None:
        """The position of the first contribution of ``kind``, or ``None``."""
        for j, c in enumerate(self.contributions):
            if c.kind == kind:
                return j
        return None

    def family(self, j: int) -> int | None:
        """The one family contribution ``j`` draws on, or ``None`` where it
        draws on more than one (row by row), or on none (a per-row width over
        no rows)."""
        fams = self.families[j]
        return next(iter(fams)) if len(fams) == 1 else None

    def draws(self, family: int) -> bool:
        """Whether any contribution is declared on ``family``: read off
        ``families``, so a block with no rows still answers for the families
        its phase was built with."""
        return any(family in fams for fams in self.families)

    def with_contribution(self, contribution: RowContribution,
                          width: np.ndarray | int = 0) -> RowBlock:
        """This block with ``contribution`` appended, drawn on ``width`` (a
        family, or one family per row)."""
        w = np.asarray(width, dtype=np.int64)
        col = np.broadcast_to(w, (len(self.harmonic),))
        return RowBlock(harmonic=self.harmonic,
                        contributions=self.contributions + (contribution,),
                        width=np.column_stack([self.width, col]),
                        families=self.families
                        + (frozenset(int(f) for f in np.unique(w)),))


@dataclass(frozen=True)
class CompiledModulation:
    """A modulated phase's q at a stage: the rows frozen, q free (WP-2420).

    The rows (``hkl``, ``m``) are the merged reflection list's, frozen at
    compile like every other row; what moves inside a least-squares run is
    q, whose free and tied components are read from ``values`` at ``paths``.  So
    a row's index H + m·q, and through it its d, follow q smoothly, while the set of
    rows does not change (the frozen-per-stage invariant).  A main row has
    m = 0 and its index is H exactly, whatever q is.  The satellite position
    is de Wolff, P. M., Janssen, T. & Janner, A. (1981). *Acta Cryst.*
    A**37**, 625.

    Every reader of a row's d takes the index from
    :meth:`CompiledModel._row_index`, never from the reflection list, whose own
    is the one q had at the compile.  One reader keeps that one for the stage:
    the monomials of a Stephens width, which are exact at the next compile.

    ``paths`` names the components that move and ``axes`` their unit rows,
    (len(paths), 3).  ``exact`` is (3,), the line's fraction where a component
    is exact and zero where it moves: an exact one is read from the line and
    never from ``values``.  ``hkl`` is (N, 3) float and ``m`` (N, 1) float.
    """
    paths: tuple[str, ...]
    exact: np.ndarray
    axes: np.ndarray
    hkl: np.ndarray
    m: np.ndarray

    def key(self, values) -> tuple[float, ...]:
        """The components that move, for a memo key."""
        return tuple(float(values[p]) for p in self.paths)

    def index(self, values):
        """(N, 3): every row's index H + m·q at ``values``."""
        xp = get_backend()
        q = xp.asarray(self.exact, dtype=np.float64)
        for path, axis in zip(self.paths, self.axes, strict=True):
            q = q + values[path] * xp.asarray(axis, dtype=np.float64)
        return (xp.asarray(self.hkl, dtype=np.float64)
                + xp.asarray(self.m, dtype=np.float64) * q)


@dataclass
class CompiledPhase:
    reflections: ReflectionSet
    sites: PhaseSites
    # each atom's path base (``_atom_paths.bases``), in ``sites``' order: what
    # a decoded value of that atom is looked up under
    atom_bases: tuple[str, ...]
    # frozen evaluation windows, one (start, stop) point-index pair per
    # (emission line, reflection)
    win: np.ndarray  # (n_lines, N, 2) int
    # frozen FCJ quadrature node counts, 0 → symmetric peak
    fcj_n: np.ndarray  # (n_lines, N) int
    # one ``PhaseSites`` per emission line where a line has its own f′ + i·f″
    # (``dispersion.resolve_lines``, WP-2416), and ``sites`` itself on a line
    # that shares line 0's.  ``None`` where every line does, which keeps the
    # one-|F|² path and its bits.
    line_sites: tuple[PhaseSites, ...] | None = None
    # per-hkl integrated intensity buffer, set in lebail *and* pawley mode:
    # storage AT REST (between stages, for history/plots/exporters).  The hot
    # loop never reads it — the residual/Jacobian closures pass the intensity
    # vector explicitly through phase_peaks/evaluate, so nothing mutates
    # mid-solve (the WP-0401 purity contract; what makes Pawley/Le Bail
    # traceable by an autodiff backend).
    hkl_intensity: np.ndarray | None = None  # (N,)
    # this phase's intensity model (``schemas.common.phase_modes``, WP-2321):
    # the fit's, or "pawley" for a Pawley phase beside Rietveld phases.  Every
    # branch on where a phase's intensities come from reads this, never
    # ``CompiledModel.mode``, which stays the fit's.
    mode: str = "rietveld"
    # an hkl phase's held |F|² (``Phase.extracted_intensities``, PONKCS), one
    # per reflection of this list, read in place of the structure factor by
    # ``_nuclear_f2``; ``mode`` stays "rietveld", so the phase takes the scale,
    # Lp, absorption, texture and every column a Rietveld phase takes.  ``None``
    # for every other phase.
    f2_table: np.ndarray | None = None
    # primary-line 2θ and estimated FWHM at compile, kept for Pawley overlap
    # grouping (None outside pawley mode); on a time-of-flight bank the flight
    # time and FWHM in µs
    tt_primary: np.ndarray | None = None  # (N,)
    fwhm_primary: np.ndarray | None = None  # (N,)
    # True where no emission line's compile-time centre lies on the fitted
    # data (``PawleyBlock.off_data``; None on a phase fitted from its structure)
    off_data: np.ndarray | None = None  # (N,) bool
    # ``off_data``, and every reflection with no fitted point in any of its
    # windows, which an excluded region can leave inside the range: the fit
    # holds a number for it that no point measured.  A time-of-flight bank puts
    # no ridge on ``off_data``, so there it is the second kind alone.  On a phase holding an
    # extracted |F|² table it marks the reflections the table lacks, drawn at
    # zero (:func:`_extracted_f2`).  None on any other phase fitted from its
    # structure.
    unmeasured: np.ndarray | None = None  # (N,) bool
    # the reflections whose d agree in every cell of the setting
    # (``symmetry.lattice_coincidences``), local indices: each list is one
    # Pawley column (WP-2315, ruling R5 (b)) and one variable of a Le Bail
    # partition's Newton solve (WP-2316).  Empty in Rietveld mode and on a
    # phase whose model can tell the members apart (``_lattice_merge_groups``).
    lattice_groups: list[list[int]] = field(default_factory=list)
    # each atom's place in ``sites``, keyed by its segment of a path: what a
    # reader of a dot-path turns ``phases.0.atoms.<atom>.x`` into a row with
    atom_places: dict[str, int] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self.atom_places = {base.rpartition(".")[2]: j
                            for j, base in enumerate(self.atom_bases)}
    # March-Dollase preferred orientation: the frozen symmetry orbit of every
    # reflection (flattened; see preferred_orientation.orbit_layout) plus the
    # fixed integer axis.  None unless the phase carries a PO block in Rietveld
    # mode.  The angles the correction needs move with the cell at evaluation;
    # only these integer members are frozen for the stage.
    po_axis: np.ndarray | None = None       # (3,) int
    po_members: np.ndarray | None = None    # (M_total, 3) int
    po_seg: np.ndarray | None = None        # (M_total,) int → reflection index
    po_counts: np.ndarray | None = None     # (N,) int orbit sizes
    # the pattern does not move with r to first order at r = 1
    # (``preferred_orientation.march_flat_at_one``: a cubic orbit)
    po_flat_at_one: bool = False
    # Spherical-harmonics texture (WP-1960): the basis to the declared order,
    # the coefficients' paths in its order, and each term's weight
    # (4π/(2l+1))·k_l(ψ) at this geometry's ψ.  None unless the phase carries
    # a texture block in Rietveld mode.  The harmonics are Laue-invariant, so
    # they are evaluated at each representative hkl with no orbit average; K
    # follows the cell at evaluation, and the rest is frozen for the stage.
    tex_basis: TextureBasis | None = None
    tex_paths: tuple[str, ...] = ()
    tex_weights: np.ndarray | None = None
    # Stephens anisotropic strain: the frozen (N, 15) matrix of quartic
    # monomials h^H k^K l^L.  None unless the phase carries a microstrain
    # block.  σ²(M) = monomials @ S is the only hkl-dependent piece; the
    # d-spacings that turn it into a width move with the cell at evaluation.
    strain_monomials: np.ndarray | None = None
    # Primary extinction, frozen *out* of this stage: True when the phase's
    # ``extinction`` is exactly 0 — where Sabine's E is identically 1 — and no
    # path this stage can move reaches it.  Then E is a multiply by ones, and
    # the Laue factor that builds it is pure cost: measured 1.2 s of
    # ``sabine_extinction`` plus 0.79 s of ``_laue_and_deriv`` in a 17.5 s fit
    # where extinction was never freed (WP-1109, on GSAS-II's six-term series;
    # the closed form of WP-2044 is 1.3x faster on 10^4 reflections).
    #
    # This is the frozen-per-stage invariant, not a branch on θ: the decision
    # is taken at compile from a value that provably cannot change before the
    # next compile, so the residual it produces is exactly the one the
    # ungated path produces and stays as smooth.  False is the honest default
    # — "no gate was established" — so a CompiledPhase built without the
    # analysis simply evaluates the chain as before.
    skip_extinction: bool = False
    # FCJ node memo (WP-0605 task 0): {(il, k, variant) → (2θ, S/L, H/L,
    # 2φ_q, ω_q)}, each slot reused iff the three inputs compare bit-equal —
    # see ``_cached_fcj_nodes`` for why this is input equality rather than a
    # stage-scoped dirty flag, and why a hit can never be stale.  None (no FCJ
    # nodes this stage) keeps the hot loop exactly as before; numpy path only.
    fcj_cache: dict[tuple[int, int, int], tuple] | None = None
    # Compile-frozen index planes for the batched derivative bases (WP-1112).
    # Always built at compile — the layout is a few index arrays plus one
    # (R, w_max) gather of the frozen grid, and the batched build is the only
    # ``derivative_bases`` there is.
    batch: BatchLayout | None = None
    # Scalar-chain memo (WP-1109): {slot → (key, value)}, one slot per block of
    # ``phase_peaks`` that depends on a small set of decoded scalars, reused iff
    # the key compares bit-equal.  Same contract as ``fcj_cache`` one rank up —
    # input equality, never a dirty flag, so a hit cannot be stale and a reuse
    # is not a reordered accumulation — and it exists for the same reason:
    # ``_peak_chain_column`` re-runs the whole of ``phase_peaks`` once per
    # Jacobian column, at a θ where most of those blocks did not move.  A
    # column perturbing a Biso leaves the cell block alone; one perturbing the
    # profile width leaves both the cell block and |F|² alone.  ``None`` keeps
    # the hot loop exactly as it was; numpy path only, for the reason the FCJ
    # memo is numpy-only.
    scalar_cache: dict[str, _MemoSlot] | None = None
    # WP-1326.  ``satellites`` is the second ReflectionSet, frozen at stage
    # compile beside the nuclear one, kept whole so a caller can ask what was
    # generated and from which k; ``reflections`` above is the **merge** of the
    # two, because every consumer downstream — the frozen windows, the FCJ node
    # counts, the Le Bail partition, the Pawley block, the tick list, the
    # observation count — is written over "the phase's reflections" and a
    # satellite is one of those.  ``nuclear_mask`` is (N,) 1.0/0.0 over the
    # merged list and is what makes a Rietveld stage contribute exactly zero at
    # a satellite (``_nuclear_f2``).  Both ``None`` for a phase with no
    # propagation vector, which is what keeps that phase bit-identical.
    satellites: ReflectionSet | None = None
    nuclear_mask: np.ndarray | None = None
    # WP-1327.  ``magnetic`` is the frozen per-atom magnetic data — the axial
    # matrices ε·det(R)·R on the *nuclear* operation subset, the form-factor
    # ion and g, the moment frame — and ``None`` for every phase without a
    # moment, which is what keeps that phase bit-identical.  The three
    # ``mag_*`` arrays are the frozen Laue orbit of every reflection
    # (``preferred_orientation.orbit_layout``, the same flattened shape the
    # March-Dollase correction averages over): |F_⊥|² is *not* constant over
    # that orbit, because the moment direction breaks the Laue symmetry, so
    # the magnetic intensity is its **average** and not one representative's
    # value times a multiplicity.
    #
    # ``nuclear_mask`` above is also set for a magnetic phase, and for a
    # different reason than a satellite: a k = 0 magnetic space group puts
    # intensity on the reciprocal-lattice points the parent's glide and screw
    # operations forbid, those rows are added to the reflection list
    # (``magnetic_reflections``), and the nuclear structure factor there is
    # identically zero by the absence condition — so the mask is exact
    # arithmetic rather than a tolerance.
    magnetic: MagneticSites | None = None
    # ``nuclear_absent`` is (N,) bool for a magnetic phase, ``None`` otherwise:
    # the rows on which the stated magnetic group leaves **no** nuclear
    # structure factor, whatever the moments — the ``nuclear_mask`` zeros, and
    # the rows an anti-centring forbids (``anti_centring_absences``; a k ≠ 0
    # supercell's magnetic reflections, which the mask leaves at 1.0).  Read
    # by ``report.magnetic._magnetic_fraction`` only, so that a magnetic-only
    # line stays magnetic-only at zero moments, where a Le Bail or Pawley fit
    # still extracts its intensity (#1493).  Nothing in the forward model
    # reads it.
    nuclear_absent: np.ndarray | None = None
    mag_members: np.ndarray | None = None   # (M_total, 3) int
    mag_seg: np.ndarray | None = None       # (M_total,) int → reflection index
    mag_counts: np.ndarray | None = None    # (N,) int orbit sizes
    # WP-1343.  The **second frozen family**: the windows, FCJ node counts and
    # batch layout of the *magnetic* component, sized from the widths this
    # stage can reach with ``magnetic_lor_size``/``magnetic_lor_strain`` added
    # in.  A broader component needs its own window range and its own node
    # count, and both are frozen per stage exactly as the nuclear ones are.
    #
    # ``None`` is the **off state, and it is a structural skip rather than two
    # floats agreeing**: with both magnetic width terms at zero and no path
    # this stage can move them off it, the two components have identical
    # widths, so no second family is built, ``phase_peaks`` reads
    # ``_total_f2`` and the phase reaches the same arithmetic in the same
    # order as it did before this WP.  That is what makes bit-identity at the
    # default a property of the code path.
    #
    # ``skip_extinction`` is the precedent, with one deliberate difference.
    # That gate needs ``gate_off_states`` (``moving_paths is not None``)
    # because its off state is "don't skip", so a caller that makes no claim
    # is safe by default.  Here the off state is *this* skip, so requiring a
    # claim would build the second family for every plot, replay and public
    # ``compile_model`` call and split a draw that need not be split —
    # numerically equal but not bit-identical, since (a+b)·Ω and a·Ω + b·Ω are
    # not the same doubles.  So the gate reads the two **values** plus
    # ``moving_paths`` when it is given, and the hazard that creates — a
    # caller freeing a magnetic width against a model compiled with no claim,
    # whose column would then be identically zero — is closed loudly one rank
    # up, in ``optimize.least_squares.run_least_squares``, rather than left to
    # be discovered.
    win_mag: np.ndarray | None = None       # (n_lines, N, 2) int
    fcj_n_mag: np.ndarray | None = None     # (n_lines, N) int
    batch_mag: BatchLayout | None = None
    # (N,) bool, beside ``win_mag``: the rows the magnetic family covers,
    # those with a Laue-orbit member the magnetic group lets scatter
    # (``scattering.magnetic_family_rows``).  Every other row's magnetic
    # window is empty, because F_⊥ is zero there by symmetry.  Frozen at
    # compile with the windows; ``window_sizing`` reads it so that a re-sizing
    # of the family never re-opens a row the compile closed.
    mag_rows: np.ndarray | None = None
    # WP-2107.  The phase's peak equations by target, and the frozen frame
    # (hkl, multiplicity, orbit images, harmonic coefficients) they are
    # evaluated on.  ``None`` is exactly off: a phase declaring none reaches
    # every expression below as it always did.
    peq: PhasePeakEquations | None = None
    # WP-2317 R7.  The movement-slack shape the stage sized this phase's
    # windows with (``window_slack_shape``), one row per emission line, so
    # ``window_sizing`` reapplies the compile's rule at other widths.  ``None``
    # is the uniform ``CompiledModel.window_slack_deg``: a caller's declared
    # slack, a compile making no claim, or a phase a shift equation moves.
    window_slack_shape: np.ndarray | None = None  # (n_lines, N)
    # whether that slack came out under the uniform one at any reflection.
    # False where every window sits at the cap (peaks 0.1 deg wide, a free
    # zero), so a compile on the uniform slack draws the same windows
    slack_below_uniform: bool = False
    # WP-2380.  The phase's row block: every reflection row labelled by its
    # harmonic, one contribution per scattering kind, and the width family
    # each contribution draws on (:class:`RowBlock`).  ``compile_model``
    # always fills it; ``None`` is a phase built elsewhere, which
    # ``CompiledModel._rows`` reads as the nuclear contribution alone over
    # ``nuclear_mask``.  ``satellites``, ``nuclear_mask`` and ``batch_mag``
    # above keep their values for the readers outside the forward model:
    # ``nuclear_mask`` is the block's nuclear support, the same array.
    rows: RowBlock | None = None
    # WP-2420.  A modulated phase's q, whose components move every satellite row's
    # index during a run (:class:`CompiledModulation`); ``None`` on every
    # other phase, whose positions read ``reflections.index`` as before.
    modulation: CompiledModulation | None = None


@dataclass
class CompiledModel:
    """Everything frozen for one refinement stage + fast evaluation buffers."""

    tt: np.ndarray          # fit grid (in-range points only), deg 2θ
    y_obs: np.ndarray
    sigma: np.ndarray
    tt_min: float
    tt_max: float
    wavelength: float                 # primary line, used for tick positions
    #: λ of each emission line **at stage compile**, in Å.  This is the value
    #: the frozen discreteness was sized from — the reflection list, the point
    #: windows and the FCJ node counts all come from it — and it is what a
    #: caller outside the hot loop (plot, exporter, tick list) reads.  It is
    #: *not* what the residual uses when a wavelength is free: λ is a row of θ
    #: since WP-1134, so :meth:`line_lambdas` reads the decoded values and
    #: falls back to this tuple.  A free λ therefore moves peaks inside a stage
    #: while the windows stay put, which is the same bargain the cell already
    #: strikes — legitimate while the motion is small against the window slack,
    #: and it is (215 ppm of λ is 0.09° at 2θ = 150° with a 0.30° FWHM).
    line_wavelengths: tuple[float, ...]
    # Which emission lines are *declared monochromator harmonics*, line index →
    # order n (schemas.instrument.Harmonic).  Frozen here rather than inferred
    # downstream from λ_i/λ_0 ≈ 1/n, because the declaration is a fact about the
    # beam and a ratio is a coincidence: a genuine second wavelength half the
    # primary would be indistinguishable.  Empty on every source that declares
    # none, which is every source built before harmonics existed — nothing in
    # the forward model reads it (a harmonic *is* an emission line and needs no
    # special case), so it exists only for the post-fit HARMONIC_HELD
    # diagnostic, which has to name the order it is reporting.
    harmonic_orders: dict[int, int]
    #: ``Source.kind`` of the pattern this model was compiled for.  Nothing
    #: in the forward model reads it (the radiation's own arithmetic — form
    #: factors or scattering lengths, polarisation — is compiled into the
    #: phases); it is frozen here for the post-fit readers that must ask
    #: *which* radiation, the Brindley microabsorption µ among them (#543).
    source_kind: str
    geometry_kind: str
    radius_mm: float | None
    # dimensionless µ·R of a packed capillary, resolved once at compile from
    # Geometry.mu_r or the composition estimate.  A *frozen scalar*, never a θ
    # entry: the Rouse transmission factor is exactly a constant times
    # exp(c·sin²θ), so a refinable µR would be an exactly singular direction
    # alongside the phase scale and Biso (model/absorption.py).  0.0 means the
    # correction is the exact identity.  A itself is not frozen — it follows
    # 2θ_Bragg, which moves with the cell.
    mu_r: float
    # dimensionless µ·t of a flat specimen, resolved once at compile the same
    # way and for the same reasons (model/absorption.py).  ``None`` means the
    # thick-specimen assumption — ITC case (1a), A = 1/2µ with no θ, exactly
    # degenerate with the phase scale — which is what this package modelled
    # before WP-0508 and what a reflection geometry without a thickness still
    # models.  0.0 is a *legal transmission* specimen (non-absorbing plate,
    # sec θ footprint only) and an illegal reflection one, so the two cases
    # cannot share the "0 means off" convention the rest of the model uses.
    mu_t: float | None
    # an automatic divergence slit multiplies every Bragg intensity by sin θ
    # (model/divergence_slit.py); frozen, as the geometry kind is
    automatic_slit: bool
    mode: Mode
    phases: list[CompiledPhase]
    fixed_background: np.ndarray | None  # sampled on tt, or None
    # the background is linear in its parameters: y_bkg = Σ values[path]·row
    # (Chebyshev or B-spline rows + optional 1/x air term — exact Jacobian
    # columns either way)
    bkg_paths: tuple[str, ...]
    bkg_design: np.ndarray  # (len(bkg_paths), n_points)
    # P-spline smoothness penalty: extra residual rows w·D₂·c, the weight w
    # (√λ, times √m/σ̄ under ``lambda_units="dimensionless"``) already folded in
    # (columns aligned with bkg_paths); None for penalty-free backgrounds
    bkg_penalty: np.ndarray | None
    #: Whether :attr:`sigma` came from the file's own esd column, or from the
    #: Poisson fallback ``√max(y,1)``.  The fact travels with the σ it
    #: describes, because by the time anything downstream holds a
    #: ``CompiledModel`` the two are the same array of floats and the branch
    #: cannot be taken again: ``sig()`` already took it.  ``data.sigma is not
    #: None`` is the test at this rank, the ``PatternData``-level peer of
    #: ``DataRef.has_sigma`` (``background/diagnostics.py``).
    #:
    #: It changes no number here.  What it changes is what a renderer may
    #: *call* Δ/σ, which is what the fit minimised either way (WP-1029).
    #: ``None`` is no claim made rather than a claim of no σ — a defaulted
    #: ``False`` would answer a question nothing asked (WP-1076) — and
    #: :func:`compile_model` always states it.
    sigma_measured: bool | None
    # Explicit additive background peaks (schemas.instrument.HumpComponent):
    # one (position, height, fwhm) path triple per declared peak, in list order.
    #
    # **The count is frozen; the positions and widths are not.**  How many peaks
    # there are is discrete, so it is fixed here at stage compile like the hkl
    # list and the window ranges; where a peak sits and how wide it is are
    # smooth, so they are read from the θ-decoded values on every call.  That is
    # the frozen-per-stage discreteness invariant applied to a new object, not
    # an exception to it.
    #
    # Deliberately **not** part of ``bkg_paths``: those name a *linear* block
    # (y = coeffs @ bkg_design), which is what makes their Jacobian columns
    # exact design rows and what the VarPro identity rests on.  A peak is
    # nonlinear in its position and width, and a nonlinear path in ``bkg_paths``
    # would take the "y is linear in this coefficient" branch of
    # ``_make_jacobian`` and get a silently wrong column.  The design matrix is
    # untouched; the peak sum is added after it.  A test asserts the two path
    # sets are disjoint.
    component_paths: tuple[tuple[str, str, str], ...] = ()
    #: A manual background's placed points, °2θ, in the order of its heights'
    #: paths in ``bkg_paths``; ``None`` for every other kind.  Read by the
    #: report's held-point check (``refine._background_point_diagnostics``),
    #: which needs where each height sits and holds only the compiled model.
    bkg_points: tuple[float, ...] | None = None
    # Declared sharp peaks (schemas.instrument.PeakComponent), the *other* half
    # of the same seam.  They are here and not in ``component_paths`` because
    # the two members land in different places and that difference is the
    # contract's clause 2: a hump joins the reported background, a peak does
    # not.  ``compile_model`` partitions ``Instrument.extra_components`` by
    # ``model.components.COMPONENT_AGGREGATE``, which is read, never inferred.
    #
    # The consequence a caller sees: a peak's curve is **not** in
    # ``background()``, so it is not in ``result.y_background`` and not drawn as
    # background anywhere — and its subtraction from the Le Bail/Pawley net is
    # therefore not free, the way a hump's is.  It is done explicitly at both
    # nets, which is the whole of clause 3 for this member.
    peak_components: tuple["CompiledExtraPeak", ...] = ()
    # peak shape frozen for the stage: "tchz_pv" (default pseudo-Voigt) or
    # "voigt" (true Gaussian⊗Lorentzian via the shared Faddeeva w(z)).  A
    # compile-time structural constant, never a θ entry — the width parameters
    # (U,V,W,X,Y and phase size/strain) are identical for both shapes.
    shape: str = "tchz_pv"
    # The monochromator box (WP-2324) frozen for the stage: True when the
    # instrument declares box_a/box_b and either is nonzero or can move this
    # stage (``compile_model``).  Off, every profile site runs the code it ran
    # before the term existed, so the off state is the pre-WP-2324 arithmetic
    # rather than a box of width zero.  On, each line's box width
    # b = |box_a + box_b·tanθ| is read off its drawn position
    # (:meth:`box_widths`) and every Ω is ``profiles.box.pv_box``.
    box: bool = False
    # Surface-roughness model frozen for the stage: "suortti", "pitschke" or
    # None when the instrument carries no block.  Compile-time structural, like
    # ``shape`` and ``geometry_kind`` — never a θ entry, so the branch on it
    # never sees a decoded value and the residual stays smooth (WP-0502).
    roughness: str | None = None
    # Pawley intensity block (per-hkl intensities as free parameters, appended
    # to θ outside the ParameterTable); None outside pawley mode.
    pawley: "PawleyBlock | None" = None
    # Soft-restraint rows (bond/angle/value), frozen per stage; None when no
    # phase declares any (Rietveld-only — see compile_model).  They sit below
    # the data/penalty/Pawley rows in the residual, in the covariance but out
    # of Rwp/DW/Bérar-Lelann (WP-0406).
    restraints: "CompiledRestraints | None" = None
    # c_w of McCusker eq (7) for this stage: every restraint row is multiplied
    # by √c_w, so S_G as a whole is weighted by c_w against the diffraction
    # data (WP-1074).  A compile-time scalar, like ``shape`` and ``mu_r`` and
    # for the same reason — a schedule changes it *between* stages, never
    # within one.  1.0 is the identity.
    #
    # It is applied where the rows are assembled — ``restraint_residual`` here
    # and the analytic block in ``optimize.least_squares`` — and deliberately
    # NOT on the compiled items or inside ``restraints.restraint_partials``:
    # ``model.geometry`` calls that function with sigma = weight = 1 precisely
    # to get unweighted ∂(distance or angle)/∂p, and every reported geometry
    # esd is built from them.  Scaled there, all of them would come back ×√c_w
    # with no test failing that a reader would connect to the change.
    restraint_weight_scale: float = 1.0
    # The area fraction this compile's windows drop, as ``compile_model``
    # resolved it, and so also which FCJ node rule ran (WP-2002).  The
    # FitReport reads it to know which precision it was handed
    # (``report._reading_models``).
    window_area_tol: float | None = None
    # The absolute capture slack a window half-width carries where the slack
    # is uniform, as ``compile_model`` resolved it (``WINDOW_MIN_DEG`` unless a
    # stage set ``window_slack_deg``), so ``rewindow`` sizes by the compile's
    # rule.  A phase carrying ``window_slack_shape`` is sized by that instead
    # (WP-2317 R7), and this is then its ceiling.
    window_slack_deg: float = WINDOW_MIN_DEG
    # WP-2107.  The instrument's ``shift`` equation, which moves every phase's
    # peaks and reads only the angle, so it sits in ``_position_shift_deg``
    # beside the zero and the geometry's shifts.  ``None`` is exactly off.
    inst_shift: CompiledPeakEquation | None = None
    # WP-2351.  The instrument's ``tail_extent`` equation: the signed extent
    # m of the one-sided exponential every line is convolved with
    # (``profiles.tail``), read at each reflection's drawn 2θ
    # (:meth:`tail_extents`).  ``None`` is exactly off: every profile site
    # then runs the code it ran before the term existed.  It moves no
    # position, so the readers of :attr:`inst_shift` (the shift, its memo key,
    # the generation window) do not read it.
    inst_tail: CompiledPeakEquation | None = None
    # The origin restraint of a ``Phase.floating_origin = "centroid"`` phase
    # (WP-1912, Flack & Schwarzenbach 1988; ``model.origin``): one row per
    # direction this solve's free set can slide the phase along.  ``None``
    # everywhere else, and then no row exists.  Written by the stage runner
    # (``model.origin.compile_origin``) once the stage's free set is final, since
    # the rows depend on it and ``compile_model`` sees only what may move; so
    # frozen per solve, never per evaluation.  Its own block below the soft
    # restraints, and deliberately NOT scaled by ``restraint_weight_scale``:
    # c_w = 0 silences the restraints the caller declared, never the origin.
    origin: "CompiledOrigin | None" = None
    # Which σ rule weighted the fitted channels, counted over this compile's own
    # window (``PatternData.sigma_rule``, WP-1952): what
    # ``RefinementResult.sigma_rule`` carries.  ``None`` only on a model built
    # without ``compile_model``.
    sigma_rule: SigmaRule | None = None
    # What the reader repaired or noticed in the file (``PatternData.diagnostics``,
    # WP-2304), carried so the result builder can hand it on: by then the
    # pattern itself is out of reach.  Empty on a pattern built by hand.
    reader_notes: tuple = ()
    # What the file states about the measurement (``PatternData.metadata``) and
    # the caller's own word on the Kβ optic (``Source.kbeta``), carried for the
    # same reason: the result builder compares them with the values the fit held
    # (WP-2425).  Nothing in the model reads either.
    file_states: dict[str, str] = field(default_factory=dict)
    source_kbeta: str | None = None
    # Whether the fitted channels' σ are one value, read before a measured
    # background widens them: what settles ``PATTERN_SIGMA_CONSTANT`` once a
    # caller's own σ varies (WP-2304).  ``None`` only on a model built without
    # ``compile_model``.
    sigma_uniform: bool | None = None
    meta: dict = field(default_factory=dict)

    # ------------------------------------------------------------------
    # the axis-blind view, shared with the time-of-flight model
    # ------------------------------------------------------------------
    #: Which abscissa this model's grid carries — the discriminator a shared
    #: consumer branches on, spelled as ``PatternData.axis`` spells it.  A
    #: ``ClassVar``, because this class *is* the constant-wavelength arm:
    #: ``model.forward_tof.CompiledTOFModel`` is the other one and says
    #: ``"tof"``.
    axis: ClassVar[str] = "two_theta"

    @property
    def grid(self) -> np.ndarray:
        """The fit abscissa as measured — degrees here, µs on the TOF model.

        The four members below are the axis-blind view: a consumer that
        windows, masks, plots or counts channels reads these and works on
        either arm, while a consumer that does trigonometry reads ``tt`` and is
        refused by name on the other one.  They cost nothing here — ``grid``
        *is* ``tt`` — and they are what makes the seven point counts in
        ``optimize.least_squares`` and the row layout in ``model.rows``
        radiation-blind rather than seven copies of ``len(model.tt)``.
        """
        return self.tt

    @property
    def x_min(self) -> float:
        return self.tt_min

    @property
    def x_max(self) -> float:
        return self.tt_max

    @property
    def n_points(self) -> int:
        """Channels in the fit grid — the algorithm's N, on either axis."""
        return len(self.tt)

    # ------------------------------------------------------------------
    def background(self, values: dict[str, float]) -> np.ndarray:
        """The whole declared background: the linear block plus any peaks.

        One authority, and that is what makes the peaks compose: ``evaluate``,
        the Le Bail/Pawley partition net, ``report.texture``, ``viz.live`` and
        ``result.y_background`` all call this, so a declared peak is subtracted
        from the partition and drawn as background everywhere without any of
        them knowing it exists.  Empty ``component_paths`` leaves the body
        bit-identical to the pre-peak one — the loop does not run.
        """
        return background_curve(self.tt, self.bkg_paths, self.bkg_design,
                                self.fixed_background, self.component_paths,
                                values)

    def peak_component_prefixes(self) -> frozenset[str]:
        """Dot-path prefixes of the components that are **not** background.

        One spelling, because two consumers must partition the declared
        components the same way: ``background_absorption`` excludes exactly
        these and ``extra_peak_absorption`` takes exactly these, and a set that
        disagreed between them would count a component twice or not at all —
        which is the failure clause 2 of the member contract exists to prevent,
        reaching a statistic instead of a curve.
        """
        return frozenset(f"instrument.extra_components.{pc.index}."
                         for pc in self.peak_components)

    def extra_peak_tick_positions(self, values: dict[str, float]) -> list[float]:
        """Where every declared sharp peak's emission-line images sit, in °2θ.

        The tick half of the member contract's clause 2, written once because
        **two** result builders owe it: ``refine._build_result`` and
        ``joint.JointRefinement._build_result``, through their one
        tick builder ``refine._tick_rows`` (WP-2028).  A copy in each is how a
        joint fit ends up reporting a declared peak as an unindexed impurity
        while a single-pattern fit does not — the ``ticks`` failure this
        exists to prevent, one surface over.

        **No zero shift**, unlike a phase's ticks: the centre is the *apparent*
        position by declaration and carries its own aberrations
        (:class:`~rietx.schemas.instrument.PeakComponent`), so adding the
        specimen's shift would move a tick off the peak the model drew.

        Sorted, and empty when nothing is declared — so a caller writes the
        reserved key only when there is something to put under it.
        """
        out: list[float] = []
        for pc in self.peak_components:
            centre = values[pc.paths["center"]]
            reach = len(pc.lam_ratio) if pc.all_lines else 1
            for il in range(reach):
                pos_l = _line_image_deg(centre, float(pc.lam_ratio[il]), np)
                if np.isfinite(pos_l):
                    out.append(float(pos_l))
        return sorted(out)

    def extra_peak_curve(self, values: dict[str, float]):
        """Every declared sharp peak, summed on the fit grid.

        Zeros when none is declared, and the empty case is *exactly* off: the
        loop does not run and the array is the additive identity, so a model
        that declares no peak is bit-identical to the pre-1103 one.

            y(2θ) = Σ_peaks Σ_lines A·g_l · pV(2θ − 2θ_l; Γ, η)

        with ``g_l = w_l · Lp(2θ_l)/Lp(2θ_0)`` the line gain and 2θ_l the Bragg
        image of the declared centre.  The gain is the *measured* form, not the
        bare weight: each line diffracts at its own Bragg angle so it carries
        its own Lorentz-polarisation factor, and holding the bare weight instead
        biases the fitted primary position (−2e-4° and −0.26 mean σ pull on lab
        Cu Kα LaB6, WP-1018; :mod:`rietx.indexing.peakfit` states the same
        arithmetic for the same reason).  Line 0's weight is structurally locked
        at 1 and its own ratio is 1, so ``area`` is the primary line's area.

        **No FCJ.**  The axial divergence of whatever is making this peak is not
        the specimen's, so applying the specimen's asymmetry would be worse than
        applying none; the symmetric pseudo-Voigt is the honest simple model and
        the WP says so as a non-goal rather than as an oversight.

        Windowed, with the window frozen at compile — see
        :class:`CompiledExtraPeak` for why sizing it from bounds is what makes
        the frozen-per-stage invariant hold without any free-path analysis.
        """
        xp = get_backend()
        y = xp.zeros_like(xp.asarray(self.tt, dtype=np.float64))
        if not self.peak_components:
            return y
        tt = xp.asarray(self.tt, dtype=np.float64)
        pol = values["instrument.polarization"]
        for peak in self.peak_components:
            center = values[peak.paths["center"]]
            area = values[peak.paths["area"]]
            gamma = values[peak.paths["fwhm"]]
            eta = values[peak.paths["eta"]]
            lp0 = lorentz_polarization(center, pol)
            n_lines = 1 if not peak.all_lines else len(peak.weight_paths)
            for il in range(n_lines):
                i0, i1 = int(peak.win[il, 0]), int(peak.win[il, 1])
                if i1 <= i0:
                    continue
                pos = _line_image_deg(center, float(peak.lam_ratio[il]), xp)
                gain = values[peak.weight_paths[il]]
                if il:
                    gain = gain * (lorentz_polarization(pos, pol) / lp0)
                prof = pseudo_voigt(tt[i0:i1] - pos, gamma, eta)
                # ``window_add`` is THE scatter op (backend/api.py): the index
                # range is a frozen constant but the values are θ-derived, and
                # a traced backend has no in-place write
                y = xp.window_add(y, i0, i1, area * gain * prof)
        return y

    def instrument_fwhm_deg(self, two_theta, values: dict[str, float]):
        """Instrumental resolution FWHM (deg 2θ) at arbitrary 2θ.

        The **instrument** half of the profile only — Caglioti U,V,W and the
        Lorentzian X,Y through the TCH mixing, with no phase size/strain terms —
        because it answers a question about the *goniometer*: "how narrow can a
        real reflection be here?".  That is the scale a background peak's width
        is read against (``RefinementResult.hump_width_ratios``), and
        it must not depend on which phase one happens to ask about.  It reads
        the TCH quintic under either shape, so under ``"voigt"`` it sits up to
        0.43 % from :meth:`peak_fwhm`'s Olivero-Longbothum width (WP-1926): a
        scale, not a reported width.

        Evaluate-only and off the hot path: plain floats in, the shared
        ``profiles`` functions through the active backend.
        """
        xp = get_backend()
        theta = xp.asarray(np.asarray(two_theta, dtype=np.float64) * 0.5)
        gamma_g = gaussian_fwhm(theta, values["instrument.profile.u"],
                                values["instrument.profile.v"],
                                values["instrument.profile.w"])
        gamma_l = lorentzian_fwhm(theta, values["instrument.profile.x"],
                                  values["instrument.profile.y"])
        gamma, _eta = tch_gamma_eta(gamma_g, gamma_l)
        return gamma

    def penalty_residual(self, values: dict[str, float]) -> np.ndarray | None:
        """w·D₂·c rows appended to the residual (P-spline smoothness; the
        frozen weight w is ``bkg_penalty``'s, see that field)."""
        return background_penalty_rows(self.bkg_penalty, self.bkg_paths, values)

    def _position_shift_deg(self, theta: np.ndarray, tt_bragg: np.ndarray,
                            values: dict[str, float], *, equation: bool = True
                            ) -> np.ndarray | float:
        """Detector-space peak shifts beyond the Bragg angle (zero + geometry).

        Evaluated unconditionally: s = 0 and t = 0 contribute an exact ±0
        shift (purity refactor (b) — no branching on θ-decoded values; the
        geometry check is compile-time structural and may stay).
        ``equation=False`` leaves out the instrument's shift equation, giving
        the 2θ that equation reads (:meth:`instrument_equation_partials`).
        """
        shift = values["instrument.zero_shift"]
        if self.geometry_kind == "bragg_brentano":
            s = values["instrument.geometry.sample_displacement"]
            shift = shift + displacement_shift_deg(theta, s, self.radius_mm)
            t = values["instrument.geometry.sample_transparency"]
            shift = shift + transparency_shift_deg(tt_bragg, t)
        elif self.geometry_kind == "debye_scherrer" and self.radius_mm:
            # McCusker eq (4).  Unconditional inside the branch for the same
            # reason as the flat-plate pair: a = b = 0 contributes an exact ±0.
            # The radius test *is* structural — a capillary instrument with no
            # declared R cannot carry a non-zero offset (Geometry's validator)
            # and cannot free one (ParameterTable), so both offsets are
            # identically 0 here and skipping the term changes no number.
            shift = shift + capillary_displacement_shift_deg(
                tt_bragg,
                values[f"instrument.geometry.{CAPILLARY_OFFSETS[0]}"],
                values[f"instrument.geometry.{CAPILLARY_OFFSETS[1]}"],
                self.radius_mm)
        if self.inst_shift is not None and equation:
            # WP-2107: the instrument's equation reads the Bragg θ (radians)
            # and the 2θ every term above has already moved the peak to
            xp = get_backend()
            shift = shift + evaluate_angle(
                self.inst_shift, values, theta=xp.radians(theta),
                two_theta=tt_bragg + shift)
        return shift

    def generation_window(self, values: dict[str, float]) -> tuple[float, float]:
        """:func:`generation_window` at ``values``: the Bragg 2θ to enumerate over.

        The window :func:`compile_model` froze this model's reflection list
        over, re-taken at ``values`` (zero, geometry shift and line
        wavelengths), for a builder that enumerates its own list at the
        current state: the satellite report arm's lattice, satellite and
        centring-forbidden positions.  Returned at ``min(line_lambdas)``.
        """
        tail = None
        if self.inst_tail is not None:
            # the compile's tail reach (WP-2351), at ``values``
            def tail(tt):
                return self._tail_extent_at(tt, values)
        return generation_window(
            self.tt_min, self.tt_max, values["instrument.zero_shift"],
            self.line_lambdas(values),
            lambda theta, tt_bragg: self._position_shift_deg(theta, tt_bragg,
                                                             values),
            tail)

    def apparent_two_theta(self, tt_bragg: np.ndarray,
                           values: dict[str, float], *, phase: int | None = None,
                           d=None) -> np.ndarray:
        """Where a reflection at Bragg angle ``tt_bragg`` is drawn, in °2θ.

        The Bragg angle plus :meth:`_position_shift_deg`.  Pass one emission
        line's angles at a time: each line has its own θ, so a Kα2 image takes
        a different shift from its Kα1 partner.

        ``phase`` adds that phase's ``shift`` equation (WP-2107), and then
        ``tt_bragg`` must be the phase's own reflection list at one line, since
        the equation reads each reflection's indices.  ``d`` is that list's
        d-spacings, taken off the cell when not given.  A caller holding angles
        that are no reflection list (the satellite report's lattice) passes no
        phase and reads the pattern level.

        It is one function because the forward model and every builder of a
        position owe each other the same answer to *where is the peak*.  The
        three tick builders reach it through :meth:`reflection_positions`, and
        ``report.satellites`` calls it directly for its lattice and satellite
        positions.  They added the zero shift alone until WP-1908, so a fit
        with a refined displacement drew its ticks off its own peaks by
        2·s·cosθ/R (0.26° at 27° for s = 0.5 mm on a 217.5 mm circle) while
        the calculated curve sat on the data.
        """
        drawn = tt_bragg + self._position_shift_deg(0.5 * tt_bragg, tt_bragg,
                                                    values)
        peq = None if phase is None else self.phases[phase].peq
        if peq is None or not peq.has("shift"):
            return drawn
        return drawn + self.phase_term(phase, "shift", values, tt_bragg, d=d,
                                       drawn=drawn)

    def reflection_positions(self, ip: int, values: dict[str, float]
                             ) -> tuple[np.ndarray, np.ndarray]:
        """Every reflection of phase ``ip``, at each emission line's drawn angle.

        Returns ``(pos, hklm)``: the apparent 2θ of every reflection for line 0,
        then for line 1, and so on, and the ``(H, m)`` of each row.  The two are
        the same length and paired by index, because one reflection list serves
        every line and so its Miller indices are that list tiled once per line
        (a satellite is labelled by its order, WP-1326).  Callers filter, sort
        and cap both arrays through one index, never one at a time.

        This is the one place that walks a phase's cell, lines and positions
        for a tick.  ``refine._build_result``, ``joint.JointRefinement
        ._build_result`` and ``viz.snapshot.stage_ticks`` each carried their
        own copy until WP-1908's review, and a copy is how a builder forgets
        the shift.  The first two now share ``refine._tick_rows`` (WP-2028).
        A time-of-flight axis owes a twin here, not a fifth walk.  Positions come
        from :meth:`apparent_two_theta`, so they are where the model draws each
        peak.  The satellite report's lattice enumerates differently and calls
        :meth:`apparent_two_theta` itself.  The wavelengths are
        :meth:`line_lambdas`, as in :meth:`phase_peaks`, so a refined λ moves
        the ticks with the peaks rather than leaving them at the compile-time
        value.
        """
        rows = [drawn for _bragg, drawn in self.reflection_angles(ip, values)]
        pos = np.concatenate(rows) if rows else np.array([])
        hklm = (np.tile(self.phases[ip].reflections.hklm, (len(rows), 1))
                if rows else np.zeros((0, 4), dtype=np.int64))
        return pos, hklm

    def reflection_angles(self, ip: int, values: dict[str, float]
                          ) -> list[tuple[np.ndarray, np.ndarray]]:
        """``(bragg, drawn)`` 2θ of every reflection of phase ``ip``, per line.

        The walk :meth:`reflection_positions` takes, with the Bragg angle kept
        beside the drawn one.  A reader that judges an intensity correction
        needs both (WP-1976): the forward model evaluates absorption and
        roughness at the Bragg angle, while the pattern shows the reflection
        at the drawn one.
        """
        cp = self.phases[ip]
        cell = tuple(values[f"phases.{ip}.cell.{k}"]
                     for k in ("a", "b", "c", "alpha", "beta", "gamma"))
        d = d_spacings(self._row_index(cp, values), *cell)
        out = []
        for lam in self.line_lambdas(values):
            bragg = two_theta_deg(d, lam)
            out.append((bragg, self.apparent_two_theta(bragg, values, phase=ip)))
        return out

    def _absorption(self, tt_bragg: np.ndarray) -> np.ndarray | float:
        """Specimen absorption transmission A(θ) for this geometry, or exactly 1.0.

        One seam, three geometries (:mod:`rietx.model.absorption`): the Rouse
        cylinder for a capillary, ITC case (2) for a finite-thickness flat
        reflection specimen, ITC case (3a) for symmetric transmission.  The
        branch is on *compile-time structural* state only — the geometry kind
        and a frozen scalar — so no θ-derived value is ever branched on and the
        residual stays smooth for FD/autodiff Jacobians.

        **Every hand-written analytic intensity column must apply this too.**
        A is a plain multiplier on the same product ``phase_peaks`` builds, and
        unlike extinction it does not depend on |F|², r or any refined
        parameter — so a coordinate/ADP/PO move chains through it unchanged and
        the column is simply scaled.  Omit it in one of those builders and that
        column is silently wrong by A (a factor of ~5 at µR = 1, and a factor of
        3 across the pattern at µt = 0.2) while the finite-difference columns
        stay right, which converges happily to the wrong structure.
        ``test_absorption.py`` guards this for every geometry.

        Returns the scalar ``1.0`` when off so the multiply is a no-op the
        backends do not even trace.  "Off" differs by geometry and that is
        deliberate: no capillary µR, or a flat specimen with no declared
        thickness (the thick limit, which has no θ-dependence to correct).

        An automatic divergence slit's sin θ rides on this seam too: it is the
        same kind of factor, a frozen fact of the flat reflection geometry that
        multiplies every Bragg intensity and depends on θ alone.
        """
        a = self._specimen_absorption(tt_bragg)
        if self.automatic_slit:
            return a * automatic_slit_intensity(tt_bragg)
        return a

    def _specimen_absorption(self, tt_bragg: np.ndarray) -> np.ndarray | float:
        """A(θ) alone, without the slit's factor: what the result's absorption
        record reads."""
        if self.geometry_kind == "debye_scherrer":
            return cylinder_absorption(tt_bragg, self.mu_r) if self.mu_r else 1.0
        if self.geometry_kind == "flat_plate_transmission":
            # µt is optional here and *not* an on/off switch: the sec θ growth
            # of the illuminated volume is a property of a tilted plate, not of
            # its absorption, so an undeclared thickness means µt = 0 (a
            # transparent plate) rather than no correction.  Choosing this
            # geometry is the opt-in.
            return flat_plate_transmission_absorption(tt_bragg, self.mu_t or 0.0)
        if self.mu_t is None:
            return 1.0
        return flat_plate_reflection_absorption(tt_bragg, self.mu_t)

    def _strain_key(self, ip: int, values: dict[str, float]) -> tuple:
        """The Stephens coefficients of phase ip, or ``()`` when it has none."""
        if self.phases[ip].strain_monomials is None:
            return ()
        return tuple(float(values[f"phases.{ip}.microstrain.{n}"])
                     for n in S_NAMES)

    def _shift_key(self, values: dict[str, float]) -> tuple:
        """Every scalar :meth:`_position_shift_deg` reads, by geometry.

        Mirrors that method's structural branch rather than listing all the
        parameters: a key wider than the shift is merely a missed reuse, but a
        key *narrower* than it would hand back a stale position, so the two
        must be read together whenever either changes.
        """
        key = [float(values["instrument.zero_shift"])]
        if self.geometry_kind == "bragg_brentano":
            key.append(float(values["instrument.geometry.sample_displacement"]))
            key.append(float(values["instrument.geometry.sample_transparency"]))
        elif self.geometry_kind == "debye_scherrer" and self.radius_mm:
            key.extend(float(values[f"instrument.geometry.{name}"])
                       for name in CAPILLARY_OFFSETS)
        if self.inst_shift is not None:
            key.extend(self.inst_shift.key(values))
        return tuple(key)

    def _phase_cell(self, ip: int, values: dict[str, float]) -> tuple:
        return tuple(values[f"phases.{ip}.cell.{k}"]
                     for k in ("a", "b", "c", "alpha", "beta", "gamma"))

    def phase_term(self, ip: int, target: str, values: dict[str, float],
                   tt_bragg, *, d=None, drawn=None):
        """Phase ip's ``target`` equation at one emission line's reflections.

        ``tt_bragg`` is that line's Bragg 2θ of every reflection; ``d`` the
        reflections' d-spacings (taken off the cell when not given); ``drawn``
        the 2θ the pattern-level terms draw them at (taken from
        :meth:`apparent_two_theta` when not given), which is what ``two_theta``
        reads (WP-2107).  The value is on the active backend, one per
        reflection.
        """
        cp = self.phases[ip]
        eq = cp.peq.equations[target]
        cell = self._phase_cell(ip, values)
        if d is None:
            d = d_spacings(self._row_index(cp, values), *cell)
        if drawn is None:
            drawn = self.apparent_two_theta(tt_bragg, values)
        xp = get_backend()
        return evaluate_peak_equation(
            eq, values, cp.peq.frame.at(cell), d=d,
            theta=xp.radians(0.5 * tt_bragg), two_theta=drawn)

    def _peq_key(self, ip: int, values: dict[str, float], targets) -> tuple:
        """What phase ip's ``targets`` equations read beyond the cell and λ:
        their coefficients, and the pattern-level shift their ``two_theta``
        follows.  ``()`` for a phase with none of them."""
        peq = self.phases[ip].peq
        if peq is None or not peq.has(*targets):
            return ()
        return (peq.key(values, targets), self._shift_key(values))

    def _width_block(self, ip: int, values: dict[str, float],
                     tt_bragg_lines: list, aniso, *, magnetic: bool = False,
                     d=None):
        """The (w₁, w₂) pair of every emission line, at the current widths.

        A phase's width equations (WP-2107) add where the built-in terms do:
        a ``gauss_fwhm`` equation's square and a ``gauss_fwhm_squared`` one's
        value to Γ_G² before its floor, a ``lor_fwhm`` one's value to Γ_L.
        They read the reflection list, so ``tt_bragg_lines`` must be the
        phase's own (``d`` its d-spacings, taken off the cell when not given)
        whenever the phase carries one.  Both components take them: the
        magnetic one is the nuclear one widened (WP-1343).

        ``magnetic=True`` returns the **magnetic component's** pair (WP-1343):
        the same two laws with ``magnetic_lor_size`` added to the 1/cosθ
        coefficient and ``magnetic_lor_strain`` to the tanθ one.  That is the
        package's own composition law and not a second one — Lorentzian FWHMs
        add under convolution (root ``CLAUDE.md``), so "convolved with the
        extra magnetic width" *is* the sum of the coefficients fed to the same
        :func:`~rietx.model.profiles.caglioti.lorentzian_fwhm`.  The width
        block gains a second output, not a second law, and no convolution
        machinery is involved.

        The Gaussian pair is untouched: WP-1343 declines the Gaussian partners
        until a dataset measurably needs them (magnetic coherence-length
        broadening is Lorentzian in shape), and a declared field nothing frees
        is WP-1076's trap.

        The default branch is written out separately rather than adding an
        ``+ 0.0``, so that a phase with no magnetic component reaches the same
        expression it always did.
        """
        return [self._peak_widths(*self._line_fwhms(ip, values, tt_bragg, aniso,
                                                    magnetic=magnetic, d=d))
                for tt_bragg in tt_bragg_lines]

    def _line_fwhms(self, ip: int, values: dict[str, float], tt_bragg, aniso, *,
                    magnetic: bool = False, d=None):
        """(Γ_G, Γ_L) of phase ip at one emission line: :meth:`_width_block`'s
        arithmetic, which :meth:`peak_equation_partials` reads too."""
        theta = 0.5 * tt_bragg  # Bragg angle drives the widths
        extra_g2 = extra_l = None
        peq = self.phases[ip].peq
        if peq is not None and peq.has(*WIDTH_TARGETS):
            extra_g2, extra_l = self._width_terms(ip, values, tt_bragg, d)
        gam_g = gaussian_fwhm(theta, values["instrument.profile.u"],
                              values["instrument.profile.v"],
                              values["instrument.profile.w"],
                              values[f"phases.{ip}.gauss_size"],
                              values[f"phases.{ip}.gauss_strain"],
                              extra_squared=extra_g2)
        if magnetic:
            x_l = (values["instrument.profile.x"]
                   + values[f"phases.{ip}.lor_size"]
                   + values[f"phases.{ip}.magnetic_lor_size"])
            y_l = (values["instrument.profile.y"]
                   + self.lor_strain_term(ip, values)
                   + values[f"phases.{ip}.magnetic_lor_strain"])
            gam_l = lorentzian_fwhm(theta, x_l, y_l, aniso)
        else:
            gam_l = lorentzian_fwhm(
                theta,
                values["instrument.profile.x"] + values[f"phases.{ip}.lor_size"],
                values["instrument.profile.y"] + self.lor_strain_term(ip, values),
                aniso)
        if extra_l is not None:
            gam_l = gam_l + extra_l
        return gam_g, gam_l

    def peak_equation_partials(self, ip: int, values: dict[str, float], path: str
                               ) -> list[tuple] | None:
        """Exact ∂(pos, w₁, w₂, intensity)/∂c per emission line for one phase
        coefficient ``path`` (WP-2107), numpy, or ``None`` where it is not one
        of phase ip's or the exact form does not hold.

        The equation's own gradient (:func:`~rietx.model.peak_equations.gradient`)
        carried through the one seam its target enters at:

        * ``shift`` adds to the drawn position, so ∂pos = ∂f.
        * ``lor_fwhm`` adds to Γ_L, so ∂Γ_L = ∂f.
        * ``gauss_fwhm_squared`` adds to Γ_G² before the floor, so
          ∂Γ_G = ∂f/(2Γ_G), and 0 on the floor, where Γ_G is constant.
          ``gauss_fwhm`` adds f², so ∂Γ_G = f·∂f/Γ_G.
        * Γ_G and Γ_L reach (w₁, w₂) through TCHZ's partials
          (:func:`~rietx.model.profiles.pseudovoigt.tch_gamma_eta_partials`)
          or the true Voigt's two divisions, which are linear.
        * ``intensity_factor`` multiplies, so ∂I = (I/F)·∂F.  At F = 0 the
          quotient is 0/0, so the method returns ``None`` and the caller
          takes the scalar chain, which stays correct there.

        No target reads another's value, and ``two_theta`` reads the position
        before the phase's own ``shift``, so a phase coefficient reaches
        nothing else.  Only the nuclear component: a phase whose magnetic
        component is drawn on its own family (:meth:`mag_split`) carries the
        equations there too, so ``_make_jacobian`` sends its coefficients to
        the scalar chain instead, as it does the March and texture columns.
        """
        cp = self.phases[ip]
        peq = cp.peq
        if peq is None:
            return None
        hit = next(((target, k) for target, eq in peq.equations.items()
                    for k, (_, p) in enumerate(eq.paths) if p == path), None)
        if hit is None:
            return None
        target, k = hit
        if (self.box or self.inst_tail is not None) and target == "shift":
            # a shift moves the box with the line (b reads tanθ at the drawn
            # position), a fifth scalar this exact form does not carry; the
            # caller's scalar chain differences it (WP-2324).  The tail's
            # extent reads the drawn position too (WP-2351)
            return None
        eq = peq.equations[target]
        cell = self._phase_cell(ip, values)
        d, tt_lines = self._cell_block(cp, cell, self.line_lambdas(values),
                                       values=values)
        frame = peq.frame.at(cell)
        peaks = (self.phase_peaks(ip, values) if target == "intensity_factor"
                 else None)
        aniso = (self.strain_width(ip, values, d)
                 if target in WIDTH_TARGETS else None)
        out = []
        for il, tt in enumerate(tt_lines):
            f, parts = peak_equation_gradient(
                eq, values, frame, d=d, theta=np.radians(0.5 * tt),
                two_theta=self.apparent_two_theta(tt, values))
            g = parts[k]
            zero = np.zeros_like(g)
            if target == "shift":
                out.append((g, zero, zero, zero))
                continue
            if target == "intensity_factor":
                inten = np.asarray(peaks[il][3], dtype=np.float64)
                live = inten != 0.0
                if np.any(live & (f == 0.0)):
                    return None
                with np.errstate(divide="ignore", invalid="ignore"):
                    out.append((zero, zero, zero,
                                np.where(live, inten / f * g, 0.0)))
                continue
            gam_g, gam_l = self._line_fwhms(ip, values, tt, aniso, d=d)
            gam_g = np.asarray(gam_g, dtype=np.float64)
            d_g = d_l = zero
            if target == "lor_fwhm":
                d_l = g
            else:
                d_g2 = g if target == "gauss_fwhm_squared" else 2.0 * f * g
                floored = gam_g == np.sqrt(_MIN_GAMMA_G2)
                d_g = np.where(floored, 0.0, d_g2 / (2.0 * gam_g))
            if self.shape == "voigt":
                d_w1, d_w2 = fwhm_to_voigt_params(d_g, d_l)
            else:
                pg, pl, eg, el = tch_gamma_eta_partials(
                    gam_g, np.asarray(gam_l, dtype=np.float64))
                d_w1, d_w2 = pg * d_g + pl * d_l, eg * d_g + el * d_l
            out.append((zero, d_w1, d_w2, zero))
        return out

    def instrument_equation_partials(self, values: dict[str, float], path: str
                                     ) -> dict[int, list[tuple]] | None:
        """Exact ∂(pos, w₁, w₂, intensity)/∂c per phase and emission line for
        one coefficient ``path`` of the instrument's shift equation, numpy
        (WP-2155), or ``None`` where it is not one or the exact form does not
        hold.

        The instrument's equation adds to every phase's drawn position and
        nothing else reads its value, so ∂pos = ∂f at each reflection, with f
        evaluated where :meth:`_position_shift_deg` evaluates it.  A phase
        equation reading ``two_theta`` reads the drawn position, and a phase
        drawing its magnetic component on its own family has a second set of
        positions, so either sends the column back to the scalar chain.  A
        table the equation calls carries its segment slope through
        :meth:`~rietx.params.expression.Expression.gradient`, so the column
        is exact at any coefficient and not a difference across a node.
        """
        eq = self.inst_shift
        if eq is None or self.box or self.inst_tail is not None:
            # a live box or tail reads the drawn position (``box_widths``,
            # ``tail_extents``), so the shift moves a fifth per-peak scalar
            # this exact form does not carry; the scalar chain differences it
            # (WP-2351)
            return None
        names = [name for name, _ in eq.paths]
        k = next((i for i, (_, p) in enumerate(eq.paths) if p == path), None)
        if k is None:
            return None
        for ip, cp in enumerate(self.phases):
            if self.mag_split(ip):
                return None
            if cp.peq is not None and any(
                    "two_theta" in e.expression.names for e in cp.peq.equations.values()):
                return None
        coefficients = eq.coefficient_values(values)
        lams = self.line_lambdas(values)
        out: dict[int, list[tuple]] = {}
        for ip, cp in enumerate(self.phases):
            _d, tt_lines = self._cell_block(cp, self._phase_cell(ip, values), lams,
                                            values=values)
            rows = []
            for tt in tt_lines:
                theta = 0.5 * np.asarray(tt, dtype=np.float64)
                geo = self._position_shift_deg(theta, tt, values, equation=False)
                bind = {"theta": np.radians(theta), "two_theta": tt + geo,
                        **coefficients}
                _v, parts = eq.expression.gradient(bind, names)
                g = np.broadcast_to(np.asarray(parts[k], dtype=np.float64),
                                    np.shape(theta)).copy()
                zero = np.zeros_like(g)
                rows.append((g, zero, zero, zero))
            out[ip] = rows
        return out

    def _width_terms(self, ip: int, values: dict[str, float], tt_bragg, d=None):
        """(term of Γ_G², term of Γ_L) phase ip's width equations add at one
        line, each ``None`` where the phase has no such equation (WP-2107).

        A ``gauss_fwhm`` value g enters Γ_G² as g², a ``gauss_fwhm_squared``
        value as it stands; both sum when both are declared.
        """
        peq = self.phases[ip].peq
        drawn = self.apparent_two_theta(tt_bragg, values)
        g2 = lor = None
        if "gauss_fwhm" in peq.equations:
            g = self.phase_term(ip, "gauss_fwhm", values, tt_bragg, d=d, drawn=drawn)
            g2 = g * g
        if "gauss_fwhm_squared" in peq.equations:
            sq = self.phase_term(ip, "gauss_fwhm_squared", values, tt_bragg, d=d,
                                 drawn=drawn)
            g2 = sq if g2 is None else g2 + sq
        if "lor_fwhm" in peq.equations:
            lor = self.phase_term(ip, "lor_fwhm", values, tt_bragg, d=d, drawn=drawn)
        return g2, lor

    def line_lambdas(self, values: dict[str, float]) -> list:
        """λ per emission line, from θ where it is a row and frozen otherwise.

        The wavelength became a table entry in WP-1134 (a joint fit may free all
        but one of them), so the residual must not read the compile-time tuple.
        ``.get`` rather than ``[]`` because ``phase_peaks`` is public and is
        called with hand-built value dicts by plots, exporters and replay; a
        dict that does not mention λ means "the instrument's λ", which is the
        frozen value.
        """
        out = [values.get(f"instrument.source.lines.{il}.wavelength", lam)
               for il, lam in enumerate(self.line_wavelengths)]
        # A declared harmonic is lambda/n by construction and therefore has NO
        # theta row -- freeing one would be a second name for one number.  So
        # ``.get`` above can only ever hand back its frozen compile-time value,
        # which goes stale the moment the fundamental refines.  Recompute it.
        #
        # Measured before this line existed: with the fundamental moved +0.2 %,
        # the pair read (1.5434808, 0.7702) where tracking gives
        # (1.5434808, 0.7717404).  At the +258 ppm the acceptance suite finds on
        # this instrument that misplaces the lambda/2 peaks by up to 0.11 deg at
        # 2theta = 150 deg, about a third of the assumed 0.30 deg FWHM -- and
        # nothing raised, because the Jacobian column agreed with the residual.
        for il, order in self.harmonic_orders.items():
            out[il] = out[0] / order
        return out

    def _row_index(self, cp: "CompiledPhase", values=None):
        """Every row's reciprocal-space index at ``values``.

        ``cp.reflections.index`` (the same object, so every unmodulated phase
        reads exactly what it read before), or, on a modulated phase, H + m·q
        at the q in ``values`` (:class:`CompiledModulation`, WP-2420).
        """
        if cp.modulation is None:
            return cp.reflections.index
        if values is None:
            raise ValueError(
                "a modulated phase's row index needs the values its q is read "
                "from; pass values")
        return cp.modulation.index(values)

    def _cell_block(self, cp: "CompiledPhase", cell: tuple, lams: list,
                    values=None):
        """(d, [2θ_Bragg per emission line]) — the cell and λ together.

        One block rather than two memo slots because they share their input and
        every caller wants both: the line positions are ``two_theta_deg(d, λ)``
        and nothing else enters them.  ``d`` depends on the cell alone; the
        per-line angles are where λ enters the model at all, which is why a free
        λ moves every peak of its pattern and nothing else does.
        """
        if _COLUMN_BATCH.get() is not None and any(
                type(c) is np.ndarray for c in cell):
            # a batch of cell columns (WP-1945): each column's d is its own
            # call, so a degenerate cell raises as it would alone, and every
            # later block broadcasts the (K, n) result
            index = self._row_index(cp, values)
            d = np.stack([d_spacings(index, *one)
                          for one in _column_cells(cell)])
        else:
            d = d_spacings(self._row_index(cp, values), *cell)
        return d, [two_theta_deg(d, lam) for lam in lams]

    def _memo(self, cp: "CompiledPhase", slot: str, key_fn, build):
        """``build()`` memoised on exact equality of a small scalar key.

        The generalisation of :func:`_cached_fcj_nodes`, and it keeps that
        function's two rules.  *Input equality, never a dirty flag*: equal
        inputs give bit-equal outputs because every block below is
        deterministic, so a hit can never be stale, and the value handed back
        is the same array the miss would have built rather than a re-summed
        one — which is what lets the goldens stay bit-identical.  *Numpy only*:
        under a trace the decoded values are tracers, and one deposited here
        would leak into a later numpy call while a cached numpy array would
        constant-fold the block out of the trace.

        **The key arrives as a thunk, and that is the whole reason this takes a
        callable rather than a tuple.** Every key here is built by calling
        ``float()`` on decoded values, which under a trace are tracers —
        ``float(tracer)`` raises ``ConcretizationTypeError``. Passing the key
        itself would evaluate it at the call site, *before* the numpy test
        below, so the traced path would die building a key it never uses. It
        did: the whole jax matrix failed this way, on a change whose numpy runs
        were green, because a ``[dev]``-only venv skips every jax row. A thunk
        makes the rule structural instead of remembered — the key cannot be
        computed off the numpy path.

        The key must hold plain floats.  A numpy array in it would make the
        ``==`` below elementwise and the truth test ambiguous, which is a
        raise rather than a wrong answer, but the caller should not get there.

        What is memoised is handed back **read-only**.  Before this memo every
        ``phase_peaks`` call allocated its own arrays, so a consumer writing
        into one hurt nobody; now the same array is shared across calls and an
        in-place write would poison every later evaluation of that phase
        silently.  ``phase_peaks`` is public, so that consumer need not be in
        this repository.  Freezing the arrays costs nothing per call and turns
        the corruption into a ``ValueError`` naming the write.

        **The expansion point is pinned, because no depth holds it** (WP-1945,
        correcting WP-1121).  A column perturbs one parameter and leaves the
        rest at the expansion point, so a run of columns that do not touch
        this block all want the *same* base key.  WP-1121 read that as an
        alternation of two arms and kept two keys, least recently used first.
        But a phase with two cell columns pushes the base out of two slots, so
        the next column of that phase rebuilt every block at a state the memo
        had already built: 129 of trigger's 172 ``lor_size`` columns rebuilt
        the cell block and |F|², and none does pinned.  A deeper list only
        moves the edge, since trigger's monoclinic phase has four cell
        columns.  So
        :meth:`derivative_bases`, which builds the peaks every column is
        differenced against, runs its ``phase_peaks`` calls under
        :func:`_pinning_expansion_point`, and the entry each lookup there
        returns becomes the slot's ``pin``: replaced by the next expansion
        point, never by a column.  An entry already on the recent trail moves
        to the pin unbuilt, which is the accepted step's case (residual at the
        trial point, then the Jacobian there).

        **The two-key measurement that sized the old depth could not have
        come out any other way.**  The lookup then compared ``held[0]`` and
        ``held[1]`` and nothing else, whatever ``_MEMO_DEPTH`` was, so depth
        8 held six keys no lookup ever returned and built exactly the blocks
        depth 2 built.  For the same reason the gap between depth 1 and an
        unbounded cache was not keys from an *earlier Jacobian*: it was mostly
        this one's evicted expansion point.  The lookup now scans every entry.

        What remains is ``recent``, the trail of other keys, capped because
        the keys are decoded θ: an unbounded map grows one entry per distinct
        parameter vector and a fit visits thousands, so it is a leak wearing a
        cache's clothes.  With the pin in place the trail's depth barely
        matters, measured over nac, cpd-1a, cpd-2 and trigger by WP-1945's
        replay probe (its handover names the script and holds the tables):
        9732, 9724 and 9631 block builds on trigger at depth 1, 2 and 8,
        against 11 428 for the shipped two-key memo.  It stays at 2.  Every count, Rwp and
        refined value was bit-identical at all three depths, as a memo hit
        must be.
        """
        cache = cp.scalar_cache
        if cache is None or get_backend().name != "numpy":
            return build()
        batch = _COLUMN_BATCH.get()
        if batch is None:
            key = key_fn()
        else:
            # WP-1945: a block an entry of the batch moves is built for all
            # K columns at once.  The memo keeps the one-column calls' blocks
            # only: a batch looks up and never stores.
            batch.keying = True
            try:
                key = key_fn()
            except _BatchedRead:
                key = None
            finally:
                batch.keying = False
            if key is None:
                return build()
        held = cache.get(slot)
        if held is None:
            held = cache[slot] = _MemoSlot()
        pinning = _MEMO_PIN.get()
        if held.pin is not None and held.pin[0] == key:
            return held.pin[1]
        recent = held.recent
        for i, entry in enumerate(recent):
            if entry[0] == key:
                del recent[i]
                if pinning:
                    held.pin = entry
                else:
                    # most recent first, so the trail evicts its oldest key
                    recent.insert(0, entry)
                return entry[1]
        value = build()
        if batch is not None:
            # a batch reads the memo and never writes it, so a builder that
            # reads an entry its key leaves out cannot store a (K, n) block
            # under the expansion point's key
            return value
        _freeze(value)
        if pinning:
            held.pin = (key, value)
        else:
            recent.insert(0, (key, value))
            del recent[_MEMO_DEPTH:]
        return value

    def _atom_key(self, ip: int, values: dict[str, float]) -> tuple:
        """Every decoded scalar |F|² reads for phase ip, in a fixed order.

        Cheaper than the arrays :meth:`_site_values` stacks from them (a few
        dozen dict lookups against a structure-factor evaluation), which is
        what makes it worth building on a call that will then hit the memo.
        """
        cp = self.phases[ip]
        n = cp.sites.n_asym
        out: list[float] = []
        for j in range(n):
            base = cp.atom_bases[j] + "."
            out.append(float(values[base + "x"]))
            out.append(float(values[base + "y"]))
            out.append(float(values[base + "z"]))
            out.append(float(values[base + "occ"]))
            out.append(float(values[base + "biso"]))
            if cp.sites.any_aniso:
                out.extend(float(values.get(base + u, 0.0)) for u in U_NAMES)
            # The moment DOFs belong in this key, and leaving them out is the
            # silent-short-column failure of WP-1070 rather than a slow path:
            # ``_peak_chain_column`` perturbs one θ and re-runs ``phase_peaks``,
            # so a stale |F|² memo would hand the perturbed call the
            # unperturbed intensity and the moment's Jacobian column would come
            # back identically **zero** — a moment that cannot refine, with no
            # error anywhere.
            if cp.magnetic is not None:
                out.extend(float(values[f"{base}moment.dof{k}"])
                           for k in range(cp.magnetic.n_dofs(j)))
        return tuple(out)

    def _site_values(self, ip: int, values: dict[str, float], cell: tuple
                     ) -> tuple[np.ndarray, np.ndarray, np.ndarray,
                                np.ndarray | None, np.ndarray | None]:
        """(xyz, occ, biso, U^ij, a*) for the structure-factor call.

        The anisotropic pair is ``None`` unless the phase has at least one
        anisotropic site, so the common isotropic path does no extra work.
        Rows of isotropic atoms are zero-filled and never read (``sites.aniso``
        selects); a* moves with the cell, so it is recomputed per call.
        """
        xp = get_backend()
        sites, bases = self.phases[ip].sites, self.phases[ip].atom_bases
        xyz = xp.stack([xp.stack([values[f"{base}.{c}"] for c in ("x", "y", "z")])
                        for base in bases])
        occ = xp.stack([values[f"{base}.occ"] for base in bases])
        biso = xp.stack([values[f"{base}.biso"] for base in bases])
        if not sites.any_aniso:
            return xyz, occ, biso, None, None
        uaniso = xp.stack([xp.stack([values.get(f"{base}.{u}", 0.0)
                                     for u in U_NAMES]) for base in bases])
        return xyz, occ, biso, uaniso, reciprocal_axis_lengths(*cell)

    def _rows(self, ip: int) -> RowBlock:
        """Phase ip's row block (WP-2380): the one place the forward model
        learns which rows carry which scattering kind.

        ``compile_model`` fills it for every phase it builds.  A phase built
        elsewhere carries none, and reads as the nuclear contribution alone
        over its ``nuclear_mask``, which is what the pre-WP-2380 code did for
        a phase with no moment.  One with a moment is refused here rather
        than read without its magnetic term: no builder but ``compile_model``
        writes one.
        """
        cp = self.phases[ip]
        if cp.rows is None:
            if cp.magnetic is not None or cp.batch_mag is not None:
                raise ValueError(
                    f"phase {ip}: compiled with a moment but without a row "
                    f"block, so its magnetic term would be dropped; only "
                    f"compile_model builds a magnetic phase")
            cp.rows = _row_block(cp.reflections, cp.nuclear_mask, magnetic=False,
                                 mag_split=False)
        return cp.rows

    def _nuclear_mask(self, ip: int):
        """(N,) 1.0 on a nuclear row, 0.0 on a satellite or a parent-forbidden
        row — or ``None``: the nuclear contribution's support in the row block.

        ``None`` is the phase with neither a propagation vector nor a moment,
        and it is not the same as an array of ones: the multiply never happens,
        so such a phase reaches the same arithmetic in the same order and every
        number it produces is bit-identical to what it produced before WP-1326
        and WP-1327 existed.

        Lifted onto the backend, never left as a frozen numpy constant beside
        a θ-derived value (root ``CLAUDE.md``: ``ndarray * tensor`` raises on
        torch and ``tensor * ndarray`` goes through a deprecated path), so the
        traced backends see an ``xp`` array exactly as they do for the
        multiplicity.  The structure-factor path and the analytic structural
        columns both read it here, so the two cannot disagree about a row.
        """
        rows = self._rows(ip)
        support = rows.contributions[rows.index("nuclear")].support
        if support is None:
            return None
        return get_backend().asarray(support, dtype=np.float64)

    def _contribution_f2(self, ip: int, j: int, d, values: dict[str, float],
                         cell: tuple):
        """Contribution ``j``'s |F|² over every row of phase ip, its support
        applied (WP-2380), or ``None`` where it has nothing this stage."""
        c = self._rows(ip).contributions[j]
        f2 = c.f2(self, ip, d, values, cell)
        if f2 is None or c.support is None:
            return f2
        return f2 * get_backend().asarray(c.support, dtype=np.float64)

    def _family_f2(self, ip: int, family: int, d, values: dict[str, float],
                   cell: tuple):
        """The |F|² phase ip draws on width ``family``: the kinds' intensities
        added, in the block's order, over the contributions (and rows) whose
        width slot names that family (WP-2380).

        The addition happens **only** where a second term exists, and a
        contribution drawn on one family throughout is added whole, so a phase
        whose block holds the nuclear contribution alone reaches the
        arithmetic it reached before the block existed, and one holding the
        nuclear and magnetic contributions on one family reaches
        ⟨|F_N|²⟩ + p²⟨|F_⊥|²⟩ in that order.  A contribution whose slot
        differs row by row (none that ``compile_model`` writes) is selected
        row by row.  ``None`` where no contribution is drawn there.
        """
        rows = self._rows(ip)
        out = None
        for j in range(len(rows.contributions)):
            fam = rows.family(j)
            if fam is not None and fam != family:
                continue
            f2 = self._contribution_f2(ip, j, d, values, cell)
            if f2 is None:
                continue
            if fam is None:
                f2 = f2 * get_backend().asarray(
                    (rows.width[:, j] == family).astype(np.float64),
                    dtype=np.float64)
            out = f2 if out is None else out + f2
        return out

    def _nuclear_structure_f2(self, ip: int, d, values: dict[str, float],
                              cell: tuple):
        """The nuclear contribution's |F|² on every row, before its support:
        ⟨|F|²⟩ from the sites, or an hkl phase's held table (WP-2380's
        ``RowContribution.f2`` for ``kind="nuclear"``).

        The structure-factor call is made with the **parent** integer hkl of
        every row — the op subsets frozen on ``cp.sites`` are indexed by
        nothing else — and the support sets the rows where that number is not
        the kind's structure factor to exactly zero (:meth:`_nuclear_f2`).
        """
        cp = self.phases[ip]
        if cp.f2_table is not None:
            # an hkl phase's held table (PONKCS): a constant of the stage,
            # lifted onto the backend like any frozen factor
            return get_backend().asarray(cp.f2_table, dtype=np.float64)
        if type(d) is np.ndarray and d.ndim == 2:
            # a batch of cell columns (WP-1945): the orbit sums once, each
            # column's amplitudes at its own d
            if cp.sites.any_aniso:
                return np.stack([structure_factors_squared(
                    cp.reflections.hkl, dk, cp.sites,
                    *self._site_values(ip, values, one))
                    for dk, one in zip(d, _column_cells(cell), strict=True)])
            return structure_factors_squared_columns(
                cp.reflections.hkl, d, cp.sites,
                *self._site_values(ip, values, cell)[:3])
        return structure_factors_squared(
            cp.reflections.hkl, d, cp.sites,
            *self._site_values(ip, values, cell))

    def _nuclear_f2(self, ip: int, d, values: dict[str, float], cell: tuple):
        """⟨|F|²⟩ with a satellite's or a parent-forbidden row set to exactly zero.

        **A satellite is a position, not a structure factor** (WP-1326).  That
        rung carries no moment, no magnetic form factor and no magnetic
        symmetry, so the nuclear model has nothing to say about the intensity
        at Q = H ± k — and the honest value is zero, not the parent
        reflection's |F|² evaluated at a d it does not have.  A Rietveld stage
        therefore contributes nothing there and the peak is drawn by whatever
        a Le Bail or Pawley stage extracted, which is the whole shape of the
        hypothesis test.

        A k = 0 magnetic space group (WP-1327) drops the parent's glide and
        screw operations, so its reflection list carries rows the nuclear
        structure factor forbids; the nuclear term there is zero by the
        absence condition, and the support makes it exactly zero rather than
        whatever roundoff the orbit sum leaves.

        Both are the nuclear contribution's support in the row block
        (WP-2380), read per row, rather than the reflection list being split
        in two: one array per quantity is what every consumer downstream was
        written over.
        """
        return self._contribution_f2(ip, self._rows(ip).index("nuclear"),
                                     d, values, cell)

    def _moment_dofs(self, ip: int, values: dict[str, float]) -> list:
        """Each atom's moment DOF vector, decoded — empty where there is none."""
        cp = self.phases[ip]
        return [np.array([values[f"{base}.moment.dof{k}"]
                          for k in range(cp.magnetic.n_dofs(j))],
                         dtype=np.float64)
                for j, base in enumerate(cp.atom_bases)]

    def _magnetic_structure_f2(self, ip: int, d, values: dict[str, float],
                               cell: tuple):
        """The magnetic contribution's p²·⟨|F_⊥|²⟩ in fm² on every row, or
        ``None`` where the phase compiled no magnetic sites (WP-2380's
        ``RowContribution.f2`` for ``kind="magnetic"``)."""
        cp = self.phases[ip]
        if cp.magnetic is None:
            return None
        xyz, occ, biso, _u, _a = self._site_values(ip, values, cell)
        stol = 1.0 / (2.0 * np.asarray(d, dtype=np.float64))
        return magnetic_f2(cp.mag_members, cp.mag_seg, cp.mag_counts, stol,
                           cp.magnetic, cell, xyz, occ, biso,
                           self._moment_dofs(ip, values))

    def _magnetic_f2(self, ip: int, d, values: dict[str, float], cell: tuple):
        """p²·⟨|F_⊥|²⟩ in fm², or ``None`` when this phase has no moment.

        Added to ⟨|F_N|²⟩ rather than carried beside it, because both are in
        fm² and the phase's **one** scale multiplies both — a separate magnetic
        scale is the easiest route to a plausible fit and a wrong moment, and
        WP-1327 declines to offer one.  The heavy lifting is in
        ``crystallography.magnetic.scattering``; what belongs here is the
        dispatch, through the row block's magnetic contribution (WP-2380),
        and the frozen orbit layout.
        """
        j = self._rows(ip).index("magnetic")
        if j is None:
            return None
        return self._contribution_f2(ip, j, d, values, cell)

    def _total_f2(self, ip: int, d, values: dict[str, float], cell: tuple):
        """⟨|F_N|²⟩ + p²⟨|F_⊥|²⟩ — the nuclear and magnetic terms, one scale.

        Every contribution in the row block, whatever family it is drawn on,
        added in the block's order (WP-2380).  The addition happens **only**
        where a magnetic term exists, so a phase with no moment reaches the
        same arithmetic in the same order and every number it produces is
        bit-identical to what it produced before WP-1327.
        Primary extinction reads this total, which is the physical reading:
        the attenuation is of the reflection, and the reflection is whatever
        the crystal actually diffracts.  It changes nothing at the default
        ``extinction = 0``, where Sabine's E is exactly 1.
        """
        out = None
        for j in range(len(self._rows(ip).contributions)):
            f2 = self._contribution_f2(ip, j, d, values, cell)
            if f2 is None:
                continue
            out = f2 if out is None else out + f2
        return out

    def _line_f2(self, ip: int, d, values: dict[str, float], cell: tuple
                 ) -> list:
        """:meth:`_total_f2` per emission line (WP-2416), in line order.

        f′ and f″ are functions of λ, so |F|² is one too:
        ⟨|F|²⟩_l = |Σ_j occ_j·(f₀_j + f′_j(λ_l))·G_j|² + |Σ_j occ_j·f″_j(λ_l)·G_j|²
        with the orbit sums G_j common to every line.  A line sharing line 0's
        dispersion gets line 0's array, the **same object**, so a caller can
        reuse what it built from it.  Entry 0 is :meth:`_total_f2`, bit for bit.
        """
        cp = self.phases[ip]
        if cp.line_sites is None:
            return [self._total_f2(ip, d, values, cell)] * len(self.line_wavelengths)
        nuclear = self._nuclear_line_f2(ip, d, values, cell)
        contributions = self._rows(ip).contributions
        others = [None if c.kind == "nuclear"
                  else self._contribution_f2(ip, j, d, values, cell)
                  for j, c in enumerate(contributions)]
        built: dict[int, object] = {}
        for own in nuclear:
            if id(own) in built:
                continue
            out = None
            for c, f2 in zip(contributions, others, strict=True):
                if c.kind == "nuclear":
                    f2 = own if c.support is None else own * get_backend().asarray(
                        c.support, dtype=np.float64)
                if f2 is not None:
                    out = f2 if out is None else out + f2
            built[id(own)] = out
        return [built[id(own)] for own in nuclear]

    def _nuclear_line_f2(self, ip: int, d, values: dict[str, float], cell: tuple
                         ) -> list:
        """:meth:`_nuclear_structure_f2` per emission line of a phase whose
        lines do not share one f′ + i·f″, before the support."""
        cp = self.phases[ip]
        if type(d) is np.ndarray and d.ndim == 2:
            # a batch of cell columns (WP-1945), one row a column
            rows = [structure_factors_squared_lines(
                cp.reflections.hkl, dk, cp.sites, cp.line_sites,
                *self._site_values(ip, values, one))
                for dk, one in zip(d, _column_cells(cell), strict=True)]
            stacked = {id(s): np.stack([row[il] for row in rows])
                       for il, s in enumerate(cp.line_sites)}
            return [stacked[id(s)] for s in cp.line_sites]
        return structure_factors_squared_lines(
            cp.reflections.hkl, d, cp.sites, cp.line_sites,
            *self._site_values(ip, values, cell))

    def _attach_contribution(self, ip: int, contribution: RowContribution,
                             width: np.ndarray | int = 0) -> None:
        """Append ``contribution`` to phase ip's row block, drawn on ``width``
        (WP-2380).

        The seam a later structure factor plugs into, and the one the tests
        attach a stub through.  Called between compile and the first
        evaluation, like every frozen-per-stage fill: the phase's scalar memo
        is emptied so no |F|² cached without it is reused.  A family this
        stage did not build is refused rather than drawn on no windows, and
        so is the magnetic family on a row it has no window for
        (``CompiledPhase.mag_rows``) where the contribution's support is not
        zero: ``phase_peaks`` would report an intensity there that
        ``phase_component`` never draws.
        """
        cp = self.phases[ip]
        col = np.broadcast_to(np.asarray(width, dtype=np.int64),
                              (len(cp.reflections),))
        # the declared families, not the rows': on a phase with no rows the
        # declaration is all ``RowBlock.draws`` reads (WP-2380)
        fams = np.unique(np.asarray(width, dtype=np.int64))
        if np.any(fams == 1) and cp.batch_mag is None:
            raise ValueError(
                f"phase {ip}: a contribution drawn on the magnetic width "
                f"family, which this stage did not build (WP-1343's "
                f"mag_split is off)")
        if np.any((fams != 0) & (fams != 1)):
            raise ValueError(f"phase {ip}: width families are 0 and 1, "
                             f"got {sorted(int(f) for f in fams)}")
        if cp.mag_rows is not None:
            drawn = col == 1
            if contribution.support is not None:
                drawn = drawn & (np.asarray(contribution.support) != 0.0)
            closed = np.flatnonzero(drawn & ~cp.mag_rows)
            if len(closed):
                hkl = [tuple(int(v) for v in cp.reflections.hkl[r])
                       for r in closed[:3]]
                raise ValueError(
                    f"phase {ip}: a contribution drawn on the magnetic width "
                    f"family on {len(closed)} row(s) that family has no window "
                    f"for, because the magnetic group forbids F_⊥ there "
                    f"(rows {closed[:3].tolist()}, hkl {hkl}); pass a per-row "
                    f"width that is 1 only where CompiledPhase.mag_rows holds, "
                    f"or a support that is zero on those rows")
        cp.rows = self._rows(ip).with_contribution(contribution, width)
        if cp.scalar_cache is not None:
            cp.scalar_cache = {}

    def _po_factors(self, ip: int, values: dict[str, float], cell: tuple
                    ) -> np.ndarray | None:
        """March-Dollase P_hkl (N,) for phase ip, or None when off.

        The frozen orbits live on the compiled phase; the angles are taken with
        the reciprocal metric of the *current* cell, so P follows the cell (and
        r) smoothly through a least-squares run.
        """
        cp = self.phases[ip]
        if cp.po_axis is None:
            return None
        gstar = reciprocal_metric_tensor(*cell)
        r = values[f"phases.{ip}.preferred_orientation.r"]
        return march_dollase_factors(cp.po_members, cp.po_seg, cp.po_counts,
                                     cp.po_axis, gstar, r)

    def _texture_harmonics(self, ip: int, cell: tuple):
        """K (N, n_terms) for phase ip's texture terms at ``cell``.

        The frame and the reciprocal vectors follow the cell, so K does too;
        the basis is frozen for the stage.
        """
        cp = self.phases[ip]
        directions = reflection_directions(cp.reflections.hkl, cp.tex_basis.rule, cell)
        return cp.tex_basis.evaluate(directions)

    def _texture_factors(self, ip: int, values: dict[str, float], cell: tuple):
        """Spherical-harmonics P_h (N,) for phase ip, or None when off.

        Affine in the coefficients, so every C = 0 gives exactly 1.
        """
        cp = self.phases[ip]
        if cp.tex_basis is None:
            return None
        xp = get_backend()
        coefficients = xp.stack([values[p] for p in cp.tex_paths])
        return texture_factors(self._texture_harmonics(ip, cell), cp.tex_weights,
                               coefficients)

    def texture_summary(self, ip: int, values: dict[str, float]
                        ) -> tuple[float, float, float] | None:
        """(J, min P over the reflections, min P over the sphere) for phase ip.

        Numpy only, at ``values``: a record and a guard read it, never the
        residual.  The sphere's minimum samples
        :data:`~rietx.model.preferred_orientation.TEXTURE_SPHERE_SAMPLES`
        directions and polishes the lowest locally
        (:func:`~rietx.model.preferred_orientation.sphere_minimum`), because
        the driver holds P ≥ 0 only at the reflections and the series can dip
        between them.  None when the phase has no texture.
        """
        cp = self.phases[ip]
        if cp.tex_basis is None:
            return None
        cell = tuple(values[f"phases.{ip}.cell.{k}"]
                     for k in ("a", "b", "c", "alpha", "beta", "gamma"))
        c = np.array([values[p] for p in cp.tex_paths], dtype=np.float64)
        on_reflections = np.asarray(self._texture_factors(ip, values, cell))
        weighted = cp.tex_weights * c
        sphere = sphere_minimum(
            lambda u: 1.0 + np.asarray(cp.tex_basis.evaluate(u)) @ weighted,
            sphere_points(TEXTURE_SPHERE_SAMPLES))
        j = texture_index([t.degree for t in cp.tex_basis.terms], c)
        return j, float(on_reflections.min()), float(min(sphere, on_reflections.min()))

    def strain_width(self, ip: int, values: dict[str, float], d: np.ndarray):
        """Λ(hkl) (N,) — the Stephens tanθ coefficient — or 0.0 when off.

        The ``None`` test is compile-time structural (does this phase carry a
        block), not a branch on θ, so it does not break residual purity; the
        off state contributes an exact ±0 to the Lorentzian strain term.
        """
        cp = self.phases[ip]
        if cp.strain_monomials is None:
            return 0.0
        xp = get_backend()
        s = xp.stack([values[f"phases.{ip}.microstrain.{n}"] for n in S_NAMES])
        return strain_width_deg(cp.strain_monomials, s, d)

    def lor_strain_term(self, ip: int, values: dict[str, float]):
        """The isotropic tanθ Lorentzian coefficient phase ip adds to Y.

        ``lor_strain``, or ``0.0`` when the phase carries a Stephens block
        (WP-1467).  The block *replaces* the isotropic strain: its isotropic
        direction is the ``lor_strain`` column, which is why declaring one
        force-fixes that path.  A force-fixed entry keeps its stored value, so
        a width law that went on reading it stacked Λ(hkl) ≥ 0 on a frozen
        floor the block could never narrow below.  This is the Stephens half
        of the ``Atom.aniso`` ⇒ ``biso`` bargain: an anisotropic site's
        Debye-Waller factor never reads ``biso`` either.

        Every reader of the Lorentzian strain width calls this rather than
        reading the path: the width block, its memo key, the compile-time
        window sizing (which spells the same test off the schema), the
        Lorentzian-width inequality rows and the strain report.  The test is
        compile-time structural, like :meth:`strain_width`'s.
        """
        if self.phases[ip].strain_monomials is not None:
            return 0.0
        return values[f"phases.{ip}.lor_strain"]

    # ------------------------------------------------------------------
    # peak-shape dispatch — the two width scalars, the unit-area profile and
    # its partials all switch on the frozen ``shape`` (default TCHZ).  Both
    # shapes consume the *same* component FWHMs and expose a two-width tuple
    # ``(pos, w₁, w₂, intensity)``, so everything downstream (the peak-chain
    # Jacobian, Le Bail partitioning, FitReport Layer-1) is shape-agnostic.
    # ------------------------------------------------------------------
    def _roughness_factor(self, tt_bragg: np.ndarray, values: dict[str, float]):
        """Surface-roughness intensity multiplier, or ``None`` when off.

        ``None`` rather than an array of ones so the off state costs nothing and
        stays bit-identical; the model choice is a compile-time constant, so
        this branch never inspects a θ-decoded value.

        Evaluated at the *ideal* Bragg 2θ, matching Lp and Sabine extinction —
        the sample aberrations shift where a peak lands on the detector by
        ≤0.1°, which does not change the depth the beam travelled.

        **Every site that folds intensity by hand must call this.** The analytic
        column builders bypass :meth:`phase_peaks`, so a factor applied only
        there would leave the dof/adp/March columns disagreeing with finite
        differences — the hidden-Jacobian bug that WP-0506 and WP-0307 both
        pinned.  Unlike extinction, roughness is independent of |F|², so it is a
        plain multiply everywhere: there is no ``G = E + x·dE/dx`` analogue.
        """
        if self.roughness is None:
            return None
        base = "instrument.geometry.surface_roughness"
        if self.roughness == "suortti":
            return surface_roughness_suortti(tt_bragg, values[f"{base}.a"],
                                             values[f"{base}.b"])
        return surface_roughness_pitschke(tt_bragg, values[f"{base}.c"],
                                          values[f"{base}.tau"])

    def _intensity_factor(self, ip: int, values: dict[str, float], tt_bragg, d):
        """Phase ip's ``intensity_factor`` equation at one line, or ``None``.

        **Every site that folds intensity by hand must call this**, for the
        reason :meth:`_roughness_factor` states: the analytic coordinate, ADP,
        March and texture columns bypass :meth:`phase_peaks`, and one that
        skips the factor comes back short by exactly 1/F − 1 (43 % at F = 0.7
        in the probe that scoped WP-2107).
        """
        peq = self.phases[ip].peq
        if peq is None or not peq.has("intensity_factor"):
            return None
        return self.phase_term(ip, "intensity_factor", values, tt_bragg, d=d)

    def _peak_widths(self, gam_g: np.ndarray, gam_l: np.ndarray
                     ) -> tuple[np.ndarray, np.ndarray]:
        """(w₁, w₂) from component FWHMs: (Γ, η) for TCHZ, (σ, γ_HWHM) for Voigt."""
        if self.shape == "voigt":
            return fwhm_to_voigt_params(gam_g, gam_l)
        return tch_gamma_eta(gam_g, gam_l)

    def peak_fwhm(self, w1: np.ndarray, w2: np.ndarray, tail=None) -> np.ndarray:
        """Combined FWHM (° 2θ) from a :meth:`phase_peaks` width pair.

        The shape-agnostic reader of the shape-specific pair — a consumer that
        wants "how wide is this peak" rather than "what does the profile
        function need".  Under TCHZ ``w1`` already *is* Γ; under the true Voigt
        the pair is (σ, γ_HWHM), which inverts to the component FWHMs exactly
        (:func:`~rietx.model.profiles.voigt.fwhm_to_voigt_params` is two
        divisions) and then goes through Olivero & Longbothum (1977)
        (:func:`~rietx.model.profiles.voigt.voigt_fwhm`, 0.024 % worst), the width of
        the shape actually evaluated (WP-1926, decided 2026-10-08).  The TCH
        quintic (0.43 % worst against the Voigt) stays what
        :meth:`peak_gamma_eta` returns, because window sizing and FCJ node
        counts read it under either shape and are frozen per stage.

        ``tail``, the line's signed extents from :meth:`tail_extents`, asks
        for the tailed line's own FWHM instead
        (:func:`~rietx.model.profiles.tail.tailed_fwhm`; WP-2351): the tail is
        refused beside the exact Voigt, so the pair is then (Γ, η).

        Evaluate-only, and never in the hot loop — nothing in the residual
        needs a combined width.
        """
        if tail is not None:
            gamma, eta = self.peak_gamma_eta(w1, w2)
            return tailed_fwhm(gamma, eta, np.asarray(tail, dtype=np.float64))
        if self.shape == "voigt":
            return voigt_fwhm(np.asarray(w1, dtype=np.float64) * GAUSS_FWHM_TO_SIGMA,
                              2.0 * np.asarray(w2, dtype=np.float64))
        return self.peak_gamma_eta(w1, w2)[0]

    def peak_gamma_eta(self, w1: np.ndarray, w2: np.ndarray
                       ) -> tuple[np.ndarray, np.ndarray]:
        """TCHZ (Γ, η) from a :meth:`phase_peaks` width pair, under either shape.

        The TCH quintic's reading with the mixing parameter beside it, for a
        consumer that sizes a window by ``compile_model``'s rule
        (:func:`rewindow`).  Under ``"voigt"`` its Γ is the quintic, not
        :meth:`peak_fwhm`'s Olivero-Longbothum width: window sizing keeps the
        rule ``compile_model`` froze.  Evaluate-only, like :meth:`peak_fwhm`.
        """
        if self.shape == "voigt":
            gam_g = np.asarray(w1, dtype=np.float64) * GAUSS_FWHM_TO_SIGMA
            gam_l = 2.0 * np.asarray(w2, dtype=np.float64)
            gamma, eta = tch_gamma_eta(gam_g, gam_l)
            return (np.asarray(gamma, dtype=np.float64),
                    np.asarray(eta, dtype=np.float64))
        return np.asarray(w1, dtype=np.float64), np.asarray(w2, dtype=np.float64)

    def _profile(self, x: np.ndarray, w1: np.ndarray, w2: np.ndarray,
                 box=None, tail=None) -> np.ndarray:
        """Unit-area profile of the active shape at offsets ``x``; ``box`` is
        the box width where the monochromator term is live (WP-2324), and
        ``tail`` the signed tail extent where that term is (WP-2351).  The
        compile refuses the two together, so at most one is passed."""
        if box is not None:
            return pv_box(x, w1, w2, box)
        if tail is not None:
            return pv_tail(x, w1, w2, tail)
        if self.shape == "voigt":
            return voigt(x, w1, w2)
        return pseudo_voigt(x, w1, w2)

    def box_widths(self, values: dict[str, float], peaks: list[tuple]
                   ) -> list | None:
        """Per emission line, each reflection's box width b = |box_a +
        box_b·tanθ| (degrees 2θ), θ half the position ``peaks`` draws it at,
        or ``None`` where the term is off this stage (WP-2324).

        ``peaks`` is :meth:`phase_peaks`' result at the same ``values``, so a
        box follows its line wherever a shift puts it, and the Jacobian's
        peak chain carries the box's coupling to the zero, the cell and λ by
        differencing this beside the other per-peak scalars.  A non-finite
        position gets width 0 (its intensity is zero, :meth:`phase_peaks`).
        """
        if not self.box:
            return None
        xp = get_backend()
        a = values.get("instrument.profile.box_a", 0.0)
        b = values.get("instrument.profile.box_b", 0.0)
        out = []
        for pos, *_ in peaks:
            finite = xp.isfinite(pos)
            out.append(xp.where(finite,
                                box_width(xp.where(finite, pos, 0.0), a, b), 0.0))
        return out

    def _gather_box(self, lay: "BatchLayout", values: dict[str, float],
                    peaks: list[tuple]) -> np.ndarray | None:
        """:meth:`box_widths` gathered onto a layout's rows, or ``None``."""
        boxes = self.box_widths(values, peaks)
        if boxes is None:
            return None
        return lay.gather([(b,) for b in boxes], 0)

    def _need_box(self, box, where: str) -> None:
        """Refuse a live box term reached without its widths: the profile
        drawn would silently be the round one (WP-2324)."""
        if self.box and box is None:
            raise AssertionError(
                f"{where}: the monochromator box term is live in this model, "
                f"and no box width was passed; pass box_widths(values, peaks)")

    def tail_extents(self, values: dict[str, float], peaks: list[tuple]
                     ) -> list | None:
        """Per emission line, each reflection's signed tail extent m (degrees
        2θ; m < 0 tails to low angle), the instrument's ``tail_extent``
        equation read at the position ``peaks`` draws the line at, or
        ``None`` where no such equation is declared (WP-2351).

        The equation binds ``two_theta`` to that drawn position and ``theta``
        to half of it in radians, so each emission line's image reads its own
        angle and a tail follows its line wherever a shift puts it, as the
        box does (:meth:`box_widths`); the peak chain carries the coupling to
        the zero, the cell and λ by differencing this beside the other
        per-peak scalars.  ``peaks`` is :meth:`phase_peaks`' result at the
        same ``values``.  A non-finite position, or a non-finite value of the
        equation, gets extent 0 (its intensity is zero, :meth:`phase_peaks`).
        """
        eq = self.inst_tail
        if eq is None:
            return None
        xp = get_backend()
        out = []
        for pos, *_ in peaks:
            finite = xp.isfinite(pos)
            safe = xp.where(finite, pos, 0.0)
            m = evaluate_angle(eq, values, theta=xp.radians(0.5 * safe),
                               two_theta=safe)
            out.append(xp.where(finite & xp.isfinite(m), m, 0.0))
        return out

    def _tail_extent_at(self, two_theta, values: dict[str, float]
                       ) -> np.ndarray | None:
        """The instrument's ``tail_extent`` equation at drawn angles
        ``two_theta`` (deg 2θ), or ``None`` where none is declared (WP-2351).

        :meth:`tail_extents` reads the same equation at the positions
        :meth:`phase_peaks` draws, for the residual; this reads it at angles
        a caller already holds, where no reflection list is in hand: the
        generation window's reach and the width census's lines.  Evaluate-only
        numpy, never in the hot loop.
        """
        if self.inst_tail is None:
            return None
        tt = np.asarray(two_theta, dtype=np.float64)
        return np.asarray(evaluate_angle(self.inst_tail, values,
                                         theta=np.radians(0.5 * tt), two_theta=tt),
                          dtype=np.float64)

    def _gather_tail(self, lay: "BatchLayout", values: dict[str, float],
                     peaks: list[tuple]) -> np.ndarray | None:
        """:meth:`tail_extents` gathered onto a layout's rows, or ``None``."""
        tails = self.tail_extents(values, peaks)
        if tails is None:
            return None
        return lay.gather([(m,) for m in tails], 0)

    def _need_tail(self, tail, where: str) -> None:
        """Refuse a live tail term reached without its extents: the profile
        drawn would silently be the symmetric one (WP-2351)."""
        if self.inst_tail is not None and tail is None:
            raise AssertionError(
                f"{where}: the instrument's tail_extent term is live in this "
                f"model, and no tail extent was passed; pass "
                f"tail_extents(values, peaks)")

    def profile_at(self, x: np.ndarray, w1: np.ndarray, w2: np.ndarray,
                   box=None, tail=None) -> np.ndarray:
        """Unit-area profile at offsets ``x`` — the public reader of the
        shape dispatch, for a consumer outside this module that has a
        :meth:`phase_peaks` width pair and wants the curve it describes.

        The peak's **symmetric** shape: the FCJ axial convolution is applied by
        :meth:`evaluate` over the frozen quadrature nodes, not here.  A caller
        integrating one reflection's area is reading the same shape function a
        full-pattern decomposition program reports, which is what
        :func:`~rietx.optimize.statistics.effective_observations` needs.

        ``box`` is the line's monochromator box width, from
        :meth:`box_widths`, and is required while that term is live (WP-2324);
        ``tail`` the line's tail extent, from :meth:`tail_extents`, likewise
        (WP-2351).
        """
        self._need_box(box, "profile_at")
        self._need_tail(tail, "profile_at")
        return self._profile(x, w1, w2, box, tail)

    def _profile_derivs(self, x: np.ndarray, w1: float, w2: float, box=None,
                        tail=None) -> tuple[np.ndarray, ...]:
        """(Ω, ∂Ω/∂x, ∂Ω/∂w₁, ∂Ω/∂w₂) of the active shape, and ∂Ω/∂b fifth
        where ``box`` is passed (WP-2324), or ∂Ω/∂m fifth where ``tail`` is
        (WP-2351)."""
        if box is not None:
            return pv_box_derivs(x, w1, w2, box)
        if tail is not None:
            return pv_tail_derivs(x, w1, w2, tail)
        if self.shape == "voigt":
            return voigt_derivs(x, w1, w2)
        return pseudo_voigt_derivs(x, w1, w2)

    def _profile_basis(self, x: np.ndarray, w1: float, w2: float,
                       box=None, tail=None) -> np.ndarray:
        """Ω of the active shape, bit-for-bit as :meth:`_profile_derivs` builds
        it — which is *not* bit-for-bit :meth:`_profile` (see
        ``pseudovoigt.pseudo_voigt_basis``).  For ``derivative_bases`` under
        ``profile_derivs=False``, where the bases must not shift under a
        caller's decision about which partials it needs.  The box term has one
        spelling (``profiles.box``), so under it this is :meth:`_profile`, and
        so has the tail (``profiles.tail``, WP-2351).
        """
        if box is not None:
            return pv_box_basis(x, w1, w2, box)
        if tail is not None:
            return pv_tail_basis(x, w1, w2, tail)
        if self.shape == "voigt":
            return voigt_basis(x, w1, w2)
        return pseudo_voigt_basis(x, w1, w2)

    def mag_split(self, ip: int) -> bool:
        """Whether phase ip draws its magnetic component separately (WP-1343).

        The one reader of the second frozen family's existence, so that the
        forward, the derivative bases, the column builders and the solver's
        refusal cannot disagree about which draw this stage is doing.  False
        is the off state and the pre-WP-1343 code path.

        Read off the row block (WP-2380): a phase draws on the magnetic
        family exactly where some contribution is declared on it, and
        ``compile_model`` declares it only where it built the family.  The
        declaration is the block's ``families``, kept apart from the rows, so
        a phase with no reflection rows in range still reads the family it
        was built with, as ``batch_mag`` does.
        """
        return self._rows(ip).draws(1)

    def rietveld_factor(self, ip: int, values: dict[str, float]) -> np.ndarray:
        """m·Lp·A·R per reflection of phase ``ip`` on the primary line.

        What :meth:`phase_peaks`' Rietveld branch multiplies scale·|F|² by on
        line 0 (whose weight is locked at 1): the multiplicity, the Lorentz-
        polarisation factor, the specimen absorption and the surface
        roughness, at ``values``.  Preferred orientation, texture, extinction
        and a peak equation's intensity factor are left out, being properties
        of a specimen's |F|² rather than of the instrument.  Read in any mode,
        so a Pawley phase's refined intensities divide by it into an hkl
        phase's |F|² (``Refinement.extracted_phase``, PONKCS); a test holds it
        equal to the branch it restates.
        """
        cp = self.phases[ip]
        cell = tuple(values[f"phases.{ip}.cell.{k}"]
                     for k in ("a", "b", "c", "alpha", "beta", "gamma"))
        lams = [float(v) for v in self.line_lambdas(values)]
        _d, tt_lines = self._cell_block(cp, cell, lams, values=values)
        tt = np.asarray(tt_lines[0], dtype=np.float64)
        out = (np.asarray(cp.reflections.multiplicity, dtype=np.float64)
               * np.asarray(lorentz_polarization(
                   tt, values["instrument.polarization"]), dtype=np.float64)
               * np.asarray(self._absorption(tt), dtype=np.float64))
        rough = self._roughness_factor(tt, values)
        if rough is not None:
            out = out * np.asarray(rough, dtype=np.float64)
        return out

    def phase_peaks(self, ip: int, values: dict[str, float],
                    hkl_intensity: np.ndarray | None = None,
                    *, component: int = 0
                    ) -> list[tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]]:
        """Per-line (positions, w₁, w₂, intensities) for phase ip.

        ``component`` selects which contribution's peaks are wanted, and it
        exists only for a phase whose second frozen family was built
        (:meth:`mag_split`); ``0`` is every caller that predates WP-1343 and
        the only value a non-magnetic phase accepts.

        * ``0`` — the nuclear component.  On a phase with no second family
          this is the **whole** intensity, ⟨|F_N|²⟩ + p²⟨|F_⊥|²⟩ through
          :meth:`_total_f2`, exactly as WP-1327 left it; where the family
          exists it is ⟨|F_N|²⟩ alone.
        * ``1`` — the magnetic component, p²⟨|F_⊥|²⟩ drawn on its own
          (generally broader) frozen windows.

        **Every factor after the structure factor multiplies both**, and that
        is the whole of what "separable" buys: the March-Dollase multiplier,
        the line weight, Lp, Sabine extinction, specimen absorption, surface
        roughness and the off-the-sphere mask are all functions of (line,
        reflection) and of nothing about *which* contribution they scale, so
        the split is a second pass through this method rather than a second
        correction chain.  Extinction is the one that needs saying: its
        attenuation is of the reflection, so both components read the
        **total** |F|² there — the same physical statement
        :meth:`_total_f2`'s docstring makes, and a no-op at the default
        ``extinction = 0``, where the chain is skipped outright.

        Returns one (pos, w₁, w₂, intensity) tuple per emission line; arrays run
        over the frozen reflection list.  The two width slots are shape-specific
        (``_peak_widths``): (Γ, η) for the TCHZ pseudo-Voigt, (σ, γ_HWHM) for the
        true Voigt.  ``intensity`` already carries the line weight (and Lp per
        line in Rietveld mode).

        In lebail/pawley mode ``hkl_intensity`` supplies the per-hkl
        intensities explicitly — the residual/Jacobian closures always pass it
        (purity: never read mutable state mid-solve).  ``None`` falls back to
        the phase's at-rest buffer, for callers outside the hot loop (plots,
        exporters, replay).

        **The position and width arrays may be shared between calls** and are
        handed back read-only, because the blocks that build them are memoised
        on the scalars they read (``CompiledPhase.scalar_cache``).  Copy before
        writing; ``intensity`` is built fresh every call and is not frozen.

        **``values`` may carry a column axis** (WP-1945): a
        :class:`ColumnBatch` holds K Jacobian columns' forward differences, and
        then each returned array is (K, n) where an entry the batch varies
        reaches it and (n,) where none does.  Row k is bit for bit the
        one-column call at row k's values.  A plain dict is the K = 1 call,
        and the only form a traced backend sees.
        """
        if type(values) is ColumnBatch and _COLUMN_BATCH.get() is not values:
            token = _COLUMN_BATCH.set(values)
            try:
                return self.phase_peaks(ip, values, hkl_intensity,
                                        component=component)
            finally:
                _COLUMN_BATCH.reset(token)
        xp = get_backend()
        cp = self.phases[ip]
        split = self.mag_split(ip)
        if component and not split:
            raise ValueError(
                f"phase_peaks(component={component}) on phase {ip}, whose "
                f"second frozen family was not built: this stage's magnetic "
                f"broadening is at its off state, so there is one component "
                f"and component 0 is the whole of it (WP-1343)")
        cell = tuple(values[f"phases.{ip}.cell.{k}"] for k in ("a", "b", "c", "alpha", "beta", "gamma"))
        # the cell block: d, and with it every per-line Bragg angle.  Memoised
        # together because they share one input and are always wanted together
        # — a Jacobian column that perturbs anything but this phase's cell
        # reuses the lot (``CompiledPhase.scalar_cache``).
        # every key below is built inside a thunk, never at the call site: on a
        # traced backend these values are tracers and ``float()`` on one raises
        # (see ``_memo``)
        lams = self.line_lambdas(values)

        # The λs join the cell in *every* key below, not only the "cell" slot.
        # Two reasons, and the second is the load-bearing one.  (a) 2θ_Bragg
        # feeds the widths, Lp, the absorption factor and Sabine extinction, so
        # a stale block under a moved λ would be wrong in five slots rather than
        # one.  (b) ``_peak_chain_column`` builds the analytic λ column by
        # perturbing θ and re-deriving these scalars — a key that ignored λ
        # would hand the perturbed call the *unperturbed* block and the column
        # would come back identically zero, which is the silent-short-column
        # failure the FD fallback exists to prevent.  With λ held the key is a
        # constant-extended tuple, so the hit/miss pattern and every value are
        # bit-identical to before.
        def cell_key():
            if type(values) is ColumnBatch and any(
                    type(c) is np.ndarray for c in cell):
                # the cell was read before the key: a batched one says so
                # here, as a varied read inside the key would (WP-1945)
                raise _BatchedRead("cell")
            key = (tuple(float(c) for c in cell)
                   + tuple(float(x) for x in lams))
            # WP-2420: a modulated phase's d also follow its q, so the key
            # carries them; every other phase's key is unchanged
            return key if cp.modulation is None else key + cp.modulation.key(values)

        d, tt_bragg_lines = self._memo(
            cp, "cell", cell_key,
            lambda: self._cell_block(cp, cell, lams, values=values))

        if cp.mode in ("lebail", "pawley"):
            # extracted by partitioning (Le Bail) or refined as θ (Pawley) —
            # identical from here on
            base = cp.hkl_intensity if hkl_intensity is None else hkl_intensity
        else:
            # |F|² samples the form factors at sinθ/λ = 1/2d — line-independent
            # but for f′ and f″, and a function of the cell and this phase's
            # atoms alone, so a column perturbing a width or the background
            # reuses it.  Lines whose f′ + i·f″ differ carry one |F|² each
            # (``CompiledPhase.line_sites``, WP-2416).
            #
            # This survives a **λ/n monochromator harmonic**, which is the one
            # case where sharing looks wrong at first glance: that line's λ is
            # half the primary's, so surely its structure factors differ?  They
            # do not.  ``structure_factors_squared`` takes *d*, never λ — the
            # form factors and the Debye-Waller factor are evaluated at
            # sinθ/λ = 1/2d, which is a property of the reflection.  A harmonic
            # diffracts the **same** hkl list with the same |F|²; what differs
            # is only *where* each reflection lands, and that is the per-line
            # ``tt_bragg`` below, with its own Lorentz factor, profile width and
            # window.  The single exception is anomalous dispersion, whose f′/f″
            # are functions of λ alone: a line whose pair differs from line 0's
            # draws the |F|² of its own.
            def f2_key():
                return (cell_key(), self._atom_key(ip, values))

            # WP-2380: each component draws the contributions whose width
            # slot names its family (``RowBlock.width``).  With one family
            # that is every contribution, the total |F|².
            f2_lines = None
            if cp.line_sites is not None:
                # a phase with a moment is a neutron phase and has no f′, so
                # this never meets the two-family draw below
                f2_lines = self._memo(
                    cp, "f2", f2_key,
                    lambda: self._line_f2(ip, d, values, cell))
                f2 = f2_lines[0]
                f2_ext = f2
            elif not split:
                f2 = self._memo(
                    cp, "f2", f2_key,
                    lambda: self._family_f2(ip, 0, d, values, cell))
                # the extinction variable reads the same array it always did
                f2_ext = f2
            else:
                # WP-1343: the two contributions as two arrays, one ``base``
                # each.  Both memo slots are live whichever component is being
                # built — the Jacobian's peak chain re-runs this method once
                # per column at a θ where most blocks did not move — and the
                # magnetic one is asked for here only when extinction is
                # actually evaluated.
                f2_nuc = self._memo(
                    cp, "f2", f2_key,
                    lambda: self._family_f2(ip, 0, d, values, cell))
                f2_m = None
                if component or not cp.skip_extinction:
                    f2_m = self._memo(
                        cp, "f2mag", f2_key,
                        lambda: self._family_f2(ip, 1, d, values, cell))
                f2 = f2_nuc if component == 0 else f2_m
                f2_ext = f2_nuc if cp.skip_extinction else f2_nuc + f2_m
            # multiplicity lifted onto the backend: a frozen numpy factor in a
            # product with traced values (backend/api.py)
            mult = xp.asarray(cp.reflections.multiplicity, dtype=np.float64)
            base = values[f"phases.{ip}.scale"] * mult * f2
            multipliers = []
            # March-Dollase preferred orientation: a line-independent per-hkl
            # intensity multiplier folded into ``base`` (P ≡ 1 when off, so this
            # leaves the intensity bit-identical then).  It rides ahead of the
            # extinction multiply — both commute — and the extinction variable x
            # still uses the raw |F|², not this product.
            if cp.po_axis is not None:
                P = self._memo(
                    cp, "po",
                    lambda: (cell_key(),
                             float(values[f"phases.{ip}.preferred_orientation.r"])),
                    lambda: self._po_factors(ip, values, cell))
                base = base * P
                multipliers.append(P)
            # spherical-harmonics texture (WP-1960): the same kind of
            # line-independent multiplier, folded in the same place; a phase
            # carries this or March-Dollase, never both
            if cp.tex_basis is not None:
                P = self._memo(
                    cp, "tex",
                    lambda: (cell_key(),
                             *(float(values[p]) for p in cp.tex_paths)),
                    lambda: self._texture_factors(ip, values, cell))
                base = base * P
                multipliers.append(P)
            # the same product for each line with a |F|² of its own (WP-2416)
            line_base = None
            if f2_lines is not None:
                line_base = [base]
                for own in f2_lines[1:]:
                    if own is f2:
                        line_base.append(base)
                        continue
                    b = values[f"phases.{ip}.scale"] * mult * own
                    for P in multipliers:
                        b = b * P
                    line_base.append(b)
            # primary extinction (model/extinction.py): a per-(line,
            # reflection) intensity multiplier folded in below.  ext=0 makes E
            # exactly 1 (Sabine's blend is sin²θ·1 + cos²θ·1, which is exactly
            # 1.0 in fp), so where the stage cannot move ext off zero the
            # whole chain is skipped rather than evaluated to ones — a
            # compile-time structural branch (``skip_extinction``), never one
            # on θ.  Otherwise it is evaluated unconditionally, and the off
            # state stays bit-identical anyway (purity (b)).
            # V moves with the cell, hence recomputed here rather than cached.
            ext = values.get(f"phases.{ip}.extinction", 0.0)
            # read by extinction alone, so built only where it is evaluated:
            # a column batch's cell (WP-1945) reaches this with arrays
            vol = None if cp.skip_extinction else cell_volume(*cell)

        # anisotropic strain is line-independent (it depends on hkl and the
        # cell, not on λ), so Λ is computed once and reused across the lines
        aniso = self._memo(
            cp, "aniso", lambda: (cell_key(), self._strain_key(ip, values)),
            lambda: self.strain_width(ip, values, d))

        # The three per-line blocks below were built inside the loop until
        # WP-1109 and are hoisted only so each can carry its own memo key; the
        # arithmetic and the order it happens in are unchanged.  Each names
        # exactly what it depends on, which is what a Jacobian column's
        # perturbation is compared against.
        positions = self._memo(
            cp, "pos", lambda: (cell_key(), self._shift_key(values),
                                self._peq_key(ip, values, ("shift",))),
            lambda: [self.apparent_two_theta(tt, values, phase=ip, d=d)
                     for tt in tt_bragg_lines])

        def width_key():
            return (cell_key(), self._strain_key(ip, values),
                    float(values["instrument.profile.u"]),
                    float(values["instrument.profile.v"]),
                    float(values["instrument.profile.w"]),
                    float(values["instrument.profile.x"]),
                    float(values["instrument.profile.y"]),
                    float(values[f"phases.{ip}.gauss_size"]),
                    float(values[f"phases.{ip}.gauss_strain"]),
                    float(values[f"phases.{ip}.lor_size"]),
                    float(self.lor_strain_term(ip, values)),
                    self._peq_key(ip, values, WIDTH_TARGETS))

        if component == 0:
            widths = self._memo(cp, "widths", width_key,
                                lambda: self._width_block(ip, values,
                                                          tt_bragg_lines, aniso,
                                                          d=d))
        else:
            widths = self._memo(
                cp, "widths_mag",
                lambda: (width_key(),
                         float(values[f"phases.{ip}.magnetic_lor_size"]),
                         float(values[f"phases.{ip}.magnetic_lor_strain"])),
                lambda: self._width_block(ip, values, tt_bragg_lines, aniso,
                                          magnetic=True, d=d))
        if cp.mode in ("lebail", "pawley"):
            lp_lines = absorb_lines = None
        else:
            lp_lines = self._memo(
                cp, "lp",
                lambda: (cell_key(), float(values["instrument.polarization"])),
                lambda: [lorentz_polarization(
                    tt, values["instrument.polarization"])
                    for tt in tt_bragg_lines])
            # µR/µt are frozen at compile, so the cell is the whole key
            absorb_lines = self._memo(
                cp, "abs", cell_key,
                lambda: [self._absorption(tt) for tt in tt_bragg_lines])
        # WP-2107: an ``intensity_factor`` equation, per line since it may
        # read θ.  Rietveld only: compile refuses one under Le Bail or Pawley,
        # whose extracted intensities would absorb it.
        factor_lines = None
        if cp.peq is not None and cp.peq.has("intensity_factor"):
            factor_lines = self._memo(
                cp, "peq_intensity",
                lambda: (cell_key(),
                         self._peq_key(ip, values, ("intensity_factor",))),
                lambda: [self.phase_term(ip, "intensity_factor", values, tt, d=d)
                         for tt in tt_bragg_lines])

        out = []
        for il, lam in enumerate(lams):
            w_line = values[f"instrument.source.lines.{il}.weight"]
            tt_bragg = tt_bragg_lines[il]
            pos = positions[il]
            gamma, eta = widths[il]
            if cp.mode in ("lebail", "pawley"):
                # extracted/refined intensities already absorb Lp
                intensity = base * w_line
            else:
                if line_base is not None:
                    base, f2_ext = line_base[il], f2_lines[il]
                intensity = base * w_line * lp_lines[il]
                if not cp.skip_extinction:
                    # the radiation sets |F|²'s unit, fm² or electrons²,
                    # and with it Sabine's prefactor (model/extinction.py)
                    intensity = intensity * sabine_extinction(
                        f2_ext, lam, vol, tt_bragg, ext,
                        neutron=cp.sites.b_coh is not None)
                # specimen absorption, model/absorption.py: cylinder, finite
                # flat reflection or flat transmission by geometry.  The
                # geometry test is a compile-time structural branch, permitted
                # by the same rule as _position_shift_deg; µR/µt are frozen, so
                # no θ-derived value is branched on.  Off returns the scalar
                # 1.0, which keeps a specimen-shape-free model off the code path
                # entirely rather than merely multiplying by ones.
                intensity = intensity * absorb_lines[il]
                # surface roughness (model/corrections.py): a per-(line,
                # reflection) depression of the low-angle intensity.  Rides
                # after extinction — all these multiplies commute — and, unlike
                # extinction, does not feed back into the extinction variable x.
                # It can now coexist with the absorption factor above (both are
                # flat-specimen quantities, and a thin rough layer is a real
                # specimen), which is why neither is written as an else-branch
                # of the other.
                rough = self._roughness_factor(tt_bragg, values)
                if rough is not None:
                    intensity = intensity * rough
                if factor_lines is not None:
                    intensity = intensity * factor_lines[il]
            # a reflection pushed off the sphere (λ/2d > 1 → NaN position)
            # carries exactly zero intensity: Lp of a NaN angle is NaN, and the
            # masked profile (purity (c)) would otherwise multiply NaN·0
            intensity = xp.where(xp.isfinite(pos), intensity, 0.0)
            out.append((pos, gamma, eta, intensity))
        return out

    def _reflection_profile(self, cp: CompiledPhase, il: int, k: int,
                            pos_k: float, gamma_k: float, eta_k: float,
                            sl: float, hl: float,
                            grid: np.ndarray | None = None, *,
                            component: int = 0, box=None, tail=None
                            ) -> np.ndarray | None:
        """Unit-area profile of one (line, reflection) on its frozen window.

        ``box`` is the reflection's monochromator box width
        (:meth:`box_widths`), required while that term is live (WP-2324), and
        ``tail`` its tail extent (:meth:`tail_extents`), likewise (WP-2351).
        Under FCJ each node's image is the kernel-convolved line, so the
        result is FCJ ∘ kernel, the order the box's precedent set.

        Returns ``None`` only for the frozen empty window (``i1 <= i0``, a
        compile-time structural branch).  A non-finite *position* is
        θ-dependent, so it is a where-mask instead (purity (c)): the profile
        is evaluated at a safe position and zeroed element-wise —
        ``phase_peaks`` zeroes the matching intensity, so a dead reflection
        contributes exactly 0 without a python branch.

        ``grid`` is the fit grid already lifted onto the active backend, hoisted
        by the caller: it is subtracted *from the left* of the θ-derived peak
        position, which torch requires be a tensor (backend/api.py), and lifting
        it once per forward call rather than once per reflection is the
        difference between one host→device copy and thousands.  ``None`` keeps
        the numpy buffer, which is what ``asarray`` would hand back anyway.
        """
        # WP-1343: ``component`` picks the frozen family — the magnetic
        # component's windows and node counts are its own (wider) ones, and
        # its FCJ memo slots are a separate ``variant`` because the memo keys
        # on (2θ, S/L, H/L) and *not* on the node count, which differs.
        win = cp.win if component == 0 else cp.win_mag
        fcj = cp.fcj_n if component == 0 else cp.fcj_n_mag
        i0, i1 = win[il, k]
        if i1 <= i0:
            return None
        self._need_box(box, "_reflection_profile")
        self._need_tail(tail, "_reflection_profile")
        xp = get_backend()
        finite = xp.isfinite(pos_k)
        pos_safe = xp.where(finite, pos_k, 0.0)
        x = (self.tt if grid is None else grid)[i0:i1]
        n_fcj = int(fcj[il, k])
        if n_fcj == 0:  # frozen node count — structural
            return xp.where(finite, self._profile(x - pos_safe, gamma_k, eta_k,
                                                  box, tail), 0.0)
        # FCJ images computed at the apparent position: the ≤0.1° detector
        # shifts change the aberration geometry negligibly (≪ node spacing)
        phi, omega = _cached_fcj_nodes(cp, il, k, component, pos_safe, sl, hl,
                                       n_fcj)
        prof = omega @ self._profile(x[None, :] - phi[:, None], gamma_k, eta_k,
                                     box, tail)
        return xp.where(finite, prof, 0.0)

    def _omega_batch(self, lay: "BatchLayout", pos: np.ndarray,
                     w1: np.ndarray, w2: np.ndarray, finite: np.ndarray,
                     sl: float, hl: float, spell: int,
                     box: np.ndarray | None = None,
                     tail: np.ndarray | None = None,
                     nodes: dict | None = None) -> np.ndarray:
        """(R, w_max) Ω planes for one phase's frozen rows — the batched twin
        of :meth:`_reflection_profile`, with the profile spelling left to the
        caller.

        ``spell`` is :data:`~rietx.model.compiled.SPELL_FORWARD` for the
        **forward** and :data:`~rietx.model.compiled.SPELL_BASIS` for the
        **derivative bases**.  That is a deliberate parameter, not an
        implementation detail: the two spell the Gaussian exponent differently
        and land 1-2 ulp apart by design (``model/profiles/pseudovoigt``), so a
        caller is declaring *which* Ω it is reproducing.  Handing the forward
        the bases' spelling would move every converged fit in its last digits
        (WP-1120), and it is the same declaration either path takes — the
        compiled kernel carries the flag rather than inferring it.

        Symmetric rows reproduce the per-row loop **bit for bit** — the same
        elementwise expressions, broadcast; an FCJ row's node mix is a batched
        matmul where the loop ran one dgemv, and agrees to rounding rather
        than to the bit (WP-1112's bar, unchanged here).

        Returned pad- and NaN-row-zeroed, which is what makes it safe to
        scatter whole planes through ``lay.idx`` (:func:`accumulate_planes`).

        ``box`` is the rows' monochromator box widths (``lay.gather`` of
        :meth:`box_widths`), required while that term is live (WP-2324), and
        ``tail`` the rows' tail extents (:meth:`_gather_tail`), likewise
        (WP-2351).  ``nodes`` holds each FCJ bucket's (offsets, weights) for a
        caller that redraws the same rows at other widths.
        """
        self._need_box(box, "_omega_batch")
        self._need_tail(tail, "_omega_batch")
        held = _HELD_PLANES.get()
        if (held is None or held[0] is not self or nodes is not None
                or spell != compiled.SPELL_FORWARD):
            return self._draw_omega(lay, pos, w1, w2, finite, sl, hl, spell,
                                    box, tail, nodes)
        inputs = (pos, w1, w2, finite, sl, hl, box, tail)
        entry = held[1].get(id(lay))
        if entry is not None and all(
                (a is None) == (b is None)
                and (a is None or np.array_equal(a, b, equal_nan=True))
                for a, b in zip(entry[1], inputs, strict=True)):
            return entry[2]
        omega = self._draw_omega(lay, *inputs[:6], spell, box, tail, None)
        omega.flags.writeable = False      # shared by every later hit
        held[1][id(lay)] = (lay, inputs, omega)
        return omega

    def _draw_omega(self, lay: "BatchLayout", pos: np.ndarray,
                    w1: np.ndarray, w2: np.ndarray, finite: np.ndarray,
                    sl: float, hl: float, spell: int, box: np.ndarray | None,
                    tail: np.ndarray | None, nodes: dict | None) -> np.ndarray:
        """:meth:`_omega_batch`, drawn."""
        omega = np.zeros((len(lay.i0), lay.w_max))
        shape_of = (self._profile if spell == compiled.SPELL_FORWARD
                    else self._profile_basis)

        def basis(xs, a, b, rows, extra):
            if box is not None:
                return shape_of(xs, a, b, box[(rows,) + (None,) * extra])
            if tail is not None:
                return shape_of(xs, a, b, None, tail[(rows,) + (None,) * extra])
            return shape_of(xs, a, b)

        # the compiled kernels are pseudo-Voigt only; a Voigt model, or one
        # drawing the box or the tail, keeps the numpy expression, which is
        # the shape dispatch one rank down
        fast = (self.shape != "voigt" and not self.box
                and self.inst_tail is None and compiled.enabled())
        srows = lay.buckets.get(0, np.zeros(0, dtype=np.int64))
        # a kernel writes inside each row's window alone, so only the numpy
        # expression leaves a pad tail to zero
        padded = False
        if len(srows) and not (fast and compiled.omega_symmetric(
                omega, lay.x, srows, pos, w1, w2, lay.width, spell)):
            padded = True
            omega[srows] = basis(lay.x[srows] - pos[srows, None],
                                 w1[srows, None], w2[srows, None], srows, 1)
        for n, rows_b in lay.buckets.items():
            if n == 0:
                continue
            phi_all, om_all = (fcj_offsets_weights_batch(pos[rows_b], sl, hl, n)
                               if nodes is None else nodes[n])
            if fast and compiled.omega_fcj(omega, lay.x, rows_b, w1, w2,
                                           lay.width, phi_all, om_all, spell):
                continue
            padded = True
            for a in range(0, len(rows_b), _BASES_CHUNK_ROWS):
                rs = rows_b[a:a + _BASES_CHUNK_ROWS]
                s = slice(a, a + _BASES_CHUNK_ROWS)
                phi, om = phi_all[s], om_all[s]
                x3 = lay.x[rs][:, None, :] - phi[:, :, None]
                omega[rs] = _node_mix(
                    om, basis(x3, w1[rs, None, None], w2[rs, None, None], rs, 2))
        if padded:
            np.multiply(omega, lay.mask, out=omega)
        if not finite.all():
            omega[~finite] = 0.0
        return omega

    def phase_component(self, ip: int, values: dict[str, float],
                        hkl_intensity: np.ndarray | None = None) -> np.ndarray:
        """Bragg contribution of one phase.

        Batched on numpy (WP-1120), the per-reflection loop on every traced
        backend — which is not a choice about speed but about what each path
        can express: ``fcj_offsets_weights_batch`` is numpy-only by intent,
        and ``backend/traced.py`` builds its own residual anyway.  The two
        agree bit for bit on symmetric rows and to rounding on FCJ rows; the
        loop is the oracle that says so (``_phase_component_scalar``).
        """
        if get_backend().name == "numpy":
            return self._phase_component_batched(ip, values, hkl_intensity)
        return self._phase_component_scalar(ip, values, hkl_intensity)

    def _phase_component_batched(self, ip: int, values: dict[str, float],
                                 hkl_intensity: np.ndarray | None = None
                                 ) -> np.ndarray:
        """One phase's Bragg contribution through the WP-1112 batched planes.

        Ω is built with :meth:`_profile` — the loop's own spelling, not the
        derivative bases' — and scattered by :func:`accumulate_planes`, whose
        bincount reproduces the loop's ``window_add`` order.  A non-finite
        position keeps the loop's semantics exactly: Ω is zeroed on that row
        and the intensity is *not*, so a NaN intensity still reaches the
        pattern, in both paths and at the same points.
        """
        cp = self.phases[ip]
        sl = values["instrument.geometry.axial_sl"]
        hl = values["instrument.geometry.axial_hl"]
        parts = []
        # WP-1343: one part per component.  With no second family this list
        # has exactly one entry and the call is the one that was here before,
        # so the accumulation order and every double are unchanged.
        for component, lay in ((0, cp.batch), (1, cp.batch_mag)):
            if lay is None:
                continue
            peaks = self.phase_peaks(ip, values, hkl_intensity,
                                     component=component)
            pos = lay.gather(peaks, 0)
            omega = self._omega_batch(
                lay, pos, lay.gather(peaks, 1), lay.gather(peaks, 2),
                np.isfinite(pos), sl, hl, compiled.SPELL_FORWARD,
                self._gather_box(lay, values, peaks),
                self._gather_tail(lay, values, peaks))
            parts.append((lay, [(lay.gather(peaks, 3), omega)]))
        return accumulate_planes(len(self.tt), parts)

    def _phase_component_scalar(self, ip: int, values: dict[str, float],
                                hkl_intensity: np.ndarray | None = None
                                ) -> np.ndarray:
        """The per-reflection loop: the traced backends' path, and the
        bit-identity oracle every batched claim is measured against."""
        xp = get_backend()
        y = xp.zeros_like(self.tt)
        grid = xp.asarray(self.tt, dtype=np.float64)  # lifted once, see below
        cp = self.phases[ip]
        sl = values["instrument.geometry.axial_sl"]
        hl = values["instrument.geometry.axial_hl"]
        # WP-1343: the components in the same order the batched path scatters
        # them, so the two paths stay each other's oracle.
        for component in (0, 1):
            if component and cp.batch_mag is None:
                continue
            win = cp.win if component == 0 else cp.win_mag
            peaks = self.phase_peaks(ip, values, hkl_intensity,
                                     component=component)
            boxes = self.box_widths(values, peaks)
            tails = self.tail_extents(values, peaks)
            for il, (pos, gamma, eta, intensity) in enumerate(peaks):
                for k in range(len(pos)):
                    prof = self._reflection_profile(
                        cp, il, k, pos[k], gamma[k], eta[k], sl, hl, grid,
                        component=component,
                        box=None if boxes is None else boxes[il][k],
                        tail=None if tails is None else tails[il][k])
                    if prof is None:
                        continue
                    i0, i1 = int(win[il, k, 0]), int(win[il, k, 1])
                    y = xp.window_add(y, i0, i1, intensity[k] * prof)
        return y

    def bragg_component(self, values: dict[str, float],
                        intensities: list[np.ndarray] | None = None) -> np.ndarray:
        y = get_backend().zeros_like(self.tt)
        for ip in range(len(self.phases)):
            y = y + self.phase_component(
                ip, values, None if intensities is None else intensities[ip])
        return y

    def evaluate(self, values: dict[str, float],
                 intensities: list[np.ndarray] | None = None) -> np.ndarray:
        """y_calc on the fit grid.  ``intensities`` (one per-hkl vector per
        phase) is required semantics for the hot loop in lebail/pawley mode;
        at-rest callers omit it and read the buffers."""
        if not self.peak_components:
            # The empty case is off at the *call*, not inside a summed zero
            # array: this is the hot loop, and a model that declares no peak
            # pays neither the allocation nor the add.  Both arms keep the
            # association they had — addition is not associative, so folding
            # these two returns into one would move every converged fit.
            return self.background(values) + self.bragg_component(values, intensities)
        return (self.background(values) + self.extra_peak_curve(values)
                + self.bragg_component(values, intensities))

    def evaluate_with_background(self, values: dict[str, float], *,
                                 bragg: np.ndarray | None = None
                                 ) -> tuple[np.ndarray, np.ndarray]:
        """``(evaluate(values), background(values))`` for one background pass.

        For an at-rest reader that needs both curves, such as an Rwp with its
        background-subtracted twin.  The sum is :meth:`evaluate`'s in its own
        association order, so the curve is bit-identical to it, declared
        peaks included (#441).

        ``bragg`` is :meth:`bragg_component` at ``values``, where the caller
        already holds it (a stage's :func:`window_loss`, WP-2354 C2), so the
        Bragg sum is not computed twice.  It enters the sum where
        :meth:`bragg_component` would, so the curve is the same bits.
        """
        y_bkg = self.background(values)
        if bragg is None:
            bragg = self.bragg_component(values)
        if not self.peak_components:
            return y_bkg + bragg, y_bkg
        return (y_bkg + self.extra_peak_curve(values) + bragg), y_bkg

    def evaluate_parts(self, values: dict[str, float]
                       ) -> tuple[np.ndarray, np.ndarray, list[np.ndarray]]:
        """``(evaluate(values), background(values), [phase_0, phase_1, …])``.

        For an at-rest reader that draws each phase beside the total, such as
        the GUI's preview route (WP-2125).  One Bragg pass serves both: each
        phase is computed once and the Bragg sum is :meth:`bragg_component`'s,
        zeros first and then the phases in order.  The total takes
        :meth:`evaluate`'s association, background first and the declared
        peaks before the Bragg sum, so it is bit-identical to it (pinned by
        ``tests/test_gui_preview.py``).
        """
        y_bkg = self.background(values)
        parts = [self.phase_component(ip, values) for ip in range(len(self.phases))]
        y = get_backend().zeros_like(self.tt)
        for comp in parts:
            y = y + comp
        if not self.peak_components:
            return y_bkg + y, y_bkg, parts
        return y_bkg + self.extra_peak_curve(values) + y, y_bkg, parts

    def phase_support(self, values: dict[str, float]) -> np.ndarray:
        """Each phase's integrated contribution ‖y_p/σ‖₂ over the fitted range.

        This is the phase scale's **conditional** z against the counting
        noise: its significance with every other parameter held, since y_p is
        linear in the scale and the scale's Jacobian column is y_p/(scale·σ).
        Holding the others can only shrink the scale's variance, so this
        bounds the full test, ``refine._answer_significance``, from above.
        That makes it the cheap screen against :data:`PHASE_SUPPORT_SIGMA`
        (WP-1523): a phase under it is unseen, with no Jacobian needed.  The
        stage-start hold reads it.

        **It cannot decide alone, because a pass can be noise.**  When the phase
        is absent, where its peaks sit and how wide they are is unidentified,
        so the fit picks both to match the noise.  That is the nuisance
        parameter present only under the alternative (Davies, R. B., 1977,
        *Biometrika* 64, 247-254), and every function of the fitted curve
        inherits the choice.  Measured on issue #481's frame redrawn over 20
        blank fits, this norm reached 3.1 to 4.4 once a released cell had
        chased the noise.  The full test is marginal over every column but
        those that only rescale intensities (another phase's scale among
        them), which counts that freedom to
        first order, and called 1 of the 20 seen.

        Measured on the **modelled contribution** rather than on ``scale``,
        because scale is degenerate with |F|², the profile widths and the line
        weights.  Against σ rather than a fraction of the pattern:
        what it competes with is counting statistics.
        """
        sigma = np.asarray(self.sigma, dtype=np.float64)
        out = np.zeros(len(self.phases), dtype=np.float64)
        for ip in range(len(self.phases)):
            y = np.asarray(self.phase_component(ip, values), dtype=np.float64)
            out[ip] = float(np.linalg.norm(y / sigma)) if len(y) else 0.0
        return out

    def reflection_support(self, ip: int, values: dict[str, float]
                           ) -> list[np.ndarray]:
        """Each reflection's integrated contribution ‖y/σ‖₂ over its window.

        :meth:`phase_support` one rank down — the same quantity over one
        (emission line, reflection) window instead of over the whole phase —
        so the two can be read against one threshold,
        :data:`PHASE_SUPPORT_SIGMA` (WP-1458, WP-1523).  That is
        :data:`~rietx.indexing.workflow.ABSENT_SIGMA`'s own test on a line:
        the line's net intensity against its propagated σ.  The contributions
        are non-negative, so a phase's norm is never below its strongest
        reflection's.  One array per emission line
        over the frozen reflection list, the layout :meth:`phase_peaks`
        returns.  A reflection whose frozen window is empty (generated in the
        compiler's margin, outside the fitted range) reads 0: nothing of it is
        on a point the data holds.

        Built from the Ω planes :meth:`phase_component` scatters, taken per row
        before the scatter rather than re-evaluated, and on the loop path
        (every traced backend) from the same per-reflection profile.
        Evaluate-only; never in the hot loop.
        """
        cp = self.phases[ip]
        sigma = np.asarray(self.sigma, dtype=np.float64)
        if cp.batch_mag is not None:
            return self._reflection_support_split(ip, values, sigma)
        peaks = self.phase_peaks(ip, values)
        out = [np.zeros(len(np.asarray(p[0]))) for p in peaks]
        if get_backend().name == "numpy":
            lay = cp.batch
            if not len(lay.i0):
                return out
            pos = lay.gather(peaks, 0)
            omega = self._omega_batch(
                lay, pos, lay.gather(peaks, 1), lay.gather(peaks, 2),
                np.isfinite(pos), values["instrument.geometry.axial_sl"],
                values["instrument.geometry.axial_hl"], compiled.SPELL_FORWARD,
                self._gather_box(lay, values, peaks),
                self._gather_tail(lay, values, peaks))
            # the planes are pad-zeroed (``_omega_batch``), so a pad slot adds
            # nothing to the sum of squares
            height = lay.gather(peaks, 3)[:, None] * omega / sigma[lay.idx]
            row = np.linalg.norm(height, axis=1)
            for il in range(len(lay.line_ptr) - 1):
                a, b = int(lay.line_ptr[il]), int(lay.line_ptr[il + 1])
                out[il][lay.k[a:b]] = row[a:b]
            return out
        sl = values["instrument.geometry.axial_sl"]
        hl = values["instrument.geometry.axial_hl"]
        boxes = self.box_widths(values, peaks)
        tails = self.tail_extents(values, peaks)
        for il, (pos, gamma, eta, intensity) in enumerate(peaks):
            for k in range(len(pos)):
                prof = self._reflection_profile(
                    cp, il, k, pos[k], gamma[k], eta[k], sl, hl,
                    box=None if boxes is None else boxes[il][k],
                    tail=None if tails is None else tails[il][k])
                if prof is None:
                    continue
                i0, i1 = int(cp.win[il, k, 0]), int(cp.win[il, k, 1])
                y = np.asarray(intensity[k] * prof, dtype=np.float64)
                out[il][k] = float(np.linalg.norm(y / sigma[i0:i1]))
        return out

    def _reflection_support_split(self, ip: int, values: dict[str, float],
                                  sigma: np.ndarray) -> list[np.ndarray]:
        """:meth:`reflection_support` for a phase drawn in two components.

        WP-1343.  Where the magnetic component has its own frozen family
        (:meth:`mag_split`) a reflection is the **sum** of two profiles on two
        windows, and reading the nuclear pass alone would give every
        magnetic-only reflection a support of zero — the reflection table's
        failure, one reader over.  So both components are drawn per (line,
        reflection) on the union of their windows and added before the norm
        is taken, which is the quantity the one-component path measures.
        Evaluate-only, and only ever reached by a split phase.
        """
        cp = self.phases[ip]
        sl = values["instrument.geometry.axial_sl"]
        hl = values["instrument.geometry.axial_hl"]
        comps = [(c, cp.win if c == 0 else cp.win_mag,
                  self.phase_peaks(ip, values, component=c)) for c in (0, 1)]
        comp_boxes = [self.box_widths(values, peaks) for _c, _w, peaks in comps]
        comp_tails = [self.tail_extents(values, peaks) for _c, _w, peaks in comps]
        out = [np.zeros(len(np.asarray(p[0]))) for p in comps[0][2]]
        for il in range(len(out)):
            for k in range(len(out[il])):
                spans = [(int(win[il, k, 0]), int(win[il, k, 1]))
                         for _c, win, _p in comps]
                live = [s for s in spans if s[1] > s[0]]
                if not live:
                    continue
                lo = min(s[0] for s in live)
                hi = max(s[1] for s in live)
                y = np.zeros(hi - lo, dtype=np.float64)
                for (c, _win, peaks), (i0, i1), boxes, tails in zip(
                        comps, spans, comp_boxes, comp_tails, strict=True):
                    pos, gamma, eta, intensity = peaks[il]
                    prof = self._reflection_profile(
                        cp, il, k, pos[k], gamma[k], eta[k], sl, hl, component=c,
                        box=None if boxes is None else boxes[il][k],
                        tail=None if tails is None else tails[il][k])
                    if prof is None:
                        continue
                    y[i0 - lo:i1 - lo] += np.asarray(intensity[k] * prof,
                                                     dtype=np.float64)
                out[il][k] = float(np.linalg.norm(y / sigma[lo:hi]))
        return out

    def extra_peak_support(self, values: dict[str, float]
                           ) -> list[tuple[float, int, float]]:
        """``(position, peak, support)`` of every declared peak's line images.

        The images :meth:`extra_peak_tick_positions` lists — same filter, same
        sort, so the two pair by index — each with the index of the peak it is
        an image of (into :attr:`peak_components`) and its integrated
        contribution ‖y/σ‖₂ over its window, :meth:`reflection_support`'s
        quantity for a declared peak.  The curve is :meth:`extra_peak_curve`'s
        term for that (peak, line), rebuilt here on numpy because that method
        returns the sum and this needs the terms.  An image whose frozen window is empty
        reads 0.  Evaluate-only.
        """
        sigma = np.asarray(self.sigma, dtype=np.float64)
        pol = values["instrument.polarization"]
        out: list[tuple[float, int, float]] = []
        for j, peak in enumerate(self.peak_components):
            center = float(values[peak.paths["center"]])
            area = float(values[peak.paths["area"]])
            gamma = float(values[peak.paths["fwhm"]])
            eta = float(values[peak.paths["eta"]])
            lp0 = lorentz_polarization(center, pol)
            reach = len(peak.lam_ratio) if peak.all_lines else 1
            for il in range(reach):
                pos = float(_line_image_deg(center, float(peak.lam_ratio[il]), np))
                if not np.isfinite(pos):
                    continue
                i0, i1 = int(peak.win[il, 0]), int(peak.win[il, 1])
                if i1 <= i0:
                    out.append((pos, j, 0.0))
                    continue
                gain = float(values[peak.weight_paths[il]])
                if il:
                    gain = gain * float(lorentz_polarization(pos, pol) / lp0)
                y = area * gain * pseudo_voigt(self.tt[i0:i1] - pos, gamma, eta)
                out.append((pos, j,
                            float(np.linalg.norm(np.asarray(y) / sigma[i0:i1]))))
        return sorted(out, key=lambda t: t[0])

    def phase_line_counts(self) -> np.ndarray:
        """How many (emission line, reflection) windows of each phase cover a point.

        Zero is the **limit** of :meth:`phase_support`, and a different
        statement from a small one: no line of the phase lies in the fitted
        range at all, so no value of its scale could make it visible and
        nothing about it is measurable here.  Worth separating because the two
        have different answers — a phase whose scale sits at its floor might
        appear in the next pattern of a series; a phase with no line in the
        window will not, whatever the specimen does.

        Read off the **frozen windows** rather than ``len(reflections)``: a
        reflection generated just outside the fitted ends (the compiler keeps
        a margin) has an empty window and contributes exactly as much as one
        that does not exist.  Frozen at stage compile like everything else the
        windows carry, so this is a fact about the stage, not about θ.

        A window is the reflection's profile reach, not its centre: a
        reflection whose centre lies outside the fitted range while its tail
        reaches into it **counts as a line**, since its column is not zero
        there (stated on #1103's follow-up).

        A phase drawing its magnetic component on its own, wider windows
        (``win_mag``, WP-1343) counts a reflection either window brings into
        range, since either one gives the scale a column; zero then means
        what the hold and the QPA read it as (WP-1958).
        """
        out = np.zeros(len(self.phases), dtype=np.int64)
        for ip, cp in enumerate(self.phases):
            inside = cp.win[:, :, 1] > cp.win[:, :, 0]
            if cp.win_mag is not None:
                inside = inside | (cp.win_mag[:, :, 1] > cp.win_mag[:, :, 0])
            out[ip] = int(np.count_nonzero(inside))
        return out

    # ------------------------------------------------------------------
    # analytic Jacobian support
    # ------------------------------------------------------------------
    def structural_f2_grads(self, ip: int, values: dict[str, float],
                            xyz_atoms=(), u_atoms=(), biso_atoms=(), occ_atoms=()
                            ) -> tuple[dict[int, np.ndarray], dict[int, np.ndarray],
                                       dict[int, np.ndarray], dict[int, np.ndarray]]:
        """``({j: (N, 3)}, {j: (N, 6)}, {j: (N,)}, {j: (N,)})``: ∂|F_N|² by
        the coordinates, the U^ij, the Biso and the occupancy of phase ip's
        atoms (WP-2314).

        Every atom asked for at once, from one expansion of the structure
        factor (``structure_factor.d_f2_d_sites``), because A is the
        expensive half and every atom's bracket comes from the same terms.
        The caller caches it for one Jacobian evaluation, as it does
        :meth:`moment_f2_grads`.  The coordinate and U^ij arrays are
        bit-identical to the single-atom kernels'
        (``tests/test_structural_hoist.py``); the Biso and occupancy arrays
        are held to their exact oracles (``tests/test_biso_occ_columns.py``).

        Where the phase's lines do not share one f′ + i·f″
        (``CompiledPhase.line_sites``, WP-2416) every array carries a
        **leading axis over the emission lines**: (L, N, 3) and so on.
        """
        cp = self.phases[ip]
        cell = tuple(values[f"phases.{ip}.cell.{k}"]
                     for k in ("a", "b", "c", "alpha", "beta", "gamma"))
        d = d_spacings(self._row_index(cp, values), *cell)
        xyz, occ, biso, uaniso, astar = self._site_values(ip, values, cell)

        def grads(sites):
            return d_f2_d_sites(cp.reflections.hkl, d, sites, xyz, occ, biso,
                                uaniso, astar, xyz_atoms=xyz_atoms, u_atoms=u_atoms,
                                biso_atoms=biso_atoms, occ_atoms=occ_atoms)

        if cp.line_sites is None:
            return grads(cp.sites)
        built = {id(s): s for s in cp.line_sites}
        built = {key: grads(s) for key, s in built.items()}
        lines = [built[id(s)] for s in cp.line_sites]
        return tuple({j: np.stack([line[kind][j] for line in lines])
                      for j in lines[0][kind]} for kind in range(4))

    def coordinate_intensity_grad(self, ip: int, j: int, coeffs: np.ndarray,
                                  values: dict[str, float], f2_grads=None
                                  ) -> list[np.ndarray] | None:
        """Per-line ∂intensity/∂u for a coordinate DOF u of atom j, phase ip.

        ``coeffs`` is the displacement direction ∂xyz/∂u — the DOF's column
        of the affine constraint block restricted to this atom's x, y, z
        rows.  Chains the analytic ∂|F|²/∂xyz (frozen op subsets,
        ``structure_factor.d_f2_d_xyz``) through the same scale ·
        multiplicity · line-weight · Lp factors as :meth:`phase_peaks`;
        positions and widths do not depend on coordinates, so the intensity
        scalar is the whole chain.  Le Bail intensities are extracted, not
        computed, so there is nothing to differentiate: returns ``None``.

        ``f2_grads`` is the ``{j: (N, 3)}`` half of :meth:`structural_f2_grads`
        at these ``values``, when the caller holds it; without it the
        structure factor is expanded for this one atom.
        """
        return self._structural_intensity_grad(ip, j, coeffs, values, f2_grads, False)

    def adp_intensity_grad(self, ip: int, j: int, coeffs: np.ndarray,
                           values: dict[str, float], f2_grads=None
                           ) -> list[np.ndarray] | None:
        """Per-line ∂intensity/∂u for an anisotropic-ADP DOF of atom j.

        The exact analogue of :meth:`coordinate_intensity_grad` with
        ``coeffs`` the site-symmetry U^ij *pattern* (the DOF's column of the
        constraint block restricted to the atom's six U rows) — see
        ``structure_factor.d_f2_d_uaniso``.  ADPs, like coordinates, move only
        the intensity scalar, not the peak positions or widths.
        ``f2_grads`` is the ``{j: (N, 6)}`` half of :meth:`structural_f2_grads`.
        """
        return self._structural_intensity_grad(ip, j, coeffs, values, f2_grads, True)

    def structural_grad_supported(self, ip: int) -> bool:
        """Whether the analytic coordinate/ADP columns are exact for this phase.

        **False when the phase carries a moment**, and this is a declared
        exclusion rather than an omission (the WP-1070 rule: an unstated
        exclusion is the column-comes-back-*wrong* class of bug).  A moment
        sits on the same coordinate and takes the same Debye-Waller factor as
        the nucleus, so ∂I/∂x has a magnetic term too, and
        ``structure_factor.d_f2_d_xyz`` computes only the nuclear one.  Rather
        than write a second analytic kernel for it, the dispatch drops such a
        phase to ``_peak_chain_column``, which re-runs ``phase_peaks`` at the
        perturbed θ and is therefore exact for whatever the intensity contains.
        The cost is one extra residual-shaped evaluation per structural column
        of a magnetic phase.
        """
        return self.phases[ip].magnetic is None

    def moment_grad_supported(self, ip: int) -> bool:
        """Whether the analytic moment columns are exact for phase ip (WP-1327).

        True for a Rietveld phase carrying a moment, with one declared
        exclusion: a phase drawing its magnetic component on its own family
        (:meth:`mag_split`) **while extinction is evaluated**.  There the
        attenuation reads the total |F|², so a moment also moves the nuclear
        component through E and the magnetic one through f2_m·dE/d|F|², a
        cross-component term :meth:`moment_intensity_grad` does not write.
        Such a phase keeps the peak-chain column, which re-runs
        :meth:`phase_peaks` per component and is exact for it.  The split
        draw with extinction skipped — the WP-1343 default — is covered: the
        moment then moves the magnetic component alone.
        """
        cp = self.phases[ip]
        if cp.mode != "rietveld" or cp.magnetic is None:
            return False
        return not (self.mag_split(ip) and not cp.skip_extinction)

    def moment_f2_grads(self, ip: int, values: dict[str, float]
                        ) -> dict[tuple[int, int], np.ndarray]:
        """``{(j, k): (N,)}`` ∂(p²⟨|F_⊥|²⟩)/∂ moment DOF k of atom j (WP-1327).

        Every DOF of the phase at once, because the projected total F_⊥ they
        all need is the expensive half
        (``crystallography.magnetic.scattering.d_magnetic_f2_d_dofs``).  The
        caller caches it for one Jacobian evaluation.
        """
        cp = self.phases[ip]
        cell = tuple(values[f"phases.{ip}.cell.{k}"]
                     for k in ("a", "b", "c", "alpha", "beta", "gamma"))
        d = d_spacings(self._row_index(cp, values), *cell)
        xyz, occ, biso, _u, _a = self._site_values(ip, values, cell)
        stol = 1.0 / (2.0 * np.asarray(d, dtype=np.float64))
        return d_magnetic_f2_d_dofs(cp.mag_members, cp.mag_seg, cp.mag_counts,
                                    stol, cp.magnetic, cell, xyz, occ, biso,
                                    self._moment_dofs(ip, values))

    def moment_angle_block_supported(self, ip: int) -> bool:
        """Whether phase ip's intensity is affine in p²⟨|F_⊥|²⟩ (WP-2068).

        The stationary-angle test's analytic curvature block chains the
        second derivative of |F_⊥|² through the same factors as the first,
        which is exact only where nothing between |F|² and the intensity
        depends on it.  :meth:`moment_grad_supported` plus extinction skipped:
        evaluated, extinction reads the total |F|² through x, and ∂²I picks up
        a dG/dx term the first-order chain has no place for.  Such a phase
        keeps the central differences.
        """
        return self.moment_grad_supported(ip) and self.phases[ip].skip_extinction

    def moment_f2_angle_block(self, ip: int, values: dict[str, float],
                              weights: list[dict[tuple[int, int], float]]
                              ) -> tuple[np.ndarray, np.ndarray]:
        """``(g, h)``, (N, k) and (N, k, k): ∂ and ∂² of p²⟨|F_⊥|²⟩ along k
        directions in phase ip's moment DOFs (WP-2068).

        ``weights[a]`` is ``{(atom, dof): coefficient}`` for direction a.
        The arithmetic is
        ``crystallography.magnetic.scattering.magnetic_f2_angle_block``'s, at
        :meth:`moment_f2_grads`' arguments.
        """
        cp = self.phases[ip]
        cell = tuple(values[f"phases.{ip}.cell.{k}"]
                     for k in ("a", "b", "c", "alpha", "beta", "gamma"))
        d = d_spacings(self._row_index(cp, values), *cell)
        xyz, occ, biso, _u, _a = self._site_values(ip, values, cell)
        stol = 1.0 / (2.0 * np.asarray(d, dtype=np.float64))
        return magnetic_f2_angle_block(cp.mag_members, cp.mag_seg, cp.mag_counts,
                                       stol, cp.magnetic, cell, xyz, occ, biso,
                                       self._moment_dofs(ip, values), weights)

    def moment_intensity_grad(self, ip: int, df2: np.ndarray,
                              values: dict[str, float]
                              ) -> list[list[np.ndarray]]:
        """Per component, per line, ∂intensity for a moment column (WP-1327).

        ``df2`` is the column's ∂(p²⟨|F_⊥|²⟩), already summed through C over
        the DOFs it moves.  One entry per drawn component, in
        ``DerivativeBases.components`` order.  On the ordinary draw the
        magnetic term is part of the one total |F|², so the chain is the
        coordinate columns' (:meth:`_f2_derivative_chain`).  On a split draw
        with extinction skipped (the only split case
        :meth:`moment_grad_supported` admits) the nuclear component does not
        move and the magnetic one carries the same chain, its E factor being
        exactly 1.
        """
        cp = self.phases[ip]
        cell = tuple(values[f"phases.{ip}.cell.{k}"]
                     for k in ("a", "b", "c", "alpha", "beta", "gamma"))
        d = d_spacings(self._row_index(cp, values), *cell)
        moved = self._f2_derivative_chain(ip, values, cell, d, df2)
        if not self.mag_split(ip):
            return [moved]
        return [[np.zeros_like(col) for col in moved], moved]

    def site_intensity_grad(self, ip: int, df2: np.ndarray,
                            values: dict[str, float]
                            ) -> list[np.ndarray] | None:
        """Per-line ∂intensity for a column moving site rows of phase ip only
        (WP-2314): coordinates, U^ij, Biso and occupancy, of any atoms.

        ``df2`` is the column's ∂|F_N|², already summed over the rows it
        moves from :meth:`structural_f2_grads`.  Every site row enters the
        intensity through |F_N|² alone, so the chain is the coordinate
        columns' (:meth:`_f2_derivative_chain`), with the same nuclear mask.
        ``None`` where :meth:`structural_grad_supported` says the nuclear
        derivative is not the whole one (a moment reads both) or outside
        Rietveld mode, where intensities are extracted.

        ``df2`` may be (N, K), K columns at once; each comes back as a
        one-column call would return it, bit for bit (the chain's docstring
        says why).  The Jacobian asks this once per phase (WP-2314 angle 2).
        On a phase with ``line_sites`` it carries the leading line axis of
        :meth:`structural_f2_grads`: (L, N) or (L, N, K).
        """
        if self.phases[ip].mode != "rietveld" or not self.structural_grad_supported(ip):
            return None
        cp = self.phases[ip]
        cell = tuple(values[f"phases.{ip}.cell.{k}"]
                     for k in ("a", "b", "c", "alpha", "beta", "gamma"))
        d = d_spacings(self._row_index(cp, values), *cell)
        # a satellite or a parent-forbidden row has no nuclear structure
        # factor, so it has no derivative of one either — the same mask
        # ``_nuclear_f2`` applies to the forward model, applied here so the
        # analytic column and the residual cannot disagree about a row the
        # forward model puts at exactly zero
        nuc = self._nuclear_mask(ip)
        if nuc is not None:
            columns = np.ndim(df2) == (2 if cp.line_sites is None else 3)
            df2 = df2 * (nuc[:, None] if columns else nuc)
        return self._f2_derivative_chain(ip, values, cell, d, df2)

    def _structural_intensity_grad(self, ip: int, j: int, coeffs: np.ndarray,
                                   values: dict[str, float], f2_grads, adp: bool
                                   ) -> list[np.ndarray] | None:
        if self.phases[ip].mode != "rietveld" or not self.structural_grad_supported(ip):
            return None
        if f2_grads is None:
            f2_grads = self.structural_f2_grads(
                ip, values, *(((), (j,)) if adp else ((j,), ())))[1 if adp else 0]
        return self.site_intensity_grad(
            ip, f2_grads[j] @ np.asarray(coeffs, dtype=np.float64), values)

    def _f2_derivative_chain(self, ip: int, values: dict[str, float],
                             cell: tuple, d: np.ndarray, df2: np.ndarray
                             ) -> list[np.ndarray]:
        """Per-line ∂intensity from a ∂|F|² that moves the phase's whole term.

        Everything :meth:`phase_peaks` applies after the structure factor, for
        a parameter that moves only |F|²: scale · multiplicity · P · w · Lp ·
        G · absorption · roughness, with G = E + x·dE/dx where extinction is
        evaluated.  The coordinate, ADP, Biso and occupancy columns reach it
        with ∂|F_N|², the moment columns (WP-1327) with ∂(p²⟨|F_⊥|²⟩) — both
        are terms of the one total |F|² that the non-split draw scales and
        attenuates.

        That total is built only where extinction is evaluated: a stage that
        cannot move extinction off zero pays no structure-factor evaluation
        for a factor it multiplies by exactly 1.

        ``df2`` may carry a column axis, (N, K) for K columns of one phase
        (WP-2314 angle 2).  Every factor is then built once and broadcast
        down the column axis, and each column meets the same multiplies in
        the same order as a one-column call, so column k of the result is
        bit-identical to the call with ``df2[:, k]``.  The chain's cost is
        then one per phase per Jacobian, where it was one per column.

        On a phase with ``line_sites`` (WP-2416) ``df2`` leads with the line
        axis, (L, N) or (L, N, K), and line l carries ``df2[l]`` through the
        same factors.
        """
        cp = self.phases[ip]
        per_line = cp.line_sites is not None
        if np.ndim(df2) == (3 if per_line else 2):
            def ax(f):
                return f[:, None] if np.ndim(f) == 1 else f
        else:
            def ax(f):
                return f
        d_base = ax(values[f"phases.{ip}.scale"] * cp.reflections.multiplicity) * df2
        # March-Dollase P multiplies the intensity and does not depend on the
        # coordinates/ADPs, so a structural move chains through it unchanged —
        # the analytic column must carry the same P the forward model folded in
        # (P ≡ None when off).  The r column itself comes from po_intensity_grad.
        P = self._po_factors(ip, values, cell)
        if P is not None:
            d_base = d_base * ax(P)
        # the texture multiplier chains through unchanged for the same reason
        P = self._texture_factors(ip, values, cell)
        if P is not None:
            d_base = d_base * ax(P)
        # extinction couples |F|² into the intensity twice (as the prefactor
        # and through x ∝ |F|²), so a coordinate, ADP, Biso or occupancy move
        # chains through the factor G = E + x·dE/dx (see model/extinction.py)
        # — at ext=0, x=0 makes G exactly 1 (purity (b)), so the stage that
        # cannot move ext off zero skips it exactly as ``phase_peaks`` does,
        # and every other stage applies it unconditionally.  Only these
        # pure-analytic columns need it explicitly; the scale/cell/extinction
        # columns pick it up from the FD-of-phase_peaks chain.
        ext = values.get(f"phases.{ip}.extinction", 0.0)
        # the extinction variable x is built from the whole reflection, so the
        # magnetic term belongs in it exactly as it does in ``phase_peaks``
        f2 = None
        if not cp.skip_extinction:
            f2 = self._line_f2(ip, d, values, cell)
        vol = cell_volume(*cell)
        out = []
        # λ read through ``line_lambdas``, never off the frozen tuple: a joint
        # fit may have moved a wavelength since compile, and a column built at
        # the compile-time λ would place this phase's peaks somewhere the
        # residual does not.
        for il, lam in enumerate(self.line_lambdas(values)):
            w_line = values[f"instrument.source.lines.{il}.weight"]
            tt_bragg = two_theta_deg(d, lam)
            col = (d_base[il] if per_line else d_base) * w_line * ax(lorentz_polarization(
                tt_bragg, values["instrument.polarization"]))
            if not cp.skip_extinction:
                E, dEdx, x = sabine_extinction_and_dx(
                    f2[il], lam, vol, tt_bragg, ext,
                    neutron=cp.sites.b_coh is not None)
                col = col * ax(E + x * dEdx)
            col = col * ax(self._absorption(tt_bragg))
            # roughness scales the intensity and does not depend on the
            # coordinates/ADPs, so a structural move chains through it
            # unchanged — carry exactly what phase_peaks folded in.
            rough = self._roughness_factor(tt_bragg, values)
            if rough is not None:
                col = col * ax(rough)
            # a peak equation's intensity factor reads no coordinate, so it
            # chains through unchanged, as roughness does (WP-2107)
            factor = self._intensity_factor(ip, values, tt_bragg, d)
            if factor is not None:
                col = col * ax(factor)
            out.append(col)
        return out

    def po_intensity_grad(self, ip: int, values: dict[str, float]
                          ) -> list[np.ndarray] | None:
        """Per-line ∂intensity/∂r for the March coefficient of phase ip.

        r enters the intensity only through the multiplier P_hkl(r) (Dollase
        1986), so ∂I/∂r = (∂P/∂r)·(intensity with P divided out) = (∂P/∂r)·base
        ·w·Lp·E — the same chain :meth:`phase_peaks` builds, with P replaced by
        ∂P/∂r.  ∂P/∂r is line-independent (the angles depend only on the cell),
        so it is computed once and reused across the emission lines.  Returns
        ``None`` when the phase has no PO block or outside Rietveld mode.
        """
        if self.phases[ip].mode != "rietveld":
            return None
        cp = self.phases[ip]
        if cp.po_axis is None:
            return None
        cell = tuple(values[f"phases.{ip}.cell.{k}"]
                     for k in ("a", "b", "c", "alpha", "beta", "gamma"))
        d = d_spacings(self._row_index(cp, values), *cell)
        gstar = reciprocal_metric_tensor(*cell)
        r = values[f"phases.{ip}.preferred_orientation.r"]
        _P, dP = march_dollase_and_dr(cp.po_members, cp.po_seg, cp.po_counts,
                                      cp.po_axis, gstar, r)
        return self._multiplier_columns(ip, values, cell, d, dP)

    def texture_intensity_grad(self, ip: int, path: str, values: dict[str, float]
                               ) -> list[np.ndarray] | None:
        """Per-line ∂intensity/∂C for one texture coefficient of phase ip (WP-1960).

        P is affine in C, so ∂P/∂C_t = w_t·K_t(h): the intensity with P divided
        out times that, built directly rather than as I/P so that a reflection
        where P = 0 is no division by zero.  Exact at any step, because the
        intensity is linear in C (root CLAUDE.md, the branch oracle).  Returns
        ``None`` when the phase has no texture block or outside Rietveld mode.
        """
        if self.phases[ip].mode != "rietveld":
            return None
        cp = self.phases[ip]
        if cp.tex_basis is None or path not in cp.tex_paths:
            return None
        t = cp.tex_paths.index(path)
        cell = tuple(values[f"phases.{ip}.cell.{k}"]
                     for k in ("a", "b", "c", "alpha", "beta", "gamma"))
        d = d_spacings(self._row_index(cp, values), *cell)
        # K and |F|² (``_multiplier_columns``) are common to every coefficient's
        # column, so a run of them builds each once
        harmonics = self._memo(cp, "tex_k", lambda: tuple(float(c) for c in cell),
                               lambda: self._texture_harmonics(ip, cell))
        dP = harmonics[:, t] * float(cp.tex_weights[t])
        return self._multiplier_columns(ip, values, cell, d, dP)

    def _multiplier_columns(self, ip: int, values: dict[str, float], cell: tuple,
                            d: np.ndarray, dP: np.ndarray
                            ) -> list[np.ndarray]:
        """The per-line chain :meth:`phase_peaks` puts after a multiplier P.

        scale·multiplicity·|F|²·∂P, carried through each line's weight, Lp,
        extinction, absorption and roughness, so the March-Dollase and texture
        columns share one copy of the chain.  P multiplies the whole
        reflection's intensity, so |F|² here is the total, magnetic term
        included, and the line's own (:meth:`_line_f2`).
        """
        cp = self.phases[ip]
        f2 = self._memo(
            cp, "f2_lines",
            lambda: (tuple(float(c) for c in cell),
                     tuple(float(x) for x in self.line_lambdas(values)),
                     self._atom_key(ip, values)),
            lambda: self._line_f2(ip, d, values, cell))
        # gated exactly like phase_peaks, and unconditional otherwise: E ≡ 1
        # exactly at ext=0 either way (purity (b))
        ext = values.get(f"phases.{ip}.extinction", 0.0)
        vol = cell_volume(*cell)
        out = []
        # λ read through ``line_lambdas``, never off the frozen tuple: a joint
        # fit may have moved a wavelength since compile, and a column built at
        # the compile-time λ would place this phase's peaks somewhere the
        # residual does not.
        for il, lam in enumerate(self.line_lambdas(values)):
            w_line = values[f"instrument.source.lines.{il}.weight"]
            tt_bragg = two_theta_deg(d, lam)
            if il == 0 or f2[il] is not f2[il - 1]:
                d_base = (values[f"phases.{ip}.scale"]
                          * cp.reflections.multiplicity * f2[il] * dP)
            col = d_base * w_line * lorentz_polarization(
                tt_bragg, values["instrument.polarization"])
            if not cp.skip_extinction:
                col = col * sabine_extinction(
                    f2[il], lam, vol, tt_bragg, ext,
                    neutron=cp.sites.b_coh is not None)
            col = col * self._absorption(tt_bragg)
            rough = self._roughness_factor(tt_bragg, values)
            if rough is not None:
                col = col * rough
            # a peak equation's intensity factor reads no coordinate, so it
            # chains through unchanged, as roughness does (WP-2107)
            factor = self._intensity_factor(ip, values, tt_bragg, d)
            if factor is not None:
                col = col * factor
            out.append(col)
        return out

    def scalar_chain_supported(self, path: str) -> bool:
        """Paths whose effect on y flows *only* through the per-peak scalars
        (position, Γ, η, intensity, and the box width where the monochromator
        box is live or the tail extent where the instrument's tail is) — the
        analytic-column chain rule applies.

        Excluded: background coefficients (their own exact columns), the FCJ
        axial ratios (they move the quadrature nodes — see
        ``derivative_bases``), and anything unknown (falls back to FD).
        """
        # An extra component is outside the per-peak scalar chain, and this
        # line is the declaration rather than the accident.  Its columns have
        # their own branch in ``optimize.least_squares._component_columns``
        # (WP-2116): a hump's closed form, a declared peak's difference of its
        # own curve, and the whole-model FD for a tie reaching anything else.
        # The exclusion is stated where the reach is claimed, next to the
        # ``surface_roughness`` clause that exists for the mirror-image reason
        # (an unstated *inclusion* costs a slow test, an unstated *exclusion*
        # is the class of bug WP-1070 filed — a column that comes back
        # **short** rather than raising).
        #
        # Short is what the component routes cannot be, and that is checkable
        # rather than hopeful: each writes ``J[:n_data, c]`` only, and a
        # component parameter's derivative on every row below the data block
        # is *identically* zero — the P-spline penalty rows are w·D₂·c in the
        # background *coefficients*, the Pawley rows are in the intensity
        # block, and a restraint row is a function of coordinates and cell.
        # A tie can carry a column onto a background coefficient as well,
        # and then the whole-model FD writes that coefficient's penalty rows
        # from the penalty matrix (``bkg_part`` in ``_make_jacobian``).
        if path.startswith("instrument.extra_components."):
            return False
        # A *declared sharp peak* widens what two instrument names reach, and
        # the widening is outside every analytic branch: ``extra_peak_curve``
        # scales each non-primary image by ``weight_l · Lp(2θ_l)/Lp(2θ_0)``, so
        # with a peak compiled, ``instrument.polarization`` and a line
        # ``weight`` move counts the per-peak scalar chain never sees.  Left
        # claimed, the column comes back **short** rather than raising — the
        # WP-1070 failure exactly: measured at 0 against a whole-model FD of
        # −1.75 on the Kα2 rows of a 500 counts·deg holder line.  Conditioned
        # on a peak actually being compiled, so a model without one keeps the
        # analytic column it has always had.  ``getattr`` because this
        # predicate is called unbound on ``None`` by a test that asks only
        # about a path.
        if getattr(self, "peak_components", ()) and (
                path == "instrument.polarization"
                or (path.startswith("instrument.source.lines.")
                    and path.endswith(".weight"))):
            return False
        if path.startswith("phases."):
            return True
        if path in ("instrument.zero_shift", "instrument.polarization"):
            return True
        # an instrument peak equation (WP-2107) moves the drawn position of
        # every phase's reflections, and through ``two_theta`` whatever a
        # phase equation reads of it, all per-peak scalars; a declared peak
        # is drawn where it is declared and never reads it.  A tail_extent
        # equation's coefficients move the tail extent alone, the fifth
        # per-peak scalar the chain differences against ``PhasePlanes.d_tail``
        # (WP-2351)
        if path.startswith("instrument.peak_equations."):
            return True
        if path.startswith("instrument.geometry.sample_"):
            return True
        # the two eq (4) offsets move the peak *position* and nothing else, so
        # they ride the same chain.  Spelled out rather than folded into a
        # prefix for the surface-roughness reason below.
        if path in tuple(f"instrument.geometry.{n}" for n in CAPILLARY_OFFSETS):
            return True
        # surface roughness scales the per-peak intensity and nothing else, so
        # it rides the same chain.  Spelled out rather than left to the
        # ``sample_`` prefix above: the path does not start with it, and the
        # silent consequence of missing it is a *correct* but whole-model-FD
        # column, i.e. a slow test rather than a failing one.
        if path.startswith("instrument.geometry.surface_roughness."):
            return True
        # u..y move Γ and η; the monochromator box's two coefficients
        # (WP-2324) move a fifth per-peak scalar, the box width, which the
        # chain differences against ``PhasePlanes.d_box``.  A box path on a
        # model compiled without the box raises in ``_peak_chain_at`` rather
        # than coming back as an all-zero column.
        if path.startswith("instrument.profile."):
            return True
        # Both source-line rows: the ``weight`` scales an already-placed peak,
        # and the ``wavelength`` moves one.  **The reach claim for λ is that
        # everything it touches is a per-peak scalar of this method's four**,
        # and it is checkable by enumeration — λ enters the model in exactly one
        # expression, ``two_theta_deg(d, λ)`` in :meth:`_cell_block`, and every
        # further use is a function of that angle: the widths (Caglioti in θ),
        # Lp, the specimen absorption factor, Sabine extinction, the roughness
        # depression.  All four scalars move, so no ``profile_derivs=False``
        # claim covers a free λ (``_INTENSITY_ONLY`` is an allow-list and does
        # not name it) and ``_require_basis`` would raise rather than shorten a
        # column if one ever did.
        #
        # Two things λ does *not* reach, both by declaration rather than by
        # accident.  f′/f″ are frozen onto ``PhaseSites.f_anom`` at compile, so
        # |F|² does not follow a refining λ — legitimate, because a calibration
        # error is ppm-scale and the dispersion tables are flat over that
        # (a 215 ppm move at 1.2 Å is 0.26 mÅ, far inside
        # ``LINE_SHARE_TOL``), and *required*, because a θ-dependent
        # dispersion would break the frozen-per-stage contract.  And the
        # reflection list, point windows and FCJ node counts are compile-time
        # discreteness, sized from ``line_wavelengths``: a free λ moves peaks
        # inside their frozen windows exactly as a free cell does.
        return path.startswith("instrument.source.lines.")

    def derivative_bases(self, values: dict[str, float],
                         intensities: list[np.ndarray] | None = None,
                         axial_derivs: bool = True,
                         profile_derivs: bool = True) -> "DerivativeBases":
        """Per-(phase, line, reflection) analytic profile-derivative bases.

        For each peak on its frozen window this computes Ω and the exact
        partials ∂Ω/∂pos, ∂Ω/∂Γ, ∂Ω/∂η (``pseudo_voigt_derivs``), and — for
        FCJ-smeared peaks — ∂Ω/∂(S/L), ∂Ω/∂(H/L).  Where the monochromator
        box is live (``CompiledModel.box``, WP-2324) Ω is the box-convolved
        line (``profiles.box.pv_box_derivs``) and a fifth plane, ∂Ω/∂b, joins
        them, with each peak's box width b beside it (``PhasePlanes.box``,
        ``.d_box``); the column sum gains ∂b_k/∂p·∂Ω/∂b.  Where the
        instrument's tail is live (``CompiledModel.inst_tail``, WP-2351) the
        same holds with the tail-convolved line (``profiles.tail``), the
        extent m and ∂Ω/∂m (``PhasePlanes.tail``, ``.d_tail``).  A parameter
        column is then

            ∂y/∂p = Σ_k [ ∂I_k/∂p·Ω_k + I_k·(∂pos_k/∂p·∂Ω/∂pos
                          + ∂Γ_k/∂p·∂Ω/∂Γ + ∂η_k/∂p·∂Ω/∂η) ]

        where the per-reflection scalar derivatives come from cheap finite
        differences of :meth:`phase_peaks` (per-reflection work only; the
        expensive per-point part above is exact).  FCJ node positions/weights
        depend smoothly on (pos, S/L, H/L); their derivatives are finite-
        differenced on the node vectors themselves (≤64 numbers per peak).

        ``axial_ok`` is False when FCJ nodes exist at apertures where the
        aberration is off (both zero, :func:`~.profiles.fcj.fcj_live`).  A
        refinement freeing them from there starts where the node-FD has no
        smear to difference, so the axial columns fall back to plain FD.  One
        zero aperture is a live aberration and keeps its node-FD columns
        (WP-1953).

        ``axial_derivs=False`` skips the two aperture node-FD evaluations and
        leaves every ∂Ω/∂sl, ∂Ω/∂hl entry ``None`` (WP-0605 task 0): they
        exist only to build the axial S/L, H/L Jacobian columns, so a caller
        that will not build them — ``_make_jacobian`` in any stage where
        neither axial parameter is free — should not pay two FCJ node
        generations per (line, reflection) per iteration for them.  The
        default keeps the full contract for the FitReport consumers
        (report/layer1.py reads ∂Ω/∂sl unconditionally).

        ``profile_derivs=False`` is the same bargain one term earlier and it is
        the larger one: it leaves ∂Ω/∂pos, ∂Ω/∂Γ and ∂Ω/∂η ``None`` and takes
        Ω from :meth:`_profile_basis` — the derivative form's own arithmetic
        with the partials dropped, and deliberately *not* the plain
        :meth:`_profile` the forward uses, so the bases cannot shift under a
        caller's decision about which partials it needs — so a stage
        whose free parameters move only *intensities* — scale, Biso, the
        coordinates and ADPs, extinction, the March coefficient, a line weight
        — stops paying for three partials nothing reads.  The three terms are
        multiplied by ∂pos/∂p, ∂Γ/∂p and ∂η/∂p, which are then identically
        zero, so this removes a multiply by zero rather than an approximation.
        It implies ``axial_derivs=False``: ∂Ω/∂(S/L) is built from ∂Ω/∂x.
        The caller owns the claim, and ``_peak_chain_column`` **verifies** it
        against the scalars it finite-differences anyway — a wrong claim raises
        there and names the path, rather than silently leaving the column
        short, which is what the whole-model FD fallback exists to prevent.

        Since WP-1112 the build is **batched** over ``CompiledPhase.batch``:
        one kernel evaluation for a phase's symmetric rows, one per frozen
        node count for its FCJ rows (node generation vectorised, the
        node-weighted sums as matmuls, the kernel stage chunked to bound the
        transient (rows, nodes, w_max) planes).  Symmetric rows reproduce the
        per-row loop **bit for bit** — same elementwise expressions,
        broadcast — while an FCJ row's matmul replaces a per-reflection dgemv
        and agrees to rounding, not to the bit (the WP-1112 gate record has
        the measured bars).  The ragged ``entries`` view and its None
        patterns are unchanged.
        """
        if not profile_derivs:
            axial_derivs = False
        sl = values["instrument.geometry.axial_sl"]
        hl = values["instrument.geometry.axial_hl"]
        h_pos, h_ax = 1e-5, AXIAL_NODE_STEP
        # d_sl/d_hl exist only while the aberration acts; at both apertures
        # zero the axial columns fall back to FD (``axial_ok``)
        build_axial = axial_derivs and fcj_live(sl, hl)
        n_ph = len(self.phases)
        peaks_all: list = [None] * n_ph
        planes_all: list = [None] * n_ph
        # WP-1343: the magnetic component's own planes, ``None`` per phase
        # whose second family was not built — which is every phase of every
        # fit at the default, so the lists below are the ones that were here.
        peaks_mag: list = [None] * n_ph
        planes_mag: list = [None] * n_ph
        axial_ok = True
        jobs = []
        for ip, cp in enumerate(self.phases):
            jobs.append((ip, cp, 0, cp.batch))
            if cp.batch_mag is not None:
                jobs.append((ip, cp, 1, cp.batch_mag))
        for ip, cp, component, lay in jobs:
            # the expansion point every peak-chain column of this Jacobian
            # differences against: pinned, so no run of columns evicts it
            # (``_memo``, WP-1945)
            with _pinning_expansion_point():
                peaks = self.phase_peaks(
                    ip, values, None if intensities is None else intensities[ip],
                    component=component)
            if component:
                peaks_mag[ip] = peaks
            else:
                peaks_all[ip] = peaks

            def _store(pp, _ip=ip, _component=component):
                if _component:
                    planes_mag[_ip] = pp
                else:
                    planes_all[_ip] = pp

            n_rows, w_max = len(lay.i0), lay.w_max
            pos = lay.gather(peaks, 0)
            w1 = lay.gather(peaks, 1)
            w2 = lay.gather(peaks, 2)
            inten = lay.gather(peaks, 3)
            # WP-2324: the rows' box widths, ``None`` while the term is off;
            # WP-2351: the rows' tail extents, likewise
            box = self._gather_box(lay, values, peaks)
            tail = self._gather_tail(lay, values, peaks)
            finite = np.isfinite(pos)
            has_fcj = bool(np.any((lay.fcj > 0) & finite))
            if has_fcj and not fcj_live(sl, hl):
                axial_ok = False
            d_pos = d_gamma = d_eta = d_sl = d_hl = None
            if not profile_derivs:
                # Ω alone, through the shared batched builder — in the bases'
                # own spelling, which the forward's is deliberately not
                omega = self._omega_batch(lay, pos, w1, w2, finite, sl, hl,
                                          compiled.SPELL_BASIS, box, tail)
                _store(PhasePlanes(
                    layout=lay, finite=finite, pos=pos, w1=w1, w2=w2,
                    inten=inten, omega=omega, d_pos=None, d_gamma=None,
                    d_eta=None, d_sl=None, d_hl=None, box=box, d_box=None,
                    tail=tail, d_tail=None))
                continue
            omega = np.zeros((n_rows, w_max))
            d_pos = np.zeros((n_rows, w_max))
            d_gamma = np.zeros((n_rows, w_max))
            d_eta = np.zeros((n_rows, w_max))
            d_box = None if box is None else np.zeros((n_rows, w_max))
            d_tail = None if tail is None else np.zeros((n_rows, w_max))
            if build_axial and has_fcj:
                d_sl = np.zeros((n_rows, w_max))
                d_hl = np.zeros((n_rows, w_max))
            # pseudo-Voigt only: a Voigt model, or one drawing the box or the
            # tail, keeps the numpy expressions
            fast = (self.shape != "voigt" and box is None and tail is None
                    and compiled.enabled())
            srows = lay.buckets.get(0, np.zeros(0, dtype=np.int64))
            if len(srows) and not (fast and compiled.bases_symmetric(
                    omega, d_pos, d_gamma, d_eta, lay.x, srows, pos, w1, w2,
                    lay.width)):
                got = self._profile_derivs(
                    lay.x[srows] - pos[srows, None],
                    w1[srows, None], w2[srows, None],
                    None if box is None else box[srows, None],
                    None if tail is None else tail[srows, None])
                pv, ddx, ddg, dde = got[:4]
                omega[srows] = pv
                d_pos[srows] = -ddx
                d_gamma[srows] = ddg
                d_eta[srows] = dde
                if d_box is not None:
                    d_box[srows] = got[4]
                if d_tail is not None:
                    d_tail[srows] = got[4]
            for n, rows_b in lay.buckets.items():
                if n == 0:
                    continue
                nodes = fcj_offsets_weights_batch(pos[rows_b], sl, hl, n)
                shift = fcj_offsets_weights_batch(
                    pos[rows_b] + h_pos, sl, hl, n)
                axl = axh = None
                if d_sl is not None:
                    axl = _aperture_node_derivs(nodes, pos[rows_b], sl, hl,
                                                n, h_ax, 0)
                    axh = _aperture_node_derivs(nodes, pos[rows_b], sl, hl,
                                                n, h_ax, 1)
                if fast and compiled.bases_fcj(
                        omega, d_pos, d_gamma, d_eta, d_sl, d_hl, lay.x,
                        rows_b, w1, w2, lay.width, nodes[0], nodes[1],
                        (shift[0] - nodes[0]) / h_pos,
                        (shift[1] - nodes[1]) / h_pos,
                        None if axl is None else (*axl, *axh)):
                    continue
                for a in range(0, len(rows_b), _BASES_CHUNK_ROWS):
                    rs = rows_b[a:a + _BASES_CHUNK_ROWS]
                    s = slice(a, a + _BASES_CHUNK_ROWS)
                    phi, om = nodes[0][s], nodes[1][s]
                    x3 = lay.x[rs][:, None, :] - phi[:, :, None]
                    got = self._profile_derivs(
                        x3, w1[rs, None, None], w2[rs, None, None],
                        None if box is None else box[rs, None, None],
                        None if tail is None else tail[rs, None, None])
                    pv, ddx, ddg, dde = got[:4]
                    omega[rs] = _node_mix(om, pv)
                    d_gamma[rs] = _node_mix(om, ddg)
                    d_eta[rs] = _node_mix(om, dde)
                    if d_box is not None:
                        d_box[rs] = _node_mix(om, got[4])
                    if d_tail is not None:
                        d_tail[rs] = _node_mix(om, got[4])
                    # node-FD ∂Ω/∂pos: a frozen count keeps both node sets the
                    # same shape, so the scalar loop's length-mismatch fallback
                    # has no batched counterpart
                    dphi = (shift[0][s] - phi) / h_pos
                    dom = (shift[1][s] - om) / h_pos
                    d_pos[rs] = _node_mix(dom, pv) - _node_mix(om * dphi, ddx)
                    for planes, var in ((d_sl, axl), (d_hl, axh)):
                        if planes is None:
                            continue
                        dphi, dom = var[0][s], var[1][s]
                        planes[rs] = (_node_mix(dom, pv)
                                      - _node_mix(om * dphi, ddx))
            # Make the planes scatter-safe for the batched accumulators
            # (optimize/least_squares): zero the pad tail — its garbage points
            # at a real in-window index through ``lay.idx`` — and the NaN rows
            # of a non-finite position, which the ragged view never serves but
            # a whole-plane term would otherwise multiply into NaN.  In-window
            # finite values are multiplied by 1.0, which preserves their bits,
            # so the ragged view is unchanged.
            for pl in (omega, d_pos, d_gamma, d_eta, d_sl, d_hl, d_box, d_tail):
                if pl is None:
                    continue
                np.multiply(pl, lay.mask, out=pl)
                if not finite.all():
                    pl[~finite] = 0.0
            _store(PhasePlanes(
                layout=lay, finite=finite, pos=pos, w1=w1, w2=w2, inten=inten,
                omega=omega, d_pos=d_pos, d_gamma=d_gamma, d_eta=d_eta,
                d_sl=d_sl, d_hl=d_hl, box=box, d_box=d_box, tail=tail,
                d_tail=d_tail))
        return DerivativeBases(planes=planes_all, peaks=peaks_all,
                               axial_ok=axial_ok, planes_mag=planes_mag,
                               peaks_mag=peaks_mag)

    # ------------------------------------------------------------------
    def lebail_update(self, values: dict[str, float], n_cycles: int = 1,
                      *, tol: float = 0.0, misfit_tol: float = 0.0,
                      check: Callable[[], None] | None = None
                      ) -> tuple[int, bool | None]:
        """Refresh per-hkl intensities by observed-intensity partitioning.

        Per-hkl intensities are shared across emission lines: reflection k
        contributes through every line l with profile mass w_l·Ω_lk, so

            I_k ← I_k · Σ_l Σ_i w_l·Ω_lk,i · y_obs,i / y_calc,i
                  / Σ_l w_l·Σ_i Ω_lk,i

        which is a fixed point when y_obs = y_calc (Le Bail et al., 1988).  This
        *is* the Le Bail step.  Pawley mode never runs it: its intensities start
        flat at compile and the least-squares run refines them (WP-2062).

        **Both patterns are whole, the background in each** (issue #1552).  MAUD's
        Le Bail does the same by default.  GSAS-II divides the net counts
        instead and drops those below the background, and so did rietx
        until 1.16.  That keeps the noise above the background and loses the
        noise below it: on simulated LaB₆ peaks of 2 000 counts over 200 the
        intensities read 86 % high at the median, and 2 % high this way.  Emission
        tomography meets the same bias where it zeroes subtracted counts, and
        keeps the background in the mean to avoid it (Ahn & Fessler 2004, *IEEE
        Trans. Med. Imaging* 23, 591).

        **A fixed count, ``tol=0``, divides the net counts**, max(y_obs − y_bkg, 0)
        over y_bragg, the Bragg part of y_calc.  It repeats what a step stored
        before 1.12 ran, and it nears an answer in a few cycles from
        a flat start, where the whole pattern's step needs more as the background grows.
        A step stored by 1.12 to 1.15 ran a stop on the net counts, which is gone,
        so a replay draws the intensities it stores.

        **y_bragg spans every phase, and that is what makes the partition a
        partition** (WP-1028 §(g)).  The shares Σ_p Σ_k I_k·Ω_k / y_bragg sum to
        exactly 1 at every channel, so the whole of ``net`` is handed out once.
        Building the denominator per phase — as this did before v1.0 — makes
        *each* phase claim the entire observed excess in its own windows, so
        wherever two phases overlap the same counts are issued twice.  Measured
        on a synthetic LaB₆ + CaF₂ pattern: Σ y_bragg settles at **1.79 ×** the
        observed excess.  Note the shape of that failure, because the WP that
        filed it described a different one — it converges, to a *fixed*
        overcount, rather than inflating without bound; the Rwp table it was
        filed with (742-3334 % at two phases, 2.6e5 % at three) is the
        overcount compounding through the profile stages that follow, not the
        partition running away by itself.

        **Stopping** (WP-1542, B11; WP-2316).  ``tol=0`` runs exactly
        ``n_cycles`` of this step.  Above it, ``n_cycles`` is a cap and
        :func:`_newton_partition` solves the step's fixed point: plain cycles
        to a start, then projected Newton, until a step moves a share of the
        Bragg counts no larger than ``tol``: Σ_k A_k·|ΔI_k| / Σ_k A_k·I_k,
        with A_k = Σ_l w_l·Σ_i Ω_lk,i the counts a unit intensity lays on the
        pattern.  Weighted by A_k because a reflection falling to the floor
        shrinks by a constant fraction of itself per cycle for as long as it
        lives, so an unweighted largest relative change never ends.  A cycle
        counts one Newton iteration as one.

        Only the intensities move between cycles, so the background and the
        profiles are built once.  The adds keep the order the per-reflection
        loop had, so a fixed count is bit-identical to it: ``np.add.at`` on one
        buffer, and each window's own ``sum``, which ``reduceat`` is not bit
        for bit.  A partition with a stop has no such loop to match, so its
        plain cycles are two products with the matrix Newton reads
        (:meth:`_partition_system`).  On 2 709 reflections of a lab doublet at
        broad windows it holds 0.7 GB beside the model, where the flat lists a
        fixed count reads held 2.4 GB (WP-2036).

        ``misfit_tol`` above zero stops a partition with a ``tol`` earlier, for a
        caller that reads its Rwp and not its intensities (the report's Le Bail
        gap, WP-2004).  In counts the Newton decrement predicts the fall in χ²
        still to come, so half of it over χ² is the relative fall in Rwp.  The
        partition stops once that is no larger than ``misfit_tol`` for
        :data:`LEBAIL_MISFIT_STREAK` iterations running.  It is a prediction and
        not a bound: at 1e-3 the Rwp ended up to 4.4e-3 from its settled value.

        ``check`` runs before every cycle and every Newton iteration, because
        a partition can outlast a whole solve and a cancel must not wait for it.  What it raises leaves
        the at-rest buffers as they were.

        Runs *between* least-squares solves, so it may commit to the at-rest
        buffers — but it threads the intensity vectors functionally through its
        own cycles and writes each phase's buffer exactly once at the end.

        Returns the cycles it ran, and whether a stop was met: ``None`` at
        ``tol=0``, or where nothing ran, since nothing was asked.
        """
        # the structure-free phases partition; a phase fitted from its
        # structure beside them (WP-2321) is a fixed curve, subtracted below
        owners = [ip for ip, cp in enumerate(self.phases) if cp.mode != "rietveld"]
        if not owners:
            raise RuntimeError("lebail_update on a Rietveld-mode model")
        if n_cycles < 1:
            return 0, None
        # clause 3, and the one thing a peak-landing member costs that a
        # background-landing one does not: a hump is inside ``background``
        # and so is subtracted for free, a peak has to be subtracted here.
        # Without it the phases are handed shares of counts that belong to
        # a holder.
        rest = self.y_obs - self.background(values) - self.extra_peak_curve(values)
        for ip, cp in enumerate(self.phases):
            if cp.mode == "rietveld":
                rest = rest - self.phase_component(ip, values)
        intens = [np.asarray(self.phases[ip].hkl_intensity, dtype=np.float64)
                  for ip in owners]
        ends = np.cumsum([vec.size for vec in intens])[:-1]
        x = np.concatenate(intens)
        if tol > 0.0:
            x, run, settled = self._settle_partition(
                values, owners, x, rest, n_cycles, tol, check, misfit_tol)
        else:
            run, settled = n_cycles, None
            net = np.asarray(get_backend().maximum(rest, 0.0))
            terms = self._partition_terms(values, owners)
            for _ in range(n_cycles):
                if check is not None:
                    check()
                x = np.concatenate(self._partition_cycle(
                    np.split(x, ends), terms, net))
        for ip, vec in zip(owners, np.split(x, ends), strict=True):
            self.phases[ip].hkl_intensity = vec
        return run, settled

    def _partition_cycle(self, vectors: list[np.ndarray],
                         terms: list[list[_PartitionLine]],
                         net: np.ndarray) -> list[np.ndarray]:
        """One Le Bail step from ``vectors``, each phase's new intensities.

        The adds keep the per-reflection loop's order (:meth:`lebail_update`).
        """
        # the total Bragg curve the reflections are shares of
        y_bragg = np.zeros(self.tt.shape, dtype=np.float64)
        counts = []
        for vec, lines in zip(vectors, terms, strict=True):
            counts.append([(vec * line.weight)[line.owner] * line.omega
                           for line in lines])
            for line, curve in zip(lines, counts[-1], strict=True):
                np.add.at(y_bragg, line.channel, curve)
        new_vectors = []
        for vec, lines, curves in zip(vectors, terms, counts, strict=True):
            num = np.zeros_like(vec)
            den = np.zeros_like(vec)
            for line, taken in zip(lines, curves, strict=True):
                # each reflection takes its share of net out of the total,
                # in place of the curve, which nothing reads after this
                denom = y_bragg[line.channel]
                good = denom > 1e-12
                if good.all():
                    taken /= denom
                    mass = line.w_line * line.mass
                else:
                    np.divide(taken, denom, out=taken, where=good)
                    taken[~good] = 0.0
                    mass = np.where(np.logical_or.reduceat(good, line.start),
                                    line.w_line * line.mass, 0.0)
                taken *= net[line.channel]
                num[line.first] += [taken[i0:i1].sum() for i0, i1 in line.spans]
                den[line.first] += mass
            new_vectors.append(np.maximum(
                np.divide(num, den, out=vec.copy(), where=den > 0.0),
                LEBAIL_INTENSITY_FLOOR))
        return new_vectors

    def _settle_partition(self, values: dict[str, float], owners: list[int],
                          x: np.ndarray, rest: np.ndarray, cap: int, tol: float, check: Callable[[], None] | None,
                          misfit_tol: float) -> tuple[np.ndarray, int, bool]:
        """:meth:`lebail_update`'s partition with a stop, from the intensities ``x``.

        ``rest`` is the observed pattern less every curve beneath the peaks.
        """
        a, area = self._partition_system(values, owners)
        sigma = np.asarray(self.sigma, dtype=np.float64)
        weighted = np.isfinite(sigma) & (sigma > 0.0)
        counts = np.array(self.y_obs, dtype=np.float64)
        under = counts - np.asarray(rest, dtype=np.float64)
        # data with a background already taken out scatter below zero.  One
        # constant under both leaves their difference and lifts every count to
        # zero (the shifted Poisson model; Yavuz & Fessler 1998, Med. Image
        # Anal. 2, 369, for the form; the size is the smallest that keeps the
        # problem convex).  A channel with no weight does not set it
        lift = -min(0.0, float(counts[weighted].min(initial=0.0)),
                    float(under[weighted].min(initial=0.0)))
        counts = np.maximum(counts + lift, 0.0)
        under = np.maximum(under + lift, 0.0)
        at = a.T        # the same arrays, read by row

        def cycle(x: np.ndarray) -> tuple[np.ndarray, float]:
            """One partition: the new intensities and the share of the Bragg
            counts that moved."""
            if check is not None:
                check()
            # the whole calculated pattern, which the observed one is divided by
            y = a @ x + under
            num = x * (at @ np.divide(counts, y, out=np.zeros_like(y), where=y > 1e-12))
            # a window with no curve over the cut anywhere needs no case of its
            # own: its intensity is at the floor, or under it
            new = np.maximum(np.divide(num, area, out=x.copy(), where=area > 0.0),
                             LEBAIL_INTENSITY_FLOOR)
            held = float((area * new).sum())
            share = float((area * np.abs(new - x)).sum()) / held if held > 0.0 else 0.0
            return new, share

        sizes = [self.phases[ip].hkl_intensity.size for ip in owners]
        offsets = np.cumsum([0, *sizes[:-1]])
        groups = [[int(off) + k for k in g]
                  for off, ip in zip(offsets, owners, strict=True)
                  for g in self.phases[ip].lattice_groups]
        # the data's variance per unit of intensity, 1 on counts.  Of the lifted
        # ones, since the solve's curvature is theirs
        total = float(counts[weighted].sum())
        variance = float((sigma[weighted] ** 2).sum()) / total if total > 0.0 else 1.0
        aim = counts[weighted]

        def near(y: np.ndarray, fall: float) -> bool:
            misfit = (aim - y[weighted]) / sigma[weighted]
            return fall <= 2.0 * misfit_tol * float(misfit @ misfit)

        return _newton_partition(cycle, x, cap, tol, area, a, counts, groups, check,
                                 variance, near if misfit_tol > 0.0 else None, under)

    def _partition_system(self, values: dict[str, float], owners: list[int]
                          ) -> tuple[sp.csc_matrix, np.ndarray]:
        """A, points × reflections over the phases ``owners``, and the counts a
        unit intensity of each reflection lays on the pattern, Σ_l w_l·Σ_i Ω_lk,i.

        A·I is the y_bragg a cycle builds: column k is reflection k's curve per
        unit intensity, Σ_l weight_lk·Ω_lk, on the window points of every
        emission line.  It is written a few rows at a time off the planes the
        forward model draws, so nothing the size of the windows is held beside
        it but those planes.  The profiles are :meth:`_partition_terms`'s, and
        so is the test for a reflection with none.
        """
        sl = values["instrument.geometry.axial_sl"]
        hl = values["instrument.geometry.axial_hl"]
        batched = get_backend().name == "numpy"
        phases, areas = [], []
        for ip in owners:
            cp = self.phases[ip]
            n = len(cp.reflections)
            peaks = self.phase_peaks(ip, values, np.ones(n))
            total, area = None, np.zeros(n)
            for il, (first, width, mass, data, channel) in enumerate(
                    self._partition_columns(cp, peaks, sl, hl, values) if batched
                    else self._partition_columns_scalar(cp, peaks, sl, hl, values)):
                if not first.size:
                    continue
                per_column = np.zeros(n, dtype=np.intp)
                per_column[first] = width
                line = sp.csc_matrix(
                    (data, channel, np.concatenate([[0], np.cumsum(per_column)])),
                    shape=(self.tt.size, n), copy=False)
                total = line if total is None else total + line
                area[first] += float(values[f"instrument.source.lines.{il}.weight"]) * mass
            phases.append(sp.csc_matrix((self.tt.size, n)) if total is None else total)
            areas.append(area)
        a = phases[0] if len(phases) == 1 else sp.hstack(phases, format="csc")
        return a, np.concatenate(areas)

    def _partition_columns(self, cp: CompiledPhase, peaks: list[tuple],
                           sl: float, hl: float, values: dict[str, float]):
        """Per emission line, ``(first, width, mass, data, channel)``.

        The reflections with a profile, each window's width and profile sum,
        then the weighted profiles and their points run together.
        """
        lay, omega, mass = self._partition_planes(cp, peaks, sl, hl, values)
        for il in range(len(peaks)):
            a, b = int(lay.line_ptr[il]), int(lay.line_ptr[il + 1])
            rows = a + np.flatnonzero(~(mass[a:b] <= 0.0))
            width = lay.width[rows].astype(np.intp)
            weight = np.asarray(peaks[il][3], dtype=np.float64)[lay.k[rows]]
            ends = np.concatenate([[0], np.cumsum(width)])
            data = np.empty(int(ends[-1]))
            channel = np.empty(int(ends[-1]), dtype=np.int32)
            for lo in range(0, rows.size, _BASES_CHUNK_ROWS):
                s = slice(lo, lo + _BASES_CHUNK_ROWS)
                at = slice(int(ends[lo]), int(ends[min(lo + _BASES_CHUNK_ROWS, rows.size)]))
                inside = lay.mask[rows[s]]
                data[at] = (omega[rows[s]] * weight[s, None])[inside]
                channel[at] = lay.idx[rows[s]][inside]
            yield lay.k[rows].astype(np.intp), width, mass[rows], data, channel

    def _partition_columns_scalar(self, cp: CompiledPhase, peaks: list[tuple],
                                  sl: float, hl: float, values: dict[str, float]):
        """:meth:`_partition_columns` off :meth:`_partition_profiles_scalar`."""
        for (first, width, mass, omega, channel), peak in zip(
                self._partition_profiles_scalar(cp, peaks, sl, hl, values), peaks,
                strict=True):
            weight = np.asarray(peak[3], dtype=np.float64)[first]
            yield first, width, mass, omega * np.repeat(weight, width), channel

    def _partition_planes(self, cp: CompiledPhase, peaks: list[tuple],
                          sl: float, hl: float, values: dict[str, float]
                          ) -> tuple[BatchLayout, np.ndarray, np.ndarray]:
        """The phase's frozen rows, their profiles as the forward model draws
        them, and each window's profile sum."""
        lay = cp.batch
        pos = lay.gather(peaks, 0)
        omega = self._omega_batch(
            lay, pos, lay.gather(peaks, 1), lay.gather(peaks, 2),
            np.isfinite(pos), sl, hl, compiled.SPELL_FORWARD,
            self._gather_box(lay, values, peaks),
            self._gather_tail(lay, values, peaks))
        # each window summed alone, as the loop sums it: a sum over the padded
        # row regroups the additions and moved the Le Bail goldens by an ulp
        mass = np.array([row[:w].sum() for row, w in
                         zip(omega, lay.width.tolist(), strict=True)], dtype=np.float64)
        return lay, omega, mass

    def _partition_terms(self, values: dict[str, float],
                         owners: list[int] | None = None
                         ) -> list[list[_PartitionLine]]:
        """Per phase, per emission line, what a Le Bail cycle does not change.

        ``owners`` are the phases partitioned (every phase when ``None``).

        On numpy the profiles are the planes the forward model draws,
        :meth:`_omega_batch` in the forward's spelling, so a partition reads
        the Ω of the residual it alternates with (WP-2316).  Any other backend
        runs :meth:`_partition_profiles_scalar`, the per-reflection loop and
        the oracle the batched path is measured against.  The two agree to
        rounding: bit for bit on a symmetric row with the compiled kernels
        off, and to the kernels' bound or the node mix's rounding elsewhere
        (:meth:`_omega_batch`).  Each window's sum is taken alone, as the loop
        takes it, so the sums add nothing to that difference.
        """
        sl = values["instrument.geometry.axial_sl"]
        hl = values["instrument.geometry.axial_hl"]
        batched = get_backend().name == "numpy"
        terms: list[list[_PartitionLine]] = []
        for ip in (range(len(self.phases)) if owners is None else owners):
            cp = self.phases[ip]
            # a unit intensity through the chain leaves what multiplies it: the
            # line weight, zero at a reflection with no finite position
            peaks = self.phase_peaks(ip, values, np.ones(len(cp.reflections)))
            profiles = (self._partition_profiles(cp, peaks, sl, hl, values) if batched
                        else self._partition_profiles_scalar(cp, peaks, sl, hl, values))
            lines: list[_PartitionLine] = []
            for il, (first, width, mass, omega, channel) in enumerate(profiles):
                if not first.size:
                    continue
                stop = np.cumsum(width)
                start = stop - width
                lines.append(_PartitionLine(
                    weight=np.asarray(peaks[il][3], dtype=np.float64),
                    w_line=float(values[f"instrument.source.lines.{il}.weight"]),
                    omega=omega, channel=channel, owner=np.repeat(first, width),
                    spans=list(zip(start.tolist(), stop.tolist(), strict=True)),
                    start=start, first=first, mass=mass))
            terms.append(lines)
        return terms

    def _partition_profiles(self, cp: CompiledPhase, peaks: list[tuple],
                            sl: float, hl: float, values: dict[str, float]
                            ) -> list[tuple[np.ndarray, ...]]:
        """Per emission line, the reflections with a profile, batched.

        One ``(first, width, mass, omega, channel)`` per line: the reflections
        whose profile sum is not at or below zero, in reflection order, each window's
        width and profile sum, and the profiles and their points run
        together.  ``first``, ``width`` and ``channel`` are ``intp``.
        """
        lay, omega, mass = self._partition_planes(cp, peaks, sl, hl, values)
        inside = lay.mask
        out = []
        for il in range(len(peaks)):
            a, b = int(lay.line_ptr[il]), int(lay.line_ptr[il + 1])
            # the loop's test, ``not sum <= 0``, so a NaN sum is kept in both
            rows = a + np.flatnonzero(~(mass[a:b] <= 0.0))
            keep = inside[rows]
            out.append((lay.k[rows].astype(np.intp), lay.width[rows].astype(np.intp),
                        mass[rows], omega[rows][keep],
                        lay.idx[rows][keep].astype(np.intp)))
        return out

    def _partition_profiles_scalar(self, cp: CompiledPhase, peaks: list[tuple],
                                   sl: float, hl: float, values: dict[str, float]
                                   ) -> list[tuple[np.ndarray, ...]]:
        """:meth:`_partition_profiles` through :meth:`_reflection_profile`,
        one (line, reflection) at a time; the box widths (WP-2324) and the
        tail extents (WP-2351) are read from ``values`` where those terms are
        live."""
        boxes = self.box_widths(values, peaks)
        tails = self.tail_extents(values, peaks)
        out = []
        for il, (pos, gamma, eta, _weight) in enumerate(peaks):
            first, omegas, channels = [], [], []
            for k in range(len(cp.reflections)):
                om = self._reflection_profile(
                    cp, il, k, pos[k], gamma[k], eta[k], sl, hl,
                    box=None if boxes is None else boxes[il][k],
                    tail=None if tails is None else tails[il][k])
                if om is None or om.sum() <= 0:
                    continue
                first.append(k)
                omegas.append(np.asarray(om, dtype=np.float64))
                channels.append(np.arange(int(cp.win[il, k, 0]), int(cp.win[il, k, 1]),
                                          dtype=np.intp))
            out.append((np.array(first, dtype=np.intp),
                        np.array([om.size for om in omegas], dtype=np.intp),
                        np.array([om.sum() for om in omegas], dtype=np.float64),
                        np.concatenate(omegas) if omegas else np.zeros(0),
                        np.concatenate(channels) if channels else np.zeros(0, dtype=np.intp)))
        return out

    def structure_intensity_partition(
            self, values: dict[str, float]
    ) -> list[tuple[np.ndarray, np.ndarray]]:
        """Per-phase (I_obs, I_calc) in the units of eq (14), I_hkl = m·|F|².

        The 'observed' integrated intensities of McCusker et al. (1999) §6 and
        §11: the net observed counts are handed to the reflections in
        proportion to their *calculated* profile contributions, which is
        one step of the partition :meth:`lebail_update` repeats, with one difference
        that is the whole point.  Le Bail's shares come from empirical per-hkl
        intensities that the partition itself then rewrites; these come from
        the **structural model** (S·m·|F|²·P·Lp·E·A·R), so the answer says how
        well that model reproduces the pattern rather than converging to it.
        The paper is explicit that this is the intended procedure — "by
        distributing the intensities of the overlapping reflections according
        to the structural model" — and equally explicit about the price: an
        I(obs) built from I(calc) is biased towards the model.

        Evaluate-only.  Nothing is written: no buffer, no θ, no recompile — the
        windows, reflection lists and FCJ node counts are reused exactly as
        compiled, so frozen-per-stage discreteness is untouched.  Runs at fit
        close, outside any traced scope, hence plain numpy throughout (the
        :meth:`lebail_update` convention one method up).

        **Every correction divides out except m and |F|².**  Writing the
        calculated counts of reflection k as W_k = Σ_l Σ_i I_lk·Ω_lk,i and its
        observed share as O_k = Σ_l Σ_i [I_lk·Ω_lk,i / y_bragg,i]·net_i, the
        two differ only by the observed/calculated ratio, so

            I_obs,k = m_k·|F_k|² · O_k / W_k .

        Scale, preferred orientation, Lorentz-polarization, extinction,
        absorption, roughness and the emission-line weights all appear in both
        W and O and cancel — which is what makes the returned pair the paper's
        I_hkl rather than a count.  Computing the ratio instead of
        reconstructing the correction product is not an optimisation: the
        product would have to be divided out per (line, reflection), and a
        systematically absent reflection would divide by |F|² = 0.

        **The sums run over hkl, not over (line, hkl).**  Both W and O
        accumulate every emission line's window contribution into the one
        reflection, so a Kα doublet counts its reflection once, at the summed
        weight — the ``RefinementResult.ticks`` lesson (all lines, never just
        the primary) one rank down.

        **The net is signed, so a weak line's I_obs can be negative** (Rietveld
        1969, *J. Appl. Cryst.* 2, 65; the FullProf manual's eq. 3.15).  At the
        true model each ratio then averages 1.  Zeroing the counts below the
        background, as rietx did until 1.16 and GSAS-II does, made R_Bragg
        read 51 % at the true model of a simulated pattern with peaks of 2 000
        counts over 200, and 14 % signed.

        **This divides net counts where the settled Le Bail partition divides
        whole patterns, and the two answer different questions.**  At a peak of
        height p on a background b, where the data hold (1 + δ)p, the whole ratio is
        1 + δ·p/(p + b) and the net one 1 + δ.  An iterated share only needs the
        right fixed point, which both have at δ = 0, and the repeated cycles make up
        what each one falls short by.  The whole ratio is the one whose fixed point the noise does not
        bias.  A single step is read as it stands, so the whole ratio would report
        δ·p/(p + b) as the misfit, and R_Bragg would fall towards 0 as the background
        rises.

        A reflection with W_k = 0 — a dead position off the Ewald sphere, an
        empty frozen window, or an exactly absent |F|² — has no ratio, and is
        returned as NaN in *both* arrays rather than as a zero that would enter
        the sums as perfect agreement.
        """
        if self.mode != "rietveld":
            raise RuntimeError(
                "structure_intensity_partition needs calculated structure "
                f"factors; mode is {self.mode!r}")
        bkg = np.asarray(self.background(values), dtype=np.float64)
        # clause 3 — see ``lebail_update``.  The counts beneath the peaks are the
        # same there and here; what each does with them differs (docstring)
        extra = np.asarray(self.extra_peak_curve(values), dtype=np.float64)
        # signed (issue #1552): with the counts below the background dropped,
        # I_obs reads high at the true model, and R_Bragg with it
        net = np.asarray(self.y_obs, dtype=np.float64) - bkg - extra

        # pass 1 — every phase's profiles and the *total* Bragg curve they are
        # shares of.  Per-phase denominators would issue the same counts once
        # per overlapping phase (lebail_update's docstring has the measurement).
        #
        # WP-1343: a phase whose magnetic width is active (``mag_split``)
        # draws its nuclear and magnetic contributions on two separate frozen
        # families.
        # ``I_calc`` below is already the **total** ⟨|F_N|²⟩ + p²⟨|F_⊥|²⟩,
        # through ``_total_f2`` — so the profile-weighted W_k/O_k sums built
        # here from ``phase_peaks`` must be the same total, one component's
        # entries per pass, or a magnetically-allowed-only reflection (whose
        # nuclear structure factor is exactly zero by construction) draws a
        # ``w_calc`` of exactly 0 and its ratio comes back NaN — the reflection
        # table's own failure, one caller over.
        drawn = [self._structural_rows(ip, values) for ip in range(len(self.phases))]
        y_bragg = accumulate_planes(len(self.tt), [
            (lay, [(weight, omega)]) for rows in drawn for lay, weight, omega in rows])

        out: list[tuple[np.ndarray, np.ndarray]] = []
        for ip, cp in enumerate(self.phases):
            n = len(cp.reflections)
            if cp.mode != "rietveld":
                # a Pawley phase beside Rietveld ones (WP-2321) shares the
                # total curve above, and has no structure to compare with
                out.append((np.full(n, np.nan), np.full(n, np.nan)))
                continue
            w_calc = np.zeros(n)
            o_obs = np.zeros(n)
            for lay, weight, omega in drawn[ip]:
                for lo in range(0, len(lay.k), _BASES_CHUNK_ROWS):
                    s = slice(lo, lo + _BASES_CHUNK_ROWS)
                    contrib = weight[s, None] * omega[s]
                    denom = y_bragg[lay.idx[s]]
                    share = np.divide(contrib, denom, out=np.zeros_like(contrib),
                                      where=(denom > 1e-12) & lay.mask[s])
                    share *= net[lay.idx[s]]
                    # each window summed alone, as :meth:`_partition_planes` does
                    width = lay.width[s].tolist()
                    np.add.at(w_calc, lay.k[s], [
                        row[:w].sum() for row, w in zip(contrib, width, strict=True)])
                    np.add.at(o_obs, lay.k[s], [
                        row[:w].sum() for row, w in zip(share, width, strict=True)])
            # I_calc as the paper defines it: multiplicity × |F|², with the
            # scale and every angle-dependent correction left out (they are in
            # the ratio above, on both sides).  Line 0's |F|² where the lines
            # carry their own (WP-2416).  Recomputed rather than unpicked
            # from phase_peaks' product, which folds preferred orientation in.
            cell = tuple(values[f"phases.{ip}.cell.{key}"]
                         for key in ("a", "b", "c", "alpha", "beta", "gamma"))
            d = d_spacings(self._row_index(cp, values), *cell)
            f2 = np.asarray(self._total_f2(ip, d, values, cell),
                            dtype=np.float64)
            i_calc = np.asarray(cp.reflections.multiplicity,
                                dtype=np.float64) * f2
            live = w_calc > 0.0
            ratio = np.where(live, o_obs / np.where(live, w_calc, 1.0), np.nan)
            out.append((i_calc * ratio, np.where(live, i_calc, np.nan)))
        return out

    def _structural_rows(self, ip: int, values: dict[str, float]
                         ) -> list[tuple[BatchLayout, np.ndarray, np.ndarray]]:
        """Phase ``ip`` as :meth:`_phase_component_batched` draws it: per
        component, its frozen rows, each row's intensity and the Ω planes.

        On numpy the planes are the forward model's own (:meth:`_omega_batch`,
        in the forward's spelling).  Any other backend fills them from
        :meth:`_reflection_profile`, the per-reflection loop and the oracle the
        batched path is measured against; :meth:`_omega_batch` says how closely
        the two agree.
        """
        cp = self.phases[ip]
        sl = values["instrument.geometry.axial_sl"]
        hl = values["instrument.geometry.axial_hl"]
        rows = []
        for component, lay in ((0, cp.batch), (1, cp.batch_mag)):
            if lay is None:
                continue
            peaks = self.phase_peaks(ip, values, component=component)
            pos, w1, w2 = (lay.gather(peaks, slot) for slot in range(3))
            box = self._gather_box(lay, values, peaks)
            tail = self._gather_tail(lay, values, peaks)
            if get_backend().name == "numpy":
                omega = self._omega_batch(lay, pos, w1, w2, np.isfinite(pos), sl, hl,
                                          compiled.SPELL_FORWARD, box, tail)
            else:
                omega = np.zeros((len(lay.k), lay.w_max))
                for r, w in enumerate(lay.width.tolist()):
                    omega[r, :w] = np.asarray(self._reflection_profile(
                        cp, int(lay.il[r]), int(lay.k[r]), pos[r], w1[r], w2[r], sl, hl,
                        component=component, box=None if box is None else box[r],
                        tail=None if tail is None else tail[r]))
            rows.append((lay, lay.gather(peaks, 3), omega))
        return rows

    # ------------------------------------------------------------------
    # Pawley intensity block (per-hkl intensities as free parameters)
    # ------------------------------------------------------------------
    def pawley_x0(self) -> np.ndarray:
        """Current Pawley columns, flat in phase order — the block's θ₀.

        One per reflection, or a merged group's summed intensity
        (:attr:`PawleyBlock.merged`, WP-2315).  Outside pawley mode, the
        per-hkl buffers concatenated.
        """
        if self.pawley is not None and not self.pawley.is_identity:
            return self.pawley.columns_from([cp.hkl_intensity for cp in self.phases])
        # a phase fitted from its structure owns no column (WP-2321)
        owned = [np.asarray(cp.hkl_intensity, dtype=np.float64)
                 for cp in self.phases if cp.mode != "rietveld"]
        return np.concatenate(owned) if owned else np.zeros(0)

    def pawley_bounds(self) -> tuple[np.ndarray, np.ndarray]:
        """Intensities are bounded ≥ 0, a box the driver holds.

        Positivity is a box, not a restraint: a single reflection's intensity
        does not couple to the others, so unlike the ADP positive-definite cone
        it can be enforced component-wise.  Refining the intensity itself is
        what makes the block's Jacobian columns exactly linear.
        """
        n = self.pawley.n if self.pawley is not None else 0
        return np.zeros(n), np.full(n, np.inf)

    def split_pawley_intensities(self, vec: np.ndarray) -> list[np.ndarray]:
        """Per-phase slices of a flat intensity vector (views, no buffer I/O).

        The hot-loop counterpart of the buffers: the residual/Jacobian
        closures split the θ tail with this and pass the slices through
        ``evaluate``/``derivative_bases``, never touching ``hkl_intensity``.
        A merged column is spread over its members by equal F²
        (:meth:`PawleyBlock.expand`, WP-2315).
        """
        pb = self.pawley
        if pb.is_identity:
            return [vec[a:b] for (a, b) in pb.phase_slices]
        xp = get_backend()
        return [pb.expand(vec, ip, xp) for ip in range(len(pb.phase_slices))]

    def set_pawley_intensities(self, vec: np.ndarray) -> None:
        """Commit a column vector to the at-rest per-phase buffers.

        Called once per solve, after TRF returns — never from inside the
        residual (purity contract).  A merged group's members take its sum
        split by equal F², the split drawn and never measured (WP-2315).
        """
        pb = self.pawley
        for ip, cp in enumerate(self.phases):
            if cp.mode != "pawley":       # a structural phase owns no column
                continue
            cp.hkl_intensity = np.array(pb.expand(np.asarray(vec, dtype=np.float64), ip),
                                        dtype=np.float64)

    def pawley_restraint_residual(self, vec: np.ndarray) -> np.ndarray | None:
        """√λ·R·I overlap-restraint rows, then the intensity-penalty rows
        (:attr:`PawleyBlock.penalty_cols`, WP-2368), or None when neither is
        built."""
        pb = self.pawley
        if pb is None:
            return None
        if pb.penalty_cols is None:
            if pb.restraint is None:
                return None
            # xp.matmul: R is a frozen numpy constant on the left (backend/api.py)
            return get_backend().matmul(pb.restraint, vec)
        xp = get_backend()
        pen = pb.penalty_rows(vec, xp)
        if pb.restraint is None:
            return pen
        return xp.concatenate([xp.matmul(pb.restraint, vec), pen])

    def restraint_residual(self, values: dict) -> np.ndarray | None:
        """√(c_w·w)·(computed − target)/σ soft-restraint rows appended below the
        data (and background-penalty / Pawley) rows, or None when off (WP-0406).

        Traceable in ``xp``: the bond/angle geometry is one differentiable
        function of the decoded coordinates and cell, so jacfwd differentiates
        these rows automatically alongside the data rows.

        This is one of the **two** places :attr:`restraint_weight_scale` is
        applied — the residual row build; the other is the analytic Jacobian
        block in ``optimize.least_squares``.  Both scale the assembled rows and
        neither touches ``restraints.restraint_partials``, which
        ``model.geometry`` calls at unit weight to get *unweighted* ∂/∂p for the
        reported esds (WP-1074; see the field comment).  √ because eq (7) scales
        the sum of squares S_G, and these rows are what is squared.
        """
        if self.restraints is None:
            return None
        rows = restraint_residual(self.restraints, values)
        if self.restraint_weight_scale == 1.0:
            return rows
        # scalar on the right: a python float, so no backend routing question
        return rows * math.sqrt(self.restraint_weight_scale)

    def origin_residual(self, values: dict) -> np.ndarray | None:
        """Σₙ aₙ·Δ_pᵀ(xₙ − xₙ⁰) origin rows (WP-1912), or None when there are none.

        Flack & Schwarzenbach (1988), Acta Cryst. A44, 499-506, eq 9.  Never
        ×√c_w (the field comment says why); traceable, so the autodiff
        backends differentiate it through ``rows.assemble`` with the rest.
        """
        if self.origin is None:
            return None
        return origin_residual(self.origin, values)

    def build_pawley_restraint(self, overlap: float | None = None,
                               ridge: float | None = None,
                               intensity_penalty: float | None = None) -> None:
        """Build the Pawley restraint rows for the current intensities.

        ``overlap`` and ``ridge`` are the two weights, λ below, and default to
        :data:`PAWLEY_OVERLAP_LAMBDA` and :data:`PAWLEY_OFF_DATA_LAMBDA`, read
        at the call.  A weight of 0 builds no rows of its kind, which is the
        overlap rows' default since WP-2062.

        ``intensity_penalty`` is Wright's (2004, Z. Kristallogr. 219, 791,
        p.794) penalty on the size of the intensities, in χ² units: the sum
        of squares its rows add at the current intensities I₀, w·χ²_R in his
        χ² = χ²_R + w·χ²_R·ΣI²/ΣI₀².  The caller computes w·χ²_R.  One row
        per on-data column c, √(P/ΣI₀²)·√q_c·I_c, where the sum runs over
        reflections and q_c = Σ share² over the column's members, so a merged
        column (WP-2315) weighs as its reflections would.  Off-data columns
        carry the ridge instead.  The rows are a diagonal
        (:attr:`PawleyBlock.penalty_cols`), so their cost grows with the
        reflections and not as their square.  ``None`` or 0 builds none and
        leaves every number as it was; a pattern whose on-data intensities
        all sit on ``LEBAIL_INTENSITY_FLOOR`` builds none either, having no I₀
        to scale by (the group rows' rule below).

        For an overlap weight above 0, one row per member (column) of every
        overlapped group:
        √λ/s·(δ_kj − m_k/Σm) over the group, where s is the group's current
        mean intensity, floored as the last paragraph says, and m a column's
        multiplicity (:attr:`PawleyBlock.col_mult`).  The rows sum to zero, so
        they penalise deviations of the *split* from an equal-F² partition
        while leaving the group *sum* (the data-determined quantity) free.
        Equal F² is the equipartition convention: a Pawley intensity is the
        whole peak, multiplicity included, so equal F² puts each member's
        share at its multiplicity's (WP-2315; until then the target was equal
        peak intensity, 1/n, which it still is wherever the multiplicities
        agree, bit for bit).  A lattice-forced coincidence never reaches these
        rows, being one column already (:attr:`PawleyBlock.merged`).  Run
        after the intensities are started or carried, so s reads the current
        scale; constant during the least-squares run, like the background
        penalty.

        Then one row per reflection centred off the data
        (:attr:`PawleyBlock.off_data`): √λ/s·I_k, a ridge toward zero whose
        width s is the phase's largest on-data intensity (WP-1459, issue
        #440).  A reflection that stays off the data meets it only through a
        tail, so its column is all but zero and it is bounded below only: on a
        synthetic fluorapatite pattern ending at 74.99° the (6 0 2) at 75.44°
        refined to 1.45e8 against a median of 81, a warm-started series
        carried it to 1.1e12, and TRF's step test (relative to ‖x‖) then ended
        solves after two iterations at up to 769× the Rwp of the same chain
        re-seeded.  The reflection cannot simply be dropped: the list runs
        0.5° past the data so that one a stage *moves onto* the data is
        modelled, and without that margin a later pattern of the same series,
        fitted cold from a cell 0.1 % short, stalled its cell stage at 24 %
        Rwp against 3.4 %.  With the ridge an undetermined
        intensity stays within s and comes back with an esd of order s, while
        a reflection the data
        do reach has a column far more precise than a prior as wide as the
        strongest reflection.

        **A group's scale is floored relative to its phase, never in intensity
        units** (WP-2311): s ≥ ``PAWLEY_GROUP_SCALE_FLOOR_REL`` × the phase's
        largest on-data intensity.  A Le Bail seed (removed in WP-2062)
        partitioned max(y_obs − bkg, 0), so a declared background above the
        data left whole groups on ``LEBAIL_INTENSITY_FLOOR``; an absolute floor of 1e-10 then weighed
        their rows at 5e9, the equilibrated step could not move the group's
        sum (free in exact arithmetic, the rows summing to zero), and every
        later stage rebuilt s from the stuck value.

        **A phase nothing has measured gets no group rows for the stage.**
        Where every on-data intensity of a phase sits on
        ``LEBAIL_INTENSITY_FLOOR`` (a solve drove them there; until WP-2062 a
        Le Bail seed under a high background did too),
        there is no intensity to floor against, and any scale written here
        would be a number of counts.  Its splits are then flat directions for
        the stage, which the damped step leaves alone and the covariance
        reports as unmeasured rather than tight; the next stage builds the
        rows from what this one measured.  Measured on the overlapped Cu-LaB6
        fixture under a one-stage plan and a background 100× the data: Rwp
        0.2365 with the rows at 5e9, against 0.1620 from the true start.
        """
        pb = self.pawley
        if pb is None:
            return
        lam_g = PAWLEY_OVERLAP_LAMBDA if overlap is None else float(overlap)
        lam_r = PAWLEY_OFF_DATA_LAMBDA if ridge is None else float(ridge)
        lam_p = 0.0 if intensity_penalty is None else float(intensity_penalty)
        for name, lam in (("overlap", lam_g), ("ridge", lam_r),
                          ("intensity_penalty", lam_p)):
            if not (np.isfinite(lam) and lam >= 0.0):
                raise ValueError(f"build_pawley_restraint: {name} weight {lam!r} "
                                 "must be finite and >= 0 (0 builds no rows)")
        self._build_pawley_penalty(lam_p)
        groups = pb.groups if lam_g > 0.0 else []
        off_rows = pb.off_data if lam_r > 0.0 and pb.ridged else []
        if not (groups or off_rows):
            pb.restraint = None
            return
        intens = self.pawley_x0()
        off = np.zeros(pb.n, dtype=bool)
        off[pb.off_data] = True
        # each phase's largest on-data intensity: the ridge's width below, and
        # the group scale's floor relative to it
        top = np.zeros(pb.n, dtype=np.float64)
        for a, b in pb.phase_slices:
            on = intens[a:b][~off[a:b]]
            top[a:b] = float(on.max()) if len(on) else 0.0
        rows: list[np.ndarray] = []
        for g in groups:
            if top[g[0]] <= LEBAIL_INTENSITY_FLOOR:
                continue                 # a phase nothing has measured yet
            s = max(float(np.mean(intens[g])),
                    PAWLEY_GROUP_SCALE_FLOOR_REL * float(top[g[0]]))
            m = np.asarray(pb.col_mult, dtype=np.float64)[g]
            frac = m / float(np.sum(m))
            for kk, k in enumerate(g):
                row = np.zeros(pb.n, dtype=np.float64)
                for j in g:
                    row[j] = (np.sqrt(lam_g) / s) * ((1.0 if j == k else 0.0) - frac[kk])
                rows.append(row)
        for a, b in (pb.phase_slices if off_rows else []):
            s = max(float(top[a]) if b > a else 0.0, PAWLEY_OFF_DATA_SCALE_FLOOR)
            for k in np.flatnonzero(off[a:b]):
                row = np.zeros(pb.n, dtype=np.float64)
                row[a + k] = np.sqrt(lam_r) / s
                rows.append(row)
        pb.restraint = np.array(rows, dtype=np.float64) if rows else None

    def _build_pawley_penalty(self, weight: float) -> None:
        """:meth:`build_pawley_restraint`'s intensity-penalty rows (WP-2368)."""
        pb = self.pawley
        pb.penalty_cols = pb.penalty_scale = None
        pb._dense.pop("penalty", None)
        if weight == 0.0:
            return
        on = np.ones(pb.n, dtype=bool)
        on[pb.off_data] = False
        # q_c: Σ share² over a column's reflections (1 for an unmerged column)
        q = np.bincount(pb.refl_col, weights=pb.share ** 2, minlength=pb.n)
        x0 = self.pawley_x0()
        # nothing measured, read as the group rows read it: no I₀ to scale by
        if not np.any(x0[on] > LEBAIL_INTENSITY_FLOOR):
            return
        total = float(np.sum(q[on] * x0[on] ** 2))
        cols = np.flatnonzero(on).astype(np.intp)
        pb.penalty_cols = cols
        pb.penalty_scale = np.sqrt(weight / total * q[cols])


@dataclass
class PawleyBlock:
    """Per-hkl intensities refined as free parameters (Pawley, 1981, J. Appl.
    Cryst. 14, 357).

    The intensities themselves live in the per-phase ``hkl_intensity`` buffers,
    not in the ParameterTable (``RefinementState.free_paths`` stays a table of
    named scalars — see ``schemas/history.ReflectionState``); this block is the
    seam that lets ``run_least_squares`` append them to θ.  ``phase_slices`` maps
    each phase to its contiguous slice of the flat intensity vector, concatenated
    in phase order.

    Overlapped reflections make the intensity block of JᵀJ near-singular: at
    exact overlap the split between two intensities is unconstrained by the
    data.  The covariance then discards that direction and its members' esds
    are absent (WP-2219), or, near it, large.  ``groups`` lists the flat-index
    members of each overlapped group, whose sum :meth:`overlap_groups` reports.  ``restraint`` (built by
    :meth:`CompiledModel.build_pawley_restraint`) holds the √λ-scaled rows: the
    off-data ridge, and the equal-split rows only where their weight is above
    its default of 0.
    """

    n: int                                   # intensity columns across phases
    phase_slices: list[tuple[int, int]]      # (start, stop) into the column vector
    groups: list[list[int]]                  # overlapped groups (column idx), size ≥ 2
    off_data: list[int] = field(default_factory=list)  # centred off the data (column idx)
    #: ``off_data`` where it is ridged, and the columns no fitted point reaches
    #: (column idx, ``CompiledPhase.unmeasured``).  Only the reports read it: a column of
    #: zeros needs no ridge, since nothing moves it.
    unmeasured: list[int] = field(default_factory=list)
    #: whether :attr:`off_data` columns carry the ridge.  ``False`` on a
    #: time-of-flight bank: no width of it held a planted line and stayed out
    #: of its way (#1982), so there the data alone set each one, and one they
    #: leave poorly known starts no later stage (``refine._undetermined_columns``).
    ridged: bool = True
    restraint: np.ndarray | None = None      # (n_rows, n) √λ-scaled restraint rows
    #: Wright's (2004) penalty on the size of the intensities (WP-2368), built
    #: by :meth:`CompiledModel.build_pawley_restraint` when a caller weights
    #: it: one row per on-data column, ``penalty_scale[i]·I[penalty_cols[i]]``,
    #: stacked below :attr:`restraint` in the Pawley-restraint block.  Kept as
    #: a diagonal, never as rows of :attr:`restraint`, which would cost n²
    #: memory and an n² product per residual on a large cell.  ``None`` when
    #: no penalty is asked for, which leaves every number as it was.
    penalty_cols: np.ndarray | None = None
    penalty_scale: np.ndarray | None = None
    stderr: np.ndarray | None = None         # per-column esd, filled post-solve
    #: WP-2315 (ruling R5 (b)).  A column is a reflection, or a group of
    #: reflections whose d agree in every cell of the setting
    #: (``CompiledPhase.lattice_groups``), which carries the group's **sum**.
    #: ``refl_slices`` are each phase's rows of the flat reflection list (the
    #: per-phase ``hkl_intensity`` buffers concatenated); ``refl_col`` maps a
    #: flat reflection to its global column and ``share`` gives its fraction of
    #: that column, mᵢ/Σm (equal F²), and 1 for a column of one reflection.
    #: ``col_mult`` is each column's multiplicity, the members' summed, which the
    #: overlap restraint's equal-F² target reads.  ``merged`` lists each merged
    #: group's flat reflection indices.  Empty arrays only on a hand-built block,
    #: which then reads as one column per reflection.
    refl_slices: list[tuple[int, int]] = field(default_factory=list)
    refl_col: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=np.intp))
    share: np.ndarray = field(default_factory=lambda: np.zeros(0))
    col_mult: np.ndarray = field(default_factory=lambda: np.zeros(0))
    merged: list[list[int]] = field(default_factory=list)
    #: overlapped groups whose columns belong to **more than one phase**
    #: (WP-2062), found by ``_overlap_groups`` over every phase's reflections
    #: at once.  Flagged, never restrained: two phases' F² are unrelated, so
    #: no equal-split target exists, and the split's esd is already large
    #: (measured: every member's esd above the pair's summed intensity).
    cross_groups: list[list[int]] = field(default_factory=list)
    #: the esd of each :meth:`overlap_groups` group's summed intensity, in
    #: that order (#1852): gᵀCg over the group's block of the covariance the
    #: solve formed, filled post-solve beside :attr:`stderr`.  ``None`` for a
    #: group whose sum the data do not determine (:func:`~rietx.optimize.
    #: statistics.estimable`), and as a whole where no covariance was formed.
    group_sum_stderr: list[float | None] | None = None
    _dense: dict = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        if not self.refl_slices:          # a hand-built block: one column a reflection
            self.refl_slices = list(self.phase_slices)
            self.refl_col = np.arange(self.n, dtype=np.intp)
            self.share = np.ones(self.n)
            if not len(self.col_mult):
                self.col_mult = np.ones(self.n)

    @property
    def is_identity(self) -> bool:
        """One column per reflection: the layout before WP-2315, bit for bit."""
        return not self.merged

    def overlap_groups(self) -> list[tuple[list[int], bool]]:
        """The overlapped groups as ``RefinementResult.overlap_groups`` lists
        them: ``(columns, own)``, a phase's own groups first.

        A phase's own group that shares a column with a cross group is merged
        into it, whole or in part, so no column is in two groups; ``own`` is
        ``False`` for those and for every cross group.  One authority for the
        result's table and for :attr:`group_sum_stderr`, which the solve fills
        in this order.
        """
        cross = [set(cg) for cg in self.cross_groups]
        own: list[list[int]] = []
        for g in self.groups:
            hit = [cg for cg in cross if cg & set(g)]
            if not hit:
                own.append(list(g))
                continue
            # one own group can bridge several cross groups: they become one
            merged = set(g).union(*hit)
            cross = [cg for cg in cross if not cg & set(g)] + [merged]
        return [(g, True) for g in own] + [(sorted(cg), False) for cg in cross]

    def column_members(self, col: int) -> list[tuple[int, int]]:
        """(phase index, in-phase reflection index) of every reflection in a column."""
        for ip, (a, b) in enumerate(self.phase_slices):
            if a <= col < b:
                r0, r1 = self.refl_slices[ip]
                rows = np.flatnonzero(self.refl_col[r0:r1] == col)
                return [(ip, int(k)) for k in rows]
        raise IndexError(col)

    def expand(self, vec, ip: int, xp=None):
        """Phase ip's per-reflection intensities from the column vector ``vec``.

        A phase with no merged group is the plain slice (a view), so a fit
        that merges nothing runs the arithmetic it always did.  Otherwise
        each reflection is its column's value times its ``share``: a numpy
        gather, or on a traced backend a frozen dense map through
        ``xp.matmul``, since a θ-derived tensor takes no numpy index array
        on every backend (root ``CLAUDE.md``'s hot-path rule).
        """
        a, b = self.phase_slices[ip]
        r0, r1 = self.refl_slices[ip]
        local = vec[a:b]
        if r1 - r0 == b - a:
            return local
        cols = self.refl_col[r0:r1] - a
        share = self.share[r0:r1]
        if xp is None or getattr(xp, "name", "numpy") == "numpy":
            return np.asarray(local)[cols] * share
        dense = self._dense.get(ip)
        if dense is None:
            dense = np.zeros((r1 - r0, b - a), dtype=np.float64)
            dense[np.arange(r1 - r0), cols] = share
            self._dense[ip] = dense
        return xp.matmul(xp.asarray(dense, dtype=np.float64), local)

    def penalty_rows(self, vec, xp=None):
        """The intensity-penalty rows (:attr:`penalty_cols`) at ``vec``.

        A numpy gather times the frozen scales; on a traced backend a frozen
        dense map through ``xp.matmul``, as :meth:`expand` does, since a
        θ-derived tensor takes no numpy index array on every backend.
        """
        cols, scale = self.penalty_cols, self.penalty_scale
        if xp is None or getattr(xp, "name", "numpy") == "numpy":
            return np.asarray(vec)[cols] * scale
        dense = self._dense.get("penalty")
        if dense is None:
            dense = np.zeros((len(cols), self.n), dtype=np.float64)
            dense[np.arange(len(cols)), cols] = scale
            self._dense["penalty"] = dense
        return xp.matmul(xp.asarray(dense, dtype=np.float64), vec)

    def columns_from(self, intensities: list[np.ndarray]) -> np.ndarray:
        """The column vector a set of per-phase reflection buffers sums to."""
        out = np.zeros(self.n, dtype=np.float64)
        for ip, buf in enumerate(intensities):
            a, b = self.phase_slices[ip]
            r0, r1 = self.refl_slices[ip]
            if a == b and r0 == r1:       # a structural phase (WP-2321)
                continue
            buf = np.asarray(buf, dtype=np.float64)
            if r1 - r0 == b - a:
                out[a:b] = buf
            else:
                out[a:b] = np.bincount(self.refl_col[r0:r1] - a, weights=buf,
                                       minlength=b - a)
        return out

    def member_stderr(self, ip: int) -> np.ndarray | None:
        """Phase ip's per-reflection esds: its column's for a reflection alone,
        ``inf`` where the data never measured the value (the absent esd's
        spelling, ``LSQOutcome.discarded``): a member of a merged group, a
        reflection centred off a scan's data, whose esd is the ridge's, and one no
        fitted point reaches (:attr:`unmeasured`)."""
        if self.stderr is None:
            return None
        a, b = self.phase_slices[ip]
        r0, r1 = self.refl_slices[ip]
        sd = np.array(self.stderr, dtype=np.float64)
        sd[self.unmeasured] = np.inf
        if r1 - r0 == b - a:
            return sd[a:b]
        out = sd[self.refl_col[r0:r1]].copy()
        out[self.share[r0:r1] != 1.0] = np.inf
        return out


@dataclass
class PhasePlanes:
    """One phase's derivative bases as padded (R, w_max) planes (WP-1112).

    Rows align with ``CompiledPhase.batch`` (``layout``); each row is padded
    past its own window width.  ``finite`` marks rows whose position was
    finite at the expansion point: the others are zeroed after the build and
    excluded from the ragged view, exactly as the pre-batch loop skipped
    them — and the pad tails are zeroed too, so a batched accumulator may
    scatter whole planes through ``layout.idx`` without masking (a pad slot
    aliases a real in-window index; its zero contribution is bitwise
    neutral).  ``d_sl``/``d_hl`` hold zeros at symmetric rows — a batched
    axial accumulation over all rows is then correct by construction — while
    the ragged view serves ``None`` there.  ``pos``/``w1``/``w2``/``inten``
    are the row-gathered peak scalars at the expansion point, stored so a
    per-column scalar FD gathers only its perturbed state.
    """

    layout: BatchLayout
    finite: np.ndarray
    pos: np.ndarray
    #: a pseudo-Voigt's two widths; ``None`` on a time-of-flight bank, whose
    #: peak has four shape parameters (``CompiledTOFModel.derivative_bases``)
    w1: np.ndarray | None
    w2: np.ndarray | None
    inten: np.ndarray
    omega: np.ndarray
    d_pos: np.ndarray | None
    d_gamma: np.ndarray | None
    d_eta: np.ndarray | None
    d_sl: np.ndarray | None
    d_hl: np.ndarray | None
    #: WP-2324: the rows' monochromator box widths at the expansion point and
    #: ∂Ω/∂b, both ``None`` while the term is off (every fit that declares
    #: none).  ``d_box`` is ``None`` under ``profile_derivs=False`` too, which
    #: the peak chain checks as it checks the other partials.
    box: np.ndarray | None = None
    d_box: np.ndarray | None = None
    #: WP-2351: the rows' signed tail extents m at the expansion point and
    #: ∂Ω/∂m, both ``None`` while the instrument declares no ``tail_extent``
    #: equation; ``d_tail`` is ``None`` under ``profile_derivs=False`` too.
    #: The box and the tail are never both live (``compile_model``).
    tail: np.ndarray | None = None
    d_tail: np.ndarray | None = None


@dataclass
class DerivativeBases:
    """Analytic profile-derivative bases (see ``CompiledModel.derivative_bases``).

    Since WP-1112 the storage is batched: ``planes[ip]`` holds one padded
    (R, w_max) plane per quantity (:class:`PhasePlanes`), row-aligned with
    ``CompiledPhase.batch``.  The pre-batch ragged contract survives as a
    **derived view**: ``entries[ip]`` holds tuples ``(il, k, i0, i1, Ω,
    ∂Ω/∂pos, ∂Ω/∂Γ, ∂Ω/∂η, ∂Ω/∂sl, ∂Ω/∂hl)`` per visible peak of phase
    ``ip``, each array a slice of its plane row, built lazily on first read
    and cached.  Ω is always present; every partial after it is optional and
    **every consumer None-checks**.  ∂Ω/∂sl and ∂Ω/∂hl are None for a
    symmetric peak or under ``axial_derivs=False``; the three before them
    are None under ``profile_derivs=False``, which a caller passes only when
    it has claimed that nothing it will build moves a peak's position, width
    or mixing.  ``peaks[ip]`` caches ``phase_peaks(ip, values)`` at the
    expansion point.  These bases also feed the FitReport Layer-1 misfit
    attribution (same expansion, different right-hand side) — which reads
    the partials, so its callers keep the full default.
    """

    planes: list[PhasePlanes]
    peaks: list[list[tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]]]
    axial_ok: bool
    #: WP-1343.  Per phase, the **magnetic** component's planes and peaks, or
    #: ``None`` where the second frozen family was not built (the off state,
    #: and every fit before this WP).  A second list rather than a longer
    #: ``planes``, because ``planes[ip]`` is indexed by phase by five column
    #: builders and by the Pawley block; :meth:`components` is what a builder
    #: iterates so that none of them can silently cover one component only.
    planes_mag: list = field(default_factory=list)
    peaks_mag: list = field(default_factory=list)
    _entries: list[list[tuple]] | None = field(default=None, repr=False)
    _entries_mag: dict[int, list[tuple]] | None = field(default=None, repr=False)

    def components(self, ip: int) -> list[PhasePlanes]:
        """Phase ip's planes, one per drawn component (WP-1343).

        One entry — the nuclear planes — for every phase of every fit at the
        default, so a caller that loops over this is the caller that read
        ``planes[ip]``; two where the magnetic component is drawn on its own
        frozen family.
        """
        mag = self.planes_mag[ip] if ip < len(self.planes_mag) else None
        return [self.planes[ip]] if mag is None else [self.planes[ip], mag]

    def component_peaks(self, ip: int) -> list:
        """The same for the peak tuples, in the same order."""
        mag = self.peaks_mag[ip] if ip < len(self.peaks_mag) else None
        return [self.peaks[ip]] if mag is None else [self.peaks[ip], mag]

    @staticmethod
    def _rows(pp: PhasePlanes) -> list[tuple]:
        """The ragged ``entries`` tuples of one component's planes."""
        lay = pp.layout
        rows: list[tuple] = []
        for j in np.nonzero(pp.finite)[0]:
            w = int(lay.width[j])
            is_fcj = lay.fcj[j] > 0
            rows.append((
                int(lay.il[j]), int(lay.k[j]),
                int(lay.i0[j]), int(lay.i1[j]),
                pp.omega[j, :w],
                None if pp.d_pos is None else pp.d_pos[j, :w],
                None if pp.d_gamma is None else pp.d_gamma[j, :w],
                None if pp.d_eta is None else pp.d_eta[j, :w],
                pp.d_sl[j, :w] if (is_fcj and pp.d_sl is not None)
                else None,
                pp.d_hl[j, :w] if (is_fcj and pp.d_hl is not None)
                else None,
            ))
        return rows

    @property
    def entries(self) -> list[list[tuple]]:
        """Per phase, the **nuclear** component's rows — the whole draw on a
        phase with no second family.  A reader that must see every peak a
        split phase draws takes :meth:`component_entries` instead."""
        if self._entries is None:
            self._entries = [self._rows(pp) for pp in self.planes]
        return self._entries

    def component_entries(self, ip: int) -> list[tuple[list[tuple], list]]:
        """``(rows, peaks)`` per drawn component of phase ip (WP-1343).

        The ``entries``/``peaks`` pair once at the default and twice where
        the magnetic component has its own frozen family, in
        :meth:`components` order, so a report reading ``entries[ip]`` beside
        ``peaks[ip]`` can loop here and cover the magnetic peaks too — the
        same move the column builders made onto :meth:`components`.
        """
        out = [(self.entries[ip], self.peaks[ip])]
        mag = self.planes_mag[ip] if ip < len(self.planes_mag) else None
        if mag is not None:
            if self._entries_mag is None:
                self._entries_mag = {}
            if ip not in self._entries_mag:
                self._entries_mag[ip] = self._rows(mag)
            out.append((self._entries_mag[ip], self.peaks_mag[ip]))
        return out


def _reraise_species_fault(phase, disp, lams, exc, *, neutron=False, later=()):
    """Name the phase, atom and label behind each species lookup that failed.

    ``species`` is validated when the model *compiles*, not when the object is
    built (``docs/docs/reference/data.md`` § Atom): the scattering lookups are the
    authority on what they can read, and duplicating their grammar in a schema
    would put a periodic table in ``pydantic`` and, worse, refuse for one
    radiation's sake a spelling the other reads — a neutron nuclide (``2H``) has
    no X-ray table row, and a sign-first charge (``Cu+1``) the X-ray table
    refuses is one the neutron parser accepts.  The cost of validating at
    compile is that the raise names only the *species* — not the atom, the
    phase, nor that the caller's own structure is at fault.

    So this re-walks the atoms **in whichever table the compile actually
    consulted**, to find the one it choked on, and re-raises naming the index,
    label and species, of that atom first and then of every other no table
    reads (#752).  ``later`` is the phases the compile had not reached, each with
    its own ``disp``.  That table is decided by the source, exactly as
    ``compile_phase_sites`` decides it: a ``neutron_cw`` source resolves bound
    coherent scattering lengths (``neutron.b_coh``, keyed by nuclide), and every
    other source resolves X-ray form factors (``resolve_dispersion`` then
    ``normalize_species``).  Re-walking the X-ray tables on a neutron compile
    would stop at the first nuclide the X-ray table cannot read — ``2H`` — and
    blame it for a fault in a table this compile never touched, hiding the real
    one; the boundary must ask the same question the compile asked.

    **Both arms re-walk in two passes, in the compile's own order**, because
    both compiles are two passes.  On the X-ray arm ``compile_model`` resolves
    dispersion over *every* atom of the phase first (``resolve_dispersion``,
    which raises on the first species it cannot read) and only if that whole
    pass succeeds calls ``compile_phase_sites``, which walks the atoms again
    calling ``normalize_species`` per atom.  On the neutron arm
    ``compile_phase_sites`` is itself two passes over its own table's parser:
    ``neutron_normalize_species`` per atom in the site loop, then
    ``neutron_b_coh`` per atom for the b vector.  In both cases a single loop
    that checked both lookups per atom would stop at an earlier atom that
    survives pass one but fails pass two, and blame it for a fault the compile
    never reached:

    * X-ray — ``D`` reads as hydrogen for dispersion but the Waasmaier-Kirfel
      table carries no ``D`` row, so an interleaved loop blames ``D`` when the
      real fault was a *later* atom's dispersion;
    * neutron — ``Xx`` parses as a symbol but has no Sears row, so an
      interleaved loop (or a single loop over ``b_coh``, which parses and
      looks up in one call) blames ``Xx`` for a missing scattering length when
      the compile actually choked on a *later* atom's unreadable label
      (``123``) in pass one, a table the lookup pass never reached.

    So on each arm pass one runs to completion before pass two begins, and the
    boundary re-walks the same sequence the compile did.

    The X-ray dispersion pass is itself one pass per emission line, line 0
    first, as ``dispersion.resolve_lines`` makes them (WP-2416): an atom
    unreadable at line 0 is named before one whose edge sits at line 1.

    The sign-first spelling hint (``Cu+1`` → ``Cu1+``) is an X-ray-table
    artifact and is added on the X-ray arm only: the neutron parser accepts the
    sign-first charge, so on that arm the charge is never the fault and naming a
    rewrite of it would be false advice.  A failure no walk reproduces belongs
    to no atom and is re-raised untouched.

    **This function is a hand-maintained mirror** of ``compile_phase_sites``'s
    loops and ``dispersion.resolve_lines``'s passes, tied to them by this
    prose alone.  Anything that changes the *number or order* of lookups on
    either side — a pass added to ``compile_phase_sites``, a check added to
    ``resolve_lines``, a lookup moved between them — has to be mirrored here in the
    same order, or this boundary starts naming the wrong atom and the wrong
    table with full confidence, which is worse than the anonymous ``KeyError``
    it replaced.
    """
    def _passes(disp):
        """The compile's lookups over one phase, in its order."""
        if neutron:
            # The parse pass, then the table pass — compile_phase_sites' own
            # two, in its order.  b_coh does both in one call, which is why the
            # lookup pass alone is not enough: it would refuse a
            # parseable-but-untabulated species before the parse pass had
            # reached a later unreadable label.
            return [neutron_normalize_species, neutron_b_coh]
        # X-ray: the dispersion pass first (all atoms), then the form-factor
        # pass (all atoms) — matching compile_model's two passes, so the atoms
        # named are the ones the compile actually choked on and in the table it
        # choked in.
        lines = [] if disp is None else [
            lambda species, lam=lam: resolve_dispersion([species], lam, disp.overrides)
            for lam in lams]
        return [*lines, normalize_species]

    def _faults(phase, disp):
        """``(error, atom, reason)`` of each atom a lookup stops at, the one the
        compile choked on first."""
        found: dict[int, tuple[Exception, str, str]] = {}
        for check in _passes(disp):
            for index, atom in enumerate(phase.atoms):
                if index in found:
                    continue
                try:
                    check(atom.species)
                except (KeyError, ValueError) as atom_exc:
                    # ``str(KeyError(...))`` re-quotes its arg; take the message itself
                    reason = atom_exc.args[0] if atom_exc.args else str(atom_exc)
                    hint = "" if neutron else species_spelling_hint(atom.species)
                    found[index] = (atom_exc, f"atom {index} ({atom.label!r})",
                                    f"{reason}{hint}")
        return list(found.values())

    found = _faults(phase, disp)
    if not found:
        raise exc
    # A species no table reads (a KeyError) is the caller's to restate, so every
    # one is listed, in later phases too.  A ValueError is about the wavelength
    # and can hold for every atom, so the first says it.
    said = [(phase, found[:1])]
    if isinstance(found[0][0], KeyError):
        said = [(p, [fault for fault in faults if isinstance(fault[0], KeyError)])
                for p, faults in [(phase, found), *((p, _faults(p, d)) for p, d in later)]]
    raise ValueError("; ".join(
        f"phase {p.name!r} " + "; ".join(f"{atom}: {reason}" for _, atom, reason in faults)
        for p, faults in said if faults)) from exc


# ----------------------------------------------------------------------
def _fill_rows(phase, group, refl, cell, lam_gen: float, hi_eff: float,
               gen_min: float, source):
    """Every reflection row of one phase, filled by its two tracks (WP-2380).

    Returns ``(refl, satellites, magnetic_mask, magnetic_group)``: the merged
    reflection list, WP-1326's satellite set (``None`` without k), and
    WP-1327's (N,) nuclear mask and magnetic group (``None`` without a
    moment this source sees).  The refusals are reached here, with their
    messages unchanged: ``refuse_moment_model_with_k`` (the schema's, asserted
    again so that no route past the validator reaches both tracks) and
    ``magnetic_wanted``'s source dispatch on ``MAGNETIC_SOURCE_KINDS``.

    WP-1326: a declared propagation vector adds the satellites at Q = H ± k
    as a second ReflectionSet, frozen here with the nuclear one and merged
    into a single list (see ``CompiledPhase.satellites``).  The generation
    runs over the reciprocal *lattice* and applies no glide/screw absence —
    those are conditions on the nuclear structure factor, which a satellite
    does not have.

    WP-1327: a magnetic space group generally drops the parent's glide and
    screw operations, so a k = 0 magnetic structure puts intensity on
    reciprocal-lattice points the nuclear structure factor forbids —
    Cr₂WO₆'s (0 0 1) and (1 0 2), its two strongest 4 K peaks, are both
    there.  Those rows are not in the nuclear list at all, so they are
    generated and merged, with a mask that keeps the nuclear term at exactly
    zero on them (which is the absence condition, not a tolerance).  Only for
    a phase that declares a moment; every other phase enumerates the list it
    always did.
    """
    satellites = None
    if phase.propagation_vector is not None:
        # at most one of the two tracks fills a phase: the schema refuses a
        # k beside a moment model, and the fill asserts it with that refusal
        refuse_moment_model_with_k(
            phase.name, [f for f in MOMENT_MODEL_FIELDS
                         if getattr(phase, f, None) is not None])
        satellites = satellite_reflections(
            phase.space_group, cell, lam_gen, hi_eff,
            phase.propagation_vector, two_theta_min=gen_min)
        refl = merge_satellites(refl, satellites)
    if getattr(phase, "modulation", None) is not None:
        # WP-2420: the satellites of the declared orders at a real q, the rows
        # of ``satellite_rows``, merged exactly as WP-1326's are;
        # ``CompiledModulation`` then lets their index follow q during the run
        satellites = _modulation_satellites(phase, group, cell, lam_gen, hi_eff,
                                            gen_min, refl)
        refl = merge_satellites(refl, satellites)
    magnetic_mask = magnetic_group = None
    if magnetic_wanted(phase, source):
        magnetic_group = phase.magnetic_symmetry.group()
        extra = magnetic_reflections(
            group, cell, lam_gen, hi_eff, two_theta_min=gen_min,
            magnetic_group=magnetic_group)
        refl, magnetic_mask = merge_magnetic(refl, extra)
    return refl, satellites, magnetic_mask, magnetic_group


def _modulation_satellites(phase, group, cell, lam_gen: float, hi_eff: float,
                           gen_min: float, refl) -> ReflectionSet:
    """The satellites of a modulated phase as a ReflectionSet (WP-2420).

    The rows are :func:`~rietx.crystallography.satellites.satellite_rows`'
    at the stored q, for the declared ``satellite_orders``, under ``group``,
    the phase's three-dimensional group: its Laue group's orbits, which take every arm of
    q's star, so each row is one Pawley column whatever q becomes (a Laue
    operation keeps d).  **No row is dropped for an absence**, as for
    WP-1326's.  q is real by type, so a row that meets another only at a
    rational value stays its own row, whatever value q has.
    """
    from ..schemas.modulation import refuse_lattice_vector

    mod = phase.modulation
    vec = mod.vector
    refuse_lattice_vector(phase)
    rows = satellite_rows(group, cell, lam_gen, (gen_min, hi_eff),
                          q=vec.vector(), lambdas=vec.values(),
                          harmonics=mod.satellite_orders)
    return ReflectionSet(
        hkl=rows.hklm[:, :3].astype(np.int64), multiplicity=rows.multiplicity,
        d=rows.d, spacegroup=refl.spacegroup,
        satellite_order=rows.hklm[:, 3].astype(np.int64),
        propagation_vector=tuple(float(x) for x in vec.q()))


def _compiled_modulation(phase, ip: int, refl) -> CompiledModulation | None:
    """The phase's :class:`CompiledModulation` over the merged list, or
    ``None`` where it declares no modulation (WP-2420)."""
    from ..schemas.modulation import COMPONENTS, component_parameters

    mod = getattr(phase, "modulation", None)
    if mod is None:
        return None
    exact, paths, axes = np.zeros(3), [], []
    rows = component_parameters(f"phases.{ip}", phase)
    for c, (path, _p, rule) in enumerate(rows):
        if rule is not None and not rule.terms:
            exact[c] = float(rule.const)
        else:
            paths.append(path)
            axes.append(np.eye(len(COMPONENTS))[c])
    return CompiledModulation(
        paths=tuple(paths), exact=exact, axes=np.array(axes, dtype=np.float64),
        hkl=np.asarray(refl.hkl, dtype=np.float64),
        m=np.asarray(refl.hklm[:, 3], dtype=np.float64).reshape(-1, 1))


def _row_block(refl, nuclear_support: np.ndarray | None, *, magnetic: bool,
               mag_split: bool) -> RowBlock:
    """The phase's :class:`RowBlock` over the merged list ``refl`` (WP-2380).

    The harmonic label is the list's ``satellite_order`` where it has one and
    0 on every row otherwise.  The nuclear contribution carries
    ``nuclear_support`` (``None`` for a phase with neither track); the
    magnetic one, present where ``magnetic_wanted`` held, carries none, its
    structure factor being zero by symmetry wherever the group forbids it.
    Each is drawn on the phase's own family, the magnetic one on WP-1343's
    where ``mag_split`` built it, and declared there in ``families`` whether
    or not the list has rows.
    """
    n = len(refl)
    harmonic = (np.zeros(n, dtype=np.int64) if refl.satellite_order is None
                else np.asarray(refl.satellite_order, dtype=np.int64))
    contributions = [RowContribution("nuclear",
                                     CompiledModel._nuclear_structure_f2,
                                     nuclear_support)]
    families = [0]
    if magnetic:
        contributions.append(RowContribution(
            "magnetic", CompiledModel._magnetic_structure_f2, None))
        families.append(1 if mag_split else 0)
    width = np.tile(np.asarray(families, dtype=np.int64), (n, 1))
    return RowBlock(harmonic=harmonic, contributions=tuple(contributions),
                    width=width,
                    families=tuple(frozenset({f}) for f in families))


def magnetic_wanted(phase, source) -> bool:
    """Whether this phase's moment contributes to *this* pattern (WP-1327).

    **The magnetic term enters a neutron pattern and nothing else.**  A
    neutron sees the
    magnetization density through its own moment; an X-ray of a laboratory or
    ordinary synchrotron experiment does not, to many orders of magnitude, so
    on an X-ray pattern of a joint fit the term is identically zero — and it
    is not *computed* and then found to be zero, it is never built, so the
    phase's X-ray arithmetic is untouched.  A moment refined against X-ray data
    alone therefore has no gradient anywhere, which is exactly the state the
    hold rule reports as unobserved rather than fitting.

    Any other radiation is refused **by name** rather than silently treated as
    one of the two.  This function is the one authority on that dispatch, so a
    second forward arm asks it rather than re-testing ``source.kind``.
    """
    if phase.magnetic_symmetry is None or not any(
            a.moment is not None for a in phase.atoms):
        return False
    kind = getattr(source, "kind", None)
    if kind in MAGNETIC_SOURCE_KINDS:
        return True
    if kind in NON_MAGNETIC_SOURCE_KINDS:
        return False
    raise ValueError(
        f"phase {phase.name!r} carries a magnetic moment and the source is "
        f"{kind!r}. The magnetic structure factor is a **neutron** term: it is "
        f"the neutron's own moment coupling to the magnetization density, and "
        f"an X-ray of a laboratory or ordinary synchrotron experiment does not "
        f"see it to many orders of magnitude. This package computes it for "
        f"neutron_cw, returns False for xray_cw, and refuses "
        f"any other source by name rather than guessing which of the two it "
        f"resembles. Refine the moment against a neutron pattern, or drop "
        f"the moment to fit the nuclear structure against this source")



# ----------------------------------------------------------------------
# the axis-blind background block, shared with the time-of-flight model
# ----------------------------------------------------------------------
# The three functions below were the bodies of ``compile_model`` and
# ``CompiledModel.background``/``penalty_residual`` and are hoisted verbatim —
# same operations, same order, so the constant-wavelength path is bit-identical
# — because none of them is about an *angle*.  A background model is a
# polynomial (or spline, or peak) in whatever the abscissa is, and
# ``model/forward_tof.py`` needs exactly this in microseconds.  Hoisting rather
# than re-typing is the difference between one background implementation and
# two that will drift.
def compile_background(bkg, grid: np.ndarray, x_min: float, x_max: float,
                       *, gate_off_states: bool = False,
                       moving_paths: set[str] | None = None,
                       sigma: np.ndarray | None = None
                       ) -> tuple[tuple[str, ...], np.ndarray,
                                  np.ndarray | None, np.ndarray | None,
                                  np.ndarray | None]:
    """``(bkg_paths, design, fixed, penalty, sigma)`` for a background on ``grid``.

    ``grid`` is the fit abscissa as measured and ``x_min``/``x_max`` its ends:
    degrees on a constant-wavelength pattern, microseconds on a time-of-flight
    one.  The Chebyshev basis is orthogonal on whatever interval it is mapped
    to, and a B-spline knows only its breakpoints, so nothing here needs to
    know which quantity it received — with the single exception noted on the
    air term below.

    ``gate_off_states``/``moving_paths`` are ``compile_model``'s own (see its
    docstring); they only matter for :class:`BackgroundFixedPlusChebyshev`'s
    ``scale``, below.  ``sigma`` is the channel weight as already selected for
    this stage (file esd or Poisson fallback); it is returned unchanged unless
    ``bkg.fixed_sigma`` is set, in which case it is widened in quadrature and
    the widened array is what a caller must use from here on.
    """
    fixed = None
    penalty = None
    moving_paths = moving_paths or set()
    if isinstance(bkg, BackgroundChebyshev):
        n_cheb = len(bkg.coefficients)
        bkg_paths = tuple(f"instrument.background.c{n}" for n in range(n_cheb))
        design = chebyshev_design_matrix(grid, n_cheb, x_min, x_max)
    elif isinstance(bkg, BackgroundFixedPlusChebyshev):
        n_cheb = len(bkg.chebyshev.coefficients)
        bkg_paths = tuple(f"instrument.background.c{n}" for n in range(n_cheb))
        design = chebyshev_design_matrix(grid, n_cheb, x_min, x_max)
        curve = interpolate_fixed(grid, np.asarray(bkg.fixed_two_theta),
                                  np.asarray(bkg.fixed_intensity))
        # The curve is carried one of two ways, and never both — a double count
        # is absorbed by the refined scale as s_true − 1, leaves Rwp
        # bit-for-bit unchanged, and is wrong only in the number the caller
        # asked for (WP-1309, issue #171 note 1).
        #
        # A scale the stage can move is a *row*: the model is linear in it, so
        # the row is its exact Jacobian column and ``_make_jacobian``'s
        # background branch picks it up by being in ``bkg_paths`` — which is
        # also what keeps a background-only stage from rebuilding the profile
        # derivative bases every iteration.  A scale that cannot move is folded
        # into the frozen curve instead, where 1.0 is exactly the identity and
        # every number a project produced before this field existed is
        # reproduced bit for bit.
        #
        # ``moving_paths`` is the authority for "can this move", never
        # ``free_paths``: a tie can move it without it being a column.  The
        # no-claim case takes the *row* — read here off ``gate_off_states``,
        # since ``moving_paths`` has been an empty set since the normalisation
        # above — because a fold is a freeze, and a freeze taken on an unasked
        # question would hand a caller who had freed the scale a flat column
        # and a parameter that cannot move.  Every other gate in this function
        # falls the other way for the same reason: theirs is a cost, this one
        # would be a wrong number.
        if not gate_off_states or SCALE_PATH in moving_paths:
            bkg_paths = bkg_paths + (SCALE_PATH,)
            design = np.vstack([design, curve[None, :]])
        else:
            fixed = float(bkg.scale.value) * curve
        if bkg.fixed_sigma is not None:
            # The curve's own counting statistics, at the scale the stage
            # compiled at: σ² = σ_y² + s²·σ_f² (schemas.instrument's docstring
            # has the two caveats).  Frozen per stage like every other discrete
            # choice, so a stage that moves s re-weights at the next compile.
            sig_f = interpolate_fixed(grid, np.asarray(bkg.fixed_two_theta),
                                      np.asarray(bkg.fixed_sigma))
            s = float(bkg.scale.value)
            if sigma is not None:
                sigma = np.sqrt(sigma * sigma + (s * sig_f) ** 2)
    elif isinstance(bkg, BackgroundPSpline):
        n_coef = len(bkg.coefficients)
        bkg_paths = tuple(f"instrument.background.c{n}" for n in range(n_coef))
        design = bspline_design_matrix(grid, np.asarray(bkg.breakpoints))
        # An air term the model does not declare has no row, so no plan's
        # ``instrument.background.*`` can free it (WP-1454).  It is also the
        # one row here that *is* a statement about the abscissa: 1/2θ is the
        # small-angle air-scatter tail, and 1/TOF is not that curve at all.
        # ``compile_tof_model`` refuses the P-spline background for exactly
        # this reason rather than letting the row be fitted as an unnamed
        # hyperbola.
        n_air = 0 if bkg.air_scatter is None else 1
        if n_air:
            bkg_paths = bkg_paths + ("instrument.background.air",)
            with np.errstate(divide="ignore"):
                air_row = 1.0 / np.maximum(grid, 1e-3)
            design = np.vstack([design, air_row[None, :]])
        if bkg.lambda_smooth > 0.0 and n_coef > 2:
            d2 = second_difference_matrix(n_coef)
            weight = np.sqrt(bkg.lambda_smooth)
            if bkg.lambda_units == "dimensionless":
                # σ is this compile's, over the fitted channels, so the scale
                # is frozen per stage like every other discrete choice here
                weight *= pspline_penalty_scale(sigma, n_coef)
            penalty = np.hstack([weight * d2,
                                 np.zeros((d2.shape[0], n_air))])  # air term unpenalised
    elif isinstance(bkg, BackgroundManual):
        # A height at each placed point; the curve through them is linear in
        # the heights, so the cardinal rows are the exact Jacobian columns and
        # ``_make_jacobian``'s background branch takes them by path, as it
        # takes the Chebyshev's.  The point *count* and positions are frozen
        # per stage; a height is read from θ on every call.
        bkg_paths = tuple(f"instrument.background.h{n}"
                          for n in range(len(bkg.heights)))
        design = manual_design_matrix(grid, np.asarray(bkg.two_theta), bkg.curve)
    else:  # pragma: no cover - schema exhausts the union
        raise TypeError(f"unsupported background model {type(bkg).__name__}")
    return bkg_paths, design, fixed, penalty, sigma


def background_component_paths(instrument: Instrument
                               ) -> tuple[tuple[str, str, str], ...]:
    """The paths of each declared component that joins the background, in order."""
    return tuple(
        tuple(f"instrument.extra_components.{i}.{name}"
              for name in HUMP_FIELDS)
        for i, comp in enumerate(instrument.extra_components)
        if COMPONENT_AGGREGATE[comp.kind] == "background")


def background_curve(grid: np.ndarray, bkg_paths: tuple[str, ...],
                     bkg_design: np.ndarray,
                     fixed_background: np.ndarray | None,
                     component_paths: tuple[tuple[str, str, str], ...],
                     values: dict[str, float]) -> np.ndarray:
    """The whole declared background on ``grid``: linear block plus any humps."""
    # stacked, not np.array-ed: the coefficients come from θ (traced)
    xp = get_backend()
    # A measured curve is added after the product, whether its scale is a row
    # of the design or was folded into ``fixed_background`` at compile.  Left
    # inside the product, BLAS fuses its multiply and add into one rounding,
    # and a fit that freed the scale differed from ``predict`` on its own grid
    # by a few units in the last place.
    n = len(bkg_paths) - (bkg_paths[-1] == SCALE_PATH)
    coeffs = xp.stack([values[p] for p in bkg_paths[:n]])
    y = xp.matmul(coeffs, bkg_design[:n])
    if n < len(bkg_paths):
        y = y + values[SCALE_PATH] * xp.asarray(bkg_design[n], dtype=np.float64)
    if fixed_background is not None:
        y = y + xp.asarray(fixed_background, dtype=np.float64)
    if component_paths:
        # lifted once, and lifted *here* rather than at compile: the grid is
        # a frozen numpy constant that is about to meet a θ-derived
        # position, and jax's fp64 is scoped to the traced call (CLAUDE.md →
        # Conventions, and backend/traced.py's module docstring)
        x = xp.asarray(grid, dtype=np.float64)
        for pos_path, height_path, fwhm_path in component_paths:
            y = y + hump_curve(
                x, values[pos_path], values[height_path],
                values[fwhm_path], xp)
    return y


def background_penalty_rows(bkg_penalty: np.ndarray | None,
                            bkg_paths: tuple[str, ...],
                            values: dict[str, float]) -> np.ndarray | None:
    """w·D₂·c rows appended to the residual (P-spline smoothness; the
    frozen weight w is already folded into ``bkg_penalty``)."""
    if bkg_penalty is None:
        return None
    xp = get_backend()
    coeffs = xp.stack([values[p] for p in bkg_paths])
    # xp.matmul: the frozen penalty rows are the *left* operand (backend/api.py)
    return xp.matmul(bkg_penalty, coeffs)


def _compile_extra_peaks(instrument, tt: np.ndarray, lams: list[float],
                         window_area_tol: float | None = None
                         ) -> tuple[CompiledExtraPeak, ...]:
    """Freeze one window per (emission line, declared sharp peak).

    **Sized from bounds, not values.**  The span is the Bragg image of
    ``[center.min, center.max]`` and the half-width is
    ``window_fwhm_mult(eta.max)·fwhm.max + WINDOW_MIN_DEG``, so every state the
    solver can legally reach during this stage is inside the window that was
    frozen for it.  Sizing from the compile-time *value* would need to know
    which paths are free and how far a trust-region step can carry them, which
    is a claim; a bound is a fact the schema already holds, which is why
    :class:`~rietx.schemas.instrument.PeakComponent` insists on finite ones.

    ``k(η)`` is taken at η's **upper** bound because it is steeply increasing
    (k(0) ≈ 1.05, k(1) ≈ 16) and a window must cover the widest tail the peak
    may adopt, not the tail it starts with.  ``WINDOW_MIN_DEG`` is the same
    absolute movement slack every phase window carries.

    A window holding no fitted channel is **refused**, naming the peak: a free
    parameter whose column is identically zero is a dead column, and the honest
    time to say so is now rather than at an esd that never arrives.  It is not
    an expertise gate — a declared peak that *is* in range is never questioned,
    however implausible.
    """
    out: list[CompiledExtraPeak] = []
    for i, comp in enumerate(instrument.extra_components):
        if COMPONENT_AGGREGATE[comp.kind] != "ticks":
            continue
        half = (float(window_fwhm_mult(np.float64(comp.eta.max), window_area_tol))
                * comp.fwhm.max + WINDOW_MIN_DEG)
        n_lines = len(lams)
        win = np.zeros((n_lines, 2), dtype=np.int64)
        ratios = np.array([lam / lams[0] for lam in lams], dtype=np.float64)
        reach = 1 if not comp.all_lines else n_lines
        for il in range(reach):
            lo = _line_image_deg(comp.center.min, float(ratios[il]), np)
            hi = _line_image_deg(comp.center.max, float(ratios[il]), np)
            if not (np.isfinite(lo) and np.isfinite(hi)):
                # the image of this centre is past the Bragg limit for this
                # line: the line simply has no image, which is a fact about the
                # wavelength and not a caller error
                continue
            win[il, 0] = int(np.searchsorted(tt, lo - half, side="left"))
            win[il, 1] = int(np.searchsorted(tt, hi + half, side="right"))
        if int(win[:, 1].sum() - win[:, 0].sum()) <= 0:
            name = comp.label or f"extra_components[{i}]"
            raise ValueError(
                f"declared peak {name!r} covers no fitted channel: its centre "
                f"bounds [{comp.center.min}, {comp.center.max}] deg, widened by "
                f"{half:.3f} deg, fall outside the fitted range "
                f"[{tt[0]:.3f}, {tt[-1]:.3f}] deg (or entirely inside an "
                "excluded region). Move the centre bounds onto the peak you "
                "mean, or drop the component.")
        out.append(CompiledExtraPeak(
            index=i, label=comp.label,
            paths={n: f"instrument.extra_components.{i}.{n}"
                   for n in PEAK_FIELDS},
            win=win, lam_ratio=ratios,
            weight_paths=tuple(f"instrument.source.lines.{il}.weight"
                               for il in range(n_lines)),
            all_lines=bool(comp.all_lines)))
    return tuple(out)


#: The measured-background scale's dot-path, spelled once.  ``compile_model``
#: tests it against ``moving_paths`` and appends its design row under the same
#: name ``params.vector.background_parameters`` registers, so the row and the
#: table entry cannot drift apart.
SCALE_PATH = "instrument.background.scale"


def generation_window(tt_min: float, tt_max: float, zero: float, lambdas,
                      shift, tail=None) -> tuple[float, float]:
    """The Bragg 2θ window to enumerate reflections over, at ``min(lambdas)``.

    Returns ``(two_theta_min, two_theta_max)`` for a generator called at the
    shortest wavelength.  A reflection is wanted if **any** line draws it
    inside ``[tt_min, tt_max]``.  The shortest line sits lowest, so the
    enumeration runs at λ_min, and the low cutoff is set in the *longest*
    line's frame and translated (same d, so sin θ ∝ λ): a Kα1 image below the
    range whose Kα2 partner lies inside is kept.

    The window is in Bragg angle and a peak is drawn at the Bragg angle plus
    the zero and the geometry's own shift, so it is widened by the geometry's
    shift beyond the zero over the fitted range: by the largest one at the low
    edge and by the smallest one at the high edge, and never narrowed, so a
    geometry with no shift keeps the window it always had, bit for bit.  A
    fixed margin alone left a reflection whose drawn peak sits inside the range
    ungenerated once the shift passed it (WP-1908).  On top of that it adds
    :data:`REFLECTION_MARGIN_DEG`, and it caps at backscatter, since
    d_min = λ/(2·sin θ_max) folds back past 180° and a window widened beyond it
    would generate *fewer* reflections, not more.

    ``shift(theta, tt_bragg)`` is the zero plus the geometry's shift at Bragg
    angle ``tt_bragg``, in °2θ.  :func:`compile_model` passes its compile-time
    estimate, and :meth:`CompiledModel.generation_window` the model's own
    :meth:`~CompiledModel.apparent_two_theta` shift at given values, so the
    satellite report arm (``report/satellites``) enumerates over the same
    window as the model it reports on.  The arm kept its own copy until
    WP-2034: no margin, a 179° cap and the low cutoff in the shortest line's
    frame, so on a Cu Kα doublet a satellite whose Kα2 image alone lies in
    range was never enumerated.  Every caller filters on the drawn position
    afterwards, so a superset is harmless and a subset is the defect.

    ``tail(two_theta)``, where the instrument's ``tail_extent`` is live
    (WP-2351), is the signed extent m at drawn 2θ: a line drawn beyond the
    range reaches |m| back into it on its tail's side, so the window widens
    by the largest low-angle extent at the high edge and the largest
    high-angle one at the low edge.  ``None`` keeps the window bit for bit.
    """
    grid = np.linspace(tt_min, tt_max, 33)
    extra = np.asarray(shift(0.5 * grid, grid), dtype=np.float64) - zero
    extra = extra[np.isfinite(extra)]
    widen_lo = max(float(extra.max()), 0.0) if extra.size else 0.0
    widen_hi = max(-float(extra.min()), 0.0) if extra.size else 0.0
    if tail is not None:
        m = np.broadcast_to(np.asarray(tail(grid), dtype=np.float64), grid.shape)
        m = m[np.isfinite(m)]
        if m.size:
            widen_lo += max(float(m.max()), 0.0)
            widen_hi += max(-float(m.min()), 0.0)
    lo_eff = max(tt_min - zero - REFLECTION_MARGIN_DEG - widen_lo, 0.1)
    hi_eff = min(tt_max - zero + REFLECTION_MARGIN_DEG + widen_hi, 180.0)
    sin_lo = np.sin(np.radians(lo_eff / 2.0)) * min(lambdas) / max(lambdas)
    gen_min = max(2.0 * np.degrees(np.arcsin(min(sin_lo, 1.0))), 0.05)
    return gen_min, hi_eff


def orbit_split_of(model: CompiledModel) -> list:
    """Each phase's per-atom orbit split, as ``model`` froze it.

    The value ``compile_model(..., orbit_split=)`` takes: reusing it compiles
    every site at the multiplicity ``model`` gave it, whatever the coordinates
    now read (WP-2052).
    """
    return [list(cp.sites.ops) for cp in model.phases]


#: hkl every compile in the current context leaves out of each phase's nuclear
#: reflection list, or ``None``.  The extinction screen's one seam (WP-2076):
#: it scores a class on the lattice **minus only the forbidden lines it can
#: test**, a reflection set no space group describes.  Private and scoped by
#: :func:`_omitting_reflections`, so no stored model and no other caller can
#: carry it.
_OMITTED_HKL: ContextVar[frozenset | None] = ContextVar("_OMITTED_HKL",
                                                        default=None)


@contextmanager
def _omitting_reflections(hkl):
    """Compile every model inside the block without these hkl (WP-2076).

    The set is frozen at each compile like the rest of the reflection list,
    so a stage never sees it change (frozen-per-stage discreteness).
    """
    token = _OMITTED_HKL.set(frozenset(tuple(int(v) for v in h) for h in hkl))
    try:
        yield
    finally:
        _OMITTED_HKL.reset(token)


def _omit_reflections(refl):
    """``refl`` without the context's omitted hkl; ``refl`` itself when none."""
    omitted = _OMITTED_HKL.get()
    if not omitted or refl.satellite_order is not None:
        return refl
    keep = np.array([tuple(h) not in omitted for h in refl.hkl.tolist()],
                    dtype=bool)
    if keep.all():
        return refl
    return replace(refl, hkl=refl.hkl[keep],
                   multiplicity=refl.multiplicity[keep], d=refl.d[keep])


def _form_factor_range_fix(s_max: float, *, lam: float, tt_max: float,
                           hi_eff: float) -> str:
    """The data-side remedy for a magnetic form factor refused past the end
    of its table (``form_factor.past_table_end``): the 2θ at which this
    stage's reflection list would stay inside ``s_max``, at the shortest λ.

    The list runs past the data end by ``hi_eff - tt_max`` (the margin
    :func:`generation_window` adds), and :func:`generate_reflections` keeps d
    down to (1 − :data:`D_RANGE_SLACK`)·d_min, so its top s is
    sin(θ_edge)/((1 − slack)·λ).  The quoted end is that arithmetic solved
    for s = ``s_max`` less the margin, rounded down, so following it compiles
    (#1806 review, item 1)."""
    margin = hi_eff - tt_max
    tt_lim = 2.0 * math.degrees(math.asin(min(lam * s_max, 1.0)))
    edge = 2.0 * math.degrees(math.asin(
        min((1.0 - D_RANGE_SLACK) * lam * s_max, 1.0)))
    end = math.floor((edge - margin) * 100.0) / 100.0
    return (f"At λ = {lam:g} Å the table ends at 2θ = {tt_lim:.2f}°, and this "
            f"stage's reflection list runs to 2θ = {hi_eff:.2f}°: the data end "
            f"at {tt_max:.2f}° and reflections are kept {margin:.2f}° beyond "
            f"so their tails are modelled, and {D_RANGE_SLACK:.1%} further in "
            f"d. End the fitted data at 2θ ≤ {end:.2f}° "
            f"(fit(two_theta_limits=...) or an excluded region).")


def size_unit_refusal(phase: Phase, ip: int, *, bank: bool,
                      wavelength: float | None = None,
                      caller: str) -> str | None:
    """The refusal for a size stored in the other arm's unit, or ``None``.

    A size coefficient is (180/π)·K·λ/L, a length only through a wavelength
    (``params.multi.SIZE_LAMBDA_POWER``), so the two arms read the same
    ``Phase.lor_size``/``gauss_size`` differently: a constant-wavelength scan
    in degrees (``deg``, ``deg^2``), a time-of-flight bank as K/L in Å⁻¹ and
    its square (``1/A``, ``1/A^2``; ``model.forward_tof.sample_broadening_terms``).
    Read in the other arm's unit the number is a plausible width that is
    wrong: 0.005° refined at Cu Kα is K/L = 5.66e-5 Å⁻¹, and a bank reading
    0.005 Å⁻¹ broadens 88 times too much.  So a **non-zero** size stored in
    the other arm's unit is refused before any work, naming the conversion;
    zero is no width in any unit and passes (#1548's follow-up, ruled
    2026-11-26).  A bank cannot convert a size in degrees, having no
    wavelength and not knowing the one it was refined at.  A scan could
    convert K/L at its own λ, but a compile has no channel to say that it
    did (root ``CLAUDE.md``: a silent correction is a reader's to make), so
    it refuses too and its message does the arithmetic.

    ``bank`` names the arm asking; ``wavelength`` is a scan's, in Å, the
    main line's (the one every size surface reads,
    ``params.multi._main_wavelength``), and lets the scan's message do the
    arithmetic.  The unit is read off ``Parameter.unit``: a bank fit writes
    its unit back there (:meth:`~rietx.params.vector.ParameterTable.apply_to_models`).
    """
    wrong = set((SCAN_SIZE_UNITS if bank else BANK_SIZE_UNITS).values())
    for name in ("lor_size", "gauss_size"):
        p = getattr(phase, name)
        if p.value == 0.0 or p.unit not in wrong:
            continue
        path = f"phases.{ip}.{name}"
        square = name == "gauss_size"
        scan_reading = ("((180/π)·K·λ/L)², a variance in deg²" if square
                        else "(180/π)·K·λ/L, a width in degrees")
        bank_reading = "(K/L)² in Å⁻²" if square else "K/L in Å⁻¹"
        if bank:
            formula = ("(K/L)² = (π/180)²·value/λ²" if square
                       else "K/L = (π/180)·value/λ")
            return (
                f"{caller}: {path} = {p.value:g} is stored in {p.unit!r}, "
                f"the constant-wavelength reading {scan_reading}, and a "
                f"time-of-flight bank reads this parameter as {bank_reading}. "
                f"A white beam has no wavelength to convert it by, so the bank "
                f"would draw a wrong width without a word. Convert it with "
                f"{formula}, where λ is the wavelength in Å it was refined at, "
                f"and set its unit to {BANK_SIZE_UNITS[name]!r}; or set its "
                f"value to 0 to refine the size from zero on the bank.")
        power = 2 if square else 1
        formula = "(180/π)²·value·λ²" if square else "(180/π)·value·λ"
        at = ""
        if wavelength:
            deg = (180.0 / math.pi * wavelength) ** power * p.value
            at = (f"; at this instrument's λ = {wavelength:g} Å (its main "
                  f"line) that is {deg:.4g} {'deg²' if square else 'deg'}")
        return (
            f"{caller}: {path} = {p.value:g} is stored in {p.unit!r}, a "
            f"time-of-flight bank's reading {bank_reading}, and a "
            f"constant-wavelength pattern reads this parameter as "
            f"{scan_reading}, so the number would draw a wrong width. Convert "
            f"it with {formula}{at}. Set its value to that and its unit to "
            f"{SCAN_SIZE_UNITS[name]!r}; or set its value to 0 to refine the "
            f"size from zero on this pattern.")
    return None


def compile_model(structure: Structure, instrument: Instrument, pattern: PatternData,
                  *, mode: Mode = "rietveld",
                  two_theta_limits: tuple[float, float] | None = None,
                  moving_paths: set[str] | None = None,
                  restraint_weight_scale: float = 1.0,
                  window_slack_deg: float | None = None,
                  window_area_tol: float | None = None,
                  orbit_split: list | None = None,
                  movement_slack: bool = False) -> CompiledModel:
    """Freeze reflection lists, orbits, windows and FCJ nodes for one stage.

    ``moving_paths`` is every parameter the coming stage can move, or ``None``
    for "no claim made", which gates nothing and sizes as if nothing were free.
    When given, it is
    ``ParameterTable.moving_paths``, which is the free set *plus its ties*, not
    ``free_paths``: a tied parameter is not a column of θ and still changes
    while θ does, so freezing anything on "this cannot move" must ask the
    wider question.  It drives two structural decisions and nothing else.
    *Sizing*: when the axial parameters can move, FCJ nodes are allocated even
    if their current values are still zero.  *Gating*: a correction sitting
    exactly at its off state, which nothing this stage can move off it, is
    skipped rather than evaluated to its identity — see
    ``CompiledPhase.skip_extinction``.  Both are compile-time structural in the
    sense the frozen-per-stage invariant means: the decision is taken once, off
    values that cannot change, and never re-asked from a θ-derived quantity.

    The pattern must be in 2θ and the instrument a constant-wavelength one:
    this is the backstop for :func:`rietx.schemas.pattern.require_two_theta`,
    below every public entry that calls it, so a caller who assembled a compile
    by hand gets the same authored refusal rather than an ``arcsin`` of a
    microsecond.

    ``restraint_weight_scale`` is the coming stage's c_w (McCusker eq 7),
    frozen onto the model like every other discrete choice; 1.0 is the identity
    and is what every caller outside the staged runner passes.

    ``window_slack_deg`` overrides ``WINDOW_MIN_DEG`` as the absolute capture
    slack added to every window half-width (``Stage.window_slack_deg`` has
    the two-jobs story); ``None`` — every ordinary caller — is the default.

    ``movement_slack`` sizes that slack per reflection from the position
    families ``moving_paths`` can move (:data:`WINDOW_MOVE_FWHM`, WP-2317 R7)
    where no ``window_slack_deg`` is declared.  Only the staged runner's
    stage compile passes it, since only a solve moves a peak and that runner
    re-solves a stage whose windows went stale.  Every other compile, a
    fresh one at an answer included, keeps the uniform
    :data:`WINDOW_MIN_DEG`, whose tail room the reported statistics were
    measured with.

    ``window_area_tol`` is the area each window may drop from its peak, for the
    phase windows and the declared sharp peaks alike.  ``None`` is
    ``schemas.plan.CLOSING_WINDOW_TOL``, so a model compiled by hand
    carries near-complete tails (WP-2002, the seventh round's Q1).  A default
    fit's answer comes from ``WINDOW_AREA_TOL`` windows since the closing
    stage went off by default (WP-2222), so rebuilding a fit's own curve
    passes :func:`recorded_window_tol` of its last stage's record.  The plan runner passes
    ``WINDOW_AREA_TOL`` for a declared stage and the plan's
    ``closing_window_tol`` for its closing stage; a caller rebuilding a stage
    from its record passes :func:`recorded_window_tol` of the recorded value.
    Below ``WINDOW_AREA_TOL`` the axial-divergence quadrature takes the closing
    node rule (``profiles.fcj.CLOSING_NODES_PER_FWHM``), so the recorded window
    fraction also says which rule a stage ran, and a declared stage compiles as
    it did before.  The line is the declared stages' fraction rather than
    ``CLOSING_WINDOW_TOL``, so a closing stage loosened past 1e-3 for speed
    keeps the asymmetry its rule was measured to (WP-2002, 2026-10-22): at the
    declared rule it would leave up to 5.6e-3 of a peak's maximum, 7.8x the
    lab bar, whatever its windows.

    ``orbit_split`` is the orbit split a fit decided at its start, one entry
    per phase as :func:`orbit_split_of` reads it off a model, or ``None`` to
    decide each atom's split from its current coordinates.  A fit hands its
    split to every compile it makes, so a stage that drives a half-occupied
    general atom onto a mirror cannot halve that site at the next compile
    (WP-2052; GSAS-II reads a site's multiplicity once, at setup).

    The pattern must be in 2θ and the instrument a constant-wavelength one:
    this is the backstop for :func:`rietx.schemas.pattern.require_two_theta`,
    below every public entry that calls it, so a caller who assembled a compile
    by hand gets the same authored refusal rather than an ``arcsin`` of a
    microsecond.
    """
    require_two_theta(pattern, "compile_model()", instrument=instrument)
    structure._refuse_unstated_moment_ions()
    # the mirror of compile_tof_model's: a size a bank stored as K/L, held
    # here, would be read as degrees (#1548's follow-up, ruled 2026-11-26)
    from ..params.multi import _main_wavelength

    main = _main_wavelength(instrument.source)
    for ip, phase in enumerate(structure.phases):
        refusal = size_unit_refusal(phase, ip, bank=False, wavelength=main,
                                    caller="compile_model()")
        if refusal is not None:
            raise ValueError(refusal)
    if restraint_weight_scale < 0.0:
        raise ValueError(
            f"restraint_weight_scale must be >= 0 (got {restraint_weight_scale})")
    if orbit_split is not None and len(orbit_split) != len(structure.phases):
        raise ValueError(
            f"an orbit split for {len(orbit_split)} phases was handed to a "
            f"structure of {len(structure.phases)}")
    if orbit_split is not None:
        # here, before the species boundary below re-walks every atom's
        # species for a ValueError that is no species' fault
        for phase, ops in zip(structure.phases, orbit_split, strict=True):
            if len(ops) != len(phase.atoms):
                raise ValueError(
                    f"phase {phase.name!r}: an orbit split for {len(ops)} atoms "
                    f"was handed to a phase of {len(phase.atoms)}")
    if window_area_tol is None:
        window_area_tol = CLOSING_WINDOW_TOL
    if not 0.0 < window_area_tol < 1.0:
        raise ValueError(
            f"window_area_tol is a fraction of a peak's area, strictly between 0 "
            f"and 1 (got {window_area_tol})")
    # the closing stage's FCJ node rule, for every compile at its windows or
    # tighter (the seventh round's Q2) and for every compile finer than the
    # declared stages (2026-10-22).  The first clause keeps a converged
    # reference accurate where a caller lowers WINDOW_AREA_TOL itself.  A
    # declared stage keeps the rule it had, so a plan with
    # closing_window_tol=None is the fit it was
    closing_precision = (window_area_tol <= CLOSING_WINDOW_TOL
                         or window_area_tol < WINDOW_AREA_TOL)
    mask = pattern.in_range_mask()
    tt_all, y_all, s_all = pattern.tt(), pattern.y(), pattern.sig()
    window = None
    if two_theta_limits is not None:
        lo, hi = two_theta_limits
        # inverted, it used to fail below as "fewer than 10 points" (WP-1986)
        check_interval("two_theta_limits", lo, hi)
        window = (tt_all >= lo) & (tt_all <= hi)
        mask &= window
    tt, y_obs, sigma = tt_all[mask], y_all[mask], s_all[mask]
    sigma_rule = pattern.sigma_rule(window)
    sigma_uniform = bool(sigma.size) and bool(np.all(sigma == sigma[0]))
    fewest = 10
    if len(tt) < fewest:
        why = ""
        if sigma_rule.n_nonpositive_excluded:
            why = (f"; {sigma_rule.n_nonpositive_excluded} of them were left out "
                   "because their σ is zero or below (nonpositive_sigma='exclude'), "
                   "so set nonpositive_sigma='poisson' or sigma=None to weight them")
        raise ValueError(f"fewer than {fewest} points remain in the fit range{why}")
    tt_min, tt_max = float(tt[0]), float(tt[-1])

    lams = tuple(line.wavelength.value for line in instrument.source.lines)
    # Which of those lines the source declared as λ/n harmonics.  The list is
    # ordered fundamental-then-harmonics by ``Source.lines``, so the offset is
    # the number of declared lines; read off the source rather than recomputed
    # from the λ ratios (see ``CompiledModel.harmonic_orders``).
    _declared = getattr(instrument.source, "harmonics", ())
    harmonic_orders = {len(lams) - len(_declared) + i: h.order
                       for i, h in enumerate(_declared)}
    # Smallest λ → smallest 2θ for a given d → smallest d_min → the *largest*
    # reflection sphere any line needs.  Load-bearing for a λ/n harmonic and not
    # merely tidy: λ/2 has twice the Ewald radius, so generating with the
    # primary λ would silently drop every reflection only the harmonic reaches.
    # Measured on Nd₂Ru₂O₇ over 5-155° 2θ: 79 reflections at λ = 1.5404 Å
    # against 499 at λ/2, i.e. 6.3× — those 420 are the harmonic's whole
    # high-angle contribution, and dropping them would look like a correction
    # that simply does not help.
    lam_gen = min(lams)
    zero = instrument.zero_shift.value
    geom = instrument.geometry

    # ``None`` is "the caller made no claim", which is not the same as "nothing
    # moves": an empty set gates every off-state correction, so a caller that
    # simply never passed the argument must not silently get that.  Only an
    # explicit set — even an empty one — licenses the gates.
    gate_off_states = moving_paths is not None
    # FCJ sizing values (floored below ``AXIAL_SIZING_FLOOR`` whether or not
    # the axial parameters are free, #774).  The aberration acts unless both
    # apertures are zero (``fcj_live``), so nodes are sized when either is
    # already positive or either is free this stage.  Until WP-1953 one zero
    # aperture switched it off, and the QPA protocol's `lines_axial` stage,
    # freeing S/L alone beside H/L = 0, refined a parameter that moved
    # nothing.
    moving_paths = moving_paths or set()
    axial_free = ("instrument.geometry.axial_sl" in moving_paths
                  or "instrument.geometry.axial_hl" in moving_paths)
    sl_eff = geom.axial_sl.value
    hl_eff = geom.axial_hl.value
    # the floor follows the values alone once either is positive (#774); only
    # the refine-from-zero case still reads the plan
    if sl_eff > 0.0 or hl_eff > 0.0 or axial_free:
        sl_eff = max(sl_eff, AXIAL_SIZING_FLOOR)
        hl_eff = max(hl_eff, AXIAL_SIZING_FLOOR)
    fcj_on = fcj_live(sl_eff, hl_eff)
    box_on, box_a0, box_b0 = _box_switch(instrument.profile, gate_off_states,
                                         moving_paths)

    # WP-2107: the instrument's shift equation, evaluated at the values the
    # stage compiles from wherever the compile places a peak.  WP-2351: its
    # tail_extent equation beside it, each dispatched on its own target (the
    # schema holds at most one per target)
    inst_shift = inst_tail = None
    inst_values: dict[str, float] = {}
    tail_values: dict[str, float] = {}
    tail_free = False
    for j, eq in enumerate(instrument.peak_equations):
        compiled_eq = compile_equation(eq, "instrument", j, instrument.tables)
        coefficient_values = {path: eq.coefficients[name].value
                              for name, path in compiled_eq.paths}
        if eq.target == "tail_extent":
            inst_tail, tail_values = compiled_eq, coefficient_values
            # a tail whose coefficients this stage can move sizes its
            # windows with the uniform slack, as an instrument shift does:
            # the movement families do not describe an equation's reach.
            # With no claim made (``None``), the declaration's own ``vary``
            tail_free = any((path in moving_paths) if gate_off_states
                            else eq.coefficients[name].vary
                            for name, path in compiled_eq.paths)
        else:
            inst_shift, inst_values = compiled_eq, coefficient_values
    _tail_switch(inst_tail, instrument.profile.shape, box_on)

    def _tail_est(pos: np.ndarray) -> np.ndarray:
        """Signed m at drawn positions ``pos``, at the values the stage
        compiles from (WP-2351); 0 at a non-finite position or value."""
        pos = np.asarray(pos, dtype=np.float64)
        finite = np.isfinite(pos)
        safe = np.where(finite, pos, 0.0)
        with np.errstate(invalid="ignore", divide="ignore", over="ignore"):
            m = np.asarray(evaluate_angle(inst_tail, tail_values,
                                          theta=np.radians(0.5 * safe),
                                          two_theta=safe), dtype=np.float64)
        return np.where(finite & np.isfinite(m), m, 0.0)

    def _tail_abs_est(pos: np.ndarray) -> np.ndarray:
        """|m| at drawn positions ``pos``: the signed estimate above, made absolute."""
        return np.abs(_tail_est(pos))

    def _shift_est(theta: np.ndarray, tt_bragg: np.ndarray) -> np.ndarray | float:
        shift = _geometry_shift_est(theta, tt_bragg)
        if inst_shift is not None:
            shift = shift + evaluate_angle(inst_shift, inst_values,
                                           theta=np.radians(theta),
                                           two_theta=tt_bragg + shift)
        return shift

    def _geometry_shift_est(theta: np.ndarray, tt_bragg: np.ndarray
                            ) -> np.ndarray | float:
        shift = zero
        if geom.kind == "bragg_brentano":
            s = geom.sample_displacement.value
            if s != 0.0:
                shift = shift + displacement_shift_deg(theta, s, geom.goniometer_radius_mm)
            t = geom.sample_transparency.value
            if t != 0.0:
                shift = shift + transparency_shift_deg(tt_bragg, t)
        elif geom.kind == "debye_scherrer" and geom.goniometer_radius_mm:
            a = getattr(geom, CAPILLARY_OFFSETS[0]).value
            b = getattr(geom, CAPILLARY_OFFSETS[1]).value
            if a != 0.0 or b != 0.0:
                shift = shift + capillary_displacement_shift_deg(
                    tt_bragg, a, b, geom.goniometer_radius_mm)
        return shift

    # a reflection is kept if *any* line draws it in range, over the window
    # the satellite report arm shares (``generation_window``, WP-2034), here at
    # the geometry's shift at the values the stage compiles from (WP-1908)
    def _window(end: float) -> tuple[float, float]:
        return generation_window(tt_min, end, zero, lams, _shift_est,
                                 None if inst_tail is None else _tail_est)

    gen_min, hi_eff = _window(tt_max)

    # a list too large to hold is refused here, where the pattern can say which
    # 2θ to end at (#2173).  The end is searched in whole hundredths of a degree
    def _refuse_grid(grids: list[tuple[tuple[float, ...], int]],
                     widen: float = 0.0) -> None:
        def d_min(hi: float) -> float:
            return lam_gen / (2.0 * math.sin(math.radians(min(hi + widen, 180.0) / 2.0)))

        _refuse_large_range(
            grids, d_min(hi_eff), lambda k: d_min(_window(k / 100)[1]),
            math.ceil(tt_max * 100), math.ceil(tt[fewest - 1] * 100),
            f"λ={lam_gen:g} Å, 2θ={tt_max:g}° at the end of the range, with "
            f"reflections listed to {min(hi_eff + widen, 180.0):.5g}°",
            wrong="the wavelength or 2θ range",
            fix=lambda k: (
                f"End the range at 2θ = {k / 100:.2f}° or lower (PatternData.crop "
                f"or excluded_regions), which makes d_min larger, or use a smaller "
                f"cell."),
            none_fits=(
                f"No lower 2θ end that keeps {fewest} channels of the fitted range "
                f"makes the list short enough, so the cell is the likely fault: it is "
                f"collapsed or mis-scaled. Otherwise the wavelength is wrong" + (
                    "." if tt_min <= tt_all[0] else
                    f", or the range starts too high: at 2θ = {tt_min:g}°, where the "
                    f"pattern starts at {float(tt_all[0]):g}°.")))

    # a satellite's parents run further (``satellites._parent_grid``): one index at a
    # propagation vector, and as far as the highest order of a modulation reaches
    def _margin(phase) -> int:
        if phase.modulation is not None:
            return parent_margin(phase.modulation.vector.q(),
                                 phase.modulation.satellite_orders)
        return 1 if phase.propagation_vector is None else 2

    grids = [(phase.cell.lengths_angles(), _margin(phase)) for phase in structure.phases]
    _refuse_grid(grids)

    # Anomalous scattering: f′ + i·f″ per species, frozen for the stage.  The
    # source owns it (it is a property of the wavelength, not the structure),
    # and a line far enough from the primary for one |F|² not to serve both
    # gets its own (``dispersion.resolve_lines``, WP-2416).
    disp = instrument.source.dispersion

    phases: list[CompiledPhase] = []
    restraint_items: list = []
    restraint_findings: list = []
    # each phase's intensity model (WP-2321): the fit's, or Pawley for a phase
    # declaring ``intensities="pawley"`` in a Rietveld fit; a Pawley phase in a
    # Le Bail fit raises here, before any work
    pmodes = phase_modes(structure, mode)
    for ip, phase in enumerate(structure.phases):
        pm = pmodes[ip]
        # an hkl phase (PONKCS) is drawn as a Rietveld phase whose |F|² is a
        # held table; ``phase_modes`` names it apart only for the force-fix
        extracted = pm == "extracted"
        if extracted:
            pm = "rietveld"
            _refuse_extracted(phase, ip)
        cell = phase.cell.lengths_angles()
        # The phase's own operation list when it carries one: a child cell
        # whose glide translation is a quarter (a k ≠ 0 superstructure) has no
        # Hermann-Mauguin symbol, and its absences, multiplicities and Laue
        # orbits all have to come from the operations rather than from the
        # label.  ``None`` is exactly the old path, so every other phase
        # enumerates the identical list in the identical order.
        group = resolve_group(phase.space_group, phase.symmetry_operations)
        refl = _omit_reflections(generate_reflections(
            group, cell, lam_gen, two_theta_max=hi_eff, two_theta_min=gen_min))
        # WP-2107: the phase's peak equations, compiled against this list
        eqs: dict[str, CompiledPeakEquation] = {}
        peq_values: dict[str, float] = {}
        if phase.peak_equations:
            _refuse_peak_equations(phase, ip, pm)
            for j, eq in enumerate(phase.peak_equations):
                eqs[eq.target] = compile_equation(eq, f"phases.{ip}", j,
                                                  phase.tables)
                peq_values.update({path: eq.coefficients[name].value
                                   for name, path in eqs[eq.target].paths})

        def _term(target, refl, frame, tt_bragg, drawn):
            return np.asarray(evaluate_peak_equation(
                eqs[target], peq_values, frame, d=d_spacings(refl.index, *cell),
                theta=np.radians(0.5 * tt_bragg), two_theta=drawn), dtype=np.float64)

        if "shift" in eqs and len(refl):
            # ``generation_window`` runs before any reflection exists, so it
            # cannot bound a shift in hkl.  The margin is the largest shift
            # the equation gives over the list generated without it, applied
            # to both edges and generated once more; every reader filters on
            # the drawn position, so a superset costs nothing.
            frame0 = compile_frame(group, refl, cell, list(eqs.values()))
            widest = 0.0
            for lam in lams:
                tt_b = refl.two_theta(cell, lam)
                moved = _term("shift", refl, frame0, tt_b,
                              tt_b + _shift_est(0.5 * tt_b, tt_b))
                moved = moved[np.isfinite(moved)]
                if moved.size:
                    widest = max(widest, float(np.max(np.abs(moved))))
            if widest > 0.0:
                _refuse_grid(grids[ip:ip + 1], widest)
                refl = _omit_reflections(generate_reflections(
                    group, cell, lam_gen, two_theta_max=min(hi_eff + widest, 180.0),
                    two_theta_min=max(gen_min - widest, 0.05)))
        # WP-2380: the row block's rows — every reflection row of the phase,
        # main reflections included — filled by the two tracks
        # (``_fill_rows``); the block itself is built once the windows are.
        refl, satellites, magnetic_mask, magnetic_group = _fill_rows(
            phase, group, refl, cell, lam_gen, hi_eff, gen_min,
            instrument.source)
        lines_anom = None
        # The source decides the radiation, exactly as it decides f_anom: a
        # neutron source resolves bound coherent scattering lengths instead of
        # X-ray form factors, and the two are mutually exclusive.
        neutron = instrument.source.kind in NEUTRON_SOURCE_KINDS
        # Le Bail and Pawley intensities and an hkl phase's table (PONKCS) are
        # one number per hkl, not computed from the atoms, so no f′ enters and
        # an edge the table cannot cross refuses nothing there (WP-2416)
        phase_disp = disp if pm == "rietveld" and not extracted else None
        try:
            if phase_disp is not None:
                lines_anom = resolve_line_dispersion(
                    [a.species for a in phase.atoms], lams, phase_disp.overrides)
            sites = compile_phase_sites(
                phase, None if lines_anom is None else lines_anom[0], neutron=neutron,
                ops=None if orbit_split is None else orbit_split[ip])
        except (KeyError, ValueError) as exc:
            _reraise_species_fault(
                phase, phase_disp, lams, exc, neutron=neutron,
                later=[(structure.phases[k], disp if pmodes[k] == "rietveld" else None)
                       for k in range(ip + 1, len(structure.phases))])
        line_sites = None
        if lines_anom is not None and any(f is not lines_anom[0] for f in lines_anom):
            line_sites = tuple(
                sites if f is lines_anom[0] else replace(
                    sites, f_anom=np.array([f[a.species] for a in phase.atoms],
                                           dtype=np.complex128))
                for f in lines_anom)

        n = len(refl)
        n_lines = len(lams)
        win = np.zeros((n_lines, n, 2), dtype=np.int64)
        fcj_n = np.zeros((n_lines, n), dtype=np.int64)
        tt_primary = fwhm_primary = None
        on_data = np.zeros(n, dtype=bool)
        on_top = np.zeros(n, dtype=bool)  # of ``on_data``, by one line
        # Stephens anisotropic strain: freeze the quartic monomials and take
        # the width estimate *with* Λ, so a direction that is three times
        # broader than the isotropic average still gets a wide enough window.
        # No sizing floor (cf. AXIAL_SIZING_FLOOR): Λ cannot start at zero —
        # freeing an all-zero block is rejected in ``params.vector`` — and the
        # 30·FWHM margin absorbs the growth a stage can produce from there.
        strain_monomials = aniso_est = None
        if phase.microstrain is not None:
            strain_monomials = monomial_matrix(refl.index)
            aniso_est = strain_width_deg(
                strain_monomials, np.array(phase.microstrain.values()),
                d_spacings(refl.index, *cell))
        # WP-1343.  Whether this phase's **magnetic** component is drawn on
        # its own frozen family, decided here and read everywhere else
        # through ``CompiledModel.mag_split``.  Sized from ``moving_paths`` —
        # never ``free_paths`` — which is the rule root ``CLAUDE.md`` states
        # for FCJ node sizing and the one ``skip_extinction`` is gated on: a
        # tied parameter is not a column of θ and still moves.
        #
        # The off state (both values exactly zero and no path this stage can
        # move off it) builds nothing, so ``_total_f2`` is drawn once and the
        # phase's arithmetic is bit-for-bit what WP-1327 left.  Unlike
        # ``skip_extinction`` this does **not** require ``gate_off_states``:
        # there the off state is "evaluate anyway", so a caller making no
        # claim is safe by default, while here it is "split the draw", which a
        # plot or a replay would then do for no reason and at a cost of the
        # last two digits.  The hazard that reading is exposed to — freeing a
        # magnetic width against a compile that made no claim — is refused by
        # name in ``run_least_squares`` instead.
        mag_size_path = f"phases.{ip}.magnetic_lor_size"
        mag_strain_path = f"phases.{ip}.magnetic_lor_strain"
        mag_split = (magnetic_mask is not None and pm == "rietveld"
                     and (phase.magnetic_lor_size.value != 0.0
                          or phase.magnetic_lor_strain.value != 0.0
                          or mag_size_path in moving_paths
                          or mag_strain_path in moving_paths))
        win_mag = fcj_n_mag = None
        if mag_split:
            win_mag = np.zeros((n_lines, n, 2), dtype=np.int64)
            fcj_n_mag = np.zeros((n_lines, n), dtype=np.int64)

        # WP-2317 R7: the position families this stage can move for this
        # phase, which size its windows' movement slack.  ``None`` is the
        # uniform slack: a caller's declared one, a compile making no claim
        # (``gate_off_states`` is that test), or a shift equation, whose reach
        # the families do not describe
        move_families = (
            None if (not movement_slack or window_slack_deg is not None
                     or inst_shift is not None or "shift" in eqs or tail_free)
            else moving_position_families(moving_paths if gate_off_states else None,
                                          ip, geom.kind))
        slack_shape = (None if move_families is None
                       else np.zeros((n_lines, n), dtype=np.float64))
        below_uniform = np.zeros(n_lines, dtype=bool)

        def _size_family(win, fcj_n, extra_size: float, extra_strain: float,
                         *, primary: bool):
            """Fill one component's frozen windows and FCJ node counts.

            ``extra_size``/``extra_strain`` are the magnetic pair, both zero
            for the nuclear component — and the zero case is a **branch**
            rather than an ``+ 0.0``, so that the nuclear family is sized by
            the same expression it always was.  ``primary`` is the nuclear
            family, the only one that sets the Pawley grouping and the
            on-data flags.
            """
            nonlocal tt_primary, fwhm_primary
            for il, lam in enumerate(lams):
                tt_bragg = refl.two_theta(cell, lam)
                theta = 0.5 * tt_bragg
                pos = tt_bragg + _shift_est(theta, tt_bragg)
                # WP-2107: the windows follow the phase's equations, read at
                # the values the stage compiles from (the forward's own
                # evaluation, ``model.peak_equations.evaluate``)
                extra_g2 = extra_l = None
                if eqs:
                    drawn = pos
                    if "shift" in eqs:
                        pos = pos + _term("shift", refl, frame, tt_bragg, drawn)
                    if "gauss_fwhm" in eqs:
                        extra_g2 = _term("gauss_fwhm", refl, frame, tt_bragg, drawn) ** 2
                    if "gauss_fwhm_squared" in eqs:
                        sq = _term("gauss_fwhm_squared", refl, frame, tt_bragg, drawn)
                        extra_g2 = sq if extra_g2 is None else extra_g2 + sq
                    if "lor_fwhm" in eqs:
                        extra_l = _term("lor_fwhm", refl, frame, tt_bragg, drawn)
                g_est = gaussian_fwhm(theta, instrument.profile.u.value,
                                      instrument.profile.v.value, instrument.profile.w.value,
                                      phase.gauss_size.value, phase.gauss_strain.value,
                                      extra_squared=extra_g2)
                x_l = instrument.profile.x.value + phase.lor_size.value
                # a Stephens block replaces lor_strain (WP-1467,
                # CompiledModel.lor_strain_term), so it sizes nothing here
                y_l = instrument.profile.y.value + (
                    0.0 if phase.microstrain is not None else phase.lor_strain.value)
                if extra_size or extra_strain:
                    x_l = x_l + extra_size
                    y_l = y_l + extra_strain
                l_est = lorentzian_fwhm(theta, x_l, y_l,
                                        0.0 if aniso_est is None else aniso_est)
                if extra_l is not None:
                    # floored for sizing alone: a negative Γ_L gives a NaN
                    # width, which would size an empty window and drop the
                    # reflection unseen (PEAK_WIDTH_NOT_POSITIVE reports it)
                    l_est = np.maximum(l_est + extra_l, 0.0)
                # TCHZ combined (Γ, η) is a compile-time proxy for window sizing
                # and FCJ node counts under *both* shapes: it tracks the true
                # Voigt FWHM to 0.43 % at worst (measured, tests/test_voigt.py;
                # that is what the TCH quintic is fit to),
                # far inside the area criterion's own resolution.
                gamma_est, eta_est = tch_gamma_eta(g_est, l_est)
                if primary:
                    if il == 0:  # primary line drives Pawley overlap grouping
                        tt_primary, fwhm_primary = pos.copy(), gamma_est.copy()
                        if box_on:
                            # a flat-topped line is as wide as Γ + b at most,
                            # and two whose boxes overlap compete for one
                            # intensity (WP-2324)
                            fwhm_primary = fwhm_primary + _box_width_np(
                                pos, box_a0, box_b0)
                        if inst_tail is not None:
                            # a tailed line reads its own FWHM, the
                            # convolution's: the rule's criterion (two
                            # columns' overlap at half a mean FWHM) carried
                            # to a tailed pair lands within 5 % of it (11 % at
                            # η = 1, |m| = 10Γ), where
                            # Γ + |m| overstates it 1.5-5 times and groups
                            # resolved pairs (WP-2351,
                            # docs/wp/2351-measure/grouping_width.py)
                            fwhm_primary = tailed_fwhm(gamma_est, eta_est,
                                                       _tail_est(pos))
                    # the drawn position, never the line's support: a line
                    # whose tail alone reaches the data is a margin line, and
                    # the ridge leaves it within 0.73 esd with 56 % of its
                    # tail on the data while its phase's strongest line
                    # stays on (WP-2351, docs/wp/2351-measure/ridge_reach.py)
                    in_range = (pos >= tt_min) & (pos <= tt_max)
                    on_data[:] |= in_range
                    on_top[:] |= in_range & measured_mask(tt, pos, gamma_est)
                if move_families is None:
                    slack = (WINDOW_MIN_DEG if window_slack_deg is None
                             else window_slack_deg)
                else:
                    # WP-2317 R7: sized from what the stage can move, over
                    # the reflections the fitted range draws
                    shape = window_slack_shape(
                        move_families, theta,
                        np.isfinite(pos) & (pos >= tt_min) & (pos <= tt_max))
                    slack_shape[il] = shape
                    slack = movement_slack_deg(shape, gamma_est, grid_half_step(tt, pos))
                    below_uniform[il] |= bool(
                        (slack[np.isfinite(pos)] < WINDOW_MIN_DEG).any())
                half = window_fwhm_mult(eta_est, window_area_tol) * gamma_est + slack
                if box_on:
                    # the box's half-width, at the values the stage starts
                    # from; its growth during the stage is the movement slack
                    # above (the box_a/box_b families, ``_MOVE_SHAPES``)
                    half = half + 0.5 * _box_width_np(pos, box_a0, box_b0)
                if inst_tail is not None:
                    # the tail spreads the line |m| to one side; the window
                    # grows by |m| each way, as FCJ's one-sided smear is
                    # added symmetrically (WP-2351), read at the values the
                    # stage starts from
                    half = half + _tail_abs_est(pos)
                if fcj_on:
                    half = half + fcj_extent_deg(pos, sl_eff, hl_eff)
                valid = np.isfinite(pos)
                i0, i1 = _window_bounds(tt, pos, half, valid)
                win[il, :, 0], win[il, :, 1] = i0, i1
                if fcj_on:
                    for k in range(n):
                        if valid[k] and i1[k] > i0[k]:
                            fcj_n[il, k] = fcj_node_count(
                                float(pos[k]), float(gamma_est[k]), geom.axial_sl.value,
                                geom.axial_hl.value, closing=closing_precision,
                                floor=AXIAL_SIZING_FLOOR)

        frame = None
        if eqs:
            frame = compile_frame(group, refl, cell, list(eqs.values()))
            tt_b = refl.two_theta(cell, lams[0])
            drawn0 = tt_b + _shift_est(0.5 * tt_b, tt_b)
            for j, eq in enumerate(phase.peak_equations):
                check_orbits(eqs[eq.target], peq_values, frame,
                             d=d_spacings(refl.index, *cell),
                             theta=np.radians(0.5 * tt_b), two_theta=drawn0,
                             where=f"phases.{ip}.peak_equations.{j} ({eq.target})")
        _size_family(win, fcj_n, 0.0, 0.0, primary=True)
        if mag_split:
            # The widths the stage can *reach*, not the ones it starts at: a
            # magnetic width seeded at zero and freed this stage would
            # otherwise be drawn on the nuclear component's windows and
            # clipped by them, which is the FCJ-node-sizing failure one
            # correction over.  ``MAGNETIC_SIZING_FLOOR`` is the same kind of
            # number ``AXIAL_SIZING_FLOOR`` is and is applied the same way.
            # a width already above zero is floored by value, so the pattern
            # does not depend on whether it is free (#774); only the
            # refine-from-zero case reads the plan
            floor = (MAGNETIC_SIZING_FLOOR
                     if (mag_size_path in moving_paths
                         or phase.magnetic_lor_size.value > 0.0) else 0.0)
            floor_e = (MAGNETIC_SIZING_FLOOR
                       if (mag_strain_path in moving_paths
                           or phase.magnetic_lor_strain.value > 0.0) else 0.0)
            _size_family(win_mag, fcj_n_mag,
                         max(phase.magnetic_lor_size.value, floor),
                         max(phase.magnetic_lor_strain.value, floor_e),
                         primary=False)

        cp = CompiledPhase(reflections=refl, sites=sites,
                           atom_bases=_atom_paths.bases(ip, phase.atoms),
                           win=win, fcj_n=fcj_n,
                           line_sites=line_sites,
                           strain_monomials=strain_monomials,
                           satellites=satellites,
                           win_mag=win_mag, fcj_n_mag=fcj_n_mag,
                           peq=None if frame is None else PhasePeakEquations(eqs, frame),
                           window_slack_shape=slack_shape,
                           slack_below_uniform=bool(below_uniform.any()))
        # WP-2380: the row block, and ``nuclear_mask`` as its nuclear
        # support (the same array) for the readers outside this module
        support = None
        if satellites is not None:
            support = (~refl.is_satellite).astype(np.float64)
        if magnetic_mask is not None:
            support = magnetic_mask
        cp.rows = _row_block(refl, support,
                             magnetic=magnetic_mask is not None,
                             mag_split=mag_split)
        cp.nuclear_mask = cp.rows.contributions[0].support
        cp.modulation = _compiled_modulation(phase, ip, refl)
        if magnetic_mask is not None:
            cp.magnetic = compile_magnetic_sites(phase, sites.ops)
            if cp.magnetic is not None and len(refl.index):
                stol_hi = 0.5 / float(np.min(d_spacings(refl.index, *cell)))
                cp.magnetic.past_range = check_form_factor_range(
                    cp.magnetic, phase, stol_hi,
                    functools.partial(_form_factor_range_fix, lam=lam_gen,
                                      tt_max=tt_max, hi_eff=hi_eff))
                cp.magnetic.name_at_reach(stol_hi)
            # the Laue orbit of every reflection, frozen here: |F_⊥|² varies
            # over it, so the magnetic intensity is the orbit *average*.  The
            # same layout the March-Dollase correction uses, built from the
            # same ``reflection_orbits``.
            cp.mag_members, cp.mag_seg, cp.mag_counts = orbit_layout(
                reflection_orbits(group, refl.hkl))
            # a row is a whole orbit and F_N is one magnitude on all of it, so
            # the anti-centring is tested on every member (PR #1493 round 3)
            cp.nuclear_absent = (magnetic_mask == 0.0) | anti_centring_absences(
                phase.magnetic_symmetry.group(), refl.hkl,
                cp.mag_members, cp.mag_seg)
        cp.batch = _batch_layout(win, fcj_n, tt)
        if mag_split:
            # The second family covers only the rows the magnetic group lets
            # scatter: a row none of whose Laue-orbit members (domains and
            # arms included) is allowed has F_⊥ = 0 identically, so its window
            # would draw an exact zero at full cost (NiO's nuclear rows at
            # k = (½ ½ ½)).  Exact, from the operator list, and frozen here
            # like the windows themselves.  ``mag_split`` implies a moment
            # model, and a moment is refused without ``magnetic_symmetry``, so
            # the group is always there to read.
            covered = magnetic_family_rows(magnetic_group, cp.mag_members,
                                           cp.mag_seg, n)
            win_mag[:, ~covered, :] = 0
            fcj_n_mag[:, ~covered] = 0
            cp.mag_rows = covered
            cp.batch_mag = _batch_layout(win_mag, fcj_n_mag, tt)
        # the off-state gate (see the field): ext is exactly its identity and
        # nothing this stage moves can take it off there
        cp.skip_extinction = (phase.extinction is None
                              or (gate_off_states
                                  and phase.extinction.value == 0.0
                                  and f"phases.{ip}.extinction" not in moving_paths))
        # WP-0605 task 0: the FCJ node memo needs no free-path analysis —
        # correctness rests on input equality alone — so it is allocated
        # whenever any peak has quadrature nodes at all.
        if fcj_on and (fcj_n.any()
                       or (fcj_n_mag is not None and fcj_n_mag.any())):
            cp.fcj_cache = {}
        # the scalar-chain memo needs no free-path analysis either, for the
        # same reason: correctness rests on input equality alone
        cp.scalar_cache = {}
        cp.mode = pm
        if extracted:
            cp.f2_table, cp.unmeasured = _extracted_f2(phase, ip, refl, on_top,
                                                       tt_primary)
        if pm in ("lebail", "pawley"):
            # a flat start: Le Bail's first partition replaces it, and it is
            # Pawley's start, refined in the first solve (WP-2062)
            cp.hkl_intensity = np.full(n, flat_intensity_start(y_obs))
            # a Le Bail partition solves each group as one variable (WP-2316)
            cp.lattice_groups = _lattice_merge_groups(group, cp)
            # what either method leaves unmeasured: Pawley ridges it, Le Bail
            # leaves it at the flat start or at a tail's share
            cp.off_data = ~on_data
            cp.unmeasured = ~(on_data & (win[:, :, 1] > win[:, :, 0]).any(axis=0))
        if pm == "pawley":
            cp.tt_primary, cp.fwhm_primary = tt_primary, fwhm_primary
        # March-Dollase preferred orientation acts on *calculated* structure-
        # factor intensities, so it is a Rietveld-mode correction only — Le Bail
        # and Pawley intensities are empirical and would absorb it.  Freeze the
        # symmetry orbit of each reflection here; the angles follow the cell.
        if pm == "rietveld" and phase.preferred_orientation is not None and n:
            orbits = reflection_orbits(group, refl.hkl)
            cp.po_axis = np.array(phase.preferred_orientation.axis, dtype=np.int64)
            cp.po_members, cp.po_seg, cp.po_counts = orbit_layout(orbits)
            cp.po_flat_at_one = march_flat_at_one(_laue_rotations(as_group(group)))
        # Spherical-harmonics texture (WP-1960), Rietveld-only for the same
        # reason.  The basis and each term's weight at this geometry's ψ are
        # frozen here; K follows the cell at evaluation.
        if pm == "rietveld" and phase.texture is not None and n:
            refuse_unstated_texture(instrument.geometry.kind, f"phases.{ip}.texture")
            basis = texture_basis(group, phase.texture.order, cell)
            cp.tex_basis = basis
            cp.tex_paths = tuple(f"phases.{ip}.texture.{name}" for name in basis.names)
            cp.tex_weights = texture_term_weights(
                [t.degree for t in basis.terms],
                TEXTURE_SAMPLE_PSI_DEG[instrument.geometry.kind])
        # Soft restraints are a structural correction (bond/angle geometry, or a
        # value target), so they are Rietveld-only — Le Bail/Pawley extract
        # intensities and never compute the coordinates a bond would need.  The
        # PBC image is frozen for the stage here, at the compile-time cell/coords.
        if pm == "rietveld" and phase.restraints:
            restraint_items.extend(resolve_phase_restraints(
                phase, ip, sites, cell, restraint_findings))
        phases.append(cp)

    # background compilation — always linear: paths + design rows (+ penalty).
    # ``sigma`` may widen here (WP-1309's ``fixed_sigma``: σ² + s²·σ_f²), so the
    # returned array is what every later use of the channel weight must read.
    bkg_paths, design, fixed, penalty, sigma = compile_background(
        instrument.background, tt, tt_min, tt_max,
        gate_off_states=gate_off_states, moving_paths=moving_paths, sigma=sigma)

    # the component *count* is frozen here (discrete); every position, width,
    # height and area is read from θ on every call (smooth).  Built from the
    # same field lists the parameter table registers, so a path can never be
    # spelled two ways — see ``params.vector.extra_component_parameters``.
    #
    # **The list is partitioned by declared aggregate, never by class name**
    # (``model.components.COMPONENT_AGGREGATE``, the member contract's clause 2).
    # A hump joins the background block below; a peak is compiled into its own
    # frozen windows and evaluated outside ``background`` entirely.
    component_paths = background_component_paths(instrument)
    peak_components = _compile_extra_peaks(instrument, tt, lams, window_area_tol)
    if peak_components:
        # `RefinementResult.ticks` is keyed by name, so a phase actually called
        # "(extra)" and the declared-peak row would be one entry and one of the
        # two would vanish — silently, and in the direction that matters (Layer
        # 0 would stop seeing a whole phase's reflections).  Refused rather than
        # renamed: the name is the caller's and a CIF's phase names are not
        # parenthesised, so this is a collision worth saying out loud.  Only
        # checked when a peak is actually declared, so no existing model can
        # start failing for a name it has always had.
        for phase in structure.phases:
            if phase.name == EXTRA_TICK_KEY:
                raise ValueError(
                    f"phase name {EXTRA_TICK_KEY!r} collides with the reserved "
                    "tick-list key for declared sharp peaks; rename the phase "
                    "(parenthesised names are no CIF's) or drop the "
                    "PeakComponent.")

    # Structure-level rows (WP-1942) follow every phase's own, in list order:
    # Rietveld-only for the reason the phase rows are, since a linear sum over
    # phase scales is a statement about the intensities Le Bail and Pawley
    # extract rather than compute.
    if mode == "rietveld":
        restraint_items.extend(resolve_structure_restraints(structure))
    pawley = (_build_pawley_block(phases)
              if any(cp.mode == "pawley" for cp in phases) else None)
    restraints = (CompiledRestraints(
        restraint_items, restraint_findings,
        {ip: tuple(a.label for a in phase.atoms)
         for ip, phase in enumerate(structure.phases) if phase.restraints})
                  if restraint_items else None)

    return CompiledModel(
        tt=tt, y_obs=y_obs, sigma=sigma, tt_min=tt_min, tt_max=tt_max,
        sigma_measured=pattern.sigma is not None,
        sigma_rule=sigma_rule,
        reader_notes=tuple(pattern.diagnostics),
        file_states=dict(pattern.metadata),
        source_kbeta=getattr(instrument.source, "kbeta", None),
        sigma_uniform=sigma_uniform,
        wavelength=instrument.source.primary_wavelength,
        line_wavelengths=lams,
        harmonic_orders=harmonic_orders,
        source_kind=instrument.source.kind,
        geometry_kind=geom.kind, radius_mm=geom.goniometer_radius_mm,
        # frozen for the stage; None (nothing asked for) and 0.0 (asked for
        # and negligible) both mean the correction is the exact identity
        mu_r=float(geom.mu_r or 0.0),
        # None and 0.0 are *different* here — see the field comment
        mu_t=None if geom.mu_t is None else float(geom.mu_t),
        automatic_slit=geom.divergence_slit == "automatic",
        mode=mode, phases=phases,
        fixed_background=fixed,
        bkg_paths=bkg_paths, bkg_design=design, bkg_penalty=penalty,
        bkg_points=(tuple(float(t) for t in instrument.background.two_theta)
                    if isinstance(instrument.background, BackgroundManual)
                    else None),
        component_paths=component_paths,
        peak_components=peak_components,
        shape=instrument.profile.shape,
        box=box_on,
        # Rietveld-only, for the reason preferred orientation is: Le Bail and
        # Pawley intensities are extracted from the data and would absorb any
        # smooth θ-dependent factor, leaving the parameters unidentifiable.
        roughness=(geom.surface_roughness.kind
                   if geom.surface_roughness is not None and mode == "rietveld"
                   else None),
        pawley=pawley, restraints=restraints,
        restraint_weight_scale=float(restraint_weight_scale),
        window_area_tol=float(window_area_tol),
        window_slack_deg=float(WINDOW_MIN_DEG if window_slack_deg is None
                               else window_slack_deg),
        inst_shift=inst_shift,
        inst_tail=inst_tail,
    )


def _box_width_np(pos: np.ndarray, a: float, b: float) -> np.ndarray:
    """:func:`~.profiles.box.box_width` in plain numpy, for window sizing
    (compile-time code speaks no ``xp``), 0 at a non-finite position."""
    pos = np.asarray(pos, dtype=np.float64)
    with np.errstate(invalid="ignore"):
        w = np.abs(a + b * np.tan(0.5 * np.radians(pos)))
    return np.where(np.isfinite(w), w, 0.0)


def _box_switch(profile, gate_off_states: bool, moving_paths: set[str] | None
                ) -> tuple[bool, float, float]:
    """(live, box_a, box_b) of the monochromator box term for one compile
    (WP-2324).

    Live when a coefficient is declared and either is nonzero or either can
    move this stage.  What can move is ``moving_paths`` where the compile
    makes that claim and the declaration's own ``vary`` flags where it does
    not (``None``: a report's twin, the GUI's preview), so a box declared at
    0 and held is off under both, and a voigt model holding one compiles.
    Off, the forward runs
    the code it ran before the term existed.  Two declarations are refused
    here, before any work.  ``shape="voigt"`` with the term live: the box
    convolution is written from the pseudo-Voigt's cumulative function, and
    the Voigt's has no closed form.  And a stage freeing the box from
    box_a = box_b = 0: Ω_b is even in the width, so every box column is
    exactly zero there and no step can leave it (the ``_collect_microstrain``
    refusal's precedent).
    """
    paths = [f"instrument.profile.{n}" for n in ("box_a", "box_b")]
    pars = [profile.box_a, profile.box_b]
    if all(p is None for p in pars):
        return False, 0.0, 0.0
    a = 0.0 if pars[0] is None else float(pars[0].value)
    b = 0.0 if pars[1] is None else float(pars[1].value)
    moving = [q for q, p in zip(paths, pars, strict=True)
              if p is not None and (q in moving_paths if gate_off_states
                                    else p.vary)]
    live = a != 0.0 or b != 0.0 or bool(moving)
    if live and profile.shape == "voigt":
        raise ValueError(
            "instrument.profile.shape is 'voigt' and instrument.profile "
            "declares the monochromator box (box_a, box_b): the box "
            "convolution is written from the pseudo-Voigt's cumulative "
            "function, which the exact Voigt lacks in closed form. Set "
            "shape='tchz_pv', or set box_a and box_b to None")
    if moving and a == 0.0 and b == 0.0:
        raise ValueError(
            f"{', '.join(moving)} free with box_a = box_b = 0: a centred box "
            f"is even in its width, so every box column is exactly zero there "
            f"and no solver step can leave it. Start one of them off zero, "
            f"e.g. instrument.profile.box_a = Parameter(value=0.1, vary=True) "
            f"for a box a tenth of a degree wide")
    return live, a, b


def _tail_switch(inst_tail, shape: str, box_on: bool) -> None:
    """Refuse an instrument ``tail_extent`` equation a compile cannot draw
    (WP-2351), before any work.

    The term is live whenever the equation is declared: an extent is an
    expression, so "zero everywhere" is not a value the compile can read off
    a coefficient, and the tail's columns do not vanish at m = 0 (a tail
    first moves the line, ``profiles.tail``), so freeing it from zero needs
    no refusal.  Two declarations are refused.  ``shape="voigt"``: the
    tail's closed form is written for the pseudo-Voigt's two components,
    and the exact Voigt's convolution with it is not.  And a live
    monochromator box beside it: no closed form composes the two kernels
    here, and drawing one would silently drop the other.
    """
    if inst_tail is None:
        return
    where = f"{inst_tail.prefix} (tail_extent)"
    if shape == "voigt":
        raise ValueError(
            f"instrument.profile.shape is 'voigt' and {where} declares a "
            "one-sided tail: the tail convolution is written for the "
            "pseudo-Voigt's Gaussian and Lorentzian components, and its "
            "composition with the exact Voigt is not. Set shape='tchz_pv', or "
            "remove the tail_extent equation from instrument.peak_equations")
    if box_on:
        raise ValueError(
            f"{where} declares a one-sided tail and instrument.profile "
            "declares a live monochromator box (box_a, box_b): no closed form "
            "here convolves the line with both kernels, so one would be "
            "silently dropped. Remove one of them: set box_a and box_b to "
            "None, or remove the tail_extent equation from "
            "instrument.peak_equations")


def _refuse_extracted(phase, ip: int) -> None:
    """Refuse an hkl phase (``intensities="extracted"``) where its table
    cannot stand in for |F|²: a moment, a propagation vector or a modulation,
    whose intensities the table holds no row for."""
    if phase.modulation is not None:
        raise ValueError(
            f"phases.{ip} ({phase.name!r}) holds extracted intensities and declares a "
            "modulation; a held |F|² table has no row for a satellite. Set the phase's "
            "intensities='pawley' and extracted_intensities=None to fit the satellites, "
            "or set its modulation to None to keep the table")
    if phase.magnetic_symmetry is not None or phase.propagation_vector is not None:
        raise ValueError(
            f"phases.{ip} ({phase.name!r}) holds extracted intensities and "
            "declares a magnetic model; a held |F|² table has no magnetic or "
            "satellite row.  Drop the magnetic model, or fit the phase from "
            "its structure")


def _extracted_f2(phase, ip: int, refl, on_top: np.ndarray,
                  tt_primary: np.ndarray | None) -> tuple[np.ndarray, np.ndarray]:
    """The held |F|² of an hkl phase, one per reflection of ``refl``, and the
    mask of the reflections its table lacks.

    Matched by hkl as the phase's own reflection list writes it.  A reflection
    the table lacks is refused where ``on_top`` holds, since its intensity is
    unknown there: some emission line's shifted centre lies inside the fitted
    range with a fitted channel within half its FWHM
    (:func:`~rietx.optimize.statistics.measured_mask`).
    ``Refinement.extracted_phase`` leaves out what a fit did not measure
    (``CompiledPhase.unmeasured``), every row of which is further from the data
    than that, so a refit of the extracting data does not refuse a row the
    extraction left out.  A reflection only the margin generated, or centred
    in an excluded region (a peak whose tail reaches in), is drawn at zero and
    marked, so the reflection table leaves it blank.
    """
    table = phase.extracted_intensities
    lookup = {tuple(int(v) for v in h): float(f)
              for h, f in zip(table.hkl, table.f_squared, strict=True)}
    out = np.zeros(len(refl), dtype=np.float64)
    lacks = np.zeros(len(refl), dtype=bool)
    missing = []
    for k, h in enumerate(refl.hkl):
        key = tuple(int(v) for v in h)
        value = lookup.get(key)
        if value is not None:
            out[k] = value
            continue
        lacks[k] = True
        if on_top[k]:
            missing.append((key, float("nan") if tt_primary is None
                            else float(tt_primary[k])))
    if missing:
        raise ValueError(no_held_row(ip, phase.name, missing, "on the fitted data"))
    return out, lacks


def no_held_row(ip: int, name: str, missing: list, where: str) -> str:
    """The refusal of a range an extracted |F|² table does not cover."""
    shown = ", ".join(f"{h} at {t:.2f}°" for h, t in missing[:4])
    return (f"phases.{ip} ({name!r}) holds extracted intensities with no "
            f"row for {len(missing)} reflection(s) {where} ({shown}"
            f"{', ...' if len(missing) > 4 else ''}).  The table covers the "
            "range it was extracted over: fit within that range, or extract "
            "the intensities again over this one")


def _refuse_peak_equations(phase, ip: int, mode: str) -> None:
    """Refuse a phase's peak equations where the compile cannot honour them.

    An ``intensity_factor`` under Le Bail or Pawley would be absorbed by the
    extracted intensities and leave its coefficients flat, so it is refused
    there.  A satellite reflection is labelled by its order, not by an hkl the
    orbit images and ``harmonic`` could read, so a phase with a propagation
    vector takes none (WP-2107).
    """
    if mode != "rietveld" and any(eq.target == "intensity_factor"
                                  for eq in phase.peak_equations):
        raise ValueError(
            f"phases.{ip} ({phase.name!r}): an intensity_factor peak equation "
            f"under {mode}, whose extracted intensities would absorb it. Drop "
            "the equation for this fit, or fit in Rietveld mode")
    if phase.propagation_vector is not None or phase.modulation is not None:
        raise ValueError(
            f"phases.{ip} ({phase.name!r}): peak equations on a phase with a "
            f"{'propagation vector' if phase.modulation is None else 'modulation'}. "
            "A satellite reflection carries no hkl of the phase's lattice for "
            "the equation to read")


def window_sizing(model: CompiledModel, values: dict[str, float],
                  *, component: int = 0
                  ) -> list[tuple[np.ndarray, np.ndarray, np.ndarray] | None]:
    """Each phase's (windows, FCJ node counts, half-widths) sized at ``values``.

    ``component`` picks the frozen family, as in :meth:`CompiledModel.phase_peaks`:
    ``0`` the nuclear one every phase has, ``1`` the magnetic one (WP-1343),
    whose entry is ``None`` for a phase that has no such family.

    ``compile_model``'s rule: a half-width of k(η)·Γ plus the slack, plus
    half the box width where the monochromator box is live (WP-2324), plus
    the tail's |m| where the instrument's tail is (WP-2351), plus the
    FCJ extent while the aberration acts.  It reads the peaks the forward
    model draws at ``values`` (``phase_peaks``) where the compile reads its
    own width estimate, so the two agree to that estimate's 0.43 % and not to
    the bit; k(η) comes off :func:`window_fwhm_mult_interp`'s table.  The
    arrays have the compile's shapes, so a caller can compare them with
    ``CompiledPhase.win`` and ``.fcj_n`` before building anything.  The
    half-widths, (lines, reflections) in degrees and NaN where a peak is not
    finite, are the continuous edges the windows round to points.
    """
    tol = model.window_area_tol
    sl = float(values.get("instrument.geometry.axial_sl", 0.0))
    hl = float(values.get("instrument.geometry.axial_hl", 0.0))
    # the compile's floor (#774), read off the model where the compile read
    # the plan: a model holding nodes was sized with the axial term live
    ratios = sl, hl
    if sl > 0.0 or hl > 0.0 or any(cp.fcj_n.any() for cp in model.phases):
        sl, hl = max(sl, AXIAL_SIZING_FLOOR), max(hl, AXIAL_SIZING_FLOOR)
    fcj_on = fcj_live(sl, hl)
    closing = tol <= CLOSING_WINDOW_TOL or tol < WINDOW_AREA_TOL
    tt = np.asarray(model.tt, dtype=np.float64)
    out = []
    for ip, cp in enumerate(model.phases):
        frozen_win, frozen_fcj = ((cp.win, cp.fcj_n) if component == 0
                                  else (cp.win_mag, cp.fcj_n_mag))
        if frozen_win is None:
            out.append(None)
            continue
        win = np.zeros_like(frozen_win)
        fcj_n = np.zeros_like(frozen_fcj)
        halves = np.full(frozen_win.shape[:2], np.nan)
        peaks = model.phase_peaks(ip, values, component=component)
        tails = model.tail_extents(values, peaks)
        for il, (pos, w1, w2, _) in enumerate(peaks):
            pos = np.asarray(pos, dtype=np.float64)
            gamma, eta = model.peak_gamma_eta(w1, w2)
            # the compile's slack rule at these widths (WP-2317 R7)
            slack = (model.window_slack_deg if cp.window_slack_shape is None
                     else movement_slack_deg(cp.window_slack_shape[il],
                                             np.asarray(gamma, dtype=np.float64),
                                             grid_half_step(tt, pos)))
            half = window_fwhm_mult_interp(eta, tol) * gamma + slack
            if model.box:
                half = half + 0.5 * _box_width_np(
                    pos, float(values.get("instrument.profile.box_a", 0.0)),
                    float(values.get("instrument.profile.box_b", 0.0)))
            if tails is not None:
                half = half + np.abs(np.asarray(tails[il], dtype=np.float64))
            if fcj_on:
                half = half + fcj_extent_deg(pos, sl, hl)
            valid = np.isfinite(pos) & np.isfinite(half)
            i0, i1 = _window_bounds(tt, pos, half, valid)
            win[il, :, 0], win[il, :, 1] = i0, i1
            halves[il] = np.where(valid, half, np.nan)
            if fcj_on:
                live = valid & (i1 > i0)
                fcj_n[il, live] = fcj_node_counts(
                    pos[live], gamma[live], *ratios, closing=closing,
                    floor=AXIAL_SIZING_FLOOR)
        if component == 1 and cp.mag_rows is not None:
            # the rows the compile left out of the magnetic family stay out:
            # F_⊥ is zero there by symmetry, so they need no window at any
            # value (``CompiledPhase.mag_rows``)
            win[:, ~cp.mag_rows, :] = 0
            fcj_n[:, ~cp.mag_rows] = 0
            halves[:, ~cp.mag_rows] = np.nan
        out.append((win, fcj_n, halves))
    return out


def rewindow(model: CompiledModel, values: dict[str, float]) -> CompiledModel:
    """``model`` with its windows and FCJ node counts sized at ``values``
    (:func:`window_sizing`).

    Everything else is the compile's: the reflection list, the sites and
    every frozen correction.  The magnetic family and the extra peaks keep
    their windows.

    The copy is a new frozen model.  A solve running on ``model`` never sees
    it, so frozen-per-stage discreteness holds (WP-2047, where a stage asks
    what its frozen windows drop at its answer: ``window_loss``).
    """
    tt = np.asarray(model.tt, dtype=np.float64)
    phases = [replace(cp, win=win, fcj_n=fcj_n, batch=_batch_layout(win, fcj_n, tt),
                      fcj_cache={} if (fcj_n.any() or cp.fcj_cache is not None) else None,
                      scalar_cache={})
              for cp, (win, fcj_n, _) in zip(model.phases, window_sizing(model, values))]
    return replace(model, phases=phases)


def share_windows(model: CompiledModel, other: CompiledModel) -> CompiledModel:
    """``model`` on ``other``'s peak windows, reflection by reflection.

    Two fits are read on one set of channels per peak only where their windows
    are the same.  Sized each at its own answer, a window edge that moves by one
    channel adds or drops the peak's height there, and a refit from a fit's own
    answer differed from it by up to 6 in χ² with nothing changed (#2648).

    ``model`` itself comes back where every window is already the same, and
    where the two cannot be paired: another grid, phase count or emission-line
    count, another ``window_area_tol``, or a time-of-flight bank, whose windows
    are sized by another rule.
    A reflection ``other`` does not list keeps the window ``model`` sized, and
    one ``model`` draws nowhere stays undrawn.  The declared extra peaks keep
    theirs.  Indices pair only within one space-group setting, which is the
    caller's to know.

    The FCJ node counts stay ``model``'s own.  They size a quadrature and
    select no channel, and a fit with no axial divergence has none: on its
    counts a trial that freed S/L drew no asymmetry at all.

    Two models that drop different shares of a peak (``window_area_tol``) keep
    their own windows.  Each answer is the optimum on its own cut, so neither
    set reads both: with one fit of a pair closed on 0.1 % cuts, the χ² drop
    of a truly zero parameter was off by 22 (rms) on their own windows and by
    30 on shared ones (#2648).  Only two fits at one tolerance remove it.

    A model whose phase has a magnetic width sizes that family's windows apart
    (``CompiledPhase.win_mag``) and comes back as it is too.  A phase with
    moments and no magnetic width has no such windows, and shares like any
    other.  Sharing ``win_mag`` is open work for the magnetic path (#2648).
    """
    if is_tof_model(model) or is_tof_model(other):
        return model
    if model.window_area_tol != other.window_area_tol:
        return model
    if any(cp.win_mag is not None for m in (model, other) for cp in m.phases):
        return model
    tt = np.asarray(model.tt, dtype=np.float64)
    if (len(model.phases) != len(other.phases)
            or not np.array_equal(tt, np.asarray(other.tt, dtype=np.float64))
            or len(model.line_wavelengths) != len(other.line_wavelengths)):
        return model

    def keys(refl: ReflectionSet) -> list[tuple[int, ...]]:
        return [tuple(int(v) for v in row) for row in refl.hklm]

    phases, moved = [], False
    for cp, ref in zip(model.phases, other.phases, strict=True):
        at = {key: k for k, key in enumerate(keys(ref.reflections))}
        pairs = [(k, at[key]) for k, key in enumerate(keys(cp.reflections)) if key in at]
        mine, theirs = np.array(pairs, dtype=np.intp).reshape(-1, 2).T
        win = cp.win.copy()
        # a line this compile drew nowhere has no finite width or position
        # here, and a window would put it into the pattern as nan
        drawn = win[:, mine, 1] > win[:, mine, 0]
        win[:, mine] = np.where(drawn[..., None], ref.win[:, theirs], win[:, mine])
        if np.array_equal(win, cp.win):
            phases.append(cp)
            continue
        moved = True
        phases.append(replace(
            cp, win=win, batch=_batch_layout(win, cp.fcj_n, tt), scalar_cache={},
            # its own copy: a partition on these windows writes to it
            hkl_intensity=(None if cp.hkl_intensity is None
                           else np.array(cp.hkl_intensity)),
            fcj_cache=None if cp.fcj_cache is None else {}))
    return replace(model, phases=phases) if moved else model


def window_loss(model: CompiledModel, values: dict[str, float], *,
                frozen: np.ndarray | None = None) -> float | None:
    """The share of the Bragg intensity ``model``'s frozen windows drop at
    ``values``, against windows sized there (``rewindow``).

    ``frozen`` is ``model.bragg_component(values)`` where the caller already
    holds it (WP-2354 C2: a stage evaluates its answer once, and its Rwp
    reads the same Bragg curve).

    Negative where the peaks narrowed, and ``None`` with no Bragg intensity
    to compare.  A stage whose loss passes its own ``window_area_tol`` ends
    on frozen windows dropping more than the compile allows each peak
    (WP-2047: 1.73 % at most on the four acceptance protocols' stages at the
    2 % tolerance, 73-99 % on the hostile series' runaway).

    ``None`` on a time-of-flight bank too.  ``window_area_tol`` is a scan's: a
    bank's windows are sized per side by ``forward_tof.TOF_WINDOW_AREA_TOL``
    and a stage's own ``lorentz_window_tol``, so nothing here is held to it.
    """
    if is_tof_model(model):
        return None
    fresh = np.asarray(rewindow(model, values).bragg_component(values),
                       dtype=np.float64).sum()
    if not fresh > 0.0:
        return None
    if frozen is None:
        frozen = model.bragg_component(values)
    total = np.asarray(frozen, dtype=np.float64).sum()
    return float(1.0 - total / fresh)


def _overlap_groups(tt: np.ndarray, fwhm: np.ndarray) -> list[list[int]]:
    """Contiguous groups of reflections whose primary-line peaks overlap.

    Reflections arrive sorted by descending d (ascending 2θ).  Adjacent peaks k,
    k+1 join a group when their centre spacing is below
    ``PAWLEY_OVERLAP_FWHM_FRAC`` of their mean FWHM — the point past which the
    least squares cannot cleanly apportion intensity between them.  Non-finite
    positions break the chain.  Returns only groups of size ≥ 2 (singletons need
    no restraint), as lists of indices into the reflection list.
    """
    groups: list[list[int]] = []
    run = [0] if len(tt) else []
    for k in range(1, len(tt)):
        close = (np.isfinite(tt[k]) and np.isfinite(tt[k - 1])
                 and (tt[k] - tt[k - 1])
                 < PAWLEY_OVERLAP_FWHM_FRAC * 0.5 * (fwhm[k] + fwhm[k - 1]))
        if close:
            run.append(k)
        else:
            if len(run) >= 2:
                groups.append(run)
            run = [k]
    if len(run) >= 2:
        groups.append(run)
    return groups


def _pawley_columns(col: np.ndarray, tt: np.ndarray | None, fwhm: np.ndarray | None,
                    off: np.ndarray | None, *, sort: bool = False
                    ) -> tuple[list[list[int]], list[int]]:
    """One phase's overlap groups and off-data list, as Pawley columns.

    ``col`` maps each of the phase's reflections to its column
    (:attr:`PawleyBlock.refl_col`); ``tt``/``fwhm`` are its primary-line
    peaks and ``off`` its off-data mask.  The one mapping both the compile
    (:func:`_build_pawley_block`) and :func:`pawley_layout_at` read, so the
    two cannot disagree on anything but the peaks they are handed.

    ``sort`` puts the peaks in rising order for the overlap walk, which reads
    a negative spacing as an overlap.  A time-of-flight bank asks for it:
    flight times fall along the list, and a calibration can turn them over.
    """
    groups: list[list[int]] = []
    if tt is not None and len(tt):
        if sort:
            order = np.argsort(tt, kind="stable")
            tt, fwhm, walk = tt[order], fwhm[order], col[order]
        else:
            walk = col
        for g in _overlap_groups(tt, fwhm):
            cols = sorted({int(walk[k]) for k in g})
            if len(cols) >= 2:
                groups.append(cols)
    off_data = ([] if off is None
                else sorted({int(col[k]) for k in np.flatnonzero(off)}))
    return groups, off_data


def pawley_layout_at(model: CompiledModel, values: dict[str, float]
                     ) -> tuple[list[list[int]], list[int]] | None:
    """The overlap groups and off-data columns of ``model``'s Pawley block,
    read off the peaks ``model`` draws at ``values`` (WP-2317).

    The compile reads them off its own width estimate where the stage
    starts and freezes them, as it freezes the windows.  A stage that moves
    the widths or the positions then ends under a restraint grouped for
    peaks it no longer draws.  Comparing this at the stage's start and at
    its answer says whether it did; both readings go through
    :meth:`CompiledModel.phase_peaks`, so the compile's estimate never
    enters the comparison.  ``None`` outside Pawley mode.
    """
    pb = model.pawley
    if pb is None:
        return None
    groups: list[list[int]] = []
    off_data: list[int] = []
    for ip, (r0, r1) in enumerate(pb.refl_slices):
        if r1 == r0:
            continue
        if is_tof_model(model):
            pos, fwhm, on = model.pawley_peaks(ip, values)
            g, o = _pawley_columns(pb.refl_col[r0:r1], pos, fwhm, ~on, sort=True)
            groups.extend(g)
            off_data.extend(o)
            continue
        peaks = model.phase_peaks(ip, values)
        pos0, w1, w2, _ = peaks[0]
        gamma, eta = model.peak_gamma_eta(w1, w2)
        boxes = model.box_widths(values, peaks)
        if boxes is not None:  # the compile's Γ + b (WP-2324)
            gamma = np.asarray(gamma, dtype=np.float64) + np.asarray(boxes[0], dtype=np.float64)
        tails = model.tail_extents(values, peaks)
        if tails is not None:  # the compile's tailed FWHM (WP-2351)
            gamma = tailed_fwhm(gamma, eta, np.asarray(tails[0], dtype=np.float64))
        on = np.zeros(r1 - r0, dtype=bool)
        for pos, *_ in peaks:
            pos = np.asarray(pos, dtype=np.float64)
            on |= (pos >= model.tt_min) & (pos <= model.tt_max)
        g, o = _pawley_columns(pb.refl_col[r0:r1], np.asarray(pos0, dtype=np.float64),
                               np.asarray(gamma, dtype=np.float64), ~on)
        groups.extend(g)
        off_data.extend(o)
    return groups, off_data


def _lattice_merge_groups(group, cp: CompiledPhase) -> list[list[int]]:
    """The phase's lattice-forced coincidences that become one Pawley column.

    ``symmetry.lattice_coincidences`` finds the reflections whose d agree in
    every cell the setting allows (WP-2315, ruling R5 (b)).  Their peaks are
    then drawn at one position with one width, so the pattern sees only the
    group's summed intensity, and the column carries that sum.

    **A phase whose model can tell the members apart keeps one column per
    member**, each free; the overlap restraint of :meth:`CompiledModel.
    build_pawley_restraint` acts on them only where a caller weights it
    (``PAWLEY_OVERLAP_LAMBDA``, 0 by default since WP-2062).  In Pawley mode an intensity is drawn as
    ``hkl_intensity`` × the line weight (:meth:`CompiledModel.phase_peaks`):
    no Lp, texture, extinction or absorption factor enters, so the members of
    a group differ only where a term reads hkl rather than d or θ.  Three do,
    and each declines the merge for the whole phase, present or free:

    * a Stephens block (``strain_monomials``): Λ(hkl) differs between 333
      and 511, or between hkl and khl under 4/m, so the widths differ;
    * a peak equation (``peq``), which may read h, k, l or a direction
      (``model.peak_equations.ReflectionFrame``);
    * satellites or a magnetic component (``nuclear_mask``), whose rows are
      not lattice points of the nuclear metric.

    Every other width and position term is a function of θ or d.
    """
    if (cp.strain_monomials is not None or cp.peq is not None
            or cp.nuclear_mask is not None or cp.magnetic is not None):
        return []
    return lattice_coincidences(group, cp.reflections.hkl)


def _build_pawley_block(phases: list[CompiledPhase], *, sort: bool = False
                        ) -> PawleyBlock:
    """Assemble the flat intensity layout and overlapped-group list.

    One column per reflection, except that each of a phase's
    ``lattice_groups`` is one column carrying the group's summed intensity
    (WP-2315).  Columns follow the reflection order, a merged group at its
    first member's place, so the block of each phase stays contiguous.  The
    overlap groups (``_overlap_groups``) and the off-data list are mapped onto
    those columns.

    The restraint rows themselves are built later (once the intensities hold
    their stage-start values: the flat start, or the last solve's) by
    ``CompiledModel.build_pawley_restraint``.

    A phase fitted from its structure beside Pawley phases (WP-2321) owns no
    column and no reflection row: its two slices are empty, so every per-phase
    loop over the block keeps one slice a phase and reads nothing for it.

    ``sort`` is :func:`_pawley_columns`'s, for a time-of-flight bank.
    """
    phase_slices: list[tuple[int, int]] = []
    refl_slices: list[tuple[int, int]] = []
    groups: list[list[int]] = []
    off_data: list[int] = []
    unmeasured: list[int] = []
    merged: list[list[int]] = []
    refl_col: list[np.ndarray] = []
    shares: list[np.ndarray] = []
    col_mult: list[np.ndarray] = []
    offset = 0
    r_offset = 0
    for cp in phases:
        if cp.mode != "pawley":
            phase_slices.append((offset, offset))
            refl_slices.append((r_offset, r_offset))
            continue
        n = len(cp.reflections)
        mult = np.asarray(cp.reflections.multiplicity, dtype=np.float64)
        # the column of each reflection: its own, or its group's first member's
        lead = np.arange(n)
        for g in cp.lattice_groups:
            lead[g] = g[0]
            merged.append([r_offset + k for k in g])
        firsts = np.unique(lead)
        local = np.searchsorted(firsts, lead)          # reflection → local column
        n_col = len(firsts)
        m_col = np.bincount(local, weights=mult, minlength=n_col)
        # equal F² within a group: a Pawley intensity is the whole peak, so
        # each member's share of the column is its multiplicity's
        share = np.ones(n, dtype=np.float64)
        for g in cp.lattice_groups:
            share[g] = mult[g] / m_col[local[g[0]]]
        phase_slices.append((offset, offset + n_col))
        refl_slices.append((r_offset, r_offset + n))
        refl_col.append(offset + local)
        shares.append(share)
        col_mult.append(m_col)
        g, o = _pawley_columns(offset + local, cp.tt_primary, cp.fwhm_primary,
                               cp.off_data, sort=sort)
        groups.extend(g)
        off_data.extend(o)
        if cp.unmeasured is not None:
            # a merged group's members share one position, so one mask value
            unmeasured.extend(np.unique((offset + local)[cp.unmeasured]).tolist())
        offset += n_col
        r_offset += n
    def cat(parts, dt):
        return np.concatenate(parts).astype(dt) if parts else np.zeros(0, dtype=dt)

    refl_col_all = cat(refl_col, np.intp)
    return PawleyBlock(n=offset, phase_slices=phase_slices, groups=groups,
                       off_data=off_data, unmeasured=unmeasured,
                       refl_slices=refl_slices,
                       refl_col=refl_col_all, share=cat(shares, np.float64),
                       col_mult=cat(col_mult, np.float64), merged=merged,
                       cross_groups=_cross_phase_groups(phases, refl_col_all,
                                                        phase_slices))


def _cross_phase_groups(phases, refl_col: np.ndarray,
                        phase_slices: list[tuple[int, int]]) -> list[list[int]]:
    """The overlap groups of every phase's reflections taken together that
    hold columns of more than one phase (``PawleyBlock.cross_groups``)."""
    if len(phases) < 2:
        return []
    tt, fw, col = [], [], []
    r0 = 0
    for cp in phases:
        if cp.mode != "pawley":
            # a phase fitted from its structure owns no reflection row (WP-2321)
            continue
        n = len(cp.reflections)
        if cp.tt_primary is not None and n:
            tt.append(np.asarray(cp.tt_primary, dtype=np.float64))
            fw.append(np.asarray(cp.fwhm_primary, dtype=np.float64))
            col.append(refl_col[r0:r0 + n])
        r0 += n
    if len(tt) < 2:
        return []
    tt, fw, col = np.concatenate(tt), np.concatenate(fw), np.concatenate(col)
    order = np.argsort(tt, kind="stable")
    starts = np.array([a for a, _b in phase_slices])
    out = []
    for g in _overlap_groups(tt[order], fw[order]):
        cols = sorted({int(c) for c in col[order[g]]})
        if len(set(np.searchsorted(starts, cols, side="right"))) > 1:
            out.append(cols)
    return out


def seed_phase_scales(structure: Structure, instrument: Instrument,
                      pattern: PatternData, *,
                      mode: Mode = "rietveld") -> float:
    """Match the summed calculated intensity to the data, split evenly.

    Deterministic, and it starts a first stage near its answer: a scale orders
    of magnitude off is the most common reason a
    first stage goes nowhere, and it is what a model assembled from somewhere
    *else* usually arrives with — every code's scale factor carries its own
    normalisation (on one committed pattern GSAS-II's converged scale is
    3.77e-2 and TOPAS's 2.61e-6, for the same specimen), so a scale read out of
    a foreign document is a *start* and not a measurement.

    Mutates ``structure`` in place and returns the ratio applied.  Two callers
    and one authority: :mod:`rietx.viz.compare`, which assembles a standard
    from a phase library, and :func:`rietx.io.recipe.read_recipe`, which
    assembles one from another code's recipe.
    """
    from ..params.vector import ParameterTable

    if not structure.phases:
        return 1.0
    model = compile_model(structure, instrument, pattern, mode=mode)
    table = ParameterTable(structure, instrument)
    y = model.evaluate(table.decode(table.x0()))
    obs = np.asarray(pattern.intensity, dtype=float)
    ratio = float((obs.sum() - obs.min() * len(obs)) / max(float(y.sum()), 1e-9))
    for ph in structure.phases:
        ph.scale.value *= ratio / len(structure.phases)
    return ratio
