"""What ``magnetic_supercell`` does with each block a parent phase declares.

The builder restates a parent in a larger cell, and its docstring promises that
the child with every moment at zero computes the parent's pattern.  A block the
builder drops breaks that promise without a word, so every ``Phase`` field
(and every ``Atom`` field) is either carried exactly, through the cell
transform where the block lives in a cell, or refused by name before any work.

Two tests hold that rule:

* the pattern identity, once per carried block, on a diagonal and on an
  oblique transform: child/parent = 1 to 1e-9 with the moments at zero.  The
  control is a parent with no block, which passes on every version;
* a walk over ``Phase.model_fields`` and ``Atom.model_fields``: a field this
  file has no case for fails, so a new field cannot be dropped silently.
"""

from __future__ import annotations

import math
from fractions import Fraction

import numpy as np
import pytest

from rietx.crystallography.magnetic.isotropy import candidates
from rietx.crystallography.magnetic.supercell import magnetic_supercell
from rietx.schemas.common import Parameter as P
from rietx.schemas.structure import (
    Atom,
    BondRestraint,
    Cell,
    DistortionMode,
    DistortionModes,
    ExtractedIntensities,
    MagneticSymmetry,
    Moment,
    ParentCell,
    Phase,
    PreferredOrientation,
    RigidBody,
    SphericalHarmonicTexture,
    StephensStrain,
    Structure,
)

PBCM_CELL = (5.0, 9.0, 9.5, 90.0, 90.0, 90.0)
FE_SITE = (0.25, 0.125, 0.25)
#: P = diag(2, 1, 1): the child axes are the parent's, one doubled
HALF_A = (Fraction(1, 2), 0, 0)
#: P = (2a, b, a+c): an oblique child cell (β ≈ 62°), so an axis or a quartic
#: form copied unchanged would point somewhere else
HALF_A_HALF_C = (Fraction(1, 2), 0, Fraction(1, 2))
KS = [pytest.param(HALF_A, id="2a,b,c"), pytest.param(HALF_A_HALF_C, id="2a,b,a+c")]


def _cell(a, b, c, alpha, beta, gamma) -> Cell:
    return Cell(a=P(value=a), b=P(value=b), c=P(value=c), alpha=P(value=alpha),
                beta=P(value=beta), gamma=P(value=gamma))


def pbcm_parent() -> Phase:
    """A synthetic Pbcm parent, Fe at a general-ish site; exact coordinates."""
    return Phase(
        name="synthetic Pbcm", space_group="P b c m", cell=_cell(*PBCM_CELL),
        scale=P(value=1.7, min=0.0),
        atoms=[
            Atom(label="Fe", species="Fe", x=P(value=0.25), y=P(value=0.125),
                 z=P(value=0.25), biso=P(value=0.4)),
            Atom(label="O", species="O", x=P(value=0.0), y=P(value=0.375),
                 z=P(value=0.25), biso=P(value=0.6)),
        ])


def _child(parent: Phase, k=HALF_A) -> Phase:
    cand = candidates(parent.space_group, FE_SITE, k).candidates[0]
    return magnetic_supercell(parent, cand, magnetic_species="Fe", ion="Fe3+",
                              magnitude=2.0).phase


def _pattern_with_moments_at_zero(phase: Phase) -> np.ndarray:
    import rietx as rx

    quiet = phase.model_copy(deep=True)
    for atom in quiet.atoms:
        if atom.moment is not None:
            for component in ("crystalaxis_x", "crystalaxis_y", "crystalaxis_z"):
                getattr(atom.moment, component).value = 0.0
                getattr(atom.moment, component).vary = False
    instrument = rx.Instrument.constant_wavelength_neutron(2.0, fwhm_deg=0.4)
    return np.asarray(rx.Refinement(Structure(phases=[quiet]), instrument)
                      .predict(np.linspace(10.0, 110.0, 2001)))


