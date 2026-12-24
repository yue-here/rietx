"""WP-2306: crystallite size against the IUCr ceria size-strain round robin.

Balzar et al. (2004), *J. Appl. Cryst.* **37**, 911-924, measured one
nanocrystalline ceria (S1) and one annealed ceria (S2, the instrumental
standard) on seven instruments.  Each row here fits S2 for the instrument
profile, holds that profile, and reads the size of S1.

**The quantity** is the paper's D_V, the volume-weighted domain size from the
integral breadth of the size Voigt (eqs 9, 16 and 18), with no shape constant.
It is not what ``RefinementResult.microstructure`` prints: that reads the
Gaussian and the Lorentzian term alone, as 0.9·λ/FWHM.  :func:`volume_size`
combines the two refined columns, with the esd through their covariance.

**The protocol** is the paper's § 3.3 as WP-2306 § Declared before the first
fit writes it, term by term.  It was committed before any of these patterns
was fitted, and nothing in it was changed on a result.

**The data** state no licence, so the repository holds none of them.
``python -m tests.local_data balzar/ceria-round-robin`` fetches them, and
every row skips without them.

Dispersion is **on** for the X-ray sets.  The plans declare the shipped
``intermediate_ftol`` and ask for the closing stage (``closing_window_tol``),
because a size is read off the peak tails the closing windows recover.
"""

from __future__ import annotations

import math
import tempfile
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import pytest
from scipy.special import erfcx

import rietx as rx
from rietx.schemas.instrument import Dispersion, EmissionLine, RoughnessSuortti
from rietx.strategy.staged import (
    CLOSING_WINDOW_TOL,
    INTERMEDIATE_FTOL,
    RefinementPlan,
    Stage,
)

from . import local_data

pytestmark = pytest.mark.slow

DATASET = "balzar/ceria-round-robin"
OUTPUT = Path(__file__).parent / "output"


@dataclass(frozen=True)
class Setup:
    """One instrument of the round robin, and what the paper found with it."""

    sharp: tuple[str, ...]
    broad: tuple[str, ...]
    wavelengths: tuple[float, ...]
    #: Kalpha2/Kalpha1, the page's
    ratio: float | None
    #: the page's P in 1 + P·cos²2θ; ``None`` for neutrons
    p: float | None
    flat_plate: bool
    #: refine the axial ratio on S2 (the paper used the FCJ profile)
    axial: bool
    background: int
    fwhm: float
    sharp_limits: tuple[float, float] | None
    broad_limits: tuple[float, float] | None
    #: Table 4: D_R and its esd, then D_R at e = 0 and its esd, in Å
    d_r: tuple[float, float]
    d_r_strain_free: tuple[float, float]


SETUPS: dict[str, Setup] = {
    "birmingham": Setup(
        ("langfsh1.xy", "langfsh2.xy", "langfsh3.xy"),
        ("langfbr1.xy", "langfbr2.xy", "langfbr3.xy"),
        (1.5406, 1.5444), 0.016, 0.8, True, False, 3, 0.08, None, None,
        (227, 3), (227, 3)),
    "le_mans": Setup(
        ("lebailsh.xy",), ("lebailbr.xy",),
        (1.5406, 1.5444), 0.48, 0.8, True, False, 3, 0.1, None, None,
        (235, 2), (224, 1)),
    "esrf": Setup(
        ("massonsh.xy",), ("massonbr.xy",),
        (0.39982,), None, 0.0, False, True, 5, 0.01, None, None,
        (223, 1), (219, 1)),
    "nsls": Setup(
        ("stephsh.xy",), ("stephbr.xy",),
        (0.6998,), None, 0.0, True, True, 3, 0.01, None, (8.0, 80.0),
        (236, 2), (224, 1)),
    "ill": Setup(
        ("hewsh.xy",), ("hewbr.xy",),
        (1.91,), None, None, False, True, 3, 0.4, None, None,
        (221, 3), (220, 2)),
    "nist": Setup(
        ("tobysh.gs",), ("tobybr.gs",),
        (1.5905,), None, None, False, True, 3, 0.35, (20.0, 160.0), (20.0, 160.0),
        (231, 6), (216, 4)),
}

#: the paper's eq. 20: the participants' D_V, every method, over the results
#: without significant strain
SPREAD = (226.0, 9.0)


