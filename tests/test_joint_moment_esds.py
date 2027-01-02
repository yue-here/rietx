"""Issue #2710: a joint fit's report prints the moment sums its patterns determine.

``JointRefinement.report`` handed the moment arm neither the joint covariance
nor the discarded directions, so a powder-degenerate pair's quadrature sum and
a shared position's moment came back without the esd a single fit prints.  Each
pattern now gets its own columns of the joint solve.  Which pairs are looked at
is the single fit's rule, the fit's five worst correlations; a joint fit has
five for all its patterns together, so a pattern's pair can miss them.

Synthetic, typed here: Mn³⁺ moments on a cubic P 1 cell, with Poisson noise.
No number is a claim about a specimen.  Two moments along different axes at
(0, 0, 0) and (0, 0, ½) are an exactly degenerate pair, so √(m₁² + m₂²) is
determined and neither modulus is.

The tolerances between two fits' esds: macOS arm64 and Linux x86-64 give every
compared ratio alike to 1e-14 (measured 2026-12-30).  The ratios themselves are
0.01 % off one for the added zero shift, 2e-6 for the one-pattern and X-ray
cases, and 1.0 % and 1.4 % for the two combined ones, where 1/σ² adding is an
approximation: each single fit carries its own χ² and inflation.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx.optimize.cancel import CancelToken, RefinementCancelled
from rietx.report import build_report
from rietx.schemas.results import MomentAngleTest
from rietx.schemas.structure import Atom, Cell, MagneticSymmetry, Moment, Phase
from tests.test_magnetic_cosited_support import _ortho_mixed
from tests.test_magnetic_cosited_support import neutron as cosited_neutron
from tests.test_magnetic_cosited_support import simulate as cosited_simulate

# the module fixtures are shared, so the module stays on one worker
pytestmark = pytest.mark.xdist_group("joint-moment-esds")

OUT = Path(__file__).parent / "output"
P = rx.Parameter
GRID = np.arange(8.0, 130.0, 0.05)
AXES = ((1, 0, 0), (0, 1, 0), (0, 0, 1))
PAIR_SITES = ((0.0, 0.0, 0.0), (0.0, 0.0, 0.5))
ONE_POSITION = ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0))
TRUE, START = (2.0, 1.5), (1.75, 1.75)
LAMS = (2.4, 1.6)


def _phase(moments, sites=PAIR_SITES, *, name="pair", a=5.0) -> Phase:
    """One Mn³⁺ per entry of ``moments``, the i-th along crystal axis i."""
    atoms = [Atom(label=f"Mn{i + 1}", species="Mn", biso=P(value=0.4),
                  x=P(value=x), y=P(value=y), z=P(value=z),
                  moment=Moment.from_values(tuple(m * c for c in AXES[i]), "Mn3+"))
             for i, (m, (x, y, z)) in enumerate(zip(moments, sites, strict=True))]
    atoms.append(Atom(label="O1", species="O", biso=P(value=0.4),
                      x=P(value=0.5), y=P(value=0.5), z=P(value=0.5)))
    return Phase(name=name, space_group="P 1",
                 cell=Cell(**dict.fromkeys("abc", P(value=a)),
                           **dict.fromkeys(("alpha", "beta", "gamma"), P(value=90.0))),
                 magnetic_symmetry=MagneticSymmetry(operations=["x,y,z,+1"]),
                 atoms=atoms)


def _structure(*phases) -> rx.Structure:
    return rx.Structure(phases=list(phases))


def _neutron(lam):
    return rx.Instrument.constant_wavelength_neutron(lam, fwhm_deg=0.35)


def _simulate(instrument, seed, *phases) -> rx.PatternData:
    y = np.asarray(rx.Refinement(_structure(*phases), instrument).predict(GRID)) + 40.0
    y = y + np.random.default_rng(seed).normal(scale=np.sqrt(y))
    return rx.PatternData(two_theta=GRID.tolist(), intensity=y.tolist())


def _plan(*extra) -> rx.RefinementPlan:
    return rx.RefinementPlan(stages=[
        rx.Stage("scale", ["phases.*.scale", "instrument.background.c*", *extra]),
        rx.Stage("moment", ["phases.*.atoms.*.moment.dof0"])])


def _single(stem, data, instrument, *phases):
    ref = rx.Refinement(_structure(*phases), instrument)
    result = ref.fit(data, plan=_plan())
    assert result.status == "converged"
    OUT.mkdir(exist_ok=True)
    result.plot(OUT / f"joint_moment_esds_{stem}.png")
    return ref


def _joint(stem, data, instruments, structure, *, plan=None, declare=None):
    ref = rx.JointRefinement(structure, instruments, declare=declare)
    result = ref.fit(data, plan=plan or _plan())
    assert result.status == "converged"
    OUT.mkdir(exist_ok=True)
    for h in range(len(data)):
        result.for_pattern(h).plot(OUT / f"joint_moment_esds_{stem}_h{h}.png")
    return ref


def _sums(report, phase=0) -> tuple:
    """The phase's quadrature sum and its esd, which both rows must agree on."""
    rows = [r for r in report.magnetic if r.path.startswith(f"phases.{phase}.")]
    found = {(r.paired_magnitude, r.paired_magnitude_esd) for r in rows}
    assert len(found) == 1, found
    return found.pop()


