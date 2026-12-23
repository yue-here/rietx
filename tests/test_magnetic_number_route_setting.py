"""A magnetic group typed as a number: what its stored setting says, and the
nine numbers that are refused.

``MagneticSymmetry.setting`` is magCIF's
``_space_group_magn.transform_BNS_Pp_abc``, the (P,p) from the setting the
operators are in to the BNS reference setting, and the writer puts it in the
file.  A number resolves through spglib's database, so the stored value is
right only where the database's default setting *is* the reference setting.

**The reference value is a published table, not the database.**  The rows
below are quoted from Campbell, Stokes, Perez-Mato & Rodríguez-Carvajal
(2022), "Introducing a unified magnetic space-group symbol", *Acta Cryst.*
A**78**, 99-106, supporting information Table S3 (columns ``MSG_BNS_num``,
``MSG_UNI_symb`` and ``MSG_generators``), character for character.  Each
row's generators are closed into a group here, by a parser and a product
written in this file, and compared with the operator strings the number
route stores.  Nothing on the expected side reads spglib, which is the
library the code under test reads: a test that asks the database on both
sides passes whatever setting it serves.

Run over all 1651 rows of that table (not repeated here; 38 rows are), the
database's default setting equals the published generators for 1424 groups
and differs for 227, in two classes:

* **218** groups built on one of the 24 space groups that have two origin
  choices.  The database serves origin choice 1; the table has choice 2.
* **9** orthorhombic groups (BNS 16.3, 27.80, 32.137, 34.158, 35.167,
  37.182, 42.221, 43.226, 44.231) whose database operators are the table's
  generators with two axes exchanged.

For the 218 the number is accepted and no transform is stated.  For the nine
the number is **refused**: the two settings are different magnetic structures
for a moment typed on the crystal axes, and both are symmetries of the same
nuclear structure, so nothing downstream can tell which was meant.  The
refusal names both settings; each is stated by its operator list, and those
two lists are what the tests below hold against the table.

The structure-symmetry check cannot tell either class from the reference
setting, because both settings are symmetries of a structure written in
them.  Only the comparison with the published generators can fail.
"""

from __future__ import annotations

import re
from fractions import Fraction

import pytest

import rietx as rx
from rietx.crystallography.cif import structure_to_cif
from rietx.crystallography.magnetic.operators import magnetic_group
from rietx.schemas.structure import Atom, Cell, MagneticSymmetry, Phase

IDENTITY_TRANSFORM = "a,b,c;0,0,0"

# Campbell et al. (2022) SI Table S3: BNS number -> (UNI symbol, generators).
#: Five of the 1424 groups whose database setting is the published one: a
#: monoclinic and a rhombohedral type-IV group, an orthorhombic and a
#: tetragonal type-III group, and 27.81, the next row after one of the nine.
CONTROLS = {
    "15.90": ("C2/c.1'_c[C2/m]",
              "(x+1/2,y+1/2,z);(-x,y,-z+1/2);(x,-y,z+1/2);(x,y,z+1/2)'"),
    "27.81": ("Pc'c'2", "(-x,y,z+1/2)';(x,-y,z+1/2)';(-x,-y,z)"),
    "62.448": ("Pn'ma'", "(-x+1/2,y+1/2,z+1/2)';(x,-y+1/2,z);(x+1/2,y,-z+1/2)'"),
    "136.499": ("P4_2'/mnm'",
                "(-y+1/2,x+1/2,z+1/2)';(x,y,-z);(-x+1/2,y+1/2,z+1/2);(y,x,z)'"),
    "167.108": ("R-3c.1'_c[R-3m]",
                "(x+2/3,y+1/3,z+1/3);(y,-x+y,-z);(x,x-y,z+1/2);(x,y,z+1/2)'"),
}

