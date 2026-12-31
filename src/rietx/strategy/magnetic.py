"""From a nuclear fit with unexplained intensity to a ranked list of magnetic structures.

``solve_magnetic`` is a **strategy**, not a new physics term: every step below
is a verb this package already has, and the module's job is the order they run
in, the criterion the answers are ranked by, and the sentence that comes out
when the powder cannot separate two of them.

The chain, and who owns each link:

1. **k** — the satellite arm of the unexplained-intensity report
   (:mod:`rietx.report.satellites`, WP-1326) sorts the positive residual peaks
   into the three places one can be.  Peaks on a reciprocal-lattice point the
   *nuclear* structure factor forbids are the **k = 0 signature** and are never
   scored against a candidate k: no nuclear model, right or wrong, puts
   intensity at a systematic absence, and a magnetic space group generally
   drops the parent's glides and screws, so that excess *is* the hypothesis.
   Only the peaks at neither a calculated line nor a forbidden lattice point
   need a propagation vector, and those are what the ranked candidate list is
   scored on.  Neither → the workflow abstains and says which.
2. **candidates** — :func:`rietx.crystallography.magnetic.isotropy.candidates`
   (M-7) enumerates, for each magnetic site, every order-parameter direction of
   every small irrep with a non-zero multiplicity, and gives each one as a
   magnetic space group in its own cell.
3. **one trial refinement per powder-equivalence class** — never one per
   candidate.  :func:`~rietx.crystallography.magnetic.isotropy.equivalence_classes`
   is Shirane's rule (1959) made mechanical: members of a class are models a
   powder pattern to this d limit cannot separate, so refining each of them
   would spend N fits to produce N copies of one number and then invite a
   reader to rank them.  The class is the unit; its members are *named* in the
   result and the powder's inability to separate them is the finding.
4. **ranking, and abstention** — see :data:`SOLVE_TIE_DELTA_BIC`.  Never Rwp:
   a candidate with more free amplitudes always reaches a lower Rwp, so an Rwp
   ordering is a freedom ordering wearing a fit's clothes.

**What the ranking is.**  ΔBIC (:func:`rietx.report.layer2.delta_bic`,
Schwarz 1978 — the package's one BIC form), computed against a nuclear
reference refined *under the same stage list minus the moment paths*, so the
only difference between the two models is the moment block and ``n_added`` is
exactly the moment DOFs that stayed free.  The observation count is the
reference's effective one, as :func:`rietx.report.compare_freed` charges it
(issue #270; WP-2002, B12):

    ΔBIC = N_eff·ln(χ²_nuclear / χ²_trial) − n_added·ln N_eff,
    N_eff = N / f²,

N the fitted channels and f the Bérar-Lelann factor (Bérar & Lelann, 1991,
J. Appl. Cryst. 24, 1) the reference's solve multiplied its esds by.
Neighbouring channels of one peak share their residual's sign, so N counts
the same misfit several times, and at raw N any χ² gain outvotes the penalty
(:func:`~rietx.optimize.statistics.effective_sample_size`).  BIC is where
parsimony enters: ``−n_added·ln N_eff`` charges every extra amplitude, which
is why a nested triple of groups reaching the same profile comes out in the
order the smallest group first.  The **magnetic-only R**
(:attr:`MagneticTrial.r_magnetic`) is reported beside it, a profile R over
exactly the channels the nuclear model puts nothing on — WP-1326's buckets 2
and 3 — where 1.0 is "explains none of it" and 0 is "explains all of it".  It
ranks nothing.  A gap under :data:`SOLVE_TIE_DELTA_BIC` is **not** a ΔBIC
ranking: the classes inside it are tied *on ΔBIC*, and the verdict is an
abstention naming every tied class with its R_mag.  The tied classes come
first in the published list with the fewest moment parameters first, the
order of the highest-symmetry convention, and the reason says so.  Until 1.10
two keys broke a tie: an R_mag gap of more than 2 %, a margin chosen and never
measured, and a smaller moment-parameter count, which counted a cost the ΔBIC
already charges and declared a winner the data had not chosen.  Both are gone
(WP-2002, B12 and the ruling of 2026-10-20).

**The null test is a gate, not a column.**  A trial whose every moment comes
back unsupported (WP-1327 D4: below the floor *or* below
``MOMENT_SUPPORT_SIGMA`` of its own esd, because the null does not land at zero
— 0.0666 μ_B with an esd of 0.878 on a real 150 K pattern) cannot win, whatever
its ΔBIC.  When no trial has a supported moment the verdict is that there is
nothing to solve, or an abstention when no moment has an esd to test.  A powder-degenerate pair (``MOMENT_PAIR_DEGENERATE``) is tested as the pair: each
modulus alone rides a flat direction and fails the ratio however large it is,
so the gate reads the quadrature sum the powder does measure
(:attr:`MomentRow.pair_supported`).  Magnetic atoms sharing one position (a
mixed-occupancy site) are tested by the moment per position, |Σ occ·m|, against
the same floor and by how far χ² rises when it is held at zero and the rest
refitted, never by its esd (a co-sited :attr:`MomentRow.supported`,
:func:`~rietx.report.magnetic.position_supported`; ruled by
Mike on issue #1692): only that linear sum scatters from one position, and each
atom's own modulus is reported as not separately determined.

**What it refuses.**  A ``plan`` that leaves no moment free at its end in some
class, before any fit.  An X-ray pattern, by name: the *position* of a magnetic
satellite and of a superstructure reflection are the same and the inference is
not, and a moment refined against X-rays has no gradient anywhere
(:func:`rietx.model.forward.magnetic_wanted`).  A pattern whose report shows
no unexplained intensity is not refused — it is answered, with the reason.

**Provisional.**  The chain is stable; the ranking criterion is not.  M-10
(mode amplitudes) changes what a trial refines, M-11 (incommensurate k) adds a
branch this module abstains on today, and WP-1329's temperature series is a
discriminator none of the numbers here can be.  See the compatibility chapter.

References
----------
Shirane, G. (1959). *Acta Cryst.* **12**, 282 — what a powder average
determines of a moment direction; the degeneracies that make a class.

Schwarz, G. (1978). *Ann. Stat.* **6**, 461 — the Bayesian information
criterion the ranking is ordered by.

Bérar, J.-F. & Lelann, P. (1991). *J. Appl. Cryst.* **24**, 1 — the
serial-correlation factor f behind the effective count N/f².

Kass, R. E. & Raftery, A. E. (1995). *J. Am. Stat. Assoc.* **90**, 773 — the
evidence scale :data:`SOLVE_TIE_DELTA_BIC` is read off.

Rodríguez-Carvajal, J. (1993). *Physica B* **192**, 55 — FullProf; the
propagation-vector description of a commensurate magnetic structure.

Perez-Mato, J. M., Gallego, S. V., Tasci, E. S., Elcoro, L., de la Flor, G. &
Aroyo, M. I. (2015). *Annu. Rev. Mater. Res.* **45**, 217 — magnetic symmetry
as the refinable object, and the MAGNDATA description this module writes out.

Campbell, B. J., Stokes, H. T., Tanner, D. E. & Hatch, D. M. (2006).
*J. Appl. Cryst.* **39**, 607 — parent + irrep + order-parameter direction as
the enumeration the candidates come from.
"""

from __future__ import annotations

import fnmatch
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from fractions import Fraction
from pathlib import Path

import numpy as np

from .. import _atom_paths
from .._nearmiss import check_choice
from ..crystallography.magnetic import isotropy as _isotropy
from ..crystallography.magnetic import moments as _moments
from ..crystallography.magnetic.form_factor import (
    _no_row_error,
    assumed_lande_g,
    bare_label_error,
    has_moment_ion,
    is_bare,
    magnetic_ions,
    needs_explicit_g,
)
from ..crystallography.magnetic.isotropy import MagneticCandidate, analyse
from ..crystallography.magnetic.moments import tilted_seed, warm_seed
from ..crystallography.magnetic.scattering import check_group_is_structure_symmetry
from ..crystallography.magnetic.supercell import (
    SUPERCELL_NUCLEAR_GROUPS,
    anti_translation_residual,
    anti_translation_ties,
    magnetic_supercell,
)
from ..crystallography.symmetry import resolve_group
from ..optimize import lapack
from ..schemas.common import Diagnostic
from ..schemas.modulation import Q_GLOB
from ..schemas.plan import CLOSING_WINDOW_TOL
from ..schemas.results import require_two_theta_grid
from ..schemas.structure import (
    MOMENT_FLOOR_MU_B,
    MagneticSymmetry,
    Moment,
    Structure,
)
from .left_out import RivalDifference, rival_differences
from .staged import RefinementPlan, Stage, fixed_at_end
from .tie_carry import (
    CarriedTies,
    TieNotCarried,
    cell_can_follow,
    declared_ties,
    freed_drivers,
    on_parent_cell,
    refuse_idle_variables,
    refuse_uncarried,
    refuse_unkept,
    strain_a_tied_cell_holds,
    ties_on_child,
    with_drivers,
    with_plan_drivers,
)

#: ΔBIC below which two classes are **tied** and the workflow abstains rather
#: than ranking them.  6.0 is "strong" on the Kass & Raftery (1995) scale and
#: is the same bar ``PEAK_KEEP_COMPONENT_MIN_DELTA_BIC`` uses one subsystem
#: over: a determination that names a winner on weaker evidence than that is
#: the confident wrong singleton the indexing rule (WP-1043) exists to stop.
#: It is the *width of the tie*, quoted in the result, never a threshold a
#: caller is invited to tune down until an answer appears.  The band is Kass
#: and Raftery's; the ΔBIC it is applied to charges N/f² observations, which is
#: rietx's own count (WP-2002, B12).
SOLVE_TIE_DELTA_BIC = 6.0

#: How many candidate propagation vectors the ranked list is carried down to
#: when the excess indexes as satellites.  A list, never a singleton: the top
#: row is a hypothesis worth testing.
SOLVE_TOP_K = 3

#: How many of the ranked candidate k's (already capped by ``top_k``) get a
#: full trial refinement of their own, not merely a fallback tried when an
#: earlier one's classes all refuse to be stated as a model.  1 is the
#: behaviour before runner-up k's were fitted — only the first testable k
#: is ever fitted.  2 (the
#: default) also fits the runner-up when it is within
#: :data:`SOLVE_K_OFFSET_MARGIN_DEG` of the winner's satellite fit, because a
#: satellite match alone cannot separate two k's that index the same peaks
#: equally well — measured on Ba₂FeSbSe₅ at 1.5 K (the published
#: k = (½,0,½) pattern of Phys. Rev. B **103**, 054115, in ``tests/data``), where
#: k=(1/2,0,1/2) and k=(1/2,1/2,0) both index the same 11 peaks (worst offsets 0.100 deg and
#: 0.181 deg) and only the moment refinement's intensity can tell them apart.
SOLVE_K_TRIALS = 2

#: Named offset margin deciding which runner-up k's are "close enough" on the
#: satellite step alone to be worth a second full trial refinement.  Two
#: candidates that index the same number of satellites (``matched``) and
#: whose worst offset differs by no more than this are not separated by the
#: satellite step; the Ba₂FeSbSe₅ pair above are 0.081 deg apart, comfortably
#: inside it.
SOLVE_K_OFFSET_MARGIN_DEG = 0.5

#: ΔBIC gap below which the top two *k-vector* trials (not two candidate
#: classes of the *same* k, which is :data:`SOLVE_TIE_DELTA_BIC`) are not
#: separated by intensity either, and ``K_VECTOR_UNSEPARATED`` is reported.
#: Wider than the intra-k tie width on purpose: two different propagation
#: vectors are two different models of the data, not two descriptions of one
#: model the way a class's members are, so the bar for calling them
#: indistinguishable is a coarser one.
SOLVE_K_TIE_DELTA_BIC = 10.0

#: d limit, in Å, for M-7's powder-equivalence test.  The classes are a
#: statement about *a powder pattern to a d limit*, so the limit is a
#: parameter of the answer and is quoted in the result.
SOLVE_D_MIN = 1.5

#: Decades above :data:`~rietx.crystallography.magnetic.isotropy.AMPLITUDE_RANK_FLOOR`
#: inside which a counted singular value of ΔBIC's rank is reported (ruled on
#: #2273): the count charged is the larger one, the rank at the floor, and the
#: caveats say that a higher floor would charge fewer.  It changes no count.
SOLVE_RANK_MARGIN_DECADES = 2.0

#: Seed modulus, μ_B, for a trial refinement's moment.  A seed, not a claim:
#: WP-1327 measured that four in-plane seeds on Cr₂WO₆ reach the same answer,
#: and the direction of the seed is always **inside the candidate's own allowed
#: subspace** (:func:`~rietx.crystallography.magnetic.moments.tilted_seed`,
#: mostly along the allowed basis's first row and, since issue #390's tilt,
#: with a small nonzero component on every other row too when the basis has
#: more than one — see
#: :data:`~rietx.crystallography.magnetic.moments.SEED_TILT`), which is the one thing a seed here must not get wrong.
SOLVE_SEED_MU_B = 2.0

#: Alias of :data:`~rietx.crystallography.magnetic.moments.SEED_TILT`, kept
#: here under the name this module's own docstrings and tests already use;
#: see that constant's docstring for the mechanism and :func:`_seed`.
SOLVE_SEED_TILT = _moments.SEED_TILT

#: The stage list a trial refines under on a **constant-wavelength** pattern,
#: unless a caller supplies a plan, named by :data:`SOLVE_STAGE_NAMES`.  Moment
#: + scale + background first — the block that has to climb out of the noise
#: before anything else is allowed to move — then the fuller stage.
#:
#: **The moduli climb before the angles turn** (WP-1938 D12).  A moment's angle
#: columns scale with its modulus, and vanish at a direction the symmetry fixes,
#: where only the curvature Gauss-Newton drops determines the angle.  LM scales
#: each column to unit norm, so such an angle takes the largest step, and λ
#: grows until every parameter crawls.  Measured on the two-site Pnma set of
#: ``tests/test_pair_diagnostic_class.py`` (macOS arm64): a site released at
#: 0.1 μ_B stopped at χ² 454 660 under λ ≈ 1e8, reporting ``converged``, where
#: TRF reached 2555.8.  Freed modulus-only first, the same start reached
#: 2556.06 under LM.
#:
#: **The widths are the instrument's alone.**  The stage frees U and X and not
#: the specimen's ``gauss_strain`` and ``lor_size``, which share their angular
#: shapes, so a pattern sees only each pair's sum.  Freed together they are
#: what WP-2002's width twin hold holds U and X against, leaving the ranking's
#: widths on the instrument the caller handed in plus a specimen term floored
#: at 0; freed alone, the instrument carries the whole width.  GSAS-II leaves
#: its sample size and microstrain flags off by default (``docs/practice.md``),
#: so its fits read their widths this way too.  A calibrated instrument is
#: moved off its calibration here; whether that changes a ranking is
#: unmeasured (the generality judge, WP-2002 9th session).
#:
#: **Coordinates are deliberately absent.**  Freeing them lets each candidate's
#: *nuclear* model absorb a different amount of the magnetic intensity, which
#: is precisely the confound a ranking must not have; and for a supercell
#: statement the child asymmetric unit is larger than the parent's, so its
#: coordinates are the parameters the magnetic-supercell rung (WP-1327)
#: measured as the unstable ones.
SOLVE_STAGE_PATHS: tuple[tuple[str, ...], ...] = (
    ("phases.*.atoms.*.moment.dof0", "phases.*.scale",
     "instrument.background.c*"),
    ("phases.*.atoms.*.moment.dof*", "phases.*.scale",
     "instrument.background.c*"),
    ("phases.*.atoms.*.moment.dof*", "phases.*.scale",
     "instrument.background.c*", "phases.*.cell.*", "instrument.zero_shift",
     "phases.*.atoms.*.biso", "instrument.profile.u", "instrument.profile.x"),
)

#: The names of :data:`SOLVE_STAGE_PATHS`' stages, in order.
SOLVE_STAGE_NAMES: tuple[str, ...] = ("moduli", "moment", "all")

#: Fraction of a site's own seed that an *absent* moment is restored at when a
#: one-site start releases the rest.  Small enough that the released amplitudes
#: start near the submodel the leg converged to, non-zero because |F_m|² ∝ m²
#: makes an exactly-zero moment a dead column (WP-1327).  The value is the one
#: the Ba₆Co₆ measurement used (the GSAS-II Magnetic-III tutorial pattern,
#: not vendored).
SOLVE_RELEASE_FRACTION = 0.05

#: How many **combined esds** some site's |m| must differ by for two starts of
#: one candidate to have ended in different minima rather than in one minimum
#: reached twice (:func:`_same_minimum`): |m_a − m_b| > this × √(σ_a² + σ_b²)
#: on some site, each start's esd read at the ranking's windows.  It equals
#: :data:`~rietx.report.schemas.MOMENT_SUPPORT_SIGMA`, the multiple a modulus
#: already needs over its own esd to read as supported, applied to a
#: difference: two starts count apart when their moduli differ by more than
#: their own stated precision.  An esd multiple, not a value placed where one
#: family's fits landed.  Written out rather than imported, because
#: ``report.schemas`` imports from this package at module level; a test holds
#: the two equal, so a change to one fails CI until both move, and patching one
#: at run time does not move the other.
#:
#: Moduli and not Rwp, because two minima of one model can sit at one Rwp: on
#: the two-site Pnma set (Mn1 4b and Mn2 4a related by c/2, 3.5 and 0.7 μ_B,
#: issue #1424; 24 noise draws) the swapped assignment's Rwp differs from the
#: truth's by 1.0e-4 relative (median) and one minimum's own stopped starts by
#: 1.1e-4, so the Rwp test that stood here until 1.x (1e-4, never measured)
#: miscounted the solve's three starts on 15 of 24 draws.  Per site and in
#: esds, not as a fraction of the largest |m|: on a four-site Pnma set whose
#: weak pair (0.6 and 0.3 μ_B beside 3.5) swaps under an exact c/2 symmetry, the
#: two weak orderings sit 0.052-0.089 of the largest |m| apart, overlapping the
#: 0.058 that one group's starts spread by on the two-site set (a wrong class
#: answering about 0.13 μ_B), so no fraction of the largest |m| separates both
#: families; they sit 3.7-14
#: combined esds apart, and the fraction this replaced (0.1) counted them as
#: one minimum on 12 of 12 draws.  A site without a finite esd at either start agrees
#: only when both read at or below
#: :data:`~rietx.schemas.structure.MOMENT_FLOOR_MU_B`.  Measured on synthetic
#: k = 0 neutron P n m a sets of two and four magnetic sites only.
SOLVE_MINIMUM_MODULUS_SIGMA = 3.0

#: How many times :func:`_fit` continues a fit that stopped on its iteration
#: budget (``max_iter``), each continuation from where the last one stopped,
#: with everything the plan freed by its end and the last stage's budget and
#: tolerance.  A runaway guard, never a timer: it bounds a fit that is not
#: going anywhere, and a fit still short after it is listed and not ranked
#: (:attr:`MagneticTrial.fit_status`).  **Measured** on Cr₂WO₆ at 150 K (the
#: tree's tutorial data, review of #592), where the default stages stop every
#: fit on TRF's 400 evaluations: the nuclear reference needed 5
#: continuations and the two refined classes 3 and 7, and the budget stops had
#: left the reference 27.6 χ² and one class 18.2 χ² above their minima.
SOLVE_MAX_CONTINUATIONS = 10

_MOMENT_GLOB = "moment.dof"


# ---------------------------------------------------------------------------
# the answer
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class MomentRow:
    """One site's refined moment inside one trial.

    ``esd`` is the esd of the *modulus* DOF, which is where WP-1327 puts a
    moment's uncertainty and the only place it exists — the three components are
    written back from the DOFs and carry no ``stderr``.  It is
    Bérar-Lelann-inflated like every other esd this package quotes.

    The row is a projection of :class:`~rietx.report.schemas.MomentEvidence`,
    whose comments give the reasoning.

    Attributes
    ----------
    label
        The atom's label in the trial's own phase. At k ≠ 0 that phase is a larger
        cell, so one atom of the nuclear phase can have several rows.
    ion
        The ion whose magnetic form factor was used, such as ``"Mn3+"``.
    magnitude
        The size of the moment, in μ_B.
    esd
        The esd of ``magnitude``, in μ_B. ``None`` where the size was not refined, or
        the data do not determine it.
    crystalaxis
        The components of the moment along the a, b and c axes, in μ_B. They have no
        esds.
    supported
        Whether the data support a moment here: it is above 0.001 μ_B and more than 3
        times its esd. On a row with ``cosited_with`` it speaks for the position, and
        is read on ``cosited_delta_chi2_zero``. ``None`` where nothing was tested,
        which is not a measured absence: there is no esd, or no usable refit with the
        position's moment at zero. Each row of a pair in ``paired_with`` can fail
        alone, so read ``pair_supported`` there.
    unmeasured_directions
        The angles of the moment that the powder average does not determine,
        ``polar`` or ``azimuth``. They were held, so the direction in ``crystalaxis``
        is one of many that fit equally well. Empty where no angle was held.
    paired_with
        The path of another site's moment that the powder cannot separate from this
        one. It measures only the two together. Empty for an ordinary site.
    paired_magnitude, paired_magnitude_esd
        The root of the summed squares of the two moments, which the powder does
        measure, and its esd, in μ_B. ``None`` without such a pair.
    cosited_with
        The paths of the moments of the other atoms on the same position. The powder
        measures the moment of the position and not of each atom. Empty for an atom
        alone on its position.
    cosited_magnitude
        The size of the position's moment, in μ_B: the sum of the atoms' moments, each
        times its occupancy. ``None`` for an atom alone on its position.
    cosited_magnitude_esd
        Its esd, in μ_B. ``None`` for an atom alone on its position, and where the
        moment of one of the atoms was not refined or the data do not determine the
        sum.
    cosited_esd_excludes
        The paths of the moment angles that ``cosited_magnitude_esd`` leaves out,
        because symmetry fixes the direction they sit on. Empty where none was, and
        without that esd.
    cosited_delta_chi2_zero
        How far χ² rises when the position's moment is held at zero and the rest is
        refined again, in units of the fit's reduced χ² times the squared
        Bérar-Lelann factor. The position is supported above 9. Negative where that
        refit found a lower χ² than the fit. ``None`` for an atom alone on its
        position, and where no such refit gave a number.
    """

    label: str
    ion: str
    magnitude: float
    esd: float | None
    crystalaxis: tuple[float, float, float]
    #: WP-1327's null test, as the report wrote it (``MomentEvidence.supported``)
    supported: bool | None
    unmeasured_directions: tuple[str, ...] = ()
    #: ``MOMENT_PAIR_DEGENERATE``
    paired_with: tuple[str, ...] = ()
    #: the esd is from the fit's own covariance
    paired_magnitude: float | None = None
    paired_magnitude_esd: float | None = None
    #: issue #1692, as the three fields below
    cosited_with: tuple[str, ...] = ()
    cosited_magnitude: float | None = None
    cosited_magnitude_esd: float | None = None
    cosited_esd_excludes: tuple[str, ...] = ()
    cosited_delta_chi2_zero: float | None = None

    @property
    def sigma(self) -> float | None:
        """|m| in units of its own esd — WP-1327 D4's ratio, or None."""
        if self.esd is None or self.esd <= 0.0:
            return None
        return abs(self.magnitude) / self.esd

    @property
    def pair_supported(self) -> bool | None:
        """Whether this row's degenerate pair survives WP-1327's null test *as a pair*.

        A powder-degenerate pair (:attr:`paired_with`) has each modulus
        undetermined on its own — the two ride a flat direction |ρ| → 1, so
        each row's esd is the length of that valley and :attr:`supported`
        fails however large the moment is — while the quadrature sum the
        powder does measure can be many esds clear of zero.  Measured on a
        two-site entry of issue #458's MAGNDATA sweep: each modulus at 0.4× its own esd
        ("unsupported"), their quadrature sum at 63× its esd (re-measured with
        ρ and both σ's read from the answer stage's covariance, as
        :func:`_moment_correlations` now does: unchanged, and 63–82× across
        the seeds and re-fit rounds where the pair folds), and the solve
        said "nothing to solve" because the gate read the rows (with the
        coordinates also free, the published group lost the same way to a
        class whose ΔBIC was 7× lower — see :func:`_moment_correlations`).  The
        same test as the row's (above the floor and more than
        ``MOMENT_SUPPORT_SIGMA`` of its own esd), applied to the number that
        is measured, through the row's own authority
        (:func:`~rietx.report.magnetic.moment_supported`); False for an
        ordinary row, and ``None`` for a pair whose sum or its esd is absent
        or NaN, since nothing tested it.
        """
        from ..report.magnetic import moment_supported

        if not self.paired_with:
            return False
        if self.paired_magnitude is None:
            return None
        return moment_supported(self.paired_magnitude, self.paired_magnitude_esd)


@dataclass(frozen=True)
class MomentMinimum:
    """One place the moment stage's starts stopped (issue #1424).

    A class with several magnetic sites is refined from several starts
    (:func:`_starts`), and they need not end in one place.  Two minima of one
    model are told apart by **where the moments are** — every site's |m| —
    and not by their Rwp, which two minima can share: when two sites are
    related by a translation that leaves |F_m|² invariant at equal Biso, the
    pattern measures m₁ + m₂ and m₁ − m₂ and swapping the two moduli moves the
    fit by about one χ² unit, either way (:data:`SOLVE_MINIMUM_MODULUS_SIGMA`).

    Every minimum of a trial is the same model with the same free count, so two
    minima's ΔBIC is N_eff·ln(χ²_b/χ²_a)
    (:func:`rietx.report.layer2.delta_bic`), at the N/f² of the class's own
    lowest minimum where ``MOMENT_MINIMA_TIED`` reads it.  The raw difference
    of their ``chi2`` is about χ²_red·f² times that, and is not a ΔBIC.

    Two minima that differ only in the moments' *directions* or relative
    signs, at the same moduli, are one entry here: a direction the powder
    does not determine wanders between starts, so counting by it would split
    one minimum into as many as there were starts.

    Attributes
    ----------
    starts
        The names of the starts that stopped here, lowest χ² first. ``flat`` gave
        every moment the same size. ``Mn1 only, then released`` fitted that site's
        moment first and then all of them.
    chi2
        The weighted sum of squared residuals of the best of them, not divided by
        anything. It is of the fit that was ranked, and not of the winner's closing
        stage. A lower one fits better.
    moduli
        The size of each site's moment at the best of them, in μ_B, as pairs of the
        atom's label and the size.
    esds
        The esds of those sizes, in μ_B, as pairs in the same order. The esd is
        ``None`` where the fit gave none.
    start_chi2
        ``chi2`` for every start in ``starts``, in the same order.
    """

    starts: tuple[str, ...]
    chi2: float
    moduli: tuple[tuple[str, float], ...]
    esds: tuple[tuple[str, float | None], ...]
    start_chi2: tuple[float, ...]