def _orthorhombic_stephens() -> StephensStrain:
    """An anisotropic mmm set: the six terms the Laue class allows, all distinct."""
    values = dict.fromkeys(("s400", "s310", "s301", "s220", "s211", "s202",
                            "s130", "s121", "s112", "s103", "s040", "s031",
                            "s022", "s013", "s004"), 0.0)
    values.update(s400=40.0, s040=3.0, s004=2.5, s220=6.0, s202=-4.0, s022=1.5)
    return StephensStrain(**{n: P(value=v, unit="1e-12 A^-4")
                             for n, v in values.items()})


#: One parent per carried block.  Each value is chosen to move the pattern
#: visibly, so a child that dropped it fails the identity.
CARRIED_BLOCKS = {
    "none": {},
    "lor_size": {"lor_size": P(value=0.0468, min=0.0, max=0.5, unit="deg")},
    "lor_strain": {"lor_strain": P(value=0.031, min=0.0, max=0.5, unit="deg")},
    "gauss_size": {"gauss_size": P(value=0.012, min=0.0, max=0.5, unit="deg^2")},
    "gauss_strain": {"gauss_strain": P(value=0.007, min=0.0, max=0.5,
                                       unit="deg^2")},
    "extinction": {"extinction": P(value=400.0, min=0.0, max=9000.0,
                                   unit="um^2")},
    "preferred_orientation": {"preferred_orientation": PreferredOrientation(
        axis=(1, 1, 1), r=P(value=0.7, min=0.05, max=4.0))},
    "microstrain": {"microstrain": _orthorhombic_stephens()},
}


@pytest.mark.parametrize("k", KS)
@pytest.mark.parametrize("block", list(CARRIED_BLOCKS))
def test_the_child_computes_the_parents_pattern_with_each_carried_block(block, k):
    """child/parent = 1 ± 1e-9 with every moment at zero, one block at a time.

    ``none`` is the control: a parent with no block passes on every version,
    so a failure of the others is the block, not the identity.  Before the
    carrier every other row failed on this parent, with child/parent between
    0.00 and 2.03.
    """
    parent = pbcm_parent().model_copy(update=CARRIED_BLOCKS[block])
    child = _child(parent, k)
    y_parent = _pattern_with_moments_at_zero(parent)
    y_child = _pattern_with_moments_at_zero(child)
    live = y_parent > 1e-3 * y_parent.max()
    assert live.sum() > 100
    ratio = y_child[live] / y_parent[live]
    assert np.allclose(ratio, 1.0, rtol=1e-9, atol=0.0), (
        f"{block}: child/parent from {ratio.min():.6f} to {ratio.max():.6f}")


def test_the_preferred_orientation_axis_is_restated_as_h_times_p():
    """The axis is a reciprocal direction, so its child indices are h·P."""
    parent = pbcm_parent().model_copy(update=CARRIED_BLOCKS["preferred_orientation"])
    child = _child(parent, HALF_A_HALF_C)       # P = (2a, b, a+c)
    # (1, 1, 1)·P = (2, 1, 1 + 1) = (2, 1, 2)
    assert child.preferred_orientation.axis == (2, 1, 2)
    assert child.preferred_orientation.r.value == 0.7
    assert (child.preferred_orientation.r.min,
            child.preferred_orientation.r.max) == (0.05, 4.0)


def test_the_bounds_the_parent_states_bind_the_child():
    """Values with their bounds and units; the scale's bounds over |det P|²."""
    parent = pbcm_parent()
    parent.atoms[0].occ = P(value=0.9, min=0.2, max=1.0)
    parent.magnetic_lor_size = P(value=0.0, min=0.0, max=0.3, unit="deg")
    parent.scale = P(value=1.7, min=0.4, max=8.0)
    child = _child(parent, HALF_A)
    fe = [a for a in child.atoms if a.species == "Fe"]
    assert fe and all((a.occ.value, a.occ.min, a.occ.max) == (0.9, 0.2, 1.0)
                      for a in fe)
    # the schema's own occupancy floor reaches every child site too
    o = [a for a in child.atoms if a.species == "O"]
    assert all(a.occ.min == 0.0 for a in o)
    assert (child.magnetic_lor_size.min, child.magnetic_lor_size.max) == (0.0, 0.3)
    assert (child.scale.value, child.scale.min, child.scale.max) == (
        1.7 / 4, 0.4 / 4, 8.0 / 4)


