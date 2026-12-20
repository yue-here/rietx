"""A phase whose group no tabulated setting names still gets its report and CIF.

WP-2221, issue #1688.  ``magnetic_supercell`` can return a child whose
``space_group`` is an operation list that no gemmi setting has with the child
cell's axes: NiO on rhombohedral axes at k = (½ ½ ½), BNS 2.7, and the
WP-1419 displacive children of a Pnma parent.  The fit ran, and then
``report()`` and the nuclear CIF writer raised because they asked the table for
the crystal system.  The crystal system is a property of the point group, so it
is now read from the operators (``symmetry.crystal_system_of``), and only the
setting-bound keys still need a tabulated setting.

Every structure here is synthetic and stated inline; no data file is read.
"""

from __future__ import annotations

import functools
from fractions import Fraction
from pathlib import Path

import gemmi
import numpy as np
import pytest

import rietx as rx
from rietx.crystallography import symmetry as sym
from rietx.crystallography.magnetic import isotropy
from rietx.crystallography.magnetic.supercell import magnetic_supercell
from rietx.schemas.common import Parameter
from rietx.schemas.structure import Atom, Cell, Phase, StephensStrain, Structure

OUT = Path(__file__).parent / "output"
TWO_THETA = np.arange(10.0, 110.0, 0.02)
NEUTRON = 1.886


def _p(value: float, **kw) -> Parameter:
    return Parameter(value=value, **kw)


def _atom(label: str, species: str, xyz) -> Atom:
    return Atom(label=label, species=species, x=_p(xyz[0]), y=_p(xyz[1]),
                z=_p(xyz[2]), occ=_p(1.0), biso=_p(0.3, unit="A^2"))


@functools.lru_cache(maxsize=1)
def _nio_child() -> Phase:
    """Issue #1688's child: NiO on R -3 m:R at k = (½ ½ ½), BNS 2.7."""
    ar = 4.177 / 2 ** 0.5
    cell = Cell(a=_p(ar), b=_p(ar), c=_p(ar),
                alpha=_p(60.0), beta=_p(60.0), gamma=_p(60.0))
    parent = Phase(name="NiO", space_group="R -3 m:R", cell=cell,
                   atoms=[_atom("Ni", "Ni", (0, 0, 0)),
                          _atom("O", "O", (0.5, 0.5, 0.5))])
    h = Fraction(1, 2)
    cand = next(c for c in isotropy.candidates(parent.space_group, (0, 0, 0),
                                               (h, h, h)).candidates
                if c.bns_number == "2.7")
    return magnetic_supercell(parent, cand, magnetic_species="Ni", ion="Ni2+",
                              magnitude=2.0).phase


@functools.lru_cache(maxsize=1)
def _pnma_child() -> Phase:
    """A WP-1419 displacive child: a Pnma perovskite's S1 (rank 2)#3 at k = (½ ½ ½)."""
    cell = Cell(a=_p(5.74), b=_p(7.70), c=_p(5.53),
                alpha=_p(90.0), beta=_p(90.0), gamma=_p(90.0))
    parent = Phase(name="ABO3", space_group="P n m a", cell=cell, atoms=[
        _atom("La", "La", (0.05, 0.25, 0.99)), _atom("Mn", "Mn", (0.0, 0.0, 0.5)),
        _atom("O1", "O", (0.49, 0.25, 0.07)), _atom("O2", "O", (0.30, 0.04, 0.72))])
    la = parent.atoms[0]
    cand = next(c for c in isotropy.candidates(
        parent.space_group, (la.x.value, la.y.value, la.z.value), (0.5, 0.5, 0.5),
        kind="displacive").candidates
        if c.irrep_label == "S1" and c.direction.label == "(rank 2)#3")
    return magnetic_supercell(parent, cand, nuclear_group="magnetic").phase


#: (builder, the label it carries, its crystal system read from the operators)
CHILDREN = (
    (_nio_child, "R-3m [unnamed in 2a,a+b,a+c]", "trigonal"),
    (_pnma_child, "Cm [unnamed in 2a,a+b,a+c]", "monoclinic"),
)
IDS = ("nio-bns2.7", "pnma-s1")


