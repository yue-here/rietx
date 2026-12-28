"""A plan that frees a magnetic width keeps the closing stage by default (#1850).

Ruled on #1708 (2026-11-19), before WP-2222 turned the closing stage off by
default: **a plan whose stages free ``magnetic_lor_size`` or
``magnetic_lor_strain`` keeps the closing stage at ``CLOSING_WINDOW_TOL``**,
as ``strategy.magnetic._close`` does, and an explicit
``closing_window_tol=None`` still turns it off.  The ground is
``MAGNETIC_SIZING_FLOOR``'s audit row: a width freed from zero is drawn on
windows sized at the 0.1° floor, which is safe "behind the closing stage
only".

The claim under test is the one the ruling buys: **with the closing stage the
answer does not depend on how the plan was staged.**  The three-step preset
and a one-stage plan freeing the same globs, both as a caller builds them,
land within the ruled start-test bar of the closing-stage answer.  The bar is
0.1 plain esd (``stderr_uncorrected``), the larger of the two arms' esds, on
every row but the background: the staged start test's bar (WP-2002, the sixth
round's Q2, ruled 2026-10-21; ``tests/test_staged_start_invariance.py``
``ESD_BAR``), stated before these fits were run.

**The control can fail.**  The one-stage plan with ``closing_window_tol=None``
passed explicitly runs no closing stage and must land outside the bar.  On
``main`` before this change both default arms ran that way, and #1850's
repro put the moment 0.10 esd (preset) and 0.22 esd (one stage, the
inflated esd) from the closing-stage answer.
"""

from __future__ import annotations

from dataclasses import replace
from functools import lru_cache

import numpy as np
import pytest

import rietx as rx
from rietx.params.vector import ParameterTable
from rietx.schemas.plan import CLOSING_WINDOW_TOL, PlanSpec
from rietx.strategy.staged import (
    CLOSING_STAGE_NAME,
    MAGNETIC_WIDTH_STAGE_PATHS,
    PLAN_PRESETS,
    Stage,
)
from tests.test_magnetic import LAMBDA_CW
from tests.test_magnetic_width import SIZE, _mnf2

#: the ruled bar for a staged plan's start test, in plain esd (WP-2002, the
#: sixth round's Q2, 2026-10-21); the same number as
#: ``test_staged_start_invariance.ESD_BAR``
ESD_BAR = 0.1

_WIDTH_GLOBS = sorted({g for s in MAGNETIC_WIDTH_STAGE_PATHS for g in s})


def _one_stage(**kw) -> rx.RefinementPlan:
    """Every glob the preset frees, in one stage, as a caller writes it."""
    return rx.RefinementPlan(stages=[Stage("all_at_once", list(_WIDTH_GLOBS))], **kw)


# ======================================================== the plan's default

def _table(*, magnetic=True, source="neutron"):
    """The parameter table of a fit: MnF₂ (or its nuclear twin) on a source."""
    ph = _mnf2(magnetic=magnetic)
    ins = (rx.Instrument.constant_wavelength_neutron(LAMBDA_CW) if source == "neutron"
           else rx.Instrument.bragg_brentano())
    return ParameterTable(rx.Structure(phases=[ph]), ins)


def _settled(plan: rx.RefinementPlan, table) -> rx.RefinementPlan:
    """What a fit does first: settle an unset closing window from its table."""
    return plan._settled_for(table.would_free(plan._stage_globs()))


def test_the_preset_keeps_the_closing_stage_on_a_table_that_frees_a_width():
    plan = _settled(PLAN_PRESETS["magnetic_width"](), _table())
    assert plan.closing_window_tol == CLOSING_WINDOW_TOL
    assert plan.run_stages()[-1].name == CLOSING_STAGE_NAME
    assert plan.stage_window_tols()[-1] == CLOSING_WINDOW_TOL


@pytest.mark.parametrize("glob", [
    "phases.*.magnetic_lor_size", "phases.*.magnetic_lor_strain",
    "phases.0.magnetic_lor_size", "phases.*.magnetic_lor_*", "phases.*", "*"])
def test_a_glob_that_reaches_a_width_on_the_table_keeps_it(glob):
    plan = _settled(rx.RefinementPlan(stages=[Stage("w", [glob])]), _table())
    assert plan.closing_window_tol == CLOSING_WINDOW_TOL


@pytest.mark.parametrize("glob", ["*", "phases.*", "phases.0.*", "phases.*.*_strain",
                                  "phases.*.magnetic_lor_*"])
def test_a_glob_text_that_could_reach_a_width_frees_none_on_a_nuclear_table(glob):
    """Yue's ruling (#1854, 2026-12-07): the table decides, never the glob's
    text.  A nuclear phase carries no width row, so a catch-all reaches none and
    the fit keeps WP-2222's default.  (Before, ``*`` and ``phases.*`` gave the
    closing stage to every nuclear fit whose plan held one.)"""
    table = _table(magnetic=False)
    plan = _settled(rx.RefinementPlan(stages=[Stage("all", [glob])]), table)
    assert plan.closing_window_tol is None
    assert plan.closing_stage() is None


