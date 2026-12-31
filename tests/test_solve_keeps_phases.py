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

from dataclasses import replace

import numpy as np
import pytest

import rietx as rx
from rietx.crystallography.magnetic.isotropy import candidates
from rietx.crystallography.magnetic.supercell import magnetic_supercell
from rietx.io.exporters import refinement_cif_doc
from rietx.model.forward import compile_model
from rietx.schemas.common import Parameter
from rietx.schemas.structure import AnisoU, Phase
from tests import test_magnetic_k_trials as K
from tests import test_magnetic_solve as S
from tests import test_modulation as Q

M = S._magnetic_module

#: no closing stage, as the solve's own reference runs none: the two GoFs are
#: then read at the same windows
PLAN = replace(S.NUCLEAR_PLAN, closing_window_tol=None)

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
    ref.fit(data, plan=PLAN, **kw)
    return ref


def magnetic_perovskite(mu: float) -> Phase:
    truth = S.candidate_named("P n m a", S.MN_SITE, (0, 0, 0), S.A_TYPE_BNS)
    return S.stated(S.perovskite, truth, (mu, 0.0, 0.0))


KW = dict(sites=["Mn1"], ion="Mn3+", k=(0, 0, 0))

#: what a neutral or singly charged 5d site with no g is told, in the order a solve says it
FIVE_D = ["MAGNETIC_CONFIGURATION_ASSUMED", "MAGNETIC_G_NOT_STATED"]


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
    assert trial.n_moment_parameters == 3      # the class alone has three


def test_what_a_5d_site_leaves_open_is_said_beside_a_kept_tie():
    """The two rows a solve returns for an ``Ir1+`` site with no g name the site where the caller's fit has it, in the
    second phase, and stand beside the caveat on a tie of that fit (#1824, #2623)."""
    truth = S.candidate_named("P n m a", S.MN_SITE, (0, 0, 0), S.A_TYPE_BNS)
    data = pattern([aluminium(1.0), S.stated_re("Ir1+", "Ir1+", truth, (2.0, 0.0, 0.0), 2.0)])
    ref = rx.Refinement(rx.Structure(phases=[aluminium(1.0), S.perovskite_re("Ir1+")]), S.neutron())
    ref.add_variable("w", 0.0, vary=False)      # the width the pattern was drawn with
    ref.tie("instrument.profile.x", "vars.w")
    ref.fit(data, plan=PLAN)
    solution = rx.solve_magnetic(ref, data, phase=-1, k=(0, 0, 0))
    assert solution.verdict == "solved", solution.reason
    assert [c for c in solution.caveats if "names instrument.profile.x, vars.w" in c]
    assert [(d.code, d.where) for d in solution.diagnostics if d.code in FIVE_D] == [
        (FIVE_D[0], ["phases.1.atoms.RE1.moment.ion"]), (FIVE_D[1], ["phases.1.atoms.RE1.moment.g"])]


def test_what_a_5d_site_leaves_open_is_said_where_every_class_is_refused():
    """An anisotropic displacement block refuses every class at k ≠ 0, and the solution still carries both rows: they
    are about the site, not about a trial."""
    def phase():
        atoms = [a if a.label != "Mn1" else a.model_copy(update={
            "species": "Ir1+", "aniso": AnisoU.from_values([0.005, 0.005, 0.006, 0.0, 0.0, 0.0])})
            for a in K.tetragonal().atoms]
        return K.tetragonal().model_copy(update={"atoms": atoms})
    data = pattern([phase()])
    solution = rx.solve_magnetic(fitted([phase()], data), data, sites=["Mn1"], k=(0, 0, "1/2"))
    assert solution.trials and all("anisotropic" in t.refusal for t in solution.trials)
    assert [d.code for d in solution.diagnostics if d.code in FIVE_D] == FIVE_D


