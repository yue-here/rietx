"""The numbers a block test rests on, kept on its record (WP-1419, the machinery C4b reads).

``Refinement.distortion_block_tests`` keeps, beside C4a's rows: each row's fit
statuses, ``chi2_ordered`` and last shifts; the rows measured before each
restart, with every block's A_τ before and after; the blocks it did not hold,
with why; the reduced-child retest, run by default; and each row's
collinearity with the rest of the fit.  Everything here is a known answer, an
identity or a closed form, and each check has a positive arm a wrong
implementation fails.  No test reads a verdict: there is none on the record.

Data: C4a's synthetic children of the BT-1 nuclear fit
(``tests/test_distortion_totals.py``), and three simulated families ported
from the study that measured the retest and the collinearity number (all
development data): SrTiO₃'s P-1 child at R (neutron, BT-1's grid), its S10
block planted at 2× the amplitude a generic direction needs, noise stream 301
("C1_c2"); quartz's P1 child (Cu Kα), S1 at 20×, stream 313 ("C2_c20");
BaTiO₃'s P1 child (Cu Kα), S9 at 2×, stream 321 ("C3_c2").  Each is fitted
natively in one stage with Biso tied per parent site.

**The interpretation table** (written 2026-11-30T10:28Z, before the first run
of the fitted tests 3, 5, 6 and 8):

==============================================  ===========================================
outcome                                         reading / action
==============================================  ===========================================
a recorded number does not reproduce            main moved or the port differs; pin the
                                                base's values, record both
C2_c20 seed 1's pre row not above 6             the flip did not reproduce; pick another
S10 not marked, or its reduced row ≤ 6          the trap or its remedy did not reproduce
canonical R² moves under a rotation             the formula reads a basis; stop
the two covariances give one number             the misuse test cannot fail; stop
a retest does not converge                      its status is on the record; report
==============================================  ===========================================
"""

from __future__ import annotations

import functools
import json

import numpy as np
import pytest

import rietx as rx
import rietx.report.distortion as RD
from rietx.crystallography.magnetic.isotropy import distortion_candidates
from rietx.crystallography.representation import distortion as D
from rietx.optimize.cancel import CancelToken, RefinementCancelled
from rietx.report import (
    DistortionAmplitudeChange,
    DistortionBlockTest,
    DistortionBlockTests,
    DistortionReducedRetest,
    DistortionRestart,
    DistortionUntested,
    compare_freed,
)
from rietx.schemas.plan import CLOSING_WINDOW_TOL
from rietx.schemas.structure import Structure, ValueRestraint
from rietx.strategy.fraction_profile import data_chi2
from rietx.strategy.magnetic import SOLVE_TIE_DELTA_BIC
from tests import test_distortion_totals as T
from tests.test_tof_refine import bank

P_ = rx.Parameter
AMP = "phases.0.distortion_modes.modes.{}.amplitude"
SYN = T.SYN
VERDICT_WORDS = ("supported", "undecided", "unsupported", "refuted", "absent", "verdict")


# --------------------------------------------------------------------------
# the study's families, ported (the method, not its code)
# --------------------------------------------------------------------------

N_BKG = 6
FREE = ["phases.0.scale", *[f"instrument.background.c{i}" for i in range(N_BKG)],
        "instrument.zero_shift", "phases.0.cell.*",
        *[f"instrument.profile.{k}" for k in "uvwx"], "phases.0.atoms.*.biso",
        "phases.0.distortion_modes.modes.*.amplitude"]


def _atom(label, species, x, y, z, b):
    return rx.Atom(label=label, species=species, x=P_(value=x), y=P_(value=y), z=P_(value=z),
                   biso=P_(value=b))


def _cell(a, c, gamma=90.0):
    return rx.Cell(a=P_(value=a), b=P_(value=a), c=P_(value=c), alpha=P_(value=90.0),
                   beta=P_(value=90.0), gamma=P_(value=gamma))


PARENTS = {
    "srtio3": lambda: rx.Phase(
        name="SrTiO3", space_group="P m -3 m", cell=_cell(3.905, 3.905),
        atoms=[_atom("Ti", "Ti", 0, 0, 0, 0.4), _atom("Sr", "Sr", .5, .5, .5, 0.6),
               _atom("O", "O", .5, 0, 0, 0.7)]),
    "batio3": lambda: rx.Phase(
        name="BaTiO3", space_group="P m -3 m", cell=_cell(4.00, 4.00),
        atoms=[_atom("Ti", "Ti", .5, .5, .5, 0.4), _atom("Ba", "Ba", 0, 0, 0, 0.5),
               _atom("O", "O", .5, .5, 0, 0.7)]),
    # β-quartz in P6₂22, simulated truth only
    "quartz": lambda: rx.Phase(
        name="beta-quartz", space_group="P 62 2 2", cell=_cell(4.999, 5.46, 120.0),
        atoms=[_atom("Si", "Si", .5, 0, 0, 0.6), _atom("O", "O", .2072, .4144, .5, 1.2)]),
}
#: child → (parent, k, irrep, child group, probe)
CHILDREN = {
    "S_R": ("srtio3", ("1/2", "1/2", "1/2"), "S10", "I 4/m c m", "neutron"),
    "S_P-1": ("srtio3", ("1/2", "1/2", "1/2"), "S10", "P -1", "neutron"),
    "B_P1": ("batio3", ("0", "0", "0"), "S9", "P 1", "xray"),
    "Q_P1": ("quartz", ("0", "0", "0"), "S6", "P 1", "xray"),
}
#: arm → (child, noise stream, planted block, strength in A_need)
ARMS = {"C1_c2": ("S_P-1", 301, "S10", 2.0), "C2_c20": ("Q_P1", 313, "S1", 20.0),
        "C3_c2": ("B_P1", 321, "S9", 2.0)}


def _instrument(probe):
    if probe == "neutron":
        inst = T.bt1_nuclear()[1].model_copy(deep=True)
    else:
        inst = rx.Instrument.bragg_brentano(radiation="CuKa")
        inst.source.dispersion = rx.Dispersion()   # declared: the default, on (pinned numbers)
    inst.background.coefficients = [P_(value=300.0 if i == 0 else 0.0) for i in range(N_BKG)]
    return inst


@functools.cache
def family(name):
    """(unseeded statement, seeded statement, instrument, 2θ grid) for a CHILDREN entry."""
    fam, k, irrep, group, probe = CHILDREN[name]
    parent = PARENTS[fam]()
    cand = next(c for c in distortion_candidates(parent, k)
                if c.irrep == irrep and c.child is not None and c.child.space_group == group)
    det = abs(float(np.linalg.det(np.asarray(cand.transform[0], dtype=float))))
    kid = cand.child.model_copy(update={"scale": parent.scale.model_copy(
        update={"value": parent.scale.value / det ** 2})})
    inst = _instrument(probe)
    tt = T.bt1_nuclear()[2] if probe == "neutron" else np.arange(10.0, 120.0, 0.02)
    # the strongest line about 20 000 counts above the flat 300
    unseeded = D.displacive_statement(parent, kid, cand.transform, seed=0.0)
    s = 20000.0 / (float(np.max(T.predict(unseeded.phase, inst, tt))) - 300.0)
    kid = kid.model_copy(update={"scale": kid.scale.model_copy(update={"value": kid.scale.value * s})})
    return (D.displacive_statement(parent, kid, cand.transform, seed=0.0),
            D.displacive_statement(parent, kid, cand.transform), inst, tt)


