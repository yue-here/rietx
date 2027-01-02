"""A site whose own images coincide is one atom at every boundary that can say so (#1007).

``site_orbit`` snaps a site within ``SITE_TOL`` (1e-4, fractional) of a special
position, and on a mirror that is 5e-5 of the coordinate, because the test
compares the 2δ displacement.  PbSO₄'s S2 (``tests/data/gsas2_pbso4.gpx``, Pnma
4c on the mirror at y = ¼) moved 6e-5 off it is a general position: two images
0.0006 Å apart, 8 S in a cell of 4.  #765 merged such twins for a CIF read; the
same rule (``symmetry.site_twin_merge``, 5e-4 fractional per coordinate) now runs at the boundaries that
can report it, through ``twins.merge_site_twins``: the project readers,
``RefinementTree.load`` and the ``Refinement`` verbs that take a structure in.
``Phase`` validation stays strict and moves nothing.  ``phase_zmv`` and the
FullProf reader's ``Occ × M_general/M_site`` ratio count raw coordinates before
any ``Phase`` exists, and use the rule directly.

Each test checks what is independent of the code under test: the multiplicity
International Tables gives the Wyckoff position, the composition the published
structure has, and the prediction of the same structure stated on its special
position.
"""

from __future__ import annotations

import dataclasses
import json
import warnings
from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx.crystallography.cif import structure_from_cif
from rietx.crystallography.symmetry import (
    TWIN_COORD_TOL,
    resolve_group,
    site_orbit,
    site_twin_merge,
)
from rietx.crystallography.twins import merge_site_twins
from rietx.history.tree import RefinementTree
from rietx.io.projects.gsas2 import read_gsas2_gpx, to_structure
from rietx.optimize.qpa import phase_zmv
from rietx.refine import Stage, replay
from rietx.schemas import Atom, Cell, Parameter, PatternData, Phase, Structure

DATA = Path(__file__).parent / "data"
INSTRUMENT = rx.Instrument.constant_wavelength_neutron(1.5)


@pytest.fixture(scope="module")
def pbso4() -> Phase:
    return to_structure(read_gsas2_gpx(DATA / "gsas2_pbso4.gpx")).phases[0]


def _fixed(ref) -> set[str]:
    """The rows the caller fixed by setting ``vary=False`` (WP-2341)."""
    table = ref._working_table()
    return {e.path for e in table.entries if table.held_by_setting(e.path)}


def _moved(phase: Phase, label: str, **shift) -> Phase:
    """``phase`` rebuilt with one atom's coordinates shifted, as a document edit is."""
    doc = phase.model_dump()
    for atom in doc["atoms"]:
        if atom["label"] == label:
            for axis, d in shift.items():
                atom[axis]["value"] += d
    return Phase.model_validate(doc)


def _counts(phase: Phase) -> dict[str, float]:
    atoms = [(a.species, a.x.value, a.y.value, a.z.value, a.occ.value)
             for a in phase.atoms]
    return phase_zmv(phase.space_group, phase.cell.lengths_angles(),
                     atoms).element_counts


def _multiplicity(phase: Phase, label: str) -> int:
    sg = resolve_group(phase.space_group, phase.symmetry_operations)
    (a,) = [a for a in phase.atoms if a.label == label]
    return site_orbit(sg, np.array([a.x.value, a.y.value, a.z.value])).multiplicity


def _y(structure: Structure, label: str = "S2") -> float:
    (a,) = [a for a in structure.phases[0].atoms if a.label == label]
    return a.y.value


def _merge(structure: Structure) -> tuple[Structure, list]:
    found: list = []
    return merge_site_twins(structure, diagnostics=found), found


def _pattern(structure: Structure) -> PatternData:
    ref = rx.Refinement(structure, INSTRUMENT, history=False)
    tt = np.arange(10.0, 120.0, 0.05)
    y = 100.0 + 1e3 * np.asarray(ref.predict(tt))
    return PatternData(two_theta=tt.tolist(), intensity=y.tolist(),
                       sigma=np.sqrt(y).tolist())


@pytest.mark.parametrize("dy", [6e-5, 1e-4, 4e-4])
def test_issue_reproducer_counts_four_sulfur(pbso4, dy):
    """#1007's reproducer, verbatim in its core: raw coordinates into ``phase_zmv``."""
    atoms = [(a.species, a.x.value, a.y.value + (dy if a.label == "S2" else 0),
              a.z.value, a.occ.value) for a in pbso4.atoms]
    c = phase_zmv(pbso4.space_group, pbso4.cell.lengths_angles(), atoms).element_counts
    assert (c["Pb"], c["S"], c["O"]) == (4, 4, 16)      # PbSO₄, Z = 4


@pytest.mark.parametrize("dy", [6e-5, 1e-4, 4e-4])
def test_the_merge_puts_the_site_on_the_mirror_and_says_so(pbso4, dy):
    structure = Structure(phases=[_moved(pbso4, "S2", y=dy)])
    merged, found = _merge(structure)
    assert merged is not structure and _y(structure) == pytest.approx(0.25 + dy)
    assert _y(merged) == pytest.approx(0.25, abs=1e-12)
    assert _multiplicity(merged.phases[0], "S2") == 4          # Pnma 4c
    assert _counts(merged.phases[0])["S"] == 4
    (d,) = found
    assert (d.code, d.level) == ("SITE_TWINS_MERGED", "warning")
    # the two images are 2·dy·b apart, which is what ``value`` says
    assert d.value == pytest.approx(2 * dy * pbso4.cell.b.value, rel=1e-6)
    assert d.where == ["phases.0.atoms.S2"]
    assert "puts 8 positions" in d.message and "4 positions" in d.message
    # fully occupied: the content line, and no split-pair reading (#1088)
    assert "8 × 1 = 8 → 4 × 1 = 4." in d.message
    assert "split pair" not in d.message + d.suggestion


def test_phase_validation_is_strict_and_moves_nothing(pbso4):
    """The schema has no diagnostics channel, so it holds the coordinate as stated."""
    phase = _moved(pbso4, "S2", y=1e-4)
    assert _y(Structure(phases=[phase])) == pytest.approx(0.25 + 1e-4, abs=1e-15)
    assert _multiplicity(phase, "S2") == 8
    again = Phase.model_validate_json(phase.model_dump_json())
    assert again.model_dump() == phase.model_dump()


@pytest.mark.parametrize("dy", [1e-3, 4e-3, 1e-2])
def test_a_coordinate_further_than_the_reach_from_the_position_stays_general(pbso4, dy):
    """The negative arm: y = 0.251 at its own precision excludes 0.25 (and 0.2540, 0.26 more so)."""
    assert dy > TWIN_COORD_TOL
    structure = Structure(phases=[_moved(pbso4, "S2", y=dy)])
    merged, found = _merge(structure)
    assert merged is structure and not found
    assert _counts(merged.phases[0])["S"] == 8


def _phase(group: str, cell, xyz, *, occ: float = 1.0) -> Phase:
    return Phase(
        name="p", space_group=group,
        cell=Cell(**{k: Parameter(value=v) for k, v in
                     zip(("a", "b", "c", "alpha", "beta", "gamma"), cell, strict=True)}),
        atoms=[Atom(label="X", species="Fe", x=Parameter(value=xyz[0]),
                    y=Parameter(value=xyz[1]), z=Parameter(value=xyz[2]),
                    occ=Parameter(value=occ), biso=Parameter(value=0.5))])


# group, cell, the Wyckoff position (ITA vol. A) and its multiplicity, a point
# 1e-4 off it that SITE_TOL leaves general, and the point it is
@pytest.mark.parametrize("group, cell, stated, special, mult, general", [
    # 2-fold axis: C2/c 4e (0, y, ¼)
    ("C 1 2/c 1", (10.0, 8.0, 9.0, 90, 105, 90),
     (1e-4, 0.3, 0.25 - 1e-4), (0.0, 0.3, 0.25), 4, 8),
    # 3-fold axis: Pa-3 8c (x, x, x)
    ("P a -3", (6.0, 6.0, 6.0, 90, 90, 90),
     (0.1, 0.1 + 1e-4, 0.1 - 1e-4), (0.1, 0.1, 0.1), 8, 24),
    # inversion centre: P-1 1a (0, 0, 0)
    ("P -1", (5.0, 6.0, 7.0, 80, 85, 95),
     (1e-4, -1e-4, 2e-4), (0.0, 0.0, 0.0), 1, 2),
])
def test_a_site_near_an_axis_or_a_centre_lands_on_its_wyckoff_position(
        group, cell, stated, special, mult, general):
    sg = resolve_group(group, None)
    assert site_orbit(sg, np.array(stated)).multiplicity == general  # beyond SITE_TOL
    merged, found = _merge(Structure(phases=[_phase(group, cell, stated)]))
    a = merged.phases[0].atoms[0]
    d = np.array([a.x.value, a.y.value, a.z.value]) - np.array(special)
    assert np.max(np.abs(d - np.round(d))) < 1e-12
    assert _multiplicity(merged.phases[0], "X") == mult
    assert len(found) == 1 and f"{general} positions" in found[0].message


def test_a_split_site_is_left_split():
    """Images 0.2 Å apart at half occupancy are a split site, never twins."""
    dy = 0.1 / 8.0                                         # 2·dy·b = 0.2 Å
    structure = Structure(phases=[_phase(
        "P n m a", (7.0, 8.0, 6.0, 90, 90, 90), (0.1, 0.25 + dy, 0.3), occ=0.5)])
    merged, found = _merge(structure)
    assert merged is structure and not found


# Pnma, b = 8 Å: a general site 1e-4 off the mirror at y = ¼ (images 0.0016 Å
# apart, 8c in ITA vol. A) collapses onto 4c.  The merge keeps the occupancy, so
# at occupancy ½ the site goes from 8 × ½ = 4 to 4 × ½ = 2 atoms per cell: the
# split-pair reading of #1088, which the message must name (C2 of the split-site
# scoping, 2026-10-20).
_PNMA = ("P n m a", (7.0, 8.0, 6.0, 90, 90, 90))
_OFF, _ON = (0.1, 0.25 + 1e-4, 0.3), (0.1, 0.25, 0.3)


def _atoms_per_cell(xyz, occ: float) -> float:
    """Multiplicity from ``site_orbit`` (ITA vol. A) × occupancy, no merge applied."""
    return site_orbit(resolve_group(_PNMA[0], None), np.array(xyz)).multiplicity * occ


def test_a_half_occupied_site_is_kept_with_both_readings():
    """The gate is one at every boundary, readers included (ruling 1, round 5):
    8 × ½ = 4 → 4 × ½ = 2 would lose content if the site were a split pair, so
    the site stays as stated and both readings are said."""
    assert (_atoms_per_cell(_OFF, 0.5), _atoms_per_cell(_ON, 0.5)) == (4.0, 2.0)
    structure = Structure(phases=[_phase(*_PNMA, _OFF, occ=0.5)])
    merged, found = _merge(structure)
    assert merged is structure
    (d,) = found
    assert d.code == "SITE_TWINS_KEPT" and d.value < 0.01
    assert "or at occupancy 1 if it is a split pair" in d.suggestion
    # the stated site holds the 4 atoms per cell it was stated with
    assert _counts(merged.phases[0])["Fe"] == 4


def test_the_cif_route_keeps_a_half_occupied_site_and_says_both_readings(tmp_path):
    """The CIF reader meets the same gate on its own channel."""
    path = tmp_path / "half.cif"
    path.write_text(
        "data_half\n_cell_length_a 7.0\n_cell_length_b 8.0\n_cell_length_c 6.0\n"
        "_cell_angle_alpha 90\n_cell_angle_beta 90\n_cell_angle_gamma 90\n"
        "_symmetry_space_group_name_H-M 'P n m a'\nloop_\n_atom_site_label\n"
        "_atom_site_type_symbol\n_atom_site_fract_x\n_atom_site_fract_y\n"
        "_atom_site_fract_z\n_atom_site_occupancy\nFe1 Fe 0.1 0.2501 0.3 0.5\n",
        encoding="utf-8")
    found: list = []
    structure = structure_from_cif(path, diagnostics=found)
    assert [d.code for d in found if "TWINS" in d.code] == ["SITE_TWINS_KEPT"]
    assert structure.phases[0].atoms[0].y.value == 0.2501
    (d,) = [d for d in found if d.code == "SITE_TWINS_KEPT"]
    assert d.where == ["phases.0.atoms.Fe1"] and str(path) in d.message


def test_the_cif_route_merges_where_the_site_would_overfill(tmp_path):
    """The positive arm: at occupancy 1 the unmerged model puts two atoms at one place."""
    path = tmp_path / "full.cif"
    path.write_text(
        "data_full\n_cell_length_a 7.0\n_cell_length_b 8.0\n_cell_length_c 6.0\n"
        "_cell_angle_alpha 90\n_cell_angle_beta 90\n_cell_angle_gamma 90\n"
        "_symmetry_space_group_name_H-M 'P n m a'\nloop_\n_atom_site_label\n"
        "_atom_site_type_symbol\n_atom_site_fract_x\n_atom_site_fract_y\n"
        "_atom_site_fract_z\n_atom_site_occupancy\nFe1 Fe 0.1 0.2501 0.3 1.0\n",
        encoding="utf-8")
    found: list = []
    structure = structure_from_cif(path, diagnostics=found)
    (d,) = [d for d in found if d.code == "CIF_SITE_TWINS_MERGED"]
    assert "8 × 1 = 8 → 4 × 1 = 4." in d.message
    assert structure.phases[0].atoms[0].y.value == 0.25


def test_a_fully_occupied_site_names_no_split_pair():
    """The negative arm: at occupancy 1 the content line is there and the
    split-pair sentence is not — a pair of whole atoms 0.0016 Å apart is not a
    reading anyone holds."""
    _, found = _merge(Structure(phases=[_phase(*_PNMA, _OFF, occ=1.0)]))
    (d,) = found
    assert "8 × 1 = 8 → 4 × 1 = 4." in d.message
    assert "split pair" not in d.message + d.suggestion
    assert "more than 0.0005 (fractional) from the special position" in d.suggestion


def test_a_site_too_full_to_be_a_split_pair_names_none():
    """At occupancy 0.6 a pair 0.0016 Å apart would put 1.2 atoms in one place,
    so the content line is given and the split-pair sentence is not."""
    _, found = _merge(Structure(phases=[_phase(*_PNMA, _OFF, occ=0.6)]))
    (d,) = found
    assert "8 × 0.6 = 4.8 → 4 × 0.6 = 2.4." in d.message
    assert "split pair" not in d.message + d.suggestion


def test_the_reach_is_fractional_whatever_the_cell():
    """b = 20 Å and b = 5 Å take the same offset: 4e-4 merges, 6e-4 does not."""
    for b in (5.0, 20.0):
        for dy, expect in ((4e-4, True), (6e-4, False)):
            structure = Structure(phases=[_phase(
                "P n m a", (5.0, b, 6.0, 90, 90, 90), (0.1, 0.25 + dy, 0.3))])
            assert (_merge(structure)[0] is not structure) is expect, (b, dy)


def test_every_pair_the_merge_collapses_is_tested_not_only_the_closest():
    """Yue's case (#1014, round 4): Pmmm, a = b = 4 Å, c = 40 Å, (2e-4, 0.3, 0.0024).

    The images split by 0.0016 Å along x and 0.192 Å along z.  Collapsing the z pair
    would move z by 0.096 Å for the sake of the x pair, and the old rule did: it
    measured the nearest pair and merged the whole orbit.  Now only the pair within
    the reach is collapsed: x goes onto the plane, z stays as stated, and the 0.192 Å
    pair is left split.  The same site with z within the reach merges both."""
    cell = (4.0, 4.0, 40.0, 90, 90, 90)
    sg = resolve_group("P m m m", None)
    part = site_twin_merge(sg, cell, (2e-4, 0.3, 0.0024))
    assert part is not None and (part.before, part.after) == (8, 4)   # ITA: 4 images stay
    assert np.allclose(part.position, (0.0, 0.3, 0.0024), atol=1e-12)
    assert part.gap == pytest.approx(0.0016)
    merged = site_twin_merge(sg, cell, (2e-4, 0.3, 4e-4))
    assert merged is not None and (merged.before, merged.after) == (8, 2)
    assert np.allclose(merged.position, (0.0, 0.3, 0.0), atol=1e-12)
    assert merged.gap == pytest.approx(2 * 4e-4 * 40.0, rel=2e-3)   # the widest pair, not the x one


def test_a_rigid_body_atom_is_left_to_the_body(pbso4):
    """A body owns its atoms' positions; the merge never moves one."""
    from rietx.crystallography.bodies import body_from_atoms

    off = pbso4.model_copy(deep=True)
    (s2,) = [a for a in off.atoms if a.label == "S2"]
    s2.y.value = 0.25 + 1e-4
    body = body_from_atoms(off, ["S2", "O5", "O4"], "frag")
    doc = off.model_dump()
    doc["rigid_bodies"] = [body.model_dump()]
    structure = Structure(phases=[Phase.model_validate(doc)])
    merged, found = _merge(structure)
    assert merged is structure and not found