@pytest.fixture(scope="module")
def data():
    return [_simulate(_neutron(lam), seed, _phase(TRUE))
            for lam, seed in zip(LAMS, (1, 2), strict=True)]


@pytest.fixture(scope="module")
def singles(data):
    return [_single(f"single_{lam}", d, _neutron(lam), _phase(START))
            for d, lam in zip(data, LAMS, strict=True)]


@pytest.fixture(scope="module")
def pair(data):
    return _joint("pair", data, [_neutron(lam) for lam in LAMS], _structure(_phase(START)))


def test_a_degenerate_pair_prints_its_sum_in_every_patterns_report(pair, singles):
    """The two patterns share the moments and nothing else that correlates
    with them, so the joint esd is the two single fits' combined, 1/σ² adding."""
    alone = [_sums(s.report())[1] for s in singles]
    combined = 1.0 / math.sqrt(sum(1.0 / e ** 2 for e in alone))
    for h in (0, 1):
        report = pair.report(h)
        value, esd = _sums(report)
        assert esd == pytest.approx(combined, rel=0.03)
        assert abs(value - 2.5) < 4 * esd
        # the sum is measured, and neither modulus is; no verdict is added
        assert [r.magnitude_esd for r in report.magnetic] == [None, None]
        assert [r.supported for r in report.magnetic] == [None, None]
        assert all(f"+/- {esd:.3f}" in r.note for r in report.magnetic)


def test_a_joint_fit_of_one_pattern_reports_as_the_single_fit(data, singles):
    ref = _joint("one_pattern", data[:1], [_neutron(LAMS[0])], _structure(_phase(START)))
    value, esd = _sums(ref.report(0))
    alone, alone_esd = _sums(singles[0].report())
    # the two solvers stop at points 0.0006 esd apart
    assert abs(value - alone) < 0.01 * alone_esd
    assert esd == pytest.approx(alone_esd, rel=1e-4)


def test_a_shared_position_prints_its_moment_with_an_esd():
    ins = [_neutron(lam) for lam in LAMS]
    data = [_simulate(i, s, _phase(TRUE, ONE_POSITION))
            for i, s in zip(ins, (1, 2), strict=True)]
    start = _phase(START, ONE_POSITION)
    alone = [_single(f"single_position_{lam}", d, i, start).report().magnetic[0]
             .cosited_magnitude_esd for lam, d, i in zip(LAMS, data, ins, strict=True)]
    joint = _joint("position", data, ins, _structure(start))
    combined = 1.0 / math.sqrt(sum(1.0 / e ** 2 for e in alone))
    for h in (0, 1):
        for row in joint.report(h).magnetic:
            assert row.cosited_magnitude_esd == pytest.approx(combined, rel=0.03)
            assert abs(row.cosited_magnitude - 2.5) < 4 * row.cosited_magnitude_esd


def test_patterns_with_different_free_columns_read_their_own(data, pair):
    """A zero shift free in pattern 1 alone puts the moments at other columns
    of the joint matrix than of either pattern's own."""
    ref = _joint("free_columns", data, [_neutron(lam) for lam in LAMS], _structure(_phase(START)),
                 plan=_plan("pattern.1.instrument.zero_shift"))
    n = [len(t.free_paths) for t in ref.mtable.tables]
    assert n[1] == n[0] + 1
    for h in (0, 1):
        esd = _sums(ref.report(h))[1]
        assert esd is not None
        assert esd == pytest.approx(_sums(pair.report(h))[1], rel=0.01)