def _key(phase, irrep):
    (key,) = [k for k in RD.distortion_blocks(phase) if k[0] == irrep]
    return key


@functools.cache
def planted(arm):
    """The arm's truth phase: its block moved along one fixed generic direction
    by ``c`` × the amplitude at which λ along it reaches 3.84 (Poisson σ)."""
    name, _, irrep, c = ARMS[arm]
    unseeded, _, inst, tt = family(name)
    phase = unseeded.phase
    sigma = np.sqrt(np.maximum(T.predict(phase, inst, tt), 1.0))
    modes = RD.distortion_blocks(phase)[_key(phase, irrep)]
    v = np.random.default_rng(12345).normal(size=len(modes))
    direction = np.zeros(len(phase.distortion_modes.modes))
    direction[modes] = v / np.linalg.norm(v)
    a0 = T.amplitudes(phase)
    y0 = T.predict(phase, inst, tt)

    def lam(amplitude):
        y = T.predict(T.with_amplitudes(phase, a0 + amplitude * direction), inst, tt)
        return float(np.sum(((y - y0) / sigma) ** 2))
    return T.with_amplitudes(phase, a0 + c * T.a_need(lam) * direction)


def arm_data(arm, seed) -> rx.PatternData:
    """The arm's pattern for one seed: its truth plus white noise of Poisson σ."""
    name, stream, _, _ = ARMS[arm]
    _, _, inst, tt = family(name)
    y = T.predict(planted(arm), inst, tt)
    sigma = np.sqrt(np.maximum(y, 1.0))
    z = np.random.default_rng([stream, seed]).normal(size=len(tt))
    return rx.PatternData(two_theta=tt.tolist(), intensity=(y + sigma * z).tolist(),
                          sigma=sigma.tolist())


def arm_fit(arm, seed, **kw):
    """(refinement, data, result): the arm's child fitted natively from its seeded start."""
    name = ARMS[arm][0]
    _, seeded, inst, _ = family(name)
    data = arm_data(arm, seed)
    ref = rx.Refinement(Structure(phases=[seeded.phase]), inst.model_copy(deep=True),
                        history=kw.pop("history", False))
    for path, source, coeff, _ in seeded.biso_ties:
        ref.tie(path, {source: coeff})
    result = ref.fit(data, plan=rx.RefinementPlan(stages=[rx.Stage(name="all", turn_on=FREE)]),
                     telemetry=False, **kw)
    return ref, data, result


def row_of(rows, irrep):
    (row,) = [r for r in rows if len(r.held) == 1 and r.held[0][0] == irrep]
    return row


def spy_on(monkeypatch, name):
    """Record every return of ``RD.<name>``."""
    seen = []
    original = getattr(RD, name)

    def spy(*args, **kw):
        out = original(*args, **kw)
        seen.append(out)
        return out
    monkeypatch.setattr(RD, name, spy)
    return seen


def collinearity_of(ref, held_paths):
    """block_collinearity on ``ref``'s own kept covariance, by hand."""
    kept = ref._answer_covariance
    assert kept[0] is ref.result_
    _, table, theta, stderr, corr = kept[:5]
    return RD.block_collinearity(table._cov_free(theta, stderr, corr), list(table.free_paths),
                                 held_paths)


def held_paths(phase, key, ip=0):
    return [f"phases.{ip}.distortion_modes.modes.{i}.amplitude"
            for i in RD.distortion_blocks(phase)[key]]


# --------------------------------------------------------------------------
# 1. statuses, chi2_ordered, last shift
# --------------------------------------------------------------------------

@SYN
def test_each_row_copies_compare_freeds_statuses_and_each_results_last_shift(
        gamma_null, monkeypatch):
    """Test 1 (a): the three fields are ``compare_freed(restricted, full)``'s on the same pair,
    and the shift fields are each result's own ``Statistics.max_shift_over_esd``.

    (b) Positive arm: a restricted refit capped at one iteration reads ``"max_iter"``
    on its row while the full fit reads ``"converged"``.  Revert: dropping the copy
    (a row that always says ``"converged"``) fails (b).
    """
    ref, data, result = gamma_null
    key = T.block_key(ref.structure.phases[0], T.GAMMA[1])
    rows = spy_on(monkeypatch, "_test_one")
    out = ref.distortion_block_tests(data, hold=[key], reduced_retest=False)
    (row, restricted), = rows
    cmp = compare_freed(restricted, ref)
    assert out.tests == [row]
    assert (row.status_restricted, row.status_full, row.chi2_ordered) == (
        cmp.status_restricted, cmp.status_full, cmp.chi2_ordered)
    assert row.max_shift_over_esd_restricted == restricted.result_.statistics.max_shift_over_esd
    assert row.max_shift_over_esd_full == result.statistics.max_shift_over_esd
    assert row.max_shift_over_esd_full is not None
    assert row.status_full == result.status == "converged"

    original = RD._fit_one_stage

    def capped(ref_, data_, free, *, mode, limits, name):
        if name != "restricted":
            return original(ref_, data_, free, mode=mode, limits=limits, name=name)
        # from a start one iteration cannot repair: the zero 0.05° off
        ref_.instrument.zero_shift.value += 0.05
        plan = rx.RefinementPlan(stages=[rx.Stage(name=name, turn_on=list(free), max_iter=1)])
        return ref_.fit(data_, mode=mode, plan=plan, two_theta_limits=limits, telemetry=False)

    monkeypatch.setattr(RD, "_fit_one_stage", capped)
    short = ref.distortion_block_tests(data, hold=[key], reduced_retest=False).tests[0]
    assert short.status_restricted == "max_iter"
    assert short.status_full == "converged"


# --------------------------------------------------------------------------
# 1b. a refit runs under the settings of the fit it is read against
# --------------------------------------------------------------------------

@functools.cache
def srtio3_null():
    """(statement, instrument, pattern) of SrTiO₃'s I 4/m c m child with no tilt in the truth."""
    unseeded, seeded, inst, tt = family("S_R")
    y = T.predict(unseeded.phase, inst, tt)
    sigma = np.sqrt(np.maximum(y, 1.0))
    z = np.random.default_rng([901, 1]).normal(size=len(tt))
    return seeded, inst, rx.PatternData(two_theta=tt.tolist(), intensity=(y + sigma * z).tolist(),
                                        sigma=sigma.tolist())


