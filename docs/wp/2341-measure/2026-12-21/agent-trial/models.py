"""Starting models for the exercise. Import from here; do not change the values."""
import rietx as rx

LIMITS = (2.0, 24.0)


def start():
    structure = rx.Structure.from_cif("phase.cif")
    instrument = rx.Instrument.debye_scherrer(wavelength=0.4139090)
    instrument.profile.w.value = 2e-5
    instrument.profile.x.value = 2e-3
    instrument.background = rx.BackgroundChebyshev.with_terms(6)
    return rx.read_pattern("pattern.fxye"), structure, instrument


def impurity():
    def at(v):
        return rx.Parameter(value=v)
    return rx.Phase(
        name="CaF2", space_group="F m -3 m", cell=rx.Cell.cubic(5.4631),
        scale=rx.Parameter(value=1e-6),
        atoms=[rx.Atom(label="Ca1", species="Ca", x=at(0), y=at(0), z=at(0), biso=at(0.6)),
               rx.Atom(label="F1", species="F", x=at(.25), y=at(.25), z=at(.25), biso=at(0.8))])
