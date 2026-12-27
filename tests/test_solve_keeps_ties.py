"""A tie the caller declared holds in every trial of ``solve_magnetic`` (#2623).

Before, a tie on the solved phase was dropped: two ions on one position each
refined a B, and in a wrong class one ran to 325 Å² under a moment of 1098 μ_B
per position, marked supported.  Now each trial and its nuclear reference state
the tie on their own rows.  A tie they cannot state is refused by name before
anything is fitted where one of its rows can move, and stands where none can.

The rows a k ≠ 0 child takes are checked against the builder: a parent whose
tie source is moved is restated by ``magnetic_supercell``, and the child table
that carries the tie has to give the same child when its own source moves.
Synthetic throughout.
"""

from __future__ import annotations

import re
from types import SimpleNamespace

import gemmi
import numpy as np
import pytest

import rietx as rx
from rietx import MagneticSymmetry, Moment
from rietx.crystallography.magnetic.isotropy import candidates
from rietx.crystallography.magnetic.supercell import magnetic_supercell
from rietx.schemas.common import Parameter
from rietx.schemas.structure import Phase
from rietx.strategy import tie_carry as T
from tests import test_magnetic_k_trials as K
from tests import test_magnetic_solve as S
from tests.test_solve_keeps_phases import KW, PLAN, aluminium, magnetic_perovskite, pattern

M = S._magnetic_module
HALF = (0, 0, "1/2")
#: lowers the crystal class of P 4/m m m, so no class has a parent-route child
ALONG_A = ("1/2", 0, 0)


# ---------------------------------------------------------------------------
# #2623's own case
# ---------------------------------------------------------------------------
def shared_site(mn=None, fe=None, magnetic=None) -> Phase:
    """Mn and Fe half and half on the perovskite's 4b position."""
    phase = S.perovskite(magnetic=magnetic)
    ions = [S._atom(label, label[:2], S.MN_SITE, moment=m).model_copy(
        update={"occ": Parameter(value=0.5)}) for label, m in (("Mn1", mn), ("Fe1", fe))]
    return phase.model_copy(update={"atoms": [phase.atoms[0], *ions, *phase.atoms[2:]]})


@pytest.mark.slow
def test_two_ions_on_one_position_keep_the_one_b_they_were_given():
    """The wrong class 62.441 read 1098 ± 24000 μ_B per position with B = 325
    and 6 Å² while the tie was dropped; carried, it reads 2.03 ± 0.41."""
    group = S.candidate_named("P n m a", S.MN_SITE, (0, 0, 0), S.A_TYPE_BNS).group
    ops, cent = group.xyz_strings()
    truth = shared_site(rx.Moment.from_values((3.5, 0, 0), "Mn3+"),
                        rx.Moment.from_values((2.5, 0, 0), "Fe3+"),
                        rx.MagneticSymmetry(operations=list(ops), centerings=list(cent)))
    y = np.asarray(rx.Refinement(rx.Structure(phases=[truth]), S.neutron())
                   .predict(S.GRID)) + 40.0
    y = y + np.random.default_rng(20260906).normal(scale=np.sqrt(np.maximum(y, 1)))
    # (0 1 0), the first magnetic line, is what would refute the runaway
    line = 2 * np.degrees(np.arcsin(S.LAMBDA_CW / (2 * 7.70)))
    data = rx.PatternData(two_theta=S.GRID.tolist(), intensity=y.tolist(),
                          excluded_regions=[(line - 1, line + 1)])
    ref = rx.Refinement(rx.Structure(phases=[shared_site()]), S.neutron())
    ref.tie_equal(["phases.0.atoms.Mn1.biso", "phases.0.atoms.Fe1.biso"])
    ref.fit(data, two_theta_limits=(12, 100), plan=S.NUCLEAR_PLAN)
    solution = rx.solve_magnetic(ref, data, sites=["Mn1", "Fe1"],
                                 ion={"Mn1": "Mn3+", "Fe1": "Fe3+"}, k=(0, 0, 0))

    assert solution.verdict == "solved", solution.reason
    assert solution.best.bns_number == S.A_TYPE_BNS
    assert solution.best.moments[0].cosited_magnitude == pytest.approx(3.0, abs=0.05)
    for trial in solution.trials:
        mn, fe = trial._structure.phases[0].atoms[1:3]
        assert mn.biso.value == fe.biso.value
    wrong = next(t for t in solution.trials if t.bns_number == "62.441")
    assert wrong.moments[0].cosited_magnitude < 5.0


# ---------------------------------------------------------------------------
# the rows of a k ≠ 0 child, against the builder
# ---------------------------------------------------------------------------
def orthorhombic() -> Phase:
    """Four sites with a free z each, in P m m 2."""
    return Phase(
        name="polar", space_group="P m m 2", cell=S._cell(4.0, 4.4, 5.0),
        atoms=[S._atom("Mn1", "Mn", (0.0, 0.0, 0.1)),
               S._atom("Fe1", "Fe", (0.5, 0.0, 0.3), biso=0.5),
               S._atom("O1", "O", (0.5, 0.5, 0.4), biso=0.6),
               S._atom("O2", "O", (0.2, 0.0, 0.7), biso=0.7)])


def restated(parent, k, nuclear, parent_cell=None):
    """The first class of ``k`` this route can state, as a function of the parent."""
    def child_of(phase, candidate):
        return magnetic_supercell(
            phase, candidate, magnetic_species=["Mn1"], ion={"Mn1": "Mn3+"},
            nuclear_group=nuclear, parent_cell=parent_cell)
    for candidate in candidates(parent.space_group,
                                (0.0, 0.0, parent.atoms[0].z.value), k):
        try:
            child_of(parent, candidate)
        except ValueError:
            continue
        return lambda phase, c=candidate: child_of(phase, c)
    raise AssertionError(f"no class of {parent.name} at k = {k} on the {nuclear} route")


def moved(parent, row: str, by: float) -> Phase:
    """``parent`` with its own parameter ``row`` raised by ``by``."""
    ref = rx.Refinement(rx.Structure(phases=[parent]), S.neutron())
    table = ref._table_for(ref.structure)
    x = {e.path: e.value for e in table.entries}
    table.set_vary(["*"], False)
    table.set_vary([row], True)
    table.commit(table.x0() + np.array([by]))
    after = {e.path: e.value for e in table.entries}
    assert after[row] == pytest.approx(x[row] + by)
    structure = rx.Structure(phases=[parent.model_copy(deep=True)])
    table.apply_to_models(structure, S.neutron())
    return structure.phases[0]


def by_label(row: str, phase) -> str:
    """``atoms.1.biso`` with the label of ``phase``'s atom 1."""
    return re.sub(r"(?<=atoms\.)\d+", lambda m: phase.atoms[int(m[0])].label, row)


def model_numbers(phase) -> np.ndarray:
    return np.array([phase.scale.value, *phase.cell.lengths_angles(),
                     phase.lor_size.value, phase.lor_strain.value,
                     *(v for a in phase.atoms for v in (
                         a.x.value, a.y.value, a.z.value, a.occ.value, a.biso.value))])