@dataclass(frozen=True)
class MagneticTrial:
    """One powder-equivalence class, refined once, with what the data said.

    ``members`` names every candidate in the class — the models this pattern,
    to :attr:`MagneticSolution.d_min`, **cannot separate**.  They are not
    alternatives that were rejected; they are one answer with several
    descriptions, and a report that prints only the representative has hidden
    the ambiguity rather than measured it.

    ``status`` is ``"refined"`` or ``"refused"``; a refusal carries its own
    message in ``refusal`` and is listed rather than dropped, because "this
    candidate's magnetic orbit cannot cover the nuclear one" is information
    about the candidate set and not a failure of the run.

    The winner's ``rwp``, ``gof``, ``r_magnetic``, ``moments``, ``held``,
    ``anti_translation_drift`` and ``fit_status`` are those of a closing stage run
    after the ranking (:func:`_close`), unless the caller passed a plan or that
    stage failed.  Everything else, and every other trial, is the ranked fit's.

    Attributes
    ----------
    class_index
        The number of the class among those of its propagation vector, from 0. The
        other fields and the messages name the class by it.
    representative
        The irrep and the direction of the model that was fitted, such as ``S2(a)``.
        It is the model of the class with the fewest free amplitudes.
    members
        Every model of the class, the one fitted first. Each is the number of its
        magnetic space group and its irrep and direction, with ``@`` and the site
        where several sites carry a moment. A group that several sites allow is
        listed once for each of them, and is one model. Different models here are
        ones that this powder pattern cannot tell apart.
    site
        The label of the atom whose symmetry the fitted model was derived from. The
        other magnetic sites carry the moments its magnetic group allows them.
    irrep, direction
        The labels rietx gives the irrep and the direction of its order parameter,
        such as ``S2`` and ``(a)``.
    bns_number
        The magnetic space group in the BNS setting, such as ``62.448``.
        ``unidentified`` where spglib did not recognise it.
    uni_number, msg_type
        The group's UNI number, from 1 to 1651, and its type, from 1 to 4. ``None``
        where it was not recognised.
    free_amplitudes
        How many amplitudes symmetry leaves free on ``site``, before any data are
        read. ``n_moment_parameters`` counts those of the whole model.
    determinable_amplitudes
        How many of them a powder pattern down to ``MagneticSolution.d_min`` can
        determine. ``None`` on a refused trial.
    status
        ``refined`` where the class was fitted, ``refused`` where it could not be.
    refusal
        Why it could not, as a sentence. ``None`` on a refined trial.
    rwp, gof
        The Rwp, as a fraction, and the goodness of fit of the trial. Nothing is
        ranked by them. The winner's come from a last stage run after the ranking, as
        do its ``r_magnetic``, ``moments`` and ``held``, unless the caller passed a
        plan. ``None`` on a refused trial.
    delta_bic
        How much better the trial is than the nuclear reference, as a difference in
        BIC that charges each moment parameter. Positive favours the moments, and the
        ranking goes by it. ``None`` on a refused trial, and where either χ² is not
        positive.
    r_magnetic
        How much of the intensity the nuclear model leaves out this trial leaves out
        too. It is a profile R over the channels at peaks that no nuclear line
        explains: 0 where the trial explains all of it, and 1 or more where it
        explains none. ``None`` on a refused trial, and where there is no such channel
        or no intensity above the background in them.
    n_moment_parameters
        How many moment parameters ``delta_bic`` charges: those that change the
        pattern independently, counted over all the sites before the fit. One that a
        stage held is counted, and one that the caller's plan never frees is not.
        ``None`` on a refused trial.
    n_free_parameters
        How many parameters of every kind the trial refined. ``None`` on a refused
        trial.
    moments
        The moment on each magnetic site. Empty on a refused trial.
    held
        The paths of the parameters that the last stage held because the data do not
        determine them. Empty also on a refused trial.
    anti_translation_drift
        How far the fitted moments are from the magnetic symmetry the trial states, as
        the largest difference in a component, in μ_B. 0 where they keep it. ``None``
        at k = 0, where the symmetry is imposed, and on a refused trial.
    n_starts
        How many sets of starting moments the trial was fitted from: one for a single
        magnetic site, otherwise one more than the number of sites. ``None`` on a
        refused trial.
    n_minima
        At how many places those fits stopped. Two are different where the size of
        some moment differs by more than 3 of their combined esds, or has no esd to
        judge by. More than one means that a single start could have given another
        answer. One says only that the starts agreed. ``None`` on a refused trial.
    minima
        Each of those places, lowest χ² first. The trial's own numbers follow from
        the first. ``None`` on a refused trial.
    start
        The name of the start that gave the lowest χ², as in ``MomentMinimum.starts``.
        ``None`` on a refused trial.
    fit_status
        ``converged``, ``max_iter`` or ``diverged``, as a fit's own status. A trial
        whose ranked fit did not converge is listed and cannot win. The winner's
        status is that of the last stage run after the ranking, as its ``rwp`` is. So
        a winner can read ``max_iter``, and ``MagneticSolution.caveats`` then says so.
        ``None`` on a refused trial.
    reference_status
        The same for the nuclear reference that ``delta_bic`` compares with. A
        reference that did not converge makes the trial look too good, so the trial
        cannot win either. ``None`` on a refused trial.
    from_leader
        How far the calculated pattern is from the leading class's, in the channels
        the fit left out and in those it used. ``None`` on the leading class and on a
        refused trial. ``None`` on every trial where no channel was left out, no class
        could lead, or the comparison failed, which ``MagneticSolution.caveats`` says.
    """

    class_index: int
    representative: str
    members: tuple[str, ...]
    site: str
    irrep: str
    direction: str
    bns_number: str
    uni_number: int | None
    msg_type: int | None
    #: not the model's parameter count — that is :attr:`n_moment_parameters`,
    #: which is what orders a tie
    free_amplitudes: int
    #: ``None`` is not the same as "determines none"
    determinable_amplitudes: int | None
    status: str
    refusal: str | None = None
    rwp: float | None = None
    gof: float | None = None
    delta_bic: float | None = None
    r_magnetic: float | None = None
    #: :func:`_free_row_rank`, ruled on #2273
    n_moment_parameters: int | None = None
    n_free_parameters: int | None = None
    moments: tuple[MomentRow, ...] = ()
    held: tuple[str, ...] = ()
    anti_translation_drift: float | None = None
    #: :func:`_starts`
    n_starts: int | None = None
    #: two counted apart when some site's |m| differs by more than
    #: :data:`SOLVE_MINIMUM_MODULUS_SIGMA` combined esds, a site without an esd
    #: counting apart unless both starts removed its moment
    n_minima: int | None = None
    #: so two assignments of the moduli the pattern cannot tell apart are both
    #: on the record, not only the one a start happened to reach first (issue
    #: #1424).  Two entries can still be two stops of one assignment, and that
    #: is not tested: ``MOMENT_MINIMA_TIED`` in
    #: :attr:`MagneticSolution.diagnostics` gives the range the entries within
    #: the tie width span, for a class the solve leaves in play (:func:`_in_play`)
    minima: tuple["MomentMinimum", ...] | None = None
    start: str | None = None
    #: A fit that stops on its iteration budget is continued from where it
    #: stopped, up to :data:`SOLVE_MAX_CONTINUATIONS` times (:func:`_fit`); one
    #: still not converged after that is **not eligible**
    #: (:func:`_eligible_trials`), because its ΔBIC is the budget's and not the
    #: data's
    fit_status: str | None = None
    #: after the same continuations.  A reference stopped short has a χ² too
    #: high and inflates the ΔBIC of every trial measured against it by the same
    #: amount, in the direction that turns "nothing to solve" into "solved"
    #: (:func:`_converged`)
    reference_status: str | None = None
    #: issue #2542.  Ranks nothing; a small number does not show that a cut was
    #: harmless (:class:`~rietx.strategy.left_out.RivalDifference`)
    from_leader: RivalDifference | None = None
    _structure: Structure | None = field(default=None, repr=False, compare=False)
    #: which of ``_structure``'s phases is the magnetic one: its index in the
    #: nuclear model, whose other phases every trial carries (#2485)
    _phase_index: int = field(default=0, repr=False, compare=False)
    _result: object | None = field(default=None, repr=False, compare=False)
    #: the winning start's refinement and the plan it ran, which
    #: :func:`_close` continues from
    _refinement: object | None = field(default=None, repr=False, compare=False)
    _plan: RefinementPlan | None = field(default=None, repr=False, compare=False)
    #: the class's model as it was stated, before any fit: its cell is the
    #: parent's exactly, which is what tells one line position from another
    #: between classes in different cells (:mod:`rietx.strategy.left_out`)
    _stated: Structure | None = field(default=None, repr=False, compare=False)

    @property
    def supported(self) -> bool:
        """Whether any site's moment — or any degenerate pair's quadrature sum
        (:attr:`MomentRow.pair_supported`) — survived WP-1327's null test.  On
        a mixed-occupancy position a row's :attr:`MomentRow.supported` is
        already the position's verdict (issue #1692), never its own
        modulus's.  A row not tested (``None``) supports nothing here: a trial
        whose only position was withheld is not eligible, and :func:`_rank`
        says it was not tested rather than unsupported."""
        return any(m.supported is True or m.pair_supported for m in self.moments)

    @property
    def label(self) -> str:
        """What the table prints in the class column."""
        return f"{self.bns_number} {self.representative}"

    @property
    def stopped_short(self) -> str | None:
        """What stopped short of a minimum, in words, or ``None``.

        Either this trial's own fit or the nuclear reference its ΔBIC is
        measured against (:attr:`reference_status`): both are the budget's
        answer and not the data's.
        """
        if self.fit_status not in (None, "converged"):
            return f"the fit stopped at {self.fit_status!r}"
        if self.reference_status not in (None, "converged"):
            return (f"its nuclear reference stopped at "
                    f"{self.reference_status!r}")
        return None


@dataclass(frozen=True)
class KTrialSummary:
    """One propagation vector's own trial refinement (:data:`SOLVE_K_TRIALS`).

    ``MagneticSolution.trials`` is the *winning* k's classes only — this is
    the one row per k actually carried into a refinement, win or not, so a
    reader can see what the runner-up k reached without re-running it.
    ``matched``/``worst_offset_deg`` are the satellite step's own numbers for
    this k (``None`` when the k was not scored by it — a given ``k=`` or the
    forbidden-lattice-point route).  ``best_delta_bic`` is the best eligible
    class's ΔBIC (:func:`_rank`'s own eligibility: refined and converged, a
    supported moment, ΔBIC > 0), or ``None`` if this k reached no eligible class.
    """

    k: tuple[str, str, str]
    matched: int | None
    worst_offset_deg: float | None
    best_delta_bic: float | None
    n_refined: int


@dataclass(frozen=True)
class SubgroupAudit:
    """One maximal magnetic subgroup of the winner, refit and compared.

    Issue #390's descent audit: after :func:`_rank` picks a winner, it
    looks one step down its own group-subgroup lattice — among the classes
    already enumerated *at the winner's own k*, whichever have a magnetic
    group that is a genuine operator-list subgroup of the winner's, keeping
    only the maximal ones (:func:`_maximal_subgroups`) — and refits each from
    the winner's own converged solution plus a symmetry-breaking perturbation
    on the newly-freed DOFs (:func:`~rietx.crystallography.magnetic.moments.
    warm_seed`), never from zero (the same stationary-point reason
    :data:`~rietx.crystallography.magnetic.moments.SEED_TILT` exists for).

    ``delta_bic_over_winner`` is :func:`~rietx.report.layer2.delta_bic` with
    the **winner** as the restricted model, so a positive number favours the
    subgroup; ``None`` when the subgroup refused (``status="refused"``,
    ``refusal`` says why) rather than being ranked and losing, and where
    either χ² is not positive.
    """

    bns_number: str
    label: str
    #: the subgroup's charged moment count, counted as
    #: :attr:`MagneticTrial.n_moment_parameters` is; ``None`` on a refused row
    n_moment_parameters: int | None
    delta_bic_over_winner: float | None
    status: str
    refusal: str | None = None


@dataclass(frozen=True)
class MagneticSolution:
    """The ranked list, the criterion, and the verdict or the abstention.

    "nothing to solve" is an answer about the specimen, not a failure of the run —
    it is the shape the 150 K arm of a two-temperature acceptance takes.

    ``__str__`` prints the classic table.  Its ``free`` and ``det`` are the
    representative site's amplitudes and how many of them the powder
    determines there (:attr:`MagneticTrial.free_amplitudes`,
    :attr:`MagneticTrial.determinable_amplitudes`); ``k`` is what the ΔBIC
    charges, the whole model over every site
    (:attr:`MagneticTrial.n_moment_parameters`), ``-`` on a refused class.
    Nothing is written to disk unless :meth:`write_magcifs` is called or
    ``cif_dir=`` was passed.

    Attributes
    ----------
    verdict
        ``solved`` where one class is ahead of every other by more than
        ``tie_width``. ``nothing to solve`` where no leftover peak calls for a
        magnetic model, or no trial has a supported moment and a better BIC than the
        nuclear model. ``abstained`` where no answer could be given: classes are
        tied, no propagation vector or model could be tested, no moment could be
        tested, or a fit that could have won did not converge.
    reason
        Why that verdict, as a sentence. It names the classes that are tied.
    criterion
        The rule the classes are ranked by, in words. It is the same on every run.
    phase
        The name of the nuclear phase that carries the moments.
    space_group
        Its space group, as the nuclear phase states it.
    k
        The propagation vector of ``trials``, as three fractions of the reciprocal
        cell such as ``("0", "0", "1/2")``. ``None`` where the run stopped before any
        class was tried.
    k_route
        How the propagation vector was found. ``given by the caller``, ``satellite
        ranking`` from the leftover peaks, or ``forbidden lattice points`` where they
        sit at absences of the space group, which is read as k = 0. Where none was
        found, ``nothing to solve``, ``no candidate k`` or ``no satellite arm``.
    k_reason
        Why that vector, or why none, as a sentence. ``reason`` explains the verdict.
    k_candidates
        The best propagation vectors of the ranking, up to ``top_k`` of them. Each is
        the vector as text, how many leftover peaks it accounts for, and how many
        magnetic lines it puts in the range. Empty where ``k`` was given, and where
        there was nothing to rank.
    sites
        The labels of the atoms that were given a moment.
    n_residual_peaks
        How many peaks the data show above the nuclear fit, by more than 5 times their
        σ. This and the next three are also 0 where ``k`` was given and where
        ``k_route`` is ``no satellite arm``, since nothing was then counted.
    n_on_nuclear_lines
        How many of them sit on a calculated line. A nuclear misfit and a k = 0
        structure both do this.
    n_on_forbidden_lattice_points
        How many of them sit where the space group forbids a line.
    n_unexplained
        How many of them do neither. Only these need a propagation vector.
    trials
        One trial for each class of models at ``k``. Those that can win come first,
        best ``delta_bic`` first, except that tied classes lead with the fewest moment
        parameters first. The others follow, the refused ones last. Empty where the
        run stopped before any class was tried.
    tied
        The ``class_index`` of every class within ``tie_width`` of the best, the best
        included, in the order of ``trials``. One entry where the verdict is
        ``solved``. Empty where no class could win, or where a fit that did not
        converge stops the ranking.
    tie_width
        The difference in BIC within which two classes count as tied, as the call set
        it.
    d_min
        The smallest d-spacing, in Å, at which the models were compared to sort them
        into classes, as the call set it.
    nuclear_rwp, nuclear_gof
        The Rwp, as a fraction, and the goodness of fit of the nuclear reference that
        the leading class is compared with. Where the run stopped before any class was
        tried, those of the nuclear fit passed in. ``None`` where no reference could
        be fitted.
    nuclear_r_magnetic
        The same R as ``MagneticTrial.r_magnetic`` for that nuclear fit, to compare the
        trials with. It is near 1 where the nuclear model explains none of the
        leftover intensity. ``None`` where there is no such channel or intensity, or
        no reference.
    n_magnetic_channels
        How many channels those R values are read over.
    caveats
        What else to know about the run, as sentences.
    k_trials
        One row for each propagation vector whose classes were tried, best first. Empty
        where the run stopped before any class was tried.
    diagnostics
        What was noticed, as messages with a code.
    subgroup_audit
        The largest subgroups of the winner's magnetic group among the classes, each
        fitted again from the winner's answer. Empty where the verdict is not
        ``solved``, at k ≠ 0, and where no class is such a subgroup.
    subgroup_note
        What that found, or why it was not done, as a sentence. Empty where the
        verdict is not ``solved``.
    """

    verdict: str
    reason: str
    criterion: str
    phase: str
    space_group: str
    k: tuple[str, str, str] | None
    k_route: str
    #: Separate from ``reason``: a solved determination still has to
    #: be able to say how its propagation vector was arrived at, and folding the
    #: two into one string loses whichever the last writer did not need.
    k_reason: str
    k_candidates: tuple[tuple[str, int, int], ...]
    sites: tuple[str, ...]
    n_residual_peaks: int
    n_on_nuclear_lines: int
    n_on_forbidden_lattice_points: int
    n_unexplained: int
    trials: tuple[MagneticTrial, ...]
    tied: tuple[int, ...]
    tie_width: float
    d_min: float
    nuclear_rwp: float | None
    nuclear_gof: float | None
    nuclear_r_magnetic: float | None
    n_magnetic_channels: int
    caveats: tuple[str, ...] = ()
    #: :func:`_score_k_trials`'s order.  Length 1 whenever only one k was
    #: testable, or the runner-up fell outside
    #: :data:`SOLVE_K_OFFSET_MARGIN_DEG` or the call's ``k_trials`` was 1.
    k_trials: tuple[KTrialSummary, ...] = ()
    #: separate from :attr:`caveats`, which stays plain sentences, because a
    #: caller filtering by code should not have to parse one.
    diagnostics: tuple[Diagnostic, ...] = ()
    #: issue #390's descent audit (:class:`SubgroupAudit`)
    subgroup_audit: tuple[SubgroupAudit, ...] = ()
    subgroup_note: str = ""
    #: the instrument the trials were refined with; the magCIF writer's only
    #: use for it, and never part of the answer
    _instrument: object | None = field(default=None, repr=False, compare=False)

    @property
    def best(self) -> MagneticTrial | None:
        """The winning class, or ``None`` — an abstention has no winner."""
        return self.trials[0] if self.verdict == "solved" and self.trials else None

    @property
    def margin(self) -> float | None:
        """The winner's ΔBIC over the best *other eligible* class, or ``None``.

        ``None`` when there is no winner (an abstention) or no second
        eligible class to compare against.  The winner is ``trials[0]``, the
        top-ΔBIC class, so the margin is positive and above
        :attr:`tie_width`.

        **Why this exists** (issue #390, measured on two entries of its
        MAGNDATA sweep): a caller diffing
        ``trials[0].delta_bic - trials[1].delta_bic`` naively is comparing
        the winner to whichever class :func:`_rank` printed *second*, and
        that is only the true runner-up when it is itself eligible.
        :attr:`MagneticSolution.trials` is ``eligible`` (sorted best first)
        **then** ``rest`` — every refused, unsupported or non-improving
        class, each sorted by its own raw ΔBIC — so whenever the winner has
        no eligible rival, ``trials[1]`` is drawn from ``rest`` and can carry
        a ΔBIC *higher* than the winner's: an unsupported model's fit can
        happen to reach a lower χ² by chance (WP-1327's null test judges
        each moment, not the model's ΔBIC), and BIC alone does not know that
        the null test disqualified it.  Diffing against it produces a
        negative number that reads as a ranking failure; it is a reporting
        artifact of picking the wrong rival, not a defect in :func:`_rank`,
        which never considered that class a competitor in the first place.
        """
        if self.verdict != "solved" or not self.trials:
            return None
        winner = self.trials[0]
        others = [t.delta_bic for t in _eligible_trials(self.trials)
                  if t is not winner]
        if not others:
            return None
        return winner.delta_bic - max(others)

    def __str__(self) -> str:
        head = [
            f"solve_magnetic — {self.phase} ({self.space_group})",
            f"  k           : {'—' if self.k is None else '(' + ', '.join(self.k) + ')'}"
            f"   [{self.k_route}]",
            f"  because     : {self.k_reason}",
            f"  residual    : {self.n_residual_peaks} peaks — "
            f"{self.n_on_nuclear_lines} on a nuclear line, "
            f"{self.n_on_forbidden_lattice_points} on a forbidden lattice point, "
            f"{self.n_unexplained} unexplained",
            f"  criterion   : {self.criterion}",
            f"  verdict     : {self.verdict.upper()} — {self.reason}",
        ]
        if not self.trials:
            return "\n".join(head)
        cols = ("class", "BNS", "irrep/dir", "site", "free", "det", "k",
                "Rwp", "GoF", "dBIC", "R_mag", "|m| (mu_B)", "held")
        widths = (5, 10, 14, 6, 4, 3, 3, 8, 6, 10, 6, 20, 10)
        rows = ["", "  ".join(c.ljust(w) for c, w in zip(cols, widths))]
        ties = [d for d in self.diagnostics if d.code == "MOMENT_MINIMA_TIED"]
        for trial in self.trials:
            if trial.status != "refined":
                rows.append("  ".join(str(v).ljust(w) for v, w in zip(
                    (trial.class_index, trial.bns_number,
                     f"{trial.irrep}{trial.direction}", trial.site,
                     trial.free_amplitudes, trial.determinable_amplitudes,
                     "-", "refused", "-", "-", "-",
                     (trial.refusal or "")[:20], "-"), widths)))
                continue
            best = max(trial.moments, key=lambda m: abs(m.magnitude),
                       default=None)
            moment = "-" if best is None else (
                f"{abs(best.magnitude):.3f} ± "
                + ("-" if best.esd is None else f"{best.esd:.3f}")
                + ("" if best.supported else
                   " (not tested)" if best.supported is None
                   else " (unsupported)")
                + (" (not unique)" if self._tied_site(trial, best.label, ties) else ""))
            rows.append("  ".join(str(v).ljust(w) for v, w in zip(
                (trial.class_index, trial.bns_number,
                 f"{trial.irrep}{trial.direction}", trial.site,
                 trial.free_amplitudes, trial.determinable_amplitudes,
                 trial.n_moment_parameters,
                 f"{trial.rwp:.5f}", f"{trial.gof:.3f}",
                 f"{trial.delta_bic:.1f}" if trial.delta_bic is not None else "-",
                 f"{trial.r_magnetic:.3f}" if trial.r_magnetic is not None else "-",
                 moment, str(len(trial.held)) + " dof"), widths)))
        rows.append("")
        for trial in self.trials:
            if trial.status == "refined" and not _converged(trial):
                rows.append(f"  class {trial.class_index}: "
                            f"{trial.stopped_short}, not 'converged', so it is "
                            f"listed and not ranked")
        for trial in self.trials:
            if len(trial.members) > 1:
                rows.append(f"  class {trial.class_index}: the powder cannot "
                            f"separate {', '.join(trial.members)}")
        for trial in self.trials:
            for m in trial.moments:
                if m.unmeasured_directions:
                    rows.append(
                        f"  class {trial.class_index}, {m.label}: the powder "
                        f"average does not determine "
                        f"{', '.join(m.unmeasured_directions)}")
        apart = [t for t in self.trials if t.from_leader is not None]
        if apart:
            first = apart[0].from_leader
            rows.append(
                f"  {first.n_left_out} channels were left out of the fit. "
                f"Calculated intensity without background against class "
                f"{first.leader}'s, sum of (difference/sigma)^2:")
            for trial in apart:
                d = trial.from_leader
                line = (f"    class {trial.class_index}: {d.left_out:.4g} in the "
                        f"channels left out, {d.fitted:.4g} in the fitted")
                if d.reflections:
                    line += "; largest left out: " + ", ".join(
                        f"({' '.join(str(h) for h in r.hkl)})"
                        + (f" of class {r.cell_of}'s cell"
                           if r.cell_of != d.leader else "")
                        + (f", emission line {r.line}," if r.line else "")
                        + (f" of phase {r.phase}" if r.phase != self.phase else "")
                        + f" at {r.two_theta:.2f} deg ({r.left_out:.4g})"
                        for r in d.reflections[:3])
                rows.append(line)
        if self.nuclear_rwp is not None:
            line = f"  nuclear reference: Rwp {self.nuclear_rwp:.5f}"
            if self.nuclear_r_magnetic is not None:
                line += (f", R_mag {self.nuclear_r_magnetic:.3f} over "
                         f"{self.n_magnetic_channels} channels")
            rows.append(line)
        if len(self.tied) > 1:
            rows.append("")
            rows.append("  descent among the tied classes (operator-list "
                       "containment, not the DOF-count proxy):")
            rows.extend(f"  {line}" for line in _tie_lattice_lines(
                self.trials, self.tied))
        if self.subgroup_note:
            rows.append(f"  subgroup descent: {self.subgroup_note}")
        rows.extend(f"  ! {d.message}" for d in ties)
        for note in self.caveats:
            rows.append(f"  ! {note}")
        return "\n".join(head + rows)

    def _tied_site(self, trial, label: str, ties) -> bool:
        """Whether ``label``'s modulus in ``trial`` is one a
        ``MOMENT_MINIMA_TIED`` of ``ties`` leaves open."""
        if trial._structure is None:
            return False
        ip = trial._phase_index
        atoms = trial._structure.phases[ip].atoms
        paths = {f"{_atom_paths.base(ip, atoms, j)}.moment.dof0"
                 for j, a in enumerate(atoms) if a.label == label}
        return any(paths & set(d.where) and d.message.startswith(
            _class_name(trial.class_index, self.k) + ": ") for d in ties)

    def write_magcifs(self, directory) -> list[str]:
        """Write one magCIF per refined class, and return the paths.

        WP-1328's writer, through the refinement exporter, so each file carries
        the operator list, the BNS metadata, the parent k where there is one,
        the moments with the modulus's esd in ``_atom_site_moment.magnitude_su``
        and the R-factors of the trial that produced it.  One file per **class**
        — the members a powder cannot separate share a structure factor, so
        writing one file each would be N copies of one model.  A file holds the
        magnetic phase alone, so ``Structure.from_cif`` reads it back; the
        R-factors and the pattern in it are the whole fit's, every other phase
        included.
        """
        from ..io.cif.blocks import write_document
        from ..io.exporters import refinement_cif_doc

        out: list[str] = []
        base = Path(directory)
        base.mkdir(parents=True, exist_ok=True)
        for trial in self.trials:
            if trial.status != "refined" or trial._result is None:
                continue
            name = (f"class{trial.class_index}_"
                    f"{trial.bns_number.replace('.', '_')}.mcif")
            path = base / name
            write_document(refinement_cif_doc(
                trial._result, trial._structure, self._instrument,
                phase_index=trial._phase_index), path)
            out.append(str(path))
        return out


# ---------------------------------------------------------------------------
# the magnetic-only region
# ---------------------------------------------------------------------------
def _peak_positions_and_widths(model, values) -> tuple[np.ndarray, np.ndarray]:
    """(positions, FWHM) of every modelled peak, on the model's own abscissa.

    ``phase_peaks`` yields ``(position, *width_parameters, intensity)`` and
    ``peak_fwhm`` takes those width parameters, so unpacking by position rather
    than by arity is what keeps one window builder correct as the profile's
    parameter count changes.
    """
    pos: list[np.ndarray] = []
    fwhm: list[np.ndarray] = []
    for ip in range(len(model.phases)):
        for row in model.phase_peaks(ip, values):
            p = np.asarray(row[0], dtype=np.float64)
            good = np.isfinite(p)
            pos.append(p[good])
            fwhm.append(np.asarray(model.peak_fwhm(*row[1:-1]),
                                   dtype=np.float64)[good])
    if not pos:
        return np.zeros(0), np.zeros(0)
    return np.concatenate(pos), np.concatenate(fwhm)


