"""PONKCS: an hkl phase's held |F|² and its calibrated cell mass (WP-2321).

Scarlett & Madsen (2006), Powder Diffr. 21, 278.  A phase that indexes but has
no structure is fitted by Pawley, its intensities are held as an |F|² table
(``Refinement.extracted_phase``), the table's cell mass is calibrated on a
mixture with a standard of known structure (``calibrate_cell_mass``, eq. 9),
and the calibrated phase then carries a weight fraction in any other mixture.

Synthetic Cu LaB6 (the unknown) and Si (the standard), the fixture of
``test_pawley_beside_rietveld``.  Three exact checks and two statistical ones:

* the held table redraws the Pawley fit: at the Pawley answer's values the
  hkl phase's pattern equals the Pawley phase's (the divided-out factor
  restated in ``CompiledModel.rietveld_factor`` is the Rietveld branch's);
* with the Pawley phase's scale at the truth, the table is the true |F|², so
  the calibrated constant is LaB6's true cell mass, within its esd;
* the calibration mixture's own weight fractions, rebuilt with the constant,
  return the weighed ratio exactly (eq. 9 is eq. 5 solved);
* on two other mixtures the weight fractions match the truth within 4 esd.
"""

from __future__ import annotations

import numpy as np
import pytest

from rietx import PatternData, Refinement
from rietx.model.forward import compile_model
from rietx.optimize.qpa import calibrated_cell_mass, calibration_shares, compute_qpa, phase_zmv
from rietx.params.vector import ParameterTable
from rietx.schemas.common import phase_modes
from rietx.schemas.structure import ExtractedIntensities, Phase, Structure
from tests.test_pawley_beside_rietveld import _models

TRUE_SCALES = (4e-4, 6e-4)        # LaB6, Si in the calibration mixture


def _zmv(ph: Phase) -> float:
    return phase_zmv(ph.space_group, ph.cell.lengths_angles(),
                     [(a.species, a.x.value, a.y.value, a.z.value, a.occ.value)
                      for a in ph.atoms]).zmv


def _truth(s_lab6: float, s_si: float) -> np.ndarray:
    s, _ = _models(pawley=False)
    a = np.array([s_lab6 * _zmv(s.phases[0]), s_si * _zmv(s.phases[1])])
    return a / a.sum()


def _pattern(s_lab6: float, s_si: float, seed: int) -> PatternData:
    s, ins = _models(pawley=False)
    s.phases[0].scale.value, s.phases[1].scale.value = s_lab6, s_si
    tt = np.arange(15.0, 100.0, 0.02)
    blank = PatternData(two_theta=tt.tolist(), intensity=np.zeros_like(tt).tolist())
    model = compile_model(s, ins, blank, mode="rietveld")
    table = ParameterTable(s, ins)
    y = model.evaluate(table.decode(table.x0()))
    y = np.random.default_rng(seed).poisson(np.maximum(y, 1.0)).astype(float)
    return PatternData(two_theta=tt.tolist(), intensity=y.tolist())


def _with(phase: Phase) -> tuple[Structure, object]:
    s, ins = _models(a_lab6=4.1580, a_si=5.4295)
    s.phases[0] = phase.model_copy(deep=True)
    return s, ins


@pytest.fixture(scope="module")
def calibration():
    data = _pattern(*TRUE_SCALES, seed=1)
    s, ins = _models(a_lab6=4.1580, a_si=5.4295)
    pawley = Refinement(s, ins)
    pawley.fit(data, mode="rietveld", plan="mccusker_default")
    hkl = pawley.extracted_phase("LaB6")
    held = Refinement(*_with(hkl))
    result = held.fit(data, mode="rietveld", plan="mccusker_default")
    w = _truth(*TRUE_SCALES)
    cal = held.calibrate_cell_mass("LaB6", standard="Si",
                                   weighed={"LaB6": 100 * w[0], "Si": 100 * w[1]})
    return pawley, hkl, held, result, cal, data