@pytest.mark.parametrize("factory, k, nuclear", [
    (orthorhombic, HALF, "parent"),
    (orthorhombic, HALF, "magnetic"),
    (orthorhombic, ("1/2", "1/2", 0), "magnetic"),
    (K.tetragonal, ("1/2", "1/2", 0), "parent"),
    (K.tetragonal, (0, "1/2", "1/2"), "magnetic"),
])
@pytest.mark.parametrize("target, source, scale, offset, by", [
    ("atoms.1.biso", "atoms.0.biso", 1.0, 0.0, 0.2),
    ("atoms.0.occ", "atoms.1.occ", -1.0, 2.0, 0.1),
    ("atoms.1.dof.0", "atoms.0.dof.0", 1.0, 0.0, 0.01),
    ("lor_size", "lor_strain", 2.0, 0.0, 0.03),
    ("scale", "atoms.0.biso", 2.5, 0.0, 0.2),
    ("atoms.0.biso", "scale", 0.3, 0.1, 0.4),
    ("cell.c", "cell.a", 1.25, 0.0, 0.03),
])
def test_a_carried_tie_moves_the_child_as_the_moved_parent_restates_it(
        factory, k, nuclear, target, source, scale, offset, by):
    parent = factory()
    if ".dof." in target and factory is K.tetragonal:
        pytest.skip("both atoms sit on fixed positions")
    target, source = by_label(target, parent), by_label(source, parent)
    ref = rx.Refinement(rx.Structure(phases=[parent]), S.neutron())
    ref.tie(f"phases.0.{target}", f"phases.0.{source}", scale=scale, offset=offset)
    parent = ref.structure.phases[0]
    declared = T.declared_ties(ref)
    child_of = restated(parent, k, nuclear, True if declared.names_cell(0) else None)

    statement = child_of(parent)
    carried = T.ties_on_child(declared, parent, statement, 0)
    trial = M._trial_refinement(rx.Structure(phases=[statement.phase]), S.neutron(),
                                carried=carried)
    T.refuse_unkept(declared, carried, lambda _ties, trial=trial: trial, ())

    # the child's own source, moved by what the parent's moves by
    first, factor = T._images(source, parent, statement)[0]
    table = trial._table_for(trial.structure)
    table.set_vary(["*"], False)
    table.set_vary([f"phases.0.{first}"], True)
    table.commit(table.x0() + np.array([factor * by]))
    structure = rx.Structure(phases=[statement.phase.model_copy(deep=True)])
    table.apply_to_models(structure, S.neutron())

    # and the parent moved the same way, its target with it, then restated
    other = moved(moved(parent, f"phases.0.{source}", by), f"phases.0.{target}", scale * by)
    want = model_numbers(child_of(other).phase)
    got = model_numbers(structure.phases[0])
    assert np.abs(want - model_numbers(statement.phase)).max() > 1e-6
    assert (got - want + 0.5) % 1.0 - 0.5 == pytest.approx(0.0, abs=1e-9)
    assert got == pytest.approx(want, abs=1e-9)


def test_every_child_atom_of_a_split_site_follows_the_tie():
    """In the orthorhombic child of k = (0, 1/2, 1/2) the two images of
    (1/2, 0, 0) are two sites, and the tie binds each, whichever end it is."""
    parent = K.tetragonal()
    parent = parent.model_copy(update={"atoms": [
        parent.atoms[0], S._atom("O1", "O", (0.5, 0.0, 0.0))]})
    statement = restated(parent, (0, "1/2", "1/2"), "magnetic")(parent)
    split = next(j for j in (0, 1) if sum(s == j for s, _ in statement.site_map) > 1)
    other = 1 - split
    copies = [f"phases.0.atoms.{statement.phase.atoms[i].label}.biso" for i, (j, _c) in enumerate(statement.site_map)
              if j == split]
    for target, source in ((split, other), (other, split)):
        ref = rx.Refinement(rx.Structure(phases=[parent]), S.neutron())
        ref.tie(by_label(f"phases.0.atoms.{target}.biso", parent),
                by_label(f"phases.0.atoms.{source}.biso", parent))
        carried = T.ties_on_child(T.declared_ties(ref), parent, statement, 0)
        roots = {p: carried.ties[p].terms[0][0] if p in carried.ties else p
                 for p in copies}
        assert len(set(roots.values())) == 1, roots
        assert len(carried.ties) == len(statement.phase.atoms) - 1


def hexagonal() -> Phase:
    """Two 4f sites on a 6₃ axis, whose images leave the cell."""
    cell = S._cell(4.0, 4.0, 10.0)
    cell.gamma.value = 120.0
    return Phase(name="hexagonal", space_group="P 63/m m c", cell=cell,
                 atoms=[S._atom("Mn1", "Mn", (0.0, 0.0, 0.0)),
                        S._atom("O1", "O", (1 / 3, 2 / 3, 0.1)),
                        S._atom("O2", "O", (1 / 3, 2 / 3, 0.62))])


@pytest.mark.parametrize("factory, k, target, source, scale", [
    (S.perovskite, HALF, "atoms.O2.dof.0", "atoms.O1.dof.0", 1.0),
    (S.perovskite, (0, "1/2", 0), "atoms.O2.dof.2", "atoms.A1.dof.1", -1.0),
    (hexagonal, HALF, "atoms.O2.dof.0", "atoms.O1.dof.0", -1.0)])
def test_a_coordinate_tie_is_carried_into_every_class(factory, k, target, source, scale):
    """An operation can take the atom outside the cell, and the builder brings
    the image back by a lattice vector the magnetic cell does not have.  Every
    class is asked: which of them hold such an image depends on its cell."""
    parent = factory()
    ref = rx.Refinement(rx.Structure(phases=[parent]), S.neutron())
    ref.tie(f"phases.0.{target}", f"phases.0.{source}", scale=scale)
    declared = T.declared_ties(ref)
    by, asked = 0.004, 0
    other = moved(moved(parent, f"phases.0.{source}", by), f"phases.0.{target}", scale * by)
    site = tuple(getattr(next(a for a in parent.atoms if a.label == "Mn1"), c).value
                 for c in "xyz")
    for candidate in candidates(parent.space_group, site, k):
        def child_of(phase, c=candidate):
            return M._supercell(phase, c, species=["Mn1"], ions={"Mn1": "Mn3+"},
                                magnitude=3.0, nuclear_group="parent")[0]
        try:
            statement = child_of(parent)
        except ValueError:
            continue
        asked += 1
        carried = T.ties_on_child(declared, parent, statement, 0)
        trial = M._trial_refinement(rx.Structure(phases=[statement.phase]),
                                    S.neutron(), carried=carried)
        T.refuse_unkept(declared, carried, lambda _ties, trial=trial: trial, ())
        first, factor = T._images(source, parent, statement)[0]
        structure = rx.Structure(phases=[statement.phase.model_copy(deep=True)])
        table = trial._table_for(trial.structure)
        table.set_vary(["*"], False)
        table.set_vary([f"phases.0.{first}"], True)
        table.commit(table.x0() + np.array([factor * by]))
        table.apply_to_models(structure, S.neutron())
        got, want = model_numbers(structure.phases[0]), model_numbers(child_of(other).phase)
        assert (got - want + 0.5) % 1.0 - 0.5 == pytest.approx(0.0, abs=1e-9)
    assert asked > 1


# ---------------------------------------------------------------------------
# whole solves
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def two_phases():
    """A 3 μ_B perovskite beside aluminium.
    **Consumers carry** ``@pytest.mark.xdist_group("solve-keeps-ties")``."""
    return pattern([magnetic_perovskite(3.0), aluminium(1.0)])


def tied_fit(data, tie, phases=None, plan=PLAN) -> rx.Refinement:
    ref = rx.Refinement(rx.Structure(phases=phases or [S.perovskite(), aluminium(1.0)]),
                        S.neutron())
    tie(ref)
    ref.fit(data, plan=plan)
    return ref


@pytest.fixture
def references(monkeypatch):
    """Every fit a solve runs with no moment in it: the nuclear references."""
    seen, real = [], M._fit

    def fit(structure, *a, **k):
        ref, result = real(structure, *a, **k)
        if all(at.moment is None for p in structure.phases for at in p.atoms):
            seen.append(ref)
        return ref, result
    monkeypatch.setattr(M, "_fit", fit)
    return seen


@pytest.mark.xdist_group("solve-keeps-ties")
@pytest.mark.parametrize("target, source", [
    ("phases.1.atoms.Al1.biso", "phases.0.atoms.A1.biso"),
    ("phases.0.atoms.A1.biso", "phases.1.atoms.Al1.biso")])
