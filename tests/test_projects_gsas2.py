"""The GSAS-II ``.gpx`` reader, against two real projects and some written here.

``tests/data/gsas2_pbso4.gpx`` is the GSAS-II CIF tutorial's converged PbSO4
refinement — one phase against a constant-wavelength neutron histogram *and* a
laboratory X-ray one with a Kα doublet — so the rows below check the reader
against a protocol somebody already verified independently, including the one
number the file states twice: ``Nvars`` against the length of its own
``varyList``.

``tests/data/gsas2_lacamno3_magnetic.gpx`` is the SimpleMagnetic tutorial, and
carries three things the first cannot: a **magnetic** phase beside the nuclear
one, fourteen **constraints** naming their variables with GSAS-II's own objects,
and a pickle stream with **no protocol header** — which is a third of the
tutorial corpus and would have been declined by a sniff written to the magic
bytes alone.

The refusals are tested against files written here rather than vendored, for
``test_projects_gsas.py``'s reason: the shapes they test — a global nobody
vouched for, a truncated stream, a negative Uiso — are not in any file this repo
may carry, and a pickle written from the specification's own layout is
self-describing.  The bytes for the refused global are **literal**, not built
from the reader's own table, so the test cannot agree with the reader by
construction (``io/CLAUDE.md`` § Adding a format, rule 4).
"""

from __future__ import annotations

import json
import math
import pickle
from pathlib import Path

import gemmi
import numpy as np
import pytest

import rietx as rx
from rietx.crystallography.symmetry import operator_key, setting_from_operators
from rietx.io.projects.gsas2 import (
    _STATIC_GLOBALS,
    ALLOWED_GLOBALS,
    CW_CENTIDEGREE_POWER,
    TREE_ITEM_STANCE,
    Gsas2GpxError,
    Gsas2Phase,
    Gsas2Texture,
    _numpy_globals,
    _report_setting,
    item_kind,
    read_gsas2_gpx,
    to_structure,
)
from rietx.optimize.qpa import phase_zmv

DATA = Path(__file__).parent / "data"
PBSO4 = DATA / "gsas2_pbso4.gpx"
MAGNETIC = DATA / "gsas2_lacamno3_magnetic.gpx"
SETTING = DATA / "gsas2_mn3o4_setting.gpx"


@pytest.fixture(scope="module")
def pbso4():
    return read_gsas2_gpx(PBSO4)


@pytest.fixture(scope="module")
def magnetic():
    return read_gsas2_gpx(MAGNETIC)


# --------------------------------------------------------------- what it says

def test_the_phase_and_its_refine_flags(pbso4):
    """One nuclear phase, its cell flagged, and every site refining X and U."""
    assert len(pbso4.phases) == 1
    phase = pbso4.phases[0]
    assert phase.name == "PBSO4"
    assert phase.kind == "nuclear"
    assert phase.space_group == "P n m a"
    assert phase.refine_cell is True
    assert phase.cell[0] == pytest.approx(8.4804429, abs=1e-6)
    assert phase.cell[3:] == (90.0, 90.0, 90.0)
    assert [a.label for a in phase.atoms] == ["Pb1", "S2", "O3", "O4", "O5"]
    assert {a.refine_flags for a in phase.atoms} == {"XU"}
    assert all(a.refine_xyz and a.refine_u for a in phase.atoms)
    assert not any(a.refine_occupancy for a in phase.atoms)
    assert not any(a.anisotropic for a in phase.atoms)


def test_the_two_histograms_and_their_ranges(pbso4):
    """A single-wavelength neutron bank and a laboratory doublet.

    The X-ray histogram's *used* range is not the range the file was loaded
    with, which is the pair that makes a narrowed range visible at all: a reader
    keeping one number could not tell "the author cut the low angles" from "the
    detector started there".
    """
    neutron, xray = pbso4.histograms
    assert (neutron.kind, xray.kind) == ("PNC", "PXC")
    assert neutron.wavelengths == (1.909,)
    assert xray.wavelengths == (1.5405, 1.5443)
    assert neutron.geometry == "Debye-Scherrer"
    assert xray.geometry == "Bragg-Brentano"
    assert neutron.limits == neutron.measured_limits
    assert xray.limits != xray.measured_limits
    assert xray.limits[0] == pytest.approx(14.452, abs=1e-3)
    assert xray.measured_limits[0] == pytest.approx(10.0)
    assert neutron.n_points == 2918
    assert neutron.excluded_regions == () and xray.excluded_regions == ()


def test_the_profile_coefficients_are_centidegrees(pbso4):
    """``U``, ``V``, ``W`` in centidegrees², ``Zero`` already in degrees.

    The conversion is corroborated across two formats by a file this repo
    already holds: the ``.gpx`` of the same 11-BM instrument states ``U`` =
    1.163 where ``tests/data/11bm_gsas.prm`` states 1.163e-4 deg².  ``Zero`` is
    deliberately absent from the map — a ``.gpx`` states it in degrees, where
    GSAS-II's importer reads a GSAS-I ``ZERO`` as centidegrees.
    """
    terms = pbso4.histograms[0].by_name()
    assert terms["U"].refined and terms["V"].refined and terms["W"].refined
    assert terms["U"].value == pytest.approx(291.8966, abs=1e-3)
    assert terms["U"].degrees == pytest.approx(291.8966e-4, abs=1e-8)
    assert terms["X"].degrees == pytest.approx(terms["X"].value / 100.0)
    assert terms["Zero"].degrees is None
    assert terms["Polariz."].degrees is None
    assert "Zero" not in CW_CENTIDEGREE_POWER


def test_the_initial_value_is_kept_beside_the_refined_one(pbso4):
    """Both numbers are the file's, and they are not the same number."""
    w = pbso4.histograms[0].by_name()["W"]
    assert w.initial == pytest.approx(651.592, abs=1e-3)
    assert w.value == pytest.approx(839.032, abs=1e-3)


def test_the_runs_own_figures(pbso4):
    assert pbso4.rwp == pytest.approx(6.1707, abs=1e-3)
    assert pbso4.n_observations == 8739
    assert pbso4.n_variables == 49
    assert pbso4.converged is True
    assert pbso4.version == "5046"


def test_the_vary_list_is_the_protocol_and_matches_the_stated_count(pbso4):
    """``Nvars`` and ``varyList`` are two statements of one fact.

    The file writes the count in ``Rvals`` and the names in ``varyList``, and
    nothing in the format makes them agree, so checking one against the other
    is a check of the whole recovery rather than of one field.  The esds are a
    third statement of the same length.
    """
    assert len(pbso4.vary_list) == pbso4.n_variables
    assert len(pbso4.esds) == pbso4.n_variables
    assert "0::A0" in pbso4.vary_list


def test_gof_is_the_root_of_reduced_chi_squared(pbso4):
    """Measured, because the sibling reader's docstring claimed the opposite.

    ``Rvals['GOF']`` is ``sqrt(chisq / (Nobs - Nvars))`` — on this file and on
    all six corpus projects stating the four numbers, to six figures.  GSAS-I's
    ``GDNFT`` really is a reduced χ² rather than its root, so the two formats do
    **not** share a convention and a reader that assumed they did would report
    the square of the number meant.
    """
    reduced = pbso4.chi2 / (pbso4.n_observations - pbso4.n_variables)
    assert pbso4.gof == pytest.approx(reduced ** 0.5, rel=1e-9)
    assert pbso4.gof == pytest.approx(2.10143, abs=1e-5)


def test_the_background_is_carried_as_the_file_states_it(pbso4):
    background = pbso4.histograms[1].background
    assert background.function == "chebyschev-1"
    assert background.refined is True
    assert len(background.coefficients) == 6
    assert background.n_debye == 0 and background.n_peaks == 0


def test_the_sample_broadening_is_per_phase_and_histogram(pbso4):
    """Size and microstrain refined against the X-ray bank and not the neutron."""
    neutron = pbso4.hap[("PBSO4", "PWDR PBSO4.CWN Bank 1")]
    xray = pbso4.hap[("PBSO4", "PWDR PBSO4.XRA Bank 1")]
    assert neutron.size.kind == "isotropic"
    assert not neutron.size.values[0].refined
    assert xray.size.values[0].refined
    assert xray.size.values[0].value == pytest.approx(0.2367, abs=1e-4)
    assert xray.mustrain.values[0].refined
    assert not xray.lebail and xray.used


def test_the_sample_parameters_carry_their_flags(pbso4):
    """A Bragg-Brentano ``Shift`` refined, a Debye-Scherrer ``DisplaceX`` too."""
    xray = pbso4.histograms[1]
    assert xray.sample["Shift"].refined
    assert xray.sample["Shift"].value == pytest.approx(75.842, abs=1e-3)
    assert not xray.sample["Absorption"].refined
    assert pbso4.histograms[0].sample["DisplaceX"].refined


# ------------------------------------------------------------ what it becomes

def test_to_structure_carries_the_flags_across(pbso4):
    """The cell's one flag, and each site's letters, land on the parameters."""
    structure = to_structure(pbso4)
    phase = structure.phases[0]
    assert phase.name == "PBSO4"
    assert phase.space_group == "P n m a"
    assert phase.cell.a.value == pytest.approx(8.4804429, abs=1e-6)
    # WP-2341 B2: the reader carries the file's flag again
    assert phase.cell.a.vary is None and phase.cell.b.vary is None and phase.cell.c.vary is None
    assert len(phase.atoms) == 5
    # WP-2341 B2: the reader carries the file's flag again
    assert all(a.biso.vary is None for a in phase.atoms)
    # WP-2341 B2: the reader carries the file's flag again
    assert all(a.occ.vary is None for a in phase.atoms)


def test_uiso_becomes_biso(pbso4):
    """``B = 8π²U``, and nothing else touches the number."""
    import math

    structure = to_structure(pbso4)
    stated = pbso4.phases[0].atoms[0].uiso
    assert structure.phases[0].atoms[0].biso.value == pytest.approx(
        8.0 * math.pi ** 2 * stated, rel=1e-12)


def test_the_x_flag_is_read_through_the_site_symmetry(pbso4):
    """GSAS-II's flag means "as permitted by symmetry", and so does the import.

    Every PbSO4 site sits on the mirror at y = ¼, so ``x`` and ``z`` move and
    ``y`` does not — carrying the flag onto all three would free a coordinate
    the refinement never moved.
    """
    structure = to_structure(pbso4)
    pb = structure.phases[0].atoms[0]
    # WP-2341 B2: the reader carries the file's flag again
    assert pb.x.vary is None and pb.z.vary is None
    refinement = rx.Refinement(structure, rx.Instrument.bragg_brentano())
    free = {row.path for row in refinement.parameters() if row.refinable}
    assert any(p.startswith("phases.0.atoms.Pb1.dof") for p in free)


def test_the_phase_scale_is_a_start_value_and_the_file_s_stays_on_the_model(pbso4):
    """True of every build, so the docstring says it and no diagnostic does."""
    found: list = []
    structure = to_structure(pbso4, diagnostics=found)
    assert structure.phases[0].scale.value == 1e-3
    assert not [d for d in found if "scale" in d.message]
    assert all(h.scale is not None for h in pbso4.hap.values())


# ------------------------------------------------------------- the second file

def test_a_headerless_pickle_is_still_claimed(magnetic):
    """A third of the corpus carries no protocol header, and this is one."""
    assert MAGNETIC.open("rb").read(2) != b"\x80\x02"
    assert rx.identify_project_format(MAGNETIC).name == "gsas2_gpx"
    assert len(magnetic.phases) == 2


def test_a_magnetic_phase_is_refused_by_name(magnetic):
    """The nuclear half would look complete, which is the whole objection."""
    nuclear, mag = magnetic.phases
    assert nuclear.kind == "nuclear" and mag.magnetic
    assert to_structure(magnetic, phase=nuclear.name) is not None
    with pytest.raises(Gsas2GpxError, match="magnetic"):
        to_structure(magnetic, phase=mag.name)


def test_a_magnetic_phase_reads_its_own_atom_columns(magnetic):
    """``AtomPtrs`` moves for a magnetic phase, and the reader follows it.

    A magnetic phase carries three moment columns after the occupancy, so its
    site symmetry and ADP flag sit at 10 and 12 rather than at 7 and 9.  Read at
    the nuclear phase's fixed offsets, the label and species would still look
    right and everything after them would be wrong — which is why this asserts a
    field from *beyond* the moved boundary.
    """
    atom = magnetic.phases[1].atoms[0]
    assert atom.species.startswith("Mn")
    assert atom.adp in ("I", "A")
    assert atom.refine_moment


def test_the_constraints_are_resolved_into_names(magnetic):
    """Fourteen rows, each naming its variables in GSAS-II's own spelling.

    The file stores a variable as three random-number ids and a name, so a row
    is only readable after the ids are looked up in the project's own phases,
    histograms and atoms.  An equivalence is the one shape ``tie_equal``
    reproduces, and the count of them is what the diagnostic quotes.
    """
    assert len(magnetic.constraints) == 14
    equivalences = [c for c in magnetic.constraints if c.is_equivalence]
    assert len(equivalences) == 14
    first = equivalences[0]
    assert len(first.terms) == 2
    assert all(name.count(":") >= 2 for _, name in first.terms)
    assert "?" not in str(first)


def test_the_missing_variable_count_is_none_rather_than_zero(magnetic):
    """``Rvals`` need not state ``Nvars``, and a zero would read as an answer."""
    assert magnetic.n_variables is None
    assert magnetic.rwp is not None


def test_the_read_reports_the_magnetic_phase_and_the_constraints(magnetic):
    found: list = []
    read_gsas2_gpx(MAGNETIC, diagnostics=found)
    codes = {d.code for d in found}
    assert "GSAS2_GPX_PHASE_MAGNETIC" in codes
    assert "GSAS2_GPX_CONSTRAINT_NOT_CARRIED" in codes


def test_a_magphases_entry_is_reported_as_what_the_file_shows():
    """#606: the `magPhases` arm claimed the file's Rwp includes magnetic
    scattering.  On the Mn3O4 tutorial file the entry is one of the project's
    own histogram names, the project holds one nuclear phase and no magnetic
    one, so nothing magnetic is modelled: the row says that, at info."""
    found: list = []
    model = read_gsas2_gpx(SETTING, diagnostics=found)
    (phase,) = model.phases
    assert phase.kind == "nuclear"
    assert phase.magnetic_partner in {h.name for h in model.histograms}
    (d,) = [d for d in found if d.code == "GSAS2_GPX_PHASE_MAGNETIC"]
    assert d.level == "info"
    assert "one of this project's histogram names" in d.message
    assert "holds no phase that GSAS-II types magnetic" in d.message
    assert "Rwp" not in d.message and "not comparable" not in d.message