def test_the_held_table_redraws_the_pawley_fit(calibration):
    pawley, hkl, *_rest, data = calibration
    # both compiled at the answer, so the frozen windows are the same ones
    values = pawley._answer["values"]
    answer, ins = pawley._answer["structure"], pawley._answer["instrument"]
    mixed = compile_model(answer, ins, data, mode="rietveld")
    mixed.phases[0].hkl_intensity = pawley._model.phases[0].hkl_intensity.copy()
    y_pawley = mixed.evaluate(values)
    held = Structure(phases=[hkl, answer.phases[1]])
    y_held = compile_model(held, ins, data, mode="rietveld").evaluate(values)
    assert np.max(np.abs(y_held - y_pawley)) <= 1e-9 * np.max(np.abs(y_pawley))


def test_rietveld_factor_restates_the_rietveld_branch():
    s, ins = _models(pawley=False)
    data = _pattern(*TRUE_SCALES, seed=2)
    model = compile_model(s, ins, data, mode="rietveld")
    values = ParameterTable(s, ins).decode(ParameterTable(s, ins).x0())
    cp = model.phases[1]
    cell = s.phases[1].cell.lengths_angles()
    d = cell[0] / np.sqrt((np.asarray(cp.reflections.hkl, float) ** 2).sum(1))
    f2 = np.asarray(model._total_f2(1, d, values, cell))
    _pos, _g, _eta, inten = model.phase_peaks(1, values)[0]
    expect = values["phases.1.scale"] * f2 * model.rietveld_factor(1, values)
    np.testing.assert_allclose(np.asarray(inten), expect, rtol=1e-12)


def test_an_uncalibrated_hkl_phase_has_no_fraction(calibration):
    _p, _h, _held, result, *_ = calibration
    assert result.status == "converged"
    assert result.qpa.structure_free_phases == ["LaB6"]
    row = result.qpa.phases[0]
    assert row.weight_fraction is None and row.cell_mass_calibration is None
    assert result.qpa.phases[1].weight_fraction == 1.0
    # its scale refined and its dummy atoms did not
    free = {p.path for p in result.parameters if p.vary}
    assert "phases.0.scale" in free
    assert not any(".atoms." in p for p in free if p.startswith("phases.0."))


def test_the_constant_is_the_true_cell_mass(calibration):
    *_r, cal, _data = calibration
    lab6 = _models(pawley=False)[0].phases[0]
    true_zm = phase_zmv(lab6.space_group, lab6.cell.lengths_angles(),
                        [(a.species, a.x.value, a.y.value, a.z.value, 1.0)
                         for a in lab6.atoms]).cell_mass
    assert cal.stderr is not None and 0.0 < cal.stderr < 0.05 * cal.cell_mass
    assert abs(cal.cell_mass - true_zm) < 3 * cal.stderr, (cal.cell_mass, true_zm)
    table = cal.calibrated_phase.extracted_intensities
    assert table.cell_mass == cal.cell_mass
    assert table.cell_mass_stderr == cal.stderr
    assert "standard 'Si'" in table.calibration


def test_eq9_returns_the_weighed_ratio_on_its_own_mixture(calibration):
    _p, _h, held, _r, cal, _d = calibration
    values = held._answer["values"]
    s = Structure(phases=[cal.calibrated_phase, held.structure.phases[1]])
    qpa = compute_qpa(s, values)
    w = [row.weight_fraction for row in qpa.phases]
    assert w[0] / w[1] == pytest.approx(cal.weight_ratio, rel=1e-12)
    assert qpa.phases[0].cell_mass_calibration.startswith("PONKCS")
    assert calibrated_cell_mass(cal.weight_ratio, cal.scale_standard,
                                cal.zmv_standard, cal.scale,
                                cal.cell_volume) == cal.cell_mass