def test_vary_flags_stay_the_plans_call():
    """No flag comes through: which parameters a fit frees is its plan's call."""
    parent = pbcm_parent().model_copy(update=CARRIED_BLOCKS["preferred_orientation"])
    parent.preferred_orientation.r.vary = True
    parent.lor_size = P(value=0.05, min=0.0, vary=True)
    child = _child(parent, HALF_A)
    assert child.preferred_orientation.r.vary is False
    assert child.lor_size.vary is False


# ======================================================== the refusals, by name
def _texture() -> SphericalHarmonicTexture:
    return SphericalHarmonicTexture(order=2, coefficients={"c2_0": P(value=0.1)})


def _refused_cases() -> dict:
    parent = pbcm_parent()
    mode = DistortionMode.model_construct(irrep="X1", amplitude=P(value=0.1))
    return {
        "texture": {"texture": _texture()},
        "rigid_bodies": {"rigid_bodies": [RigidBody.model_construct(
            name="FeO", atoms=["Fe", "O"])]},
        "restraints": {"restraints": [BondRestraint(atom_i=0, atom_j=1,
                                                    target=2.0, sigma=0.01)]},
        "peak_equations": {"peak_equations": [_peak_equation()]},
        "tables": {"tables": {"G": _table()}},
        "distortion_modes": {"distortion_modes": DistortionModes.model_construct(
            parent_space_group="P m m m", transform="a,b,c;0,0,0",
            base=[(0, 0, 0)] * 2, modes=[mode])},
        "magnetic_symmetry": {"magnetic_symmetry": MagneticSymmetry(
            operations=["x,y,z,+1"], centerings=["x,y,z,+1"])},
        "parent_cell": {"parent_cell": ParentCell(
            space_group="P m m m", transform="a,b,c;0,0,0", cell=parent.cell)},
        "intensities": {"intensities": "pawley"},
        "extracted_intensities": {"intensities": "extracted",
                                  "extracted_intensities": ExtractedIntensities(
                                      hkl=[(1, 0, 0)], f_squared=[1.0])},
        "propagation_vector": {"propagation_vector": ("0", "0", "1/2")},
        "modulation": {"modulation": _modulation()},
    }


def _modulation():
    from rietx.schemas.modulation import Modulation, ModulationVector

    return Modulation(vectors=[ModulationVector(
        line="(0,0,γ)", lambdas=[P(value=0.31, vary=True)])], harmonics=(1,))


def _peak_equation():
    from rietx.schemas.peak_equation import PeakEquation

    return PeakEquation(target="lor_fwhm", expression="y*wavelength/cos(theta)",
                        coefficients={"y": P(value=0.01)})


def _table():
    from rietx.schemas.peak_equation import Table1D

    return Table1D(nodes=[10.0, 100.0], values=[1.0, 1.2])


@pytest.mark.parametrize("field", list(_refused_cases()))
def test_a_block_the_child_cannot_carry_is_refused_by_name(field):
    """The refusal names the block and what the caller can do about it."""
    parent = pbcm_parent().model_copy(update=_refused_cases()[field])
    with pytest.raises(ValueError, match=rf"\b{field}\b") as err:
        _child(parent, HALF_A)
    text = str(err.value)
    assert "magnetic_supercell()" in text
    assert "on the child after building" in text or "on the parent" in text


def test_a_propagation_vector_the_child_lattice_holds_is_carried_by_the_lattice():
    """The parent's k = the statement's k: its satellites are the child's own
    reciprocal-lattice points, so the child states it by its cell and the
    pattern is the parent's."""
    parent = pbcm_parent().model_copy(update={"propagation_vector": ("1/2", "0", "0")})
    child = _child(parent, HALF_A)
    assert child.propagation_vector is None
    assert child.magnetic_symmetry.parent.propagation_vectors == (("1/2", "0", "0"),)
    y_parent = _pattern_with_moments_at_zero(parent)
    y_child = _pattern_with_moments_at_zero(child)
    live = y_parent > 1e-3 * y_parent.max()
    assert np.allclose(y_child[live] / y_parent[live], 1.0, rtol=1e-9, atol=0.0)


