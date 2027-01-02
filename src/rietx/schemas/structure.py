"""Crystal-structure schemas: ``Structure`` → ``Phase`` → ``Atom``.

Conventions
-----------
* Fractional coordinates; occupancies are site fractions, 1 for a full site.
  The schema bounds an occupancy at 0 only (WP-2002, the B9 ruling).  A
  refined value above 1 is legal, and expected where a mixed site declared as
  its lighter species refines site scattering; it raises
  ``OCCUPANCY_ABOVE_ONE``.
* Atomic displacement: isotropic ``Biso`` in Å² with ``Biso = 8π² Uiso``
  (International Tables C) by default, or an optional anisotropic ``AnisoU``
  block per atom carrying the CIF U^ij tensor (Å²).
* The structure-factor sum runs over the symmetry orbit of each listed atom
  (asymmetric-unit atoms only should be listed), with reflection multiplicity
  applied to |F|² — the standard Rietveld formulation (Rietveld, 1969,
  J. Appl. Cryst. 2, 65).
"""

from __future__ import annotations

import functools
import math
import numbers
import os
import re
import warnings
from collections.abc import Mapping, Sequence
from types import SimpleNamespace
from typing import Annotated, Any, ClassVar, Literal

from pydantic import (
    BeforeValidator,
    Field,
    PrivateAttr,
    ValidationInfo,
    field_serializer,
    field_validator,
    model_validator,
)

from .. import _atom_paths, _symcode
from .._nearmiss import did_you_mean
from .common import (
    SCHEMA_VERSION,
    Base,
    Mode,
    Parameter,
    _InheritsDeclaredDefaults,
    combined_setting,
    phase_modes,
    reading_stored_document,
    stamp_model,
    validating_edit_candidate,
)
from .modulation import Modulation, check_phase_modulation
from .peak_equation import PeakEquation, Table1D, check_level, check_tables


def _declared_extinction() -> Parameter:
    """The range and unit a declared extinction coefficient takes (WP-1944)."""
    return Parameter(value=0.0, min=0.0, unit="um^2")

#: A lower bound at or under this is a bound at zero to
#: :meth:`PreferredOrientation._r_bound_is_reachable`.  It is the value under
#: which a stored ``min`` meant no bound at all before schema 0.46 (WP-1938),
#: so no stored document repairs differently.
_ZERO_BOUND = 1e-12

#: The floor on the March coefficient r, a pole guard and nothing more.  r = 1
#: is the identity, and r < 1 / r > 1 map to platy / needle habit (the mapping
#: flips between reflection and transmission geometry — see
#: :mod:`rietx.model.preferred_orientation`).  The March factor
#: (r²cos²α + sin²α/r)^(−3/2) divides by r, so r = 0 is a pole, and any r > 0
#: is defined.  At this floor the largest factor (α = 0) is r⁻³ = 1e18, its
#: r-derivative 3r⁻⁴ = 3e24, and the smallest factor (α = 90°) r^1.5 = 1e-9.
#: Every one is finite in fp64 at every angle because
#: :func:`~rietx.model.preferred_orientation.cos2_alpha` clamps cos²α to
#: [0, 1]: unclamped, an on-axis reflection can round to 1 + 2.2e-16, and below
#: r ≈ 6e-6 (where 2.2e-16/r equals r²) the bracket is then negative and the
#: factor NaN (WP-2018 C29).  Below that r the on-axis factor is set by the
#: rounding of cos²α rather than by r, so the floor guards the pole and makes
#: the model and its column defined on the bound itself (root CLAUDE.md
#: § Invariants); it does not make the factor there accurate.  The floor sits
#: far above :data:`_ZERO_BOUND`, so a stored ``min`` at it is never read as a
#: bound at zero.
#:
#: Until 1.10 the floor was 0.15, chosen on an Rwp comparison (WP-1028 §(e)).
#: A smaller r is still a physical texture, and a pressed clay or mica plate
#: can need one, so the B9 ruling of 2026-10-19 (WP-2002) took the floor down
#: to the pole guard and removed the ceiling of 6.  There is no upper limit:
#: as r grows the factor tends to a perfect fibre texture and stays finite.
#: GSAS-II, FullProf and TOPAS set no default March-Dollase bound.
MARCH_R_MIN = 1e-6

def _op_key(op) -> tuple[tuple[int, ...], tuple[int, ...]]:
    """One symmetry operation as an exact hashable key, modulo a lattice shift.

    gemmi stores both parts scaled by ``Op.DEN`` (24), so the rotation is an
    exact integer 3×3 and the translation an exact integer triple; reducing the
    translation modulo ``DEN`` is what makes ``x,y,z`` and ``x+1,y,z`` the same
    operation, which they are.  Used to compare operation lists and to test
    closure under composition without ever comparing floats.
    """
    return (tuple(int(v) for row in op.rot for v in row),
            tuple(int(v) % op.DEN for v in op.tran))


def _setting_matching(space_group: str, listed: set) -> str | None:
    """The tabulated setting of ``space_group``'s type whose operations are
    ``listed``, or ``None`` (issue #1835).

    A list printed under a bare two-origin symbol (``F d -3 m``) is often the
    other origin's: the same group, refused as a different one, with the
    doubled-cell remedy that does not apply.  Every setting gemmi tabulates
    for the type's number is compared, so a monoclinic list under the wrong
    unique axis is named the same way.
    """
    import gemmi

    from ..crystallography.symmetry import get_spacegroup

    try:
        number = get_spacegroup(space_group).number
    except ValueError:
        return None
    for entry in gemmi.spacegroup_table():
        if entry.number == number and {
                _op_key(op) for op in entry.operations()} == listed:
            return entry.xhm()
    return None


@functools.lru_cache(maxsize=64)
def _operation_list_refusal(xyz: tuple[str, ...],
                            space_group: str | None) -> str | None:
    """Why an operation list is refused, after ``"phase 'name'"``; else ``None``.

    ``Phase._operations_are_a_group``'s arithmetic, cached on the list and the
    plain symbol it must agree with (``None`` for a bracketed label, which
    claims no agreement).  The closure test composes every pair, 36 864 gemmi
    products for ``F d -3 m:2``'s 192 operations, and ``validate_assignment``
    reruns the validator on every assignment to any ``Phase`` field and every
    history load; the answer is a function of these two arguments alone, so
    it is computed once per list rather than once per assignment.
    """
    import gemmi

    ops = [gemmi.Op(s) for s in xyz]
    listed = {_op_key(op) for op in ops}
    if _op_key(gemmi.Op("x,y,z")) not in listed:
        return (f": symmetry_operations has {len(ops)} operation(s) and the "
                f"identity 'x,y,z' is not one of them, so the list is not a "
                f"group and the atoms listed are not in their own orbits")
    for a in ops:
        for b in ops:
            if _op_key(a * b) not in listed:
                return (f": symmetry_operations is not closed under "
                        f"composition — {a.triplet()!r} times "
                        f"{b.triplet()!r} is {(a * b).triplet()!r}, which is "
                        f"not in the list (modulo a lattice translation). A "
                        f"partial operation list gives partial site orbits, "
                        f"so |F|² would be wrong by a factor with nothing to "
                        f"show it")
    if space_group is None:
        return None
    from ..crystallography.symmetry import get_spacegroup

    try:
        symbol_ops = {_op_key(op)
                      for op in get_spacegroup(space_group).operations()}
    except ValueError as exc:
        return (f": space_group {space_group!r} is neither a symbol this "
                f"package resolves nor a bracketed label ({exc}). A phase "
                f"carrying symmetry_operations still needs a label: the "
                f"symbol the list agrees with, or the closest type in "
                f"brackets")
    if symbol_ops != listed:
        other = _setting_matching(space_group, listed)
        if other is not None:
            return (f" declares {len(listed)} symmetry_operations and the space "
                    f"group {space_group!r}, and the list is that type's other "
                    f"setting: it equals the operations of {other!r} "
                    f"operation for operation. Label the phase {other!r}")
        missing = len(symbol_ops - listed)
        extra = len(listed - symbol_ops)
        return (f" declares {len(listed)} symmetry_operations and the space "
                f"group {space_group!r}, which generates {len(symbol_ops)} — "
                f"and they are not the same group: {missing} of the symbol's "
                f"operations are missing from the list and {extra} of the "
                f"list's are not in the symbol. The site orbits and the "
                f"systematic absences would differ between the two, so this "
                f"is refused rather than resolved. If the symbol is only the "
                f"closest *type* — which is what a doubled cell does to a "
                f"glide, turning its half into a quarter no symbol carries — "
                f"say so by bracketing the label, as in "
                f"'{space_group} [unnamed in this cell]'")
    return None


#: Species of the mandatory dummy atom a Le Bail-only phase carries
#: (:func:`lebail_scaffold`).  Carbon because its K edge (284 eV) is nowhere near
#: any laboratory or ordinary synchrotron wavelength, so ``dispersion.resolve`` —
#: on by default since v1.0 — can never refuse it, and because the choice is
#: inert: ``_run_stage`` force-fixes every ``.atoms.`` path in lebail mode, so the
#: atom sets the *starting* per-hkl intensities and nothing else.
#:
#: Here rather than in :mod:`rietx.indexing.workflow`, which owned it first, only
#: because the scaffold moved: a cell typed into the GUI reaches it without
#: indexing (WP-1206).  That module re-exports the name.
DUMMY_SPECIES = "C"

#: The label :func:`lebail_scaffold` gives that atom, which tells it from a
#: real one-carbon phase (:func:`is_scaffold_phase`).
SCAFFOLD_LABEL = "X"


class Cell(Base):
    """The lattice parameters: three lengths (Å) and three angles (degrees).

    Crystal-system constraints (e.g. cubic ``a=b=c``, α=β=γ=90°) are enforced
    by the parameter-vector compiler from the space group, not stored here.

    The six parameters carry no default box (``min=-inf, max=inf``, like
    every other bare ``Parameter`` field), on purpose (issue #283, WP-1528).
    A finite stored bound is the *caller's claim*, shown in ``ParameterRow``
    and the ``.rxt`` document, and a box here would be a claim the user
    never made.  Under ``solver="trf"`` there is a second ground: scipy scales
    its trust region by the distance to the bounds, so a box changes the step
    even when it is never reached (windowing every phase took the IUCr
    ``cpd-1c`` refit from 82 iterations to its 400 budget, and its corundum
    fraction from 6.30 to 9.04 wt %; those figures are TRF measurements).  The
    default ``solver="lm"`` reads a box only when a step reaches it.  The limit
    is applied to the answer instead, by the post-solve
    :func:`~rietx.refine.reset_cell_runaway`, which puts a runaway phase's
    cell back at the stage's start (``CELL_RUNAWAY``), and a phase the data
    cannot see has its cell held (``StageResult.held``).  A
    degenerate cell reached by the unbounded search is refused by
    :func:`~rietx.crystallography.lattice.d_spacings` and neutralised by the
    solver's own guard (``CELL_DEGENERATE_PROBE``).
    """

    a: Parameter
    b: Parameter
    c: Parameter
    alpha: Parameter
    beta: Parameter
    gamma: Parameter

    @classmethod
    def cubic(cls, a: float, *, vary: bool | None = None) -> "Cell":
        return cls(
            a=Parameter(value=a, vary=vary),
            b=Parameter(value=a),
            c=Parameter(value=a),
            alpha=Parameter(value=90.0),
            beta=Parameter(value=90.0),
            gamma=Parameter(value=90.0),
        )

    def lengths_angles(self) -> tuple[float, float, float, float, float, float]:
        return (self.a.value, self.b.value, self.c.value,
                self.alpha.value, self.beta.value, self.gamma.value)


class AnisoU(_InheritsDeclaredDefaults):
    """Anisotropic displacement tensor in the CIF ``U^ij`` convention (Å²).

    The Debye-Waller factor is T(h) = exp(−2π² Σ_ij U^ij h_i h_j a*_i a*_j)
    — the ``_atom_site_aniso_U_ij`` definition, so these are exactly the
    numbers a CIF carries.  Conversions to U*, U_cart and U_eq, and the
    positive-definiteness test, live in ``crystallography.adp``.

    Components refine through site-symmetry-allowed *patterns*, not one by
    one: :class:`~rietx.params.vector.ParameterTable` ties each component to
    ``phases.i.atoms.j.adp.k`` DOFs derived from
    ``crystallography.wyckoff.adp_basis``.  Setting ``vary=True`` on any
    component frees all of the site's allowed patterns; ``min``/``max`` on a
    component are inert (the DOFs are unbounded — positive-definiteness is
    enforced by a diagnostic, not by box bounds, because the physical
    constraint couples all six components).
    """

    u11: Parameter
    u22: Parameter
    u33: Parameter
    u12: Parameter = Field(default_factory=lambda: Parameter(value=0.0, unit="A^2"))
    u13: Parameter = Field(default_factory=lambda: Parameter(value=0.0, unit="A^2"))
    u23: Parameter = Field(default_factory=lambda: Parameter(value=0.0, unit="A^2"))
    # The atom's ``(x, y, z, occ)`` where a fit ended with this tensor on a
    # position that forbids it to one atom
    # (``crystallography.twins.keep_landed_tensors``, WP-2418).  Private, so no
    # document stores it and a model read back is checked as a statement.
    _landed_at: tuple[float, float, float, float] | None = PrivateAttr(default=None)

    def values(self) -> tuple[float, float, float, float, float, float]:
        """(U11, U22, U33, U12, U13, U23) — the order used everywhere."""
        return (self.u11.value, self.u22.value, self.u33.value,
                self.u12.value, self.u13.value, self.u23.value)

    @classmethod
    def from_values(cls, u6, *, vary: bool | None = None) -> "AnisoU":
        return cls(**{n: Parameter(value=float(v), vary=vary, unit="A^2")
                      for n, v in zip(("u11", "u22", "u33", "u12", "u13", "u23"),
                                      u6, strict=True)})

    @classmethod
    def isotropic(cls, uiso: float, cell: "Cell", *, vary: bool | None = None) -> "AnisoU":
        """The tensor equivalent to an isotropic Uiso in *this* cell.

        Not Uiso·δ_ij except when the reciprocal axes are orthogonal — see
        ``crystallography.adp.isotropic_u6``.
        """
        from ..crystallography.adp import isotropic_u6

        return cls.from_values(isotropic_u6(uiso, cell.lengths_angles()), vary=vary)


class PreferredOrientation(_InheritsDeclaredDefaults):
    """Single-axis March-Dollase preferred-orientation correction (Dollase 1986).

    Attributes
    ----------
    axis
        The direction the grains align along, as the whole-number hkl of a plane
        whose normal it is.

    Notes
    -----
    Multiplies each reflection's intensity by the March factor averaged over
    the reflection's symmetry orbit; ``axis`` is the crystallographic direction
    of preferred alignment given as **integer hkl indices** (a reciprocal-
    lattice / plane-normal direction, the convention GSAS-II and FullProf use),
    and ``r`` is the refinable March coefficient.  The physics and the
    r < 1 / r > 1 → platy / needle mapping (which flips between reflection and
    transmission geometry) live in :mod:`rietx.model.preferred_orientation`.

    ``r`` is bounded strictly positive and **defaults to 1.0, left to the plan** —
    r ≡ 1 is exactly the no-correction case, so a phase carrying this block
    but not refining it is bit-identical to one without it.

    **In a cubic phase, start r away from 1.**  The orbit mean of cos²α is 1/3
    there for every axis, so P is stationary at r = 1 and a solve that starts
    on it stays on it, and says so (``FLAT_DIRECTION``).  A minimum can lie on
    each side, so fit from a start on each, the first of them the report's
    ``TextureCandidate.march_coefficient`` for the axis where it is not
    ``None``.  Where the two fits are about as good, the data do not fix r's side.

    **The floor is :data:`MARCH_R_MIN`, not 0** (WP-1028 §(e)).  The March
    factor divides by r, so at r = 0 the residual becomes inf/NaN, nothing
    raises, and the solver grinds its whole budget on garbage — measured
    before WP-1938, a 3-second stage that had not returned after ten minutes.
    The floor guards that pole and nothing else, and there is no ceiling
    (WP-2002): every r > 0 is a texture, and how strong a texture a specimen
    has is the data's to say.
    """

    axis: tuple[int, int, int]
    r: Parameter = Field(
        default_factory=lambda: Parameter(value=1.0, min=MARCH_R_MIN)
    )

    @model_validator(mode="after")
    def _axis_nonzero(self) -> "PreferredOrientation":
        if all(h == 0 for h in self.axis):
            raise ValueError("preferred-orientation axis (0,0,0) has no direction")
        return self

    @model_validator(mode="after")
    def _r_bound_is_reachable(self) -> "PreferredOrientation":
        """Repair a lower bound at zero, where the March factor's pole is.

        Only fires on a bound *at or below* :data:`_ZERO_BOUND`.  Any positive
        bound a caller chose is left alone.  This exists because the broken
        bound outlives the default: a JSON project or a history node written
        before this fix carries ``min: 0.0`` explicitly, and would deserialize
        straight back into the stall.  A stored ``max`` is the caller's and is
        kept, finite or not; one written before 1.10 carries the old ceiling of
        6 and keeps it (WP-2002 migrates no stored bound).
        """
        if self.r.min <= _ZERO_BOUND:
            self.r.min = MARCH_R_MIN
        self.r.value = min(max(self.r.value, self.r.min), self.r.max)
        return self


#: A texture coefficient's name, GSAS-II's C(l, n) without bracket or comma:
#: ``c4_0``, ``c4_4``, ``c4_neg4``.  ``crystallography.spherical_harmonics``
#: writes them, and the table refuses one the Laue class does not allow.
_TEXTURE_NAME = re.compile(r"c(\d+)_(neg)?(\d+)")


class SphericalHarmonicTexture(_InheritsDeclaredDefaults):
    """Spherical-harmonics preferred-orientation correction (Von Dreele 1997).

    Multiplies each reflection's intensity by

        P_h = 1 + Σ_l (4π/(2l+1)) · Σ_n C_l^n · k_l(ψ) · K_l^n(h)

    over the even degrees l = 2 … ``order`` (J. Appl. Cryst. 30, 517, his
    eq. 2-3 under cylindrical sample symmetry).  K are the symmetrised
    harmonics of the reflection's direction, and k_l(ψ) is the sample
    harmonic at the geometry's angle between the scattering vector and the
    specimen's symmetry axis.  The conventions, the frame and the names are
    :mod:`rietx.crystallography.spherical_harmonics`'s.

    ``coefficients`` maps a term's name to its C.  A term the map leaves out
    is C = 0 and held.  Which terms exist depends on the Laue class, and only
    the operators know that, so ``ParameterTable`` makes one entry per allowed
    term and refuses a name the class does not allow.  The same table refuses
    an order with no allowed term (a cubic class at order 2).  C = 0
    everywhere is exactly P = 1, so a phase carrying this block unrefined is
    bit-identical to one without it.  The coefficients are unbounded, because
    P ≥ 0 couples them all and so cannot be a box.

    Attributes
    ----------
    order
        The highest degree of harmonic used, an even number from 2. A higher order
        can follow a sharper texture and has more coefficients.
    coefficients
        The coefficients by name. ``c4_0`` is degree 4, term 0. 0 for every one is a
        powder with no texture. A name that the symmetry allows and that is not here
        starts at 0.
    """

    order: int
    coefficients: dict[str, Parameter] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _even_order_and_known_names(self) -> "SphericalHarmonicTexture":
        if self.order < 2 or self.order % 2:
            raise ValueError(
                f"texture order {self.order}: it must be even and at least 2. A "
                "powder pattern obeys Friedel's law, so odd degrees cannot be "
                "measured, and degree 0 is the phase scale")
        for name in self.coefficients:
            match = _TEXTURE_NAME.fullmatch(name)
            degree = int(match.group(1)) if match else -1
            n = int(match.group(3)) if match else -1
            if not match or degree % 2 or not 2 <= degree <= self.order or n > degree:
                raise ValueError(
                    f"texture coefficient {name!r}: a name is c<l>_<n> or "
                    f"c<l>_neg<n> with l even from 2 to the order "
                    f"({self.order}) and n at most l, as in c4_0 or c4_neg4")
        return self


def _s() -> Parameter:
    return Parameter(value=0.0, unit="1e-12 A^-4")


class StephensStrain(_InheritsDeclaredDefaults):
    """Anisotropic strain broadening coefficients ``S_HKL`` (Stephens, 1999).

    The variance of M = 1/d² across the crystallites is a homogeneous quartic
    in the Miller indices, σ²(M) = 10⁻¹²·Σ S_HKL h^H k^K l^L, which turns into
    an **hkl-dependent** Lorentzian width Λ(hkl)·tanθ — the physics, the units
    (S_HKL in 10⁻¹² Å⁻⁴) and the FWHM-not-σ convention are all documented in
    :mod:`rietx.crystallography.stephens`, which also derives the
    Laue-allowed subspace.

    Like :class:`AnisoU`, the components refine through symmetry-allowed
    *patterns* rather than one by one: ``ParameterTable`` ties them to
    ``phases.i.strain.k`` DOFs and the values are **absolute**
    (S = Σₖ θₖ·Bₖ), so the lattice symmetry is enforced exactly and a set of
    coefficients outside the allowed subspace is an error, not something to
    silently symmetrise.  ``min``/``max`` on a component are inert: σ²(M) ≥ 0
    couples all fifteen, so positivity is not a box.  The default LM driver
    holds it as a linear inequality, in a joint fit too.  Under
    ``solver="trf"`` it is a diagnostic (``STEPHENS_STRAIN_NOT_POSITIVE``).

    Build one with :meth:`isotropic` — all-zero coefficients are the exact
    no-broadening identity, but they sit at the √ cusp of the width law where
    the derivative is unbounded, so refining from there is rejected.
    """

    s400: Parameter = Field(default_factory=_s)
    s310: Parameter = Field(default_factory=_s)
    s301: Parameter = Field(default_factory=_s)
    s220: Parameter = Field(default_factory=_s)
    s211: Parameter = Field(default_factory=_s)
    s202: Parameter = Field(default_factory=_s)
    s130: Parameter = Field(default_factory=_s)
    s121: Parameter = Field(default_factory=_s)
    s112: Parameter = Field(default_factory=_s)
    s103: Parameter = Field(default_factory=_s)
    s040: Parameter = Field(default_factory=_s)
    s031: Parameter = Field(default_factory=_s)
    s022: Parameter = Field(default_factory=_s)
    s013: Parameter = Field(default_factory=_s)
    s004: Parameter = Field(default_factory=_s)

    def values(self) -> tuple[float, ...]:
        """The fifteen coefficients in ``crystallography.stephens.S_NAMES`` order."""
        from ..crystallography.stephens import S_NAMES

        return tuple(getattr(self, n).value for n in S_NAMES)

    @classmethod
    def from_values(cls, s15, *, vary: bool | None = None) -> "StephensStrain":
        from ..crystallography.stephens import S_NAMES

        return cls(**{n: Parameter(value=float(v), vary=vary, unit="1e-12 A^-4")
                      for n, v in zip(S_NAMES, s15, strict=True)})

    @classmethod
    def isotropic(cls, microstrain: float, cell: "Cell", *, vary: bool | None = None
                  ) -> "StephensStrain":
        """The coefficients giving σ(M)/M ≡ ``microstrain``·10⁻⁶ for every hkl.

        M² is a Laue invariant in any group, so this point lies *exactly* in
        the allowed subspace whatever the symmetry — the rank-4 analogue of
        :meth:`AnisoU.isotropic`.  ``microstrain`` is ΔM/M = 2·Δd/d in ppm;
        1000 (0.1 % in ΔM/M) is a reasonable start for a broadened lab pattern.
        The setting defaults to ``None``, left to the plan, whose
        sample-broadening stage frees the block (WP-2341).  ``vary=True``
        refines it in every fit, so the plan must free it at one of its stages.

        A negative, infinite or nan ``microstrain`` is refused.
        """
        from ..crystallography.stephens import isotropic_coefficients

        # asked before the square, which makes a negative strain a positive one
        if not 0.0 <= microstrain < math.inf:
            raise ValueError(
                f"microstrain={microstrain!r} is not a strain: pass the spread of "
                "ΔM/M, a width in ppm, such as 1000")
        return cls.from_values(
            isotropic_coefficients(cell.lengths_angles(), microstrain), vary=vary)


