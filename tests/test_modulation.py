"""``Phase.modulation`` (WP-2420): a real modulation vector, refined by profile alone.

A phase that declares one gains the satellites of its declared orders as reflection
rows, labelled by order through the forward seam (WP-2380), and the free ones of qx, qy
and qz refine on the declared line as a cell edge does.  No structural model is involved:
a Rietveld stage puts exactly zero on a satellite, as WP-1326 does for a rational k.

Each test turns on something a wrong build gets wrong: a frozen q (its column
identically zero), a moved main reflection, a satellite at the wrong d, a planted
offset not recovered, an input read one way in silence.  Everything is synthetic.
"""
from __future__ import annotations

import re
import time
from fnmatch import fnmatchcase
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest
from pydantic import ValidationError

import rietx as rx
from rietx.crystallography.satellites import satellite_reflections, satellite_rows
from rietx.model.forward import compile_model
from rietx.params.vector import ParameterTable
from rietx.refine import Refinement
from rietx.schemas.modulation import (
    COMPONENTS,
    LINE_COMPONENT_TOL,
    Modulation,
    ModulationVector,
    component_rules,
)

CELL = (4.0, 5.0, 6.0, 90.0, 90.0, 90.0)
LAMBDA = 2.4067
TT = (10.0, 110.0)
GAMMA = 0.31
OUTPUT = Path(__file__).parent / "output"
VECTOR = "phases.0.modulation.vectors.0"
QZ = f"{VECTOR}.qz"


def _mod(gamma=GAMMA, *, vary=True, orders=(1,)):
    return Modulation(
        vectors=[ModulationVector(line="(0,0,γ)",
                                  qz=rx.Parameter(value=gamma, vary=vary))],
        satellite_orders=orders)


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
    a = ModulationVector(line="0,0,g", qz=rx.Parameter(value=0.3))
    b = ModulationVector(line="(0,0,γ)", qz=rx.Parameter(value=0.3))
    assert a.line == b.line == "(0,0,γ)"
    phase = _phase(_mod())
    text = phase.model_dump_json()
    assert rx.Phase.model_validate_json(text).model_dump_json() == text


@pytest.mark.parametrize("value", [0.5, "1/2", 1])
def test_a_value_that_is_no_parameter_is_refused_with_both_ways_out(value):
    """The likeliest slip is a bare number or a fraction: the message names the
    Parameter for a component that refines and the line for one that is exact."""
    with pytest.raises(ValidationError, match="is not a Parameter") as exc:
        ModulationVector(line="(0,0,γ)", qz=value)
    text = str(exc.value)
    assert "vary=True" in text and "(1/2,0,γ)" in text and "propagation_vector" in text


#: line -> the free components given, and (qx, qy, qz) with the letters' values
LINES = [
    ("(0,0,γ)", {"qz": 0.31}, (0.0, 0.0, 0.31), (0.31,)),
    ("(1/2,0,γ)", {"qz": 0.31}, (0.5, 0.0, 0.31), (0.31,)),
    ("(1/3,1/3,γ)", {"qz": 0.31}, (1 / 3, 1 / 3, 0.31), (0.31,)),
    ("(1-γ,0,0)", {"qx": 0.69}, (0.69, 0.0, 0.0), (0.31,)),
    ("(α,α,0)", {"qx": 0.23}, (0.23, 0.23, 0.0), (0.23,)),
    ("(1/3-α,α,0)", {"qx": 0.23}, (0.23, 1 / 3 - 0.23, 0.0), (1 / 3 - 0.23,)),
    ("(α,2α,1/2)", {"qx": 0.23}, (0.23, 0.46, 0.5), (0.23,)),
    ("(α,β,0)", {"qx": 0.3, "qy": 0.1}, (0.3, 0.1, 0.0), (0.3, 0.1)),
    ("(α+β,α,0)", {"qx": 0.3, "qy": 0.1}, (0.3, 0.1, 0.0), (0.1, 0.2)),
    ("(α,β,1-α-β)", {"qx": 0.3, "qy": 0.1}, (0.3, 0.1, 0.6), (0.3, 0.1)),
]


@pytest.mark.parametrize("line, free, q, letters", LINES, ids=[r[0] for r in LINES])
def test_the_line_gives_every_component_that_is_not_free(line, free, q, letters):
    """All three are stored, each the value itself, whatever the line's spelling: on
    ``(1-γ,0,0)`` it is ``qx`` that is given, and γ comes out of it."""
    vec = ModulationVector(line=line, **{n: rx.Parameter(value=v) for n, v in free.items()})
    stored = tuple(getattr(vec, n).value for n in COMPONENTS)
    assert stored == pytest.approx(q, abs=1e-15)
    assert vec.q() == pytest.approx(q, abs=1e-15)
    assert vec.values() == pytest.approx(letters, abs=1e-15)
    # the superspace line at those letters is the same vector, by its own arithmetic
    superspace = vec.vector()
    assert (np.array(superspace.rational, dtype=float)
            + np.array(vec.values()) @ np.array(superspace.free)) == pytest.approx(q, abs=1e-15)
    text = vec.model_dump_json()
    assert ModulationVector.model_validate_json(text).model_dump_json() == text
    # the three written back in full are what the line gives, so they are accepted
    ModulationVector(line=line, **{n: rx.Parameter(value=v)
                                   for n, v in zip(COMPONENTS, q, strict=True)})


@pytest.mark.parametrize("line, given, names", [
    ("(1/2,0,γ)", {"qx": 0.3, "qz": 0.31}, ["(1/2,0,γ)", "qx at exactly 1/2", "qx = 0.3"]),
    ("(0,0,γ)", {"qy": 0.1, "qz": 0.31}, ["(0,0,γ)", "qy at exactly 0", "qy = 0.1"]),
    ("(α,α,0)", {"qx": 0.3, "qy": 0.2}, ["(α,α,0)", "qy = qx", "qx = 0.3", "qy = 0.2"]),
    ("(1/3-α,α,0)", {"qx": 0.3, "qy": 0.2}, ["qy = 1/3 - qx", "qx = 0.3", "qy = 0.2"]),
])
def test_a_component_that_contradicts_the_line_is_refused_naming_both(line, given, names):
    with pytest.raises(ValidationError) as exc:
        ModulationVector(line=line, **{n: rx.Parameter(value=v) for n, v in given.items()})
    text = str(exc.value)
    assert all(n in text for n in names), text


@pytest.mark.parametrize("fraction", ["1/3", "2/3", "1/6", "5/6", "1/12"])
def test_five_typed_decimals_are_read_as_the_lines_fraction(fraction):
    """0.33333 typed for 1/3 is no contradiction, and the fit uses the fraction.
    0.3333 is one: LINE_COMPONENT_TOL sits between the two misses."""
    exact = float(Fraction(fraction))

    def vector(typed):
        return ModulationVector(line=f"({fraction},0,γ)", qx=rx.Parameter(value=typed),
                                qz=rx.Parameter(value=0.31))

    vec = vector(round(exact, 5))
    assert vec.q()[0] == exact
    phase = _phase(Modulation(vectors=[vec], satellite_orders=(1,)))
    assert _values(rx.Structure(phases=[phase]), _instrument())[f"{VECTOR}.qx"] == exact
    with pytest.raises(ValidationError, match=f"at exactly {fraction}"):
        vector(round(exact, 4))
    misses = [abs(exact - round(exact, n)) for n in (5, 4)]
    assert 6 * misses[0] < LINE_COMPONENT_TOL < misses[1] / 1.6


