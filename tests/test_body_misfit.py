"""The rigid-body misfit check, ``Refinement.check_rigid_bodies`` (a follow-up to WP-1805).

Positive arm: a pattern made with WP-1803's C₆Br body, fitted with the same
body carrying its C–Br bond 0.3 Å too long, must be rejected by both statistics
and rank that bond first.  Negative arm: the right body must not be.  The check
returns numbers and no verdict (WP-2018), so ``rejected`` holds this file's
bars.  The statistics are the package's own model-comparison functions, pinned
rather than re-derived.

The released arm with riding hydrogens (WP-1989, #1008) is checked on acridine
form IX's deposited structure over a synthetic pattern: its parameter count,
each rider's parent vector, and the check fitting the public builder's arm.
Then the reading (WP-1989 part 2): the body with C2–C3 stretched is rejected and
ranks that bond first, the same stretch is not rejected with every member freed,
and the deposited body is not rejected.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from scipy.stats import f as f_dist

import tests.test_rigid_body as trb
from rietx import Refinement
from rietx.optimize.statistics import _chi2_absolute
from rietx.report.body_misfit import _element, rigid_body_misfit
from rietx.report.layer2 import _hamilton_f, delta_bic, hamilton_justified
from rietx.schemas.structure import Structure
from rietx.strategy.staged import RefinementPlan, Stage

pytestmark = pytest.mark.xdist_group("body-misfit")

#: The bars these tests hold a wrong and a right body to: the ones the removed
#: warning fired on.  They are the tests' own and the package has none.
P_BAR = 1e-3
BIC_BAR = 10.0


def rejected(row) -> bool:
    """Both statistics favour the released atoms past the bars, between two arms
    that each reached their optimum."""
    assert (row.status_body, row.status_released) == ("converged", "converged")
    assert row.chi2_ordered
    return row.p_value < P_BAR and row.delta_bic > BIC_BAR


def _fitted(stretch: float, **plan_kw):
    """The truth pattern, fitted with a body whose C–Br is ``stretch`` Å long;
    ``plan_kw`` are the fit's plan settings, which the check's arms inherit."""
    pattern = trb.synthesize(trb.body_structure(trb.Q_TRUE))
    orig = trb.c6br

    def stretched():
        p = orig()
        u = (p[6] - p[0]) / np.linalg.norm(p[6] - p[0])
        p[6] = p[6] + stretch * u
        return p

    trb.c6br = stretched
    try:
        start = trb.body_structure(trb.Q_TRUE)
    finally:
        trb.c6br = orig
    ref = Refinement(start, trb.INS, history=False)
    ref.fit(pattern, plan=RefinementPlan(stages=[
        Stage("body", trb.BODY_GLOBS, max_iter=200)], **plan_kw))
    return ref, pattern


def _png(arms, stem="body_misfit"):
    """An ``on_arm`` hook saving each arm's obs/calc/diff (tests/CLAUDE.md § Running)."""
    def hook(body, arm, result):
        arms.append((arm, result))
        trb._save_fit_png(result, f"{stem}_{body}_{arm}")
    return hook


@pytest.fixture(scope="module")
def right():
    ref, pattern = _fitted(0.0)
    arms: list = []
    out = ref.check_rigid_bodies(pattern, on_arm=_png(arms))
    return out, arms


@pytest.fixture(scope="module")
def wrong():
    ref, pattern = _fitted(0.3)
    arms: list = []
    out = ref.check_rigid_bodies(pattern, on_arm=_png(arms))
    return out, arms


def test_a_wrong_body_is_rejected_and_its_bond_ranks_first(wrong):
    wrong, _ = wrong
    (row,) = wrong.rows
    assert rejected(row)
    assert row.chi2_released < row.chi2_body
    label, template, released, dev = row.deviations[0]
    assert label == "C0–Br"
    assert template == pytest.approx(2.20, abs=1e-6)
    # the data pull it most of the way back to the true 1.90 Å
    assert released < 2.0 and dev < -5.0
    # the row says it, and the check warns of nothing
    assert wrong.diagnostics == []


def test_the_right_body_is_not_rejected(right):
    right, _ = right
    (row,) = right.rows
    assert not rejected(row)
    assert row.p_value > P_BAR and row.delta_bic < 0.0
    assert right.diagnostics == []
    # the released atoms stay within their restraint widths of the template
    assert max(abs(d[3]) for d in row.deviations) < 2.0


def test_a_short_refit_is_reported_beside_its_numbers():
    """One iteration per arm: a released arm stopped on its budget has not
    shown the body fits, so the row and a warning say it stopped (WP-2220).
    The fit keeps the solver's 1e-9 stop, which its arms inherit: from the
    truth the shift test (WP-2317 R6) would call one iteration converged."""
    ref, pattern = _fitted(0.0, shift_over_esd_tol=None)
    out = ref.check_rigid_bodies(pattern, max_iter=1)
    (row,) = out.rows
    assert row.status_released == "max_iter" or not row.chi2_ordered
    (diag,) = out.diagnostics
    assert diag.code == "COMPARISON_UNCONVERGED"
    assert diag.message.startswith("Rigid body") and "'max_iter'" in diag.message
    assert len(diag.where) == 7