#: A moment this small is *at the floor*: the direction of a moment of this
#: length is not a fact about the sample, and |F_m|² ∝ m² makes its Jacobian
#: column vanish with it.  A moment block whose modulus sits here is held and
#: reported unsupported (WP-1327, the shape WP-1301 uses for a phase the data
#: cannot see).  0.001 μ_B is three orders below the smallest ordered moment a
#: powder measurement resolves and two below the esd of a good one, so it is a
#: floor rather than a threshold anyone could argue about.
MOMENT_FLOOR_MU_B = 1e-3


class Moment(_InheritsDeclaredDefaults):
    """A magnetic moment on a site, in crystal-axis components (μ_B).

    The components are the magCIF ``_atom_site_moment.crystalaxis_*``
    convention (COMCIFS ``magnetic_dic``): "a right-handed basis of **unit
    vectors** parallel to the unit-cell basis vectors".  That basis is oblique
    whenever the cell is, so |m| is √(mᵀ·G·m) with G the unit-vector metric and
    **not** √(Σmᵢ²) — on hexagonal axes the moment (1, 1, 0) is 1 μ_B, not √2
    (``crystallography.magnetic.operators.moment_magnitude``).

    **The components are not the refined parameters.**  A moment refines
    through ``phases.i.atoms.j.moment.dof<k>`` — a modulus and, where the site
    symmetry allows a direction to move at all, one or two angles inside the
    allowed subspace — because a direction a powder average cannot determine
    has to be a *column* something can name (Shirane, 1959; WP-1327).  These
    three are written back from those DOFs at the end of a stage, carry
    ``vary`` as the *intent* that frees the DOFs, and their ``stderr`` stays
    ``None``: the esd of this block lives on the modulus, which is the quantity
    the data measures.

    ``ion`` is the magnetic form-factor key — ``"Cr3+"``, ``"Ho3+"`` — and is
    **not** ``Atom.species``: the nuclear scattering length is keyed by
    nuclide and the form factor by oxidation state, and an ion the table does
    not carry is refused by name rather than mapped to a neighbour.  A bare
    element (``"Fe"``) is refused too, naming the ions to choose from, since
    the moment depends on the oxidation state; ``"Fe0"`` is the neutral
    atom.  ``g`` is
    the Landé factor; ``None`` means the spin-only 2 for a 3d/4d ion and is
    **refused** for a 4f/5f one, where the ⟨j₂⟩ term does not vanish
    (``crystallography.magnetic.form_factor``).
    """

    crystalaxis_x: Parameter = Field(
        default_factory=lambda: Parameter(value=0.0, unit="mu_B"))
    crystalaxis_y: Parameter = Field(
        default_factory=lambda: Parameter(value=0.0, unit="mu_B"))
    crystalaxis_z: Parameter = Field(
        default_factory=lambda: Parameter(value=0.0, unit="mu_B"))
    ion: str
    g: float | None = None

    def values(self) -> tuple[float, float, float]:
        """The three crystal-axis components, in the CIF tag order."""
        return (self.crystalaxis_x.value, self.crystalaxis_y.value,
                self.crystalaxis_z.value)

    @property
    def vary(self) -> bool | None:
        """The block's refine setting, combined from its three components.

        ``False`` (fixed) when any component is fixed, ``True`` (refine) when
        any is set to refine and none is fixed, ``None`` (left to the plan)
        otherwise: the rule every derived row follows
        (:func:`~rietx.schemas.common.combined_setting`, WP-2341).
        """
        return combined_setting(getattr(self, n).vary for n in MOMENT_COMPONENTS)

    @classmethod
    def from_values(cls, components, ion: str, *, g: float | None = None,
                    vary: bool | None = None) -> "Moment":
        """A block from three crystal-axis components in μ_B."""
        mx, my, mz = (float(c) for c in components)
        return cls(
            crystalaxis_x=Parameter(value=mx, vary=vary, unit="mu_B"),
            crystalaxis_y=Parameter(value=my, vary=vary, unit="mu_B"),
            crystalaxis_z=Parameter(value=mz, vary=vary, unit="mu_B"),
            ion=ion, g=g)


#: The three component field names, in the magCIF tag order.  Named once
#: because the parameter table, the write-back and the exporters all walk them
#: and a fourth spelling of the same list is a fourth place to forget one.
MOMENT_COMPONENTS = ("crystalaxis_x", "crystalaxis_y", "crystalaxis_z")

#: The Biso, in Å², a site starts at when nothing states one: an :class:`Atom`
#: built without ``biso``, and a CIF, recipe or TOPAS site with no ADP.  No
#: stated source.  Behind the closing stage a start of 1.5 lands within 0.07
#: plain esd of it on FAP, cpd-1a and 11-BM NAC, while LaB6's two starts reach
#: mirrored axial minima (``tests/test_staged_start_invariance.py``, WP-2002).
BISO_SEED = 0.5


class Atom(_InheritsDeclaredDefaults):
    """One site in the asymmetric unit.

    Attributes
    ----------
    label
        The site's label, such as ``O1``. It names the atom in every parameter path.
    species
        The element or ion whose scattering factor the site takes, such as ``La`` or
        ``Fe3+``.
    aniso
        Anisotropic displacement, as U components in Å². While it is set, ``biso``
        has no effect. ``None`` leaves the atom isotropic.
    moment
        The magnetic moment, along the crystal axes in μ_B. It needs
        ``Phase.magnetic_symmetry``. ``None`` is no moment.
    disorder_assembly
        The cluster of disordered sites this one belongs to, as a CIF names it. A
        picture reads it and a fit does not. ``None`` is an ordered site.
    disorder_group
        The alternative within the cluster. Sites of different groups in one cluster
        are never occupied together. ``None`` is an ordered site.

    Notes
    -----
    Displacement is isotropic (``biso``) unless ``aniso`` is set, which is an
    opt-in *per atom*: a structure may mix isotropic and anisotropic sites.
    When ``aniso`` is present it alone drives the Debye-Waller factor and
    ``biso`` becomes an inert record of the starting estimate — refining it
    would be a silently dead parameter, so that is rejected.

    ``species`` is validated at *compile*, not here (WP-1003, ratifying
    1014): an unknown symbol is a crystallography question the schema cannot
    answer, so the compile error is the authoritative refusal and the GUI's
    stricter up-front check is a deliberately earlier error on the human
    path, not a second contract.  Schema validation was declined **and is not
    cheap later** — refusing a previously-storable value is a breaking change
    under the hybrid rule, so any future tightening is a read-time diagnostic
    or a better compile error, never schema refusal.
    """

    label: str
    species: str  # scattering species, e.g. "La", "B", "Fe3+"
    x: Parameter
    y: Parameter
    z: Parameter
    occ: Parameter = Field(default_factory=lambda: Parameter(value=1.0, min=0.0))
    biso: Parameter = Field(default_factory=lambda: Parameter(value=BISO_SEED, unit="A^2"))
    aniso: AnisoU | None = None
    # Optional magnetic moment, opt-in per atom exactly as ``aniso`` is
    # (WP-1327).  ``None`` — the default — is exactly off: a phase whose atoms
    # declare none compiles, refines and reports as it did before this field
    # existed.  A moment needs ``Phase.magnetic_symmetry`` beside it, because
    # without an operator list there is no allowed subspace to refine in and
    # no way to propagate the moment over the site's orbit; that is checked on
    # the phase, which is the object that carries both.
    moment: Moment | None = None
    # Which alternative of a disordered structure this site belongs to, as the
    # CIF core dictionary states it (WP-1468): ``_atom_site_disorder_assembly``
    # names a cluster that is locally ordered, and ``_atom_site_disorder_group``
    # the sites in it that are occupied together.  Two sites in different
    # groups of one assembly are never occupied together; a group with a minus
    # prefix is a site disordered about a special position, whose symmetry
    # copies are alternatives of each other.  Strings, as the dictionary types
    # both (``Word``).  ``None`` is an ordered site and the default, so a
    # structure that declares none serializes apart from the new nulls, and
    # refines, exactly as before.  Nothing in the forward model reads them:
    # they tell a picture which atoms can coexist.
    disorder_assembly: str | None = None
    disorder_group: str | None = None

    # A caller's own ``Parameter`` for ``occ``/``biso`` inherits the range and
    # unit these factories declare wherever it left them out (issue #204, PR
    # #206; the rule and its history are ``_InheritsDeclaredDefaults``').
    #
    # **Occupancy is bounded at 0 and nowhere above** (WP-2002, the B9 ruling
    # of 2026-10-19), as in GSAS-II and FullProf, which bound none; TOPAS's
    # default limit is 0 to 2·Val + 1, recomputed every iteration, so it caps
    # a step and never the answer (Tech Ref § 2.17, Table 2-1).  The 1.5
    # ceiling it carried before 1.10 stopped a mineralogist refining site
    # scattering: Mg declared on a mixed Fe-Mg site reads 26/12 ≈ 2.2 at full
    # Fe.  ``OCCUPANCY_ABOVE_ONE`` reports a refined value above 1 (info).
    #
    # **B_iso is unbounded** (WP-1534, decided 2026-10-04), as in FullProf,
    # TOPAS and GSAS-II, which bound no displacement parameter by default.
    # The 0-25 A^2 range it carried from v0.1 was #204's only protection
    # against walking a scale-B ridge; ``refine._hold_scale_b_ridges`` now
    # holds B wherever the fitted range cannot separate it from the scale, and
    # ``BISO_NEGATIVE`` warns and ``BISO_UNUSUALLY_LARGE`` reports on the value, as
    # Madsen et al. (2001, J. Appl. Cryst. 34, 409, § 6.2) ask a code to.  A
    # high B can stand in for disorder, which a ceiling clips.  A bound a
    # caller states still binds.
    _declared_since: ClassVar[str] = "0.17"

    @model_validator(mode="after")
    def _one_displacement_model(self) -> "Atom":
        if self.aniso is not None and self.biso.vary:
            raise ValueError(
                f"atom {self.label!r} has an anisotropic block, so biso does "
                "not enter the model; set biso.vary=None and vary the aniso "
                "components instead")
        return self


def _label_not_index(value: Any) -> Any:
    """Refuse an integer where a restraint names an atom (WP-2140).

    Restraints named atoms by their place in ``Phase.atoms`` until schema
    0.64.  A document holding one is read by
    :func:`_restraints_named_by_index`, before this sees it.
    """
    if isinstance(value, numbers.Integral):
        raise ValueError(
            f"a restraint names an atom by its site label, not by its place in "
            f"the list: give the label as text, which phase.atoms[{int(value)}].label "
            f"holds, in place of {int(value)}")
    return value


#: How a restraint names an atom: by its site label, ``Atom.label``, which is
#: unique in its phase (WP-2140; Yue's ruling, 2026-11-09).
AtomLabel = Annotated[str, BeforeValidator(_label_not_index)]


def _path_not_numbered(value: Any, info: ValidationInfo) -> Any:
    """Refuse a restraint's path that names an atom by its place (WP-2140).

    A restraint alone holds no atom list, so the message says where the label
    is.  A stored document is read onto labels after it is parsed
    (``RefinementTree.load``) and a structure document before
    (:meth:`Structure._restraint_paths_on_labels`).
    """
    if (isinstance(value, str) and _atom_paths.is_numbered(value)
            and not reading_stored_document(info)):
        j = value.split("atoms.")[1].split(".")[0]
        raise ValueError(
            f"a parameter path names an atom by its label, not by its place in the "
            f"list: {value!r} should have the label phase.atoms[{j}].label holds in "
            f"place of {j}")
    return value


#: A parameter's dot-path in a restraint, its atom named by label.
AtomPath = Annotated[str, BeforeValidator(_path_not_numbered)]


class _ImagedRestraint(Base):
    """A restraint whose atoms are each taken at a symmetry image.

    The image is a CIF symmetry code, ``"2_655"``, whose operation counts in
    the space group's own list, as the geometry table prints it (WP-2435;
    Yue's ruling on #2719).  ``None`` takes the nearest image.

    Up to 1.15 it was an ``op_index`` and a ``translation``.  The index counted
    the operations that gave the atom its separate images, so it named another
    image once the atom landed on a special position.  A stored document is
    read onto codes by :meth:`Phase._restraints_in_todays_form`; a caller who
    writes the old fields is told the code.  A code is checked where the
    restraint is written, and against its group by
    :meth:`Phase._check_restraint_atoms`.  A stored document opens whatever it
    holds (:data:`~rietx.schemas.common.STORED_DOCUMENT`), and an edit
    candidate is left to ``Refinement.edit``.
    """

    @model_validator(mode="before")
    @classmethod
    def _old_image_refused(cls, data: Any) -> Any:
        """Refuse the image fields a release up to 1.15 took, naming the code,
        and a label paired with its code, naming the field the code goes in."""
        if isinstance(data, Mapping):
            said = _old_image_refusal(cls, data) or _code_beside_label(cls, data)
            if said is not None:
                raise ValueError(f"{_RESTRAINT_KIND[cls.__name__]} restraint: {said}")
        return data

    @field_validator("symmetry_j", "symmetry_i", "symmetry_k", "symmetries",
                     check_fields=False)
    @classmethod
    def _image_is_a_code(cls, value: Any, info: ValidationInfo) -> Any:
        # by field, so an angle's two unsettled images are set one after the other
        if not (reading_stored_document(info) or validating_edit_candidate(info)):
            for code in value if isinstance(value, list) else [value]:
                said = None if code is None else _symcode.fault(code)
                if said is not None:
                    raise ValueError(f"{_RESTRAINT_KIND[cls.__name__]} restraint, "
                                     f"{info.field_name}: {said}")
        return value

    @model_validator(mode="after")
    def _one_image_per_atom(self):
        if isinstance(self, (PlanarityRestraint, TorsionRestraint)) and (
                self.symmetries is not None and len(self.symmetries) != len(self.atoms)):
            raise ValueError(
                f"{_RESTRAINT_KIND[type(self).__name__]} restraint: "
                f"{len(self.symmetries)} symmetries for {len(self.atoms)} atoms; "
                "give one per atom or none")
        return self


class BondRestraint(_ImagedRestraint):
    """A soft restraint on the distance between two atoms of one phase.

    Contributes a single residual row √weight·(d − target)/sigma (Waser, 1963,
    Acta Cryst. 16, 1091 — least squares with observational restraints), so a
    known chemical distance can stabilise an under-determined coordinate
    without hard-constraining it.  ``atom_i``/``atom_j`` are the two atoms'
    **site labels** (``Atom.label``), so a restraint stays on its atoms when the
    atom list is reordered (WP-2140).

    Distances obey periodic boundary conditions: the second atom is taken at
    the symmetry image ``R·x_j + t + n``.  ``symmetry_j`` names that image by
    its CIF code ``"n_klm"``: operation n of the space group's own list, plus
    the lattice shift (k−5, l−5, m−5).  The code is the one the geometry table
    prints, and it names the same image wherever the atom moves.  Leaving it
    ``None`` resolves the *minimum image* at the stage's compile-time coordinates and
    freezes that choice for the stage (frozen-per-stage discreteness — the
    positions still move smoothly, only the discrete op/translation is fixed).

    Attributes
    ----------
    atom_i, atom_j
        The labels of the two atoms. ``atom_i`` sits where it is stored.
    target
        The distance to aim for, in Å.
    sigma
        How far from ``target`` counts as one σ, in Å. A smaller value pulls harder.
    weight
        A factor on the restraint's squared term. 0 turns the restraint off.
    symmetry_j
        Which symmetry image of ``atom_j`` to measure to, as the CIF symmetry code
        ``Refinement.geometry()`` prints: in ``"2_655"``, 2 is the second operation of
        the space group, and 655 adds one cell along a. ``"."`` is the atom as it is
        stored. ``None`` takes the image nearest ``atom_i``, chosen again at the start
        of each stage.
    """

    atom_i: AtomLabel
    atom_j: AtomLabel
    target: float  # Å
    sigma: float = Field(gt=0.0)  # Å
    weight: float = Field(default=1.0, ge=0.0)
    symmetry_j: str | None = None


class AngleRestraint(_ImagedRestraint):
    """A soft restraint on the i–j–k bond angle, its vertex the middle atom.

    The vertex is ``atom_j``, and the row contributes
    √weight·(angle − ``target_deg``)/sigma degrees.  The angle is formed by u = x_i' − x_j and v = x_k' − x_j, where x_i' and
    x_k' are the (optionally symmetry-imaged) neighbour positions and x_j the
    vertex atom, taken at its base position.  Each neighbour carries its own
    image (``symmetry_i`` and ``symmetry_k``), resolved to the minimum image at
    compile time when it is ``None``, exactly as :class:`BondRestraint`.
    Angles near 0°/180° are ill-conditioned (cos θ is clamped just inside
    [−1, 1] before ``arccos``) and are not a supported target.

    Attributes
    ----------
    atom_i, atom_j, atom_k
        The labels of the three atoms. ``atom_j`` is the vertex, and it sits where
        it is stored.
    target_deg
        The angle to aim for, in degrees. Values near 0 and 180 do not work well.
    sigma
        How far from ``target_deg`` counts as one σ, in degrees. A smaller value
        pulls harder.
    weight
        A factor on the restraint's squared term. 0 turns the restraint off.
    symmetry_i
        Which image of ``atom_i`` to use, a CIF symmetry code as in
        ``BondRestraint``. ``None`` takes the image nearest the vertex.
    symmetry_k
        The same for ``atom_k``.
    """

    atom_i: AtomLabel
    atom_j: AtomLabel  # vertex
    atom_k: AtomLabel
    target_deg: float
    sigma: float = Field(gt=0.0)  # degrees
    weight: float = Field(default=1.0, ge=0.0)
    symmetry_i: str | None = None
    symmetry_k: str | None = None


class ValueRestraint(Base):
    """A soft restraint pulling a single parameter toward ``target``.

    ``path`` is any dot-path in the model tree (e.g. ``phases.0.atoms.O1.occ``);
    the row is √weight·(value − target)/sigma, linear in the physical value.

    Attributes
    ----------
    path
        The dot-path of the parameter, such as ``phases.0.atoms.O1.occ``.
    target
        The value to aim for, in the parameter's own unit.
    sigma
        How far from ``target`` counts as one σ, in the same unit. A smaller value
        pulls harder.
    weight
        A factor on the restraint's squared term. 0 turns the restraint off.
    """

    path: AtomPath
    target: float
    sigma: float = Field(gt=0.0)
    weight: float = Field(default=1.0, ge=0.0)


#: An occupancy path, the only kind a ``LinearRestraint`` records a value of.
_OCC_PATH = re.compile(rf"^{_atom_paths.BASE}\.occ$")


class LinearRestraint(Base):
    """A cross-phase sum restraint.

    A soft restraint on a linear sum of parameters, which may span phases
    (WP-1942).  It contributes one residual row √weight·(Σₖ cₖ·pₖ − target)/sigma, kept in
    the covariance and out of Rwp, Durbin-Watson and Bérar-Lelann like every
    soft restraint (Waser, 1963, *Acta Cryst.* 16, 1091), and weighted by the
    stage's c_w.  It is :class:`ValueRestraint`'s row generalised from one
    path to (path, coefficient) pairs, the form ``TieSpec.terms`` stores.

    It lives on :attr:`Structure.restraints`, never on a phase: a row over
    several phases has no single owner, and in one phase's list it would
    dangle when phases are removed, reordered or copied (issue #212).  A path
    is any dot-path in the model tree a fit's table holds, including another
    phase's, a ``vars.<name>`` or an instrument parameter.

    ``label`` names the row in the messages about it; no fit reads it.
    ``occupancies`` maps each occupancy path the coefficients were computed
    from to its value then
    (:func:`rietx.model.restraints.elemental_ratio_restraint` fills it).  The
    coefficients are frozen at declaration, so a fit whose occupancies have
    moved from these values (in any stage, or carried in from a previous
    pattern) was held to a stale row, and reports so
    (``LINEAR_RESTRAINT_STALE``) rather than staying silent.

    Attributes
    ----------
    terms
        The parameters in the sum, as pairs of a dot-path and the factor that
        multiplies it. No path may appear twice.
    target
        The value to aim for, in the unit of the sum.
    sigma
        How far from ``target`` counts as one σ, in the same unit. A smaller value
        pulls harder.
    weight
        A factor on the restraint's squared term. 0 turns the restraint off.
    label
        A name for the restraint, shown in the messages about it. ``None`` is no
        name.
    occupancies
        The occupancies that the factors were worked out from, by dot-path.
        ``elemental_ratio_restraint`` fills it. A fit that ends with other values
        for them warns with ``LINEAR_RESTRAINT_STALE``. Empty where the factors
        depend on none.
    """

    terms: list[tuple[AtomPath, float]] = Field(min_length=1)
    target: float = 0.0
    sigma: float = Field(gt=0.0)
    weight: float = Field(default=1.0, ge=0.0)
    label: str | None = None
    occupancies: dict[AtomPath, float] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _terms_are_a_row(self) -> "LinearRestraint":
        """Refuse a repeated path, a non-finite coefficient or an all-zero row.

        A repeated path is one term written twice, which a reader would add
        and a writer could mean either way; a row of zeros restrains nothing
        and has no honest deviation.
        """
        paths = [p for p, _ in self.terms]
        if len(set(paths)) != len(paths):
            raise ValueError(f"a linear restraint names a path twice: {paths}")
        if any(any(ch in p for ch in "*?[") for p in paths):
            raise ValueError(
                f"a linear restraint names entries, not globs: {paths}")
        if not all(math.isfinite(c) for _, c in self.terms):
            raise ValueError("a linear restraint's coefficients must be finite")
        if not any(c != 0.0 for _, c in self.terms):
            raise ValueError("a linear restraint needs a nonzero coefficient")
        if not math.isfinite(self.target):
            raise ValueError("a linear restraint's target must be finite")
        if any(not _OCC_PATH.match(p) for p in self.occupancies):
            raise ValueError(
                f"occupancies keys are occupancy paths (phases.0.atoms.O1.occ): "
                f"{sorted(self.occupancies)}")
        return self

    _kind: ClassVar[str] = "linear"

    def _named_paths(self) -> list[str]:
        """Every entry path the row names, its record of occupancies included."""
        return [*(p for p, _ in self.terms), *self.occupancies]

    def _pulled_paths(self) -> list[str]:
        """The entry paths the row's value is a function of."""
        return [p for p, c in self.terms if c != 0.0]

    def _renamed(self, rename) -> "LinearRestraint":
        """The row with ``rename`` applied to every path (self if none moves)."""
        update: dict[str, Any] = {}
        terms = [(rename(p), c) for p, c in self.terms]
        occ = {rename(p): v for p, v in self.occupancies.items()}
        if terms != list(self.terms):
            update["terms"] = terms
        if occ != dict(self.occupancies):
            update["occupancies"] = occ
        return self.model_copy(update=update) if update else self