def test_the_descent_audit_restates_the_magnetic_phase_on_its_own_index(monkeypatch):
    """The perovskite's winner has no subgroup among its classes, so the audit
    is called here on a cubic pair that does: 12.62 inside 71.536."""
    cs = candidates("F m -3 m", (0, 0, 0), (0, 0, 0))
    winner, sub = (next(c for c in cs if c.bns_number == n) for n in ("71.536", "12.62"))
    cubic, sites = S._cubic_phase(), [(0, "Mn1", "Mn3+")]
    data = pattern([aluminium(1.0), M._state_k0(cubic, winner, sites, 3.0, {})])
    plan = rx.RefinementPlan(stages=[rx.Stage("moment", [
        "phases.*.atoms.*.moment.dof*", "phases.*.scale", "instrument.background.c*"])])
    start = rx.Structure(phases=[
        aluminium(1.0), M._state_k0(cubic, winner, sites, M.SOLVE_SEED_MU_B, {})])
    ref, result = M._fit(start, S.neutron(), data, plan)
    trial = replace(S._trial_with_structure(0, winner), _structure=ref.fitted_structure,
                    _result=result, _phase_index=1, n_moment_parameters=1)

    audits, note, _ = M._descend(cubic, trial, winner, [((sub.label,), sub, "Mn1")], sites,
                                 {}, plan, S.neutron(), data, None, M.SOLVE_TIE_DELTA_BIC, True,
                                 reference_counts={0: 1000.0})
    assert [(a.bns_number, a.status) for a in audits] == [("12.62", "refined")], audits
    assert audits[0].delta_bic_over_winner <= M.SOLVE_TIE_DELTA_BIC, note
    assert "was held" not in note

    # a trace phase one of the two fits did not see
    held = iter([frozenset({"phases.0.cell.a", "phases.1.scale"}), frozenset()])
    monkeypatch.setattr(M, "_held_at_the_end", lambda _result: next(held))
    _a, note, _d = M._descend(cubic, trial, winner, [((sub.label,), sub, "Mn1")], sites,
                              {}, plan, S.neutron(), data, None, M.SOLVE_TIE_DELTA_BIC, True,
                              reference_counts={0: 1000.0})
    assert "; phases.0.cell.a was held in the winner or in a subgroup's refit alone" in note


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
    assert trial.n_moment_parameters == 3      # the class alone has three
    refined = {p.path: p for p in trial._result.parameters}
    moment = refined["phases.1.atoms.Mn1.moment.dof0"]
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


@pytest.mark.parametrize("vary", [True, None])
def test_a_carried_phases_modulation_vector_refines(vary):
    """The solve's last stage frees q with the cell (WP-2420).  It freed the cell
    alone: with q set to refine every class was refused, and with q left to the plan
    it stood where the nuclear fit had put it."""
    qz = "phases.1.modulation.vectors.0.qz"
    cell = (4.6, 5.3, 7.1, 90.0, 90.0, 90.0)

    # the second phase's peaks, drawn at the true q and added to the first's
    data = pattern([magnetic_perovskite(3.0)])
    alone = rx.Structure(phases=[Q._phase(Q._mod(0.31), cell=cell)])
    draw = compile_model(alone, S.neutron(), data, mode="lebail")
    rows = draw.phases[0].reflections
    size = np.random.default_rng(3).uniform(400.0, 4000.0, len(rows))
    size[rows.is_satellite] *= 0.5
    draw.phases[0].hkl_intensity = size
    extra = np.asarray(draw.evaluate(Q._values(alone, S.neutron())))
    y = np.random.default_rng(4).poisson(np.maximum(data.intensity + extra, 1.0))
    data = rx.PatternData(two_theta=data.two_theta, intensity=y.astype(float).tolist())

    # the nuclear fit leaves q where it starts, 0.005 off, for the solve to move
    carried = Q._phase(Q._mod(0.315, vary=None), cell=cell).model_copy(
        update={"intensities": "pawley"})
    ref = rx.Refinement(rx.Structure(phases=[S.perovskite(), carried]), S.neutron())
    ref.fit(data, plan=PLAN)
    assert ref.fitted_structure.phases[1].modulation.vectors[0].qz.value == 0.315
    ref.set_vary(qz, vary)
    solution = rx.solve_magnetic(ref, data, **KW)
    assert solution.best.bns_number == S.A_TYPE_BNS
    assert not [c for c in solution.caveats if "freed no parameter" in c]
    assert all(trial._result.parameter(qz).vary for trial in solution.trials)
    # the wrong classes misfit the first phase, so only the winner's q is judged
    q = solution.best._result.parameter(qz)
    assert abs(q.value - 0.31) < 4 * q.stderr < 0.0025
    if vary:
        from rietx.viz.plots import plot_result

        Q.OUTPUT.mkdir(parents=True, exist_ok=True)
        plot_result(solution.best._result, path=Q.OUTPUT / "solve_carried_modulation.png")