def test_a_finite_coordinate_bound_is_refused():
    """A child coordinate mixes the parent's under P, so a box does not map
    to a box; the bound is refused rather than dropped."""
    parent = pbcm_parent()
    parent.atoms[1].y = P(value=0.375, min=0.3, max=0.45)
    with pytest.raises(ValueError, match=r"atoms\[1\]\.y|O.*\by\b"):
        _child(parent, HALF_A)


def test_a_cell_bound_is_carried_where_it_maps_and_refused_where_it_does_not():
    """Three ways a bound on the parent's cell reaches a child."""
    parent = pbcm_parent()
    parent.cell.a = P(value=5.0, min=4.9, max=5.1)
    # a transform that only stretches the axes: the child's a is 2a, bounds too
    child = _child(parent, HALF_A)
    assert (child.cell.a.value, child.cell.a.min, child.cell.a.max) == (10.0, 9.8, 10.2)
    # a child stated through the parent's cell keeps the parent's own bounds
    child = _child(parent, HALF_A_HALF_C)
    assert child.parent_cell is not None
    assert (child.parent_cell.cell.a.min, child.parent_cell.cell.a.max) == (4.9, 5.1)
    # a child with its own six parameters under a transform that mixes the
    # axes (2a, a+b, c) cannot hold a box: refused, naming the bound
    k = (Fraction(1, 2), Fraction(1, 2), 0)
    cand = candidates(parent.space_group, FE_SITE, k).candidates[0]
    with pytest.raises(ValueError, match=r"cell\.a\b.*parent_cell=True"):
        magnetic_supercell(parent, cand, magnetic_species="Fe", ion="Fe3+",
                           nuclear_group="magnetic")
    child = magnetic_supercell(parent, cand, magnetic_species="Fe", ion="Fe3+",
                               nuclear_group="magnetic", parent_cell=True).phase
    assert (child.parent_cell.cell.a.min, child.parent_cell.cell.a.max) == (4.9, 5.1)


def test_a_disorder_label_reaches_every_child_site():
    parent = pbcm_parent()
    parent.atoms[1].disorder_assembly = "A"
    parent.atoms[1].disorder_group = "1"
    child = _child(parent, HALF_A)
    o = [a for a in child.atoms if a.species == "O"]
    assert o and all((a.disorder_assembly, a.disorder_group) == ("A", "1") for a in o)


def test_a_negative_disorder_group_is_refused_in_a_larger_cell():
    """A minus group says the site's symmetry copies are alternatives; a child
    with lattice cosets lists some of those copies as independent sites."""
    parent = pbcm_parent()
    parent.atoms[1].disorder_group = "-1"
    with pytest.raises(ValueError, match="disorder_group"):
        _child(parent, HALF_A)


# ============================================================ the field walk
#: Fields the builder states itself, from the parent and (P, p), with no
#: block to carry; ``test_the_stated_fields_are_the_parents_restated`` checks
#: what each one says.
STATED = {"name", "space_group", "symmetry_operations", "cell", "atoms", "scale",
          "floating_origin"}
#: Carried blocks that leave the pattern with moments at zero alone, so the
#: identity cannot see them: the walk checks that they arrive.
PATTERN_NEUTRAL = {
    "magnetic_lor_size": {"magnetic_lor_size": P(value=0.02, min=0.0, max=0.3,
                                                 unit="deg")},
    "magnetic_lor_strain": {"magnetic_lor_strain": P(value=0.01, min=0.0,
                                                     max=0.3, unit="deg")},
    # Brindley's radius enters the weight fractions, never the pattern
    "particle_radius_um": {"particle_radius_um": 3.0},
    # QPA's declared Z: the child cell holds |det P| = 2 parent cells
    "formula_units": {"formula_units": 4},
}