def test_site_twin_merge_takes_a_six_tuple_or_a_gemmi_cell():
    import gemmi

    sg = resolve_group("P n m a", None)
    xyz = (0.1, 0.25 + 1e-4, 0.3)
    a = site_twin_merge(sg, (7.0, 8.0, 6.0, 90, 90, 90), xyz)
    b = site_twin_merge(sg, gemmi.UnitCell(7.0, 8.0, 6.0, 90, 90, 90), xyz)
    assert a is not None and b is not None
    assert a.gap == pytest.approx(2e-4 * 8.0) and a.gap == b.gap
    assert np.array_equal(a.position, b.position)


# --------------------------------------------------------------- the readers


def test_the_cif_route_reports_on_its_own_channel_only(tmp_path):
    """A CIF read merges and says ``CIF_SITE_TWINS_MERGED``; nothing is left to move."""
    path = tmp_path / "hex.cif"
    path.write_text("""data_hex
_cell_length_a 5.0
_cell_length_b 5.0
_cell_length_c 8.0
_cell_angle_alpha 90
_cell_angle_beta 90
_cell_angle_gamma 120
_symmetry_space_group_name_H-M 'P 63/m m c'
loop_
_atom_site_label
_atom_site_type_symbol
_atom_site_fract_x
_atom_site_fract_y
_atom_site_fract_z
_atom_site_occupancy
Co1 Co 0.828 0.657 0.25 1
""", encoding="utf-8")
    diagnostics: list = []
    structure = structure_from_cif(path, diagnostics=diagnostics)
    assert [d.code for d in diagnostics].count("CIF_SITE_TWINS_MERGED") == 1
    merged, found = _merge(structure)
    assert merged is structure and not found


def _s2_off_the_mirror(text: str, y: str) -> str:
    """A written project file with only S2's y edited, as a hand edit would."""
    out = text.replace("0.0651619194267896 0.25 ", f"0.0651619194267896 {y} ", 1)
    # TOPAS: S2's flagged y sits on the mirror, so the writer holds it (#1853)
    out = out.replace("x S2_x 0.0651619194267896 y ! 0.25 ",
                      f"x S2_x 0.0651619194267896 y ! {y} ", 1)
    assert out != text
    return out


def test_a_fullprof_file_with_the_site_off_the_mirror_reads_four_sulfur(pbso4, tmp_path):
    """``Occ`` is m/M: S2's 0.5 is a 4c site, and the reader's ratio must say so."""
    from rietx.io.projects.fullprof import (
        read_fullprof_pcr,
        write_fullprof_pcr,
    )
    from rietx.io.projects.fullprof import to_structure as pcr_to_structure

    written = tmp_path / "on.pcr"
    write_fullprof_pcr(Structure(phases=[pbso4]), written)
    edited = tmp_path / "off.pcr"
    edited.write_text(_s2_off_the_mirror(written.read_text(encoding="utf-8"),
                                         "0.2501"), encoding="utf-8")
    found: list = []
    phase = pcr_to_structure(read_fullprof_pcr(edited), diagnostics=found).phases[0]
    assert [a.occ.value for a in phase.atoms] == [1.0] * 5
    assert _counts(phase)["S"] == 4 and _y(Structure(phases=[phase])) == 0.25
    (d,) = [d for d in found if d.code == "SITE_TWINS_MERGED"]
    assert str(edited) in d.message


def test_a_topas_file_with_the_site_off_the_mirror_reads_four_sulfur(pbso4, tmp_path):
    from rietx.io.projects import topas

    # WP-2341 B2: the reader carries the file's flag again.  Until then S2's
    # coordinates arrive left to the plan, so state the flags the .gpx sets.
    flagged = pbso4.model_copy(deep=True)
    (s2,) = [a for a in flagged.atoms if a.label == "S2"]
    for axis in (s2.x, s2.y, s2.z):
        axis.vary = True
    path = tmp_path / "off.inp"
    path.write_text(_s2_off_the_mirror(topas.from_structure(Structure(phases=[flagged])),
                                       "0.2501"), encoding="utf-8")
    found: list = []
    phase = topas.to_structure(topas.read_topas_inp(path), diagnostics=found).phases[0]
    assert _counts(phase) == {"Pb": 4, "S": 4, "O": 16}
    assert [d.code for d in found].count("SITE_TWINS_MERGED") == 1
    # with no channel the same file still reads on the special position
    assert topas.to_structure(topas.read_topas_inp(path)).phases[0].atoms[1].y.value \
        == phase.atoms[1].y.value


def test_a_gsas2_project_with_the_site_off_the_mirror_reads_four_sulfur():
    import dataclasses

    model = read_gsas2_gpx(DATA / "gsas2_pbso4.gpx")
    phase = model.phases[0]
    atoms = tuple(dataclasses.replace(a, y=a.y + 1e-4) if a.label == "S2" else a
                  for a in phase.atoms)
    model = dataclasses.replace(
        model, phases=(dataclasses.replace(phase, atoms=atoms),) + model.phases[1:])
    found: list = []
    structure = to_structure(model, diagnostics=found)
    assert _counts(structure.phases[0])["S"] == 4 and _y(structure) == 0.25
    assert [d.code for d in found].count("SITE_TWINS_MERGED") == 1


# ------------------------------------------------------------- stored history


def _tree_with_s2_stored_off_the_mirror(tmp_path, pbso4, data) -> Path:
    """A history log whose nodes all store S2 at y = 0.2501, as a script or an old release left it."""
    path = tmp_path / "h.jsonl"
    ref = rx.Refinement(Structure(phases=[pbso4]), INSTRUMENT, history=path)
    ref.run_stage(data, Stage("scale", ["phases.*.scale"]))
    ref.run_stage(data, Stage("scale2", ["phases.*.scale"]))
    lines = []
    for line in path.read_text(encoding="utf-8").splitlines():
        doc = json.loads(line)
        node = doc.get("node")
        if node is not None:
            for atom in node["state"]["structure"]["phases"][0]["atoms"]:
                if atom["label"] == "S2":
                    atom["y"]["value"] = 0.2501
        lines.append(json.dumps(doc))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


@pytest.fixture(scope="module")
def pattern(pbso4) -> PatternData:
    return _pattern(Structure(phases=[pbso4]))


def test_a_history_stored_off_the_mirror_reports_the_move_once_on_load(
        tmp_path, pbso4, pattern):
    path = _tree_with_s2_stored_off_the_mirror(tmp_path, pbso4, pattern)
    found: list = []
    tree = RefinementTree.load(path, diagnostics=found)
    assert len(tree) >= 3
    (d,) = [d for d in found if d.code == "SITE_TWINS_MERGED"]
    assert f"stored in {len(tree)} nodes" in d.message
    for node_id in tree.order:
        assert _y(tree[node_id].state.structure) == pytest.approx(0.25, abs=1e-12)
    # the move is in the tree now: a second look at the loaded states finds nothing
    assert not _merge(tree[tree.order[-1]].state.structure)[1]


# ---------------------------------------------------------------- the verbs


def test_a_coordinate_assigned_after_construction_is_merged_and_reported_on_run_stage(
        pbso4, pattern):
    structure = Structure(phases=[pbso4.model_copy(deep=True)])
    (s2,) = [a for a in structure.phases[0].atoms if a.label == "S2"]
    s2.y.value = 0.25 + 1e-4                       # after the Structure was built
    ref = rx.Refinement(structure, INSTRUMENT, history=False)
    assert _y(ref.structure) == 0.25 and s2.y.value == 0.25 + 1e-4  # caller's object untouched
    result = ref.run_stage(pattern, Stage("scale", ["phases.*.scale"]))
    assert [d.code for d in result.diagnostics].count("SITE_TWINS_MERGED") == 1
    # said once: the next result carries nothing new
    again = ref.run_stage(pattern, Stage("scale", ["phases.*.scale"]))
    assert "SITE_TWINS_MERGED" not in [d.code for d in again.diagnostics]


def test_a_coordinate_assigned_after_construction_is_reported_on_fit(pbso4, pattern):
    structure = Structure(phases=[pbso4.model_copy(deep=True)])
    (s2,) = [a for a in structure.phases[0].atoms if a.label == "S2"]
    s2.y.value = 0.25 + 1e-4
    ref = rx.Refinement(structure, INSTRUMENT, history=False)
    result = ref.fit(pattern, plan=rx.RefinementPlan(stages=[
        Stage("scale", ["phases.*.scale"], max_iter=5)]))
    assert [d.code for d in result.diagnostics].count("SITE_TWINS_MERGED") == 1


def test_edit_merges_the_proposed_structure_and_reports_it(pbso4, pattern):
    ref = rx.Refinement(Structure(phases=[pbso4]), INSTRUMENT)
    ref.run_stage(pattern, Stage("scale", ["phases.*.scale"]))
    ref.edit(structure=Structure(phases=[_moved(pbso4, "S2", y=1e-4)]))
    assert _y(ref.structure) == 0.25
    assert _y(ref.history[ref.history.head].state.structure) == 0.25
    result = ref.run_stage(pattern, Stage("scale", ["phases.*.scale"]))
    assert [d.code for d in result.diagnostics].count("SITE_TWINS_MERGED") == 1


def test_set_values_next_to_the_mirror_merges_and_reports(pbso4, pattern):
    """A general oxygen (O5) whose DOF puts y at 0.2501 (Pnma 8d → 4c) counts as one atom.

    A coordinate is tied to its Wyckoff DOF, so ``set_values`` reaches it
    through ``dof.1``; the verb moves the site and the next result says so.
    """
    ref = rx.Refinement(Structure(phases=[pbso4]), INSTRUMENT)
    assert _multiplicity(ref.structure.phases[0], "O5") == 8
    y0 = _y(ref.structure, "O5")
    ref.set_values({"phases.0.atoms.O5.dof.1": 0.2501 - y0})
    assert _y(ref.structure, "O5") == 0.25
    assert _multiplicity(ref.structure.phases[0], "O5") == 4
    result = ref.run_stage(pattern, Stage("scale", ["phases.*.scale"]))
    assert [d.code for d in result.diagnostics].count("SITE_TWINS_MERGED") == 1


def test_checkout_of_a_node_stored_off_the_mirror_merges_and_reports(pbso4, pattern):
    ref = rx.Refinement(Structure(phases=[pbso4]), INSTRUMENT)
    ref.run_stage(pattern, Stage("scale", ["phases.*.scale"]))
    state = ref.snapshot()
    (s2,) = [a for a in state.structure.phases[0].atoms if a.label == "S2"]
    s2.y.value = 0.25 + 1e-4
    node = ref.history.add(parents=[ref.history.head],
                           action=rx.schemas.history.NodeAction(kind="edit_model"),
                           state=state)
    ref.checkout(node.id)
    assert _y(ref.structure) == 0.25
    result = ref.run_stage(pattern, Stage("scale", ["phases.*.scale"]))
    assert [d.code for d in result.diagnostics].count("SITE_TWINS_MERGED") == 1


def test_replay_of_a_node_stored_off_the_mirror_merges_and_reports(pbso4, pattern):
    ref = rx.Refinement(Structure(phases=[pbso4]), INSTRUMENT)
    ref.run_stage(pattern, Stage("scale", ["phases.*.scale"]))
    state = ref.snapshot()
    (s2,) = [a for a in state.structure.phases[0].atoms if a.label == "S2"]
    s2.y.value = 0.25 + 1e-4
    node = ref.history.add(parents=[ref.history.head],
                           action=rx.schemas.history.NodeAction(kind="edit_model"),
                           state=state)
    result = replay(ref.history, node.id, pattern)
    assert [d.code for d in result.diagnostics].count("SITE_TWINS_MERGED") == 1


def test_a_joint_fit_merges_its_structure_and_reports_it(pbso4):
    structure = Structure(phases=[pbso4.model_copy(deep=True)])
    (s2,) = [a for a in structure.phases[0].atoms if a.label == "S2"]
    s2.y.value = 0.25 + 1e-4
    joint = rx.JointRefinement(structure, [INSTRUMENT, INSTRUMENT])
    assert all(_y(s) == 0.25 for s in joint.fitted_structures)
    assert [d.code for d in joint._twin_findings] == ["SITE_TWINS_MERGED"]


def _predict(structure: Structure) -> np.ndarray:
    ref = rx.Refinement(structure, INSTRUMENT, history=False)
    return np.asarray(ref.predict(np.arange(10.0, 120.0, 0.05)))


def test_predict_on_the_merged_site_equals_the_site_stated_on_the_mirror(pbso4):
    on = Structure(phases=[pbso4])
    off = Structure(phases=[_moved(pbso4, "S2", y=1e-4)])
    a, b = _predict(on), _predict(off)
    assert np.max(np.abs(a - b)) / np.max(a) < 1e-12


# ------------------------------------------------ round 3: the ruling on #1014
#
# Where occupancy × (images before / images after) is at most 1, a model-side
# boundary (``RefinementTree.load``, a ``Refinement`` verb) leaves the site as
# stored and says ``SITE_TWINS_KEPT``; above 1 it merges; a file reader merges
# at any occupancy.  Expected counts below come from ``site_orbit`` (ITA vol. A),
# never from the merge.


def _half_pnma() -> Structure:
    return Structure(phases=[_phase(*_PNMA, _OFF, occ=0.5)])


def _half_pnma_pattern() -> PatternData:
    return _pattern(Structure(phases=[_phase(*_PNMA, _ON, occ=0.5)]))


def test_a_refinement_leaves_a_half_occupied_site_and_names_both_readings():
    ref = rx.Refinement(_half_pnma(), INSTRUMENT, history=False)
    assert _y(ref.structure, "X") == _OFF[1]                       # nothing moved
    assert _multiplicity(ref.structure.phases[0], "X") == 8
    result = ref.run_stage(_half_pnma_pattern(), Stage("scale", ["phases.*.scale"]))
    codes = [d.code for d in result.diagnostics]
    assert codes.count("SITE_TWINS_KEPT") == 1 and "SITE_TWINS_MERGED" not in codes
    (d,) = [d for d in result.diagnostics if d.code == "SITE_TWINS_KEPT"]
    assert d.level == "warning" and d.where == ["phases.0.atoms.X"]
    assert d.value == pytest.approx(2e-4 * 8.0)
    assert "nothing was moved" in d.message
    # one atom off its position: 4 × 0.5 = 2 there; a split pair: 8 × 0.5 = 4 as stored
    assert _atoms_per_cell(_ON, 0.5) == 2.0 and _atoms_per_cell(_OFF, 0.5) == 4.0
    assert "4 × 0.5 = 2" in d.message and "8 × 0.5 = 4" in d.message
    assert "4 × 1 = 4" in d.message
    assert "occupancy 0.5 if it is one atom" in d.suggestion
    assert "occupancy 1 if it is a split pair" in d.suggestion
    # a history step finds the site again when it is drawn, and says it once
    kept = rx.Refinement(_half_pnma(), INSTRUMENT)
    fit = kept.fit(_half_pnma_pattern(), plan=rx.RefinementPlan(
        stages=[Stage("scale", ["phases.*.scale"])]))
    for told in (fit, replay(kept.history, fit.node_id, _half_pnma_pattern())):
        assert [d.code for d in told.diagnostics].count("SITE_TWINS_KEPT") == 1
    # said once: the next result carries nothing new
    again = ref.run_stage(_half_pnma_pattern(), Stage("scale", ["phases.*.scale"]))
    assert "SITE_TWINS_KEPT" not in [d.code for d in again.diagnostics]


def test_edit_leaves_a_half_occupied_site_and_checkout_says_it_once():
    ref = rx.Refinement(Structure(phases=[_phase(*_PNMA, _ON, occ=0.5)]),
                        INSTRUMENT)
    ref.edit(structure=_half_pnma())
    ref.edit(structure=_half_pnma())                       # a second verb, same site
    assert _y(ref.structure, "X") == _OFF[1]
    result = ref.run_stage(_half_pnma_pattern(), Stage("scale", ["phases.*.scale"]))
    assert [d.code for d in result.diagnostics].count("SITE_TWINS_KEPT") == 1


def test_a_refinement_still_merges_where_the_site_would_overfill():
    """The positive control: at occupancy 0.6, 8 × 0.6 on a mirror puts 1.2 atoms in one place."""
    structure = Structure(phases=[_phase(*_PNMA, _OFF, occ=0.6)])
    ref = rx.Refinement(structure, INSTRUMENT, history=False)
    assert _y(ref.structure, "X") == 0.25
    assert [d.code for d in ref._twin_findings] == ["SITE_TWINS_MERGED"]


def test_a_file_reader_keeps_a_half_occupied_site():
    merged, found = _merge(_half_pnma())
    assert _y(merged, "X") == _OFF[1]
    assert [d.code for d in found] == ["SITE_TWINS_KEPT"]


