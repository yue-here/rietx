"""``fit_range`` of a joint fit's patterns and of a replayed step (issue #1481).

A single fit's record is ``tests/test_fit_range.py``'s.  Here each pattern of a
joint fit has the same record under the same name, on ``PatternResult``, and
``rx.replay`` gives the one its step's fit made.
"""

from __future__ import annotations

import pytest

import rietx as rx
from rietx.io.cif.powder import pattern_items
from rietx.report.fit_range import fit_range_record
from rietx.schemas.pattern import fit_window
from rietx.schemas.results import RefinementResult
from tests.test_fit_window import PLAN
from tests.test_refine_synthetic import perturbed_models, synthesize
from tests.test_tof_refine import _synthetic_pattern, bank

pytestmark = pytest.mark.xdist_group("tof-refine")

LIMITS = (6.0, 20.0)
BAND = (10.0, 11.0)
#: what the record says of the file and the window alone, with no fitted model
ARITHMETIC = ("file_range", "n_file", "limits_requested", "limits_applied",
              "excluded_declared", "excluded_applied", "fitted_range", "n_fitted",
              "counts_file", "counts_fitted")


def _banded(data):
    return data.model_copy(update={"excluded_regions": [BAND]})


@pytest.fixture(scope="module")
def scan():
    return synthesize()


@pytest.fixture(scope="module")
def joint(scan):
    """An uncut scan, one cut at both ends with a region out, and a bank."""
    structure, ins = perturbed_models()
    ref = rx.JointRefinement(structure, [ins, ins.model_copy(deep=True), bank()])
    data = [scan, _banded(scan), _synthetic_pattern()]
    result = ref.fit(data, plan=PLAN, telemetry=False, weights=[1.0] * 3,
                     two_theta_limits=[None, LIMITS, None],
                     tof_limits=[None, None, (9000.0, 30000.0)])
    return ref, data, result


def test_each_pattern_of_a_joint_fit_records_its_own_range(joint):
    _ref, data, result = joint
    whole, cut, tof = result.patterns
    for pattern, own, limits in ((whole, data[0], None), (cut, data[1], LIMITS)):
        record = fit_range_record(own, limits)
        for name in ARITHMETIC:
            assert getattr(pattern.fit_range, name) == getattr(record, name), name
        assert pattern.fit_range.n_fitted == len(pattern.two_theta)
    assert whole.fit_range.outside == []
    assert [s.kind for s in cut.fit_range.outside] == ["below", "excluded", "above"]
    # read off this pattern's compiled model and fitted channels
    assert all(s.reflections is not None and s.level_ratio is not None
               for s in cut.fit_range.outside)
    # a bank's cuts are in µs and the record is in degrees, as a single fit's
    assert tof.fit_range is None
    # no range is the joint fit's own, the rule ``sigma_rule`` follows
    assert result.fit_range is None


def test_a_patterns_view_and_a_saved_result_keep_the_range(joint):
    _ref, _data, result = joint
    back = RefinementResult.model_validate_json(result.model_dump_json())
    for h, pattern in enumerate(result.patterns):
        assert result.for_pattern(h).fit_range == pattern.fit_range
        assert back.patterns[h].fit_range == pattern.fit_range


def test_a_refit_keeps_each_range(joint):
    ref, data, result = joint
    again = ref.refit(data, telemetry=False)
    assert [p.fit_range and p.fit_range.limits_requested for p in again.patterns] == [
        p.fit_range and p.fit_range.limits_requested for p in result.patterns]


