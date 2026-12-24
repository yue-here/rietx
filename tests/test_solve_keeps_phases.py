"""``solve_magnetic`` solves the model and the pattern the nuclear fit was made on (#2485, #2467).

Every phase of the nuclear fit is in the nuclear reference and in every trial,
at its own index, refined alike in all of them.  Before, each was built from
the magnetic phase alone, so an impurity's peaks were misfit that swamped a
small moment: #2485's pattern came back "nothing to solve".  And ``data`` is
compared with the pattern that fit used before any class is built.

Synthetic throughout: the perovskite and tetragonal phases of
``test_magnetic_solve`` and ``test_magnetic_k_trials`` with a cubic impurity
beside them.
"""

from __future__ import annotations

import numpy as np
import pytest

import rietx as rx
from rietx.crystallography.magnetic.isotropy import candidates
from rietx.crystallography.magnetic.supercell import magnetic_supercell
from rietx.schemas.common import Parameter
from rietx.schemas.structure import Phase
from tests import test_magnetic_k_trials as K
from tests import test_magnetic_solve as S

#: a moment small enough that #2485's dropped phase hid it
SMALL = 0.3


def aluminium(scale: float) -> Phase:
    return Phase(name="Al", space_group="F m -3 m", cell=S._cell(4.05, 4.05, 4.05),
                 scale=Parameter(value=scale),
                 atoms=[S._atom("Al1", "Al", (0.0, 0.0, 0.0))])


def pattern(truth, *, seed=1) -> rx.PatternData:
    y = np.asarray(rx.Refinement(rx.Structure(phases=truth), S.neutron())
                   .predict(S.GRID)) + 40.0
    y = y + np.random.default_rng(seed).normal(scale=np.sqrt(np.maximum(y, 1.0)))
    return rx.PatternData(two_theta=S.GRID.tolist(), intensity=y.tolist())


def fitted(model, data, **kw) -> rx.Refinement:
    ref = rx.Refinement(rx.Structure(phases=model), S.neutron())
    ref.fit(data, plan=S.NUCLEAR_PLAN, **kw)
    return ref


def magnetic_perovskite(mu: float) -> Phase:
    truth = S.candidate_named("P n m a", S.MN_SITE, (0, 0, 0), S.A_TYPE_BNS)
    return S.stated(S.perovskite, truth, (mu, 0.0, 0.0))


KW = dict(sites=["Mn1"], ion="Mn3+", k=(0, 0, 0))


@pytest.fixture(scope="module")
def with_impurity():
    """#2485's pattern: a 0.3 μ_B perovskite beside aluminium, both in the fit.
    **Consumers carry** ``@pytest.mark.xdist_group("solve-keeps-phases")``."""
    data = pattern([magnetic_perovskite(SMALL), aluminium(1.0)])
    return fitted([S.perovskite(), aluminium(1.0)], data), data


# ---------------------------------------------------------------------------
# #2485: every phase of the nuclear fit is in every fit of the solve
# ---------------------------------------------------------------------------


@pytest.mark.xdist_group("solve-keeps-phases")
def test_a_small_moment_beside_an_impurity_solves(with_impurity):
    ref, data = with_impurity
    solution = rx.solve_magnetic(ref, data, **KW)

    assert solution.verdict == "solved", solution.reason
    assert solution.best.bns_number == S.A_TYPE_BNS
    row = solution.best.moments[0]
    assert abs(row.magnitude - SMALL) < 3 * row.esd
    # the reference is the nuclear fit's own model: one phase short, it read
    # 10.49 against the fit's 3.00
    assert solution.nuclear_gof == pytest.approx(ref.result_.statistics.gof, rel=0.01)
    for trial in solution.trials:
        assert [p.name for p in trial._structure.phases] == ["perovskite", "Al"]
        rows = {p.path: p for p in trial._result.parameters}
        assert rows["phases.1.scale"].vary and rows["phases.1.cell.a"].vary


@pytest.mark.xdist_group("solve-keeps-phases")
def test_an_impurity_and_no_moment_is_nothing_to_solve():
    data = pattern([S.perovskite(), aluminium(1.0)])
    solution = rx.solve_magnetic(fitted([S.perovskite(), aluminium(1.0)], data),
                                 data, **KW)
    assert solution.verdict == "nothing to solve", solution.reason
    assert not any(t.supported and t.delta_bic > 0 for t in solution.trials)