def test_the_statistics_are_the_packages_own(wrong):
    wrong, _ = wrong
    (row,) = wrong.rows
    assert row.delta_bic == pytest.approx(delta_bic(
        row.chi2_body, row.chi2_released, row.n_points, row.n_added,
        n_effective=row.n_effective))
    assert row.n_added == 3 * 7 - 6        # seven free atoms against a 6-DOF pose
    f, dof = _hamilton_f(row.chi2_body, row.chi2_released, row.n_points,
                         row.n_free_body, row.n_added, n_effective=row.n_effective)
    assert row.f_statistic == f
    assert row.p_value == pytest.approx(float(f_dist.sf(f, row.n_added, dof)))
    assert hamilton_justified(row.chi2_body, row.chi2_released, row.n_points,
                              row.n_free_body, row.n_added, alpha=1e-3,
                              n_effective=row.n_effective)


def test_a_held_body_is_charged_the_parameters_it_released():
    """A body in a phase the pattern has none of: both arms hold the whole
    phase, so the solver's counts are equal, and the released arm still states
    3 per atom less the body's 6 (WP-2018, pair C22)."""
    from tests.test_schemas import make_lab6

    host = make_lab6()
    host.phases[0].scale.value = 1e-3
    pattern = trb.synthesize(host)
    body = trb.body_structure(trb.Q_TRUE).phases[0]
    body.scale.value = 1e-9
    ref = Refinement(Structure(phases=[host.phases[0], body]), trb.INS, history=False)
    ref.fit(pattern, plan=RefinementPlan(stages=[Stage("body", trb.BODY_GLOBS)]))
    arms: list = []
    (row,) = ref.check_rigid_bodies(pattern, on_arm=_png(arms, "body_misfit_held")).rows
    assert [len(r.stages[-1].held) for _, r in arms] == [6, 21]
    assert (row.n_added, row.n_charged) == (0, 15)
    assert row.delta_bic == pytest.approx(delta_bic(
        row.chi2_body, row.chi2_released, row.n_points, 15, n_effective=row.n_effective))
    assert row.delta_bic < -15.0 and row.p_value > P_BAR


def test_an_undefined_hamilton_test_reads_none(monkeypatch):
    """With fewer effective observations than parameters F has no degrees of
    freedom, and a p-value of 1 would read as a body the data accept."""
    ref, pattern = _fitted(0.3)
    monkeypatch.setattr("rietx.optimize.statistics.effective_sample_size",
                        lambda n, inflation: 10.0)
    (row,) = ref.check_rigid_bodies(pattern, max_iter=1).rows
    assert row.n_effective == 10.0
    assert row.f_statistic is None and row.p_value is None


def test_an_undefined_delta_bic_reads_none(monkeypatch):
    """A χ² that is not positive leaves no ratio, and a ΔBIC of 0 would read as
    data that prefer neither shape."""
    ref, pattern = _fitted(0.3)
    monkeypatch.setattr("rietx.optimize.statistics._chi2_absolute", lambda s: 0.0)
    (row,) = ref.check_rigid_bodies(pattern, max_iter=1).rows
    assert row.delta_bic is None


@pytest.mark.parametrize("keyword, field", [("alpha", "p_value"),
                                            ("bic_threshold", "delta_bic")])
def test_a_removed_limit_is_refused_before_any_fit(monkeypatch, keyword, field):
    """The two limits went with the warning (WP-2018), and the refusal names the
    field to compare instead."""
    ref, pattern = _fitted(0.3)

    def no_fit(*a, **k):
        raise AssertionError("an arm was fitted")
    monkeypatch.setattr("rietx.report.body_misfit._fit", no_fit)
    with pytest.raises(TypeError, match=rf"check_rigid_bodies\(\) has no keyword "
                                        rf"'{keyword}'.*{field}"):
        ref.check_rigid_bodies(pattern, **{keyword: 1e-3})
    with pytest.raises(TypeError, match="unexpected keyword argument 'bond_sigm'"):
        ref.check_rigid_bodies(pattern, bond_sigm=0.02)


def test_no_body_no_rows():
    from tests.test_coordinates import make_rutile, synthesize_rutile
    pattern = synthesize_rutile()
    ref = Refinement(make_rutile(), trb.INS, history=False)
    ref.fit(pattern, plan=RefinementPlan(stages=[Stage("s", ["phases.*.scale"])]))
    out = rigid_body_misfit(ref, pattern)
    assert out.rows == [] and out.diagnostics == []


def test_chi2_absolute_is_the_unreduced_sum():
    # the helper the check reads its χ² through: reduced × (N − P)
    class S:
        chi2, n_points, n_free_parameters = 2.0, 110, 10
    assert _chi2_absolute(S) == pytest.approx(200.0)


