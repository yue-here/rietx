"""``Phase.modulation`` (N-W4a): the stored form, the rows at a real q, q refined.

Profile only: a modulated phase gains the satellites of its declared orders as
reflection rows (``satellite_rows``, N-W3b), labelled by harmonic through the
forward seam (WP-2380), and the free components λ of q refine on the declared
line like a cell parameter.  No structure factor reads a wave here; a Rietveld
stage puts exactly zero on a satellite, as WP-1326 does for a rational k.

Each test turns on something a wrong build gets wrong: a frozen q (the λ
column identically zero), a moved main reflection, a satellite at the wrong
d, a planted offset not recovered, an ambiguous input read one way.
Everything is synthetic; nothing here reads a vendored pattern.
"""
from __future__ import annotations

from fractions import Fraction

import numpy as np
import pytest
from pydantic import ValidationError

import rietx as rx
from rietx.crystallography.satellites import satellite_reflections, satellite_rows
from rietx.model.forward import compile_model
from rietx.params.vector import ParameterTable
from rietx.refine import Refinement
from rietx.schemas.modulation import Modulation, ModulationVector

CELL = (4.0, 5.0, 6.0, 90.0, 90.0, 90.0)
LAMBDA = 2.4067
TT = (10.0, 110.0)
GAMMA = 0.31
LAM_PATH = "phases.0.modulation.vectors.0.lambdas.0"


def _mod(gamma=GAMMA, *, vary=True, harmonics=(1,), line="(0,0,γ)", t0=None):
    lam = gamma if isinstance(gamma, str) else rx.Parameter(value=gamma, vary=vary)
    return Modulation(vectors=[ModulationVector(line=line, lambdas=[lam])],
                      harmonics=harmonics, t0=t0)


def _phase(mod=None, *, k=None, symbol="P m m m", cell=CELL):
    P = rx.Parameter
    a, b, c, al, be, ga = cell
    return rx.Phase(
        name="M", space_group=symbol,
        cell=rx.Cell(a=P(value=a), b=P(value=b), c=P(value=c),
                     alpha=P(value=al), beta=P(value=be), gamma=P(value=ga)),
        atoms=[rx.Atom(label="Ti", species="Ti", x=P(value=0.0), y=P(value=0.0),
                       z=P(value=0.0), biso=P(value=0.4))],
        scale=P(value=1.0), propagation_vector=k, modulation=mod)


def _instrument(fwhm=0.3):
    return rx.Instrument.constant_wavelength_neutron(LAMBDA, fwhm_deg=fwhm)


def _pattern(y=None):
    tt = np.arange(TT[0], TT[1], 0.02)
    y = np.ones_like(tt) if y is None else np.asarray(y)
    return rx.PatternData(two_theta=tt.tolist(), intensity=y.tolist())


def _values(structure, instrument):
    table = ParameterTable(structure, instrument)
    return table.decode(table.x0())


def _cell(values, ip=0):
    return tuple(values[f"phases.{ip}.cell.{k}"]
                 for k in ("a", "b", "c", "alpha", "beta", "gamma"))


# ------------------------------------------------------------ the stored form

def test_the_line_is_stored_in_one_spelling_and_round_trips():
    a = ModulationVector(line="0,0,g", lambdas=[rx.Parameter(value=0.3)])
    b = ModulationVector(line="(0,0,γ)", lambdas=[rx.Parameter(value=0.3)])
    assert a.line == b.line == "(0,0,γ)"
    phase = _phase(_mod())
    text = phase.model_dump_json()
    assert rx.Phase.model_validate_json(text).model_dump_json() == text


def test_a_bare_number_is_refused_naming_both_readings():
    with pytest.raises(ValidationError, match="bare number") as exc:
        ModulationVector(line="(0,0,γ)", lambdas=[0.5])
    text = str(exc.value)
    assert "Parameter(value=0.5" in text and "'1/2'" in text


def test_one_entry_per_free_direction():
    with pytest.raises(ValidationError, match="1 free direction"):
        ModulationVector(line="(0,0,γ)",
                         lambdas=[rx.Parameter(value=0.3), rx.Parameter(value=0.1)])
    two = ModulationVector(line="(α,β,0)",
                           lambdas=[rx.Parameter(value=0.3), rx.Parameter(value=0.1)])
    assert np.allclose(two.q(), [0.3, 0.1, 0.0])


def test_a_second_vector_is_refused_by_name_both_ways():
    v = ModulationVector(line="(0,0,γ)", lambdas=[rx.Parameter(value=0.3)])
    with pytest.raises(ValidationError, match="MODULATION_MORE_THAN_ONE_VECTOR"):
        Modulation(vectors=[v, v], harmonics=(1,))
    with pytest.raises(ValidationError, match="MODULATION_MORE_THAN_ONE_VECTOR"):
        ModulationVector(line="(α,0,0)(0,β,0)", lambdas=[rx.Parameter(value=0.3)])