def _arrived(parent_value, child_value) -> bool:
    """The parent's block is on the child: a Parameter with its value, bounds
    and unit; a number or label as it was; a block object present."""
    if child_value is None:
        return False
    if isinstance(parent_value, P):
        return ((child_value.value, child_value.min, child_value.max,
                 child_value.unit) == (parent_value.value, parent_value.min,
                                       parent_value.max, parent_value.unit))
    if isinstance(parent_value, int) and not isinstance(parent_value, bool):
        return child_value == 2 * parent_value  # both KS have |det P| = 2
    if isinstance(parent_value, (int, float, str)):
        return child_value == parent_value
    return type(child_value) is type(parent_value)


@pytest.mark.parametrize("field", sorted(Phase.model_fields))
def test_every_phase_field_reaches_the_child_or_is_refused(field):
    """Walk ``Phase.model_fields``: a field must arrive on the child, be
    stated by the builder, or be refused by name.

    A field with no case here fails, so a new ``Phase`` field cannot be
    dropped in silence: add a pattern-moving value to CARRIED_BLOCKS (or to
    PATTERN_NEUTRAL), a refusal to ``_refused_cases``, or the name to STATED,
    and make ``magnetic_supercell`` do what the entry says.
    """
    carried = {**{k: v for k, v in CARRIED_BLOCKS.items() if k != "none"},
               **PATTERN_NEUTRAL}
    refused = _refused_cases()
    if field in STATED:
        return
    if field in carried:
        parent = pbcm_parent().model_copy(update=carried[field])
        for k in KS:
            child = _child(parent, k.values[0])
            assert _arrived(getattr(parent, field), getattr(child, field)), (
                f"{field} did not reach the child ({k.id})")
        return
    if field in refused:
        parent = pbcm_parent().model_copy(update=refused[field])
        with pytest.raises(ValueError, match=rf"\b{field}\b"):
            _child(parent, HALF_A)
        return
    pytest.fail(f"Phase.{field} has no carrier case: carry it or refuse it")


#: Per-atom fields: the builder states the label, species and coordinates
#: from the parent and (P, p); the rest arrive or are refused.
ATOM_STATED = {"label", "species", "x", "y", "z"}
ATOM_CARRIED = {
    "occ": P(value=0.9, min=0.2, max=1.0),
    "biso": P(value=0.6, min=0.0, max=5.0, unit="A^2"),
    "disorder_assembly": "A",
    "disorder_group": "2",
}


@pytest.mark.parametrize("field", sorted(Atom.model_fields))
def test_every_atom_field_reaches_the_child_or_is_refused(field):
    if field in ATOM_STATED:
        return
    parent = pbcm_parent()
    if field in ATOM_CARRIED:
        setattr(parent.atoms[1], field, ATOM_CARRIED[field])
        for k in KS:
            o = [a for a in _child(parent, k.values[0]).atoms if a.species == "O"]
            assert o and all(_arrived(ATOM_CARRIED[field], getattr(a, field))
                             for a in o), f"Atom.{field} did not reach the child"
        return
    if field == "aniso":
        from rietx.schemas.structure import AnisoU

        parent.atoms[1].aniso = AnisoU.isotropic(0.6 / (8 * math.pi ** 2),
                                                 parent.cell)
        with pytest.raises(ValueError, match="anisotropic"):
            _child(parent, HALF_A)
        return
    if field == "moment":
        parent = parent.model_copy(update=_refused_cases()["magnetic_symmetry"])
        parent.atoms[0].moment = Moment.from_values((1.0, 0.0, 0.0), "Fe3+")
        parent.atoms[1].moment = Moment.from_values((0.0, 0.0, 0.0), "O2-")
        with pytest.raises(ValueError, match="magnetic_symmetry"):
            _child(parent, HALF_A)
        return
    if field == "waves":
        from rietx.schemas.modulation import Wave

        parent = parent.model_copy(update=_refused_cases()["modulation"])
        parent.atoms[0].waves = (Wave(
            kind="displacive", coeff=(1,), cos=(P(value=0.01),) * 3,
            sin=(P(value=0.0),) * 3),)
        with pytest.raises(ValueError, match="modulation"):
            _child(parent, HALF_A)
        return
    pytest.fail(f"Atom.{field} has no carrier case: carry it or refuse it")


