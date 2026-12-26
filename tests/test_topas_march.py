"""A March-Dollase preferred orientation in a TOPAS ``.inp`` (WP-1911).

TOPAS is closed, so the written equation is evaluated here: a few lines take the
angle, the parameter and the sum out of the file and compute them from the
cell's own reciprocal vectors, and the answer is compared with rietx's
correction for every reflection. The reader is judged on what the writer wrote
and on the forms the public Technical References print.
"""

import math
import re

import gemmi
import numpy as np
import pytest

import rietx as rx
from rietx.io.projects.topas import read_topas_inp, to_structure
from rietx.io.projects.topas_ties import TopasConstraints
from tests.test_magnetic import _compiled, _mnf2

_HEAD = 'str\nphase_name "{}"\nspace_group "R-3c"\na 4.99\nb 4.99\nc 17.06\nga 120\n'


def _p(value, **kw):
    return rx.Parameter(value=value, **kw)


CELLS = {
    "cubic": ("F m -3 m", (4.2, 4.2, 4.2, 90, 90, 90)),
    "hexagonal": ("P 63/m m c", (3.2, 3.2, 5.2, 90, 90, 120)),
    "trigonal, hexagonal axes": ("R -3 c:H", (4.99, 4.99, 17.06, 90, 90, 120)),
    "trigonal, rhombohedral axes": ("R -3 c:R", (6.375, 6.375, 6.375, 46.1, 46.1, 46.1)),
    "tetragonal": ("P 42/m n m", (4.59, 4.59, 2.96, 90, 90, 90)),
    "monoclinic": ("P 1 21/c 1", (5.1, 5.2, 5.3, 90, 99.2, 90)),
    "triclinic": ("P -1", (5.1, 6.2, 7.3, 81, 99, 107)),
}


def _phase(kind, axis, r, **kw):
    group, cell = CELLS[kind]
    names = ("a", "b", "c", "alpha", "beta", "gamma")
    return rx.Phase(
        name=kind, space_group=group,
        cell=rx.Cell(**{n: _p(v) for n, v in zip(names, cell)}),
        atoms=[rx.Atom(label="Al1", species="Al", x=_p(0.0), y=_p(0.0), z=_p(0.0))],
        preferred_orientation=rx.PreferredOrientation(
            axis=axis, r=rx.Parameter(value=r, min=1e-6)), **kw)


# --- the few-line reader of the written equation --------------------------------

def _strs(text):
    """``(phase_name, the block's text)`` of each ``str``, comments dropped."""
    text = "\n".join(line.split("'")[0] for line in text.splitlines())
    return [(re.search(r'phase_name "([^"]+)"', b)[1], b)
            for b in re.split(r"^str$", text, flags=re.M)[1:]]


def _values(text):
    """Every ``prm`` of the file, an equation taken over the ones before it."""
    out = {}
    for name, expr, number in re.findall(
            r"^\s*prm !?(\w+) (?:= ([^;]+);|(\S+))", text, flags=re.M):
        out[name] = eval(expr, {}, out) if expr else float(number)
    return out


def _written_factor(text, block, equivalents, cell):
    """The block's March ``scale_pks`` for one reflection, whose equivalent
    planes are ``equivalents``."""
    name, *hkl = re.search(r"str_hkl_angle (\w+) (-?\d+) (-?\d+) (-?\d+)", block).groups()
    term = re.search(r"scale_pks = Sum\((.+), Mi = 0, Mi < M, Mi = Mi\+1\)/M;", block)[1]
    # columns a*, b*, c* in a Cartesian frame
    recip = np.array(gemmi.UnitCell(*cell).frac.mat.tolist()).T
    normal = recip @ np.array(hkl, dtype=float)
    total = 0.0
    for plane in equivalents:
        q = recip @ np.asarray(plane, dtype=float)
        cos = q @ normal / math.sqrt((q @ q) * (normal @ normal))
        angle = math.acos(min(1.0, max(-1.0, cos)))
        total += eval(term.replace("^", "**"),
                      {"Cos": math.cos, "Sin": math.sin, name: angle}, _values(text))
    return total / len(equivalents)


def _equivalents(group, hkl):
    """The planes with the same d by the group's own operations and Friedel's law."""
    ops = gemmi.SpaceGroup(group).operations()
    out = {tuple(op.apply_to_hkl([int(i) for i in hkl])) for op in ops.sym_ops}
    return sorted(out | {tuple(-i for i in p) for p in out})