def _null_ref():
    seeded, inst, data = srtio3_null()
    ref = rx.Refinement(Structure(phases=[seeded.phase]), inst.model_copy(deep=True), history=False)
    for path, source, coeff, _ in seeded.biso_ties:
        ref.tie(path, {source: coeff})
    return ref, data


_WIDER = {"window_slack_deg": 0.5}


@SYN
@pytest.mark.parametrize("last, closing, by_stage", [
    ({}, None, False), (_WIDER, None, False), ({}, CLOSING_WINDOW_TOL, False),
    (_WIDER, None, True), ({}, CLOSING_WINDOW_TOL, True)],
    ids=["default", "slack", "closing", "run_stage-slack", "run_stage-closing"])
def test_a_block_that_is_not_there_costs_its_charge_whatever_windows_the_fit_used(
        last, closing, by_stage):
    """The truth has no tilt, so holding its one mode at 0 loses nothing: ΔBIC is minus
    ln N_eff plus a χ²₁ draw, below 0 on any windows.

    Revert: a refit on the default windows read against a fit on wider ones counts the
    peak tails between the two as the tilt's (+38 for the slack, +110 for the closing
    stage).  The default case is the one no revert moves.
    """
    ref, data = _null_ref()
    stages = [rx.Stage("scale", ["phases.0.scale", "instrument.background.*"]),
              rx.Stage("all", FREE, **last)]
    if by_stage:
        ref.fit(data, plan=rx.RefinementPlan(stages=stages[:1]), telemetry=False)
        ref.run_stage(data, stages[1], window_area_tol=closing, telemetry=False)
    else:
        ref.fit(data, plan=rx.RefinementPlan(stages=stages, closing_window_tol=closing),
                telemetry=False)
    out = ref.distortion_block_tests(data, reduced_retest=False)
    (row,) = out.tests
    assert (row.m, row.status_full, row.status_restricted) == (1, "converged", "converged")
    assert row.delta_bic < 0.0
    assert row.lambda_p > 0.05


@SYN
@pytest.mark.parametrize("last, plan, limits", [
    ({}, {}, None), ({"window_slack_deg": 0.1}, {}, None), (_WIDER, {}, None),
    ({}, {"closing_window_tol": CLOSING_WINDOW_TOL}, None), ({}, {}, (30.0, 100.0))],
    ids=["default", "narrow-slack", "slack", "closing", "range"])
def test_a_refit_that_frees_nothing_reads_the_fits_own_chi2(last, plan, limits):
    """Nothing moves, so any difference is in how the two are measured (what
    ``tests/test_refit_settings.py`` asks of the package's other refits).

    Revert: a refit on the default windows misses the fit's χ² in all but the first
    and last cases.
    """
    ref, data = _null_ref()
    stage = rx.Stage("all", FREE, **last)
    fit = ref.fit(data, plan=rx.RefinementPlan(stages=[stage], **plan),
                  two_theta_limits=limits, telemetry=False).statistics
    at = RD._fit_one_stage(ref._trial(record=False), data, [], mode="rietveld", limits=limits,
                           name="still").statistics
    assert at.n_points == fit.n_points
    # nothing is free, so the reduced value has another denominator
    assert data_chi2(at) == pytest.approx(data_chi2(fit), rel=1e-12)


@SYN
def test_every_refit_of_a_closed_fit_ends_on_its_cut():
    """The held refit, the restart from it and the reduced child: ``compare_freed`` refuses a
    pair on two cuts, so one of these at the declared stages' 2 % would raise.

    Revert: ``_fit_one_stage`` at the default window reads 2 % on all three.
    """
    ref, data = _null_ref()
    ref.fit(data, plan=rx.RefinementPlan(stages=[rx.Stage("all", FREE)],
                                         closing_window_tol=CLOSING_WINDOW_TOL),
            telemetry=False)
    ((phase, keys),) = RD.held_sets(ref.structure, None, set(RD._free_paths(ref.result_)))
    row, restricted = RD._test_one(ref, data, phase, keys, None)
    again = RD._restart(ref, restricted, data, phase, keys)
    child = RD._reduce(ref, data, phase, keys)
    # a second pass is measured against the restart, whose settings are its own refit's
    second, held = RD._test_one(again, data, phase, keys, None)
    assert {r.result_.stages[-1].window_area_tol
            for r in (ref, restricted, again, child, held)} == {CLOSING_WINDOW_TOL}
    assert row.delta_bic < 0.0 and second.delta_bic < 0.0
    assert compare_freed(restricted, again).n_added == row.m


@SYN
@pytest.mark.parametrize("early", [{"max_iter": 2}, {"ftol": 1e-2}], ids=["capped", "coarse"])
def test_a_fit_stopped_early_does_not_stop_its_refits_there(early):
    """A fit stopped at two iterations or on a coarse ``ftol`` is what a restart exists
    to finish, so neither stop is the refit's.

    Revert: with the fit's ``ftol`` in the refits, this file's C3_c2 child took 23
    restarts for 1 and ended 14 higher in χ².
    """
    ref, data = _null_ref()
    ref.fit(data, plan=rx.RefinementPlan(stages=[rx.Stage("all", FREE, **early)]),
            telemetry=False)
    refit = RD._fit_one_stage(ref._trial(record=False), data, FREE, mode="rietveld",
                              limits=None, name="again")
    assert (refit.status, refit.stages[-1].ftol) == ("converged", None)
    row = ref.distortion_block_tests(data, reduced_retest=False).tests[0]
    assert (row.status_restricted, row.chi2_ordered) == ("converged", True)


@SYN
def test_a_banks_coarse_lorentz_windows_do_not_reach_the_refits():
    """On a time-of-flight bank a stage's ``lorentz_window_tol`` shapes the solve and never the
    χ², which is read on the full windows.  The fit stops 134 above its minimum, and a restart
    has to find that.

    Revert: with the fit's tolerance in the refits there is no restart, and the row read
    against the unfinished fit has Λ's p at 0.006 for a tilt that is not there.
    """
    unseeded, seeded, _, _ = family("S_R")
    inst = bank(gam1=5.0)
    inst.background.coefficients[0].value = 100.0
    background = [f"instrument.background.c{i}" for i in range(4)]
    tof = np.arange(11000.0, 34000.0, 8.0)

    def pattern(y, **kw):
        return rx.PatternData(intensity_basis="density", tof=tof.tolist(),
                              intensity=np.asarray(y).tolist(), **kw)

    truth = Structure(phases=[unseeded.phase.model_copy(deep=True)])
    scale = truth.phases[0].scale
    for _ in range(2):                              # the second pass predicts at 20 000 counts
        y = np.asarray(rx.Refinement(truth, inst.model_copy(deep=True),
                                     history=False).predict(pattern(np.ones_like(tof))))
        scale.value *= 20000.0 / (y.max() - 100.0)
    sigma = np.sqrt(np.maximum(y, 1.0))
    z = np.random.default_rng([77, 6]).normal(size=len(tof))
    data = pattern(y + sigma * z, sigma=sigma.tolist())
    child = seeded.phase.model_copy(deep=True)
    child.scale.value = scale.value
    ref = rx.Refinement(Structure(phases=[child]), inst, history=False)
    for path, source, coeff, _ in seeded.biso_ties:
        ref.tie(path, {source: coeff})
    free = ["phases.0.scale", *background, "phases.0.cell.*", "phases.0.atoms.*.biso",
            "phases.0.distortion_modes.modes.*.amplitude",
            "instrument.source.profile_tof.sig1", "instrument.source.profile_tof.gam1"]
    fit = ref.fit(data, plan=rx.RefinementPlan(stages=[
        rx.Stage("scale", ["phases.0.scale", *background]),
        rx.Stage("all", free, lorentz_window_tol=1e-2)]), telemetry=False).statistics
    out = ref.distortion_block_tests(data, reduced_retest=False)
    (row,) = out.tests
    assert len(out.restarts) >= 1
    assert row.chi2_full < data_chi2(fit) - 50.0
    assert row.lambda_p > 0.05


