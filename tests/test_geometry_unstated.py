"""WP-2015: the declared geometry picks the plan, and a geometry can be unstated.

Four claims, each asked where it is decided.  A hand-built geometry is
``unstated`` and a stored one without the key is still the capillary it was
written as (the schema).  The default plan frees the specimen displacement
with the zero on a Bragg-Brentano instrument and nothing geometry-specific
anywhere else (``resolve_plan``).  A fit on an unstated geometry says so
(``GEOMETRY_UNSTATED``).  And the result lists the instrument facts the fit
held at the package's own value (``RefinementResult.instrument_at_defaults``).
"""

from __future__ import annotations

import json
import pathlib

import numpy as np
import pytest

import rietx as rx
from rietx.schemas.common import STORED_DOCUMENT
from rietx.schemas.instrument import (
    BRAGG_BRENTANO_RADIUS_MM,
    DEBYE_SCHERRER_POLARIZATION,
    EmissionLine,
    Geometry,
    Instrument,
    Source,
)
from rietx.strategy.staged import PLAN_PRESETS, resolve_plan
from tests.test_fitreport_layers import _truth

_OUT = pathlib.Path(__file__).parent / "output"
_DISPLACEMENT = "instrument.geometry.sample_displacement"
_ZERO = "instrument.zero_shift"


#: The general presets: each frees one peak offset, and the geometry picks it.
#: All but the first were built ahead of Yue's answer on issue #1409 item 8.
_GENERAL = ["mccusker_default", "mccusker_structural", "magnetic_structural",
            "profile_only", "pawley_default"]


def _hand_built() -> Instrument:
    return Instrument(source=Source(lines=[EmissionLine(wavelength=1.5405929)]))


# ------------------------------------------------------------------ the schema
def test_a_hand_built_geometry_is_unstated_and_every_preset_states_one():
    assert Geometry().kind == "unstated"
    assert _hand_built().geometry.kind == "unstated"
    assert Instrument.bragg_brentano().geometry.kind == "bragg_brentano"
    assert Instrument.debye_scherrer(1.0).geometry.kind == "debye_scherrer"
    assert (Instrument.flat_plate_transmission().geometry.kind
            == "flat_plate_transmission")


@pytest.mark.parametrize("field", ["mu_t", "thickness_mm"])
def test_a_flat_specimen_quantity_needs_a_flat_geometry(field):
    """Reflection and transmission apply different factors, so an unstated
    geometry cannot say which one a declared µt means."""
    with pytest.raises(ValueError, match="geometry is unstated"):
        Geometry(**{field: 0.3})


def test_a_stored_document_without_the_key_reads_as_the_capillary_it_was():
    """Every writer writes ``kind``, so only a hand-written file omits it,
    and when it was written an omission meant ``debye_scherrer``."""
    stored = _hand_built().model_dump(mode="json")
    del stored["geometry"]["kind"]
    assert (Instrument.model_validate(stored, context=STORED_DOCUMENT)
            .geometry.kind == "debye_scherrer")
    del stored["geometry"]
    assert (Instrument.model_validate(stored, context=STORED_DOCUMENT)
            .geometry.kind == "debye_scherrer")
    # a caller's own dict is a construction, so it is unstated
    assert Instrument.model_validate(stored).geometry.kind == "unstated"


def test_an_instrument_profile_written_without_a_kind_opens_as_a_capillary(tmp_path):
    """A profile file of the kind a pre-WP-2015 hand or another tool wrote:
    the instrument with no ``kind`` key, read by the stored-document reader."""
    from rietx.io.instrument_profile import load_instrument_profile, save_instrument_profile

    path = tmp_path / "old_profile.json"
    save_instrument_profile(Instrument.debye_scherrer(0.4139), path)
    document = json.loads(path.read_text(encoding="utf-8"))
    holder = document.get("instrument", document)
    holder["geometry"].pop("kind")
    path.write_text(json.dumps(document), encoding="utf-8")
    assert load_instrument_profile(path).geometry.kind == "debye_scherrer"


# ------------------------------------------------------------------ the plan
def _turn_on(plan) -> set[str]:
    return {glob for stage in plan.stages for glob in stage.turn_on}


