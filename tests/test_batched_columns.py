"""WP-1945: a Jacobian's width, position-shift and cell columns in one pass
per phase.

Each lone peak-chain column used to decode θ + h·e_c and call
``phase_peaks`` once per phase it touches.  The columns whose every path is
a width, a position shift or a cell parameter now share one decode and a
``phase_peaks`` call per phase (the cell columns their own), over a column
axis (``least_squares._batched_chain_columns``,
``forward.ColumnBatch``).  No arithmetic changes: each column meets the
same elementwise operations in the same order.  So the bar is the bytes,
and the oracle is the same Jacobian with the batch switched off
(``_COLUMN_BATCH_MIN`` past any column count), which is the per-column
path every column took before.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx import Instrument, PatternData
from rietx.model import compiled
from rietx.model.forward import ColumnBatch, compile_model
from rietx.optimize import least_squares as LS
from rietx.params.vector import AffineTie, ParameterTable
from rietx.schemas.common import Parameter
from rietx.schemas.instrument import Dispersion, RoughnessSuortti
from rietx.schemas.structure import (
    Cell,
    Phase,
    PreferredOrientation,
    StephensStrain,
)
from tests.test_biso_occ_columns import _atom, _structure


@pytest.fixture(autouse=True)
def _numpy_path():
    """Bit-identity, so the path is declared, never inherited
    (``tests/CLAUDE.md`` § Quoting numbers)."""
    was = compiled.set_enabled(False)
    try:
        yield
    finally:
        compiled.set_enabled(was)


#: the batched families, and two columns that take other branches beside them
WIDTH = ("instrument.profile.*", "phases.*.gauss_size", "phases.*.gauss_strain",
         "phases.*.lor_size", "phases.*.lor_strain")
SHIFT = ("instrument.zero_shift", "instrument.geometry.sample_*")
CELL = ("phases.*.cell.*",)
OTHER = ("phases.0.scale", "phases.0.atoms.1.biso")


def _cubic() -> Phase:
    """A rock-salt phase, so a second phase shares the instrument columns."""
    return Phase(
        name="rocksalt", space_group="F m -3 m",
        cell=Cell(a=Parameter(value=5.64), b=Parameter(value=5.64),
                  c=Parameter(value=5.64), alpha=Parameter(value=90.0),
                  beta=Parameter(value=90.0), gamma=Parameter(value=90.0)),
        scale=Parameter(value=2e-3),
        atoms=[_atom("Na", "Na", (0.0, 0.0, 0.0)),
               _atom("Cl", "Cl", (0.5, 0.5, 0.5))])


def _state(*, geometry="bb", corrections=False, two_phases=False,
           stephens=False, shape="tchz_pv", mode="rietveld",
           free=WIDTH + SHIFT + CELL + OTHER, ties=(), dispersion=True):
    """``(model, table)`` on ``test_biso_occ_columns``' P2₁/c phase.

    ``corrections`` turns on the intensity chain's factors a width or shift
    column passes through unchanged: anomalous dispersion, March-Dollase,
    extinction and absorption, and on the flat plate a Kα doublet and
    Suortti roughness.  The capillary takes a goniometer radius, so its two
    displacement offsets are rows (they are not batched).
    """
    structure = _structure(1.5 if corrections else 0.0)
    if two_phases:
        structure.phases.append(_cubic())
    if stephens:
        p = structure.phases[0]
        p.microstrain = StephensStrain.isotropic(800.0, p.cell)
    if geometry == "bb":
        ins = (Instrument.bragg_brentano(radiation="CuKa", mu_t=0.4, thickness_mm=0.2)
               if corrections else Instrument.bragg_brentano(radiation="CuKa1"))
    else:
        ins = Instrument.debye_scherrer(wavelength=1.5406, goniometer_radius_mm=300.0,
                                        mu_r=0.4 if corrections else None)
    if corrections and geometry == "bb":
        ins.geometry.surface_roughness = RoughnessSuortti(
            a=Parameter(value=0.9), b=Parameter(value=0.3))
    if corrections:
        ins.source.dispersion = Dispersion()
        structure.phases[0].preferred_orientation = PreferredOrientation(
            axis=(0, 0, 1), r=Parameter(value=0.85))
    if not dispersion:
        ins.source.dispersion = None
    ins.profile.w.value = 1e-2
    ins.profile.shape = shape
    grid = np.arange(10.0, 90.0, 0.02)
    pattern = PatternData(two_theta=grid.tolist(),
                          intensity=np.zeros_like(grid).tolist())
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    for glob in free:
        table.set_vary([glob], True)
    for target, source in ties:
        table.set_tie(target, AffineTie(terms=((source, 1.0),), const=0.0))
    if ties:
        table.refresh_ties()
    table.apply_to_models(structure, ins)
    model = compile_model(structure, ins, pattern, mode=mode,
                          moving_paths=set(table.moving_paths))
    return model, table


def _theta(table):
    """x0 moved off its stored values, so no column sits at a special point."""
    theta = table.x0()
    return theta + 1e-3 * np.cos(np.arange(len(theta)))


def _both(model, table, monkeypatch):
    """(batched J, per-column J, the batch sizes the batched build used)."""
    sizes: list[int] = []
    real = LS._batched_chain_columns

    def record(*args, **kwargs):
        sizes.append(len(args[5]))
        return real(*args, **kwargs)

    theta = _theta(table)
    monkeypatch.setattr(LS, "_batched_chain_columns", record)
    batched = LS._make_jacobian(model, table)(theta)
    monkeypatch.setattr(LS, "_batched_chain_columns", real)
    monkeypatch.setattr(LS, "_COLUMN_BATCH_MIN", 10 ** 9)
    oracle = LS._make_jacobian(model, table)(theta)
    monkeypatch.setattr(LS, "_COLUMN_BATCH_MIN", 2)
    return batched, oracle, sizes


def _assert_bytes(batched, oracle, table):
    differ = [p for c, p in enumerate(table.free_paths)
              if batched[:, c].tobytes() != oracle[:, c].tobytes()]
    assert not differ, differ


def _n_admitted(model, table) -> int:
    """How many of the table's columns the batch should take."""
    identities = LS._column_identities(table, LS._column_extras(table))
    return sum(LS._batch_admits(model, table, ident) for ident in identities)