#: One group from each of the 24 space groups with two origin choices, of all
#: four types.  The published generators are in origin choice 2.
TWO_ORIGIN = {
    "48.259": ("Pn'nn", "(-x,y+1/2,z+1/2)';(x+1/2,-y,z+1/2);(x+1/2,y+1/2,-z)"),
    "50.284": ("Pban.1'_a[Pbmb]",
               "(-x,y+1/2,z);(x+1/2,-y,z);(x+1/2,y+1/2,-z);(x+1/2,y,z)'"),
    "59.405": ("Pmmn.1", "(-x+1/2,y,z);(x,-y+1/2,z);(x+1/2,y+1/2,-z)"),
    "68.512": ("Ccca.1'",
               "(x+1/2,y+1/2,z);(-x+1/2,y,z+1/2);(x+1/2,-y+1/2,z+1/2);"
               "(x+1/2,y,-z);(x,y,z)'"),
    "70.529": ("Fd'dd",
               "(x+1/2,y+1/2,z);(x+1/2,y,z+1/2);(-x,y+1/4,z+1/4)';"
               "(x+1/4,-y,z+1/4);(x+1/4,y+1/4,-z)"),
    "85.64": ("P4/n.1'_c[P4/n]", "(-y+1/2,x,z);(x+1/2,y+1/2,-z);(x,y,z+1/2)'"),
    "86.67": ("P4_2/n.1", "(-y,x+1/2,z+1/2);(x+1/2,y+1/2,-z)"),
    "88.82": ("I4_1/a.1'",
              "(x+1/2,y+1/2,z+1/2);(-y+3/4,x+1/4,z+1/4);(x,y+1/2,-z);(x,y,z)'"),
    "125.365": ("P4/n'bm",
                "(-y+1/2,x,z);(x+1/2,y+1/2,-z)';(-x,y+1/2,z);(y+1/2,x+1/2,z)"),
    "126.384": ("P4/nnc.1'_c[P4/nbm]",
                "(-y+1/2,x,z);(x+1/2,y+1/2,-z);(-x,y+1/2,z+1/2);"
                "(y+1/2,x+1/2,z+1/2);(x,y,z+1/2)'"),
    "129.411": ("P4/nmm.1", "(-y+1/2,x,z);(x+1/2,y+1/2,-z);(-x+1/2,y,z);(y,x,z)"),
    "130.424": ("P4/ncc.1'",
                "(-y+1/2,x,z);(x+1/2,y+1/2,-z);(-x+1/2,y,z+1/2);(y,x,z+1/2);"
                "(x,y,z)'"),
    "133.461": ("P4_2/n'bc",
                "(-y+1/2,x,z+1/2);(x+1/2,y+1/2,-z)';(-x,y+1/2,z);"
                "(y+1/2,x+1/2,z+1/2)"),
    "134.480": ("P4_2/nnm.1'_c[P4/nbm]",
                "(-y+1/2,x,z+1/2);(x+1/2,y+1/2,-z);(-x,y+1/2,z+1/2);"
                "(y+1/2,x+1/2,z);(x,y,z+1/2)'"),
    "137.507": ("P4_2/nmc.1",
                "(-y+1/2,x,z+1/2);(x+1/2,y+1/2,-z);(-x+1/2,y,z);(y,x,z+1/2)"),
    "138.520": ("P4_2/ncm.1'",
                "(-y+1/2,x,z+1/2);(x+1/2,y+1/2,-z);(-x+1/2,y,z+1/2);(y,x,z);"
                "(x,y,z)'"),
    "141.553": ("I4_1/a'md",
                "(x+1/2,y+1/2,z+1/2);(-y+1/4,x+3/4,z+1/4);(x,y+1/2,-z)';"
                "(-x,y,z);(y+3/4,x+3/4,z+1/4)"),
    "142.570": ("I4_1/acd.1'_c[rP4_2/nnm]",
                "(x+1/2,y+1/2,z+1/2);(-y+1/4,x+3/4,z+1/4);(x,y+1/2,-z);"
                "(-x,y,z+1/2);(y+1/4,x+1/4,z+1/4);(x,y,z+1/2)'"),
    "201.18": ("Pn-3.1", "(x+1/2,y+1/2,-z);(-z,-x,-y)"),
    "203.27": ("Fd-3.1'", "(x+1/2,y+1/2,z);(x+1/4,y+1/4,-z);(-z,-x,-y);(x,y,z)'"),
    "222.100": ("Pn'-3'n", "(x+1/2,y+1/2,-z)';(-z,-x,-y)';(y+1/2,x+1/2,z+1/2)"),
    "224.115": ("Pn-3m.1'_I[Im-3m]",
                "(x+1/2,y+1/2,-z);(-z,-x,-y);(y,x,z);(x+1/2,y+1/2,z+1/2)'"),
    "227.131": ("Fd-3m'", "(x+1/2,y+1/2,z);(x+1/4,y+1/4,-z);(-z,-x,-y);(y,x,z)'"),
    "228.135": ("Fd-3c.1'",
                "(x+1/2,y+1/2,z);(x+1/4,y+1/4,-z);(-z,-x,-y);"
                "(y+1/2,x+1/2,z+1/2);(x,y,z)'"),
}

#: The nine, each with the pair of axes whose exchange carries the database's
#: operators onto the published generators (measured, not published).
AXES_EXCHANGED = {
    "16.3": ("P2'2'2", "(x,-y,-z)';(-x,y,-z)';(-x,-y,z)", (1, 2)),
    "27.80": ("Pc'c2'", "(-x,y,z+1/2)';(x,-y,z+1/2);(-x,-y,z)'", (0, 1)),
    "32.137": ("Pb'a2'", "(-x+1/2,y+1/2,z)';(x+1/2,-y+1/2,z);(-x,-y,z)'", (0, 1)),
    "34.158": ("Pn'n2'",
               "(-x+1/2,y+1/2,z+1/2)';(x+1/2,-y+1/2,z+1/2);(-x,-y,z)'", (0, 1)),
    "35.167": ("Cm'm2'", "(x+1/2,y+1/2,z);(-x,y,z)';(x,-y,z);(-x,-y,z)'", (0, 1)),
    "37.182": ("Cc'c2'",
               "(x+1/2,y+1/2,z);(-x,y,z+1/2)';(x,-y,z+1/2);(-x,-y,z)'", (0, 1)),
    "42.221": ("Fm'm2'",
               "(x+1/2,y+1/2,z);(x+1/2,y,z+1/2);(-x,y,z)';(x,-y,z);(-x,-y,z)'",
               (0, 1)),
    "43.226": ("Fd'd2'",
               "(x+1/2,y+1/2,z);(x+1/2,y,z+1/2);(-x+1/4,y+1/4,z+1/4)';"
               "(x+1/4,-y+1/4,z+1/4);(-x,-y,z)'", (0, 1)),
    "44.231": ("Im'm2'",
               "(x+1/2,y+1/2,z+1/2);(-x,y,z)';(x,-y,z);(-x,-y,z)'", (0, 1)),
}

