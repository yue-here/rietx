"""``summary(deliverable="magnetic")`` names the magnetic group a fit used.

A magnetic group can be given by number, and a bare integer is read as the
serial (``uni_number``, 1 to 1651), so ``136`` is BNS 21.38 and not the 136.499 of a nuclear
P4₂/mnm.  Before this line no text a fit prints named the group, so a typed
nuclear number passed unseen wherever the wrong group fitted the sites.  The
line projects ``Phase.magnetic_symmetry``'s stored numbers, read from the
structure at the result's own history node, and identifies nothing.

One fit is shared: MnF₂ (BNS 136.499, 4.6 μ_B along c) on a constant-wavelength
neutron pattern computed from the model, given as the serial ``1159``.  The
other spellings are the same fitted ``Refinement`` with the fitted phase's
``magnetic_symmetry`` replaced, since the line reads that field and nothing
else.
"""

from __future__ import annotations

import copy

import numpy as np
import pytest

import rietx as rx
from rietx.schemas.structure import Phase
from tests import test_magnetic as tm

pytestmark = pytest.mark.xdist_group("magnetic-summary-group")

#: MnF₂'s group as Campbell, Stokes, Perez-Mato & Rodríguez-Carvajal (2022),
#: *Acta Cryst.* A78, 99-106, supporting information Table S2 lists it: row
#: 1159, BNS 136.499 (P4₂'/mnm'), OG 136.5.1156.  Hard-coded so the test does
#: not take the numbers from the database the number route reads.
MNF2_LINE = "    phases.0.magnetic_symmetry: BNS 136.499, OG 136.5.1156, serial 1159"


def _mnf2_fit(**kwargs):
    truth, start = tm._mnf2((0.0, 0.0, 4.6), bns=1159), tm._mnf2((0.0, 0.0, 3.0), bns=1159)
    model, _table, values, *_ = tm._compiled(truth)
    y0 = np.asarray(model.evaluate(values), dtype=np.float64)
    y = y0 * (2e4 / y0.max()) + 50.0
    data = rx.PatternData(two_theta=tm._grid().tolist(), intensity=y.tolist(),
                          sigma=np.sqrt(np.maximum(y, 1.0)).tolist())
    start.scale.value = truth.scale.value * 2e4 / y0.max()
    ref = rx.Refinement(rx.Structure(phases=[start]),
                        rx.Instrument.constant_wavelength_neutron(tm.LAMBDA_CW),
                        **kwargs)
    ref.fit(data, plan=rx.RefinementPlan(stages=[
        rx.Stage("scale", ["phases.*.scale", "instrument.background.c*"]),
        rx.Stage("moment", ["phases.*.atoms.*.moment.dof*"])]))
    return ref, ref.report()


@pytest.fixture(scope="module")
def fitted():
    return _mnf2_fit()


def _block(ref, report) -> list[str]:
    return ref._deliverable_lines("magnetic", report)


def _with_group(fitted, spec):
    """The fitted refinement with the fitted phase 0's ``magnetic_symmetry``
    given as ``spec``, validated as a new phase (a copy: the module's fit and
    its history are kept)."""
    ref, report = fitted
    phase = ref._fitted_structure().phases[0]
    # the moments come off, so a group that admits none on these sites (136)
    # still validates on them: the line reads the group and nothing else
    atoms = [{**a.model_dump(), "moment": None} for a in phase.atoms]
    dump = {**phase.model_dump(), "atoms": atoms, "magnetic_symmetry": spec}
    view = copy.copy(ref)
    swapped = rx.Structure(phases=[Phase.model_validate(dump)])
    view._fitted_structure = lambda: swapped
    return _block(view, report)


def test_a_magnetic_fit_names_its_group_by_bns_og_and_uni(fitted):
    """The positive arm: the line is in the summary a magnetic fit prints, at
    the head of the ``deliverable: magnetic`` block, above the moment rows."""
    ref, report = fitted
    text = ref.summary(deliverable="magnetic", report=report)
    lines = text.splitlines()
    head = lines.index("  deliverable: magnetic")
    assert lines[head + 1] == MNF2_LINE
    assert lines[head + 2].startswith("    phases.0.atoms.0.moment.dof0")


@pytest.mark.parametrize("spec", [1159, "136.499", "136.5.1156"])
def test_each_spelling_of_mnf2s_group_prints_the_same_line(fitted, spec):
    assert _with_group(fitted, spec)[1] == MNF2_LINE


def test_a_bare_136_prints_the_group_it_was_read_as(fitted):
    """The case the line is for: the nuclear number typed as the magnetic one
    is the serial 136, BNS 21.38, and the line says so."""
    line = _with_group(fitted, 136)[1]
    assert line == "    phases.0.magnetic_symmetry: BNS 21.38, OG 21.1.129, serial 136"
    assert "136.499" not in line


def test_a_group_with_no_recorded_number_says_so(fitted):
    """An operator list given without a number names none, and the line says
    the numbers are absent rather than looking one up."""
    ref, _report = fitted
    ms = ref._fitted_structure().phases[0].magnetic_symmetry
    bare = {"operations": ms.operations, "centerings": ms.centerings}
    assert (_with_group(fitted, bare)[1]
            == "    phases.0.magnetic_symmetry: no BNS, OG or serial number recorded")
    part = {**bare, "bns_number": "136.499"}
    assert (_with_group(fitted, part)[1] == "    phases.0.magnetic_symmetry: "
            "BNS 136.499, OG not recorded, serial not recorded")


def test_a_phase_with_no_magnetic_group_adds_no_line(fitted):
    """The negative arm on this deliverable: with no magnetic group the block
    is exactly what it was, the header and the no-moment row."""
    rows = _with_group(fitted, None)
    assert not any("magnetic_symmetry" in row for row in rows)


def test_the_line_reads_the_fit_not_a_later_edit(fitted):
    """The group comes from the structure at the result's history node, as
    every other line of the block comes from the result: a working structure
    changed after the fit does not change what the fit's summary says."""
    ref, report = fitted
    view = copy.copy(ref)
    view.structure = rx.Structure(phases=[tm._mnf2(moment=None)])
    assert _block(view, report)[1] == MNF2_LINE


def test_with_history_disabled_the_line_says_the_group_was_not_read():
    """No history node, no fitted structure: the block says so rather than
    printing nothing, which would read as "no magnetic group"."""
    ref, report = _mnf2_fit(history=False)
    assert ref.result_.node_id is None
    block = _block(ref, report)
    assert block[1] == ("    magnetic group: not read (history disabled, so the "
                        "result records no fitted structure)")