@pytest.mark.parametrize("scales,seed", [((1e-4, 9e-4), 5), ((8e-4, 1e-4), 6)])
def test_the_calibrated_phase_measures_another_mixture(calibration, scales, seed):
    *_r, cal, _d = calibration
    ref = Refinement(*_with(cal.calibrated_phase))
    result = ref.fit(_pattern(*scales, seed=seed), mode="rietveld", plan="mccusker_default")
    truth = _truth(*scales)
    assert result.qpa.structure_free_phases == []
    for ip, row in enumerate(result.qpa.phases):
        assert row.weight_fraction_stderr is not None
        assert abs(row.weight_fraction - truth[ip]) < 4 * row.weight_fraction_stderr
    assert result.qpa.phases[0].z is None
    _assert_calibration_share(result.qpa, cal)


def _assert_calibration_share(qpa, cal, *, scales_esd=True):
    """The constant's share of each fraction's esd, by hand and by difference.

    By hand: σ(c)/c times W_α(1 − W_α) for the calibrated phase and W_α·W_p
    for every other.  By difference: W rebuilt from the rows' scales and
    Z·M·V with the constant moved ±1e-6 of itself, the derivative times σ(c).
    """
    rows = qpa.phases
    w = np.array([r.weight_fraction for r in rows])
    rel = cal.stderr / cal.cell_mass
    hand = [w[0] * (1 - w[0]) * rel, w[0] * w[1] * rel]
    got = [r.weight_fraction_calibration_stderr for r in rows]
    np.testing.assert_allclose(got, hand, rtol=1e-12)

    def fractions(c):
        a = np.array([rows[0].scale * c * rows[0].cell_volume,
                      rows[1].scale * rows[1].zmv])
        return a / a.sum()

    h = 1e-6 * cal.cell_mass
    dw = (fractions(cal.cell_mass + h) - fractions(cal.cell_mass - h)) / (2 * h)
    np.testing.assert_allclose(got, np.abs(dw) * cal.stderr, rtol=1e-6)
    # beside the scales' esd, never folded into it
    assert all((r.weight_fraction_stderr is not None) is scales_esd for r in rows)


def test_a_calibrated_phase_alone_takes_no_share_from_its_constant(calibration):
    """100 % whatever the constant is, so there is no esd of 0 to read."""
    _p, _h, held, _r, cal, _d = calibration
    qpa = compute_qpa(Structure(phases=[cal.calibrated_phase]), held._answer["values"],
                      np.array([[1e-12]]))
    row, = qpa.phases
    assert row.weight_fraction == 1.0
    assert row.weight_fraction_stderr is None
    assert row.weight_fraction_calibration_stderr is None


def test_a_tied_mixture_keeps_the_share_its_constant_gives_it(calibration):
    """The tie sets the scales' ratio and the constant still moves the fractions,
    so the share is a number where the scales' esd is none."""
    _p, _h, held, _r, cal, _d = calibration
    s0, s1 = (held._answer["values"][f"phases.{k}.scale"] for k in (0, 1))
    column = np.array([1.0, s1 / s0])
    qpa = compute_qpa(Structure(phases=[cal.calibrated_phase, held.structure.phases[1]]),
                      held._answer["values"], np.outer(column, column) * (0.01 * s0) ** 2)
    assert [r.weight_fraction_stderr for r in qpa.phases] == [None, None]
    _assert_calibration_share(qpa, cal, scales_esd=False)


def test_the_calibration_share_is_present_exactly_where_a_constant_is_measured(calibration):
    _p, _h, held, result, cal, _d = calibration
    # an uncalibrated table and a plain fit: no constant, no share
    assert all(r.weight_fraction_calibration_stderr is None
               for r in result.qpa.phases)
    values = held._answer["values"]
    s = Structure(phases=[cal.calibrated_phase, held.structure.phases[1]])
    qpa = compute_qpa(s, values)
    assert all(r.weight_fraction_calibration_stderr is not None for r in qpa.phases)
    # a calibration that recorded no esd: every share is None, never a smaller one
    table = cal.calibrated_phase.extracted_intensities.model_copy(
        update={"cell_mass_stderr": None})
    bare = cal.calibrated_phase.model_copy(update={"extracted_intensities": table})
    qpa = compute_qpa(Structure(phases=[bare, held.structure.phases[1]]), values)
    assert all(r.weight_fraction_calibration_stderr is None for r in qpa.phases)