@SYN
def test_a_restraint_the_fit_left_out_does_not_pull_its_refits():
    """The last stage ran at ``restraint_weight_scale=0``, so its refits do too.

    Revert: at full weight the refit is pulled off the fit's answer, and the loss reads
    ΔBIC +74 for a tilt that is not there.
    """
    ref, data = _null_ref()
    biso = next(p for p in ref.fit(data, plan=rx.RefinementPlan(stages=[rx.Stage("all", FREE)]),
                                   telemetry=False).parameters
                if p.vary and p.path.endswith("biso"))
    ref, data = _null_ref()
    ref.structure.phases[0].restraints = [
        ValueRestraint(path=biso.path, target=biso.value + 0.3, sigma=0.01)]
    ref.fit(data, plan=rx.RefinementPlan(stages=[
        rx.Stage("scale", ["phases.0.scale", "instrument.background.*"]),
        rx.Stage("all", FREE, restraint_weight_scale=0.0)]), telemetry=False)
    (row,) = ref.distortion_block_tests(data, reduced_retest=False).tests
    assert row.delta_bic < 0.0
    assert row.lambda_p > 0.05


@SYN
def test_the_refits_keep_the_mode_of_the_fit_being_tested():
    """A Le Bail fit cancelled after the Rietveld one leaves its mode on the refinement
    and no result.

    Revert: a refit in the refinement's own mode raises here, since Le Bail draws no
    amplitude to hold.
    """
    ref, data = _null_ref()
    ref.fit(data, plan=rx.RefinementPlan(stages=[rx.Stage("all", FREE)]), telemetry=False)
    before = ref.distortion_block_tests(data, reduced_retest=False).tests[0]
    token = CancelToken()
    token.cancel()
    with pytest.raises(RefinementCancelled):
        ref.fit(data, mode="lebail", plan="profile_only", cancel=token, telemetry=False)
    after = ref.distortion_block_tests(data, reduced_retest=False).tests[0]
    assert after.delta_bic == before.delta_bic


# --------------------------------------------------------------------------
# 2. pre-restart rows and the restart record
# --------------------------------------------------------------------------

@pytest.fixture(scope="module")
def stopped_short():
    """C4a's restart fixture: the Γ null child fitted one iteration from a wrong instrument."""
    truth, start = T.child(T.GAMMA)
    data = T.synthetic(truth.phase, 0, T.STREAM["gamma_null"])
    inst = T.bt1_nuclear()[1].model_copy(deep=True)
    inst.zero_shift.value += 0.1
    inst.profile.u.value *= 3.0
    inst.profile.w.value *= 3.0
    ref, result = T.native_fit(start, data, max_iter=1, instrument=inst)
    key = T.block_key(ref.structure.phases[0], T.GAMMA[1])
    return ref, data, result, key, ref.distortion_block_tests(data, hold=[key])


@pytest.fixture(scope="module")
def gamma_null():
    """C4a's Γ null child (seed 0) fitted natively: (refinement, data, result)."""
    truth, start = T.child(T.GAMMA)
    data = T.synthetic(truth.phase, 0, T.STREAM["gamma_null"])
    ref, result = T.native_fit(start, data)
    return ref, data, result


@SYN
def test_the_rows_before_a_restart_stay_on_its_record_against_the_fit_they_were_measured_on(
        stopped_short):
    """Test 2: ``restarts[0].tests_before`` stand against the caller's fit and ``tests``
    against the restarted one; A_τ before and after are the two fits' own totals.

    Revert: main's loop, which rebuilds the rows each pass and keeps none, has no
    ``tests_before`` (the first assertion).
    """
    ref, data, result, key, out = stopped_short
    assert len(out.restarts) >= 1
    first = out.restarts[0]
    assert first.tests_before
    assert all(r.chi2_full == first.chi2_full_before for r in first.tests_before)
    assert first.tests_before[0].status_full == result.status == "max_iter"
    for prev, r in zip(out.restarts, out.restarts[1:]):
        assert all(row.chi2_full == r.chi2_full_before for row in r.tests_before)
        assert r.chi2_full_before == prev.chi2_full_after
    final = out.restarted_result.statistics
    chi2 = final.chi2 * (final.n_points - final.n_free_parameters)
    assert all(r.chi2_full == pytest.approx(chi2, rel=1e-12) for r in out.tests)
    # A_τ before and after: the caller's totals, then each restarted fit's
    before = {(t.irrep, tuple(t.k), t.isotropy_group): t.a_tau for t in result.distortion_totals}
    assert {a.block: a.a_tau_before for a in first.a_tau} == before
    after = {(t.irrep, tuple(t.k), t.isotropy_group): t.a_tau
             for t in out.restarted_result.distortion_totals}
    assert {a.block: a.a_tau_after for a in out.restarts[-1].a_tau} == after
    # the jump is the χ² removed in the restarted fit's ΔBIC units
    last = out.restarts[-1]
    f = final.esd_inflation or 1.0
    assert last.jump == pytest.approx(
        (last.chi2_full_before - last.chi2_full_after) / (final.chi2 * f * f), rel=1e-12)
    assert last.status_after == out.restarted_result.status
    assert last.max_shift_over_esd_after == final.max_shift_over_esd
    assert ref.result_ is result


@SYN
def test_a_call_with_no_restart_has_no_rows_before(gamma_null):
    """Test 2, negative arm: no restart, no restart record, no pre rows."""
    ref, data, _ = gamma_null
    key = T.block_key(ref.structure.phases[0], T.GAMMA[1])
    out = ref.distortion_block_tests(data, hold=[key])
    assert out.restarts == []
    assert out.restarted_result is None


# --------------------------------------------------------------------------
# 3. misuse: a pre-restart row read as evidence (C2_c20 seed 1)
# --------------------------------------------------------------------------

#: recorded on rietx 4fc68fc2d: S3, truth zero, pre +441.45, final −16.20
C2_C20_SEED = 1