def magnetic_channels(model, values, result, *,
                      min_peak_sigma: float = 5.0) -> np.ndarray:
    """Boolean mask of the channels the **nuclear** model puts nothing on.

    WP-1326's buckets 2 and 3, as channels rather than as counts: every
    positive residual peak of the nuclear-only fit that is *not* within the
    report's own validity radius of a calculated reflection, widened to that
    same radius.  Bucket 1 — a residual peak sitting on a nuclear line — is
    excluded on purpose, and it is the whole reason this region is worth
    defining: intensity there is a nuclear misfit or a k = 0 structure and this
    route cannot separate them, so scoring a magnetic model on it would reward
    a candidate for absorbing somebody else's error.

    One radius decides both halves, exactly as
    :mod:`rietx.report.satellites` argues: reusing a tighter tick tolerance for
    the exclusion and a wider one for the window would let a peak 0.10° from a
    nuclear line be called unexplained and then explained.
    """
    from ..report import _resid_norm
    from ..report.layer0 import residual_peak_indices
    from ..report.satellites import _FWHM_FALLBACK_DEG
    from ..report.schemas import VALIDITY_RADIUS_FWHM

    x = require_two_theta_grid(result, "magnetic_channels()")
    mask = np.zeros(x.size, dtype=bool)
    idx = residual_peak_indices(_resid_norm(result),
                                min_peak_sigma=min_peak_sigma)
    if idx.size == 0:
        return mask
    peaks = x[idx]
    pos, fwhm = _peak_positions_and_widths(model, values)
    if pos.size == 0:
        radius = np.full(peaks.size, VALIDITY_RADIUS_FWHM * _FWHM_FALLBACK_DEG)
    else:
        nearest = np.argmin(np.abs(peaks[:, None] - pos[None, :]), axis=1)
        radius = VALIDITY_RADIUS_FWHM * fwhm[nearest]
    ticks = np.asarray([t for positions in result.ticks.values()
                        for t in positions], dtype=np.float64)
    if ticks.size:
        on_tick = np.min(np.abs(peaks[:, None] - ticks[None, :]),
                         axis=1) <= radius
    else:
        on_tick = np.zeros(peaks.size, dtype=bool)
    for peak, r, drop in zip(peaks, radius, on_tick):
        if drop:
            continue
        mask |= np.abs(x - peak) <= r
    return mask


def r_magnetic(result, mask: np.ndarray) -> float | None:
    """Profile R over the magnetic-only channels: 1 explains none, 0 explains all.

    Σ|y_obs − y_calc| / Σ|y_obs − y_bkg| over :func:`magnetic_channels`'s mask.
    The denominator is the intensity *above the background* the region carries,
    so the number answers "how much of the intensity the nuclear model left
    there does this model account for" and is comparable between candidates
    fitted to the same pattern — which a whole-pattern Rwp, dominated by the
    nuclear lines, is not.

    ``None`` when the region is empty or carries no intensity above background,
    which is the honest empty state and never a zero.
    """
    if not mask.any():
        return None
    obs_all = np.asarray(result.y_obs, dtype=np.float64)
    if obs_all.size != mask.size:
        raise ValueError(
            f"solve_magnetic(): the magnetic-only region has {mask.size} "
            f"channels and this fit has {obs_all.size}. The region is a mask on "
            f"the nuclear fit's own grid, so every trial has to be fitted over "
            f"the same channels — see _fit()'s ``limits``. This is a bug, not "
            f"a condition to handle.")
    obs = obs_all[mask]
    calc = np.asarray(result.y_calc, dtype=np.float64)[mask]
    bkg = np.asarray(result.y_background, dtype=np.float64)[mask]
    denominator = float(np.sum(np.abs(obs - bkg)))
    if denominator <= 0.0:
        return None
    return float(np.sum(np.abs(obs - calc))) / denominator


# ---------------------------------------------------------------------------
# the pieces of the workflow
# ---------------------------------------------------------------------------
def _refuse_non_neutron(instrument, phase_name: str) -> None:
    kind = getattr(getattr(instrument, "source", None), "kind", None)
    if kind == "neutron_cw":
        return
    raise ValueError(
        f"solve_magnetic(): the pattern's source is {kind!r} and a moment "
        f"reaches a neutron pattern and nothing else "
        f"(model.forward.magnetic_wanted). On an X-ray pattern of "
        f"{phase_name!r} the position of a magnetic satellite and of a "
        f"superstructure reflection are the same and the inference is not: "
        f"the excess is a superlattice, a second phase or a nuclear misfit, "
        f"and refining a moment against it would fit a parameter with no "
        f"gradient anywhere. Bring a neutron pattern of the same specimen.")


def _refuse_unusable_ion(ion: str, label: str, table: set[str]) -> None:
    """Refuse an ``ion=`` that is bare, or that the form-factor table has no
    row for (a typo, a retired ``"Ce2+"``), before any candidate is built."""
    if ion in table:
        return
    try:
        error = bare_label_error(ion) if is_bare(ion) else _no_row_error(ion)
    except ValueError as malformed:  # "Mn3" is no spelling of an ion
        error = malformed
    raise ValueError(f"solve_magnetic(): ion={ion!r} for {label!r}: {error.args[0]}")


def _species_element(species: str) -> str:
    """The element symbol of a species or an ion: ``Gd`` of ``160Gd``, ``Mn`` of ``Mn3+``."""
    return species.lstrip("0123456789").rstrip("0123456789+-")


def _refuse_contradicted_ion(phase, ion: str, contradicted: list[tuple[str, str]],
                             chosen: list[tuple[int, str, str]], g) -> None:
    """Refuse one ``ion=`` with no site named, where the species of the
    ``contradicted`` ``(label, species)`` sites state another ion.

    The fixes are written for every ``chosen`` site of the ion's own element,
    so that ``ion="Fe3+"`` on a phase of Gd³⁺ and Fe³⁺ sites offers the Fe
    one, or else for every site of that element (a Ti⁴⁺ has no row, and is
    still the site ``"Ti3+"`` is about).  An ion of an element the phase does
    not have is written with a placeholder.
    """
    element = _species_element(ion)
    of_element = [a for a in phase.atoms if _species_element(a.species) == element]
    magnetic = {label for _, label, _ in chosen}
    own = [a for a in of_element if a.label in magnetic] or of_element
    labels = [a.label for a in own]
    mapping = {label: ion for label in labels}
    states = ", ".join(f"{lab!r} ({sp!r})" for lab, sp in contradicted)
    if own:
        fix = (f"Pass ion={mapping} to state it, which leaves "
               f"every other site the ion of its species, or add sites={labels} to "
               f"solve for a moment there alone.")
    else:
        fix = (f"No site of {phase.name!r} is {element}; to state it for another "
               f"one, pass ion={{label: {ion!r}}}, or add sites=[label] to solve "
               f"for a moment there alone.")
    unstated_g = g is None or (not isinstance(g, (int, float)) and not (own and all(
        a.label in g or a.species in g for a in own)))
    need_g = (" A 4f/5f ion that you state also needs its Landé g: g={label: g}."
              if needs_explicit_g(ion) and unstated_g else "")
    raise ValueError(
        f"solve_magnetic(): ion={ion!r} names no site, and the species of "
        f"{states} states another ion, so it is not clear which ion is "
        f"meant where. {fix} Without ion=, the ion each species states is used.{need_g}")


def _magnetic_sites(phase, sites, species, ion, g=None) -> tuple[
        list[tuple[int, str, str]], dict[str, float | None], dict[str, float]]:
    """``([(atom index, label, form-factor key)], g_map, g_assumed)``.

    A species is magnetic here when the form-factor table has a key for it;
    the *ion* is the key, and it is not ``Atom.species`` — the nuclear
    scattering length is keyed by nuclide and the form factor by oxidation
    state.  Where the species is itself a key (``"Mn3+"``, or ``"Mn0"`` for
    the neutral atom) it is used.  A bare element (``"Mn"``) whose element
    has an ion with a moment in the table leaves the oxidation state open, and
    the moment depends on it, so a site of one that the caller selected (by
    ``sites``/``species``, or by naming neither) and gave no ``ion`` is
    refused, every such site named in one message with the ions to choose
    from (:func:`~.crystallography.magnetic.form_factor.bare_label_error`;
    the 2026-12-20 ruling, reversing #1806's most-common-ion reading, as
    :func:`~rietx.crystallography.cif.structure_from_cif` refuses at read).
    A bare ``ion=`` is refused the same way.

    One ``ion=`` string is the ion of the sites the caller names.  With
    neither ``sites`` nor ``species`` it is read for none, so where a selected
    site's species states another ion the two contradict each other and the
    call is refused (:func:`_refuse_contradicted_ion`); before, the string was
    dropped and the species' ion used in silence.

    ``g_map`` is ``{label: g or None}`` for every site in the returned list —
    what to pass as ``Moment.g`` for it.  A caller-stated ``g`` (mirroring
    ``ion``: one float for every site, or a mapping from label or species)
    always wins.  Otherwise, when the site's ion was **not** itself stated by
    the caller (the site's own species states it) and needs an explicit
    Landé g
    (:func:`~.crystallography.magnetic.form_factor.needs_explicit_g`), its
    free-ion Hund's-rule g_J
    (:func:`~.crystallography.magnetic.form_factor.assumed_lande_g`) is used
    — mirroring issue #257 A5's rule that an absent g beside a *caller-stated*
    ion is the caller's own gap, unrelated to this default.  ``None``
    everywhere else, bit-identical to never having passed a ``g`` at all.

    ``g_assumed`` is ``{label: g}`` for exactly the sites this call
    defaulted, so the caller can report ``LANDE_G_ASSUMED``.
    """
    table = set(magnetic_ions())
    keys = None if ion is None or isinstance(ion, str) else dict(ion)
    g_keys = None if g is None or isinstance(g, (int, float)) else dict(g)
    labels = {a.label for a in phase.atoms}
    species_present = {a.species for a in phase.atoms}
    # a name that matches nothing is a *typo*, and saying "no site carries a
    # magnetic form factor" would send the caller looking at the form-factor
    # table instead of at the label they mistyped
    unknown = sorted(set(sites or ()) - labels)
    if unknown:
        raise ValueError(
            f"solve_magnetic(): sites={unknown} name no atom of "
            f"{phase.name!r}, whose labels are {sorted(labels)}. Labels come "
            f"from the structure as it was read — a CIF's own "
            f"_atom_site_label, not the element symbol.")
    unknown = sorted(set(species or ()) - species_present)
    if unknown:
        raise ValueError(
            f"solve_magnetic(): species={unknown} is not a species of "
            f"{phase.name!r}, which has {sorted(species_present)}.")
    chosen: list[tuple[int, str, str]] = []
    g_map: dict[str, float | None] = {}
    g_assumed: dict[str, float] = {}
    unstated: list[tuple[str, str, str]] = []
    contradicted: list[tuple[str, str]] = []
    for j, atom in enumerate(phase.atoms):
        if sites is not None and atom.label not in sites:
            continue
        if species is not None and atom.species not in species:
            continue
        key = None
        caller_stated_ion = False
        if keys is not None and atom.label in keys:
            key = keys[atom.label]
            caller_stated_ion = True
        elif keys is not None and atom.species in keys:
            key = keys[atom.species]
            caller_stated_ion = True
        elif isinstance(ion, str) and (sites is not None or species is not None):
            key = ion
            caller_stated_ion = True
        elif atom.species in table:
            key = atom.species
            if isinstance(ion, str) and ion.strip() != key:
                contradicted.append((atom.label, key))
        elif is_bare(atom.species):
            # a bare element leaves the oxidation state open; where the table
            # has an ion of it with a moment the site may be magnetic, and is
            # refused below with every other such site (the 2026-12-20
            # ruling). One of an element with no row, or with the neutral atom
            # alone (the Y of YMnO3), is a magnetic site only if it was named.
            asked = sites is not None or species is not None
            exc = bare_label_error(atom.species)
            if isinstance(exc, ValueError) and (asked or has_moment_ion(atom.species)):
                unstated.append((atom.label, atom.species, exc.args[0]))
                continue
        if key is None:
            if sites is not None or species is not None:
                element = _species_element(atom.species)
                offered = sorted(k for k in table if _species_element(k) == element)
                raise ValueError(
                    f"solve_magnetic(): {atom.label!r} was named as a magnetic "
                    f"site but its species {atom.species!r} is not a magnetic "
                    f"form-factor key. Pass ion= with the oxidation state; the "
                    f"table has {offered or 'nothing for this element'}.")
            continue
        if caller_stated_ion:
            _refuse_unusable_ion(key, atom.label, table)
        chosen.append((j, atom.label, key))
        if g_keys is not None and atom.label in g_keys:
            g_map[atom.label] = float(g_keys[atom.label])
        elif g_keys is not None and atom.species in g_keys:
            g_map[atom.label] = float(g_keys[atom.species])
        elif isinstance(g, (int, float)):
            g_map[atom.label] = float(g)
        elif not caller_stated_ion and needs_explicit_g(key):
            default_g = assumed_lande_g(key)
            if default_g is not None:
                g_map[atom.label] = default_g
                g_assumed[atom.label] = default_g
            else:
                g_map[atom.label] = None
        else:
            g_map[atom.label] = None
    # one string is the ion of the sites the caller names; past the loop above
    # with none named, it was not read
    unread = (f" ion={ion!r} was not read: one ion is read only for the sites that "
              f"sites= or species= names."
              if isinstance(ion, str) and sites is None and species is None else "")
    if contradicted:
        _refuse_unusable_ion(ion.strip(), contradicted[0][0], table)
    if unstated:
        named = ", ".join(f"{lab!r} ({sp})" for lab, sp, _ in unstated)
        if contradicted:
            unread += (" The species of "
                       + ", ".join(f"{lab!r} ({sp!r})" for lab, sp in contradicted)
                       + " states another ion, which a mapping without that site keeps.")
        need_g = (" A 4f/5f ion also needs its Landé g: g={label: g}."
                  if any(needs_explicit_g(sp) for _, sp, _ in unstated) and g is None else "")
        reasons = " ".join(dict.fromkeys(m for _, _, m in unstated))
        raise ValueError(
            f"solve_magnetic(): the site(s) {named} have a bare element "
            f"as species, and each could carry a moment.{unread} "
            f"{reasons} Pass ion={{label: ion}} for each magnetic site, and "
            f"sites=[...] to leave out the ones that carry none.{need_g}")
    if contradicted:
        _refuse_contradicted_ion(phase, ion.strip(), contradicted, chosen, g)
    if not chosen:
        raise ValueError(
            "solve_magnetic(): no site of this phase carries a magnetic form "
            "factor. Name the sites with sites=['Mn1'] or the species with "
            "species=['Mn'], and the form-factor key with ion='Mn3+'." + unread)
    return chosen, g_map, g_assumed


def _k_from_the_report(evidence, top_k: int):
    """The k step: what WP-1326's arm says, and which of the three routes it is.

    Returns ``(list of k, route, reason)``.  An empty list is an abstention and
    the reason says why.  The forbidden-lattice-point bucket is checked
    **first** and short-circuits the candidate ranking entirely: that excess is
    the k = 0 signature and scoring it against a candidate k would rank a
    hypothesis against evidence that is not about it.

    An excess on nuclear lines beside an unexplained peak changes no route and
    adds no k: a nuclear misfit leaves the same excess, so k = 0 stays the
    caller's call.  Both reasons that can carry it say so
    (:func:`_untested_k0`, #2457).
    """
    if evidence is None:
        return [], "no satellite arm", (
            "the report carried no satellite arm for this phase — give the "
            "propagation vector with k=")
    if evidence.excess_on_absent_lattice_lines > 0:
        return [(Fraction(0), Fraction(0), Fraction(0))], "forbidden lattice points", (
            f"{evidence.excess_on_absent_lattice_lines} residual peak(s) sit on "
            f"a reciprocal-lattice point the nuclear structure factor forbids. "
            f"No nuclear model, right or wrong, puts intensity at a systematic "
            f"absence, so this is the k = 0 signature stated positively and the "
            f"candidate-k ranking is not consulted")
    scored = [c for c in evidence.candidates if c.matched > 0]
    if scored:
        ks = [tuple(Fraction(v) for v in c.k) for c in scored[:top_k]]
        return (ks, "satellite ranking",
                f"{evidence.n_unexplained} unexplained peak(s); the top "
                f"candidate {scored[0].vector} accounts for {scored[0].matched} "
                f"of them ({evidence.generator})" + _untested_k0(evidence, ks))
    if evidence.n_unexplained == 0 and evidence.excess_on_nuclear_lines == 0:
        return [], "nothing to solve", (
            f"{evidence.n_residual_peaks} positive residual peak(s) and none of "
            f"them is unexplained: the nuclear model accounts for the pattern "
            f"and there is no magnetic intensity to model")
    if evidence.n_unexplained == 0:
        return [], "nothing to solve", (
            f"every one of the {evidence.excess_on_nuclear_lines} residual "
            f"peak(s) sits on a calculated reflection. That is a nuclear "
            f"misfit or a k = 0 structure and this route cannot separate them "
            f"(WP-1326); a pattern of the same specimen above its ordering "
            f"temperature is what separates them. Nothing here is a magnetic "
            f"hypothesis on its own")
    return [], "no candidate k", (
        f"{evidence.n_unexplained} peak(s) are unexplained and no candidate of "
        f"{evidence.generator} indexes any of them. The candidate set is "
        f"enumerated, so an incommensurate k, or any commensurate k the "
        f"generator does not list, is outside it by construction — pass k= or "
        f"another generator=" + _untested_k0(evidence, []))


def _untested_k0(evidence, ks: list) -> str:
    """What a k reason adds when residual peaks also sit on nuclear lines.

    Empty when none does, or when a caller's generator put k = 0 among ``ks``,
    the k's this step hands on.
    """
    n = evidence.excess_on_nuclear_lines
    if not n or any(not any(k) for k in ks):
        return ""
    return (f". A further {n} residual peak(s) sit on nuclear lines: that is a "
            f"nuclear misfit or a k = 0 structure, and k = 0 was not tested. "
            f"k=(0, 0, 0) tests it")


def _seed(group, position, cell, magnitude):
    """A seed moment inside the candidate's own allowed subspace, or ``None``.

    ``moment_frame``'s rows are an orthonormal basis of the subspace under the
    crystal-axis cosine metric, so a unit-coefficient combination of them has
    modulus 1 and ``magnitude`` is the modulus in μ_B, not a component.
    Seeding outside the family would state a structure the candidate forbids
    and let the first stage walk back into it, which is a fit of a different
    model than the one the row is labelled with — so every coefficient below
    is a combination of the candidate's *own* rows, never a component stated
    directly.

    **Every row beyond the first gets a small, deterministic, nonzero
    coefficient** (:data:`SOLVE_SEED_TILT`), not zero.  A basis of rank 1 (the
    ordinary case: one copy, one free real amplitude) is unaffected — there is
    only one row, and the prior behaviour (the whole magnitude on it) is
    exact.  A basis of rank ≥ 2 (a multi-copy irrep merged across sites, or a
    genuinely general/kernel direction, both real and enumerated by
    :func:`~rietx.crystallography.magnetic.isotropy.candidates`) used to place
    the whole magnitude on row 0 alone and leave every other DOF starting at
    the exact point of pointing along it — :data:`SOLVE_SEED_TILT`'s own
    docstring names why that is not simply "a smaller seed" but a stationary
    one for several of these groups.  Normalised so the combined vector still
    has modulus exactly ``magnitude``, since the rows are metric-orthonormal
    and a coefficient vector of unit Euclidean norm therefore gives a unit
    modulus automatically.
    """
    basis = group.allowed_moment_basis(position)
    if len(basis) == 0:
        return None
    return tuple(float(v) for v in tilted_seed(basis, cell, magnitude,
                                               tilt=SOLVE_SEED_TILT))


def _state_k0(parent_phase, candidate: MagneticCandidate, magnetic, magnitude,
              g_map=None):
    """The candidate as a k = 0 magnetic phase in the parent's own cell."""
    ops, cent = candidate.group.xyz_strings()
    cell = parent_phase.cell.lengths_angles()
    atoms = list(parent_phase.atoms)
    g_map = g_map or {}
    placed = 0
    for j, label, ion in magnetic:
        atom = atoms[j]
        seed = _seed(candidate.group,
                     (atom.x.value, atom.y.value, atom.z.value), cell, magnitude)
        if seed is None:
            continue
        atoms[j] = atom.model_copy(update={
            "moment": Moment.from_values(seed, ion, g=g_map.get(label))})
        placed += 1
    if not placed:
        return None
    return parent_phase.model_copy(update={
        "atoms": atoms,
        "magnetic_symmetry": MagneticSymmetry(
            operations=list(ops), centerings=list(cent),
            bns_number=candidate.identification.bns_number
            if candidate.identification else None,
            uni_number=candidate.identification.uni_number
            if candidate.identification else None,
            og_number=candidate.identification.og_number
            if candidate.identification else None)})


def _state_k0_warm(parent_phase, candidate: MagneticCandidate, magnetic,
                   winner_phase, g_map=None):
    """Like :func:`_state_k0`, seeded from ``winner_phase``'s own
    converged moments rather than a flat magnitude (issue #390's descent
    audit).

    ``candidate`` is a subgroup of the winner by construction here
    (:func:`_maximal_subgroups` only ever returns one), so the winner's own
    moment at each atom already lies inside ``candidate``'s larger allowed
    span exactly and :func:`~rietx.crystallography.magnetic.moments.
    warm_seed` keeps it, tilting only the genuinely new DOFs off zero.
    """
    ops, cent = candidate.group.xyz_strings()
    cell = parent_phase.cell.lengths_angles()
    atoms = list(parent_phase.atoms)
    g_map = g_map or {}
    winner_moments = {a.label: a.moment.values()
                      for a in winner_phase.atoms
                      if a.moment is not None}
    placed = 0
    for j, label, ion in magnetic:
        atom = atoms[j]
        basis = candidate.group.allowed_moment_basis(
            (atom.x.value, atom.y.value, atom.z.value))
        if len(basis) == 0:
            continue
        preferred = winner_moments.get(label, (0.0, 0.0, 0.0))
        seed = warm_seed(basis, cell, preferred)
        atoms[j] = atom.model_copy(update={
            "moment": Moment.from_values(seed, ion, g=g_map.get(label))})
        placed += 1
    if not placed:
        return None
    return parent_phase.model_copy(update={
        "atoms": atoms,
        "magnetic_symmetry": MagneticSymmetry(
            operations=list(ops), centerings=list(cent),
            bns_number=candidate.identification.bns_number
            if candidate.identification else None,
            uni_number=candidate.identification.uni_number
            if candidate.identification else None,
            og_number=candidate.identification.og_number
            if candidate.identification else None)})


def _operator_set(group) -> frozenset:
    """A magnetic group's own operator list, as a hashable set of magCIF xyz
    strings — the same representation :func:`_merge_classes` already uses to
    test two candidates' groups for equality, reused here to test one for
    *containment* in another (issue #390's descent audit and tie lattice)."""
    ops, cent = group.xyz_strings()
    return frozenset(ops) | frozenset(cent)


def _maximal_subgroups(winner_candidate: MagneticCandidate, classes):
    """Every *other* class at the winner's own k whose magnetic group is a
    genuine operator-list subgroup of the winner's, keeping only the maximal
    ones (issue #390's descent audit).

    "Maximal" is with respect to the other subgroups found here, not to every
    conceivable subgroup of the winner: one properly contained in another
    found subgroup is dropped, because refitting it would only ever repeat
    what the larger one already tests.
    """
    winner_ops = _operator_set(winner_candidate.group)
    found = []
    for index, (members, candidate, site_label) in enumerate(classes):
        if candidate is winner_candidate:
            continue
        ops = _operator_set(candidate.group)
        if ops < winner_ops:
            found.append((index, members, candidate, site_label, ops))
    maximal = []
    for i, row in enumerate(found):
        if any(j != i and row[4] < found[j][4] for j in range(len(found))):
            continue
        maximal.append(row[:4])
    return maximal


def _descend(parent, winner_trial: "MagneticTrial",
            winner_candidate: MagneticCandidate, classes, magnetic, g_map,
            plan, instrument, data, limits, tie_width: float, zero: bool,
            carried: CarriedTies = CarriedTies(), *,
            reference_counts: Mapping[int, float]
            ) -> tuple[tuple["SubgroupAudit", ...], str, tuple[Diagnostic, ...]]:
    """Issue #390's descent audit: one step down the winner's own group-subgroup
    lattice, refit from its solution, reported against it by ΔBIC.

    Only a k = 0 statement is warm-started today — a k != 0 supercell's
    child cell can differ in atom count between two candidates, and matching
    them up is future work, flagged rather than attempted.

    A subgroup it prefers is a class the solve leaves in play, so its refit's
    stops are read for ``MOMENT_MINIMA_TIED`` too, here because the refit is
    kept nowhere else.  ``reference_counts`` maps a class to the N/f² its
    nuclear reference charges.
    """
    from ..report.layer2 import delta_bic

    if not zero:
        return (), ("descent audit not attempted: only a k = 0 statement is "
                    "warm-started from the winner today"), ()
    ip = winner_trial._phase_index
    winner_structure = winner_trial._structure
    # a coordinate tied to a variable stands where the winner's variables put it
    if carried.names_coordinates(ip):
        parent = parent.model_copy(update={"atoms": [
            a.model_copy(update={c: getattr(w, c) for c in "xyz"})
            for a, w in zip(parent.atoms, winner_structure.phases[ip].atoms,
                            strict=True)]})
    maximal = _maximal_subgroups(winner_candidate, classes)
    if not maximal:
        return (), (f"no subgroup supported at ΔBIC < {tie_width:.1f} (none "
                    f"of the classes already enumerated at this k is a "
                    f"genuine operator-list subgroup of the winner)"), ()
    owners = [label for _j, label, _i in magnetic]
    chi2_winner = _chi2_absolute(winner_trial._result.statistics)
    n_points = int(winner_trial._result.statistics.n_points)
    # the winner is the restricted model here, so its count is charged
    n_effective = _effective_count(winner_trial._result)
    audits: list[SubgroupAudit] = []
    beat: list[tuple[float, MagneticCandidate, _ClassStops]] = []
    #: subgroups whose refit stopped short of a minimum: their χ² is an upper
    #: bound, so a margin that beats the winner still does, and one that does
    #: not is the budget's answer rather than the data's
    short: list[str] = []
    #: the carried phases' rows held in the winner or in a subgroup alone
    apart: set[str] = set()
    for index, _members, candidate, _site_label in maximal:
        try:
            child = _state_k0_warm(parent, candidate, magnetic,
                                   winner_structure.phases[ip], g_map)
            if child is None:
                audits.append(SubgroupAudit(
                    bns_number=candidate.bns_number, label=candidate.label,
                    n_moment_parameters=None, delta_bic_over_winner=None,
                    status="refused",
                    refusal="forbids a moment on every named site"))
                continue
            # the other phases as the winner left them, warm like the moments
            child_structure = _with_phase(winner_structure, ip, child)
            starts = _starts(child_structure, instrument, data, plan, True,
                             owners, limits, ip=ip,
                             carried=carried.at(winner_trial._refinement))
            (_start, ref, result), _n_starts, minima = _best_start(starts, ip)
            stops = {name: (r.fitted_structure, res.status)
                     for name, r, res in starts}
            del starts
        except Exception as exc:      # noqa: BLE001 - reported, never swallowed
            audits.append(SubgroupAudit(
                bns_number=candidate.bns_number, label=candidate.label,
                n_moment_parameters=None, delta_bic_over_winner=None,
                status="refused", refusal=f"{type(exc).__name__}: {exc}"))
            continue
        # the subgroup's charge, counted as the winner's was
        n_moment = _free_row_rank(child_structure, instrument, data, ref,
                                  plan, limits=limits, phase=ip).k
        chi2_sub = _chi2_absolute(result.statistics)
        margin = delta_bic(chi2_winner, chi2_sub, n_points,
                           n_moment - winner_trial.n_moment_parameters,
                           n_effective=n_effective)
        audits.append(SubgroupAudit(
            bns_number=candidate.bns_number, label=candidate.label,
            n_moment_parameters=n_moment, delta_bic_over_winner=margin,
            status="refined"))
        if result.status != "converged":
            short.append(f"{candidate.label} ({result.status!r})")
        apart.update(_held_apart(_held_at_the_end(result),
                                 _held_at_the_end(winner_trial._result), ip))
        if margin is not None and margin > tie_width:
            _rows, _n, pairs = _moment_rows(ref, result, ref.fitted_structure, ip)
            beat.append((margin, candidate, _ClassStops(
                minima, stops, tuple(owners), n_points,
                # a class refused before its reference was fitted has no count
                # of its own: the winner's reference is of the same data
                reference_counts.get(
                    index, reference_counts[winner_trial.class_index]),
                _solve_inflation(result), pairs,
                name=_class_name(index, None) + " (descent refit)", refit=True,
                phase=ip)))
    held_note = (f"; {', '.join(sorted(apart))} was held in the winner or in a "
                 f"subgroup's refit alone, for want of support for that phase"
                 if apart else "")
    if beat:
        beat.sort(key=lambda row: -row[0])
        margin, candidate, class_stops = beat[0]
        diagnostics = (Diagnostic(
            level="warning", code="MAGNETIC_SUBGROUP_PREFERRED",
            message=(f"The descent audit found {candidate.label} "
                     f"({candidate.bns_number}), a subgroup of the winner "
                     f"{winner_trial.label} ({winner_trial.bns_number}), "
                     f"that beats it by {margin:.1f} BIC (tie width "
                     f"{tie_width:.1f}) once refit from the winner's own "
                     f"converged solution."),
            suggestion="Choose between the two groups by hand.",
            value=margin),)
        note = (f"MAGNETIC_SUBGROUP_PREFERRED: {candidate.label} "
                f"({candidate.bns_number}) beats the winner by {margin:.1f} BIC"
                f"{held_note}")
        tie = _minima_tie(class_stops, tie_width)
        if tie is not None:
            diagnostics += (tie,)
        return tuple(audits), note, diagnostics
    refined_margins = [a.delta_bic_over_winner for a in audits
                       if a.delta_bic_over_winner is not None]
    best = max(refined_margins) if refined_margins else None
    note = (f"no subgroup supported at ΔBIC < {tie_width:.1f}" if best is None
            else f"no subgroup beats the winner beyond the tie width of "
                 f"{tie_width:.1f} (best {best:.1f})")
    if short:
        note += (f"; not settled for {', '.join(short)}, whose refit stopped "
                 f"short of a minimum after {SOLVE_MAX_CONTINUATIONS} "
                 f"continuations of its budget")
    return tuple(audits), note + held_note, ()


