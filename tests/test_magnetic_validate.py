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

import gemmi
import numpy as np
import pytest

import rietx as rx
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


def test_a_fit_of_a_phase_in_error_is_refused(m1_planted):
    """``Refinement.__init__`` refuses it (settled 2026-11-01, ruled by Mike
    2026-12-08): its ``predict()`` disagrees with the same structure in P 1.
    The refusal names one action, not to fit, and offers no fit of the P 1
    restatement, which holds every parameter (ruled by Mike, 2026-12-10)."""
    structure = rx.Structure(phases=[primitive_in_body_centred()])
    with pytest.raises(ValueError, match="Refinement refuses phase 'bct'") as caught:
        rx.Refinement(structure, _instrument())
    message = str(caught.value)
    assert "Do not fit or export this phase until the cause is found" in message
    assert "restate_in_p1() gives the every-atom list to compare by hand" in message
    assert "instead" not in message
    assert message.rstrip().endswith("https://github.com/yue-here/rietx/issues.")


def test_a_fit_of_a_consistent_phase_is_not_refused():
    structure = rx.Structure(phases=[primitive_in_body_centred(), fcc_type_one()])
    rx.Refinement(structure, _instrument())


@pytest.mark.parametrize(("name", "values"), [
    ("P1_CHECK_DMIN", (0.7, 1.5)),
    ("P1_CHECK_REL_TOL", (1e-6, 1e-11)),
])
def test_the_comparison_constants_decide_no_verdict(monkeypatch, name, values):
    """The audit rows' evidence: the reach in d and the relative tolerance move
    no verdict, on the faulty statements and on the sound ones, from 0.7 to
    1.5 Å in d and across five decades in tolerance.  The reach is not free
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
        monkeypatch.setattr(validate, name, 2.0)
        with monkeypatch.context() as m:
            m.setattr(scattering, "lattice_allows_orbit",
                      _parent_centrings_on_the_representative)
            assert validate_magnetic_phase(fcc_type_one()) == []


# ----------------------------------------------------- MAGNETIC_SITES_OVERLAP


def test_an_orbit_listed_twice_overlaps():
    phase = primitive_in_body_centred()
    twice = phase.model_copy(update={"atoms": [_mn("M0"), _mn("M1")]})
    found = validate_magnetic_phase(twice)
    assert _codes(found) == ["MAGNETIC_SITES_OVERLAP"]
    (d,) = found
    assert d.level == "warning" and d.value == pytest.approx(0.0, abs=1e-9)
    assert d.where == ["phases.0.atoms.0", "phases.0.atoms.1"]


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
    assert d.where == ["phases.0.atoms.1", "phases.0.atoms.2"]


def test_three_halves_within_a_tenth_of_an_angstrom_overlap():
    """F1 at z = 0 and F2's two images at z = ±0.02, each at occupancy 0.5:
    every pair sums to 1 and passes, and the three together hold 1.5 atoms
    within 0.07 Å.  The pairwise test alone was silent here."""
    (d,) = validate_magnetic_phase(split_fluorine(0.02, (0.5, 0.5)))
    assert d.code == "MAGNETIC_SITES_OVERLAP" and "1.5" in d.message


def test_the_overlap_names_where_in_the_structure(tmp_path):
    phase = primitive_in_body_centred()
    twice = phase.model_copy(update={"atoms": [_mn("M0"), _mn("M1")]})
    (d,) = validate_magnetic_phase(twice, prefix="phases.2")
    assert d.where == ["phases.2.atoms.0", "phases.2.atoms.1"]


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