def _rietx_factors(phase):
    model, _, values, _, _ = _compiled(phase, neutron=False)
    cell = tuple(values[f"phases.0.cell.{k}"]
                 for k in ("a", "b", "c", "alpha", "beta", "gamma"))
    refl = model.phases[0].reflections
    return refl.hkl, refl.multiplicity, model._po_factors(0, values, cell), cell


@pytest.mark.parametrize("r", [0.35, 0.8, 1.6])
@pytest.mark.parametrize("kind, axis", [
    ("cubic", (1, 1, 1)), ("hexagonal", (0, 0, 1)), ("hexagonal", (1, 0, 0)),
    ("trigonal, hexagonal axes", (1, 0, 4)), ("trigonal, rhombohedral axes", (1, 1, 1)),
    ("tetragonal", (0, 0, 1)), ("monoclinic", (0, 1, 0)), ("monoclinic", (1, 0, -2)),
    ("triclinic", (-1, 2, 0))])
def test_the_written_equation_is_rietxs_correction(tmp_path, kind, axis, r):
    phase = _phase(kind, axis, r)
    d = []
    rx.write_topas_inp(rx.Structure(phases=[phase]), tmp_path / "a.inp", diagnostics=d)
    assert d == []
    text = (tmp_path / "a.inp").read_text(encoding="utf-8")
    [(_, block)] = _strs(text)
    hkls, mult, factors, cell = _rietx_factors(phase)
    assert len(hkls) > 5 and np.ptp(factors) > 1e-3
    for hkl, m, want in zip(hkls, mult, factors):
        planes = _equivalents(phase.space_group, hkl)
        assert len(planes) == m
        assert _written_factor(text, block, planes, cell) == pytest.approx(want, rel=1e-10)


def test_a_p1_list_states_the_same_intensity(tmp_path):
    """In P 1 each pair ±h is a peak of its own, and the peaks of one orbit add
    up to the orbit's mean times its size."""
    phase = _phase("hexagonal", (0, 0, 1), 0.6)
    rx.write_topas_inp(rx.Structure(phases=[phase]), tmp_path / "a.inp", p1_expand=True)
    text = (tmp_path / "a.inp").read_text(encoding="utf-8")
    [(_, block)] = _strs(text)
    assert 'space_group "P 1"' in block
    hkls, mult, factors, cell = _rietx_factors(phase)
    for hkl, m, want in zip(hkls, mult, factors):
        planes = _equivalents(phase.space_group, hkl)
        pairs = {max(p, tuple(-i for i in p)) for p in planes}
        total = sum(2 * _written_factor(text, block, [p, tuple(-i for i in p)], cell)
                    for p in pairs)
        assert total == pytest.approx(m * want, rel=1e-10)


def test_both_halves_of_a_magnetic_phase_carry_it(tmp_path):
    """rietx multiplies the nuclear and the magnetic intensity by one factor, so
    a phase written as two ``str`` states it in each; the merge checks they agree."""
    phase = _mnf2().model_copy(update={
        "magnetic_lor_size": _p(0.1),
        "preferred_orientation": rx.PreferredOrientation(axis=(0, 0, 1), r=_p(0.7))})
    st = rx.Structure(phases=[phase])
    rx.write_topas_inp(st, tmp_path / "a.inp",
                       instrument=rx.Instrument.constant_wavelength_neutron(1.54))
    text = (tmp_path / "a.inp").read_text(encoding="utf-8")
    blocks = _strs(text)
    assert [n for n, _ in blocks] == ["MnF2", "MnF2 magnetic part"]
    cell = phase.cell.lengths_angles()
    planes = _equivalents("P 42/m n m", (1, 0, 2))
    nuclear, magnetic = (_written_factor(text, b, planes, cell) for _, b in blocks)
    assert nuclear == magnetic != 1.0
    names = re.findall(r"str_hkl_angle (\w+)", text)
    assert len(set(names)) == 2
    back = to_structure(read_topas_inp(tmp_path / "a.inp"))
    assert back.phases[0].preferred_orientation.r.value == 0.7
    halved = text.replace(f"{names[1]} 0 0 1", f"{names[1]} 1 0 0")
    (tmp_path / "b.inp").write_text(halved, encoding="utf-8")
    with pytest.raises(ValueError, match="state the preferred orientation differently"):
        to_structure(read_topas_inp(tmp_path / "b.inp"))


def test_nothing_is_written_at_r_one(tmp_path):
    phase = _phase("cubic", (0, 0, 1), 1.0)
    rx.write_topas_inp(rx.Structure(phases=[phase]), tmp_path / "a.inp")
    rx.write_topas_inp(rx.Structure(phases=[phase.model_copy(
        update={"preferred_orientation": None})]), tmp_path / "b.inp")
    assert (tmp_path / "a.inp").read_bytes() == (tmp_path / "b.inp").read_bytes()


