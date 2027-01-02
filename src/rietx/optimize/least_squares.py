"""Weighted least squares: the Jacobian, the two drivers and the esds.

The default driver is the bounded Levenberg-Marquardt of :mod:`.lm`; scipy's
Trust Region Reflective is ``solver="trf"`` (:data:`SOLVERS`).

Minimises  S(θ) = Σ_i w_i (y_obs,i − y_calc,i(θ))²,  w_i = 1/σ_i²
(Rietveld 1969; weights per counting statistics — see PatternData.sig).

The Jacobian is assembled column-by-column, preferring exact work over
full-model finite differences:

* **linear columns** — Chebyshev background coefficients (design-matrix rows);
* **peak-chain columns** — every parameter whose effect flows through the
  per-peak scalars (position, Γ, η, intensity): cell constants, zero shift,
  displacement/transparency, Caglioti U V W, size/strain X Y, scales,
  polarization, emission-line weights.  The expensive
  per-point part uses the analytic profile derivatives
  (``CompiledModel.derivative_bases``); the per-reflection scalar derivatives
  are finite-differenced through ``phase_peaks`` (cheap — no per-point work);
* **site-DOF columns** — Wyckoff coordinate and anisotropic-ADP DOFs, whose
  ∂|F|²/∂p is analytic over the frozen op subsets and chains through the
  site's constraint directions;
* **site columns** — Biso, occupancy, and any column whose reach crosses
  atoms (a tie between two atoms' coordinates, a distortion mode): ∂|F|²/∂p for every site row comes from the same structure-factor
  expansion (WP-2314), summed through ∂p/∂θ over every site row of one phase
  the column moves;
* **axial columns** — S/L, H/L through the analytic node-weighted bases;
* **plain forward differences** — anything else (fallback only).
"""

from __future__ import annotations

import math
import re
from contextvars import ContextVar
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, NamedTuple

import numpy as np
import scipy.linalg
from scipy import sparse
from scipy.optimize import least_squares

from .. import _atom_paths
from .._atom_paths import BASE, SEGMENT
from ..backend import get_backend
from ..backend.api import TORCH_DEVICES
from ..backend.linalg64 import get_precision_policy, require_fp64, to_host_fp64
from ..background.models import hump_partials
from ..crystallography.adp import U_NAMES
from ..crystallography.lattice import DegenerateCellError, d_spacings
from ..crystallography.magnetic.moments import (
    MOMENT_DIRECTION_SUPPORT,
    MOMENT_DOF_PATH,
)
from ..crystallography.spherical_harmonics import reflection_directions
from ..crystallography.stephens import S_NAMES
from ..model import rows as row_layout
from ..model.forward import (
    ColumnBatch,
    CompiledModel,
    DerivativeBases,
)
from ..model.forward import accumulate_columns as _accumulate_columns
from ..model.forward import accumulate_planes as _accumulate
from ..model.origin import origin_partials
from ..model.restraints import relative_atoms, restraint_partials
from ..params.derived import cartesian_frame
from ..params.multi import _heaviest_line
from ..params.vector import (
    _CELL_NAMES,
    FLOOR_SEEDS,
    ParameterTable,
    is_variable_path,
    size_cap,
    strain_cap,
    tof_size_cap,
    tof_strain_cap,
)
from ..schemas.pattern import is_tof_model
from ..schemas.results import MomentAngleTest
from . import blocked, lapack
from .blocked import BlockJacobian
from .cancel import RefinementCancelled
from .lm import FTOL
from .statistics import DiscardedSubspace

if TYPE_CHECKING:
    from ..params.multi import MultiParameterTable
    from . import lm as lm_mod

#: Available minimisers.  ``"lm"`` is the bounded Levenberg-Marquardt of
#: :mod:`.lm` (WP-0601): bounds enforced inside the linear solve, an exact
#: step inside them (WP-1937), and linear inequalities on *functionals* of θ
#: (the Stephens strain positivity cone, the Γ_G² floor) that a box cannot
#: express, held inside the same step when one binds (WP-1938 D8).
#: ``"trf"`` is scipy's Trust Region Reflective, the default until WP-1938
#: and the driver every acceptance number before it was measured with.  From
#: a poor start it can end in a basin LM leaves: on issue #900's synthetic
#: PbSO₄ (scale 2400× high, everything free in one stage) TRF stops on
#: ``max_iter`` at χ² 4.5e5 with Pb Biso 133, where LM reaches 7111 and 1.48.
SOLVERS = ("trf", "lm")

#: The driver a fit runs when the caller names none (WP-1938).  Every
#: signature defaulting ``solver=`` reads this one constant.  It moved with the
#: physical coordinates because each half alone was worse than the pair it
#: replaced, TRF over the softplus coordinates before WP-1938: on WP-1937's
#: grid of 14 acceptance fits, physical + LM left one fit's minimum unsettled,
#: softplus + TRF three, physical + TRF four and softplus + LM seven.
DEFAULT_SOLVER = "lm"

#: Wyckoff site DOFs — coordinates (``dof``, tied to x, y, z) and anisotropic
#: ADPs (``adp``, tied to the six U^ij).  Both get analytic columns that chain
#: the structure-factor derivative through the site's constraint directions.
_STRUCTURAL_PATH = re.compile(rf"^phases\.(\d+)\.atoms\.({SEGMENT})\.(dof|adp)\.\d+$")
#: every site row the structure factor reads (``CompiledModel._site_values``,
#: ``_atom_key``): ``_site_df2`` has a cached ∂|F_N|² for each
_SITE_ROW_PATH = re.compile(
    rf"^phases\.(\d+)\.atoms\.({SEGMENT})"
    r"\.(x|y|z|u11|u22|u33|u12|u13|u23|biso|occ)$")
#: a parameter of phase N the data rows never read: a site-symmetry DOF, a
#: distortion-mode amplitude, or a rigid body's origin, turn, twist or
#: Z-matrix internal.  It moves the pattern only through the site rows its
#: column's reach lists beside it (WP-2314 angle 4): C's rows, and a body's
#: atoms through its derived block.  A body's cell inputs are the phase's
#: cell, which the data rows read, so those columns stay declined.
_SITE_PARENT_PATH = re.compile(
    rf"^phases\.(\d+)\.(?:atoms\.{SEGMENT}\.(?:dof|adp)\.\d+"
    r"|distortion_modes\.modes\.\d+\.amplitude"
    r"|rigid_bodies\.\d+\.(?:origin\.(?:[xyz]|dof\.\d+)|rotation\.\d+"
    r"|torsions\.\d+\.twist|zmatrix\.\d+\.(?:r|angle|dihedral)))$")
#: a moment DOF, with its phase, atom and DOF index (WP-1327's analytic branch)
_MOMENT_PATH = re.compile(rf"^phases\.(\d+)\.atoms\.({SEGMENT})\.moment\.dof(\d+)$")
#: March-Dollase coefficient — an analytic intensity-multiplier column
#: (``po_intensity_grad``), not the peak-chain FD path.
_PO_PATH = re.compile(r"^phases\.(\d+)\.preferred_orientation\.r$")
#: Spherical-harmonics texture coefficient (WP-1960): P is affine in it, so
#: its column is analytic (``texture_intensity_grad``) and exact at any step.
_TEXTURE_PATH = re.compile(r"^phases\.(\d+)\.texture\.c\d+_(?:neg)?\d+$")
#: Phase scale — the one parameter the intensity is *exactly linear* in, so
#: its column needs no perturbed ``phase_peaks`` at all (``_scale_column``).
_SCALE_PATH = re.compile(r"^phases\.(\d+)\.scale$")
#: a phase's peak-equation coefficient (WP-2107)
_PEQ_PATH = re.compile(r"^phases\.(\d+)\.peak_equations\.\d+\.\w+$")
#: a coefficient of the instrument's shift equation (WP-2155); it rides the
#: scalar chain where a phase equation's ``two_theta`` reads its shift or a
#: phase draws its magnetic component apart
#: (``CompiledModel.instrument_equation_partials``)
_INST_PEQ_PATH = re.compile(r"^instrument\.peak_equations\.\d+\.\w+$")

#: Residual evaluations per accepted iteration that TRF's budget must allow
#: for, so that a run genuinely needing ``max_iter`` iterations is never cut
#: short.  scipy exposes no iteration cap — only ``max_nfev`` — and an
#: iteration costs one evaluation plus one per rejected trial point.
#:
#: **Measured**, not assumed: 28 stages across four real protocols (the QPA
#: round-robin cpd-2 texture protocol, cpd-1a, and 11-BM NAC in both Le Bail
#: and Rietveld) give nfev/njev median 1.11, p90 1.64, worst 3.20.  Rounded up
#: from the worst case.
#:
#: The multiplier this replaced was ``n_params``, which priced a
#: *finite-difference* Jacobian — n_params evaluations per iteration — and no
#: finite-difference column is built for any common parameter family any more
#: (WP-1109 retired-item 1 counted zero across five NAC stages).  At 42 free
#: parameters that made ``max_iter=100`` a ~4200-evaluation budget, roughly 30x
#: what its name says, which is what let a diverging pattern spend ten minutes
#: before giving up.  This is CLAUDE.md's "runaway guard, never a timer": every
#: converging fit measured stays an order of magnitude inside it.
NFEV_PER_ITERATION = 4

#: The step tolerance handed to TRF alongside ``ftol``: a solve whose step falls
#: under this fraction of θ has stopped.  Four orders below scipy's own 1e-8
#: default (WP-1109 tried 1e-8 and put it back: 1.22-1.27x faster on the IUCr
#: cpd-1a protocol, 1.04x slower on the cpd-2 one, and corundum's strain
#: anisotropy 3.64 against ``test_acceptance_stephens``'s < 2.0).
#:
#: ``ftol`` ends almost every solve.  This ends the one that starts at its
#: minimum, where ``ftol`` is asked only if the step happens to lower the cost.
#: Over 25 starts a last digit apart, a scale stage and a background stage each
#: took 2 evaluations with it.  Without it they took 3-246 and from 2 to the
#: whole budget of 400, on the same answer (``tests/test_solver_seam.py``,
#: WP-2017 group E).
#:
#: TRF's third test, ``gtol``, is switched off.  It compares the gradient's
#: largest element with an absolute number, so it moves with the intensity's
#: units, and at the 1e-12 it had here it ended a stage only where a row sat on
#: its bound or the model was linear, on the answer ``ftol`` or this test ends
#: it at, to the bit (WP-2017 group E).
XTOL = 1e-12

#: Paths whose whole effect on the pattern is a peak's **integrated
#: intensity**: the peak keeps the position, width and mixing it had, so
#: ∂pos/∂p, ∂Γ/∂p and ∂η/∂p are identically zero and the three profile
#: partials they multiply are never read.  A stage that frees only these can
#: ask ``derivative_bases(profile_derivs=False)`` and skip building them.
#:
#: This is a claim about what a parameter *name* reaches, so it is written the
#: safe way round: an **allow**-list of the intensity-only families, with
#: everything unrecognised — a new parameter included — falling through to the
#: full bases.  Getting the inverse list wrong would cost a silently short
#: column; getting this one wrong costs only the work it was meant to save.
#: The claim is verified where it is used, in ``_peak_chain_column``.
_INTENSITY_ONLY = (
    re.compile(r"^phases\.\d+\.(scale|extinction)$"),
    # every atom parameter: x/y/z and their Wyckoff DOFs, occupancy, Biso and
    # the ADP components — all of them enter through |F|² alone
    re.compile(rf"^{BASE}\."),
    re.compile(r"^phases\.\d+\.preferred_orientation\.r$"),
    re.compile(r"^phases\.\d+\.texture\."),
    # a line weight and the polarization ratio scale the intensity of a peak
    # that is already placed.  The line's ``wavelength`` beside it is a table
    # entry since WP-1134 and is deliberately **absent** from this list: λ moves
    # every peak of its pattern (2θ = 2·asin(λ/2d)), so it needs the position,
    # width and mixing partials.  Spelled ``\.weight$`` rather than as a
    # ``lines\.\d+\.`` prefix precisely so the wavelength cannot be swept in.
    re.compile(r"^instrument\.source\.lines\.\d+\.weight$"),
    re.compile(r"^instrument\.polarization$"),
)


def _intensity_only(path: str, bkg_cols: dict[str, int]) -> bool:
    """Whether ``path`` can be refined without any peak moving or reshaping.

    Background coefficients qualify trivially — they never touch a peak at all
    — which is what lets a background-plus-scale stage skip the bases outright.
    An additive background peak (``instrument.extra_components.i.…``) qualifies
    the same way and for the same reason: it is a term *added* to the pattern,
    so ∂pos/∂p, ∂Γ/∂p and ∂η/∂p of every Bragg peak are identically zero.  It
    is spelled here rather than left to fall through because the fall-through
    is only *slow*, not wrong — a stage freeing nothing but a hump would build
    two FCJ node generations per (line, reflection) per iteration and multiply
    all three partials by zero.
    """
    return (path in bkg_cols
            or path.startswith("instrument.extra_components.")
            or any(p.match(path) for p in _INTENSITY_ONLY))


#: scipy ``least_squares`` termination codes as tokens (its docs, `status`):
#: which tolerance fired, for :attr:`LSQOutcome.termination`.
#: Its status 1 is the gradient test, which is off (:data:`XTOL`).
_TRF_TERMINATION = {-1: "invalid_input", 0: "max_nfev", 2: "ftol", 3: "xtol",
                    4: "ftol+xtol"}


class ResolvedTable(NamedTuple):
    """A Pawley solve's table correlations without the directions its Jacobian
    cannot resolve, and the esds they go with (:func:`.statistics.resolved_table`)."""

    rho: np.ndarray
    #: up to one common factor; the solver's own on a parameter an unresolved
    #: direction dominates.  A turned chart mixes columns by it.
    esd: np.ndarray


@dataclass
class LSQOutcome:
    theta: np.ndarray            # table free vector only (never the aux block)
    cost_initial: float
    cost_final: float
    n_iterations: int
    status: str  # "converged" | "max_iter" | "diverged"
    #: table columns only (guards read this); a joint fit's data rows, as a
    #: :class:`~.blocked.BlockJacobian` where :attr:`jacobian_layout` is
    #: ``"blocked"``
    jac: np.ndarray | BlockJacobian | None
    stderr_internal: np.ndarray | None
    correlation: np.ndarray | None
    #: length of the appended Pawley intensity block (its esds land on
    #: ``model.pawley.stderr``, its values in the per-phase buffers)
    n_aux: int = 0
    #: which driver produced this — "trf" (scipy, the reference) or "lm"
    solver: str = DEFAULT_SOLVER
    #: steps the bounded-LM driver held on a linear-inequality constraint (the
    #: Stephens strain cone, a width floor, a tied entry's own bounds), each
    #: solved over the box and the
    #: rows together (WP-1938 D8).  0 under TRF, which has no such vocabulary —
    #: see ``optimize/lm.py``.
    n_constraint_truncations: int = 0
    #: the same count by the label of each block the box-only step crossed
    #: (:attr:`.lm.LMOutcome.truncated_by`); empty under TRF
    truncated_by: dict[str, int] = field(default_factory=dict)
    #: the labels of the inequality blocks the answer sits on the face of
    #: (:attr:`.lm.LMOutcome.blocks_on_face`); ``None`` under TRF, which has
    #: no rows.  ``staged.pressed_blocks`` reads it beside :attr:`truncated_by`,
    #: which counts rejected trials and a stage's first solve too.
    blocks_on_face: frozenset[str] | None = None
    #: McCusker et al. (1999) §7's convergence quantity, measured over the
    #: final accepted step with both sides in external parameter units — see
    #: :func:`_final_shift_over_esd`.  ``None`` when it cannot be measured (no
    #: accepted step, or no esds), never zero.  ``refine`` copies this onto
    #: ``Statistics.max_shift_over_esd``; nothing else derives it (WP-1076).
    max_shift_over_esd: float | None = None
    #: *which* criterion ended the solve (WP-1113) — the ``status`` string
    #: above says only whether it converged, and the evaluation-count work
    #: needs the difference between "the cost stopped moving" (ftol) and "the
    #: step stopped moving" (xtol): a linear-rate tail rides exactly one of
    #: them.  TRF: scipy's status code as a token
    #: (``ftol``/``xtol``/``ftol+xtol``/``max_nfev``).
    #: LM: :attr:`~.lm.LMOutcome.termination`.  ``""`` only on the
    #: zero-parameter early return, where no criterion was ever consulted.
    termination: str = ""
    #: the shift test's own reading at the last point it read
    #: (:attr:`.lm.LMOutcome.gauss_newton_shift`, WP-2317 R6): the largest
    #: shift over its esd in the undamped step, the esd at χ²_red capped at 1
    #: and without the Bérar-Lelann factor.  It is the number the stop
    #: compared with ``shift_tol``, so it can read larger than
    #: :attr:`max_shift_over_esd`, which reads the same step where the test
    #: ended the solve against the reported esd.  ``None`` where the test did not run: no
    #: ``shift_tol``, ``solver="trf"``, or no iteration.
    shift_over_esd: float | None = None
    #: how far the step :attr:`shift_over_esd` was read on is predicted to
    #: lower χ², as a fraction of it (:attr:`.lm.LMOutcome.gauss_newton_fall`,
    #: #2721).  ``None`` where that is.
    predicted_chi2_reduction: float | None = None
    #: trial cells refused as degenerate on *either* evaluation path (see
    #: ``crystallography.lattice.DegenerateCellError``, issue #283) rather
    #: than warning about and returning NaN.  ``Cell``'s six parameters
    #: declare no bounds of their own (deliberately -- a physical bound there
    #: is a design decision for the cell-window machinery, not shipped by
    #: this change), so an underdetermined cell stage can reach a degenerate
    #: metric often, not rarely; a nonzero count is the ordinary outcome on
    #: such data, pushed back out rather than crashing -- see
    #: ``_DegenerateCellGuard`` and ``_DegenerateCellJacobianGuard`` below,
    #: which share this one counter so the field means "every degenerate
    #: probe this stage made", not "every degenerate residual call".  Both
    #: solver entry points wrap both closures, so "either path" is a claim
    #: about the package and not about one of them: a joint refinement reaches
    #: ``d_spacings`` through the same ``_make_residual``/``_jacobian_for``
    #: pairs, stacked (:func:`run_multi_least_squares`).
    #: ``LSQOutcome`` itself
    #: is an internal dataclass, never serialised; ``refine.py`` and
    #: ``joint.py`` copy this onto the (pydantic)
    #: ``StageResult.n_degenerate_cell_probes``, carried by
    #: ``SCHEMA_VERSION`` 0.19 → 0.20 (see ``schemas/common.py``).
    n_degenerate_cell_probes: int = 0
    #: decompositions this solve and its esds repeated with LAPACK's
    #: QR-iteration driver because the divide-and-conquer one did not converge
    #: (:mod:`.lapack`), copied onto ``StageResult.n_lapack_fallbacks``
    n_lapack_fallbacks: int = 0
    #: cos of the angle between the residual and each Jacobian **column**,
    #: ``gₖ / (‖J:,ₖ‖·‖r‖)`` with ``g = Jᵀr`` the gradient of ½‖r‖²; signed,
    #: in [−1, 1], **table columns only**, so it indexes like :attr:`theta`.
    #: The rows are the whole augmented system (data, background penalty and
    #: restraints alike), because the cost the driver minimised is the one
    #: whose stationarity is being read.
    #:
    #: WP-1434 is the consumer, and the quantity is chosen rather than
    #: inherited.  At an *unconstrained* stationary point the normal equations
    #: put ``Jᵀr = 0``, so every free column is orthogonal to the residual and
    #: every entry here is 0.  A column that is **not** orthogonal is being
    #: held by something other than optimality, and for a column sitting at a
    #: declared limit that something is the limit: the sign says which way the
    #: solver would still move it, and the magnitude says how hard.  Distance
    #: to the limit cannot say this, because TRF keeps its iterates strictly
    #: feasible and where a boundary solution lands is a function of when the
    #: solver stopped (issue #273).  Measured on the WP's fixtures: 1.5e−2 to
    #: 2.1e−1 over 32 genuinely-binding cases against 5.0e−10 at a free
    #: optimum, seven orders where the distance gives none.
    #:
    #: Dimensionless by construction, so it is comparable across parameters
    #: whose units are not, and it is the same definition under both drivers
    #: rather than scipy's ``optimality``, which is Coleman-Li-scaled and
    #: which the ``lm`` driver does not produce at all.  Both drivers fill it
    #: from the ``jac``/``fun`` pair they each already return (WP-1076: a
    #: declared field names its writer); ``None`` only where :attr:`jac` is,
    #: at the zero-parameter early return.  See Nocedal & Wright, *Numerical
    #: Optimization* 2nd ed. ch. 12 and 16: an active set is identified by the
    #: multiplier, never by proximity.
    #:
    #: Where an inequality row on its face reaches a column on its limit, the
    #: row's share is taken out of ``Jᵀr`` first
    #: (:attr:`.lm.LMOutcome.row_gradient`, issue #2507), so the sign says
    #: which way the *limit* holds the column there too.
    residual_cosine: np.ndarray | None = None
    #: the driver's own active set, **table columns only** (indexes like
    #: :attr:`theta`): −1 held at the lower bound, +1 at the upper, 0 neither,
    #: scipy's ``active_mask`` convention (WP-1937).  The two drivers differ in
    #: how much it can know.  ``lm`` is exact: the variable sits *on* its
    #: bound and the gradient there pushes outward, so its multiplier is
    #: positive (:attr:`.lm.LMOutcome.active_mask`).  That holds up to
    #: ``lm.BVLS_MAX_COLUMNS``; a larger system (a Pawley block) takes the
    #: projected-CG step (WP-1953), whose budgeted solve can stop short of a
    #: bound the exact one would reach.  ``trf`` reports scipy's
    #: mask, set within ``XTOL`` of a bound whatever the gradient, because its
    #: iterates stay strictly inside; a width TRF parks 7.6e-6 above its floor
    #: (WP-1929, brucite) is not in it.  ``None`` only at the zero-parameter
    #: early return.  WP-1929's at-bound flag is the reader it was built for.
    active_bounds: np.ndarray | None = None
    #: the table columns on a limit of which :attr:`active_bounds` cannot say
    #: whether it holds, :attr:`.lm.LMOutcome.active_undetermined` cut to the
    #: table (issue #2507).  ``staged.undetermined_bounds`` reads it.  ``None``
    #: under TRF, whose conjunction asks no multiplier.
    active_undetermined: np.ndarray | None = None
    #: ``repr`` of the ``LinAlgError`` the esd computation raised *after* the
    #: solve returned, or ``None`` when it did not (WP-1333, issue #225).  A
    #: failed eigensolve is not a failed fit: :attr:`theta` is the solver's
    #: answer either way, and only :attr:`stderr_internal`/:attr:`correlation`
    #: are absent — the ``float | None`` every esd downstream already is.
    #: Written by :func:`_guarded_covariance`, the one place both solver entry
    #: points reach ``covariance_estimates`` through; ``refine`` turns it into
    #: ``COVARIANCE_UNAVAILABLE`` naming the stage.
    covariance_error: str | None = None
    #: the Bérar-Lelann factor :attr:`stderr_internal` was multiplied by,
    #: measured on this solve's own last residual (WP-2002, B4).  Written by
    #: :func:`_guarded_covariance` beside the esds, so it is ``None`` exactly
    #: where :attr:`stderr_internal` is.  ``refine`` and ``multi`` divide each
    #: row's esd by it for ``RefinedParameter.stderr_uncorrected``.
    esd_inflation: float | None = None
    #: the stationary-angle test's rounds (WP-1929,
    #: :func:`stationary_angle_test`), the record ``StageResult`` copies.  A
    #: round with ``zeroed`` set names the angles whose columns this outcome's
    #: :attr:`stderr_internal` and :attr:`correlation` were computed without;
    #: :attr:`jac` keeps them.  ``None`` where no test ran: no free moment angle
    #: beside its free modulus, or no covariance computed.
    moment_angle_tests: list[MomentAngleTest] | None = None
    #: how the joint solve held its Jacobian (WP-1325): ``"dense"``, the
    #: stacked matrix every joint fit had before, or ``"blocked"``, one
    #: :class:`~.blocked.BlockJacobian` block per pattern, with its
    #: covariance by Schur complement.  :func:`run_multi_least_squares` writes
    #: it on every return, from :func:`.blocked.choose_layout`'s answer.
    #: ``None`` on the single-pattern path, which has one layout and no
    #: choice to report.
    jacobian_layout: str | None = None
    #: a joint fit's :attr:`jac` with the background-penalty and restraint rows
    #: kept, which its covariance holds and :attr:`jac` drops; the correlation
    #: cut reads it through :func:`covariance_jacobian`, and the soft modes as
    #: it is.  ``None`` on the single-pattern path, whose
    #: :attr:`jac` has every row.
    jac_all_rows: np.ndarray | BlockJacobian | None = None
    #: why the solve stopped on a non-finite model, or ``None`` when it did
    #: not (WP-2048).  Written by both solver entry points, at the two places
    #: a driver would otherwise raise: a residual that is not finite at the
    #: start, and a Jacobian that is not finite at a point the driver
    #: accepted.  Such an outcome hands back the solve's **start**
    #: (:attr:`theta`, :attr:`cost_final` equal to :attr:`cost_initial`), with
    #: ``status="diverged"``, no Jacobian and no esds; ``refine`` and
    #: ``multi`` end the stage there and say so in ``STAGE_NOT_FINITE``.
    non_finite: NonFiniteStop | None = None
    #: the covariance solve's discarded directions (WP-2219):
    #: :func:`.statistics.discarded_directions` on the matrix the covariance
    #: cut, the Pawley intensity block included, as ``(n, touched)`` with
    #: ``touched`` indexing that matrix's columns (table columns first, so an
    #: index past ``len(theta)`` is an intensity).  Every touched column's esd
    #: is ``inf`` in :attr:`stderr_internal` and on ``model.pawley.stderr``,
    #: the absent one.  Written by :func:`_guarded_covariance`'s callers;
    #: ``None`` where no covariance was computed, or where a chart matrix
    #: moved the columns (:func:`rechart_outcome`), and the guard then reads
    #: :attr:`jac` itself.
    discarded: tuple[int, np.ndarray] | None = None
    #: the same solve's :class:`~.statistics.DiscardedSubspace` over the table
    #: columns (WP-2230), so a tie or a derived number on touched columns can
    #: keep the esd the data determine (:func:`.statistics.estimable`).
    #: Written beside :attr:`discarded`; ``None`` where nothing was touched,
    #: where no covariance was computed, or where a chart matrix moved the
    #: columns, and every consumer then marks such a number absent as before.
    discarded_subspace: DiscardedSubspace | None = None
    #: the moves of the table columns that change no peak width
    #: (:func:`rietx.refine.width_flat_basis`), whose parameters have no esd
    #: (#2715).  :attr:`discarded` counts them; a reader that takes that test
    #: again on :attr:`jac` passes them on.  ``None`` where there is none, or
    #: no covariance.
    flat_basis: np.ndarray | None = None
    #: the S esds the strain tangent's floor moves (WP-2317 R11):
    #: :func:`_face_esd_ratios` at the answer, keyed by free path.  Each
    #: value is a Stephens column's esd with the floor lowered tenfold over
    #: its esd as computed, kept only where the two differ by more than
    #: :data:`_FACE_TEST_MOVE`.  Where :func:`floor_sets_esd` says the floor
    #: sets the esd, it is ``inf`` in :attr:`stderr_internal`, the absent
    #: one; the rest keep theirs.  ``{}`` where the test ran and moved no
    #: esd, or found no reflection reading the floor.  ``None`` where it did
    #: not run: no free column reaches a Stephens block, no covariance was
    #: computed, or the lowered Jacobian or its covariance failed.  A joint
    #: solve's paths are the joint columns'.  ``refine`` and ``joint`` turn
    #: it into ``STEPHENS_ESD_UNAVAILABLE`` and
    #: ``STEPHENS_ESD_FACE_DEPENDENT``.
    face_esd_ratios: dict[str, float] | None = None
    #: a Pawley solve's table correlations with every direction its Jacobian
    #: cannot resolve taken out:
    #: :func:`.statistics.resolved_correlation` on the whole matrix, the
    #: intensity block included, which only the solve holds
    #: (:func:`_pawley_resolved`).  ``None`` on any other solve, where the
    #: reader does the same off :attr:`jac` (``staged.answer_correlation``), and
    #: where no covariance was computed.
    resolved: ResolvedTable | None = None
    #: the esd of the background curve at each fitted channel from the data
    #: rows alone (WP-2368, :mod:`.background_band`), ``inf`` at a channel a
    #: direction the data do not fix reaches.  Pawley solves only.  ``None``
    #: where no covariance was computed, no free column reaches the
    #: background, or the eigensolve failed.  Written by
    #: :func:`run_least_squares` alone; ``refine`` copies the answer stage's
    #: onto ``RefinementResult.y_background_esd``.
    background_esd: np.ndarray | None = None
    #: the box this solve held, ``(lo, hi)`` over the **table columns only**
    #: (indexes like :attr:`theta`), as :meth:`~rietx.params.vector.
    #: ParameterTable.bounds` gave it when the solve started.  Two of that
    #: box's limits depend on the value (the strain and size caps, armed only
    #: on a term that has reached them), and committing the answer moves the
    #: value, so asked again afterwards the table can answer for another box
    #: than the one the solver stopped on
    #: (WP-2018 C3a, Q13).  ``staged.solved_bounds`` reads it.  A column a
    #: chart change moved after the solve (:func:`rechart_outcome`) carries
    #: ``nan`` there, read as "not recorded", since the solve's limit is in
    #: the old chart.  ``None`` where no solve ran: the zero-parameter
    #: return and a stop on a non-finite model.
    bounds: tuple[np.ndarray, np.ndarray] | None = None
    #: the inequality rows that hold the answer (WP-2018 Q4), by block label:
    #: a boolean mask over the **table columns** (indexes like :attr:`theta`)
    #: of the columns those rows reach, :attr:`.lm.LMOutcome.active_rows`
    #: cut to the table.  ``{}`` where no row holds it; ``None`` where that
    #: was not measured: under TRF, which has no rows, and where the
    #: multiplier solve did not finish.  ``staged.row_findings`` reads it.
    active_rows: dict[str, np.ndarray] | None = None


@dataclass(frozen=True)
class NonFiniteStop:
    """Where a solve met a model that is not finite (WP-2048).

    ``kind`` is ``"residual"`` when the residual at the solve's start holds a
    NaN or an infinity, and ``"jacobian"`` when the Jacobian does at a point
    the driver had accepted, whose residual was finite.  ``columns`` names
    the Jacobian's non-finite columns, and is empty for a residual stop.
    ``free`` is every free path of the solve, in column order.

    A trial step into a non-finite residual is no stop: both drivers reject
    it and shorten the step (scipy's TRF by its own test, the LM driver
    because ``S = nan`` never compares lower).  The two kinds here are the
    points at which neither driver has a step left to shorten.
    """

    kind: str
    columns: tuple[str, ...]
    free: tuple[str, ...]


class _NonFiniteJacobian(Exception):
    """Raised by :class:`_FiniteJacobianGuard` through a driver, and caught by
    the solver entry point that installed the guard; never seen outside."""

    def __init__(self, columns: np.ndarray):
        super().__init__("the Jacobian is not finite")
        self.columns = columns


def _non_finite_columns(j) -> np.ndarray:
    """The column indices of ``j`` holding a NaN or an infinity, dense or
    :class:`~.blocked.BlockJacobian`.  A column sum is NaN or infinite
    whenever the column holds one, so a finite sum clears the column without
    the full-size boolean mask; only a non-finite sum (possibly a finite
    column that overflowed) is checked entry by entry."""
    def bad_of(m: np.ndarray) -> np.ndarray:
        bad = ~np.isfinite(m.sum(axis=0))
        if bad.any():
            bad[bad] = ~np.isfinite(m[:, bad]).all(axis=0)
        return bad

    if isinstance(j, BlockJacobian):
        bad = np.zeros(j.n_cols, dtype=bool)
        for block, cols in zip(j.blocks, j.col_maps, strict=True):
            bad[cols] |= bad_of(block)
        return np.flatnonzero(bad)
    return np.flatnonzero(bad_of(np.asarray(j)))


class _FiniteJacobianGuard:
    """Stops a solve at the first Jacobian that is not finite (WP-2048).

    Both drivers ask for the Jacobian only at a point they have accepted, so
    the residual there was finite and the trust region has no smaller step to
    try.  scipy's TRF raised ``ValueError`` from its SVD on such a matrix, and
    the LM driver would form NaN normal equations.  This guard raises
    :class:`_NonFiniteJacobian` instead, which the entry point turns into an
    outcome carrying :class:`NonFiniteStop`.  Outermost of the Jacobian
    wrappers, so a degenerate-cell fallback is checked like any other matrix.
    """

    def __init__(self, inner):
        self._inner = inner
        # ``inspect.unwrap`` reaches the guard below, as it reaches the
        # residual guard under the TRF event wrapper
        self.__wrapped__ = inner

    def __call__(self, theta: np.ndarray):
        j = self._inner(theta)
        bad = _non_finite_columns(j)
        if bad.size:
            raise _NonFiniteJacobian(bad)
        return j


def _non_finite_outcome(kind: str, columns, free_paths, x0: np.ndarray,
                        n_table: int, cost0: float, solver: str,
                        cell_guard, lapack_start: int,
                        jacobian_layout: str | None = None) -> LSQOutcome:
    """The outcome of a solve stopped on a non-finite model: its own start,
    named as such (:attr:`LSQOutcome.non_finite`)."""
    free = tuple(free_paths)
    names = tuple(free[c] if c < len(free) else f"aux.{c - len(free)}"
                  for c in np.asarray(columns, dtype=int))
    return LSQOutcome(np.array(x0[:n_table], dtype=np.float64), cost0, cost0,
                      cell_guard.n_calls, "diverged", None, None, None, solver=solver,
                      termination=f"non_finite_{kind}",
                      n_degenerate_cell_probes=cell_guard.n_degenerate,
                      n_lapack_fallbacks=lapack.retries() - lapack_start,
                      jacobian_layout=jacobian_layout,
                      non_finite=NonFiniteStop(kind, names, free))


def stationary_columns(outcome: LSQOutcome, free_paths: list[str]) -> list[int]:
    """The columns of ``outcome`` its covariance was computed without.

    Read off the record (:attr:`LSQOutcome.moment_angle_tests`) and indexed in
    ``free_paths``, the order ``outcome.jac`` is in.  A reader of the Jacobian
    that has to describe the same matrix the covariance inverted, such as the
    discarded-direction guard or a phase's significance, zeroes these.
    """
    tests = getattr(outcome, "moment_angle_tests", None) or []
    zeroed = [p for t in tests if t.zeroed for p in t.paths]
    index = {p: i for i, p in enumerate(free_paths)}
    return [index[p] for p in zeroed if p in index]


def covariance_jacobian(outcome: LSQOutcome, free_paths: list[str]):
    """The table columns as the covariance saw them: every row, a joint fit's
    penalty and restraint rows included (:attr:`LSQOutcome.jac_all_rows`), with
    :func:`stationary_columns` zeroed.  ``None`` where the outcome has no
    Jacobian.  A history step's stand-in outcome
    (:class:`~.step_covariance.StepCovariance`) has no such field: its
    Jacobian is all of its rows."""
    all_rows = getattr(outcome, "jac_all_rows", None)
    jac = outcome.jac if all_rows is None else all_rows
    if jac is None:
        return None
    return _without_columns(jac, stationary_columns(outcome, free_paths))


def rechart_outcome(outcome: LSQOutcome, theta: np.ndarray,
                    signs: np.ndarray | None,
                    free_paths: list[str] | None = None) -> LSQOutcome:
    """``outcome`` restated in the chart the table committed it in.

    ``theta`` is the committed table's ``x0()``; ``signs`` is what
    ``ParameterTable.commit`` returned.  ``None`` (nothing moved) returns
    ``outcome``.  ``free_paths`` names the columns, so that each
    :attr:`LSQOutcome.moment_angle_tests` round's ``stationary_at`` moves with
    its angle (:func:`_rechart_stationary`).  Two shapes:

    * a vector of ±1 per free column (#604): a moment block moved into its
      principal chart, the same moment in different numbers.  A Jacobian
      column and a residual cosine take the sign, a correlation takes it on
      both sides, and an esd takes none, which is why a canonicalisation can
      move no esd.
    * the square matrix T = ∂θ_old/∂θ_new (WP-1805): a rigid body's rotation
      composed into its anchor, R₀ ← Exp(δω)·R₀ and δω ← 0.  The Jacobian
      follows the chain rule, J_new = J_old·T; the covariance transforms as
      T⁻¹·Cov·T⁻ᵀ, which moves the rotation columns' esds and correlations to
      what a solve started at δω = 0 on the committed values measures; a
      residual cosine is re-read off the new columns (``‖r‖`` cancels, so the
      old cosines and column norms suffice).  Columns T leaves alone keep
      their numbers bit for bit.  A column whose esd is not finite (one that
      measured nothing) cannot be carried through T⁻¹, so the block holding
      it keeps its old esds and correlations.
    """
    if signs is None:
        return outcome
    s = np.asarray(signs, dtype=np.float64)
    tests = _rechart_stationary(outcome, theta,
                                np.diag(s) if s.ndim == 2 else s, free_paths)
    box = _rechart_bounds(outcome, theta, s)
    if s.ndim == 2:
        # a discarded direction mixes under T, so the guard re-reads the
        # new Jacobian; the esds it marked stay absent (the block rule above).
        # T moves a body's columns and no width's, so ``flat_basis`` stands
        return replace(_rechart_matrix(outcome, theta, s),
                       moment_angle_tests=tests, discarded=None,
                       discarded_subspace=None,
                       resolved=_rechart_resolved(outcome, theta, s), bounds=box)

    def padded(n: int) -> np.ndarray:
        # a Pawley block rides after the table columns and never moves
        return np.concatenate([s, np.ones(n - len(s))]) if n > len(s) else s[:n]

    def signed(jac):
        if isinstance(jac, BlockJacobian):
            return jac.scaled_columns(padded(jac.shape[1]))
        return None if jac is None else np.asarray(jac) * padded(np.shape(jac)[1])

    corr = outcome.correlation
    if corr is not None:
        p = padded(np.shape(corr)[0])
        corr = np.asarray(corr) * np.outer(p, p)
    resolved = outcome.resolved
    if resolved is not None:
        p = padded(len(resolved.rho))
        resolved = resolved._replace(rho=np.asarray(resolved.rho) * np.outer(p, p))
    cosine = outcome.residual_cosine
    if cosine is not None:
        cosine = np.asarray(cosine) * padded(len(cosine))
    subspace = outcome.discarded_subspace
    if subspace is not None:
        # a basis row is a column's loading, and takes its sign as a
        # Jacobian column does; an esd takes none
        subspace = subspace.signed(padded(len(subspace.stderr)))
    flat = outcome.flat_basis
    if flat is not None:
        flat = flat * padded(len(flat))[:, None]
    return replace(outcome, theta=np.asarray(theta, dtype=np.float64),
                   flat_basis=flat,
                   jac=signed(outcome.jac),
                   jac_all_rows=signed(outcome.jac_all_rows),
                   correlation=corr, residual_cosine=cosine,
                   resolved=resolved,
                   moment_angle_tests=tests, discarded_subspace=subspace,
                   bounds=box)


def _rechart_bounds(outcome: LSQOutcome, theta: np.ndarray, s: np.ndarray
                    ) -> tuple[np.ndarray, np.ndarray] | None:
    """:attr:`LSQOutcome.bounds` for the committed chart: ``nan`` on every
    column the chart change moved, kept bit for bit on the rest.

    A column moved when its sign flipped, when T mixes it with another
    (``s`` a matrix whose column is not the unit vector), or when the commit
    changed its number (a torsion's translation, an angle the principal chart
    rewrote) by more than 1e-9 of its size, which a commit's own round trip
    through the column's value scale stays far under.  A limit the solve held there is in the chart it left, which no later
    reader can test the committed value against.
    """
    if outcome.bounds is None:
        return None
    lo, hi = (np.array(b, dtype=np.float64) for b in outcome.bounds)
    new = np.asarray(theta, dtype=np.float64)
    old = np.asarray(outcome.theta, dtype=np.float64)
    if len(lo) != len(new) or len(old) != len(new):
        return None
    if s.ndim == 2:
        unit = np.eye(len(new))
        moved = ~np.all(s == unit, axis=0) | ~np.all(s == unit, axis=1)
    else:
        moved = s != 1.0
    moved |= np.abs(new - old) > 1e-9 * np.maximum(1.0, np.abs(old))
    lo[moved] = np.nan
    hi[moved] = np.nan
    return lo, hi


def _rechart_stationary(outcome: LSQOutcome, theta: np.ndarray,
                        slope: np.ndarray, free_paths: list[str] | None
                        ) -> list[MomentAngleTest] | None:
    """``outcome.moment_angle_tests`` with ``stationary_at`` in the new chart.

    A chart move is affine per angle with slope ±1 (a whole turn, or a
    reflection that negates and shifts), so a point ``d`` from the old value
    lands ``slope·d`` from the new one.  Unchanged without ``free_paths``.
    """
    tests = outcome.moment_angle_tests
    if not tests or free_paths is None:
        return tests
    index = {p: i for i, p in enumerate(free_paths)}
    old = np.asarray(outcome.theta, dtype=np.float64)
    new = np.asarray(theta, dtype=np.float64)

    def moved(p: str, v: float) -> float:
        i = index.get(p)
        if i is None or i >= len(slope):
            return v
        return float(new[i] + slope[i] * (v - old[i]))

    return [t.model_copy(update={"stationary_at": {
        p: moved(p, v) for p, v in t.stationary_at.items()}}) for t in tests]


def _rechart_matrix(outcome: LSQOutcome, theta: np.ndarray,
                    t: np.ndarray) -> LSQOutcome:
    """:func:`rechart_outcome` for a square chart matrix ``t`` (its docstring)."""
    def padded(n: int) -> np.ndarray:
        # a Pawley block rides after the table columns and never moves
        if n <= len(t):
            return t[:n, :n]
        out = np.eye(n)
        out[:len(t), :len(t)] = t
        return out

    # a column is touched wherever T differs from a signed identity: an
    # off-diagonal entry, or a diagonal one that is not ±1 (a rotation DOF
    # held beside a turn about its neighbour's axis scales its own column,
    # with nothing off the diagonal; #801)
    off = np.abs(t - np.diag(np.sign(np.diag(t))))
    touched = np.flatnonzero(off.sum(axis=0) + off.sum(axis=1) > 0.0)
    def moved(j):
        if isinstance(j, BlockJacobian):
            return j.matmul_chart(padded(j.shape[1]))
        return None if j is None else np.asarray(j) @ padded(np.shape(j)[1])

    jac_old = outcome.jac
    jac = moved(jac_old)
    stderr, corr = outcome.stderr_internal, outcome.correlation
    if stderr is not None:
        se = np.asarray(stderr, dtype=np.float64)
        tm = padded(len(se))
        if np.all(np.isfinite(se[touched])):
            c = np.eye(len(se)) if corr is None else np.asarray(corr, dtype=np.float64)
            with np.errstate(invalid="ignore"):   # an unmeasured column's inf esd
                cov = c * np.outer(se, se)
            cov = np.where(np.isfinite(cov), cov, 0.0)
            tinv = np.linalg.inv(tm)
            new = tinv @ cov @ tinv.T
            se_new = se.copy()
            se_new[touched] = np.sqrt(np.diag(new)[touched])
            if corr is not None:
                with np.errstate(invalid="ignore", divide="ignore"):
                    c_new = new / np.outer(se_new, se_new)
                # only the touched rows and columns move; every other entry is
                # the old correlation, bit for bit (a diagonal flip is a sign)
                d = np.sign(np.diag(tm))
                keep = np.ones(len(se), dtype=bool)
                keep[touched] = False
                c_flip = c * np.outer(d, d)
                corr = np.where(np.outer(keep, keep), c_flip, c_new)
            stderr = se_new
        elif corr is not None:
            # a correlation takes only the sign of a diagonal scale
            d = np.sign(np.diag(tm))
            corr = np.asarray(corr) * np.outer(d, d)
    cosine = outcome.residual_cosine
    if cosine is not None:
        cos = np.asarray(cosine, dtype=np.float64)
        if jac_old is None:
            cos = cos * np.sign(np.diag(padded(len(cos))))  # a cosine is scale-free
        else:
            tm = padded(len(cos))
            if isinstance(jac_old, BlockJacobian):
                norm_old = np.sqrt(jac_old.column_sumsq())
                norm_new = np.sqrt(jac.column_sumsq())
            else:
                norm_old = np.linalg.norm(np.asarray(jac_old), axis=0)
                norm_new = np.linalg.norm(jac, axis=0)
            g = (cos * norm_old) @ tm          # ∝ J_newᵀ r; ‖r‖ cancels
            with np.errstate(invalid="ignore", divide="ignore"):
                cos = np.where(norm_new > 0.0, g / norm_new, 0.0)
        cosine = cos
    return replace(outcome, theta=np.asarray(theta, dtype=np.float64), jac=jac,
                   jac_all_rows=moved(outcome.jac_all_rows),
                   stderr_internal=stderr, correlation=corr, residual_cosine=cosine)


def _rechart_resolved(outcome: LSQOutcome, theta: np.ndarray,
                      t: np.ndarray) -> ResolvedTable | None:
    """:attr:`LSQOutcome.resolved` for a square chart matrix ``t``.

    The Jacobian a Pawley solve resolved is not on the outcome, so its answer
    moves as the solver's correlations do (:func:`_rechart_matrix`), on the esds
    that go with it.  On the solver's own, a turned ρ moved 6e-5 with the
    rounding of the unresolved direction.  A new column is a mixture of the old
    ones T⁻¹ joins, so it has no ρ against a column any of them has none against."""
    if outcome.resolved is None:
        return None
    rho = np.asarray(outcome.resolved.rho, dtype=np.float64)
    lost = np.isnan(rho)
    turned = _rechart_matrix(
        replace(outcome, correlation=np.where(lost, 0.0, rho),
                stderr_internal=outcome.resolved.esd, jac=None,
                jac_all_rows=None, residual_cosine=None), theta, t)
    moved = np.array(turned.correlation)
    joins = (np.linalg.inv(t) != 0.0).astype(np.float64)
    gone = joins @ lost @ joins.T > 0.0
    np.fill_diagonal(gone, False)
    moved[gone] = np.nan
    return ResolvedTable(moved, turned.stderr_internal)


#: Whether :func:`_guarded_covariance` eigensolves its matrix once for the
#: covariance and the discard test together (WP-2315).  Off only for probes
#: comparing against the two-solve path, as ``bccg._PRECONDITION_DENSE`` is.
_SHARE_EIGEN = True


def _group_sum_stderr(pb, cols: np.ndarray, stderr_full: np.ndarray,
                      corr_full: np.ndarray, subspace: DiscardedSubspace | None
                      ) -> list[float | None]:
    """The esd of each overlapped group's summed intensity (#1852).

    ``RefinementResult.overlap_groups`` carries a group's sum, and its
    members are anticorrelated, so √Σσᵢ² overstates the sum's esd: 24× on
    #1852's (0 1 2)/(1 0 2) pair, where ρ = −0.998.  The sum is gᵀCg with g
    the group's indicator, read off the covariance the solve formed before
    the intensity block of it is dropped.  On an exact overlap the split is a
    discarded direction and each member's esd is ``inf``, yet the sum is
    estimable and the pseudo-inverse gives its variance (Searle 1971,
    *Linear Models*, p. 169), so the members' own pseudo-inverse esds
    (:attr:`~.statistics.DiscardedSubspace.stderr`) build C and
    :func:`~.statistics.estimable` asks whether the data determine the sum.
    ``None`` where they do not, where a member column has no gradient, or
    where gᵀCg is not positive, which rounding can leave on a pair at ρ ≈ −1
    with no direction discarded: an esd is marked absent, never clamped.
    ``cols`` maps the block's columns to the solve's, in
    :meth:`~rietx.model.forward.PawleyBlock.overlap_groups` order.
    """
    from .statistics import estimable

    sd = np.asarray(subspace.stderr if subspace is not None else stderr_full,
                    dtype=np.float64)
    out: list[float | None] = []
    for members, _own in pb.overlap_groups():
        idx = np.asarray(cols)[members]
        s = sd[idx]
        if not np.all(np.isfinite(s)):
            out.append(None)
            continue
        cov = s[:, None] * np.asarray(corr_full)[np.ix_(idx, idx)] * s[None, :]
        g = np.ones((1, len(idx)))
        if subspace is not None and not estimable(
                g, cov, np.asarray(subspace.lost)[idx])[0]:
            out.append(None)
            continue
        var = float(cov.sum())
        out.append(float(np.sqrt(var)) if var > 0.0 else None)
    return out


def _shared_eigen(jac):
    """:func:`~.statistics.equilibrated_eigen` of a Pawley solve's ``jac`` for
    :func:`_guarded_covariance` and :func:`_pawley_resolved` to share, or
    ``None`` where it fails: the covariance then takes its own and reports the
    failure."""
    from .statistics import equilibrated_eigen

    try:
        return equilibrated_eigen(jac) if _SHARE_EIGEN else None
    except np.linalg.LinAlgError:
        return None


def _pawley_resolved(jac, corr_full: np.ndarray, stderr_full: np.ndarray,
                     n_table: int, *, eigen=None, col_maps=None) -> ResolvedTable:
    """:attr:`LSQOutcome.resolved`: the ``n_table`` parameters' correlations
    read against the whole Pawley matrix ``jac``, the one the covariance cut.

    Called only where the covariance formed, so an eigensolver failure here
    stays loud, :func:`_guarded_covariance`'s rule for its discard test: a
    ``None`` would hand the reader the solver's unresolved matrix unmarked."""
    from .statistics import resolved_table

    rho, unresolved, esd = resolved_table(corr_full[:n_table, :n_table], jac,
                                          col_maps, eigen)
    own = stderr_full[:n_table]
    return ResolvedTable(rho, own if esd is None else np.where(unresolved, own, esd))


def _guarded_covariance(jac, fun, n_free: int, n_data: int, *,
                        row_weight: np.ndarray | None = None, eigen=None,
                        flat: np.ndarray | None = None
                        ) -> tuple[np.ndarray | None, np.ndarray | None,
                                   float | None, str | None,
                                   tuple[int, np.ndarray] | None,
                                   DiscardedSubspace | None]:
    """:func:`covariance_estimates`, with an eigensolver failure made absent.

    Returns ``(stderr, corr, factor, None, discards, subspace)``, ``factor``
    the Bérar-Lelann factor ``stderr`` carries (:func:`_covariance_and_inflation`),
    or ``(None, None, None, repr(exc), None, None)`` when
    ``np.linalg.LinAlgError`` escapes the pseudo-inverse.  Issue #225 met it
    at a converged fit, pattern 78 of a 182-pattern chain, as ``Eigenvalues
    did not converge`` out of ``eigh``, and the raise discarded the answer the
    solver had already returned.  **The mechanism is not asserted here**: the
    reporter could not reduce it to a data-free case, and ill-conditioned
    synthetic Jacobians (columns at 1e-90 to 1e-200) pass through
    :func:`~.statistics.normal_covariance` without raising.  Only
    ``LinAlgError`` is caught, which is the one type an eigensolve reports
    non-convergence with; anything else is a defect and stays loud.

    **A column a discarded direction touches gets an esd of** ``inf``, the
    absent one (WP-2219).  The pseudo-inverse reports such a column's spread
    along the directions the data did measure, at least √2 short and by a
    factor nothing bounds: 140 esd between two starts of one LaB6 fit
    (WP-2028).  A parameter that is not estimable has no standard error
    (Searle 1971, *Linear Models*, p. 169), so the column joins the
    gradient-free ones, and every consumer that marks those
    (:meth:`~rietx.params.vector.ParameterTable.unmeasured_rows`) marks it
    too.  The test is :func:`.statistics.discarded_directions` on this very
    matrix, the Pawley intensity block included, and its answer is returned
    as ``discards`` for the guard that names the parameters.  The
    correlations stay the pseudo-inverse's.  The marking happens here and
    not in :func:`covariance_estimates`, which the support test calls on a
    sub-matrix to ask a different question (``refine._scale_significance``).

    **What the marking hides comes back beside it** (WP-2230): a
    :class:`~.statistics.DiscardedSubspace` holding the pseudo-inverse's own
    esds and the discarded basis in the reported covariance's units, so a
    derived number built on touched columns can ask
    :func:`~.statistics.estimable` whether the data determine *it*.
    ``None`` where nothing was touched.
    Returns ``(stderr, corr, factor, error, discards, subspace)``.

    ``eigen`` is :func:`_shared_eigen`'s of this ``jac``, where the caller has it.
    ``flat`` is the solve's :attr:`LSQOutcome.flat_basis` over every column:
    the discard test counts those directions, and the inversion is as it is
    without them.
    """
    from .statistics import discarded_directions, equilibrated_eigen

    try:
        # one eigensolve for both readers (WP-2315): the covariance inverts
        # it and the discard test reads the cut off it, as each did off its own
        if eigen is None and _SHARE_EIGEN:
            eigen = equilibrated_eigen(jac)
        stderr, corr, factor = _covariance_and_inflation(jac, fun, n_free,
                                                         n_data=n_data,
                                                         eigen=eigen,
                                                         row_weight=row_weight)
    except np.linalg.LinAlgError as exc:
        return None, None, None, repr(exc), None, None
    # outside the guard: where the covariance did form, a failure of the
    # discard test stays loud, as it was in ``check_guards`` before WP-2219
    n_gone, touched, basis = discarded_directions(jac, basis=True, eigen=eigen,
                                                  flat=flat)
    discards = (n_gone, touched)
    subspace = None
    if len(touched):
        stderr = np.array(stderr, dtype=np.float64)
        data = fun if n_data is None else fun[:n_data]
        # the χ²_red and factor the esds carry, so ‖lostᵀc‖² and cᵀ·Cov·c
        # are in one unit (``normal_factors``' own Σr²/(N−P))
        chi2_red = float(data @ data) / max(len(data) - n_free, 1)
        subspace = DiscardedSubspace(basis * (factor * np.sqrt(chi2_red)),
                                     stderr.copy())
        stderr[touched] = np.inf
    return stderr, corr, factor, None, discards, subspace


def _residual_cosine(jac, fun, rows=None) -> np.ndarray | None:
    """``gₖ / (‖J:,ₖ‖·‖r‖)`` per column — see :attr:`LSQOutcome.residual_cosine`.
    ``rows`` is the inequality rows' share of g, taken out of it.

    A zero column, or a residual that has reached exactly zero, leaves its
    entry at 0.0 rather than dividing: there is no angle to report, and 0 is
    the value that reads as "this column is not being held".
    """
    if jac is None:
        return None
    from .statistics import column_norms

    f = np.asarray(fun)
    if isinstance(jac, BlockJacobian):
        # per block, for a joint fit kept in blocks (WP-1325)
        denom = column_norms(jac) * np.linalg.norm(f)
        g = jac.rmatvec(f)
        return np.divide(g if rows is None else g - rows, denom,
                         out=np.zeros(jac.shape[1]), where=denom > 0)
    j = np.asarray(jac)
    # a column of 1e-170 squares to zero and would read as "not held" (WP-1463)
    denom = column_norms(j) * np.linalg.norm(f)
    g = j.T @ f
    return np.divide(g if rows is None else g - rows, denom,
                     out=np.zeros(j.shape[1]), where=denom > 0)


#: The confidence level of the stationary-angle test (WP-1929).  A set of
#: moment angles sits at a direction the pattern is even about (the symmetry
#: fixes it, or the powder average cannot tell it from its mirror image) when Δχ² to that
#: direction, the other columns refitted, is within this point of the χ̄²
#: mixture for that many one-sided directions
#: (:func:`~.statistics.chi_bar_squared_quantile`).  The pattern is even in
#: each angle there, so "on the direction" is the boundary δ² = 0 of the
#: parameter space.  For one angle the statistic is Self & Liang's
#: ½χ²₀ + ½χ²₁ (Self, S. G. & Liang, K.-Y., 1987, *J. Am. Statist. Assoc.*
#: **82**, 605), and for several it is the χ̄² family (Shapiro, A., 1985,
#: *Biometrika* **72**, 133).  The value is
#: ``schemas.interval.PARAMETER_INTERVAL_LEVEL``'s, the level a profile
#: interval on a bound is cut at.
STATIONARY_ANGLE_LEVEL = 0.95

#: Central-difference step, in radians, for the test's angle columns and their
#: second derivatives.  ``refine._flat_rotation_axis`` takes the same step on
#: the same quantity, an angle of order one.
STATIONARY_ANGLE_STEP = 1e-4

#: Joint Gauss-Newton iterations the test spends on one round at most.  It
#: also stops at the first iteration that does not reduce the largest column.
#: On the two-site Pnma set (macOS arm64) the step reaches the floor in two or
#: three iterations from every stop, and stops improving after one beside a
#: determined angle.
STATIONARY_ANGLE_MAX_ITER = 8


@dataclass
class _StationaryPoint:
    """Where :func:`_joint_newton` drove a set of angles, and what it read."""

    theta: np.ndarray            # the best iterate, the whole of x
    ratios: np.ndarray           # each angle column over its modulus column
    reached: bool                # every ratio at or under the floor
    resid: np.ndarray            # the data residual at ``theta``
    curvature_stop: np.ndarray | None   # ∂²r/∂α_a∂α_b at the stop, (n, k, k)
    curvature_diag: np.ndarray   # ∂²r/∂α_a² at ``theta``, (n, k)


def _column_entries(tables: list[ParameterTable], col_maps: list[np.ndarray],
                   n_cols: int) -> list[dict[tuple[int, str], float]]:
    """Per column of θ, every entry it moves: ``{(table, path): coefficient}``.

    :meth:`~rietx.params.vector.ParameterTable.column_reach` composed over a
    joint fit's tables, keyed by table because two patterns' copies of one
    path are two entries.  ``col_maps[h]`` sends table ``h``'s free columns
    to θ's, as ``MultiParameterTable.col_map`` does; a single fit passes its
    one table and ``arange``.  The pattern is ``column_reach``'s and the
    coefficient is read off C, ``_column_identities``' split (#801), so a
    derived row carries 0.0.  A column no table owns (a Pawley intensity)
    reaches nothing.
    """
    out: list[dict[tuple[int, str], float]] = [{} for _ in range(n_cols)]
    for h, (table, cmap) in enumerate(zip(tables, col_maps, strict=True)):
        coef = table.constraint_block()[0].tocsc()
        for (c, reached), k in zip(enumerate(table.column_reach().values()), cmap,
                                   strict=True):
            for p in reached:
                out[int(k)][h, p] = float(coef[table._paths[p], c])
    return out


def _moment_angle_columns(entries: list[dict[tuple[int, str], float]]
                          ) -> list[tuple[int, list[int], float | None]]:
    """``(angle column, modulus columns, period)`` for every free moment angle.

    Read off what each column **moves** (:func:`_column_entries`), never off its
    name, the flatness rule of WP-1342: a caller's ``vars.X`` driving two
    sites' azimuths is a column whose name matches nothing.  A column is an
    angle when every model path it moves is a moment angle, all and never any,
    since one non-angle path breaks the evenness the test rests on.  A
    variable is dropped before that test (``is_variable_path``).  The modulus
    columns are every column moving the ``dof0`` of a site the angle moves.
    One of those sites without a modulus column leaves the angle without a
    reference for the floor, so it is no candidate and keeps its column.

    ``period`` is 2π over the coefficient C gives the angles, when they share
    one magnitude, so a Newton step landing on another image is read back to
    the nearest one.  ``None`` where they do not, or a derived row carries no
    coefficient, and the distance is then read as it lands.
    """
    def site(path: str) -> str:
        return path.rsplit(".dof", 1)[0]

    moduli: dict[tuple[int, str], list[int]] = {}
    for c, reached in enumerate(entries):
        for h, p in reached:
            if MOMENT_DOF_PATH.match(p) and p.endswith(".dof0"):
                moduli.setdefault((h, site(p)), []).append(c)
    out = []
    for c, reached in enumerate(entries):
        moved = {k: v for k, v in reached.items() if not is_variable_path(k[1])}
        if not moved or not all(MOMENT_DOF_PATH.match(p) and not p.endswith(".dof0")
                                for _, p in moved):
            continue
        sites = {(h, site(p)) for h, p in moved}
        if not all(s in moduli for s in sites):
            continue
        scale = {abs(v) for v in moved.values()}
        period = (2.0 * math.pi / scale.pop()
                  if len(scale) == 1 and 0.0 not in scale else None)
        out.append((c, sorted({j for s in sites for j in moduli[s]}), period))
    return out


def _joint_newton(resid, x: np.ndarray, r_stop: np.ndarray, idx: list[int],
                  modulus_norms: np.ndarray, block=None) -> _StationaryPoint:
    """Move the angles ``idx`` together until their columns vanish.

    Gauss-Newton on the stacked columns C(α) = ∂r/∂α, every other entry of
    ``x`` fixed: δα = −lstsq(∂C/∂α, C).  Iterated, because one step leaves an
    error of order δ³, and joint, because two sites' angle columns are coupled
    (WP-1929's deferred measurement).  The best iterate is kept, by its
    largest column over its modulus column.

    ``block(th)``, where given, returns C and ∂C/∂α = ∂²r/∂α∂α analytically
    (:func:`_analytic_angle_block`, WP-2068), and an iteration then costs one
    residual evaluation.  Without it both come from central differences at
    :data:`STATIONARY_ANGLE_STEP`, 2k² + 1 residual evaluations an iteration
    for k angles, the k columns reusing the diagonal second differences'
    points.
    """
    from .statistics import column_norms

    h = STATIONARY_ANGLE_STEP
    k = len(idx)

    def fd_columns(th: np.ndarray):
        plus, minus = [], []
        for i in idx:
            tp, tm = th.copy(), th.copy()
            tp[i] += h
            tm[i] -= h
            plus.append(resid(tp))
            minus.append(resid(tm))
        c = np.column_stack([(p - m) / (2.0 * h)
                             for p, m in zip(plus, minus, strict=True)])
        return c, (plus, minus)

    def fd_curvature(th: np.ndarray, r0: np.ndarray, aux) -> np.ndarray:
        plus, minus = aux
        m = np.empty((len(r0), k, k))
        for a in range(k):
            m[:, a, a] = (plus[a] - 2.0 * r0 + minus[a]) / h ** 2
            for b in range(a + 1, k):
                corner = {}
                for sa in (1.0, -1.0):
                    for sb in (1.0, -1.0):
                        t = th.copy()
                        t[idx[a]] += sa * h
                        t[idx[b]] += sb * h
                        corner[sa, sb] = resid(t)
                m[:, a, b] = m[:, b, a] = (
                    corner[1.0, 1.0] - corner[1.0, -1.0]
                    - corner[-1.0, 1.0] + corner[-1.0, -1.0]) / (4.0 * h ** 2)
        return m

    def fd_diagonal(r0: np.ndarray, aux) -> np.ndarray:
        plus, minus = aux
        return np.column_stack([(plus[a] - 2.0 * r0 + minus[a]) / h ** 2
                                for a in range(k)])

    if block is None:
        columns, curvature, diagonal = fd_columns, fd_curvature, fd_diagonal
    else:
        def columns(th: np.ndarray):
            return block(th)

        def curvature(th: np.ndarray, r0: np.ndarray, aux) -> np.ndarray:
            return aux

        def diagonal(r0: np.ndarray, aux) -> np.ndarray:
            return aux[:, np.arange(k), np.arange(k)].copy()

    def ratios_of(c: np.ndarray) -> np.ndarray:
        return column_norms(c) / modulus_norms

    th, r0 = x.copy(), r_stop
    c, aux = columns(th)
    ratios = ratios_of(c)
    curvature_stop = None
    for _ in range(STATIONARY_ANGLE_MAX_ITER):
        if not np.all(np.isfinite(ratios)) or ratios.max() <= MOMENT_DIRECTION_SUPPORT:
            break
        m = curvature(th, r0, aux)
        if curvature_stop is None:
            curvature_stop = m
        # block a of the stacked system is column a's rows: C[:, a] against
        # M[:, a, :], so C.T flattened and M with its first two axes swapped
        step = -lapack.lstsq(m.transpose(1, 0, 2).reshape(k * len(r0), k),
                                c.T.reshape(-1), rcond=None)[0]
        trial = th.copy()
        trial[idx] += step
        c_new, aux_new = columns(trial)
        ratios_new = ratios_of(c_new)
        if not np.all(np.isfinite(ratios_new)) or ratios_new.max() >= ratios.max():
            break
        th, c, aux, ratios = trial, c_new, aux_new, ratios_new
        r0 = resid(th)
    return _StationaryPoint(
        theta=th, ratios=ratios,
        reached=bool(np.all(np.isfinite(ratios))
                     and ratios.max() <= MOMENT_DIRECTION_SUPPORT),
        resid=r0, curvature_stop=curvature_stop, curvature_diag=diagonal(r0, aux))


def _refitted_increase(jac_data: np.ndarray, angles: list[int],
                       r_stop: np.ndarray, r_point: np.ndarray) -> float:
    """Δχ² from the stop to ``r_point``, the other columns refitted linearly.

    min_β ‖r_point + J_o β‖² − min_β ‖r_stop + J_o β‖², J_o the stop's data
    Jacobian without ``angles``.  One linear step stands in for re-solving
    everything else with the angles pinned: on 96 fits it gave the full
    refit's verdict every time, its statistic at most 1.5 away (WP-1929,
    scratchpad ``case_e_linear.py``).  The columns are scaled to unit norm
    first, and one least-squares solve serves both right-hand sides, so a
    direction the cut drops is dropped from both.
    """
    from .statistics import column_norms

    if isinstance(jac_data, BlockJacobian):
        # the same minimum by eliminating each block's own columns (WP-1325)
        return blocked.refitted_increase(jac_data, angles, r_stop, r_point)
    others = np.setdiff1d(np.arange(jac_data.shape[1]), angles)
    rhs = np.column_stack([r_stop, r_point])
    j_o = jac_data[:, others]
    d = column_norms(j_o) if j_o.shape[1] else np.zeros(0)
    live = np.isfinite(d) & (d > 0.0)
    if live.any():
        j_o = j_o[:, live] / d[live]
        rhs = rhs - j_o @ lapack.lstsq(j_o, rhs, rcond=None)[0]
    return float(rhs[:, 1] @ rhs[:, 1] - rhs[:, 0] @ rhs[:, 0])


def _half_widths(curvature_diag: np.ndarray, resid: np.ndarray,
                 scale: float) -> list[float | None]:
    """Each angle's distance either side of the stationary point at which the
    data χ², everything else held, rises by ``scale`` (χ²_red·f²).

    With the column zero there, r(δ) ≈ r* + ½·r″δ², so the rise is
    (r*·r″)δ² + ¼‖r″‖²δ⁴, and δ² is the positive root of that quadratic in δ²,
    in whichever of its two forms does not cancel.  ``None`` where the angle
    has no curvature either.
    """
    out: list[float | None] = []
    for a in range(curvature_diag.shape[1]):
        m = curvature_diag[:, a]
        qa = 0.25 * float(m @ m)
        qb = float(resid @ m)
        if not (np.isfinite(qa) and np.isfinite(qb)) or qa <= 0.0:
            out.append(None)
            continue
        disc = math.sqrt(qb * qb + 4.0 * qa * scale)
        d2 = 2.0 * scale / (qb + disc) if qb >= 0.0 else (disc - qb) / (2.0 * qa)
        out.append(math.sqrt(d2) if d2 > 0.0 and np.isfinite(d2) else None)
    return out


def stationary_angle_test(resid, x: np.ndarray, jac: np.ndarray, n_data: int,
                          free_paths: list[str],
                          entries: list[dict[tuple[int, str], float]],
                          n_free: int, angle_block=None,
                          row_weight: np.ndarray | None = None
                          ) -> tuple[list[MomentAngleTest] | None, list[int]]:
    """Which free moment angles sit at a direction the pattern is even about (WP-1929).

    The pattern is even in a moment's polar angle and azimuth about every
    direction the site symmetry fixes, and about every direction the powder
    average cannot tell from its mirror image (Shirane 1959: a moment at 90°
    to a uniaxial structure's axis, on any site), so their columns vanish
    there while the angle is still determined by curvature.  The test reads
    only the column, so it cannot say which of the two a direction is.  The covariance equilibrates every
    column to unit norm (``statistics.normal_factors``), so beside such a
    direction where the solver stopped decided the other esds: the two-site
    Pnma set's moduli read 0.031 and 0.159 μ_B in full, against 0.00151 and
    0.00111 (ρ −0.24) with the angle columns left out.

    Every column moving only moment angles, beside a column moving each of
    their sites' moduli, is a candidate (:func:`_moment_angle_columns`, read
    off ``entries``, :func:`_column_entries`' answer).  A round drives the set
    to where its columns vanish (:func:`_joint_newton`), reads Δχ² there with
    the other columns refitted (:func:`_refitted_increase`) over χ²_red·f²,
    and passes the set when that is within the χ̄² cut for its size at
    :data:`STATIONARY_ANGLE_LEVEL`.  The set has reached the direction when
    every column is at most ``MOMENT_DIRECTION_SUPPORT`` of the largest of its
    sites' modulus columns.  A failing set of several drops one angle and is
    tested again, at most once per angle: the one with the largest
    ½‖∂²r/∂α²‖·δ², or the largest column where the Newton step did not reach
    the floor.  A moment tilted 0.05 rad fails jointly beside two azimuths that
    pass alone, and this is how they are separated.

    ``resid`` is the solve's residual; only its first ``n_data`` rows are read,
    f on them without ``row_weight`` (:func:`_covariance_and_inflation`).
    ``angle_block`` is :func:`_analytic_angle_block`'s answer for the solve's
    model, where it has one: a round whose set it claims builds its columns
    and curvature from it, and every other round, or a caller passing
    ``None``, from central differences of ``resid``.
    ``jac`` is the solve's own Jacobian at ``x``, and ``n_free`` is P in
    χ²_red = χ²/(N − P), as :func:`covariance_estimates` counts it.  Returns
    the record, ``None`` where no angle was a candidate or χ²_red·f² is not
    positive, and the columns of ``x`` the covariance leaves out.
    """
    from .statistics import (
        berar_lelann_factor,
        chi_bar_squared_quantile,
        column_norms,
    )

    candidates = _moment_angle_columns(entries)
    if not candidates:
        return None, []
    x = np.asarray(x, dtype=np.float64)
    if isinstance(jac, BlockJacobian):
        jac_data = jac.data_rows()
    else:
        jac_data = to_host_fp64(jac)[:n_data]

    def r(th: np.ndarray) -> np.ndarray:
        return np.asarray(resid(th), dtype=np.float64)[:n_data]

    r_stop = r(x)
    chi2_red = float(r_stop @ r_stop) / max(n_data - n_free, 1)
    f = berar_lelann_factor(r_stop if row_weight is None else r_stop / row_weight)
    scale = chi2_red * f * f
    if not (np.isfinite(scale) and scale > 0.0):
        return None, []
    reference: dict[int, float] = {}
    period: dict[int, float | None] = {}
    norms = column_norms(jac_data) if isinstance(jac_data, BlockJacobian) else None
    for i, moduli, p in candidates:
        m = norms[moduli] if norms is not None else column_norms(jac_data[:, moduli])
        m = m[np.isfinite(m)]
        if m.size and m.max() > 0.0:
            reference[i], period[i] = float(m.max()), p
    tested = [i for i, _, _ in candidates if i in reference]
    if not tested:
        return None, []

    rounds: list[MomentAngleTest] = []
    while tested:
        k = len(tested)
        paths = [free_paths[i] for i in tested]
        cut = chi_bar_squared_quantile(STATIONARY_ANGLE_LEVEL, k)
        try:
            point = _joint_newton(r, x, r_stop, tested,
                                  np.array([reference[i] for i in tested]),
                                  None if angle_block is None
                                  else angle_block(tested))
            statistic = None
            if point.reached:
                statistic = _refitted_increase(jac_data, tested, r_stop,
                                               point.resid) / scale
                if not np.isfinite(statistic):
                    statistic = None
        except np.linalg.LinAlgError:
            # ``_guarded_covariance``'s rule (#225): a least-squares solve that
            # does not converge must not discard the answer the solver already
            # returned.  The columns stay in the covariance, as before WP-1929,
            # and the rounds that completed are the record
            break
        # An angle is 2π-periodic and a Newton step can land on another image
        # of the same direction (87π from a stop at 3.121 on Cr₂WO₆ at 4 K),
        # so every distance from the stop is read to the nearest image, in the
        # column's own period (2π/c for a variable driving angles by c)
        shift = np.array([point.theta[i] - x[i] if period[i] is None
                          else math.remainder(point.theta[i] - x[i], period[i])
                          for i in tested])
        # where the columns vanish, so a reader can see how far the stop was
        stationary_at = ({p: float(x[i] + s)
                          for p, i, s in zip(paths, tested, shift, strict=True)}
                         if point.reached else {})
        if statistic is not None and statistic <= cut:
            half = _half_widths(point.curvature_diag, point.resid, scale)
            rounds.append(MomentAngleTest(
                paths=paths, reached=True, statistic=statistic, cut=cut,
                zeroed=True, stationary_at=stationary_at,
                half_widths={p: w for p, w in zip(
                    paths, half, strict=True) if w is not None}))
            return rounds, list(tested)
        rounds.append(MomentAngleTest(paths=paths, reached=point.reached,
                                      statistic=statistic, cut=cut, zeroed=False,
                                      stationary_at=stationary_at))
        if k == 1:
            break
        if statistic is None or point.curvature_stop is None:
            drop = int(np.argmax(np.where(np.isfinite(point.ratios),
                                          point.ratios, np.inf)))
        else:
            drop = int(np.argmax([
                0.5 * float(np.linalg.norm(point.curvature_stop[:, a, a]))
                * shift[a] ** 2 for a in range(k)]))
        tested = tested[:drop] + tested[drop + 1:]
    return rounds or None, []


def _without_columns(jac, columns: list[int]):
    """``jac`` with ``columns`` zeroed, for the covariance alone.

    A zero column is the covariance's own "measured nothing": infinite
    variance, no correlation with anything, and an absent esd downstream
    (``ParameterTable.unmeasured_rows``).  The solve's Jacobian itself is
    untouched, because the residual cosine, the active set and every guard
    reading ``LSQOutcome.jac`` describe the fit as solved.
    """
    if not columns:
        return jac
    if isinstance(jac, BlockJacobian):
        return jac.without_columns(columns)
    out = np.array(to_host_fp64(jac), dtype=np.float64, copy=True)
    out[:, columns] = 0.0
    return out


def _feasible_start(x0: np.ndarray, lo: np.ndarray, hi: np.ndarray,
                    solver: str) -> np.ndarray:
    """The start each driver is handed.  TRF requires it strictly inside the
    bounds, so it is nudged 1e-12 off any it sits on.  The LM driver is handed
    it on the bound: nudged, a stage restarting from a held value takes a first
    step under the fp64 floor, stops there, and returns the value 1e-12 off
    its bound and out of :attr:`LSQOutcome.active_bounds` (WP-1937)."""
    if not len(x0):
        return x0
    if solver == "lm":
        return np.clip(x0, lo, hi)
    return np.clip(x0, lo + 1e-12, hi - 1e-12)


def _refuse_no_room(x0: np.ndarray, lo: np.ndarray, hi: np.ndarray, stage: str,
                    paths: list[str], why) -> None:
    """Refuse a free row whose bounds leave it one value, naming it.

    Both drivers refused such a row in scipy's words, which name no parameter
    ("Each lower bound must be strictly less than each upper bound").  The test
    is theirs: a start TRF's nudge put outside (:func:`_feasible_start`), and
    equal bounds.  LM's step past :data:`~.lm.BVLS_MAX_COLUMNS` columns takes
    equal bounds, and the result gave the row an esd though its limits had set
    it, so the refusal holds at every size (WP-2018).
    ``why(path)`` is the table's account (:meth:`ParameterTable.no_room`).
    """
    n = len(paths)
    stuck = np.flatnonzero((lo[:n] >= hi[:n]) | (x0[:n] < lo[:n]))
    if len(stuck):
        first, *rest = [paths[i] for i in stuck]
        where = f"stage {stage!r}" if stage else "the solve"
        raise ValueError(
            f"{where} frees {first}, whose limits leave it one value: {why(first)}"
            + (f". The same holds for {', '.join(rest)}" if rest else ""))


def _active_bounds(res, n: int) -> np.ndarray:
    """The driver's active set over its first ``n`` columns — see
    :attr:`LSQOutcome.active_bounds`.  Both result shapes carry it as
    ``active_mask``."""
    return np.asarray(res.active_mask, dtype=np.int8)[:n].copy()


def _active_undetermined(res, n: int) -> np.ndarray | None:
    """:attr:`LSQOutcome.active_undetermined` off the driver's result."""
    mask = getattr(res, "active_undetermined", None)
    return None if mask is None else np.asarray(mask, dtype=bool)[:n].copy()


def _lebail_snapshot(model: CompiledModel) -> list[np.ndarray] | None:
    """Le Bail intensities frozen for one solve (taken at closure build).

    They are constant during a least-squares run — ``lebail_update`` only runs
    between solves — so snapshotting here is what lets the residual never read
    the mutable per-phase buffers (the purity contract).
    """
    if model.mode != "lebail":
        return None
    return [np.asarray(cp.hkl_intensity, dtype=np.float64) for cp in model.phases]


class _DegenerateCellGuard:
    """Counts and neutralises :class:`DegenerateCellError` from a residual
    closure (issue #283).

    ``Cell``'s six parameters declare no bounds of their own — that half of
    #283's suggested fix is deliberately not shipped here, since the
    cell-window / tie-window machinery in :mod:`rietx.params.vector` reads an
    infinite stored bound as *no claim made* — so an underdetermined cell
    stage is free to reach a degenerate metric directly, and often does, not
    only through some narrow corner case.  scipy's ``trf`` and the
    in-package ``lm`` driver both call the residual as an opaque function and
    have no vocabulary for "this point is inadmissible, try a smaller step"
    — raising through them would crash the whole stage over one trial the
    search itself would have rejected on the next step anyway.  Returning
    ``10x`` the last *evaluated* residual (``self._last`` is overwritten on
    every successful call, including a trial the trust region goes on to
    reject, not only a point it keeps) is always worse than any point the
    driver has actually accepted, which is enough to push the trust region
    back towards the interior without inventing a value that could look like
    a fit.
    """

    def __init__(self, inner):
        self._inner = inner
        self._last: np.ndarray | None = None
        self.n_degenerate = 0
        #: every call, refused or not: the evaluation count a solve stopped
        #: on a non-finite Jacobian reports, having no driver result to read
        #: one off (WP-2048)
        self.n_calls = 0

    def __call__(self, theta: np.ndarray) -> np.ndarray:
        self.n_calls += 1
        try:
            r = self._inner(theta)
        except DegenerateCellError:
            self.n_degenerate += 1
            if self._last is None:
                # No evaluated point to penalise against yet (x0 itself was
                # degenerate) -- nothing to fall back to, so this is a
                # caller error, not a search artefact.
                raise
            return self._last * 10.0
        self._last = r
        return r


class _DegenerateCellJacobianGuard:
    """Counts and neutralises :class:`DegenerateCellError` out of a Jacobian
    closure the way :class:`_DegenerateCellGuard` does for the residual
    (issue #283, second review round).

    The residual guard above covers only its own path.  ``_make_jacobian``'s
    peak-chain columns re-derive ``phase_peaks`` at ``theta + h`` for a
    per-reflection scalar FD (:func:`_peak_chain_column`), and its declared
    fallback perturbs the whole model the same way (the ``fd_cols`` loop);
    both decode through the same ``C`` and reach ``d_spacings`` exactly as
    the residual does.  A cell parameter sits on the peak-chain branch (the
    module docstring lists it there), so an FD step off an accepted point
    close to the degeneracy boundary can cross it during differencing even
    though the point being differentiated around was itself admissible --
    the trust region has no notion of "close to the boundary" and nothing
    keeps an accepted iterate a step size away from it.  Raising
    :class:`DegenerateCellError` out of a Jacobian call crashes the stage on
    exactly the path the residual guard does not cover.

    Neutralisation returns the last successfully evaluated Jacobian rather
    than a residual-style ``10x`` penalty: neither TRF nor the in-package
    ``lm`` driver compares Jacobians to decide acceptance (both read cost
    from the residual for that), so there is no "worse" matrix to invent --
    reusing the last real one is a value the driver has actually seen, and
    the residual guard's own penalty (which trips first: scipy always
    evaluates the residual at a point before asking for its Jacobian there)
    is what does the steering.  The counter is **shared** with the residual
    guard passed in, so ``n_degenerate_cell_probes`` counts every degenerate
    probe the stage made, off either path, as one number.
    """

    def __init__(self, inner, residual_guard: _DegenerateCellGuard):
        self._inner = inner
        self._residual_guard = residual_guard
        self._last: np.ndarray | None = None

    def __call__(self, theta: np.ndarray) -> np.ndarray:
        try:
            j = self._inner(theta)
        except DegenerateCellError:
            self._residual_guard.n_degenerate += 1
            if self._last is None:
                # Mirrors the residual guard: no evaluated Jacobian to fall
                # back to yet means the very first Jacobian call already hit
                # the boundary on an FD step, which is a caller error (an x0
                # so close to degenerate that even a 1e-6-relative step
                # crosses it), not a search artefact to neutralise.
                raise
            return self._last
        self._last = j
        return j


def _make_residual(model: CompiledModel, table: ParameterTable):
    """Weighted residual, optionally augmented with a Pawley intensity block.

    In Pawley mode θ = [table θ | per-hkl intensities]; the intensity tail is
    split into per-phase slices and passed *through* the evaluation (never
    written to the buffers — those are committed once, post-solve), and the
    Pawley restraint rows (the off-data ridge, and the overlap rows where
    weighted) are appended after the background penalty rows.

    The row *layout* is not written here: ``model.rows`` owns it, and the
    traced residuals every autodiff backend uses call the same assembler, so
    the numpy reference and the traced twins cannot disagree about block order.
    """
    sqrt_w = 1.0 / model.sigma
    n_table = len(table.free_paths)
    xp = get_backend()
    fixed_intens = _lebail_snapshot(model)
    empty_aux = np.zeros(0, dtype=np.float64)

    def residual(theta: np.ndarray) -> np.ndarray:
        if model.pawley is not None:
            aux = theta[n_table:]
            intens = model.split_pawley_intensities(aux)
            values = table.decode(theta[:n_table])
        else:
            aux = empty_aux
            intens = fixed_intens
            values = table.decode(theta)
        return row_layout.assemble(model, row_layout.ResidualInputs(
            values=values, intens=intens, theta_aux=aux,
            sqrt_w=sqrt_w, y_obs=model.y_obs, xp=xp))

    return residual


def _gather_per_line(lay, arrays) -> np.ndarray:
    """(R,) row gather of per-line arrays (``arrays[il][k]``)."""
    return lay.gather([(a,) for a in arrays], 0)


#: The relative forward-difference step every FD column of
#: :func:`_make_jacobian` is taken with, through :func:`fd_step`.
FD_STEP = 1e-6


def fd_step(theta_c: float, typical: float = 1.0) -> float:
    """The forward-difference step for one column of θ.

    ``FD_STEP · max(typical, |θ_c|)``: relative to the coordinate's size, and
    absolute at ``typical`` near zero (Dennis & Schnabel 1996, *Numerical
    Methods for Unconstrained Optimization and Nonlinear Equations*, SIAM,
    § 5.4).  Every FD site calls it, so one rule sizes every column, and
    :func:`_fd_typicals` says what ``typical`` is.
    """
    return FD_STEP * max(typical, abs(theta_c))


def _fd_typicals(table: ParameterTable,
                 identities: list[tuple[str, list[str], bool]] | None = None
                 ) -> np.ndarray:
    """Each free column's typical size, the ``typical`` of :func:`fd_step`.

    A row that is a **width** takes
    :data:`~rietx.params.vector.FLOOR_SEEDS`' size for its unit (WP-1936).
    Every other row takes 1, the step it always had.

    **Why a width needs its own size.**  The peak chain differences the
    reflection widths, and a width is curved on the scale of the peak's own
    variance, not on a scale of 1.  At 1 the step on a Caglioti term is
    absolute: on LaB₆ + cBN (11-BM, Γ² ≈ 1e-4 deg²) it put 1.4e-3 into ``v``'s
    column and 1.5e-2 into ``w``'s once ``w`` was an identity row on its
    floor, against the jax Jacobian.  At ``FLOOR_SEEDS``' sizes every width
    column on that fit and on lab brucite is within 5e-7 of jax at
    ``FD_STEP`` = 1e-6.  At 1e-7 and 1e-8 the worst is 2e-5, and it grows as
    the step shrinks, which is rounding.

    **Which rows are widths.**  A unit cannot say, because a zero shift and a
    peak position are in degrees too.  They are offsets on a 2θ of tens of
    degrees, and position is linear in them, so a small step removes no
    truncation and adds rounding: at 1e-3° the zero-shift column moved from
    2e-9 to 3e-6 against jax on every golden state.  An offset can be
    negative and a width cannot, so a row is sized as a width when its lower
    bound is at least 0.  A deg² row is a Caglioti term of a variance and is
    sized whatever its bound, since ``u`` and ``v`` may go negative.  So is
    the Lorentzian ``y`` (:data:`_SIGNED_WIDTHS`), a deg row with no floor of
    its own since 2026-10-23 (WP-2002): read off its bound it would take the
    offset's step of 1.  The test also admits a position or an angle a caller
    bounded above 0.  Its step is unchanged while |θ| exceeds the size, which
    holds for every such row the package builds.

    The size is in **column units**, which is what a stage's seed is in
    already (:meth:`~rietx.params.vector.ParameterTable.seed_floored`'s
    write), so a value-scaled joint column needs no factor.

    **A named variable with no unit of its own is sized by what it drives.**
    Its name says nothing, so the row read is the one
    :func:`_column_identities` names for the column, and the size is divided
    by that row's coefficient in C.  Read off the name, a ``vars.U`` driving
    ``u`` kept the step of 1, and on the ``sharp_widths`` state of
    ``tests/test_cross_backend.py`` its column kept the old 1.8e-3 error.
    """
    if identities is None:
        identities = _column_identities(table, _column_extras(table))
    coef = table.constraint_block()[0].tocsc()
    out = np.ones(len(table.free_paths), dtype=np.float64)
    for c, path in enumerate(table.free_paths):
        row, k = path, 1.0
        if (table._units.get(path) is None and is_variable_path(path)
                and identities[c][0] != path):
            row = identities[c][0]
            k = abs(float(coef[table._paths[row], c]))
        size = _row_typical(table, row)
        if size is not None and k > 0.0:
            out[c] = size / k
    return out


def _row_typical(table: ParameterTable, row: str) -> float | None:
    """One physical row's width size, or ``None`` where its step is absolute.

    The row test of :func:`_fd_typicals`, whose docstring says which rows are
    widths and why.  The chained columns (WP-1964) size their step on the
    rows they move, so they read it here too.
    """
    unit = table._units.get(row)
    size = FLOOR_SEEDS.get(unit)
    if size is not None and (table.entries[table._paths[row]].lo >= 0.0
                             or unit == "deg^2"
                             or any(row == w or row.endswith("." + w)
                                    for w in _SIGNED_WIDTHS)):
        return size
    return None


#: Width rows in deg that may go negative, so :func:`_fd_typicals` cannot read
#: them off their lower bound.  Matched on the end of the path, which a joint
#: fit's pattern prefix leaves in place.
_SIGNED_WIDTHS = ("instrument.profile.y",)


def _peak_chain_column(model: CompiledModel, table: ParameterTable,
                       bases: DerivativeBases, theta: np.ndarray,
                       values: dict[str, float], c: int, path: str,
                       intensities: list[np.ndarray] | None = None,
                       affected: "list[int] | range | None" = None,
                       typical: float = 1.0) -> np.ndarray:
    """∂y/∂θ_c via the analytic bases + per-reflection scalar FD.

    Only the phases the column touches are re-derived (``phases.2.…`` leaves
    the others' scalars untouched; instrument paths touch all).  ``affected``
    overrides that reading of the path, and a tie is why it has to: the
    perturbed values come from ``table.decode``, so every dependent moves with
    the source whatever phase it sits in, while the phases whose scalars are
    *re-derived* here are chosen by name.  A user tie across phases would
    otherwise drop the far phase's whole contribution from the column
    (WP-1070); the caller passes the union C actually touches.
    ``intensities`` carries the lebail/pawley per-hkl vectors — the perturbed
    ``phase_peaks`` must see the same intensities as the expansion point.

    Since WP-1112 the scalar FDs are vectorised over the rows and the
    accumulation is one order-preserving scatter (:func:`~rietx.model.forward.accumulate_planes`, bit
    -identical to the per-row loop); the claim verification is unchanged — a
    term whose coefficients are nonzero under a ``profile_derivs=False``
    build still raises through :func:`_require_basis`, naming the path.
    """
    h = fd_step(theta[c], typical)
    tp = theta.copy()
    tp[c] += h
    values_p = table.decode(tp)
    if affected is None:
        affected = ([int(path.split(".")[1])] if path.startswith("phases.")
                    else range(len(model.phases)))
    return _peak_chain_at(model, bases, values_p, h, path, intensities, affected,
                          values=values)


#: the fraction of a Stephens block's largest |σ²| (floored at 1) below which
#: :func:`_strain_tangent` reads a reflection's σ² at this value, so a
#: reflection on the cone's face keeps a finite column.  Measured, not derived
#: (WP-2317).  On brucite + Stephens 1e-9 to 3e-4 give one answer, and with no
#: floor the displacement stage stopped on the shift test at a χ² 0.14 %
#: higher; on the user's contributor 5 fit 1e-9 and 1e-6 ended above main's
#: χ², 1e-5 to 3e-4 below it.  The floor is per block, so a low-order
#: reflection well inside the cone in its own terms can read it.  A floor per
#: reflection was tried twice and lost both times (WP-2317's handover of
#: 2026-12-01, second session).
_STRAIN_TANGENT_FLOOR = 1e-4

#: the factor :func:`_face_esd_ratios` lowers :data:`_STRAIN_TANGENT_FLOOR` by,
#: for one Jacobian at the answer (WP-2317 R11).  An esd the floor sets
#: wholly moves as the floor's square root, √0.1 here.  A partial share read
#: off one lowering depends on it: brucite's dof.2 reads 0.67 at 0.1 and 0.95
#: at 0.01, the same side of :data:`_FACE_ABSENT_SHARE` (2026-12-05).  The
#: ruling states its line at this tenfold lowering.
_FACE_TEST_FLOOR_FACTOR = 0.1

#: the relative move of an S esd, between the shipped floor and the lowered
#: one, past which the floor counts as setting part of it (WP-2317 R11).  The
#: 2026-12-02 probe's threshold, 6 of the gate's 109 S esds past it.  It marks
#: an esd and makes none absent: :data:`_FACE_ABSENT_SHARE` draws that line.
#: *(Chosen: WP-2317, 2026-12-02 — a 5 % move, the detection the ruled brief
#: stated.)*
_FACE_TEST_MOVE = 0.05

#: the share of an S esd's variance the tangent's floor sets past which the
#: esd is absent (WP-2317 R11).  Read as if the floor's part of the variance
#: scaled with the floor: lowered by f the esd then reads √(1 − (1 − f)·s) of
#: itself for a share s, so past half is a ratio under √0.55 ≈ 0.742 at
#: f = 0.1.  An esd more
#: than half set by an internal constant is the constant's number, not the
#: data's.  *(Ruled: WP-2317 R11, 2026-12-05 — option (c), "withhold an S
#: esd once the strain floor sets more than half its variance".)*
_FACE_ABSENT_SHARE = 0.5

#: the multiplier :func:`_strain_tangent` applies to its floor, 1 except
#: inside :func:`_face_esd_ratios`' one Jacobian.  A context variable, so a
#: fit on another thread never reads the lowered floor.
_FLOOR_FACTOR: ContextVar[float] = ContextVar("rietx_strain_floor_factor", default=1.0)


def _tangent_face(var: np.ndarray) -> float:
    """The σ² :func:`_strain_tangent` reads a reflection's σ² as no less than:
    :data:`_STRAIN_TANGENT_FLOOR` of the block's largest |σ²| (floored at 1).
    One spelling for the tangent and for the test of which reflections read
    it (:func:`_face_esd_ratios`)."""
    return (_STRAIN_TANGENT_FLOOR * _FLOOR_FACTOR.get()
            * max(float(np.max(np.abs(var), initial=0.0)), 1.0))


def floor_sets_esd(ratio: float) -> bool:
    """Whether an S esd whose ratio is ``ratio`` in
    :attr:`LSQOutcome.face_esd_ratios` is set by the tangent's floor: the
    floor sets more than :data:`_FACE_ABSENT_SHARE` of its variance, read
    off the ratio as √(1 − (1 − f)·s) with f the
    :data:`_FACE_TEST_FLOOR_FACTOR`.  Such an esd is absent (ruled
    2026-12-02, its line 2026-12-05, WP-2317 R11)."""
    return ratio < math.sqrt(1.0 - (1.0 - _FACE_TEST_FLOOR_FACTOR) * _FACE_ABSENT_SHARE)


_STRAIN_BLOCK = re.compile(r"phases\.(\d+)\.microstrain\.")


def _face_esd_ratios(models: list[CompiledModel], tables: list[ParameterTable],
                     col_maps: list[np.ndarray], free_paths: list[str], jacobian,
                     x: np.ndarray, fun: np.ndarray, stationary: list[int],
                     stderr: np.ndarray, *, backend: str,
                     row_weight: np.ndarray | None = None
                     ) -> dict[str, float] | None:
    """Which S esds the strain tangent's floor moves, by how much (WP-2317 R11).

    Where a reflection's σ² sits on the cone's face, the √ in its width has
    no slope and :func:`_strain_tangent` reads σ² at a floor, so a column's
    esd resting on that reflection is the floor's convention.  The test takes
    the Jacobian once more at the answer ``x`` with the floor lowered by
    :data:`_FACE_TEST_FLOOR_FACTOR`, forms the covariance as the solve did
    (``stationary`` columns out), and compares each Stephens column's esd
    with ``stderr``, the one computed.  An esd the floor sets moves as the
    floor's square root; one the data set does not move.  A free column is
    a Stephens column when it reaches a ``phases.i.microstrain.`` entry
    (:meth:`~rietx.params.vector.ParameterTable.column_reach`), so a named
    variable driving the block is tested too.

    A single fit is one model, its table and the identity map.  A joint fit
    hands every pattern's, ``col_maps[h]`` laying pattern h's free columns on
    the joint ones that ``free_paths`` names, with the ``row_weight`` its
    covariance was read with.  Each pattern's floor is its own, off its own
    reflections' σ², and a column is judged once, on the joint covariance.

    Returns ``{path: lowered/computed}`` for the columns moved by more than
    :data:`_FACE_TEST_MOVE`, and ``{}`` where no reflection of a free block
    reads the floor at ``x``: the lowered Jacobian is then the same matrix,
    and the test costs nothing.  ``None`` where it cannot be asked: no free
    Stephens column; a backend other than numpy, whose Jacobian has no such
    floor; the lowered Jacobian not finite, or its difference step meeting a
    degenerate cell; its covariance failed.  The
    floor exists only in the analytic peak chain, so a column the
    whole-model difference builds (``_column_extras``) reads no floor and is
    not moved here.
    """
    blocks: list[set[int]] = [set() for _ in models]
    columns: set[int] = set()
    for table, cols, hits in zip(tables, col_maps, blocks, strict=True):
        for k, reach in zip(cols, table.column_reach().values(), strict=True):
            hit = {int(m.group(1)) for q in reach if (m := _STRAIN_BLOCK.match(q))}
            if hit:
                hits |= hit
                columns.add(int(k))
    if not columns or backend != "numpy":
        return None

    def reads_floor(model: CompiledModel, table: ParameterTable, cols: np.ndarray,
                    hits: set[int]) -> bool:
        values = table.decode(np.asarray(x[cols], dtype=np.float64)) if hits else {}
        for ip in sorted(hits):
            mono = model.phases[ip].strain_monomials
            if mono is None:
                continue
            s = np.array([values[f"phases.{ip}.microstrain.{n}"] for n in S_NAMES],
                         dtype=np.float64)
            var = np.asarray(mono, dtype=np.float64) @ s
            if np.any(var < _tangent_face(var)):
                return True
        return False

    if not any(map(reads_floor, models, tables, col_maps, blocks)):
        return {}
    token = _FLOOR_FACTOR.set(_FACE_TEST_FLOOR_FACTOR)
    try:
        lowered = jacobian(x)
    except (_NonFiniteJacobian, DegenerateCellError):
        return None
    finally:
        _FLOOR_FACTOR.reset(token)
    low = _guarded_covariance(_without_columns(lowered, stationary), fun, len(x),
                              n_data=sum(m.n_points for m in models),
                              row_weight=row_weight)[0]
    if low is None:
        return None
    out: dict[str, float] = {}
    for i in sorted(columns):
        if not (np.isfinite(stderr[i]) and np.isfinite(low[i]) and stderr[i] > 0.0):
            continue
        ratio = float(low[i] / stderr[i])
        if abs(math.log(ratio)) > math.log1p(_FACE_TEST_MOVE):
            out[free_paths[i]] = ratio
    return out


def _without_face_esds(ratios: dict[str, float] | None, free_paths: list[str],
                       stderr: np.ndarray, subspace: DiscardedSubspace | None
                       ) -> tuple[np.ndarray, DiscardedSubspace | None]:
    """``stderr`` and ``subspace`` with each S esd the tangent's floor sets
    absent, marked as a discarded column's is (ruled 2026-12-02, WP-2317 R11)."""
    col = {p: i for i, p in enumerate(free_paths)}
    absent = [col[p] for p, r in (ratios or {}).items() if floor_sets_esd(r)]
    return without_esd(stderr, subspace, absent) if absent else (stderr, subspace)


def _strain_tangent(model: CompiledModel, ip: int, values: dict[str, float],
                    values_p: dict[str, float]) -> np.ndarray | None:
    """Per reflection of phase ``ip``, the factor taking a forward difference
    of Λ = k·√σ² to its slope, or ``None`` where it does not apply.

    A step that moves only the Stephens coefficients moves σ²(M) linearly,
    from σ₀² to σ₁², and Λ by k·(σ₁ − σ₀), with σ₁ read as 0 where σ₁² ≤ 0,
    as the width function masks it.  The slope along the same step is
    k·(σ₁² − σ₀²)/(2σ₀), so the factor is their ratio.  Away from the cone's
    face it is 1 + O(step).  Near the face, where σ₀² is under the step's own
    move, the difference is a secant of the √, and a secant's slope on each
    column is not proportional to that column's row of T.  A step along the
    face then reads as moving the width, which it does not, and the solver
    crawls along the face (WP-2317).

    On the face itself the √ has no slope.  σ₀² is read there as no less than
    :data:`_STRAIN_TANGENT_FLOOR` of the block's largest |σ²| (floored at 1).
    The slope stays proportional to T, and finite: an unbounded one holds a
    reflection that reaches the face there.

    The Jacobian at the answer is the covariance's too.  Inside the cone and
    above the floor this column is the derivative, where the secant was a
    step's approximation of it.  On the face no derivative exists, so an S esd moved by a row there
    is a convention either way: the secant's scales with the forward
    difference's step, this column's with the floor (WP-2317).
    :func:`_face_esd_ratios` finds such esds at the answer.

    ``None`` when the phase has no block or the step moves anything but its
    coefficients and named variables.
    """
    cp = model.phases[ip]
    if cp.strain_monomials is None:
        return None
    prefix = f"phases.{ip}.microstrain."
    # a named variable driving the block is never read by the forward model,
    # so it is dropped before the test (``is_variable_path``)
    moved = [q for q, v in values_p.items()
             if values.get(q) != v and not is_variable_path(q)]
    if not moved or any(not q.startswith(prefix) for q in moved):
        return None
    s0 = np.array([values[prefix + n] for n in S_NAMES], dtype=np.float64)
    s1 = np.array([values_p[prefix + n] for n in S_NAMES], dtype=np.float64)
    mono = np.asarray(cp.strain_monomials, dtype=np.float64)
    var0, var1 = mono @ s0, mono @ s1
    face = _tangent_face(var0)
    moved_by = np.sqrt(np.maximum(var1, 0.0)) - np.sqrt(np.maximum(var0, 0.0))
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(moved_by != 0.0,
                        (var1 - var0) / (2.0 * np.sqrt(np.maximum(var0, face)) * moved_by),
                        1.0)


def _peak_chain_at(model: CompiledModel, bases: DerivativeBases,
                   values_p: dict[str, float], h: float, path: str,
                   intensities: list[np.ndarray] | None,
                   affected: "list[int] | range", *,
                   values: dict[str, float] | None = None) -> np.ndarray:
    """∂y along one step: the peak scalars at ``values_p`` against the bases.

    The body of :func:`_peak_chain_column`, which perturbs one θ column, and
    of :func:`_chained_columns`, which perturbs the physical rows a group of
    columns shares (WP-1964).  ``h`` is the step's length in whatever
    coordinate the caller moved; ``path`` names the column in the
    ``profile_derivs=False`` error.  Given the base ``values``, a step that
    moves only a Stephens block takes the √'s derivative in place of its
    secant (:func:`_strain_tangent`).
    """
    if path.startswith("instrument.profile.box_") and not model.box:
        # a box coefficient on a model compiled with the term off: the
        # forward ignores it, so the column would be silently zero
        raise AssertionError(
            f"{path!r} is a free column, but the monochromator box term was "
            f"compiled off; compile with moving_paths naming it (WP-2324)")
    parts = []
    for ip in affected:
        tangent = (None if values is None
                   else _strain_tangent(model, ip, values, values_p))
        # WP-1343: one pass per drawn component.  ``components`` hands back
        # one entry for every phase of every fit at the default, so this loop
        # is the single ``bases.planes[ip]`` read it replaces; where a phase
        # draws its magnetic contribution on its own frozen family the second
        # pass carries the **magnetic width columns** — they move w₁ on that
        # component and nothing at all on the nuclear one, which is exactly
        # the separability the term needs to be identifiable.
        for component, pp in enumerate(bases.components(ip)):
            peaks_p = model.phase_peaks(
                ip, values_p, None if intensities is None else intensities[ip],
                component=component)
            lay = pp.layout
            if not len(lay.i0):
                continue
            pos1 = lay.gather(peaks_p, 0)
            w1p = lay.gather(peaks_p, 1)
            w2p = lay.gather(peaks_p, 2)
            int1 = lay.gather(peaks_p, 3)
            pair = pp.finite & np.isfinite(pos1)
            with np.errstate(invalid="ignore"):
                d_i = np.where(pair, (int1 - pp.inten) / h, 0.0)
                c_p = np.where(pair, pp.inten * ((pos1 - pp.pos) / h), 0.0)
                c_g = np.where(pair, pp.inten * ((w1p - pp.w1) / h), 0.0)
                c_e = np.where(pair, pp.inten * ((w2p - pp.w2) / h), 0.0)
                # WP-2324: the monochromator box width, a fifth per-peak
                # scalar while the term is live.  It moves with box_a/box_b
                # and, through tanθ at the drawn position, with everything
                # that moves a peak, so every chained column carries it.
                c_b = None
                if pp.box is not None:
                    box1 = model._gather_box(lay, values_p, peaks_p)
                    c_b = np.where(pair, pp.inten * ((box1 - pp.box) / h), 0.0)
                # WP-2351: the tail extent, the same fifth slot under the
                # instrument's tail (never both: ``compile_model``).  It moves
                # with the tail equation's coefficients and, through the
                # drawn 2θ the equation reads, with everything that moves a
                # peak, so every chained column carries it
                c_t = None
                if pp.tail is not None:
                    tail1 = model._gather_tail(lay, values_p, peaks_p)
                    c_t = np.where(pair, pp.inten * ((tail1 - pp.tail) / h), 0.0)
            if tangent is not None and component == 0:
                # the nuclear family's widths are the ones Λ(hkl) moves; a
                # magnetic family is indexed by its own reflections
                c_g = c_g * tangent[lay.k]
                c_e = c_e * tangent[lay.k]
            terms = []
            if np.any(d_i != 0.0):
                terms.append((d_i, pp.omega))
            for coef, plane, what in ((c_p, pp.d_pos, "position"),
                                      (c_g, pp.d_gamma, "width"),
                                      (c_e, pp.d_eta, "mixing"),
                                      (c_b, pp.d_box, "box width"),
                                      (c_t, pp.d_tail, "tail extent")):
                if coef is not None and np.any(coef != 0.0):
                    _require_basis(plane, path, what)
                    terms.append((coef, plane))
            parts.append((lay, terms))
    return _accumulate(model.n_points, parts)


def _require_basis(basis: np.ndarray | None, path: str, what: str) -> None:
    """Check the caller's ``profile_derivs=False`` claim against the scalars.

    The claim is that no free column moves a peak's position, width or mixing,
    and here is where it meets the finite differences that would say otherwise.
    Both sides recompute from the same decoded values, so an intensity-only
    parameter leaves these scalars bit-zero; a non-zero one means ``path``
    belongs to a family ``_INTENSITY_ONLY`` wrongly claims.  Raising names the
    path — the alternative, using the missing basis as zero, is exactly the
    silently-short column the FD fallback exists to prevent.
    """
    if basis is None:
        raise AssertionError(
            f"{path!r} moves a peak's {what}, but the profile-derivative bases "
            f"were skipped as if it could not — see _INTENSITY_ONLY in "
            f"optimize/least_squares.py")


def _structural_df2(g: np.ndarray, coeffs: np.ndarray) -> np.ndarray:
    """∂|F_N|²/∂θ_c for a coordinate or ADP DOF of one atom: only |F|² moves.

    ``g`` is the atom's cached ∂|F_N|² by its x, y, z (N, 3) or its U^ij
    (N, 6), from :meth:`CompiledModel.structural_f2_grads`.  ``coeffs`` is
    the constraint direction ∂p/∂θ_c, the DOF's column of the affine block C
    restricted to the atom's rows, so the column follows whatever
    site-symmetry basis WP-0301 wired: displacement directions for x, y, z,
    U^ij patterns for the six ADP components.  :func:`_site_columns` lays
    it onto the pattern with the phase's other site columns.
    """
    return g @ coeffs


def _site_df2(table: ParameterTable, c: int, reach: list[str],
              grads: tuple[dict[int, np.ndarray], dict[int, np.ndarray],
                           dict[int, np.ndarray], dict[int, np.ndarray]],
              places: dict[str, int], lj_cols: dict[int, np.ndarray],
              ) -> np.ndarray | None:
    """∂|F_N|²/∂θ_c for a column moving site rows of one phase only (WP-2314).

    A site row is what the structure factor reads of an atom: its x, y, z,
    U^ij, Biso and occupancy.  Each enters the pattern through |F_N|² alone,
    so only the intensity scalar moves.  ``grads`` is
    :meth:`CompiledModel.structural_f2_grads` at this θ, ``({j: ∂/∂xyz},
    {j: ∂/∂U}, {j: ∂/∂B}, {j: ∂/∂occ})``, with a leading emission-line axis,
    which this keeps, where the phase's lines each have an |F|² (WP-2416).  The column's ∂|F|² is the sum over
    the site rows it moves of each row's gradient weighted by ∂p_q/∂θ_c,
    ``lj_cols[c]``, column c of the table's
    :meth:`~ParameterTable.local_jacobian` at θ as a dense vector (one
    sparse read per Jacobian serves every site column).  So this is the chain rule over the cached
    brackets, and it carries a tie between two atoms' coordinates or Biso,
    an occupancy remainder (occ_W = 1 − occ_Nb), a named variable over
    several sites, a distortion-mode amplitude (affine, through C) and a row
    a formula writes (through the formula's own derivative).  ``reach`` is
    every path the column moves, its own included; :func:`_site_reach_ok`
    has checked that each is a site row or a parameter the data rows never
    read, which contributes nothing here beyond the site rows it moves.
    ``None`` when no site row it reaches has a nonzero weight.
    """
    g_xyz, g_u, g_biso, g_occ = grads
    lj_c = lj_cols[c]
    df2 = None
    for q in reach:
        m = _SITE_ROW_PATH.match(q)
        if m is None:
            continue
        w = float(lj_c[table._paths[q]])
        if w == 0.0:
            continue
        j, name = places[m.group(2)], m.group(3)
        if name == "biso":
            g = g_biso[j]
        elif name == "occ":
            g = g_occ[j]
        elif name in ("x", "y", "z"):
            g = g_xyz[j][..., "xyz".index(name)]
        else:
            g = g_u[j][..., U_NAMES.index(name)]
        term = w * g
        df2 = term if df2 is None else df2 + term
    return df2


def _site_columns(model: CompiledModel, bases: DerivativeBases,
                  values: dict[str, float], ip: int,
                  df2s: list[np.ndarray | None]) -> list[np.ndarray]:
    """The pattern columns ∂y/∂θ of phase ip's site columns, from their ∂|F_N|².

    One (N, K) block through the intensity chain (WP-2314 angle 2), where
    each column used to build the chain's factors again: the d-spacings,
    Lorentz-polarisation, preferred orientation, absorption and the rest,
    none of which a site row moves.  Each column then meets the same
    multiplies in the same order it met alone
    (:meth:`CompiledModel._f2_derivative_chain`), the same gather and the
    same accumulation onto the pattern, so every column is bit-identical to
    the one-column build.  The accumulation takes every column in one call,
    which the compiled tier spreads across its pool by column
    (:func:`~rietx.model.forward.accumulate_columns`), each column still
    its own one-column scatter.  A ``None`` entry is a column with no
    nonzero weight and comes back as zeros.
    """
    live = [k for k, df2 in enumerate(df2s) if df2 is not None]
    out = [np.zeros(model.n_points) if df2 is None else None for df2 in df2s]
    if not live:
        return out
    block = np.stack([df2s[k] for k in live], axis=-1)
    dint = model.site_intensity_grad(ip, block, values)
    pp = bases.planes[ip]
    lay = pp.layout
    gathered = np.empty((len(lay.i0), len(live)))
    for il in range(len(lay.line_ptr) - 1):
        a, b = int(lay.line_ptr[il]), int(lay.line_ptr[il + 1])
        gathered[a:b] = dint[il][lay.k[a:b]]
    coefs = np.where(pp.finite[None, :], gathered.T, 0.0)
    cols = _accumulate_columns(model.n_points, lay, pp.omega, coefs)
    for n, k in enumerate(live):
        out[k] = cols[n]
    return out


def _site_reach_ok(ip: str, path: str, extra: list[str]) -> bool:
    """Whether ``_site_df2`` claims this column.

    Its reach is phase ``ip``'s site rows, any atom (``_SITE_ROW_PATH``), and
    the parameters of that phase the data rows never read
    (``_SITE_PARENT_PATH``: a site-symmetry DOF, a distortion-mode
    amplitude, a rigid body's own inputs) or a named variable.  Such a
    parameter moves the pattern only through the site rows the column's
    reach lists beside it, so it adds nothing the branch misses.  A column
    reaching anything else (a cell, a moment, another phase) is declined and
    takes the peak chain, which decodes through every row and is exact for
    it.  At least one site row must be reached, or the column has nothing to
    sum.

    **A rigid body's columns rest on its block writing exact zeros.**  An
    atom at a turn's centre has a zero partial in truth, and the block
    computed it at rounding size, ~1e-17.  Summed analytically that was a
    column of ~1e-13 where the truth is zero, which the covariance reads as
    live (``statistics.normal_covariance``): on ``test_rigid_body``'s
    ``RIGID_BODY_UNSUPPORTED`` case it took the origin's esd with it.  The
    block now writes such partials as zeros
    (``RigidBodyBlock._zero_still_atoms``), and that test now checks the
    origin's esd survives on this branch; ``tests/test_body_columns.py``
    holds the residues the block computes without the zeros.
    """
    site = False
    for q in (path, *extra):
        if is_variable_path(q):
            continue
        if (m := _SITE_ROW_PATH.match(q)) is not None:
            site = True
        elif (m := _SITE_PARENT_PATH.match(q)) is None:
            return False
        if m.group(1) != ip:
            return False
    return site


def _moment_column(model: CompiledModel, table: ParameterTable,
                   bases: DerivativeBases, values: dict[str, float], c: int,
                   ip: int, reach: list[str],
                   grads: dict[tuple[int, int], np.ndarray],
                   lj: sparse.csc_matrix) -> np.ndarray:
    """∂y/∂θ_c for a column moving moment DOFs of phase ip only (WP-1327):
    moduli and angles, alone or mixed.

    The moment enters only p²⟨|F_⊥|²⟩, so only the intensity scalar moves.
    ``grads`` is :meth:`CompiledModel.moment_f2_grads` for the phase at this
    θ, one array per DOF; the column's ∂|F|² is their sum weighted by
    ∂(DOF)/∂θ_c, read off ``lj``, the table's local Jacobian at this θ.  That
    is C for an affine tie or a named variable driving several sites' DOFs.
    A DOF a formula sets has no row in C, and read there its column was
    identically zero, so the moment kept its start value (issue #2511).
    ``reach`` is every DOF path the column moves, its own included; the
    dispatch has already checked that nothing else is in it.
    """
    df2 = None
    places = model.phases[ip].atom_places
    for q in reach:
        m = _MOMENT_PATH.match(q)
        w = float(lj[table._paths[q], c])
        if w == 0.0:
            continue
        term = w * grads[(places[m.group(2)], int(m.group(3)))]
        df2 = term if df2 is None else df2 + term
    if df2 is None:
        return np.zeros(model.n_points)
    return _moment_f2_column(model, bases, values, ip, df2)


def _moment_f2_column(model: CompiledModel, bases: DerivativeBases,
                      values: dict[str, float], ip: int,
                      df2: np.ndarray) -> np.ndarray:
    """∂y along a change ``df2`` of phase ip's p²⟨|F_⊥|²⟩, through the
    intensity factors and the frozen profile: the half of
    :func:`_moment_column` that does not read C, so the floor test below
    can build one site's modulus column whether or not it is free."""
    parts = []
    for pp, dint in zip(bases.components(ip),
                        model.moment_intensity_grad(ip, df2, values),
                        strict=True):
        coef = np.where(pp.finite, _gather_per_line(pp.layout, dint), 0.0)
        parts.append((pp.layout,
                      [(coef, pp.omega)] if np.any(coef != 0.0) else []))
    return _accumulate(model.n_points, parts)


def _moment_angle_on_floor(column_norm: float, modulus_norm: float) -> bool:
    """Whether an angle column sits on the floor a symmetry puts it at.

    ``column_norm`` is the exact angle column's weighted norm and
    ``modulus_norm`` the largest weighted modulus column of the sites it
    turns.  At or under ``MOMENT_DIRECTION_SUPPORT`` of that reference the
    column is round-off about a direction the symmetry fixes, and
    :func:`_make_jacobian` gives it the forward difference for that build
    (issue #1404).  One function so the rule has one place.
    """
    return column_norm <= MOMENT_DIRECTION_SUPPORT * modulus_norm


def _moment_angle_sites(reach: list[str], places: dict[str, int]) -> list[int] | None:
    """The atoms whose moment a column turns, or ``None`` where it moves a
    modulus too.

    The floor test in :func:`_make_jacobian` asks it of a column the moment
    branch has claimed.  A column is an angle column when every DOF it
    reaches is an angle (``dof1``, ``dof2``), all and never any, because a
    modulus in the reach gives the column the modulus's own gradient, which
    the evenness about a symmetric direction does not cancel.
    """
    sites = []
    for q in reach:
        m = _MOMENT_PATH.match(q)
        if m.group(3) == "0":
            return None
        sites.append(places[m.group(2)])
    return sorted(set(sites))


def _moment_reach_ok(path: str, extra: list[str]) -> bool:
    """Whether ``_moment_column`` claims this column: moment DOFs of one
    phase only, moduli and angles, any atom.

    The affine block can tie two sites' DOFs or drive them from a variable,
    and the branch sums those.  Anything else in the reach (a cell, a
    coordinate, another phase's moment) takes the peak-chain column.
    ``_moment_column`` needs nothing more for an angle than for a modulus: a
    column is Σ_k (∂d_k/∂θ_c)·∂(p²⟨|F_⊥|²⟩)/∂d_k over the DOFs it reaches,
    however non-affine the moment is in an angle, and
    ``d_magnetic_f2_d_dofs`` returns every DOF's row.

    An angle column claimed here can still take the forward difference for
    one build: where it is at most ``MOMENT_DIRECTION_SUPPORT`` of its
    site's modulus column (:func:`_make_jacobian`, the floor test; issue
    #1404).
    """
    m = _MOMENT_PATH.match(path)
    if m is None:
        return False
    return all((n := _MOMENT_PATH.match(q)) is not None and n.group(1) == m.group(1)
               for q in extra)


def _analytic_angle_block(model: CompiledModel, table: ParameterTable):
    """The stationary-angle test's analytic block, or ``None`` (WP-2068).

    Returns ``make(idx)``, which answers for a set of θ columns either
    ``None`` (the test keeps its central differences) or ``block(th)`` giving
    the data rows' C = ∂r/∂θ_idx, (n, k), and ∂²r/∂θ_a∂θ_b, (n, k, k), at
    ``th``.  The branch claims a set only when every model path each column
    moves is a moment **angle** of a phase whose intensity is affine in
    p²⟨|F_⊥|²⟩ (:meth:`CompiledModel.moment_angle_block_supported`); a
    variable is dropped before that test, the forward model never reading
    one.  The test's own candidates pass the first half by construction
    (``_moment_angle_columns``), so the second is what sends a set back to
    the differences.

    Within that reach the chain is linear: y is affine in |F|², so
    ∂²y/∂a∂b is ∂²|F_⊥|²/∂a∂b through the same per-reflection factor and
    the same frozen profile Ω as the first derivative.  Neither depends on
    an angle, so both are built once per phase, at the first ``th`` any set
    is evaluated at, and shared by every round's set.  The coefficients are
    C's, so a tie or a variable driving several sites' angles is carried
    exactly, the DOFs being affine in θ.  The reach is read off
    :meth:`~rietx.params.vector.ParameterTable.column_reach`, never C's
    sparsity: a derived row a column moves carries no coefficient in C, and
    the branch declines it rather than reading it as unmoved.
    """
    if (model.mode != "rietveld" or model.pawley is not None
            or all(cp.magnetic is None for cp in model.phases)):
        return None
    coef = table.constraint_block()[0].tocsc()
    reach = list(table.column_reach().values())
    n_table = len(table.free_paths)
    sqrt_w = 1.0 / model.sigma
    n_pts = model.n_points
    frozen: dict[int, list] = {}

    def freeze(values: dict[str, float], phases) -> None:
        """Per phase and drawn component, ∂y/∂(p²⟨|F_⊥|²⟩) as a sparse
        (points × reflections) operator: Ω scattered by its window
        indices, times the per-reflection factor the first-derivative
        chain applies (:meth:`CompiledModel.moment_intensity_grad`)."""
        from scipy import sparse

        todo = [ip for ip in phases if ip not in frozen]
        if not todo:
            return
        bases = model.derivative_bases(values, None, axial_derivs=False,
                                       profile_derivs=False)
        for ip in todo:
            n_refl = len(model.phases[ip].reflections)
            ops = []
            for pp, fac in zip(bases.components(ip),
                               model.moment_intensity_grad(
                                   ip, np.ones(n_refl), values),
                               strict=True):
                lay = pp.layout
                if not len(lay.i0):
                    continue
                row_fac = np.where(pp.finite, _gather_per_line(lay, fac), 0.0)
                data = (np.asarray(pp.omega) * row_fac[:, None]).ravel()
                rows = np.asarray(lay.idx).ravel()
                refl = np.broadcast_to(np.asarray(lay.k)[:, None],
                                       lay.idx.shape).ravel()
                ops.append(sparse.csr_matrix((data, (rows, refl)),
                                             shape=(n_pts, n_refl)))
            frozen[ip] = ops

    def make(idx: list[int]):
        weights: dict[int, list[dict[tuple[int, int], float]]] = {}
        for a, c in enumerate(idx):
            if c >= n_table:
                return None
            for path in reach[c]:
                if is_variable_path(path):
                    continue
                w = float(coef[table._paths[path], c])
                m = _MOMENT_PATH.match(path)
                if w == 0.0 or m is None or m.group(3) == "0":
                    # a derived row (no coefficient in C), a modulus or
                    # anything that is not a moment angle
                    return None
                ip = int(m.group(1))
                if not model.moment_angle_block_supported(ip):
                    return None
                per = weights.setdefault(ip, [{} for _ in idx])
                per[a][model.phases[ip].atom_places[m.group(2)],
                       int(m.group(3))] = w
        if not weights:
            return None
        k = len(idx)
        upper = np.triu_indices(k)

        def block(th: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
            values = table.decode(th[:n_table])
            freeze(values, weights)
            dy = np.zeros((n_pts, k + len(upper[0])))
            for ip, w in weights.items():
                g, h = model.moment_f2_angle_block(ip, values, w)
                rhs = np.concatenate([g, h[:, upper[0], upper[1]]], axis=1)
                for op in frozen[ip]:
                    dy += op @ rhs
            dy *= -sqrt_w[:, None]
            curv = np.empty((n_pts, k, k))
            curv[:, upper[0], upper[1]] = dy[:, k:]
            curv[:, upper[1], upper[0]] = dy[:, k:]
            return dy[:, :k], curv

        return block

    return make


def _po_column(model: CompiledModel, bases: DerivativeBases,
               values: dict[str, float], ip: int) -> np.ndarray:
    """∂y/∂r for the March coefficient: only the intensity scalar moves.

    ``po_intensity_grad`` supplies the analytic per-(line, reflection)
    ∂intensity/∂r (P is a pure multiplier, so positions and widths are
    untouched); it is applied to the same frozen profile bases the forward
    model uses.
    """
    dint = model.po_intensity_grad(ip, values)
    if dint is None:
        return np.zeros(model.n_points)
    # WP-1343: P is a per-(line, reflection) multiplier of the intensity and
    # is applied to **both** components identically (``phase_peaks``), so
    # ∂intensity/∂r is P's derivative times each component's own base.  The
    # analytic branch therefore covers only the split-free case, where
    # ``components`` has one entry; a split phase with texture falls through
    # ``_make_jacobian``'s dispatch to ``_peak_chain_column``, which
    # ``scalar_chain_supported`` claims for every ``phases.*`` path and which
    # finite-differences ``phase_peaks`` over every drawn component.
    pp = bases.planes[ip]
    coef = np.where(pp.finite, _gather_per_line(pp.layout, dint), 0.0)
    terms = [(coef, pp.omega)] if np.any(coef != 0.0) else []
    return _accumulate(model.n_points, [(pp.layout, terms)])


def _texture_column(model: CompiledModel, bases: DerivativeBases,
                    values: dict[str, float], ip: int, path: str) -> np.ndarray:
    """∂y/∂C for one texture coefficient: only the intensity scalar moves.

    The March-Dollase column's construction (:func:`_po_column`), with
    ``texture_intensity_grad`` supplying ∂intensity/∂C, and its reach: a split
    magnetic phase falls through to ``_peak_chain_column`` the same way.
    """
    dint = model.texture_intensity_grad(ip, path, values)
    if dint is None:
        return np.zeros(model.n_points)
    pp = bases.planes[ip]
    coef = np.where(pp.finite, _gather_per_line(pp.layout, dint), 0.0)
    terms = [(coef, pp.omega)] if np.any(coef != 0.0) else []
    return _accumulate(model.n_points, [(pp.layout, terms)])


def _scale_column(model: CompiledModel, bases: DerivativeBases,
                  values: dict[str, float], ip: int) -> np.ndarray:
    """∂y/∂scale for phase ip: its own contribution, divided by the scale.

    The scale enters ``phase_peaks`` exactly once, in ``base = scale · mult ·
    |F|²``, and every factor applied after it is independent of it — the
    March multiplier, the line weight, Lp, Sabine extinction (which reads the
    *raw* ``|F|²``, never the scaled product), specimen absorption, surface
    roughness, and the mask that zeroes a reflection pushed off the sphere.
    So the intensity is exactly linear in the scale, no position or width
    moves at all, and ∂intensity/∂scale is the intensity over the scale.

    That makes this the cheapest column in the Jacobian and it was the
    **dearest** before WP-1121: the peak-chain FD perturbed the scale and
    rebuilt the phase's whole scalar chain, which on the trigger case was
    1148 columns and 3.3 % of the fit, most of it a structure-factor
    evaluation that the perturbation could not have changed.  It cost that
    much *because* it could not change anything — the memoised blocks all
    hit, so the price was the ones a neighbouring cell column had evicted.

    **Not valid at ``scale == 0``**, where the true derivative is the whole
    unscaled chain and this expression is 0/0.  A scale's lower bound of 0 is
    reachable, so the caller tests the scale and leaves a dead phase to the
    FD path, which stays correct there.
    """
    scale = values[f"phases.{ip}.scale"]
    # WP-1343: the scale enters *each* component's ``base`` exactly once and
    # multiplies both, so both parts are its own contribution over the scale.
    # One part for every phase of every fit at the default.
    parts = []
    for pp in bases.components(ip):
        coef = np.where(pp.finite, pp.inten / scale, 0.0)
        parts.append((pp.layout,
                      [(coef, pp.omega)] if np.any(coef != 0.0) else []))
    return _accumulate(model.n_points, parts)


def _peak_equation_column(model: CompiledModel, bases: DerivativeBases,
                          values: dict[str, float], ip: int,
                          path: str) -> np.ndarray | None:
    """∂y/∂c for one coefficient of phase ip's peak equations, exact.

    :meth:`~rietx.model.forward.CompiledModel.peak_equation_partials` gives
    ∂(pos, w₁, w₂, intensity)/∂c per line, and the bases carry them onto the
    pattern as :func:`_peak_chain_at` carries its differences.  ``None``
    where the partials decline (an intensity factor at zero), and the caller
    then takes the scalar chain.
    """
    partials = model.peak_equation_partials(ip, values, path)
    if partials is None:
        return None
    pp = bases.planes[ip]
    lay = pp.layout
    if not len(lay.i0):
        return np.zeros(model.n_points)
    d_pos, d_w1, d_w2, d_i = (lay.gather(partials, slot) for slot in range(4))
    terms = []
    with np.errstate(invalid="ignore"):
        d_i = np.where(pp.finite, d_i, 0.0)
        coefs = [np.where(pp.finite, pp.inten * x, 0.0) for x in (d_pos, d_w1, d_w2)]
    if np.any(d_i != 0.0):
        terms.append((d_i, pp.omega))
    for coef, plane, what in zip(coefs, (pp.d_pos, pp.d_gamma, pp.d_eta),
                                 ("position", "width", "mixing")):
        if np.any(coef != 0.0):
            _require_basis(plane, path, what)
            terms.append((coef, plane))
    return _accumulate(model.n_points, [(lay, terms)])


def _instrument_equation_column(model: CompiledModel, bases: DerivativeBases,
                                values: dict[str, float],
                                path: str) -> np.ndarray | None:
    """∂y/∂c for one coefficient of the instrument's shift equation, exact
    (WP-2155).

    :meth:`~rietx.model.forward.CompiledModel.instrument_equation_partials`
    gives ∂pos/∂c per phase and line, and each phase's position plane
    carries it onto the pattern, as :func:`_peak_equation_column` carries
    a phase's own shift.  ``None`` where the partials decline, and the
    caller then takes the scalar chain.

    A coefficient of the instrument's ``tail_extent`` equation takes
    :func:`_tail_equation_column` instead (WP-2351).
    """
    if model.inst_tail is not None and any(
            p == path for _n, p in model.inst_tail.paths):
        return _tail_equation_column(model, bases, values, path)
    partials = model.instrument_equation_partials(values, path)
    if partials is None:
        return None
    parts = []
    for ip, rows in partials.items():
        pp = bases.planes[ip]
        lay = pp.layout
        if not len(lay.i0):
            continue
        d_pos = lay.gather(rows, 0)
        with np.errstate(invalid="ignore"):
            coef = np.where(pp.finite, pp.inten * d_pos, 0.0)
        terms = []
        if np.any(coef != 0.0):
            _require_basis(pp.d_pos, path, "position")
            terms.append((coef, pp.d_pos))
        parts.append((lay, terms))
    return _accumulate(model.n_points, parts)


def _tail_equation_column(model: CompiledModel, bases: DerivativeBases,
                          values: dict[str, float],
                          path: str) -> np.ndarray | None:
    """∂y/∂c for one coefficient c of the instrument's ``tail_extent``
    equation, exact (WP-2351).

    The extent m is the equation read at each line's drawn 2θ
    (:meth:`~rietx.model.forward.CompiledModel.tail_extents`), and nothing
    else reads a tail coefficient: the drawn position, the widths and the
    intensity do not move with it.  So ∂y/∂c = Σ I·(∂m/∂c)·∂Ω/∂m, with
    ∂m/∂c the expression's exact gradient
    (:meth:`~rietx.params.expression.Expression.gradient`, a table's segment
    slope included) at the rows' positions, and ∂Ω/∂m the ``d_tail`` plane.
    A row whose position or extent is not finite draws extent 0 and gets a
    zero coefficient, as
    :meth:`~rietx.model.forward.CompiledModel.tail_extents` gives it.  ``None`` where a
    phase draws its magnetic component on its own family (a second set of
    positions), and the caller then takes the scalar chain.
    """
    eq = model.inst_tail
    names = [name for name, _ in eq.paths]
    k = next(i for i, (_, p) in enumerate(eq.paths) if p == path)
    if any(model.mag_split(ip) for ip in range(len(model.phases))):
        return None
    coefficients = eq.coefficient_values(values)
    parts = []
    for pp in bases.planes:
        lay = pp.layout
        if not len(lay.i0):
            continue
        finite = pp.finite & np.isfinite(pp.pos)
        safe = np.where(finite, pp.pos, 0.0)
        m, grads = eq.expression.gradient(
            {"theta": np.radians(0.5 * safe), "two_theta": safe, **coefficients},
            names)
        m = np.broadcast_to(m, safe.shape)
        g = np.broadcast_to(grads[k], safe.shape)
        with np.errstate(invalid="ignore"):
            coef = np.where(finite & np.isfinite(m) & np.isfinite(g),
                            pp.inten * g, 0.0)
        terms = []
        if np.any(coef != 0.0):
            _require_basis(pp.d_tail, path, "tail extent")
            terms.append((coef, pp.d_tail))
        parts.append((lay, terms))
    return _accumulate(model.n_points, parts)


def _axial_column(model: CompiledModel, bases: DerivativeBases,
                  which: int) -> np.ndarray:
    """∂y/∂θ_c for S/L (which=8) or H/L (which=9) from the node-FD bases.

    The plane holds zeros at symmetric rows, so one term over all rows is
    the loop over FCJ rows with ±0 additions interleaved — bitwise neutral.
    """
    parts = []
    # WP-1343: the magnetic component's planes join the loop where they exist;
    # ``planes_mag`` is empty of them for every fit at the default, so the
    # iteration is the one over ``bases.planes`` it replaces.
    for pp in [*bases.planes, *(q for q in bases.planes_mag if q is not None)]:
        plane = pp.d_sl if which == 8 else pp.d_hl
        if plane is None:
            continue
        coef = np.where(pp.finite, pp.inten, 0.0)
        parts.append((pp.layout,
                      [(coef, plane)] if np.any(coef != 0.0) else []))
    return _accumulate(model.n_points, parts)


def _pawley_intensity_columns(model: CompiledModel, bases: DerivativeBases,
                              values: dict[str, float], sqrt_w: np.ndarray,
                              J: np.ndarray, n_table: int, n_below: int) -> None:
    """Exact analytic columns for the Pawley intensity block.

    ``I_k`` enters y linearly and only through its own peak: ∂y/∂I_k =
    Σ_lines w_l·Ω_lk on the reflection's window (the same argument as the
    background coefficients — take the exact column, never FD).  The overlap
    restraint rows are ∂(R·I)/∂I = R, appended below the data (and background
    penalty) rows, then the intensity-penalty diagonal (WP-2368).
    """
    if is_tof_model(model):
        # a white beam has no emission line, and its Bragg sum carries the two
        # channel factors ``CompiledTOFModel.phase_component`` applies
        w_lines = [1.0]
        factor = model.channel_factor(values)
        data_w = sqrt_w if factor is None else sqrt_w * factor
    else:
        n_lines = len(model.line_wavelengths)
        w_lines = [values[f"instrument.source.lines.{il}.weight"] for il in range(n_lines)]
        data_w = sqrt_w
    pb = model.pawley
    for ip, (a, b) in enumerate(pb.phase_slices):
        r0, r1 = pb.refl_slices[ip]
        if a == b:
            continue      # a phase fitted from its structure owns no column (WP-2321)
        if r1 - r0 == b - a:
            for (il, k, i0, i1, omega, *_rest) in bases.entries[ip]:
                J[i0:i1, n_table + a + k] += -data_w[i0:i1] * (w_lines[il] * omega)
            continue
        # a merged column (WP-2315) is its members' columns weighted by share
        col, share = pb.refl_col[r0:r1], pb.share[r0:r1]
        for (il, k, i0, i1, omega, *_rest) in bases.entries[ip]:
            J[i0:i1, n_table + col[k]] += -data_w[i0:i1] * (w_lines[il] * share[k] * omega)
    n_res = 0
    if model.pawley.restraint is not None:
        # bound the write to exactly the Pawley-restraint stripe: soft-restraint
        # rows (WP-0406) sit below it when a Rietveld phase beside a Pawley
        # one carries restraints (WP-2321)
        n_res = model.pawley.restraint.shape[0]
        J[n_below:n_below + n_res, n_table:] = model.pawley.restraint
    if pb.penalty_cols is not None:
        # the intensity-penalty rows (WP-2368): a diagonal below the restraint
        k = len(pb.penalty_cols)
        J[n_below + n_res + np.arange(k), n_table + pb.penalty_cols] = pb.penalty_scale


#: Largest fraction of the Pawley intensity block's entries that may be
#: nonzero for its normal matrix to be formed sparse
#: (:func:`_pawley_normal_equations`); past it the stage keeps the dense
#: build, bit for bit the path before WP-2011.  A sparse product's work grows
#: as the square of this fraction and BLAS's not at all: measured on banded
#: windows (macOS arm64), the two break even at 0.05 both at 5 995 × 343 and
#: at 59 498 × 2 224, and at 0.2 the sparse one is 12-13× slower.  11-BM NAC's
#: candidates sit at 0.022-0.023, where the sparse build took a monoclinic
#: candidate's fit from 47 s to 34 s (one run each) against a probe that built
#: A dense and then preconditioned it.  A lab pattern's Lorentzian windows
#: reach much further: FAP.XRA's closing stage, on windows dropping 1e-3 of
#: each peak, sits at 0.38 where its other stages sit at 0.03, and there the
#: sparse build took 115 ms against 2 ms.  Past the cut the step has the
#: dense free block's exact (shifted) Cholesky factor and a projected search
#: (:func:`.bccg.projected_cg`): on lab pseudo-symmetric candidates there
#: (zircon and corundum as monoclinic, 601 and 576 columns, 0.06) the largest
#: solve took 157 and 128 products against 1204 and 1154, readings unchanged.
#: Below it the step had an incomplete LU until WP-2315, which spent whole
#: budgets on a nearly singular block (FAP as monoclinic C, 944 columns,
#: 0.041; a user's unpublished large-cell two-phase pattern, 1 640 columns).  The
#: sparse free block now takes its complete factor, the dense path's method,
#: so both sides of the cut solve the step the same way.  The cut still
#: chooses how A is built, and how :func:`.lm._max_shift_over_esd` reads it.
PAWLEY_SPARSE_DENSITY = 0.05


def _pawley_tail_pattern(model: CompiledModel) -> tuple[np.ndarray, np.ndarray]:
    """Where the Pawley intensity columns of :func:`_make_jacobian` can be
    nonzero, as CSC ``(row indices, indptr)`` over the intensity block.

    A column is nonzero on its reflection's windows, one per emission line,
    and on the Pawley-restraint rows that name it.
    :func:`_pawley_intensity_columns` is its one writer, every other branch of
    :func:`_make_jacobian` writing ``[:, :n_table]``.  The windows are frozen
    at stage compile, so this reads every row of ``CompiledPhase.batch``, a
    superset of the finite rows a call writes, and never θ.
    """
    _data, _pen, pawley_blk, _restr, _origin = row_layout.layout(model)
    rows, cols = [], []
    pb = model.pawley
    for ip, cp in enumerate(model.phases):
        lay = cp.batch
        if lay is None or not len(lay.i0) or cp.mode != "pawley":
            continue
        r0, _r1 = pb.refl_slices[ip]
        width = lay.width.astype(np.intp)
        first = np.repeat(np.cumsum(width) - width, width)
        rows.append(np.repeat(lay.i0.astype(np.intp), width)
                    + np.arange(int(width.sum()), dtype=np.intp) - first)
        # a reflection's column: its own, or its merged group's (WP-2315)
        cols.append(np.repeat(pb.refl_col[r0 + lay.k.astype(np.intp)], width))
    n_res = 0
    if model.pawley.restraint is not None:
        n_res = model.pawley.restraint.shape[0]
        r_rows, r_cols = np.nonzero(model.pawley.restraint)
        rows.append(pawley_blk.start + r_rows.astype(np.intp))
        cols.append(r_cols.astype(np.intp))
    if pb.penalty_cols is not None:
        # the intensity-penalty diagonal below the restraint rows (WP-2368)
        rows.append(pawley_blk.start + n_res
                    + np.arange(len(pb.penalty_cols), dtype=np.intp))
        cols.append(pb.penalty_cols)
    row = np.concatenate(rows) if rows else np.zeros(0, dtype=np.intp)
    col = np.concatenate(cols) if cols else np.zeros(0, dtype=np.intp)
    # column-major and without repeats: two lines' windows of one reflection
    # overlap, and a repeated entry would be summed into the column twice
    order = np.lexsort((row, col))
    row, col = row[order], col[order]
    keep = np.ones(len(row), dtype=bool)
    keep[1:] = (np.diff(row) != 0) | (np.diff(col) != 0)
    row, col = row[keep], col[keep]
    return row, np.searchsorted(col, np.arange(model.pawley.n + 1, dtype=np.intp))


def _pawley_normal_equations(model: CompiledModel, n_table: int):
    """``(JᵀJ, −Jᵀr)`` with the intensity block sparse, for
    :func:`.lm.minimize`'s ``normal_equations`` above its BVLS cut (WP-2011).

    The pattern is :func:`_pawley_tail_pattern`'s, read once per solve.  Each
    call gathers the tail's values over it from the dense J, which stays
    whole for the covariance.  Scanning the dense J for its nonzeros instead
    cost 0.32 s of a 0.48 s build at 61 000 × 2230.  A is returned CSR, b
    dense.  ``None`` where more than :data:`PAWLEY_SPARSE_DENSITY` of the
    block is in the pattern: the driver then forms A dense, as before.
    """
    from scipy import sparse

    n_rows, n_int = row_layout.n_rows(model), model.pawley.n
    row, indptr = _pawley_tail_pattern(model)
    if len(row) > PAWLEY_SPARSE_DENSITY * n_rows * n_int:
        return None
    tail = n_table + np.repeat(np.arange(n_int, dtype=np.intp), np.diff(indptr))

    def normal_equations(J, r: np.ndarray):
        Jh = to_host_fp64(J)
        Jt = Jh[:, :n_table]
        Jp = sparse.csc_matrix((Jh[row, tail], row, indptr), shape=(n_rows, n_int))
        A_pp = (Jp.T @ Jp).tocsr()
        b = -np.concatenate([Jt.T @ r, Jp.T @ r])
        if not n_table:
            return A_pp, b
        A_pt = sparse.csr_matrix(Jp.T @ Jt)
        A = sparse.bmat([[sparse.csr_matrix(lapack.gram(Jt.T)), A_pt.T], [A_pt, A_pp]],
                        format="csr")
        return A, b

    return normal_equations


def _column_extras(table: ParameterTable) -> list[list[str]]:
    """Per free column, the *other* physical paths it moves through C.

    Empty for a column that stands for itself alone.  Non-empty wherever a tie
    is live — the derived ones (a cubic ``b``←``a``, a Wyckoff coordinate
    behind its DOF) as much as a user's, which is what makes this a dispatch
    input rather than a special case: each analytic branch then declares the
    reach it can account for, and anything further falls to the whole-model FD
    column, which is exact because it decodes through C like the residual does.

    Read off the table's **declared** reach (``reach_block``), which is C
    itself unless a derived block is declared: a body DOF's column then also
    moves every body atom row, though no C row says so (WP-1804).
    """
    C = table.reach_block()
    free = table.free_paths
    csc = C.tocsc()
    paths = [e.path for e in table.entries]
    return [[paths[r] for r in csc.indices[csc.indptr[c]:csc.indptr[c + 1]]
             if paths[r] != free[c]]
            for c in range(len(free))]


def _column_identities(table: ParameterTable, extras: list[list[str]]
                       ) -> list[tuple[str, list[str], bool]]:
    """Per free column, the ``(path, extra, own)`` the dispatch below should read.

    Identity for every model parameter, so an unconstrained or dot-path-tied
    model dispatches exactly as it did before this existed.

    It is not the identity for a **named variable** (WP-1119), and that is the
    whole point.  Dispatch is by the free path's *name*, and a variable has a
    name no analytic branch was written for — so ``vars.B_metal`` driving four
    Biso rows fell straight to the whole-model FD column, while the same
    constraint written with ``phases.0.atoms.O1.biso`` as its master took the
    peak-chain branch.  Measured on a four-site LaB6 fit, that is a column
    8.6e-7 from the analytic one and one extra full residual evaluation per
    Jacobian, for a construct whose whole claim is to be a *renaming*.

    A variable moves no residual row of its own — the forward model never reads
    a ``vars.*`` path — so what it is, for dispatch, is exactly what it reaches.
    Two cases, and the second is narrower on purpose:

    * it reaches **one** path at coefficient exactly 1: the column *is* that
      parameter's column, so every branch applies, the closed-form ones
      included.  Their formulae assume ``p = θ_c``, which is what a unit
      coefficient means.
    * it reaches several, or one at any other coefficient: only the branches
      that read their coefficients off C may have it.  Those are
      ``_peak_chain_column`` (it perturbs θ and decodes, so every coefficient
      and constant is carried), ``_structural_df2`` (it reads the atom's
      rows out of C) and ``_site_df2`` (it reads every site row it moves
      out of the local Jacobian).  The closed-form linear branches exclude themselves,
      since each requires ``own``: true where the column is its named path's
      own (nothing else reached, at coefficient 1), false for one path at any
      other coefficient, whose ``extra`` is empty too.  Testing ``extra``
      alone let a variable at c = 0.5 onto a scale take ``_scale_column``,
      a column 2× the truth (#801, on ``main`` as well as with a body).

    Which of the reached paths *names* the column matters, and it is chosen
    rather than taken.  C's rows are in table order, so the lowest one is an
    accident of where a parameter sits in the model: a variable driving a
    Wyckoff DOF reaches ``[…atoms.O2.x, …atoms.O2.dof.0]`` and would be named by
    ``.x``, which matches no structural branch, sending a column that *is* a DOF
    to the peak chain — exact, but the slow way round, and it would make the
    paragraph above false.  So the name is taken from the paths whose **own**
    tie lists this column directly, which is the difference between what the
    variable drives (``dof.0``) and what that in turn drives (``.x``, by site
    symmetry).  Where every reached path is direct — the equal-Biso case, four
    rows all following the variable — the rule changes nothing.

    Read off the **declared** reach (``reach_block``), as ``_column_extras``
    is (WP-1805, the #773 follow-up): a variable driving a body's origin also
    moves every body atom row, which no C row says, and the extras returned
    here replace ``_column_extras``' for that column.  The *pattern* comes
    from there and the *coefficient* from C itself: a table with a block
    stores 1.0 at every entry of its reach, so read there every variable
    reaching one row looked like a unit tie (#801).  A derived row has no C
    entry and never stands alone — it arrives with the input it follows.
    """
    csc = table.reach_block().tocsc()
    coef = table.constraint_block()[0].tocsc()
    paths = [e.path for e in table.entries]
    out: list[tuple[str, list[str], bool]] = []
    for c, path in enumerate(table.free_paths):
        if not is_variable_path(path):
            out.append((path, extras[c], not extras[c]))
            continue
        sl = slice(csc.indptr[c], csc.indptr[c + 1])
        reach = [(paths[r], v) for r, v in zip(csc.indices[sl], csc.data[sl],
                                               strict=True) if paths[r] != path]
        # the paths this column drives *directly*, which is what may name it
        direct = [q for q, _ in reach
                  if (tie := table.entries[table._paths[q]].tie) is not None
                  and any(src == path for src, _ in tie.terms)]
        if direct:
            reach = ([pair for pair in reach if pair[0] == direct[0]]
                     + [pair for pair in reach if pair[0] != direct[0]])
        if not reach:
            # a declared variable nothing follows: it moves no row at all, so
            # its column is zero however it is built, and the FD path says that
            # in one residual evaluation without claiming a branch
            out.append((path, extras[c], False))
        else:
            unit = (len(reach) == 1
                    and coef[table._paths[reach[0][0]], c] == 1.0)
            out.append((reach[0][0], [q for q, _ in reach[1:]], unit))
    return out


def _within_atom(extra: list[str], site: str, kind: str) -> bool:
    """Whether every path this column also moves is one ``_structural_df2``
    reads: atom ``site``'s x, y, z rows for a coordinate DOF (``kind`` "dof"),
    its six U rows for an ADP DOF ("adp"), or another DOF of that kind on
    that atom.

    The site-symmetry ties always satisfy this, which is the case the branch
    was written for.  A user tie between two atoms' DOFs does not, and
    neither does a column that also reaches the atom's Biso or occupancy:
    the branch reads only one atom's x/y/z (or U) coefficients, so either
    would come back short.  Both take ``_site_df2`` instead (WP-2314
    angle 4), which sums every site row the column moves.
    """
    rows = ("x", "y", "z") if kind == "dof" else U_NAMES
    prefix = site + "."
    for p in extra:
        if not p.startswith(prefix):
            return False
        rest = p[len(prefix):]
        if rest not in rows and not re.fullmatch(rf"{kind}\.\d+", rest):
            return False
    return True


def _affected_phases(model: CompiledModel, path: str, extra: list[str]):
    """The phases whose peak scalars a column moves — its own and its tie's."""
    touched = [path, *extra]
    if any(not p.startswith("phases.") for p in touched):
        return range(len(model.phases))
    return sorted({int(p.split(".")[1]) for p in touched})


#: A group's columns are dependent when a singular value of their block of
#: ∂p/∂θ falls under this fraction of the largest.  Coefficients of one
#: target are exactly proportional, so theirs sit at rounding (1e-16).
_CHAIN_RANK_RTOL = 1e-10


def _chained_columns(model: CompiledModel, table: ParameterTable,
                     bases: DerivativeBases, theta: np.ndarray,
                     values: dict[str, float], cols: list[int],
                     identities: list[tuple[str, list[str], bool]],
                     typicals: np.ndarray,
                     intensities: list[np.ndarray] | None,
                     sqrt_w: np.ndarray, J: np.ndarray, n_data: int) -> None:
    """Write the peak-chain columns, a target's column once per group (WP-1964).

    Columns that move the same physical rows are grouped.  A group's block
    L of ∂p/∂θ (:meth:`ParameterTable.local_jacobian`, exact for an
    equation's rows) has rank r.  Where r is below the group's size, the
    columns are J_targets·L, so r directional columns along a basis of L's
    span serve them all: J_cols = D·X with L = B·X.  Every coefficient of
    a tie on ``cell.a`` is one direction, so one ``phase_peaks`` call per
    pattern serves the whole series of coefficients, where each column
    re-ran it before (1.48-1.52× on the Jacobian loop, WP-1325 § Measured).

    The step then sits on the moved rows, sized by :func:`fd_step` at each
    row's value and :func:`_row_typical`, the tightest row setting it.  On a
    coefficient it sat on θ, which a pattern near the reference turns into
    almost no move of the target.  A group of independent columns, a lone
    column included, keeps :func:`_peak_chain_column` and so stays
    bit-identical.  The grouping takes the general form, never a shortcut
    keyed on a name, since one coefficient may reach several targets.
    """
    reach = []
    for c in cols:
        path, extra, _ = identities[c]
        reach.append([q for q in (path, *extra)
                      if q in table._paths and not is_variable_path(q)])
    # union-find over shared rows
    parent = list(range(len(cols)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    owner: dict[str, int] = {}
    for i, rows in enumerate(reach):
        for q in rows:
            if q in owner:
                parent[find(i)] = find(owner[q])
            else:
                owner[q] = i
    groups: dict[int, list[int]] = {}
    for i in range(len(cols)):
        groups.setdefault(find(i), []).append(i)

    L = None
    lone: list[int] = []
    for members in groups.values():
        rows = sorted({q for i in members for q in reach[i]})
        block = None
        if len(members) > 1 and rows:
            if L is None:
                L = table.local_jacobian(np.asarray(theta, dtype=np.float64)).tocsc()
            idx = [table._paths[q] for q in rows]
            block = L[idx][:, [cols[i] for i in members]].toarray()
            sv = lapack.svd(block, compute_uv=False)
            rank = int(np.sum(sv > _CHAIN_RANK_RTOL * sv[0])) if sv[0] > 0 else 0
            if rank == 0 or rank >= len(members):
                block = None
        if block is None:
            lone.extend(cols[i] for i in members)
            continue
        _q, _r, piv = scipy.linalg.qr(block, pivoting=True, mode="economic")
        basis = block[:, piv[:rank]]
        coeffs = lapack.lstsq(basis, block, rcond=None)[0]
        affected = _affected_phases(model, rows[0], rows[1:])
        sizes = np.array([fd_step(values[q], _row_typical(table, q) or 1.0)
                          for q in rows])
        D = np.empty((n_data, rank), dtype=np.float64)
        for j in range(rank):
            d = basis[:, j]
            moved = d != 0.0
            h = float(np.min(sizes[moved] / np.abs(d[moved])))
            values_p = dict(values)
            for q, dq in zip(rows, d, strict=True):
                if dq != 0.0:
                    values_p[q] = values[q] + h * dq
            D[:, j] = _peak_chain_at(model, bases, values_p, h,
                                     identities[cols[members[piv[j]]]][0],
                                     intensities, affected, values=values)
        J[:n_data, [cols[i] for i in members]] = -sqrt_w[:, None] * (D @ coeffs)

    batch = [c for c in lone if _batch_admits(model, table, identities[c])]
    if len(batch) < _COLUMN_BATCH_MIN:
        batch = []
    batched = set(batch)
    for c in lone:
        if c in batched:
            continue
        path, extra, _ = identities[c]
        J[:n_data, c] = -sqrt_w * _peak_chain_column(
            model, table, bases, theta, values, c, path, intensities,
            affected=_affected_phases(model, path, extra),
            typical=typicals[c])
    if batch:
        _batched_chain_columns(model, table, bases, theta, values, batch,
                               identities, typicals, intensities, sqrt_w, J,
                               n_data)


#: The fewest admitted lone columns a Jacobian batches (WP-1945 design rule
#: 3): a batch of one is the plain path.  Tests set it past any column
#: count to build the per-column oracle.
_COLUMN_BATCH_MIN = 2

#: The paths whose every block in :meth:`CompiledModel.phase_peaks`
#: broadcasts a column axis elementwise (WP-1945): the widths' Caglioti and
#: size/strain coefficients, and the position shifts.
_BATCH_WIDTH = re.compile(
    r"instrument\.profile\.[uvwxy]$|phases\.\d+\.(gauss|lor)_(size|strain)$")
_BATCH_SHIFT = re.compile(
    r"instrument\.zero_shift$|instrument\.geometry\.sample_(displacement|transparency)$")
#: and a phase's cell, whose d every later block reads (WP-1945 task 5)
_BATCH_CELL = re.compile(r"phases\.(\d+)\.cell\.(a|b|c|alpha|beta|gamma)$")


def _batch_admits(model: CompiledModel, table: ParameterTable,
                  identity: tuple[str, list[str], bool]) -> bool:
    """Whether a lone peak-chain column joins the Jacobian's column batch.

    Every path it moves is a width, position-shift or cell parameter, the
    families whose builders broadcast (``_BATCH_WIDTH``, ``_BATCH_SHIFT``,
    ``_BATCH_CELL``).  Routed per column instead, each by its own reason:

    * a table with derived rows: ``decode`` writes them in python per
      column, and the batched decode is the affine product alone;
    * a position or cell column under an instrument shift equation, which
      an evaluator reads scalar by scalar;
    * a column reaching a phase with peak equations (WP-2107) or a magnetic
      component drawn on its own family (WP-1343), whose width builders
      are not held to the column axis by any test;
    * a cell column of a phase whose intensity reads the cell outside d:
      March-Dollase or texture (the angle to the axis), Sabine extinction
      evaluated (the cell volume), or a moment (the magnetic structure
      factor reads the cell itself).

    A named variable is admitted on what it reaches, as the dispatch reads
    it (``_column_identities``).
    """
    if table.derived:
        return False
    path, extra, _ = identity
    reached = (path, *extra)
    if not all(_BATCH_WIDTH.match(q) or _BATCH_SHIFT.match(q) or _BATCH_CELL.match(q)
               for q in reached):
        return False
    if model.inst_shift is not None and any(
            _BATCH_SHIFT.match(q) or _BATCH_CELL.match(q) for q in reached):
        return False
    for q in reached:
        if (m := _BATCH_CELL.match(q)) is not None:
            cp = model.phases[int(m.group(1))]
            if (cp.po_axis is not None or cp.tex_basis is not None
                    or cp.magnetic is not None
                    or (cp.mode == "rietveld" and not cp.skip_extinction)):
                return False
    return all(model.phases[ip].peq is None and not model.mag_split(ip)
               for ip in _affected_phases(model, path, extra))


def _batched_chain_columns(model: CompiledModel, table: ParameterTable,
                           bases: DerivativeBases, theta: np.ndarray,
                           values: dict[str, float], batch: list[int],
                           identities: list[tuple[str, list[str], bool]],
                           typicals: np.ndarray,
                           intensities: list[np.ndarray] | None,
                           sqrt_w: np.ndarray, J: np.ndarray, n_data: int) -> None:
    """Write ``batch``'s peak-chain columns, at most two ``phase_peaks``
    calls per phase for all of them (WP-1945).

    Each column is the one :func:`_peak_chain_column` writes, bit for bit.
    Its step is the same :func:`fd_step`.  Its perturbed values come from one
    product C·[θ + h_k e_k]ₖ over the rows the batch moves, row for row the
    CSR product ``decode`` makes per column.  Per phase, those values enter
    :meth:`CompiledModel.phase_peaks` as a :class:`ColumnBatch`: one for the
    columns moving that phase's cell and one for the rest.  A cell column
    turns every cell-keyed block into an array, so in one batch with the
    width and shift columns it would rebuild |F|² and the rest for each of
    them, where the memo holds them at the expansion point.  So the widths
    or positions of every column of a batch are one broadcast build, and
    every block no column of it moves is the memo's expansion point.  The
    gathers and finite-difference coefficients run over the (K, rows) block
    in the same elementwise arithmetic.  The scatter stays one call per
    column (design rule 7), its parts in :func:`_peak_chain_at`'s order.
    """
    hs = np.array([fd_step(theta[c], typicals[c]) for c in batch])
    moved, rows, P = _batched_decode(table, theta, batch, hs)
    at = {int(r): i for i, r in enumerate(rows)}
    paths = [table.entries[int(r)].path for r in rows]

    affected = [_affected_phases(model, *identities[c][:2]) for c in batch]
    by_phase: dict[int, list[int]] = {}
    for k, aff in enumerate(affected):
        for ip in aff:
            by_phase.setdefault(ip, []).append(k)

    # per (phase, component, column): the layout and that column's row of
    # the coefficient blocks
    blocks: dict[tuple[int, int, int], tuple] = {}
    for ip, ks_phase in by_phase.items():
        # A column moving this phase's cell makes every cell-keyed block
        # (d, |F|², Lp, absorption, positions, widths) an array, so one in a
        # batch would rebuild those blocks for every column beside it.  The
        # cell columns take their own batch, and the rest keep the memo's.
        prefix = f"phases.{ip}.cell."
        cell_ks = [k for k in ks_phase
                   if any(paths[at[int(r)]].startswith(prefix) for r in moved[k])]
        in_cell = set(cell_ks)
        rest_ks = [k for k in ks_phase if k not in in_cell]
        for ks in (cell_ks, rest_ks):
            if not ks:
                continue
            sub = sorted({at[int(r)] for k in ks for r in moved[k]})
            varied = {paths[i]: P[i, ks][:, None] for i in sub}
            batch_values = ColumnBatch(values, varied)
            h = hs[ks][:, None]
            for component, pp in enumerate(bases.components(ip)):
                lay = pp.layout
                if not len(lay.i0):
                    continue
                peaks_p = model.phase_peaks(
                    ip, batch_values, None if intensities is None else intensities[ip],
                    component=component)
                pos1, w1p, w2p, int1 = (_gather_columns(lay, peaks_p, slot, len(ks))
                                        for slot in range(4))
                pair = pp.finite & np.isfinite(pos1)
                with np.errstate(invalid="ignore"):
                    d_i = np.where(pair, (int1 - pp.inten) / h, 0.0)
                    c_p = np.where(pair, pp.inten * ((pos1 - pp.pos) / h), 0.0)
                    c_g = np.where(pair, pp.inten * ((w1p - pp.w1) / h), 0.0)
                    c_e = np.where(pair, pp.inten * ((w2p - pp.w2) / h), 0.0)
                    # WP-2324: the box width, the fifth per-peak scalar, read
                    # off the same column-batched positions (box_widths
                    # broadcasts over the column axis like the shapes)
                    c_b = None
                    if pp.box is not None:
                        boxes = model.box_widths(batch_values, peaks_p)
                        box1 = _gather_columns(
                            lay, [(b,) for b in boxes], 0, len(ks))
                        c_b = np.where(pair, pp.inten * ((box1 - pp.box) / h), 0.0)
                    # WP-2351: the tail extent in the same slot, read off the
                    # same positions (``tail_extents`` evaluates the equation
                    # elementwise, so it broadcasts over the column axis too)
                    if pp.tail is not None:
                        tails = model.tail_extents(batch_values, peaks_p)
                        tail1 = _gather_columns(
                            lay, [(t,) for t in tails], 0, len(ks))
                        c_b = np.where(pair, pp.inten * ((tail1 - pp.tail) / h), 0.0)
                for j, k in enumerate(ks):
                    blocks[ip, component, k] = (
                        pp, d_i[j], c_p[j], c_g[j], c_e[j],
                        None if c_b is None else c_b[j])

    for k, c in enumerate(batch):
        path = identities[c][0]
        parts = []
        for ip in affected[k]:
            for component in range(len(bases.components(ip))):
                if (ip, component, k) not in blocks:
                    continue
                pp, d_i, c_p, c_g, c_e, c_b = blocks[ip, component, k]
                terms = []
                if np.any(d_i != 0.0):
                    terms.append((d_i, pp.omega))
                # the fifth slot is the box's or the tail's, never both
                fifth = ((pp.d_box, "box width") if pp.box is not None
                         else (pp.d_tail, "tail extent"))
                for coef, plane, what in ((c_p, pp.d_pos, "position"),
                                          (c_g, pp.d_gamma, "width"),
                                          (c_e, pp.d_eta, "mixing"),
                                          (c_b, *fifth)):
                    if coef is not None and np.any(coef != 0.0):
                        _require_basis(plane, path, what)
                        terms.append((coef, plane))
                parts.append((pp.layout, terms))
        J[:n_data, c] = -sqrt_w * _accumulate(model.n_points, parts)


def _batched_decode(table: ParameterTable, theta: np.ndarray, batch: list[int],
                    hs: np.ndarray) -> tuple[list[np.ndarray], np.ndarray, np.ndarray]:
    """``decode(θ + h_k e_{c_k})`` for every column of ``batch`` at once.

    Returns ``(moved, rows, P)``: the table rows each column's C entries
    reach, their sorted union, and P[i, k], row ``rows[i]``'s value at
    column k's step.  Every other row decodes to its value at θ, since no
    product reading it sees the step.  P is the one CSR product ``decode``
    makes, over the K stepped vectors at once and only the rows they move;
    each of its rows sums that row's entries in the same order, so it is
    bit-equal to K decodes (``tests/test_batched_columns.py`` holds it).
    A table with derived rows is not batched (:func:`_batch_admits`).
    """
    K = len(batch)
    C = table._C
    csc = C.tocsc()
    moved = [csc.indices[csc.indptr[c]:csc.indptr[c + 1]] for c in batch]
    rows = np.unique(np.concatenate(moved))
    tp = np.repeat(np.asarray(theta, dtype=np.float64)[:, None], K, axis=1)
    tp[batch, np.arange(K)] += hs
    return moved, rows, C[rows] @ tp + table._d[rows][:, None]


def _gather_columns(lay, peaks: list[tuple], slot: int, n_cols: int) -> np.ndarray:
    """(K, R) :meth:`BatchLayout.gather` of a column-batched ``phase_peaks``
    result: a (K, n) line block gives each column its own row, an (n,) one
    the same row to every column."""
    out = np.empty((n_cols, len(lay.i0)))
    for il in range(len(lay.line_ptr) - 1):
        a, b = int(lay.line_ptr[il]), int(lay.line_ptr[il + 1])
        out[:, a:b] = np.asarray(peaks[il][slot])[..., lay.k[a:b]]
    return out


def _component_columns(model: CompiledModel, table: ParameterTable,
                       identities: list[tuple[str, list[str], bool]]
                       ) -> tuple[list[list[tuple[int, int, int]] | None], set[int]]:
    """Which columns an extra component's own evaluator can build (WP-2116).

    Two answers per column, both read off the column's whole reach, the free
    path and every path its ties move:

    * ``hump_reach[c]``: every reached path is a field of some compiled hump.
      It lists ``(table row, hump index, field index)`` for each, and the
      column is then the closed form of :func:`hump_partials`.  ``None``
      otherwise.
    * ``c in peak_cols``: every reached path is a field of some declared
      sharp peak, so the column is a forward difference of
      :meth:`CompiledModel.extra_peak_curve` alone.

    A column reaching anything else keeps the whole-model FD column.  That
    includes a hump tied to a cell, to the zero shift or to a peak, since no
    single component's evaluator sees the rest of what such a column moves
    (root CLAUDE.md, "An analytic Jacobian branch claims what one parameter
    name reaches").  A third member of ``Instrument.extra_components`` lands
    in neither set until its own evaluator is written, so it takes the
    whole-model column too, which is correct and only slow.

    The membership is read from the compiled model, ``component_paths`` for
    the humps and ``peak_components`` for the peaks, and never from a path's
    spelling.
    """
    hump_index = {p: (k, j) for k, triple in enumerate(model.component_paths)
                  for j, p in enumerate(triple)}
    peak_paths = {p for pc in model.peak_components for p in pc.paths.values()}
    hump_reach: list[list[tuple[int, int, int]] | None] = []
    peak_cols: set[int] = set()
    for c, (path, extra, _own) in enumerate(identities):
        reached = (path, *extra)
        if all(q in hump_index for q in reached):
            hump_reach.append([(table._paths[q], *hump_index[q]) for q in reached])
            continue
        hump_reach.append(None)
        if all(q in peak_paths for q in reached):
            peak_cols.add(c)
    return hump_reach, peak_cols


def _make_jacobian(model: CompiledModel, table: ParameterTable):
    """Mixed analytic/FD Jacobian of the residual w.r.t. the internal vector.

    In Pawley mode the vector is [table θ | intensities]; the table columns are
    built exactly as for Rietveld/Le Bail, then the intensity block gets its own
    exact linear columns (:func:`_pawley_intensity_columns`).

    **A moment angle's column is exact, except at a direction the symmetry
    fixes** (issue #1404, ruled by the magnetic-path owner).  The moment
    branch builds every moment column analytically, angles included.  At a
    build where an angle column (:func:`_moment_angle_sites`) is at most
    ``MOMENT_DIRECTION_SUPPORT`` of the largest modulus column of the sites
    it turns, that column alone takes the forward difference the dispatch
    would give it without the branch, for that build only.  The modulus
    column is built from :meth:`CompiledModel.moment_f2_grads` whether or
    not the modulus is free, so a modulus profile's refits, which hold it,
    test against the same reference.  Both norms are of the weighted data
    rows, as the stationary-angle test reads them.

    The reason is measured.  The pattern is even in an angle about such a
    direction, so its exact column is zero there to round-off (2.3e-16 of the
    modulus column on ``test_magnetic_moment_frame``'s fixture).  Where the
    direction is a maximum along the angle, a solver given that column can
    stop on it: on darwin/arm64 that fixture's fits stopped at φ = 0, χ² 10.9
    above the minima at φ = ±0.047.  The forward difference reads ½·r″·h
    there, 7.6e-7 of the modulus column, and walks off.  Away from such a
    direction the exact column is far above the floor, so a generic fit never
    takes the substitution and its Jacobian is the exact one.
    """
    sqrt_w = 1.0 / model.sigma
    free = table.free_paths
    n_table = len(free)
    # row extents from the one layout authority — the Jacobian writes into the
    # same blocks the residual stacks, so it must not re-derive them
    data_blk, pen_blk, pawley_blk, restr_blk, origin_blk = row_layout.layout(model)
    n_data, n_bkg_pen, n_restraint = data_blk.n, pen_blk.n, restr_blk.n
    n_rows = row_layout.n_rows(model)

    bkg_cols = {path: n for n, path in enumerate(model.bkg_paths)}
    axial_paths = {"instrument.geometry.axial_sl": 8, "instrument.geometry.axial_hl": 9}

    # Which *other* physical parameters each free column moves, read off the
    # affine block once (C is frozen for the run).  Every analytic branch below
    # is written for one named path and computes the rows *it* knows about, so a
    # column that reaches further than its own branch covers must not take that
    # branch: the missing dependence would silently leave the column short
    # rather than fail (WP-1070).  Empty for every untied column, which is why
    # an unconstrained model dispatches exactly as it did before.
    # **Does this model have analytic columns at all?**  Every branch of the
    # ladder below chains through per-emission-line planes, a pseudo-Voigt
    # profile basis and an FCJ node set, and a time-of-flight bank has none of
    # the three: its widths are polynomials in d, its shape is a back-to-back
    # exponential pair and there is no axial aperture.  So it declares
    # ``analytic_jacobian = False`` and every column but the linear background
    # ones takes the finite-difference fallback this function already carries,
    # which is exact for what it computes (it decodes through C exactly as the
    # residual does).  Read through ``getattr`` with a ``True`` default so the
    # constant-wavelength model needs no field and its dispatch is byte for
    # byte what it was — the gate is one ``elif`` and it can only fire on a
    # model that asked for it.
    analytic = getattr(model, "analytic_jacobian", True)
    extras = _column_extras(table)
    # What each column *is*, for dispatch.  Identity except for a named
    # variable, which has no branch of its own and is read as what it reaches.
    identities = _column_identities(table, extras)
    # every physical path some column of this Jacobian can move — the free
    # names plus everything their ties reach.  Any question of the form "can
    # this stage move X?" must be asked here rather than of ``free``, which is
    # the same distinction ``ParameterTable.moving_paths`` draws one rank down.
    # Read off ``identities``, so a variable contributes the physical paths it
    # drives rather than a ``vars.*`` name that answers every predicate "no".
    reach = {q for name, extra, _ in identities for q in (name, *extra)}
    # A column reaching background coefficients only is linear in θ whatever
    # its coefficients, so its closed form is Σₖ C[k, c]·(basis row k), read
    # off C — the one closed form that needs no ``own``.  Without it a
    # variable at c ≠ 1 fell to the FD fallback, which writes no penalty row
    # (#801).  ``None`` for every other column.  A coefficient a formula sets
    # has no row in C, so ``bkg_weights`` reads such a column's at each θ.
    coef_c = table.constraint_block()[0].tocsc()
    bkg_mix = [np.array([[bkg_cols[q], coef_c[table._paths[q], c]]
                         for q in (path, *extra)])
               if all(q in bkg_cols for q in (path, *extra)) else None
               for c, (path, extra, _) in enumerate(identities)]
    # The background coefficients a column moves when it also moves something
    # else, so the whole-model FD below can write their penalty rows.  Those
    # rows are linear in the coefficients, so they are written exactly from
    # the penalty matrix.  The FD writes the data rows alone, and a column
    # reaching a P-spline coefficient through a tie came back short on its
    # penalty rows before WP-2116's review found it.
    bkg_part = [None if bkg_mix[c] is not None or not any(
                    q in bkg_cols for q in (path, *extra))
                else np.array([[bkg_cols[q], coef_c[table._paths[q], c]]
                               for q in (path, *extra) if q in bkg_cols])
                for c, (path, extra, _) in enumerate(identities)]

    derived = table.derived_paths()
    #: per column reaching a background coefficient a formula sets, the table
    #: rows of ``bkg_mix``'s or ``bkg_part``'s coefficients, in their order
    bkg_formula = {c: [table._paths[q] for q in (path, *extra) if q in bkg_cols]
                   for c, (path, extra, _) in enumerate(identities)
                   if any(q in bkg_cols and q in derived for q in (path, *extra))}
    #: per column a formula carries further, the rows the formula sets
    formula_rows = {c: [table._paths[q] for q in (path, *extra) if q in derived]
                    for c, (path, extra, _) in enumerate(identities)
                    if any(q in derived for q in (path, *extra))}

    typicals = _fd_typicals(table, identities)
    hump_reach, peak_cols = _component_columns(model, table, identities)

    def chain_ok(path: str, extra: list[str]) -> bool:
        """Whether the peak chain's forward difference covers this column."""
        return model.scalar_chain_supported(path) and all(
            model.scalar_chain_supported(p) and p not in bkg_cols
            and p not in axial_paths for p in extra)

    fixed_intens = _lebail_snapshot(model)
    # the origin rows are linear in the coordinates, so their physical
    # partials are a constant of the solve: scattered once, never per call
    o_phys = (None if model.origin is None or not n_table
              else origin_partials(model.origin, table))
    # WP-2314: the atoms whose coordinate, ADP, Biso or occupancy gradients
    # the structural and site branches may read, per phase, so one expansion
    # of each phase's structure factor per evaluation serves them all.  A
    # superset is harmless (an atom asked for and never read costs one
    # bracket); a column whose atom is missing would raise, never return
    # short.
    struct_atoms: dict[int, tuple[set[int], set[int], set[int], set[int]]] = {}
    # the site columns' claim, decided once (C is frozen): every path the
    # column moves is a site row of one phase or a parameter of it the data
    # rows never read (``_site_reach_ok``)
    site_claim = [bool(path.startswith("phases.")
                       and _site_reach_ok(path.split(".")[1], path, extra))
                  for path, extra, _own in identities]
    site_idx = [c for c, site in enumerate(site_claim) if site]
    # each structural column's constraint direction, read off C once (C is
    # frozen for the run)
    struct_coeffs: dict[int, np.ndarray] = {}
    for (path, extra, _own), site in zip(identities, site_claim, strict=True):
        if ((dof := _STRUCTURAL_PATH.match(path))
                and _within_atom(extra, _atom_paths.split(path).base, dof.group(3))):
            want = struct_atoms.setdefault(int(dof.group(1)),
                                           (set(), set(), set(), set()))
            want[0 if dof.group(3) == "dof" else 1].add(
                model.phases[int(dof.group(1))].atom_places[dof.group(2)])
        elif site:
            for q in (path, *extra):
                if (row := _SITE_ROW_PATH.match(q)) is None:
                    continue
                want = struct_atoms.setdefault(int(row.group(1)),
                                               (set(), set(), set(), set()))
                name = row.group(3)
                want[0 if name in ("x", "y", "z") else 2 if name == "biso"
                     else 3 if name == "occ" else 1].add(
                         model.phases[int(row.group(1))].atom_places[row.group(2)])

    def jacobian(theta: np.ndarray) -> np.ndarray:
        if model.pawley is not None:
            intens = model.split_pawley_intensities(theta[n_table:])
            theta_t = theta[:n_table]
        else:
            intens = fixed_intens
            theta_t = theta
        values = table.decode(theta_t)
        J = np.zeros((n_rows, len(theta)), dtype=np.float64)
        fd_cols = []
        chain_cols: list[int] = []
        hump_cols: list[int] = []
        peak_fd_cols: list[int] = []
        bases: DerivativeBases | None = None
        # the aperture node-FD bases feed only the axial columns, so ask for
        # them only in a stage that will build those columns — two FCJ node
        # generations per (line, reflection) per iteration otherwise wasted
        # (WP-0605 task 0; the FitReport callers keep the full default)
        need_axial = any(p in axial_paths for p in reach)
        # ∂Ω/∂pos, ∂Ω/∂Γ and ∂Ω/∂η are read only through ∂pos/∂p, ∂Γ/∂p and
        # ∂η/∂p, so a stage refining nothing but intensities multiplies all
        # three by zero.  Asked over ``reach``, not ``free``: a tie carries a
        # column onto paths whose names never appear in the free list.
        # Nor does a model with no analytic columns: a bank's Pawley block asks
        # for Ω alone and its other columns are differences.
        need_profile = analytic and not all(
            _intensity_only(p, bkg_cols) for p in reach)

        def get_bases() -> DerivativeBases:
            nonlocal bases
            if bases is None:
                bases = model.derivative_bases(values, intens,
                                               axial_derivs=need_axial,
                                               profile_derivs=need_profile)
            return bases

        # WP-1327: one ∂|F_⊥|² per moment DOF, built once per phase per
        # evaluation and shared by every moment column of that phase
        moment_grads: dict[int, dict[tuple[int, int], np.ndarray]] = {}

        def get_moment_grads(ip: int) -> dict[tuple[int, int], np.ndarray]:
            if ip not in moment_grads:
                moment_grads[ip] = model.moment_f2_grads(ip, values)
            return moment_grads[ip]

        # the floor test's reference: one site's weighted modulus column norm,
        # built once per evaluation, free or held (issue #1404)
        modulus_norms: dict[tuple[int, int], float] = {}

        def modulus_norm(ip: int, j: int) -> float:
            if (ip, j) not in modulus_norms:
                col = _moment_f2_column(model, get_bases(), values, ip,
                                        get_moment_grads(ip)[(j, 0)])
                modulus_norms[ip, j] = float(np.linalg.norm(sqrt_w * col))
            return modulus_norms[ip, j]

        # WP-2314: likewise ∂|F_N|² per coordinate, ADP, Biso and occupancy
        # atom, one structure-factor expansion per phase per evaluation
        struct_grads: dict[int, tuple[dict, dict, dict, dict]] = {}

        def get_struct_grads(ip: int) -> tuple[dict, dict, dict, dict]:
            if ip not in struct_grads:
                struct_grads[ip] = model.structural_f2_grads(
                    ip, values, *(sorted(w) for w in struct_atoms[ip]))
            return struct_grads[ip]

        # ∂p/∂θ at this θ, shared by the site, moment, background and hump columns: C
        # itself unless a derived row (a formula) sets one of their paths,
        # whose coefficient then moves with θ
        lj_now: list[sparse.csc_matrix] = []

        def get_lj() -> sparse.csc_matrix:
            if not lj_now:
                lj_now.append(coef_c if not table.derived else table.local_jacobian(
                    np.asarray(theta_t, dtype=np.float64)).tocsc())
            return lj_now[0]

        def bkg_weights(part: np.ndarray, c: int) -> tuple[np.ndarray, np.ndarray]:
            """(design rows, ∂coefficient/∂θ_c) of the background a column moves."""
            w = (part[:, 1] if c not in bkg_formula
                 else get_lj()[bkg_formula[c], c].toarray().ravel())
            return part[:, 0].astype(np.intp), w

        def steep(c: int) -> bool:
            """No finite slope at this θ in a formula the column drives, such as
            ``sqrt(a)`` at a = 0: no closed form, so the forward difference."""
            return c in formula_rows and not np.isfinite(
                get_lj()[formula_rows[c], c].toarray()).all()

        # the site columns' ∂p/∂θ as dense vectors, one sparse read for them
        # all (a scalar index into a sparse matrix costs ~5 µs a call)
        lj_cols: dict[int, np.ndarray] = {}

        def get_lj_cols() -> dict[int, np.ndarray]:
            if not lj_cols and site_idx:
                lj_cols.update(zip(site_idx, get_lj()[:, site_idx].toarray().T,
                                   strict=True))
            return lj_cols

        # WP-2314 angle 2: each site column's ∂|F_N|², per phase, laid onto
        # the pattern as one block after the dispatch (``_site_columns``)
        site_pending: dict[int, list[tuple[int, np.ndarray | None]]] = {}

        for c, (path, extra, own) in enumerate(identities):
            if steep(c):
                fd_cols.append(c)
            elif bkg_mix[c] is not None:
                # y is linear in the coefficient: ∂y/∂c_n = basis row; the
                # penalty rows are linear too (√λ·D₂)
                n, w = bkg_weights(bkg_mix[c], c)
                J[:n_data, c] = -sqrt_w * (w @ model.bkg_design[n])
                if n_bkg_pen:
                    J[n_data:n_data + n_bkg_pen, c] = model.bkg_penalty[:, n] @ w
            elif not analytic:
                # the whole ladder below is skipped on a model that declares no
                # analytic columns; the background block above still runs,
                # because y is linear in those coefficients on either axis and
                # the exact column is cheaper than a residual evaluation
                fd_cols.append(c)
            elif hump_reach[c] is not None:
                hump_cols.append(c)
            elif c in peak_cols:
                peak_fd_cols.append(c)
            elif path in axial_paths and own:
                b = get_bases()
                if b.axial_ok:
                    J[:n_data, c] = -sqrt_w * _axial_column(
                        model, b, axial_paths[path])
                else:
                    fd_cols.append(c)
            elif ((dof := _STRUCTURAL_PATH.match(path))
                    and model.phases[int(dof.group(1))].mode == "rietveld"
                    and model.structural_grad_supported(int(dof.group(1)))
                    and _within_atom(extra, _atom_paths.split(path).base, dof.group(3))):
                ip = int(dof.group(1))
                j = model.phases[ip].atom_places[dof.group(2)]
                g_xyz, g_u, _gb, _go = get_struct_grads(ip)
                coord = dof.group(3) == "dof"
                if c not in struct_coeffs:
                    struct_coeffs[c] = np.array(
                        [coef_c[table._paths[f"{model.phases[ip].atom_bases[j]}.{name}"], c]
                         for name in (("x", "y", "z") if coord else U_NAMES)],
                        dtype=np.float64)
                site_pending.setdefault(ip, []).append(
                    (c, _structural_df2((g_xyz if coord else g_u)[j], struct_coeffs[c])))
            elif (site_claim[c] and model.mode == "rietveld"
                    and model.structural_grad_supported(
                        ip := int(path.split(".")[1]))
                    and model.phases[ip].mode == "rietveld"):
                site_pending.setdefault(ip, []).append(
                    (c, _site_df2(table, c, [path, *extra], get_struct_grads(ip),
                                  model.phases[ip].atom_places,
                                  get_lj_cols())))
            elif ((mom := _MOMENT_PATH.match(path))
                    and model.moment_grad_supported(int(mom.group(1)))
                    and _moment_reach_ok(path, extra)):
                ip = int(mom.group(1))
                col = -sqrt_w * _moment_column(
                    model, table, get_bases(), values, c, ip, [path, *extra],
                    get_moment_grads(ip), get_lj())
                sites = _moment_angle_sites(
                    [path, *extra], model.phases[ip].atom_places)
                if sites is not None and _moment_angle_on_floor(
                        float(np.linalg.norm(col)),
                        max(modulus_norm(ip, j) for j in sites)):
                    # at a direction the pattern is even about: the forward
                    # difference this column takes without the branch
                    (chain_cols if chain_ok(path, extra) else fd_cols).append(c)
                else:
                    J[:n_data, c] = col
            elif ((po := _PO_PATH.match(path))
                    and model.phases[int(po.group(1))].mode == "rietveld"
                    and own
                    and not model.mag_split(int(po.group(1)))):
                J[:n_data, c] = -sqrt_w * _po_column(
                    model, get_bases(), values, int(po.group(1)))
            elif ((tex := _TEXTURE_PATH.match(path))
                    and model.phases[int(tex.group(1))].mode == "rietveld"
                    and own
                    and not model.mag_split(int(tex.group(1)))):
                J[:n_data, c] = -sqrt_w * _texture_column(
                    model, get_bases(), values, int(tex.group(1)), path)
            elif ((sc := _SCALE_PATH.match(path))
                    and model.phases[int(sc.group(1))].mode == "rietveld"
                    and own and values[path] > 0.0):
                # exactly linear, so no perturbed ``phase_peaks``; the scale
                # test is the 0/0 fence _scale_column's docstring names, and
                # a phase sitting at zero falls through to the FD path below
                J[:n_data, c] = -sqrt_w * _scale_column(
                    model, get_bases(), values, int(sc.group(1)))
            elif ((pq := _PEQ_PATH.match(path)) and own
                    and not model.mag_split(int(pq.group(1)))
                    and (col := _peak_equation_column(
                        model, get_bases(), values, int(pq.group(1)), path))
                    is not None):
                J[:n_data, c] = -sqrt_w * col
            elif (_INST_PEQ_PATH.match(path) and own
                    and (col := _instrument_equation_column(
                        model, get_bases(), values, path)) is not None):
                J[:n_data, c] = -sqrt_w * col
            elif chain_ok(path, extra):
                chain_cols.append(c)
            else:
                fd_cols.append(c)

        for ip, pending in site_pending.items():
            cols = _site_columns(model, get_bases(), values, ip,
                                 [df2 for _c, df2 in pending])
            for (c, _df2), col in zip(pending, cols, strict=True):
                J[:n_data, c] = -sqrt_w * col

        if chain_cols:
            _chained_columns(model, table, get_bases(), theta_t, values,
                             chain_cols, identities, typicals, intens,
                             sqrt_w, J, n_data)

        if hump_cols:
            # Closed form, from the hump alone (WP-2116).  The column is
            # Σ_q (∂p_q/∂θ_c)·∂y/∂p_q over the hump rows it reaches, the
            # coefficient read off the local Jacobian, so a tie between two
            # humps' widths or a variable driving one is carried exactly.
            # A hump moves no penalty, Pawley or restraint row, so the rows
            # below the data stay at their zero initialisation, which is
            # their true value.
            # C itself unless a derived row (an expression) sets a hump field,
            # whose coefficient then moves with θ
            lj = get_lj()
            partials: dict[int, tuple[np.ndarray, ...]] = {}
            for c in hump_cols:
                col = np.zeros(n_data, dtype=np.float64)
                for row, k, j in hump_reach[c]:
                    coef = lj[row, c]
                    if coef == 0.0:
                        continue
                    if k not in partials:
                        pos, height, fwhm = model.component_paths[k]
                        partials[k] = hump_partials(
                            model.tt, values[pos], values[height], values[fwhm])
                    col += coef * partials[k][j]
                J[:n_data, c] = -sqrt_w * col

        if peak_fd_cols:
            # A declared sharp peak's columns, differenced on the peak curve
            # alone (WP-2116).  The Bragg sum does not read a peak path, so
            # this is the whole-model forward difference with the Bragg term
            # cancelled before it is computed: the same step, the same column
            # to rounding, and no Bragg evaluation.
            y0 = model.extra_peak_curve(values)
            for c in peak_fd_cols:
                h = fd_step(theta_t[c], typicals[c])
                tp = theta_t.copy()
                tp[c] += h
                yp = model.extra_peak_curve(table.decode(tp))
                J[:n_data, c] = -sqrt_w * ((yp - y0) / h)

        if fd_cols:
            # The declared fallback, for every column no branch above claims:
            # an unrecognised path, a column whose tie reaches past its
            # branch, an aperture column off its smooth side.  The difference
            # covers the data rows.  A background coefficient in the reach
            # adds its penalty rows, exactly, from ``bkg_part``.  The restraint
            # and origin rows are written below for every column, and no
            # table column moves a Pawley row.  Each column costs one whole-model
            # evaluation, every Bragg window included, plus ``r0``.  That cost
            # is why the extra components left this loop (WP-2116): on
            # acridine form IX at the closing windows, a free hump's three
            # columns and ``r0`` were 49 % of the Jacobian and 24 % of the
            # fit (issue #1418).
            r0 = sqrt_w * (model.y_obs - model.evaluate(values, intens))
            for c in fd_cols:
                h = fd_step(theta_t[c], typicals[c])
                tp = theta_t.copy()
                tp[c] += h
                moved = table.decode(tp)
                rp = sqrt_w * (model.y_obs - model.evaluate(moved, intens))
                J[:n_data, c] = (rp - r0) / h
                # a steep background-only column is ``bkg_mix``'s
                part = bkg_part[c] if bkg_part[c] is not None else bkg_mix[c]
                if n_bkg_pen and part is not None:
                    n, w = bkg_weights(part, c)
                    if not np.isfinite(w).all():          # steep: the same step's slope
                        w = np.array([(moved[p] - values[p]) / h
                                      for p in (identities[c][0], *identities[c][1])
                                      if p in bkg_cols])
                    J[n_data:n_data + n_bkg_pen, c] = model.bkg_penalty[:, n] @ w

        if model.pawley is not None:
            _pawley_intensity_columns(model, get_bases(), values, sqrt_w, J,
                                      n_table, pawley_blk.start)

        # ∂p/∂p_free at θ: C, with each derived row (a body atom's
        # coordinates) the block's local Jacobian chained through C
        # (WP-1804).  C small: dense is fine.  Built once for both blocks
        # below that chain through it
        cmat = (table.local_jacobian(
                    np.asarray(theta_t, dtype=np.float64)).toarray()
                if n_table and (model.restraints is not None
                                or o_phys is not None) else None)

        if model.restraints is not None and n_table:
            # One unconditional matrix block below the data/penalty/Pawley rows:
            # ∂row/∂θ_c = (R_phys @ C)[i,c], since decode gives
            # p = C·θ + d (and the derived rows after it).  Rietveld-only (the Pawley block is then
            # empty, so restr_blk starts right after the penalty rows), and the
            # rows touch table θ only — no Pawley-intensity columns.
            restr0 = restr_blk.start
            r_phys = restraint_partials(model.restraints, values, table)
            if model.restraint_weight_scale != 1.0:
                # eq (7)'s c_w, applied to the assembled block and never inside
                # restraint_partials — model.geometry calls that same function
                # at unit weight for the unweighted partials every reported
                # geometry esd is built from (WP-1074; CompiledModel's field
                # comment).  √ matches restraint_residual: c_w weights S_G, the
                # sum of these rows squared.
                r_phys = r_phys * math.sqrt(model.restraint_weight_scale)
            J[restr0:restr0 + n_restraint, :n_table] = r_phys @ cmat

        if o_phys is not None:
            # The origin restraint (WP-1912, Flack & Schwarzenbach 1988 eq 9):
            # linear in the coordinates, so its physical partials are the
            # frozen aₙ·Δ_p matrix, chained through C (and a body's derived
            # rows) as the soft-restraint block's are.  Never ×√c_w: the
            # origin is not a restraint the caller declared (CompiledModel's
            # field comment), so c_w = 0 must leave it in place.
            J[origin_blk.rows, :n_table] = o_phys @ cmat
        return J

    return jacobian


def _origin_shift_candidates(table: ParameterTable) -> list[tuple]:
    """``(column, {phase: (atoms it moves, occupancy path per atom)})``,
    each atom by its label, for each free column that could slide whole phases:
    it moves coordinates alone, in phases whose space group leaves the origin
    free along some direction.

    Read off the table's structure and never off a value, since one that a tie
    drives is stored as it was until the next commit.  What the column does at
    one θ, and which atoms scatter there, is :func:`_still_columns`'s to ask.
    """
    occupancies: dict[int, dict[str, str]] = {}
    for e in table.entries:
        if (row := _SITE_ROW_PATH.match(e.path)) and row.group(3) == "occ":
            occupancies.setdefault(int(row.group(1)), {})[row.group(2)] = e.path
    out = []
    for c, (path, extra, _own) in enumerate(
            _column_identities(table, _column_extras(table))):
        moved: dict[int, set[str]] = {}
        for q in (path, *extra):
            row = _SITE_ROW_PATH.match(q)
            if row and row.group(3) in ("x", "y", "z"):
                moved.setdefault(int(row.group(1)), set()).add(row.group(2))
            elif row or not (is_variable_path(q) or _SITE_PARENT_PATH.match(q)):
                break
        else:
            if moved and all(table._phase_floats(ip)[0] for ip in moved):
                out.append((c, {ip: (js, occupancies[ip]) for ip, js in moved.items()}))
    return out


#: How far rounding alone may take a slide's slopes off a slide, in eps of the
#: shift in Å (:func:`_still_columns`).  Some thirty operations carry an atom's
#: slope from the body's frame to Å (the turn, the cell's frame, the way back),
#: and their errors mostly cancel: 5.3 was the most in 5999 bodies turned onto
#: the floating directions of five polar groups, in cells as skewed as β = 140°.
_SLIDE_EPS = 16.0


def _still_columns(table: ParameterTable, theta: np.ndarray,
                   candidates: list[tuple]) -> dict[int, dict[int, set[str]]]:
    """The candidates that at ``theta`` only slide phases along floating origins,
    each with ``{phase: the atoms it carries along}``.

    In a polar group (P 1, P 2₁, Cc, …) the origin along a floating direction
    (:func:`~rietx.crystallography.wyckoff.floating_origin_basis`) is
    arbitrary (Flack & Schwarzenbach, 1988, *Acta Cryst.* A44, 499): moving
    every atom by one vector along it multiplies each F by a phase factor and
    leaves every |F|² as it was, so the data rows of such a column are zero in
    truth.  Computed, they are a sum over the atoms that cancels only to
    rounding, about 1e-16 of its terms.  The solver scales each column to unit
    length, so it reads that noise as a gradient: a P 1 phase holding one
    rigid body had its origin moved 4e11 cells in one stage, where a double no
    longer holds the body's shape and the commit refused it
    (``RIGID_BODY_TEMPLATE_DRIFT``).  The rule is the one
    ``RigidBodyBlock._zero_still_atoms`` applies to an atom at a turn's
    centre: a partial that is zero in truth is written as an exact zero.

    The same slide leaves a distance, an angle, a torsion or a plane as it was,
    since each reads differences of positions alone, and a floating direction is
    unchanged by every rotation part of the group, so an atom's image moves with
    it (``model.restraints.relative_atoms``).  Those restraint rows are zero in
    truth too, and :func:`_jacobian_for` writes them so where the column carries
    every atom of the row.  An atom that scatters nothing may be left behind, or
    moved at another rate, and a row that reads it is a real gradient: carried
    is asked of the slopes, atom by atom.

    One free column has to do it alone.  That is the origin of the only body
    in a phase, or a variable every atom's coordinate follows.  Where two or
    more columns slide the phase together, as with every atom free, each
    column is real and only their sum is flat, which the solver's eigenvalue
    cut (``lm._solve_step``) already takes out.

    Asked at each θ.  A body's internal can slide it along the axis in one
    pose and off it once the body turns: a Z-matrix distance from a leading
    dummy does.  And an atom at zero occupancy scatters nothing, so a column
    may leave it behind, but only while θ has it there: the occupancies are
    :meth:`~rietx.params.vector.ParameterTable.decode`'s, the ones the pattern
    is computed from.

    The slopes are compared in Å, to :data:`_SLIDE_EPS`, a rounding floor, so a
    column is taken for a slide only where its departure from one is within the
    rounding of the column itself.  Slopes summed down a Z-matrix come out apart
    by a spread that grows with the chain, so a distance hands the one partial to
    every line whose references show that it is carried
    (``fragments._carried_lines``).  Where they do not show it (two right angles
    that put a dummy and two atoms on one line), a slide of a body of some twenty
    atoms can still be missed, and its column is left as computed.  A slope that is zero for every atom is
    no slide: the column is left as it was computed.
    """
    values = table.decode(theta)
    seen: dict[int, list[str]] = {}
    for _c, phases in candidates:
        for ip, (_moved, occupancies) in phases.items():
            if ip not in seen:
                seen[ip] = [j for j, path in occupancies.items() if values[path] != 0.0]
    candidates = [(c, phases) for c, phases in candidates
                  if all(seen[ip] and moved.issuperset(seen[ip])
                         for ip, (moved, _occupancies) in phases.items())]
    if not candidates:
        return {}
    with np.errstate(invalid="ignore"):   # a formula with no finite slope here
        slopes = table.local_jacobian(theta).tocsc()
    slack = _SLIDE_EPS * np.finfo(np.float64).eps

    def carried(col: np.ndarray, ip: int, atoms: dict[str, str]) -> set[str]:
        """The atoms ``col`` moves by one shift along a floating direction of
        phase ``ip``, empty unless every atom that scatters is among them."""
        frame = np.asarray(cartesian_frame([values[f"phases.{ip}.cell.{k}"]
                                            for k in _CELL_NAMES]), dtype=np.float64)
        steps = {j: frame @ col[[table._paths[f"{_atom_paths.split(occ).base}.{x}"]
                                 for x in "xyz"]]
                 for j, occ in atoms.items()}
        shift = steps[seen[ip][0]]
        tol = slack * float(np.abs(shift).max())
        along = {j for j, step in steps.items() if np.abs(step - shift).max() <= tol}
        if not (tol > 0.0 and along.issuperset(seen[ip])):
            return set()
        floating = np.array(table._phase_floats(ip)[0], dtype=np.float64) @ frame.T
        if len(floating) == 3:      # P 1: no direction is off them
            return along
        # the part of the shift off the one floating axis, or off the plane of two
        if len(floating) == 1:
            off = np.cross(floating[0], shift) / np.linalg.norm(floating[0])
        else:
            normal = np.cross(*floating)
            off = normal @ shift / np.linalg.norm(normal)
        return along if np.abs(off).max() <= tol else set()

    out = {}
    for c, phases in candidates:
        col = slopes[:, [c]].toarray().ravel()
        moved = {ip: carried(col, ip, occupancies)
                 for ip, (_moved, occupancies) in phases.items()}
        if all(moved.values()):
            out[c] = moved
    return out


def _march_columns(model, table: ParameterTable) -> dict[int, list[str]]:
    """``{column: the March coefficients it moves}`` for each free column that
    moves nothing else, all of them on phases whose pattern is even about
    r = 1 to first order (``CompiledPhase.po_flat_at_one``, the cubic classes).

    Read off the reach, so a variable that drives one is a column too, and one
    that moves anything beside it is not.
    """
    flat = {f"phases.{ip}.preferred_orientation.r"
            for ip, cp in enumerate(model.phases) if getattr(cp, "po_flat_at_one", False)}
    if not flat:
        return {}
    out: dict[int, list[str]] = {}
    for c, extra in enumerate(_column_extras(table)):
        moved = [p for p in (table.free_paths[c], *extra) if not is_variable_path(p)]
        if moved and flat.issuperset(moved):
            out[c] = moved
    return out


def flat_march_columns(model, table: ParameterTable, theta: np.ndarray) -> dict[int, list[str]]:
    """The columns of :func:`_march_columns` whose every r is 1 at ``theta``.

    The factor departs from 1 as (r − 1)², so within √ε of 1 it is 1 to
    within about two rounding units, and "is 1" is that arithmetic: a report's start of 1 + 4e-16 is
    the same pattern as 1.  Their data rows are zero in truth, and computed
    they are rounding, which the solver's column scaling reads as a gradient and the
    covariance as an esd of 1e13.  :func:`_jacobian_for` writes them as zeros,
    the rule :func:`_still_columns` applies to an origin's slide, so r stays
    where it started and has no esd.  The guard asks this same question to say
    so (``staged.check_march_flat``).
    """
    columns = _march_columns(model, table)
    if not columns:
        return {}
    values = table.decode(np.asarray(theta, dtype=np.float64)[:len(table.free_paths)])
    return {c: paths for c, paths in columns.items()
            if all((values[p] - 1.0) ** 2 < np.finfo(np.float64).eps for p in paths)}


def _jacobian_for(model, table, backend: str):
    """The Jacobian callable for ``backend`` (lazy import keeps numpy pure).

    Every autodiff callable produces the same fp64 host array in the same
    row/column layout as :func:`_make_jacobian`; the residual used for
    cost/statistics and the TRF solve stay numpy whichever backend built the
    columns (WP-0402 for jax, WP-0408 for torch — ``"torch"`` is fp64 on CPU,
    ``"torch-mps"`` fp32 on the Apple GPU, since no Apple GPU has fp64).

    This is also the assembly's exit point, so it is where the WP-0403
    mixed-precision policy is applied: whichever backend built the columns,
    they cross ``linalg64``'s host boundary here — cast to fp64, then reduced
    per column if (and only if) a policy asked for it.  With the default fp64
    policy the wrapper is a plain ``np.asarray``, so the numpy path is
    unchanged.
    """
    if backend == "jax":
        from ..backend.jax_backend import make_jax_jacobian

        inner = make_jax_jacobian(model, table)
    elif backend in TORCH_DEVICES:
        from ..backend.torch_backend import make_torch_jacobian

        inner = make_torch_jacobian(model, table, device=TORCH_DEVICES[backend])
    elif backend == "numpy":
        inner = _make_jacobian(model, table)
    else:
        raise ValueError(f"unknown backend {backend!r}; "
                         f"available: numpy, jax, {', '.join(TORCH_DEVICES)}")

    candidates = _origin_shift_candidates(table)
    march = bool(_march_columns(model, table))
    n_table, n_data = len(table.free_paths), row_layout.layout(model)[0].n
    relative = []       # (rows, phase, atoms) of each restraint a slide leaves as it is
    if candidates and model.restraints is not None:
        first = row_layout.block(model, "soft_restraint").start
        relative = [(slice(first + rows.start, first + rows.stop), it.phase,
                     {_atom_paths.split(it.bases[j]).atom for j in atoms})
                    for it, (rows, _paths) in zip(model.restraints.items,
                                                  model.restraints.item_rows(), strict=True)
                    if (atoms := relative_atoms(it)) is not None]

    def jacobian(theta: np.ndarray) -> np.ndarray:
        J = inner(theta)
        if candidates:
            # any other row the column moves (a coordinate's target, the
            # origin's, a restraint to an atom left behind) is a real gradient
            still = _still_columns(table, np.asarray(theta, dtype=np.float64)[:n_table],
                                   candidates)
            for c, carried in still.items():
                J[:n_data, c] = 0.0
                for rows, ip, atoms in relative:
                    if carried.get(ip, set()).issuperset(atoms):
                        J[rows, c] = 0.0
        if march:
            # a restraint on r is a real gradient, so only the data rows
            J[:n_data, list(flat_march_columns(model, table, theta))] = 0.0
        # policy read per call, not per closure build: a `with precision_policy`
        # block around a refine must take effect on an already-built solver
        return get_precision_policy().cast_columns(J)

    return jacobian


def strain_cone_inequalities(model: CompiledModel, table: ParameterTable,
                             x0: np.ndarray) -> list["lm_mod.LinearInequality"]:
    """Stephens positivity rows σ²(M) = T·θ + c ≥ 0, one block per phase.

    σ²(M) is ``strain_monomials @ S`` and S is an *affine* function of the free
    vector (``decode`` gives p = C·θ + d), so the whole thing is linear in
    θ.  That is what makes it expressible to the bounded-LM driver
    and inexpressible to TRF.

    Three cases are skipped rather than enforced, all deliberately:

    * **a coefficient a formula sets** (``ParameterTable.derived_paths``), as
      :func:`gaussian_width_inequalities` skips one: it is written after C, so
      ``c`` would hold it at its start value while the solve moves it;
    * **no strain DOF free in this stage** — T is then identically zero, so the
      rows are a constant that the solver could never satisfy if it were
      already negative, and would silently freeze the step;
    * **an infeasible starting point** — feasibility is *maintained*, not
      restored, by the step (``lm._solve_constrained_step``).  The staged plans start
      from the isotropic limit S = ε²·[M²], which is strictly inside the cone,
      so this is the pathological case and not the normal one; when it does
      happen the existing ``STEPHENS_STRAIN_NOT_POSITIVE`` guard still fires on
      the result, which is the honest outcome.  The runner moves a caller's
      start that lies outside onto the isotropic ray before an LM stage
      solves (:func:`strain_cone_outside`), so a block reaches this skip only
      when the move could not be made.
    """
    return [block for block in _strain_cone_blocks(model, table)
            if not block.violated(x0).any()]


def strain_cone_outside(model: CompiledModel, table: ParameterTable,
                        x0: np.ndarray) -> list[str]:
    """The Stephens blocks, as ``phases.i.microstrain``, whose rows
    :func:`strain_cone_inequalities` would drop at ``x0``: a block the table
    frees, starting outside its cone on the stage's reflections.

    The drop's own test (:meth:`~.lm.LinearInequality.violated`), so a block
    named here is exactly one the LM driver would fit with no cone, and a
    block on the cone's face is not named (WP-2018 C12).
    """
    return [block.label for block in _strain_cone_blocks(model, table)
            if block.violated(x0).any()]


def _strain_cone_blocks(model: CompiledModel, table: ParameterTable
                        ) -> list["lm_mod.LinearInequality"]:
    """Every phase's σ²(M) ≥ 0 rows that something free reaches, bar a phase
    with a coefficient a formula sets, built
    whatever the start (:func:`strain_cone_inequalities`)."""
    from . import lm as lm_mod

    free = table.free_paths
    # no phase with a Stephens block: nothing to build, and C stays sparse
    if not free or all(cp.strain_monomials is None for cp in model.phases):
        return []
    C, d = table.constraint_block()
    C = C.toarray()
    derived = table.derived_paths()
    out: list[lm_mod.LinearInequality] = []
    for ip, cp in enumerate(model.phases):
        if cp.strain_monomials is None:
            continue
        if any(f"phases.{ip}.microstrain.{n}" in derived for n in S_NAMES):
            continue
        try:
            rows = [table._paths[f"phases.{ip}.microstrain.{n}"] for n in S_NAMES]
        except KeyError:                      # phase carries no microstrain block
            continue
        mono = np.asarray(cp.strain_monomials, dtype=np.float64)
        T = mono @ C[rows, :]
        c = mono @ d[rows]
        if not np.any(T):                     # nothing free in this direction
            continue
        # Λ(hkl) = √σ²(M): the residual is not differentiable on the
        # cone's face, so a step stops short of it (WP-2317)
        out.append(lm_mod.LinearInequality(T=T, c=c, label=f"phases.{ip}.microstrain",
                                           interior=True))
    return out


def texture_positivity_inequalities(model: CompiledModel, table: ParameterTable,
                                    x0: np.ndarray) -> list["lm_mod.LinearInequality"]:
    """P ≥ 0 at every reflection of the stage, one block per textured phase.

    P = 1 + (K·diag w)·c with c an affine function of θ, so the rows are linear
    in θ (WP-1960 D4).  K is taken at the stage's **starting** cell, because K
    follows the cell and a row must be a constant of the stage: a stage that
    frees the cell beside the coefficients holds P ≥ 0 to first order only,
    and ``TEXTURE_NOT_POSITIVE`` samples the answer.  Skipped as
    :func:`strain_cone_inequalities` skips: a coefficient a formula sets,
    nothing free in the direction, or a start already outside.  C = 0 starts
    strictly inside, at P = 1.
    """
    from . import lm as lm_mod

    if not table.free_paths or all(cp.tex_basis is None for cp in model.phases):
        return []
    C, d = table.constraint_block()
    C = C.toarray()
    values = table.decode(x0)
    derived = table.derived_paths()
    out: list[lm_mod.LinearInequality] = []
    for ip, cp in enumerate(model.phases):
        if cp.tex_basis is None or any(p in derived for p in cp.tex_paths):
            continue
        rows = [table._paths[p] for p in cp.tex_paths]
        cell = tuple(values[f"phases.{ip}.cell.{k}"]
                     for k in ("a", "b", "c", "alpha", "beta", "gamma"))
        kw = np.asarray(cp.tex_basis.evaluate(reflection_directions(
            cp.reflections.hkl, cp.tex_basis.rule, cell))) * cp.tex_weights
        T = kw @ C[rows, :]
        if not np.any(T):
            continue
        block = lm_mod.LinearInequality(T=T, c=1.0 + kw @ d[rows],
                                        label=f"phases.{ip}.texture")
        if block.violated(x0).any():
            continue
        out.append(block)
    return out


#: The three Lorentzian FWHM coefficients of a bank's ``ProfileTOF``, in the
#: order :func:`tof_gamma_inequalities` lays its basis ``(1, d, d²)``.
TOF_GAMMA_PATHS = tuple(f"instrument.source.profile_tof.gam{k}" for k in range(3))

#: The three Gaussian variance coefficients of a bank's ``ProfileTOF``, in the
#: order :func:`tof_sigma_sq_inequalities` lays its basis ``(1, d², d⁴)``.
TOF_SIGMA_SQ_PATHS = tuple(f"instrument.source.profile_tof.sig{k}" for k in range(3))


def tof_gamma_inequalities(model, table: ParameterTable,
                           x0: np.ndarray) -> list["lm_mod.LinearInequality"]:
    """γ(d) = gam0 + gam1·d + gam2·d² ≥ 0 on a time-of-flight bank, held inside
    the step (#1548 review, the bank's twin of
    :func:`lorentzian_width_inequalities`).

    ``compile_tof_model`` refuses a negative γ(d) at any reflection of the
    fitted range, and nothing stopped a stage from stepping there: a real bank
    converged at gam1 = −5.749.  A fit that did then raised from the closing
    compile, with no result, after every stage's work (Rule 1: protect work
    already done).  γ(d) couples three coefficients, so it is a cone, not a box
    (root ``CLAUDE.md``: a bound on a combination is an LM row).

    One row per distinct d: every reflection of the frozen list, at the
    starting cell (a stage that frees the cell beside the widths holds the rows
    to first order only, :func:`texture_positivity_inequalities`' rule), and
    the frozen fitted range's two ends (``CompiledTOFModel.d_range``), so the
    next stage's reflection list, drawn from a calibration that may have
    moved, starts inside too.  The sample's own Lorentzian terms
    (``tof_sample_gamma``) have floors of 0 and are left out, so the row is
    the instrument's γ alone, which is what the compile refuses.

    Skipped as the other builders skip: not a bank; no γ coefficient a free
    column reaches; a derived γ.  A row the start violates is dropped.  The
    TRF driver has no rows, and the compile's refusal stays its guard.
    """
    return _tof_polynomial_inequalities(
        model, table, x0, TOF_GAMMA_PATHS, (0, 1, 2),
        "instrument.source.profile_tof γ(d)")


def tof_sigma_sq_inequalities(model, table: ParameterTable,
                              x0: np.ndarray) -> list["lm_mod.LinearInequality"]:
    """σ²(d) = sig0 + sig1·d² + sig2·d⁴ ≥ 0 on a time-of-flight bank, held
    inside the step: :func:`tof_gamma_inequalities`' twin for the Gaussian
    variance (WP-2146).

    Each coefficient's own floor of 0 kept σ² ≥ 0 until WP-2146, whose reader
    hands a facility file's negative sig-2 (POLARIS bank 5: σ² = 29.2187 d² −
    1.81041 d⁴) to the fit with no lower bound, because σ²(d) was positive
    over the bank's range at read.  Freed, a stage could then step σ² below
    zero inside the data, and ``compile_tof_model`` refuses that at the
    closing compile after every stage's work.  σ²(d) couples three
    coefficients, so it is a cone, not a box (root ``CLAUDE.md``; WP-1938 D8).
    The rows, their d points, their skip rules and the TRF arm are
    :func:`tof_gamma_inequalities`'; the sample's Gaussian terms are left out
    for the same reason, since the compile refuses the instrument's σ² alone.
    """
    return _tof_polynomial_inequalities(
        model, table, x0, TOF_SIGMA_SQ_PATHS, (0, 2, 4),
        "instrument.source.profile_tof σ²(d)")


def _tof_polynomial_inequalities(model, table: ParameterTable, x0: np.ndarray,
                                 paths: tuple[str, ...], powers: tuple[int, ...],
                                 label: str) -> list["lm_mod.LinearInequality"]:
    """Σₖ θₖ·d^powers[k] ≥ 0 over a bank's d points, for the three ``paths``
    (:func:`tof_gamma_inequalities` documents the rows)."""
    from . import lm as lm_mod

    if not is_tof_model(model) or not table.free_paths:
        return []
    if any(q in table.derived_paths() for q in paths):
        return []
    try:
        rows = [table._paths[q] for q in paths]
    except KeyError:
        return []
    C, d0 = table.constraint_block()
    C = C.toarray()[rows, :]
    if not np.any(C):
        return []
    values = table.decode(x0)
    ds: list[np.ndarray] = []
    if model.d_range is not None:
        ds.append(np.asarray(model.d_range, dtype=np.float64))
    for ip, cp in enumerate(model.phases):
        if len(cp.reflections.hkl) == 0:
            continue
        cell = tuple(values[f"phases.{ip}.cell.{k}"]
                     for k in ("a", "b", "c", "alpha", "beta", "gamma"))
        ds.append(np.asarray(d_spacings(cp.reflections.hkl, *cell), dtype=np.float64))
    if not ds:
        return []
    d = np.unique(np.concatenate(ds))
    basis = np.stack([d ** k for k in powers], axis=1)
    T = basis @ C
    c = basis @ d0[rows]
    keep = ~lm_mod.LinearInequality(T=T, c=c).violated(x0)
    if not keep.any():
        return []
    T, c = np.ascontiguousarray(T[keep]), c[keep].copy()
    # each face a margin inside zero, :func:`tied_bound_inequalities`' rule
    # and for its reason: the polished step holds a row only to its rounding,
    # and the closing compile reads the polynomial itself.  A start inside the
    # margin keeps its face on zero, where the compile's on-face reading
    # covers it.
    slack = T @ x0 + c
    margin = TIED_BOUND_MARGIN * (np.abs(T) @ np.abs(x0) + np.abs(c))
    c = np.where(slack >= margin, c - margin, c)
    return [lm_mod.LinearInequality(T=T, c=c, label=label)]


def _equation_width_rows(model: CompiledModel, table: ParameterTable, C: np.ndarray,
                         derived, values: dict, x0: np.ndarray, ip: int, target: str,
                         d_refl, tt_lines, masks, *, squared: bool = False):
    """(T, c) of phase ip's ``target`` equation at the width rows' reflections,
    or ``None`` where it adds nothing exact (WP-2153).

    The rows are the reflections ``masks`` keeps on each emission line of
    ``tt_lines``, in that order, the order the calling builder stacks its own.
    ``d_refl`` is the reflections' d-spacings at the stage's starting cell.
    The term is exact in two cases.  Where none of the equation's
    coefficients is free, its value at the frozen angles is a constant, and it
    goes into c as it stands (squared for ``gauss_fwhm``, which enters Γ_G² as
    f²).  Where the equation is affine in its coefficients
    (:func:`~rietx.model.peak_equations.is_affine`), its value is
    f₀ + G·(p − p₀) exactly, G its coefficient gradient and p the
    coefficients' rows of C·θ + d, so the block is T = G·C and
    c = f₀ − T·θ₀.  Otherwise ``None``: a ``gauss_fwhm`` term with a free
    coefficient (f² is never affine, and since it cannot be negative the row
    without it stays a sufficient condition), a non-affine term with a free
    coefficient, a coefficient that is a derived row, or a value that is not
    finite at some reflection.  The caller then keeps the row of the built-in
    terms alone, as before WP-2153, and ``PEAK_WIDTH_NOT_POSITIVE`` reports
    the total at the answer.

    Exact at the frozen angles, like the built-in terms: an equation reading
    ``d``, ``theta`` or ``two_theta`` follows a free cell, λ or zero shift
    in the forward model, and the row stays where the stage started.
    """
    from ..model.peak_equations import gradient as peq_gradient
    from ..model.peak_equations import is_affine

    peq = model.phases[ip].peq
    if peq is None or target not in peq.equations:
        return None
    eq = peq.equations[target]
    if any(path in derived for _name, path in eq.paths):
        return None
    idx = [table._paths[path] for _name, path in eq.paths]
    held = not np.any(C[idx, :]) if idx else True
    if not held and (squared or not is_affine(eq)):
        return None
    cell = model._phase_cell(ip, values)
    frame = peq.frame.at(cell)
    f_rows, g_rows = [], []
    for tt, keep in zip(tt_lines, masks, strict=True):
        tt = np.asarray(tt, dtype=np.float64)
        with np.errstate(all="ignore"):
            f, parts = peq_gradient(eq, values, frame, d=d_refl,
                                    theta=np.radians(0.5 * tt),
                                    two_theta=model.apparent_two_theta(tt, values))
        f_rows.append(f[keep])
        if not held:
            g_rows.append(np.column_stack(parts)[keep] if parts
                          else np.zeros((int(np.count_nonzero(keep)), 0)))
    f = np.concatenate(f_rows) if f_rows else np.empty(0)
    if not np.all(np.isfinite(f)):              # no row is better than a NaN one
        return None
    if held:
        return np.zeros((f.size, C.shape[1])), (f * f if squared else f)
    T = np.vstack(g_rows) @ C[idx, :]
    return T, f - T @ x0


def gaussian_width_inequalities(model: CompiledModel, table: ParameterTable,
                                x0: np.ndarray) -> list["lm_mod.LinearInequality"]:
    """Γ_G² ≥ ``caglioti._MIN_GAMMA_G2`` at every reflection, one block per phase.

    ``gaussian_fwhm`` takes Γ_G = √max(Γ_G², ε) with ε = 1e-8 deg².  Under it
    every Gaussian width column is exactly zero, so a stage that steps there
    stops in place.  LM's bounded step reaches it (WP-1938 D7).  With W's
    floor at 0 it landed W exactly there, and with U and V near 0 that put
    Γ_G² under ε at every point: on the manual's minimal NAC call (macOS
    arm64, ``[dev]``) the fit ended at Rwp 0.18028 against TRF's 0.13375.  W's
    floor is ε since, which settles that case on its own.  A negative U or V
    still reaches the clamp: the 150 K Cr₂WO₆ fixture ended at Rwp 0.25458
    against TRF's 0.09924, with U −0.0767 and V −0.179 putting Γ_G² under ε
    at 31 of 31 reflections.  These rows hold that.  GSAS-II clamps the same
    way (``GSASIIstrMath.GetReflSigGamCW``, σ ≥ 0.001 centideg²), but its
    Marquardt takes no bounds, so no step lands on a floor there.

    The rows are held inside the step (WP-1938 D8).  Truncating a box-only
    step against them stalled wherever the optimum wanted Γ_G² under ε at
    most reflections: three of WP-1937's fourteen grid fits stopped short
    (``lm.LinearInequality``).

    A row per (emission line, reflection) whose evaluation window holds data,
    the nuclear one or a magnetic component's wider one, at the frozen hkl
    list's Bragg angles for the starting cell and λ:

        Γ_G² = (u + gauss_strain)·tan²θ + v·tanθ + w + gauss_size/cos²θ

    The five values are table rows, every row is refined in its own units, and
    p = C·θ + d, so each row is exactly affine in θ.  A cell or λ the stage
    frees moves the angles a little, and the rows stay where the stage
    started, as the Stephens cone's d-spacings do.  Exact duplicate rows go,
    and so do rows no free column reaches.

    **A peak equation's term is in the row** (WP-2153).  A ``gauss_fwhm`` or
    ``gauss_fwhm_squared`` equation adds to Γ_G² before the floor, and either
    may be negative.  Its term enters wherever it is exact at the frozen
    angles (:func:`_equation_width_rows`): its value as a constant when its
    coefficients are held, its exact affine block when they are free and it
    is affine in them.  Without the term a free coefficient stepped Γ_G² under
    ε at 19 of 19 reflections and stalled the stage at Rwp 0.195 against
    TRF's 0.0416 (a LaB₆ fixture, ``tests/test_peak_equations.py``), and a
    held positive term let the built-in row bind where the total did not,
    leaving U, V, W and X 5-115 esd from TRF's.  Any other term is left out,
    and the row is then that of the built-in terms alone.

    A row the start already violates is dropped, for
    :func:`strain_cone_inequalities`' reason: the step keeps feasibility and
    cannot restore it.  So a stage starting with Γ_G² under ε at a reflection
    is not held there.  U = V = 0 with W on its floor sits exactly on every
    row, and is held.  A peak equation's term that starts under the floor at
    every reflection drops every row too, and the clamp leaves its
    coefficients without gradient, so the stage leaves them where they are
    (WP-2151's silicon).

    A phase whose width rows are derived (``ParameterTable.derived_paths``) is
    skipped, since a derived row is written after C and is not affine in θ.

    A joint fit asks it of each pattern (:func:`_joint_width_inequalities`).
    TRF never sees these rows, and
    ``RESOLUTION_NOT_POSITIVE`` stays its guard
    (:func:`~rietx.strategy.staged.check_resolution_positive`).
    """
    from ..model.profiles.caglioti import _MIN_GAMMA_G2
    from . import lm as lm_mod

    if not table.free_paths:
        return []
    C, d = table.constraint_block()
    C = C.toarray()
    derived = table.derived_paths()
    values = table.decode(x0)
    lams = model.line_lambdas(values)
    out: list[lm_mod.LinearInequality] = []
    for ip, cp in enumerate(model.phases):
        names = ("instrument.profile.u", "instrument.profile.v",
                 "instrument.profile.w", f"phases.{ip}.gauss_strain",
                 f"phases.{ip}.gauss_size")
        if any(n in derived for n in names):
            continue
        try:
            rows = [table._paths[n] for n in names]
        except KeyError:                        # defensive: every phase has both
            continue
        cell = tuple(values[f"phases.{ip}.cell.{k}"]
                     for k in ("a", "b", "c", "alpha", "beta", "gamma"))
        d_refl, tt_lines = model._cell_block(cp, cell, lams, values=values)
        theta, masks = [], []
        for il, tt in enumerate(tt_lines):
            tt = np.asarray(tt, dtype=np.float64)
            win = cp.win[il]
            used = win[:, 1] > win[:, 0]
            if cp.win_mag is not None:          # a magnetic peak's, drawn wider
                used |= cp.win_mag[il][:, 1] > cp.win_mag[il][:, 0]
            used &= np.isfinite(tt)
            masks.append(used)
            theta.append(np.radians(0.5 * tt[used]))
        th = np.concatenate(theta) if theta else np.empty(0)
        if not th.size:
            continue
        t = np.tan(th)
        # coefficients of u, v, w, gauss_strain, gauss_size in Γ_G²
        basis = np.column_stack([t * t, t, np.ones_like(t), t * t,
                                 1.0 / (np.cos(th) ** 2)])
        T = basis @ C[rows, :]
        c = basis @ d[rows] - _MIN_GAMMA_G2
        # a peak equation's terms, added before the floor (WP-2153)
        for target in ("gauss_fwhm", "gauss_fwhm_squared"):
            term = _equation_width_rows(model, table, C, derived, values, x0, ip,
                                        target, d_refl, tt_lines, masks,
                                        squared=target == "gauss_fwhm")
            if term is not None:
                T, c = T + term[0], c + term[1]
        Tc = np.unique(np.column_stack([T, c]), axis=0)
        T, c = Tc[:, :-1], Tc[:, -1]
        # violated beyond rounding, so a row a previous stage left on its
        # face is kept (``lm.LinearInequality.violated``)
        keep = (np.any(T != 0.0, axis=1)
                & ~lm_mod.LinearInequality(T=T, c=c).violated(x0))
        if not keep.any():
            continue
        out.append(lm_mod.LinearInequality(
            T=np.ascontiguousarray(T[keep]), c=c[keep],
            label=f"instrument.profile (phases.{ip})"))
    return out


def lorentzian_width_inequalities(model: CompiledModel, table: ParameterTable,
                                  x0: np.ndarray) -> list["lm_mod.LinearInequality"]:
    """Γ_L ≥ 0 at every reflection, one block per phase.

    The Lorentzian twin of :func:`gaussian_width_inequalities`, built the
    same way and for the maintainer's ruling of 2026-10-23 (WP-2002): Y has
    no floor of its own, and the width is what must stay non-negative.  A
    negative Γ_L is not a shape.  The TCH mixing then gives a negative η, and
    nothing in the forward model refuses it.

    The rows are the sum the forward model draws
    (``CompiledModel._width_block``):

        Γ_L = (x + lor_size)/cosθ + (y + lor_strain)·tanθ

    at the nuclear windows, and with ``magnetic_lor_size`` and
    ``magnetic_lor_strain`` added at a magnetic component's windows.  A
    Stephens block adds Λ(hkl)·tanθ, which its own cone holds at or above
    zero (:func:`strain_cone_inequalities`), so it is left out of the row.
    It also replaces ``lor_strain`` (WP-1467), whose value leaves the row with
    it.  The row is then a sufficient condition, never a necessary one.  The
    phase terms have floors of 0, so without an equation a row can bind only
    through X and Y.  A ``lor_fwhm`` peak equation adds to Γ_L in both
    components, and its term is in every row wherever it is exact
    (:func:`_equation_width_rows`, WP-2153).

    **A row at every reflection of the frozen list**, where the Gaussian rows
    take only those whose window holds data.  Γ_G² has a clamp under it
    (``gaussian_fwhm``'s ε), so a reflection off the data can sit under it
    harmlessly; Γ_L has none, and a negative one is NaN at the next compile
    that windows that reflection onto data (``tch_gamma_eta``'s fifth root),
    which stops the stage before it starts.  The list carries
    ``REFLECTION_MARGIN_DEG`` beyond the range, and Γ_L changes sign at most
    once in θ, so holding it there keeps it non-negative over the range.

    Everything else is :func:`gaussian_width_inequalities`' rule: at the
    frozen Bragg angles for the starting cell and λ; affine in θ through C and
    d; exact duplicates and rows no free column reaches dropped; a row the
    start violates dropped; a phase with a derived width row skipped.  The
    joint runner asks it of each pattern (:func:`_joint_width_inequalities`).
    ``RESOLUTION_NOT_POSITIVE`` is TRF's guard.
    """
    from . import lm as lm_mod

    if not table.free_paths:
        return []
    C, d = table.constraint_block()
    C = C.toarray()
    derived = table.derived_paths()
    values = table.decode(x0)
    lams = model.line_lambdas(values)
    out: list[lm_mod.LinearInequality] = []
    for ip, cp in enumerate(model.phases):
        # size then strain, pairwise: the basis below relies on the order
        nuclear = ("instrument.profile.x", "instrument.profile.y",
                   f"phases.{ip}.lor_size", f"phases.{ip}.lor_strain")
        magnetic = (f"phases.{ip}.magnetic_lor_size",
                    f"phases.{ip}.magnetic_lor_strain")
        if any(n in derived for n in nuclear + magnetic):
            continue
        try:
            rows = [table._paths[n] for n in nuclear]
        except KeyError:                        # defensive: every phase has both
            continue
        families = [(cp.win, rows)]
        # the magnetic pair is a table row only where a moment block is declared
        if cp.win_mag is not None and all(n in table._paths for n in magnetic):
            families.append((cp.win_mag, rows + [table._paths[n] for n in magnetic]))
        # a Stephens block replaces lor_strain (CompiledModel.lor_strain_term,
        # WP-1467): the entry is force-fixed, so its C row is zero and only its
        # stored value in d would reach the row, a width the model never draws
        d_ph = d
        if cp.strain_monomials is not None:
            d_ph = d.copy()
            d_ph[table._paths[f"phases.{ip}.lor_strain"]] = 0.0
        cell = tuple(values[f"phases.{ip}.cell.{k}"]
                     for k in ("a", "b", "c", "alpha", "beta", "gamma"))
        d_refl, tt_lines = model._cell_block(cp, cell, lams, values=values)
        # a lor_fwhm equation adds to Γ_L in both components (WP-2153)
        term = _equation_width_rows(
            model, table, C, derived, values, x0, ip, "lor_fwhm", d_refl, tt_lines,
            [np.isfinite(np.asarray(tt, dtype=np.float64)) for tt in tt_lines])
        blocks_T, blocks_c = [], []
        for _windows, idx in families:
            theta = []
            for tt in tt_lines:
                tt = np.asarray(tt, dtype=np.float64)
                theta.append(np.radians(0.5 * tt[np.isfinite(tt)]))
            th = np.concatenate(theta) if theta else np.empty(0)
            if not th.size:
                continue
            # each row's coefficient in Γ_L: the size terms (x, lor_size, and
            # magnetic_lor_size) go as 1/cosθ, the strain terms as tanθ
            inv_cos, t = 1.0 / np.cos(th), np.tan(th)
            basis = np.column_stack([inv_cos, t] * (len(idx) // 2))
            T_f, c_f = basis @ C[idx, :], basis @ d_ph[idx]
            if term is not None:
                T_f, c_f = T_f + term[0], c_f + term[1]
            blocks_T.append(T_f)
            blocks_c.append(c_f)
        if not blocks_T:
            continue
        Tc = np.unique(np.column_stack([np.vstack(blocks_T),
                                        np.concatenate(blocks_c)]), axis=0)
        T, c = Tc[:, :-1], Tc[:, -1]
        keep = (np.any(T != 0.0, axis=1)
                & ~lm_mod.LinearInequality(T=T, c=c).violated(x0))
        if not keep.any():
            continue
        out.append(lm_mod.LinearInequality(
            T=np.ascontiguousarray(T[keep]), c=c[keep],
            label=f"instrument.profile Lorentzian (phases.{ip})"))
    return out


def model_inequalities(model: CompiledModel, table: ParameterTable,
                       x0: np.ndarray) -> list["lm_mod.LinearInequality"]:
    """The LM rows the model itself puts on a combination of columns: the strain
    cone, the texture's positivity and the width floors.  A tied entry's own
    bounds are :func:`tied_bound_inequalities`'."""
    return (strain_cone_inequalities(model, table, x0)
            + texture_positivity_inequalities(model, table, x0)
            + gaussian_width_inequalities(model, table, x0)
            + lorentzian_width_inequalities(model, table, x0)
            + tof_gamma_inequalities(model, table, x0)
            + tof_sigma_sq_inequalities(model, table, x0))


def _joint_width_inequalities(models: list[CompiledModel], mtable, x0: np.ndarray
                              ) -> list["lm_mod.LinearInequality"]:
    """The single fit's Γ_G² and Γ_L rows, asked of each pattern and laid on
    the joint columns (``mtable.col_map``).

    Without them a joint fit kept a width non-negative only through the
    per-coefficient floors, and WP-2002 removed the U, V and Y floors: a free
    Y could step to a negative Γ_L and every residual to NaN.  Each builder
    reads its own pattern's table, whose C already carries the λ factor a
    shared size column takes (WP-1131), so a row needs only its columns moved.
    """
    return _on_joint_columns((gaussian_width_inequalities,
                              lorentzian_width_inequalities), models, mtable, x0)


def _joint_positivity_inequalities(models: list[CompiledModel], mtable,
                                   x0: np.ndarray) -> list["lm_mod.LinearInequality"]:
    """The single fit's Stephens strain cone and texture P ≥ 0 rows, asked of
    each pattern and laid on the joint columns (WP-2239).

    A shared Stephens block gets a cone per pattern, since each pattern's
    reflections are its own monomials; a point inside all of them is a block
    no pattern's width reads as negative.  Each builder's skip rules hold
    per pattern: nothing free in the direction, or a start already outside.
    """
    return _on_joint_columns((strain_cone_inequalities,
                              texture_positivity_inequalities), models, mtable, x0)


def _on_joint_columns(builders, models: list[CompiledModel], mtable, x0: np.ndarray
                      ) -> list["lm_mod.LinearInequality"]:
    """Each single-fit builder asked of each pattern's own model and table,
    its rows moved onto the joint columns (``mtable.col_map``) and labelled
    ``"pattern.<h> <label>"``."""
    from . import lm as lm_mod

    out: list[lm_mod.LinearInequality] = []
    n = len(x0)
    for h, (model, table, local) in enumerate(
            zip(models, mtable.tables, mtable.split(x0), strict=True)):
        cols = np.asarray(mtable.col_map(h), dtype=np.intp)
        for build in builders:
            for block in build(model, table, local):
                T = np.zeros((block.T.shape[0], n), dtype=np.float64)
                T[:, cols] = block.T
                out.append(lm_mod.LinearInequality(T=T, c=block.c,
                                                   label=f"pattern.{h} {block.label}",
                                                   interior=block.interior))
    return out


#: how far inside a tied entry's own bound :func:`tied_bound_inequalities`
#: puts the row's face, relative to the row's scale at the start: ten times
#: the polished step's feasibility tolerance (``lm._POLISH_FEASIBLE``, 1e-10),
#: the largest amount by which an accepted step leaves a row.  A held target
#: then sits 1e-9 of its scale inside the bound rather than on it.
TIED_BOUND_MARGIN = 1e-9


def tied_bound_inequalities(table: ParameterTable, x0: np.ndarray,
                            lo: np.ndarray, hi: np.ndarray
                            ) -> list["lm_mod.LinearInequality"]:
    """Each tied entry's own bounds, as rows held inside the step (WP-1325).

    A tied entry is not a column, so the box never holds it: its value is its
    row of **C** times θ plus d, a combination of columns.  The root rule for a
    bound on a combination is an LM row, and this builds one per finite side:

        C_i·θ + d_i − lo_i ≥ 0        hi_i − C_i·θ − d_i ≥ 0

    for every entry that is no free column and whose row reaches one.  A
    formula's row is not in C.  Where its text is linear in the free columns
    the row is its gradient there, which is exact wherever the step goes
    (:meth:`~rietx.params.vector.ParameterTable.linear_row`, WP-2156), and
    any other derived row gets none.  Two cases need it.  A parametric equation's target
    in each pattern is Σ_j Φ_kj·c_j over unbounded coefficients, so a
    polynomial could step it through its floor mid-solve.  A user's tie with
    several sources gets only :func:`~rietx.params.vector.tie_window`'s outer
    box, which admits an infeasible corner: occ_C = 1 − occ_A − occ_B passes
    the box at occ_A = occ_B = 0.7.

    **A row the box already implies is dropped**, read by interval arithmetic
    over ``lo``/``hi`` (the solver's box, tie windows included).  A one-source
    tie's window is exact, and so is a ``constant`` equation's coefficient,
    which carries the target's box, so neither adds a row and a fit that only
    has those runs exactly as before.  A row the start violates is dropped too,
    the other builders' rule: the step keeps feasibility and cannot restore it.
    One block per entry, labelled ``"<path> bounds"``.

    **Each face sits a margin inside the bound** (:data:`TIED_BOUND_MARGIN`
    of the row's own scale at the start, ``|T|·|θ₀| + |c|``), because the
    table compares the answer with the bounds exactly, and a value an ulp
    outside reads as past its limit (``ParameterTable.past_limits``).  The driver
    accepts a step that crosses a row by its rounding (``lm._ROW_ROUNDING``)
    and keeps a polished step that holds the rows to ``lm._POLISH_FEASIBLE``
    of their scale, so a face on the bound itself could end
    just past it.  A start inside the margin keeps the face on the
    bound, since a margin there would read the start as violating the row.
    Its answer can end a rounding past the bound, and the table stores that
    value on the bound (:func:`~rietx.params.vector.landed`).
    """
    from . import lm as lm_mod

    if not table.free_paths:
        return []
    C, d = table.constraint_block()
    C = sparse.csr_matrix(C)
    free = set(table._free_idx)
    derived = table.derived_paths()
    column = {i: k for k, i in enumerate(table._free_idx)}
    lo = np.asarray(lo, dtype=np.float64)
    hi = np.asarray(hi, dtype=np.float64)
    out: list[lm_mod.LinearInequality] = []
    for i, e in enumerate(table.entries):
        if i in free:
            continue
        if not (math.isfinite(e.lo) or math.isfinite(e.hi)):
            continue
        if e.path in derived:
            row = table.linear_row(e.path, free)
            if row is None or not any(row[0].values()):
                continue
            t, d_i = np.zeros(len(column)), row[1]
            for j, coeff in row[0].items():
                t[column[j]] = coeff        # a scaled path is no formula's input
        elif np.any(C.data[C.indptr[i]:C.indptr[i + 1]] != 0.0):
            t, d_i = C.getrow(i).toarray().ravel(), float(d[i])
        else:
            continue
        nz = t != 0.0
        # the entry's lowest and highest value anywhere in the box
        low = float(d_i + np.sum(np.where(t[nz] > 0, t[nz] * lo[nz], t[nz] * hi[nz])))
        high = float(d_i + np.sum(np.where(t[nz] > 0, t[nz] * hi[nz], t[nz] * lo[nz])))
        T_rows, c_rows = [], []
        for bound, sign, reach in ((e.lo, 1.0, low), (e.hi, -1.0, high)):
            if not math.isfinite(bound):
                continue
            tol = lm_mod._ON_FACE * max(1.0, abs(bound))
            if sign * (reach - bound) >= -tol:       # the box already holds it
                continue
            c_row = sign * (d_i - bound)
            margin = TIED_BOUND_MARGIN * float(np.abs(t) @ np.abs(x0) + abs(c_row))
            if sign * float(t @ x0) + c_row >= margin:      # the start's slack
                c_row -= margin
            T_rows.append(sign * t)
            c_rows.append(c_row)
        if not T_rows:
            continue
        block = lm_mod.LinearInequality(T=np.vstack(T_rows),
                                        c=np.asarray(c_rows, dtype=np.float64))
        keep = ~block.violated(x0)
        if keep.any():
            out.append(lm_mod.LinearInequality(
                T=np.ascontiguousarray(block.T[keep]), c=block.c[keep],
                label=f"{e.path} bounds"))
    return out


def _joint_tied_bound_inequalities(mtable, x0: np.ndarray, lo: np.ndarray,
                                   hi: np.ndarray) -> list["lm_mod.LinearInequality"]:
    """:func:`tied_bound_inequalities` asked of each pattern, laid on the
    joint columns (``mtable.col_map``), as :func:`_joint_width_inequalities`
    lays the width rows.

    A parametric equation's target rows, one per subset pattern, are
    gathered into one block per equation, labelled by the equation, so a
    library of hundreds of patterns names one constraint rather than hundreds.
    Any other tied entry keeps its own block, prefixed ``pattern.{h}``, once: a
    shared tied entry gives every pattern the same rows on the same joint
    columns, and only the first pattern's block is kept.
    """
    from . import lm as lm_mod

    n = len(x0)
    owner = {(h, r.target): r.name for r in (*mtable.parametric, *mtable.expressions)
             for h in r.patterns}
    by_equation: dict[str, list[lm_mod.LinearInequality]] = {}
    out: list[lm_mod.LinearInequality] = []
    seen: set[tuple[str, bytes, bytes]] = set()
    for h, (table, local) in enumerate(zip(mtable.tables, mtable.split(x0),
                                           strict=True)):
        cols = np.asarray(mtable.col_map(h), dtype=np.intp)
        for block in tied_bound_inequalities(table, local, lo[cols], hi[cols]):
            T = np.zeros((block.T.shape[0], n), dtype=np.float64)
            T[:, cols] = block.T
            path = block.label.removesuffix(" bounds")
            name = owner.get((h, path))
            if name is None:
                key = (path, T.tobytes(), block.c.tobytes())
                if key in seen:
                    continue
                seen.add(key)
                out.append(lm_mod.LinearInequality(
                    T=T, c=block.c, label=f"pattern.{h} {block.label}"))
            else:
                by_equation.setdefault(f"parametric equation {name!r} ({path} bounds)",
                                       []).append(lm_mod.LinearInequality(T=T, c=block.c))
    for label, blocks in by_equation.items():
        out.append(lm_mod.LinearInequality(
            T=np.vstack([b.T for b in blocks]),
            c=np.concatenate([b.c for b in blocks]), label=label))
    return out


def _pad_inequalities(blocks: list["lm_mod.LinearInequality"], n_aux: int
                      ) -> list["lm_mod.LinearInequality"]:
    """Each block's T widened by ``n_aux`` zero columns for the Pawley tail.

    The builders read the table, whose columns are the leading part of the
    solver's vector.  A Pawley intensity enters none of Γ_G², Γ_L and σ²(M),
    so its columns are zero.  Unpadded, ``T·θ`` raised a shape ``ValueError`` on
    every Pawley stage freeing a Stephens block under LM.
    """
    if not n_aux:
        return blocks
    return [replace(
        b, T=np.hstack([b.T, np.zeros((b.T.shape[0], n_aux))])) for b in blocks]


def _free_values(table, theta: np.ndarray) -> list[float]:
    """Physical values of the table's free paths at ``theta`` — the ``values``
    field of an ``eval`` event, in ``free_paths`` order (which ``stage_start``
    carries as ``free_paths``, so a stream consumer can align them).

    The table answers, because it knows its own layout:
    :meth:`ParameterTable.free_values` drops an appended Pawley tail, and a
    joint fit's :meth:`~rietx.params.multi.MultiParameterTable.free_values`
    reads each combined path from the pattern that owns it (WP-1341).
    """
    return table.free_values(theta)


def _wants_preview(events) -> bool:
    """Did the caller's stream ask for a preview on accepted ``eval`` events?

    An attribute of the stream, never a ``fit`` argument (WP-1949): the
    stream is what reaches the solver through every entry point, and it is
    the one object that knows whether a callback is there to receive one.
    """
    return events is not None and bool(getattr(events, "preview", False))


def _refuse_joint_preview(events) -> None:
    """A joint fit refuses a preview rather than skipping it, so a viewer
    waiting on one is told why none comes: its data rows are several
    histograms', and no one grid draws them (WP-1949)."""
    if _wants_preview(events):
        raise ValueError(
            "EventStream(preview=True) is not supported on a joint fit: its "
            "residual stacks several histograms, and no one grid draws them. "
            "Pass a stream without preview=True.")


def _preview_builder(model: CompiledModel, table: ParameterTable):
    """A function of (θ, r) returning one accepted ``eval``'s preview (WP-1949).

    ``y_calc`` is read off the residual the driver already measured: the data
    block leads the row layout (``model.rows``) and is ``(y_obs − y_calc)/σ``,
    so ``y_obs − r·σ`` is the curve without a second evaluation.  ``values``
    is every *moving* path, a decode of θ that holds the tied coordinates and
    the cell as absolute values, so a viewer draws the atoms with no reset.
    The grid and the path list are taken once, here, since both are frozen for
    the stage.  The grid's key is the abscissa's own name, ``two_theta`` in
    degrees or ``tof`` in µs on a time-of-flight bank, as a
    ``RefinementResult`` names it.  In Le Bail mode the curve is the one the solve minimises, at
    the intensities extracted before it (``_lebail_snapshot``); ``predict()``
    reads the ones re-extracted after it, so the two differ by that update
    (2.6e-4 of the maximum on the synthetic fixture, against 4.4e-6 in
    Rietveld and 5e-20 in Pawley mode).
    """
    data_rows = row_layout.block(model, "data")
    sigma = model.sigma
    y_obs = model.y_obs
    axis = "tof" if is_tof_model(model) else "two_theta"
    grid = model.grid.view()
    grid.flags.writeable = False
    moving = table.moving_paths
    n_table = len(table.free_paths)

    def build(theta: np.ndarray, r: np.ndarray) -> dict:
        decoded = table.decode(np.asarray(theta[:n_table], dtype=np.float64))
        y_calc = y_obs - np.asarray(r[data_rows.start:data_rows.stop]) * sigma
        return {axis: grid, "y_calc": y_calc,
                "values": {p: decoded[p] for p in moving}}

    return build


def _cancel_check(cancel, stage: str):
    """A function raising :class:`RefinementCancelled` once ``cancel`` is set.

    The residual reads it at each evaluation boundary (:func:`_cancellable`)
    and the LM driver inside a step's bounded solve, between factorisations
    (:func:`.bccg.projected_cg`), where one step on a large Pawley block
    outlasted a deadline by 20 s (WP-2063).
    """
    def check() -> None:
        if cancel.is_set():
            raise RefinementCancelled(
                f"cancelled during stage {stage!r}" if stage else "cancelled",
                stage=stage)
    return check


def _cancellable(residual, cancel, stage: str):
    """``residual`` behind a read of ``cancel`` at each evaluation boundary.

    One wrapper for :func:`run_least_squares` and
    :func:`run_multi_least_squares`.  ``__wrapped__`` lets ``inspect.unwrap``
    reach the closure underneath.
    """
    check = _cancel_check(cancel, stage)

    def checked(theta: np.ndarray):
        check()
        return residual(theta)

    checked.__wrapped__ = residual
    return checked


def _tracked(residual, tracker: _StepTracker, events, stage: str, table,
             preview=None):
    """``residual`` as the TRF path's accepted-point hook.

    Two jobs in a fixed order per call: emit the ``eval`` event measured
    against the incumbent, then let ``tracker`` accept.  ``table`` is what
    :func:`_free_values` reads the event's ``values`` off.  ``preview`` is a
    :func:`_preview_builder`, called on accepted evaluations only, or ``None``
    (WP-1949).  One wrapper for :func:`run_least_squares` and
    :func:`run_multi_least_squares`, and ``__wrapped__`` lets
    ``inspect.unwrap`` reach the guard underneath.
    """
    counter = {"n": 0}

    def tracked(theta: np.ndarray):
        r = residual(theta)
        cost = 0.5 * float(r @ r)
        if events is not None:
            counter["n"] += 1
            accepted = bool(cost < tracker.best_cost)
            data = {"stage": stage, "n_eval": counter["n"], "cost": cost,
                    "accepted": accepted}
            if tracker.best is not None:
                data["step_norm"] = float(np.linalg.norm(
                    np.asarray(theta, dtype=np.float64) - tracker.best))
            data["values"] = _free_values(table, theta)
            if preview is not None and accepted:
                events.emit("eval", preview=preview(theta, r), **data)
            else:
                events.emit("eval", **data)
        tracker.accept(theta, cost)
        return r

    tracked.__wrapped__ = residual
    return tracked


def _lm_outcome(residual, jacobian, x0, lo, hi, *, max_nfev, ftol,
                inequalities, events, stage: str, track=None, table=None,
                normal_equations=None, cancel=None, preview=None, shift_tol=None,
                fall_tol=None, profile_stop=None):
    """Run the bounded-LM driver, adapted to the scipy result shape.

    The two drivers are kept interchangeable at exactly this point: everything
    downstream (covariance, guards, history) reads ``x``/``fun``/``jac``/
    ``cost``/``nfev``/``status``, and :class:`~.lm.LMOutcome` carries those with
    scipy's meanings.  ``track`` is a :class:`_StepTracker` fed from the
    driver's accepted-point callback — the LM half of the final-step record
    the TRF path reconstructs from its residual closure.  ``events`` gets one
    ``eval`` per *measured trial* via the driver's ``on_trial`` hook
    (WP-1113): a rejected step arrives with ``accepted: false`` and the λ that
    produced it, which is exactly the trajectory the evaluation-count
    mechanism analysis reads.  Trials the driver's linear model discards
    without evaluating the residual emit nothing — ``eval`` means one trial
    evaluation on both drivers.  LM's curvature measurements
    (:func:`.lm._measured_curvature`) evaluate the residual too, but as
    derivative information, like scipy's finite-difference Jacobian calls, so
    they emit nothing and ``nfev`` leaves them out (WP-1953).
    ``normal_equations`` is the driver's own (:func:`.lm.minimize`), and
    ``cancel`` is also read inside each step's bounded solve.  ``preview`` is
    :func:`_tracked`'s, fed the residual the driver hands ``on_trial``.
    ``shift_tol`` is the driver's shift test (WP-2317), ``None`` for none,
    ``fall_tol`` the predicted fall in χ² that holds it back (#2721), and
    ``profile_stop`` a profile refit's (:class:`~.lm.ProfileStop`).
    """
    from . import lm as lm_mod

    counter = {"n": 0}

    def accept_cb(theta: np.ndarray, cost: float) -> None:
        track.accept(theta, cost)

    def trial_cb(theta: np.ndarray, cost: float, accepted: bool,
                 lam: float, step_norm: float, r: np.ndarray) -> None:
        counter["n"] += 1
        data = {"stage": stage, "n_eval": counter["n"], "cost": cost,
                "accepted": accepted, "step_norm": step_norm, "lam": lam}
        if table is not None:
            data["values"] = _free_values(table, theta)
        if preview is not None and accepted:
            events.emit("eval", preview=preview(theta, r), **data)
        else:
            events.emit("eval", **data)

    return lm_mod.minimize(residual, jacobian, x0, lo=lo, hi=hi,
                           max_nfev=max_nfev, ftol=ftol,
                           inequalities=inequalities,
                           callback=accept_cb if track is not None else None,
                           on_trial=trial_cb if events is not None else None,
                           normal_equations=normal_equations,
                           check=(None if cancel is None
                                  else _cancel_check(cancel, stage)),
                           shift_tol=shift_tol, fall_tol=fall_tol,
                           profile_stop=profile_stop)


class _StepTracker:
    """The last two accepted iterates of one solve, full θ vector each.

    scipy TRF exposes no accepted-point hook, so the TRF path reconstructs
    acceptance from the solver-facing residual closure: TRF accepts a trial
    exactly when its cost is strictly below the incumbent's, so the strictly
    cost-decreasing evaluations *are* the accepted iterates.  The jacobian
    closure never routes through that residual, which is what keeps FD probe
    points out of the record.  The LM driver reports accepted points through
    its callback and feeds :meth:`accept` directly.
    """

    def __init__(self) -> None:
        self.prev: np.ndarray | None = None
        self.best: np.ndarray | None = None
        self.best_cost = np.inf

    def accept(self, x: np.ndarray, cost: float) -> None:
        if cost < self.best_cost:
            self.prev, self.best = self.best, np.asarray(x, dtype=np.float64).copy()
            self.best_cost = cost

    def step(self) -> tuple[np.ndarray, np.ndarray] | None:
        """(previous, final) accepted iterate, or ``None`` before any step."""
        return None if self.prev is None else (self.prev, self.best)


def _final_step(tracker, res) -> tuple[np.ndarray, np.ndarray] | None:
    """The step :func:`_final_shift_over_esd` reads: where the shift test
    ended the solve, the undamped step it read there (WP-2317 R6), and
    otherwise the solve's final accepted one.  The tested step is the next
    cycle the convergence claim rests on, as FullProf's printed final shifts
    are the cycle its Eps test passed; the last accepted step can be a damped
    step of more than an esd taken before it (1.08 esd on a joint fit whose
    test then read 0.008), and a stage started at its answer accepts none."""
    tested = getattr(res, "gauss_newton_step", None)
    if tested is not None:
        x = np.asarray(res.x, dtype=np.float64)
        return x, x + tested
    return tracker.step()


def _final_shift_over_esd(table: ParameterTable,
                          step: tuple[np.ndarray, np.ndarray] | None,
                          stderr_full: np.ndarray | None,
                          correlation: np.ndarray | None,
                          n_table: int) -> float | None:
    """McCusker et al. (1999) §7's convergence quantity, external units.

    max |Δp_i| / esd(p_i) over the solve's final accepted step, with *both*
    sides in external parameter units: Δp decoded through C, and the esd
    that every reported parameter carries.  The appended Pawley
    intensity block refines outside the table in its own units, so its rows
    join directly.  ``None`` when the quantity cannot be measured — no
    accepted step, or no esds — never zero (WP-1076's honest empty state).
    """
    if step is None or stderr_full is None:
        return None
    x_prev, x_final = step
    vals_prev = table.decode(x_prev[:n_table])
    vals_final = table.decode(x_final[:n_table])
    esd = table.stderr_physical(x_final[:n_table], stderr_full[:n_table],
                                correlation)
    ratios = [abs(vals_final[p] - vals_prev[p]) / esd[p]
              for p in table.free_paths
              if np.isfinite(esd.get(p, np.nan)) and esd[p] > 0.0]
    ratios += [abs(float(x_final[i]) - float(x_prev[i])) / float(stderr_full[i])
               for i in range(n_table, len(x_final))
               if np.isfinite(stderr_full[i]) and stderr_full[i] > 0.0]
    return max(ratios) if ratios else None


def _final_shift_over_esd_multi(mtable: "MultiParameterTable",
                                step: tuple[np.ndarray, np.ndarray] | None,
                                stderr: np.ndarray | None,
                                correlation: np.ndarray | None) -> float | None:
    """:func:`_final_shift_over_esd` for the joint solve (WP-1341).

    The definition carries over unchanged.  Every free column of the joint θ
    has one shift, the joint solve's final accepted step, and one esd, read
    off the covariance of the weighted stacked residual.  That esd is the one
    the joint result reports, because each pattern's slice is decoded here
    exactly as ``JointRefinement._build_result`` decodes it.  The
    pattern weights enter both the step and the covariance, so they change
    the number and leave its meaning alone.

    A shared column sits in every pattern's table.  Its ratio is the same in
    each, because each table decodes it affinely, and the WP-1131 λ factor
    scales the shift and the esd alike.  So the maximum over patterns is
    the maximum over columns.
    """
    if step is None or stderr is None:
        return None
    x_prev, x_final = step
    ratios = []
    for h, table in enumerate(mtable.tables):
        cm = mtable.col_map(h)
        corr_h = correlation[np.ix_(cm, cm)] if correlation is not None else None
        r = _final_shift_over_esd(table, (x_prev[cm], x_final[cm]), stderr[cm],
                                  corr_h, len(cm))
        if r is not None:
            ratios.append(r)
    return max(ratios) if ratios else None


def _freeze_strain_cap(model: CompiledModel, table: ParameterTable) -> None:
    """Declare the sample-strain cap for this stage, off the fitted 2θ extent.

    ``model.tt_min``/``tt_max`` are the *in-range* fit grid's ends — excluded
    regions already removed — which is the right authority, because the bound
    says a line cannot be wider than the interval it was measured over and an
    excluded interval was not measured
    (:func:`~rietx.params.vector.strain_cap`).

    Read where every other per-stage freeze happens, and armed inside
    ``bounds()`` only on terms that have *already* reached it, so a fit whose
    strain stays inside what the data can express gets no bound at all and is
    bit-identical to an uncapped build.  A
    bound is never free, since TRF takes its per-coordinate trust-region scale
    from the distance to it.

    **A time-of-flight bank states its own cap** (T-1d), which T-3c owed it:
    :func:`~rietx.params.vector.strain_cap` bounds a width in deg 2θ against a
    2θ extent, and this model's grid is a flight time — ``model.tt_min``
    refuses by name on that arm — so the flight-time twin
    (:func:`~rietx.params.vector.tof_strain_cap`) is derived from the fitted
    flight-time extent and the bank's own DIFC instead.  Since T-3c the column
    is a **free** one there, so what was skipped before was a real bound rather
    than a dead one: a bank made *no claim*, which is the state a table starts
    in, and the fitted d range's own fractional width is what it can now say.
    A model carrying no frozen d range or DIFC still declares nothing, and
    "no bound" and "a bound that happens to be infinite" stay different facts.
    """
    if is_tof_model(model):
        table.freeze_strain_cap(_tof_model_strain_cap(model))
        return
    table.freeze_strain_cap(strain_cap(model.tt_min, model.tt_max))


def _freeze_strain_cap_multi(models: list[CompiledModel],
                             mtable: "MultiParameterTable") -> None:
    """The freeze above for a joint refinement, where a phase is *shared*.

    ``lor_strain`` is a phase parameter, so in a joint fit its column is
    written once per pattern and the last write wins — harmless only while
    the patterns agree (``MultiParameterTable.refresh_bounds``).  Here they
    disagree by construction, each having its own 2θ extent, so the **widest**
    cap governs: a line only has to be a line in *some* pattern, and a joint
    fit is entitled to whichever one can express it.  Taking the narrowest
    would let a short scan bound a width the long scan measures perfectly well.

    **A time-of-flight bank contributes a cap and receives one** since T-1d,
    which is the single-pattern :func:`_freeze_strain_cap`'s rule carried
    onto this path unchanged.  It enters the same ``max``, and it may, because
    ``lor_strain`` is the one width the two arms hold in **one unit**: a
    microstrain is λ-free and axis-free, so ``params.multi.SIZE_LAMBDA_POWER``
    lists neither strain term and the bank's copy of the column is the same
    number as the scan's.  A bank's cap comes from its fitted flight-time
    extent and its own DIFC (:func:`~rietx.params.vector.tof_strain_cap`).
    Before this, a pure multi-bank fit — which is what a time-of-flight
    experiment *is* — had no cap at all, and a mixed one bounded the shared
    column by the scans alone.
    """
    caps = [strain_cap(m.tt_min, m.tt_max)
            if not is_tof_model(m)
            else _tof_model_strain_cap(m)
            for m in models]
    caps = [c for c in caps if c is not None]
    cap = max(caps) if caps else None
    for _model, table in zip(models, mtable.tables, strict=True):
        table.freeze_strain_cap(cap)


def _main_line_wavelength(model: CompiledModel, values: dict[str, float]) -> float | None:
    """The λ a size coefficient is read at: the source's main line (Å).

    Every reading of a size coefficient as a crystallite goes through this one
    selector: the microstructure block, the fit report's width trend, and by
    its twin :func:`~rietx.params.multi._main_wavelength`, whose docstring has
    the reason, the joint fit's size sharing.  The weights are read from
    ``values``, since a line's weight can refine.

    ``None`` is "this source states no wavelength", a fact about the model.
    What to do about it is each caller's: the microstructure block reads its
    strains and leaves its sizes ``None``.
    """
    return _heaviest_line(
        (lam, values.get(f"instrument.source.lines.{il}.weight", 1.0))
        for il, lam in enumerate(getattr(model, "line_wavelengths", ()) or ()))


def _tof_model_strain_cap(model) -> float | None:
    """:func:`~rietx.params.vector.tof_strain_cap` for one bank, or ``None``.

    ``None`` is *no claim made* and caps nothing — a model carrying no frozen
    d range or DIFC has not measured the extent this bound is derived from,
    and the empty state that reads as an answer is the WP-1076 trap.  Both
    fields are frozen at stage compile by ``compile_tof_model``, exactly as the
    windows are, so a model out of that function always has them.
    """
    d_range = getattr(model, "d_range", None)
    difc = getattr(model, "difc_stage", None)
    if d_range is None or difc is None:
        return None
    return tof_strain_cap(model.tof_min, model.tof_max, float(difc),
                          float(d_range[1]))


def _tof_model_size_cap(model) -> float | None:
    """:func:`~rietx.params.vector.tof_size_cap` for one bank, or ``None``.

    ``None`` for :func:`_tof_model_strain_cap`'s reason: a missing d range
    removes the only extent the backstop could be read from.
    """
    d_range = getattr(model, "d_range", None)
    difc = getattr(model, "difc_stage", None)
    if d_range is None or difc is None:
        return None
    return tof_size_cap(model.tof_min, model.tof_max, float(difc),
                        float(d_range[1]))


def _freeze_size_cap(model: CompiledModel, table: ParameterTable) -> None:
    """Declare the sample-size cap for this stage — the strain-cap freeze's twin.

    Off the same fitted 2θ extent (:func:`~rietx.params.vector.size_cap`), read
    where every other per-stage freeze happens, and armed inside ``bounds()``
    only on a term that has already made a line wider than the fitted range.
    So a fit whose size stays where the data can express it gets no bound at
    all and is bit-identical to an uncapped build.

    **A bank states its own**, in the units it actually holds: ``lor_size``
    there is K/L in Å⁻¹ rather than a width in degrees, so its backstop is
    the strain rule with d² for d (:func:`~rietx.params.vector.tof_size_cap`).
    Reusing the angular cap would have been a bound whose units do not match.
    """
    if is_tof_model(model):
        table.freeze_size_cap(_tof_model_size_cap(model))
        return
    table.freeze_size_cap(size_cap(model.tt_min, model.tt_max))


def _freeze_size_cap_multi(models: list[CompiledModel],
                           mtable: "MultiParameterTable") -> None:
    """The freeze above for a joint refinement, where a phase is *shared*.

    ``lor_size`` is a phase parameter, so the **widest** cap is the one declared
    to every table, for the strain reason one function up: a line only has to
    fit inside *some* pattern's range, and a joint fit is entitled to
    whichever pattern can express it.

    Since WP-1131 the caps do not merely overwrite one another.
    ``MultiParameterTable`` **intersects** each pattern's bounds onto the
    shared column, and each table divides its physical cap by its own value
    scale, so the binding bound is the widest cap expressed in the reference
    pattern's units.  Only a pattern whose copy has reached its cap arms
    it, and the arming asymmetry decides where the intersection lands.
    """
    axes = {getattr(m, "axis", "two_theta") for m in models}
    caps = [size_cap(m.tt_min, m.tt_max)
            if getattr(m, "axis", "two_theta") == "two_theta"
            else _tof_model_size_cap(m)
            for m in models]
    if len(axes) > 1:
        # a bank beside a scan (T-5c): the caps are in two units, K/L in Å⁻¹
        # and degrees at λ.  Each is taken into the bank's unit by its
        # pattern's own unit factor, the widest is chosen there, and every
        # table is handed it back in its own unit.  The factor is the
        # pattern's (``size_unit``), not one path's value scale:
        # ``value_scales`` lists shared sizes only, so a per-pattern size, or
        # a phase 0 without one, read 1.0 and the widest was then picked
        # across degrees and Å⁻¹.  A scan with no declared line has no factor,
        # and each table then keeps its own cap.
        from ..params.multi import size_unit

        units = [size_unit(ins) for ins in mtable.instruments]
        if any(u is None for u in units):
            for table, c in zip(mtable.tables, caps, strict=True):
                table.freeze_size_cap(c)
            return
        col = [c / u for c, u in zip(caps, units, strict=True) if c is not None]
        widest = max(col) if col else None
        for table, u in zip(mtable.tables, units, strict=True):
            table.freeze_size_cap(None if widest is None else widest * u)
        return
    caps = [c for c in caps if c is not None]
    cap = max(caps) if caps else None
    for table in mtable.tables:
        table.freeze_size_cap(cap)


_MAGNETIC_WIDTH_PATH = re.compile(
    r"^phases\.(\d+)\.magnetic_lor_(size|strain)$")


def _check_magnetic_width_compiled(model: CompiledModel,
                                   table: ParameterTable) -> None:
    """Refuse a free magnetic width the compiled model cannot see (WP-1343).

    ``compile_model`` builds a phase's **second frozen family** — the magnetic
    component's own windows and FCJ node counts — only where that component's
    widths can differ from the nuclear ones this stage: either a value is
    already non-zero, or ``moving_paths`` says the stage can move one.  A
    caller who compiled with no claim at all (``moving_paths=None``: the
    public ``compile_model``, a plot, a replay) and then frees a magnetic
    width against that model would get a column that is **identically zero**,
    because the value is not read on the unsplit path — the silent
    short-column failure WP-1070 filed, one correction over.

    So it is refused here, by name, with the fix in the message.  Asked of
    ``moving_paths`` rather than ``free_paths``, for the reason
    ``compile_model`` sizes from it: a tie moves a parameter that is not a
    column of θ.  The alternative — building the family whenever no claim was
    made — would split the draw for every plot and replay of a magnetic phase
    and cost the last two digits of a converged fit, since (a + b)·Ω and
    a·Ω + b·Ω are not the same doubles.

    **A phase whose intensities are extracted never has the family**, whatever
    was claimed, so its width reaches no row and moving it costs nothing.  Tied
    to a Rietveld phase's width it follows a column that is live there, a legal
    tie (issue #2512).  It is refused only where the column moves nothing else.
    """
    unseen: dict[str, bool] = {}          # path -> the phase is Rietveld
    for path in table.moving_paths:
        m = _MAGNETIC_WIDTH_PATH.match(path)
        if m is None:
            continue
        ip = int(m.group(1))
        if ip < len(model.phases) and not model.mag_split(ip):
            unseen[path] = model.phases[ip].mode == "rietveld"
    if not unseen:
        return
    reach = table.column_reach()
    for path, rietveld in unseen.items():
        if not rietveld and all(
                any(q not in unseen and not is_variable_path(q) for q in moved)
                for moved in reach.values() if path in moved):
            continue
        if rietveld:
            raise ValueError(
                f"{path} can move in this stage, but the model was compiled "
                f"without the magnetic component's own frozen windows, so the "
                f"parameter reaches no residual row and its Jacobian column "
                f"would be identically zero. Recompile with the stage's claim "
                f"— compile_model(..., moving_paths=set(table.moving_paths)) "
                f"— which is what fit() and every staged plan already pass, "
                f"or seed the term off zero before compiling")
        raise ValueError(
            f"{path} can move in this stage, but its phase's intensities are "
            f"extracted, so no magnetic component is drawn and its Jacobian "
            f"column would be identically zero. Fix it, or tie it to the width "
            f"of a phase refined by Rietveld")


def _drive_single(model: CompiledModel, table: ParameterTable, residual, jacobian,
                  x0: np.ndarray, lo: np.ndarray, hi: np.ndarray, *, n_table: int,
                  n_aux: int, max_nfev: int, ftol: float, events, stage: str,
                  tracker, backend: str, solver: str, cancel=None, preview=None,
                  shift_tol: float | None = None,
                  fall_tol: float | None = None,
                  profile_stop: "lm_mod.ProfileStop | None" = None):
    """One driver run of :func:`run_least_squares`, either driver's result
    shape; a function of its own so that one ``try`` covers both drivers
    (WP-2048)."""
    if solver == "lm":
        # the strain cone, the Γ_G² and Γ_L floors (WP-1938 D7, WP-2002) and
        # each tied entry's own bounds (WP-1325) are built against the
        # *starting* point, because feasibility is maintained rather than
        # restored (see the builders)
        ineqs = _pad_inequalities(
            model_inequalities(model, table, x0[:n_table])
            + tied_bound_inequalities(table, x0[:n_table], lo[:n_table],
                                      hi[:n_table]), n_aux)
        from . import lm as lm_mod

        # a Pawley block past the BVLS cut takes its normal matrix sparse,
        # where its windows are narrow enough (``PAWLEY_SPARSE_DENSITY``), so
        # the projected CG can precondition (WP-2011).  numpy only: the
        # pattern is read off the writer in ``_make_jacobian``, and the
        # traced backends' columns were never checked against it
        normal_equations = (_pawley_normal_equations(model, n_table)
                            if model.pawley is not None and backend == "numpy"
                            and len(x0) > lm_mod.BVLS_MAX_COLUMNS else None)
        res = _lm_outcome(residual, jacobian, x0, lo, hi, max_nfev=max_nfev,
                          ftol=ftol, inequalities=ineqs, events=events, stage=stage,
                          track=tracker, table=table,
                          normal_equations=normal_equations, cancel=cancel,
                          preview=preview, shift_tol=shift_tol, fall_tol=fall_tol,
                          profile_stop=(None if profile_stop is None else
                                        replace(profile_stop, n_data=model.n_points)))
    else:
        with lapack.scipy_trf():
            res = least_squares(residual, x0, jac=jacobian, bounds=(lo, hi), method="trf",
                                ftol=ftol, xtol=XTOL, gtol=None, max_nfev=max_nfev)
    return res


def run_least_squares(model: CompiledModel, table: ParameterTable,
                      *, max_iter: int = 100, ftol: float = FTOL,
                      compute_uncertainties: bool = True,
                      events=None, stage: str = "",
                      backend: str = "numpy",
                      solver: str = DEFAULT_SOLVER,
                      cancel=None,
                      background_esd: bool = True,
                      shift_tol: float | None = None,
                      fall_tol: float | None = None,
                      profile_stop: "lm_mod.ProfileStop | None" = None
                      ) -> LSQOutcome:
    """Solve one stage.  ``cancel`` — a :class:`~.cancel.CancelToken`, read
    between residual evaluations; a set token raises
    :class:`~.cancel.RefinementCancelled` out of this call, leaving the model
    and table exactly as the last accepted evaluation found them.
    ``shift_tol`` stops the default driver once no free parameter's undamped
    step is that many of its esds (WP-2317; :func:`.lm._max_shift_over_esd`).
    ``None``, the default here, stops on ``ftol`` alone, and ``solver="trf"``
    has no such test.  ``fall_tol`` holds that stop back while the same step
    is predicted to lower χ² by more than this fraction of it (#2721;
    :func:`.lm.minimize`).  ``profile_stop`` is a profile refit's stop on χ²
    (:class:`~.lm.ProfileStop`), the default driver's too.  ``background_esd`` asks for
    :attr:`LSQOutcome.background_esd` on a Pawley solve; ``refine`` asks
    only on a plan's last stage, whose solve a result is built from, since
    the data rows need an eigensolve of their own (WP-2368)."""
    if solver not in SOLVERS:
        raise ValueError(f"unknown solver {solver!r}; available: {', '.join(SOLVERS)}")
    lapack_start = lapack.retries()
    # A free λ beside a free cell is an exactly flat direction.  Asked here
    # rather than at table build because a cumulative plan can free the two in
    # different stages, and rather than in ``_rebuild`` because a diagnostic
    # probe frees parameters without intending to fit them.
    table.check_wavelength_against_cell()
    _check_magnetic_width_compiled(model, table)
    _freeze_strain_cap(model, table)
    _freeze_size_cap(model, table)
    residual = _make_residual(model, table)
    cell_guard = _DegenerateCellGuard(residual)
    residual = cell_guard
    jacobian = _jacobian_for(model, table, backend)
    # the face test's Jacobian (WP-2317 R11) is no probe of the search, so it
    # neither counts as a degenerate-cell probe nor falls back to the last
    # matrix, which would read as an esd the floor did not move
    face_jacobian = _FiniteJacobianGuard(jacobian)
    jacobian = _DegenerateCellJacobianGuard(jacobian, cell_guard)
    jacobian = _FiniteJacobianGuard(jacobian)

    if cancel is not None:
        # Both drivers, and *before* the event wrapper, so the check costs one
        # branch on the path that would otherwise evaluate: the flag is read at
        # an eval boundary, where the compiled state is quiescent — nothing
        # reaches into the frozen discreteness.  This is deliberately not the LM
        # driver's callback, which fires only on *accepted* points: an inner
        # loop that never accepts a step would never see the token.
        residual = _cancellable(residual, cancel, stage)

    # the closure the stationary-angle test probes after the solve: below the
    # TRF event wrapper, so a probe neither emits an ``eval`` nor moves the
    # step tracker ``max_shift_over_esd`` is read from, and above the cancel
    # check, so a stop requested during the test is honoured like any other
    probe = residual
    tracker = _StepTracker()
    # what an accepted ``eval`` carries when the caller's stream asked for it
    # (WP-1949); ``None`` leaves both drivers' emission exactly as it was
    preview = (_preview_builder(model, table) if _wants_preview(events)
               else None)
    if solver == "trf":
        # One wrapper, two jobs in a fixed order per call: emit the eval event
        # *measured against the incumbent*, then let the tracker accept.  scipy
        # TRF exposes no per-iteration callback, so the residual closure is the
        # hook (the emitted dict is plain floats — no pydantic here), and
        # acceptance/step fields are reconstructed exactly as _StepTracker's
        # docstring describes.  TRF's trust radius is scipy-internal: the trial
        # ``step_norm`` sequence is its observable shadow — a trial step never
        # exceeds the radius, and rejections shrink it (WP-1113).  The LM
        # driver reports its trials through a real callback instead
        # (``_lm_outcome``), so it does not wrap the residual.
        residual = _tracked(residual, tracker, events, stage, table,
                            preview=preview)
    n_table = len(table.free_paths)
    x0 = table.x0()
    lo, hi = table.bounds()
    if model.pawley is not None:
        # append the per-hkl intensity block (bounded ≥ 0)
        plo, phi = model.pawley_bounds()
        x0 = np.concatenate([x0, model.pawley_x0()])
        lo = np.concatenate([lo, plo])
        hi = np.concatenate([hi, phi])
    n_aux = len(x0) - n_table
    x0 = _feasible_start(x0, lo, hi, solver)
    _refuse_no_room(x0, lo, hi, stage, table.free_paths, table.no_room)

    r0 = residual(x0)
    # invariant 2: whatever built the columns, the residual is fp64 on host —
    # checked once per solve, not per iteration
    require_fp64(r0, "least-squares residual")
    cost0 = 0.5 * float(r0 @ r0)
    tracker.accept(x0, cost0)  # the LM path's seed; a no-op after the TRF wrapper
    if len(x0) == 0:
        return LSQOutcome(x0, cost0, cost0, 0, "converged", None, None, None,
                          solver=solver,
                          n_degenerate_cell_probes=cell_guard.n_degenerate)

    def stopped(kind: str, columns=()) -> LSQOutcome:
        if model.pawley is not None:
            # the residual evaluations wrote their trial intensities into
            # the per-phase buffers; the outcome is the start, so are they
            model.set_pawley_intensities(x0[n_table:])
        return _non_finite_outcome(kind, columns, table.free_paths, x0, n_table,
                                   cost0, solver, cell_guard, lapack_start)

    if not np.all(np.isfinite(r0)):
        # both drivers refuse this start with a ValueError (WP-2048)
        return stopped("residual")

    n_truncated, truncated_by = 0, {}
    # one budget, in residual evaluations, for both drivers (WP-1937)
    max_nfev = max_iter * NFEV_PER_ITERATION
    try:
        res = _drive_single(model, table, residual, jacobian, x0, lo, hi,
                            n_table=n_table, n_aux=n_aux, max_nfev=max_nfev,
                            ftol=ftol, events=events, stage=stage,
                            tracker=tracker, backend=backend, solver=solver,
                            cancel=cancel, preview=preview, shift_tol=shift_tol,
                            fall_tol=fall_tol, profile_stop=profile_stop)
    except _NonFiniteJacobian as stop:
        return stopped("jacobian", stop.columns)
    if solver == "lm":
        n_truncated, truncated_by = res.n_truncated, res.truncated_by
    status = "converged" if res.status > 0 else ("max_iter" if res.status == 0 else "diverged")
    termination = (res.termination if solver == "lm"
                   else _TRF_TERMINATION.get(res.status, str(res.status)))
    # trf runs no such test, and its result has neither reading
    shift_reading = getattr(res, "gauss_newton_shift", None)
    fall_reading = getattr(res, "gauss_newton_fall", None)

    # esds from the *full* augmented covariance (table ↔ intensity correlation
    # feeds the table esds too), then split: table columns stay in the outcome,
    # the intensity tail lands on the model's Pawley block.
    unc = Uncertainties()
    if compute_uncertainties and res.jac is not None and len(res.fun) > len(res.x):
        unc = measure_uncertainties(model, table, res.x, res.jac, res.fun,
                                    probe=probe, face_jacobian=face_jacobian,
                                    backend=backend, background_esd=background_esd)
    if unc.stderr_full is None and model.pawley is not None and not model.pawley.ridged:
        # an earlier solve's esds would decide which of a bank's lines count as measured
        model.pawley.stderr = model.pawley.group_sum_stderr = None
    if model.pawley is not None:
        # pin the final refined intensities into the per-phase buffers (the last
        # residual eval is not guaranteed to sit exactly at the solution)
        model.set_pawley_intensities(res.x[n_table:])
    jac_table = np.asarray(res.jac)[:, :n_table] if res.jac is not None else None
    # off the *full* augmented Jacobian, then sliced to the table columns: the
    # aux block's own angles belong with the Pawley intensities, not here
    cos_table = _residual_cosine(res.jac, res.fun,
                              getattr(res, "row_gradient", None))
    if cos_table is not None:
        cos_table = cos_table[:n_table]
    return LSQOutcome(res.x[:n_table], cost0, float(res.cost), int(res.nfev), status,
                      jac_table, unc.stderr, unc.correlation, n_aux=n_aux, solver=solver,
                      residual_cosine=cos_table,
                      active_bounds=_active_bounds(res, n_table),
                      active_undetermined=_active_undetermined(res, n_table),
                      n_constraint_truncations=n_truncated,
                      truncated_by=truncated_by,
                      blocks_on_face=getattr(res, "blocks_on_face", None),
                      max_shift_over_esd=_final_shift_over_esd(
                          table, _final_step(tracker, res), unc.stderr_full,
                          unc.correlation, n_table),
                      termination=termination, shift_over_esd=shift_reading,
                      predicted_chi2_reduction=fall_reading,
                      n_degenerate_cell_probes=cell_guard.n_degenerate,
                      n_lapack_fallbacks=lapack.retries() - lapack_start,
                      covariance_error=unc.covariance_error,
                      discarded=unc.discards,
                      discarded_subspace=unc.subspace,
                      flat_basis=unc.flat_basis,
                      esd_inflation=unc.esd_inflation,
                      moment_angle_tests=unc.moment_angle_tests,
                      face_esd_ratios=unc.face_ratios,
                      resolved=unc.resolved,
                      background_esd=unc.background_esd,
                      bounds=(np.array(lo[:n_table]), np.array(hi[:n_table])),
                      active_rows=_table_rows(res, solver, n_table))


def solve_pawley_intensities(model: CompiledModel, values: dict[str, float]) -> None:
    """The Pawley intensities that fit the data best at ``values``, written to
    ``model``'s buffers.

    Every other parameter stands still, so the intensities are one bounded
    linear least squares (Pawley, 1981, J. Appl. Cryst. 14, 357): the columns
    are exact and constant, and the driver's undamped first step is the
    minimum.  It is the solve a stage that frees nothing makes, on the same
    rows, restraint block included.  ``model.pawley``'s esds are not touched,
    and a model that is not finite at ``values`` keeps the intensities it had.
    """
    from . import lm as lm_mod

    xp = get_backend()
    sqrt_w = 1.0 / model.sigma

    def residual(x: np.ndarray) -> np.ndarray:
        return row_layout.assemble(model, row_layout.ResidualInputs(
            values=values, intens=model.split_pawley_intensities(x),
            theta_aux=x, sqrt_w=sqrt_w, y_obs=model.y_obs, xp=xp))

    lo, hi = model.pawley_bounds()
    x0 = model.pawley_x0()
    r0 = residual(x0)
    jac = np.zeros((len(r0), len(x0)), dtype=np.float64)
    bases = model.derivative_bases(values, model.split_pawley_intensities(x0),
                                   axial_derivs=False, profile_derivs=False)
    _pawley_intensity_columns(model, bases, values, sqrt_w, jac, 0,
                              row_layout.block(model, "pawley_restraint").start)
    if not (len(x0) and np.all(np.isfinite(r0)) and np.all(np.isfinite(jac))):
        return
    build = ((_pawley_normal_equations(model, 0)
              if len(x0) > lm_mod.BVLS_MAX_COLUMNS else None)
             or lm_mod._normal_equations)
    a, _ = build(jac, r0)          # J is constant, so A is formed once
    res = lm_mod.minimize(residual, lambda x: jac, x0, lo=lo, hi=hi,
                          normal_equations=lambda j, r: (a, -(j.T @ r)))
    model.set_pawley_intensities(res.x)


@dataclass
class Uncertainties:
    """What :func:`measure_uncertainties` reads off one Jacobian.

    Every field is ``None`` where nothing was measured, and each carries the
    contract of the :class:`LSQOutcome` field it is handed to.
    """

    #: the table columns' esds, ``inf`` where a column measured nothing
    stderr: np.ndarray | None = None
    correlation: np.ndarray | None = None
    #: the whole vector's esds, a Pawley block's intensities last
    stderr_full: np.ndarray | None = None
    esd_inflation: float | None = None
    covariance_error: str | None = None
    discards: tuple[int, np.ndarray] | None = None
    subspace: DiscardedSubspace | None = None
    moment_angle_tests: list[MomentAngleTest] | None = None
    face_ratios: dict[str, float] | None = None
    resolved: ResolvedTable | None = None
    background_esd: np.ndarray | None = None
    flat_basis: np.ndarray | None = None


def measure_uncertainties(model: CompiledModel, table: ParameterTable,
                          x: np.ndarray, jac, fun: np.ndarray, *,
                          probe, face_jacobian, backend: str = "numpy",
                          background_esd: bool = True) -> Uncertainties:
    """The esds and the covariance at ``x``, from the Jacobian and residual there.

    The one reading of a covariance for a single pattern: a solve calls it at
    its answer, and :mod:`rietx.optimize.step_covariance` at a history step's
    stored values.  ``x`` is the whole vector, a Pawley block's intensities
    after the table's columns, and those intensities' esds are written on
    ``model.pawley``.  ``probe`` is the residual closure the stationary-angle
    test evaluates and ``face_jacobian`` the Jacobian the strain-face test
    takes once more; neither is called on a model with no free moment angle
    and no free Stephens block.
    """
    n_table = len(table.free_paths)
    # a moment angle at a direction the pattern is even about leaves the
    # covariance, and only the covariance (WP-1929)
    moment_angle_tests, stationary = stationary_angle_test(
        probe, x, jac, model.n_points, table.free_paths,
        _column_entries([table], [np.arange(n_table)], len(x)),
        len(x), angle_block=_analytic_angle_block(model, table))
    if stationary:
        # the test's own flat-rotation guard (#1576 Q6): a record only,
        # read here because only here are the table and its free columns
        # the ones the test ran on.  Imported late: refine imports this
        # module, and the guard is the flat-moment hold's own probe.
        from ..refine import _flat_rotation_checks
        moment_angle_tests = _flat_rotation_checks(model, table, x, moment_angle_tests)
    held_out = _without_columns(jac, stationary)
    # imported late for the same reason
    from ..refine import width_flat_basis
    flat = width_flat_basis([model], [table], [np.arange(n_table)], x)
    eigen = _shared_eigen(held_out) if model.pawley is not None else None
    (stderr_full, corr_full, esd_inflation, covariance_error,
     discards, subspace) = _guarded_covariance(held_out, fun, len(x),
                                               n_data=model.n_points,
                                               eigen=eigen, flat=flat)
    if stderr_full is None:
        return Uncertainties(covariance_error=covariance_error,
                             moment_angle_tests=moment_angle_tests)
    face_ratios = _face_esd_ratios([model], [table], [np.arange(n_table)],
                                   table.free_paths, face_jacobian, x, fun,
                                   stationary, stderr_full, backend=backend)
    stderr_full, subspace = _without_face_esds(face_ratios, table.free_paths,
                                               stderr_full, subspace)
    if model.pawley is not None:
        model.pawley.stderr = stderr_full[n_table:]
        model.pawley.group_sum_stderr = _group_sum_stderr(
            model.pawley, n_table + np.arange(model.pawley.n), stderr_full,
            corr_full, subspace)
    resolved = (_pawley_resolved(held_out, corr_full, stderr_full, n_table, eigen=eigen)
                if model.pawley is not None else None)
    curve = None
    if background_esd and model.pawley is not None:
        curve = _data_background_esd(model, table, x, held_out, fun)
    return Uncertainties(
        stderr=stderr_full[:n_table], correlation=corr_full[:n_table, :n_table],
        stderr_full=stderr_full, esd_inflation=esd_inflation, discards=discards,
        subspace=None if subspace is None else subspace.take(slice(0, n_table)),
        moment_angle_tests=moment_angle_tests, face_ratios=face_ratios,
        resolved=resolved, background_esd=curve,
        flat_basis=None if flat is None else flat[:n_table])


def without_esd(stderr: np.ndarray, subspace: DiscardedSubspace | None,
                columns: list[int]) -> tuple[np.ndarray, DiscardedSubspace | None]:
    """``stderr`` and ``subspace`` with ``columns`` marked as measuring nothing,
    the mark every consumer reads as an absent esd (WP-2219)."""
    stderr = np.array(stderr, dtype=np.float64)
    stderr[columns] = np.inf
    if subspace is not None:
        kept = np.array(subspace.stderr, dtype=np.float64)
        kept[columns] = np.inf
        subspace = DiscardedSubspace(subspace.lost, kept)
    return stderr, subspace


def _data_background_esd(model, table, theta, jac, fun) -> np.ndarray | None:
    """:attr:`LSQOutcome.background_esd`: the data rows' background esd at the
    answer, ``inf`` where undetermined, ``None`` where nothing was measured.

    The Jacobian is the one the covariance was built from, stationary
    columns zeroed, so no second evaluation runs.  The eigensolve is a second
    one wherever rows sit below the data (a P-spline's penalty, a Pawley
    model's restraints), since dropping them changes the normal matrix.
    """
    from .background_band import background_esd

    try:
        curve = background_esd(model, table, theta, jac, fun, data_rows_only=True)
    except np.linalg.LinAlgError:
        return None
    if curve.esd is None:
        return None
    return np.where(curve.undetermined, np.inf, curve.esd)


#: The row blocks the stacked joint residual places (``rows.BLOCK_ORDER`` names).
#: A model carrying rows in any other block is refused by name rather than
#: stacked into the wrong place.  A centroid origin's rows
#: (``origin_restraint``, WP-1912, WP-2029) sit on the one pattern that carries a
#: structure's, built there as aₙ/√w, and stack below the soft restraints.
_JOINT_BLOCKS = ("data", "background_penalty", "pawley_restraint", "soft_restraint",
                 "origin_restraint")


def _joint_blocks(model: CompiledModel) -> dict[str, slice]:
    """One model's row blocks the joint residual places, read off ``rows.layout``."""
    out = {}
    for b in row_layout.layout(model):
        if b.name in _JOINT_BLOCKS:
            out[b.name] = b.rows
        elif b.n:
            raise NotImplementedError(
                f"a joint refinement does not stack the {b.name!r} row block "
                f"({b.n} rows); it places only {', '.join(_JOINT_BLOCKS)}")
    return out


def _joint_restraint_shared(models: list[CompiledModel],
                            mtable: "MultiParameterTable") -> list[bool]:
    """Per compiled restraint item, whether a joint fit holds it once.

    Each pattern compiles the one structure, so each model carries every
    restraint's rows.  Stacked as they are, a restraint on the shared
    structure would count once per pattern and weigh N times against the
    data (WP-1995; the problem the centroid origin's compile solves with one
    carrying pattern, ``model.origin.compile_joint_origin``).  So a
    restraint is held **once per quantity it restrains**:

    * one whose every path is one column of the joint fit (the default for a
      structure: ``MultiParameterTable.row_path`` names it bare), and that no
      pattern's own row reaches, free or fixed, is one function of θ in every model:
      ``True``, held once;
    * one reading a per-pattern row (a ``ValueRestraint`` on
      ``instrument.zero_shift``, a bond under a per-pattern or parametric
      cell) restrains a different quantity in each pattern: ``False``, each
      pattern holding its own row.

    Empty when no model carries restraints.  Refused: models that disagree
    about their restraints, and a path that is no row of a pattern's table
    (a ``pattern.N.``-scoped value path, which would restrain one pattern alone,
    is not built).
    """
    compiled = [m.restraints for m in models]
    if all(c is None for c in compiled):
        return []
    items = [None if c is None else c.item_rows() for c in compiled]
    if any(it is None or [p for _, p in it] != [p for _, p in items[0]]
           for it in items):
        raise ValueError(
            "the patterns of a joint refinement compile different soft "
            "restraints; a joint fit restrains one structure, so every "
            "pattern's copy must declare the same restraints")
    from ..params.multi import row_shared

    shared = [True] * len(items[0])
    for h, table in enumerate(mtable.tables):
        # every entry a per-pattern row moves, free or fixed: read off the
        # declarations (``entry_reach``) rather than C, so a derived row (a
        # body atom) whose per-pattern inputs a stage holds still counts,
        # and the answer does not depend on which columns are free
        reach = table.entry_reach()
        own = {d for e in table.entries if not row_shared(mtable.sharing, e)
               for d in reach.get(e.path, ())}
        for k, (_, paths) in enumerate(items[h]):
            for path in paths:
                i = table._paths.get(path)
                if i is None:
                    raise ValueError(
                        f"a soft restraint reads {path!r}, which is no parameter "
                        f"of pattern {h}'s model; a joint fit restrains each "
                        "pattern's own copy of an unscoped path, and a "
                        "restraint on one pattern alone (a pattern.N. path) is "
                        "not built")
                if (mtable.row_path(h, table.entries[i]).startswith("pattern.")
                        or path in own):
                    shared[k] = False
    return shared


def _joint_restraint_rows(models: list[CompiledModel],
                          mtable: "MultiParameterTable") -> list[np.ndarray]:
    """Per pattern, which of its soft-restraint rows the joint residual holds.

    Indices into each model's soft-restraint block: a shared restraint's rows
    from pattern 0 alone, every other restraint's from each pattern
    (:func:`_joint_restraint_shared`).
    """
    return [rows for rows, _ in _joint_restraint_layout(models, mtable)]


def _joint_restraint_layout(models: list[CompiledModel],
                            mtable: "MultiParameterTable"
                            ) -> list[tuple[np.ndarray, np.ndarray]]:
    """Per pattern, ``(rows, held_per_pattern)``: the soft-restraint row
    indices the joint residual holds (:func:`_joint_restraint_rows`) and, per
    row, whether it is a per-pattern prior (``True``) or a shared one held once
    (``False``).  A per-pattern row carries ``√w_h`` in the joint residual."""
    shared = _joint_restraint_shared(models, mtable)
    if not shared:
        return [(np.zeros(0, dtype=np.int64), np.zeros(0, dtype=bool))
                for _ in models]
    out = []
    for h, m in enumerate(models):
        idx: list[int] = []
        own: list[bool] = []
        for (rows, _), once in zip(m.restraints.item_rows(), shared, strict=True):
            if h == 0 or not once:
                idx.extend(range(rows.start, rows.stop))
                own.extend([not once] * (rows.stop - rows.start))
        out.append((np.asarray(idx, dtype=np.int64), np.asarray(own, dtype=bool)))
    return out


def _stacked_rows(models: list[CompiledModel]) -> tuple[int, int]:
    """``(n_data_total, n_rows)`` of the stacked joint residual, for sizing:
    every pattern's data, background-penalty and Pawley-restraint rows, every
    model's soft-restraint rows, of which the residual holds a shared restraint's
    once (:func:`_joint_restraint_rows`), so ``n_rows`` is a bound, and a
    centroid origin's rows on the one pattern that carries a structure's
    (``model.origin.compile_joint_origin``, WP-2029)."""
    sizes = [row_layout.block_sizes(m) for m in models]
    n_data = sum(s["data"] for s in sizes)
    return n_data, n_data + sum(s["background_penalty"] + s["pawley_restraint"]
                                + s["soft_restraint"] + s["origin_restraint"]
                                for s in sizes)


def _joint_aux_counts(models: list[CompiledModel]) -> list[int]:
    """Each pattern's Pawley intensity count, 0 outside Pawley (WP-2104).

    A joint Pawley fit keeps one off-table intensity block per pattern,
    never shared across them.  The joint vector is ``[the table's columns |
    pattern 0's block | pattern 1's …]``, so each block is one
    pattern's own columns, the arrow's diagonal in ``optimize/blocked.py``.
    """
    return [0 if m.pawley is None else int(m.pawley.n) for m in models]


def _joint_aux_slices(models: list[CompiledModel], n_table: int) -> list[slice]:
    """Where each pattern's intensity block sits in the joint vector."""
    off = n_table + np.concatenate([[0], np.cumsum(_joint_aux_counts(models))])
    return [slice(int(a), int(b)) for a, b in zip(off[:-1], off[1:], strict=True)]


def _joint_aux_paths(models: list[CompiledModel]) -> list[str]:
    """A name per joint intensity column, ``pattern.<h>.pawley.<k>``, in vector
    order.  Not table paths: a reader that counts free columns (the form
    test's χ²_red) or aligns a matrix with names reads these after
    ``free_paths``."""
    return [f"pattern.{h}.pawley.{k}" for h, n in enumerate(_joint_aux_counts(models))
            for k in range(n)]


def _table_part(jac, n_table: int, n_maps: list[int]):
    """The joint Jacobian against the table's columns alone, the Pawley
    blocks dropped, as :func:`run_least_squares` slices its own."""
    if jac is None:
        return None
    if isinstance(jac, BlockJacobian):
        return BlockJacobian([b[:, :k] for b, k in zip(jac.blocks, n_maps, strict=True)],
                             [c[:k] for c, k in zip(jac.col_maps, n_maps, strict=True)],
                             jac.n_data, jac.n_pen, n_table, n_restr=jac.n_restr)
    return np.asarray(jac)[:, :n_table]


def _multi_closures(models: list[CompiledModel], mtable: "MultiParameterTable",
                    *, weights: list[float] | None = None,
                    backend: str = "numpy", layout: str = "dense"):
    """(residual, jacobian, n_data_total) for the stacked joint solve.

    Split out of :func:`run_multi_least_squares` so the stacked layout is
    reachable without running a solve — WP-0404's cross-backend matrix compares
    this Jacobian across backends exactly as the solver would build it.

    The rows are ``[every pattern's data | every pattern's background
    penalty | the soft-restraint rows]``, each model's blocks read off
    ``rows.layout`` (WP-1995).  Data and penalty rows carry ``√w_h``.  A
    restraint on the shared structure carries none and is held once rather
    than once per pattern, being a prior on no pattern's measurement; a
    restraint row held per pattern (a prior on that pattern's own parameter,
    :func:`_joint_restraint_layout`) carries ``√w_h`` like the background
    penalty, so each pattern minimises ``w_h·(S_y,h + S_G,h)``, whose minimiser is the
    single fit's: the prior's strength against its data does not move with
    the weight.
    Everything past ``n_data_total`` is the penalty side, so the restraint
    rows are in JᵀJ and out of χ², Rwp and Bérar-Lelann, as in a single fit.

    ``layout="blocked"`` returns the same Jacobian as a
    :class:`~.blocked.BlockJacobian`, each pattern's rows against
    its own columns, whose :meth:`~.blocked.BlockJacobian.toarray` is the
    dense matrix entry for entry (WP-1325).

    In Pawley mode θ is ``[mtable.free_paths | each pattern's intensity
    block]`` (:func:`_joint_aux_slices`, WP-2104), and each pattern's rows
    below its data carry its Pawley restraint rows after its background
    penalty.  Outside Pawley θ is the table's alone.
    """
    if layout not in blocked.LAYOUTS:
        raise ValueError(f"unknown Jacobian layout {layout!r}; "
                         f"available: {', '.join(blocked.LAYOUTS)}")
    n_hist = len(models)
    weights = [1.0] * n_hist if weights is None else list(weights)
    if len(weights) != n_hist:
        raise ValueError("weights must have one entry per pattern")
    sqrt_w = [float(np.sqrt(w)) for w in weights]

    residuals = [_make_residual(m, t) for m, t in zip(models, mtable.tables, strict=True)]
    jacobians = [_jacobian_for(m, t, backend)
                 for m, t in zip(models, mtable.tables, strict=True)]
    blocks = [_joint_blocks(m) for m in models]
    data = [b["data"] for b in blocks]
    # the rows below the data that carry √w_h: the background penalty, then a
    # Pawley model's restraint rows (adjacent in ``rows.BLOCK_ORDER``, WP-2104)
    pen = [slice(b["background_penalty"].start, b["pawley_restraint"].stop)
           for b in blocks]
    rlayout = _joint_restraint_layout(models, mtable)
    restr = [np.concatenate([b["soft_restraint"].start + k,
                             np.arange(b["origin_restraint"].start,
                                       b["origin_restraint"].stop, dtype=np.int64)])
             for b, (k, _) in zip(blocks, rlayout, strict=True)]
    # √w_h on a per-pattern restraint row (a prior on that pattern's own
    # parameter, pulling against data scaled by w_h); 1 on a shared one.  A
    # centroid origin's rows are built a/√w on their carrying pattern, so √w_h
    # leaves the row a·Δ (WP-2029)
    restr_scale = [np.concatenate([np.where(own, sqrt_w[h], 1.0),
                                   np.full(b["origin_restraint"].stop
                                           - b["origin_restraint"].start, sqrt_w[h])])
                   for h, ((_, own), b) in enumerate(zip(rlayout, blocks, strict=True))]
    n_data = [s.stop - s.start for s in data]
    n_pen = [s.stop - s.start for s in pen]
    n_restr = [len(r) for r in restr]
    data_off = np.concatenate([[0], np.cumsum(n_data)])
    n_data_total = int(data_off[-1])
    pen_off = n_data_total + np.concatenate([[0], np.cumsum(n_pen)])
    restr_off = int(pen_off[-1]) + np.concatenate([[0], np.cumsum(n_restr)])
    n_rows = int(restr_off[-1])
    # a Pawley pattern's intensity block rides after the table's columns,
    # one block per pattern (WP-2104); outside Pawley every slice is empty
    n_table = len(mtable.free_paths)
    aux = _joint_aux_slices(models, n_table)
    n_cols = aux[-1].stop if aux else n_table
    col_maps = [np.concatenate([np.asarray(mtable.col_map(h), dtype=np.int64),
                                np.arange(a.start, a.stop, dtype=np.int64)])
                if a.stop > a.start else mtable.col_map(h)
                for h, a in enumerate(aux)]

    def split(theta: np.ndarray) -> list[np.ndarray]:
        thetas = mtable.split(theta)
        return [np.concatenate([t, theta[a]]) if a.stop > a.start else t
                for t, a in zip(thetas, aux, strict=True)]

    def residual(theta: np.ndarray) -> np.ndarray:
        thetas = split(theta)
        data_parts: list[np.ndarray] = []
        pen_parts: list[np.ndarray] = []
        restr_parts: list[np.ndarray] = []
        for h in range(n_hist):
            r = residuals[h](thetas[h])
            data_parts.append(sqrt_w[h] * r[data[h]])
            if n_pen[h]:
                pen_parts.append(sqrt_w[h] * r[pen[h]])
            if n_restr[h]:
                restr_parts.append(restr_scale[h] * r[restr[h]])
        return (np.concatenate(data_parts + pen_parts + restr_parts) if n_rows
                else np.zeros(0))

    def jacobian(theta: np.ndarray) -> np.ndarray:
        thetas = split(theta)
        J = np.zeros((n_rows, n_cols), dtype=np.float64)
        for h in range(n_hist):
            Jh = jacobians[h](thetas[h])
            cm = col_maps[h]
            do = int(data_off[h])
            J[do:do + n_data[h], cm] = sqrt_w[h] * Jh[data[h]]
            if n_pen[h]:
                po = int(pen_off[h])
                J[po:po + n_pen[h], cm] = sqrt_w[h] * Jh[pen[h]]
            if n_restr[h]:
                ro = int(restr_off[h])
                J[ro:ro + n_restr[h], cm] = restr_scale[h][:, None] * Jh[restr[h]]
        return J

    def block_jacobian(theta: np.ndarray) -> BlockJacobian:
        # the dense closure's entries, never scattered: each pattern's rows
        # stay against its own columns (WP-1325)
        thetas = split(theta)
        parts = []
        for h in range(n_hist):
            Jh = jacobians[h](thetas[h])
            if not n_restr[h] and pen[h].stop == Jh.shape[0]:
                parts.append(sqrt_w[h] * Jh)
                continue
            parts.append(np.concatenate([sqrt_w[h] * Jh[:pen[h].stop],
                                         restr_scale[h][:, None] * Jh[restr[h]]]))
        return BlockJacobian(parts, col_maps,
                             n_data, n_pen, n_cols, n_restr=n_restr)

    return (residual, jacobian if layout == "dense" else block_jacobian,
            n_data_total)


def run_multi_least_squares(models: list[CompiledModel],
                            mtable: "MultiParameterTable", *,
                            weights: list[float] | None = None,
                            max_iter: int = 100, ftol: float = FTOL,
                            compute_uncertainties: bool = True,
                            backend: str = "numpy",
                            solver: str = DEFAULT_SOLVER,
                            events=None, stage: str = "",
                            cancel=None,
                            shift_tol: float | None = None,
                            fall_tol: float | None = None,
                            profile_stop: "lm_mod.ProfileStop | None" = None
                            ) -> LSQOutcome:
    """Joint solve of several patterns stacked into one residual (WP-0308).

    Each pattern keeps its own compiled model (⇒ its own frozen hkl list,
    windows, FCJ node counts) and its own :class:`ParameterTable`; the combined
    free vector θ threads through them via ``mtable``'s column map, so a *shared*
    structural column (cell, coordinates, ADPs …) receives Jacobian
    contributions from *every* pattern — that is what refines the shared
    quantity better than any single pattern could.

    Row layout is [all patterns' data rows] then [all patterns' background-
    penalty rows] then [the soft-restraint rows, a shared structure's once]
    (:func:`_multi_closures`), so :func:`covariance_estimates` (which treats the first
    ``n_data`` rows as data for χ² and the Bérar-Lelann factor) is reused
    verbatim.  The BL run-of-signs statistic is therefore evaluated on the
    *concatenated* data residual: WP-0407 examined this and kept it as-is —
    each pattern join contaminates the statistic with at most one artificial
    run boundary (a point where consecutive residuals are not 2θ-neighbours),
    i.e. ≤ ``n_hist − 1`` boundaries out of ``n_data_total``, negligible for the
    handful of patterns co-refined here.  A per-pattern decomposition was not
    adopted because BL applies as a single scalar to the whole covariance
    diagonal and a *shared* parameter draws from every pattern, so there is
    no clean single per-parameter factor to combine.  A per-pattern scalar
    weight ``w_h`` scales both that
    pattern's data and its penalty rows by ``√w_h`` — keeping the smoothness
    prior's strength relative to the data fixed; default unit weights leave the
    residual identical to N independent solves sharing the structure.  The BL
    factor is read on each point's own Δ/σ, the weight divided out, so a factor
    common to every weight moves no esd.

    ``solver`` selects the driver exactly as in :func:`run_least_squares` —
    this is the *second* entry point WP-0308 warned about, and a solver swap
    that reached only the single-pattern one would leave joint refinements
    silently on scipy.  Under it the single fit's rows are built per
    pattern on the joint columns: the Stephens cone and texture positivity
    (:func:`_joint_positivity_inequalities`, WP-2239), the width rows
    (:func:`_joint_width_inequalities`) and each tied entry's own bounds, a
    parametric target's in every subset pattern among them
    (:func:`_joint_tied_bound_inequalities`, WP-1325), are built, and the
    steps they shaped are counted as the single fit counts them.

    ``events``, ``stage`` and ``cancel`` are :func:`run_least_squares`' own
    (WP-1341).  An ``eval`` is one evaluation of the *stacked* residual, so
    its ``cost`` and its ``values`` are the joint solve's, aligned with
    ``mtable.free_paths``.  ``shift_tol`` is
    :func:`run_least_squares`' own too (WP-2317), the shift read on the joint
    columns.  So is ``profile_stop``, read on the stacked χ² as the solve
    weights it, Σ w_h·S_h.

    The stacked Jacobian is held one of two ways (WP-1325), chosen by
    :func:`.blocked.choose_layout` and recorded on
    :attr:`LSQOutcome.jacobian_layout`: dense, as every joint fit was before,
    or as a :class:`~.blocked.BlockJacobian` once the dense matrix would pass
    :data:`.blocked.DENSE_JACOBIAN_MAX_BYTES`.  Blocked, the LM driver forms
    its normal equations block by block and the covariance is the Schur
    complement of the arrow; every reader below takes the blocks.
    """
    if solver not in SOLVERS:
        raise ValueError(f"unknown solver {solver!r}; available: {', '.join(SOLVERS)}")
    _refuse_joint_preview(events)   # the backstop; the fit refuses first
    lapack_start = lapack.retries()
    # dense below a size, blocked above it (WP-1325, ``blocked.choose_layout``)
    n_table = len(mtable.free_paths)
    aux = _joint_aux_slices(models, n_table)
    n_aux = sum(a.stop - a.start for a in aux)
    layout = blocked.choose_layout(_stacked_rows(models)[1], n_table + n_aux, solver)
    residual, jacobian, n_data_total = _multi_closures(
        models, mtable, weights=weights, backend=backend, layout=layout)
    # The same two guards :func:`run_least_squares` wires up, for the same
    # reason and on the same closures: ``_multi_closures`` stacks the very
    # ``_make_residual``/``_jacobian_for`` pairs that function wraps, and a
    # shared cell is unbounded here exactly as it is there.  Left
    # unguarded this entry point turned issue #283's survivable
    # ``RuntimeWarning`` into a stage-killing ``DegenerateCellError``, which is
    # the outcome the guards exist to prevent.
    cell_guard = _DegenerateCellGuard(residual)
    residual = cell_guard
    # the face test's own, outside the degenerate-cell guard for
    # :func:`run_least_squares`' reason (WP-2317 R11)
    face_jacobian = _FiniteJacobianGuard(jacobian)
    jacobian = _DegenerateCellJacobianGuard(jacobian, cell_guard)
    jacobian = _FiniteJacobianGuard(jacobian)
    n_cols = n_table + n_aux

    if cancel is not None:
        # read at an evaluation boundary, below the event wrapper, as in
        # :func:`run_least_squares`
        residual = _cancellable(residual, cancel, stage)

    # the closure the stationary-angle test probes after the solve, taken
    # below the TRF wrapper for :func:`run_least_squares`' reason: a probe
    # must not emit an ``eval`` or move the step tracker
    # ``max_shift_over_esd`` is read from
    probe = residual
    tracker = _StepTracker()
    if solver == "trf":
        # scipy TRF has no accepted-point hook, so the residual closure is
        # the hook, as in :func:`run_least_squares`
        residual = _tracked(residual, tracker, events, stage, mtable)

    _freeze_strain_cap_multi(models, mtable)
    _freeze_size_cap_multi(models, mtable)
    mtable.refresh_bounds()       # pushes both into the combined bound vectors
    x0 = mtable.x0()
    lo, hi = mtable.bounds()
    pawley = [m for m in models if m.pawley is not None]
    if pawley:
        # each pattern's intensity block, bounded ≥ 0, in pattern order
        # (``_joint_aux_slices``), as :func:`run_least_squares` appends one
        bounds = [m.pawley_bounds() for m in pawley]
        x0 = np.concatenate([x0, *[m.pawley_x0() for m in pawley]])
        lo = np.concatenate([lo, *[b[0] for b in bounds]])
        hi = np.concatenate([hi, *[b[1] for b in bounds]])
    x0 = _feasible_start(x0, lo, hi, solver)
    _refuse_no_room(x0, lo, hi, stage, mtable.free_paths, mtable.no_room)
    r0 = residual(x0)
    require_fp64(r0, "least-squares residual")
    cost0 = 0.5 * float(r0 @ r0)
    tracker.accept(x0, cost0)  # the LM path's seed; a no-op after the TRF wrapper
    if n_cols == 0:
        return LSQOutcome(x0, cost0, cost0, 0, "converged", None, None, None,
                          solver=solver,
                          n_degenerate_cell_probes=cell_guard.n_degenerate,
                          jacobian_layout=layout)

    def set_intensities(x: np.ndarray, stderr_full: np.ndarray | None = None,
                        corr_full: np.ndarray | None = None,
                        subspace: DiscardedSubspace | None = None) -> None:
        # each pattern's block into its model's per-phase buffers, as the
        # single fit pins its own
        for m, a in zip(models, aux, strict=True):
            if m.pawley is not None:
                m.set_pawley_intensities(x[a])
                if stderr_full is not None:
                    m.pawley.stderr = stderr_full[a]
                    m.pawley.group_sum_stderr = _group_sum_stderr(
                        m.pawley, np.arange(len(x))[a], stderr_full, corr_full,
                        subspace)

    def stopped(kind: str, columns=()) -> LSQOutcome:
        # the evaluations wrote trial intensities; the outcome is the start
        set_intensities(x0)
        return _non_finite_outcome(kind, columns, mtable.free_paths, x0, n_table,
                                   cost0, solver, cell_guard, lapack_start,
                                   jacobian_layout=layout)

    if not np.all(np.isfinite(r0)):
        # the single-pattern rule (WP-2048), on the stacked residual
        return stopped("residual")

    max_nfev = max_iter * NFEV_PER_ITERATION
    try:
        if solver == "lm":
            res = _lm_outcome(residual, jacobian, x0, lo, hi, max_nfev=max_nfev,
                              ftol=ftol,
                              inequalities=_pad_inequalities(
                                  _joint_positivity_inequalities(
                                      models, mtable, x0[:n_table])
                                  + _joint_width_inequalities(models, mtable, x0[:n_table])
                                  + _joint_tied_bound_inequalities(
                                      mtable, x0[:n_table], lo[:n_table],
                                      hi[:n_table]), n_aux),
                              events=events, stage=stage, track=tracker, table=mtable,
                              cancel=cancel, shift_tol=shift_tol, fall_tol=fall_tol,
                              profile_stop=(None if profile_stop is None else
                                            replace(profile_stop, n_data=n_data_total)))
        else:
            with lapack.scipy_trf():
                res = least_squares(residual, x0, jac=jacobian, bounds=(lo, hi),
                                    method="trf", ftol=ftol, xtol=XTOL, gtol=None,
                                    max_nfev=max_nfev)
    except _NonFiniteJacobian as stop:
        return stopped("jacobian", stop.columns)
    status = "converged" if res.status > 0 else ("max_iter" if res.status == 0 else "diverged")
    termination = (res.termination if solver == "lm"
                   else _TRF_TERMINATION.get(res.status, str(res.status)))
    # trf runs no such test, and its result has neither reading
    shift_reading = getattr(res, "gauss_newton_shift", None)
    fall_reading = getattr(res, "gauss_newton_fall", None)

    # √w_h on each data row, which the Bérar-Lelann factor is read without;
    # ``None`` at unit weights, where the solve's rows are Δ/σ already
    row_weight = (None if weights is None or all(w == 1.0 for w in weights) else
                  np.concatenate([np.full(m.n_points, np.sqrt(w))
                                  for m, w in zip(models, weights, strict=True)]))
    stderr = corr = covariance_error = moment_angle_tests = esd_inflation = None
    stderr_full = discards = subspace = corr_full = subspace_full = face_ratios = None
    flat = None
    resolved = None
    if compute_uncertainties and res.jac is not None and len(res.fun) > len(res.x):
        # the single-pattern rule (WP-1929) on the stacked residual: a
        # moment angle's column is every pattern's rows of it, and a shared
        # angle is stationary only where the joint χ² says so
        moment_angle_tests, stationary = stationary_angle_test(
            probe, res.x, res.jac, n_data_total, mtable.free_paths,
            _column_entries(mtable.tables,
                           [mtable.col_map(h) for h in range(len(mtable.tables))],
                           len(res.x)),
            len(res.x), row_weight=row_weight)
        # off the full vector, the Pawley blocks with it, then sliced: the
        # single fit's rule, so the table esds carry the intensities'
        # correlation (``run_least_squares``)
        held_out = _without_columns(res.jac, stationary)
        # late for the single fit's reason: refine imports this module
        from ..refine import width_flat_basis
        flat = width_flat_basis(models, mtable.tables,
                                [mtable.col_map(h) for h in range(len(mtable.tables))],
                                res.x)
        eigen = _shared_eigen(held_out) if n_aux else None
        (stderr_full, corr, esd_inflation, covariance_error, discards,
         subspace) = _guarded_covariance(held_out, res.fun, len(res.x),
                                         n_data=n_data_total,
                                         row_weight=row_weight, eigen=eigen,
                                         flat=flat)
        if stderr_full is not None:
            face_ratios = _face_esd_ratios(
                models, mtable.tables,
                [mtable.col_map(h) for h in range(len(mtable.tables))],
                mtable.free_paths, face_jacobian, res.x, res.fun, stationary,
                stderr_full, backend=backend, row_weight=row_weight)
            stderr_full, subspace = _without_face_esds(
                face_ratios, mtable.free_paths, stderr_full, subspace)
        corr_full, subspace_full = corr, subspace
        if stderr_full is not None:
            if n_aux:
                resolved = _pawley_resolved(
                    held_out, corr, stderr_full, n_table, eigen=eigen,
                    col_maps=[mtable.col_map(h) for h in range(len(mtable.tables))])
            stderr, corr = stderr_full[:n_table], corr[:n_table, :n_table]
            if subspace is not None:
                subspace = subspace.take(slice(0, n_table))
    if pawley:
        # the last evaluation need not sit at the solution (the single fit's
        # reason), so the answer's intensities are written back here
        if stderr_full is None:
            set_intensities(res.x)
        else:
            set_intensities(res.x, stderr_full, corr_full, subspace_full)
    jac_table = (res.jac if not n_aux else _table_part(
        res.jac, n_table, [len(mtable.col_map(h)) for h in range(len(mtable.tables))]))
    if isinstance(jac_table, BlockJacobian):
        jac_data = jac_table.data_rows()
    else:
        jac_data = np.asarray(jac_table)[:n_data_total] if jac_table is not None else None
    cosine = _residual_cosine(res.jac, res.fun,
                              getattr(res, "row_gradient", None))
    if cosine is not None:
        cosine = cosine[:n_table]
    # ``jac_data`` drops the penalty and restraint *rows*; the angle keeps
    # them, being read off the cost the driver actually minimised
    return LSQOutcome(res.x[:n_table], cost0, float(res.cost), int(res.nfev), status,
                      jac_data, stderr, corr, n_aux=n_aux, solver=solver,
                      residual_cosine=cosine,
                      active_bounds=_active_bounds(res, n_table),
                      active_undetermined=_active_undetermined(res, n_table),
                      max_shift_over_esd=_final_shift_over_esd_multi(
                          mtable, _final_step(tracker, res), stderr, corr),
                      termination=termination, shift_over_esd=shift_reading,
                      predicted_chi2_reduction=fall_reading,
                      n_degenerate_cell_probes=cell_guard.n_degenerate,
                      n_lapack_fallbacks=lapack.retries() - lapack_start,
                      covariance_error=covariance_error,
                      discarded=discards,
                      discarded_subspace=subspace,
                      flat_basis=None if flat is None else flat[:n_table],
                      esd_inflation=esd_inflation,
                      moment_angle_tests=moment_angle_tests,
                      face_esd_ratios=face_ratios,
                      resolved=resolved,
                      jacobian_layout=layout,
                      jac_all_rows=jac_table,
                      # the single fit's count (WP-1938 D8): without it a
                      # joint fit's held steps never reached CONSTRAINT_ACTIVE
                      n_constraint_truncations=(res.n_truncated if solver == "lm"
                                                else 0),
                      truncated_by=(dict(res.truncated_by) if solver == "lm"
                                    else {}),
                      blocks_on_face=getattr(res, "blocks_on_face", None),
                      bounds=(np.array(lo[:n_table]), np.array(hi[:n_table])),
                      active_rows=_table_rows(res, solver, n_table))


def _table_rows(res, solver: str, n_table: int) -> dict[str, np.ndarray] | None:
    """:attr:`LSQOutcome.active_rows` off the driver's result: the LM masks
    cut to the table columns, a block whose holding rows reach only the
    Pawley block dropped; ``None`` under TRF, or where the driver's own is."""
    if solver != "lm" or res.active_rows is None:
        return None
    out = {}
    for label, mask in res.active_rows.items():
        cut = np.asarray(mask[:n_table], dtype=bool)
        if cut.any():
            out[label] = cut
    return out


def covariance_estimates(jac: np.ndarray, fun: np.ndarray, n_free: int,
                         n_data: int | None = None
                         ) -> tuple[np.ndarray, np.ndarray]:
    """Esds and correlation matrix from the weighted Jacobian at the solution.

    Cov = χ²_red · (JᵀJ)⁻¹ with χ²_red = Σr²/(N−P); esd_i = √Cov_ii, then
    multiplied by the Bérar-Lelann serial-correlation factor (Bérar & Lelann,
    1991, J. Appl. Cryst. 24, 1, § IV — see ``statistics.berar_lelann_factor``).  The
    returned esds therefore carry the inflation; the correlation matrix does
    **not** — it is the true Pearson matrix (unit diagonal) normalised by the
    *raw* sqrt-diagonal, so a genuinely degenerate pair reports |ρ| ≈ 1 and the
    0.98 high-correlation guard means what it says (WP-0407 fixed a placement
    bug where normalising by the inflated diagonal left corr with a 1/BL²
    diagonal, cancelling BL in the reported physical esds and deflating the
    guard).  A pseudo-inverse guards against singular normal matrices.

    Both esd consumers inherit the inflation: table esds flow through
    ``ParameterTable.stderr_physical`` as ``diag(C·corr·outer(s,s)·Cᵀ)`` with
    ``s`` already ×BL and ``corr`` now unit-diagonal (no cancellation), and the
    Pawley per-hkl tail (``model.pawley.stderr`` in :func:`run_least_squares`)
    is a slice of this ×BL diagonal used directly.

    With P-spline penalty rows appended (rows beyond ``n_data``), JᵀJ keeps
    them — (J_dᵀJ_d + λD₂ᵀD₂)⁻¹ is the regularised covariance — but χ² and
    the serial-correlation factor are evaluated on the *data* rows only
    (run-of-sign statistics on penalty rows would be meaningless).

    The solve is fp64 unconditionally (architecture invariant 2): cond(JᵀJ) =
    cond(J)², so forming and inverting the normal matrix is the step reduced
    precision can never take.  ``to_host_fp64`` is that boundary — a Jacobian
    whose columns were computed at fp32 is upcast here before JᵀJ, while the
    residual is *required* to have been fp64 all along.

    The pinv guarding, the symmetrisation and the fp64 boundary live in
    :func:`statistics.normal_factors`, shared with the per-peak profile fits
    (WP-1018) so the two surfaces cannot disagree about them; the final clip
    below removes the 1-ulp overshoot ``eigh`` can leave, so a reported
    correlation is always a valid one.  Note the clip is *not* the fix —
    clipping a 2.75 to 1.0 would report a degeneracy that the arithmetic, not
    the data, invented.

    :func:`_covariance_and_inflation` returns the same pair with the factor
    beside it.
    """
    stderr, corr, _ = _covariance_and_inflation(jac, fun, n_free, n_data)
    return stderr, corr


def _covariance_and_inflation(jac: np.ndarray, fun: np.ndarray, n_free: int,
                              n_data: int | None = None, *, eigen=None,
                              row_weight: np.ndarray | None = None
                              ) -> tuple[np.ndarray, np.ndarray, float]:
    """:func:`covariance_estimates`' esds and correlation, and the Bérar-Lelann
    factor those esds were multiplied by.

    The factor is returned rather than recomputed by a caller because it is
    measured on the solve's own last residual, and the residual a result's
    ``Statistics.esd_inflation`` is measured on is another one, built at the
    result's own compile.  Measured on 11-BM NAC (2-24°), the two differ by
    0.07 % on a Rietveld fit and 0.75 % on a Le Bail fit (WP-2002, B4).
    ``RefinedParameter.stderr_uncorrected`` divides by this one.

    ``row_weight`` is the √w_h a joint fit put on each data row of ``fun``.  The
    factor is measured with it divided out, on Δ/σ: the factor is not invariant
    to the residuals' scale, and the paper's zᵢ are read off differences
    normalised by their own σ.  Read off the weighted rows, two patterns at
    weights (10, 10) reported esds 7.5 % above the same fit at (1, 1).
    """
    from .statistics import (
        berar_lelann_factor,
        covariance_from_factors,
        normal_factors,
    )

    data = fun if n_data is None else fun[:n_data]
    # ``normal_covariance`` in its two factors, so the esd below can be taken
    # where the product overflows
    k, inv_d, _chi2_red = normal_factors(jac, data, n_free, eigen=eigen)
    live = inv_d > 0.0
    cov = covariance_from_factors(k, inv_d)
    # Normalise the correlation by the *raw* (un-inflated) sqrt-diagonal so it is
    # a true Pearson matrix with unit diagonal; apply Bérar-Lelann only to the
    # returned esd diagonal.  Normalising by the inflated diagonal instead (the
    # pre-WP-0407 bug) left corr with a 1/BL² diagonal, which then cancelled the
    # BL factor exactly inside ``ParameterTable.stderr_physical`` (making the
    # reported physical esds effectively raw) and deflated every off-diagonal by
    # BL² (killing the 0.98 high-correlation guard).
    sqrt = np.sqrt(np.maximum(np.diag(cov), 0.0))
    # A live column whose variance has no double can still have an esd that
    # does: one at a variance of ~1e+330 has an esd of ~1e+165 (WP-1463 met it
    # on a softplus scale at 1e-166, before WP-1938).  So the
    # root is taken before the product there, and its correlations come from
    # the scale-free K, where the product form would divide inf by inf.
    wide = live & ~np.isfinite(sqrt)
    if wide.any():
        # masked on ``live``: ``pinv`` leaves rounding-level entries in a dead
        # column's row of K (1e-35 measured), which the product form zeroes
        # through 1/d = 0 and a ratio of K entries would read as a correlation
        kd = np.where(live, np.sqrt(np.maximum(np.diag(k), 0.0)), 0.0)
        sqrt[wide] = inv_d[wide] * kd[wide]
    # the outer product is inside the errstate, not before it: with WP-1110's
    # infinite variance on a gradient-free column and an exactly-zero one on a
    # direction the pinv dropped, ``denom`` has a genuine 0 × inf.  The NaN is
    # then *discarded* correctly — ``nan > 0`` is False, so that pair's
    # correlation is 0, which is what it should be — but a RuntimeWarning
    # raised from a covariance path is noise that hides the next real one.
    with np.errstate(invalid="ignore", divide="ignore", over="ignore"):
        denom = np.outer(sqrt, sqrt)
        corr = np.where(denom > 0, cov / denom, 0.0)
        if wide.any():
            kk = np.outer(kd, kd)
            k_corr = np.where(kk > 0, k / kk, 0.0)
            corr[wide, :] = k_corr[wide, :]
            corr[:, wide] = k_corr[:, wide]
    corr = np.clip(corr, -1.0, 1.0)
    np.fill_diagonal(corr, np.where(sqrt > 0.0, 1.0, 0.0))
    factor = berar_lelann_factor(data if row_weight is None else data / row_weight)
    return sqrt * factor, corr, factor
