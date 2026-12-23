"""The certified standards of ``Structure.from_standard`` (WP-2358 R4)."""

import math

import numpy as np
import pytest

import rietx as rx
from rietx.crystallography.standards import (
    NIST_SIZE_K,
    lorentzian_size,
    standards,
    with_own_width,
)
from rietx.crystallography.symmetry import expand_positions, get_spacegroup
from rietx.params.vector import ParameterTable

SYNCHROTRON = 0.4124
CU = 1.5405929


def _phase(name, wavelength=SYNCHROTRON, **kw):
    ref = rx.Refinement(rx.Structure.from_standard(name, **kw),
                        rx.Instrument.debye_scherrer(wavelength))
    return ref.structure.phases[0]


@pytest.mark.parametrize("name", standards())
def test_every_standard_builds_with_its_certified_cell_fixed(name):
    entry = standards()[name]
    structure = rx.Structure.from_standard(name)
    cell = structure.phases[0].cell
    for axis, (value, uncertainty) in entry["cell"].items():
        assert getattr(cell, axis).value == value
        assert 0 < uncertainty < 1e-3
    assert all(getattr(cell, k).vary is False
               for k in ("a", "b", "c", "alpha", "beta", "gamma"))
    # the setting agrees with the cell, and no plan's glob can free it
    table = ParameterTable(structure, rx.Instrument.debye_scherrer(SYNCHROTRON))
    assert not table.set_vary(["phases.*.cell.*"], True)
    # the entry says where its numbers come from, and that the file may ship
    assert entry["certificate"].startswith("https://tsapps.nist.gov/")
    assert entry["temperature_c"] == 22.5


@pytest.mark.parametrize("name", standards())
def test_the_atoms_fill_the_cell_in_the_formulas_ratio(name):
    """A wrong coordinate, origin or setting gives another orbit size."""
    phase = rx.Structure.from_standard(name).phases[0]
    sg = get_spacegroup(phase.space_group)
    count = {atom.label: len(expand_positions(sg, np.array(
        [atom.x.value, atom.y.value, atom.z.value]))) for atom in phase.atoms}
    want = {"Si": {"Si": 8}, "LaB6": {"La": 1, "B": 6}, "ZnO": {"Zn": 2, "O": 2},
            "TiO2": {"Ti": 2, "O": 4}, "Cr2O3": {"Cr": 12, "O": 18},
            "CeO2": {"Ce": 4, "O": 8}, "Al2O3": {"Al": 12, "O": 18}}
    assert count == want[standards()[name]["formula"]]


def test_the_size_is_written_for_the_instruments_wavelength():
    lab, synchrotron = _phase("SRM 660c", CU), _phase("SRM 660c")
    want = math.degrees(NIST_SIZE_K * CU / 8000.0)
    assert lab.lor_size.value == pytest.approx(want, rel=1e-12)
    assert lab.lor_size.value / synchrotron.lor_size.value == pytest.approx(
        CU / SYNCHROTRON, rel=1e-12)
    assert lab.lor_size.vary is False and lab.lor_strain.vary is False
    assert lab.lor_strain.value == 0.0


def test_srm_640c_brings_the_widths_its_certificate_gives_in_degrees():
    phase = _phase("SRM 640c", CU)
    assert phase.lor_size.value == pytest.approx(0.0065, rel=1e-12)
    assert phase.lor_strain.value == 0.0086
    # the two numbers the certificate states agree at K = 1
    assert math.radians(0.0065) * 14000.0 / CU == pytest.approx(NIST_SIZE_K, abs=0.08)


def test_a_size_distribution_reads_as_the_lorentzian_of_the_same_breadth():
    """Against the powder profile of log-normal spheres, summed here."""
    d10, d50, d90 = 11.4, 31.9, 88.6
    sigma = math.log(d90 / d10) / (2 * 1.2815515655446004)
    x = np.linspace(-6, 6, 4001)
    w = np.exp(-x * x / 2)
    # a sphere's integral breadth is 1/(3D/4); the profiles add at their centre
    column = (0.75 * d50 * np.exp(sigma * x) * w).sum() / w.sum()
    assert lorentzian_size(d10, d50, d90) == pytest.approx(
        math.pi / 2 * column, rel=1e-6)
    assert _phase("SRM 674b TiO2").lor_strain.value == pytest.approx(
        math.degrees(4 * 0.00017))


def test_a_standard_that_states_no_width_leaves_it_to_the_plan():
    for phase in (_phase("SRM 676a"), _phase("SRM 640g"),
                  _phase("SRM 660c", own_width=False)):
        assert phase.lor_size.value == phase.lor_strain.value == 0.0
        assert phase.lor_size.vary is None and phase.lor_strain.vary is None


def test_the_callers_own_width_outranks_the_certificates():
    structure = rx.Structure.from_standard("SRM 660c")
    structure.phases[0].lor_size.vary = None
    ref = rx.Refinement(structure, rx.Instrument.debye_scherrer(SYNCHROTRON))
    assert ref.structure.phases[0].lor_size.value == 0.0


def test_an_edit_and_a_joint_fit_write_the_size_too():
    ins = rx.Instrument.debye_scherrer(SYNCHROTRON)
    want = _phase("SRM 660c").lor_size.value
    ref = rx.Refinement(rx.Structure.from_standard("SRM 676a"), ins)
    ref.edit(structure=rx.Structure.from_standard("SRM 660c"))
    assert ref.structure.phases[0].lor_size.value == want
    joint = rx.JointRefinement(rx.Structure.from_standard("SRM 660c"), [ins, ins])
    assert joint.mtable.structures[0].phases[0].lor_size.value == want
    # the caller's own structure is not written to
    mine = rx.Structure.from_standard("SRM 660c")
    assert with_own_width(mine, ins.source) is not mine
    assert mine.phases[0].lor_size.value == 0.0


@pytest.mark.parametrize("name, says", [
    ("SRM640c", "did you mean 'SRM 640c'"),
    ("SRM 674b", "4 powders.*'SRM 674b CeO2'"),
    ("SRM 660b", "certificate has not been read"),
    ("LaB6", "unknown standard 'LaB6'"),
])
def test_an_unknown_standard_is_refused_with_what_to_write(name, says):
    with pytest.raises(ValueError, match=says):
        rx.Structure.from_standard(name)


def test_capabilities_lists_every_standard():
    rows = {s.name: s for s in rx.capabilities().standards}
    assert rows.keys() == standards().keys()
    assert rows["SRM 640c"].cell == {"a": (5.4311946, 0.0000092)}