@pytest.mark.parametrize("line, const, factor, decimals, refused", [
    ("(1/3+α,α,0)", -1 / 3, 1.0, 5, False),
    ("(α,2α,0)", 0.0, 2.0, 5, False),
    ("(α,1/3-2α,0)", 1 / 3, -2.0, 5, False),
    ("(α,1/3+3α,0)", 1 / 3, 3.0, 5, False),
    # a pair misses by exactly 2e-5 here, so a tolerance of 2e-5 leaves it to round-off
    ("(α,4α,0)", 0.0, 4.0, 5, False),
    ("(α,2α,0)", 0.0, 2.0, 4, True),
])
def test_a_rounded_tied_component_is_read_or_refused_by_name(line, const, factor, decimals,
                                                             refused):
    """Both components of one q, each rounded: five decimals always pass up to a factor of
    3, whose worst miss is (3 + 1) half units of the fifth decimal.  Four need not."""
    free, tied = "qx", "qy"
    said = []
    for q in np.random.default_rng(1).uniform(0.05, 0.45, 300):
        given = {free: round(q, decimals), tied: round(const + factor * q, decimals)}
        try:
            ModulationVector(line=line, **{n: rx.Parameter(value=v) for n, v in given.items()})
        except ValueError as exc:
            said.append(str(exc))
    assert bool(said) == refused
    assert all(f"makes {tied}" in s for s in said)


@pytest.mark.parametrize("line, given, missing", [
    ("(0,0,γ)", (), "qz is missing"), ("(α,β,0)", ("qx",), "qy is missing"),
    ("(α,β,0)", (), "qx and qy are missing"), ("(α,α,0)", ("qy",), "qx is missing")])
def test_a_missing_free_component_is_named(line, given, missing):
    with pytest.raises(ValidationError, match=missing):
        ModulationVector(line=line, **{n: rx.Parameter(value=0.3) for n in given})


def test_a_second_vector_is_refused_by_name_both_ways():
    v = ModulationVector(line="(0,0,γ)", qz=rx.Parameter(value=0.3))
    with pytest.raises(ValidationError, match="MODULATION_MORE_THAN_ONE_VECTOR"):
        Modulation(vectors=[v, v], satellite_orders=(1,))
    with pytest.raises(ValidationError, match="MODULATION_MORE_THAN_ONE_VECTOR"):
        ModulationVector(line="(α,0,0)(0,β,0)", qx=rx.Parameter(value=0.3))


def test_the_vectors_are_stored_as_a_list():
    """One vector today, in the list a second one will join without a new format."""
    mod = Modulation(vectors=ModulationVector(
        line="(0,0,γ)", qz=rx.Parameter(value=0.3)), satellite_orders=1)
    assert isinstance(mod.vectors, list) and len(mod.vectors) == 1
    assert isinstance(mod.model_dump()["vectors"], list)
    assert mod.vector is mod.vectors[0]


def test_the_satellite_orders_have_no_default():
    v = ModulationVector(line="(0,0,γ)", qz=rx.Parameter(value=0.3))
    with pytest.raises(ValidationError, match=r"satellite_orders is required.*\(1, 2\)"):
        Modulation(vectors=[v])
    for bad in ((0,), (), (-1,), (1.5,), (True,), None):
        with pytest.raises(ValidationError, match="positive integers"):
            Modulation(vectors=[v], satellite_orders=bad)
    assert Modulation(vectors=[v], satellite_orders=(2, 1, 2)).satellite_orders == (1, 2)


def test_nothing_about_what_is_modulated_can_be_stored():
    """The ruling covers the vector alone (#678): the form of a wave is not decided,
    so no field holds one and an unknown key is refused."""
    assert set(Modulation.model_fields) == {"vectors", "satellite_orders"}
    assert set(ModulationVector.model_fields) == {"line", "qx", "qy", "qz"}
    stored = _mod().model_dump()
    with pytest.raises(ValidationError, match="t0"):
        Modulation.model_validate({**stored, "t0": "0"})


def test_a_modulation_beside_a_propagation_vector_is_refused_by_name():
    with pytest.raises(ValidationError, match="MODULATION_WITH_PROPAGATION_VECTOR") as exc:
        _phase(_mod(), k=(0, 0, "1/2"))
    # keeping one or the other is no fix for a phase that has both
    assert "really has both cannot be fitted whole yet" in str(exc.value)


# ------------------------------------------------------- the rows at a real q

def test_the_rows_are_satellite_rows_labelled_by_order():
    """The satellite rows are ``satellite_rows``' at the declared q, and the
    seam labels each by its order; the nuclear contribution is zero on them."""
    mod = _mod(orders=(1, 2))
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


def test_a_moved_component_moves_the_satellites_and_no_main_reflection():
    """The positive arm against a frozen q: at qz + δ every satellite's d is
    1/|G*(H + m q(qz + δ))| and every main reflection's d is bit-identical."""
    instrument = _instrument()
    structure = rx.Structure(phases=[_phase(_mod())])
    model = compile_model(structure, instrument, _pattern(), mode="pawley")
    values = _values(structure, instrument)
    assert values[QZ] == GAMMA
    cp = model.phases[0]
    sat = cp.reflections.is_satellite
    lams = model.line_lambdas(values)
    d_a, _ = model._cell_block(cp, _cell(values), lams, values=values)
    moved = dict(values)
    moved[QZ] = GAMMA + 0.004
    d_b, _ = model._cell_block(cp, _cell(values), lams, values=moved)
    assert np.array_equal(d_a[~sat], d_b[~sat])
    hklm = cp.reflections.hklm[sat].astype(np.float64)
    index = hklm[:, :3] + hklm[:, 3:4] * np.array([0.0, 0.0, GAMMA + 0.004])
    a, b, c = CELL[:3]
    want = 1.0 / np.sqrt((index[:, 0] / a) ** 2 + (index[:, 1] / b) ** 2
                         + (index[:, 2] / c) ** 2)
    assert np.allclose(d_b[sat], want, rtol=1e-13, atol=0.0)
    assert not np.allclose(d_a[sat], d_b[sat])


def test_a_half_gives_the_rational_k_paths_positions():
    """At qz = 0.5 with |m| = 1 the satellites sit where WP-1326's sit at
    k = (0, 0, 1/2): two independent paths, one set of positions."""
    model = compile_model(rx.Structure(phases=[_phase(_mod(0.5))]), _instrument(),
                          _pattern(), mode="pawley")
    refl = model.phases[0].reflections
    ref = satellite_reflections("P m m m", CELL, LAMBDA, TT[1],
                                (0, 0, Fraction(1, 2)), two_theta_min=TT[0])
    got = np.unique(np.round(refl.d[refl.is_satellite], 10))
    want = np.unique(np.round(ref.d, 10))
    # the compile's window is a little wider than the pattern's, so it may add rows
    # past either end and none between
    assert np.array_equal(got[(got >= want[0]) & (got <= want[-1])], want)


def test_every_preset_cell_stage_frees_the_vector_with_the_cell():
    table = ParameterTable(rx.Structure(phases=[_phase(_mod())]), _instrument())
    assert QZ in [e.path for e in table.entries]
    from rietx.strategy.staged import RENAMED_PRESETS, RefinementPlan

    presets = [getattr(RefinementPlan, n) for n, f in vars(RefinementPlan).items()
               if isinstance(f, classmethod) and not n.startswith("_")
               and n not in RENAMED_PRESETS]     # an old name raises (WP-2358)
    cells = []
    for preset in presets:
        try:
            cells += [s for s in preset().stages if s.name == "cell"]
        except TypeError:       # a constructor that needs an argument is no preset
            continue
    assert len(cells) >= 7
    for stage in cells:
        assert any(fnmatchcase(QZ, g) for g in stage.turn_on), stage


def _planted(gamma_true=GAMMA, seed=7, mod=None):
    """A synthetic pattern drawn by the model at a known q, with Poisson noise."""
    instrument = _instrument()
    truth = rx.Structure(phases=[_phase(mod or _mod(gamma_true))])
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