@pytest.mark.parametrize("name", _GENERAL)
@pytest.mark.parametrize("mode", ["rietveld", "lebail", "pawley"])
def test_bragg_brentano_frees_the_displacement_and_holds_the_zero(mode, name):
    """The general presets under every mode, the Le Bail and Pawley
    substitutions of the default name included (issue #1233's two
    structure-free presets).  Yue's ruling of 2026-11-16 on the default name:
    the displacement in place of the zero, never both.  Only that stage
    differs from the plan on any other geometry."""
    plan = resolve_plan(name, mode, "bragg_brentano")
    bare = resolve_plan(name, mode)
    assert [(was.name, now.name) for was, now
            in zip(bare.stages, plan.stages, strict=True) if was != now] == [
        ("zero", "displacement")]
    stage = next(s for s in plan.stages if _DISPLACEMENT in s.turn_on)
    assert stage.name == "displacement"
    assert _ZERO not in _turn_on(plan)
    # the ruling's fence: a calibrated instrument's Kα2 ratio and axial terms
    # stay where the caller put them, so this is not lab_bragg_brentano
    globs = _turn_on(plan)
    assert not any("lines" in g or "axial" in g for g in globs), globs


@pytest.mark.parametrize("geometry", [None, "unstated", "debye_scherrer",
                                      "flat_plate_transmission"])
@pytest.mark.parametrize("name", _GENERAL)
@pytest.mark.parametrize("mode", ["rietveld", "lebail", "pawley"])
def test_every_other_geometry_runs_the_name_as_it_stands(geometry, mode, name):
    """B7: with no Bragg-Brentano geometry declared, nothing geometry-specific
    is freed, so the plan is the preset's own, stage for stage."""
    plain = resolve_plan(name, mode)
    assert resolve_plan(name, mode, geometry) == plain
    assert _DISPLACEMENT not in _turn_on(plain)
    assert _ZERO in _turn_on(plain)


@pytest.mark.parametrize("plan", ["lab_bragg_brentano", "instrument_calibrate"])
def test_a_preset_for_an_offset_pinned_elsewhere_still_frees_both(plan):
    """A certified cell, or an offset pinned outside the fit, separates the pair."""
    built = resolve_plan(plan, "rietveld", "bragg_brentano")
    assert {_DISPLACEMENT, _ZERO} <= _turn_on(built)


@pytest.mark.parametrize("first, then", [
    ("mccusker_default", "mccusker_structural"),
    ("mccusker_structural", "profile_only"),
])
def test_one_general_preset_added_to_another_never_frees_both(first, then):
    """``use_preset`` adds rows, so two names that disagree set both offsets."""
    structure, _, _ = _truth(lo=20.0, hi=60.0, step=0.1, axial=0.0)
    ref = rx.Refinement(structure, Instrument.bragg_brentano())
    ref.use_preset(first)
    ref.use_preset(then)
    on = {p.path for p in ref.parameters() if p.vary}
    assert _DISPLACEMENT in on and _ZERO not in on


@pytest.mark.parametrize("geometry", ["bragg_brentano", "debye_scherrer"])
@pytest.mark.parametrize("name, mode", [
    ("mccusker_default", "rietveld"), ("mccusker_structural", "rietveld"),
    ("profile_only", "rietveld"), ("profile_only", "lebail"),
    ("pawley_default", "pawley")])
def test_a_stored_preset_is_still_named_by_its_preset(name, mode, geometry):
    """The GUI menu and the ``.rxt`` ``plan`` line read the name back off the
    stored spec, which on Bragg-Brentano carries the displacement the bare
    preset lacks: given the project's mode and geometry it is still found."""
    spec = rx.PlanSpec.from_plan(resolve_plan(name, mode, geometry))
    assert spec.preset_name(mode, geometry) == name
    # the default name runs as another preset's plan under the structure-free
    # modes, so one spec has two names and wears the preset it is
    twin = rx.PlanSpec.from_plan(resolve_plan("mccusker_default", mode, geometry))
    if mode != "rietveld":
        assert twin == spec and twin.preset_name(mode, geometry) == name


@pytest.mark.parametrize("mode", ["rietveld", "lebail", "pawley"])
def test_a_stored_zero_only_expansion_is_no_longer_named_by_the_resolved_preset(mode):
    """A Bragg-Brentano project created before WP-2015 stored the bare
    expansion of the default name, which frees the zero.  A fresh pick of the
    name now runs the displacement instead, so the stored plan must not wear
    the name: given the geometry it reads as an edited plan."""
    bare = rx.PlanSpec.from_plan(resolve_plan("mccusker_default", mode))
    assert bare.preset_name(mode, "bragg_brentano") is None
    # with no geometry claimed, the bare preset is the plain match as before
    assert bare.preset_name(mode) is not None