def test_both_arms_leave_their_pngs(wrong):
    _, arms = wrong
    assert [a for a, _ in arms] == ["body", "released"]
    for arm in ("body", "released"):
        assert (trb.OUT / f"body_misfit_c6br_{arm}.png").stat().st_size > 0


def test_the_species_parser_is_the_packages_one():
    assert _element("Br1-") == "Br" and _element("C") == "C"
    with pytest.raises(ValueError):
        _element("Qq")          # the regex took "Q" and let gemmi pick a placeholder


def test_an_unfitted_refinement_is_refused():
    pattern = trb.synthesize(trb.body_structure(trb.Q_TRUE))
    ref = Refinement(trb.body_structure(trb.Q_TRUE), trb.INS, history=False)
    with pytest.raises(ValueError, match="fitted"):
        ref.check_rigid_bodies(pattern)


def test_the_arms_carry_the_callers_declarations():
    """2θ limits reach both arms; a tie on the body is dropped from the released one."""
    ref, pattern = _fitted(0.0)
    n_full = len(pattern.two_theta)
    ref.tie("phases.0.rigid_bodies.0.origin.dof.1", "phases.0.rigid_bodies.0.origin.dof.0")
    ref.fit(pattern, two_theta_limits=(10.0, 40.0), plan=RefinementPlan(stages=[
        Stage("body", trb.BODY_GLOBS, max_iter=200)]))
    arms: list = []
    out = ref.check_rigid_bodies(pattern, on_arm=_png(arms, "body_misfit_limited"))
    arms = [r for _, r in arms]
    assert all(r.statistics.n_points < n_full for r in arms)
    assert all(r.statistics.n_points == arms[0].statistics.n_points for r in arms)
    (row,) = out.rows
    assert row.dropped == ["tie phases.0.rigid_bodies.0.origin.dof.1"]


def _chain_structure(stretch: float):
    """A ring with a bromoethyl-like arm: ring C0 – C6 – Br, the C0–C6 bond
    ``stretch`` Å too long.  An interior bond: both its ends have restrained
    neighbours, unlike the terminal C–Br of the C₆Br body."""
    ring = trb.c6br()[:6]
    u = ring[0] / np.linalg.norm(ring[0])
    c6 = ring[0] + (1.52 + stretch) * u
    br = c6 + 1.95 * (u * 0.5 + np.array([0.0, 0.866, 0.0]))
    pts = np.vstack([ring, c6, br])
    seed = trb.Atom(label="seed", species="C", x=trb.Parameter(value=0.0),
                    y=trb.Parameter(value=0.0), z=trb.Parameter(value=0.0))
    phase = trb.Phase(name="arm", space_group="P-1", cell=trb._cell(), atoms=[seed],
                      scale=trb.Parameter(value=1e-2, min=0.0, transform="softplus"))
    phase = trb.add_body(phase, "arm", [f"C{i}" for i in range(7)] + ["Br"],
                         ["C"] * 7 + ["Br"], pts, (0.31, 0.42, 0.27),
                         orientation=trb.Q_TRUE, biso=2.0)
    phase = trb.Phase.model_validate({**phase.model_dump(),
                                      "atoms": phase.model_dump()["atoms"][1:]})
    return trb.Structure(phases=[phase])


def test_an_interior_bond_error_is_rejected_and_ranked():
    """The acceptance case (#775): a C–C bond 0.3 Å long, in a molecule where
    its neighbours' restraints share the error."""
    pattern = trb.synthesize(_chain_structure(0.0))
    ref = Refinement(_chain_structure(0.3), trb.INS, history=False)
    ref.fit(pattern, plan=RefinementPlan(stages=[
        Stage("body", trb.BODY_GLOBS, max_iter=200)]))
    (row,) = ref.check_rigid_bodies(pattern, on_arm=_png([], "body_misfit_chain")).rows
    assert rejected(row)
    assert "C0–C6" in [d[0] for d in row.deviations[:3]]


def _held_torsion(structure):
    """``structure``'s arm body with a held torsion about C0–C6 turning Br, at
    the template's own angle, so the truth is reachable with it held."""
    doc = structure.model_dump()
    doc["phases"][0]["rigid_bodies"][0]["torsions"] = [
        {"name": "c0c6", "axis": ("C0", "C6"), "moves": ["Br"], "angle": 0.0, "vary": False}]
    return trb.Structure.model_validate(doc)