@pytest.mark.parametrize("offset", [+0.003, -0.006])
def test_pawley_recovers_a_planted_q_offset(offset):
    """The acceptance's positive arm: from hundreds of esd either side, the fit lands
    on the planted q, with an esd, and on the planted cell."""
    start = GAMMA + offset
    ref = Refinement(rx.Structure(phases=[_phase(_mod(start))]), _instrument(),
                     history=False)
    result = ref.fit(_planted(), mode="pawley", plan="mccusker_default")
    row = next(r for r in result.parameters if r.path == QZ)
    assert row.stderr is not None and row.stderr > 0
    assert abs(row.value - GAMMA) < 4.0 * row.stderr, (row.value, row.stderr)
    assert abs(offset) > 100.0 * row.stderr, row.stderr
    c = next(r for r in result.parameters if r.path == "phases.0.cell.c")
    assert abs(c.value - CELL[2]) < 4.0 * c.stderr
    text = ref.summary(deliverable="cell")
    assert QZ in text and "minimum this fit found" in text
    from rietx.viz.plots import plot_result

    OUTPUT.mkdir(parents=True, exist_ok=True)
    plot_result(result, path=OUTPUT / f"modulation_planted_{offset:+.3f}.png")


def test_a_preset_plan_leaves_a_fixed_vector_fixed():
    """``vary=False`` is a choice the caller made, as on a cell length (WP-2341)."""
    start = GAMMA + 0.003
    ref = Refinement(rx.Structure(phases=[_phase(_mod(start, vary=False))]),
                     _instrument(), history=False)
    result = ref.fit(_planted(), mode="pawley", plan="mccusker_default")
    qz = ref.fitted_structure.phases[0].modulation.vectors[0].qz
    assert qz.value == start
    from rietx.viz.plots import plot_result

    OUTPUT.mkdir(parents=True, exist_ok=True)
    plot_result(result, path=OUTPUT / "modulation_held_off.png")


def _on(line, orders=(1,), **free):
    return Modulation(vectors=[ModulationVector(
        line=line, **{n: rx.Parameter(value=v, vary=True) for n, v in free.items()})],
        satellite_orders=orders)


@pytest.mark.parametrize("line, free, tied, exact", [
    ("(1/2,0,γ)", {"qz": 0.31}, {}, {"qx": 0.5, "qy": 0.0}),
    ("(1-γ,0,0)", {"qx": 0.69}, {}, {"qy": 0.0, "qz": 0.0}),
    ("(α,α,0)", {"qx": 0.23}, {"qy": ("qx", 1.0, 0.0)}, {"qz": 0.0}),
    ("(1/3-α,α,0)", {"qx": 0.23}, {"qy": ("qx", -1.0, 1 / 3)}, {"qz": 0.0}),
    ("(α+β,α,0)", {"qx": 0.3, "qy": 0.1}, {}, {"qz": 0.0}),
])
def test_the_table_lists_all_three_free_tied_or_locked(line, free, tied, exact):
    """As a tetragonal cell lists a, b and c: a free one can be set and refined, a tied
    one names its source, and an exact one is locked at the line's fraction."""
    ref = Refinement(rx.Structure(phases=[_phase(_on(line, **free))]), _instrument(),
                     history=False)
    rows = {r.path.rsplit(".", 1)[1]: r for r in ref.parameters()
            if r.path.startswith(VECTOR)}
    assert set(rows) == set(COMPONENTS)
    assert {n for n, r in rows.items() if r.refinable} == set(free)
    for n, (source, coeff, const) in tied.items():
        assert rows[n].tie is not None and f"{VECTOR}.{source}" in rows[n].held_because
        assert rows[n].value == pytest.approx(coeff * rows[source].value + const, abs=1e-15)
    for n, value in exact.items():
        assert rows[n].locked and rows[n].value == value
    # freeing the whole family frees the free ones alone
    ref.set_vary(f"{VECTOR}.q*", True)
    assert {r.path for r in ref.parameters() if r.free and r.path.startswith(VECTOR)} == {
        f"{VECTOR}.{n}" for n in free}


def test_setting_a_component_moves_the_tied_one_and_refuses_the_rest():
    ref = Refinement(rx.Structure(phases=[_phase(_on("(1/3-α,α,1/2)", qx=0.23))]),
                     _instrument(), history=False)
    ref.set_values({f"{VECTOR}.qx": 0.21})
    vec = ref.structure.phases[0].modulation.vectors[0]
    assert (vec.qx.value, vec.qz.value) == (0.21, 0.5)
    assert vec.qy.value == pytest.approx(1 / 3 - 0.21, abs=1e-15)
    with pytest.raises(ValueError, match=r"qy' follows '.*qx' as an affine tie"):
        ref.set_values({f"{VECTOR}.qy": 0.1})
    with pytest.raises(ValueError, match="structurally fixed"):
        ref.set_values({f"{VECTOR}.qz": 0.4})


@pytest.mark.parametrize("line, free, symbol", [
    ("(1-γ,0,0)", {"qx": 0.69}, "P m m m"), ("(α,α,0)", {"qx": 0.23}, "P m m m"),
    ("(1/3-α,α,0)", {"qx": 0.23}, "P -1"), ("(α+β,α,0)", {"qx": 0.3, "qy": 0.11}, "P -1"),
    ("(1/2,0,γ)", {"qz": 0.31}, "P m m m")])
def test_the_rows_of_any_line_sit_at_the_stored_q(line, free, symbol):
    """At the start and after a move, every row's d is 1/|H + m·q| with q the three
    listed values.  A tied component left behind, or an exact one that moved, fails."""
    structure = rx.Structure(phases=[_phase(_on(line, **free), symbol=symbol)])
    instrument = _instrument()
    model = compile_model(structure, instrument, _pattern(), mode="pawley")
    table = ParameterTable(structure, instrument)
    cp = model.phases[0]
    hklm = cp.reflections.hklm.astype(np.float64)
    for shift in (0.0, 0.004):
        for e in table.entries:
            if e.path in {f"{VECTOR}.{n}" for n in free}:
                e.value += shift
        table.refresh_ties()
        values = {e.path: e.value for e in table.entries}
        q = np.array([values[f"{VECTOR}.{n}"] for n in COMPONENTS])
        d, _ = model._cell_block(cp, _cell(values), model.line_lambdas(values),
                                 values=values)
        g = (hklm[:, :3] + hklm[:, 3:4] * q) / np.array(CELL[:3])
        assert np.allclose(d, 1.0 / np.linalg.norm(g, axis=1), rtol=1e-13, atol=0.0)
        if shift == 0.0:
            assert np.allclose(d, cp.reflections.d, rtol=1e-12, atol=0.0)


def test_pawley_refines_the_component_itself_and_carries_the_tied_one(tmp_path):
    """``(1/2-α,α,0)`` from +0.003 away: ``qx`` lands on the planted value, ``qy`` is
    1/2 - qx with the same esd, and ``qz`` stays exactly 0.  The summary, the stored
    project and the undone fit all show the same three."""
    true = 0.23
    instrument = _instrument()
    line = "(1/2-α,α,0)"
    data = _planted(mod=_on(line, qx=true))
    ref = Refinement(rx.Structure(phases=[_phase(_on(line, qx=true + 0.003))]),
                     instrument, history=tmp_path / "h.jsonl")
    result = ref.fit(data, mode="pawley", plan="mccusker_default")
    rows = {r.path: r for r in result.parameters if r.path.startswith(VECTOR)}
    qx, qy = rows[f"{VECTOR}.qx"], rows[f"{VECTOR}.qy"]
    assert qx.stderr and abs(qx.value - true) < 4.0 * qx.stderr, (qx.value, qx.stderr)
    assert 0.003 > 100.0 * qx.stderr
    assert qy.value == pytest.approx(0.5 - qx.value, abs=1e-15)
    assert qy.stderr == pytest.approx(qx.stderr, rel=1e-9)
    assert qx.vary and not qy.vary
    vec = ref.fitted_structure.phases[0].modulation.vectors[0]
    assert (vec.qx.value, vec.qy.value, vec.qz.value) == (qx.value, qy.value, 0.0)
    text = ref.summary(deliverable="cell")
    assert f"{VECTOR}.qx:" in text
    assert next(ln for ln in text.splitlines() if f"{VECTOR}.qy:" in ln).endswith("(tied)")
    from rietx.viz.plots import plot_result

    OUTPUT.mkdir(parents=True, exist_ok=True)
    plot_result(result, path=OUTPUT / "modulation_planted_tied.png")
    # a stored structure opens with the same three values
    stored = rx.Structure.model_validate_json(ref.fitted_structure.model_dump_json())
    assert stored.phases[0].modulation == ref.fitted_structure.phases[0].modulation
    # and the history reopened from disk holds them
    again = Refinement.from_node(rx.RefinementTree.load(tmp_path / "h.jsonl"), "head")
    assert again.structure.phases[0].modulation.vectors[0].q() == pytest.approx(
        [qx.value, qy.value, 0.0], abs=1e-15)