NOT_THE_REFERENCE_SETTING = {
    **TWO_ORIGIN, **{k: v[:2] for k, v in AXES_EXCHANGED.items()}}

#: The other two numbers that name each of the nine.  The serial (UNI) number
#: is the row's position in Table S3, which lists the 1651 groups in that
#: order (27.80 is its 178th row).  The OG number is the ``OG_MSG_num``
#: column of the same paper's Table S2, quoted.
OTHER_NUMBERS = {
    "16.3": (101, "16.3.101"), "27.80": (178, "27.3.180"),
    "32.137": (235, "32.3.221"), "34.158": (256, "34.3.233"),
    "35.167": (265, "35.3.238"), "37.182": (280, "37.3.260"),
    "42.221": (319, "42.3.311"), "43.226": (324, "43.3.322"),
    "44.231": (329, "44.3.326"),
}

#: magCIF's (P,p) for the exchange of each pair of axes.
EXCHANGE = {(0, 1): "b,a,c;0,0,0", (1, 2): "a,c,b;0,0,0", (0, 2): "c,b,a;0,0,0"}

_ONE = ((1, 0, 0), (0, 1, 0), (0, 0, 1))


# ---------------------------------------------------------------------------
# a parser and a group product of this file's own
# ---------------------------------------------------------------------------
def _operation(xyz: str, time_reversal: int):
    """(rotation, translation mod 1, time-reversal sign) of one xyz triplet."""
    rotation = [[0, 0, 0] for _ in range(3)]
    shift = [Fraction(0)] * 3
    parts = xyz.split(",")
    assert len(parts) == 3, xyz
    for row, part in enumerate(parts):
        for sign, token in re.findall(r"([+-]?)(\d+/\d+|\d+|[xyz])", part):
            s = -1 if sign == "-" else 1
            if token in "xyz":
                rotation[row]["xyz".index(token)] = s
            else:
                shift[row] += s * Fraction(token)
    return (tuple(map(tuple, rotation)), tuple(v % 1 for v in shift),
            time_reversal)


def _published(generators: str):
    """A Table S3 generator list, ``(…);(…)'``: a prime is time reversal."""
    out = []
    for item in generators.split(";"):
        primed = item.endswith("'")
        out.append(_operation(item.rstrip("'").strip("()"), -1 if primed else 1))
    return out


def _stored(symmetry: MagneticSymmetry):
    """The magCIF strings a ``MagneticSymmetry`` stores, ``x,y,z,+1``."""
    out = []
    for text in [*symmetry.operations, *symmetry.centerings]:
        xyz, sign = text.rsplit(",", 1)
        out.append(_operation(xyz, int(sign)))
    return out


def _product(a, b):
    (ra, ta, ea), (rb, tb, eb) = a, b
    rotation = tuple(tuple(sum(ra[i][k] * rb[k][j] for k in range(3))
                           for j in range(3)) for i in range(3))
    shift = tuple((sum(ra[i][k] * tb[k] for k in range(3)) + ta[i]) % 1
                  for i in range(3))
    return rotation, shift, ea * eb


def _closure(generators) -> frozenset:
    """The group the generators span, modulo lattice translations."""
    identity = (_ONE, (Fraction(0),) * 3, 1)
    group, frontier = {identity}, [identity]
    while frontier:
        fresh = []
        for g in frontier:
            for h in generators:
                product = _product(g, h)
                if product not in group:
                    group.add(product)
                    fresh.append(product)
        frontier = fresh
        assert len(group) <= 192 * 2 * 4, "the generators do not close"
    return frozenset(group)


def _axes_exchanged(group, i: int, j: int) -> frozenset:
    """The same group with basis vectors ``i`` and ``j`` exchanged."""
    order = list(range(3))
    order[i], order[j] = j, i
    return frozenset(
        (tuple(tuple(r[order[a]][order[b]] for b in range(3)) for a in range(3)),
         tuple(t[order[a]] for a in range(3)), e) for r, t, e in group)


def _determinant(r) -> int:
    return (r[0][0] * (r[1][1] * r[2][2] - r[1][2] * r[2][1])
            - r[0][1] * (r[1][0] * r[2][2] - r[1][2] * r[2][0])
            + r[0][2] * (r[1][0] * r[2][1] - r[1][1] * r[2][0]))