# --- the round trip ---------------------------------------------------------------

@pytest.mark.parametrize("whole", [False, True])
def test_a_free_and_a_tied_r_come_back(tmp_path, whole):
    """r refines in TOPAS under its own name, with rietx's bounds, and a second
    phase tied to it follows it: the file had written the tied one held."""
    first = _phase("hexagonal", (0, 0, 1), 0.7)
    second = first.model_copy(deep=True, update={"name": "two"})
    third = first.model_copy(deep=True, update={"name": "three"})
    third.preferred_orientation.r.value = 0.4
    inst = rx.Instrument.bragg_brentano()
    ref = rx.Refinement(rx.Structure(phases=[first, second, third]), inst)
    paths = [f"phases.{i}.preferred_orientation.r" for i in range(3)]
    ref.set_vary(paths[:2], True)
    ref.tie(paths[1], {paths[0]: 1.0})
    names = {}
    d = []
    extra = {"instrument": ref.instrument} if whole else {}
    rx.write_topas_inp(ref.structure, tmp_path / "a.inp", free=ref, diagnostics=d, **extra)
    from rietx.io.projects.topas import from_structure
    from_structure(ref.structure, free=ref, names=names, **extra)
    assert not [n for n in d if "refine flag" in n.message]
    text = (tmp_path / "a.inp").read_text(encoding="utf-8")
    assert "prm p0_preferred_orientation_r 0.7 min 1e-06\n" in text
    assert "prm p1_preferred_orientation_r = p0_preferred_orientation_r;\n" in text
    assert "prm !p2_preferred_orientation_r 0.4\n" in text
    assert names["p0_preferred_orientation_r"] == (paths[0], 1.0, 0.0)
    ties = TopasConstraints()
    model = read_topas_inp(tmp_path / "a.inp")
    back = to_structure(model, constraints=ties)
    assert [p.preferred_orientation.r.value for p in back.phases] == [0.7, 0.7, 0.4]
    assert all(p.preferred_orientation.axis == (0, 0, 1) for p in back.phases)
    assert ties.free[paths[0]] is True and ties.free[paths[2]] is False
    assert [(t.path, t.terms, t.const) for t in ties.ties
            if "preferred" in t.path] == [(paths[1], [(paths[0], 1.0)], 0.0)]
    assert not [h for h in model.coverage.reported
                if set(h.keywords) & {"scale_pks", "str_hkl_angle"}
                and not (whole and h.keywords == ("scale_pks",))]


@pytest.mark.parametrize("term", ["extinction", "magnetic_lor_size"])
def test_a_tie_between_two_named_terms_is_kept(tmp_path, term):
    """The same fault in the two terms that were already written by name: the
    follower was declared ``prm !name value``, so TOPAS moved one and not both."""
    base = _mnf2()
    phases = [base.model_copy(deep=True, update={"name": n, term: _p(0.2)})
              for n in ("one", "two")]
    inst = rx.Instrument.constant_wavelength_neutron(1.54)
    ref = rx.Refinement(rx.Structure(phases=phases), inst)
    paths = [f"phases.{i}.{term}" for i in range(2)]
    ref.set_vary(paths, True)
    ref.tie(paths[1], {paths[0]: 2.0}, offset=-0.2)
    rx.write_topas_inp(ref.structure, tmp_path / "a.inp", free=ref, instrument=inst)
    text = (tmp_path / "a.inp").read_text(encoding="utf-8")
    assert re.search(rf"^prm p0_{term} 0\.2", text, re.M)
    assert f"prm p1_{term} = 2.0*p0_{term} - 0.2;" in text
    assert f"!p1_{term}" not in text


# --- what other people write --------------------------------------------------------

def _read(tmp_path, body, tail="", head=""):
    (tmp_path / "x.inp").write_text(
        head + _HEAD.format("one") + body + "\n site A x 0 y 0 z 0 occ Al 1 beq 0.5\n" + tail,
        encoding="utf-8")
    return read_topas_inp(tmp_path / "x.inp")