@pytest.mark.slow
def test_a_pre_restart_row_can_read_far_above_the_bar_where_the_final_row_reads_below_zero():
    """Test 3: on quartz's P1 child with S1 planted at 20×, the truth-zero S3 reads ΔBIC > 6
    before the restart (the trap is real: positive arm) and ≤ 0 on the row in ``tests``.
    The pre row is reachable only under ``restarts[k].tests_before`` and stands against
    ``chi2_full_before``, not the restarted fit.  Revert: putting the first pass's rows in
    ``tests`` fails the second assertion.  About 2-3 min.
    """
    ref, data, _ = arm_fit("C2_c20", C2_C20_SEED)
    out = ref.distortion_block_tests(data, reduced_retest=False)
    assert out.restarts
    pre = row_of(out.restarts[0].tests_before, "S3")
    final = row_of(out.tests, "S3")
    assert pre.delta_bic > SOLVE_TIE_DELTA_BIC
    assert final.delta_bic <= 0.0
    assert pre.chi2_full == out.restarts[0].chi2_full_before
    assert final.chi2_full < pre.chi2_full
    assert pre not in out.tests


# --------------------------------------------------------------------------
# 4. the untested list
# --------------------------------------------------------------------------

@SYN
def test_a_block_the_fit_held_and_a_parent_invariant_block_are_listed_with_their_reasons():
    """Test 4 (a): the Γ child fitted with only the identity block's amplitudes free:
    no row, and both blocks listed, each with its reason (no row of ``None`` numbers)."""
    truth, start = T.child(T.GAMMA)
    data = T.synthetic(truth.phase, 0, T.STREAM["gamma_null"])
    phase = start.phase
    blocks = RD.distortion_blocks(phase)
    tested = T.block_key(phase, T.GAMMA[1])
    identity = next(k for k, v in blocks.items()
                    if all(phase.distortion_modes.modes[i].parent_invariant for i in v))
    base = [f for f in T._protocol()[2] if f != T.AMPS]
    ref, _ = T.native_fit(start, data, free=base + held_paths(phase, identity))
    out = ref.distortion_block_tests(data)
    assert out.tests == []
    # a phase stated through its parent also lists its lattice strains (test 4 (c))
    assert {(u.block, u.reason) for u in out.untested if u.path is None} == {
        (identity, RD._INVARIANT), (tested, RD._NOT_FREED)}


@SYN
def test_hold_one_block_lists_every_other_block_as_not_named(gamma_null):
    """Test 4 (b): ``hold=[block]`` lists the phase's other blocks "not named in hold="."""
    ref, data, _ = gamma_null
    phase = ref.structure.phases[0]
    key = T.block_key(phase, T.GAMMA[1])
    out = ref.distortion_block_tests(data, hold=[key])
    others = [k for k in RD.distortion_blocks(phase) if k != key]
    assert others
    assert [(u.block, u.reason) for u in out.untested if u.path is None] == [
        (k, RD._NOT_NAMED) for k in others]


def test_a_phase_stated_through_its_parent_lists_its_strains():
    """Test 4 (c): each ``parent_cell.strain`` path of a touched phase is listed as a strain.

    Negative arm: SrTiO₃'s I4/mcm child with its parent record dropped (every
    displacive statement now carries one, C3b) has no parent-invariant mode and no
    parent cell, so ``hold=None`` with every block varied leaves the list empty.
    Revert: no list (``[]`` for (c)) fails the first assertion.
    """
    from tests.test_displacive_statement import _r4_child

    phase = _r4_child()
    structure = Structure(phases=[phase])
    listed = RD._untested(structure, None, RD.held_sets(structure, None))
    strains = [u for u in listed if u.path is not None]
    assert [u.path for u in strains] == [
        f"phases.0.parent_cell.strain.{j}" for j in range(len(phase.parent_cell.strain))]
    assert len(strains) >= 1
    assert all(u.reason == RD._STRAIN and u.block is None for u in strains)

    rel = Structure(phases=[family("S_R")[0].phase.model_copy(update={"parent_cell": None})])
    assert RD._untested(rel, None, RD.held_sets(rel, None)) == []


# --------------------------------------------------------------------------
# 5. the reduced-child retest
# --------------------------------------------------------------------------

K = {name: (name, ("0", "0", "0"), "P1 (1)") for name in ("A", "B", "C", "D")}


def _row(name, dbic, p):
    return DistortionBlockTest(
        phase=0, held=[K[name]], m=3, n_points=1000, chi2_restricted=1.0, chi2_full=1.0,
        chi2_red_full=1.0, delta_bic=dbic, lambda_=0.0, lambda_p=p, wall_s=0.0,
        status_restricted="converged", status_full="converged", chi2_ordered=True)


def test_the_retest_selector_reads_delta_bic_at_or_below_zero_and_p_at_or_above_its_level():
    """Test 5 (a): (ΔBIC 0, p 0.05) is taken; (0, 0.049) and (+0.1, 0.5) are not;
    members are the rows above the tie width plus the block, in record order; members
    covering every candidate are the stated child and run nothing.
    Revert: a selector reading p < 0.05, or ΔBIC > 0, fails.
    """
    assert RD.DISTORTION_REDUCED_RETEST_P == 0.05 and SOLVE_TIE_DELTA_BIC == 6.0
    order = {0: [K[n] for n in "ABCD"]}
    cands = {0: [K[n] for n in "ABCD"]}
    rows = [_row("A", 0.0, 0.05), _row("B", 0.0, 0.049), _row("C", 0.1, 0.5),
            _row("D", 6.01, 1e-9)]
    plan = RD._retest_plan(rows, cands, order)
    assert plan == [(0, K["A"], [K["A"], K["D"]], False)]
    # at the tie width exactly, a block is not a member
    plan = RD._retest_plan([_row("A", -1.0, 0.5), _row("D", 6.0, 0.0)], {0: [K["A"], K["D"]]},
                           {0: [K["A"], K["D"]]})
    assert plan == [(0, K["A"], [K["A"]], False)]
    # every candidate is a member: the reduced child is the stated one
    plan = RD._retest_plan([_row("A", -1.0, 0.5), _row("D", 9.0, 0.0)], {0: [K["A"], K["D"]]},
                           {0: [K["A"], K["D"]]})
    assert plan == [(0, K["A"], [K["A"], K["D"]], True)]
    # a candidate the call did not test stays in the child
    plan = RD._retest_plan([_row("A", -1.0, 0.5)], {0: [K["A"], K["B"]]},
                           {0: [K["A"], K["B"]]})
    assert plan == [(0, K["A"], [K["A"], K["B"]], True)]
    # an undefined ΔBIC neither triggers a retest nor makes a member
    assert RD._retest_plan([_row("A", None, 0.5)], {0: [K["A"]]}, {0: [K["A"]]}) == []
    plan = RD._retest_plan([_row("A", -1.0, 0.5), _row("D", None, 0.0)],
                           {0: [K["A"], K["D"]]}, {0: [K["A"], K["D"]]})
    assert plan == [(0, K["A"], [K["A"]], False)]
    # a held set of several blocks never triggers it
    union = _row("A", -5.0, 0.9).model_copy(update={"held": [K["A"], K["B"]]})
    assert RD._retest_plan([union], {0: [K["A"], K["B"]]}, {0: [K["A"], K["B"]]}) == []


