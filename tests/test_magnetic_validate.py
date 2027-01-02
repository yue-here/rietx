"""``validate_magnetic_phase``: a magnetic phase against its own P 1 restatement (#758, WP-1918 V-a).

Two codes, each with an arm that must fire and an arm that must stay silent.

* ``MAGNETIC_P1_MISMATCH`` (error).  The positive arm reinstates the
  reflection-list defect the 2026-10-06 MAGNDATA sweep found on 20 files
  (misread class M1, fixed by PR #763): the magnetic rows of a centred parent
  masked by the parent's centrings, tested on the listed representative only.
  It is planted by replacing
  :func:`~rietx.crystallography.magnetic.scattering.lattice_allows_orbit` with
  that rule, on the two hand-built reproducers #763's own tests use (a
  primitive magnetic lattice in I 4/m m m, and the fcc type-I antiferromagnet).
  The independent side is the P 1 list, whose reflection list has no mask.
* ``MAGNETIC_SITES_OVERLAP`` (warning).  The positive arm lists one orbit
  twice, the fault the sweep's M3 file had; the negative arms are a split site
  whose two halves sum to one atom, and the same site stated once.

Every structure here is synthetic.
"""

from __future__ import annotations

import re
import sys

import gemmi
import numpy as np
import pytest

import rietx as rx
from rietx._about import REPO_URL
from rietx.crystallography.magnetic import scattering, validate
from rietx.crystallography.magnetic.operators import MagneticOperator
from rietx.crystallography.magnetic.validate import validate_magnetic_phase
from rietx.io.projects.topas import write_topas_inp
from rietx.schemas.common import Parameter
from rietx.schemas.structure import MagneticSymmetry, Moment

#: A rutile-type antiferromagnet in P4₂'/mnm' (BNS 136.499), k = 0: MnF₂'s
#: structure with round numbers, written as MAGNDATA writes a magCIF.
MNF2 = """data_mnf2_synthetic
_cell_length_a 4.8734
_cell_length_b 4.8734
_cell_length_c 3.3099
_cell_angle_alpha 90
_cell_angle_beta 90
_cell_angle_gamma 90
_space_group_magn.number_BNS 136.499
_space_group_magn.name_BNS "P4_2'/mnm'"
_parent_space_group.name_H-M_alt 'P 42/m n m'
_parent_space_group.child_transform_Pp_abc 'a,b,c;0,0,0'
loop_
_space_group_symop_magn_operation.id
_space_group_symop_magn_operation.xyz
1 x,y,z,+1
2 -x,-y,z,+1
3 -y+1/2,x+1/2,z+1/2,-1
4 y+1/2,-x+1/2,z+1/2,-1
5 -x+1/2,y+1/2,-z+1/2,+1
6 x+1/2,-y+1/2,-z+1/2,+1
7 y,x,-z,-1
8 -y,-x,-z,-1
9 -x,-y,-z,+1
10 x,y,-z,+1
11 y+1/2,-x+1/2,-z+1/2,-1
12 -y+1/2,x+1/2,-z+1/2,-1
13 x+1/2,-y+1/2,z+1/2,+1
14 -x+1/2,y+1/2,z+1/2,+1
15 -y,-x,z,-1
16 y,x,z,-1
loop_
_space_group_symop_magn_centering.id
_space_group_symop_magn_centering.xyz
1 x,y,z,+1
loop_
_atom_site_label
_atom_site_type_symbol
_atom_site_fract_x
_atom_site_fract_y
_atom_site_fract_z
_atom_site_occupancy
Mn1 Mn 0 0 0 1
F1 F 0.305 0.305 0 1
loop_
_atom_site_moment.label
_atom_site_moment.crystalaxis_x
_atom_site_moment.crystalaxis_y
_atom_site_moment.crystalaxis_z
Mn1 0 0 4.6
"""


def _read(text: str, tmp_path, diagnostics=None) -> rx.Structure:
    path = tmp_path / "s.mcif"
    path.write_text(text, encoding="utf-8")
    return rx.Structure.from_cif(path, moment_ions={"Mn1": "Mn2+"},
                                 diagnostics=diagnostics)


def _mnf2(tmp_path) -> rx.Phase:
    return _read(MNF2, tmp_path).phases[0]


def _cell(a, c=None):
    c = a if c is None else c
    return rx.Cell(a=Parameter(value=a), b=Parameter(value=a), c=Parameter(value=c),
                   alpha=Parameter(value=90.0), beta=Parameter(value=90.0),
                   gamma=Parameter(value=90.0))


def _mn(label="M0", xyz=(0.0, 0.0, 0.0), m=(0.0, 0.0, 4.0), occ=1.0):
    return rx.Atom(label=label, species="Mn", x=Parameter(value=xyz[0]),
                   y=Parameter(value=xyz[1]), z=Parameter(value=xyz[2]),
                   occ=Parameter(value=occ), biso=Parameter(value=0.4),
                   moment=Moment.from_values(m, "Mn2+"))


def primitive_in_body_centred() -> rx.Phase:
    """I 4/m m m whose magnetic group holds no translation (½,½,½), primed or not.

    The body centre is reached by (−x+½,−y+½,−z+½)′, so the moment reverses
    there and |F_m|² lives on h + k + l odd: every row the I centring forbids.
    PR #763's reproducer (a) of class M1.
    """
    rotations = ["x,y,z", "-y,x,z", "-x,-y,z", "y,-x,z"]
    inverted = ["-x+1/2,-y+1/2,-z+1/2", "y+1/2,-x+1/2,-z+1/2",
                "x+1/2,y+1/2,-z+1/2", "-y+1/2,x+1/2,-z+1/2"]
    group = MagneticSymmetry(
        operations=[f"{o},+1" for o in rotations] + [f"{o},-1" for o in inverted])
    return rx.Phase(name="bct", space_group="I 4/m m m", cell=_cell(3.0, 6.0),
                    atoms=[_mn()], magnetic_symmetry=group)


def fcc_type_one() -> rx.Phase:
    """The fcc type-I antiferromagnet: (½,½,0) kept, (½,0,½) and (0,½,½) primed.

    |F_m|² lives on h + k even with h + l odd, which differs across one Laue
    orbit of the cubic parent.  PR #763's reproducer (b) of class M1.
    """
    point = [o.triplet() for o in gemmi.SpaceGroup("P 4/m m m").operations()]
    primed = []
    for xyz in point:
        op = MagneticOperator.from_xyz(xyz + ",+1")
        axial = op.determinant * op.matrix
        primed.append(f"{xyz},{'+1' if axial[2, 2] > 0 else '-1'}")
    group = MagneticSymmetry(
        operations=primed,
        centerings=["x,y,z,+1", "x+1/2,y+1/2,z,+1",
                    "x+1/2,y,z+1/2,-1", "x,y+1/2,z+1/2,-1"])
    return rx.Phase(name="fcc", space_group="F m -3 m", cell=_cell(4.4),
                    atoms=[_mn()], magnetic_symmetry=group)


def _parent_centrings_on_the_representative(hkl, group, magnetic_group):
    """The rule ``magnetic_reflections`` used before PR #763, as it was
    (``applied_centrings`` at ``6abb9d4a8^``): every centring of the parent
    except one the magnetic group holds primed, tested on each orbit's listed
    representative."""
    den = gemmi.Op.DEN
    anti = {tuple(int(round(float(c) * den)) % den for c in op.translation)
            for op in magnetic_group.centerings if op.time_reversal == -1}
    kept = [tuple(int(c) % den for c in t) for t in group.operations().cen_ops]
    centrings = np.array([t for t in kept if any(t) and t not in anti],
                         dtype=np.int64).reshape(-1, 3)
    h = np.asarray(hkl, dtype=np.int64)
    if not len(centrings):
        return np.ones(len(h), dtype=bool)
    return np.all((h @ centrings.T) % den == 0, axis=1)


@pytest.fixture
def m1_planted(monkeypatch):
    """The M1 defect reinstated for the length of one test."""
    monkeypatch.setattr(scattering, "lattice_allows_orbit",
                        _parent_centrings_on_the_representative)


def _codes(diagnostics) -> list[str]:
    return [d.code for d in diagnostics]


# ------------------------------------------------------- MAGNETIC_P1_MISMATCH


@pytest.mark.parametrize("build", [primitive_in_body_centred, fcc_type_one])
def test_the_m1_misread_is_an_error(build, m1_planted):
    found = validate_magnetic_phase(build())
    assert _codes(found) == ["MAGNETIC_P1_MISMATCH"]
    (d,) = found
    assert d.level == "error" and d.where == ["phases.0"]
    # the dropped rows are magnetic, and whole lines of them: far past the tolerance
    assert "p²|F_⊥|²" in d.message and d.value > 1e-2


@pytest.mark.parametrize("build", [primitive_in_body_centred, fcc_type_one])
def test_the_same_phases_are_silent_with_the_fix(build):
    assert validate_magnetic_phase(build()) == []


def _supercell_child() -> rx.Phase:
    """Pbcm on k = (½, 0, ½): the child cell 2a, b, a+c states its metric through
    ``Phase.parent_cell``, whose strains are counted for the child's own group."""
    from tests.test_magnetic_supercell_carrier import HALF_A_HALF_C, _child, pbcm_parent

    child = _child(pbcm_parent(), HALF_A_HALF_C)
    assert child.parent_cell is not None
    return child


def _with_modes() -> rx.Phase:
    """NaTaO₃ P4/mbm on one displacive mode, with a moment on Ta's site."""
    from rietx.crystallography.magnetic.isotropy import candidates
    from rietx.crystallography.magnetic.supercell import magnetic_supercell
    from tests.test_distortion_block import _phase

    nuclear = _phase()
    group = candidates("P 4/m b m", (0.0, 0.0, 0.0), (0, 0, 0)).candidates[0]
    magnetic = magnetic_supercell(
        nuclear.model_copy(update={"distortion_modes": None}), group,
        magnetic_species="Ta", ion="Fe3+", magnitude=2.0).phase
    return magnetic.model_copy(update={"distortion_modes": nuclear.distortion_modes})


