"""WP-2382 — a manual background: a curve drawn through points the user places.

The kind is linear in its heights, so the checks are exactness checks: the
cardinal rows against an independent derivation of the natural cubic spline,
and the Jacobian against a 100 % physical step (root CLAUDE.md § Invariants,
the linear-model oracle).  The fits are the WP's probe on the built kind,
one seed each (``docs/wp/2382-probe/probe3.py`` runs eight): refined points
recover the structure on broad peaks, held ones bias it and the report's
held-point check says so, and on sharp peaks the check stays quiet.
"""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pytest
from scipy.ndimage import uniform_filter1d

import rietx as rx
from rietx.background.models import manual_design_matrix
from rietx.model.forward import compile_model
from rietx.optimize.least_squares import _make_jacobian
from rietx.params.vector import ParameterTable
from rietx.refine import BACKGROUND_POINT_Z
from rietx.schemas.instrument import BackgroundChebyshev, BackgroundManual
from tests.test_schemas import make_lab6

_OUT = Path(__file__).parent / "output"
TT = np.arange(4.0, 50.0, 0.01)
BISO = {"La": 0.30, "B": 0.40}
LEVEL, RATIO = 300.0, 20.0
SHARP, BROAD = 0.03, 0.40          # Lorentzian size width: FWHM about 0.03° and 0.4°


# ----------------------------------------------------------------------
# the synthetic case (WP-2382's probe, docs/wp/2382-probe/)
# ----------------------------------------------------------------------
def _true_background():
    hump = 0.35 * np.exp(-4 * np.log(2) * ((TT - 22.0) / 9.0) ** 2)
    return LEVEL * (1.0 + 1.2 * np.exp(-(TT - 4.0) / 8.0) + hump)


def _phase(lor_size, start=False):
    p = make_lab6().phases[0]
    p.scale.value = 1.0
    for a in p.atoms:
        a.biso.value = 1.0 if start else BISO[a.label]
    if start:
        for n in "abc":
            getattr(p.cell, n).value *= 1 + 3e-4
    p.lor_size.value, p.lor_strain.value = lor_size, 0.0
    p.lor_size.vary = p.lor_strain.vary = False
    return p


def _instrument(bkg):
    ins = rx.Instrument.debye_scherrer(wavelength=0.7)
    ins.source.dispersion = None            # declared, never inherited
    ins.profile.w.value = 0.0016
    ins.background = bkg
    return ins


def _simulate(lor_size, seed=0):
    s = rx.Structure(phases=[_phase(lor_size)])
    ins = _instrument(BackgroundChebyshev.with_terms(1, vary=False))
    m = compile_model(s, ins, rx.PatternData(two_theta=TT.tolist(),
                                             intensity=[1.0] * len(TT)))
    t = ParameterTable(s, ins)
    pk = np.asarray(m.evaluate(t.decode(t.x0())))
    k = RATIO * LEVEL / pk.max()
    y = np.random.default_rng(seed).poisson(_true_background() + k * pk).astype(float)
    return rx.PatternData(two_theta=TT.tolist(), intensity=y.tolist(),
                          sigma=np.sqrt(np.maximum(y, 1)).tolist()), k