def _joint_plan(kinds, plan="mccusker_default", mode="rietveld", **kw):
    """The plan a joint fit of these instruments runs ``plan`` as, and the
    rows it frees, read off the table without fitting."""
    from rietx.joint import _resolve_joint_plan

    made = {"bb": Instrument.bragg_brentano,
            "capillary": lambda: Instrument.debye_scherrer(1.5406),
            "plate": Instrument.flat_plate_transmission,
            "unstated": _hand_built}
    structure, _, _ = _truth(lo=20.0, hi=60.0, step=0.1, axial=0.0)
    ref = rx.JointRefinement(structure, [made[k]() for k in kinds], **kw)
    built = _resolve_joint_plan(plan, mode, ref.mtable)
    freed = ref.mtable.would_free([g for st in built.stages for g in st.turn_on])
    return built, {p for p in freed if p.endswith((_DISPLACEMENT, _ZERO))}


@pytest.mark.parametrize("mode", ["rietveld", "lebail", "pawley"])
def test_a_joint_fit_of_one_geometry_runs_the_single_fits_plan(mode):
    """Where every pattern resolves the name alike there is nothing to route:
    the plan is the single fit's, stage for stage."""
    built, freed = _joint_plan(["bb", "bb"], mode=mode)
    assert built == resolve_plan("mccusker_default", mode, "bragg_brentano")
    assert freed == {f"pattern.0.{_DISPLACEMENT}", f"pattern.1.{_DISPLACEMENT}"}
    built, freed = _joint_plan(["capillary", "unstated"], mode=mode)
    assert built == resolve_plan("mccusker_default", mode)
    assert freed == {f"pattern.0.{_ZERO}", f"pattern.1.{_ZERO}"}


@pytest.mark.parametrize("mode", ["rietveld", "lebail", "pawley"])
@pytest.mark.parametrize("other", ["capillary", "plate", "unstated"])
def test_a_mixed_joint_fit_routes_the_correction_by_each_patterns_geometry(
        other, mode):
    """WP-2369 (#1409 item 1): the Bragg-Brentano patterns free their
    displacement and hold their zero, and the other pattern the reverse.
    Nothing else of the plan moves."""
    built, freed = _joint_plan(["bb", other, "bb"], mode=mode)
    assert freed == {f"pattern.0.{_DISPLACEMENT}", f"pattern.1.{_ZERO}",
                     f"pattern.2.{_DISPLACEMENT}"}
    bare = resolve_plan("mccusker_default", mode)
    changed = [(was, now) for was, now in zip(bare.stages, built.stages, strict=True)
               if was != now]
    assert [(was.name, now.name) for was, now in changed] == [("zero", "zero_disp")]


@pytest.mark.parametrize("plan", ["lab_bragg_brentano", "sample_refine"])
def test_a_preset_with_no_swap_is_unchanged_in_a_mixed_joint_fit(plan):
    """Only the names the table lists swap, in a joint fit as in a single one."""
    built, _ = _joint_plan(["bb", "capillary"], plan=plan)
    assert built == resolve_plan(plan, "rietveld")


def test_the_structural_preset_routes_a_mixed_joint_fit_as_the_default_does():
    _, freed = _joint_plan(["bb", "capillary"], plan="mccusker_structural")
    assert freed == {f"pattern.0.{_DISPLACEMENT}", f"pattern.1.{_ZERO}"}


def test_a_joint_fit_runs_a_stored_plan_as_it_was_stored():
    """A ``PlanSpec`` read back from a file is the caller's statement, for a
    mixed pair as for a single fit."""
    spec = rx.PlanSpec.from_plan(PLAN_PRESETS["mccusker_default"]())
    built, freed = _joint_plan(["bb", "capillary"], plan=spec)
    assert built == spec.to_plan()
    assert freed == {f"pattern.0.{_ZERO}", f"pattern.1.{_ZERO}"}