def _with_a_rigid_body() -> rx.Phase:
    from tests.test_rigid_body import body_from_atoms

    group = MagneticSymmetry(operations=["x,y,z,+1", "-x,-y,-z,+1"])
    carbons = [rx.Atom(label=f"A{i}", species="C", x=Parameter(value=0.2 + 0.07 * i),
                       y=Parameter(value=0.2 + 0.03 * i * i), z=Parameter(value=0.4 - 0.05 * i))
               for i in range(4)]
    phase = rx.Phase(name="body", space_group="P -1", cell=_cell(9.0),
                     atoms=[_mn(), *carbons], magnetic_symmetry=group)
    body = body_from_atoms(phase, [a.label for a in carbons], "four")
    return phase.model_copy(update={"rigid_bodies": [body]})


def _with_extracted_intensities() -> rx.Phase:
    return rx.Phase.model_validate({
        **primitive_in_body_centred().model_dump(), "intensities": "extracted",
        "extracted_intensities": {"hkl": [(0, 0, 2), (1, 0, 1)], "f_squared": [1.0, 2.0]}})


@pytest.mark.parametrize("build", [_supercell_child, _with_modes, _with_a_rigid_body,
                                   _with_extracted_intensities])
def test_a_phase_with_a_derived_cell_or_placed_atoms_is_checked_too(build, monkeypatch):
    """A record that names the asymmetric unit's atoms or reflections, or derives
    the cell for the child's group, has no P 1 statement.  Left on the P 1 list it made the
    comparison raise, and both gates read that as "no model to compare" and let
    the phase through unchecked.  The fault is a magnetic intensity 1 % too
    strong on every group but P 1, so only a comparison that ran can see it."""
    from rietx.crystallography.magnetic import validate

    phase = build()
    assert validate_magnetic_phase(phase) == []
    real = validate._line_intensities

    def one_per_cent_strong(phase, *args):
        d, hkl, nuclear, magnetic = real(phase, *args)
        return d, hkl, nuclear, magnetic * (1.0 if phase.space_group == "P 1" else 1.01)

    monkeypatch.setattr(validate, "_line_intensities", one_per_cent_strong)
    assert _codes(validate_magnetic_phase(phase)) == ["MAGNETIC_P1_MISMATCH"]
    with pytest.raises(ValueError, match="Refinement refuses phase"):
        rx.Refinement(rx.Structure(phases=[phase]), _instrument())


def test_a_consistent_magcif_reads_silent(tmp_path):
    found: list = []
    _read(MNF2, tmp_path, found)
    assert not [c for c in _codes(found) if c.startswith("MAGNETIC_")]


@pytest.mark.parametrize("offset", [5e-5, 9e-5])
def test_a_site_printed_off_its_special_position_is_rounding_not_a_mismatch(
        tmp_path, offset):
    """F on 4f (x, x, 0) printed with y off by less than ``SITE_TOL``.

    Unsnapped, the two statements of this site differ by up to 1.4e-3 of the
    strongest nuclear line (the sweep's 83-file rounding class); snapped, by
    roundoff.
    """
    phase = _mnf2(tmp_path)
    f = phase.atoms[1]
    moved = f.model_copy(update={"y": f.y.model_copy(update={"value": 0.305 + offset})})
    assert validate_magnetic_phase(
        phase.model_copy(update={"atoms": [phase.atoms[0], moved]})) == []


#: PR #763's reproducer (a) as a magCIF: I 4/m m m parent, no centring.
BCT = """data_bct_synthetic
_cell_length_a 3.0
_cell_length_b 3.0
_cell_length_c 6.0
_cell_angle_alpha 90
_cell_angle_beta 90
_cell_angle_gamma 90
_parent_space_group.name_H-M_alt 'I 4/m m m'
_parent_space_group.child_transform_Pp_abc 'a,b,c;0,0,0'
loop_
_space_group_symop_magn_operation.id
_space_group_symop_magn_operation.xyz
1 x,y,z,+1
2 -y,x,z,+1
3 -x,-y,z,+1
4 y,-x,z,+1
5 -x+1/2,-y+1/2,-z+1/2,-1
6 y+1/2,-x+1/2,-z+1/2,-1
7 x+1/2,y+1/2,-z+1/2,-1
8 -y+1/2,x+1/2,-z+1/2,-1
loop_
_space_group_symop_magn_centering.id
_space_group_symop_magn_centering.xyz
1 x,y,z,+1
loop_
_atom_site_label
_atom_site_type_symbol
_atom_site_fract_x
_atom_site_fract_y
_atom_site_fract_z
_atom_site_occupancy
Mn1 Mn 0 0 0 1
loop_
_atom_site_moment.label
_atom_site_moment.crystalaxis_x
_atom_site_moment.crystalaxis_y
_atom_site_moment.crystalaxis_z
Mn1 0 0 4.0
"""


def _opposed_on_one_site(rel: float) -> rx.Phase:
    """Two half Fe³⁺ of one Pnma 4c site at +2 and −2(1 + ``rel``) μ_B along b:
    a spin-disordered site, whose magnetic amplitude cancels to round-off."""
    def fe(label, m):
        return rx.Atom(label=label, species="Fe", x=Parameter(value=0.137),
                       y=Parameter(value=0.25), z=Parameter(value=0.283),
                       occ=Parameter(value=0.5),
                       moment=Moment.from_values((0.0, m, 0.0), "Fe3+"))
    cell = rx.Cell(a=Parameter(value=5.74), b=Parameter(value=7.70),
                   c=Parameter(value=5.54), alpha=Parameter(value=90.0),
                   beta=Parameter(value=90.0), gamma=Parameter(value=90.0))
    return rx.Phase(
        name="opposed", space_group="P n m a", cell=cell,
        atoms=[fe("Fe1", 2.0), fe("Fe2", -2.0 * (1.0 + rel))],
        magnetic_symmetry=MagneticSymmetry(operations=[
            "x,y,z,+1", "x+1/2,-y+1/2,-z+1/2,+1", "-x,y+1/2,-z,+1",
            "-x+1/2,-y,z+1/2,+1", "-x,-y,-z,+1", "x+1/2,y,-z+1/2,+1",
            "x,-y+1/2,z,+1", "-x+1/2,y+1/2,z+1/2,+1"]))


@pytest.mark.parametrize("rel", [0.0, 1e-12, 1e-9])
def test_moments_that_cancel_on_one_site_are_no_mismatch(rel):
    """Both statements hold round-off where the moments cancel, and the strongest
    of those lines is no scale: judged against it the phase differed from its own
    P 1 list by up to 100 % and ``Refinement``, which has no opt-out, refused it."""
    phase = _opposed_on_one_site(rel)
    assert validate_magnetic_phase(phase) == []
    rx.Refinement(rx.Structure(phases=[phase]), _instrument())


def _null_scattering(digits: int) -> rx.Phase:
    """Mn and Fe on one Pnma general site at the ratio where Σ occ·b vanishes."""
    from rietx.crystallography.neutron import b_coh

    mn, fe = b_coh("Mn"), b_coh("Fe")
    x = round(fe / (fe - mn), digits)
    base = _opposed_on_one_site(0.0)
    def atom(label, species, ion, occ):
        return rx.Atom(label=label, species=species, x=Parameter(value=0.137),
                       y=Parameter(value=0.061), z=Parameter(value=0.283),
                       occ=Parameter(value=occ),
                       moment=Moment.from_values((0.0, 2.0, 0.0), ion))
    return base.model_copy(update={"atoms": [atom("Mn1", "Mn", "Mn2+", x),
                                             atom("Fe1", "Fe", "Fe3+", 1.0 - x)]})


@pytest.mark.parametrize("digits", [16, 10, 8])
def test_a_null_scattering_site_is_no_mismatch(digits):
    """The nuclear term cancels the same way, on a null-scattering mix."""
    phase = _null_scattering(digits)
    assert validate_magnetic_phase(phase) == []
    rx.Refinement(rx.Structure(phases=[phase]), _instrument())


def test_a_fault_on_amplitudes_that_cancel_is_quoted_against_its_own_scale(monkeypatch):
    """Where the in-phase intensity sets the scale the message says so: "of the
    strongest line" would be false of a number that is not."""
    phase = _opposed_on_one_site(0.0)
    lines = validate._line_intensities

    def faulty(ph, dmin, edges=None):
        d, hkl, nuclear, magnetic = lines(ph, dmin, edges)
        return d, hkl, nuclear, magnetic + (0.0 if ph.space_group == "P 1" else 1e-10)

    monkeypatch.setattr(validate, "_line_intensities", faulty)
    (d,) = validate_magnetic_phase(phase)
    assert "of its in-phase intensity" in d.message
    assert "of the strongest line" not in d.message


def test_a_nuclear_fault_beside_moments_that_cancel_still_fires(monkeypatch):
    """Each term has its own floor: the nuclear one, uncancelled, keeps its scale."""
    phase = _opposed_on_one_site(0.0)
    lines = validate._line_intensities

    def faulty(ph, dmin, edges=None):
        d, hkl, nuclear, magnetic = lines(ph, dmin, edges)
        return d, hkl, nuclear * (1.0 if ph.space_group == "P 1" else 1.01), magnetic

    monkeypatch.setattr(validate, "_line_intensities", faulty)
    assert _codes(validate_magnetic_phase(phase)) == ["MAGNETIC_P1_MISMATCH"]


def test_the_reader_reports_the_mismatch(tmp_path, m1_planted):
    """At read, the check reaches a ``diagnostics=`` list, located on the phase."""
    found: list = []
    _read(BCT, tmp_path, found)
    (d,) = [d for d in found if d.code.startswith("MAGNETIC_")]
    assert d.code == "MAGNETIC_P1_MISMATCH" and d.where == ["phases.0"]


def test_the_reader_is_silent_on_the_same_file_with_the_fix(tmp_path):
    found: list = []
    _read(BCT, tmp_path, found)
    assert not [c for c in _codes(found) if c.startswith("MAGNETIC_")]


def test_an_element_without_a_neutron_length_does_not_stop_the_read(tmp_path):
    """MnF2 with its F read as Po, which Sears (1992) does not tabulate: the
    read succeeds with or without a ``diagnostics=`` list, and the list says
    the comparison was not run (review of #2103, item 4: asking for
    diagnostics must not decide whether a file reads)."""
    text = MNF2.replace("F1 F 0.305", "F1 Po 0.305")
    assert _read(text, tmp_path).phases[0].atoms[1].species == "Po"
    found: list = []
    _read(text, tmp_path, found)
    (d,) = [d for d in found if d.code.startswith("MAGNETIC_")]
    assert d.code == "MAGNETIC_P1_CHECK_SKIPPED" and d.level == "info"
    assert d.where == ["phases.0"] and "'Po'" in d.message
    assert "was not run" in d.message and "(Sears 1992)" in d.message


