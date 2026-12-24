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


@pytest.mark.parametrize("mode", ["rietveld", "lebail", "pawley"])
def test_bragg_brentano_frees_the_displacement_and_holds_the_zero(mode):
    """The default name under every mode it runs as, the Le Bail and Pawley
    substitutions included (issue #1233's two structure-free presets).  Yue's
    ruling of 2026-11-16: the displacement in place of the zero, never both."""
    plan = resolve_plan("mccusker_default", mode, "bragg_brentano")
    stage = next(s for s in plan.stages if _DISPLACEMENT in s.turn_on)
    assert stage.name == "displacement"
    assert _ZERO not in _turn_on(plan)
    # the ruling's fence: a calibrated instrument's Kα2 ratio and axial terms
    # stay where the caller put them, so this is not lab_bragg_brentano
    globs = _turn_on(plan)
    assert not any("lines" in g or "axial" in g for g in globs), globs


@pytest.mark.parametrize("geometry", [None, "unstated", "debye_scherrer",
                                      "flat_plate_transmission"])
@pytest.mark.parametrize("mode", ["rietveld", "lebail", "pawley"])
def test_every_other_geometry_runs_the_name_as_it_stands(geometry, mode):
    """B7: with no Bragg-Brentano geometry declared, nothing geometry-specific
    is freed, so the plan is the preset's own, stage for stage."""
    plain = resolve_plan("mccusker_default", mode)
    assert resolve_plan("mccusker_default", mode, geometry) == plain
    assert _DISPLACEMENT not in _turn_on(plain)
    assert _ZERO in _turn_on(plain)


@pytest.mark.parametrize("mode", ["rietveld", "lebail", "pawley"])
def test_a_stored_bragg_brentano_default_is_still_named_by_its_preset(mode):
    """The GUI menu and the ``.rxt`` ``plan`` line read the name back off the
    stored spec, which on Bragg-Brentano carries the displacement the bare
    preset lacks: given the project's mode and geometry it is still found."""
    spec = rx.PlanSpec.from_plan(
        resolve_plan("mccusker_default", mode, "bragg_brentano"))
    assert spec.preset_name(mode, "bragg_brentano") == "mccusker_default"


@pytest.mark.parametrize("mode", ["rietveld", "lebail", "pawley"])
def test_a_stored_zero_only_expansion_is_no_longer_named_by_the_resolved_preset(mode):
    """A Bragg-Brentano project created before WP-2015 stored the bare
    expansion of the default name, which frees the zero.  A fresh pick of the
    name now runs the displacement instead, so the stored plan must not wear
    the name: given the geometry it reads as anything else (``None`` under
    Rietveld, ``profile_only``, which has no swap, under the structure-free
    modes)."""
    bare = rx.PlanSpec.from_plan(resolve_plan("mccusker_default", mode))
    assert bare.preset_name(mode, "bragg_brentano") != "mccusker_default"
    # with no geometry claimed, the bare preset is the plain match as before
    assert bare.preset_name(mode) is not None


class _Resolved(Exception):
    """Raised by the spy once the joint fit has resolved its plan."""

    def __init__(self, geometry, plan):
        super().__init__(geometry)
        self.geometry, self.plan = geometry, plan


def _joint_plan_resolved(monkeypatch, instruments):
    """The geometry ``JointRefinement.fit`` hands ``resolve_plan``, and the
    plan that came back, read without running the fit."""
    import rietx.joint as joint

    real = joint.resolve_plan

    def spy(plan, mode, geometry=None):
        raise _Resolved(geometry, real(plan, mode, geometry))

    monkeypatch.setattr(joint, "resolve_plan", spy)
    structure, _, data = _truth(lo=20.0, hi=60.0, step=0.1, axial=0.0)
    ref = rx.JointRefinement(structure, instruments)
    with pytest.raises(_Resolved) as caught:
        ref.fit([data, data], plan="mccusker_default")
    return caught.value


def test_a_joint_fit_of_bragg_brentano_patterns_frees_displacement_not_zero(
        monkeypatch):
    """Every pattern states Bragg-Brentano, so the pair shares a geometry and
    the default name swaps as a single fit's does."""
    seen = _joint_plan_resolved(
        monkeypatch, [Instrument.bragg_brentano(), Instrument.bragg_brentano()])
    assert seen.geometry == "bragg_brentano"
    on = _turn_on(seen.plan)
    assert _DISPLACEMENT in on and _ZERO not in on


def test_a_joint_fit_of_mixed_geometries_runs_the_name_unchanged(monkeypatch):
    """A Bragg-Brentano pattern beside a capillary one shares no geometry, so
    no claim is made and the name runs stage for stage as the bare preset."""
    seen = _joint_plan_resolved(
        monkeypatch,
        [Instrument.bragg_brentano(), Instrument.debye_scherrer(1.5406)])
    assert seen.geometry is None
    assert seen.plan == resolve_plan("mccusker_default", "rietveld")
    on = _turn_on(seen.plan)
    assert _ZERO in on and _DISPLACEMENT not in on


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