class ExpressionRestraint(Base):
    """A soft restraint on a formula, such as ``max(0, a - 7.3)`` (a penalty).

    It contributes one residual row √weight·(f − ``target``)/sigma, where f is
    ``expression`` at the current parameter values (WP-1995).  The row is kept
    in the covariance and out of Rwp, Durbin-Watson and Bérar-Lelann like
    every soft restraint (Waser, 1963, *Acta Cryst.* 16, 1091), and weighted by
    the stage's c_w.  It lives on :attr:`Structure.restraints`, beside
    :class:`LinearRestraint` and for its reason: its parameters may belong to
    several phases.

    ``expression`` is text in the grammar of ``docs/docs/reference/
    expressions.md``, trigonometry in radians.  Each name in it is a key of
    ``paths``, which gives the dot-path it reads, or else a variable declared
    with ``add_variable`` (``vars.<name>``)::

        ExpressionRestraint(expression="max(0, a - 7.30)",
                            paths={"a": "phases.0.cell.a"}, sigma=0.002)

    is zero up to 7.30 and holds the edge near it above.  The likeliest
    mistake is TOPAS's convention: its ``penalty = expr;`` adds ``expr``
    itself to χ², while this row is **squared**, so TOPAS's
    ``penalty = ((a - 7.3)/0.002)^2;`` is ``expression="a"``, ``target=7.3``,
    ``sigma=0.002``.  ``label`` names the row in the messages about it; no fit reads it.

    A fit refuses, before any stage, a name that is no variable and no path
    of the model, and a formula whose value or slope is not finite where the
    fit starts.  A formula whose every value the model fixes is kept with a
    warning, since no fit can change it.

    Attributes
    ----------
    expression
        The formula, such as ``max(0, a - 7.3)``. Its trigonometric functions take
        radians.
    paths
        The dot-path that each name in the formula reads. A name left out is a
        variable declared with ``add_variable``.
    target
        The value to aim for, in the unit of the formula.
    sigma
        How far from ``target`` counts as one σ, in the same unit. A smaller value
        pulls harder.
    weight
        A factor on the restraint's squared term. 0 turns the restraint off.
    label
        A name for the restraint, shown in the messages about it. ``None`` is no
        name.
    """

    expression: str
    paths: dict[str, AtomPath] = Field(default_factory=dict)
    target: float = 0.0
    sigma: float = Field(gt=0.0)
    weight: float = Field(default=1.0, ge=0.0)
    label: str | None = None

    _kind: ClassVar[str] = "expression"

    @model_validator(mode="after")
    def _formula_reads_its_paths(self) -> "ExpressionRestraint":
        """Refuse text that does not parse, and a ``paths`` map it does not match."""
        from ..params.expression import RESERVED, Expression, reading

        with reading(self._path_remedy):
            names = Expression(self.expression).names
        if not names:
            raise ValueError(
                f"the expression {self.expression!r} reads no parameter, so it "
                "restrains nothing; name a variable, or a key of paths")
        for name, path in self.paths.items():
            if name in RESERVED:
                raise ValueError(f"paths names {name!r}, a reserved word of the "
                                 "expression grammar; rename it")
            if name not in names:
                raise ValueError(
                    f"paths gives {name!r}, which the expression "
                    f"{self.expression!r} does not use (it reads "
                    f"{', '.join(names)})")
            if any(ch in path for ch in "*?["):
                raise ValueError(
                    f"paths[{name!r}] is {path!r}: a restraint reads one entry, "
                    "not a glob; add one restraint per parameter")
        if not math.isfinite(self.target):
            raise ValueError("an expression restraint's target must be finite")
        return self

    @staticmethod
    def _path_remedy(path: str, name: str) -> str:
        """What to write for a ``path`` spelled out in the formula."""
        if path == f"vars.{name}":
            return f"write {name}: a name that is no key of paths is the variable"
        pattern = re.match(r"pattern\.\w+\.", path)
        one = (path[pattern.end():] if pattern else path).replace("*", "0")
        return (f"write a short name there and give its path, "
                f"paths={{{name!r}: {one!r}}}"
                + (" (one entry, not a glob)" if "*" in path else "")
                + (". A joint fit reads it in each pattern" if pattern else ""))

    def _name_paths(self) -> dict[str, str]:
        """Each name of the expression, first use first, to the entry it reads."""
        from ..params.expression import Expression
        from ..params.vector import VAR_PREFIX

        return {n: self.paths.get(n, f"{VAR_PREFIX}{n}")
                for n in Expression(self.expression).names}

    def _named_paths(self) -> list[str]:
        """Every entry path the row names."""
        return list(self._name_paths().values())

    _pulled_paths = _named_paths

    def _renamed(self, rename) -> "ExpressionRestraint":
        """The row with ``rename`` applied to every path (self if none moves)."""
        paths = {n: rename(p) for n, p in self.paths.items()}
        return self if paths == self.paths else self.model_copy(update={"paths": paths})


#: How far (Å) a body atom's stored coordinates may sit from where its body
#: places it before a table refuses to build (``RIGID_BODY_TEMPLATE_DRIFT``).
#: The write-back stores what the map computed, so a fitted model drifts by
#: roundoff only (≤ 1e-14 Å measured); anything past this is an edit of an atom
#: the body owns, which is the body's to make (``crystallography.bodies.
#: place_body_atoms``).  ``crystallography.riding.set_riding_lengths`` reads a
#: point another line places as moved past the same distance.
RIGID_BODY_DRIFT_TOL = 1e-6

#: The default box on each component of a body's rotation increment (rad).  The
#: increment's Jacobian J_l is singular only at |δω| = 2π (``crystallography.
#: rotation``), and a box of ±π keeps |δω| ≤ π√3 < 2π; WP-1803's review asked
#: for the increment to be bounded or re-anchored before it could get there.
RIGID_BODY_ROTATION_BOUND = math.pi

#: A symmetry image of a body atom nearer than this factor × the covalent-radius
#: sum (gemmi's ``covalent_r``, Cordero et al. 2008, *Dalton Trans.* 2832) to an
#: atom of the same body means the body straddles a symmetry element and the
#: cell counts the overlap twice (``RIGID_BODY_IMAGE_OVERLAP``, WP-1807, #876).
#: The factor sits below every bond, since a body on a site legitimately bonds
#: to its own images (S to an O′ image on PbSO₄'s mirror, 1.47 Å): the
#: shortest legitimate same-body image distances are C≡C across a centre,
#: 1.18 Å (Allen et al. 2006, *International Tables* Vol. C, § 9.5, p. 799)
#: against a 1.02 Å threshold, an X-ray riding O–H, 0.82 against 0.68,
#: and N–H, 0.86 against 0.71; #876's doubled SO₄ sat at 0.32 Å against 1.20.
RIGID_BODY_OVERLAP_FACTOR = 0.7

#: How far (Å) a template point's image under the origin's site symmetry may
#: land from a same-species template point and still count as that point
#: (``crystallography.bodies.add_body`` on a special position, WP-1807).
#: Derived, not tuned: a coordinate typed to three decimals in Å is off by at
#: most 0.5e-3 Å on each axis, so a point is off by at most √3·0.5e-3 Å
#: (a rotation keeps that length), and a point and its partner may be off in
#: opposite directions, so under any site operation an image misses by at most
#: 2·√3·0.5e-3 = √3·1e-3 ≈ 1.73e-3 Å.  The bound is attained, at the 3-fold
#: (x, y, z) → (z, x, y) with errors h(1, 1, −1) and h(1, −1, −1), h = 0.5e-3 Å.
#: It does **not** cover a template converted from four-decimal fractional
#: coordinates in a cell of about 20 Å, which can miss by up to 3.5e-3 Å
#: (computed); a genuinely asymmetric fragment misses by a bond-scale distance.
RIGID_BODY_INVARIANCE_TOL = math.sqrt(3.0) * 1e-3


class BodyOrigin(Base):
    """A rigid body's origin: the point (0, 0, 0) of its template, fractional.

    Refined like an atom's coordinates (WP-1805): anchored displacement DOFs
    ``…origin.dof.k`` on the origin's site-symmetry basis, so the three values
    here are a record that the table re-anchors at every build.
    """

    x: Parameter
    y: Parameter
    z: Parameter
    # ``(start, body)`` where a fit wrote this body: the origin its site
    # symmetry was read at, and where the fit left it
    # (``crystallography.twins.keep_body_sites``, WP-2418).  Private for
    # ``AnisoU._landed_at``'s reason
    _began_at: tuple[tuple[float, float, float], tuple] | None = PrivateAttr(default=None)

    def values(self) -> tuple[float, float, float]:
        return (self.x.value, self.y.value, self.z.value)


class BodyTorsion(Base):
    """A rotation of declared body atoms about the line through two others (WP-1808).

    TOPAS's ``Rotate_about_points`` (Coelho, *TOPAS-Academic V6 Technical
    Reference*, § 10.22.4): the atoms in ``moves`` turn by ``angle`` (degrees,
    right-handed about the axis from ``axis[0]`` to ``axis[1]``) in the body
    frame, before the body's pose.  Looking from ``axis[0]`` to ``axis[1]``, a
    positive twist turns ``moves`` clockwise, so a dihedral a–axis[0]–axis[1]–d
    whose d moves changes by +angle (Klyne & Prelog 1960, *Experientia* 16, 521, the sign
    ``_geom_torsion`` uses).  The moved set is **declared**, never derived from
    bonds: it is the torsion's whole definition, and its Jacobian
    (axis × (x − x_axis) per radian) is exact by construction.  Torsions apply
    in list order, so a later torsion's axis may ride on an earlier one's moved
    atoms.

    **An anchored rotation, like the body's own** (WP-1805's record): what
    refines is the increment ``phases.i.rigid_bodies.b.torsions.t.twist``
    (degrees, zero at every table build), and every ``ParameterTable.commit``
    composes it into ``angle`` and zeroes it.  About one axis composing is
    addition, so the chart moves by a translation and a solver outcome needs no
    re-charting.  ``angle`` is the record: the twist *from the template*, kept
    in (−180, 180] **at the first commit**: a value written outside that range
    is stored as written and wrapped when a commit composes it.

    Attributes
    ----------
    name
        A name for the torsion. No two in one body share it.
    axis
        The labels of the two atoms on the line of rotation.
    moves
        The labels of the atoms that turn. Neither axis atom may be one.
    angle
        How far they are turned from ``RigidBody.template``, in degrees. Looking
        from the first axis atom to the second, a positive angle turns them
        clockwise. A fit writes the refined angle here.
    vary
        Whether a fit turns them. ``True`` refines the angle in every fit, ``False``
        fixes it and ``None`` leaves it to the plan.
    """

    name: str
    axis: tuple[str, str]
    moves: list[str]
    #: the record: the twist from the template (degrees); wrapped into
    #: (−180, 180] at commit
    angle: float = 0.0
    #: the twist's refine setting (WP-2341): ``True`` refines it in every fit,
    #: ``False`` fixes it, ``None`` leaves it to the plan, whose ``turn_on``
    #: glob ``phases.*.rigid_bodies.*.torsions.*.twist`` frees it
    vary: bool | None = None

    @model_validator(mode="after")
    def _finite(self) -> "BodyTorsion":
        if not math.isfinite(self.angle):
            raise ValueError(f"torsion {self.name!r}: angle {self.angle!r} is not finite")
        return self


#: the internal coordinates a Z-matrix line holds, in column order
ZLINE_INTERNALS = ("r", "angle", "dihedral")


class ZLine(Base):
    """One line of a rigid body's Z-matrix (WP-1814): an atom placed from earlier lines.

    Line i is placed from the earlier lines ``b``, ``c`` and ``d`` (0-based
    line indices, not atom labels, since a dummy has no label) at distance
    ``r`` (Å) from b, bond angle ``angle`` A–b–c (degrees) and dihedral
    ``dihedral`` A–b–c–d (degrees), the convention of
    ``crystallography.fragments.from_zmatrix`` (Coelho 2015, *TOPAS-Academic
    V6 Technical Reference*, § 10.22.1, printed p. 98).  Line 0 has none of them, line 1 ``b``
    and ``r``, line 2 adds ``c`` and ``angle``, and every later line has all
    six.  ``atom`` is the member atom's label, or ``None`` for a dummy, which
    is placed (a later line may refer to it) and is no atom of the body.

    Each internal is a ``Parameter`` that refines as an **absolute** entry,
    ``phases.i.rigid_bodies.b.zmatrix.k.{r,angle,dihedral}`` (unlike a
    torsion's twist, an increment): the value is the internal itself.

    Attributes
    ----------
    atom
        The label of the atom this line places. ``None`` is a dummy point, which
        later lines may use and which is no atom of the body.
    b, c, d
        The earlier lines this one is placed from, counted from 0. ``r`` is the
        distance to ``b``, ``angle`` is seen from ``b`` between this atom and ``c``,
        and ``dihedral`` is about the line from ``b`` to ``c``, measured from ``d``.
        ``None`` where a line has too few before it: the first has none of them, the
        second only ``b`` and the third no ``d``.
    """

    #: the member atom's label; ``None`` for a dummy
    atom: str | None = None
    b: int | None = None
    c: int | None = None
    d: int | None = None
    r: Parameter | None = None
    angle: Parameter | None = None
    dihedral: Parameter | None = None

    def refs(self) -> tuple[int, ...]:
        """The reference lines, (), (b,), (b, c) or (b, c, d)."""
        return tuple(k for k in (self.b, self.c, self.d) if k is not None)

    def internals(self) -> list[tuple[str, Parameter]]:
        """(name, parameter) for each internal this line holds, in column order."""
        return [(n, p) for n in ZLINE_INTERNALS if (p := getattr(self, n)) is not None]


def zmatrix_template(zmatrix: list[ZLine], origin) -> list[tuple[float, float, float]]:
    """The body-frame template a Z-matrix gives: Z(ζ) − c₀ over its atoms (WP-1814).

    Every line placed by ``fragments.zmatrix_points``, the dummies dropped, and
    the frozen point c₀ (``RigidBody.zmatrix_origin``) subtracted, so the
    template is the record ``RigidBody.template`` must hold.  The placement is
    Coelho's (2015, *TOPAS-Academic V6 Technical Reference*, § 10.22.7, printed
    p. 103): the first line at the origin, the second on +z, the third in the
    x–z plane (``fragments``' module docstring has the choices it fixes).
    """
    from ..crystallography.fragments import zmatrix_points

    pos = zmatrix_points([z.refs() for z in zmatrix],
                         [tuple(p.value for _, p in z.internals()) for z in zmatrix],
                         names=[z.atom or "dummy" for z in zmatrix])
    c0 = [float(v) for v in origin]
    return [tuple(float(p[k] - c0[k]) for k in range(3))
            for p, z in zip(pos, zmatrix, strict=True) if z.atom is not None]


class RigidBody(Base):
    """A set of a phase's atoms that moves as one rigid template (WP-1805, #561).

    The body owns its atoms' coordinates: atom ``atoms[i]`` sits at

        x_i = o + M⁻¹(cell) · R · T_i(φ),

    with ``T_i`` = ``template[i]`` (Cartesian Å in the body frame, the frame's
    origin at the body origin), R the orientation and o the origin (fractional),
    M the closed-form Cartesian frame (x ∥ a, y in the a–b plane;
    ``params.derived.cartesian_frame``).  The cell is a live input, so a body
    keeps its geometry in Å while the cell refines (WP-1803's record).

    **What refines**: the origin (``phases.i.rigid_bodies.b.origin.dof.k``, as
    an atom's coordinates do) and the orientation, as an anchored rotation
    increment ``phases.i.rigid_bodies.b.rotation.{0,1,2}`` (radians, the
    rotation vector δω of R = Exp(δω)·R₀; zero at every table build).  The
    member atoms' x, y, z are locked rows the body writes and that carry esds;
    their occupancy and displacement parameters stay the atoms' own.  Declared
    ``torsions`` (WP-1808) turn named atoms of the template about a bond before
    the pose, T_i(φ) being the template after them; each refines as an anchored
    twist increment ``phases.i.rigid_bodies.b.torsions.t.twist`` (degrees, zero
    at every build) composed into its record ``BodyTorsion.angle`` at commit.

    **The record**: ``orientation`` is R₀ as the unit quaternion (w, x, y, z)
    in the canonical form w ≥ 0 (``crystallography.rotation``); a fit writes
    Exp(δω)·R₀ back here, and the next table starts from it at δω = 0.  The
    atoms' stored coordinates are a record too, written from the map, and a
    table refuses to build when they disagree with it by more than
    :data:`RIGID_BODY_DRIFT_TOL` (``RIGID_BODY_TEMPLATE_DRIFT``).

    Build one with ``rietx.crystallography.bodies`` (``body_from_atoms`` for
    atoms already placed, ``add_body`` to place a template as new atoms).

    Attributes
    ----------
    name
        A name for the body, shown in messages.
    atoms
        The labels of the body's atoms in ``Phase.atoms``, at least two.
    template
        The shape of the body: one point per atom, as x, y and z in Å from the
        body's own origin.
    origin
        Where that origin sits in the unit cell, in fractional coordinates.
    orientation
        How the template is turned, as a quaternion (w, x, y, z) of length 1. (1, 0,
        0, 0) puts x along a and y in the plane of a and b. A fit writes the refined
        orientation here.
    rotation_vary
        Whether a fit turns the body. ``True`` refines the rotation in every fit,
        ``False`` fixes it and ``None`` leaves it to the plan.
    torsions
        The turns of part of the body about a line through two of its atoms, applied
        in order before the body is placed. Empty for a body that is rigid
        throughout.
    riding
        The labels of the hydrogen atoms whose bond length was taken from a table. A
        CIF marks them as riding. Empty where there are none.
    zmatrix
        The Z-matrix the template is built from, with one line for each atom and one
        for each dummy point. Empty where the template was given as points.
    zmatrix_origin
        The point of the Z-matrix's own frame, in Å, that ``template`` is measured
        from. Not used where ``zmatrix`` is empty.
    """

    name: str
    #: labels of the member atoms in ``Phase.atoms``, in template order
    atoms: list[str]
    #: Cartesian template coordinates (Å), one per member atom, body frame
    template: list[tuple[float, float, float]]
    origin: BodyOrigin
    #: R₀ as a unit quaternion (w, x, y, z), canonical (w ≥ 0)
    orientation: tuple[float, float, float, float] = (1.0, 0.0, 0.0, 0.0)
    #: the three rotation DOFs' refine setting (WP-2341): ``True`` refines
    #: them in every fit, ``False`` fixes them, ``None`` leaves them to the
    #: plan, whose ``turn_on`` glob ``phases.*.rigid_bodies.*.rotation.*``
    #: frees them
    rotation_vary: bool | None = None
    #: named-bond torsions inside the body (WP-1808), applied in order
    torsions: list[BodyTorsion] = Field(default_factory=list)
    #: member atoms that are riding hydrogens (WP-1810): their template
    #: points are computed from a parent and a tabulated X–H length
    #: (``crystallography.riding``), and a CIF writes them ``R``/``calc``
    riding: list[str] = Field(default_factory=list)
    #: the Z-matrix that builds the template (WP-1814), one line per member
    #: atom in ``atoms`` order plus any dummies; empty for a constant template
    zmatrix: list[ZLine] = Field(default_factory=list)
    #: c₀, the Z-frame point (Å) the template is measured from, frozen at
    #: declaration: ``template`` = Z(ζ) − c₀, so an internal moves only what
    #: it reaches and never shifts every atom by a recentring
    zmatrix_origin: tuple[float, float, float] = (0.0, 0.0, 0.0)

    @model_validator(mode="after")
    def _zmatrix(self) -> "RigidBody":
        """The Z-matrix's shape, its atoms, and ``template`` = Z(ζ) − c₀ (WP-1814)."""
        if not self.zmatrix:
            return self
        who = f"rigid body {self.name!r}"
        for i, line in enumerate(self.zmatrix):
            want = min(i, 3)
            refs = (line.b, line.c, line.d)
            vals = tuple(getattr(line, n) for n in ZLINE_INTERNALS)
            if (any(k is None for k in refs[:want]) or any(k is not None for k in refs[want:])
                    or any(p is None for p in vals[:want])
                    or any(p is not None for p in vals[want:])):
                raise ValueError(
                    f"{who}, Z-matrix line {i}: line {i} takes "
                    f"{', '.join(('b', 'c', 'd')[:want]) or 'no references'} and "
                    f"{', '.join(ZLINE_INTERNALS[:want]) or 'no internals'}, and nothing else")
            for name, p in line.internals():
                if not math.isfinite(p.value):
                    raise ValueError(f"{who}, Z-matrix line {i}: {name} is not finite")
        labels = [z.atom for z in self.zmatrix if z.atom is not None]
        if labels != list(self.atoms):
            raise ValueError(
                f"{who}: the Z-matrix's atoms {labels} must be the body's atoms "
                f"{list(self.atoms)}, in order (a dummy line has atom=None)")
        if not all(math.isfinite(v) for v in self.zmatrix_origin):
            raise ValueError(f"{who}: zmatrix_origin is not finite")
        try:
            placed = zmatrix_template(self.zmatrix, self.zmatrix_origin)
        except ValueError as exc:
            raise ValueError(f"{who}: {exc}") from None
        if len(placed) != len(self.template):
            return self     # ``_consistent`` names the count mismatch
        worst = max(math.dist(p, t) for p, t in zip(placed, self.template, strict=True))
        if worst > RIGID_BODY_DRIFT_TOL:
            raise ValueError(
                f"RIGID_BODY_TEMPLATE_DRIFT: {who}'s template is {worst:.3g} Å from "
                "its Z-matrix's (Z(ζ) − zmatrix_origin): the template is the "
                "Z-matrix's record, so write it from the Z-matrix "
                "(rietx.schemas.structure.zmatrix_template)")
        line_of = {z.atom: i for i, z in enumerate(self.zmatrix) if z.atom is not None}
        for h in (h for h in self.riding if h in line_of):
            b = self.zmatrix[line_of[h]].b
            parent = None if b is None else self.zmatrix[b].atom
            if parent is None or parent in self.riding:
                raise ValueError(
                    f"{who}: riding H {h!r} is placed from "
                    + ("no earlier line" if b is None else
                       f"line {b} ({'a dummy' if parent is None else repr(parent) + ', itself riding'})")
                    + "; a riding H rides on its parent, so its Z-matrix line's b "
                    "must be the parent atom's line")
        return self

    @model_validator(mode="after")
    def _consistent(self) -> "RigidBody":
        if len(self.atoms) != len(set(self.atoms)):
            raise ValueError(f"rigid body {self.name!r} lists an atom twice")
        if len(self.atoms) != len(self.template):
            raise ValueError(
                f"rigid body {self.name!r}: {len(self.atoms)} atoms but "
                f"{len(self.template)} template points")
        if len(self.atoms) < 2:
            raise ValueError(f"rigid body {self.name!r} needs at least two atoms")
        if not all(math.isfinite(v) for t in self.template for v in t):
            raise ValueError(f"rigid body {self.name!r}: a template point is not finite")
        members = set(self.atoms)
        names = [t.name for t in self.torsions]
        if len(names) != len(set(names)):
            raise ValueError(f"rigid body {self.name!r} names a torsion twice: {names}")
        if not set(self.riding) <= members:
            raise ValueError(
                f"rigid body {self.name!r}: riding atoms "
                f"{sorted(set(self.riding) - members)} are not body atoms")
        for t in self.torsions:
            if t.axis[0] == t.axis[1] or not set(t.axis) <= members:
                raise ValueError(
                    f"rigid body {self.name!r}, torsion {t.name!r}: the axis "
                    f"{t.axis} must be two different atoms of the body")
            if not t.moves or not set(t.moves) <= members or set(t.moves) & set(t.axis):
                raise ValueError(
                    f"rigid body {self.name!r}, torsion {t.name!r}: moves "
                    f"{t.moves} must be body atoms off the axis, and at least "
                    "one — a torsion that moves nothing is not a parameter")
        self._riding_kept_by_torsions()
        norm = math.sqrt(sum(v * v for v in self.orientation))
        # written to fail on NaN, which every comparison answers False to
        # (``rotation._check_unit_quaternion``'s form; #801)
        if not abs(norm - 1.0) <= 1e-9:
            raise ValueError(
                f"rigid body {self.name!r}: orientation {self.orientation} is "
                f"not a unit quaternion (|q| = {norm!r})")
        return self

    def _riding_kept_by_torsions(self) -> None:
        """Refuse a torsion that parts a riding H from its parent (WP-2330, #1986).

        A riding H is written ``R``/``calc``, a claim that it sits at its
        tabulated length from its parent.  A torsion keeps that distance when
        it turns both atoms or neither, or when either lies on its axis, since
        a turn about a line through a point keeps every distance to that point
        (a methyl rotor about its C–C bond is that case).  It parts them when
        it turns exactly one and neither is on the axis.  The parent is the
        one ``crystallography.riding.riding_parents`` finds, the rule that
        placed the H.  A body whose every atom rides has no parent at all.
        """
        if not self.riding:
            return
        who = f"rigid body {self.name!r}"
        if set(self.riding) >= set(self.atoms):
            raise ValueError(
                f"{who}: every atom rides, so no riding H has a parent to ride "
                "on; take the heavy atoms out of riding")
        if not self.torsions:
            return
        from ..crystallography.riding import riding_parents

        parents = riding_parents(self)
        for h, parent in parents.items():
            for t in self.torsions:
                if h in t.axis or parent in t.axis:
                    continue
                moves = set(t.moves)
                if (h in moves) == (parent in moves):
                    continue
                turned, left = (parent, h) if parent in moves else (h, parent)
                # the fix moves the parent and all its riders off the axis as
                # one group, so following it cannot part a sibling H instead
                group = [parent] + [r for r, p in parents.items()
                                    if p == parent and r not in t.axis]
                add = ", ".join(repr(a) for a in group if a not in moves)
                drop = ", ".join(repr(a) for a in group if a in moves)
                raise ValueError(
                    f"{who}, torsion {t.name!r}: moves {turned!r} but not "
                    f"{left!r}, so a turn parts the riding H {h!r} from its parent "
                    f"{parent!r} (as crystallography.riding.riding_parents finds it) "
                    "while the CIF still writes it R/calc. Add "
                    f"{add} to the torsion's moves, or take {drop} out of them")