def _group(phase: Phase):
    return sym.resolve_group(phase.space_group, phase.symmetry_operations)


def test_the_operators_give_gemmis_crystal_system_on_every_tabulated_setting():
    """One route on a named group: the trace rule agrees with gemmi 564 of 564."""
    wrong = [sg.xhm() for sg in gemmi.spacegroup_table()
             if sym.crystal_system_of(tuple(op.triplet() for op in sg.operations()))
             != sg.crystal_system_str()]
    assert wrong == []


@pytest.mark.parametrize("build,label,system", CHILDREN, ids=IDS)
def test_an_unnamed_child_has_a_crystal_system_and_no_setting(build, label, system):
    """The basis-free answer is defined; the setting-bound ones still refuse."""
    phase = build()
    assert phase.space_group == label
    assert phase.parent_cell is not None  # its cell is stated through the parent
    sg = _group(phase)
    assert sg.crystal_system_str() == system
    with pytest.raises(ValueError, match=f"Its crystal system is '{system}'"):
        sg.closest_type
    # conventional ties in these axes would be wrong, so the table still refuses
    with pytest.raises(ValueError, match="no symmorphic space group"):
        sym.cell_constraints(sg)


def test_an_unnamed_trigonal_child_gets_no_hexagonal_k_points():
    """(⅓, ⅓, ·) is K/H of a hexagonal P lattice; the NiO child's parent is R.

    Mike's tests (b) 2 on #1688: the child's set equals the ``R -3 m:R`` set
    carried by (2a,a+b,a+c;0,0,0), as sets of stars, with and without the
    parent passed.
    """
    from rietx.crystallography.magnetic.operators import parse_transform
    from rietx.crystallography.representation.irreps import canonical_kvector, star
    from rietx.crystallography.satellites import zone_boundary_candidates

    phase = _nio_child()
    group = _group(phase)
    third = Fraction(1, 3)
    ks = [c.k for c in zone_boundary_candidates(group)]
    assert ks and not [k for k in ks if k[:2] == (third, third)]
    parent = (phase.parent_cell.space_group, phase.parent_cell.transform)
    assert parent == ("R -3 m:R", "2a,a+b,a+c;0,0,0")
    assert [c.k for c in zone_boundary_candidates(group, parent=parent)] == ks

    p_matrix, _ = parse_transform(parent[1])
    mapped = [tuple(sum((k[j] * p_matrix[j][i] for j in range(3)), Fraction(0))
                    for i in range(3))
              for k in (c.k for c in zone_boundary_candidates(parent[0]))]

    def stars(kvs):
        return {frozenset(canonical_kvector(group, arm) for arm in star(group, k))
                for k in kvs}

    assert stars(ks) == stars(mapped)


def test_a_listed_named_group_keeps_its_cell_constraints():
    """An operation list with a closest type reads its ties exactly as before."""
    for symbol in ("P n m a", "R -3 m:R", "P 1 21/c 1", "P 63/m m c"):
        named = sym.get_spacegroup(symbol)
        listed = sym.OperatorGroup(label=symbol, xyz=tuple(
            op.triplet() for op in named.operations()))
        assert sym.cell_constraints(listed) == sym.cell_constraints(named)
        assert listed.crystal_system_str() == named.crystal_system_str()


@functools.lru_cache(maxsize=2)
def _fit(build):
    phase = build()
    inst = rx.Instrument.constant_wavelength_neutron(NEUTRON)
    truth = rx.Refinement(Structure(phases=[phase.model_copy(deep=True)]),
                          inst.model_copy(deep=True), history=False)
    y = np.asarray(truth.predict(TWO_THETA))
    rng = np.random.default_rng(2221)
    pattern = rx.PatternData(
        two_theta=TWO_THETA.tolist(),
        intensity=rng.poisson(y / y.max() * 2e4 + 50.0).astype(float).tolist())
    ref = rx.Refinement(Structure(phases=[phase.model_copy(deep=True)]),
                        inst.model_copy(deep=True), history=False)
    plan = rx.RefinementPlan(stages=[rx.Stage(
        "scale", ["phases.*.scale", "instrument.background.c*"])])
    result = ref.fit(pattern, plan=plan, telemetry=False)
    return ref, result