def _tie_lattice_lines(trials, tied) -> list[str]:
    """Issue #390's tie lattice: which tied class is a subgroup of which, by the
    operator lists the trials themselves already carry — data only, never a
    new ranking rule.  ``tied`` is :attr:`MagneticSolution.tied`.
    """
    by_index = {t.class_index: t for t in trials}
    rows = [by_index[i] for i in tied if i in by_index]
    groups: dict[int, frozenset] = {}
    for t in rows:
        if t._structure is None:
            continue
        msym = t._structure.phases[t._phase_index].magnetic_symmetry
        if msym is None:
            continue
        groups[t.class_index] = frozenset(msym.operations) | frozenset(msym.centerings)
    lines = []
    for a_i, a in enumerate(rows):
        for b in rows[a_i + 1:]:
            ga, gb = groups.get(a.class_index), groups.get(b.class_index)
            if ga is None or gb is None:
                lines.append(f"class {a.class_index} ({a.label}), class "
                            f"{b.class_index} ({b.label}): not comparable "
                            f"(no stored operator list)")
            elif ga == gb:
                lines.append(f"class {a.class_index} ({a.label}) = class "
                            f"{b.class_index} ({b.label}): the same magnetic "
                            f"group")
            elif ga < gb:
                lines.append(f"class {a.class_index} ({a.label}) is a "
                            f"subgroup of class {b.class_index} ({b.label})")
            elif gb < ga:
                lines.append(f"class {b.class_index} ({b.label}) is a "
                            f"subgroup of class {a.class_index} ({a.label})")
            else:
                lines.append(f"class {a.class_index} ({a.label}), class "
                            f"{b.class_index} ({b.label}): unrelated")
    return lines


def _supercell(parent, candidate, *, species, ions, magnitude, nuclear_group,
               g=None, parent_cell=None):
    """The supercell statement, falling back to the magnetic group's nuclear part.

    ``nuclear_group="parent"`` is right whenever the child lattice is invariant
    under the parent's point group, and it keeps every constraint the parent's
    symmetry puts on the nuclear model.  For a k that **lowers the crystal
    class** there is no such option: the parent group is not a group of the
    child cell at all, and ``MagneticGroup.transformed``'s integrality guard
    says so by name.  WP-1327's supercell rung names the remedy — state the
    child under the magnetic
    group's own nuclear part — and this is that remedy taken automatically,
    because a workflow that abstained here would abstain on a whole family of
    propagation vectors for a reason that has a documented answer.

    Returns ``(statement, which setting was used)`` so the caller can say which
    it was; the fallback is never silent.
    """
    try:
        return (magnetic_supercell(
            parent, candidate, magnetic_species=species, ion=ions, g=g,
            magnitude=magnitude, nuclear_group=nuclear_group,
            parent_cell=parent_cell), nuclear_group)
    except ValueError as exc:
        # Two refusals have this remedy: the child lattice is not invariant
        # under the parent point group ("onto a lattice"), and the parent's
        # operations carry a translation the child cell cannot write in any
        # Hermann-Mauguin setting ("no Hermann-Mauguin symbol reproduces" —
        # Pnma at k = (1/2, 0, 1/2), as in Ba₂FeSbSe₅, where a glide's half becomes
        # a quarter).  Anything else is a real refusal and propagates.
        recoverable = ("onto a lattice" in str(exc)
                       or "no Hermann-Mauguin symbol reproduces" in str(exc)
                       # the child of an unnamed group is now *stated*
                       # rather than refused, so what stops the ``parent``
                       # route for a class-lowering k is the refusal that was
                       # always underneath the symbol one — the magnetic orbit
                       # being smaller than the nuclear one.  Same remedy, so
                       # the same fallback: ``magnetic_supercell`` refuses it at
                       # build for exactly this reason.
                       or "determines no moment for that atom" in str(exc))
        if nuclear_group != "parent" or not recoverable:
            raise
    return (magnetic_supercell(
        parent, candidate, magnetic_species=species, ion=ions, g=g,
        magnitude=magnitude, nuclear_group="magnetic",
        parent_cell=parent_cell), "magnetic")


def _trial_refinement(structure, instrument, ties=None, hold=(),
                      carried: CarriedTies = CarriedTies(), ip: int = 0):
    """The refinement one trial fit runs: ``structure`` with its holds and ties."""
    from ..refine import Refinement, _refined_state

    # the class's own statement is judged; a carried phase is state the
    # nuclear fit already moved, which is never judged again
    check_group_is_structure_symmetry(structure.phases[ip])
    with _refined_state():
        ref = Refinement(structure, instrument.model_copy(deep=True))
    # a trial, so no automatic profile interval either (WP-2002): ``_fit``
    # cannot tell the winner's fit from the rest, and each interval costs
    # 22-36 refits a modulus beside an angle left out of the covariance
    ref._auto_intervals = False
    ref._variables = {n: v.model_copy(deep=True)
                      for n, v in carried.variables.items()}
    ref._ties = {p: t.model_copy(deep=True) for p, t in carried.ties.items()}
    if hold:
        # a row the caller tied has no freedom to hold: it follows its source,
        # or stands still where the source is held here
        ref._pin([e.path for e in ref._working_table().entries
                  if e.path not in ref._ties
                  and any(fnmatch.fnmatchcase(e.path, g) for g in hold)])
    for target, source, scale, offset in (ties or ()):
        ref.tie(target, source, scale=scale, offset=offset)
    return ref


def _with_phase(structure, ip: int, phase) -> Structure:
    """``structure`` with phase ``ip`` replaced by ``phase``, every other phase kept.

    The one place a trial's or a reference's structure is built, so no phase
    of the nuclear fit leaves the model (#2485: the refit dropped every phase
    but the magnetic one, and nothing then fitted the others' peaks).  Each
    phase keeps its index, so ``phases.1.scale`` in a caller's plan means the
    phase it named in the nuclear fit.
    """
    phases = list(structure.phases)
    phases[ip] = phase
    return Structure(phases=phases)


def _is_moment_of(path: str, ip: int) -> bool:
    """Whether ``path`` is a moment row of phase ``ip``: a carried phase may
    state moments of its own, and they are no part of the class under test."""
    return (_moments.MOMENT_DOF_PATH.match(path) is not None
            and path.split(".")[1] == str(ip))


def _class_ties(structure, zero: bool, extra_ties=None, ip: int = 0):
    """The ties one class's trial carries: anti-centring at k ≠ 0, then
    ``extra_ties`` (the parent's Biso ties, :func:`_starts`)."""
    ties = None if zero else anti_translation_ties(structure.phases[ip], ip)
    if extra_ties:
        ties = list(ties or ()) + list(extra_ties)
    return ties


def _plan_fits_a_moment(structure, instrument, plan, zero: bool,
                        extra_ties=None, ip: int = 0,
                        carried: CarriedTies = CarriedTies()) -> bool:
    """Whether ``plan`` leaves any moment row of one class free at its end.

    Asked of the parameter table the trial would run on, ties and holds
    included, so the answer is what the stages do and not how they are
    spelled: a glob that matches nothing here, a ``turn_off`` after the
    moment stage, a moment tied to a row the plan frees.
    """
    ref = _trial_refinement(structure, instrument,
                            _class_ties(structure, zero, extra_ties, ip),
                            () if extra_ties is None else _cell_hold(ip),
                            carried, ip)
    table = ref._table_for(structure)
    table.set_vary(["*"], False)
    table.set_vary(sorted(ref._plan_frees(plan)), True)
    return any(_is_moment_of(path, ip) for path in table.moving_paths)


def _refuse_untestable_plan(fits: dict[tuple, bool],
                            names: dict[tuple, str]) -> None:
    """Refuse a caller's ``plan=`` that fits no moment in some class.

    ``fits`` is :func:`_plan_fits_a_moment` per class.  A class whose moments
    are all fixed at the plan's end has no esd to test, so it cannot win, and
    its ΔBIC is not comparable with the classes whose moments are free.
    """
    held = [key for key, free in fits.items() if not free]
    if not held:
        return
    glob = "phases.*.atoms.*.moment.dof*"
    if len(held) == len(fits):
        raise ValueError(
            f"solve_magnetic(): plan= leaves no moment free at its end in any "
            f"of the {len(fits)} candidate class(es), so its last stage would "
            f"fit no moment and nothing could be tested. Name {glob} in a "
            f"stage's turn_on, and in no turn_off of that stage or a later "
            f"one, or leave plan= out for the built-in stages.")
    raise ValueError(
        f"solve_magnetic(): plan= leaves no moment free at its end in "
        f"{len(held)} of the {len(fits)} candidate classes: "
        f"{', '.join(names[key] for key in held)}. They would be ranked, "
        f"untested, against classes whose moments are fitted to the end. "
        f"{glob} in a stage's turn_on, and in no turn_off of that stage or a "
        f"later one, frees the moments of every class.")


def _fit(structure, instrument, data, plan, ties=None, limits=None, hold=(),
         carried: CarriedTies = CarriedTies(), ip: int = 0):
    """One trial fit, with the anti-centring ties applied before anything moves.

    ``limits`` is the incoming nuclear fit's own 2θ range, and passing it is a
    **correctness** requirement rather than tidiness: the magnetic-only region
    is a channel mask taken on that fit, and ΔBIC compares two χ² over the same
    observations.  A trial fitted over a wider range than its reference would
    be compared with a different N on different data, and the mask would not
    even line up — measured, as a shape error, on a pattern whose first two
    detector channels were excluded.

    ``hold`` is a list of globs the fit may not move, whatever a stage names:
    each row it matches is pinned (``Refinement._pin``), so a plan's own
    spelling of one cannot free it, the continuation fits included, and the
    trial's models carry no setting the caller did not write (WP-2341, A9).
    """
    ref = _trial_refinement(structure, instrument, ties, hold, carried, ip)
    # ``telemetry=False`` on every fit here: a fit whose result the package
    # discards (the reference, the losing starts, each continuation, every
    # audit refit) is a trial, not a run, and ``_fit`` cannot tell the
    # winner's fit from the rest (root CLAUDE.md, "Every fit records itself").
    result = ref.fit(data, plan=plan, two_theta_limits=limits,
                     telemetry=False)
    # A budget stop is the budget's answer, not the data's, and ΔBIC compares
    # two of them: continued from where it stopped, with everything the plan
    # freed by its end (staging is cumulative) and the last stage's budget and
    # tolerance, at most SOLVE_MAX_CONTINUATIONS times.  Whatever status the
    # last one returns is the fit's (``MagneticTrial.fit_status``).
    last = plan.stages[-1]
    freed = list(dict.fromkeys(g for st in plan.stages for g in st.turn_on))
    # and what the plan fixed by its end stays fixed, as in the closing stage
    fixed = (fixed_at_end(plan.stages, [r.path for r in ref.parameters()])
             if any(st.turn_off for st in plan.stages) else [])
    for _n in range(SOLVE_MAX_CONTINUATIONS):
        if result.status != "max_iter":
            break
        # the plan's absent-phase hold and correlation guard carry into the
        # continuation, or a trial run with the hold off would be continued
        # under the default (WP-2002)
        result = ref.fit(data, plan=RefinementPlan(stages=[Stage(
            f"{last.name} (continued)", freed, max_iter=last.max_iter,
            ftol=last.ftol, turn_off=fixed)], phase_support_sigma=plan.phase_support_sigma,
            correlation_guard=plan.correlation_guard,
            # and its closing stage, so a continued trial ends on the windows
            # every other trial's χ² was measured on (WP-2002)
            closing_window_tol=plan.closing_window_tol,
            # and the stop its answer stage ran (WP-2317 R6)
            shift_over_esd_tol=plan.shift_over_esd_tol),
            two_theta_limits=limits, telemetry=False)
    return ref, result


def _close(trial: MagneticTrial, data, limits, mask) -> MagneticTrial:
    """The winner, its fit ended in a closing stage (WP-2002, ruled 2026-10-22).

    The trials a package-chosen plan ranks run at the declared stages'
    windows and stop there, because ΔBIC compares their χ² with a reference's
    at one precision.  The winner's moments are the answer, and at those
    windows their esds carry the misfit of the peak tails the windows drop:
    1.61× the closing stage's on the two-site Pnma test, 0.00242 against
    0.00151 μ_B.  So the winner continues from its own fit with the closing
    stage its plan would have run (``RefinementPlan.closing_stage``, every
    glob the plan freed, at ``CLOSING_WINDOW_TOL``), and its Rwp, GoF, R_mag,
    moments, held list and status are that fit's.  Its ΔBIC stays the
    ranking's.
    """
    plan = replace(trial._plan, closing_window_tol=CLOSING_WINDOW_TOL)
    ref = trial._refinement
    # the model's paths, which a plan that fixes needs (WP-2208)
    paths = ([r.path for r in ref.parameters()]
             if any(s.turn_off for s in plan.stages) else None)
    # the window is named: run_stage's own default is the declared stages' 2 %
    # since WP-2222, and a closing stage there drops the tails it exists for
    result = ref.run_stage(data, plan.closing_stage(paths), two_theta_limits=limits,
                           window_area_tol=plan.closing_window_tol,
                           correlation_guard=plan.correlation_guard,
                           phase_support_sigma=plan.phase_support_sigma,
                           shift_over_esd_tol=plan.shift_over_esd_tol,
                           telemetry=False)
    ip = trial._phase_index
    moments, _n, _pairs = _moment_rows(ref, result, ref.fitted_structure, ip)
    # measured on the moments it is reported beside, where the trial took one
    drift = (None if trial.anti_translation_drift is None
             else anti_translation_residual(ref.fitted_structure.phases[ip]))
    return replace(trial, rwp=float(result.statistics.rwp),
                   gof=float(result.statistics.gof),
                   r_magnetic=r_magnetic(result, mask), moments=moments,
                   held=tuple(result.stages[-1].held) if result.stages else (),
                   anti_translation_drift=drift,
                   fit_status=result.status, _structure=ref.fitted_structure,
                   _result=result)


def _moment_owner(label: str, owners: Sequence[str]) -> str | None:
    """Which parent site a child atom's label belongs to.

    A supercell statement names a child atom after the parent site it came from
    (``Co3`` → ``Co3_1``, ``Co3_2``), so the prefix is the link between the
    child's independent moment DOFs and the parent orbit a one-site start is
    about.  Longest match first, because ``Co1`` is a prefix of nothing but
    ``Co1x`` would be.
    """
    for owner in sorted(owners, key=len, reverse=True):
        if label == owner or label.startswith(owner + "_"):
            return owner
    return None


def _keep_only(structure, owners: Sequence[str], keep: str, ip: int = 0):
    """The same structure with every magnetic site but ``keep``'s moment absent.

    ``moment=None``, not a small moment: the measurement that made this
    necessary showed that seeding the other amplitudes small does **not**
    escape the minimum — with a Co3 seed the flat-start fit returns the same
    Rwp to five decimals.  The other amplitudes have to be *absent while the
    rest of the model converges*, and only then released.
    """
    phase = structure.phases[ip]
    atoms = []
    for atom in phase.atoms:
        owner = (None if atom.moment is None
                 else _moment_owner(atom.label, owners))
        atoms.append(atom if owner in (None, keep)
                     else atom.model_copy(update={"moment": None}))
    return _with_phase(structure, ip, phase.model_copy(update={"atoms": atoms}))


def _release(fitted, seeded, ip: int = 0):
    """Put the absent moments back, at a fraction of their original seed.

    ``fitted`` is the one-site leg's converged structure and ``seeded`` the
    full statement it was cut down from; the sites that were held out come back
    at :data:`SOLVE_RELEASE_FRACTION` of the seed they would have started at,
    which is near the submodel the leg reached rather than at the flat point
    the sweep exists to get away from.
    """
    original = {a.label: a.moment for a in seeded.phases[ip].atoms
                if a.moment is not None}
    phase = fitted.phases[ip]
    atoms = []
    for atom in phase.atoms:
        block = original.get(atom.label)
        if atom.moment is not None or block is None:
            atoms.append(atom)
            continue
        atoms.append(atom.model_copy(update={"moment": Moment.from_values(
            tuple(SOLVE_RELEASE_FRACTION * v for v in block.values()),
            block.ion, g=block.g)}))
    return _with_phase(fitted, ip, phase.model_copy(update={"atoms": atoms}))


def _parent_site_ties(statement, ip: int = 0) -> tuple[tuple[str, str, float, float], ...]:
    """Ties that make every child Biso the Biso of the first child atom of the
    same parent atom (``SupercellStatement.site_map``), as ``_fit`` takes them.

    The one derivation is ``representation.distortion.parent_site_ties``,
    which ``displacive_statement`` calls too (Yue, #724: "the derivation should
    be written once")."""
    from ..crystallography.representation.distortion import parent_site_ties

    return parent_site_ties(
        [parent_atom for parent_atom, _coset in statement.site_map],
        statement.phase.atoms, phase_index=ip)


def _held_at_the_end(result) -> frozenset[str]:
    """The rows a fit's last stage held because the data see no such phase."""
    return frozenset(result.stages[-1].held) if result.stages else frozenset()


def _held_apart(a: frozenset[str], b: frozenset[str], ip: int) -> list[str]:
    """The carried phases' rows held at the end of one of two fits alone.

    The absent-phase hold asks each fit whether the data see a phase, so a
    trace one can be held in one of two fits compared by ΔBIC.
    """
    return sorted(p for p in a ^ b if not p.startswith(f"phases.{ip}."))


def _reference_closing(reference_plan: RefinementPlan, caller_plan: RefinementPlan,
                       child_structure, instrument,
                       carried: CarriedTies = CarriedTies(), ip: int = 0) -> RefinementPlan:
    """``reference_plan`` with an ``"auto"`` closing window settled as the trials settle it.

    A trial's table carries the child's magnetic widths, so a caller's plan
    that frees one settles to ``CLOSING_WINDOW_TOL`` there; the nuclear
    reference's table has none, so left ``"auto"`` it would settle to ``None``
    and ΔBIC would compare a χ² measured without the closing stage against
    one measured with it (Yue's review of #1854, round 5).  The number is read
    off the *trial's* table, built without a fit, from the caller's own
    stages.  A value the caller set is returned unchanged.
    """
    from .staged import _is_auto

    if not _is_auto(reference_plan.closing_window_tol):
        return reference_plan
    table = _trial_refinement(child_structure, instrument, carried=carried,
                              ip=ip)._table_for(child_structure)
    tol = caller_plan._settled_for(
        table.would_free(caller_plan._stage_globs())).closing_window_tol
    return replace(reference_plan, closing_window_tol=tol)


def _without_cell(plan: RefinementPlan, cells: Sequence[str] = ()) -> RefinementPlan:
    """``plan`` with every ``phases.*.cell.*`` entry replaced by ``cells``.

    ``cells`` are the globs of the cells of the phases a tied trial carries
    beside the magnetic one (:func:`_cell_globs`), which refine as the plan
    says, so with none the entry is left out.  Only the exact spelling: a plan naming the cell another way
    is held by ``_fit(hold=_cell_hold(ip))``, which is what actually keeps the
    magnetic phase's fixed.  Every other field of the plan is kept.
    """
    return replace(plan, stages=[
        replace(stage, turn_on=[
            q for p in stage.turn_on
            for q in (cells if p == "phases.*.cell.*" else [p])])
        for stage in plan.stages])


def _cell_globs(structure, others: Sequence[int]) -> list[str]:
    """The glob of each of ``others``' cells: the parent's, on a phase that
    states its cell through one."""
    return [f"phases.{i}.cell.*" if structure.phases[i].parent_cell is None
            else f"phases.{i}.parent_cell.cell.*" for i in others]


def _cell_hold(ip: int) -> tuple[str, ...]:
    """What a tied trial (a fallback child, or ``tie_to_parent``) holds,
    whatever its plan names: every row that moves the magnetic phase's cell,
    and no other phase's.  A child that carries its ``parent_cell`` is moved by
    the parent's cell and by the lattice strains between the two, which the
    second glob matches.  A child without one has no row for it."""
    return (f"phases.{ip}.cell.*", f"phases.{ip}.parent_cell.*")


def _starts(child_structure, instrument, data, plan, zero: bool,
            owners: Sequence[str], limits=None, extra_ties=None, ip: int = 0,
            carried: CarriedTies = CarriedTies()):
    """Every start for one candidate, converged; the flat one plus one per site.

    **Why a sweep at all.**  A moment stage with several magnetic sites is not
    a convex problem, and the flat unit-magnitude seed can land in a minimum
    that is *provably* not the optimum: measured on Ba₆Co₆ (the GSAS-II
    Magnetic-III tutorial pattern, not vendored) under a nuclear model as
    complete as the tutorial's, the three-amplitude fit reaches
    Rwp 0.08952 while its own **one-amplitude submodel** reaches 0.08867 — a
    superset model cannot fit worse at the true minimum, so the superset was
    not at one.  Released from the one-site solution the same three-amplitude
    model reaches 0.08752, on the other site, which is the published answer.

    That is fatal to a *ranking* and not merely to a fit: candidates compared
    at non-optimal points are compared at whatever minimum their seed happened
    to fall into, and the ΔBIC ordering then measures the seed.  So a class
    with more than one magnetic site is refined from every one-site start as
    well as the flat one, and the best converged minimum is the one reported.

    A single-site class has one start, because there is nothing to hold out.

    ``extra_ties`` is the parent's nuclear freedom: its Biso ties, with the cell
    held.  An empty tuple still holds the cell (each parent atom has one child
    atom, so there is nothing to tie); ``None`` holds nothing.
    """
    ties = _class_ties(child_structure, zero, extra_ties, ip)
    hold = () if extra_ties is None else _cell_hold(ip)
    out = [("flat", *_fit(child_structure, instrument, data, plan, ties,
                          limits, hold, carried, ip))]
    if len(owners) < 2:
        return out
    for keep in owners:
        reduced = _keep_only(child_structure, owners, keep, ip)
        cut_ties = _class_ties(reduced, zero, extra_ties, ip)
        leg, _first = _fit(reduced, instrument, data, plan, cut_ties, limits,
                           hold, carried, ip)
        released = _release(leg.fitted_structure, child_structure, ip)
        # a coordinate follows a variable from where the two stand together,
        # so the leg's structure goes with the leg's variables
        out.append((f"{keep} only, then released",
                    *_fit(released, instrument, data, plan, ties, limits, hold,
                          carried.at(leg), ip)))
    return out


def _best_start(starts, ip: int = 0):
    """The lowest-χ² start, how many starts there were, and the distinct
    minima they reached (:func:`_distinct_minima`), lowest χ² first.

    Every start ends with the same free set on the same data, so the absolute
    weighted residual sum of squares compares them directly — this is one model
    at several minima, not two models.
    """
    ranked = sorted(starts, key=lambda s: _chi2_absolute(s[2].statistics))
    return ranked[0], len(starts), _distinct_minima(ranked, ip)


def _start_moduli(structure, ip: int = 0) -> tuple[tuple[str, float], ...]:
    """Every moment-carrying site's |m| in a fitted structure, in atom order."""
    from ..crystallography.magnetic.operators import moment_magnitude

    phase = structure.phases[ip]
    cell = tuple(float(getattr(phase.cell, k).value)
                 for k in ("a", "b", "c", "alpha", "beta", "gamma"))
    return tuple((a.label, moment_magnitude(a.moment.values(), cell))
                 for a in phase.atoms if a.moment is not None)


def _start_esds(ref, result, ip: int = 0) -> dict[str, float | None]:
    """Every moment-carrying site's |m| esd at a start's stop, by label, from
    the report's own moment arm (:func:`_moment_rows`) at the windows the
    start was ranked on."""
    rows, _n, _pairs = _moment_rows(ref, result, ref.fitted_structure, ip)
    return {row.label: row.esd for row in rows}


def _start_sites(ref, result, ip: int = 0
                 ) -> tuple[tuple[str, float, float | None], ...]:
    """Every moment-carrying site's (label, |m|, esd) at a start's stop."""
    esds = _start_esds(ref, result, ip)
    return tuple((label, m, esds.get(label))
                 for label, m in _start_moduli(ref.fitted_structure, ip))


def _same_minimum(a, b) -> bool:
    """Whether two starts' sites are one minimum reached twice.

    On every site, |m_a − m_b| ≤ :data:`SOLVE_MINIMUM_MODULUS_SIGMA` ×
    √(σ_a² + σ_b²), each |m| read no lower than ``MOMENT_FLOOR_MU_B`` (a
    moment the fit removed is at the floor whatever digit it stopped on).  A
    site without a finite esd at either start agrees only when both read the
    floor; a modulus that is not a number never agrees.
    Starts of one trial carry the same sites in the same order; a pair that
    does not is two minima, never one.
    """
    if [site[0] for site in a] != [site[0] for site in b]:
        return False
    return all(_site_agrees(m_a, s_a, m_b, s_b)
               for (_label, m_a, s_a), (_label_b, m_b, s_b) in zip(a, b))


def _site_agrees(m_a, s_a, m_b, s_b) -> bool:
    """Whether one site's |m| at two stops is one value, by
    :func:`_same_minimum`'s test for a single site."""
    m_a, m_b = max(m_a, MOMENT_FLOOR_MU_B), max(m_b, MOMENT_FLOOR_MU_B)
    measured = (s_a is not None and s_b is not None
                and math.isfinite(s_a) and math.isfinite(s_b))
    if not measured:
        return m_a <= MOMENT_FLOOR_MU_B and m_b <= MOMENT_FLOOR_MU_B
    return abs(m_a - m_b) <= SOLVE_MINIMUM_MODULUS_SIGMA * math.hypot(s_a, s_b)