class TetherRestraint(_ImagedRestraint):
    """A one-sided distance restraint: zero inside ``max_distance``, linear outside.

    TOPAS's ``Distance_Restrain_Keep_Within`` (Coelho, *TOPAS-Academic V6
    Technical Reference*, 2015, p. 159; the program: Coelho 2018, *J. Appl.
    Cryst.* 51, 210) as a residual row √weight·max(0, d − max_distance)/sigma (WP-1809):
    a free atom held near a body (a counter-ion beside an anion) without fixing the
    distance.  Images as :class:`BondRestraint`.

    Attributes
    ----------
    atom_i, atom_j
        The labels of the two atoms. ``atom_i`` sits where it is stored.
    max_distance
        The longest distance that costs nothing, in Å.
    sigma
        How far past ``max_distance`` counts as one σ, in Å. A smaller value pulls
        harder.
    weight
        A factor on the restraint's squared term. 0 turns the restraint off.
    symmetry_j
        Which image of ``atom_j`` to measure to, a CIF symmetry code as in
        ``BondRestraint``.
    """

    atom_i: AtomLabel
    atom_j: AtomLabel
    max_distance: float = Field(gt=0.0)  # Å
    sigma: float = Field(gt=0.0)  # Å
    weight: float = Field(default=1.0, ge=0.0)
    symmetry_j: str | None = None


class AntiBumpRestraint(_ImagedRestraint):
    """A one-sided distance restraint: zero beyond ``min_distance``, linear inside.

    TOPAS's ``Distance_Restrain_Keep_Out`` / ``AI_Anti_Bump`` (Coelho,
    *TOPAS-Academic V6 Technical Reference*, 2015, pp. 118–121, 159; Coelho
    2018, *J. Appl. Cryst.* 51, 210) as a residual row
    √weight·min(0, d − min_distance)/sigma (WP-1809).  A pair list is
    **explicit** — each row names its two atoms and the image — and
    :func:`rietx.model.restraints.anti_bump_restraints` builds one from a
    structure, once, on the caller's side; rows in ``Phase.restraints`` stay
    for every stage, so the row count is fixed for a plan.  The engine does
    not rebuild or freeze the list itself.

    Attributes
    ----------
    atom_i, atom_j
        The labels of the two atoms. ``atom_i`` sits where it is stored.
    min_distance
        The shortest distance that costs nothing, in Å.
    sigma
        How far below ``min_distance`` counts as one σ, in Å. A smaller value pushes
        harder.
    weight
        A factor on the restraint's squared term. 0 turns the restraint off.
    symmetry_j
        Which image of ``atom_j`` to measure to, a CIF symmetry code as in
        ``BondRestraint``.
    """

    atom_i: AtomLabel
    atom_j: AtomLabel
    min_distance: float = Field(gt=0.0)  # Å
    sigma: float = Field(gt=0.0)  # Å
    weight: float = Field(default=1.0, ge=0.0)
    symmetry_j: str | None = None


class PlanarityRestraint(_ImagedRestraint):
    """Four or more atoms restrained to their least-squares plane (WP-1809).

    One residual row per listed atom, √weight·dₖ/sigma, where dₖ is the signed
    distance (Å) of atom k from the plane of best fit through all of them: the
    plane through their centroid normal to the eigenvector of the smallest
    eigenvalue of their Cartesian scatter matrix (Schomaker, Waser, Marsh &
    Bergman 1959, *Acta Cryst.* 12, 600).  The rows' sum of squares is that
    eigenvalue, Σdₖ², so the term is order-free and needs no reference
    triple.  TOPAS's ``Flatten`` and ``AI_Flatten`` restrain the same
    geometry (Coelho, *TOPAS-Academic V6 Technical Reference*, 2015, pp. 119,
    159, which also asks for more than three sites); here the rows are the
    signed distances themselves, so the penalty is smooth at the plane.

    ``atoms`` are site labels (``Atom.label``); a label may repeat
    under a different image (a ring across an inversion centre).  Each entry's
    image is ``symmetries[k]``, a code as on
    :class:`BondRestraint`; an entry left ``None`` takes the minimum image
    relative to the centroid of the entries before it, so the plane stays in
    one molecule, and the first entry sits where it is stored unless named.
    A set whose two smallest scatter eigenvalues are degenerate (the
    points on a line or coincident, or spread alike in every direction like a
    regular tetrahedron's corners) has no plane, and compiling it raises.

    Attributes
    ----------
    atoms
        The labels of the atoms to keep in one plane, at least four. A label may
        repeat for another image of the same atom.
    sigma
        How far an atom may be from the plane for one σ, in Å. A smaller value
        flattens harder.
    weight
        A factor on the squared term of each atom. 0 turns the restraint off.
    symmetries
        Which image of each atom to use, one CIF symmetry code per atom as in
        ``BondRestraint``. An entry of ``None`` takes the image nearest the middle of
        the atoms before it, and the first atom where it is stored. ``None`` for the
        whole field does so for every atom.
    """

    atoms: list[AtomLabel] = Field(min_length=4)
    sigma: float = Field(gt=0.0)  # Å
    weight: float = Field(default=1.0, ge=0.0)
    symmetries: list[str | None] | None = None


class TorsionRestraint(_ImagedRestraint):
    """A soft restraint on the torsion angle of four atoms A–B–C–D.

    WP-1815.  One residual row √weight·Δ/sigma, where Δ is the **circular difference**
    of the torsion from ``target_deg``, wrapped into (−180°, 180°], so a
    target of 180° is as smooth as any other: the row does not see the branch
    cut of the angle itself, only the one opposite the target.  The angle is
    Klyne and Prelog's (1960, *Experientia* 16, 521): looking along B → C, it
    is positive when the bond B–A must turn clockwise, by less than 180°, to
    eclipse C–D (the cif_core ``_geom_torsion.angle`` sign).  Its partials are
    the ones :class:`~rietx.schemas.results.GeometryTorsion` reports esds with
    (``model.restraints._torsion_row_partials``), so a geometry row is a
    restraint row, as for bonds and angles (WP-1072's reuse rule).

    ``atoms`` are four site labels (``Atom.label``) in chain order.
    Images are given or resolved entry by entry, as on
    :class:`PlanarityRestraint`: ``symmetries[k]`` names an entry's image (a
    code, as on :class:`BondRestraint`); an entry left ``None`` takes the minimum image of
    its atom relative to the entry before it, so the chain follows its bonds,
    and the first sits where it is stored unless named.  A chain with a
    straight bond angle (A–B–C or B–C–D at 180°) has no torsion, so compiling
    one raises.

    Attributes
    ----------
    atoms
        The labels of the four atoms, in order along the chain.
    target_deg
        The torsion angle to aim for, in degrees. Looking along the middle bond, it
        is positive where the first atom must turn clockwise to cover the last.
    sigma
        How far from ``target_deg`` counts as one σ, in degrees, going the short way
        round. A smaller value pulls harder.
    weight
        A factor on the restraint's squared term. 0 turns the restraint off.
    symmetries
        Which image of each atom to use, one CIF symmetry code per atom as in
        ``BondRestraint``. An entry of ``None`` takes the image nearest the atom
        before it, and the first atom where it is stored. ``None`` for the
        whole field does so for every atom.
    """

    atoms: list[AtomLabel] = Field(min_length=4, max_length=4)
    target_deg: float
    sigma: float = Field(gt=0.0)  # degrees
    weight: float = Field(default=1.0, ge=0.0)
    symmetries: list[str | None] | None = None

    @model_validator(mode="after")
    def _finite_target(self) -> "TorsionRestraint":
        if not math.isfinite(self.target_deg):
            raise ValueError("torsion restraint: target_deg must be finite")
        return self


#: A soft observational restraint on one phase — a bond length, a bond angle,
#: a torsion, or a single parameter value.  Each contributes residual rows that
#: are kept in the covariance (JᵀJ) but excluded from Rwp/Durbin-Watson/
#: Bérar-Lelann (they are soft observations, not data — the standard Rietveld
#: convention).
Restraint = (BondRestraint | AngleRestraint | ValueRestraint | TetherRestraint
             | AntiBumpRestraint | PlanarityRestraint | TorsionRestraint)

#: A restraint kind as a message names it.
_RESTRAINT_KIND = {"BondRestraint": "bond", "AngleRestraint": "angle",
                   "ValueRestraint": "value", "TetherRestraint": "tether",
                   "AntiBumpRestraint": "anti-bump", "PlanarityRestraint": "planarity",
                   "TorsionRestraint": "torsion"}


def restraint_atoms(r: Restraint) -> list[tuple[str, str]]:
    """``(field, label)`` for each atom restraint ``r`` names, in its own order.

    Empty for a :class:`ValueRestraint`, which names a dot-path.
    """
    if isinstance(r, ValueRestraint):
        return []
    if isinstance(r, (PlanarityRestraint, TorsionRestraint)):
        return [(f"atoms[{m}]", label) for m, label in enumerate(r.atoms)]
    names = (("atom_i", "atom_j", "atom_k") if isinstance(r, AngleRestraint)
             else ("atom_i", "atom_j"))
    return [(name, getattr(r, name)) for name in names]


def restraint_images(r: Restraint) -> list[tuple[str, int | None, str, str]]:
    """``(field, entry, atom label, code)`` for each image ``r`` names by its code."""
    if isinstance(r, ValueRestraint):
        return []
    if isinstance(r, (PlanarityRestraint, TorsionRestraint)):
        rows = [("symmetries", k, label, code) for k, (label, code) in
                enumerate(zip(r.atoms, r.symmetries or [], strict=False))]
    elif isinstance(r, AngleRestraint):
        rows = [("symmetry_i", None, r.atom_i, r.symmetry_i),
                ("symmetry_k", None, r.atom_k, r.symmetry_k)]
    else:
        rows = [("symmetry_j", None, r.atom_j, r.symmetry_j)]
    return [(*row, code) for *row, code in rows if code is not None]


def restraint_with_images(r: Restraint, codes: Mapping[tuple[str, int | None], str | None]
                          ) -> Restraint:
    """``r`` with the code of each ``(field, entry)`` in ``codes`` replaced."""
    update: dict[str, Any] = {}
    for (field, k), code in codes.items():
        if k is None:
            update[field] = code
        else:
            row = update.setdefault(field, list(r.symmetries or [None] * len(r.atoms)))
            row[k] = code
    return r.model_copy(update=update) if update else r


def restraint_as_it_ran(r: Restraint) -> Restraint | None:
    """``r`` as the release that stored it compiled it, where it holds a text
    that is no code (:mod:`rietx._symcode`).

    A shift with no operation was dropped for the nearest image.  ``None``
    where the file does not say which image ran, or the image is too many
    cells away for a code.
    """
    codes: dict[tuple[str, int | None], str | None] = {}
    for field, k, _, code in restraint_images(r):
        if _symcode.no_operation(code):
            codes[field, k] = None
        elif _symcode.fault(code) is not None:
            return None
    return restraint_with_images(r, codes)


def structure_as_it_ran(structure: Structure) -> Structure:
    """``structure`` with each phase's restraints as :func:`restraint_as_it_ran`
    gives them, less each it gives none for, or itself where every one is read
    as written.

    For a compile that draws a stored step, or a curve no restraint enters.  A
    new fit compiles the structure itself, which refuses such a restraint.
    """
    phases = []
    for phase in structure.phases:
        ran = [restraint_as_it_ran(r) for r in phase.restraints]
        same = all(r is was for r, was in zip(ran, phase.restraints, strict=True))
        phases.append(phase if same else phase.model_copy(
            update={"restraints": [r for r in ran if r is not None]}))
    if all(p is was for p, was in zip(phases, structure.phases, strict=True)):
        return structure
    return structure.model_copy(update={"phases": phases})


#: Each image field a release up to 1.15 wrote: (its index field, its shift
#: field, the field a code goes in today).
_OLD_IMAGE_FIELDS: tuple[tuple[str, str, str], ...] = (
    ("op_index", "translation", "symmetry_j"),
    ("op_index_i", "translation_i", "symmetry_i"),
    ("op_index_k", "translation_k", "symmetry_k"),
    ("op_indices", "translations", "symmetries"),
)

_OLD_IMAGE_NAMES = frozenset(name for index, shift, _ in _OLD_IMAGE_FIELDS for name in (index, shift))

#: One image as such a release held it: (today's field, its entry in a list of
#: atoms, the index, the shift).
_OldImage = tuple[str, int | None, int | None, tuple[int, int, int]]


def _old_images(row: Mapping) -> list[_OldImage]:
    """The images ``row`` holds in the fields of a release up to 1.15.

    One with neither index nor shift is the nearest image, ``None`` today, and
    is left out.  Raises where a value is not of the form those releases took.
    """
    def one(op, shift) -> tuple[int | None, tuple[int, int, int]]:
        shift = (0, 0, 0) if shift is None else shift
        whole = [v for v in (op, *(shift if isinstance(shift, (list, tuple)) else [shift]))
                 if v is not None]
        if (not isinstance(shift, (list, tuple)) or len(shift) != 3
                or not all(isinstance(v, numbers.Real) and not isinstance(v, bool)
                           and float(v).is_integer() for v in whole)):
            raise ValueError(f"op_index {op!r} with translation {shift!r} is not a whole "
                             "number with three whole cells")
        return None if op is None else int(op), tuple(int(v) for v in shift)

    out: list[_OldImage] = []
    for index, shift, field in _OLD_IMAGE_FIELDS:
        if index not in row and shift not in row:
            continue
        ops, shifts = row.get(index), row.get(shift)
        if field != "symmetries":
            out.append((field, None, *one(ops, shifts)))
            continue
        n = len(row["atoms"]) if isinstance(row.get("atoms"), (list, tuple)) else None
        for name, got in ((index, ops), (shift, shifts)):
            if got is not None and (not isinstance(got, (list, tuple)) or
                                    n is not None and len(got) != n):
                raise ValueError(f"{name} {got!r} does not hold one entry per atom")
        length = len(ops if ops is not None else shifts if shifts is not None else [])
        for k in range(length):
            op, tr = one(None if ops is None else ops[k], None if shifts is None else shifts[k])
            out.append((field, k, op, tr))
    return [x for x in out if x[2] is not None or any(x[3])]


def _old_image_refusal(cls: type, data: Mapping) -> str | None:
    """What refuses a restraint of class ``cls`` written with ``op_index``, if anything."""
    if _OLD_IMAGE_NAMES.isdisjoint(data):      # asked of a row by each kind of restraint
        return None
    old = [name for index, shift, field in _OLD_IMAGE_FIELDS if field in cls.model_fields
           for name in (index, shift) if name in data]
    if not old:
        return None
    fields = [f for _, _, f in _OLD_IMAGE_FIELDS if f in cls.model_fields]
    said = (f"{' and '.join(old)} no longer name{'s' if len(old) == 1 else ''} an image; "
            f"give its CIF symmetry code as {' and '.join(fields)}")
    try:
        images = _old_images(data)
    except ValueError:
        return f"{said}, such as '2_655'"
    if "symmetries" in fields and not isinstance(data.get("atoms"), (list, tuple)):
        return f"{said}, one for each of its atoms"
    if not images:
        return f"{said}, or leave {'it' if len(fields) == 1 else 'them'} out for the nearest image"
    now = {}
    for field, k, op, shift in images:
        # the first atom of a list sits where it is stored, plus its shift
        op = 0 if op is None and k == 0 else op
        code = None if op is None or op < 0 else _symcode.write(op, shift)
        if code is None:
            return f"{said}, such as '2_655'"
        if k is None:
            now[field] = code
        else:
            now.setdefault(field, [None] * len(data["atoms"]))[k] = code
    return (f"{said}: {', '.join(f'{f}={c!r}' for f, c in now.items())} for an atom on a "
            "general position. On a special position the old number counted fewer "
            "operations, so take the code from Refinement.geometry(), which prints the "
            "one of each contact")


def _code_beside_label(cls: type, data: Mapping) -> str | None:
    """What refuses a ``(label, code)`` pair for an atom, as a
    :class:`~rietx.schemas.results.GeometryRequest` takes it, if anything.

    Says where the code goes, or that this atom carries none.
    """
    def pair(v: Any) -> bool:
        return (isinstance(v, (tuple, list)) and len(v) == 2
                and all(isinstance(x, str) for x in v))

    if not any(isinstance(data.get(f), (tuple, list)) for f in ("atoms", "atom_i", "atom_j", "atom_k")):
        return None
    alone = "a restraint names an atom by its label alone"
    atoms = data.get("atoms")
    for k, v in enumerate(atoms if isinstance(atoms, (list, tuple)) else ()):
        if pair(v):
            return f"{alone}: give atoms[{k}]={v[0]!r} and symmetries[{k}]={v[1]!r}"
    for field in ("atom_i", "atom_j", "atom_k"):
        v = data.get(field)
        if not pair(v):
            continue
        image = field.replace("atom_", "symmetry_")
        if image in cls.model_fields:
            return f"{alone}: give {field}={v[0]!r} and {image}={v[1]!r}"
        said = f"{alone}, and {field} is taken where it is stored. "
        other = data.get("atom_j")
        if field == "atom_i" and isinstance(other, str):
            return (f"{said}Give the two the other way round: atom_i={other!r}, "
                    f"atom_j={v[0]!r}, symmetry_j={v[1]!r}")
        return (f"{said}Give {field}={v[0]!r} and the codes that place the other atoms "
                "about it, as Refinement.geometry() prints them")
    return None


def restraint_on(r: Restraint, names: Mapping[str, str]) -> Restraint:
    """``r`` with each atom label ``names`` maps written as its new one."""
    if not any(label in names for _, label in restraint_atoms(r)):
        return r
    if isinstance(r, (PlanarityRestraint, TorsionRestraint)):
        return r.model_copy(update={"atoms": [names.get(x, x) for x in r.atoms]})
    return r.model_copy(update={f: names.get(x, x) for f, x in restraint_atoms(r)})


def _restraints_named_by_index(data: Any, stored: bool) -> tuple[Any, list[tuple[int, str, str]]]:
    """A stored phase whose restraints number their atoms, read onto labels (WP-2140).

    Before schema 0.64 a restraint held each atom's place in ``Phase.atoms``.
    An integer in such a field is that spelling and nothing else, since a label
    is text, and the list it counts is in the same document.  So the read needs
    no version and happens wherever a document is parsed: a history, a
    structure the caller dumped.

    Two old documents need more.  A phase could repeat a label, and a restraint
    on one of the repeats then has no label of its own.  In a ``stored``
    document, whose reader reports it, those repeats are renamed as a structure
    reader renames them (:func:`~rietx.crystallography.twins.renamed_labels`);
    any other repeats the label still, and the phase refuses it.  And a history could
    hold a number past the end of the list, which is kept as ``"index 7"``: no
    label holds a space, so it names no atom, and the refusal says what it was.

    Returns the document (the argument itself when nothing changed, never
    written to) and the renames as ``(index, old, new)``.
    """
    if not isinstance(data, Mapping):
        return data, []
    rows, atoms = data.get("restraints"), data.get("atoms")
    if not isinstance(rows, (list, tuple)) or not isinstance(atoms, (list, tuple)):
        return data, []

    def is_index(v: Any) -> bool:
        return isinstance(v, numbers.Integral) and not isinstance(v, bool)

    def indices(row: Any) -> list[int]:
        if not isinstance(row, Mapping):
            return []
        many = row.get("atoms")
        named = [row.get(k) for k in ("atom_i", "atom_j", "atom_k")]
        return [int(v) for v in named + (list(many) if isinstance(many, (list, tuple))
                                         else []) if is_index(v)]

    used = {j for row in rows for j in indices(row)}
    if not used:
        return data, []
    labels = [a.get("label") if isinstance(a, Mapping) else getattr(a, "label", None)
              for a in atoms]
    if not all(isinstance(label, str) for label in labels):
        return data, []              # the atoms' own refusal says what is wrong
    out = dict(data)
    renames: list[tuple[int, str, str]] = []
    twice = {labels[j] for j in used if 0 <= j < len(labels)
             } & set(repeated_labels(labels))
    if stored and twice:
        from ..crystallography.twins import renamed_labels

        renames = [r for r in renamed_labels(labels) if r[1] in twice]
        renamed = list(atoms)
        for j, _, new in renames:
            a = atoms[j]
            renamed[j] = ({**a, "label": new} if isinstance(a, Mapping)
                          else a.model_copy(update={"label": new}))
            labels[j] = new
        out["atoms"] = renamed

    def name(v: Any) -> Any:
        if not is_index(v):
            return v
        return labels[v] if 0 <= v < len(labels) else f"index {int(v)}"

    def read(row: Any) -> Any:
        if not indices(row):
            return row
        new = {k: name(v) if k in ("atom_i", "atom_j", "atom_k") else v
               for k, v in row.items()}
        if isinstance(new.get("atoms"), (list, tuple)):
            new["atoms"] = [name(v) for v in new["atoms"]]
        return new

    out["restraints"] = [read(row) for row in rows]
    return out, renames