def test_an_edit_in_place_that_leaves_the_line_is_refused_by_table_and_compile():
    """An assignment to ``.value`` runs no validator of the vector, so the table and the
    compile ask again: read in silence, the tied ``qy`` would be rebuilt from ``qx``."""
    structure = rx.Structure(phases=[_phase(_on("(α,α,0)", qx=0.23))])
    structure.phases[0].modulation.vectors[0].qx.value = 0.25
    with pytest.raises(ValueError, match=r"vectors\.0: the line \(α,α,0\) makes qy = qx"):
        ParameterTable(structure, _instrument())
    with pytest.raises(ValueError, match="makes qy = qx"):
        compile_model(structure, _instrument(), _pattern(), mode="pawley")
    structure.phases[0].modulation.vectors[0].qy.value = 0.25
    assert _values(structure, _instrument())[f"{VECTOR}.qy"] == 0.25


def test_a_draft_that_stored_lambdas_is_refused_naming_the_fields():
    """No release and no commit of ``main`` ever stored ``lambdas``, so nothing is
    migrated: the message lists what the vector holds now."""
    with pytest.raises(ValidationError, match="no field 'lambdas'.*'qx', 'qy', 'qz'"):
        ModulationVector.model_validate({"line": "(0,0,γ)", "lambdas": [{"value": 0.31}]})


def test_a_joint_fit_shares_one_tied_vector():
    """Two patterns of one phase on ``(1/2-α,α,0)``: one ``qx``, refined on both."""
    true, line = 0.23, "(1/2-α,α,0)"
    data = [_planted(mod=_on(line, qx=true), seed=s) for s in (3, 4)]
    result = rx.refine_joint(
        data, rx.Structure(phases=[_phase(_on(line, qx=true + 0.003))]),
        [_instrument(), _instrument()], mode="pawley", plan="mccusker_default")
    rows = {r.path: r for r in result.parameters if ".modulation." in r.path}
    assert {p.rsplit(".", 1)[1] for p in rows} == {"qx", "qy"}, sorted(rows)
    qx, qy = (next(r for p, r in rows.items() if p.endswith(n)) for n in ("qx", "qy"))
    assert qx.stderr and abs(qx.value - true) < 4.0 * qx.stderr
    assert qy.value == pytest.approx(0.5 - qx.value, abs=1e-15)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for h in range(2):
        result.for_pattern(h).plot(path=str(OUTPUT / f"modulation_joint_tied_p{h}.png"))


def test_a_series_carries_the_tied_vector_from_pattern_to_pattern():
    line, true = "(1/2-α,α,0)", (0.230, 0.231)
    data = [_planted(mod=_on(line, qx=t), seed=5 + i) for i, t in enumerate(true)]
    series = rx.SequentialRefinement(
        rx.Structure(phases=[_phase(_on(line, qx=true[0] + 0.002))]), _instrument())
    series.fit(data, mode="pawley", plan="mccusker_default")
    for t, structure in zip(true, series.fitted_structures.values(), strict=True):
        vec = structure.phases[0].modulation.vectors[0]
        assert abs(vec.qx.value - t) < 1e-4, (vec.qx.value, t)
        assert vec.qy.value == pytest.approx(0.5 - vec.qx.value, abs=1e-15)
        assert vec.qz.value == 0.0
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for i, result in enumerate(series.results_):
        result.plot(path=str(OUTPUT / f"modulation_series_tied_p{i}.png"))


def test_a_series_started_from_a_fit_keeps_a_tie_on_the_vector():
    """A tie lives in no model, so the series declares it again on every pattern."""
    from rietx.schemas.plan import PlanSpec
    from rietx.strategy.staged import resolve_plan

    spec = PlanSpec.from_plan(resolve_plan("mccusker_default", "pawley", None))
    next(s for s in spec.stages if s.name == "cell").turn_on.append("vars.*")
    ref = Refinement(rx.Structure(phases=[_phase(_mod(0.311))]), _instrument(),
                     history=False)
    ref.add_variable("g", 0.311, vary=True)
    ref.tie(QZ, "vars.g")
    ref.fit(_planted(), mode="pawley", plan=spec.to_plan())
    true = (GAMMA, 0.3105)
    series = rx.SequentialRefinement(ref)
    fitted = series.fit([_planted(t, seed=7 + i) for i, t in enumerate(true)],
                        mode="pawley", plan=spec.to_plan())
    for t, entry, structure in zip(true, fitted.entries, series.fitted_structures.values(), strict=True):
        rows = {r.path: r for r in entry.parameters}
        assert rows[QZ].value == rows["vars.g"].value
        assert abs(rows[QZ].value - t) < 4.0 * rows[QZ].stderr
        assert structure.phases[0].modulation.vectors[0].qz.value == rows[QZ].value
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for i, result in enumerate(series.results_):
        result.plot(path=str(OUTPUT / f"modulation_series_from_fit_p{i}.png"))
    # and the refusal at the call reads the fit it was started from
    with pytest.raises(ValueError, match="refine_sequential: phase.*declare a modulation"):
        rx.refine_sequential([_planted()] * 2, ref, mode="lebail")


@pytest.mark.parametrize("line, orders, start, onto", [
    ("(0,0,γ)", (1,), {"qz": 0.31}, {"qz": 1.0}),
    ("(0,0,γ)", (1,), {"qz": 0.31}, {"qz": 0.0}),
    ("(0,0,γ)", (2,), {"qz": 0.31}, {"qz": 0.5}),
    ("(α,α,0)", (1,), {"qx": 0.23}, {"qx": 1.0}),
])
def test_set_values_refuses_a_q_on_the_lattice_before_it_is_recorded(
        tmp_path, line, orders, start, onto):
    """Recorded, the node could not be read back, so the whole history was refused."""
    ref = Refinement(rx.Structure(phases=[_phase(_on(line, orders, **start))]),
                     _instrument(), history=tmp_path / "h.jsonl")
    ref.fit(_planted(mod=_on(line, orders, **start)), mode="pawley",
            plan="mccusker_default")     # the tree exists from the first fit
    ref.set_values({f"{VECTOR}.{n}": v + 0.01 for n, v in start.items()})
    nodes = len(ref.history.nodes)
    with pytest.raises(ValueError, match="on a main reflection"):
        ref.set_values({f"{VECTOR}.{n}": v for n, v in onto.items()})
    assert len(ref.history.nodes) == nodes
    vec = ref.structure.phases[0].modulation.vectors[0]
    for n, v in start.items():
        assert getattr(vec, n).value == v + 0.01
    ref.set_values({f"{VECTOR}.{n}": v for n, v in start.items()})
    again = Refinement.from_node(rx.RefinementTree.load(tmp_path / "h.jsonl"), "head")
    assert again.structure.phases[0].modulation == ref.structure.phases[0].modulation