def test_a_tie_across_two_phases_holds_in_trials_and_reference(
        two_phases, references, target, source):
    ref = tied_fit(two_phases, lambda r: r.tie(target, source, scale=0.5, offset=0.1))
    solution = rx.solve_magnetic(ref, two_phases, **KW)
    assert solution.verdict == "solved", solution.reason
    assert solution.best.bns_number == S.A_TYPE_BNS
    models = [t._structure for t in solution.trials] + [r.fitted_structure
                                                        for r in references]
    assert references and len(models) > len(references)
    for model in models:
        b = {f"phases.{i}.atoms.{p.atoms[0].label}.biso": p.atoms[0].biso.value
             for i, p in enumerate(model.phases)}
        assert b[source] != 0.4       # it refined
        assert b[target] == pytest.approx(0.5 * b[source] + 0.1, abs=1e-12)
    assert not [c for c in solution.caveats if "tie" in c and "phases." in c]


@pytest.mark.xdist_group("solve-keeps-ties")
def test_a_formula_tie_holds(two_phases):
    def tie(r):
        r.add_variable("b", 0.2, vary=True, min=0.0)
        r.tie("phases.0.atoms.A1.biso", expression="2 * b")
        r.tie("phases.0.atoms.Mn1.biso", expression="b + 0.1")
    plan = rx.RefinementPlan(stages=[rx.Stage("one", [
        "phases.*.scale", "instrument.background.c*", "phases.*.cell.*", "vars.*",
        "phases.*.atoms.*.moment.dof*"])], closing_window_tol=None)
    ref = tied_fit(two_phases, tie, plan=plan)
    solution = rx.solve_magnetic(ref, two_phases, plan=plan, **KW)
    assert solution.verdict == "solved", solution.reason
    for trial in solution.trials:
        a, b = (at.biso.value for at in trial._structure.phases[0].atoms[:2])
        # the variable refined here too, and took both atoms along
        assert b != ref.fitted_structure.phases[0].atoms[1].biso.value
        assert b == pytest.approx(a / 2 + 0.1, abs=1e-12)


@pytest.mark.parametrize("vary", [None, True])
@pytest.mark.parametrize("driven", ["scale", "biso"])
def test_a_variable_refines_with_the_rows_it_drives_in_the_package_plan(driven, vary):
    """The package's stages name no variable.  Held at the nuclear fit's
    value, a tied scale keeps the magnetic intensity that fit gave it (1.049
    for 1.0) and the moment read 2.942(7) for 3."""
    data = pattern([magnetic_perovskite(3.0)])
    ref = rx.Refinement(rx.Structure(phases=[S.perovskite()]), S.neutron())
    ref.add_variable("v", 1.0 if driven == "scale" else 0.4, vary=vary, min=0.0)
    for row in {"scale": ["scale"], "biso": ["atoms.A1.biso", "atoms.Mn1.biso"]}[driven]:
        ref.tie(f"phases.0.{row}", expression="v")
    ref.fit(data, plan=rx.RefinementPlan(stages=[rx.Stage("all", [
        "phases.*.scale", "instrument.background.c*", "phases.*.cell.*",
        "phases.*.atoms.*.biso", "vars.*"])], closing_window_tol=None))
    solution = rx.solve_magnetic(ref, data, **KW)
    assert solution.verdict == "solved", solution.reason
    assert solution.best.bns_number == S.A_TYPE_BNS
    row = solution.best.moments[0]
    assert abs(row.magnitude - 3.0) < 4 * row.esd
    # refined by the package, not asked for: said, with what moved along
    said = [c for c in solution.caveats if "the built-in plan refined vars.v" in c]
    assert len(said) == (vary is None)
    if said:
        assert f"phases.0.{'scale' if driven == 'scale' else 'atoms.Mn1.biso'}" in said[0]


def test_a_package_stage_frees_only_the_variables_its_rows_follow():
    ref = rx.Refinement(rx.Structure(phases=[S.perovskite(), aluminium(1.0)]), S.neutron())
    for name in ("s", "root", "x"):
        ref.add_variable(name, 0.0 if name == "x" else 0.4)
    ref.tie("vars.s", "vars.root")
    ref.tie("phases.1.scale", expression="2 * s")
    ref.tie("phases.0.atoms.A1.dof.0", "vars.x")
    declared = T.declared_ties(ref)
    assert T.with_drivers(["phases.*.scale"], declared) == ["phases.*.scale", "vars.root"]
    assert T.with_drivers(["phases.*.cell.*"], declared) == ["phases.*.cell.*"]
    # and through a plain row that is itself tied
    ref.tie("phases.0.atoms.A1.biso", "phases.0.atoms.A1.occ", scale=0.4)
    ref.tie("phases.0.atoms.A1.occ", "vars.x", offset=1.0)
    assert T.with_drivers(["phases.*.atoms.*.biso"], T.declared_ties(ref)) == [
        "phases.*.atoms.*.biso", "vars.x"]


def test_a_released_start_keeps_a_coordinate_on_its_variable(monkeypatch):
    """The one-site start moves the variable and the coordinate together, and
    the released one starts from there: ``x`` minus the variable is the tie, so
    it is the same number in every fit of the solve, the descent audit's refit
    included (here of the first class, whatever its group)."""
    truth = S.candidate_named("P n m a", S.MN_SITE, (0, 0, 0), S.A_TYPE_BNS)
    ops, cent = truth.group.xyz_strings()
    def model(**magnetic):
        phase = S.two_site(**magnetic)
        if magnetic:
            phase.atoms[2].x.value += 0.004
            phase.atoms[2].biso.value += 0.08
        return phase
    data = pattern([model(
        m1=Moment.from_values((1.0, 0.0, 0.0), "Mn3+"),
        m2=Moment.from_values((1.0, 0.0, 0.0), "Mn3+"),
        magnetic=MagneticSymmetry(operations=list(ops), centerings=list(cent)))])
    ref = rx.Refinement(rx.Structure(phases=[model()]), S.neutron())
    ref.add_variable("x", 0.0)
    ref.tie("phases.0.atoms.O1.dof.0", "vars.x")
    ref.tie("phases.0.atoms.O1.biso", "vars.x", scale=20.0, offset=0.4)
    ref.fit(data, plan=rx.RefinementPlan(stages=[rx.Stage("all", [
        "phases.*.scale", "instrument.background.c*", "phases.*.cell.*",
        "phases.*.atoms.*.biso", "vars.*"])], closing_window_tol=None))
    apart, real = [], M._fit

    def spy(*args, **kw):
        fit, result = real(*args, **kw)
        apart.append(fit.fitted_structure.phases[0].atoms[2].x.value
                     - fit._variables["x"].value)
        return fit, result

    monkeypatch.setattr(M, "_fit", spy)
    monkeypatch.setattr(M, "_maximal_subgroups",
                        lambda _winner, classes: [(0, *classes[0])])
    solution = rx.solve_magnetic(ref, data, sites=["Mn1", "Mn2"], ion="Mn3+", k=(0, 0, 0))
    assert [a.status for a in solution.subgroup_audit] == ["refined"]
    assert max(t.n_starts or 0 for t in solution.trials) == 3
    assert apart == pytest.approx([S.two_site().atoms[2].x.value] * len(apart), abs=1e-9)


def test_a_tie_that_reaches_the_solved_phase_through_a_variable_is_kept():
    ref = rx.Refinement(rx.Structure(phases=[S.perovskite(), aluminium(1.0)]), S.neutron())
    ref.add_variable("a", 0.4)
    ref.add_variable("unread", 0.4)
    ref.tie("vars.a", "phases.0.atoms.A1.biso")
    ref.tie("phases.1.atoms.Al1.biso", "vars.a")
    declared = T.declared_ties(ref)
    assert list(declared.ties) == ["vars.a", "phases.1.atoms.Al1.biso"]
    assert list(declared.variables) == ["a"]


@pytest.fixture(scope="module")
def doubled():
    """k = (0, 0, 1/2) beside aluminium, the magnetic phase second.
    **Consumers carry** ``@pytest.mark.xdist_group("solve-keeps-ties-k")``."""
    truth = candidates("P 4/m m m", (0.0, 0.0, 0.0), HALF)[0]
    child = magnetic_supercell(K.tetragonal(), truth, magnetic_species=["Mn1"],
                               ion={"Mn1": "Mn3+"}, magnitude=3.0).phase
    return pattern([aluminium(0.3), child]), truth


