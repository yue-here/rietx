"""The test of silence: for a warning code, a fixture where it must fire and one
where it must stay silent (WP-2037).

The mechanical ground of the generality rule asks this of every flag: "a known
truth (an injected misfit, a weighed impurity), and the flag fires where the
fault is and stays silent where it is not" (``docs/milestones/generality.md``
§ The rule).  A warning costs its reader attention each time it prints, so one
that fires where nothing is wrong spends that attention for nothing, and one
that stopped firing at all is green everywhere.  ``SILENCE`` is where each
code's pair lives, and ``tests/test_silence.py`` runs every pair.  Rust's
``#[expect]`` is the form.

Two halves, and only one of them fails.  A code whose row in
``rietx._audit.ROWS`` declares ``response="warning"`` must have a pair, so an
audit (WP-2004 to 2007) that gives a code that response adds its pair in the
same change.  Every other code some raise site passes ``level="warning"`` is
*listed*, never failed: ``python -m tests.silence`` prints the ones still
without a pair, read off ``docs/reference_pages.diagnostic_index``, the walk
``tests/test_audit_table.py`` holds the response column to.

**Adding a pair.**  Write two functions of no arguments that call the
*narrowest* function raising the code (a reader, a guard check, a diagnostics
builder, never a whole fit where a smaller call reaches the same branch) and
return what it returns: a list of ``Diagnostic`` or ``GuardFinding``, whose
``.code`` the test reads.  ``fires`` builds the fault; ``silent`` builds the
nearest state without it, and may return the findings of several such states,
since silence is asserted on all of them at once.  Take the fixtures from the
test that already pins the code where one exists, imported inside the function
so this module stays cheap to import, and name it in ``source``.  Keep a pair
under about 2 s: the fast tier grows by its tail (``tests/CLAUDE.md`` § Budgets
in tests).  A guard finding is passed through ``refine._guard_diagnostics``, so
the code tested is the one the reader sees.

**A pair verifies; it does not validate.**  Each fixture is built from the
code's own condition, so it shows the branch fires and stays quiet as
written.  The mechanical ground's families (real data with a known truth)
are a separate test, and a pair whose fixtures sit far from the threshold
says nothing about the threshold.
"""

from __future__ import annotations

import dataclasses
import functools
import importlib.util
import pathlib
import sys
import tempfile
from collections.abc import Callable, Iterable

ROOT = pathlib.Path(__file__).resolve().parent.parent


@dataclasses.dataclass(frozen=True)
class Pair:
    """One code's two fixtures, and the test or module they were taken from."""

    fires: Callable[[], Iterable]
    silent: Callable[[], Iterable]
    source: str


def codes(found: Iterable) -> set[str]:
    """The codes among ``Diagnostic``s or ``GuardFinding``s."""
    return {f.code for f in found}


# ------------------------------------------------------- the form-factor table


def _species_fallback(*species: str) -> list:
    """The fallback's findings for one X-ray phase carrying ``species``."""
    from rietx.refine import _species_fallback_diagnostics
    from tests.test_species_fallback import _structure, _xray_instrument

    return _species_fallback_diagnostics(_structure(*species), _xray_instrument())


# --------------------------------------------------------------- the CIF reader


def _read_cif(text: str) -> list:
    """``structure_from_cif``'s diagnostics for a CIF given as text."""
    from rietx.crystallography.cif import structure_from_cif

    found: list = []
    with tempfile.TemporaryDirectory() as tmp:
        path = pathlib.Path(tmp) / "s.cif"
        path.write_text(text, encoding="utf-8", newline="\n")
        structure_from_cif(path, diagnostics=found)
    return found


def _snap_fires() -> list:
    """The 6e oxygen of a corundum-type oxide 2e-4 off its position, with the
    file's own multiplicity 6 beside it: the reader moves it there and says so
    (``cif.py``'s ``_snap_to_stated_multiplicity``)."""
    from tests.test_cif_stated_columns import FE, MULT, O_ROUNDED, _cif

    return _read_cif(_cif([FE, O_ROUNDED], {MULT: ["4", "6"]}))


def _snap_silent() -> list:
    """The same site printed on its position, and the bundled fluorapatite,
    whose Ca1 at 0.3333333333 is the file's own rounding of 1/3 (WP-2037's
    snap floor, ``cif.CIF_PRINTED_ROUNDING``)."""
    from tests.test_cif_stated_columns import FE, MULT, O_EXACT, _cif

    return (_read_cif(_cif([FE, O_EXACT], {MULT: ["4", "6"]}))
            + _read_cif((ROOT / "tests" / "data" / "fluorapatite.cif")
                        .read_text(encoding="utf-8")))


def _setting_assumed(symbol: str) -> list:
    """What a read says of diamond under ``symbol``."""
    from rietx.crystallography.symmetry import setting_diagnostics

    return setting_diagnostics(symbol, source="phase 'diamond'",
                               where=["phases.0.space_group"],
                               cell=(3.567, 3.567, 3.567, 90.0, 90.0, 90.0),
                               sites=[("C", 0.125, 0.125, 0.125, 1.0)])


def _setting_assumed_fires() -> list:
    return _setting_assumed("F d -3 m")


def _setting_assumed_silent() -> list:
    """The origin written into the symbol, and a group with one setting."""
    return [*_setting_assumed("F d -3 m:1"), *_setting_assumed("F m -3 m")]


def _multiplicity_fires() -> list:
    """A file stating multiplicity 6 for a site nowhere near a 6e position."""
    from tests.test_cif_stated_columns import FE, MULT, O_FAR, _cif

    return _read_cif(_cif([FE, O_FAR], {MULT: ["4", "6"]}))


def _multiplicity_silent() -> list:
    """The same general site, stated as the 12 it is."""
    from tests.test_cif_stated_columns import FE, MULT, O_FAR, _cif

    return _read_cif(_cif([FE, O_FAR], {MULT: ["4", "12"]}))


def _twins_fires() -> list:
    """P6₃/mmc's 6h site (x, 2x, ¼) printed 1e-3 off, beyond the snap."""
    from tests.test_cif_sites_coincide import _HEX

    return _read_cif(_HEX.format(x="0.828", y="0.657"))


def _twins_silent() -> list:
    """0.1 Å off the position: a real general site, left where it is."""
    from tests.test_cif_sites_coincide import _HEX

    return _read_cif(_HEX.format(x="0.828", y="0.676"))


def _listed_twice_fires() -> list:
    """Rock salt with the Ni orbit listed a second time as an image of the first."""
    from tests.test_cif_sites_coincide import _ROCKSALT

    return _read_cif(_ROCKSALT.format(extra="Ni2 Ni 0.5 0.5 0.0001 1\n"))


def _listed_twice_silent() -> list:
    """The same two rows as a refined split, occupancies 0.523 + 0.481."""
    from tests.test_cif_sites_coincide import _ROCKSALT

    return _read_cif(_ROCKSALT.replace("Ni1 Ni 0 0 0 1", "Ni1 Ni 0 0 0 0.523")
                     .format(extra="Ni2 Ni 0.5 0.5 0.0001 0.481\n"))


def _p1_mismatch_fires() -> list:
    """PR #763's I 4/m m m reproducer with the M1 reflection-list defect
    reinstated for the call: the parent's centrings on the representative."""
    from unittest import mock

    from rietx.crystallography.magnetic import scattering
    from rietx.crystallography.magnetic.validate import validate_magnetic_phase
    from tests.test_magnetic_validate import (
        _parent_centrings_on_the_representative,
        primitive_in_body_centred,
    )

    with mock.patch.object(scattering, "lattice_allows_orbit",
                           _parent_centrings_on_the_representative):
        return validate_magnetic_phase(primitive_in_body_centred())


def _p1_mismatch_silent() -> list:
    """The same phase, and the fcc type-I one, under the fixed reflection list."""
    from rietx.crystallography.magnetic.validate import validate_magnetic_phase
    from tests.test_magnetic_validate import fcc_type_one, primitive_in_body_centred

    return (validate_magnetic_phase(primitive_in_body_centred())
            + validate_magnetic_phase(fcc_type_one()))


def _p1_check_capped(d_min: float) -> list:
    """The reach check of PR #763's I 4/m m m reproducer at a fit whose data
    reach ``d_min``, with no override (``refine._judge_magnetic_reach``)."""
    import importlib

    from rietx.schemas.structure import Structure
    from tests.test_magnetic_validate import primitive_in_body_centred

    refine = importlib.import_module("rietx.refine")
    _, found = refine._judge_magnetic_reach(
        [Structure(phases=[primitive_in_body_centred()])], d_min,
        starts=[], to_data_dmin=False, checked_to=None, what="Refinement",
        override="Refinement(..., magnetic_check_to_data_dmin=True)")
    return found


def _p1_check_capped_fires() -> list:
    """Data reaching 0.4 Å, below the 0.5 Å cap."""
    return _p1_check_capped(0.4)


def _p1_check_capped_silent() -> list:
    """Data reaching 0.6 Å, checked all the way down."""
    return _p1_check_capped(0.6)


def _p1_check_skipped_fires() -> list:
    """MnF₂ with its F read as Po, which has no tabulated neutron length."""
    from rietx.crystallography.magnetic.validate import validate_magnetic_phase
    from tests.test_magnetic_validate import split_fluorine

    phase = split_fluorine(0.05, (0.5, 0.5))
    atoms = [a.model_copy(update={"species": "Po"}) if a.label.startswith("F") else a
             for a in phase.atoms]
    return validate_magnetic_phase(phase.model_copy(update={"atoms": atoms}))


def _p1_check_skipped_silent() -> list:
    """The same phase with its F as F."""
    from rietx.crystallography.magnetic.validate import validate_magnetic_phase
    from tests.test_magnetic_validate import split_fluorine

    return validate_magnetic_phase(split_fluorine(0.05, (0.5, 0.5)))


def _sites_overlap_fires() -> list:
    """MnF₂'s F split into two positions 0.17 Å apart, each at full occupancy."""
    from rietx.crystallography.magnetic.validate import validate_magnetic_phase
    from tests.test_magnetic_validate import split_fluorine

    return validate_magnetic_phase(split_fluorine(0.05, (1.0, 1.0)))


def _sites_overlap_silent() -> list:
    """The same split at occupancies 0.5 + 0.5, one atom over two positions."""
    from rietx.crystallography.magnetic.validate import validate_magnetic_phase
    from tests.test_magnetic_validate import split_fluorine

    return validate_magnetic_phase(split_fluorine(0.05, (0.5, 0.5)))


def _parent_contradicted(edit: str | None) -> list:
    """A displacive child whose group is tabulated, written with its parent and
    read back: ``edit`` is the parent symbol put in the file (``None`` keeps the
    one written; ``"-"`` removes the parent items)."""
    import tempfile
    from pathlib import Path

    from tests import test_cif_parent as parent

    with tempfile.TemporaryDirectory() as tmp:
        path = parent._write(parent._named_child(), Path(tmp) / "c.cif")
        if edit == "-":
            parent._without_parent(path)
        elif edit is not None:
            parent._edit(path, **{parent.SYMBOL: f"'{edit}'"})
        return parent._read(path)[1]


def _parent_contradicted_fires() -> list:
    """The parent written as ``P m m m``, which lacks the glides the child keeps."""
    return _parent_contradicted("P m m m")


def _parent_contradicted_silent() -> list:
    """The parent as written (it fits), and the file with no parent items."""
    return _parent_contradicted(None) + _parent_contradicted("-")


def _cif_labels(labels, formula) -> list:
    """A CIF with no type column, so each element is read off its label
    (``cif.py``'s ``_doubtful_species``)."""
    from tests.test_cif_unread_species import cif

    return _read_cif(cif(labels, formula=formula))


def _topas_cell_missing(cell: str) -> list:
    """A ``P21/c`` phase stating ``cell``, built (``topas._cell_values_missing``)."""
    from rietx.io.projects.topas import read_topas_inp, to_structure
    from tests.test_topas_missing_cell_value import inp

    found: list = []
    with tempfile.TemporaryDirectory() as tmp:
        path = pathlib.Path(tmp) / "cell.inp"
        path.write_text(inp("P21/c", cell), encoding="utf-8", newline="\n")
        to_structure(read_topas_inp(path), diagnostics=found)
    return found


def _cell_filled_fires() -> list:
    """Rutile without its b: read as a and said (``cif.py``'s ``_fill_cell``)."""
    from tests.test_cif_cell_filled import RUTILE, cif

    return _read_cif(cif("P 42/m n m", RUTILE, without=("b",)))


def _cell_filled_silent() -> list:
    """The same rutile stating all six."""
    from tests.test_cif_cell_filled import RUTILE, cif

    return _read_cif(cif("P 42/m n m", RUTILE))


def _occupancy_averaged_fires() -> list:
    """A full site that exists over half the period: read at 0.5 and said."""
    from tests.test_cif_modulated_occupancy import CRENEL, cif

    return _read_cif(cif(["N1 N 0 0 0 1"], CRENEL + "N1 0.25 0.5"))


def _occupancy_averaged_silent() -> list:
    """The same site listed at its average."""
    from tests.test_cif_modulated_occupancy import CRENEL, cif

    return _read_cif(cif(["N1 N 0 0 0 0.5"], CRENEL + "N1 0.25 0.5"))


def _cell_tie_fires() -> list:
    """A cubic b printed 5.64101 beside a = 5.641: one value within the file's
    digits, read as a and said (``cif.py``'s ``_correct_cell_ties``)."""
    from tests.test_cell_ties import CIF, WITHIN_PRINT

    symbol, printed, _, _ = WITHIN_PRINT[0]
    return _read_cif(CIF.format(symbol=symbol, **printed))


def _cell_tie_silent() -> list:
    """The same cell printed equal; b printed 5.641 beside a = 5.64101, inside
    b's own rounding; and b = 5.900, past every band, which the reader leaves
    for the table to refuse."""
    from tests.test_cell_ties import CIF, PAST_PRINT, WITHIN_PRINT

    symbol, printed, _, _ = WITHIN_PRINT[0]
    equal = dict(printed, b=printed["a"])
    own = dict(printed, a="5.64101", b="5.641")
    return (_read_cif(CIF.format(symbol=symbol, **equal))
            + _read_cif(CIF.format(symbol=symbol, **own))
            + _read_cif(CIF.format(symbol=PAST_PRINT[0][0], **PAST_PRINT[0][1])))


# ---------------------------------------------------- the FullProf project reader


def _pcr_r_phase(cell: str) -> list:
    """``to_structure``'s diagnostics for a one-site bare ``R -3 c`` phase."""
    from rietx.io.projects.fullprof import read_fullprof_pcr, to_structure
    from tests.test_projects_fullprof import (
        _PHASE_CELL_CODES,
        _R_PHASE_ORIGIN_SITE,
        _pcr,
        _phase,
    )

    found: list = []
    with tempfile.TemporaryDirectory() as tmp:
        path = _pcr(pathlib.Path(tmp), "r.pcr",
                    _phase(nat=1, sg="R -3 c", atoms=_R_PHASE_ORIGIN_SITE,
                           cell=cell, cell_codes=_PHASE_CELL_CODES))
        to_structure(read_fullprof_pcr(path), diagnostics=found)
    return found


def _rhombohedral_axes_fires() -> list:
    """A rhombohedral cell beside the bare symbol, which FullProf reads hexagonal."""
    from tests.test_projects_fullprof import _R_PHASE_RHOMBOHEDRAL_CELL

    return _pcr_r_phase(_R_PHASE_RHOMBOHEDRAL_CELL)


def _rhombohedral_axes_silent() -> list:
    """The same lattice on hexagonal axes, the reading FullProf and rietx share."""
    from tests.test_projects_fullprof import _R_PHASE_HEXAGONAL_CELL

    return _pcr_r_phase(_R_PHASE_HEXAGONAL_CELL)


# --------------------------------------------------- the Jana m-file reader


def _jana_read(**m50_kw) -> list:
    """Read one synthetic Jana set (tests/test_reader_mfile.py's writer)."""
    from rietx.io.projects import jana
    from tests.test_reader_mfile import m40, m41, m50

    found: list = []
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        for suffix, text in ((".m50", m50(**m50_kw)), (".m40", m40()), (".m41", m41())):
            (root / f"set{suffix}").write_text(text, encoding="utf-8", newline="\n")
        jana.read_jana(root / "set.m50", diagnostics=found)
    return found


def _jana_autkeys_fires() -> list:
    """autkeys 1 stated, and a REFINE section stating none (the manual's default)."""
    return _jana_read(refine="autkeys 1") + _jana_read(refine="")


def _jana_autkeys_silent() -> list:
    """autkeys 0 stated: the .m40 keys are the refined set."""
    return _jana_read(refine="autkeys 0")


def _jana_constraints_fires() -> list:
    """A restric and an equation command in the REFINE section."""
    return _jana_read(refine="autkeys 0\nrestric O1 1\nequation : x[O1]=x[O2]")


def _jana_constraints_silent() -> list:
    """A REFINE section with no constraint command."""
    return _jana_read(refine="autkeys 0")


# --------------------------------------------------- the instrument-file readers


def _read_prm(text: str, **options) -> list:
    from rietx.io.instrument_profile import read_gsas_prm

    found: list = []
    with tempfile.TemporaryDirectory() as tmp:
        path = pathlib.Path(tmp) / "sets.prm"
        path.write_text(text, encoding="utf-8", newline="\n")
        read_gsas_prm(path, diagnostics=found, **options)
    return found


def _profile_set_fires() -> list:
    """A bank offering two type-3 profile sets, read without naming one."""
    from tests.test_gsas_prm import _SET3, _prcf_set, _prm

    return _read_prm(_prm() + _prcf_set(2, 3, _SET3))


def _profile_set_silent() -> list:
    """The same file with the set the default would pick named by the caller."""
    from tests.test_gsas_prm import _SET3, _prcf_set, _prm

    return _read_prm(_prm() + _prcf_set(2, 3, _SET3), profile_set=1)


# ------------------------------------------------------------- the history reader


def _load_log(n_trees: int) -> list:
    """``RefinementTree.load``'s diagnostics for a log of ``n_trees`` headers."""
    from rietx.history.tree import RefinementTree
    from rietx.schemas.history import HistoryRecord, TreeHeader

    line = HistoryRecord(record="header", header=TreeHeader(tree_id="t0")).model_dump_json()
    found: list = []
    with tempfile.TemporaryDirectory() as tmp:
        path = pathlib.Path(tmp) / "fit.jsonl"
        path.write_text((line + "\n") * n_trees, encoding="utf-8", newline="\n")
        RefinementTree.load(path, diagnostics=found)
    return found


def _earlier_tree_fires() -> list:
    """A log an older release doubled: two headers, as a rerun appended them."""
    return _load_log(2)


def _earlier_tree_silent() -> list:
    """The same log holding one tree."""
    return _load_log(1)


def _stored_bare_ion(ion: str | None) -> list:
    """The load of the project a 1.14.0 source wrote (``tests/data/stored_1_14_0_bare_ion/``), its moment's ion
    left as stored (``None``) or stated as ``ion`` in every record."""
    from rietx.history.tree import RefinementTree

    fixture = pathlib.Path(__file__).parent / "data" / "stored_1_14_0_bare_ion" / "history.jsonl"
    text = fixture.read_text(encoding="utf-8")
    if ion is not None:
        text = text.replace('"ion":"Fe"', f'"ion":"{ion}"')
    found: list = []
    with tempfile.TemporaryDirectory() as tmp:
        path = pathlib.Path(tmp) / "history.jsonl"
        path.write_text(text, encoding="utf-8", newline="\n")
        RefinementTree.load(path, diagnostics=found)
    return found


def _stored_ion_fires() -> list:
    """A history 1.14.0 wrote with the bare ``Fe`` on a moment."""
    return _stored_bare_ion(None)


def _stored_ion_silent() -> list:
    """The same history with the ion stated, and the neutral atom stated as ``Fe0``."""
    return _stored_bare_ion("Fe3+") + _stored_bare_ion("Fe0")


def _stored_translation(op: int | None) -> list:
    """The load of the same log, a bond with a translation written into every
    record as 1.14.0 would have saved it, its operation left out or ``op``."""
    import json

    from rietx.history.tree import RefinementTree

    fixture = pathlib.Path(__file__).parent / "data" / "stored_1_14_0_bare_ion" / "history.jsonl"
    lines = []
    for line in fixture.read_text(encoding="utf-8").replace(
            '"ion":"Fe"', '"ion":"Fe3+"').splitlines():
        record = json.loads(line)
        if record["record"] == "node":
            phase = record["node"]["state"]["structure"]["phases"][0]
            phase["restraints"] = [{
                "atom_i": phase["atoms"][0]["label"], "atom_j": phase["atoms"][-1]["label"],
                "target": 2.0, "sigma": 0.02, "op_index": op, "translation": [1, 0, 0]}]
        lines.append(json.dumps(record))
    found: list = []
    with tempfile.TemporaryDirectory() as tmp:
        path = pathlib.Path(tmp) / "history.jsonl"
        path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        RefinementTree.load(path, diagnostics=found)
    return found


def _shared_number(labels: tuple[str, ...]) -> list:
    """The load of a log whose step ``n0000`` stands on one line per label."""
    from rietx.history.tree import RefinementTree
    from rietx.schemas.history import (
        HistoryNode,
        HistoryRecord,
        NodeAction,
        RefinementState,
        TreeHeader,
    )
    from tests.test_refine_synthetic import perturbed_models

    structure, instrument = perturbed_models()
    state = RefinementState(structure=structure, instrument=instrument)
    records = [HistoryRecord(record="header", header=TreeHeader(tree_id="t0"))]
    records += [HistoryRecord(record="node", node=HistoryNode(
        id="n0000", action=NodeAction(kind="root"), state=state, label=label))
        for label in labels]
    found: list = []
    with tempfile.TemporaryDirectory() as tmp:
        path = pathlib.Path(tmp) / "fit.jsonl"
        path.write_text("".join(r.model_dump_json() + "\n" for r in records),
                        encoding="utf-8", newline="\n")
        RefinementTree.load(path, diagnostics=found)
    return found