def test_a_shared_and_a_per_pattern_moment_on_one_discarded_direction():
    """Mn1 is shared and Mn2 is each pattern's own, so one discarded direction
    runs through all three and each pattern reads its own part of it.  Pattern
    0's pair is not among the fit's five worst correlations, and nothing here
    asks whether its sum is printed."""
    ins = [_neutron(lam) for lam in LAMS]
    own = (1.5, 1.0)
    data = [_simulate(i, s, _phase((2.0, m)))
            for i, s, m in zip(ins, (3, 4), own, strict=True)]
    ref = _joint("shared_and_own", data, ins, _structure(_phase(START)),
                 declare=rx.Declaration(per_pattern=["phases.*.atoms.Mn2.moment.*"]))
    sums = [_sums(ref.report(h)) for h in (0, 1)]
    assert sums[1][1] is not None
    for (value, esd), m in zip(sums, own, strict=True):
        if esd is not None:
            assert esd < 0.02
            assert abs(value - math.hypot(2.0, m)) < 4 * esd


def test_patterns_that_each_refine_their_own_pair_print_their_own_sums():
    """Six pairs at ρ = −1 and different true sums, so a report that read
    another pattern's columns would print the wrong one.  One pair of the six
    is past the fit's five worst correlations."""
    ins = [_neutron(LAMS[k % 2]) for k in range(6)]
    truths = [(2.0, 1.5 - 0.2 * k) for k in range(6)]
    data = [_simulate(i, 10 + k, _phase(m)) for k, (i, m) in enumerate(zip(ins, truths, strict=True))]
    ref = _joint("six_patterns", data, ins, _structure(_phase(START)),
                 declare=rx.Declaration(per_pattern=["phases.*.atoms.*.moment.*"]))
    sums = [_sums(ref.report(h)) for h in range(6)]
    printed = [h for h, (_, esd) in enumerate(sums) if esd is not None]
    assert len(printed) >= 5
    for h in printed:
        assert abs(sums[h][0] - math.hypot(*truths[h])) < 4 * sums[h][1]


def test_a_sum_the_data_do_not_determine_still_has_no_esd():
    """Three mutually orthogonal moments on three sites: the powder measures
    one sum of three squares, so no pair's sum is determined."""
    sites = (*PAIR_SITES, (0.0, 0.5, 0.0))
    ins = [_neutron(lam) for lam in LAMS]
    data = [_simulate(i, s, _phase((2.0, 1.5, 1.0), sites))
            for i, s in zip(ins, (5, 6), strict=True)]
    ref = _joint("three_sites", data, ins, _structure(_phase((1.6, 1.6, 1.6), sites)))
    for h in (0, 1):
        report = ref.report(h)
        assert _sums(report) == (None, None)
        assert [r.magnitude_esd for r in report.magnetic] == [None] * 3


def test_a_phase_only_one_pattern_holds_reports_its_sum():
    ins = [_neutron(lam) for lam in LAMS]
    other = _phase((1.5, 1.0), name="other", a=6.1)
    data = [_simulate(ins[0], 7, _phase(TRUE), other), _simulate(ins[1], 8, _phase(TRUE))]
    with_both = _structure(_phase(START), _phase((1.2, 1.2), name="other", a=6.1))
    without = with_both.model_copy(deep=True)
    without.phases[1].scale = P(value=0.0, vary=False)
    ref = _joint("second_phase", data, ins, [with_both, without])
    for phase, truth in ((0, 2.5), (1, math.hypot(1.5, 1.0))):
        value, esd = _sums(ref.report(0), phase)
        assert esd is not None and esd < 0.02
        assert abs(value - truth) < 4 * esd


def test_the_sums_esd_is_scaled_as_every_parameter_esd_is(data, singles):
    """A joint esd carries the joint χ² and its inflation.  An X-ray pattern
    says nothing of a moment, and its misfit raises the sum's esd by the factor
    it raises the neutron pattern's own background esd by."""
    xray = rx.Instrument.debye_scherrer(1.5406)
    ref = _joint("xray", [_simulate(xray, 21, _phase(TRUE)), data[0]],
                 [xray, _neutron(LAMS[0])], _structure(_phase(START)))
    c0 = "instrument.background.c0"
    esd = {p.path: p.stderr for p in ref.result_.parameters}[f"pattern.1.{c0}"]
    alone = {p.path: p.stderr for p in singles[0].result_.parameters}[c0]
    factor = esd / alone
    assert factor > 2.0        # else the test could not tell scaled from not
    assert _sums(ref.report(1))[1] == pytest.approx(
        factor * _sums(singles[0].report())[1], rel=1e-3)
    assert not ref.report(0).magnetic