@pytest.mark.parametrize("geometry", ["bb", "ds"])
@pytest.mark.parametrize("corrections", [False, True], ids=["plain", "corrections"])
def test_width_and_shift_columns_are_the_per_column_bytes(geometry, corrections,
                                                          monkeypatch):
    model, table = _state(geometry=geometry, corrections=corrections)
    batched, oracle, sizes = _both(model, table, monkeypatch)
    assert sizes == [_n_admitted(model, table)]
    # March-Dollase and extinction route the four cell columns per column
    assert sizes[0] >= (10 if corrections else 14)
    _assert_bytes(batched, oracle, table)
    assert np.any(batched != 0.0)


@pytest.mark.parametrize("case", ["two_phases", "stephens", "voigt", "lebail"])
def test_each_admitted_correction_keeps_the_bytes(case, monkeypatch):
    """Two phases (an instrument column reaches both, a phase's own column
    one, and the rock-salt phase's cell shares its orbit sums), a Stephens
    block (Λ(hkl) in every width, and d in Λ), the true Voigt's width pair,
    and Le Bail's extracted intensities."""
    kwargs = {"two_phases": dict(two_phases=True),
              "stephens": dict(stephens=True),
              "voigt": dict(shape="voigt"),
              "lebail": dict(mode="lebail", free=WIDTH + SHIFT + CELL)}[case]
    model, table = _state(**kwargs)
    batched, oracle, sizes = _both(model, table, monkeypatch)
    assert sizes == [_n_admitted(model, table)]
    _assert_bytes(batched, oracle, table)


@pytest.mark.parametrize("under", [0.3, 0.0])
def test_a_width_under_the_floor_keeps_the_bytes(under, monkeypatch):
    """The (333)/(511) peak under the Γ_G² floor, and on it: the batch takes
    the width's first-order change on the same rows as the lone column
    (WP-1955)."""
    from tests.test_cross_backend import _state_width_on_the_floor

    model, table, _extras = _state_width_on_the_floor(under)
    monkeypatch.setattr(sys.modules[__name__], "_theta", lambda t: t.x0())
    batched, oracle, sizes = _both(model, table, monkeypatch)
    assert sizes == [_n_admitted(model, table)]
    _assert_bytes(batched, oracle, table)


def test_a_tie_across_phases_is_batched_on_what_it_reaches(monkeypatch):
    """Phase 1's Lorentzian size follows phase 0's, so the column moves both
    phases' widths, and it still lands on the per-column bytes."""
    model, table = _state(two_phases=True,
                          ties=[("phases.1.lor_size", "phases.0.lor_size")])
    assert "phases.1.lor_size" not in table.free_paths
    batched, oracle, sizes = _both(model, table, monkeypatch)
    assert sizes == [_n_admitted(model, table)]
    _assert_bytes(batched, oracle, table)


def test_a_batch_of_one_takes_the_plain_path(monkeypatch):
    """Design rule 3: a lone admitted column is the per-column call."""
    model, table = _state(free=("instrument.zero_shift", *OTHER))
    batched, oracle, sizes = _both(model, table, monkeypatch)
    assert sizes == []
    _assert_bytes(batched, oracle, table)