def test_a_width_the_pattern_cannot_draw_is_not_reached():
    """On an X-ray source the magnetic component is never drawn, so the table
    force-fixes both widths (WP-1073) and no glob frees them."""
    table = _table(source="xray")
    assert not any(p.endswith(("magnetic_lor_size", "magnetic_lor_strain"))
                   for p in table.would_free(["phases.*"]))
    plan = _settled(PLAN_PRESETS["magnetic_width"](), table)
    assert plan.closing_window_tol is None


def test_a_held_width_is_not_reached():
    table = _table()
    for path in ("phases.0.magnetic_lor_size", "phases.0.magnetic_lor_strain"):
        table.set_held([path], True)
    plan = _settled(PLAN_PRESETS["magnetic_width"](), table)
    assert plan.closing_window_tol is None


@pytest.mark.parametrize("name", ["mccusker_default", "mccusker_structural",
                                  "magnetic_structural", "profile_only"])
def test_a_shipped_plan_that_frees_no_width_keeps_the_wp2222_default(name):
    plan = _settled(PLAN_PRESETS[name](), _table())
    assert plan.closing_window_tol is None
    assert plan.closing_stage() is None


def test_an_explicit_value_is_never_settled():
    table = _table()
    off = _one_stage(closing_window_tol=None)
    assert _settled(off, table) is off and off.closing_stage() is None
    assert replace(PLAN_PRESETS["magnetic_width"](),
                   closing_window_tol=None).closing_stage() is None
    asked = rx.RefinementPlan(stages=[Stage("s", ["phases.*.scale"])],
                              closing_window_tol=2e-3)
    assert _settled(asked, _table(magnetic=False)).closing_window_tol == 2e-3


def test_an_unset_value_survives_a_copy_and_a_stage_added_in_place():
    """A copy (``replace``, a series' ladder) keeps ``"auto"``, not a number
    frozen before any table existed; and a stage appended in place
    (``examples/nac_11bm.py``) counts when the fit settles it."""
    plan = PLAN_PRESETS["mccusker_default"]()
    copy = replace(plan, correlation_guard=0.9)
    assert copy.closing_window_tol == "auto" and copy._settled_closing_tol is None
    plan.stages.append(Stage("magnetic_width", ["phases.*.magnetic_lor_size"]))
    for each in (plan, copy, replace(plan, correlation_guard=0.8)):
        assert _settled(each, _table()).closing_window_tol in (None, CLOSING_WINDOW_TOL)
    assert _settled(plan, _table()).closing_window_tol == CLOSING_WINDOW_TOL
    assert _settled(replace(plan, correlation_guard=0.8), _table()
                    ).closing_window_tol == CLOSING_WINDOW_TOL


def test_the_mirror_carries_auto_and_records_the_settled_number():
    """Both mirrors spell the unset value ``"auto"`` (#1854), so a document
    that omits it, or says ``auto``, settles from the table as code does; a
    fit records the number, and that record is a plan of its own."""
    table = _table()
    plan = PLAN_PRESETS["magnetic_width"]()
    preset = PlanSpec.from_plan(plan)
    assert preset.closing_window_tol == "auto"                     # nothing settled yet
    assert preset.to_plan() == plan and preset.preset_name() == "magnetic_width"
    assert PlanSpec.model_validate_json(preset.model_dump_json()) == preset
    settled = _settled(plan, table)
    spec = PlanSpec.from_plan(settled)
    assert spec.closing_window_tol == CLOSING_WINDOW_TOL
    assert PlanSpec.model_validate_json(spec.model_dump_json()) == spec
    assert spec.to_plan() == settled
    # matched by equality alone: the record names no preset (#1854)
    assert spec.preset_name() is None
    # a document that omits the field, or JSON with no key, reads "auto" and
    # settles as the code route does
    omitted = PlanSpec(stages=spec.stages)
    no_key = PlanSpec.model_validate({"stages": [s.model_dump() for s in spec.stages]})
    for doc in (omitted, no_key):
        assert doc.closing_window_tol == "auto"
        assert _settled(doc.to_plan(), table).closing_window_tol == CLOSING_WINDOW_TOL
    # the negative arm: an explicit null still declines it
    off = PlanSpec(stages=spec.stages, closing_window_tol=None)
    assert PlanSpec.model_validate_json(off.model_dump_json()).closing_window_tol is None
    assert _settled(off.to_plan(), table).closing_stage() is None
    assert PlanSpec.model_json_schema()["properties"]["closing_window_tol"]["default"] == "auto"


