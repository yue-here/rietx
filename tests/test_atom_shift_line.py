"""The structure summary's atom shifts from the starting coordinates (WP-2004).

An undeclared texture moves the atoms and leaves the final report silent: on
COD 7714351 an oxygen went 1.47 Å and nothing printed said so.  The line is a
number with its esd and no judgement.  Every pattern here is synthetic.
"""

from __future__ import annotations

import re

import numpy as np
import pytest

import rietx as rx
from rietx.model.forward import compile_model
from rietx.model.geometry import atom_shifts
from rietx.params.vector import ParameterTable
from rietx.schemas.common import Parameter
from rietx.schemas.instrument import BackgroundChebyshev

HEAD = "largest atom shifts from the starting coordinates: "
CELL = (5.1, 6.3, 7.4, 82.0, 97.0, 108.0)
O_TRUE = (0.21, 0.37, 0.44)
PLAN = rx.RefinementPlan(stages=[
    rx.Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
    rx.Stage("coordinates", ["phases.*.atoms.O.dof.*"])])


def _structure(o=O_TRUE) -> rx.Structure:
    cell = rx.Cell(**{k: Parameter(value=v) for k, v in zip(
        ("a", "b", "c", "alpha", "beta", "gamma"), CELL, strict=True)})
    atoms = [rx.Atom(label=label, species=sp, biso=Parameter(value=0.5),
                     **{c: Parameter(value=v) for c, v in zip("xyz", xyz, strict=True)})
             for label, sp, xyz in (("Ti", "Ti", (0.0, 0.0, 0.0)), ("O", "O", o))]
    return rx.Structure(phases=[rx.Phase(name="p", space_group="P -1", cell=cell,
                                         atoms=atoms, scale=Parameter(value=2e-3))])


def _instrument() -> rx.Instrument:
    ins = rx.Instrument.debye_scherrer(wavelength=0.7)
    ins.profile.w.value = 4e-3
    ins.background = BackgroundChebyshev(
        coefficients=[Parameter(value=v) for v in (60.0, -4.0, 1.0)])
    return ins


@pytest.fixture(scope="module")
def data() -> rx.PatternData:
    tt = np.arange(5.0, 30.0, 0.02)
    blank = rx.PatternData(two_theta=tt.tolist(), intensity=np.zeros_like(tt).tolist())
    structure, ins = _structure(), _instrument()
    table = ParameterTable(structure, ins)
    model = compile_model(structure, ins, blank, mode="rietveld")
    y = model.evaluate(table.decode(table.x0()))
    y = np.random.default_rng(5).poisson(np.maximum(y, 1.0)).astype(float)
    return rx.PatternData(two_theta=model.tt.tolist(), intensity=y.tolist())


def _fit(data, start) -> rx.Refinement:
    ref = rx.Refinement(_structure(start), _instrument(), history=False)
    ref.fit(data, plan=PLAN)
    return ref


def _line(ref) -> str | None:
    found = [line.strip() for line in ref.summary(deliverable="structure").splitlines()
             if HEAD in line]
    assert len(found) <= 1
    return found[0].removeprefix(HEAD) if found else None


def _angstrom(ref, start) -> tuple[float, float]:
    """The shift and its esd by the Cartesian frame, not the metric."""
    atom = ref.fitted_structure.phases[0].atoms[1]
    a, b, c, al, be, ga = (*CELL[:3], *np.radians(CELL[3:]))
    cx, cy = c * np.cos(be), c * (np.cos(al) - np.cos(be) * np.cos(ga)) / np.sin(ga)
    frame = np.array([[a, b * np.cos(ga), cx], [0.0, b * np.sin(ga), cy],
                      [0.0, 0.0, np.sqrt(c * c - cx * cx - cy * cy)]])
    delta = frame @ (np.array([atom.x.value, atom.y.value, atom.z.value]) - start)
    _r, table, theta, stderr, corr, _d = ref._answer_covariance
    cov = table.physical_covariance(theta, stderr, corr,
                                    [f"phases.0.atoms.O.{c}" for c in "xyz"])
    unit = delta / np.linalg.norm(delta)
    return float(np.linalg.norm(delta)), float(np.sqrt(unit @ frame @ cov @ frame.T @ unit))


