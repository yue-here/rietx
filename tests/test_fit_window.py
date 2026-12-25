"""The fit window's three keywords, each naming its unit (WP-2075, issue #2174).

``two_theta_limits`` on a scan, ``tof_limits`` on a time-of-flight bank and
``d_limits`` on either (ruled 2026-12-12).  One function settles which was asked
for, :func:`rietx.schemas.pattern.fit_window`; the first half here asks it
directly, the second asks the calls and the stored history.
"""

from __future__ import annotations

import json
import math

import numpy as np
import pytest

import rietx as rx
from rietx.history.tree import RefinementTree
from rietx.schemas.history import RefinementState, window_of
from rietx.schemas.pattern import PatternData, fit_window
from tests.test_refine_synthetic import perturbed_models, synthesize
from tests.test_tof_refine import _synthetic_pattern, bank, silicon

pytestmark = pytest.mark.xdist_group("tof-refine")

SCALE = rx.Stage("scale", ["phases.*.scale", "instrument.background.c*"])
PLAN = rx.RefinementPlan(stages=[SCALE])


@pytest.fixture(scope="module")
def scan():
    return synthesize()


@pytest.fixture(scope="module")
def histogram():
    return _synthetic_pattern()


# --- the one function ------------------------------------------------------

def test_d_limits_on_a_scan_are_braggs_law_with_no_zero_shift(scan):
    _structure, ins = perturbed_models()
    ins.zero_shift.value = 0.3
    lam = ins.source.primary_wavelength
    lo, hi = fit_window(scan, "here", instrument=ins, d_limits=(1.5, 3.0))
    # λ = 2·d·sin θ, so the longer spacing is the lower angle
    assert 2 * 3.0 * math.sin(math.radians(lo / 2)) == pytest.approx(lam, rel=1e-13)
    assert 2 * 1.5 * math.sin(math.radians(hi / 2)) == pytest.approx(lam, rel=1e-13)


def test_d_limits_on_a_bank_are_its_calibration(histogram):
    """TOF = DIFC·d + DIFA·d² + TZERO + DIFB/d, every term set."""
    ins = bank(difc=10000.0, tzero=-7.0)
    ins.source.difa.value, ins.source.difb.value = 3.0, 11.0
    window = fit_window(histogram, "here", instrument=ins, d_limits=(1.0, 2.0))
    assert window == pytest.approx(
        (10000.0 + 3.0 - 7.0 + 11.0, 20000.0 + 12.0 - 7.0 + 5.5), rel=1e-13)


def test_a_d_under_half_the_wavelength_leaves_the_scan_open(scan):
    _structure, ins = perturbed_models()
    half = 0.5 * ins.source.primary_wavelength
    assert fit_window(scan, "here", instrument=ins,
                      d_limits=(0.5 * half, 3.0))[1] == 180.0


@pytest.mark.parametrize("asked, match", [
    ({"tof_limits": (1000.0, 2000.0)},
     r"^here: tof_limits is a window in µs of flight time, and this pattern is a "
     r"scan, whose channels are angles\. Pass two_theta_limits=\(low, high\) in "
     r"degrees, which run from .* here, or d_limits=\(low, high\) in Å\.$"),
    ({"two_theta_limits": (5.0, 20.0), "d_limits": (1.0, 2.0)},
     "^here: two_theta_limits and d_limits are each a window on the same pattern"),
    ({"two_theta_limits": (20.0, 5.0)}, "two_theta_limits must run low to high.*inverted"),
    ({"d_limits": (3.0, 1.0)}, "d_limits must run low to high.*inverted"),
    ({"d_limits": (2.0, 2.0)}, "d_limits must run low to high.*empty"),
    ({"d_limits": (0.0, 2.0)}, "^here: d_limits are d-spacings in Å and must be positive"),
    ({"d_limits": 2.0}, r"^here: d_limits takes a \(low, high\) pair, not 2\.0$"),
    ({"d_limits": (0.01, 0.02)}, "lies at or under half the wavelength"),
    ({"d_limits": (200.0, 300.0)},
     r"^here: d_limits=\(200, 300\) Å, .* degrees here, lies outside the pattern, "
     r"whose channels run from .* degrees \(.* Å\)\.$"),
])
def test_what_a_scan_refuses(scan, asked, match):
    _structure, ins = perturbed_models()
    with pytest.raises(ValueError, match=match):
        fit_window(scan, "here", instrument=ins, **asked)