def test_the_comparison_warning_rides_on_the_magnetic_phase():
    """#606's other half: the project that does hold a magnetic phase is
    where the file's figures include magnetic scattering, and the warning
    there says so; the nuclear phase beside it carries no `magPhases`."""
    found: list = []
    model = read_gsas2_gpx(MAGNETIC, diagnostics=found)
    assert [p.magnetic_partner for p in model.phases] == [None, None]
    (d,) = [d for d in found if d.code == "GSAS2_GPX_PHASE_MAGNETIC"]
    assert d.level == "warning" and d.where == ["phases.1"]
    assert "include its magnetic scattering" in d.message


# ------------------------------------------------------------- through the door

def test_the_registry_claims_both_and_builds(pbso4):
    """``read_project_model`` is the one door, and it dispatches on content."""
    found: list = []
    model = rx.read_project_model(PBSO4, diagnostics=found)
    assert model.format.name == "gsas2_gpx"
    assert model.stated.phases[0].name == "PBSO4"
    assert model.to_structure().phases[0].space_group == "P n m a"
    assert model.diagnostics  # the read's half, kept on the answer itself


def test_the_sniff_does_not_claim_the_other_formats():
    """Content dispatch, not suffix: a ``.EXP`` is still a ``.EXP``."""
    assert rx.identify_project_format(DATA / "FAP.EXP").name == "gsas_exp"


# ------------------------------------------------------------ what it refuses

def _write_gpx(path: Path, items: list) -> Path:
    """Write a ``.gpx``: one ``pickle.dump`` per top-level tree item."""
    with path.open("wb") as handle:
        for item in items:
            pickle.dump(item, handle, protocol=2)
    return path


def _minimal_project(**phase_overrides) -> list:
    """The smallest tree this reader will build a structure from."""
    general = {
        "Name": "widget", "Type": "nuclear", "AtomPtrs": [3, 1, 7, 9],
        "SGData": {"SpGrp": "P m -3 m"},
        "Cell": [True, 4.0, 4.0, 4.0, 90.0, 90.0, 90.0, 64.0],
    }
    phase = {
        "General": general,
        "Atoms": [["Na1", "Na", "XU", 0.0, 0.0, 0.0, 1.0, "m3m", 1, "I",
                   0.01, 0, 0, 0, 0, 0, 0, 12345]],
        "Histograms": {},
        "pId": 0,
        "ranId": 999,
    }
    for key, value in phase_overrides.items():
        if key == "atoms":
            phase["Atoms"] = value
        else:
            general[key] = value
    return [
        [["Controls", {"LastSavedUsing": "5000"}]],
        [["Phases", None], ["widget", phase]],
    ]


# ---------------------------------------- the isotope a phase chooses (#554)
#
# GSAS-II keeps a site's isotope outside its atom type, in the phase's
# General['Isotope'] ("dict of isotopes for each atom type", GSASIIobj docs),
# as `add_phase` + `General['Isotope'].update({'H': '2', 'Ni': '58'})` stores
# it in GSAS-II 5.6.3. The fragment below is that dict, built here.

def _isotope_rows():
    return [["Ni1", "Ni+2", "XU", 0.0, 0.0, 0.0, 1.0, "m3m", 1, "I",
             0.005, 0, 0, 0, 0, 0, 0, 11],
            ["H1", "H", "", 0.5, 0.5, 0.5, 1.0, "m3m", 1, "I",
             0.01, 0, 0, 0, 0, 0, 0, 12],
            ["D1", "D", "", 0.5, 0.0, 0.0, 1.0, "4/mmm", 3, "I",
             0.01, 0, 0, 0, 0, 0, 0, 13]]


@pytest.mark.parametrize("choices, species, b_fm", [
    ({"Ni+2": "58", "H": "2", "D": "2"}, ["58Ni2+", "2H", "D"], [14.4, 6.671, 6.671]),
    ({"Ni+2": "Nat. Abund.", "H": "Nat. Abund.", "D": "Nat. Abund."},
     ["Ni2+", "H", "D"], [10.3, -3.739, 6.671]),
    ({}, ["Ni2+", "H", "D"], [10.3, -3.739, 6.671]),
])
def test_the_phases_isotope_choice_is_the_sites_species(tmp_path, choices,
                                                        species, b_fm):
    from rietx.crystallography.neutron import b_coh
    path = _write_gpx(tmp_path / "iso.gpx", _minimal_project(
        atoms=_isotope_rows(), Isotope=choices))
    model = read_gsas2_gpx(path)
    assert model.phases[0].isotope == choices
    found: list = []
    atoms = to_structure(model, diagnostics=found).phases[0].atoms
    assert [a.species for a in atoms] == species
    assert [b_coh(a.species) for a in atoms] == pytest.approx(b_fm)
    said = [d.message for d in found if d.code == "GSAS2_GPX_SPECIES_NORMALISED"]
    if choices.get("H") == "2":
        assert any("'H'" in m and "isotope 2" in m for m in said)


@pytest.mark.parametrize("choice, match", [
    ("99", "no neutron scattering length"),   # a mass the Sears table lacks
    ("heavy", "neither"),
])
def test_an_isotope_choice_rietx_cannot_scatter_is_refused(tmp_path, choice, match):
    path = _write_gpx(tmp_path / "iso.gpx", _minimal_project(
        atoms=_isotope_rows(), Isotope={"Ni+2": choice}))
    with pytest.raises(Gsas2GpxError, match=match) as exc:
        to_structure(read_gsas2_gpx(path))
    assert "'Ni+2'" in str(exc.value) and "iso.gpx" in str(exc.value)


@pytest.mark.parametrize("isotope", [None, "2", ["H", "2"]])
def test_an_isotope_entry_that_is_not_a_dict_is_refused(tmp_path, isotope):
    """Present and not a dict is not "none chosen": reading it as ``{}`` made
    a malformed choice indistinguishable from natural abundance (#570
    review, follow-up 1).  Absent stays natural abundance (the ``{}`` row of
    the parametrisation above)."""
    path = _write_gpx(tmp_path / "iso.gpx", _minimal_project(
        atoms=_isotope_rows(), Isotope=isotope))
    with pytest.raises(Gsas2GpxError, match=r"General\['Isotope'\]") as exc:
        read_gsas2_gpx(path)
    assert "not taken as natural abundance" in str(exc.value)


def test_a_global_nobody_vouched_for_refuses_the_whole_file(tmp_path):
    """The bytes are literal, so this cannot agree with the reader by accident.

    ``c`` is pickle's GLOBAL opcode and what follows is a module and a name on
    their own lines.  ``pickle.load`` would import and call it; this reader
    names it and reads nothing.
    """
    path = tmp_path / "hostile.gpx"
    path.write_bytes(b"\x80\x02cos\nsystem\nq\x00.")
    with pytest.raises(Gsas2GpxError) as caught:
        read_gsas2_gpx(path)
    assert "os.system" in str(caught.value)
    assert "hostile.gpx" in str(caught.value)
    assert "ALLOWED_GLOBALS" in str(caught.value)


def test_a_project_saved_by_the_packaged_gsas2_reads_as_the_older_one(tmp_path):
    """GSAS-II became a package, so its classes pickle as ``GSASII.GSASIIobj``,
    and numpy 2 names the masked array's module ``numpy.ma``.  A GLOBAL opcode
    is two text lines, so respelling them in a vendored project is exactly what
    the newer program writes."""
    old = MAGNETIC.read_bytes()
    new = old.replace(b"cGSASIIobj\n", b"cGSASII.GSASIIobj\n").replace(
        b"cnumpy.ma.core\nMaskedArray\n", b"cnumpy.ma\nMaskedArray\n")
    assert new.count(b"cGSASII.GSASIIobj\nG2VarObj\n") == 1
    assert new.count(b"cnumpy.ma\nMaskedArray\n") == 1
    path = tmp_path / "packaged.gpx"
    path.write_bytes(new)
    ours, theirs = read_gsas2_gpx(path), read_gsas2_gpx(MAGNETIC)
    assert ours.constraints == theirs.constraints
    assert ours.phases == theirs.phases


@pytest.mark.parametrize("module", ["GSASII.GSASIIobj", "GSASIIobj"])
def test_another_name_of_the_same_module_is_still_refused(tmp_path, module):
    path = tmp_path / "other.gpx"
    path.write_bytes(b"\x80\x02c" + module.encode() + b"\nLoadID\nq\x00.")
    with pytest.raises(Gsas2GpxError, match=module + r"\.LoadID"):
        read_gsas2_gpx(path)


def test_a_refused_global_is_refused_even_after_good_items(tmp_path):
    """Half a project is not a model, so the file is refused entire."""
    path = tmp_path / "late.gpx"
    with path.open("wb") as handle:
        pickle.dump([["Controls", {"LastSavedUsing": "5000"}]], handle, protocol=2)
        handle.write(b"\x80\x02cos\nsystem\nq\x00.")
    with pytest.raises(Gsas2GpxError, match="os.system"):
        read_gsas2_gpx(path)