@pytest.mark.parametrize("joined", ["shared", "tied"])
def test_a_zero_joined_across_geometries_leaves_the_displacement_held(joined):
    """The capillary's zero is the Bragg-Brentano pattern's too, so freeing
    the displacement beside it would free both, which the ruling excludes."""
    from rietx.joint import _claimed_geometries

    kinds = ["bb", "capillary"]
    if joined == "shared":
        built, freed = _joint_plan(kinds, declare=rx.Declaration(shared=[_ZERO]))
        assert built == resolve_plan("mccusker_default", "rietveld")
        assert freed == {_ZERO}
        # one geometry has nothing to disagree about, so it still swaps
        _, freed = _joint_plan(["bb", "bb"], declare=rx.Declaration(shared=[_ZERO]))
        assert freed == {f"pattern.0.{_DISPLACEMENT}", f"pattern.1.{_DISPLACEMENT}"}
        return
    structure, _, _ = _truth(lo=20.0, hi=60.0, step=0.1, axial=0.0)
    ref = rx.JointRefinement(structure, [Instrument.bragg_brentano(),
                                         Instrument.debye_scherrer(1.5406)])
    stated = ["bragg_brentano", "debye_scherrer"]
    assert _claimed_geometries(stated, ref.mtable) == stated
    ref.add_variable("zero", 0.0)
    ref.tie(_ZERO, "vars.zero")         # one variable drives both patterns' rows
    assert _claimed_geometries(stated, ref.mtable) == [None, None]
    ref.set_vary("vars.zero", False)    # a zero that stays put joins nothing
    assert _claimed_geometries(stated, ref.mtable) == stated


@pytest.mark.parametrize("case, freed", [
    ("a tie in the Bragg-Brentano pattern", [True, False, True]),
    ("a tie in the capillary pattern", [True, False, True]),
    ("a tie joining patterns 0 and 1", [False, False, True]),
    ("an equation driving every zero", [False, False, False]),
    ("a shared zero", [False, False, False]),
    ("a shared zero the caller holds", [True, False, True]),
])
def test_a_displacement_is_withheld_only_where_its_zero_moves_with_anothers(case, freed):
    """Per pattern: the zeros of patterns 0 and 2 (Bragg-Brentano) and 1
    (capillary) are asked which move together, not whether anything is tied."""
    from rietx.joint import _resolve_joint_plan

    declare = {
        "an equation driving every zero": rx.Declaration(parametric=[
            rx.ParametricEquation(name="z", target=_ZERO, basis="constant")]),
        "a shared zero": rx.Declaration(shared=[_ZERO]),
        "a shared zero the caller holds": rx.Declaration(shared=[_ZERO])}.get(case)
    structure, _, _ = _truth(lo=20.0, hi=60.0, step=0.1, axial=0.0)
    ref = rx.JointRefinement(structure, [
        Instrument.bragg_brentano(), Instrument.debye_scherrer(1.5406),
        Instrument.bragg_brentano()], declare=declare)
    ties = {"a tie in the Bragg-Brentano pattern": [0],
            "a tie in the capillary pattern": [1],
            "a tie joining patterns 0 and 1": [0, 1]}.get(case, [])
    if ties:
        ref.add_variable("zero", 0.0)
    for h in ties:
        ref.tie(f"pattern.{h}.{_ZERO}", "vars.zero")
    if case.endswith("holds"):
        ref.hold(_ZERO)
    plan = _resolve_joint_plan("mccusker_default", "rietveld", ref.mtable)
    moved = {p for s in plan.stages for p in ref.mtable.would_free(s.turn_on)}
    assert [f"pattern.{h}.{_DISPLACEMENT}" in moved for h in range(3)] == freed


def test_a_known_shared_zero_held_by_the_caller_leaves_the_displacement_to_refine():
    """The preset, run by name, lands the planted displacement."""
    from rietx.viz.plots import plot_result

    structure, instruments, _ = _joint_pair(("doublet", "capillary"))
    for ins in instruments:
        ins.zero_shift.value = 0.02
    instruments[0].geometry.sample_displacement.value = 0.10
    grid = np.arange(20.0, 120.0, 0.04)
    patterns = [rx.PatternData(
        two_theta=grid.tolist(),
        intensity=np.asarray(rx.Refinement(structure, i).predict(grid)).tolist())
        for i in instruments]
    instruments[0].geometry.sample_displacement.value = 0.0
    ref = rx.JointRefinement(structure, instruments, declare=rx.Declaration(shared=[_ZERO]))
    ref.hold(_ZERO)
    result = ref.fit(patterns, plan="mccusker_default")
    _OUT.mkdir(exist_ok=True)
    for h in range(2):
        plot_result(result.for_pattern(h),
                    path=str(_OUT / f"wp2369_shared_zero_fixed_h{h}.png"))
    rows = {p.path: p.value for p in result.parameters}
    # noiseless data from the model fitted, as in the routed fit below
    assert rows[f"pattern.0.{_DISPLACEMENT}"] == pytest.approx(0.10, abs=1e-4)
    assert _ZERO not in rows