def test_an_anisotropic_parent_is_still_refused():
    from rietx.schemas.structure import AnisoU

    parent = pbcm_parent()
    parent.atoms[1].aniso = AnisoU.isotropic(0.6 / (8 * math.pi ** 2), parent.cell)
    with pytest.raises(ValueError, match="anisotropic"):
        _child(parent, HALF_A)


def test_the_stated_fields_are_the_parents_restated():
    parent = pbcm_parent().model_copy(update={"floating_origin": "hold"})
    cand = candidates(parent.space_group, FE_SITE, HALF_A).candidates[0]
    statement = magnetic_supercell(parent, cand, magnetic_species="Fe",
                                   ion="Fe3+", magnitude=2.0)
    child = statement.phase
    assert child.name.startswith(parent.name)
    assert child.floating_origin == "hold"
    assert math.isclose(child.cell.a.value, 2 * parent.cell.a.value)
    assert len(child.atoms) == 2 * len(parent.atoms)
    assert child.scale.value == parent.scale.value / 4


# ====================================================== solve_magnetic's view
def test_solve_magnetic_reports_a_textured_parent_as_refused_trials():
    """A refusal is per trial: ``solve_magnetic`` never raises on a textured
    parent at k ≠ 0.  Every class is marked refused with the block named, and
    the verdict is an abstention that says it is not about the specimen."""
    import rietx as rx
    from tests import test_magnetic_solve as tm

    instrument = tm.neutron()
    k = (0, 0, Fraction(1, 2))
    cand = candidates("P 4/m m m", (0, 0, 0), k).candidates[0]
    truth = magnetic_supercell(tm.tetragonal(), cand, magnetic_species="Mn",
                               ion="Mn3+", magnitude=3.0).phase
    data = tm.simulate(truth, instrument)
    parent = tm.tetragonal().model_copy(update={"texture": _texture()})
    ref = tm.nuclear_fit(parent, data, instrument)

    solution = rx.solve_magnetic(ref, data, sites=["Mn1"], ion="Mn3+",
                                 k=("0", "0", "1/2"))

    assert solution.trials
    assert all(t.status == "refused" and "texture" in (t.refusal or "")
               for t in solution.trials)
    assert solution.verdict == "abstained"
    assert "not a result about the specimen" in solution.reason


# ---------------------------------------------------- a centred parent's cell
def cmcm_parent() -> Phase:
    """A one-atom ``C m c m`` parent.  At k = (0, 0, ½) the candidates' child
    cell is the magnetic lattice's primitive cell, so P has fractional columns:
    ½(a−b), ½(a+b), 2c."""
    return Phase(
        name="synthetic Cmcm", space_group="C m c m", cell=_cell(3.5, 10.5, 6.2, 90, 90, 90),
        scale=P(value=1.7, min=0.0),
        atoms=[Atom(label="Fe", species="Fe", x=P(value=0.0), y=P(value=0.2),
                    z=P(value=0.25), biso=P(value=0.4))])


CMCM_BLOCKS = {
    "po_100": {"preferred_orientation": PreferredOrientation(
        axis=(1, 0, 0), r=P(value=0.7, min=0.05, max=4.0))},
    "po_001": {"preferred_orientation": PreferredOrientation(
        axis=(0, 0, 1), r=P(value=0.7, min=0.05, max=4.0))},
    "po_111": {"preferred_orientation": PreferredOrientation(
        axis=(1, 1, 1), r=P(value=0.7, min=0.05, max=4.0))},
    "microstrain": {"microstrain": _orthorhombic_stephens()},
}