@pytest.mark.parametrize("build,label,system", CHILDREN, ids=IDS)
def test_report_returns_with_every_section(build, label, system):
    """Issue #1688's acceptance: the fit completes and so does its report."""
    ref, result = _fit(build)
    report = ref.report()
    assert [s.phase_index for s in report.satellites] == [0]
    assert report.background is not None
    assert report.identifiability is not None
    assert report.abstained_reason is None
    if build is _nio_child:
        assert [m.phase for m in report.magnetic] == [
            f"{build().name}: child of R -3 m:R (trigonal) by "
            "(2a,a+b,a+c;0,0,0), magnetic group BNS 2.7 (triclinic)"]
    assert str(report)
    from rietx.viz.plots import plot_result

    OUT.mkdir(exist_ok=True)
    png = OUT / f"wp2221_{build.__name__.strip('_')}.png"
    plot_result(result, path=str(png))
    import matplotlib.pyplot as plt

    plt.close("all")
    assert png.exists()


@pytest.mark.parametrize("build,label,system", CHILDREN, ids=IDS)
def test_the_nuclear_cif_block_is_written(build, label, system):
    """The block states the system from the operators and claims no IT number."""
    from rietx.io.cif.blocks import write_structure_block

    phase = build()
    doc = gemmi.cif.Document()
    block = doc.add_new_block("child")
    write_structure_block(block, phase)
    assert gemmi.cif.as_string(block.find_value("_space_group_crystal_system")) == system
    assert block.find_value("_space_group_IT_number") is None
    assert gemmi.cif.as_string(block.find_value("_space_group_name_H-M_alt")) == label
    ops = block.find_loop("_space_group_symop_operation_xyz")
    assert len(ops) == len(phase.symmetry_operations)


@pytest.mark.parametrize("build,label,system", CHILDREN, ids=IDS)
def test_a_strain_block_on_an_unnamed_child_names_its_causes(build, label, system):
    """The GUI's held causes asked an operation list for a Laue class it lacks."""
    from rietx.gui.symmetry import held_causes

    phase = build().model_copy(
        update={"microstrain": StephensStrain.from_values([0.0] * 15)})
    causes = held_causes(Structure(phases=[phase]))
    strain = [v for k, v in causes.items() if ".microstrain." in k]
    assert len(strain) == 15
    assert all(v.startswith(f"the operators of {label} ") for v in strain)


#: (builder, n operations, centring the list names, centrosymmetric)
FACTS = ((_nio_child, 24, "", True), (_pnma_child, 2, "P", False))


@pytest.mark.parametrize("case", FACTS, ids=IDS)
def test_the_gui_facts_are_the_operators_own(case):
    """WP-2221 (c), ruled 2026-11-21: facts the list gives, no ``error`` row.

    The setting-bound fields come back empty with one reason; Laue class and
    point group stay out.  The ``.rxt`` phase line says the same facts.  An
    unresolvable symbol keeps its error row.
    """
    from rietx.gui.symmetry import phase_facts
    from rietx.gui.textdoc import _phase_comment

    build, n_ops, centring, centro = case
    phase = build()
    facts = phase_facts(phase, 3)
    assert "error" not in facts
    system = sym.crystal_system_of(tuple(phase.symmetry_operations))
    assert (facts["phase"], facts["space_group"], facts["crystal_system"],
            facts["n_operations"], facts["centring"], facts["centrosymmetric"]) \
        == (3, phase.space_group, system, n_ops, centring, centro)
    assert (facts["xhm"], facts["ext"], facts["number"], facts["setting"],
            facts["ties"], facts["fixed_angles"], facts["free_cell"],
            facts["constraints"]) == ("", "", None, "", {}, {}, [], "")
    assert facts["laue_class"] is None and facts["point_group"] is None
    assert "no symmorphic space group" in facts["setting_error"]
    assert _phase_comment(phase) == (f"{phase.space_group}: {n_ops} operations, "
                                     f"{system}, no tabulated setting")

    bad = phase.model_copy(update={"space_group": "P q -7 z",
                                   "symmetry_operations": None})
    assert "error" in phase_facts(bad, 0)