def test_a_calibrated_phase_withholds_the_molar_bases_for_every_phase(calibration):
    """A calibrated cell mass has no Z and a scale on an arbitrary table: S·V
    counts none of its cells, so no phase reports a mole fraction on either
    basis, the weight fractions stay, and the record names the phase (WP-1340
    beside WP-2321)."""
    _p, _h, held, result, cal, _d = calibration
    values = held._answer["values"]
    qpa = compute_qpa(Structure(phases=[cal.calibrated_phase, held.structure.phases[1]]),
                      values)
    assert all(r.weight_fraction is not None for r in qpa.phases)
    assert all(r.mole_fraction is None and r.mole_fraction_formula_unit is None
               for r in qpa.phases)
    calibrated = qpa.phases[0]
    assert calibrated.z is None and calibrated.molar_mass is None
    assert calibrated.z_source is None
    assert cal.calibrated_phase.name in qpa.formula_unit_withheld
    assert "calibrated" in qpa.formula_unit_withheld
    # the uncalibrated mixture keeps its molar bases
    assert all(r.mole_fraction is not None for r in result.qpa.phases
               if r.weight_fraction is not None)


def test_a_lone_calibrated_phase_is_one_on_either_basis_and_withholds_nothing(calibration):
    """A lone measured phase is 100 % of the phases seen on either basis, as an
    ordinary one is (``test_one_phase_seen_is_one_on_either_basis_and_withholds_nothing``),
    whether it is alone in the model or beside a phase that is out of the sum.
    The row and ``formula_unit_withheld`` must agree: no 1.0 under a reason
    that says no mole fraction is reported.  Red where ``calibrated_measured``
    has no "more than one phase" guard, as ``withheld`` has."""
    _p, _h, held, _result, cal, _d = calibration
    values = held._answer["values"]
    other = held.structure.phases[1]
    alone = compute_qpa(Structure(phases=[cal.calibrated_phase]), values)
    beside = compute_qpa(Structure(phases=[cal.calibrated_phase, other]), values,
                         unmeasured=[1])
    for qpa in (alone, beside):
        row = qpa.phases[0]
        assert row.weight_fraction == 1.0
        assert row.mole_fraction == 1.0
        assert row.mole_fraction_formula_unit == 1.0
        assert qpa.formula_unit_withheld is None
    # and beside a phase that is measured, the guard still withholds
    both = compute_qpa(Structure(phases=[cal.calibrated_phase, other]), values)
    assert all(r.mole_fraction is None for r in both.phases)
    assert both.formula_unit_withheld is not None


def test_two_calibrations_add_in_quadrature():
    # W = (0.2, 0.3, 0.5); phases 0 and 1 calibrated with σ(c)/c 0.02 and 0.05
    w = {0: 0.2, 1: 0.3, 2: 0.5}
    got = calibration_shares(w, {0: 0.02, 1: 0.05})
    expect = {0: np.hypot(0.2 * 0.8 * 0.02, 0.3 * 0.2 * 0.05),
              1: np.hypot(0.2 * 0.3 * 0.02, 0.3 * 0.7 * 0.05),
              2: np.hypot(0.2 * 0.5 * 0.02, 0.3 * 0.5 * 0.05)}
    assert got == pytest.approx(expect, rel=1e-14)
    assert calibration_shares(w, {}) == {}
    assert calibration_shares(w, {0: 0.02, 1: None}) == {}


def test_the_share_needs_no_scale_covariance(calibration):
    _p, _h, held, _r, cal, _d = calibration
    s = Structure(phases=[cal.calibrated_phase, held.structure.phases[1]])
    qpa = compute_qpa(s, held._answer["values"], scale_cov=None)
    assert all(r.weight_fraction_stderr is None for r in qpa.phases)
    assert all(r.weight_fraction_calibration_stderr > 0 for r in qpa.phases)


# -- the likeliest misuses, each refused before any work -----------------------