def test_a_history_stored_with_a_half_occupied_site_keeps_it_and_says_so_once(tmp_path):
    path = tmp_path / "half.jsonl"
    ref = rx.Refinement(Structure(phases=[_phase(*_PNMA, _ON, occ=0.5)]),
                        INSTRUMENT, history=path)
    data = _half_pnma_pattern()
    ref.run_stage(data, Stage("scale", ["phases.*.scale"]))
    ref.run_stage(data, Stage("scale2", ["phases.*.scale"]))
    lines = []
    for line in path.read_text(encoding="utf-8").splitlines():
        doc = json.loads(line)
        if doc.get("node") is not None:
            doc["node"]["state"]["structure"]["phases"][0]["atoms"][0]["y"]["value"] = _OFF[1]
        lines.append(json.dumps(doc))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    found: list = []
    tree = RefinementTree.load(path, diagnostics=found)
    assert [d.code for d in found] == ["SITE_TWINS_KEPT"]
    assert f"stored in {len(tree)} nodes" in found[0].message
    for node_id in tree.order:
        assert _y(tree[node_id].state.structure, "X") == _OFF[1]


def test_the_load_warning_is_one_per_site_when_every_node_stores_another_coordinate(
        tmp_path, pbso4, pattern):
    """A refined log differs in the coordinate node by node; the finding is still one."""
    path = tmp_path / "refined.jsonl"
    ref = rx.Refinement(Structure(phases=[pbso4]), INSTRUMENT, history=path)
    ref.run_stage(pattern, Stage("scale", ["phases.*.scale"]))
    ref.run_stage(pattern, Stage("scale2", ["phases.*.scale"]))
    lines, k = [], 0
    for line in path.read_text(encoding="utf-8").splitlines():
        doc = json.loads(line)
        if doc.get("node") is not None:
            k += 1
            for atom in doc["node"]["state"]["structure"]["phases"][0]["atoms"]:
                if atom["label"] == "S2":
                    atom["y"]["value"] = 0.25 + 1e-4 + 1e-5 * k  # another one each node
        lines.append(json.dumps(doc))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    found: list = []
    tree = RefinementTree.load(path, diagnostics=found)
    (d,) = [d for d in found if d.code == "SITE_TWINS_MERGED"]
    assert k == len(tree) >= 3 and f"stored in {k} nodes" in d.message


# a coordinate the merge fixes must not stop the model opening (Yue, #1014 item 2)


def test_a_merged_centre_loses_vary_and_its_table_builds():
    """P-1 1a: ``fix_special_positions`` would clear ``vary``; so does the merge."""
    from rietx.params.vector import ParameterTable
    phase = _phase("P -1", (5.0, 6.0, 7.0, 80, 85, 95), (3e-4, -3e-4, 4e-4))
    for atom in phase.atoms:
        for axis in "xyz":
            getattr(atom, axis).vary = True
    structure = Structure(phases=[phase])
    merged, found = _merge(structure)
    (a,) = merged.phases[0].atoms
    assert not any(getattr(a, axis).vary for axis in "xyz")
    assert all(getattr(structure.phases[0].atoms[0], axis).vary for axis in "xyz")
    (d,) = found
    assert "vary=False" in d.message
    ParameterTable(merged, INSTRUMENT)                     # no "fully fixed special position"


def test_a_merged_mirror_site_keeps_the_vary_of_its_free_coordinates():
    """The negative arm: Pnma 4c still moves in x and z, so nothing is cleared."""
    phase = _phase(*_PNMA, _OFF)
    for axis in "xyz":
        getattr(phase.atoms[0], axis).vary = True
    merged, found = _merge(Structure(phases=[phase]))
    (a,) = merged.phases[0].atoms
    assert a.x.vary and a.y.vary and a.z.vary
    assert "vary=False" not in found[0].message


def test_a_merged_site_with_an_anisotropic_tensor_is_projected_and_its_table_builds():
    """Pnma 4c allows U11, U22, U33, U13 only; U12 and U23 were free at 8c."""
    from rietx.params.vector import ParameterTable
    from rietx.schemas import AnisoU
    phase = _phase(*_PNMA, _OFF)
    u = dict(u11=0.010, u22=0.012, u33=0.011, u12=3e-4, u13=1e-3, u23=2e-4)
    phase.atoms[0].aniso = AnisoU(**{k: Parameter(value=v, vary=True) for k, v in u.items()})
    structure = Structure(phases=[phase])
    merged, found = _merge(structure)
    t = merged.phases[0].atoms[0].aniso
    assert (t.u12.value, t.u23.value) == (0.0, 0.0)
    assert (t.u11.value, t.u22.value, t.u33.value, t.u13.value) == (0.010, 0.012, 0.011, 1e-3)
    assert structure.phases[0].atoms[0].aniso.u12.value == 3e-4      # caller's untouched
    assert "projected" in found[0].message
    ParameterTable(merged, INSTRUMENT)


def test_a_tensor_already_allowed_is_not_touched_nor_mentioned():
    from rietx.schemas import AnisoU
    phase = _phase(*_PNMA, _OFF)
    phase.atoms[0].aniso = AnisoU(
        u11=Parameter(value=0.01), u22=Parameter(value=0.012), u33=Parameter(value=0.011))
    _, found = _merge(Structure(phases=[phase]))
    assert "projected" not in found[0].message


def test_the_suggestions_read_the_reach_constant(monkeypatch):
    """A retune cannot leave the advice stale: the figure comes from the constant."""
    import rietx.crystallography.twins as twins
    monkeypatch.setattr(twins, "TWIN_COORD_TOL", 0.0003)
    _, merged = _merge(Structure(phases=[_phase(*_PNMA, _OFF, occ=1.0)]))
    assert "0.0003 (fractional)" in merged[0].suggestion and "0.0005" not in merged[0].suggestion
    kept: list = []
    merge_site_twins(_half_pnma(), diagnostics=kept)
    assert "0.0003 (fractional)" in kept[0].suggestion and "0.0005" not in kept[0].suggestion


# ------------------------------------------------ round 4: Yue's review at e18006a7


def _o5(pbso4) -> int:
    return [a.label for a in pbso4.atoms].index("O5")


def test_a_hold_follows_its_direction_through_the_dof_renumbering(pbso4):
    """O5 (Pnma 8d → 4c on y = ¼): DOFs x, y, z become x, z.  The fix rides on y and z
    themselves (WP-2341), so y's is moot on the mirror and z's reads ``dof.1`` with
    nothing renumbered, instead of freezing z by accident of its number."""
    j = _o5(pbso4)
    site = "phases.0.atoms.O5"
    ref = rx.Refinement(Structure(phases=[pbso4]), INSTRUMENT, history=False)
    ref.hold([f"{site}.dof.1", f"{site}.dof.2"])         # y and z on the general position
    ref.set_values({f"{site}.dof.1": 0.2501 - pbso4.atoms[j].y.value})   # y → 0.2501
    assert _y(ref.structure, "O5") == 0.25
    assert _fixed(ref) == {f"{site}.dof.1"}          # was dof.2: z
    rows = {r.path: r for r in ref.parameters()}
    assert rows[f"{site}.dof.1"].held_because and not rows[f"{site}.dof.0"].held_because
    (d,) = [d for d in ref._twin_findings if d.code == "SITE_TWINS_MERGED"]
    assert "Constraints:" not in d.message
    atom = ref.structure.phases[0].atoms[j]
    assert (atom.y.vary, atom.z.vary, atom.x.vary) == (False, False, None)


def test_a_tie_on_a_renumbered_dof_follows_it_or_is_dropped(pbso4):
    j = _o5(pbso4)
    site = "phases.0.atoms.O5"
    ref = rx.Refinement(Structure(phases=[pbso4]), INSTRUMENT, history=False)
    ref.tie(f"{site}.dof.2", f"{site}.dof.0")            # z follows x
    ref.set_values({f"{site}.dof.1": 0.2501 - pbso4.atoms[j].y.value})
    assert list(ref._ties) == [f"{site}.dof.1"]          # the tie on z, renumbered
    assert ref._ties[f"{site}.dof.1"].sources == [f"{site}.dof.0"]
    rows = {r.path: r for r in ref.parameters()}
    assert rows[f"{site}.dof.1"].tie is not None


def test_a_tie_on_the_direction_the_position_fixes_is_dropped_and_said(pbso4):
    j = _o5(pbso4)
    site = "phases.0.atoms.O5"
    ref = rx.Refinement(Structure(phases=[pbso4]), INSTRUMENT, history=False)
    ref.tie(f"{site}.dof.2", f"{site}.dof.1")            # z follows y
    ref.set_values({f"{site}.dof.1": 0.2501 - pbso4.atoms[j].y.value})
    assert not ref._ties
    (d,) = [d for d in ref._twin_findings if d.code == "SITE_TWINS_MERGED"]
    assert f"the tie on {site}.dof.2 was dropped" in d.message


def test_a_stored_history_carries_its_holds_through_the_merge(tmp_path, pbso4, pattern):
    """The load route: a node recorded with a hold on z, its site stored off the mirror.

    A hold now writes z's setting on the stored models (WP-2341), which no
    renumbering touches.  A document written before that carries the hold as a
    path on the node's state (``RefinementState.holds``), and that path still
    follows z."""
    j = _o5(pbso4)
    site = "phases.0.atoms.O5"
    path = tmp_path / "held.jsonl"
    ref = rx.Refinement(Structure(phases=[pbso4]), INSTRUMENT, history=path)
    ref.hold([f"{site}.dof.2"])
    ref.run_stage(pattern, Stage("scale", ["phases.*.scale"]))
    lines = []
    for line in path.read_text(encoding="utf-8").splitlines():
        doc = json.loads(line)
        if doc.get("node") is not None:
            doc["node"]["state"]["structure"]["phases"][0]["atoms"][j]["y"]["value"] = 0.2501
            doc["node"]["state"]["holds"] = [f"{site}.dof.2"]       # as an old document
        lines.append(json.dumps(doc))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    tree = RefinementTree.load(path)
    holds = {h for nid in tree.order for h in tree[nid].state.holds}
    assert holds == {f"{site}.dof.1"}
    atom = tree[tree.order[-1]].state.structure.phases[0].atoms[j]
    assert atom.y.value == 0.25 and atom.z.vary is False


def _shared_site(occ_fe: float, occ_mn: float) -> Structure:
    phase = _phase(*_PNMA, _OFF, occ=occ_fe)
    twin = phase.atoms[0].model_copy(deep=True)
    twin.label, twin.species = "Y", "Mn"
    twin.occ = Parameter(value=occ_mn)
    return Structure(phases=[phase.model_copy(update={"atoms": [phase.atoms[0], twin]})])


def test_the_occupancy_gate_sums_the_atoms_sharing_a_site():
    """Fe 0.5 + Mn 0.5 on one site, 8 → 4: each passes the gate alone (0.5 × 2 = 1),
    but the position holds (0.5 + 0.5) × 2 = 2 atoms, so both merge."""
    ref = rx.Refinement(_shared_site(0.5, 0.5), INSTRUMENT, history=False)
    assert [d.code for d in ref._twin_findings] == ["SITE_TWINS_MERGED"] * 2
    assert {a.y.value for a in ref.structure.phases[0].atoms} == {0.25}


def test_a_shared_site_that_still_fits_is_kept_as_stored():
    """The negative arm: 0.25 + 0.25 gives (0.5) × 2 = 1, a split pair is possible."""
    ref = rx.Refinement(_shared_site(0.25, 0.25), INSTRUMENT, history=False)
    assert [d.code for d in ref._twin_findings] == ["SITE_TWINS_KEPT"] * 2
    assert {a.y.value for a in ref.structure.phases[0].atoms} == {_OFF[1]}


def test_the_adp_projection_of_a_merge_is_positive_definite_and_allowed():
    """P6/mmm 6j, (x, 0, 0) stated 3e-4 off: the merge's group average of a
    positive-definite tensor stays positive definite for every tensor (a
    least-squares projection in the six components failed 1.3 % of them) and
    lies in the allowed subspace, so the table builds."""
    from rietx.crystallography.adp import is_positive_definite
    from rietx.params.vector import ParameterTable
    from rietx.schemas import AnisoU

    rng = np.random.default_rng(1014)
    bad = 0
    for k in range(1500):
        q, _ = np.linalg.qr(rng.normal(size=(3, 3)))
        w = np.exp(rng.uniform(0.0, np.log(20.0), size=3)) * 0.01
        u = q @ np.diag(w) @ q.T
        u6 = dict(u11=u[0, 0], u22=u[1, 1], u33=u[2, 2], u12=u[0, 1], u13=u[0, 2], u23=u[1, 2])
        phase = _phase("P 6/m m m", (5.0, 5.0, 8.0, 90, 90, 120),
                       (0.3, 3e-4, -2e-4))
        phase.atoms[0].aniso = AnisoU(**{n: Parameter(value=float(v)) for n, v in u6.items()})
        merged, found = _merge(Structure(phases=[phase]))
        assert found, k
        t = merged.phases[0].atoms[0].aniso
        vals = [t.u11.value, t.u22.value, t.u33.value, t.u12.value, t.u13.value, t.u23.value]
        bad += not is_positive_definite(vals)
        if k < 20:
            ParameterTable(merged, INSTRUMENT)
    assert bad == 0


# ------------------------------------------------ round 5: Yue's review at 7b9a18b4


@pytest.mark.parametrize("z, after", [
    (5.0e-4, 2), (6.0e-4, 4), (7.0e-4, 4), (8.0e-4, 4), (2.4e-3, 4)])
def test_the_partial_merge_does_not_switch_off_when_a_second_coordinate_is_further_out(z, after):
    """P m m m, c = 40 Å, (2e-4, 0.3, z): x is within reach throughout, z only up
    to 5e-4.  Past it the z operation is dropped and x still merges (8 → 4)."""
    sg = resolve_group("P m m m", None)
    merge = site_twin_merge(sg, (4.0, 4.0, 40.0, 90, 90, 90), np.array([2e-4, 0.3, z]))
    assert merge is not None and (merge.before, merge.after) == (8, after)
    assert merge.position[0] == pytest.approx(0.0, abs=1e-12)
    assert merge.position[2] == pytest.approx(0.0 if after == 2 else z, abs=1e-12)


def test_a_group_that_cannot_close_on_the_kept_operations_merges_nothing():
    """The negative arm: both coordinates beyond the reach leave the site alone."""
    sg = resolve_group("P m m m", None)
    assert site_twin_merge(sg, (4.0, 4.0, 40.0, 90, 90, 90),
                           np.array([6e-4, 0.3, 7e-4])) is None


def test_every_rotation_in_gemmis_settings_has_row_sums_of_at_most_two():
    """Pins ``_TWIN_SEARCH_FACTOR``: |(R − I)d| ≤ 3|d| because |row sum of R| ≤ 2."""
    import gemmi
    worst = 0
    for sg in gemmi.spacegroup_table():
        for op in resolve_group(sg.xhm(), None).operations():
            rot = np.array(op.rot, dtype=np.float64) / gemmi.Op.DEN
            worst = max(worst, np.abs(rot).sum(axis=1).max())
    assert worst <= 2.0 + 1e-12


def _o5_state(pbso4):
    j = _o5(pbso4)
    site = "phases.0.atoms.O5"
    ref = rx.Refinement(Structure(phases=[pbso4]), INSTRUMENT, history=False)
    return ref, j, site


def _z_dofs(ref, j) -> list[int]:
    """Indices of the DOFs of atom j whose direction is z, in the model as it is now."""
    sg = resolve_group(ref.structure.phases[0].space_group, None)
    a = ref.structure.phases[0].atoms[j]
    from rietx.crystallography.wyckoff import coordinate_basis, stabilizer_rotations
    basis = coordinate_basis(stabilizer_rotations(
        sg, np.array([a.x.value, a.y.value, a.z.value])))
    return [k for k, v in enumerate(basis) if np.allclose(np.abs(v), (0, 0, 1))]


def _drift_y(ref, j, y):
    """A coordinate written as a stage writes it back: into the model, merging nothing."""
    ref.structure.phases[0].atoms[j].y.value = y


def test_a_branch_and_a_trial_carry_the_constraints_through_their_own_merge(pbso4):
    ref, j, site = _o5_state(pbso4)
    ref.hold([f"{site}.dof.1"])                          # y
    ref.tie(f"{site}.dof.2", f"{site}.dof.0")            # z follows x
    _drift_y(ref, j, 0.2502)
    for make in (lambda r: r._trial(record=False), lambda r: r._trial()):
        other = make(ref)
        assert _y(other.structure, "O5") == 0.25
        assert _fixed(other) == set()                # y is fixed on the mirror
        assert list(other._ties) == [f"{site}.dof.1"]    # z is dof.1 there
        assert other._ties[f"{site}.dof.1"].sources == [f"{site}.dof.0"]
        assert _z_dofs(other, j) == [1]


def test_an_instrument_edit_keeps_a_user_tie_on_a_site_a_fit_left_near_the_mirror(pbso4):
    ref, j, site = _o5_state(pbso4)
    ref.tie(f"{site}.dof.2", f"{site}.dof.0")
    _drift_y(ref, j, 0.2502)
    ref.edit(instrument=ref.instrument.model_copy(deep=True))
    assert ref._ties, "the tie fell off in an edit that touched only the instrument"
    rows = {r.path: r for r in ref.parameters()}
    assert any(r.tie is not None for p, r in rows.items() if p.startswith(site))