def _clashing_step_fires() -> list:
    """Two programs' steps under one number, as releases before WP-2397 wrote."""
    return _shared_number(("one program's", "the other's"))


def _clashing_step_silent() -> list:
    """One line per number, and one line written twice alike, which loses nothing."""
    return _shared_number(("a",)) + _shared_number(("a", "a"))


def _other_channels(*excluded: tuple) -> list:
    """The one-stage fit of the synthetic LaB₆, replayed with ``excluded`` out."""
    import rietx as rx
    from tests.test_refine_synthetic import perturbed_models, synthesize
    ref = rx.Refinement(*perturbed_models())
    data = synthesize()
    fit = ref.fit(data, plan=rx.RefinementPlan([rx.Stage("scale", ["phases.*.scale"])]))
    # a step made before steps recorded their regions
    ref.history[fit.node_id].state.excluded_regions = None
    now = data.model_copy(update={"excluded_regions": list(*excluded)})
    return rx.replay(ref.history, fit.node_id, now).diagnostics


def _last_line(tail: str) -> list:
    """The load of a one-line log with ``tail`` after it."""
    from rietx.history.tree import RefinementTree
    from rietx.schemas.history import HistoryRecord, TreeHeader

    line = HistoryRecord(record="header", header=TreeHeader(tree_id="t0")).model_dump_json()
    found: list = []
    with tempfile.TemporaryDirectory() as tmp:
        path = pathlib.Path(tmp) / "fit.jsonl"
        path.write_text(line + tail, encoding="utf-8", newline="\n")
        RefinementTree.load(path, diagnostics=found)
    return found


def _last_line_fires() -> list:
    """A log whose last write stopped part-way."""
    return _last_line('\n{"record":"node","no')


def _last_line_silent() -> list:
    """A whole log that lacks only its last line break, which loses nothing."""
    return _last_line("")


# ------------------------------------------------------- the data-support check


def _sampled_diagnostics(step: float, w: float) -> list:
    """``refine._data_support_diagnostics`` on a LaB6 pattern collected at
    ``step`` with Caglioti W = ``w``, compiled and never fitted: the sampling
    measure is model-free, read off the observed channels alone."""
    from rietx.model.forward import compile_model
    from rietx.refine import _data_support_diagnostics
    from tests.test_data_support import _lab6, _sampled

    structure, instrument = _lab6()
    model = compile_model(structure, instrument, _sampled(step, w), mode="rietveld")
    return _data_support_diagnostics(None, model)


def _undersampled_fires() -> list:
    """3.2 nominal steps per FWHM, under the five McCusker et al. (1999) ask."""
    return _sampled_diagnostics(0.005, 2.5e-4)


def _undersampled_silent() -> list:
    """7.9 steps, inside the band, and 31.6, above it: the band's upper end
    costs beam time and is never flagged."""
    return _sampled_diagnostics(0.002, 2.5e-4) + _sampled_diagnostics(0.002, 4.0e-3)


# ------------------------------------------------------------------- the guards


def _guard(**fields) -> list:
    """The diagnostics a ``GuardReport`` holding ``fields`` renders to."""
    from rietx.refine import _guard_diagnostics
    from rietx.strategy.staged import GuardReport

    return _guard_diagnostics(GuardReport(**fields))


def _floor_findings(theta: float, lo: float, *, cos: float, active: int | None) -> list:
    """``bound_findings`` for one width, ``instrument.profile.y`` in [lo, 1],
    solved to ``theta``.  ``active`` is the LM driver's exact active set (−1 the
    lower limit, 0 none), and ``None`` the conjunction TRF falls back to."""
    import numpy as np

    from rietx.strategy.staged import bound_findings

    return bound_findings(
        (np.array([lo]), np.array([1.0])), ["instrument.profile.y"], np.array([theta]),
        cos=np.array([cos]), esd=np.array([0.07]),
        active=None if active is None else np.array([active], dtype=np.int8))


def _floor_fires() -> list:
    """A width the default driver holds on its floor of 0 (WP-1929)."""
    return _guard(at_bounds=_floor_findings(0.0, 0.0, cos=0.03, active=-1))


def _floor_silent() -> list:
    """The same width at 0 that no limit held: the driver's set empty, and
    under the conjunction a residual pulling it back inside.  And a width the
    driver holds on a lower limit of 1e-6, which a caller could widen: that
    is ``BOUND_HIT``, not a floor."""
    return _guard(at_bounds=(_floor_findings(0.0, 0.0, cos=0.03, active=0)
                             + _floor_findings(0.0, 0.0, cos=-0.03, active=None)
                             + _floor_findings(1e-6, 1e-6, cos=0.03, active=-1)))


def _resolution_findings(*, x: float, w: float, free: bool) -> list:
    """``check_resolution_supported`` on a compiled LaB6 model, never fitted,
    with Lorentzian X = ``x`` and Gaussian W = ``w``, and U, V, W freed in the
    table where ``free``."""
    import numpy as np

    from rietx import Instrument, PatternData
    from rietx.model.forward import compile_model
    from rietx.params.vector import ParameterTable
    from rietx.strategy.staged import GAUSSIAN_RESOLUTION_PATHS, check_resolution_supported
    from tests.test_schemas import make_lab6

    structure = make_lab6()
    instrument = Instrument.debye_scherrer(wavelength=0.4139)
    instrument.profile.x.value, instrument.profile.w.value = x, w
    tt = np.arange(3.0, 24.0, 0.01)
    blank = PatternData(two_theta=tt.tolist(), intensity=np.zeros_like(tt).tolist())
    model = compile_model(structure, instrument, blank, mode="rietveld")
    table = ParameterTable(structure, instrument)
    if free:
        table.set_vary(list(GAUSSIAN_RESOLUTION_PATHS), True)
    return check_resolution_supported(table, model)


def _resolution_fires() -> list:
    """U, V, W freed on a predominantly Lorentzian pattern (Γ_L > Γ_G at every
    fitted point), McCusker et al. (1999) § Synchrotron's failure."""
    return _guard(unsupported_resolution=_resolution_findings(x=0.05, w=1e-4, free=True))


def _resolution_silent() -> list:
    """The same pattern with U, V, W held, which is the paper's remedy, and
    U, V, W freed where the Gaussian dominates."""
    return _guard(unsupported_resolution=(
        _resolution_findings(x=0.05, w=1e-4, free=False)
        + _resolution_findings(x=0.001, w=1e-3, free=True)))


# ------------------------------------------------------------ the site-twin merge


def _pbso4():
    from tests.test_site_twins_merged import DATA, read_gsas2_gpx, to_structure
    return to_structure(read_gsas2_gpx(DATA / "gsas2_pbso4.gpx"))


def _s2_moved(dy: float):
    from tests.test_site_twins_merged import _moved
    structure = _pbso4()
    return structure.model_copy(
        update={"phases": [_moved(structure.phases[0], "S2", y=dy)]})


def _merge_findings(structure) -> list:
    from rietx.crystallography.twins import merge_site_twins
    found: list = []
    merge_site_twins(structure, diagnostics=found)
    return found


def _site_merged_fires():
    return _merge_findings(_s2_moved(6e-5))


def _site_merged_silent():
    # on the mirror as stored, and a split pair far outside the reach
    return _merge_findings(_pbso4()) + _merge_findings(_s2_moved(2e-2))


def _site_kept_fires():
    from rietx.schemas import Structure
    from tests.test_site_twins_merged import _OFF, _PNMA, _phase
    return _merge_findings(Structure(phases=[_phase(*_PNMA, _OFF, occ=0.5)]))


def _site_kept_silent():
    # a full atom the gate merges, and a half atom already on its position
    from rietx.schemas import Structure
    from tests.test_site_twins_merged import _OFF, _ON, _PNMA, _phase
    return (_merge_findings(Structure(phases=[_phase(*_PNMA, _OFF, occ=1.0)]))
            + _merge_findings(Structure(phases=[_phase(*_PNMA, _ON, occ=0.5)])))


def _multiplicity_kept(y_returned: float) -> list:
    """The #1088 split pair, fitted general at y = 0.27, returned at ``y_returned``."""
    from rietx.crystallography.structure_factor import phase_orbit_split
    from rietx.refine import _multiplicity_kept_diagnostics
    from rietx.schemas import Structure
    from tests.test_site_multiplicity_kept import _toy
    split = [phase_orbit_split(_toy(0.27, occ=0.5))]
    return _multiplicity_kept_diagnostics(
        Structure(phases=[_toy(y_returned, occ=0.5)]), split)


def _renumbered(y: float, *, carry: bool) -> list:
    """O5 (Pnma 8d) set to ``y`` with z free, as a stage that freed it leaves
    the plan's free set, as ``set_values`` writes it.  A fix rides on the
    coordinate itself (WP-2341), so the plan's free path is what renumbers."""
    import rietx as rx
    from tests.test_site_twins_merged import INSTRUMENT, _o5
    structure = _pbso4()
    j = _o5(structure.phases[0])
    site = "phases.0.atoms.O5"
    ref = rx.Refinement(structure, INSTRUMENT, history=False)
    if carry:
        ref._free_paths = [f"{site}.dof.2"]
    ref.set_values({f"{site}.dof.1": y - structure.phases[0].atoms[j].y.value})
    return ref._twin_findings


def _dofs_renumbered_fires():
    return _renumbered(0.25004, carry=True)


def _dofs_renumbered_silent():
    # no constraint to carry, and a move that renumbers nothing
    return _renumbered(0.25004, carry=False) + _renumbered(0.3, carry=True)


def _screen_diagnostics(status: str, net: float | None) -> list:
    """extinction_diagnostics for a screen that ranked no class, at the
    given status and background-subtracted reference Rwp.  A stub carries only
    what the builder reads, so no fit runs."""
    from types import SimpleNamespace

    from rietx.indexing.diagnostics import extinction_diagnostics

    return extinction_diagnostics(SimpleNamespace(
        status=status, reference_rwp_net=net, perfect_fit_rwp_net=None,
        prefit_rwp=None, candidates=[],
        lattice_group="F m -3 m", system="cubic", centring="F",
        cell=(5.4311, 5.4311, 5.4311, 90.0, 90.0, 90.0), two_theta_range=(12.1, 60.0)))


def _screen_unreliable_fires() -> list:
    """The gate's own status, with the net Rwp past REFERENCE_NET_RWP_MAX."""
    return _screen_diagnostics("unreliable", 0.9)


def _screen_unreliable_silent() -> list:
    """A converged screen at a reference fit the gate passes, and a cancelled one."""
    return (_screen_diagnostics("converged", 0.02)
            + _screen_diagnostics("cancelled", None))


def _net_read(offset: float) -> list:
    """A pdCIF net column read through ``rx.read_pattern``, a 2000-count peak
    on a baseline of ``offset`` counts that the file calls background-subtracted."""
    import numpy as np

    import rietx as rx
    from tests.test_readers import _write_pdcif

    rng = np.random.default_rng(1806)
    tt = np.round(np.arange(10.0, 12.0, 0.01), 4)
    peak = 2000.0 * np.exp(-0.5 * ((tt - 11.0) / 0.03) ** 2)
    sig = np.sqrt(peak + 100.0)
    y = peak + offset + rng.normal(0.0, 1.0, tt.size) * sig
    found: list = []
    with tempfile.TemporaryDirectory() as tmp:
        p = _write_pdcif(pathlib.Path(tmp) / "net.cif", {
            "_pd_proc_2theta_corrected": tt.tolist(),
            "_pd_proc_ls_weight": (1.0 / sig ** 2).tolist(),
            "_pd_proc_intensity_net": y.tolist()})
        rx.read_pattern(p, diagnostics=found)
    return found


def _weight_read(weights: list[float]) -> list:
    """A pdCIF with a total column and ``weights`` through ``rx.read_pattern``."""
    import rietx as rx
    from tests.test_readers import _TT, _Y, _write_pdcif

    found: list = []
    with tempfile.TemporaryDirectory() as tmp:
        p = _write_pdcif(pathlib.Path(tmp) / "w.cif", {
            "_pd_proc_2theta_corrected": _TT, "_pd_proc_ls_weight": weights,
            "_pd_proc_intensity_total": _Y})
        rx.read_pattern(p, diagnostics=found)
    return found


def _weight_unusable_fires() -> list:
    """A weight column holding one negative entry."""
    from tests.test_readers import _W

    return _weight_read([-w if i == 2 else w for i, w in enumerate(_W)])


def _weight_esd_fires() -> list:
    """The same column holding √y, the esd of each count."""
    from tests.test_readers import _Y

    return _weight_read([y ** 0.5 for y in _Y])


def _weight_esd_silent() -> list:
    """The same column holding 1/σ²."""
    from tests.test_readers import _Y

    return _weight_read([1.0 / y for y in _Y])


def _weight_unusable_silent() -> list:
    """The same column, all positive: read as 1/σ²."""
    from tests.test_readers import _W

    return _weight_read(list(_W))



def _wide_read(width: int) -> list:
    """Fifty rows of 2θ, y and σ, then ``width`` − 3 more numbers a row, read
    (``test_readers.py``'s wide-file test, WP-2309 (a′))."""
    import rietx as rx

    found: list = []
    with tempfile.TemporaryDirectory() as tmp:
        p = pathlib.Path(tmp) / "wide.dat"
        p.write_text("".join(
            "\t".join([f"{10 + 0.1 * i:.2f}", f"{100 + i}", "10.0"]
                      + [f"{i}"] * (width - 3)) + "\n"
            for i in range(50)), encoding="utf-8", newline="\n")
        rx.read_pattern(p, diagnostics=found)
    return found


def _columns_ignored_fires() -> list:
    """Five numbers a row, the first three a scan."""
    return _wide_read(5)


def _columns_ignored_silent() -> list:
    """The same rows at three numbers, x, y and σ."""
    return _wide_read(3)


def _slit_read(key: str) -> list:
    """A ``.uxd`` range whose divergence slit is stated as ``key``."""
    import rietx as rx

    found: list = []
    with tempfile.TemporaryDirectory() as tmp:
        p = pathlib.Path(tmp) / "slit.uxd"
        p.write_text(f"_FILEVERSION=2\n_DRIVE='COUPLED'\n{key}\n_STEPTIME=1.0\n"
                     "_STEPSIZE=0.02\n_START=10.0\n_COUNTS\n 47 37 49 43\n",
                     encoding="utf-8", newline="\n")
        rx.read_pattern(p, diagnostics=found)
    return found


def _automatic_slit_fires() -> list:
    return _slit_read("_VARDIVERGENCE='V6'")


def _automatic_slit_silent() -> list:
    return _slit_read("_DIVERGENCE=0.5")


# ------------------------------------------------------------ the series and joint fit


def _parametric_range(w_slope: float) -> list:
    """``joint._parametric_range_diagnostics`` on a three-pattern table whose
    equation sets Caglioti W = 1e-3 + ``w_slope``·u over the ramp, never fitted
    (``tests/test_parametric_series.py``'s fixture)."""
    from rietx.joint import _parametric_range_diagnostics
    from rietx.params.multi import MultiParameterTable
    from tests.test_parametric_series import (
        _coords,
        _equation,
        _lab6_instruments,
        perturbed_inputs,
    )

    s, _ = perturbed_inputs()
    mt = MultiParameterTable(s, _lab6_instruments(3), coordinates=_coords(300.0, 400.0, 500.0),
                             parametric=[_equation(name="w", target="instrument.profile.w")])
    for t in mt.tables:
        t.entries[t._paths["vars.w_1"]].value = w_slope
        t.refresh_ties()
    return _parametric_range_diagnostics(mt)


def _parametric_range_fires() -> list:
    """A slope that drives W negative at the top of the ramp, under its floor."""
    return _parametric_range(-2e-3)


def _parametric_range_silent() -> list:
    """The declared start, and a slope that keeps W positive over the ramp."""
    return _parametric_range(0.0) + _parametric_range(-2e-4)


def _not_freed(freed: list[str]) -> list:
    """``VARIABLE_NOT_FREED``'s two builders, after one stage that freed ``freed``.

    The single fit's: ``vars.B`` sets two Biso by a linear tie and a formula, and
    ``vars.spare`` sets nothing.  The joint fit's: one declaration whose
    coefficients are ``vars.b_0`` and ``vars.b_1``."""
    from types import SimpleNamespace

    import rietx as rx
    from rietx.joint import _parametric_not_freed_diagnostics
    from rietx.refine import _variable_not_freed_diagnostics
    from rietx.schemas.parametric import ParametricCoefficient
    from rietx.schemas.results import StageResult
    from tests.test_schemas import make_lab6

    ref = rx.Refinement(make_lab6(), rx.Instrument.bragg_brentano(radiation="CuKa"))
    ref.add_variable("B", 0.5, vary=True)
    ref.add_variable("spare", 1.0, vary=True)
    ref.tie("phases.0.atoms.La.biso", "vars.B")
    ref.tie("phases.0.atoms.B.biso", expression="2 * B")
    stage = StageResult(name="s", status="converged", n_iterations=1, cost_initial=1.0,
                        cost_final=1.0, freed=freed)
    line = SimpleNamespace(name="b", target="phases.0.atoms.La.biso",
                           equation=SimpleNamespace(basis="polynomial"))
    rows = [ParametricCoefficient(equation="b", target=line.target, term=term,
                                  path=f"vars.b_{j}", value=0.4 * (1 - j), esd=None,
                                  vary=False, unit=None, reference=None)
            for j, term in enumerate(("1", "T"))]
    mtable = SimpleNamespace(parametric=[line], expressions=[], held_by=lambda path: None)
    return (_variable_not_freed_diagnostics([stage], ref._working_table())
            + _parametric_not_freed_diagnostics(mtable, rows, [stage]))


def _not_freed_fires() -> list:
    """No stage freed the variable or the coefficients."""
    return _not_freed([])


def _not_freed_silent() -> list:
    """A stage freed the variable and both coefficients."""
    return _not_freed(["vars.B", "vars.b_0", "vars.b_1"])


def _width_held(*held: dict[str, list[str]]) -> list:
    """``INSTRUMENT_WIDTH_HELD``'s builder on a two-stage plan whose stages held the
    instrument widths ``held`` names, the last entry the answer's stage
    (``tests/test_width_twin_hold.py``)."""
    from rietx.refine import _instrument_width_held_diagnostics
    from rietx.schemas.results import StageResult

    stages = [StageResult(name=f"s{k}", status="converged", n_iterations=1,
                          cost_initial=1.0, cost_final=1.0,
                          freed=["instrument.profile.y"] if not beside else [],
                          width_twins_held=beside)
              for k, beside in enumerate(held)]
    return _instrument_width_held_diagnostics(stages)


def _width_held_fires() -> list:
    """The last stage held Y against a free Lorentzian strain."""
    return _width_held({}, {"instrument.profile.y": ["phases.0.lor_strain"]})


def _width_held_silent() -> list:
    """No stage held a width; an earlier stage held one and the last did not;
    a result stored before the field."""
    return (_width_held({}, {})
            + _width_held({"instrument.profile.y": ["phases.0.lor_strain"]}, {})
            + _width_held({}, None))


def _wavelength_held(**source) -> list:
    """``WAVELENGTH_HELD``'s decision on a standard whose cell is as ``source`` says."""
    import rietx as rx
    from rietx.params.vector import ParameterTable
    from rietx.strategy.calibration import settle_wavelength

    structure = rx.Structure.from_standard("SRM 640g")
    structure.phases[0].cell.a.vary = source.get("cell")
    instrument = (rx.Instrument.bragg_brentano(radiation="CuKa") if source.get("tube")
                  else rx.Instrument.debye_scherrer(0.4124))
    note = settle_wavelength(rx.RefinementPlan.instrument_calibrate(),
                             ParameterTable(structure, instrument), instrument).note
    return [note] if note else []


def _wavelength_held_silent() -> list:
    """The cell fixed, and a tube's wavelength against an open cell."""
    return _wavelength_held(cell=False) + _wavelength_held(tube=True)


def _reseed(**escalation) -> list:
    """``SEQUENTIAL_RESEED``'s builder on one synthetic converged entry,
    escalated as ``escalation`` says."""
    from rietx.schemas.results import Statistics
    from rietx.schemas.sequential import SeriesEntry
    from rietx.sequential import _reseed_diagnostics

    entry = SeriesEntry(
        index=3, label="p3", x=3.0, status="converged",
        statistics=Statistics(rwp=0.10, rp=0.08, rexp=0.09, chi2=1.2, gof=1.1,
                              n_points=100, n_free_parameters=5), **escalation)
    return _reseed_diagnostics(entry)


def _reseed_fires() -> list:
    """The warm rungs diverged and the cold rung was kept."""
    return _reseed(rung="cold", reseeded=True, rwp_warm=0.6,
                   rungs_tried=["warm", "warm_staged", "cold"])


def _reseed_silent() -> list:
    """Fitted first time, and escalated to a warm rung that was kept: the chain
    is unbroken in both."""
    return (_reseed(rung="warm", rungs_tried=["warm"])
            + _reseed(rung="warm_staged", rwp_warm=0.6,
                      rungs_tried=["warm", "warm_staged"]))


def _path_chains(missing: int | None = None):
    """Two one-path chains over three patterns, the backward one lacking the
    pattern ``missing`` when it is given."""
    from rietx.schemas.results import RefinedParameter
    from rietx.schemas.sequential import SeriesEntry, SeriesResult

    def chain(skip):
        return SeriesResult(entries=[
            SeriesEntry(index=k, label=f"p{k}", parameters=[RefinedParameter(
                path="phases.0.cell.a", value=4.156 + 1e-4 * k, stderr=1e-5)])
            for k in range(3) if k != skip])

    return chain(None), chain(missing)