def test_a_magnetic_phase_without_structure_intensities_is_refused():
    data = pattern([magnetic_perovskite(3.0)])
    ref = fitted([S.perovskite().model_copy(update={"intensities": "pawley"})], data)
    with pytest.raises(ValueError, match="'perovskite' declares intensities='pawley'"):
        rx.solve_magnetic(ref, data, **KW)


def _tied(data, tie) -> rx.Refinement:
    ref = rx.Refinement(rx.Structure(phases=[S.perovskite(), aluminium(1.0)]),
                        S.neutron())
    tie(ref)
    ref.fit(data, plan=PLAN)
    return ref


B_AL = "phases.1.atoms.Al1.biso"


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
        # the variable refines in the stage that names the row it drives
        rows = {p.path: p.value for p in trial._result.parameters}
        assert rows["vars.b"] != 0.4
        assert trial._structure.phases[1].atoms[0].biso.value == pytest.approx(
            2.0 * rows["vars.b"], abs=1e-12)
        assert rows["instrument.profile.x"] == pytest.approx(
            2.0 * rows["instrument.profile.u"])


@pytest.mark.xdist_group("solve-keeps-phases")
def test_a_kept_tie_is_not_called_a_glob_that_freed_nothing(with_impurity):
    _ref, data = with_impurity
    ref = _tied(data, lambda r: r.tie("instrument.profile.x", "instrument.profile.u",
                                      scale=2.0))
    solution = rx.solve_magnetic(ref, data, **KW)
    assert solution.verdict == "solved", solution.reason
    assert not [c for c in solution.caveats if "freed no parameter" in c]


@pytest.mark.xdist_group("solve-keeps-phases")
def test_a_kept_tie_whose_source_is_fixed_is_called_one(with_impurity):
    """The caller fixed ``vars.w``, so the width stands still."""
    _ref, data = with_impurity

    def constrain(r):
        r.add_variable("w", 0.05, vary=False)
        r.tie("instrument.profile.x", "vars.w")
    solution = rx.solve_magnetic(_tied(data, constrain), data, **KW)
    assert [c for c in solution.caveats
            if "names instrument.profile.x, vars.w. Every parameter that matches is "
               "held, tied" in c]


def test_a_carried_magnetic_phase_the_fit_has_moved_is_not_judged_again():
    """The nuclear fit freed one of two group-related Biso, so the carried
    phase no longer has its declared symmetry to the last digit."""
    ordered = magnetic_supercell(K.tetragonal(), candidates(
        "P 4/m m m", (0, 0, 0), (0, 0, "1/2"))[0], magnetic_species=["Mn1"],
        ion={"Mn1": "Mn3+"}, magnitude=3.0).phase
    data = pattern([magnetic_perovskite(3.0), ordered])
    ref = rx.Refinement(rx.Structure(phases=[S.perovskite(), ordered]), S.neutron())
    ref.fit(data, plan=rx.RefinementPlan(closing_window_tol=None, stages=[rx.Stage("one", [
        "phases.*.scale", "instrument.background.c*", "phases.*.cell.*",
        "phases.1.atoms.Mn1_1.biso"])]))
    solution = rx.solve_magnetic(ref, data, **KW)
    assert solution.verdict == "solved", solution.reason
    assert solution.best.bns_number == S.A_TYPE_BNS


