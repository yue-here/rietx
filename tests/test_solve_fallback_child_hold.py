"""``solve_magnetic`` on the fallback route: a class the parent's group cannot
state (here a k that lowers the crystal class).

There the parent's group is not a group of the child cell, so the child is
stated under the magnetic group's nuclear part (``strategy.magnetic.
_supercell``), whose asymmetric unit is larger than the parent's.  Two things
are tested here.

1. **The child keeps the parent's nuclear freedom**, without ``tie_to_parent``:
   cell held at the parent-derived cell, one Biso per parent atom, in every
   trial **and** in the nuclear reference it is scored against.  The parent
   route (``tests/test_solve_tie_to_parent.py``) is unchanged: tied only on
   request.
2. **A pair of moduli with no esd folds on the estimability of its
   quadrature sum**, not on a correlation bar.  On a P-1 truth with two
   sublattices along generic directions, the discarded direction runs through
   both moduli and their angles, so the two modulus columns correlate far
   from ±1 (measured: ρ = −0.153), and the true class had no supported
   moment while a nested class solved.

Synthetic trirutile (P 4_2/m n m, the Cr₂WO₆ tutorial setting), k = (0, 1/2,
1/2), every class on the fallback.  No archive data in the fast tests; the
``slow`` rows run the held tutorial and G4.1 patterns in ``tests/data``.
"""

from __future__ import annotations

from collections import defaultdict
from unittest import mock

import numpy as np
import pytest

import rietx as rx

K = ("0", "1/2", "1/2")
#: two generic directions (crystal-axis components) for the P-1 truth's two
#: independent Cr sublattices; their anti-translation partners are the negatives
P1_U = (2.2, 1.5, 1.0)
P1_V = (-1.0, 2.0, 1.8)