def _numbers(model):
    """Every field of a record, wall times dropped (they are clocks)."""
    def strip(x):
        if isinstance(x, dict):
            return {k: strip(v) for k, v in x.items() if k not in ("wall_s", "provenance")}
        if isinstance(x, list):
            return [strip(v) for v in x]
        return x
    return strip(model.model_dump(mode="json"))


def _close(a, b, rel=1e-10, path=""):
    if isinstance(a, dict):
        assert a.keys() == b.keys(), path
        for k in a:
            _close(a[k], b[k], rel, f"{path}.{k}")
    elif isinstance(a, list):
        assert len(a) == len(b), path
        for i, (x, y) in enumerate(zip(a, b)):
            _close(x, y, rel, f"{path}[{i}]")
    elif isinstance(a, float) and isinstance(b, float):
        assert a == pytest.approx(b, rel=rel, abs=1e-12), path
    else:
        assert a == b, path


#: C1_c2 seed 9: no restart on this base (seed 2, the first choice, restarts since
#: main's C3b derives every statement's cell through ``Phase.parent_cell``; seeds 9
#: and 15 are the first two of 0-23 that do not), so the final fit is the caller's
#: and the default's retest is made from the fit a caller holds
C1_BY_HAND_SEED = 9


@pytest.fixture(scope="module")
def c1_seed2():
    ref, data, result = arm_fit("C1_c2", C1_BY_HAND_SEED)
    return ref, data, result, ref.distortion_block_tests(data)


@pytest.mark.slow
def test_the_default_retest_equals_the_same_call_made_by_hand(c1_seed2):
    """Test 5 (b): the stored entry for S10 equals ``distortion_block_tests(hold=[S10],
    reduced_to=members)`` made by hand, to 1e-10 in every number; the reduced child's
    other amplitudes are 0 and not free; the entry carries its own restart list."""
    ref, data, _, out = c1_seed2
    assert out.restarted_result is None
    s10 = _key(ref.structure.phases[0], "S10")
    (entry,) = [e for e in out.reduced_retests if e.block == s10]
    assert not entry.same_as_stated and entry.tests is not None
    by_hand = ref.distortion_block_tests(data, hold=[s10], reduced_to=entry.members)
    _close(_numbers(entry.tests), _numbers(by_hand))
    child = entry.tests.reduced_child
    free = {p.path for p in child.parameters if p.vary}
    members = set(entry.members)
    blocks = RD.distortion_blocks(ref.structure.phases[0])
    a_tau = {(t.irrep, tuple(t.k), t.isotropy_group): t.a_tau for t in child.distortion_totals}
    dropped = [k for k in RD._candidates(ref, 0) if k not in members]
    assert dropped
    for key in RD._candidates(ref, 0):
        paths = [AMP.format(i) for i in blocks[key]]
        if key in members:
            assert all(p in free for p in paths)
        else:
            assert not any(p in free for p in paths)
            assert a_tau[key] == 0.0
    assert isinstance(entry.tests.restarts, list)
    assert entry.tests.reduced_to == entry.members


@pytest.mark.slow
def test_the_retest_switch_removes_the_entries_and_moves_no_other_number(c1_seed2):
    """Test 5 (c): ``reduced_retest=False`` stores no entry and every other number is
    the default's, bit for bit."""
    ref, data, _, out = c1_seed2
    off = ref.distortion_block_tests(data, reduced_retest=False)
    assert off.reduced_retests == [] and out.reduced_retests
    a, b = _numbers(out), _numbers(off)
    a.pop("reduced_retests")
    b.pop("reduced_retests")
    assert a == b


# --------------------------------------------------------------------------
# 6. misuse: thresholding the final rows (C1_c2 seeds 0, 2, 3)
# --------------------------------------------------------------------------

#: seeds where the study's remedy held (S10's reduced row > 6 on 64 of 100, rietx 20255ddfa)
C1_SEEDS = (0, 2, 3)


@pytest.mark.slow
@pytest.mark.parametrize("seed", C1_SEEDS)
def test_thresholding_the_final_rows_marks_the_planted_block_and_its_reduced_row_reads_high(seed):
    """Test 6: "ΔBIC ≤ 0 and p ≥ 0.05" on the final rows marks S10, the planted block
    (positive arm: the trap fires), and S10's reduced row reads ΔBIC above 6.  The
    siblings' reduced rows are numbers too and are not asserted (a truth-zero block can
    read high there).  Revert: the retest off leaves no reduced row, which fails.
    About 90 s a seed.
    """
    ref, data, _ = arm_fit("C1_c2", seed)
    out = ref.distortion_block_tests(data)
    s10 = _key(ref.structure.phases[0], "S10")
    final = row_of(out.tests, "S10")
    assert final.delta_bic <= 0.0 and final.lambda_p >= RD.DISTORTION_REDUCED_RETEST_P
    (entry,) = [e for e in out.reduced_retests if e.block == s10]
    assert entry.tests is not None
    assert row_of(entry.tests.tests, "S10").delta_bic > SOLVE_TIE_DELTA_BIC


# --------------------------------------------------------------------------
# 7. collinearity: closed form, invariance, units, singular
# --------------------------------------------------------------------------

def _spd(n, rng, cond=1e3):
    q, _ = np.linalg.qr(rng.normal(size=(n, n)))
    return q @ np.diag(np.geomspace(1.0, 1.0 / cond, n)) @ q.T


def _closed_form(cov, b):
    """1 − λ_min(S_BB^{-1/2}·C·S_BB^{-1/2}), C = ((S⁻¹)_BB)⁻¹: the brief's statement of it."""
    s_bb = cov[np.ix_(b, b)]
    c = np.linalg.inv(np.linalg.inv(cov)[np.ix_(b, b)])
    w, v = np.linalg.eigh(s_bb)
    half = v @ np.diag(w ** -0.5) @ v.T
    return 1.0 - float(np.linalg.eigvalsh(half @ c @ half)[0])


def _partner_r2(cov, b, j):
    sub = [j, *b]
    s = cov[np.ix_(sub, sub)]
    return 1.0 - 1.0 / (s[0, 0] * np.linalg.inv(s)[0, 0])


PATHS = ["phases.0.distortion_modes.modes.0.amplitude",
         "phases.0.distortion_modes.modes.1.amplitude",
         "phases.0.distortion_modes.modes.2.amplitude",
         "phases.0.distortion_modes.modes.3.amplitude",
         "phases.0.atoms.Ti.biso", "phases.0.scale", "instrument.zero_shift", "phases.0.cell.a"]