def test_a_label_the_model_cannot_read_is_still_the_models_refusal():
    """Only an element with no tabulated length is skipped; a label that reads as
    no species at all stays the forward model's own refusal, a ``ValueError``
    naming the atom, which ``refuse_if_invalid`` passes over as before (a bare
    ``KeyError`` from the length check would stop construction and the writers)."""
    phase = split_fluorine(0.05, (0.5, 0.5))
    atoms = [a.model_copy(update={"species": "F_a"}) if a.label == "F1" else a
             for a in phase.atoms]
    phase = phase.model_copy(update={"atoms": atoms})
    with pytest.raises(ValueError, match="atom 1"):
        validate_magnetic_phase(phase)
    validate.refuse_if_invalid(phase, "the test")


def test_the_overlap_test_still_runs_where_the_comparison_cannot():
    """The overlap needs no scattering length, so a phase with an untabulated
    element still gets it: the skip notice and the overlap, not a raise."""
    phase = split_fluorine(0.05, (1.0, 1.0))
    atoms = [a.model_copy(update={"species": "Po"}) if a.label.startswith("F") else a
             for a in phase.atoms]
    found = validate_magnetic_phase(phase.model_copy(update={"atoms": atoms}))
    assert sorted(_codes(found)) == ["MAGNETIC_P1_CHECK_SKIPPED", "MAGNETIC_SITES_OVERLAP"]


def test_the_reader_runs_no_check_without_a_list(tmp_path, monkeypatch, m1_planted):
    """No ``diagnostics=``, no check: the read is the read it was, so the
    phase can still be restated in P 1, and ``Refinement`` and the writers are
    where such a phase is stopped.  A counter on the validator pins the "no
    check": the moment surviving held whether or not the check ran and its
    result was dropped (review of #2103, item 1)."""
    calls = []
    real = validate.validate_magnetic_phase

    def counted(*args, **kwargs):
        calls.append(1)
        return real(*args, **kwargs)

    monkeypatch.setattr(validate, "validate_magnetic_phase", counted)
    assert _read(BCT, tmp_path).phases[0].atoms[0].moment is not None
    assert calls == []
    found: list = []
    _read(BCT, tmp_path, found)
    assert calls == [1]


def test_the_writers_refuse_a_phase_in_error(tmp_path, m1_planted):
    structure = rx.Structure(phases=[primitive_in_body_centred()])
    with pytest.raises(ValueError, match="write_topas_inp refuses phase 'bct'"):
        write_topas_inp(structure, tmp_path / "x.inp")
    assert not (tmp_path / "x.inp").exists()
    with pytest.raises(ValueError, match="magCIF writer refuses phase 'bct'"):
        structure.to_cif(tmp_path / "x.mcif")


def test_verify_false_writes_it(tmp_path, m1_planted):
    """Both writers take the same opt-out, and the magCIF it writes is the
    phase's own numbers: a firing is the forward model's disagreement, not
    the file's, so the symmetric file reads back as the phase was."""
    structure = rx.Structure(phases=[primitive_in_body_centred()])
    write_topas_inp(structure, tmp_path / "x.inp", p1_expand=True, verify=False)
    assert (tmp_path / "x.inp").read_text(encoding="utf-8")
    structure.to_cif(tmp_path / "x.mcif", verify=False)
    back = rx.Structure.from_cif(tmp_path / "x.mcif").phases[0]
    assert back.magnetic_symmetry.bns_number == structure.phases[0].magnetic_symmetry.bns_number
    def moments(phase):
        return [tuple(getattr(a.moment, f"crystalaxis_{c}").value for c in "xyz")
                for a in phase.atoms]
    assert moments(back) == moments(structure.phases[0])


def test_the_refusal_names_the_opt_out(tmp_path, m1_planted):
    structure = rx.Structure(phases=[primitive_in_body_centred()])
    with pytest.raises(ValueError, match="Pass verify=False to write it anyway"):
        structure.to_cif(tmp_path / "x.mcif")


def test_the_refinement_cif_writers_take_the_opt_out_they_name(tmp_path, monkeypatch):
    """``edit(structure=...)`` does not judge the phase it swaps in, so a fit can
    carry one in error to ``write_cif``: its refusal names ``verify=False``,
    and both CIF writers of a refinement take it (review of #2103, item 3)."""
    from rietx.io.exporters import write_refinement_cif

    ref = rx.Refinement(rx.Structure(phases=[fcc_type_one()]), _instrument())
    monkeypatch.setattr(scattering, "lattice_allows_orbit",
                        _parent_centrings_on_the_representative)
    ref.edit(structure=rx.Structure(phases=[primitive_in_body_centred()]))
    ref.fit(_pattern(50.0), plan=_SCALE_ONLY)
    with pytest.raises(ValueError, match="Pass verify=False to write it anyway"):
        ref.write_cif(tmp_path / "a.cif")
    assert not (tmp_path / "a.cif").exists()
    ref.write_cif(tmp_path / "a.cif", verify=False)
    assert (tmp_path / "a.cif").read_text(encoding="utf-8")
    with pytest.raises(ValueError, match="Pass verify=False to write it anyway"):
        write_refinement_cif(ref.result_, ref.structure, ref.instrument,
                             tmp_path / "b.cif")
    write_refinement_cif(ref.result_, ref.structure, ref.instrument,
                         tmp_path / "b.cif", verify=False)
    assert (tmp_path / "b.cif").read_text(encoding="utf-8")
    with pytest.raises(ValueError, match="verify must be True or False"):
        ref.write_cif(tmp_path / "c.cif", verify="no")


def test_the_writers_write_a_consistent_phase(tmp_path):
    structure = rx.Structure(phases=[primitive_in_body_centred()])
    write_topas_inp(structure, tmp_path / "x.inp", p1_expand=True)
    structure.to_cif(tmp_path / "x.mcif")
    back = rx.Structure.from_cif(tmp_path / "x.mcif")
    assert validate_magnetic_phase(back.phases[0]) == []


@pytest.mark.parametrize("verify", [1, "no", None])
def test_verify_takes_a_bool_only(tmp_path, verify):
    structure = rx.Structure(phases=[primitive_in_body_centred()])
    with pytest.raises(ValueError, match="verify must be True or False"):
        write_topas_inp(structure, tmp_path / "x.inp", verify=verify)
    with pytest.raises(ValueError, match="verify must be True or False"):
        structure.to_cif(tmp_path / "x.mcif", verify=verify)
    assert not (tmp_path / "x.mcif").exists()


def _instrument():
    return rx.Instrument.constant_wavelength_neutron(1.5)


#: a fit has to say what refines: with no plan and nothing set to refine it is
#: refused before the reach check
_SCALE_ONLY = rx.RefinementPlan(stages=[rx.Stage("s", turn_on=["phases.*.scale"])])


def test_a_fit_of_a_phase_in_error_is_refused(m1_planted):
    """``Refinement.__init__`` refuses it (settled 2026-11-01, ruled by Mike
    2026-12-08): its ``predict()`` disagrees with the same structure in
    P 1.  The refusal names one action, not to fit, and offers no fit of the P 1
    restatement, which holds every parameter (ruled by Mike, 2026-12-10)."""
    structure = rx.Structure(phases=[primitive_in_body_centred()])
    with pytest.raises(ValueError, match="Refinement refuses phase 'bct'") as caught:
        rx.Refinement(structure, _instrument())
    message = str(caught.value)
    assert "Do not fit or export this phase until the cause is found" in message
    assert "restate_in_p1() gives the every-atom list to compare by hand" in message
    assert "instead" not in message
    assert message.rstrip().endswith(f"{REPO_URL}/issues.")


def test_a_refine_flag_on_a_fixed_position_does_not_skip_the_check(tmp_path, m1_planted):
    """An atom at (0, 0, 0) whose coordinates are set to refine has no parameter
    table, and the comparison built one: it raised, the gate read that as "no
    model to compare", and the phase was fitted and written unchecked.  The
    comparison refines nothing, so it reads no refine setting."""
    phase = primitive_in_body_centred()
    for axis in "xyz":
        getattr(phase.atoms[0], axis).vary = True
    assert _codes(validate_magnetic_phase(phase)) == ["MAGNETIC_P1_MISMATCH"]
    structure = rx.Structure(phases=[phase])
    with pytest.raises(ValueError, match="refuses phase 'bct'"):
        rx.Refinement(structure, _instrument())
    with pytest.raises(ValueError, match="refuses phase 'bct'"):
        structure.to_cif(tmp_path / "x.mcif")
    assert phase.atoms[0].x.vary is True       # the caller's phase keeps its own


def test_the_issue_address_is_the_projects_own(m1_planted, monkeypatch):
    """The suggestion's address is ``_about.REPO_URL``'s and not a second copy
    (review of #2103, item 6)."""
    monkeypatch.setattr(validate, "REPO_URL", "https://example.test/project")
    (d,) = validate_magnetic_phase(primitive_in_body_centred())
    assert d.suggestion.endswith("an issue at https://example.test/project/issues.")


def test_a_fit_of_a_consistent_phase_is_not_refused():
    structure = rx.Structure(phases=[primitive_in_body_centred(), fcc_type_one()])
    rx.Refinement(structure, _instrument())


# ------------------------------------------- the fit's reach below 1 Å


def _below(d_fault: float):
    """The M1 shape again, on the bct reproducer's lines below ``d_fault`` only.

    The symmetric phase loses its magnetic rows with d < ``d_fault`` (a = 3,
    c = 6 Å, so d < x where h² + k² + l²/4 > 9/x²); the P 1 list, which has no
    centring, keeps them.  A fault every line of which lies below 1 Å, the
    kind the construction check cannot see."""
    real = scattering.lattice_allows_orbit
    limit = 9.0 / d_fault ** 2

    def planted(hkl, group, magnetic_group):
        keep = real(hkl, group, magnetic_group)
        if len(group.operations().cen_ops) == 1:
            return keep
        h = np.asarray(hkl, dtype=np.float64)
        q = h[:, 0] ** 2 + h[:, 1] ** 2 + h[:, 2] ** 2 / 4.0
        return keep & (q <= limit * (1.0 + 1e-9))

    return planted


def _pattern(tt_max: float) -> rx.PatternData:
    tt = np.linspace(10.0, tt_max, 600)
    return rx.PatternData(two_theta=tt.tolist(), intensity=(100.0 + tt).tolist())