def _restraints_without_old_images(data: Any) -> tuple[Any, dict[int, list[_OldImage]]]:
    """A phase document with the image fields of release 1.15 taken off its restraints.

    Returns the document (the argument itself when it holds none, never
    written to) and each image by its restraint's place, for
    :func:`~rietx.crystallography.stored_images.on_codes` to put back as codes
    on the parsed phase.  Such a field is that release's spelling and nothing
    else, so the read needs no version, as :func:`_restraints_named_by_index`'s
    does not.  A row that also holds a field of today, or one that another
    kind of restraint took, is left for the restraint to refuse.
    """
    rows = data.get("restraints") if isinstance(data, Mapping) else None
    if not isinstance(rows, (list, tuple)):
        return data, {}
    old = {name: field for index, shift, field in _OLD_IMAGE_FIELDS for name in (index, shift)}
    now = {field for *_, field in _OLD_IMAGE_FIELDS}
    images: dict[int, list[_OldImage]] = {}
    out = list(rows)
    for k, row in enumerate(rows):
        if not isinstance(row, Mapping) or not old.keys() & row.keys() or now & row.keys():
            continue
        takes = ({"symmetries"} if "atoms" in row else
                 {"symmetry_i", "symmetry_k"} if "atom_k" in row else
                 {"symmetry_j"} if "atom_j" in row else set())
        if any(old[name] not in takes for name in old.keys() & row.keys()):
            continue
        found = _old_images(row)
        if found:
            images[k] = found
        out[k] = {name: v for name, v in row.items() if name not in old}
    if all(a is b for a, b in zip(out, rows, strict=True)):
        return data, {}
    return {**data, "restraints": out}, images


def _operations_listed(phase: "Phase") -> int | None:
    """How many operations the group of ``phase`` lists, which a code counts in.

    ``None`` where the group resolves to none, which the parameter table says.
    """
    from ..crystallography.symmetry import _group_arrays, group_key, resolve_group

    try:
        group = resolve_group(phase.space_group, phase.symmetry_operations)
    except (ValueError, RuntimeError):
        return None
    return len(_group_arrays(group_key(group))[1])


class MagneticParent(Base):
    """The parent a magnetic phase is stated against, as magCIF records it.

    magCIF's ``_parent_space_group`` and ``_parent_propagation_vector``
    categories (``cif_mag.dic``), one record (WP-1918 I-b, decided 2026-11-01).

    Every field is **as stated** and a record of provenance: nothing here
    builds a group, a cell or a reflection.  ``space_group`` is
    ``_parent_space_group.name_H-M_alt``.
    No k is **reduced** modulo the lattice: an integer k in a centred parent,
    (1, 0, 0) in an F-centred cell, is a zone-boundary vector and not Γ, so it
    is kept as the file wrote it.  An
    empty tuple is refused, since it would say the same as ``None``.

    A record of what the file states, not a multi-k model: several k are kept
    so a read and a write keep every one (ruled by Mike, 2026-12-08, in place
    of the singular field decided on 2026-11-01).  Which k belong to one star
    or one irrep is the multi-k model's question, not this record's.

    Attributes
    ----------
    space_group
        The parent's space-group symbol. ``None`` where the file states none or two
        that disagree, or where ``magnetic_supercell`` built the phase from a parent
        whose group has no symbol.
    child_transform_Pp_abc
        The change of cell and origin from the parent to this phase, as in
        ``'2a,b,c;0,0,0'`` for a cell doubled along a. ``None`` where the file
        states none.
    propagation_vectors
        Every propagation vector the file states, in its order and as written. Each
        is three strings, in fractions of the parent's reciprocal axes. ``None``
        where the file states none, or ``magnetic_supercell`` was given none.
    """

    space_group: str | None = None
    child_transform_Pp_abc: str | None = None
    propagation_vectors: tuple[tuple[str, str, str], ...] | None = None

    @field_validator("propagation_vectors")
    @classmethod
    def _none_not_empty(cls, value):
        """Refuse ``()``: a file stating no k is ``None``."""
        if value is not None and not value:
            raise ValueError(
                "parent.propagation_vectors is empty; a parent that states no "
                "k is propagation_vectors=None")
        return value

    @field_validator("child_transform_Pp_abc")
    @classmethod
    def _a_transform(cls, value: str | None) -> str | None:
        """Refuse a child transform that is not a (P,p) in magCIF's form."""
        if value is None:
            return value
        from ..crystallography.magnetic.operators import parse_transform

        try:
            parse_transform(value)
        except ValueError as exc:
            raise ValueError(f"parent.child_transform_Pp_abc: {exc}") from exc
        return value


class MagneticSymmetry(Base):
    """A magnetic (Shubnikov) space group as the two magCIF loops that state it.

    ``operations`` is ``_space_group_symop_magn_operation.xyz`` and ``centerings``
    ``_space_group_symop_magn_centering.xyz``.  **This is the stored form**: no
    Shubnikov symbol is resolved by rietx, because no dependency here parses
    one and every route a user has to a magnetic structure (MAGNDATA,
    ISODISTORT, k-SUBGROUPSMAG, a magCIF from any of them) already emits the
    operator list.

    The operators are the model (``planning`` D-4).  A UNI/BNS/OG *number* is
    nonetheless accepted as an
    alternative **input**: pass an ``int`` or a number string in place of the
    block and it is resolved through spglib's database by
    ``crystallography.magnetic.operators.magnetic_group`` (issue #257 A4),
    which fills all four fields.  What is stored is still the operator list.

    A commensurate k ≠ 0 structure is stated in its **magnetic supercell**
    with the parent it came from recorded in ``parent``
    (:class:`MagneticParent`: the parent's space group, the child transform
    and k): that is what magCIF itself does, and it is what lets one
    reflection list and one scale serve the nuclear and the magnetic
    contribution.  It is a *record* of provenance, never a propagation vector
    that generates reflections (that is WP-1326's route, which a moment model
    refuses: :func:`refuse_moment_model_with_k`).

    Attributes
    ----------
    operations
        The symmetry operations. Each is ``x,y,z`` text with a fourth field, ``+1``
        or ``-1`` where the operation reverses time, as in ``"-x,-y,z,-1"``.
        Together with ``centerings`` they must form a group.
    centerings
        The centring translations in the same form, the identity included. One
        ending ``-1`` is an anti-centring.
    bns_number
        The group's number in the Belov-Neronova-Smirnova tables, such as
        ``"136.499"``. ``None`` where nothing states it. This number and the next
        three fields are labels, and no calculation reads them. A magCIF is not
        written where a number contradicts the operations.
    og_number
        The group's number in the Opechowski-Guccione tables, such as
        ``"136.5.1156"``. ``None`` where nothing states it.
    uni_number
        The group's number from 1 to 1651 in the unified list that spglib uses.
        ``None`` where nothing states it, or spglib did not recognise the
        operations.
    symbol
        The group's BNS symbol as a file states it. ``None`` where none was read.
    setting
        The change of cell and origin from this phase's setting to the standard BNS
        one, as in ``'b,-a,c;0,0,0'``. No calculation reads it. ``None`` where it is
        not known.
    parent
        The parent structure the phase was derived from. It is a record, and adds no
        reflection. ``None`` where nothing names one.
    """

    operations: list[str]
    centerings: list[str] = Field(default_factory=lambda: ["x,y,z,+1"])
    bns_number: str | None = None
    og_number: str | None = None
    uni_number: int | None = None
    symbol: str | None = None
    #: magCIF's ``_space_group_magn.transform_BNS_Pp_abc``; the writer omits a
    #: value that is not in that form (#610).
    setting: str | None = None
    #: Written
    #: by the magCIF reader and by ``magnetic.supercell.magnetic_supercell``.
    parent: MagneticParent | None = None

    @model_validator(mode="before")
    @classmethod
    def _fold_parent_k(cls, value):
        """A document from before schema 0.63 opens: its
        ``propagation_vector_parent`` is the one k of
        ``parent.propagation_vectors``.

        The field vanished with no alias (WP-1918 I-b): the maintainer's
        standing ruling is that old files always open and old code need not.
        An explicit ``parent.propagation_vectors`` wins, as in every renamed
        field's migration.
        """
        if not isinstance(value, dict) or "propagation_vector_parent" not in value:
            return value
        out = dict(value)
        k = out.pop("propagation_vector_parent")
        if k is None:
            return out
        parent = out.get("parent")
        if isinstance(parent, MagneticParent):
            parent = parent.model_dump()
        if parent is None:
            out["parent"] = {"propagation_vectors": [k]}
        elif isinstance(parent, dict) and parent.get("propagation_vectors") is None:
            out["parent"] = {**parent, "propagation_vectors": [k]}
        return out

    @model_validator(mode="before")
    @classmethod
    def _accept_a_number(cls, value):
        """A UNI/BNS/OG number in place of the block resolves to one (A4).

        ``magnetic_symmetry=1159`` (UNI), ``"136.499"`` (BNS) or
        ``"136.5.1156"`` (OG) all become the same operator list with the
        database's own metadata attached, which is the input a user who has a
        *number* rather than a magCIF actually has.  Anything else is passed
        through to normal validation.

        The operators are in spglib's default database setting.  ``setting``
        is the identity transform where that is the published reference
        setting, and ``None`` for the 218 groups served in origin choice 1
        where the published tables have choice 2.  Nine orthorhombic groups,
        served with two axes exchanged against the published setting, are
        **refused** by number: a moment typed on the crystal axes is a
        different structure in the two, and a number does not say which is
        meant.  The text names both and the operator list that states each
        (``crystallography.magnetic.operators._number_with_two_settings``).
        ``magnetic_group`` there names both classes and ``database_settings``
        lists the settings on offer.
        """
        if isinstance(value, (int, str)) and not isinstance(value, bool):
            from ..crystallography.magnetic.operators import (
                _number_with_two_settings,
                _transform_to_reference_setting,
                magnetic_group,
            )

            group = magnetic_group(value)
            # nine groups come out of the database with two axes exchanged
            # against the published setting, and a number does not say which
            # of the two a moment was typed in: refused, naming both
            if (refusal := _number_with_two_settings(group, value)) is not None:
                raise ValueError(refusal)
            ops, cent = group.xyz_strings()
            # ``setting`` is magCIF's transform_BNS_Pp_abc, current -> BNS
            # reference, and a number resolves to the database's default
            # setting (``hall_number=0``).  That is the reference setting for
            # most groups, so the transform is the identity; where it is not,
            # no transform was computed and none is stated (``None``).  The
            # database's own prose (``group.setting``) is not a transform and
            # was written into that tag verbatim until #610.
            return {
                "operations": list(ops), "centerings": list(cent),
                "bns_number": group.bns_number, "og_number": group.og_number,
                "uni_number": group.uni_number,
                "setting": _transform_to_reference_setting(group.uni_number),
            }
        return value

    @model_validator(mode="after")
    def _is_a_group(self) -> "MagneticSymmetry":
        """Refuse a list that is not closed, or has no identity (M-5's guard).

        Parsing here rather than at compile is the opposite of the choice
        ``Atom.species`` makes, and deliberately so: an operator list is *not*
        a crystallography question the schema cannot answer — closure is
        arithmetic on the strings themselves, it needs no cell, no atoms and no
        wavelength, and a list that is not a group is not a magnetic space
        group under any later interpretation.  The cost is one import.
        """
        from ..crystallography.magnetic.operators import MagneticGroup

        if not self.operations:
            raise ValueError(
                "magnetic_symmetry.operations is empty; a magnetic space "
                "group is stated by its operator list and the identity "
                "'x,y,z,+1' is the least of it")
        try:
            MagneticGroup.from_xyz(self.operations, self.centerings)
        except ValueError as exc:
            raise ValueError(f"magnetic_symmetry: {exc}") from exc
        return self

    def group(self):
        """The :class:`~rietx.crystallography.magnetic.operators.MagneticGroup`."""
        from ..crystallography.magnetic.operators import MagneticGroup

        return MagneticGroup.from_xyz(
            self.operations, self.centerings,
            setting=self.setting or "as given", uni_number=self.uni_number,
            bns_number=self.bns_number, og_number=self.og_number)


#: Field names on :class:`Phase` that constitute a **moment model** — a
#: magnetic space group with moments on the sites.  The two descriptions of a
#: commensurate magnetic structure — a propagation vector on the nuclear cell
#: (WP-1326) and a magnetic space group with moments — must not both sit on
#: one phase, and :func:`refuse_moment_model_with_k` is the refusal that
#: enforces it, called from :meth:`Phase._k_is_usable`.  It was written and
#: tested by WP-1327 before ``Phase.propagation_vector`` existed, so that
#: adding the field was one call rather than a rule someone had to remember.
#: ``Atom.moment`` is not listed and does not need to be: a moment without a
#: magnetic symmetry is refused on its own (:meth:`Phase._moments_are_stateable`),
#: so a phase carrying any moment carries this field too.
MOMENT_MODEL_FIELDS: tuple[str, ...] = ("magnetic_symmetry",)


def refuse_moment_model_with_k(phase_name: str, present: Sequence[str]) -> None:
    """Raise when a phase declares both a propagation vector and a moment model.

    ``present`` is the moment-model fields the phase actually carries.  A
    commensurate magnetic structure can be described either by a propagation
    vector on the nuclear cell (this rung's hypothesis tool, no moments) or by
    a magnetic space group with moments in the magnetic supercell (WP-1327,
    the shape GSAS-II uses).  Both on one phase is not a richer model: it is
    the same physics stated twice with nothing to reconcile the two, so it is
    refused rather than silently letting one win.
    """
    if present:
        raise ValueError(
            f"phase {phase_name!r} declares a propagation vector and a moment "
            f"model ({', '.join(sorted(present))}) at once. A commensurate "
            "magnetic structure is described either by k on the nuclear cell "
            "— satellites, no moments, the hypothesis test — or by a magnetic "
            "space group with moments; the two say the same thing and nothing "
            "reconciles them. Drop propagation_vector to refine the moments, "
            "or drop the moment model to test the k")


class DistortionMode(Base):
    """One symmetry-adapted displacive mode of a child phase, and its amplitude (WP-1419).

    The ``vectors`` are the
    representatives' rows of the mode field
    (``crystallography.representation.distortion``), normalised in the AMPLIMODES unit:
    Σ mult·|ε|² = 1 over a primitive cell of the child lattice, in the
    unstrained reference metric (Perez-Mato, Orobengoa & Aroyo 2010, *Acta
    Cryst.* A66, 558, eqs. 3–4).  The orbit images carry the field through the
    phase's own group.

    ``amplitude`` is **absolute** (Å): the atoms sit at
    ``DistortionModes.base + Σ amplitude·vectors``, never at a displacement
    from wherever the last fit left them.  Its sign is a domain label for the
    driving mode, and only relative signs inside a basis are measured
    (Perez-Mato 2010 § 7).

    The keys say which mode this is, so a reader grouping modes by irrep, k,
    isotropy group or parent site needs no position in the list: ``irrep`` is
    rietx's small-irrep label at the first arm ``k`` of the star present in the
    child (``distortion`` convention 5), and ``isotropy_group`` the column a
    published table prints.  A ``site`` joins labels
    where the removed global translation couples two orbits.
    A ``parent_invariant`` mode is of the identity irrep at Γ, the one kind along which
    the parent structure is not a stationary point of χ².

    Written by ``displacive_statement``; no field has a default.

    Attributes
    ----------
    irrep
        rietx's own label for the irrep the mode belongs to. A published table or
        another program can use a different label for the same irrep.
    k
        The wavevector of that irrep, as three fractions of the parent's reciprocal
        axes.
    isotropy_group
        The space group a general displacement along this irrep's modes leaves.
    index
        The mode's place among the modes of its irrep, counted from 0.
    site
        The label of the parent atom whose copies the mode moves. Labels joined by
        ``+`` are atoms it moves together.
    parent_invariant
        Whether the mode keeps the parent's full symmetry. Such a mode moves atoms
        along coordinates the parent leaves free.
    vectors
        How far the mode moves each atom of ``Phase.atoms``, in the same order. Each
        is three fractions of the child cell per Å of amplitude. An atom it leaves
        in place has zeros.
    """

    irrep: str
    k: tuple[str, str, str]
    isotropy_group: str
    index: int
    site: str
    parent_invariant: bool
    vectors: list[tuple[float, float, float]]
    amplitude: Parameter

    @model_validator(mode="after")
    def _finite(self) -> "DistortionMode":
        if not all(math.isfinite(v) for row in self.vectors for v in row):
            raise ValueError(f"distortion mode {self.irrep} #{self.index}: a vector is not finite")
        return self


class DistortionModes(Base):
    """A child phase stated as its parent plus mode amplitudes (WP-1419, #286).

    The phase's coordinates are derived, not refined: atom j sits at
    ``base[j] + Σ_ν modes[ν].amplitude · modes[ν].vectors[j]`` (child fractions),
    and every parameter-table build writes that back into its x, y, z.  So the
    amplitude is absolute, in the ``Atom.aniso`` and Stephens pattern, and no
    re-basing of an anchored coordinate DOF can reach it (WP-1432).  An atom no
    mode moves keeps its own coordinate DOFs.

    ``base`` is the parent structure carried into the child cell, shifted by the
    polar child's global translation where it has one, which is not a mode.
    ``transform`` is in ``transform_BNS_Pp_abc`` form,
    r_parent = P·r_child + p, as ``ParentCell.transform`` writes it.
    ``reference_cell`` is the metric Pᵀ·G_parent·P, stored
    so the Å reading is reproducible.

    The modes come with the driving irrep first.  Build the record with
    ``rietx.crystallography.representation.distortion.displacive_statement``,
    which also states the cell through ``Phase.parent_cell``; the two records
    must name one parent group and one (P, p), or the phase is refused.  The
    parameter table refuses one whose stored coordinates disagree with it
    (``DISTORTION_DRIFT_TOL``) or whose mode vector leaves its site's allowed
    subspace.

    Attributes
    ----------
    parent_space_group
        The parent's space-group symbol.
    transform
        The change of cell and origin from the parent to the child, as in
        ``'a,2b,b+c;0,0,0'``.
    reference_cell
        The child cell with no strain: a, b and c in Å, then the angles in degrees.
        It is the parent's cell carried through ``transform``, or the child's own
        cell averaged over the parent's symmetry where the record was built with
        ``reference="average"``. The modes are normalised in it, and a fit does not
        change it.
    base
        Where each atom of ``Phase.atoms`` sits with every amplitude at 0, in
        fractions of the child cell.
    modes
        The modes and their amplitudes. An atom's position is its ``base`` plus the
        sum of each amplitude times that mode's vector.
    """

    parent_space_group: str
    transform: str
    reference_cell: tuple[float, float, float, float, float, float]
    base: list[tuple[float, float, float]]
    modes: list[DistortionMode]

    @model_validator(mode="after")
    def _consistent(self) -> "DistortionModes":
        if not all(math.isfinite(v) for row in self.base for v in row):
            raise ValueError("distortion_modes.base: a position is not finite")
        if not all(math.isfinite(v) for v in self.reference_cell):
            raise ValueError("distortion_modes.reference_cell: a value is not finite")
        for m in self.modes:
            if len(m.vectors) != len(self.base):
                raise ValueError(
                    f"distortion mode {m.irrep} #{m.index} ({m.site}) has {len(m.vectors)} "
                    f"vectors for {len(self.base)} base positions; one per atom of the phase")
        keys = [(m.irrep, m.k, m.index, m.site) for m in self.modes]
        if len(keys) != len(set(keys)):
            raise ValueError("distortion_modes lists one (irrep, k, index, site) twice")
        return self


class ParentCell(Base):
    """A child's cell stated as its parent's cell carried through (P, p), plus strain.

    WP-1419 (#286, #293, #746): a child phase (a superstructure in the cell
    ``transform`` makes of its parent's) whose ``parent_cell`` is set does not
    refine its own six cell parameters.  It refines the **parent's** cell,
    under the parent group's own constraints, and the Γ lattice strains its
    own group allows and the parent's does not; the child's a, b, c, α, β, γ
    are derived from them, G′ = Pᵀ·(G_parent + 2·L·E·L)·P
    (``crystallography.metric``), and locked.  This is how a child cell whose
    axes are not conventional for its own point group (a C-centred type in a
    primitive doubled cell, so no tie or fixed angle states its metric) gets a
    cell at all, and it is the convention of mode-amplitude refinement: the
    parent's cell refined, the child's derived, a strain freed only where the
    data show one.

    ``transform`` is
    (P, p) in ``transform_BNS_Pp_abc`` form (the child's
    axes as combinations of the parent's).  ``strain`` follows the order of
    ``crystallography.metric.strain_basis``; the parameter table
    refuses a list of the wrong length and says how long it must be.  Built by
    ``magnetic_supercell`` with every strain at zero and held, and by
    ``displacive_statement`` with the child's own strains held (zero for a
    child at its parent's metric).

    Attributes
    ----------
    space_group
        The parent's space-group symbol. Its symmetry decides which cell parameters
        refine.
    transform
        The change of cell and origin from the parent to the child, as in
        ``'a,2b,b+c;0,0,0'``.
    cell
        The parent's cell. Its parameters refine in place of the child's own six.
    strain
        The amplitudes of the strains that the child's symmetry allows and the
        parent's forbids, as fractions. How many there are, and their order, follow
        from the two groups. Empty where there are none.
    """

    space_group: str
    transform: str
    cell: Cell
    strain: list[Parameter] = Field(default_factory=list)


#: The unit each arm reads a phase's **size** pair in, as it is stored on
#: ``Parameter.unit``.  A size coefficient is (180/π)·K·λ/L, a length only
#: through a wavelength: a constant-wavelength scan reads it in degrees, and a
#: time-of-flight bank, which has no single wavelength, reads K/L in Å⁻¹ and
#: its square (``model.forward_tof.sample_broadening_terms``).  The strain pair
#: is λ-free and reads the same on both arms, so it is in neither table.
#: A bank fit writes its unit back on the parameter, and each arm's compile
#: refuses a non-zero size stored in the other's
#: (:func:`rietx.model.forward.size_unit_refusal`; #1548's follow-up, ruled
#: 2026-11-26).
SCAN_SIZE_UNITS: dict[str, str] = {"lor_size": "deg", "gauss_size": "deg^2"}
BANK_SIZE_UNITS: dict[str, str] = {"lor_size": "1/A", "gauss_size": "1/A^2"}


def _parent_records_disagree(modes: DistortionModes | None,
                            parent_cell: ParentCell | None) -> str | None:
    """Why ``Phase.distortion_modes`` and ``Phase.parent_cell`` disagree, or ``None``.

    Both name the parent group and the parent → child transform (WP-1419 C3).
    The groups are compared as settings (gemmi's extended Hermann–Mauguin
    symbol, so ``"Pm-3m"`` and ``"P m -3 m"`` agree), the transforms as exact
    (P, p), with p compared modulo the parent lattice.  ``None`` when either
    record is absent.  The ``Phase`` validator and the parameter table both ask
    it, since ``model_copy`` does not re-run validators.
    """
    if modes is None or parent_cell is None:
        return None
    from ..crystallography.magnetic.operators import parse_transform
    from ..crystallography.symmetry import get_spacegroup

    def setting(symbol: str) -> str:
        try:
            return get_spacegroup(symbol).xhm()
        except ValueError:
            return symbol.replace(" ", "")

    if setting(modes.parent_space_group) != setting(parent_cell.space_group):
        return (f"distortion_modes.parent_space_group {modes.parent_space_group!r} and "
                f"parent_cell.space_group {parent_cell.space_group!r} name different "
                "parents; restate the child with displacive_statement, which writes both")
    try:
        p_modes, o_modes = parse_transform(modes.transform)
        p_cell, o_cell = parse_transform(parent_cell.transform)
    except ValueError as exc:
        return f"a parent → child transform cannot be read ({exc})"
    if p_modes != p_cell or any((a - b).denominator != 1 for a, b in zip(o_modes, o_cell)):
        return (f"distortion_modes.transform {modes.transform!r} and parent_cell.transform "
                f"{parent_cell.transform!r} are different (P, p), so the modes and the cell "
                "describe different children; restate the child with displacive_statement, "
                "which writes both")
    return None