def test_an_edit_reads_the_old_numbering_off_the_current_model_not_the_candidate(pbso4):
    """O5 on the mirror: DOFs x, z; a hold on ``dof.1`` is z.  An edit moving it to
    y = 0.2502 merges it back onto the mirror, so z stays held and nothing is dropped."""
    ref, j, site = _o5_state(pbso4)
    ref.set_values({f"{site}.dof.1": 0.25 - pbso4.atoms[j].y.value})   # y onto the mirror
    assert _z_dofs(ref, j) == [1]
    ref.hold([f"{site}.dof.1"])
    candidate = ref.structure.model_copy(deep=True)
    candidate.phases[0].atoms[j].y.value = 0.2502
    ref.edit(structure=candidate)
    assert _fixed(ref) == {f"{site}.dof.1"}
    assert not any("dropped" in d.message for d in ref._twin_findings)


@pytest.mark.parametrize("y", [0.25004, 0.2501])
def test_a_site_that_becomes_special_without_a_merge_carries_its_constraints(pbso4, y):
    """5e-5 of the mirror ``site_orbit`` already counts the site as special, so no
    merge fires, but the DOFs still renumber."""
    ref, j, site = _o5_state(pbso4)
    ref.hold([f"{site}.dof.1", f"{site}.dof.2"])
    ref.set_values({f"{site}.dof.1": y - pbso4.atoms[j].y.value})
    assert _fixed(ref) == {f"{site}.dof.1"}          # z, renumbered; y's fix is moot
    assert _z_dofs(ref, j) == [1]
    said = [d for d in ref._twin_findings
            if d.code in ("SITE_TWINS_MERGED", "SITE_DOFS_RENUMBERED")]
    # the fix rides on y and z (WP-2341), so no constraint moved and none is named
    assert not any("Constraints:" in d.message for d in said)


def test_a_loaded_history_keeps_the_constraints_note_when_only_later_nodes_hold_it(
        tmp_path, pbso4, pattern):
    j = _o5(pbso4)
    site = "phases.0.atoms.O5"
    path = tmp_path / "held.jsonl"
    ref = rx.Refinement(Structure(phases=[pbso4]), INSTRUMENT, history=path)
    ref.run_stage(pattern, Stage("scale", ["phases.*.scale"]))
    ref.hold([f"{site}.dof.1"])                          # y, held after the first stage
    ref.run_stage(pattern, Stage("scale2", ["phases.*.scale"]))
    lines = []
    for line in path.read_text(encoding="utf-8").splitlines():
        doc = json.loads(line)
        if doc.get("node") is not None:
            atom = doc["node"]["state"]["structure"]["phases"][0]["atoms"][j]
            atom["y"]["value"] = 0.2501
            if atom["y"]["vary"] is False:     # held: as an old document stored it
                doc["node"]["state"]["holds"] = [f"{site}.dof.1"]
        lines.append(json.dumps(doc))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    found: list = []
    RefinementTree.load(path, diagnostics=found)
    (d,) = [d for d in found if d.code == "SITE_TWINS_MERGED" and d.where == [site]]
    assert "Constraints: " in d.message
    assert f"the hold on {site}.dof.1 was dropped" in d.message
    # the hold itself is a set_vary node now (WP-2341), its turn_off on y
    assert f"the recorded set_vary's turn_off on {site}.dof.1 was dropped" in d.message
    assert d.message.count("Constraints:") == 1


@pytest.mark.parametrize("dx", [0.0, 1e-5, 2e-4])
def test_co_occupants_are_grouped_at_the_merges_own_reach(dx):
    """Fe and Mn at 0.5 each, the second ``dx`` along x: one place to within the reach."""
    structure = _shared_site(0.5, 0.5)
    atoms = list(structure.phases[0].atoms)
    atoms[1] = atoms[1].model_copy(update={"x": Parameter(value=_OFF[0] + dx)})
    structure = Structure(phases=[structure.phases[0].model_copy(update={"atoms": atoms})])
    ref = rx.Refinement(structure, INSTRUMENT, history=False)
    assert [d.code for d in ref._twin_findings] == ["SITE_TWINS_MERGED"] * 2
    assert {a.y.value for a in ref.structure.phases[0].atoms} == {0.25}


def test_co_occupants_further_apart_than_the_reach_are_not_one_place():
    structure = _shared_site(0.5, 0.5)
    atoms = list(structure.phases[0].atoms)
    atoms[1] = atoms[1].model_copy(update={"x": Parameter(value=_OFF[0] + 2e-3)})
    structure = Structure(phases=[structure.phases[0].model_copy(update={"atoms": atoms})])
    _, found = _merge(structure)
    assert [d.code for d in found] == ["SITE_TWINS_KEPT"] * 2


def _route_set_values(ref, j, site, y0):
    ref.set_values({f"{site}.dof.1": 0.25004 - y0})
    return ref


def _route_set_values_merge(ref, j, site, y0):
    ref.set_values({f"{site}.dof.1": 0.2501 - y0})
    return ref


def _route_write_back(ref, j, site, y0):
    table = ref._working_table()
    {e.path: e for e in table.entries}[f"{site}.dof.1"].value = 0.25004 - y0
    table.refresh_ties()
    ref._write_back(table)
    return ref


def _route_edit_structure(ref, j, site, y0):
    candidate = ref.structure.model_copy(deep=True)
    candidate.phases[0].atoms[j].y.value = 0.2502
    ref.edit(structure=candidate)
    return ref


def _route_edit_structure_with_an_atom_added(ref, j, site, y0):
    """The GUI's add-atom path: O5 drifted by a write-back, then a structure with one more atom."""
    _drift_y(ref, j, 0.2502)
    candidate = ref.structure.model_copy(deep=True)
    extra = candidate.phases[0].atoms[0].model_copy(deep=True)
    extra.label = "Xtra"
    extra.x.value = 0.123
    candidate.phases[0].atoms.append(extra)
    ref.edit(structure=candidate)
    return ref


def _route_edit_structure_with_an_unrelated_atom_renamed(ref, j, site, y0):
    _drift_y(ref, j, 0.2502)
    candidate = ref.structure.model_copy(deep=True)
    (k,) = [n for n, a in enumerate(candidate.phases[0].atoms) if a.label == "Pb1"] or [0]
    candidate.phases[0].atoms[k].label += "_renamed"
    ref.edit(structure=candidate)
    return ref


def _route_edit_instrument(ref, j, site, y0):
    _drift_y(ref, j, 0.2502)
    ref.edit(instrument=ref.instrument.model_copy(deep=True))
    return ref


def _route_branch(ref, j, site, y0):
    _drift_y(ref, j, 0.2502)
    return ref._trial()


def _route_trial(ref, j, site, y0):
    _drift_y(ref, j, 0.2502)
    return ref._trial(record=False)


@pytest.mark.parametrize("route", [
    _route_set_values, _route_set_values_merge, _route_write_back,
    _route_edit_structure, _route_edit_structure_with_an_atom_added,
    _route_edit_structure_with_an_unrelated_atom_renamed,
    _route_edit_instrument, _route_branch, _route_trial])
def test_every_route_keeps_a_hold_on_z_and_a_tie_to_it_on_z(pbso4, route):
    """The class pin (round 5, items 2-6): a hold on z and a tie from x to z on a
    near-special site, through every route that can move the site — z stays held
    and the tie's source is still z."""
    ref, j, site = _o5_state(pbso4)
    ref.hold([f"{site}.dof.2"])                          # z on the general position
    ref.tie(f"{site}.dof.0", f"{site}.dof.2")            # x follows z
    out = route(ref, j, site, pbso4.atoms[j].y.value)
    (k,) = _z_dofs(out, j)
    assert _fixed(out) == {f"{site}.dof.{k}"}
    assert [s for s, _ in out._ties[f"{site}.dof.0"].terms] == [f"{site}.dof.{k}"]


# ------------------------------------------------ round 6: Yue's review at d7d45e08


@pytest.mark.parametrize("group", ["P 63/m m c", "P 6/m m m"])
def test_a_site_near_a_three_or_six_fold_axis_merges_wherever_the_axis_is_in_reach(group):
    """Sweeps offsets from the (⅓, ⅔, z) axis out to 0.9 × the reach in every
    direction.  The axis point is within reach by construction, so every one
    must merge onto it, including the offsets where two of the three mirrors
    through the axis have a longer own move than the reach and the kept
    operations alone do not close into a group."""
    sg = resolve_group(group, None)
    cell = (5.0, 5.0, 8.0, 90, 90, 120)
    rng = np.random.default_rng(1014)
    r = 0.9 * TWIN_COORD_TOL
    special = 4        # Wyckoff 2c-type axis at z ≠ 0: 4f of P 6₃/mmc, 4h of P 6/mmm
    merged = 0
    for _ in range(400):
        d = rng.uniform(-r, r, size=2)
        x = np.array([1 / 3 + d[0], 2 / 3 + d[1], 0.0705])
        merge = site_twin_merge(sg, cell, x)
        if merge is None:           # already special at site_orbit's own tolerance
            assert site_orbit(sg, x).multiplicity == special, d
            continue
        assert merge.after == special and merge.before > special, d
        np.testing.assert_allclose(merge.position[:2], [1 / 3, 2 / 3], atol=1e-12)
        merged += 1
    assert merged > 300


# ------------------------------------------------ round 7: Yue's review at d83c96c1

@pytest.mark.parametrize("group, cell", [("P m -3 m", (5.0, 5.0, 5.0, 90, 90, 90)),
                                         ("I 4/m m m", (4.0, 4.0, 9.0, 90, 90, 90))])
def test_a_site_near_a_fourfold_axis_merges_wherever_the_axis_or_a_mirror_is_in_reach(group, cell):
    """Sweeps offsets from the (0, 0, z) fourfold axis out to 1.2 × the reach.  Within
    0.9 × the reach the axis itself is in reach and must be the position; past it
    the operations each pass on their own move while their group's axis does not,
    and the site must still land on a mirror that is in reach (main merges there;
    round 6's group generation refused the whole site)."""
    sg = resolve_group(group, None)
    rng = np.random.default_rng(1014)
    reach = TWIN_COORD_TOL
    axis = site_orbit(sg, np.array([0.0, 0.0, 0.1232])).multiplicity
    refused = []
    for _ in range(600):
        d = rng.uniform(-1.2 * reach, 1.2 * reach, size=2)
        x = np.array([d[0], d[1], 0.1232])
        if site_orbit(sg, x).multiplicity < 2 * axis:   # already special at site_orbit's tolerance
            continue
        merge = site_twin_merge(sg, cell, x)
        # the oracle: every coordinate within 0.9 × reach of 0 snaps to it, and a
        # merge is owed exactly when that point carries fewer positions than x
        snapped = np.where(np.abs(d) <= 0.9 * reach, 0.0, d)
        owed = (site_orbit(sg, x).multiplicity
                > site_orbit(sg, np.array([*snapped, 0.1232]), tol=1e-9).multiplicity)
        axis_in_reach = max(abs(d[0]), abs(d[1])) <= 0.9 * reach
        if merge is None:
            if owed:
                refused.append(d)
            continue
        assert merge.before > merge.after
        if axis_in_reach:
            assert merge.after == axis, d
            np.testing.assert_allclose(merge.position[:2], [0.0, 0.0], atol=1e-12)
        assert float(np.max(np.abs(merge.position - x))) <= reach * 1.01, d
    assert not refused, refused[:3]


def test_the_reviewers_site_near_the_cubic_axis_merges():
    """Yue's case: Fe at (-0.000513, 0.000096, 0.1232) in P m-3m, a = 5 Å."""
    sg = resolve_group("P m -3 m", None)
    merge = site_twin_merge(sg, (5.0, 5.0, 5.0, 90, 90, 90),
                            np.array([-0.000513, 0.000096, 0.1232]))
    assert merge is not None and merge.before > merge.after
    # three mirrors of 4mm have a fixed point within reach (y = 0 at 9.6e-5,
    # x = -y at 3.0e-4, x = y at 4.3e-4): the site lands on the nearest, y = 0
    # (round 8, item 1), so x is untouched and y goes to zero
    assert merge.position == pytest.approx([-0.000513, 0.0, 0.1232], abs=1e-9)
    assert (merge.before, merge.after) == (48, 24)


@pytest.mark.parametrize("shift", [+1, -1])
def test_a_shift_of_atom_indices_puts_the_findings_at_the_sites_new_path(pbso4, shift):
    """Round 7, item 2: O5 drifts to y = 0.2502 with a hold on z and a tie onto z, then
    ``edit(structure=)`` inserts an atom at index 0 (shift +1) or removes atom 0
    (shift -1).  The hold and the tie follow O5 to its new index, the
    ``SITE_TWINS_MERGED`` there carries the "Constraints:" note, and no
    ``SITE_DOFS_RENUMBERED`` names the atom that now holds the old index."""
    ref, j, site = _o5_state(pbso4)
    ref.hold([f"{site}.dof.2"])
    ref.tie(f"{site}.dof.0", f"{site}.dof.2")
    _drift_y(ref, j, 0.2502)
    candidate = ref.structure.model_copy(deep=True)
    atoms = candidate.phases[0].atoms
    if shift > 0:
        extra = atoms[0].model_copy(deep=True)
        extra.label = "Xtra"
        extra.x.value = 0.123
        atoms.insert(0, extra)
    else:
        del atoms[0]
    ref.edit(structure=candidate)
    new_site = "phases.0.atoms.O5"
    (k,) = _z_dofs(ref, j + shift)
    assert _fixed(ref) == {f"{new_site}.dof.{k}"}
    assert [src for src, _ in ref._ties[f"{new_site}.dof.0"].terms] == [f"{new_site}.dof.{k}"]
    findings = [d for d in ref._twin_findings]
    (merged,) = [d for d in findings if d.code == "SITE_TWINS_MERGED"]
    assert merged.where == [new_site] and "Constraints:" in merged.message
    assert not [d for d in findings if d.code == "SITE_DOFS_RENUMBERED"], findings


def test_the_reviewers_site_near_the_hexagonal_axis_merges():
    """Yue's case: Fe at (0.332848, 0.666937, 0.070472) in P 6₃/mmc, 4.85e-4 per coordinate."""
    sg = resolve_group("P 63/m m c", None)
    merge = site_twin_merge(sg, (5.0, 5.0, 8.0, 90, 90, 120),
                            np.array([0.332848, 0.666937, 0.070472]))
    assert merge is not None and (merge.before, merge.after) == (24, 4)


def test_a_site_further_than_the_reach_from_every_hexagonal_special_position_is_left():
    """The negative arm: ~2e-3 from the axis and from every mirror through it."""
    sg = resolve_group("P 63/m m c", None)
    assert site_twin_merge(sg, (5.0, 5.0, 8.0, 90, 90, 120),
                           np.array([1 / 3 + 2.0e-3, 2 / 3 + 1.0e-3, 0.0705])) is None


def test_a_site_that_loses_its_symmetry_says_so_in_its_own_words(pbso4):
    """O5 on the mirror (DOFs x, z), z freed by a stage and then held; an edit moves it
    off to y = 0.30: the hold follows z to ``dof.2`` (it rides on z, WP-2341), the
    plan's free path is renumbered, and the message does not say the site gained
    anything."""
    ref, j, site = _o5_state(pbso4)
    ref.set_values({f"{site}.dof.1": 0.25 - pbso4.atoms[j].y.value})
    ref.hold([f"{site}.dof.1"])
    ref._free_paths = [f"{site}.dof.1"]                  # as a stage that freed z leaves it
    candidate = ref.structure.model_copy(deep=True)
    candidate.phases[0].atoms[j].y.value = 0.30
    ref.edit(structure=candidate)
    assert _fixed(ref) == {f"{site}.dof.2"}
    (d,) = [d for d in ref._twin_findings if d.code == "SITE_DOFS_RENUMBERED"]
    assert "gained" not in d.message and f"{site}.dof.2" in d.message


# ---- round 6, item 4: the write-back carry is priced on the atoms it can matter for

def test_the_stabilizer_indices_are_the_ones_site_orbit_reports():
    """Pins ``site_stabilizer_indices`` to ``site_orbit``'s own stabiliser on sites of
    every kind: general, special, near-special and jittered off a cubic position."""
    from rietx.crystallography.symmetry import site_stabilizer_indices
    rng = np.random.default_rng(6)
    for name in ("P n m a", "P 63/m m c", "I 21 3", "P m -3 m"):
        sg = resolve_group(name, None)
        for _ in range(60):
            base = rng.choice([0.0, 0.25, 1 / 3, 0.5, 0.123], size=3)
            x = base + rng.choice([0.0, 3e-5, 2e-4], size=3) * rng.uniform(-1, 1, size=3)
            ops = site_stabilizer_indices(sg, x)
            assert len(ops) == len(site_orbit(sg, x).stabilizer), (name, x)