def _distinct_minima(ranked, ip: int = 0) -> tuple[MomentMinimum, ...]:
    """The distinct minima of starts already sorted by χ², lowest first.

    Each start joins the first minimum, in χ² order, whose best start's sites
    it matches (:func:`_same_minimum`), or opens a new one.  So every
    minimum's moduli, esds and χ² are its best start's, and the first minimum
    is the one :func:`_best_start` picks.
    """
    groups: list[tuple[list[str], list[float], tuple]] = []
    for name, ref, result in ranked:
        sites = _start_sites(ref, result, ip)
        chi2 = float(_chi2_absolute(result.statistics))
        for names, chi2s, kept in groups:
            if _same_minimum(kept, sites):
                names.append(name)
                chi2s.append(chi2)
                break
        else:
            groups.append(([name], [chi2], sites))
    return tuple(MomentMinimum(
        starts=tuple(names), chi2=chi2s[0],
        moduli=tuple((label, m) for label, m, _s in sites),
        esds=tuple((label, s) for label, _m, s in sites),
        start_chi2=tuple(chi2s))
        for names, chi2s, sites in groups)


@dataclass(frozen=True)
class _ClassStops:
    """The places one class's starts stopped, with what :func:`_minima_tie`
    needs to judge them: kept until the ranking has said whether the class is
    in play."""

    minima: tuple[MomentMinimum, ...]
    #: a start's name → its fitted structure and status
    stops: Mapping[str, tuple[Structure, str]]
    #: the parent sites carrying a moment
    owners: tuple[str, ...]
    n_points: int
    #: the N/f² the class's nuclear reference charges, the dBIC column's
    reference_count: float
    #: f of the class's own lowest minimum, ``None`` where that fit gave none
    inflation: float | None
    #: the class's ``MOMENT_PAIR_DEGENERATE`` rows
    degenerate: Sequence[Diagnostic] = ()
    #: what the message opens with (:func:`_class_name`)
    name: str = "class 0"
    #: whether these are the descent audit's refit and not a listed trial's
    refit: bool = False
    #: which phase carries the moments
    phase: int = 0

    @property
    def count(self) -> float:
        """The observations a gap between two stops charges: N/f² of the
        class's own lowest minimum, or the reference's where it has no f.

        Every stop is one model, so the noise that matters is what that model
        leaves.  The reference's f carries the magnetic misfit no trial has."""
        from ..optimize.statistics import effective_sample_size

        if self.inflation is None:
            return self.reference_count
        return effective_sample_size(self.n_points, self.inflation)


def _minima_tie(cls: _ClassStops, tie_width: float) -> Diagnostic | None:
    """``MOMENT_MINIMA_TIED``: the places one class's starts stopped within
    ``tie_width`` ΔBIC of its lowest, with the range each modulus spans over
    them and none picked (#1424), or ``None``.

    Every minimum is the same model with the same free count, so a gap is
    N_eff·ln(χ²_b/χ²_a) (:func:`rietx.report.layer2.delta_bic` with nothing
    added) at :attr:`_ClassStops.count`, read against the same tie width the
    ranking's classes are (:data:`SOLVE_TIE_DELTA_BIC` by default).

    The warning is raised where any two places differ on two or more parent
    sites (``owners``, :func:`_moment_owner`), whichever is lowest, and then
    lists every place within the width, the lowest first.  A difference on one
    site only is one moment the class leaves open, and is left to the record
    and the ``n_minima`` caveat.  Sites are the parent's since k ≠ 0 splits one
    parent site into child atoms whose moduli are tied to one another; where
    they are not tied, a swap between two of them is not reported.  A site
    with an esd at one place differs only by that esd, one at the floor counts
    as exact, and one with no esd differs unless the difference prints as 0.00
    (:func:`_site_agrees`).

    **Whether two close places are one assignment is not tested.**  A tilt the
    pattern barely sees adds to |m| and is in no esd, so two starts of one
    assignment can stop up to 6 combined esds apart on both sites, and so can
    two nearly equal moments exchanged.  The range is as wide as the places are
    apart in either case, so a narrow one reads as the small matter it is.

    Where exactly two parent sites differ, |m_a + m_b| and |m_a − m_b| are
    computed at **each** place from its own signed crystal-axis components
    under its own cell, and given only where all of them agree: two sites
    related by a translation that leaves |F_m|² invariant at equal Biso do, and
    two sites that tie for another reason need not.  They come without an esd,
    and the message says so: a direction the pattern barely determines moves
    them at every place alike, most where the smaller of the two is near zero.
    They are withheld where the two sites are one of the class's
    ``MOMENT_PAIR_DEGENERATE`` pairs (``degenerate``), of which the pattern
    measures the quadrature sum and nothing else.
    No claim is made that the list is complete or that the range holds the true
    moduli, since only the places a start reached are on it.
    """
    from ..crystallography.magnetic.operators import moment_magnitude
    from ..report.layer2 import delta_bic

    minima, stops, owners = cls.minima, cls.stops, cls.owners
    listed = [(m, delta_bic(m.chi2, minima[0].chi2, cls.n_points, 0,
                            n_effective=cls.count)) for m in minima]
    # a χ² that is not positive leaves the gap undefined, which is no tie
    listed = [(m, gap) for m, gap in listed
              if gap is not None and gap <= tie_width]

    def esds_of(entry) -> dict[str, float]:
        """Each measured |m|'s esd, 0 for a moment at the floor."""
        moduli, out = dict(entry.moduli), {}
        for label, s in entry.esds:
            if moduli[label] <= MOMENT_FLOOR_MU_B:
                out[label] = 0.0
            elif s is not None and math.isfinite(s):
                out[label] = s
        return out

    def differing(a, b) -> set[str]:
        """The labels whose |m| differs between two places."""
        esd_a, esd_b, m_b = esds_of(a), esds_of(b), dict(b.moduli)
        out = set()
        for label, m in a.moduli:
            if label in esd_a and label in esd_b:
                same = _site_agrees(m, esd_a[label], m_b[label], esd_b[label])
            else:
                esd = esd_a.get(label, esd_b.get(label, 0.0))
                same = (round(abs(m - m_b[label]), 2) == 0
                        or _site_agrees(m, esd, m_b[label], 0.0))
            if not same:
                out.add(label)
        return out

    def owner_of(label) -> str:
        return _moment_owner(label, owners) or label

    apart = [differing(a, b) for k, (a, _g) in enumerate(listed)
             for b, _h in listed[k + 1:]]
    if not any(len({owner_of(x) for x in labels}) >= 2 for labels in apart):
        return None

    # the atoms that differ somewhere in the set, by parent site in atom order
    moved = set().union(*apart)
    atoms: dict[str, list[str]] = {}
    for label, _m in listed[0][0].moduli:
        atoms.setdefault(owner_of(label), []).append(label)
    differ = {owner: [x for x in labels if x in moved]
              for owner, labels in atoms.items() if moved & set(labels)}

    def named(texts: list[dict[str, str]]) -> list[tuple[str, str]]:
        """What names each value: the parent site where all its atoms read the
        same in every one of ``texts``, else the atom.  Labels of the first."""
        out = []
        for owner, labels in differ.items():
            one = labels == atoms[owner] and all(
                len({text[label] for label in labels}) == 1 for text in texts)
            out += [(owner, labels[0])] if one else [(x, x) for x in labels]
        return out

    sizes = [{label: f"{m:.2f}" for label, m in entry.moduli}
             for entry, _gap in listed]

    def sized(entry, label) -> str:
        m, esd = dict(entry.moduli)[label], dict(entry.esds)[label]
        if m <= MOMENT_FLOOR_MU_B:
            return "0.00"
        if esd is None or not math.isfinite(esd):
            return f"{m:.2f} (no esd)"
        return f"{m:.3f} ± {esd:.3f}"

    def place(entry, gap, size) -> str:
        where = f"from {entry.starts[0]!r}, " + (
            "the lowest" if entry is minima[0] else
            f"{gap:.2f} BIC worse than the lowest")
        status = stops[entry.starts[0]][1]
        if status != "converged":
            where += f"; this start stopped at {status!r}"
        return (", ".join(f"{name} {sized(entry, label)}" for name, label in
                          named([size])) + f" μ_B ({where})")

    def span(label) -> str:
        values = [dict(entry.moduli)[label] for entry, _gap in listed]
        digits = 2 if f"{min(values):.2f}" != f"{max(values):.2f}" else 3
        return f"{min(values):.{digits}f} to {max(values):.{digits}f}"

    def one_modulus(entry) -> bool:
        """Whether each differing parent site has one measured |m| here."""
        moduli, esds = dict(entry.moduli), esds_of(entry)
        return all(label in esds and _site_agrees(
            moduli[labels[0]], esds.get(labels[0]), moduli[label], esds[label])
            for labels in differ.values() for label in labels)

    def sum_and_difference(entry, a, b) -> tuple[float, float]:
        phase = stops[entry.starts[0]][0].phases[cls.phase]
        cell = tuple(float(getattr(phase.cell, k).value)
                     for k in ("a", "b", "c", "alpha", "beta", "gamma"))
        m = {x.label: x.moment.values() for x in phase.atoms
             if x.moment is not None}
        return tuple(moment_magnitude([x + sign * y for x, y in zip(m[a], m[b])],
                                      cell) for sign in (1, -1))

    first = stops[listed[0][0].starts[0]][0].phases[cls.phase].atoms
    paths = {atom.label: f"{base}.moment.dof0" for atom, base in
             zip(first, _atom_paths.bases(cls.phase, first), strict=True)}
    owner_at = {path: owner_of(label) for label, path in paths.items()}
    quadrature = any({owner_at.get(path) for path in d.where} == set(differ)
                     for d in cls.degenerate)

    message = (f"{cls.name}: {len(listed)} places where the starts stopped have a "
               f"χ² within the tie width of {tie_width:.1f} BIC of the lowest, and "
               f"over them the moduli span "
               + ", ".join(f"{name} {span(label)}" for name, label in named(sizes))
               + " μ_B. The places: "
               + "; ".join(place(m, gap, size) for (m, gap), size in
                           zip(listed, sizes)) + ". ")
    a, b = [labels[0] for labels in differ.values()][:2]
    pairs = []
    if len(differ) == 2 and not quadrature and all(one_modulus(m) for m, _gap in listed):
        pairs = [sum_and_difference(m, a, b) for m, _gap in listed]
        esds = [math.hypot(esds_of(m)[a], esds_of(m)[b]) for m, _gap in listed]
        if any(abs(x - y) > SOLVE_MINIMUM_MODULUS_SIGMA
               * math.hypot(esds[i], esds[j])
               for j, pair in enumerate(pairs) for i in range(j)
               for x, y in zip(pairs[i], pair)):
            pairs = []
    if pairs:
        plus, minus = (f"{min(x):.2f}" + (
            "" if f"{min(x):.2f}" == f"{max(x):.2f}" else f" to {max(x):.2f}")
            for x in zip(*pairs))
        message += (f"Within {SOLVE_MINIMUM_MODULUS_SIGMA:g} combined esds they "
                    f"agree on the vector sum |m({a}) + m({b})| = "
                    f"{plus} and difference |m({a}) − m({b})| = {minus} μ_B. "
                    f"No esd is given for these two: where the pattern barely "
                    f"determines a moment's direction, a small tilt changes "
                    f"both, and a true value near zero reads too large. ")
    elif quadrature:
        message += ("Their quadrature sum is determined, as "
                    "MOMENT_PAIR_DEGENERATE gives it. ")
    message += ("Quote the places together, never one alone: the moduli of one "
                "place belong together. The range leaves out the esds, and the "
                "true moduli can lie outside it, since only places a start "
                "reached are known. Whether two close places are one assignment "
                "is not tested. ")
    if cls.inflation is None:
        message += (f"ΔBIC here counts {cls.count:.0f} observations, as the "
                    f"dBIC column does: this class's fit gave no esds to count "
                    f"its own by. ")
    else:
        message += (f"ΔBIC here counts {cls.count:.0f} observations, N/f² of "
                    f"this class's own fit, not the {cls.reference_count:.0f} "
                    f"of the dBIC column, which are the nuclear reference's. ")
    message += ("These places are the refit MAGNETIC_SUBGROUP_PREFERRED "
                "compares with the winner, not the fit in this class's own "
                "row." if cls.refit else
                "Any moments the solution reports for this class continue from "
                "the lowest place, picked by χ² alone.")
    return Diagnostic(
        level="warning", code="MOMENT_MINIMA_TIED", message=message,
        where=[paths[label] for labels in differ.values() for label in labels],
        value=listed[1][1])


def _dead_globs(plan, result) -> tuple[str, ...]:
    """Stage free-list globs with nothing free at the fit's end — reported, never silent.

    A ``Stage`` entry matching no parameter is accepted without a word, and the
    two ways that happens are a typo and a term this pattern's forward model
    does not read, which changes Rwp in no digit.  In a
    ranking that is not a wasted line: it makes the models that were compared
    differ from the ones the caller believes were compared, so it goes in the
    answer's caveats.
    """
    freed = [p.path for p in result.parameters if p.vary]
    dead = []
    for stage in plan.stages:
        for glob in stage.turn_on:
            if not any(fnmatch.fnmatchcase(path, glob) for path in freed):
                dead.append(glob)
    return tuple(dict.fromkeys(dead))


def _moment_rows(ref, result, structure, ip: int = 0
                 ) -> tuple[tuple[MomentRow, ...], int, tuple[Diagnostic, ...]]:
    """Phase ``ip``'s rows of the report's moment arm, how many of its moment
    DOFs stayed free, and any ``MOMENT_PAIR_DEGENERATE`` diagnostic the pairing
    found.  A carried phase's own moments are not this class's answer."""
    from ..report.magnetic import analyse_moments, moment_pair_diagnostics
    from .cosited_support import live_position_nulls

    n_moment = sum(1 for p in result.parameters
                   if _is_moment_of(p.path, ip) and p.vary)
    # ``analyse_moments`` rather than ``ref.report()``: this is the one arm the
    # workflow needs and a whole Layer-0/1/2 report per trial would cost more
    # than the fit that produced it.  WP-1327's own writer either way — the
    # ``supported`` ratio, the held directions and the degenerate pairing are not
    # recomputed here.

    evidence = analyse_moments(
        ref._model, _values_of(ref), structure,
        held=list(result.stages[-1].held) if result.stages else [],
        held_reach=(result.stages[-1].held_reach if result.stages else None),
        esd={p.path: p.stderr for p in result.parameters
             if p.stderr is not None},
        correlations=_moment_correlations(ref, result, ip),
        covariance=_live_covariance(ref, result),
        nulls=live_position_nulls(ref, result))
    evidence = [e for e in evidence if _is_moment_of(e.path, ip)]
    rows = [
        MomentRow(label=e.atom, ion=e.ion, magnitude=float(e.magnitude),
                  esd=None if e.magnitude_esd is None
                  else float(e.magnitude_esd),
                  crystalaxis=tuple(float(v) for v in e.crystalaxis),
                  supported=e.supported,
                  unmeasured_directions=tuple(e.unmeasured_directions),
                  paired_with=tuple(e.paired_with),
                  paired_magnitude=e.paired_magnitude,
                  paired_magnitude_esd=e.paired_magnitude_esd,
                  cosited_with=tuple(e.cosited_with),
                  cosited_magnitude=e.cosited_magnitude,
                  cosited_magnitude_esd=e.cosited_magnitude_esd,
                  cosited_esd_excludes=tuple(e.cosited_esd_excludes),
                  cosited_delta_chi2_zero=e.cosited_delta_chi2_zero)
        for e in evidence]
    return tuple(rows), n_moment, tuple(moment_pair_diagnostics(evidence))


def _class_name(class_index: int, k) -> str:
    """``class N``, with the propagation vector when it is not Γ."""
    name = f"class {class_index}"
    if any(Fraction(str(c)) != 0 for c in k or ()):
        name += " (k = (" + ", ".join(str(c) for c in k) + "))"
    return name


def _named_for_class(diagnostics, class_index: int, k) -> tuple[Diagnostic, ...]:
    """``diagnostics`` of one class's moment rows, each message opening with the
    class (and the propagation vector when it is not Γ) it came from.

    The solution carries the pairs of **every** class of every k tried, and a
    pair's ``where`` is two parameter paths that two classes share, so without
    the class a pair found for a rival reads as the winner's (#742)."""
    where = _class_name(class_index, k)
    return tuple(d.model_copy(update={"message": f"{where}: {d.message}"})
                 for d in diagnostics)


def _moment_correlations(ref, result, ip: int = 0):
    """The correlated pairs the degenerate-pair fold reads: every pair of free
    moment moduli, with ρ taken from the covariance their σ's came from.

    The fold multiplies ρ by the two rows' esds, and the pair esd is a
    cancellation of order (1 − |ρ|), so ρ and the σ's must come from one
    compile — the answer-producing stage's, which
    :attr:`~rietx.Refinement._answer_covariance` keeps beside the result.

    **Two sources this used to read, and why neither is enough.**
    ``identifiability.top_correlations`` is final-stage but only the worst
    :data:`~rietx.optimize.identifiability.TOP_CORRELATIONS_K` pairs of the
    whole fit, and a fit that also frees coordinates (or a child cell with
    exactly degenerate Biso twins) can fill every slot with ρ = 1 pairs:
    measured on a two-Co-site entry of issue #458's MAGNDATA sweep with the
    coordinates free, the moment pair at ρ = −1.000 was absent from the list
    and the fold never ran.  The stored ``HIGH_CORRELATION``/``FLAT_DIRECTION``
    findings carry such a pair, but ``_dedup_high_correlations`` keeps the
    **worst |ρ| across every stage** ("flagged in stages: moment, all"), and an
    earlier stage, with fewer parameters free, typically has the larger |ρ|.
    Measured on Cr₂WO₆ at 150 K (the tree's tutorial data, review of #592):
    the moment stage's ρ = −0.99821 against the final stage's −0.98591, and
    the final σ's with the moment stage's ρ gave a pair esd of 0.089 μ_B where
    the final stage's own covariance gives 0.247 — a 2.8× error toward false
    support.  So neither is read for a moment pair.

    Only **free** moduli are paired: a tied row shares its source's column and
    would correlate at ±1 by construction, which is a tie and not a powder
    degeneracy.  ``None`` when the fit kept no covariance (no esds, or
    ``ref`` holds another result's), exactly as before: a fit whose
    covariance was not measured reports each modulus on its own.

    A free modulus with no esd because a discarded direction touched it
    (WP-2219) is paired too, its ρ read through the pseudo-inverse's own
    esds (the kept tuple's discarded subspace, WP-2230): the pair's fold then
    asks whether the quadrature sum is determined.
    """
    from ..schemas.results import CorrelationPair

    kept = _live_covariance(ref, result)
    if kept is None:
        return None
    _result, table, theta, stderr_internal, correlation = kept[:5]
    discarded = kept[5] if len(kept) > 5 else None
    free = set(getattr(table, "free_paths", ()) or ())
    paths = [p.path for p in result.parameters
             if p.vary and _is_moment_of(p.path, ip) and p.path.endswith(".dof0")
             and (p.stderr is not None
                  or (discarded is not None and p.path in free))]
    if len(paths) < 2:
        return None
    extra = {} if discarded is None else {"discarded": discarded}
    cov = table.physical_covariance(theta, stderr_internal, correlation, paths,
                                    **extra)
    var = np.diag(cov)
    pairs = []
    for i in range(len(paths)):
        for j in range(i + 1, len(paths)):
            if var[i] > 0.0 and var[j] > 0.0:
                pairs.append(CorrelationPair(
                    path_a=paths[i], path_b=paths[j],
                    rho=float(cov[i, j] / math.sqrt(var[i] * var[j]))))
    return pairs or None


def _live_covariance(ref, result):
    """``ref._answer_covariance`` when it is ``result``'s and carries esds,
    else ``None``."""
    kept = getattr(ref, "_answer_covariance", None)
    if kept is None or kept[0] is not result or kept[3] is None:
        return None
    return kept


def _values_of(ref):
    """The decoded parameter values of a refinement's fitted state."""
    from ..params.vector import ParameterTable

    table = ParameterTable(ref.structure, ref.instrument)
    return table.decode(table.x0())


def _chi2_absolute(stats) -> float:
    """The weighted residual sum of squares ``delta_bic`` wants.

    ``Statistics.chi2`` is the reduced χ² and the two models have different P,
    so dividing by their own degrees of freedom first would fold a second,
    unwanted ratio into the comparison.  The same reasoning, and the same
    arithmetic, as ``indexing.extinction._chi2_absolute``; imported rather than
    rewritten so the package keeps one form.
    """
    from ..indexing.extinction import _chi2_absolute as absolute

    return absolute(stats)


def _solve_inflation(result) -> float | None:
    """The Bérar-Lelann factor ``result``'s solve multiplied its esds by.

    Read off a row, because the result carries the solve's factor nowhere
    else: ``RefinedParameter.stderr_uncorrected`` is ``stderr`` divided by
    ``LSQOutcome.esd_inflation``, so their ratio on any row is that factor to
    rounding.  ``Statistics.esd_inflation`` is not it: it is measured again on
    the result's own compile, and differs by up to 4 % (WP-2002, B4).
    ``None`` where no row carries both esds, as on a fit with no covariance.
    """
    for row in result.parameters:
        if row.stderr is not None and row.stderr_uncorrected:
            return row.stderr / row.stderr_uncorrected
    return None


def _effective_count(result) -> float:
    """N/f², the observation count a ΔBIC against ``result`` charges.

    N is the fitted channel count and f is :func:`_solve_inflation`, the
    restricted fit's factor, as :func:`rietx.report.compare_freed` takes it.
    Every trial measured against one nuclear reference therefore charges one
    count, so their ΔBICs rank on one scale (issue #270; WP-2002, B12).
    """
    from ..optimize.statistics import effective_sample_size

    return effective_sample_size(int(result.statistics.n_points),
                                 _solve_inflation(result))


def _within_k_offset_margin(satellite_score: dict, reference_k, candidate_k,
                            margin: float = SOLVE_K_OFFSET_MARGIN_DEG) -> bool:
    """Whether ``candidate_k`` is close enough to ``reference_k`` on the
    satellite step alone to be worth its own full trial refinement.

    Both keys index ``satellite_score`` (a ``k -> SatelliteCandidate`` map,
    e.g. ``solve_magnetic``'s own, built only on the "satellite ranking"
    route).  ``False`` whenever either k was not scored at all — a route with
    no satellite scoring (a given ``k=``, or the k = 0 forbidden-lattice-point
    signature) never has a second k to compare against in the first place.
    """
    ref, cand = satellite_score.get(reference_k), satellite_score.get(candidate_k)
    if ref is None or cand is None:
        return False
    if ref.worst_offset_deg is None or cand.worst_offset_deg is None:
        return False
    return (cand.matched == ref.matched
            and abs(cand.worst_offset_deg - ref.worst_offset_deg) <= margin)


def _eligible_trials(trials) -> list["MagneticTrial"]:
    """Every trial ``_rank`` would let compete for the win: refined to a
    converged fit, a supported moment, ΔBIC > 0.

    The one definition of "eligible" in this module — :func:`_rank`,
    :func:`_best_eligible_delta_bic` and :attr:`MagneticSolution.margin` all
    call this rather than repeating the filter, because the
    three had drifted apart once already (issue #390): a caller
    reading ``trials[1]`` as "the runner-up" without checking eligibility can
    land on a *disqualified* trial whose raw ΔBIC is not penalised by
    whatever excluded it and can exceed the true winner's — see
    :attr:`MagneticSolution.margin`'s docstring for the measured case.
    """
    return [t for t in trials if t.status == "refined" and _converged(t)
           and t.supported and t.delta_bic is not None and t.delta_bic > 0.0]


def _converged(trial) -> bool:
    """Whether a refined trial's fit, and the nuclear reference its ΔBIC is
    measured against, reached a minimum (``fit_status``, ``reference_status``)."""
    return trial.stopped_short is None


def _budget_rivals(trials, floor: float) -> list["MagneticTrial"]:
    """Trials kept out of the ranking only by a budget stop, whose ΔBIC would
    have put them above ``floor`` — the ones a converged fit could have made
    the winner or a tie, so the ranking must not be read without them."""
    return [t for t in trials if t.status == "refined" and not _converged(t)
            and t.supported and t.delta_bic is not None
            and t.delta_bic > max(floor, 0.0)]


def _blocking_rivals(trials, tie_width: float) -> list["MagneticTrial"]:
    """The budget-stopped trials that turn the ranking into an abstention: the
    ones :func:`_rank` names in its reason."""
    best = _best_eligible_delta_bic(trials)
    return _budget_rivals(trials, 0.0 if best is None else best - tie_width)


def _in_play(trials, tied, tie_width: float) -> list["MagneticTrial"]:
    """The classes of one k that its ranking leaves a reader to weigh: the
    best and those tied with it, or on a budget abstention, which ties nothing,
    the leader and the rivals :func:`_rank` names.  Empty where nothing is
    eligible.  ``solve_magnetic`` adds the best class of an unseparated k, and
    :func:`_descend` judges a subgroup it prefers."""
    if tied:
        return [t for t in trials if t.class_index in tied]
    leader = sorted(_eligible_trials(trials), key=lambda t: -t.delta_bic)[:1]
    return leader + _blocking_rivals(trials, tie_width)


def _best_eligible_delta_bic(trials) -> float | None:
    """The best ΔBIC among one k's eligible trials, or ``None``.

    "Eligible" matches :func:`_rank` exactly (refined and converged, a
    supported moment, ΔBIC > 0) so a k with no eligible class here is exactly a k ``_rank``
    itself would report as having no winner.
    """
    eligible = [t.delta_bic for t in _eligible_trials(trials)]
    return max(eligible) if eligible else None


def _score_k_trials(k_runs: list[tuple[tuple, list["MagneticTrial"]]],
                    satellite_score: dict, k_tie_width: float, phase_name: str):
    """Rank the k's the walk actually refined against each other (by their
    own best eligible ΔBIC — see :func:`_best_eligible_delta_bic`), and build
    the reporting ``k_trials`` adds: the winning ``(kk, trials)`` pair to carry into
    :func:`_rank`, one :class:`KTrialSummary` per k tried, any
    ``K_VECTOR_UNSEPARATED`` diagnostic, and the caveat sentence(s) saying
    which k won and by how much (or that only one reached an eligible class).

    A k with no eligible class sorts last, never first — the winner is always
    a k that produced *something*, when any did — and among such k's the one
    with more *refined* classes comes first, so a k whose every class refused
    never speaks for a k that was fitted.  Only then does the first walked win
    (Python's sort is stable, and ``k_runs`` is in walk order).
    """
    scored = [(k_i, trials_i, _best_eligible_delta_bic(trials_i))
              for k_i, trials_i in k_runs]
    # a k that refined something outranks one whose every class refused, even
    # when neither reached an eligible class: its verdict is about the data,
    # the other's about what could be modelled
    scored.sort(key=lambda row: (
        row[2] if row[2] is not None else -math.inf,
        sum(1 for t in row[1] if t.status == "refined")), reverse=True)
    kk, trials, _ = scored[0]

    def _label(k_i) -> str:
        return "(" + ", ".join(str(c) for c in k_i) + ")"

    k_trial_rows = tuple(
        KTrialSummary(
            k=tuple(str(c) for c in k_i),
            matched=(satellite_score[k_i].matched
                    if k_i in satellite_score else None),
            worst_offset_deg=(satellite_score[k_i].worst_offset_deg
                              if k_i in satellite_score else None),
            best_delta_bic=score,
            n_refined=sum(1 for t in trials_i if t.status == "refined"))
        for k_i, trials_i, score in scored)

    diagnostics: list[Diagnostic] = []
    caveats: list[str] = []
    if len(scored) > 1:
        top, runner = scored[0], scored[1]
        if top[2] is not None:
            if runner[2] is not None:
                gap = top[2] - runner[2]
                caveats.append(
                    f"k = {_label(top[0])} won over k = {_label(runner[0])} by "
                    f"{gap:.1f} BIC ({top[2]:.1f} against {runner[2]:.1f})")
                if gap <= k_tie_width:
                    diagnostics.append(Diagnostic(
                        level="info", code="K_VECTOR_UNSEPARATED",
                        message=(
                            f"k = {_label(top[0])} (ΔBIC {top[2]:.1f}) and "
                            f"k = {_label(runner[0])} (ΔBIC {runner[2]:.1f}) "
                            f"are within {k_tie_width:.1f} BIC of each other, "
                            "and the satellite step could not separate them "
                            "either."),
                        where=[f"phases.{phase_name}"], value=gap))
            else:
                caveats.append(
                    f"k = {_label(top[0])} was the only one of {len(scored)} "
                    f"tried k's to reach an eligible class "
                    f"(ΔBIC {top[2]:.1f})")
    return kk, trials, k_trial_rows, tuple(diagnostics), tuple(caveats)