def test_a_history_holding_a_q_on_the_lattice_opens_and_the_fit_refuses_it(tmp_path):
    """Other routes store one (a variable the component is tied to), and a saved file
    opens: what refuses that q is the next compile, by name."""
    ref = Refinement(rx.Structure(phases=[_phase(_mod())]), _instrument(),
                     history=tmp_path / "h.jsonl")
    data = _planted()
    ref.fit(data, mode="pawley", plan="mccusker_default")
    ref.structure.phases[0].modulation.vectors[0].qz.value = 1.0
    ref.set_vary(["phases.0.scale"], True)
    again = Refinement.from_node(rx.RefinementTree.load(tmp_path / "h.jsonl"), "head")
    assert again.structure.phases[0].modulation.vectors[0].qz.value == 1.0
    with pytest.raises(ValueError, match="on a main reflection"):
        again.fit(data, mode="pawley", plan="mccusker_default")
    again.set_values({f"{VECTOR}.qz": 0.31})


def test_the_gui_refuses_a_q_on_the_lattice_in_the_preview_and_the_edit(tmp_path):
    """Both answer in ``set_values``' sentence, and the project saves and opens after."""
    from rietx.gui import GuiSession, preview
    from rietx.gui.session import GuiError
    from tests.test_project import _write_xye

    project = rx.Project.create(
        tmp_path / "m.rex", pattern=_write_xye(tmp_path / "m.xye", _planted()),
        structure=rx.Structure(phases=[_phase(_mod())]), instrument=_instrument(),
        mode="pawley")
    project.fit(plan="mccusker_default")
    onto = {"values": {f"{VECTOR}.qz": 1.0}}
    session = GuiSession(project, state_dir=tmp_path / "state")
    with pytest.raises(GuiError, match="on a main reflection"):
        preview.evaluate(project, onto)
    with pytest.raises(GuiError, match="on a main reflection"):
        session.params_patch(onto)
    session.params_patch({"values": {f"{VECTOR}.qz": 0.3}})
    session.project_save()
    session.close()
    again = rx.Project.open(tmp_path / "m.rex")
    assert again.refinement.structure.phases[0].modulation.vectors[0].qz.value == 0.3


def test_a_null_component_is_left_out_and_a_tied_one_is_the_lines():
    """The schema publishes ``null`` as the default of a component that may be left out."""
    vec = ModulationVector.model_validate(
        {"line": "(α,α,0)", "qx": {"value": 0.23}, "qy": None, "qz": None})
    assert vec.q() == pytest.approx([0.23, 0.23, 0.0], abs=0.0)
    with pytest.raises(ValidationError, match="qx is missing"):
        ModulationVector.model_validate({"line": "(α,α,0)", "qx": None})
    ref = Refinement(rx.Structure(phases=[_phase(_on("(α,α,0)", qx=0.23))]),
                     _instrument(), history=False)
    with pytest.raises(ValueError, match="the line of its modulation outranks a user tie"):
        ref.tie(f"{VECTOR}.qy", f"{VECTOR}.qx")
    with pytest.raises(ValueError, match="tied by the line of its modulation, not by this"):
        ref.untie(f"{VECTOR}.qy")


def test_the_stored_line_reads_back_as_itself():
    """``(β,α+β,α)`` was stored under a label that a reload spelled another way."""
    entries = ("0", "1/2", "α", "β", "-α", "α+β", "α-β", "2α+β", "1/3-β", "β-α")
    for line in {f"({x},{y},{z})" for x in entries for y in entries for z in entries}:
        try:
            free = [n for n, r in component_rules(line).items() if r is None]
            vec = ModulationVector(line=line, **{
                n: rx.Parameter(value=0.2 + 0.07 * i) for i, n in enumerate(free)})
        except ValueError:
            continue    # no letter, or not a line
        again = ModulationVector.model_validate_json(vec.model_dump_json())
        assert again == vec, line


def test_the_gui_words_and_moves_the_tied_component():
    """The panel's cause for a held component names the line, and a value typed with its
    limits moves the tied one along, as it moves ``b`` with ``a``."""
    from rietx.gui.session import _limit_and_restraint_edit
    from rietx.gui.symmetry import held_causes

    ref = Refinement(rx.Structure(phases=[_phase(_on("(1/3-α,α,1/2)", qx=0.23))]),
                     _instrument(), history=False)
    causes = held_causes(ref.structure)
    line = ref.structure.phases[0].modulation.vector.line
    assert causes[f"{VECTOR}.qy"].endswith(f"on the line {line}, so qy = 1/3 - qx")
    assert "qz is exactly 1/2" in causes[f"{VECTOR}.qz"]
    assert f"{VECTOR}.qx" not in causes
    qx = f"{VECTOR}.qx"
    structure, _ = _limit_and_restraint_edit(ref, {qx: [0.2, 0.25]}, {}, {qx: 0.21})
    vec = structure.phases[0].modulation.vectors[0]
    assert (vec.qx.value, vec.qx.min, vec.qx.max) == (0.21, 0.2, 0.25)
    assert vec.qy.value == pytest.approx(1 / 3 - 0.21, abs=1e-15)


# ------------------------------------------------------------------ refusals

@pytest.mark.parametrize("write", [
    pytest.param(lambda s, p: rx.write_topas_inp(s, p), id="topas"),
    pytest.param(lambda s, p: rx.write_topas_inp(s, p, p1_expand=True), id="topas-p1"),
    pytest.param(lambda s, p: rx.write_topas_inp(
        s, p, instrument=_instrument(), pattern=_pattern()), id="topas-pattern"),
    pytest.param(lambda s, p: rx.write_fullprof_pcr(s, p, instrument=_instrument()),
                 id="fullprof"),
    pytest.param(lambda s, p: rx.write_gsas_exp(s, p), id="gsas"),
    pytest.param(lambda s, p: rx.write_gsas2_phase_cif(s, p), id="gsas2"),
    pytest.param(lambda s, p: s.to_cif(p), id="cif"),
])
def test_every_structure_writer_refuses_a_modulated_phase(write, tmp_path):
    """Written without its modulation, the phase would read back with no satellite."""
    path = tmp_path / "out"
    with pytest.raises(ValueError, match="declares a modulation"):
        write(rx.Structure(phases=[_phase(_mod())]), path)
    assert not path.exists()
    write(rx.Structure(phases=[_phase(None)]), path)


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


@pytest.mark.parametrize("mode", ["rietveld", "lebail"])
def test_only_pawley_intensities_fit_a_modulated_phase(mode):
    """The likeliest slip is ``fit``'s default mode: from the structure a satellite is
    zero, so the fit converged with q listed as refined at its start value.  Le Bail
    ended 2 to 11 esd from a planted q, on the side it started from, and said nothing.
    Each entry point refuses before any work, naming itself."""
    from rietx.strategy.staged import Stage

    def ref():
        return Refinement(rx.Structure(phases=[_phase(_mod())]), _instrument(),
                          history=False)

    stage = Stage("cell", ["phases.*.cell.*"])
    for verb, call in (
            ("fit", lambda: ref().fit(_pattern(), mode=mode)),
            ("run_stage", lambda: ref().run_stage(_pattern(), stage, mode=mode)),
            ("evaluate", lambda: ref().evaluate(_pattern(), mode=mode))):
        with pytest.raises(ValueError, match=f"^{verb}: .*mode='pawley'"):
            call()
    with pytest.raises(ValueError, match="^suggest: "):
        ref().suggest(_pattern(), mode=mode)
    for verb, call in (("predict", lambda: ref().predict(np.arange(10.0, 60.0, 0.05))),
                       ("reflection_table", lambda: ref().reflection_table(_pattern())),
                       ("reflection_table", lambda: ref().reflection_table(
                           mode=mode, two_theta_limits=(10.0, 60.0)))):
        with pytest.raises(ValueError, match=f"^{verb}: "):
            call()