def test_an_atom_whose_site_symmetry_did_not_change_costs_no_orbit(pbso4, monkeypatch):
    """Every atom moved by 1e-5, none onto or off a special position: ``numbering_moves``
    finds nothing and never builds an orbit (the walk over the whole group)."""
    from rietx.crystallography import twins
    structure = Structure(phases=[pbso4])
    new = structure.model_copy(deep=True)
    for a in new.phases[0].atoms:
        a.x.value += 1e-5
        a.z.value += 1e-5

    def boom(*a, **k):
        raise AssertionError("site_orbit was called")
    monkeypatch.setattr(twins, "site_orbit", boom)
    import rietx.crystallography.wyckoff as wy
    monkeypatch.setattr(wy, "site_orbit", boom)
    assert twins.numbering_moves(structure, new) == {}


def test_a_snapshot_reads_as_the_structure_it_was_taken_from(pbso4):
    from rietx.crystallography.twins import coordinate_snapshot, numbering_moves
    ref, j, site = _o5_state(pbso4)
    before = coordinate_snapshot(ref.structure)
    full = ref.structure.model_copy(deep=True)
    _drift_y(ref, j, 0.2502)
    merged, _ = _merge(ref.structure)
    assert numbering_moves(before, merged) == numbering_moves(full, merged) != {}


# ------------------------------------------------ round 6, item 8: FullProf's Occ column

def _pcr_model_off_the_mirror(pbso4, tmp_path, y="0.2501"):
    from rietx.io.projects.fullprof import read_fullprof_pcr, write_fullprof_pcr
    written = tmp_path / "on.pcr"
    write_fullprof_pcr(Structure(phases=[pbso4]), written)
    edited = tmp_path / "off.pcr"
    edited.write_text(_s2_off_the_mirror(written.read_text(encoding="utf-8"), y),
                      encoding="utf-8")
    return edited, read_fullprof_pcr(edited)


def _halved(model, factor):
    """Every Occ scaled by ``factor``: the common factor FullProf's column leaves free."""
    for a in model.nuclear_phases[0].atoms:
        a.values["occ"] = dataclasses.replace(a.values["occ"],
                                              value=a.values["occ"].value * factor)
    return model


@pytest.mark.parametrize("factor", [1.0, 2.0, 0.5, 0.25])
def test_the_route_does_not_depend_on_fullprofs_free_common_factor(pbso4, tmp_path, factor):
    """Round 7, item 3.  S2 off the Pnma mirror, every Occ scaled by F: the same site is
    merged, in the same words, at F = 1, 2, 0.5 and 0.25 (at F = 0.5 the gate once read
    0.5 x 2 = 1 and a fallback decided instead)."""
    from rietx.io.projects.fullprof import occupancy_factor
    from rietx.io.projects.fullprof import to_structure as pcr_to_structure
    reference: list = []
    pcr_to_structure(_pcr_model_off_the_mirror(pbso4, tmp_path)[1], diagnostics=reference)
    _, model = _pcr_model_off_the_mirror(pbso4, tmp_path)
    model = _halved(model, factor)
    assert occupancy_factor(model.nuclear_phases[0]) > 0
    found: list = []
    phase = pcr_to_structure(model, diagnostics=found).phases[0]
    assert _counts(phase)["S"] == 4
    (d,) = [d for d in found if d.code == "SITE_TWINS_MERGED"]
    (ref,) = [d for d in reference if d.code == "SITE_TWINS_MERGED"]
    assert d.message == ref.message


def test_the_fullprof_message_gives_the_files_occ_and_both_readings_in_numbers(pbso4, tmp_path):
    from rietx.io.projects.fullprof import to_structure as pcr_to_structure
    _, model = _pcr_model_off_the_mirror(pbso4, tmp_path)
    found: list = []
    pcr_to_structure(model, diagnostics=found)
    (d,) = [d for d in found if d.code == "SITE_TWINS_MERGED"]
    assert "Occ is occupancy x m/M" in d.message and "split pair" in d.message
    assert "8 positions at occupancy 0.5 each, which holds 4 atoms per cell" in d.message
    assert "occupancy unchanged" not in d.message and "8 × 1 = 8" not in d.message
    # round 8, item 2: both positions, as the generic message gives them
    import re
    m = re.search(r"moved onto (\[[^\]]+\]) from the stated (\[[^\]]+\])", d.message)
    assert m, d.message
    onto, stated = eval(m.group(1)), eval(m.group(2))
    assert onto[1] == pytest.approx(0.25) and stated[1] != pytest.approx(0.25, abs=1e-9)
    assert d.message.count(model.path or "<model>") == 1       # prefix once, not twice


def test_a_note_the_merge_adds_after_its_content_sentence_is_found():
    """The FullProf rewrite used to split at ' Atoms per cell' and drop everything the
    merge said after that sentence (coordinates released, a tensor projected)."""
    from rietx.crystallography.twins import message_notes
    assert message_notes("x. Atoms per cell (multiplicity × occupancy): 8 × 0.5 = 4 → "
                         "4 × 0.5 = 2. Coordinates y released.") == " Coordinates y released."
    assert message_notes("x. Atoms per cell (multiplicity × occupancy): 8 × 1 = 8 → 4 × 1 = 4.") == ""
    assert message_notes("no content sentence") == ""



# ------------------------------------- #1014's follow-ups (Yue's round 6, not blocking)
#
# Each coupled position below is from International Tables vol. A: P 6₃/mmc 12k
# (x, 2x, z), P m-3m 24m (x, x, z), and R-3m 18h (x, -x, z) in the hexagonal
# setting.  On each, one DOF moves x and y together and the other moves z.

_COUPLED = [
    ("P 63/m m c", (5.0, 5.0, 8.0, 90, 90, 120), lambda x: 2 * x, 12),
    ("P m -3 m", (5.0, 5.0, 5.0, 90, 90, 90), lambda x: x, 24),
    ("R -3 m:H", (5.0, 5.0, 14.0, 90, 90, 120), lambda x: -x, 18),
]


def _onto_coupled(group, cell, y_of_x, hold: list[int], *, free: list[int] = (),
                  plan_free: list[int] = (), tie: tuple[int, int] | None = None):
    """A general site moved within the reach of the coupled position, as ``set_values``
    moves one; ``hold``, ``free``, ``plan_free`` and ``tie`` name DOFs on the general
    position.  ``free`` sets them to refine; ``plan_free`` leaves them in the plan's
    free set, as a stage that freed them does (``Refinement._free_paths``)."""
    x, z = 0.17, 0.0705
    ref = rx.Refinement(Structure(phases=[_phase(group, cell, (x, 0.29, z))]),
                        INSTRUMENT, history=False)
    site = "phases.0.atoms.X"
    if hold:
        ref.hold([f"{site}.dof.{k}" for k in hold])
    if free:
        ref.set_vary([f"{site}.dof.{k}" for k in free], True)
    if plan_free:
        ref._free_paths = [f"{site}.dof.{k}" for k in plan_free]
    if tie is not None:
        ref.tie(f"{site}.dof.{tie[0]}", f"{site}.dof.{tie[1]}")
    ref.set_values({f"{site}.dof.1": (y_of_x(x) % 1.0) + 2e-4 - 0.29})
    return ref, site


def _directions(ref) -> np.ndarray:
    """The site's DOF directions in (x, y, z) at its position now, read off the group."""
    from rietx.crystallography.wyckoff import coordinate_basis, stabilizer_rotations
    phase = ref.structure.phases[0]
    a = phase.atoms[0]
    return coordinate_basis(stabilizer_rotations(
        resolve_group(phase.space_group, None), np.array([a.x.value, a.y.value, a.z.value])))


@pytest.mark.parametrize("group, cell, y_of_x, mult", _COUPLED)
@pytest.mark.parametrize("held", [[0], [1], [2], [0, 2]])
def test_a_hold_on_a_coordinate_the_position_couples_holds_the_coupled_direction(
        group, cell, y_of_x, mult, held):
    """Round 6's first follow-up: a hold on x (or y) of a site merged onto a position
    that couples x and y was dropped, so x refined.  The coupled direction is the only
    one that moves x, so every direction moving a held coordinate must be held, and
    none other."""
    ref, site = _onto_coupled(group, cell, y_of_x, held)
    assert _multiplicity(ref.structure.phases[0], "X") == mult
    basis = _directions(ref)
    assert len(basis) == 2
    want = {f"{site}.dof.{k}" for k, v in enumerate(basis)
            if any(v[c] != 0 for c in held)}
    assert _fixed(ref) == want
    rows = {r.path: r for r in ref.parameters()}
    assert all(bool(rows[p].held_because) == (p in want) for p in rows if ".dof." in p)
    (d,) = [d for d in ref._twin_findings if d.code == "SITE_TWINS_MERGED"]
    # the fix rides on x, y and z (WP-2341): the coupled direction reads it off its
    # sources, so nothing is renumbered and the merge names no constraint
    assert "Constraints:" not in d.message


@pytest.mark.parametrize("hold, free, setting", [
    ([], [0], True), ([], [0, 1], True), ([1], [0], False)])
def test_a_setting_reaches_the_coupled_direction_from_its_sources(hold, free, setting):
    """WP-2341's rule for a derived row: the coupled direction is fixed when x or y is
    fixed, set to refine when either is set to refine and neither is fixed."""
    group, cell, y_of_x, _ = _COUPLED[0]
    ref, site = _onto_coupled(group, cell, y_of_x, hold, free=free)
    assert len(_directions(ref)) == 2
    assert ref._working_table().setting(f"{site}.dof.0") is setting
    assert ref._working_table().setting(f"{site}.dof.1") is None        # z


@pytest.mark.parametrize("free, frees_xy", [([0], False), ([0, 1], True)])
def test_a_free_path_frees_the_coupled_direction_only_where_both_coordinates_were_free(
        free, frees_xy):
    group, cell, y_of_x, _ = _COUPLED[0]
    ref, site = _onto_coupled(group, cell, y_of_x, [], plan_free=free)
    assert (f"{site}.dof.0" in ref._free_paths) == frees_xy
    if not frees_xy:
        (d,) = [d for d in ref._twin_findings if d.code == "SITE_TWINS_MERGED"]
        assert f"the free path on {site}.dof.0 was dropped" in d.message
        assert "not free" in d.message


def test_a_tie_on_a_coupled_coordinate_is_dropped_and_says_coupled():
    """A tie needs one direction per path; x alone has none on (x, 2x, z)."""
    group, cell, y_of_x, _ = _COUPLED[0]
    ref, site = _onto_coupled(group, cell, y_of_x, [], tie=(0, 2))     # x follows z
    assert not ref._ties
    (d,) = [d for d in ref._twin_findings if d.code == "SITE_TWINS_MERGED"]
    assert f"the tie on {site}.dof.0 was dropped" in d.message
    assert "coupled with another by the special position" in d.message


def test_a_hold_on_the_coupled_direction_holds_x_and_y_when_the_site_leaves_it():
    """The other direction: on (x, 2x, z) ``dof.0`` moves x and y together.  An edit
    taking the site off the position must hold both, not drop the hold.  The hold
    wrote x and y's settings (WP-2341), so it needs no carrying; the plan's free set
    on that direction does, and covers both."""
    group, cell, _, _ = _COUPLED[0]
    ref = rx.Refinement(Structure(phases=[_phase(group, cell, (0.17, 0.34, 0.0705))]),
                        INSTRUMENT, history=False)
    site = "phases.0.atoms.X"
    assert len(_directions(ref)) == 2
    ref.hold([f"{site}.dof.0"])
    atom = ref.structure.phases[0].atoms[0]
    assert (atom.x.vary, atom.y.vary, atom.z.vary) == (False, False, None)
    ref._free_paths = [f"{site}.dof.0"]                # as a stage that freed it leaves it
    candidate = ref.structure.model_copy(deep=True)
    candidate.phases[0].atoms[0].y.value = 0.31
    ref.edit(structure=candidate)
    assert len(_directions(ref)) == 3
    assert _fixed(ref) == {f"{site}.dof.0", f"{site}.dof.1"}       # x and y, not z
    assert ref._free_paths == [f"{site}.dof.0", f"{site}.dof.1"]
    (d,) = [d for d in ref._twin_findings if d.code == "SITE_DOFS_RENUMBERED"]
    assert "no longer couples x and y" in d.message


def test_a_loaded_history_carries_its_recorded_actions_through_the_merge(
        tmp_path, pbso4, pattern):
    """Round 5/6: ``RefinementTree.load`` carried each node's state and not its action,
    so a ``cherry_pick`` of a stage whose ``turn_on`` names ``dof.2`` (z on the general
    position) asked for a DOF the merged site no longer has, and one naming ``dof.1``
    (y) would have freed z.  O5 stored at y = 0.2501 merges onto the mirror (x, z)."""
    j = _o5(pbso4)
    site = "phases.0.atoms.O5"
    path = tmp_path / "acts.jsonl"
    ref = rx.Refinement(Structure(phases=[pbso4]), INSTRUMENT, history=path)
    ref.run_stage(pattern, Stage("z", ["phases.*.scale", f"{site}.dof.2"], max_iter=2))
    ref.set_vary([f"{site}.dof.1"], True)
    ref.set_vary([f"{site}.dof.1"], False)
    ref.set_values({f"{site}.dof.2": 1e-4})
    ref.hold([f"{site}.dof.2"])
    lines = []
    for line in path.read_text(encoding="utf-8").splitlines():
        doc = json.loads(line)
        if doc.get("node") is not None:
            doc["node"]["state"]["structure"]["phases"][0]["atoms"][j]["y"]["value"] = 0.2501
        lines.append(json.dumps(doc))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    found: list = []
    tree = RefinementTree.load(path, diagnostics=found)
    acts = {tree[n].action.kind + str(i): tree[n].action for i, n in enumerate(tree.order)}
    stage = next(a for a in acts.values() if a.kind == "stage")
    assert stage.turn_on == ["phases.*.scale", f"{site}.dof.1"]       # z, renumbered
    # the hold is the third set_vary node (WP-2341): its turn_off on z, renumbered
    set_vary = [a for a in acts.values() if a.kind == "set_vary"]
    assert [a.turn_on for a in set_vary] == [[], [], []]              # y: fixed on the mirror
    assert [a.turn_off for a in set_vary] == [[], [], [f"{site}.dof.1"]]
    (set_value,) = [a for a in acts.values() if a.kind == "set_value"]
    assert set_value.values == {f"{site}.dof.1": 1e-4}
    assert not [a for a in acts.values() if a.kind == "set_hold"]
    (d,) = [d for d in found if d.code == "SITE_TWINS_MERGED"]
    assert f"the recorded stage's turn_on on {site}.dof.2 now reads {site}.dof.1" in d.message
    assert f"the recorded set_vary's turn_on on {site}.dof.1 was dropped" in d.message


def test_a_recorded_action_follows_a_parent_whose_kept_line_comes_later(
        tmp_path, pbso4, pattern):
    """Two programs wrote one log, so ``n0001`` stands on two lines and the kept one is
    after its child (WP-2407).  The child's action still follows its parent's merge."""
    j = _o5(pbso4)
    site = "phases.0.atoms.O5"
    path = tmp_path / "shared.jsonl"
    ref = rx.Refinement(Structure(phases=[pbso4]), INSTRUMENT, history=path)
    ref.run_stage(pattern, Stage("scale", ["phases.*.scale"], max_iter=2))
    ref.set_values({f"{site}.dof.2": 1e-4})
    docs = [json.loads(row) for row in path.read_text(encoding="utf-8").splitlines()]
    for doc in docs:
        if doc.get("node") is not None:
            doc["node"]["state"]["structure"]["phases"][0]["atoms"][j]["y"]["value"] = 0.2501
    other = json.loads(json.dumps(next(d for d in docs if (d.get("node") or {}).get("id")
                                       == "n0001")))
    other["node"]["label"] = "the other program's"
    path.write_text("".join(json.dumps(d) + "\n" for d in [*docs, other]), encoding="utf-8",
                    newline="\n")
    found: list = []
    tree = RefinementTree.load(path, diagnostics=found)
    assert "HISTORY_CLASHING_STEP_SKIPPED" in [d.code for d in found]
    assert tree["n0001"].label == "the other program's"
    assert tree["n0002"].action.values == {f"{site}.dof.1": 1e-4}      # z, renumbered