def _moment_images(group, moment) -> set:
    """Images of an axial vector under every operation but the identity:
    m' = ε·det(R)·R·m (Campbell et al. 2022, § 2.2).  Orthorhombic groups
    only: the integer rotation is then the crystal-axis action."""
    out = set()
    for r, t, e in group:
        if r == _ONE and e == 1:
            continue
        sign = e * _determinant(r)
        out.add(tuple(round(sign * sum(r[i][k] * moment[k] for k in range(3)), 9)
                      for i in range(3)))
    return out


def _by_operator_list(bns: str, transform: str | None = None) -> MagneticSymmetry:
    """One of the nine stated the way the refusal says to: the database's
    operator list, or that list with two axes exchanged."""
    group = magnetic_group(bns)
    if transform is not None:
        group = group.transformed(transform)
    operations, centerings = group.xyz_strings()
    return MagneticSymmetry(operations=list(operations),
                            centerings=list(centerings), bns_number=bns)


def _refusal(spec) -> str:
    with pytest.raises(ValueError) as caught:
        MagneticSymmetry.model_validate(spec)
    return str(caught.value)


def _phase(bns: str) -> Phase:
    """A phase whose magnetic group is typed as a BNS number.  One atom at a
    general position and no moment: the writer needs a phase, not a physical
    structure, and the cell is one every group here admits."""
    def p(v):
        return rx.Parameter(value=v)

    hexagonal = bns.startswith("167.")
    cell = Cell(a=p(5.0), b=p(5.0), c=p(5.0), alpha=p(90.0), beta=p(90.0),
                gamma=p(120.0 if hexagonal else 90.0))
    return Phase(name=f"BNS {bns}", space_group="P 1", cell=cell,
                 atoms=[Atom(label="X1", species="Fe", x=p(0.11), y=p(0.23),
                             z=p(0.37), biso=p(0.3))],
                 magnetic_symmetry=bns)


def _written_transform(tmp_path, phase: Phase) -> list[str]:
    path = tmp_path / "phase.mcif"
    structure_to_cif(rx.Structure(phases=[phase]), str(path))
    text = path.read_text(encoding="utf-8")
    assert "_space_group_symop_magn_operation.xyz" in text  # a magCIF was written
    return [line.split(None, 1)[1].strip().strip("'\"")
            for line in text.splitlines()
            if line.startswith("_space_group_magn.transform_BNS_Pp_abc")]


# ---------------------------------------------------------------------------
# the table as quoted
# ---------------------------------------------------------------------------
def test_the_quoted_rows_are_the_38_the_docstring_names():
    assert len(CONTROLS) == 5
    assert len(TWO_ORIGIN) == 24
    assert len({bns.split(".")[0] for bns in TWO_ORIGIN}) == 24  # one a family
    assert len(AXES_EXCHANGED) == 9
    assert len({**CONTROLS, **NOT_THE_REFERENCE_SETTING}) == 38


def test_the_parser_reads_a_prime_as_time_reversal_and_closes_a_group():
    """The helpers' own arm: Pn'ma' (BNS 62.448) has eight operations, four of
    them primed, and the identity is not one of the primed four."""
    group = _closure(_published(CONTROLS["62.448"][1]))
    assert len(group) == 8
    assert sum(1 for _, _, e in group if e == -1) == 4
    assert (_ONE, (Fraction(0),) * 3, 1) in group
    assert (_ONE, (Fraction(0),) * 3, -1) not in group


# ---------------------------------------------------------------------------
# what the number route stores
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("bns", sorted(CONTROLS))
def test_a_group_in_the_reference_setting_stores_the_identity(bns, tmp_path):
    """Where the database's setting is the published one, the identity
    transform is a true statement, and it is stored and written."""
    symmetry = MagneticSymmetry.model_validate(bns)
    assert _closure(_stored(symmetry)) == _closure(_published(CONTROLS[bns][1]))
    assert symmetry.setting == IDENTITY_TRANSFORM
    assert _written_transform(tmp_path, _phase(bns)) == [IDENTITY_TRANSFORM]


@pytest.mark.parametrize("bns", sorted(TWO_ORIGIN))
def test_a_group_in_another_origin_states_no_identity_transform(bns, tmp_path):
    """One group from each two-origin family: the number is accepted, the
    stored operators are not the published generators' group, so the identity
    is not their transform to the reference setting.  No transform was
    computed, so none is stored and none is written.

    The first assertion is the classification's own guard: if a later
    database serves one of these in the published setting, this fails and the
    class it was filed under is stale."""
    symmetry = MagneticSymmetry.model_validate(bns)
    published = _closure(_published(TWO_ORIGIN[bns][1]))
    assert _closure(_stored(symmetry)) != published
    assert symmetry.setting != IDENTITY_TRANSFORM
    assert symmetry.setting is None
    assert _written_transform(tmp_path, _phase(bns)) == []


# ---------------------------------------------------------------------------
# the nine: a number is refused, an operator list states either setting
# ---------------------------------------------------------------------------
def _routes():
    for bns in sorted(AXES_EXCHANGED):
        serial, og = OTHER_NUMBERS[bns]
        yield pytest.param(bns, bns, id=f"{bns}-BNS")
        yield pytest.param(bns, og, id=f"{bns}-OG")
        yield pytest.param(bns, serial, id=f"{bns}-serial")
    # a serial number typed as a string, and a BNS number with spaces round it
    yield pytest.param("27.80", "178", id="27.80-serial-string")
    yield pytest.param("27.80", " 27.80 ", id="27.80-BNS-spaced")