class ExtractedIntensities(Base):
    """An hkl phase's per-reflection |F|², held while its scale refines.

    Scarlett & Madsen (2006), Powder Diffr. 21, 278: where an unknown phase
    indexes but has no structure, "empirical structure factors" measured from
    a pattern in which it is the main phase take the place of computed ones,
    and the phase's peaks are scaled as one entity (p. 279).  rietx builds the
    table from a Pawley fit (:meth:`rietx.Refinement.extracted_phase`), with
    the multiplicity, the Lorentz-polarisation factor, the specimen
    absorption and the surface roughness of the primary line divided out, so
    the table enters the forward model where ``|F|²`` does.

    ``hkl`` are the reflections as the phase's own reflection list writes
    them, one row per Laue orbit; ``f_squared`` is on an arbitrary scale,
    which is why a weight fraction needs ``cell_mass``.  ``cell_mass`` is
    the calibrated (ZM)_α of the paper's eq. 9 (PONKCS), in g/mol per cell
    on the table's own scale.  It has no physical meaning, and it belongs
    to this table: an intensity table extracted again needs a new
    calibration (:meth:`rietx.Refinement.calibrate_cell_mass`).  ``None``
    leaves the phase out of the weight fractions, as a Pawley phase is.
    ``calibration`` is the calibration's own record, one line written by the
    verb, so a weight fraction built on the constant says where it came
    from.

    Attributes
    ----------
    hkl
        The reflections, one for each set of equivalent ones.
    f_squared
        The squared structure factor of each reflection in ``hkl``, in the same
        order. The scale is arbitrary, so only the ratios mean anything.
    cell_mass
        The calibrated mass of the unit cell, in g/mol, on the scale of this table.
        It is not the mass of the atoms. ``None`` leaves the phase without a weight
        fraction.
    cell_mass_stderr
        The esd of ``cell_mass``, in g/mol. ``None`` where there is no ``cell_mass``
        or its calibration gave no esd.
    calibration
        One line that says how ``cell_mass`` was found. ``None`` where
        ``Refinement.calibrate_cell_mass`` did not write it.
    """

    hkl: list[tuple[int, int, int]]
    f_squared: list[float]
    cell_mass: float | None = None
    cell_mass_stderr: float | None = None
    calibration: str | None = None

    @model_validator(mode="after")
    def _consistent(self) -> "ExtractedIntensities":
        if len(self.hkl) != len(self.f_squared):
            raise ValueError(
                f"extracted intensities carry {len(self.hkl)} hkl rows and "
                f"{len(self.f_squared)} f_squared values; they pair row by row")
        if not self.hkl:
            raise ValueError("extracted intensities carry no reflection")
        if len(set(self.hkl)) != len(self.hkl):
            raise ValueError("extracted intensities list an hkl twice")
        bad = [v for v in self.f_squared if not (math.isfinite(v) and v >= 0.0)]
        if bad:
            raise ValueError(
                f"extracted f_squared must be finite and >= 0; got {bad[:3]}")
        if self.cell_mass is not None and not (math.isfinite(self.cell_mass)
                                               and self.cell_mass > 0.0):
            raise ValueError(
                f"a calibrated cell_mass must be finite and > 0; got "
                f"{self.cell_mass}")
        return self


def repeated_labels(labels) -> list[str]:
    """The labels that occur more than once, sorted (WP-2140)."""
    seen: set[str] = set()
    twice: set[str] = set()
    for label in labels:
        (twice if label in seen else seen).add(label)
    return sorted(twice)