def test_a_step_is_not_replayed_without_its_satellites():
    """``replay`` drew the first step of a structure-mode history, every satellite zero."""
    from rietx.refine import replay

    data = _planted()
    ref = Refinement(rx.Structure(phases=[_phase(_mod())]), _instrument())
    ref.fit(data, mode="pawley", plan="mccusker_default")
    node = ref.history[ref.history.head]
    assert replay(ref.history, node.id, data).statistics.rwp == pytest.approx(
        node.metrics.statistics.rwp, rel=1e-3)
    node.state.mode = "rietveld"
    with pytest.raises(ValueError, match=f"^replay: .*Step '{node.id}' was recorded in mode='riet"):
        replay(ref.history, node.id, data)


@pytest.mark.parametrize("mode", ["rietveld", "lebail"])
def test_a_series_is_refused_at_the_call(mode, monkeypatch):
    """Not at the first pattern, whose refusal names that fit and not the series."""
    monkeypatch.setattr(Refinement, "fit", lambda *a, **k: pytest.fail("a fit began"))
    with pytest.raises(ValueError, match="^refine_sequential: .*mode='pawley'"):
        rx.refine_sequential([_pattern(), _pattern()],
                             rx.Structure(phases=[_phase(_mod())]), _instrument(), mode=mode)


def test_a_series_whose_hook_marks_the_phase_pawley_runs():
    """The hook can put the model right, so with one each pattern's fit asks."""
    def prepare(index, data, structure, instrument):
        structure.phases[0].intensities = "pawley"

    series = rx.refine_sequential([_planted(), _planted(seed=8)],
                                  rx.Structure(phases=[_phase(_mod(GAMMA + 0.001))]),
                                  _instrument(), plan="mccusker_default", prepare=prepare)
    assert [e.status for e in series.entries] == ["converged"] * 2


# ------------------------------------------------- the GUI refuses before a run

@pytest.fixture
def gui(tmp_path):
    """A session over a Pawley fit of the planted pattern, its mode then set in
    the document, as a project made in python can hold it."""
    from rietx.gui import GuiSession
    from tests.test_project import _write_xye

    sessions = []

    def open_(mode):
        project = rx.Project.create(
            tmp_path / "m.rex", pattern=_write_xye(tmp_path / "m.xye", _planted()),
            structure=rx.Structure(phases=[_phase(_mod())]), instrument=_instrument(),
            mode="pawley")
        project.fit(plan="mccusker_default")
        project.doc.mode = mode
        project.save()
        sessions.append(GuiSession(project, state_dir=tmp_path / "state"))
        return sessions[-1]

    yield open_
    for session in sessions:
        session.close()


def _gui_refusal(call, code=None):
    from rietx.gui.session import GuiError

    with pytest.raises(GuiError, match="phase 'M' has a modulation.*awley") as caught:
        call()
    if code is not None:
        assert caught.value.code == code


def test_le_bail_beside_pawley_offers_rietveld_only_to_a_phase_that_can_take_it():
    """A modulated phase cannot be switched to Rietveld, so nothing says to."""
    from rietx.gui.method import conflict

    def refusal(*phases):
        marked = [ph.model_copy(update={"name": f"P{i}", "intensities": "pawley"})
                  for i, ph in enumerate(phases)]
        return conflict(rx.Structure(phases=marked), "lebail")

    plain, modulated = _phase(), _phase(_mod())
    assert refusal(plain).endswith("fits it by Pawley, or switch it to Rietveld first")
    for phases in ((modulated,), (plain, modulated)):
        text = refusal(*phases)
        assert "do not mix" in text and text.endswith("fits it by Pawley")


@pytest.mark.parametrize("mode", ["rietveld", "lebail"])
def test_the_gui_starts_no_run_that_would_fail(gui, mode):
    """Each kind answered "running", and the refusal reached only the event stream."""
    session = gui(mode)
    for body in ({"kind": "fit"}, {"kind": "fit", "ticked": True}, {"kind": "series"},
                 {"kind": "series_first"},
                 {"kind": "stage", "stage": {"name": "cycle", "turn_on": []}}):
        _gui_refusal(lambda b=body: session.run(b), "METHOD_UNAVAILABLE")
    assert session.run_state()["state"] == "idle"
    assert session.run_state()["run"]["kind"] is None
    # the way out it names is open, and the way back in is refused by the settings
    session.project_patch({"mode": "pawley"})
    _gui_refusal(lambda: session.project_patch({"mode": mode}))
    text = session.textdoc()["text"]
    from rietx.gui.session import GuiError

    with pytest.raises(GuiError) as caught:
        session.textdoc_put({"text": text.replace("\nmode pawley\n", f"\nmode {mode}\n")})
    assert "has a modulation" in caught.value.details[0]["message"]
    assert session.project.doc.mode == "pawley"


def test_the_series_page_lists_the_vector_apart_from_the_cell(gui, tmp_path):
    """Its own row holds q through a series, and the cell's row does not."""
    from tests.test_gui_series_constraints import _run
    from tests.test_project import _write_xye

    session = gui("pawley")
    staged = [session.upload("pattern", filename=f"{k}.xye", data=_write_xye(
        tmp_path / f"{k}.xye", _planted(true, seed=7 + k)).read_bytes())
        for k, true in enumerate((GAMMA, 0.311))]
    session.series_put({"patterns": [{"upload": u["upload"]} for u in staged]})
    rows = {g["glob"]: g for g in session.series()["refined"]}
    assert rows[QZ]["members"] == ["qz"] and "modulation vector" in rows[QZ]["label"]
    assert rows["phases.0.cell.*"]["members"] == ["a", "b", "c"]
    phase = session.project.refinement.structure.phases[0]
    q, c = phase.modulation.vectors[0].qz.value, phase.cell.c.value
    for held, q_moves in ((QZ, False), ("phases.0.cell.*", True)):
        session.series_put({"held": [held]})
        _run(session, "series")
        runner = session._series_run["runner"]
        OUTPUT.mkdir(parents=True, exist_ok=True)
        runner.results_[1].plot(path=str(
            OUTPUT / f"modulation_series_held_{'cell' if q_moves else 'q'}.png"))
        fitted = runner.fitted_structures
        assert (fitted[1].phases[0].modulation.vectors[0].qz.value != q) is q_moves
        assert (fitted[1].phases[0].cell.c.value != c) is not q_moves


def _q_left_out(plan):
    """``plan`` as a project stored it before a cell stage freed q."""
    plan = plan.model_copy(deep=True)
    for stage in plan.stages:
        stage.turn_on = [g for g in stage.turn_on if g != "phases.*.modulation.vectors.*.q*"]
    return plan


def test_a_plan_that_leaves_q_out_is_no_preset_beside_a_modulation(gui):
    """It holds q where the preset frees it, so the window, the text and the project's
    own words name no preset, and a change of mode leaves it as it is."""
    session = gui("pawley")
    project = session.project
    # no plan is stored yet, so this is the one a run would use
    now = rx.PlanSpec.model_validate(session.plan()["plan"])
    assert session.plan()["preset"] is not None
    project.doc.plan = _q_left_out(now)
    assert session.plan()["preset"] is None
    assert "\nplan custom\n" in session.textdoc()["text"]
    assert project._plan_in_words(project.doc.plan).startswith("the stages ")


def _refuses(**_):
    from rietx.gui.session import GuiError

    raise GuiError("no")