def _path_not_run_fires() -> list:
    """The comparison never ran: the builder ``fit`` calls for each way it
    cannot (a cancel on either chain, a backward chain that raised)."""
    from rietx.sequential import _path_check_not_run

    return [_path_check_not_run("the backward chain was cancelled on pattern 2 (p2)")]


def _path_not_run_silent() -> list:
    """The comparison ran, on the whole series and on part of it: what it
    reports is coverage at ``info``, never the warning."""
    from rietx.sequential import _direction_gaps

    whole = _direction_gaps(*_path_chains())[1]
    part = _direction_gaps(*_path_chains(missing=1))[1]
    return whole + part


def _unrecovered(status: str, *codes: str) -> list:
    """``SEQUENTIAL_UNRECOVERED``'s builder on one synthetic entry kept after
    every rung, ending ``status`` and carrying each of ``codes`` at the level
    a rejection needs (``error``) or, for a ``code`` spelled
    ``warning:CODE``, at warning."""
    from rietx.schemas.common import Diagnostic
    from rietx.schemas.results import Statistics
    from rietx.schemas.sequential import SeriesEntry
    from rietx.sequential import _unrecovered_diagnostics

    rows = []
    for code in codes:
        level, _, name = code.rpartition(":")
        rows.append(Diagnostic(level=level or "error", code=name, where=[],
                               message=""))
    entry = SeriesEntry(
        index=3, label="p3", x=3.0, status=status, rung="warm",
        rungs_tried=["warm", "warm_staged", "cold"], diagnostics=rows,
        statistics=Statistics(rwp=0.97, rp=0.9, rexp=0.04, chi2=1.2, gof=24.0,
                              n_points=100, n_free_parameters=5))
    return _unrecovered_diagnostics(entry)


def _unrecovered_fires() -> list:
    """Kept after every rung: diverged, or converged under an error-level
    code (WP-2003, C2 q5)."""
    return (_unrecovered("diverged")
            + _unrecovered("converged", "PATTERN_TOTAL_SCATTERING"))


def _strong_absorber(species: str) -> list:
    import rietx as rx
    from rietx.refine import _resonant_absorber_diagnostics
    from tests.test_neutron_cw import _one_species

    return _resonant_absorber_diagnostics(
        _one_species(species), rx.Instrument.constant_wavelength_neutron(1.5406))


def _unrecovered_silent() -> list:
    """Converged after the ladder with only warnings, and ``max_iter`` with
    none: neither is a rejected fit."""
    return (_unrecovered("converged", "warning:FLOOR_HIT")
            + _unrecovered("max_iter"))


def _onset_fires() -> list:
    """Verdicts that switch more than once: no single onset to quote."""
    from rietx.sequential import _moment_diagnostics
    from tests.test_magnetic_series import _INTERLEAVED, _verdicts

    return _moment_diagnostics(_verdicts(_INTERLEAVED))


def _onset_silent() -> list:
    """One clean 60 → 75 bracket, a moment supported everywhere, and that
    bracket beside a backward chain that gave no verdict: the bracket is
    ``info``, never the warning, and a check that could not run is not a
    reason to withhold it (#1411 item 8)."""
    from rietx.sequential import _moment_diagnostics
    from tests.test_magnetic_series import _BRACKETED, _EVERYWHERE, _fold_rows, _quiet, _verdicts

    return (_moment_diagnostics(_verdicts(_BRACKETED))
            + _moment_diagnostics(_verdicts(_EVERYWHERE))
            + _fold_rows(_verdicts(_BRACKETED), _quiet(None)))


def _unchecked_fires() -> list:
    """A clean forward bracket and a backward chain whose every fit diverged."""
    from tests.test_magnetic_series import _BRACKETED, _fold_rows, _quiet, _verdicts

    return _fold_rows(_verdicts(_BRACKETED), _quiet(None))


def _unchecked_silent() -> list:
    """The same bracket against a backward chain that agrees, and against one
    that disagrees: both chains judged, so the comparison ran."""
    from tests.test_magnetic_series import _BRACKETED, _EVERYWHERE, _fold_rows, _verdicts

    return (_fold_rows(_verdicts(_BRACKETED), _verdicts(_BRACKETED))
            + _fold_rows(_verdicts(_BRACKETED), _verdicts(_EVERYWHERE)))


def _hold_fires() -> list:
    """Two of five patterns unsupported."""
    from rietx.sequential import _moment_diagnostics
    from tests.test_magnetic_series import _BRACKETED, _verdicts

    return _moment_diagnostics(_verdicts(_BRACKETED))


def _hold_silent() -> list:
    """A moment supported everywhere, and a series whose every fit diverged:
    a pattern that gives no verdict is no held moment (#1411 item 1)."""
    from rietx.sequential import _moment_diagnostics
    from tests.test_magnetic_series import _EVERYWHERE, _quiet, _verdicts

    return (_moment_diagnostics(_verdicts(_EVERYWHERE))
            + _moment_diagnostics(_quiet(None)))


def _short_series(*, cancel_after_first: bool) -> list:
    """Two cheap patterns of ``tests/test_sequential.py``'s ramp, the chain
    cancelled once the first pattern's fit ends where ``cancel_after_first``,
    and otherwise carrying a token nobody sets (a recorded fit's shape)."""
    from rietx.optimize.cancel import CancelToken
    from rietx.sequential import SequentialRefinement
    from tests.test_sequential import _CHEAP, A0, RAMP, _simulate, _start_models

    patterns = [_simulate(A0 * (1 + RAMP * i), seed=700 + i) for i in range(2)]
    structure, ins = _start_models()
    token = CancelToken()

    def watch(event):
        if (cancel_after_first and event["kind"] == "fit_end"
                and event["data"]["series_index"] == 0):
            token.cancel()

    series = SequentialRefinement(structure, ins).fit(
        patterns, plan=_CHEAP, events=watch, cancel=token)
    return series.diagnostics


def _cancelled_fires() -> list:
    """The chain stopped after one of two patterns."""
    return _short_series(cancel_after_first=True)


def _cancelled_silent() -> list:
    """The same chain run to completion with its token unset."""
    return _short_series(cancel_after_first=False)


def _failed_series(fails) -> list:
    """Three patterns of ``tests/test_series_error_policy.py``'s chain, its
    middle pattern raising on the fits ``fails(n)`` selects (``n`` counting that
    pattern's fits from 1 across rungs), every other fit run for real."""
    import sys
    from unittest import mock

    import rietx.refine  # noqa: F401  (registers the module; see that test's fixture)
    from tests.test_refine_synthetic import TRUE_A
    from tests.test_series_error_policy import _make_pattern, _series

    patterns = [_make_pattern(TRUE_A + 0.0003 * i, noise_seed=100 + i) for i in range(3)]
    refine_mod = sys.modules["rietx.refine"]
    orig_fit = refine_mod.Refinement.fit
    calls = {"n": 0}

    def patched_fit(self, data, *args, **kwargs):
        if data is patterns[1]:
            calls["n"] += 1
            if fails(calls["n"]):
                raise ValueError("a stand-in for issue #224's refused enumeration")
        return orig_fit(self, data, *args, **kwargs)

    with mock.patch.object(refine_mod.Refinement, "fit", patched_fit):
        return _series().fit(patterns, on_error="carry", plan="mccusker_default").diagnostics


def _pattern_failed_fires() -> list:
    """Every rung of the middle pattern raised."""
    return _failed_series(lambda n: True)


def _pattern_failed_silent() -> list:
    """Its warm rungs raised and the cold rung rescued it: a raise the ladder
    recovered is ``SEQUENTIAL_RESEED``'s, not a failed pattern."""
    return _failed_series(lambda n: n <= 2)


def _windows_stale(axial_to: float | None) -> list:
    """The synthetic LaB₆ compiled at ``axial_sl`` 0.03, then measured at
    ``axial_to`` (``None``: where it compiled), through the record."""
    from rietx.model.forward import WINDOW_AREA_TOL, compile_model, window_loss
    from rietx.params.vector import ParameterTable
    from rietx.refine import _window_loss_diagnostics
    from rietx.schemas.results import StageResult
    from tests.test_refine_synthetic import perturbed_models, synthesize

    structure, ins = perturbed_models()
    ins.geometry.axial_sl.value = ins.geometry.axial_hl.value = 0.03
    model = compile_model(structure, ins, synthesize(),
                          window_area_tol=WINDOW_AREA_TOL, moving_paths=set())
    t = ParameterTable(structure, ins)
    if axial_to is not None:
        t.entries[t._paths["instrument.geometry.axial_sl"]].value = axial_to
        t.refresh_ties()
    loss = window_loss(model, t.decode(t.x0()))
    return _window_loss_diagnostics([StageResult(
        name="s", status="converged", n_iterations=1, cost_initial=1.0,
        cost_final=1.0, window_loss=loss)])


def _lebail_cap(*settled: bool | None) -> list:
    """``refine._lebail_cap_diagnostics`` on stages whose last partitions read
    ``settled``, in order."""
    from rietx.refine import _lebail_cap_diagnostics
    from rietx.schemas.results import StageResult

    return _lebail_cap_diagnostics([StageResult(
        name="s", status="converged", n_iterations=1, cost_initial=1.0, cost_final=1.0,
        lebail_cycles_run=[5, 5], lebail_settled=reading) for reading in settled])


def _lebail_settled_or_unasked() -> list:
    """Every state near the fault: settled, a fixed count, no stage at all, and
    a cap on an earlier stage, whose intensities the next solve moves."""
    return [*_lebail_cap(True), *_lebail_cap(None), *_lebail_cap(), *_lebail_cap(False, True)]


def _held_moment(plan: str, *, moment: bool = True) -> list:
    """``refine._held_moment_diagnostics`` on the #1081 synthetic child's
    start (moment 3.6 against 3.0 μ_B), read off the table before any stage,
    as ``fit`` reads it; ``moment=False`` drops every moment block."""
    from rietx import Instrument, Structure
    from rietx.params.vector import ParameterTable
    from rietx.refine import _held_moment_diagnostics
    from rietx.strategy.staged import resolve_plan
    from tests.test_magnetic_structural_preset import _start

    phase = _start()
    if not moment:
        for atom in phase.atoms:
            atom.moment = None
        phase.magnetic_symmetry = None
    structure = Structure(phases=[phase])
    table = ParameterTable(
        structure, Instrument.constant_wavelength_neutron(1.54, fwhm_deg=0.35))
    return _held_moment_diagnostics(resolve_plan(plan, "rietveld"), table,
                                    structure, "rietveld")


def _stale_structure(*, drift: bool):
    """The carbons of ``tests/test_planarity_restraints.py`` with the bond
    C1-C2 left out of the pair list, and the phase as the run started.
    ``drift`` walks C5 from 4.0 to 2.5 A of C3, past r0 from outside the
    list; without it C5 moves to 3.9 A, still outside, so the search runs and
    the bond the caller left out is all it could name."""
    from rietx.schemas.common import Parameter
    from rietx.schemas.structure import Structure
    from tests.test_planarity_restraints import _bonded_c

    start = _bonded_c(False).phases[0]
    ph = start.model_copy(update={"atoms": [
        *start.atoms[:4],
        start.atoms[4].model_copy(update={
            "y": Parameter(value=0.70 + (2.5 if drift else 3.9) / 12)})]})
    return Structure(phases=[ph]), [start]


def _body_unchecked_fires() -> list:
    """A chain body whose two torsions folded N1 onto O6 (1.50 A under a
    3.0 A minimum) while the anti-bump list held no row inside the body."""
    from rietx.refine import _body_contacts_unchecked_diagnostics
    from tests.test_one_sided_restraints import _chain_run

    return _body_contacts_unchecked_diagnostics(*_chain_run(-120.0, -120.0))


def _body_unchecked_silent() -> list:
    """The same chain with its torsions where they started, and the folded
    chain in a phase the run did not search (no anti-bump row at its start)."""
    from rietx.refine import _body_contacts_unchecked_diagnostics
    from tests.test_one_sided_restraints import _chain_run

    folded, _ = _chain_run(-120.0, -120.0)
    return (_body_contacts_unchecked_diagnostics(*_chain_run(0.0, 0.0))
            + _body_contacts_unchecked_diagnostics(folded, [None]))


def _stale_fires() -> list:
    """A contact that was outside r0 at the start and came inside it with no
    row restraining it."""
    from rietx.refine import _restraint_pairs_stale_diagnostics

    return _restraint_pairs_stale_diagnostics(*_stale_structure(drift=True))


def _stale_silent() -> list:
    """The same list where C5 moved but stayed outside r0: the bond the caller
    left out is inside r0 from the start, and is theirs."""
    from rietx.refine import _restraint_pairs_stale_diagnostics

    return _restraint_pairs_stale_diagnostics(*_stale_structure(drift=False))



def _linear_stale(occupancy: float) -> list:
    """A ratio row declared at Cu occupancy 1.0, read against a fit whose
    occupancy is ``occupancy`` (the shape of
    ``test_freeing_an_occupancy_the_coefficients_read_is_reported``)."""
    from rietx.refine import _linear_stale_diagnostics
    from rietx.schemas.common import Parameter as P
    from rietx.schemas.structure import Atom, Cell, LinearRestraint, Phase, Structure

    def fcc(name: str) -> Phase:
        return Phase(name=name, space_group="F m -3 m", cell=Cell.cubic(3.6),
                     atoms=[Atom(label=name, species=name, x=P(value=0.0),
                                 y=P(value=0.0), z=P(value=0.0), biso=P(value=0.5))],
                     scale=P(value=1.0, min=0.0))

    occ = "phases.0.atoms.Cu.occ"
    row = LinearRestraint(terms=[("phases.0.scale", 1.0), ("phases.1.scale", -1.0)],
                          sigma=0.01, occupancies={occ: 1.0})
    structure = Structure(phases=[fcc("Cu"), fcc("Ni")], restraints=[row])
    return _linear_stale_diagnostics(structure, {occ: occupancy})


def _restraint_dropped(mode: str, path: str) -> list:
    """One value row on ``path``, in a fit of ``mode`` that moved the cell edge
    and nothing else."""
    from rietx.refine import _restraints_not_applied_diagnostics
    from rietx.schemas.structure import ValueRestraint
    from tests.test_schemas import make_lab6

    structure = make_lab6()
    structure.phases[0].restraints = [ValueRestraint(path=path, target=4.157, sigma=1e-3)]
    return _restraints_not_applied_diagnostics(structure, mode, {"phases.0.cell.a"})


def _read_text_pattern(name: str, text: str) -> list:
    """``read_pattern``'s diagnostics for a text file, whether or not it is
    refused: the refusal appends its record before it raises."""
    from rietx.io.formats import TotalScatteringRefused
    from rietx.io.readers import read_pattern

    found: list = []
    with tempfile.TemporaryDirectory() as tmp:
        path = pathlib.Path(tmp) / name
        path.write_text(text, encoding="utf-8", newline="\n")
        try:
            read_pattern(path, diagnostics=found)
        except TotalScatteringRefused:
            pass
    return found


_TS_ROWS = "".join(f"{10.0 + 0.02 * i:.2f} {500 + i % 7}\n" for i in range(60))


def _total_scattering_fires() -> list:
    """Issue #192's case: one ``#L`` line labelling r against G(r)."""
    return _read_text_pattern("small.dat", "#L r(A) G(r)\n" + _TS_ROWS)


def _total_scattering_silent() -> list:
    """The same rows labelled 2θ by a SPEC ``#L`` line, and a ``.xy`` whose
    comment only mentions G(r): both are diffraction scans."""
    return (_read_text_pattern("spec.dat", "#L 2Theta  Detector\n" + _TS_ROWS)
            + _read_text_pattern("scan.xy", "# compare with the G(r) later\n" + _TS_ROWS))


def _stage_solve(*, nan_column: bool) -> list:
    """``STAGE_NOT_FINITE`` for one solve of the one-column cell of
    ``tests/test_issue_283_cell_bounds.py``.  ``nan_column`` makes every
    Jacobian after the first hold a NaN column, the case the nudged P 1 Le
    Bail fit reached (``tests/test_non_finite_stage.py``); without it the same
    solve runs to its end."""
    import numpy as np
    import pytest

    import rietx.optimize.least_squares as lsq
    from rietx.refine import _non_finite_diagnostic
    from tests.test_issue_283_cell_bounds import (
        _compile_alpha_only,
        _rhombohedral_boundary_cell,
    )

    structure = _rhombohedral_boundary_cell()
    structure.phases[0].cell.alpha.value = 119.0
    model, table = _compile_alpha_only(structure)
    real = lsq._jacobian_for

    def factory(*args, **kwargs):
        inner = real(*args, **kwargs)
        calls = [0]

        def jac(theta):
            j = np.array(inner(theta), dtype=np.float64)
            calls[0] += 1
            if calls[0] > 1:
                j[:, 0] = np.nan
            return j
        return jac

    with pytest.MonkeyPatch.context() as mp:
        if nan_column:
            mp.setattr(lsq, "_jacobian_for", factory)
        outcome = lsq.run_least_squares(model, table, max_iter=5)
    found = _non_finite_diagnostic("cell", outcome)
    return [] if found is None else [found]


def _site_glob(*turn_ons: list[str]) -> list:
    """``STAGE_PATH_NOT_FREE``'s site arm on LaB6 (``perturbed_models``), one
    stage per ``turn_on``.  La on 1a has no ``dof`` rows, so its ``dof.*``
    frees nothing (issue #896); B's ``dof.*`` frees its one row, a wildcard
    index is WP-1414's healthy miss, and a ``biso`` answers the ``adp.*``
    beside it."""
    from rietx.params.vector import ParameterTable
    from rietx.refine import _site_glob_diagnostics
    from rietx.strategy.staged import Stage
    from tests.test_refine_synthetic import perturbed_models

    table = ParameterTable(*perturbed_models())
    stages = [Stage(f"s{i}", ["phases.*.scale", *turn_on])
              for i, turn_on in enumerate(turn_ons)]
    return _site_glob_diagnostics(stages, table, {})


def _moduli(*rows: tuple[float, float | None]) -> list:
    """``moment_unsupported_diagnostics`` over free moduli of (value, esd)."""
    from rietx.report.magnetic import moment_unsupported_diagnostics
    from rietx.schemas.results import RefinedParameter

    return moment_unsupported_diagnostics([
        RefinedParameter(path=f"phases.0.atoms.Fe{i}.moment.dof0", value=value,
                         stderr=esd, vary=True)
        for i, (value, esd) in enumerate(rows)])


def _unsupported_fires() -> list:
    """#1075's repro 2 on its dead column, and a moment inside 3 esd (WP-2060)."""
    return _moduli((-8.5e-8, 1.7e4)) + _moduli((0.5, 0.2))


def _unsupported_silent() -> list:
    """A moment at 35 esd (Cr2WO6 at 4 K's ratio), a held one with no esd, and
    a non-moment row at 0."""
    from rietx.report.magnetic import moment_unsupported_diagnostics
    from rietx.schemas.results import RefinedParameter

    return (_moduli((2.45, 0.07), (3.5, None))
            + moment_unsupported_diagnostics([RefinedParameter(
                path="phases.0.gauss_size", value=0.0, stderr=1.0, vary=True)]))


def _flat_rotation_fit(truth: tuple, *moment: str) -> list:
    """``result.diagnostics`` of #599's rhombohedral fixture fitted from the
    start (3, 0.2, 0.2), freeing ``moment`` paths in the moment stage (all of
    them where none is named), so the stationary-angle round that reads the
    flat-rotation guard has run."""
    from tests.test_magnetic import _fit, _rh_stages, _rhombohedral

    start = _rhombohedral((3.0, 0.2, 0.2))
    # left to the plan (WP-2341), so the stage's own list of angles is what frees
    for name in ("crystalaxis_x", "crystalaxis_y", "crystalaxis_z"):
        getattr(start.atoms[0].moment, name).vary = None
    _, result = _fit(_rhombohedral(truth), start, stages=_rh_stages(*moment))
    return result.diagnostics


def _flat_rotation_fires() -> list:
    """#1576 Q6: the azimuth left out of the stage's plan, so the polar angle
    slides along a rotation the powder cannot see and stops 27.84 deg from
    [111]."""
    base = "phases.0.atoms.M.moment"
    return _flat_rotation_fit((1.5, 2.0, 3.0), f"{base}.dof0", f"{base}.dof1")


def _flat_rotation_silent() -> list:
    """The shipped plan frees every angle, so the hold turns the moment onto
    the axis's meridian and the guard reads the rotation as out of the free
    span, on a moment along [111]."""
    return _flat_rotation_fit((2.0, 2.0, 2.0))


def _minima_tied(gap: float, *, agree: bool = False) -> list:
    """``_minima_tie`` for two minima ``gap`` apart in ΔBIC at N_eff = 250
    (width 6): the two moduli exchanged, or with ``agree`` two stops within 3
    combined esds of each other on both sites."""
    import math

    from tests.test_pair_diagnostic_class import _tie

    if agree:
        found = _tie(("flat", 1000.0, {"Mn1": 3.500, "Mn2": 0.701}),
                     ("swap", 1000.1, {"Mn1": 3.494, "Mn2": 0.708}), esd=0.002)
    else:
        found = _tie(("flat", 1000.0, {"Mn1": 3.5, "Mn2": 0.7}),
                     ("Mn1 only, then released",
                      1000.0 * math.exp(gap / 250.0),
                      {"Mn1": 0.7, "Mn2": 3.5}))
    return [] if found is None else [found]


def _minima_tied_fires() -> list:
    """#1424: the exchanged pair 0.5 ΔBIC above the first, inside the width."""
    return _minima_tied(0.5)


def _minima_tied_silent() -> list:
    """The same pair just outside the width, and two stops that agree."""
    return _minima_tied(6.01) + _minima_tied(0.0, agree=True)