def test_a_nuclear_fit_with_a_catch_all_stage_runs_no_closing_stage():
    """End to end: the fit settles the field from its own table, so a nuclear
    fit with ``phases.*`` in a stage takes no closing stage, and records None."""
    from tests.test_schemas import make_lab6

    structure = make_lab6()
    structure.phases[0].scale.value = 1.0
    ins = rx.Instrument.constant_wavelength_neutron(LAMBDA_CW)
    ins.profile.u.value, ins.profile.w.value = 0.05, 0.03
    tt = np.arange(10.0, 120.0, 0.05)
    blank = rx.PatternData(two_theta=tt.tolist(), intensity=np.zeros_like(tt).tolist())
    y = np.asarray(rx.Refinement(structure.model_copy(deep=True),
                                 ins.model_copy(deep=True)).predict(blank))
    y = y / y.max() * 2.0e4 + 200.0
    data = rx.PatternData(two_theta=tt.tolist(), intensity=y.tolist(),
                          sigma=np.sqrt(y).tolist())
    ref = rx.Refinement(structure.model_copy(deep=True), ins.model_copy(deep=True),
                        history=False)
    res = ref.fit(data, plan=rx.RefinementPlan(stages=[Stage("all", ["phases.*.scale"]),
                                                       Stage("catch", ["phases.*"])]))
    assert res.stages[-1].name != CLOSING_STAGE_NAME
    assert ref._last_plan.closing_window_tol is None


# ======================================================== the answer (#1850)

@lru_cache(maxsize=1)
def _data_and_instrument():
    """#1850's repro: MnF₂ drawn at magnetic size 0.30° and 4.60 μ_B, seed 1343."""
    ph = _mnf2(size=SIZE)
    ph.scale.value = 0.02
    ins = rx.Instrument.constant_wavelength_neutron(LAMBDA_CW)
    ins.profile.u.value, ins.profile.w.value = 0.05, 0.03
    ins.background = rx.BackgroundChebyshev.with_terms(2)
    ins.background.coefficients[0].value = 20.0
    tt = np.arange(8.0, 140.0, 0.05)
    blank = rx.PatternData(two_theta=tt.tolist(), intensity=np.zeros_like(tt).tolist())
    y = np.asarray(rx.Refinement(rx.Structure(phases=[ph]),
                                 ins.model_copy(deep=True)).predict(blank))
    rng = np.random.default_rng(1343)
    data = rx.PatternData(two_theta=tt.tolist(), intensity=(
        y + rng.normal(0.0, np.sqrt(np.maximum(y, 1.0)))).tolist())
    return data, ins


def _fit(plan: rx.RefinementPlan):
    data, ins = _data_and_instrument()
    start = _mnf2()                     # every fit starts from width 0
    start.scale.value = 0.02
    res = rx.Refinement(rx.Structure(phases=[start]), ins.model_copy(deep=True),
                        history=False).fit(data, plan=plan)
    rows = {p.path: (p.value, p.stderr_uncorrected) for p in res.parameters}
    return res, rows


@lru_cache(maxsize=1)
def _reference():
    """The closing-stage answer: the preset with the closing stage asked for."""
    return _fit(replace(PLAN_PRESETS["magnetic_width"](),
                        closing_window_tol=CLOSING_WINDOW_TOL))[1]


def _worst(rows, ref):
    """Largest |Δ| over the larger of the two plain esds, background excluded."""
    worst = (0.0, None)
    for path, (value, e1) in rows.items():
        if path.startswith("instrument.background.") or path not in ref:
            continue
        v0, e0 = ref[path]
        esds = [e for e in (e0, e1) if e is not None and np.isfinite(e) and e > 0.0]
        if esds:
            worst = max(worst, (abs(value - v0) / max(esds), path), key=lambda t: t[0])
    return worst


@pytest.mark.parametrize("build", [
    pytest.param(lambda: PLAN_PRESETS["magnetic_width"](), id="preset"),
    pytest.param(_one_stage, id="one-stage")])
def test_the_answer_does_not_depend_on_how_the_plan_was_staged(build):
    res, rows = _fit(build())
    assert res.stages[-1].name == CLOSING_STAGE_NAME
    assert res.stages[-1].window_area_tol == CLOSING_WINDOW_TOL
    worst, path = _worst(rows, _reference())
    assert worst <= ESD_BAR, f"{worst:.3f} plain esd on {path} (bar {ESD_BAR})"


def test_the_bar_fails_without_the_closing_stage():
    """The control: the same one-stage plan with the closing stage declined
    lands outside the bar, so the comparison above can fail.  The margin is
    2.5 (0.249 plain esd against the 0.1 bar), measured on macOS arm64 only;
    both are converged fits, so the figure is a comparison, not a pin."""
    res, rows = _fit(_one_stage(closing_window_tol=None))
    assert res.stages[-1].name != CLOSING_STAGE_NAME
    worst, path = _worst(rows, _reference())
    assert worst > ESD_BAR, f"{worst:.3f} plain esd on {path}: the control did not fail"