def ceria() -> rx.Structure:
    """CeO2, Fm-3m, as the data page gives it; both sites are special."""
    def fixed(v: float) -> rx.Parameter:
        return rx.Parameter(value=v)

    return rx.Structure(phases=[rx.Phase(
        name="CeO2", space_group="F m -3 m", cell=rx.Cell.cubic(5.411),
        atoms=[
            rx.Atom(label="Ce", species="Ce", x=fixed(0.0), y=fixed(0.0), z=fixed(0.0),
                    biso=rx.Parameter(value=0.3)),
            rx.Atom(label="O", species="O", x=fixed(0.25), y=fixed(0.25), z=fixed(0.25),
                    biso=rx.Parameter(value=0.5)),
        ])])


def starting_instrument(setup: Setup, background: int) -> rx.Instrument:
    lam = setup.wavelengths[0]
    if setup.p is None:
        ins = rx.Instrument.constant_wavelength_neutron(lam, fwhm_deg=setup.fwhm)
    else:
        if setup.flat_plate:
            ins = rx.Instrument.bragg_brentano(radiation="CuKa1")
        else:
            ins = rx.Instrument.debye_scherrer(wavelength=lam)
        lines = [EmissionLine(wavelength=rx.Parameter(value=lam, vary=False))]
        if setup.ratio is not None:
            lines.append(EmissionLine(
                wavelength=rx.Parameter(value=setup.wavelengths[1], vary=False),
                weight=rx.Parameter(value=setup.ratio, vary=False)))
        ins.source.lines = lines
        ins.source.polarization.value = 1.0 / (1.0 + setup.p)
        ins.source.dispersion = Dispersion()
        ins.profile.w.value = setup.fwhm ** 2
    dress(ins, setup, background)
    return ins


def dress(ins: rx.Instrument, setup: Setup, background: int) -> None:
    """What belongs to one mounting: its background, its roughness."""
    ins.background = rx.BackgroundChebyshev.with_terms(background)
    if setup.flat_plate:
        ins.geometry.surface_roughness = RoughnessSuortti()


def _plan(stages: list[Stage]) -> RefinementPlan:
    return RefinementPlan(
        stages=stages, intermediate_ftol=INTERMEDIATE_FTOL,
        closing_window_tol=CLOSING_WINDOW_TOL, shift_over_esd_tol=None)


def _mount_stages(setup: Setup) -> list[Stage]:
    if not setup.flat_plate:
        return []
    return [Stage("transparency", ["instrument.geometry.sample_transparency"]),
            Stage("roughness", ["instrument.geometry.surface_roughness.*"], seed=0.3)]


def _position(setup: Setup) -> list[str]:
    return ["instrument.zero_shift"] + (
        ["instrument.geometry.sample_displacement"] if setup.flat_plate else [])


def sharp_plan(setup: Setup) -> RefinementPlan:
    widths = [f"instrument.profile.{c}" for c in "uvxy"]
    return _plan([
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        Stage("position", _position(setup)),
        Stage("cell", ["phases.*.cell.*"]),
        Stage("profile_w", ["instrument.profile.w"]),
        Stage("profile", widths),
        *([Stage("axial", ["instrument.geometry.axial_sl"], tie_axial_ratios="auto")]
          if setup.axial else []),
        Stage("biso", ["phases.*.atoms.*.biso"]),
        *_mount_stages(setup),
    ])


ARMS = {
    "size": ["gauss_size", "lor_size"],
    "size_strain": ["gauss_size", "lor_size", "gauss_strain", "lor_strain"],
    "lorentz_size_only": ["lor_size", "gauss_strain", "lor_strain"],
}


def broad_plan(setup: Setup, arm: str) -> RefinementPlan:
    return _plan([
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        Stage("position", _position(setup)),
        Stage("cell", ["phases.*.cell.*"]),
        Stage("widths", [f"phases.*.{t}" for t in ARMS[arm]]),
        Stage("biso", ["phases.*.atoms.*.biso"]),
        *_mount_stages(setup),
    ])