@pytest.mark.parametrize("stretch", [0.0, 0.3])
def test_a_plain_body_with_a_held_torsion_is_judged_on_its_template(stretch):
    """R8 (rigid-body audit, F4): a plain body's held torsion.  The body arm
    frees only the torsions the caller's fit refined (ruled by Yue 2026-12-15,
    the same rule for a Z body), so this one stays fixed.  The torsion held at the truth, the
    right body stays silent and a C0–C6 bond 0.3 Å long, which no turn about
    that bond can mend, fires and is named; either way the check leaves the
    caller's torsion as it found it, held and at its angle."""
    pattern = trb.synthesize(_held_torsion(_chain_structure(0.0)))
    ref = Refinement(_held_torsion(_chain_structure(stretch)), trb.INS, history=False)
    ref.fit(pattern, plan=RefinementPlan(stages=[
        Stage("body", trb.BODY_GLOBS, max_iter=200)]))
    (row,) = ref.check_rigid_bodies(
        pattern, on_arm=_png([], f"body_misfit_held_torsion_{stretch}")).rows
    if stretch:
        assert rejected(row)
        assert "C0–C6" in [d[0] for d in row.deviations[:3]]
    else:
        assert not rejected(row)
    (tor,) = ref.fitted_structure.phases[0].rigid_bodies[0].torsions
    assert tor.vary is False and tor.angle == 0.0


TWIST = "phases.0.rigid_bodies.0.torsions.0.twist"


class _BodyArm(Exception):
    """Carries the body arm's result out of the check, before the released arm."""


def _body_arm(ref, pattern):
    """The rows the body arm of ``ref``'s check refined, from its own result."""
    def stop(_body, arm, result):
        raise _BodyArm(arm, result)

    with pytest.raises(_BodyArm) as caught:
        ref.check_rigid_bodies(pattern, on_arm=stop)
    arm, result = caught.value.args
    assert arm == "body"
    return {p.path for p in result.parameters if p.vary}


@pytest.mark.parametrize("fit_frees", [False, True])
@pytest.mark.parametrize("declared", [False, None])
def test_the_body_arm_of_a_plain_body_frees_only_the_torsions_the_fit_refined(
        fit_frees, declared):
    """R8 (Yue 2026-12-15): a torsion the caller's fit refined is free in the
    body arm, and one the fit left where it stood is not, whatever it is set to
    by the time the check runs.  A fit refuses a plan that never frees a row set
    to refine (WP-2341), so the two can differ only by a setting written after
    the fit, which is how this test writes them apart."""
    pattern = trb.synthesize(_held_torsion(_chain_structure(0.0)))
    ref = Refinement(_held_torsion(_chain_structure(0.0)), trb.INS, history=False)
    ref.set_vary(TWIST, None if fit_frees else declared)
    ref.fit(pattern, plan=RefinementPlan(stages=[
        Stage("body", [*trb.BODY_GLOBS, *([TWIST] if fit_frees else [])], max_iter=5)]))
    if not fit_frees:
        ref.set_vary(TWIST, True)
    assert (TWIST in _body_arm(ref, pattern)) is fit_frees


def test_a_torsion_an_earlier_run_stage_freed_is_free_in_the_body_arm():
    """A ``run_stage`` result holds its own stage alone, so the ladder's earlier
    stages are read off the rows the last one left free."""
    pattern = trb.synthesize(_held_torsion(_chain_structure(0.0)))
    ref = Refinement(_held_torsion(_chain_structure(0.0)), trb.INS, history=False)
    ref.set_vary(TWIST, None)
    for name, globs in (("body", trb.BODY_GLOBS), ("twist", [TWIST]), ("last", [])):
        ref.run_stage(pattern, Stage(name, list(globs), max_iter=5))
    assert not any(TWIST in st.freed for st in ref.result_.stages)
    assert TWIST in _body_arm(ref, pattern)


@pytest.mark.parametrize("after", [None, True])
def test_a_torsion_fixed_at_a_wrong_value_is_no_all_clear(after):
    """What R8 protects: the caller fixed the arm 10° from the truth, the data
    disagree, and the check says so.  A body arm that freed the torsion would
    turn it to the truth (χ² 25 827 → 3 418, the released arm's own 3 404) and
    report a body the data accept."""
    from rietx.crystallography.bodies import place_body_atoms

    pattern = trb.synthesize(_held_torsion(_chain_structure(0.0)))
    wrong = _held_torsion(_chain_structure(0.0))
    wrong.phases[0].rigid_bodies[0].torsions[0].angle = 10.0
    wrong.phases[0] = place_body_atoms(wrong.phases[0])
    ref = Refinement(wrong, trb.INS, history=False)
    ref.fit(pattern, plan=RefinementPlan(stages=[
        Stage("body", trb.BODY_GLOBS, max_iter=200)]))
    if after:
        ref.set_vary(TWIST, True)
    arms: list = []
    (row,) = ref.check_rigid_bodies(
        pattern, on_arm=_png(arms, f"body_misfit_wrong_torsion_{after}")).rows
    assert rejected(row)


