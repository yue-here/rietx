"""A phase built from a cell alone holds a placeholder carbon, and no answer is
calculated from it.

The first test counts every public route that would; the rest say what each
reader of the phase gives instead.
"""

import csv

import numpy as np
import pytest

import rietx as rx
from rietx.io.exporters import qpa_table_csv
from rietx.model.geometry import geometry_table
from rietx.optimize.qpa import unmeasured_reason
from rietx.schemas.structure import fitted_without_atoms, lebail_scaffold

CELL = (5.6402, 5.6402, 5.6402, 90.0, 90.0, 90.0)
STATES = "phase 'cell' states a cell and no atoms"


def _p(value, **kw):
    return rx.Parameter(value=value, **kw)


def _salt(scale=1.0):
    return rx.Phase(name="salt", space_group="F m -3 m", cell=rx.Cell.cubic(5.6402), scale=_p(scale),
                    atoms=[rx.Atom(label=s, species=s, x=_p(x), y=_p(0.0), z=_p(0.0))
                           for s, x in (("Na", 0.0), ("Cl", 0.5))])


def _bare(cell=CELL):
    return lebail_scaffold("F m -3 m", cell, name="cell")


def _tube(**kw):
    return rx.Instrument.bragg_brentano(radiation="CuKa1", **kw)


@pytest.fixture(scope="module")
def data():
    tt = np.arange(25.0, 70.0, 0.02)
    y = rx.Refinement(rx.Structure(phases=[_salt(0.01)]), _tube()).predict(tt)
    return rx.PatternData(two_theta=tt.tolist(), intensity=(y + 50.0).tolist())


def _beside(**scale):
    """Salt and a cell-only phase whose lines fall elsewhere."""
    bare = _bare((4.05, 4.05, 4.05, 90.0, 90.0, 90.0)).phases[0]
    for k, v in scale.items():
        setattr(bare.scale, k, v)
    return rx.Structure(phases=[_salt(0.01), bare])


STAGE = rx.Stage("scale", ["phases.*.scale", "instrument.background.*"])
PLAN = rx.RefinementPlan(stages=[STAGE])


@pytest.mark.parametrize("call", [
    lambda s, d: rx.Refinement(s, _tube()).fit(d, plan=PLAN),
    lambda s, d: rx.Refinement(s, _tube()).fit(d),
    lambda s, d: rx.refine(d, s, _tube(), plan=PLAN),
    lambda s, d: rx.Refinement(s, _tube()).run_stage(d, STAGE),
    lambda s, d: rx.Refinement(s, _tube()).evaluate(d),
    lambda s, d: rx.Refinement(s, _tube()).predict(d),
    lambda s, d: rx.Refinement(s, _tube()).suggest(d),
    lambda s, d: rx.refine_joint([d, d], s, [_tube(), _tube()], plan=PLAN),
    lambda s, d: rx.refine_sequential([d, d], s, _tube(), plan=PLAN),
], ids=["fit", "flags", "refine", "run_stage", "evaluate", "predict", "suggest", "joint", "series"])
def test_every_rietveld_route_refuses_it_before_any_compile(call, data, monkeypatch):
    import sys

    for name in ("rietx.refine", "rietx.joint"):
        monkeypatch.setattr(sys.modules[name], "compile_model",
                            lambda *a, **k: pytest.fail("compiled before the refusal"), raising=False)
    with pytest.raises(ValueError, match=STATES + ".*from_cif.*pawley"):
        call(_bare(), data)


def test_beside_other_phases_the_fix_named_is_the_phases_own_setting(data):
    with pytest.raises(ValueError, match="intensities='pawley'"):
        rx.Refinement(_beside(), _tube()).fit(data, plan=PLAN)


@pytest.mark.parametrize("value, vary, refused", [
    (0.0, False, False), (0.0, None, True), (0.0, True, True), (1.0, False, True)])
def test_only_a_scale_fixed_at_zero_is_let_through(value, vary, refused):
    """An unset scale is the plan's to free, so zero alone is not enough."""
    structure = _beside(value=value, vary=vary)
    assert fitted_without_atoms(structure, "rietveld") == (["cell"] if refused else [])
    assert fitted_without_atoms(structure, "pawley") == []


