"""rietx's flight-time forward model against TOPAS's, on a synthetic bank.

The corroboration Yue's ruling on yue-here/rietx issue #193 puts in this cut,
in CI: ``tests/data/tof/topas_synthetic/`` holds a synthetic two-phase bank
(``spec.json``), the ``.inp`` that ``rietx.io.projects.topas_tof.from_tof``
wrote for it, and the ``Y_calc`` TOPAS v6 computed from that input as a black
box.  Synthetic input, no measured data; the directory's README has the
program, the date and the hashes.

Three claims, each with the arm that could fail it:

* **the input is this tree's**: regenerating the ``.inp`` from ``spec.json``
  reproduces the vendored file's text exactly and each of its numbers to
  1e-13 relative, so the comparison is of the model this tree would write and
  not of a stale one;
* **the curves agree** to 1.5e-3 of the maximum, the residual TOPAS's own
  exponential truncation leaves (measured 1.26e-3 and 1.05e-3);
* **the comparison can see an error**: DIFA's sign flipped, or α and β swapped,
  on the rietx side each miss by more than 0.1 of the maximum.

And, from ``tests/data/tof/topas_stack/``: TOPAS's un-weighted two-exponential
peak stack (``push_peak`` … ``add_pop_1st_2nd_peak``) is the same pulse to
the same bar, while the stack with ``scale_top_peak 3`` is not — the reason
``io/projects/topas_tof.py`` reads the first and refuses the second.
"""

from __future__ import annotations

import gzip
import importlib.util
import math
import re
import sys
from pathlib import Path

import numpy as np
import pytest

KIT = Path(__file__).resolve().parent / "data" / "tof" / "topas_synthetic"
CASES = ("type1", "type3")

#: max |TOPAS − rietx| / max(TOPAS).  TOPAS truncates each convolution
#: exponential at 1e-3 of its height and renormalises, which leaves ~1e-3 at
#: the peaks; measured 1.26e-3 (type 1) and 1.05e-3 (type 3) on this grid.
TOLERANCE = 1.5e-3
#: what a planted error must exceed, a factor ~70 above the bar and ~3-8
#: below what the two plants measured (0.37-0.86)
PLANT_FLOOR = 0.1
#: how far a regenerated ``.inp`` number may sit from the vendored one,
#: relative.  ``from_tof`` writes the ``repr`` of values that pass through the
#: platform's libm, and libms differ in the last bit: Windows' sin(45°) is
#: 0.63 ulp from the true value and one ulp above macOS's and Linux's, so the
#: scale S·sin θ/0.01 came out as ``176.7766952966369`` against the vendored
#: ``176.77669529663686`` (nightly, windows-latest, 2026-12-02 and 12-03).
#: 1e-13 is ~600 ulp at these two scales, room for a short chain of such
#: steps, and ten orders under TOLERANCE, so any change TOPAS could see still
#: fails *(Chosen: WP-2333, 2026-12-03 — 1e-13 relative over byte identity
#: and over pinning one platform)*.
INP_REL_TOL = 1e-13
#: a number standing alone in ``.inp`` text: not the digit of a name such as
#: ``alpha0_b0`` (a sign stays text, so a flipped sign fails as text)
_NUMBER = re.compile(r"(?<![\w.])\d+(?:\.\d*)?(?:[eE][-+]?\d+)?(?![\w.])")


@pytest.fixture(scope="module")
def generator():
    """``generate.py``, imported without leaving bytecode in ``tests/data``."""
    spec = importlib.util.spec_from_file_location("topas_synthetic_generate",
                                                  KIT / "generate.py")
    module = importlib.util.module_from_spec(spec)
    old, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = old
    return module


def _topas(case: str) -> np.ndarray:
    with gzip.open(KIT / f"{case}_ycalc.txt.gz", "rt", encoding="ascii") as f:
        return np.loadtxt(f)


def _rietx(generator, structure, instrument) -> np.ndarray:
    from rietx.model.forward_tof import compile_tof_model
    from rietx.params.vector import ParameterTable
    from rietx.schemas.pattern import PatternData

    x = generator.grid()
    model = compile_tof_model(structure, instrument,
                              PatternData(intensity_basis="density", tof=x.tolist(), intensity=[1.0] * len(x)))
    table = ParameterTable(structure, instrument)
    return np.asarray(model.evaluate(table.decode(table.x0())), dtype=np.float64)


