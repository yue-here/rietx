"""The compiled tier (WP-1115, a Rust wheel since WP-1940) against the numpy
path it accelerates.

Two things are checked here and they are different in kind.

**The arithmetic**, at the bar each kernel claims in ``model/compiled.py``:

* the **scatter** is bit-identical, and that is not a tolerance dressed up as
  one — no library function enters the sum, so the two implementations perform
  the same IEEE operations in the same order and the assertion is on the raw
  bit pattern;
* the **profile kernels** agree to rounding — 1e-13 relative, WP-1112's bar —
  and on symmetric rows they are bit-identical *where that was measured*.
  Which is a property of the platform rather than of the code: the symmetric
  kernels call the C library's ``exp``, numpy its own vectorised routine, and
  the two agree bit for bit on darwin/arm64 against numpy 2.5.2 and miss by
  ~3e-17 on Linux.  The bit is therefore asserted only there, for the same
  reason ``test_backend_shim`` pins its goldens to one platform.  The pad tail
  is excluded from the bit assertion either way: numpy reaches it by
  multiplying the computed value by ``mask``, so a negative value lands on
  ``-0.0`` there while the kernel never writes it at all, and nothing
  downstream can see the difference because the scatter drops the pad.  From
  ``rietx-kernels`` 1.2.0 the FCJ kernels on x86-64 call SLEEF's ``exp``,
  held to its documented 1.0 ulp (WP-1940 § The relaxed rule);
* and a **whole fit** on the kernels lands where the numpy path's does, its
  parameters in esd units and its curve in σ, both under runaway bars.

**The contract**, which is the half a green arithmetic test would not notice: a
build without the wheel, with a wheel of another interface, or with the tier
switched off must produce a working fit rather than an ``ImportError``.  A
decline must also say so, once, and reach ``capabilities()``.  The fallback is
only real if something runs it, so the switch is exercised here and, one rank
up, by every golden in ``tests/test_backend_shim.py``.

What is deliberately *not* asserted: that the compiled path is faster.  Wall
clock belongs in ``examples/bench_refinement.py``, where it is quoted as a
range with its venv and platform (CLAUDE.md § Commands); a timing assertion in
a suite that runs under ``-n auto`` measures the machine, not the change.
"""

from __future__ import annotations

import functools
import importlib.util
import math
import platform
import sys
import tomllib
import types
import warnings
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pytest
import scipy.special as scipy_special

import rietx as rx
from rietx import Instrument, PatternData
from rietx._about import COMPILED_ENV
from rietx.model import compiled
from rietx.model.forward import (
    BatchLayout,
    accumulate_columns,
    accumulate_planes,
    compile_model,
)
from rietx.params.vector import ParameterTable
from rietx.schemas.common import Parameter
from rietx.schemas.structure import Atom, Cell, Phase, Structure

pytestmark = pytest.mark.skipif(
    not compiled.available(),
    reason=f"the rietx-kernels wheel did not load: {compiled.unavailable()}")


@pytest.fixture(autouse=True)
def _restore_switch():
    """Every test here moves the switch; none may leak it to the next module."""
    was = compiled.set_enabled(None)
    yield
    compiled.set_enabled(was)


def _bits_equal(a, b) -> bool:
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    return a.shape == b.shape and np.array_equal(a.view(np.int64),
                                                 b.view(np.int64))


def _rel(a, b, scale=None) -> float:
    """The largest difference over ``scale``, or over ``b``'s largest value."""
    scale = scale or float(np.abs(b).max()) or 1.0
    return float(np.abs(np.asarray(a) - np.asarray(b)).max()) / scale


def _both(fn):
    """``fn()`` on the numpy path and on the compiled one, in that order."""
    compiled.set_enabled(False)
    want = fn()
    compiled.set_enabled(True)
    return fn(), want