@pytest.fixture(scope="module")
def doubled_along_a():
    """``doubled`` at k = (1/2, 0, 0), which only the magnetic group's nuclear
    part can state.  Same xdist group."""
    truth = candidates("P 4/m m m", (0.0, 0.0, 0.0), ALONG_A)[0]
    child = magnetic_supercell(K.tetragonal(), truth, magnetic_species=["Mn1"],
                               ion={"Mn1": "Mn3+"}, magnitude=3.0,
                               nuclear_group="magnetic").phase
    return pattern([aluminium(0.3), child]), truth


@pytest.mark.xdist_group("solve-keeps-ties-k")
@pytest.mark.parametrize("cell, k, tie_to_parent, tied, held", [
    pytest.param("doubled", HALF, False, "c", False, id="parent-route"),
    pytest.param("doubled", HALF, True, "c", True, id="parent-route-held"),
    pytest.param("doubled_along_a", ALONG_A, False, "c", True, id="fallback"),
    pytest.param("doubled_along_a", ALONG_A, False, "a", True, id="fallback-a"),
    pytest.param("doubled_along_a", ALONG_A, False, "", True, id="fallback-untied"),
])
def test_a_tie_on_a_cell_length_holds_in_the_doubled_cell(
        request, references, cell, k, tie_to_parent, tied, held):
    """A length of the magnetic phase follows aluminium's a.  Where the rest of
    its cell is held (``tie_to_parent``, or a class the parent's group cannot
    state) only that length moves, and b with a, which the tetragonal parent
    sets equal; without the tie, all three stay at the nuclear fit's."""
    data, truth = request.getfixturevalue(cell)
    ratio = {"a": 4.0, "c": 4.2}.get(tied, 0.0) / 4.05

    def tie(r):
        if tied:
            r.tie(f"phases.1.cell.{tied}", "phases.0.cell.a", scale=ratio)
    ref = tied_fit(data, tie, [aluminium(0.3), K.tetragonal()])
    solution = rx.solve_magnetic(ref, data, phase=1, sites=["Mn1"], ion="Mn3+",
                                 k=k, tie_to_parent=tie_to_parent)
    assert solution.verdict == "solved", solution.reason
    assert solution.best.bns_number == truth.bns_number
    codes = {d.code for d in solution.diagnostics}
    assert ("SOLVE_B_TIED_PER_PARENT_SITE" in codes) is held
    stated = ref.fitted_structure.phases[1].cell
    follow = {"a": "ab", "c": "c", "": ""}[tied]
    models = [t._structure for t in solution.trials] + [r.fitted_structure
                                                        for r in references]
    assert len(models) > len(solution.trials)
    for model in models:
        al, mn = model.phases
        assert al.cell.a.value != ref.fitted_structure.phases[0].cell.a.value
        for axis, q in zip("abc", k):
            n = 2 if q else 1
            length = getattr(mn.cell, axis).value
            if axis in follow:
                assert length == pytest.approx(n * ratio * al.cell.a.value, abs=1e-9)
            still = held and axis not in follow
            assert (length == n * getattr(stated, axis).value) is still


@pytest.mark.xdist_group("solve-keeps-ties-k")
def test_a_plan_that_names_the_tied_cell_by_its_phase_refines_it(doubled, references):
    """The child's own cell rows follow the parent's, so ``phases.1.cell.*``
    names those."""
    data, _truth = doubled
    ref = tied_fit(data, lambda r: r.tie("phases.1.cell.c", "phases.1.cell.a", scale=1.05),
                   [aluminium(0.3), K.tetragonal()])
    solution = rx.solve_magnetic(
        ref, data, phase=1, sites=["Mn1"], ion="Mn3+", k=HALF,
        plan=rx.RefinementPlan(closing_window_tol=None, stages=[rx.Stage("all", [
            "phases.*.scale", "instrument.background.c*", "phases.1.cell.*",
            "phases.*.atoms.*.moment.dof*"])]))
    fits = [t._result for t in solution.trials] + [r.result_ for r in references]
    assert len(fits) > len(solution.trials)
    for result in fits:
        assert "phases.1.parent_cell.cell.a" in result.stages[-1].freed
    assert not [c for c in solution.caveats if "phases.1.cell" in c]


@pytest.mark.xdist_group("solve-keeps-ties-k")
@pytest.mark.parametrize("target, source", [(0, 1), (1, 0)])
def test_a_tie_on_the_scale_is_restated_for_the_doubled_cell(
        doubled, references, target, source):
    """F of the doubled cell doubles, so its scale is a quarter of the
    parent's, and the ratio the caller tied is that of the parent's scale."""
    data, truth = doubled
    ratio = {(0, 1): 0.3, (1, 0): 1 / 0.3}[target, source]
    ref = tied_fit(data, lambda r: r.tie(f"phases.{target}.scale",
                                         f"phases.{source}.scale", scale=ratio),
                   [aluminium(0.3), K.tetragonal()])
    fitted = ref.fitted_structure.phases
    assert fitted[target].scale.value == pytest.approx(ratio * fitted[source].scale.value)
    solution = rx.solve_magnetic(ref, data, phase=1, sites=["Mn1"], ion="Mn3+", k=HALF)
    assert solution.verdict == "solved", solution.reason
    assert solution.best.bns_number == truth.bns_number
    for model in [t._structure for t in solution.trials] + [r.fitted_structure
                                                            for r in references]:
        al, mn = model.phases
        parent_scale = {0: al.scale.value, 1: 4 * mn.scale.value}
        assert parent_scale[target] == pytest.approx(ratio * parent_scale[source], rel=1e-9)
        assert mn.scale.value != fitted[1].scale.value / 4      # it refined


@pytest.mark.xdist_group("solve-keeps-ties-k")
@pytest.mark.parametrize("nuclear", ["parent", "magnetic"])
def test_a_tied_b_holds_on_every_child_atom(doubled, nuclear):
    data, truth = doubled
    ref = tied_fit(data, lambda r: r.tie_equal(["phases.1.atoms.*.biso"]),
                   [aluminium(0.3), K.tetragonal()])
    solution = rx.solve_magnetic(ref, data, phase=1, sites=["Mn1"], ion="Mn3+",
                                 k=HALF, nuclear_group=nuclear)
    assert solution.verdict != "nothing to solve", solution.reason
    refined = [t for t in solution.trials if t.status == "refined"]
    assert refined
    for trial in refined:
        assert len({a.biso.value for a in trial._structure.phases[1].atoms}) == 1


# ---------------------------------------------------------------------------
# what cannot be carried, and what is not one pattern's fit
# ---------------------------------------------------------------------------
def strained() -> Phase:
    parent = K.tetragonal()
    return parent.model_copy(update={
        "microstrain": rx.StephensStrain.isotropic(500.0, parent.cell)})


def two_on_the_diagonal() -> Phase:
    """In a tetragonal parent (x, x, z) moves along [1 1 0]; the child of a k
    that lowers the class gives the atom x and y of its own."""
    parent = K.tetragonal()
    return parent.model_copy(update={"atoms": [
        *parent.atoms, S._atom("O2", "O", (0.2, 0.2, 0.0)),
        S._atom("F2", "F", (0.3, 0.3, 0.5))]})


#: parent, k, tie, what moves its rows, why the child cannot state it
UNSTATED = {
    "microstrain": (strained, HALF, "phases.0.microstrain.dof.1",
                    "phases.0.microstrain.dof.0", "phases.0.microstrain.dof.*",
                    "one coefficient becomes several"),
    "mixed": (two_on_the_diagonal, (0, "1/2", 0), "phases.0.atoms.F2.dof.0",
              "phases.0.atoms.O2.dof.0", "phases.0.atoms.*.dof.*",
              "mixes several of F2")}