#: λ = 1 Å to 140°: d_min = 1/(2 sin 70°)
D_MIN_140 = 1.0 / (2.0 * np.sin(np.radians(70.0)))


class _Stop(Exception):
    pass


@pytest.fixture
def no_fit(monkeypatch):
    """``fit`` stops where the run would start, after the checks at its entry."""
    def stop(self, *args, **kwargs):
        raise _Stop

    refine_mod = sys.modules["rietx.refine"]
    monkeypatch.setattr(refine_mod.Refinement, "_fit_plan", stop)


@pytest.fixture
def spy(monkeypatch):
    """Every ``dmin`` the validator is called at, in order (``None`` is 1 Å)."""
    seen = []
    real = validate.validate_magnetic_phase

    def counted(phase, **kwargs):
        seen.append(kwargs.get("dmin"))
        return real(phase, **kwargs)

    monkeypatch.setattr(validate, "validate_magnetic_phase", counted)
    return seen


def _bct_refinement(**kw):
    return rx.Refinement(rx.Structure(phases=[primitive_in_body_centred()]),
                         rx.Instrument.constant_wavelength_neutron(1.0), **kw)


def test_the_fit_checks_the_lines_below_1_angstrom_its_data_reach(monkeypatch):
    """Construction checks to 1 Å and passes a fault whose lines all lie below
    it; the first fit whose data reach them refuses, naming the d it checked
    to.  Data that stop above 1 Å leave it unchecked, as at construction."""
    monkeypatch.setattr(scattering, "lattice_allows_orbit", _below(0.8))
    phase = primitive_in_body_centred()
    assert validate_magnetic_phase(phase) == []
    assert _codes(validate_magnetic_phase(phase, dmin=0.6)) == ["MAGNETIC_P1_MISMATCH"]
    ref = _bct_refinement()
    with pytest.raises(ValueError, match="Refinement refuses phase 'bct'") as caught:
        ref.fit(_pattern(140.0), plan=_SCALE_ONLY)
    assert f"(to d = {D_MIN_140:g} Å)" in str(caught.value)


def test_data_above_1_angstrom_add_no_check(spy, no_fit, monkeypatch):
    monkeypatch.setattr(scattering, "lattice_allows_orbit", _below(0.8))
    ref = _bct_refinement()
    with pytest.raises(_Stop):
        ref.fit(_pattern(50.0), plan=_SCALE_ONLY)          # d_min 1.18 Å
    assert spy == [None]


@pytest.mark.parametrize("window", [
    {"two_theta_limits": (10.0, 50.0)}, {"d_limits": (1.2, 5.0)}])
def test_a_fit_window_bounds_the_check_whichever_unit_states_it(spy, no_fit, window):
    """Data to 140° fitted above 1 Å alone add no check, and a window given in
    Å counts as one given in 2θ does."""
    with pytest.raises(_Stop):
        _bct_refinement().fit(_pattern(140.0), plan=_SCALE_ONLY, **window)
    assert spy == [None]


def test_the_reach_is_checked_once_per_d_range_and_never_on_refined_state(spy, no_fit):
    """Once per object and d range: a second fit with the same data
    checks nothing, deeper data check again, and a branch, built from refined
    state, is never checked, as at construction."""
    ref = _bct_refinement()
    # a real stage on data above 1 Å: it builds the history a branch needs and
    # adds no check
    ref.run_stage(_pattern(50.0), rx.Stage("s", turn_on=["phases.*.scale"]),
                  telemetry=False)
    assert spy == [None]
    for _ in range(2):
        with pytest.raises(_Stop):
            ref.fit(_pattern(140.0), plan=_SCALE_ONLY)
    assert spy == [None, pytest.approx(D_MIN_140)]
    with pytest.raises(_Stop):
        ref.fit(_pattern(160.0), plan=_SCALE_ONLY)
    assert len(spy) == 3 and spy[2] < D_MIN_140
    with pytest.raises(_Stop):
        ref.branch().fit(_pattern(170.0), plan=_SCALE_ONLY)
    with pytest.raises(_Stop):
        ref._trial(record=False).fit(_pattern(170.0), plan=_SCALE_ONLY)
    assert len(spy) == 3


def test_data_below_the_cap_are_checked_to_it_and_warned(spy, monkeypatch):
    """Below ``P1_CHECK_DMIN_CAP`` the check stops at the cap, and the result
    says so: the data's lowest d, the d checked to and the override.  The cap
    is raised to 0.8 Å here so the fit stays small; the rule is the same."""
    monkeypatch.setattr(validate, "P1_CHECK_DMIN_CAP", 0.8)
    monkeypatch.setattr(scattering, "lattice_allows_orbit", _below(0.7))
    ref = _bct_refinement()
    result = ref.run_stage(_pattern(140.0), rx.Stage("s", turn_on=["phases.*.scale"]),
                           telemetry=False)
    assert spy == [None, 0.8]
    (d,) = [d for d in result.diagnostics if d.code == "MAGNETIC_P1_CHECK_CAPPED"]
    assert d.level == "warning" and d.value == pytest.approx(D_MIN_140)
    assert f"d = {D_MIN_140:.4g} Å" in d.message and "d = 0.8 Å only" in d.message
    assert "magnetic_check_to_data_dmin=True" in d.suggestion


def test_the_override_checks_down_to_the_datas_lowest_d(spy, monkeypatch):
    """The same data and the same fault below the cap, with the override: the
    check reaches the data's own d_min and refuses."""
    monkeypatch.setattr(validate, "P1_CHECK_DMIN_CAP", 0.8)
    monkeypatch.setattr(scattering, "lattice_allows_orbit", _below(0.7))
    ref = _bct_refinement(magnetic_check_to_data_dmin=True)
    with pytest.raises(ValueError, match="Refinement refuses phase 'bct'"):
        ref.run_stage(_pattern(140.0), rx.Stage("s", turn_on=["phases.*.scale"]),
                      telemetry=False)
    assert spy == [None, pytest.approx(D_MIN_140)]


def test_the_default_cap_is_half_an_angstrom():
    """The cap's value, ruled by Mike on 2026-12-10 for cost: data reaching
    0.4 Å are checked down to 0.5 Å and warned; data reaching 0.6 Å are
    checked down to 0.6 Å in silence."""
    from rietx.refine import _judge_magnetic_reach

    def reach(d_min):
        return _judge_magnetic_reach(
            [rx.Structure(phases=[primitive_in_body_centred()])], d_min,
            starts=[], to_data_dmin=False, checked_to=None, what="Refinement",
            override="Refinement(..., magnetic_check_to_data_dmin=True)")

    checked_to, (warning,) = reach(0.4)
    assert checked_to == 0.5
    assert warning.code == "MAGNETIC_P1_CHECK_CAPPED" and warning.value == 0.4
    assert "d = 0.5 Å only" in warning.message
    assert "'bct'" in warning.message and "P1_CHECK_DMIN_CAP" not in warning.message
    assert reach(0.6) == (0.6, [])


#: a float is what a keyword ending in ``_dmin`` most invites
_NOT_A_BOOL = [1, "yes", None, 0.3]


@pytest.mark.parametrize("value", _NOT_A_BOOL)
def test_the_override_takes_a_bool_only(value):
    with pytest.raises(ValueError, match="magnetic_check_to_data_dmin must be True or False"):
        _bct_refinement(magnetic_check_to_data_dmin=value)


@pytest.mark.parametrize("value", _NOT_A_BOOL)
def test_the_series_and_joint_overrides_take_a_bool_only(value):
    structure = rx.Structure(phases=[primitive_in_body_centred()])
    instrument = rx.Instrument.constant_wavelength_neutron(1.0)
    for build in (rx.SequentialRefinement, lambda st, ins, **kw: rx.JointRefinement(
            st, [ins], **kw)):
        with pytest.raises(ValueError,
                           match="magnetic_check_to_data_dmin must be True or False"):
            build(structure, instrument, magnetic_check_to_data_dmin=value)


def test_the_one_shot_functions_pass_the_override_through(monkeypatch):
    """``refine``, ``refine_sequential`` and ``refine_joint`` forward
    ``magnetic_check_to_data_dmin`` to their constructors, so the override the
    warning names is reachable from them; a non-bool raises at the call."""
    from rietx import joint as joint_mod
    from rietx import sequential as seq_mod

    class _Done(Exception):
        pass

    seen = {}

    def spy_init(label):
        def init(self, *args, **kwargs):
            seen[label] = kwargs.get("magnetic_check_to_data_dmin")
            raise _Done
        return init

    refine_mod = sys.modules["rietx.refine"]
    monkeypatch.setattr(refine_mod.Refinement, "__init__", spy_init("refine"))
    monkeypatch.setattr(seq_mod.SequentialRefinement, "__init__", spy_init("sequential"))
    monkeypatch.setattr(joint_mod.JointRefinement, "__init__", spy_init("joint"))
    structure = rx.Structure(phases=[primitive_in_body_centred()])
    instrument = rx.Instrument.constant_wavelength_neutron(1.0)
    pattern = _pattern(140.0)
    calls = {
        "refine": lambda **kw: rx.refine(pattern, structure, instrument, **kw),
        "sequential": lambda **kw: rx.refine_sequential([pattern], structure,
                                                        instrument, **kw),
        "joint": lambda **kw: rx.refine_joint([pattern], structure, [instrument], **kw),
    }
    for label, call in calls.items():
        for value in (True, False):
            with pytest.raises(_Done):
                call(magnetic_check_to_data_dmin=value)
            assert seen[label] is value
        with pytest.raises(_Done):
            call()
        assert seen[label] is False


@pytest.mark.parametrize("value", _NOT_A_BOOL)
def test_the_one_shot_functions_refuse_a_non_bool_override(value):
    structure = rx.Structure(phases=[primitive_in_body_centred()])
    instrument = rx.Instrument.constant_wavelength_neutron(1.0)
    pattern = _pattern(140.0)
    match = "magnetic_check_to_data_dmin must be True or False"
    with pytest.raises(ValueError, match=match):
        rx.refine(pattern, structure, instrument, magnetic_check_to_data_dmin=value)
    with pytest.raises(ValueError, match=match):
        rx.refine_sequential([pattern], structure, instrument,
                             magnetic_check_to_data_dmin=value)
    with pytest.raises(ValueError, match=match):
        rx.refine_joint([pattern], structure, [instrument],
                        magnetic_check_to_data_dmin=value)