def test_the_line_states_the_shift_in_angstrom_with_its_esd(data):
    start = np.array(O_TRUE) + (0.02, -0.015, 0.012)
    ref = _fit(data, start)
    label, shift, esd = re.fullmatch(r"(\w+) ([\d.]+) Å ± ([\d.]+)", _line(ref)).groups()
    expected, sigma = _angstrom(ref, start)
    assert label == "O"                      # Ti, fixed by symmetry, has no row
    assert 0.05 < expected < 0.3
    assert float(shift) == pytest.approx(expected, abs=0.006)
    assert esd == f"{sigma:.2g}"             # two digits: an unmeasured one is no wall of them
    live = ref._answer_covariance
    (row,) = atom_shifts([cp.sites for cp in ref._model.phases], live[1], live[2],
                         ref._answer["structure"], {(0, 1): tuple(start)},
                         stderr_internal=live[3], correlation=live[4])
    assert (row.shift, row.stderr) == pytest.approx((expected, sigma), rel=1e-6)


def test_the_report_holds_every_refined_atom_and_the_line_reads_it(data):
    """``FitReport.atom_shifts`` is the printed line's source, and the file
    form keeps it."""
    ref = _fit(data, (0.23, 0.355, 0.452))
    report = ref.report()
    (row,) = report.atom_shifts              # Ti is fixed by symmetry
    assert (row.phase_index, row.atom) == (0, "O")
    assert _line(ref) == f"O {row.shift:.2f} Å ± {row.stderr:.2g}"
    assert rx.FitReport.model_validate_json(report.model_dump_json()) == report
    report.atom_shifts = [row.model_copy(update={"atom": "O9"})]
    assert HEAD + "O9 " in ref.summary(deliverable="structure", report=report)


def test_a_refined_atom_that_stayed_is_a_row_of_zero(data):
    ref = _fit(data, (0.23, 0.355, 0.452))
    live, atom = ref._answer_covariance, ref.fitted_structure.phases[0].atoms[1]
    still = (atom.x.value, atom.y.value, atom.z.value)
    (row,) = atom_shifts([cp.sites for cp in ref._model.phases], live[1], live[2],
                         ref._answer["structure"], {(0, 0): (0.0, 0.0, 0.0), (0, 1): still},
                         stderr_internal=live[3], correlation=live[4])
    assert (row.atom, row.shift, row.stderr) == ("O", 0.0, None)


def test_no_shift_is_stated_where_no_start_is_known(data):
    """A result read back has no record of its start, and a structure-free fit
    has no atoms to move."""
    ref = _fit(data, O_TRUE)
    assert rx.build_report(ref.result_).atom_shifts is None
    free = rx.Refinement(_structure(), _instrument(), history=False)
    free.fit(data, mode="lebail", plan="profile_only")
    assert free.report().atom_shifts is None


def test_a_second_fit_still_measures_from_the_callers_coordinates(data):
    ref = _fit(data, (0.23, 0.355, 0.452))
    first = _line(ref)
    ref.fit(data, plan=PLAN)
    assert _line(ref) == first
    ref.run_stage(data, PLAN.stages[-1])
    assert _line(ref) == first


def test_an_edited_atom_starts_again_where_it_was_put(data):
    ref = _fit(data, (0.23, 0.355, 0.452))
    ref.set_values({"phases.0.atoms.O.dof.0": 0.03})
    atom = ref.structure.phases[0].atoms[1]
    put = (atom.x.value, atom.y.value, atom.z.value)
    assert np.linalg.norm(np.subtract(put, O_TRUE)) > 0.02
    ref.fit(data, plan=PLAN)
    assert ref._answer["atoms_from"][(0, 1)] == put


def test_a_step_onto_an_equivalent_site_is_no_shift(data):
    ref = _fit(data, O_TRUE)
    atom = ref.fitted_structure.phases[0].atoms[1]
    # the inversion's image, and a lattice step away from it
    image = tuple(1.0 - v for v in (atom.x.value, atom.y.value, atom.z.value - 2.0))
    live = ref._answer_covariance
    rows = atom_shifts([cp.sites for cp in ref._model.phases], live[1], live[2],
                       ref._answer["structure"], {(0, 1): image})
    assert all(row.shift < 1e-6 for row in rows)


def test_no_line_where_no_atom_was_refined(data):
    ref = rx.Refinement(_structure(), _instrument(), history=False)
    ref.fit(data, plan=rx.RefinementPlan(stages=PLAN.stages[:1]))
    assert _line(ref) is None
    assert ref.report().atom_shifts == []
