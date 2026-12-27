"""A calculated Cu Kα scan of ZnO mixed with SRM 660c LaB6, for `cell_without_structure.py`.

No scan rietx carries has a certified standard mixed into a sample on a flat plate.
This one is calculated with a zero shift and a specimen displacement together, as a
real plate has, with Poisson noise from a fixed seed.
"""

import numpy as np

import rietx as rx

TRUE_A, TRUE_C = 3.2500, 5.2070  # Å
TRUE_ZERO, TRUE_DISPLACEMENT = 0.02, -0.08  # deg 2θ, mm


def mixture_scan():
    p = rx.Parameter
    zno = rx.Phase(
        name="ZnO", space_group="P 63 m c",
        cell=rx.Cell(a=p(value=TRUE_A), b=p(value=TRUE_A), c=p(value=TRUE_C),
                     alpha=p(value=90), beta=p(value=90), gamma=p(value=120)),
        atoms=[rx.Atom(label=label, species=label, x=p(value=1 / 3), y=p(value=2 / 3), z=p(value=z),
                       biso=p(value=0.55)) for label, z in (("Zn", 0.0), ("O", 0.3826))],
        scale=p(value=0.004))
    structure = rx.Structure.from_standard("SRM 660c")
    structure.phases[0].scale.value = 0.002
    structure.phases.append(zno)
    instrument = rx.Instrument.bragg_brentano(radiation="CuKa", monochromator_two_theta=26.6)
    for name, value in {"u": 0.002, "v": -0.002, "w": 0.003, "x": 0.015, "y": 0.02}.items():
        getattr(instrument.profile, name).value = value
    instrument.zero_shift.value = TRUE_ZERO
    instrument.geometry.sample_displacement.value = TRUE_DISPLACEMENT
    instrument.background = rx.BackgroundChebyshev.with_terms(1)
    instrument.background.coefficients[0].value = 150.0
    two_theta = np.arange(15, 130, 0.015)
    counts = rx.Refinement(structure, instrument).predict(two_theta)
    noisy = np.random.default_rng(0).poisson(counts).astype(float)
    return rx.PatternData(two_theta=two_theta, intensity=noisy)