def test_the_datas_lowest_d_on_a_time_of_flight_bank():
    """The TOF branch of ``_data_d_min`` reads the shortest fitted flight time
    through ``d_from_tof``, with the three-term relation inverted (DIFA, TZERO),
    and a bank whose inversion does not converge raises, naming it, rather than
    guessing a d."""
    from rietx.refine import _data_d_min

    tof = np.linspace(3000.0, 30000.0, 200)
    data = rx.PatternData(tof=tof.tolist(), intensity=[100.0] * tof.size)
    plain = rx.Instrument.tof_neutron_bank(5000.0, two_theta_bank_deg=90.0)
    assert _data_d_min(data, plain) == pytest.approx(3000.0 / 5000.0)
    bank = rx.Instrument.tof_neutron_bank(5000.0, two_theta_bank_deg=90.0,
                                          difa=2.0, tzero=10.0)
    d = _data_d_min(data, bank)
    assert d == pytest.approx(0.59, abs=0.02)
    assert float(bank.source.tof_from_d(d)) == pytest.approx(3000.0, rel=1e-8)
    # a window of the bank, as a fit's limits give: only its fitted channels count
    assert _data_d_min(data, plain, (5000.0, 30000.0)) == pytest.approx(
        float(tof[tof >= 5000.0].min()) / 5000.0)
    runaway = rx.Instrument.tof_neutron_bank(5000.0, two_theta_bank_deg=90.0,
                                             difa=1.0e6)
    with pytest.raises(ValueError, match="did not converge"):
        _data_d_min(data, runaway)


def test_the_series_and_joint_fits_check_the_reach_too(spy, monkeypatch):
    """The series and the joint fit judge the caller's statement once, at
    construction, and its reach once, at the fit, before any pattern runs."""
    monkeypatch.setattr(scattering, "lattice_allows_orbit", _below(0.8))
    structure = rx.Structure(phases=[primitive_in_body_centred()])
    instrument = rx.Instrument.constant_wavelength_neutron(1.0)
    series = rx.SequentialRefinement(structure, instrument)
    with pytest.raises(ValueError, match="SequentialRefinement refuses phase 'bct'"):
        series.fit([_pattern(140.0), _pattern(140.0)], plan=_SCALE_ONLY)
    joint = rx.JointRefinement(structure, [instrument])
    with pytest.raises(ValueError, match="JointRefinement refuses phase 'bct'"):
        joint.fit([_pattern(140.0)], plan=_SCALE_ONLY)
    assert spy == [None, pytest.approx(D_MIN_140)] * 2


def test_a_joint_refit_from_the_answer_does_not_check_the_reach_again():
    """A leave-one-out refit starts from refined state, built under
    ``_refined_state``: only a caller's statement is judged below 1 Å."""
    from rietx.refine import _refined_state

    structure = rx.Structure(phases=[primitive_in_body_centred()])
    instrument = rx.Instrument.constant_wavelength_neutron(1.0)
    assert rx.JointRefinement(structure, [instrument])._magnetic_statement
    with _refined_state():
        assert not rx.JointRefinement(structure, [instrument])._magnetic_statement


@pytest.mark.parametrize("bad", [
    {"direction": "forwards"}, {"mode": "rietveldt"}, {"staged": "always"},
    {"on_error": "ignore"}])
def test_a_mistyped_series_argument_is_refused_before_the_reach_check(spy, bad):
    """The check costs seconds to minutes below 1 Å, so a word the fit would
    refuse anyway is refused first: the validator runs once, at construction."""
    structure = rx.Structure(phases=[primitive_in_body_centred()])
    series = rx.SequentialRefinement(structure,
                                     rx.Instrument.constant_wavelength_neutron(1.0))
    with pytest.raises(ValueError):
        series.fit([_pattern(140.0), _pattern(140.0)], plan=_SCALE_ONLY, **bad)
    assert spy == [None]


def test_a_repeated_phase_name_is_refused_before_the_reach_check(spy):
    """The series' own refusal of a repeated phase name comes before the check
    that costs minutes below 1 Å."""
    twice = rx.Structure(phases=[primitive_in_body_centred(), primitive_in_body_centred()])
    series = rx.SequentialRefinement(twice,
                                     rx.Instrument.constant_wavelength_neutron(1.0))
    built = len(spy)
    with pytest.raises(ValueError, match="more than once|twice|same name|repeat"):
        series.fit([_pattern(140.0), _pattern(140.0)], plan=_SCALE_ONLY)
    assert len(spy) == built


@pytest.mark.parametrize("weights", [[0.0], [-1.0], [1.0, 2.0]])
def test_a_bad_joint_weight_is_refused_before_the_reach_check(spy, weights):
    structure = rx.Structure(phases=[primitive_in_body_centred()])
    joint = rx.JointRefinement(structure,
                               [rx.Instrument.constant_wavelength_neutron(1.0)])
    with pytest.raises(ValueError, match="weights"):
        joint.fit([_pattern(140.0)], plan=_SCALE_ONLY, weights=weights)
    assert spy == [None]


@pytest.mark.parametrize("entry", ["single", "series", "joint"])
def test_a_fit_with_nothing_set_to_refine_is_refused_before_the_reach_check(
        spy, monkeypatch, entry):
    """A phase whose fault lies below 1 Å, fitted with nothing set to refine:
    that refusal is instant and comes first, and it checks nothing.  The phase
    is still never fitted unheard: once the call says what refines, the same
    object refuses it by name."""
    monkeypatch.setattr(scattering, "lattice_allows_orbit", _below(0.8))
    structure = rx.Structure(phases=[primitive_in_body_centred()])
    instrument = rx.Instrument.constant_wavelength_neutron(1.0)
    ref, data = {
        "single": lambda: (rx.Refinement(structure, instrument), _pattern(140.0)),
        "series": lambda: (rx.SequentialRefinement(structure, instrument),
                           [_pattern(140.0)]),
        "joint": lambda: (rx.JointRefinement(structure, [instrument]),
                          [_pattern(140.0)]),
    }[entry]()
    built = list(spy)
    with pytest.raises(ValueError, match="set to refine"):
        ref.fit(data)
    assert spy == built
    with pytest.raises(ValueError, match="refuses phase 'bct'"):
        ref.fit(data, plan=_SCALE_ONLY)
    assert spy == [*built, pytest.approx(D_MIN_140)]


# ------------------------- the capped warning reaches every result it belongs to


def _capped(diagnostics) -> list:
    return [d for d in diagnostics if d.code == "MAGNETIC_P1_CHECK_CAPPED"]


@pytest.fixture
def low_cap(monkeypatch):
    """The cap raised to 0.8 Å so data to 0.53 Å are capped and the fits stay small."""
    monkeypatch.setattr(validate, "P1_CHECK_DMIN_CAP", 0.8)
    monkeypatch.setattr(scattering, "lattice_allows_orbit", _below(0.7))


def test_a_rejected_warm_refit_keeps_the_capped_warning(low_cap, monkeypatch):
    """A second ``fit`` whose one-stage refit is rejected runs the staged plan
    again; the discarded fit had taken the warning with it, and the result
    returned had none (review of #2103, item 5)."""
    refine_mod = sys.modules["rietx.refine"]
    # the answers ``_passed_over`` is asked for, in order: the first fit notes its
    # key (accepted), then the second fit's one-stage refit (rejected)
    answers = iter([False, True])
    monkeypatch.setattr(refine_mod, "_passed_over", lambda result: next(answers, False))
    ref = _bct_refinement()
    first = ref.fit(_pattern(140.0), plan=_SCALE_ONLY, telemetry=False)
    assert len(_capped(first.diagnostics)) == 1
    second = ref.fit(_pattern(140.0), plan=_SCALE_ONLY, telemetry=False)
    assert any(d.code == "WARM_REFIT_REJECTED" for d in second.diagnostics)
    assert len(_capped(second.diagnostics)) == 1


@pytest.mark.parametrize("verb", ["fit", "run_stage"])
def test_a_step_of_the_history_keeps_the_capped_warning(low_cap, spy, verb):
    """A result drawn again after a checkout says what its fit said (WP-1990),
    once, with no second check; so does a report built from it."""
    ref, data = _bct_refinement(), _pattern(140.0)
    if verb == "fit":
        fit = ref.fit(data, plan=_SCALE_ONLY, telemetry=False)
    else:
        fit = ref.run_stage(data, rx.Stage("s", turn_on=["phases.*.scale"]),
                            telemetry=False)
    checks = list(spy)
    ref.checkout(ref.history.head)
    ref.report()
    assert _capped(ref.result_.diagnostics) == _capped(fit.diagnostics)
    assert len(_capped(fit.diagnostics)) == 1
    assert spy == checks


def test_a_series_record_carries_the_capped_warning(low_cap, tmp_path, monkeypatch):
    """The record is written inside the run, so the warning has to be on the
    series before then: ``series_result.json`` and ``summary.txt`` say what the
    returned result says."""
    monkeypatch.setenv("RIETX_TELEMETRY", "1")
    series = rx.SequentialRefinement(
        rx.Structure(phases=[primitive_in_body_centred()]),
        rx.Instrument.constant_wavelength_neutron(1.0))
    result = series.fit([_pattern(140.0), _pattern(140.0)], plan=_SCALE_ONLY,
                        telemetry=tmp_path)
    assert len(_capped(result.diagnostics)) == 1
    (record,) = tmp_path.rglob("series_result.json")
    assert "MAGNETIC_P1_CHECK_CAPPED" in record.read_text(encoding="utf-8")
    (summary,) = tmp_path.rglob("summary.txt")
    assert "MAGNETIC_P1_CHECK_CAPPED" in summary.read_text(encoding="utf-8")


def test_a_reopened_project_checks_and_warns_as_a_new_refinement_does(low_cap, tmp_path):
    """``Project.open`` builds its refinement from the history head, which is
    not judged as a caller's statement; the data's reach below 1 Å still has to
    be, or a reopened project fits unchecked and in silence."""
    from rietx.project import Project

    tt = np.linspace(10.0, 140.0, 600)
    xy = tmp_path / "p.xy"
    xy.write_text("".join(f"{t:.4f} {100.0 + t:.4f}\n" for t in tt), encoding="utf-8")
    structure = rx.Structure(phases=[primitive_in_body_centred()])
    instrument = rx.Instrument.constant_wavelength_neutron(1.0)
    Project.create(tmp_path / "proj", pattern=xy, structure=structure,
                   instrument=instrument)
    stage = rx.Stage("s", turn_on=["phases.*.scale"])
    fresh = rx.Refinement(structure, instrument).run_stage(
        _pattern(140.0), stage, telemetry=False)
    assert len(_capped(fresh.diagnostics)) == 1
    opened = Project.open(tmp_path / "proj")
    result = opened.refinement.run_stage(opened.data, stage, telemetry=False)
    assert len(_capped(result.diagnostics)) == 1