def test_a_mixed_joint_fits_preset_flags_and_report_read_the_same_routing():
    """``use_preset`` sets what the named plan frees, and the fit lands the
    planted displacement and zero, each in its own pattern."""
    from rietx.viz.plots import plot_result

    structure, instruments, _ = _joint_pair(("doublet", "capillary"))
    instruments[0].geometry.sample_displacement.value = 0.10
    instruments[1].zero_shift.value = 0.02
    grid = np.arange(20.0, 120.0, 0.04)
    patterns = [rx.PatternData(
        two_theta=grid.tolist(),
        intensity=np.asarray(rx.Refinement(structure, i).predict(grid)).tolist())
        for i in instruments]
    truth = structure.phases[0].cell.a.value
    instruments[0].geometry.sample_displacement.value = 0.0
    instruments[1].zero_shift.value = 0.0

    def build():
        return rx.JointRefinement(structure.model_copy(deep=True),
                                  [i.model_copy(deep=True) for i in instruments])

    flagged = build().use_preset("mccusker_default")
    ref = build()
    result = ref.fit(patterns, plan="mccusker_default")
    _OUT.mkdir(exist_ok=True)
    for h in range(2):
        plot_result(result.for_pattern(h),
                    path=str(_OUT / f"wp2369_mixed_joint_h{h}.png"))
    rows = {p.path: p.value for p in result.parameters}
    displacement, zero = f"pattern.0.{_DISPLACEMENT}", f"pattern.1.{_ZERO}"
    for name in (displacement, zero):
        assert name in flagged and name in rows
    for name in (f"pattern.0.{_ZERO}", f"pattern.1.{_DISPLACEMENT}"):
        assert name not in flagged and name not in rows
    # noiseless data from the model fitted: the planted values come back to
    # the solver's own stop
    assert rows[displacement] == pytest.approx(0.10, abs=1e-4)
    assert rows[zero] == pytest.approx(0.02, abs=1e-5)
    assert rows["phases.0.cell.a"] == pytest.approx(truth, rel=1e-6)
    assert "STAGE_PATH_UNKNOWN" not in {d.code for d in result.diagnostics}
    # each pattern's report resolves the name on that pattern's geometry
    for h in range(2):
        ref.report(h, plan="mccusker_default")


def test_a_pattern_with_no_zero_row_is_not_written_into_the_routed_stage(monkeypatch):
    """A row a pattern lacks (a time-of-flight bank has no zero in degrees)
    would come back as ``STAGE_PATH_UNKNOWN`` if the routing named it."""
    from rietx.params.multi import MultiParameterTable

    real = MultiParameterTable._names
    monkeypatch.setattr(MultiParameterTable, "_names", lambda self, h: {
        n for n in real(self, h) if h == 0 or not n.endswith(_ZERO)})
    built, _ = _joint_plan(["bb", "capillary"])
    on = _turn_on(built)
    assert f"pattern.0.{_DISPLACEMENT}" in on
    assert not any(g.endswith(_ZERO) for g in on)


def test_a_plan_object_is_run_as_given():
    """Only a name is resolved: a caller's plan object, the preset's included,
    is the caller's statement and gains nothing."""
    plan = PLAN_PRESETS["mccusker_default"]()
    assert resolve_plan(plan, "rietveld", "bragg_brentano") is plan


# ------------------------------------------------------------------ a fit
@pytest.fixture(scope="module")
def lab():
    return _truth(lo=20.0, hi=100.0, step=0.04, axial=0.0)


def _fit(structure, ins, data, stem, plan="mccusker_default"):
    from rietx.viz.plots import plot_result

    ref = rx.Refinement(structure, ins)
    result = ref.fit(data, plan=plan)
    _OUT.mkdir(exist_ok=True)
    plot_result(result, path=str(_OUT / f"wp2015_{stem}.png"))
    return result


def _codes(result) -> set[str]:
    return {d.code for d in result.diagnostics}


def test_a_bragg_brentano_fit_frees_the_displacement_and_lists_what_it_assumed(lab):
    structure, ins, data = lab
    result = _fit(structure, ins.model_copy(deep=True), data, "bb")
    assert any(_DISPLACEMENT in s.freed for s in result.stages
               if s.name == "displacement")
    assert not any(_ZERO in s.freed for s in result.stages)
    assert "GEOMETRY_UNSTATED" not in _codes(result)
    # the lab preset's Kα2 ratio, held by this plan, is the package's 0.5;
    # the polarisation is the monochromator's and so is not listed; the radius
    # is what the freed displacement's millimetres rest on
    assert result.instrument_at_defaults == {
        "instrument.source.lines.1.weight": 0.5,
        "instrument.geometry.goniometer_radius_mm": BRAGG_BRENTANO_RADIUS_MM}