def unstated(case):
    """A nuclear fit with a tie a k ≠ 0 child cannot state, and its pattern."""
    factory, k, target, source, _glob, _why = UNSTATED[case]
    parent = factory()
    child = next(c for c in (built(parent, k, c) for c in
                             candidates("P 4/m m m", (0.0, 0.0, 0.0), k)) if c is not None)
    data = pattern([child])

    def fitted(tie=lambda ref: ref.tie(target, source)):
        return tied_fit(data, tie, [factory()])
    return fitted, data, dict(sites=["Mn1"], ion="Mn3+", k=k)


def built(parent, k, candidate):
    try:
        return M._supercell(parent, candidate, species=["Mn1"], ions={"Mn1": "Mn3+"},
                            magnitude=3.0, nuclear_group="parent")[0].phase
    except ValueError:
        return None


def unnamed() -> Phase:
    """The tetragonal parent, its group given by its operations alone."""
    return K.tetragonal().model_copy(update={"symmetry_operations": [
        op.triplet() for op in gemmi.SpaceGroup("P 4/m m m").operations()]})


@pytest.fixture
def no_fit(monkeypatch):
    """From its call on, no fit may run and, with ``classes``, none be built."""
    def reached(*_a, **_k):
        raise AssertionError("the solve went on before the refusal")

    def forbid(classes=False):
        monkeypatch.setattr(M, "_fit", reached)
        if classes:
            monkeypatch.setattr(M._isotropy, "candidates", reached)
    return forbid


@pytest.mark.parametrize("case", UNSTATED)
@pytest.mark.parametrize("plan", [None, "another atom"])
def test_an_unstated_tie_no_stage_moves_holds_as_it_stands(
        case, plan, references, monkeypatch):
    """The answer is that of the same solve told of no tie, and the tied rows
    keep the nuclear fit's values in every trial and reference."""
    fitted, data, kw = unstated(case)
    if plan is not None:
        kw["plan"] = rx.RefinementPlan(closing_window_tol=None, stages=[rx.Stage("all", [
            "phases.*.scale", "instrument.background.c*",
            "phases.*.atoms.*.moment.dof*", "phases.0.atoms.O2.dof.0"])])
    target = UNSTATED[case][2]
    ref = fitted()
    solution = rx.solve_magnetic(ref, data, **kw)
    seen = list(references)
    assert solution.verdict == "solved", solution.reason
    assert [c for c in solution.caveats if f"tie {target} = " in c
            and "it holds, at the nuclear fit's values" in c]
    monkeypatch.setattr(M, "declared_ties", lambda _refinement: T.CarriedTies())
    free = rx.solve_magnetic(ref, data, **kw)
    assert [(t.class_index, t.delta_bic, t.rwp, [m.magnitude for m in t.moments])
            for t in solution.trials] == [
           (t.class_index, t.delta_bic, t.rwp, [m.magnitude for m in t.moments])
            for t in free.trials]

    # the rows the tie is about, where the parent as the nuclear fit left it
    # has them in the magnetic cell: so the tie holds in every fitted model
    def rows(phase):
        strain = phase.microstrain
        return [v for a in phase.atoms[3:] for v in (a.x.value, a.y.value, a.z.value)] + (
            [] if strain is None else [getattr(strain, n).value for n in type(strain).model_fields
                                       if n.startswith("s")])
    fits = [t._structure for t in solution.trials if t.status == "refined"]
    assert fits and seen
    want = [rows(p) for p in (built(ref.fitted_structure.phases[0], kw["k"], c) for c in
                              candidates("P 4/m m m", (0.0, 0.0, 0.0), kw["k"])) if p]
    for model in fits + [r.fitted_structure for r in seen]:
        assert any(rows(model.phases[0]) == pytest.approx(w, rel=1e-12) for w in want)


@pytest.mark.parametrize("case", UNSTATED)
@pytest.mark.parametrize("how", ["plan", "vary target", "vary source", "one child row"])
def test_an_unstated_tie_a_row_of_which_moves_is_refused_by_name(case, how, no_fit):
    """Before any fit, with the tie, the reason and what moves it."""
    _factory, _k, target, source, glob, why = UNSTATED[case]
    fitted, data, kw = unstated(case)
    ref = fitted()
    if how.startswith("vary"):
        if how == "vary target":
            # a tied row takes no setting of its own, and its source moves both
            source = UNSTATED[case][3]
        ref.set_vary(source, True)
        said_moves = "is set to refine (vary=True)"
    else:
        # on the magnetic cell alone: the parent has no atom 6
        named = {"plan": glob, "one child row": {
            "microstrain": "phases.0.microstrain.dof.2",
            "mixed": "phases.0.atoms.F2_2.dof.0"}[case]}[how]
        kw["plan"] = rx.RefinementPlan(closing_window_tol=None, stages=[
            rx.Stage("scale", ["phases.*.scale", "phases.*.atoms.*.moment.dof*"]),
            rx.Stage("mine", ["phases.*.scale", "phases.*.atoms.*.moment.dof*", named])])
        said_moves = "stage 'mine' moves phases.0."
    # what the parent's own rows tell is read before any class is built
    no_fit(classes=case == "microstrain" and how != "one child row")
    with pytest.raises(T.TieNotCarried) as refusal:
        rx.solve_magnetic(ref, data, **kw)
    said = str(refusal.value)
    assert f"ties {target} = 1·{UNSTATED[case][3]}" in said
    assert why in said and said_moves in said
    assert f"untie({target!r})" in said


@pytest.mark.parametrize("drives_b", [False, True])
def test_an_unstated_tie_to_a_variable_is_read_through_what_else_it_drives(
        drives_b, no_fit):
    """The package plan frees a variable with a row it names, here a B."""
    fitted, data, kw = unstated("microstrain")

    def tie(ref):
        value = ref.structure.phases[0].microstrain.s400.value
        ref.add_variable("s", value)
        ref.tie("phases.0.microstrain.dof.0", "vars.s")
        if drives_b:
            ref.tie("phases.0.atoms.O1.biso", "vars.s", scale=0.4 / value)
    ref = fitted(tie)
    if not drives_b:
        assert rx.solve_magnetic(ref, data, **kw).verdict == "solved"
        return
    no_fit()
    with pytest.raises(T.TieNotCarried, match=r"stage 'all' moves vars\.s"):
        rx.solve_magnetic(ref, data, **kw)


def test_a_tied_cell_of_an_unnamed_group_stands_where_the_cell_is_held(no_fit):
    """``tie_to_parent`` holds the cell the package plan would refine."""
    parent = K.tetragonal()
    child = built(parent, HALF, candidates("P 4/m m m", (0.0, 0.0, 0.0), HALF)[0])
    data = pattern([child])
    ref = tied_fit(data, lambda r: r.tie("phases.0.cell.c", "phases.0.cell.a", scale=1.05),
                   [unnamed()])
    kw = dict(sites=["Mn1"], ion="Mn3+", k=HALF)
    solution = rx.solve_magnetic(ref, data, tie_to_parent=True, **kw)
    assert solution.verdict == "solved", solution.reason
    for trial in solution.trials:
        cell = trial._structure.phases[0].cell
        assert cell.c.value == pytest.approx(2 * 1.05 * cell.a.value, abs=1e-9)
    no_fit()
    with pytest.raises(T.TieNotCarried, match=r"by name, and stage 'all' moves "
                                              r"phases\.0\.cell\.a"):
        rx.solve_magnetic(ref, data, **kw)


@pytest.mark.parametrize("drives_b", [False, True])
def test_a_held_cell_tied_to_a_variable_stands_unless_the_variable_moves(drives_b, no_fit):
    """The package plan frees the variable for a row it names, and the held
    cell is none; a B that follows the variable is one."""
    child = built(K.tetragonal(), HALF, candidates("P 4/m m m", (0.0, 0.0, 0.0), HALF)[0])
    data = pattern([child])

    def tie(ref):
        ref.add_variable("c", 4.2)
        ref.tie("phases.0.cell.c", "vars.c")
        if drives_b:
            ref.tie("phases.0.atoms.O1.biso", "vars.c", scale=0.1)
    ref = tied_fit(data, tie, [unnamed()])
    kw = dict(sites=["Mn1"], ion="Mn3+", k=HALF, tie_to_parent=True)
    if drives_b:
        no_fit()
        with pytest.raises(T.TieNotCarried, match=r"stage 'all' moves vars\.c"):
            rx.solve_magnetic(ref, data, **kw)
        return
    solution = rx.solve_magnetic(ref, data, **kw)
    assert solution.verdict == "solved", solution.reason
    for trial in solution.trials:
        assert trial._structure.phases[0].cell.c.value == pytest.approx(8.4, abs=1e-12)
        assert "vars.c" not in [p for st in trial._result.stages for p in st.freed]