def test_every_le_bail_pass_carries_the_capped_warning(low_cap, monkeypatch):
    """The first pass drained the warning, so a result kept from a later pass
    had none, as a rejected warm refit once did."""
    refine_mod = sys.modules["rietx.refine"]
    real, passes = refine_mod.Refinement._fit_pass, []

    def improving(self, *args, **kwargs):
        result = real(self, *args, **kwargs)
        result.statistics.rwp = 0.5 / (1 + len(passes))
        # a pass above the background alone is the last one
        result.statistics.rwp_without_phases = 1.0
        passes.append(result)
        return result

    monkeypatch.setattr(refine_mod.Refinement, "_fit_pass", improving)
    plan = rx.RefinementPlan(
        stages=[rx.Stage("b", turn_on=["instrument.background.*"])], lebail_passes=2)
    result = _bct_refinement().fit(_pattern(140.0), mode="lebail", plan=plan,
                                   telemetry=False)
    assert len(passes) == 2 and result.statistics.rwp == 0.25
    assert len(_capped(result.diagnostics)) == 1


def test_an_edit_that_states_a_stored_bare_ion_is_checked(tmp_path, monkeypatch):
    """A 1.14.0 project can hold a bare moment ion, which no fit takes until
    ``edit`` states it.  The statement kept from the opening still held the
    bare one, so its comparison raised, was passed over, and the result said
    the phase had been checked."""
    from rietx.project import Project

    monkeypatch.setattr(validate, "P1_CHECK_DMIN_CAP", 0.8)
    xy = tmp_path / "p.xy"
    xy.write_text("".join(f"{t:.4f} {100.0 + t:.4f}\n"
                          for t in np.linspace(10.0, 140.0, 600)), encoding="utf-8")
    Project.create(tmp_path / "proj", pattern=xy,
                   structure=rx.Structure(phases=[primitive_in_body_centred()]),
                   instrument=rx.Instrument.constant_wavelength_neutron(1.0))
    for path in (tmp_path / "proj").rglob("*.json*"):
        text = path.read_text(encoding="utf-8")
        path.write_text(re.sub(r'("ion":\s*)"Mn2\+"', r'\1"Mn"', text), encoding="utf-8")
    opened = Project.open(tmp_path / "proj")
    ref = opened.refinement
    assert ref.structure.phases[0].atoms[0].moment.ion == "Mn"
    stated = ref.structure.model_copy(deep=True)
    stated.phases[0].atoms[0].moment.ion = "Mn2+"
    ref.edit(structure=stated)
    monkeypatch.setattr(scattering, "lattice_allows_orbit", _below(0.9))
    with pytest.raises(ValueError, match="refuses phase 'bct'"):
        ref.fit(opened.data, plan=_SCALE_ONLY, telemetry=False)


def _two_copy_child() -> rx.Phase:
    """P 2₁/c on k = (½, 0, 0): a supercell child that lists the two
    anti-translated Mn copies as separate sites."""
    from rietx.crystallography.magnetic.isotropy import candidates
    from rietx.crystallography.magnetic.supercell import magnetic_supercell

    cell = rx.Cell(**{k: Parameter(value=v) for k, v in zip(
        ("a", "b", "c", "alpha", "beta", "gamma"), (5.1, 5.9, 6.8, 90.0, 98.0, 90.0))})
    atoms = [rx.Atom(label=el, species=el, x=Parameter(value=x), y=Parameter(value=y),
                     z=Parameter(value=z), occ=Parameter(value=1.0),
                     biso=Parameter(value=0.4))
             for el, x, y, z in (("Mn", 0.0, 0.0, 0.0), ("O", 0.21, 0.33, 0.12))]
    parent = rx.Phase(name="parent", space_group="P 21/c", cell=cell, atoms=atoms)
    group = candidates("P 21/c", (0, 0, 0), (0.5, 0, 0), kind="magnetic").candidates[1]
    return magnetic_supercell(parent, group, magnetic_species="Mn", ion="Mn2+",
                              magnitude=4.0).phase


def _project_with_drifted_copies(tmp_path, drifted: bool = True):
    """A project whose history head holds the two copies with different B, as a
    fit that frees one of them leaves them."""
    from rietx.project import Project

    xy = tmp_path / "p.xy"
    xy.write_text("".join(f"{t:.4f} {100.0 + t:.4f}\n"
                          for t in np.linspace(10.0, 140.0, 600)), encoding="utf-8")
    phase = _two_copy_child()
    project = Project.create(
        tmp_path / "proj", pattern=xy, structure=rx.Structure(phases=[phase]),
        instrument=rx.Instrument.constant_wavelength_neutron(1.0))
    second = [a.label for a in phase.atoms if a.moment is not None][1]
    if drifted:
        project.refinement.set_values({f"phases.0.atoms.{second}.biso": 0.5})
    project.save()
    return project


def test_a_reopened_project_does_not_judge_copies_a_fit_moved_apart(tmp_path):
    """The group no longer relates the two copies, so this is refined state and
    not a statement; judging it refused the next fit, with no way on."""
    from rietx.project import Project

    _project_with_drifted_copies(tmp_path)
    opened = Project.open(tmp_path / "proj")
    result = opened.refinement.fit(opened.data, plan=_SCALE_ONLY, telemetry=False)
    assert "MAGNETIC_P1_MISMATCH" not in _codes(result.diagnostics)


def test_an_edit_states_a_bare_ion_on_copies_a_fit_moved_apart(tmp_path):
    """The one way on for a stored bare ion: ``edit`` receives refined state
    plus the ion, and refusing it for the copies' B left no way to fit."""
    from rietx.project import Project

    _project_with_drifted_copies(tmp_path)
    for path in (tmp_path / "proj").rglob("*.json*"):
        text = path.read_text(encoding="utf-8")
        path.write_text(re.sub(r'("ion":\s*)"Mn2\+"', r'\1"Mn"', text), encoding="utf-8")
    opened = Project.open(tmp_path / "proj")
    ref = opened.refinement
    stated = ref.structure.model_copy(deep=True)
    for atom in stated.phases[0].atoms:
        if atom.moment is not None:
            assert atom.moment.ion == "Mn"
            atom.moment.ion = "Mn2+"
    ref.edit(structure=stated)
    result = ref.fit(opened.data, plan=_SCALE_ONLY, telemetry=False)
    assert "MAGNETIC_P1_MISMATCH" not in _codes(result.diagnostics)


def test_an_edit_that_moves_the_copies_apart_itself_is_still_refused(tmp_path):
    """Copies the edit moves apart are the caller's statement, not refined
    state, so stating the bare ion does not carry them past the group check."""
    from rietx.project import Project

    _project_with_drifted_copies(tmp_path, drifted=False)
    for path in (tmp_path / "proj").rglob("*.json*"):
        text = path.read_text(encoding="utf-8")
        path.write_text(re.sub(r'("ion":\s*)"Mn2\+"', r'\1"Mn"', text), encoding="utf-8")
    ref = Project.open(tmp_path / "proj").refinement
    stated = ref.structure.model_copy(deep=True)
    moments = [atom for atom in stated.phases[0].atoms if atom.moment is not None]
    for atom in moments:
        atom.moment.ion = "Mn2+"
    moments[1].biso.value = 0.5
    with pytest.raises(ValueError, match="refused rather than recorded"):
        ref.edit(structure=stated)


def test_a_phase_the_comparison_skips_is_not_reported_as_checked(low_cap):
    """Pu has no tabulated neutron length, so its phase is compared at no d.  An
    X-ray fit below the cap said it had been checked to the cap; it says the
    comparison was not run, at every fit, with the override as without."""
    phase = primitive_in_body_centred()
    phase.atoms.append(rx.Atom(
        label="Pu1", species="Pu", x=Parameter(value=0.0), y=Parameter(value=0.5),
        z=Parameter(value=0.25), occ=Parameter(value=1.0), biso=Parameter(value=0.4)))
    structure = rx.Structure(phases=[phase])
    instrument = rx.Instrument.debye_scherrer(0.5)
    for override in (False, True):
        ref = rx.Refinement(structure, instrument,
                            magnetic_check_to_data_dmin=override)
        for _ in range(2):
            result = ref.fit(_pattern(80.0), plan=_SCALE_ONLY, telemetry=False)
            assert [c for c in _codes(result.diagnostics) if c.startswith("MAGNETIC_P1")
                    ] == ["MAGNETIC_P1_CHECK_SKIPPED"]


def _overlaps(diagnostics) -> list:
    return [d for d in diagnostics if d.code == "MAGNETIC_SITES_OVERLAP"]


def _two_fluorines(second: float = 1.0) -> rx.Structure:
    """MnF₂ built in Python with a second F 0.17 Å from the first."""
    return rx.Structure(phases=[split_fluorine(0.05, (1.0, second))])


_SCALE_STAGE = rx.Stage("s", turn_on=["phases.*.scale"])


@pytest.mark.parametrize("entry", ["fit", "run_stage", "series", "joint"])
def test_the_overlap_warning_is_on_every_fits_result(entry):
    """A phase built in Python meets no reader, so the fit is where the warning
    can reach its caller; the gate at construction kept errors only (review of
    #2103, round 6).  The data stop above 1 Å, where the comparison is not run
    again.  Every result has it once, a second one too, patterns sharing one
    structure included."""
    structure, data = _two_fluorines(), _pattern(80.0)
    if entry == "series":
        fitter = rx.SequentialRefinement(structure, _instrument())
        results = [fitter.fit([data, data], plan=_SCALE_ONLY)]
    elif entry == "joint":
        fitter = rx.JointRefinement(structure, [_instrument(), _instrument()])
        results = [fitter.fit([data, data], plan=_SCALE_ONLY) for _ in range(2)]
    elif entry == "fit":
        fitter = rx.Refinement(structure, _instrument())
        results = [fitter.fit(data, plan=_SCALE_ONLY, telemetry=False) for _ in range(2)]
    else:
        fitter = rx.Refinement(structure, _instrument())
        results = [fitter.run_stage(data, _SCALE_STAGE, telemetry=False)
                   for _ in range(2)]
    for result in results:
        (d,) = _overlaps(result.diagnostics)
        assert d.where == ["phases.0.atoms.F1", "phases.0.atoms.F2"]