def test_the_reference_closes_as_its_trials_do():
    """A tied magnetic width on the carried phase frees nothing in a trial, so
    it settles no closing stage for the reference either."""
    width, plan = "phases.1.magnetic_lor_size", rx.RefinementPlan(stages=[
        rx.Stage("m", ["phases.*.scale", "phases.1.magnetic_lor_size"])])
    pair = rx.Structure(phases=[magnetic_perovskite(3.0), magnetic_perovskite(3.0)])
    ref = rx.Refinement(pair, S.neutron())
    assert M._reference_closing(plan, plan, pair, S.neutron()).closing_window_tol is not None
    ref.add_variable("w", 0.02)
    ref.tie(width, "vars.w")
    settled = M._reference_closing(plan, plan, pair, S.neutron(),
                                   M.declared_ties(ref), 0)
    assert settled.closing_window_tol is None


@pytest.mark.xdist_group("solve-keeps-phases")
def test_a_carried_row_set_to_refine_needs_a_plan_that_frees_it(with_impurity):
    """The rule every fit has: a ``True`` row no stage frees is refused by name."""
    _ref, data = with_impurity
    al = aluminium(1.0)
    al.lor_strain.vary = True
    ref = rx.Refinement(rx.Structure(phases=[S.perovskite(), al]), S.neutron())
    ref.fit(data, plan=rx.RefinementPlan(stages=[
        *PLAN.stages, rx.Stage("strain", ["phases.1.lor_strain"])]))
    solution = rx.solve_magnetic(ref, data, **KW)
    assert solution.verdict == "abstained"
    assert "phases.1.lor_strain" in solution.reason
    assert "set_vary" in solution.trials[0].refusal
    ref.set_vary("phases.1.lor_strain", None)
    assert rx.solve_magnetic(ref, data, **KW).verdict == "solved"


def test_a_trace_phase_held_in_one_fit_alone_is_named(monkeypatch):
    """The absent-phase hold asks each fit, so a phase with no intensity can be
    held in a trial and not in its reference: the caveat names its rows."""
    data = pattern([magnetic_perovskite(SMALL), aluminium(0.02)])
    trace = aluminium(0.02).model_copy(update={"cell": S._cell(7.7, 7.7, 7.7)})
    ref = rx.Refinement(rx.Structure(phases=[S.perovskite(), trace]), S.neutron())
    ref.fit(data, plan=rx.RefinementPlan(stages=[rx.Stage("scale", [
        "phases.*.scale", "instrument.background.c*", "phases.0.cell.*"])]))
    # one reading of the hold is noise; the caveat is what is under test
    real = M._held_at_the_end
    seen = []

    def held(result):
        seen.append(real(result))
        return frozenset({"phases.1.cell.a"}) if len(seen) == 1 else frozenset()

    monkeypatch.setattr(S._magnetic_module, "_held_at_the_end", held)
    solution = rx.solve_magnetic(ref, data, **KW)
    assert solution.verdict == "solved", solution.reason
    said = [c for c in solution.caveats if "phases.1.cell.a was held in one" in c]
    assert said and not [c for c in solution.caveats if "cell constraints" in c]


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
    text = path.read_text(encoding="utf-8")
    assert [w for w in text.split() if w.startswith("data_")] == ["data_perovskite"]
    # the fit's own numbers and pattern are on that block
    assert "_pd_proc_ls_prof_wR_factor" in text and "_pd_calc_intensity" in text
    assert "_atom_site_moment.magnitude_su" in text
    (phase,) = rx.Structure.from_cif(path).phases
    moment = next(a.moment for a in phase.atoms if a.moment is not None)
    assert phase.magnetic_symmetry is not None
    assert max(map(abs, moment.values())) == pytest.approx(
        best.moments[0].magnitude, abs=1e-3)
    with pytest.raises(ValueError, match="phase_index=2 names no phase; the structure has 2"):
        refinement_cif_doc(best._result, best._structure, S.neutron(), phase_index=2)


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

    monkeypatch.setattr(M._isotropy, "candidates", enumerated)
    monkeypatch.setattr(S._magnetic_module, "_fit", enumerated)