def test_a_cell_column_leaves_the_others_on_the_memo(monkeypatch):
    """A cell column makes |F|² an array, so it takes its own batch: the
    width and shift columns beside it read |F|² off the memo, and the
    batched Jacobian builds exactly one |F|² per free cell column."""
    from rietx.model import forward as FW

    model, table = _state(two_phases=True)
    theta = _theta(table)
    jac = LS._make_jacobian(model, table)
    jac(theta)
    built = {"n": 0}
    one, cols = FW.structure_factors_squared, FW.structure_factors_squared_columns

    def count_one(*a, **k):
        built["n"] += 1
        return one(*a, **k)

    def count_cols(hkl, d, *a, **k):
        built["n"] += len(d)
        return cols(hkl, d, *a, **k)

    monkeypatch.setattr(FW, "structure_factors_squared", count_one)
    monkeypatch.setattr(FW, "structure_factors_squared_columns", count_cols)
    jac(theta)
    n_cell = sum(".cell." in p for p in table.free_paths)
    assert n_cell >= 2
    assert built["n"] == n_cell


def test_the_batched_decode_is_k_decodes():
    """Design rule 2: one product over K stepped vectors, bit-equal to K
    ``decode`` calls, ties included."""
    _model, table = _state(two_phases=True,
                           ties=[("phases.1.lor_size", "phases.0.lor_size")])
    theta = _theta(table)
    batch = list(range(len(table.free_paths)))
    hs = 1e-6 * (1.0 + np.arange(len(batch)))
    _moved, rows, P = LS._batched_decode(table, theta, batch, hs)
    for k, c in enumerate(batch):
        tp = theta.copy()
        tp[c] += hs[k]
        one = table.decode(tp)
        for i, r in enumerate(rows):
            path = table.entries[int(r)].path
            assert np.float64(one[path]).tobytes() == P[i, k].tobytes(), (c, path)


def test_the_memo_never_stores_a_batched_block(monkeypatch):
    """Design rule 5: after a batched Jacobian every memoised block has the
    one-column shape, and the batch's own blocks were built outside it."""
    model, table = _state(two_phases=True)
    _both(model, table, monkeypatch)
    for cp in model.phases:
        for slot in cp.scalar_cache.values():
            entries = ([] if slot.pin is None else [slot.pin]) + slot.recent
            for _key, value in entries:
                for arr in _arrays(value):
                    assert arr.ndim <= 1


def _arrays(value):
    if isinstance(value, np.ndarray):
        yield value
    elif isinstance(value, (list, tuple)):
        for v in value:
            yield from _arrays(v)


def test_a_batch_read_in_a_key_builds_outside_the_memo():
    """The ``ColumnBatch`` refuses a varied entry only while a key is
    being built, and hands it back otherwise."""
    batch = ColumnBatch({"a": 1.0, "b": 2.0}, {"b": np.array([[2.0], [3.0]])})
    assert batch["a"] == 1.0
    assert batch["b"].shape == (2, 1)
    batch.keying = True
    assert batch["a"] == 1.0
    with pytest.raises(Exception, match="b"):
        batch["b"]
    with pytest.raises(Exception, match="b"):
        batch.get("b")


def test_the_refused_corrections_route_per_column():
    """Design rule 6: each refusal is a named predicate, so its columns
    take the per-column path."""
    model, table = _state()
    width = ("instrument.profile.u", [], True)
    shift = ("instrument.zero_shift", [], True)
    assert LS._batch_admits(model, table, width)
    assert LS._batch_admits(model, table, shift)
    cell = ("phases.0.cell.a", [], True)
    assert LS._batch_admits(model, table, cell)
    assert not LS._batch_admits(model, table, ("phases.0.scale", [], True))
    # a width column moving a scale through a tie is not all batched families
    assert not LS._batch_admits(model, table,
                                ("phases.0.lor_size", ["phases.0.scale"], False))
    # an instrument shift equation reads the shift scalar by scalar
    model.inst_shift = object()
    assert not LS._batch_admits(model, table, shift)
    assert not LS._batch_admits(model, table, cell)
    assert LS._batch_admits(model, table, width)
    model.inst_shift = None
    # a phase equation or a magnetic family on any phase the column reaches
    model.phases[0].peq = object()
    assert not LS._batch_admits(model, table, width)
    model.phases[0].peq = None
    monkey = model.mag_split
    model.mag_split = lambda ip: True
    assert not LS._batch_admits(model, table, width)
    model.mag_split = monkey
    # a cell column of a phase whose intensity reads the cell outside d
    cp = model.phases[0]
    for name, value in (("po_axis", (0, 0, 1)), ("tex_basis", object()),
                        ("magnetic", object()), ("skip_extinction", False)):
        was = getattr(cp, name)
        setattr(cp, name, value)
        assert not LS._batch_admits(model, table, cell), name
        assert LS._batch_admits(model, table, width), name
        setattr(cp, name, was)
    # a table with derived rows decodes them in python per column
    table.derived = True
    assert not LS._batch_admits(model, table, width)