def _n_k_tried(k_runs) -> int:
    """How many of the k's walked so far were actually *tried*: a k whose
    every class refused ran no fit and uses up no ``k_trials`` slot."""
    return sum(1 for _k, ts in k_runs
               if any(t.status == "refined" for t in ts))


def _reported_reference(reference_of, references, kk, ordered, tied=()):
    """The nuclear reference the reported ``nuclear_*`` numbers come from.

    The one the **leading trial** was measured against: ``kk`` is the winning
    k and ``ordered[0]`` the winner.  On a ΔBIC tie the tied classes lead the
    list fewest moment parameters first (WP-2002, 2026-10-20), so the lead is
    the tied class with the highest ΔBIC, the one ``ordered[0]`` was before
    that order.  Taking the first child cell's reference that was built instead
    reports the losing k's numbers whenever two k's have different child cells
    and the second wins.  Falls back to any reference built at ``kk``, then to
    any at all, and is ``None`` only when none was.
    """
    lead = ordered[0] if ordered else None
    if len(tied) > 1:
        lead = max((t for t in ordered if t.class_index in tied
                    and t.delta_bic is not None),
                   key=lambda t: t.delta_bic, default=lead)
    reference = (reference_of.get((kk, lead.class_index))
                 if lead is not None else None)
    if reference is None:
        reference = next((v for (k_i, _i), v in reference_of.items()
                          if k_i == kk), None)
    if reference is None:
        reference = next(iter(references.values()), None)
    return reference


def _rank(trials: list[MagneticTrial], tie_width: float):
    """ΔBIC, and abstain on a tie, the tie listed fewest parameters first.

    Nothing breaks a ΔBIC tie (WP-2002).  The magnetic-only R is reported in
    an abstention's reason and decides nothing: the 2 % R gap that once broke
    a tie was chosen, never measured (B12).  Nor does the moment-parameter
    count, which the ΔBIC already charges at ln N_eff a parameter; it orders
    the tied classes, the order of the highest-symmetry convention, and the
    reason names it (ruled 2026-10-20).  Returns ``(ordered trials, tied class indices, verdict, reason)``.  Every
    trial is in the returned order, refusals and unsupported models included,
    because a ranked list is published whole; only the *eligible* ones — a
    refined fit that converged, a supported moment and evidence in favour of
    the fuller model — can win or tie.  A trial kept out only by a budget stop
    (:func:`_budget_rivals`) whose ΔBIC would have reached the winner's tie
    width, or would have been the only eligible one, makes the answer an
    abstention: the budget, not the data, would otherwise have decided.
    """
    def parsimony(t: MagneticTrial) -> int:
        """The count parsimony is about: the whole model's moment dimension,
        the count its ΔBIC charges (:attr:`MagneticTrial.n_moment_parameters`).

        **Not** ``free_amplitudes``, which is the *representative site's*
        family size.  On a parent with several magnetic sites the two differ —
        Ba₆Co₆'s classes each show one amplitude per site and three sites — and
        ranking by the per-site number would compare models by a quantity that
        is not the number of parameters either of them spends.
        """
        return (t.n_moment_parameters if t.status == "refined"
                else t.free_amplitudes)

    def key(t: MagneticTrial):
        return (-(t.delta_bic if t.delta_bic is not None else -math.inf),
                parsimony(t), t.bns_number)

    eligible = _eligible_trials(trials)
    chosen = {id(t) for t in eligible}
    rest = [t for t in trials if id(t) not in chosen]
    eligible.sort(key=key)
    rest.sort(key=lambda t: (t.status != "refined",
                             -(t.delta_bic if t.delta_bic is not None
                               else -math.inf)))
    ordered = eligible + rest
    rivals = _blocking_rivals(trials, tie_width)
    if rivals:
        names = ", ".join(f"class {t.class_index} ({t.label}, ΔBIC "
                          f"{t.delta_bic:.1f}, {t.stopped_short})"
                          for t in rivals)
        return (tuple(ordered), (), "abstained",
                f"{len(rivals)} trial fit(s) stopped short of a minimum after "
                f"{SOLVE_MAX_CONTINUATIONS} continuations of the iteration "
                f"budget and would have "
                f"{'tied or beaten the leader' if eligible else 'been eligible'}"
                f": {names}. Their ΔBIC is where the solver stopped, not a "
                f"measurement, so the ranking is not stated; raise the stages' "
                f"max_iter (plan=) and solve again")
    if not eligible:
        # Three different states reach "no winner", and saying the wrong one is
        # a diagnostic that is true of an intermediate state and false of the
        # reported one.  A refused candidate never had a modulus to test, so
        # "its moment did not survive the null test" would be a claim about a
        # fit that never ran.
        refined = [t for t in trials if t.status == "refined"]
        if trials and not refined:
            reasons = sorted({(t.refusal or "").split(":", 1)[-1].strip()[:160]
                              for t in trials})
            plural = "class" if len(trials) == 1 else "classes"
            return (tuple(ordered), (), "abstained",
                    f"none of the {len(trials)} candidate {plural} could be "
                    f"stated as a refinable model, so nothing was tested "
                    f"against the data — this is not a result about the "
                    f"specimen: {'; '.join(reasons)}")
        short = [t for t in refined if not _converged(t)]
        # said in the sentence, not only in the caveats: a verdict read off a
        # fit that stopped short is a statement about where the solver
        # stopped (the diagnostic-tense rule)
        stopped = ("" if not short else
                   f" ({len(short)} of the {len(refined)} stopped short of a "
                   f"minimum on the iteration budget, so for "
                   f"{'it' if len(short) == 1 else 'them'} this is where the "
                   f"solver stopped: "
                   + ", ".join(f"class {t.class_index}" for t in short) + ")")
        if refined and not any(t.supported for t in refined):
            from ..report.schemas import COSITED_SUPPORT_DELTA_CHI2
            from ..schemas.structure import MOMENT_FLOOR_MU_B

            # each moment by the number the gate reads: a position's zero-moment
            # refit (a co-sited row), a degenerate pair's quadrature sum, else
            # the modulus.  A row with no verdict was never put to the test, so
            # the sentence claims nothing about it (DESIGN-RULES Rule 4)
            def _verdict(m):
                return m.pair_supported if m.paired_with else m.supported

            rows = [m for t in refined for m in t.moments]
            failed = any(m.cosited_with and m.supported is False for m in rows)
            by_esd = not rows or any(
                not m.cosited_with and _verdict(m) is False for m in rows)
            tests = []
            if by_esd:
                tests.append(
                    "every modulus "
                    + ("that is alone on its position " if failed else "")
                    + "(and every degenerate pair's quadrature sum) is at its "
                    "floor or below MOMENT_SUPPORT_SIGMA of its own esd")
            if failed:
                tests.append(
                    "every tested mixed-occupancy position's moment is at its "
                    "floor or raises chi2 by no more than "
                    f"{COSITED_SUPPORT_DELTA_CHI2:g} × chi2_red × f^2 when it "
                    "is held at zero")
            # a position above the floor with no verdict was never tested (the
            # ruling on #1692), which is not the same as failing the test
            untested = sorted({
                m.label for m in rows
                if m.cosited_with and m.supported is None
                and (m.cosited_magnitude or 0.0) > MOMENT_FLOOR_MU_B})
            # a modulus (or pair) with no esd was never tested either; with
            # one, or such a position, "an unmagnetised pattern" claims more
            # than was measured
            n_noesd = sum(1 for m in rows
                          if not m.cosited_with and _verdict(m) is None)
            why = ("" if not tests else
                   f" — {', and '.join(tests)}"
                   + ("" if n_noesd or untested else
                      ", which is what an unmagnetised pattern looks like "
                      "under a magnetic model"))
            said = ("" if not untested else
                    f" (the mixed-occupancy position of {', '.join(untested)} "
                    f"was not tested: no zero-moment refit measured it, or the "
                    f"one that did found the fit stopped above its minimum, "
                    f"which the row's note points to; that is not the same as "
                    f"failing the test)")
            if n_noesd:
                said += (f" ({n_noesd} of the {len(rows)} moments had no esd "
                         f"(on the quadrature sum, for a degenerate pair) and "
                         f"{'was' if n_noesd == 1 else 'were'} not tested)")
            if (untested or n_noesd) and not tests:
                # nothing was put to the test, which is no result about the
                # specimen: an abstention (ruled by Mike, 2026-12-22, #2487)
                return (tuple(ordered), (), "abstained",
                        f"{len(refined)} candidate(s) refined and none was put "
                        f"to the support test{said}. This is not a result about "
                        f"the specimen{stopped}")
            return (tuple(ordered), (), "nothing to solve",
                    f"{len(refined)} candidate(s) refined and not one came "
                    f"back with a supported moment{why}{said}{stopped}")
        n_supported = sum(1 for t in refined if t.supported)
        return (tuple(ordered), (), "nothing to solve",
                f"{n_supported} of {len(refined)} refined candidate(s) came back "
                f"with a supported moment but none improved on the nuclear "
                f"model (every ΔBIC ≤ 0), so "
                f"the moment is buying no agreement and there is nothing here "
                f"a magnetic model explains{stopped}")
    best = eligible[0]
    tie = [t for t in eligible if best.delta_bic - t.delta_bic <= tie_width]
    if len(tie) == 1:
        return (tuple(ordered), (best.class_index,), "solved",
                f"class {best.class_index} ({best.label}) leads on ΔBIC by "
                f"{best.delta_bic - eligible[1].delta_bic:.1f} "
                f"({best.delta_bic:.1f} against {eligible[1].delta_bic:.1f}), "
                f"more than the tie width of {tie_width:.1f}"
                if len(eligible) > 1 else
                f"class {best.class_index} ({best.label}) is the only class "
                f"with a supported moment and evidence in its favour "
                f"(ΔBIC {best.delta_bic:.1f})")
    spread = best.delta_bic - tie[-1].delta_bic
    # the convention's order, fewest moment parameters first, ΔBIC after
    tie = sorted(tie, key=lambda t: (parsimony(t), -t.delta_bic, t.bns_number))
    in_tie = {id(t) for t in tie}
    ordered = tie + [t for t in ordered if id(t) not in in_tie]

    def r_mag(t: MagneticTrial) -> str:
        return "-" if t.r_magnetic is None else f"{t.r_magnetic:.3f}"

    names = ", ".join(f"class {t.class_index} ({t.label}, ΔBIC "
                      f"{t.delta_bic:.1f}, {parsimony(t)} moment parameter(s), "
                      f"R_mag {r_mag(t)})" for t in tie)
    return (tuple(ordered), tuple(t.class_index for t in tie), "abstained",
            f"{len(tie)} classes are tied: {names}. Their ΔBIC spread of "
            f"{spread:.1f} is inside the tie width of {tie_width:.1f}, and the "
            f"ΔBIC already charges each moment parameter, so neither the count "
            f"nor R_mag ranks them. This powder pattern does not choose between "
            f"them; a pattern to a smaller d, a single crystal, or a temperature "
            f"series (WP-1329) would. They are listed fewest moment parameters "
            f"first, the order of the convention that reports the highest "
            f"symmetry the data allow")


def _refuse_other_pattern(refinement, data, limits) -> None:
    """Refuse a pattern that is not the one the nuclear fit used (#2467).

    The starting model, the magnetic-only region and the residual the k step
    reads are the nuclear fit's; the trials run on ``data``.  So the channels
    ``data`` gives a fit inside ``limits`` (``project.fitted_mask``, the one
    authority for them) must be the fit's own, with the fit's counts, both
    exactly: a moved exclusion can keep the channel count and still shift the
    region's mask onto other channels.  σ is not compared.
    """
    from ..project import fitted_mask

    result = refinement.result_
    fit_x = np.asarray(result.two_theta, dtype=np.float64)
    fit_y = np.asarray(result.y_obs, dtype=np.float64)
    all_x = np.asarray(data.x(), dtype=np.float64)
    all_y = np.asarray(data.intensity, dtype=np.float64)
    mask = fitted_mask(data, limits)
    x, y = all_x[mask], all_y[mask]
    if np.array_equal(x, fit_x) and np.array_equal(y, fit_y):
        return
    given = dict(zip(all_x.tolist(), all_y.tolist()))
    fitted = dict(zip(fit_x.tolist(), fit_y.tolist()))
    shared = given.keys() & fitted.keys()
    changed = [a for a in shared if given[a] != fitted[a]]
    grid = np.union1d(all_x, fit_x)

    def spelled(channels) -> str:
        """The channels as 2θ ranges, each unbroken on the two grids together."""
        at = np.searchsorted(grid, np.sort(np.asarray(channels, dtype=np.float64)))
        runs = np.split(at, np.flatnonzero(np.diff(at) > 1) + 1)
        text = ", ".join(f"{grid[r[0]]:g}-{grid[r[-1]]:g}°" for r in runs[:3])
        return text + (f" and {len(runs) - 3} more ranges" if len(runs) > 3 else "")

    if not shared:
        what = "none of the fit's channels is in it"
    elif changed:
        what = (f"the counts differ on {len(changed)} of the {len(shared)} "
                f"channels the two share")
    else:
        # the ranges are read off the channels, not off the fit's regions: a
        # stage run since on another pattern leaves those as fit() set them
        lacks = [a for a in fitted if a not in given]
        cut = [a for a in fitted.keys() - set(x.tolist()) if a in given]
        extra = [a for a in x.tolist() if a not in fitted]
        what = "; ".join(said for channels, said in (
            (lacks, "it has no channel at {}, which the fit used"),
            (cut, "it leaves out {}, which the fit used"),
            (extra, "it gives {}, which the fit left out"),
        ) if channels for said in [said.format(spelled(channels))])
        what = f"the counts are the same and the channels differ: {what}"
        if cut or extra:
            what += (". data.excluded_regions sets what is left out, and so "
                     "does a σ ≤ 0")
    raise ValueError(
        f"solve_magnetic(): data is not the pattern the nuclear fit used: "
        f"{what}. Refit the nuclear model over this pattern, then solve.")


def _refuse_uncarried_phases(refinement, structure, phase: int) -> None:
    """Refuse, by name, a phase a trial cannot carry (#2485).

    The trials are Rietveld fits.  A Le Bail or Pawley fit gave every phase
    free reflection intensities and read none of its atoms, so a second phase
    fitted that way states no intensities for a trial to compute.  A phase
    that declares its own ``intensities`` (``"pawley"``, ``"extracted"``)
    inside a Rietveld fit is carried: a trial reads the declaration too.
    """
    others = [p.name for i, p in enumerate(structure.phases) if i != phase]
    if others and refinement._mode != "rietveld":
        names = ", ".join(repr(n) for n in others)
        raise ValueError(
            f"solve_magnetic(): the nuclear fit ran in {refinement._mode!r} "
            f"mode, which gave phase(s) {names} free reflection intensities. "
            f"Each trial is a Rietveld fit, so it would compute theirs from "
            f"their atoms instead. Fit the nuclear model in 'rietveld' mode, "
            f"then solve. A phase whose atoms are not known keeps free "
            f"intensities there with Phase.intensities = 'pawley'.")