def test_a_series_hook_names_dofs_as_the_series_own_structure_numbers_them(pbso4, pattern):
    """Round 5/6: pattern n is built from pattern n-1's fit, so a site that fit left
    within reach of the mirror is merged and renumbered before the ``constrain=`` hook
    runs, and the hook's ``dof.2`` (z, as the declared structure numbers it) raised
    "unknown parameter path"; its ``dof.1`` (y) would have held z.  ``prepare`` stands
    in for the warm start here, moving O5 to y = 0.2501 on the second pattern."""
    from rietx.sequential import SequentialRefinement
    from rietx.strategy.staged import RefinementPlan
    j = _o5(pbso4)
    site = "phases.0.atoms.O5"
    seen: dict[int, tuple] = {}

    def prepare(index, data, structure, instrument):
        if index == 1:
            structure.phases[0].atoms[j].y.value = 0.2501

    def constrain(index, ref):
        ref.hold([f"{site}.dof.1", f"{site}.dof.2"])              # y and z
        inner = ref.fit

        def fit(*args, **kwargs):
            # the warm rung's start: the toy pattern's error-level code sends the
            # ladder on to a cold rung, which once found the hold the warm one lost
            seen.setdefault(index, (_fixed(ref), _y(ref.structure, "O5"), _z_dofs(ref, j),
                                    [d.message for d in ref._twin_findings
                                     if d.code == "SITE_TWINS_MERGED"]))
            return inner(*args, **kwargs)
        ref.fit = fit

    plan = RefinementPlan(stages=[Stage("scale", ["phases.*.scale"], max_iter=2)])
    SequentialRefinement(Structure(phases=[pbso4]), INSTRUMENT).fit(
        [pattern, pattern], plan=plan, prepare=prepare, constrain=constrain)
    assert seen[0][0] == {f"{site}.dof.1", f"{site}.dof.2"}
    holds, y, z, messages = seen[1]
    assert y == 0.25 and z == [1]
    assert holds == {f"{site}.dof.1"}                                 # z held, y fixed
    (message,) = messages
    assert "Constraints:" not in message          # the fix rides on y and z (WP-2341)


def _merging_series(pbso4, constrain, **kwargs):
    """Three patterns whose O5 z is prepared 0.004 further along each time, the second
    landing O5 on the y = 1/4 mirror, where z is ``dof.1`` and not ``dof.2``.  Returns
    the series, each pattern's prepared and first-attempt fitted z, and its entries."""
    from rietx.sequential import SequentialRefinement
    from rietx.strategy.staged import RefinementPlan
    j = _o5(pbso4)
    y0, z0 = pbso4.atoms[j].y.value, pbso4.atoms[j].z.value
    on_mirror = _moved(pbso4, "O5", y=0.25 - y0)
    patterns = [_pattern(Structure(phases=[p])) for p in (pbso4, on_mirror, pbso4)]
    given = [z0 + 0.004 * i for i in range(3)]
    ended: dict[int, float] = {}

    def prepare(index, data, structure, instrument):
        atom = structure.phases[0].atoms[j]
        atom.y.value = 0.2501 if index == 1 else y0
        atom.z.value = given[index]

    def hook(index, ref):
        constrain(index, ref)
        inner = ref.fit

        def fit(*args, **kwargs):
            result = inner(*args, **kwargs)
            ended.setdefault(index, ref.structure.phases[0].atoms[j].z.value)
            return result
        ref.fit = fit

    kwargs.setdefault("plan", RefinementPlan(stages=[
        Stage("scale", ["phases.*.scale"]), Stage("xyz", ["phases.0.atoms.O5.dof.*"])]))
    chain = SequentialRefinement(Structure(phases=[pbso4]), INSTRUMENT)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        series = chain.fit(patterns, prepare=prepare, constrain=hook, **kwargs)
    assert [e.rungs_tried for e in series.entries] == [["cold"], ["warm"], ["warm"]]
    assert "SITE_TWINS_MERGED" in [d.code for d in series.entries[1].diagnostics]
    return chain, given, ended, series


@pytest.mark.parametrize("route", ["hold", "declare"])
def test_a_series_hold_survives_a_merge_at_a_pattern_boundary(pbso4, route):
    """The put-back of the warm coordinates replaced the ``Parameter`` objects the hold
    was written on (WP-2341 moved a hold onto them), so on the merged pattern the held
    z refined from 0.8126 to 0.8086 and nothing said so.  A held coordinate is the
    number it was given, bit for bit, in every pattern."""
    path = "phases.0.atoms.O5.dof.2"                       # z, as declared

    def hold(index, ref):
        if route == "hold":
            ref.hold([path])

    kwargs = {"declare": rx.Declaration(held=[path])} if route == "declare" else {}
    chain, given, ended, series = _merging_series(pbso4, hold, **kwargs)
    assert [ended[i] for i in range(3)] == given
    blocked = [d.where for d in series.entries[1].diagnostics if d.code == "HOLD_BLOCKED_PLAN"]
    assert blocked == [["phases.0.atoms.O5.dof.1"]]        # z, as the mirror numbers it
    assert series.entries[1].held_values["phases.0.atoms.O5.z"] == given[1]


def test_a_hold_a_hook_makes_on_one_merged_pattern_stays_on_that_pattern(pbso4):
    """The hook was lent the series' own ``Parameter`` objects, so its fix was written
    into the declared structure and every later pattern inherited it."""
    def hold(index, ref):
        if index == 1:
            ref.hold(["phases.0.atoms.O5.dof.2"])

    chain, given, ended, series = _merging_series(pbso4, hold)
    assert ended[1] == given[1]
    assert abs(ended[0] - given[0]) > 1e-6 and abs(ended[2] - given[2]) > 1e-3
    assert chain.structure == Structure(phases=[pbso4])


def test_a_coordinate_a_hook_sets_to_refine_refines_on_the_merged_pattern(pbso4):
    """The same loss with the other setting: a series fitted from its flags left the
    merged pattern's z where it started, though the hook had set it to refine."""
    def free(index, ref):
        ref.set_vary(["phases.0.scale", "phases.0.atoms.O5.dof.2"], True)
        ref.set_vary("instrument.background.*", False)

    _, given, ended, series = _merging_series(pbso4, free, plan=None)
    assert abs(ended[1] - given[1]) > 1e-3
    row = {p.path: p for p in series.entries[1].parameters}["phases.0.atoms.O5.z"]
    assert row.stderr is not None


def _hooked(declared: Phase, warm: Phase, hook):
    """``hook`` run on a refinement of ``warm`` in ``declared``'s numbering."""
    from rietx.sequential import _constrain_in_declared_numbering
    own = Structure(phases=[declared])
    stated = own.model_copy(deep=True)
    ref = rx.Refinement(Structure(phases=[warm]), INSTRUMENT)
    _constrain_in_declared_numbering(ref, own, lambda index, ref: hook(ref), 1)
    assert own == stated                                # the series' model is not the hook's
    return ref


def test_a_hook_keeps_what_prepare_fixed_and_can_release_it(pbso4):
    """The lent site carries this pattern's settings: a coordinate ``prepare`` fixed is
    fixed for the hook too, stays fixed if the hook leaves it, and can be released."""
    j = _o5(pbso4)
    warm = _moved(pbso4, "O5", y=0.2501 - pbso4.atoms[j].y.value)
    warm.atoms[j].z.vary = False
    path = "phases.0.atoms.O5.dof.2"
    seen: list = []
    kept = _hooked(pbso4, warm, lambda ref: seen.append(path in _fixed(ref)))
    assert seen == [True] and _fixed(kept) == {"phases.0.atoms.O5.dof.1"}
    released = _hooked(pbso4, warm, lambda ref: ref.unhold([path]))
    assert _fixed(released) == set()


def test_a_hooks_tensor_hold_survives_the_merge(pbso4):
    """An ADP pattern's hold is written on the U^ij it moves, which the put-back
    replaced as it did the coordinates.  On the mirror U13 is ``adp.3``; on the
    general position it is ``adp.4``."""
    from rietx.schemas.structure import AnisoU
    j = _o5(pbso4)
    phase = pbso4.model_copy(deep=True)
    phase.atoms[j].aniso = AnisoU(**{u: Parameter(value=v) for u, v in (
        ("u11", 0.02), ("u22", 0.02), ("u33", 0.02), ("u13", 0.001))})
    warm = _moved(phase, "O5", y=0.2501 - phase.atoms[j].y.value)
    ref = _hooked(phase, warm, lambda ref: ref.hold(["phases.0.atoms.O5.adp.4"]))
    aniso = ref.structure.phases[0].atoms[j].aniso
    assert aniso.u13.vary is False and aniso.u11.vary is None
    assert _fixed(ref) == {"phases.0.atoms.O5.adp.3"}


def test_a_setting_the_merged_position_cannot_take_is_cleared_and_said(pbso4):
    """O5 warm on the inversion centre has no free coordinate, so ``vary=True`` from the
    hook would make the parameter table refuse the pattern."""
    j = _o5(pbso4)
    atom = pbso4.atoms[j]
    warm = _moved(pbso4, "O5", x=1e-4 - atom.x.value, y=-atom.y.value, z=-atom.z.value)
    ref = _hooked(pbso4, warm, lambda ref: ref.set_vary(["phases.0.atoms.O5.dof.*"], True))
    now = ref.structure.phases[0].atoms[j]
    assert [now.x.vary, now.y.vary, now.z.vary] == [False] * 3
    assert any("vary=False" in d.message for d in ref._twin_findings)
    ref.parameters()


def _o5_warm(pbso4, y=0.2501) -> tuple[int, Phase]:
    """O5 warm at ``y``, on the mirror's edge, its x and z off the declared ones too."""
    j = _o5(pbso4)
    return j, _moved(pbso4, "O5", x=0.003, y=y - pbso4.atoms[j].y.value, z=0.01)


def _by_edit(j: int, **values):
    """A hook writing O5's coordinates or U^ij through ``Refinement.edit``."""
    def hook(ref):
        structure = ref.structure.model_copy(deep=True)
        atom = structure.phases[0].atoms[j]
        for name, v in values.items():
            getattr(atom if name in "xyz" else atom.aniso, name).value = v
        ref.edit(structure=structure)
    return hook


def _xyz(ref, j: int) -> list[float]:
    atom = ref.structure.phases[0].atoms[j]
    return [atom.x.value, atom.y.value, atom.z.value]


def _said(ref) -> str:
    (d,) = [d for d in ref._twin_findings if d.code == "SITE_TWINS_MERGED"]
    return d.message


@pytest.mark.parametrize("route", ["set_values", "edit", "assign"])
def test_a_value_a_hook_writes_on_a_renumbered_site_wins_over_the_warm_one(pbso4, route):
    """A value set for one pattern on purpose wins, as it does everywhere else in a
    series.  It was dropped by ``set_values``, while ``edit`` kept it and took x back to
    the declared structure's.  The coordinates the hook left alone stay warm."""
    j, warm = _o5_warm(pbso4)
    z = 0.83

    def step(ref):                                       # from where the site stands
        ref.set_values({"phases.0.atoms.O5.dof.2": z - _xyz(ref, j)[2]})

    def assign(ref):
        ref.structure.phases[0].atoms[j].z.value = z

    ref = _hooked(pbso4, warm, {"set_values": step, "edit": _by_edit(j, z=z),
                                "assign": assign}[route])
    assert _xyz(ref, j) == [warm.atoms[j].x.value, 0.25, pytest.approx(z, abs=1e-15)]
    assert "was not kept" not in _said(ref)
    ref.parameters()


def test_a_dof_a_hook_writes_is_a_step_from_the_warm_coordinate(pbso4):
    """``dof.k`` is a step from the coordinate the refinement holds, in every
    ``set_values``; a merged pattern reads it as a clean one does, not as a step from the
    declared site."""
    j, warm = _o5_warm(pbso4)
    seen: list = []

    def hook(ref):
        seen.append(_xyz(ref, j))
        ref.set_values({"phases.0.atoms.O5.dof.2": 0.02})
        ref.set_values({"phases.0.atoms.O5.dof.0": -0.001})

    ref = _hooked(pbso4, warm, hook)
    x, _, z = (getattr(warm.atoms[j], c).value for c in "xyz")
    assert seen == [[x, pbso4.atoms[j].y.value, z]]      # y as declared, so dof.2 is z
    assert _xyz(ref, j) == pytest.approx([x - 0.001, 0.25, z + 0.02], abs=1e-12)


@pytest.mark.parametrize("route", ["set_values", "edit"])
def test_a_value_the_merged_position_cannot_hold_is_dropped_and_named(pbso4, route):
    """y is the mirror's; the z written beside it is kept."""
    j, warm = _o5_warm(pbso4)
    path = "phases.0.atoms.O5.dof."

    def step(ref):
        x, y, z = _xyz(ref, j)
        ref.set_values({f"{path}1": 0.1 - y, f"{path}2": 0.83 - z})

    ref = _hooked(pbso4, warm, step if route == "set_values" else _by_edit(j, y=0.1, z=0.83))
    assert _xyz(ref, j) == [warm.atoms[j].x.value, 0.25, pytest.approx(0.83, abs=1e-15)]
    assert "the constrain hook's y = 0.1 was not kept" in _said(ref)
    ref.parameters()


@pytest.mark.parametrize("route", ["set_values", "edit"])
def test_a_tensor_value_a_hook_writes_on_a_renumbered_site_wins(pbso4, route):
    """U13 is ``adp.4`` on the general position and ``adp.3`` on the mirror, which allows
    no U12 (``adp.3`` on the general position)."""
    from rietx.schemas.structure import AnisoU
    j = _o5(pbso4)
    phase = pbso4.model_copy(deep=True)
    phase.atoms[j].aniso = AnisoU(**{u: Parameter(value=v) for u, v in (
        ("u11", 0.02), ("u22", 0.02), ("u33", 0.02), ("u13", 0.001))})
    _, warm = _o5_warm(phase)
    warm.atoms[j].aniso.u11.value = 0.03
    path = "phases.0.atoms.O5.adp."

    def write(ref):
        ref.set_values({f"{path}4": 0.002, f"{path}3": 0.001})

    ref = _hooked(phase, warm, write if route == "set_values"
                  else _by_edit(j, u13=0.002, u12=0.001))
    assert ref.structure.phases[0].atoms[j].aniso.values() == pytest.approx(
        [0.03, 0.02, 0.02, 0.0, 0.002, 0.0], abs=1e-15)
    assert "the constrain hook's u12 = 0.001 was not kept" in _said(ref)
    ref.parameters()


def test_a_written_coordinate_takes_the_one_its_position_couples_to_it():
    """On (x, 2x, z) y is not free, so it follows the x the hook wrote.  Of an x and a y
    the position cannot hold together the x is kept."""
    cell = (5.0, 5.0, 8.0, 90, 90, 120)
    declared = _phase("P 6/m m m", cell, (0.10, 0.31, 0.2))
    warm = _phase("P 6/m m m", cell, (0.12, 0.2402, 0.21))
    ref = _hooked(declared, warm, _by_edit(0, x=0.13))
    x, y, z = _xyz(ref, 0)
    assert (x, z) == (0.13, 0.21) and y == pytest.approx(0.26, abs=1e-12)
    ref = _hooked(declared, warm, _by_edit(0, x=0.13, y=0.30))
    assert _xyz(ref, 0) == pytest.approx([0.13, 0.26, 0.21], abs=1e-12)
    assert "the constrain hook's y = 0.3 was not kept" in _said(ref)
    ref.parameters()


def test_a_value_a_hook_writes_on_a_site_that_left_its_position_wins(pbso4):
    """The other way round: declared on the mirror, warm off it.  The hook is lent the
    declared y, and the general position holds any value it writes."""
    j, warm = _o5_warm(pbso4, y=0.10)
    declared = _moved(pbso4, "O5", y=0.25 - pbso4.atoms[j].y.value)
    x, y, z = (getattr(warm.atoms[j], c).value for c in "xyz")
    ref = _hooked(declared, warm,
                  lambda ref: ref.set_values({"phases.0.atoms.O5.dof.1": 0.02}))
    assert _xyz(ref, j) == pytest.approx([x, y, z + 0.02], abs=1e-12)
    assert _xyz(_hooked(declared, warm, _by_edit(j, y=0.12)), j) == [x, 0.12, z]


@pytest.mark.parametrize("hook", [
    lambda ref, j: None,
    lambda ref, j: ref.set_values({"phases.0.atoms.O5.dof.2": 0.0}),
    lambda ref, j: ref.set_values({"phases.0.scale": ref.structure.phases[0].scale.value}),
    lambda ref, j: _by_edit(j)(ref)],
    ids=["nothing", "zero step", "another parameter", "same model"])
def test_a_hook_that_writes_the_value_already_there_changes_nothing(pbso4, hook):
    """Bit for bit.  Every ``set_values`` rewrites the tensor off its patterns, which
    rounds it, and rounding is not a value the hook wrote."""
    from rietx.schemas.structure import AnisoU
    j, warm = _o5_warm(pbso4)
    warm.atoms[j].aniso = AnisoU(**{u: Parameter(value=v) for u, v in (
        ("u11", 0.0213), ("u22", 0.0197), ("u33", 0.0171), ("u13", 0.0013))})
    built = rx.Refinement(Structure(phases=[warm]), INSTRUMENT)
    ref = _hooked(pbso4, warm, lambda ref: hook(ref, j))
    assert ref.structure == built.structure
    assert "was not kept" not in _said(ref)


def test_a_tie_is_not_a_value_and_a_value_beside_it_is_kept(pbso4):
    """A tie moves its coordinate by itself, on the warm site as on the lent one; x is
    the hook's own."""
    j, warm = _o5_warm(pbso4)

    def hook(ref):
        ref.set_values({"phases.0.atoms.O5.dof.0": 0.004})
        ref.add_variable("dz", 0.02)
        ref.tie("phases.0.atoms.O5.dof.2", "vars.dz")

    ref = _hooked(pbso4, warm, hook)
    atom = warm.atoms[j]
    assert _xyz(ref, j) == pytest.approx([atom.x.value + 0.004, 0.25, atom.z.value], abs=1e-12)
    assert "was not kept" not in _said(ref)