def test_a_first_modulation_brings_a_stored_preset_its_q(tmp_path, monkeypatch):
    """The plan was the preset until the edit, so it is expanded again with it.  Left as
    stored, it no longer followed a change of fit mode either."""
    from rietx.gui import GuiSession
    from rietx.gui.session import GuiError
    from tests.test_project import _write_xye

    project = rx.Project.create(
        tmp_path / "m.rex", pattern=_write_xye(tmp_path / "m.xye", _planted()),
        structure=rx.Structure(phases=[_phase(None)]), instrument=_instrument(),
        mode="pawley", plan="mccusker_default")
    now = project.doc.plan
    project.doc.plan = _q_left_out(now)
    assert project.doc.plan != now
    session = GuiSession(project, state_dir=tmp_path / "state")
    try:
        name = session.plan()["preset"]
        assert name is not None
        body = {"structure": rx.Structure(
            phases=[_phase(_mod(vary=False))]).model_dump(mode="json")}
        with monkeypatch.context() as patch, pytest.raises(GuiError, match="no"):
            patch.setattr(session, "_edit", _refuses)
            session.structure_patch(body)
        assert session.project.doc.plan == _q_left_out(now)  # a refused edit moves nothing
        session.structure_patch(body)
        assert session.project.doc.plan == now
        assert session.plan()["preset"] == name
        # the step has it on record, so going back and forward keeps q
        root, edited = project.history.order[0], project.refinement._head_id
        session.history_checkout({"node_id": root})
        session.history_checkout({"node_id": edited})
        assert session.project.doc.plan == now
        assert session.plan()["preset"] == name
        # q taken out by hand stays out over an undo and a redo
        session.project.doc.plan = _q_left_out(now)
        for node in (root, edited):
            session.history_checkout({"node_id": node, "settings": "keep"})
        assert session.project.doc.plan == _q_left_out(now)
    finally:
        session.close()


def test_a_phase_given_its_atoms_back_leaves_the_modulated_one_on_pawley():
    """``restored`` puts every other phase on Rietveld, where no satellite is fitted."""
    from rietx.gui.method import restored

    held = _phase(_mod())
    held.name, held.intensities = "M", "pawley"
    plain = _phase(None)
    plain.intensities = "pawley"
    back = restored(rx.Structure(phases=[plain, held]), rx.Structure(phases=[plain, held]))
    assert [ph.intensities for ph in back.phases] == ["structure", "pawley"]

    # a held table is the phase's own, and leaves with its mark
    table = held.model_dump(mode="json") | {
        "intensities": "extracted",
        "extracted_intensities": {"hkl": [[1, 0, 0]], "f_squared": [1.0]}}
    kept = rx.Structure(phases=[rx.Phase.model_validate(table)])
    back = restored(kept, rx.Structure(phases=[plain]))
    assert back.phases[0].intensities == "extracted"
    rx.Structure.model_validate(back.model_dump())


def test_a_step_with_a_modulation_is_no_way_back_to_rietveld():
    """Its phase would come back on Pawley, under a step labelled Rietveld."""
    from types import SimpleNamespace

    from rietx.gui.method import choices
    from rietx.schemas.structure import lebail_scaffold

    cell = _phase(None).cell
    bare = lebail_scaffold("P 1", tuple(
        getattr(cell, k).value for k in ("a", "b", "c", "alpha", "beta", "gamma"))).phases[0]
    for modulation, available in ((None, True), (_mod(), False)):
        step = SimpleNamespace(id="n1", state=SimpleNamespace(
            structure=rx.Structure(phases=[_phase(modulation)])))
        tree = SimpleNamespace(lineage=lambda head, step=step: [step])
        row = choices(rx.Structure(phases=[bare]), "pawley", tree, "n1")[0]
        rietveld = row["choices"]["rietveld"]
        assert rietveld["available"] is available
        assert rietveld["restores_from"] == ("n1" if available else None)
        assert available or "n1" in rietveld["reason"]


def test_the_gui_offers_a_modulated_phase_pawley_alone(gui):
    from rietx.gui.session import GuiError

    session = gui("rietveld")
    choices = session.structure()["methods"][0]["choices"]
    assert choices["pawley"]["available"] and not choices["rietveld"]["available"]
    session.structure_method({"phase": 0, "method": "pawley"})
    with pytest.raises(GuiError, match="only a Pawley fit refines it"):
        session.structure_method({"phase": 0, "method": "rietveld"})
    # marked, it is fitted in a project whose mode stays "rietveld"
    assert session.project.doc.mode == "rietveld"
    session.run({"kind": "stage", "stage": {"name": "cycle", "turn_on": []}})
    deadline = time.monotonic() + 120
    while session.run_state()["state"] != "idle":
        assert time.monotonic() < deadline
        time.sleep(0.02)
    assert session.run_state()["run"]["status"] == "converged"


@pytest.mark.parametrize("mode", ["rietveld", "lebail"])
def test_the_gui_draws_no_step_without_its_satellites(gui, mode):
    """The preview, a step's own curve and the curve after a checkout drew a
    structure-mode step at Rwp 0.91 with every satellite at zero."""
    session = gui(mode)
    head = session.project.refinement._head_id
    _gui_refusal(lambda: session.preview({"values": {}}), "MODEL_REFUSED")
    assert session.history_curves(head).header["rwp"] < 0.05    # fitted by Pawley
    session.project.history[head].state.mode = mode
    from rietx.gui.session import GuiError

    with pytest.raises(GuiError, match="mode='pawley'") as caught:
        session.history_curves(head)
    assert caught.value.code == "MODEL_REFUSED"
    session.history_checkout({"node_id": head, "settings": "keep"})
    assert session.project.refinement.result_ is None
    # Rietveld is no way out for it, so the person's own mode is left alone
    assert session.project.doc.mode == mode


def test_an_explicit_mode_decides_the_reflection_table():
    """The guard reads the mode the call names, not the one the object was born with."""
    ref = Refinement(rx.Structure(phases=[_phase(_mod())]), _instrument(), history=False)
    rows = ref.reflection_table(_planted(), mode="pawley")
    assert any(r.satellite_order for r in rows)
    ref.fit(_planted(), mode="pawley", plan="mccusker_default")
    with pytest.raises(ValueError, match="^reflection_table: "):
        ref.reflection_table(_planted(), mode="rietveld")


def test_a_free_vector_is_sized_as_a_position_that_moves():
    """A stage freeing q alone was sized as if no peak could move, and clipped the
    satellites it moved."""
    from rietx.model.forward import moving_position_families

    assert moving_position_families({"phases.0.scale"}, 0, "debye_scherrer") == ()
    assert moving_position_families({QZ}, 0, "debye_scherrer") is None
    assert moving_position_families({QZ}, 1, "debye_scherrer") == ()


def test_a_modulated_pawley_phase_fits_beside_a_rietveld_one():
    from rietx.refine import _refuse_modulation_outside_pawley

    pawley = _phase(_mod()).model_copy(update={"intensities": "pawley"})
    other = _phase(None).model_copy(update={"name": "N"})
    both = rx.Structure(phases=[pawley, other])
    _refuse_modulation_outside_pawley(both, "rietveld", "fit")
    with pytest.raises(ValueError, match="only Pawley"):
        _refuse_modulation_outside_pawley(
            rx.Structure(phases=[other, _phase(_mod())]), "rietveld", "fit")


def test_a_held_table_on_a_modulated_phase_names_the_modulation():
    from rietx.model.forward import _refuse_extracted

    with pytest.raises(ValueError, match="declares a modulation") as exc:
        _refuse_extracted(_phase(_mod()), 0)
    assert "magnetic" not in str(exc.value)


@pytest.mark.parametrize("value, orders", [(0.0, (1,)), (1.0, (1, 2)), (-2.0, (1,)),
                                           (0.5, (2,)), (1 / 3, (3, 6))])
def test_a_vector_that_puts_every_satellite_on_a_main_line_is_refused(value, orders):
    with pytest.raises(ValidationError, match="on a main reflection"):
        _phase(_mod(value, orders=orders))


def test_a_vector_with_one_order_between_the_main_lines_is_kept():
    assert _phase(_mod(0.5, orders=(1, 2))).modulation.satellite_orders == (1, 2)


def test_the_lattice_is_the_centred_one():
    """(0, 0, 1) is no reciprocal-lattice vector of an I cell, so it is a q."""
    phase = _phase(_mod(1.0), symbol="I m m m")
    model = compile_model(rx.Structure(phases=[phase]), _instrument(), _pattern(),
                          mode="pawley")
    assert model.phases[0].reflections.is_satellite.any()