def test_a_row_the_caller_set_to_refine_does_not_refuse_the_check():
    """A cell set to refine is free in every fit, and neither arm names it: each
    holds it where the fit left it, as it holds a cell a plan freed (WP-2341)."""
    counts = []
    for setting in (None, True):
        pattern = trb.synthesize(_chain_structure(0.0))
        ref = Refinement(_chain_structure(0.0), trb.INS, history=False)
        ref.set_vary("phases.0.cell.a", setting)
        ref.fit(pattern, plan=RefinementPlan(stages=[
            Stage("body", [*trb.BODY_GLOBS, "phases.0.cell.a"], max_iter=20)]))
        arms: list = []
        (row,) = ref.check_rigid_bodies(
            pattern, on_arm=_png(arms, f"body_misfit_cell_{setting}")).rows
        assert not any("phases.0.cell.a" in {p.path for p in r.parameters} for _, r in arms)
        counts.append((row.n_free_body, row.n_added, rejected(row)))
        assert ref.structure.phases[0].cell.a.vary is setting
    assert counts[0] == counts[1]


# ------------------------------------------- riding hydrogens (WP-1989, #1008)
ACRIDINE_HEAVY = ["N1"] + [f"C{i}" for i in range(1, 14)]
ACRIDINE_H = [f"H{i}" for i in range(1, 10)]
RIDING_GLOBS = ("phases.*.scale", "instrument.background.*")


def _acridine():
    """COD 2242872's 14 heavy atoms and 9 aromatic H riding at 0.93 Å, as #1008
    built it, on a synthetic Cu pattern of that structure."""
    from rietx.crystallography.bodies import body_from_atoms, place_body_atoms
    from rietx.crystallography.cif import structure_from_cif
    from rietx.crystallography.riding import set_riding_lengths

    ph = structure_from_cif(str(Path(__file__).parent / "data" / "cod_2242872.cif")).phases[0]
    body = body_from_atoms(ph, ACRIDINE_HEAVY + ACRIDINE_H, "acridine")
    body = set_riding_lengths(body, {h: "aromatic_CH" for h in ACRIDINE_H}, "xray")
    ph = place_body_atoms(ph.model_copy(update={"rigid_bodies": [body]}))
    ph.scale.value = 8e-4           # about 1e4 counts at the strongest peak
    return trb.Structure(phases=[ph])


@pytest.fixture(scope="module")
def acridine():
    structure = _acridine()
    tt = np.arange(5.0, 45.0, 0.02)
    blank = trb.PatternData(two_theta=tt.tolist(), intensity=np.zeros_like(tt).tolist())
    model = trb.compile_model(structure, trb.INS, blank, mode="rietveld")
    table = trb.ParameterTable(structure, trb.INS)
    y = model.evaluate(table.decode(table.x0())) + 30.0
    y = np.random.default_rng(1989).poisson(np.maximum(y, 1.0)).astype(float)
    pattern = trb.PatternData(two_theta=model.tt.tolist(), intensity=y.tolist())
    ref = Refinement(structure, trb.INS, history=False)
    ref.fit(pattern, plan=RefinementPlan(stages=[Stage("body", trb.BODY_GLOBS, max_iter=200)]))
    arms: list = []
    out = ref.check_rigid_bodies(pattern, free=RIDING_GLOBS,
                                 on_arm=_png(arms, "body_misfit_acridine"))
    return ref, pattern, out, dict(arms)


def _by_hand(ref, pattern, arm, stem, globs=RIDING_GLOBS):
    """The arm fitted through the public verbs only, as the manual spells it;
    its obs/calc/diff goes to ``tests/output/{stem}.png``.  It carries none of
    ``ref``'s own ties, holds, 2θ limits or plan settings, so it matches the
    check's arm only where those are defaults or not refined."""
    hand = Refinement(arm.structure, ref.instrument, history=False)
    for path, source in arm.ties.items():
        hand.tie(path, source)
    res = hand.fit(pattern, telemetry=False, plan=RefinementPlan(
        stages=[Stage("misfit_check", [*globs, *arm.free], max_iter=200)],
        closing_window_tol=None))
    trb._save_fit_png(res, stem)
    return hand, res


def _cart(phase, label):
    from rietx.params.derived import cartesian_frame
    m = np.asarray(cartesian_frame(phase.cell.lengths_angles()))
    (a,) = [a for a in phase.atoms if a.label == label]
    return m @ np.array([a.x.value, a.y.value, a.z.value])


def test_the_released_arm_adds_the_heavy_atoms_less_the_pose(acridine):
    """Δk is read off the fit: 3 per heavy atom less the body's 6 pose DOFs."""
    ref, _, out, _ = acridine
    (row,) = out.rows
    assert row.n_added == 3 * len(ACRIDINE_HEAVY) - 6 == 36
    arm = ref.released_arm("acridine")
    assert arm.freed == ACRIDINE_HEAVY
    assert arm.riders == {f"H{i}": f"C{i}" for i in range(1, 10)}
    assert len(arm.ties) == 3 * len(ACRIDINE_H)
    # no restraint reaches a rider: its bond is held by the tie
    assert not any(set(ACRIDINE_H) & {r.atom_i, r.atom_j, getattr(r, "atom_k", None)}
                   for r in arm.restraints)