def test_a_series_keeps_the_value_a_hook_writes_on_a_merged_pattern(pbso4):
    """End to end: the merged pattern's fit starts, and with z held ends, at the hook's."""
    j = _o5(pbso4)
    path = "phases.0.atoms.O5.dof.2"

    def hook(index, ref):
        if index == 1:
            ref.set_values({path: 0.82 - _xyz(ref, j)[2]})
            ref.hold([path])

    chain, given, ended, series = _merging_series(pbso4, hook)
    assert ended[1] == pytest.approx(0.82, abs=1e-15)
    assert series.entries[1].held_values["phases.0.atoms.O5.z"] == ended[1]
    assert chain.structure == Structure(phases=[pbso4])


def test_a_tie_through_a_scaled_dof_rescales_its_target_and_its_constant():
    """Round 6's last follow-up.  With old direction = s × new, a value θ is s·θ on the
    new DOF, so θₜ = c·θ₁ + k becomes θₜ' = (sₜ·c/s₁)·θ₁' + sₜ·k; the carry divided by
    s₁ alone.  No s differs from 1 today (the next test), so this is the arithmetic for
    the day the normalisation changes."""
    from rietx.crystallography.twins import carry_constraints
    from rietx.schemas.params import TieSpec
    moves = {"a.dof.0": ("a.dof.0", 2.0), "a.dof.1": ("a.dof.1", 0.5)}    # (new, s)
    tie = TieSpec(terms=[("a.dof.1", 3.0)], const=0.1, user=True)
    _, ties, _, _ = carry_constraints(moves, ties={"a.dof.0": tie})
    assert ties["a.dof.0"].terms == [("a.dof.1", pytest.approx(12.0))]
    assert ties["a.dof.0"].const == pytest.approx(0.2)
    # and the identity: θ₀' = 2θ₀ and θ₁' = θ₁/2 satisfy it wherever the old tie held
    t1 = 0.7
    assert 2 * (3.0 * t1 + 0.1) == pytest.approx(12.0 * (0.5 * t1) + 0.2)


def test_parallel_basis_vectors_are_equal_so_every_dof_scale_is_one():
    """Pins the assumption the tie carry used to rest on: ``_nullspace_int`` scales each
    basis vector to coprime integers with its first nonzero entry positive, so two
    parallel ones are equal.  Swept over every site a set of positions reaches in all
    230 groups (each group's ITA standard setting); fails if the normalisation changes."""
    import gemmi

    from rietx.crystallography.twins import _dof_moves
    from rietx.crystallography.wyckoff import coordinate_basis, stabilizer_rotations
    a, b, c = 0.1137, 0.2291, 0.3713
    points = [(a, b, c), (a, a, c), (a, 2 * a, c), (2 * a, a, c), (a, -a, c), (a, a, a),
              (0, b, c), (0.25, b, c), (a, b, 0), (a, b, 0.25), (a, 0, c), (0, 0, c),
              (1 / 3, 2 / 3, c), (a, 0, 0), (0, b, b), (0.5, b, b), (a, 0.25, 0.125)]
    scales = set()
    for number in range(1, 231):
        sg = gemmi.find_spacegroup_by_number(number)
        bases = {tuple(map(tuple, coordinate_basis(stabilizer_rotations(sg, np.array(p)))))
                 for p in points}
        for b1 in bases:
            for b2 in bases:
                if b1 != b2:
                    scales.update(m.scale for m in _dof_moves(
                        np.array(b1).reshape(-1, 3), np.array(b2).reshape(-1, 3),
                        "s").values() if m.path is not None)
    assert scales == {1.0}


def test_a_hook_tie_on_a_renumbered_sites_dof_is_reanchored_not_added_twice(pbso4,
                                                                             monkeypatch):
    """Round 1 of #1223.  ``displaced`` is the carry's, read in the declared numbering;
    the hook's tie is in the built one, and the two differ wherever a warm start
    renumbers the site.  Declared on the y = 1/4 mirror, O5's z is ``dof.1``; a warm
    start off the mirror builds it as ``dof.2``, which the declared list never held,
    so the re-anchor missed the tie and the warmed variable added the fitted
    displacement to a coordinate that already held it, once per pattern.  The second
    pattern must start z where the first fit left it."""
    from rietx import sequential
    from rietx.sequential import SequentialRefinement
    from rietx.strategy.staged import RefinementPlan
    j = _o5(pbso4)
    site = "phases.0.atoms.O5"
    data = _pattern(Structure(phases=[pbso4]))
    y0 = pbso4.atoms[j].y.value
    start, _ = _merge(Structure(phases=[_moved(pbso4, "O5", y=0.25 - y0, z=0.01)]))
    started: dict[int, float] = {}

    def prepare(index, data, structure, instrument):
        if index == 1:
            structure.phases[0].atoms[j].y.value = 0.30        # off the mirror

    def constrain(index, ref):
        ref.add_variable("dz", 0.0, min=-0.05, max=0.05)
        # z, as the declared structure numbers it (x, z on the mirror)
        ref.tie(f"{site}.dof.1", "vars.dz")
        inner = ref.fit

        def fit(*args, **kwargs):
            started[index] = ref.structure.phases[0].atoms[j].z.value
            return inner(*args, **kwargs)
        ref.fit = fit

    # The toy pattern fits to Rwp 0.999 under this plan, no better than the
    # background alone, so the chain steps over pattern 0 and starts pattern 1
    # cold (WP-2005).  What is pinned here is the re-anchor through a warm
    # start, which the quarantine is orthogonal to, so the chain reads only
    # divergence as a rejection in this test.
    monkeypatch.setattr(sequential, "_passed_over",
                        lambda fit: fit.status == "diverged")
    # At Rwp 0.999 χ²_red is 4.1e4, so dz's esd reads 13 against the 0.022
    # the old stop moves it, and the shift test stops at its first iteration
    # with z unmoved.  The re-anchor needs a fit that moves z, so this
    # fixture keeps the old stop (WP-2317 R6)
    plan = RefinementPlan(stages=[Stage("dz", ["vars.*"], max_iter=8)],
                          shift_over_esd_tol=None)
    series = SequentialRefinement(start, INSTRUMENT).fit(
        [data, data], plan=plan, prepare=prepare, constrain=constrain)
    assert series[1].seeded_from == 0
    fitted = {p.path: p.value for p in series[0].parameters}[f"{site}.z"]
    assert abs(fitted - start.phases[0].atoms[j].z.value) > 1e-3      # the fit moved it
    assert started[1] == pytest.approx(fitted, abs=1e-9)


# ------------------------------------------------ #1264: an atom's number is not its identity


def _series_with_o3_dropped(pbso4, drop_at: tuple[int, ...]):
    """A two-pattern series whose ``prepare`` removes O3 (ahead of O4 and O5) on the
    patterns ``drop_at`` names, and whose hook ties O5's z (``dof.2`` on the general
    position) to ``vars.dz``, finding O5 by label as a hook beside such a ``prepare``
    must.  Returns each pattern's starting coordinates by label, and the first
    pattern's fitted ones."""
    from rietx.sequential import SequentialRefinement
    from rietx.strategy.staged import RefinementPlan
    data = _pattern(Structure(phases=[_moved(pbso4, "O5", z=0.01)]))
    started: dict[int, dict[str, tuple[float, float, float]]] = {}

    def prepare(index, data, structure, instrument):
        if index in drop_at:
            phase = structure.phases[0]
            phase.atoms = [a for a in phase.atoms if a.label != "O3"]

    def constrain(index, ref):
        ref.add_variable("dz", 0.0, min=-0.05, max=0.05)
        ref.tie("phases.0.atoms.O5.dof.2", "vars.dz")
        inner = ref.fit

        def fit(*args, **kwargs):
            # the warm rung's start; a later rung of the ladder starts cold
            started.setdefault(index, {a.label: (a.x.value, a.y.value, a.z.value)
                                       for a in ref.structure.phases[0].atoms})
            return inner(*args, **kwargs)
        ref.fit = fit

    plan = RefinementPlan(stages=[Stage("dz", ["vars.*", "phases.*.scale"], max_iter=20)])
    chain = SequentialRefinement(Structure(phases=[pbso4]), INSTRUMENT)
    chain.fit([data, data], plan=plan, prepare=prepare, constrain=constrain)
    fitted = {a.label: (a.x.value, a.y.value, a.z.value)
              for a in chain.fitted_structures[0].phases[0].atoms}
    return started, fitted


def test_a_hook_tie_on_an_atom_a_prepare_renumbered_is_reanchored_not_added_twice(pbso4):
    """#1264, the issue's case on PbSO4.  ``prepare`` removes O3 from the second pattern
    only, so O5 is atom 4 as declared and atom 3 as built, with no DOF renumbered.
    A path then counted its atom, so ``_displaced_as_built`` passed O5's row through by
    index, the re-anchor missed the hook's tie on it, and the warmed variable added the
    fitted displacement a second time."""
    started, fitted = _series_with_o3_dropped(pbso4, drop_at=(1,))
    assert abs(fitted["O5"][2] - pbso4.atoms[4].z.value) > 1e-3       # the fit moved it
    assert started[1]["O5"][2] == pytest.approx(fitted["O5"][2], abs=1e-9)


def test_the_carry_reads_each_atom_by_label_when_prepare_renumbers_every_pattern(pbso4):
    """#1264's sibling one bridge earlier.  With O3 removed from every pattern, the
    carry's source (the first pattern as built) numbers O4 as 2 and O5 as 3, while the
    declared structure it writes into numbers them 3 and 4; read by index, O4 took O5's
    general position, off the mirror it sits on.  Each atom starts the second pattern
    where the first left it."""
    started, fitted = _series_with_o3_dropped(pbso4, drop_at=(0, 1))
    assert "O3" not in started[1]
    for label in ("Pb1", "S2", "O4", "O5"):
        assert started[1][label] == pytest.approx(fitted[label], abs=1e-9), label
    assert started[1]["O4"][1] == 0.25


def test_an_edit_that_removes_an_atom_moves_each_constraint_onto_its_own_atom(pbso4):
    """#1264's sibling in ``Refinement.edit``, the GUI's remove-atom route.  Removing O3
    shifts O4 and O5 down one number with no DOF renumbered; a hold on O4's Biso held
    O5's, a tie on O5 named nothing and was dropped, and O5's free DOFs pointed at
    nothing.  Each follows its atom, and a constraint on O3 itself is dropped and said."""
    ref = rx.Refinement(Structure(phases=[pbso4]), INSTRUMENT, history=False)
    ref.hold(["phases.0.atoms.O4.biso", "phases.0.atoms.O3.biso"])       # O4, O3
    ref.tie("phases.0.atoms.O5.biso", "phases.0.atoms.S2.biso")          # O5 <- S2
    ref.tie("phases.0.atoms.Pb1.biso", "phases.0.atoms.O3.biso")          # Pb1 <- O3
    ref.set_vary(["phases.0.atoms.O5.dof.*"], True)
    candidate = ref.structure.model_copy(deep=True)
    candidate.phases[0].atoms = [a for a in candidate.phases[0].atoms if a.label != "O3"]
    with pytest.warns(UserWarning, match="no longer has") as caught:
        ref.edit(structure=candidate)
    assert _fixed(ref) == {"phases.0.atoms.O4.biso"}
    assert list(ref._ties) == ["phases.0.atoms.O5.biso"]
    assert ref._ties["phases.0.atoms.O5.biso"].sources == ["phases.0.atoms.S2.biso"]
    refined = set(ref._working_table().paths_with_setting(True))
    assert refined >= {f"phases.0.atoms.O5.dof.{k}" for k in range(3)}
    (message,) = [str(w.message) for w in caught if "no longer has" in str(w.message)]
    # O3's fix rode on O3 (WP-2341) and left with it, so only the tie is named
    assert "the hold on" not in message
    assert "the tie phases.0.atoms.Pb1.biso" in message


@pytest.mark.parametrize(("old", "new", "expected"), [
    (["A", "B", "C"], ["A", "B", "C"], {}),
    (["A", "B", "C"], ["C", "A", "B"], {}),                            # reordered
    (["A", "B", "C"], ["A", "B", "C", "D"], {}),                       # appended
    (["A", "B", "C"], ["D", "A", "B", "C"], {}),                       # put in front
    (["A", "B", "C"], ["A", "C"], {"B": None}),                        # removed
    (["A", "B", "C"], ["A", "B2", "C"], {"B": "B2"}),                  # renamed in place
    (["A", "B", "C"], ["A", "C2"], {"B": None, "C": None}),            # removed and renamed:
                                                                       # which one went?
])
def test_atom_moves_names_every_atom_whose_path_changes(old, new, expected):
    """``twins.atom_moves``: an atom's path is its label, so only a rename or a removal
    changes one (WP-2140)."""
    from rietx.crystallography.twins import CoordinateSnapshot, atom_moves, renumber_path

    def snap(labels):
        return CoordinateSnapshot((("P 1", None, tuple(labels), np.zeros((len(labels), 3))),))

    moves = atom_moves(snap(old), snap(new))
    assert moves == {f"phases.0.atoms.{a}": b and f"phases.0.atoms.{b}"
                     for a, b in expected.items()}
    for label in old:
        now = expected.get(label, label)
        assert renumber_path(f"phases.0.atoms.{label}.biso", moves) == (
            None if now is None else f"phases.0.atoms.{now}.biso")
    assert renumber_path("phases.0.atoms.*.biso", moves) == "phases.0.atoms.*.biso"
    # a label another begins with is not that atom
    assert renumber_path("phases.0.atoms.B1.biso", moves) == "phases.0.atoms.B1.biso"


@pytest.mark.parametrize(("old", "new", "expected"), [
    (["A", "B", "C"], ["A", "B", "C"], {}),
    (["A", "B", "C"], ["A", "C"], {"items.1": None,
                                   "items.2": "items.1"}),
    (["A", "B", "C"], ["C", "A", "B"], {"items.0": "items.1",
                                        "items.1": "items.2",
                                        "items.2": "items.0"}),
    (["A", "B", "C"], ["A", "B2", "C"], {}),                           # renamed in place
    (["A", "B", "C"], ["A", "B", "C", "D"], {}),                       # appended
    (["O", "O", "S"], ["O", "O"], {"items.2": None}),          # repeated labels; S went
    (["O", "O"], ["O", "O", "O"], {}),                         # a double added
    (["O", "O", "S"], ["O", "X", "S"], {}),                    # one of two changed in place
    (["O", "O", "S"], ["O", "O", "S", "O"], {}),                       # a repeat appended
    (["O", "S", "O"], ["O", "O"], {"items.1": None,            # one place only
                                   "items.2": "items.1"}),
    (["O", "O"], ["O"], {"items.1": None}),                    # which O went?
    (["X", "A", "X"], ["A", "X", "X"], {"items.0": "items.1",
                                        "items.1": "items.0"}),
    (["O", "O", "S"], ["O", "S"], {"items.1": None,            # which O went?
                                   "items.2": "items.1"}),
    (["A", "B", "C"], ["A", "C2"], {"items.1": None,          # removed and renamed:
                                    "items.2": None}),
                                                                       # which one went?
])
def test_item_moves_names_every_item_whose_number_changes(old, new, expected):
    """``twins.item_moves``, for the lists whose items go by their place: a key held
    equally often by both pairs in order, an item changed in place pairs by position, and
    an item it cannot place is gone (the generality review's two cases are the last two)."""
    from rietx.crystallography.twins import item_moves

    assert item_moves(old, new, lambda j: f"items.{j}") == expected


@pytest.mark.parametrize("old, new, doubted", [
    ("OO", "O", {0: "alike", 1: "alike"}), ("OOS", "OS", {0: "alike", 1: "alike"}),
    ("OOS", "OSX", {0: "alike", 1: "alike"}),       # one O went, X came
    ("ABC", "AC2", {1: "replaced"}), ("ABC", "AX", {1: "replaced", 2: "replaced"}),
    ("OOS", "OOSO", {}), ("OOS", "OXS", {}), ("ABC", "AC", {}), ("OO", "", {}),
])
def test_item_moves_says_which_items_it_cannot_place(old, new, doubted):
    """What a tie or a restraint on refuses the edit: one of several alike that the edit
    left fewer of, and one gone from a list that also gained another."""
    from rietx.crystallography.twins import ALIKE, REPLACED, item_moves

    unsure: dict = {}
    item_moves(old, new, str, unsure=unsure)
    assert unsure == {str(j): {"alike": ALIKE, "replaced": REPLACED}[why]
                      for j, why in doubted.items()}


# ------------------------------------------------ WP-1991: ADP DOFs renumber with the site
#
# ``phases.i.atoms.j.adp.k`` is the k-th U^ij pattern ``wyckoff.adp_basis`` allows,
# so a site that changes its symmetry renumbers its ADP DOFs as it renumbers its
# coordinates.  International Tables vol. A: on Pnma's 4c mirror (y = ¼) U12 and U23
# are zero, so the six patterns U11 … U23 of 8d become U11, U22, U33, U13 there.