# -- the scatter --------------------------------------------------------------
def _layout(rng, rows: int, w: int, n_points: int) -> BatchLayout:
    i0 = np.sort(rng.integers(0, n_points - w - 1, rows)).astype(np.int64)
    i1 = i0 + rng.integers(max(w // 2, 1), w, rows)
    width = i1 - i0
    w_max = int(width.max())
    ar = np.arange(w_max, dtype=np.int64)[None, :]
    idx = np.minimum(i0[:, None] + ar, np.maximum(i1 - 1, 0)[:, None])
    return BatchLayout(
        il=np.zeros(rows, dtype=np.int64), k=np.arange(rows), i0=i0, i1=i1,
        width=width, w_max=w_max, idx=idx, x=np.zeros((rows, w_max)),
        mask=(ar < width[:, None]).astype(np.float64),
        fcj=np.zeros(rows, dtype=np.int64), buckets={0: np.arange(rows)},
        line_ptr=np.array([0, rows]))


@pytest.mark.parametrize("n_terms", [1, 2, 3, 4])
def test_the_scatter_is_bit_identical_at_every_arity(n_terms):
    """All four arities, because each is a separate branch of the kernel.

    One term is what every intensity-only column and the forward build; four is
    ``_peak_chain_column``'s full set.  A branch written with the two adds
    folded into one expression would pass a tolerance test and fail this.
    """
    rng = np.random.default_rng(11)
    n_points = 4000
    parts = []
    for _ in range(3):
        lay = _layout(rng, 400, 51, n_points)
        terms = [(rng.standard_normal(len(lay.i0)),
                  rng.standard_normal((len(lay.i0), lay.w_max)) * lay.mask)
                 for _ in range(n_terms)]
        parts.append((lay, terms))
    got, want = _both(lambda: accumulate_planes(n_points, parts))
    assert _bits_equal(got, want)


@pytest.mark.parametrize("split", [False, True])
def test_many_columns_land_on_the_one_column_bits(monkeypatch, split):
    """The site columns' scatter (WP-2314) takes every column in one call and
    splits them across the pool.  Each column must still be the one-column
    scatter to the bit, on both paths and however the call splits, and a
    column with no nonzero coefficient must come back as zeros, as the
    one-column caller that drops the dead term gets.

    ``split=True`` forces every call through a four-worker pool, since the
    suite runs one kernel thread per xdist worker and would never split.
    """
    rng = np.random.default_rng(13)
    n_points = 4000
    lay = _layout(rng, 400, 51, n_points)
    plane = rng.standard_normal((len(lay.i0), lay.w_max)) * lay.mask
    coefs = rng.standard_normal((9, len(lay.i0)))
    coefs[3] = 0.0
    coefs[5, ::2] = 0.0
    want = []
    for coef in coefs:
        terms = [(coef, plane)] if np.any(coef != 0.0) else []
        want.append(accumulate_planes(n_points, [(lay, terms)]))
    submitted = []
    if split:
        pool = ThreadPoolExecutor(max_workers=4)
        real = pool.submit
        monkeypatch.setattr(
            pool, "submit", lambda *a: submitted.append(a) or real(*a))
        monkeypatch.setattr(compiled, "_POOL", pool)
        monkeypatch.setattr(compiled, "_POOL_WORKERS", 4)
        monkeypatch.setattr(compiled, "_THREAD_MIN_NS", 0.0)
    try:
        got, numpy_got = _both(
            lambda: accumulate_columns(n_points, lay, plane, coefs))
    finally:
        if split:
            pool.shutdown()
    assert bool(submitted) == split
    assert _bits_equal(got, np.stack(want))
    assert _bits_equal(numpy_got, np.stack(want))
    assert not np.any(got[3])


def test_the_scatter_declines_an_arity_it_was_not_written_for():
    """Five terms is not a shape the kernel has a branch for, and the honest
    answer is the numpy expression rather than a wrong sum or a raise."""
    rng = np.random.default_rng(12)
    lay = _layout(rng, 50, 21, 500)
    terms = [(rng.standard_normal(len(lay.i0)),
              rng.standard_normal((len(lay.i0), lay.w_max)) * lay.mask)
             for _ in range(compiled.MAX_TERMS + 1)]
    compiled.set_enabled(True)
    assert compiled.accumulate(500, [(lay, terms)]) is None
    got, want = _both(lambda: accumulate_planes(500, [(lay, terms)]))
    assert _bits_equal(got, want)


# -- the profile kernels ------------------------------------------------------
def _model(*, axial: bool, hl: float = 0.030):
    phases = [
        Phase(name="a", space_group="P21/c",
              cell=Cell(a=Parameter(value=5.2), b=Parameter(value=6.4),
                        c=Parameter(value=7.8), alpha=Parameter(value=90.0),
                        beta=Parameter(value=105.0),
                        gamma=Parameter(value=90.0)),
              atoms=[Atom(label="Fe", species="Fe", x=Parameter(value=0.0),
                          y=Parameter(value=0.0), z=Parameter(value=0.0)),
                     Atom(label="C", species="C", x=Parameter(value=0.23),
                          y=Parameter(value=0.31), z=Parameter(value=0.42))],
              scale=Parameter(value=1e-3)),
    ]
    if axial:
        ins = Instrument.bragg_brentano(radiation="CuKa",
                                        goniometer_radius_mm=173.0)
        ins.geometry.axial_sl.value = 0.025
        ins.geometry.axial_hl.value = hl
    else:
        ins = Instrument.debye_scherrer(wavelength=1.5406)
    ins.profile.w.value = 1e-2
    structure = Structure(phases=phases)
    grid = np.arange(10.0, 90.0, 0.02)
    pattern = PatternData(two_theta=grid.tolist(),
                          intensity=np.zeros_like(grid).tolist())
    model = compile_model(structure, ins, pattern)
    table = ParameterTable(structure, ins)
    return model, table.decode(table.x0())


def test_symmetric_rows_land_on_the_numpy_doubles():
    """A symmetric row is a straight transcription, so the only thing that can
    move it is ``exp``, and whether that moves it is a **property of the
    platform, not of the code**.

    The symmetric kernels call the C library's ``exp``; numpy calls its own vectorised
    routine.  Measured: they agree bit for bit on darwin/arm64 against numpy
    2.5.2, and miss by ~3e-17 relative on Linux — which cost a CI round, and is
    why the bar this test enforces everywhere is the rounding one.  The bit is
    asserted only where it was measured, on the same platform and for the same
    reason ``test_backend_shim``'s goldens are pinned to one: it is a real
    property worth not losing silently, and it is not portable.

    In window only, either way: see the module docstring on the pad tail.
    """
    model, values = _model(axial=False)
    assert not any(np.any(cp.batch.fcj > 0) for cp in model.phases)
    got, want = _both(lambda: model.derivative_bases(values))
    on_the_measured_platform = (sys.platform, platform.machine()) == ("darwin",
                                                                     "arm64")
    for gp, wp in zip(got.planes, want.planes):
        inwin = gp.layout.mask > 0
        for name in ("omega", "d_pos", "d_gamma", "d_eta"):
            a, b = getattr(gp, name)[inwin], getattr(wp, name)[inwin]
            assert _rel(a, b) < 1e-15, f"{name} past the rounding bar"
            if on_the_measured_platform:
                assert _bits_equal(a, b), (
                    f"{name} moved off the numpy bits on darwin/arm64, where "
                    "they were measured identical — a transcription changed")


def test_the_forward_and_the_bases_keep_their_separate_spellings():
    """Ω from the forward and Ω from the bases must stay 1-2 ulp apart.

    They are built by the same kernel under different ``spell`` flags, which is
    exactly the way to lose the distinction by accident — one shared code path
    and one forgotten argument.  Two guards, and the second is deliberately
    platform-gated rather than dressed up as portable.

    **That the two spells produce different output** is checkable anywhere and
    catches the likeliest mistake, a forgotten argument leaving both callers on
    one spelling.  **Which of them is which** cannot be established by
    magnitude off the measured platform, and pretending otherwise would be the
    weakest kind of green: the gap between the spellings is 1-2 ulp, and so is
    the gap between the C library's ``exp`` and numpy's, so on Linux "used the other
    spelling" and "used the right one" are literally the same size — measured
    at 2.87e-17 against a 5.74e-17 spelling gap, a factor of two.  On
    darwin/arm64, where ``exp`` agrees, each compiled Ω is bit-equal to its own
    numpy function and a swap is unmissable.  So that is where the identity is
    asserted, on the same argument that pins ``test_backend_shim``'s goldens to
    one platform.
    """
    model, values = _model(axial=False)

    def pair():
        fwd = model._phase_component_batched(0, values)
        omega = model.derivative_bases(values, profile_derivs=False).planes[0]
        inten = omega.inten
        bas = accumulate_planes(len(model.tt),
                                [(omega.layout, [(inten, omega.omega)])])
        return fwd, bas

    (g_fwd, g_bas), (w_fwd, w_bas) = _both(pair)
    assert not _bits_equal(w_fwd, w_bas), \
        "the numpy spellings stopped differing — this guard proves nothing"
    assert not _bits_equal(g_fwd, g_bas), \
        "the compiled kernel lost the spelling distinction"
    if (sys.platform, platform.machine()) == ("darwin", "arm64"):
        assert _bits_equal(g_fwd, w_fwd), \
            "the compiled forward stopped reproducing pseudo_voigt"
        assert _bits_equal(g_bas, w_bas), \
            "the compiled bases Ω stopped reproducing _components"


FCJ_PLANES = ("omega", "d_pos", "d_gamma", "d_eta", "d_sl", "d_hl")


@pytest.fixture(scope="module")
def aot_bench():
    """``examples/aot_spike/bench_aot_kernels.py``, whose ``fcj_terms`` is the
    FCJ bases' bar denominator in both places."""
    path = (Path(__file__).resolve().parent.parent / "examples" / "aot_spike"
            / "bench_aot_kernels.py")
    spec = importlib.util.spec_from_file_location("bench_aot_kernels", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_one_agreeing_numpy_pair_does_not_make_a_noisy_platform_checkable(
        aot_bench):
    """The gate's twins check, as run 41378211395 read it on macOS x86_64.

    The numpy path agreed with itself on trigger in that run and the twins sat
    3.0e-06 esd away, the size of the numpy path's own differences there.  One
    agreeing pair does not show the path is deterministic, so on a platform in
    ``NONDETERMINISTIC`` the gap is reported.  Where the path is deterministic
    the same readings still fail the gate.
    """
    gap = "max 3.0e-06 esd, 7 with the same value and another esd"
    noise = "max 1.7e-07 esd, 7 with the same value and another esd"
    verdict = aot_bench.twins_verdict
    assert aot_bench.nondeterministic("darwin", "x86_64",
                                      ("accelerate", "accelerate"))
    assert verdict(gap, "bit-identical", nondeterministic=True) == "unchecked"
    assert verdict(gap, "bit-identical", nondeterministic=False) == "drifted"
    assert verdict(gap, noise, nondeterministic=False) == "unchecked"
    for noisy in (True, False):
        assert verdict("bit-identical", noise, noisy) == "same"
        assert verdict("bit-identical", "bit-identical", noisy) == "same"


def test_the_exemption_names_the_blas_not_only_the_platform(aot_bench):
    """WP-1987: on the macOS x86_64 runner the numpy path reproduced itself on
    OpenBLAS (five fits of each case bit-identical) and not on Accelerate,
    with one Accelerate thread or several.  So the gate is held there when
    both numpy and SciPy are on OpenBLAS, as kernels.yml installs them, and
    reported otherwise: on Accelerate, and on any BLAS name that was not
    measured there (conda-forge's generic ``blas`` can be Accelerate
    underneath).  Other platforms are unaffected.
    """
    nd = aot_bench.nondeterministic
    assert nd("darwin", "x86_64", ("accelerate", "accelerate"))
    assert nd("darwin", "x86_64", ("scipy-openblas", "accelerate"))
    assert not nd("darwin", "x86_64", ("scipy-openblas", "scipy-openblas"))
    assert not nd("darwin", "x86_64", ("openblas", "scipy-openblas"))
    assert nd("darwin", "x86_64", ("blas", "blas"))
    assert nd("darwin", "x86_64", ("mkl", "scipy-openblas"))
    assert not nd("darwin", "arm64", ("accelerate", "accelerate"))
    assert not nd("linux", "x86_64", ("scipy-openblas", "scipy-openblas"))
    assert nd("darwin", "x86_64", ("unknown", "unknown"))
    # the build configuration this test runs under names both libraries
    assert "unknown" not in aot_bench.BLAS


def test_a_build_config_that_cannot_be_read_is_unknown_and_exempt(
        aot_bench, monkeypatch):
    """``_blas()`` turns a ``show_config`` that raises, or that has no BLAS
    entry, into ``"unknown"``, and on macOS x86_64 that stays exempt."""
    def raises(mode="stdout"):
        raise TypeError("show_config() got an unexpected keyword 'mode'")

    monkeypatch.setattr(aot_bench.np, "show_config", raises)
    monkeypatch.setattr(aot_bench.scipy, "show_config",
                        lambda mode="stdout": {"Build Dependencies": {}})
    blas = aot_bench._blas()
    assert blas == ("unknown", "unknown")
    assert aot_bench.nondeterministic("darwin", "x86_64", blas)


@pytest.mark.parametrize("hl", [0.030, 0.0])
def test_fcj_rows_agree_to_rounding_on_every_plane(aot_bench, monkeypatch, hl):
    """Including the two axial planes, which are node-FD differences divided by
    1e-7 and so the place a last-digit disagreement is most amplified.

    Each plane is held to its terms, the bench's :func:`fcj_terms`.  Two
    correct sums differ by about ε times their terms, and at H/L = 0 beside
    S/L > 0 (WP-1953) the ∂Ω/∂(H/L) plane is far smaller than its terms.  On
    this model it is 2.3e5 times smaller, and measured against its own size
    the gap is 4.2e-11, past the bar.  Against its terms it is 1.8e-16
    (darwin/arm64).
    """
    model, values = _model(axial=True, hl=hl)
    assert any(np.any(cp.batch.fcj > 0) for cp in model.phases)
    compiled.set_enabled(False)
    want = model.derivative_bases(values)
    compiled.set_enabled(True)
    wheel, terms = compiled._kernels(), dict.fromkeys(FCJ_PLANES, 0.0)

    def kernel(*args):
        wheel["bases_fcj"](*args)
        for name, t in zip(FCJ_PLANES, aot_bench.fcj_terms(args)):
            if t is not None and t.size:
                terms[name] = max(terms[name], float(t.max()))

    # one call a bucket, so ``terms`` is never written from two threads
    monkeypatch.setattr(compiled, "_THREAD_MIN_NS", float("inf"))
    monkeypatch.setattr(compiled, "_KERNELS", {**wheel, "bases_fcj": kernel})
    got = model.derivative_bases(values)
    for gp, wp in zip(got.planes, want.planes):
        for name in FCJ_PLANES:
            a, b = getattr(gp, name), getattr(wp, name)
            assert (a is None) == (b is None), f"{name} present on one path only"
            if a is None:
                continue
            assert terms[name] > 0, f"{name} built with no kernel call behind it"
            assert _rel(a, b, terms[name]) < 1e-13, f"{name} past the rounding bar"
    if hl == 0.0:
        # the case this one exists for: the plane is far smaller than its terms
        d_hl = max(float(np.abs(p.d_hl).max()) for p in want.planes
                   if p.d_hl is not None)
        assert terms["d_hl"] / d_hl > 1e3, "H/L = 0 no longer cancels here"


#: The bound on the FCJ kernels' ``exp``, in ulps of the true value: SLEEF's
#: documented 1.0 for the ``xexp`` they call on x86-64 from ``rietx-kernels``
#: 1.2.0 (``kernels/src/sleef.rs``).  The worst of the points below is 0.927,
#: at ``exp(425.2…)``.  On arm64 they call the C library's, measured at 0.509
#: on darwin/arm64, and the same bar holds it.
EXP_BOUND_ULPS = 1.0


def _wheel_exp():
    import rietx_kernels

    if not hasattr(rietx_kernels, "exp"):
        pytest.skip(f"rietx-kernels {rietx_kernels.__version__} predates "
                    "exposing the FCJ kernels' exponential (1.2.0)")
    return rietx_kernels.exp


def test_the_fcj_exponential_holds_its_stated_bound():
    """The relaxed rule's first clause (WP-1940): a transcendental is held to a
    stated bound, here 1.0 ulp against the true value, on each wheel's own
    platform: SLEEF's on x86-64, the C library's on arm64.  The reference is :mod:`decimal` at 60 digits, so it is the
    exact value and not another library's rounding of it.

    The points cover every regime the Gaussian exponent reaches, which is
    never positive: subnormal results, the wide windows' far tails, the core,
    tiny arguments, and the edges of the range reduction, ``(k + ½)·ln 2``.
    """
    from decimal import Decimal, localcontext

    exp = _wheel_exp()
    rng = np.random.default_rng(1940)
    x = np.concatenate([
        rng.uniform(-745.2, -708.4, 500),
        rng.uniform(-708.4, -40.0, 1000),
        rng.uniform(-40.0, 0.0, 1500),
        -np.exp(rng.uniform(np.log(1e-300), np.log(0.1), 300)),
        rng.uniform(0.0, 709.7, 200),
        (np.arange(-1074, 1024, 7) + 0.5) * np.log(2.0),
    ])
    got = np.empty_like(x)
    exp(got, x)
    worst, at = 0.0, None
    with localcontext() as ctx:
        ctx.prec = 60
        for a, b in zip(x.tolist(), got.tolist()):
            true = Decimal(a).exp()
            err = float(abs(Decimal(b) - true) / Decimal(np.spacing(float(true))))
            if err > worst:
                worst, at = err, a
    assert worst <= EXP_BOUND_ULPS, f"{worst:.3f} ulp at exp({at!r})"

    # SLEEF decides these by selection, not by its polynomial
    edges = np.array([0.0, -0.0, -np.inf, np.inf, np.nan, -1000.0001, 709.79])
    got = np.empty_like(edges)
    exp(got, edges)
    assert _bits_equal(got[:4], [1.0, 1.0, 0.0, np.inf])
    assert np.isnan(got[4]) and got[5] == 0.0 and got[6] == np.inf


def test_the_avx2_and_baseline_builds_give_the_same_bits():
    """``kernels/src/fcj.rs`` builds the x86-64 FCJ loops twice and says the
    two agree, because no fused operation enters either.  Every CI runner has
    AVX2, so the baseline build would otherwise never run; the wheel's
    ``force_baseline`` hook runs it, and every plane must match to the bit."""
    import rietx_kernels

    if not hasattr(rietx_kernels, "force_baseline"):
        pytest.skip(f"rietx-kernels {rietx_kernels.__version__} has one build")
    if platform.machine().lower() not in ("x86_64", "amd64"):
        pytest.skip("the FCJ loops have one build off x86-64")
    model, values = _model(axial=True)
    compiled.set_enabled(True)

    def planes(baseline: bool):
        was = rietx_kernels.force_baseline(baseline)
        try:
            b = model.derivative_bases(values)
            out = [model._phase_component_batched(0, values)]
            for p in b.planes:
                inwin = p.layout.mask > 0
                out += [getattr(p, name)[inwin] for name in
                        ("omega", "d_pos", "d_gamma", "d_eta", "d_sl", "d_hl")
                        if getattr(p, name) is not None]
            return out
        finally:
            rietx_kernels.force_baseline(was)

    for a, b in zip(planes(False), planes(True), strict=True):
        assert _bits_equal(a, b), "the AVX2 and baseline builds disagree"


def test_the_forward_agrees_with_the_scalar_loop_on_fcj_data():
    """The oracle chain, end to end: the compiled path against the
    per-reflection loop that neither batching nor compiling may drift from."""
    model, values = _model(axial=True)
    compiled.set_enabled(True)
    for ip in range(len(model.phases)):
        got = model._phase_component_batched(ip, values)
        want = model._phase_component_scalar(ip, values)
        assert _rel(got, want) < 1e-13


# -- the monochromator box (rietx-kernels 1.6.0, WP-2324) ---------------------
#: The box's four kernels, the twins of the four profile kernels above.
BOX_KERNELS = ("omega_sym_box", "omega_fcj_box", "bases_sym_box", "bases_fcj_box")
BOX_PLANES = ("omega", "d_pos", "d_gamma", "d_eta", "d_box")

#: Each transcendental's bound, in ulps of the true value, measured on
#: darwin/arm64 against 50-digit arithmetic over the arguments the kernels
#: meet: ``erf`` on |z| ≤ 6.5 (past it both sides return ±1 exactly), ``erfc``
#: on 0 < z ≤ 27.3, 34 001 and 93 195 points, the far tail sampled every 1e-3
#: and densest around z = 23.5; ``atan2`` with b/Γ from 0.05 to 40 and a
#: negative second argument wherever the box is wider than Γ (WP-2324's D1
#: table).  scipy 1.17.1 (numpy 2.4.6) and 1.18.1 (numpy 2.5.5) gave the same
#: values at every point.  Worst measured, then the bound: the kernels' ``erf``,
#: the ``libm`` crate's, 0.79 → 1.0 and its ``erfc`` 2.33 → 3.0; scipy's ``erf``
#: 2.40 (z = 0.054) → 3.0; ``atan2`` and ``exp``, the C library's on both sides
#: on darwin/arm64, 0.70 → 1.0 each.  scipy's ``erfc`` is no constant
#: (:func:`_scipy_erfc_ulp`).  The oracle's ``erfc`` is the widest of them, so
#: the bar is set by numpy's side, not the kernel's.
LIBM_ERF_ULP, LIBM_ERFC_ULP = 1.0, 3.0
SCIPY_ERF_ULP = 3.0
#: scipy's ``erfc`` in ulps: ``SCIPY_ERFC_ULP0 + SCIPY_ERFC_ULP_Z2 · z²``.
#: Measured as above (a black box: its source was not read), its error steps
#: up at each power of two of z², 64 ulp from z = 8, 128 from 11.3, 256 from
#: 16 and 512 from 22.6, to 512.85 at z = 24.152, and never passes 0.97·z²
#: (z = 5.81); below z = 1.2 it has a bump of its own, 8.98 ulp at z = 0.941.
#: The bound uses at most 0.752 of itself at any measured z, at z = 23.022
#: (507.08 ulp), so its smallest headroom is 1.33×; 0.69 at z = 0.941.
SCIPY_ERFC_ULP0, SCIPY_ERFC_ULP_Z2 = 12.0, 1.25
LIB_ULP = 1.0
#: Roundings of the arithmetic between the transcendentals, which is the same
#: on both sides but meets operands that already differ: a few per output,
#: bounded by eight ulps of the terms it combines.
ARITH_ULP = 8.0

_EPS = float(np.finfo(np.float64).eps)
_TINY = float(np.finfo(np.float64).tiny)


def _scipy_erfc_ulp(z):
    """scipy's ``erfc`` bound at z, in ulps (:data:`SCIPY_ERFC_ULP0`)."""
    return SCIPY_ERFC_ULP0 + SCIPY_ERFC_ULP_Z2 * (np.asarray(z, dtype=np.float64) ** 2)


def _box_wheel():
    import rietx_kernels

    if not all(hasattr(rietx_kernels, n) for n in BOX_KERNELS):
        pytest.skip(f"rietx-kernels {rietx_kernels.__version__} predates the "
                    "monochromator box's kernels (1.6.0)")
    return rietx_kernels


def _box_consts():
    from rietx.model.profiles import box

    return (box.BOX_SERIES_RATIO, box._GAUSS_Z, np.array(box._GL_T),
            np.array(box._GL_W))


def _pv_parts(x, g):
    """``_components``' u, 1 + 4u², L and G, for the bound's magnitudes."""
    from rietx.model.profiles.pseudovoigt import _4LN2, _SQRT_LN2_PI

    u = x / g
    den = 1.0 + 4.0 * u * u
    return (u, den, (2.0 / (np.pi * g)) / den,
            (2.0 / g) * _SQRT_LN2_PI * np.exp(-_4LN2 * u * u))


def _pvd_terms(x, g, e):
    """Per ``pseudo_voigt_derivs`` column, (magnitude of its terms, the part
    of it the two ``exp`` can move), both in units of their own value."""
    from rietx.model.profiles.pseudovoigt import _4LN2

    u, den, lor, gau = _pv_parts(x, g)
    pairs = ((lor, gau), (-lor * (8.0 * u / g) / den, -gau * (2.0 * _4LN2 * u / g)),
             ((lor / g) * (8.0 * u * u / den - 1.0),
              (gau / g) * (2.0 * _4LN2 * u * u - 1.0)))
    out = [(np.abs(e * lp) + np.abs((1.0 - e) * gp), np.abs((1.0 - e) * gp))
           for lp, gp in pairs]
    return out + [(np.abs(lor) + np.abs(gau), np.abs(gau))]


def _box_bound(x, g, e, b):
    """The five planes' bounds on |kernel − numpy|, element by element:
    Ω_b, ∂/∂x, ∂/∂Γ, ∂/∂η, ∂/∂b (``profiles/box.py``'s order).

    Each is ε times each transcendental's two-sided ulp bound times the
    magnitude of what it computed, carried through ``box.py``'s arithmetic as
    absolute values, plus :data:`ARITH_ULP` of the magnitude of every term the
    plane combines.  So a cancelling difference, the ∂Ω/∂b of a small box above
    all, is held to the size of its terms rather than to its own, and a value
    not cancelled to a few ulps.  The subnormal ``erfc`` scipy flushes adds its
    absolute size, the smallest normal, over b and b².
    """
    from rietx.model.profiles.box import _GAUSS_Z, _GL_T, _GL_W, BOX_SERIES_RATIO

    x, g, e, b = np.broadcast_arrays(*(np.asarray(v, dtype=np.float64)
                                       for v in (x, g, e, b)))
    k_exp, k_at = 2 * LIB_ULP, 2 * LIB_ULP
    small = b < BOX_SERIES_RATIO * g
    with np.errstate(all="ignore"):
        # the quadrature: every pseudo-Voigt column at x and the shifted nodes
        cols0 = _pvd_terms(x, g, e)
        series = [[m + 0.0, k_exp * err] for m, err in cols0]
        sb = [0.0 * x, 0.0 * x]
        for t, w in zip(_GL_T, _GL_W, strict=True):
            s = 0.5 * t * b
            hi, lo = _pvd_terms(x + s, g, e), _pvd_terms(x - s, g, e)
            for c in range(4):
                series[c][0] = series[c][0] + w * (hi[c][0] + lo[c][0] + 2 * cols0[c][0])
                series[c][1] = series[c][1] + w * k_exp * (
                    hi[c][1] + lo[c][1] + 2 * cols0[c][1])
            sb[0] = sb[0] + w * 0.5 * t * (hi[1][0] + lo[1][0])
            sb[1] = sb[1] + w * 0.5 * t * k_exp * (hi[1][1] + lo[1][1])
        series.append(sb)
        series_bound = [_EPS * (err + ARITH_ULP * m) for m, err in series]

        # the closed form, the small rows' boxes lifted as ``_by_mask`` does
        bc = np.where(small, BOX_SERIES_RATIO * g, b)
        dcl = np.abs(np.arctan2(2.0 * bc / g, 1.0 + (4.0 * x * x - bc * bc) / (g * g))
                     / np.pi)
        ax = np.abs(x)
        zhi = _GAUSS_Z * (ax + 0.5 * bc) / g
        zlo = _GAUSS_Z * (ax - 0.5 * bc) / g
        tail = zlo > 0.0
        near = np.where(tail, scipy_special.erfc(zlo), np.abs(scipy_special.erf(zhi)))
        far = np.where(tail, scipy_special.erfc(zhi), np.abs(scipy_special.erf(zlo)))

        def k_of(z):
            return np.where(tail, _scipy_erfc_ulp(z) + LIBM_ERFC_ULP,
                            SCIPY_ERF_ULP + LIBM_ERF_ULP)

        dcg = 0.5 * (near + far)
        e_dcg = 0.5 * (k_of(zlo) * near + k_of(zhi) * far)
        floor = _TINY / bc
        ae, ce = np.abs(e), np.abs(1.0 - e)
        t_om = (ae * dcl + ce * dcg) / bc
        err_om = (ae * k_at * dcl + ce * e_dcg) / bc + ARITH_ULP * t_om
        ph, pl = _pvd_terms(x + 0.5 * bc, g, e)[0], _pvd_terms(x - 0.5 * bc, g, e)[0]
        hi_, lo_ = np.abs(x + 0.5 * bc), np.abs(x - 0.5 * bc)
        closed = [
            err_om,
            (k_exp * (ph[1] + pl[1]) + ARITH_ULP * (ph[0] + pl[0])) / bc,
            (k_exp * (hi_ * ph[1] + lo_ * pl[1])
             + ARITH_ULP * (hi_ * ph[0] + lo_ * pl[0])) / (g * bc),
            (k_at * dcl + e_dcg + ARITH_ULP * (dcl + dcg)) / bc,
            (0.5 * k_exp * (ph[1] + pl[1]) + err_om
             + ARITH_ULP * (0.5 * (ph[0] + pl[0]) + t_om)) / bc,
        ]
        closed_bound = [_EPS * c + floor * (1.0 + 1.0 / bc) for c in closed]
    return [np.where(small, s, c) for s, c in zip(series_bound, closed_bound, strict=True)]


#: The pure lines' rows: η = 0 and η = 1, which ``_mixed_rows``' uniform draw
#: never gives and where the measured worst shares of the bound sit (a pure
#: Gaussian carries the whole ``erfc`` error), over Γ and b/Γ spans wider than
#: its own, either side of the switch included.
_PURE_ETA = (0.0, 1.0)
_PURE_GAMMA = (1e-3, 0.02, 0.3, 2.0)
_PURE_B_OVER_GAMMA = (0.0, 1e-9, 1e-3, 0.05 * (1.0 - 2e-6), 0.05 * (1.0 + 2e-6), 0.07,
                      0.3, 1.0, 3.0, 10.0, 40.0, 300.0)


def _pure_rows(w: int):
    """(x, Γ, η, b) for the pure lines' rows, ``w`` points each: a window of
    30Γ + 2b either side, its last six points the box's edges ±b/2 and one
    ulp either side of each."""
    grid = np.array([(eta, gamma, ratio) for eta in _PURE_ETA for gamma in _PURE_GAMMA
                     for ratio in _PURE_B_OVER_GAMMA])
    e, g, r = grid[:, 0:1], grid[:, 1:2], grid[:, 2:3]
    b = r * g
    x = np.linspace(-1.0, 1.0, w)[None, :] * (30.0 * g + 2.0 * b)
    half = 0.5 * b[:, 0]
    edges = [half, np.nextafter(half, np.inf), np.nextafter(half, -np.inf)]
    x[:, -6:] = np.stack(edges + [-v for v in edges], axis=1)
    return x, g, e, b


def _box_rows(fcj: bool):
    """``tests/test_monochromator_box.py``'s one-branch grid and the pure
    lines' rows (:data:`_PURE_ETA`), laid out as kernel rows at position 0:
    zero boxes, rows a part in 1e6 either side of the switch, both signs of x,
    far tails and the box's edges.  ``fcj`` adds four nodes a row with random
    weights and node derivatives, the axial pair included."""
    from tests.test_monochromator_box import _mixed_rows

    mixed = _mixed_rows()
    pure = _pure_rows(mixed[0].shape[1])
    x, g, e, b = (np.concatenate(pair) for pair in zip(mixed, pure, strict=True))
    n, w = x.shape
    args = dict(x=np.ascontiguousarray(x), rows=np.arange(n, dtype=np.int64),
                pos=np.zeros(n), w1=g[:, 0].copy(), w2=e[:, 0].copy(),
                width=np.full(n, w, dtype=np.int64), bw=b[:, 0].copy())
    if fcj:
        rng = np.random.default_rng(2325)
        phi = np.tile(np.linspace(-0.2, 0.2, 4), (n, 1))
        om = rng.uniform(0.1, 1.0, (n, 4))
        om /= om.sum(axis=1, keepdims=True)
        args.update(phi=phi, om=om, **{k: rng.standard_normal((n, 4)) for k in (
            "dphi", "dom", "dphi_sl", "dom_sl", "dphi_hl", "dom_hl")})
    return args


def _call_box(wheel, a, fcj: bool, bases: bool):
    """One raw kernel call over every row; the planes it wrote, ``d_pos``
    and the axial pair included where it builds them."""
    shape = a["x"].shape
    n = shape[0]
    consts = _box_consts()
    if not bases:
        out = np.zeros(shape)
        if fcj:
            wheel.omega_fcj_box(out, a["x"], a["rows"], a["w1"], a["w2"], a["width"],
                                a["bw"], a["phi"], a["om"], *consts, 0, n)
        else:
            wheel.omega_sym_box(out, a["x"], a["rows"], a["pos"], a["w1"], a["w2"],
                                a["width"], a["bw"], *consts, 0, n)
        return {"omega": out}
    names = BOX_PLANES + (("d_sl", "d_hl") if fcj else ())
    planes = {k: np.zeros(shape) for k in names}
    if fcj:
        wheel.bases_fcj_box(*(planes[k] for k in names), a["x"], a["rows"], a["w1"],
                            a["w2"], a["width"], a["bw"], a["phi"], a["om"], a["dphi"],
                            a["dom"], a["dphi_sl"], a["dom_sl"], a["dphi_hl"],
                            a["dom_hl"], True, *consts, 0, n)
    else:
        wheel.bases_sym_box(*(planes[k] for k in BOX_PLANES), a["x"], a["rows"],
                            a["pos"], a["w1"], a["w2"], a["width"], a["bw"], *consts,
                            0, n)
    return planes


def _box_oracle(a, fcj: bool, derivs=None):
    """The numpy builder's planes for the same rows, and each plane's bound.

    Symmetric rows are ``pv_box_derivs`` on (rows, points); an FCJ bucket is
    it on (rows, nodes, points), mixed by ``forward._node_mix`` as
    ``derivative_bases`` mixes it.  An FCJ plane's bound is its nodes' bounds
    through the same weights, plus a rounding of every node term on each side,
    since numpy's matmul and the kernel's loop add the nodes in different
    orders (the plain FCJ kernels' 1e-13 of their terms, WP-1112).
    """
    from rietx.model.forward import _node_mix
    from rietx.model.profiles.box import pv_box_derivs

    derivs = derivs or pv_box_derivs
    g, e, b = a["w1"][:, None], a["w2"][:, None], a["bw"][:, None]
    if not fcj:
        xs = a["x"] - a["pos"][:, None]
        got = derivs(xs, g, e, b)
        bound = _box_bound(xs, g, e, b)
        want = dict(zip(BOX_PLANES, got, strict=True))
        want["d_pos"] = -want["d_pos"]
        return want, dict(zip(BOX_PLANES, bound, strict=True))
    x3 = a["x"][:, None, :] - a["phi"][:, :, None]
    g, e, b = g[:, :, None], e[:, :, None], b[:, :, None]
    vals = derivs(x3, g, e, b)
    bnds = _box_bound(x3, g, e, b)
    nn = a["phi"].shape[1]
    om, aom = a["om"], np.abs(a["om"])
    want, bound = {}, {}
    for name, k in (("omega", 0), ("d_gamma", 2), ("d_eta", 3), ("d_box", 4)):
        want[name] = _node_mix(om, vals[k])
        bound[name] = (_node_mix(aom, bnds[k])
                       + 2 * nn * _EPS * _node_mix(aom, np.abs(vals[k])))
    for name, dp, dw in (("d_pos", "dphi", "dom"), ("d_sl", "dphi_sl", "dom_sl"),
                         ("d_hl", "dphi_hl", "dom_hl")):
        wdp = om * a[dp]
        want[name] = _node_mix(a[dw], vals[0]) - _node_mix(wdp, vals[1])
        bound[name] = (_node_mix(np.abs(a[dw]), bnds[0]) + _node_mix(np.abs(wdp), bnds[1])
                       + 2 * nn * _EPS * (_node_mix(np.abs(a[dw]), np.abs(vals[0]))
                                          + _node_mix(np.abs(wdp), np.abs(vals[1]))))
    return want, bound


def _worst_share(got, want, bound) -> float:
    """The largest |got − want| as a share of its element's bound.  A share
    that is not a number (a NaN on the oracle's side, or in the bound) is
    infinite, so it can never pass: ``max`` over a dict of shares would skip a
    NaN that was not first."""
    d = np.abs(got - want)
    with np.errstate(divide="ignore", invalid="ignore"):
        share = np.where(d == 0, 0.0, d / bound)
    assert np.all(np.isfinite(got)), "a non-finite value"
    return float(np.where(np.isnan(share), np.inf, share).max())


@functools.lru_cache(maxsize=1)
def _sqrt_pi(prec: int):
    """√π to ``prec`` digits, from Machin's π = 16·atan(1/5) − 4·atan(1/239).
    Computed once, at :data:`_REF_DIGITS`, and rounded to each use's context."""
    from decimal import Decimal, localcontext

    with localcontext() as ctx:
        ctx.prec = prec + 10

        def atan_inv(n: int) -> Decimal:
            x2, term, total, k = Decimal(n) ** 2, 1 / Decimal(n), 1 / Decimal(n), 0
            while True:
                k += 1
                term /= -x2
                add = term / (2 * k + 1)
                if add == 0 or abs(add) < Decimal(10) ** (-ctx.prec):
                    return total
                total += add

        return (16 * atan_inv(5) - 4 * atan_inv(239)).sqrt()


#: The digits √π is computed to: more than :func:`_true_erf` asks at z = 27.3.
_REF_DIGITS = 800


def _true_erf(z: float, complement: bool):
    """erf(z), or erfc(z), as a :class:`~decimal.Decimal` good to 40 digits:
    the Maclaurin series (Abramowitz & Stegun 7.1.5) carried to enough digits
    that its cancellation (its largest term is about e^(z²)) and erfc's own
    smallness (about e^(−z²)) leave 40: 2z²/ln 10 digits more."""
    from decimal import Decimal, localcontext

    with localcontext() as ctx:
        ctx.prec = 60 + 2 * int(z * z / 2.302585)
        assert ctx.prec < _REF_DIGITS, z
        zd = Decimal(z)
        term, total, n = zd, zd, 0
        stop = Decimal(10) ** (-ctx.prec + 5)
        while True:
            n += 1
            term = -term * zd * zd / n
            add = term / (2 * n + 1)
            total += add
            if n > z * z and abs(add) <= abs(total) * stop:
                break
        val = total * 2 / +_sqrt_pi(_REF_DIGITS)
        return 1 - val if complement else val


def _ulps(values: np.ndarray, truth: list) -> np.ndarray:
    """Each value's distance from its true one (:func:`_true_erf`), in ulps of
    the true one."""
    from decimal import Decimal

    return np.array([float(abs(Decimal(v) - t) / Decimal(float(np.spacing(abs(float(t))))))
                     for v, t in zip(values.tolist(), truth, strict=True)])


#: Arguments the dense measurement (:data:`SCIPY_ERFC_ULP0`'s comment) found
#: worst, each pinned exactly: scipy's ``erfc`` at its smallest headroom
#: (23.022), its largest error (24.152), its bump (0.941), its worst below
#: 6.5 (5.811) and its 256-ulp step (16.318); scipy's ``erf`` (0.0537); the
#: crate's ``erf`` (3.86e-4) and ``erfc`` (16.339).
_WORST_ERFC = (23.02218595963796, 24.152413615818556, 0.9412592934523665,
               5.810872750220475, 16.317999999999998, 16.338900210055673)
_WORST_ERF = (0.05374659644542301, 0.0003858949715886888)


def test_the_box_erf_holds_its_stated_bound():
    """The kernels' ``erf`` and ``erfc`` against the true value on this wheel's
    platform, as the FCJ ``exp`` is held above, and scipy's beside them: the
    box bound is the sum of the two sides, and scipy's ``erfc`` is the wider.

    Every 0.025 in z across both functions' ranges, and the arguments the
    dense measurement found worst (:data:`_WORST_ERFC`).  scipy's ``erfc`` is
    held at each z to :func:`_scipy_erfc_ulp`, the others to their constants.
    On darwin/arm64 each uses 0.75 to 0.80 of its bound, its headroom
    smallest at: scipy's ``erf`` 0.799 at z = 0.0537, the crate's ``erf``
    0.794 at z = 3.9e-4, its ``erfc`` 0.775 at z = 16.339, and scipy's
    ``erfc`` 0.752 at z = 23.022.  A failure prints each one's share, z and
    ulps."""
    wheel = _box_wheel()
    z_erf = np.concatenate([np.linspace(-6.5, 6.5, 521),
                            [-0.0, 0.0, 1e-300, -0.84375, 3.0, *_WORST_ERF]])
    z_erfc = np.concatenate([np.linspace(0.0, 26.5, 1061),
                             [0.5, 0.84375, 1.25, 2.857, *_WORST_ERFC]])

    def kernel(z, complement):
        out = np.empty_like(z)
        wheel.box_erf(out, z, complement)
        return out

    t_erf = [_true_erf(a, False) for a in z_erf.tolist()]
    t_erfc = [_true_erf(a, True) for a in z_erfc.tolist()]
    rows = [("kernel erf", z_erf, _ulps(kernel(z_erf, False), t_erf), LIBM_ERF_ULP),
            ("kernel erfc", z_erfc, _ulps(kernel(z_erfc, True), t_erfc), LIBM_ERFC_ULP),
            ("scipy erf", z_erf, _ulps(scipy_special.erf(z_erf), t_erf), SCIPY_ERF_ULP),
            ("scipy erfc", z_erfc, _ulps(scipy_special.erfc(z_erfc), t_erfc),
             _scipy_erfc_ulp(z_erfc))]
    shares = {}
    for name, z, ulps, bar in rows:
        with np.errstate(divide="ignore", invalid="ignore"):
            share = np.asarray(ulps / bar, dtype=np.float64)
        # a share that is not a number (a zero or NaN bound) counts as past it
        share = np.where(np.isnan(share), np.inf, share)
        i = int(np.argmax(share))
        shares[name] = (round(float(share[i]), 3), float(z[i]), round(float(ulps[i]), 2))
    over = {name: s for name, s in shares.items() if not s[0] <= 1.0}
    assert not over, f"(share of the bound, z, ulps) past the bound: {over}; all: {shares}"


@pytest.mark.parametrize("bases", [False, True])
@pytest.mark.parametrize("fcj", [False, True])
def test_the_box_kernels_hold_their_bound_on_every_plane(fcj, bases):
    """Each box kernel against the numpy builder (``profiles/box.py``), plane
    by plane and element by element, within :func:`_box_bound`: the D1 table's
    ulps carried through the box's own arithmetic.  The grid is the one-branch
    test's and the pure lines' (:func:`_box_rows`), so both branches of the
    switch, the rows a part in 1e6 either side of it, zero boxes, the far
    tails, the box's edges and η = 0 and 1 are all in it.  The forward's Ω is
    the bases' Ω to the bit, as ``box.py``'s one spelling says.

    The share of the bound used is a property of the grid, not of the
    kernels.  On darwin/arm64 the mixed rows use at most 0.15 of it and the
    pure lines 0.35 (Ω, η = 0, Γ = 1e-3, b/Γ = 0.07): about 3× headroom.  A
    grid wider still (Γ to 5, b/Γ to 3000, η = 1e-13) raised none past 0.35."""
    wheel = _box_wheel()
    a = _box_rows(fcj)
    got = _call_box(wheel, a, fcj, bases)
    want, bound = _box_oracle(a, fcj)
    shares = {name: _worst_share(got[name], want[name], bound[name]) for name in got}
    assert max(shares.values()) <= 1.0, shares
    if bases:
        assert _bits_equal(got["omega"], _call_box(wheel, a, fcj, False)["omega"])


#: Where ``atan2`` and ``exp`` were measured bit-equal between the kernels (the
#: C library's) and numpy, so the association check can ask for the bit.
_MEASURED_PLATFORM = ("darwin", "arm64")


def _kernel_erf_behind_box(monkeypatch, wheel) -> dict:
    """Put the kernels' own ``erf`` and ``erfc`` (``box_erf``, the ``libm``
    crate's) behind ``profiles/box.py``'s ``scipy.special`` for one test, so
    the numpy builder and the kernels call the same ``erf``.  Returns the
    calls each routine took, which the caller checks are not zero: a seam
    that no longer reaches ``box.py`` would compare scipy with ``libm`` and
    fail every bit for the wrong reason, or pass none."""
    from rietx.model.profiles import box

    calls = {"erf": 0, "erfc": 0}

    def via(name: str, complement: bool):
        def f(z):
            z = np.ascontiguousarray(z, dtype=np.float64)
            out = np.empty_like(z)
            wheel.box_erf(out.reshape(-1), z.reshape(-1), complement)
            calls[name] += 1
            return out

        return f

    special = types.SimpleNamespace(erf=via("erf", False), erfc=via("erfc", True))
    monkeypatch.setattr(box, "scipy", types.SimpleNamespace(special=special))
    return calls


def _association_oracle(a, fcj: bool) -> dict:
    """The numpy builder's planes for :func:`_box_rows`' rows: symmetric rows
    as ``derivative_bases`` stores them, and an FCJ bucket as numpy's node
    planes summed in the kernel's order (from 0.0, node by node, ``ω·dφ``
    formed before its multiply), which ``_node_mix``'s matmul is not."""
    from rietx.model.profiles.box import pv_box_derivs

    if not fcj:
        return _box_oracle(a, False)[0]
    g, e, b = (a[k][:, None, None] for k in ("w1", "w2", "bw"))
    vals = pv_box_derivs(a["x"][:, None, :] - a["phi"][:, :, None], g, e, b)
    want = {k: np.zeros_like(a["x"]) for k in ("omega", "d_gamma", "d_eta", "d_box",
                                                "d_pos", "d_sl", "d_hl")}
    pos = {k: np.zeros_like(a["x"]) for k in ("d_pos", "d_sl", "d_hl")}
    for m in range(a["phi"].shape[1]):
        w = a["om"][:, m, None]
        for name, k in (("omega", 0), ("d_gamma", 2), ("d_eta", 3), ("d_box", 4)):
            want[name] = want[name] + w * vals[k][:, m]
        for name, dp, dw in (("d_pos", "dphi", "dom"), ("d_sl", "dphi_sl", "dom_sl"),
                             ("d_hl", "dphi_hl", "dom_hl")):
            want[name] = want[name] + a[dw][:, m, None] * vals[0][:, m]
            pos[name] = pos[name] + (a["om"][:, m] * a[dp][:, m])[:, None] * vals[1][:, m]
    for name in pos:
        want[name] = want[name] - pos[name]
    return want


def _off_the_bits(got: dict, want: dict) -> set[str]:
    """The planes whose kernel values are not the oracle's to the bit."""
    return {name for name in got if not _bits_equal(got[name], want[name])}


@pytest.mark.parametrize("fcj", [False, True])
def test_the_box_kernels_keep_numpys_associations(monkeypatch, fcj):
    """**Associations as written**, which no bound wide enough for two
    ``erfc`` can see.  With the kernels' own ``erf`` and ``erfc`` behind
    ``box.py`` (:func:`_kernel_erf_behind_box`), every transcendental the two
    sides call is the same on darwin/arm64, where ``atan2`` and ``exp`` were
    measured bit-equal to numpy's: each symmetric plane must then be the
    builder's to the bit, and each FCJ plane the builder's node values summed
    in the kernel's order.  A reassociated expression anywhere moves a bit
    here (the positive arm is the next test).  Elsewhere numpy's ``atan2`` and
    ``exp`` may be its own routines, an ulp from the C library's, so the bound
    holds instead.  The wheel carries no seam of its own: the oracle borrows
    the kernels' ``erf``, not the reverse."""
    wheel = _box_wheel()
    a = _box_rows(fcj)
    got = _call_box(wheel, a, fcj, True)
    assert _bits_equal(_call_box(wheel, a, fcj, False)["omega"], got["omega"])
    bound = _box_oracle(a, fcj)[1]
    calls = _kernel_erf_behind_box(monkeypatch, wheel)
    want = _association_oracle(a, fcj)
    assert calls["erf"] and calls["erfc"], f"the seam did not reach box.py: {calls}"
    if (sys.platform, platform.machine()) == _MEASURED_PLATFORM:
        off = _off_the_bits(got, want)
        assert not off, (f"{sorted(off)} moved off the builder's bits with the "
                         "kernels' erf behind it: an association changed")
    else:
        for name in got:
            assert _worst_share(got[name], want[name], bound[name]) <= 1.0, name


#: The planes a regrouped Ω (``η·(ΔC_L/b) + (1−η)·(ΔC_G/b)``) moves: Ω and
#: ∂Ω/∂b, which is built from it, and in an FCJ bucket the three position
#: planes too, whose node sums multiply each node's Ω.
_REGROUPED = {False: {"omega", "d_box"},
              True: {"omega", "d_box", "d_pos", "d_sl", "d_hl"}}


@pytest.mark.parametrize("fcj", [False, True])
def test_the_association_check_sees_a_regrouped_omega(monkeypatch, fcj):
    """The positive arm of the association check (memory: a control needs
    one), perturbing the oracle rather than the wheel so it runs on every
    wheel.  Regroup ``box._closed``'s Ω as ``η·(ΔC_L/b) + (1−η)·(ΔC_G/b)``,
    one ulp's worth of association, and the same comparison must put exactly
    the planes built from Ω off the bits (:data:`_REGROUPED`), and no other.
    A comparison made vacuous (an array against itself, the oracle run
    through the kernel) fails here.  The bit is asked only where the check
    asks it."""
    from rietx.model.profiles import box

    if (sys.platform, platform.machine()) != _MEASURED_PLATFORM:
        pytest.skip("the association check asks for the bit only on darwin/arm64")
    wheel = _box_wheel()
    a = _box_rows(fcj)
    got = _call_box(wheel, a, fcj, True)
    calls = _kernel_erf_behind_box(monkeypatch, wheel)
    real = box._closed

    def regrouped(x, gamma, eta, b):
        _, dcl, dcg = real(x, gamma, eta, b)
        return eta * (dcl / b) + (1.0 - eta) * (dcg / b), dcl, dcg

    monkeypatch.setattr(box, "_closed", regrouped)
    want = _association_oracle(a, fcj)
    assert calls["erf"] and calls["erfc"], f"the seam did not reach box.py: {calls}"
    assert _off_the_bits(got, want) == _REGROUPED[fcj]


def test_the_box_bound_sees_a_dropped_branch(monkeypatch):
    """The positive arm of the bound (memory: a control needs one).  Drop the
    tail branch from the oracle, erf's difference on every element as a box
    with no ``erfc`` pair would draw it, and the same kernels must fall
    outside the same bound, in the tails where erf loses its digits to 1
    (measured 6e13 times the bound in Ω on darwin/arm64, on a pure Gaussian
    row's far tail, where erf's difference is 0 and the true one is not)."""
    from rietx.model.profiles import box

    wheel = _box_wheel()
    a = _box_rows(False)
    got = _call_box(wheel, a, False, True)

    def erf_everywhere(x, gamma, b):
        ax = np.abs(x)
        zhi = box._GAUSS_Z * (ax + 0.5 * b) / gamma
        zlo = box._GAUSS_Z * (ax - 0.5 * b) / gamma
        return 0.5 * (scipy_special.erf(zhi) - scipy_special.erf(zlo))

    monkeypatch.setattr(box, "_gauss_difference", erf_everywhere)
    want, bound = _box_oracle(a, False)
    assert _worst_share(got["omega"], want["omega"], bound["omega"]) > 10.0
    assert _worst_share(got["d_box"], want["d_box"], bound["d_box"]) > 10.0


# -- the one-sided exponential tail (rietx-kernels 1.6.0, WP-2351) -----------
#: The tail's four kernels, the twins of the four profile kernels above.
TAIL_KERNELS = ("omega_sym_tail", "omega_fcj_tail", "bases_sym_tail", "bases_fcj_tail")
TAIL_PLANES = ("omega", "d_pos", "d_gamma", "d_eta", "d_tail")


def _tail_wheel():
    import rietx_kernels

    if not all(hasattr(rietx_kernels, n) for n in (*TAIL_KERNELS, "tail_special")):
        pytest.skip(f"rietx-kernels {rietx_kernels.__version__} predates the "
                    "one-sided tail's kernels (1.6.0)")
    return rietx_kernels


def _tail_consts() -> tuple:
    """The numpy modules' constants as the tail kernels take them."""
    from rietx.model.profiles import faddeeva, tail, tof

    return (tail.TAIL_SERIES_RATIO, tail.TAIL_TRUNCATION, tail.TAIL_DECAY,
            np.array(tail._GAUSS_T), np.array(tail._GAUSS_W), tof.SQRT_8LN2,
            (float(faddeeva._WEIDEMAN_L), np.array(faddeeva._WEIDEMAN_A, dtype=np.float64),
             float(faddeeva._INV_SQRT_PI)),
            (tof._EULER_GAMMA, tof._SERIES_WEDGE, tof._SERIES_RADIUS, tof._SERIES_TERMS,
             tof._LENTZ_STEPS, tof._LENTZ_TOL, tof._LENTZ_TINY))


def _tail_bar() -> float:
    """What the closed form is held to, as a share of the terms it adds:
    3·ε·e^wedge, 1.99e-12.  Its one ill-conditioned step is the E₁ series,
    whose terms cancel by up to e^:data:`~rietx.model.profiles.tof._SERIES_WEDGE`
    inside its wedge, so two honest transcriptions part by a small multiple of
    ε times that.  It is the bar #2140 set for the time-of-flight profile, whose
    E₁ this is, and it moves with the wedge."""
    from rietx.model.profiles.tof import _SERIES_WEDGE

    return 3.0 * _EPS * float(np.exp(_SERIES_WEDGE))


def _tail_bound(x, g, e, m):
    """The five planes' bounds on |kernel − numpy|, element by element, in
    ``pv_tail_derivs``' order: :func:`_tail_bar` of the magnitudes of every term
    ``tail.py``'s closed form adds, with S = e^Q·E₁(Q) one term at its modulus.
    The Gauss rule's rows have no E₁, only ``exp``: 1e-14 of the plain profile's
    terms over the nodes, 45ε, room for two libraries' ``exp`` an ulp or two apart
    in each of its seven evaluations."""
    from rietx.model.profiles import tail

    x, g, e, m = np.broadcast_arrays(x, g, e, m)
    small = np.abs(m) < tail.TAIL_SERIES_RATIO * g
    a = np.where(small, tail.TAIL_SERIES_RATIO * g, np.abs(m))
    kap = tail.TAIL_DECAY / a
    y0 = np.where(m < 0.0, -1.0, 1.0) * x

    def terms(y):
        _, e_g, sq, q, sig = tail._one_sided(y, g, kap)
        _, _, lor, gau = _pv_parts(y, g)
        s2, s = sig * sig, np.abs(sq)
        # the reflected erfcx branch adds 2e^v and −g·erfcx
        v = 0.5 * kap * (kap * s2 - 2.0 * y)
        t_g = np.abs(e_g) + np.where(kap * s2 < y, 2.0 * kap * np.exp(np.minimum(v, 0.0)), 0.0)
        t_l = kap / np.pi * s
        return (t_l, t_g,
                kap * (e * (lor + t_l) + (1.0 - e) * (gau + t_g)),
                e * (t_l / kap + np.abs(q) * s / np.pi)
                + (1.0 - e) * (t_g / kap + np.abs(kap * s2 - y) * t_g + kap * s2 * gau),
                e * kap * kap / (2.0 * np.pi) * (s + 1.0 / np.abs(q))
                + (1.0 - e) * (kap * kap * sig * (t_g + gau) + kap * np.abs(y) * gau / sig)
                / tail.SQRT_8LN2)

    t = tail.TAIL_TRUNCATION
    zero, far = terms(y0), terms(y0 - a)
    l_, g_, y_, k_, w_ = ((p + t * q) / tail._TAIL_MASS for p, q in zip(zero, far, strict=True))
    closed = (e * l_ + (1.0 - e) * g_, y_, w_, l_ + g_,
              k_ * kap / a + t * far[2] / tail._TAIL_MASS)
    nodes = [0.0] * 5
    for tk, wk in ((0.0, 1.0), *zip(tail._GAUSS_T, tail._GAUSS_W, strict=True)):
        pv = [p for p, _ in _pvd_terms(x - np.where(small, m, 0.0) * tk, g, e)]
        nodes = [n + 2.0 * wk * p for n, p in zip(nodes, [*pv, pv[1]], strict=True)]
    bar = _tail_bar()
    # a subnormal value's ulp is no share of it, so each bound has a floor
    floor = _TINY / np.minimum(g, 1.0) ** 2
    return [np.where(small, 1e-14 * n, bar * c) + floor
            for n, c in zip(nodes, closed, strict=True)]


#: |m|/Γ on both branches, a part in 1e6 either side of the switch, no tail at
#: all, and tails far longer than a line.
_TAIL_OVER_GAMMA = (0.0, 1e-9, 1e-3, 0.1, 0.15 * (1.0 - 1e-6), 0.15 * (1.0 + 1e-6), 0.3,
                    1.0, 3.0, 10.0, 100.0, 1000.0)


def _tail_rows(fcj: bool):
    """Kernel rows over η (the pure lines and a mixture), Γ, |m|/Γ
    (:data:`_TAIL_OVER_GAMMA`) and both signs, each window 30Γ + 1.5|m| either
    side.  The width is no multiple of the kernels' eight lanes.  ``fcj`` adds
    four nodes a row, as :func:`_box_rows`."""
    grid = np.array([(eta, gamma, sign * r * gamma) for eta in (0.0, 0.3, 1.0)
                     for gamma in (1e-3, 0.02, 0.3, 2.0) for r in _TAIL_OVER_GAMMA
                     for sign in (1.0, -1.0)])
    e, g, m = grid.T
    n, w = len(grid), 203
    x = np.linspace(-1.0, 1.0, w)[None, :] * (30.0 * g + 1.5 * np.abs(m))[:, None]
    args = dict(x=np.ascontiguousarray(x), rows=np.arange(n, dtype=np.int64),
                pos=np.zeros(n), w1=g.copy(), w2=e.copy(),
                width=np.full(n, w, dtype=np.int64), tm=m.copy())
    if fcj:
        rng = np.random.default_rng(2351)
        om = rng.uniform(0.1, 1.0, (n, 4))
        args.update(phi=np.linspace(-1.0, 1.0, 4)[None, :] * g[:, None],
                    om=om / om.sum(axis=1, keepdims=True),
                    **{k: rng.standard_normal((n, 4)) for k in (
                        "dphi", "dom", "dphi_sl", "dom_sl", "dphi_hl", "dom_hl")})
    return args


def _call_tail(wheel, a, fcj: bool, bases: bool, ranges=None, fill=0.0):
    """One raw kernel call over every row, or one for each of ``ranges``; the
    planes it wrote, ``fill`` wherever it did not."""
    shape = a["x"].shape
    names = (TAIL_PLANES + (("d_sl", "d_hl") if fcj else ())) if bases else ("omega",)
    planes = {k: np.full(shape, fill) for k in names}
    kernel = getattr(wheel, f"{'bases' if bases else 'omega'}_{'fcj' if fcj else 'sym'}_tail")
    args = [a["x"], a["rows"], *([] if fcj else [a["pos"]]), a["w1"], a["w2"], a["width"],
            a["tm"]]
    if fcj:
        args += [a["phi"], a["om"]]
        if bases:
            args += [a[k] for k in ("dphi", "dom", "dphi_sl", "dom_sl", "dphi_hl", "dom_hl")]
            args.append(True)
    for lo, hi in ranges or ((0, len(a["rows"])),):
        kernel(*planes.values(), *args, _tail_consts(), lo, hi)
    return planes


def _tail_oracle(a, fcj: bool):
    """The numpy builder's planes for the same rows, an FCJ bucket's nodes
    summed in the kernel's order, and each plane's bound: its nodes' bounds
    through the same weights, and in a bucket a rounding of every node term."""
    from rietx.model.profiles.tail import pv_tail_derivs

    g, e, m = (a[k][:, None] for k in ("w1", "w2", "tm"))
    if not fcj:
        xs = a["x"] - a["pos"][:, None]
        want = dict(zip(TAIL_PLANES, pv_tail_derivs(xs, g, e, m), strict=True))
        want["d_pos"] = -want["d_pos"]
        return want, dict(zip(TAIL_PLANES, _tail_bound(xs, g, e, m), strict=True))
    x3 = a["x"][:, None, :] - a["phi"][:, :, None]
    g, e, m = g[:, :, None], e[:, :, None], m[:, :, None]
    # a bucket's rows broadcast over its nodes, as derivative_bases calls it
    vals, bnds = pv_tail_derivs(x3, g, e, m), _tail_bound(x3, g, e, m)
    want, bound = {}, {}

    def mix(weights, plane):
        total = np.zeros_like(a["x"])
        for k in range(weights.shape[1]):
            total = total + weights[:, k, None] * plane[:, k]
        return total

    slack = 2 * a["phi"].shape[1] * _EPS
    om, aom = a["om"], np.abs(a["om"])
    for name, k in (("omega", 0), ("d_gamma", 2), ("d_eta", 3), ("d_tail", 4)):
        want[name] = mix(om, vals[k])
        bound[name] = mix(aom, bnds[k] + slack * np.abs(vals[k]))
    for name, dp, dw in (("d_pos", "dphi", "dom"), ("d_sl", "dphi_sl", "dom_sl"),
                         ("d_hl", "dphi_hl", "dom_hl")):
        wdp = om * a[dp]
        want[name] = mix(a[dw], vals[0]) - mix(wdp, vals[1])
        bound[name] = (mix(np.abs(a[dw]), bnds[0] + slack * np.abs(vals[0]))
                       + mix(np.abs(wdp), bnds[1] + slack * np.abs(vals[1])))
    return want, bound


def _call_special(wheel, z, x):
    """(e^z·E₁(z), erfcx(|x|)) by the kernels' own routines, in ``z``'s and
    ``x``'s shapes."""
    z, x = np.asarray(z, dtype=np.complex128), np.asarray(x, dtype=np.float64)
    re, im, cx = np.empty(z.size), np.empty(z.size), np.empty(x.size)
    wheel.tail_special(re, im, cx, z.real.reshape(-1).copy(), z.imag.reshape(-1).copy(),
                       x.reshape(-1).copy(), _tail_consts())
    return (re + 1j * im).reshape(z.shape), cx.reshape(x.shape)


def _e1_arguments():
    """The Q the tail asks of E₁: Im Q = κΓ/2 from a long tail's 3e-3 to the
    switch's 23, and Re Q across the wedge, both its edges and far outside."""
    im = np.geomspace(3e-3, 24.0, 25)
    re = np.concatenate([np.linspace(-75.0, 12.0, 349), [-700.0, -61.0, 30.0, 700.0]])
    return (re[:, None] + 1j * im[None, :]).reshape(-1)


def test_the_tail_special_functions_are_numpys():
    """The kernels' ``e^z·E₁(z)`` within :func:`_tail_bar` of ``tof.py``'s, in
    the wedge and out of it, and their ``erfcx`` its to 4 ulp.  On darwin/arm64
    the worst are 0.10 of the bar and the bit."""
    from rietx.model.profiles.tof import _erfcx_abs, _scaled_exp1_numpy

    wheel = _tail_wheel()
    z, x = _e1_arguments(), np.concatenate([np.linspace(0.0, 40.0, 4001), [1e3, 1e8]])
    got_s, got_x = _call_special(wheel, z, -x)
    want_s, want_x = _scaled_exp1_numpy(z), _erfcx_abs(x)
    share = np.abs(got_s - want_s) / (_tail_bar() * np.abs(want_s))
    assert share.max() <= 1.0, (z[share.argmax()], share.max())
    assert np.all(np.abs(got_x - want_x) <= 4.0 * np.spacing(want_x))


def test_the_e1_series_stops_early_on_the_full_sums_bits():
    """The kernels stop the series once its terms can move no bit, where numpy
    sums all :data:`~rietx.model.profiles.tof._SERIES_TERMS`.  Held to a
    transcription that sums them all, on the C library both sides call."""
    from rietx.model.profiles import tof

    if (sys.platform, platform.machine()) != _MEASURED_PLATFORM:
        pytest.skip("the two sides' C library was measured the same only on darwin/arm64")
    wheel = _tail_wheel()

    def full(z, n_terms):
        zr, zi = z.real, z.imag
        tr, ti, ar, ai = zr, zi, zr, zi
        for n in range(2, n_terms + 1):
            inv = 1.0 / n
            pr, pi = -tr, -ti
            tr, ti = (pr * zr - pi * zi) * inv, (pr * zi + pi * zr) * inv
            ar, ai = ar + tr * inv, ai + ti * inv
        lr = -tof._EULER_GAMMA - math.log(abs(z)) + ar
        li = -math.atan2(zi, zr) + ai
        er, ei = math.exp(zr) * math.cos(zi), math.exp(zr) * math.sin(zi)
        return complex(er * lr - ei * li, er * li + ei * lr)

    z = _e1_arguments()
    z = z[(np.abs(z) + z.real <= tof._SERIES_WEDGE) & (np.abs(z) <= tof._SERIES_RADIUS)]
    got = _call_special(wheel, z, np.zeros(1))[0].view(np.float64)
    assert _bits_equal(got, np.array([full(complex(v), tof._SERIES_TERMS)
                                      for v in z]).view(np.float64))
    # the positive arm: a sum cut short is seen
    assert not _bits_equal(got, np.array([full(complex(v), 60) for v in z]).view(np.float64))


@pytest.mark.parametrize("bases", [False, True])
@pytest.mark.parametrize("fcj", [False, True])
def test_the_tail_kernels_hold_their_bound_on_every_plane(fcj, bases):
    """Each tail kernel against the numpy builder (``profiles/tail.py``), plane
    by plane and element by element, within :func:`_tail_bound`, over
    :func:`_tail_rows`: both branches and a part in 1e6 either side of their
    switch, no tail, both signs, the pure lines and tails 1000Γ long.  The
    forward's Ω is the bases' to the bit, ``tail.py``'s one spelling."""
    wheel = _tail_wheel()
    a = _tail_rows(fcj)
    got = _call_tail(wheel, a, fcj, bases)
    want, bound = _tail_oracle(a, fcj)
    shares = {name: _worst_share(got[name], want[name], bound[name]) for name in got}
    assert max(shares.values()) <= 1.0, shares
    if bases:
        assert _bits_equal(got["omega"], _call_tail(wheel, a, fcj, False)["omega"])


def _kernel_special_behind_tail(monkeypatch, wheel) -> dict:
    """Put the kernels' own E₁ and ``erfcx`` (``tail_special``) behind
    ``profiles/tail.py`` for one test; returns the calls each took, which the
    caller checks are not zero."""
    from rietx.model.profiles import tail

    calls = {"e1": 0, "erfcx": 0}

    def e1(z):
        calls["e1"] += 1
        return _call_special(wheel, z, np.zeros(1))[0]

    def erfcx(x):
        calls["erfcx"] += 1
        return _call_special(wheel, np.ones(1), x)[1]

    monkeypatch.setattr(tail, "scaled_exp1", e1)
    monkeypatch.setattr(tail, "_erfcx_abs", erfcx)
    return calls


def _tail_moved(a, got, want, bound) -> set:
    """The planes off the builder's bits, once the kernels' own E₁ and ``erfcx``
    are behind it.  One allowance: ``tail.py`` forms Q·S(Q) and 1/Q as numpy
    complex arithmetic, which numpy fuses where the machine can and a kernel
    built for every machine does not.  They reach ∂/∂Γ and ∂/∂m alone, times η,
    so on the closed form's rows with η > 0 those two are held to 2ε of the
    terms they add (0.75ε measured), and every other value to the bit."""
    from rietx.model.profiles.tail import TAIL_SERIES_RATIO

    fused = (a["w2"] > 0.0) & (np.abs(a["tm"]) >= TAIL_SERIES_RATIO * a["w1"])
    moved = _off_the_bits({k: v[~fused] for k, v in got.items()},
                          {k: v[~fused] for k, v in want.items()})
    for name in got:
        g, w = got[name][fused], want[name][fused]
        if name in ("d_gamma", "d_tail"):
            tight = bound[name][fused] * (2.0 * _EPS / _tail_bar())
            if _worst_share(g, w, tight) > 1.0:
                moved.add(name)
        elif not _bits_equal(g, w):
            moved.add(name)
    return moved


@pytest.mark.parametrize("fcj", [False, True])
def test_the_tail_kernels_keep_numpys_associations(monkeypatch, fcj):
    """**Associations as written**, which the bound is too wide to see.  With
    the kernels' own E₁ and ``erfcx`` behind ``tail.py``, only ``exp`` is left to
    differ, and on darwin/arm64 it does not: every plane must be the builder's
    bits, but for :func:`_tail_moved`'s one allowance.  Elsewhere the bound
    holds instead, as for the box."""
    wheel = _tail_wheel()
    a = _tail_rows(fcj)
    got = _call_tail(wheel, a, fcj, True)
    bound = _tail_oracle(a, fcj)[1]
    calls = _kernel_special_behind_tail(monkeypatch, wheel)
    want = _tail_oracle(a, fcj)[0]
    assert calls["e1"] and calls["erfcx"], f"the seam did not reach tail.py: {calls}"
    if (sys.platform, platform.machine()) == _MEASURED_PLATFORM:
        moved = _tail_moved(a, got, want, bound)
        assert not moved, f"{sorted(moved)} moved off the builder's bits"
    else:
        for name in got:
            assert _worst_share(got[name], want[name], bound[name]) <= 1.0, name


def test_the_tail_checks_see_a_regrouped_and_a_wrong_line(monkeypatch):
    """The positive arms.  A regrouped Ω in the oracle leaves the bits, on Ω
    alone; and an oracle that forgets the kernel's truncation, 0.1 % of the
    line, falls outside the bound on every plane."""
    from rietx.model.profiles import tail

    wheel = _tail_wheel()
    a = _tail_rows(False)
    got = _call_tail(wheel, a, False, True)
    bound = _tail_oracle(a, False)[1]
    real = tail._closed_derivs
    if (sys.platform, platform.machine()) == _MEASURED_PLATFORM:
        with monkeypatch.context() as mp:
            _kernel_special_behind_tail(mp, wheel)

            def regrouped(x, gamma, eta, m):
                _, dx, dg, de, dm = real(x, gamma, eta, m)
                _, dl, dgau = tail._closed(x, gamma, eta, m)
                return dgau + eta * (dl - dgau), dx, dg, de, dm

            mp.setattr(tail, "_closed_derivs", regrouped)
            assert _tail_moved(a, got, _tail_oracle(a, False)[0], bound) == {"omega"}
    monkeypatch.setattr(tail, "TAIL_TRUNCATION", 0.0)
    want = _tail_oracle(a, False)[0]
    for name in got:
        assert _worst_share(got[name], want[name], bound[name]) > 10.0, name


@pytest.mark.parametrize("fcj", [False, True])
def test_a_tail_value_never_depends_on_its_lane(fcj):
    """The kernels take eight points at once.  A point's five values are the
    same bits whatever shares its lanes: in a window of one, in windows of
    every width up to 17, and in rows split across calls in any order; and
    nothing past a window's end is written."""
    wheel = _tail_wheel()
    a = _tail_rows(fcj)
    n, w = a["x"].shape
    whole = _call_tail(wheel, a, fcj, True)
    split = _call_tail(wheel, a, fcj, True, ranges=((n // 3, n), (0, n // 3)))
    for name in whole:
        assert _bits_equal(whole[name], split[name]), name
    for start, width in ((90, 1), (95, 7), (99, 17), (0, w)):
        widths = np.minimum(np.arange(n) % 18, width) if width == 17 else np.full(n, width)
        b = dict(a, x=np.ascontiguousarray(a["x"][:, start:start + width]),
                 width=widths.astype(np.int64))
        got = _call_tail(wheel, b, fcj, True, fill=-7.0)
        inside = np.arange(b["x"].shape[1])[None, :] < widths[:, None]
        for name in whole:
            want = whole[name][:, start:start + b["x"].shape[1]]
            assert _bits_equal(got[name][inside], want[inside]), (name, width)
            assert np.all(got[name][~inside] == -7.0), (name, width)


def test_the_tail_kernels_refuse_constants_that_do_not_pair():
    """The constants cross as one tuple; a Gauss rule whose nodes and weights
    do not pair, or fewer than two Weideman coefficients, is refused rather
    than read past, and so is an E₁ budget no call would come back from."""
    wheel = _tail_wheel()
    x = np.zeros((1, 3))
    head = (np.zeros((1, 3)), x, np.zeros(1, dtype=np.int64), np.zeros(1), np.ones(1),
            np.zeros(1), np.full(1, 3, dtype=np.int64), np.zeros(1))
    good = _tail_consts()
    wheel.omega_sym_tail(*head, good, 0, 1)
    with pytest.raises(ValueError, match="gauss_t has 5 nodes, gauss_w 6"):
        wheel.omega_sym_tail(*head, (*good[:3], good[3][:5].copy(), *good[4:]), 0, 1)
    short = (good[6][0], good[6][1][:1].copy(), good[6][2])
    with pytest.raises(ValueError, match="weideman_a has 1 coefficients"):
        wheel.omega_sym_tail(*head, (*good[:6], short, good[7]), 0, 1)
    for at, name in ((3, "series_terms"), (4, "lentz_steps")):
        e1 = (*good[7][:at], 2**64 - 1, *good[7][at + 1:])
        with pytest.raises(ValueError, match=f"{name} .* is over"):
            wheel.omega_sym_tail(*head, (*good[:7], e1), 0, 1)


# -- a whole fit --------------------------------------------------------------
#: The fit-level guard's two bars (WP-1940 § The relaxed rule, item 3), each a
#: runaway guard and never a tolerance.  The trigger fit lands 0.42 esd from
#: the numpy path's on Linux x86-64 with 1.2.0's SLEEF ``exp`` (0.34 on 1.1.0),
#: and 0.22 on darwin/arm64, whose 1.2.0 build is 1.1.0's.  A SLEEF build for
#: arm64, which does not ship, measured 0.53.  All of it lies along one ridge:
#: the instrument's Lorentzian ``x`` against the phases' ``lor_size``, which
#: broaden alike.  The curve stays within 9.8e-5 σ there.  cpd-1a has no FCJ
#: rows and lands on the numpy path's bits on darwin/arm64, yet its curve
#: moved 1.68e-2 σ on the macOS x86-64 runner (i7-8700B, numpy 2.4.6) and
#: under 1e-2 σ when the same job reran: there a fit's stopping point is not
#: even repeatable (the bench's docstring).  That is the widest gap measured,
#: and the curve bar sits 15× above it.
FIT_THETA_ESD = 5.0
FIT_CURVE_SIGMA = 0.25

#: The paths compared in esd units leave out the width blocks, which the
#: trigger plan frees in sets the data cannot split.  Γ_G² =
#: (u + gauss_strain)·tan²θ + v·tanθ + w + gauss_size·(1 + tan²θ)
#: (``caglioti.gaussian_fwhm``), so each phase's peaks see only
#: w + gauss_size and u + gauss_strain + gauss_size.  With u, w and every
#: phase's two terms free, w trades against the gauss_sizes and u against
#: the gauss_strains at no cost, up to the floors.  Since WP-1938 the two
#: paths stop at different points of that set: w 0.00449 with every
#: gauss_size near 0 on numpy, w 5.3e-8 with each gauss_size near 0.0045 on
#: the kernels (darwin/arm64, ``[dev,jax]``).  χ²_red agrees to 2.7e-9
#: relative and the curve to 1.6e-4 σ, while the numpy end's esds, taken at
#: a corner of the set, put the gap at 54 esd.  On that run every other
#: parameter moved 0.11 esd at most (``profile.x``, now left out below).
#: The curve bar still covers every width in both blocks.
#:
#: The Lorentzian block is the same set.  Γ_L = (x + lor_size)/cosθ +
#: (y + lor_strain)·tanθ (``forward.py``'s phase loop), and the plan frees x,
#: y and every phase's two terms in one stage, so x trades against the
#: lor_sizes and y against the lor_strains at no cost.  Linux x86-64's Kernels
#: job put ``profile.x`` 181 esd apart once and passed on the same source
#: twice before it.  A start 1e-14 away does it on darwin/arm64: x at 0 and
#: every lor_size 0.0448 higher, while every other parameter agrees to 0.01
#: esd and the curve to 1.2e-4 σ.
WIDTH_NULL_SET = ("instrument.profile.u", "instrument.profile.w",
                  "instrument.profile.x", "instrument.profile.y")
WIDTH_NULL_SUFFIXES = (".gauss_size", ".gauss_strain", ".lor_size", ".lor_strain")


@pytest.fixture(scope="module")
def bench():
    """``examples/bench_refinement.py`` imported once for both cases, as
    ``test_bench_refinement.py``'s fixture of the same name imports it."""
    path = Path(__file__).resolve().parent.parent / "examples" / "bench_refinement.py"
    spec = importlib.util.spec_from_file_location("bench_refinement", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["bench_refinement"] = module
    spec.loader.exec_module(module)
    return module


@pytest.mark.slow
@pytest.mark.parametrize("case", ["trigger", "cpd-1a"])
def test_a_fit_on_the_kernels_lands_where_the_numpy_path_does(bench, case):
    """The relaxed rule's third clause: the two spike fits, once on each path.

    A last-bit difference in the kernels is amplified by the solver into where
    it stops, so the parameters are compared in esd units against a bar
    several times the measured gap, and the fitted curves in units of σ, which
    do not move along a flat direction.  The kernel bars above are the sharp
    test.  This one says a fit on the kernels is still the numpy path's fit.
    """
    try:
        setup = {"trigger": bench._trigger, "cpd-1a": bench._cpd_1a}[case]()
    except FileNotFoundError as exc:
        pytest.skip(str(exc))

    def fit(on: bool):
        compiled.set_enabled(on)
        ref = rx.Refinement(setup.structure.model_copy(deep=True),
                            setup.instrument.model_copy(deep=True), history=False)
        return ref.fit(setup.data, plan=setup.plan, mode=setup.mode,
                       two_theta_limits=setup.limits)

    want, got = fit(False), fit(True)
    w = {p.path: p for p in want.parameters}
    g = {p.path: p for p in got.parameters}
    # a phase held on one path only (WP-1301) is a fit that went elsewhere
    assert w.keys() == g.keys(), (
        f"refined on one path only: numpy {sorted(w.keys() - g.keys())}, "
        f"kernels {sorted(g.keys() - w.keys())}")
    shift = {k: abs(g[k].value - p.value) / p.stderr for k, p in w.items()
             if p.stderr is not None and np.isfinite(p.stderr) and p.stderr > 0
             and k not in WIDTH_NULL_SET
             and not k.endswith(WIDTH_NULL_SUFFIXES)}
    assert shift, "no refined parameter carries an esd to compare in"
    worst = max(shift, key=shift.get)
    assert shift[worst] < FIT_THETA_ESD, f"{worst} moved {shift[worst]:.3f} esd"
    dy = np.abs(np.asarray(got.y_calc) - np.asarray(want.y_calc)) / want.sig()
    assert dy.max() < FIT_CURVE_SIGMA, f"the curve moved {dy.max():.2e} σ"


# -- the pool -----------------------------------------------------------------
def test_the_pool_engages_on_work_never_on_rows():
    """The 512-row floor this replaced (WP-1940) was wrong both ways.  No call
    of the trigger fit reached it, so its 1.6 ms FCJ calls ran on one core,
    while a 512-row symmetric call over a narrow window is tens of µs of work
    that splitting slows to 0.2-0.5×."""
    def splits(kernel, n_rows, nodes, width, w_max):
        return compiled._splits(kernel, np.arange(n_rows),
                                np.full(n_rows, width, dtype=np.int64), nodes,
                                w_max)

    # the trigger fit's largest FCJ call, measured at 1.6 ms (omega) inline
    assert splits("omega_fcj", 494, 8, 151, 167)
    assert splits("bases_fcj", 494, 8, 151, 167)
    # more rows than the old floor, too little work to pay for the dispatch
    assert not splits("omega_sym", 512, 1, 20, 30)
    assert not splits("bases_sym", 512, 1, 20, 30)
    # one padded bound, two summed widths: the sum decides, not the padding
    assert not splits("omega_sym", 2000, 1, 10, 100)
    assert splits("omega_sym", 2000, 1, 50, 100)


@pytest.mark.parametrize("axial", [False, True])
def test_a_split_call_lands_on_the_inline_bits(monkeypatch, axial):
    """Rows are disjoint and each is computed whole inside one chunk, so where
    the threshold sits must not move a bit of any plane.  Asserted with every
    call forced through a four-worker pool, since the suite runs one kernel
    thread per xdist worker and would otherwise never split at all.

    ``axial=False`` reaches the two symmetric kernels, ``axial=True`` the two
    FCJ ones with the axial planes built.
    """
    model, values = _model(axial=axial)
    compiled.set_enabled(True)

    def planes():
        out = [model._phase_component_batched(ip, values)
               for ip in range(len(model.phases))]
        for p in model.derivative_bases(values).planes:
            out += [a for a in (p.omega, p.d_pos, p.d_gamma, p.d_eta, p.d_sl,
                                p.d_hl) if a is not None]
        return out

    monkeypatch.setattr(compiled, "_THREAD_MIN_NS", float("inf"))
    want = planes()
    pool = ThreadPoolExecutor(max_workers=4)
    real, submitted = pool.submit, []
    monkeypatch.setattr(
        pool, "submit", lambda *a: submitted.append(a) or real(*a))
    monkeypatch.setattr(compiled, "_POOL", pool)
    monkeypatch.setattr(compiled, "_POOL_WORKERS", 4)
    monkeypatch.setattr(compiled, "_THREAD_MIN_NS", 0.0)
    real_splits, split = compiled._splits, set()

    def counted(kernel, *a):
        s = real_splits(kernel, *a)
        if s:
            split.add(kernel)
        return s

    monkeypatch.setattr(compiled, "_splits", counted)
    try:
        got = planes()
    finally:
        pool.shutdown()
    assert submitted, "nothing reached the pool, so nothing was compared"
    reached = ({"omega_fcj", "bases_fcj"} if axial
               else {"omega_sym", "bases_sym"})
    assert reached <= split, f"never split: {sorted(reached - split)}"
    assert len(got) == len(want)
    for g, w in zip(got, want):
        assert _bits_equal(g, w)


# -- the contract -------------------------------------------------------------
def test_the_switch_turns_the_tier_off_without_a_reinstall():
    """``RIETX_COMPILED=0``'s python-level twin: the knob a user who cannot run
    the compiled tier reaches for, since an extra could not have removed it."""
    compiled.set_enabled(False)
    assert not compiled.enabled()
    model, values = _model(axial=True)
    assert np.isfinite(model.evaluate(values)).all()
    compiled.set_enabled(True)
    assert compiled.enabled()


def _fresh_load(monkeypatch, wheel=None, *, absent=False):
    """Forget this process's load and warning, with ``wheel`` (or no wheel at
    all) where ``import rietx_kernels`` will look.  ``monkeypatch`` puts the
    real module and every latch back after the test."""
    monkeypatch.setattr(compiled, "_KERNELS", None)
    monkeypatch.setattr(compiled, "_UNAVAILABLE", None)
    monkeypatch.setattr(compiled, "_WARNED", False)
    if absent:
        # ``None`` in sys.modules makes the import raise, as a missing wheel does
        monkeypatch.setitem(sys.modules, "rietx_kernels", None)
    elif wheel is not None:
        monkeypatch.setitem(sys.modules, "rietx_kernels", wheel)


def _wheel(**changes):
    """A stand-in for the wheel: the real one's names, with ``changes`` applied
    and a ``None`` change deleting the name."""
    import rietx_kernels

    fake = types.ModuleType("rietx_kernels")
    for name in ("__version__", "KERNEL_ABI", *compiled.KERNEL_NAMES):
        setattr(fake, name, getattr(rietx_kernels, name))
    for name, value in changes.items():
        if value is None:
            delattr(fake, name)
        else:
            setattr(fake, name, value)
    return fake


def test_a_build_without_the_wheel_still_fits(monkeypatch):
    """The soft import is why the wheel can be a hard dependency and a
    ``--no-deps`` install still work, so the test removes the wheel rather than
    reading the code and believing it."""
    model, values = _model(axial=True)
    compiled.set_enabled(True)
    want = model.evaluate(values)
    _fresh_load(monkeypatch, absent=True)
    assert not compiled.available()
    assert compiled.unavailable().startswith(
        "importing rietx_kernels raised ModuleNotFoundError")
    assert compiled.accumulate(len(model.tt), []) is None
    got = model.evaluate(values)
    assert _rel(got, want) < 1e-13


def test_a_wheel_of_another_interface_is_declined_by_both_numbers(monkeypatch):
    """pip's ``<N+1`` refuses this first; the integer check is for an install
    that went round the resolver, and its reason must name both sides."""
    other = compiled.KERNEL_ABI + 1
    _fresh_load(monkeypatch, _wheel(KERNEL_ABI=other, __version__=f"{other}.0.0"))
    assert not compiled.available()
    why = compiled.unavailable()
    assert f"rietx_kernels {other}.0.0 has kernel interface {other}" in why
    assert f"this rietx calls interface {compiled.KERNEL_ABI}" in why


def test_a_wheel_lacking_a_kernel_is_declined_by_name(monkeypatch):
    """A kernel the wheel lacks declines the whole tier, as a wrong interface
    number does.  Serving the other four would make which path ran a function
    of which kernel a call reached."""
    _fresh_load(monkeypatch, _wheel(bases_fcj=None, omega_sym="not a kernel"))
    assert not compiled.available()
    assert compiled.unavailable().endswith("lacks the kernels omega_sym, bases_fcj")
    assert compiled.bases_fcj(*[None] * 16) is False


def test_a_wheel_before_the_floor_is_declined_whole_and_says_so(monkeypatch):
    """A 1.4.0 wheel lacks the structure figure's ``render_rows_cued``
    (WP-1548).  Under the 1.5 floor it is declined like any wheel missing a
    kernel, so the indexer runs its numpy loop beside the model's, and the one
    warning names the pin that installs it."""
    monkeypatch.delenv(COMPILED_ENV, raising=False)
    _fresh_load(monkeypatch, _wheel(__version__="1.4.0", render_rows_cued=None))
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always")
        compiled.set_enabled(None)
        assert compiled.dichotomy_kernels() is None
    assert compiled.KERNEL_FLOOR == "1.5"
    assert compiled.unavailable() == "rietx_kernels 1.4.0 lacks the kernel render_rows_cued"
    runtime = [str(w.message) for w in seen if issubclass(w.category, RuntimeWarning)]
    assert len(runtime) == 1, runtime
    pin = f"rietx-kernels>={compiled.KERNEL_FLOOR},<{compiled.KERNEL_ABI + 1}"
    assert f'pip install "{pin}"' in runtime[0]


def test_a_decline_warns_once_and_never_when_the_numpy_path_was_chosen(
        monkeypatch):
    """A tier that did not run must say so (WP-1521), once a process, and only
    when it was wanted.  ``RIETX_COMPILED=0`` and :func:`set_enabled` are both
    a choice of the numpy path, so neither warns."""
    monkeypatch.delenv(COMPILED_ENV, raising=False)
    _fresh_load(monkeypatch, absent=True)
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always")
        compiled.set_enabled(None)
        assert not compiled.enabled()
        compiled.set_enabled(None)
        assert not compiled.enabled()
        compiled.set_enabled(True)
        compiled.enabled()
    runtime = [w for w in seen if issubclass(w.category, RuntimeWarning)]
    assert len(runtime) == 1, [str(w.message) for w in runtime]
    text = str(runtime[0].message)
    assert compiled.unavailable() in text
    pin = f"rietx-kernels>={compiled.KERNEL_FLOOR},<{compiled.KERNEL_ABI + 1}"
    assert f'pip install "{pin}"' in text
    assert f"{COMPILED_ENV}=0" in text

    monkeypatch.setenv(COMPILED_ENV, "0")
    _fresh_load(monkeypatch, absent=True)
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always")
        compiled.set_enabled(None)
        assert not compiled.enabled()
        assert not compiled.available()
    assert not [w for w in seen if issubclass(w.category, RuntimeWarning)]


def test_capabilities_says_why_the_kernels_did_not_load(monkeypatch):
    """The flag says the build is slow; the reason says what to do about it."""
    assert rx.capabilities().compiled_kernels_unavailable is None
    _fresh_load(monkeypatch, _wheel(KERNEL_ABI=compiled.KERNEL_ABI + 1))
    compiled.set_enabled(None)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        caps = rx.capabilities()
    assert caps.features["compiled_kernels_active"] is False
    assert caps.features["compiled_kernels"] is False
    assert caps.compiled_kernels_unavailable == compiled.unavailable()
    assert "kernel interface" in caps.compiled_kernels_unavailable
    # forcing the switch on cannot make a declined tier run (WP-1521)
    compiled.set_enabled(True)
    assert rx.capabilities().features["compiled_kernels_active"] is False


def test_the_pin_is_the_kernel_interface_and_numba_is_gone():
    """``pyproject``'s range is :data:`compiled.KERNEL_FLOOR` and
    :data:`compiled.KERNEL_ABI` written a second time, so a bump of either
    alone fails here.  The floor is a minor of the interface's major."""
    path = Path(__file__).resolve().parents[1] / "pyproject.toml"
    project = tomllib.loads(path.read_text(encoding="utf-8"))["project"]
    deps = project["dependencies"]
    abi, floor = compiled.KERNEL_ABI, compiled.KERNEL_FLOOR
    assert floor.split(".")[0] == str(abi)
    assert [d for d in deps if d.startswith("rietx-kernels")] == [
        f"rietx-kernels>={floor},<{abi + 1}"]
    every = deps + [d for extra in project["optional-dependencies"].values()
                    for d in extra]
    assert not [d for d in every if d.lower().startswith(("numba", "llvmlite"))]


def test_the_thread_count_is_settable_and_never_zero(monkeypatch):
    """A pool of zero workers raises, and the environment is a stranger's."""
    from rietx._about import COMPILED_THREADS_ENV

    for raw, want in (("1", 1), ("4", 4), ("0", 1), ("-3", 1), ("", None),
                      ("many", None)):
        monkeypatch.setenv(COMPILED_THREADS_ENV, raw)
        got = compiled.n_threads()
        assert got >= 1
        if want is not None:
            assert got == want, f"{raw!r} gave {got}"


def test_a_platform_without_threads_gets_one_whatever_is_asked(monkeypatch):
    """Pyodide's CPython has no threads, so a pool there could never start a
    worker: the count is one even when the environment asks for more (WP-1966)."""
    from rietx._about import COMPILED_THREADS_ENV

    monkeypatch.setattr(compiled, "_CAN_THREAD", False)
    monkeypatch.setenv(COMPILED_THREADS_ENV, "4")
    assert compiled.n_threads() == 1