def test_freeing_every_member_is_the_arm_issue_1008_measured(acridine):
    """``freed=`` all 23 members is the 63-parameter arm, no rider and no tie."""
    ref, pattern, out, _ = acridine
    arm = ref.released_arm("acridine", freed=ACRIDINE_HEAVY + ACRIDINE_H)
    assert arm.riders == {} and arm.ties == {}
    _, res = _by_hand(ref, pattern, arm, "body_misfit_acridine_all_freed")
    (row,) = out.rows
    assert res.statistics.n_free_parameters - row.n_free_body == 3 * 23 - 6 == 63


def test_the_check_fits_the_public_arm(acridine):
    """One code path: the check's released χ² is the hand-fitted public arm's."""
    from rietx.optimize.statistics import _chi2_absolute
    ref, pattern, out, arms = acridine
    _, res = _by_hand(ref, pattern, ref.released_arm("acridine"), "body_misfit_acridine_public_arm")
    (row,) = out.rows
    assert _chi2_absolute(res.statistics) == pytest.approx(row.chi2_released, rel=1e-10)
    assert res.statistics.n_free_parameters == arms["released"].statistics.n_free_parameters


def test_each_rider_keeps_its_parent_vector(acridine):
    """At a held cell the parent–H vector is the placed one to 1e-10 Å, while
    the parents themselves moved."""
    ref, pattern, _, _ = acridine
    arm = ref.released_arm("acridine")
    hand, _ = _by_hand(ref, pattern, arm, "body_misfit_acridine_rider_vectors")
    before, after = arm.structure.phases[0], hand.fitted_structure.phases[0]
    moved = []
    for h, p in arm.riders.items():
        v0 = _cart(before, h) - _cart(before, p)
        v1 = _cart(after, h) - _cart(after, p)
        assert np.abs(v1 - v0).max() < 1e-10
        assert np.linalg.norm(v0) == pytest.approx(0.93, abs=1e-9)
        moved.append(np.linalg.norm(_cart(after, p) - _cart(before, p)))
    assert max(moved) > 1e-3


def test_at_a_refined_cell_the_vector_follows_the_cell(acridine):
    """The tie is fractional, so a refined cell carries the vector with it:
    v₁ = M₁·M₀⁻¹·v₀, which no longer keeps its length."""
    from rietx.params.derived import cartesian_frame
    ref, pattern, _, _ = acridine
    arm = ref.released_arm("acridine")
    hand, _ = _by_hand(ref, pattern, arm, "body_misfit_acridine_free_cell", (*RIDING_GLOBS, "phases.*.cell.*"))
    before, after = arm.structure.phases[0], hand.fitted_structure.phases[0]
    m0 = np.asarray(cartesian_frame(before.cell.lengths_angles()))
    m1 = np.asarray(cartesian_frame(after.cell.lengths_angles()))
    assert not np.allclose(m0, m1, atol=1e-9)
    for h, p in arm.riders.items():
        v0 = _cart(before, h) - _cart(before, p)
        v1 = _cart(after, h) - _cart(after, p)
        assert np.abs(v1 - m1 @ np.linalg.solve(m0, v0)).max() < 1e-10


def test_the_builder_refuses_what_it_cannot_build(acridine):
    ref, _, _, _ = acridine
    with pytest.raises(ValueError, match="no rigid body named 'benzene'"):
        ref.released_arm("benzene")
    with pytest.raises(ValueError, match="not members"):
        ref.released_arm("acridine", freed=["C1", "Q7"])


# ------------------------------------- the verdict with riding H (WP-1989 part 2)
#: How far C3 moves along C2→C3 on the synthetic pattern.  #1008 stretched
#: 0.3 Å, but on this cleaner pattern 0.3 Å also fires with every member freed
#: (ΔBIC +25 at the fixture's seed, +9 at seed 7), so only a smaller stretch
#: tells the riding arm from the 63-parameter one.  At 0.2 Å the riding arm gave
#: ΔBIC +77 to +95 and the all-freed arm −79 to −100 over seeds 1989, 7, 11
#: and 23.  #1008's own 0.3 Å on the deposited pattern is asserted in
#: ``tests/test_acceptance_acridine_ix.py``.
ACRIDINE_STRETCH = 0.2


def _stretch_c2c3(body, stretch: float):
    """``body`` with C3 moved ``stretch`` Å along C2→C3 in its template and H3
    moved with it, so the C3–H3 vector is kept: #1008's positive arm."""
    tpl = np.array(body.template, dtype=float)
    i2, i3, ih3 = (body.atoms.index(lab) for lab in ("C2", "C3", "H3"))
    u = (tpl[i3] - tpl[i2]) / np.linalg.norm(tpl[i3] - tpl[i2])
    tpl[[i3, ih3]] += stretch * u
    return body.model_copy(update={"template": [tuple(map(float, t)) for t in tpl]})