def volume_size(gauss_size: float, lor_size: float, wavelength: float) -> float:
    """D_V (Å) from the two size columns, by the paper's eqs 9, 16 and 18.

    Langford (1978, *J. Appl. Cryst.* 11, 10): the integral breadth of a Voigt
    is β_G·exp(−k²)/erfc(k) with k = β_L/(√π·β_G).  ``erfcx`` is
    exp(k²)·erfc(k), which does not underflow as β_G goes to zero.
    """
    beta_l = 0.5 * math.pi * lor_size
    beta_g = 0.5 * math.sqrt(math.pi / math.log(2.0) * gauss_size)
    if beta_g == 0.0:
        beta = beta_l
    else:
        beta = beta_g / float(erfcx(beta_l / (math.sqrt(math.pi) * beta_g)))
    return math.degrees(1.0) * wavelength / beta


@dataclass(frozen=True)
class Reading:
    """One S1 fit, read as the paper reads it."""

    d_v: float
    esd: float
    #: β_G/β_L of the size profile (Table 4)
    ratio: float
    rho: float
    result: rx.RefinementResult
    fitted: object
    fitted_phase: rx.Phase


def _refine(paths: list[Path], structure, instrument, plan, limits):
    data = [rx.read_pattern(p) for p in paths]
    if len(data) == 1:
        ref = rx.Refinement(structure, instrument)
        return ref, ref.fit(data[0], plan=plan, two_theta_limits=limits)
    # one goniometer, three ranges at three counting times: everything is
    # shared but the scale and the background
    joint = rx.JointRefinement(
        structure, [instrument.model_copy(deep=True) for _ in data],
        declare=rx.Declaration(shared=[
            "instrument.zero_shift", "instrument.profile.*", "instrument.geometry.*"]))
    # the solve's own correlation matrix: a joint result lists its five worst
    # pairs only, and the size pair is not among them
    solved, build = [], joint._build_result
    joint._build_result = lambda models, outcome, *a, **k: (
        solved.append(outcome) or build(models, outcome, *a, **k))
    result = joint.fit(data, plan=plan)
    joint.solved_correlation = solved[-1].correlation
    return joint, result


def _fitted_instrument(ref) -> rx.Instrument:
    return (ref.fitted_instruments[0] if isinstance(ref, rx.JointRefinement)
            else ref.fitted_instrument)


def fit_sharp(where: Path, name: str, extra_background: int = 0):
    setup = SETUPS[name]
    ins = starting_instrument(setup, setup.background + extra_background)
    return _refine([where / f for f in setup.sharp], ceria(), ins,
                   sharp_plan(setup), setup.sharp_limits)


def fit_broad(where: Path, name: str, calibrated: rx.Instrument, arm: str,
              extra_background: int = 0) -> Reading:
    setup = SETUPS[name]
    with tempfile.TemporaryDirectory() as tmp:
        saved = Path(tmp) / "instrument.json"
        rx.save_instrument_profile(calibrated, saved)
        ins = rx.load_instrument_profile(saved)
    dress(ins, setup, setup.background + extra_background)
    # the paper refines the zero again on S1; every other term stays held
    ins.zero_shift.vary = None
    ref, result = _refine([where / f for f in setup.broad], ceria(), ins,
                          broad_plan(setup, arm), setup.broad_limits)
    return read_size(ref, result, setup.wavelengths[0])


def _correlation(ref, result) -> float:
    """ρ between the two size columns, off the answer stage's covariance."""
    if isinstance(ref, rx.JointRefinement):
        free, corr = ref.mtable.free_paths, ref.solved_correlation
    else:
        kept = ref._answer_covariance
        assert kept is not None and kept[0] is result, "no covariance kept for this result"
        free, corr = kept[1].free_paths, kept[4]
    return float(corr[free.index("phases.0.gauss_size"), free.index("phases.0.lor_size")])