@pytest.mark.parametrize("name, mode", [
    ("mccusker_structural", "rietveld"), ("profile_only", "lebail"),
    ("pawley_default", "pawley")])
def test_on_a_loaded_calibration_the_planted_displacement_comes_back(
        lab, tmp_path, name, mode):
    """A calibration loads with its zero held, so a preset that frees only the
    zero refines no offset at all and puts it in the cell.  Noiseless data
    from the model fitted, with a 0.10 mm displacement; the same plan freeing
    the zero is the control."""
    from rietx.viz.plots import plot_result

    structure, ins, _ = lab
    save = tmp_path / "calibration.json"
    rx.save_instrument_profile(ins, save)
    shifted = ins.model_copy(deep=True)
    shifted.geometry.sample_displacement.value = 0.10
    grid = np.arange(20.0, 100.0, 0.04)
    data = rx.PatternData(two_theta=grid.tolist(), intensity=np.asarray(
        rx.Refinement(structure, shifted).predict(grid)).tolist())
    truth = structure.phases[0].cell.a.value

    def fit(plan):
        ref = rx.Refinement(structure.model_copy(deep=True),
                            rx.load_instrument_profile(save))
        return ref.fit(data, plan=plan, mode=mode)

    result = fit(name)
    _OUT.mkdir(exist_ok=True)
    plot_result(result, path=str(_OUT / f"wp2369_calibrated_{name}.png"))
    a = result.parameter("phases.0.cell.a").value
    assert result.parameter(_DISPLACEMENT).value == pytest.approx(0.10, abs=1e-3)
    assert abs(a / truth - 1) * 1e6 < 1.0
    bare = fit(resolve_plan(name, mode)).parameter("phases.0.cell.a").value
    assert abs(bare / truth - 1) * 1e6 > 100.0


@pytest.mark.parametrize("radius, start, vary, listed", [
    (None, 0.0, False, False),      # no displacement: nothing rests on it
    (None, 0.0, True, True),
    (None, 0.05, False, True),      # held off zero, by the caller
    (150.0, 0.05, True, False),     # the caller's own radius
])
def test_the_radius_is_listed_where_a_displacement_rests_on_it(
        radius, start, vary, listed):
    from types import SimpleNamespace

    from rietx.refine import _instrument_at_defaults
    from tests.test_schemas import make_lab6

    ins = Instrument.bragg_brentano(
        radiation="CuKa", **({} if radius is None else {"goniometer_radius_mm": radius}))
    ins.geometry.sample_displacement.value = start
    ins.geometry.sample_displacement.vary = vary
    table = rx.Refinement(make_lab6(), ins)._working_table()
    assert (_DISPLACEMENT in table.moving_paths) is vary
    model = SimpleNamespace(geometry_kind="bragg_brentano",
                            radius_mm=ins.geometry.goniometer_radius_mm)
    path = "instrument.geometry.goniometer_radius_mm"
    assert _instrument_at_defaults(model, table).get(path) == (
        BRAGG_BRENTANO_RADIUS_MM if listed else None)


def test_an_unstated_fit_frees_nothing_geometric_and_says_so(lab):
    structure, ins, data = lab
    unstated = Instrument(source=ins.source.model_copy(deep=True),
                          profile=ins.profile.model_copy(deep=True),
                          background=ins.background.model_copy(deep=True))
    result = _fit(structure, unstated, data, "unstated")
    assert not any(_DISPLACEMENT in s.freed for s in result.stages)
    finding = next(d for d in result.diagnostics if d.code == "GEOMETRY_UNSTATED")
    assert finding.level == "warning"
    assert finding.where == ["instrument.geometry.kind",
                             "instrument.geometry.sample_displacement"]
    # a warning for the readers it names: whoever quotes a cell or a phase
    from rietx.schemas.results import level_under
    assert {level_under(finding, p) for p in ("cell", "phase_id")} == {"warning"}
    assert result.instrument_at_defaults["instrument.geometry.kind"] == "unstated"


def test_a_weight_moved_through_a_tie_is_measured_and_never_listed():
    """A Kα2 weight tied to a free variable is no column of θ, so
    ``free_paths`` misses it; ``moving_paths`` is what can move (#1405's
    review).  Asked before any fit, while the tied weight still reads 0.5."""
    from types import SimpleNamespace

    from rietx.refine import _instrument_at_defaults
    from tests.test_schemas import make_lab6

    weight = "instrument.source.lines.1.weight"
    ref = rx.Refinement(make_lab6(), Instrument.bragg_brentano(radiation="CuKa"))
    ref.add_variable("k2", 0.5, vary=True)
    ref.tie(weight, "vars.k2")
    table = ref._working_table()
    assert weight not in table.free_paths and weight in table.moving_paths
    model = SimpleNamespace(geometry_kind="bragg_brentano", radius_mm=None)
    assert weight not in _instrument_at_defaults(model, table)