#: The characters an atom label may hold: ASCII letters, digits and ``_``
#: (WP-2140; Yue's ruling, 2026-12-11).  A label is a dot-path segment, where
#: ``.`` splits a path and fnmatch reads ``*``, ``?``, ``[`` and ``]`` as a
#: pattern, and a row of the ``.rxt`` text document, which splits on white
#: space and ``,`` and starts a comment at ``#``.  An allow-list closes both.
LABEL_ALLOWED_CHARACTERS = frozenset(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_")

_DIGITS_ONLY = re.compile(r"[0-9]+")

#: how many of a phase's labels a refusal lists when none is close
_LABELS_LISTED = 8


def label_segment_fault(label: str) -> str | None:
    """Why ``label`` cannot be a dot-path segment, or ``None`` when it can (WP-2140).

    A segment is ASCII letters, digits and ``_`` only
    (:data:`LABEL_ALLOWED_CHARACTERS`), not empty, and not digits only, since
    ``phases.0.atoms.3`` named the fourth atom until schema 0.64 and a label
    ``3`` would read as that place.  Yue's ruling of 2026-12-02 puts every atom reference on its
    label, so a label must be one segment; the allow-list is the ruling of
    2026-12-11.
    """
    if not label:
        return "is empty"
    bad = sorted({c for c in label if c not in LABEL_ALLOWED_CHARACTERS})
    if bad:
        return f"holds {' '.join(repr(c) for c in bad)}"
    if _DIGITS_ONLY.fullmatch(label):
        return "is digits only, which reads as an atom index"
    return None


class Phase(_InheritsDeclaredDefaults):
    """A crystalline phase: symmetry, cell, atoms, scale, sample broadening.

    Attributes
    ----------
    name
        The phase's label in results, plots and exported files.
    space_group
        A Hermann-Mauguin symbol such as ``F m -3 m``, or the group's number as
        text. Beside ``symmetry_operations`` it is a label.
    symmetry_operations
        The operations as ``x,y,z`` triplets, for a group that no symbol names in
        this cell. ``None`` takes them from ``space_group``.
    cell
        The lattice parameters.
    atoms
        The atoms of the asymmetric unit. At least one is needed. A Le Bail or
        Pawley fit does not use them.
    intensities
        Where the reflection intensities come from in a Rietveld fit. ``structure``
        computes them from the atoms, ``pawley`` refines one per reflection, and
        ``extracted`` holds the values in ``extracted_intensities``.
    extracted_intensities
        The held |F|² values of an ``extracted`` phase, from an earlier extraction.
        ``None`` for the other two choices.
    preferred_orientation
        The March-Dollase correction for preferred orientation about one axis.
        ``None`` applies none.
    texture
        The spherical-harmonics correction for preferred orientation. ``None``
        applies none, and a phase takes one of the two corrections at most.
    microstrain
        Stephens' strain broadening that depends on hkl. It replaces ``lor_strain``.
        ``None`` applies none.
    particle_radius_um
        The particle radius in µm, from a micrograph or a size analysis, for
        Brindley's microabsorption correction to the weight fractions. It is not the
        crystallite size. ``None`` applies no correction.
    formula_units
        Formula units per cell, for a solid solution whose occupancies do not reduce
        to whole numbers. ``None`` lets rietx work it out from the occupancies.
    propagation_vector
        A commensurate propagation vector k as three fractions, such as ``('1/2',
        '0', '0')``. It adds satellite reflections at H ± k. A Le Bail or Pawley fit
        gives them intensity, and a Rietveld fit computes none there. ``None`` adds
        none.
    modulation
        A modulation vector that need not be commensurate, and the orders of its
        satellites. A Pawley fit gives them intensity and refines the vector with
        the cell. ``None`` adds none.
    magnetic_symmetry
        The magnetic space group. Atoms can carry a moment only where it is set.
        ``None`` is a phase with no magnetic scattering.
    restraints
        Soft restraints on this phase's bond lengths, angles and parameter values.
        They act in a Rietveld fit alone.
    rigid_bodies
        Groups of this phase's atoms that move as one unit. Empty means every atom
        refines by itself.
    floating_origin
        What fixes the origin along a polar axis, where the whole structure can
        slide without changing the pattern. ``hold`` holds one coordinate,
        ``centroid`` restrains the centre of the sites, and ``None`` does nothing.
    distortion_modes
        The structure stated as its parent plus the amplitudes of symmetry-adapted
        modes, which refine in place of the coordinates they move. ``None`` refines
        the coordinates.
    peak_equations
        Terms you write for this phase's peak widths, positions or intensities
        ([Peak equations](data.md#peak-equations)). Empty adds none.
    tables
        Tables of one variable that the phase's peak equations call by name, as in
        ``G(two_theta)``. They are fixed data.
    parent_cell
        The cell stated as the parent's cell plus the strains the group allows,
        which refine in place of ``cell``. ``None`` refines the cell.
    """

    _declared_optional: ClassVar[dict] = {"extinction": _declared_extinction}

    name: str
    space_group: str  # Hermann-Mauguin symbol or number-as-string, resolved via gemmi
    # The phase's symmetry operations as ``x,y,z`` triplets, when the phase
    # carries them explicitly instead of leaving them to be resolved from
    # ``space_group``.  ``None`` — the default, and every phase written before
    # this field existed — is exactly the old behaviour: gemmi resolves the
    # symbol and every consumer reads the operations from it.
    #
    # **Why a phase may need to carry them.**  A parent operation whose
    # translation along a doubled axis is a half becomes a *quarter* in the
    # child cell, and no Hermann-Mauguin symbol in any tabulated setting has a
    # quarter in its operation list.  The child group is a perfectly good space
    # group of that cell — orbits, site multiplicities and systematic absences
    # all defined — and the only thing it lacks is a name.  Without this field
    # the only honest answer to such a child is a refusal; with it the answer
    # is the list.
    #
    # **The rule for ``space_group`` beside it**, and it is a rule about
    # *labels*.  When the list is present ``space_group`` is a label, and one
    # of two kinds:
    #
    # * **bracketed** — ``"P m 1 1 [unnamed in 2a,b,a+c]"``.  The bracket is
    #   the marker that says "this symbol does not generate this group": the
    #   text before it is the closest standard *type* and no agreement with the
    #   list is claimed or checked.  A bracketed label **requires** the list
    #   (there would otherwise be nothing to fall back on), and the list is
    #   then the whole of the phase's symmetry.
    # * **a plain symbol** — the list must then be *exactly* the operations
    #   that symbol generates, and a disagreement is refused rather than
    #   resolved in either direction.  A redundant-but-verified list is what
    #   lets a caller state a group two ways and be told when the two are not
    #   the same group; silently preferring one of them is how a fit ends up
    #   with the wrong absences under a right-looking symbol.
    #
    # Stored canonically (gemmi's own triplet spelling, duplicates dropped) so
    # a JSON round trip is bit-identical, and **in the caller's order**,
    # because a CIF symmetry code is an index into a listed order.
    symmetry_operations: list[str] | None = None
    cell: Cell
    atoms: list[Atom]
    scale: Parameter = Field(
        default_factory=lambda: Parameter(value=1.0, min=0.0)
    )
    # Where this phase's per-reflection intensities come from (WP-2321, the
    # maintainer's ruling of 2026-12-02).  ``"structure"`` (the default, and
    # every phase written before the field) computes |F|² from the atoms.
    # ``"pawley"`` refines one intensity per reflection (Pawley 1981, J. Appl.
    # Cryst. 14, 357), so the phase needs a cell and a space group and no
    # structure; its atoms, scale and texture are force-fixed.  It acts in a
    # ``fit(mode="rietveld")``, beside the phases fitted from their structure.
    # ``fit(mode="pawley")`` and ``"lebail"`` already treat every phase as
    # structure-free, so the field changes nothing there, except that a
    # ``"pawley"`` phase in a Le Bail fit is refused before any work
    # (``schemas.common.phase_modes``).
    # ``"extracted"`` (PONKCS, Scarlett & Madsen 2006) holds the per-reflection
    # |F|² of ``extracted_intensities`` fixed while the scale refines, so the
    # phase is drawn as a Rietveld phase whose |F|² is that table.  Its atoms
    # (a Le Bail dummy) and extinction are force-fixed; its scale, cell, widths
    # and texture refine.  Rietveld fits only.
    intensities: Literal["structure", "pawley", "extracted"] = "structure"
    # The table an ``"extracted"`` phase holds, with its calibrated cell mass.
    # Present exactly when ``intensities == "extracted"``.
    extracted_intensities: ExtractedIntensities | None = None
    # Primary-extinction coefficient (Sabine model, model/extinction.py), the
    # squared mosaic-block size D² in µm² (WP-1451).  Attenuates the strong
    # low-angle reflections of a well-crystallised sample: each reflection's
    # integrated intensity is multiplied by
    # E(hkl) = E_B·sin²θ + E_L·cos²θ with a dimensionless x ∝ ext·|F|²·(λ/V)².
    # Opt-in (WP-1944): None ⇒ no extinction and no table entry, so no plan
    # can free it.  Declare it with a number, ``phase.extinction = 0.0``,
    # which the validator below turns into the bounded parameter; a stored
    # value from an older file opens unchanged, as a declaration.  The
    # structural plan's extinction stage frees only a declared phase, as its
    # preferred-orientation and roughness stages do.  Measured over 69 fits
    # before the change, the plan freeing it on every phase put one value
    # past 3σ, on a synthetic pattern with none planted.
    extinction: Parameter | None = None
    # Optional single-axis March-Dollase preferred-orientation correction
    # (model/preferred_orientation.py).  None ⇒ no correction; a block with the
    # default r = 1 is also exactly the identity, so it is opt-in and never
    # perturbs a phase that does not free r.  The axis is fixed integer hkl; only
    # r enters the least-squares fit.
    preferred_orientation: PreferredOrientation | None = None
    # Optional spherical-harmonics preferred-orientation correction (WP-1960,
    # crystallography/spherical_harmonics.py).  None ⇒ no correction; every
    # coefficient at 0 is also exactly the identity.  One effect, so a phase
    # declares this or ``preferred_orientation``, never both.
    texture: SphericalHarmonicTexture | None = None
    # Sample contribution to Lorentzian width (deg 2θ units, see profiles.caglioti):
    # size term varies as 1/cosθ (Scherrer), strain term as tanθ.  Lorentzian
    # FWHMs add under convolution, so these stack on the instrument X, Y.
    lor_size: Parameter = Field(
        default_factory=lambda: Parameter(value=0.0, min=0.0, unit="deg")
    )
    lor_strain: Parameter = Field(
        default_factory=lambda: Parameter(value=0.0, min=0.0, unit="deg")
    )
    # A certified standard's stated size (``crystallography.standards.OwnWidth``),
    # which ``with_own_width`` there writes as ``lor_size`` once a wavelength is
    # known.  Private, so no document stores it: a dump made before that warns
    # (``Structure._dump_phases``).  ``None`` on every other phase.
    _own_width: Any = PrivateAttr(default=None)
    # Old label to new of every atom an edit renames.  The GUI states its typed
    # names, which may change the species too.  Where it is ``None``,
    # ``Refinement.edit`` fills it on its own copy from the atoms
    # (``crystallography.twins.state_renames``).  It sets it back once the edit
    # is taken, and it is private, so no document stores it (WP-2140).
    _atoms_renamed: dict[str, str] | None = PrivateAttr(default=None)
    # WP-1343.  The **magnetic** component's own extra Lorentzian broadening,
    # in the same deg-2θ units and under the same two laws as the pair above:
    # ``magnetic_lor_size`` as 1/cosθ (Scherrer, with the magnetic coherence
    # length in place of the crystallite size) and ``magnetic_lor_strain`` as
    # tanθ (a magnetic order parameter that varies across the specimen).
    #
    # They enter *only* the magnetic part of the intensity, added to the
    # nuclear widths under the package's own composition law (Lorentzian FWHMs
    # add): the magnetic component is drawn at
    # ``x + lor_size + magnetic_lor_size`` and ``y + lor_strain +
    # magnetic_lor_strain`` while the nuclear one keeps the widths it had.
    # That is the physics of an order that is coherent over a shorter length
    # than the crystallite — antiphase and domain-wall boundaries, an
    # incompletely grown order parameter near T_N — and it is what stops the
    # fit paying for a too-narrow calculated magnetic peak the only other way
    # it can: |F_m|² ∝ m², so shrinking the moment matches the broad peak's
    # *height* and the moment comes back low by the ratio of the two widths.
    #
    # Zero **is** the off state (no extra magnetic broadening) and is the
    # default, and the forward model divides by neither, so ``min = 0.0`` is
    # safe by root CLAUDE.md's rule.  The conversion to a
    # coherence length does divide, and ``model.microstructure`` already
    # answers a zero coefficient with no value at all rather than an infinite
    # length — ``lor_size``'s existing ``unavailable="at_zero"`` case.
    #
    # **Refused on a phase with no moment block**: a width on a component that
    # does not exist is a declared name nothing writes (WP-1076's trap).  The
    # refusal is of a *non-zero* value, because the zero default is carried by
    # every phase; and ``ParameterTable`` registers the two paths only where
    # ``magnetic_symmetry`` is declared, so on every other phase they cannot
    # be freed either.
    magnetic_lor_size: Parameter = Field(
        default_factory=lambda: Parameter(value=0.0, min=0.0, unit="deg")
    )
    magnetic_lor_strain: Parameter = Field(
        default_factory=lambda: Parameter(value=0.0, min=0.0, unit="deg")
    )
    # Sample contribution to Gaussian *variance* (deg² 2θ; variances add under
    # convolution): size term varies as 1/cos²θ (GSAS's P), strain term as
    # tan²θ (stacks on the instrument Caglioti U).  Together with lor_size /
    # lor_strain this is the instrument ⊕ sample profile split: calibrate
    # U V W X Y on a standard, freeze them, then refine only these four.
    gauss_size: Parameter = Field(
        default_factory=lambda: Parameter(value=0.0, min=0.0, unit="deg^2")
    )
    gauss_strain: Parameter = Field(
        default_factory=lambda: Parameter(value=0.0, min=0.0, unit="deg^2")
    )
    # Optional Stephens (1999) anisotropic strain broadening: an hkl-dependent
    # Lorentzian width Λ(hkl)·tanθ replacing the isotropic lor_strain·tanθ.
    # None ⇒ no correction, and all-zero coefficients are exactly the identity
    # too, so it is opt-in and never perturbs a phase that does not use it.
    # The isotropic direction of the S subspace *is* the lor_strain column
    # (identically, not merely correlated), so declaring a block locks
    # lor_strain and the width law reads zero for it, whatever value it
    # stores (CompiledModel.lor_strain_term, WP-1467) — the same bargain
    # Atom.aniso strikes with biso.
    microstrain: StephensStrain | None = None
    # Physical particle radius in micrometres, used only by the Brindley
    # microabsorption correction of QPA weight fractions (Brindley 1945).
    # There is no way to obtain it from the pattern: profile broadening
    # measures the *coherent domain* size, which is smaller than (and
    # unrelated to) the particle Brindley's absorption path runs through —
    # conflating the two is a classic error.  Supply it from a micrograph or
    # a particle-size analysis; leave None (the default) for no correction.
    # Not a Parameter on purpose: it must never enter the least-squares fit.
    particle_radius_um: float | None = Field(default=None, gt=0.0)
    # Formula units per cell, declared by the caller (WP-1340), read by QPA's
    # per-formula-unit mole fraction, the molar mass it reports, and a written
    # CIF's Z, formula and formula weight (#1600).  QPA
    # finds Z itself wherever the occupancy-weighted counts reduce to integers;
    # a solid solution such as La0.6Sr0.4FeO3 (Z = 4, counts La 2.4, Sr 1.6)
    # never does, and its formula unit is a choice the occupancies cannot
    # express, so it is yours to state.  None (the default): QPA's own answer.
    # Not a Parameter: it never enters the least-squares fit.
    formula_units: int | None = Field(default=None, ge=1)
    # Commensurate propagation vector k, in fractional coordinates of the
    # *conventional* reciprocal cell — the basis a CIF, a Bilbao page and
    # ``_parent_propagation_vector`` all speak.  Declaring one adds satellite
    # reflections at Q = H ± k to the phase's frozen reflection list
    # (``crystallography/satellites.py``): Le Bail and Pawley extract intensity
    # on them and a Rietveld stage contributes exactly zero there, so a user
    # with unindexed low-angle intensity in a neutron pattern can test the
    # magnetic hypothesis **without stating a single moment** (WP-1326).
    #
    # Stored as three rational *strings* (``"0"``, ``"1/2"``, ``"1/3"``), not
    # floats, and that is the point: k is exact, the ± k equivalence test and
    # the satellite enumeration are integer arithmetic, and a float would put a
    # tolerance where none belongs.  Any spelling a caller finds natural — an
    # int, a ``Fraction``, ``"1/2"``, or a float that *is* a small rational —
    # arrives through the validator below and is stored canonically, so a JSON
    # round-trip is bit-identical.  ``None`` (the default) is exactly off: a
    # phase declaring none compiles to the reflection list it always did.
    propagation_vector: tuple[str, str, str] | None = None
    # The phase's incommensurate modulation vector (WP-2420), profile only: a
    # declared line, the components of q on it, and the satellite orders that are
    # reflection rows (``schemas.modulation``).
    # **Beside** ``propagation_vector``, never in its place: that field keeps
    # its commensurate, non-refinable meaning, and the two together are
    # refused (``MODULATION_WITH_PROPAGATION_VECTOR``).  ``None``, the
    # default, is exactly off.
    modulation: Modulation | None = None
    # The phase's magnetic space group, as the magCIF operator and centring
    # loops (WP-1327).  ``None`` — the default — is exactly off, and it is the
    # only state in which an atom of this phase may carry no ``moment``:
    # declaring one is what gives a moment an allowed subspace to refine in
    # and an orbit to be propagated over.  Refused beside
    # ``propagation_vector`` (:data:`MOMENT_MODEL_FIELDS`): a commensurate
    # magnetic structure is described *either* by k on the nuclear cell with
    # no moments, *or* by a magnetic space group with moments in the magnetic
    # supercell (``crystallography.magnetic.supercell.magnetic_supercell``),
    # and both at once is the same physics stated twice.
    #
    # A UNI/BNS/OG number is accepted here in place of the block and resolved
    # through spglib (issue #257 A4); what is stored is always the operator
    # list, because that is the object the refinement uses and the symbol is
    # metadata.
    magnetic_symmetry: MagneticSymmetry | None = None
    # Soft observational restraints (bond lengths, bond angles, value targets).
    # Empty default ⇒ exactly off: a phase declaring none is bit-identical to
    # one without the field.  Each contributes a √weight·(computed − target)/σ
    # residual row (model/restraints.py) kept in the covariance but excluded
    # from Rwp/Durbin-Watson/Bérar-Lelann.  Rietveld-mode only (Le Bail/Pawley
    # do not compute structural coordinates for a bond/angle to differentiate).
    restraints: list[Restraint] = Field(default_factory=list)
    # Rigid bodies over this phase's own atoms (WP-1805).  Empty default ⇒
    # exactly off: a phase declaring none builds the table it always built.
    rigid_bodies: list[RigidBody] = Field(default_factory=list)
    # What fixes the origin of a polar group (WP-1912, issue #727).  In
    # P 6₃ m c, P 4 m m, Cc or P 1 the whole structure can shift along the
    # polar axis without changing any intensity
    # (``crystallography.wyckoff.floating_origin_basis``), so a fit that frees
    # every coordinate along it has a flat direction.  ``"hold"`` makes the
    # parameter table hold, per such direction, the first atom DOF a shift
    # along it moves (``ParameterTable`` does it, so
    # every fit, series pattern and joint pattern builds the same hold), and
    # skips a direction the caller's own ties or holds already fix.
    # ``Refinement.unhold`` on that DOF sets this back to ``None``.
    # ``"centroid"`` holds nothing: each stage whose free set can slide the
    # phase gets one restraint row per such direction on a weighted centroid
    # of every site, Flack & Schwarzenbach (1988) (``model.origin``, written
    # by the stage runner), so every coordinate keeps an esd; a direction only
    # one site can move along is held as ``"hold"`` holds it.  ``None`` (the
    # default) is exactly off: the table every earlier version built.
    floating_origin: Literal["hold", "centroid"] | None = None
    # The child stated as its parent plus symmetry-adapted displacive mode
    # amplitudes (WP-1419, #286).  ``None`` (the default) is exactly off: a
    # phase declaring none builds the table it always built.  When set, every
    # atom a mode moves has its x, y, z derived from the record's base and the
    # absolute amplitudes, which are what refine.
    distortion_modes: DistortionModes | None = None
    # Peak equations (WP-2107): a term on each reflection's Lorentzian or
    # Gaussian width or its position, or a factor on its intensity, written in
    # the reflection's hkl and angle.  At most one per target; coefficients are
    # entries at ``phases.<i>.peak_equations.<j>.<name>``, freed only by a
    # stage the caller writes (no preset's glob reaches the path).  Empty is
    # exactly off: a phase declaring none builds the model it always built.
    peak_equations: list[PeakEquation] = Field(default_factory=list)
    # Tables of one variable the phase's peak equations call by name
    # (WP-2155), as in ``G(two_theta)``; fixed data, never a parameter.
    # Empty is exactly off.
    tables: dict[str, Table1D] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _peak_equations_fit_the_phase(self) -> "Phase":
        check_level(self.peak_equations, "phase", type(self).model_fields)
        check_tables(self.peak_equations, self.tables, "phase")
        return self

    @model_validator(mode="after")
    def _modes_cover_the_atoms(self) -> "Phase":
        """One base position and one vector per atom; no atom with two writers.

        A rigid body's atom is placed by its body (``RIGID_BODY_SHARED_ATOM``'s
        rule): a mode moving it too would be a second writer of one coordinate.
        """
        modes = self.distortion_modes
        if modes is None:
            return self
        if len(modes.base) != len(self.atoms):
            raise ValueError(
                f"phase {self.name!r}: distortion_modes has {len(modes.base)} base "
                f"positions for {len(self.atoms)} atoms; one per atom, in order")
        owned = {label for body in self.rigid_bodies for label in body.atoms}
        for j, atom in enumerate(self.atoms):
            if atom.label in owned and any(any(v != 0.0 for v in m.vectors[j])
                                           for m in modes.modes):
                raise ValueError(
                    f"phase {self.name!r}: atom {atom.label!r} is placed by a rigid "
                    "body and moved by a distortion mode; one writer per coordinate")
        return self
    # The cell as the parent's carried through (P, p) plus the Γ strains this
    # phase's group allows (WP-1419; :class:`ParentCell`).  ``None`` (the
    # default) is exactly off: the cell refines as its own six parameters under
    # ``cell_constraints``, as every earlier version built it.
    parent_cell: ParentCell | None = None

    @model_validator(mode="after")
    def _one_parent_in_both_records(self) -> "Phase":
        """``distortion_modes`` and ``parent_cell`` state one parent and one (P, p).

        The two records are two statements of one fact (the parent group and
        the parent → child transform), so they must agree, or the cell and
        the modes would describe different children (WP-1419).
        """
        reason = _parent_records_disagree(self.distortion_modes, self.parent_cell)
        if reason is not None:
            raise ValueError(f"phase {self.name!r}: {reason}")
        return self

    @model_validator(mode="after")
    def _labels_are_unique(self, info: ValidationInfo) -> "Phase":
        """Every atom of a phase has its own label (WP-2140; Yue's ruling, 2026-11-09).

        A rigid body, a series trajectory and the matching that carries holds,
        ties and restraints through an edit (``twins.atom_moves``) each find an
        atom by its label.  A label used twice names two atoms with one key,
        and each lookup then picks one of them without saying which.  A label
        that cannot be a path segment is refused too
        (:func:`label_segment_fault`; Yue's ruling, 2026-12-02).  A stored
        document opens anyway (:data:`~rietx.schemas.common.STORED_DOCUMENT`),
        since a history written before this rule may hold one;
        ``RefinementTree.load`` says so as ``HISTORY_ATOM_REFERENCES_KEPT``.
        """
        if not reading_stored_document(info):
            self._refuse_repeated_labels()
        return self

    def _refuse_repeated_labels(self) -> None:
        """Refuse a label used twice, or one that cannot be a path segment.

        The second rule (:func:`label_segment_fault`) is the first's sibling:
        a reference names an atom by its label, so the label must be a key a
        dot-path and a plan glob can spell (WP-2140).
        """
        twice = repeated_labels(a.label for a in self.atoms)
        if twice:
            raise ValueError(
                f"phase {self.name!r} uses the atom label(s) {twice} more than "
                "once. Restraints, rigid bodies, a series and an edit find an "
                "atom by its label, so give every atom of a phase its own label "
                "(for example O1 and O2)")
        faults = [f"{a.label!r} {fault}" for a in self.atoms
                  if (fault := label_segment_fault(a.label)) is not None]
        if faults:
            raise ValueError(
                f"phase {self.name!r}: the atom label {'; '.join(faults)}. An "
                "atom label is a segment of a parameter path, so it holds only "
                "ASCII letters, digits and '_', and at least one of them is not "
                "a digit; rename the atom (for example O1, O1a or O1_2)")

    @model_validator(mode="after")
    def _bodies_name_their_atoms(self) -> "Phase":
        """Every body atom exists once in this phase and in one body only.

        An atom in two bodies would have two writers (``RIGID_BODY_SHARED_ATOM``):
        a joint between bodies is a restraint across them, never a shared atom.
        """
        if not self.rigid_bodies:
            return self
        labels = [a.label for a in self.atoms]
        owner: dict[str, str] = {}
        names = [b.name for b in self.rigid_bodies]
        if len(names) != len(set(names)):
            raise ValueError(f"phase {self.name!r}: two rigid bodies share a name")
        for body in self.rigid_bodies:
            for label in body.atoms:
                n = labels.count(label)
                if n != 1:
                    raise ValueError(
                        f"rigid body {body.name!r} names atom {label!r}, which "
                        f"phase {self.name!r} has {n} times; a body atom must "
                        "be one labelled atom")
                if label in owner:
                    raise ValueError(
                        f"RIGID_BODY_SHARED_ATOM: atom {label!r} is in rigid "
                        f"bodies {owner[label]!r} and {body.name!r}; join two "
                        "bodies by a restraint across them instead")
                owner[label] = body.name
        return self

    @field_validator("extinction", mode="before")
    @classmethod
    def _declare_extinction(cls, value):
        """A number declares extinction at that value, bounded at its floor of 0.

        ``phase.extinction = 0.0`` is the declaration a user writes, so it
        must not need the unit and the bound spelled out.  A ``Parameter`` or
        a dict that leaves ``min``, ``max`` or ``unit`` unset inherits them
        from ``_declared_optional`` in
        :class:`~rietx.schemas.common._InheritsDeclaredDefaults`, on
        construction and on assignment alike (issue #204, WP-2088).
        """
        if isinstance(value, bool):
            raise ValueError("extinction takes a number (µm²) or a Parameter; "
                             "declare it with phase.extinction = 0.0")
        if isinstance(value, numbers.Real):
            return _declared_extinction().model_copy(update={"value": float(value)})
        return value

    @field_validator("symmetry_operations", mode="before")
    @classmethod
    def _canonical_operations(cls, value):
        """Normalise the operation list to gemmi's own triplet spelling.

        ``"-X+1/2, Y, Z+1/4"`` and ``"-x+1/2,y,z+1/4"`` are the same operation
        and must store as the same string, or two callers who wrote the same
        group differently store different documents and a JSON round trip is
        not bit-identical.  Duplicates are dropped (a list built by composing
        generators repeats the identity) and the caller's order is kept, for
        the reason the field comment gives.  Whether the list is a *group* —
        and whether it agrees with the symbol — needs the symbol and is
        checked in :meth:`_operations_are_a_group` below.
        """
        if value is None:
            return None
        import gemmi

        if isinstance(value, str):
            raise ValueError(
                f"symmetry_operations must be a list of 'x,y,z' triplets, not "
                f"the single string {value!r}")
        out: list[str] = []
        for entry in value:
            try:
                op = gemmi.Op(str(entry).strip())
                # **The translation is wrapped into [0,1).**  ``x+3/2,y,z`` and
                # ``x+1/2,y,z`` are the same operation and must store as the
                # same string; gemmi's ``triplet()`` prints what it was given.
                # gemmi's own tabulated operations already lie in the window,
                # so this touches nothing when the list came from a symbol —
                # which is what keeps the bit-identity property.
                op.tran = [int(v) % op.DEN for v in op.tran]
                triplet = op.triplet()
            except (RuntimeError, ValueError) as exc:
                raise ValueError(
                    f"symmetry_operations: {entry!r} is not an 'x,y,z'-style "
                    f"symmetry operation ({exc}). One operation per entry, as "
                    f"in 'x,y,z' or '-x+1/2,y,z+1/4'") from exc
            if triplet not in out:
                out.append(triplet)
        if not out:
            raise ValueError(
                "symmetry_operations is an empty list. A group has at least "
                "the identity in it; leave the field None to resolve the "
                "operations from space_group instead")
        return out

    @model_validator(mode="after")
    def _operations_are_a_group(self) -> "Phase":
        """Refuse a list that is not a group, and one that fights its symbol.

        Three refusals, and each of them is a fit that would otherwise run and
        be wrong:

        1. **Not a group** — a list missing the identity, or not closed under
           composition, has no orbits worth the name: the structure-factor sum
           would run over a partial orbit and every |F|² would be wrong by a
           factor nobody could see. Checked by composing every pair and asking
           whether the product is in the list, modulo a lattice translation.
        2. **A plain symbol that does not generate the list.** The phase then
           states its symmetry twice and the two statements disagree; which of
           them the absences and the site multiplicities should come from is
           not this schema's call. Bracket the label to say the symbol is only
           the closest type (:func:`~rietx.crystallography.symmetry.unnamed_label`).
        3. **A bracketed label with no list.** The bracket *is* the claim that
           the symbol does not name the group, so without the list there is
           nothing left to be the group.
        """
        from ..crystallography.symmetry import split_group_label

        bracket = split_group_label(self.space_group)
        if self.symmetry_operations is None:
            if bracket is not None:
                raise ValueError(
                    f"phase {self.name!r} names space group "
                    f"{self.space_group!r}, whose bracketed form says no "
                    f"Hermann-Mauguin symbol generates this group in this "
                    f"cell — and declares no symmetry_operations, so nothing "
                    f"is left to be the group. State the operation list, or "
                    f"drop the bracket and name a symbol that does generate "
                    f"the symmetry")
            return self
        refusal = _operation_list_refusal(
            tuple(self.symmetry_operations),
            None if bracket is not None else self.space_group)
        if refusal is not None:
            raise ValueError(f"phase {self.name!r}{refusal}")
        return self

    @field_validator("propagation_vector", mode="before")
    @classmethod
    def _canonical_k(cls, value):
        """Normalise any accepted spelling of k to three rational strings.

        Validation of what the *vector* means — commensurate, and not a
        reciprocal-lattice vector of this phase's symmetry — needs the space
        group and therefore happens in :meth:`_k_is_usable` below.  This step
        only fixes the storage: ``Fraction``s, ints, ``"1/2"`` strings and
        floats that are exactly a small rational all become the same three
        strings, so two callers who spelled the same vector differently store
        the same document.
        """
        if value is None:
            return None
        from ..crystallography.satellites import as_propagation_vector

        return tuple(str(c) for c in as_propagation_vector(value))

    @model_validator(mode="after")
    def _k_is_usable(self) -> "Phase":
        """Refuse a k this phase's symmetry cannot carry, and a moment model.

        Two refusals, and neither can be made by the field validator above.
        **k = 0** — a k that is a reciprocal-lattice vector of *this* group,
        which is a centring-aware test — would put every satellite on a
        nuclear line and duplicate the reflection list exactly; the message
        (``crystallography.satellites.check_propagation_vector``) says what to
        do instead.  And a **moment model declared beside k**: the two
        descriptions of a commensurate magnetic structure — a propagation
        vector on the nuclear cell, and a magnetic space group with moments —
        must not both be declared on one phase, because they say the same
        thing twice and nothing reconciles them
        (:func:`refuse_moment_model_with_k`).
        """
        if self.propagation_vector is None:
            return self
        from ..crystallography.satellites import check_propagation_vector

        try:
            check_propagation_vector(self.space_group, self.propagation_vector)
        except ValueError as exc:
            raise ValueError(f"phase {self.name!r}: {exc}") from exc
        refuse_moment_model_with_k(
            self.name, [f for f in MOMENT_MODEL_FIELDS
                        if getattr(self, f, None) is not None])
        return self

    @model_validator(mode="after")
    def _modulation_is_usable(self, info: ValidationInfo) -> "Phase":
        """A modulation beside k or a moment model is refused
        (:func:`~rietx.schemas.modulation.check_phase_modulation`)."""
        check_phase_modulation(self, stored=reading_stored_document(info))
        return self

    @model_validator(mode="after")
    def _moments_are_stateable(self, info: ValidationInfo) -> "Phase":
        """Refuse a moment the stated magnetic symmetry cannot carry.

        Five refusals, all of them arithmetic on what this object already
        holds — no cell, no wavelength, no data — which is why they are here
        and not at compile (the opposite of ``Atom.species``, whose answer
        needs a scattering table).

        1. A moment with no ``magnetic_symmetry``: there is no allowed
           subspace to refine in and no orbit to propagate over.
        2. A moment **outside** the site's allowed subspace.  The subspace is
           ∩ ker(ε·det(R)·R − I) over the site's magnetic stabiliser
           (``crystallography.magnetic.operators.allowed_moment_basis``), and
           the test is :func:`~rietx.crystallography.magnetic.operators.in_span`
           — a *span* test, never a dimension count, because the transposed
           action is a group too and gives the same dimension in every crystal
           system (measured: R and Rᵀ differ only inside space groups
           149-194).
        3. A moment on an **anisotropic** site.  The magnetic orbit sum needs
           the per-image Debye-Waller factor at each Laue-orbit member, which
           is a shape this rung does not build; refused by name rather than
           quietly evaluated with the isotropic factor.
        4. A moment **free at exactly zero**.  |F_m|² ∝ m², so the Jacobian
           column vanishes there and the parameter is dead — the same trap
           :meth:`StephensStrain` refuses for the all-zero S block, and the
           same fix: start from a physical estimate.
        5. An ``ion`` the form-factor table does not carry, a bare element
           (``"Fe"``), or a 4f/5f ion with no ``g``.  A stored document opens
           with a bare ion anyway (:data:`~rietx.schemas.common.STORED_DOCUMENT`):
           1.14.0 read ``"Fe"`` as the commonest ICSD ion and saved it as
           written, and an old file always opens.  No ion is picked for it:
           ``RefinementTree.load`` names each such site as
           ``HISTORY_MOMENT_ION_UNSTATED``, and :meth:`_refuse_unstated_moment_ions`
           refuses the next fit, and every other ``Refinement.edit``, until the ion is stated.
        """
        moments = [(j, a) for j, a in enumerate(self.atoms) if a.moment is not None]
        if not moments:
            return self
        if self.magnetic_symmetry is None:
            labels = ", ".join(repr(a.label) for _, a in moments)
            raise ValueError(
                f"phase {self.name!r}: {labels} carr{'ies' if len(moments) == 1 else 'y'} "
                f"a moment but the phase declares no magnetic_symmetry. A "
                f"moment is only meaningful under a magnetic space group: it "
                f"is the operator list that says which directions the site "
                f"allows and how the moment propagates over the orbit. State "
                f"it as the magCIF operator loop, or as a UNI/BNS/OG number")
        from ..crystallography.magnetic.form_factor import is_stored_bare, j0, resolve_g
        from ..crystallography.magnetic.operators import in_span

        group = self.magnetic_symmetry.group()
        for j, atom in moments:
            where = f"phase {self.name!r} atom {j} ({atom.label!r})"
            if atom.aniso is not None:
                raise ValueError(
                    f"{where} carries both an anisotropic displacement block "
                    f"and a moment. The magnetic orbit sum would need the "
                    f"per-image U^ij at every Laue-orbit member, which this "
                    f"version does not build; refine the site with biso while "
                    f"a moment is on it")
            m = atom.moment.values()
            xyz = (atom.x.value, atom.y.value, atom.z.value)
            basis = group.allowed_moment_basis(xyz)
            if not in_span(basis, m):
                allowed = ("no moment at all — the site symmetry forbids one"
                           if len(basis) == 0 else
                           f"only {[list(map(int, r)) for r in basis]} "
                           f"(crystal-axis directions)")
                raise ValueError(
                    f"{where}: the moment {list(m)} μ_B is not compatible with "
                    f"the magnetic symmetry, which allows {allowed} on this "
                    f"site. A moment outside the allowed subspace is not a "
                    f"starting guess to be symmetrised: it says the structure "
                    f"and the group disagree")
            if atom.moment.vary and not any(m):
                raise ValueError(
                    f"{where}: the moment is free and exactly zero. |F_m|² is "
                    f"proportional to m², so its Jacobian column vanishes at "
                    f"the origin and the parameter cannot move — seed a "
                    f"physical estimate (1-5 μ_B for a 3d ion) instead")
            if is_stored_bare(atom.moment.ion) and reading_stored_document(info):
                continue
            try:
                # existence only; j0 searches both stored forms.  A bare
                # label is refused here, naming the ions to state (the
                # 2026-12-20 ruling, reversing #1806)
                j0(atom.moment.ion, 0.0)
            except (KeyError, ValueError) as exc:
                # pydantic wraps a ValueError into its own report and lets a
                # KeyError through raw, which would reach a caller as an
                # unhandled exception with no path in it
                hint = (" Set it in `Atom.moment.ion` (not `Atom.species`)."
                        if is_stored_bare(atom.moment.ion) else "")
                raise ValueError(f"{where}: {exc.args[0]}{hint}") from exc
            try:
                resolve_g(atom.moment.ion, atom.moment.g)
            except ValueError as exc:
                raise ValueError(f"{where}: {exc}") from exc
        return self

    @model_validator(mode="after")
    def _nonempty(self) -> "Phase":
        if not self.atoms:
            raise ValueError(
                f"phase {self.name!r} has no atoms. For a Pawley or Le Bail fit "
                "of a cell with no structure, "
                "rietx.schemas.structure.lebail_scaffold(space_group, (a, b, c, "
                "alpha, beta, gamma)) builds the Structure: it holds one "
                "placeholder atom, which those fits keep fixed")
        return self

    @model_validator(mode="after")
    def _extracted_has_its_table(self) -> "Phase":
        has = self.extracted_intensities is not None
        if self.intensities == "extracted" and not has:
            raise ValueError(
                f"phase {self.name!r} declares intensities='extracted' with no "
                "extracted_intensities table.  The table comes from a fit: fit "
                "the phase with intensities='pawley', then call "
                "Refinement.extracted_phase(name); to extract intensities in "
                "this fit, use intensities='pawley'")
        if has and self.intensities != "extracted":
            raise ValueError(
                f"phase {self.name!r} carries extracted_intensities but declares "
                f"intensities={self.intensities!r}, which would not read them.  "
                "Set intensities='extracted' to hold them, or drop the table")
        if self.intensities == "extracted" and self.extinction is not None \
                and (self.extinction.value != 0.0 or self.extinction.vary):
            raise ValueError(
                f"phase {self.name!r} holds extracted intensities, which already "
                "carry the extinction of the specimen they came from; set "
                "extinction=None")
        return self

    @model_validator(mode="after")
    def _one_strain_model(self) -> "Phase":
        if self.microstrain is not None and self.lor_strain.vary:
            raise ValueError(
                f"phase {self.name!r} has a Stephens microstrain block, whose "
                "isotropic direction is the same residual column as "
                "lor_strain; refining both is exactly degenerate.  Set "
                "lor_strain.vary=False and refine the S_HKL patterns instead")
        return self

    @model_validator(mode="after")
    def _one_orientation_model(self) -> "Phase":
        # GSAS-II's ``Pref.Ori.`` holds one kind for the same reason (WP-1960 D5).
        if self.preferred_orientation is not None and self.texture is not None:
            raise ValueError(
                f"phase {self.name!r} declares both preferred_orientation and "
                "texture, two models of one effect. Keep March-Dollase for a "
                "single fibre axis, or the spherical-harmonics texture for "
                "anything else")
        return self

    @model_validator(mode="after")
    def _magnetic_width_needs_a_moment(self) -> "Phase":
        """A magnetic broadening term on a phase with no magnetic component.

        WP-1343.  The two widths multiply the magnetic part of the intensity
        and nothing else, so on a phase that declares no ``magnetic_symmetry``
        there is no component for them to broaden and any value they carry is
        a number that reaches no residual row.  Refused by name here rather
        than ignored in the forward model, which is the WP-1076 rule: a
        declared field nothing writes fails no test.

        Only a **non-zero** value is refused — zero is the off state and every
        phase in the package carries it by default — or ``vary=True``, which
        asks for a column no table would build: ``ParameterTable`` registers
        the two paths only for a phase with a moment block.
        """
        if self.magnetic_symmetry is not None:
            return self
        for name in ("magnetic_lor_size", "magnetic_lor_strain"):
            p = getattr(self, name)
            if p.value != 0.0 or p.vary:
                raise ValueError(
                    f"phase {self.name!r} sets {name} = {p.value:g}"
                    f"{' (vary=True)' if p.vary else ''} but declares no "
                    f"magnetic_symmetry. That term broadens the **magnetic** "
                    f"component of the intensity and nothing else, so with no "
                    f"magnetic structure there is no component for it to "
                    f"broaden and the number would reach no residual row. "
                    f"Declare the magnetic space group and a moment, or leave "
                    f"{name} at its zero default (which is exactly off)")
        return self

    #: the atoms :meth:`_restraints_in_todays_form` renamed, for the reader's report
    _labels_from_indices: tuple[tuple[int, str, str], ...] = PrivateAttr(default=())
    #: the images a stored document held as numbers, by restraint, for the
    #: reader that sees the steps before this one (``RefinementTree.load``)
    _images_from_numbers: dict[int, list[_OldImage]] = PrivateAttr(default_factory=dict)

    @model_validator(mode="wrap")
    @classmethod
    def _restraints_in_todays_form(cls, data: Any, handler, info: ValidationInfo) -> "Phase":
        """Read stored restraints onto labels (WP-2140) and symmetry codes (WP-2435).

        A structure read alone opens where a number fits two images or a shift has
        no operation: it takes the image an earlier release fitted and warns,
        naming the restraint (settled by Claude, at Yue's word on 2026-12-31).

        Not in an edit candidate
        (:data:`~rietx.schemas.common.EDIT_CANDIDATE`): a page left open across
        the change sends numbers that count the atom list it is editing away
        from, so there a number is refused.
        """
        renames: list[tuple[int, str, str]] = []
        images: dict[int, list[_OldImage]] = {}
        if not validating_edit_candidate(info):
            stored = reading_stored_document(info)
            data, renames = _restraints_named_by_index(data, stored=stored)
            data, images = _restraints_without_old_images(data)
        out = handler(data)
        if renames:
            out._labels_from_indices = tuple(renames)
        if images:
            from ..crystallography.stored_images import on_codes, open_line

            if stored:
                out._images_from_numbers = images
            chosen = {}
            for k, row in images.items():
                out.restraints[k], left = on_codes(out, k, row, stored=stored)
                if left:
                    chosen[k] = left
            if not stored:
                out._check_restraint_atoms()
            if chosen:
                from ..crystallography.structure_factor import phase_orbit_split

                try:
                    sites = SimpleNamespace(ops=phase_orbit_split(out))
                except (ValueError, RuntimeError):  # a group that resolves to none
                    sites = None
                lines = "".join(f"\n- {open_line(out, k, left, sites)}"
                                for k, left in chosen.items())
                warnings.warn(
                    f"phase {out.name!r}: the file does not say which symmetry copy of an "
                    "atom each restraint below means, so each is read as shown and its value "
                    "with either copy is given. Check each one, set the other code where that "
                    f"copy was meant, and save the structure again to keep the choice.{lines}",
                    UserWarning, stacklevel=4)
        return out

    def _with_labels(self, labels: Sequence[str]) -> "Phase":
        """This phase with its atoms' labels replaced, and each restraint and
        rigid body on the atoms it named.  Unvalidated, as a stored document's
        reader needs (WP-2140)."""
        was = [a.label for a in self.atoms]
        once = {old: new for old, new in zip(was, labels, strict=True)
                if old != new and was.count(old) == 1}

        def named(names):
            return type(names)(once.get(x, x) for x in names)

        bodies = [b.model_copy(update={
            "atoms": named(b.atoms), "riding": named(b.riding),
            "torsions": [t.model_copy(update={"axis": named(t.axis), "moves": named(t.moves)})
                         for t in b.torsions],
            "zmatrix": [z.model_copy(update={"atom": once.get(z.atom, z.atom)})
                        for z in b.zmatrix]}) for b in self.rigid_bodies]
        return self.model_copy(update={
            "atoms": [a if a.label == new else a.model_copy(update={"label": new})
                      for a, new in zip(self.atoms, labels, strict=True)],
            "restraints": [restraint_on(r, once) for r in self.restraints],
            "rigid_bodies": bodies})

    @model_validator(mode="after")
    def _valid_restraints(self, info: ValidationInfo) -> "Phase":
        if not (reading_stored_document(info) or validating_edit_candidate(info)):
            self._check_restraint_atoms()
        return self

    def _check_restraint_atoms(self) -> None:
        """Each atom label a restraint holds names one atom of this phase,
        and each symmetry code an operation its space group lists.

        Checked for every kind at construction, again at an edit
        (:meth:`_check_atom_references`; WP-2121, WP-2140) and where a stage
        compiles the rows.  A stored document
        opens anyway (:data:`~rietx.schemas.common.STORED_DOCUMENT`): until
        1.14 construction checked the bond, angle, planarity and torsion kinds
        alone, so a saved history may hold a tether or anti-bump restraint an
        edit accepted, and ``RefinementTree.load`` says so as
        ``HISTORY_ATOM_REFERENCES_KEPT``.  A saved image that no code states is
        said as ``HISTORY_RESTRAINT_IMAGE_UNSTATED`` (WP-2425, WP-2435).
        """
        if not self.restraints:
            return
        labels = [a.label for a in self.atoms]
        known, twice = set(labels), set(repeated_labels(labels))
        no_image: list[str] = []         # said together: one edit has to set them all
        for k, r in enumerate(self.restraints):
            for field, label in restraint_atoms(r):
                if label in known and label not in twice:
                    continue
                said = (f"phase {self.name!r}: restraint {k} "
                        f"({_RESTRAINT_KIND[type(r).__name__]}) names atom "
                        f"{label!r} as {field}")
                if label in twice:
                    raise ValueError(
                        f"{said}, a label {labels.count(label)} atoms of the phase "
                        f"hold; give each atom its own label")
                if _DIGITS_ONLY.fullmatch(label):
                    j = int(label)
                    hint = ("a restraint names an atom by its label, not by its "
                            "place in the list" + (
                                f"; atoms[{j}] is {labels[j]!r}" if j < len(labels)
                                else ""))
                else:
                    more = len(labels) - _LABELS_LISTED
                    hint = (did_you_mean(label, labels) or
                            f"its atoms are {', '.join(map(repr, labels[:_LABELS_LISTED]))}"
                            + (f" and {more} more" if more > 0 else ""))
                raise ValueError(f"{said}, which the phase does not have; {hint}")
            images = restraint_images(r)
            n_ops = _operations_listed(self) if images else None
            for field, entry, _, code in images:
                if n_ops is None:
                    continue
                try:
                    _symcode.read(code, n_ops)
                except ValueError as exc:
                    no_image.append(
                        f"restraint {k} ({_RESTRAINT_KIND[type(r).__name__]} on "
                        f"{', '.join(label for _, label in restraint_atoms(r))}), "
                        f"{field}{'' if entry is None else f'[{entry}]'}: {exc}")
        if no_image:
            raise ValueError(f"phase {self.name!r}: {'. And '.join(no_image)}")

    def _check_atom_references(self) -> None:
        """Re-run every check that a record naming this phase's atoms still names one.

        Restraints and rigid bodies name atoms by label, and a mode record
        holds one row per atom.  Each is checked when the phase is built or its
        ``atoms`` assigned, but not after an in-place change to the list
        (``del phase.atoms[j]``, a swap) or a ``model_copy``, which is how a
        caller builds the structure it hands to ``Refinement.edit`` (WP-2121).
        Raises ``ValueError`` naming the first record that no longer fits.
        """
        self._refuse_repeated_labels()
        self._check_restraint_atoms()
        self._bodies_name_their_atoms()
        self._modes_cover_the_atoms()


#: A path on a phase: its index.
_LINEAR_PHASE_PATH = re.compile(r"^phases\.(\d+)(?=\.|$)")


class Structure(Base):
    """The phases refined against one pattern.  The list may be empty.

    Attributes
    ----------
    phases
        The phases, in the order their paths count them (``phases.0``,
        ``phases.1``). Empty is allowed, for peak finding and indexing, but a
        refinement needs one.
    schema_version
        The version of the stored form this structure was written in. rietx fills it
        in.
    restraints
        Soft restraints that may join several phases: a weighted sum of parameters,
        or a formula. One inside a single phase goes in that phase's own
        ``restraints``.

    Notes
    -----
    A declared cell (``structure.phases[i].cell.a.value``, in Å) rather than
    a fitted one — read a phase's refined cell off the *result*'s
    ``parameters`` rows or ``Refinement.parameters()``, never here.

    **Zero phases is legal, and it is a state rather than an oversight**
    (WP-1207): a pattern whose phase is not yet known.  Peak picking, indexing
    and the instrument and background parameters all work over one, which is
    what makes it worth holding — the audience least served by this package was
    the person with a pattern and no CIF, and every route out of that state
    (Adopt a candidate, type a cell) needs a project to arrive *in*.

    What it is not is refinable.  A phase reaches the pattern only through
    ``scale × |F|² × profile``, so with no phase there is nothing but the
    background to fit, and a plan run over one converges on it and reports
    ``converged`` — measured at Rwp 0.9637 on a pattern with 36 clear peaks.
    So the refusal lives on the verb, in :class:`~rietx.refine.NoPhasesError`,
    and never here: a validator would refuse the *state* along with the fit and
    take peak picking and indexing with it.

    ``Phase._nonempty`` is untouched and unrelated — a phase that exists still
    needs an atom, which is what makes a Le Bail scaffold's dummy atom
    mandatory rather than a convenience.
    """

    phases: list[Phase]
    # Old index to new of every phase an edit keeps, renamed ones included.
    # ``Refinement.edit`` writes it on its own copy
    # (``crystallography.twins.state_renames``) and takes it off once the edit is
    # taken.  Private, as ``Phase._atoms_renamed`` is (WP-2429).
    _phases_matched: dict[int, int] | None = PrivateAttr(default=None)

    @field_serializer("phases", mode="wrap")
    def _dump_phases(self, phases, handler):
        """The phases as stored, warning where a standard's size is not yet on them."""
        if any(getattr(p, "_own_width", None) is not None for p in phases):
            from ..crystallography.standards import warn_unwritten_width

            warn_unwritten_width(phases)
        return handler(phases)

    #: The schema this model's refine settings were written under (WP-2341,
    #: D3).  A stored model without one, or older than
    #: :data:`~rietx.schemas.common.VARY_SETTING_SINCE`, has every ``vary``
    #: read as ``None`` (left to the plan): no earlier ``fit()`` read the flag.
    schema_version: str = SCHEMA_VERSION

    @model_validator(mode="before")
    @classmethod
    def _flags_before_the_setting(cls, data: Any) -> Any:
        """Read an unstamped or older model's flags as ``None`` (WP-2341, D3)."""
        return stamp_model(data)

    #: Soft restraints that may read several phases: a linear sum of parameters
    #: (WP-1942) or a formula (WP-1995).  A row inside one phase stays in that
    #: phase's ``restraints``.
    restraints: list[LinearRestraint | ExpressionRestraint] = Field(
        default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _restraint_paths_on_labels(cls, data: Any, info: ValidationInfo) -> Any:
        """Read a structure document's restraint paths that number an atom onto labels.

        A structure dumped before schema 0.64 holds ``phases.0.atoms.3.occ``
        beside the list that number counts, and no label is all digits, so the
        read needs no version, as :meth:`Phase._restraints_in_todays_form`'s does not
        (WP-2140).  A stored history is read as a whole by its own reader.
        """
        if (not isinstance(data, Mapping) or reading_stored_document(info)
                or validating_edit_candidate(info)):
            return data
        phases = data.get("phases")
        rows = [data.get("restraints"), *(p.get("restraints") for p in phases
                                          if isinstance(p, Mapping))
                ] if isinstance(phases, (list, tuple)) else []
        if not any(isinstance(row, Mapping) for some in rows for row in some or ()):
            return data
        from .migrate import AtomNumbering, respelled

        atoms = [p.get("atoms") if isinstance(p, Mapping) else getattr(p, "atoms", None)
                 for p in phases]
        if not all(isinstance(x, (list, tuple)) and all(
                isinstance(a.get("label") if isinstance(a, Mapping) else a.label, str)
                for a in x) for x in atoms):
            return data              # the atoms' own refusal says what is wrong
        text = AtomNumbering(atoms).text
        return {**data, "restraints": respelled(data.get("restraints") or [], text),
                "phases": [{**p, "restraints": respelled(p.get("restraints") or [], text)}
                           if isinstance(p, Mapping) else p for p in phases]}

    @model_validator(mode="after")
    def _rows_name_phases_it_has(self) -> "Structure":
        """Every phase a structure-level restraint names is one of ``phases``.

        A new kind, so construction checks it: no stored document predates
        it.  The atom half is :meth:`_check_atom_references`'s, run at an
        edit, for the reason :meth:`Phase._check_restraint_atoms` gives.
        """
        n = len(self.phases)
        for k, r in enumerate(self.restraints):
            for path in r._named_paths():
                m = _LINEAR_PHASE_PATH.match(path)
                if m is not None and int(m.group(1)) >= n:
                    raise ValueError(
                        f"{r._kind} restraint {k} names {path}, but the structure "
                        f"has {n} phase(s)")
        return self

    def _rows_name_atoms_it_has(self) -> None:
        """A structure-level restraint on an atom names an atom this structure has."""
        for k, r in enumerate(self.restraints):
            for path in r._named_paths():
                if (_atom_paths.split(path) is not None
                        and _atom_paths.locate(path, self.phases) is None):
                    raise ValueError(
                        f"{r._kind} restraint {k} references {path}, but the "
                        f"structure has no such atom")

    @model_validator(mode="after")
    def _value_restraints_valid(self, info: ValidationInfo) -> "Structure":
        if not (reading_stored_document(info) or validating_edit_candidate(info)):
            self._value_restraints_name_atoms_it_has()
        return self

    def _value_restraints_name_atoms_it_has(self) -> None:
        """A ``ValueRestraint`` path on an atom names a phase and an atom this structure has.

        The path is a whole-model dot-path, so only the structure can check it;
        a path on an atom it lacks failed only at the next fit (WP-2121).  Run
        at construction and by :meth:`_check_atom_references`, and skipped in a
        stored document for the reason :meth:`Phase._check_restraint_atoms`
        gives (WP-2140).
        """
        for phase in self.phases:
            for r in phase.restraints:
                if (isinstance(r, ValueRestraint)
                        and _atom_paths.split(r.path) is not None
                        and _atom_paths.locate(r.path, self.phases) is None):
                    raise ValueError(
                        f"phase {phase.name!r} restraint references {r.path}, but "
                        f"the structure has no such atom")

    def _unstated_moment_ions(self) -> list[tuple[int, int, str, str]]:
        """``(phase, atom, label, ion)`` for every moment whose ion is a bare element.

        A bare ``"Fe"`` states no oxidation state, and a new ``Moment`` refuses
        it (the 2026-12-20 ruling, reversing the most-common-ion reading of
        1.14.0).  A stored document written by 1.14.0 can hold one: it opens
        (:data:`~rietx.schemas.common.STORED_DOCUMENT`) and this lists it.
        """
        from ..crystallography.magnetic.form_factor import is_stored_bare

        return [(ip, j, a.label, a.moment.ion)
                for ip, phase in enumerate(self.phases)
                for j, a in enumerate(phase.atoms)
                if a.moment is not None and is_stored_bare(a.moment.ion)]

    def _refuse_unstated_moment_ions(self) -> None:
        """Raise ``ValueError`` naming each moment site whose ion is a bare element.

        Run before a fit or an edit takes the structure, so a stored 1.14.0
        project that opened with a bare ion is refused where its moment would
        be computed, and the refusal says which site and what states the ion.
        No ion is picked for the caller.
        """
        from ..crystallography.magnetic.form_factor import bare_label_error

        sites = self._unstated_moment_ions()
        if not sites:
            return
        lines = []
        for ip, j, label, ion in sites:
            offered = bare_label_error(ion).args[0].rstrip(".")
            lines.append(f"phases[{ip}].atoms[{j}] ({label!r}): {offered}")
        raise ValueError(
            f"{len(sites)} moment site{'s' if len(sites) != 1 else ''} state"
            f"{'' if len(sites) != 1 else 's'} the ion as a bare element, which "
            "this release refuses (a project saved by 1.14.0 can hold one). "
            + "; ".join(lines) + ". State it in `Atom.moment.ion` of the "
            "structure: on a Refinement, set it on a copy and apply that with "
            "`Refinement.edit(structure=copy)`; on a call that takes a structure "
            "(a series or a joint fit), pass the corrected copy")

    def _check_atom_references(self) -> None:
        """:meth:`Phase._check_atom_references` on every phase, then the value paths.

        For a structure changed in place or built by ``model_copy``, which runs
        no validator (WP-2121).
        """
        for phase in self.phases:
            phase._check_atom_references()
        self._value_restraints_name_atoms_it_has()
        self._rows_name_atoms_it_has()
        self._rows_name_phases_it_has()

    @classmethod
    def from_cif(cls, path: str | os.PathLike[str], *, phase_name: str | None = None,
                 aniso: bool = False,
                 moment_ions: dict[str, str] | None = None,
                 moment_g: dict[str, float] | None = None,
                 nuclear_group: Literal["auto", "parent", "file"] = "auto",
                 diagnostics: list | None = None,
                 ) -> "Structure":
        """Read a CIF, or a **magCIF**, into a :class:`Structure`.

        Parameters
        ----------
        path
            The CIF or magCIF file. One with several data blocks is refused, unless all but
            one of them are empty.
        phase_name
            The name of the phase. ``None`` takes the name the file gives it: its
            ``_pd_phase_name``, else ``_chemical_name_mineral``, ``_common`` or
            ``_systematic``, else the name of its data block, else ``"phase_1"``.
        aniso
            ``True`` keeps the anisotropic displacement parameters of each site that has
            them, as ``Atom.aniso``. ``False`` reads every site as isotropic.
        moment_ions
            For a magCIF, the ion whose magnetic form factor each moment scatters with,
            by site label: ``{"Mn1": "Mn3+"}``. A site left out takes the ion the file
            states, and is refused where the file states only an element. A label with
            no moment in the file raises.
        moment_g
            For a magCIF, the Landé g factor by site label, which a moment on a
            lanthanide or actinide ion needs. A label with no moment in the file raises.
        nuclear_group
            For a magCIF, the space group the atom positions refine under. ``"auto"``
            takes the highest tabulated group that the file's atoms satisfy,
            ``"parent"`` the parent group the file names, and ``"file"`` the file's own.
            ``"parent"`` raises where that group cannot carry the atoms. A file with no
            magnetic structure ignores this.
        diagnostics
            A list that collects what the reader changed or assumed. ``None`` drops
            those notes.

        Notes
        -----
        ``moment_ions`` and ``moment_g`` state the two quantities the magnetic
        dictionary has no item for.  Every argument is forwarded, not
        interpreted: see ``crystallography.cif.structure_from_cif`` for the
        whole of the read and for the two magnetic constructs it refuses by
        name (WP-1328).
        """
        from ..crystallography.cif import structure_from_cif

        return structure_from_cif(path, phase_name=phase_name, aniso=aniso,
                                  moment_ions=moment_ions, moment_g=moment_g,
                                  nuclear_group=nuclear_group,
                                  diagnostics=diagnostics)

    @classmethod
    def from_standard(cls, name: str, *, own_width: bool = True) -> "Structure":
        """A certified standard as a one-phase structure, its cell fixed.

        Parameters
        ----------
        name
            The certificate's own name, such as ``"SRM 640c"`` (silicon) or
            ``"SRM 660c"`` (LaB6); ``capabilities().standards`` lists them. A name
            the library lacks is refused, and so is ``"SRM 674b"``, a set of four
            powders: name one, ``"SRM 674b CeO2"``.
        own_width
            ``True`` fixes the crystallite size and strain the certificate
            states, where it states them; SRM 674b's are not applied. ``False``
            leaves both at zero and to the plan.

        Notes
        -----
        ``capabilities().standards`` gives each certified cell, its uncertainty
        and the certificate read.

        Every length and angle is fixed at the certified value for 22.5 °C, so
        no plan refines it.  Nothing corrects it for the scan's temperature.

        The crystallite size and strain the certificate states are fixed too,
        so a calibration does not give the standard's own width to the
        instrument, and the result names them (``STANDARD_WIDTH_HELD``).
        ``lor_strain`` is set here.  ``lor_size`` depends on the wavelength and
        is set when the structure meets an instrument, in
        :class:`~rietx.Refinement` or :class:`~rietx.JointRefinement`; a copy
        dumped before then loses it, with a warning.  NIST gives both as
        information values, without an uncertainty for the size.
        SRM 640g and 676a are left at zero and to the plan like any other
        structure, since their certificates state neither, and so is SRM 674b: its certificate gives crystallite sizes that its
        own line list contradicts, so they are quoted in
        ``capabilities().standards`` and not applied.

        The displacement parameters start at the package's default and refine.
        For a standard of your own, build a :class:`Structure` and fix its cell.
        """
        from ..crystallography.standards import structure_from_standard

        return structure_from_standard(name, own_width=own_width)

    def to_cif(self, path: str | os.PathLike[str]) -> None:
        """Write each phase as a CIF block: the crystal, and nothing about the specimen.

        Cell, positions, occupancies, displacement parameters, and for a magnetic
        phase the moments and their group.  The phase scale and the
        sample-broadening, extinction and preferred-orientation fields
        (``lor_size``, ``magnetic_lor_strain``, ``extinction`` …) are not CIF
        items and are not written, so ``from_cif`` returns them at their defaults.

        A child with no moment (a displacive distortion) stated in its own group is
        written as a nuclear structure naming its parent, and reads back without
        its mode amplitudes.  A magnetic supercell phase
        that holds ``parent_cell`` because its group has no tabulated type in its
        axes is written, and ``from_cif`` refuses it.  ``model_dump_json`` is the
        export that keeps everything: the parent, k, the amplitudes and the
        specimen fields.
        """
        from ..crystallography.cif import structure_to_cif

        structure_to_cif(self, path)


def lebail_scaffold(space_group: str, cell: Sequence[float], *,
                    name: str = "phase") -> Structure:
    """A single-phase :class:`Structure` carrying a cell and no structure.

    ``cell`` is the six numbers in ``a, b, c, alpha, beta, gamma`` order.  The
    result is what a Le Bail (or Pawley) fit needs and nothing more: the lattice
    decides where the peaks are, and the intensities are extracted rather than
    computed.

    **The dummy atom is mandatory, not a convenience.**  ``Phase._nonempty``
    raises on an empty atom list, and there is no structure here to list — that
    is the whole point.  So the phase carries one atom that contributes nothing:
    ``_run_stage`` force-fixes every ``.atoms.`` path, ``.scale`` and
    ``.source.lines.`` in lebail/pawley mode, which is also what keeps the
    parameter surface (WP-1004) from offering it for editing — it is reported
    ``mode_fixed``, not ``locked``.

    Two callers, one shape (WP-1206): the indexing panel's Adopt button, through
    :func:`rietx.indexing.workflow.structure_from_candidate`, which resolves the
    symbol from the candidate first; and a project typed from a cell, where the
    symbol and the free cell parameters are the whole of what a person supplies.
    Neither validates the symbol here — a ``Phase`` never has — so a caller that
    wants a refusal against a *field* resolves it itself
    (``crystallography.symmetry.get_spacegroup``).
    """
    a, b, c, alpha, beta, gamma = (float(v) for v in cell)
    return Structure(phases=[Phase(
        name=name, space_group=space_group,
        cell=Cell(a=Parameter(value=a), b=Parameter(value=b),
                  c=Parameter(value=c),
                  alpha=Parameter(value=alpha), beta=Parameter(value=beta),
                  gamma=Parameter(value=gamma)),
        atoms=[Atom(label=SCAFFOLD_LABEL, species=DUMMY_SPECIES,
                    x=Parameter(value=0.0), y=Parameter(value=0.0),
                    z=Parameter(value=0.0))])])


def is_scaffold_phase(phase: Phase) -> bool:
    """Whether ``phase`` holds :func:`lebail_scaffold`'s placeholder and no atoms
    of its own (WP-2393).

    The placeholder is one atom with the scaffold's label and species, at the
    origin.  A one-carbon phase under any other label is a structure.
    """
    if len(phase.atoms) != 1:
        return False
    atom = phase.atoms[0]
    return (atom.label == SCAFFOLD_LABEL and atom.species == DUMMY_SPECIES
            and atom.x.value == atom.y.value == atom.z.value == 0.0)


def needs_atoms(phase: Phase) -> bool:
    """Whether intensities calculated from ``phase``'s structure would be the
    placeholder's.  A phase holding extracted intensities carries the same
    placeholder atom, and its |F|² are measured ones.
    """
    return phase.intensities != "extracted" and is_scaffold_phase(phase)


def fitted_without_atoms(structure: Structure, mode: Mode) -> list[str]:
    """The phases a fit of ``mode`` would calculate from the placeholder.

    One list for every fit that refuses them and for the GUI's own refusal.  A
    phase whose scale is zero and fixed (``vary=False``) is not on it: it adds
    nothing to the curve, and a person keeps one to see where a suspected
    phase's lines fall beside the refined ones.
    """
    return [ph.name for ph, how in zip(
                structure.phases, phase_modes(structure, mode), strict=True)
            if how == "rietveld" and needs_atoms(ph)
            and not (ph.scale.value == 0.0 and ph.scale.vary is False)]