def read_size(ref, result, wavelength: float) -> Reading:
    """D_V and its esd, J·Cov·Jᵀ over the two size columns.

    The two are strongly anticorrelated (ρ near −0.8), so an esd without the
    cross term would be wrong by a factor.
    """
    phase = (ref.fitted_structures[0] if isinstance(ref, rx.JointRefinement)
             else ref.fitted_structure).phases[0]
    values = (phase.gauss_size.value, phase.lor_size.value)
    d = volume_size(*values, wavelength)
    esds, partials = [], []
    for i, name in enumerate(("gauss_size", "lor_size")):
        row = next((p for p in result.parameters if p.path == f"phases.0.{name}"), None)
        esds.append(0.0 if row is None or row.stderr is None else row.stderr)
        # a central difference on a smooth closed form
        step = 1e-4 * values[i]
        hi, lo = list(values), list(values)
        hi[i] += step
        lo[i] -= step
        partials.append(0.0 if not step else (
            volume_size(*hi, wavelength) - volume_size(*lo, wavelength)) / (2.0 * step))
    a, b = (p * s for p, s in zip(partials, esds, strict=True))
    rho = _correlation(ref, result) if a and b else 0.0
    ratio = (math.sqrt(values[0] / (math.pi * math.log(2.0))) / values[1]
             if values[1] else math.inf)
    return Reading(d, math.sqrt(a * a + b * b + 2.0 * rho * a * b), ratio, rho,
                   result, ref, phase)


# ----------------------------------------------------------------------
# the rows


@lru_cache(maxsize=None)
def _calibrated(name: str) -> rx.Instrument:
    where = local_data.dataset(DATASET)
    assert where is not None
    ref, result = fit_sharp(where, name)
    assert result.status == "converged"
    _draw(name, "sharp", ref, result)
    return _fitted_instrument(ref)


@lru_cache(maxsize=None)
def _reading(name: str, arm: str) -> Reading:
    where = local_data.dataset(DATASET)
    if where is None:
        pytest.skip(f"the round robin is not fetched: python -m tests.local_data {DATASET}")
    reading = fit_broad(where, name, _calibrated(name), arm)
    assert reading.result.status == "converged"
    _draw(name, arm, reading.fitted, reading.result)
    print(f"{name} {arm}: D_V {reading.d_v:.1f} esd {reading.esd:.1f} A, "
          f"G/L {reading.ratio:.2f}")
    return reading


def _draw(name: str, arm: str, ref, result) -> None:
    import matplotlib.pyplot as plt

    from rietx.viz.plots import plot_result

    OUTPUT.mkdir(exist_ok=True)
    parts = ([result.for_pattern(i) for i in range(ref.n_patterns)]
             if isinstance(ref, rx.JointRefinement) else [result])
    for i, part in enumerate(parts):
        plot_result(part, path=str(OUTPUT / f"ceria_{name}_{arm}_{i}.png"))
    plt.close("all")


#: one instrument, one worker: the three rows share its calibration
INSTRUMENTS = [pytest.param(n, marks=pytest.mark.xdist_group(f"ceria-{n}")) for n in SETUPS]


@pytest.mark.parametrize("name", INSTRUMENTS)
def test_the_ceria_size_lies_in_the_participants_spread(name):
    """Strain at zero, the quantity the paper's eq. 20 averages."""
    reading = _reading(name, "size")
    mean, spread = SPREAD
    assert abs(reading.d_v - mean) < spread
    # both parts of the size Voigt are there: neither term sits on its floor
    assert 0.0 < reading.ratio < math.inf
    assert 0.0 < reading.esd < math.inf


@pytest.mark.parametrize("name", INSTRUMENTS)
def test_the_ceria_size_against_the_papers_own_refinement(name):
    """Table 4, both columns, instrument by instrument (GSAS, § 3.3's protocol).

    The bar is each column's own span over the instruments, 11 Å with the
    strain at zero and 15 Å with it refined, because the paper calls that
    scatter significantly larger than the esds it prints.
    """
    setup = SETUPS[name]
    free = [s.d_r[0] for s in SETUPS.values()]
    held = [s.d_r_strain_free[0] for s in SETUPS.values()]
    assert abs(_reading(name, "size").d_v - setup.d_r_strain_free[0]) < max(held) - min(held)
    assert abs(_reading(name, "size_strain").d_v - setup.d_r[0]) < max(free) - min(free)


@pytest.mark.parametrize("name", INSTRUMENTS)
def test_a_lorentzian_only_size_reads_the_ceria_too_large(name):
    """The paper's warning, and the proof that the spread row can fail.

    With ``gauss_size`` left out, the Gaussian part of the size broadening
    goes into the strain terms, and the size comes out too large (the paper's
    226 → 390 Å).  Only the direction is asserted.
    """
    reading = _reading(name, "lorentz_size_only")
    assert reading.d_v > _reading(name, "size_strain").d_v
    assert reading.d_v > sum(SPREAD)
    assert reading.fitted_phase.gauss_strain.value > 0.0