def test_a_series_does_not_report_a_site_its_fits_merge(tmp_path):
    """F printed 3e-4 off the mirror is put on it by each pattern's fit, as by a
    single fit; the series judged the unmerged site and said it was counted twice."""
    phase = _mnf2(tmp_path)
    phase.atoms[1].z.value = 3e-4
    data = _pattern(80.0)
    result = rx.SequentialRefinement(rx.Structure(phases=[phase]), _instrument()).fit(
        [data, data], plan=_SCALE_ONLY)
    assert _overlaps(result.diagnostics) == []
    assert all("SITE_TWINS_MERGED" in _codes(e.diagnostics) for e in result.entries)


def test_a_series_started_from_a_refinement_checks_what_it_did_not(monkeypatch):
    """The series takes the ``Refinement``'s statement and how far it was
    checked: data below 1 Å are checked once between the two, and an overlap
    is on the series' result."""
    asked = []
    real = validate.refuse_if_invalid
    monkeypatch.setattr(validate, "refuse_if_invalid", lambda phase, what, dmin=None: (
        asked.append((what, dmin)) if dmin is not None else None,
        real(phase, what, dmin=dmin))[1])
    data = _pattern(130.0)
    d_min = 1.5 / (2 * np.sin(np.radians(65.0)))
    ref = rx.Refinement(_two_fluorines(), _instrument())
    result = rx.SequentialRefinement(ref).fit([data, data], plan=_SCALE_ONLY)
    (d,) = _overlaps(result.diagnostics)
    assert [w for w, _ in asked] == ["SequentialRefinement"]
    assert asked[0][1] == pytest.approx(d_min, rel=1e-3)
    asked.clear()
    ref.fit(data, plan=_SCALE_ONLY, telemetry=False)
    rx.SequentialRefinement(ref).fit([data, data], plan=_SCALE_ONLY)
    assert [w for w, _ in asked] == ["Refinement"]


def test_a_joint_fit_with_a_cell_per_pattern_reports_an_overlap_once():
    """The two patterns' cells put the pair at two distances: one warning, at
    the closer."""
    near, far = _two_fluorines(), _two_fluorines()
    far.phases[0].cell.c.value = 3.35
    declare = rx.Declaration(per_pattern=["phases.*.cell.*", "phases.*.atoms.*.moment.*"])
    data = _pattern(80.0)
    result = rx.JointRefinement([far, near], [_instrument(), _instrument()],
                                declare=declare).fit([data, data], plan=_SCALE_ONLY)
    (d,) = _overlaps(result.diagnostics)
    assert d.value == pytest.approx(0.05 * 3.3099)


def test_a_fit_of_a_split_site_says_nothing_of_an_overlap():
    ref = rx.Refinement(rx.Structure(phases=[split_fluorine(0.05, (0.5, 0.5))]),
                        _instrument())
    result = ref.fit(_pattern(80.0), plan=_SCALE_ONLY, telemetry=False)
    assert _overlaps(result.diagnostics) == []


@pytest.mark.parametrize("verb", ["edit", "set_values"])
def test_an_overlap_put_right_is_not_reported_again(verb):
    """The structure the fit starts from is judged, not the one the refinement
    was built with, so following the suggestion ends the warning."""
    ref, data = rx.Refinement(_two_fluorines(), _instrument()), _pattern(80.0)
    assert _overlaps(ref.fit(data, plan=_SCALE_ONLY, telemetry=False).diagnostics)
    if verb == "edit":
        phase = ref.structure.phases[0]
        ref.edit(structure=rx.Structure(phases=[
            phase.model_copy(update={"atoms": phase.atoms[:2]})]))
    else:
        ref.set_values({"phases.0.atoms.F1.occ": 0.5, "phases.0.atoms.F2.occ": 0.5})
    result = ref.fit(data, plan=_SCALE_ONLY, telemetry=False)
    assert _overlaps(result.diagnostics) == []


def test_the_overlap_names_the_phase_it_is_in():
    clean = primitive_in_body_centred()
    ref = rx.Refinement(rx.Structure(phases=[clean, *_two_fluorines().phases]),
                        _instrument())
    (d,) = _overlaps(ref.fit(_pattern(80.0), plan=_SCALE_ONLY,
                             telemetry=False).diagnostics)
    assert d.where == ["phases.1.atoms.F1", "phases.1.atoms.F2"]


def test_a_skipped_comparison_stands_beside_the_overlap_it_did_not_rule_out():
    """Po has no tabulated neutron length.  An X-ray fit below 1 Å said "the
    overlap test was run" and nothing of what it found, which read as "no
    overlap"."""
    structure = _two_fluorines()
    for atom in structure.phases[0].atoms[1:]:
        atom.species = "Po"
    result = rx.Refinement(structure, rx.Instrument.debye_scherrer(0.7)).fit(
        _pattern(80.0), plan=_SCALE_ONLY, telemetry=False)
    said = {d.code: d for d in result.diagnostics}
    assert "MAGNETIC_SITES_OVERLAP" in said
    assert "MAGNETIC_SITES_OVERLAP" in said["MAGNETIC_P1_CHECK_SKIPPED"].message


def test_a_step_of_the_history_keeps_the_overlap_warning():
    ref = rx.Refinement(_two_fluorines(), _instrument())
    fit = ref.fit(_pattern(80.0), plan=_SCALE_ONLY, telemetry=False)
    ref.checkout(ref.history.head)
    ref.report()
    assert _overlaps(ref.result_.diagnostics) == _overlaps(fit.diagnostics) != []


# ------------------------------------------------- the trial fits of a solve


def test_a_solves_trial_of_a_phase_in_error_is_refused(m1_planted):
    """``solve_magnetic`` builds each trial as refined state, which
    ``Refinement`` does not judge, so a class in error was fitted and ranked."""
    from rietx.strategy.magnetic import _trial_refinement

    structure = rx.Structure(phases=[primitive_in_body_centred()])
    with pytest.raises(ValueError, match="solve_magnetic refuses phase 'bct'"):
        _trial_refinement(structure, _instrument())


def test_a_solve_refuses_the_classes_in_error_and_ranks_none(monkeypatch):
    """Through ``solve_magnetic`` itself, with a magnetic intensity 1 % too
    strong on every group but P 1: each class is refused and says why."""
    from tests import test_magnetic_solve as solving

    phase, instrument = solving.perovskite(), solving.neutron()
    data = solving.simulate(phase, instrument)
    fitted = solving.nuclear_fit(phase, data, instrument)
    real = validate._line_intensities

    def one_per_cent_strong(phase, *args):
        d, hkl, nuclear, magnetic = real(phase, *args)
        return d, hkl, nuclear, magnetic * (1.0 if phase.space_group == "P 1" else 1.01)

    monkeypatch.setattr(validate, "_line_intensities", one_per_cent_strong)
    solution = rx.solve_magnetic(fitted, data, sites=["Mn1"], ion="Mn3+", k=(0, 0, 0))
    assert solution.best is None and len(solution.trials) == 4
    for trial in solution.trials:
        assert trial.status == "refused"
        assert "solve_magnetic refuses phase 'perovskite'" in trial.refusal


def test_a_solves_trial_of_a_consistent_phase_is_built():
    from rietx.strategy.magnetic import _trial_refinement

    structure = rx.Structure(phases=[primitive_in_body_centred()])
    assert _trial_refinement(structure, _instrument()).structure.phases[0].name == "bct"


@pytest.mark.parametrize(("name", "values"), [
    ("P1_CHECK_DMIN", (0.7, 1.5)),
    ("P1_CHECK_REL_TOL", (1e-6, 1e-11)),
])
def test_the_comparison_constants_decide_no_verdict(monkeypatch, name, values):
    """The audit rows' evidence: the reach in d and the relative tolerance move
    no verdict, on the faulty statements and on the sound ones, from 0.7 to
    1.5 Å in d, at the fit's default reach (``P1_CHECK_DMIN_CAP``, 0.5 Å) and
    down to 0.25 Å, and across five decades in tolerance.  The reach is not free
    above that: the fcc type-I phase's first dropped line is at 1.97 Å, and
    the last assertion pins that a 2.0 Å bound would miss it."""
    for value in values:
        monkeypatch.setattr(validate, name, value)
        for build in (primitive_in_body_centred, fcc_type_one):
            assert validate_magnetic_phase(build()) == []
        with monkeypatch.context() as m:
            m.setattr(scattering, "lattice_allows_orbit",
                      _parent_centrings_on_the_representative)
            for build in (primitive_in_body_centred, fcc_type_one):
                assert _codes(validate_magnetic_phase(build())) == ["MAGNETIC_P1_MISMATCH"]
    if name == "P1_CHECK_DMIN":
        # the fit's reach: verdicts unchanged at the default cap and at
        # 0.25 Å, below it, where the validator's wavelength scales with d
        for reach in (validate.P1_CHECK_DMIN_CAP, 0.25):
            for build in (primitive_in_body_centred, fcc_type_one):
                assert validate_magnetic_phase(build(), dmin=reach) == []
            with monkeypatch.context() as m:
                m.setattr(scattering, "lattice_allows_orbit",
                          _parent_centrings_on_the_representative)
                for build in (primitive_in_body_centred, fcc_type_one):
                    found = validate_magnetic_phase(build(), dmin=reach)
                    assert _codes(found) == ["MAGNETIC_P1_MISMATCH"]
                    assert f"(to d = {reach:g} Å)" in found[0].message
        monkeypatch.setattr(validate, name, 2.0)
        with monkeypatch.context() as m:
            m.setattr(scattering, "lattice_allows_orbit",
                      _parent_centrings_on_the_representative)
            assert validate_magnetic_phase(fcc_type_one()) == []