def test_the_angles_a_positions_esd_leaves_out_are_named_bare():
    """A per-pattern angle is ``pattern.0.phases…`` in the joint stage record and
    ``phases…`` in the pattern's own report.

    The angles are held and the record is written here.  With the angles free,
    rounding decides where this fit stops, because the two ions share one
    position and the pattern barely separates them: intensities moved by 1e-15
    of themselves left out four of pattern 0's angles or two (arm64 macOS,
    2027-01-02), and the nightly's macOS job left out none.
    """
    data = cosited_simulate(_ortho_mixed(1.2, 0.8))
    ref = rx.JointRefinement(
        _structure(_ortho_mixed(2.0, 1.0)), [cosited_neutron(), cosited_neutron()],
        declare=rx.Declaration(per_pattern=["phases.*.atoms.*.moment.dof0"]))
    result = ref.fit([data, data], plan=rx.RefinementPlan(stages=[
        rx.Stage("scale", ["phases.*.scale", "instrument.background.c*"]),
        rx.Stage("moment", ["phases.*.atoms.*.moment.dof0"])]))
    assert result.status == "converged"
    OUT.mkdir(exist_ok=True)
    for h in range(2):
        result.for_pattern(h).plot(OUT / f"joint_moment_esds_bare_h{h}.png")
    from rietx.report.magnetic import stationary_angle_paths
    # a different set per pattern, so neither can be read for the other
    own = {0: ["phases.0.atoms.Cr2.moment.dof1", "phases.0.atoms.Fe1.moment.dof1",
               "phases.0.atoms.Fe1.moment.dof2"],
           1: ["phases.0.atoms.Cr2.moment.dof2"]}
    joint = [f"pattern.{h}.{p}" for h, paths in own.items() for p in paths]
    for h in own:
        for row in ref.report(h).magnetic:
            assert row.cosited_magnitude_esd is not None
            assert row.cosited_esd_excludes == []   # nothing was left out yet
    ref.result_.stages[-1].moment_angle_tests = [MomentAngleTest(
        paths=joint, reached=True, statistic=0.2, cut=10.2, zeroed=True,
        stationary_at=dict.fromkeys(joint, 0.0))]
    for h, paths in own.items():
        rows = ref.report(h).magnetic
        assert rows
        for row in rows:
            assert row.cosited_magnitude_esd is not None
            assert sorted(row.cosited_esd_excludes) == paths
    # the record on the result keeps the joint spelling
    assert stationary_angle_paths(ref.result_.stages[-1]) == tuple(joint)


def test_the_esds_are_the_fits_own_after_a_cancelled_refit(data):
    """The table is the working state, and a cancelled fit moves it."""
    ref = _joint("cancelled", data, [_neutron(lam) for lam in LAMS], _structure(_phase(START)))
    before = [ref.report(h).model_dump() for h in (0, 1)]
    assert before[0]["magnetic"][0]["paired_magnitude_esd"] is not None
    token = CancelToken()

    def hook(event):
        if event["kind"] == "stage_start" and event["data"]["stage"] == "moment":
            token.cancel()

    with pytest.raises(RefinementCancelled):
        ref.fit(data, plan=_plan("instrument.zero_shift"), weights=[1.0, 4.0],
                events=hook, cancel=token)
    assert [ref.report(h).model_dump() for h in (0, 1)] == before


def test_a_stored_joint_result_reports_no_sum_as_a_stored_single_one(pair, singles):
    """The covariance is not serialised, so a report built from a saved result
    says no more for a joint fit than for a single one."""
    single = singles[0]
    for ref, saved_view, model, answer, live in (
            (pair, lambda r: r.for_pattern(0), pair._models[0],
             pair._answer[0], pair.report(0)),
            (single, lambda r: r, single._model,
             single._answer, single.report())):
        saved = type(ref.result_).model_validate_json(ref.result_.model_dump_json())
        report = build_report(saved_view(saved), model=model, **{
            k: answer[k] for k in ("values", "structure", "instrument")})
        assert _sums(live)[1] is not None
        assert len(report.magnetic) == len(live.magnetic) == 2
        assert _sums(report) == (None, None)


def test_a_report_can_still_be_asked_without_the_covariance(pair):
    """The keywords are defaults, so a caller's own value wins."""
    bare = pair.report(0, covariance=None)
    assert _sums(bare) == (None, None)
