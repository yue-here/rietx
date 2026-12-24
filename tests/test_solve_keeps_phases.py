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
    # 10.49 against the fit's 3.00.  Over 240 synthetic two-phase patterns the
    # two differ by 0.16 % at most: the solve's plan frees more rows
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
    # the subgroup audit restated a class on that index and refitted it
    assert [a.status for a in solution.subgroup_audit] == ["refined"] * len(
        solution.subgroup_audit) and solution.subgroup_audit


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


@pytest.mark.parametrize("intensities", ["pawley", "extracted"])
def test_a_phase_with_its_own_intensities_is_carried(intensities):
    """A phase fitted by Pawley inside a Rietveld fit has free intensities in
    the reference and in every trial."""
    data = pattern([magnetic_perovskite(3.0), aluminium(1.0)])
    free = aluminium(1.0).model_copy(update={"intensities": "pawley"})
    ref = fitted([S.perovskite(), free], data)
    if intensities == "extracted":
        held = ref.extracted_phase(1)
        ref = fitted([S.perovskite(), held], data)
    solution = rx.solve_magnetic(ref, data, **KW)
    assert solution.best.bns_number == S.A_TYPE_BNS
    assert solution.nuclear_gof == pytest.approx(ref.result_.statistics.gof, rel=0.01)
    for trial in solution.trials:
        assert trial._structure.phases[1].intensities == intensities


def test_a_magnetic_phase_without_structure_intensities_is_refused():
    data = pattern([magnetic_perovskite(3.0)])
    ref = fitted([S.perovskite().model_copy(update={"intensities": "pawley"})], data)
    with pytest.raises(ValueError, match="'perovskite' declares intensities='pawley'"):
        rx.solve_magnetic(ref, data, **KW)


def _tied(data, tie) -> rx.Refinement:
    ref = rx.Refinement(rx.Structure(phases=[S.perovskite(), aluminium(1.0)]),
                        S.neutron())
    tie(ref)
    ref.fit(data, plan=S.NUCLEAR_PLAN)
    return ref


B_PEROVSKITE, B_AL = "phases.0.atoms.0.biso", "phases.1.atoms.0.biso"


@pytest.mark.xdist_group("solve-keeps-phases")
@pytest.mark.parametrize("formula", [False, True])
def test_a_tie_outside_the_magnetic_phase_is_kept(with_impurity, formula):
    _ref, data = with_impurity

    def tie(ref):
        ref.tie("instrument.profile.x", "instrument.profile.u", scale=2.0)
        ref.add_variable("b", 0.4)
        if formula:
            ref.tie(B_AL, expression="2 * b")
        else:
            ref.tie(B_AL, "vars.b", scale=2.0)

    solution = rx.solve_magnetic(_tied(data, tie), data, **KW)
    assert solution.verdict == "solved", solution.reason
    assert not [c for c in solution.caveats if "ties" in c]
    for trial in solution.trials:
        # the solve's plan frees no variable, so what one drives stays put
        assert trial._structure.phases[1].atoms[0].biso.value == pytest.approx(0.8)
        rows = {p.path: p.value for p in trial._result.parameters}
        assert rows["instrument.profile.x"] == pytest.approx(
            2.0 * rows["instrument.profile.u"])


@pytest.mark.xdist_group("solve-keeps-phases")
@pytest.mark.parametrize("target, source", [(B_AL, B_PEROVSKITE), (B_PEROVSKITE, B_AL)])
def test_a_tie_to_the_magnetic_phase_is_named_and_can_be_held(
        with_impurity, target, source):
    _ref, data = with_impurity
    ref = _tied(data, lambda r: r.tie(target, source))
    solution = rx.solve_magnetic(ref, data, **KW)
    said = [c for c in solution.caveats if target in c]
    assert len(said) == 1 and "untie(path), then set_vary(path, False)" in said[0]

    # the caveat's own remedy, as written
    ref.untie(target)
    ref.set_vary(target, False)
    ref.fit(data, plan=S.NUCLEAR_PLAN)
    held = ref.fitted_structure.phases[int(target[7])].atoms[0].biso.value
    solution = rx.solve_magnetic(ref, data, **KW)
    assert not [c for c in solution.caveats if target in c]
    for trial in solution.trials:
        assert trial._structure.phases[int(target[7])].atoms[0].biso.value == held


@pytest.mark.xdist_group("solve-keeps-phases")
def test_a_carried_row_set_to_refine_needs_a_plan_that_frees_it(with_impurity):
    """The rule every fit has: a ``True`` row no stage frees is refused by name."""
    _ref, data = with_impurity
    al = aluminium(1.0)
    al.lor_strain.vary = True
    ref = rx.Refinement(rx.Structure(phases=[S.perovskite(), al]), S.neutron())
    ref.fit(data, plan=rx.RefinementPlan(stages=[
        *S.NUCLEAR_PLAN.stages, rx.Stage("strain", ["phases.1.lor_strain"])]))
    solution = rx.solve_magnetic(ref, data, **KW)
    assert solution.verdict == "abstained"
    assert "phases.1.lor_strain" in solution.reason
    assert "set_vary" in solution.trials[0].refusal
    ref.set_vary("phases.1.lor_strain", None)
    assert rx.solve_magnetic(ref, data, **KW).verdict == "solved"


@pytest.mark.parametrize("phase", [2, -3])
@pytest.mark.xdist_group("solve-keeps-phases")
def test_a_phase_index_the_fit_does_not_have_is_named(with_impurity, phase):
    ref, data = with_impurity
    with pytest.raises(ValueError, match=rf"phase={phase} .*0 is 'perovskite', 1 is 'Al'"):
        rx.solve_magnetic(ref, data, phase=phase, **KW)


@pytest.mark.parametrize("order", ["first", "second"])
def test_a_classs_magcif_holds_the_magnetic_phase_alone(tmp_path, order):
    """``Structure.from_cif`` reads the file back, whichever phase came first."""
    def both(phase):
        return [phase, aluminium(1.0)][::1 if order == "first" else -1]

    data = pattern(both(magnetic_perovskite(3.0)))
    ref = fitted(both(S.perovskite()), data)
    solution = rx.solve_magnetic(ref, data, phase=0 if order == "first" else 1,
                                 cif_dir=tmp_path, **KW)
    best = solution.best
    path = next(tmp_path.glob(f"class{best.class_index}_*.mcif"))
    text = path.read_text()
    assert [w for w in text.split() if w.startswith("data_")] == ["data_perovskite"]
    # the fit's own numbers and pattern are on that block
    assert "_pd_proc_ls_prof_wR_factor" in text and "_pd_calc_intensity" in text
    assert "_atom_site_moment.magnitude_su" in text
    (phase,) = rx.Structure.from_cif(path).phases
    moment = next(a.moment for a in phase.atoms if a.moment is not None)
    assert phase.magnetic_symmetry is not None
    assert max(map(abs, moment.values())) == pytest.approx(
        best.moments[0].magnitude, abs=1e-3)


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

    monkeypatch.setattr(S._magnetic_module._isotropy, "candidates", enumerated)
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