def _form_factor_range(lam: float) -> list:
    """``_form_factor_range_diagnostics`` of a FeF₂ (Fe²⁺) model compiled at λ
    over 2θ 10-140°; the reflection list reaches s = sin 70°/λ."""
    import numpy as np

    import rietx as rx
    from rietx.model.forward import compile_model
    from rietx.refine import _form_factor_range_diagnostics
    from tests.test_magnetic_form_factor_range import FEF2_CELL, _grid, _rutile

    tt = _grid()
    blank = rx.PatternData(two_theta=tt.tolist(), intensity=np.ones_like(tt).tolist())
    model = compile_model(rx.Structure(phases=[_rutile("Fe", "Fe2+", FEF2_CELL)]),
                          rx.Instrument.constant_wavelength_neutron(lam), blank,
                          mode="rietveld")
    return _form_factor_range_diagnostics(model)


def _ff_range_fires() -> list:
    """λ = 0.55 Å reaches s = 1.71 Å⁻¹, past Fe²⁺ ⟨j0⟩'s 1.5."""
    return _form_factor_range(0.55)


def _ff_range_silent() -> list:
    """λ = 0.7 Å stops at s = 1.34 Å⁻¹, inside the range, and λ = 2.4 Å far
    inside it."""
    return _form_factor_range(0.7) + _form_factor_range(2.4)


# ------------------------------------------------------------ the restraint compile


def _restraint_compile(*restraints) -> list:
    """``RESTRAINT_ON_FIXED_BODY_GEOMETRY`` from ``resolve_phase_restraints``
    on the bodies of ``tests/test_restraint_body_warning.py``, one restraint
    at a time: the warning arrives with the compiled restraints."""
    from rietx.crystallography.structure_factor import compile_phase_sites
    from rietx.model.restraints import resolve_phase_restraints
    from tests.test_restraint_body_warning import _phase

    found: list = []
    for r in restraints:
        phase = _phase([r])
        resolve_phase_restraints(phase, 0, compile_phase_sites(phase),
                                 phase.cell.lengths_angles(), found)
    return found


def _fixed_body_fires() -> list:
    """A bond inside a body with no torsion, and one no declared torsion splits."""
    from rietx.schemas.structure import BondRestraint

    return _restraint_compile(
        BondRestraint(atom_i="T0", atom_j="T1", target=1.2, sigma=0.01),
        BondRestraint(atom_i="K0", atom_j="K1", target=1.5, sigma=0.01))


def _fixed_body_silent() -> list:
    """A bond a torsion splits, one to a free atom, one across two bodies and
    one between two copies of the body."""
    from rietx.schemas.structure import BondRestraint

    return _restraint_compile(
        BondRestraint(atom_i="K0", atom_j="K3", target=3.0, sigma=0.01),
        BondRestraint(atom_i="Li", atom_j="K0", target=3.0, sigma=0.1),
        BondRestraint(atom_i="K0", atom_j="T0", target=3.0, sigma=0.1),
        BondRestraint(atom_i="K0", atom_j="K1", target=8.0, sigma=0.1,
                      symmetry_j="1_655"))


def _sigma_xye(sigma: list[float], **options) -> list:
    """Twelve points of an ``.xye`` whose σ column is ``sigma``, read."""
    from rietx.io.readers import read_pattern
    from tests.test_readers import write_xy

    tt = [10.0 + 0.02 * i for i in range(12)]
    y = [500.0 + i % 7 for i in range(12)]
    found: list = []
    with tempfile.TemporaryDirectory() as tmp:
        path = write_xy(pathlib.Path(tmp) / "s.xye", tt, y, sigma)
        read_pattern(path, diagnostics=found, **options)
    return found


_SIGMA_OK = [22.0 + i % 3 for i in range(12)]


def _sigma_nonpositive_fires() -> list:
    """One σ = 0 and one σ = −1 in an otherwise measured column."""
    return _sigma_xye([0.0 if i == 5 else (-1.0 if i == 7 else v)
                       for i, v in enumerate(_SIGMA_OK)])


def _sigma_nonpositive_silent() -> list:
    """Every σ positive; and the same σ ≤ 0 points read with the option that
    keeps them, which the caller asked for by name."""
    return (_sigma_xye(_SIGMA_OK)
            + _sigma_xye([0.0 if i == 5 else v for i, v in enumerate(_SIGMA_OK)],
                         nonpositive_sigma="poisson"))


# ------------------------------------------------------- the unstated geometry


def _geometry_diagnostics(*kinds: str) -> list:
    """``refine._geometry_unstated_diagnostics`` on the suite's LaB6 compiled
    under each geometry kind, never fitted: the code reads the compiled kind
    alone."""
    from rietx.model.forward import compile_model
    from rietx.refine import _geometry_unstated_diagnostics
    from rietx.schemas.instrument import Instrument
    from tests.test_data_support import _lab6, _sampled

    structure, _ = _lab6()
    data = _sampled(0.005, 2.5e-4)
    out: list = []
    for kind in kinds:
        instrument = {
            "unstated": lambda: Instrument(source=Instrument.bragg_brentano().source),
            "bragg_brentano": Instrument.bragg_brentano,
            "debye_scherrer": lambda: Instrument.debye_scherrer(wavelength=0.4139),
            "flat_plate_transmission": Instrument.flat_plate_transmission,
        }[kind]()
        model = compile_model(structure, instrument, data, mode="rietveld")
        out += _geometry_unstated_diagnostics(model)
    return out


def _geometry_unstated_fires() -> list:
    """A hand-built instrument, which states no geometry (WP-2015)."""
    return _geometry_diagnostics("unstated")


def _geometry_unstated_silent() -> list:
    """Each of the three presets, every one of which states its geometry."""
    return _geometry_diagnostics("bragg_brentano", "debye_scherrer",
                                 "flat_plate_transmission")


def _fixed_incidence_notes(scan_axis: str) -> list:
    """An .xrdml scan of 2θ alone, or of θ and 2θ together (WP-2425)."""
    import rietx as rx
    from tests.test_readers import write_xrdml

    found: list = []
    with tempfile.TemporaryDirectory() as tmp:
        rx.read_pattern(write_xrdml(pathlib.Path(tmp) / "s.xrdml", scan_axis=scan_axis),
                        diagnostics=found)
    return found


def _file_wavelength(stated: str) -> list:
    """A Cu Kα fit of a file that states ``stated`` Å (WP-2425)."""
    from tests.test_stated_facts import fitted

    return fitted("CuKa", metadata={"wavelength": stated}).diagnostics


def _polarization_fires() -> list:
    """A tube's Kα1 line alone at the preset's unpolarised K (WP-2425)."""
    from tests.test_stated_facts import fitted

    return fitted("CuKa1").diagnostics


def _polarization_silent() -> list:
    """The same beam with the crystal's K typed, and an unmonochromated doublet."""
    from tests.test_stated_facts import fitted

    return (fitted("CuKa1", polarization=0.559).diagnostics
            + fitted("CuKa").diagnostics)


def _not_counts_xy(y: list[float]) -> list:
    """Twelve points of an ``.xy`` with no σ column whose intensities are ``y``, read."""
    from rietx.io.readers import read_pattern
    from tests.test_readers import write_xy

    tt = [10.0 + 0.02 * i for i in range(12)]
    found: list = []
    with tempfile.TemporaryDirectory() as tmp:
        read_pattern(write_xy(pathlib.Path(tmp) / "n.xy", tt, y), diagnostics=found)
    return found


def _not_counts_fires() -> list:
    """A pattern normalised below one count, and one point below zero."""
    return (_not_counts_xy([(500.0 + i % 7) / 1000.0 for i in range(12)])
            + _not_counts_xy([-3.0 if i == 4 else 500.0 + i % 7 for i in range(12)]))


def _not_counts_silent() -> list:
    """Integer counts with a zero among them, and a column scaled by 1.37 that
    never drops below one: the floor binds on no value that is not a count."""
    return (_not_counts_xy([0.0 if i == 4 else 500.0 + i % 7 for i in range(12)])
            + _not_counts_xy([1.37 * (500.0 + i % 7) for i in range(12)]))


def _sub_poisson_reel(noise: bool) -> list:
    """The NeXus reader's diagnostics for every scan of the test reel, drawn
    as Poisson counts or left noise-free."""
    import pytest

    pytest.importorskip("h5py")
    from rietx.io.readers import read_pattern
    from tests.writers_hdf5 import reel, write_nexus

    found: list = []
    with tempfile.TemporaryDirectory() as tmp:
        tt, block = reel(n_scans=2, noise=noise)
        path = write_nexus(pathlib.Path(tmp) / "reel.nxs", tt, block)
        for scan in range(len(block)):
            read_pattern(path, scan=scan, diagnostics=found)
    return found


def _sub_poisson_fires() -> list:
    """A reel of whole numbers with no counting noise in it."""
    return _sub_poisson_reel(noise=False)


def _sub_poisson_silent() -> list:
    """The same reel drawn as Poisson counts."""
    return _sub_poisson_reel(noise=True)


def _pcr_limits(*limits: str) -> list:
    """The ``.pcr`` flags fixture with the given LINE-47 limits, built."""
    from rietx.io.projects.fullprof import read_fullprof_pcr, to_structure
    from tests.test_projects_fullprof import _RANGE
    from tests.test_projects_fullprof_flags import _file, _limit

    found: list = []
    for i, limit in enumerate(limits):
        with tempfile.TemporaryDirectory() as tmp:
            path = _file(pathlib.Path(tmp), f"l{i}.pcr", nre=1, trailing=_limit(*limit) + _RANGE)
            to_structure(read_fullprof_pcr(path), diagnostics=found)
    return found


def _binding_limit_fires() -> list:
    """The phase scale is 5.0, on its limit's upper end; a scale never maps."""
    return _pcr_limits((7, 1.0, 5.0))


def _binding_limit_silent() -> list:
    """The same scale inside its limit (info), and cell a = 5.0 on a limit
    that maps, so it is applied rather than reported."""
    return _pcr_limits((7, 1.0, 10.0), (5, 4.9, 5.0))


def _pcr_occ(full: str, printed: str) -> list:
    """``to_structure``'s diagnostics for the four-site phase with one site's
    ``full`` columns printed as ``printed``."""
    from rietx.io.projects.fullprof import read_fullprof_pcr, to_structure
    from tests.test_projects_fullprof import _PHASE_SITES, _pcr, _phase

    assert full in _PHASE_SITES
    sites = _PHASE_SITES.replace(full, printed, 1)
    found: list = []
    with tempfile.TemporaryDirectory() as tmp:
        path = _pcr(pathlib.Path(tmp), "occ.pcr", _phase(atoms=sites))
        to_structure(read_fullprof_pcr(path), diagnostics=found)
    return found


def _occ_unequal_fires() -> list:
    """Cr 0.4 % below the other sites, printed to five decimals."""
    return _pcr_occ("0.31111  0.21111   0.50000", "0.31111  0.21111   0.49800")


def _occ_unequal_silent() -> list:
    """O2 one unit off in the last printed place, which is rounding."""
    return _pcr_occ("0.36666  0.17777   1.00000", "0.36666  0.17777   0.99999")


# ------------------------------------------------- a flight-time bank's ordinate


def _gsas_bank(header: tuple[str, ...] = (), *, time_map: bool = False) -> list:
    """``read_pattern``'s diagnostics for a small GSAS flight-time bank, as
    ``tests/test_tof_intensity_basis.py`` writes one: a ``RALF`` ``FXYE`` bank,
    or a ``TIME_MAP`` ``ESD`` bank (a raw histogram by its bintype, #1980)."""
    import rietx as rx

    if time_map:
        rows = ["".join(f"{float(10 + j):8.1f}{float(1 + j):8.1f}"
                        for j in range(i, i + 5)) for i in range(0, 50, 5)]
        text = ("a synthetic TIME_MAP bank\n"
                "TIME_MAP    1    4    1 TIME_MAP  100\n"
                + "".join(f"{v:8d}" for v in (1, 20000, 10, 20490)) + "\n"
                "BANK   1  50 10 TIME_MAP  1 ESD\n" + "\n".join(rows) + "\n")
    else:
        rows = [f"{1000.0 * (1.002 ** i):15.5f}{10.0:15.5f}{1.0:10.5f}"
                for i in range(60)]
        text = ("a title line\n" + "".join(f"{h}\n" for h in header)
                + "BANK 1 60 60 RALF    35328      141    35328 0.00400 FXYE\n"
                + "\n".join(rows) + "\n")
    found: list = []
    with tempfile.TemporaryDirectory() as tmp:
        path = pathlib.Path(tmp) / "bank.gss"
        path.write_text(text, encoding="utf-8", newline="\n")
        rx.read_pattern(str(path), diagnostics=found)
    return found


def _basis_unknown_fires() -> list:
    """A bare ``RALF`` ``FXYE`` bank: nothing says counts or density."""
    return _gsas_bank()


def _basis_unknown_silent() -> list:
    """The same bank under Mantid's bin-width header, and a raw ``TIME_MAP``
    ``ESD`` histogram: each declares counts."""
    return (_gsas_bank(("# File generated by Mantid:", "# Instrument: GEM",
                        "# with Y multiplied by the bin widths."))
            + _gsas_bank(time_map=True))


# ------------------------------------------------------- the TOPAS bank build


def _topas_tof_flags(flag: str) -> list:
    """``to_tof_refinement``'s diagnostics for the synthetic TOPAS bank of
    ``tests/test_projects_topas_tof.py``, its ``TOF_PV`` width and fraction
    carrying ``flag`` (``@`` refines them, ``!`` holds them)."""
    from rietx.io.projects import topas_tof
    from rietx.io.projects.topas import read_topas_inp
    from tests.test_projects_topas_tof import _HEAD, _PHASE, _SHAPE

    shape = _SHAPE.replace("TOF_PV(@, 50, @, 0.3", f"TOF_PV({flag}, 50, {flag}, 0.3")
    found: list = []
    with tempfile.TemporaryDirectory() as tmp:
        path = pathlib.Path(tmp) / "tof.inp"
        path.write_text(_HEAD + _PHASE + shape, encoding="utf-8", newline="\n")
        topas_tof.to_tof_refinement(read_topas_inp(path), dataset=0,
                                    two_theta_bank_deg=90.0, diagnostics=found)
    return found


def _topas_edit(edit: str) -> list:
    """``read_topas_inp``'s diagnostics for the synthetic file of
    ``tests/test_projects_topas.py``, a B factor resting on a parameter that
    ``edit`` changes."""
    from rietx.io.projects.topas import read_topas_inp
    from tests.test_projects_topas import _EQ_PHASE

    text = f"prm !w 0.5\n{edit}\n" + _EQ_PHASE.format(
        cell="a 3.9", a="beq 0.45", b="beq = w;: 0", ox="0", occ="1")
    found: list = []
    with tempfile.TemporaryDirectory() as tmp:
        path = pathlib.Path(tmp) / "edit.inp"
        path.write_text(text, encoding="utf-8", newline="\n")
        read_topas_inp(path, diagnostics=found)
    return found


# ------------------------------------------------------------ peak equations


def _peak_width(q: float) -> list:
    """The width guard on brucite whose Gaussian variance equation is
    ``q/cos(theta)^2`` beside a positive Lorentzian one, through the reader's
    converter."""
    from rietx.strategy.staged import check_peak_width_positive
    from tests.test_peak_equations import _compiled, _eq, _instrument
    from tests.test_stephens import brucite

    phase = brucite(peak_equations=[
        _eq("gauss_fwhm_squared", "q/cos(theta)^2", q=q),
        _eq("lor_fwhm", "y*tan(theta)", y=0.02)])
    model, table = _compiled([phase], _instrument())
    return _guard(nonpositive_peak_width=check_peak_width_positive(table, model))


def _peak_width_fires() -> list:
    """A negative variance term larger than the instrument's own Γ_G²."""
    return _peak_width(-0.01)


def _peak_width_silent() -> list:
    """A negative term the instrument's width still covers, and a positive one."""
    return _peak_width(-2e-4) + _peak_width(2e-3)


def _peak_eq_shared(mo: bool, per_histogram: list,
                    expression: str = "w*tan(theta)") -> list:
    """The sharing note for brucite's ``expression`` over a Cu pattern and a
    second pattern, at Mo Kα or at Cu again."""
    from rietx.params.multi import SharingMap
    from tests.test_peak_equations import (
        _eq,
        _instrument,
        _mo,
        _shared_across_wavelengths,
    )

    cu = _instrument()
    other = _mo(cu) if mo else cu.model_copy(deep=True)
    return _shared_across_wavelengths(
        [_eq("lor_fwhm", expression, w=0.02)], [cu, other],
        sharing=SharingMap(per_histogram=per_histogram))


def _peak_eq_shared_fires() -> list:
    """One shared coefficient across Cu and Mo patterns."""
    return _peak_eq_shared(True, [])


def _peak_eq_shared_silent() -> list:
    """Two Cu patterns sharing it, Cu and Mo patterns each with its own, and
    Cu and Mo patterns sharing it in an equation that reads ``wavelength``."""
    return (_peak_eq_shared(False, [])
            + _peak_eq_shared(True, ["phases.*.peak_equations.*"])
            + _peak_eq_shared(True, [], "w*wavelength/cos(theta)"))


def _qpa_factor(p: float, unmeasured: list) -> list:
    """The QPA note for brucite carrying ``if(l == 0, 1, p)`` beside rocksalt."""
    from rietx.refine import _qpa_intensity_factor_diagnostics
    from rietx.schemas.structure import Structure
    from tests.test_peak_equations import _compiled, _eq, _instrument, _rocksalt
    from tests.test_stephens import brucite

    phases = [brucite(peak_equations=[_eq("intensity_factor", "if(l == 0, 1, p)", p=p)]),
              _rocksalt()]
    phases[1].scale.value = 1e-3
    model, table = _compiled(phases, _instrument())
    values = table.decode(table.x0())
    return _qpa_intensity_factor_diagnostics(Structure(phases=phases), values, model,
                                             unmeasured, lambda path: path)


def _qpa_factor_fires() -> list:
    """Two measured phases, one with a factor from 0.7 to 1."""
    return _qpa_factor(0.7, [])


def _qpa_factor_silent() -> list:
    """The same factor with the other phase unmeasured, whose fraction is 1
    whatever the factor."""
    return _qpa_factor(0.7, [1])


# ------------------------------------------------------------ the low-angle asymmetry


def _low_angle(ref, res) -> list:
    """``low_angle_asymmetry_findings`` on a fitted model, read at its answer
    (``tests/test_low_angle_asymmetry.py`` reads the line shifts the same way)."""
    from rietx.report.magnetic import low_angle_asymmetry_findings

    return low_angle_asymmetry_findings(ref._model, ref._answer["values"])


def _low_angle_fires() -> list:
    """CrSBr's child with an axial asymmetry the start model lacks: the lowest
    lines the data sees are magnetic-only."""
    from tests import test_low_angle_asymmetry as T

    return _low_angle(*T._fit(T._truth(T.ASYMMETRY)))


def _low_angle_silent() -> list:
    """The same data cut above 12°, where the lowest line is nuclear, and the
    paramagnetic pattern fitted with no moment."""
    import rietx as rx
    from tests import _synthetic_crsbr as G
    from tests import test_low_angle_asymmetry as T

    nuc = rx.Refinement(rx.Structure(phases=[G.nuclear_phase()]), G.instrument())
    res = nuc.fit(G.pattern("paramagnetic"), plan=rx.RefinementPlan(stages=[rx.Stage(
        "nuclear", ["phases.*.scale", "instrument.background.c*"])]))
    return (_low_angle(*T._fit(T._truth(T.ASYMMETRY), limits=(12.0, 130.0)))
            + _low_angle(nuc, res))


# ------------------------------------------------------------ a nested comparison


def _comparison(status_r: str, status_f: str, chi2_r: float, chi2_f: float) -> list:
    """``COMPARISON_UNCONVERGED`` on a nested pair, as ``compare_freed``,
    ``predict_then_verify`` and ``rigid_body_misfit`` build it: the ordering
    read off each fit's last ``cost_final``, then the diagnostic.  Stub
    results stand in for the two fits, which take seconds each in
    ``tests/test_compare_freed.py``'s #1685 fixture."""
    from types import SimpleNamespace as NS

    from rietx.report.layer2 import _chi2_ordered, _comparison_unconverged

    def fit(status, chi2):
        return NS(status=status, stages=[NS(cost_final=0.5 * chi2)])

    restricted, full = fit(status_r, chi2_r), fit(status_f, chi2_f)
    found = _comparison_unconverged(
        restricted.status, full.status, chi2_r, chi2_f,
        _chi2_ordered(restricted, full), where=["phases.0.atoms.La.biso"])
    return [] if found is None else [found]


def _comparison_fires() -> list:
    """#1685's budget stop, 4365 above the restricted cost; a converged
    fuller fit just past the margin of 2; a short restricted fit."""
    return (_comparison("converged", "max_iter", 5886.2, 10251.4)
            + _comparison("converged", "converged", 5886.2, 5888.201)
            + _comparison("max_iter", "converged", 5886.2, 5800.0))


def _comparison_silent() -> list:
    """Both converged: the fuller fit below, level, or just inside the margin."""
    return (_comparison("converged", "converged", 5886.2, 5622.1)
            + _comparison("converged", "converged", 5886.2, 5886.2)
            + _comparison("converged", "converged", 5886.2, 5888.199))