def _miss(topas: np.ndarray, y: np.ndarray) -> float:
    return float(np.max(np.abs(topas[:, 1] - y)) / np.max(topas[:, 1]))


def _inp_mismatch(written: bytes, vendored: bytes) -> list[tuple]:
    """What separates two ``.inp`` files: the lines whose text differs outside
    the numbers, else the (written, vendored) numbers further apart than
    INP_REL_TOL; ``[]`` when they agree."""
    a, b = written.decode("utf-8"), vendored.decode("utf-8")
    lines_a, lines_b = _NUMBER.sub("#", a).split("\n"), _NUMBER.sub("#", b).split("\n")
    if len(lines_a) != len(lines_b):
        return [("lines", len(lines_a), len(lines_b))]
    text = [(x, y) for x, y in zip(lines_a, lines_b) if x != y]
    if text:
        return text
    # strict: a literal "#" (TOPAS's preprocessor marker) reads as a number's
    # placeholder, so equal text alone does not prove equal number counts
    return [(x, y) for x, y in zip(_NUMBER.findall(a), _NUMBER.findall(b), strict=True)
            if not math.isclose(float(x), float(y), rel_tol=INP_REL_TOL)]


@pytest.mark.parametrize("case", CASES)
def test_the_vendored_input_is_what_this_tree_writes(case, generator, tmp_path):
    generator.main(tmp_path)
    assert _inp_mismatch((tmp_path / f"{case}.inp").read_bytes(),
                         (KIT / f"{case}.inp").read_bytes()) == []


def test_a_platform_libm_is_not_a_changed_writer(generator, tmp_path, monkeypatch):
    """Windows' sin(45°), one ulp above macOS's and Linux's, planted on any
    platform: the writer then writes the scale windows-latest wrote, and the
    input still agrees.  A scale moved by 1e-12 relative, an order above the
    bar, does not."""
    from rietx.io.projects import topas_tof

    windows_sin_45 = 0.7071067811865476

    class _WindowsSin:
        def __getattr__(self, name):
            return getattr(math, name)

        @staticmethod
        def sin(x):
            return windows_sin_45 if x == math.radians(45.0) else math.sin(x)

    monkeypatch.setattr(topas_tof, "math", _WindowsSin())
    generator.main(tmp_path)
    written = (tmp_path / "type1.inp").read_bytes()
    vendored = (KIT / "type1.inp").read_bytes()
    assert b"scale ! 176.7766952966369\n" in written
    assert b"scale ! 84.8528137423857\n" in written
    assert _inp_mismatch(written, vendored) == []

    moved = repr(176.77669529663686 * (1 + 1e-12))
    assert _inp_mismatch(vendored.replace(b"176.77669529663686", moved.encode("ascii")),
                         vendored) == [(moved, "176.77669529663686")]


@pytest.mark.parametrize("case", CASES)
def test_rietx_reproduces_the_topas_ycalc(case, generator):
    topas = _topas(case)
    np.testing.assert_allclose(topas[:, 0], generator.grid(), rtol=0, atol=1e-9)
    structure, instrument = generator.models(case)
    assert _miss(topas, _rietx(generator, structure, instrument)) <= TOLERANCE


@pytest.mark.parametrize("case", CASES)
def test_a_planted_difa_sign_or_rate_swap_is_seen(case, generator):
    topas = _topas(case)
    structure, instrument = generator.models(case)
    flipped = instrument.model_copy(deep=True)
    flipped.source.difa.value = -flipped.source.difa.value
    assert _miss(topas, _rietx(generator, structure, flipped)) > PLANT_FLOOR

    swapped = instrument.model_copy(deep=True)
    p = swapped.source.profile_tof
    (p.alpha0.value, p.alpha1.value, p.beta0.value, p.beta1.value) = (
        p.beta0.value, p.beta1.value, p.alpha0.value, p.alpha1.value)
    assert _miss(topas, _rietx(generator, structure, swapped)) > PLANT_FLOOR