def _clicked(y, n=12):
    """n troughs as a person clicks them, at the mean of 21 channels there."""
    ys = uniform_filter1d(y, 41, mode="nearest")
    nominal = np.linspace(0, len(y) - 1, n).astype(int)
    half = max((len(y) // (n - 1)) // 3, 25)
    out = []
    for c in nominal:
        lo, hi = max(c - half, 0), min(c + half, len(y))
        i = lo + int(np.argmin(ys[lo:hi]))
        i = 0 if c == 0 else len(y) - 1 if c == len(y) - 1 else i
        a, z = max(i - 10, 0), min(i + 11, len(y))
        out.append((float(TT[i]), float(y[a:z].mean())))
    pts = sorted(dict(out).items())
    return [p[0] for p in pts], [p[1] for p in pts]


def _fit(lor_size, *, curve="cubic", hold=(), seed=0):
    data, k = _simulate(lor_size, seed)
    xs, hs = _clicked(np.asarray(data.intensity))
    s = rx.Structure(phases=[_phase(lor_size, start=True)])
    s.phases[0].scale.value = 1.1 * k
    S = rx.Stage
    plan = rx.RefinementPlan(stages=[
        S("scale", ["phases.*.scale", "instrument.background.*"]),
        S("cell", ["phases.*.cell.*"]), S("biso", ["phases.*.atoms.*.biso"])])
    ref = rx.Refinement(s, _instrument(BackgroundManual.from_points(xs, hs, curve=curve)),
                        history=False)
    for glob in hold:
        ref.hold(glob)
    return ref, ref.fit(data, plan=plan, telemetry=False), k, (xs, hs)


def _plot(result, stem):
    """obs/calc/diff PNGs to tests/output/, whole range and the hump."""
    from rietx.viz.plots import plot_result

    _OUT.mkdir(exist_ok=True)
    plot_result(result, path=str(_OUT / f"{stem}.png"))
    plot_result(result, path=str(_OUT / f"{stem}_zoom.png"),
                two_theta_limits=(15.0, 30.0))


def _codes(result, code):
    return [d for d in result.diagnostics if d.code == code]


# ----------------------------------------------------------------------
# the curves
# ----------------------------------------------------------------------
def _natural_spline(x, y, t):
    """The natural cubic spline through (x, y) at t, from its textbook
    derivation and sharing nothing with scipy: the second derivatives M at the
    points solve h₍ᵢ₋₁₎M₍ᵢ₋₁₎ + 2(h₍ᵢ₋₁₎+hᵢ)Mᵢ + hᵢM₍ᵢ₊₁₎ = 6(Δᵢ − Δ₍ᵢ₋₁₎), with
    Δᵢ the slope of interval i and M₀ = Mₙ = 0 (de Boor 1978, ch. IV)."""
    n = len(x)
    h = np.diff(x)
    slope = np.diff(y) / h
    A = np.zeros((n, n))
    rhs = np.zeros(n)
    A[0, 0] = A[-1, -1] = 1.0
    for i in range(1, n - 1):
        A[i, i - 1], A[i, i], A[i, i + 1] = h[i - 1], 2 * (h[i - 1] + h[i]), h[i]
        rhs[i] = 6 * (slope[i] - slope[i - 1])
    M = np.linalg.solve(A, rhs)
    i = np.clip(np.searchsorted(x, t, side="right") - 1, 0, n - 2)
    a, b = x[i + 1] - t, t - x[i]
    return (M[i] * a ** 3 / (6 * h[i]) + M[i + 1] * b ** 3 / (6 * h[i])
            + (y[i] / h[i] - M[i] * h[i] / 6) * a + (y[i + 1] / h[i] - M[i + 1] * h[i] / 6) * b)


def test_the_cubic_rows_are_the_natural_spline_of_the_derivation():
    """Σ h_k L_k against the derivation, at uneven points and random heights."""
    x = np.array([4.0, 6.5, 13.0, 14.0, 27.5, 41.0, 50.0])
    rng = np.random.default_rng(3)
    grid = np.linspace(4.0, 50.0, 2001)
    D = manual_design_matrix(grid, x, "cubic")
    for _ in range(3):
        y = rng.uniform(50.0, 500.0, len(x))
        truth = _natural_spline(x, y, grid)
        assert np.max(np.abs(y @ D - truth)) <= 1e-11 * np.max(np.abs(truth))
    # a cardinal row passes through 1 at its point and 0 at the others
    at_points = manual_design_matrix(x, x, "cubic")
    assert np.allclose(at_points, np.eye(len(x)), atol=1e-14)


def test_straight_lines_are_the_interpolation_through_the_heights():
    x = np.array([4.0, 9.0, 30.0, 50.0])
    y = np.array([400.0, 310.0, 330.0, 280.0])
    grid = np.linspace(4.0, 50.0, 501)
    D = manual_design_matrix(grid, x, "linear")
    assert np.max(np.abs(y @ D - np.interp(grid, x, y))) <= 1e-12 * 400.0


@pytest.mark.parametrize("curve", ["cubic", "linear"])
def test_two_points_are_a_straight_line_under_either_curve(curve):
    grid = np.linspace(10.0, 40.0, 301)
    D = manual_design_matrix(grid, [10.0, 40.0], curve)
    assert np.max(np.abs(np.array([100.0, 40.0]) @ D
                         - (100.0 - 2.0 * (grid - 10.0)))) <= 1e-12


def test_a_channel_the_points_do_not_cover_is_refused():
    """Within one channel step the end value is carried; past it, refused."""
    grid = np.arange(10.0, 40.0001, 0.01)
    manual_design_matrix(grid, [10.005, 39.995], "cubic")
    with pytest.raises(ValueError, match="manual background's points span"):
        manual_design_matrix(grid, [12.0, 40.0], "cubic")
    with pytest.raises(ValueError, match="above"):
        manual_design_matrix(grid, [10.0, 35.0], "linear")


# ----------------------------------------------------------------------
# the schema
# ----------------------------------------------------------------------
def test_the_schema_refuses_what_draws_no_curve():
    p = rx.Parameter
    with pytest.raises(ValueError, match="at least 2 points"):
        BackgroundManual(two_theta=[10.0], heights=[p(value=1.0)])
    with pytest.raises(ValueError, match="strictly increasing"):
        BackgroundManual(two_theta=[10.0, 30.0, 20.0], heights=[p(value=1.0)] * 3)
    with pytest.raises(ValueError, match="strictly increasing"):
        BackgroundManual(two_theta=[10.0, 10.0], heights=[p(value=1.0)] * 2)
    with pytest.raises(ValueError, match="one height per point"):
        BackgroundManual(two_theta=[10.0, 20.0], heights=[p(value=1.0)])
    with pytest.raises(ValueError):
        BackgroundManual(two_theta=[10.0, 20.0], heights=[p(value=1.0)] * 2,
                         curve="pchip")


def test_from_points_sorts_and_leaves_every_height_undecided():
    """A new point is the plan's, or the caller's to set (WP-2341 D8, ruled
    2026-12-22); the window ticks the ones a person places."""
    bkg = BackgroundManual.from_points([50.0, 10.0, 30.0], [5.0, 3.0, 4.0])
    assert bkg.two_theta == [10.0, 30.0, 50.0]
    assert [h.value for h in bkg.heights] == [3.0, 4.0, 5.0]
    assert all(h.vary is None for h in bkg.heights)
    refined = BackgroundManual.from_points([10.0, 30.0], [3.0, 4.0], vary=True)
    assert all(h.vary is True for h in refined.heights)
    assert bkg.curve == "cubic"
    again = rx.Instrument.model_validate_json(
        _instrument(bkg).model_dump_json())
    assert again.background == bkg


def test_the_heights_are_parameters_named_for_what_they_are():
    ins = _instrument(BackgroundManual.from_points([4.0, 20.0, 50.0], [1.0, 2.0, 3.0]))
    table = ParameterTable(rx.Structure(phases=[_phase(SHARP)]), ins)
    paths = [e.path for e in table.entries if e.path.startswith("instrument.background.")]
    assert paths == ["instrument.background.h0", "instrument.background.h1",
                     "instrument.background.h2"]
    assert rx.help_for("instrument.background.h1").title == "Manual background height"


def test_a_time_of_flight_bank_refuses_it():
    from rietx.model.forward_tof import compile_tof_model

    bank = rx.Instrument.tof_neutron_bank(difc=12000.0, two_theta_bank_deg=90.0)
    bank.background = BackgroundManual.from_points([1000.0, 9000.0], [1.0, 1.0])
    tof = np.linspace(2000.0, 8000.0, 400)
    data = rx.PatternData(tof=tof.tolist(), intensity=[10.0] * len(tof),
                          intensity_basis="counts")
    with pytest.raises(ValueError, match="manual background"):
        compile_tof_model(rx.Structure(phases=[_phase(0.0)]), bank, data)


# ----------------------------------------------------------------------
# the Jacobian
# ----------------------------------------------------------------------
@pytest.mark.parametrize("curve", ["cubic", "linear"])
def test_a_hundred_percent_step_reproduces_each_height_column(curve):
    """The model is linear in a height, so a physical difference quotient has
    no truncation error at any step, and the sharpest oracle is a 100 % one
    (WP-1121).  The analytic column is −L_k/σ."""
    data, _ = _simulate(SHARP)
    xs, hs = _clicked(np.asarray(data.intensity))
    s = rx.Structure(phases=[_phase(SHARP)])
    ins = _instrument(BackgroundManual.from_points(xs, hs, curve=curve))
    table = ParameterTable(s, ins)
    table.set_vary(["instrument.background.*"], True)
    model = compile_model(s, ins, data, moving_paths=set(table.moving_paths))
    theta = table.x0()
    jac = np.asarray(_make_jacobian(model, table)(theta))[:len(model.tt)]
    values = table.decode(theta)
    base = np.asarray(model.evaluate(values))
    for k in (0, 5, len(hs) - 1):
        path = f"instrument.background.h{k}"
        stepped = dict(values)
        stepped[path] = 2.0 * values[path]
        quotient = (np.asarray(model.evaluate(stepped)) - base) / values[path]
        column = jac[:, list(table.free_paths).index(path)]
        assert np.max(np.abs(-column * model.sigma - quotient)) <= 1e-9 * np.max(quotient)


# ----------------------------------------------------------------------
# fits
# ----------------------------------------------------------------------
def test_refined_points_recover_the_structure_on_broad_peaks():
    """Twelve refined cubic points leave both Biso near the truth (8 seeds in
    probe3: means of −0.13 and −0.3 esd; here one seed, inside 2 esd)."""
    _ref, res, k, _pts = _fit(BROAD)
    _plot(res, "manual_background_broad_refined")
    P = {p.path: p for p in res.parameters}
    for label in BISO:
        b = P[f"phases.0.atoms.{label}.biso"]
        assert abs(b.value - BISO[label]) < 2.0 * b.stderr, (label, b.value, b.stderr)
    assert abs(P["phases.0.scale"].value / k - 1) < 0.01
    assert not _codes(res, "BACKGROUND_POINTS_HELD")
    assert sum(p.path.startswith("instrument.background.h") for p in res.parameters) == 12


def test_held_points_bias_broad_peaks_and_the_check_names_them():
    """Held, the clicked troughs still hold peak tails: La's Biso comes out
    about 0.6 Å² high and the scale about 6 % low, and the check fires at
    five or six of twelve points (probe5, 16 seeds), each below the cut."""
    _ref, res, k, (xs, _hs) = _fit(BROAD, hold=["instrument.background.h*"])
    _plot(res, "manual_background_broad_held")
    P = {p.path: p for p in res.parameters}
    assert P["phases.0.atoms.La.biso"].value - BISO["La"] > 0.3
    assert P["phases.0.scale"].value / k - 1 < -0.03
    held = _codes(res, "BACKGROUND_POINTS_HELD")
    assert len(held) == 1 and len(held[0].where) == 12
    above = _codes(res, "BACKGROUND_POINT_ABOVE_DATA")
    assert len(above) == 1 and above[0].level == "warning"
    assert len(above[0].where) >= 4
    assert above[0].value <= BACKGROUND_POINT_Z
    assert "instrument.background.h" in above[0].suggestion


def test_held_points_on_sharp_peaks_raise_no_warning():
    _ref, res, _k, _pts = _fit(SHARP, hold=["instrument.background.h*"])
    _plot(res, "manual_background_sharp_held")
    assert len(_codes(res, "BACKGROUND_POINTS_HELD")) == 1
    assert not _codes(res, "BACKGROUND_POINT_ABOVE_DATA")


def test_correct_held_points_under_a_too_wide_profile_raise_no_warning():
    """The maintainer's ruling of 2026-12-18: the check never fires on a
    correct point.  Held on the true background with the Lorentzian width
    held 30 % too wide, the calculated tails run above the data in the
    troughs, the lowest correct reading of probe5's 16 seeds (−12.6)."""
    data, k = _simulate(BROAD)
    xs = list(np.linspace(TT[0], TT[-1], 12))
    hs = list(np.interp(xs, TT, _true_background()))
    s = rx.Structure(phases=[_phase(1.3 * BROAD, start=True)])
    s.phases[0].scale.value = 1.1 * k
    S = rx.Stage
    plan = rx.RefinementPlan(stages=[
        S("scale", ["phases.*.scale"]), S("cell", ["phases.*.cell.*"]),
        S("biso", ["phases.*.atoms.*.biso"])])
    ref = rx.Refinement(s, _instrument(BackgroundManual.from_points(xs, hs)), history=False)
    ref.hold("instrument.background.h*")
    res = ref.fit(data, plan=plan, telemetry=False)
    _plot(res, "manual_background_broad_true_points_wide_profile")
    held = _codes(res, "BACKGROUND_POINTS_HELD")
    assert len(held) == 1
    reads = [float(r) for r in re.findall(r"reads (-?[0-9.]+)", held[0].message)]
    assert BACKGROUND_POINT_Z < min(reads) < -5.0     # the misfit reads low, above the cut
    assert not _codes(res, "BACKGROUND_POINT_ABOVE_DATA")


def test_one_held_height_stays_where_it_was_put_through_the_plan():
    """A held point is the package's hold: no plan glob frees it."""
    ref, res, _k, (_xs, hs) = _fit(SHARP, curve="linear",
                                   hold=["instrument.background.h3"])
    _plot(res, "manual_background_sharp_one_held")
    heights = ref.instrument.background.heights
    assert heights[3].value == hs[3]
    assert sum(abs(h.value - h0) > 0 for h, h0 in zip(heights, hs)) == 11
    held = _codes(res, "BACKGROUND_POINTS_HELD")
    assert held[0].where == ["instrument.background.h3"]


# ----------------------------------------------------------------------
# exports
# ----------------------------------------------------------------------
def test_the_cif_calls_a_held_curve_an_estimate():
    from rietx.io.exporters import _background_description

    ins = _instrument(BackgroundManual.from_points([4.0, 20.0, 50.0], [1.0, 2.0, 3.0]))
    every = frozenset(f"instrument.background.h{k}" for k in range(3))
    assert "natural cubic spline through 3 user-placed points" in \
        _background_description(ins, every)
    assert "every height refined" in _background_description(ins, every)
    assert "an estimate held at the user-placed heights" in \
        _background_description(ins, frozenset())
    assert "1 of 3 heights an estimate held" in \
        _background_description(ins, every - {"instrument.background.h1"})
    assert "measured" not in _background_description(ins, frozenset())


@pytest.mark.parametrize("curve", ["linear", "cubic"])
def test_the_fullprof_file_carries_the_points_and_their_codes(tmp_path, curve):
    from rietx.io.projects.fullprof import read_fullprof_pcr, write_fullprof_pcr

    xs, hs = [4.0, 20.0, 35.0, 50.0], [400.0, 300.0, 320.0, 280.0]
    # the writer's own instrument: an unpolarised beam, the default dispersion
    ins = rx.Instrument.debye_scherrer(wavelength=0.7)
    ins.source.polarization.value = 0.5
    ins.background = BackgroundManual.from_points(xs, hs, curve=curve)
    for k, height in enumerate(ins.background.heights):
        height.vary = k != 2
    path = tmp_path / "manual.pcr"
    diagnostics: list = []
    write_fullprof_pcr(rx.Structure(phases=[_phase(SHARP)]), path, instrument=ins,
                       diagnostics=diagnostics)
    model = read_fullprof_pcr(path)
    assert model.control["nba"] == 4
    assert [(x, v.value) for x, v in model.background] == list(zip(xs, hs))
    codes = [v.codeword for _, v in model.background]
    assert codes[2] == 0.0 and all(c % 10 == 1.0 for c in codes[:2] + codes[3:])
    straightened = [d for d in diagnostics if d.code == "FULLPROF_BACKGROUND_STRAIGHTENED"]
    assert len(straightened) == (curve == "cubic")


@pytest.mark.parametrize("curve", ["cubic", "linear"])
def test_the_topas_pieces_draw_the_curve_rietx_fits(curve):
    """Each ``fit_obj``'s expression, evaluated as TOPAS reads it, is the
    point's cardinal row, end values carried past the points."""
    from rietx.io.projects.topas_input import _manual_items
    from rietx.io.projects.topas_refined import Expr

    bkg = BackgroundManual.from_points([4.0, 9.0, 22.0, 31.0, 50.0], [1.0] * 5, curve=curve)

    class _Free:
        def affine(self, path, value):
            return path

    exprs = [item for item in _manual_items(bkg, _Free()) if isinstance(item, Expr)]
    grid = np.linspace(3.99, 50.01, 3001)
    design = manual_design_matrix(np.clip(grid, 4.0, 50.0), bkg.two_theta, curve)

    def If(cond, a, b):                     # noqa: N802 - TOPAS's own name
        return np.where(cond, a, b)

    for k, expr in enumerate(exprs):
        body = expr.template.replace("{0}", "1").replace("^", "**")
        drawn = eval(body, {"If": If, "X": grid})  # noqa: S307 - our own text
        assert np.max(np.abs(drawn - design[k])) <= 1e-9, k


def _joint(seeds, held):
    """A joint fit of ``_fit``'s broad case, one manual background a pattern."""
    from rietx.joint import JointRefinement

    data, instruments, structures = [], [], []
    for h, seed in enumerate(seeds):
        d, k = _simulate(BROAD, seed)
        points = BackgroundManual.from_points(
            *_clicked(np.asarray(d.intensity)), vary=False if h in held else None)
        s = rx.Structure(phases=[_phase(BROAD, start=True)])
        s.phases[0].scale.value = 1.1 * k
        data.append(d)
        instruments.append(_instrument(points))
        structures.append(s)
    S = rx.Stage
    plan = rx.RefinementPlan(stages=[
        S("scale", ["phases.*.scale", "instrument.background.*"]),
        S("cell", ["phases.*.cell.*"]), S("biso", ["phases.*.atoms.*.biso"])])
    ref = JointRefinement(structures, instruments)
    return ref, ref.fit(data, plan=plan)


def test_a_joint_fit_of_one_pattern_draws_the_single_fits_curve():
    """One pattern fitted jointly is that pattern fitted alone (WP-2382)."""
    single, alone, *_ = _fit(BROAD)
    ref, res = _joint([0], held=())
    fitted = [p.value for p in ref.mtable.instruments[0].background.heights]
    for value, other in zip(fitted, single.instrument.background.heights, strict=True):
        assert abs(value - other.value) < 0.01 * other.stderr
    one = res.for_pattern(0)
    _plot(one, "manual_background_joint_of_one")
    assert one.statistics.rwp == pytest.approx(alone.statistics.rwp, rel=1e-6)


def test_a_joint_fit_reads_each_patterns_held_points():
    """The held-point check on the pattern whose points are held, and there only."""
    ref, res = _joint([0, 1], held={1})
    start = _clicked(np.asarray(_simulate(BROAD, 1)[0].intensity))[1]
    assert [p.value for p in ref.mtable.instruments[1].background.heights] == start
    for h in range(2):
        one = res.for_pattern(h)
        _plot(one, f"manual_background_joint_{h}")
        assert len(_codes(one, "BACKGROUND_POINTS_HELD")) == h
        assert len(_codes(one, "BACKGROUND_POINT_ABOVE_DATA")) == h


def test_a_height_no_stage_freed_is_not_reported_as_held():
    """Held is the user's hold, never "not free in the last stage": a plan
    that frees only the scale moves no height and holds none (code review)."""
    data, k = _simulate(SHARP)
    xs, hs = _clicked(np.asarray(data.intensity))
    s = rx.Structure(phases=[_phase(SHARP)])
    s.phases[0].scale.value = 1.1 * k
    ref = rx.Refinement(s, _instrument(BackgroundManual.from_points(xs, hs)),
                        history=False)
    # a placed point is set to refine, which a plan freeing no height refuses
    # (WP-2341, D1); left to the plan, the heights are what this test asks about
    ref.set_vary("instrument.background.h*", None)
    plan = rx.RefinementPlan(stages=[rx.Stage("scale", ["phases.*.scale"])])
    res = ref.fit(data, plan=plan, telemetry=False)
    assert not _codes(res, "BACKGROUND_POINTS_HELD")


def test_a_fit_from_the_flags_asks_about_points_nobody_decided():
    """Held points put the scale 6 % low, so silence is not an answer (D8)."""
    data, k = _simulate(BROAD)
    xs, hs = _clicked(np.asarray(data.intensity))
    s = rx.Structure(phases=[_phase(BROAD, start=True)])
    s.phases[0].scale.value = 1.1 * k
    ref = rx.Refinement(s, _instrument(BackgroundManual.from_points(xs, hs)),
                        history=False)
    ref.set_vary(["phases.0.scale", "phases.*.atoms.*.biso"], True)
    with pytest.raises(ValueError, match=r"instrument\.background\.\*"):
        ref.fit(data, telemetry=False)
    ref.set_vary("instrument.background.*", True)
    ref.fit(data, telemetry=False)
    assert ref.structure.phases[0].scale.value == pytest.approx(k, rel=0.02)