@pytest.mark.parametrize("body, r, axis, vary", [
    # the macro, Technical Reference version 5 p. 217 and version X p. 18
    ("PO(@, 0.8, , 1 0 4)", 0.8, (1, 0, 4), True),
    ("Preferred_Orientation(po1, 0.8`_0.004 min 0.1 max =1;, , 0 0 1)", 0.8, (0, 0, 1), True),
    ("PO(!po1, 0.8, ang1, -1 1 0)", 0.8, (-1, 1, 0), False),
    ("PO(, 0.8,, 1 0 4)", 0.8, (1, 0, 4), None),
    ("prm k 0.4\n PO(po1, = 2 k;, , 1 0 4)", 0.8, (1, 0, 4), True),
    # the equation, version 5 § 11.5.4 p. 142
    ("str_hkl_angle ang1 1 0 0\n prm p1 0.8 min 0.0001 max 2\n scale_pks = "
     "Multiplicities_Sum(((p1^2 Cos(ang1)^2 + Sin(ang1)^2 / p1)^(-1.5)));",
     0.8, (1, 0, 0), True),
    ("str_hkl_angle ang1 1 0 0\n scale_pks = Multiplicities_Sum("
     "(0.8^2*Cos(ang1)^2 + Sin(ang1)^2/0.8)^(-3/2));", 0.8, (1, 0, 0), None),
])
def test_the_forms_people_write_are_read(tmp_path, body, r, axis, vary):
    model = _read(tmp_path, body)
    [phase] = model.phases
    assert phase.preferred_orientation == (axis, pytest.approx(r, rel=1e-12))
    assert phase.vary.get("preferred_orientation.r") is vary
    assert not model.coverage.reported
    built = to_structure(model).phases[0].preferred_orientation
    assert built.axis == axis and built.r.value == phase.preferred_orientation[1]
    assert built.r.vary is None and built.r.min == rx.PreferredOrientation(axis=axis).r.min


@pytest.mark.parametrize("body, named", [
    ("PO_Two_Directions(a, 0.8, , 1 0 0, b, 0.7, , 0 0 1, w, 0.3)", "PO_Two_Directions"),
    ("PO(@, 0.8, , 1 0 4)\n PO(@, 0.7, , 0 0 1)", "PO"),
    ("PO(@, 0.8, , 1 0 4)\n PO_Spherical_Harmonics(sh, 4)", "PO"),
    ("PO(@, 0.8, , 1 0 -1 4)", "PO"),          # four indices
    ("PO(@, 0, , 1 0 4)", "PO"),               # the pole of the March factor
    ("PO(@, 0.8, , 0 0 0)", "PO"),             # no direction
    ("PO($po1, 0.8, , 1 0 4)", "PO"),          # an argument of a macro not here
    # 1/r is another equation
    ("str_hkl_angle ang1 1 0 0\n scale_pks = Multiplicities_Sum("
     "(0.8^2*Cos(ang1)^2 + Sin(ang1)^2*0.8)^(-1.5));", "scale_pks"),
    # the sum and not the mean
    ("str_hkl_angle ang1 1 0 0\n scale_pks = Sum((0.8^2*Cos(ang1)^2 + "
     "Sin(ang1)^2/0.8)^(-1.5), Mi = 0, Mi < M, Mi = Mi+1);", "scale_pks"),
    # March-Dollase at the stored p1 and not at another, so a free p1 is not r
    ("str_hkl_angle ang1 1 0 0\n prm p1 0.8\n scale_pks = Multiplicities_Sum("
     "(0.8^2*Cos(ang1)^2 + Sin(ang1)^2/p1)^(-1.5));", "scale_pks"),
    # r is a function of the name
    ("str_hkl_angle ang1 1 0 0\n prm k 0.4\n scale_pks = Multiplicities_Sum("
     "((2*k)^2*Cos(ang1)^2 + Sin(ang1)^2/(2*k))^(-1.5));", "scale_pks"),
    # beside the March factor, a function of the d-spacing
    ("str_hkl_angle ang1 1 0 0\n scale_pks = Multiplicities_Sum(D_spacing*"
     "(0.8^2*Cos(ang1)^2 + Sin(ang1)^2/0.8)^(-1.5));", "scale_pks"),
])
def test_what_is_not_one_march_direction_stays_reported(tmp_path, body, named):
    model = _read(tmp_path, body)
    assert model.phases[0].preferred_orientation is None
    assert named in {k for h in model.coverage.reported for k in h.keywords}
    assert to_structure(model).phases[0].preferred_orientation is None


def test_a_file_that_defines_its_own_po_is_not_read_as_the_library(tmp_path):
    model = _read(tmp_path, "PO(@, 0.8, , 1 0 4)",
                  head="macro PO(c, v, a, hkl) { scale_pks = v; }\n")
    assert model.phases[0].preferred_orientation is None