# ---------------------------------------------------------------------------
# the call
# ---------------------------------------------------------------------------
def solve_magnetic(refinement, data, *, phase: int = 0,
                   sites: Sequence[str] | None = None,
                   species: Sequence[str] | None = None,
                   ion: str | dict[str, str] | None = None,
                   g: float | dict[str, float] | None = None,
                   k=None, top_k: int = SOLVE_TOP_K,
                   d_min: float = SOLVE_D_MIN,
                   magnitude: float = SOLVE_SEED_MU_B,
                   plan: RefinementPlan | None = None,
                   nuclear_group: str = "parent",
                   generator=None,
                   tie_width: float = SOLVE_TIE_DELTA_BIC,
                   k_trials: int = SOLVE_K_TRIALS,
                   k_tie_width: float = SOLVE_K_TIE_DELTA_BIC,
                   cif_dir=None,
                   tie_to_parent: bool = False) -> MagneticSolution:
    """Determine a magnetic structure from a converged nuclear fit, or abstain.

    Parameters
    ----------
    refinement
        The :class:`Refinement` that ran the nuclear fit. Every trial starts from its
        answer. Its result alone is refused, and so is a joint fit.
    data
        The neutron pattern that fit used. Any other is refused.
    phase
        The index of the magnetic phase in the structure. The other phases stay in every
        trial as they are.
    sites
        The labels of the atoms that carry a moment. ``None`` takes every atom whose
        species has a magnetic form factor, or those ``species`` names. With both given,
        an atom has to match both.
    species
        The species that carry a moment, spelled as ``Atom.species`` is. ``None`` leaves
        the choice to ``sites``.
    ion
        The ion whose magnetic form factor each site uses, such as ``"Mn3+"``. Give one
        for every site named, or a mapping from label or species. ``None`` uses the
        species where it states an ion, and is refused where the species is a bare
        element.
    g
        The Landé factor, as one number or as a mapping from label or species. ``None``
        is 2 for a 3d, 4d or 5d ion, with a warning for a 5d one. For a 4f or 5f ion it
        is the free ion's value where the species states the ion, and is refused where
        ``ion`` does.
    k
        The propagation vector, as three fractions of the reciprocal cell such as
        ``("1/2", 0, 0)``. ``None`` ranks candidates against the peaks the nuclear fit
        leaves over.
    top_k
        How many of the ranked propagation vectors to keep. It has no effect when ``k``
        is given.
    d_min
        The smallest d-spacing, in Å, at which two magnetic groups are compared. Groups
        that give the same powder pattern down to it are fitted as one class.
    magnitude
        The size each moment starts from in a trial, in μ_B.
    plan
        The stages of every trial and of the nuclear fit it is compared with. ``None``
        runs the package's own three stages. A plan that frees no moment in some class
        is refused.
    nuclear_group
        Which nuclear symmetry a trial keeps at k ≠ 0. ``"parent"`` keeps that of
        ``phase`` wherever the magnetic cell allows. ``"magnetic"`` lowers it to the
        magnetic group's own.
    generator
        A function that takes the space group and returns the propagation vectors to
        rank, as ``KCandidate`` objects. ``None`` ranks the special points of the zone
        boundary. It is not called when ``k`` is given.
    tie_width
        The difference in BIC within which two classes count as tied. No winner is named
        while a rival is inside it.
    k_trials
        How many of the ranked propagation vectors may be fitted in full. One after the
        first is fitted only when it places the leftover peaks nearly as well. With 1,
        the next is fitted only when none of the first one's classes could be.
    k_tie_width
        The difference in BIC within which two propagation vectors are reported as not
        separated.
    cif_dir
        A directory for one magCIF per fitted class. It is made if it does not exist.
        ``None`` writes nothing.
    tie_to_parent
        ``True`` holds the magnetic cell to the nuclear fit's and gives all the copies
        of one atom one Biso, at k ≠ 0. With ``False`` that is still done for a class
        the parent's group cannot state.

    Notes
    -----
    ``refinement`` is a :class:`rietx.Refinement` that has **already fitted**
    ``data`` with a nuclear model; its fitted structure and instrument are the
    starting point, so the nuclear reference below starts converged rather than
    being re-derived.  ``data`` has to be the pattern that fit used: a pattern
    with other channels or other counts is refused before any class is built,
    naming ``data.excluded_regions`` where only the channels left out differ
    (#2467).

    ``phase`` is the index of the magnetic phase.  Every other phase of the
    nuclear fit (a sample can, an impurity) stays, at its own index, in every
    trial and in the nuclear reference, and refines there under one plan
    (#2485).  A fit still holds a phase it finds no support for; where that
    differs between a trial and its reference, a caveat names the rows.  A
    trial is a Rietveld fit, so a nuclear fit of several phases in Le Bail or
    Pawley mode is refused, naming them; one that declares
    ``intensities="pawley"`` or ``"extracted"`` in a Rietveld fit stays as it
    is.

    Every tie of ``refinement`` holds in every trial and in its nuclear
    reference, with the variables it names (#2623).  At k ≠ 0 a tie on the
    magnetic phase is restated on the child's rows, where it binds every atom
    its parent atom becomes, and a tied cell is stated through the parent's
    (:mod:`~rietx.strategy.tie_carry`).  A tie the child cannot state is
    refused by name before any fit where a stage or a ``vary=True`` can move
    one of its rows.  Where nothing can, they keep the nuclear fit's values,
    so the tie holds, and a caveat names it.  Without a ``plan``, a stage also
    refines each variable that a row it names follows, and with it every other
    row tied to that variable; a caveat names both.  ``set_vary("vars.X",
    False)`` keeps one fixed.

    ``sites`` (labels) or ``species`` name the sites that carry a moment; with
    neither, every site whose species is a magnetic form-factor key is taken.
    ``ion`` is that key — ``"Mn3+"`` for the sites ``sites`` or ``species``
    names, or a mapping from label or species to one — and is **not**
    ``Atom.species``.  One string with no site named is refused where the
    species of a site taken this way states another ion.  Where a site's
    ion is not stated by the caller here, its species is used if it states
    one (``"Mn3+"``).  A site whose species is a bare element (``"Mn"``)
    and that could carry a moment is refused, naming the ions to choose
    from: the moment depends on the oxidation state, and no ion is assumed
    (the 2026-12-20 ruling, reversing #1806;
    :func:`~rietx.crystallography.cif.structure_from_cif` refuses the same
    way at read).

    ``g`` is the Landé factor that ion needs — one float for every magnetic
    site, or a mapping from label or species to one, mirroring ``ion``.
    ``None`` (the default) is the spin-only 2 for a 3d, 4d or 5d ion (warned
    of for a 5d one, ``MAGNETIC_G_NOT_STATED``) and is
    **refused** for a 4f/5f one (:func:`~.crystallography.magnetic.
    form_factor.needs_explicit_g`) *unless* that ion was itself not stated by
    the caller (the site's own species states it) — there its free-ion Hund's-rule
    g_J (:func:`~.crystallography.magnetic.form_factor.assumed_lande_g`) is
    used instead of leaving every 4f/5f candidate to abstain with no route
    around it, reported as ``LANDE_G_ASSUMED``.  A caller-stated ``ion`` or
    ``g`` always wins over both defaults (issue #257 A5's rule, carried over
    from the CIF reader), and neither default ever changes a non-4f/5f site's
    behaviour.

    ``k`` skips the propagation-vector step and states the vector: useful when
    a k is known from a single crystal.  Otherwise the arm decides, and the
    result records which of its three routes it took.

    ``plan`` overrides :data:`SOLVE_STAGE_PATHS` for both the trials and the
    nuclear reference; pass one whose stages differ only by the moment paths,
    or ΔBIC stops meaning what it says.  A plan that leaves no moment free at
    its end in some candidate class is refused before any fit, since that class
    could not be tested: ``phases.*.atoms.*.moment.dof*`` frees every class's.
    Without one, the trials and the
    reference run no closing stage, and the winner then runs one
    (:func:`_close`), so its moments and their esds are measured on peaks with
    their tails; a caller's plan keeps its own ``closing_window_tol`` for every
    fit, the winner's included.

    **A class the parent's group cannot state** (for example a k that lowers
    the crystal class), under the default ``nuclear_group="parent"`` (the
    child is then stated under the magnetic group's nuclear part,
    :func:`_supercell`'s fallback), always takes its nuclear freedom from the
    parent: the child cell is held at the parent-derived cell (its ``cell.*``
    leaves every stage; another phase's still refines) and the child Biso of one parent
    atom are tied to one another (``SupercellStatement.site_map``), for the
    trial **and** for the nuclear reference it is scored against, so every
    class stated this way is ranked on the parent's nuclear model, and each ΔBIC
    compares a trial with a reference that frees the same set.  At a k where
    some classes take the parent route and some do not, the first keep their
    free cell and Biso unless ``tie_to_parent=True``.  Freed, the child rows fit
    magnetic intensity in the reference and tilt powder invariances in the
    trial (a moment pair reported as 5.65 / 0.01 μ_B where only their quadrature sum is measured).  A
    lowered nuclear symmetry, such as a magnetostrictive strain, is not a
    default freedom of the ranking.  ``tie_to_parent=True`` (default
    ``False``) does the same for a k ≠ 0 trial on the parent route, whose child
    keeps the parent's group; an explicit ``tie_to_parent=False`` still holds a
    fallback child.  The way to rank such a child with its own nuclear freedom
    is ``nuclear_group="magnetic"`` without ``tie_to_parent=True``: it states the
    identical child and does not tie it, and at a k the parent's group can state
    it also lowers the nuclear group of those classes.  A tie of the nuclear fit
    on the phase's cell still holds there: the child's cell is the parent's
    carried over, and the lattice strain that its own symmetry allows stays at
    zero unless a ``plan`` names ``phases.N.parent_cell.strain.*``; where the
    cell refines, a caveat says so.  A k = 0 trial is not
    touched, and neither is a displacive child (:func:`~.crystallography.representation.distortion.
    displacive_statement`).  Reported as ``SOLVE_B_TIED_PER_PARENT_SITE``
    (info) on the solution.  Proposed in #724.

    ``cif_dir`` writes one magCIF per refined class (:meth:`
    MagneticSolution.write_magcifs`).  Nothing is written without it.

    ``k_trials`` is how many of the ranked candidate k's get their own
    full trial refinement rather than being carried only as a fallback for
    when an earlier k's classes all refuse — see :data:`SOLVE_K_TRIALS` and
    :data:`SOLVE_K_OFFSET_MARGIN_DEG`.  ``k_tie_width`` is the ΔBIC gap below
    which the top two such k's are reported as not separated by intensity
    either (``K_VECTOR_UNSEPARATED``, in :attr:`MagneticSolution.diagnostics`)
    — see :data:`SOLVE_K_TIE_DELTA_BIC`.  Every k actually tried is reported
    in :attr:`MagneticSolution.k_trials`, whether it won or not.

    Refuses by name on a non-neutron pattern, on a pattern the nuclear fit did
    not use, on a phase the trials cannot carry, on a ``plan`` that fits no
    moment in some class and on a variable set to refine that no stage frees.
    Everything else — no unexplained intensity, no candidate k, a tie at the
    top — is *reported*, which is the 1043/1301 rule this workflow inherits: a
    determination stage returns a ranked list with a stated criterion and an
    abstention reason, never a confident wrong singleton.
    """
    check_choice("nuclear_group", nuclear_group, SUPERCELL_NUCLEAR_GROUPS)
    from ..crystallography.satellites import zone_boundary_candidates
    from ..joint import JointRefinement
    from ..params.vector import ParameterTable
    from ..refine import Refinement, _configuration_assumed_row, _g_not_stated_row
    from ..report.layer2 import delta_bic
    from ..schemas.pattern import require_two_theta

    if isinstance(refinement, JointRefinement):
        raise TypeError(
            "solve_magnetic(): refinement is a JointRefinement, and the "
            "trials are fits of one pattern. Fit the nuclear model on the "
            "neutron pattern alone with rietx.Refinement, then pass that and "
            "its pattern.")
    if not isinstance(refinement, Refinement):
        raise TypeError(
            f"solve_magnetic got {type(refinement).__name__}: pass the Refinement "
            "that ran the fit (ref, not the result ref.fit() returned)")
    require_two_theta(data, "solve_magnetic()")

    if refinement.result_ is None or refinement._model is None:
        raise RuntimeError(
            "solve_magnetic(): call fit() on the nuclear model first — the "
            "workflow starts from a converged nuclear refinement and reads its "
            "unexplained intensity")
    structure = refinement.fitted_structure
    instrument = refinement.fitted_instrument
    names = [p.name for p in structure.phases]
    if not -len(names) <= phase < len(names):
        raise ValueError(
            f"solve_magnetic(): phase={phase} is not an index of the nuclear "
            f"fit's {len(names)} phase(s): "
            f"{', '.join(f'{i} is {n!r}' for i, n in enumerate(names))}")
    # counted from the front, as a trial's parameter paths count it
    phase = range(len(names))[phase]
    parent = structure.phases[phase]
    _refuse_non_neutron(instrument, parent.name)
    # every trial and every reference is fitted over exactly these channels —
    # the ones the magnetic-only mask is taken on and the ones ΔBIC's N counts
    axis = require_two_theta_grid(refinement.result_, "solve_magnetic()")
    limits = (float(axis.min()), float(axis.max()))
    _refuse_other_pattern(refinement, data, limits)
    _refuse_uncarried_phases(refinement, structure, phase)
    if plan is not None:
        # here once: each class's own fit would refuse it, and read as a class refused
        _atom_paths.refuse_numbered(
            [g for s in plan.stages for g in (*s.turn_on, *(s.turn_off or ()))],
            structure.phases)
    # An unnamed (bracketed-label) parent used to be refused here
    # by name, on the grounds that
    # the small representations of a k-vector come from tables keyed on the
    # space-group *number* and an operator list in a non-standard cell has
    # none to key on.  That reasoning does not hold for this engine: M-6
    # (WP-1418) builds every small irrep from the little group's
    # own operators, projectively, with no tabulated-number lookup anywhere
    # in ``crystallography.representation.irreps``/``crystallography.magnetic.isotropy`` — measured by
    # inspection (grep) and by the tests below, not merely asserted.  What is
    # actually needed is an object exposing the group's operations, which
    # ``resolve_group`` already builds for exactly this case (the same
    # ``OperatorGroup`` :attr:`Phase.symmetry_operations` uses everywhere
    # else a phase's own group is asked for), so the parent's group is
    # resolved once here and threaded into the candidate enumeration and the
    # k != 0 supercell statement below, instead of refusing before either is
    # tried.
    parent_group = resolve_group(parent.space_group, parent.symmetry_operations)
    if parent.intensities != "structure":
        raise ValueError(
            f"solve_magnetic(): phase {parent.name!r} declares intensities="
            f"{parent.intensities!r}, so its peaks are not computed from its "
            f"atoms and no moment on them can be fitted. Set it to "
            f"'structure', refit the nuclear model, then solve.")
    if parent.magnetic_symmetry is not None:
        raise ValueError(
            f"solve_magnetic(): phase {parent.name!r} already declares a "
            f"magnetic space group. This workflow determines one; pass the "
            f"nuclear phase, or refine the stated model directly.")
    if parent.propagation_vector is not None:
        raise ValueError(
            f"solve_magnetic(): phase {parent.name!r} declares a propagation "
            f"vector {parent.propagation_vector!r}. That is WP-1326's "
            f"hypothesis tool — satellites, no moments — and a moment model "
            f"cannot sit beside it. Drop it and pass k= instead, which states "
            f"the same k for this workflow to build a supercell from.")
    if parent.modulation is not None:
        raise ValueError(
            f"solve_magnetic(): phase {parent.name!r} declares a modulation on "
            f"{parent.modulation.vector.line}. This workflow tests commensurate "
            f"models, each in a supercell, and cannot carry a modulation vector "
            f"into one. Set the phase's modulation to None, and pass k= for a "
            f"commensurate k near it.")
    if rows := [r for r in structure.restraints if r.weight > 0.0]:
        raise ValueError(
            f"solve_magnetic(): the structure's restraints list holds "
            f"{len(rows)} soft restraint(s) across phases. Each "
            f"trial restates phase {parent.name!r} in its magnetic group, "
            f"whose atoms are numbered anew, so a trial carries no "
            f"restraint. Refit the nuclear model without them (restraints = []) "
            f"and pass that.")
    caveats: list[str] = []
    magnetic, g_map, g_assumed = _magnetic_sites(
        parent, sites, species, ion, g)
    ion_g_diagnostics: list[Diagnostic] = []
    for _j, label, key in magnetic:
        moment = f"{_atom_paths.base(phase, parent.atoms, _j)}.moment"
        ion_g_diagnostics += [row for row in (
            _configuration_assumed_row(label, key, f"{moment}.ion"),
            _g_not_stated_row(label, key, g_map[label], f"{moment}.g")) if row is not None]
        if label in g_assumed:
            g_value = g_assumed[label]
            ion_g_diagnostics.append(Diagnostic(
                level="info", code="LANDE_G_ASSUMED",
                where=[f"{_atom_paths.base(phase, parent.atoms, _j)}.moment.g"],
                value=g_value,
                message=(f"solve_magnetic(): site {label!r} states no Landé "
                         f"g and its ion was not stated by the caller. Its "
                         f"free-ion Hund's-rule g_J = {g_value:g} was used."),
                suggestion=(f"Pass g={{{label!r}: {g_value:g}}} to "
                            f"solve_magnetic() to state g.")))

    if refinement.result_.status != "converged":
        caveats.append(
            f"the nuclear refinement this determination starts from stopped at "
            f"{refinement.result_.status!r}, not 'converged'. Every ΔBIC below "
            f"is measured against it, so a nuclear model still moving makes the "
            f"whole ranking provisional: converge it first")

    # every trial and every nuclear reference keeps the caller's ties (#2623)
    declared = declared_ties(refinement)

    # --- the magnetic-only region, defined on the nuclear fit ---------------
    table = ParameterTable(structure, instrument)
    values = table.decode(table.x0())
    mask = magnetic_channels(refinement._model, values, refinement.result_)

    # --- the k step ---------------------------------------------------------
    evidence = None
    if k is None:
        # WP-1326's own arm, called directly rather than through a whole
        # ``FitReport``: the workflow needs this one section, the generator is
        # a *parameter* of it (issue #257 A1) and ``build_report`` does not
        # take one.
        if axis.size:
            from ..report import _resid_norm
            from ..report.layer0 import residual_peak_indices
            from ..report.satellites import analyse_satellites

            tt = axis
            ticks = np.asarray([t for positions in
                                refinement.result_.ticks.values()
                                for t in positions], dtype=np.float64)
            resid = _resid_norm(refinement.result_)
            peak_idx = residual_peak_indices(resid, min_peak_sigma=5.0)
            evidence = analyse_satellites(
                refinement._model, values,
                residual_two_theta=tt[peak_idx],
                ticks=ticks, structure=structure,
                generator=generator or zone_boundary_candidates,
                residual_height_over_sigma=resid[peak_idx],
            )[phase]
        ks, route, reason = _k_from_the_report(evidence, top_k)
    else:
        ks = [tuple(Fraction(str(v)) for v in k)]
        route = "given by the caller"
        reason = f"k = {tuple(str(v) for v in ks[0])} was stated, not determined"
    k_candidates = tuple(
        (c.vector, int(c.matched), int(c.n_satellites))
        for c in (evidence.candidates[:top_k] if evidence is not None else ()))
    counts = (int(evidence.n_residual_peaks) if evidence else 0,
              int(evidence.excess_on_nuclear_lines) if evidence else 0,
              int(evidence.excess_on_absent_lattice_lines) if evidence else 0,
              int(evidence.n_unexplained) if evidence else 0)
    # The satellite step's own (matched, worst_offset_deg) for each ranked
    # k, keyed by the same Fraction tuple ``ks`` uses — ``None`` for a route
    # with no such scoring (a given k=, or the forbidden-lattice-point k = 0
    # signature), where k_trials beyond the first is therefore never reached
    # (there is only ever one k on those routes).
    satellite_score = {
        tuple(Fraction(v) for v in c.k): c
        for c in (evidence.candidates if evidence is not None else ())
        if c.matched > 0
    } if route == "satellite ranking" else {}

    def _empty(verdict: str, why: str) -> MagneticSolution:
        return MagneticSolution(
            verdict=verdict, reason=why, criterion=_CRITERION,
            phase=parent.name, space_group=parent.space_group, k=None,
            k_route=route, k_reason=reason, k_candidates=k_candidates,
            sites=tuple(label for _j, label, _i in magnetic),
            n_residual_peaks=counts[0], n_on_nuclear_lines=counts[1],
            n_on_forbidden_lattice_points=counts[2], n_unexplained=counts[3],
            trials=(), tied=(), tie_width=tie_width, d_min=d_min,
            nuclear_rwp=float(refinement.result_.statistics.rwp),
            nuclear_gof=float(refinement.result_.statistics.gof),
            nuclear_r_magnetic=r_magnetic(refinement.result_, mask),
            n_magnetic_channels=int(mask.sum()),
            caveats=tuple(caveats), diagnostics=tuple(ion_g_diagnostics),
            _instrument=instrument)

    if not ks:
        return _empty("nothing to solve" if route == "nothing to solve"
                      else "abstained", reason)
    skipped: list[str] = []

    # --- the candidates, per site, merged into classes -----------------------
    # the trials the package fits and ranks by ΔBIC pay for no closing stage
    # when it chose the plan, and the winner then runs one (_close); a
    # caller's plan keeps its own (WP-2002)
    package_plan = plan is None
    # a modulated Pawley phase's q places its satellites as its cell places the
    # main reflections, so they refine together, as in a preset's cell stage
    # (WP-2420).  Named only where a phase has one: a glob that frees nothing is
    # a caveat below
    with_q = [Q_GLOB] if any(p.modulation is not None for p in structure.phases) else []
    plan = plan or RefinementPlan(stages=[
        # a row tied to a named variable refines through it, or it would stand
        # at the value the nuclear fit gave it without the moment
        Stage(name, with_drivers(
            [*paths, *(with_q if "phases.*.cell.*" in paths else [])], declared))
        for name, paths in zip(SOLVE_STAGE_NAMES, SOLVE_STAGE_PATHS, strict=True)],
        closing_window_tol=None)
    if any(c != 0 for k_try in ks for c in k_try):
        early = plan
        if package_plan:
            early = with_plan_drivers(_without_cell(plan, _cell_globs(
                structure, [i for i in range(len(structure.phases))
                            if i != phase])), declared)
        refuse_uncarried(declared, parent, phase,
                         refinement._table_for(structure), early.stages)
    refuse_idle_variables(declared, refinement, plan, package_plan)
    #: whether a k ≠ 0 child's cell can follow a tie, through its parent's
    cell_tied = declared.names_cell(phase) and cell_can_follow(parent)
    #: ties a k ≠ 0 child does not state, which hold because nothing moves them
    standing: set[str] = set()
    #: every row a stage of a trial freed
    plan_freed: set[str] = set()
    #: (k, class index) → the strain rows of a child that takes its own nuclear
    #: freedom and whose cell a tie states through the parent's
    own_strain: dict[tuple, list[str]] = {}
    #: the classes whose trial refined that cell and left those at zero
    unstrained: list[str] = []
    # A stage that differed from its predecessor only by moment paths repeats
    # it here, and is dropped: the default's moduli and moment stages would
    # otherwise refit the reference twice under one free set, and move it.
    # Where another phase states moments of its own they stay in the reference
    # and refine there as in the trials; the magnetic phase has none there, so
    # the same globs free nothing of it.
    others = [i for i in range(len(structure.phases)) if i != phase]
    other_cells = _cell_globs(structure, others)
    carried_moments = any(a.moment is not None for i in others
                          for a in structure.phases[i].atoms)
    nuclear_stages: list[Stage] = []
    for stage in plan.stages:
        turn_on = [p for p in stage.turn_on
                   if carried_moments or _MOMENT_GLOB not in p]
        # a caller's fixes hold for the reference too (WP-2208), or the ΔBIC
        # compares trials against a fit with a different free set
        turn_off = [p for p in stage.turn_off
                    if carried_moments or _MOMENT_GLOB not in p]
        if (nuclear_stages and turn_on == nuclear_stages[-1].turn_on
                and turn_off == nuclear_stages[-1].turn_off
                and stage.tie_axial_ratios in (False, nuclear_stages[-1].tie_axial_ratios)):
            continue
        # and its axial tie, or the trials' H/L follows S/L and the
        # reference's stays at 0 (WP-2012).  A tie outlives its stage, so a
        # repeat that asks for none is still a repeat
        nuclear_stages.append(Stage(stage.name, turn_on, turn_off=turn_off,
                                    tie_axial_ratios=stage.tie_axial_ratios))
    # the trials' absent-phase hold and correlation guard, so the reference a
    # ΔBIC compares them with is fitted under the same rule (WP-2002, B1)
    nuclear_plan = RefinementPlan(stages=nuclear_stages,
                                  phase_support_sigma=plan.phase_support_sigma,
                                  correlation_guard=plan.correlation_guard,
                                  closing_window_tol=plan.closing_window_tol,
                                  shift_over_esd_tol=plan.shift_over_esd_tol)

    def enumerate_for(k_try):
        """Candidate classes for one k, or a sentence saying why there are none."""
        sets = []
        for j, label, _ion in magnetic:
            atom = parent.atoms[j]
            try:
                cs = _isotropy.candidates(
                    parent_group,
                    (atom.x.value, atom.y.value, atom.z.value), k_try)
            except ValueError as exc:
                return None, (f"the candidate enumeration refuses it at site "
                              f"{label}: {exc}")
            # candidates() flags a failing family rather than raising on
            # it, so a caller ranking models filters to the verified view —
            # unchanged behaviour on every site where nothing failed.
            sets.append((label, analyse(cs.verified_only(), d_min=d_min)))
        merged = _merge_classes(sets)
        if not merged:
            return None, ("no order-parameter direction at it puts a moment on "
                          "any named site")
        return (sets, merged), None

    # **The ranked list is walked, not just its head.**  WP-1326 publishes a
    # ranked candidate set and the top row is a hypothesis, not an answer; a k
    # whose classes cannot be *stated* as refinable models has not been tested
    # against the data, so stopping there would report "no answer" when the
    # next hypothesis in the caller's own top_k was never tried.  The first k
    # that yields something testable is used, and every k passed over is named
    # with the reason it was.
    enumerated = []
    for k_try in ks:
        built, why_not = enumerate_for(k_try)
        spelled = "(" + ", ".join(str(c) for c in k_try) + ")"
        if built is None:
            skipped.append(f"k = {spelled}: {why_not}")
            continue
        enumerated.append((k_try, *built))
    if not enumerated:
        return _empty("abstained",
                      "no candidate propagation vector yielded a magnetic model "
                      "that could be enumerated: " + "; ".join(skipped))

    # --- the nuclear reference, one per child cell --------------------------
    references: dict[tuple, tuple] = {}
    #: the MOMENT_PAIR_DEGENERATE rows, across every class of every k tried
    #: (``run_k`` extends this) — merged into the result's own diagnostics
    #: below, beside K_VECTOR_UNSEPARATED.
    pair_diagnostics: list[Diagnostic] = []
    #: (k, class index) → the places the class's starts stopped, for the
    #: classes with more than one, read for MOMENT_MINIMA_TIED once the ranking
    #: has said which classes are in play
    class_stops: dict[tuple, _ClassStops] = {}
    #: the one ``SOLVE_B_TIED_PER_PARENT_SITE`` row, once a trial has been tied
    tied_note: list[Diagnostic] = []

    #: (k, class index) → the reference tuple that class's ΔBIC was measured
    #: against, so the reported nuclear numbers are the winner's, not whichever
    #: child cell happened to be built first
    reference_of: dict[tuple, tuple] = {}

    def plan_for(stages, child_structure, extra_ties,
                 carried: CarriedTies = declared) -> RefinementPlan:
        """``stages`` in the rows of this child, which keeps the ties ``carried``."""
        if package_plan:
            # a variable whose only named row is one the child does not tie
            # stands still, and with it a tie that nothing else moves
            stages = with_plan_drivers(stages, carried)
        if child_structure.phases[phase].parent_cell is not None:
            stages = on_parent_cell(stages, phase)
        return (stages if extra_ties is None
                else _without_cell(stages, other_cells))

    def reference_for(child_structure, extra_ties=None,
                      carried: CarriedTies = declared) -> tuple:
        child = child_structure.phases[phase]
        key = (child.space_group, tuple(round(v, 9)
                                        for v in child.cell.lengths_angles()),
               len(child.atoms),
               None if extra_ties is None else tuple(extra_ties), carried.key())
        if key not in references:
            bare = _with_phase(child_structure, phase, child.model_copy(update={
                "atoms": [a.model_copy(update={"moment": None})
                          for a in child.atoms],
                "magnetic_symmetry": None}))
            ref_plan = _reference_closing(nuclear_plan, plan, child_structure,
                                          instrument, carried, phase)
            _r, res = _fit(bare, instrument, data,
                           plan_for(ref_plan, child_structure, extra_ties, carried),
                           list(extra_ties or ()) or None, limits=limits,
                           hold=() if extra_ties is None else _cell_hold(phase),
                           carried=carried, ip=phase)
            if res.status != "converged":
                caveats.append(
                    f"the nuclear reference of a {len(child.atoms)}-atom "
                    f"{child.space_group} cell stopped at {res.status!r} after "
                    f"{SOLVE_MAX_CONTINUATIONS} continuations of its iteration "
                    f"budget; every trial measured against it is listed and "
                    f"not ranked")
            references[key] = (_chi2_absolute(res.statistics),
                               int(res.statistics.n_free_parameters),
                               float(res.statistics.rwp),
                               float(res.statistics.gof),
                               r_magnetic(res, mask),
                               res.status,
                               _effective_count(res),
                               int(res.statistics.n_points),
                               _held_at_the_end(res))
        return references[key]

    #: (k, class index) → the class's structure and extra ties, or the
    #: exception that says why it cannot be stated: built once, for the plan
    #: check and for the trial
    statements: dict[tuple, tuple | Exception] = {}

    def stated(kk, index, candidate) -> tuple:
        if (kk, index) not in statements:
            try:
                statements[(kk, index)] = state_class(kk, index, candidate)
            except Exception as exc:      # noqa: BLE001 - raised again below
                statements[(kk, index)] = exc
        found = statements[(kk, index)]
        if isinstance(found, Exception):
            raise found
        return found

    def state_class(kk, index, candidate) -> tuple:
        """One class as a refinable structure, with the ties it adds and the
        caller's as its rows state them (:func:`~.tie_carry.ties_on_child`).

        The ties it adds are ``None`` where the class keeps its own nuclear
        freedom, and a tuple where it takes the parent's; an empty tuple still holds
        the cell, with nothing to tie (:func:`_starts`).
        """
        extra, carried = None, declared
        if all(c == 0 for c in kk):
            child = _state_k0(parent, candidate, magnetic, magnitude,
                              g_map)
            if child is None:
                raise ValueError(
                    f"{candidate.bns_number} forbids a moment on every "
                    f"named site: its allowed subspace there is empty")
            child_structure = _with_phase(structure, phase, child)
        else:
            statement, used = _supercell(
                parent, candidate,
                species=[parent.atoms[j].label for j, _l, _i in magnetic],
                ions={parent.atoms[j].label: key
                      for j, _l, key in magnetic},
                g={parent.atoms[j].label: g_map.get(label)
                   for j, label, _i in magnetic},
                magnitude=magnitude, nuclear_group=nuclear_group,
                # a tied cell keeps its parameters, the parent's
                parent_cell=True if cell_tied else None)
            carried = ties_on_child(declared, parent, statement, phase)
            fallback = used != nuclear_group
            # what the ways out below may promise of the child's cell
            tied_limit = (", the cell as far as the nuclear fit's tie on it allows"
                          if carried.moves_child_cell(phase) else "")
            if fallback:
                way_out = "" if tie_to_parent else (
                    f"Passing nuclear_group={used!r} yourself states the same "
                    f"child and also unties it: its cell and Biso then "
                    f"refine{tied_limit}. ")
                caveats.append(
                    f"class {index}: the parent's own group cannot state "
                    f"this class in the magnetic cell (for example a k that "
                    f"lowers the crystal class), so the child phase is "
                    f"stated under the magnetic group's nuclear part "
                    f"instead: the fallback chose nuclear_group={used!r} "
                    f"for this class, the call did not. {way_out}That "
                    f"group can leave the child's cell, coordinates and Biso "
                    f"less constrained than the parent's group does. Here the "
                    f"cell is held at the parent-derived cell"
                    + (", except where a tie of the nuclear fit moves it,"
                       if carried.moves_child_cell(phase) else "") +
                    " and the child "
                    "takes one Biso per parent atom, in the trial and in its "
                    "nuclear reference. Coordinates move only if plan= frees "
                    "them" + (" or a tie of the nuclear fit moves them"
                              if carried.names_coordinates(phase) else ""))
            child_structure = _with_phase(structure, phase, statement.phase)
            if cell_tied and not (tie_to_parent or fallback):
                own_strain[(kk, index)] = strain_a_tied_cell_holds(statement, phase)
            # A fallback child always takes the parent's nuclear freedom: its
            # class is a magnetic hypothesis on one nuclear model, the
            # parent's, and a child whose free cell and per-copy Biso buy χ²
            # in the trial and in its own reference ranks classes on
            # different references.  Measured on Ba2FeSbSe5 1.5 K (G4.1,
            # k = (1/2, 0, 1/2)): the free rows tilt an exact powder
            # invariance of the two Fe orbits, m1^2 + m2^2, into
            # 5.65 / 0.01 mu_B with child Biso -14 to +20 A^2; held, the
            # pair's quadrature sum reads 5.44 mu_B and Biso 0.02 to 2.0 A^2.
            # Parent-route children are tied only under tie_to_parent=True,
            # and displacive children (displacive_statement) never here.
            if tie_to_parent or fallback:
                # less those of an atom the caller tied: its child atoms
                # follow the caller's source already
                extra = tuple(t for t in _parent_site_ties(statement, phase)
                              if t[0] not in carried.ties)
                if not tied_note:
                    tied_note.append(Diagnostic(
                        level="info", code="SOLVE_B_TIED_PER_PARENT_SITE",
                        message=(
                            ("tie_to_parent: a k != 0 trial holds the "
                             if tie_to_parent else
                             "a trial whose class the parent's group "
                             "cannot state (for example a k that lowers "
                             "the crystal class; the child stated under "
                             "the magnetic group's nuclear part) holds "
                             "the ")
                            + "child cell at the parent-derived cell"
                            + (", except where a tie of the nuclear fit "
                               "moves it," if carried.moves_child_cell(phase)
                               else "") + " and "
                            "ties the child Biso of one parent atom to "
                            "one another, in the trial and in its "
                            "nuclear reference. Coordinates move only if "
                            "plan= frees them"
                            + (" or a tie of the nuclear fit moves them"
                               if carried.names_coordinates(phase) else "")
                            + "."
                            + ("" if tie_to_parent else
                               " tie_to_parent=False does not undo "
                               "this. The fallback chose "
                               "nuclear_group='magnetic' for these "
                               "classes; passing nuclear_group='magnetic' "
                               "yourself ranks the identical child untied, "
                               f"so its cell and Biso refine{tied_limit}. At a k the "
                               "parent's group can state, that also lowers "
                               "the nuclear group of those classes."))))
        if carried is not declared:
            hold = () if extra is None else _cell_hold(phase)
            carried = refuse_unkept(
                declared, carried, lambda ties: _trial_refinement(
                    child_structure, instrument,
                    _class_ties(child_structure, False, extra, phase), hold,
                    ties, phase),
                plan_for(plan, child_structure, extra, carried).stages, hold)
            for target, (why, _rows) in carried.unstated.items():
                if target not in standing:
                    standing.add(target)
                    caveats.append(
                        f"the nuclear refinement's tie {target} = "
                        f"{declared.ties[target].describe()} cannot be "
                        f"written in the magnetic cell: {why}. Nothing in this "
                        f"solve moves the rows it names, so it holds, at the "
                        f"nuclear fit's values. A later fit that frees one of "
                        f"those rows does not keep the tie")
        return child_structure, extra, carried

    fits_moment: dict[tuple, bool] = {}
    class_names: dict[tuple, str] = {}

    def read_plan_at(kk, classes) -> bool:
        """Record in ``fits_moment`` whether the plan fits a moment in each
        class of this k, for :func:`_refuse_untestable_plan`.  Returns whether
        any class of it can be stated.  Raises where a class cannot keep a tie
        the caller declared."""
        zero = all(c == 0 for c in kk)
        at = "" if zero else " at k = (" + ", ".join(str(c) for c in kk) + ")"
        found = False
        for index, (_members, candidate, _site) in enumerate(classes):
            try:
                child_structure, extra, carried = stated(kk, index, candidate)
            except TieNotCarried:
                raise
            except Exception:     # noqa: BLE001 - run_k reports the refusal
                continue
            found = True
            try:
                fits = _plan_fits_a_moment(
                    child_structure, instrument,
                    plan_for(plan, child_structure, extra, carried),
                    zero, extra, phase, carried)
            except Exception:     # noqa: BLE001 - its trial meets it again
                continue
            fits_moment[(kk, index)] = fits
            class_names[(kk, index)] = (
                f"class {index} ({candidate.bns_number} {candidate.label}){at}")
        return found

    def run_k(kk, sets, classes):
        """Every class of one k, refined.  Returns the trials, in class order."""
        zero = all(c == 0 for c in kk)
        trials: list[MagneticTrial] = []
        for index, (members, representative, site_label) in enumerate(classes):
            candidate = representative
            drift = None
            try:
                child_structure, extra, carried = stated(kk, index, candidate)
                trial_plan = plan_for(plan, child_structure, extra, carried)
                reference_of[(kk, index)] = reference_for(child_structure, extra,
                                                            carried)
                chi2_ref, p_ref = reference_of[(kk, index)][:2]
                owners = [label for _j, label, _i in magnetic
                          if any(a.moment is not None
                                 and _moment_owner(a.label, [label]) == label
                                 for a in child_structure.phases[phase].atoms)]
                starts = _starts(child_structure, instrument, data, trial_plan,
                                 zero, owners, limits, extra, phase, carried)
                (start, ref, result), n_starts, minima = _best_start(starts, phase)
                stops = {name: (r.fitted_structure, res.status)
                         for name, r, res in starts}
                del starts
                moments, n_moment_free, pair_diag = _moment_rows(
                    ref, result, ref.fitted_structure, phase)
                count = _free_row_rank(child_structure, instrument, data,
                                       ref, trial_plan, limits=limits,
                                       phase=phase)
                n_moment, caller_fixed = count.k, count.caller_fixed
                pair_diagnostics.extend(
                    _named_for_class(pair_diag, index, kk))
                # the caller's own spelling: _without_cell leaves the cell glob
                # out of a held child's plan, and the caller is told so
                dead = _dead_globs(trial_plan if package_plan else plan, result)
                # less the entries _without_cell wrote, and those that name a
                # tie whose row moved with its source
                written = {g for stage in plan.stages for g in stage.turn_on}
                moved = [p.path for p in result.parameters if p.path in carried.ties]
                # and the cell a tied parent's cell gives this child
                own = f"phases.{phase}."
                moved += [own + path.removeprefix(own + "parent_cell.")
                          for stage in result.stages for path in stage.freed
                          if path.startswith(own + "parent_cell.cell.")]
                dead = [g for g in dead
                        if g in written and not any(
                            fnmatch.fnmatchcase(p, g) for p in moved)]
                # a glob whose every row is held, tied or fixed did match
                rows = [r.path for r in ref.parameters()] if dead else []
                blocked = [g for g in dead
                           if any(fnmatch.fnmatchcase(path, g) for path in rows)]
                dead = [g for g in dead if g not in blocked]
                if blocked:
                    caveats.append(
                        f"class {index}: the stage free list names "
                        f"{', '.join(blocked)}. Every parameter that matches "
                        f"is held, tied or fixed at the end of this trial")
                if dead:
                    caveats.append(
                        f"class {index}: the stage free list names "
                        f"{', '.join(dead)}, which freed no parameter of this "
                        f"model — a Stage entry that matches nothing is accepted "
                        f"silently, so the model that was ranked is not the one "
                        f"the plan describes")
                n_minima = len(minima)
                if n_minima > 1:
                    caveats.append(
                        f"class {index}: {n_starts} starts stopped at "
                        f"{n_minima} places whose moduli differ by more than "
                        f"{SOLVE_MINIMUM_MODULUS_SIGMA:g} combined esds on some "
                        f"site, or carry no esd there (best from {start!r}); a "
                        f"single start could have reported any of them. Each is in "
                        f"the trial's minima with its χ². This count is measured "
                        f"only on synthetic k = 0 neutron P n m a sets of two and "
                        f"four magnetic sites; untested beyond them")
                    class_stops[(kk, index)] = _ClassStops(
                        minima, stops, tuple(owners),
                        int(result.statistics.n_points),
                        reference_of[(kk, index)][6], _solve_inflation(result),
                        pair_diag, name=_class_name(index, kk), phase=phase)
                if not zero:
                    drift = anti_translation_residual(
                        ref.fitted_structure.phases[phase])
            except TieNotCarried:
                raise
            except Exception as exc:      # noqa: BLE001 - reported, never swallowed
                trials.append(MagneticTrial(
                    class_index=index, representative=candidate.label,
                    members=tuple(members), site=site_label,
                    irrep=candidate.irrep_label,
                    direction=candidate.direction.label,
                    bns_number=candidate.bns_number,
                    uni_number=(candidate.identification.uni_number
                                if candidate.identification else None),
                    msg_type=candidate.msg_type,
                    free_amplitudes=candidate.free_amplitudes,
                    determinable_amplitudes=None,
                    status="refused", refusal=f"{type(exc).__name__}: {exc}"))
                continue
            n_free = int(result.statistics.n_free_parameters)
            freed = {p for s in result.stages for p in s.freed}
            plan_freed.update(freed)
            strain = own_strain.get((kk, index), ())
            if strain and freed.isdisjoint(strain):
                # what the trial moved, not what its stages name: a variable may
                # move the cell, and a stage that names a tied row does not
                reach = ref._table_for(ref.structure).entry_reach()
                through = f"phases.{phase}.parent_cell.cell."
                if any(row.startswith(through) for p in freed
                       for row in reach.get(p, ())):
                    unstrained.append(_class_name(index, kk))
            apart = _held_apart(_held_at_the_end(result),
                                reference_of[(kk, index)][8], phase)
            if apart:
                caveats.append(
                    f"class {index}: {', '.join(apart)} was held in "
                    f"one of the trial and its nuclear reference and refined in "
                    f"the other, because one of the two fits found no support "
                    f"for that phase. ΔBIC charges the moment parameters alone")
            elif n_free - p_ref != n_moment_free:
                caveats.append(
                    f"class {index}: the trial freed {n_free - p_ref} parameters "
                    f"more than its nuclear reference but only {n_moment_free} of "
                    f"them are moment DOFs, so ΔBIC's n_added is the moment count "
                    f"and the rest are unaccounted; the cell constraints of the "
                    f"two models differ")
            if caller_fixed:
                caveats.append(
                    f"class {index}: the plan never frees "
                    f"{', '.join(caller_fixed)}; they are constraints of the "
                    f"model as stated, so ΔBIC charges {n_moment} moment "
                    f"parameters, the rank of the rows it leaves free")
            if _rank_is_marginal(count):
                caveats.append(
                    f"class {index}: ΔBIC charges {n_moment} moment "
                    f"parameters, the rank at the "
                    f"{_isotropy.AMPLITUDE_RANK_FLOOR:g} floor; its smallest "
                    f"counted singular value, {count.smallest_kept:.1e} of the "
                    f"largest, is within "
                    f"{SOLVE_RANK_MARGIN_DECADES:g} decades of that floor, so "
                    f"a higher floor would charge fewer")
            trials.append(MagneticTrial(
                class_index=index, representative=candidate.label,
                members=tuple(members), site=site_label,
                irrep=candidate.irrep_label, direction=candidate.direction.label,
                bns_number=candidate.bns_number,
                uni_number=(candidate.identification.uni_number
                            if candidate.identification else None),
                msg_type=candidate.msg_type,
                free_amplitudes=candidate.free_amplitudes,
                determinable_amplitudes=_determinable(sets, site_label, candidate),
                status="refined",
                rwp=float(result.statistics.rwp),
                gof=float(result.statistics.gof),
                delta_bic=delta_bic(chi2_ref, _chi2_absolute(result.statistics),
                                    int(result.statistics.n_points), n_moment,
                                    n_effective=reference_of[(kk, index)][6]),
                r_magnetic=r_magnetic(result, mask),
                n_moment_parameters=n_moment, n_free_parameters=n_free,
                moments=moments,
                held=tuple(result.stages[-1].held) if result.stages else (),
                anti_translation_drift=drift,
                n_starts=n_starts, n_minima=n_minima, minima=minima,
                start=start,
                fit_status=result.status,
                reference_status=reference_of[(kk, index)][5],
                _structure=ref.fitted_structure, _result=result,
                _refinement=ref, _plan=trial_plan, _stated=child_structure,
                _phase_index=phase))
            said = ("undefined" if trials[-1].delta_bic is None
                    else f"{trials[-1].delta_bic:.1f}")
            if moments and all(abs(m.magnitude) <= MOMENT_FLOOR_MU_B
                               for m in moments):
                # ruled on #1576 (Q14): at a modulus on its floor the model is
                # singular and a fixed-k BIC is not regular there, which is
                # true of every fixed count; such a class is never eligible
                caveats.append(
                    f"class {index}: every moment modulus sits at its floor "
                    f"({MOMENT_FLOOR_MU_B:g} μ_B), where the model is singular "
                    f"and BIC's regular asymptotics do not hold, so its ΔBIC "
                    f"({said}) places this never-eligible "
                    f"class among the rejected ones and measures no more than "
                    f"that")
            if result.status != "converged":
                caveats.append(
                    f"class {index}: the trial fit stopped at "
                    f"{result.status!r} after {SOLVE_MAX_CONTINUATIONS} "
                    f"continuations of its iteration budget, so its ΔBIC "
                    f"({said}) measures where the solver "
                    f"stopped rather than a minimum; it is listed and not "
                    f"ranked")
            if reference_of[(kk, index)][5] != "converged":
                caveats.append(
                    f"class {index}: its nuclear reference stopped at "
                    f"{reference_of[(kk, index)][5]!r}, so its ΔBIC "
                    f"({said}) is inflated by the "
                    f"reference's own distance from a minimum; it is listed "
                    f"and not ranked")

        return trials

    checked: set[tuple] = set()
    # a caller's plan, and a caller's tie on the phase each class restates
    check_first = not package_plan or bool(declared.reach(phase))
    if check_first:
        # before any fit, over the k's the walk below reaches when every class
        # that can be stated also refines
        last, n_tried = None, 0
        for k_try, _sets_try, classes_try in enumerated:
            if last is not None and (
                    n_tried >= max(1, k_trials) or not _within_k_offset_margin(
                        satellite_score, last, k_try)):
                break
            checked.add(k_try)
            last = k_try if read_plan_at(k_try, classes_try) else None
            n_tried += last is not None
        if not package_plan:
            _refuse_untestable_plan(fits_moment, class_names)

    # **The ranked list is walked, not just its head.**  WP-1326 publishes a
    # ranked candidate set and its top row is a hypothesis, not an answer.  A k
    # whose classes cannot be *stated* as refinable models has not been tested
    # against the data at all, so stopping there would report "no answer" where
    # the next hypothesis in the caller's own top_k was simply never tried —
    # measured on a face-centred parent, where k = (1/2,1/2,1/2) gives a child
    # cell no Hermann-Mauguin symbol reproduces and every class refuses before
    # a single fit runs.  The first k that produces a refined trial is walked
    # to on refusal exactly as before; once one has, ``k_trials`` decides
    # whether a *further* k is worth its own full refinement too — only when
    # it is within :data:`SOLVE_K_OFFSET_MARGIN_DEG` of the k already tried
    # (measured on Ba₂FeSbSe₅, PRB 103, 054115: k=(1/2,0,1/2) and k=(1/2,1/2,0) both index the
    # same 11 peaks and only the moment refinement's intensity tells them
    # apart), never merely because the caller's ``top_k`` ranked it.
    kk, sets, classes = enumerated[0]
    trials = run_k(kk, sets, classes)
    k_runs: list[tuple[tuple, list[MagneticTrial]]] = [(kk, trials)]
    for k_next, sets_next, classes_next in enumerated[1:]:
        if any(t.status == "refined" for t in trials):
            # a k whose every class refused was never *tried*, so it uses up
            # no ``k_trials`` slot
            if _n_k_tried(k_runs) >= max(1, k_trials) or not _within_k_offset_margin(
                    satellite_score, kk, k_next):
                break
        else:
            skipped.append(
                "k = (" + ", ".join(str(c) for c in kk) + "): every candidate "
                "class refused to be stated as a refinable model")
        kk, sets, classes = k_next, sets_next, classes_next
        if check_first and kk not in checked:
            # reached only because every fit of an earlier k raised
            read_plan_at(kk, classes)
            if not package_plan:
                _refuse_untestable_plan(fits_moment, class_names)
        trials = run_k(kk, sets, classes)
        k_runs.append((kk, trials))
    if skipped:
        caveats.append("candidate k passed over before this one — "
                       + "; ".join(skipped))
    if len(ks) > len(k_runs):
        caveats.append(
            f"{len(ks)} candidate k were ranked and {len(k_runs)} carried "
            f"into a trial refinement; the rest are in k_candidates and are "
            f"a hypothesis this call did not test")

    kk, trials, k_trial_rows, k_diagnostics, k_caveats = _score_k_trials(
        k_runs, satellite_score, k_tie_width, parent.name)
    caveats.extend(k_caveats)
    if unstrained:
        tied_cell = [t for t, spec in declared.ties.items() if any(
            fnmatch.fnmatchcase(p, f"phases.{phase}.cell.*") for p in (t, *spec.sources))]
        caveats.append(
            f"nuclear_group='magnetic' lets a class refine the cell its own "
            f"symmetry allows, and {', '.join(unstrained)} did not: the nuclear "
            f"fit's tie on {', '.join(tied_cell)} states the magnetic cell as the "
            f"parent's carried over, and the class's own lattice strain stays at "
            f"zero. To refine it, pass a plan= with a stage that names "
            f"phases.{phase}.parent_cell.strain.*; or untie the cell, fit again, "
            f"then solve with stages that free the whole cell, as the built-in "
            f"ones do")
    if package_plan:
        for variable, rows in freed_drivers(declared, sorted(plan_freed)).items():
            caveats.append(
                f"the built-in plan refined {variable}, because a row it refines "
                f"follows it. {', '.join(rows)} moved with it. To keep it fixed: "
                f"set_vary({variable!r}, False), then solve")

    ordered, tied, verdict, why = _rank(trials, tie_width)

    # MOMENT_MINIMA_TIED speaks for the classes still in play, so it waits for
    # the ranking; the other classes keep ``minima`` and the n_minima caveat
    in_play = [(kk, t.class_index) for t in _in_play(trials, tied, tie_width)]
    if any(d.code == "K_VECTOR_UNSEPARATED" for d in k_diagnostics):
        k_runner, runs = next((k_i, ts) for k_i, ts in k_runs
                              if tuple(str(c) for c in k_i) == k_trial_rows[1].k)
        in_play.append((k_runner, max(_eligible_trials(runs),
                                      key=lambda t: t.delta_bic).class_index))
    tie_diagnostics = [
        tie for key in in_play if key in class_stops
        and (tie := _minima_tie(class_stops[key], tie_width)) is not None]

    # Issue #390's descent audit: after the winner is chosen, look one step down its
    # own group-subgroup lattice among the classes already enumerated at its
    # own k, and say plainly whether the ranking above missed a subgroup the
    # data actually prefers.
    subgroup_audit: tuple[SubgroupAudit, ...] = ()
    subgroup_note = ""
    descent_diagnostics: tuple[Diagnostic, ...] = ()
    if verdict == "solved" and ordered:
        winner_trial = ordered[0]
        winner_classes = next(
            (classes_i for k_try, _sets_i, classes_i in enumerated
             if k_try == kk), None)
        if (winner_classes is not None
                and 0 <= winner_trial.class_index < len(winner_classes)):
            winner_candidate = winner_classes[winner_trial.class_index][1]
            zero = all(c == 0 for c in kk)
            subgroup_audit, subgroup_note, descent_diagnostics = _descend(
                parent, winner_trial, winner_candidate, winner_classes,
                magnetic, g_map, plan, instrument, data, limits, tie_width,
                zero, declared, reference_counts={
                    i: ref_i[6] for (k_i, i), ref_i in reference_of.items()
                    if k_i == kk})
    # what the channels left out could have said, read before the winner's
    # closing stage so that every class is compared as it was ranked (#2542)
    eligible = _eligible_trials(ordered)
    if eligible:
        leader = max(eligible, key=lambda t: t.delta_bic)
        try:
            apart = rival_differences(ordered, leader, data, limits, [
                # by index: the solved phase under the name ``self.phase``
                # gives, and another that shares a name with its index
                n if i == phase or names.count(n) == 1 else f"{n} (phases.{i})"
                for i, n in enumerate(names)])
        except Exception as exc:      # noqa: BLE001 - reported, never swallowed
            caveats.append(
                f"how far the classes differ in the channels left out of the "
                f"fit could not be computed ({type(exc).__name__}: {exc}), so "
                f"every trial's from_leader is None")
        else:
            ordered = tuple(replace(t, from_leader=apart.get(t.class_index))
                            for t in ordered)
    if package_plan and verdict == "solved" and ordered:
        try:
            closed = _close(ordered[0], data, limits, mask)
        except Exception as exc:      # noqa: BLE001 - reported, never swallowed
            caveats.append(
                f"class {ordered[0].class_index}, the winner: its closing stage "
                f"raised {type(exc).__name__}: {exc}, so its Rwp, GoF, R_mag and "
                f"moments are the ranked fit's, at the declared stages' windows")
        else:
            ordered = (closed, *ordered[1:])
            caveats.append(
                f"class {closed.class_index}, the winner: its Rwp, GoF, R_mag "
                f"and moments are from a closing stage at windows dropping "
                f"{CLOSING_WINDOW_TOL:g} of each peak, run after the ranking; its "
                f"ΔBIC, the other rows and the nuclear reference are at the "
                f"declared stages' windows, where every trial was ranked")
            if closed.fit_status != "converged":
                caveats.append(
                    f"class {closed.class_index}, the winner: its closing stage "
                    f"stopped at {closed.fit_status!r}, so its moments and their "
                    f"esds measure where the solver stopped rather than a "
                    f"minimum")
    # the refinements only the close continues from: a solution that kept
    # them would hold every trial's compiled model alive
    ordered = tuple(replace(t, _refinement=None, _plan=None, _stated=None)
                    for t in ordered)

    reference = _reported_reference(reference_of, references, kk, ordered, tied)
    if reference is not None:
        n_eff, n_raw = reference[6], reference[7]
        if n_eff >= n_raw:
            # f is floored at 1, and ``_effective_count`` reads N unchanged
            # where the reference carried no row with both esds (issue #270)
            caveats.append(
                f"ΔBIC charges the raw {n_raw} fitted channels: the nuclear "
                f"reference's fit gave no Bérar-Lelann factor above 1, or no "
                f"esd to measure one on, so the count is not corrected for "
                f"neighbouring channels sharing their misfit")
        else:
            caveats.append(
                f"ΔBIC charges {n_eff:.0f} observations, not the {n_raw} "
                f"fitted channels: N/f², with f = "
                f"{math.sqrt(n_raw / n_eff):.2f} the Bérar-Lelann factor of "
                f"the nuclear reference's fit (issue #270). Neighbouring "
                f"channels of one peak share the sign of their misfit, so the "
                f"raw count would charge the same misfit several times and let "
                f"any χ² gain outvote the parameter penalty")
    solution = MagneticSolution(
        verdict=verdict, reason=why, criterion=_CRITERION, phase=parent.name,
        space_group=parent.space_group,
        k=tuple(str(c) for c in kk), k_route=route, k_reason=reason,
        k_candidates=k_candidates,
        sites=tuple(label for _j, label, _i in magnetic),
        n_residual_peaks=counts[0], n_on_nuclear_lines=counts[1],
        n_on_forbidden_lattice_points=counts[2], n_unexplained=counts[3],
        trials=ordered, tied=tied, tie_width=tie_width, d_min=d_min,
        nuclear_rwp=reference[2] if reference else None,
        nuclear_gof=reference[3] if reference else None,
        nuclear_r_magnetic=reference[4] if reference else None,
        n_magnetic_channels=int(mask.sum()), caveats=tuple(caveats),
        k_trials=k_trial_rows,
        diagnostics=k_diagnostics + tuple(pair_diagnostics)
                   + tuple(tie_diagnostics)
                   + tuple(ion_g_diagnostics) + descent_diagnostics
                   + tuple(tied_note),
        subgroup_audit=subgroup_audit, subgroup_note=subgroup_note,
        _instrument=instrument)
    if cif_dir is not None:
        solution.write_magcifs(cif_dir)
    return solution