def test_a_refined_fact_is_measured_and_never_listed():
    """The capillary preset's 0.99 is listed while held and gone once a stage
    frees it: the record reads the table's held entries, not the instrument."""
    structure, ins, data = _truth(lo=20.0, hi=60.0, step=0.04, axial=0.0)
    cap = Instrument.debye_scherrer(1.5405929)
    cap.profile = ins.profile.model_copy(deep=True)
    cap.background = ins.background.model_copy(deep=True)
    grid = np.asarray(data.two_theta)
    y = np.asarray(rx.Refinement(structure, cap).predict(grid))
    synthetic = rx.PatternData(two_theta=grid.tolist(), intensity=y.tolist())
    plan = rx.RefinementPlan(stages=[rx.Stage("scale", ["phases.*.scale"])])
    held = _fit(structure, cap.model_copy(deep=True), synthetic, "cap_held", plan)
    assert held.instrument_at_defaults == {
        "instrument.polarization": DEBYE_SCHERRER_POLARIZATION}
    freed = _fit(structure, cap.model_copy(deep=True), synthetic, "cap_freed",
                 rx.RefinementPlan(stages=[rx.Stage(
                     "scale_k", ["phases.*.scale", "instrument.polarization"])]))
    assert freed.instrument_at_defaults == {}


def _joint_pair(kinds: tuple[str, str]):
    """A structure and two noiseless patterns on its own model, one per
    instrument: ``"capillary"`` (K = 0.99), ``"unstated"`` (K = 0.5) or
    ``"doublet"`` (a Bragg-Brentano Kα1/Kα2 source, ratio 0.5)."""
    structure, ins, data = _truth(lo=20.0, hi=60.0, step=0.04, axial=0.0)
    grid = np.asarray(data.two_theta)
    instruments, patterns = [], []
    for kind in kinds:
        made = {"capillary": lambda: Instrument.debye_scherrer(1.5405929),
                "doublet": Instrument.bragg_brentano,
                "unstated": _hand_built}[kind]()
        made.profile = ins.profile.model_copy(deep=True)
        made.background = ins.background.model_copy(deep=True)
        y = np.asarray(rx.Refinement(structure, made).predict(grid))
        instruments.append(made)
        patterns.append(rx.PatternData(two_theta=grid.tolist(),
                                       intensity=y.tolist()))
    return structure, instruments, patterns


def test_a_joint_fit_lists_each_patterns_held_defaults_under_its_own_scope():
    """WP-2369 (#1409 item 6): a joint fit lists what each pattern held at a
    package default, a pattern's own value keyed ``pattern.<h>.`` as its
    rows are, and ``for_pattern`` hands each pattern its own unscoped.

    Pattern 0's polarisation is freed, so it is measured and not listed;
    pattern 1's is held at 0.5 on an unstated geometry, so both are."""
    from rietx.joint import JointRefinement
    from rietx.viz.plots import plot_result

    structure, instruments, patterns = _joint_pair(("capillary", "unstated"))
    plan = rx.RefinementPlan(stages=[rx.Stage(
        "scale_k", ["phases.*.scale", "pattern.0.instrument.polarization"])])
    result = JointRefinement(structure, instruments).fit(patterns, plan=plan)
    _OUT.mkdir(exist_ok=True)
    for h in range(2):
        plot_result(result.for_pattern(h), path=str(_OUT / f"wp2369_joint_h{h}.png"))
    assert any(p.path == "pattern.0.instrument.polarization"
               for p in result.parameters)
    assert result.instrument_at_defaults == {
        "pattern.1.instrument.geometry.kind": "unstated",
        "pattern.1.instrument.polarization": 0.5}
    assert result.for_pattern(0).instrument_at_defaults == {}
    assert result.for_pattern(1).instrument_at_defaults == {
        "instrument.geometry.kind": "unstated",
        "instrument.polarization": 0.5}


