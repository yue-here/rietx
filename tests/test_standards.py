"""The certified standards of ``Structure.from_standard`` (WP-2358 R4)."""

import math

import numpy as np
import pytest

import rietx as rx
from rietx.crystallography.standards import (
    NIST_SIZE_K,
    standards,
    with_own_width,
)
from rietx.crystallography.symmetry import expand_positions, get_spacegroup
from rietx.params.vector import ParameterTable
from tests.test_refine_synthetic import WAVELENGTH, synthesize
from tests.test_tof_refine import TOF_HI, TOF_LO, TOF_STEP, bank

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


def test_a_standard_that_states_no_width_leaves_it_to_the_plan():
    # 674b states crystallite sizes that its own line list contradicts
    not_applied = [n for n in standards() if n.startswith("SRM 674b")]
    assert len(not_applied) == 4
    assert all("Not applied" in standards()[n]["own_width"] for n in not_applied)
    for phase in (*map(_phase, ("SRM 676a", "SRM 640g", *not_applied)),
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


def test_a_new_wavelength_writes_the_size_again_unless_the_caller_has_set_it():
    lab, synchrotron = (_phase("SRM 660c", lam).lor_size.value for lam in (CU, SYNCHROTRON))

    def ref(structure=None):
        return rx.Refinement(structure or rx.Structure.from_standard("SRM 660c"),
                             rx.Instrument.debye_scherrer(SYNCHROTRON))

    def size(r):
        return r.structure.phases[0].lor_size.value

    edited = ref()
    edited.edit(instrument=rx.Instrument.debye_scherrer(CU))
    assert size(edited) == lab
    assert size(ref(edited.structure)) == synchrotron
    typed = ref()
    typed.set_values({"instrument.source.lines.0.wavelength": CU})
    assert size(typed) == pytest.approx(lab, rel=1e-12)
    for touch in (lambda r: r.set_values({"phases.0.lor_size": 0.02}),
                  lambda r: r.set_vary(["phases.0.lor_size"], True)):
        own = ref()
        touch(own)
        before = size(own)
        own.edit(instrument=rx.Instrument.debye_scherrer(CU))
        assert size(own) == before


def _bank_pattern():
    tof = np.arange(TOF_LO, TOF_HI, TOF_STEP)
    y = 100 + np.random.default_rng(0).normal(0, 3, len(tof))
    return rx.PatternData(intensity_basis="density", tof=tof.tolist(),
                          intensity=y.tolist(), sigma=[3.0] * len(tof))


def _simulated(ins, size=None):
    """A scan of SRM 660c on ``ins``, its size the certificate's or ``size``."""
    structure = rx.Structure.from_standard("SRM 660c", own_width=size is None)
    if size is not None:
        structure.phases[0].lor_size.value = size
    tt = np.arange(8, 40, 0.05)
    y = rx.Refinement(structure, ins, history=False).predict(tt)
    y = np.random.default_rng(1).poisson(2000 * y / y.max() + 50).astype(float)
    return rx.PatternData(two_theta=tt.tolist(), intensity=y.tolist())


def _said(result):
    return [d for d in result.diagnostics if d.code == "STANDARD_WIDTH_HELD"]


def test_a_time_of_flight_bank_takes_the_size_on_its_own_axis():
    ref = rx.Refinement(rx.Structure.from_standard("SRM 660c"), bank(), history=False)
    size = ref.structure.phases[0].lor_size
    assert (size.value, size.unit) == (NIST_SIZE_K / 8000.0, "1/A")
    result = ref.fit(_bank_pattern(), plan="instrument_calibrate")
    assert "1/A" in _said(result)[0].message


@pytest.mark.parametrize("bank_first", [False, True])
def test_a_joint_fit_beside_a_bank_writes_each_patterns_unit(bank_first):
    order = [(rx.Instrument.debye_scherrer(WAVELENGTH), synthesize()),
             (bank(), _bank_pattern())]
    instruments, data = zip(*(order[::-1] if bank_first else order), strict=True)
    joint = rx.JointRefinement(rx.Structure.from_standard("SRM 660c"), list(instruments))
    result = joint.fit(list(data), plan="mccusker_default")
    want = {"xray_cw": (_phase("SRM 660c", WAVELENGTH).lor_size.value, "deg"),
            "neutron_tof": (NIST_SIZE_K / 8000.0, "1/A")}
    for ins, structure in zip(instruments, joint.mtable.structures, strict=True):
        size = structure.phases[0].lor_size
        value, unit = want[ins.source.kind]
        assert (pytest.approx(value, rel=1e-12), unit) == (size.value, size.unit)
    # one shared size, said once in the unit its column is stated in
    [note] = _said(result)
    assert note.where == ["phases.0.lor_size", "phases.0.lor_strain"]
    assert note.value == NIST_SIZE_K / 8000.0


@pytest.mark.parametrize("with_bank", [False, True])
def test_leave_one_out_refits_a_joint_fit_on_a_standard(with_bank):
    # the refit's starts once disagreed on the shared size in the last digit
    instruments = [rx.Instrument.debye_scherrer(x)
                   for x in ((0.4139, 1.0) if with_bank else (0.41, 0.6199, 0.8))]
    data = [_simulated(ins) for ins in instruments]
    if with_bank:
        instruments.append(bank())
        data.append(_bank_pattern())
    plan = rx.RefinementPlan(stages=[rx.Stage("s", [
        "phases.*.scale", "instrument.background.*", "phases.*.atoms.*.biso"])])
    result = rx.JointRefinement(rx.Structure.from_standard("SRM 660c"), instruments).fit(
        data, plan=plan, leave_one_out=True, telemetry=False)
    rows = [d for d in result.diagnostics if d.code == "BANK_LEAVE_ONE_OUT"]
    assert [d.where[0] for d in rows] == [f"pattern.{h}" for h in range(len(data))]
    assert not [d.message for d in rows if "did not run" in d.message]
    assert len(_said(result)) == 1      # the caller's own fit still names the certificate


@pytest.mark.parametrize("per_pattern", [False, True])
def test_a_joint_fit_writes_the_size_at_each_patterns_wavelength(per_pattern):
    lams = (WAVELENGTH, 1.0)
    joint = rx.JointRefinement(
        rx.Structure.from_standard("SRM 660c"), [rx.Instrument.debye_scherrer(x) for x in lams],
        declare=rx.Declaration(per_pattern=["phases.*.lor_size"] if per_pattern else []))
    got = [t.decode(t.x0())["phases.0.lor_size"] for t in joint.mtable.tables]
    assert got == pytest.approx([_phase("SRM 660c", x).lor_size.value for x in lams], rel=1e-12)
    result = joint.fit([synthesize(), synthesize()], plan="instrument_calibrate")
    assert [d.where[0] for d in _said(result)] == (
        ["pattern.0.phases.0.lor_size", "pattern.1.phases.0.lor_size"] if per_pattern
        else ["phases.0.lor_size"])


def test_the_result_names_the_width_the_certificate_set():
    ref = rx.Refinement(rx.Structure.from_standard("SRM 640c"),
                        rx.Instrument.debye_scherrer(WAVELENGTH), history=False)
    data = synthesize()
    result = ref.fit(data, plan="profile_only")
    size = ref.structure.phases[0].lor_size.value
    [note] = _said(result)
    assert (note.level, note.value) == ("info", size)
    assert note.where == ["phases.0.lor_size", "phases.0.lor_strain"]
    assert "kept the peak width its certificate states" in note.message
    assert f"lor_size {size:.3g} deg and lor_strain 0.0086 deg" in note.message
    stage = rx.Stage("scale", ["phases.*.scale"])
    assert _said(ref.run_stage(data, stage))
    # a width the caller took over is theirs, and no longer the certificate's
    ref.set_vary(["phases.0.lor_size"], None)
    assert not _said(ref.run_stage(data, stage))


def test_a_series_counts_it_once_a_pattern():
    series = rx.SequentialRefinement(rx.Structure.from_standard("SRM 660c"),
                                     rx.Instrument.debye_scherrer(WAVELENGTH), history=False)
    result = series.fit([synthesize(), synthesize()], plan="profile_only")
    counts = {c.path: c.count for c in result.code_counts if c.code == "STANDARD_WIDTH_HELD"}
    assert counts["phases.0.lor_size"] == 2      # the second pattern is not a carried value


@pytest.mark.parametrize("true_size", [0.05, 0.0])
def test_a_series_carries_a_size_its_hook_freed(true_size):
    size = "phases.0.lor_size"
    ins = rx.Instrument.debye_scherrer(WAVELENGTH)
    starts = []

    def free(k, ref):
        ref.set_vary([size], True)
        starts.append(ref.structure.phases[0].lor_size.value)

    data = _simulated(ins, true_size)
    if not true_size:           # peaks narrower than the model's put it on its floor
        ins.profile.w.value *= 1.5
    plan = rx.RefinementPlan(stages=[
        rx.Stage("s", ["phases.*.scale", "instrument.background.*", size])])
    result = rx.SequentialRefinement(
        rx.Structure.from_standard("SRM 660c"), ins, history=False).fit(
            [data, data], plan=plan, constrain=free)
    [fitted] = [p.value for p in result.entries[0].parameters if p.path == size]
    assert fitted == pytest.approx(true_size, rel=0.1)
    assert starts == pytest.approx([_phase("SRM 660c", WAVELENGTH).lor_size.value, fitted],
                                   rel=1e-12)


def test_a_copy_made_before_the_size_is_written_warns(recwarn):
    structure = rx.Structure.from_standard("SRM 660c")
    for dump in (structure.model_dump, structure.model_dump_json):
        with pytest.warns(UserWarning, match="loses the crystallite size of .*lor_size is 0"):
            dump()
    recwarn.clear()
    placed = rx.Refinement(structure, rx.Instrument.debye_scherrer(SYNCHROTRON)).structure
    copy = rx.Structure.model_validate_json(placed.model_dump_json())
    assert copy.phases[0].lor_size.value == placed.phases[0].lor_size.value > 0
    rx.Structure.from_standard("SRM 660c", own_width=False).model_dump()
    rx.Structure.from_standard("SRM 676a").model_dump()
    assert not recwarn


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