_CRITERION = (
    "ΔBIC against a nuclear reference refined under the same stages minus the "
    "moment paths (n_added = the rank of the moment rows the trial leaves "
    "free, jointly over its magnetic sites, read before the fit, held rows "
    "included), charged at the "
    "reference's N/f² observations; a supported moment (WP-1327's null test) "
    "is a precondition, and classes inside the tie width are an abstention, "
    "never a winner, listed fewest moment parameters first. The "
    "magnetic-only R, over the channels the nuclear model puts nothing on, is "
    "reported and ranks nothing. Never Rwp alone")


def _determinable(sets, site_label, candidate) -> int:
    for label, cs in sets:
        if label != site_label:
            continue
        for i, other in enumerate(cs):
            if other is candidate:
                return int(cs.determinable[i]) if cs.determinable else 0
    return 0


@dataclass(frozen=True)
class _MomentCount:
    """What a class's ΔBIC charges, read by :func:`_free_row_rank`."""

    #: the rank charged: moment parameters the pattern can determine
    k: int
    #: the independent moment rows the caller's plan never frees
    caller_fixed: tuple[str, ...]
    #: the smallest counted singular value, relative to the largest; ``None``
    #: when nothing is counted
    smallest_kept: float | None


def _free_row_rank(structure, instrument, data, ref, plan, *,
                   limits=None, draws: int = 3,
                   seed: int = 20260906, phase: int = 0) -> _MomentCount:
    """The joint rank of the moment rows a trial leaves free (ruled on #2273).

    Phase ``phase``'s rows alone: a carried phase's own moments are free in the
    nuclear reference too, so ΔBIC charges none of them.

    ΔBIC's k: the rank of ∂(shell intensities)/∂(free columns) over every
    moment row the plan can move, all sites together, so two sites whose
    families overlap in the pattern are charged what the pattern can tell
    apart, not each site's own count added up.  Read on ``structure``, the
    trial's statement **before the fit**, through ``ref``'s ties, holds and
    variables (``Refinement._table_for``, the table ``_plan_frees`` asks), with
    each atom's own form factor and Debye-Waller factor (the compiled model's
    ``moment_f2_grads``), at reflections of the data's range to
    :data:`SOLVE_D_MIN`, summed over equal-d shells.  The rank is taken at
    ``draws`` random moment points and the largest is kept, as
    :func:`~rietx.crystallography.magnetic.isotropy.determinable_amplitudes`
    does, at its floor :data:`~rietx.crystallography.magnetic.isotropy.AMPLITUDE_RANK_FLOOR`.

    A row can move when a column the plan frees reaches it
    (``ParameterTable.moving_paths``): a tied row moves with its source, and a
    row tied to a variable moves when the plan frees that variable, one answer
    to "can this row move?".  A row the plan never frees is a constraint of the
    model as stated, not charged, and the independent ones are listed
    (``caller_fixed``); a direction a stage frees and a later stage holds is
    charged.  A variable column is taken at its stated value, never drawn.
    """
    from ..crystallography.lattice import d_spacings
    from ..model.forward import compile_model
    from ..refine import _left_free

    table = ref._table_for(structure)
    freed = {p for stage in plan.run_stages()
             for p in _left_free(table.would_free(stage.turn_on), stage)}
    dof = _moments.MOMENT_DOF_PATH
    caller_fixed = tuple(e.path for e in table.entries
                         if _is_moment_of(e.path, phase) and e.tie is None
                         and not e.locked and e.path not in freed)
    table.set_vary(["*"], False)
    table.set_vary(sorted(freed), True)
    moving = set(table.moving_paths)
    rows = [(i, e.path) for i, e in enumerate(table.entries)
            if e.path in moving and _is_moment_of(e.path, phase)]
    if not rows:
        return _MomentCount(0, caller_fixed, None)
    index = [i for i, _p in rows]
    cols = np.flatnonzero(np.any(
        table.reach_block().tocsr()[index, :].toarray() != 0.0, axis=0))
    model = compile_model(structure, instrument, data, mode="rietveld",
                          two_theta_limits=limits)
    where = [(*_atom_paths.locate(p, structure.phases), int(p.rsplit("dof", 1)[1]))
             for _i, p in rows]
    rng = np.random.default_rng(seed)
    best, smallest = 0, None
    for _ in range(draws):
        theta = table.x0()
        for c in cols:
            path = table.free_paths[c]
            if not dof.match(path):
                continue
            ip, j = _atom_paths.locate(path, structure.phases)
            kk = int(path.rsplit("dof", 1)[1])
            n = model.phases[ip].magnetic.n_dofs(j)
            if kk == 0:       # the modulus, signed on a one-row site
                value = rng.uniform(1.0, 3.0) * (rng.choice((-1.0, 1.0))
                                                 if n == 1 else 1.0)
            elif n == 2 or kk == 2:     # an azimuth
                value = rng.uniform(0.0, 2.0 * math.pi)
            else:                       # a polar angle, off the poles
                value = rng.uniform(0.3, math.pi - 0.3)
            scale = table._value_scale.get(path)
            theta[c] = value if scale is None else value / scale
        values = table.decode(theta)
        # C on an affine table; a moment a formula sets has its row only here
        reach = table.finite_slopes(theta).tocsr()[index, :].toarray()[:, cols]
        blocks = []
        for ip in sorted({w[0] for w in where}):
            grads = model.moment_f2_grads(ip, values)
            cp = model.phases[ip]
            cell = tuple(values[f"phases.{ip}.cell.{x}"]
                         for x in ("a", "b", "c", "alpha", "beta", "gamma"))
            d = np.asarray(d_spacings(cp.reflections.index, *cell),
                           dtype=np.float64)
            keep = np.flatnonzero(d >= SOLVE_D_MIN * (1.0 - 1e-9))
            if keep.size == 0:
                continue
            mult = np.asarray(cp.reflections.multiplicity, dtype=np.float64)
            mine = [r for r, w in enumerate(where) if w[0] == ip]
            g = np.stack([mult[keep] * np.asarray(grads[(where[r][1], where[r][2])],
                                                  dtype=np.float64)[keep]
                          for r in mine], axis=1)
            order = np.argsort(-d[keep], kind="stable")
            dk = d[keep][order]
            starts = [0]          # isotropy.reflections' shell rule
            for i in range(1, len(dk)):
                if abs(dk[i] - dk[starts[-1]]) > 1e-9 * dk[starts[-1]]:
                    starts.append(i)
            shells = np.add.reduceat(g[order], starts, axis=0)
            blocks.append(shells @ reach[mine])
        if not blocks:
            continue
        s = lapack.svd(np.vstack(blocks), compute_uv=False)
        if not s.size or s.max() <= 0.0:
            continue
        rel = s / s.max()
        rank = int(np.sum(rel > _isotropy.AMPLITUDE_RANK_FLOOR))
        kept = float(rel[rank - 1]) if rank else None
        if rank > best:
            best, smallest = rank, kept
        elif rank == best and kept is not None:
            smallest = kept if smallest is None else min(smallest, kept)
    return _MomentCount(best, caller_fixed, smallest)


def _rank_is_marginal(count: _MomentCount) -> bool:
    """Whether a counted singular value sits within
    :data:`SOLVE_RANK_MARGIN_DECADES` above the floor."""
    return (count.smallest_kept is not None
            and count.smallest_kept <= _isotropy.AMPLITUDE_RANK_FLOOR
            * 10.0 ** SOLVE_RANK_MARGIN_DECADES)


def _merge_classes(sets):
    """Global powder-equivalence classes over every named site's candidate set.

    Two links, and both are needed.  **Within** one site M-7's
    ``equivalence_classes`` is the authority: it is the Shirane test, run on
    the shell intensities of the two families.  **Across** sites the link is
    *identity of the magnetic space group*: the group is the refinable object
    (WP-1418 § Goal) and every site's moment family follows from it through
    ``allowed_moment_basis``, so the same operator list reached from two sites'
    representations is one candidate model and must be refined once.

    The representative of a class is its **smallest** family — fewest free
    amplitudes, then the BNS number for determinism — because that is the model
    a trial should state when several describe the same pattern.

    **What this does not detect** is a degeneracy that exists only *jointly*:
    two groups that no single site's powder average separates but whose
    combination over two sites does, or vice versa.  A joint-representation
    treatment is M-10's; here the classes are per-site and merged, and a class
    with members from more than one site is named as such in the report.
    """
    entries: list[tuple[str, int, MagneticCandidate]] = []
    for label, cs in sets:
        for i, candidate in enumerate(cs):
            entries.append((label, i, candidate))
    parent = list(range(len(entries)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    position = {(label, i): n for n, (label, i, _c) in enumerate(entries)}
    for label, cs in sets:
        for members in cs.classes:
            for other in members[1:]:
                union(position[(label, members[0])], position[(label, other)])
    signature: dict[tuple, int] = {}
    for n, (_label, _i, candidate) in enumerate(entries):
        ops, cent = candidate.group.xyz_strings()
        key = (frozenset(ops), frozenset(cent))
        if key in signature:
            union(signature[key], n)
        else:
            signature[key] = n

    groups: dict[int, list[int]] = {}
    for n in range(len(entries)):
        groups.setdefault(find(n), []).append(n)
    out = []
    for members in sorted(groups.values(), key=lambda m: m[0]):
        rows = [entries[n] for n in members]
        rows.sort(key=lambda r: (r[2].free_amplitudes, r[2].bns_number,
                                 r[2].label))
        label, _i, candidate = rows[0]
        names = tuple(f"{c.bns_number} {c.label}"
                      + (f" @{site}" if len(sets) > 1 else "")
                      for site, _n, c in rows)
        out.append((names, candidate, label))
    return out