def test_extracted_without_its_table_is_refused():
    lab6 = _models(pawley=False)[0].phases[0]
    with pytest.raises(ValueError, match="extracted_phase"):
        Phase(**{**lab6.model_dump(), "intensities": "extracted"})
    table = ExtractedIntensities(hkl=[(1, 0, 0)], f_squared=[1.0])
    with pytest.raises(ValueError, match="would not read them"):
        Phase(**{**lab6.model_dump(), "extracted_intensities": table.model_dump()})


def test_extracted_outside_a_rietveld_fit_is_refused(calibration):
    _p, hkl, *_ = calibration
    s, _ins = _with(hkl)
    for mode in ("pawley", "lebail"):
        with pytest.raises(ValueError, match="intensities='extracted'"):
            phase_modes(s, mode)


def test_a_wider_range_than_the_table_is_refused(calibration):
    *_r, cal, _d = calibration
    s, ins = _with(cal.calibrated_phase)
    tt = np.arange(15.0, 130.0, 0.02)
    wide = PatternData(two_theta=tt.tolist(), intensity=np.ones_like(tt).tolist())
    with pytest.raises(ValueError, match="no row for"):
        compile_model(s, ins, wide, mode="rietveld")


def test_the_verbs_refuse_what_they_cannot_honour(calibration):
    pawley, _h, held, *_ = calibration
    with pytest.raises(ValueError, match="from its structure"):
        pawley.extracted_phase("Si")
    with pytest.raises(ValueError, match="held intensities"):
        pawley.calibrate_cell_mass("LaB6", standard="Si",
                                   weighed={"LaB6": 1.0, "Si": 1.0})
    with pytest.raises(ValueError, match="no amount"):
        held.calibrate_cell_mass("LaB6", standard="Si", weighed={"LaB6": 1.0})
    with pytest.raises(ValueError, match="not phases"):
        held.calibrate_cell_mass("LaB6", standard="Si",
                                 weighed={"LaB6": 1.0, "Si": 1.0, "quartz": 2.0})
    with pytest.raises(RuntimeError, match="fit"):
        Refinement(*_with(held.structure.phases[0])).calibrate_cell_mass(
            "LaB6", standard="Si", weighed={"LaB6": 1.0, "Si": 1.0})


def test_a_phase_written_before_the_field_reads_as_structure():
    lab6 = _models(pawley=False)[0].phases[0]
    dumped = lab6.model_dump(mode="json")
    dumped.pop("extracted_intensities")
    dumped.pop("intensities")
    back = Phase.model_validate(dumped)
    assert back.intensities == "structure" and back.extracted_intensities is None


def test_an_hkl_phase_round_trips_through_json(calibration):
    *_r, cal, _d = calibration
    text = cal.calibrated_phase.model_dump_json()
    back = Phase.model_validate_json(text)
    assert back.extracted_intensities == cal.calibrated_phase.extracted_intensities


def test_the_table_holds_only_what_the_data_measured():
    """A reflection only the margin generated is left out, so a later fit whose
    data reaches it is refused; and the copy drops the extinction and texture
    the extraction never applied (code review, 2026-12-02)."""
    from rietx.schemas.common import Parameter
    from rietx.schemas.structure import PreferredOrientation
    full = _pattern(*TRUE_SCALES, seed=1)
    tt, y = np.asarray(full.two_theta), np.asarray(full.intensity)
    cut = tt < 43.3                      # LaB6 (200) sits at 43.50 deg
    data = PatternData(two_theta=tt[cut].tolist(), intensity=y[cut].tolist())
    s, ins = _models(a_lab6=4.1580, a_si=5.4295)
    s.phases[0].extinction = Parameter(value=2.0)
    s.phases[0].preferred_orientation = PreferredOrientation(
        axis=(0, 0, 1), r=Parameter(value=0.85))
    ref = Refinement(s, ins)
    ref.fit(data, mode="rietveld", plan="mccusker_default")
    held = ref.extracted_phase("LaB6")

    off = np.asarray(ref._model.phases[0].off_data, dtype=bool)
    assert off.any()
    assert (2, 0, 0) not in held.extracted_intensities.hkl
    assert len(held.extracted_intensities.hkl) == int((~off).sum())
    assert held.extinction is None and held.preferred_orientation is None
    assert Phase.model_validate_json(held.model_dump_json()) == held

    s2, ins2 = _with(held)
    longer = PatternData(two_theta=tt[tt < 44.0].tolist(),
                         intensity=y[tt < 44.0].tolist())
    with pytest.raises(ValueError, match=r"no row for 1 reflection.*\(2, 0, 0\)"):
        compile_model(s2, ins2, longer, mode="rietveld")