def test_the_shells_partition_the_rows_and_move_no_verdict(monkeypatch):
    """The audit row's evidence for ``_SHELL_TERMS``: a budget forcing many
    shells lists the same reflections with the same intensities as one shell,
    each row once, and the verdicts do not move, at 0.25 Å, a reach below the
    default cap that the override gives."""
    cap = 0.25
    for build in (primitive_in_body_centred, fcc_type_one):
        phase = validate._comparable(build())
        one = validate._line_intensities(phase, cap)
        monkeypatch.setattr(validate, "_SHELL_TERMS", 400)
        edges = validate._shell_edges(phase, cap)
        assert len(edges) > 6
        many = validate._line_intensities(phase, cap, edges)
        monkeypatch.undo()
        order_one = np.lexsort(one[1].T)
        order_many = np.lexsort(many[1].T)
        assert np.array_equal(one[1][order_one], many[1][order_many])
        for a, b in zip(one[::2] + one[3:], many[::2] + many[3:]):
            np.testing.assert_allclose(b[order_many], a[order_one], rtol=1e-12, atol=0.0)
    monkeypatch.setattr(validate, "_SHELL_TERMS", 400)
    for build in (primitive_in_body_centred, fcc_type_one):
        assert validate_magnetic_phase(build(), dmin=cap) == []
    monkeypatch.setattr(scattering, "lattice_allows_orbit",
                        _parent_centrings_on_the_representative)
    for build in (primitive_in_body_centred, fcc_type_one):
        assert _codes(validate_magnetic_phase(build(), dmin=cap)) == ["MAGNETIC_P1_MISMATCH"]


# ----------------------------------------------------- MAGNETIC_SITES_OVERLAP


def test_an_orbit_listed_twice_overlaps():
    phase = primitive_in_body_centred()
    twice = phase.model_copy(update={"atoms": [_mn("M0"), _mn("M1")]})
    found = validate_magnetic_phase(twice)
    assert _codes(found) == ["MAGNETIC_SITES_OVERLAP"]
    (d,) = found
    assert d.level == "warning" and d.value == pytest.approx(0.0, abs=1e-9)
    assert d.where == ["phases.0.atoms.M0", "phases.0.atoms.M1"]


def split_fluorine(z: float, occ: tuple[float, float]) -> rx.Phase:
    """MnF₂ with its F stated as F1 on (x, x, 0) and F2 on (x, x, z), from a
    file read in a temporary directory, so a fixture needs no ``tmp_path``."""
    import pathlib
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        phase = _mnf2(pathlib.Path(tmp))
    f = phase.atoms[1]
    split = [f.model_copy(update={"occ": f.occ.model_copy(update={"value": occ[0]})}),
             f.model_copy(update={"label": "F2",
                                  "occ": f.occ.model_copy(update={"value": occ[1]}),
                                  "z": f.z.model_copy(update={"value": z})})]
    return phase.model_copy(update={"atoms": [phase.atoms[0], *split]})


def test_a_split_site_of_one_atom_is_silent():
    """F split into two halves 0.17 Å apart, occupancies 0.5 + 0.5: one atom
    over two positions, not two atoms; F2's own mirror image is 0.33 Å away,
    past the distance."""
    assert validate_magnetic_phase(split_fluorine(0.05, (0.5, 0.5))) == []


def test_the_same_split_at_full_occupancy_is_two_atoms_on_one_point():
    (d,) = validate_magnetic_phase(split_fluorine(0.05, (1.0, 1.0)))
    assert d.code == "MAGNETIC_SITES_OVERLAP" and 0.16 < d.value < 0.17
    assert d.where == ["phases.0.atoms.F1", "phases.0.atoms.F2"]


def test_three_halves_within_a_tenth_of_an_angstrom_overlap():
    """F1 at z = 0 and F2's two images at z = ±0.02, each at occupancy 0.5:
    every pair sums to 1 and passes, and the three together hold 1.5 atoms
    within 0.07 Å.  The pairwise test alone was silent here."""
    (d,) = validate_magnetic_phase(split_fluorine(0.02, (0.5, 0.5)))
    assert d.code == "MAGNETIC_SITES_OVERLAP" and "1.5" in d.message


def test_a_site_beside_its_special_position_overlaps_its_own_image(tmp_path):
    """One full atom 0.03 Å off the inversion centre (0, ½, 0): there is no copy
    to remove and no second site to share with, so the suggestion also names the
    special position (review of #2103, round 6)."""
    phase = _mnf2(tmp_path)
    oxygen = rx.Atom(label="O1", species="O", x=Parameter(value=0.0),
                     y=Parameter(value=0.5), z=Parameter(value=0.03 / 3.3099),
                     occ=Parameter(value=1.0), biso=Parameter(value=0.4))
    (d,) = validate_magnetic_phase(
        phase.model_copy(update={"atoms": [*phase.atoms, oxygen]}))
    assert d.code == "MAGNETIC_SITES_OVERLAP" and d.where == ["phases.0.atoms.O1"]
    assert d.value == pytest.approx(0.06)
    assert "belongs on the special position beside it" in d.suggestion


def test_the_overlap_names_where_in_the_structure(tmp_path):
    phase = primitive_in_body_centred()
    twice = phase.model_copy(update={"atoms": [_mn("M0"), _mn("M1")]})
    (d,) = validate_magnetic_phase(twice, prefix="phases.2")
    assert d.where == ["phases.2.atoms.M0", "phases.2.atoms.M1"]


# ------------------------------------------------------------- the likely misuse


def test_a_phase_with_no_moment_has_nothing_to_check():
    """The empty list is "nothing checked", which the docstring says; it is
    not a verdict on a magnetic structure."""
    phase = primitive_in_body_centred()
    bare = phase.model_copy(update={"atoms": [
        a.model_copy(update={"moment": None}) for a in phase.atoms]})
    assert validate_magnetic_phase(bare) == []
    assert validate_magnetic_phase(
        bare.model_copy(update={"magnetic_symmetry": None})) == []


@pytest.mark.parametrize("update", [
    {"b": float(np.float32(4.8734))}, {"b": 4.8734 * (1 + 9e-6)},
    {"gamma": 90.0005}, {"alpha": 90.0005, "beta": 89.9995}])
def test_a_cell_a_rounding_step_off_its_group_is_no_mismatch(tmp_path, update):
    """The parameter table takes a tied length 1e-5 off and a fixed angle 1e-3°
    off, and fits the phase; P 1 ties nothing, so a list on the stored
    numbers splits every such line and read as an error of 50 %, which
    ``Refinement`` refuses with no opt-out.  A binary float32 length is enough."""
    phase = _mnf2(tmp_path)
    cell = phase.cell.model_copy(update={
        k: Parameter(value=v) for k, v in update.items()})
    phase = phase.model_copy(update={"cell": cell})
    assert validate_magnetic_phase(phase) == []
    rx.Refinement(rx.Structure(phases=[phase]),
                  rx.Instrument.constant_wavelength_neutron(1.5))
    assert phase.cell.lengths_angles() == cell.lengths_angles()


@pytest.mark.parametrize("angle", ["alpha", "beta", "gamma"])
def test_a_parent_cell_a_rounding_step_off_its_group_is_no_mismatch(angle):
    """A supercell child takes its cell from its parent's, so a parent angle in
    the table's band carries into the child, whose P 1 list then split its
    lines: an error of the whole strongest line on a phase a fit takes."""
    from tests.test_magnetic_supercell_carrier import HALF_A_HALF_C, _child, pbcm_parent

    parent = pbcm_parent()
    parent = parent.model_copy(update={"cell": parent.cell.model_copy(update={
        angle: Parameter(value=90.0005)})})
    child = _child(parent, HALF_A_HALF_C)
    before = child.model_dump()
    assert validate_magnetic_phase(child) == []
    rx.Refinement(rx.Structure(phases=[child]),
                  rx.Instrument.constant_wavelength_neutron(1.5))
    assert child.model_dump() == before


def test_a_rounded_parent_cell_does_not_hide_a_fault_or_an_edited_child(monkeypatch):
    """The positive arms: a planted fault still fires, and a child cell that is
    not its parent's is still the parameter table's refusal."""
    from tests.test_magnetic_supercell_carrier import HALF_A_HALF_C, _child, pbcm_parent

    parent = pbcm_parent()
    child = _child(parent.model_copy(update={"cell": parent.cell.model_copy(update={
        "alpha": Parameter(value=90.0005)})}), HALF_A_HALF_C)
    edited = child.model_copy(update={"cell": child.cell.model_copy(update={
        "a": Parameter(value=child.cell.a.value * 1.001)})})
    with pytest.raises(ValueError, match="parent's cell and strains"):
        validate_magnetic_phase(edited)
    from rietx.crystallography.magnetic import validate

    real = validate._line_intensities

    def one_per_cent_strong(phase, *args):
        d, hkl, nuclear, magnetic = real(phase, *args)
        return d, hkl, nuclear, magnetic * (1.0 if phase.space_group == "P 1" else 1.01)

    monkeypatch.setattr(validate, "_line_intensities", one_per_cent_strong)
    assert _codes(validate_magnetic_phase(child)) == ["MAGNETIC_P1_MISMATCH"]


def test_a_rounded_cell_does_not_hide_a_fault(tmp_path, m1_planted):
    """The positive arm of the case above: the planted fault still fires."""
    phase = primitive_in_body_centred()
    cell = phase.cell.model_copy(update={"b": Parameter(value=3.0 * (1 + 5e-6))})
    assert _codes(validate_magnetic_phase(phase.model_copy(update={"cell": cell}))
                  ) == ["MAGNETIC_P1_MISMATCH"]


ANISO = """loop_
_atom_site_aniso_label
_atom_site_aniso_U_11
_atom_site_aniso_U_22
_atom_site_aniso_U_33
_atom_site_aniso_U_12
_atom_site_aniso_U_13
_atom_site_aniso_U_23
F1 0.010 0.014 0.012 0.002 0 0
"""


@pytest.mark.parametrize(("text", "says"), [
    (MNF2.replace("_length_b 4.8734", "_length_b 4.8736"), "ties cell.b to a"),
    (MNF2 + ANISO, "anisotropic tensor of 'F1'"),
    (MNF2.replace("F1 F 0.305", "F1 Vac 0.305"), "species from 'Vac'")])
def test_a_phase_the_model_refuses_still_reads_into_a_list(tmp_path, text, says):
    """Asking for diagnostics must not decide whether a file reads (review of
    #2103, item 4), whatever the forward model's reason to refuse the phase;
    the list carries that reason, and the phase is the one read without it."""
    path = tmp_path / "s.mcif"
    path.write_text(text, encoding="utf-8")
    kw = {"moment_ions": {"Mn1": "Mn2+"}, "aniso": True}
    found: list = []
    assert (rx.Structure.from_cif(path, diagnostics=found, **kw)
            == rx.Structure.from_cif(path, **kw))
    (d,) = [d for d in found if d.code.startswith("MAGNETIC_")]
    assert d.code == "MAGNETIC_P1_CHECK_SKIPPED" and d.level == "info"
    assert says in d.message and "were not run" in d.message