@pytest.mark.parametrize("bns, spec", _routes())
def test_a_number_naming_one_of_the_nine_is_refused_naming_both_settings(bns, spec):
    """Each of the three numbers that name the group, and the text: the group
    and its symbol, the citation, both operator lists as the table and the
    database have them, and the call that states each."""
    symbol, generators, pair = AXES_EXCHANGED[bns]
    message = _refusal(spec)
    assert f"magnetic_symmetry={spec!r} names BNS {bns} ({symbol};" in message
    assert "Campbell, Stokes, Perez-Mato & Rodríguez-Carvajal 2022" in message
    assert "Table S3" in message
    assert f"with {'abc'[pair[0]]} and {'abc'[pair[1]]} exchanged" in message
    assert f"g.transformed({EXCHANGE[pair]!r})" in message
    assert f"magnetic_group({bns!r})" in message
    assert "MagneticSymmetry(operations=" in message
    _assert_the_two_quoted_lists_are_the_two_settings(bns, message)


#: An operator list as a text quotes it: ``-x,-y,z,-1; -x,y,z+1/2,+1; …``.
_QUOTED_LIST = r"((?:[-+xyz0-9/]+,){3}[-+]1(?:; (?:[-+xyz0-9/]+,){3}[-+]1)*)"


def _assert_the_two_quoted_lists_are_the_two_settings(bns: str, message: str):
    """The text quotes two operator lists, the published setting's first:
    each closes, with the centring, into that setting's group as the table
    gives it (the database's being the table's with two axes exchanged)."""
    _, generators, pair = AXES_EXCHANGED[bns]
    quoted = re.findall(r"(?:operations|exchanged:|setting:) " + _QUOTED_LIST,
                        message)
    assert len(quoted) == 2, message
    published_text, database_text = (
        [_operation(*_split(item)) for item in text.split("; ")] for text in quoted)
    centring = _stored(_by_operator_list(bns))[len(database_text):]
    published = _closure(_published(generators))
    assert _closure(published_text + centring) == published
    assert _closure(database_text + centring) == _axes_exchanged(published, *pair)
    assert _closure(database_text + centring) != published


def _split(item: str):
    xyz, sign = item.rsplit(",", 1)
    return xyz, int(sign)


@pytest.mark.parametrize("bns", sorted(AXES_EXCHANGED))
def test_the_refusal_reaches_a_phase_typed_with_the_number(bns):
    """The route a user takes: ``Phase(magnetic_symmetry="27.80")``."""
    with pytest.raises(ValueError, match="does not say which of two settings"):
        _phase(bns)


@pytest.mark.parametrize("spec", [
    *sorted(CONTROLS), *sorted(TWO_ORIGIN),
    # the groups next to the nine by serial and by BNS number
    100, 102, 177, 179, "27.78", "27.79", "27.81", "27.82", "16.1", "16.4",
    "136.5.1156", "27.4.181"])
def test_no_other_number_is_refused(spec):
    """The five controls, one group from each two-origin family, and the
    nine's neighbours: a number still resolves."""
    assert MagneticSymmetry.model_validate(spec).operations


def test_the_refusal_is_the_nine_and_no_other_of_the_1651():
    """Every serial number, counted: nine refused, 1642 resolved."""
    from rietx.crystallography.magnetic.operators import N_MAGNETIC_SPACE_GROUPS

    refused = []
    for serial in range(1, N_MAGNETIC_SPACE_GROUPS + 1):
        try:
            MagneticSymmetry.model_validate(serial)
        except ValueError:
            refused.append(serial)
    assert refused == sorted(serial for serial, _ in OTHER_NUMBERS.values())


@pytest.mark.parametrize("bns", sorted(AXES_EXCHANGED))
def test_an_operator_list_states_either_setting_of_the_nine(bns, tmp_path):
    """The two forms the refusal names, held against the table.

    ``magnetic_group(bns)`` is the database's setting: the published
    generators with two axes exchanged, and with no other pair.  Transformed
    by that exchange it **is** the published generators' group.  A change of
    what the database serves for one of the nine cannot land without failing
    here.  Neither form is refused, and neither states a transform nobody
    gave it."""
    _, generators, (i, j) = AXES_EXCHANGED[bns]
    published = _closure(_published(generators))
    database = _by_operator_list(bns)
    stored = _closure(_stored(database))
    assert len(stored) == len(published)
    assert stored != published
    assert _axes_exchanged(stored, i, j) == published
    others = [pair for pair in ((0, 1), (0, 2), (1, 2)) if pair != (i, j)]
    assert all(_axes_exchanged(stored, *pair) != published for pair in others)

    reference = _by_operator_list(bns, EXCHANGE[(i, j)])
    assert _closure(_stored(reference)) == published
    assert set(reference.centerings) == set(database.centerings)
    assert database.setting is None and reference.setting is None
    phase = _phase("136.499").model_copy(update={"magnetic_symmetry": reference})
    assert _written_transform(tmp_path, phase) == []