def _p1_truth(magnitude=3.0, plant=None):
    """A P-1-only truth (BNS 2.7) on the trirutile fallback child, simulated.

    ``magnitude`` scales the crystal-axis components.  In the child's oblique cell
    the two moduli are 1.08 and 1.18 times it: 3.25 and 3.55 mu_B at 3.0.

    ``plant="biso2"`` gives alternate anti-translation pairs of each parent
    atom Biso 0.15 and 0.85 A^2; ``"strain"`` a P-1 metric strain on the child
    cell.  Returns ``(nuclear refinement, data)``.
    """
    from rietx.crystallography.magnetic.isotropy import candidates
    from rietx.crystallography.magnetic.supercell import magnetic_supercell
    from rietx.schemas.structure import Moment
    from tests.test_acceptance_magnetic import _trirutile
    from tests.test_magnetic_solve import neutron, nuclear_fit, simulate

    parent = _trirutile().phases[0]
    cr = next(a for a in parent.atoms if a.label == "Cr1")
    truth = next(c for c in candidates(
        parent.space_group, (cr.x.value, cr.y.value, cr.z.value), K
    ).verified_only() if c.bns_number == "2.7")
    st = magnetic_supercell(parent, truth, magnetic_species=["Cr1"],
                            ion={"Cr1": "Cr3+"}, magnitude=magnitude,
                            nuclear_group="magnetic")
    ph = st.phase
    u = np.array(P1_U) / np.linalg.norm(P1_U) * magnitude
    v = np.array(P1_V) / np.linalg.norm(P1_V) * magnitude
    want = {"Cr1_1": u, "Cr1_2": -u, "Cr1_3": v, "Cr1_4": -v}
    for a in ph.atoms:
        if a.label in want:
            a.moment = Moment.from_values(tuple(float(x) for x in want[a.label]),
                                          "Cr3+")
    if plant == "strain":
        ph.cell.gamma.value += 0.25
        ph.cell.beta.value -= 0.15
        ph.cell.a.value *= 1.0025
    if plant == "biso2":
        counts: dict[int, int] = {}
        for (parent_index, _coset), atom in zip(st.site_map, ph.atoms, strict=True):
            n = counts.get(parent_index, 0)
            atom.biso.value = 0.15 if (n // 2) % 2 == 0 else 0.85
            counts[parent_index] = n + 1
    instrument = neutron()
    data = simulate(ph, instrument)
    return nuclear_fit(_trirutile().phases[0], data, instrument), data


@pytest.fixture(scope="module")
def p1_solved():
    """The default solve on the ``magnitude=3`` P-1 truth, every ``_fit`` call recorded:
    (has a moment, ties, hold, fitted structure).  The data come last."""
    from rietx.strategy import magnetic as m

    ref, data = _p1_truth()
    calls = []
    real = m._fit

    def fit(structure, instrument, data_, plan, ties=None, limits=None, hold=(),
            *rest, **kw):
        r, res = real(structure, instrument, data_, plan, ties, limits, hold,
                      *rest, **kw)
        calls.append((any(a.moment is not None for a in structure.phases[0].atoms),
                      tuple(ties or ()), tuple(hold), r.fitted_structure))
        return r, res

    with mock.patch.object(m, "_fit", fit):
        solution = rx.solve_magnetic(ref, data, sites=["Cr1"], ion="Cr3+", k=K)
    return ref, solution, calls, data


def _parent_label(label: str) -> str:
    return label.rsplit("_", 1)[0]


def _per_parent_biso(phase) -> dict[str, list[float]]:
    out: dict[str, list[float]] = defaultdict(list)
    for a in phase.atoms:
        out[_parent_label(a.label)].append(float(a.biso.value))
    return out


@pytest.mark.xdist_group("magnetic-p1-fallback")
def test_a_fallback_child_keeps_the_parents_cell_and_one_biso_per_parent_atom(
        p1_solved):
    ref, solution, _calls, _data = p1_solved
    parent = ref.fitted_structure.phases[0]
    a, c = parent.cell.a.value, parent.cell.c.value
    refined = [t for t in solution.trials if t.status == "refined"]
    assert len(refined) == 4, [(t.bns_number, t.status, t.refusal)
                               for t in solution.trials]
    for t in refined:
        phase = t._structure.phases[0]
        # the child cell is a, 2b, b + c of the parent: held there exactly
        assert phase.cell.a.value == pytest.approx(a, abs=1e-12)
        assert phase.cell.b.value == pytest.approx(2.0 * a, abs=1e-12)
        assert phase.cell.c.value == pytest.approx(np.hypot(a, c), abs=1e-12)
        for label, values in _per_parent_biso(phase).items():
            assert len(values) >= 2 and np.ptp(values) < 1e-12, (
                t.bns_number, label, values)
    row = next(d for d in solution.diagnostics
               if d.code == "SOLVE_B_TIED_PER_PARENT_SITE")
    assert row.level == "info"
    assert row.message.startswith("a trial whose class the parent's group cannot state")
    # the fallback message names the way out: tie_to_parent=False is not it
    assert "tie_to_parent=False does not undo" in row.message
    # and does not read as already taken: the fallback chose that group, and
    # passing it yourself is a different call
    assert "The fallback chose nuclear_group='magnetic'" in row.message
    assert "yourself ranks the identical child untied" in row.message
    # the caveat says what is held, not only the coordinates, and the same
    caveat = next(c for c in solution.caveats if "one Biso per parent atom" in c)
    assert "the fallback chose nuclear_group='magnetic' for this class" in caveat
    assert "Passing nuclear_group='magnetic' yourself states the same child " \
           "and also unties it" in caveat


@pytest.mark.xdist_group("magnetic-p1-fallback")
def test_the_nuclear_reference_carries_the_trials_ties_and_hold(p1_solved):
    """Each class is scored against a reference with the same nuclear freedom
    (``reference_for`` strips the magnetic group, so the ties must be explicit)."""
    _ref, solution, calls, _data = p1_solved
    references = [c for c in calls if not c[0]]
    trials = [c for c in calls if c[0]]
    assert references and trials
    for _moment, ties, hold, fitted in references:
        assert "phases.0.cell.*" in hold
        assert ties and all(t.endswith(".biso") and s.endswith(".biso")
                            for t, s, _sc, _o in ties)
        for label, values in _per_parent_biso(fitted.phases[0]).items():
            assert np.ptp(values) < 1e-12, (label, values)
    # every trial's Biso ties are among its reference's: one freedom, both sides
    ref_ties = {frozenset(ties) for _m, ties, _h, _f in references}
    for _moment, ties, hold, _fitted in trials:
        assert "phases.0.cell.*" in hold
        assert any(rt <= set(ties) for rt in ref_ties)
    assert not any("cell constraints of the two models differ" in c
                   for c in solution.caveats)


@pytest.mark.xdist_group("magnetic-p1-fallback")
def test_a_p1_truth_whose_moduli_have_no_esd_folds_and_is_solved(p1_solved):
    _ref, solution, _calls, _data = p1_solved
    assert solution.verdict == "solved", solution.reason
    best = solution.best
    assert best.bns_number == "2.7", solution.reason
    paired = [r for r in best.moments if r.paired_with]
    assert len(paired) == 2
    for r in paired:
        assert r.esd is None and r.pair_supported
        assert r.paired_magnitude_esd is not None
        assert r.paired_magnitude > 10.0 * r.paired_magnitude_esd
    pair = next(d for d in solution.diagnostics
                if d.code == "MOMENT_PAIR_DEGENERATE" and "class 1" in d.message)
    # the per-site figure is conditional, never each site's moment
    assert (f"If the two were equal each would be {pair.value / np.sqrt(2.0):.3f}"
            in pair.message)


I4_K = ("1/2", "1/2", "0")


@pytest.fixture(scope="module")
def i4_case():
    """I 4/m m m at k = (1/2, 1/2, 0), one atom per site: every class falls back
    to an orthorhombic child in which each parent atom has one child atom.
    Returns ``(nuclear refinement, data, statement)``."""
    from rietx.crystallography.magnetic.isotropy import candidates
    from rietx.crystallography.magnetic.supercell import magnetic_supercell
    from rietx.schemas.structure import Atom, Cell, Phase
    from tests.test_magnetic_solve import neutron, nuclear_fit, simulate

    def parent():
        p = rx.Parameter
        return Phase(
            name="parent", space_group="I 4/m m m", scale=p(value=1.0),
            cell=Cell(**{n: p(value=v) for n, v in zip(
                ("a", "b", "c", "alpha", "beta", "gamma"),
                (3.9, 3.9, 10.2, 90.0, 90.0, 90.0), strict=True)}),
            atoms=[Atom(label=lab, species=el, x=p(value=0.0), y=p(value=0.0),
                        z=p(value=z), biso=p(value=b))
                   for lab, el, z, b in (("Cr1", "Cr", 0.0, 0.4), ("As1", "As", 0.36, 0.6))])

    truth = candidates("I 4/m m m", (0, 0, 0), I4_K).verified_only()[0]
    statement = magnetic_supercell(
        parent(), truth, magnetic_species=["Cr1"], ion={"Cr1": "Cr3+"},
        magnitude=2.5, nuclear_group="magnetic")
    instrument = neutron()
    data = simulate(statement.phase, instrument)
    return nuclear_fit(parent(), data, instrument), data, statement


def _recorded_solve(ref, data, **kw):
    """``(solution, calls)``, each ``_fit`` recorded as (has a moment, hold,
    cell before, cell after)."""
    from rietx.strategy import magnetic as m

    calls, real = [], m._fit

    def fit(structure, instrument, data_, plan, ties=None, limits=None, hold=(),
            *rest, **kw):
        r, res = real(structure, instrument, data_, plan, ties, limits, hold,
                      *rest, **kw)
        calls.append((any(a.moment is not None for a in structure.phases[0].atoms),
                      tuple(hold), structure.phases[0].cell.lengths_angles(),
                      r.fitted_structure.phases[0].cell.lengths_angles()))
        return r, res

    with mock.patch.object(m, "_fit", fit):
        solution = rx.solve_magnetic(ref, data, sites=["Cr1"], ion="Cr3+",
                                     k=I4_K, **kw)
    return solution, calls


def _assert_every_fit_held_its_cell(calls):
    assert {moment for moment, *_ in calls} == {True, False}  # trials and reference
    for _moment, hold, before, after in calls:
        assert "phases.0.cell.*" in hold
        assert after == pytest.approx(before, abs=1e-12)


@pytest.mark.xdist_group("magnetic-i4-fallback")
def test_a_fallback_child_with_one_atom_per_parent_atom_is_held_too(i4_case):
    """There is no Biso to tie, and the cell is held all the same, in the trials
    and in their reference, as the row and the caveat say."""
    from rietx.strategy import magnetic as m

    ref, data, statement = i4_case
    assert m._parent_site_ties(statement) == ()              # nothing to tie
    solution, calls = _recorded_solve(ref, data)
    assert any(d.code == "SOLVE_B_TIED_PER_PARENT_SITE" for d in solution.diagnostics)
    _assert_every_fit_held_its_cell(calls)


@pytest.mark.xdist_group("magnetic-i4-fallback")
def test_a_callers_plan_cannot_free_the_cell_of_a_held_child(i4_case):
    """The plan check and the trial read one statement of the child: a caller's
    plan that fits a moment passes the check, and its own spelling of the free
    cell rows (the parent's, which drive the child's) is held in every fit and
    named on the stage."""
    ref, data, _statement = i4_case
    spelled = "phases.0.parent_cell.cell.*"
    usual = "phases.*.cell.*"        # left out of the trial's plan, and still named
    base = ["phases.0.scale", "instrument.background.c*", spelled, usual]
    plan = rx.RefinementPlan(stages=[
        rx.Stage("nuclear", base),
        rx.Stage("moments", [*base, "phases.*.atoms.*.moment.dof*"])])
    solution, calls = _recorded_solve(ref, data, plan=plan)
    _assert_every_fit_held_its_cell(calls)
    refined = [t for t in solution.trials if t.status == "refined"]
    assert refined, [t.refusal for t in solution.trials]
    for t in refined:
        assert any("phases.0.parent_cell.cell.a" in stage.blocked_by_hold
                   for stage in t._result.stages), t.bns_number
        assert "HOLD_BLOCKED_PLAN" in {d.code for d in t._result.diagnostics}
    # the caveat says so, and never that the entry matched nothing
    said = [c for c in solution.caveats if spelled in c]
    assert len(said) == len(refined)
    assert all("held, tied or fixed" in c and usual in c for c in said), said
    # the built-in stages name the cell too, and nobody wrote that
    default, _calls = _recorded_solve(ref, data)
    assert not any(usual in c for c in default.caveats)


@pytest.mark.xdist_group("magnetic-p1-fallback")
def test_a_plan_that_frees_the_lattice_strain_moves_no_held_cell(p1_solved):
    """The strains between the parent's cell and the child's are cell rows under
    another name.  Freed by a caller's glob they moved the held cell of the
    12.64 classes, and the solve named 12.64 on this P-1 truth."""
    ref, data = p1_solved[0], p1_solved[3]
    plan = rx.RefinementPlan(stages=[rx.Stage("all", [
        "phases.*.scale", "instrument.background.c*", "*cell*",
        "phases.*.atoms.*.biso", "phases.*.atoms.*.moment.dof*"])])
    solution = rx.solve_magnetic(ref, data, sites=["Cr1"], ion="Cr3+", k=K,
                                 plan=plan)
    parent = ref.fitted_structure.phases[0]
    a, c = parent.cell.a.value, parent.cell.c.value
    refined = [t for t in solution.trials if t.status == "refined"]
    assert len(refined) == 4
    for t in refined:
        lengths = t._structure.phases[0].cell.lengths_angles()
        assert lengths[:3] == pytest.approx((a, 2.0 * a, np.hypot(a, c)), abs=1e-9)
        assert lengths[4:] == pytest.approx((90.0, 90.0), abs=1e-9)
    assert solution.verdict != "solved" or solution.best.bns_number == "2.7"


@pytest.mark.xdist_group("magnetic-p1-fallback")
def test_a_tied_row_a_plan_names_is_not_called_a_glob_that_matches_nothing(
        p1_solved):
    """``phases.*.atoms.W1_2.biso`` names a row the tie drives: the caveat says so."""
    ref, data = p1_solved[0], p1_solved[3]
    named, typo = "phases.*.atoms.W1_2.biso", "phases.*.atoms.*.bisso"
    plan = rx.RefinementPlan(stages=[rx.Stage("all", [
        "phases.*.scale", named, typo, "phases.*.atoms.*.moment.dof*"])])
    solution = rx.solve_magnetic(ref, data, sites=["Cr1"], ion="Cr3+", k=K,
                                 plan=plan)
    tied = [c for c in solution.caveats if named in c]
    assert tied and all("held, tied or fixed" in c and typo not in c for c in tied)
    assert any(typo in c and "matches nothing" in c for c in solution.caveats)


@pytest.mark.xdist_group("magnetic-i4-fallback")
def test_a_held_reference_closes_at_the_number_its_trials_settle_to(i4_case):
    """A plan that frees a magnetic width settles its ``"auto"`` closing window on
    the trial's table.  The held reference has no width row, so it is given that
    number, and its plan leaves out the cell as the trial's does."""
    from rietx.schemas.plan import CLOSING_WINDOW_TOL
    from rietx.strategy import magnetic as m

    ref, data, _statement = i4_case
    plan = rx.RefinementPlan(stages=[
        rx.Stage("moment", ["phases.*.scale", "phases.*.cell.*",
                            "phases.*.atoms.*.moment.dof*"]),
        rx.Stage("width", ["phases.*.magnetic_lor_size"])])
    assert plan.closing_window_tol == "auto"
    seen, real = [], m._fit

    def fit(structure, instrument, data_, plan_, *args, **kw):
        if all(a.moment is None for a in structure.phases[0].atoms):
            seen.append(plan_)
        return real(structure, instrument, data_, plan_, *args, **kw)

    with mock.patch.object(m, "_fit", fit):
        rx.solve_magnetic(ref, data, sites=["Cr1"], ion="Cr3+", k=I4_K, plan=plan)
    assert seen
    for reference in seen:
        assert reference.closing_window_tol == CLOSING_WINDOW_TOL
        assert not any("cell" in g for stage in reference.stages for g in stage.turn_on)


@pytest.mark.xdist_group("magnetic-i4-fallback")
def test_a_plan_that_fits_no_moment_is_refused_on_a_held_child_too(i4_case):
    """Refused before any fit, on a class only the fallback can state."""
    from rietx.strategy import magnetic as m

    ref, data, _statement = i4_case
    plan = rx.RefinementPlan(stages=[
        rx.Stage("nuclear", ["phases.0.scale", "phases.*.cell.*"])])
    with mock.patch.object(m, "_fit") as fit, \
            pytest.raises(ValueError, match="leaves no moment free at its end"):
        rx.solve_magnetic(ref, data, sites=["Cr1"], ion="Cr3+", k=I4_K, plan=plan)
    fit.assert_not_called()


def test_the_parent_route_is_still_tied_only_on_request():
    """k = (0, 0, 1/2) on P 4/m m m keeps the parent's group: no row by default."""
    from tests.test_magnetic_k_trials import true_k_and_data

    ref, data, _truth = true_k_and_data.__wrapped__()
    free = rx.solve_magnetic(ref, data, sites=["Mn1"], ion="Mn3+", k=(0, 0, "1/2"))
    assert free.verdict == "solved", free.reason
    assert not any(d.code == "SOLVE_B_TIED_PER_PARENT_SITE" for d in free.diagnostics)
    assert not any("nuclear_group='magnetic'" in c for c in free.caveats)


# ----------------------------------------------------------------- acceptance


@pytest.mark.slow
@pytest.mark.parametrize("magnitude,plant", [
    (1.0, None), (3.0, "biso2"), (3.0, "strain")])
def test_the_p1_family_is_solved_right_or_abstained_never_wrong(magnitude, plant):
    """At ``magnitude=1``, and with a P-1 strain the held cell cannot fit, the P-1
    trial lands on its nested 12.64 chi2 (an honest tie).  A tie charged at
    the free amplitudes (6 against 3) reads as a 12.64 lead of 3 ln N_eff;
    charged at the determinable rank (4 against 3, #2273) it is inside the
    tie width and abstains.  So a wrong pick is expected only while the P-1
    trial is charged above its determinable count, and fails otherwise."""
    ref, data = _p1_truth(magnitude, plant)
    solution = rx.solve_magnetic(ref, data, sites=["Cr1"], ion="Cr3+", k=K)
    if solution.verdict == "solved" and solution.best.bns_number != "2.7":
        p1 = next(t for t in solution.trials
                  if t.bns_number == "2.7" and t.status == "refined"
                  and t.delta_bic is not None and t.delta_bic > 0)
        assert p1.n_moment_parameters > p1.determinable_amplitudes, solution.reason
        pytest.xfail(f"an equal-chi2 nested tie charged at {p1.n_moment_parameters} "
                     f"free amplitudes against {p1.determinable_amplitudes} "
                     f"determinable: {solution.reason}")
    if solution.verdict == "solved":
        assert solution.best.bns_number == "2.7", solution.reason
    else:
        assert solution.verdict == "abstained", solution.reason
        assert any(t.bns_number == "2.7"
                   for t in solution.trials if t.class_index in solution.tied)


@pytest.mark.slow
@pytest.mark.parametrize("magnitude,plant", [(1.0, None), (3.0, None), (3.0, "biso")])
def test_a_1264_truth_is_solved_right_or_abstained_with_its_nested_p1(
        magnitude, plant):
    """A 12.64 truth's P-1 subgroup class fits it equally: an honest tie."""
    from rietx.crystallography.magnetic.isotropy import candidates
    from rietx.crystallography.magnetic.supercell import magnetic_supercell
    from tests.test_acceptance_magnetic import _trirutile
    from tests.test_magnetic_solve import neutron, nuclear_fit, simulate

    parent = _trirutile().phases[0]
    cr = next(a for a in parent.atoms if a.label == "Cr1")
    truth = next(c for c in candidates(
        parent.space_group, (cr.x.value, cr.y.value, cr.z.value), K
    ).verified_only() if c.bns_number == "12.64")
    st = magnetic_supercell(parent, truth, magnetic_species=["Cr1"],
                            ion={"Cr1": "Cr3+"}, magnitude=magnitude,
                            nuclear_group="magnetic")
    if plant == "biso":
        counts: dict[int, int] = {}
        for (parent_index, _c), atom in zip(st.site_map, st.phase.atoms, strict=True):
            n = counts.get(parent_index, 0)
            atom.biso.value = 0.15 if n % 2 == 0 else 0.85
            counts[parent_index] = n + 1
    instrument = neutron()
    data = simulate(st.phase, instrument)
    ref = nuclear_fit(_trirutile().phases[0], data, instrument)
    solution = rx.solve_magnetic(ref, data, sites=["Cr1"], ion="Cr3+", k=K)
    if solution.verdict == "solved":
        assert solution.best.bns_number == "12.64", solution.reason
    else:
        assert solution.verdict == "abstained", solution.reason
        tied = {t.bns_number for t in solution.trials if t.class_index in solution.tied}
        assert "12.64" in tied, solution.reason


def _ba(t: float):
    from rietx.schemas.common import Parameter
    from tests.test_magnetic_series import BA_ATOMS, BA_LAMBDA, BA_LOW, _ba_pattern

    def par(v):
        return Parameter(value=v)

    parent = rx.Phase(
        name="Ba2FeSbSe5", space_group="P n m a",
        cell=rx.Cell(a=par(12.650), b=par(9.140), c=par(9.170),
                     alpha=par(90.0), beta=par(90.0), gamma=par(90.0)),
        atoms=[rx.Atom(label=lab, species=sp, x=par(x), y=par(y), z=par(z),
                       occ=par(1.0), biso=Parameter(value=u * 8.0 * np.pi ** 2,
                                                    unit="A^2"))
               for lab, sp, x, y, z, u in BA_ATOMS])
    data = _ba_pattern(t)
    inst = rx.Instrument.constant_wavelength_neutron(BA_LAMBDA)
    inst.profile.w.value = 0.0025
    inst.profile.x.value = 0.0
    inst.background = rx.auto_background(
        data, two_theta_limits=(BA_LOW, float(data.two_theta[-1])),
        wavelength=BA_LAMBDA, seed=True).background
    bkg = ["phases.0.scale", "instrument.background.c*"]
    width = [f"instrument.profile.{k}" for k in "uvwx"]
    cell = ["instrument.zero_shift", "phases.0.cell.*"]
    xyz = ["phases.0.atoms.*.dof.*"]
    stages = [("scale_bkg", bkg), ("zero", bkg + cell[:1]), ("cell", bkg + cell),
              ("widths", bkg + cell + width), ("coords", bkg + cell + width + xyz),
              ("biso", bkg + cell + width + xyz + ["phases.0.atoms.*.biso"])]
    plan = rx.RefinementPlan(stages=[rx.Stage(n, list(p), max_iter=200)
                                     for n, p in stages], intermediate_ftol=1e-6)
    ref = rx.Refinement(rx.Structure(phases=[parent]), inst)
    ref.fit(data, plan=plan)
    return rx.solve_magnetic(ref, data, sites=["Fe1"], ion="Fe3+",
                             k=("1/2", "0", "1/2"))


@pytest.mark.slow
@pytest.mark.xdist_group("magnetic-ba2fesbse5")
def test_ba2fesbse5_at_1p5k_the_fe_pair_is_read_on_its_rms():
    """G4.1, 1.5 K, k = (1/2, 0, 1/2), on the fallback: the same winner as
    before the hold, and the two Fe orbits read as the pair the powder
    measures.  The published 4.13(4) mu_B is a different protocol (orbits
    tied equal), so it bounds the rms and does not validate it."""
    from tests.test_magnetic_series import BA_PUBLISHED_MU_B

    solution = _ba(1.5)
    assert solution.verdict == "solved", solution.reason
    best = solution.best
    assert best.bns_number == "11.55"
    paired = [r for r in best.moments if r.paired_with]
    assert paired and all(r.pair_supported for r in paired)
    rms = paired[0].paired_magnitude / np.sqrt(2.0)
    assert abs(rms - BA_PUBLISHED_MU_B) <= 0.5, rms
    biso = [a.biso.value for a in best._structure.phases[0].atoms]
    assert min(biso) > -0.5 and max(biso) < 5.0, (min(biso), max(biso))


@pytest.mark.slow
@pytest.mark.xdist_group("magnetic-ba2fesbse5")
def test_ba2fesbse5_at_100k_above_tn_has_nothing_to_solve():
    solution = _ba(100.0)
    assert solution.verdict == "nothing to solve", solution.reason


@pytest.mark.slow
@pytest.mark.parametrize("name,k", [("150K", None), ("4K", ("1/2", "0", "1/2"))])
def test_cr2wo6_on_the_fallback_has_nothing_to_solve(name, k):
    """HB-2A Cr2WO6: 150 K is above T_N; at 4 K the published k = (1/2, 0, 1/2)
    stated by hand is not what this pattern carries (rietx reads k = 0), so it
    is a second real null on the route."""
    from tests.test_acceptance_magnetic import DATA, NUCLEAR_STAGES, _fit, _instrument, _trirutile

    d150 = rx.read_pattern(DATA / "gsas2_hb2a_cr2wo6_150K.dat")
    ref, _ = _fit(_trirutile(), _instrument(), d150, NUCLEAR_STAGES,
                  closing_window_tol=None)
    data = d150
    if name == "4K":
        data = rx.read_pattern(DATA / "gsas2_hb2a_cr2wo6_4K.dat")
        ref, _ = _fit(ref.structure.model_copy(deep=True),
                      ref.instrument.model_copy(deep=True), data, NUCLEAR_STAGES,
                      closing_window_tol=None)
    kw = {"k": k} if k else {}
    solution = rx.solve_magnetic(ref, data, sites=["Cr1"], ion="Cr3+", **kw)
    assert solution.verdict == "nothing to solve", solution.reason
    assert any("nuclear_group='magnetic'" in c for c in solution.caveats)
