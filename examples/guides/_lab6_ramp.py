"""A synthetic LaB6 heating ramp, shared by the series guides.

Seven synchrotron capillary patterns of LaB6 from 300 K to 900 K, made from a
known model with Poisson noise, so a guide can say how far each fitted value
lies from the truth. The cell edge grows by 0.05 % per 100 K. The settings are
those of `examples/tutorials/05_sequential_fits.py`.

`tests/test_examples.py` runs every guide script but skips a file whose name
starts with an underscore, because this one has no page of its own.
"""

import tempfile
from pathlib import Path

import numpy as np

import rietx as rx

TEMPERATURES = [300, 400, 500, 600, 700, 800, 900]
A0, EXPANSION = 4.1566, 5e-4  # Å at 300 K, and the fractional growth per 100 K
TRUE_A = [A0 * (1 + EXPANSION * k) for k in range(len(TEMPERATURES))]

_CIF = (
    "data_LaB6\n_space_group_name_H-M_alt 'P m -3 m'\n"
    + "".join(f"_cell_length_{k} {A0}\n" for k in "abc")
    + "".join(f"_cell_angle_{k} 90\n" for k in ("alpha", "beta", "gamma"))
    + "loop_\n_atom_site_label\n_atom_site_type_symbol\n_atom_site_fract_x\n"
      "_atom_site_fract_y\n_atom_site_fract_z\n_atom_site_B_iso_or_equiv\n"
      "La1 La 0 0 0 0.4\nB1 B 0.1996 0.5 0.5 0.4\n")
_TWO_THETA = np.arange(3.0, 24.0, 0.005)


with tempfile.TemporaryDirectory() as _work:
    _path = Path(_work) / "LaB6.cif"
    _path.write_text(_CIF, encoding="utf-8")
    _LAB6 = rx.Structure.from_cif(_path)


def lab6():
    """The LaB6 structure at 300 K, read once from a short CIF."""
    return _LAB6.model_copy(deep=True)


def _true_instrument():
    instrument = rx.Instrument.debye_scherrer(wavelength=0.4139)
    instrument.zero_shift.value = 0.008
    instrument.profile.w.value = 2.5e-4
    instrument.background = rx.BackgroundChebyshev.with_terms(3)
    for coefficient, value in zip(instrument.background.coefficients, (40.0, -6.0, 1.5)):
        coefficient.value = value
    return instrument


def simulate(a, seed, oxide_scale=0.0):
    """One pattern of the true specimen at cell edge `a`, with Poisson noise."""
    structure = lab6()
    for edge in "abc":
        getattr(structure.phases[0].cell, edge).value = a
    structure.phases[0].scale.value = 5e-4
    if oxide_scale:
        structure.phases += oxide().phases
        structure.phases[1].scale.value = oxide_scale
    y = rx.Refinement(structure, _true_instrument()).predict(_TWO_THETA)
    counts = np.random.default_rng(seed).poisson(np.maximum(y, 1.0)).astype(float)
    return rx.PatternData(two_theta=_TWO_THETA, intensity=counts)


def ramp():
    """The seven patterns, in temperature order."""
    return [simulate(a, seed=11 + k) for k, a in enumerate(TRUE_A)]


def oxide():
    """A CeO2 structure, the second phase of :func:`ramp_with_oxide`."""
    p = rx.Parameter
    return rx.Structure(phases=[rx.Phase(
        name="CeO2", space_group="F m -3 m", cell=rx.Cell.cubic(5.4113),
        atoms=[rx.Atom(label="Ce1", species="Ce", x=p(value=0), y=p(value=0), z=p(value=0),
                       biso=p(value=0.4)),
               rx.Atom(label="O1", species="O", x=p(value=0.25), y=p(value=0.25),
                       z=p(value=0.25), biso=p(value=0.6))])])


def ramp_with_oxide():
    """The same ramp in air: CeO2 forms, and is there from 600 K up."""
    patterns = [simulate(a, seed=21 + k, oxide_scale=0.0 if k < 3 else 2e-5 * (k - 2))
                for k, a in enumerate(TRUE_A)]
    return patterns


def standard():
    """A LaB6 line-position standard on the same setup at 300 K, its
    certified cell edge `A0`, measured once before the series."""
    return simulate(A0, seed=7)


def starting_model():
    """What you would have before the first fit: the cell 0.1 % off, no zero
    shift, and W 50 % too large, so the peaks are about 20 % too wide.  The
    wavelength is fixed, because the patterns are made at exactly this one."""
    structure = lab6()
    for edge in "abc":
        getattr(structure.phases[0].cell, edge).value = A0 * 1.001
    instrument = rx.Instrument.debye_scherrer(wavelength=0.4139)
    instrument.source.lines[0].wavelength.vary = False
    instrument.profile.w.value = 2.5e-4 * 1.5
    instrument.background = rx.BackgroundChebyshev.with_terms(3)
    return structure, instrument