# ---------------------------------------------------- the indexing volume caveats
def _volume_diagnostics(volume: float, volume_max: float | None) -> list:
    """``candidate_diagnostics`` for a cubic candidate of ``volume`` Å³, its
    caveats written by ``consensus.caveats_for`` against ``volume_max``."""
    from rietx.indexing.consensus import caveats_for
    from rietx.indexing.diagnostics import candidate_diagnostics
    from rietx.schemas.indexing import CellCandidate

    a = volume ** (1 / 3)
    cand = CellCandidate(cell=(a, a, a, 90.0, 90.0, 90.0), cell_esd=(1e-5,) * 6,
                         system="cubic", centring="P", volume=volume,
                         found_by=["svd"])
    cand.confidence_caveats = caveats_for(
        cand, engines_run=["svd"], panel_disagrees=False, validated=False,
        search_complete={"cubic": True}, shift_allowance_assumed=False,
        volume_max=volume_max)
    return candidate_diagnostics(cand)


def _short_list(n: int) -> list:
    """``assess_peak_list``'s diagnostics for a list of ``n`` usable lines."""
    import numpy as np

    from rietx.indexing.quality import assess_peak_list
    from rietx.schemas.indexing import PeakList

    return assess_peak_list(PeakList.from_positions(
        np.linspace(20.0, 60.0, n), 1.5405929)).diagnostics


def _coarse_list(esd: float) -> list:
    """``assess_peak_list``'s diagnostics for forty lines of measured σ ``esd``."""
    import numpy as np

    from rietx.indexing.quality import assess_peak_list
    from rietx.schemas.indexing import PeakList

    peaks = PeakList.from_positions(np.linspace(15.0, 130.0, 40), 1.5405929,
                                    two_theta_esd=esd)
    return assess_peak_list(peaks.model_copy(update={"source": "fitted"})).diagnostics


def _assumed_sigma(source: str) -> list:
    """``assumed_sigma_diagnostics`` for one list under each ``source``."""
    from rietx.indexing.diagnostics import assumed_sigma_diagnostics
    from rietx.schemas.indexing import PeakList

    peaks = PeakList.from_positions([21.4, 30.4, 37.4], 1.5405929)
    return assumed_sigma_diagnostics(peaks.model_copy(update={"source": source}))


def _volume_small_fires() -> list:
    return _volume_diagnostics(10.0, None)


def _volume_large_fires() -> list:
    return _volume_diagnostics(80.0, 40.0)


def _volume_silent() -> list:
    """On the floor, and just inside 1.5 times the estimate."""
    return _volume_diagnostics(15.0, None) + _volume_diagnostics(59.0, 40.0)


# ------------------------------------------------- the joint fit over banks (T-5)
class _BankStub:
    """The fields ``report.tof_banks`` reads off a compiled bank, and no more."""

    axis = "tof"
    phases = ()

    def __init__(self, y_obs, sigma, windows=()):
        import numpy as np

        self.y_obs = np.asarray(y_obs, dtype=np.float64)
        self.sigma = np.asarray(sigma, dtype=np.float64)
        self.n_points = len(self.y_obs)
        self.flat_windows = list(windows)


def _misfit(red0: float, red1: float) -> list:
    import numpy as np

    from rietx.report.tof_banks import misfit_above_others

    n = 1000
    models = [_BankStub(np.full(n, np.sqrt(red)), np.ones(n)) for red in (red0, red1)]
    return misfit_above_others(models, [np.zeros(n), np.zeros(n)], [np.zeros(n), np.zeros(n)],
                            [5, 5], [1.0, 1.0])


def _sigma_scatter(ratio: float) -> list:
    import numpy as np

    from rietx.report.tof_banks import sigma_suspect

    rng = np.random.default_rng(7)
    n = 4000
    model = _BankStub(100.0 + ratio * 10.0 * rng.standard_normal(n), np.full(n, 10.0))
    return sigma_suspect(0, model, np.full(n, 100.0), measured=True)


class _Source:
    def __init__(self, angle):
        self.two_theta_bank_deg = angle
        self.kind = "neutron_tof"


class _Ins:
    def __init__(self, angle):
        self.source = _Source(angle)


class _Table:
    def __init__(self, free, angles):
        self.free_paths = free
        self.moving_paths = free
        self.instruments = [_Ins(a) for a in angles]
        self.n_shared = 1


def _reference(free_bank: int) -> list:
    from rietx.report.tof_banks import reference_not_highest

    models = [_BankStub([0.0], [1.0]), _BankStub([0.0], [1.0])]
    free = ["phases.0.cell.a", f"pattern.{free_bank}.instrument.source.difc"]
    return reference_not_highest(models, _Table(free, (90.0, 150.0)))


def _strain_face(on_face: bool) -> list:
    """Synthetic brucite's Stephens findings at the truth: with its l⁴
    pattern at zero the 00l reflections sit on the cone's face and that
    column's esd is the floor's; at the full truth no reflection is there."""
    import importlib
    from types import SimpleNamespace

    from tests.test_stephens import _L4_ROW, _brucite_coef, _face_state, _single_ratios

    coef = _brucite_coef(600.0)
    if on_face:
        coef[_L4_ROW] = 0.0
    model, table, jacobian, x, fun, stderr = _face_state(coef)
    ratios = _single_ratios(model, table, jacobian, x, fun, stderr)
    build = importlib.import_module("rietx.refine")._strain_face_diagnostics
    return build("strain", SimpleNamespace(face_esd_ratios=ratios), table.column_reach())


# ------------------------------------------- WP-2006's tier-3 rows (Rulings 16-17)


def _exp_flags(*, narrow: bool) -> list:
    """``write_gsas_exp``'s diagnostics for the hexagonal fixture, with a cell
    angle and one site's z held against the rest of their GSAS groups when
    ``narrow``."""
    import rietx as rx
    from tests.test_projects_gsas import _hexagonal

    structure = _hexagonal()
    if narrow:
        phase = structure.phases[0]
        phase.cell.alpha.vary = False
        phase.atoms[0].z.vary = False
    found: list = []
    with tempfile.TemporaryDirectory() as tmp:
        rx.write_gsas_exp(structure, pathlib.Path(tmp) / "out.EXP", diagnostics=found)
    return found


def _rows_dropped_fires() -> list:
    """A numeric header row (the detector table's values) above the data."""
    from tests.test_readers_robust import _HEADER_ROW_XY

    return _read_text_pattern("header_row.xy", _HEADER_ROW_XY)


def _rows_dropped_silent() -> list:
    """The same file without that row: its text header lines are no data row."""
    from tests.test_readers_robust import _HEADER_ROW_XY

    text = _HEADER_ROW_XY.replace("  0    1    0    1    5.0   50.0\n", "")
    return _read_text_pattern("header_row.xy", text)


def _fewer_points(declared: int) -> list:
    """Three rows of a ``.chi`` whose fourth line declares ``declared`` points."""
    return _read_text_pattern("cut.chi", (
        f"i.tif\n2-Theta\nIntensity\n {declared}\n"
        " 1.00e+01 1.00e+02\n 1.01e+01 1.10e+02\n 1.02e+01 1.20e+02\n"))


def _recipe_background(drop: tuple[str, ...], refine: bool) -> list:
    """The LaB6 recipe with ``drop`` taken out of its background block."""
    import json

    from rietx.io.recipe import read_recipe

    path = ROOT / "tests" / "data" / "powderline" / "example_LaB6" / "input.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    cheb = doc["payload"]["background"]["chebyshev"]
    cheb["refine_flag"] = refine
    for key in drop:
        del cheb[key]
    return read_recipe(doc).diagnostics


def _recipe_background_silent() -> list:
    """Coefficients stated and held; and none stated, but refined."""
    return (_recipe_background((), False)
            + _recipe_background(("coefficients",), True))


def _recipe_hump(sigma_centideg: float | None) -> list:
    """The LaB6 recipe's diagnostics, its background peak's Gaussian σ set to
    ``sigma_centideg`` (``None`` leaves the committed 1000, a 23.5° FWHM on a
    14° range)."""
    import copy
    import json

    from rietx.io.recipe import read_recipe

    path = ROOT / "tests" / "data" / "powderline" / "example_LaB6" / "input.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    if sigma_centideg is not None:
        doc = copy.deepcopy(doc)
        doc["payload"]["background"]["single_peaks"]["pv_gaussian_sigma"][0][0] = (
            sigma_centideg)
    return list(read_recipe(doc).diagnostics)


def _hump_silent() -> list:
    """The same peak at σ = 100 centideg, a 2.35° FWHM inside the range, and the
    DRX_33 recipe, which declares no peak."""
    from rietx.io.recipe import read_recipe

    drx = ROOT / "tests" / "data" / "powderline" / "example_DRX_33" / "input.json"
    return _recipe_hump(100.0) + list(read_recipe(drx).diagnostics)


def _recipe_wavelength(*angstrom: float) -> list:
    """The LaB6 recipe's diagnostics at each wavelength."""
    import json

    from rietx.io.recipe import read_recipe

    path = ROOT / "tests" / "data" / "powderline" / "example_LaB6" / "input.json"
    found: list = []
    for lam in angstrom:
        doc = json.loads(path.read_text(encoding="utf-8"))
        instrument = doc["payload"]["instrument"]
        instrument["initialization"][0]["Lam"] = [lam, lam, False]
        instrument["parameterization"]["wavelength"] = [lam, False, None, None]
        found += read_recipe(doc).diagnostics
    return found


# ------------------------------------------------------------- the k-search


@functools.lru_cache(maxsize=1)
def _ksearch_grid():
    """The 1/16 grid on ``tests/test_indexing_ksearch.py``'s Pnma, positions
    precomputed, so each pair pays for the scores alone."""
    from rietx.indexing.kvector import kgrid_positions, kgrid_strata
    from tests.test_indexing_ksearch import PNMA

    return kgrid_positions(PNMA, kgrid_strata("P n m a", denominator=16))


def _ksearch(peaks, **kw) -> list:
    """``search_kvector``'s diagnostics on that grid at the test's radius and
    nuclear width."""
    from rietx.indexing.ksearch import search_kvector
    from tests.test_indexing_ksearch import FWHM, PNMA, RADIUS

    kw.setdefault("strata", _ksearch_grid())
    return list(search_kvector(peaks, PNMA, RADIUS, nuclear_fwhm=FWHM, **kw).diagnostics)


def _ksearch_planted(n: int):
    from tests.test_indexing_ksearch import K_LINE16, PNMA, _planted

    return _planted(PNMA, K_LINE16, n, 0)


def _at_chance_fires() -> list:
    """Four random peaks off the nuclear windows: nothing clears the bound."""
    from tests.test_indexing_ksearch import PNMA, _random_off_nuclear

    return _ksearch(_random_off_nuclear(PNMA, 4, 0))


def _at_chance_silent() -> list:
    """Ten clean satellites of a planted line k: the top row clears the bound."""
    return _ksearch(_ksearch_planted(10))


def _few_peaks_fires() -> list:
    """Two satellites of the planted k: the top matches both and cannot clear."""
    return _ksearch(_ksearch_planted(2))


def _few_peaks_silent() -> list:
    """Ten satellites of it, which clear."""
    return _ksearch(_ksearch_planted(10))


def _unconfirmed_fires() -> list:
    """Ten clean satellites of a planted line k: the top row clears the bound."""
    return _ksearch(_ksearch_planted(10))


def _unconfirmed_silent() -> list:
    """Four random peaks, which clear nothing, and a list the windows sort out
    whole, which scores nothing."""
    return _at_chance_fires() + _no_peaks_kept_fires()


def _no_peaks_kept_fires() -> list:
    """Six peaks 0.01° off nuclear lines (a k = 0 residue): all sorted out."""
    from tests.test_indexing_ksearch import PNMA, _nuclear

    return _ksearch(_nuclear(PNMA)[3:9] + 0.01)


def _no_peaks_kept_silent() -> list:
    """Satellites of a planted k off the windows, that clear and that do not."""
    return _ksearch(_ksearch_planted(10)) + _ksearch(_ksearch_planted(2))


def _ksearch_cut(reads: int) -> list:
    """The planted list on the 1/8 grid under a budget whose token turns after
    ``reads`` readings (one per block of k)."""
    from rietx.indexing.engines import Budget
    from rietx.indexing.kvector import kgrid_strata
    from tests.test_indexing_ksearch import _FlipAfter

    return _ksearch(_ksearch_planted(8), strata=kgrid_strata("P n m a", denominator=8),
                    budget=Budget(3600.0, cancel=_FlipAfter(reads)))


def _cut_fires() -> list:
    """A budget that runs out after three blocks."""
    return _ksearch_cut(3)


def _cut_silent() -> list:
    """A budget that never runs out, and a caller's own restriction to three
    strata, which is a restriction rather than a cut."""
    from rietx.indexing.kvector import kgrid_strata

    return (_ksearch_cut(10 ** 6)
            + _ksearch(_ksearch_planted(8), budget="full",
                       strata=kgrid_strata("P n m a", denominator=8)[:3]))


def _crowded_peaks():
    import numpy as np

    from tests.test_indexing_ksearch import FWHM, PNMA, _nuclear

    nuc = _nuclear(PNMA)
    rng = np.random.default_rng(11)
    near = np.sort(nuc[rng.choice(len(nuc), 30, replace=False)]
                   + rng.choice([-1, 1], 30) * FWHM * rng.uniform(1.05, 1.6, 30))
    return near[(near > 10.0) & (near < 140.0)]


def _crowded_fires() -> list:
    """Peaks placed just outside the windows, as a profile misfit leaves them."""
    return _ksearch(_crowded_peaks())


def _crowded_silent() -> list:
    """Ten clean satellites, and peaks drawn at random off the windows."""
    from tests.test_indexing_ksearch import PNMA, _random_off_nuclear

    return _ksearch(_ksearch_planted(10)) + _ksearch(_random_off_nuclear(PNMA, 12, 3))

def _export_changed_fires() -> list:
    """An exact Voigt, which the .pcr states as the TCH pseudo-Voigt."""
    from rietx.io.projects.fullprof import from_structure
    from tests.test_projects_fullprof import _cubic, _xray

    inst = _xray(1.54)
    inst.profile.shape = "voigt"
    out: list = []
    from_structure(_cubic("Mn"), instrument=inst, diagnostics=out, strict=False)
    return out


def _export_changed_silent() -> list:
    """The same model at a state FullProf states exactly: the TCHZ shape, and a
    displacement, transparency and polarisation it writes in its own terms."""
    from rietx.io.projects.fullprof import from_structure
    from tests.test_projects_fullprof import _cubic, _xray

    inst = _xray(1.54)
    inst.geometry.sample_displacement.value = 0.1
    inst.geometry.sample_transparency.value = 0.002
    inst.source.polarization.value = 0.9
    out: list = []
    from_structure(_cubic("Mn"), instrument=inst, diagnostics=out, strict=False)
    return out


def _import_correction(ratio: float) -> list:
    """A .EXP whose March-Dollase ratio is ``ratio``; 1 is no orientation at all."""
    from rietx.io.projects import gsas

    model = gsas.read_gsas_exp(pathlib.Path(__file__).parent / "data" / "FAP.EXP")
    [(key, hap)] = model.hap.items()
    hap = dataclasses.replace(
        hap, preferred_orientation=((ratio, (0.0, 0.0, 1.0), False, 0),))
    out: list = []
    gsas.to_structure(dataclasses.replace(model, hap={key: hap}), diagnostics=out)
    return out


def _export_not_written_fires() -> list:
    """A default (Chebyshev) background, which the .pcr replaces by a flat one."""
    from rietx.io.projects.fullprof import from_structure
    from tests.test_projects_fullprof import _cubic, _xray

    out: list = []
    from_structure(_cubic("Mn"), instrument=_xray(1.54), diagnostics=out)
    return out


def _export_not_written_silent() -> list:
    """Points the user placed, which the .pcr states, and a phase with every
    histogram term at its off state, which the .EXP loses nothing of."""
    import rietx as rx
    from rietx.io.projects import fullprof, gsas
    from tests.test_projects_fullprof import _cubic, _xray

    inst = _xray(1.54)
    inst.background = rx.BackgroundManual(
        two_theta=[10.0, 100.0], curve="linear",
        heights=[rx.Parameter(value=9.0), rx.Parameter(value=8.0)])
    out: list = []
    fullprof.from_structure(_cubic("Mn"), instrument=inst, diagnostics=out)
    gsas.from_structure(_cubic("Mn"), diagnostics=out)
    return out


# ------------------------------------------------- the manual background (WP-2382)


def _held_points(raise_by: float) -> list:
    """``refine._background_point_diagnostics`` on the synthetic broad-peak
    LaB6 of ``tests/test_background_manual.py``, every height held on the
    true background times ``raise_by``, read at the true model."""
    import numpy as np

    from rietx.model.forward import compile_model
    from rietx.params.vector import ParameterTable
    from rietx.refine import _background_point_diagnostics
    from rietx.schemas.instrument import BackgroundManual
    from rietx.schemas.structure import Structure
    from tests.test_background_manual import (
        BROAD,
        TT,
        _instrument,
        _phase,
        _simulate,
        _true_background,
    )

    data, k = _simulate(BROAD)
    xs = list(np.linspace(TT[0], TT[-1], 12))
    hs = list(raise_by * np.interp(xs, TT, _true_background()))
    structure = Structure(phases=[_phase(BROAD)])
    structure.phases[0].scale.value = k
    ins = _instrument(BackgroundManual.from_points(xs, hs))
    table = ParameterTable(structure, ins)
    assert len(table.set_held([f"instrument.background.h{i}" for i in range(12)],
                              True)) == 12
    model = compile_model(structure, ins, data)
    y_calc = model.evaluate(table.decode(table.x0()))
    return _background_point_diagnostics(model, table, y_calc)


def _point_above_fires() -> list:
    """Held 20 % above the true background: the curve sits above the data."""
    return _held_points(1.2)


def _point_above_silent() -> list:
    """Held on the true background: every reading is noise."""
    return _held_points(1.0)


# ------------------------------------------------------- the modulation schema

def _modulation_codes(build) -> list:
    """The codes a ``Phase.modulation`` refusal names: each is a ``ValueError``
    whose message opens with its code (``schemas.modulation._refused``)."""
    import re
    from types import SimpleNamespace

    try:
        build()
    except ValueError as exc:
        return [SimpleNamespace(code=c)
                for c in re.findall(r"\b(MODULATION_[A-Z0-9_]+):", str(exc))]
    return []


def _mvec():
    from rietx.schemas.common import Parameter
    from rietx.schemas.modulation import ModulationVector

    return ModulationVector(line="(0,0,γ)", qz=Parameter(value=0.31, vary=True))


def _mod(n=1):
    from rietx.schemas.modulation import Modulation

    return Modulation(vectors=[_mvec()] * n, satellite_orders=(1,))


def _mod_phase(k=None):
    import rietx as rx

    P = rx.Parameter
    return rx.Phase(
        name="M", space_group="P m m m",
        cell=rx.Cell(a=P(value=4.0), b=P(value=5.0), c=P(value=6.0), alpha=P(value=90.0),
                     beta=P(value=90.0), gamma=P(value=90.0)),
        atoms=[rx.Atom(label="Ti", species="Ti", x=P(value=0.0), y=P(value=0.0),
                       z=P(value=0.0))],
        propagation_vector=k, modulation=_mod())


def _distortion_totals_at(*vectors) -> list:
    """``distortion_totals``' diagnostics on the hexagonal P 1 child at each amplitude vector."""
    from types import SimpleNamespace

    import rietx as rx
    from rietx.report.distortion import distortion_totals
    from tests.test_mode_pairing import _p1_hexagonal

    phase, amps, _ = _p1_hexagonal(0.04, -0.04)
    found: list = []
    for vector in vectors:
        values = {f"phases.0.distortion_modes.modes.{i}.amplitude": float(a)
                  for i, a in enumerate(vector(phase, amps))}
        distortion_totals(SimpleNamespace(_paths={}), None, rx.Structure(phases=[phase]), values,
                          diagnostics=found)
    return found


def _reading_undecided_fires() -> list:
    """Twenty times the amplitudes: each atom is equally near two images, neither of them its own."""
    return _distortion_totals_at(lambda phase, amps: 20.0 * amps)


def _reading_undecided_silent() -> list:
    """The same direction before the tie (16 times), and the same crystal on the offered vector."""
    from rietx.crystallography.representation.distortion import fitted_reading

    return _distortion_totals_at(
        lambda phase, amps: 16.0 * amps,
        lambda phase, amps: fitted_reading(phase, 20.0 * amps).unsettled.amplitudes)


# --------------------------------------------------- the fit codes (WP-2004)


@functools.cache
def _standard(key: str) -> tuple:
    """A bundled standard's fit as ``rietx compare`` runs it: the ordinary fit
    a warning must leave alone.  Tuples, so no pair can edit a shared list."""
    from rietx import Refinement
    from rietx.viz import compare

    inputs = compare.STANDARD_BY_KEY[key].build(compare.default_data_dir())
    ref = Refinement(inputs.structure, inputs.instrument, history=False)
    return tuple(ref.fit(inputs.data, plan=inputs.plan, telemetry=False,
                         two_theta_limits=inputs.two_theta_limits).diagnostics)


def _ordinary() -> list:
    """The SRM 660c LaB6 fit's own findings, 2 s once per worker."""
    return list(_standard("srm660c"))


def _stage(name: str = "s", **fields):
    from rietx.schemas.results import StageResult

    given = {"status": "converged", "n_iterations": 1, "cost_initial": 1.0,
             "cost_final": 1.0, **fields}
    return StageResult(name=name, **given)


def _absorption(**geometry) -> list:
    """``_absorption_diagnostics`` on a capillary's record, µR = 0.4 unless
    ``geometry`` says otherwise."""
    from types import SimpleNamespace

    from rietx.refine import _absorption_diagnostics

    record = {"method": "rouse_cylinder", "skipped": None, "out_of_range": False,
              "mu_r": 0.4, **geometry}
    return _absorption_diagnostics(SimpleNamespace(**record))