def test_a_line_inside_an_excluded_region_has_no_row_in_the_table(tmp_path):
    """The extracting fit held LaB6 (2 0 0) at its flat start, and the table
    carried that as |F|².  It is left out now.  A refit under the same excluded
    region draws it at zero, and one that fits those points is refused."""
    full = _pattern(*TRUE_SCALES, seed=1)
    gap = full.model_copy(update={"excluded_regions": [(42.5, 44.5)]})
    s, ins = _models(a_lab6=4.1580, a_si=5.4295)
    ref = Refinement(s, ins)
    ref.fit(gap, mode="rietveld", plan="mccusker_default")
    held = ref.extracted_phase("LaB6")
    assert (2, 0, 0) not in held.extracted_intensities.hkl
    assert (2, 1, 0) in held.extracted_intensities.hkl

    s2, ins2 = _with(held)
    model = compile_model(s2, ins2, gap, mode="rietveld")
    k = [tuple(h) for h in model.phases[0].reflections.hkl.tolist()].index((2, 0, 0))
    assert model.phases[0].f2_table[k] == 0.0
    # drawn at zero and unknown: blank in the held phase's table, not 0
    refit = Refinement(s2, ins2)
    refit.fit(gap, mode="rietveld", plan="mccusker_default")
    rows = [r for r in refit.reflection_table() if r.phase == held.name]
    lacks = {(r.h, r.k, r.l) for r in rows if r.intensity is None}
    assert (2, 0, 0) in lacks
    assert lacks.isdisjoint(held.extracted_intensities.hkl)
    assert all((r.f_squared is None) == (r.intensity is None) for r in rows)
    refit.write_cif(tmp_path / "held.cif")
    refit.write_reflection_table(tmp_path / "held.csv")
    with pytest.raises(ValueError, match=r"no row for 1 reflection.*\(2, 0, 0\)"):
        compile_model(s2, ins2, full, mode="rietveld")


@pytest.mark.parametrize("shift,end", [(0.1, 43.55), (-0.1, 43.45),
                                       (0.1, 43.45), (-0.1, 43.55)])
def test_a_refit_of_the_extracting_data_is_never_refused(shift, end):
    """Extraction and refusal read one on-data mask, the shifted centres, so a
    reflection near a range end under a zero shift is either in the table or
    off the data on both sides (generality review, 2026-12-02)."""
    full = _pattern(*TRUE_SCALES, seed=1)
    tt, y = np.asarray(full.two_theta), np.asarray(full.intensity)
    data = PatternData(two_theta=tt[tt < end].tolist(),
                       intensity=y[tt < end].tolist())
    s, ins = _models(a_lab6=4.1580, a_si=5.4295)
    ins.zero_shift.value = shift
    ref = Refinement(s, ins)
    ref.fit(data, mode="rietveld", plan="mccusker_default")
    held = ref.extracted_phase("LaB6")
    answer = ref._answer["structure"]
    compile_model(Structure(phases=[held, answer.phases[1]]),
                  ref._answer["instrument"], data, mode="rietveld")


def test_a_le_bail_partition_is_not_extracted():
    s, ins = _models(a_lab6=4.1580, a_si=5.4295, pawley=False)
    ref = Refinement(s, ins)
    ref.fit(_pattern(*TRUE_SCALES, seed=1), mode="lebail", plan="mccusker_default")
    with pytest.raises(ValueError, match="Le Bail"):
        ref.extracted_phase("LaB6")