@pytest.mark.parametrize("block", list(CMCM_BLOCKS))
def test_a_centred_parent_with_a_fractional_child_basis_keeps_its_pattern(block):
    """child/parent = 1 ± 1e-9 on ``C m c m`` at k = (0, 0, ½), where P is
    fractional.  Before the fix a preferred-orientation axis raised ``is not
    integral`` for every candidate, naming no block."""
    k = (0, 0, Fraction(1, 2))
    parent = cmcm_parent().model_copy(update=CMCM_BLOCKS[block])
    cand = candidates(parent.space_group, (0.0, 0.2, 0.25), k).candidates[0]
    child = magnetic_supercell(parent, cand, magnetic_species="Fe", ion="Fe3+",
                               magnitude=2.0).phase
    y_parent = _pattern_with_moments_at_zero(parent)
    y_child = _pattern_with_moments_at_zero(child)
    seen = y_parent > 1e-3 * y_parent.max()
    assert np.abs(y_child[seen] / y_parent[seen] - 1.0).max() < 1e-9


def test_child_axis_reads_only_the_direction_of_a_fractional_row():
    from rietx.crystallography.carrier import child_axis

    half = Fraction(1, 2)
    basis = ((half, half, 0), (-half, half, 0), (0, 0, 2))
    assert child_axis((1, 0, 0), basis) == (1, 1, 0)
    assert child_axis((0, 0, 1), basis) == (0, 0, 1)
    assert child_axis((1, 1, 1), basis) == (0, 1, 2)


# ------------------------------- the cells a fractional P's cosets now build
#: Two explicit cells on a centred parent whose P is fractional and whose
#: ℤ³ classes outnumber |det P|.  Before #1983 ``lattice_cosets`` listed
#: |det P| of them and both builds were refused at the orbit partition, so the
#: candidate route's ``C m c m`` cell above, which built before #1983 too,
#: cannot reach them.
FRACTIONAL_CELLS = [
    pytest.param("C 1", "1/2a-1/2b,1/2a+1/2b,4c;0,0,0", (0.1234, 0.2718, 0.3141),
                 id="C1 a/2-b/2,a/2+b/2,4c"),
    pytest.param("I 1", "a,2b,1/2a+1/2b+1/2c;0,0,0", (0.1234, 0.2718, 0.3141),
                 id="I1 a,2b,(a+b+c)/2"),
]


@pytest.mark.parametrize("group, transform, xyz", FRACTIONAL_CELLS)
@pytest.mark.parametrize("block", list(CARRIED_BLOCKS))
def test_a_fractional_cell_with_every_coset_keeps_the_parents_pattern(block, group,
                                                                     transform, xyz):
    """child/parent = 1 ± 1e-9 with each carried block, on the two cells #1983
    newly builds (``nuclear_group='magnetic'``, the identity magnetic group).

    ``none`` is the control.  On the tree before #1983 every row raises "the
    orbit … has 1 members but only 2 of them are in the child position list",
    so these are the cells only the full coset list builds.
    """
    from rietx.crystallography.magnetic.operators import MagneticGroup

    parent = Phase(
        name="parent", space_group=group, cell=_cell(5.0, 5.5, 6.5, 90.0, 90.0, 90.0),
        scale=P(value=1.7, min=0.0),
        atoms=[Atom(label="Fe", species="Fe", x=P(value=xyz[0]), y=P(value=xyz[1]),
                    z=P(value=xyz[2]), biso=P(value=0.4))],
    ).model_copy(update=CARRIED_BLOCKS[block])
    child = magnetic_supercell(parent, group=MagneticGroup.from_xyz(["x,y,z,+1"]),
                               transform=transform, nuclear_group="magnetic",
                               magnetic_species="Fe", ion="Fe3+").phase
    y_parent = _pattern_with_moments_at_zero(parent)
    y_child = _pattern_with_moments_at_zero(child)
    live = y_parent > 1e-3 * y_parent.max()
    assert live.sum() > 100
    ratio = y_child[live] / y_parent[live]
    assert np.allclose(ratio, 1.0, rtol=1e-9, atol=0.0), (
        f"{block}: child/parent from {ratio.min():.6f} to {ratio.max():.6f}")