def test_a_tied_cell_of_an_unnamed_group_stands_in_a_fallback_class():
    """A class stated under the magnetic group's nuclear part holds its cell."""
    parent, k = K.tetragonal(), (0, "1/2", 0)
    child = next(c for c in (built(parent, k, x) for x in
                             candidates("P 4/m m m", (0.0, 0.0, 0.0), k)) if c is not None)
    data = pattern([child])
    ref = tied_fit(data, lambda r: r.tie("phases.0.cell.c", "phases.0.cell.a", scale=1.05),
                   [unnamed()])
    solution = rx.solve_magnetic(ref, data, sites=["Mn1"], ion="Mn3+", k=k)
    assert solution.verdict == "solved", solution.reason
    want = sorted(ref.fitted_structure.phases[0].cell.lengths_angles()[:3])
    for trial in solution.trials:
        got = sorted(trial._structure.phases[0].cell.lengths_angles()[:3])
        assert got[:1] + got[2:] == pytest.approx([want[0], 2 * want[0]], rel=1e-9)
    said = [d.message for d in solution.diagnostics] + list(solution.caveats)
    assert not [m for m in said if "a tie of the nuclear fit moves it" in m]


def orthorhombic_solve(tie, plan, **kw):
    """A solve at k = (0, 0, 1/2) of a P m m 2 parent whose true b is 4.41, tied at 4.4."""
    truth = orthorhombic()
    truth.cell.b.value = 4.41
    child = built(truth, HALF, candidates(truth.space_group, (0.0, 0.0, 0.1), HALF)[0])
    data = pattern([child])
    ref = tied_fit(data, tie, [orthorhombic()], plan=rx.RefinementPlan(
        closing_window_tol=None, stages=[rx.Stage("n", [
            "phases.*.scale", "instrument.background.c*", "phases.*.cell.a",
            "phases.*.cell.c"])]))
    return lambda: rx.solve_magnetic(
        ref, data, sites=["Mn1"], ion="Mn3+", k=HALF, plan=rx.RefinementPlan(
            closing_window_tol=None, stages=[rx.Stage("all", [
                "phases.*.scale", "instrument.background.c*",
                "phases.*.atoms.*.moment.dof*", *plan])]), **kw)


def test_a_formula_tie_on_a_cell_length_is_refused_in_plain_words(no_fit):
    """Dropped, the length refined while the caveat said that nothing moved it."""
    def tie(ref):
        ref.add_variable("b", 4.4)
        ref.tie("phases.0.cell.b", expression="b")
    solve = orthorhombic_solve(tie, ["phases.*.cell.*"])
    no_fit()
    with pytest.raises(T.TieNotCarried, match=r"a linear tie can, and stage 'all' moves "
                                              r"phases\.0\.parent_cell\.cell\.b"):
        solve()


@pytest.mark.parametrize("glob", ["phases.0.cell.*", "phases.?.cell.*", "phases.0.c*"])
def test_any_spelling_of_the_tied_cell_reaches_the_parents(glob):
    solution = orthorhombic_solve(
        lambda r: r.tie("phases.0.cell.b", "phases.0.cell.a", scale=1.1), [glob])()
    for trial in solution.trials:
        freed = trial._result.stages[-1].freed
        assert {"phases.0.parent_cell.cell.a", "phases.0.parent_cell.cell.c"} <= set(freed)


@pytest.mark.parametrize("budget", [1, 100])
def test_a_continued_fit_keeps_what_the_plan_fixed(budget):
    """A fit that runs out of iterations is continued: it freed again what the
    stage's ``turn_off`` had fixed, and the tie broke by a factor of 0.7."""
    fitted, data, kw = unstated("microstrain")
    strain = "phases.*.microstrain.dof.*"
    ref = fitted()
    solution = rx.solve_magnetic(ref, data, **kw, plan=rx.RefinementPlan(
        closing_window_tol=None, stages=[rx.Stage("all", [
            "phases.*.scale", "instrument.background.c*",
            "phases.*.atoms.*.moment.dof*", strain], turn_off=[strain], max_iter=budget)]))
    before = ref.fitted_structure.phases[0].microstrain
    for trial in solution.trials:
        after = trial._structure.phases[0].microstrain
        assert after.s400.value == pytest.approx(before.s400.value, rel=1e-12)
        assert after.s220.value == pytest.approx(before.s220.value, rel=1e-12)


def test_an_axial_tie_made_in_a_later_stage_is_seen(no_fit):
    """H/L follows S/L from the second stage on, and S/L is free from the first."""
    fitted, data, kw = unstated("microstrain")

    def tie(ref):
        ref.tie("phases.0.microstrain.dof.0", "instrument.geometry.axial_hl",
                scale=1.0, offset=ref.structure.phases[0].microstrain.s400.value)
    ref = fitted(tie)
    common = ["phases.*.scale", "instrument.background.c*", "phases.*.atoms.*.moment.dof*"]
    no_fit()
    with pytest.raises(T.TieNotCarried, match=r"stage 'two' moves .*axial_hl"):
        rx.solve_magnetic(ref, data, **kw, plan=rx.RefinementPlan(
            closing_window_tol=None, stages=[
                rx.Stage("one", [*common, "instrument.geometry.axial_sl"]),
                rx.Stage("two", common, tie_axial_ratios="auto")]))


def test_a_cell_the_trials_hold_stands_whatever_its_setting():
    """And a refusal names the row the caller set."""
    parent = K.tetragonal()
    child = built(parent, HALF, candidates("P 4/m m m", (0.0, 0.0, 0.0), HALF)[0])
    data = pattern([child])
    ref = tied_fit(data, lambda r: r.tie("phases.0.cell.c", "phases.0.cell.a", scale=1.05),
                   [unnamed()])
    ref.set_vary("phases.0.cell.a", True)
    kw = dict(sites=["Mn1"], ion="Mn3+", k=HALF)
    assert rx.solve_magnetic(ref, data, tie_to_parent=True, **kw).verdict == "solved"
    with pytest.raises(T.TieNotCarried, match=r"phases\.0\.cell\.a is set to refine"):
        rx.solve_magnetic(ref, data, **kw)


def test_a_wavelength_freed_after_the_cell_is_fixed_moves_what_follows_it(no_fit):
    """A free cell keeps λ from being a column, so the rows that follow λ stand
    still while both are asked for together."""
    fitted, data, kw = unstated("microstrain")
    wave = "instrument.source.lines.0.wavelength"

    def tie(ref):
        value = ref.instrument.source.lines[0].wavelength.value
        ref.add_variable("v", value)
        ref.tie("vars.v", wave)
        ref.tie("phases.0.microstrain.dof.0", "vars.v",
                scale=ref.structure.phases[0].microstrain.s400.value / value)
    ref = fitted(tie)
    rows = ["phases.*.scale", "instrument.background.c*", "phases.*.atoms.*.moment.dof*"]
    plan = rx.RefinementPlan(closing_window_tol=None, stages=[
        rx.Stage("cell", [*rows, "phases.*.cell.*"]),
        rx.Stage("fixed", rows, turn_off=["phases.*.cell.*"]),
        rx.Stage("wave", [*rows, wave])])
    no_fit(classes=True)
    with pytest.raises(T.TieNotCarried, match="stage 'wave' moves"):
        rx.solve_magnetic(ref, data, plan=plan, **kw)


@pytest.mark.parametrize("named, held, vary", [
    (False, False, False), (True, False, False), (False, True, False),
    (True, True, False), (True, True, True)])
