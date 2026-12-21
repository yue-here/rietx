"""``fit`` with no plan refines the parameters set to refine, and only those (WP-2341).

The flags say which parameters move.  ``plan_from_flags`` says when.  The real
fits are on NAC (11-BM), whose unordered fit from the CIF cell lands at
Rwp 0.30-0.38 against 0.14, so it fails if the order is lost."""

import fnmatch
from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx.help import PARAMETER_HELP
from rietx.schemas.instrument import BackgroundChebyshev
from rietx.strategy.staged import (
    PARAMETER_FAMILY_ORDER,
    PLAN_PRESETS,
    ROUGHNESS_SEED,
    STRAIN_SEED_PPM,
    plan_from_flags,
)

DATA = Path(__file__).parent / "data"
LIMITS = (2.0, 24.0)
SCALE_BKG = ["phases.*.scale", "instrument.background.*"]
CELL = "phases.*.cell.*"
WIDTHS = "instrument.profile.*"
ZERO = "instrument.zero_shift"
BISO = "phases.*.atoms.*.biso"


@pytest.fixture(scope="module")
def nac():
    return rx.read_pattern(DATA / "11BM_NAC.fxye")


def _ref(cell_factor=1.0):
    structure = rx.Structure.from_cif(str(DATA / "cod_1000236.cif"))
    for edge in "abc":
        getattr(structure.phases[0].cell, edge).value *= cell_factor
    instrument = rx.Instrument.debye_scherrer(wavelength=0.4139090)
    instrument.profile.w.value = 2e-5
    instrument.profile.x.value = 2e-3
    instrument.background = BackgroundChebyshev.with_terms(6)
    return rx.Refinement(structure, instrument)


def _fit(ref, data, **kw):
    return ref.fit(data, two_theta_limits=LIMITS, **kw)


def _refined(result):
    return {p.path for p in result.parameters if p.vary}


def _matching(ref, globs):
    globs = [globs] if isinstance(globs, str) else globs
    return {r.path for r in ref.parameters() if r.tie is None and not r.locked
            and any(fnmatch.fnmatchcase(r.path, g) for g in globs)}


def _caf2():
    def at(v):
        return rx.Parameter(value=v)
    return rx.Phase(
        name="CaF2", space_group="F m -3 m", cell=rx.Cell.cubic(5.4631),
        scale=rx.Parameter(value=1e-6),
        atoms=[rx.Atom(label="Ca1", species="Ca", x=at(0), y=at(0), z=at(0), biso=at(0.6)),
               rx.Atom(label="F1", species="F", x=at(.25), y=at(.25), z=at(.25),
                       biso=at(0.8))])


# --- what refines ------------------------------------------------------------
def test_a_fit_refines_the_flagged_parameters_and_nothing_else(nac):
    ref = _ref()
    ref.set_vary([*SCALE_BKG, CELL], True)
    assert _refined(_fit(ref, nac)) == _matching(ref, [*SCALE_BKG, CELL])


def test_flags_add_up_from_fit_to_fit(nac):
    """The way GSAS-II, FullProf and TOPAS are driven: flag, fit, flag more, fit."""
    ref, on = _ref(), []
    for more in (SCALE_BKG, [CELL], [BISO]):
        on += more
        ref.set_vary(more, True)
        assert _refined(_fit(ref, nac)) == _matching(ref, on)


def test_a_flag_taken_back_stops_refining(nac):
    ref = _ref()
    ref.set_vary([*SCALE_BKG, CELL, WIDTHS], True)
    _fit(ref, nac)
    ref.set_vary(CELL, False)
    result = _fit(ref, nac)
    assert not _refined(result) & _matching(ref, CELL)
    ref.set_vary(WIDTHS, None)
    assert _refined(_fit(ref, nac)) == _matching(ref, SCALE_BKG)


def test_a_flag_written_on_the_model_counts(nac):
    ref = _ref()
    ref.structure.phases[0].scale.vary = True
    assert _refined(_fit(ref, nac)) == {"phases.0.scale"}