def _rutile_adps(u12: float) -> list:
    """Rutile's titanium tensor at U11 = U22 = 0.006 Å² with U12 = ``u12``."""
    from rietx import Instrument
    from rietx.params.vector import ParameterTable
    from rietx.strategy.staged import check_adp_positive_definite
    from tests.test_aniso_adp import make_aniso_rutile

    structure = make_aniso_rutile(u_ti=(0.006, 0.006, 0.005, u12, 0.0, 0.0))
    table = ParameterTable(structure, Instrument.debye_scherrer(wavelength=1.5406))
    return _guard(nonpositive_adps=check_adp_positive_definite(table))


def _biso_at(value: float) -> list:
    """LaB6 with its boron's B at ``value`` Å², compiled and never fitted."""
    from rietx.strategy.staged import check_biso_negative
    from tests.test_walking_bounds import _state

    table, model = _state()
    table.entries[table._paths["phases.0.atoms.B.biso"]].value = value
    return _guard(negative_biso=check_biso_negative(table, model))


def _brindley(radii) -> list:
    """LaB6 and fluorite at CuKα with these particle radii in µm."""
    from rietx.optimize.qpa import microabsorption_diagnostics
    from tests.test_qpa import _two_phase_decoded

    structure, values, compute_qpa = _two_phase_decoded(radii)
    return microabsorption_diagnostics(
        compute_qpa(structure, values, wavelength=1.5406), structure)


def _cell_reset(factor: float) -> list:
    """``reset_cell_runaway`` where a stage took one phase's a to ``factor``
    times its start."""
    from rietx import Refinement
    from rietx.refine import _cell_runaway_diagnostic, reset_cell_runaway
    from tests.test_cell_runaway_safety import _degenerate_pair

    ref = Refinement(*_degenerate_pair(5e-4), history=False)
    table = ref._prepare_table(restore=False)
    table.set_vary(["phases.1.cell.a"], True)
    start = table.decode(table.x0())
    table.entries[table._paths["phases.1.cell.a"]].value *= factor
    found = _cell_runaway_diagnostic(reset_cell_runaway(table, start))
    return [] if found is None else [found]


def _discarded(third) -> list:
    """Five random columns, the last replaced by ``third`` of the first two."""
    from rietx.strategy.staged import check_discarded_directions
    from tests.test_discarded_direction import _jac

    jac = _jac()
    jac[:, 4] = third(jac)
    return _guard(discarded_directions=check_discarded_directions(
        jac, [f"phases.0.atoms.O{i}.biso" for i in range(5)], []))


def _covariance(error: str | None) -> list:
    from types import SimpleNamespace

    from rietx.refine import _covariance_diagnostics

    return _covariance_diagnostics(
        "closing", SimpleNamespace(covariance_error=error, status="converged"),
        answer=True)


def _support_ratio(ratio: float) -> list:
    """``ratio`` overlap-corrected observations per free structural parameter."""
    import numpy as np

    from rietx.refine import _data_support_diagnostics
    from rietx.schemas.results import DataSupport
    from tests.test_data_support import _compiled, _lab6

    model, _values = _compiled(*_lab6(), np.arange(3.0, 26.0, 0.005))
    return _data_support_diagnostics(DataSupport(
        n_unique_reflections=20, n_effective_observations=ratio * 4,
        n_structural_parameters=4, observations_per_parameter=5.0,
        effective_observations_per_parameter=ratio), model)


def _pair_at(rho: float) -> list:
    """Two free columns whose correlation is ``rho``."""
    from tests.test_walking_bounds import _guard_with

    return _guard(flat_directions=_guard_with(rho)[0].flat_directions)


def _polar_origin(tied: bool) -> list:
    """Zincite's two z coordinates, both following one variable or free."""
    from rietx import Instrument, Refinement, Structure
    from tests.test_floating_origin import _tied_to_one_variable, _zno

    ref = Refinement(Structure(phases=[_zno()]),
                     Instrument.bragg_brentano(radiation="CuKa"), history=False)
    if tied:
        _tied_to_one_variable(ref)
    return ref.hold_floating_origin()


def _parametric_form(statistic: float) -> list:
    """One declared equation whose score test reads ``statistic`` against 45.0."""
    from types import SimpleNamespace

    from rietx.joint import _parametric_form_diagnostics
    from rietx.schemas.parametric import ParametricFormTest
    from tests.test_parametric_series import _two_readings

    tied, _ = _two_readings(statistic, 0.01, statistic, 0.01)
    mt = SimpleNamespace(expressions=[], parametric=[
        SimpleNamespace(name="a", paths=["vars.a_0"])])
    return _parametric_form_diagnostics(mt, [ParametricFormTest(
        equation="a", target="phases.0.cell.a", n_patterns=33, n_subset=33,
        rejected=tied.rejected, tied=tied, others_freed=None, provisional_on=[])],
        None)


def _parametric_unseen(blind: frozenset[int]) -> list:
    """An equation over ten patterns, ``blind`` of which do not see its phase."""
    from types import SimpleNamespace

    from rietx.joint import _parametric_unseen_diagnostics

    equation = SimpleNamespace(name="a", target="phases.1.cell.a", patterns=range(10))
    return _parametric_unseen_diagnostics(
        SimpleNamespace(parametric=[equation], expressions=[]), {"a": blind})


def _phase_support(sigmas: float, **stage) -> list:
    """Four phases, iron's scale ``sigmas`` counting-noise esds from zero."""
    import numpy as np

    from rietx.refine import _phase_support_diagnostics
    from tests.test_scale_b_ridge import FE_SCALE, START_SCALES, _models

    structure, _ = _models(START_SCALES)
    return _phase_support_diagnostics(
        np.array([50.0, 50.0, 50.0, sigmas]), np.array([5, 5, 5, 3]), (25.0, 90.0),
        [FE_SCALE], structure, [_stage(**stage)])


def _qpa_of(scales: tuple[float, float], blind: tuple[str, ...] = ()) -> list:
    """The fractions of LaB6 and fluorite at these scales: whether they can be
    formed, and whether every scale they divide by has an esd."""
    from rietx.optimize.qpa import compute_qpa
    from rietx.refine import _qpa_esd_unavailable_diagnostics, _qpa_unavailable_diagnostics
    from tests.test_qpa import _two_phase_decoded

    structure, values, _ = _two_phase_decoded([None, None])
    values = values | {f"phases.{i}.scale": s for i, s in enumerate(scales)}
    if compute_qpa(structure, values, None) is None:
        return _qpa_unavailable_diagnostics(structure, values)
    return (_qpa_esd_unavailable_diagnostics(structure, values, list(blind), str)
            if blind else [])


def _resolution_law(**uvw) -> list:
    from rietx.strategy.staged import check_resolution_positive
    from tests.test_walking_bounds import _state

    table, model = _state(**uvw)
    return _guard(nonpositive_resolution=check_resolution_positive(table, model))


def _roughness(block, structure=None, freed: bool = True) -> list:
    from rietx.refine import _roughness_regime_diagnostics
    from tests.test_surface_roughness import _lab6_bb

    model, values = _lab6_bb(block, two_theta_min=7.0, structure=structure)
    return _roughness_regime_diagnostics(
        model, values, ["instrument.geometry.surface_roughness.b"] if freed else [])


def _scale_b(held: bool) -> list:
    """Iron with one reflection in range: a stage that held its B, and one that
    asked and held nothing."""
    from rietx.model.forward import compile_model
    from rietx.params.vector import ParameterTable
    from rietx.refine import _scale_b_ridge_diagnostics
    from tests.test_scale_b_ridge import FE, FE_B, START_SCALES, TT, _models

    structure, instrument = _models(START_SCALES)
    table = ParameterTable(structure, instrument)
    model = compile_model(structure, instrument, _flat(TT), mode="rietveld")
    fields = ({"held": [FE_B], "scale_b_held": {FE: 1e-12}} if held
              else {"scale_b_held": {}})
    return _scale_b_ridge_diagnostics([model], [table.decode(table.x0())],
                                      structure, [_stage(**fields)])


def _flat(tt):
    """A pattern of zeros on the grid ``tt``, for a model that is only compiled."""
    from rietx import PatternData

    return PatternData(two_theta=list(map(float, tt)), intensity=[0.0] * len(tt))


def _rigid_body(blind: tuple[str, ...]) -> list:
    """A body's free DOFs, of which the fit measured all but ``blind``."""
    from rietx.params.vector import ParameterTable
    from rietx.refine import _rigid_body_unsupported
    from tests.test_rigid_body import BODY_GLOBS, INS, _blind_body

    table = ParameterTable(_blind_body(), INS)
    table.set_vary(BODY_GLOBS, True)
    esds = {p: 1e-3 for p in table.free_paths if not p.endswith(blind)}
    return _rigid_body_unsupported(table, esds)


def _stephens(factor: float) -> list:
    """Brucite's strain coefficients, isotropic but for the l⁴ term's
    ``factor``."""
    from rietx.strategy.staged import check_stephens_positive
    from tests.test_stephens import _L4_ROW, _brucite_coef, _compiled, _strain_from_coef

    coef = _brucite_coef(600.0)
    coef[_L4_ROW] *= factor
    model, table = _compiled(_strain_from_coef(coef, vary=False))
    return _guard(nonpositive_strain=check_stephens_positive(table, model))


def _texture(c2_0: float) -> list:
    """An order-2 pole density 1 + c·P₂(cos φ): positive over the sphere for
    −1 < c < 2 in the density's own units."""
    import numpy as np

    from rietx import Instrument, Parameter, Structure
    from rietx.model.forward import compile_model
    from rietx.params.vector import ParameterTable
    from rietx.schemas.structure import SphericalHarmonicTexture
    from rietx.strategy.staged import check_texture_positive
    from tests.test_texture import _RECOVERY, _recovery_phase

    space_group, cell, _ = _RECOVERY["6/mmm"]
    phase = _recovery_phase(space_group, cell, {}, vary=False).model_copy(update={
        "texture": SphericalHarmonicTexture(order=2, coefficients={
            "c2_0": Parameter(value=c2_0)})})
    structure, instrument = Structure(phases=[phase]), Instrument.bragg_brentano()
    model = compile_model(structure, instrument, _flat(np.arange(10.0, 120.0, 0.05)),
                          mode="rietveld")
    return _guard(nonpositive_texture=check_texture_positive(
        ParameterTable(structure, instrument), model))


def _budget(*statuses: str) -> list:
    from rietx.refine import _max_iter_diagnostics

    return _max_iter_diagnostics([_stage(f"s{i}", status=s)
                                  for i, s in enumerate(statuses)])


def _asked_for(*paths: str) -> list:
    """A stage whose literal ``turn_on`` names matched no parameter."""
    from rietx import Instrument
    from rietx.params.vector import ParameterTable
    from rietx.refine import _unknown_path_diagnostics
    from tests.test_schemas import make_lab6

    instrument = Instrument.debye_scherrer(wavelength=0.4139)
    table = ParameterTable(make_lab6(), instrument)
    known = [e.path for e in table.entries]
    return _unknown_path_diagnostics(
        [_stage(unknown_paths=[p for p in paths if p not in known])], known, instrument)


def _suortti(a: float, b: float):
    from rietx import Parameter
    from rietx.schemas import RoughnessSuortti

    return RoughnessSuortti(a=Parameter(value=a, min=0.0, max=1.0),
                            b=Parameter(value=b, min=0.0, max=5.0))


def _pitschke(tau: float) -> list:
    """Pitschke's roughness on a 10 Å cell, whose first line is at 8.8°."""
    from rietx import Parameter
    from rietx.schemas import RoughnessPitschke
    from tests.test_surface_roughness import _big_cell_structure

    return _roughness(RoughnessPitschke(
        c=Parameter(value=1.0, min=0.0, max=4.0),
        tau=Parameter(value=tau, min=0.0, max=0.3)), _big_cell_structure())


def _limit(active: int, cos: float) -> list:
    """A width on a caller's lower limit of 1e-6: held there by the driver
    (``active`` −1), or resting there with nothing pressing it."""
    return _guard(at_bounds=_floor_findings(1e-6, 1e-6, cos=cos, active=active))



def _pcr_rhombohedral_fires() -> list:
    """Corundum on rhombohedral axes, which a .pcr can only state as hexagonal."""
    import rietx as rx
    from rietx.io.projects.fullprof import from_structure
    from tests.test_projects_fullprof import _corundum_type

    out: list = []
    from_structure(rx.Structure(phases=[_corundum_type("R -3 c:R", 5.4226, 55.2757)]),
                   diagnostics=out)
    return out


def _pcr_rhombohedral_silent() -> list:
    """The same lattice already on hexagonal axes."""
    import rietx as rx
    from rietx.crystallography.symmetry import restate_in_hexagonal_axes
    from rietx.io.projects.fullprof import from_structure
    from tests.test_projects_fullprof import _corundum_type

    phase, _ = restate_in_hexagonal_axes(
        _corundum_type("R -3 c:R", 5.4226, 55.2757), "FullProf")
    out: list = []
    from_structure(rx.Structure(phases=[phase]), diagnostics=out)
    return out


def _phase_cif(r: float) -> list:
    """The GSAS-II phase CIF's report for a spinel with March-Dollase ``r``."""
    import rietx as rx
    from rietx.io.projects.gsas2 import write_gsas2_phase_cif
    from rietx.schemas.structure import PreferredOrientation
    from tests.test_projects_gsas2 import _spinel

    structure = _spinel()
    structure.phases[0].preferred_orientation = PreferredOrientation(
        axis=(1, 1, 1), r=rx.Parameter(value=r, min=0.1))
    structure.phases[0].extinction = rx.Parameter(value=0.0, min=0.0)
    out: list = []
    with tempfile.TemporaryDirectory() as tmp:
        write_gsas2_phase_cif(structure, pathlib.Path(tmp) / "p.cif", diagnostics=out)
    return out


def _phase_cif_fires() -> list:
    return _phase_cif(0.8)


def _phase_cif_silent() -> list:
    """r = 1 and an extinction of zero, which change no intensity."""
    return _phase_cif(1.0)


def _instprm(**geometry: float) -> list:
    """``from_instrument_gsas2``'s report for a calibration with every width
    freed, which no ``.instprm`` states and nothing here says."""
    from rietx.io.instrument_profile import from_instrument_gsas2
    from tests.test_gsas2_instprm import _calibrated

    inst = _calibrated()
    inst.profile.u.vary = True
    for name, value in geometry.items():
        getattr(inst.geometry, name).value = value
    out: list = []
    from_instrument_gsas2(inst, diagnostics=out)
    return out


def _instprm_lost_fires() -> list:
    return _instprm(sample_displacement=0.01)


def _instprm_lost_silent() -> list:
    return _instprm()


def _instprm_axial_fires() -> list:
    return _instprm(axial_sl=0.03, axial_hl=0.01)


def _instprm_axial_silent() -> list:
    return _instprm(axial_sl=0.02, axial_hl=0.02)


def _read_instprm(text: str) -> list:
    from rietx.io.instrument_profile import read_gsas2_instprm

    found: list = []
    with tempfile.TemporaryDirectory() as tmp:
        path = pathlib.Path(tmp) / "bank.instprm"
        path.write_text("#GSAS-II instrument parameter file; do not add/delete items!\n"
                        + text, encoding="utf-8", newline="\n")
        read_gsas2_instprm(path, diagnostics=found)
    return found


_INSTPRM_ITEMS = ("Type:PXC\nLam:1.5405\nZero:0.0\nPolariz.:0.7\nU:2.0\nV:-2.0\n"
                  "W:5.0\nX:0.0\nY:0.0\n")


def _instprm_omits_fires() -> list:
    """No ``SH/L``, which GSAS-II always writes."""
    return _read_instprm(_INSTPRM_ITEMS)


def _instprm_omits_silent() -> list:
    """``SH/L`` stated, and ``Z``, ``Azimuth`` and ``Bank`` left out, none of
    which reaches a parameter here."""
    return _read_instprm(_INSTPRM_ITEMS + "SH/L:0.002\n")


def _prm_lost(displacement: float) -> list:
    import rietx as rx
    from rietx.io.instrument_profile import from_instrument

    inst = rx.Instrument.bragg_brentano()
    inst.profile.u.vary = True
    inst.geometry.sample_displacement.value = displacement
    out: list = []
    from_instrument(inst, diagnostics=out)
    return out


def _prm_lost_fires() -> list:
    return _prm_lost(0.05)


def _prm_lost_silent() -> list:
    """An ordinary flat plate with a free width: no .prm states either fact,
    and neither is this instrument's loss."""
    return _prm_lost(0.0)


def _read_written(name: str, write, **options) -> list:
    """What ``read_pattern`` says of the file ``write(path)`` makes."""
    from rietx.io.readers import read_pattern

    found: list = []
    with tempfile.TemporaryDirectory() as tmp:
        path = pathlib.Path(tmp) / name
        write(path)
        read_pattern(path, diagnostics=found, **options)
    return found


def _ras_counts(divisor: float) -> list:
    """Counts divided by ``divisor`` under a "counts" label, with no time."""
    from tests.test_readers import write_ras

    rows = [(f"{10 + 0.02 * i:.5f}", f"{(400 + 37 * i) / divisor:.4f}", "1.0")
            for i in range(12)]
    return _read_written("scan.ras", lambda p: write_ras(p, rows))


def _chi_axis(label: str) -> list:
    from tests.test_readers import write_chi

    return _read_written("s.chi", lambda p: write_chi(p, label, [1.0, 2.0], [1.0, 2.0]))


def _xy_from(start: float) -> list:
    from tests.test_readers import write_xy

    tt = [start + 0.5 * i for i in range(12)]
    return _read_written("s.xy", lambda p: write_xy(p, tt, [500.0 + i for i in range(12)]))


def _rasx_attenuator(*factors: float) -> list:
    from tests.test_readers import write_rasx

    rows = [(10.0 + 0.02 * i, 5.0 + i, f) for i, f in enumerate(factors)]
    return _read_written("attn.rasx", lambda p: write_rasx(p, [{"rows": rows}]))


def _rasx_attenuator_silent() -> list:
    """No attenuator, and one that is in for the whole scan."""
    return _rasx_attenuator(1.0, 1.0, 1.0) + _rasx_attenuator(10.0, 10.0, 10.0)


def _cif_beta(beta: float) -> list:
    """An orthorhombic phase whose file prints ``beta``."""
    from tests.test_robustness_external import ORTHO_CIF

    return _read_cif(ORTHO_CIF.format(beta=beta))


def _topas_read(text: str) -> list:
    """``read_topas_inp``'s diagnostics for ``text``."""
    from rietx.io.projects.topas import read_topas_inp

    found: list = []
    with tempfile.TemporaryDirectory() as tmp:
        path = pathlib.Path(tmp) / "s.inp"
        path.write_text(text, encoding="utf-8", newline="\n")
        read_topas_inp(path, diagnostics=found)
    return found


def _topas_plain(extra: str = "") -> list:
    from tests.test_projects_topas import _PLAIN

    return _topas_read(_PLAIN + extra)


def _topas_features_silent() -> list:
    """A peak shape, a size, a zero error and the ``num_posns`` TOPAS writes back,
    which every refined file states and rietx fits or derives for itself."""
    from tests.test_projects_topas import _ONE_PHASE, _XDD

    return (_topas_read(_XDD + "Zero_Error(@, 0.01)\n" + _ONE_PHASE
                        + "CS_L(csl, 150)\n")
            + _topas_plain("TCHZ_Peak_Type(@, 0, @, 0, @, 0.01, @, 0, @, 0.05, @, 0)\n")
            + _topas_read(_ONE_PHASE.replace("x 0 y", "num_posns 1 x 0 y")))


def _topas_cell(space_group: str) -> list:
    """``b`` copied from ``a`` in the file, under ``space_group``."""
    from tests.test_projects_topas import _cell_of

    with tempfile.TemporaryDirectory() as tmp:
        return _cell_of(pathlib.Path(tmp), "tie.inp", "",
                        "a @ 5.0\nb = Get(a);\nc @ 7.0\nal 90 be 90 ga 90",
                        sg=space_group)[1]


def _topas_runs(runs: int) -> list:
    """A phase scale inside a ``Run_Number`` branch, in a file of ``runs`` runs."""
    return _topas_read(f"num_runs = {runs};\n"
                       "#if (Run_Number == 0)\nprm s 1\n#endif\n"
                       'str\nphase_name "A"\nspace_group "P1"\na 4.0\n'
                       "site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n")


def _topas_written(extinction: float) -> list:
    """``write_topas_inp``'s report for a phase with this extinction."""
    import rietx as rx
    from rietx.io.projects.topas import from_structure
    from tests.test_projects_topas import _cubic_al

    structure = _cubic_al()
    structure.phases[0].extinction = rx.Parameter(value=extinction, min=0.0)
    out: list = []
    from_structure(structure, diagnostics=out)
    return out


def _pcr_built(**phase) -> list:
    """What building a one-phase ``.pcr`` says, ``phase`` going to ``_phase``."""
    from rietx.io.projects.fullprof import read_fullprof_pcr, to_structure
    from tests.test_projects_fullprof import _pcr, _phase

    found: list = []
    with tempfile.TemporaryDirectory() as tmp:
        path = _pcr(pathlib.Path(tmp), "p.pcr", _phase(**phase))
        to_structure(read_fullprof_pcr(path), diagnostics=found)
    return found


def _pcr_one_site(sg: str, x: float, occ: float) -> list:
    """One site, under a symbol with two origin settings or with one."""
    line = (f"Cu1    CU      {x:.5f}  {x:.5f}  {x:.5f}  0.35000   {occ:.5f}"
            "   0   0   0    1\n"
            "                  0.00     0.00     0.00     0.00      0.00")
    cell = "   8.068200   8.068200   8.068200  90.000000  90.000000  90.000000"
    return _pcr_built(nat=1, sg=sg, atoms=line, cell=cell)