def test_a_truncated_stream_names_the_file(tmp_path):
    """Never the parser's own exception (``io/CLAUDE.md`` § Refusals)."""
    good = PBSO4.read_bytes()
    path = tmp_path / "cut.gpx"
    path.write_bytes(good[: len(good) // 3])
    with pytest.raises(Gsas2GpxError, match="cut.gpx"):
        read_gsas2_gpx(path)


def test_an_empty_file_is_refused(tmp_path):
    path = tmp_path / "empty.gpx"
    path.write_bytes(b"")
    with pytest.raises(Gsas2GpxError, match="empty"):
        read_gsas2_gpx(path)


def test_a_missing_file_names_itself(tmp_path):
    with pytest.raises(Gsas2GpxError, match="absent.gpx"):
        read_gsas2_gpx(tmp_path / "absent.gpx")


def test_a_negative_uiso_is_read_as_stated(tmp_path):
    """A real refinement reaches one and GSAS-II stores it, so the reader
    keeps the file's number, unbounded (WP-1534)."""
    atoms = [["Na1", "Na", "XU", 0.0, 0.0, 0.0, 1.0, "m3m", 1, "I",
              -0.004, 0, 0, 0, 0, 0, 0, 12345]]
    path = _write_gpx(tmp_path / "negative.gpx", _minimal_project(atoms=atoms))
    diagnostics = []
    biso = to_structure(read_gsas2_gpx(path),
                        diagnostics=diagnostics).phases[0].atoms[0].biso
    b = -0.004 * 8 * math.pi ** 2
    assert (biso.value, biso.min) == (pytest.approx(b), -math.inf)
    assert not [d for d in diagnostics if "BISO" in d.code]


def test_a_phase_with_no_sites_is_refused(tmp_path):
    path = _write_gpx(tmp_path / "lebail.gpx", _minimal_project(atoms=[]))
    model = read_gsas2_gpx(path)
    assert model.phases[0].atoms == ()
    with pytest.raises(Gsas2GpxError, match="no sites"):
        to_structure(model)


def test_a_pawley_phase_is_refused(tmp_path):
    path = _write_gpx(tmp_path / "pawley.gpx", _minimal_project(doPawley=True))
    with pytest.raises(Gsas2GpxError, match="Pawley"):
        to_structure(read_gsas2_gpx(path))


def test_a_symbol_this_build_cannot_resolve_is_refused(tmp_path):
    path = _write_gpx(tmp_path / "symbol.gpx",
                      _minimal_project(SGData={"SpGrp": "P wobble"}))
    with pytest.raises(Gsas2GpxError, match="P wobble"):
        to_structure(read_gsas2_gpx(path))


def test_a_schema_refusal_is_converted_rather_than_leaked(tmp_path):
    """The class, not a third instance: no pydantic error reaches a caller.

    A negative occupancy is nothing the corpus contains and nothing the reader
    checks for by name.  It must still come back naming the file, because a
    message about a ``Parameter`` tells a caller nothing about which file they
    handed in (``io/CLAUDE.md`` § Refusals — the rule ``read_gsas_prm`` paid for).
    It was an occupancy of 40 until ``Atom.occ`` lost its ceiling (WP-2002);
    the floor of 0 is the bound that stays.
    """
    atoms = [["Na1", "Na", "XU", 0.0, 0.0, 0.0, -0.5, "m3m", 1, "I",
              0.01, 0, 0, 0, 0, 0, 0, 12345]]
    path = _write_gpx(tmp_path / "occ.gpx", _minimal_project(atoms=atoms))
    with pytest.raises(Gsas2GpxError, match="occ.gpx"):
        to_structure(read_gsas2_gpx(path))


# --------------------------------------------------------- what it says it does

def test_excluded_regions_are_read_from_the_limits_tail(tmp_path):
    """``Limits[2:]`` are ranges masked *out*, which no corpus file carries.

    The layout is GSAS-II's own statement rather than a guess — its refinement
    setup reads ``Limits[2:]`` as the excluded list and masks the data inside
    each pair — but none of the 34 tutorial projects has one, so the path is
    exercised here or nowhere.
    """
    tree = _minimal_project()
    tree.append([
        ["PWDR sample.xye", [{"hId": 0, "ranId": 7}, None]],
        ["Limits", [[5.0, 90.0], [10.0, 80.0], [41.0, 43.5]]],
        ["Instrument Parameters", [{"Type": ["PXC", "PXC", 0],
                                    "Lam": [1.5406, 1.5406, 0]}, {}]],
    ])
    model = read_gsas2_gpx(_write_gpx(tmp_path / "excluded.gpx", tree))
    histogram = model.histograms[0]
    assert histogram.limits == (10.0, 80.0)
    assert histogram.measured_limits == (5.0, 90.0)
    assert histogram.excluded_regions == ((41.0, 43.5),)


def test_an_unclassified_tree_item_is_reported_not_dropped(tmp_path):
    """A kind with no stance says so, which is the point of the table."""
    tree = _minimal_project()
    tree.append([["Wombat data", {"nothing": True}]])
    model = read_gsas2_gpx(_write_gpx(tmp_path / "wombat.gpx", tree))
    assert any("Wombat data" in line for line in model.unsupported)


def _sequential(payload: dict) -> list:
    tree = _minimal_project()
    tree.append([["Sequential results", payload]])
    return tree


def test_a_sequential_fit_s_answers_are_not_the_phases_read(tmp_path):
    """GSAS-II's SeqRefine leaves the phases as they were, so a cell read from
    one is the start model's.  An empty table is no sequential fit."""
    for payload, level in (({"histNames": ["PWDR a.xye"]}, "warning"), ({}, "info")):
        notes: list = []
        model = read_gsas2_gpx(_write_gpx(tmp_path / f"{level}.gpx", _sequential(payload)),
                               diagnostics=notes)
        (note,) = notes
        assert note.level == level and len(model.unsupported) == 1
        assert (note.code == "GSAS2_GPX_SEQUENTIAL_NOT_READ") is bool(payload)


def _restrained(**kinds) -> list:
    tree = _minimal_project()
    tree.append([["Restraints", {"widget": kinds}]])
    return tree


def test_only_a_restraint_that_held_something_is_reported(tmp_path):
    """GSAS-II fills a phase's kinds with empty lists as the page is opened."""
    opened = {"Bond": {"wtFactor": 1.0, "Range": 1.1, "Bonds": [], "Use": True},
              "Angle": {"wtFactor": 1.0, "Range": 0.85, "Angles": [], "Use": True}}
    off = {"Bond": {"wtFactor": 1.0, "Bonds": [["a", "b", 1.9, 0.01]], "Use": False}}
    for name, kinds in (("opened", opened), ("off", off)):
        notes: list = []
        model = read_gsas2_gpx(_write_gpx(tmp_path / f"{name}.gpx", _restrained(**kinds)),
                               diagnostics=notes)
        assert notes == [] and model.unsupported == ()

    held = {**opened, "Bond": {**opened["Bond"], "Bonds": [["a", "b", 1.9, 0.01]] * 3}}
    tree = _restrained(**held)
    tree.append([["Wombat data", {"nothing": True}]])
    tree.append([["IMG a.tif", {}]])
    notes = []
    model = read_gsas2_gpx(_write_gpx(tmp_path / "held.gpx", tree), diagnostics=notes)
    assert [(d.level, d.code) for d in notes] == [
        ("info", "GSAS2_GPX_ITEM_NOT_READ"), ("warning", "GSAS2_GPX_RESTRAINT_NOT_CARRIED")]
    assert "Wombat data" in notes[0].message and "IMG a.tif" in notes[0].message
    assert "states restraints" not in notes[0].message
    assert "phase 'widget': 3 Bonds" in notes[1].message
    assert len(model.unsupported) == 3


def test_an_item_with_no_label_is_reported_by_every_pass(tmp_path):
    """A malformed item is reported once and crashes nothing afterwards.

    The reader walks the tree three times: once to build the model, twice more
    to resolve the random-number ids a constraint names. The later passes used
    to assume the shape the first had already reported as unreadable, so a
    project holding a bare ``[42]`` raised ``TypeError`` out of the reader
    rather than a refusal or a report. Found by the review pass.
    """
    tree = _minimal_project()
    tree.append([42])
    tree.append("not a tree item at all")
    model = read_gsas2_gpx(_write_gpx(tmp_path / "malformed.gpx", tree))
    assert sum("could not label" in line for line in model.unsupported) == 2
    assert model.phases[0].name == "widget"


def test_an_empty_atom_row_does_not_reach_a_negative_index(tmp_path):
    """``_atom`` tolerates a short row, so the id pass must tolerate it too."""
    tree = _minimal_project(atoms=[[], ["Na1", "Na", "XU", 0.0, 0.0, 0.0, 1.0,
                                        "m3m", 1, "I", 0.01, 0, 0, 0, 0, 0, 0,
                                        12345]])
    model = read_gsas2_gpx(_write_gpx(tmp_path / "shortrow.gpx", tree))
    assert [a.label for a in model.phases[0].atoms] == ["Na1"]


def test_every_stance_key_is_a_kind_the_reader_computes():
    """The table is keyed by what ``item_kind`` produces, both ways.

    A label like ``Rigid bodies`` is its own key and ``PWDR sample.xye`` keys on
    its first word; a row written under ``Rigid`` would never be looked up, and
    nothing would fail — the item would simply be reported as unclassified.
    """
    for key in TREE_ITEM_STANCE:
        assert item_kind(key) == key, key
    assert item_kind("PWDR sample.xye Bank 1") == "PWDR"
    assert item_kind("Sequential results") == "Sequential results"


def test_the_allow_list_and_the_resolver_agree_both_ways():
    """A declared name is a claim (WP-1076), and this is the claim's test.

    ``ALLOWED_GLOBALS`` is what the module *says* it admits and the resolver is
    what it does admit.  Partitioned both ways, so a name documented but not
    wired refuses a real file, and a name wired but not documented widens the
    trust boundary without saying so.
    """
    resolved = {**_numpy_globals(), **_STATIC_GLOBALS}
    assert set(resolved) == set(ALLOWED_GLOBALS)
    assert all(reason for reason in ALLOWED_GLOBALS.values())
    assert ("os", "system") not in resolved


def test_the_corpus_fixtures_name_nothing_outside_the_allow_list():
    """The two vendored projects exercise the boundary they are here to prove."""
    import pickletools

    for path in (PBSO4, MAGNETIC, SETTING):
        with path.open("rb") as stream:
            names = []
            while stream.read(1):
                stream.seek(stream.tell() - 1)
                for opcode, argument, _ in pickletools.genops(stream):
                    if opcode.name == "GLOBAL":
                        names.append(tuple(str(argument).split(" ", 1)))
        assert names, f"{path.name} names no globals at all"
        assert set(names) <= set(ALLOWED_GLOBALS), sorted(set(names) - set(ALLOWED_GLOBALS))


# ------------------------------------------ the setting the operators state

def test_the_operators_settle_a_symbol_that_names_two_settings():
    """``tests/data/gsas2_mn3o4_setting.gpx`` writes ``I 41/a m d`` bare.

    A bare symbol is two groups and gemmi has to pick one; it picks ``:1``.  The
    project also writes the operations themselves, and they are ``:2`` — so the
    setting is *read* here rather than assumed, and the phase is built under the
    group the file describes (issue #101, WP-1118).
    """
    phase = read_gsas2_gpx(SETTING).phases[0]
    assert phase.space_group == "I 41/a m d"          # the file's own string
    assert phase.space_group_from_operators == "I 41/a m d:2"
    assert phase.resolved_space_group == "I 41/a m d:2"
    assert to_structure(read_gsas2_gpx(SETTING)).phases[0].space_group \
        == "I 41/a m d:2"


def test_reading_the_setting_is_reported_rather_than_done_in_silence():
    diagnostics: list = []
    read_gsas2_gpx(SETTING, diagnostics=diagnostics)
    found = [d for d in diagnostics
             if d.code == "GSAS2_GPX_SETTING_FROM_OPERATORS"]
    assert len(found) == 1
    assert found[0].level == "info"        # nothing lost; the answer improved
    assert "I 41/a m d:2" in found[0].message
    assert found[0].where == ["phases.0.space_group"]
    # and the fit-time report is not also raised about a setting that was read
    assert [d for d in diagnostics
            if d.code == "SPACE_GROUP_SETTING_ASSUMED"] == []

    # and it names what the bare symbol would have resolved to, which is the
    # whole content of the row: the operators overturned that reading
    assert "I 41/a m d:1" in found[0].message


def test_operators_that_confirm_the_bare_reading_do_not_claim_to_overturn_it():
    """Reading a setting is not the same as changing one (WP-1118 review).

    Every rhombohedral GSAS-II phase writes a bare ``R -3 c`` with hexagonal
    operators, and hexagonal axes are what the bare symbol resolves to anyway.
    Saying the phase was built under something "rather than" that reading would
    be a confident wrong statement about a file nothing was taken from.
    """
    phase = Gsas2Phase(
        name="calcite", kind="nuclear", space_group="R -3 c",
        space_group_from_operators="R -3 c:H",
        cell=(4.9896, 4.9896, 17.061, 90.0, 90.0, 120.0),
        refine_cell=False, number=0)
    diagnostics: list = []
    _report_setting("<model>", phase, diagnostics)
    (found,) = diagnostics
    assert found.code == "GSAS2_GPX_SETTING_FROM_OPERATORS"
    assert "confirm that reading" in found.message
    assert "is built under" not in found.message


def test_the_settings_this_file_chooses_between_swap_its_two_sites():
    """Why the choice matters here, where the *composition* cannot show it.

    Mn3O4 is Mn12 O16 under either setting because both cation sites are Mn.
    What differs is which site carries which multiplicity, so a reader that took
    gemmi's ``:1`` would put 8 Mn where the file puts 4.
    """
    import numpy as np

    from rietx.crystallography.symmetry import expand_positions, get_spacegroup

    sites = [(0.0, 0.75, 0.125), (0.0, 0.0, 0.5), (0.0, 0.02775, 0.25924)]
    counts = {s: [len(expand_positions(get_spacegroup(s), np.array(p)))
                  for p in sites]
              for s in ("I 41/a m d:1", "I 41/a m d:2")}
    assert counts["I 41/a m d:1"] == [8, 4, 16]
    assert counts["I 41/a m d:2"] == [4, 8, 16]


def test_a_single_setting_symbol_says_nothing_either_way():
    """The vendored PbSO4 is ``P n m a``, which the tables hold once."""
    diagnostics: list = []
    phase = read_gsas2_gpx(PBSO4, diagnostics=diagnostics).phases[0]
    assert phase.space_group_from_operators is None
    assert phase.resolved_space_group == "P n m a"
    assert [d for d in diagnostics if "SETTING" in d.code] == []


#: ``F d d d:2``'s coset representatives, written out rather than generated.  A
#: fixture built from gemmi could only show the reader agreeing with itself
#: (``io/CLAUDE.md`` § Adding a format, rule 4), so these come from the tables,
#: in GSAS-II's own ``(rotation, translation)`` shape; the F centring and the
#: inversion are the ``SGCen``/``SGInv`` entries beside them, as GSAS-II stores
#: them.
_FDDD_2_OPS = [
    ([[1, 0, 0], [0, 1, 0], [0, 0, 1]], [0.0, 0.0, 0.0]),
    ([[-1, 0, 0], [0, -1, 0], [0, 0, 1]], [0.75, 0.75, 0.0]),
    ([[-1, 0, 0], [0, 1, 0], [0, 0, -1]], [0.75, 0.0, 0.75]),
    ([[1, 0, 0], [0, -1, 0], [0, 0, -1]], [0.0, 0.75, 0.75]),
]
_FDDD_CEN = [[0.0, 0.0, 0.0], [0.0, 0.5, 0.5], [0.5, 0.0, 0.5], [0.5, 0.5, 0.0]]
_FDDD_CELL = [True, 7.7127, 8.54329, 8.53643, 90.0, 90.0, 90.0, 562.48]


def test_operators_written_from_the_tables_pick_the_same_setting(tmp_path):
    """The corpus case, reproduced from the tables instead of from a file."""
    project = _minimal_project(
        SGData={"SpGrp": "F d d d", "SGOps": _FDDD_2_OPS,
                "SGCen": _FDDD_CEN, "SGInv": True},
        Cell=list(_FDDD_CELL))
    path = _write_gpx(tmp_path / "fddd.gpx", project)
    assert read_gsas2_gpx(path).phases[0].space_group_from_operators \
        == "F d d d:2"


def test_operators_matching_no_setting_leave_the_symbol_assumed(tmp_path):
    """A shape no corpus file has, so it is written here.

    Half of ``F d d d:2`` is a subgroup and no setting of the symbol, so the
    operators settle nothing — and the honest answer is the ordinary assumption
    with the ordinary report, not a confident wrong pin.
    """
    project = _minimal_project(
        SGData={"SpGrp": "F d d d", "SGOps": _FDDD_2_OPS[:2],
                "SGCen": _FDDD_CEN, "SGInv": True},
        Cell=list(_FDDD_CELL))
    path = _write_gpx(tmp_path / "partial.gpx", project)
    diagnostics: list = []
    phase = read_gsas2_gpx(path, diagnostics=diagnostics).phases[0]
    assert phase.space_group_from_operators is None
    assert phase.resolved_space_group == "F d d d"
    codes = [d.code for d in diagnostics]
    assert "SPACE_GROUP_SETTING_ASSUMED" in codes
    assert "GSAS2_GPX_SETTING_FROM_OPERATORS" not in codes


def test_a_phase_stating_no_operators_at_all_is_still_read(tmp_path):
    """``SGData`` with only ``SpGrp`` is what every other project reader has."""
    path = _write_gpx(tmp_path / "bare.gpx",
                      _minimal_project(SGData={"SpGrp": "F d d d"},
                                       Cell=list(_FDDD_CELL)))
    diagnostics: list = []
    phase = read_gsas2_gpx(path, diagnostics=diagnostics).phases[0]
    assert phase.space_group_from_operators is None
    assert [d.code for d in diagnostics].count("SPACE_GROUP_SETTING_ASSUMED") == 1


# ------------------------------------------ the phase CIF GSAS-II imports
#
# GSAS-II has no text project format, so the write direction is the pair it
# imports: this CIF for the phases and an `.instprm` for the machine
# (`test_gsas2_instprm.py`). The round trip is through `structure_from_cif`,
# and the setting is checked where GSAS-II checks it — in the operations.


def _spinel() -> rx.Structure:
    """Origin choice 2, the setting a bare ``F d -3 m`` cannot state here.

    The case issue #217 measured: read as choice 1 the 8a and 16d
    multiplicities swap, so AB₂O₄ becomes A₂BO₄ under a fit that converges.
    """
    def p(v):
        return rx.Parameter(value=v)

    def site(label, species, x, y, z):
        return rx.Atom(label=label, species=species, x=p(x), y=p(y), z=p(z))

    return rx.Structure(phases=[rx.Phase(
        name="spinel", space_group="F d -3 m:2",
        cell=rx.Cell(a=p(8.0831), b=p(8.0831), c=p(8.0831),
                     alpha=p(90.0), beta=p(90.0), gamma=p(90.0)),
        atoms=[site("Mg1", "Mg", 0.125, 0.125, 0.125),
               site("Al1", "Al", 0.5, 0.5, 0.5),
               site("O1", "O", 0.2624, 0.2624, 0.2624)])])


def test_the_phase_cif_round_trips_a_structure(tmp_path):
    out = tmp_path / "phases.cif"
    original = rx.Structure.from_cif(str(DATA / "fluorapatite.cif"))
    rx.write_gsas2_phase_cif(original, out)
    back = rx.Structure.from_cif(str(out))

    (a, b) = (original.phases[0], back.phases[0])
    assert b.space_group == a.space_group
    assert b.cell.a.value == pytest.approx(a.cell.a.value, rel=1e-9)
    assert b.cell.c.value == pytest.approx(a.cell.c.value, rel=1e-9)
    assert [at.label for at in b.atoms] == [at.label for at in a.atoms]
    for site, was in zip(b.atoms, a.atoms, strict=True):
        assert site.x.value == pytest.approx(was.x.value, abs=5e-7)
        assert site.biso.value == pytest.approx(was.biso.value, abs=5e-5)


def test_the_setting_travels_in_the_operations_beside_a_bare_symbol(tmp_path):
    """One symbol both programs can parse, and the operations to settle it.

    GSAS-II resolves a bare two-origin symbol to origin choice 2 and 5.6.3
    answered a colon-suffixed one by setting the phase to ``P 1``; gemmi
    resolves the same bare symbol to choice 1.  So the file states the bare
    symbol, under the current tag alone, and the operations state the setting.
    Measured with GSAS-II's own importer, at 5.6.3 and at 2026-12-25's source:
    over 557 settings it reads this file and the one that also carried the
    deprecated ``_symmetry_space_group_name_H-M`` as the same phase (WP-1933).
    """
    out = tmp_path / "spinel.cif"
    diagnostics: list = []
    rx.write_gsas2_phase_cif(_spinel(), out, diagnostics=diagnostics)
    block = gemmi.cif.read(str(out)).sole_block()

    assert block.find_value("_symmetry_space_group_name_H-M") is None
    assert block.find_value("_space_group_name_H-M_alt").strip("'") == "F d -3 m"
    ops = [row.str(0) for row in
           block.find("_space_group_symop_", ["operation_xyz"])]
    # gemmi holds an operation's rotation and translation over ``DEN``, which
    # is what ``operator_keys`` divides them by
    keys = {operator_key([[v / op.DEN for v in row] for row in op.rot],
                         [t / op.DEN for t in op.tran])
            for op in (gemmi.Op(t) for t in ops)}
    assert setting_from_operators("F d -3 m", keys) == "F d -3 m:2"

    # and this package reads its own file back into the setting it wrote,
    # which is the difference between MgAl2O4 and Mg2AlO4 (issue #217)
    back = rx.Structure.from_cif(str(out)).phases[0]
    assert back.space_group == "F d -3 m:2"
    counts = phase_zmv(back.space_group, back.cell.lengths_angles(),
                       [(a.species, a.x.value, a.y.value, a.z.value,
                         a.occ.value) for a in back.atoms]).element_counts
    assert counts == {"Mg": 8.0, "Al": 16.0, "O": 32.0}
    (row,) = [d for d in diagnostics
              if d.code == "GSAS2_CIF_SETTING_IN_OPERATORS"]
    assert "F d -3 m:1" in row.message


@pytest.mark.parametrize("symbol", [
    sg.xhm() for sg in gemmi.spacegroup_table()
    if ":" in sg.xhm() and sg.ext != "R"])
def test_every_setting_a_bare_symbol_drops_is_read_back(tmp_path, symbol):
    """The file writes ``F d -3 m`` for both origins, so the operations alone
    carry the choice, for every symbol that has one."""
    sg = gemmi.SpaceGroup(symbol)
    lengths = {"cubic": (5.1, 5.1), "orthorhombic": (6.2, 7.3)}.get(
        sg.crystal_system_str(), (5.1, 7.3))
    hexagonal = sg.crystal_system_str() == "trigonal"
    structure = _one_site("Fe")
    phase = structure.phases[0]
    phase.space_group = symbol
    phase.cell = rx.Cell(
        a=rx.Parameter(value=5.1), b=rx.Parameter(value=lengths[0]),
        c=rx.Parameter(value=lengths[1]), alpha=rx.Parameter(value=90.0),
        beta=rx.Parameter(value=90.0),
        gamma=rx.Parameter(value=120.0 if hexagonal else 90.0))
    out = tmp_path / "s.cif"
    rx.write_gsas2_phase_cif(structure, out)
    assert ":" not in gemmi.cif.read(str(out)).sole_block().find_value(
        "_space_group_name_H-M_alt")
    # the operations, since C c c a and C c c b share one set at origin 1
    back = gemmi.SpaceGroup(rx.Structure.from_cif(out).phases[0].space_group)
    assert set(back.operations()) == set(sg.operations())


def test_the_phase_cif_states_no_formula_and_no_multiplicity(tmp_path):
    """GSAS-II names a phase after ``_chemical_formula_sum`` where a file
    states one (measured: fluorapatite arrived as ``Ca5 F O12 P3``), and warns
    of a multiplicity it checks before it moves an origin-1 phase to origin 2.
    Without the two the phase keeps its block name and imports with no warning."""
    out = tmp_path / "spinel.cif"
    rx.write_gsas2_phase_cif(_spinel(), out)
    block = gemmi.cif.read(str(out)).sole_block()
    assert block.name == "spinel"
    assert block.find_value("_chemical_formula_sum") is None
    assert not block.find_values("_atom_site_site_symmetry_multiplicity")


@pytest.mark.parametrize("symbol, said", [
    ("F d -3 m:1", "moves its atoms to origin 2"),
    ("P n -3:1", "restate it in origin 2 before writing"),
    ("F d -3 m:2", None)])
def test_the_note_says_what_gsas2_does_with_origin_one(tmp_path, symbol, said):
    """Measured on its importer (WP-1933): an origin-1 phase is moved to origin
    2, and ``P n -3`` is not, so its multiplicities come out wrong there."""
    structure = _spinel()
    clear = _one_site("Fe").phases[0]
    phase = _one_site("O").phases[0]
    phase.name, phase.space_group = "two", symbol
    structure.phases = [clear, phase]
    found: list = []
    rx.write_gsas2_phase_cif(structure, tmp_path / "p.cif", diagnostics=found)
    (row,) = [d for d in found if d.code == "GSAS2_CIF_SETTING_IN_OPERATORS"]
    assert row.where == ["phases.1.space_group"]
    if said is None:
        assert "GSAS-II" not in row.message
    else:
        assert said in row.message


def test_an_unambiguous_symbol_says_nothing_about_its_setting(tmp_path):
    diagnostics: list = []
    rx.write_gsas2_phase_cif(
        rx.Structure.from_cif(str(DATA / "fluorapatite.cif")),
        tmp_path / "fap.cif", diagnostics=diagnostics)
    assert not [d for d in diagnostics
                if d.code == "GSAS2_CIF_SETTING_IN_OPERATORS"]


def test_the_phase_cif_says_what_it_could_not_state(tmp_path):
    diagnostics: list = []
    structure = _spinel()
    structure.phases[0].extinction = rx.Parameter(value=0.1, min=0.0)
    rx.write_gsas2_phase_cif(structure, tmp_path / "said.cif",
                             diagnostics=diagnostics)
    (row,) = [d for d in diagnostics if d.code == "GSAS2_CIF_FIELD_NOT_WRITTEN"]
    assert row.level == "warning"
    assert "extinction" in row.message
    assert "refine flags" not in row.message   # no phase CIF states them

    # a model carrying nothing beyond what no CIF states writes in silence
    # (WP-2006 Ruling 9)
    quiet: list = []
    rx.write_gsas2_phase_cif(_spinel(), tmp_path / "quiet.cif", diagnostics=quiet)
    assert [d for d in quiet if d.code == "GSAS2_CIF_FIELD_NOT_WRITTEN"] == []


def test_a_term_at_its_off_state_is_no_loss_to_the_phase_cif(tmp_path):
    """r = 1, a texture of zeros and an extinction of zero change no pattern, so
    neither the diagnostic nor the export dialog's lines name them."""
    from rietx.io.projects.gsas2 import _carried_extras
    from rietx.schemas.structure import (
        PreferredOrientation,
        SphericalHarmonicTexture,
    )

    structure = _spinel()
    phase = structure.phases[0]
    phase.extinction = rx.Parameter(value=0.0, min=0.0)
    phase.texture = SphericalHarmonicTexture(
        order=4, coefficients={"c4_0": rx.Parameter(value=0.0)})
    assert _carried_extras(phase) == set()
    found: list = []
    rx.write_gsas2_phase_cif(structure, tmp_path / "off.cif", diagnostics=found)
    assert [d for d in found if d.code == "GSAS2_CIF_FIELD_NOT_WRITTEN"] == []

    phase.texture = None
    phase.preferred_orientation = PreferredOrientation(axis=(1, 1, 1))
    assert _carried_extras(phase) == set()
    phase.preferred_orientation.r.value = 0.8
    assert _carried_extras(phase) == {"preferred_orientation"}


def test_the_phase_cif_refuses_a_non_finite_value(tmp_path):
    """``repr`` spells it ``inf`` and no CIF reader parses that — the refusal
    every writer here makes, and the only one a phase CIF needs."""
    structure = _spinel()
    structure.phases[0].atoms[0].biso.max = float("inf")
    structure.phases[0].atoms[0].biso.value = float("inf")
    with pytest.raises(ValueError, match="inf"):
        rx.write_gsas2_phase_cif(structure, tmp_path / "bad.cif")


def test_two_phases_of_one_name_get_two_blocks(tmp_path):
    """A CIF block name is a key, and gemmi answers a duplicate with a bare
    ``RuntimeError`` — so a two-phase mixture of one material under one name
    never reached a file. The phase index is what distinguishes them."""
    structure = _spinel()
    structure.phases.append(structure.phases[0].model_copy(deep=True))
    out = tmp_path / "twice.cif"
    rx.write_gsas2_phase_cif(structure, out)
    blocks = [b.name for b in gemmi.cif.read(str(out))]
    assert len(blocks) == 2 and len(set(blocks)) == 2


def test_a_site_label_a_cif_loop_cannot_carry_is_refused(tmp_path):
    """`write_structure_block` adds a label and a species as **bare** loop
    values, so whitespace in one splits the row and no reader can parse the
    block back. The three sibling writers refuse the same shape by name."""
    structure = _spinel()
    structure.phases[0].atoms[0].label = "Mg 1"
    with pytest.raises(ValueError, match="splits the row"):
        rx.write_gsas2_phase_cif(structure, tmp_path / "bad.cif")


# ------------------------------------ what GSAS-II's CIF import reads (#553)
#
# GSAS-II 5.6.3's importer (scriptable `add_phase`, run as a black box) made
# `7Li`/`2H`/`60Ni`/`7Li1+` into H and `Cu+` into C, saying so only on stdout,
# while this package's own `structure_from_cif` read every one back unchanged.
# So the round trip cannot see it and these pin the written symbol instead.

def _one_site(species: str) -> rx.Structure:
    return rx.Structure(phases=[rx.Phase(
        name="syn", space_group="Pm-3m", cell=rx.Cell.cubic(4.0),
        atoms=[rx.Atom(label="A1", species=species, x=rx.Parameter(value=0.0),
                       y=rx.Parameter(value=0.0), z=rx.Parameter(value=0.0),
                       biso=rx.Parameter(value=0.5, min=0.0, max=25.0))])])


def _type_symbol(path: Path) -> str:
    block = gemmi.cif.read(str(path)).sole_block()
    return gemmi.cif.as_string(block.find_values("_atom_site_type_symbol")[0])


@pytest.mark.parametrize("species, written", [
    ("Zr4+", "Zr4+"), ("O2-", "O2-"), ("Cu1+", "Cu1+"), ("Mn", "Mn"),
    ("D", "D"), ("2H", "D"),
    # WP-1527: the atom rietx computes, in the measured `Cu1+` form. A
    # digitless ion is the tabulated one; an untabulated ion is neutral.
    ("Cu+", "Cu1+"), ("Na+", "Na1+"), ("Fe+", "Fe"),
])
def test_the_type_symbol_is_one_gsas2_imports_as_that_species(tmp_path, species,
                                                              written):
    """Measured: GSAS-II stores these as Zr+4, O-2, Cu+1, Mn and D, with no
    'not found' line. `2H` is written `D`, the one isotope label it takes."""
    out = tmp_path / "one.cif"
    rx.write_gsas2_phase_cif(_one_site(species), out)
    assert _type_symbol(out) == written


@pytest.mark.parametrize("species, back, named", [
    ("Cu+", "Cu1+", False), ("Fe+", "Fe", True)])
def test_a_substituted_ion_is_written_neutral_and_named(tmp_path, species,
                                                        back, named):
    """The maintainer's rule (WP-1527, 2026-10-03): no species is refused for
    its charge. `Cu+` reads back as the ion; `Fe+`, which rietx computes as
    neutral Fe, is written so and named."""
    found: list = []
    out = tmp_path / "one.cif"
    rx.write_gsas2_phase_cif(_one_site(species), out, diagnostics=found)
    assert rx.Structure.from_cif(out).phases[0].atoms[0].species == back
    rows = [d for d in found if d.code == "GSAS2_CIF_SPECIES_WRITTEN_NEUTRAL"]
    assert [d.where for d in rows] == (
        [["phases.0.atoms.A1.species"]] if named else [])


@pytest.mark.parametrize("species, respelled", [
    ("2H", True), ("D", False), ("H", None)])
def test_a_deuterium_site_is_named_with_gsas2s_own_b(species, respelled):
    """``2H`` → ``D`` is a respelling onto GSAS-II's D, whose b is 6.681 fm
    against Sears's 6.671 (#569 review, follow-up 1): an info row names
    every site written D, and a site that is not deuterium gets none."""
    from rietx.io.projects.gsas2 import from_structure
    found: list = []
    from_structure(_one_site(species), diagnostics=found)
    rows = [d for d in found if d.code == "GSAS2_CIF_DEUTERIUM_AS_D"]
    if respelled is None:
        assert rows == []
        return
    (row,) = rows
    assert row.level == "info" and row.where == ["phases.0.atoms.A1"]
    assert "6.681" in row.message and "6.671" in row.message
    assert ("respelled from 2H" in row.message) is respelled


@pytest.mark.parametrize("species, match", [
    ("7Li", "is an isotope"), ("60Ni", "is an isotope"),
    ("7Li1+", "is an isotope"), ("157Gd", "is an isotope"),
])
def test_a_species_gsas2_would_import_as_another_element_is_refused(tmp_path,
                                                                    species, match):
    with pytest.raises(ValueError, match=match) as exc:
        rx.write_gsas2_phase_cif(_one_site(species), tmp_path / "bad.cif")
    assert "phases.0.atoms.A1 ('A1')" in str(exc.value)
    if "isotope" in match:
        assert "General" in str(exc.value) and "Isotope" in str(exc.value)
    assert not (tmp_path / "bad.cif").exists()


# ------------------- a rhombohedral-axes phase: GSAS-II's CIF import has no such axes


def _corundum_type_rhombohedral() -> rx.Phase:
    cell = rx.Cell(a=rx.Parameter(value=5.4226), b=rx.Parameter(value=5.4226),
                   c=rx.Parameter(value=5.4226), alpha=rx.Parameter(value=55.2757),
                   beta=rx.Parameter(value=55.2757), gamma=rx.Parameter(value=55.2757))

    def site(label, species, xyz):
        return rx.Atom(label=label, species=species, x=rx.Parameter(value=xyz[0]),
                       y=rx.Parameter(value=xyz[1]), z=rx.Parameter(value=xyz[2]),
                       biso=rx.Parameter(value=0.4))
    return rx.Phase(name="corundum-type", space_group="R -3 c:R", cell=cell,
                    atoms=[site("M1", "Fe3+", (0.1448, 0.1448, 0.1448)),
                           site("O1", "O2-", (0.9407, 0.5593, 0.25))])


def test_a_rhombohedral_axes_phase_is_written_in_hexagonal_axes(tmp_path):
    """GSAS-II 5.6.3's importer gives up on ``R -3 c :R`` ("Numbers of symmetry
    elements from input (12) does not match GSAS-II's list (36) … a space group
    setting not compatible with GSAS-II"; scriptable ``add_phase``, black box).
    The CIF states the hexagonal cell of the same lattice instead, and the
    diagnostic names it."""
    found: list = []
    out = tmp_path / "r.cif"
    rx.write_gsas2_phase_cif(rx.Structure(phases=[_corundum_type_rhombohedral()]),
                             out, diagnostics=found)
    [note] = [d for d in found if d.code == "GSAS2_CIF_RHOMBOHEDRAL_RESTATED"]
    # a phase CIF states no refine flag and no scale, so it claims neither
    assert note.level == "info"
    assert "held" not in note.message and "scale" not in note.message
    assert note.where == ["phases.0"]
    text = out.read_text(encoding="utf-8")
    assert "'R -3 c'" in text and "_cell_angle_gamma 120" in text
    back = rx.Structure.from_cif(out).phases[0]
    a, _b, c, alpha, beta, gamma = back.cell.lengths_angles()
    assert (a, c) == (pytest.approx(5.03089, abs=2e-5),
                      pytest.approx(13.73724, abs=2e-5))
    assert (alpha, beta, gamma) == (90.0, 90.0, 120.0)
    assert len(back.atoms) == 2 and back.atoms[0].x.value == 0.0


def test_a_hexagonal_phase_gets_no_restatement_note(tmp_path):
    found: list = []
    phase = _corundum_type_rhombohedral().model_copy(update={
        "space_group": "R -3 c:H", "cell": rx.Cell(
            a=rx.Parameter(value=5.0309), b=rx.Parameter(value=5.0309),
            c=rx.Parameter(value=13.7372), alpha=rx.Parameter(value=90.0),
            beta=rx.Parameter(value=90.0), gamma=rx.Parameter(value=120.0))})
    rx.write_gsas2_phase_cif(rx.Structure(phases=[phase]), tmp_path / "h.cif",
                             diagnostics=found)
    assert not [d for d in found if "RHOMBOHEDRAL" in d.code]


@pytest.mark.parametrize("symbol", ["R -3 c:R", "R -3 c:H"])
def test_an_r_phase_is_not_reported_as_read_two_ways(tmp_path, symbol):
    """GSAS-II 5.8.4's ``SpcGroup("R -3 c")`` gives the R-centred trigonal
    group on hexagonal axes, three centring vectors (black box), and gemmi
    reads the bare symbol as ``:H`` too. A ``:R`` phase is restated first, so
    the bare symbol the CIF writes is read one way by both programs. The
    setting note is for origin choices, and it said nothing true of an axis
    choice (#716)."""
    found: list = []
    phase = _corundum_type_rhombohedral()
    if symbol.endswith(":H"):
        phase = phase.model_copy(update={
            "space_group": symbol, "cell": rx.Cell(
                a=rx.Parameter(value=5.0309), b=rx.Parameter(value=5.0309),
                c=rx.Parameter(value=13.7372), alpha=rx.Parameter(value=90.0),
                beta=rx.Parameter(value=90.0), gamma=rx.Parameter(value=120.0))})
    rx.write_gsas2_phase_cif(rx.Structure(phases=[phase]), tmp_path / "r.cif",
                             diagnostics=found)
    assert not [d for d in found if d.code == "GSAS2_CIF_SETTING_IN_OPERATORS"]


# ------------------- a spherical-harmonics texture, through GSAS-II's own P (WP-1960)
#
# ``Pref.Ori.`` is [kind, MD ratio, flag, MD axis, SH order, {C(l,n): value},
# penalty hkls, penalty tolerance], one flag serving either kind (GSAS-II 5.8.4
# reads it so in ``GSASIIstrIO``; the committed projects carry the MD form).
# No project in the corpus states an SH entry, so the trees are written here.
# The numbers come from ``gsas2_sh_texture.json``: GSAS-II's ``SHPOcal`` P for
# each Laue class, which the carried texture must reproduce.

def _sh_golden() -> list[dict]:
    with (DATA / "gsas2_sh_texture.json").open(encoding="utf-8") as handle:
        return json.load(handle)["cases"]


def _textured_project(symbol: str, cell, histograms: dict[str, tuple[str, list]]) -> list:
    """A one-phase tree whose phase carries ``Pref.Ori.`` in each histogram."""
    tree = _minimal_project(SGData={"SpGrp": symbol}, Cell=[False, *cell, 100.0])
    phase = tree[1][1][1]
    for name, (geometry, prefo) in histograms.items():
        phase["Histograms"][name] = {"Pref.Ori.": prefo, "Use": True}
        tree.append([
            [name, [{"hId": len(tree), "ranId": len(tree)}, None]],
            ["Instrument Parameters", [{"Type": ["PXC", "PXC", 0],
                                        "Lam": [1.5406, 1.5406, 0]}, {}]],
            ["Sample Parameters", {"Type": geometry}]])
    return tree


def _sh(order: int, coefficients: dict, refined: bool = True) -> list:
    return ["SH", 1.0, refined, [0, 0, 1], order, dict(coefficients), [""], 0.1]


def _rietx_symbol(case: dict) -> str:
    """GSAS-II spells rhombohedral axes ``R -3 R``, gemmi ``R -3:R``."""
    symbol = case["symbol"]
    return symbol[:-2] + ":R" if symbol.endswith(" R") else symbol


def _carried_p(phase, hkl, cell):
    from rietx.crystallography.spherical_harmonics import texture_basis
    from rietx.model.preferred_orientation import (
        TEXTURE_SAMPLE_PSI_DEG,
        texture_factors,
        texture_term_weights,
    )
    basis = texture_basis(phase.space_group, phase.texture.order, cell)
    weights = texture_term_weights([t.degree for t in basis.terms],
                                   TEXTURE_SAMPLE_PSI_DEG["bragg_brentano"])
    c = np.array([phase.texture.coefficients[name].value
                  if name in phase.texture.coefficients else 0.0
                  for name in basis.names])
    k = basis.at_reflections(np.array(hkl), cell)
    return np.asarray(texture_factors(k, weights, c))


def test_an_sh_entry_reads_its_order_and_coefficients(tmp_path):
    """The order and coefficients, where the record used to hold the stale MD slots."""
    tree = _textured_project("P m m m", (4.0, 5.0, 6.0, 90.0, 90.0, 90.0), {
        "PWDR a.xye": ("Bragg-Brentano", _sh(4, {"C(2,0)": 0.3, "C(4,2)": -0.1})),
        "PWDR b.xye": ("Bragg-Brentano",
                       ["MD", 0.8, True, [0, 0, 1], 0, {}, [""], 0.1])})
    model = read_gsas2_gpx(_write_gpx(tmp_path / "sh.gpx", tree))
    sh = model.hap[("widget", "PWDR a.xye")]
    assert sh.texture == Gsas2Texture(4, {"C(2,0)": 0.3, "C(4,2)": -0.1}, True)
    assert sh.preferred_orientation is None
    md = model.hap[("widget", "PWDR b.xye")]
    assert md.texture is None
    assert md.preferred_orientation == ("MD", 0.8, True, (0, 0, 1))


@pytest.mark.parametrize("case", _sh_golden(), ids=lambda c: c["label"])
def test_a_carried_texture_is_gsas2s_multiplier(tmp_path, case):
    """P under `bragg_brentano` equals GSAS-II's `Bragg` P, to its single precision.

    Where GSAS-II's own function takes two values on one orbit, the texture is
    reported and not carried, and the report names exactly the terms the golden
    measured as non-invariant.
    """
    cell = tuple(case["cell"])
    tree = _textured_project(_rietx_symbol(case), cell, {
        "PWDR t.xye": ("Bragg-Brentano", _sh(8, case["coefficients"]))})
    notes: list = []
    structure = to_structure(read_gsas2_gpx(_write_gpx(tmp_path / "t.gpx", tree)),
                             diagnostics=notes)
    phase = structure.phases[0]
    if case["noninvariant"]:
        assert phase.texture is None
        (note,) = [d for d in notes if d.code == "GSAS2_GPX_TEXTURE_NOT_CARRIED"]
        named = {g for g in case["names"] if g in note.message}
        assert named == set(case["noninvariant"])
        return
    assert "GSAS2_GPX_TEXTURE_CONVERTED" in {d.code for d in notes}
    # WP-2341 B2: the reader carries the file's flag again
    assert all(p.vary is None for p in phase.texture.coefficients.values())
    p = _carried_p(phase, case["hkl"], cell)
    assert np.allclose(p, case["p"]["Bragg"], atol=2e-5)
    assert np.max(np.abs(p - 1.0)) > 1e-3  # the texture moved P, 50× the tolerance


def test_the_invariant_terms_of_a_defective_class_are_carried(tmp_path):
    """In 2/m only GSAS-II's n ≠ 0 functions are defective, so n = 0 alone carries."""
    tree = _textured_project("P 1 2/m 1", (5.0, 6.0, 7.0, 90.0, 104.0, 90.0), {
        "PWDR t.xye": ("Bragg-Brentano",
                       _sh(4, {"C(2,0)": 0.4, "C(2,2)": 0.0, "C(4,0)": -0.2}))})
    structure = to_structure(read_gsas2_gpx(_write_gpx(tmp_path / "m.gpx", tree)))
    coefficients = structure.phases[0].texture.coefficients
    assert set(coefficients) == {"c2_0", "c4_0"}
    assert coefficients["c2_0"].value == pytest.approx(0.4 * -0.5)
    assert coefficients["c4_0"].value == pytest.approx(-0.2 * 3 / 8)


@pytest.mark.parametrize("histograms, why", [
    ({"PWDR d.xye": ("Debye-Scherrer", _sh(4, {"C(2,0)": 0.3}))}, "ψ = θ"),
    ({"PWDR a.xye": ("Bragg-Brentano", _sh(4, {"C(2,0)": 0.3})),
      "PWDR b.xye": ("Bragg-Brentano", _sh(4, {"C(2,0)": 0.2}))},
     "different coefficients"),
    ({"PWDR a.xye": ("Bragg-Brentano", _sh(4, {"C(2,0)": 0.3})),
      "PWDR b.xye": ("Bragg-Brentano", ["MD", 1.0, False, [0, 0, 1], 0, {}, [""], 0.1])},
     "different coefficients"),
    ({"PWDR a.xye": ("Bragg-Brentano", _sh(5, {"C(2,0)": 0.3}))}, "even orders"),
], ids=["debye-scherrer", "two-histograms-disagree", "one-histogram-has-none",
        "odd-order"])
def test_a_texture_no_constant_converts_is_reported(tmp_path, histograms, why):
    tree = _textured_project("P 4/m m m", (4.0, 4.0, 6.0, 90.0, 90.0, 90.0), histograms)
    notes: list = []
    structure = to_structure(read_gsas2_gpx(_write_gpx(tmp_path / "r.gpx", tree)),
                             diagnostics=notes)
    assert structure.phases[0].texture is None
    (note,) = [d for d in notes if d.code == "GSAS2_GPX_TEXTURE_NOT_CARRIED"]
    assert note.level == "warning" and why in note.message


def test_two_histograms_stating_one_texture_carry_it(tmp_path):
    """One flag set and one clear is one texture, and it merges free."""
    tree = _textured_project("P 4/m m m", (4.0, 4.0, 6.0, 90.0, 90.0, 90.0), {
        "PWDR a.xye": ("Bragg-Brentano", _sh(4, {"C(2,0)": 0.3}, refined=False)),
        "PWDR b.xye": ("Bragg-Brentano", _sh(4, {"C(2,0)": 0.3}, refined=True))})
    structure = to_structure(read_gsas2_gpx(_write_gpx(tmp_path / "two.gpx", tree)))
    (c,) = structure.phases[0].texture.coefficients.values()
    assert c.value == pytest.approx(-0.15)
    # WP-2341 B2: the reader carries the file's flag again
    assert c.vary is None


def test_a_numpy_integer_order_is_read(tmp_path):
    tree = _textured_project("P 4/m m m", (4.0, 4.0, 6.0, 90.0, 90.0, 90.0), {
        "PWDR a.xye": ("Bragg-Brentano", _sh(np.int64(4), {"C(2,0)": 0.3}))})
    model = read_gsas2_gpx(_write_gpx(tmp_path / "np.gpx", tree))
    assert model.hap[("widget", "PWDR a.xye")].texture.order == 4


@pytest.mark.parametrize("geometry", ["Bragg-Brentano", "Debye-Scherrer"])
@pytest.mark.parametrize("coefficients", [{}, {"C(2,0)": 0.0}], ids=["empty", "zero"])
def test_a_texture_that_is_one_everywhere_raises_nothing(tmp_path, geometry, coefficients):
    """Order 5 and a θ-following sample angle are both reasons to drop a real texture."""
    tree = _textured_project("P 4/m m m", (4.0, 4.0, 6.0, 90.0, 90.0, 90.0), {
        "PWDR a.xye": (geometry, _sh(5, coefficients))})
    notes: list = []
    structure = to_structure(read_gsas2_gpx(_write_gpx(tmp_path / "f.gpx", tree)),
                             diagnostics=notes)
    assert structure.phases[0].texture is None
    assert not [d for d in notes if d.code.startswith("GSAS2_GPX_TEXTURE")]


def test_a_cubic_order_2_entry_loses_nothing_and_raises_nothing(tmp_path):
    tree = _textured_project("P m -3 m", (4.0, 4.0, 4.0, 90.0, 90.0, 90.0), {
        "PWDR c.xye": ("Bragg-Brentano", _sh(2, {}))})
    notes: list = []
    structure = to_structure(read_gsas2_gpx(_write_gpx(tmp_path / "c.gpx", tree)),
                             diagnostics=notes)
    assert structure.phases[0].texture is None
    assert not [d for d in notes if d.code.startswith("GSAS2_GPX_TEXTURE")]


# ------------------------------------- equations stored with a sequential fit (WP-2106)
#
# The layout is read off a public file's contents: the GSAS-II tutorials' "TOF
# Sequential Single Peak Fit" project (steel.gpx) stores one equation, an
# ExpressionObj in `SeqParFitEqList` with `expression`, `freeVars` (label →
# [name, value, refine flag]), `assgnVars` (label → table column) and `depVar`,
# whose dependent is a pseudo-variable in `SeqPseudoVars`.  The numbers below
# are synthetic.

class _StoredExpression:
    """Pickled under GSAS-II's own name, as the file carries it."""


def _expression_obj(monkeypatch, **attrs):
    import sys
    import types

    module = types.ModuleType("GSASIIobj")
    _StoredExpression.__module__ = "GSASIIobj"
    _StoredExpression.__qualname__ = _StoredExpression.__name__ = "ExpressionObj"
    module.ExpressionObj = _StoredExpression
    monkeypatch.setitem(sys.modules, "GSASIIobj", module)
    obj = _StoredExpression()
    obj.__dict__.update({"expression": "", "freeVars": {}, "assgnVars": {}, "depVar": None,
                         "compiledExpr": None, "lastError": ("", ""),
                         "distance_atoms": None, "distance_dict": None, **attrs})
    return obj


def _sequential_project(monkeypatch, *equations, pseudo=None,
                        item="Sequential peak fit results"):
    tree = _minimal_project()
    tree.append([[item, {"histNames": ["PWDR a.gda Bank 1"],
                         "SeqParFitEqList": list(equations),
                         "SeqPseudoVars": pseudo or {}, "variableLabels": {}}]])
    return tree


def test_a_stored_equation_is_read_into_the_trajectory_fits_input(tmp_path, monkeypatch):
    strain = _expression_obj(monkeypatch, expression="(x-30000)/30000",
                             assgnVars={"x": "pos0"})
    line = _expression_obj(monkeypatch, expression="m*y+b", depVar="(x-30000)/30000",
                           freeVars={"b": ["b", 2e-5, True], "m": ["m", 4e-6, False]},
                           assgnVars={"y": "Applied load (MN)"})
    tree = _sequential_project(monkeypatch, line, pseudo={"(x-30000)/30000": strain})
    notes: list = []
    model = read_gsas2_gpx(_write_gpx(tmp_path / "seq.gpx", tree), diagnostics=notes)
    (eq,) = model.sequential_equations
    assert (eq.source, eq.text, eq.expression) == (
        "Sequential peak fit results", "m*y+b", "m * y + b")
    assert {k: (v.value, v.vary) for k, v in eq.variables.items()} == {
        "b": (2e-5, True), "m": (4e-6, False)}
    assert eq.bindings == {"y": "Applied load (MN)"}
    assert (eq.dependent, eq.dependent_expression) == ("(x-30000)/30000", "(x - 30000) / 30000")
    assert eq.dependent_bindings == {"x": "pos0"} and eq.refused is None
    assert eq.rewrites == ()
    (note,) = [d for d in notes if "Sequential peak fit results" in d.message]
    assert "model.sequential_equations" in note.message


def test_the_read_equation_fits_a_trajectory(tmp_path, monkeypatch):
    """The reader's output is :func:`rietx.fit_trajectory`'s input as it stands:
    the expression, the variables, and a coordinate under the label it reads."""
    from rietx.schemas.results import RefinedParameter
    from rietx.schemas.sequential import SeriesEntry, SeriesResult

    line = _expression_obj(monkeypatch, expression="m*y**2+b", depVar="pos0",
                           freeVars={"b": ["b", 0.0, True], "m": ["m", 1.0, True]},
                           assgnVars={"y": "load"})
    model = read_gsas2_gpx(_write_gpx(tmp_path / "fit.gpx",
                                      _sequential_project(monkeypatch, line)))
    (eq,) = model.sequential_equations
    loads = [0.0, 1.0, 2.0, 3.0]
    series = SeriesResult(entries=[
        SeriesEntry(index=k, label=f"p{k}", parameters=[
            RefinedParameter(path="instrument.zero_shift", value=0.5 + 0.25 * y * y,
                             stderr=0.01)])
        for k, y in enumerate(loads)])
    assert eq.bindings == {"y": "load"}  # the table column the label reads
    fit = rx.fit_trajectory(series, "instrument.zero_shift", eq.expression, eq.variables,
                            coordinates=rx.CoordinateTable(columns={"y": loads}))
    assert {v.name: v.value for v in fit.variables} == pytest.approx({"b": 0.5, "m": 0.25})
    assert eq.rewrites == ("** → ^",)


@pytest.mark.parametrize("text", [
    "-x**2", "a*x**2**y", "2**-x", "-(a+b)**2*x", "a/b/x - b - x",
    "sind(2*x) + cosd(a)*tand(b) - sin(y) + cos(x)*tan(a)",
    "exp(-b/x)*sqrt(a) + log(y)", "+a - -b", "pi()*x/2", "sind(180*x/pi())"])
def test_a_lowered_equation_has_the_value_python_gives_it(text):
    """Each rewrite in the table, checked against python reading the same text,
    with GSAS-II's degree functions (``docs/practice.md``) as python lambdas."""
    from rietx.io.projects.gsas2 import lower_gsas2_expression
    from rietx.params.expression import Expression

    degrees = {name: (lambda f: lambda u: f(math.radians(u)))(getattr(math, base))
               for name, base in (("sind", "sin"), ("cosd", "cos"), ("tand", "tan"),
                                  ("sin", "sin"), ("cos", "cos"), ("tan", "tan"))}
    # GSAS-II's pi is a function, so its equations write pi() (per the WP-2106 review)
    env = {**degrees, "exp": math.exp, "log": math.log, "sqrt": math.sqrt,
           "pi": lambda: math.pi}
    lowered, _ = lower_gsas2_expression(text, {"a", "b", "x", "y"})
    rng = np.random.default_rng(7)
    for _ in range(5):
        bound = dict(zip("abxy", rng.uniform(0.5, 2.0, 4), strict=True))
        want = eval(text, {"__builtins__": {}}, {**env, **bound})  # noqa: S307 - our own literal
        assert float(Expression(lowered).evaluate(bound)) == pytest.approx(want, rel=1e-12)


@pytest.mark.parametrize("text, names, fragment", [
    ("x^2", {"x"}, "exclusive or"),
    ("np.exp(x)", {"x"}, "an attribute"),
    ("a if x > 0 else x", {"a", "x"}, "a conditional"),
    ("abs(x)", {"x"}, "calls abs()"),
    ("x*z", {"x"}, "it names 'z'"),
    ("x*(", {"x"}, "not python syntax"),
    ("exp*x", {"exp", "x"}, "label 'exp' is a reserved word"),
    ("1e999*x", {"x"}, "the number inf, which is not finite"),
    ("pi*x", {"x"}, "names 'pi' bare, where GSAS-II's pi is a function its equations call, pi()"),
    ("pi(x)*x", {"x"}, "calls pi() with an argument"),
])
def test_a_spelling_the_table_does_not_carry_is_refused_by_name(text, names, fragment):
    from rietx.io.projects.gsas2 import lower_gsas2_expression

    with pytest.raises(ValueError, match=fragment.replace("(", r"\(").replace(")", r"\)")):
        lower_gsas2_expression(text, names)


def test_a_refused_equation_is_kept_with_its_reason_and_reported(tmp_path, monkeypatch):
    bad = _expression_obj(monkeypatch, expression="np.exp(k*y)", depVar="pos0",
                          freeVars={"k": ["k", 1.0, True]}, assgnVars={"y": "load"})
    distance = _expression_obj(monkeypatch, expression="d", depVar="pos0",
                               distance_atoms=[1, 2])
    tree = _sequential_project(monkeypatch, bad, distance, item="Sequential results")
    notes: list = []
    model = read_gsas2_gpx(_write_gpx(tmp_path / "bad.gpx", tree), diagnostics=notes)
    first, second = model.sequential_equations
    assert first.expression is None and "an attribute (such as np.exp)" in first.refused
    assert first.variables["k"].value == 1.0 and first.bindings == {"y": "load"}
    assert second.expression is None and "distance or angle" in second.refused
    (note,) = [d for d in notes if d.code == "GSAS2_GPX_ITEM_NOT_READ"]
    assert note.level == "info"
    assert note.message.count("is not read into rietx's grammar") == 2
    (table,) = [d for d in notes if d.code == "GSAS2_GPX_SEQUENTIAL_NOT_READ"]
    assert "model.sequential_equations" in table.message


def test_pi_called_as_gsas2_writes_it_lowers_to_the_constant():
    from rietx.io.projects.gsas2 import lower_gsas2_expression

    lowered, rewrites = lower_gsas2_expression("2*pi()*x", {"x"})
    assert lowered == "2 * pi * x" and rewrites == ("pi() → pi",)


def test_a_variable_stored_as_nan_refuses_its_equation_and_no_other(tmp_path, monkeypatch):
    """A stored coefficient of NaN would reach ``Parameter``'s bounds check as a
    pydantic error naming no file; the equation is refused by name instead, and
    the read goes on."""
    bad = _expression_obj(monkeypatch, expression="m*y+b", depVar="pos0",
                          freeVars={"b": ["b", float("nan"), True], "m": ["m", 1.0, True]},
                          assgnVars={"y": "load"})
    worse = _expression_obj(monkeypatch, expression="k*y", depVar="pos1",
                            freeVars={"k": ["k", float("inf"), True]}, assgnVars={"y": "load"})
    good = _expression_obj(monkeypatch, expression="c*y", depVar="pos2",
                           freeVars={"c": ["c", 2.0, True]}, assgnVars={"y": "load"})
    notes: list = []
    model = read_gsas2_gpx(_write_gpx(tmp_path / "nan.gpx",
                                      _sequential_project(monkeypatch, bad, worse, good)),
                           diagnostics=notes)
    first, second, third = model.sequential_equations
    assert first.expression is None and "'b' has the stored value nan" in first.refused
    assert second.expression is None and "'k' has the stored value inf" in second.refused
    assert third.refused is None and third.variables["c"].value == 2.0
    (note,) = [d for d in notes if d.code == "GSAS2_GPX_ITEM_NOT_READ"]
    assert note.message.count("is not finite") == 2


def test_a_name_every_equation_holds_is_not_shared_and_a_held_copy_of_a_varied_one_is(
        tmp_path, monkeypatch):
    """GSAS-II's fitted names hold only variables whose refine flag is set (WP-2106
    review, round 3): a reference temperature held in both equations is fitted in
    neither, so it is not reported shared; a name varied in one equation and held
    in the other stays shared, since every label takes the fitted value."""
    a = _expression_obj(monkeypatch, expression="a0 + g*(T - t0)", depVar="a",
                        freeVars={"a0": ["a0", 4.0, True], "g": ["g", 1e-3, True],
                                  "t0": ["T0", 300.0, False]}, assgnVars={"T": "Temp"})
    c = _expression_obj(monkeypatch, expression="c0 + h*(T - u0)", depVar="c",
                        freeVars={"c0": ["c0", 9.0, True], "h": ["h", 1e-3, True],
                                  "u0": ["T0", 300.0, False]}, assgnVars={"T": "Temp"})
    notes: list = []
    model = read_gsas2_gpx(_write_gpx(tmp_path / "held.gpx",
                                      _sequential_project(monkeypatch, a, c)),
                           diagnostics=notes)
    assert [e.shared for e in model.sequential_equations] == [(), ()]
    assert not [d for d in notes if "share the variable" in d.message]

    held = _expression_obj(monkeypatch, expression="c0 + h*(T - u0)", depVar="c",
                           freeVars={"c0": ["c0", 9.0, True], "h": ["h", 1e-3, True],
                                     "u0": ["T0", 300.0, False]}, assgnVars={"T": "Temp"})
    varied = _expression_obj(monkeypatch, expression="a0 + g*(T - t0)", depVar="a",
                             freeVars={"a0": ["a0", 4.0, True], "g": ["g", 1e-3, True],
                                       "t0": ["T0", 300.0, True]}, assgnVars={"T": "Temp"})
    notes = []
    model = read_gsas2_gpx(_write_gpx(tmp_path / "mixed.gpx",
                                      _sequential_project(monkeypatch, varied, held)),
                           diagnostics=notes)
    assert [e.shared for e in model.sequential_equations] == [("t0",), ("u0",)]


def test_equations_sharing_a_variable_name_it_and_the_read_says_so(tmp_path, monkeypatch):
    """GSAS-II fits one item's equations in one least squares, keyed by each
    variable's name, so a(T) and c(T) naming one Debye temperature share it
    (per the WP-2106 review).  Each is read on its own, the shared label is on
    each, and the read's note names the variable and both equations."""
    a = _expression_obj(monkeypatch, expression="a0 + g/(exp(th/T) - 1)", depVar="a",
                        freeVars={"a0": ["a0", 4.0, True], "g": ["g", 1e-3, True],
                                  "th": ["Theta", 300.0, True]}, assgnVars={"T": "Temp"})
    c = _expression_obj(monkeypatch, expression="c0 + h/(exp(t/T) - 1)", depVar="c",
                        freeVars={"c0": ["c0", 9.0, True], "h": ["h", 1e-3, True],
                                  "t": ["Theta", 300.0, True]}, assgnVars={"T": "Temp"})
    alone = _expression_obj(monkeypatch, expression="b0 + k*T", depVar="b",
                            freeVars={"b0": ["b0", 5.0, True], "k": ["k", 0.0, True]},
                            assgnVars={"T": "Temp"})
    notes: list = []
    model = read_gsas2_gpx(_write_gpx(tmp_path / "shared.gpx",
                                      _sequential_project(monkeypatch, a, c, alone)),
                           diagnostics=notes)
    first, second, third = model.sequential_equations
    assert (first.shared, second.shared, third.shared) == (("th",), ("t",), ())
    assert first.names["th"] == second.names["t"] == "Theta"
    assert first.refused is None and second.refused is None
    (note,) = [d for d in notes if "share the variable" in d.message]
    assert note.level == "info" and note.code == "GSAS2_GPX_ITEM_NOT_READ"
    assert "'Theta'" in note.message and first.text in note.message and second.text in note.message
    assert third.text not in note.message


def _one_equation(tmp_path, monkeypatch, *, pseudo=None, **attrs):
    """One stored equation read back, with the read's lines about it."""
    stored = _expression_obj(monkeypatch, **{"depVar": "pos0", **attrs})
    sound = _expression_obj(monkeypatch, expression="s*x", depVar="pos0",
                            freeVars={"s": ["s", 1.0, True]}, assgnVars={"x": "load"})
    model = read_gsas2_gpx(_write_gpx(
        tmp_path / "one.gpx", _sequential_project(monkeypatch, stored, sound, pseudo=pseudo)))
    first, second = model.sequential_equations
    assert second.refused is None and second.expression == "s * x"  # the other still reads
    return first, [line for line in model.unsupported if "the equation" in line]


@pytest.mark.parametrize("text, fragment", [
    ("a*x/1" + "0" * 400, "an integer too large for a float"),
    ("a*x" + " + x" * 3000, "nested too deeply"),
], ids=["integer", "long-sum"])
def test_a_text_python_cannot_hold_refuses_its_equation_and_no_other(
        tmp_path, monkeypatch, text, fragment):
    equation, notes = _one_equation(tmp_path, monkeypatch, expression=text,
                                    freeVars={"a": ["a", 1.0, True]}, assgnVars={"x": "load"})
    assert equation.expression is None and fragment in equation.refused
    assert len(notes) == 1


@pytest.mark.parametrize("attrs, fragment", [
    ({"expression": "x*2", "assgnVars": ["x"]}, "are not stored as this reader knows them"),
    ({"expression": "x*2", "assgnVars": {"x": "pos1"}, "distance_atoms": [1, 2]},
     "a distance or angle between atoms"),
], ids=["bindings-not-a-dict", "a-distance"])
def test_a_dependent_pseudo_variable_that_cannot_be_read_refuses_its_equation(
        tmp_path, monkeypatch, attrs, fragment):
    equation, _ = _one_equation(
        tmp_path, monkeypatch, expression="a*x", depVar="PV",
        freeVars={"a": ["a", 1.0, True]}, assgnVars={"x": "load"},
        pseudo={"PV": _expression_obj(monkeypatch, **attrs)})
    assert equation.expression is None
    assert "pseudo-variable 'PV'" in equation.refused and fragment in equation.refused


@pytest.mark.parametrize("free, bound, fragment", [
    # one GSAS-II variable under two labels would come back as two
    ({"a": ["a", 1.0, True], "b": ["alpha", 2e-3, True], "c": ["alpha", 2e-3, True]},
     {"x": "load"}, "labels 'b' and 'c' are one variable, 'alpha'"),
    ({"a": ["a", 1.0, True], "b": ["b", 1.0, True], "c": ["c", 1.0, True], "x": ["x", 1.0, True]},
     {"x": "load"}, "label 'x' is both a variable it fits and a column it reads"),
    ({"a": ["a", 1.0, True], "b": ["b", 1.0, True], "c": ["c", 1.0, True], "k": ["k", 1.0, True]},
     {"x": "load"}, "variable 'k', which its text does not use"),
    # a column that is no name would come back as an object's repr
    ({"a": ["a", 1.0, True], "b": ["b", 1.0, True], "c": ["c", 1.0, True]},
     {"x": 7}, "its variables are not stored as this reader knows them"),
    ({"a": [None, 1.0, True], "b": ["b", 1.0, True], "c": ["c", 1.0, True]},
     {"x": "load"}, "variable 'a' is not stored as [name, value, refine flag]"),
], ids=["one-variable-two-labels", "fitted-and-read", "unused", "column-not-a-name",
        "variable-not-named"])
def test_an_equation_fit_trajectory_would_misread_or_refuse_is_refused(
        tmp_path, monkeypatch, free, bound, fragment):
    equation, notes = _one_equation(tmp_path, monkeypatch, expression="a*(1 + b*x) + c*x**2",
                                    freeVars=free, assgnVars=bound)
    assert equation.expression is None and fragment in equation.refused
    assert any(fragment in line for line in notes)


def test_two_labels_of_one_held_variable_are_two_constants(tmp_path, monkeypatch):
    equation, _ = _one_equation(
        tmp_path, monkeypatch, expression="a*(1 + b*x) + c*x**2", assgnVars={"x": "load"},
        freeVars={"a": ["a", 1.0, True], "b": ["alpha", 2e-3, False],
                  "c": ["alpha", 2e-3, False]})
    assert equation.refused is None


def test_a_column_that_is_a_pseudo_variable_is_named_with_its_equation(tmp_path, monkeypatch):
    """The label reads values GSAS-II computes, so the caller has to be told what
    they are: here the file's own temperature column is in Celsius."""
    kelvin = _expression_obj(monkeypatch, expression="t+273.15", assgnVars={"t": "Temperature"})
    equation, notes = _one_equation(
        tmp_path, monkeypatch, expression="a + k*x", assgnVars={"x": "Tkelvin"},
        freeVars={"a": ["a", 1.0, True], "k": ["k", 0.0, True]}, pseudo={"Tkelvin": kelvin})
    assert equation.refused is None and equation.bindings == {"x": "Tkelvin"}
    (line,) = notes
    assert "'x'" in line and "'Tkelvin'" in line and "'t+273.15'" in line
    assert "'Temperature'" in line


def test_a_project_with_no_stored_equation_reads_none(tmp_path, monkeypatch):
    model = read_gsas2_gpx(_write_gpx(
        tmp_path / "none.gpx", _sequential_project(monkeypatch, item="Sequential results")))
    assert model.sequential_equations == ()
    assert read_gsas2_gpx(PBSO4).sequential_equations == ()


def test_every_rewrite_the_reader_makes_is_in_the_manuals_table():
    """The table in ``reference/foreign-models.md`` is the reader's, both ways."""
    from rietx.io.projects.gsas2 import GSAS2_EXPRESSION_REWRITES

    page = (Path(__file__).parents[1] / "docs" / "docs" / "reference"
            / "foreign-models.md").read_text(encoding="utf-8")
    section = page.split("### Equations stored with a sequential fit", 1)[1].split("\n### ", 1)[0]
    table = section.split("| GSAS-II | rietx | Why |", 1)[1].split("\n\n", 1)[0]
    rows = [line for line in table.splitlines() if line.startswith("| `")]
    spelled = {cell.strip(" `") for line in rows
               for cell in line.split("|")[1].split(",")}
    assert spelled == set(GSAS2_EXPRESSION_REWRITES)


def test_a_project_gsas2_wrote_reads_its_stored_equation_in():
    """The GSAS-II tutorials' sequential peak fit, as GSAS-II wrote it: its one
    equation, a straight line in the applied load fitted to a strain, reads in
    whole.  Local data only (``python -m tests.local_data gsas2-tutorials/steel``)."""
    from tests import local_data

    where = local_data.dataset("gsas2-tutorials/steel")
    if where is None:
        pytest.skip("run `python -m tests.local_data gsas2-tutorials/steel` to read it")
    model = read_gsas2_gpx(where / "steel.gpx")
    (eq,) = model.sequential_equations
    assert (eq.source, eq.text, eq.expression) == (
        "Sequential peak fit results", "m*y+b", "m * y + b")
    assert sorted(eq.variables) == ["b", "m"] and all(v.vary for v in eq.variables.values())
    assert eq.bindings == {"y": "Applied load (MN)"}
    assert eq.dependent_bindings == {"x": "pos0"} and eq.dependent_expression is not None
    assert eq.refused is None and eq.rewrites == ()


def test_a_long_sum_lowers_with_no_parentheses_it_did_not_need():
    """The grammar's own tree is printed, so a 30-term polynomial nests as
    deep as python's and no deeper (WP-2106 review: a parenthesised operand per
    level put it past the grammar's depth limit)."""
    from rietx.io.projects.gsas2 import lower_gsas2_expression

    text = " + ".join(f"a*x**{i}" for i in range(30))
    lowered, _ = lower_gsas2_expression(text, {"a", "x"})
    assert "(" not in lowered and lowered.startswith("a * x^0 + a * x^1")


# ------------------------------------------- a .gpx histogram as a pattern (WP-1943)
#: GSAS-II's stored agreement on the PbSO₄ project: ``Covariance['Rvals']`` for
#: the whole fit and each histogram's own ``wR``/``Nobs``, as the file states
#: them (read by the probe recorded in WP-1943's handover, 2026-11-09).
PBSO4_RWP_PERCENT, PBSO4_NOBS = 6.170720107795502, 8739


def _stored(path, index):
    """One ``PWDR`` item's stored arrays and the project's protocol for it."""
    from rietx.io.projects.gsas2 import histogram_arrays, powder_items

    label, payload, _children = powder_items(path)[index]
    hist = read_gsas2_gpx(path).histograms[index]
    assert hist.name == label
    return payload[0], histogram_arrays(payload), hist


def test_a_gpx_is_claimed_as_a_pattern_and_lists_its_histograms():
    from rietx.io.readers import identify_format, list_scans

    assert identify_format(PBSO4).name == "gsas2_gpx"
    scans = list_scans(PBSO4)
    assert [s.n_points for s in scans] == [2918, 6000]
    assert scans[0].two_theta_range == pytest.approx((10.0, 155.85))
    assert scans[1].two_theta_range == pytest.approx((10.0, 159.975))
    assert "neutron" in scans[0].label and "X-ray" in scans[1].label


def test_each_histogram_reads_whole_and_an_unchosen_scan_is_refused():
    from rietx.io.formats.base import ScanNotChosen

    # two histograms and no scan=: nothing is read, and the refusal lists both
    # (DESIGN-RULES Rule 1; ``require_scan``)
    with pytest.raises(ScanNotChosen) as exc:
        rx.read_pattern(PBSO4)
    assert "holds 2 scans and none was named" in str(exc.value)
    assert [s.n_points for s in exc.value.scans] == [2918, 6000]
    found = []
    neutron = rx.read_pattern(PBSO4, scan=0, diagnostics=found)
    assert found == []
    found = []
    xray = rx.read_pattern(PBSO4, scan=1, diagnostics=found)
    assert found == []
    assert len(neutron.two_theta) == 2918 and len(xray.two_theta) == 6000
    # the pattern is the measurement: GSAS-II's X-ray lower limit of 14.45°
    # is protocol and stays on the project model, not on the pattern
    assert xray.two_theta[0] == pytest.approx(10.0)
    assert neutron.metadata["wavelength"] == "1.909"
    assert (xray.metadata["wavelength"], xray.metadata["wavelength_alpha2"]) == (
        "1.5405", "1.5443")
    assert xray.metadata["format"] == "gsas2_gpx" and xray.metadata["scan"] == "1"
    with pytest.raises(ValueError, match="numbered 0 to 1; scan=2 is not one of them"):
        rx.read_pattern(PBSO4, scan=2)


@pytest.mark.parametrize("index,wr_percent,nobs", [
    (0, 4.205359741907082, 2918), (1, 10.107759512479893, 5821)])
def test_sigma_reproduces_each_histograms_stored_rwp(index, wr_percent, nobs):
    """The weight's **scale**, measured against GSAS-II's own output before any
    fit reads it (WP-1943 task 1; ``io/CLAUDE.md`` § Adding a format): the
    weighted residual of the stored calculated pattern, inside the project's
    own limits, under the σ the reader returns, is the ``wR`` GSAS-II wrote."""
    data0, arrays, hist = _stored(PBSO4, index)
    assert (data0["wR"], data0["Nobs"]) == (pytest.approx(wr_percent), nobs)
    pat = rx.read_pattern(PBSO4, scan=index)
    tt, y, s = (np.asarray(v) for v in (pat.two_theta, pat.intensity, pat.sigma))
    lo, hi = hist.limits
    used = (tt >= lo) & (tt <= hi)
    for a, b in hist.excluded_regions:
        used &= ~((tt >= a) & (tt <= b))
    assert used.sum() == nobs
    r = (y - arrays.calc) / s
    rwp = 100.0 * math.sqrt(np.sum(r[used] ** 2) / np.sum((y[used] / s[used]) ** 2))
    assert rwp == pytest.approx(wr_percent, rel=1e-12)


def test_sigma_reproduces_the_projects_stored_rwp_over_both_histograms():
    model = read_gsas2_gpx(PBSO4)
    assert model.rwp == pytest.approx(PBSO4_RWP_PERCENT)
    assert model.n_observations == PBSO4_NOBS
    num = den = 0.0
    n = 0
    for index in (0, 1):
        _data0, arrays, hist = _stored(PBSO4, index)
        pat = rx.read_pattern(PBSO4, scan=index)
        tt, y, s = (np.asarray(v) for v in (pat.two_theta, pat.intensity, pat.sigma))
        used = (tt >= hist.limits[0]) & (tt <= hist.limits[1])
        num += float(np.sum(((y - arrays.calc) / s)[used] ** 2))
        den += float(np.sum((y / s)[used] ** 2))
        n += int(used.sum())
    assert n == PBSO4_NOBS
    assert 100.0 * math.sqrt(num / den) == pytest.approx(PBSO4_RWP_PERCENT, rel=1e-12)


def test_the_neutron_weight_is_the_counter_number_over_the_count():
    """What the issue read off the file, asserted: w·y is a whole number of
    D1A counters on every neutron point (1 to 10; Hill 1992 p. 592 averages
    10 counters), and exactly 1 on every X-ray point, so σ² = y/N and y."""
    for index, expected in ((0, set(range(1, 11))), (1, {1})):
        pat = rx.read_pattern(PBSO4, scan=index)
        y, s = np.asarray(pat.intensity), np.asarray(pat.sigma)
        n = y / s ** 2
        assert np.allclose(n, np.round(n), atol=1e-9)
        assert set(np.round(n).astype(int)) == expected


def test_a_zero_weight_is_excluded_as_pdcifs_is():
    found = []
    pat = rx.read_pattern(MAGNETIC, diagnostics=found)
    (zero,) = [d for d in found if d.code == "PATTERN_ZERO_WEIGHT_EXCLUDED"]
    assert zero.value == 4.0
    assert len(pat.excluded_regions) == 1
    lo, hi = pat.excluded_regions[0]
    assert 167.75 < lo < 167.8 and 167.95 < hi < 168.0
    assert len(pat.two_theta) == 3300           # excluded, not dropped


def test_a_time_of_flight_histogram_is_refused_by_name():
    with pytest.raises(ValueError, match="'PNT' \\(time-of-flight neutron\\)") as exc:
        rx.read_pattern(SETTING, scan=0)
    assert SETTING.name in str(exc.value)


def test_a_non_finite_weight_drops_its_row(tmp_path):
    from tests.writers_xrd import write_gpx

    x = 10.0 + 0.02 * np.arange(12)
    y = 500.0 + np.arange(12) % 7
    w = 1.0 / y
    w[5] = np.nan
    found = []
    pat = rx.read_pattern(write_gpx(tmp_path / "a.gpx", [dict(x=x, y=y, w=w)]),
                          diagnostics=found)
    assert len(pat.two_theta) == 11
    assert [d.code for d in found] == ["PATTERN_ROWS_DROPPED"]
    assert "NaN σ" in found[0].message


def test_a_negative_weight_sets_the_column_aside(tmp_path):
    from tests.writers_xrd import write_gpx

    x = 10.0 + 0.02 * np.arange(12)
    y = 500.0 + np.arange(12) % 7
    w = 1.0 / y
    w[3] = -1.0
    found = []
    pat = rx.read_pattern(write_gpx(tmp_path / "a.gpx", [dict(x=x, y=y, w=w)]),
                          diagnostics=found)
    assert pat.sigma is None
    assert [d.code for d in found] == ["PATTERN_WEIGHT_UNUSABLE"]
    assert "1 negative weight(s)" in found[0].message


def test_the_stated_radiation_rides_on_the_pattern_and_a_neutron_gets_no_xray_prefill():
    """``Type`` ``PNC`` is the file saying neutron (pre-review of WP-1943,
    2026-11-23).  The reader records it as ``probe``, and the import wizard,
    which has no neutron preset, then pre-fills nothing, rather than an X-ray
    ``debye_scherrer`` instrument at λ = 1.909 Å that looks as if it was read."""
    from rietx.gui.imports import suggest_instrument
    from rietx.io.formats import gpx
    from rietx.io.projects import gsas2

    assert set(gpx._PROBES) == set(gsas2.CW_TYPES)   # every type read states one
    neutron = rx.read_pattern(PBSO4, scan=0)
    xray = rx.read_pattern(PBSO4, scan=1)
    assert (neutron.metadata["probe"], xray.metadata["probe"]) == ("neutron", "xray")
    assert suggest_instrument(neutron.metadata) is None
    # a neutron beam at a Cu-like wavelength is still no Cu anode
    assert suggest_instrument({"probe": "neutron", "wavelength": "1.5406"}) is None
    # the positive arm: the same file's X-ray histogram keeps its preset
    assert suggest_instrument(xray.metadata)["radiation"] == "CuKa"


@pytest.mark.parametrize("ratio,alpha2,radiation", [
    (0.0, "0.0", "CuKa1"), (0.5, "1.5443", "CuKa")])
def test_a_zero_alpha2_ratio_is_recorded_as_no_doublet(tmp_path, ratio, alpha2,
                                                       radiation):
    """``I(L2)/I(L1)`` = 0 is the file saying the beam has no Kα2, and
    ``wavelength_alpha2``'s own convention for that is a recorded zero
    (pre-review of WP-1943, 2026-11-23)."""
    from rietx.gui.imports import suggest_instrument
    from tests.writers_xrd import write_gpx

    x = 10.0 + 0.02 * np.arange(12)
    y = 500.0 + np.arange(12) % 7
    doublet = {"Lam1": [1.5405, 1.5405, 0], "Lam2": [1.5443, 1.5443, 0],
               "I(L2)/I(L1)": [ratio, ratio, 0]}
    pat = rx.read_pattern(write_gpx(tmp_path / "k.gpx", [
        dict(x=x, y=y, w=1.0 / y, instrument=doublet)]))
    assert pat.metadata["wavelength_alpha2"] == alpha2
    assert suggest_instrument(pat.metadata)["radiation"] == radiation


def test_both_readers_build_excluded_regions_with_one_public_helper():
    """pdCIF's zero weight and GSAS-II's are one rule, so one builder, public in
    ``formats.base`` rather than borrowed through a private name (pre-review of
    WP-1943, 2026-11-23).  Each run's edge sits halfway to its neighbour, so a
    one-point run is still an interval and a variable step reaches no used
    point."""
    from rietx.io.formats import base, gpx, pdcif

    assert gpx.excluded_runs is base.excluded_runs
    assert pdcif.excluded_runs is base.excluded_runs
    tt = np.array([10.0, 10.1, 10.2, 10.4, 10.5])
    mask = np.array([False, True, False, True, True])
    assert base.excluded_runs(tt, mask) == [pytest.approx((10.05, 10.15)),
                                            pytest.approx((10.3, 10.55))]
    # a run starting at the scan's first point has no neighbour below it, so its
    # lower edge is half the first step below the data
    first = np.array([True, False, False, False])
    assert base.excluded_runs(tt[:4], first) == [pytest.approx((9.95, 10.05))]


def test_a_project_can_point_at_a_gpx_histogram(tmp_path):
    """The reason for a registry entry rather than a method (issue #875): the
    ``.rex`` records which format read its pattern and with which ``scan``."""
    proj = rx.Project.create(
        tmp_path / "pbso4.rex", pattern=PBSO4,
        structure=to_structure(read_gsas2_gpx(PBSO4)),
        instrument=rx.Instrument.bragg_brentano(radiation="CuKa"),
        reader_options={"scan": 1})
    assert (proj.data_ref.reader, proj.data_ref.options) == ("gsas2_gpx", {"scan": "1"})
    assert len(proj.data.two_theta) == 6000
    reopened = rx.Project.open(tmp_path / "pbso4.rex")
    assert reopened.data.two_theta == proj.data.two_theta


def test_a_negative_zero_weight_is_a_zero_weight(tmp_path):
    """1/√(−0.0) is −∞, which the zero-weight path would not see (review of
    WP-1943): −0.0 is read as the zero weight it is."""
    from tests.writers_xrd import write_gpx

    x = 10.0 + 0.02 * np.arange(12)
    y = 500.0 + np.arange(12) % 7
    w = 1.0 / y
    w[4] = -0.0
    found = []
    pat = rx.read_pattern(write_gpx(tmp_path / "a.gpx", [dict(x=x, y=y, w=w)]),
                          diagnostics=found)
    assert len(pat.two_theta) == 12 and len(pat.excluded_regions) == 1
    assert [d.code for d in found] == ["PATTERN_ZERO_WEIGHT_EXCLUDED"]


def test_an_empty_channel_of_zero_weight_carries_a_sigma_of_one(tmp_path):
    """√max(y, 1) at the floor: the excluded point keeps the Poisson fallback's
    own σ, so clearing the region weights it as every other empty channel."""
    from tests.writers_xrd import write_gpx

    x = 10.0 + 0.02 * np.arange(12)
    y = 500.0 + np.arange(12) % 7
    w = 1.0 / y
    y[4] = w[4] = 0.0
    pat = rx.read_pattern(write_gpx(tmp_path / "a.gpx", [dict(x=x, y=y, w=w)]))
    assert pat.sigma[4] == 1.0
    assert pat.sigma[3] == pytest.approx(math.sqrt(y[3]))


def test_a_refined_wavelength_is_read_at_its_current_value(tmp_path):
    """An ``Instrument Parameters`` entry is ``[original, current, flag]``; the
    pattern records the current one, for a single line and for a doublet."""
    from tests.writers_xrd import write_gpx

    x = 10.0 + 0.02 * np.arange(12)
    y = 500.0 + np.arange(12) % 7
    pat = rx.read_pattern(write_gpx(tmp_path / "one.gpx", [
        dict(x=x, y=y, w=1.0 / y, instrument={"Lam": [1.54, 1.5406, True]})]))
    assert pat.metadata["wavelength"] == "1.5406"
    doublet = {"Lam1": [1.54, 1.5405, True], "Lam2": [1.544, 1.5443, True],
               "I(L2)/I(L1)": [0.0, 0.5, True]}
    pat = rx.read_pattern(write_gpx(tmp_path / "two.gpx", [
        dict(x=x, y=y, w=1.0 / y, instrument=doublet)]))
    assert (pat.metadata["wavelength"], pat.metadata["wavelength_alpha2"]) == (
        "1.5405", "1.5443")


def test_a_histogram_with_nothing_left_to_fit_is_refused(tmp_path):
    from tests.writers_xrd import write_gpx

    x = 10.0 + 0.02 * np.arange(12)
    y = 500.0 + np.arange(12) % 7
    w = np.zeros(12)
    w[3] = 1.0 / y[3]
    y = y.copy()
    y[3] = np.nan                    # the one weighted point has no count
    with pytest.raises(ValueError, match="no point of non-zero weight") as exc:
        rx.read_pattern(write_gpx(tmp_path / "a.gpx", [dict(x=x, y=y, w=w)]))
    assert "a.gpx" in str(exc.value)


def test_a_tof_histogram_lists_no_two_theta_span():
    from rietx.io.readers import list_scans

    scans = list_scans(SETTING)
    assert all(s.two_theta_range == (0.0, 0.0) for s in scans)
    assert all("time-of-flight" in s.label for s in scans)


@pytest.mark.parametrize("index,label", [
    (0, "PWDR PBSO4.CWN Bank 1"), (1, "PWDR PBSO4.XRA Bank 1")])
def test_an_empty_histogram_title_falls_back_to_the_tree_label(index, label):
    """GSAS-II writes ``histTitle: ''`` by default, as both PbSO₄ histograms
    do, so the fallback has to fire on ``''`` and not only on an absent title
    (review of #1482, follow-up 2)."""
    data0, _arrays, _hist = _stored(PBSO4, index)
    assert data0["histTitle"] == ""
    assert rx.read_pattern(PBSO4, scan=index).metadata["title"] == label


@pytest.mark.parametrize("stated,expected", [
    (None, "PWDR synth0.xye Bank 1"), ("", "PWDR synth0.xye Bank 1"),
    ("   ", "PWDR synth0.xye Bank 1"), (" run 7 ", "run 7")])
def test_a_stated_title_is_kept_and_a_blank_one_is_the_label(tmp_path, stated,
                                                             expected):
    from tests.writers_xrd import write_gpx

    x = 10.0 + 0.02 * np.arange(12)
    y = 500.0 + np.arange(12) % 7
    h = dict(x=x, y=y, w=1.0 / y)
    if stated is not None:
        h["title"] = stated
    pat = rx.read_pattern(write_gpx(tmp_path / "a.gpx", [h]))
    assert pat.metadata["title"] == expected


@pytest.mark.parametrize("calc", [["n/a"] * 12, [{}] * 12],
                         ids=["text", "object"])
def test_an_unreadable_calc_refuses_neither_the_pattern_nor_the_count(tmp_path,
                                                                      calc):
    """``calc`` is GSAS-II's last answer, not the measurement, so one that
    cannot become float costs only itself (review of #1482, follow-up 3)."""
    from rietx.io.projects.gsas2 import histogram_arrays, powder_items
    from tests.writers_xrd import write_gpx

    x = 10.0 + 0.02 * np.arange(12)
    y = 500.0 + np.arange(12) % 7
    path = write_gpx(tmp_path / "a.gpx", [dict(x=x, y=y, w=1.0 / y, calc=calc)])
    arrays = histogram_arrays(powder_items(path)[0][1])
    assert arrays is not None and arrays.calc is None
    assert len(rx.read_pattern(path).two_theta) == 12
    assert read_gsas2_gpx(path).histograms[0].n_points == 12


def test_a_y_of_another_size_refuses_the_pattern_but_not_the_count(tmp_path):
    """The pattern read needs x, y and w of one size; the project model's
    point count is the stored abscissa's, as it was before WP-1943 (review of
    #1482, follow-up 3)."""
    from tests.writers_xrd import write_gpx

    x = 10.0 + 0.02 * np.arange(12)
    y = 500.0 + np.arange(11) % 7
    path = write_gpx(tmp_path / "a.gpx", [dict(x=x, y=y, w=np.ones(12))])
    assert read_gsas2_gpx(path).histograms[0].n_points == 12
    with pytest.raises(ValueError, match="three equal-length arrays"):
        rx.read_pattern(path)


def test_the_manual_says_which_equations_gsas2_fits_together():
    """GSAS-II fits one item's equations in one least squares, not a project's,
    and a label is shared where another equation names it, fitted or held
    (``_shared_names``, pinned above)."""
    docs = Path(__file__).parents[1] / "docs" / "docs"
    switching = (docs / "switching" / "gsas2.md").read_text(encoding="utf-8")
    assert "all of a project's stored equations" not in switching
    assert "GSAS-II fits all of one item's equations at once" in switching
    reference = (docs / "reference" / "foreign-models.md").read_text(encoding="utf-8")
    assert "another equation of the same item also fits" not in reference
    assert "also holds, where one of the two fits it" in reference