@pytest.fixture(scope="module")
def acridine_stretched(acridine):
    """The deposited structure's synthetic pattern, fitted with a body whose
    C2–C3 is ``ACRIDINE_STRETCH`` Å too long."""
    from rietx.crystallography.bodies import place_body_atoms

    _, pattern, _, _ = acridine
    ph = _acridine().phases[0]
    ph = place_body_atoms(ph.model_copy(update={
        "rigid_bodies": [_stretch_c2c3(ph.rigid_bodies[0], ACRIDINE_STRETCH)]}))
    ref = Refinement(trb.Structure(phases=[ph]), trb.INS, history=False)
    ref.fit(pattern, plan=RefinementPlan(stages=[Stage("body", trb.BODY_GLOBS, max_iter=200)]))
    out = ref.check_rigid_bodies(pattern, free=RIDING_GLOBS,
                                 on_arm=_png([], "body_misfit_acridine_stretched"))
    return ref, pattern, out


def test_a_stretched_body_with_riding_h_is_rejected_and_its_bond_ranks_first(acridine_stretched):
    """#1008's case: with each H riding, both tests reject the stretched body
    and its stretched bond ranks first."""
    _, _, out = acridine_stretched
    (row,) = out.rows
    assert row.n_added == 36
    assert rejected(row)
    label, template, released, dev = row.deviations[0]
    assert label == "C2–C3"
    assert template == pytest.approx(1.4045 + ACRIDINE_STRETCH, abs=1e-4)
    # the data pull it most of the way back to the deposited 1.405 Å
    assert released < template - ACRIDINE_STRETCH / 2 and dev < -5.0


def test_the_stretch_is_not_rejected_with_every_member_freed(acridine_stretched):
    """The control for the test above: the arm 1.11.0 fitted, with the H freed
    too, charges 63 parameters and falls short of the ΔBIC bar on the same
    fits, so the rejection is the riding arm's."""
    ref, pattern, out = acridine_stretched
    (row,) = out.rows
    arm = ref.released_arm("acridine", freed=ACRIDINE_HEAVY + ACRIDINE_H)
    _, res = _by_hand(ref, pattern, arm, "body_misfit_acridine_stretched_all_freed")
    # a stalled control would pass the bar below for the wrong reason
    assert res.status == "converged"
    assert _chi2_absolute(res.statistics) < row.chi2_body
    added = res.statistics.n_free_parameters - row.n_free_body
    assert added == 63
    assert delta_bic(row.chi2_body, _chi2_absolute(res.statistics), row.n_points, added,
                     n_effective=row.n_effective) < BIC_BAR


def test_the_deposited_body_with_riding_h_is_not_rejected(acridine):
    """The negative arm: the body the pattern was made from is not rejected."""
    _, _, out, _ = acridine
    (row,) = out.rows
    assert row.n_added == 36
    assert not rejected(row) and out.diagnostics == []
    assert row.p_value > P_BAR and row.delta_bic < 0.0


# ---------------------------- a rider and its parent on different sites (review)
def _mirror_phase(parent_y: float, rider_y: float):
    """P 1 m 1 (the mirror at y = 0): a C and an H that may sit on it or off."""
    P = trb.Parameter
    cell = trb.Cell(a=P(value=7.0), b=P(value=8.0), c=P(value=9.0),
                    alpha=P(value=90.0), beta=P(value=100.0), gamma=P(value=90.0))
    return trb.Phase(name="m", space_group="P 1 m 1", cell=cell, atoms=[
        trb.Atom(label=lab, species=sp, x=P(value=x), y=P(value=y), z=P(value=z))
        for lab, sp, x, y, z in (("C1", "C", 0.1, parent_y, 0.2),
                                 ("H1", "H", 0.15, rider_y, 0.25))])


def test_a_parent_on_a_mirror_leaves_the_rider_held_in_the_direction_it_cannot_follow():
    from rietx.report.body_misfit import _rider_ties

    ties = _rider_ties(_mirror_phase(0.0, 0.1), 0, 1, 0)
    assert ties and all(src for src in ties.values()), ties     # no empty source
    ref = Refinement(trb.Structure(phases=[_mirror_phase(0.0, 0.1)]), trb.INS, history=False)
    for path, source in ties.items():
        ref.tie(path, source)           # the verb refuses an empty source


def test_a_rider_that_cannot_follow_its_parent_names_a_call_that_can_act():
    from rietx.report.body_misfit import _rider_ties

    with pytest.raises(ValueError, match="released_arm") as e:
        _rider_ties(_mirror_phase(0.1, 0.0), 0, 1, 0)
    assert "check_rigid_bodies takes no freed=" in str(e.value)


# ------------------------------- a site body is one molecule (WP-1816, #1987)
def _perhydropyrene_body():
    """COD 1550439's half molecule of C₁₆H₂₆ on the P2₁/n centre, as one body."""
    import tests.test_rigid_body_special as trs
    from rietx.crystallography.bodies import body_from_atoms

    phase = trs._perhydropyrene()
    body = body_from_atoms(phase, [a.label for a in phase.atoms], "C16H26",
                           origin=(0.0, 0.0, 0.0))
    return trs._with_body(phase, body)