@pytest.mark.xdist_group("solve-keeps-pattern")
def test_a_moved_exclusion_of_the_same_width_is_refused(excluded, no_class_is_built):
    """The channel count is the same, so the count alone cannot see it."""
    ref, data = excluded
    moved = _excluding(data, (100.0, 102.0))
    assert len(ref.result_.two_theta) == int(rx.project.fitted_mask(moved, None).sum())
    with pytest.raises(ValueError) as refusal:
        rx.solve_magnetic(ref, moved, **KW)
    said = str(refusal.value)     # the channels themselves, 0.05° apart
    assert "it leaves out 100-101.95°, which the fit used" in said
    assert "it gives 20-21.95°, which the fit left out" in said
    assert "data.excluded_regions" in said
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
    assert f"the counts differ on {len(ref.result_.two_theta)} of the" in said
    assert "Refit the nuclear model over this pattern" in said
    # the exclusions are the fit's own, so they are not named
    assert "excluded_regions" not in said


@pytest.mark.xdist_group("solve-keeps-pattern")
def test_another_grid_is_refused(excluded, no_class_is_built):
    ref, _data = excluded
    other = rx.PatternData(two_theta=(S.GRID[::2] + 0.01).tolist(),
                           intensity=[50.0] * len(S.GRID[::2]))
    with pytest.raises(ValueError, match="none of the fit's channels is in it"):
        rx.solve_magnetic(ref, other, **KW)


@pytest.mark.xdist_group("solve-keeps-pattern")
def test_a_cropped_copy_is_told_what_it_lacks(excluded, no_class_is_built):
    ref, data = excluded
    keep = [i for i, t in enumerate(data.two_theta) if t < 120.0]
    cropped = data.model_copy(update={
        "two_theta": [data.two_theta[i] for i in keep],
        "intensity": [data.intensity[i] for i in keep]})
    with pytest.raises(ValueError) as refusal:
        rx.solve_magnetic(ref, cropped, **KW)
    said = str(refusal.value)
    assert "it has no channel at 120-129.95°, which the fit used" in said
    assert "excluded_regions" not in said


@pytest.mark.xdist_group("solve-keeps-pattern")
def test_the_ranges_named_are_the_last_runs(excluded, no_class_is_built):
    """``run_stage`` on another pattern leaves the regions ``fit`` recorded, so
    the refusal reads the channels instead."""
    _ref, data = excluded
    whole = _excluding(data)
    ref = fitted([S.perovskite()], whole)
    ref.run_stage(data, rx.Stage("scale", ["phases.*.scale"]))
    with pytest.raises(ValueError, match="it gives 20-21.95°, which the fit left out"):
        rx.solve_magnetic(ref, whole, **KW)


@pytest.mark.xdist_group("solve-keeps-pattern")
def test_the_fits_own_pattern_is_accepted_whole_or_limited(excluded):
    """The positive arm: an exclusion and a 2θ range the fit was given."""
    ref, data = excluded
    assert rx.solve_magnetic(ref, data, **KW).verdict == "solved"
    limited = fitted([S.perovskite()], data, two_theta_limits=(12.0, 110.0))
    assert rx.solve_magnetic(limited, data, **KW).verdict == "solved"