def test_another_scale_pks_beside_it_stays_reported(tmp_path):
    model = _read(tmp_path, "PO(@, 0.8, , 1 0 4)\n scale_pks = D_spacing;")
    assert model.phases[0].preferred_orientation == ((1, 0, 4), 0.8)
    assert [h.keywords for h in model.coverage.reported] == [("scale_pks",)]


def test_a_loop_over_the_phases_gives_each_its_own(tmp_path):
    """``for strs { PO(…) }`` is version X's own example (p. 18)."""
    model = _read(tmp_path, "", tail=(
        _HEAD.format("two") + " site B x 0 y 0 z 0 occ Al 1 beq 0.5\n"
        "for strs { PO(@, 0.8, , 1 0 4) }\n"), head='xdd "a.xy"\n')
    assert [p.preferred_orientation for p in model.phases] == [((1, 0, 4), 0.8)] * 2


def test_a_loop_that_cannot_be_placed_is_reported_and_not_refused(tmp_path):
    """No dataset stands above it, so which phases it reaches is not in the text."""
    model = _read(tmp_path, "", tail="for strs { PO(@, 0.8, , 1 0 4) }\n")
    assert model.phases[0].preferred_orientation is None
    assert "PO" in {k for h in model.coverage.reported for k in h.keywords}


# --- a spherical-harmonics texture (Von Dreele 1997), written with instrument= -------

def _textured(kind, order):
    from rietx.crystallography.spherical_harmonics import texture_names

    phase = _phase(kind, (0, 0, 1), 1.0).model_copy(update={"preferred_orientation": None})
    names = texture_names(phase.space_group, order, phase.cell.lengths_angles())
    return phase.model_copy(update={"texture": rx.SphericalHarmonicTexture(
        order=order, coefficients={n: _p(0.05 * (-1) ** i * (1 + i % 3))
                                   for i, n in enumerate(names)})})


@pytest.mark.parametrize("make", [rx.Instrument.bragg_brentano, lambda:
                                  rx.Instrument.debye_scherrer(wavelength=1.5406)])
@pytest.mark.parametrize("kind, order", [
    ("cubic", 8), ("hexagonal", 6), ("trigonal, hexagonal axes", 4),
    ("trigonal, rhombohedral axes", 4), ("tetragonal", 6), ("monoclinic", 4),
    ("triclinic", 4)])
def test_a_harmonic_texture_is_rietxs_series(tmp_path, kind, order, make):
    from rietx.model.forward import compile_model
    from rietx.params.vector import ParameterTable

    phase, inst = _textured(kind, order), make()
    st = rx.Structure(phases=[phase])
    d = []
    rx.write_topas_inp(st, tmp_path / "a.inp", instrument=inst, diagnostics=d)
    assert not [n for n in d if "texture" in n.message]
    text = (tmp_path / "a.inp").read_text(encoding="utf-8")
    [(_, block)] = _strs(text)
    [equation] = re.findall(r"scale_pks = ([^;]+);", block)
    tt = np.arange(10.0, 90.0, 0.05)
    model = compile_model(st, inst, rx.PatternData(
        two_theta=tt, intensity=np.ones_like(tt)), mode="rietveld")
    table = ParameterTable(st, inst)
    values = table.decode(table.x0())
    cell = phase.cell.lengths_angles()
    refl = model.phases[0].reflections
    factors = model._texture_factors(0, values, cell)
    assert np.ptp(factors) > 1e-2
    code = equation.replace("^", "**")
    for hkl, want in zip(refl.hkl, factors):
        for plane in _equivalents(phase.space_group, hkl)[:3]:
            got = eval(code, dict(zip("HKL", map(int, plane))),
                       {"D_spacing": gemmi.UnitCell(*cell).calculate_d(plane)})
            assert got == pytest.approx(want, rel=1e-10, abs=1e-12)


def test_a_free_texture_coefficient_refines_in_topas(tmp_path):
    phase = _textured("cubic", 4)
    phase.texture.coefficients["c4_1"].vary = True
    d = []
    st = rx.Structure(phases=[phase])
    rx.write_topas_inp(st, tmp_path / "a.inp", instrument=rx.Instrument.bragg_brentano(),
                       diagnostics=d)
    assert not [n for n in d if "refine flag" in n.message]
    text = (tmp_path / "a.inp").read_text(encoding="utf-8")
    assert re.search(r"^prm p0_texture_c4_1 0\.05", text, re.M)
    # without the geometry the series has no value, and the plain file says so
    rx.write_topas_inp(st, tmp_path / "b.inp", diagnostics=(d := []))
    assert "scale_pks" not in (tmp_path / "b.inp").read_text(encoding="utf-8")
    assert ["phases.0.texture.c4_1"] in [n.where for n in d]