def _restrained(arm):
    """Each released-arm restraint's value at the placed geometry, through
    the compiled model (so each image is the one the fit would measure)."""
    from rietx import Instrument, PatternData
    from rietx.model.forward import compile_model
    from rietx.model.restraints import summarise_restraints
    from rietx.params.vector import ParameterTable

    tt = np.arange(10.0, 30.0, 0.05)
    blank = PatternData(two_theta=tt.tolist(), intensity=np.zeros_like(tt).tolist())
    lab = Instrument.debye_scherrer(wavelength=1.5406)
    table = ParameterTable(arm.structure, lab)
    model = compile_model(arm.structure, lab, blank, mode="rietveld")
    return summarise_restraints(model.restraints, table.decode(table.x0())).rows


def test_the_released_arm_restrains_the_bonds_joining_a_site_body_to_its_image():
    """#1987: the half molecule's 21 own bonds, and the two bonds that join it
    to its inverted half, C1–C1′ (1.511 Å) and C3–C8′ (1.505 Å; its image
    C8–C3′ is the same restraint).  Each restraint measures its target at the
    placed geometry.  The arm before the fix restrained the 21 alone, so
    ``joining`` was empty."""
    from rietx.report.body_misfit import released_arm
    from rietx.schemas.structure import BondRestraint

    structure = _perhydropyrene_body()
    arm = released_arm(structure, "C16H26")
    bonds = [r for r in arm.restraints if isinstance(r, BondRestraint)]
    joining = sorted((r.atom_i, r.atom_j, round(r.target, 3))
                     for r in bonds if r.symmetry_j != ".")
    assert joining == [("C1", "C1", 1.511), ("C3", "C8", 1.505)]
    assert len(bonds) == 23
    rows = _restrained(arm)
    assert len(rows) == len(arm.restraints)
    assert max(abs(r.deviation) for r in rows) < 1e-9


def test_a_site_body_stored_cells_away_is_refused_with_the_way_out():
    """Its image is six cells from it, and a code holds four.  At the origin the message asks for, the arm is built and
    holds the same lengths."""
    from rietx.report.body_misfit import released_arm

    structure = _perhydropyrene_body()
    origin = structure.phases[0].rigid_bodies[0].origin
    origin.x.value += 3
    with pytest.raises(ValueError, match=r"rigid body 'C16H26'.*\(6, 0, 0\) cells away.*within the unit cell"):
        released_arm(structure, "C16H26")
    origin.x.value -= 3
    assert max(abs(r.deviation) for r in _restrained(released_arm(structure, "C16H26"))) < 1e-9


def test_a_disordered_site_body_restrains_nothing_to_its_other_orientation():
    """A body disordered across the centre (``disorder_group`` −1) is one
    molecule for contacts, but its inverted copy is its other orientation:
    the released arm restrains only the bonds among the stored atoms."""
    import tests.test_one_sided_restraints as tos
    from rietx.report.body_misfit import released_arm
    from rietx.schemas.structure import Structure, restraint_images

    arm = released_arm(Structure(phases=[tos._disordered()]), "nco")
    assert [type(r).__name__ for r in arm.restraints] == [
        "BondRestraint", "BondRestraint", "AngleRestraint"]
    # restraint_images leaves a None out, so count the images too: one a bond, two the angle
    assert [code for r in arm.restraints for *_, code in restraint_images(r)] == ["."] * 4


def test_the_check_names_a_site_body_image_with_a_prime():
    """The check on the perhydropyrene site body over its own synthetic
    pattern: the released arm's deviations carry the two joining bonds, the
    image primed (C1–C1′, C3–C8′), each measured at its image, and the right
    body does not fire."""
    import tests.test_rigid_body_special as trs

    structure = _perhydropyrene_body()
    tt = np.arange(8.0, 40.0, 0.02)
    pattern = trs._synthesize(structure, trs.LAB, tt, peak=1e5, background=50.0, seed=11)
    ref = Refinement(structure, trs.LAB, history=False)
    ref.fit(pattern, plan=RefinementPlan(stages=[
        Stage("scale", ["phases.*.scale", "instrument.background.*"], max_iter=50)]))
    arms: list = []
    out = ref.check_rigid_bodies(pattern, on_arm=_png(arms, "body_misfit_site"))
    (row,) = out.rows
    named = {lab: (t, r) for lab, t, r, _ in row.deviations}
    assert named["C1–C1′"][0] == pytest.approx(1.511, abs=1e-3)
    assert named["C3–C8′"][0] == pytest.approx(1.505, abs=1e-3)
    assert all(abs(r - t) < 0.05 for lab, (t, r) in named.items() if "–" in lab
               and lab.count("–") == 1)
    assert any("′" in lab for lab in named if lab.count("–") == 2)
    assert not rejected(row)