def test_a_shared_held_default_is_listed_once_and_bare():
    """A polarisation the caller declared shared is one value for the fit, so
    it is listed once under its bare path, as ``parameters`` names a shared
    row; each pattern's geometry stays its own."""
    from rietx.joint import JointRefinement
    from rietx.viz.plots import plot_result

    structure, instruments, patterns = _joint_pair(("unstated", "unstated"))
    plan = rx.RefinementPlan(stages=[rx.Stage("scale", ["phases.*.scale"])])
    result = JointRefinement(
        structure, instruments,
        declare=rx.Declaration(shared=["instrument.polarization"]),
    ).fit(patterns, plan=plan)
    _OUT.mkdir(exist_ok=True)
    for h in range(2):
        plot_result(result.for_pattern(h),
                    path=str(_OUT / f"wp2369_joint_shared_h{h}.png"))
    assert result.instrument_at_defaults == {
        "pattern.0.instrument.geometry.kind": "unstated",
        "instrument.polarization": 0.5,
        "pattern.1.instrument.geometry.kind": "unstated"}
    assert result.for_pattern(1).instrument_at_defaults == {
        "instrument.polarization": 0.5,
        "instrument.geometry.kind": "unstated"}


def test_a_shared_held_default_pattern_0_lacks_is_still_listed():
    """A Kα2 weight declared shared, where pattern 0 has one line, lives in
    pattern 1's table alone; it is listed once and bare all the same."""
    from rietx.joint import JointRefinement
    from rietx.viz.plots import plot_result

    structure, instruments, patterns = _joint_pair(("unstated", "doublet"))
    plan = rx.RefinementPlan(stages=[rx.Stage("scale", ["phases.*.scale"])])
    result = JointRefinement(
        structure, instruments,
        declare=rx.Declaration(shared=["instrument.source.lines.1.weight"]),
    ).fit(patterns, plan=plan)
    _OUT.mkdir(exist_ok=True)
    for h in range(2):
        plot_result(result.for_pattern(h),
                    path=str(_OUT / f"wp2369_joint_ka2_h{h}.png"))
    assert result.instrument_at_defaults["instrument.source.lines.1.weight"] == 0.5
    assert "pattern.1.instrument.source.lines.1.weight" not in (
        result.instrument_at_defaults)
    assert result.for_pattern(1).instrument_at_defaults[
        "instrument.source.lines.1.weight"] == 0.5


def test_the_cif_writes_an_unstated_geometry_as_unknown(lab, tmp_path):
    from rietx.io.exporters import write_refinement_cif

    structure, ins, data = lab
    unstated = Instrument(source=ins.source.model_copy(deep=True),
                          profile=ins.profile.model_copy(deep=True),
                          background=ins.background.model_copy(deep=True))
    ref = rx.Refinement(structure, unstated)
    result = ref.fit(data, plan=rx.RefinementPlan(stages=[
        rx.Stage("scale", ["phases.*.scale"])]))
    path = tmp_path / "unstated.cif"
    write_refinement_cif(result, ref.fitted_structure, ref.fitted_instrument, path)
    text = path.read_text(encoding="utf-8")
    line = next(ln for ln in text.splitlines() if ln.startswith("_pd_instr_geometry"))
    assert line.split()[-1] == "?"


# ------------------------------------------------- every reader of the name
def test_the_report_resolves_the_name_as_the_fit_did(lab, monkeypatch):
    """``Refinement.report(plan=name)`` feeds the strategy veto the stages that
    ran, the geometry's displacement included, not the bare preset's."""
    import rietx.report

    structure, ins, data = lab
    ref = rx.Refinement(structure, ins.model_copy(deep=True))
    ref.fit(data, plan=rx.RefinementPlan(stages=[
        rx.Stage("scale", ["phases.*.scale"])]))
    seen = {}
    monkeypatch.setattr(rietx.report, "build_report",
                        lambda result, *, plan, **kw: seen.setdefault("plan", plan))
    ref.report(plan="mccusker_default")
    assert _DISPLACEMENT in _turn_on(seen["plan"])


@pytest.mark.parametrize(("preset", "frees"), [("bragg_brentano", True),
                                               ("unstated", False)])
def test_a_project_stores_the_name_as_the_fit_would_run_it(tmp_path, preset, frees):
    """A project stores the expanded plan and runs it as an object, which no
    longer resolves, so the geometry is read when the name is stored."""
    from rietx.examples import examples_dir

    bb = Instrument.bragg_brentano(radiation="CuKa")
    ins = bb if preset == "bragg_brentano" else Instrument(source=bb.source)
    project = rx.Project.create(tmp_path / "p.rex", pattern=examples_dir() / "FAP.XRA",
                                instrument=ins, plan="mccusker_default")
    assert (_DISPLACEMENT in _turn_on(project.doc.plan.to_plan())) is frees