@functools.lru_cache(maxsize=1)
def _nio_moment_fit():
    """The NiO child with its moment free: the fit holds a flat combination."""
    phase = _nio_child()
    inst = rx.Instrument.constant_wavelength_neutron(NEUTRON)
    truth = rx.Refinement(Structure(phases=[phase.model_copy(deep=True)]),
                          inst.model_copy(deep=True), history=False)
    y = np.asarray(truth.predict(TWO_THETA))
    rng = np.random.default_rng(2221)
    pattern = rx.PatternData(
        two_theta=TWO_THETA.tolist(),
        intensity=rng.poisson(y / y.max() * 2e4 + 50.0).astype(float).tolist())
    ref = rx.Refinement(Structure(phases=[phase.model_copy(deep=True)]),
                        inst.model_copy(deep=True), history=False)
    free = ["phases.*.scale", "instrument.background.c*"]
    plan = rx.RefinementPlan(stages=[
        rx.Stage("scale", free),
        rx.Stage("moment", [*free, "phases.*.atoms.*.moment.*"])])
    result = ref.fit(pattern, plan=plan, telemetry=False)
    return ref, result


def test_a_parent_cell_moment_is_stated_in_the_parents_frame():
    """Mike's tests (a) 1-3 on #1688, on the NiO ``R -3 m:R`` child.

    The note names the parent's lattice direction first and this cell's
    beside it; the child's [uvw] taken through the direct-lattice matrix lies
    on the stage's recorded flat axis; the row's phase names the parent
    setting, the transform and BNS 2.7, each with its crystal system.
    """
    from rietx.crystallography.adp import cartesian_basis

    ref, result = _nio_moment_fit()
    site = "phases.0.atoms.0"
    stage = result.stages[-1]
    assert site in stage.moment_flat_axes and stage.moment_turned == [site]
    row = ref.report().magnetic[0]
    assert ("about [1, 1, 1] of the R -3 m:R parent ([-0.5, 1, 1] in this "
            "cell)") in row.note, row.note
    assert "(crystal axes)" not in row.note
    assert row.phase.endswith(": child of R -3 m:R (trigonal) by "
                              "(2a,a+b,a+c;0,0,0), magnetic group BNS 2.7 "
                              "(triclinic)"), row.phase

    cell = ref.fitted_structure.phases[0].cell
    lengths = np.array([cell.a.value, cell.b.value, cell.c.value])
    # columns are the direct lattice vectors, so r = M·[uvw]
    m = cartesian_basis(*lengths, cell.alpha.value, cell.beta.value, cell.gamma.value)
    printed = m @ np.array([-0.5, 1.0, 1.0])
    # the flat axis is in magCIF unit-axis components: each multiplies a/|a|
    axis = m @ (np.asarray(stage.moment_flat_axes[site]) / lengths)
    # atan2 of |a × b| and |a · b|: arccos loses the angle near 1 to rounding
    angle = np.degrees(np.arctan2(np.linalg.norm(np.cross(printed, axis)),
                                  abs(printed @ axis)))
    assert angle < 1e-6, angle


@pytest.mark.parametrize("bns", ["?", "unknown", "999.1"])
def test_a_bns_number_that_names_no_type_leaves_the_label_without_a_system(bns):
    """``bns_number`` is metadata a magCIF states as text: an odd one never raises."""
    from types import SimpleNamespace

    from rietx.report.magnetic import _phase_label

    phase = SimpleNamespace(
        name="NiO", magnetic_symmetry=SimpleNamespace(bns_number=bns),
        parent_cell=SimpleNamespace(space_group="R -3 m:R",
                                    transform="2a,a+b,a+c;0,0,0"))
    assert _phase_label(phase).endswith(f", magnetic group BNS {bns}")