@pytest.mark.parametrize("index", [1, -1])
def test_the_magnetic_phase_may_be_listed_second(index):
    data = pattern([aluminium(1.0), magnetic_perovskite(SMALL)])
    ref = fitted([aluminium(1.0), S.perovskite()], data)
    solution = rx.solve_magnetic(ref, data, phase=index, **KW)

    assert solution.verdict == "solved", solution.reason
    assert solution.best.bns_number == S.A_TYPE_BNS
    assert solution.phase == "perovskite"
    trial = solution.best
    assert [p.name for p in trial._structure.phases] == ["Al", "perovskite"]
    assert trial._structure.phases[0].magnetic_symmetry is None
    assert trial.n_moment_parameters == 1
    # the winner's closing stage and its subgroup audit ran on that index too
    assert solution.subgroup_note


@pytest.fixture(scope="module")
def supercell_with_impurity():
    """k = (0, 0, 1/2) beside aluminium, the magnetic phase second.
    **Consumers carry** ``@pytest.mark.xdist_group("solve-keeps-phases-k")``."""
    truth = candidates("P 4/m m m", (0.0, 0.0, 0.0), (0, 0, "1/2"))[0]
    child = magnetic_supercell(K.tetragonal(), truth, magnetic_species=["Mn1"],
                               ion={"Mn1": "Mn3+"}, magnitude=3.0).phase
    data = pattern([aluminium(0.3), child])
    return fitted([aluminium(0.3), K.tetragonal()], data), data, truth


@pytest.mark.xdist_group("solve-keeps-phases-k")
@pytest.mark.parametrize("tied", [False, True])
def test_a_supercell_solve_keeps_the_impurity(supercell_with_impurity, tied):
    ref, data, truth = supercell_with_impurity
    solution = rx.solve_magnetic(ref, data, phase=1, sites=["Mn1"], ion="Mn3+",
                                 k=(0, 0, "1/2"), tie_to_parent=tied)
    assert solution.verdict == "solved", solution.reason
    trial = solution.best
    assert trial.bns_number == truth.bns_number
    assert [p.name for p in trial._structure.phases][0] == "Al"
    assert trial.anti_translation_drift == pytest.approx(0.0, abs=1e-9)
    vary = {p.path: p.vary for p in trial._result.parameters}
    # tie_to_parent takes the magnetic phase's cell from its parent and no
    # other phase's: the impurity's refines either way
    assert vary["phases.0.cell.a"]
    assert vary.get("phases.1.cell.a", False) is not tied
    parent = ref.fitted_structure.phases[1].cell.c.value
    child = trial._structure.phases[1].cell.c.value
    assert (child == pytest.approx(2 * parent, abs=1e-12)) is tied


def test_another_phases_moment_is_carried_and_not_charged():
    """The other phase is itself magnetic: its moment refines in the reference
    and in the trials, and is no row of the class under test."""
    other = candidates("P 4/m m m", (0.0, 0.0, 0.0), (0, 0, 0))
    axial = next(c for c in other if c.free_amplitudes == 1)
    group = {"magnetic": None}
    operations, centerings = axial.group.xyz_strings()
    group["magnetic"] = rx.MagneticSymmetry(operations=list(operations),
                                            centerings=list(centerings))

    def second(mu):
        for moment in ((0.0, 0.0, mu), (mu, 0.0, 0.0)):
            phase = S.tetragonal(moment=rx.Moment.from_values(moment, "Mn3+"), **group)
            try:
                rx.Refinement(rx.Structure(phases=[phase]), S.neutron()).parameters()
            except ValueError:
                continue
            return phase
        raise AssertionError("neither axis carries this group's moment")

    data = pattern([magnetic_perovskite(3.0), second(2.0)])
    ref = fitted([S.perovskite(), second(1.5)], data)
    solution = rx.solve_magnetic(ref, data, **KW)

    assert solution.verdict == "solved", solution.reason
    trial = solution.best
    assert trial.bns_number == S.A_TYPE_BNS
    assert [m.label for m in trial.moments] == ["Mn1"]
    assert trial.moments[0].magnitude == pytest.approx(3.0, abs=0.1)
    assert trial.n_moment_parameters == 1
    refined = {p.path: p for p in trial._result.parameters}
    moment = refined["phases.1.atoms.0.moment.dof0"]
    assert moment.vary and abs(moment.value) == pytest.approx(2.0, abs=0.15)


@pytest.mark.parametrize("mode", ["lebail", "pawley"])
def test_a_profile_fit_of_two_phases_is_refused_by_name(mode):
    data = pattern([magnetic_perovskite(3.0), aluminium(1.0)])
    ref = rx.Refinement(rx.Structure(phases=[S.perovskite(), aluminium(1.0)]),
                        S.neutron())
    ref.fit(data, mode=mode, plan=rx.RefinementPlan(stages=[
        rx.Stage("background", ["instrument.background.c*"])]))
    with pytest.raises(ValueError, match=rf"'{mode}' mode.*'Al'.*'rietveld' mode"):
        rx.solve_magnetic(ref, data, **KW)