@pytest.mark.parametrize("case", CASES)
def test_a_lines_drawn_top_is_the_whole_grids_from_a_fifth_of_it(case, generator):
    """#2583: a bank's report places each line at the highest of 201 points
    across its drawn profile.  Evaluating all of them cost three to four
    evaluations of the pattern.  The top is the same float from 40, for the
    lines past the ends of the data too, which a residual at an end can be
    nearest to."""
    from rietx.model.forward_tof import compile_tof_model
    from rietx.params.vector import ParameterTable
    from rietx.report.layer0 import _drawn_lines
    from rietx.schemas.pattern import PatternData

    structure, instrument = generator.models(case)
    x = generator.grid()
    x = x[(x > np.quantile(x, 0.3)) & (x < np.quantile(x, 0.6))]
    model = compile_tof_model(structure, instrument, PatternData(
        intensity_basis="density", tof=x.tolist(), intensity=[1.0] * len(x)))
    table = ParameterTable(structure, instrument)
    values = table.decode(table.x0())

    want = []
    for ip in range(len(model.phases)):
        (pos, *shape, _i), = model.phase_peaks(ip, values)
        shape = [np.asarray(v) * np.ones_like(pos) for v in shape]
        dt = model.peak_fwhm(*shape)[:, None] * np.linspace(-1.0, 1.0, 201)
        omega = model.profile_at(dt, *(v[:, None] for v in shape))
        want.append(pos + dt[np.arange(len(pos)), np.argmax(omega, axis=1)])
    want = np.concatenate(want)

    points = 0
    whole = model.profile_at

    def counted(dt, *shape):
        nonlocal points
        points += dt.size
        return whole(dt, *shape)

    model.profile_at = counted
    _pos, apex, _fwhm = _drawn_lines(model, values)
    np.testing.assert_array_equal(apex, want)
    assert points <= 0.2 * 201 * len(want)
    assert np.any((want < x[0]) | (want > x[-1]))


# ------------------------------------------------- the peak stack (topas_stack/)

STACK = KIT.parent / "topas_stack"


def _stack_rates(inp: str) -> tuple[float, float, float]:
    """(α, β, σ) as the ``.inp`` states them: ``exp_conv_const c`` is a rate
    −ln(0.001)/c, late for c > 0 (measured), and ``pv_fwhm`` a Gaussian FWHM."""
    import math
    import re

    text = (STACK / inp).read_text(encoding="ascii")
    rates = {}
    for c in map(float, re.findall(r"exp_conv_const\s+(-?[\d.]+)", text)):
        rates["late" if c > 0 else "early"] = math.log(1000.0) / abs(c)
    fwhm = float(re.search(r"pv_fwhm\s+([\d.]+)", text)[1])
    return rates["early"], rates["late"], fwhm / math.sqrt(8.0 * math.log(2.0))


def _stack_topas(name: str) -> np.ndarray:
    with gzip.open(STACK / f"{name}.txt.gz", "rt", encoding="ascii") as f:
        return np.loadtxt(f)


def test_the_unweighted_peak_stack_is_rietxs_back_to_back_pulse():
    """TOPAS's ``push_peak`` stack of one rise and one decay is the pulse rietx
    computes, to the fixture's bar; it is not the equal-weight sum."""
    from rietx.model.profiles.tof import back_to_back_gaussian

    alpha, beta, sigma = _stack_rates("stack_P.inp")
    assert (alpha, beta, sigma) == pytest.approx((0.2, 0.03, 10.0), rel=1e-12)
    topas = _stack_topas("stack_P_stack")
    dt = topas[:, 0] - 20000.0
    model = 1000.0 * np.asarray(back_to_back_gaussian(dt, alpha, beta, sigma))
    assert _miss(topas, model) <= TOLERANCE
    # the reading the old refusal assumed, two unit-area pulses summed, is far off
    from rietx.model.profiles.tof import back_to_back_gaussian as h
    rise = h(dt, alpha, 1e6, sigma)      # β → ∞: the rise member alone
    decay = h(dt, 1e6, beta, sigma)      # α → ∞: the decay member alone
    assert _miss(topas, 1000.0 * (np.asarray(rise) + np.asarray(decay))) > PLANT_FLOOR


def test_a_weighted_peak_stack_is_not_the_pulse():
    """The positive arm: ``scale_top_peak 3`` on one member is a different kind
    — TOPAS's peak misses the pulse by far more than the bar."""
    from rietx.model.profiles.tof import back_to_back_gaussian

    alpha, beta, sigma = _stack_rates("stack_PW.inp")
    topas = _stack_topas("stack_PW_stack_w3")
    model = 1000.0 * np.asarray(back_to_back_gaussian(
        topas[:, 0] - 20000.0, alpha, beta, sigma))
    assert _miss(topas, model) > PLANT_FLOOR