@pytest.mark.parametrize("factor", [1.0, 1.0005, 1.001])
def test_every_flag_at_once_reaches_the_answer_from_a_rough_cell(nac, factor):
    ref = _ref(factor)
    ref.set_vary([*SCALE_BKG, ZERO, CELL, WIDTHS, "phases.*.atoms.*.dof.*", BISO], True)
    result = _fit(ref, nac)
    a = next(p for p in result.parameters if p.path == "phases.0.cell.a")
    assert result.status == "converged"
    assert result.statistics.rwp < 0.14
    assert a.value == pytest.approx(10.251214, abs=a.stderr)


# --- presets -----------------------------------------------------------------
def test_a_preset_is_flags_and_lands_where_its_plan_does(nac):
    by_flag, by_plan = _ref(), _ref()
    changed = by_flag.use_preset("mccusker_default")
    assert set(changed) == {r.path for r in by_flag.parameters() if r.vary is True}
    flags, plan = _fit(by_flag, nac), _fit(by_plan, nac, plan="mccusker_default")
    assert _refined(flags) == _refined(plan)
    assert flags.statistics.rwp == pytest.approx(plan.statistics.rwp, abs=1e-9)


def test_a_preset_leaves_a_fix_alone_whichever_came_first(nac):
    first, second = _ref(), _ref()
    first.set_vary(ZERO, False)
    assert ZERO not in first.use_preset("mccusker_default")
    second.use_preset("mccusker_default")
    second.set_vary(ZERO, False)
    for ref in (first, second):
        assert ZERO not in _refined(_fit(ref, nac))


def test_a_flag_added_to_a_preset_refines_beside_it(nac):
    """Four fresh readers of this script all expected the preset's set plus Biso."""
    ref = _ref()
    preset = set(ref.use_preset("mccusker_default"))
    _fit(ref, nac)
    ref.set_vary(BISO, True)
    assert _refined(_fit(ref, nac)) == preset | _matching(ref, BISO)


def test_a_preset_name_is_checked_and_a_tighter_plan_is_refused():
    ref = _ref()
    with pytest.raises(ValueError, match="did you mean 'mccusker_default'"):
        ref.use_preset("mccusker_defualt")
    with pytest.raises(ValueError, match=r'plan=.lab_calibrate'):
        ref.use_preset("lab_calibrate")
    assert all(r.vary is None for r in ref.parameters())


def test_a_preset_is_recorded_in_the_history(nac):
    ref = _ref()
    ref.set_vary(SCALE_BKG, True)
    _fit(ref, nac)
    changed = ref.use_preset("mccusker_default")
    assert ref.history.nodes[ref._head_id].action.turn_on == changed


# --- refusals ----------------------------------------------------------------
@pytest.mark.parametrize("mode", ["rietveld", "lebail", "pawley"])
def test_nothing_flagged_is_refused_and_names_the_way_on(nac, mode):
    ref = _ref()
    with pytest.raises(ValueError, match="no parameter is set to refine") as err:
        _fit(ref, nac, mode=mode)
    assert "use_preset" in str(err.value) and "set_vary" in str(err.value)
    assert ref.history is None or len(ref.history) == 0


def test_flags_the_mode_fixes_are_nothing_to_refine(nac):
    ref = _ref()
    ref.set_vary(BISO, True)
    with pytest.raises(ValueError, match="fixed by mode='lebail'"):
        _fit(ref, nac, mode="lebail")


def test_a_phase_added_after_the_flags_is_refused_until_it_is_decided(nac):
    """Unrefused, the added phase keeps its scale: Rwp 0.135 against 0.096."""
    ref = _ref()
    ref.use_preset("mccusker_default")
    _fit(ref, nac)
    structure = ref.fitted_structure.model_copy(deep=True)
    structure.phases.append(_caf2())
    ref.edit(structure=structure)
    with pytest.raises(ValueError, match=r"phases\.1\.scale \(CaF2\)"):
        _fit(ref, nac)
    assert set(ref.use_preset("mccusker_default")) == {"phases.1.scale", "phases.1.cell.a"}
    assert _fit(ref, nac).statistics.rwp < 0.10