def _pcr_instrument(s_l: str) -> list:
    """What reading a neutron pattern whose phase states this ``S_L`` says, its
    background points covering the file's range."""
    from rietx.io.projects.fullprof import read_fullprof_pcr, to_instrument
    from tests.fullprof_npr7 import joint_file
    from tests.test_projects_fullprof_instrument import _neutron, _points

    found: list = []
    asym = f"0.0 0.0 0.0 0.0 0.0 0.0 {s_l} 0.00000"
    with tempfile.TemporaryDirectory() as tmp:
        path = joint_file(pathlib.Path(tmp),
                          asym={(1, "PbSO4"): asym}, edit=_points())
        to_instrument(read_fullprof_pcr(path), _neutron(), dataset=0,
                      diagnostics=found)
    return found


def _gpx_instrument(**sample: float) -> list:
    """What reading a flat plate's instrument from a ``.gpx`` whose sample
    parameters state these says."""
    import rietx as rx
    from rietx.io.projects.gsas2 import to_instrument
    from tests.test_projects_gsas2_instrument import _plate

    found: list = []
    with tempfile.TemporaryDirectory() as tmp:
        to_instrument(_plate(pathlib.Path(tmp), **sample),
                      rx.Instrument.bragg_brentano(), diagnostics=found)
    return found


def _pcr_shared_biso() -> list:
    from tests.test_projects_fullprof import _SHARED_BISO_SITES

    return _pcr_built(atoms=_SHARED_BISO_SITES)


def _gpx(*trees) -> list:
    """What reading and building each ``.gpx`` tree says, read and build in one list."""
    from rietx.io.projects.gsas2 import read_gsas2_gpx, to_structure
    from tests.test_projects_gsas2 import _write_gpx

    found: list = []
    with tempfile.TemporaryDirectory() as tmp:
        for i, tree in enumerate(trees):
            path = _write_gpx(pathlib.Path(tmp) / f"t{i}.gpx", tree)
            to_structure(read_gsas2_gpx(path, diagnostics=found), diagnostics=found)
    return found


def _gpx_restrained(rows: int, use: bool = True) -> list:
    from tests.test_projects_gsas2 import _restrained

    return _restrained(Bond={"wtFactor": 1.0, "Bonds": [["a", "b", 1.9, 0.01]] * rows,
                             "Use": use})


def _gpx_textured(symbol: str, order: int, value: float) -> list:
    from tests.test_projects_gsas2 import _sh, _textured_project

    return _textured_project(symbol, (4.0, 4.0, 4.0, 90.0, 90.0, 90.0), {
        "PWDR a.xye": ("Bragg-Brentano", _sh(order, {"C(2,0)": value}))})


def _gpx_file(name: str) -> list:
    from rietx.io.projects.gsas2 import read_gsas2_gpx

    found: list = []
    read_gsas2_gpx(ROOT / "tests" / "data" / name, diagnostics=found)
    return found


def _exp_overflow() -> list:
    """``FAP.EXP`` with the cell's esd of b too wide for its field, and as it is."""
    from rietx.io.projects.gsas import read_gsas_exp
    from tests.test_projects_gsas import _fap_with

    found: list = []
    with tempfile.TemporaryDirectory() as tmp:
        read_gsas_exp(_fap_with(pathlib.Path(tmp), "o.EXP", "CRS1  ABCSIG", 10, 10),
                      diagnostics=found)
    return found


def _exp_whole() -> list:
    from rietx.io.projects.gsas import read_gsas_exp

    found: list = []
    read_gsas_exp(ROOT / "tests" / "data" / "FAP.EXP", diagnostics=found)
    return found


def _recipe_doc(example: str, *held: str, no_k: bool = False) -> list:
    """A bundled recipe's diagnostics, every refine flag under ``held`` cleared
    (``"*"`` for all of them), and with ``no_k`` the polarisation left out
    of both places a recipe states it."""
    import json

    from rietx.io.recipe import read_recipe

    path = ROOT / "tests" / "data" / "powderline" / example / "input.json"
    doc = json.loads(path.read_text(encoding="utf-8"))

    def walk(node, off: bool) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                if key == "refine_flag" and off:
                    node[key] = False
                else:
                    walk(value, off or key in held)
        elif isinstance(node, list):
            if off and len(node) in (2, 3, 4):
                node[:] = [False if v is True else v for v in node]
            for value in node:
                walk(value, off)

    walk(doc["payload"], "*" in held)
    if no_k:
        instrument = doc["payload"]["instrument"]
        del instrument["initialization"][0]["Polariz."]
        del instrument["parameterization"]["polarization"]
    return list(read_recipe(doc).diagnostics)


def _old_profile(x: float) -> list:
    """An instrument file whose Lorentzian X was stored with no range."""
    import json

    import rietx as rx
    from tests.test_project import _BARE

    found: list = []
    with tempfile.TemporaryDirectory() as tmp:
        path = pathlib.Path(tmp) / "cal.json"
        rx.save_instrument_profile(rx.Instrument.bragg_brentano(radiation="CuKa"), path)
        doc = json.loads(path.read_text(encoding="utf-8"))
        doc.pop("schema_version")
        doc["instrument"]["profile"]["x"].update({**_BARE, "value": x})
        path.write_text(json.dumps(doc), encoding="utf-8", newline="\n")
        rx.load_instrument_profile(path, diagnostics=found)
    return found


def _gpx_sequential(payload: dict) -> list:
    from tests.test_projects_gsas2 import _sequential

    return _gpx(_sequential(payload))