def test_a_phase_kept_for_its_tick_marks_fits_and_reports_nothing_of_the_atom(data):
    with_ticks = rx.Refinement(_beside(value=0.0, vary=False), _tube())
    result = with_ticks.fit(data, plan=PLAN)
    alone = rx.Refinement(rx.Structure(phases=[_salt(0.01)]), _tube()).fit(data, plan=PLAN)
    np.testing.assert_allclose(result.y_calc, alone.y_calc, rtol=1e-9)
    assert result.ticks["cell"]
    assert [a.name for a in result.phase_agreement] == ["salt"]
    row = result.qpa.phases[1]
    assert (row.weight_fraction, row.cell_mass, row.zmv, row.element_counts, row.z,
            row.molar_mass) == (None,) * 6
    assert row.cell_volume == pytest.approx(4.05 ** 3)
    assert "no atoms" in unmeasured_reason(result.qpa, "cell")
    assert {d.phase_index for d in result.geometry.distances} == {0}
    assert any("cell: it states a cell and no atoms" in n for n in result.geometry.notes)
    rows = [r for r in with_ticks.reflection_table() if r.phase == "cell"]
    assert rows and all(r.f_squared is r.intensity is None for r in rows)
    assert "\ncell,," in qpa_table_csv(result.qpa).replace("\r", "")


def test_the_written_table_leaves_the_unknown_cells_empty(data, tmp_path):
    rows = rx.Refinement(_bare(), _tube()).reflection_table(data)
    rx.write_reflection_table(rows, tmp_path / "rows.csv")
    with open(tmp_path / "rows.csv", encoding="utf-8", newline="") as fh:
        written = list(csv.DictReader(fh))
    assert written and all(w["f_squared"] == w["intensity"] == "" and float(w["two_theta"]) > 0
                           for w in written)


@pytest.mark.parametrize("mode", ["lebail", "pawley"])
def test_a_cif_writes_no_invented_atom(mode, data, tmp_path):
    ref = rx.Refinement(_bare(), _tube())
    ref.fit(data, mode=mode, plan="mccusker_default")
    ref.write_cif(tmp_path / "fit.cif")
    ref.structure.to_cif(tmp_path / "structure.cif")
    for name in ("fit.cif", "structure.cif"):
        text = (tmp_path / name).read_text(encoding="utf-8")
        assert "_cell_length_a" in text and "_space_group_symop" in text
        for absent in ("_atom_site_label", "_atom_type_symbol", "_chemical_formula_sum",
                       "_cell_formula_units_Z", "_exptl_crystal_density"):
            assert absent not in text
    # the fitted intensities stay
    assert "_refln_" in (tmp_path / "fit.cif").read_text(encoding="utf-8")
    with pytest.raises(ValueError, match="no atom sites.*lebail_scaffold"):
        rx.Structure.from_cif(tmp_path / "structure.cif")


@pytest.mark.parametrize("mark", ["structure", "pawley", "extracted"])
def test_the_foreign_writers_refuse_it_whatever_its_intensities(mark, tmp_path):
    structure = _bare()
    structure.phases[0] = structure.phases[0].model_copy(update={"intensities": mark})
    for write in (rx.write_topas_inp, rx.write_fullprof_pcr, rx.write_gsas_exp,
                  rx.write_gsas2_phase_cif):
        path = tmp_path / write.__name__
        with pytest.raises(ValueError, match=rf"{write.__name__}\(\): {STATES}"):
            write(structure, path)
        assert not path.exists()


def test_it_has_no_bonds():
    assert geometry_table(_bare()) is None
    ref = rx.Refinement(_bare(), _tube())
    assert ref.geometry() is None
    with pytest.raises(ValueError, match="no atoms"):
        ref.geometry({"distances": [("X", "X")]})


def test_a_capillary_estimate_waits_for_the_atoms(data):
    """The carbon's µR was written into the instrument, and stayed when the
    phase was given its atoms."""
    instrument = rx.Instrument.debye_scherrer(1.5405929)
    instrument.geometry.capillary_radius_mm = 0.15
    assert rx.estimate_mu_r(_bare(), instrument) is None
    ref = rx.Refinement(_bare(), instrument)
    result = ref.fit(data, mode="lebail", plan="mccusker_default")
    assert ref.instrument.geometry.mu_r is None
    assert "ABSORPTION_ESTIMATE_UNAVAILABLE" not in {d.code for d in result.diagnostics}
    bare = ref.history.head
    salt = rx.Structure(phases=[_salt(0.01)])
    ref.edit(structure=salt)
    # a second tree is handed no number here, and estimates its own
    assert ref.branch()._mu_r_source == "estimated"
    ref.fit(data, mode="rietveld", plan=PLAN)
    assert ref.instrument.geometry.mu_r == pytest.approx(rx.estimate_mu_r(salt, instrument), rel=0.05)
    # the fit made the estimate, from the step before its first (WP-2425)
    assert ref.result_.absorption.mu_r_source == "estimated"
    assert rx.replay(ref.history, "head", data).absorption.mu_r_source == "estimated"
    # a tree standing where no estimate could be made, moved to the step that has one
    head = ref.history.head
    other = rx.Refinement.from_node(ref.history, bare)
    assert other._mu_r_skipped is not None
    other.checkout(head)
    assert other._mu_r_skipped is None and other._mu_r_source == "estimated"
    assert other.fit(data, mode="rietveld", plan=PLAN).absorption.mu_r_source == "estimated"