def test_a_value_edited_onto_the_lattice_is_refused_at_the_compile():
    phase = _phase(_mod())
    phase.modulation.vectors[0].qz.value = 1.0
    with pytest.raises(ValueError, match="on a main reflection"):
        compile_model(rx.Structure.model_construct(phases=[phase]), _instrument(),
                      _pattern(), mode="pawley")


def test_a_second_vector_added_in_place_is_refused_by_name():
    phase = _phase(_mod())
    phase.modulation.vectors.append(phase.modulation.vectors[0])
    with pytest.raises(ValueError, match="MODULATION_MORE_THAN_ONE_VECTOR"):
        ParameterTable(rx.Structure.model_construct(phases=[phase]), _instrument())


def test_solve_magnetic_refuses_a_modulated_parent_at_entry():
    """It abstained with every candidate refused and the cause cut off mid-message."""
    ref = Refinement(rx.Structure(phases=[_phase(_mod())]), _instrument(), history=False)
    data = _planted()
    ref.fit(data, mode="pawley", plan="mccusker_default")
    with pytest.raises(ValueError, match=r"solve_magnetic\(\): .* declares a modulation"):
        rx.solve_magnetic(ref, data, k=(0, 0, "1/2"))


def test_every_reported_position_follows_the_refined_vector():
    """The reflection list keeps the index q had at the compile.  A tick, a tabulated
    d or a strain width read from it stayed there while the peak moved with q."""
    instrument = _instrument()
    structure = rx.Structure(phases=[_phase(_mod())])
    model = compile_model(structure, instrument, _pattern(), mode="pawley")
    values = _values(structure, instrument) | {QZ: GAMMA + 0.004}
    cp = model.phases[0]
    sat = cp.reflections.is_satellite
    peaks = np.asarray(model.phase_peaks(0, values)[0][0])
    ticks, hklm = model.reflection_positions(0, values)
    assert np.array_equal(hklm[:, 3] != 0, sat)
    ok = np.isfinite(ticks) & np.isfinite(peaks)
    assert np.allclose(ticks[ok], peaks[ok], rtol=0, atol=1e-10)
    from rietx.io.exporters import reflection_table
    from rietx.report.strain import _components

    rows = [r for r in reflection_table(model, values, structure) if r.satellite_order]
    assert rows
    for r in rows:
        assert r.d == pytest.approx(
            r.wavelength / (2 * np.sin(np.radians(r.two_theta / 2))), rel=1e-9)
    live, _ = model._cell_block(cp, _cell(values), model.line_lambdas(values),
                                values=values)
    assert np.array_equal(_components(model, values, 0)[0], live)
    # the data-support census, whose d chooses a reflection's resolution shell
    from rietx.optimize.statistics import _reflection_peaks

    census = _reflection_peaks(model, values)
    assert len(census) > sat.sum()
    for _lo, _hi, drawn, d in census:
        assert d == pytest.approx(
            LAMBDA / (2 * np.sin(np.radians(drawn[0][0] / 2))), rel=1e-9)


def _compiled_index_reads(source: str) -> list[int]:
    """The lines that take a position from a reflection list's own index: any
    ``….reflections.index`` inside a ``d_spacings(…)`` call, whatever holds the
    phase and however the call is wrapped, and any ``….reflections.two_theta(…)``."""
    import ast

    def names(node, *attrs):
        for attr in reversed(attrs):
            if not (isinstance(node, ast.Attribute) and node.attr == attr):
                return False
            node = node.value
        return True

    lines = []
    for call in ast.walk(ast.parse(source)):
        if not isinstance(call, ast.Call):
            continue
        func = getattr(call.func, "attr", getattr(call.func, "id", None))
        if names(call.func, "reflections", "two_theta") or (
                func == "d_spacings"
                and any(names(n, "reflections", "index") for n in ast.walk(call))):
            lines.append(call.lineno)
    return sorted(lines)


def test_no_reader_takes_d_from_the_compiled_index():
    """The guard on the test above: a new reader of ``reflections.index`` in the
    model or a report has to go through ``_row_index``, or say here why not."""
    src = Path(rx.__file__).parent
    allowed = {"solve/cost.py", "strategy/staged.py", "strategy/magnetic.py"}
    bad = []
    for p in sorted(src.rglob("*.py")):
        text = p.read_text(encoding="utf-8")
        name = p.relative_to(src).as_posix()
        if name not in allowed and "reflections" in text:
            bad += [f"{name}:{n}" for n in _compiled_index_reads(text)]
    assert not bad, bad


@pytest.mark.parametrize("line, seen", [
    ("d = d_spacings(cp.reflections.index, *cell)", True),
    ("d = np.asarray(d_spacings(model.phases[ip].reflections.index, *cell))", True),
    ("d = d_spacings(\n    np.asarray(cp.reflections.index), *cell)", True),
    ("d = lattice.d_spacings(cp.reflections.index[keep], *cell)", True),
    ("t = cp.reflections.two_theta(cell, lam)", True),
    ("d = d_spacings(model._row_index(cp, values), *cell)", False),
    ("m = monomial_matrix(cp.reflections.index)", False),
])
def test_the_guard_sees_every_spelling_of_the_compiled_index(line, seen):
    """It matched ``cp.reflections.index`` alone, and the data-support census, which
    spells the phase ``model.phases[ip]``, read the compiled index unseen."""
    assert bool(_compiled_index_reads(line)) is seen


def test_the_satellites_are_the_phases_own_operations():
    """A phase stated by its operation list takes its satellites from that list, as its
    main reflections do, and not from the symbol beside it."""
    ops = ["x,y,z", "-x,-y,-z"]
    phase = rx.Phase.model_validate(
        {**_phase(_mod()).model_dump(), "space_group": "[P -1]",
         "symmetry_operations": ops})
    refl = compile_model(rx.Structure(phases=[phase]), _instrument(), _pattern(),
                         mode="pawley").phases[0].reflections
    p1bar = compile_model(rx.Structure(phases=[_phase(_mod(), symbol="P -1")]),
                          _instrument(), _pattern(), mode="pawley").phases[0].reflections
    assert np.array_equal(refl.hklm, p1bar.hklm)
    assert np.array_equal(refl.multiplicity, p1bar.multiplicity)


def test_the_component_family_is_the_help_registrys():
    """The stored form owns the dot-path; ``help.py`` spells it out as a literal
    (the skill's vocabulary walk reads keys), so the two are held equal here."""
    from rietx.help import PARAMETER_HELP
    from rietx.schemas.modulation import COMPONENTS, Q_GLOB

    assert Q_GLOB in PARAMETER_HELP
    assert all(fnmatchcase(f"{VECTOR}.{c}", Q_GLOB) for c in COMPONENTS)


def test_the_end_a_large_list_is_told_to_take_compiles(monkeypatch):
    """A high order of a long q lists parents several indices past the range, and the
    2θ end the refusal names allows for them."""
    from rietx.crystallography import symmetry

    # the limit made small, so that a list at it compiles in a second
    monkeypatch.setattr(symmetry, "MAX_HKL_GRID_POINTS", 20000)
    phase = _phase(_mod(0.9, orders=(3,)), cell=(9.0, 9.5, 10.0, 90.0, 90.0, 90.0))
    inst = rx.Instrument.constant_wavelength_neutron(0.5, fwhm_deg=0.3)

    def run(end):
        tt = np.arange(1.0, end + 1e-9, 0.05)
        return compile_model(rx.Structure(phases=[phase]), inst, rx.PatternData(
            two_theta=tt.tolist(), intensity=np.ones_like(tt).tolist()), mode="pawley")

    with pytest.raises(ValueError, match="End the range at") as exc:
        run(80.0)
    end = float(re.search(r"2θ = ([\d.]+)° or lower", str(exc.value))[1])
    assert np.any(run(end).phases[0].reflections.hklm[:, 3])