BLOCK = PATHS[:3]


def test_the_collinearity_number_is_the_canonical_r2_and_its_partners_the_stated_formula():
    """Test 7 (a): on stated covariances the number equals the closed form, and no
    direction in the block reaches above it (a brute-force sup over 10⁴ random ones,
    within 1e-3 of it); the partners are ranked by 1 − 1/(S_jj·((S on {j} ∪ B)⁻¹)_jj),
    and a Biso path or a sibling mode is named when it is the partner."""
    rng = np.random.default_rng(7)
    cov = _spd(len(PATHS), rng)
    b = [0, 1, 2]
    r2, partners = RD.block_collinearity(cov, PATHS, BLOCK)
    assert r2 == pytest.approx(_closed_form(cov, b), abs=1e-10)
    s_inv = np.linalg.inv(cov)
    rest = [i for i in range(len(PATHS)) if i not in b]
    s_bb, s_br, s_rr = cov[np.ix_(b, b)], cov[np.ix_(b, rest)], cov[np.ix_(rest, rest)]
    u = rng.normal(size=(10_000, 3))
    explained = np.einsum("ni,ij,nj->n", u, s_br @ np.linalg.solve(s_rr, s_br.T), u)
    sup = float(np.max(explained / np.einsum("ni,ij,nj->n", u, s_bb, u)))
    assert sup <= r2 + 1e-12
    assert sup == pytest.approx(r2, abs=1e-3)
    assert s_inv.shape == cov.shape
    expected = sorted(((PATHS[j], _partner_r2(cov, b, j)) for j in rest), key=lambda x: -x[1])[:3]
    assert [p for p, _ in partners] == [p for p, _ in expected]
    assert [r for _, r in partners] == pytest.approx([r for _, r in expected], abs=1e-12)
    for partner in ("phases.0.atoms.Ti.biso", "phases.0.distortion_modes.modes.3.amplitude"):
        # a Gram matrix whose partner column nearly repeats mode 0's
        j = PATHS.index(partner)
        v = rng.normal(size=(len(PATHS), 40))
        v[j] = v[0] + 0.1 * rng.normal(size=40)
        strong = v @ v.T
        assert RD.block_collinearity(strong, PATHS, BLOCK)[1][0][0] == partner


def _per_mode_r2_max(cov, b):
    rest = [i for i in range(cov.shape[0]) if i not in b]
    out = []
    for i in b:
        sub = [i, *rest]
        s = cov[np.ix_(sub, sub)]
        out.append(1.0 - 1.0 / (s[0, 0] * np.linalg.inv(s)[0, 0]))
    return max(out)


def _rho_partner(cov, b):
    """The largest pairwise |ρ| of one mode with an outside parameter, and its pair."""
    d = np.sqrt(np.diag(cov))
    rho = cov / np.outer(d, d)
    rest = [i for i in range(cov.shape[0]) if i not in b]
    best = max(((abs(rho[i, j]), (i, j)) for i in b for j in rest))
    return best


def test_a_rotation_inside_the_block_and_a_change_of_units_leave_the_number_unchanged():
    """Test 7 (b), (c): a random orthogonal rotation of the block's modes leaves the
    collinearity number and every partner R² unchanged to 1e-8, and so does rescaling
    any parameter.  Positive arm: the per-mode R²_max (the ρ report's number) moves by
    more than 1e-3 under the same rotation, and so does the pairwise |ρ| partner of a
    single mode; reverting to either fails.  (d) A singular block gives ``None`` and no
    partners."""
    rng = np.random.default_rng(11)
    cov = _spd(len(PATHS), rng, cond=1e4)
    b = [0, 1, 2]
    q, _ = np.linalg.qr(rng.normal(size=(3, 3)))
    t = np.eye(len(PATHS))
    t[np.ix_(b, b)] = q
    rotated = t @ cov @ t.T
    r2, partners = RD.block_collinearity(cov, PATHS, BLOCK)
    r2_rot, partners_rot = RD.block_collinearity(rotated, PATHS, BLOCK)
    assert r2_rot == pytest.approx(r2, abs=1e-8)
    assert [p for p, _ in partners_rot] == [p for p, _ in partners]
    assert [r for _, r in partners_rot] == pytest.approx([r for _, r in partners], abs=1e-8)
    assert abs(_per_mode_r2_max(rotated, b) - _per_mode_r2_max(cov, b)) > 1e-3
    assert abs(_rho_partner(rotated, b)[0] - _rho_partner(cov, b)[0]) > 1e-3
    # units: any diagonal rescaling (internal against physical units, Å against pm)
    s = np.diag(rng.uniform(0.01, 100.0, len(PATHS)))
    r2_s, partners_s = RD.block_collinearity(s @ cov @ s, PATHS, BLOCK)
    assert r2_s == pytest.approx(r2, abs=1e-10)
    assert [r for _, r in partners_s] == pytest.approx([r for _, r in partners], abs=1e-10)
    # (d) singular: one mode a copy of another
    sing = cov.copy()
    sing[1, :] = sing[0, :]
    sing[:, 1] = sing[:, 0]
    assert RD.block_collinearity(sing, PATHS, BLOCK) == (None, [])
    # an unmeasured held column (zero variance, as _cov_free writes it) too
    dead = cov.copy()
    dead[2, :] = dead[:, 2] = 0.0
    assert RD.block_collinearity(dead, PATHS, BLOCK) == (None, [])
    # an unmeasured column outside the block is left out of the rest, not fatal
    dead = cov.copy()
    dead[6, :] = dead[:, 6] = 0.0
    r2_d, partners_d = RD.block_collinearity(dead, PATHS, BLOCK)
    assert r2_d is not None and "instrument.zero_shift" not in [p for p, _ in partners_d]


@SYN
def test_the_row_reads_the_fits_own_covariance_in_either_unit(gamma_null):
    """Test 7 (c) on a fit: the row's number is the one from the kept covariance of the
    caller's fit, and the same number comes out of ``physical_covariance`` on its free
    paths."""
    ref, data, _ = gamma_null
    key = T.block_key(ref.structure.phases[0], T.GAMMA[1])
    row = ref.distortion_block_tests(data, hold=[key]).tests[0]
    paths = held_paths(ref.structure.phases[0], key)
    assert (row.collinearity, row.collinearity_partners) == collinearity_of(ref, paths)
    assert row.collinearity is not None and len(row.collinearity_partners) == 3
    _, table, theta, stderr, corr = ref._answer_covariance[:5]
    free = list(table.free_paths)
    physical = table.physical_covariance(theta, stderr, corr, free)
    r2, partners = RD.block_collinearity(physical, free, paths)
    assert r2 == pytest.approx(row.collinearity, abs=1e-10)
    assert [p for p, _ in partners] == [p for p, _ in row.collinearity_partners]