def test_what_a_bank_refuses(histogram):
    def ask(ins=None, **asked):
        return fit_window(histogram, "here", instrument=ins or bank(), **asked)

    with pytest.raises(ValueError, match=r"tof_limits=\(20, 120\) lies outside the "
                                         r"pattern, whose channels run from 8000 to "
                                         r"45000 µs\.$"):
        ask(tof_limits=(20.0, 120.0))
    with pytest.raises(ValueError, match="tof_limits must run low to high"):
        ask(tof_limits=(30000.0, 20000.0))
    # a flight time that turns over inside the window has no window in µs
    turned = bank()
    turned.source.difa.value = -2000.0
    with pytest.raises(ValueError, match="does not rise with d all the way"):
        ask(turned, d_limits=(1.0, 6.0))
    with pytest.raises(ValueError, match="neutron_tof|flight time"):
        ask(perturbed_models()[1], d_limits=(1.0, 2.0))


def test_a_window_on_the_patterns_own_axis_is_passed_through(scan, histogram):
    """The object, not a copy: what a fit does with it cannot have moved."""
    window = (5, 20.0)
    assert fit_window(scan, "here", instrument=perturbed_models()[1],
                      two_theta_limits=window) is window
    window = (9000.0, 20000.0)
    assert fit_window(histogram, "here", instrument=bank(),
                      tof_limits=window) is window
    assert fit_window(scan, "here", instrument=None) is None


# --- the calls ---------------------------------------------------------------

def _fitted(ref, data, **window):
    return ref.fit(data, plan=PLAN, telemetry=False, **window)


def test_a_scan_fit_in_d_is_the_fit_in_degrees(scan):
    """Every number of it, and the record holds the window in degrees."""
    in_d = rx.Refinement(*perturbed_models())
    result = _fitted(in_d, scan, d_limits=(1.5, 3.0))
    window = fit_window(scan, "", instrument=in_d.instrument, d_limits=(1.5, 3.0))
    same = _fitted(rx.Refinement(*perturbed_models()), scan, two_theta_limits=window)
    assert result.two_theta == same.two_theta and result.y_calc == same.y_calc
    assert [p.value for p in result.parameters] == [p.value for p in same.parameters]
    assert result.fit_range.limits_requested == window
    state = in_d.history[result.node_id].state
    assert (state.two_theta_limits, state.tof_limits) == (window, None)


def test_the_window_stays_put_as_the_calibration_moves(histogram):
    """Realised once: a stage after TZERO moved reuses the first fit's µs."""
    ref = rx.Refinement(silicon(), bank())
    first = _fitted(ref, histogram, d_limits=(1.0, 3.0))
    ref.set_values({"instrument.source.tzero": 400.0})
    after = ref.run_stage(histogram, SCALE, telemetry=False)
    assert after.tof == first.tof
    moved = ref.run_stage(histogram, SCALE, d_limits=(1.0, 3.0), telemetry=False)
    assert moved.tof[0] > first.tof[0]


def test_suggest_reads_the_window_in_d(scan):
    ref = rx.Refinement(*perturbed_models())
    _fitted(ref, scan)
    window = fit_window(scan, "", instrument=ref.instrument, d_limits=(1.5, 3.0))
    in_d = ref.suggest(scan, d_limits=(1.5, 3.0))
    assert in_d.chi2_red == ref.suggest(scan, two_theta_limits=window).chi2_red
    assert in_d.chi2_red != ref.suggest(scan).chi2_red


def test_evaluate_refine_and_a_series_take_d(scan):
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins)
    window = fit_window(scan, "", instrument=ins, d_limits=(1.5, 3.0))
    n = int(rx.project.fitted_mask(scan, window).sum())
    assert 10 < n < len(scan.two_theta)
    assert len(ref.evaluate(scan, d_limits=(1.5, 3.0)).two_theta) == n
    assert len(rx.refine(scan, structure, ins, plan=PLAN, telemetry=False,
                         d_limits=(1.5, 3.0)).two_theta) == n
    kept = []
    rx.refine_sequential([scan, scan], structure, ins, plan=PLAN, telemetry=False,
                         d_limits=(1.5, 3.0),
                         on_result=lambda i, r: kept.append(len(r.two_theta)))
    assert kept == [n, n]
    with pytest.raises(ValueError, match="two_theta_limits and d_limits"):
        rx.refine_sequential([scan], structure, ins, plan=PLAN, telemetry=False,
                             two_theta_limits=window, d_limits=(1.5, 3.0))


