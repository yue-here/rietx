"""The series milestone's real-ramp row for the ``series_sample_refine`` preset.

WP-2301.  ``docs/milestones/series.md`` § Acceptance, "A real ramp with a
known answer": on the CuCr2O4 ramp (``tests/data/seqrefine_cucr2o4/``, APS
11-BM, development data), every route the documentation recommends closes
the b and c axes between 111 and 135 K.  The paper puts the transition near
130 K (Suchomel et al. 2012, ``tests/data/README.md`` § WP-2003 series
family B).  The ramp is development data, so this row can fail a route and
cannot prove one.

The chain is the four frames from 98.9 to 134.0 K, started cold at 98.9 K.
Series rule 3 says a chain gives each pattern the value it gets alone; on
this tree the four frames read within 6e-7 Å of the same frames in the full
17-frame chain (``docs/wp/2301-batch/measure_preset_ramp.py``, which also
finds the closure between 111.4 and 122.7 K over the whole ramp).
"Closes" means |b - c| under 1e-4 Å, WP-2081's reading.

Dispersion is the package default, declared here rather than inherited: the
instrument comes from the tutorial's own ``.prm``.
"""
from __future__ import annotations

from pathlib import Path

import pytest

import rietx as rx
from rietx.schemas.instrument import BackgroundChebyshev

pytestmark = pytest.mark.slow

DATA = Path(__file__).parent / "data" / "seqrefine_cucr2o4"
FRAMES = ("OH_19", "OH_22", "OH_24", "OH_26")  # 98.9, 111.4, 122.7, 134.0 K
TEMPERATURES = (98.89, 111.43, 122.73, 134.02)


def _models():
    """WP-2081's models: CuCr2O4 in F d d d and the CuO minor phase."""
    main = rx.Structure.from_cif(DATA / "CuCr2O4.cif")
    minor = rx.Structure.from_cif(DATA / "CuO.cif")
    structure = main.model_copy(deep=True)
    structure.phases = list(main.phases) + list(minor.phases)
    structure.phases[0].name, structure.phases[1].name = "CuCr2O4", "CuO"
    for phase in structure.phases:
        for atom in phase.atoms:
            if atom.biso.value <= 0.0:  # the README's reset of O's stated Biso
                atom.biso.value = 0.3
    structure.phases[0].scale.value = 1.0
    structure.phases[1].scale.value = 0.05
    instrument = rx.read_gsas_prm(DATA / "OH_00.prm")
    instrument.geometry.kind = "debye_scherrer"    # 11-BM's; a .prm states none
    instrument.source.dispersion = rx.Dispersion()
    instrument.background = BackgroundChebyshev.with_terms(8)
    return structure, instrument


def test_the_preset_closes_the_transition_where_the_paper_puts_it():
    structure, instrument = _models()
    calibrated = instrument.model_copy(deep=True)
    patterns = [rx.read_pattern(DATA / f"{frame}.fxye") for frame in FRAMES]
    runner = rx.SequentialRefinement(structure, instrument)
    series = runner.fit(patterns, x=list(TEMPERATURES), x_label="T (K)",
                        plan="series_sample_refine")

    assert all(e.status == "converged" for e in series.entries)
    for ins in runner.fitted_instruments.values():
        assert ins.zero_shift.value == calibrated.zero_shift.value
        assert ins.profile.model_dump() == calibrated.profile.model_dump()
    split = [abs(s.phases[0].cell.b.value - s.phases[0].cell.c.value)
             for s in runner.fitted_structures.values()]
    closed = [gap < 1e-4 for gap in split]
    # open at 98.9 and 111.4 K, closed from 122.7 K: between 111 and 135 K
    assert closed == [False, False, True, True], split

    out = Path(__file__).parent / "output"
    out.mkdir(exist_ok=True)
    from rietx.viz.plots import plot_result
    for k in (1, 2):
        plot_result(runner.results_[k],
                    path=str(out / f"series_preset_cucr2o4_{FRAMES[k]}.png"))
        plot_result(runner.results_[k],
                    path=str(out / f"series_preset_cucr2o4_{FRAMES[k]}_zoom.png"),
                    two_theta_limits=(9.5, 11.5))