def test_a_tie_only_the_cell_could_move_stands_where_the_cell_is_held(
        named, held, vary, no_fit):
    """Read per class: with the cell free the microstrain that follows it moves."""
    def parent(named):
        phase = K.tetragonal() if named else unnamed()
        return phase.model_copy(update={
            "microstrain": rx.StephensStrain.isotropic(500.0, phase.cell)})
    child = built(parent(True), HALF, candidates("P 4/m m m", (0.0, 0.0, 0.0), HALF)[0])
    data = pattern([child])

    def tie(ref):
        source, strain = "phases.0.cell.a", ref.structure.phases[0].microstrain
        value = ref.structure.phases[0].cell.a.value
        if not named:                       # through a variable, cell and all
            source, value = "vars.c", ref.structure.phases[0].cell.c.value
            ref.add_variable("c", value)
            ref.tie("phases.0.cell.c", source)
        ref.tie("phases.0.microstrain.dof.0", source, scale=strain.s400.value / value)
    ref = tied_fit(data, tie, [parent(named)])
    if vary:
        ref.set_vary("phases.0.cell.a", True)
    kw = dict(sites=["Mn1"], ion="Mn3+", k=HALF, tie_to_parent=held)
    if not held:
        no_fit()
        with pytest.raises(T.TieNotCarried, match="tie_to_parent=True, which holds it"
                           if named else "stage 'all' moves"):
            rx.solve_magnetic(ref, data, **kw)
        return
    solution = rx.solve_magnetic(ref, data, **kw)
    assert solution.verdict == "solved", solution.reason
    assert any("phases.0.microstrain.dof.0" in c and "it holds, at" in c
               for c in solution.caveats)
    want = ref.structure.phases[0].cell.lengths_angles()
    for trial in solution.trials:
        got = trial._structure.phases[0].cell.lengths_angles()
        assert (got[0], got[2]) == pytest.approx((want[0], 2 * want[2]), rel=1e-12)


def site(symbol, lengths, beta, atoms) -> Phase:
    cell = S._cell(*lengths)
    cell.beta.value = beta
    return Phase(name=symbol, space_group=symbol, cell=cell,
                 atoms=[S._atom(*a) for a in atoms])


def test_the_rounding_floor_sits_in_an_empty_gap(monkeypatch):
    """Nothing lies between 1e-12 and 1e-3: either floor reads the same maps."""
    parents = [
        S.perovskite(), hexagonal(),
        site("I 4/m m m", (4, 4, 12), 90, [("Mn1", "Mn", (0, 0, .1423)),
                                          ("O1", "O", (.2137, .2137, 0))]),
        site("C 2/c", (9.1, 8.7, 5.3), 105, [("Mn1", "Mn", (0, .1371, .25)),
                                            ("O1", "O", (.1213, .0917, .1431))]),
        site("C m c m", (3.9, 10, 7), 90, [("Mn1", "Mn", (0, .1371, .25)),
                                          ("O1", "O", (0, .3713, .0531))]),
        site("P 42/m n m", (4.6, 4.6, 3), 90, [("Mn1", "Mn", (0, 0, 0)),
                                              ("O1", "O", (.3051, .3051, 0))])]
    n = 0
    for parent in parents:
        metal = next(a for a in parent.atoms if a.label == "Mn1")
        at = (metal.x.value, metal.y.value, metal.z.value)
        # 2k has to be a point of the centred cell's reciprocal lattice
        for k in {"P": (HALF, ("1/2", "1/2", 0), (0, "1/2", 0)),
                  "I": (("1/2", "1/2", 0), ("1/2", 0, "1/2")),
                  "C": (HALF, ("1/2", "1/2", 0))}[parent.space_group[0]]:
            for candidate in candidates(parent.space_group, at, k)[:2]:
                for route in ("parent", "magnetic"):
                    try:
                        statement = M._supercell(
                            parent, candidate, species=["Mn1"], ions={"Mn1": "Mn3+"},
                            magnitude=3.0, nuclear_group=route)[0]
                    except ValueError:
                        continue            # this route cannot state the class
                    for i, (j, _coset) in enumerate(statement.site_map):
                        monkeypatch.setattr(T, "_ROUNDING", 1e-12)
                        found = np.abs(T._child_dof_map(parent, j, statement, i))
                        n += 1
                        if found.size:
                            found = found / max(found.max(), 1e-300)
                            assert not ((found > 1e-12) & (found < 1e-3)).any()
    assert n > 100


def test_a_displacement_the_childs_site_forbids_is_refused():
    """P 4 m m leaves z of the origin free; P 4/m m m fixes it."""
    parent = K.tetragonal().model_copy(update={"space_group": "P 4 m m"})
    j = next(j for j, a in enumerate(parent.atoms) if a.label == "Mn1")
    statement = SimpleNamespace(transform="a,b,c;0,0,0", phase=K.tetragonal())
    with pytest.raises(ValueError, match="does not allow the displacement"):
        T._child_dof_map(parent, j, statement, j)


def test_a_joint_refinement_is_refused_by_name():
    data = pattern([S.perovskite()])
    joint = rx.JointRefinement(rx.Structure(phases=[S.perovskite()]),
                               [S.neutron(), S.neutron()])
    joint.fit([data, data], plan=rx.RefinementPlan(stages=[
        rx.Stage("scale", ["phases.*.scale", "instrument.background.c*"])]))
    with pytest.raises(TypeError, match="is a JointRefinement.*rietx.Refinement"):
        rx.solve_magnetic(joint, data, **KW)


def test_a_result_in_place_of_the_refinement_is_refused_by_name():
    data = pattern([S.perovskite()])
    ref = rx.Refinement(rx.Structure(phases=[S.perovskite()]), S.neutron())
    result = ref.fit(data, plan=PLAN)
    with pytest.raises(TypeError, match="solve_magnetic got RefinementResult: "
                                        "pass the Refinement that ran the fit"):
        rx.solve_magnetic(result, data, **KW)


# ---------------------------------------------------------------------------
# a variable set to refine that no stage frees
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("plan", [None, "names the row"])
def test_a_variable_set_to_refine_that_no_stage_frees_is_one_error(plan, no_fit):
    """Every class would refuse it in turn, and the verdict read "none of the 2
    candidate classes could be stated".  A stage that names the tied row does
    not free the variable, as in any fit."""
    ref = rx.Refinement(rx.Structure(phases=[S.perovskite()]), S.neutron())
    ref.add_variable("w", 0.05, vary=True, min=0.0)
    ref.tie("phases.0.lor_size", "vars.w")
    data = pattern([S.perovskite()])
    ref.fit(data, plan=rx.RefinementPlan(stages=[
        *PLAN.stages, rx.Stage("size", ["vars.w"])], closing_window_tol=None))
    stages = None if plan is None else rx.RefinementPlan(stages=[
        rx.Stage("all", ["phases.*.atoms.*.moment.dof*", "phases.*.scale",
                         "phases.*.lor_size"])])
    no_fit(classes=True)
    with pytest.raises(ValueError, match="vars.w is set to refine") as said:
        rx.solve_magnetic(ref, data, plan=stages, **KW)
    text = str(said.value)
    assert "phases.0.lor_size" in text
    assert "set_vary('vars.w', None)" in text and "plan=" in text
    assert ("built-in" in text) is (plan is None)


@pytest.mark.parametrize("fix", ["plan", "undecided"])
def test_what_that_error_advises_lets_the_solve_run(fix):
    ref = rx.Refinement(rx.Structure(phases=[S.perovskite()]), S.neutron())
    ref.add_variable("w", 0.05, vary=True, min=0.0)
    ref.add_variable("unused", 1.0, vary=True)     # nothing follows it
    ref.tie("phases.0.lor_size", "vars.w")
    data = pattern([magnetic_perovskite(3.0)])
    plan = rx.RefinementPlan(stages=[*PLAN.stages, rx.Stage(
        "size", ["vars.*"])], closing_window_tol=None)
    ref.fit(data, plan=plan)
    kw = {}
    if fix == "plan":
        kw["plan"] = rx.RefinementPlan(stages=[rx.Stage(
            "all", ["phases.*.atoms.*.moment.dof*", "phases.*.scale",
                    "instrument.background.c*", "vars.w"])], closing_window_tol=None)
    else:
        ref.set_vary("vars.w", None)
    solution = rx.solve_magnetic(ref, data, **kw, **KW)
    assert solution.verdict == "solved", solution.reason
    held = ref.fitted_structure.phases[0].lor_size.value
    for trial in solution.trials:
        now = trial._structure.phases[0].lor_size.value
        assert (now == held) is (fix == "undecided")