def test_a_restart_from_a_saved_result_asks_for_the_banks_range_alone(joint):
    """A result records the scans' ranges and no bank's.  Passing the bank's
    dropped the scans' too, in process and from a saved result."""
    ref, data, result = joint
    saved = RefinementResult.model_validate_json(result.model_dump_json())
    structure, ins = perturbed_models()
    fresh = rx.JointRefinement(structure, [ins, ins.model_copy(deep=True), bank()])
    with pytest.raises(ValueError, match="pattern 2 on .* pass tof_limits"):
        fresh.refit(data, result=saved, telemetry=False)
    bank_only = [None, None, (9000.0, 30000.0)]
    for again in (fresh.refit(data, result=saved, tof_limits=bank_only, telemetry=False),
                  ref.refit(data, tof_limits=bank_only, telemetry=False)):
        assert [len(p.x()) for p in again.patterns] == [
            len(p.x()) for p in result.patterns]


def test_a_joint_fit_of_one_pattern_has_the_single_fits_record(scan):
    """The oracle for the half read off the model: one pattern is one fit."""
    structure, ins = perturbed_models()
    data = _banded(scan)
    single = rx.Refinement(structure.model_copy(deep=True), ins.model_copy(deep=True),
                           history=False).fit(data, plan=PLAN, d_limits=(1.3, 4.5))
    joint = rx.JointRefinement(structure, [ins]).fit(
        [data], plan=PLAN, d_limits=(1.3, 4.5), telemetry=False)
    [pattern] = joint.patterns
    assert pattern.fit_range.limits_requested == fit_window(
        data, "here", instrument=ins, d_limits=(1.3, 4.5))
    want, got = (r.model_dump() for r in (single.fit_range, pattern.fit_range))
    spans = [(w, g) for w, g in zip(want.pop("outside"), got.pop("outside"), strict=True)]
    assert got == want and spans
    for w, g in spans:
        rows = list(zip(w.pop("reflections"), g.pop("reflections"), strict=True))
        assert g == pytest.approx(w, rel=1e-6)
        for a, b in rows:
            assert a.pop("hkl") == b.pop("hkl")
            assert b == pytest.approx(a, rel=1e-6)


def test_a_joint_patterns_cif_loop_states_the_measured_range(scan):
    """A joint fit's file is written per pattern, from that pattern's view."""
    structure, ins = perturbed_models()
    result = rx.JointRefinement(structure, [ins, ins.model_copy(deep=True)]).fit(
        [_banded(scan), scan], plan=PLAN, telemetry=False,
        two_theta_limits=[LIMITS, None])
    lam = ins.source.primary_wavelength
    pairs = dict(pattern_items(result.for_pattern(0), lam)[0])
    assert pairs["_pd_meas_number_of_points"] == str(len(scan.two_theta))
    assert "_pd_proc_info_excluded_regions" in pairs


# --- a replayed step --------------------------------------------------------

@pytest.mark.parametrize("window", [{"two_theta_limits": LIMITS},
                                    {"d_limits": (1.3, 4.5)}, {}])
def test_a_replayed_step_states_what_its_fit_fitted(scan, window):
    data = _banded(scan)
    ref = rx.Refinement(*perturbed_models())
    fit = ref.fit(data, plan=PLAN, **window)
    # whatever the pattern excludes now
    again = rx.replay(ref.history, "head", scan)
    assert again.fit_range == fit.fit_range is not None
    # a model edit fitted nothing
    ref.set_values({"instrument.zero_shift": 0.01})
    assert rx.replay(ref.history, "head", data).fit_range is None


def test_an_old_step_replayed_over_other_channels_states_no_range(scan):
    data = _banded(scan)
    ref = rx.Refinement(*perturbed_models())
    fit = ref.fit(data, plan=PLAN, two_theta_limits=LIMITS)
    ref.history["head"].state.excluded_regions = None
    assert rx.replay(ref.history, "head", scan).fit_range is None
    assert rx.replay(ref.history, "head", data).fit_range == fit.fit_range


def test_a_replayed_bank_step_has_no_range():
    from tests.test_tof_refine import silicon

    ref = rx.Refinement(silicon(), bank())
    data = _synthetic_pattern()
    ref.fit(data, plan=PLAN, tof_limits=(9000.0, 30000.0))
    assert rx.replay(ref.history, "head", data).fit_range is None