# --------------------------------------------------------------------------
# 8. misuse: the covariance of the wrong fit after a restart (C3_c2 seeds 16, 17, 18)
# --------------------------------------------------------------------------

#: the power report's method (a fresh refit from the restarted values, the
#: canonical R² from its covariance) re-run on this tree's base, origin/main
#: 69ef357c with #1533's C3b merged (2026-12-03, Linux py3.12 on pearl and macOS
#: arm64): S9 and S7 per seed.  Seeds 5, 14 and 15, recorded on 3afd015d9
#: ((0.99813, 0.86841), (0.99112, 0.97867), (0.99660, 0.97284)), no longer restart
#: or read these numbers: every statement now carries a ``parent_cell``, so the
#: cell strain joins the fit and the canonical R² moves towards 1.  Of seeds 0-39
#: the ones that restart are 3, 11, 16, 17, 18, 23, 25, 28 and 39; 16, 17, 18
#: and 39 are kept.
#: seed 16's S7 is not recorded: it reads 0.9835 on macOS arm64, 0.9852 on Linux
#: x86-64 and 0.9907 on Windows, and moving a start value by 1e-14 moves it
#: between 0.982 and 0.991 on one machine (an ill-conditioned inverse; #1075).
#: Its S9 and its equality with the restarted fit's covariance are kept.
#: The caller-versus-restarted separation (``C3_SEPARATION_BAR``) is read on seed 39
#: instead: its S7 reads 0.889 after the restart and 0.99999 before, a gap of
#: 0.1106-0.1109 (macOS arm64 and Linux x86-64, py3.12), eleven times the bar, and
#: the number moved by under 3e-4 for start values moved by 1e-14 (cell a and scale,
#: k = 0, ±1, ±3, ±7, 20).  Seed 39's S9 row carries no collinearity after the restart,
#: so it records only S7.  Seed 16's gap was 0.015-0.018.
C3_CANON_TOL = 3e-3
C3_SEPARATION_BAR = 1e-2
C3_POSITIVE_ARM_SEED = 39
C3_RESTARTED_CANON = {16: (0.999619, None), 17: (0.9999925, 0.9994748),
                      18: (0.9999962, 0.9999645), 39: (None, 0.8893)}


@pytest.mark.slow
@pytest.mark.parametrize("seed", sorted(C3_RESTARTED_CANON))
def test_after_a_restart_each_row_reads_the_restarted_fits_covariance(seed, monkeypatch):
    """Test 8: each final row's number is the restarted ``_answer_covariance``'s (whose
    result is ``restarted_result``) and reproduces the power report's restarted value;
    the caller's pre-restart covariance gives another number on at least one block
    (positive arm); the pre-restart rows read the caller's.  Revert: reading the
    caller's covariance for the final rows fails the first assertion.  About 15 s a seed.
    """
    ref, data, _ = arm_fit("C3_c2", seed)
    restarts = spy_on(monkeypatch, "_restart")
    out = ref.distortion_block_tests(data, reduced_retest=False)
    assert out.restarts and restarts
    final = next(r for r in reversed(restarts) if r.result_ is out.restarted_result)
    phase = ref.structure.phases[0]
    moved = 0.0
    for irrep, recorded in zip(("S9", "S7"), C3_RESTARTED_CANON[seed]):
        key = _key(phase, irrep)
        paths = held_paths(phase, key)
        row = row_of(out.tests, irrep)
        assert (row.collinearity, row.collinearity_partners) == collinearity_of(final, paths)
        if recorded is None:
            pass
        else:
            assert row.collinearity == pytest.approx(recorded, abs=C3_CANON_TOL)
        caller = collinearity_of(ref, paths)
        if row.collinearity is not None:
            moved = max(moved, abs(caller[0] - row.collinearity))
        pre = row_of(out.restarts[0].tests_before, irrep)
        assert (pre.collinearity, pre.collinearity_partners) == caller
    # the positive arm needs a seed whose caller and restarted covariances differ by
    # well over the bar: seed 39 (S7, 0.111); seeds 16, 17 and 18 differ by 0.017,
    # 3e-4 and 1e-4, and a gap under three bars is rounding's to move
    if seed == C3_POSITIVE_ARM_SEED:
        assert moved > C3_SEPARATION_BAR


# --------------------------------------------------------------------------
# 9. records
# --------------------------------------------------------------------------

def _record():
    row = _row("A", -1.0, 0.5).model_copy(update={
        "collinearity": 0.97, "collinearity_partners": [("phases.0.atoms.Ti.biso", 0.9)]})
    nested = DistortionBlockTests(tests=[row], reduced_to=[K["A"], K["D"]])
    return DistortionBlockTests(
        tests=[row],
        restarts=[DistortionRestart(
            held=[K["A"]], chi2_full_before=2.0, chi2_restricted=1.5, chi2_full_after=1.0,
            lowered=True, tests_before=[row],
            a_tau=[DistortionAmplitudeChange(phase=0, block=K["A"], a_tau_before=0.2,
                                             a_tau_after=0.01)],
            jump=1.0, status_after="converged", max_shift_over_esd_after=0.01)],
        untested=[DistortionUntested(phase=0, block=K["B"], reason=RD._NOT_NAMED),
                  DistortionUntested(phase=0, path="phases.0.parent_cell.strain.0",
                                     reason=RD._STRAIN)],
        reduced_retests=[DistortionReducedRetest(phase=0, block=K["A"], members=[K["A"], K["D"]],
                                                 same_as_stated=False, tests=nested),
                         DistortionReducedRetest(phase=0, block=K["C"], members=[K["C"]],
                                                 same_as_stated=True)])


def test_the_record_survives_a_json_round_trip_with_its_block_keys():
    """Test 9: pre rows, untested entries and a nested reduced entry round-trip, and a
    key read back still names its block (C4a's ``:858`` for the new places)."""
    rec = _record()
    back = DistortionBlockTests.model_validate_json(rec.model_dump_json())
    assert back == rec
    raw = json.loads(rec.model_dump_json())
    key = raw["reduced_retests"][0]["members"][1]
    assert RD._is_key(key) and tuple(back.reduced_retests[0].members[1]) == K["D"]
    assert back.restarts[0].a_tau[0].block == K["A"]


def test_every_new_field_is_a_number_a_key_a_count_or_a_reason_and_none_is_a_verdict():
    """Test 9: C4a's ``:577`` extended: no verdict field on any record of the call, and no
    verdict word in any reason the call writes."""
    for model in (DistortionBlockTest, DistortionBlockTests, DistortionRestart,
                  DistortionAmplitudeChange, DistortionUntested, DistortionReducedRetest):
        for name in model.model_fields:
            assert not any(w in name for w in VERDICT_WORDS), (model.__name__, name)
            assert "correlation" not in name, (model.__name__, name)
    for reason in (RD._NOT_NAMED, RD._INVARIANT, RD._NOT_FREED, RD._STRAIN):
        assert not any(w in reason.lower() for w in VERDICT_WORDS), reason