# ---------------------------------------------------------------------------
# a tie on the cell under nuclear_group="magnetic"
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("case", ["tied", "untied", "tied, parent", "tied, held",
                                  "tied, a plan that frees it"])
def test_a_tied_cell_keeps_the_parents_shape_and_the_solve_says_so(case):
    """Class 51.298's P m m m refines a and b apart under
    ``nuclear_group="magnetic"``.  With a and c tied the child's cell is the
    parent's carried over, whose a and b are one number."""
    truth = candidates("P 4/m m m", (0.0, 0.0, 0.0), HALF)[0]
    child = magnetic_supercell(K.tetragonal(), truth, magnetic_species=["Mn1"],
                               ion={"Mn1": "Mn3+"}, magnitude=3.0).phase
    data = pattern([child])
    ref = rx.Refinement(rx.Structure(phases=[K.tetragonal()]), S.neutron())
    if case != "untied":
        ref.add_variable("v", 4.0)
        ref.tie("phases.0.cell.a", "vars.v")
        ref.tie("phases.0.cell.c", "vars.v", scale=1.05)
    ref.fit(data, plan=rx.RefinementPlan(stages=[rx.Stage("cell", [
        "phases.*.scale", "instrument.background.c*", "phases.*.cell.*",
        "vars.*"])], closing_window_tol=None))
    kw = {}
    if case == "tied, a plan that frees it":
        kw["plan"] = rx.RefinementPlan(stages=[rx.Stage("all", [
            "phases.*.atoms.*.moment.dof*", "phases.*.scale",
            "instrument.background.c*", "vars.*",
            "phases.*.parent_cell.strain.*"])], closing_window_tol=None)
    solution = rx.solve_magnetic(
        ref, data, sites=["Mn1"], ion="Mn3+", k=HALF,
        nuclear_group="parent" if case == "tied, parent" else "magnetic",
        tie_to_parent=case == "tied, held", **kw)
    assert solution.trials
    apart = {t.class_index: abs(t._structure.phases[0].cell.a.value
                                - t._structure.phases[0].cell.b.value) > 1e-9
             for t in solution.trials}
    said = [c for c in solution.caveats if "own lattice strain" in c]
    if case == "tied":
        assert not any(apart.values())
        assert len(said) == 1 and "phases.0.cell.a, phases.0.cell.c" in said[0]
        assert "untie" in said[0]
    else:
        assert not said
        assert any(apart.values()) is (case in ("untied", "tied, a plan that frees it"))


@pytest.mark.parametrize("k, bns, tied_alone", [
    (HALF, "51.298", True), ((0, "1/2", "1/2"), "67.509", False)])
def test_only_a_strain_the_tie_takes_away_is_named(k, bns, tied_alone):
    """A child whose axes are not conventional for its group has no cell of its
    own: the parent's states it with no tie either."""
    candidate = next(c for c in candidates("P 4/m m m", (0.0, 0.0, 0.0), k)
                     if c.bns_number == bns)

    def state(parent_cell):
        return magnetic_supercell(K.tetragonal(), candidate, magnetic_species=["Mn1"],
                                  ion={"Mn1": "Mn3+"}, nuclear_group="magnetic",
                                  parent_cell=parent_cell)
    assert (state(None).phase.parent_cell is None) is tied_alone
    assert len(state(True).phase.parent_cell.strain) == 1
    assert T.strain_a_tied_cell_holds(state(True), 2) == (
        ["phases.2.parent_cell.strain.0"] if tied_alone else [])
    assert T.strain_a_tied_cell_holds(state(None), 2) == []


def tied_cell_fit() -> tuple:
    """A fit whose a and c follow ``vars.v``, on a k = (0, 0, 1/2) pattern."""
    child = magnetic_supercell(
        K.tetragonal(), candidates("P 4/m m m", (0.0, 0.0, 0.0), HALF)[0],
        magnetic_species=["Mn1"], ion={"Mn1": "Mn3+"}, magnitude=3.0).phase
    data = pattern([child])
    ref = rx.Refinement(rx.Structure(phases=[K.tetragonal()]), S.neutron())
    ref.add_variable("v", 4.0)
    ref.tie("phases.0.cell.a", "vars.v")
    ref.tie("phases.0.cell.c", "vars.v", scale=1.05)
    ref.fit(data, plan=rx.RefinementPlan(stages=[rx.Stage("cell", [
        "phases.*.scale", "instrument.background.c*", "vars.*"])],
        closing_window_tol=None))
    return ref, data


@pytest.mark.parametrize("cell_rows, moves", [
    ([], False), (["phases.*.cell.c"], False), (["vars.*"], True),
    (["phases.*.cell.*", "vars.v"], True)])
def test_the_strain_is_named_where_the_tied_cell_refines(cell_rows, moves):
    """A plan that leaves the cell where the nuclear fit put it took no strain
    away; one that refines it through its variable did."""
    ref, data = tied_cell_fit()
    solution = rx.solve_magnetic(
        ref, data, sites=["Mn1"], ion="Mn3+", k=HALF, nuclear_group="magnetic",
        plan=rx.RefinementPlan(stages=[rx.Stage("all", [
            "phases.*.atoms.*.moment.dof*", "phases.*.scale",
            "instrument.background.c*", *cell_rows])], closing_window_tol=None))
    before = ref.fitted_structure.phases[0].cell.a.value
    assert all((t._structure.phases[0].cell.a.value != before) is moves
               for t in solution.trials)
    assert any("own lattice strain" in c for c in solution.caveats) is moves


def test_a_fallback_class_with_a_tied_cell_is_told_what_its_own_group_would_free():
    """The fallback holds the strain on purpose, so the caveat on a tie does not
    speak there, and its way out does not promise a cell of the class's own."""
    ref, data = tied_cell_fit()
    solution = rx.solve_magnetic(ref, data, sites=["Mn1"], ion="Mn3+",
                                 k=("1/2", 0, 0))
    texts = [*solution.caveats, *(d.message for d in solution.diagnostics)]
    assert not any("own lattice strain" in c for c in texts)
    said = [c for c in texts if "nuclear_group='magnetic' " in c and "refine" in c]
    assert len(said) >= 2
    assert all("as far as the nuclear fit's tie on it allows" in c for c in said)


def test_an_idle_variable_beside_a_wavelength_set_to_refine_is_still_one_error(no_fit):
    """The nuclear table refuses that wavelength beside a free cell; a trial
    that holds its cell does not, so the variable has to be named here."""
    ref = rx.Refinement(rx.Structure(phases=[K.tetragonal()]), S.neutron())
    ref.add_variable("w", 0.05, vary=True, min=0.0)
    ref.tie("phases.0.lor_size", "vars.w")
    data = pattern([K.tetragonal()])
    ref.fit(data, plan=rx.RefinementPlan(stages=[
        *PLAN.stages, rx.Stage("size", ["vars.w"])], closing_window_tol=None))
    ref.set_vary("instrument.source.lines.0.wavelength", True)
    no_fit(classes=True)
    with pytest.raises(ValueError, match="vars.w is set to refine"):
        rx.solve_magnetic(
            ref, data, sites=["Mn1"], ion="Mn3+", k=HALF, tie_to_parent=True,
            plan=rx.RefinementPlan(stages=[rx.Stage("all", [
                "phases.*.atoms.*.moment.dof*", "phases.*.scale", "phases.*.cell.*",
                "instrument.source.lines.0.wavelength"])]))