def test_a_projects_own_range_gives_way_to_a_window_the_call_names(scan, tmp_path):
    rows = zip(scan.two_theta, scan.intensity, strict=True)
    (tmp_path / "x.xy").write_text("\n".join(f"{x!r} {y!r}" for x, y in rows),
                                   encoding="utf-8")
    structure, ins = perturbed_models()
    project = rx.Project.create(tmp_path / "p.rex", pattern=tmp_path / "x.xy",
                                structure=structure, instrument=ins,
                                two_theta_limits=(5.0, 20.0))
    window = fit_window(project.data, "", instrument=ins, d_limits=(1.5, 3.0))
    n = int(rx.project.fitted_mask(project.data, window).sum())
    assert len(project.fit(plan=PLAN, d_limits=(1.5, 3.0)).two_theta) == n
    assert len(project.run_stage(SCALE, d_limits=(1.5, 3.0)).two_theta) == n
    # and the project's setting is the next run's still
    assert project.doc.two_theta_limits == (5.0, 20.0)
    assert max(project.fit(plan=PLAN).two_theta) <= 20.0
    with pytest.raises(ValueError, match="tof_limits is a window in µs"):
        project.fit(plan=PLAN, tof_limits=(5.0, 20.0))


# --- the stored window -------------------------------------------------------

def _as_written_before(path):
    """The log as a build before the keyword wrote it: µs under the 2θ name."""
    lines, moved = [], 0
    for line in path.read_text(encoding="utf-8").splitlines():
        record = json.loads(line)
        state = (record.get("node") or record).get("state")
        if state is not None:
            window = state.pop("tof_limits")
            if window is not None:
                state["two_theta_limits"] = window
                moved += 1
        lines.append(json.dumps(record))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return moved


def test_an_old_bank_history_opens_and_means_the_same(histogram, tmp_path):
    path = tmp_path / "bank.jsonl"
    ref = rx.Refinement(silicon(), bank(), history=path)
    window = (12000.0, 30000.0)
    result = _fitted(ref, histogram, tof_limits=window)
    new = ref.history[result.node_id].state
    assert (new.tof_limits, new.two_theta_limits) == (window, None)
    replayed = rx.replay(ref.history, result.node_id, histogram)

    del ref
    assert _as_written_before(path) >= 1
    tree = RefinementTree.load(path)
    old = tree[result.node_id].state
    assert (old.tof_limits, old.two_theta_limits) == (window, None)
    again = rx.replay(tree, result.node_id, histogram)
    assert again.tof == replayed.tof and again.y_calc == replayed.y_calc
    # and the working state continues on the window it recorded
    resumed = rx.Refinement.from_node(tree, result.node_id)
    assert resumed.run_stage(histogram, SCALE, telemetry=False).tof == result.tof


def test_a_scans_stored_window_is_left_where_it_is(scan):
    ref = rx.Refinement(*perturbed_models())
    result = _fitted(ref, scan, two_theta_limits=(5.0, 20.0))
    dumped = ref.history[result.node_id].state.model_dump(mode="json")
    del dumped["tof_limits"]                            # as an older file has it
    state = RefinementState.model_validate(dumped)
    assert (state.two_theta_limits, state.tof_limits) == ((5.0, 20.0), None)
    assert window_of(state) == (5.0, 20.0)


def test_a_window_of_zero_counts_names_the_banks_own_keyword(histogram):
    y = np.where(histogram.tof_us() > 20000.0, 100.0, 0.0)
    dark = PatternData(tof=histogram.tof, intensity=y.tolist(),
                       intensity_basis="density")
    with pytest.raises(ValueError, match=r"widen tof_limits=\(9000\.0, 15000\.0\)"):
        _fitted(rx.Refinement(silicon(), bank()), dark, tof_limits=(9000.0, 15000.0))