@pytest.mark.parametrize("bns", sorted(AXES_EXCHANGED))
def test_no_database_setting_on_offer_is_the_published_one(bns):
    """Why the refusal does not point at ``database_settings``: none of the
    settings it lists for one of the nine is the table's."""
    from rietx.crystallography.magnetic.operators import database_settings

    published = _closure(_published(AXES_EXCHANGED[bns][1]))
    for setting in database_settings(bns):
        operations, centerings = magnetic_group(
            bns, hall_number=setting.hall_number).xyz_strings()
        listed = MagneticSymmetry(operations=list(operations),
                                  centerings=list(centerings))
        assert _closure(_stored(listed)) != published, setting


def test_a_typed_moment_is_a_different_structure_in_the_two_settings_of_27_80():
    """Why the nine are refused: a moment typed on the crystal axes has
    different images under the database's operators and under the published
    generators of Pc'c2' (BNS 27.80).  Both operator sets are symmetries of a
    P c c 2 structure, so the structure-symmetry check passes either.

    Held on the two operator-list forms, so a later change that swaps the
    axes of either in silence fails here: the database form's images are the
    first set, and the transformed form's are the table's."""
    moment = (1.0, 0.3, 0.2)
    database = _closure(_stored(_by_operator_list("27.80")))
    reference = _closure(_stored(_by_operator_list("27.80", "b,a,c;0,0,0")))
    published = _closure(_published(AXES_EXCHANGED["27.80"][1]))
    assert _moment_images(database, moment) == {
        (1.0, -0.3, -0.2), (1.0, -0.3, 0.2), (1.0, 0.3, -0.2)}
    assert _moment_images(published, moment) == {
        (-1.0, 0.3, -0.2), (-1.0, 0.3, 0.2), (1.0, 0.3, -0.2)}
    assert _moment_images(reference, moment) == _moment_images(published, moment)


def test_a_saved_structure_that_typed_the_number_still_opens():
    """What a structure saved before the refusal holds is the operator list
    with the number beside it as metadata, so loading it resolves nothing and
    is not refused.  The stored values are left as they were saved."""
    saved = {"operations": ["-x,-y,z,-1", "-x,y,z+1/2,+1", "x,-y,z+1/2,-1",
                            "x,y,z,+1"],
             "centerings": ["x,y,z,+1"], "bns_number": "27.80",
             "og_number": "27.3.180", "uni_number": 178, "symbol": None,
             "setting": "a,b,c;0,0,0", "parent": None}
    loaded = MagneticSymmetry.model_validate(saved)
    assert loaded.model_dump() == saved
    assert MagneticSymmetry.model_validate_json(loaded.model_dump_json()) == loaded


def test_a_magcif_with_its_own_operators_and_one_of_the_numbers_is_read(tmp_path):
    """A file that states BNS 27.80 beside its own operator loop is read by
    the loop, in either setting, and the number stays metadata."""
    for transform in (None, "b,a,c;0,0,0"):
        stated = _by_operator_list("27.80", transform)
        phase = _phase("136.499").model_copy(update={
            "space_group": "P c c 2", "magnetic_symmetry": stated,
            "cell": Cell(**{k: rx.Parameter(value=v) for k, v in dict(
                a=5.1, b=6.3, c=7.4, alpha=90.0, beta=90.0, gamma=90.0).items()})})
        path = tmp_path / "stated.mcif"
        structure_to_cif(rx.Structure(phases=[phase]), str(path))
        assert "_space_group_magn.number_BNS 27.80" in path.read_text(encoding="utf-8")
        read = rx.Structure.from_cif(path).phases[0].magnetic_symmetry
        assert read.bns_number == "27.80"
        assert _closure(_stored(read)) == _closure(_stored(stated))


#: A TOPAS ``str`` states its magnetic group by number alone.
TOPAS_INP = """str
   phase_name "m"
   space_group "Pcc2"
   mag_space_group 27.80
   scale ! 1.0
   a ! 5.1
   b ! 6.3
   c ! 7.4
   site Mn1 x ! 0.12 y ! 0.23 z ! 0.05 occ Mn+2 ! 1.0 beq ! 0.0 mlx ! 1.0 mly ! 0.3 mlz ! 0.2
   site O1 x ! 0.31 y ! 0.42 z ! 0.2 occ O ! 1.0 beq ! 0.0
"""


def test_a_topas_file_stating_one_of_the_numbers_is_refused_naming_the_file(tmp_path):
    """The one file route that carries a number and no operators.  The
    refusal names the file and the phase and keeps the text; the group is
    then the caller's to give, as an operator list in either setting."""
    from rietx.io.projects.topas import TopasInpError, read_topas_inp, to_structure

    path = tmp_path / "pcc2.inp"
    path.write_text(TOPAS_INP, encoding="utf-8")
    with pytest.raises(TopasInpError) as caught:
        to_structure(read_topas_inp(path))
    message = str(caught.value)
    assert "pcc2.inp" in message and "phase 'm'" in message
    assert "does not say which of two settings" in message
    for transform in (None, "b,a,c;0,0,0"):
        stated = _by_operator_list("27.80", transform)
        phase = to_structure(read_topas_inp(path), magnetic_symmetry=stated).phases[0]
        assert _closure(_stored(phase.magnetic_symmetry)) == _closure(_stored(stated))