def test_a_rietveld_fit_after_a_pawley_preset_asks_about_the_scale(nac):
    """Unrefused, the scale stays where it was built and Rwp is 37116."""
    ref = _ref()
    ref.use_preset("pawley_default")
    _fit(ref, nac, mode="pawley")
    with pytest.raises(ValueError, match=r"phases\.0\.scale"):
        _fit(ref, nac)
    ref.set_vary("phases.0.scale", True)
    assert _fit(ref, nac).statistics.rwp < 0.15


def test_a_scale_kept_on_purpose_is_not_asked_about(nac):
    ref = _ref()
    ref.set_vary([*SCALE_BKG, CELL], True)
    _fit(ref, nac)
    ref.set_vary("phases.0.scale", False)
    assert "phases.0.scale" not in _refined(_fit(ref, nac))


# --- the order ---------------------------------------------------------------
def test_every_flag_lands_in_exactly_one_stage():
    paths = [g.replace("*", "0") for g in PARAMETER_HELP] + ["a.path.no.family.names"]
    stages = plan_from_flags(paths).stages
    freed = [p for s in stages for p in s.turn_on]
    assert sorted(freed) == sorted(paths)
    assert "a.path.no.family.names" in stages[-1].turn_on


@pytest.mark.parametrize("name", sorted(set(PLAN_PRESETS) - {"magnetic_width"}))
def test_the_order_never_contradicts_a_preset(name):
    """``magnetic_width`` is left out: it frees the moment twice, by design."""
    globs = [g for f in PARAMETER_FAMILY_ORDER for g in f.globs]
    rank = {}
    for i, stage in enumerate(plan_from_flags([g.replace("*", "0") for g in globs]).stages):
        rank.update(dict.fromkeys(stage.turn_on, i))
    last = -1
    for stage in PLAN_PRESETS[name]().stages:
        here = [rank[p] for p in rank if any(fnmatch.fnmatchcase(p, g) for g in stage.turn_on)]
        assert min(here) >= last, stage.name
        last = min(here)


def test_a_stage_carries_the_seed_its_preset_gives_the_family():
    stages = plan_from_flags(["instrument.geometry.surface_roughness.a",
                              "phases.0.microstrain.dof.0", "phases.0.scale"]).stages
    assert [(s.name, s.seed, s.strain_seed) for s in stages] == [
        ("scale_bkg", 0.0, 0.0), ("sample_profile", 0.0, STRAIN_SEED_PPM),
        ("roughness", ROUGHNESS_SEED, 0.0)]
    assert np.isfinite(STRAIN_SEED_PPM)


# --- beside the other modes --------------------------------------------------
def test_one_preset_serves_a_pawley_fit_and_the_rietveld_fit_after_it(nac):
    """The skill's worked default.  The atoms' flags cost Pawley no stage and
    are recorded, and the Rietveld fit then refines them."""
    ref = _ref()
    ref.use_preset("mccusker_structural")
    pawley = _fit(ref, nac, mode="pawley")
    assert [s.name for s in pawley.stages] == ["scale_bkg", "positions", "cell",
                                               "profile_w", "profile"]
    assert set(pawley.stages[-1].fixed_by_mode) >= {"phases.0.atoms.0.biso"}
    ref.set_vary([WIDTHS, ZERO], False)
    result = _fit(ref, nac)
    assert not _refined(result) & {ZERO, *_matching(ref, WIDTHS)}
    assert _refined(result) >= _matching(ref, [*SCALE_BKG, CELL, BISO])


@pytest.mark.parametrize("mode", ["rietveld", "lebail", "pawley"])
def test_every_preset_a_refusal_names_can_be_used(nac, mode):
    with pytest.raises(ValueError) as err:
        _fit(_ref(), nac, mode=mode)
    named = [n for n in PLAN_PRESETS if f"'{n}'" in str(err.value)]
    assert "mccusker_default" in named and "lab_calibrate" not in named
    for name in named:
        _ref().use_preset(name)