def _with_tensor(phase: Phase, label: str) -> Phase:
    doc = phase.model_dump()
    for atom in doc["atoms"]:
        if atom["label"] == label:
            atom["biso"]["vary"] = False
            atom["aniso"] = {n: {"value": v, "vary": True} for n, v in zip(
                ("u11", "u22", "u33", "u12", "u13", "u23"),
                (0.010, 0.012, 0.011, 3e-4, 1e-3, 2e-4), strict=True)}
    return Phase.model_validate(doc)


def _tied_to(ref, path: str) -> list[str]:
    """The DOFs the U^ij component ``path`` is written in, in the table as built now."""
    table = ref._working_table()
    (entry,) = [e for e in table.entries if e.path == path]
    return [p for p, _ in entry.tie.terms] if entry.tie is not None else []


def test_a_hold_and_a_tie_on_an_adp_pattern_follow_it_onto_the_mirror(pbso4):
    """The WP's probe.  Held U12 and U13 on 8d: on the mirror U12 is zero, so its hold
    is dropped and said, and U13's hold follows U13 to ``adp.3``.  Before, the hold on
    ``adp.3`` stayed put and held U13 while U13's own hold named a DOF that no longer
    exists; a tie from U11 to U13 was dropped as "no longer exists"."""
    phase = _with_tensor(pbso4, "O5")
    j = _o5(phase)
    site = "phases.0.atoms.O5"
    ref = rx.Refinement(Structure(phases=[phase]), INSTRUMENT, history=False)
    assert _tied_to(ref, f"{site}.u12") == [f"{site}.adp.3"]
    assert _tied_to(ref, f"{site}.u13") == [f"{site}.adp.4"]
    ref.hold([f"{site}.adp.3", f"{site}.adp.4"])             # U12 and U13 on 8d
    ref.tie(f"{site}.adp.0", f"{site}.adp.4")                # U11 follows U13
    ref.set_values({f"{site}.dof.1": 0.2501 - phase.atoms[j].y.value})
    assert _y(ref.structure, "O5") == 0.25
    (u13,) = _tied_to(ref, f"{site}.u13")
    assert _tied_to(ref, f"{site}.u12") == []                # zero on the mirror
    assert _fixed(ref) == {u13}
    assert [s for s, _ in ref._ties[f"{site}.adp.0"].terms] == [u13]
    rows = {r.path: r for r in ref.parameters()}
    assert [p for p in rows if ".adp." in p
            and "refine setting" in (rows[p].held_because or "")] == [u13]
    # the fix rides on U12 and U13 (WP-2341): nothing to renumber, nothing named
    (d,) = [d for d in ref._twin_findings if d.code == "SITE_TWINS_MERGED"]
    assert "the hold on" not in d.message
    atom = ref.structure.phases[0].atoms[j]
    assert (atom.aniso.u12.vary, atom.aniso.u13.vary) == (False, False)


def test_a_hold_on_u22_holds_the_adp_pattern_a_position_couples_it_into():
    """On P 6₃/mmc 12k (x, 2x, z) the site symmetry ties U22 = 2·U12 and U23 = 2·U13
    (ITA vol. A; Peterse & Palm, 1966), so no pattern moves U22 alone.  A hold on
    8d's U22 then holds every pattern on 12k that moves U22, and the message names the
    components in U^ij rather than in x, y, z."""
    group, cell, y_of_x, mult = _COUPLED[0]
    x, z = 0.17, 0.0705
    phase = _with_tensor(_phase(group, cell, (x, 0.29, z)), "X")
    ref = rx.Refinement(Structure(phases=[phase]), INSTRUMENT, history=False)
    site = "phases.0.atoms.X"
    assert _tied_to(ref, f"{site}.u22") == [f"{site}.adp.1"]
    ref.hold([f"{site}.adp.1"])                              # U22 on the general position
    ref.set_values({f"{site}.dof.1": (y_of_x(x) % 1.0) + 2e-4 - 0.29})
    assert _multiplicity(ref.structure.phases[0], "X") == mult
    want = set(_tied_to(ref, f"{site}.u22"))
    assert want and _fixed(ref) == want


def test_a_free_path_on_u22_names_the_pattern_a_position_couples_it_into_in_uij():
    """The same 12k merge with U22 and U12 in the plan's free set (as a stage that
    freed them leaves it): the free path on U22 covers the coupled pattern, and the
    message names the components in U^ij rather than in x, y, z."""
    group, cell, y_of_x, mult = _COUPLED[0]
    x, z = 0.17, 0.0705
    phase = _with_tensor(_phase(group, cell, (x, 0.29, z)), "X")
    ref = rx.Refinement(Structure(phases=[phase]), INSTRUMENT, history=False)
    site = "phases.0.atoms.X"
    assert _tied_to(ref, f"{site}.u12") == [f"{site}.adp.3"]
    ref._free_paths = [f"{site}.adp.1", f"{site}.adp.3"]
    ref.set_values({f"{site}.dof.1": (y_of_x(x) % 1.0) + 2e-4 - 0.29})
    assert _multiplicity(ref.structure.phases[0], "X") == mult
    (d,) = [d for d in ref._twin_findings if d.code == "SITE_TWINS_MERGED"]
    assert "in U11, U22, U33, U12, U13, U23" in d.message
    assert "x, y, z" not in d.message.split("Constraints:")[1]


def test_numbering_moves_lists_the_adp_patterns_of_a_site_that_moved(pbso4):
    """``twins.numbering_moves`` names the ``adp.k`` keys beside the ``dof.k`` ones, so
    every carrier that splits a move by site (holds, ties, free paths, a stored node's
    recorded action) reaches them through the one reading."""
    from rietx.crystallography.twins import numbering_moves, site_of
    j = _o5(pbso4)
    site = "phases.0.atoms.O5"
    moved = _moved(pbso4, "O5", y=0.25 - pbso4.atoms[j].y.value)
    moves = numbering_moves(Structure(phases=[pbso4]), Structure(phases=[moved]))
    assert {p for p in moves if ".adp." in p} == {f"{site}.adp.{k}" for k in range(6)}
    assert [moves[f"{site}.adp.{k}"].path for k in range(6)] == [
        f"{site}.adp.0", f"{site}.adp.1", f"{site}.adp.2", None, f"{site}.adp.3", None]
    assert {site_of(p) for p in moves} == {site}


# ------------------------------------------------ WP-1991: phases are matched by name


def _two_phases() -> Structure:
    a = _phase("P m -3 m", (4.0, 4.0, 4.0, 90, 90, 90), (0.0, 0.0, 0.0))
    b = _phase("P m -3 m", (5.0, 5.0, 5.0, 90, 90, 90), (0.0, 0.0, 0.0))
    return Structure(phases=[a.model_copy(update={"name": "A"}),
                             b.model_copy(update={"name": "B"})])


def test_atom_moves_matches_phases_by_name():
    """Removing phase A ahead of B renumbers every ``phases.1`` path onto ``phases.0``;
    A's own paths name nothing, since B now has its number.  A phase renamed where it
    stands keeps its number, as an atom renamed in place does."""
    from rietx.crystallography.twins import atom_moves, renumber_path
    both = _two_phases()
    only_b = Structure(phases=[both.phases[1]])
    moves = atom_moves(both, only_b)
    assert moves == {"phases.0": None, "phases.1": "phases.0"}
    assert renumber_path("phases.1.cell.a", moves) == "phases.0.cell.a"
    assert renumber_path("phases.1.atoms.X.biso", moves) == "phases.0.atoms.X.biso"
    assert renumber_path("phases.0.scale", moves) is None
    assert renumber_path("phases.*.scale", moves) == "phases.*.scale"
    renamed = Structure(phases=[both.phases[0].model_copy(update={"name": "A2"}),
                                both.phases[1]])
    assert atom_moves(both, renamed) == {}
    swapped = Structure(phases=[both.phases[1], both.phases[0]])
    assert atom_moves(both, swapped) == {"phases.0": "phases.1", "phases.1": "phases.0"}
    assert renumber_path("phases.0.atoms.X.occ", atom_moves(both, swapped)) == "phases.1.atoms.X.occ"
    # one name twice (a CIF loaded twice): by position, as before, so renaming the
    # second leaves the first's constraints where they were (/code-review)
    twice = Structure(phases=[both.phases[0], both.phases[0]])
    renamed_second = Structure(phases=[both.phases[0],
                                       both.phases[0].model_copy(update={"name": "Z"})])
    assert atom_moves(twice, renamed_second) == {}


def test_an_edit_that_removes_a_phase_keeps_the_hold_on_the_phase_behind_it():
    """``Refinement.edit`` with phase A removed: a hold on B's cell follows B to
    ``phases.0``, where before both stayed on their numbers and B's cell refined.  The
    fix rides on each phase's own cell (WP-2341), so A's leaves with A and nothing is
    left to name."""
    ref = rx.Refinement(_two_phases(), INSTRUMENT, history=False)
    ref.hold(["phases.0.cell.a", "phases.1.cell.a"])
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        ref.edit(structure=Structure(phases=[ref.structure.phases[1]]))
    assert not [w for w in caught if "the hold on" in str(w.message)]
    assert _fixed(ref) == {"phases.0.cell.a"}
    assert ref.structure.phases[0].name == "B"


def test_a_series_carry_reads_a_value_onto_its_phase_by_name():
    """``sequential._values_onto``: a ``prepare`` that removed phase A hands pattern
    n + 1 a model in which B is ``phases.0``, and B's fitted cell lands on B."""
    from rietx.sequential import _values_onto
    both = _two_phases()
    values = _values_onto((both, INSTRUMENT), Structure(phases=[both.phases[1]]))
    assert values["phases.0.cell.a"] == 5.0


# ------------------------------------------------ WP-1991: a series trajectory follows its atom
#
# Yue's ruling of 2026-11-01: a trajectory is keyed by phase name, atom label and
# parameter, a pattern without the phase or the atom leaves a gap, and each point
# carries its own pattern's path.


def _series_biso(structure: Structure, prepare,
                 free=("phases.*.scale", "phases.*.atoms.*.biso")):
    from rietx.sequential import SequentialRefinement
    from rietx.strategy.staged import RefinementPlan
    data = _pattern(Structure(phases=[structure.phases[0]]))
    plan = RefinementPlan(stages=[Stage("b", list(free), max_iter=6)])
    chain = SequentialRefinement(structure, INSTRUMENT)
    series = chain.fit([data, data], plan=plan, prepare=prepare)
    return chain, series


def _biso_of(structure: Structure, label: str) -> float:
    (a,) = [a for a in structure.phases[0].atoms if a.label == label]
    return a.biso.value


def test_a_finding_on_an_atom_with_no_reported_row_follows_its_phase():
    """The phase's number is all that moves, so any row of the phase gives it (WP-2140)."""
    from types import SimpleNamespace

    from rietx.sequential import _where_in_series_numbering
    entry = SimpleNamespace(pattern_paths={"phases.1.scale": "phases.0.scale"})
    assert _where_in_series_numbering(entry, "phases.0.atoms.O1.biso") == "phases.1.atoms.O1.biso"
    assert _where_in_series_numbering(entry, "instrument.zero_shift") == "instrument.zero_shift"


def test_a_trajectory_follows_its_atom_by_label_when_prepare_removes_one_ahead(pbso4):
    """``prepare`` removes O3 from the second pattern, so O4 and O5 are third and
    fourth in one list and not in the other.  Each trajectory follows one atom under one
    path, and O3's has a gap."""
    def prepare(index, data, structure, instrument):
        if index == 1:
            structure.phases[0].atoms = [a for a in structure.phases[0].atoms
                                         if a.label != "O3"]

    chain, series = _series_biso(Structure(phases=[pbso4]), prepare)
    o4 = series.trajectory("phases.0.atoms.O4.biso")
    assert (o4.phase, o4.atom) == (pbso4.name, "O4")
    assert o4.pattern_paths == ["phases.0.atoms.O4.biso"] * 2
    assert o4.value == [_biso_of(s, "O4") for s in chain.fitted_structures.values()]
    o5 = series.trajectory("phases.0.atoms.O5.biso")
    assert o5.value == [_biso_of(s, "O5") for s in chain.fitted_structures.values()]
    o3 = series.trajectory("phases.0.atoms.O3.biso")
    assert o3.atom == "O3" and o3.positions == [0]                     # a gap, not O4
    assert series[1].pattern_paths == {}                       # a label does not move
    assert series[0].pattern_paths == {}
    assert series.atom_labels == [[a.label for a in pbso4.atoms]]
    assert "phases.0.atoms.O5.biso" in series.paths()
    reread = type(series).model_validate_json(series.model_dump_json())
    assert reread.trajectory("phases.0.atoms.O4.biso") == o4


def test_a_phase_a_prepare_adds_takes_the_next_number_and_a_gap_before_it(pbso4):
    """A phase that only the second pattern holds is ``phases.1`` in the series
    numbering, whatever number that pattern gives it, and its trajectory starts there."""
    extra = pbso4.model_copy(update={"name": "second"}, deep=True)

    def prepare(index, data, structure, instrument):
        if index == 1:
            structure.phases.insert(0, extra.model_copy(deep=True))

    _, series = _series_biso(Structure(phases=[pbso4]), prepare, free=["phases.*.scale"])
    assert series.phase_names == [pbso4.name, "second"]
    first = series.trajectory("phases.0.scale")
    assert first.phase == pbso4.name and first.pattern_paths == [
        "phases.0.scale", "phases.1.scale"]
    added = series.trajectory("phases.1.scale")
    assert added.phase == "second" and added.positions == [1]
    assert added.pattern_paths == ["phases.0.scale"]


@pytest.mark.parametrize("where", ["declared", "prepare"])
def test_a_series_refuses_an_atom_label_used_twice_in_a_phase(pbso4, where):
    """The key is the label, so a repeat is refused rather than guessed at."""
    from rietx.sequential import SequentialRefinement
    doubled = pbso4.model_copy(deep=True)
    doubled.atoms[3] = doubled.atoms[3].model_copy(update={"label": "O5"})

    def prepare(index, data, structure, instrument):
        structure.phases[0] = doubled.model_copy(deep=True)

    data = _pattern(Structure(phases=[pbso4]))
    start = doubled if where == "declared" else pbso4
    with pytest.raises(ValueError, match=r"atom label\(s\) \['O5'\] more than once"):
        SequentialRefinement(Structure(phases=[start]), INSTRUMENT).fit(
            [data], prepare=None if where == "declared" else prepare, plan="mccusker_default")


def test_a_series_refuses_a_phase_name_used_twice(pbso4):
    from rietx.sequential import SequentialRefinement
    data = _pattern(Structure(phases=[pbso4]))
    with pytest.raises(ValueError, match="phase name"):
        SequentialRefinement(Structure(phases=[pbso4, pbso4]), INSTRUMENT).fit([data],
            plan="mccusker_default")


def test_a_series_written_before_the_numbering_opens_as_written(pbso4):
    """A document without the WP-1991 fields reads its paths as stored, each point's
    pattern path being the path itself, and names no phase or atom."""
    from rietx.schemas.sequential import SeriesResult
    doc = {"entries": [{"index": k, "parameters": [
        {"path": "phases.0.atoms.3.biso", "value": 0.5 + k}]} for k in range(2)]}
    old = SeriesResult.model_validate(doc)
    assert old.phase_names is None and old[0].pattern_paths is None
    traj = old.trajectory("phases.0.atoms.3.biso")
    assert traj.value == [0.5, 1.5]
    assert traj.pattern_paths == ["phases.0.atoms.3.biso"] * 2
    assert (traj.phase, traj.atom) == (None, None)


def test_a_persistent_finding_counts_one_atom_across_a_renumbering():
    """A finding on one atom stays one count where a ``prepare`` renumbered it.

    Half the patterns removed a phase ahead of its own, so their diagnostics name
    it under ``phases.0`` and the rest under ``phases.1``.  Counted as written,
    each half is 3 of 6 and the one atom reads as two.  The ``uiso`` path is in no row,
    so it follows the atom's prefix rather than a row of its own.
    """
    from rietx.schemas.common import Diagnostic
    from rietx.schemas.sequential import SeriesEntry, SeriesResult
    from rietx.sequential import _code_counts

    def entry(k):
        moved = k % 2 == 0
        own = "phases.0.atoms.O1" if moved else "phases.1.atoms.O1"
        return SeriesEntry(
            index=k, label=f"p{k}", pattern_paths=(
                {"phases.1.atoms.O1.biso": "phases.0.atoms.O1.biso"} if moved else {}),
            diagnostics=[Diagnostic(level="warning", code="BOUND_HIT",
                                    where=[f"{own}.uiso"], message="...")])

    out = _code_counts(SeriesResult(entries=[entry(k) for k in range(6)]))
    assert [(c.path, c.count) for c in out] == [("phases.1.atoms.O1.uiso", 6)]