def test_the_topas_reader_refusal_names_the_argument_that_takes_the_group(tmp_path):
    """The number is a group rietx can read; what it lacks is the setting.  So
    the text does not call it unreadable, and it names the argument that
    takes the operator list."""
    from rietx.io.projects.topas import TopasInpError, read_topas_inp, to_structure

    path = tmp_path / "pcc2.inp"
    path.write_text(TOPAS_INP, encoding="utf-8")
    with pytest.raises(TopasInpError) as caught:
        to_structure(read_topas_inp(path))
    message = str(caught.value)
    assert "not a magnetic space group this schema can read" not in message
    assert "to_structure(model, magnetic_symmetry={'m': " in message
    _assert_the_two_quoted_lists_are_the_two_settings("27.80", message)


def test_a_topas_phase_with_one_of_the_numbers_and_no_moment_reads_its_nuclear_group(
        tmp_path):
    """A phase that states ``mag_space_group 27.80``, no ``space_group`` and no
    moment: its atoms are generated by the family group, P c c 2, which is the
    same in both settings (exchanging a and b maps P c c 2 onto itself), so the
    reading does not depend on the setting and the phase is read as on the
    1.14.0 release.  Its magnetic group is not carried, as for any phase with
    no moment."""
    from rietx.io.projects.topas import read_topas_inp, to_structure

    path = tmp_path / "nomom.inp"
    path.write_text('str\n  phase_name "nomom"\n'
                    "  a 5.0 b 5.1 c 5.2 al 90 be 90 ga 90\n"
                    "  mag_space_group 27.80\n"
                    "  site Mn1 x 0.12 y 0.23 z 0.05 occ Mn 1 beq 0.5\n",
                    encoding="utf-8")
    phase = to_structure(read_topas_inp(path)).phases[0]
    assert phase.space_group == "P c c 2"
    assert phase.magnetic_symmetry is None


def test_the_classes_count_218_and_9_over_the_1651_groups():
    """The rule that decides the stored value, counted over every group: 218
    on a two-origin space group, the nine by number, 1424 at the identity.
    The three counts are those of the comparison with Table S3 of Campbell et
    al. (2022) over all 1651 rows."""
    from rietx.crystallography.magnetic.operators import (
        N_MAGNETIC_SPACE_GROUPS,
        _transform_to_reference_setting,
    )

    unknown = [uni for uni in range(1, N_MAGNETIC_SPACE_GROUPS + 1)
               if _transform_to_reference_setting(uni) is None]
    assert len(unknown) == 218 + 9
    nine = {magnetic_group(uni).bns_number for uni in unknown} & set(AXES_EXCHANGED)
    assert nine == set(AXES_EXCHANGED)
    families = {magnetic_group(uni).bns_number.split(".")[0] for uni in unknown
                if magnetic_group(uni).bns_number not in AXES_EXCHANGED}
    assert families == {bns.split(".")[0] for bns in TWO_ORIGIN}
    assert all(_transform_to_reference_setting(uni) == IDENTITY_TRANSFORM
               for uni in range(1, N_MAGNETIC_SPACE_GROUPS + 1)
               if uni not in unknown)


# ---------------------------------------------------------------------------
# the TOPAS writer: the number is the only way a `.inp` states the group
# ---------------------------------------------------------------------------
def _site_images(group, xyz, moment) -> dict:
    """``{position: moment image}`` over a cell: every operation of ``group``
    (centring included) applied to one site, the moment as an axial vector,
    m' = ε·det(R)·R·m (orthorhombic, so the integer rotation acts on the
    crystal-axis components)."""
    out = {}
    for r, t, e in group:
        position = tuple(round(float((sum(r[i][k] * Fraction(str(xyz[k]))
                                          for k in range(3)) + t[i]) % 1), 6)
                         for i in range(3))
        sign = e * _determinant(r)
        out[position] = tuple(round(sign * sum(r[i][k] * moment[k] for k in range(3)), 6)
                              for i in range(3))
    return out


def _magnetic_phase(bns: str, transform: str | None) -> Phase:
    """One of the nine in one setting, stated as an operator list, with a
    moment on a general position: what the writer is handed."""
    def p(v):
        return rx.Parameter(value=v)

    family = AXES_EXCHANGED[bns][0].replace("'", "")
    return Phase(
        name="m", space_group=family,
        cell=Cell(a=p(5.1), b=p(6.3), c=p(7.4), alpha=p(90.0), beta=p(90.0),
                  gamma=p(90.0)),
        atoms=[Atom(label="Mn1", species="Mn2+", x=p(0.12), y=p(0.23), z=p(0.05),
                    moment=rx.Moment.from_values(TOPAS_MOMENT, "Mn2+"))],
        magnetic_symmetry=_by_operator_list(bns, transform))