def test_the_order_cap_has_no_default():
    v = ModulationVector(line="(0,0,γ)", lambdas=[rx.Parameter(value=0.3)])
    with pytest.raises(ValidationError, match="harmonics"):
        Modulation(vectors=[v])
    with pytest.raises(ValidationError, match="positive integers"):
        Modulation(vectors=[v], harmonics=(0,))
    assert Modulation(vectors=[v], harmonics=(2, 1, 2)).harmonics == (1, 2)
    assert Modulation(vectors=[v], harmonics=(1, 3)).m_max == 3


def test_t0_is_required_at_an_exact_q_and_refused_at_a_real_one():
    with pytest.raises(ValidationError, match="MODULATION_T0_MISSING"):
        _mod("1/3")
    with pytest.raises(ValidationError, match="MODULATION_T0_FORBIDDEN"):
        _mod(0.31, t0="1/8")
    assert _mod("1/3", t0="9/8").t0 == "1/8"     # period 1, stored reduced
    with pytest.raises(ValidationError, match="t0 is exact"):
        _mod("1/3", t0=0.125)


def test_a_modulation_beside_a_propagation_vector_is_refused_by_name():
    with pytest.raises(ValidationError, match="MODULATION_WITH_PROPAGATION_VECTOR"):
        _phase(_mod(), k=(0, 0, "1/2"))


# ------------------------------------------------------- the rows at a real q

def test_the_rows_are_n_w3b_rows_labelled_by_harmonic():
    """The satellite rows are ``satellite_rows``' at the declared q, and the
    seam labels each by its order; the nuclear contribution is zero on them."""
    mod = _mod(harmonics=(1, 2))
    model = compile_model(rx.Structure(phases=[_phase(mod)]), _instrument(),
                          _pattern(), mode="pawley")
    cp = model.phases[0]
    refl, rows = cp.reflections, cp.rows
    sat = refl.is_satellite
    def rows_over(window):
        r = satellite_rows("P m m m", CELL, LAMBDA, window, q="(0,0,γ)",
                           lambdas=(GAMMA,), harmonics=(1, 2))
        return {tuple(int(x) for x in h): d
                for h, d in zip(r.hklm, r.d, strict=True)}

    got = {tuple(int(x) for x in h): d
           for h, d in zip(refl.hklm[sat], refl.d[sat], strict=True)}
    # the compile enumerates over its own window, a little wider than the
    # pattern's: every row in the pattern's range is there, none from nowhere
    inside, wide = rows_over(TT), rows_over((1.0, 179.0))
    assert set(inside) <= set(got) <= set(wide)
    assert all(got[key] == wide[key] for key in got)
    assert np.array_equal(rows.harmonic, refl.hklm[:, 3])
    assert set(np.unique(np.abs(rows.harmonic[sat]))) == {1, 2}
    assert np.array_equal(cp.nuclear_mask, (~sat).astype(np.float64))


def test_a_moved_lambda_moves_the_satellites_and_no_main_reflection():
    """The positive arm against a frozen q: at λ + δ every satellite's d is
    1/|G*(H + m q(λ + δ))| and every main reflection's d is bit-identical."""
    instrument = _instrument()
    structure = rx.Structure(phases=[_phase(_mod())])
    model = compile_model(structure, instrument, _pattern(), mode="pawley")
    values = _values(structure, instrument)
    assert values[LAM_PATH] == GAMMA
    cp = model.phases[0]
    sat = cp.reflections.is_satellite
    d0 = np.asarray(model.phase_peaks(0, values).d, dtype=np.float64) \
        if hasattr(model.phase_peaks(0, values), "d") else None
    lams = model.line_lambdas(values)
    d_a, _ = model._cell_block(cp, _cell(values), lams, values=values)
    moved = dict(values)
    moved[LAM_PATH] = GAMMA + 0.004
    d_b, _ = model._cell_block(cp, _cell(values), lams, values=moved)
    assert np.array_equal(d_a[~sat], d_b[~sat])
    hklm = cp.reflections.hklm[sat].astype(np.float64)
    index = hklm[:, :3] + hklm[:, 3:4] * np.array([0.0, 0.0, GAMMA + 0.004])
    a, b, c = CELL[:3]
    want = 1.0 / np.sqrt((index[:, 0] / a) ** 2 + (index[:, 1] / b) ** 2
                         + (index[:, 2] / c) ** 2)
    assert np.allclose(d_b[sat], want, rtol=1e-13, atol=0.0)
    assert not np.allclose(d_a[sat], d_b[sat])
    del d0


def test_an_exact_q_gives_the_rational_k_paths_positions():
    """At λ = 1/2 exactly, t₀ declared and |m| = 1, the rows sit where WP-1326's
    satellites at k = (0, 0, 1/2) sit: the two paths agree on every d."""
    mod = _mod("1/2", t0="0")
    model = compile_model(rx.Structure(phases=[_phase(mod)]), _instrument(),
                          _pattern(), mode="pawley")
    cp = model.phases[0]
    sat = cp.reflections.is_satellite
    ref = satellite_reflections("P m m m", CELL, LAMBDA, TT[1],
                                (0, 0, Fraction(1, 2)), two_theta_min=TT[0])
    assert np.array_equal(np.sort(cp.reflections.d[sat]), np.sort(ref.d))