@pytest.mark.parametrize("dispersion", [True, False], ids=["dispersion", "none"])
@pytest.mark.parametrize("blocks", [False, True], ids=["one-block", "split"])
def test_the_shared_orbit_sums_are_each_cell_alone(dispersion, blocks, monkeypatch):
    """``structure_factors_squared_columns`` against one
    ``structure_factors_squared`` per row of d, byte for byte, with the
    sites split over several orbit blocks or in one."""
    from rietx.crystallography import structure_factor as SF
    from rietx.crystallography.lattice import d_spacings

    if blocks:
        monkeypatch.setattr(SF, "_SITE_BLOCK_ELEMENTS", 64)
    model, table = _state(two_phases=True, dispersion=dispersion)
    assert (model.phases[1].sites.f_anom is not None) == dispersion
    cp = model.phases[1]
    values = table.decode(_theta(table))
    xyz, occ, biso, _u, _a = model._site_values(1, values, model._phase_cell(1, values))
    d = np.stack([d_spacings(cp.reflections.index, a, a, a, 90.0, 90.0, 90.0)
                  for a in (5.60, 5.64, 5.6400001, 5.70)])
    rows = SF.structure_factors_squared_columns(cp.reflections.hkl, d, cp.sites,
                                                xyz, occ, biso)
    for k, dk in enumerate(d):
        one = SF.structure_factors_squared(cp.reflections.hkl, dk, cp.sites,
                                           xyz, occ, biso)
        assert one.tobytes() == rows[k].tobytes(), k


def test_a_phase_with_no_sites_has_zero_columns():
    """A phase with no sites returns K rows of zeros and builds no orbit
    sum, which would raise on an empty site list (WP-2374, faults 2202-01
    and -02: inverting the empty-site test passed every other test)."""
    from rietx.crystallography import structure_factor as SF

    sites = SF.PhaseSites(ops=[], species=[], aniso=[])
    rows = SF.structure_factors_squared_columns(
        np.array([[1, 0, 0]]), np.array([[2.0], [2.1]]), sites,
        np.zeros((0, 3)), np.zeros(0), np.zeros(0))
    assert rows.shape == (2, 1)
    assert not rows.any()


@pytest.fixture(scope="module")
def bench():
    """``examples/bench_refinement.py`` imported once, as
    ``test_bench_refinement.py``'s fixture of the same name imports it."""
    path = Path(__file__).resolve().parent.parent / "examples" / "bench_refinement.py"
    spec = importlib.util.spec_from_file_location("bench_refinement", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["bench_refinement"] = module
    spec.loader.exec_module(module)
    return module


@pytest.mark.slow
@pytest.mark.parametrize("case", ["trigger", "cpd-1a", "nac"])
def test_every_jacobian_of_a_bench_fit_is_the_per_column_bytes(bench, case,
                                                                monkeypatch):
    """The three fits the WP sized itself on, every Jacobian built both
    ways at every state the solver visits, and the fit's answer unchanged."""
    try:
        setup = {c.key: c for c in bench.CASES}[case].build()
    except FileNotFoundError as exc:
        pytest.skip(str(exc))
    real = LS._make_jacobian
    seen = {"jacobians": 0, "batched": 0}
    real_batch = LS._batched_chain_columns

    def counted(*args, **kwargs):
        seen["batched"] += len(args[5])
        return real_batch(*args, **kwargs)

    def both(model, table):
        jac = real(model, table)

        def inner(theta):
            out = jac(theta)
            LS._COLUMN_BATCH_MIN = 10 ** 9
            try:
                oracle = jac(theta)
            finally:
                LS._COLUMN_BATCH_MIN = 2
            assert out.tobytes() == oracle.tobytes()
            seen["jacobians"] += 1
            return out
        return inner

    monkeypatch.setattr(LS, "_make_jacobian", both)
    monkeypatch.setattr(LS, "_batched_chain_columns", counted)
    ref = rx.Refinement(setup.structure.model_copy(deep=True),
                        setup.instrument.model_copy(deep=True), history=False)
    ref.fit(setup.data, plan=setup.plan, mode=setup.mode,
            two_theta_limits=setup.limits)
    assert seen["jacobians"] > 10
    assert seen["batched"] > seen["jacobians"]