SILENCE: dict[str, Pair] = {
    "ABSORPTION_ESTIMATE_UNAVAILABLE": Pair(
        lambda: _absorption(skipped="the wavelength sits on an absorption edge"),
        lambda: _absorption() + _ordinary(), "tests/test_absorption.py"),
    "ABSORPTION_MU_R_OUT_OF_RANGE": Pair(
        lambda: _absorption(mu_r=2.4, out_of_range=True),
        lambda: _absorption() + _ordinary(), "tests/test_absorption.py"),
    "ADP_NOT_POSITIVE_DEFINITE": Pair(
        lambda: _rutile_adps(0.02), lambda: _rutile_adps(0.001) + _ordinary(),
        "tests/test_aniso_adp.py"),
    "BISO_NEGATIVE": Pair(
        lambda: _biso_at(-0.16), lambda: _biso_at(0.0) + _biso_at(0.3) + _ordinary(),
        "tests/test_walking_bounds.py"),
    "BOUND_HIT": Pair(
        lambda: _limit(-1, 0.03), lambda: _limit(0, 0.03) + _ordinary(),
        "tests/test_bound_hit_at_convergence.py"),
    "BRINDLEY_OUTSIDE_REGIME": Pair(
        lambda: _brindley([1.0, 0.4]), lambda: _brindley([0.4, 0.4]),
        "tests/test_qpa.py"),
    "CELL_RUNAWAY": Pair(
        lambda: _cell_reset(50.0), lambda: _cell_reset(1.001) + _ordinary(),
        "tests/test_cell_runaway_safety.py"),
    "COVARIANCE_DIRECTION_DISCARDED": Pair(
        lambda: _discarded(lambda j: j[:, 0] + j[:, 1]),
        lambda: _discarded(lambda j: j[:, 0] + j[:, 1] + 0.1 * j[:, 4]) + _ordinary(),
        "tests/test_discarded_direction.py"),
    "COVARIANCE_UNAVAILABLE": Pair(
        lambda: _covariance("LinAlgError: did not converge"),
        lambda: _covariance(None) + _ordinary(), "tests/test_covariance_scaling.py"),
    "DATA_SUPPORT_LOW": Pair(
        lambda: _support_ratio(1.5),
        lambda: _support_ratio(4.0) + _support_ratio(8.0) + _ordinary(),
        "tests/test_data_support.py"),
    "FLAT_DIRECTION": Pair(
        lambda: _pair_at(1.0), lambda: _pair_at(0.998) + _ordinary(),
        "tests/test_walking_bounds.py"),
    "MICROABSORPTION_SKIPPED": Pair(
        lambda: _brindley([0.4, None]),
        lambda: _brindley([0.4, 0.4]) + _brindley([None, None]), "tests/test_qpa.py"),
    "ORIGIN_NOT_FIXED": Pair(
        lambda: _polar_origin(tied=True), lambda: _polar_origin(tied=False),
        "tests/test_floating_origin.py"),
    "PARAMETRIC_FORM_REJECTED": Pair(
        lambda: _parametric_form(90.0), lambda: _parametric_form(40.0),
        "tests/test_parametric_series.py"),
    "PARAMETRIC_TARGET_UNSEEN": Pair(
        lambda: _parametric_unseen(frozenset({3, 4})),
        lambda: _parametric_unseen(frozenset()), "tests/test_parametric_series.py"),
    "PHASE_UNCONSTRAINED": Pair(
        lambda: _phase_support(0.5, held=["phases.3.cell.a"]),
        lambda: _phase_support(50.0) + _ordinary(),
        "tests/test_scale_b_ridge.py"),
    "QPA_ESD_UNAVAILABLE": Pair(
        lambda: _qpa_of((1e-3, 0.0), ("phases.1.scale",)),
        lambda: _qpa_of((1e-3, 1e-3)), "tests/test_qpa.py"),
    "QPA_UNAVAILABLE": Pair(
        lambda: _qpa_of((0.0, 0.0)), lambda: _qpa_of((1e-3, 0.0)),
        "tests/test_robustness_external.py"),
    "RESOLUTION_NOT_POSITIVE": Pair(
        lambda: _resolution_law(u=0.05, v=-0.5, w=0.001),
        lambda: (_resolution_law(u=0.02, v=-0.012, w=0.008)
                 + list(_standard("fluorite"))),
        "tests/test_walking_bounds.py"),
    "RIGID_BODY_UNSUPPORTED": Pair(
        lambda: _rigid_body(("rotation.0", "rotation.1")), lambda: _rigid_body(()),
        "tests/test_rigid_body.py"),
    "ROUGHNESS_OUTSIDE_REGIME": Pair(
        lambda: _pitschke(0.15), lambda: _pitschke(0.02) + _pitschke(0.05),
        "tests/test_surface_roughness.py"),
    "ROUGHNESS_UNCONSTRAINED": Pair(
        lambda: _roughness(_suortti(0.5, 0.0)),
        lambda: (_roughness(_suortti(0.4, 0.3)) + _roughness(_suortti(0.5, 1e-6))
                 + _roughness(_suortti(0.5, 0.0), freed=False)),
        "tests/test_surface_roughness.py"),
    "SCALE_B_INSEPARABLE": Pair(
        lambda: _scale_b(held=True), lambda: _scale_b(held=False) + _ordinary(),
        "tests/test_scale_b_ridge.py"),
    "STAGE_MAX_ITER": Pair(
        lambda: _budget("converged", "max_iter"),
        lambda: _budget("max_iter", "converged") + _ordinary(),
        "tests/test_robustness_external.py"),
    "STAGE_PATH_UNKNOWN": Pair(
        lambda: _asked_for("instrument.source.wavelength"),
        lambda: _asked_for("phases.0.scale") + _ordinary(),
        "tests/test_params_surface.py"),
    "STEPHENS_STRAIN_NOT_POSITIVE": Pair(
        lambda: _stephens(-50.0), lambda: _stephens(1.0), "tests/test_stephens.py"),
    "TEXTURE_NOT_POSITIVE": Pair(
        lambda: _texture(-3.0), lambda: _texture(0.5), "tests/test_texture.py"),
    "BACKGROUND_POINT_ABOVE_DATA": Pair(
        _point_above_fires, _point_above_silent, "tests/test_background_manual.py"),
    "BANK_MISFIT_ABOVE_OTHERS": Pair(
        lambda: _misfit(9.0, 1.0),
        lambda: _misfit(1.0, 1.1) + _misfit(9.0, 8.0),
        "report/tof_banks.misfit_above_others on stub banks"),
    "BANK_REFERENCE_NOT_HIGHEST_ANGLE": Pair(
        lambda: _reference(1), lambda: _reference(0),
        "report/tof_banks.reference_not_highest on stub banks"),
    "BANK_SIGMA_SUSPECT": Pair(
        lambda: _sigma_scatter(2.0), lambda: _sigma_scatter(1.0),
        "report/tof_banks.sigma_suspect on a stub bank"),
    "CIF_CELL_ANGLE_CORRECTED": Pair(
        functools.partial(_cif_beta, 90.002), functools.partial(_cif_beta, 90.0),
        "tests/test_robustness_external.py::test_a_reported_refined_angle_is_corrected_and_named"),
    "CIF_CELL_FILLED_FROM_SYMMETRY": Pair(
        _cell_filled_fires, _cell_filled_silent, "tests/test_cif_cell_filled.py"),
    "CIF_SPECIES_NOT_IN_FORMULA": Pair(
        functools.partial(_cif_labels, ("Ho1", "Cu1"), "H2 Cu O"),
        functools.partial(_cif_labels, ("H1", "Cu1"), "H2 Cu O"),
        "tests/test_cif_unread_species.py"),
    "CIF_SPECIES_UNREAD": Pair(
        functools.partial(_cif_labels, ("Ow1", "Cu1"), None),
        functools.partial(_cif_labels, ("O1", "Cu1"), None),
        "tests/test_cif_unread_species.py"),
    "CIF_CELL_TIE_CORRECTED": Pair(
        _cell_tie_fires, _cell_tie_silent, "tests/test_cell_ties.py"),
    "CIF_OCCUPANCY_AVERAGED": Pair(
        _occupancy_averaged_fires, _occupancy_averaged_silent,
        "tests/test_cif_modulated_occupancy.py"),
    "CIF_PARENT_CONTRADICTED": Pair(
        _parent_contradicted_fires, _parent_contradicted_silent, "tests/test_cif_parent.py"),
    "CIF_SITE_LISTED_TWICE": Pair(
        _listed_twice_fires, _listed_twice_silent, "tests/test_cif_sites_coincide.py"),
    "CIF_SITE_MULTIPLICITY_DISAGREES": Pair(
        _multiplicity_fires, _multiplicity_silent, "tests/test_cif_stated_columns.py"),
    "CIF_SITE_TWINS_MERGED": Pair(
        _twins_fires, _twins_silent, "tests/test_cif_sites_coincide.py"),
    "MAGNETIC_P1_CHECK_CAPPED": Pair(
        _p1_check_capped_fires, _p1_check_capped_silent,
        "tests/test_magnetic_validate.py"),
    "MAGNETIC_P1_CHECK_SKIPPED": Pair(
        _p1_check_skipped_fires, _p1_check_skipped_silent,
        "tests/test_magnetic_validate.py"),
    "MAGNETIC_P1_MISMATCH": Pair(
        _p1_mismatch_fires, _p1_mismatch_silent, "tests/test_magnetic_validate.py"),
    "MAGNETIC_SITES_OVERLAP": Pair(
        _sites_overlap_fires, _sites_overlap_silent, "tests/test_magnetic_validate.py"),
    "COMPARISON_UNCONVERGED": Pair(
        _comparison_fires, _comparison_silent,
        "tests/test_compare_freed.py (stub fits: the #1685 pair's fits take seconds)"),
    "DECLARED_RANGE_NOT_RESTORED": Pair(
        functools.partial(_old_profile, -0.1), functools.partial(_old_profile, 0.1),
        "tests/test_project.py::test_a_stored_value_outside_the_declared_range_is_left_and_reported"),
    "DISTORTION_READING_UNDECIDED": Pair(
        _reading_undecided_fires, _reading_undecided_silent,
        "tests/test_mode_pairing.py::test_the_totals_carry_the_warning_and_the_suggestions_vector_settles_it"),
    "EXPORT_FIELD_NOT_WRITTEN": Pair(
        _export_not_written_fires, _export_not_written_silent,
        "tests/test_export_loss.py"),
    "EXPORT_SETTING_CHANGED": Pair(
        _export_changed_fires, _export_changed_silent, "tests/test_export_loss.py"),
    "IMPORT_CORRECTION_NOT_CARRIED": Pair(
        functools.partial(_import_correction, 0.7), functools.partial(_import_correction, 1.0),
        "tests/test_import_loss.py"),
    "EXTINCTION_SCREEN_UNRELIABLE": Pair(
        _screen_unreliable_fires, _screen_unreliable_silent,
        "tests/test_extinction_gate.py (stub screens: the gate's fits are 20 s each)"),
    "FLOOR_HIT": Pair(
        _floor_fires, _floor_silent, "tests/test_bound_hit_at_convergence.py"),
    "FULLPROF_OCCUPANCY_UNCHECKED": Pair(
        functools.partial(_pcr_one_site, "F D -3 M", 0.125, 0.125), functools.partial(_pcr_one_site, "F M -3 M", 0.0, 0.02083),
        "tests/test_projects_fullprof.py::test_a_single_site_phase_says_its_occupancy_check_did_not_discriminate"),
    "FULLPROF_RHOMBOHEDRAL_AXES_ASSUMED": Pair(
        _rhombohedral_axes_fires, _rhombohedral_axes_silent,
        "tests/test_projects_fullprof.py"),
    "FULLPROF_RHOMBOHEDRAL_RESTATED": Pair(_pcr_rhombohedral_fires, _pcr_rhombohedral_silent,
        "tests/test_projects_fullprof.py::test_a_rhombohedral_axes_phase_is_written_in_hexagonal_axes"),
    "FULLPROF_TIE_DROPPED": Pair(_pcr_shared_biso, _pcr_built,
        "tests/test_projects_fullprof.py::test_a_recoverable_cross_atom_tie_reports_rather_than_refusing"),
    "POLARIZATION_DEFAULT_CONTRADICTED": Pair(
        _polarization_fires, _polarization_silent, "tests/test_stated_facts.py"),
    "GEOMETRY_UNSTATED": Pair(
        _geometry_unstated_fires, _geometry_unstated_silent,
        "tests/test_geometry_unstated.py"),
    "FULLPROF_INSTRUMENT_TERM_NOT_REPRODUCED": Pair(
        functools.partial(_pcr_instrument, "0.03000"),
        functools.partial(_pcr_instrument, "0.00000"),
        "tests/test_projects_fullprof_instrument.py::test_what_the_instrument_computes_differently_is_reported"),
    "FULLPROF_OCCUPANCY_UNEQUAL": Pair(
        _occ_unequal_fires, _occ_unequal_silent, "tests/test_projects_fullprof.py"),
    "FULLPROF_BINDING_LIMIT_NOT_APPLIED": Pair(
        _binding_limit_fires, _binding_limit_silent, "tests/test_projects_fullprof_flags.py"),
    "GSAS2_GPX_INSTRUMENT_TERM_NOT_REPRODUCED": Pair(
        functools.partial(_gpx_instrument, Transparency=0.4),
        functools.partial(_gpx_instrument, Transparency=0.0),
        "tests/test_projects_gsas2_instrument.py::test_a_term_with_no_known_meaning_is_left_and_named"),
    "GSAS2_GPX_ROUGHNESS_UNPHYSICAL": Pair(
        functools.partial(_gpx_instrument, SurfRoughA=1000.0, SurfRoughB=0.5),
        functools.partial(_gpx_instrument, SurfRoughA=0.6, SurfRoughB=0.5),
        "tests/test_projects_gsas2_instrument.py::test_a_roughness_that_strengthens_the_low_angles_is_read_and_said"),
    "GSAS2_CIF_FIELD_NOT_WRITTEN": Pair(_phase_cif_fires, _phase_cif_silent,
        "tests/test_projects_gsas2.py::test_a_term_at_its_off_state_is_no_loss_to_the_phase_cif"),
    "GSAS2_GPX_CONSTRAINT_NOT_CARRIED": Pair(
        functools.partial(_gpx_file, "gsas2_lacamno3_magnetic.gpx"), functools.partial(_gpx_file, "gsas2_pbso4.gpx"),
        "tests/test_projects_gsas2.py::test_the_constraints_are_resolved_into_names"),
    "GSAS2_GPX_RESTRAINT_NOT_CARRIED": Pair(
        lambda: _gpx(_gpx_restrained(3)), lambda: _gpx(_gpx_restrained(0), _gpx_restrained(3, use=False)),
        "tests/test_projects_gsas2.py::test_only_a_restraint_that_held_something_is_reported"),
    "GSAS2_GPX_SEQUENTIAL_NOT_READ": Pair(
        functools.partial(_gpx_sequential, {"histNames": ["PWDR a.xye"]}), functools.partial(_gpx_sequential, {}),
        "tests/test_projects_gsas2.py::test_a_sequential_fit_s_answers_are_not_the_phases_read"),
    "GSAS2_GPX_TEXTURE_NOT_CARRIED": Pair(
        lambda: _gpx(_gpx_textured("P 4/m m m", 5, 0.3)), lambda: _gpx(_gpx_textured("P 4/m m m", 5, 0.0), _gpx_textured("P 4/m m m", 4, 0.3),
                     _gpx_textured("P m -3 m", 2, 0.3)),
        "tests/test_projects_gsas2.py::test_a_texture_no_constant_converts_is_reported"),
    "GSAS2_INSTPRM_FIELD_NOT_WRITTEN": Pair(_instprm_lost_fires, _instprm_lost_silent,
        "tests/test_gsas2_instprm.py::test_the_written_file_says_what_it_could_not_state"),
    "GSAS2_INSTPRM_VALUE_DEFAULTED": Pair(_instprm_omits_fires, _instprm_omits_silent,
        "tests/test_gsas2_instprm.py::test_an_item_the_format_declares_and_a_file_omits_is_named"),
    "GSAS2_INSTPRM_VALUE_MERGED": Pair(_instprm_axial_fires, _instprm_axial_silent,
        "tests/test_gsas2_instprm.py::test_an_uneven_axial_pair_is_merged_and_the_merge_is_named"),
    "GSAS_FIELD_OVERFLOW": Pair(_exp_overflow, _exp_whole,
        "tests/test_projects_gsas.py::test_an_overflowed_optional_field_is_absent_and_reported"),
    "GSAS_PRM_FIELD_NOT_WRITTEN": Pair(_prm_lost_fires, _prm_lost_silent,
        "tests/test_gsas_prm.py::test_the_written_file_says_what_it_could_not_state"),
    "GSAS_PRM_PROFILE_SET_DEFAULTED": Pair(
        _profile_set_fires, _profile_set_silent, "tests/test_gsas_prm.py"),
    "HISTORY_CLASHING_STEP_SKIPPED": Pair(
        _clashing_step_fires, _clashing_step_silent, "tests/test_history.py"),
    "HISTORY_EARLIER_TREE_SKIPPED": Pair(
        _earlier_tree_fires, _earlier_tree_silent, "tests/test_history.py"),
    "HISTORY_OTHER_CHANNELS": Pair(
        functools.partial(_other_channels, ((10.0, 11.0),)), _other_channels,
        "tests/test_history_step_findings.py"),
    "HISTORY_LAST_LINE_SKIPPED": Pair(
        _last_line_fires, _last_line_silent, "tests/test_one_writer.py"),
    "JANA_CONSTRAINTS_NOT_CARRIED": Pair(
        _jana_constraints_fires, _jana_constraints_silent, "tests/test_reader_mfile.py"),
    "JANA_KEYS_MAY_BE_IGNORED": Pair(
        _jana_autkeys_fires, _jana_autkeys_silent, "tests/test_reader_mfile.py"),
    "HISTORY_MOMENT_ION_UNSTATED": Pair(
        _stored_ion_fires, _stored_ion_silent, "tests/test_stored_bare_ion.py"),
    "HISTORY_RESTRAINT_IMAGE_UNSTATED": Pair(
        lambda: _stored_translation(None), lambda: _stored_translation(0),
        "tests/test_unique_labels.py"),
    "NEUTRON_STRONG_ABSORBER": Pair(
        functools.partial(_strong_absorber, "Gd"),
        functools.partial(_strong_absorber, "Yb"), "tests/test_neutron_cw.py"),
    "LINEAR_RESTRAINT_STALE": Pair(
        functools.partial(_linear_stale, 0.9), functools.partial(_linear_stale, 1.0),
        "tests/test_linear_restraint.py"),
    "PATTERN_INTENSITY_SCALED": Pair(
        functools.partial(_ras_counts, 7.3), functools.partial(_ras_counts, 1.0),
        "tests/test_reader_notes.py::_scaled"),
    "PATTERN_SIGMA_CONSTANT": Pair(
        functools.partial(_sigma_xye, [1.0] * 12), functools.partial(_sigma_xye, _SIGMA_OK),
        "tests/test_readers_robust.py::test_a_constant_sigma_is_kept_and_reported"),
    "PATTERN_X_AXIS_ASSUMED": Pair(
        functools.partial(_chi_axis, "Angle"), functools.partial(_chi_axis, "2-Theta Angle (Degrees)"),
        "tests/test_readers.py::test_an_unrecognisable_axis_is_read_as_two_theta_and_says_so"),
    "PATTERN_X_AXIS_IMPLAUSIBLE": Pair(
        functools.partial(_xy_from, -1.0), functools.partial(_xy_from, 0.5),
        "tests/test_readers_robust.py::test_an_axis_reaching_zero_is_read_and_reported"),
    "RAS_ATTENUATOR_PRESENT": Pair(
        functools.partial(_rasx_attenuator, 1.0, 10.0, 1.0), _rasx_attenuator_silent,
        "tests/test_readers.py::test_the_attenuator_column_is_reported_here_exactly_as_in_ras"),
    "RECIPE_FLAG_DROPPED": Pair(
        functools.partial(_recipe_doc, "example_LaB6"), functools.partial(_recipe_doc, "example_LaB6", "instrument", "background"),
        "tests/test_recipe.py::test_a_non_zero_z_is_refused_and_a_zero_one_is_dropped"),
    "RECIPE_NOTHING_REFINED": Pair(
        functools.partial(_recipe_doc, "example_DRX_33", "*"), functools.partial(_recipe_doc, "example_DRX_33"),
        "tests/test_recipe.py::test_a_recipe_that_flags_nothing_is_a_simulation"),
    "RECIPE_SCALE_RESEEDED": Pair(
        functools.partial(_recipe_doc, "example_DRX_33", "scale"), functools.partial(_recipe_doc, "example_DRX_33"),
        "tests/test_recipe.py::test_a_held_scale_is_reseeded_and_warned_about"),
    "RECIPE_VALUE_DEFAULTED": Pair(
        functools.partial(_recipe_doc, "example_LaB6", no_k=True),
        functools.partial(_recipe_doc, "example_LaB6"),
        "tests/test_recipe.py::test_an_absent_polarization_is_reported"),
    "RESTRAINED_PATH_REFINED_OUTSIDE_RIETVELD": Pair(
        functools.partial(_restraint_dropped, "lebail", "phases.0.cell.a"),
        functools.partial(_restraint_dropped, "rietveld", "phases.0.cell.a"),
        "tests/test_restraints_not_applied.py"),
    "INDEX_DATA_INSUFFICIENT": Pair(
        functools.partial(_short_list, 3), functools.partial(_short_list, 4),
        "tests/test_indexing_quality.py"),
    "INDEX_VOLUME_TOO_LARGE": Pair(
        _volume_large_fires, _volume_silent, "tests/test_indexing_consensus.py"),
    "INDEX_VOLUME_TOO_SMALL": Pair(
        _volume_small_fires, _volume_silent, "tests/test_indexing_consensus.py"),
    "K_SEARCH_AT_CHANCE": Pair(
        _at_chance_fires, _at_chance_silent, "tests/test_indexing_ksearch.py"),
    "K_SEARCH_CROWDED": Pair(
        _crowded_fires, _crowded_silent, "tests/test_indexing_ksearch.py"),
    "K_SEARCH_CUT": Pair(
        _cut_fires, _cut_silent, "tests/test_indexing_ksearch.py"),
    "K_SEARCH_FEW_PEAKS": Pair(
        _few_peaks_fires, _few_peaks_silent, "tests/test_indexing_ksearch.py"),
    "K_SEARCH_NO_PEAKS_KEPT": Pair(
        _no_peaks_kept_fires, _no_peaks_kept_silent, "tests/test_indexing_ksearch.py"),
    "K_SEARCH_UNCONFIRMED": Pair(
        _unconfirmed_fires, _unconfirmed_silent, "tests/test_indexing_ksearch.py"),
    "LEBAIL_CYCLES_AT_CAP": Pair(
        functools.partial(_lebail_cap, False), _lebail_settled_or_unasked,
        "tests/test_lebail_cycles.py"),
    "LOW_ANGLE_ASYMMETRY_UNCALIBRATED": Pair(
        _low_angle_fires, _low_angle_silent, "tests/test_low_angle_asymmetry.py"),
    "MAGNETIC_FORM_FACTOR_COMPUTED_TAIL": Pair(
        _ff_range_fires, _ff_range_silent, "tests/test_magnetic_form_factor_range.py"),
    "MODULATION_MORE_THAN_ONE_VECTOR": Pair(
        lambda: _modulation_codes(lambda: _mod(n=2)),
        lambda: _modulation_codes(lambda: _mod(n=1)), "tests/test_modulation.py"),
    "MODULATION_WITH_PROPAGATION_VECTOR": Pair(
        lambda: _modulation_codes(lambda: _mod_phase(k=(0, 0, "1/2"))),
        lambda: _modulation_codes(lambda: _mod_phase()), "tests/test_modulation.py"),
    "MOMENT_ANGLE_FLAT_ROTATION": Pair(
        _flat_rotation_fires, _flat_rotation_silent, "tests/test_magnetic.py"),
    "MOMENT_MINIMA_TIED": Pair(
        _minima_tied_fires, _minima_tied_silent,
        "tests/test_pair_diagnostic_class.py"),
    "MOMENT_UNSUPPORTED": Pair(
        _unsupported_fires, _unsupported_silent, "tests/test_modulus_interval.py"),
    "PARAMETRIC_OUT_OF_RANGE": Pair(
        _parametric_range_fires, _parametric_range_silent, "tests/test_parametric_series.py"),
    "PEAK_POSITION_PRECISION": Pair(
        functools.partial(_coarse_list, 0.5), functools.partial(_coarse_list, 0.005),
        "tests/test_indexing_quality.py"),
    "PEAK_SIGMA_ASSUMED": Pair(
        functools.partial(_assumed_sigma, "positions"),
        functools.partial(_assumed_sigma, "fitted"), "tests/test_indexing_quality.py"),
    "PATTERN_INTENSITY_NOT_COUNTS": Pair(
        _not_counts_fires, _not_counts_silent, "tests/test_readers_robust.py"),
    "PATTERN_SUB_POISSON": Pair(
        _sub_poisson_fires, _sub_poisson_silent, "tests/test_reader_hdf5.py"),
    "PATTERN_INTENSITY_BASIS_UNKNOWN": Pair(
        _basis_unknown_fires, _basis_unknown_silent, "tests/test_tof_intensity_basis.py"),
    "TOPAS_BLOCK_SKIPPED": Pair(
        functools.partial(_topas_plain, "str\na 4.0\nb 4.0\nc 4.0\n"), _topas_plain,
        "tests/test_projects_topas.py::test_the_skipped_block_reports_through_the_channel_but_still_refuses_at_build"),
    "TOPAS_CELL_COUPLING_DROPPED": Pair(
        functools.partial(_topas_cell, "P m m m"), functools.partial(_topas_cell, "P 4/m m m"),
        "tests/test_projects_topas.py::_cell_of"),
    "TOPAS_FEATURES_NOT_IMPORTED": Pair(
        functools.partial(_topas_plain, "Preferred_Orientation(@, 0.9, , 1 1 1)\n"), _topas_features_silent,
        "tests/test_projects_topas.py::test_a_library_macro_is_named_as_a_partial_import"),
    "TOPAS_FEATURE_REFUSED": Pair(
        functools.partial(_topas_plain, 'occ_merge "A1" occ_merge_radius 0.5\n'), _topas_plain,
        "tests/test_projects_topas.py::test_a_construct_whose_absence_would_misrepresent_the_file_refuses"),
    "TOPAS_FIELD_NOT_WRITTEN": Pair(
        functools.partial(_topas_written, 0.1), functools.partial(_topas_written, 0.0),
        "tests/test_topas_whole_input.py"),
    "TOPAS_FIRST_RUN_READ": Pair(
        functools.partial(_topas_runs, 68), functools.partial(_topas_runs, 1),
        "tests/test_projects_topas.py::test_a_run_number_condition_reads_the_first_run_and_says_so"),
    "VARIABLE_NOT_FREED": Pair(
        _not_freed_fires, _not_freed_silent,
        "tests/test_tie_expression.py, tests/test_parametric_expression.py"),
    "WAVELENGTH_HELD": Pair(
        _wavelength_held, _wavelength_held_silent, "tests/test_instrument_calibrate.py"),
    "INSTRUMENT_WIDTH_HELD": Pair(
        _width_held_fires, _width_held_silent, "tests/test_width_twin_hold.py"),
    "WAVELENGTH_DIFFERS_FROM_FILE": Pair(
        lambda: _file_wavelength("1.78901"), lambda: _file_wavelength("1.5406"),
        "tests/test_stated_facts.py"),
    "PATTERN_SCAN_AT_FIXED_INCIDENCE": Pair(
        lambda: _fixed_incidence_notes("2Theta"), lambda: _fixed_incidence_notes("Gonio"),
        "tests/test_stated_facts.py"),
    "PATTERN_MEASURED_WITH_AUTOMATIC_SLIT": Pair(
        _automatic_slit_fires, _automatic_slit_silent,
        "tests/test_divergence_slit.py"),
    "PATTERN_COLUMNS_IGNORED": Pair(
        _columns_ignored_fires, _columns_ignored_silent, "tests/test_readers.py"),
    "PATTERN_SIGMA_NONPOSITIVE": Pair(
        _sigma_nonpositive_fires, _sigma_nonpositive_silent,
        "tests/test_readers_robust.py"),
    "PATTERN_TOTAL_SCATTERING": Pair(
        _total_scattering_fires, _total_scattering_silent, "tests/test_readers.py"),
    "PATTERN_UNDERSAMPLED": Pair(
        _undersampled_fires, _undersampled_silent, "tests/test_data_support.py"),
    "PEAK_EQUATION_SHARED_ACROSS_WAVELENGTHS": Pair(
        _peak_eq_shared_fires, _peak_eq_shared_silent, "tests/test_peak_equations.py"),
    "PEAK_WIDTH_NOT_POSITIVE": Pair(
        _peak_width_fires, _peak_width_silent, "tests/test_peak_equations.py"),
    "PLAN_FREES_NO_MOMENT": Pair(
        functools.partial(_held_moment, "mccusker_structural"),
        lambda: (_held_moment("magnetic_structural")
                 + _held_moment("mccusker_structural", moment=False)),
        "tests/test_magnetic_structural_preset.py"),
    "PATTERN_WEIGHT_SCALES_AS_ESD": Pair(
        _weight_esd_fires, _weight_esd_silent, "tests/test_readers.py"),
    "PATTERN_WEIGHT_UNUSABLE": Pair(
        _weight_unusable_fires, _weight_unusable_silent, "tests/test_readers.py"),
    "QPA_INTENSITY_FACTOR": Pair(
        _qpa_factor_fires, _qpa_factor_silent, "tests/test_peak_equations.py"),
    "RESTRAINT_ON_FIXED_BODY_GEOMETRY": Pair(
        _fixed_body_fires, _fixed_body_silent, "tests/test_restraint_body_warning.py"),
    "RESOLUTION_UNCONSTRAINED": Pair(
        _resolution_fires, _resolution_silent,
        "strategy.staged.check_resolution_supported (no test pinned it before)"),
    "SITE_DOFS_RENUMBERED": Pair(
        _dofs_renumbered_fires, _dofs_renumbered_silent, "tests/test_site_twins_merged.py"),
    "SEQUENTIAL_CANCELLED": Pair(
        _cancelled_fires, _cancelled_silent, "tests/test_sequential.py"),
    "SEQUENTIAL_MOMENT_HOLD": Pair(
        _hold_fires, _hold_silent, "tests/test_magnetic_series.py"),
    "SEQUENTIAL_MOMENT_ONSET_UNCHECKED": Pair(
        _unchecked_fires, _unchecked_silent, "tests/test_magnetic_series.py"),
    "SEQUENTIAL_MOMENT_ONSET_UNRESOLVED": Pair(
        _onset_fires, _onset_silent, "tests/test_magnetic_series.py"),
    "SEQUENTIAL_PATH_CHECK_NOT_RUN": Pair(
        _path_not_run_fires, _path_not_run_silent,
        "tests/test_sequential.py, tests/test_series_error_policy.py"),
    "SEQUENTIAL_RESEED": Pair(
        _reseed_fires, _reseed_silent, "tests/test_sequential.py"),
    "SEQUENTIAL_UNRECOVERED": Pair(
        _unrecovered_fires, _unrecovered_silent, "tests/test_sequential.py"),
    "SERIES_PATTERN_FAILED": Pair(
        _pattern_failed_fires, _pattern_failed_silent, "tests/test_series_error_policy.py"),
    "RESTRAINT_BODY_CONTACTS_UNCHECKED": Pair(
        _body_unchecked_fires, _body_unchecked_silent, "tests/test_one_sided_restraints.py"),
    "RESTRAINT_PAIRS_STALE": Pair(
        _stale_fires, _stale_silent, "tests/test_planarity_restraints.py"),
    "SITE_MULTIPLICITY_KEPT": Pair(
        functools.partial(_multiplicity_kept, 0.25 + 1e-6),
        functools.partial(_multiplicity_kept, 0.2501),
        "tests/test_site_multiplicity_kept.py"),
    "SITE_SNAPPED_TO_SPECIAL_POSITION": Pair(
        _snap_fires, _snap_silent, "tests/test_cif_stated_columns.py"),
    "SITE_TWINS_KEPT": Pair(
        _site_kept_fires, _site_kept_silent, "tests/test_site_twins_merged.py"),
    "SITE_TWINS_MERGED": Pair(
        _site_merged_fires, _site_merged_silent, "tests/test_site_twins_merged.py"),
    "SPACE_GROUP_SETTING_ASSUMED": Pair(
        _setting_assumed_fires, _setting_assumed_silent, "tests/test_symmetry_orbits.py"),
    "SPECIES_FALLBACK_NEUTRAL": Pair(
        functools.partial(_species_fallback, "Fe4+", "S2-"),
        functools.partial(_species_fallback, "Fe3+", "O2-", "Na+", "57Fe3+", "Fe"),
        "tests/test_species_fallback.py"),
    "STAGE_NOT_FINITE": Pair(
        functools.partial(_stage_solve, nan_column=True),
        functools.partial(_stage_solve, nan_column=False),
        "tests/test_non_finite_stage.py"),
    "STAGE_PATH_NOT_FREE": Pair(
        functools.partial(_site_glob, ["phases.0.atoms.La.dof.*"]),
        functools.partial(_site_glob, ["phases.0.atoms.B.dof.*"],
                          ["phases.*.atoms.*.dof.*"],
                          ["phases.0.atoms.La.biso", "phases.0.atoms.La.adp.*"]),
        "tests/test_params_surface.py"),
    "STAGE_WINDOWS_STALE": Pair(
        functools.partial(_windows_stale, 0.3), functools.partial(_windows_stale, None),
        "tests/test_window_loss.py"),
    "STEPHENS_ESD_UNAVAILABLE": Pair(
        functools.partial(_strain_face, True), functools.partial(_strain_face, False),
        "tests/test_stephens.py"),
    "GSAS_EXP_REFINE_FLAG_MERGED": Pair(
        functools.partial(_exp_flags, narrow=True),
        functools.partial(_exp_flags, narrow=False),
        "tests/test_projects_gsas.py::test_a_flag_that_is_narrower_than_the_model_merges_and_says_so"),
    "PATTERN_FEWER_POINTS_THAN_DECLARED": Pair(
        functools.partial(_fewer_points, 4), functools.partial(_fewer_points, 3),
        "tests/test_readers.py::test_a_file_holding_fewer_points_than_it_declares_says_so"),
    "PATTERN_ROWS_DROPPED": Pair(
        _rows_dropped_fires, _rows_dropped_silent,
        "tests/test_readers_robust.py::test_a_numeric_header_row_is_dropped_and_reported_by_line"),
    "RECIPE_BACKGROUND_HELD_AT_ZERO": Pair(
        functools.partial(_recipe_background, ("coefficients",), False),
        _recipe_background_silent,
        "tests/test_recipe.py::test_a_background_with_a_count_and_nothing_else_is_held_at_zero_and_warns"),
    "RECIPE_BACKGROUND_PEAK_DEGENERATE": Pair(
        functools.partial(_recipe_hump, None), _hump_silent,
        "tests/test_recipe.py::test_the_degenerate_hump_is_warned_about"),
    # 248 keV is past the table's end; 74.5 keV and Cu Kα lie inside it
    "RECIPE_DISPERSION_DECLINED": Pair(
        functools.partial(_recipe_wavelength, 0.05),
        functools.partial(_recipe_wavelength, 0.1665, 1.5406),
        "tests/test_recipe.py::test_dispersion_is_declined_off_the_table_and_said"),
    "TOPAS_TOF_FLAG_HELD": Pair(
        functools.partial(_topas_tof_flags, "@"),
        functools.partial(_topas_tof_flags, "!"),
        "tests/test_projects_topas_tof.py::test_a_refined_macro_argument_the_bank_cannot_carry_is_named"),
    "TOPAS_CELL_VALUE_MISSING": Pair(
        functools.partial(_topas_cell_missing, "a 5.1 b 5.2 c 5.3"),
        functools.partial(_topas_cell_missing, "a 5.1 b 5.2 c 5.3 be 99"),
        "tests/test_topas_missing_cell_value.py"),
    "TOPAS_VALUE_UNSETTLED": Pair(
        functools.partial(_topas_edit, "if 1 { existing_prm w = 0.25; }"),
        functools.partial(_topas_edit, "existing_prm w = 0.25;"),
        "tests/test_projects_topas.py::test_an_edit_the_reader_cannot_follow_is_said"),
}


# ------------------------------------------------------------- the listed half


@functools.cache
def _raised() -> dict[str, dict[str, set]]:
    """Every code's raise sites, ``docs/reference_pages.diagnostic_index``."""
    spec = importlib.util.spec_from_file_location(
        "_reference_pages", ROOT / "docs" / "reference_pages.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.diagnostic_index()


def declared_warnings() -> list[str]:
    """The codes whose audit row declares ``response="warning"`` or ``"error"``:
    each must have a pair, and ``tests/test_silence.py`` fails one that has
    none.  An error is included because a false one costs more: it turns
    ``usable`` false, which the package itself reads (``solve/cost.py``)."""
    from rietx import _audit

    return sorted(row.name for row in _audit.ROWS
                  if row.kind == "code" and row.response in ("warning", "error"))


def warning_codes() -> list[str]:
    """Every code a raise site passes ``level="warning"``, with the declared
    ones beside them."""
    raised = {code for code, sites in _raised().items() if "warning" in sites["levels"]}
    return sorted(raised | set(declared_warnings()))


def missing() -> list[str]:
    """The warning codes with no pair yet.  Listed, never failed, until an
    audit gives the code its response."""
    return sorted(set(warning_codes()) - SILENCE.keys())


def main() -> int:
    gone, total = missing(), len(warning_codes())
    print(f"{len(gone)} of {total} warning codes have no silence pair in "
          f"tests/silence.py's SILENCE ({total - len(gone)} have one).")
    for code in gone:
        print(f"  {code}  ({', '.join(sorted(_raised().get(code, {}).get('files', ())))})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