TOPAS_MOMENT = (1.0, 0.3, 0.2)
TOPAS_SITE = (0.12, 0.23, 0.05)


def _settings():
    for bns in sorted(AXES_EXCHANGED):
        pair = AXES_EXCHANGED[bns][2]
        yield pytest.param(bns, None, id=f"{bns}-database")
        yield pytest.param(bns, EXCHANGE[pair], id=f"{bns}-published")


@pytest.mark.parametrize("bns, transform", _settings())
def test_the_topas_writer_refuses_the_nine_in_either_setting(bns, transform, tmp_path):
    """A `.inp` states a magnetic group only as ``mag_space_group <number>``,
    and for the nine that number does not say which setting the moments are
    in.  The writer refuses the phase in both settings; the text quotes both
    operator lists (the same two the number route's refusal quotes), and
    names the two exports that keep the setting: a magCIF and
    ``p1_expand='auto'``.  On the branch before this change the database
    setting was written as ``mag_space_group 27.80`` and read back refused."""
    from rietx.io.projects.topas import _GroupIdentityRefusal, write_topas_inp

    path = tmp_path / "m.inp"
    with pytest.raises(_GroupIdentityRefusal) as caught:
        write_topas_inp(rx.Structure(phases=[_magnetic_phase(bns, transform)]),
                        path, p1_expand=False)
    message = str(caught.value)
    assert not path.exists()
    assert "phase 'm' cannot be written to a TOPAS `.inp`" in message
    assert f"BNS {bns} ({AXES_EXCHANGED[bns][0]})" in message
    assert f"`mag_space_group {bns}`" in message
    assert "magCIF (Structure.to_cif)" in message
    assert "p1_expand='auto'" in message and "mag_space_group 1.1" in message
    # what rietx #2322 measured, not a claim that nothing is known: TOPAS 6
    # builds the published setting, for two of the nine
    assert "For 27.80 and 16.3, TOPAS 6 builds the published setting" in message
    assert "other seven" in message and "not established" not in message
    _assert_the_two_quoted_lists_are_the_two_settings(bns, message)
    number_route = re.findall(r"(?:operations|exchanged:) " + _QUOTED_LIST,
                              _refusal(bns))
    assert re.findall(r"(?:setting:|exchanged:) " + _QUOTED_LIST,
                      message) == number_route


@pytest.mark.parametrize("bns", sorted(set(AXES_EXCHANGED) - {"27.80", "16.3"}))
def test_the_measured_sentence_names_the_keyword_and_the_phase_its_own_number(
        bns, tmp_path):
    """The sentence that reports what was measured, for 27.80 and 16.3, names
    the keyword alone.  A phase in any of the other seven is told its own
    number in the opening clause, and the measured sentence never reads as a
    measurement of that number (Yue, #2315 round 2: a phase in 32.137 was told
    TOPAS 6 builds the published setting from `mag_space_group 32.137`)."""
    from rietx.io.projects.topas import _GroupIdentityRefusal, write_topas_inp

    with pytest.raises(_GroupIdentityRefusal) as caught:
        write_topas_inp(rx.Structure(phases=[_magnetic_phase(bns, None)]),
                        tmp_path / "m.inp", p1_expand=False)
    message = str(caught.value)
    opening, _, rest = message.partition("For 27.80 and 16.3, ")
    assert f"`mag_space_group {bns}`" in opening
    assert rest.startswith("TOPAS 6 builds the published setting from "
                           "`mag_space_group` (measured, rietx #2322)")
    assert f"`mag_space_group {bns}`" not in rest.split("for the other seven")[0]


@pytest.mark.parametrize("bns, transform", _settings())
def test_p1_expand_auto_writes_the_nine_in_p1_and_reads_every_moment_back(
        bns, transform, tmp_path):
    """The escape the refusal names: ``p1_expand='auto'`` writes the phase in
    P 1 (``mag_space_group 1.1``), one site per atom of the cell, and reading
    the file back gives every position and moment of that setting.  The
    expected side is the table's generators (exchanged for the database
    setting) applied to the site, not the package's own expansion."""
    from rietx.io.projects.topas import read_topas_inp, to_structure, write_topas_inp

    path = tmp_path / "m.inp"
    write_topas_inp(rx.Structure(phases=[_magnetic_phase(bns, transform)]), path,
                    p1_expand="auto")
    lines = [line.split() for line in path.read_text(encoding="utf-8").splitlines()]
    assert ["mag_space_group", "1.1"] in lines
    assert ["mag_space_group", bns] not in lines

    published = _closure(_published(AXES_EXCHANGED[bns][1]))
    group = published if transform else _axes_exchanged(published,
                                                        *AXES_EXCHANGED[bns][2])
    expected = _site_images(group, TOPAS_SITE, TOPAS_MOMENT)
    back = to_structure(read_topas_inp(path)).phases[0]
    assert back.magnetic_symmetry.operations == ["x,y,z,+1"]
    read = {tuple(round(v % 1, 6) for v in (a.x.value, a.y.value, a.z.value)):
            tuple(round(v, 6) for v in a.moment.values()) for a in back.atoms}
    assert len(back.atoms) == len(expected)
    assert read == expected