@pytest.mark.xdist_group("solve-keeps-phases")
def test_a_tie_the_trials_do_not_carry_is_named(with_impurity):
    _ref, data = with_impurity
    ref = rx.Refinement(rx.Structure(phases=[S.perovskite(), aluminium(1.0)]),
                        S.neutron())
    ref.tie("phases.1.atoms.0.biso", "phases.0.atoms.0.biso")
    ref.fit(data, plan=S.NUCLEAR_PLAN)
    solution = rx.solve_magnetic(ref, data, **KW)
    said = [c for c in solution.caveats if "phases.1.atoms.0.biso" in c]
    assert len(said) == 1 and "no trial" in said[0]


# ---------------------------------------------------------------------------
# #2467: the pattern handed in is the one the nuclear fit used
# ---------------------------------------------------------------------------


def _excluding(data, *regions) -> rx.PatternData:
    return data.model_copy(update={"excluded_regions": list(regions)})


@pytest.fixture(scope="module")
def excluded():
    """A nuclear fit with 20-22° left out.
    **Consumers carry** ``@pytest.mark.xdist_group("solve-keeps-pattern")``."""
    data = _excluding(pattern([magnetic_perovskite(3.0)]), (20.0, 22.0))
    return fitted([S.perovskite()], data), data


@pytest.fixture
def no_class_is_built(monkeypatch):
    def enumerated(*_a, **_k):
        raise AssertionError("a candidate was enumerated before the refusal")

    monkeypatch.setattr(S._magnetic_module, "candidates", enumerated)
    monkeypatch.setattr(S._magnetic_module, "_fit", enumerated)


@pytest.mark.xdist_group("solve-keeps-pattern")
def test_a_moved_exclusion_of_the_same_width_is_refused(excluded, no_class_is_built):
    """The channel count is the same, so the count alone cannot see it."""
    ref, data = excluded
    moved = _excluding(data, (100.0, 102.0))
    assert len(ref.result_.two_theta) == int(rx.project.fitted_mask(moved, None).sum())
    with pytest.raises(ValueError) as refusal:
        rx.solve_magnetic(ref, moved, **KW)
    said = str(refusal.value)
    assert "data.excluded_regions is 100-102" in said and "20-22 in the fit" in said
    assert "Refit the nuclear model over this pattern, then solve" in said


@pytest.mark.xdist_group("solve-keeps-pattern")
@pytest.mark.parametrize("regions", [(), ((20.0, 22.0), (125.0, 130.0))],
                         ids=["none left out", "one more"])
def test_a_wider_or_narrower_exclusion_is_refused(excluded, no_class_is_built, regions):
    ref, data = excluded
    with pytest.raises(ValueError, match="data.excluded_regions"):
        rx.solve_magnetic(ref, _excluding(data, *regions), **KW)


@pytest.mark.xdist_group("solve-keeps-pattern")
def test_doubled_counts_on_the_same_channels_are_refused(excluded, no_class_is_built):
    ref, data = excluded
    doubled = data.model_copy(update={
        "intensity": [2.0 * v for v in data.intensity]})
    with pytest.raises(ValueError) as refusal:
        rx.solve_magnetic(ref, doubled, **KW)
    said = str(refusal.value)
    assert "channels are the same and the counts differ" in said
    assert "Refit the nuclear model over this pattern" in said
    # the exclusions are the fit's own, so they are not named
    assert "excluded_regions" not in said


@pytest.mark.xdist_group("solve-keeps-pattern")
def test_another_grid_is_refused(excluded, no_class_is_built):
    ref, _data = excluded
    other = rx.PatternData(two_theta=(S.GRID[::2] + 0.01).tolist(),
                           intensity=[50.0] * len(S.GRID[::2]))
    with pytest.raises(ValueError, match="at other angles or with other counts"):
        rx.solve_magnetic(ref, other, **KW)


@pytest.mark.xdist_group("solve-keeps-pattern")
def test_the_fits_own_pattern_is_accepted_whole_or_limited(excluded):
    """The positive arm: an exclusion and a 2θ range the fit was given."""
    ref, data = excluded
    assert rx.solve_magnetic(ref, data, **KW).verdict == "solved"
    limited = fitted([S.perovskite()], data, two_theta_limits=(12.0, 110.0))
    assert rx.solve_magnetic(limited, data, **KW).verdict == "solved"