def test_the_lambda_is_a_parameter_the_cell_stage_frees():
    structure = rx.Structure(phases=[_phase(_mod())])
    table = ParameterTable(structure, _instrument())
    assert LAM_PATH in [e.path for e in table.entries]
    exact = ParameterTable(rx.Structure(phases=[_phase(_mod("1/2", t0="0"))]),
                           _instrument())
    assert not any(".modulation." in e.path for e in exact.entries)
    from rietx.strategy.staged import RefinementPlan
    cell_stage = next(s for s in RefinementPlan.mccusker_default().stages
                      if s.name == "cell")
    assert table.match(cell_stage.turn_on, LAM_PATH) if hasattr(
        table, "match") else any(
        __import__("fnmatch").fnmatchcase(LAM_PATH, g) for g in cell_stage.turn_on)


def _planted(gamma_true=GAMMA, seed=7):
    """A synthetic pattern drawn by the model at a known q, with Poisson noise."""
    instrument = _instrument()
    truth = rx.Structure(phases=[_phase(_mod(gamma_true))])
    values = _values(truth, instrument)
    draw = compile_model(truth, instrument, _pattern(), mode="lebail")
    cp = draw.phases[0]
    rng = np.random.default_rng(seed)
    inten = rng.uniform(400.0, 4000.0, len(cp.reflections))
    inten[cp.reflections.is_satellite] *= 0.25
    cp.hkl_intensity = inten
    y = np.asarray(draw.evaluate(values), dtype=np.float64) + 50.0
    y = rng.poisson(y).astype(np.float64)
    return _pattern(y)


def test_pawley_recovers_a_planted_q_offset():
    """Positive arm (b): start λ many esd from the truth; the fit lands on it."""
    pattern = _planted()
    start = GAMMA + 0.003
    structure = rx.Structure(phases=[_phase(_mod(start))])
    result = Refinement(structure, _instrument(), history=False).fit(
        pattern, mode="pawley")
    row = next(r for r in result.parameters if r.path == LAM_PATH)
    assert row.stderr is not None and row.stderr > 0
    assert abs(row.value - GAMMA) < 4.0 * row.stderr, (row.value, row.stderr)
    assert abs(start - GAMMA) > 20.0 * row.stderr, row.stderr
    c = next(r for r in result.parameters if r.path == "phases.0.cell.c")
    assert abs(c.value - CELL[2]) < 4.0 * c.stderr


# ------------------------------------------------------------------ refusals

def test_a_writer_refuses_a_modulated_phase():
    """Every foreign writer goes through ``refuse_propagation_vector``: a
    modulated phase written without its modulation would read back plain."""
    from rietx.crystallography.symmetry import refuse_propagation_vector

    with pytest.raises(ValueError, match="carries a modulation"):
        refuse_propagation_vector(_phase(_mod()), "a test format", "it has no slot")
    refuse_propagation_vector(_phase(None), "a test format", "it has no slot")


def test_the_time_of_flight_arm_refuses_a_modulated_phase():
    """The bank builds no satellite rows, so q would be read by nothing."""
    from rietx.model.forward_tof import compile_tof_model
    from tests.test_forward_tof import bank, blank_pattern

    with pytest.raises(ValueError, match="declares a modulation"):
        compile_tof_model(rx.Structure(phases=[_phase(_mod())]), bank(),
                          blank_pattern())


def test_a_setting_change_refuses_a_modulated_phase():
    from rietx.crystallography.setting import _refuse_frame_dependent

    with pytest.raises(ValueError, match="modulation"):
        _refuse_frame_dependent(_phase(_mod()))
    _refuse_frame_dependent(_phase(None))


def test_peak_equations_on_a_modulated_phase_are_refused():
    from rietx.model.forward import _refuse_peak_equations

    phase = _phase(_mod())
    with pytest.raises(ValueError, match="modulation"):
        _refuse_peak_equations(phase, 0, "pawley")


def test_a_wave_in_a_rietveld_stage_is_refused():
    from rietx.schemas.modulation import Wave
    P = rx.Parameter
    w = Wave(kind="displacive", coeff=(1,), cos=(P(value=0.01), P(value=0.0),
                                                 P(value=0.0)),
             sin=(P(value=0.0), P(value=0.0), P(value=0.0)))
    phase = _phase(_mod())
    phase.atoms[0].waves = (w,)
    phase = rx.Phase.model_validate(phase.model_dump())
    with pytest.raises(ValueError, match="N-W6"):
        compile_model(rx.Structure(phases=[phase]), _instrument(), _pattern(),
                      mode="rietveld")
    compile_model(rx.Structure(phases=[phase]), _instrument(), _pattern(),
                  mode="pawley")


def test_the_lambda_family_is_the_help_registrys():
    """The stored form owns the dot-path; ``help.py`` spells it out as a literal
    (the skill's vocabulary walk reads keys), so the two are held equal here."""
    from rietx.help import PARAMETER_HELP
    from rietx.schemas.modulation import LAMBDA_GLOB

    assert LAMBDA_GLOB in PARAMETER_HELP

